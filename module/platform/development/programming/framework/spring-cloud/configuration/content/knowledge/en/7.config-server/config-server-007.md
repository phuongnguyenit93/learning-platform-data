# Evaluating the Scope of Embedding Config Server in Another Application

## 1. What Is an Embedded Config Server?

Spring Cloud Config Server can run as a standalone Spring Boot application or be enabled inside an existing Spring Boot application. In the second model, the host application adds the Config Server dependency and places `@EnableConfigServer` on its main configuration class. The configuration-serving endpoints then run in the same process and HTTP server alongside the host application's existing APIs.

For example, a `platform-admin` application providing internal admin APIs could simultaneously serve configuration for `order-service`, `payment-service`, and `inventory-service`. Config Server still reads the Git backend and returns an `Environment` by application, profile, and label. The difference lies in deployment: Config Server functionality shares its lifecycle, resources, network, and security with the host application.

Embedding Config Server does not mean client applications receive configuration automatically. Clients still must be configured to call the host application's endpoints, and the host must be ready to serve those requests.

## 2. Two Deployment Models

### Standalone Config Server

```mermaid
flowchart LR
    G[(Git config repository)] --> S[Dedicated Config Server]
    S --> O[order-service]
    S --> P[payment-service]
    S --> I[inventory-service]
```

Config Server has its own process, deployment, resources, and security policy. Business services call it over the network.

### Config Server Embedded in a Host Application

```mermaid
flowchart LR
    G[(Git config repository)] --> H[platform-admin<br/>Business APIs + Config Server]
    H --> O[order-service]
    H --> P[payment-service]
    H --> I[inventory-service]
```

The host application handles its own business logic while also exposing Config Server endpoints. Clients call the same host address, using Config Server endpoint paths by application/profile/label.

Both models can use Git backends, profiles, labels, authentication, and Spring Cloud Bus. The choice should be based on availability requirements, access scope, client scale, ownership, and deployment lifecycle.

## 3. Enabling Config Server in an Existing Spring Boot Application

The host application needs the `spring-cloud-config-server` dependency. Spring Boot and Spring Cloud dependencies must use compatible versions according to the release train; manage versions with the Spring Cloud BOM.

Suppose the existing application has the following main class:

```java
@SpringBootApplication
public class PlatformAdminApplication {
    public static void main(String[] args) {
        SpringApplication.run(PlatformAdminApplication.class, args);
    }
}
```

To enable Config Server, add `@EnableConfigServer`:

```java
@SpringBootApplication
@EnableConfigServer
public class PlatformAdminApplication {
    public static void main(String[] args) {
        SpringApplication.run(PlatformAdminApplication.class, args);
    }
}
```

After startup, the host application continues serving its existing business controllers while also exposing Config Server endpoints. Example runtime configuration for the host:

```yaml
server:
  port: 8080

spring:
  application:
    name: platform-admin
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          search-paths:
            - '{application}'
            - common
          clone-on-start: true

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

In this example, `server.port` is the shared port for `platform-admin`'s HTTP server, covering both business APIs and Config Server endpoints. `spring.cloud.config.server.git.*` is the runtime configuration telling the host how to read the repository. The Git files the host serves to clients must be organized by application/profile; they do not automatically become `platform-admin`'s own runtime configuration.

A client can point to the host like this:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:${CONFIG_SERVER_URI}"
```

In the deployment environment, `CONFIG_SERVER_URI` points to `platform-admin`'s address, such as `https://platform-admin.internal`. The client calls the endpoint by application/profile/label to retrieve configuration.

## 4. When Is Embedding Config Server Reasonable?

The embedded model can fit in the following situations:

- **Learning or experimentation environments**: reduces the number of applications to launch, helping learners focus on the Git backend, endpoints, and Config Clients.
- **Small-scale internal admin tools**: the host is already a platform administration app, only a small group of services fetch configuration, and the same team owns operations.
- **Transition phases**: an existing application temporarily provides Config Server while the organization gradually extracts an independent configuration service.
- **Small systems with matching availability requirements**: the host and Config Server functionality share the same deployment schedule, network zone, owners, and can accept a shared failure domain.

In these cases, sharing a single process can reduce deployment overhead, service addresses, and operational work. In return, the development team must accept that host failures or maintenance windows can interrupt clients' ability to fetch configuration.

## 5. When Should You Use a Standalone Config Server?

Prefer a dedicated deployment when Config Server is critical shared infrastructure or has operational requirements distinct from the host application.

| Condition | Reason to Separate |
|---|---|
| Multiple services and multiple teams depend on it | Resources, access permissions, and maintenance windows can be managed according to its infrastructure role. |
| Config Server needs higher availability than the host | Host incidents or deployments do not disrupt the shared configuration endpoint. |
| Host experiences volatile business traffic | Business API load does not contend for resources with configuration fetch requests. |
| Configuration contains sensitive data or spans multiple trust domains | Easier to establish dedicated networking, identity, authorization, and auditing. |
| Host frequently deploys or scales based on business demand | Changes in host instance count and release schedule do not directly affect the configuration layer. |
| Independent scaling or maintenance is needed | Spring Cloud Config, the Git backend, and caching policies can be upgraded independently. |

A shared Config Server is typically an infrastructure component with wide impact. Separating it lets the organization control changes and incidents within the configuration service's own scope.

## 6. Constraints of Sharing a Process and HTTP Server

When Config Server is embedded, the following are shared with the host application:

- **Process lifecycle**: when the host starts, Config Server starts; when the host stops or crashes, configuration endpoints stop serving.
- **Port and servlet context**: business APIs and Config Server endpoints share the same HTTP server, port, and context path configuration. Avoid route collisions and control public/internal paths explicitly.
- **Resources**: CPU, heap, thread pools, connection pools, and network limits are shared. A traffic spike on the host API can affect Config Server response times.
- **Dependencies and upgrades**: Spring Cloud Config dependencies can affect the dependency graph, auto-configuration, and compatibility of the entire host application.
- **Security chain**: the host's authentication and authorization rules must properly cover Config Server endpoints. Do not let adding configuration endpoints accidentally widen the attack surface.
- **Release schedule**: changes to the host's source code or runtime configuration may force redeploying Config Server functionality as well.

For example, if `platform-admin` experiences a surge in API traffic, configuration requests from `order-service` and `payment-service` may end up waiting on threads or resources consumed by the admin API. You can increase resources or isolate pools by design, but once isolation requirements grow complex, deploying a dedicated Config Server is usually easier to operate.

Note on management ports: setting `management.server.port` can separate Actuator endpoints onto a different port, but it does not automatically move Config Server endpoints to that port. Config Server endpoints remain on the host application's HTTP server unless a separate proxy or routing architecture is used.

## 7. Impact on Scaling and Availability

If the host application runs multiple instances behind a load balancer, every instance is also a Config Server instance. Ensure all instances share equivalent backend configuration and have reliable access to Git.

Key aspects to evaluate:

1. **Git load**: instances may clone or fetch the repository depending on the backend mechanism. Account for request volume, local caching, and behavior when Git is slow or unreachable.
2. **Consistency**: if instances hold different clones/caches while the repository changes, verify which revision they return. Using fixed labels and observing revisions reduces ambiguity.
3. **Readiness**: the host may be able to serve business APIs while failing to read Git. Decide whether overall host readiness should depend on the configuration backend, based on whether clients can continue operating with cached data.
4. **Rolling deployments**: when upgrading multiple host instances, ensure clients do not receive unexpected differing responses during rollout.
5. **Fault tolerance**: if the host is the sole configuration provider, ensure multiple instances, load balancing, health checks, and a recovery plan are in place.

Embedding does not inherently prevent scaling. However, scaling the host for business traffic also scales Config Server, even though the two workloads may have very different demands. Conversely, scaling the host down at night reduces Config Server instance count as well.

## 8. Security When Config Server Shares a Host Application

Config Server endpoints can return many internal properties. If the repository contains decrypted values, any caller with read access can obtain those values. Protecting the endpoints is therefore mandatory.

When embedding, review:

- **Authentication and authorization**: only authorized client identities may call the endpoints; if clients have different scopes, enforce server-side authorization by application/profile.
- **HTTPS and internal networking**: restrict endpoints to the service network or via a gateway with proper policies; do not expose them publicly just because the host already has public APIs.
- **Security filter chain**: inspect matchers and filter ordering in the host application. A rule written for business APIs could accidentally block Config Clients or leave configuration endpoints too open.
- **Actuator**: expose only necessary endpoints. Endpoints such as `env`, `configprops`, and diagnostic details can leak sensitive values.
- **Git credentials**: the service account used by the host to read Git should have least-privilege access and be supplied from a secret manager or deployment environment.
- **Encryption keys**: Spring Cloud Config decryption keys must be stored and provisioned independently; never place them in the repository distributed by the host.
- **Auditing**: record identity, timestamp, and requested application/profile/label at sufficient detail for investigation without logging full sensitive configuration values.

If the host serves both external user APIs and internal service configuration endpoints, separate access domains using network boundaries, gateways, or appropriate policies. Simply choosing an obscure URL is not a security control.

## 9. Avoiding Circular Bootstrap Dependencies

An embedded Config Server in a host can serve configuration to other applications. However, if the host itself declares a Config Client to fetch configuration from the very Config Server endpoint it provides, a circular dependency arises.

During startup, Config Data is loaded before the application opens its HTTP server and makes Config Server endpoints ready. The host cannot call its own endpoint to obtain configuration needed for that startup phase.

If the host needs remote configuration, you can use an independent upstream Config Server. In that setup, the host acts as a Config Client of the upstream server while serving as a Config Server for downstream clients. Independent bootstrap settings—such as the upstream address, application name, profile, and credentials—are required so the host can connect before its downstream endpoints become active.

Example diagram:

```mermaid
flowchart LR
    U[Upstream Config Server] --> H[Host application<br/>Config Client + Config Server]
    G[(Git repository for downstream)] --> H
    H --> C1[Downstream client A]
    H --> C2[Downstream client B]
```

This is an intentional dual-role pattern. It differs from the host calling its own URL in `spring.config.import`. If there is no upstream server or independent bootstrap source, supply the host's startup configuration through deployment files, environment variables, or a secret manager.

## 10. Organizing Repositories and Runtime Configuration

When embedding Config Server, you still must separate the host's own runtime configuration from the configuration the host serves to clients.

| Location | Examples | Purpose |
|---|---|---|
| Host runtime configuration | `server.port`, `spring.cloud.config.server.git.uri`, credentials, TLS | Controls the host application and embedded Config Server. |
| Downstream Git repository | `application.yml`, `order-service-prod.yml` | Provides property sources for Config Clients. |
| Host bootstrap if acting as an upstream client | `spring.config.import`, application name, profile, upstream credentials | Allows the host to fetch initial configuration from upstream. |

Do not place Git URIs, Git credentials, encryption keys, or the host's endpoint authentication details into shared configuration files readable by all clients. The downstream repository should contain only the configuration needed by consuming applications.

Choose a repository structure suited to the number of services. You can use flat files, `{application}` and `common` directories, or multiple repositories matched by pattern. `search-paths` assists file lookup but does not replace authorization. If multiple teams or tenants exist, separate repositories or enforce authorization by client identity.

## 11. Decision Checklist

Before embedding Config Server into an existing application, answer these questions:

| Question | If Yes | Assessment Guidance |
|---|---|---|
| Is the host already an internal administrative service? | Shared users and operators | May fit the embedded model. |
| Do only a small number of clients depend on it? | Small blast radius | Embedded model can be simple and cost-effective. |
| Do the host and Config Server share availability requirements? | Similar maintenance windows and downtime tolerance | Sharing a lifecycle may be acceptable. |
| Does the host scale or deploy frequently and independently? | Volatile load and release cadence | Consider separating for operational isolation. |
| Is Config Server a critical dependency for many systems? | Multiple teams not owning the host | Prefer a dedicated Config Server service. |
| Does the host expose public APIs or span another trust domain? | Configuration endpoints require strict protection | Isolate networks, gateways, or deploy separately. |
| Does the host need to fetch configuration from the endpoint it serves? | Risk of bootstrap cycle | Design an independent upstream or another bootstrap source. |

Do not decide based solely on how easy it is to add `@EnableConfigServer`. Compare failure domains, access control, traffic patterns, release lifecycles, and operational responsibilities of both functions.

## 12. Roadmap for Extracting an Embedded Config Server into a Standalone Service

If the initial embedded model no longer meets requirements, you can extract it incrementally:

1. **Create a standalone Config Server application**: move the dependency, `@EnableConfigServer`, and Git backend configuration to the new application.
2. **Keep the repository and endpoint conventions unchanged**: ensure application/profile/label still map to the same files and revisions.
3. **Secure the new server**: configure TLS, authentication, authorization, Git credentials, and independent decryption keys.
4. **Verify in parallel**: query the same application/profile/label on both the old host and the new server; compare property sources and revisions.
5. **Migrate clients in groups**: update each client's `spring.config.import` or bootstrap URI, deploy, and monitor for configuration fetch errors.
6. **Confirm no clients still depend on the old host**: inspect access logs and the list of migrated clients.
7. **Remove embedded functionality**: remove `@EnableConfigServer` and the dependency only after clients are using the new server and a rollback plan is in place.

Avoid changing the repository, label, and endpoint simultaneously during a migration unless necessary. Keeping the data source and label unchanged during migration makes it easy to tell whether differences come from the endpoint or from configuration content.

## 13. Hands-On Exercise

### Step 1: Enable Config Server in a Host App

Choose an internal Spring Boot application, add the Config Server dependency and `@EnableConfigServer`. Configure the Git URI, default label, and search paths from the deployment environment.

**Expected outcome:** the host starts cleanly, existing APIs continue working, and Config Server endpoints return configuration.

### Step 2: Connect a Config Client

Create or use an `order-service` application, configure `spring.config.import` pointing to the host, along with the application name and profile. Query the endpoint by application/profile/label to cross-check.

**Expected outcome:** the client receives the right property sources from Git through the host.

### Step 3: Evaluate Load and Lifecycle

Run multiple host instances behind a load balancer, test restarts/rolling deployments, and observe configuration endpoint availability. Inspect Git logs and the revision returned by each instance.

**Expected outcome:** identify how scaling, restarts, and the Git backend affect clients.

### Step 4: Verify Security

Enable endpoint authentication, restrict which identities may read configuration, and test access using an unauthorized identity. Inspect Actuator endpoints and logs to ensure no secrets are exposed.

**Expected outcome:** prove Config Server endpoints are accessible only according to the defined policy.

### Step 5: Practice Server Extraction

Stand up a standalone Config Server using the same repository and label. Query the same endpoint on both servers, compare responses, and migrate a test client to the new server.

**Expected outcome:** understand the migration workflow from an embedded model to a standalone configuration service.

## 14. Self-Check

1. How does adding `@EnableConfigServer` to an existing application change its role?
2. When embedded, which resources do business APIs and Config Server endpoints share?
3. Which situations fit the embedded model, and which call for separation?
4. Why does `management.server.port` not automatically move Config Server endpoints to the management port?
5. How does running multiple host instances affect Git load and configuration consistency?
6. Why cannot the host call its own Config Server endpoint to obtain configuration needed during bootstrap?
7. What must be protected when a host serves both public APIs and internal configuration?
8. What steps allow extracting an embedded Config Server without altering client configuration content?

Upon completing the exercise, learners can accurately weigh the benefits and limitations of an embedded Config Server, select a deployment model aligned with real requirements, and plan extraction whenever the system needs an independent lifecycle, security boundary, or availability guarantee.
