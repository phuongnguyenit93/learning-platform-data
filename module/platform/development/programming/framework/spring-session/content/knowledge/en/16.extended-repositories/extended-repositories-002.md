# Hazelcast and storing sessions in a distributed data map

Spring Session can store HTTP sessions in Hazelcast so multiple Spring instances share access to a distributed session store. Hazelcast provides the IMap data structure, a distributed key-value map partitioned across cluster members. Each session is identified by a session ID and stored as a map entry; the instance handling a request can look up that entry even if the session was created on a different instance.

This model fits well when the system already uses Hazelcast or needs an in-memory distributed data store. However, because sessions hold authentication and user state, cluster configuration, backups, expiration, serialization, network security, and resilience must all be carefully designed.

## 1. What role does Hazelcast play in Spring Session?

In a Servlet application, Spring Session replaces each servlet container's in-memory HttpSession with a SessionRepository. With Hazelcast, the repository stores session data in a distributed IMap.

A request arriving at instance A can create a session and write the session ID and attributes to the map. A subsequent request may be routed by the load balancer to instance B. Instance B uses the same Hazelcast cluster and repository to read that session.

High-level flow:

~~~mermaid
flowchart TD
    A["Browser sends session ID cookie"] --> B["Spring instance A or B"]
    B --> C["SessionRepositoryFilter"]
    C --> D["HazelcastIndexedSessionRepository"]
    D --> E["Distributed IMap"]
    E --> F["Partition owner and backup member"]
    F --> E
    E --> D
    D --> C
    C --> G["Controller uses HttpSession"]
~~~

Each component has a distinct responsibility:

- SessionRepositoryFilter bridges the Servlet API with Spring Session.
- HazelcastIndexedSessionRepository implements creating, finding, saving, and deleting sessions using Hazelcast.
- HazelcastInstance provides the connection to a member or cluster.
- IMap holds session entries, distributes data, and supports backups according to configuration.
- The Hazelcast cluster handles partitioning, member membership, and data recovery according to the topology.

Hazelcast does not replace cookies. The browser still sends the session ID via a cookie; Hazelcast stores the server-side data. Session IDs should not be stored in localStorage or placed in URLs.

## 2. IMap and how session data is distributed

IMap<K,V> is Hazelcast's distributed map. For a session map, the key is typically the session ID and the value is the session data managed by the repository. Hazelcast divides entries into partitions; each partition has an owner member and may have one or more backup replicas on other members.

When the application reads or writes a key:

1. Hazelcast determines the partition for the key.
2. The request is routed to the member that owns the partition.
3. The member performs the operation on the entry.
4. If backups are configured, changes are replicated to backup members according to Hazelcast's mechanism.

This allows multiple Spring instances to share data without requiring sticky sessions. Sticky routing may still be used for performance reasons, but session correctness should not depend on requests always returning to the same instance.

Do not confuse IMap with ReplicatedMap. IMap partitions and backs up data; ReplicatedMap replicates data differently and is generally not the default choice for session data that can grow rapidly. With Spring Session Hazelcast, use the repository and map structure supported by the integration rather than swapping in another map just because the name sounds similar.

## 3. Integrating Spring Session with Hazelcast

In a Spring Boot Servlet application, add the Spring Session Hazelcast dependency compatible with your Spring Boot/Spring Session version, along with the Hazelcast client or member library appropriate for your deployment model.

Example of configuring a Hazelcast member alongside the application:

~~~java
import com.hazelcast.config.Config;
import com.hazelcast.config.MapConfig;
import com.hazelcast.core.Hazelcast;
import com.hazelcast.core.HazelcastInstance;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.hazelcast.config.annotation.web.http.EnableHazelcastHttpSession;

@Configuration
@EnableHazelcastHttpSession
class HazelcastSessionConfiguration {

    @Bean
    HazelcastInstance hazelcastInstance() {
        Config config = new Config();
        config.setClusterName("shop-session");

        MapConfig sessions = new MapConfig("spring:session:sessions");
        sessions.setBackupCount(1);
        config.addMapConfig(sessions);

        return Hazelcast.newHazelcastInstance(config);
    }
}
~~~

This is an illustrative configuration for an embedded member model. @EnableHazelcastHttpSession enables the Spring Session Hazelcast integration and registers the repository using the corresponding version's API. Default map names, annotation attributes, packages, and how Spring Boot auto-configuration works may vary across releases; check the documentation for the actual dependency. Do not create a second SessionRepository manually if the annotation or auto-configuration already creates one.

In production environments, the application often runs as a Hazelcast client connecting to an independent cluster of members. In that case, the HazelcastInstance bean should be created with client configuration pointing to the managed cluster addresses. Do not let every Spring replica accidentally form its own standalone cluster; if instances use different cluster names, network discovery, or namespaces, they will not share sessions.

## 4. Embedded member or Hazelcast client?

There are two common deployment models:

| Model | How it works | When to consider |
| --- | --- | --- |
| Embedded member | Each Spring application process is also a Hazelcast member in the cluster | Small systems or when you want the application to both handle requests and hold part of the distributed data |
| Hazelcast client | The Spring application connects to an independently running Hazelcast cluster | When you want to decouple application and data grid lifecycles, manage the cluster separately, or deploy multiple client applications |

Embedded members reduce the number of moving parts to operate, but tie Hazelcast heap, CPU, and lifecycle to the web application. When scaling or rolling-restarting Spring replicas, Hazelcast membership also changes and can trigger partition migrations.

Client mode decouples the data grid from the web tier. Applications can restart or scale without directly changing the number of members holding data. In return, you must operate a separate cluster, secure client connections, and monitor an extra network hop.

No single choice fits every system. Compare session volume, read/write load, HA requirements, memory limits, and your team's operational capacity.

## 5. Map configuration and session expiration

Sessions typically have an idle timeout. When a session stays inactive for the configured duration, it is no longer valid. With Hazelcast, expiration can be enforced through Spring Session configuration and the map's TTL/expiration mechanism depending on the integration and version.

Example map configuration with backup and TTL:

~~~java
MapConfig sessions = new MapConfig("spring:session:sessions");
sessions.setBackupCount(1);
sessions.setTimeToLiveSeconds(1800);
config.addMapConfig(sessions);
~~~

Do not treat map TTL and Spring Session's business timeout as automatically identical concepts. Determine how the integration sets entry TTLs, whether it refreshes them when a session is accessed or updated, and whether map-level TTL overrides per-entry expiration.

Configuration principles:

- Spring Session's session timeout must reflect the application's idle timeout policy.
- Map TTL must not be shorter than what would evict valid sessions prematurely.
- If map TTL is longer than the session timeout, the repository must still reject expired sessions and a cleanup mechanism must exist for old entries.
- Test session renewal when requests read or update the session.
- Do not use an infinite TTL for session data without an explicit cleanup policy.

When an annotation, property, or repository API supports configuring timeout, prefer the integration's official configuration. If timeouts are configured simultaneously in annotations, Spring Boot properties, and MapConfig, verify the actual precedence and behavior instead of assuming one value automatically synchronizes with the others.

## 6. Backups and fault tolerance

Because sessions can hold login state, data loss can unexpectedly log users out. IMap supports backing up entries to other members. For example, backupCount=1 requests one synchronous backup per map configuration; Hazelcast also offers asynchronous backup settings and other options depending on the version.

When choosing the backup count, consider:

- One backup helps tolerate the failure of a single member under conditions supported by Hazelcast.
- More backups increase fault tolerance but consume additional memory and network bandwidth.
- Zero backups reduce write overhead but can lose sessions when the member holding a partition leaves the cluster.
- Backups do not replace persistence or periodic backups if recovery from a cluster-wide outage is required.

Backups are stored on other members in the cluster, so members should be distributed across different hosts, zones, or racks to survive infrastructure failures. Placing two members on the same physical machine offers no protection if that machine fails.

Understand the distinction between:

- Member failure: one Hazelcast member stops; partitions can be recovered from backups.
- Network partition: the cluster splits into unreachable groups; behavior depends on split-brain protection and merge policy settings.
- Cluster-wide outage: all members stop; in-cluster backups cannot recover data without persistence or external copies.
- Application instance failure: one web instance stops; sessions can remain available in Hazelcast as long as the cluster is healthy.

Do not treat backupCount=1 as an absolute guarantee that sessions can never be lost. Test real failover scenarios and understand consistency, durability, and split-brain policies for your Hazelcast version.

## 7. Session serialization

Hazelcast must convert map values into a format that can be stored and transmitted across members. The session object and its stored attributes must be compatible with the serialization mechanism used by Hazelcast/Spring Session.

Hazelcast serialization options can include Java serialization, IdentifiedDataSerializable, Portable in older generations, Compact Serialization in newer versions, or custom serializers. API names and compatibility depend on the Hazelcast version.

When using Java serialization, classes in the object graph must implement Serializable and should declare an explicit serialVersionUID. When using custom serializers, every instance must have identical serializer registrations, type identifiers, and compatible configurations.

During a rolling deployment:

1. The old version writes the session object in the old format.
2. The new version reads that session.
3. The new version may update and write the data back.
4. Another request may be routed back to an old replica during the rollout.

Therefore, test both old-reading-new and new-reading-old data if two versions can run concurrently. Changing field names, types, or serializers can render existing data unreadable or change its meaning.

Prefer small, stable DTOs. Avoid storing ORM entities, servlet objects, connections, threads, framework proxies, or large object graphs directly. Do not change serializers while old sessions are still active without a migration, expiration, or namespace transition plan.

## 8. Indexing and finding sessions by principal

Some Spring Session features need to look up sessions by principal name, such as limiting concurrent logins or revoking a user's sessions. The Hazelcast integration may provide an indexed repository supporting principal queries.

If using FindByIndexNameSessionRepository, verify that the Hazelcast repository in your running version implements this interface and understand how it creates and updates indexes. Do not assume every Hazelcast repository has identical indexing capabilities.

When the application manages the principal attribute itself:

- Use a stable, normalized value.
- Do not place access tokens, passwords, or secrets into the index.
- Keep the same normalization logic across all instances.
- Test login, principal changes, logout, and session expiration.
- When changing how indexing works, handle existing sessions indexed under the previous format.

If the application uses Spring Security, confirm whether the default resolver extracts the principal from SecurityContext. Replacing the index resolver without preserving default logic can break user-based session lookup.

## 9. Cluster discovery and network configuration

Hazelcast members must discover each other to join the same cluster. Discovery can rely on TCP/IP, a Kubernetes discovery plugin, cloud discovery, or mechanisms supported by the deployment environment.

Settings that must stay consistent:

- Cluster name.
- Discovery configuration and address list or discovery plugin.
- TLS settings and member/client authentication.
- Hazelcast version and serialization configuration.
- Session map name and MapConfig.
- Partition, backup, and split-brain protection settings.

Never expose multicast or Hazelcast ports to the public internet. Member-to-member and client-to-cluster traffic should stay on a private network, restricted by firewalls/security groups, and encrypted according to infrastructure requirements.

If using Kubernetes, use an appropriate discovery plugin or service discovery. Ensure the service resolves to actual Hazelcast members rather than web pods not running members. Verify readiness, membership, and partition state before sending heavy traffic to the application.

## 10. Protecting session data in Hazelcast

A session ID is sensitive information. Anyone holding a valid session ID may be able to use another user's session. Because Hazelcast stores session data server-side, both network transport and cluster access must be secured.

Measures to consider:

- Use Hazelcast client/member authentication with dedicated accounts per application.
- Restrict access to the session map using least privilege.
- Enable TLS for member-to-member and client-to-cluster traffic where appropriate.
- Prevent unrelated applications from reading or writing the session map.
- Do not log session IDs, cookies, or full session objects.
- Protect backups, persistence stores, and snapshots because they may contain session data.
- Use appropriate HttpOnly, Secure, and SameSite cookies at the browser layer.
- Keep CSRF protection enabled if session cookies authenticate requests.

Do not treat the cluster name as an authentication mechanism. Cluster names only distinguish clusters; they do not replace credentials, network isolation, or TLS.

## 11. Multiple applications and session namespaces

If multiple applications share one Hazelcast cluster, they should not share the same session map by default. Use separate maps or namespaces per application to avoid conflicts in session IDs, TTL settings, and data types.

Examples:

- shop:session:sessions
- admin:session:sessions
- portal:session:sessions

The actual map name must match the repository configuration. Do not try to change the map name simply by creating another IMap if the repository still targets the default map. Check the extension point or properties supported by the integration in your exact version.

Separating maps isolates data and expiration policies, but does not replace Hazelcast authorization. Each application should only have access to the maps it needs. If every client can read every map, separate naming does not establish a real security boundary.

## 12. Integration and failover testing

Testing Hazelcast sessions requires verifying that the repository, cookies, and cluster work together. A test suite should include:

1. Creating a session via an HTTP request on instance A.
2. Capturing the returned cookie and sending the next request to instance B.
3. Confirming B reads the attributes written by A.
4. Updating the session on B and confirming A observes the change afterward.
5. Verifying idle timeout and expiration.
6. Verifying logout invalidates the session.
7. Stopping a member and confirming backup/partition recovery per configuration.
8. Restarting a web instance and confirming the session persists while the Hazelcast cluster remains healthy.
9. Testing serialization across two application versions if performing rolling deployments.
10. Verifying behavior when the cluster loses quorum or experiences a network partition under the chosen policy.

You can use Hazelcast Testcontainers or a dedicated test cluster matching your version. Mocking SessionRepository only tests controller logic; it does not prove partitioning, backups, discovery, serialization, or failover work.

Do not run tests that kill members or induce network partitions on a production cluster. Use a staging environment with a production-like topology and synthetic data.

## 13. Monitoring and operations

Monitor metrics for both Spring Session and Hazelcast:

- Session count and map size.
- Member heap usage, native memory, and garbage collection.
- Partition count, partition migrations, and backup synchronization.
- Member count, cluster state, and client connections.
- Map operation latency, timeouts, retries, and serialization errors.
- Frequency of missing sessions or unexpected user re-authentication.
- Expired entry count and data cleanup rate.
- Network throughput between members and clients.

If a member leaves the cluster, Hazelcast may perform partition migrations. During that time, map latency can increase. Set alert thresholds for cluster state, member count, migration backlog, and memory pressure.

Do not let the session map grow unbounded. Choose appropriate timeouts, reasonable backup counts, monitor entry counts, and configure capacity/eviction as required. Eviction must not be configured arbitrarily: evicting session entries before timeout can log users out unexpectedly. If using eviction, clearly understand the difference between memory-pressure eviction and TTL-based expiration.

## 14. Common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Each instance has its own sessions | Applications are not connected to the same Hazelcast cluster or map | Check cluster name, discovery, endpoints, and map name |
| Sessions disappear after one member restarts | Missing appropriate backups or topology cannot tolerate that failure | Check backup count, member distribution, and persistence |
| Sessions expire prematurely | Map TTL is shorter than Spring Session policy | Align timeouts and test renewal |
| Sessions do not expire as expected | TTL or cleanup is not applied per configuration | Check repository, map config, and entry timestamps |
| Serialization errors after deployment | Versions use incompatible classes or serializers | Align serializers, test with fixtures, and roll out in phases |
| Cannot look up sessions by username | Index resolver or indexed repository is misconfigured | Verify repository capability and principal index |
| Cluster splits into separate groups | Misconfigured discovery, cluster name, or networking | Check membership and split-brain protection |
| Latency spikes during scaling | Partition migration, backups, or network contention | Monitor migrations, heap, network, and map load |

When diagnosing issues, inspect the session cookie first, then confirm which instance handled the request, which map the repository uses, and whether Hazelcast members/clients belong to the same cluster. Do not conclude a session was lost based solely on one instance's logs.

## 15. Deployment checklist

- [ ] Choose embedded member or Hazelcast client based on your operational model.
- [ ] Use a Hazelcast version compatible with the Spring Session integration.
- [ ] Properly configure HazelcastInstance and enable the Hazelcast repository.
- [ ] Standardize cluster name, discovery, map name, and serialization across instances.
- [ ] Configure non-conflicting idle timeout and map TTL settings.
- [ ] Choose backup count and member distribution according to HA requirements.
- [ ] Protect clients/members with authentication, TLS, and network policies.
- [ ] Test create/read/update/delete and cookies across multiple instances.
- [ ] Test member failure, partition migration, and serialization during rolling deployments.
- [ ] Monitor map size, memory, cluster state, latency, and expiration.

Hazelcast enables Spring Session to store sessions in a distributed IMap accessible to multiple application instances. Those benefits are only realized when instances genuinely share the same cluster, map, serializers, and timeout policies. Designing backups, discovery, security, and failover testing determines operational stability; because sessions tie directly to user authentication, never trade away session correctness merely to save memory or write operations.
