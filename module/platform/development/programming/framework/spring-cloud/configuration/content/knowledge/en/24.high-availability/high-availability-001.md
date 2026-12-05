# Running Multiple Config Servers with the Same Configuration Source

Config Server is the central component that serves the Environment to Spring Boot applications. Running only a single instance means a process, host, network, or backend connection failure can prevent many Config Clients from starting up or refreshing their configuration. Availability can be increased by running multiple Config Server instances serving the same configuration source behind a load balancer or service discovery.

All instances must have equivalent operational configuration: the same backend, repository/ref, search paths, decryption policy, security, and broker if Spring Cloud Bus is used. With a Git backend, each Config Server typically maintains its own local clone/cache, so simply pointing to the same remote repository does not guarantee that every request will immediately return the same commit. You need to manage immutable labels, monitor the state of each replica, and verify responses directly before adding a node to the pool.

## 1. Multi-Config Server Architecture

The basic model places multiple Config Server instances behind a stable address:

~~~mermaid
flowchart TD
    C1[Config Client A] --> LB[Load Balancer / config.internal]
    C2[Config Client B] --> LB
    C3[Config Client C] --> LB
    LB --> S1[Config Server replica 1]
    LB --> S2[Config Server replica 2]
    LB --> S3[Config Server replica 3]
    S1 --> R[(Shared configuration backend)]
    S2 --> R
    S3 --> R
~~~

Each replica receives HTTP requests from the load balancer, reads from the same configuration source, and returns the Environment. When a replica stops working, the load balancer removes that node from the pool and routes requests to the remaining healthy nodes.

Components:

| Component | Responsibility |
|---|---|
| Config Client | Requests configuration by application, profile, and label |
| Load balancer | Distributes requests to available Config Server replicas |
| Config Server replicas | Provide the same API and the same configuration reading policy |
| Configuration backend | Shared data source such as Git, JDBC, Vault, or a shared filesystem |
| Health/readiness checks | Detect instances that cannot safely serve requests |
| Spring Cloud Bus (if used) | Distributes refresh events to participating applications |

The Config Server API primarily handles read requests, so session affinity is usually not required. However, TLS, authentication, and routing must operate consistently across all nodes.

## 2. Running Multiple Replicas with the Same Git Repository

With a Git backend, each Config Server clones the repository to its own instance filesystem. Replicas can use the same remote URI while maintaining independent clones/caches:

~~~yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
          search-paths:
            - services
            - shared
~~~

Apply equivalent configuration to every Config Server replica. Each instance needs:

- Access to the same Git remote over DNS, firewall, and TLS.
- Valid repository read credentials.
- The same default label and search paths.
- Sufficient write permissions to its own local clone directory.
- Adequate filesystem space and appropriate directory ownership.
- A clone/cache update policy compatible with consistency requirements.

`clone-on-start: true` helps detect clone errors early during startup. It does not mean all replicas will always stay on the same commit afterward; individual nodes can still update their clones at different times according to the Git backend refresh mechanism.

You should avoid having multiple Config Servers write to the same shared local clone directory over a network filesystem unless a supported locking and synchronization design is in place. The standard pattern is for each replica to maintain its own working copy and fetch from the same remote Git repository.

## 3. Keeping Results Consistent Across Replicas

Two replicas with the same URI can still return different results for a period of time if their local clones are at different commits. For example, node A has already fetched a new commit while node B is still serving the previous commit.

To reduce this risk:

1. Use immutable Git tags or commit SHAs for releases that require reproducibility.
2. Avoid relying on a continuously moving branch in production if all instances must return the exact same configuration at the same time.
3. When releasing a new label, verify that all Config Server replicas can read that ref.
4. Compare `version` in the Environment response across nodes.
5. Only switch clients or the load balancer to the new label after the backend is ready across the entire pool.
6. Record the label/commit used to support rollback and investigation.

Example of calling the same endpoint directly against each replica:

~~~bash
curl --fail "https://config-1.internal:8888/orders-service/prod/release-2026.11"
curl --fail "https://config-2.internal:8888/orders-service/prod/release-2026.11"
curl --fail "https://config-3.internal:8888/orders-service/prod/release-2026.11"
~~~

Compare the `name`, `profiles`, `label`, and `version` fields as well as key entries in `propertySources`. If `version` differs, the pool should not yet be considered consistent for that label.

If using a branch label such as `main`, replicas may fetch at different times. In this case, clearly define the acceptable lag, repository refresh mechanism, and rollout approach; do not assume the load balancer automatically synchronizes Git clones.

## 4. Sharing a Backend Does Not Always Mean Sharing a Cache

Each backend has different characteristics:

| Backend | How replicas share data | Points to control |
|---|---|---|
| Git | Same remote repository, each replica has its own clone | Fetch/refresh timing, label, commit, and credentials |
| JDBC | Same database or database cluster serving the same data | Read consistency, schema, SELECT permissions, and replica lag |
| Vault | Same Vault cluster, each replica authenticates with an appropriate identity | Policy, auth method, token/lease, and secret path |
| Native filesystem | Same content mounted or deployed synchronously to all nodes | File synchronization, atomic deployment, and read permissions |

With JDBC, if database read replicas are used, replication lag must be considered. One Config Server may read new data while another reads from a replica that has not yet synchronized. With Vault, nodes need the same policies and access to secret paths; do not broadly share an administrative token just to simplify configuration.

With a native filesystem, do not give each container a different local configuration directory while still treating them as the same source. If mounting a shared volume, ensure file updates are atomic and all nodes see the same version.

## 5. Configuring Clients to Call a Stable Address

Config Clients should call a stable logical load balancer address instead of hardcoding a single Config Server instance:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal"
  cloud:
    config:
      label: release-2026.11
~~~

`config.internal` points to the load balancer or ingress that distributes requests to the replicas. When a node is removed from the pool, the client continues using the same URL without needing to know that the internal topology has changed.

Ensure the load balancer:

- Only forwards requests to ready nodes.
- Uses HTTPS and validates certificates against the correct hostname.
- Has reasonable timeouts for configuration read requests.
- Does not retry indefinitely when the backend is failing.
- Does not cache Environment endpoint responses in a way that causes clients to unexpectedly receive stale configuration.
- Supports connectivity from all networks running Config Clients.

If using discovery-first lookup instead of a load balancer address, clients need service discovery and the Config Server service ID configured consistently. This is an alternative deployment option; do not configure multiple routing mechanisms simultaneously without clearly determining the precedence and failover behavior of your Spring Cloud version.

## 6. Load Balancing and Failover

A load balancer can operate at the infrastructure layer (L4/L7), ingress, or gateway. For Config Server, it is critical that health checks remove nodes that cannot serve valid configuration, not just nodes whose process has terminated.

Decisions to define:

- **Health check path:** the endpoint used to check application health, usually based on Actuator health.
- **Readiness:** the node has initialized the backend and can serve requests.
- **Liveness:** the process is alive and not severely hung.
- **Connection draining:** when deploying or stopping a node, stop accepting new requests and allow in-flight requests to complete.
- **Timeout/retry:** limits on connection time and retry attempts at the load balancer/client.
- **Capacity:** sufficient healthy replicas remain to handle load when a node or zone fails.

Example of enabling health probes in Spring Boot:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
~~~

The readiness and liveness endpoints typically take the form `/actuator/health/readiness` and `/actuator/health/liveness` when health probes are enabled. Exact configuration depends on the Spring Boot version and deployment platform.

Do not use liveness to check all remote dependencies. If Git or the database becomes temporarily unreachable, repeatedly restarting all Config Servers can make the outage worse. Readiness can evaluate backend serving capability according to policy; liveness should focus on process health.

## 7. Checking the Backend in Readiness

A Config Server process may report health UP while still being unable to read the required repository or database. In production environments, you need to decide which conditions health/readiness should reflect:

- Connection to the Git remote and readability of the required ref.
- Required database queries succeed and return valid data.
- Vault is reachable using the server's identity.
- Configuration files on the filesystem are mounted.
- Required keystores and decryption keys are ready.

Spring Cloud Config provides a repository health indicator in supported configurations. Specific repositories and labels can be configured for health checks depending on the version; if default health does not accurately reflect requirements, add a readiness check at the deployment layer or a custom health indicator.

Do not mark a node ready solely because HTTP `/actuator/health` returns 200 if a mandatory backend is failing. Conversely, avoid making readiness depend on services unrelated to reading configuration.

## 8. Synchronizing Operational Configuration Across Config Servers

Beyond the backend URI, replicas need identical policies:

| Group | Must be consistent |
|---|---|
| Server runtime | Compatible Spring Boot/Spring Cloud versions, active profiles, and port/context path |
| Repository | Git URI, default label, search paths, clone behavior, or database schema |
| Security | Authentication, authorization, TLS, CORS, and trusted proxy settings |
| Encryption | Compatible keystore/alias or encrypt.key across all nodes |
| Bus | Binder, broker, destination, and publish/consume permissions |
| Actuator | Endpoint exposure, health checks, and management port |
| Deployment | Resource limits, filesystem permissions, environment variables, and secret mounts |

In particular, if Config Server decrypts ciphertext before returning it to clients, every replica must be able to decrypt the same values stored in the backend. If one node lacks an alias or keystore version, requests may succeed through one node and fail through another, causing intermittent failures depending on load balancing.

For key rotation, roll out the key ring/keystore in phases so all nodes can read all supported ciphertext. Only switch the default alias or revoke the old key after all replicas have the appropriate key material and data has been migrated as planned.

## 9. Combining Multiple Config Servers with Spring Cloud Bus

In a multi-Config Server system, Bus helps distribute refresh events to Config Clients. Config Server replicas and clients must join the same broker/destination as configured:

~~~yaml
spring:
  cloud:
    bus:
      destination: config-events
~~~

Example of exposing the refresh endpoint on Config Server:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
~~~

Send a POST request to the load balancer address:

~~~bash
curl -i -X POST "https://config.internal/actuator/busrefresh"
~~~

The replica receiving the request publishes the event through the broker. Clients receiving the event call Config Server to fetch configuration. The broker and destination must be consistent across participating components; each client must also be able to reach the stable Config Server address.

Do not confuse these three things:

1. Git/JDBC/Vault already has the new data.
2. Config Server replicas can read the new data.
3. Config Clients have received the event and applied the new configuration.

Bus only assists with signal distribution. It does not guarantee that every bean supports hot updates or that every client has completed refreshing. You need to observe clients and verify behavior after the event.

## 10. Rolling Update Deployment

When upgrading Config Server, replace nodes incrementally so sufficient capacity always remains to serve clients:

1. Prepare the new version's artifact and configuration.
2. Verify compatibility across Spring Boot/Spring Cloud, backend, encryption, and Bus.
3. Start a new replica outside the pool or in a state not yet receiving traffic.
4. Check health, readiness, repository response, label/version, and property decryption.
5. Add the replica to the pool and monitor errors, latency, and backend access.
6. Drain an old replica, wait for in-flight requests to finish, and stop the node.
7. Repeat until the entire pool is running the new version.
8. Re-verify responses through the load balancer and directly against each replica.

Do not roll out all Config Servers at once if clients depend on this service for startup or refresh. Maintain adequate capacity throughout the process and keep the ability to roll back the artifact/configuration if health or responses do not meet expectations.

## 11. Failover Testing

HA testing must prove that clients can still retrieve configuration when a replica fails. A staging scenario:

1. Start at least two Config Server replicas with the same backend.
2. Call the Environment endpoint through the load balancer and verify a valid response.
3. Pause or drain one replica.
4. Call the endpoint multiple times through the load balancer.
5. Confirm requests only go to the healthy replica and still return the same application/profile/label/version.
6. Restart the stopped node and verify it re-synchronizes with the backend before joining the pool.
7. Simulate temporary backend unavailability to observe readiness and client behavior.
8. Test refresh events via Bus if the system uses Bus.

Do not check only for HTTP 200. Compare metadata `name`, `profiles`, `label`, `version`, property source names, and selected non-sensitive keys to detect nodes returning divergent configuration.

## 12. Monitoring a Multi-Replica System

Track at a minimum:

- Number of ready replicas and how often nodes are removed from the load balancer.
- HTTP request rate, latency, timeouts, and error rates by status code.
- Backend connection errors, Git fetch/clone, JDBC queries, or Vault authentication failures.
- Commit/version returned by each replica.
- Decryption errors and keystore/alias status.
- Broker connections, event publish/consume, and client refresh failures.
- CPU, memory, filesystem, and connection pools.

Tag logs with the instance ID to identify which replica handled each request. Avoid logging secrets or the entire Environment. When comparing nodes, use commit/label metadata and non-sensitive property keys.

## 13. Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Clients occasionally receive stale configuration | Replicas' Git clones/caches are not on the same commit | Call each node directly, compare `version` and label |
| Some requests fail with 5xx | Node not ready, backend failure, or mismatched credentials | Check load balancer target health and each replica's logs |
| New replica starts but fails to clone Git | Incorrect network, credentials, TLS, or filesystem permissions | Test remote connectivity from the node and check clone-on-start logs |
| Node is UP but cannot read the repository | Health check does not include backend readiness | Check repository health and readiness policy |
| Intermittent decryption errors | Inconsistent keystore/alias or encrypt.key | Compare key material/aliases across replicas |
| JDBC replica returns stale data | Database read replica has replication lag | Check read consistency and database topology |
| Bus refresh reaches only some clients | Inconsistent broker, destination, ACLs, or consumer bindings | Check connections and event consumption per client |
| Rolling update causes clients to lose configuration | Draining or stopping too many nodes simultaneously | Check capacity, readiness, and deployment strategy |
| TLS fails after adding a node | Inconsistent certificate/SAN or trust store | Check hostname, certificate chain, and secret mounts on the new node |

## 14. HA Deployment Checklist

- [ ] At least two Config Server replicas across appropriate failure domains.
- [ ] All replicas use the same backend and application/profile/label conventions.
- [ ] Independent Git clones/caches verified for commit/ref synchronization.
- [ ] Credentials and backend access permissions match within the required scope.
- [ ] Keystore/alias or encryption key is compatible across all replicas.
- [ ] Config Clients call a stable load balancer or discovery endpoint address.
- [ ] Load balancer only sends traffic to ready nodes.
- [ ] Health/readiness evaluates dependencies required to serve configuration.
- [ ] Timeouts, retries, connection draining, and capacity are defined.
- [ ] Bus destination/broker is consistent if using refresh events.
- [ ] Failover tested when a replica stops.
- [ ] Version and property sources compared across each replica.
- [ ] Monitoring, auditing, and rolling update/rollback procedures are in place.

Running multiple Config Servers with the same configuration source eliminates the single point of failure at the Environment serving layer. Real-world availability depends on the load balancer, backend, key material, broker, and version synchronization across replicas. When each node receives traffic only after becoming ready, clients use a stable address, and operators verify versions on every replica, the system can tolerate node failures while continuing to deliver consistent configuration.
