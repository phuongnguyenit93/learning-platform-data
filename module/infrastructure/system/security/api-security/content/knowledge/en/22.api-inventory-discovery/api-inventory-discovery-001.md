# Improper Inventory Management

An organization may well protect the endpoints that the development team knows about, yet still expose data through a legacy API, a forgotten staging hostname, an unretired mobile API version, or a partner service running outside management processes. This is the problem of **Improper Inventory Management**: the organization lacks a complete, accurate, and continuously maintained API catalog, so it does not know the full API surface that exists, who owns it, which environment it serves, or how it should be protected.

An API inventory is not just a list of URLs. A useful inventory must link hosts, endpoints, methods, versions, environments, owners, processed data, authentication mechanisms, dependencies, documentation, and lifecycle states. API discovery is the process of finding and verifying existing APIs; inventory management is the process of managing discovery results, updating changes, resolving discrepancies, and decommissioning end-of-life APIs.

In API Security, you cannot apply authentication, authorization, validation, monitoring, or testing to an API that the organization does not know exists. Therefore, inventory management is the foundation for controlling every endpoint, data object, and business flow across the entire system.

After this lesson, readers will be able to:

- Explain the risks when an API catalog is incomplete, outdated, or lacks an owner.
- Distinguish between API discovery, inventory management, and vulnerability scanning.
- Discover APIs from gateways, DNS, cloud, service meshes, source code, CI/CD, and runtime traffic.
- Identify shadow APIs, zombie APIs, legacy API versions, and out-of-process APIs.
- Build metadata and API lifecycle management processes.
- Reconcile the inventory against running systems, handle discrepancies, and perform continuous testing.

## 1. What is Improper Inventory Management?

Inventory management is maintaining an authoritative source of information about the APIs that an organization owns, operates, uses, or provides to third parties. The inventory must reflect the actual runtime state rather than only the initial design.

At a minimum, an API inventory should answer:

1. Through which hostnames, base paths, and endpoints is the API accessed?
2. What methods, versions, and request/response schemas exist?
3. Does the API belong to production, staging, development, test, or a partner environment?
4. Which team owns the API, who is responsible for operations, and who approves changes?
5. What types of data does the API process, and does it handle personal or sensitive data?
6. By what mechanisms does the API authenticate and authorize? Does it enforce object/property-level authorization?
7. Which services, databases, message brokers, or external providers does the API depend on?
8. Is the API in draft, active, deprecated, retired, or unknown state?
9. Where are the documentation, SLA, review date, and deprecation/end-of-support plan?

An endpoint list consisting only of URLs is insufficient for managing risk. For example, `api.example.com/v1/users` and `staging-api.example.com/v1/users` may share the same path but differ in environment, data, access permissions, and protection level. An internal endpoint may not appear in an API gateway yet still be accessed directly via a load balancer or service mesh.

### 1.1. Types of APIs to inventory

The inventory should cover categories appropriate to the organization's architecture:

- Public APIs for external applications or partners.
- Private/internal APIs between services.
- Partner APIs and APIs provided by third parties.
- Admin, operations, support, and diagnostic APIs.
- Mobile APIs, web backends/BFFs, and device/IoT APIs.
- Webhooks, callbacks, event ingestion, and data-receiving endpoints.
- GraphQL, gRPC, WebSocket, and other RPC interfaces if within management scope.
- APIs in staging, development, test, sandbox, and ephemeral environments.
- Legacy APIs, still-active older versions, or undocumented endpoints.

Do not inventory only APIs passing through a single API Gateway. Direct access paths, secondary hosts, separate ingresses, serverless functions, and services deployed by other teams can all create attack surface.

## 2. Why does an incomplete inventory create security risks?

When an organization does not know which APIs exist, security controls may cover only part of the system.

### 2.1. Shadow APIs

A shadow API is an API that is in use but is unmanaged or does not appear in the official inventory. The API may have been created by a product team, integration team, or contractor without the central security process knowing about it.

For example, a team deploys an `/internal/export-all` endpoint to support customer support. The endpoint is published on a separate hostname, bypasses the standard gateway, lacks a clear owner, and returns large volumes of data. Even though the functionality was originally intended for internal use only, a network misconfiguration can expose the endpoint to the Internet.

### 2.2. Zombie APIs

A zombie API is an API or API version considered legacy and no longer supported, yet it is still running or reachable. For instance, an application has moved to `/v3`, while `/v1` remains active to support a forgotten legacy client.

Older versions may lack newer controls such as object authorization, validation, rate limiting, or logging. If production data is still accessible through that version, attackers can choose the weaker path.

### 2.3. APIs without an owner or documentation

Lacking an owner delays patching, credential rotation, policy changes, and API retirement. Outdated documentation can direct developers to unprotected endpoints or miss active endpoints.

### 2.4. Environment drift

Staging or development environments may contain production data, shared credentials, or looser security configurations. A sandbox hostname exposed to the Internet can also become an entry point. The inventory needs to reflect the actual environment and enforce corresponding data and credential controls.

### 2.5. Untracked third-party dependencies

APIs calling third-party services may transmit customer data, tokens, or identifiers externally. If the inventory does not record the provider, shared data, credentials, and integration owner, the organization will struggle to assess risk when a provider changes an API, deprecates a version, or suffers an incident.

## 3. Distinguishing discovery, inventory, and vulnerability scanning

These three activities are related but serve different purposes:

| Activity | Objective | Output |
|---|---|---|
| API discovery | Find existing hosts, services, endpoints, and API interfaces | List of findings, sources, and confidence levels |
| API inventory management | Verify, classify, assign owners, track lifecycle and discrepancies | An authoritative, continuously updated catalog |
| API security testing/scanning | Assess misconfigurations, authentication, authorization, validation, and vulnerabilities | Findings, risk severity, and remediation plan |

Discovery does not prove an API is secure. A complete inventory does not mean every endpoint has been tested either. Conversely, scanning an outdated URL list for vulnerabilities may miss all new APIs or shadow APIs.

A sound workflow connects all three activities: discovery finds assets, inventory establishes ownership and scope, and testing assesses risk on known assets. Test results and deployment changes in turn update the inventory.

## 4. Sources for discovering APIs

No single source sees every API. Design sources, deployment sources, and runtime signals should be combined.

### 4.1. API Gateway, ingress, and load balancers

Export routes and configurations from API Gateways, ingress controllers, reverse proxies, and load balancers. These sources help identify public hosts, routes, methods, upstream services, authentication policies, and rate limits.

Limitation: APIs can bypass the gateway via load balancer addresses, directly exposed services, another ingress, or legacy hostnames. Cross-checking against DNS/cloud and actual traffic is required.

### 4.2. DNS, certificates, and domain inventory

Cross-check DNS zones, subdomains, CNAMEs, wildcard records, certificate inventories, and domain management systems. Names such as `api`, `api-v2`, `staging-api`, `mobile-api`, and `partner-api` may indicate hosts that need verification.

A DNS record or certificate does not by itself prove an active API exists; they are discovery signals. You must verify the owner, destination target, service status, and access permissions. Certificate Transparency can help detect public hostnames issued certificates, but it does not replace an internal domain inventory or endpoint verification.

### 4.3. Cloud and deployment infrastructure

Collect data from cloud asset inventories, container orchestration, serverless functions, service meshes, security groups, firewalls, public IPs, ingresses, and deployment metadata. Check whether services have HTTP/gRPC listeners, public routes, or administrative endpoints.

This source helps detect APIs deployed directly outside the gateway as well as ephemeral environments. Cloud resources should be linked to service owners and repositories to know who is accountable.

### 4.4. Source code, OpenAPI, and CI/CD

Scan repositories for routes/controllers, mapping annotations, OpenAPI/Swagger specifications, GraphQL schemas, gRPC protos, webhook handlers, and HTTP server configurations. Collect artifacts from build/deploy pipelines to know which version is deployed to which environment.

OpenAPI documentation is a useful source but may not match runtime. An endpoint added in code without updating the spec will be missed if you only read documentation. Conversely, the spec may describe an already retired endpoint.

### 4.5. Service mesh and service registry

Service meshes, service discovery, and registries show which services communicate with which services, which ports/protocols are used, and whether mTLS is enabled. This is an important source for non-public internal APIs.

Observed traffic does not always reveal every endpoint: encryption, dynamic routing, message protocols, or infrequent traffic can leave gaps. Combine with source/configuration and service owners.

### 4.6. Runtime traffic, logs, and tracing

Analyze access logs, API gateway logs, distributed traces, WAF telemetry, and network flows to find routes actually being called. Runtime data can uncover undocumented endpoints or legacy hosts still receiving traffic.

Collect only necessary metadata. Do not log tokens, cookies, secrets, or full sensitive payloads just for discovery. Normalize route templates such as `/users/{id}` instead of storing every actual ID.

### 4.7. Client applications and integration documentation

Inspect mobile applications, web bundles, SDKs, endpoint configurations, developer portal documentation, API test collections, and partner guides. Legacy clients may still call an API version that has been removed from official documentation.

Do not treat finding a URL in an application as proof that the API should be public; verify its owner, purpose, and actual status.

## 5. Discovery and verification workflow

A workflow can be implemented in the following steps:

```mermaid
flowchart TD
    A[Collect design, code, cloud, and runtime sources] --> B[Normalize host, route, method, version]
    B --> C[Reconcile against current inventory]
    C --> D{Record already exists?}
    D -->|Yes| E[Check changes and status]
    D -->|No| F[Create API candidate]
    F --> G[Verify owner, environment, and exposure]
    E --> H[Assess policy and data]
    G --> H
    H --> I[Update inventory and risk findings]
    I --> J[Monitor drift and lifecycle]
```

### 5.1. Normalize findings

A single route may appear multiple times across gateways, ingresses, and source code. Normalize by the combination of host/base path, API/service, version, method, and route template. Do not merge two endpoints solely because their paths look the same if they belong to different hosts, environments, or policies.

### 5.2. Verify instead of automatically trusting every candidate

Discovery can generate false positives: a DNS record pointing to a static website, a route in test code that was never deployed, or an old spec no longer running. For each candidate, verify:

- Does the host resolve and belong to the organization or an approved partner domain?
- Which service/upstream handles the request?
- Is the endpoint actually active and which methods does it support?
- What are the environment and exposure: Internet, partner, private network, or local-only?
- Is there an associated owner and repository/deployment?
- Is the API active, deprecated, retired, or undetermined?

Do not automatically call sensitive endpoints or send write payloads solely for verification. Use configuration sources, safe health checks, or approved scoped tests.

### 5.3. Handle candidates with unknown owners

APIs whose owner cannot yet be identified should be marked `UNOWNED` or `NEEDS_REVIEW`, recording the discovery source and verification date. If the API is public or handles sensitive data, escalate it as a high-priority finding for triage. Do not delete a route solely because the owner is unknown; first determine whether any clients or business flows depend on it.

## 6. Designing an operational API inventory

A useful inventory requires sufficient metadata to assess risk and manage lifecycles. Example record structure:

```yaml
apiId: order-api-v2
name: Order API
baseUrl: https://api.example.com/orders
version: v2
environment: production
exposure: public
protocol: HTTPS
ownerTeam: commerce-platform
technicalContact: commerce-oncall
repository: commerce/order-service
specification: openapi/order-v2.yaml
authentication: OAuth2-JWT
authorization:
  functionLevel: true
  objectLevel: true
  propertyLevel: true
dataClassification:
  - customer-personal-data
dependencies:
  - payment-service
  - inventory-service
lifecycle: active
createdAt: 2025-03-01
lastVerifiedAt: 2026-11-01
nextReviewAt: 2027-02-01
```

This is an illustrative example, not a mandatory schema. Do not store secrets or tokens in the inventory. Store references to a secret manager or credential management system if needed.

### 6.1. Recommended metadata groups

| Group | Suggested fields | Purpose |
|---|---|---|
| Identification | API ID, name, domain, base path, protocol | Identify the asset and avoid duplicates |
| Endpoint | Route template, method, version, schema | Know the exact API surface |
| Environment | Production, staging, dev, test, sandbox | Distinguish data and exposure levels |
| Exposure | Public, partner, internal, private | Define the access surface |
| Ownership | Owner team, technical contact, business owner | Establish clear accountability |
| Security | AuthN, AuthZ, mTLS, rate limit, WAF | Understand existing control layers |
| Data | Classification, tenant scope, PII/sensitive data | Prioritize protection and output controls |
| Dependencies | Upstream/downstream, providers, data stores | Understand trust chains and change impact |
| Documentation | OpenAPI, runbook, developer portal | Support development and operations |
| Lifecycle | Draft, active, deprecated, retired, dates | Manage changes and end-of-support |
| Discovery | Source, first seen, last seen, confidence | Trace and verify findings |

### 6.2. API-level and endpoint-level inventory

A single service-level record may contain multiple endpoints with different permissions. For example, `order-api` has `GET /orders/{id}`, `PATCH /orders/{id}`, and `POST /orders/{id}/refunds`; these three endpoints can have different scopes, object authorizations, returned data, and risks.

Link the API/service record to endpoint-level metadata, at least for sensitive or public endpoints. Do not simply apply a single `OAuth protected` label to an entire service and assume every endpoint has the same level of protection.

## 7. Detecting shadow APIs and zombie APIs

### 7.1. Shadow APIs

Common signals:

- Hosts or routes appearing in runtime traffic that are absent from OpenAPI or the inventory.
- Cloud load balancers/public IPs with HTTP listeners not attached to an API gateway.
- New DNS records or certificates appearing without an owner.
- Controllers/routes in a repository being deployed without the pipeline publishing a spec.
- Admin/debug/metrics endpoints exposed via a public host.
- A team or vendor creating an API for rapid integration outside the registration process.

When detected, verify the owner, data, exposure, auth policy, and dependent clients. If the API is unapproved, execute a plan to restrict access or retire it in a controlled manner; avoid abruptly shutting down an endpoint serving critical transactions without an impact assessment.

### 7.2. Zombie APIs and legacy versions

Zombie APIs can be identified through:

- Older versions still receiving requests in access logs.
- DNS/ingress/deployments still existing even though documentation marks them retired.
- Older mobile apps or SDKs still hard-coding the endpoint.
- Credentials or client registrations for older versions not yet revoked.
- Legacy APIs without an owner still accessing production data.

Do not just remove the record from documentation. Disable the route, revoke credentials, remove related DNS/ingress entries, update clients, and verify no legitimate traffic remains. If it must be kept temporarily for legacy clients, document the owner, justification, deadline, and compensating protections.

### 7.3. Debug and operations APIs

Health, metrics, actuator, debug, profiling, or administrative control endpoints can leak information or allow system modifications. They must be inventoried as real APIs, with verified exposure, authentication, network policy, and access permissions. Never assume an endpoint will not be found simply because it is absent from public documentation.

## 8. Managing API versions and lifecycle

Every API needs a clear lifecycle state:

| State | Meaning | Management requirement |
|---|---|---|
| `DRAFT` | In design/unreleased | Has owner, schema, and review before deployment |
| `ACTIVE` | Actively supported | Has monitoring, tests, documentation, and security owner |
| `DEPRECATED` | End-of-support announced | Has deadline, migration path, and tracking of remaining clients |
| `RETIRED` | Decommissioned | Routes/credentials/DNS disabled or revoked; inventory retains history |
| `UNKNOWN` / `UNOWNED` | Unverified or lacks owner | Triage, verify, and assign an accountable owner |

A deprecation plan should specify:

- Affected versions/endpoints and announcement date.
- Replacement version and migration guide.
- Remaining clients/partners using it and contact methods.
- Cutoff date for stopping requests or support.
- How credentials, DNS, routes, certificates, and stored data will be handled.
- Accountable person and exception process if an extension is required.

Do not treat `deprecated` as safe to ignore. A deprecated API is still active and must still maintain authentication, authorization, logging, patching, and testing until it is truly retired.

## 9. Integrating inventory into the development lifecycle

The inventory should not be a spreadsheet updated manually once a year. Integrate API management into design and deployment workflows:

1. **Design:** create the API ID, owner, contract, data classification, auth policy, and lifecycle state before implementation.
2. **Code:** inspect routes/controllers and OpenAPI specs to detect endpoints missing from the contract.
3. **CI:** validate schemas, detect breaking changes, new endpoints, new methods, and missing security configurations.
4. **Deploy:** pipelines update the version, host, environment, owner, and deployment timestamp in the inventory.
5. **Runtime:** discovery from gateways/cloud/traffic reconciles against the inventory to detect drift and shadow APIs.
6. **Review:** owners periodically confirm details, review data/permissions, and update deprecation/retirement plans.

For example, a CI gate can reject deployment when:

- A new route lacks a corresponding OpenAPI spec or metadata.
- A public endpoint lacks an owner or data classification.
- An administrative endpoint is configured as public against policy.
- Changes to auth requirements or response schemas have not been reviewed.
- An older API version lacks a deprecation plan while a replacement version has already been released.

Gates must fit the architecture without creating unmanageable exceptions. For internal endpoints or dynamic routes, additional metadata can be required instead of forcing every route to have a public spec.

## 10. Inventory reconciliation and drift detection

Discovery should run continuously or on an appropriate schedule. Compare new candidates against the inventory to classify them:

- **New API:** a host/route discovered without an existing record.
- **Changed API:** method, schema, host, version, auth, or exposure has changed.
- **Missing API:** record is still active, but no deployment/traffic is observed; verify before retiring.
- **Unowned API:** no owner has been found yet.
- **Unexpected exposure:** an internal API appears on the Internet or an unexpected host.
- **Zombie candidate:** a retired API still resolves, receives traffic, or retains a deployment.

Do not retire an API merely because no traffic is seen over a short period. Infrequently used endpoints such as account recovery, month-end reporting, or partner callbacks may not appear regularly. Combine deployment state, owner confirmation, client inventory, business schedules, and traffic over a sufficiently long window.

Each finding should include its discovery source, evidence, first/last seen timestamps, confidence, and assigned owner. This enables evidence-based triage rather than generating duplicate alerts.

## 11. Connecting inventory to API Security

An inventory only delivers security value when it helps identify and apply the right controls to each API.

### 11.1. Authentication and authorization

Record whether the API uses OAuth/JWT, API keys, mTLS, sessions, or another mechanism. At the endpoint level, identify scopes/roles, object authorization, property authorization, and tenant boundaries. An internal API still needs authorization; network location does not replace object-level permissions.

### 11.2. Data and output

Classify endpoints by processed data: public, internal, confidential, personal, or regulated. Note endpoints returning sensitive data, export/download endpoints, and webhooks sending data externally. Use the inventory to identify where masking, encryption, auditing, and retention are needed.

### 11.3. Validation and resource consumption

Flag endpoints accepting URLs, files, batches, complex queries, or large payloads because they can introduce SSRF, injection, or resource exhaustion. Verify body limits, pagination, timeouts, rate limits, quotas, and retry policies.

### 11.4. Dependencies and credentials

Record downstreams, providers, credential owners, and data flows. Do not store raw secrets in the inventory; store references to secret management systems. APIs calling third parties must document host allowlists, credential scopes, transmitted data, and revocation procedures when integrations are retired.

### 11.5. Testing and monitoring

Link API records to test suites, security assessments, alerts, runbooks, and review schedules. When a new API is discovered, add it to the backlog for verifying authentication, object/property authorization, validation, SSRF, rate limits, and logging.

## 12. Example: detecting a still-active legacy API

Suppose the inventory records `orders-v3` as active and `orders-v1` as retired. Runtime discovery still observes requests to `https://legacy-api.example.com/v1/orders/{id}`.

Handling procedure:

1. Verify which production service the host and route still point to.
2. Identify whether traffic comes from a mobile app, SDK, partner, or unknown source.
3. Check whether the v1 endpoint enforces the same authentication, object authorization, property filtering, rate limiting, and auditing as v3.
4. Compare returned data and schema differences; identify whether sensitive fields or legacy policies exist.
5. Assign an owner and notify remaining clients to migrate to v3.
6. Set a deprecation deadline, monitor traffic, and manage approved exceptions.
7. Once no valid dependencies remain, disable the route, revoke credentials, remove DNS/ingress entries if appropriate, and verify the endpoint is no longer reachable.
8. Update the inventory to `RETIRED`, storing the timestamp and verification evidence.

If the v1 endpoint has a critical vulnerability, immediate access restrictions may be required while coordinating migration. Decisions must weigh risk severity against service impact; never leave a legacy API open solely because unidentified clients remain.

## 13. Inventory testing and evaluation metrics

Testing an inventory is not just checking whether a file has records. You must verify that the catalog reflects actual assets and helps detect changes.

| Test | Execution method | Expected result |
|---|---|---|
| Endpoint in code without spec | Add a test route in a branch | CI detects the unregistered route |
| Public host outside gateway | Create a cloud/ingress fixture bypassing the gateway | Discovery finds it and creates a candidate |
| Legacy API version still receiving traffic | Send test requests to a deprecated version | Drift detection raises an alert |
| API without an owner | Remove the owner in a test inventory fixture | Marked unowned with a triage ticket |
| Staging exposed publicly | Change staging exposure in a test config | Finding raised for unexpected exposure |
| Spec mismatches runtime | Add an actual method absent from the spec | Contract/runtime diff detects it |
| Retired API still deployed | Keep the route active after changing lifecycle state | Retirement verification fails |
| Infrequently used API | No traffic during a short window | Not automatically retired without owner verification |
| Secret in metadata | Insert a token-like dummy value in a fixture | Secret scanning detects it; raw credentials are not stored |

Useful metrics:

- Percentage of active APIs with a confirmed owner.
- Percentage of APIs with up-to-date OpenAPI/schemas or documentation.
- Percentage of public endpoints with data classification and an auth policy.
- Number of new shadow APIs and mean time from discovery to triage.
- Number of zombie/deprecated APIs still receiving traffic or still deployed.
- Number of APIs with unknown environment, owner, or exposure.
- Percentage of APIs with security tests, runbooks, and valid review dates.
- Number of discrepancies between runtime discovery and inventory by source.

Metrics must be interpreted alongside risk severity. Having many APIs does not necessarily make an organization insecure; the problem is APIs without owners, classification, or commensurate protection.

## 14. API inventory management checklist

- [ ] A centralized inventory source exists with an owner accountable for maintaining it.
- [ ] Public, internal, partner, admin, webhook, mobile, and non-production APIs are collected.
- [ ] Discovery combines gateways, DNS, cloud, source code, CI/CD, service meshes, and runtime traffic.
- [ ] Each API has a clear host, route, method, version, environment, and exposure.
- [ ] Each API has an owner, contact, repository, documentation, and lifecycle state.
- [ ] Data classification and authentication/authorization metadata are present.
- [ ] Links to upstreams/downstreams, providers, and credential references exist; no raw secrets are stored.
- [ ] Detection covers shadow APIs, zombie APIs, debug endpoints, and unexpected hosts.
- [ ] A deprecation/retirement process exists with an owner, deadline, and migration path.
- [ ] Runtime discovery is reconciled against the inventory to detect drift.
- [ ] CI/CD checks new routes, contracts, exposure, and security metadata.
- [ ] APIs without an owner or with undetermined status are routed to triage.
- [ ] Retirement verifies traffic, dependent clients, routes, DNS, credentials, and deployments.
- [ ] The inventory is reviewed periodically with update evidence.

## Conclusion

Improper Inventory Management occurs when an organization lacks full visibility into which APIs exist, who owns them, where they run, and what data they process. Discovery must combine design sources, source code, cloud, DNS, gateways, and runtime; the inventory must standardize metadata, ownership, security policies, and lifecycles; and testing must verify that the catalog matches reality. Only when shadow APIs, zombie APIs, and environment drift are detected early can an organization apply authentication, authorization, validation, resource limits, data protection, and monitoring across the entire API surface.
