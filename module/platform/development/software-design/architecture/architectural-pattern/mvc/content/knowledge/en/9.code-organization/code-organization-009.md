# Keeping Platform Configuration Outside Business Code

## 1. Why Separate Configuration from Business Code?

An MVC application typically runs across multiple environments such as development, testing, staging, and production. Each environment may use different network ports, database addresses, connection details, external service endpoints, log levels, or resource limits. These values need to change per deployment without forcing the development team to edit and recompile business rules.

If Controllers, Models, or business classes directly read environment variables, hardcode service URLs, or decide infrastructure settings themselves, application code becomes coupled to the host machine. This hinders testing, impedes consistent deployment, and increases the risk of exposing secrets.

The organizational principle is to **isolate platform configuration into a dedicated configuration boundary, then provide validated values to the components that need them via dependency injection**. The Model remains focused on state and business rules; the Controller continues handling requests and responses; the configuration layer handles connecting the application to its deployment environment.

## 2. Distinguishing Platform Configuration from Business Rules

Not every changeable value is platform configuration. Before deciding where to place a value, understand who owns it, why it changes, and how the system needs to control changes.

| Value Category | Examples | Typically Appropriate Location |
|---|---|---|
| Runtime / platform configuration | HTTP port, database URL, pool size, connection timeout | Environment, config file, secret manager |
| Integration configuration | Payment gateway base URL, queue name, file storage bucket | Externalized configuration and infrastructure adapters |
| Operational configuration | Log level, request limits, environment-based feature toggles | Config server, environment, or feature management |
| Business rules | Order cancellation conditions, tax calculation, refund policy | Domain Model, domain policies, or application services |
| Changeable business policies | Regional fees, limits by customer tier, promotional campaigns | Business policy store or admin tool with authorization and audit |
| Presentation content | Labels, messages, translations, themes | Views, resource bundles, or content systems |

For example, the payment server address is integration configuration. However, the condition "orders are eligible for a refund within 30 days" is a business rule. If the business needs to change this policy without deploying a new release, it can be stored in a policy store with version control, edit permissions, and change history. Do not turn every rule into an environment variable just because it can be configured.

A value may sit at different boundaries depending on the product. Decide based on ownership, frequency of change, audit requirements, scope of application, and effective timing.

## 3. Where Does Configuration Live in MVC Architecture?

In an MVC application, the configuration layer usually sits near the composition root—where application components are instantiated and wired together. In Spring Boot, the composition root typically consists of application configuration, `@Configuration` classes, auto-configuration mechanisms, and the dependency injection container.

```mermaid
flowchart TD
    ENV[Environment / Config file / Secret manager] --> BIND[Configuration binding + validation]
    BIND --> CFG[Configuration objects]
    CFG --> WIRING[Composition root / Dependency Injection]
    WIRING --> CTRL[Controller]
    WIRING --> APP[Application Service]
    WIRING --> ADAPTER[Infrastructure Adapter]
    CTRL --> APP
    APP --> DOMAIN[Domain Model]
    APP --> ADAPTER
    DOMAIN --> APP
```

This flow means:

1. The deployment environment supplies configuration values through managed sources.
2. The framework reads and binds values into typed configuration objects.
3. The application validates values before serving requests.
4. Dependency injection provides configuration objects or initialized adapters to the components that need them.
5. Controllers and Application Services use dependencies through clear contracts; the Domain Model does not need to know whether configuration came from files, environment variables, or a secret manager.

Do not let individual Controllers call `System.getenv()`, read YAML files, or instantiate HTTP clients themselves. Those tasks belong to configuration and infrastructure boundaries.

## 4. What Is Externalized Configuration?

**Externalized configuration** is the practice of supplying configuration to an application from sources outside the source code or deployment artifact. The same artifact can run across multiple environments with different configuration values.

Common sources include:

- Configuration files packaged with the application for non-sensitive defaults.
- Separate configuration files mounted or supplied in the deployment environment.
- Environment variables provided by containers, orchestrators, or deployment platforms.
- Secret managers or vaults for passwords, API keys, certificates, and credentials.
- Config servers or centralized configuration systems when multiple applications share operational policies.

For example, `application.yml` can declare structure and default values:

```yaml
server:
  port: ${SERVER_PORT:8080}

spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

app:
  catalog:
    default-page-size: ${CATALOG_DEFAULT_PAGE_SIZE:20}
  payment:
    base-url: ${PAYMENT_BASE_URL}
```

The `${...}` placeholders allow pulling values from external configuration sources. Defaults like port `8080` or page size `20` can suit development environments. Database and payment connection values have no defaults in this example; the application must receive them from the environment or a secrets management system.

Never commit real passwords, tokens, or private keys into the repository. Committed configuration files should only contain variable names, safe defaults, or non-sensitive data.

## 5. Grouping Configuration Meaningfully

Avoid creating a single `AppConfig` class holding hundreds of unrelated properties. Group configuration by feature or adapter:

```text
config/
├── CatalogProperties.java
├── PaymentProperties.java
├── DatabaseConfiguration.java
├── PaymentClientConfiguration.java
└── WebConfiguration.java
```

For example, catalog configuration can be bound into a typed record:

```java
@ConfigurationProperties(prefix = "app.catalog")
@Validated
public record CatalogProperties(
        @Min(1) @Max(100) int defaultPageSize,
        @Min(1) @Max(200) int maximumPageSize) {
}
```

Enable configuration scanning in the Spring Boot application:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class StoreApplication {
    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

During binding, Spring Boot converts data types and runs validation according to annotations. If required configuration is missing or a value falls outside bounds, the application should fail at startup rather than waiting until a user sends a request to surface the error.

Property names should express meaning and units. For instance, `connect-timeout: 2s` is clearer than an integer `2000` with no stated unit. For durations, use `Duration`; for addresses, use `URI`; for sizes, use appropriate numeric types.

## 6. Providing Configuration to Consuming Components

After binding and validation, configuration is supplied to the application via constructor injection. Consuming components only see a typed dependency, unaware of where the values originated.

Example of a catalog query service using pagination limits:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;
    private final CatalogProperties properties;

    public ProductQueryService(
            ProductRepository repository,
            CatalogProperties properties) {
        this.repository = repository;
        this.properties = properties;
    }

    public Page<ProductSummary> search(
            String keyword,
            int page,
            Integer requestedSize) {
        int size = requestedSize == null
                ? properties.defaultPageSize()
                : Math.min(Math.max(requestedSize, 1),
                           properties.maximumPageSize());

        return repository.search(keyword, PageRequest.of(page, size));
    }
}
```

The Controller does not read environment variables and does not decide resource limits:

```java
@Controller
@RequestMapping("/products")
public class ProductController {
    private final ProductQueryService queryService;

    public ProductController(ProductQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping
    public String list(
            @RequestParam(required = false) String keyword,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(required = false) Integer size,
            Model model) {
        model.addAttribute("products",
                queryService.search(keyword, page, size));
        return "products/list";
    }
}
```

The maximum page limit here is an operational policy protecting query resources. If the system has specific business rules regarding how many products a user is allowed to view, those rules belong in and should be managed by the corresponding business domain.

## 7. Placing Integration Configuration Inside Infrastructure Adapters

External service addresses, timeouts, connection pools, and credentials are infrastructure details. They should be used to initialize adapters, after which the Application Service invokes the adapter through an interface.

Example declaring payment configuration:

```java
@ConfigurationProperties(prefix = "app.payment")
@Validated
public record PaymentProperties(@NotNull URI baseUrl) {
}
```

Creating the client in a configuration class:

```java
@Configuration
public class PaymentClientConfiguration {

    @Bean
    RestClient paymentRestClient(
            RestClient.Builder builder,
            PaymentProperties properties) {
        return builder
                .baseUrl(properties.baseUrl().toString())
                .build();
    }
}
```

The adapter can use `RestClient` to call the payment gateway. The Application Service depends on a contract such as `PaymentGateway`, while the adapter implements that contract using the configured client.

```java
public interface PaymentGateway {
    RefundResult requestRefund(RefundCommand command);
}
```

Consequently, the domain and application layers do not need to know the base URL, HTTP library, or how credentials are supplied. In a real application, clients need timeout, retry, TLS, and connection pool settings configured per operational requirements; retries should only be applied to operations that are safe to retry.

## 8. Profiles and Differences Across Environments

Spring Boot supports profiles to load configurations suited to an environment or deployment mode. Example:

```text
src/main/resources/
├── application.yml
├── application-local.yml
├── application-test.yml
└── application-prod.yml
```

`application.yml` contains common configuration and safe defaults. Profile-specific files should only override values that genuinely differ. Profiles can be activated via environment variables or deployment flags, such as `SPRING_PROFILES_ACTIVE=prod`.

For example, the local environment may enable SQL logging or use a development database; production uses a platform-provisioned database, less verbose logging, and real service endpoints. Never write business conditions like `if (activeProfile.equals("prod"))` inside the Domain Model. Profiles adjust how the application initializes and operates; they should not dictate business policies.

Avoid creating a profile for every minor variation. If profiles overlap too heavily, it becomes difficult to determine which final values are loaded. Keep the structure simple and document which configuration sources are permitted to override others.

## 9. Secrets and Sensitive Information

Database passwords, API keys, tokens, private keys, and certificates must be managed as secrets. Key principles:

- Never commit secrets to Git, including in profile files or example configs.
- Prefer secret managers, vaults, or the deployment platform's native secret mechanisms.
- If using environment variables as a delivery channel for secrets, restrict read permissions and avoid printing values into logs, exceptions, or diagnostic output.
- Use credentials with least privilege and scope appropriate for each service.
- Establish processes for rotating, revoking, and replacing secrets.
- Never pass secrets into View Models, JSON responses, query strings, or flash attributes.
- Never print entire configuration objects if they might contain credentials.

If a secret is exposed in a repository, simply deleting the line in a new commit is insufficient. The exposed secret must be revoked or rotated, and repository history handled according to organizational security procedures.

## 10. Configuration Does Not Replace Business Rules

A common design mistake is moving every number or condition into configuration files to avoid hardcoding. Doing so can make critical rules difficult to govern.

Distinguish between these two examples:

- `payment.connect-timeout = 2s`: connection wait time is a technical decision that varies by network and infrastructure.
- `refund.allowed-within-days = 30`: the refund window is a business policy affecting customer rights and requiring a business owner, change history, effective dates, and access control.

If a business policy needs to change while the application is running, a `RefundPolicyProvider` reading from a managed policy store can be built. The Application Service retrieves the policy through an interface; the Domain Model receives the policy or data needed to decide. Do not let entities read YAML files or call a Config Server.

Values affecting correctness such as tax rates, transaction limits, approval conditions, or claim deadlines must be managed through business governance processes. Clearly determine which value applies to a transaction at a given point in time, whether versioning is needed, and whether changes affect in-flight transactions.

## 11. Validating Configuration at Startup

Applications should detect invalid configuration as early as possible. Useful checks include:

- Do required values exist?
- Do URLs have valid schemes and hosts?
- Are ports, pool sizes, page sizes, and timeouts within allowed ranges?
- Are any settings contradictory, such as minimum greater than maximum?
- Is the right profile activated for the deployment environment?
- Are credentials provided and able to authenticate with required services?

Structural validation can be performed while binding `@ConfigurationProperties`. Connectivity checks to external systems should be weighed against readiness requirements and fault tolerance: not every temporarily unavailable dependency should permanently fail process startup, yet the application should not accept traffic for features it cannot serve.

Startup error messages should state which property is missing or invalid without revealing secret values. For example, report `app.payment.base-url is required` instead of printing the entire payment configuration.

## 12. Testing Applications with Isolated Configuration

Separating configuration keeps tests independent of developer workstations:

| Scope | Testing Approach | What to Verify |
|---|---|---|
| Binding | Use `ApplicationContextRunner` or Spring Boot tests with sample properties | Properties bind to the right types and defaults are accurate |
| Validation | Provide missing or out-of-range values | Context startup fails with a clear message |
| Application Service | Inject fake configs or policies | Use cases enforce the provided limits correctly |
| Infrastructure adapter | Use fake endpoints or mock servers | Client uses the right base URL and timeout; does not accidentally hit live systems |
| Controller | Use MockMvc and mocked services | Controller does not read environment variables directly and returns proper responses |
| Integration | Use dedicated test configuration and test dependencies | Application boots cleanly with deterministic test configuration |

Do not let unit tests rely on `application-prod.yml` or real secrets. Tests should provide explicit, repeatable values. For tests using a Spring context, use `@TestPropertySource`, `@DynamicPropertySource`, or appropriate test configuration.

## 13. Common Configuration Organization Mistakes

1. **Reading environment variables in Controllers or Models:** creates hidden coupling to the host machine and complicates testing.
2. **Hardcoding URLs and credentials:** prevents deploying the same artifact safely across environments.
3. **One monolithic configuration class:** mixes unrelated properties, obscuring clarity and lifecycle management.
4. **Using profiles to alter business logic:** causes policies to differ implicitly across environments.
5. **Putting all rules in YAML:** leaves business policies without proper auditing, versioning, and governance.
6. **Skipping configuration validation:** errors surface only when real user requests are processed.
7. **Logging entire configurations:** can leak passwords, tokens, or sensitive internal endpoints.
8. **Instantiating infrastructure clients inside Controllers:** can create per-request connections and mixes protocol responsibilities with configuration.

## 14. Configuration Organization Workflow

When adding a new configuration setting, follow this sequence:

1. Determine whether it is platform configuration, integration configuration, operational configuration, or a business policy.
2. Choose the appropriate owner and source: default file, profile, environment, config server, or secret manager.
3. Place properties in a clearly named and typed group.
4. Bind to a dedicated configuration object and validate bounds at startup.
5. Supply dependencies via constructor injection or initialize adapters at the composition root.
6. Keep the Domain Model independent of Spring, environment variables, or configuration files.
7. Test default configuration, environment overrides, and missing/invalid cases.
8. Ensure secrets never appear in Git, logs, or responses.

## 15. Conclusion

Keeping platform configuration outside business code allows an MVC application to deploy across multiple environments using the same artifact, simplifies testing, and reduces coupling to specific infrastructure. Configuration should be grouped logically, bound to typed objects, validated at startup, and supplied via dependency injection. Controllers and Models should not read files or environment variables directly.

It is essential to distinguish operational configuration from business policies. Service URLs, timeouts, and pool sizes belong to platform configuration; rules for taxes, refunds, and limits must be managed as business policies with owners and change history. Maintaining this boundary preserves MVC's separation among business logic, presentation, orchestration, and deployment environments.
