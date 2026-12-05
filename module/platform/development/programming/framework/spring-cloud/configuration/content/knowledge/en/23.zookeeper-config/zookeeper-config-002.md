# Znode Structure for Shared, Application, and Profile Configuration

Spring Cloud Zookeeper Config uses Apache ZooKeeper as a property source for the Spring Environment. Configuration data is organized as znodes under a root path. Each context is a parent znode; each property is a child znode holding a value. Spring Cloud Zookeeper looks up shared contexts and application-specific contexts, and can also evaluate contexts for active profiles.

A clear structure helps multiple services share baseline values while still allowing service-specific overrides and separating values by environment such as dev, test, or prod. When designing it, enforce consistent conventions for the root, default context, application name, and profile separator; also manage ACLs per path because profile names do not create security boundaries on their own.

## 1. How Znodes Store Configuration

ZooKeeper stores data in a tree of znodes. A znode has a name/path, can hold a data payload, and can have child znodes. With Spring Cloud Zookeeper Config, a configuration context is a parent znode; the property name is a child znode, and the child znode's content is the property value.

Example:

~~~text
/config
└── application
    ├── service.name        -> platform
    ├── feature.audit       -> true
    └── server.port         -> 8080
~~~

Here, `/config/application` is the default shared context. The leaf znodes `service.name`, `feature.audit`, and `server.port` correspond to the properties of the same names. Dots in a znode name are part of the key name; they do not imply creating multiple path levels.

A property can be represented as follows:

| Component | Value |
|---|---|
| Context path | `/config/application` |
| Property key | `server.port` |
| Znode path | `/config/application/server.port` |
| Znode data | `8080` |

When Spring Cloud Zookeeper reads a context, it retrieves the data from child znodes and creates a property source for the Spring Environment. Do not create a separate znode for each segment of a hierarchical key; use the full property name as the leaf node name per the application's convention.

## 2. Four Basic Contexts

An easy-to-understand layout uses two axes:

- Scope: shared configuration across multiple applications or configuration specific to one application.
- Profile: default configuration or configuration that applies only to a specific profile.

With the default root `/config`, default context `application`, and default profile separator comma, the illustrative contexts for the `orders-service` service running the `prod` profile are:

| Purpose | Context path |
|---|---|
| Shared configuration | `/config/application` |
| Shared configuration for prod | `/config/application,prod` |
| Configuration specific to orders-service | `/config/orders-service` |
| Configuration specific to orders-service for prod | `/config/orders-service,prod` |

These context names are formed from the root, default context or application name, and profile separator. The application name is usually taken from `spring.application.name`; it can be configured separately if supported by your project's version and integration setup.

Tree diagram:

~~~text
/config
├── application
│   ├── company.name
│   ├── observability.enabled
│   └── http.connect-timeout
├── application,prod
│   ├── observability.enabled
│   └── http.connect-timeout
├── orders-service
│   ├── orders.max-items
│   └── orders.timeout
└── orders-service,prod
    ├── orders.max-items
    ├── orders.timeout
    └── payment.mode
~~~

With this split, applications can inherit shared configuration while properties specific to `orders-service` are stored in its dedicated context.

## 3. Configuring Root, Default Context, and Profile Separator

Example declaring connection and routing properties:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    zookeeper:
      connect-string: zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181
      config:
        enabled: true
        root: config
        default-context: application
        profile-separator: ","
~~~

Meanings of the properties:

| Property | Role |
|---|---|
| `spring.cloud.zookeeper.connect-string` | List of ZooKeeper ensemble endpoints |
| `spring.cloud.zookeeper.config.enabled` | Enables or disables Zookeeper Config |
| `spring.cloud.zookeeper.config.root` | Root path containing configuration contexts |
| `spring.cloud.zookeeper.config.default-context` | Default shared context |
| `spring.cloud.zookeeper.config.profile-separator` | Character separating context and profile |
| `spring.application.name` | Application-specific context name |

The root path groups a system's configuration data into its own namespace. For example, you can choose `/platform-config` instead of `/config` to avoid collisions with other applications sharing the same ensemble. If you change the root, every context must be created under the new root and ACLs must be applied to the right paths.

The default context is the name of the shared configuration area. Do not use a specific service's name as the default context if multiple applications need to inherit from it.

The default profile separator is usually a comma. If you change the separator, for instance to a hyphen, you must create matching contexts following the new convention and verify that your Spring Cloud Zookeeper version constructs the expected paths. Avoid separators that frequently appear in application or profile names.

## 4. Shared Configuration for All Applications

Place truly shared values in the `application` context. Example:

~~~text
/config/application
├── platform.name          -> internal-platform
├── observability.enabled  -> true
├── http.connect-timeout   -> 2s
└── logging.format         -> json
~~~

These properties can be read by multiple applications using the same ZooKeeper configuration setup. Only put values in the shared context that are meaningful and compatible across all clients. Do not place service-specific database, queue, or partner configurations here if other applications are not permitted or unable to use them.

Example creating the context and properties using the ZooKeeper CLI. Depending on the tool and CLI version, the parent znode must be created before child nodes:

~~~bash
zkCli.sh -server zk-1.internal:2181

create /config ""
create /config/application ""
create /config/application/platform.name "internal-platform"
create /config/application/observability.enabled "true"
create /config/application/http.connect-timeout "2s"
~~~

The node creation commands illustrate storing key/value pairs; in practice, use a controlled management script or provisioning tool that checks whether nodes already exist and handles updates idempotently. Do not repeatedly run manual node creation commands without defining behavior when paths already exist.

## 5. Shared Configuration by Profile

The `application,prod` context contains shared values that only apply when an application runs with the `prod` profile:

~~~text
/config/application,prod
├── observability.enabled  -> true
├── http.connect-timeout   -> 1s
└── logging.level          -> WARN
~~~

Similarly, you can create an `application,dev` context for shared configuration in the development environment:

~~~text
/config/application,dev
├── observability.enabled  -> true
├── http.connect-timeout   -> 5s
└── logging.level          -> DEBUG
~~~

Spring Boot determines active profiles, while Spring Cloud Zookeeper uses the profile separator to look up the corresponding contexts. Consequently, instances running different profiles can receive different property sources even when sharing the same application name.

Profiles represent environments or behavior groups. Do not create a separate profile for each pod or host; instance identity information should be managed by another mechanism.

## 6. Application-Specific Configuration

Place properties belonging to a single service in the context named after the application. Example:

~~~text
/config/orders-service
├── orders.max-items  -> 50
├── orders.timeout    -> 3s
└── payment.mode      -> sandbox
~~~

Another service has its own context:

~~~text
/config/payment-service
├── payment.provider      -> internal-gateway
├── payment.retry-count   -> 3
└── payment.timeout       -> 4s
~~~

Separating application contexts prevents leaking service-specific properties into shared configuration. It also allows ACL policies to grant read access per application when services have distinct identities when connecting to ZooKeeper.

Context names must match the application name used by the Config Client. If an application sets `spring.application.name=orders-api` while its data lives under `/config/orders-service`, align the names or configure an appropriate mapping mechanism; do not assume the client resolves aliases automatically.

## 7. Application- and Profile-Specific Configuration

The context combining application and profile has the highest specificity in the four-context model:

~~~text
/config/orders-service,prod
├── orders.max-items  -> 100
├── orders.timeout    -> 1s
└── payment.mode      -> live
~~~

For the same key, you can set a baseline value in the application context and override it for production in the profile-specific context:

| Context | Key | Illustrative value |
|---|---|---|
| application | `http.connect-timeout` | `2s` |
| application,prod | `http.connect-timeout` | `1s` |
| orders-service | `orders.max-items` | `50` |
| orders-service,prod | `orders.max-items` | `100` |

This layout lets operators clearly see shared defaults and environment exceptions. However, do not infer winning order solely from the znode tree. Spring Cloud Zookeeper creates property sources according to the contexts it finds; the exact order must be verified in the application's Environment, especially when multiple contexts declare the same key or library versions change.

## 8. Multiple Active Profiles

An application can run with multiple profiles, for example:

~~~yaml
spring:
  profiles:
    active: prod,observability
~~~

When using multiple profiles, Spring Cloud Zookeeper evaluates profile contexts according to configuration and the order of profiles provided. If the same key appears in multiple profile contexts, inspect the actual property source order to know which value wins.

Limit the number of combined profiles and give them meaningful names. If multiple profiles share many overlapping keys, predicting the effective value becomes harder and differences between environments are more likely. For complex combinations, creating a composite profile like `prod-observability` can make the structure easier to manage, provided separator and context naming conventions stay consistent.

## 9. Precedence Rules and How to Verify

The typical design goal is:

1. Shared configuration provides baseline values.
2. Profile-specific shared configuration adjusts values per environment.
3. Application-specific configuration adds or replaces values for a service.
4. Application- and profile-specific configuration provides the most specific overrides.

Do not rely on znode creation order or update timestamps to determine precedence. Verify the actual property sources. If the application has Actuator, you can expose the `env` endpoint in a protected environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env
  endpoint:
    env:
      show-values: when-authorized
~~~

Then query a specific key:

~~~bash
curl "http://localhost:8080/actuator/env/orders.timeout"
~~~

The endpoint can show which property sources contain the key and which source is winning, depending on Spring Boot version and display settings. Protect the endpoint with authentication, authorization, and network restrictions; do not enable plaintext secret display in production.

When Actuator is not used, you can inspect the Environment using an internal diagnostic component that returns only property source names and presence flags. Never log sensitive values.

## 10. Znode Structure by Environment

There are two common ways to organize environments:

**A single ensemble with a separate root per environment:**

~~~text
/platform-dev/config/...
/platform-test/config/...
/platform-prod/config/...
~~~

Dev and prod applications connect to the same ensemble but use different roots or namespaces if the client configuration supports the respective root. Separate ACLs are required so dev workloads cannot read prod data.

**Separate ensembles or clusters:**

~~~text
ZooKeeper Dev ensemble
└── /config/...

ZooKeeper Production ensemble
└── /config/...
~~~

Separating ensembles establishes clearer operational boundaries and reduces the risk of misconfiguration or cross-environment access. The choice depends on isolation requirements, cost, and infrastructure scale.

Do not treat switching a profile from `dev` to `prod` as a data isolation mechanism. If an identity has read permission for both contexts, the profile is merely an application configuration choice, not access control.

## 11. Persistent Znodes, Versions, and Updates

Application configuration should generally be stored in persistent znodes. Ephemeral znodes are tied to a client session and are deleted when the session ends; if ephemeral nodes are used for configuration, a disconnect can cause data to disappear unexpectedly.

ZooKeeper maintains metadata such as `version`, `ctime`, `mtime`, and `zxid` for each znode. These help track updates and synchronization, but they do not replace a change management system like Git:

- There is no built-in pull request/diff review like Git.
- Do not treat a znode's version counter as a complete configuration release history.
- For auditing, record who changed which path, to what value, and why.
- For rollbacks, store snapshots or separately managed configuration versions.

When updating an existing node, use `setData` or the corresponding admin tool. In automated systems, check the current version before writing to avoid overwriting concurrent updates. Updates spanning multiple keys may require transaction/multi operations if ZooKeeper-level atomicity is needed.

## 12. Data Limits and Naming Conventions

Znodes are not large file stores. Each node has a payload size limit, and ZooKeeper is optimized for metadata and small data items. Store one property or a small related group per znode, and avoid putting entire large configuration files or binaries into a single node.

Naming conventions should:

- Use clear, stable keys consistent with Spring property names.
- Avoid slashes in key names because slashes separate path segments.
- Avoid creating excessive unnecessary child znodes.
- Never put secrets into path names; paths can appear in logs and audits.
- Keep application and profile names consistent between deployments and the configuration repository.
- Document the root, default context, and profile separator for operations teams.

If a property must hold JSON or a large structure, consider storing a reasonably sized value or using a more suitable storage system; do not turn ZooKeeper into an object store.

## 13. ACLs and Path-Based Security

ZooKeeper supports per-znode ACLs. Permissions must be designed for both parent contexts and child nodes. An application may need read access to its own context and the shared context, without needing write access. Write access should belong to pipelines or configuration administration identities.

Principles:

- Use appropriate authentication, such as SASL or mechanisms supported by the ZooKeeper infrastructure.
- Grant read permission to clients only on the required root/contexts.
- Grant create, write, and delete only to authorized administration workflows.
- Protect permissions on parent nodes because create/delete permissions can affect child structures.
- Separate permissions across dev, staging, and production.
- Use TLS for client/server connections when supported by infrastructure and required by security policy.
- Do not rely on profile names as a substitute for ACLs.
- Audit configuration changes and regularly review identities with write access.

For example, `orders-service` can be granted read access on `/config/application`, `/config/application,prod`, `/config/orders-service`, and `/config/orders-service,prod`. It does not necessarily need read access to `/config/payment-service` or permission to create/delete znodes.

## 14. Watchers and Runtime Configuration Changes

ZooKeeper supports watches so clients receive notifications when a znode changes. Spring Cloud Zookeeper has mechanisms for watching configuration changes depending on version and setup. However, distinguish between:

- A watch notifying that a znode has changed.
- The Config integration updating the property source or emitting a change event.
- Beans applying the new value only if they have rebinding, refresh scope, or recreation logic.

Do not assume that changing a znode immediately updates every field in every bean. Check watcher configuration, the behavior of your Spring Cloud Zookeeper version, and bean lifecycles in the application. If consistent updates across multiple instances are required, add a distribution/synchronization mechanism and track outcomes per instance.

## 15. Inspecting Structure with ZooKeeper CLI

Some useful CLI commands:

~~~bash
# List contexts under root
ls /config

# List property nodes in the shared context
ls /config/application

# Read a property
get /config/application/server.port

# View znode metadata and version
stat /config/application/server.port
~~~

If a path does not exist, check the root, context name, profile separator, and application name. When using `chroot` in the connection string, remember that paths visible from the client's perspective may be relative to that `chroot`.

Example check for `orders-service` with the `prod` profile:

~~~bash
ls /config/orders-service
ls /config/orders-service,prod
get /config/orders-service,prod/orders.timeout
~~~

The CLI only verifies what data exists in the ensemble. To confirm that the application actually loads the expected contexts, inspect the Config integration logs or the Spring Environment after startup.

## 16. Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Client does not see property | Wrong root, default context, or application name | Compare client config with actual paths using `ls`/`get` |
| Only profile-specific properties are missing | Profile not active or different separator | Check `spring.profiles.active` and `profile-separator` |
| Shared values are not inherited | Wrong default context or ACL missing read permission | Check the `application` context and path permissions |
| Application/profile value does not win | Unexpected property source order or key mismatch | Check Actuator `env` and source precedence |
| Client gets `NoNode` error | Context or leaf znode does not exist yet | Create the proper parent/node and verify the path |
| Client gets `NoAuth` error | Incorrect ACL or authentication | Check identity and ACLs on both parent and child |
| Configuration disappears after restart | Data created as ephemeral node or deleted by cleanup job | Check znode type and change audit logs |
| Changes do not reach client | Watcher disabled/inactive or client does not handle refresh | Check watcher, session, and bean lifecycle |
| Slow application or overloaded ensemble | Too many nodes, large payloads, or excessive queries/watches | Review znode count, data sizes, and client connections |

## 17. Znode Structure Design Process

1. Choose a dedicated root namespace for the system or environment.
2. Choose a shared default context, typically `application`.
3. Standardize `spring.application.name` for each service.
4. Choose a profile separator and profile naming convention.
5. Classify properties into common, common-by-profile, application, and application-by-profile.
6. Create persistent context nodes and property leaf nodes.
7. Set up read ACLs for workloads and write permissions for admin pipelines.
8. Verify paths and data using the ZooKeeper CLI.
9. Start the application with each representative profile and check property sources/effective values.
10. Document the structure, auditing, backup, and rollback procedures.

## 18. Operational Checklist

- [ ] Root path does not collide with another application's namespace.
- [ ] Default context is used only for genuinely shared values.
- [ ] Application name matches the application-specific context name.
- [ ] Profile separator is consistent between client configuration and the znode tree.
- [ ] All required default and profile contexts exist.
- [ ] Property keys are stored as leaf znodes with clear data.
- [ ] Configuration uses persistent nodes, not ephemeral nodes.
- [ ] Payloads are small and znode counts are controlled.
- [ ] Read/write ACLs are separated between workloads and pipelines.
- [ ] Dev/staging/prod have appropriate namespace or ensemble isolation.
- [ ] Precedence order is verified against the actual Environment.
- [ ] Auditing, backup, and rollback plans are in place.

A well-designed znode tree separates shared configuration from service-specific and environment-specific configuration. Root, default context, application name, and profile separator form a path convention that every client must follow. When each property is stored as a leaf znode, ACLs are scoped by path, and property source ordering is verified in the Spring Environment, ZooKeeper can deliver consistent configuration while maintaining controlled access and operations.
