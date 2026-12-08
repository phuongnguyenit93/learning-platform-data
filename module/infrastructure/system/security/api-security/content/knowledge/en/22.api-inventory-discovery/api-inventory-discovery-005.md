# Distinguishing Public, Partner, and Internal APIs

## 1. Why classify APIs?

A system may expose APIs to mobile applications, external customers, integration partners, internal services, and operational tasks. These caller groups have different trust levels, authentication methods, data scopes, and operational expectations. If all endpoints are lumped into a single group like "authenticated API" or "internal API", development teams struggle to define accurate security boundaries and easily grant broader permissions than needed.

Distinguishing between **public APIs**, **partner APIs**, and **internal APIs** helps answer three questions:

- Who is the intended audience designed to use the API?
- How is the trust relationship between the API-operating organization and the caller established and managed?
- What controls are needed for access, data, networking, contract changes, and operations?

This classification is based on **audience and trust boundary**. It does not by itself state whether an API allows anonymous access, nor does it indicate whether the API is open to the Internet or restricted to a private network. Those two factors must be recorded separately.

## 2. Defining the three API groups

| Group | Intended audience | Trust relationship | Examples |
|---|---|---|---|
| Public API | Broad developers, customers, or external apps not belonging to a specifically approved partner group. | Open to a broad audience; callers may vary and are not trusted by default. | Developer product APIs, public lookup APIs, APIs for mobile/web clients. |
| Partner API | One or more identified partner organizations with an integration/governance relationship. | Trust is established per partner, contract, credential, scope, and onboarding/offboarding process. | Order exchange APIs with carriers, payment APIs, data sync APIs with dealers. |
| Internal API | Services, workloads, apps, or operational teams within the same organization and managed trust domain. | Intended only for identified internal workloads/principals; not every component on the internal network is trusted by default. | APIs between order-service and inventory-service, service mesh admin APIs, internal APIs for batch workers. |

An API may have many consumers yet still belong to one primary audience group. For instance, a carrier API serving only contracted merchants is a partner API, even if the endpoint is reachable over the Internet. A publicly documented API open for developer registration can also be a public API while still requiring an API key or OAuth before use.

## 3. Do not confuse audience with network reachability

A common misconception is that "public API" means an unauthenticated endpoint, while "internal API" means a safe endpoint simply because it resides on an internal network. Both conclusions are wrong.

Classify along two independent axes:

1. **Audience/trust:** public, partner, or internal.
2. **Network exposure:** Internet-facing, private network, private link/VPN, service mesh, or loopback/local-only.

Examples:

| Audience | Network exposure | Interpretation |
|---|---|---|
| Public | Internet-facing | External developers can connect under a public contract; authentication and authorization may still be required. |
| Public | Private/VPN | Product-model public API delivered over private connections for specific environments/customers; access conditions must be documented. |
| Partner | Internet-facing | Partners call over the Internet using mTLS, OAuth client credentials, API keys, or agreed mechanisms. |
| Partner | Private link/VPN | Only partners connected via private links; per-partner authentication and authorization are still required. |
| Internal | Private network/service mesh | Internal services call each other via workload identity and policy; network location is just one defense layer. |
| Internal | Internet-facing due to misconfiguration | Unexpected exposure that must be handled as a configuration incident and re-assessed for risk. |

Do not use DNS names, subnets, or being behind a VPN as the sole proof of access rights. Network controls reduce the attack surface; the API must still verify the principal and action permissions.

## 4. Criteria for deciding an API's classification

When inventorying an API, evaluate the following criteria:

| Criterion | Public API | Partner API | Internal API |
|---|---|---|---|
| Caller | Broad audience, possibly not known in advance by organization. | Registered partner organizations/applications. | Workloads or apps within the internal trust domain. |
| Onboarding | Developer registration, self-service, or public process. | Due diligence, contracts, approvals, and per-partner configuration. | Workload identity issuance, service ownership, and deployment processes. |
| Identity | User/client identity, OAuth, API key, or bounded anonymous access. | Dedicated partner/client identity, optionally bound to tenant and environment. | Workload identity, mTLS, service tokens, or platform identity. |
| Authorization | Scopes/roles, user permissions, and object permissions. | Scopes by partner, tenant, function, object, and contract. | Service-to-service permissions by workload and operation. |
| Data | Defined data suitable for a broad audience. | Data exchanged per partner integration purpose/contract. | Internal data scoped to service responsibilities and permissions. |
| Contract | Documentation, versioning, and support for external developers. | Integration contract, SLA, schema, and change schedule with partners. | Inter-team/service contracts, compatibility, and release coordination. |
| Lifecycle | Developer support, quotas, public version deprecation. | Onboarding, credential rotation/revocation, suspension, and partner offboarding. | Service ownership, deployment lifecycle, and workload identity revocation. |
| Monitoring | Abuse, scraping, enumeration, quotas, and anomalous traffic. | Traffic by partner, credential, tenant, and SLA. | East-west traffic, service identity, policy violations, and lateral movement. |

Do not classify solely by endpoint names like `/public`, `/partner`, or `/internal`. Path names are useful conventions but do not replace metadata, policies, and runtime enforcement.

## 5. Public APIs: designing for broad, untrusted callers

Public APIs are designed for a broad external audience to discover and integrate. Callers can be third-party apps, browsers, mobile apps, automated scripts, or unauthenticated users. Because you cannot rely on a fixed set of callers, the API needs clear contracts and abuse controls from the start.

### Authentication and authorization

- Explicitly decide which endpoints genuinely allow anonymous access. If an endpoint requires identity, enforce server-side authentication on every request.
- For user-facing APIs, validate access tokens/sessions and verify audience, scopes, expiration, and principal.
- For public clients such as SPAs/mobile apps, never embed shared client secrets in distributed binaries or source code. Use appropriate flows such as Authorization Code with PKCE where applicable.
- For sensitive operations, enforce permissions at function, object, property, and tenant levels. Do not treat an API key or knowledge of a URL as authorization to access all data.
- Return minimal data, avoiding internal information leaks via error messages, stack traces, or metadata.

### Abuse prevention

Public APIs require quotas and rate limits keyed by principal, API key/client, IP, or tenant; do not rely solely on IP because callers may share NATs, proxies, or rotate addresses. Limit page sizes, filter complexity, uploads, request bodies, concurrent requests, and resource-intensive operations. Implement detection for scraping, enumeration, credential stuffing, and anomalous traffic.

### Contracts and developer support

Publish OpenAPI specs, SDKs, and changelogs as appropriate, defining error semantics, pagination, idempotency, rate limits, and deprecation rules. Never include admin, debug, or internal data endpoints in public specs simply because they share the same host.

Public does not mean all data is public. An API can be public in audience while returning only the authenticated user's own data according to their permissions.

## 6. Partner APIs: per-partner trust

Partner APIs serve identified organizations, typically exchanging data or executing business processes under contract. That a partner has been onboarded does not mean every request from that partner is permitted.

### Partner identification

- Issue dedicated credentials per partner, per environment, and when needed per integration/workload.
- Use OAuth client credentials, mTLS, private key JWTs, or API keys according to capabilities and required assurance levels.
- Bind credentials to client/partner ID, audience, scopes, tenant, and active status.
- Maintain expiration, rotation, revocation, and compromised key/certificate handling processes.
- Never share a single API key across all partners; if one partner is compromised, you must be able to revoke them individually without disrupting the entire ecosystem.

### Authorization and data

Partner A may only access agreed-upon resources and operations. The server must check partner identity, tenant mapping, function permissions, object ownership/relationships, and business limits. Never rely solely on `partnerId` or `tenantId` sent in the request; bind them to the verified identity.

Share only fields required for the integration purpose. Use dedicated schemas/DTOs, data classification, appropriate encryption, and auditing for high-impact actions. Define how long partners may read data and whether copies may be retained or forwarded to third parties.

### Onboarding and offboarding

Partner processes should document the internal owner, legal entity/partner, use case, environments, endpoints, data, scopes, credentials, IP/network requirements if any, SLA, and incident contacts. When terminating an integration, revoke keys/certificates/tokens, delete or disable webhooks, stop jobs, remove allowlists, and handle data per contract.

Partner APIs may be Internet-facing or run over private links. Private connectivity does not eliminate the need for per-partner authentication and authorization.

## 7. Internal APIs: protecting east-west traffic

Internal APIs are designed for services or workloads within the same organization. However, internal networks can be breached via a weak service, leaked credential, misconfiguration, or compromised workload. Once an attacker gains a foothold, unprotected internal APIs enable lateral movement.

### Workload identity

- Identify callers using workload identity, mTLS certificates, or tokens issued by an internal identity system.
- Give each service its own identity; avoid a single shared credential across an entire cluster.
- Verify issuer, audience, scopes, and credential status on the receiving service.
- Restrict which services may call which operations; never assume all pods in the same subnet are trustworthy.
- When a service calls downstream on behalf of a user, pass a verified delegation context instead of forwarding arbitrary headers.

### Network and service boundaries

Network policies, service meshes, firewalls, and private DNS can restrict connection paths. Yet authorization is still required at the application/service boundary because one service may be called from multiple sources and expose functions of varying sensitivity.

Do not grant an internal API global data access simply because it is not Internet-exposed. Apply least privilege to databases, queues, object storage, and secret managers; separate read, write, admin, and batch permissions.

### Operations

Document service owners, upstream/downstream dependencies, contract versions, SLOs, timeouts, retries, circuit breakers, quotas, and runbooks. When deploying or scaling services, identities and policies should update automatically and revoke cleanly when workloads terminate.

## 8. Comparing key controls

| Control | Public | Partner | Internal |
|---|---|---|---|
| Authentication | Per endpoint; anonymous only when intentionally allowed. | Always verify partner/client identity per contract. | Verify workload/service identity. |
| Authorization | User, client, function, object, property, and tenant. | Partner, tenant, function, object, and data sharing scope. | Service, operation, resource, and delegation context. |
| Credentials | OAuth/session/API key; never store secrets in public clients. | Separate credentials per partner/integration, rotation, and revocation. | Short-lived credentials/workload identity; minimize shared secrets. |
| Network | Internet edge, WAF/gateway, and egress policies. | Internet or private link; allowlists are supplementary only. | Private network/service mesh and east-west policies. |
| Rate/resource limits | Quotas and anti-abuse per caller/tenant. | Quotas per partner and SLA. | Concurrency, budgets, and quotas per service/operation. |
| Data protection | Response minimization, privacy, and public disclosure policies. | Purpose limitation, tenant isolation, and data agreements. | Data classification, least privilege, and service boundaries. |
| Change management | Versioning, changelogs, and public deprecation. | Notifications, migration windows, and partner testing. | Contract tests and inter-team release coordination. |
| Monitoring | Abuse, scraping, enumeration, and availability. | Partner-specific traffic, SLA, and credential misuse. | East-west anomalies, lateral movement, and policy violations. |

This serves as a starting baseline for design. Endpoints holding sensitive data or carrying financial impact require additional controls regardless of classification.

## 9. Can one API serve multiple caller groups?

Yes, but avoid ambiguous policies on a single endpoint. If the same API serves public developers, partners, and internal services, distinguish callers by verified identity and enforce policies per principal. Consider splitting audiences, hostnames, routes, or API products when groups have different contracts, data, SLAs, or security requirements.

For example, `POST /v1/orders` might be called by:

- A customer mobile app to create the user's own order.
- A logistics partner to update delivery status for an assigned order.
- An internal `checkout-service` to create an order after completing checkout.

These three callers must not share a single `API_USER` role. The customer can create orders within user scope; logistics can update only specific fields/statuses on assigned orders; the checkout service can create orders per the internal contract. The server must check identity, function permissions, object relationships, field allowlists, and tenant for each caller type.

If policies become too complex to distinguish safely within one endpoint, split the endpoints, API products, or service boundaries. Splitting routes clarifies contracts, though server-side authorization remains mandatory.

## 10. Sample inventory template for an API

An inventory record can use the following fields:

| Field | Information to record |
|---|---|
| API ID/name | Unique name and business description. |
| Classification | Public, partner, or internal; multiple audiences may be listed if justified. |
| Network exposure | Internet, private, VPN/private link, service mesh, or local. |
| Owner | Accountable team and operational contacts. |
| Consumers | Consuming applications, partners, services, or developer groups. |
| Entry points | Hostname, path, method, protocol, and version. |
| Identity model | Anonymous, user session, OAuth client, mTLS workload, API key. |
| Authorization model | Roles/scopes, object, tenant, property, and policy owner. |
| Data classification | Inbound/outbound data types, sensitivity level, and retention. |
| Dependencies | Databases, queues, storage, downstream APIs, and providers. |
| Limits | Rate limits, quotas, body/page sizes, timeouts, and concurrency. |
| Contract | OpenAPI/schema version, changelog, and compatibility policy. |
| Lifecycle | Active, deprecated, planned retirement, and review date. |
| Security controls | TLS, WAF/gateway, mTLS, egress, auditing, encryption, and secret handling. |
| Monitoring | Metrics, alerts, SLOs, abuse detection, and incident runbook. |

Abbreviated example record:

```yaml
api_id: logistics-shipment-status-v1
classification: partner
network_exposure: internet-facing
owner: fulfillment-platform
consumers:
  - partner: carrier-a
identity:
  type: oauth-client-credentials
  audience: logistics-api
  partner_binding: required
authorization:
  scopes:
    - shipment:status:update
  object_scope: assigned-shipments-only
data:
  classification: confidential-business
limits:
  requests_per_minute_per_partner: 300
lifecycle:
  state: active
  contract_version: v1
```

This is an illustrative example, not a standard schema. Never put real secrets into the inventory; record only secret references or non-sensitive key identifiers. Limits should reflect service capacity and caller agreements.

## 11. Workflow for classifying a new API

When creating or discovering a new API, follow these steps:

1. **Define the use case:** what business capability does the API solve and what data passes through it?
2. **Identify the audience:** broad developers/customers, approved partners, or internal workloads?
3. **Define the trust relationship:** who issues identities, who manages callers, and how are credentials provisioned/revoked?
4. **Determine network exposure:** is the endpoint routed via the Internet, private network, VPN, private link, or service mesh?
5. **Select the authorization model:** function permissions, object/tenant relationships, properties, and business rules.
6. **Assess data and impact:** personal, financial, or internal data; read/write, export, admin actions, and side effects.
7. **Select operational controls:** quotas, timeouts, retries, versioning, SLA, monitoring, and incident response.
8. **Record in inventory and assign owner:** update contracts, consumers, dependencies, status, and review date.
9. **Test:** verify authorized callers succeed, unauthorized callers are denied, and network paths and resource limits operate properly.
10. **Review periodically:** check audiences, active consumers, credentials, scopes, exposure, and deprecation status.

## 12. Anti-patterns to avoid

| Anti-pattern | Risk | Mitigation |
|---|---|---|
| Calling an API internal because the hostname is private | A compromised workload can call laterally and abuse privileges. | Use workload identity and per-operation authorization. |
| Assuming public API means anonymous | May omit authentication on private data or sensitive operations. | Define anonymous access explicitly per endpoint. |
| Sharing one API key across all partners | Cannot isolate or revoke an individual partner. | Separate credentials, scopes, and quotas. |
| Letting a partner ID from the request body dictate permissions | Caller can spoof partner/tenant. | Bind partner from verified identity and policies. |
| Treating VPN/IP allowlists as the sole control | Callers inside the network path can still lack permissions or be compromised. | Combine authentication, authorization, and network controls. |
| Sharing one service account across all services | One compromised service can impersonate many workloads. | Dedicated identities and least privilege. |
| Sharing an endpoint across audiences without separate policies | Permissions and data become intermingled. | Per-principal policies or split API products/routes/services. |
| Inventorying only URLs | Lacks owners, data, callers, permissions, and lifecycles. | Maintain a complete inventory with accountable owners. |
| Failing to revoke credentials when partners/services stop | Stale credentials remain open access paths. | Offboarding, revocation, and periodic reviews. |

## 13. Testing classification and access controls

Testing must prove that inventory classifications match actual endpoint behavior. For each API, build a caller matrix covering anonymous, customer/user, partner A, partner B, authorized internal service, and unauthorized internal service.

| Test case | Action | Expected result |
|---|---|---|
| Public endpoint requiring login | Call without a token, then call with a valid user. | First request denied; second succeeds only within user permissions. |
| Anonymous endpoint | Call publicly published functionality. | Returns only approved data/operations; enforces quotas and abuse controls. |
| Partner isolation | Partner A alters ID/tenant to access Partner B's data. | Denied; zero cross-partner data leakage. |
| Partner credential revocation | Revoke A's credentials and retry. | Old credentials rejected within revocation SLA. |
| Internal workload identity | Service without identity or wrong-audience token calls API. | Denied. |
| Internal least privilege | Valid service calls an out-of-scope operation. | Denied by function/resource policy. |
| Network exposure | Attempt to reach internal API from an unauthorized network. | Blocked by network controls; if reachable, application identity/policy still denies. |
| Multi-audience endpoint | Call the same route with each principal type. | Each principal receives only permissions and fields matching its policy. |
| Rate/resource limits | Generate traffic exceeding quota by user/partner/service. | Throttled with appropriate metrics/alerts emitted. |
| Inventory drift | Add a new route or consumer without owner/classification. | CI/review or discovery workflow flags it and requires an inventory update. |

Beyond status codes, inspect response bodies, returned data, database mutations, events, files, outbound requests, and audit logs. A request returning `403` after already causing side effects is still a security flaw.

## 14. Monitoring and lifecycle governance

An inventory is only useful when updated alongside real changes. Combine declarative data (specs, gateway configs, service registries, IaC) with discovery from traffic, DNS, load balancers, service meshes, and deployment logs. Automated discovery helps uncover forgotten endpoints, though owners should confirm before changing policies.

Monitor these signals:

- Public APIs: anomalous traffic, enumeration, scraping, credential stuffing, quota exhaustion, and endpoints absent from contracts.
- Partner APIs: credentials used from unfamiliar sources, partners calling wrong scopes, rising errors, SLA breaches, or cross-tenant calls.
- Internal APIs: unfamiliar workloads, new service-to-service calls, privilege escalation, lateral movement, and access from unexpected namespaces.
- All groups: new unowned endpoints, legacy API versions, expiring TLS/certificates, unrotated secrets, and routes with no remaining consumers.

Every API requires an owner, a review date, and a decommissioning process. When retiring an API, notify consumers, stop traffic, revoke credentials, remove routes/network policies, delete unused secrets/configs, and retain audit evidence per policy.

## 15. Checklist for distinguishing public, partner, and internal APIs

- [ ] Are the primary audience and API use case clearly documented?
- [ ] Is classification based on caller/trust relationship rather than merely hostname or network location?
- [ ] Is network exposure recorded separately: Internet, private, VPN/private link, or service mesh?
- [ ] Is it explicitly defined which endpoints are anonymous and which require authentication?
- [ ] Are user, partner, and workload identities verified against trusted sources?
- [ ] Does authorization check function, object, property, and tenant per request?
- [ ] Are credentials issued individually per user/client/partner/workload with scopes, rotation, and revocation?
- [ ] Do network policies supplement application authorization rather than replace it?
- [ ] Are data classification, response fields, retention, and sharing purposes defined?
- [ ] Are quotas, timeouts, retries, concurrency, and abuse detection tailored to the audience?
- [ ] Are contracts, versioning, deprecation, and owners recorded in the inventory?
- [ ] Are tests run for valid/invalid callers, cross-tenant access, revoked credentials, and network paths?
- [ ] Are monitoring, auditing, review dates, and decommissioning procedures in place?

Public, partner, and internal APIs differ primarily by audience and trust relationship. Network exposure is a separate axis; authentication and authorization must still be enforced at every endpoint. When an inventory clearly documents callers, identities, permissions, data, network paths, contracts, and owners, an organization can select appropriate controls, limit the blast radius of leaked credentials, and catch APIs being used outside their intended design early.
