# Load Balancing, Stable Addresses, and Discovery-First

Spring Cloud Config centralizes configuration for many Spring Boot applications. If Config Server runs on only a single machine or clients must call an instance IP address directly, host failures, maintenance, or infrastructure changes can prevent many applications from starting up or refreshing configuration. To increase availability, you need to run multiple Config Server instances, provide a stable access address, and let clients locate the server through service discovery when the architecture warrants it.

Two common ways for clients to locate Config Server are a **stable address via load balancer/DNS** and **discovery-first lookup** via a service registry. Both require health checks, configuration version control, and retry/failover mechanisms. Adding replicas only helps when the replicas can serve the same configuration and clients can fail over to a healthy replica when an instance fails.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why Config Server requires multiple instances and a stable endpoint.
- Design a load balancer or DNS/service endpoint so clients do not depend on individual instance IPs.
- Configure health checks, readiness, graceful shutdown, and connection draining.
- Describe how Config Client uses `DiscoveryClient` to locate Config Server by service ID.
- Configure discovery-first using `spring.cloud.config.discovery.enabled` and `service-id`.
- Compare a stable endpoint with discovery-first and choose the approach that fits your infrastructure.
- Ensure Config Server replicas read the same configuration version from Git, Vault, JDBC, or Native backends.
- Configure retry, timeout, and fail-fast/optional policies for Config Client.
- Test failover, measure RTO/RPO, and detect inconsistent configuration states.

## 2. How Config Server Availability Affects Applications

Config Clients typically fetch remote configuration during startup. If Config Server is unavailable, applications may fail to start when remote configuration is mandatory. At runtime, Config Clients also need to reconnect to Config Server during refreshes or when events arrive from Spring Cloud Bus.

A single Config Server creates a centralized point of failure:

```mermaid
flowchart LR
    A[orders] --> S[Single Config Server]
    B[payments] --> S
    C[inventory] --> S
    S --> G[(Git / Vault / JDBC)]
```

If the server stops, many applications can simultaneously lose the ability to fetch configuration. With multiple replicas and a stable endpoint:

```mermaid
flowchart LR
    A[orders] --> LB[Stable DNS / Load Balancer]
    B[payments] --> LB
    C[inventory] --> LB
    LB --> S1[Config Server A]
    LB --> S2[Config Server B]
    LB --> S3[Config Server C]
    S1 --> G[(Shared configuration backend)]
    S2 --> G
    S3 --> G
```

The load balancer removes unhealthy instances from the pool and routes requests to remaining active replicas. Clients still call one stable address without needing to know the IP of each Config Server.

However, the availability of the entire flow also depends on the backend, the service registry if discovery is used, DNS, network, TLS, the message broker, and the client itself. Three Config Server replicas all depending on a single Git server that goes down can still fail together to serve new configuration.

## 3. Two Ways for Clients to Locate Config Server

| Approach | Client connects to | Component selecting instance | Suitable when |
| --- | --- | --- | --- |
| Stable endpoint | Fixed DNS name or virtual IP of a load balancer/service | Load balancer, ingress, or Kubernetes Service | Infrastructure already has a stable endpoint and simple client configuration is desired |
| Discovery-first | Config Server service ID in the registry | `DiscoveryClient` and Spring Cloud LoadBalancer | System already operates a service registry and wants routing based on registered instances |

You do not need both approaches in every system. A Kubernetes Service or internal load balancer often already provides a stable endpoint. Discovery-first is useful when applications already use Eureka, Consul, or a compatible `DiscoveryClient` implementation and need dynamic service lookup.

## 4. Approach 1: Stable Endpoint via DNS or Load Balancer

This model is easy to deploy and observe. Config Server replicas run on different instances, while clients only know a single hostname such as `config.internal.example`.

Example client using the Config Data API:

```yaml
spring:
  application:
    name: orders
  config:
    import: "configserver:https://config.internal.example"
```

The hostname can point to:

- A cloud provider's internal load balancer.
- An internal ingress or reverse proxy.
- A ClusterIP Kubernetes Service.
- A virtual IP managed by network infrastructure.
- A DNS record updated by a failover system.

Config Server replicas do not need to expose individual IPs to every client. When one instance fails, the load balancer routes requests to healthy instances.

### Config Server configuration example

Replicas must share the same application and backend configuration:

```yaml
server:
  port: 8888

spring:
  application:
    name: configserver
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          default-label: main
          clone-on-start: true
```

This is an illustrative configuration. Each replica uses the same repository URI, default label, and search paths. `clone-on-start` helps catch some repository clone errors early when the server starts; it does not replace health checks and runtime fetch monitoring.

### Example client pointing to a stable address

```yaml
spring:
  application:
    name: orders
  config:
    import: "configserver:https://config.internal.example"
```

If the endpoint requires authentication, the client must supply credentials using the mechanism chosen by the organization. Do not put real usernames/passwords or tokens into committed configuration files.

## 5. Load Balancers Need Proper Health Checks

The load balancer must distinguish a running instance from an instance that is genuinely ready to serve configuration requests.

Spring Boot Actuator provides health endpoints. For applications supporting health groups, the readiness endpoint can be used as the basis for a readiness probe:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

Commonly used URLs:

```text
/actuator/health/liveness
/actuator/health/readiness
```

Meaning:

- **Liveness:** whether the process is still alive and able to continue running. Liveness should not fail simply because a backend is temporarily unreachable if repeated restarts would make the situation worse.
- **Readiness:** whether the instance is ready to accept new requests. Readiness can be tied to conditions required to serve configuration, depending on system dependency requirements.
- **Backend health:** you must separately determine whether Config Server can read Git/Vault/JDBC. Default health indicators and repository check behavior depend on the version, backend, and health contributor configuration.

Do not assume that HTTP 200 from `/actuator/health` proves every application/profile/label can be returned. A general health check may not verify every repository or every path. For critical systems, add a synthetic check calling a sample configuration endpoint using a least-privilege test identity.

### Load balancer health check example

A sensible health check should:

1. Call the readiness endpoint over the exact network path clients will use.
2. Verify the TLS certificate and hostname if the health checker supports HTTPS.
3. Use a short timeout and reasonable fail/success thresholds.
4. Remove the instance from the pool after a number of consecutive failed checks.
5. Only return the instance to the pool once it stabilizes across several successful checks.

Avoid overly sensitive health check configurations where a brief spike causes a mass eviction of replicas. Also avoid checking only a TCP port, because an open port does not prove the application can process requests.

## 6. Readiness and Graceful Shutdown

When deploying a new version or performing maintenance on a Config Server replica, stop accepting new requests before stopping the process.

Connection draining workflow:

1. Transition the instance's readiness to not-ready.
2. Load balancer stops sending new requests to the instance.
3. Wait for in-flight requests to complete within a timeout limit.
4. Close connections to the backend and message broker following the application lifecycle.
5. Stop the process.

In Kubernetes, a readiness probe helps the Service remove a Pod from endpoints when the Pod is no longer ready. A `preStop` hook and `terminationGracePeriodSeconds` can work together to drain requests before the container terminates.

Illustrative deployment configuration example:

```yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: config-server
      ports:
        - name: http
          containerPort: 8888
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: http
        periodSeconds: 5
        failureThreshold: 3
      livenessProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 10
        failureThreshold: 3
```

This is an example Pod spec structure and must be adjusted for your Kubernetes version, Actuator exposure, and actual readiness policy. Do not copy probe configurations if the endpoints are not enabled or are blocked by security.

## 7. Configuring Multiple Config Server Replicas Consistently

Every replica must serve the same logical configuration for the same application, profile, and label. If replicas return different content, load balancing can cause the same client to receive different results across calls.

Items to keep uniform:

- Git repository URI, branch/tag/commit, and search paths.
- `default-label` and policy for handling non-existent labels.
- Shared override properties, placeholders, and encryption keys if encrypted values are used.
- Vault connection, namespace, mount path, KV version, and policy.
- JDBC schema, data, transaction visibility, and migrations.
- Native filesystem paths and mount contents if using the Native backend.
- Config Server application version and Spring Cloud release train.

### Git backend and local clones

With a Git backend, each Config Server replica may maintain its own local clone/cache. Therefore:

- All replicas must point to the same remote repository.
- When a branch changes, fetch timing may differ across replicas.
- If `refresh-rate` or cache policy allows keeping an old clone, one replica may return an old commit while another has already fetched the new commit.
- Use an immutable commit SHA or immutable tag when exact reproducibility of a deployment is required.
- Verify webhook/refresh notification and fetch behavior on each replica.

Sticky sessions do not solve data inconsistency. They only make a client continue calling the same replica for a period of time; that replica may still hold an old commit.

### Vault and JDBC backends

With Vault, replicas should use the same namespace, mount, KV version, and read policies. Vault itself needs HA/replication and properly operated token renewal.

With JDBC, replicas need to read from the same database or a topology with suitable consistency. If reading from read replicas with replication lag, two Config Servers may temporarily return different configuration versions.

### Native backend

If using the Native backend, do not give each container its own unsynchronized configuration directory. Use an immutable artifact released per version, or a shared volume with an atomic update workflow and appropriate mount permissions. Do not edit files directly on one replica and expect other replicas to pick them up automatically.

## 8. Approach 2: Discovery-First Lookup

Discovery-first lets Config Clients find Config Server through a service registry instead of knowing individual instance URLs ahead of time. Config Server registers a service ID in the registry; clients use `DiscoveryClient` to look up instances and Spring Cloud LoadBalancer selects an instance to call.

Flow:

```mermaid
sequenceDiagram
    participant Client as Config Client
    participant Registry as Service Registry
    participant LB as Spring Cloud LoadBalancer
    participant Server as Config Server replica
    Client->>Registry: Discover service ID configserver
    Registry-->>Client: List of registered instances
    Client->>LB: Select healthy/eligible instance
    LB->>Server: GET /orders/prod
    Server-->>Client: Environment/property sources
```

Discovery-first is especially useful in environments with many dynamic services where the registry is already a reliable foundational component. It adds a startup dependency: the client must be able to reach the registry before it can locate Config Server.

## 9. Registering Config Server in the Service Registry

Config Server needs a stable service name, such as `configserver`:

```yaml
spring:
  application:
    name: configserver
```

When using Eureka, Consul, or another DiscoveryClient implementation, add the corresponding starter and configure registration. Specific registry properties vary by implementation.

Illustrative Config Server example using Eureka:

```yaml
spring:
  application:
    name: configserver
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
eureka:
  client:
    service-url:
      defaultZone: https://eureka.internal/eureka/
```

All Config Server replicas register under the same `configserver` service ID, but each instance must have its own metadata and instance identity per the registry. The registry needs health checks or leases/heartbeats to evict dead instances.

Do not register an instance before it is ready to serve if the registry lacks proper health integration. If an instance is registered before it has cloned the repository or opened its endpoint, clients may receive an address that cannot yet serve requests.

## 10. Configuring Discovery-First on Config Client

Config Client needs a `DiscoveryClient` implementation and an appropriate load balancing mechanism. With Eureka, the Eureka client starter is typically used; with Consul, the Consul discovery starter is used. Spring Cloud LoadBalancer must be in the dependency graph if the implementation does not bring it in transitively.

Client example:

```yaml
spring:
  application:
    name: orders
  config:
    import: "configserver:"
  cloud:
    config:
      discovery:
        enabled: true
        service-id: configserver
```

In this example, `service-id` is the name under which Config Server registers in the registry. The default value is typically `configserver`, though you should declare it explicitly if your organization uses a different name.

Discovery properties must be available early enough for Config Data import to locate the server. Place them in local configuration, environment variables, or an appropriate bootstrap source; do not rely on Config Server itself to supply the information needed to find Config Server.

Example Eureka client dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-netflix-eureka-client</artifactId>
</dependency>
```

Registry and Config Client dependencies must use compatible versions managed via the Spring Cloud BOM. If the project uses Consul or another registry, substitute the corresponding starter.

## 11. Bootstrap Dependency Issues and Discovery-First

Discovery-first adds the service registry to the startup dependency chain:

```text
Config Client
    -> Service Registry
        -> discover Config Server
            -> Config Server reads backend
                -> return configuration to client
```

Therefore, the client must have enough configuration to connect to the registry before fetching configuration from Config Server. Minimum bootstrap details may include:

- Registry endpoint or DNS.
- Credentials/TLS to authenticate with the registry.
- Config Server service ID.
- Initial timeouts and retries.

Do not place the registry address exclusively in configuration that can only be retrieved from Config Server. That creates a circular dependency: the client needs the registry to find Config Server, yet needs Config Server to know how to connect to the registry.

If the registry is unavailable, clients may be unable to locate Config Server even while Config Server replicas are still running. Consequently, the service registry itself also needs HA, health checks, backups, and dedicated monitoring.

## 12. Stable Endpoint or Discovery-First?

| Criterion | Stable endpoint | Discovery-first |
| --- | --- | --- |
| Client configuration | One stable URL | Registry endpoint + service ID + discovery settings |
| Startup dependencies | DNS/LB/network | Registry, discovery client, and load balancer |
| Instance updates | Managed by load balancer or platform | Registry updates instance registrations |
| Error observability | LB health, access logs, server logs | Registry health, discovery results, LB selection, server logs |
| Flexibility | Depends on LB/DNS capabilities | Can dynamically look up instances by metadata/registry |
| Primary risk | LB/DNS becomes a critical dependency | Registry becomes a critical dependency |
| Suitable for | Infrastructure with stable load balancer/service endpoints | Systems standardized on service discovery |

Choose a stable endpoint when the main goal is simplifying client configuration and infrastructure already provides a reliable virtual service. Choose discovery-first when the registry is a well-operated foundational component and applications need instance-level service routing.

Do not adopt discovery-first just to avoid configuring a hostname if the system does not yet have an HA registry. Adding another service dependency can reduce availability if the registry is not well designed.

## 13. Client Retry, Timeout, and Fail-Fast

Even with multiple Config Servers, a request can still fail transiently due to network timeouts, an instance being drained, a stale registry, or a slow backend. Clients need bounded timeouts and retries.

Principles:

- Use connection and read timeouts aligned with Config Server processing time.
- Retry with limits, backoff, and jitter to prevent many clients from retrying simultaneously.
- Retry transient errors such as connection resets, timeouts, or certain 5xx errors.
- Do not retry indefinitely on permanent configuration errors such as 401/403, hostname mismatch, untrusted certificates, or invalid application/profile/label.
- If remote configuration is mandatory, fail-fast helps the application stop early rather than running with missing values.
- If using an optional import, proceed only when a safe, tested fallback exists.

With the Config Data API, imports without `optional:` are mandatory by default. Retry parameters can be added as supported by your Spring Cloud Config version. With legacy bootstrap, some projects use `spring.cloud.config.fail-fast` and corresponding retry properties. Do not mix properties between the two mechanisms without checking version documentation.

Example optional import when a safe fallback exists:

```yaml
spring:
  config:
    import: "optional:configserver:https://config.internal.example"
```

Example required import:

```yaml
spring:
  config:
    import: "configserver:https://config.internal.example"
```

Optional does not make Config Server more highly available. It only changes how the client behaves when it cannot retrieve the configuration source. If missing configuration could cause an application to run in the wrong environment or leak data, use a mandatory import.

## 14. Do Not Let the Load Balancer Mask Backend Errors

A load balancer may see HTTP 200 from Config Server while the configuration content is still wrong or stale. For example, one replica still holds an old local clone while another has fetched a new commit.

Therefore, beyond HTTP health checks, include synthetic tests:

1. Choose a representative application/profile/label.
2. Call the stable endpoint multiple times so requests hit different replicas.
3. Inspect the commit/version marker or non-sensitive configuration values.
4. Compare responses across replicas.
5. Verify error behavior when the backend is temporarily unavailable.

You can add a non-sensitive property such as `config.release-id` or `config.revision` to the repository to identify the configuration version returned. Do not use secrets as markers and do not log the entire Environment.

If each replica has its own internal endpoint, check each replica directly in a controlled operational environment. Then re-check via the stable endpoint to confirm the load balancer only sends traffic to ready instances.

## 15. Deploying Config Server HA on Kubernetes

A Kubernetes Service provides stable DNS and a virtual IP for Config Server Pods. Clients within the same cluster can call the Service instead of Pod IPs.

Example Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: config-server
spec:
  selector:
    app: config-server
  ports:
    - name: http
      port: 8888
      targetPort: 8888
```

Clients can use the corresponding internal address:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

The Deployment should have multiple replicas and a readiness probe. For critical configuration services, consider:

- `PodDisruptionBudget` to limit the number of Pods disrupted simultaneously.
- `topologySpreadConstraints` or anti-affinity to distribute replicas across nodes/zones.
- Rolling updates with an appropriate `maxUnavailable`.
- Resource requests/limits sufficient for clone/fetch and concurrent requests.
- Graceful shutdown and a termination grace period long enough for draining.
- `NetworkPolicy` restricting who can call Config Server.
- Secret volumes or workload identity for backend credentials.

A Service only routes to Pods selected by its selector and endpoint readiness. It does not automatically guarantee equivalent availability for the Git repository, Vault, or database.

## 16. Failure Domains and Avoiding Correlated Failures

Three replicas on the same node or in the same availability zone can still all be affected by a single infrastructure outage. Distribute failure domains:

- Run replicas across different worker nodes.
- Spread across zones or racks if supported by the platform.
- Avoid having all Config Servers share a single volume.
- Use a backend with its own HA and avoid a single NAT gateway/network path if that is a single point of failure.
- Place the registry and broker on appropriate topologies if discovery-first or Bus is required.

If Config Server replicas share a backend, that backend must handle the load and independent failures. If the backend has replication lag, define acceptable consistency levels and how to detect a replica reading stale data.

## 17. Refresh and Failover with Multiple Config Servers

In a system using Spring Cloud Bus, Config Server and client instances can join the same broker. When a webhook or pipeline triggers a refresh:

1. Config Server receives the change notification.
2. The server publishes a refresh event via Bus.
3. Config Clients receive the event and call Config Server via the stable endpoint or discovery-first.
4. Load balancer/discovery selects a healthy Config Server.
5. Config Server reads the backend and returns the new Environment.
6. The client updates its Environment and rebinds/refreshes beans according to application mechanics.

If a Config Server dies after the event is published, clients can retry via the endpoint or discovery. If all replicas fail to read the backend, adding more Config Servers will not resolve that failure.

Ensure all Config Server replicas have the same encryption key if the server decrypts values encrypted in the repository. If each replica uses a different key, the same property source may decrypt successfully on one instance and fail on another.

## 18. Diagnosing HA and Discovery Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Client cannot connect to stable endpoint | DNS, LB, TLS, or network failure | Check DNS resolution, certificate, LB listener, and access logs |
| LB sends requests to a starting replica | Missing or misconfigured readiness check | Check the readiness endpoint and LB health policy |
| Client only works when calling one specific IP | Misconfigured stable endpoint or load balancer | Check target pool, routing, and health checks |
| Discovery cannot find Config Server | Service not registered, wrong service ID, or registry unavailable | Check registry, `spring.application.name`, and `service-id` |
| Discovery returns dead instances | Heartbeat/lease or health status not yet updated | Check eviction, registry health, and discovery cache |
| Config Server replicas return different values | Inconsistent Git clone/cache, label, backend, or decryption key | Compare commits, repository config, markers, and backend state |
| A replica is repeatedly removed from LB | Unstable backend or health check | Check readiness, logs, resources, and backend connectivity |
| Client fails to start when registry is down | Discovery is a mandatory dependency in bootstrap | Check registry HA, local bootstrap config, and retries |
| Retries cause request spikes | Missing backoff/jitter or infinite retries | Cap retries and add exponential backoff/jitter |
| Webhook refreshes but clients get stale config | Replicas have different fetch/cache state or wrong label | Check repository revision on each Config Server |

## 19. Failover Testing Procedure

Do not conclude a system is HA solely from having three replicas in a Deployment. Test controlled failure scenarios in staging.

1. **Baseline:** call Config Server via the stable endpoint or discovery-first, recording the response and config revision.
2. **Single replica down:** stop one Config Server instance and confirm clients continue fetching configuration.
3. **Drain:** transition a replica to not-ready, confirming the LB sends no new requests to that instance.
4. **Registry failure:** for discovery-first, simulate registry unavailability and observe behavior of newly starting and running clients.
5. **Backend failure:** simulate temporary Git/Vault/JDBC unavailability and verify readiness/alerts/fail-fast as designed.
6. **Divergent replicas:** test detection of differing commits or property markers between servers.
7. **Network timeout:** verify retries are bounded and do not cause a retry storm.
8. **Refresh:** change a non-sensitive setting, trigger refresh, and confirm all client instances receive the new value.
9. **Recovery:** return the replica to the pool after health checks pass and confirm it synchronizes with the backend.
10. **Measure RTO/RPO:** record recovery time and the degree of configuration changes that could be lost or not yet applied.

### RTO and RPO

- **RTO (Recovery Time Objective):** the maximum allowable time for the system to restore its ability to serve configuration.
- **RPO (Recovery Point Objective):** the acceptable level of configuration data loss or staleness during an outage.

With Config Server, RPO usually relates to the commit/secret version served by replicas; RTO relates to the time to shift traffic to another replica, restore the backend, or restore the registry. Define targets based on actual requirements rather than assuming load balancer failover is instantaneous.

## 20. Production Checklist

- [ ] At least two Config Server replicas across appropriate failure domains.
- [ ] Clients clearly configured to use either a stable DNS/LB endpoint or discovery-first.
- [ ] Stable endpoint has appropriate TLS, hostname verification, and authentication.
- [ ] Load balancer health check uses readiness with reasonable timeouts and thresholds.
- [ ] Liveness does not depend directly on temporary backend availability in a way that triggers a restart storm.
- [ ] Graceful shutdown and connection draining are in place.
- [ ] Replicas share the same repository, label, search paths, encryption key, and backend configuration.
- [ ] Git clone/cache or backend consistency is verified across replicas.
- [ ] If using discovery-first, the registry endpoint is available before Config Client imports configuration.
- [ ] `spring.cloud.config.discovery.enabled` and `service-id` are properly configured.
- [ ] DiscoveryClient and Spring Cloud LoadBalancer dependencies are compatible.
- [ ] Registry has its own health checks, heartbeat/lease, and HA.
- [ ] Bounded retries, explicit timeouts, and backoff/jitter are configured.
- [ ] Fail-fast/optional policy matches how mandatory the configuration is.
- [ ] Synthetic checks confirm the same application/profile/label returns the same revision.
- [ ] Tested replica shutdown, draining, backend failure, and registry failure.
- [ ] Measured RTO/RPO and configured alerts when replicas become inconsistent.

## 21. References

- [Spring Cloud Config — Config Client Discovery First Lookup](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config — Config Server](https://docs.spring.io/spring-cloud-config/reference/server.html)
- [Spring Cloud Commons — Service Discovery](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html)
- [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-loadbalancer.html)
- [Spring Boot — Actuator Endpoints and Health](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
