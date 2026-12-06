# Networking and Traffic

## Service Discovery and Updating Replica Lists

In a multi-instance system, applications need to know which addresses can currently accept requests. An instance's address can change when containers are recreated, servers are replaced, workloads scale, or a deployment zone experiences an outage. If a client holds onto a static list of old addresses, requests may go to stopped instances or miss newly launched ones.

**Service discovery** solves this by locating the available endpoints of a service by its logical name or identifier. The system updates the replica list as instances are added, become ready, lose the ability to serve, or are removed. Clients, proxies, or load balancers use this list to route requests to eligible endpoints.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, service discovery is part of managing networking and traffic during deployment. A rollout is only safe when new replicas enter the serving list after becoming ready and old replicas are removed in an order that lets in-flight requests finish.

### 1. Services, Instances, and Endpoints

Three concepts must be distinguished:

- **Service:** the logical function a client wants to consume, such as `orders-api`, `payment-service`, or `inventory`. Clients call the service by a stable name instead of tracking individual hosts.
- **Instance/replica:** a specific running copy of a service. A service can have one or many instances running concurrently.
- **Endpoint:** routing details for reaching an instance, typically consisting of an IP address or hostname, port, and protocol; it may also carry zone, version, weight, or other metadata.

For example, the `orders-api` service might have three replicas:

| Service | Replica | Example endpoint | Status |
|---|---|---|---|
| `orders-api` | `orders-7f9a` | `10.20.1.14:8080` | Ready |
| `orders-api` | `orders-82bd` | `10.20.2.19:8080` | Ready |
| `orders-api` | `orders-a31c` | `10.20.3.11:8080` | Starting |

In this example, clients should receive only the two Ready endpoints. The Starting replica may already have a network address, but it has not finished initializing and should not receive business requests yet.

An endpoint is not always a fixed IP. It can be a DNS hostname, a virtual service IP, an internal socket, or a proxy-managed identifier. What matters is that clients have a consistent lookup mechanism and receive an endpoint set matching current state.

### 2. What Problems Does Service Discovery Solve?

Service discovery helps systems adapt to environments where instances change frequently:

- **Dynamic addresses:** containers or virtual machines may receive new IPs after restarts.
- **Scaling out and in:** when autoscalers add or remove replicas, the endpoint list must update accordingly.
- **New version deployments:** new replicas are added once readiness passes; old replicas are removed once traffic drains.
- **Resilience:** failed or unhealthy instances are excluded from the endpoint set so clients stop sending requests to them.
- **Load distribution:** clients or load balancers select an endpoint from the replica set using an appropriate algorithm.
- **Zone- or version-aware routing:** the system can prefer nearby endpoints, endpoints in the same zone, or those belonging to an authorized version group.

Without discovery or an equivalent endpoint-updating mechanism, operations teams would have to manually update addresses across many clients. That approach invites configuration drift, slows down rollouts, and leaves old endpoints receiving requests after instances have been deleted.

### 3. Components of a Service Discovery Architecture

A discovery architecture typically includes:

1. **Service instance:** the process or workload providing the functionality.
2. **Registration mechanism:** how instances register with the discovery system, either via self-registration or platform observation.
3. **Service registry/control plane:** stores service info and endpoints along with status, metadata, leases, or registration expiration.
4. **Health/readiness signal:** the signal indicating whether an instance is ready to accept traffic.
5. **Discovery interface:** an API, DNS, or watch/stream allowing clients or proxies to fetch the endpoint list.
6. **Load balancer/client:** selects an endpoint and sends requests per routing policy.

General flow:

~~~mermaid
flowchart TD
    A["Instance starts"] --> B["Registers or is discovered by platform"]
    B --> C["Registry stores endpoint and metadata"]
    C --> D["Health/readiness is updated"]
    D --> E["Discovery API or DNS serves endpoints"]
    E --> F["Client / proxy / load balancer"]
    F --> G["Selects replica and sends request"]
    H["Instance fails, shuts down, or is deleted"] --> I["Deregisters or lease expires"]
    I --> C
~~~

The registry is the source of truth for known endpoints; readiness and health signals decide which endpoints are eligible to serve. These concepts are related but distinct: an instance may be registered while still starting up, and an existing record does not guarantee the instance remains healthy.

### 4. Two Endpoint Lookup Models

There are two common models, differing in where replica selection happens.

**Client-side discovery:** the client queries the registry or DNS for the endpoint list, then selects a replica itself and sends the request directly.

Advantages:

- Clients can apply selection policies such as round-robin, weighted routing, or same-zone preference.
- No central load balancer is required in the path for every request.
- Clients can leverage connection pools and maintain connections to selected endpoints.

Control points:

- Every client needs compatible discovery and load balancing libraries or logic.
- Endpoint caches can go stale; clients must handle connection failures and refresh the list.
- Different programming languages or client versions may behave inconsistently.

**Server-side discovery:** the client sends requests to a stable address such as a load balancer, gateway, or proxy. That intermediary looks up the replica list and picks a destination endpoint.

Advantages:

- Clients stay simpler, needing only the address of the load balancer or gateway.
- Routing policies, health filtering, and load distribution can be centralized.
- Backend sets can change without requiring updates to every client.

Control points:

- The load balancer or proxy becomes a critical component requiring scalability and redundancy.
- The control plane must update backends promptly.
- Routing through a proxy adds a network hop and an extra component to observe.

| Criterion | Client-side discovery | Server-side discovery |
|---|---|---|
| Where replica is chosen | Inside the client | Load balancer, gateway, or proxy |
| Address used by client | Service name or registry | Stable LB/gateway address |
| Discovery logic | Distributed across clients | Centralized in routing layer |
| Endpoint updates | Clients refresh list or consume events | Proxy/LB updates backends |
| Best suited for | Systems with controlled clients and uniform discovery libraries | Systems needing simple clients or centralized routing policies |

Both models can coexist. For instance, a client might locate a gateway via DNS, and the gateway uses a registry to locate replicas of the target service.

### 5. Registries and Instance Registration Methods

A registry stores each service's endpoint set along with metadata needed for routing. A record may contain:

- Service name and instance identifier.
- IP/hostname, port, and protocol.
- Registration, readiness, or health status.
- Zone, region, cluster, or network locality.
- Application version, release, or canary group.
- Weights or connection limits if used by a load balancer.
- Registration timestamp, latest heartbeat, and lease duration.

Two common registration approaches exist:

**Self-registration:** the instance calls the registry API on startup, sends heartbeats, and deregisters on shutdown. This requires granting registry credentials and permissions to the application; the instance must handle registration failures, retries, and record cleanup.

**Platform-managed registration:** the platform or a controller observes workload status and updates endpoints. Instances do not need to know about a specific registry; the control plane manages record lifecycles. For example, Kubernetes Services and EndpointSlices are updated by controllers based on Pods and readiness conditions.

The choice depends on the platform. In orchestrated environments, platform-managed registration generally reduces logic embedded in applications. For VMs or standalone services, self-registration or an agent may be suitable.

Never allow arbitrary instances to register endpoints into any service. Registries must authenticate identities, restrict permissions by service/namespace, and validate metadata to prevent spoofed endpoints or overwriting another service's records.

### 6. DNS-Based Service Discovery

DNS is a widespread way to map a service name to network addresses. A client calls a stable hostname, and the resolver returns one or more addresses based on DNS records.

Example:

~~~text
orders-api.internal.example
    -> 10.20.1.14
    -> 10.20.2.19
    -> 10.20.3.11
~~~

DNS-based discovery integrates easily across languages and networking tools—clients do not need a custom registry API. DNS can also provide `SRV` records specifying target names, ports, and priorities/weights in supported environments.

However, DNS involves caching across multiple layers: resolvers, OS, runtimes, and client libraries. TTL indicates the recommended cache duration, not a guarantee that every client drops its cache on time. A client may also keep a connection pool open longer than the DNS TTL and continue sending requests over old connections.

When using DNS discovery:

- Choose a TTL matching endpoint churn rate and DNS query load.
- Verify how your runtime handles DNS caching and connection pooling.
- Configure sensible timeouts and retries when an old address stops responding.
- Avoid overly low TTLs that overload DNS or overly high TTLs that preserve stale endpoints.
- Verify `A`/`AAAA`/`SRV` records reflect the right service and port.
- Understand how clients select from multiple returned addresses.

DNS works well for publishing stable service addresses or relatively simple endpoint sets. When you need readiness filtering, rich metadata, near-real-time change watches, or version-based routing, a registry/API or service mesh may be a better fit.

### 7. Updating Endpoints as Instance State Changes

The replica list must reflect actual instance lifecycles. A basic lifecycle includes:

1. **Instance creation:** orchestrator or automation spawns the new workload.
2. **Initialization:** instance loads config, starts listeners, and prepares dependencies.
3. **Registration:** instance or controller creates the endpoint record.
4. **Readiness check:** health signals confirm the instance can accept requests.
5. **Serving pool entry:** discovery or load balancer publishes the endpoint to clients.
6. **Monitoring:** heartbeats and health checks update state.
7. **Serving stop:** during shutdown, the instance transitions to not-ready or draining to stop receiving new requests.
8. **Deregistration:** the endpoint is removed from serving sets; the record is deleted or its lease expires.
9. **Termination:** the instance completes in-flight requests, closes connections, and exits.

Deregistration and draining order must match platform behavior. Typically, an instance must stop receiving new requests before its process exits. If the record is deleted too late, clients continue selecting a dead endpoint; if deleted too early without draining, in-flight requests get cut off.

Registration states can be modeled as follows:

| State | Present in registry? | Eligible for new traffic? | Action |
|---|---|---|---|
| Starting | May have record | No | Wait for readiness |
| Ready | Yes | Yes | Serve requests |
| Unready | May keep record for visibility | No | Investigate cause and wait for recovery |
| Draining | May keep record marked excluded | No | Complete in-flight requests |
| Deregistered | Removed from serving endpoints | No | End instance lifecycle |

### 8. Heartbeats, Leases, and Detecting Disconnected Instances

With self-registration, the registry needs to know whether a record remains valid. An instance can crash, lose network connectivity, or be killed without sending a deregister call. Heartbeats or leases detect these cases.

**Heartbeat:** a periodic signal indicating an instance is still alive. The registry tracks the last heartbeat timestamp; if none arrives within an interval, the record may be marked unhealthy or expired.

**Lease/TTL:** the validity window for a record. The instance must renew the lease before expiration; otherwise, the registry automatically removes or expires the record per policy.

For instance, a service might use a 30-second lease with heartbeats every 10 seconds. If the instance loses connectivity, the registry removes the record once the lease expires. These numbers are illustrative; tune them for network latency, update frequency, and failure-detection goals.

Heartbeats are not equivalent to health checks. A process can keep sending regular heartbeats while unable to handle requests due to a deadlocked thread pool or unreachable database. Combine signals:

- **Liveness:** whether the process is still making progress.
- **Readiness:** whether the instance can accept new requests.
- **Heartbeat/lease:** whether the record is still maintained by the instance or agent.
- **Active health check:** probes from the registry, proxy, or load balancer checking the endpoint.
- **Passive health check:** observing real errors, timeouts, and responses from live traffic.

During brief communication hiccups, avoid evicting an endpoint after a single missed heartbeat if that causes flapping. Use failure thresholds, grace windows, and recovery mechanisms—while ensuring wait times aren't so long that dead endpoints linger in the list.

### 9. Readiness and Health Filtering

An endpoint should receive traffic only when the instance meets serving conditions. Registries or load balancers must know readiness state, not just that the instance exists.

Common signals include:

- Startup has completed.
- Readiness probe succeeds.
- Instance is not shutting down or under maintenance.
- Endpoint has a valid port and protocol.
- Instance belongs to the right service, environment, and routing group.
- Connection limits or proxy circuit breakers are not tripped.

Readiness is point-in-time. A ready instance can become unready if a mandatory dependency disconnects, memory runs out, or the application enters draining. Discovery systems must propagate state changes quickly enough that clients stop sending new requests to that endpoint.

Do not include every dependency failure in readiness. If an optional service fails while core features remain functional, you can keep the endpoint ready and report a separate degraded state. Endpoint filtering rules must align with the service's contract.

### 10. Kubernetes Services and EndpointSlices

In Kubernetes, a Service gives a stable address to a group of Pods chosen via label selector. Clients call the Service rather than hardcoding Pod IPs. The control plane maintains the corresponding endpoint list and updates it when Pods are created, deleted, or change condition.

Key concepts:

- **Service:** defines access to a group of Pods and provides a stable address/virtual IP in the cluster (depending on Service type).
- **Selector:** identifies which Pods belong to the service based on labels.
- **EndpointSlice:** stores backend endpoints in slices, scaling efficiently for large endpoint sets.
- **Readiness condition:** controls whether an endpoint is treated as ready to receive traffic.
- **`kube-proxy` or equivalent data plane:** programs traffic paths so requests to the Service reach eligible endpoints.

Conceptual manifest example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

This Service selects Pods labeled `app: orders-api` and forwards traffic from port 80 to Pod port 8080. The EndpointSlice controller watches matching Pods and updates the endpoint list. Under normal conditions, teams do not manually edit EndpointSlices to add or remove Pods.

Key points to remember:

- Pod IPs change when Pods are recreated; clients should use Service DNS or a designed discovery mechanism.
- Unready Pods are normally excluded from regular serving endpoints.
- `publishNotReadyAddresses` alters publishing of unready endpoints and should only be enabled when workloads explicitly require it, such as certain peer-discovery systems.
- Headless Services do not allocate a ClusterIP; DNS can return Pod IPs directly for client-side selection.
- Readiness probes and Pod Ready conditions must accurately reflect traffic-handling capability.
- EndpointSlice is a control-plane-managed API; editing it directly can be overwritten by controllers or produce confusing state.

### 11. Updating Endpoint Lists During a Rollout

During a rolling deployment, old and new versions run concurrently. Discovery must add each new replica to the serving pool once ready and remove old replicas as they begin draining.

Suppose a service runs three replicas of version `1.8.0`. When rolling out `1.9.0`:

1. Create a new replica running `1.9.0`.
2. Wait for startup and readiness to pass.
3. Add the new endpoint to the serving pool.
4. Keep `1.8.0` replicas in the pool while the new replica is verified.
5. Once eligible, transition an old replica to unready/draining.
6. Stop sending new requests to the old endpoint and wait for in-flight requests to finish.
7. Deregister the old endpoint and terminate the instance.
8. Repeat until all replicas run the target version.

Flow:

~~~mermaid
sequenceDiagram
    participant Orchestrator
    participant Registry as Registry / Endpoint Controller
    participant LB as Load Balancer
    participant Old as Old version replica
    participant New as New version replica
    Orchestrator->>New: Create instance
    New->>Registry: Register / discovered
    New->>Registry: Readiness = Ready
    Registry-->>LB: Publish new endpoint
    LB->>New: Send new traffic
    Orchestrator->>Old: Start drain
    Old->>Registry: Readiness = NotReady
    Registry-->>LB: Exclude old endpoint from routing
    LB->>Old: Stop sending new requests
    Old->>Old: Complete in-flight requests
    Orchestrator->>Registry: Deregister old endpoint
    Orchestrator->>Old: Stop instance
~~~

Depending on the platform, readiness updates, registry updates, and load balancer programming can happen asynchronously. Account for propagation delay so you do not stop an instance before routing components stop selecting its endpoint.

### 12. Endpoint List Caching and Update Latency

Clients and proxies often cache endpoint lists to reduce registry or DNS calls. Caching cuts overhead and speeds up replica selection, but creates a window where components see different lists.

Contributing factors:

- DNS TTL or client-side endpoint cache duration.
- Registry polling intervals.
- Event/watch propagation latency from control plane to clients or proxies.
- Load balancer/data plane reconfiguration time.
- Connection pools and keep-alives to old endpoints.
- Retries or failover when a connection to a stale endpoint fails.

If cached too long, removed endpoints continue receiving requests. If cached too briefly, registries and DNS suffer higher query load, and clients can oscillate during rapid endpoint churn.

Some registries offer watch/stream APIs for near-real-time updates. Clients receive an initial snapshot followed by add, modify, or delete events. When a watch stream disconnects, the client must fetch a fresh snapshot to resynchronize rather than assuming no events were missed.

With DNS, TTL is a cache hint, not a substitute for connection-failure handling. Clients need proper timeouts and refresh logic when an address stops working.

### 13. Consistency and Handling Update Events

Endpoint lists are typically updated asynchronously. Briefly, the registry, DNS, proxies, and clients may observe differing views. Design for this behavior.

For example, the orchestrator marks an old replica unready, yet a proxy has not received the update event. During that propagation window, the proxy may still route requests to the old replica. If the instance shuts down immediately, those requests fail.

Mitigations:

- Set readiness to false before terminating the instance.
- Allow propagation time for proxies/clients to update.
- Drain connections and in-flight requests before process exit.
- Set shutdown grace periods long enough for request bounds and platform behavior.
- Handle connection resets, timeouts, and stale endpoints on the client with bounded retries.
- Tag discovery events with versions/revisions or snapshot semantics so clients detect missed events.
- On watch reconnect, reload full state before applying deltas.

Do not assume all clients update endpoints simultaneously. The goal is for the system to behave safely while components are temporarily out of sync.

### 14. Endpoint Selection and Traffic Distribution

After retrieving the endpoint list, the client or load balancer selects a replica. Common policies:

- **Round-robin:** cycles across endpoints.
- **Weighted round-robin:** distributes by weight; higher-capacity endpoints can take a higher share.
- **Least connections:** prefers endpoints with fewer active connections.
- **Random or power of two choices:** selects randomly or compares a few candidates to avoid load clustering.
- **Locality-aware:** prefers endpoints in the same zone or region to lower latency and network cost.
- **Consistent hashing:** maps a key or session to a relatively stable endpoint, helpful when affinity is needed.

Service discovery provides the endpoint set and metadata; load balancing decides how to pick from that set. They work together but are not identical. Even a clean endpoint list can suffer poor load distribution under an ill-suited algorithm.

When using session affinity or consistent hashing, account for adding/removing replicas. Clients may remap keys to new endpoints, so applications should store session state externally if state must survive instance changes.

### 15. Routing by Version, Zone, and Canary Group

Endpoint metadata can power advanced routing policies:

- **Version:** identifies which application version an endpoint runs.
- **Zone/region:** prioritizes nearby instances or lower network-cost zones.
- **Weight:** controls traffic shares across endpoint groups.
- **Capability:** describes request types or features an instance can handle.
- **Release group:** distinguishes stable, canary, or experimental cohorts.

For instance, a canary rollout can send 5% of traffic to version `2.0` endpoints and 95% to `1.9`. Keep metadata and routing policies consistent across clients/proxies. If a client caches an endpoint list without updating weights, actual traffic splits can drift from configuration.

Do not blindly trust self-reported instance metadata. If an endpoint can self-label as `stable` or `production`, an untrusted instance could join sensitive routing pools. Critical metadata should be assigned by the control plane or enforced by policy.

### 16. Securing Service Discovery

Registries and internal DNS govern where traffic flows. If an attacker can spoof endpoints or alter records, requests can be hijacked to untrusted services.

Required controls:

- Authenticate instances or controllers before registering endpoints.
- Scope create, modify, and delete permissions by service, namespace, and environment.
- Protect registry APIs with TLS and identity controls.
- Verify endpoints belong to authorized network ranges or workloads.
- Restrict who can alter routing-relevant metadata.
- Use mTLS or service-to-service authentication where appropriate.
- Audit registration, update, and deregistration operations.
- Do not expose sensitive internal endpoints on public DNS.
- Restrict discovery visibility for clients lacking authorization.

Health checks can also leak information if public endpoints expose internal status or topology. Expose only metadata needed for routing; keep tokens and secrets out of logs and audits.

### 17. Observing Discovery and Endpoint Activity

Monitor service discovery as part of the serving path. Useful metrics include:

- Counts of registered, ready, unready, and expired endpoints per service.
- Time from instance startup to endpoint publication.
- Latency from readiness change to proxy/client update receipt.
- Late heartbeats, expired leases, and registration failures.
- Rate of requests hitting stale or non-existent endpoints.
- Retries caused by connection refused, timeouts, or resets.
- Traffic distribution by replica, zone, region, and version.
- Draining connection counts and drain durations.
- Dropped watch events or full snapshot reloads by clients.

Tag logs with service name, instance ID, endpoint revision, release version, and correlation ID where appropriate. Avoid logging sensitive addresses or metadata publicly; follow your environment's data policy.

Useful alerts detect services with zero Ready endpoints, rising stale-endpoint rates, excessive propagation delays, or an entire zone losing replicas—while distinguishing real incidents from expected rollout churn.

### 18. Example: Updating Replicas of `orders-api`

Suppose `orders-api` runs three replicas in a cluster. Clients call the service via stable DNS `orders-api.internal`, and proxies use EndpointSlices to pick Ready Pods.

When deploying version `2.3.0`:

1. The Deployment controller creates a new Pod labeled `app: orders-api`.
2. The Pod starts and runs its startup probe; it receives no traffic yet.
3. Once the readiness probe passes, the Pod becomes Ready and the EndpointSlice controller adds its endpoint.
4. Proxies update their backends and begin routing traffic to the new replica.
5. An old Pod enters terminating state; readiness stops it from receiving new traffic.
6. Proxies update their endpoint lists. The old Pod drains remaining requests within its grace period.
7. The old Pod exits and its endpoint is removed from the list.
8. This repeats for the remaining replicas while the team monitors errors, latency, and order-creation success rates throughout the rollout.

If the new Pod fails readiness, it never enters the serving pool. If an old Pod stops before proxies update, requests fail; therefore, tune `terminationGracePeriodSeconds`, readiness, and draining for your data plane's update latency.

### 19. Common Mistakes

**Hardcoding instance IPs in client configs.** When replicas recreate, IPs change and clients call dead addresses. Use service names or stable discovery mechanisms.

**Registering endpoints as soon as the process starts.** Instances may not have finished startup or initialized dependencies. Publish endpoints for traffic only after readiness passes.

**Using heartbeats instead of readiness.** Heartbeats show an instance or agent is reachable, not that the app can serve requests. Combine heartbeats with health/readiness checks.

**Failing to remove records when instances die.** Stale endpoints cause connection refused errors or timeouts. Use deregistration, leases/TTLs, and active/passive health checks.

**Deregistering too early without draining.** In-flight requests are aborted on process exit. Stop taking new requests, drain, and only then exit.

**Caching endpoints indefinitely.** Clients keep hitting stale addresses after rollouts or outages. Set TTLs, refreshes, and bounded connection-error handling.

**Assuming all clients update simultaneously.** DNS, registries, proxies, and connection pools have different propagation delays. Design transition windows and graceful shutdowns.

**Letting multiple systems own the same endpoint list.** Controllers, scripts, and manual edits overwrite each other. Define a single authoritative source and update mechanism per endpoint type.

**Publishing unauthenticated endpoints.** Spoofed records can divert traffic to untrusted hosts. Secure registration APIs and restrict permissions by workload.

### 20. Pre-Rollout Service Discovery Checklist

Before placing a new version into service, verify:

- [ ] Clients use service names or stable discovery interfaces instead of fixed replica IPs.
- [ ] Every endpoint has a valid service name, instance ID, address, port, and protocol.
- [ ] A single authoritative source manages registration and endpoint lifecycles.
- [ ] New endpoints are published for traffic only after passing readiness.
- [ ] Heartbeats/leases or health checks detect disconnected instances.
- [ ] Clients, proxies, or load balancers update endpoint lists reliably.
- [ ] TTLs/caches/watches are bounded and resynchronize after missed events.
- [ ] Old endpoints are marked unready, drained, and deregistered in proper order.
- [ ] Propagation windows and termination grace periods prevent traffic to stopped instances.
- [ ] Load balancing, locality, and version-routing policies match the rollout plan.
- [ ] Registry APIs, DNS, and routing metadata are protected by auth, RBAC, and auditing.
- [ ] Metrics track stale endpoints, readiness, registration, propagation, and draining.
- [ ] Smoke tests and business metrics confirm the new version serves properly once receiving traffic.

### Conclusion

Service discovery provides a way to locate service endpoints as replicas are continuously created, replaced, and scaled. Registries, DNS, or platform controllers maintain endpoint lists; readiness, heartbeats, leases, and health checks identify which replicas remain eligible to serve. During rollouts, new endpoints should receive traffic only after becoming ready, while old endpoints must stop taking new requests, drain, and deregister before instances terminate. By controlling caching, propagation latency, load balancing, and registry write permissions, systems can route to the right replicas even as topology shifts.
