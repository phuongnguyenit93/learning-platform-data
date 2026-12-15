# API discovery

## Objectives

API discovery is the process of finding, verifying, and cataloging the programming interfaces a system provides or consumes. APIs may be exposed via API gateways, web servers, service meshes, mobile applications, partners, cloud functions, or internal services. If an organization relies solely on documentation provided by development teams, legacy endpoints, test APIs, unpublished versions, or configuration-derived interfaces may be missed.

Uninventoried APIs weaken testing and attack surface management. An ownerless endpoint may still accept requests, access data, or use legacy authentication mechanisms. API discovery must combine multiple sources of evidence, identify boundaries and access permissions, and then reconcile the actual catalog against approved designs.

After completing this lesson, learners can:

- Identify appropriate data sources and methods for API discovery.
- Distinguish known APIs, undocumented APIs, legacy APIs, and third-party APIs.
- Build an inventory with owners, versions, methods, data, and authentication mechanisms.
- Perform active discovery within authorized scope while bounding impact.
- Reconcile results against architecture, documentation, and configurations to address blind spots.

## 1. APIs as part of the attack surface

APIs define how one component interacts with another. Each endpoint can open an entry point, accept untrusted data, execute actions with service privileges, or return sensitive data. The attack surface is not limited to public APIs. Internal, administrative, debug, callback, webhook, GraphQL, gRPC, RPC, and vendor-provided APIs can all create access paths.

API types to consider:

| Type | Example | Risks to inventory |
|---|---|---|
| Public API | APIs for customers or external apps | Abuse of authentication, authorization, and resource limits |
| Partner API | APIs for partners or suppliers | Integration permissions, shared data, and credential lifecycle |
| Internal API | Service-to-service APIs | Excessive internal trust, missing authentication, or lack of segmentation |
| Administrative API | Management, operations, and configuration APIs | Privileged operations, infrequently tested endpoints |
| Legacy API | Older versions still active | Weak policies, missing patches, or missing owners |
| Machine/API integration | Webhooks, callbacks, service endpoints | Caller authentication, secrets, and duplicate event handling |
| Third-party API | SaaS, payment, identity, or analytics services | Data boundaries and provider-managed access controls |

API discovery must answer which APIs exist, where they reside, who owns them, who can call them, what data passes through, which permissions are used, and whether the API is still required.

## 2. Defining discovery scope

Identify organizations, cloud accounts, domains, environments, repositories, gateways, clusters, and networks within scope. List production, staging, and externally reachable testing environments. For partner APIs, define responsibility boundaries and granted discovery rights.

Scope should be based on the asset inventory and data flows. Start from known domains and services, then expand via call relationships, certificates, DNS, gateway routes, service meshes, and cloud configurations. Document authorized targets, timing, request origins, rate limits, and contacts for unexpected impact.

Do not perform active discovery on systems outside management authority or without permission. For production environments, prefer passive sources and lightweight checks; any test capable of altering data, triggering transactions, or generating load must be evaluated and approved per process.

## 3. Data sources for detecting APIs

No single source reflects every API. Combine design sources, deployment sources, and runtime observation sources:

| Source | Can detect | Limitations |
|---|---|---|
| OpenAPI/Swagger, AsyncAPI, protobuf | Documented endpoints, schemas, operations, and versions | May be stale or mismatch runtime |
| Source code and route tables | Routes, controllers, handlers, middleware, and feature flags | May miss dynamically generated routes or runtime configs |
| API gateway/ingress | Public routes, policies, hostnames, and upstreams | Does not cover all internal APIs or gateway bypasses |
| DNS and certificate inventory | Domains, subdomains, hostnames, and certified services | Does not prove the endpoint is active |
| Access logs and telemetry | APIs actually called, clients, timestamps, and errors | Sees only traffic within log retention |
| Service mesh and network flows | Service-to-service call relationships and internal endpoints | May lack schema or semantic details |
| Cloud inventory | API gateways, functions, load balancers, and managed service endpoints | Must reconcile configurations and other accounts |
| Client applications | Endpoints embedded in web/mobile/desktop clients | May contain unused endpoints or runtime-only endpoints |
| Vendors and partners | Integration APIs, webhooks, and callbacks | Depends on data and access from partners |

Record timestamps, methods, accounts, and scope for each source. When two sources conflict, do not automatically pick the newest by timestamp; verify whether the API is actually deployed and used.

## 4. Passive and active discovery methods

### Passive discovery

Passive discovery collects pre-existing data without sending new probe requests to endpoints. It can analyze API documentation, source code, gateway configs, access logs, DNS, certificates, service meshes, telemetry, and vendor catalogs.

Its advantage is minimal service impact and insight into how APIs are actually used. Its limitation is dependence on log coverage and observation duration; rarely invoked or conditionally triggered endpoints may not appear. Therefore, record observation intervals and confidence levels for each finding.

### Active discovery

Active discovery sends controlled requests to confirm hostnames, paths, methods, protocols, response statuses, and selected security properties. It can use API docs to verify known endpoints, probe routes in authorized environments, or verify published versions.

Establish limits before running: target list, permitted methods, request rate, duration, test identities, non-sensitive data, and stop conditions. Prefer non-state-changing requests. Avoid sending impactful payloads, bulk login attempts, creating transactions, or accessing real data without a separate test plan.

A 401 or 403 response can still prove an endpoint exists. A 404 response does not necessarily prove an endpoint does not exist because a gateway may mask routes. Reconcile results with logs, configurations, and documentation.

## 5. Standardizing the API inventory

Each API or operation should have a stable identifier and attributes sufficient for management:

- API name, service, domain/hostname, and endpoint/path.
- Protocol and API style: REST, GraphQL, gRPC, SOAP, webhook, or other.
- Method or operation, API version, and reference schema.
- Environment, deployment region, gateway, upstream, and technical owner.
- Business purpose, consumers, partners, and user groups.
- Authentication mechanism, authorization scope, roles, and calling identities.
- Accepted/returned data types, sensitivity level, and related data flows.
- Exposure level: Internet, partner, internal, or administrative.
- Lifecycle state: planned, active, deprecated, retired, or unknown.
- Evidence source, observation timestamp, and confidence level.

Normalize hostnames, paths, methods, versions, and service names to avoid creating duplicate records for the same operation. For dynamic APIs, record route patterns and parameter rules rather than storing specific ID values. Do not place tokens, secrets, personal data, or sensitive request content into the inventory.

## 6. Detecting shadow, orphaned, and zombie APIs

A shadow API is an active API absent from official catalogs or governance processes. An orphaned API may exist without a clear owner. A zombie API is an older endpoint or version declared retired yet still reachable.

Cross-check multiple datasets to spot anomalies:

- Endpoints in access logs missing from OpenAPI or the catalog.
- Routes configured at the gateway without a service owner.
- Domains or certificates pointing to services no longer in the inventory.
- Legacy APIs still receiving requests past their deprecation date.
- Services having administrative or debug routes absent from documentation.
- APIs deployed in staging or poorly governed cloud accounts.
- Clients or partners continuing to call superseded versions.

Before deleting or blocking an API, verify consumers and dependency impact. An API absent from logs for a time is not necessarily unused; it may be seasonal, batch-oriented, or invoked only during incidents. Identify owners, deprecation notice windows, and migration plans.

## 7. Assessing the API attack surface

After discovery, evaluate attributes affecting risk:

| Attribute | Verification questions |
|---|---|
| Authentication | Does the API authenticate every request needing protection? Do tokens have appropriate expiry and audience? |
| Authorization | Are permissions checked at operation and object levels rather than only at the gateway? |
| Input | Are schemas, data types, sizes, and boundary values validated? |
| Output | Do responses leak internal fields or unauthorized data? |
| Rate/resource limits | Are requests, payload sizes, concurrency, and cost constrained? |
| Network exposure | Can the endpoint be reached from unintended zones? |
| Version/lifecycle | Are legacy versions still active and is there a retirement plan? |
| Logging | Are actor, operation, outcome, and correlation IDs logged appropriately? |
| Dependency/integration | Which services does the API call, which secrets are shared, and how are callbacks trusted? |

Discovery does not automatically prove an API is secure. The inventory provides scope and context to plan security verification, authorization testing, validation, resource limits, and error handling. Do not equate an endpoint returning valid responses with security controls functioning properly.

## 8. Repeatable API discovery workflow

```mermaid
flowchart TD
    A[Scope of domains, cloud, repos, and services] --> B[Collect docs, configs, code, and logs]
    B --> C[Normalize endpoints and operations]
    C --> D[Reconcile sources and detect discrepancies]
    D --> E[Controlled active discovery]
    E --> F[Classify public, internal, admin, legacy]
    F --> G[Assess owner, auth, data, and exposure]
    G --> H[Update inventory and backlog]
    H --> I[Track drift and periodic discovery]
```

The workflow should include these activities:

1. **Scoping:** define authorized domains, accounts, clusters, repositories, and environments.
2. **Collection:** gather data from documentation, source code, gateways, DNS, logs, service meshes, and vendors.
3. **Normalization:** merge duplicates, standardize operations, and attach evidence sources.
4. **Reconciliation:** find endpoints appearing in only one source, ownerless routes, and version mismatches.
5. **Verification:** perform lightweight active checks within approved scope.
6. **Classification:** tag exposure level, data types, auth, lifecycle, and confidence level.
7. **Remediation:** assign owners, document, restrict access, deprecate, or retire unneeded APIs.
8. **Maintenance:** update alongside releases, configuration changes, and periodic scan cycles.

## 9. Example: discovering a forgotten administrative API

A service's official inventory lists only `/v2/orders` and `/v2/customers`. When reconciling access logs with route tables and gateway configs, the team discovers `/internal/diagnostics` still receiving requests from a partner network range. This endpoint was built for legacy support operations, is missing from API docs, and lacks a current owner.

The team verifies the endpoint in staging first, then checks production using non-state-changing requests within approved scope. Logs show the endpoint returns version info and partial configuration. The team identifies consumers, inspects gateway permissions, and evaluates returned data. After confirming no valid consumers remain, the team removes the route, verifies the endpoint is unreachable from source zones, updates the inventory, and saves change evidence.

If the endpoint remains operationally required, the team must assign an owner, restrict access to management networks, require strong authentication, strip sensitive data from responses, and add logging. Discovery results are turned into concrete control actions.

## 10. Metrics and evidence

Evaluate the discovery program using verifiable metrics:

| Metric | Meaning |
|---|---|
| Domain/service coverage | Percentage of scope inventoried with up-to-date data sources |
| APIs with owners | Percentage of active APIs assigned an accountable owner |
| Shadow APIs | Number of actual endpoints missing from catalog or documentation |
| Zombie/legacy APIs | Number of old endpoints still active post-deprecation |
| Inventory update latency | Time from API change until catalog reflects it |
| APIs with auth and data classification | Percentage of operations described regarding permissions and data |
| Verified findings | Percentage of new endpoints confirmed via multiple sources |

Store evidence including scope lists, collection sources, timestamps, diff outputs, authorized test requests, response logs, owner confirmations, and remediation changes. Restrict access to the inventory because it can disclose administrative endpoints, internal structures, and data flows.

## 11. Common errors

- **Reading only OpenAPI docs:** misses undocumented endpoints or runtime configurations. Combine code, gateways, and telemetry.
- **Scanning only public hostnames:** misses internal, administrative, or cloud endpoints. Add service meshes and cloud inventories.
- **Running unscoped active scans:** can cause load, generate data, or trigger transactions. Define targets, rates, methods, and stop conditions.
- **Treating 401/403 as no API present:** responses may prove the endpoint exists yet requires authorization. Record status and verify via other sources.
- **Failing to classify APIs by data and permissions:** causes high-risk endpoints to be evaluated like ordinary APIs. Attach data classification and authorization.
- **Deleting legacy APIs immediately upon zero traffic:** can break batch jobs or seasonal integrations. Verify consumers and announce deprecation.
- **Ownerless inventory:** findings fail to translate into action. Assign accountable teams and update SLAs.
- **Not updating after releases:** catalogs quickly become stale. Integrate discovery with build, deploy, and architecture review processes.

## 12. API discovery checklist

- [ ] Authorized domains, cloud accounts, repositories, gateways, clusters, and environments are defined.
- [ ] API docs, source code, routes, gateways, DNS, certificates, logs, and telemetry are collected.
- [ ] Observation times, methods, and limitations of each source are documented.
- [ ] Endpoints, methods, protocols, versions, and service owners are normalized.
- [ ] Public, partner, internal, administrative, legacy, and third-party APIs are classified.
- [ ] Authentication, authorization, data, and exposure levels are attached to each operation.
- [ ] Sources are reconciled to detect shadow, orphaned, zombie, and undocumented endpoints.
- [ ] Active discovery is performed only within approved scope and load limits.
- [ ] Consumers are verified before deprecating or retiring APIs.
- [ ] Inventory is updated after changes and monitored periodically for drift.

## Conclusion

API discovery tells an organization which interfaces actually exist and how they expand the attack surface. Reliable results require combining documentation, source code, deployment configurations, and runtime activity; classifying permissions, data, and exposure; and assigning owners to every API. When discovery repeats after every change and turns into remediation actions, organizations can reduce forgotten APIs and verify systems within a more complete scope.
