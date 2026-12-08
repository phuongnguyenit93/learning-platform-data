# Endpoint, Version, and Owner Catalog

An API inventory is a controlled catalog of the APIs that an organization provides, consumes, or operates. This catalog must show which endpoints exist, where they are deployed, which version they belong to, who is accountable, who is allowed to call them, what data is processed, and what their current lifecycle state is. Without a reliable inventory, an organization struggles to know its real attack surface, retire legacy APIs, and identify accountable owners during an incident.

A list pulled solely from OpenAPI/Swagger is usually insufficient. Documentation can miss legacy routes, internal endpoints, or dynamically generated APIs; a gateway may not observe services called directly; runtime logs only show what was called during the collection window. Therefore, discovery must combine contracts in source code, deployment/gateway configurations, and runtime observations alongside ownership information. Every endpoint and version must have a specific owner, lifecycle status, and clear update process.

## 1. What is an API inventory and what does it manage?

An API inventory is a centralized data source describing the API surface in a structure that can be searched, reconciled, inspected, and automated. It is not merely developer documentation; it is also input for security reviews, change management, incident response, access control, compliance, and legacy version retirement planning.

Distinguish between object levels:

- **API product/service:** an API service or product with a business purpose, such as Customer API or Billing API.
- **API version:** a contract or version with its own lifecycle, such as v1, v2, or a media type version.
- **Endpoint/route:** an exposed path or route, such as `/api/v2/customers/{customerId}`.
- **Operation:** a specific action on a route, typically a combination of HTTP method and path, such as `GET /api/v2/customers/{customerId}`.
- **Deployment/instance:** where the operation actually runs, such as a production gateway, internal ingress, region, or cluster.
- **Consumer/client:** the application, partner, service, or user group calling the API.

Do not collapse everything into a single API name. The same path can have multiple methods with different permissions; the same version can be deployed across multiple environments; one API product can contain many operations and multiple responsible owners.

### 1.1. Inventory scope

Depending on the architecture, the inventory should cover:

- Public, partner, and internal REST/HTTP APIs.
- GraphQL endpoints, schemas, queries/mutations, and sensitive resolvers.
- gRPC services/methods and protobuf contracts.
- WebSockets, Server-Sent Events, and real-time protocols.
- Inbound and outbound webhook/callback endpoints.
- Administrative, operational, debug, detailed health, and support APIs.
- Legacy APIs, legacy endpoints, undocumented routes, or routes called only by legacy apps.
- Async APIs, message-driven interfaces, and consumer/producer contracts if they form an integration surface.
- Endpoints exposed through multiple gateways, ingresses, load balancers, or service meshes.

The inventory should clearly record the interface type and management boundary. For example, a message topic is not an HTTP endpoint, yet it can still be an interface carrying sensitive data, an owner, and access permissions that must be governed in a unified API/interface catalog.

## 2. Why is an endpoint, version, and owner catalog needed?

### 2.1. Seeing the actual attack surface

Every endpoint is a callable entry point. If an organization does not know which endpoints are running, it may overlook:

- Administrative routes exposed to the Internet.
- Legacy endpoints still accepting weak tokens or weak authentication mechanisms.
- Unsupported versions still holding sensitive data.
- Internal APIs reachable directly, bypassing gateway policies.
- Test/debug endpoints accidentally deployed to production.
- Routes added without security review or an owner.

### 2.2. Identifying accountability

When an insecure endpoint is found, you must know who has authority to fix it, who understands the business logic, who approves changes, and who decides to deprecate it. If only a generic team name or the email of a departed employee is listed, ownership is not reliable enough.

### 2.3. Managing versions and dependent consumers

An older version may still be used by mobile apps, partners, or other services. Shutting it down immediately can cause outages; keeping it indefinitely prolongs risk. An inventory helps identify consumers, traffic, owners, and sunset dates prior to removal.

### 2.4. Reconciling security policies against deployment

The inventory enables reviewing endpoints by data and functionality:

- Which endpoints handle PII, financial data, or secrets?
- Which endpoints require MFA/step-up, scopes, or object-level authorization?
- Which endpoints allow uploads, exports, URL fetching, or bulk operations?
- Which endpoints are public, partner-only, internal, or admin-only?
- Which endpoints lack rate limits, auditing, or request size limits?

API security cannot be thoroughly assessed without knowing which APIs exist and who is accountable for them.

## 3. Minimum data fields for the inventory

Design the inventory schema with required fields, optional fields, and evidence sources. The table below provides a reference field set.

| Group | Field | Meaning |
|---|---|---|
| Identification | API ID, service name, endpoint ID | Stable identifier keys, independent of display names |
| Contract | Path, method, operationId, protocol | Describes the specific operation |
| Version | Version, versioning scheme, contract reference | Version and how versioning is represented |
| Environment | Environment, region, base URL, deployment | Where the API is running |
| Exposure | Public, partner, internal, admin | Network scope and consumer group |
| Authentication | Auth scheme, issuer/client identity | Authentication mechanism |
| Authorization | Scope, permission, role, object policy | Required permissions and data scope |
| Data | Data classification, input/output fields | Types of data accepted and returned |
| Operations | Rate limit, timeout, body/page/batch limit | Resource limits |
| Ownership | Business owner, technical owner, security contact | Accountable people/teams |
| Consumer | Client, application, partner, dependency | Who is consuming the API |
| Lifecycle | Draft, active, deprecated, sunset, retired | Lifecycle state |
| Governance | Created date, last reviewed, next review | History and review cadence |
| Evidence | Source, observed date, confidence | Discovery source and confidence level |

### 3.1. Stable identifiers

Use stable IDs for API services and operations. Paths can change during refactoring; display names can change; `operationId` values can also be edited in specs. A mature inventory needs historical mapping to recognize whether an endpoint was renamed or replaced.

Example convention:

- API ID: `customer-profile-api`
- Operation ID: `customer-profile-read`
- Version: `v2`
- Environment: `production`

Do not use a production URL as the sole unique key because hostnames, regions, or gateways can change while the operation remains the same API contract.

### 3.2. Owner is not just a name field

Separate at least:

- **Business owner:** accountable for purpose, data, and business decisions.
- **Technical/service owner:** accountable for implementation, operations, bug fixes, and deployment.
- **Security contact:** point of contact for security reviews, vulnerabilities, and incidents.
- **Platform/API governance owner:** maintains standards, the catalog, lifecycles, and approval workflows.

One person may hold multiple roles in a small team, but responsibilities must be explicit. Record team names and stable contact channels alongside individuals so the inventory does not go stale during personnel changes.

### 3.3. Data sources and confidence

Each record should capture the discovery source, observation timestamp, and confidence level. For example:

- Contract in repository: confirms declared intent/contract.
- Gateway route: evidence that the endpoint is exposed through that gateway.
- Runtime telemetry: evidence that the endpoint received requests during the observation window.
- Cloud/ingress config: evidence of a configured deployment or hostname.
- Owner confirmation: business and accountability confirmation.

Do not equate "declared" with "running", or "observed requests" with "authorized to exist". The inventory must keep these states distinct.

## 4. Discovering APIs from multiple sources

No single source discovers every API. Combine multiple techniques and reconcile results periodically.

### 4.1. Contract-first: OpenAPI and AsyncAPI

Collect OpenAPI specifications from repositories and build artifacts:

- Parse server/base URLs, paths, methods, and `operationId` lists.
- Read security schemes, scopes, request/response schemas, and tags.
- Identify versions, deprecated operations, and contact/owner details if present.
- Verify whether the spec is published or deployed to the corresponding environment.
- Compare contracts across releases to detect added, removed, or modified operations.

For event-driven interfaces, AsyncAPI or schema registries can provide channels, messages, operations, producers/consumers, and schemas. Contract-first helps clarify what an API intends to provide, but it does not detect routes created outside the contract or runtime configurations differing from the spec.

### 4.2. Source code and build artifact analysis

Discovery can examine:

- Controller/route annotations and router configurations.
- API gateway plugins/configs, route registries, and framework mappings.
- GraphQL schemas and resolver registrations.
- gRPC service registrations and reflection if enabled.
- WebSocket handlers and event subscriptions.
- Generated client/server stubs and API specifications packaged inside build artifacts.

Static scanning can uncover routes lacking specs, but false positives must be handled: internal routes in test suites, unbuilt code, or unregistered handlers are not necessarily running endpoints.

### 4.3. Gateway, ingress, and service mesh

Collect routes from all API gateways, reverse proxies, ingress controllers, and service meshes. Record:

- Hostname/base path and upstream service.
- Method/path matching.
- Gateway authentication/authorization policies.
- Rate limits, body limits, and timeouts.
- Public/private exposure.
- Whether routes bypass the gateway or are exposed directly.

A gateway inventory may miss endpoints accessed only via internal load balancers, service-to-service networks, or direct service ports. Cross-check against service registries, deployments, and network exposure.

### 4.4. Runtime discovery

Observe access logs, tracing, API gateway analytics, and service telemetry to detect operations actually being invoked. Runtime data can reveal:

- Host, method, route template, status code, and consumer/client.
- Traffic volume by version, tenant, or environment.
- Rarely used endpoints, unowned endpoints, or anomalous traffic.
- Clients still calling deprecated versions.
- Routes being called that do not appear in the contract.

Do not record raw URLs containing tokens or PII in the inventory. Normalize to route templates, redact query strings, and use controlled identifiers. Distinguish route templates from concrete paths so dynamic IDs do not generate millions of records.

Runtime discovery does not prove that an endpoint with no observed traffic does not exist. A route might only be called during month-end batches, emergency procedures, or seasonal legacy applications.

### 4.5. DNS, certificates, and cloud resources

Hostnames and service exposure can be found from DNS zones, certificate inventories, cloud load balancers, container ingresses, Kubernetes services/ingresses, and service registries. These sources help detect overlooked API hosts, though a hostname alone does not reveal exact paths, methods, or contracts.

### 4.6. Consumers and applications

Collect client lists from OAuth client registries, API key registries, mobile/web applications, partner integrations, service dependencies, and onboarding documentation. Link consumers to the versions and operations they use when telemetry allows.

Do not infer all consumers solely from API keys because a single key can be improperly shared. Identify individual clients and confirm owners.

## 5. Discovery and data consolidation workflow

A workflow can be implemented in the following steps:

1. **Collect:** gather contracts, route configs, deployments, gateways, runtime telemetry, client registries, and owner metadata.
2. **Normalize:** standardize protocols, hostnames, base paths, versions, methods, and route templates.
3. **Identify:** match records by API/service ID and operation ID; maintain relationships among aliases, gateway routes, and upstream operations.
4. **Reconcile:** detect operations present in runtime but missing contracts, undeployed contracts, unexpectedly exposed routes, and unowned versions.
5. **Verify:** send discrepancies to technical/business owners for confirmation.
6. **Classify:** evaluate exposure, data, permissions, criticality, and lifecycle state.
7. **Remediate:** add documentation/owners, close unnecessary routes, fix policies, or plan deprecation.
8. **Monitor:** run discovery periodically and in CI/CD whenever changes occur.

### 5.1. Inventory flow diagram

~~~mermaid
flowchart TD
    A[OpenAPI / AsyncAPI / source] --> D[Normalize and correlate]
    B[Gateway / ingress / service mesh] --> D
    C[Runtime logs / traces / DNS / cloud] --> D
    E[Client registry / owner metadata] --> D
    D --> F[API inventory catalog]
    F --> G[Security and lifecycle review]
    G --> H{Gap or risk found?}
    H -->|Yes| I[Assign owner and remediation]
    H -->|No| J[Periodic review]
    I --> J
    J --> D
~~~

### 5.2. Detecting critical discrepancies

| Discrepancy | Possible meaning | Action |
|---|---|---|
| Runtime route missing from OpenAPI | Shadow/undocumented API or outdated spec | Verify owner, contract, and exposure |
| In OpenAPI but unseen in runtime | Undeployed API, unused, or scheduled-only | Verify deployment and consumers before retiring |
| Gateway route without service owner | Orphaned route or wrong mapping | Assign owner or remove route after verification |
| Service has public ingress but inventory says internal | Misclassified exposure | Investigate network path and fix configuration |
| Production running a different version than catalog | Drift between release and inventory | Sync metadata, assess compatibility/security |
| Consumer using a sunset version | Unmigrated dependency | Contact consumer owner and execute migration |
| Endpoint lacks a clear auth policy | Missing control or documentation | Security review and verify runtime behavior |

## 6. Managing API versions

Versioning enables controlled contract changes. However, versioning does not automatically create a security boundary; every version must have appropriate authentication, authorization, data scope, rate limits, and ownership.

### 6.1. Ways to represent versions

| Method | Example | Points to note |
|---|---|---|
| URL path | `/api/v1/orders` | Easy to observe in routes/gateways; version is tied to path |
| Query parameter | `/api/orders?version=1` | Easily overlooked in caching/routing if misconfigured |
| Custom header | `API-Version: 1` | Harder to observe in logs unless headers are logged appropriately |
| Media type | `Accept: application/vnd.example.v2+json` | Version tied to representation; requires handling content negotiation |

Choose a consistent convention and record it in the inventory. If an API is not versioned in the URL, still record the contract version and how clients select versions.

### 6.2. Version is not synonymous with deployment

One contract version can run across multiple regions or clusters. Conversely, one deployment may temporarily support multiple versions. The inventory should link versions to specific deployments rather than merely stating "API v2 exists".

### 6.3. Compatibility and breaking changes

Changes that can affect consumers include:

- Removing or renaming fields/operations.
- Changing field data types or semantics.
- Changing required/optional status, validation, or enums.
- Changing authentication, scopes, or permissions.
- Changing pagination, error formats, rate limits, or semantics.
- Changing returned data or object/tenant access permissions.

Security changes can also be breaking changes: for example, narrowing scopes or requiring MFA can break older consumers. Evaluate both compatibility and the risk of retaining legacy behavior.

### 6.4. Deprecation and sunset

Each version should have a clear status:

- **Draft:** in design, not permitted for production use.
- **Active:** supported and owned.
- **Deprecated:** new consumers discouraged; migration window underway.
- **Sunset scheduled:** end-of-support date publicly announced.
- **Retired:** route removed or blocked across all managed environments.

When deprecating:

1. Identify consumers currently using the version.
2. Notify owners with a migration guide and deadline.
3. Monitor traffic by client/version.
4. Provide migration support or a compatibility layer if needed.
5. Block onboarding of new consumers if policy requires.
6. Remove routes and related credentials/policies once no dependencies remain.
7. Update the inventory and archive retirement evidence.

Do not mark an API retired solely because traffic is zero for a few days. Consider business cycles, batch schedules, backup/DR, and consumers lacking telemetry.

## 7. Managing owners and accountability

Every API service and critical operation needs an accountable owner. Ownership is not merely contact info; it ties directly to operational and risk decisions.

### 7.1. Owner roles

| Role | Responsibility |
|---|---|
| Business owner | Purpose, data, users, and business impact |
| Technical/service owner | Code, deployment, availability, bugs, and lifecycle |
| Security owner/contact | Threat model, security review, incidents, and remediation |
| API platform/governance | Contract standards, catalog, versioning, and workflows |
| Consumer owner | Integration, migration, and confirmation of stopping version usage |

RACI can be applied to major changes: the owner is responsible for execution, the approver is accountable for decisions, security/platform are consulted, and consumers are informed. A version change or sunset requires a clear final decision-maker.

### 7.2. Never leave owners empty or stale

The inventory should verify:

- Whether the owner is still a member of the organization/team.
- Whether emails, team aliases, or contact channels remain active.
- Whether the owner has permissions to fix and deploy the service.
- Whether the API has a replacement owner if a team dissolves or renames.
- Whether the security contact can receive vulnerability reports.

If an owner cannot yet be identified, mark the status `owner_missing` or equivalent, assign it to platform/governance for resolution, and raise priority if the endpoint is public or handles sensitive data. Do not auto-assign owners based solely on directory or repository names.

### 7.3. Approval process for new endpoints

Before promoting a new operation to production, record:

- Business purpose and intended consumers.
- Owners and security contact.
- Data classification and input/output fields.
- Exposure: public, partner, internal, or admin.
- Authentication, scopes/permissions, and object/tenant policies.
- Rate limits, timeouts, and body/page/batch sizes.
- Auditing/logging and retention.
- Version/lifecycle, documentation, and deprecation strategy.

New endpoints must be added to the inventory as part of the release, not as an after-the-fact documentation task.

## 8. Shadow APIs, zombie APIs, and rogue APIs

Common terms:

- **Shadow API:** an active endpoint absent from the official inventory/contract or unknown to governance teams.
- **Zombie API:** an older endpoint/version thought to be decommissioned that remains active or continues receiving traffic.
- **Rogue API:** an API deployed or exposed outside the organization's workflows or authorization.

These cases arise when:

- Teams deploy services directly without registering with the gateway/catalog.
- Older API versions are not removed from load balancers or ingresses.
- Test/staging routes are exposed to production.
- A service creates debug or admin endpoints without review.
- Partners call the upstream directly, bypassing the gateway.
- DNS/certificates remain after a service is deleted.

### 8.1. Handling steps

1. Verify that the endpoint is real and where it is deployed.
2. Identify data, authentication, consumers, and owner.
3. If high risk, restrict exposure or temporarily block via incident/change procedures.
4. Assign an owner and add it to the inventory.
5. Decide whether to keep, fix, deprecate, or retire.
6. Check direct routes, DNS, gateways, firewalls, and credentials after retirement.
7. Record evidence and update the catalog.

Do not automatically delete an endpoint merely because it is absent from OpenAPI. It may be a legitimate dynamically generated route or a scheduled operational API; verify the owner and consumers before making changes.

## 9. Connecting inventory to API security

An inventory is only valuable when its data fields drive concrete control actions.

### 9.1. Classification by exposure and data

For each operation, know:

- Is it reachable from the Internet or only the internal network?
- Does it involve PII, financial data, health data, trade secrets, or credentials?
- Does it perform state changes, payments, administration, or exports?
- Does it make outbound URL calls, accept files, or process batches?
- Does it depend on other services or third parties?

From this, determine the required level of review and controls. A public API does not imply public data; an internal API is not inherently safe either.

### 9.2. Reconciling authentication and authorization

The inventory should record auth schemes and permissions per operation, not solely per service. For example:

| Operation | Exposure | Authentication | Authorization |
|---|---|---|---|
| `GET /catalog` | Public | None or client identity | Public data only, quota |
| `GET /customers/{id}` | Partner | OAuth access token | Scope + tenant + object policy |
| `POST /payments` | Partner/internal | Workload identity or token | Payment permission, risk policy, idempotency |
| `PATCH /admin/users/{id}` | Admin | Strong auth/MFA | Dedicated permission, audit/approval |

Do not put a blanket value like "JWT required" for an entire service if individual operations require different permissions. A valid token does not replace object authorization.

### 9.3. High-risk endpoint categories

Tag these to focus security reviews:

- File uploads/downloads and document parsing.
- URL fetch/import, SSRF vectors, and webhook callbacks.
- Search, pagination, bulk exports, and resource consumption.
- Admin, role management, and credential management.
- Complex GraphQL queries or resolvers accessing sensitive data.
- APIs processing PII, payments, or tenant data.

### 9.4. Inventory for incident response

When a credential leaks or an API has a vulnerability, the catalog must quickly answer:

- Which services, operations, and versions are affected?
- Which hostnames and deployments are exposing them?
- Who are the owner and security contact?
- Which consumers/clients are using them?
- What data could have been accessed?
- Where can routes be disabled, credentials revoked, or scopes restricted?
- Which version is the safe replacement?

## 10. Example inventory record

A simple record can be represented as follows:

~~~yaml
apiId: customer-profile-api
serviceName: Customer Profile API
version: v2
environment: production
baseUrl: https://api.example.test
operation:
  operationId: customer-profile-read
  method: GET
  path: /api/v2/customers/{customerId}
  protocol: HTTP
exposure: partner
authentication:
  scheme: OAuth2
  issuer: https://identity.example.test
authorization:
  scopes:
    - customer:read
  objectPolicy: tenant-and-customer-membership
data:
  classification: confidential
  fieldsReturned:
    - customerId
    - displayName
    - status
limits:
  rateLimit: 120 requests/minute/client
  responsePageSize: 1
ownership:
  businessOwner: customer-platform
  technicalOwner: customer-api-team
  securityContact: security-oncall
consumers:
  - partner-portal
lifecycle:
  status: active
  lastReviewed: 2026-10-01
evidence:
  - source: openapi
  - source: production-gateway
  - source: runtime-telemetry
~~~

This is an illustrative structural example, not a mandatory schema. Do not place secrets, tokens, passwords, or real personal data in the inventory. Owners and consumers must be verified identifiers; active status requires deployment/owner evidence rather than relying solely on spec files.

## 11. Automating inventory in CI/CD

Manual discovery goes stale quickly. Embed inventory checks into pipelines:

- At build time, parse OpenAPI/AsyncAPI and extract operations.
- Compare the new contract against the version currently managed in the catalog.
- Detect new operations lacking an owner or auth/security metadata.
- Detect removed operations or breaking changes.
- Validate version, exposure, security scheme, and data classification against policy.
- Reconcile route configurations before deployment.
- Post-deploy, fetch gateway/deployment metadata and confirm the catalog.
- Periodically reconcile runtime telemetry against the catalog.

### 11.1. Example policy gates

A release can be blocked or require approval if:

- A new operation lacks an owner.
- A production endpoint lacks authentication despite being classified as sensitive data.
- An admin route is exposed publicly.
- An operation handling tenant data lacks a declared tenant/object policy.
- A new API has bulk export without quotas/permissions.
- An older version is deleted while consumers are still using it.
- The OpenAPI contract and gateway routes do not match.

Do not merely check for the existence of a text field to deem it safe. For example, `security: []` in OpenAPI can be valid for a public endpoint, but data classification and exposure must still be verified. Policies must understand semantics and support approved exceptions with clear expiration dates.

### 11.2. Post-deploy drift control

The catalog must reflect actual runtime behavior. Periodically compare:

- Contracts in deployed artifacts.
- Routes in gateways/ingresses.
- Exposed services/ports.
- Traffic by route/version.
- Owner and lifecycle metadata.

When drift is detected, create a finding tied to the service owner and risk severity. Do not automatically modify the inventory based on every runtime observation without verification; otherwise, a rogue endpoint could become "legitimized" simply by appearing in logs.

## 12. Inventory review and quality

Set review cadences based on risk severity:

- Public, admin, payment, and sensitive-data APIs: review more frequently.
- Internal low-risk APIs: review per release or on a periodic cycle.
- Deprecated/sunset APIs: track consumers and retirement dates.
- Unowned APIs or those with drift: route into a prioritized remediation queue.

Quality metrics to track:

- Percentage of APIs/operations with valid owners.
- Percentage of production operations with contracts and security metadata.
- Percentage of endpoints with exposure/data classifications.
- Number of unresolved shadow/zombie APIs.
- Number of deprecated versions still receiving traffic.
- Average age since the last review.
- Number of discrepancies across gateways, deployments, and the catalog.
- Time from discovering a new endpoint to verifying its owner.

Do not game metrics by assigning fake owners or marking every endpoint active. Inventory quality depends on accuracy, evidence, and discrepancy resolution processes.

## 13. Testing and verifying the inventory

| Test category | Scenario | Expected result |
|---|---|---|
| Contract discovery | Parse all OpenAPI/AsyncAPI specs in artifacts | Operations, versions, and schemas are accurately extracted |
| Route discovery | Compare source mappings and gateway routes | Missing routes or contract mismatches are detected |
| Runtime discovery | Send requests to a test route and inspect telemetry | Operation is observed with the exact route template |
| Hidden endpoint | Deploy a test route absent from the spec | Reconciliation detects the shadow/undocumented route |
| Version drift | Deploy v2 while the catalog lists v1 | Finding raised requiring an update |
| Owner validation | Delete or invalidate an owner/team alias in a fixture | Catalog flags owner missing/invalid |
| Consumer mapping | Test client calls API by version | Consumer/version is accurately recorded if telemetry supports it |
| Deprecated version | Call a sunset version in a test environment | Gateway/service denies per policy and generates an audit log |
| Exposure mismatch | Internal route exposed publicly in a fixture | Policy gate detects misclassification |
| Auth metadata | Sensitive operation lacks auth/permission metadata | Release blocked or requires an approved exception |
| Dynamic route | Route has path parameters or wildcards | Normalized to a route template without creating per-ID records |
| Data quality | Record missing protocol, environment, or lifecycle | Validation rejects or marks it incomplete |
| Retirement | Remove route from gateway and service | Inventory updates to retired after verifying related deployments |
| Auditability | Change owner, version state, or exposure | Change history, actor, and timestamp are recorded |

Testing must include both false positives and false negatives. For instance, a route with no traffic during an observation window is not necessarily a zombie; a route absent from the gateway is not necessarily unexposed directly. Evaluate discovery using multiple sources of evidence.

## 14. Pre-production API checklist

- [ ] The API service has a stable ID, business description, and owner.
- [ ] Every operation has a clear method, path template, protocol, and version.
- [ ] Deployment/environment/base URL and exposure classification are present.
- [ ] Authentication and authorization are documented per operation.
- [ ] Data classification and input/output fields are defined.
- [ ] Rate limits, timeouts, body/page/batch limits, and auditing are declared.
- [ ] Business owner, technical owner, and security contact are active.
- [ ] Consumers/clients and critical dependencies are linked.
- [ ] Contracts in repositories are reconciled against gateways/ingresses and runtime.
- [ ] Review processes exist for new endpoints, version changes, and deprecation.
- [ ] Detection/handling processes exist for shadow, zombie, and rogue APIs.
- [ ] Production deployments update the inventory and CI/CD checks for drift.
- [ ] No secrets or real personal data are stored in the catalog.
- [ ] A review schedule and inventory quality metrics exist.

An API inventory is only useful when it accurately describes the operations actually exposed, the versions consumers use, and the owners accountable for action. Combine contracts, source code, gateways, deployments, runtime, and consumer registries; record evidence alongside lifecycles; and then use the catalog to govern security policies, version migrations, and incident response. When every endpoint has a clear owner and status, an organization can uncover forgotten APIs, reduce risk from legacy versions, and manage changes responsibly.
