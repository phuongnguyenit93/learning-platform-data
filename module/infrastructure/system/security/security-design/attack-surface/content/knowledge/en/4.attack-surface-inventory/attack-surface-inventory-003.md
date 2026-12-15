# Endpoint Inventory

A system can have hundreds of interfaces for receiving requests, data, or operations: web application routes, APIs, webhooks, management ports, network services, authentication endpoints, cloud endpoints, and partner-provided interfaces. These interfaces are where actors interact with the system and can become the starting point of an attack path.

An **endpoint inventory** is a structured catalog of the endpoints a system provides, uses, or can reach. The catalog must describe where each endpoint resides, what function it serves, who owns it, who can invoke it, what data and permissions pass through it, which components it connects to, and which security controls apply. This is a core part of the attack surface inventory in the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module.

In this lesson, "endpoint" primarily refers to a service interface or termination point—such as an API route, URL, network port, webhook, or administrative interface. This meaning must be distinguished from an **endpoint device** in endpoint management, which refers to laptops, desktops, or servers protected by EDR. Devices may be host assets; service endpoints running on hosts or exposed through platforms are interaction points that must be inventoried separately.

## 1. What Is an Endpoint and Why Inventory It?

An endpoint is a specific address or interface through which a system receives or sends requests, data, events, or commands. An endpoint can be accessed via HTTP(S), network protocols, administrative channels, identity mechanisms, or cloud control interfaces.

Examples:

- `POST /api/v1/orders` creates an order in the application.
- `https://api.example.test/v1/customers/{id}` returns customer information based on permissions.
- A webhook receiving payment status from a provider.
- An SSH or RDP port used to administer a host.
- An OAuth callback endpoint receiving authentication results from an identity provider.
- A Kubernetes API server or cloud management API controlling resources.
- A health or metrics endpoint providing service status to a monitoring system.

Each endpoint can expose a different set of actions and resources. An endpoint that only returns liveness status may have minor impact; an administrative endpoint may alter configurations, create accounts, or deploy code. A public endpoint that requires login is still reachable from the Internet and must be controlled.

If the endpoint catalog is incomplete or outdated, the organization may:

- Miss legacy routes, test endpoints, or administrative interfaces that remain active.
- Not know which endpoints accept sensitive data or have permissions for critical operations.
- Fail to identify the accountable team when a vulnerability is discovered.
- Test the wrong scope or omit an entry point currently in use.
- Miss new endpoints added via releases, cloud configurations, or partner integrations.
- Leave behind endpoints and credentials after a feature or vendor is retired.

An endpoint inventory turns the question "what entry points does the system have?" into a list that can be verified, classified, assigned an owner, hardened, and tracked for changes.

## 2. Endpoint Categories to Include in the Inventory

Collection should not be limited to public APIs. Endpoints can exist at the application, network, cloud, identity, operations, and supply chain layers.

| Category | Examples | Details to Pay Attention To |
|---|---|---|
| Web application | Login, registration, search, file upload, admin pages | URL/path, HTTP method, session, roles, and input/output data |
| API | REST, GraphQL, gRPC, RPC, WebSocket | Route, operation, schema, authentication, authorization, limits, and version |
| Webhook and callback | Payment events, shipping notifications, OAuth callbacks | Sender source, signature, replay protection, idempotency, and data handling |
| Network service | SSH, RDP, DNS, SMTP, database listener, file sharing | IP, port, protocol, allowed sources, identity, and network zone |
| Identity endpoint | SSO, token, authorization, password reset, MFA enrollment | Authentication flow, redirect URI, scope, tokens, recovery, and abuse prevention |
| Cloud/control plane | Cloud API, Kubernetes API, dashboard, metadata service | IAM permissions, resource scope, access sources, and infrastructure modification capability |
| Management interface | Admin console, bastion, remote support, hypervisor interface | Privileges, MFA, approvals, logging, and network segmentation |
| Monitoring/diagnostic | Health, readiness, metrics, tracing, debug, profiling | Exposed information, access permissions, and potential leakage of config or data |
| Build/deploy | CI triggers, artifact registry APIs, package registries, deployment endpoints | Who can trigger, code sources, secrets, artifacts, and deployment permissions |
| Third-party integration | Vendor APIs, SaaS connectors, data sync endpoints | Relationship owner, data exchanged, permissions, and mutual responsibilities |

One endpoint may belong to multiple categories. For example, a webhook endpoint is an API receiving data from a partner; an OAuth callback endpoint is both an application interface and part of an identity flow. Apply multiple tags when needed, while maintaining one canonical record for the same endpoint to avoid double counting.

## 3. Scope and Record Structure

Before collecting data, define the systems, environments, cloud accounts, network domains, products, API versions, and integrated parties in scope. Decide whether the inventory records active endpoints, declared-but-undeployed endpoints, or both. These two states should be clearly distinguished.

### 3.1. Core Fields

| Field | Content |
|---|---|
| Endpoint ID | Stable identifier in the inventory |
| Name and description | Recognizable name and business function |
| Address | URL, hostname, IP, port, path, or operation name |
| Protocol | HTTP(S), gRPC, TCP, UDP, SSH, RDP, or other protocol |
| Method/operation | GET, POST, mutation, RPC method, command, or supported operation |
| System and component | Application, service, gateway, host, cluster, or cloud resource |
| Environment | Production, staging, development, test, or lab |
| Exposure level | Internet-facing, partner-facing, internal, management, or restricted |
| Owner | Business owner, technical owner, and operations team |
| Authentication and authorization | Authentication mechanism, accepted identities, roles, and permissions |
| Data | Data types received, returned, processed, or forwarded |
| Dependencies | Called services, databases, queues, APIs, or providers |
| Controls | WAF, gateway policy, validation, rate limit, logging, monitoring, and network rules |
| Status | Discovered, verified, approved, deprecated, disabled, or removed |
| Source and timestamps | Discovery source, last verification time, and confidence |

Not every endpoint has an HTTP method or URL. For TCP services, record protocol/port; for GraphQL, record the endpoint along with operations and corresponding permissions; for cloud APIs, record service, action, and resource scope; for administrative endpoints, record the interface and access mechanism.

### 3.2. Example Endpoint Record

| Attribute | Illustrative Value |
|---|---|
| Endpoint ID | EP-PROD-014 |
| Name | Create order |
| Address | POST /api/v1/orders |
| Component | Order API via API Gateway |
| Environment/exposure | Production / Internet-facing |
| Authentication | User access token |
| Authorization | Create orders only within current account context |
| Data | Shipping address, products, order details |
| Dependencies | Order service, inventory service, database |
| Controls | Schema validation, object-level authorization, rate limit, audit log |
| Owner | Order Platform Team |
| Status | Verified |

This is an example of how to record data, not a default security configuration for every API. Inventory values must come from the actual system and be verified by the owner.

## 4. Discovering Endpoints from Multiple Sources

Endpoints can be declared in code, created during deployment, or emerge from platform configurations. Therefore, combine design-time sources with runtime sources.

| Source | Discoverable Items | Points to Verify |
|---|---|---|
| API gateway and reverse proxy | Routes, methods, hostnames, policies, and traffic | Which routes are enabled vs. existing only in legacy config |
| OpenAPI/Swagger, GraphQL schema, gRPC descriptors | API operations, schemas, and versions | Whether definitions match runtime; hidden or unused operations |
| Source code and framework routing | Declared routes, controllers, middleware, and callbacks | Activation conditions by config, feature flags, and environment |
| WAF, CDN, and load balancer | Hostnames, paths, rules, and inbound traffic | Endpoints behind proxies, gateway bypass paths, and origin configs |
| Cloud inventory and approved network scans | IPs, ports, listeners, load balancers, and services | Owner, function, and valid access sources |
| Service mesh and orchestrator | Services, ingresses, routes, ports, and service-to-service connections | Internal endpoints, network policies, and running workloads |
| IAM/identity provider | Redirect URIs, token endpoints, SSO, SCIM, and federation | Which clients use them, scopes, and login flows |
| CI/CD and artifact registry | Triggers, webhooks, package/image APIs, and deployment interfaces | Who can trigger them and pipeline permissions |
| Logs and telemetry | Actually invoked endpoints, callers, and errors | Whether logs have sufficient sampling, retention, and request IDs |
| Vendor documentation | Published integration APIs and endpoints | Version in use and actual tenant configuration |

### Discovery Process

1. Choose the scope and list authoritative source systems.
2. Extract endpoints from gateway configs, schemas, source code, and runtime platforms.
3. Normalize hostname, path, method, port, protocol, service, and environment.
4. Link endpoints to applications, hosts, workloads, cloud resources, and owners.
5. Reconcile declared endpoints against runtime-observed endpoints.
6. Verify endpoints with unknown sources, no owners, low usage, or out-of-process creation.
7. Store source, timestamp, and confidence level for each record.

An endpoint absent from logs should not be assumed nonexistent. It may be rarely invoked, used only in emergencies, or logs may not cover the relevant gateway or network. Conversely, a route appearing in a schema does not mean it is deployed and reachable. Verify actual state.

## 5. Normalization, Deduplication, and Version Management

Different systems can record the same endpoint in multiple ways. For example:

- A full URL with hostname and path.
- Hostname in one field and path in another.
- A gateway route and an internal backend service route.
- A named operation in GraphQL or RPC.

To avoid creating multiple records for the same point, determine endpoint identity based on context. For HTTP, a reconciliation key can combine application, environment, hostname, method, and normalized path. For network services, use component, environment, address or service identity, port, and protocol. For API operations, include operation name or schema version when needed.

Normalization principles:

- Normalize case sensitivity according to protocol and application rules; do not arbitrarily alter case-sensitive paths.
- Distinguish public hostnames, internal hostnames, and upstream hostnames.
- Clearly note path parameters, query parameters, and placeholder values; avoid storing real tokens or personal data in URLs.
- Distinguish a logical endpoint from individual deployment addresses across production, staging, or different regions.
- Record version and deprecation status; do not merge API v1 and v2 if permissions or behaviors differ.
- Preserve relationships between gateway endpoints and upstream endpoints to show forwarding paths.

If two endpoints share the same address but differ in method, authentication, or function, they must be kept distinct. `GET /accounts/{id}` and `DELETE /accounts/{id}` have different impacts despite sharing a path.

## 6. Classifying Exposure and Sensitivity

### 6.1. Exposure Levels

- **Internet-facing:** callable from the Internet, directly or via CDN, WAF, or gateway.
- **Partner-facing:** restricted to identified partner systems or identities.
- **Internal:** reachable only from internal networks or internal workloads.
- **Management:** provides administrative or configuration-modification capabilities.
- **Restricted:** limited to specially controlled zones or identities.

Classify by actual access paths. An endpoint without public DNS may still be callable via IP, VPN, peering, or an intermediary service. An "internal" endpoint can also be reached after an internal workload is compromised.

### 6.2. Sensitivity and Impact

Assess the functions, data, and permissions an endpoint provides:

| Impact Group | Examples | Questions |
|---|---|---|
| Public information | Status pages, static content | Could metadata, versions, or internal information be leaked accidentally? |
| User data | Profiles, orders, transaction history | Are permissions checked per object and per field? |
| Sensitive data | Personal records, financial data, business secrets | Are fields restricted, logging safe, and data protected? |
| Business operations | Creating payments, canceling orders, refunds | Are state, permissions, idempotency, and anti-abuse controls checked? |
| Administration | Creating accounts, changing roles, system configuration | Are MFA, approvals, source restrictions, and audit logs enforced? |
| Infrastructure control | Deployment, cluster management, IAM, or network | Are separation of duties, change control, and execution source verification in place? |

Risk increases when an endpoint is easily reachable, processes critical data, holds broad privileges, or connects to many components. An internal endpoint with production deployment permissions may require higher priority than a public endpoint returning only static content.

## 7. Evaluating Security Controls by Endpoint

The inventory should record applied controls and verification evidence rather than simply stating "secured". The following questions help evaluate endpoints by function.

### Authentication and Authorization

- Does the endpoint require authentication when the function or data requires protection?
- Are permissions checked per resource and per operation, rather than only checking that a user is logged in?
- How are service identities authenticated between components?
- Do tokens have appropriate scopes, audiences, lifetimes, and revocation capabilities?
- Do login, password reset, MFA, and OAuth callback flows validate state and redirect URIs?

### Data Validation and Request Processing

- Are schema, data types, length, size, and format validated?
- Are upload, download, file type, archive, and user-supplied contents controlled?
- Are query complexity, pagination, batch size, and processing timeouts bounded?
- Is output data checked before passing to downstream systems?
- Are errors, exceptions, and debug information handled safely?

### Abuse Limits and Availability

- Are rate limits, quotas, concurrency limits, or per-identity/tenant limits applied?
- Is protection against repeated requests, replay, brute force, and automated abuse in place?
- Are appropriate timeouts, circuit breakers, and resource limits configured?
- Are abnormal traffic, error rates, and sudden shifts in callers monitored?

### Network, Configuration, and Operations

- Does the endpoint route through the gateway, WAF, or proxy as designed?
- Are there direct paths to the upstream bypassing central controls?
- Are debug, test routes, and unnecessary interfaces disabled in production?
- Does the endpoint log request ID, identity, and outcome without exposing secrets or sensitive data?
- Are owner, review schedule, and retirement process clearly defined?

A control should be marked verified only with appropriate evidence, such as gateway policy, IAM configuration, approved test results, or logs demonstrating behavior. Naming a security product in an architecture diagram is insufficient to prove a policy is enabled for a specific endpoint.

## 8. Tracing Endpoints Through Data Flows and Attack Paths

An endpoint is usually a link in a processing chain. To assess impact, connect the endpoint to its callers, gateways, services, hosts, identities, data, and target systems.

For each endpoint, answer:

1. Who or which systems can call the endpoint?
2. Which proxies, gateways, WAFs, or service meshes do requests traverse?
3. On which host, workload, or platform does the endpoint run?
4. Which identities and permissions does the endpoint use while processing requests?
5. Where is data read, written, or sent?
6. Which downstream endpoints or services are called next?
7. Which trust boundaries are crossed during processing?
8. Which logs can prove the path and aid investigation?

For example, a file-upload endpoint may connect to a queue, worker, object store, and content-scanning service. If the inventory records only the upload URL without the worker and storage permissions, the team will miss the full impact of the entry point.

~~~~mermaid
flowchart LR
    U["User / partner"] --> W["WAF / API Gateway"]
    W --> E["Upload endpoint"]
    E --> Q["Queue"]
    Q --> R["Worker"]
    R --> S["Object storage"]
    R --> D["Metadata database"]
    R --> AV["File scanning service"]
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class U external
    class W,E,Q,R,S,D,AV internal
~~~~

This is an illustrative diagram. When implementing the inventory, replace components with actual endpoints and services, record the permissions of each identity, and verify flows with configuration or telemetry.

## 9. Prioritizing Endpoint Remediation

Not all endpoints require the same level of scrutiny. Evaluation can use these factors:

| Factor | Priority Indicators |
|---|---|
| Reachability | Public endpoint, callable anonymously or from many sources |
| Function | Performs financial, administrative, permission-changing, or deployment operations |
| Data | Reads/writes personal data, financial data, secrets, or critical business data |
| Permissions | Uses broad service identity, administrative rights, or cross-tenant access |
| Connectivity | Can invoke many services, access management networks, or reach data stores |
| Controls | Lacks authentication, object-level authorization, validation, rate limiting, or logging |
| Uncertainty | Unknown owner, status, discovery source, or last verification time |

Examples:

| Endpoint | Assessment | Priority Direction |
|---|---|---|
| Public `POST /admin/users` creating privileged accounts | Can alter identities and permissions | Immediately verify authentication, role checks, source restrictions, approvals, and audit logs |
| Payment webhook without signature verification | Can accept forged events | Add signature verification, replay protection, transaction reconciliation, and operation limits |
| Public `GET /health` returning minimal status | Limited function but still needs review for leaked info | Inspect response, remove unnecessary metadata, and monitor changes |
| Search API potentially returning another tenant's data | Risk of cross-tenant access | Check tenant- and object-level authorization; add appropriate tests |
| Legacy debug endpoint still active in production | Could expose configuration or enable unintended operations | Disable or restrict access; verify no dependencies remain |

Record priority rationale, evidence, owner, action, deadline, and completion criteria. If immediate remediation is not possible, apply interim mitigations such as restricting caller sources, disabling unnecessary methods, narrowing permissions, or increasing monitoring via change management.

## 10. Endpoint Lifecycle and Change Management

Endpoints can be added, modified, replaced, or deleted in every release. The inventory must reflect these changes to avoid retaining legacy entry points or missing new ones.

| Event | Inventory Updates Needed |
|---|---|
| Adding a route/API | Create record; assign owner, environment, permissions, data, and controls |
| Changing method/schema | Re-evaluate behavior, data, permissions, and compatibility |
| Adding hostname or gateway | Update exposure level, DNS, upstream, and policy |
| Adding webhook/partner | Record sender, authentication, data, and mutual responsibilities |
| Changing IAM or token scope | Re-evaluate permissions and access paths |
| Migrating API version | Record old version status, deprecation deadline, and remaining dependencies |
| Retiring functionality | Disable route, verify no remaining access, and revoke secrets/callbacks |

Tie inventory updates to pull requests, API reviews, IaC changes, change management, and release workflows. New endpoints require an owner and baseline controls before entering production. For legacy endpoints, verify traffic and dependencies before disabling to avoid service disruption.

An endpoint should be marked `removed` only after verifying that the route or listener is stopped, secondary access paths are handled, and related credentials or configurations are revoked. If an endpoint is only marked `deprecated`, record its end-of-support date and dependent systems.

## 11. Scoped Testing and Evidence

The endpoint inventory provides the basis for security test planning. Before testing, define permitted endpoints, environments, methods, test sources, accounts, and load limits. For vendor or partner endpoints, obtain appropriate scope and authorization from the responsible party.

Common verification activities:

- Reconcile routes and methods against API specifications.
- Check authentication and authorization requirements using appropriate test accounts.
- Verify object-level access permissions and tenant boundaries.
- Test validation, size limits, rate limits, and error handling.
- Verify webhook signatures, replay protection, and duplicate event handling in a test environment.
- Check whether debug, health, and metrics endpoints leak unnecessary information.
- Correlate gateway, application, and target service logs by request ID.

Do not scan or exploit endpoints outside approved scope. For tests capable of modifying data, generating transactions, or affecting availability, use designated test environments and test data.

Each result should record endpoint ID, timestamp, environment, test account/role, method, result, evidence, and remediation status. If a test cannot be performed, record the limitation rather than marking the endpoint as passed.

## 12. Applied Example: Inventory for an Ordering API

An ordering application has the following endpoints in production:

| Endpoint | Function | Exposure | Items to Verify |
|---|---|---|---|
| POST /api/v1/auth/login | Login | Internet-facing | Brute-force protection, rate limiting, risk-based MFA/step-up |
| POST /api/v1/orders | Create order | Internet-facing | Authentication, account permissions, validation, and duplicate submission prevention |
| GET /api/v1/orders/{id} | View order | Internet-facing | Object ownership checks and returned data fields |
| POST /webhooks/payment | Receive payment status | Partner-facing via Internet | Signature, replay, idempotency, and transaction reconciliation |
| GET /internal/metrics | Service metrics | Internal | Network segmentation and limiting sensitive data in metrics |
| POST /admin/refunds | Refund | Management | Privileged role, approval, audit logging, and transaction limits |

The engineering team extracts lists from the API gateway, OpenAPI, runtime logs, and network configurations. After normalization, they discover `/internal/metrics` is reachable from a broader subnet than intended, the order-view endpoint lacks object-level authorization checks, and the webhook lacks signature verification evidence. Issues are assigned owners and prioritized by data, permissions, and reachability.

The team updates the inventory after fixing configurations, then re-tests from authorized environments. They store evidence that metrics are accessible only from the monitoring system, users cannot view orders belonging to other accounts, and the webhook accepts only validly authenticated events. The inventory also records verification dates and evidence sources to support the next review.

## 13. Self-Check List

Before considering the endpoint inventory sufficient, verify:

1. Does the scope cover applications, APIs, webhooks, networks, identities, cloud, administration, and integrations?
2. Does each endpoint have a clear address or identifier, protocol, method/operation, and environment?
3. Is each endpoint linked to a system, host/workload, and owner?
4. Have exposure level, function, data, and permissions provided by the endpoint been recorded?
5. Is it clear where the endpoint receives requests from and which downstream components it calls?
6. Do authentication, authorization, validation, rate limiting, and logging controls have supporting evidence?
7. Have declared endpoints been reconciled against runtime state and discrepancies investigated?
8. Do legacy endpoints, debug endpoints, and test endpoints have clear lifecycle statuses?
9. Is testing properly scoped, owned, and documented with evidence?
10. Do code, gateway, cloud, and vendor changes update the inventory?

If any item cannot be answered, record the gap, sources needing verification, and accountable owner. A valuable endpoint inventory enables teams to locate interaction points, understand underlying data and permissions, identify attack paths, and prove that security changes have been verified.
