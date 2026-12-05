# Evaluating Java API, Configuration, and Web Stack Changes During Upgrades

Upgrading Java, Spring Boot, Spring Framework, or Spring Cloud can deliver security patches, performance improvements, and new features, but it can also alter APIs, default configurations, application initialization, or HTTP behavior. For a service broker implementing the Open Service Broker API (OSB API), even a minor change in the web stack can impact the platform: endpoints may no longer be exposed, authentication filters may run out of order, JSON serialization may change data types, or status codes may no longer match the contract.

Therefore, upgrades must be evaluated across multiple layers rather than merely checking whether the source code compiles. For SPRING_CLOUD_SERVICE_BROKER, you must verify compatibility across Java source/binary/runtime, dependencies and BOMs, Spring APIs, configuration, servlet/reactive stacks, Jakarta namespaces, security, serialization, database migrations, and OSB behavior. The goal is to upgrade the technical foundation while preserving the protocol behavior that Cloud Foundry or other platforms depend on.

## 1. Scope of Compatibility to Evaluate

A version upgrade can affect many independent components:

| Layer | What to review | Example risk |
|---|---|---|
| Java language/source | Syntax, type inference, annotations, compiler flags | Code fails to compile under the new or old source level |
| Java runtime/JVM | Bytecode target, module system, GC, TLS, reflection | Old dependencies fail to run on a new JDK |
| Java APIs | Deprecated or removed APIs | Libraries call removed APIs |
| Spring Framework | Bean lifecycle, proxies, validation, HTTP abstractions | Beans are not created or advice does not execute |
| Spring Boot | Auto-configuration, property names, defaults | Endpoints/features are unexpectedly enabled or disabled |
| Spring Cloud | Release train and compatibility with Boot | Incompatible dependencies |
| Web stack | Servlet container or reactive runtime | Routing, timeouts, filters, or body handling change |
| Jakarta namespace | Moving `javax` packages to `jakarta` in EE APIs | Imports and dependencies become incompatible |
| Security | Filter chain, matchers, password encoders, OAuth/TLS | Broker gets locked out or endpoints are exposed |
| Serialization | Jackson, validation, date/time, enum handling | OSB JSON field names or formats change |
| Persistence | Hibernate/JPA, JDBC driver, migration tool | Schema or transaction behavior changes |
| Observability | Actuator, Micrometer, tracing | Health checks or metrics change |
| Build/deployment | Maven/Gradle plugins, container image, startup flags | Artifact builds cleanly but fails in production |

Not every Spring upgrade changes every layer. However, the evaluation checklist must cover them to catch indirect impacts from transitive dependencies and auto-configuration.

## 2. Distinguishing Source, Binary, and Runtime Compatibility

These three concepts are often conflated into one:

- **Source compatibility:** whether the source code can compile after upgrading the compiler/APIs.
- **Binary compatibility:** whether compiled bytecode can link and run against new libraries/runtimes.
- **Runtime compatibility:** whether the application actually runs properly in the new environment, including reflection, class loading, TLS, serialization, and container behavior.

A project may achieve source compatibility without achieving runtime compatibility. For example, code compiles on a new JDK, yet a library using reflection to access internal JDK APIs is blocked by the module system. Or the application compiles and starts, yet the catalog JSON response changes types due to a Jackson upgrade.

When upgrading Java, verify:

- Whether the JDK used to build and the JRE/JDK used to run share the same major version per policy.
- Whether compiler release/target matches the production runtime.
- Whether dependency bytecode is supported by the current runtime.
- Whether libraries use internal JDK APIs or deep reflection.
- Whether TLS providers, cipher suites, truststores, and certificate chains remain compatible.
- Whether JVM flags, GC options, and container memory detection change.
- Whether encoding, timezone, locale, and date/time parsing rely on JVM defaults.

Maven example setting the Java release:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Gradle example:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

These numbers only illustrate how to declare them. Choose the Java version based on the target Spring Boot/Spring Cloud versions, deployment platform runtime, support policy, and actual dependencies; do not upgrade the JDK merely because a newer version was released.

## 3. Building a Version Matrix Before Editing Code

Before changing dependencies, build a current/target table for components that have compatibility relationships:

| Component | Current version | Target version | What to verify |
|---|---|---|---|
| JDK build/runtime | In use | Selected | Java support range of framework and platform |
| Spring Boot | In use | Selected | Spring Framework, embedded server, Jackson, Micrometer |
| Spring Framework | Managed by Boot | Matches target Boot | Deprecated/removed APIs and lifecycle |
| Spring Cloud release train | In use | Matches target Boot | Compatibility verifier/release matrix |
| Spring Cloud Open Service Broker | In use | Selected | API response models and endpoint behavior |
| Servlet container or Reactor Netty | In use | Managed by BOM/Boot | Java, Servlet/Jakarta, and TLS compatibility |
| Jackson | In use | Managed by dependency management | JSON contract and module support |
| Spring Security | In use | Managed by Boot/BOM | Filter chain and authorization rules |
| Database driver/ORM | In use | Selected | JDBC behavior, dialect, and migrations |
| Build plugin | In use | Selected | JDK compatibility and reproducible builds |

Do not upgrade every dependency to the latest version independently. The Spring Boot BOM and Spring Cloud release train are designed to manage versions tested together. Overriding a foundational dependency can create an unsupported combination even when every individual artifact exists.

## 4. Compatibility Between Spring Boot and Spring Cloud

Spring Cloud has release trains corresponding to Spring Boot lines. When upgrading Boot, choose the compatible Spring Cloud release train from Spring Cloud's official compatibility matrix. Do not infer compatibility from version numbers alone or from the fact that Maven/Gradle can download the dependencies.

Process:

1. Determine the current and target Spring Boot versions.
2. Consult the official compatibility matrix to select the Spring Cloud release train.
3. Identify the Spring Cloud Open Service Broker version belonging to that release train or supported with that combination.
4. Verify the Java baseline across the entire stack.
5. Run dependency insight/tree to detect multiple versions of the same library.
6. Check the compatibility verifier if provided by the release train.
7. Run application context and HTTP contract tests on the target combination.

Example dependency management declaration with Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>BOOT_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>CLOUD_TRAIN_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

`BOOT_VERSION` and `CLOUD_TRAIN_VERSION` are placeholders and must be replaced with a verified compatible pair. Do not copy a version pair from another project without checking the Java baseline, dependencies, and release support.

## 5. Checking Deprecated or Removed Java APIs

Upgrading Java or Spring can surface deprecation warnings, followed by API removal in a later major release. Distinguish between:

- Deprecated APIs that still exist: can still run, but need a replacement plan.
- Removed APIs: code or dependencies may fail to compile/link.
- APIs with changed semantics: still compile, but produce different results.
- Internal APIs: carry no compatibility guarantee and can disappear.

Sources to check:

- Compiler warnings for deprecations and unchecked operations.
- Java and Spring Framework release notes.
- Spring Boot migration guides.
- API documentation and Javadoc for used dependencies.
- Static analysis and dependency vulnerability/compatibility reports.

Example stricter compilation:

~~~text
javac -Xlint:deprecation -Xlint:unchecked
~~~

With Maven/Gradle, configure the compiler plugin accordingly to surface warnings in CI. You do not have to turn every warning into an error immediately in a large upgrade if the codebase already has many warnings; you can set a baseline and clean them up in batches, but new warnings must be reviewed.

## 6. Migrating from the javax Namespace to jakarta

A major change when upgrading from older Spring generations to Spring Framework 6/Spring Boot 3 is moving many Jakarta EE APIs from the `javax` package to `jakarta`. For example:

| Old namespace | New namespace |
|---|---|
| javax.servlet | jakarta.servlet |
| javax.validation | jakarta.validation |
| javax.persistence | jakarta.persistence |
| javax.annotation in relevant APIs | jakarta.annotation |
| javax.transaction | jakarta.transaction |

Not every package starting with `javax` moves to `jakarta`. Some Java SE APIs still use `javax`, such as `javax.crypto` or `javax.net.ssl`. Do not perform a global find-and-replace on every `javax` string.

Items to inspect:

- Imports in controllers, filters, servlets, validation, persistence, and transactions.
- Dependencies for Servlet API, Bean Validation, JPA providers, and embedded servers.
- Custom annotations, validators, converters, and exception handlers.
- Third-party libraries still compiled against `javax` while the target application uses `jakarta`.
- Test fixtures and reflection strings containing fully qualified class names.

An older library can pull in `javax` APIs and be incompatible with a Jakarta stack. Upgrade or replace that library; adding both `javax` and `jakarta` APIs to the classpath does not make them compatible because they are distinct types.

## 7. Evaluating Spring API and Extension Point Changes

Spring Framework can change APIs, generic types, constructors, annotation attributes, callbacks, or extension points between major/minor releases. Areas a broker should examine carefully:

- Controller/handler mapping and request body conversion.
- Bean validation and method validation.
- Exception handlers, error responses, and Problem Details if enabled.
- Transaction management and proxy boundaries.
- Reactive return types, Reactor context, and cancellation.
- Application events, `SmartLifecycle`, and graceful shutdown.
- `@ConfigurationProperties` binding and validation.
- Security filter chains and method security.
- HTTP client abstractions and timeout/retry defaults.
- Jackson modules, Kotlin/Java time support, and enum serialization.

If using Spring Cloud Open Service Broker, check the library's migration guide/API for interfaces such as `ServiceInstanceService`, `ServiceInstanceBindingService`, `CatalogService`, and response builders. Do not rely on method names from another version. An interface can change generic types or request/response models without altering the meaning of an OSB endpoint.

## 8. Spring Boot Configuration That May Rename or Change Defaults

An application may start successfully after an upgrade yet use different default configuration. This is a subtle source of bugs because there is not necessarily any compile error.

Property groups to audit:

- Server port, context path, compression, forwarded headers, and graceful shutdown.
- Jackson naming strategy, date/time format, and unknown property handling.
- Datasource URL, pool sizing, timeouts, and transaction behavior.
- Security users, filter chains, CSRF, CORS, and endpoint authorization.
- Actuator exposure, health groups, and readiness/liveness.
- Logging format, tracing, and metric export.
- SSL/TLS, truststores, keystores, and certificate reload.
- Spring Cloud config/import, discovery, and circuit breakers.
- Flyway/Liquibase enablement and migration locations.

Create a configuration table with owners and expected values:

| Property/group | Expected value | Source of value | Verification test |
|---|---|---|---|
| Broker server port | Per deployment contract | Environment/secret config | Startup + HTTP smoke test |
| Context path | Exact OSB base path | Application config | Route contract test |
| Graceful shutdown | Enabled per policy | Application config | SIGTERM integration test |
| Actuator readiness | Exposed for orchestrator | Deployment config | Probe test |
| Datasource pool | Sized for concurrency/load | Environment | Load/connection test |
| Security matchers | Only required OSB and health routes | Security config | Positive/negative auth tests |
| Jackson naming | JSON fields per OSB | ObjectMapper config | JSON schema contract test |

Do not rely on implicit default configuration without recording it. Explicitly declare properties that affect endpoints, security, databases, and lifecycle.

## 9. ConfigurationProperties and Validation

When upgrading Spring Boot, property binding and validation behavior may change due to dependencies or annotation namespaces. A broker should use typed configuration rather than reading scattered strings across the codebase.

Example:

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "broker.provider")
public record ProviderProperties(
        @NotBlank String endpoint,
        @Min(1) int connectTimeoutMillis,
        @Min(1) int readTimeoutMillis) {
}
~~~

This example uses the Jakarta validation namespace for the corresponding stack. If the project still uses `javax` validation, align dependencies and annotations with the target Spring generation. Verify that validation actually runs when binding configuration, and that the application fails fast with an error message that does not leak secrets when a required property is missing.

Tests should cover:

- Valid properties bind properly.
- Missing or wrongly typed properties cause startup to fail clearly.
- Profile/environment overrides apply in the right order.
- Secret references resolve from secure sources.
- Old properties are migrated or rejected, never silently ignored.

## 10. Choosing the Servlet or Reactive Web Stack

Spring Boot can run applications on the servlet stack (e.g., Spring MVC with embedded Tomcat/Jetty/Undertow) or the reactive stack (Spring WebFlux with Reactor Netty). The two stacks have different programming models and constraints.

| Criterion | Servlet/MVC | Reactive/WebFlux |
|---|---|---|
| Request handling | Thread-per-request or corresponding server model | Non-blocking event loop when using reactive servers |
| Return types | Object, ResponseEntity, Callable, etc. | Mono/Flux and reactive types |
| Blocking JDBC | Usually fits the thread model | Must be isolated on bounded elastic or use a reactive driver |
| Filters | Servlet Filter, HandlerInterceptor | WebFilter, WebExceptionHandler |
| Security | Servlet SecurityFilterChain | Reactive SecurityWebFilterChain |
| Testing | MockMvc | WebTestClient |
| Common risks | Thread pool exhaustion | Blocking the event loop, cancellation/context loss |

Do not switch from MVC to WebFlux merely because you are upgrading Spring. Switching the web stack is a separate architectural change that requires evaluating blocking database drivers, provider SDKs, security filters, metrics, test tooling, and backpressure.

If the broker currently uses WebFlux while the provider SDK/JDBC is blocking, bound and isolate the blocking work. Never call blocking JDBC or a blocking provider SDK directly on the event loop. If the broker uses MVC, upgrading the embedded servlet container still requires checking filters, connectors, TLS, and request sizes/timeouts.

## 11. Embedded Server and HTTP Behavior Changes

Upgrading Spring Boot can bring in a new version of Tomcat, Jetty, Undertow, or Reactor Netty. Even if controllers do not change, HTTP behavior can change:

- Header parsing and header size limits.
- Max request body size and multipart handling.
- URI normalization and encoded path handling.
- Connection timeouts, keep-alive, and idle timeouts.
- HTTP/2, TLS protocol, and cipher support.
- Compression and forwarded header processing.
- Graceful shutdown and connection draining.
- Error handling when a client disconnects.

For an OSB broker, verify that endpoint paths and query parameters are not rewritten (for instance, service instance IDs with encoded characters), whether large request bodies get rejected, whether proxy headers are trusted only within the right boundary, and whether load balancer/provider client timeouts align.

Never enable trust-all forwarded headers in public environments. Trust proxy headers only from explicitly configured proxies/load balancers to prevent spoofing scheme, host, or client address.

## 12. Preserving the OSB HTTP Contract When Upgrading the Web Stack

The OSB API is an external contract. Even if Spring controllers, routers, or response models change, the broker must preserve:

- Exact HTTP methods and paths for OSB endpoints.
- Query parameters such as `service_id`, `plan_id`, `accepts_incomplete`, and `operation`.
- API version header and authentication behavior.
- JSON property names and types.
- Status codes matching business states.
- Body schemas for catalog, provision, update, bind, `last_operation`, and error responses.
- Idempotency, async operation, and retry semantics.

For example, a new provision that completes synchronously may return `201`; an operation accepted asynchronously returns `202` with an operation ID; `last_operation` returns `200` with state; a synchronous update returns a response matching the schema. Do not let a Spring upgrade turn an empty `DELETE` response from `200` per OSB contract into `204` simply because the new framework represents empty bodies differently.

Contract tests must run through the real HTTP stack of the Spring application context. Tests calling service methods directly will not catch route, filter, converter, serialization, or status mapping bugs.

## 13. Jackson and JSON Serialization

The Jackson version or `ObjectMapper` configuration can directly impact OSB JSON:

- `snake_case` vs. `camelCase`.
- Null field inclusion.
- Enum serialization.
- Date/time formatting.
- Unknown property handling.
- Polymorphic type metadata.
- Constructor/record binding.
- Custom serializers/deserializers.
- Number coercion and boolean coercion.

Java record example:

~~~java
public record LastOperationResponse(
        String state,
        String description) {
}
~~~

If `ObjectMapper` uses a different naming strategy, JSON might emit `lastOperation` instead of `state`/`description` or other expected OSB fields. Use explicit annotations or serializer configuration on protocol models when needed.

Structural JSON test:

~~~java
client.get()
        .uri("/v2/service_instances/instance-42/last_operation?operation=op-42")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.state").isEqualTo("in progress");
~~~

Do not merely snapshot the entire JSON and treat any diff as a failure. Assert required fields, types, enum values, and any extensions the broker intentionally advertises.

## 14. Spring Security and Filter Ordering

Upgrading Spring Security can change the DSL, matcher behavior, default security settings, and how multiple filter chains are configured. For a broker, ensure:

- OSB endpoints require authentication per broker configuration.
- The catalog is not accidentally left public if policy requires protection.
- Actuator health/readiness endpoints expose only what is necessary.
- Internal drain/management endpoints are not reachable from untrusted networks.
- CSRF policy suits machine-to-machine APIs and is not disabled more broadly than needed.
- CORS does not allow wildcards on credentialed endpoints without justification.
- Error responses do not leak authentication details.
- Role/tenant authorization still applies after URL matcher changes.

Example `SecurityFilterChain` structure:

~~~java
@Bean
SecurityFilterChain brokerSecurity(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/actuator/health/**").permitAll()
                    .requestMatchers("/v2/**").authenticated()
                    .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
}
~~~

This is an illustrative example, not a complete production configuration. You must add a password encoder, secret sourcing, TLS termination, appropriate CSRF policy, actuator exposure, and separate chains if the application has multiple endpoint types. Contract/security tests must verify both permitted and denied requests.

## 15. Validation and Error Responses

Upgrading Spring can change how Bean Validation detects errors, which exceptions are thrown, or how exception handlers turn them into HTTP responses. If the framework starts returning Problem Details by default, the broker must still ensure error JSON conforms to the OSB contract.

Check:

- Field validation returns the right status and stable error code.
- Missing/malformed JSON causes no side effects.
- Constraint violations do not expose stack traces.
- Provider exceptions map to safe error responses.
- `200` is never returned with a business error body.
- Error handlers do not swallow status codes or operation metadata.
- Validation across query/path/headers and body is consistent.

Have dedicated tests for `400`, `401`, `404`, `409`, `412`, `422`, and `5xx` errors according to broker endpoints/configuration. Do not assume a Java exception maps to the same HTTP status across every Spring version.

## 16. Transaction, Persistence, and ORM Compatibility

A Spring Boot upgrade can pull in new Hibernate/JPA, transaction manager, or JDBC driver versions. These changes affect the operation store and idempotency:

- Flush timing or transaction boundaries change.
- Lazy loading and proxy behavior differ.
- SQL dialect or generated SQL changes.
- Optimistic locking/version columns behave differently.
- Connection pool defaults and timeouts change.
- Database drivers change type mapping or TLS.
- Migration tools change validation/checksum behavior.

For a broker, pay special attention to transactions writing operations and outbox records. The broker must never return `202` before the transaction containing the operation record and outbox intent has committed. If an upgrade alters reactive transaction propagation or proxy boundaries, a success response might go out before the operation record is durable.

Test rollback, duplicate requests, concurrent updates, and worker restarts. Do not rely on H2 tests if production uses PostgreSQL/MySQL with different semantics; use Testcontainers or a compatible database in integration tests.

## 17. Spring Cloud Open Service Broker API Compatibility

Spring Cloud Open Service Broker provides abstractions to implement catalog, provision, update, deprovision, binding, and `last_operation`. When upgrading the library, verify:

- Service implementation interfaces and method signatures.
- Request/response model constructors, builders, and accessors.
- Async response flags and operation fields.
- Capability declarations in the catalog.
- Mapping of `context`, `bind_resource`, and `parameters`.
- Error mapping and exception types.
- Retrieval APIs for service instances/bindings if capabilities are declared.
- Authentication and version handling provided by the framework.
- WebFlux/MVC integration and test utilities.

Do not change business semantics just to adapt to new Java APIs. If builders or interfaces change, build an adapter at the framework boundary and keep domain use cases stable.

Architecture example:

~~~text
OSB HTTP endpoint
      |
Spring Cloud Open Service Broker adapter
      |
Application use case
      |
Domain model / operation state machine
      |
Provider adapter + persistence
~~~

Separating framework response models from domain models makes upgrading Spring Cloud Open Service Broker easier. The adapter handles request/response mapping; the domain layer continues managing idempotency, provider state, and lifecycle.

## 18. Configuring Timeouts and Retries After an Upgrade

A new version can change HTTP client default timeouts or retry behavior. If timeouts shorten, provider operations may be treated as failed prematurely; if timeouts lengthen, threads or connections are held too long.

Audit:

- Connect timeouts and response/read timeouts.
- Connection pool max connections, pending acquire timeouts, and idle eviction.
- Retryable statuses/exceptions and retry counts.
- Backoff, jitter, and `Retry-After`.
- Circuit breaker thresholds and half-open behavior.
- Cancellation on client disconnect or shutdown.
- Load balancer timeouts relative to broker/provider clients.

Do not automatically retry `POST`/`PUT` requests with side effects unless there is an idempotency key or read-before-retry. An HTTP client retry can create duplicate provider resources if the first request reached the provider and only the response was lost.

## 19. Actuator, Health Checks, and Metrics

Upgrading Boot/Micrometer can alter endpoint exposure, metric names, tags, or histogram configuration. For a broker, verify:

- Readiness reflects the ability to accept new requests.
- Liveness does not depend on every transient provider being healthy.
- Database/queue health contributors have timeouts and do not block the event loop.
- Metric names/tags do not change out from under dashboards/alerts.
- Histogram buckets and percentiles still align with SLOs.
- Prometheus endpoints are exposed only over appropriate networks and permissions.
- Tracing does not log secrets or sensitive payloads.

If a metric name changes, dashboards may show gaps or alerts may stop firing even while the application runs. Compare the metric inventory before and after the upgrade and update dashboards/rules in the same release.

## 20. Logging, Tracing, and Context Propagation

Upgrading Spring, Reactor, or Micrometer Tracing can affect MDC, trace context, and propagation across threads/event loops. This matters when the broker handles async operations:

- The correlation ID from the HTTP request must be attached to the operation record.
- Workers running after the HTTP request must restore trace/correlation metadata from persistence/messages.
- Reactor Context does not automatically survive after an operation is enqueued.
- Do not assume thread-local MDC propagates automatically across every scheduler.
- Trace sampling must not drop mandatory audit events.
- Logs must mask `Authorization`, passwords, tokens, and binding credentials.

Contract tests do not replace observability tests. Add integration tests verifying that correlation IDs appear in provider call and worker logs/traces without containing secrets.

## 21. Step-by-Step Upgrade Workflow

A safe process should be broken into small stages:

1. **Inventory:** list Java, Boot, Cloud train, Open Service Broker, web server, security, JSON, persistence, and build plugins.
2. **Compatibility review:** check release notes, migration guides, Java baselines, and dependency matrices.
3. **Baseline tests:** run unit, integration, contract, security, and performance tests on the current version.
4. **Build/toolchain upgrade:** upgrade JDK/build plugins first if needed, keeping framework dependencies stable to isolate issues.
5. **Framework upgrade:** upgrade Boot and the Cloud train as a supported pair; address APIs/deprecations/Jakarta.
6. **Configuration migration:** update properties and defaults explicitly.
7. **Web/security migration:** verify the servlet/reactive stack, filters, serialization, and error mapping.
8. **Persistence migration:** evaluate schema, drivers, ORM, transactions, and outbox.
9. **Contract verification:** run OSB HTTP contract tests and platform integration tests.
10. **Staging/canary:** deploy to a production-like environment and test catalog/provision/bind/update/unbind/deprovision.
11. **Production rollout:** rolling deployment with backward compatibility and sufficient capacity.
12. **Post-deploy verification:** check readiness, operation backlog, error rates, latency, provider jobs, and consumer connectivity.

Do not change the JDK, Boot, Cloud train, web stack, and database driver all at once without a compelling reason. Separating changes helps pinpoint root causes and roll back cleanly.

## 22. Using the Dependency Tree to Find Conflicts

The dependency tree shows which artifacts pull in which library versions. Inspect it before and after upgrading to find:

- Multiple versions of the same artifact.
- Dependencies overridden outside the BOM.
- Legacy libraries pulling `javax` APIs into a Jakarta stack.
- Duplicate logging implementations.
- Mismatched Jackson module versions.
- Both `javax` and `jakarta` Servlet APIs present.
- Reactor/Netty versions out of sync with the Spring Cloud BOM.
- Vulnerabilities or end-of-life dependencies.

Maven:

~~~text
mvn dependency:tree
mvn help:effective-pom
~~~

Gradle:

~~~text
./gradlew dependencies
./gradlew dependencyInsight --dependency jackson-databind
~~~

These are inspection commands for the project team to run in the workspace/build pipeline. When resolving conflicts, prefer a compatible BOM and upgrade/replace the library pulling the old version rather than adding arbitrary overrides.

## 23. Testing Before and After an Upgrade

Keep the same test suite across old and new versions to compare behavior. Minimum test groups:

| Group | What must be proven |
|---|---|
| Compile/API | Source builds cleanly; no removed APIs or signature mismatches |
| Application context | Beans, auto-configuration, and configuration binding are correct |
| Catalog contract | Service/plan IDs, capabilities, and JSON schema do not change unintentionally |
| Provision | Status/body, sync/async, idempotency, and provider mapping are correct |
| Update | Plan/parameter transitions, `previous_values`, and error mapping are correct |
| Bind/unbind | Credentials, binding lifecycle, and revoke behavior are correct |
| Deprovision | Delete semantics and retries do not create orphans |
| Last operation | Operation IDs, state values, and polling responses are correct |
| Security | Authentication, authorization, tenant isolation, and TLS are correct |
| Serialization | `snake_case`, nulls, enums, date/time, and numeric types are correct |
| Persistence | Transactions, outbox, optimistic locking, and migrations are correct |
| Shutdown | Readiness, graceful drain, and worker recovery are correct |
| Observability | Health, metrics, logs, and traces continue working |
| Performance | Latency, throughput, memory, and connection pools do not regress past thresholds |

An "application starts" test is not enough. Execute OSB operations over real HTTP and verify provider side effects using mocks/stubs or a sandbox.

## 24. Contract Snapshots and Regression Testing

Store catalog/request/response fixtures per OSB API version and compare before/after upgrades. Snapshots should focus on critical contract fields:

- JSON property names and types.
- HTTP statuses and headers.
- Error codes.
- Operation state vocabulary.
- Catalog capabilities.
- Binding credentials shape (using synthetic secrets).

Do not snapshot provider-generated IDs or dynamic timestamps as fixed values. Normalize these fields in test fixtures. Never allow snapshots to contain production credentials.

Assertion example:

~~~java
client.get()
        .uri("/v2/catalog")
        .header("X-Broker-API-Version", "2.17")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
        .expectBody()
        .jsonPath("$.services[0].id").isEqualTo("postgres-service")
        .jsonPath("$.services[0].plans[0].id").isEqualTo("standard");
~~~

Tests should run with the same security filters and serialization configuration as production. If a test slice omits auto-configuration, add an application-context contract test.

## 25. Rolling Deployment and Backward Compatibility

During a rolling deployment, old and new replicas run concurrently. Therefore:

- The database schema must be readable/writable by both versions during the transition.
- Event/message payloads must be backward-compatible or versioned.
- Cache keys and serialized objects must not change incompatibly all at once.
- Operation states created by the old version must be readable by new workers.
- Old workers must not overwrite new states using old enums/formats.
- API responses sent to the platform must stay consistent across replicas.
- Health/readiness behavior must be consistent so load balancers do not misroute traffic.

For schema changes, use expand-migrate-contract: add fields/tables first, deploy compatible code, backfill, switch reads/writes, and remove old structures in a later release. Never bundle a destructive migration with a framework upgrade if rolling back to the old artifact may still be required.

## 26. Rolling Back When a Framework Upgrade Fails

Rolling back the application can be simpler than rolling back a schema or data format. Before deploying, verify:

- Whether the old artifact can run against the expanded schema.
- Which migrations are irreversible.
- Whether new configs are compatible with old code.
- Whether new messages can be read by old workers.
- Whether caches/sessions contain objects serialized with new classes.
- Whether old/new versions can run side by side during rollout.

If a schema migration has already run, do not blindly run a down migration. You can keep the expanded schema and roll back the code first. For incompatible data format changes, perform a forward-fix or restore according to the approved runbook and RPO/RTO.

## 27. Example Web Stack Configuration to Compare

An application configuration can make critical behaviors explicit rather than relying on defaults:

~~~yaml
server:
  port: 8080
  shutdown: graceful
  forward-headers-strategy: framework

spring:
  application:
    name: service-broker
  jackson:
    default-property-inclusion: non_null
  lifecycle:
    timeout-per-shutdown-phase: 45s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

This is an example illustrating properties you may need to manage; concrete values must match your architecture and target Boot version. Do not expose Actuator broadly on public interfaces without a corresponding security policy. If the broker sits behind a reverse proxy, use only a forwarded-header strategy appropriate for the trusted topology.

## 28. Performance and Resource Testing After an Upgrade

An upgrade may preserve the contract while increasing latency or memory usage. Check:

- P50/P95/P99 latency for catalog, provision, bind, and `last_operation`.
- Throughput and request concurrency.
- JVM heap, metaspace, direct memory, and GC pauses.
- Servlet thread pool or Reactor event-loop utilization.
- HikariCP active/idle/pending connections.
- HTTP client connection pool and pending acquires.
- Queue lag and oldest operation age.
- CPU throttling, container memory limits, and restart counts.

Compare under the same workload, dataset, and environment. If latency rises, analyze metrics/profiling before blindly raising resource limits. Test both cold start and steady state because class loading, JIT, and connection initialization can produce different results.

## 29. Controlling Configuration and Secret Changes

Upgrades can alter property binding or secret integration. Never write credentials into default config files or commits. Use the secret manager/environment injection supported by the platform.

When renaming a property:

1. Identify old and new properties.
2. Update deployment manifests/ConfigMaps/secret references.
3. If rolling deployment is needed, support both properties during the transition period.
4. Warn when the old property is still in use.
5. Remove the old alias once all environments have migrated.
6. Verify no secrets are copied into logs when configuration binding fails.

Do not leave both properties active with conflicting values without defined precedence. Fail fast if configuration conflicts rather than silently picking one value.

## 30. Common Upgrade Mistakes

**Upgrading Boot while keeping an incompatible Cloud release train:** dependencies may resolve, yet the application context fails or runtime behavior is unstable. Choose pairs from the compatibility matrix.

**Overriding Jackson/Netty individually:** creates version skew outside the BOM. Inspect the dependency tree and use unified dependency management.

**Replacing all `javax` with `jakarta`:** breaks Java SE packages that still belong to `javax`. Migrate only relevant Jakarta EE APIs.

**Switching from MVC to WebFlux at the same time as upgrading Boot:** changes the thread model, filters, and blocking behavior. Split it into a separate migration.

**Relying on default properties:** security, serialization, or timeouts change without a config diff. Declare critical properties explicitly and test.

**Running only unit tests:** misses routing, status mapping, header, or JSON bugs. Run HTTP contract tests.

**Upgrading Spring Security without testing negative cases:** endpoints may be unexpectedly opened or locked down. Test auth/authorization per route.

**Upgrading the ORM without checking transactions:** operations and outbox may no longer be atomic as before. Run database integration tests.

**Rolling back code without checking schema/message compatibility:** old versions cannot read new data. Use expand-migrate-contract and a rollback plan.

**Ignoring metrics after an upgrade:** dashboards/alerts lose data due to metric renames. Compare the metric inventory and update rules.

## 31. Runbook for Evaluating a Version Upgrade

| Phase | Action | Evidence to retain |
|---|---|---|
| Inventory | Capture current dependencies/build/runtime/config | Dependency tree, effective POM, config manifests |
| Compatibility | Check Java, Boot, Cloud, OSB library, and container matrices | Compatibility decision record |
| Baseline | Run tests and measure latency/resources before upgrading | CI reports, dashboard snapshots |
| Upgrade | Upgrade toolchain/framework layer by layer | Commits and migration notes |
| Config diff | Compare properties/defaults/security/web behavior | Reviewed config diff |
| Contract | Run catalog/lifecycle/error/header tests | Contract test report |
| Integration | Run database/provider/queue/security tests | Integration report |
| Staging | Test deployment, rolling updates, and rollbacks | Deployment rehearsal |
| Production | Canary/rolling release and monitor SLOs | Change record, metrics |
| Close | Confirm compatibility and update support matrix | Upgrade sign-off |

If any step fails, record the affected compatibility layer and decide: fix code, swap dependency, keep the old version, change configuration, or defer the upgrade. Never proceed simply because the build is green if contract or security tests are red.

## 32. Pre-Release Checklist

- [ ] Build/runtime JDK is within the support range of the target Spring Boot and Spring Cloud.
- [ ] Spring Boot and Spring Cloud release train form a compatible combination.
- [ ] Spring Cloud Open Service Broker APIs are verified against the target version.
- [ ] Dependency tree has no unintended version skew.
- [ ] Deprecated/removed Java APIs and internal APIs have been audited.
- [ ] Jakarta namespace migration is handled properly without globally replacing `javax`.
- [ ] Servlet/reactive web stack has not changed unintentionally.
- [ ] Server routes, timeouts, forwarded headers, and graceful shutdown have been tested.
- [ ] Security filter chain, authentication, authorization, and actuator exposure have been tested.
- [ ] Jackson JSON contract and OSB response statuses/bodies remain valid.
- [ ] `@ConfigurationProperties`, property names, and defaults have been audited.
- [ ] Database drivers, ORM, transactions, outbox, and migrations have been checked.
- [ ] Health, metrics, logs, and tracing remain operational.
- [ ] Rolling deployment and rollback are schema/message compatible.
- [ ] Performance/load tests meet defined thresholds.
- [ ] Deployment runbook and staging/canary evidence are ready.

## 33. Deployment Sequence for a Service Broker

For SPRING_CLOUD_SERVICE_BROKER, the following sequence can be applied:

1. Record current Java, Spring Boot, Spring Cloud, Open Service Broker library, web server, and dependencies.
2. Select JDK and Spring version set from the official compatibility matrix.
3. Upgrade the build toolchain and resolve compile/deprecation warnings.
4. Upgrade Boot/Cloud as a compatible pair, addressing Jakarta namespaces and API changes.
5. Audit configuration properties, security defaults, Actuator, and web server settings.
6. Verify the MVC/WebFlux model, blocking provider/database calls, and timeouts.
7. Verify JSON serialization and the OSB HTTP contract.
8. Verify transactions, operation store, outbox, database drivers, and migrations.
9. Run contract, security, integration, concurrency, performance, and shutdown tests.
10. Test rolling deployment, recovery, and rollback in staging.
11. Canary in production, monitoring SLOs and operation backlogs before completing rollout.
12. Update the dependency support matrix and runbook for the next upgrade.

A successful upgrade is not just an application that compiles and starts. A service broker must keep OSB endpoints, JSON, statuses, authentication, and lifecycle operations stable while runtime, framework, configuration, and web stack change. Systematically evaluating each compatibility layer, testing over real HTTP, and deploying in stages catches breaking changes early, lowers production risk, and ensures the broker platform can continue managing service instances safely.
