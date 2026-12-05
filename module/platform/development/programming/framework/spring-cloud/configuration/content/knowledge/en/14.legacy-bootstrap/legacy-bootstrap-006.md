# Circular Dependencies Between Config Server, Discovery Server, and Applications

In Spring Cloud architectures using the traditional bootstrap mechanism, applications can locate the Config Server through service discovery instead of calling a fixed URL. This is useful when the Config Server address changes or runs multiple instances, but it introduces an additional dependency during startup: the Config Client must contact the Discovery Server before fetching centralized configuration.

If the Discovery Server itself also needs the Config Server to start, while the Config Server needs the Discovery Server to register or discover services, the system can fall into a circular dependency. Neither component has enough information to start first, or one component starts up but cannot become ready.

This lesson analyzes the startup relationship between the Config Server, Discovery Server, and applications in the legacy bootstrap model. You will learn to identify cycle points, distinguish startup dependencies from post-startup service registration, design minimal baseline configurations for infrastructure components, and organize deployment ordering to break cycles intentionally.

After this lesson, you will be able to:

- Describe how the Config Client uses DiscoveryClient to locate the Config Server in the bootstrap context.
- Explain the dependency chain between the Discovery Server, Config Server, and applications.
- Identify circular dependencies when an infrastructure component requires the very service it must help initialize.
- Distinguish local bootstrap configuration from remote business configuration.
- Design startup ordering and readiness checks for the Discovery Server, Config Server, and clients.
- Choose between discovery-first lookup and a static Config Server address for each component.
- Diagnose startup failures, delayed registration, and Config Server lookup misses.

## 1. Three Components and Their Responsibilities

A system typically involves three roles:

**Discovery Server** maintains a registry containing information about registered services, such as service ID, hostname, port, status, and instance metadata. Common examples are Eureka Server or an equivalent registry service.

**Config Server** reads configuration from Git or another backend and serves it over HTTP to Config Clients. It can register itself with the Discovery Server so clients can look it up by a service ID such as <code>configserver</code>.

**Config Client Application** is a Spring Boot service that needs centralized configuration at startup. In discovery-first mode, the client queries the Discovery Server to find the Config Server address before sending the configuration fetch request.

Typical relationship diagram:

~~~mermaid
flowchart TD
    D["Discovery Server"] -->|"Registry / service lookup"| C["Config Server"]
    C -->|"Register service ID configserver"| D
    A["Config Client Application"] -->|"Look up service ID configserver"| D
    A -->|"Fetch application / profile / label"| C
    C --> G["Git or config backend"]
~~~

The arrows between Config Server and Discovery Server in the diagram represent the Config Server registering or interacting with the registry. The arrow from the application to the Discovery Server represents the step of locating the Config Server. Only then does the client call the Config Server to retrieve property sources.

The client's two steps are independent:

1. Locate the server address via discovery.
2. Fetch configuration contents via the Config Client.

If the first step fails, the client cannot send a configuration request to the Config Server yet. If the second step fails, the client has found the server, but the server cannot supply configuration due to Git, authentication, label, or backend errors.

## 2. Discovery-First Lookup in Legacy Bootstrap

In the traditional bootstrap mechanism, Spring Cloud creates a bootstrap context before the main application context. The Config Client can use DiscoveryClient during this stage to locate the Config Server.

Common properties in the client application's <code>bootstrap.yml</code>:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      discovery:
        enabled: true
        service-id: configserver
      fail-fast: true

eureka:
  client:
    service-url:
      defaultZone: http://discovery-server:8761/eureka/
~~~

Meaning:

- <code>spring.application.name</code> is the service name requesting configuration.
- <code>spring.cloud.config.discovery.enabled=true</code> enables discovery-first lookup for the Config Server.
- <code>spring.cloud.config.discovery.service-id</code> is the service ID the client looks up in the registry; a common default is <code>configserver</code>.
- <code>eureka.client.service-url.defaultZone</code> tells the Eureka client the Discovery Server address.
- <code>spring.cloud.config.fail-fast=true</code> tells the bootstrap process to fail if remote configuration cannot be fetched.

The client needs both Config Client and an appropriate discovery client, such as Spring Cloud Config Client together with Eureka Client when using Eureka. The bootstrap context must also be enabled according to the project's Spring Cloud version, typically via the bootstrap starter in versions where it is not enabled by default.

Once DiscoveryClient finds an instance with service ID <code>configserver</code>, Config Client uses that instance's address to call the configuration endpoint. The request is still identified by application, profile, and label, for example:

~~~http
GET /orders-service/prod/release-2026.11
~~~

The Discovery Server only helps locate the Config Server. It does not store property sources and does not replace the Git backend.

### Fixed address vs. discovery-first

If discovery-first is not enabled, the client can use a fixed URL:

~~~yaml
spring:
  cloud:
    config:
      uri: http://config-server:8888
      fail-fast: true
~~~

With a static address, the client does not need to query the Discovery Server to find the Config Server. In return, the Config Server's address or DNS must be known in advance and kept stable.

In discovery-first, the client needs the Discovery Server address first; the Config Server is looked up by service ID. This approach is flexible when instances change, but adds a dependency during the bootstrap phase.

## 3. Startup Dependencies Differ from Runtime Dependencies

Not every relationship between services creates a startup cycle. You must determine whether a component needs another service **before it can start**, or only needs it after the process is already running.

For example:

- The Config Server may need the Discovery Server to register its instance. If the registry is not ready yet, registration may fail or be retried depending on the discovery client and configuration.
- A Config Client using discovery-first needs the registry to answer lookups before it can locate the Config Server.
- The Discovery Server can run independently using local configuration without needing the Config Server.
- The Discovery Server could be designed to fetch configuration from the Config Server. In that case, it has a startup dependency on the Config Server.

Post-startup service registration does not necessarily block a process from starting. Conversely, if bootstrap must call another service to fetch properties required before creating the application context, that is a true startup dependency.

Inspect logs and readiness of each component to identify waiting points. Do not conclude that two services have a circular dependency just by looking at an architecture diagram.

## 4. How Do Circular Dependencies Form?

A cycle typically appears when the Discovery Server and Config Server both need each other during the bootstrap phase.

### Case A: Discovery Server locates Config Server using Discovery Server itself

Suppose the Discovery Server is configured as a Config Client and uses discovery-first:

1. The Discovery Server begins bootstrap.
2. It needs to fetch configuration from the Config Server.
3. To find the Config Server, it calls the Discovery Server.
4. However, the current Discovery Server process has not finished starting and cannot serve the registry yet.
5. Bootstrap cannot complete, so the Discovery Server never becomes ready.
6. The Config Server and other clients cannot reach the Discovery Server either.

This is a clear self-referential cycle: the registry must be running to locate the Config Server, yet the registry needs a lookup to be able to run.

### Case B: Config Server needs Discovery Server to locate a startup configuration source

If the Config Server is configured as a Config Client using discovery-first to find another Config Server for its backend configuration, while the Discovery Server also needs the first Config Server to fetch its configuration, the two components can block each other.

Example:

~~~mermaid
flowchart TD
    D["Discovery Server starts"] -->|"Needs remote configuration"| C["Config Server"]
    C -->|"Needs registry to find dependencies or register before ready"| D
    D --> X["Cannot complete bootstrap"]
    C --> Y["Cannot complete bootstrap"]
~~~

A Config Server should not require the very discovery service it must register with in order to find itself or a configuration source that depends back on it. Separate the Config Server's foundational configuration from the configuration it distributes to applications.

### Case C: Applications start before the infrastructure

An application using discovery-first may start before the Discovery Server and Config Server are ready:

1. The client bootstraps and queries the Discovery Server.
2. The registry has no endpoint yet or no <code>configserver</code> instance registered.
3. The client cannot find the Config Server.
4. With fail-fast, the application halts startup.

This is a deployment ordering or readiness issue, not necessarily a circular dependency between two infrastructure components. If bounded retry is configured, the client can retry while the infrastructure finishes starting.

## 5. Why Does the Bootstrap Context Make Circular Dependencies Harder to Handle?

Bootstrap exists to fetch remote configuration before the main application context is created. Therefore, the properties needed to connect to the Config Server must be available in the bootstrap context or in an early-read configuration source.

A possible dependency chain:

~~~text
Application bootstrap
    -> DiscoveryClient needs Discovery Server address
        -> Discovery Server needs configuration to start
            -> Config Client in Discovery Server needs Config Server
                -> Discovery-first lookup needs Discovery Server
~~~

If every address, credential, and required detail lives in the Config Server, there is no independent root left to start the infrastructure.

A safe design is to establish a **bootstrap root**: a small set of configurations available before calling the Config Server. It typically includes:

- The address of the Discovery Server or root Config Server.
- Port and hostname needed for the process to listen on.
- Minimal registry connection settings.
- Identities and truststores required for connections.
- Git backend configuration and secrets required for the Config Server.
- Options ensuring no dependency on the service that the current process itself is initializing.

The bootstrap root can reside in local <code>application.yml</code>, <code>bootstrap.yml</code>, environment variables, startup arguments, or platform secret mounts. Keep only the values required for infrastructure to self-start; business configuration and shared defaults can still be fetched from the Config Server afterward.

## 6. Breaking the Cycle: Let Discovery Server Start Independently

In systems where the Discovery Server is the root of service discovery, a common deployment pattern is not making the Discovery Server depend on the Config Server during bootstrap.

The Discovery Server can use minimal local configuration:

~~~yaml
# Discovery Server application.yml
server:
  port: 8761

spring:
  application:
    name: discovery-server

eureka:
  client:
    register-with-eureka: false
    fetch-registry: false
    service-url:
      defaultZone: http://localhost:8761/eureka/
~~~

Application class enabling Eureka Server:

~~~java
@SpringBootApplication
@EnableEurekaServer
public class DiscoveryServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(DiscoveryServerApplication.class, args);
    }
}
~~~

For a standalone registry server, it does not need to register itself as a Eureka client or fetch the registry. In a multi-node peer-aware Eureka cluster, peer replication configuration differs; nodes need static or infrastructure-provided peer addresses to form the cluster. Do not apply this standalone configuration mechanically to a multi-node cluster.

After the Discovery Server starts and passes readiness, the Config Server connects and registers with the registry. Applications can then use discovery-first to find the Config Server.

This breaks the cycle by ensuring the Discovery Server does not need to locate the Config Server in order to provide discovery services.

## 7. Baseline Configuration for Config Server

The Config Server must be able to start even when the Discovery Server is not yet ready. Essential details for reading the Git backend should be supplied via local configuration or environment variables.

Example:

~~~yaml
# Config Server application.yml
server:
  port: 8888

spring:
  application:
    name: configserver
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main

eureka:
  client:
    service-url:
      defaultZone: http://discovery-server:8761/eureka/
~~~

Application class enabling Config Server:

~~~java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
~~~

Key points to note:

- <code>spring.application.name: configserver</code> creates the service ID that clients look up by convention.
- Git URI and credentials must be available for the Config Server to read the repository.
- The Discovery Server URL must be supplied statically in the Config Server's baseline configuration.
- The Config Server does not use discovery-first to locate itself.
- If the Discovery Server is not ready yet, define whether registration will retry, wait for readiness, or be coordinated via deployment order.
- The Config Server should expose health/readiness reflecting its ability to read the configuration backend, not merely process liveness.

If the Git repository is private, supply credentials via a secret manager or environment variables on the Config Server process. Do not place tokens inside the configuration Git repository that the Config Server reads.

## 8. Configuring Applications to Use Discovery-First

Once the Discovery Server and Config Server are ready, business applications can use discovery-first lookup in <code>bootstrap.yml</code>:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      discovery:
        enabled: true
        service-id: configserver
      fail-fast: true
      label: release-2026.11

eureka:
  client:
    service-url:
      defaultZone: http://discovery-server:8761/eureka/
~~~

The application needs dependencies compatible with its Spring Cloud version, for example:

~~~groovy
dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-config")
    implementation("org.springframework.cloud:spring-cloud-starter-netflix-eureka-client")
    implementation("org.springframework.cloud:spring-cloud-starter-bootstrap")
}
~~~

This dependency list is just an example for a project using Eureka and legacy bootstrap. Manage versions using a Spring Cloud BOM compatible with the Spring Boot version in use. In older versions, bootstrap may be enabled differently; in newer versions, enable it explicitly if continuing to use the legacy mechanism.

Client startup flow:

1. Read local bootstrap configuration.
2. Initialize DiscoveryClient with the known registry address.
3. Look up service ID <code>configserver</code>.
4. Select a Config Server instance using the version's discovery/load-balancing mechanism.
5. Call the Config Server with application, profile, and label.
6. Load remote property sources.
7. Initialize the main application context and beans.

If discovery lookup fails, check the registry first. If lookup succeeds but the Config Server request fails, check the Config Server, Git backend, and security.

## 9. Safe Deployment Sequence

With the Discovery Server as the root model, deployment can follow this sequence:

~~~mermaid
flowchart TD
    A["1. Start Discovery Server with local configuration"] --> B["2. Check registry health and readiness"]
    B --> C["3. Start Config Server with static bootstrap root"]
    C --> D["4. Verify Config Server can read Git"]
    D --> E["5. Verify Config Server is registered in registry"]
    E --> F["6. Start Config Client application"]
    F --> G["7. Client locates configserver via discovery-first"]
    G --> H["8. Client loads configuration and checks beans"]
~~~

Do not only check that the process is running. Verify each readiness condition:

| Component | Readiness condition to check |
|---|---|
| Discovery Server | HTTP health succeeds, registry endpoint responds, capable of accepting registrations |
| Config Server | Configuration endpoint responds, Git backend can read a test label |
| Config Server registration | Service ID and instance metadata appear in the registry |
| Client application | Finds Config Server instance, fetches the right application/profile/label, and binds required properties |

In container or orchestrator environments, declare startup/readiness probes based on real conditions. A running container does not mean the registry has accepted registrations or the Config Server has successfully cloned/fetched Git.

## 10. What If Discovery Server Also Needs Centralized Configuration?

An organization may want all applications, including the Discovery Server, to pull configuration from Git via the Config Server. In that case, an independent bootstrap source must be established for the Discovery Server.

There are two common approaches.

### Approach A: Discovery Server uses local bootstrap

The Discovery Server reads the values needed to run the registry from local configuration or the deployment environment. After starting, it may receive additional configuration for non-essential features, or be managed as an infrastructure component with its own configuration.

This is the simplest approach with the fewest dependencies. Not every Discovery Server property needs to live in the Config Server. Values that enable the registry to start should belong in the bootstrap root.

### Approach B: Discovery Server uses a static Config Server URI

If the Discovery Server needs centralized configuration, it can call the Config Server using a static URL supplied from bootstrap:

~~~yaml
# Discovery Server bootstrap.yml
spring:
  application:
    name: discovery-server
  cloud:
    config:
      uri: http://config-server:8888
      fail-fast: true
      label: release-2026.11
~~~

Critical condition: the Config Server must start independently without needing the Discovery Server to find itself or obtain essential baseline configuration. The Config Server can be deployed with local configuration, Git URI, and credentials supplied from the environment.

After the Discovery Server starts, the Config Server can register with the registry. Business applications only use discovery-first after the registry is ready and has a Config Server instance.

This replaces the circular dependency with a clearly rooted chain:

~~~text
Config Server (static address, local baseline configuration)
    -> Discovery Server (bootstrap using static URI)
        -> Business application (discovery-first)
~~~

If the Config Server must also fetch its own bootstrap configuration from another Config Server, explicitly identify that root service and its static address. Do not make every Config Server require discovery-first from the registry they are jointly responsible for initializing.

## 11. Role of Fail-Fast, Retry, and Readiness

<code>fail-fast</code> determines whether a client stops starting when remote configuration cannot be fetched. In legacy bootstrap, for example:

~~~yaml
spring:
  cloud:
    config:
      fail-fast: true
~~~

When the Config Server is a mandatory source, fail-fast prevents the application from running with inappropriate default configuration. However, if infrastructure is not ready yet, all clients may fail simultaneously.

Retry can help overcome a brief delay when the Discovery Server has just started or the Config Server has not finished registering yet. Retry should have a bounded attempt count, increasing backoff intervals, and a total duration aligned with the startup budget. It cannot fix a genuine circular dependency: if A always waits for B and B always waits for A, retrying repeatedly only repeats the deadlock.

Readiness should reflect a component's ability to serve traffic:

- Discovery Server is ready when the registry can answer lookups and accept registrations.
- Config Server is ready when it can return configuration from the requested backend.
- Application is ready when mandatory configuration is loaded and core dependencies are initialized.

Liveness only answers whether the process is still alive. Do not use liveness instead of readiness to decide whether dependent clients can start.

## 12. Multiple Instances and Registry Consistency

In multi-instance environments, the following situations can occur:

- Config Server is running but has not finished registering.
- The registry has received the service ID, but the instance is not healthy yet.
- A client sees a stale instance in its cache.
- Config Server replicas have different Git refs or caches.
- Some clients look up the server, but the server returns configuration from a different label.

Check the following:

1. Whether the service ID registered by the Config Server matches the client's <code>spring.cloud.config.discovery.service-id</code>.
2. Whether the hostname/IP and port published by the registry are reachable from the client's network.
3. Whether instance metadata, health status, and zone/region are appropriate.
4. Whether Config Server replicas use the same repository, credentials, encryption key, and label policy.
5. Whether clients cache discovery or retry in a way that delays recognizing new instances.

Do not rely solely on seeing a Config Server instance in the registry UI. Test the lookup from the actual network where the application runs and call the configuration endpoint using the returned instance address.

## 13. Symptom-Based Diagnostics

| Symptom | Area to check first | Diagnostic question |
|---|---|---|
| Discovery Server fails to start | Registry's bootstrap root | Is there a Config Client in bootstrap looking up Config Server through this very registry? |
| Config Server runs but does not appear in registry | Service registration | Are the Eureka URL, network, service name, and credentials correct? |
| Client cannot find service ID configserver | Discovery lookup | Has Config Server registered yet, and does the service ID match? |
| Client finds Config Server but receives 404 | Configuration request | Are application, profile, label, and property sources correct? |
| Client times out before calling Config Server | Discovery Server or network | Is the discovery endpoint reachable from the bootstrap process? |
| Config Server cannot read Git | Git backend | Are the URI, credentials, DNS, TLS, and label valid? |
| Infrastructure starts under manual ordering but fails on concurrent deployment | Orchestration/readiness | Are there undocumented startup dependencies or premature health checks? |
| Some instances start while others fail | Registry/cache/network | Are instance metadata and reachability consistent? |

### Distinguishing three commonly conflated errors

**Cannot reach Discovery Server:** the Config Client cannot yet locate the Config Server. Check the registry address and network.

**Config Server not found in registry:** the Discovery Server is working, but the Config Server has not registered or registered under the wrong service ID. Check the Config Server and registry status.

**Config Server returns a configuration error:** the client reached the server. Check application/profile/label, client authentication, the Git backend, and repository contents.

Properly distinguishing these three errors prevents editing Git when the real issue lies in the registry or startup ordering.

## 14. Workarounds That Do Not Resolve Circular Dependencies

Some changes only mask symptoms:

- Increasing timeouts without removing the relationship where A waits for B and B waits for A.
- Infinite retries causing the process to hang indefinitely without a recovery point.
- Marking all clients as optional, allowing applications to start without mandatory configuration.
- Putting all configuration into the Config Server when the Config Server needs those exact values to start.
- Having the Discovery Server use discovery-first to find the Config Server when it is the root registry.
- Checking only that the process is running without verifying readiness and service registration.
- Using a static Config Server URL in one environment and discovery-first in another without documenting the policy.

The sustainable fix is to identify the root component, give it an independent baseline configuration, and establish a clear ordering for subsequent dependencies.

## 15. Design and Operations Checklist

- [ ] Dependency graph mapped for the bootstrap phase, not just runtime request flows.
- [ ] Discovery Server can start from an independent baseline configuration.
- [ ] Config Server has its Git URI, credentials, port, and security bootstrapped before needing the registry.
- [ ] Config Server does not use discovery-first to locate itself.
- [ ] Config Server registers under the exact service ID clients look up.
- [ ] Clients use discovery-first only after the Discovery Server is ready.
- [ ] Discovery Server address is statically supplied to the bootstrap context.
- [ ] Bootstrap starter and discovery client are verified compatible with the Spring Cloud version.
- [ ] Fail-fast and retry are bounded and aligned with the startup budget.
- [ ] Readiness checks verify actual lookup, registration, and configuration reading capability.
- [ ] Multiple Config Server replicas share consistent repository, label, and security configuration.
- [ ] Optional or fallback settings are not used to hide missing mandatory configuration.
- [ ] Cold starts, individual component restarts, and concurrent deployments have been tested.
- [ ] Logs include request ID, service ID, and per-step status without exposing credentials.

Circular dependencies between the Config Server, Discovery Server, and applications typically arise when every component requires configuration or discovery from a service that cannot start without itself. In legacy bootstrap, keep an independent bootstrap root for infrastructure components, start the registry before clients need discovery-first, and allow the Config Server to run with a known address and backend configuration. When startup dependencies, readiness, and deployment order are clearly defined, applications can locate the Config Server through the registry without trapping the infrastructure in a mutual wait loop.
