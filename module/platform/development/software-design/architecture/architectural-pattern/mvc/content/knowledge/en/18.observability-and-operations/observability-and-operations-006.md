# Managing Environment Configuration and View Resources

## 1. Why Must Environment Configuration and View Resources Be Managed Separately?

A Model–View–Controller application typically runs in multiple environments such as developer machines, testing, staging, and production. The same feature may require different database addresses, different partner service URLs, different log levels, or different cache policies. If these values are hardcoded in Controllers, Services, or templates, every deployment easily requires modifying source code and creates drift across environments.

Views also use many resources: HTML templates, CSS, JavaScript, images, fonts, icons, and multilingual messages. These resources have different lifecycles and distribution methods. Templates are usually packaged with the application; static resources can be cached long-term or distributed via a CDN; user-uploaded content requires separate storage and access control.

Managing these two groups well helps the application:

- Switch environments via deployment configuration without modifying source code.
- Keep secrets such as passwords, tokens, and API keys out of repositories, logs, and responses.
- Validate configuration at startup to catch missing or invalid values.
- Organize templates and static resources by easy-to-find, easy-to-test conventions.
- Cache static resources effectively without serving stale content to users.
- Separate public resources from personal data or files requiring authorization.

In MVC, the Controller should not know disk paths or specific CDN URLs. The Controller returns a logical View name and presentation data; configuration mechanisms, View Resolvers, and Resource Handlers are responsible for locating the corresponding resources.

## 2. Distinguishing Application Configuration and View Resources

Both concepts relate to deployment, yet serve different purposes:

| Component | Role | Examples |
|---|---|---|
| Application configuration | Controls application behavior and connections | Database URL, page size, API endpoint, timeout, feature flag |
| Secret | Authentication credentials or secret data | Database password, API key, signing key |
| View template | Structural template for rendering responses | `books/detail.html`, `errors/404.html` |
| Static resource | Files fetched separately by the browser | CSS, JavaScript, images, fonts |
| Message resource | Messages by language or locale | `messages_vi.properties`, `messages_en.properties` |
| User-generated content | Content created or uploaded while the application runs | Cover images, attachments, private documents |

Do not treat every file inside the `resources` directory as having the same policy. Templates are processed by the template engine; static resources are sent as-is to clients; message bundles are used for string lookups; user-generated files usually belong in separate storage.

## 3. Configuration Should Not Be Hardcoded in Source Code

Example of environment details that should not be placed directly in a Service:

~~~java
public class PartnerClient {
    private static final String BASE_URL =
            "https://partner-prod.example.internal";
    private static final String API_KEY = "secret-value";
}
~~~

This style ties source code to production, risks committing secrets to Git, and forces recompilation when changing endpoints.

Instead, source code reads configuration from outside:

~~~yaml
app:
  partner:
    base-url: https://partner.example.com
    connect-timeout: 2s
    read-timeout: 5s
~~~

This is default configuration containing no secrets. The deployment environment can override URLs or timeouts via environment variables, external configuration files, or configuration management systems. API keys are supplied from a secret store or dedicated runtime environment.

The principle is that source code holds safe defaults and configuration-reading rules; the deployment environment supplies concrete values. Do not let templates or Controllers read environment variables directly in scattered places.

## 4. Externalized Configuration in Spring Boot

Spring Boot supports externalized configuration: the same artifact can receive configuration from multiple sources. Common sources include:

- `application.yml` or `application.properties` packaged inside the application.
- External configuration files outside the working directory or specified at startup.
- Profile-specific configuration such as `application-prod.yml`.
- Container or host environment variables.
- Java system properties and command-line arguments.
- Config trees, secret managers, or integrated configuration servers.

Values in higher-precedence sources override values in lower-precedence sources. Exact precedence also depends on source type and how Spring Boot is launched; when investigating an unexpected value, inspect the actual resolved configuration and which property source provides it instead of guessing.

For example, `application.yml` sets defaults:

~~~yaml
app:
  catalog:
    page-size: 20
    cache-ttl: 60s
~~~

Production can set environment variables:

~~~text
APP_CATALOG_PAGESIZE=50
APP_CATALOG_CACHETTL=120s
~~~

Spring Boot relaxed binding maps environment variable names to the corresponding properties. The rule replaces dots with underscores, drops hyphens, and converts to uppercase; thus `app.catalog.page-size` maps to `APP_CATALOG_PAGESIZE`, and `app.catalog.cache-ttl` maps to `APP_CATALOG_CACHETTL`.

### External Configuration Files

The application can accept external configuration files at startup, for example:

~~~bash
java -jar app.jar --spring.config.additional-location=optional:file:./config/
~~~

Specific paths depend on deployment layout. `additional-location` adds configuration search locations; `spring.config.location` can replace default locations. Check your Spring Boot version's documentation before changing configuration locations, as this choice can prevent packaged configuration files from loading as expected.

Do not place external configuration files in a public static directory or inside a directory served directly by the web server.

## 5. Using Profiles per Environment

Spring Profiles allow activating a group of settings per environment. For example:

~~~text
src/main/resources/
  application.yml
  application-dev.yml
  application-test.yml
  application-prod.yml
~~~

Common configuration in `application.yml`:

~~~yaml
spring:
  application:
    name: library-web
  thymeleaf:
    cache: true

app:
  catalog:
    page-size: 20
    cache-ttl: 60s
~~~

Development configuration `application-dev.yml`:

~~~yaml
spring:
  thymeleaf:
    cache: false
  web:
    resources:
      cache:
        cachecontrol:
          max-age: 0

app:
  catalog:
    page-size: 10
~~~

Production configuration `application-prod.yml`:

~~~yaml
spring:
  thymeleaf:
    cache: true
  web:
    resources:
      cache:
        cachecontrol:
          max-age: 365d
          cache-public: true

app:
  catalog:
    page-size: 50
~~~

Activate a profile via environment variable or startup flag, e.g., `SPRING_PROFILES_ACTIVE=prod`. Do not activate the production profile by default in shared source code.

Profiles only select configuration; they are not a security mechanism. Do not rely on the `prod` profile to decide whether a user has permission to access an endpoint. Authorization must be enforced by security policies in every environment.

### Profile-Specific Documents

Spring Boot also supports multiple YAML documents in a single file, separated by `---` and conditioned with `spring.config.activate.on-profile`. This is handy when related settings need to sit side by side, though separate files are often easier to read when each environment has many settings.

Do not put `spring.profiles.active` inside a document that is itself conditionally activated by a profile; the profile-activating value must come from an external configuration source or an unconditional document.

## 6. Binding Typed Configuration with @ConfigurationProperties

For a configuration group with multiple properties, `@ConfigurationProperties` is usually easier to govern than scattered `@Value` annotations. It groups values under a prefix, supports strong types, and can validate at startup.

~~~java
import java.time.Duration;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.catalog")
public record CatalogProperties(
        @Min(1) @Max(200) int pageSize,
        @NotNull Duration cacheTtl
) {}
~~~

Register properties with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(CatalogProperties.class)` in a configuration class. The example uses a record with constructor binding in modern Spring Boot versions; no setters are needed for immutable types. For Bean Validation annotations like `@Min`, `@Max`, and `@NotNull` to run, the application must have a validation provider on the classpath, typically via `spring-boot-starter-validation`.

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class LibraryApplication {
    public static void main(String[] args) {
        SpringApplication.run(LibraryApplication.class, args);
    }
}
~~~

Services can receive configuration via constructor injection:

~~~java
@Service
public class BookCatalogService {
    private final CatalogProperties properties;

    public BookCatalogService(CatalogProperties properties) {
        this.properties = properties;
    }

    public int pageSize() {
        return properties.pageSize();
    }
}
~~~

Binding and validating at startup lets the application fail fast if `page-size` is 0 or `cache-ttl` is invalid. This is a much better way to catch configuration errors at deploy time rather than waiting for the first request to hit an error.

### When to Use @Value?

`@Value` is suitable for a few simple values:

~~~java
@Value("${app.brand-name:Library}")
private String brandName;
~~~

For related groups of properties, typed values, validation, or reuse, prefer `@ConfigurationProperties`. Avoid calling `Environment.getProperty()` across many classes, as it makes configuration sources and defaults hard to trace.

## 7. Managing Secrets and Sensitive Data

Secrets include database passwords, API keys, tokens, private keys, cookie signing keys, and encryption keys. These values must be managed separately from ordinary configuration.

Do not:

- Commit secrets to Git, even in production profile files.
- Bake secrets into Docker images, frontend JavaScript, HTML, or static resources.
- Log secrets into logs, exception messages, or metric tags.
- Pass secrets on the command line if the environment records process arguments.
- Expose secrets via Actuator endpoints or configuration APIs.

Do:

- Use a secret manager or the deployment platform's secret vault.
- Inject secrets into processes through a controlled runtime mechanism.
- Restrict secret read permissions by service identity and environment.
- Rotate keys/tokens procedurally with revocation capability.
- Use non-secret defaults; production applications should fail fast if required secrets are missing.

### Example: Injecting a Secret via Environment Variable

~~~yaml
app:
  partner:
    api-key: ${APP_PARTNER_API_KEY}
~~~

The placeholder `${APP_PARTNER_API_KEY}` looks up an environment variable with the exact name `APP_PARTNER_API_KEY`; this is the name explicitly referenced in the placeholder. When binding `app.partner.api-key` directly from an environment variable via relaxed binding, the corresponding name is `APP_PARTNER_APIKEY`. Spring fails startup if a required placeholder has no value and no other source provides it. Do not add dummy defaults like `changeme` for production, as the application could start misconfigured without error.

In environments supporting mounted secret files, Spring Boot can load a config tree. Example import configuration:

~~~yaml
spring:
  config:
    import: optional:configtree:/run/secrets/
~~~

If the directory contains a file named `app.partner.api-key`, its content populates the `app.partner.api-key` property. Remove `optional:` if the secret is mandatory and missing it must prevent the application from starting. Mount paths and file permissions are managed by the deployment platform.

Do not place secrets into `BookDetailView`, Form DTOs, or any View Model. A server-side configuration value does not become safe merely because the template does not render it.

## 8. Mutable Configuration and When Changes Take Effect

Most Spring Boot configuration is bound when `ApplicationContext` initializes. Changing an environment variable or configuration file on a running host does not automatically update every bean's values.

When configuration changes are needed, deploy using one of these approaches:

- Update configuration and restart/redeploy instances.
- Use a dynamic configuration platform with a clearly designed and controlled refresh mechanism.
- Read a dynamic value from a dedicated source at the point of use if business requirements truly demand immediate runtime updates.

Do not assume `@ConfigurationProperties` refreshes automatically after a file changes. Dynamic refresh mechanisms depend on the libraries and architecture used; consistency must be considered when multiple instances pick up configuration at different times.

For sensitive values like token signing keys, rotation requires a strategy supporting both old and new keys over a transition window. Simply swapping the string in configuration can invalidate active sessions or tokens.

## 9. View Resource Structure in Spring MVC

With Spring Boot and Thymeleaf, a common structure is:

~~~text
src/main/resources/
  templates/
    books/
      list.html
      detail.html
      form.html
    errors/
      404.html
      500.html
  static/
    css/
      app.css
    js/
      app.js
    images/
      logo.svg
    fonts/
      interface.woff2
  messages.properties
  messages_vi.properties
  messages_en.properties
~~~

`templates/` holds files processed by the template engine. `static/` holds resources that can be served directly to the browser. Message bundles contain localized strings. Do not place passwords, internal configuration files, or user data inside `static/`.

### Logical View Names and Template Resolvers

The Controller returns a logical View name:

~~~java
@GetMapping("/books")
public String list(Model model) {
    model.addAttribute("books", bookService.list());
    return "books/list";
}
~~~

With Spring Boot's default Thymeleaf configuration, `books/list` typically resolves to `classpath:/templates/books/list.html`. Prefix and suffix can be configured via `spring.thymeleaf.prefix` and `spring.thymeleaf.suffix`.

Do not return a file path supplied directly by the client:

~~~java
// Do not use a template name from a request parameter.
return request.getParameter("view");
~~~

Logical View names must be chosen by the application from a fixed set of names or validated dispatch branches. This prevents unintended template access and keeps the Controller decoupled from physical paths.

## 10. Template Caching by Environment

Template engines typically cache parsed templates to reduce read and parsing overhead. In development, disabling the cache makes template edits easy to see; in production, enabling the cache avoids re-parsing on every request.

~~~yaml
# application-dev.yml
spring:
  thymeleaf:
    cache: false
~~~

~~~yaml
# application-prod.yml
spring:
  thymeleaf:
    cache: true
~~~

This configuration is specific to Thymeleaf. If using FreeMarker, Mustache, or another View technology, cache properties and mechanisms differ. Do not apply Thymeleaf properties indiscriminately to every View Resolver.

Templates packaged inside an executable JAR are typically read-only resources. Do not design a runtime template-editing feature by overwriting files on the running application's classpath. If runtime UI customization is required, design a dedicated template store with versioning, edit permissions, review workflow, and a safe reload mechanism.

## 11. Managing Static Resources

Static resources include CSS, JavaScript, images, and fonts. Spring Boot typically serves resources from classpath locations such as `/static`, `/public`, `/resources`, or `/META-INF/resources` by default.

In Thymeleaf templates, use context-path-aware URLs:

~~~html
<link rel="stylesheet" th:href="@{/css/app.css}" />
<script th:src="@{/js/app.js}" defer></script>
<img th:src="@{/images/logo.svg}" alt="Library logo" />
~~~

Do not build URLs by concatenating strings with the context path across many templates. URL expressions let the framework handle context paths and configured resource URL mechanisms.

### Adding Custom Resource Handlers

If you need to serve a separate classpath folder, register a `ResourceHandler`:

~~~java
@Configuration
public class StaticResourceConfiguration implements WebMvcConfigurer {
    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
                .addResourceLocations("classpath:/assets/")
                .setCacheControl(CacheControl.maxAge(
                        365, TimeUnit.DAYS).cachePublic());
    }
}
~~~

The example requires importing `CacheControl`, `TimeUnit`, `Configuration`, `ResourceHandlerRegistry`, and `WebMvcConfigurer`. `classpath:/assets/` is a resource location packaged with the application. Do not use `file:` pointing to an arbitrary path supplied by a request.

When adding handlers, verify default paths continue to be served properly and the handler does not accidentally map sensitive URLs. Do not create resource handlers for directories containing configuration, secrets, logs, or private data.

## 12. Cache-Control, ETag, and Versioning

Browsers and CDNs can cache static resources to reduce request counts and load times. Cache policies must align with how resources are released.

**Stable filenames** like `app.css` can stay in caches after content changes. With a long `max-age`, users may continue receiving stale versions.

**Content-fingerprinted/hashed filenames** like `app.8f3a1c.css` change when content changes. When a new URL appears, the browser fetches the new version; old URLs can remain cached long-term.

Example Spring Boot resource chain configuration using content hashing:

~~~yaml
spring:
  web:
    resources:
      chain:
        strategy:
          content:
            enabled: true
            paths: "/**"
      cache:
        cachecontrol:
          max-age: 365d
          cache-public: true
~~~

Resource chains and URL versioning must be configured and integrated properly with template URL generation and deployment. Another option is using frontend build tools to emit hashed filenames during the frontend build. Do not assume enabling `cache-control` alone automatically updates URLs when content changes.

For content with hashes in the URL, long-term caching and `immutable` can be used if the system supports the appropriate headers. For stable filenames, use shorter cache durations or revalidation via `ETag`/`Last-Modified`.

### Do Not Cache Personalized Responses Like Static Resources

Account pages, invoices, or responses containing per-user data need separate cache policies, usually `private` or `no-store` depending on sensitivity. Do not set `cache-public` globally across all endpoints simply because static assets need long-term caching.

Public static assets and personalized HTML/JSON responses must have clear URL, handler, and header boundaries. CDNs must never cross-cache data between users or tenants.

## 13. Separating User-Generated Content from Static Assets

Admin-uploaded book covers, personal documents, or attachments are not like logos and CSS shipped with the application.

Do not store uploaded files in `src/main/resources/static` or inside the JAR classpath directory. Those locations are usually read-only in production, unsuitable for runtime-generated data, and can expose content publicly by accident.

Instead, store files in object storage or a dedicated volume, alongside metadata such as owner, tenant, verified content type, size, checksum, and moderation status. When a user downloads a file, Controller/Service checks permissions and then returns a stream or a short-lived URL per policy.

Do not make private files publicly accessible merely by guessing hard-to-predict filenames. Unpredictable IDs do not replace authorization. Check read permissions on every request or use short-lived signed URLs scoped clearly to the target object.

For directly served files, verify actual content type, enforce size limits, generate server-controlled storage names, and avoid executing uploaded content. Do not trust extensions or `Content-Type` headers declared by clients.

## 14. Internationalization and Message Resources

Views often contain labels, validation messages, and navigation text. Do not hardcode all strings in templates if the application supports multiple languages.

Spring uses `MessageSource` to resolve messages by code and locale. In Spring Boot, the default file may be `messages.properties`, accompanied by files like `messages_vi.properties` and `messages_en.properties`.

Example `messages_vi.properties`:

~~~properties
book.title=Tiêu đề sách
book.create.success=Đã tạo sách thành công.
validation.title.required=Tiêu đề không được để trống.
~~~

Example `messages_en.properties`:

~~~properties
book.title=Book title
book.create.success=Book created successfully.
validation.title.required=Title is required.
~~~

In Thymeleaf:

~~~html
<label for="title" th:text="#{book.title}">Tiêu đề sách</label>
<p th:text="#{book.create.success}">Đã tạo sách thành công.</p>
~~~

Locale can be determined from `Accept-Language`, cookies, sessions, or user preferences per application policy. In web applications, configure a `LocaleResolver`, and if switching languages via URL or cookie is allowed, verify the locale value belongs to the supported list.

Do not assemble messages by arbitrary string concatenation when parameters are involved. Use parameterized message formats with placeholders to preserve natural grammar per language. Validation messages should also use message codes so they can be localized.

## 15. Configuring Views by Tenant or Brand

Some applications require different UI appearances by tenant, brand, or service plan. Safe variations can be represented using a View Model or theme configuration, such as logo URL, display name, and brand colors.

Do not use tenant data from the request to assemble arbitrary template paths. If multiple template themes exist, map validated themes onto a fixed, application-managed template list. Permissions to select themes and edit theme content must be checked on the server.

When differences involve only colors or logos, CSS variables and metadata in the View Model are usually enough; duplicating entire templates is unnecessary. If templates must differ per tenant, manage versions, fallbacks, and tests so one tenant cannot access another tenant's templates.

## 16. Verifying Configuration and Resources at Deployment

Misconfiguration can allow an application to start and only fail when a user hits a feature. Verify required properties at startup using typed binding and validation.

Useful operational checks:

- Active profile matches the deployment environment.
- Database URL, partner endpoints, and timeouts point to the right environment.
- Required secrets are present and not using sample values.
- Required templates are packaged in the artifact.
- Static assets are served under the right context path.
- Resource URL versioning works after every build.
- `Cache-Control` fits both static assets and personalized responses.
- Message bundles contain complete keys for all supported locales.
- CDNs or reverse proxies do not accidentally cache responses with user data.
- Upload directories are not exposed in unintended public areas.

Actuator can expose configuration inspection endpoints such as `env` or `configprops` depending on configuration and version. These endpoints can reveal property names, system structure, or sensitive values if misconfigured. Expose them only to internal administration, restrict access permissions, sanitize sensitive values, and never make them public on the Internet.

There is no need to expose the entire environment to debug production. Prefer logging the active profile name, application version, and non-sensitive configuration states; never log secret values.

## 17. Testing Configuration and View Resources

Tests should verify both configuration binding and that the framework resolves the right resources:

| Test Type | What It Covers |
|---|---|
| Configuration binding test | Default values, environment overrides, `Duration`/`URI` types, and validation |
| Profile test | dev/test/prod profiles activate properly |
| Context startup test | Missing secrets or required properties cause fast startup failure |
| Controller/View test | Controller returns the right View name and Model attributes |
| Template integration test | Template exists, message keys and expressions resolve |
| Static resource test | Asset URLs return correct content type, body, and cache headers |
| Cache/version test | URLs change when hashed content changes; cache policy is correct |
| Security test | Private files cannot be downloaded by unauthorized users |

For example, configuration binding tests in Spring Boot can use `ApplicationContextRunner` or small test contexts, passing properties directly to verify bound values and validation errors. For profile tests, set the profile explicitly in the test instead of relying on developer machine environment variables.

With `MockMvc`, you can verify that a Controller returns the right logical View and expected Model data; that test does not necessarily render the actual template. To catch missing files or template syntax errors, run integration tests with the real template engine configured or run tests within an appropriate application context.

Static resources can be tested via GET requests using `MockMvc` or HTTP integration tests, checking `Content-Type`, `Cache-Control`, `ETag`, and body. For CDNs, verify settings at the CDN/reverse proxy layer because `MockMvc` does not simulate external caches.

## 18. Common Mistakes

- **Hardcoding URLs or secrets in Java:** ties the application to one environment and increases secret-leakage risk.
- **Using profiles as an authorization mechanism:** profiles only select configuration, not protect endpoints.
- **Putting secrets in a committed `application-prod.yml`:** profile files are not a secret store.
- **Reading environment variables scattered across Controllers:** makes configuration hard to govern and hard to test.
- **Not validating configuration at startup:** errors surface only when requests hit rare branches.
- **Writing templates into the classpath at runtime:** executable JARs are usually not writable storage.
- **Serving uploaded files from public `static`:** risks exposing private documents or unmoderated content.
- **Taking template names from requests:** risks unintended template access.
- **Long caching on stable asset URLs:** users may receive outdated CSS/JavaScript.
- **Public caching on personalized responses:** risks leaking data between users or tenants.
- **Enabling template caching in development without a reload workflow:** template edits are hard to observe.
- **Exposing Actuator `env`/`configprops` publicly:** can reveal operational details or configuration.

## 19. Conclusion

Environment configuration management lets the same application run in dev, test, staging, and production without editing source code. Spring Boot provides externalized configuration, profiles, environment variables, config trees, and `@ConfigurationProperties` to bind, validate, and manage configuration in groups. Secrets must come from secure sources and never appear in repositories, Views, or logs.

View resources must be categorized by usage: templates are located by View Resolvers via logical names; static resources are served by Resource Handlers; message bundles provide localized content; user-generated content needs dedicated storage and authorization. Combining proper caching, versioning, testing, and access policies delivers UI assets efficiently while protecting data.

When deploying MVC, identify configuration sources and precedence, validate required values at startup, organize View resources by their roles, and apply caching according to each response's characteristics. These clear boundaries make the application easier to promote across environments, easier to operate, and less prone to configuration or resource errors.
