# Redis Backend and How Configuration Data Is Organized

Spring Cloud Config Server can retrieve configuration properties from Redis instead of reading files in Git. The Redis backend stores each group of properties in a Redis hash: the hash name corresponds to the application name or application name plus profile, while each field in the hash is a property name and its value is that property's value.

This organization fits well when a system already uses Redis as its data infrastructure and wants to update configuration directly via Redis operations. However, Redis hashes do not inherently provide commit history, pull requests, or branches like Git. Therefore, you must clearly design shared configuration scopes, per-application and per-profile configurations, write permissions, and change-tracking workflows.

After this lesson, you will be able to:

- Enable the Redis backend in Spring Cloud Config Server.
- Organize Redis hashes for shared, application-specific, and profile-specific configurations.
- Write, read, and update properties using Redis hash commands.
- Explain how shared and application-specific configurations are merged.
- Recognize the Redis backend's limitations regarding labels, versioning, auditing, and operations.

## 1. Where Does Redis Fit in the Config Architecture?

Config Server uses an `EnvironmentRepository` to retrieve `Environment` objects containing property sources for Config Clients. Git is the default backend, but Spring Cloud Config also supports other backends. With the Redis backend, Config Server reads properties from Redis via Spring Data Redis and returns results through the familiar Config Server API.

~~~mermaid
flowchart LR
    O["Operator / pipeline"] -->|"HSET / update data"| R[("Redis hashes")]
    R -->|"Spring Data Redis"| S["Spring Cloud Config Server"]
    C["Spring Boot Config Client"] -->|"application / profile / label"| S
    S -->|"Environment and PropertySources"| C
    C --> A["Environment / @ConfigurationProperties"]
~~~

Redis is where property name-value pairs are stored. Config Server is responsible for finding the hashes related to the application and profile, merging them into property sources, and returning them to the client. Clients still use `Environment`, `@Value`, or `@ConfigurationProperties`; applications do not need to access Redis directly.

This separates access permissions: only Config Server needs to connect to the Redis backend. Config Clients only need permission to call Config Server.

## 2. Enabling the Redis Backend for Config Server

The Redis backend is enabled by adding Spring Data Redis to the classpath and activating the `redis` profile on Config Server.

With Maven, add the dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
~~~

Example Config Server configuration using Spring Boot 3.x:

~~~yaml
spring:
  application:
    name: config-server
  profiles:
    active: redis
  data:
    redis:
      host: redis.internal
      port: 6379
      database: 0
      username: config-server
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
~~~

The `redis` profile selects `RedisEnvironmentRepository`. The `spring.data.redis.*` properties configure the Redis connection in Spring Boot 3.x and newer versions. In Spring Boot 2.x, the connection prefix is typically `spring.redis.*`; use the exact prefix matching the Spring Boot version supported by your project's Spring Cloud dependencies.

Do not commit the Redis password into the repository. Inject `REDIS_PASSWORD` from a secret manager or deployment platform secret. Redis should be placed in a private network, with authentication and TLS enabled where appropriate, and ACLs restricted to Config Server's identity.

The configuration above is the connection configuration for Config Server itself. Do not place `spring.profiles.active: redis` in client applications' configuration repositories; that profile selects the server-side backend.

## 3. Redis Hashes as the Primary Storage Structure

A Redis hash stores multiple field-value pairs under a single key. For the Config Server Redis backend:

- **Redis key name (hash name):** identifies the application or application/profile scope.
- **Field:** property name, such as `server.port`, `order.retry.max-attempts`.
- **Value:** property value, typically stored as a string.

Example, hash `sample-app`:

~~~redis
HSET sample-app server.port "8100" sample.topic.name "test" test.property1 "property1"
~~~

Reading the entire hash:

~~~redis
HGETALL sample-app
~~~

The output can be visualized as follows:

~~~text
1) "server.port"
2) "8100"
3) "sample.topic.name"
4) "test"
5) "test.property1"
6) "property1"
~~~

One hash corresponds to one configuration group. Property keys preserve hierarchical dot-separated names. For example, `order.retry.max-attempts` is a single field inside the hash, not a nested Redis key.

The Redis backend performs hash operations through Spring Data Redis. When operating manually, use `HSET` to add or update one or more fields. The `HMSET` command found in older documentation may still appear in historical examples, but it has been marked deprecated by Redis; prefer `HSET`.

## 4. Hash Naming Conventions by Application and Profile

The Redis backend organizes data by application and profile. There are two main groups of hashes:

1. **Shared configuration:** a hash named `application` containing properties that apply to all applications. A profile suffix can be appended, such as `application-dev` or `application-prod`.
2. **Application-specific configuration:** a hash named after `spring.application.name`, optionally with a profile suffix, such as `order-service`, `order-service-dev`, `order-service-prod`.

A Redis repository can be organized as follows:

| Redis Hash | Scope |
|---|---|
| `application` | Shared defaults for all applications |
| `application-dev` | Shared properties when the `dev` profile is active |
| `application-prod` | Shared properties when the `prod` profile is active |
| `order-service` | Default configuration specific to order-service |
| `order-service-dev` | Configuration specific to order-service in the dev profile |
| `order-service-prod` | Configuration specific to order-service in the prod profile |
| `inventory-service` | Default configuration specific to inventory-service |
| `inventory-service-prod` | Configuration specific to inventory-service in the prod profile |

If the client does not specify a profile, the `default` profile is used. Hash names without a profile suffix store properties not tied to a specific profile. When you need to verify how multiple profiles are resolved, inspect the `Environment` returned by the exact Config Server version deployed.

### Data Examples

Write shared default properties:

~~~redis
HSET application company.timezone "Asia/Ho_Chi_Minh" feature.audit.enabled "true"
~~~

Write shared properties for production:

~~~redis
HSET application-prod logging.level.root "INFO" management.endpoint.health.show-details "never"
~~~

Write properties specific to order-service:

~~~redis
HSET order-service order.api.timeout "2s" order.retry.max-attempts "3"
~~~

Write values specific to order-service in production:

~~~redis
HSET order-service-prod order.api.timeout "5s" order.retry.max-attempts "5"
~~~

Read each hash to verify:

~~~redis
HGETALL application
HGETALL application-prod
HGETALL order-service
HGETALL order-service-prod
~~~

This naming convention makes it clear which values are shared and which apply only to a specific application or profile. Keep application names consistent with the Config Client's `spring.application.name`; even a single character mismatch can cause Config Server to look up a different hash.

## 5. How Are Shared and Specific Configurations Merged?

Config Server reads both the shared hash and the application-specific hash. According to the Redis backend documentation, values in the requested application's hash take higher precedence than corresponding values in the shared hash.

Example:

~~~redis
HSET application order.api.timeout "2s" order.retry.max-attempts "3" company.timezone "Asia/Ho_Chi_Minh"
HSET order-service order.api.timeout "4s" order.retry.max-attempts "5"
~~~

When `order-service` fetches configuration, the expected result is:

| Property | Final Value | Source |
|---|---|---|
| `order.api.timeout` | `4s` | `order-service` |
| `order.retry.max-attempts` | `5` | `order-service` |
| `company.timezone` | `Asia/Ho_Chi_Minh` | `application` |

The application-specific hash overrides fields with matching names from the shared hash. Fields present only in the shared hash are still inherited.

Profile-specific hashes enable further environment-level tuning. For instance, `application-prod` can set shared log levels and health check policies, while `order-service-prod` adjusts timeouts specifically for the ordering service. When multiple profiles are active, Spring Cloud Config applies Spring's profile precedence model: active profiles override defaults, and profiles appearing later in the list can override earlier ones. Inspect the property sources list and final values via the Config Server endpoint when using multiple profiles.

## 6. Using Multiple Application Names

A Config Client can request multiple application names using a comma-separated list. The Redis backend reads the hashes corresponding to each name. According to the documentation, an application name appearing later takes higher precedence than an earlier one.

Example:

~~~yaml
spring:
  application:
    name: shared-platform,order-service
~~~

Config Server reads the `shared-platform` and `order-service` hashes along with their corresponding profile hashes. If both hashes contain the same field, the value from `order-service` wins because it appears later in the list.

This approach can be used to share a group of configurations across multiple applications. However, consider ownership: if a shared hash holds too many properties, the operations team may struggle to determine which application is responsible for each field. Use additional application names only when sharing boundaries are clear, and verify precedence order with a test containing overlapping fields.

## 7. Labels and Versioning When Using Redis

The Config Server API accepts application, profile, and label parameters. However, the Redis hash structure described in the backend documentation is based on application and profile; standard hash names do not include a label component like a Git branch or tag.

This has implications when designing deployment workflows:

- Do not assume that changing a label from `main` to `release-2026-11` will automatically select a separate set of Redis hashes.
- The Redis backend does not inherently provide Git-equivalent commit history, branches, tags, or rollbacks.
- If multiple parallel configuration versions are required, design custom versioning—such as revision-based namespaces/hashes paired with a custom `EnvironmentRepository`—or choose a backend that supports labels as required.
- If still using the default Redis backend, verify the label behavior of the running Spring Cloud Config version before relying on labels as a release mechanism.

For example, manually creating a hash named `order-service-release-2026-11` does not mean the default Redis backend will automatically read that hash. The backend only searches for hash names matching the convention it implements. To use a custom namespace, an integration layer must know how to map application/profile/label to the corresponding Redis keys.

## 8. Updating Properties Safely

Redis allows updating fields directly. The `HSET` command changes the value of an existing field or adds a new field:

~~~redis
HSET order-service-prod order.api.timeout "6s"
~~~

Delete a field:

~~~redis
HDEL order-service-prod order.retry.max-attempts
~~~

Delete an entire hash:

~~~redis
DEL order-service-prod
~~~

`DEL` has a much broader impact than `HDEL`; before deleting a hash, confirm the right environment and scope. Never use `FLUSHDB` or `FLUSHALL` to fix a single configuration entry.

If multiple related fields must be updated together, send a single `HSET` command with multiple field-value pairs. For multi-command workflows, consider a Redis transaction (`MULTI/EXEC`) or writing a new version and switching over in a controlled manner so clients do not read a partially updated state. Verify Config Server's read behavior during updates and confirm values after writes complete.

Do not set short TTLs on production configuration hashes without an explicit reason. Expiring keys will cause configuration to disappear and can cause applications to start up or refresh with missing properties.

## 9. Verifying Data and Results from Config Server

Several useful commands when inspecting Redis:

| Command | Purpose |
|---|---|
| `TYPE order-service-prod` | Confirm the key is a Redis hash |
| `EXISTS order-service-prod` | Check whether the hash exists |
| `HLEN order-service-prod` | Count the number of fields |
| `HGET order-service-prod order.api.timeout` | Read a single property |
| `HGETALL order-service-prod` | Read all field-value pairs |
| `HDEL order-service-prod order.api.timeout` | Delete a single property |
| `SCAN 0 MATCH order-service*` | Find hashes by pattern during inspection |

Do not run `KEYS *` on a production Redis instance with a large number of keys because it can block Redis while scanning. Prefer `SCAN` with a cursor and appropriate bounds. Commands that read an entire hash can also return sensitive data; execute them only with authorized identities and do not paste output into public logs.

After writing data, call the Config Server endpoint for the corresponding application and profile to verify the property sources. Check the application name, profile list, and overlapping-key values to ensure precedence is correct. Then verify on the Config Client via `Environment` or `@ConfigurationProperties`. Having data in Redis does not by itself prove the client has received or applied that configuration.

## 10. Security and Operations for the Redis Backend

The Redis backend turns Redis into a configuration store that can directly impact many applications. Write access to configuration hashes is equivalent to permission to alter the runtime behavior of every application reading those hashes.

Several principles to apply:

- Allow only Config Server and the configuration pipeline to access Redis; never expose Redis directly to public networks.
- Use Redis ACLs with dedicated users and restrict commands and key patterns appropriately.
- Enable TLS when connecting across untrusted networks; manage passwords with a secret manager.
- Separate dev, staging, and production data using distinct Redis deployments or appropriate isolation boundaries.
- Restrict who has `HSET`, `HDEL`, and `DEL` permissions; separate read access from write access where workflows permit.
- Do not log passwords, tokens, or entire configuration hashes.
- Enable persistence and backups aligned with recovery requirements; test restore capabilities periodically.
- Record who made changes, ticket/approval references, timestamps, hashes, fields, and before/after values in an external audit system.

Redis does not natively provide a configuration change review workflow like Git pull requests. If the team needs auditing and rollback, build a change management pipeline: store approved configuration snapshots, validate before writing, record external revisions, and retain snapshots for recovery. You can use Git as the review source and synchronize approved values into Redis, provided there are sync verification and error-handling steps.

For application secrets, evaluate whether storing plaintext in Redis is appropriate. You can use Spring Cloud Config's property encryption mechanism or a dedicated secret manager. Securing the Redis connection does not replace controlling the secret content returned to Config Clients.

## 11. Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Config Server does not select the Redis backend | Spring Data Redis not added or `redis` profile not activated | Check dependencies, active profiles, and startup logs |
| Config Server cannot connect to Redis | Wrong host, port, ACL, password, TLS, or network | Test connectivity from Config Server itself and check secret versions |
| Client does not receive properties | Hash name mismatches application/profile or wrong field name | Compare `spring.application.name`, profiles, and hash names |
| Shared value is not overridden | Application hash not read or field names differ | Check `HGETALL` on both hashes and inspect response property sources |
| Profile values are not as expected | Profile not active or profile hash has wrong suffix | Confirm active profiles and `application-{profile}` / `{application}-{profile}` hashes |
| Changing label does not change data | Expecting Redis hashes to version by Git label | Review the key model; design versioning or a custom backend if needed |
| Configuration disappears | Hash or field deleted, key TTL expired, or wrong Redis database | Check `EXISTS`, `TTL`, database index, and audit logs |
| One environment receives another environment's config | Shared Redis keyspace or wrong database/namespace | Separate deployments, databases, or establish namespace conventions |

## 12. Self-Check

1. Why does the Redis backend use hashes instead of storing the entire configuration as a single string?
2. How does the `application-prod` hash differ in scope from `order-service-prod`?
3. If the same property appears in both `application` and `order-service`, which value takes precedence?
4. When a client uses `spring.application.name=shared-platform,order-service`, which hash has higher precedence?
5. Why should you not assume the Redis backend supports Git-style branch and commit labels?
6. When updating multiple related fields, how can you reduce the risk of clients reading an intermediate state?
7. Which Redis permissions should be restricted to prevent unauthorized configuration changes?
8. If auditing and rollback are required, what mechanisms need to be added outside Redis hashes?

Set up a test Redis instance and a Config Server with the `redis` profile. Create the hashes `application`, `application-dev`, `order-service`, and `order-service-dev`; write a field with the same name in both the shared hash and the application hash. Call Config Server with application `order-service` and profile `dev`, then confirm that the application-specific value takes precedence. Next, update a field with `HSET`, verify the response again, and then try restoring the previous snapshot. Perform the entire exercise using mock data, never production secrets.

## References

- [Spring Cloud Config — Redis Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/redis-backend.html)
- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Boot — Working with NoSQL Technologies (Redis)](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Redis Commands — HSET](https://redis.io/docs/latest/commands/hset/)
- [Redis Commands — HGETALL](https://redis.io/docs/latest/commands/hgetall/)
