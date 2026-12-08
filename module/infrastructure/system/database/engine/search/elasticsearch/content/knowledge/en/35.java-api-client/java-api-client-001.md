# Choosing a Java API Client and Checking Compatibility with Elasticsearch

Java applications need a client that matches the Elasticsearch server version, Java runtime, and how the application accesses data. Choosing the right client prevents dependency conflicts, API errors during upgrades, and differences between legacy and new transports.

For new Java applications that need to call Elasticsearch directly, the default choice is the **Elasticsearch Java API Client** with the artifact `co.elastic.clients:elasticsearch-java`. This is the official client, providing strongly typed requests/responses, synchronous and asynchronous APIs, and builders to construct Query DSL. If an application uses Spring Data repositories and entity mapping following the Spring model, choose Spring Data Elasticsearch according to a compatible release train.

## 1. Distinguishing Java Options

| Option | Role | When to use |
|---|---|---|
| Elasticsearch Java API Client | High-level, strongly typed client generated from the Elasticsearch API specification | New Java applications or applications replacing an older client |
| REST 5 Client | Low-level HTTP transport based on Apache HttpClient 5, used by default by the Java API Client in newer branches | Default transport for the current Java API Client |
| Legacy REST Client | Low-level HTTP transport based on Apache HttpClient 4 | Legacy applications with custom transport configuration that need transition time |
| Java High Level REST Client (HLRC) | Previous-generation high-level client | Only for maintaining legacy systems during migration; deprecated |
| Spring Data Elasticsearch | Spring abstraction with repositories, entity mapping, and `ElasticsearchOperations` | Spring applications needing Spring Data-style persistence integration |

The Java API Client and REST 5 Client are not competing libraries. The Java API Client provides typed Elasticsearch APIs; the REST 5 Client handles HTTP connections, connection pooling, TLS, load balancing, and transport functions. In the default configuration, the application only needs to declare the Java API Client dependency.

### Java API Client vs. HLRC

The Java API Client is the current official client generation. It is generated from the Elasticsearch API specification and provides typed classes corresponding to requests/responses. HLRC has been deprecated since Elasticsearch 7.15 in favor of the Java API Client.

| Criterion | Java API Client | HLRC |
|---|---|---|
| Status | Current official client | Deprecated |
| Data types | Strongly typed per API specification | Previous-generation high-level request/response set |
| Request construction | Fluent builders and lambdas | Dedicated request classes |
| New APIs | Updated with client releases | Not an option for new APIs |
| Migration | Recommended for new development | Plan migration away from it |

Do not maintain two high-level clients simultaneously just because both can call Elasticsearch. Using multiple client generations in one application increases dependencies, transport configurations, and maintenance overhead.

### Java API Client vs. Spring Data Elasticsearch

Spring Data Elasticsearch provides a higher-level abstraction, suitable when an application wants to use repositories, entity annotations, converters, and `ElasticsearchOperations`. The Java API Client is suitable when you need direct control over Elasticsearch APIs, specialized queries, or new features not yet covered by framework abstractions.

You can use the Java API Client directly in a Spring application without having to use Spring Data. Conversely, when using Spring Data Elasticsearch, let the Spring Data release train manage the related version set and inspect the client pulled in via the dependency tree.

## 2. Java API Client and Elasticsearch Compatibility Matrix

Elastic releases the Java API Client per Elasticsearch major/minor release; client patch releases may be published independently for faster bug fixes.

Current official matrix for the Java API Client:

| Elasticsearch server | Corresponding Java API Client branch | Notes |
|---|---|---|
| 8.x | 8.x | The 8.x branch supports servers up to 8.19 per the current matrix |
| 9.x | 9.x | Use the 9.x branch for 9.x servers |
| main / development | main | For developing and testing future branches |

For production, choose a client in the same major version as the server according to the official matrix. Do not assume a client from a different major version will be supported simply because some REST APIs have format compatibility mechanisms.

### Forward compatibility within the same major version

The Java API Client has a forward compatibility policy: the client supports communicating with Elasticsearch minor versions equal to or newer than its own without breaking basic communication. For example, client 8.12 can communicate with server 8.13.

This **does not mean** an older client automatically understands new APIs or features of a newer server. If server 8.13 introduces a new API, the application needs a Java API Client version containing the 8.13 API specification to use that API with pre-generated types.

| Client | Server | Interpretation |
|---|---|---|
| 8.12 | 8.12 | Same minor; appropriate choice |
| 8.12 | 8.13 | Forward-compatible for known APIs; new 8.13 APIs require client 8.13 |
| 8.13 | 8.13 | Same minor; can use APIs of the corresponding release |
| 8.13 | 8.12 | Not in the guaranteed forward compatibility direction; should not be assumed supported |

### Patch version rules

Within the same major/minor, Elastic explicitly states the example: Java client 8.13.x is compatible with Elasticsearch server 8.13.y when y is greater than or equal to x.

For example:

- Client 8.13.2 with server 8.13.2: compatible.
- Client 8.13.2 with server 8.13.5: compatible per the patch rule.
- Client 8.13.5 with server 8.13.2: not covered by the stated patch compatibility guarantee.

Client patches and server patches are not necessarily released on the same day. There is no need to force both patch numbers to be identical; pick a released client patch that satisfies the compatibility rule with the server, and read the client release notes.

### Limits of the compatibility guarantee

The backward compatibility policy for Elasticsearch language clients applies only to default Elasticsearch distributions and comes with no warranty. If connecting to another distribution, fork, or protocol-compatible service, check the compatibility matrix published by that provider.

During a major upgrade, Elastic recommends upgrading the server first and the client afterward because forward compatibility allows the application to keep communicating during the transition. However, follow the major upgrade guide and test the exact Java client version, API compatibility mode, plugins, and endpoints used by the application. Do not treat this as an indefinite support guarantee for arbitrary major version pairs.

## 3. Checking the Java Runtime

The application's Java version is a constraint independent of the Elasticsearch server version.

| Java API Client | Minimum Java runtime | Consequence when choosing |
|---|---|---|
| 8.x | Java 8 per the pre-9.0 baseline | Can fit applications still running Java 8 if using server/client in the 8.x matrix |
| 9.x | Java 17 | Application must run on Java 17 or higher |

Starting with Java API Client 9.0, the minimum Java requirement increased from Java 8 to Java 17. If the application cannot upgrade its runtime to Java 17 yet, you cannot simply change the dependency to the 9.x client branch; you must plan a Java runtime upgrade or continue using a supported client branch with the current server.

Check all of the following:

- The JDK used to compile and the JRE/JVM running in production.
- Maven/Gradle toolchain and target bytecode.
- Spring Boot, Spring Framework, and JSON library versions.
- The Java version in the container image or deployment environment.
- Whether the CI plugin/build agent runs the target JDK.

A successful build on a developer machine using Java 21 does not prove the artifact will run on a production container using Java 11.

## 4. Choosing Dependencies and Transport

### Gradle

Example with the Java API Client 9.x branch per current installation documentation:

~~~groovy
dependencies {
    implementation("co.elastic.clients:elasticsearch-java:9.5.0")
}
~~~

### Maven

~~~xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>9.5.0</version>
</dependency>
~~~

The version number in the examples reflects the version used on the official installation page at the time of writing. When creating a real project, replace it with a patch release compatible with your server's major/minor version and the application's Java runtime.

With client 9.x, the REST 5 Client based on Apache HttpClient 5 is the default and recommended transport. It is included in the Java API Client dependency, so new applications do not need to declare REST 5 Client separately just to connect.

### When you need to keep the Legacy REST Client

In the 9.x branch, the legacy REST Client has become an optional dependency. If an application upgrades from 8.x but still needs to use the old transport, it must declare the corresponding dependency explicitly and keep its version synchronized with the Java API Client:

~~~groovy
dependencies {
    implementation("co.elastic.clients:elasticsearch-java:9.5.0")
    implementation("org.elasticsearch.client:elasticsearch-rest-client:9.5.0")
}
~~~

This is a transitional solution for applications with custom transport configurations. Document the reason for keeping the legacy transport and plan to migrate to the REST 5 Client; Elastic documentation warns that the legacy transport may be removed in a future major release.

### Centralized version management

Do not scatter Elasticsearch client versions across multiple modules. Use a single property or version catalog to upgrade consistently, then inspect the dependency tree to catch unwanted transitive REST client or JSON mapper versions.

With Gradle, you can use a version catalog:

~~~toml
[versions]
elasticsearch-java = "9.5.0"

[libraries]
elasticsearch-java = { module = "co.elastic.clients:elasticsearch-java", version.ref = "elasticsearch-java" }
~~~

In the module:

~~~kotlin
dependencies {
    implementation(libs.elasticsearch.java)
}
~~~

Do not use dynamic versions like `9.+` in production builds. Pinned versions ensure CI and production environments use the same dependency graph.

## 5. Connecting Securely to Elasticsearch

Self-managed Elasticsearch typically enables authentication and TLS under its default security configuration. Applications must use HTTPS and trust the cluster's CA certificate. Do not disable certificate verification just to bypass TLS errors.

Example connecting with an API key and CA fingerprint using Java API Client 9.x:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.transport.TransportUtils;

import javax.net.ssl.SSLContext;

public final class ElasticsearchConnection {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ES_URL");
        String apiKey = System.getenv("ES_API_KEY");
        String caFingerprint = System.getenv("ES_CA_FINGERPRINT");

        SSLContext sslContext =
            TransportUtils.sslContextFromCaFingerprint(caFingerprint);

        try (ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
                .host(endpoint)
                .apiKey(apiKey)
                .sslContext(sslContext))) {

            var info = client.info();
            System.out.println("Elasticsearch version: "
                + info.version().number());
        }
    }
}
~~~

Environment variables are supplied from a secret manager or the platform's secret management mechanism. Do not commit production API keys, passwords, certificate private keys, or fingerprints into source code.

If using a CA certificate file instead of a fingerprint, you can create an `SSLContext` using `TransportUtils.sslContextFromHttpCaCrt(...)`. Ensure the URL uses `https://` and the certificate chain is verified.

### Choosing the right authentication

| Mechanism | When to use |
|---|---|
| API key | Applications/service accounts needing permissions scoped by index and operation |
| Username/password | Simple integrations or environments already managing users/roles |
| Bearer token | Integrating tokens from the Elasticsearch Token Service or a compatible authentication system |
| Client certificate (mTLS) | Infrastructure requiring client authentication at the TLS layer |

Grant least-privilege permissions to service accounts. An application that only needs to write to an index should not use the `elastic` superuser account with cluster-wide administrative privileges.

## 6. Creating the Client, Using APIs, and Managing Lifecycle

The Java API Client has three main parts:

1. **API client:** provides typed namespaces and methods for Elasticsearch APIs.
2. **JSON mapper:** converts between Java objects and JSON; Jackson is the common default choice.
3. **Transport:** handles HTTP, TLS, connections, and network communication details.

Clients are immutable, stateless, and thread-safe. The transport holds network resources and must be closed when the application stops. In server applications, create the client in the application lifecycle (singleton/bean) and reuse it across requests; do not create a new client for every HTTP request in the application.

Example document model:

~~~java
public record Product(
    String sku,
    String name,
    double price
) {}
~~~

Creating an index and writing a document:

~~~java
Product product = new Product("bk-1", "City bike", 123.0);

client.indices().create(c -> c
    .index("products")
);

var response = client.index(i -> i
    .index("products")
    .id(product.sku())
    .document(product)
);

System.out.println("Indexed version: " + response.version());
~~~

Reading a document:

~~~java
var response = client.get(g -> g
        .index("products")
        .id("bk-1"),
    Product.class
);

if (response.found()) {
    Product stored = response.source();
    System.out.println(stored);
}
~~~

Searching with a typed query builder:

~~~java
var response = client.search(s -> s
        .index("products")
        .query(q -> q
            .match(m -> m
                .field("name")
                .query("bicycle")
            )
        ),
    Product.class
);

response.hits().hits().forEach(hit -> {
    Product product = hit.source();
    if (product != null) {
        System.out.println(product.name());
    }
});
~~~

The examples above illustrate the API structure. In a real application, create the index with appropriate mappings/settings before writing documents and handle error cases such as missing index, conflict, timeout, 429, or mapping errors.

### Closing the client properly

If creating the client/transport manually in a standalone Java application, close the client when finished to release the HTTP client's connection pool and threads. If using dependency injection, manage closing within the bean/container lifecycle. Do not close the client after each operation because the client is designed to be shared.

Builders have mutable state and are not thread-safe. Create a builder for each request construction, call `build()`, and discard the builder; do not store a builder in a singleton to share across multiple threads.

## 7. Choosing Spring Data Elasticsearch by Release Train

Spring Data Elasticsearch has its own release schedule and compatibility matrix. Do not choose a version merely by looking at the transitive dependency version of the Elasticsearch Java API Client.

The table below lists the latest release trains in the Spring Data Elasticsearch documentation at the time of writing:

| Spring Data release train | Spring Data Elasticsearch | Referenced Elasticsearch | Spring Framework |
|---|---|---|---|
| 2026.1 | 6.2.x | 9.5.6 | 7.1.x |
| 2026.0 | 6.1.x | 9.4.2 | 7.0.x |
| 2025.1 | 6.0.x | 9.2.2 | 7.0.x |
| 2025.0 | 5.5.x (out of maintenance) | 8.18.1 | 6.2.x |

These are the versions used to build the release train and compatibility matrix, not a claim that any patch of the components can be swapped arbitrarily. Check the release train documentation, maintenance status, and Spring Boot dependency management before choosing.

### When to use Spring Data

Choose Spring Data Elasticsearch when:

- The application already uses Spring Data repositories and wants a consistent persistence model.
- Entity mapping, converters, and repository abstractions meet the requirements.
- The team wants deep integration with Spring configuration and lifecycle.

Choose the Java API Client directly when:

- You need to use new Elasticsearch APIs as soon as the client releases them.
- You need fine-grained control over Query DSL or requests/responses.
- The application does not use Spring Data or does not need repository abstractions.
- You want to reduce abstraction layers and track the client version directly.

You can use the Java API Client inside a Spring Boot application without using Spring Data. When using Spring Data, prefer abstractions like `ElasticsearchOperations` if you want to leverage the compatibility Spring Data announces for upcoming Elasticsearch versions.

## 8. Checking Compatibility When Upgrading Elasticsearch

Upgrading client and server is a change that can affect compile-time APIs, JSON serialization, transport, authentication, and request behavior. Follow a repeatable process.

### Step 1: Record the baseline

Save the following information:

- Full Elasticsearch server version, e.g. `8.19.x` or `9.5.x`.
- Distribution and deployment environment.
- Java runtime and target bytecode.
- Java API Client, transport, and JSON mapper versions.
- Spring Boot/Spring Data release train if applicable.
- APIs, plugins, custom analyzers, and features currently used by the application.

You can get the server version via:

~~~http
GET /
~~~

In the Java API Client, `client.info()` returns cluster information, including the server version.

### Step 2: Choose the client branch

- Server 8.x: choose the 8.x Java API Client branch in the compatibility matrix.
- Server 9.x: choose the 9.x Java API Client branch.
- Check the Java runtime: the 9.x branch requires Java 17 or higher.
- Check patch compatibility and choose a client patch compatible with the server patch.
- If using Spring Data, pick the Spring Data release train first, then check the Elasticsearch and Spring Framework versions supported by that train.

### Step 3: Read release notes

The Java API Client is generated from the API specification. Specification edits can change data types, required/optional fields, or request/response structures. Some changes requiring code updates can appear even in patch or minor releases.

Therefore, protocol-level version compatibility does not mean source code is always binary-compatible or compiles without changes. Before upgrading versions:

- Read the release notes of the target client branch.
- Check breaking changes and known issues.
- See if the APIs your application uses changed types or builders.
- Inspect the dependency tree after upgrading.
- Compile and run integration tests.

### Step 4: Test against the target server

A minimal smoke test should verify:

1. HTTPS connection and authentication succeed.
2. Reading server info succeeds.
3. Creating or checking an index with the expected mapping.
4. Indexing a document and reading it back by ID.
5. Running a representative query.
6. Testing the Bulk API if the application ingests data.
7. Handling 400, 401/403, 404, 409, 429, and timeout errors as required.
8. Shutting down the application and confirming the transport leaves no dangling threads/connections.

If the application must support multiple server minor versions, run the same integration test suite on each version in the CI matrix. Do not test only on the latest server.

### Step 5: Upgrade in order

When upgrading the Elasticsearch server, Elastic recommends upgrading the server first and the client afterward. Forward compatibility allows the existing client to continue communicating while the server is already upgraded. Then update the client to use new APIs and receive bug fixes.

During a major upgrade, perform full checks according to the upgrade guide, REST API compatibility, plugins, and client version. Do not overlook the Java runtime upgrade requirement when moving from client 8.x to 9.x.

## 9. Common Dependency and Connection Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `UnsupportedClassVersionError` | Java runtime is older than the client bytecode | Check Java baseline; client 9.x requires Java 17+ |
| `NoClassDefFoundError: jakarta/json/spi/JsonProvider` | JSON-P 1.x dependency overridden by BOM/plugin or missing JSON-P 2.x | Inspect dependency tree; add `jakarta.json-api` 2.1.3 when that is the root cause |
| `NoClassDefFoundError` related to `org.apache.commons.logging.LogFactory` | Missing required logging dependency in some client 9.0.0 configurations | Check known issues and dependency graph; prefer a patched release |
| TLS handshake or PKIX path error | Client does not trust CA or wrong endpoint/protocol used | Configure CA certificate/fingerprint and use HTTPS |
| HTTP 401 | Invalid or expired credentials or API key | Check secret and authentication |
| HTTP 403 | User/API key lacks privileges | Grant least-privilege permissions for needed indices/APIs |
| HTTP 404 | Index, alias, or endpoint does not exist | Check index name and API version |
| HTTP 429 | Cluster is overloaded or rejecting requests | Reduce concurrency, backoff, and handle controlled retries |
| Request timeout | Timeout too short, slow network, or long operation | Distinguish connect/socket/response/pool timeouts; do not retry blindly |

### JSON-P conflict

The Java API Client installation documentation notes a common case: applications may encounter `ClassNotFoundException jakarta.json.spi.JsonProvider` when a BOM or build plugin overrides JSON-P 2.x with JSON-P 1.x using the `javax.json` namespace.

If this error occurs, inspect the dependency tree to confirm the actual version. In cases missing the Jakarta JSON-P 2.1.3 API, you can declare it directly:

~~~groovy
dependencies {
    implementation("jakarta.json:jakarta.json-api:2.1.3")
}
~~~

Do not add dependencies reflexively if the actual cause is a different conflict. Check both the runtime classpath and the mapper version in use.

### Timeouts and retries

Distinguish the timeouts:

- Connect timeout: time to establish TCP/TLS.
- Socket timeout: I/O wait time on an established socket.
- Response timeout: time waiting for response data.
- Connection request timeout: time waiting to acquire a connection from the pool.

Do not set short response timeouts out of habit from web browser HTTP clients. Some Elasticsearch operations can take several minutes. A timeout that is too short can cause the client to treat a request as failed while the server is still processing it; non-idempotent retries can cause duplicate side effects.

Use timeouts appropriate for the operation type and latency budget. For 429 or transient errors, use bounded retries with exponential backoff; do not retry all 4xx errors.

## 10. Project Client Selection Checklist

- [ ] Identify the exact Elasticsearch server major, minor, and patch versions.
- [ ] Confirm whether the server uses the default distribution or another distribution.
- [ ] Check the Java runtime and target bytecode.
- [ ] Select the Java API Client branch matching the server major version.
- [ ] Check forward compatibility, patch rules, and new APIs needed.
- [ ] If using the 9.x Java client, confirm Java 17 or higher.
- [ ] Choose REST 5 Client by default for new applications; keep legacy transport only with a clear reason.
- [ ] Do not start new projects with the deprecated HLRC.
- [ ] If using Spring Data, select the release train per its separate compatibility matrix.
- [ ] Pin dependency versions and manage them centrally in the build.
- [ ] Check the JSON mapper, JSON-P, and dependency tree.
- [ ] Configure HTTPS, CA trust, and authentication using secure secrets.
- [ ] Create one shared client tied to the application lifecycle.
- [ ] Read release notes and known issues before upgrading versions.
- [ ] Run smoke tests and integration tests on the exact target server version.
- [ ] Document the verified client/server/runtime matrix in operations documentation.

## References

- [Elastic: Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [Elastic: Installation](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/installation)
- [Elastic: Getting started with the Java client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started)
- [Elastic: Connecting](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/connecting)
- [Elastic: The transport layer](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport)
- [Elastic: REST 5 Client initialization](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/usage/initialization)
- [Elastic: REST 5 Client timeouts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/config/timeouts)
- [Elastic: Java client object lifecycles and thread safety](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/object-lifecycles)
- [Elastic: Java client breaking changes policy](https://www.elastic.co/docs/reference/elasticsearch/clients/java/breaking-changes-policy)
- [Elastic: Java client known issues](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/known-issues)
- [Elastic: Java client 9.0.0 release notes](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/9-0-0)
- [Spring Data Elasticsearch: Versions and compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html)
