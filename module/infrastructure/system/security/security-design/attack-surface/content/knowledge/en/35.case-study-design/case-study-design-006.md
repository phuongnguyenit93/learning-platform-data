# Marking Entry Points

In module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, this lesson belongs to the **Case Study Design** chapter. It teaches how to identify and mark entry points across architectures, data flows, and operating environments to pinpoint where an actor can initiate interaction with a system. Accurately documented entry points help teams build attack paths, assess exposure, identify trust boundaries, and choose where to place controls or tests.

## 1. What Is an Entry Point?

An **entry point** is an interface, asset, or mechanism through which a user, external system, workload, or other actor can send data, requests, commands, or signals into a system boundary. An entry point may be exposed publicly on the Internet, accessible only via internal networks, dedicated to partners, or usable only by an authenticated workload.

Examples of entry points:

- Websites, mobile backends, REST/GraphQL APIs, WebSockets, and upload endpoints.
- TCP/UDP listeners, SSH, RDP, database ports, VPNs, and remote access gateways.
- API gateways, reverse proxies, load balancers, ingress controllers, and CDN origins.
- Login, SSO, federation endpoints, OAuth callbacks, identity providers, and admin consoles.
- Webhooks, message brokers, queue consumers, event subscriptions, and callback URLs.
- Cloud control plane, serverless triggers, storage endpoints, and metadata services.
- CI/CD runners, source repositories, artifact registries, package feeds, and build webhooks.
- Email gateways, file transfers, partner integrations, and network-connected devices.

An entry point is not necessarily a vulnerability. It is a location whose access method, authentication, input validation, and request forwarding must be clearly understood. A well-designed entry point still requires inventorying and monitoring because its configuration, version, or dependencies can change.

## 2. Distinguishing Entry Point, Attack Surface, and Trust Boundary

- **Entry point:** the location or mechanism where interaction with the system begins.
- **Attack surface:** the set of entry points along with assets, interfaces, flows, and functions that can be affected.
- **Trust boundary:** a boundary where data, identity, or privileges cross from one trust domain to another and must be verified.
- **Attack path:** a sequence of steps from a starting point through assets and conditions to achieve an objective.

For example, an API gateway is an entry point; the routes, methods, headers, and functions behind it form part of the attack surface; the boundary between client and gateway is a trust boundary; and a chain from a public request to the database can be an attack path.

Do not mark an entire system as a single entry point if it exposes multiple interfaces with different exposure levels and authentication mechanisms. Separate by protocol, hostname, route, principal, or environment whenever those factors change risk.

## 3. Why Mark Entry Points?

Marking creates a verifiable list linked to the architecture. It helps the team:

- See all points capable of receiving data or commands from another domain.
- Distinguish public, partner, internal, management, and workload-only access.
- Identify where authentication, authorization, input validation, and rate limiting are needed.
- Trace data through gateways, services, queues, and storage.
- Detect old endpoints, test routes, management ports, or orphaned resources.
- Determine where to collect logs, telemetry, and test evidence.
- Prioritize entry points by exposure, sensitivity, and paths to critical assets.

Without an entry point inventory, teams may test only documented routes while missing listeners, webhooks, IPv6, old API versions, or auto-provisioned endpoints.

## 4. Classifying Entry Points by Access Source

Classifying by access source helps determine relevant threats and appropriate controls:

| Category | Examples | Questions to Answer |
|---|---|---|
| Public / Internet-facing | Website, public API, mail gateway, public load balancer | Can anyone connect? What authentication and abuse controls exist? |
| Partner-facing | B2B API, VPN, private link, partner webhook | Which partners are allowed, and what are the credentials and data scope? |
| Internal user-facing | Intranet, employee portal, internal API | How are internal identities verified? Is access possible from unmanaged devices? |
| Management | Admin console, SSH/RDP, orchestration API | Are network isolation, MFA, JIT access, and auditing enforced? |
| Workload-to-workload | Service API, database listener, broker | Are workload identities and east-west policies restricted? |
| Build / supply chain | Git webhook, CI runner, registry, package feed | Who can alter code, artifacts, or pipelines? |
| Physical / device | Kiosk, IoT gateway, device console | Are physical, firmware, network, and device identity protections in place? |

An entry point may span multiple categories. For example, an API may be both public and partner-facing. Explicitly document the distinct principals, routes, and policies rather than applying a single generic label.

## 5. Entry Point Identification Workflow

A practical workflow can be executed in these steps:

1. Define the system, environment, tenant, region, and inventory objective.
2. Gather architecture diagrams, asset inventories, DNS, routes, cloud resources, and the service catalog.
3. List network, API, identity, event, file transfer, and pipeline interfaces capable of receiving interactions.
4. Reconcile declarative configs with runtime state to discover actual endpoints.
5. Identify access sources, principals, protocols, ports, hostnames, and functions.
6. Trace requests or data through intermediary components.
7. Record trust boundaries, target assets, and related dependencies.
8. Verify owner, business purpose, and lifecycle status.
9. Assess exposure, data, permissions, and existing controls.
10. Assign a stable ID, evidence, confidence, and review date to each entry point.

Data sources can include cloud APIs, firewalls/security groups, load balancers, API gateways, DNS zones, ingress, service meshes, flow logs, CMDB, source code, and owner interviews. Do not rely solely on port scans or design docs: one source may miss endpoints inactive during observation or assets appearing only on schedules.

## 6. Entry Point Groups to Inventory

### Web and API

Record hostname, base path, version, routes, methods, content types, authentication schemes, tenants, and client types. Check public, internal, admin, debug, health, metrics, upload, export, callback, and legacy API version endpoints. Determine whether the gateway forwards to origins or if direct bypass paths exist.

### Network and Remote Access

Record IP/CIDR, protocol, port, listener, interface, firewall rules, security groups, routes, VPNs, bastions, and permitted sources. Inspect IPv4 and IPv6, public IPs, NAT, peering, and alternate access paths. For SSH/RDP or database listeners, record authorized user groups and authentication methods.

### Identity and Federation

Mark login endpoints, SSO, OAuth/OIDC authorization/token endpoints, SAML assertion consumers, password reset, MFA enrollment, device registration, and federation trusts. Record principals, issuers, audiences, redirect URIs, scopes, and where authorization is enforced. Check whether callback or redirect URLs are overly permissive.

### Events, Queues, and Webhooks

Record producers, consumers, topics/queues, subscriptions, callback URLs, signing methods, retries, replay protection, and schema versions. Internal messages can still carry untrusted data if producers accept external input or credentials are compromised.

### Cloud, Storage, and Control Plane

Mark public storage endpoints, database endpoints, serverless triggers, management APIs, metadata services, secret endpoints, and service discovery. Record accounts/projects, regions, resource IDs, policies, principals, and public/private exposure. Verify effective permissions, not configuration at a single layer.

### Supply Chain and Delivery

Record source repositories, pull request webhooks, build runners, artifact registries, package repositories, signing services, and deployment controllers. Identify who can send triggers, alter source, publish artifacts, or trigger deployments.

## 7. Labeling Entry Points on Diagrams

A useful diagram shows access sources, entry points, receiving components, trust boundaries, and target assets. Consistent colors or icons can help, yet labels must remain readable in black-and-white print and never depend solely on color.

Example diagram:

```mermaid
flowchart LR
    U[Internet user] -->|HTTPS| E[EP-01 Public API gateway]
    P[Partner system] -->|mTLS| W[EP-02 Partner webhook]
    A[Admin operator] -->|MFA / ZTNA| M[EP-03 Management portal]
    E --> B[Application service]
    W --> B
    M --> C[Management control plane]
    B --> D[(Customer database)]
```

The diagram illustrates three entry points with distinct principals and access paths. In actual diagrams, label ID, protocol, authentication, owner, and trust boundaries alongside each point. Avoid putting sensitive hostnames or IPs in broadly shared documents unless necessary.

## 8. Information Template per Entry Point

Each entry point record should include these fields:

| Field | Meaning |
|---|---|
| Entry point ID | Stable identifier, e.g., EP-API-001 |
| Name / description | Name and business function |
| Asset / environment | Service, resource ID, tenant, region, and environment |
| Interface | Hostname, route, port, protocol, or event channel |
| Exposure | Public, partner, internal, management, or workload-only |
| Source / principal | Who or what component can interact |
| Authentication | How identity and credentials are verified |
| Authorization | Permissions, scopes, tenant, and resource policies |
| Input / data | Received data types, classification, and validation |
| Destination / dependency | Downstream services, databases, queues, or control plane |
| Trust boundary | Crossed boundaries and controls enforced there |
| Owner / lifecycle | Responsible person, status, and review date |
| Evidence / confidence | Evidence source, timestamp, and confidence level |
| Risk / control | Key risks, controls, and related findings |

Example record:

```yaml
entry_point_id: EP-API-001
name: customer-profile-api
environment: production
interface:
  hostname: api.example.test
  path_prefix: /v2/profile
  protocol: HTTPS
  methods: [GET, PATCH]
exposure: public
source_principal: authenticated-customer
authentication: OIDC access token
authorization: object-and-tenant-policy
input_data:
  - profile_id
  - display_name
destination:
  - profile-service
  - customer-database
owner: customer-platform-team
lifecycle: active
evidence: gateway-config-and-access-log
confidence: confirmed
```

This is a structural example. Use approved hostnames, principals, and IDs in real inventories; never store tokens or secrets in the record.

## 9. Assessing Exposure and Priority

Not all public entry points carry equal risk, and internal does not mean safe. Assess across multiple factors:

- Reachability: Internet, partner network, corporate network, or a single workload.
- Authentication: anonymous, weak credentials, federation, or workload identity.
- Authorization: function, object, tenant permissions, and allowed data.
- Input: arbitrary data, files, URLs, messages, commands, or strictly schema-validated data.
- Downstream assets: sensitive data, privileged rights, databases, control plane, or shared services.
- Controls: WAF, rate limits, network policies, validation, monitoring, and segmentation.
- Lifecycle: active, deprecated, temporary, orphaned, or pending removal.
- Threat context: signs of scanning, abuse, exploitation, or credential compromise.

Prioritize public entry points leading to critical data, administrative endpoints, high-privilege callbacks, or pipeline triggers. Internal entry points can also pose high risk if accessible by many workloads without identity-bound policies.

## 10. Verifying Entry Points and Evidence Quality

Each record must specify its source and certainty level:

- **Observed:** seen in effective configuration, DNS, listeners, gateways, or logs at a specific time.
- **Confirmed:** interaction or flow verified using authorized methods with evidence.
- **Inferred:** deduced from architecture, code, or dependencies without runtime verification.
- **Assumed:** assumed for modeling; requires owner or testing confirmation.
- **Unknown:** insufficient information to conclude.

An entry point appearing only in a design diagram does not prove it is active. An endpoint absent from logs does not prove it was removed. Check DNS, route, listener, policy, and resource status at authoritative sources; record observation timestamps and data source limitations.

When actively verifying, use only methods within approved scope. Never probe assets of unknown ownership or third parties solely because a hostname or IP was discovered.

## 11. Tracking Changes and Stale Entry Points

Entry points change during releases, migrations, or changes to DNS, cloud resources, identities, or integrations. Update the inventory when:

- Creating new routes, listeners, hostnames, public IPs, or webhooks.
- Changing authentication, scopes, roles, tenants, or trust relationships.
- Adding services, queues, event subscriptions, or partners.
- Changing environments, regions, gateways, or providers.
- Deprecating APIs, retiring services, or deleting resources.
- Discovering dangling DNS, ownerless endpoints, or ports open outside baseline.

Conduct periodic reviews and drift detection to find entry points outside the inventory. When an entry point is no longer needed, verify dependencies before disabling; then revoke credentials, remove DNS/network rules, and check for orphaned resources per the change lifecycle.

## 12. Case Study Example: Marking Entry Points for a SaaS Platform

A SaaS platform has a customer website, public API, partner webhook, admin portal, internal services, and deployment pipeline. The goal is to identify starting points that could lead to customer profile data or production changes.

**EP-01 — Public API:** receives HTTPS from customers, authenticates via OIDC, processes client-supplied paths and bodies, calls the profile service. Requires checking object authorization, tenant binding, input validation, and response minimization.

**EP-02 — Partner webhook:** receives partner events via a dedicated endpoint, verifying signature, timestamp, and replay protection. Requires checking schema, event permissions, and consumer side effects.

**EP-03 — Admin portal:** accessible only via a management path using MFA and admin roles. Requires checking public exposure, sessions, privileged actions, and auditing.

**EP-04 — CI/CD trigger:** receives repository webhooks, triggers builds/deployments. Requires verifying signatures, branch protection, runner identity, artifact provenance, and deployment permissions.

Summary diagram:

```mermaid
flowchart TB
    C[Customer] --> EP1[EP-01 Public API]
    V[Partner] --> EP2[EP-02 Webhook]
    O[Operator] --> EP3[EP-03 Admin portal]
    R[Repository event] --> EP4[EP-04 CI/CD trigger]
    EP1 --> S[Profile service]
    EP2 --> Q[Event consumer]
    EP3 --> CP[Production control plane]
    EP4 --> B[Build and deployment]
    S --> D[(Customer data)]
    Q --> S
    B --> CP
```

The case study must record distinct owners, principals, policies, and evidence for each EP. Do not collapse the public API and admin portal into a single point merely because they share a domain or load balancer.

## 13. From Entry Points to Attack Paths and Test Cases

Once marked, link entry points to downstream assets and trust boundaries to form attack path hypotheses. Each hypothesis should specify:

1. Actor and initial capabilities.
2. Reachable entry point.
3. Authentication and authorization at the receiving point.
4. Data or actions passed into the service.
5. Trust boundaries and privilege transitions.
6. Final asset and impact if the goal is achieved.
7. Controls breaking the path and evidence to inspect.

From there, create scoped test cases: accessing endpoints with different principals, checking old routes, sending schema-invalid inputs, verifying webhook signatures, testing admin permissions, and comparing network policies. Each test needs pass/fail criteria, test accounts, environment, and masked evidence.

## 14. Entry Point Marking Checklist

- [ ] System, environment, tenant, and inventory scope are defined.
- [ ] Web, API, network, identity, event, cloud, storage, and supply chain are covered.
- [ ] Each entry point has an ID, interface, exposure, owner, and lifecycle.
- [ ] Access sources, principals, authentication, and authorization are clearly documented.
- [ ] Inputs, data, destinations, and dependencies are described.
- [ ] Trust boundaries and privilege transitions are marked on diagrams.
- [ ] Public, partner, internal, management, and workload-only access are separated.
- [ ] IPv4, IPv6, DNS, secondary routes, and direct origin paths are checked.
- [ ] Evidence distinguishes observed, confirmed, inferred, assumed, and unknown.
- [ ] Shared or third-party entry points have appropriate owners and authorization.
- [ ] Legacy, temporary, or orphaned entry points have disposition plans.
- [ ] Inventory is updated on releases, config changes, or decommissions.
- [ ] Critical entry points are linked to attack paths, controls, and test cases.

## Conclusion

Marking entry points pinpoints where actors can initiate interaction with a system and traces paths across trust boundaries. Good records describe interfaces, access sources, principals, data, destinations, owners, and evidence; diagrams should distinguish public, partner, internal, management, and workload access. Maintaining the inventory alongside architectural changes helps teams catch new or forgotten entry points and convert them into attack paths and targeted tests.
