# Creating an Attack Surface Register

> Chapter: Hands-on Practice  
> Assignment: Creating an Attack Surface Register

## Practice Objectives

After this hands-on practice, learners can:

- Explain the role of an attack surface register in asset and security risk management.
- Define scope, ownership, purpose, and lifecycle for each asset record.
- Design a data structure with stable identifiers, evidence sources, and verification timestamps.
- Normalize hostnames, IPs, endpoints, cloud resources, workloads, identities, and third-party dependencies.
- Model relationships among assets, entry points, data flows, and trust boundaries.
- Distinguish an asset register from a vulnerability register, CMDB, and scanner findings list.
- Assess exposure, criticality, confidence, and review priority.
- Establish workflows for creating, updating, verifying, retiring, and quality-controlling records.
- Produce a sample register suitable for handover to security, platform, and service owner teams.

## 1. Context and Requirements

An organization operates the OrderHub platform comprising a website, APIs, order processing services, databases, Kubernetes clusters, cloud resources, identity systems, and multiple vendor integrations. Asset information is currently scattered across the CMDB, DNS, cloud consoles, repositories, API gateways, pipelines, and team-specific spreadsheets.

When the security team needs to assess the attack surface, they encounter several problems:

- A single hostname has multiple records across different sources.
- An IP address changes while legacy documentation retains the previous address.
- Ownership of an endpoint is unknown.
- Production and staging assets are mixed together.
- Scanners discover endpoints lacking context on owner or purpose.
- Several third-party services are listed as internal assets.
- It is unclear which assets are retired versus temporarily unresponsive.
- It is impossible to trace why an asset was marked public or critical.

The team decides to build an attack surface register to standardize how assets are identified and managed. The register must help answer:

1. Which assets exist in the system?
2. Which environment and scope does each asset belong to?
3. Who is responsible and who holds decision-making authority?
4. From where can the asset be reached?
5. Which components does the asset connect to or depend on?
6. What data flows through the asset and how sensitive is it?
7. What evidence confirms the information?
8. When was the record last verified?
9. Which changes require re-reviewing the attack surface?
10. Is the asset active, planned, unknown, or retired?

## 2. What Is an Attack Surface Register?

An attack surface register is a structured catalog recording assets, entry points, relationships, and security attributes needed to understand a system's attack surface.

An asset record typically describes:

- Stable identifier and human-readable name.
- Asset type and environment.
- Technical owner, business owner, and operational team.
- Management or authorization scope.
- Exposure and entry points.
- Relationships with applications, APIs, infrastructure, data, and vendors.
- Criticality level and data classification.
- Sources, evidence, confidence, and verification timestamps.
- Lifecycle status and change history.
- Links to findings, tickets, changes, or risk records.

A register is a controlled management model—not merely a CSV file of hostnames. Without identifiers, owners, sources, and lifecycles, a list rapidly goes stale and cannot support decision-making.

### 2.1. What Problems Does the Register Solve?

| Problem | Register Capability |
|---|---|
| Assets scattered across multiple systems | Aggregates records and links back to authoritative sources |
| Unclear ownership | Requires owners and confirmers |
| Duplicate hostnames or IPs | Normalizes and deduplicates by identifier |
| Unknown exposure | Records access points and network reachability |
| Missing dependency relationships | Models edges between assets |
| Stale inventory | Tracks `last_verified`, freshness, and review dates |
| Unclear status | Uses a unified lifecycle model |
| Findings lacking context | Links findings to asset IDs |
| Difficult change investigations | Preserves history and change references |

### 2.2. Distinguishing from Related Systems

| System | Primary Question | Relationship to Attack Surface Register |
|---|---|---|
| CMDB | Which components does the organization configure and manage? | Key data source; certain fields can be synchronized |
| Asset inventory | Which assets does the organization own or use? | Can serve as a foundational dataset |
| Vulnerability register | Which vulnerabilities exist on assets and who remediates them? | Links findings by asset ID |
| Attack surface register | How are assets reachable and which relationships form the attack surface? | Focuses on exposure, entry points, trust boundaries, and relationships |
| Software inventory/SBOM | Which software components compose an artifact? | Links images, packages, dependencies, and build artifacts |
| Risk register | Which risks require acceptance or treatment? | Links risks to assets and findings |

There is no need to replace every system with a single register. Designate an authoritative source for each field and store references to avoid creating unsynchronized copies.

## 3. Defining the Register Scope

Before designing the schema, define the systems, organization units, environments, and asset types to manage.

A scope may include:

- Web applications and mobile backends.
- REST, GraphQL, gRPC, and WebSocket APIs.
- Domains, subdomains, hostnames, IPs, and network segments.
- VMs, containers, Kubernetes clusters, and serverless functions.
- Databases, object storage, caches, and message brokers.
- Cloud accounts, subscriptions, projects, and managed services.
- Identity providers, users, roles, service accounts, and workload identities.
- Build pipelines, artifact registries, and dependencies.
- SaaS, vendor endpoints, webhooks, and partner integrations.
- Office devices, gateways, or systems if within target scope.

### 3.1. Defining Boundaries

Specify clearly:

| Question | Decision Required |
|---|---|
| Which unit does the register apply to? | Business unit, product, service, or entire organization |
| Which environments are included? | Development, test, staging, production |
| Are third-party assets included? | Record dependencies and internal owners; define management boundaries |
| Are ephemeral assets recorded? | Yes, if the asset has significant exposure or impact |
| Is customer data stored? | Store minimal metadata only; never copy real data |
| Who can edit records? | Asset owner, platform team, or register steward |
| Who confirms information? | Designated owner and reviewer |
| Review cadence? | Based on criticality and rate of change |

The register must state its intended purpose. A register built for external attack surface assessment may prioritize domains, IPs, certificates, and public services. A register supporting internal architecture needs service dependencies, identities, data flows, and trust boundaries.

### 3.2. Scope Does Not Imply Testing Authorization

Recording an asset in the register does not automatically grant permission to test it. The scope field should reflect current management or authorization status. Active testing activities must still comply with separate formal approvals.

Separate the concepts:

- Ownership: who owns or is accountable for the asset.
- Administration: who holds administrative privileges.
- Assessment authorization: who authorizes security testing.
- Vendor responsibility: which portions are managed by a vendor.
- Data responsibility: who determines the purpose and processing of data.

## 4. Designing the Data Model

The schema must be rich enough to manage assets without becoming so complex that owners cannot maintain it. Start with field groups that serve clear purposes.

### 4.1. Identity Group

| Field | Meaning | Example |
|---|---|---|
| `asset_id` | Stable record ID | AST-ORD-00042 |
| `canonical_name` | Human-readable canonical name | OrderHub Public API |
| `aliases` | Alternative names or hostnames | api.orderhub.example.com |
| `asset_type` | Asset type | api |
| `parent_asset_id` | Parent asset, if any | AST-ORD-00010 |
| `external_id` | ID from source system | Cloud resource ID |
| `record_version` | Record version | 4 |

`asset_id` should not depend on mutable IPs or hostnames. When an IP address changes, the record retains its ID if it represents the same logical asset. If an asset is replaced by a new resource with an independent lifecycle and identity, create a new `asset_id` and link a `replaces` relationship.

### 4.2. Classification and Environment Group

| Field | Meaning |
|---|---|
| `asset_type` | Application, API, domain, host, database, storage, identity, cloud_resource, workload, pipeline, vendor_service |
| `environment` | Development, test, staging, production, shared, or unknown |
| `lifecycle_status` | Planned, active, degraded, suspended, retired, or unknown |
| `business_service` | Business service supported by the asset |
| `criticality` | Importance level to the organization |
| `data_classification` | Public, internal, confidential, restricted, or unknown |
| `region` | Geographic region or cloud region |
| `tenant_scope` | Relevant tenant or customer scope |

Do not conflate environment and lifecycle status. An asset can be in production yet suspended; a staging asset can still be active.

### 4.3. Owner and Accountability Group

| Field | Content |
|---|---|
| `business_owner` | Person or group accountable for business outcomes |
| `technical_owner` | Team accountable for technical ownership |
| `operational_contact` | Operational point of contact |
| `security_contact` | Security point of contact |
| `vendor` | Vendor name, if applicable |
| `support_team` | Support team |
| `owner_verified_at` | Timestamp when the owner confirmed |
| `escalation_reference` | Escalation channel or ticket |

Prefer stable group or team IDs over individual names. If individual contact names are needed, manage them in the appropriate identity system or directory and store only references. When personnel change, group ownership persists.

### 4.4. Technical Identifier Group

Depending on `asset_type`, record appropriate fields:

- Domain: registrar, zone, hostname, record type.
- Network: IP, CIDR, ASN, subnet, VPC/VNet.
- Endpoint: scheme, host, port, method, route template.
- Cloud resource: provider, account, project, region, resource ID.
- Workload: cluster, namespace, workload name, image digest.
- Database: engine, instance ID, network endpoint, data owner.
- Identity: issuer, client ID, principal ID, role reference.
- Artifact: repository, package coordinates, digest, and source revision.

Do not create a single unstructured column containing all identifiers. Use asset-type-specific fields or a linked identifier table.

### 4.5. Exposure and Entry Point Group

| Field | Example |
|---|---|
| `exposure_zone` | Internet, partner, corporate, internal, isolated |
| `ingress_points` | HTTPS listener, API gateway route, VPN |
| `egress_dependencies` | Payment provider, identity provider |
| `authentication_mode` | Public, session, OAuth, mTLS, service identity |
| `network_reachability` | Public, private, restricted, unknown |
| `public_address` | Verified public IP or hostname |
| `exposed_ports` | Confirmed list of ports |
| `entrypoint_verified_at` | Entry point verification timestamp |

Exposure requires evidence and timestamps. Do not rely on a single boolean `public` field when distinguishing Internet, partner networks, VPN, corporate networks, and internal segments.

### 4.6. Relationship Group

An asset may:

- Be deployed on a host or cluster.
- Be exposed via a load balancer or API gateway.
- Read from or write to a database.
- Call another service.
- Use an identity or secret reference.
- Depend on a vendor.
- Receive data from a webhook or message queue.
- Be built from a repository and pipeline.
- Be protected by a WAF, firewall, or policy.

Each relationship should capture type, direction, evidence source, verification timestamp, and owner confirmation.

### 4.7. Evidence and Source Group

Each record should include:

- `source_system`: CMDB, DNS, cloud API, Kubernetes, repository, scanner, or owner attestation.
- `source_record_id`: identifier in the source system.
- `evidence_id`: evidence ID.
- `observed_at`: timestamp when data was collected.
- `verified_at`: timestamp when verified by a person or process.
- `confidence`: confidence level.
- `verification_method`: confirmation method.
- `reviewer`: reviewer person or process.
- `limitations`: limitations of the evidence.

Distinguish `observed_at` from `verified_at`. Data may be observed today yet remain an unconfirmed historical record until verified by the owner.

## 5. Asset ID Naming Rules

IDs must be stable, unique, and free of sensitive information.

A simple format:

~~~text
AST-<SERVICE>-<SEQUENCE>
AST-ORD-00001
AST-ORD-00002
AST-SHR-00001
~~~

Where:

- `AST` is the asset prefix.
- `SERVICE` is a short code for the service or business domain.
- `SEQUENCE` is a monotonically increasing number issued by an authoritative source.

Do not reuse retired asset IDs. If a record is created by mistake, preserve audit history and mark it invalidated per procedure. Never delete history just to clean up sequence numbers.

### 5.1. When to Keep an ID vs. Issue a New ID

| Change | Handling |
|---|---|
| Same application hostname, IP changes | Keep asset ID; update identifier and history |
| Certificate renewed | Keep endpoint ID; add new certificate record or evidence |
| VM rebuilt preserving the same logical service | Service ID can remain; resource instance has its own ID |
| Database instance replaced by a new instance | Create new resource ID, link `replaces` |
| New API route on the same API service | Create separate entry point record; link to API service |
| Splitting one service into two independent services | Create new IDs for the two services and record `split_from` |
| Asset retired | Keep ID with `retired` lifecycle status |

## 6. Data Normalization

Data from multiple sources may differ in casing, formatting, timezones, environment names, and naming conventions. Normalize before merging.

### 6.1. Hostnames and Domains

- Convert hostnames to lowercase.
- Strip trailing DNS dots during normalization.
- Preserve the original FQDN in evidence.
- Distinguish root domains, subdomains, and hostname aliases.
- Do not merge a CNAME source with its target into a single asset.
- Do not treat wildcards as a list of active hostnames.

### 6.2. IPs and Networks

- Normalize IPv4/IPv6 to standard format.
- Record CIDR when an asset represents a subnet.
- Store `observed_at` because IPs can be reassigned.
- Record private/public status and network zone based on evidence.
- Do not use IP as the primary key for a logical service.
- Specify whether an IP is static, dynamic, or shared if confirmed by the source.

### 6.3. Endpoints

Endpoint identifiers should include:

- Scheme.
- Host.
- Port.
- HTTP method or protocol operation.
- Route template.
- Environment.
- Authentication boundary.

For example, `GET /orders/{orderId}` and `POST /orders/{orderId}/cancel` are two distinct entry points even on the same hostname. Do not store URLs containing tokens or personal data.

### 6.4. Environment Names and Asset Types

Use a controlled vocabulary to prevent variants like `prod`, `production`, `live`, and `prd` from coexisting. Define an allowed values list and mapping rules.

If source data does not match, retain the raw value in the ingestion log and assign a normalized value of `unknown` or `needs_review` until resolved.

## 7. Relationship Model and Attack Paths

A flat asset list cannot represent connectivity paths. Use relationship records to represent edges between nodes.

### 7.1. Common Relationship Types

| Relationship | Meaning | Example |
|---|---|---|
| `hosted_on` | Deployed on | API runs on Kubernetes |
| `exposed_by` | Exposed via | API is exposed via ingress |
| `resolves_to` | DNS resolves to | Hostname points to load balancer |
| `calls` | Calls service | Order service calls payment service |
| `reads_from` | Reads data from | API reads database |
| `writes_to` | Writes data to | Worker writes order table |
| `authenticates_with` | Authenticates via | Admin portal uses identity provider |
| `trusts` | Trusts identity or principal | Workload trusts role |
| `depends_on` | Depends on | App depends on SaaS |
| `built_from` | Built from | Image created from pipeline |
| `protected_by` | Protected by | Endpoint protected by WAF |
| `replaces` | Replaces asset | New VM replaces old VM |

### 7.2. Relationship Record

Sample:

~~~yaml
relationship_id: REL-ORD-00018
source_asset_id: AST-ORD-00012
relationship_type: exposed_by
target_asset_id: AST-ORD-00004
direction: source_to_target
environment: staging
confidence: confirmed
evidence_ids:
  - EVD-ORD-00421
observed_at: "2026-11-20T10:30:00+07:00"
verified_at: "2026-11-20T11:00:00+07:00"
owner_verified: true
status: active
~~~

In the example, the API service is exposed via an ingress/load balancer. The system stores the edge in the defined source-to-target direction. Maintain a consistent directional convention so two teams do not interpret edges in reverse.

### 7.3. Diagram Representation

Simple flow example:

~~~mermaid
flowchart LR
    U[Internet Users] --> W[WAF]
    W --> L[Load Balancer]
    L --> A[OrderHub API]
    A --> I[Identity Provider]
    A --> D[(Order Database)]
    A --> P[Payment Provider]
    A --> Q[Message Queue]
    Q --> R[Order Worker]
    R --> D
~~~

Diagrams help identify entry points and dependencies. The register must still store nodes and edges with IDs for automated filtering, querying, and reconciliation. Diagrams do not replace metadata and evidence.

## 8. Exposure Classification and Trust Boundaries

Use a consistent taxonomy to define how an asset can be reached.

| Zone | Interpretation | Example |
|---|---|---|
| Internet | Reachable from the Internet under current config | Public web/API |
| Partner | Restricted to partner networks or integrations | Partner API |
| Corporate | Internal enterprise network | Internal admin console |
| Internal | Service-to-service within private environment | Internal worker |
| Restricted | Additional network or identity controls enforced | Database subnet |
| Isolated | Isolated environment by design | Security lab |
| Unknown | Insufficient evidence | Asset candidate |

An asset may have multiple interfaces across multiple zones. In such cases, record each entry point or interface separately and link back to the primary asset.

### 8.1. Trust Boundaries

Mark trust boundaries where any of the following change:

- Identity or issuer.
- Access permissions.
- Data owner.
- Network or tenant.
- Organization or vendor.
- Data classification level.
- Environment or cloud account.

Each boundary crossing should specify source, destination, protocol, authentication, data class, and policy reference. This helps trace data and privilege paths across assets.

## 9. Criticality, Exposure, and Confidence

Do not collapse all assessments into a single score. Criticality, exposure, confidence, and vulnerability severity answer different questions.

### 9.1. Criticality

Example classification scale:

| Level | Criteria |
|---|---|
| Critical | Outage causes severe impact to core business functions or large-scale sensitive data |
| High | Significant impact on operations, customers, or key workflows |
| Medium | Limited impact with available workarounds |
| Low | Minor impact, narrow scope |
| Unknown | No owner or not yet assessed |

Criticality must be confirmed by the business owner. Do not infer it solely from server size or endpoint count.

### 9.2. Exposure

Record the access context:

- Internet-facing.
- Partner-facing.
- Corporate network.
- Internal service-to-service.
- Restricted network.
- Isolated.
- Unknown.

A public endpoint does not necessarily carry the highest risk; authentication, data, functionality, and dependencies must be evaluated. However, public exposure increases reachability and usually demands stricter freshness and review cadences.

### 9.3. Confidence

| Level | Condition |
|---|---|
| Confirmed | Confirmed by authoritative source and current evidence |
| High | Multiple consistent independent sources; partially confirmed by owner |
| Medium | Reliable source present, but verification incomplete |
| Low | Historical data or inference only |
| Unknown | Cannot yet be assessed |

Do not increase confidence simply because multiple copies of the same source exist. Three tables synced from the same CMDB do not constitute three independent sources.

### 9.4. Risk Priority

The register provides inputs to prioritize reviews, but does not replace risk assessment processes. Prioritization rules can include:

- High exposure and high criticality: frequent review.
- Unknown owner or low confidence: create verification task.
- Newly appearing public endpoint: require owner confirmation.
- Asset handling restricted data: review access and data flows.
- Vendor dependency changed: re-evaluate trust relationship.
- Retired asset still retaining DNS or routes: inspect decommissioning process.

If scoring is used, publish the formula, scale, weights, approver, and missing-data handling. Do not fabricate precision when data is missing.

## 10. Complete Asset Record Template

YAML example for a staging API:

~~~yaml
asset_id: AST-ORD-00042
canonical_name: OrderHub Public API
asset_type: api
aliases:
  - api.orderhub.example.com
environment: staging
business_service: order-management
lifecycle_status: active
criticality: high
data_classification: confidential
owners:
  business_owner: team-order-business
  technical_owner: team-order-platform
  operational_contact: oncall-order-platform
scope:
  management_scope: owned
  assessment_authorization: AS-2026-017
identifiers:
  - type: hostname
    value: api.orderhub.example.com
  - type: endpoint
    scheme: https
    port: 443
    method: GET
    route: /orders/{orderId}
exposure:
  zone: internet
  authentication_mode: oauth
  network_reachability: public
relationships:
  - relationship_id: REL-ORD-00018
    type: exposed_by
    target_asset_id: AST-ORD-00004
  - relationship_id: REL-ORD-00019
    type: reads_from
    target_asset_id: AST-ORD-00021
sources:
  - source_system: api_gateway_inventory
    source_record_id: gw-route-8842
    observed_at: "2026-11-20T10:30:00+07:00"
evidence_ids:
  - EVD-ORD-00421
  - EVD-ORD-00422
confidence: confirmed
first_seen: "2026-08-01T09:00:00+07:00"
last_verified: "2026-11-20T11:00:00+07:00"
next_review: "2026-12-20"
record_status: active
record_version: 1
~~~

This sample illustrates how fields are grouped. In real systems, owners, identifiers, exposure, relationships, and evidence can be normalized into separate tables. Never store credentials, tokens, private keys, or customer data in an asset record.

## 11. Building the Register from Multiple Sources

Begin with controlled ingestion. Do not import raw data directly into the production register without validating schema, source, and access permissions.

### 11.1. Designating Authoritative Sources

| Data Group | Preferred Source | Fields Provided |
|---|---|---|
| Domain and DNS | DNS management, registrar | Hostname, records, TTL, zone owner |
| Cloud | Cloud asset inventory/API | Resource ID, account, region, tags |
| Kubernetes | Cluster API, CMDB | Cluster, namespace, workload, service |
| API | API gateway, OpenAPI registry | Host, route, method, auth mode |
| Identity | IAM/IdP inventory | Principal ID, role, issuer |
| Application | CMDB/service catalog | Business service, owner, criticality |
| Dependency | SBOM, artifact registry | Package, image digest, build reference |
| Vendor | Vendor catalog, contract inventory | Provider, service, internal owner |
| Exposure | Firewall, load balancer, WAF | Listener, network zone, public IP |

Authoritative sources may vary by field. For instance, CMDB is authoritative for business owner, while the cloud API is authoritative for resource ID and region.

### 11.2. Ingestion Workflow

~~~mermaid
flowchart TD
    A[Collect from source] --> B[Verify permissions and source]
    B --> C[Normalize fields]
    C --> D[Match asset ID]
    D --> E{Record exists?}
    E -->|Yes| F[Compare and generate change]
    E -->|No| G[Create candidate record]
    F --> H[Check for conflicts]
    G --> H
    H --> I[Owner verification]
    I --> J[Publish record]
    J --> K[Track freshness]
~~~

Steps:

1. Identify source and access permissions.
2. Record timestamp, source record ID, and ingestion job.
3. Validate required fields.
4. Normalize hostname, IP, environment, and asset type.
5. Match against existing asset IDs using reliable keys.
6. Create a candidate record when merging evidence is insufficient.
7. Compare fields and record a change proposal.
8. Route conflicts to the owner or steward for review.
9. Update verified records.
10. Save history and sync timestamps.

### 11.3. Avoiding Incorrect Auto-Merging

Do not merge records solely because they share:

- An IP at a single point in time.
- Similar service names.
- Hostnames with the same suffix.
- Identical owner tags.
- Identical image names.

Use authoritative identifiers, parent-child relationships, and owner evidence. When uncertain, keep candidates separate and flag for duplicate review.

## 12. Managing Lifecycle Status

An asset record requires clear status values.

| Status | Meaning | Action |
|---|---|---|
| Planned | Approved but not yet deployed | Track expected date |
| Active | Currently in use | Review per cadence |
| Degraded | Experiencing errors or partial operation | Record condition and owner |
| Suspended | Intentionally paused | Retain record, verify exposure |
| Retiring | Undergoing decommissioning | Track dependencies and deadline |
| Retired | Confirmed decommissioned | Check leftover DNS, access, and dependencies |
| Unknown | Insufficient information | Create verification task |

Do not set status to `retired` simply because a scanner failed to see a host. Confirm with owner, cloud inventory, DNS, deployments, and dependencies.

### 12.1. Retirement Workflow

When an asset is retired:

1. Owner confirms retirement decision and timing.
2. Inspect consumers, DNS, routes, certificates, and dependencies.
3. Plan decommissioning.
4. Remove public exposure and access per approved change.
5. Revoke unnecessary identities, credentials, and integrations.
6. Verify the asset is no longer used by workloads.
7. Update lifecycle status and evidence.
8. Retain historical record per retention policy.

The register must preserve links to replacement assets, if any.

## 13. Freshness and Review Cadence

A record accurate at creation can quickly become outdated. Define freshness requirements by asset type and criticality.

Example internal policy:

| Asset Group | Recommended Verification Cadence |
|---|---|
| Public critical service | 30 days or upon change |
| Standard public endpoint | 60–90 days |
| Production cloud resource | 30–60 days |
| Internal service | 90 days |
| Identity and privileged role | 30–90 days |
| Vendor dependency | Upon contract or architecture change |
| Unverified candidate | Per defined short verification SLA |

These are illustrative policy design examples, not mandatory timelines for every organization. Owners and security governance must approve cadences based on context.

### 13.1. Freshness States

- Fresh: verified within deadline.
- Due: approaching review deadline.
- Stale: past review deadline.
- Unknown: missing timestamp.
- Change pending: source detected change awaiting confirmation.

Do not automatically delete stale assets. Create a task for the owner, retain the record, and display its needs-review status.

## 14. Change Management and Audit History

Every significant change should record:

- `asset_id` and `record_version`.
- Field values before and after.
- Source of change.
- User or job initiating the change.
- Timestamp.
- Change ticket or deployment reference.
- Reviewer and decision.
- Related evidence.

Example:

| Timestamp | Field | Old Value | New Value | Source |
|---|---|---|---|---|
| 10:00 | public_address | 192.0.2.20 | 192.0.2.21 | Cloud inventory |
| 10:05 | owner | team-web | team-platform | Owner attestation |
| 10:10 | exposure | internal | internet | Load balancer config |

Do not overwrite and lose old values when changes are meaningful for investigations or history. Use audit logs or version history to reconstruct state at any point in time.

## 15. Access Control and Protecting the Register

The register may contain internal diagrams, public endpoints, resource IDs, trust relationships, and owner details. If exposed, this data could help an attacker map the system.

Access design:

| Role | Permissions |
|---|---|
| Register steward | Manage schema, taxonomy, and quality rules |
| Asset owner | View and propose updates for owned assets |
| Security reviewer | View and review exposure, relationships, and evidence |
| Platform operator | Sync technical data per permissions |
| Auditor | Read records and history within scope |
| General user | View only information classified as permitted |

Protective measures:

- SSO and MFA.
- RBAC by service, environment, or business unit.
- Audit logging for read/write/export where appropriate.
- Encryption at rest and in transit.
- Secret-free record policy.
- Backup and recovery.
- Retention and deletion policy.
- Export and sharing controls.
- Data classification of the register itself.

Do not place secret contents in the register. Store references to a secret manager or controlled credential inventory.

## 16. Linking the Register with Vulnerability Management

Findings should reference asset IDs to avoid re-entering asset details. A finding may affect multiple assets; an asset may have multiple findings.

Example:

~~~yaml
finding_id: FIND-ORD-00912
title: Public admin endpoint missing required authentication
asset_ids:
  - AST-ORD-00051
source: authorized_security_review
severity: high
first_observed: "2026-11-20T12:10:00+07:00"
owner: team-order-platform
status: open
evidence_ids:
  - EVD-ORD-00430
remediation_ticket: SEC-3812
~~~

Findings record issues and remediation. Asset records capture identity, owner, exposure, and relationships. When an asset changes or retires, vulnerability management can use relationships and lifecycle status to determine whether a finding still applies or requires revalidation.

## 17. Data Quality Controls

Define quality rules to detect incomplete or conflicting records.

### 17.1. Required Fields

Depending on `asset_type`, require:

- `asset_id`.
- `canonical_name`.
- `asset_type`.
- `environment` or reason for unknown.
- `lifecycle_status`.
- `technical_owner` or `owner_unknown` status with ticket.
- `source` and `observed_at`.
- `confidence`.
- `last_verified` or unverified status.
- Scope decision if used in assessments.

Do not force all asset types to share identical technical fields. A domain does not need a cluster namespace; a workload does not necessarily have a registrar.

### 17.2. Quality Checks

| Check | Condition to Detect |
|---|---|
| Uniqueness | Duplicate `asset_id` |
| Duplicate candidate | Two records sharing an unresolved identifier |
| Owner completeness | Active asset missing an owner |
| Freshness | Past review deadline |
| Source completeness | Missing source or evidence |
| Environment consistency | Production hostname carrying a staging tag |
| Relationship integrity | Edge pointing to a non-existent asset ID |
| Lifecycle consistency | Retired asset still having an active public endpoint |
| Scope consistency | Vendor asset marked `owned` without evidence |
| Secret hygiene | Field showing signs of containing tokens or keys |

### 17.3. Data Quality Score

Track separate ratios:

- Percentage of active assets with owners.
- Percentage of assets with authoritative sources.
- Percentage of public assets with current `last_verified`.
- Percentage of relationships with evidence.
- Percentage of resolved candidates.
- Percentage of retired assets with verified decommissioning.

Avoid publishing only a single aggregate quality score. Display metrics by category and explain denominators.

## 18. OrderHub Scenario Example

### 18.1. Data Sources

The team receives the following facts:

| Source | Findings |
|---|---|
| CMDB | OrderHub Web and OrderHub API have owners |
| DNS management | `orderhub.example.com` and `api.orderhub.example.com` |
| Cloud inventory | Load balancer, database, and Kubernetes cluster |
| API gateway | Routes `GET /orders/{orderId}`, `POST /orders` |
| Kubernetes | `order-api` and `order-worker` in namespace `orders` |
| IAM inventory | Workload identity for `order-worker` |
| Vendor catalog | Payment provider and email provider |
| Deployment pipeline | Deployed image digest and commit |

### 18.2. Abbreviated Asset Records

| Asset ID | Name | Type | Environment | Exposure | Owner | Criticality |
|---|---|---|---|---|---|---|
| AST-ORD-00001 | OrderHub Web | Application | Production | Internet | team-web | High |
| AST-ORD-00002 | OrderHub API | API | Production | Internet | team-order-platform | Critical |
| AST-ORD-00003 | Order API Ingress | Ingress | Production | Internet | team-platform | High |
| AST-ORD-00004 | Order Database | Database | Production | Restricted | team-data | Critical |
| AST-ORD-00005 | Order Worker | Workload | Production | Internal | team-order-platform | High |
| AST-ORD-00006 | Order Workload Identity | Identity | Production | Internal | team-iam | High |
| AST-ORD-00007 | Payment Provider | Vendor service | Shared | Partner | vendor-management | High |
| AST-ORD-00008 | Email Provider | Vendor service | Shared | Partner | team-messaging | Medium |

This table is an abbreviated example. In a real register, every asset requires sources, evidence, timestamps, lifecycle, and relationship records.

### 18.3. Key Relationships

| Source | Relationship | Target |
|---|---|---|
| AST-ORD-00002 | exposed_by | AST-ORD-00003 |
| AST-ORD-00002 | reads_from | AST-ORD-00004 |
| AST-ORD-00002 | calls | AST-ORD-00007 |
| AST-ORD-00002 | publishes_to | Queue asset |
| AST-ORD-00005 | reads_from | Queue asset |
| AST-ORD-00005 | writes_to | AST-ORD-00004 |
| AST-ORD-00005 | authenticates_with | AST-ORD-00006 |
| AST-ORD-00001 | calls | AST-ORD-00002 |

The team can trace paths from the Internet to Web, API, ingress, database, and vendor dependencies. Relationships help identify impacted assets when an endpoint or identity changes.

### 18.4. Detecting Conflicts

Suppose cloud inventory shows a load balancer has a new public IP, while the CMDB still lists the old IP. Process:

1. Preserve raw source values.
2. Compare timestamps and source authority.
3. Identify the load balancer resource ID.
4. Check DNS records and deployment changes.
5. Request platform owner confirmation.
6. Update the identifier with an effective timestamp.
7. Retain the old value in history.
8. Review exposure and certificate dependencies.
9. Close the conflict once evidence is complete.

Do not delete the old IP immediately upon seeing a new value. It may still appear in DNS caches, allowlists, or historical logs.

## 19. Register Operations Workflow

An operational workflow may include:

1. Register steward manages schema and taxonomy.
2. Data sources sync on schedule or via events.
3. Ingestion creates candidates and change proposals.
4. Validation checks required fields, duplicates, and relationships.
5. Owners verify records.
6. Security reviews public, critical, or new trust-boundary assets.
7. Records are published.
8. Freshness jobs generate tasks for due or overdue records.
9. Decommissioning workflows confirm retirement.
10. Periodic audits inspect data quality and access controls.

### 19.1. Illustrative RACI

| Activity | Register Steward | Asset Owner | Platform | Security |
|---|---|---|---|---|
| Define schema | A/R | C | C | C |
| Create candidates | A | C | R | C |
| Confirm owner and purpose | C | A/R | C | I |
| Verify exposure | C | C | R | A |
| Review trust boundaries | C | R | C | A |
| Update lifecycle | C | A/R | R | C |
| Quality audit | A/R | C | C | C |

Adjust RACI to organizational structure. Every field must have an accountable person or system.

## 20. Common Mistakes When Building a Register

| Mistake | Consequence | Remediation |
|---|---|---|
| Using hostname as asset ID | ID changes when domain changes | Use a separate stable ID |
| Merging environments | Fails to distinguish exposure and owners | Separate by environment |
| Omitting sources | Cannot verify data | Require source and timestamp |
| Storing only IPs | Loses logical service context | Record asset type and identifiers |
| Merging CNAME source and target | Loses vendor relationship | Create separate assets and edges |
| Using a single individual's name as owner | Record becomes orphaned on turnover | Use team ID and contact reference |
| Not keeping history | Cannot tell when changes occurred | Versioning and audit logs |
| Auto-deleting stale assets | Loses track of shadow or paused assets | Create review tasks |
| Putting secrets into records | Register becomes a credential store | Store references only |
| Scoring risk with one number | Hides context | Separate criticality, exposure, confidence |
| Undirected relationships | Inconsistent graph interpretation | Enforce source/target conventions |
| Lacking retirement workflows | Legacy endpoints persist | Decommission workflows |
| Lacking a steward | Taxonomy and quality degrade | Assign governance role |

## 21. Design and Implementation Checklist

### Schema

- [ ] Stable and unique asset IDs defined.
- [ ] Canonical name, asset type, and environment included.
- [ ] Lifecycle status and criticality included.
- [ ] Business owner and technical owner included.
- [ ] Identifiers modeled per asset type.
- [ ] Exposure zone and entry points included.
- [ ] Relationship model defined.
- [ ] Sources, evidence, confidence, and timestamps included.
- [ ] Version history and review date included.
- [ ] No secret values or unnecessary user data stored.

### Ingestion and Operations

- [ ] Authoritative sources designated per field.
- [ ] Normalization rules for hostnames, IPs, and environments in place.
- [ ] Merge rules and duplicate review process established.
- [ ] Owner attestation workflow in place.
- [ ] Conflict resolution workflow in place.
- [ ] Freshness policy established.
- [ ] Lifecycle and retirement workflow established.
- [ ] RBAC and audit logging enabled.
- [ ] Quality rules and dashboard in place.
- [ ] Export and retention controls established.

### Handover

- [ ] Register covers the agreed scope.
- [ ] Public and critical assets have owners.
- [ ] Key relationships have evidence.
- [ ] Candidate and unknown assets clearly flagged.
- [ ] Findings linked to asset IDs.
- [ ] Changes and retirements maintain history.
- [ ] Owners understand update responsibilities.

## 22. Hands-on Exercises

### Exercise 1: Designing the Schema

Create a schema covering at least five asset types: application, API, cloud resource, identity, and vendor service. For each type, specify required fields, optional fields, and authoritative sources.

**Deliverable:** A schema table and controlled vocabulary lists for `asset_type`, `environment`, `lifecycle_status`, `exposure_zone`, and `confidence`.

### Exercise 2: Assigning Asset IDs

From the OrderHub scenario, generate asset IDs for eight assets. Explain when to retain an ID upon IP change and when a new ID is required.

**Deliverable:** An asset inventory containing canonical name, asset ID, type, owner, and environment.

### Exercise 3: Building a Relationship Map

Model the relationships Web → API → Ingress → Database, along with Worker → Queue → Database and API → Payment Provider. Specify relationship directions and evidence references.

**Deliverable:** A relationship table with source asset ID, type, target asset ID, confidence, and `observed_at`.

### Exercise 4: Resolving Conflicting Data

CMDB lists an old public IP; cloud inventory lists a new public IP. Write a conflict resolution workflow identifying the authoritative source and how history is preserved.

**Deliverable:** A change proposal including source, timestamp, owner reviewer, decision, and evidence.

### Exercise 5: Defining Freshness

Propose review cadences for a public critical API, restricted database, internal worker, identity, and vendor integration. Explain why cadences differ.

**Deliverable:** A freshness policy, stale states, and owner reminder workflow.

### Exercise 6: Quality Assessment

Create five quality rules to detect assets missing owners, duplicate identifiers, broken relationships, overdue public assets, and retired assets with active endpoints.

**Deliverable:** A rule matrix, trigger conditions, remediation owners, and expected outcomes.

### Completion Criteria

Learners complete the practice when they produce a register featuring stable asset IDs, asset-type schemas, owners, environments, exposure, relationships, evidence, confidence, lifecycle, and freshness; workflows for ingestion, review, conflict resolution, and retirement; and can explain how the register supports attack path analysis and vulnerability management.

## 23. Self-Check Questions

1. Why should an asset ID not depend on an IP address or hostname?
2. How do the purposes of a CMDB and an attack surface register differ?
3. When should a separate asset record be created for an endpoint?
4. Why do relationships require explicit source, target, and direction?
5. How do you handle an asset spanning multiple exposure zones?
6. Why do three copies from the same source not count as three independent pieces of evidence?
7. Why should stale assets not be automatically deleted?
8. When does a replacement asset require a new asset ID?
9. How should the register link to a vulnerability register?
10. Which fields are needed to verify freshness and provenance?

## Glossary

- **Attack surface register:** Structured catalog of assets, entry points, exposure, relationships, and evidence.
- **Asset ID:** Stable, unique identifier of an asset.
- **Canonical name:** Standardized name chosen as the primary record name.
- **Identifier:** Technical identifier such as hostname, IP, resource ID, or endpoint.
- **Relationship:** Directed or typed association between two assets.
- **Entry point:** Point where a user, system, or actor can interact with an asset.
- **Exposure zone:** Network zone or principal group able to reach an asset.
- **Trust boundary:** Boundary where identity, privilege, network, organization, or trust level changes.
- **Criticality:** Importance of an asset to operations or data.
- **Confidence:** Certainty level based on sources and evidence.
- **Authoritative source:** Source designated as the primary reference for a field.
- **Ingestion:** Process of collecting and loading data from sources into the register.
- **Freshness:** Currency and validity of data.
- **Owner attestation:** Owner confirmation of asset information.
- **Lifecycle status:** State of an asset within its lifecycle.
- **Decommission:** Process of safely retiring and removing an asset.
- **Data quality rule:** Rule detecting missing, incorrect, or conflicting records.
- **Audit history:** Traceable change history.

An attack surface register is effective when every asset has a stable identifier, an accountable owner, evidence-backed exposure and relationships, and an up-to-date lifecycle status. Maintaining authoritative sources, freshness, and change history enables organizations to observe their attack surface over time and prioritize reviews where they matter most.
