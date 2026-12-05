# Embedded Hazelcast store, client-server, and deployment requirements

Spring Session can use Hazelcast as a distributed session store. The Servlet application continues interacting with HttpSession, while sessions are stored in Hazelcast's distributed map so multiple instances can access them. Hazelcast has two common topologies: **embedded/member**, where each application process is also a cluster member; and **client-server**, where the Hazelcast cluster runs separately and the application connects using a client.

The two topologies affect deployment, scaling, memory, discovery, security, and troubleshooting differently. This lesson explains how Spring Session connects to HazelcastInstance, how to choose a topology, network and map configuration requirements, as well as TTL, backups, serialization, rolling deployments, and multi-node testing.

## 1. Hazelcast in the Spring Session architecture

Spring Session replaces the Servlet container's default session storage layer with a SessionRepository. With the Hazelcast integration, the repository uses a distributed map to store sessions and session attributes. SessionRepositoryFilter wraps the request/response, reads the session ID from a cookie or resolver, loads the session through the repository, and persists changes according to Spring Session's policy.

```mermaid
flowchart TD
    B[Browser] -->|Session ID cookie| LB[Load balancer]
    LB --> A[Spring instance A]
    LB --> C[Spring instance B]
    A --> F1[SessionRepositoryFilter]
    C --> F2[SessionRepositoryFilter]
    F1 --> R1[Spring Session Hazelcast repository]
    F2 --> R2[Spring Session Hazelcast repository]
    R1 --> H[Hazelcast distributed map]
    R2 --> H
    H --> N[Hazelcast cluster]
```

Spring instances need to use the same cluster and the same map configuration. When the first request is handled on A and the next request arrives at B, B must be able to look up the same session ID in the distributed map. The cookie only carries the identifier; the session data resides in Hazelcast.

Hazelcast does not replace the filter, cookie serializer, or authentication mechanism. It provides the shared data store; session attributes, timeouts, and lifecycle are still managed through Spring Session.

## 2. Dependencies and integration configuration

With a Spring Session version that includes the Hazelcast module, the application can add the dependencies:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.session:spring-session-hazelcast")
    implementation("com.hazelcast:hazelcast")
}
```

Use Spring Boot dependency management or an appropriate BOM to select compatible Spring Session and Hazelcast versions. Do not combine a newer version with an older integration without checking compatibility. Module names, annotations, and configuration APIs can change across version lines; the following examples illustrate the common Servlet model.

Spring Session Hazelcast is typically enabled with an integration annotation and a HazelcastInstance bean:

```java
import com.hazelcast.core.HazelcastInstance;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.hazelcast.config.annotation.web.http.EnableHazelcastHttpSession;

@Configuration
@EnableHazelcastHttpSession
public class HazelcastSessionConfiguration {

    @Bean(destroyMethod = "shutdown")
    HazelcastInstance hazelcastInstance() {
        // Return member or client according to deployment topology.
        return createHazelcastInstance();
    }
}
```

createHazelcastInstance() is an illustrative helper function to be replaced by the member or client configuration in later sections; it is not a built-in Hazelcast API. The integration uses the HazelcastInstance bean to access the map. Register only one way of creating the repository/filter; avoid simultaneously enabling the annotation and manually registering duplicate filters/repositories.

If your integration version does not provide EnableHazelcastHttpSession or has a different API, use the mechanism supported by the documentation for that exact version. The architectural principle remains that the Spring Session repository uses a HazelcastInstance connected to the cluster containing the session distributed map.

## 3. Embedded/member topology

In the embedded topology, each Spring Boot process starts a Hazelcast member. Members discover one another and form a cluster. The application both handles HTTP traffic and participates in storing and distributing Hazelcast data.

```mermaid
flowchart TD
    LB[Load balancer] --> A[Spring app A + Hazelcast member]
    LB --> B[Spring app B + Hazelcast member]
    LB --> C[Spring app C + Hazelcast member]
    A <--> B
    B <--> C
    C <--> A
    A --> M[(Distributed partitions)]
    B --> M
    C --> M
```

### 3.1. Initializing a member

Example of configuring an embedded member:

```java
import com.hazelcast.config.Config;
import com.hazelcast.core.Hazelcast;
import com.hazelcast.core.HazelcastInstance;

@Bean(destroyMethod = "shutdown")
HazelcastInstance hazelcastMember() {
    Config config = new Config();
    config.setClusterName("shop-session-cluster");

    // Disable multicast if the environment does not support multicast discovery.
    config.getNetworkConfig()
            .getJoin()
            .getMulticastConfig()
            .setEnabled(false);

    // Production must configure a TCP/IP member list or discovery plugin.
    return Hazelcast.newHazelcastInstance(config);
}
```

The snippet disables multicast to emphasize that production requires explicit discovery configuration. If multicast is disabled without enabling TCP/IP discovery or a discovery plugin, members may fail to find one another and each process will form its own isolated cluster. Sessions are then split into independent data groups.

In small environments with stable member addresses, a TCP/IP member list can be used. With Kubernetes or cloud environments where pod addresses change, use a platform-appropriate discovery mechanism instead of hardcoding IPs. Discovery must be consistent across all members and allow only nodes belonging to the cluster to join.

### 3.2. Advantages and costs

Advantages:

- No need to operate a separate Hazelcast cluster from the outset.
- Every application member participates directly in partition distribution and backups.
- Fits small systems or environments where the application and session store share the same lifecycle.
- Cluster capacity can grow by adding application instances if CPU and heap remain sufficient.

Costs and limitations:

- Each instance reserves heap, CPU, and network bandwidth for Hazelcast alongside HTTP workloads.
- Scaling the application simultaneously changes member count, triggering partition migrations and network traffic.
- Rolling deployments or application restarts also alter cluster membership.
- GC pauses or application failures can impact the cluster's ability to serve data.
- Discovery, firewalls, cluster identity, and compatibility must be managed across every application node.

Embedded fits when scale and operational requirements allow coupling the application lifecycle with the cluster. If independent scaling or frequent deployments are needed, consider client-server.

## 4. Client-server topology

In the client-server topology, the Hazelcast cluster runs on dedicated nodes. Spring Boot processes initialize a Hazelcast client to connect to the cluster. Clients do not become members, do not own partitions, and do not participate in data distribution.

```mermaid
flowchart TD
    LB[Load balancer] --> A[Spring app A + Hazelcast client]
    LB --> B[Spring app B + Hazelcast client]
    LB --> C[Spring app C + Hazelcast client]
    A --> H1[Hazelcast client protocol]
    B --> H1
    C --> H1
    H1 --> M1[Hazelcast member 1]
    H1 --> M2[Hazelcast member 2]
    H1 --> M3[Hazelcast member 3]
    M1 <--> M2
    M2 <--> M3
    M3 <--> M1
```

Example of creating a Hazelcast client:

```java
import com.hazelcast.client.HazelcastClient;
import com.hazelcast.client.config.ClientConfig;
import com.hazelcast.core.HazelcastInstance;

@Bean(destroyMethod = "shutdown")
HazelcastInstance hazelcastClient() {
    ClientConfig clientConfig = new ClientConfig();
    clientConfig.setClusterName("shop-session-cluster");
    clientConfig.getNetworkConfig()
            .addAddress("hz-session-1.internal:5701",
                        "hz-session-2.internal:5701",
                        "hz-session-3.internal:5701");

    return HazelcastClient.newHazelcastClient(clientConfig);
}
```

The addresses in the example are member endpoints or client-exposed endpoints on the internal network. Production needs TLS, authentication/credentials, retries, and connection timeouts according to the Hazelcast version and infrastructure policy. Never expose cluster ports to the internet.

### 4.1. Advantages and costs

Advantages:

- Scale application instances independently of the number of Hazelcast members.
- Application restarts rarely change data cluster membership.
- Hazelcast can be provisioned, monitored, backed up, and upgraded separately.
- Other applications can share the cluster with proper data partitioning and permissions.

Costs and limitations:

- Requires deploying and operating a separate Hazelcast cluster.
- Session requests depend on network connectivity from the application to the cluster.
- Client connections, reconnects, timeouts, TLS, and authentication must be managed.
- A cluster outage can affect multiple application instances simultaneously.
- Quotas/isolation must be designed so other workloads do not starve session traffic of resources.

Client-server usually fits when the session store is critical shared infrastructure, the application has many instances or frequent deployments, and the operations team wants to scale the data cluster independently.

## 5. Comparing embedded and client-server

| Criterion | Embedded/member | Client-server |
| --- | --- | --- |
| Where does Hazelcast run? | Inside the application JVM | In a dedicated cluster |
| Application component | Hazelcast member | Hazelcast client |
| Partition distribution | Application members participate | Dedicated Hazelcast members |
| Application scaling | Changes cluster membership | Scales clients independently |
| Heap resources | Shared with application heap | Session store heap lives on members |
| Deployment | App restarts trigger member join/leave | Client restarts have minimal membership impact |
| Network | Member-to-member | Client-to-member and member-to-member |
| Best suited for | Small systems, simple lifecycle | Multi-instance production needing operational isolation |

Neither topology automatically guarantees zero session loss. Both require backup configuration, handling member failures, cluster management, and testing node loss scenarios.

## 6. Cluster name, discovery, and networking

Every member in the same cluster must use the same cluster name and compatible security configuration. Clients must also specify the exact cluster name. Cluster name helps prevent nodes from accidentally joining the wrong cluster; it does not replace authentication or network isolation.

Network requirements:

- Open member-to-member ports between Hazelcast members as configured.
- Open client-to-member ports from the application subnet to the cluster.
- Permit only approved connection sources; never open cluster ports publicly.
- Configure discovery according to the environment: TCP/IP, Kubernetes discovery, or the corresponding plugin.
- Ensure DNS/service discovery reflects active members.
- Verify NAT, firewalls, security groups, and network policies do not block cluster traffic.
- Configure TLS and authentication if required by infrastructure; protect client secrets.

Do not use multicast discovery in production cloud/Kubernetes environments if the platform does not reliably support multicast. Do not use stale IP lists when pods or VMs can change addresses. Misconfigured discovery can cause members to form separate clusters; the symptom is that each instance sees sessions from its own group but not sessions created by other nodes.

## 7. Distributed map and session data configuration

Spring Session Hazelcast stores sessions in a distributed map. Hazelcast splits map data into partitions and distributes them across members. Backup copies can be stored on other members to continue serving when one member is lost.

When deploying, determine:

- The map name used by or configured for the Spring Session integration.
- Synchronous and asynchronous backup counts matching availability requirements.
- Whether the map's TTL/max idle policy is compatible with the session timeout.
- Memory limits, eviction policy, and session size limits.
- Serialization format and class compatibility across nodes.
- Map access permissions and permitted network segments.

Do not set a map TTL shorter than the session idle timeout if the integration does not actively renew it with the same semantics. If Hazelcast deletes the entry before Spring Session considers the session expired, users lose their sessions early. Conversely, map entries living longer than the session can occupy memory until cleanup runs. Verify how the repository enforces expiration in your current version before setting TTL in MapConfig; avoid TTL settings that compete with the repository's policy.

Conceptual example of MapConfig:

```java
MapConfig sessionMap = new MapConfig("map-name-used-by-session-integration");
sessionMap.setBackupCount(1);
config.addMapConfig(sessionMap);
```

The map name here is a placeholder. Determine the actual map name used by your Spring Session Hazelcast version before applying the configuration. Do not create a similarly named map and assume the repository will use it. A MapConfig that does not match the map name has no effect on session data.

Backup count is the number of data copies on other members according to Hazelcast's policy. In-memory backups help survive single-member failures, but are not equivalent to durable backups or database backups. If the entire cluster loses data or restarts without appropriate persistence, sessions can be lost and users must log in again.

## 8. TTL, max inactive interval, and cleanup

Spring Session determines idle timeout per session. Hazelcast stores entries in a map and has its own expiration/eviction mechanisms. Both expiration layers must be configured compatibly:

1. Spring Session decides whether a session has expired based on maxInactiveInterval.
2. Hazelcast manages map entry lifetime and reclaims data according to map policy.

Do not use LRU eviction as a substitute for session timeout. Eviction under memory pressure can remove valid sessions; users are logged out early before reaching the idle timeout. If enabling eviction, understand the policy and define application behavior when a session is evicted from the map.

For the session map, monitor:

- Number of stored session entries.
- Memory used and counts of evicted/expired entries.
- Size distribution of session attributes.
- Session lifetime and renewal frequency.
- Serialization/deserialization errors.
- Cleanup status and event listeners if the integration provides lifecycle events.

Do not assume an entry is deleted at the exact millisecond TTL reaches 0. Expiration can run asynchronously. When critical business actions are needed upon session expiration, design idempotent listeners and reconciliation mechanisms; do not rely on entry disappearance timing for exactly-once guarantees.

## 9. Serialization and rolling deployment compatibility

Session attributes can be stored as objects. When Hazelcast members or application nodes exchange data, they must understand the serialization format and corresponding classes. If one node writes an object using a new class version while another node still runs old code unable to read it, requests can fail when restoring the session.

Design principles:

- Prefer simple, small, and stable types such as strings, numbers, booleans, controlled enums, and well-defined DTOs.
- Avoid storing ORM entities with lazy proxies, objects attached to a persistence context, Spring beans, request/response objects, or objects holding connections.
- If using Java serialization, understand class compatibility risks and control serialVersionUID; do not treat Java serialization as a durable format across arbitrary upgrades.
- With dedicated Hazelcast serialization, choose a serializer with explicit schema/versioning and apply identical configuration on all members/clients that need to decode it.
- During rolling deployments, ensure old and new versions can read session data written by each other while running concurrently.
- Do not abruptly change class packages, field names, or session attribute formats while old sessions remain active.

A safe strategy is storing only IDs or minimal state in the session while keeping business data in a database. When changing session structure is necessary, support reading both old and new formats during the transition period, then stop writing the old format once all nodes are upgraded.

## 10. Availability, backups, and split-brain

Hazelcast is a distributed system; prepare for member failures, network partitions, rolling restarts, and cluster merges. Backup count can keep partition data available when a primary member is lost, though results depend on backup configuration, replication timing, and failure type.

Decisions to make:

- Minimum number of members for distributing partitions and backups.
- Backup count aligned with acceptable session loss tolerance.
- Policy when the cluster lacks enough members or becomes unreachable.
- Split-brain protection and merge policy based on topology, Hazelcast version, and session requirements.
- Whether persistence or data backup is needed based on the Hazelcast edition/capabilities in use.
- How the application responds when the session store is temporarily unavailable.

Sessions can often tolerate loss during certain outages if users only need to log in again; business data cannot. Never use the session map as the sole store for orders, payments, or data requiring high durability.

When a cluster splits across a network partition into two groups, each group may develop a different view of the data. Upon merge, the merge policy determines how map entry conflicts are resolved. Do not assume session updates automatically merge according to business intent. Test split-brain/merge under supported topologies and pick a policy with clear behavior.

If the cluster is completely unavailable, requests needing to read or write sessions may fail. Do not automatically fall back to a local map on each application instance, because that creates multiple unsynchronized session sources. Define timeouts, appropriate HTTP errors, bounded retries, and a cluster recovery plan.

## 11. Securing the Hazelcast cluster

The session map holds data tied to authenticated sessions. Anyone permitted to read the map can extract session attributes and potentially obtain session IDs depending on the integration. Securing the cluster is equivalent to securing a credential store:

- Open member/client ports only on private networks and restrict access sources.
- Use TLS between clients and members, as well as between members when required.
- Enable client authentication/identity according to Hazelcast version/edition capabilities.
- Enforce least-privilege permissions on the session map; prevent unrelated clients from reading all maps.
- Protect cluster names, credentials, certificates, and secrets using a secret manager.
- Never expose Management Center or administrative endpoints to the public internet.
- Mask session IDs, cookies, and session attributes in logs, tracing, and monitoring tools.
- Keep Hazelcast and Spring Session updated with supported security patches.

Do not treat cluster names or internal IP addresses as authentication mechanisms. Network segmentation must be paired with authentication and TLS.

## 12. Deploying and operating multiple instances

Before going to production, clearly define the topology and lifecycle.

**With embedded:**

- Each application instance starts exactly one Hazelcast member.
- All members share identical cluster names and discovery configurations.
- Allocate sufficient heap for both the application and session partitions/backups.
- Rolling deployments must monitor member join/leave events and partition migrations.
- Prevent development instances from accidentally joining the production cluster.

**With client-server:**

- The Hazelcast cluster is deployed and scaled independently.
- Applications initialize a Hazelcast client, not a member.
- Clients use the exact cluster name and endpoint/service discovery list.
- Configure connection timeouts, retries, TLS, authentication, and graceful shutdown.
- Monitor client counts, connections, request queues, and member load.

In both models:

- All application instances use the same cluster and the same map/session configuration.
- All nodes run compatible versions and identical serialization configurations.
- Cookie name, path, domain, SameSite, and session timeout must be consistent.
- The session map is not unintentionally shared across incompatible application versions without namespace isolation.
- Maintain runbooks for cluster unavailability, member loss, client reconnects, and session loss.

## 13. Testing topology and session behavior

Testing a single local instance does not prove the cluster works properly. Run integration tests with at least two application instances and Hazelcast members/clients matching the intended topology.

Scenarios to cover:

1. Create a session via instance A, capturing the cookie and a test marker.
2. Send that cookie to instance B, confirming B reads the same marker.
3. Update attributes via B, then read them back via A.
4. Log out via A, then call B with the old cookie and confirm the session is no longer valid.
5. Let the session sit idle past the idle timeout and verify expiration.
6. Stop one Hazelcast member and verify whether sessions remain accessible per the backup policy.
7. Restart an application instance in embedded mode and observe member leave/join and partition migration.
8. Restart an application client in client-server mode and confirm the client reconnects to the cluster.
9. Test a rolling deployment with two application versions and compatible session attributes.
10. Test incompatible serialization data in a test environment to verify errors are detected and logs do not leak session IDs.
11. Simulate an unavailable Hazelcast cluster to verify timeouts and application response handling.

Use a dedicated test Hazelcast cluster or a testing solution matching your Hazelcast version. Never share the production cluster for testing. For multi-instance tests, ensure requests genuinely hit two separate processes rather than letting sticky sessions route everything to the same node.

## 14. Common failure diagnostics

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| A creates a session but B cannot read it | Two members/clients joined different clusters; wrong cluster name or discovery | Compare cluster name, member list, discovery, and map name |
| Every app instance has isolated sessions | Each process started a single-member cluster because discovery failed | Check cluster membership and network policies |
| Application fails to start | Hazelcast member/client cannot connect or incompatible annotations/dependencies | Check versions, HazelcastInstance bean, and startup logs |
| Sessions lost on app restart | Embedded cluster lost remaining members/backups or data is non-persistent | Check backup topology and persistence capability |
| Sessions disappear early | Map TTL/eviction is shorter than session timeout | Check MapConfig, eviction, and repository expiration |
| Deserialization errors during rolling deploy | Incompatible classes/serializers across versions | Check session attributes and serializer versions |
| Request latency spikes | Cluster networking, partition migration, member GC, or client retries | Monitor latency, GC, queues, connections, and cluster events |
| Client repeatedly reconnects | Wrong DNS, firewall, TLS, authentication, or cluster endpoints | Check endpoints, certificates, credentials, and timeouts |

When diagnosing, log cluster health, member count, map size, and correlation IDs. Never log session IDs, cookies, or session contents. Avoid manually clearing maps or editing internal entries without assessing the impact on all instances.

## 15. Common design mistakes

- **Starting a member in every application when client-server was intended:** causes applications to join the cluster unintentionally and consume member resources.
- **Disabling multicast but forgetting alternative discovery:** each node can form its own isolated cluster.
- **Using different cluster names across nodes:** clients or members fail to connect to the intended cluster.
- **Configuring zero backups:** losing a member can lose the session partitions it held.
- **Setting map TTL too short:** Hazelcast deletes sessions before Spring Session's idle timeout expires.
- **Enabling eviction without understanding its impact:** valid sessions can still be evicted from the map under memory pressure.
- **Storing incompatible objects:** rolling deployments prevent older nodes from deserializing newer sessions.
- **Treating in-memory backups as durable backups:** a full cluster restart or data loss can still wipe out sessions.
- **Exposing cluster ports publicly:** increases risk of unauthorized access to session data.
- **Testing only a single node:** misses broken discovery or sessions not shared across instances.

## 16. Topology selection and deployment checklist

Before releasing, confirm:

- [ ] Embedded/member or client-server has been chosen based on scaling and operational needs.
- [ ] Spring Session integration and Hazelcast versions are compatible.
- [ ] Each application uses exactly one HazelcastInstance matching the topology.
- [ ] Embedded members have working discovery; client-server has accurate endpoints and cluster names.
- [ ] All nodes use the same cluster name, map name, and session configuration.
- [ ] Map TTL/eviction settings do not conflict with Spring Session's idle timeout.
- [ ] Backup count and persistence policy match acceptable session loss tolerance.
- [ ] Session attributes maintain stable serialization across rolling deployments.
- [ ] TLS, authentication, network segmentation, and map permissions are configured.
- [ ] Two application instances have been tested reading/writing the same session.
- [ ] Member/client restarts, cluster unavailability, and session expiration have been tested.
- [ ] Monitoring is in place for member health, client connections, map size, memory, backups, and serialization errors.

## 17. Self-check questions

You have mastered this lesson if you can answer:

- How does embedded Hazelcast differ from client-server in member placement and resource distribution?
- Why should a client-server application avoid starting a new member inside every JVM?
- What does Spring Session use HazelcastInstance for?
- Why can disabling multicast without configuring alternative discovery create multiple separate clusters?
- How can map TTL and eviction cause sessions to expire prematurely?
- How does backup count differ from durable persistence/backups?
- Why must session attributes remain serialization-compatible during rolling deployments?
- Which scenarios must be tested to prove multiple instances share the same Hazelcast cluster?

Hazelcast can provide a shared session store for Spring Session in both embedded and client-server topologies. Embedded makes starting simple but couples the application lifecycle to the cluster; client-server separates workloads and enables independent scaling, at the cost of operating dedicated Hazelcast infrastructure. Whichever model you choose, configure discovery, map TTL, backups, serialization, and network security properly, and test across multiple instances to ensure sessions are shared and behave predictably during node or cluster failures.
