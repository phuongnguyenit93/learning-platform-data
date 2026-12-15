# Service Mesh

## Learning Objectives

After this lesson, you can:

- Explain the role of a service mesh in service-to-service communication and identify its attack surface components.
- Distinguish the control plane, data plane, workload identity, service discovery, and traffic management.
- Describe how mTLS protects inter-workload connections and recognize its limitations.
- Design certificate lifecycles, trust domains, authentication policies, and inter-service authorization.
- Identify risks from sidecar/ambient proxies, control plane APIs, route configurations, ingress/egress, and mesh bypass paths.
- Evaluate failure modes, administrative privileges, multi-cluster trust, telemetry, and mesh supply chains.
- Test mesh configurations, identities, policies, and isolation capabilities within approved scope.

## 1. What is a service mesh?

A **service mesh** is an infrastructure layer used to manage and protect network communication between services in a distributed system. A mesh typically provides service discovery, connection encryption, workload authentication, service-identity-based authorization, traffic routing, retries, timeouts, circuit breaking, and telemetry.

In a common architecture, applications send requests through a proxy running alongside the workload or along the workload's network path. The proxy enforces communication policies and forwards requests to the target proxy/service. The control plane manages configuration, identity, and policy distribution for the data plane.

A service mesh helps apply uniform communication policies as service counts grow. However, it also introduces an infrastructure layer with privileges to observe and control inter-workload traffic. Misconfiguring the control plane, certificate authority, proxies, or policies can impact many services simultaneously.

**The service mesh is part of the network attack surface**, encompassing the control plane, data plane, proxies, certificates, service identities, discovery, policies, ingress/egress, telemetry, upgrade pipelines, and communication paths that bypass the mesh.

### 1.1. Why must the mesh be protected?

A mesh can:

- Observe or process the majority of east-west traffic between services.
- Issue or distribute credentials representing workload identities.
- Decide which workloads can connect to which services.
- Redirect traffic across versions, clusters, or network zones.
- Emit metadata and telemetry that may contain sensitive data.
- Create access paths through ingress gateways, egress gateways, or intermediary proxies.

An application bug typically affects a single service or resource group. A flaw in the trust domain, CA, control plane, or mesh-wide policy can affect many workloads simultaneously.

### 1.2. A service mesh does not replace all security layers

A mesh can authenticate workloads and govern service-to-service connections. It does not automatically replace:

- End-user authentication.
- Business authorization at APIs and objects.
- Infrastructure network segmentation.
- Application runtime and data protection.
- Application secret management.
- Administrative and CI/CD access controls.

mTLS between two workloads proves workload identity per configured trust; it does not prove an end user is authorized to read a specific record.

## 2. Control plane and data plane architecture

A service mesh is typically described in terms of two component groups.

### 2.1. Control plane

The control plane manages mesh configuration and state. Depending on the product, it may handle:

- Issuing or integrating with a certificate issuance system.
- Managing workload identities and trust domains.
- Distributing proxy configurations.
- Managing service discovery and endpoints.
- Applying authentication, authorization, and traffic policies.
- Tracking proxy status and configuration versions.
- Providing administrative APIs or interfaces.

The control plane generally holds high privileges because it can alter how services communicate. Management APIs, service accounts, admission webhooks, controllers, and certificate authorities must be protected as privileged infrastructure.

### 2.2. Data plane

The data plane directly processes traffic. In sidecar architectures, each workload runs a proxy alongside the application container. Some meshes use node-level proxies or an ambient/sidecarless model with node-level components and waypoint proxies.

The data plane can:

- Terminate and initiate TLS connections.
- Verify peer certificates.
- Enforce authorization policies.
- Route requests to endpoints.
- Apply timeouts, retries, and circuit breakers.
- Record access logs, metrics, and traces.

Proxies observe request metadata and may see plaintext contents after terminating mesh-layer TLS. Therefore, proxy configurations, logs, and access privileges must be restricted.

### 2.3. Control flow and data flow

~~~text
             Mesh administrator / CI
                       |
                       v
                Control plane
             config / identity / policy
                       |
             configuration + certs
                       |
          +------------+------------+
          |                         |
          v                         v
     Proxy A / Data plane      Proxy B / Data plane
          ^                         ^
          |                         |
       App A ---- service traffic ----> App B
          |                         |
          +------ telemetry --------+
                       |
                       v
             Metrics / logs / traces
~~~

The control plane governs configuration; the data plane enforces policies on traffic. The two planes maintain distinct trust boundaries. Ordinary workloads should never reach control plane management APIs.

### 2.4. Deployment variants

- **Sidecar:** a proxy runs alongside each pod or workload, handling inbound/outbound traffic.
- **Node-level proxy:** a single proxy per node serves multiple workloads per platform design.
- **Ambient/sidecarless:** traffic passes through a node-level layer and optionally through dedicated L7 waypoint proxies when needed.
- **Gateway-based:** specific traffic flows through centralized ingress/egress gateways.

Each model carries different data paths, policy enforcement points, and bypass risks. Inventories must reflect the actual deployment rather than assuming every mesh uses sidecars.

## 3. Service identity and workload identity

A service mesh must identify workloads to enforce mTLS and authorization. Identities can be represented using URI SANs, SPIFFE IDs, or platform-equivalent formats.

### 3.1. Identity differs from network address

IP addresses, pod names, or DNS names are insufficient proof of identity. Workloads can be rescheduled, IPs change, or multiple services can share a node.

Workload identities should bind to managed attributes such as:

- Service account or workload principal.
- Namespace, cluster, or environment.
- Trust domain.
- Service name and workload role.
- Audience or credential usage scope if supported.

Never treat self-declared workload labels as proof of identity unless the control plane verifies the authoritative source of those labels.

### 3.2. Trust domains

A trust domain defines the trusted identity realm. In multi-cluster or cross-organization systems, explicitly define which identities belong to which domains and the trust relationships between them.

Do not automatically trust every identity matching a valid format. Authorization policies must check specific principals or permitted principal groups.

### 3.3. Workload identity lifecycle

- Issue identities when workloads are created from authenticated sources.
- Bind identities to appropriate service accounts and namespaces.
- Never reuse another workload's identity.
- Revoke identities when workloads are deleted or suspected of compromise.
- Monitor issued workload identities no longer backed by active workloads.
- Control permissions to create service accounts and assign identities.

Overly broad or shared identities across services reduce accountability and widen blast radius.

## 4. Mutual TLS in a service mesh

Mutual TLS (mTLS) requires both peers to authenticate with certificates during the TLS handshake. Inside a mesh, proxies typically act on behalf of workloads to establish secure connections with peer proxies or target endpoints.

### 4.1. What mTLS provides

mTLS can provide:

- Traffic encryption in transit between peers.
- Certificate-based workload identity authentication.
- Data integrity protection across the TLS session.
- A foundation for enforcing authorization by verified principal.

mTLS does not by itself determine which APIs a workload can call or which actions an end user may perform. Authorization must be configured separately.

### 4.2. Strict and permissive modes

Some meshes offer strict mode (requiring mTLS) and a permissive compatibility mode allowing both mTLS and plaintext traffic. Permissive mode helps during migrations, but leaving it enabled long-term or broadly preserves unauthenticated communication paths lacking workload certificates.

- Enforce strict mode wherever readiness is met.
- Scope permissive mode strictly to namespaces or workloads undergoing migration.
- Track workloads not yet supporting mTLS.
- Assign expiration dates and owners to exceptions.
- Check direct paths that bypass proxies.

### 4.3. Certificate validation

Peer certificates must be checked against trust bundles, validity periods, chains, identities, and policies. Checking only which CA signed the certificate is insufficient; verify the principal matches the specific workload authorized by policy.

### 4.4. mTLS does not protect every hop

When traffic traverses ingress gateways, egress gateways, load balancers, or external services, check whether each hop uses TLS/mTLS. TLS between proxy A and proxy B does not prove traffic is encrypted from the client to the ingress or from the egress gateway to an external destination.

Map TLS termination and re-encryption across the full path.

## 5. Certificate authority and certificate lifecycle

Certificates serve as workload credentials and mesh trust anchors. The CA or certificate-issuing system is a high-value component.

### 5.1. Components to protect

- Root CAs and intermediate CAs.
- Signing keys and workload certificates.
- CSR approval or identity issuance APIs.
- Trust bundles and certificate distribution.
- Rotation controllers and secret stores.
- Control plane and data plane bootstrap processes.

Root signing keys require strict protection, such as HSMs or dedicated key management services. Never mount root CA private keys into proxies or workloads.

### 5.2. Certificate lifetime

Short-lived certificates narrow the window for abusing compromised credentials but increase issuance load and reliance on the control plane/CA. Select lifetimes based on rotation capability, availability, and security needs.

Do not extend lifetimes indefinitely merely to avoid issuance errors. Monitor certificate expiry, renewal failures, and remaining validity.

### 5.3. Rotation and revocation

- Automate rotation with tested procedures.
- Enable controlled key/certificate transition overlap.
- Revoke or distrust compromised credentials.
- Update trust bundles consistently.
- Verify proxies receive new certificates.
- Retire expired certificates and clean up cleanly.

In meshes with short-lived certificates, revocation may rely heavily on short TTLs and removing workload identities. Nonetheless, if a CA or signing key is compromised, maintain dedicated incident procedures to rotate trust anchors and reissue credentials.

### 5.4. Bootstrap trust

Bootstrapping is when a proxy or control plane first receives configurations and trust material. If bootstrap tokens, join tokens, or initial credentials leak, attackers may attempt to register rogue workloads or control planes.

Restrict bootstrap permissions, lifetimes, audiences, and usage scopes; never share a single bootstrap secret across all environments.

## 6. Service-to-service authorization policies

mTLS authenticates the peer; authorization policies determine what the peer is allowed to do.

### 6.1. Default deny

For sensitive workloads and namespaces, prefer default-deny models that open access strictly as needed. Policies should specify:

- Source principal.
- Destination service.
- Namespace or trust domain.
- Port and protocol.
- Method, path, or operation when L7 policies are supported.
- Additional conditions and exceptions.

Do not create namespace-wide allow policies merely to resolve a single failing connection.

### 6.2. Least privilege

For example, a reporting service only needs to call a read endpoint on the orders service. Policies should restrict to that exact principal, destination, and operation. Never grant full-service access merely because two workloads share a cluster.

### 6.3. Authentication policies vs. authorization policies

Distinguish:

- Authentication policy: requires peers to present a valid identity/certificate.
- Authorization policy: decides whether that identity is allowed access.
- Application authorization: checks user, object, tenant, and business permissions inside the API.

A request can pass mTLS yet still be rejected for lacking service-level or application-level authorization.

### 6.4. L7 policies and encrypted content

L7 policies can inspect HTTP methods, paths, or headers. Identify which proxy terminates TLS and sees the contents. Do not assume all traffic carries L7 metadata; opaque protocols or TLS passthrough have different inspection limits.

Do not log full headers/bodies simply to support policy evaluation. Collect only necessary metadata and protect sensitive data.

## 7. Service discovery and endpoint management

Service discovery maps service names to live endpoints. Discovery sources include the Kubernetes API, registries, or dedicated control planes.

### 7.1. Discovery risks

- Unauthorized workloads registering services or endpoints.
- Unauthorized edits to DNS or registries.
- Overly broad service labels or selectors.
- Stale endpoints lingering in caches.
- Rogue services impersonating names similar to legitimate services.
- Proxies receiving endpoints from unauthenticated sources.

### 7.2. Controls

- Restrict permissions to create/edit Services, Endpoints, labels, and service accounts.
- Harden the Kubernetes API or service registry.
- Enforce clear namespaces and naming conventions.
- Monitor endpoint and selector modifications.
- Verify workload identities independently of DNS/IP.
- Remove stale endpoints when workloads are revoked.
- Test discovery updates during rollouts and failovers.

A service name is not proof of identity. mTLS and authorization must still verify the peer after discovery selects an endpoint.

## 8. Ingress, egress, and gateways

Ingress is traffic entering the mesh from outside or other networks. Egress is traffic leaving the mesh to external services or other networks.

### 8.1. Ingress gateway

An ingress gateway acts as a centralized entry point handling TLS termination, routing, authentication integration, and rate limiting. Ensure:

- Listeners, hostnames, and ports are restricted.
- Certificates and TLS policies are managed.
- Headers forwarded by external proxies are verified.
- `X-Forwarded-For` or identity headers from unauthenticated sources are never trusted.
- Authorization is enforced before routing to backends.
- Public and internal gateways are separated as needed.
- Newly added routes and hosts are monitored.

### 8.2. Egress gateway

An egress gateway centralizes control over outbound connections. Use policies to restrict hosts, ports, and protocols to those required, blocking unapproved destinations.

Prevent workloads from bypassing the egress gateway via direct connections if architecture mandates all traffic traverse the control point. Network policies or firewalls must back up that enforcement.

### 8.3. DNS and external services

When workloads call external services by DNS, define handling for DNS changes, private/reserved IPs, redirects, and TLS hostname validation. Avoid static IP allowlists when services use CDNs or dynamic IPs; conversely, overly broad domain allowlists can also introduce risk.

### 8.4. Mesh vs. API gateway

API gateways typically govern north-south traffic, API consumers, rate limits, and API policies. Service meshes typically govern east-west traffic and workload-to-workload communications. Boundaries may overlap, so delineate owners and policies clearly to avoid gaps or conflicting controls.

## 9. Sidecars and mesh bypass paths

If traffic can reach services directly without traversing proxies, mesh policies may go unenforced.

### 9.1. Common bypass paths

- Pods or containers lacking proxy injection.
- Ports excluded from interception.
- `hostNetwork` or host-level processes communicating directly.
- Workloads connecting directly via IP/port rather than service discovery.
- Misconfigured or disabled proxies.
- Node-level/ambient capture not covering a workload.
- Traffic entering through gateways or load balancers outside the mesh.
- Debug containers or privileged workloads opening direct access paths.

### 9.2. Controls

- Inventory workloads with and without proxies.
- Protect admission policies and injection configurations.
- Restrict permissions to modify mesh-related annotations/labels.
- Enforce network policies blocking direct connections where needed.
- Track port exclusions and workload exceptions.
- Verify actual traffic paths using telemetry and tests.
- Assign an owner, expiration, and justification to every workload bypass.

Do not rely solely on a proxy's Ready status; verify that actual requests pass through enforcement points.

## 10. Control plane security

The control plane distributes configuration and identity across the entire mesh. This is a highly privileged zone.

### 10.1. Administration and APIs

- Restrict access to control plane APIs.
- Enforce RBAC by namespace, resource, and action.
- Enable MFA or strong authentication for administrators.
- Separate read-only telemetry permissions from policy-modification permissions.
- Audit changes to certificates, routes, and authorization.
- Never expose dashboards or admin endpoints to the Internet.
- Protect admission webhooks and controller service accounts.

### 10.2. Configuration integrity

Mesh configs can alter routing, trust, authorization, or egress. Manage policies as code:

- Store in protected repositories.
- Require reviews by appropriate owners.
- Validate schemas and policy conflicts in CI.
- Require approvals for privileged changes.
- Detect drift between repositories and clusters.
- Maintain rollbacks and version history.

### 10.3. Control-plane-to-proxy channel

The channel distributing configurations and certificates requires bidirectional authentication or equivalent trust. Proxies must accept configs only from trusted control planes. Prevent workloads from spoofing the control plane or registering as legitimate proxies.

### 10.4. Availability

Control plane outages can impact discovery, policy updates, certificate renewals, or rollouts. Define data plane behavior when disconnected from the control plane, how long cached configs remain active, and offline limits.

Never automatically fail open when the control plane is unreachable if doing so disables enforcement. Explicitly analyze trade-offs and test failure modes.

## 11. Data plane proxies and secure configuration

Proxies process live traffic and may run with elevated privileges or network capabilities.

### 11.1. Hardening proxies

- Pull images only from approved registries.
- Pin versions and verify digests.
- Run non-root whenever possible.
- Drop unnecessary Linux capabilities.
- Restrict filesystems and writable paths.
- Restrict admin/debug interfaces.
- Never expose stats or admin ports to untrusted networks.
- Monitor CVEs affecting proxies and native libraries.
- Isolate proxy privileges from application containers where supported.

### 11.2. Admin interfaces and debug endpoints

Proxies may expose admin APIs for viewing configs, stats, or modifying state. These endpoints can disclose topologies, certificate metadata, cluster endpoints, or permit privileged actions.

Bind admin interfaces to loopback or dedicated management channels; enforce RBAC and network restrictions. Never expose debug endpoints publicly.

### 11.3. Listeners, clusters, and routes

Review configured listeners, clusters, routes, and filters. Disable unneeded protocols or filters. Restrict wildcard routes, redirects, and unspecified upstreams. Verify upstream TLS validation and hostname/SNI policies.

### 11.4. Resource limits

Proxies can be abused via connection floods, oversized headers, large request bodies, long-lived streams, or retry storms. Configure connection limits, request timeouts, header/body limits, circuit breakers, and concurrency caps based on requirements. Avoid unbounded retries or synchronized retries that amplify load.

## 12. Multi-cluster and cross-trust boundaries

Meshes can span multiple clusters, regions, or environments. Inter-domain connections require explicit trust models.

### 12.1. Cross-cluster trust

Determine:

- Which clusters belong to the same trust domain.
- Whether they share a CA or trust bundle.
- How workload identities map across clusters.
- Which services are exported/imported.
- Which gateways or east-west gateways are authorized.
- How trust is revoked if a cluster is compromised.

Never let all workloads in a partner cluster access every service in an internal cluster solely because certificates are valid.

### 12.2. Environment isolation

Production, staging, development, and test should maintain appropriate trust boundaries. Avoid sharing signing keys or bootstrap credentials across environments. Never allow staging workloads to call production services unless explicitly justified and approved by policy.

### 12.3. Failover and federation

During failover or federation, verify service identities, DNS, routes, and policies remain accurate. A standby endpoint must not be implicitly trusted if it resides outside configured trust boundaries.

## 13. Telemetry, logging, and sensitive data

Meshes typically collect access logs, metrics, and distributed traces. Metadata may contain service identities, URLs, headers, tenants, or user data.

### 13.1. Data to protect

- `Authorization` headers, cookies, and tokens.
- Query parameters containing secrets or PII.
- Request/response bodies.
- Internal hostnames, topologies, and IPs.
- Service identities and trust metadata.
- Certificate metadata and control plane configurations.

Never enable global body logging just for debugging. Redact or strip sensitive headers and enforce proper retention and access controls.

### 13.2. Monitoring

Track:

- mTLS handshake failures and certificate renewal failures.
- Unusual authorization denials/allows.
- New or modified workload identities.
- Proxy version/config drift.
- Direct connections or bypass traffic.
- New routes/clusters/endpoints.
- Egress to destinations outside baseline.
- Control plane availability and config propagation delays.
- Retries, timeouts, connection resets, and traffic spikes.

### 13.3. Audit trails

Record who modifies policies, routes, trust bundles, CAs, gateways, and proxy configs. Link changes to tickets or pipelines, actors, timestamps, and rollout outcomes.

## 14. Failure modes and resilience

A mesh adds components to the communication path. Understand how the system behaves when individual components fail.

### 14.1. Control plane outage

The data plane may continue operating on its last known configuration, but cannot receive policy updates or certificate renewals. Define offline limits, certificate expirations, and recovery steps.

### 14.2. CA or certificate service outage

New workloads may fail to obtain identities; existing workloads may fail to renew certificates. Monitor issuance errors, backlogs, and expirations. Maintain CA recovery plans that do not temporarily widen trust.

### 14.3. Proxy crash or restart

Proxy restarts can drop connections, reset requests, or divert traffic depending on the platform. Ensure readiness/liveness probes and rollouts do not open windows that bypass enforcement.

### 14.4. Fail-open and fail-closed

Explicitly define behavior when peers cannot be verified or policies cannot be fetched. Fail-open maintains availability at the cost of unverified traffic; fail-closed preserves trust at the cost of service unavailability.

Decisions should align with service sensitivity rather than using one default for all workloads. Test control plane, CA, proxy, and discovery failures in appropriate environments.

## 15. Supply chain and service mesh upgrades

A mesh comprises many parts: control plane, proxies, init containers, CNI plugins, webhooks, operators, charts, CRDs, images, and native libraries.

### 15.1. Component inventory

Document:

- Mesh product and version.
- Control plane components.
- Proxy images and digests.
- CNIs/plugins/agents.
- Admission webhooks and operators.
- CRDs and API versions.
- Certificate providers and integrations.
- Helm charts/manifests and sources.
- Native dependencies and SBOMs if available.

### 15.2. Image and artifact integrity

- Use approved registries.
- Verify digests and signatures where available.
- Pin versions and avoid mutable tags in production.
- Scan images and dependencies.
- Protect build/deploy pipelines.
- Audit pull/push permissions and registry secrets.

### 15.3. Upgrades and compatibility

Control plane and proxy upgrades must follow vendor compatibility matrices. Verify CRDs, xDS/API versions, certificate formats, policy semantics, and gateway behavior.

Use canary or phased rollouts, monitoring handshakes, authorization, latency, and errors. Maintain rollback plans and ensure legacy proxies do not remain running unexpectedly.

### 15.4. Vulnerability response

When an advisory arrives:

1. Identify affected components and versions.
2. Determine deployment and workload exposure.
3. Read the advisory and exploitation prerequisites.
4. Identify vendor-verified patches or mitigations.
5. Test compatibility and policies.
6. Deploy in a controlled rollout.
7. Verify all control planes/proxies are updated.
8. Update inventories and SBOMs.

## 16. Scoped service mesh testing

Testing must specify clusters, namespaces, workloads, gateways, trust domains, control planes, and environments. Never attempt bypasses or cause disruptions in production outside approved plans.

| Category | Scenarios to verify | Expected outcome |
|---|---|---|
| Workload identity | Workload lacking identity or holding wrong identity | Not authenticated as a valid principal |
| mTLS | Missing, expired, or untrusted peer certificate | Connection rejected per policy |
| Authorization | Valid workload calling out-of-scope service/operation | Rejected |
| Default deny | New workload without allow policies | Cannot automatically reach sensitive services |
| Certificate lifecycle | Rotation, renewal, and trust bundle updates | Leaves no uncontrolled trust gaps |
| Discovery | Rogue/cross-namespace endpoints or services | Not trusted solely on name/IP |
| Ingress | Out-of-policy host, route, or forwarded header | Blocked or handled per policy |
| Egress | Workload calling unpermitted destination | Blocked at enforcement point |
| Bypass | Uninjected workload or direct pod IP | Cannot bypass network policies |
| Control plane | Unprivileged user/service account editing policy | Rejected and audited |
| Proxy admin | Debug/admin endpoint from untrusted network | Unreachable |
| Multi-cluster | Principal from out-of-allowlist trust domain/cluster | Rejected |
| Failure modes | Control plane/CA/proxy disruption | Follows defined fail policy |
| Telemetry | Headers/tokens/PII in logs | Redacted per policy |
| Upgrades | Incompatible control plane/proxy versions | Rollout blocked or safely rolled back |
| Resource limits | Retry storms or connection spikes | Rate-limited without exhausting mesh |

### 16.1. Post-change retesting

Re-evaluate whenever:

- Adding clusters, namespaces, or trust domains.
- Changing CAs, certificate lifetimes, or trust bundles.
- Changing mTLS modes or authorization policies.
- Adding ingress/egress gateways or external services.
- Changing proxy versions, CNIs, injection, or ambient modes.
- Changing control plane RBAC, admission webhooks, or CRDs.
- Changing telemetry, log fields, or retention.
- Changing network policies or traffic bypass paths.

Link every finding to workload identity, source/destination, policy, cluster, version, evidence, and retest results.

## 17. Example: securing communication between order service and payment service

Suppose an e-commerce platform runs an order service calling a payment service inside the same cluster.

### 17.1. Identity and connectivity

- Each workload uses a dedicated service account.
- The mesh issues workload certificates bound to specific principals.
- The order service proxy establishes mTLS to the payment service proxy.
- The payment service verifies the peer certificate and trust domain.
- Neither IP nor namespace alone is treated as identity.

### 17.2. Authorization

- Only the order service principal can call the create-payment-intent endpoint.
- The reporting service can only read published statuses.
- Other workloads are denied by default.
- The payment service still authenticates end-user or transaction context per architecture and enforces business permissions separately.
- Never treat mTLS as proof that a user consented to a payment.

### 17.3. Egress and operations

- The payment service calls external payment providers strictly via a controlled egress gateway.
- Proxies never log `Authorization` headers or payment data in access logs.
- Certificates rotate automatically with alerts on renewal failures.
- Policies are code-reviewed and have rollbacks.
- Direct connections, wrong workload identities, and out-of-allowlist destinations are tested.

### 17.4. Layered controls

| Layer | Control |
|---|---|
| Workload | Dedicated service accounts and least privilege |
| Identity | Verified certificates and principals |
| Transport | mTLS between proxies/workloads per topology |
| Authorization | Source/destination/operation allowlists |
| Application | User, order, and transaction authorization |
| Egress | Gateways and destination policies |
| Operations | Certificate rotation, auditing, telemetry, and incident response |

## 18. Common mistakes

- **Equating enabled mTLS with a secure mesh:** mTLS does not replace authorization and application security.
- **Overbroad identities:** sharing principals across services prevents distinction and clean revocation.
- **Leaving permissive mode indefinitely:** non-mTLS traffic remains accepted.
- **Trusting namespaces or IPs as identity:** network addresses change or can be spoofed.
- **Namespace-wide allow policies:** new workloads automatically inherit broad permissions.
- **Ignoring bypass paths:** direct pod IPs, `hostNetwork`, or proxy exclusions evade enforcement.
- **Exposing control plane/admin endpoints:** attackers can alter routes, trust, or policies.
- **Neglecting CA governance:** CA compromise can affect the entire trust domain.
- **Failing to monitor certificate renewals:** workloads can lose connectivity or fall back to weaker modes.
- **Trusting service discovery:** service names do not substitute for workload identity.
- **Unrestricted egress:** compromised workloads can connect externally or reach internal services.
- **Excessive logging:** telemetry can leak tokens, PII, and topologies.
- **Not testing control plane outages:** fail-open/closed behavior may differ from assumptions.
- **Asymmetric proxy upgrades:** old versions linger and cause policy inconsistencies.
- **Treating the mesh as a substitute for API gateways or business authorization:** misses north-south and object-level controls.

## 19. Service mesh review checklist

- [ ] Control plane/data plane architecture and sidecar/ambient topology are inventoried.
- [ ] Workload identities are distinct with clear owners and lifecycles.
- [ ] Trust domains and cross-cluster federation relationships are defined.
- [ ] Control plane APIs, dashboards, webhooks, and controllers are protected with RBAC.
- [ ] Bootstrap credentials and CA signing keys are protected.
- [ ] mTLS is enforced per policy; permissive exceptions have owners and expirations.
- [ ] Certificate lifetimes, rotation, renewals, and incident revocations are tested.
- [ ] Authorization policies enforce default deny on sensitive services and least privilege.
- [ ] Workload identities are verified independently of IP/DNS/namespace.
- [ ] Service discovery, endpoints, and selectors can be modified only by authorized principals.
- [ ] Ingress gateways enforce explicit TLS, hostname, route, and forwarded header policies.
- [ ] Egress is restricted; direct network bypasses are controlled.
- [ ] Workloads cannot bypass the mesh via port exclusions or unauthorized privileged settings.
- [ ] Proxy images, admin interfaces, listeners, routes, and resource limits are hardened.
- [ ] Telemetry redacts tokens, cookies, PII, and sensitive data.
- [ ] Multi-cluster trust does not automatically grant access to all workloads.
- [ ] Control plane/CA outages and fail-open/fail-closed behaviors are explicitly defined.
- [ ] Mesh components, proxies, CNIs, webhooks, and dependencies have inventories/SBOMs.
- [ ] Image provenance, version pinning, patching, and rollbacks are managed.
- [ ] Testing of identity, mTLS, authorization, egress, bypass, and failure modes is performed within scope.
- [ ] Alerts exist for policy drift, certificate failures, new workloads, and anomalous traffic.

## Conclusion

A service mesh establishes a communication control layer between workloads while simultaneously expanding the attack surface across control planes, data planes, proxies, identities, certificates, discovery, policies, and gateways. Securing a mesh requires distinct workload identities, mTLS with clear certificate lifecycles, least-privilege authorization, ingress/egress controls, and blocking bypass paths. Control planes, proxy images, telemetry, and multi-cluster trust must be governed as privileged infrastructure. When policies are reviewed, versions controlled, and failure modes tested, a mesh reduces service-to-service communication risk without replacing application-layer authorization and defenses.
