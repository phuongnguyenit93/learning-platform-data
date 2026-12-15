# API Asset

An API asset is an application programming interface along with the components and metadata needed to identify, operate, protect, and manage the lifecycle of that interface. An API asset is not merely a URL or a set of endpoints. It also encompasses the API version, protocol, authentication method, authorized caller identities, exchanged data, intermediary gateways or proxies, backend services, owners, and operational constraints.

In attack surface governance, an API must be treated as an asset that can be discovered, classified, assigned accountability, and monitored for change. An API can open an entry point for Internet users, mobile applications, partners, internal workloads, or administrative systems. Without knowing which APIs exist, who is accountable for them, and what data can be accessed through them, an organization cannot fully assess its attack surface.

This lesson presents how to identify and manage API assets in an asset inventory, from design through retirement.

## 1. What does an API asset consist of?

An API asset should be identified at both the service level and the accessible interface level. Depending on architecture, one service may expose multiple APIs, versions, or protocols. Conversely, one API may be deployed across multiple instances or regions.

Components that typically need to be recorded:

| Component | Details to know | Example |
|---|---|---|
| API identifier | Stable name, ID, business purpose | orders-public-api |
| Access point | Hostname, base path, route, or gateway address | api.example.test/v2/orders |
| Protocol and API style | REST, GraphQL, gRPC, WebSocket, webhook, or other protocol | HTTPS REST |
| Version | Active version and support status | v2, v1 undergoing retirement |
| Environment | Production, staging, development, preview | Production |
| Access scope | Public, partner, private, internal, administrative | Partner via gateway |
| Owners | Accountable business owner and technical team | Orders team |
| Authentication and authorization | Authentication mechanism, issuer, audience, scope, role, policy | OAuth 2.0, scope orders.read |
| Data | Types of data received, returned, or modified | Orders and customer information |
| Dependencies | Gateway, identity provider, service, database, queue | API gateway and Orders service |
| Lifecycle | Creation date, review date, support end date, retirement plan | Active, sunset planned |
| Evidence | OpenAPI, gateway config, logs, catalog, approvals | OpenAPI spec and audit log |

Distinguish an API from a backend service. A single service may expose an internal API, a public API, and an administrative API with different exposure levels. Recording everything under one generic service name obscures entry points that require distinct protection policies.

## 2. Discovering and inventorying APIs

APIs can be discovered from multiple sources. Do not rely solely on a self-declared catalog from development teams, because legacy APIs, auto-generated APIs, or APIs operated by other teams may not be updated.

Common discovery sources include:

- **API gateways and reverse proxies:** configured lists of APIs, routes, hostnames, listeners, policies, and backends.
- **API specifications:** OpenAPI, AsyncAPI, GraphQL schemas, protobufs, or corresponding interface docs in code repositories.
- **Source code and CI/CD pipelines:** declared routes, frameworks, configuration files, deployment steps, and artifacts.
- **Cloud and container platforms:** managed API gateways, load balancers, ingress, service meshes, serverless functions, and workloads.
- **DNS and certificates:** hostnames, subdomains, and certificates associated with API services.
- **Logs and telemetry:** actual requests, calling clients, used routes, authentication errors, and unusual traffic.
- **Business and partner teams:** B2B integrations, vendor APIs, webhooks, and agreed connections.
- **Scoped discovery activities:** checking endpoints within approved scope to find APIs missing from the catalog.

Each source reflects a different view. OpenAPI describes the intended interface but may be outdated; the gateway shows configured routes but may miss endpoints reaching the backend directly; logs show used APIs but do not prove that endpoints absent from logs have been removed. Reconcile multiple sources and retain the evidence source for each record.

### 2.1. Discovering unmanaged APIs

APIs not recorded in the catalog are often called shadow APIs or unmanaged APIs. Legacy APIs still active after a new version is released are often considered residual APIs or zombie APIs. These cases can arise when:

- A team deploys an API under a separate address without registering it with the platform team.
- A new gateway is configured while the legacy backend remains directly reachable.
- An old API version is still used by mobile apps or partners.
- Testing or preview environments are created automatically and left open after testing.
- An administrative endpoint was added during incident handling and forgotten.
- A webhook or callback remains registered on an external system even after the service changed.

When an unknown API is discovered, verify its owner, purpose, environment, data, and access scope before deciding to keep, restrict, or retire it. Do not automatically block an endpoint serving a critical business flow without assessing impact and coordinating with the owner. For clearly dangerous exposure, handle according to the organization's emergency response or control procedures.

## 3. Classifying APIs by exposure and purpose

Classification helps choose appropriate controls and owners. A practical classification is based on who can call the API and its role.

| API category | Characteristics | Control points |
|---|---|---|
| Public API | Reachable from the Internet, intended for external users or developers | Appropriate authentication, rate limiting, input validation, abuse management, and version publishing |
| Partner API | Intended for partners or organizational customers | Partner identity, permission scopes, data agreements, credential rotation, and usage tracking |
| Internal API | Only for services or users within the network/organization | Workload identity verification, per-service authorization, network segmentation, and monitoring |
| Administrative API | Performs admin operations or critical config changes | Special privileges, strong authentication, privileged access control, auditing, and approvals |
| Machine-to-machine API | Called by workloads, jobs, or automated systems | Workload identity, short-lived credentials where feasible, scope limits, and secrets management |
| Event callback / webhook | Receives or sends events between systems | Source verification, signatures, replay protection, destination control, and retry handling |

An API can belong to multiple categories depending on deployment. For example, a public API may have separate admin endpoints; an internal API may be called from multiple cloud accounts. Therefore, record exposure per access point and sensitive endpoint rather than applying a single broad label to the whole service.

## 4. Assigning API ownership

Every API needs an accountable owner for changes, vulnerabilities, incidents, or retirement requests. The owner does not have to be the person writing code directly. Responsibilities can be split across roles:

- **Business owner:** confirms business purpose, target consumers, criticality, and ongoing need for the API.
- **Technical owner:** accountable for design, implementation, configuration, operations, and technical remediation.
- **Data owner or data steward:** confirms data classification, processing purpose, access permissions, and retention requirements.
- **Platform/API gateway owner:** manages intermediary infrastructure, shared policies, routing, and telemetry.
- **Security contact:** coordinates risk assessments, control requirements, and remediation of security findings.

One team can hold multiple roles, but the record must show who has decision authority and who executes fixes. An owner value listing only `team-api` is too vague without a contact channel, on-call rotation, or handover process.

When the owning team changes, update the catalog at the same time as the handover. Do not leave a production API running without an accountable team or alert intake mechanism.

## 5. Describing API boundaries and data flows

To evaluate the attack surface, an API record needs to describe both the request path and the data the API processes.

A request typically traverses the client, DNS, CDN or WAF, API gateway, authentication layer, backend service, and data systems. Not every architecture has all these layers; what matters is identifying actual components and trust boundaries at each step.

For each API or endpoint group, record:

1. **Caller source:** browser, mobile app, partner, internal workload, or admin system.
2. **Entry point:** hostname, path, method, protocol, gateway, or ingress.
3. **Identity:** user, client application, service account, or workload identity.
4. **Permissions:** scopes, roles, policies, and object-level permission checks.
5. **Input data:** parameters, payloads, files, headers, and caller-controllable data.
6. **Output data:** information returned, modified, or emitted via events.
7. **Targets and dependencies:** services, databases, queues, object storage, or third-party APIs.
8. **Controls:** validation, authorization, rate limits, logging, encryption, and secret protection.

For example, the endpoint `GET /customers/{id}` may be validly authenticated yet still carry risk if the API only checks that the caller is logged in without verifying that they are allowed to read the customer with that specific ID. Thus, the catalog should indicate resource types and object-level authorization rules, especially for APIs reading or modifying sensitive data.

Do not record tokens, passwords, private keys, or real personal data in the catalog. Record only credential types, secret storage locations, related identities, and rotation methods. API documentation should use simulated or sanitized data.

## 6. API asset record template

An API record can use the following fields. Organizations may extend or tailor it to their platform, but should keep identifiers, owners, exposure, data, authentication, dependencies, and lifecycle status consistent.

| Field | Meaning | Example |
|---|---|---|
| api_id | Stable identifier | orders-api-v2 |
| service_name | Business service | Orders |
| base_url | Normalized access point | https://api.example.test/v2 |
| protocol | Protocol | HTTPS |
| api_style | API style | REST |
| environment | Environment | production |
| exposure | Access scope | partner |
| business_owner | Business owner | commerce-product |
| technical_owner | Technical team | team-orders |
| authentication | Authentication mechanism | OAuth 2.0 |
| authorization_model | Authorization approach | scope + object-level authorization |
| data_classification | Data classification level | confidential |
| dependencies | Key dependencies | identity-provider, orders-db |
| specification | Interface doc location | OpenAPI path in code repo |
| lifecycle_status | Status | active |
| last_reviewed | Latest review date | 2026-11-28 |

Abbreviated JSON record example:

~~~json
{
  "api_id": "orders-api-v2",
  "service_name": "Orders",
  "base_url": "https://api.example.test/v2",
  "protocol": "HTTPS",
  "api_style": "REST",
  "environment": "production",
  "exposure": "partner",
  "business_owner": "commerce-product",
  "technical_owner": "team-orders",
  "authentication": "OAuth 2.0",
  "authorization_model": "scope-and-object-level",
  "data_classification": "confidential",
  "dependencies": ["identity-provider", "orders-db"],
  "lifecycle_status": "active",
  "last_reviewed": "2026-11-28"
}
~~~

Domain names and teams in the example are illustrative only. Do not use this example as an actual deployment configuration. A good catalog should link API records with interface specifications, gateway configurations, service records, and change management workflows.

## 7. Assessing risk per API

An API's criticality does not depend solely on whether it is public or internal. Combine reachability, permissions granted by the API, processed data, business impact, and control strength.

Key assessment questions:

- Can the API be accessed from the Internet, partners, internal networks, or specific workloads only?
- Are there administrative endpoints or critical state-changing operations?
- Is authentication bound properly to the issuer, audience, client, and identity?
- Is authorization checked at both the function and object levels?
- Does the API accept caller-controlled data, files, URLs, or callbacks?
- Does returned data contain sensitive information or exceed what is necessary?
- Are request rate limits, payload size limits, timeouts, and processing cost limits in place?
- Which services does the API call, and what permissions does the API's identity hold on target systems?
- Is logging sufficient for traceability while avoiding recording credentials or sensitive data?
- Are there legacy versions, undocumented endpoints, or backends reachable directly?

For example, an internal API performing cloud permission provisioning may carry higher risk than a public API returning only public content. A webhook receiving events from a third party can create a critical entry path if signatures are unverified or payloads are used to trigger privileged actions.

Prioritize APIs with one or more characteristics: no owner; unclear-purpose public exposure; weak authentication or authorization; access to sensitive data; administrative privileges; backends reachable bypassing the gateway; or legacy versions remaining active outside plan.

## 8. Managing API versioning and lifecycle

APIs often outlive a single application deployment. Releasing a new version does not automatically eliminate old versions. The catalog should represent the status and relationships across versions.

A reference lifecycle:

1. **Proposed:** API is proposed; purpose, owner, data, and expected consumers are defined.
2. **Designed:** interface, authentication, authorization, data flows, and operational requirements are designed.
3. **Active:** API is deployed, published, and entered into the inventory.
4. **Deprecated:** API still operates, but new integrations are discouraged; consumers are notified of migration plans.
5. **Sunset scheduled:** retirement date, list of affected consumers, and migration path are set.
6. **Retired:** routes, backends, and access permissions are revoked, with verification evidence.

When retiring a version, check gateway routes, ingress, backends, DNS, certificates, client credentials, service accounts, webhooks, developer documentation, and external consumers. If the backend remains directly reachable, removing the gateway route alone is not enough to close the entry point.

Have policies for version support windows, notification lead times, exceptions, and approval authority for extensions. An API with unknown consumers does not mean the API is unused; check logs and consult the owner before revoking.

## 9. Integrating API assets into development and operations workflows

A catalog quickly becomes stale if updated only manually after deployment. Tie API registration and updates to checkpoints in the development lifecycle:

- **At design:** create identifier, declare owner, exposure, data, authentication, permissions, and dependencies.
- **At code review:** check API specifications, new routes, schema changes, and sensitive endpoints.
- **In CI/CD:** verify mandatory metadata, check interface diffs, and validate policies before deployment.
- **At deployment:** sync state from gateway, cloud, and service catalog; record version and environment.
- **In operations:** reconcile observed APIs against the catalog; detect undeclared routes, anomalous traffic, and permission changes.
- **At retirement:** track consumers, revoke entry points and credentials, and verify the backend is no longer reachable unexpectedly.

Some controls can be automated, such as rejecting a production API deployment missing owner or exposure metadata, alerting when new public routes appear, or detecting a backend directly reachable outside the gateway. Automated rules need exception handling and clear owners to avoid disrupting legitimate changes.

## 10. API inventory quality metrics

Use the following metrics to evaluate API asset management capability:

- **API ownership rate:** active APIs with verified business owner and technical owner out of total verified APIs.
- **Catalog coverage:** percentage of APIs observed from gateways, cloud, or logs that are reconciled with the catalog.
- **Current documentation rate:** active APIs whose specifications and versions match deployment.
- **Data and exposure classification rate:** indicates capability to scope risk.
- **Number of shadow APIs and zombie APIs:** active interfaces that are unmanaged or past retirement deadlines.
- **Time to resolve unowned APIs:** from discovery to verification and accountability assignment.
- **Percentage of end-of-support versions still active:** reflects lifecycle management quality.
- **Verified finding rate:** helps assess discovery source reliability and handling workflow.

Review metrics by criticality and environment. High coverage does not guarantee APIs are well protected if metadata is inaccurate or owners do not actively take responsibility. Periodically sample records to verify the catalog matches actual configurations and traffic.

## 11. API asset review checklist

When adding or reviewing an API, verify:

- [ ] The API has a stable identifier, name, purpose, and clear version.
- [ ] Hostname, base path, routes, protocol, and environment are recorded.
- [ ] Exposure is defined per access point.
- [ ] Accountable business owner, technical owner, and contact channel are assigned.
- [ ] Authorized users, clients, or workloads are identified.
- [ ] Authentication mechanism, scopes, roles, and object-level permission checks are described.
- [ ] Received, returned, and modified data types are classified.
- [ ] Gateway, backend, database, queue, and third-party APIs are recorded as dependencies.
- [ ] Specifications match the deployed version.
- [ ] Logging, monitoring, request limits, and error handling fit the risk level.
- [ ] No secrets or real sensitive data appear in the catalog or API docs.
- [ ] Review date, lifecycle status, and legacy version retirement plan exist.
- [ ] APIs observed in live systems are reconciled against the catalog.

API assets are a vital part of the attack surface because every interface creates an interaction path with system data and functionality. A complete inventory must combine access points, versions, exposure, identities, permissions, data, dependencies, and ownership. When the catalog stays updated alongside development and operations workflows, organizations can spot unmanaged APIs, prioritize controls on the right interfaces, and safely retire versions that are no longer needed.
