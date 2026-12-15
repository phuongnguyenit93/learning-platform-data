# gRPC endpoint: inventorying and protecting gRPC endpoints

A **gRPC endpoint** is a communication point through which a client invokes a method provided by a gRPC service. gRPC typically runs over HTTP/2 and uses Protocol Buffers (Protobuf) to describe services, methods, and message structures. A call is usually routed along a path of the form `/package.Service/Method`; request and response payloads are serialized according to the Protobuf schema, while metadata and status are carried in HTTP/2 headers and trailers.

In API attack surface management, gRPC inventorying must identify both services and individual methods, communication patterns, exchanged data, calling identities, required permissions, and intermediary infrastructure. Recording only a hostname or port is insufficient: a single listener can host multiple services, each service has multiple methods, and each method carries a different sensitivity level. A method reading public status has different protection requirements than a method modifying permissions, exporting data, or executing transactions.

A **gRPC endpoint inventory** is a structured catalog of gRPC services and methods, access addresses, schemas, streaming styles, authentication/authorization mechanisms, data, owners, dependencies, and operational controls. The catalog helps identify API entry points, understand trust boundaries, and prioritize hardening for high-impact methods.

## 1. What is a gRPC endpoint?

In gRPC, a service defines a group of methods. Clients invoke methods via stubs generated from a `.proto` schema or via compatible clients. Each method has a request type, a response type, and one of four primary communication patterns:

| Method Style | Exchange Pattern | Usage Example |
|---|---|---|
| Unary RPC | One request and one response | Looking up a profile, creating an order |
| Server streaming | One request, multiple responses from server | Monitoring status, receiving event streams |
| Client streaming | Multiple requests, one response | Uploading a batch of data or chunked content |
| Bidirectional streaming | Both sides send multiple messages in one stream | Synchronizing state or two-way event exchange |

A gRPC endpoint is typically identified by the combination of server address, service, and method. For example, `api.example.com:443` may expose the method `/commerce.orders.v1.OrderService/GetOrder`. Port `443` is only an example; gRPC can use other ports depending on configuration. Service types should not be inferred solely from port numbers.

### 1.1. Components of a call

A typical gRPC call consists of:

- **Transport:** an HTTP/2 connection, usually protected with TLS.
- **Path:** identifies the package, service, and method.
- **Headers and metadata:** routing, authentication, tracing, or application context information.
- **Message:** Protobuf-encoded request or response payload.
- **Trailers:** end-of-stream metadata, typically containing `grpc-status` and optionally `grpc-message`.
- **Deadline and cancellation:** processing time limit and call cancellation signal.

All of these components matter during inventorying. For instance, a method may require a token in metadata, enforce deadlines, accept large messages, or maintain long-lived streams. Inspecting only `.proto` definitions can miss runtime controls and transport configurations.

### 1.2. gRPC, gRPC-Web, and HTTP API gateways

Standard gRPC typically uses HTTP/2 and Protobuf. gRPC-Web is a browser-oriented variant that usually traverses a proxy or gateway performing protocol translation. Some systems also expose REST/JSON via gRPC-Gateway or Envoy transcoding.

When a service is reachable over multiple protocols, inventory every entry path and link them to the underlying service/method. Authentication, CORS, rate limiting, logging, and data validation policies at the gateway may differ from those at the gRPC server. Do not assume protections on one interface automatically apply to other access paths.

## 2. Why inventory gRPC endpoints?

gRPC is commonly used for service-to-service communication, internal backends, cloud platforms, and data processing systems. Consequently, many endpoints do not appear in lists of public websites or public REST APIs. However, internal endpoints can still be reached through compromised workloads, partner networks, VPNs, misconfigured gateways, or overly privileged identities.

Inventorying gRPC helps organizations:

- Discover services and methods missing from the service catalog or API inventory.
- Distinguish read, write, administrative, and high-business-impact methods.
- Identify public, private, mesh-only, or workload-restricted endpoints.
- Know which clients and workloads can invoke each method.
- Evaluate authentication, method-level authorization, and per-object permissions.
- Identify server reflection, health checking, and auxiliary endpoints.
- Control message sizes, streaming, deadlines, concurrency, and resource limits.
- Link schemas, repositories, pipelines, proxies, service meshes, and monitoring systems.
- Track changes to schemas, methods, listeners, and access permissions over the lifecycle.

A gRPC service may have no user interface yet still process sensitive data or grant permissions to other services. Inventorying must be based on reachability and method impact, not on whether the API is directly invoked by end users.

## 3. Asset scope and discovery sources

Before collecting data, define the organizations, cloud accounts, clusters, network zones, environments, and services in scope. Distinguish organization-managed endpoints from vendor or partner endpoints. An internal hostname may route to workloads belonging to another tenant; testing authorization must be confirmed separately.

### 3.1. Schema and source code sources

Useful sources include:

- `.proto` files and repositories containing service, method, message, enum, and package definitions.
- Server/client code, generated stubs, and interceptors.
- API specifications, service catalog documentation, and architecture diagrams.
- Build manifests, dependency manifests, and artifact registries.
- CI/CD pipelines building or deploying gRPC services.
- Organization-managed schema registries or descriptor stores.

Schemas describe the intended communication contract, but do not prove a method is deployed or enabled at runtime. A service might register additional dynamic implementations, or an older deployment might still serve methods removed from the current repository. Reconcile schemas with configurations and runtime state.

### 3.2. Infrastructure and network sources

Cloud inventories, Kubernetes services/ingress, service meshes, load balancers, API gateways, DNS, firewalls, security groups, and proxy configurations reveal listener addresses, ports, protocols, and access paths. Inventory internal listeners, public listeners, cross-zone links, and partner connections.

For HTTP/2, determine whether proxies or load balancers support end-to-end gRPC or perform protocol translation. Record where TLS terminates, where re-encryption occurs, and where client authentication happens. If TLS terminates at a proxy, understand how the proxy authenticates to upstreams and forwards identity to backends.

### 3.3. Runtime and observational sources

Application logs, proxy access logs, service mesh telemetry, distributed tracing, audit logs, and metrics show which services/methods are invoked, which clients call them, and what statuses are returned. This data helps catch active unregistered methods or legacy methods still receiving traffic.

Logs showing no calls over a window do not prove a method does not exist. A method may only be called on events, seasonally, or during emergency procedures. Reconcile with owners, schemas, and configurations before deciding to retire it.

### 3.4. Identity and permission sources

IAM, workload identities, service accounts, certificate inventories, secrets managers, OAuth/OIDC client registries, and service mesh policies help identify which clients can connect. Map identities to service invocation rights and individual method permissions. Do not simply write "uses mTLS" or "uses tokens"; specify the verified identity and effective granted permissions.

## 4. Information fields required in the inventory

Create records at both the service and method levels. The service level describes listeners, owners, and infrastructure; the method level describes behavior, data, streaming style, and access policies.

| Group | Information Field | Questions to Answer |
|---|---|---|
| Identification | Service ID, package, service name, method name | Which service/method is this? |
| Address | Hostname, port, authority, network zone | Along which path do clients reach it? |
| Protocol | HTTP/2, TLS, gRPC-Web, or gateway translation | Which protocol is used on each hop? |
| Schema | Proto file, descriptor version, request/response type | How is the data described? |
| RPC Type | Unary, server streaming, client streaming, bidirectional | How does the request/response flow behave? |
| Exposure | Public, private, mesh-only, partner, restricted | Which subjects can reach it? |
| Identity | User, service account, workload identity, certificate | Who or which workload calls the method? |
| Authorization | Method permission, resource scope, tenant boundary | What is the caller allowed to do on which resources? |
| Data | Data types, sensitivity, storage locations, destinations | What data passes through the method? |
| Runtime limits | Deadline, message size, stream duration, concurrency | How are resources bounded? |
| Controls | TLS/mTLS, interceptor, rate limit, audit, validation | Which controls are enforced? |
| Dependencies | Proxy, mesh, database, queue, downstream service | Which components does the method depend on? |
| Ownership | Owner team, technical contact, business service | Who is responsible? |
| Lifecycle | Active, deprecated, disabled, review date | Is the method still needed? |

If a field cannot yet be determined, use an `unknown` or `pending-validation` state and assign an owner to verify it. Do not infer exposure from service names, namespace names, or default ports.

### 4.1. Recording individual methods separately

A service may expose methods like `GetOrder`, `CreateOrder`, `CancelOrder`, and `ExportOrders`. Although they share a listener and schema package, their impact levels differ. The inventory should record each method, RPC style, data type, permissions, and specific limits individually.

For example, `GetOrder` must verify the caller has permission to read the exact order and tenant; `CancelOrder` must verify state-modification rights, business validity, and duplicate-processing protection; `ExportOrders` may require scope limits, approvals, or special auditing because it produces bulk data.

### 4.2. Schemas and version compatibility

A Protobuf schema is a contract between client and server. When recording versions, note the repository or descriptor used to build, package, version, and change history. Changing field numbers, data types, enums, or semantics can affect older clients.

When editing schemas, do not reuse removed field numbers; mark removed fields or names with `reserved` per Protobuf rules. Compatibility changes must be checked against deployed clients. Schema registries and artifacts require owners, write permissions, and history to prevent unverified descriptors from entering use.

## 5. Authentication, authorization, and trust boundaries

gRPC does not automatically provide an authentication and authorization policy for every application. Protection depends on transport credentials, metadata, interceptors, identity providers, and business logic.

### 5.1. TLS and mutual TLS

TLS protects confidentiality and integrity in transit while authenticating the server via certificate. Mutual TLS (mTLS) adds client certificate verification so the server can identify the calling workload or organization. Manage certificate lifecycles, trusted CAs, SANs, expiration, revocation, and key rotation.

If TLS terminates at a load balancer or service mesh sidecar, document the encryption boundary clearly. Ensure proxy-to-backend connections are protected as required and backends only trust identity metadata verified by the proxy over a trusted channel. Never accept externally supplied client identity headers unless the gateway strips and regenerates them securely.

### 5.2. Metadata and tokens

gRPC metadata is typically transmitted as HTTP/2 headers. Applications may use metadata to send bearer tokens, tenant IDs, request IDs, tracing context, or business details. Binary metadata uses the `-bin` suffix per gRPC library conventions.

Do not log tokens, cookies, or secrets. Client-supplied metadata must not be trusted implicitly; tenant IDs or user IDs in metadata must be validated against the authenticated identity and server-side permissions. Limit metadata size to prevent abnormal requests from consuming resources.

### 5.3. Service-, method-, and object-level authorization

Authentication tells who the caller is; authorization determines which actions the caller can perform. Check permissions on the server for each method and each data object. A policy might allow a workload to invoke `GetOrder`, yet it must still verify that the workload is authorized to read that specific order ID and tenant.

Do not rely on method or package names to determine trust levels. An internal service may be called by many workloads with different privileges. Apply least privilege, separate read/write/admin permissions, and revoke unused identities.

### 5.4. Interceptors and centralized controls

Client and server interceptors can implement shared logging, tracing, authentication, authorization, deadlines, or error handling. While useful, verify that interceptors are attached to every server, service, and method needing protection. A newly added server or method registered outside the common wrapper could bypass intended controls.

Sensitive logic still needs enforcement at the appropriate layer. For example, per-record permission checks belong near business and data logic rather than relying solely on a coarse role-checking interceptor.

## 6. Reflection, health checking, and auxiliary endpoints

Beyond business services, gRPC may expose auxiliary services. These must be included in the inventory because they can disclose information or affect observability and operations.

### 6.1. Server reflection

gRPC Server Reflection lets clients query descriptors to discover services, methods, and schemas published by the server. Tools like `grpcurl` can use reflection to list services and describe methods when enabled.

Reflection is helpful for development and debugging, but leaving it broadly open in production can disclose API structure, method names, and data types. Reflection itself does not grant permission to invoke business methods. Explicitly decide which environments enable it, who can access it, and whether it should be restricted via a management network or dedicated identity.

If reflection is disabled in production, inventorying can still use `.proto` files, descriptor sets, API documentation, or a managed schema registry. Do not enable public reflection merely for inventory convenience.

### 6.2. Health checking

The gRPC Health Checking Protocol typically provides service `grpc.health.v1.Health` with methods `Check` and `Watch`. Load balancers or orchestrators use health status to decide whether to route traffic to an instance. The inventory should record checked service names, endpoints, callers, and exposed status details.

Health endpoints should return the minimum information needed for operations. Do not include stack traces, secrets, connection strings, or sensitive configuration details in health responses. If the health service is accessible from broad networks, consider restricting exposure and rate.

### 6.3. Metrics, admin, and debug services

A gRPC process may simultaneously open metrics endpoints, pprof/debug endpoints, admin APIs, or control interfaces. These endpoints may use different protocols and ports than the main gRPC listener. Inventory them separately and identify network bindings, owners, permissions, and exposed data. Do not assume they are protected simply because the main gRPC service uses mTLS.

## 7. Streaming and resource limits

Streaming creates longer-lived connections than unary calls and can hold resources throughout the exchange. When inventorying, record stream direction, duration, message counts, message sizes, data rates, and stream cancellation handling.

Controls to consider:

- **Deadline:** set appropriate completion times; clients should pass deadlines and servers must respect deadlines/cancellations.
- **Message size:** limit request/response sizes to prevent excessive memory consumption.
- **Stream duration:** enforce limits or reconnection mechanisms for long-lived streams.
- **Concurrency:** limit simultaneous calls and streams per client or workload.
- **Flow control:** leverage HTTP/2 flow control and avoid unbounded application buffering.
- **Rate limiting:** limit call frequency by identity, method, or tenant.
- **Compression:** inspect compression settings, bound decompressed data sizes, and avoid processing unbounded payloads.
- **Cancellation:** release resources and halt server-side work when the client cancels or the deadline expires.

A streaming method can generate substantial impact even without high request rates because each stream retains state and resources over long periods. Apply dedicated limits and monitoring for streaming methods.

## 8. Error handling, logging, and observability

gRPC uses standard status codes such as `OK`, `INVALID_ARGUMENT`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `RESOURCE_EXHAUSTED`, `DEADLINE_EXCEEDED`, `UNAVAILABLE`, and `INTERNAL`. Status codes help clients handle errors, while `grpc-message` and trailer metadata should never contain stack traces, queries, tokens, or sensitive data.

Logs and tracing should support tracing service, method, caller, status, latency, and request correlation IDs. Avoid logging full payloads if they contain personal data or secrets. For streaming, record lifetimes, message counts, and termination outcomes appropriately while bounding metric label cardinality to avoid creating excessive time series.

Useful signals include:

- Error rates by service and method.
- Unusual `UNAUTHENTICATED` or `PERMISSION_DENIED` calls.
- Spikes in `RESOURCE_EXHAUSTED` and `DEADLINE_EXCEEDED`.
- Streams living longer than policy or carrying abnormal traffic.
- New methods or new clients appearing outside the inventory.
- Changes to certificates, identities, interceptors, or access policies.
- Reflection or admin endpoints called from unexpected sources.

## 9. Scoped inspection of gRPC endpoints

Before inspecting, confirm hostnames, ports, services, environments, access rights, and boundaries. Testing in production requires explicit approval, especially for mutating or streaming methods.

### 9.1. Inspection from schemas and configurations

Prioritize reading `.proto` files, generated descriptors, service registrations, interceptors, IAM policies, TLS configs, and proxy rules. This builds a method catalog without sending requests to running systems. Reconcile packages/services/methods in schemas with implementations and release notes.

### 9.2. Runtime discovery when authorized

If reflection is enabled on the server and the endpoint is in scope, `grpcurl` can list services or describe methods without invoking business methods:

```bash
# List services on an approved TLS endpoint
grpcurl api.example.com:443 list

# Describe a specific service
grpcurl api.example.com:443 describe commerce.orders.v1.OrderService
```

These commands rely on server reflection. If reflection is disabled, use schemas or descriptors provided by the owner. Never use plaintext mode in production; in isolated lab environments, use only the transport settings aligned with the lab design.

If authentication is required, use test credentials provisioned through proper workflows and avoid placing tokens into shell history or documentation. Do not invoke mutating methods merely for discovery. For methods needing testing, use approved environments, test accounts, and test payloads.

### 9.3. Verifying controls

Items to verify include:

1. Does the endpoint require TLS and validate certificates properly?
2. Are mTLS or tokens enforced for the intended caller groups?
3. Does every method enforce authorization policies and per-object permission checks?
4. Is client-supplied metadata validated and bounded?
5. Do reflection, health, metrics, and debug services have appropriate exposure?
6. Are deadlines, message sizes, stream durations, and concurrency bounded?
7. Do statuses, logs, and traces support investigation without leaking data?
8. Are the gateway and backend consistent on authentication, authorization, and rate limits?

Do not fuzz, generate load, send large payloads, or attempt exploitation against live endpoints without specific approval and bounds. Record timestamps, tools, test identities, method scope, and redacted evidence.

## 10. Prioritizing findings for remediation

| Finding | Potential Impact | Initial Remediation Direction |
|---|---|---|
| Unexpected public gRPC listener | Opens direct entry points to backends | Verify owner, public necessity, TLS, and access policy |
| Sensitive method lacks authorization | Callers can read or modify unauthorized resources | Add method-level and object/tenant-level checks |
| mTLS terminates at proxy with unprotected upstream | Identity or data could be exposed on internal hops | Protect proxy-to-backend traffic and verify trust boundaries |
| Unnecessarily public reflection | Discloses services, methods, and schemas | Disable or restrict reflection by environment and identity |
| Health/debug/metrics endpoints leak info | Exposes status or operational details | Minimize response details and restrict network/permissions |
| Streaming lacks proper bounds | Holds resources long-term or causes exhaustion | Set deadlines, stream/message/concurrency limits, and monitor |
| Metadata or logs contain tokens | Credential leakage | Redact data, revoke exposed tokens, and fix logging policy |
| Schema and runtime mismatch | Unmanaged legacy or new methods | Reconcile descriptors, implementations, and deployments |
| Gateway policy differs from backend | Potential paths bypassing intended controls | Synchronize policies and check direct access paths |

Prioritize based on reachability, data sensitivity, method privileges, service criticality, and blast radius. Do not conclude an endpoint is exploitable solely because reflection is enabled or a listener port is reachable; evidence of permissions, configuration, and actual impact is required.

## 11. Lifecycle and change tracking

gRPC endpoints change when methods are added, schemas updated, new services deployed, listeners modified, reflection enabled, certificates rotated, or service mesh policies edited. The inventory should integrate with development and release workflows.

Reference lifecycle:

1. **Registration:** owner declares the service, intended methods, environments, data, and clients.
2. **Design:** define schema, RPC styles, authn/authz, limits, and observability.
3. **Review:** inspect network boundaries, reflection, health, proxies, and dependencies.
4. **Deployment:** link descriptors/versions to artifacts and runtime configurations.
5. **Operations:** monitor methods, callers, statuses, latency, streams, and permission changes.
6. **Periodic review:** confirm owner, active methods, clients, and policies.
7. **Retirement:** remove methods or services under compatibility plans; revoke permissions, DNS, certificates, and related routes.

Changes to monitor include new methods, modified schema fields, listeners becoming public, new client identities, new roles, re-enabled reflection, changed message limits, bypassed interceptors, or proxies altering TLS termination.

Tracking metrics may include:

- Percentage of critical services/methods with confirmed owners and schema versions.
- Percentage of sensitive methods with reviewed authorization policies.
- Number of unapproved public or partner endpoints.
- Number of services with reflection enabled in production and number properly restricted per policy.
- Percentage of streaming methods with appropriate deadlines and resource limits.
- Number of unused identities or clients retaining invocation rights.
- Time from appearance of a new method to its entry into the inventory.
- Percentage of services with sufficient logs and metrics for investigation.

Metrics require clear scope and denominators. If the inventory does not yet cover every cluster or region, the percentage of reviewed methods does not represent the entire system.

## 12. Example gRPC endpoint record

The following example describes an order-reading method. Values only illustrate the inventory structure.

```yaml
grpc_endpoint:
  service_id: SVC-ORDERS-001
  authority: orders.internal.example:443
  package: commerce.orders.v1
  service: OrderService
  method: GetOrder
  full_method: /commerce.orders.v1.OrderService/GetOrder
  environment: production
  transport:
    protocol: HTTP/2
    tls: enabled
    mtls: workload-identity-required
  rpc:
    type: unary
    request_type: GetOrderRequest
    response_type: GetOrderResponse
  exposure:
    network: service-mesh-only
    public: false
  identity:
    caller: orders-reader-workload
    authentication: workload-certificate
    authorization: method-and-order-tenant-scope
  data:
    classification: confidential
    fields: order-status-and-customer-reference
  limits:
    deadline: policy-defined
    max_request_bytes: policy-defined
    max_response_bytes: policy-defined
  controls:
    server_interceptor: authentication-authorization-audit
    reflection: disabled-in-production
    health_check: restricted
    logging: metadata-redacted
  dependencies:
    - orders-database
    - identity-platform
  ownership:
    owner_team: commerce-platform
    technical_contact: commerce-oncall
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: proto-descriptor-runtime-config
    validation_status: owner-confirmed
```

When verifying the record, check the actual listener, confirm the method is registered, verify the caller identity matches the expected workload, and ensure permissions are scoped by order and tenant. Values such as `mtls: workload-identity-required` or `reflection: disabled-in-production` must be backed by corresponding configuration and runtime evidence.

## 13. gRPC endpoint inventory checklist

- [ ] Accounts, clusters, network zones, environments, and endpoints in scope are defined.
- [ ] Service, package, method, and full method path are recorded.
- [ ] Each method records RPC type, request/response types, and schema version.
- [ ] Address, port, HTTP/2, TLS, and TLS termination points are identified.
- [ ] Access paths through gateways, proxies, and service meshes are described.
- [ ] Caller identities, mTLS/tokens, and effective permissions are reviewed.
- [ ] Sensitive methods enforce method-level and object/tenant-level authorization.
- [ ] Metadata is validated, bounded, and redacted from logs when containing sensitive data.
- [ ] Reflection, health, metrics, admin, and debug services are inventoried separately.
- [ ] Streaming enforces appropriate deadlines, message limits, duration limits, and concurrency limits.
- [ ] Statuses, logging, tracing, and auditing support investigation without leaking secret payloads.
- [ ] Schemas are version-controlled and reconciled with runtime.
- [ ] Clients, dependencies, owners, and lifecycle states are recorded.
- [ ] Runtime testing has appropriate approvals, limits, and test accounts.
- [ ] Changes to methods, schemas, listeners, permissions, and proxies are tracked periodically.

## Conclusion

A gRPC endpoint is the entry point of a service and method defined with Protobuf, typically transported over HTTP/2. A thorough inventory moves from services down to individual methods, capturing streaming styles, schemas, transport, callers, permissions, data, and auxiliary endpoints. By reconciling schemas with runtime, enforcing TLS/mTLS, applying method- and object-level authorization, bounding streaming resources, governing reflection, and tracking changes, organizations gain clear visibility into workload communication paths and reduce the risk of a gRPC endpoint being abused to affect data or other services.
