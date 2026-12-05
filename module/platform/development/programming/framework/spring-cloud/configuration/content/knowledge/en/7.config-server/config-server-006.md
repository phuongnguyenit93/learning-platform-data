# Server-Side Configuration Overrides with `server.overrides`

Spring Cloud Config Server can inject a set of platform-managed properties into the configuration it distributes to applications. This feature is configured using `spring.cloud.config.server.overrides`. Override properties are placed into the Environment returned to Config Clients with high precedence, allowing teams to enforce common settings that individual application configurations should not casually alter.

`server.overrides` is useful for values that genuinely need to be consistent across all clients served by a Config Server, such as platform metadata or shared configuration policies. Because its blast radius is broad, choose keys carefully, review changes thoroughly, and verify the actual results. This is a configuration precedence mechanism; it does not replace authentication, access control, or a secret management system.

## 1. What Problem Does `server.overrides` Solve?

Normally, Config Server combines shared and service-specific configuration from its backend, such as Git:

- `application.yml` contains shared values.
- `{application}.yml` contains configuration for a specific application.
- Profile-specific files provide differences for `staging` or `production`.

In some situations, an organization needs a value controlled centrally by the operations team and wants it to take higher precedence than same-named values in application configuration. For instance, certain platform metadata, environment identifiers, or mandatory policy flags may need to be delivered uniformly to every client.

If that value is placed in Git's `application.yml`, an application-specific or profile-specific file can redeclare the same key. In that case, the result follows normal property source ordering. `server.overrides` creates a dedicated high-precedence property source in the Environment returned by Config Server for values that must be governed from the server side.

## 2. Declaring `spring.cloud.config.server.overrides`

The property is configured on the Config Server application itself, typically in the server's `application.yml` or through environment variables and deployment configuration sources.

Example:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        overrides:
          platform.config.owner: platform-team
          platform.config.managed: "true"
          platform.region: ap-southeast-1
```

In this example, Config Server adds three properties to the configuration distributed to the clients it serves. The keys are placed under the `platform` namespace to signify platform-managed data and reduce the risk of accidental collisions with individual application business properties.

It can be configured via environment variables when deploying Config Server:

```bash
SPRING_CLOUD_CONFIG_SERVER_OVERRIDES_PLATFORM_CONFIG_OWNER=platform-team
SPRING_CLOUD_CONFIG_SERVER_OVERRIDES_PLATFORM_CONFIG_MANAGED=true
SPRING_CLOUD_CONFIG_SERVER_OVERRIDES_PLATFORM_REGION=ap-southeast-1
```

Environment variable names follow Spring Boot's relaxed binding rules. When using keys containing dots or hyphens, verify how variable names map in the target environment. For complex values or values whose formatting must be preserved, YAML configuration is generally easier to read and less error-prone.

`overrides` is a key/value map. Keep values simple and clearly typed, and avoid putting entire large configuration structures into this map. If a property has many sub-parts, consider declaring only the specific keys requiring governance or using a more suitable configuration source.

## 3. Scope and Precedence

Properties in `spring.cloud.config.server.overrides` are added by Config Server to the Environment returned to clients as a high-precedence property source. The purpose of the feature is to let operators supply values that take priority over ordinary application configuration. Accordingly, it should not be treated as a place for soft defaults that application teams should freely change.

Suppose the Git repository has:

```yaml
# application.yml in the config repository
platform:
  region: default-region

logging:
  level:
    root: INFO
```

And the application's own file has:

```yaml
# order-service-production.yml
platform:
  region: app-selected-region

logging:
  level:
    root: WARN
```

Meanwhile, Config Server declares:

```yaml
spring:
  cloud:
    config:
      server:
        overrides:
          platform.region: ap-southeast-1
```

When a client fetches configuration from the server, `platform.region` in the override property source has higher precedence than the same-named value retrieved from application configuration in Git. The `logging.level.root` property is not in the override map, so it is still determined by the remaining property sources under normal precedence rules.

Overall precedence may also involve client-side configuration sources such as environment variables, command-line arguments, local files, and options governing whether remote property sources can be overridden. Therefore, when you need to confirm a key's actual runtime value, inspect the application's final Environment as well as `allowOverride`, `overrideNone`, and `overrideSystemProperties` if the system uses them. Do not deduce final precedence from a single YAML file or a single response alone.

## 4. Distinguishing Server Overrides from Client-Side Override Mechanisms

Spring Cloud Config has several properties containing the word `override`, but they sit in different places and serve different purposes:

| Property | Where Configured | Meaning |
|---|---|---|
| `spring.cloud.config.server.overrides` | Config Server application | Adds a server-managed property source with high precedence in the returned Environment |
| `spring.cloud.config.allowOverride` | Remote configuration distributed to clients | Allows clients to apply rules for overriding remote property sources under Spring Cloud Config's mechanism |
| `spring.cloud.config.overrideNone` | Remote configuration distributed to clients | Adjusts remote property source placement so local sources can take precedence under the corresponding mechanism |
| `spring.cloud.config.overrideSystemProperties` | Remote configuration distributed to clients | Controls whether system properties, environment variables, or startup arguments can override remote sources |

The three client-side properties control the precedence relationship between remote property sources and property sources on the application side. `server.overrides` is a property source generated by Config Server. Do not place these properties in the same location or assume they are different names for the same mechanism.

When using them together, create a test case where the same key appears in server overrides, Git `application.yml`, application/profile files, local files, environment variables, and command-line arguments. Call Config Server to inspect the response, then inspect the actual Environment on the client. That is a reliable way to confirm behavior for the exact Spring Boot and Spring Cloud versions you are running.

## 5. Which Keys Belong in Server Overrides?

Only put properties into `server.overrides` when they satisfy all of these conditions:

- Must apply consistently across every application or every client within that Config Server's scope.
- Has a central owner responsible for the key's meaning and changes.
- Its value does not depend on any single application's specific business logic.
- The impact of changing it across all clients has been evaluated.
- Its value is not a secret that requires identity-based issuance or rotation.

Suitable examples include platform metadata such as an administrative domain, cluster identifier, or certain flags representing universally enforced operational policies. Even then, evaluate each key to avoid giving an application a value incompatible with its role.

Avoid putting in this map:

- Service-specific timeouts, retries, or connection pool sizes.
- URLs, queue names, or business limits that differ across applications.
- Values that need independent per-profile changes without a central owner.
- Passwords, API tokens, private keys, or plaintext credentials.
- Keys that are not understood by all applications or do not share the same data type.

One bad global override can affect dozens of services simultaneously. Therefore, the fewer the keys and the clearer their purpose, the easier governance becomes.

## 6. `server.overrides` Is Not a Security Mechanism

Configuration precedence is not access control. If Config Server returns a property to a client, the client can read that value; `server.overrides` does not authenticate application identity and does not decide who may call the endpoint.

Do not use the override map to distribute secrets. Values like database passwords, API tokens, private keys, and signing keys belong in Vault or a secret manager with workload identity policies, auditing, and rotation/revocation workflows. Placing a secret in a high-precedence property source still distributes that secret to every client permitted to fetch that Environment.

To protect Config Server, you should:

- Enable TLS for client-server and server-backend connections.
- Require client authentication and authorization by application or application group.
- Restrict access to configuration repositories and Git credentials.
- Secure management and Actuator endpoints; do not publicly expose sensitive Environment details.
- Monitor configuration retrieval requests and changes to override configuration.
- Separate Config Servers along security boundaries if client groups must not receive the same set of properties.

If two application groups need different overrides, a single global map on the same server may be too broad. Consider splitting Config Servers or designing distribution with appropriate backends/namespaces and authorization. Do not rely on using different key names as a substitute for access control.

## 7. Governing Override Changes

Because a change in `server.overrides` can affect many applications, treat the Config Server configuration file as critical infrastructure.

Recommended workflow:

1. Open a pull request changing the override map and describe the rationale and scope of affected clients.
2. Require review from the Platform owner; invite affected application teams when keys or values change.
3. Check for duplicate keys, data types, namespace conventions, and valid values.
4. Run integration tests to confirm Config Server returns the right overrides and clients receive the expected values.
5. Deploy Config Server via a controlled rollout; monitor configuration fetch errors and application behavior.
6. Record the server configuration commit/tag and a rollback plan to the previous version.

Test both the case where the override key does not exist in Git and the case where the same key is declared across multiple files/profiles. Also test a representative application of each client type to catch discrepancies caused by local configuration or dedicated property sources.

## 8. Inspecting Results from Config Server and Config Client

You can call Config Server's Environment endpoint to inspect the property sources returned by the server. For example:

```bash
curl -u config-user:CONFIG_PASSWORD \
  https://config.example.internal/order-service/production/config-release-2026.11.0
```

This is an illustrative example; never put real passwords into shell history or documentation. In real environments, use secure authentication mechanisms and TLS with verified certificates.

When reading the response, check:

- Whether the server-generated override property source is present.
- Whether the override key has the right value and appears at the expected precedence position.
- Whether Git property sources contain duplicate keys.
- Whether the application, profile, and label in the request match the environment being tested.

On the client side, you can use Actuator's `env` or `configprops` in development environments to observe final values and their supplying sources. These endpoints can expose internal configuration; restrict access, mask sensitive data, and never leave them publicly open in production.

Example thought test with the same key:

| Source | Value of `platform.region` |
|---|---|
| Git `application.yml` | `default-region` |
| Git `order-service-production.yml` | `app-selected-region` |
| Config Server `server.overrides` | `ap-southeast-1` |

Config Server's response should show the override property source with value `ap-southeast-1` at higher precedence than the application configuration sources above. Afterward, still verify the final value on the client if local sources or remote-override flags are present.

## 9. Common Mistakes

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Client does not receive override key | Wrong prefix declared or map placed in Git repository instead of Config Server configuration | Check `spring.cloud.config.server.overrides` in the server's Environment |
| Override value applies to too many applications | Using global map for a property suited only to certain services | Narrow scope, split servers, or move to application/profile configuration |
| Client-side value differs from Config Server response | Local source, environment variable, command-line argument, or remote override rules take effect | Inspect the final Environment and precedence-controlling properties |
| Application cannot change a key | Key is in a high-precedence override property source | Confirm whether the key truly needs to be locked at platform level; if not, move to normal application configuration |
| Override change causes widespread outages | Insufficient client testing or lack of blast-radius assessment | Add integration tests per application group and roll out in controlled stages |
| Secret value appears in multiple applications | Using overrides to distribute credentials | Revoke/rotate if exposed and migrate to a secret manager with workload-scoped policies |

## 10. Complete Example

Suppose the Platform needs to supply a deployment region code and a flag identifying platform-managed configuration to applications. Config Server can declare:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          default-label: main
        overrides:
          platform.region: ap-southeast-1
          platform.config.source: central-config
          platform.config.managed: "true"
```

The Git repository continues storing per-application configuration:

```yaml
# order-service.yml
checkout:
  timeout: 2s
  max-retries: 2
```

```yaml
# inventory-service.yml
inventory:
  reservation-timeout: 5s
```

When `order-service` or `inventory-service` fetches configuration, Config Server distributes property sources from Git alongside the platform override values. Service-specific business keys remain in each application's file. If an application redeclares `platform.region`, the override property source has high precedence in the returned Environment and is designed to keep control of that value on the server side.

When the Platform needs to change the deployment region, the team can update the override, review it, test representative clients, and release Config Server. This change must be governed as a wide-impact change; never rush an edit without assessing affected applications.

## 11. Learning Outcomes After This Lesson

After this lesson, learners should be able to:

- Explain the role of `spring.cloud.config.server.overrides` and where it is declared on Config Server.
- Write a simple override map in YAML configuration or deployment configuration sources.
- Describe why the override property source has high precedence and how it affects application configuration.
- Distinguish `server.overrides` from client-side `allowOverride`, `overrideNone`, and `overrideSystemProperties`.
- Select appropriate keys for global governance while avoiding placing service-specific business configuration or secrets in the map.
- Verify property sources from Config Server and final values in Config Clients.
- Design a review, testing, rollout, and rollback process for override changes.

**Self-check:** The Git repository declares `platform.region=default-region`, `order-service-production.yml` declares `platform.region=app-region`, and Config Server sets `platform.region=ap-southeast-1` in `server.overrides`. Explain which value the override property source supplies, why you still need to check the client's final Environment, and why you should not use this same mechanism to distribute a database password.
