# Keycloak Server, Database, and Caching Layer

A Keycloak system typically consists of three cooperating components: the Keycloak server handling identity logic and login protocols, the database storing persistent state, and the caching layer reducing latency and supporting coordination across nodes. Understanding the boundaries of these three components helps design high-availability deployments, analyze login incidents, and avoid assuming that simply adding more servers makes the system resilient to every failure.

This lesson focuses on shared identity management architecture across multiple application types. The principles apply to web applications, mobile applications, APIs, and identity federation systems regardless of the application's language or framework.

## 1. Overall Model

```mermaid
flowchart TB
    Browser[Browser or mobile app]
    API[Business applications and APIs]
    LB[Reverse proxy / Load balancer]
    KC1[Keycloak node A]
    KC2[Keycloak node B]
    DB[(Shared database)]
    IDP[LDAP / Active Directory / Identity Provider]
    Browser -->|HTTPS: login, logout| LB
    API -->|HTTPS: token, introspection, or admin| LB
    LB --> KC1
    LB --> KC2
    KC1 <-->|Cluster communication and cache| KC2
    KC1 --> DB
    KC2 --> DB
    KC1 --> IDP
    KC2 --> IDP
```

In this model:

- The reverse proxy or load balancer provides the public entry point and distributes requests to healthy nodes.
- Each Keycloak node can serve multiple realms and clients; a realm does not inherently correspond to a separate process or a separate database.
- Nodes belonging to the same deployment use the same persistent data and a cluster coordination mechanism appropriate to the deployment configuration.
- Data that must survive restarts must be stored in a persistent component, typically the database; do not infer that all state is persistent merely because there are multiple nodes.
- LDAP or an external identity provider introduces additional dependencies in flows that use identity federation. Caching does not automatically eliminate this dependency.

The diagram shows a cluster within a single deployment scope. Multi-datacenter designs introduce additional requirements around latency, state synchronization, database behavior, and recovery; they cannot be directly extrapolated simply by connecting nodes over a wide area network.

## 2. What Is the Keycloak Server Responsible For?

The Keycloak server is the component that executes identity management business logic. The server receives HTTP requests, identifies the realm and client, runs the authentication flow, evaluates policies, and generates responses according to the corresponding protocol.

### 2.1. Main Functional Groups

| Functional group | Examples | State dependencies |
| --- | --- | --- |
| User authentication | Password, MFA, identity provider federation | Users, credentials, authentication flow, in-progress login sessions |
| Token issuance and SSO | Authorization endpoint, token endpoint, login across clients | Clients, user sessions, client sessions, signing keys, policies |
| Identity administration | Creating users, assigning roles, managing groups, realm configuration | Configuration and persistent data in the database |
| Session management | Listing sessions, terminating sessions, handling refresh tokens | Session state according to the configured storage mode |
| Identity federation | Querying LDAP, redirecting to an identity provider | Local configuration and availability of external systems |

Not every request entering Keycloak generates the same database query profile. One request may rely heavily on cached data; another may require writing transactions, checking an external identity source, or processing session state.

### 2.2. Separating Authentication from Business Logic

Keycloak typically issues identity assertions for applications to consume. Applications and APIs remain responsible for enforcing access policies on business resources according to their own design.

For example, Keycloak authenticates an employee and issues a token containing the `invoice-reader` role. The invoice API validates the token and then determines which invoices that employee is allowed to read. Having a role in Keycloak does not automatically create department-based data filtering inside the API.

With locally verified JWT access tokens, an API can validate the signature, issuer, audience, and expiration without calling Keycloak on every request. This reduces the real-time dependency of the API on the Keycloak cluster. Conversely, flows for obtaining new tokens, refreshing tokens, or performing introspection still require communicating with Keycloak.

## 3. The Database as the Persistent Storage Foundation

The database holds data that nodes must share and preserve across restarts. In a typical cluster, you do not deploy each node with an independent database and expect the cache to merge them into a consistent system.

### 3.1. Data Commonly Stored

Persistent data groups include:

- Realms, clients, protocol configurations, redirect URIs, and related policies.
- Local users, user attributes, groups, roles, and permission assignments.
- User credentials managed by Keycloak. Passwords are processed according to password hashing policies; this database should not be described as containing only low-sensitivity configuration data.
- Federation configurations and links to identity providers.
- Authentication flow configurations, session policies, and other realm components.
- Other session types, events, or state that the active version and configuration choose to persist.

Key and secret material may reside in the database or in an external store depending on the provider type and configuration. Therefore, data inventories and recovery plans must account for key stores, secrets, and deployment configurations outside the database as well.

### 3.2. Federated User Data Does Not Necessarily Reside Entirely in the Database

When using LDAP or an external user source, Keycloak may store links and a subset of local data, while the external source remains authoritative for certain attributes or credentials. Exact behavior depends on import mode, mappers, and provider configuration.

Therefore, the statement "the Keycloak database is the canonical data source" must be scoped: the database is the persistent foundation for data managed by the Keycloak deployment, and does not automatically replace every federated identity source.

### 3.3. Transactions and Connection Pools

Operations that modify data require appropriate database transactions. When an administrator updates a group or client configuration, the success of the operation depends not only on Keycloak CPU, but also on the ability to acquire a connection and execute the transaction.

Each node typically maintains a connection pool. Connection limits must be calculated for the entire cluster:

```text
Total pool limits across Keycloak nodes
+ Connections reserved for operations and other components
+ Headroom for node replacement or scaling additional replicas
<= Safe connection capacity of the database
```

For example, six nodes with a maximum pool of 40 connections can generate up to 240 connections from Keycloak. This is a configured limit to budget for, not a guarantee that the database constantly receives 240 simultaneously executing queries. If the database can only sustain a lower level, adding replicas can make the situation worse.

A pool that is too small causes requests to wait for connections; a pool that is too large can cause resource contention on the database. Tuning should be based on active executing queries, pool wait times, transaction latency, and database capacity.

## 4. What Problems Does the Caching Layer Solve?

The cache holds data requiring fast access along with appropriate coordination mechanisms across nodes. Keycloak uses Infinispan-based caching technology in its architecture; supported cache types, session storage locations, and topologies must be verified against the deployed version.

Caching does not have a single meaning. There are caches holding copies of configuration stored in the database, caches supporting session management, and mechanisms for propagating invalidation messages across nodes. Do not lump everything into a single "shared Redis" or assume you can swap the caching technology for another product by default.

### 4.1. Data Categories to Distinguish

| Category | Architectural role | Impact of losing cache contents |
| --- | --- | --- |
| Cached realm, client, and user data | Reduces reads against the persistent or federated source | May need to reload; depends on source availability and cache policy |
| Authentication sessions | Stores state of an in-progress login process | In-progress login flows may have to restart |
| User sessions and client sessions | Supports SSO, refresh, and session administration | Behavior depends on whether sessions are stored persistently or in memory |
| Coordination and invalidation messages | Notifies other nodes that data changed so stale copies are evicted | If communication fails, stale cached data or processing disruptions may occur |
| Protection state and other transient state | Supports functions such as login protection or flow processing | Must be evaluated per function; not all transient data can be treated as unimportant |

This table describes roles, not a list of cache names or a guarantee of default configurations across all versions.

### 4.2. Cache Hit and Cache Miss

A configuration read can proceed as follows:

1. The node receives a request and determines the required data.
2. The node checks for a copy currently in the cache.
3. If a valid copy exists, the node uses that data.
4. If not, the node reads from the appropriate source, such as the database or a provider.
5. The data is placed into the cache according to the applicable policy and then serves the request.

A cache hit reduces latency, but it does not guarantee that the entire login flow avoids the database. A request may read configuration from the cache and still write a session or execute another transaction.

### 4.3. Local Cache and Distributed Cache

A local cache keeps data within a single node. When underlying data changes, other nodes must receive a signal to evict or update copies that are no longer valid.

A distributed cache partitions storage responsibility across cluster members and may maintain replicas according to configuration. Not every node has to hold all data. Therefore, the node receiving an HTTP request may need to communicate with another node to handle the associated state.

Replication count, node-loss tolerance, and network cost are interrelated. Increasing replicas can improve fault tolerance, but it also increases resource usage and synchronization traffic. Do not choose a number arbitrarily just by looking at the service replica count.

## 5. How Does a Login Flow Traverse the Three Components?

Suppose an employee portal uses the OpenID Connect Authorization Code Flow, with PKCE for client types that require it. The user initiates login and may also need to enter an MFA code.

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Application
    participant L as Load balancer
    participant K as Keycloak node
    participant C as Cache / cluster layer
    participant D as Database or identity source
    U->>A: Access feature requiring login
    A-->>U: Redirect to authorization endpoint
    U->>L: Send login request
    L->>K: Select healthy node
    K->>C: Read configuration and login state
    opt Data missing or transaction required
        K->>D: Read data / verify via provider / write state
        D-->>K: Result
    end
    K-->>U: Prompt authentication per flow
    U->>L: Complete authentication step
    L->>K: Forward request
    K->>C: Access or update session state
    K-->>U: Redirect back to application with authorization code
    U->>A: Access redirect URI
    A->>L: Exchange code for tokens per client type
    L->>K: Token request
    K-->>A: Token response
```

This is a high-level diagram and does not show every database write, MFA interaction, or client authentication step. For public applications such as mobile or browser apps, the token request may be sent directly by the application itself rather than a backend.

Key takeaways:

- The login process consists of multiple HTTP requests. Consecutive requests do not necessarily land on the same node.
- In-progress login state must be handleable according to the designed cache topology.
- Token issuance and token refresh can generate write load as well as read load.
- Once an access token is obtained, an API performing local JWT verification usually does not need to repeat this entire flow.

With SAML, the messages and endpoints differ from OIDC, but the server still needs to read client configuration, authenticate the user, and handle session state. The principle of separating the server, persistent storage, and transient state remains useful.

## 6. Consistency: Saved Changes Do Not Automatically Update Every Token

Suppose an administrator removes the `report-exporter` role from a user. Three layers must be distinguished:

1. **Persistent data:** the role relationship has been successfully updated in the database.
2. **Cache copies:** nodes must evict stale data through the caching and invalidation mechanism.
3. **Issued assertions:** access tokens issued before the change may still contain the old role until expiration, unless the system has an appropriate checking and revocation enforcement mechanism.

Even when the cache is consistent, an API that only verifies JWTs locally does not automatically know that a role in the database was just removed. This is the difference between updating identity state and controlling the validity of already-issued tokens.

Therefore, when designing permission revocation windows, you must combine token lifetimes, session handling, refresh policies, and how the API checks permissions. Simply clearing the cache is not a mechanism for revoking all access tokens.

Do not update database tables directly to manage users or clients. Doing so can bypass business validation, data relationships, and invalidation mechanisms. Use the supported admin console or Admin REST API to modify state.

## 7. Multiple Nodes and High Availability

### 7.1. Conditions for a Stable Serving Cluster

A multi-node deployment requires at least the following elements:

- The load balancer routes requests only to ready nodes.
- Nodes have compatible configurations, share the same database, and share the same deployment identity.
- Member discovery and cluster communication work in the actual network environment.
- The database is fault-tolerant and has a verified recovery procedure.
- Sufficient spare capacity exists for remaining nodes to absorb load if one node is lost.
- Hostname, HTTPS, and proxy configurations are consistent so redirect URIs, issuer, and cookies work properly.

A three-node cluster in front of a single database still has a single point of failure at the data tier. Conversely, a database with replicas coupled with blocked cluster networking can still cause session handling failures.

### 7.2. Sticky Sessions Help, but Do Not Replace Fault Tolerance

Sticky sessions help consecutive requests from a browser prefer the same node. In an appropriate topology, this can reduce cross-network cache lookups and improve performance.

However, the load balancer still must route traffic to another healthy node when the original node is lost. If required state does not exist somewhere reachable after the failure, sticky sessions cannot save that flow. You must know precisely which session types are persisted and which state exists only transiently.

### 7.3. Persistent Sessions and In-Memory Sessions

Session survival depends on the storage mode, not just the node count:

- When a session type is stored persistently and can be recovered, losing a cache copy does not mean that session has been permanently deleted.
- For state held only in memory, losing all corresponding replicas can lose that state.
- An active authentication session may have a different lifecycle and preservation model than a completed user session.

Do not assume "as long as the database is up, every open login screen can continue," nor assume "restarting the cluster will always log everyone out." You must check the version, configuration, and each session type.

### 7.4. Restarts and Upgrades

When a new node starts, its cache may be cold and joining the cluster takes time. Opening traffic too early can increase errors or cause a spike in database load.

Upgrades may also involve database schemas and compatibility across nodes. Do not assume any pair of versions can run together during a rolling update. Procedures must follow supported upgrade paths and have compatible backup and recovery plans.

## 8. Diagnosing by Component Boundaries

| Symptom | Hypotheses to check | Useful evidence |
| --- | --- | --- |
| Login is slow across all nodes | Slow database, exhausted pool, slow external provider | Query latency, pool wait time, LDAP/IdP latency |
| Errors spike on only one node | Node resources, DB connectivity, configuration, or cluster link of that node | Per-node error rate, logs, cluster membership state, resources |
| Switching nodes mid-flow fails login | Authentication session state or cache communication not working properly | Session-not-found errors, topology, cluster communication errors |
| High database load after restart | Cold cache, many sessions or configs needing reload | Cache misses, query rate, latency during warm-up |
| Adding nodes decreases performance | Total pool too large, DB bottleneck, or increased cache communication overhead | Connection count, database load, network traffic, cache latency |
| Role removed but API still allows access | Old access token or API permission-checking mechanism | Token issuance/expiration times, claims, verification method |
| New logins fail but some APIs still work | Keycloak or a dependency is failing; APIs still have valid tokens | Token endpoint, token expiration, API validation type |

Do not conclude "cache failure" solely from unstable logins. Correlate timestamps, nodes, realms, flows, and related dependencies. When collecting logs, avoid recording passwords, OTP codes, authorization codes, or full tokens in logs.

A minimal observability baseline should answer:

- Which endpoint and which node are experiencing request errors?
- Are wait times occurring in HTTP, database connections, queries, or external providers?
- Has cluster membership changed abnormally?
- Did a restart, scaling event, or configuration change coincide with the timing?
- Are cache miss rates and source read latencies rising together?

Specific metrics and metric names depend on the version. Understand what is being measured before setting alert thresholds.

## 9. Securing Each Layer

The three components form a trust chain and all hold sensitive data.

### Keycloak Server and Access Edge

Use HTTPS for connections requiring protection, configure hostnames accurately, and trust forwarded headers only from valid proxies. Restrict administrative access using controls appropriate to the organization. Admin accounts and service accounts must have permissions scoped to actual need.

### Database

Allow database connections only from required network sources. Protect connection credentials using secrets management and appropriate access controls. The database account must meet operational and upgrade requirements but must not be arbitrarily shared with other applications.

Protect backups like production data. Backups contain identity data, configurations, and sensitive records; containing password hashes does not make them public data.

### Cache and Cluster Network

The cache can hold active identities and authentication state. Cluster communication must be restricted to authorized networks and secured according to the supported topology. Do not expose cluster ports to public networks or unrelated workloads.

Do not treat realm boundaries as physical isolation boundaries for CPU, memory, or database capacity. A realm experiencing abnormal load can impact other realms in the same deployment. When stronger resource isolation or operational separation is needed, evaluate separate deployments in addition to separate realms.

## 10. Design Example: Enterprise Employee Portal

An enterprise has 8,000 employees, with peak traffic at the start of the workday. The system uses one internal realm and multiple clients for the employee portal, reporting system, and mobile application. Users are federated with the enterprise identity source.

An initial design might consist of three Keycloak nodes behind a load balancer, a database with failover redundancy, and cluster connections restricted to an internal network. This node count is only an example; actual capacity must be measured under load representative of the system.

Key decisions include:

1. **Size load by business flow.** Measure logins with MFA, token refreshes, administrative access, and concentrated login bursts; do not measure only an endpoint returning static data.
2. **Budget for node loss.** The remaining two nodes must handle committed load if one node stops operating.
3. **Budget the database.** Calculate total pools, transaction latency, and recovery behavior after failover.
4. **Verify the identity source.** External LDAP or IdP must have sufficient capacity and an appropriate outage policy.
5. **Define session behavior.** Document which session types are persisted, how far they recover, and which flows require users to restart.
6. **Define permission revocation windows.** Choose token lifetimes and API enforcement methods that satisfy organizational requirements.

A valuable drill scenario is: while users are logging in and others are refreshing tokens, stop one node; inspect success rate, recovery time, in-flight flow errors, and increased load on the database. Then rehearse database failover separately to distinguish application-tier resilience from data-tier resilience.

## 11. Misconceptions to Avoid

**"Keycloak is a stateless application, so caching can be ignored."** Each process can be replaced, yet the system still must manage identity state, login flows, and sessions. Node replaceability depends on the storage and state coordination architecture.

**"The cache holds copies, so clearing everything is always safe."** Some caches support critical transient state. Even when data can be reloaded, mass eviction can generate heavy load and disrupt active flows.

**"Three replicas equal complete HA."** Replicas do not automatically solve failures in the database, external IdP, load balancer, or cluster network.

**"Increasing cache memory will solve all performance issues."** Bottlenecks can come from database writes, connection pools, identity sources, authentication CPU processing, or networking. Gather evidence before tuning resources.

**"Updating the database or cache is enough to change the validity of every token."** Issued tokens have their own lifecycle and validation mechanisms. You must consider how applications consume tokens.

## 12. Architecture Self-Check

Before finalizing a design, operators should be able to answer the following questions:

- When a node is lost, which data can be retrieved from other nodes, which comes from the database, and which can be lost?
- When the database is interrupted, which flows strictly require the database and which operations can continue only under specific conditions?
- What is the maximum total number of database connections during scaling and node replacement?
- How does the cluster discover members, and which network allows nodes to communicate?
- When a role changes, what evidence confirms the change has taken effect in the database, cache, and APIs?
- Does the backup plan include the database, secrets, configurations, and any required external key stores?
- After recovery, what behavior will users and applications observe for existing sessions and issued tokens?

Knowing these answers helps drive configuration choices from real requirements: the Keycloak server executes business logic, the database holds persistent state, and the cache supports fast access and state coordination. System availability depends on how all three layers operate alongside related network components and identity sources.
