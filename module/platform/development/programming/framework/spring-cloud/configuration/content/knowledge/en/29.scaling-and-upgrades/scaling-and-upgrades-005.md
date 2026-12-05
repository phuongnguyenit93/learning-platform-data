# Scope of Customizing ConfigDataLocationResolver and ConfigDataLoader

Spring Boot Config Data allows an application to load configuration from multiple sources through the `spring.config.import` property. Beyond built-in locations such as files, classpath, config trees, or Spring Cloud Config Server, a library can add its own custom scheme using two SPIs: `ConfigDataLocationResolver` and `ConfigDataLoader`.

The two SPIs have distinct responsibilities. The resolver recognizes and parses a location string, then converts it into one or more structured resources. The loader reads each resource, fetches data from the corresponding source, and returns `PropertySource` entries for Spring to add to the Environment. This boundary makes it possible to extend Config Data without rewriting Spring Boot's entire startup pipeline.

In a Spring Cloud Configuration system, this mechanism is useful when an application needs to load additional data from a proprietary source, such as mounted files, an internal configuration service, or a specialized data store. Be clear about the scope: Config Data resolvers/loaders execute inside each client application; if the goal is serving centralized configuration to many applications through a unified endpoint, a Config Server-side extension may be a better fit.

## 1. At What Stage Does the Config Data SPI Run?

Spring Boot processes Config Data very early in startup, before the regular `ApplicationContext` is fully constructed. While reading `spring.config.import`, the framework parses locations, finds matching resolvers, creates resources, and calls loaders to obtain PropertySources.

~~~mermaid
flowchart TD
    A[SpringApplication startup] --> B[Read spring.config.import]
    B --> C[ConfigDataLocationResolver]
    C --> D[ConfigDataResource]
    D --> E[ConfigDataLoader]
    E --> F[ConfigData + PropertySource]
    F --> G[Spring Environment]
    G --> H[ApplicationContext]
    H --> I[ConfigurationProperties / beans]
~~~

Resolvers and loaders participate in Config Data bootstrap, so they do not behave like regular service beans. Do not rely on `@Autowired`, `@Value`, repository beans, or an application context `@Configuration` class to perform data loading. Values needed to locate the source must come from the location string, an appropriate bootstrap context, or the runtime environment available at this stage.

## 2. Separation of Responsibilities Between Resolver and Loader

| Component | Responsibility | Example |
| --- | --- | --- |
| `ConfigDataLocationResolver` | Recognizes scheme, parses location, determines resources to read | Receives `acme:/etc/orders/orders.properties` |
| `ConfigDataResource` | Describes an immutable resource and its optional status | Holds file path, URI, or source identifier |
| `ConfigDataLoader` | Reads the resource, parses data, and builds PropertySources | Reads properties files or calls a config API |
| `ConfigData` | Wraps the PropertySources created by the loader | Returns the property source list to Spring |

A well-designed resolver handles only routing and describing resources. It should not load large contents or assemble the entire Environment itself. The loader is where I/O and conversion into PropertySources happen.

This separation brings a practical advantage: location syntax can stay stable while how the source is read evolves. For example, `acme:` may initially read mounted files, and later the loader can be swapped for an adapter calling an internal service while clients keep using the same consistent import syntax.

## 3. When Should You Extend Config Data?

A custom scheme may be suitable when:

- The application needs to read a configuration format or source not supported by built-in Config Data.
- Multiple applications share a client library to read from an internal configuration system.
- One concise location needs to expand into multiple resources, such as a shared file and profile-specific files.
- You need control over how data is parsed, validated, and inserted into the Spring Environment.
- The configuration source can be safely accessed during bootstrap.

Consider a different integration approach when:

- You need centralized application/profile/label management, per-service authorization, auditing, and configuration rollouts across many clients: Spring Cloud Config Server provides a server/client model with extensible backends.
- The source is Vault and primary needs are secret lifecycle, leases, or dynamic credentials: prefer an appropriate Spring Cloud Vault integration.
- The source is a standard file or config tree: use Spring Boot's built-in locations instead of inventing a new scheme.
- Dynamic configuration updates after startup are required: you must design a dedicated Environment/bean update mechanism; the Config Data SPI by itself is not a runtime watch-and-refresh mechanism.

An extension should own only what it can execute and test cleanly. Do not turn a resolver into a second Config Server with ad-hoc authentication, caching, versioning, and event distribution if those capabilities already belong to the central configuration system.

## 4. Location Syntax and Custom Prefixes

Example of a library supporting the `acme:` scheme:

~~~yaml
spring:
  config:
    import: "acme:/etc/orders/orders.properties"
~~~

The resolver receives the location and checks the prefix. If the location matches its scheme, the resolver extracts the remainder to construct resources. Other resolvers should not mistakenly claim this location.

Optional imports can be allowed:

~~~yaml
spring:
  config:
    import: "optional:acme:/etc/orders/extra.properties"
~~~

The `optional:` prefix is handled by Config Data. The resolver must preserve the optional flag in the resource so the loader knows how to behave when the resource does not exist. Do not strip or reinterpret `optional` using custom syntax.

Define clear syntax:

| Location Part | Example Meaning |
| --- | --- |
| `acme:` | Scheme registered by the library |
| `/etc/orders/orders.properties` | Resource identifier |
| `optional:` | Permits skipping a non-existent resource per Config Data rules |
| profile suffix | Profile-specific resource if supported by the backend |

Avoid embedding passwords, access tokens, or secrets directly in the location. Location strings can appear in startup logs, exceptions, diagnostics, or metadata. Locations should hold source identifiers; credentials must be supplied via an appropriate secret mechanism.

## 5. Creating an Immutable ConfigDataResource

The resource is the intermediary object between resolver and loader. It should contain enough information for the loader to know what to read, while preserving the optional flag.

Example:

~~~java
package com.example.configdata;

import org.springframework.boot.context.config.ConfigDataResource;

public final class AcmeConfigDataResource extends ConfigDataResource {

    private final String path;

    public AcmeConfigDataResource(String path, boolean optional) {
        super(optional);
        this.path = path;
    }

    public String getPath() {
        return this.path;
    }

    @Override
    public String toString() {
        return "AcmeConfigDataResource[path=" + this.path + "]";
    }
}
~~~

In real applications, the resource should be designed as a value object:

- Fields are `final`, immutable after construction.
- The constructor validates path/URI format.
- `equals` and `hashCode` reflect the resource identifier if the framework or extension needs to detect duplicate resources.
- `toString` does not expose credentials, tokens, or configuration data.
- Optional status is propagated from `ConfigDataLocation` to the resource.

Do not store secret contents inside the resource. Resources can be retained in logs or exceptions; they should only describe the source location or identifier.

## 6. Writing a ConfigDataLocationResolver

The resolver recognizes the scheme and converts locations into resources. The example below supports properties files with the `acme:` prefix:

~~~java
package com.example.configdata;

import java.util.List;

import org.springframework.boot.context.config.ConfigDataLocation;
import org.springframework.boot.context.config.ConfigDataLocationResolver;
import org.springframework.boot.context.config.ConfigDataLocationResolverContext;
import org.springframework.boot.context.config.Profiles;
import org.springframework.core.Ordered;

public final class AcmeConfigDataLocationResolver
        implements ConfigDataLocationResolver<AcmeConfigDataResource>, Ordered {

    private static final String PREFIX = "acme:";

    @Override
    public boolean isResolvable(ConfigDataLocation location) {
        return location.hasPrefix(PREFIX);
    }

    @Override
    public List<AcmeConfigDataResource> resolve(
            ConfigDataLocationResolverContext context,
            ConfigDataLocation location) {

        String path = location.getNonPrefixedValue(PREFIX);
        if (path.isBlank()) {
            throw new IllegalArgumentException(
                    "acme: location must specify a resource path");
        }

        return List.of(
                new AcmeConfigDataResource(path, location.isOptional()));
    }

    @Override
    public List<AcmeConfigDataResource> resolveProfileSpecific(
            ConfigDataLocationResolverContext context,
            ConfigDataLocation location,
            Profiles profiles) {

        String basePath = location.getNonPrefixedValue(PREFIX);
        return profiles.getActive().stream()
                .map(profile -> new AcmeConfigDataResource(
                        addProfileSuffix(basePath, profile),
                        location.isOptional()))
                .toList();
    }

    private String addProfileSuffix(String path, String profile) {
        int extensionIndex = path.lastIndexOf('.');
        if (extensionIndex < path.lastIndexOf('/')) {
            return path + "-" + profile;
        }
        return path.substring(0, extensionIndex)
                + "-" + profile
                + path.substring(extensionIndex);
    }

    @Override
    public int getOrder() {
        return Ordered.LOWEST_PRECEDENCE;
    }
}
~~~

The snippets above illustrate the Config Data API as of Spring Boot 3.x and Java 17+. If your library still targets Spring Boot 2.4/older Java, adapt Java APIs such as `List.of()` and `Stream.toList()` accordingly and compile-check against the exact target Boot version.

Key points:

- `isResolvable` must match only the scheme owned by the extension.
- `resolve` parses the location and creates baseline resources.
- `resolveProfileSpecific` creates per-profile resources when the source has profile-specific conventions.
- `location.isOptional()` is propagated to the resource.
- `getOrder()` determines resolver ordering when multiple implementations are registered.

The profile suffix snippet above assumes filenames like `orders.properties` and `orders-prod.properties`. If the backend uses URLs, path hierarchies, or a different profile separator, define the corresponding convention. Do not blindly append profile suffixes to encoded URIs or paths containing query strings.

If the source has no per-profile data, the resolver can omit creating profile-specific resources. If it does, explicitly define profile ordering and precedence between shared files and per-profile files; test with multiple active profiles.

## 7. Resolver Order and Avoiding Misclaimed Locations

An application may include multiple Config Data libraries. The framework needs to pick the right resolver for each location. If a resolver is too broad—for instance, accepting every string that is not a standard URL—it can conflict with another library's resolver.

Principles:

- Use a dedicated, short, cleanly namespaced scheme.
- `isResolvable` checks the prefix precisely.
- Use `Ordered` or `@Order` only when there is a processing-order reason.
- Do not use ordering to hijack locations belonging to another resolver.
- If multiple resolvers might match a location, design prefixes so only one resolver accepts it.
- Test when the extension is used alongside default import locations and other extensions.

Resolver order governs how the framework finds the implementation to handle a location. It is not the precedence order of property values in the Environment. These two concepts must never be used interchangeably.

## 8. Writing a ConfigDataLoader

The loader receives a resource, reads its content, and produces PropertySources. The example below reads Java properties files:

~~~java
package com.example.configdata;

import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;

import org.springframework.boot.context.config.ConfigData;
import org.springframework.boot.context.config.ConfigDataLoader;
import org.springframework.boot.context.config.ConfigDataLoaderContext;
import org.springframework.core.env.MapPropertySource;

public final class AcmeConfigDataLoader
        implements ConfigDataLoader<AcmeConfigDataResource> {

    @Override
    public ConfigData load(
            ConfigDataLoaderContext context,
            AcmeConfigDataResource resource) throws IOException {

        Path path = Path.of(resource.getPath());

        Properties properties = new Properties();
        try (Reader reader = Files.newBufferedReader(
                path, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }
        catch (NoSuchFileException ex) {
            if (resource.isOptional()) {
                return new ConfigData(List.of());
            }
            throw ex;
        }

        Map<String, Object> values = new LinkedHashMap<>();
        properties.forEach((key, value) ->
                values.put(String.valueOf(key), value));

        MapPropertySource propertySource = new MapPropertySource(
                "acme:" + resource.getPath(), values);

        return new ConfigData(List.of(propertySource));
    }
}
~~~

This example illustrates a loader for local files. In production, you must control allowed directories, symlinks, file permissions, and OS permissions of the user running the application. Do not allow an arbitrary location to read any file on the host.

The loader can use `ConfigDataLoaderContext` to access the bootstrap context or an appropriate resource loader. Do not pull dependencies from the regular `ApplicationContext`, because that context has not been initialized yet during the Config Data stage.

If the loader reads an HTTP API or remote configuration store, add timeouts, TLS verification, authentication, bounded retries, and response code handling. Never retry indefinitely during startup; doing so can hang the application and obscure configuration errors.

## 9. Optional Resources and Handling Missing Resources

Optional imports are useful when a resource only supplements configuration and the application has safe fallbacks. Example:

~~~yaml
spring:
  config:
    import: "optional:acme:/etc/orders/extra.properties"
~~~

The loader must distinguish missing resources from content errors or security failures:

| Scenario | Appropriate Handling |
| --- | --- |
| Optional file does not exist | Return no PropertySources or use Config Data's appropriate not-found mechanism |
| Required file does not exist | Fail startup with a clear resource error message |
| File exists but has invalid format | Report a parse error; do not silently ignore |
| Insufficient read permissions | Report a permission error; do not pretend the resource does not exist |
| Server returns 401/403 | Report an authentication/authorization error; do not treat as optional missing |
| Timeout or network failure | Apply bounded retries and fail per policy |

The loader example above returns an empty `ConfigData` when an optional resource does not exist and lets `NoSuchFileException` propagate if a required resource is missing. For more complex backends, you can use Config Data's dedicated not-found exception to preserve consistent optional semantics. Never catch all exceptions and return an empty list; that turns security, parse, or network failures into silent default configurations.

## 10. Registering Resolver and Loader

Resolvers and loaders must be registered so Spring Boot discovers them. For the Config Data SPI, use `META-INF/spring.factories` inside the extension JAR:

~~~properties
org.springframework.boot.context.config.ConfigDataLocationResolver=\
com.example.configdata.AcmeConfigDataLocationResolver

org.springframework.boot.context.config.ConfigDataLoader=\
com.example.configdata.AcmeConfigDataLoader
~~~

Ensure the file is at the exact path:

~~~text
src/main/resources/META-INF/spring.factories
~~~

Values on the right-hand side are fully qualified names of implementation classes. If the package is wrong, the key is wrong, or the resource file is not packaged into the JAR, Spring Boot will not discover the extension and the `acme:` location will not be handled.

A library can register multiple implementations as a line-separated class list using Spring factories format. When packaging fat JARs or shaded JARs, verify that your build tool merges `spring.factories` files from dependencies; do not let one library's file overwrite another's.

## 11. Using the Extension in an Application

Once the library containing the resolver/loader is on the classpath, the application declares:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import:
      - "acme:/etc/orders/orders.properties"
~~~

With the resolver example above, the resolved resources include:

~~~text
/etc/orders/orders.properties
/etc/orders/orders-prod.properties
~~~

The loader builds a PropertySource from each file. Values are added to the Spring Environment and can be bound to beans:

~~~java
@ConfigurationProperties(prefix = "orders.http")
public record OrdersHttpProperties(
        Duration connectTimeout,
        Duration readTimeout) {
}
~~~

The application can continue using standard Spring mechanisms such as `@ConfigurationProperties`, `@Value`, or `Environment`. The extension is responsible for loading PropertySources; it does not need to create business beans itself.

## 12. Profiles and Precedence Order

Config Data supports imports tied to shared and profile-specific configurations. The resolver can use `resolveProfileSpecific` to create resources corresponding to profiles accepted during Config Data processing.

Example:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active:
      - prod
      - observability
  config:
    import: "acme:/etc/orders/orders.properties"
~~~

Following the example's suffix convention, the resolver can generate:

~~~text
orders.properties
orders-prod.properties
orders-observability.properties
~~~

Verify precedence across profiles according to Config Data rules and the application's active profile order. Do not assume files loaded later always win in every scenario when multiple imports, profile groups, or document activations exist. Write integration tests for overlapping keys to prove the final value.

In a system using Spring Cloud Config Server, Config Server typically handles application/profile/label on the server side. A custom Config Data source can supply an additional local/custom source, but must establish clear conventions to avoid conflicting with remote property sources. Record origins and PropertySource names so diagnostics can identify where the winning value came from.

## 13. Precedence Across Multiple Imports

When a document declares multiple locations in `spring.config.import`, import order and document position affect precedence. By Config Data rules, imported data can override values in the document declaring the import; when multiple imports exist, order is processed according to Spring Boot import rules.

Example:

~~~yaml
spring:
  config:
    import:
      - "acme:/etc/orders/shared.properties"
      - "acme:/etc/orders/overrides.properties"
~~~

If both resources define `orders.http.read-timeout`, verify the actual ordering with integration tests on your target Spring Boot version. Do not use resolver order to control property precedence: resolver order only picks which implementation handles a location, whereas precedence belongs to Config Data/Environment.

To reduce conflicts, partition key ownership. For instance, the shared file holds default timeouts, profile files hold environment-specific values, and an override import is reserved strictly for approved exceptions.

## 14. Scope of Profile-Specific Imports and Configuration Cycles

The resolver must behave reliably whether a location appears in a shared document or a profile-activated document. A few notes:

- Do not assume all active profiles are finalized on the very first resolve pass.
- Use `resolveProfileSpecific` for parts that need per-profile resource generation.
- Avoid emitting the same resource infinitely across profile resolution passes.
- Do not use data from a freshly loaded resource to silently mutate the location syntax of subsequent resolve passes.
- Do not arbitrarily activate new profiles simply by loading a property source if doing so makes Config Data flow unpredictable.
- Test profile groups, `spring.config.activate.on-profile`, and multiple active profiles together.

A resolver should be deterministic: the same location and same set of profiles produce the same list of resources. Determinism makes startup reproducible and reduces hard-to-diagnose issues.

## 15. Bootstrap Context and Early-Stage Dependency Access

Resolvers and loaders run before the main `ApplicationContext`. When you need to build a client to access a backend, use APIs provided via the resolver/loader context or bootstrap context according to your Spring Boot version.

Principles:

- Do not inject service beans from an application context that does not yet exist.
- Do not rely on regular `@ConfigurationProperties` beans to initialize their own Config Data source.
- Do not invoke nested `SpringApplication.run()` inside a loader.
- Do not create connection pools or thread pools without a clear lifecycle.
- Reuse dependencies registered in the bootstrap context when supported by the framework.
- Close resources properly if the extension creates clients or streams itself.
- Keep the resolver lightweight; keep primary I/O in the loader.

If configuration is needed for the backend client itself, use standalone bootstrap properties, environment variables, system properties, or workload identity. Avoid circular dependencies like "need to read the config source to obtain the password used to read that very config source".

## 16. Securing Locations and Loaders

A custom loader can significantly expand the application's access surface. If a location accepts user-controlled paths or URIs, it can become an arbitrary file read or unintended endpoint call vector.

Measures to apply:

- Restrict permitted schemes and location formats.
- For files, confine to a configured root directory; normalize paths and verify paths after symlink resolution.
- For HTTP, enforce host allowlists, TLS verification, and block unauthorized internal addresses.
- Do not embed tokens/passwords in location strings.
- Obtain credentials from a secret manager or workload identity.
- Bound timeouts, response sizes, and retry counts.
- Do not log response bodies or sensitive property values.
- Use PropertySource names that contain no secrets.
- Follow least-privilege permissions when reading the configuration source.

If the loader places secrets into the Environment, values can still appear in heap, beans, diagnostic endpoints, or downstream requests. A loader does not automatically make secrets safe; you must protect Config Server/Client, Actuator, logs, and transport channels as well.

## 17. Refresh After Startup: An Important Limitation

The Config Data SPI primarily serves startup. Once the application is running, changes to files or backends do not automatically re-invoke `ConfigDataLoader`. Spring Cloud Context's `POST /actuator/refresh` also does not guarantee re-running all Config Data resolvers/loaders for every custom scheme.

If dynamic updates are required, select and implement a separate mechanism:

1. Use Spring Cloud Config Client and its supported refresh flow when the source is appropriately served through Config Server.
2. Integrate a watcher/poller for the custom source, update the Environment via supported APIs, and publish change events.
3. Use a service managing immutable configuration snapshots, publishing new snapshots for consuming beans to swap at safe boundaries.
4. Perform rolling restarts of the application when configuration is designed purely for startup loading.

When updating the Environment manually, define how PropertySources are replaced, precedence, validation, events, and bean lifecycles. Do not mutate a `MapPropertySource` concurrently read by multiple threads without synchronization. For related keys, build a complete snapshot and swap atomically.

If the source is Git and needs distribution to many applications, Spring Cloud Config webhooks/Bus can manage client-side refreshes. A custom Config Data loader does not automatically participate in Spring Cloud Bus merely because it returns a PropertySource.

## 18. Testing the Resolver in Isolation

The resolver should be tested without booting the full application:

| Test | Expected Result |
| --- | --- |
| Location starting with `acme:` | `isResolvable` returns true |
| Location starting with `file:` or `configserver:` | Resolver returns false |
| Location missing path | Rejected with a clear error |
| Location with `optional:` | Resource preserves `optional=true` |
| Required location | Resource preserves `optional=false` |
| Profile `prod` | Generates proper `-prod` resource suffix |
| Multiple profiles | Generates resources per defined convention and order |
| Multiple resolvers on classpath | Only the resolver owning the scheme accepts the location |

Test paths with extensions, paths without extensions, profiles with valid characters, and URIs with queries if syntax allows. Do not use naive string concatenation if the backend has specific encoding rules.

## 19. Testing the Loader and Config Data Integration

The loader needs isolated tests:

- Valid file produces exact keys/values.
- Empty file returns an empty PropertySource or well-defined result.
- Non-existent optional file does not fail startup.
- Non-existent required file produces a contextual error.
- Invalid encoding or malformed file reports an error.
- Permission denied is not turned into optional missing.
- Backend timeouts and HTTP 401/403 are distinguished.
- Secret contents do not appear in exceptions or logs.

Integration tests should run a small `SpringApplication` with an actual `acme:` import and verify:

1. Resolver/loader are discovered via `spring.factories`.
2. PropertySource appears in the Environment.
3. `@ConfigurationProperties` binds properly.
4. Profile-specific resources are loaded.
5. Optional and required imports behave differently.
6. Precedence across multiple imports matches project rules.
7. Config Data from the extension interacts properly with environment variables and command-line arguments.
8. Configuration loading failures fail startup per chosen policy.

Integration tests should use temporary files inside controlled test directories; do not read arbitrary system files. Never let tests depend on a production Vault, Git server, or broker.

## 20. Version Compatibility and Packaging

The Config Data SPI was introduced in Spring Boot 2.4's Config Data model. Packages and API contracts must be cross-checked against the Spring Boot versions supported by the library.

- Use a Spring Boot BOM or dependency management compatible with the Spring Cloud release train.
- Do not bundle a different Spring Boot version inside the extension library to force it onto consuming applications.
- Verify APIs of `ConfigDataLocationResolver`, `ConfigDataLoader`, and `ConfigDataResource` across each supported major/minor version.
- Verify `spring.factories` is preserved when building fat JARs or shaded JARs.
- Test on the actual Java version and Spring Boot version of target applications.
- If supporting multiple Boot majors, consider separate build modules instead of reflection hacks to work around API differences.

An extension that works in an IDE but fails in an executable JAR usually points to factory registration, resource packaging, or classpath issues. Inspect the JAR contents to verify that `META-INF/spring.factories` and implementation classes are actually packaged.

## 21. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No resolver found for `acme:` | Missing entry in `spring.factories` or wrong class name | Inspect JAR and factory keys |
| Resolver ignores location | Wrong prefix or `isResolvable` check too broad/narrow | Test location directly |
| Loader is never called | Resolver returns no resources or resource type mismatches generic | Check resolve result and loader registration |
| Startup reports missing resource | Wrong path or file not mounted | Check location, mount, and optional flag |
| Optional import still fails startup | Loader converts other errors to not-found or mishandles optional | Distinguish missing, permission, parse, and network errors |
| Values do not appear in Environment | Loader creates no PropertySource or wrong map keys | Inspect ConfigData and MapPropertySource |
| Values overridden by another source | Precedence across imports and other property sources | View origin in Actuator env |
| Profile fails to load specific file | Profile-specific resolution not implemented or wrong suffix | Check `Profiles` and resource paths |
| Refresh does not re-read source | Config Data loader only runs in startup pipeline | Use a separate refresh mechanism or restart |
| Extension works in IDE but fails in JAR | Factory metadata not packaged/merged | Inspect `META-INF/spring.factories` |
| Config loading leaks secrets | Logging location, response, or Environment | Sanitize logs and protect Actuator |

When diagnosing, trace in order: import string → resolver matching → resource creation → loader invocation → PropertySource creation → Environment precedence → bean binding. If the Environment already holds the right value but the bean is wrong, investigate bean lifecycle instead of modifying the resolver.

## 22. Controlled Extension Rollout Process

A suitable process for a library shared across multiple applications:

1. Identify the data source and why a custom scheme is needed.
2. Define location grammar, optional semantics, and profile behavior.
3. Build an immutable resource containing no secrets.
4. Write the resolver solely to parse locations and create resources.
5. Write the loader to perform I/O, validate, and create PropertySources.
6. Register both SPIs in `META-INF/spring.factories`.
7. Add the library to a small test application.
8. Test profiles, precedence, optional handling, source failures, and security.
9. Verify refresh/runtime behavior or define a restart policy.
10. Verify executable JARs and Spring Boot/Spring Cloud compatibility.
11. Canary-deploy to a single application.
12. Roll out to other clients after observing stability.

When the scheme is used by multiple services, version the extension library and record configuration source, profile, release ID, and loader version. If changing grammar or precedence, treat it as a configuration contract change and ship through a reviewed process.

## 23. Design Principles

- Use the Resolver to recognize and describe resources; use the Loader to read data and build PropertySources.
- Keep location grammar stable, explicit, and free of credentials.
- Make resources immutable, with an optional flag and safe identifiers.
- Resolvers must be deterministic, fast, and free of heavy I/O.
- Loaders must bound I/O, timeouts, retries, and data sizes.
- Support profile-specific resources only when the source has explicit profile conventions.
- Distinguish resolver ordering from property source precedence.
- Register SPIs properly in `META-INF/spring.factories`.
- Do not rely on application beans during Config Data bootstrap.
- Do not assume the refresh endpoint automatically re-invokes custom loaders.
- Protect secrets, file paths, remote endpoints, and Actuator.
- Test startup, profiles, precedence, source errors, and runtime lifecycle.
- If centralized distribution to many clients is needed, clearly separate client-side Config Data extensions from server-side Config Server backends.

`ConfigDataLocationResolver` and `ConfigDataLoader` extend Spring Boot's configuration loading point under a clear contract: the resolver turns locations into resources, and the loader turns resources into PropertySources. Clean separation of responsibilities, proper profile and optional handling, accurate SPI registration, and thorough precedence testing make extensions easy to reuse across applications. Most importantly, treat this as a startup loading mechanism; dynamic refresh, Bus distribution, and bean lifecycles must be designed separately for a centralized configuration system to operate consistently.

## References

- [Spring Boot Reference – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot API – ConfigDataLocationResolver](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/context/config/ConfigDataLocationResolver.html)
- [Spring Boot API – ConfigDataLoader](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/context/config/ConfigDataLoader.html)
- [Spring Cloud Config Reference](https://docs.spring.io/spring-cloud-config/reference/)
