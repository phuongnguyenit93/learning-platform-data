# Common Configuration, Environment-Specific Configuration, and Business Data

In a system with multiple Spring Boot applications, not every value an application uses belongs to the same category. Some values are shared defaults used across multiple services; some depend on the deployment environment such as `dev`, `staging`, or `prod`; and others are business data created and modified while processing orders, payments, or inventory management.

Distinguishing these three groups properly keeps a Spring Cloud Config repository clean, reduces duplication, avoids putting business data into Git, and controls blast radius when changes occur. This lesson is framed in the context of centralized configuration management for multiple Spring Boot applications using Config Server, Config Client, and a Git configuration source.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish common configuration, environment-specific configuration, and business data based on purpose, ownership, and change lifecycle.
- Choose the appropriate storage location for a value: a shared configuration file, an application-specific file, a profile-specific file, a secret management system, or a business data store.
- Organize `application.yml`, `application-{profile}.yml`, `{application}.yml`, and `{application}-{profile}.yml` files in Config Server's Git repository.
- Explain how profiles select environment-specific configuration and why precedence must be checked when a property appears in multiple sources.
- Use strongly typed configuration with `@ConfigurationProperties` and govern changes by impact scope.

## 2. Three Categories of Values to Distinguish

### Common Configuration

Common configuration consists of defaults that share the same semantics and can be reused across multiple applications. For example:

- Default log levels across services.
- Default HTTP timeouts when calling internal services.
- Observability properties such as environment label conventions for metrics or default trace sampling rates.
- Date/time formatting conventions or technical limits followed across multiple applications.

Placing values at the shared level keeps services consistent and reduces duplicate declarations. However, share values only when their semantics are genuinely identical. If one service needs a longer timeout because it performs a different kind of workload, allow an application-specific override rather than forcing every service to share one number.

### Environment-Specific Configuration

Environment-specific configuration consists of values that vary based on where the application is deployed or characteristics of the runtime environment. For example:

- URLs and ports for databases, message brokers, or downstream services.
- API addresses for sandbox payment gateways versus live payment gateways.
- Timeouts, connection limits, or log levels chosen per environment.
- Feature flags used for controlled testing.

A setting can be both application-scoped and environment-dependent. For instance, the database URL of `order-service` is application-specific configuration that has different values in `dev` and `prod`. Thus, "shared vs. application-specific" and "environment-specific" are two combinable classification axes rather than three completely isolated buckets.

### Business Data

Business data describes the entities and states that the system manages to carry out business operations. For example:

- Customers, shipping addresses, and account statuses.
- Orders, line items, payment statuses, and refund histories.
- Inventory quantities, batches, and stock movement histories.
- Transactions, invoices, and promotion usage histories.

This data is continuously created, updated, and queried while the system operates. It requires integrity constraints, transactions, business-level authorization, audit logs, and queryability. Therefore, business data belongs in databases, domain services, or dedicated data systems—not stored as configuration properties in Git.

| Criterion | Common Configuration | Environment-Specific Configuration | Business Data |
| --- | --- | --- | --- |
| Purpose | Set reusable technical defaults | Adapt an application to its deployment target | Model business entities and state |
| Examples | Default HTTP timeouts, default log levels | Database URLs, sandbox/prod endpoints | Orders, customers, inventory |
| Change cadence | Usually follows platform or technical standard updates | Follows infrastructure and environment operations | Can change continuously with transactions |
| Typical storage | Shared configuration files in Git | Profile-specific files, env vars, or secret manager | Databases and business data systems |
| Distribution mechanism | Config Server serves to multiple clients | Client receives configuration for active profile | Application queries or consumes events from data systems |

## 3. How to Decide Which Category a Value Belongs To

When encountering a new value, ask several questions before choosing where to store it:

1. **Does this value describe how the application operates or the state of a business activity?** Connection timeout is configuration; order status is business data.
2. **Who is responsible for changing it?** Platform or operations teams typically manage technical configuration; business staff or authorized users create and update business data.
3. **Does the value vary by deployment environment or per transaction?** Downstream service URLs vary by environment; shipping addresses vary per order.
4. **Does it need atomic updates within a business transaction, search, filtering, or per-record history?** If so, a database or business service is usually far better suited than configuration files.
5. **Do changes need code/config review and release alongside a configuration version?** If so, Git and a review workflow may be appropriate.

Some cases lie on the boundary between configuration and data. For example, country codes can be a stable reference list, whereas pricing tables, tax rates, credit limits, or promotion policies carry business meaning, effective date ranges, and audit requirements. If those values are managed by business users, queried, or changed frequently, model them as business data with proper versioning and governance permissions.

Feature flags should also be evaluated by how they are used. A toggle enabling/disabling a feature for phased rollout can be operational configuration. A rule deciding which customers qualify for a discount is business logic or business data. Do not turn every business rule into a pile of configuration keys just because it can be expressed as a boolean or a number.

## 4. Organizing Files in the Git Repository

Spring Cloud Config can read configuration files by application name and profile. A common layout is:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── application-prod.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
├── payment-service.yml
├── payment-service-dev.yml
└── payment-service-prod.yml
```

Role of each file:

- `application.yml`: shared default configuration across applications.
- `application-dev.yml` and `application-prod.yml`: shared configuration when applications run under those respective profiles.
- `order-service.yml`: default configuration specific to `order-service`.
- `order-service-dev.yml` and `order-service-prod.yml`: environment-specific configuration for `order-service`.
- `payment-service...` files follow the same convention for the payment service.

The application name is typically declared via `spring.application.name`. Active profiles determine which environment-specific configuration set the client requests. Config Server reads matching sources and returns an `Environment` containing property sources. The client receives those sources and applies them via Spring Boot's configuration mechanism.

You do not need to create every possible file for every application and every environment. Only create a file when there are properties to manage at that scope. Empty profile files or files duplicating all shared settings make the configuration repository harder to maintain.

## 5. Example of Splitting Configuration

Suppose a system has `order-service` and `payment-service`. Both services share defaults for timeouts and logging, while each service has its own connection settings. Example `application.yml`:

```yaml
platform:
  http:
    connect-timeout: 2s
    read-timeout: 5s
  logging:
    level: INFO
```

These properties are shared technical defaults. `order-service.yml` can add service-specific configuration:

```yaml
order:
  downstream:
    inventory:
      max-connections: 20
      read-timeout: 3s
```

`payment-service.yml` can hold properties specific to payment integration:

```yaml
payment:
  gateway:
    connect-timeout: 4s
    read-timeout: 12s
    retry-count: 2
```

Database endpoint settings for `order-service` can vary by profile. Example `order-service-dev.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: orders_app
```

And `order-service-prod.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://orders-db.internal:5432/orders
    username: orders_app
    password: ${ORDER_DB_PASSWORD}
```

In this example, `ORDER_DB_PASSWORD` is supplied by the deployment environment or a secret management system. Never commit real passwords to Git. Placeholder resolution should be verified against the client configuration and deployment platform in use.

In this example, the database URL is environment-specific configuration; the username is connection configuration; the password is a secret to protect. Order records and inventory quantities remain business data stored in their respective data systems.

## 6. How Profiles Select Environment Configuration

Profiles represent a set of runtime conditions, commonly named `dev`, `test`, `staging`, and `prod`. An application can receive profiles via environment variables or deployment arguments. Example Config Client setup using the Config Data API:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
```

The profile can be passed from the runtime environment, for example:

```text
SPRING_PROFILES_ACTIVE=prod
```

The client then requests configuration for `order-service` with the `prod` profile. In practice, the Config Server address should also be supplied appropriately for the environment. Using the `optional:` prefix in `spring.config.import` allows the application to start when Config Server is unreachable; do this only if safe fallback values exist and the application can still operate properly. For mandatory configuration, let startup fail when required settings cannot be fetched.

Profiles are solely a configuration selection mechanism. Naming a profile `prod` does not create security on its own, encrypt values, or prevent another application from requesting that profile. Read access to Config Server, Git access, and secret access must be controlled separately.

## 7. Precedence Order When Multiple Sources Declare the Same Key

A property may appear in `application.yml`, an application-specific file, a profile file, or local client configuration sources. When multiple sources declare the same key, the application needs clear rules to determine which value takes effect.

Distinguish two steps:

1. **Config Server aggregates sources from the repository:** the server locates files matching the application name and profile, then returns a list of property sources. The ordering of sources in the response affects overrides.
2. **Spring Boot merges sources on the client:** remote configuration is added into `Environment` alongside local files, environment variables, and command-line arguments. Actual precedence depends on the Spring Boot/Spring Cloud versions and Config Client's override policy.

Therefore, do not assume environment variables, profile files, or remote configuration always win in every project. When determining the effective value:

- Query Config Server's endpoint by application, profile, and label—such as `GET /order-service/prod/main`—to inspect the property sources returned by the server.
- Check client configuration and options controlling whether remote settings can be overridden or override local settings. These options must be set on the right side and according to your Spring Cloud version.
- In a secured environment, you can use Spring Boot Actuator diagnostic endpoints such as `/actuator/env` to identify a property's source. Because this endpoint can expose sensitive data, restrict access and mask values appropriately.
- Avoid declaring the same key in multiple places unless intentional. When overriding a value, document the reason and scope clearly.

For example, `platform.http.read-timeout` may default to 5 seconds in `application.yml`, while `order-service` needs 3 seconds. If property source rules give application-specific files higher precedence than shared sources, the 3-second value takes effect for that service. Always verify actual ordering in the server response and runtime environment rather than guessing from filenames.

## 8. Reading Typed Configuration in Spring Boot

When configuration has multiple related properties, group them into a class or record using `@ConfigurationProperties`. This provides structured configuration that is easier to validate and consume than scattering `@Value` strings across code.

Example for `platform.http` properties:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "platform.http")
public record HttpClientProperties(
        Duration connectTimeout,
        Duration readTimeout) {
}
```

The application can enable configuration scanning with `@ConfigurationPropertiesScan` on the startup class or register the class with `@EnableConfigurationProperties(HttpClientProperties.class)`. Then inject `HttpClientProperties` into consuming components.

Using `Duration` for timeouts lets YAML values like `2s` or `500ms` be expressed clearly. For critical configuration, add validation such as `@NotNull`, `@Min`, or suitable constraints so the application catches invalid values at startup.

For example, syntactically valid configuration can still be operationally wrong: a zero timeout, negative connection pool size, or a URL pointing to the wrong environment. Enforcing data types and valid bounds catches a class of errors before the service handles traffic.

## 9. Business Data Should Have Its Own Lifecycle

Suppose `order-service` needs to persist orders. An order has an ID, customer, list of items, total amount, and status. These values are not application configuration. They change per transaction and must be durably stored in a business data system.

If order data were placed into Git as configuration, creating each order would require modifying the repository and triggering configuration distribution. That approach does not support concurrent transactions, querying by customer, data integrity constraints, or state history. It would also fill the configuration repository with potentially sensitive, rapidly growing data.

Similarly, never store current inventory counts, account balances, payment statuses, or customer addresses in Config Server. Applications should read and update such data via repositories, databases, or APIs of the owning domain service.

Some slowly changing reference data—such as region codes or measurement units—can be packaged or centrally managed if small in scale with simple update needs. However, if a catalog is managed by business users, has time-bounded validity, requires search, or needs auditing, treat it as business data and choose an appropriate data store.

## 10. Protecting Secrets in Configuration

Passwords, access tokens, signing keys, and private certificates are secrets. Applications often use them alongside connection settings, yet they require a separate lifecycle and access control.

- Never store plaintext secrets in Git, even in `*-prod.yml` files or production-only branches.
- Prefer Vault or your deployment platform's secret management service; grant secrets to applications by identity with least privilege.
- If using Spring Cloud Config's encryption feature, manage decryption keys outside the repository, restrict encrypt/decrypt endpoints, and establish a key rotation process.
- Protect Config Server with authentication, authorization, and TLS; restrict which applications can read which configurations.
- Never allow secret values to appear in logs, error messages, or diagnostic endpoints.

Separating secrets from Git also clarifies the boundary between connection settings and credentials. For example, a database URL can be stored per profile while its password is retrieved from a secret manager at startup.

## 11. Governing Changes by Scope

A change in `application.yml` can affect many services; a change in `order-service-prod.yml` has a narrower scope. Before updating configuration, identify which clients consume the property and which environments will be impacted.

A governance process should include:

1. **Choose the right scope:** put only truly shared values at the `application` level; place service-specific values in the application's file; place environment-specific values in the matching profile file.
2. **Review changes:** describe the reason, old/new values, and affected applications and environments; require approval from an accountable owner.
3. **Validate before rollout:** verify YAML syntax, data types, required fields, placeholders, and compatibility with the application.
4. **Use reproducible versions:** use labels pointing to branches, tags, or commits according to release policy; record the configuration version running in each environment.
5. **Roll out safely:** test in a non-production environment or small instance subset, watch metrics and logs, and then expand.
6. **Prepare rollback:** keep track of the last known-good label or commit and know how to return instances to that version.

Never use a configuration change to sneak in business data edits or complex business rules. When a change belongs to the business domain, use the corresponding controlled data model and workflow.

## 12. Illustrative Scenario: Two Services, Three Environments

A platform runs `order-service` and `payment-service`, deployed across `dev`, `staging`, and `prod`.

- Both services share default log levels and basic HTTP timeouts. These live in `application.yml`.
- Each service has its own downstream timeouts. These live in `{application}.yml`.
- Database URLs and payment endpoints vary by environment. These live in `{application}-{profile}.yml` or are provided via appropriate deployment settings.
- Database passwords and payment gateway tokens come from a secret manager; they are never committed to Git.
- Orders, payment transactions, and inventory are stored in databases or domain services owning that data.

When changing the default HTTP timeout, the platform team must evaluate both services. When changing the payment gateway's sandbox endpoint, the primary scope is `payment-service` in the relevant environment. When updating an order's status, `order-service` writes business data within a transaction; Config Server is not involved in that operation.

| Change | Appropriate Place to Manage | Scope to Review |
| --- | --- | --- |
| Default HTTP timeout | `application.yml` in Git | Applications using shared defaults |
| Inventory call timeout | `order-service.yml` | `order-service` |
| Production database URL | `order-service-prod.yml` or environment config | `order-service` in `prod` |
| Database password | Secret manager or platform secret store | Applications authorized to read the secret |
| Order status | Business database | Orders and related workflows |
| Current inventory count | Inventory service / data store | Inbound, outbound, and reservation transactions |

## 13. Checklist Before Adding a Property

- [ ] Determined whether this is technical configuration, a secret, or business data.
- [ ] Identified the owner and all applications consuming the value.
- [ ] Selected the right scope: shared, application-specific, or environment profile.
- [ ] Checked whether the property is duplicated in another source.
- [ ] Verified the effective value under actual property sources and override policies.
- [ ] Avoided placing passwords, tokens, or private keys in Git in plaintext.
- [ ] Verified value bounds, data types, access permissions, and rollback plan.

When organizing Spring Cloud Config configuration, keep common configuration for technical defaults that are genuinely shared, use profiles to supply environment-specific values, and let business data follow the lifecycle of business systems. Clear boundaries allow Config Server to distribute configuration consistently while ensuring transaction data, secrets, and business rules are managed properly.
