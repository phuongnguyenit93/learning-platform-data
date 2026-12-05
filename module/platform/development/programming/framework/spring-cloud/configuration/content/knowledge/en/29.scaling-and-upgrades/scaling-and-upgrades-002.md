# Implementing findOne and Mapping Environment and PropertySource

Spring Cloud Config Server receives configuration requests based on three main pieces of information: application, profile, and label. The backend is queried through the <code>EnvironmentRepository.findOne(application, profile, label)</code> contract. The result is not a single YAML file, but an <code>Environment</code> object containing metadata and a list of <code>PropertySource</code> entries ordered by priority.

When building a custom repository or integrating a new backend, the critical part is mapping the three inputs of <code>findOne</code> accurately to configuration data, and then constructing a consistent Environment for Config Server to return to the client. Each PropertySource needs a clear identifying name, properly typed property maps, and the right position in the priority list. Incorrect ordering can cause the client to receive a valid response yet apply the wrong values.

This lesson walks through the <code>EnvironmentRepository</code> contract, resolving application/profile/label, creating <code>Environment</code>, converting data into <code>PropertySource</code>, controlling precedence and origin, handling errors, testing the endpoint, and optimizing when the repository must serve many clients or upgrade Spring Cloud.

After this lesson, you will be able to:

- Explain the role of <code>EnvironmentRepository.findOne</code>.
- Analyze the meaning of application, profile, and label in a request.
- Construct an <code>Environment</code> with appropriate name, profiles, label, version, and state.
- Map multiple configuration documents into multiple <code>PropertySource</code> entries.
- Order property sources according to explicit precedence rules.
- Distinguish <code>org.springframework.cloud.config.environment.PropertySource</code> from Spring Environment's property source.
- Preserve data types, origin, and revision during data conversion.
- Handle missing application, profile, or label cases.
- Write unit tests and integration tests for the repository.
- Design a thread-safe repository with caching and upgradability.

## 1. Where findOne Sits in the Config Server Flow

Config Server exposes HTTP endpoints for clients. The controller receives application, profile, and label from the URL, then invokes the repository to retrieve the Environment. The repository is responsible for fetching and translating backend data into Spring Cloud Config's Environment model.

~~~mermaid
sequenceDiagram
    participant Client as Config Client
    participant Controller as EnvironmentController
    participant Repo as EnvironmentRepository
    participant Store as Config Backend
    Client->>Controller: GET /orders-service/prod/release-1
    Controller->>Repo: findOne(application, profile, label)
    Repo->>Store: Resolve documents for request
    Store-->>Repo: Config documents + revision
    Repo-->>Controller: Environment + PropertySources
    Controller-->>Client: Environment JSON
~~~

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| EnvironmentController | Receives HTTP requests, decodes paths, and invokes the repository |
| EnvironmentRepository | Returns Environment for an application/profile/label |
| Backend store | Reads Git, database, Consul, Vault, or a custom source |
| Environment | Describes the overall configuration returned |
| PropertySource | Holds the source name and property map |
| Config Client | Inserts property sources from the response into the Spring Environment |

When you only need to swap the backend, you typically do not need to write a new controller. Provide an <code>EnvironmentRepository</code> bean for Config Server to invoke through the existing contract. Only build a custom controller when you need an API different from the Config Server protocol.

## 2. The EnvironmentRepository.findOne Contract

The interface resides in package:

~~~java
org.springframework.cloud.config.server.environment.EnvironmentRepository
~~~

The core method has the signature:

~~~java
Environment findOne(String application, String profile, String label);
~~~

Meaning of each parameter:

| Parameter | Meaning | Example |
|---|---|---|
| <code>application</code> | Name of the application requesting configuration | <code>orders-service</code> |
| <code>profile</code> | One or more requested profiles | <code>prod</code> or <code>prod,cloud</code> |
| <code>label</code> | Backend label/version to read | Git branch, tag, or commit |
| Return value | Environment containing metadata and property sources | <code>Environment</code> |

<code>findOne</code> is the boundary between the Config Server protocol and actual storage. The backend can be Git, a database, Consul, Vault, or an internal system; the client still receives the same Environment model.

### Do Not Confuse Config Server Environment with Spring Environment

There are two types whose names are easily confused:

- <code>org.springframework.cloud.config.environment.Environment</code>: Spring Cloud Config's DTO, serialized into the API response.
- <code>org.springframework.core.env.Environment</code>: Spring Framework's abstraction used to look up properties in-process.

<code>findOne</code> must return the Spring Cloud Config DTO. Do not return the server application's <code>ConfigurableEnvironment</code> or <code>StandardEnvironment</code>.

Similarly, <code>org.springframework.cloud.config.environment.PropertySource</code> used in the response differs from <code>org.springframework.core.env.PropertySource</code> used internally by Spring Framework. When importing in code, use the exact package to avoid compile errors or incorrect conversions.

## 3. Application, Profile, and Label Must Be Normalized

<code>findOne</code> receives values already parsed from the request by the controller. The repository must understand and preserve their exact semantics.

Example:

~~~http
GET /orders-service/prod/release-1
~~~

- Application: <code>orders-service</code>.
- Profile: <code>prod</code>.
- Label: <code>release-1</code>.

If the profile has multiple values:

~~~http
GET /orders-service/prod,cloud/release-1
~~~

the repository must preserve the profile list and the exact order requested by the client. Do not arbitrarily reorder <code>prod,cloud</code> to <code>cloud,prod</code>, because profile order can affect property source merging.

### Label Is Not Necessarily a Git Branch

With a Git backend, label typically represents a branch, tag, or commit. With a database or custom backend, label can be a release ID or revision. The repository must clearly define how labels are resolved:

- Specific label: read the exact requested revision.
- Missing or empty label: use the default label per backend policy.
- Non-existent label: return a meaningful error; do not silently fall back to another revision.
- Label with special characters: handle according to endpoint path and encoding rules.

Do not hardcode a default label of <code>main</code> inside a custom repository if the system has a different default branch. Leave default label resolution to a single responsible component.

### Application Name Is an Identifier, Not an Arbitrary Path

Do not concatenate application/profile/label directly into a filesystem path without validation. If the backend is a filesystem or database:

- Verify that application belongs to an allowed list.
- Normalize profile and label according to defined rules.
- Use parameterized queries when querying a database.
- Prevent path traversal and cross-tenant access.
- Do not pass raw input into filenames or shell commands.

## 4. The Environment and PropertySource Model

An Environment typically contains these fields:

| Field | Role |
|---|---|
| <code>name</code> | Requested application name |
| <code>profiles</code> | List of applied profiles |
| <code>label</code> | Resolved label |
| <code>version</code> | Revision/version if the backend can provide it |
| <code>state</code> | State metadata if used by the backend |
| <code>propertySources</code> | Ordered list of property sources by priority |

A PropertySource contains:

| Field | Role |
|---|---|
| <code>name</code> | Source name for identification in the response |
| <code>source</code> | Map from property keys to values |

Abbreviated JSON example:

~~~json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "release-1",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": "orders-service-prod.yml",
      "source": {
        "orders.timeout": "2s",
        "orders.retry.max-attempts": 3
      }
    },
    {
      "name": "application.yml",
      "source": {
        "orders.timeout": "5s",
        "orders.retry.max-attempts": 2
      }
    }
  ]
}
~~~

In the example, <code>orders-service-prod.yml</code> is the more specific source and is placed before the shared source. The client receives both sources, then applies Spring Environment precedence.

## 5. Mapping Backend Documents to PropertySource

A backend may store configuration as multiple documents. For example, a database returns:

| Document | Priority | Property |
|---|---:|---|
| <code>application.yml</code> | 10 | <code>orders.timeout=5s</code> |
| <code>application-prod.yml</code> | 20 | <code>orders.timeout=4s</code> |
| <code>orders-service.yml</code> | 30 | <code>orders.timeout=3s</code> |
| <code>orders-service-prod.yml</code> | 40 | <code>orders.timeout=2s</code> |

Each document should become its own PropertySource. Do not merge all documents into a single map if you need to preserve origin and precedence traceability.

Example:

~~~java
Map<String, Object> values = new LinkedHashMap<>();
values.put("orders.timeout", "2s");
values.put("orders.retry.max-attempts", 3);

PropertySource propertySource =
    new PropertySource("orders-service-prod.yml", values);
~~~

A well-formed PropertySource has these characteristics:

- <code>name</code> is stable, unique within the Environment, and easily identifiable.
- <code>source</code> contains only that document's properties.
- Keys are normalized consistently, typically as dotted property names.
- Values preserve appropriate data types such as String, Boolean, Number, List, or Map.
- Do not include credentials or sensitive metadata in the source name.
- Maps are not mutably shared across requests.

### Flattening Keys and Nested Data

Given YAML:

~~~yaml
orders:
  retry:
    max-attempts: 3
    enabled: true
~~~

A normalized map could be:

~~~java
Map<String, Object> source = new LinkedHashMap<>();
source.put("orders.retry.max-attempts", 3);
source.put("orders.retry.enabled", true);
~~~

Flattened keys ensure consistent property lookup and compatibility with how Spring Boot binds configuration. If the backend holds nested maps, use a tested parser/binder to convert them; do not write a naive flattening algorithm that could break lists, nested maps, or keys containing dots.

Do not stringify every value. For instance, <code>3</code> should remain a Number and <code>true</code> a Boolean if the parser/backend supplies the proper types. Converting every value to a string loses type information and makes conversion dependent on the client.

## 6. PropertySource Order Determines the Winning Value

In an Environment response, a property source listed earlier has higher precedence than one listed later. When multiple sources contain the same key, the client picks the value from the higher-priority source.

Desired example:

1. <code>orders-service-prod.yml</code> — highest.
2. <code>orders-service.yml</code>.
3. <code>application-prod.yml</code>.
4. <code>application.yml</code> — lowest.

If the backend model has priorities increasing with specificity, you can sort in descending order before adding them to the Environment:

~~~java
List<ConfigDocument> ordered = documents.stream()
    .sorted(Comparator.comparingInt(ConfigDocument::priority).reversed())
    .toList();

for (ConfigDocument document : ordered) {
    environment.add(new PropertySource(
        document.name(),
        new LinkedHashMap<>(document.properties())
    ));
}
~~~

This snippet assumes a higher priority number means higher precedence and that <code>Environment.add</code> appends the source to the end of the list. Verify the final order with unit tests and the endpoint's JSON response.

If using an API that prepends to the front of the list such as <code>addFirst</code>, reverse the iteration order accordingly. Do not combine sorting and `addFirst` without verifying, as it is very easy to invert precedence.

### Do Not Mix Server Precedence with Application-Wide Precedence

<code>findOne</code> only builds Config Server's property sources. Clients also have other sources such as command-line arguments, system properties, environment variables, and local config files. The overall ordering among all these sources is determined by Spring Boot according to its configuration and version.

A custom repository should not attempt to simulate the full precedence of every client-side source. It only needs to return the remote property sources in their defined order.

## 7. Implementing a Custom EnvironmentRepository

The example below illustrates a repository reading normalized documents from a store. Store is a backend abstraction; it can be implemented with JDBC, an internal API, or another configuration service.

Document model:

~~~java
public record ConfigDocument(
    String name,
    int priority,
    Map<String, Object> properties,
    String revision
) {}
~~~

Store contract:

~~~java
public interface ConfigDocumentStore {

    String resolveLabel(String requestedLabel);

    List<ConfigDocument> load(
        String application,
        List<String> profiles,
        String resolvedLabel
    );

    String revisionFor(
        String application,
        List<String> profiles,
        String resolvedLabel
    );
}
~~~

Repository:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Component;

import org.springframework.cloud.config.environment.Environment;
import org.springframework.cloud.config.environment.PropertySource;
import org.springframework.cloud.config.server.environment.EnvironmentRepository;

@Component
public class DatabaseEnvironmentRepository implements EnvironmentRepository {

    private final ConfigDocumentStore store;

    public DatabaseEnvironmentRepository(ConfigDocumentStore store) {
        this.store = store;
    }

    @Override
    public Environment findOne(
            String application,
            String profile,
            String label) {

        validateApplication(application);

        List<String> profiles = parseProfiles(profile);
        String resolvedLabel = store.resolveLabel(label);

        List<ConfigDocument> documents =
            store.load(application, profiles, resolvedLabel);

        Environment environment = new Environment(
            application,
            profiles.toArray(String[]::new)
        );
        environment.setLabel(resolvedLabel);

        documents.stream()
            .filter(document -> document != null)
            .sorted(Comparator.comparingInt(
                ConfigDocument::priority
            ).reversed())
            .forEach(document -> {
                Map<String, Object> values =
                    new LinkedHashMap<>(document.properties());

                environment.add(new PropertySource(
                    document.name(),
                    values
                ));
            });

        String revision = store.revisionFor(
            application,
            profiles,
            resolvedLabel
        );
        if (revision != null && !revision.isBlank()) {
            environment.setVersion(revision);
        }

        return environment;
    }

    private List<String> parseProfiles(String profile) {
        if (profile == null || profile.isBlank()) {
            return List.of();
        }

        return Arrays.stream(profile.split(","))
            .map(String::trim)
            .filter(value -> !value.isEmpty())
            .toList();
    }

    private void validateApplication(String application) {
        if (application == null || application.isBlank()) {
            throw new IllegalArgumentException(
                "Application name must not be blank"
            );
        }

        // Apply the system's allowlist/tenant policy here.
    }
}
~~~

This is an implementation skeleton. You will need to add <code>ConfigDocumentStore</code>, label policy, application validation, error handling, and bean configuration suited to the actual backend.

### Registering the Repository in Config Server

The Config Server application still uses standard server-enabling configuration:

~~~java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
~~~

Ensure the package containing <code>DatabaseEnvironmentRepository</code> is within component scan or registered via a <code>@Bean</code>. If the project has multiple <code>EnvironmentRepository</code> beans, clearly verify whether Config Server uses a composite repository or a configuration-selected repository. Avoid registering a custom repository while accidentally leaving another configuration serving requests.

### Why Create a New Environment on Every Call?

Do not hold a mutable Environment as a shared field inside a singleton repository. Multiple requests may invoke <code>findOne</code> concurrently for different applications, profiles, and labels. If the object is shared, property sources from one request can leak into another request.

Each call must create a new Environment, new maps, or immutable snapshots. A singleton repository can be multi-thread safe when its underlying store dependency and cache are also thread-safe.

## 8. Deciding How to Handle Missing Documents

Missing data can have several meanings:

- The application is not registered yet.
- The label does not exist.
- The profile has no specific override, though shared configuration exists.
- The backend is temporarily unreachable.
- The caller lacks permission to read the tenant/application.

Do not collapse all cases into an empty Environment without a convention. An empty Environment can cause Config Server to return a successful response while the client runs with unexpected defaults.

Policies to define:

| Case | Recommended Handling |
|---|---|
| Valid application, only shared configuration exists | Return the shared sources |
| Valid profile but no dedicated document | Proceed with lower-precedence sources if policy permits |
| Label does not exist | Report a clear error; do not fall back to another label |
| Application does not exist | Empty Environment or 404 per <code>accept-empty</code> and server policy |
| Backend timeout | Return a backend error; do not pretend no configuration exists |
| Insufficient permissions | Deny access; do not expose another tenant's data |

Config Server has an <code>accept-empty</code> policy to govern behavior when an Environment has no property sources in some versions. Check the configuration and contract of the release in use. If the repository throws exceptions directly, verify they map to appropriate HTTP statuses rather than generic 500 errors.

Do not return error messages containing SQL, internal filesystem paths, tokens, or secrets.

## 9. Mapping label, version, and state

These three metadata fields help clients and operators identify which configuration source is active.

### Label

Label is the requested or resolved value. If the client sends null/blank and the backend has a default label, Environment should reflect the actual label used per backend policy.

### Version

With Git, version can typically be the commit ID. With a database, it can be a revision ID or release version. The value must be sufficient to reproduce the returned contents.

If an Environment combines multiple backends with independent revisions, do not arbitrarily assign one backend's version to the entire response. You can:

- Set <code>Environment.version</code> only when a meaningful unified revision exists.
- Record each source's revision in logs or explicitly designed extended metadata.
- Use an aggregate release manifest if the system has a unified configuration version.

### State

<code>state</code> can carry status metadata supplied by the repository/backend. Use it only when it has specific semantics; do not use it as a dumping ground for arbitrary info or secrets. If the backend has no useful state, leave it empty.

## 10. Preserving Property Origin to Aid Diagnostics

When a property has multiple declarations, operators need to know which document it came from. The <code>PropertySource</code> name is the minimum information:

~~~text
orders-service-prod.yml
orders-service.yml
application-prod.yml
application.yml
~~~

If the backend supports per-property origin, preserve that metadata when your Spring Cloud Config version supports it. Some APIs/releases have an overload related to <code>includeOrigin</code>; check the interface for your exact release train before implementing that method.

Do not insert <code>origin</code> as a fake property inside the <code>source</code> map, such as <code>__origin.orders.timeout</code>, because clients may interpret it as real business configuration. Source metadata should be represented via framework-supported origin mechanisms or separate logging/tracing.

Origin should point to a safe location such as file and line, store key, or revision. Do not include secret values or sensitive internal paths.

## 11. Handling Multi-Value Profiles and Layered Configuration

The profile passed to <code>findOne</code> can be a multi-profile string. The repository must resolve the exact order and fallback rules.

Example request:

~~~text
application = orders-service
profile = prod,cloud
label = release-1
~~~

An illustrative configuration tree:

~~~text
application.yml
application-prod.yml
application-cloud.yml
orders-service.yml
orders-service-prod.yml
orders-service-cloud.yml
~~~

Not every backend uses the exact same file rules as the default Git repository. A custom repository must define:

- Which profiles are queried.
- Whether each profile is read individually or combined into one context.
- How profile ordering affects precedence.
- Whether fallback to shared configuration is allowed.
- Whether a non-existent profile is an error.

Keep these rules consistent with how Config Server clients request profiles. Silently skipping a non-existent profile or reordering profiles can make the response differ from the client's intent.

## 12. Composite Repositories and Source Ordering

A Config Server can combine multiple repositories, such as Git and Vault or Git and a custom backend. There are two approaches:

1. Each repository returns its own Environment and Config Server merges them according to the configured composite mechanism.
2. One custom repository acts as an aggregator, reading multiple backends itself and building a complete Environment.

Avoid accidentally using both approaches at once, as property sources may be duplicated or precedence ordering may become unpredictable.

If a custom repository serves as an aggregator:

- Explicitly define which backend has higher priority.
- Name property sources with backend/source identity.
- Preserve per-backend revisions if available.
- Handle required and optional backend failures separately.
- Do not let an empty backend silently mask a required backend failure.

If using the built-in composite repository, read the repository ordering configuration for your exact Spring Cloud version. Verify the final ordering via the endpoint response; do not rely solely on bean creation order in the Spring context.

## 13. Testing findOne Precedence

Unit tests must verify both metadata and property source ordering. Example using JUnit and Mockito:

~~~java
@Test
void returnsPropertySourcesInDescendingPriorityOrder() {
    when(store.resolveLabel("release-1"))
        .thenReturn("release-1");

    when(store.load(
            eq("orders-service"),
            eq(List.of("prod")),
            eq("release-1")
    )).thenReturn(List.of(
        new ConfigDocument(
            "application.yml", 10,
            Map.of("orders.timeout", "5s"), "r1"
        ),
        new ConfigDocument(
            "application-prod.yml", 20,
            Map.of("orders.timeout", "4s"), "r1"
        ),
        new ConfigDocument(
            "orders-service.yml", 30,
            Map.of("orders.timeout", "3s"), "r1"
        ),
        new ConfigDocument(
            "orders-service-prod.yml", 40,
            Map.of("orders.timeout", "2s"), "r1"
        )
    ));

    when(store.revisionFor(
            "orders-service",
            List.of("prod"),
            "release-1"
    )).thenReturn("r1");

    Environment result =
        repository.findOne("orders-service", "prod", "release-1");

    assertThat(result.getName()).isEqualTo("orders-service");
    assertThat(result.getProfiles()).containsExactly("prod");
    assertThat(result.getLabel()).isEqualTo("release-1");
    assertThat(result.getVersion()).isEqualTo("r1");

    assertThat(result.getPropertySources())
        .extracting(PropertySource::getName)
        .containsExactly(
            "orders-service-prod.yml",
            "orders-service.yml",
            "application-prod.yml",
            "application.yml"
        );

    assertThat(result.getPropertySources().get(0).getSource())
        .containsEntry("orders.timeout", "2s");
}
~~~

This test assumes higher <code>priority</code> means higher precedence and the repository appends sources in sorted order. If sorting changes or <code>addFirst</code> is used, the test should catch the inverted order.

Other tests should cover:

- Profiles with multiple values and whitespace.
- Null/blank labels resolved to the proper default.
- Non-existent label.
- Invalid or unauthorized application.
- No documents found.
- Backend timeout.
- Two sources with overlapping keys.
- Boolean, Number, List, and Map values.
- No data leakage between concurrent requests.
- Consistent revision across multiple documents.

## 14. Integration Testing via the HTTP Endpoint

Unit tests verify <code>findOne</code> logic, while integration tests must verify that the Config Server controller serializes Environment properly.

Example request:

~~~bash
curl --fail --silent --show-error \
  "http://localhost:8888/orders-service/prod/release-1"
~~~

Verify the response:

- HTTP status matches policy.
- <code>name</code>, <code>profiles</code>, and <code>label</code> are correct.
- <code>version</code> has a value when provided by the backend.
- <code>propertySources</code> appear in the right order.
- Each source has a stable <code>name</code> and <code>source</code> contains the right keys/values.
- Overlapping properties resolve according to tested precedence.
- No unexpected internal fields or secrets are present.

Write tests for consecutive requests with different applications/profiles/labels. This catches bugs where the repository holds a shared mutable Environment or Map.

Integration tests should also verify authentication and authorization if Config Server protects endpoints. A working repository does not mean every client is permitted to read every application.

## 15. Optimizing findOne as Clients and Requests Grow

In a multi-application environment, <code>findOne</code> may be called concurrently by many clients during startup or refresh. A slow implementation or one with N+1 queries will turn Config Server into a bottleneck.

### Avoiding N+1 Queries

Instead of querying each property or file in a separate round trip, the backend should load the needed set of documents in a single query or a small number of batch queries.

Do not design <code>findOne</code> to call the backend once per property. The contract returns the entire Environment for a request; leverage that to batch-load configuration.

### Caching by Full Key

If using a cache, keys must minimally distinguish:

- Application.
- Profile list in exact order.
- Resolved label/revision.
- Tenant or namespace if applicable.
- Options affecting output such as include-origin.

Do not cache by application alone, as it can serve the wrong profile or tenant configuration. Caches should have a TTL, size limit, and invalidation mechanism when revisions change.

### Do Not Share Mutable Objects

You can cache immutable snapshots of documents or serialized representations. When returning a response, construct a new Environment and new PropertySource/maps or use safe immutable structures.

Do not return the same mutable Environment object across multiple requests. Adding a PropertySource or modifying a map can cause another request to receive inconsistent data.

### Timeouts and Bulkheads

- Set timeouts for database/Git/Vault/API backends.
- Limit concurrent queries.
- Use appropriate connection pools.
- Separate slow backend errors from configuration-not-found outcomes.
- Add dedicated metrics for <code>findOne</code> latency and errors.

Do not let Config Server HTTP threads wait indefinitely on the backend. Retries should be bounded and not amplify load when the backend is overloaded.

## 16. Upgrading Spring Cloud Without Breaking Contracts

<code>Environment</code>, <code>PropertySource</code>, and the <code>EnvironmentRepository</code> interface are Config Server APIs. When upgrading Spring Boot or the Spring Cloud release train:

1. Upgrade dependencies according to a compatible Spring Cloud BOM.
2. Compile the custom repository against the new APIs.
3. Check method signatures on <code>EnvironmentRepository</code>, including overloads or default methods added in the release.
4. Check constructors and metadata on <code>Environment</code>/<code>PropertySource</code>.
5. Check origin support and serialization.
6. Run precedence and profile unit tests.
7. Run Environment endpoint integration tests.
8. Verify behavior for non-existent labels and empty Environments.
9. Verify security and ensure responses do not leak data.
10. Run a canary Config Server before replacing all replicas.

Do not depend on internal classes of <code>EnvironmentController</code> if you only need to provide a repository. Internal implementations can change between releases while repository contracts remain more stable.

If a new API adds an overload, do not guess its semantics. Read the Javadoc of the dependency in use and check whether <code>includeOrigin</code> or new metadata needs to be supported. Keep backend logic decoupled from DTOs via a small mapper to limit the scope of changes during upgrades.

## 17. Logging, Metrics, and Tracing for findOne

Every <code>findOne</code> call should be observable without logging configuration contents.

Useful metadata:

- Application.
- Profiles.
- Resolved label.
- Backend.
- Number of returned PropertySource entries.
- Revision/version.
- Duration.
- Outcome or error category.
- Correlation/trace ID.

Metrics may include:

| Metric | Meaning |
|---|---|
| <code>config.server.environment.find</code> | Processing duration of findOne |
| <code>config.server.environment.find.errors</code> | Number of failed findOne calls |
| <code>config.server.environment.property-sources</code> | Number of PropertySource entries returned |
| <code>config.server.backend.lookup</code> | Backend query duration |
| <code>config.server.backend.errors</code> | Backend errors |

These are illustrative custom metrics. Do not use arbitrary application names, commit labels, or property keys as high-cardinality tags if the value set is unbounded. Do not log the <code>source</code> map, tokens, or decrypted secrets.

## 18. Common Implementation Pitfalls

| Symptom | Cause | How to Check |
|---|---|---|
| Client receives wrong value for overlapping key | PropertySource order is inverted | Inspect JSON order and precedence tests |
| Environment has no profiles | Profiles not parsed or wrong constructor used | Check <code>getProfiles()</code> |
| Response label differs from requested | Non-existent label silently replaced with default | Check label resolver |
| Client cannot bind property | Wrong map key or value type | Inspect source map and binder |
| Request for another application gets stale data | Shared mutable Environment or cache key missing application | Check thread safety and cache key |
| Endpoint returns 200 but configuration is empty | Empty Environment returned without policy | Check <code>accept-empty</code> and store lookup |
| Git/Vault override behavior is confusing | Unclear composite repository ordering | Inspect propertySources and backend priority |
| Origin does not appear | Mapper drops metadata or API version lacks support | Check include-origin support |
| Config Server slows down during simultaneous startups | N+1 queries or unbounded backend concurrency | Measure findOne/backend duration |
| Upgrade breaks custom repository compilation | API signature or DTO constructor changed | Compile against new BOM and update adapter |

## 19. EnvironmentRepository Completion Checklist

- [ ] <code>findOne</code> accepts and preserves application, profile, and label accurately.
- [ ] Multi-value profiles are parsed and preserve ordering.
- [ ] Default label is resolved in a single consistent place.
- [ ] A new Environment is created per request.
- [ ] <code>name</code>, <code>profiles</code>, <code>label</code>, <code>version</code>, and <code>state</code> are populated with accurate semantics.
- [ ] Each document is mapped to a separate PropertySource when precedence must be preserved.
- [ ] <code>PropertySource.name</code> is stable and traceable.
- [ ] Source maps preserve appropriate String, Number, Boolean, List, and Map types.
- [ ] PropertySources are ordered by precedence and verified by tests.
- [ ] Config Server PropertySource DTO is not confused with Spring Framework PropertySource.
- [ ] Missing application/label, empty config, and backend failures have clear semantics.
- [ ] Origin metadata is preserved if supported by API/release.
- [ ] Composite backends have explicit ordering without duplicate merging.
- [ ] Repository is thread-safe and does not share mutable Environments.
- [ ] Cache keys include application, profiles, label/revision, and tenant as needed.
- [ ] Timeouts, batch lookups, and metrics are configured for the backend.
- [ ] Unit tests and HTTP integration tests verify the response.
- [ ] Upgrades are verified with a compatible BOM and canary.
- [ ] Logs/metrics do not contain property values, tokens, or secrets.

<code>findOne</code> is the translation point from an application/profile/label request into the Environment that Config Server returns to clients. A solid implementation creates a fresh Environment, maps each document into a clearly named PropertySource, preserves data types, and orders sources according to defined precedence. Combining clear contracts, consistent label/missing-data handling, testing at both repository and HTTP endpoint levels, and query/cache optimizations allows a custom Config Server to serve many applications reliably across scaling and upgrades.
