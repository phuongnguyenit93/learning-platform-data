# Declaring Connection String, Credentials, and Bucket

## 1. Goals and Context

In **Spring Data Couchbase**, configuring data access starts with three questions: **which cluster** the application connects to, **which identity** it uses, and **which bucket** it reads/writes data in. These three questions correspond to the connection string, credentials, and default bucket. If even one value is wrong, the document mapping layer, `CouchbaseRepository`, or `CouchbaseTemplate` may fail to initialize or fail on the first operation.

This lesson belongs to the **Connection Configuration** chapter of the `SPRING_DATA_COUCHBASE` module. After studying it, you can:

- Configure `spring.couchbase.connection-string`, `spring.couchbase.username`, `spring.couchbase.password`, and `spring.data.couchbase.bucket-name`.
- Distinguish cluster, bucket, scope, and collection; understand how the Couchbase SDK uses the connection string.
- Choose the right protocol for local environments or TLS connections; avoid embedding passwords in source code.
- Separate local/production configuration using environment variables or Spring profiles.
- Verify access permissions and isolate DNS, authentication, bucket, collection, and SQL++ index errors.

The examples use **Spring Boot 3.x** with the Spring Data Couchbase starter and the Couchbase Java SDK version managed by Spring Boot. For another ecosystem version, verify the property names in the configuration metadata of the deployed version.

## 2. Understanding the Three Configuration Layers

Suppose an order management application has the following data structure:

~~~text
Couchbase Cluster (nodes and services)
└── Bucket: sales
    ├── Scope: commerce
    │   ├── Collection: orders
    │   └── Collection: order_items
    └── Scope: _default
        └── Collection: _default
~~~

The three basic connection parameters do not share the same role:

| Value | Example | Role |
| --- | --- | --- |
| Connection string | `couchbase://127.0.0.1` | Starting point for the SDK to discover and connect to nodes/services belonging to the cluster |
| Username and password | `sales_app` / runtime secret | Authenticates identity and determines permitted operations via RBAC |
| Bucket | `sales` | Default data space accessed by Spring Data Couchbase |

**A bucket is distinct from a scope and a collection.** The bucket is selected via a Spring Data property. Scope and collection can be specified by entity mapping, such as `@Scope("commerce")` and `@Collection("orders")`. If an entity does not specify these two values, understand the default rules clearly before performing operations to avoid writing into `_default._default`.

~~~mermaid
flowchart LR
    A["Spring Boot Application"] --> B["Connection string<br/>Cluster bootstrap"]
    A --> C["Username / password<br/>Authentication"]
    A --> D["Bucket: sales<br/>Spring Data"]
    B --> E["Couchbase Cluster"]
    C --> E
    D --> F["Scope: commerce"]
    F --> G["Collection: orders"]
    E --> F
~~~

**Do not place the bucket name in the path of the connection string** out of habit from some relational databases. In Spring Data Couchbase, the connection string only serves cluster bootstrap; the default bucket has its own property.

## 3. Standard Spring Boot Properties

For Spring Boot to auto-configure `Cluster`, mapping, templates, and repositories, the Couchbase starter must be on the classpath:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

For the reactive access model, you can use `spring-boot-starter-data-couchbase-reactive`. Both models use the same core connection property groups.

Example `src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: sales-service
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:sales}"
~~~

| Property | Required in Example? | Purpose |
| --- | --- | --- |
| `spring.couchbase.connection-string` | Yes, can use a local default | Couchbase cluster bootstrap address |
| `spring.couchbase.username` | Yes | Couchbase user's username |
| `spring.couchbase.password` | Yes | Password, retrieved from a secret source |
| `spring.data.couchbase.bucket-name` | Yes, can use a local default | Bucket used by default by Spring Data |

**How to read placeholders:** the expression `${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}` reads the `COUCHBASE_CONNECTION_STRING` environment variable; if absent, it uses the local value after `:`. The expression `${COUCHBASE_USERNAME}` has no fallback: missing this variable is a configuration error to fix rather than using an insecure default account.

In the example above, the four `COUCHBASE_*` names are **environment variable conventions chosen by the application**, not fixed Spring Boot property names. Spring Boot substitutes placeholders at runtime.

There is an equivalent approach if you want to configure everything purely with standard Spring Boot environment variables without YAML placeholders:

~~~text
SPRING_COUCHBASE_CONNECTION_STRING=couchbase://127.0.0.1
SPRING_COUCHBASE_USERNAME=<account name>
SPRING_COUCHBASE_PASSWORD=<retrieved from secret manager>
SPRING_DATA_COUCHBASE_BUCKET_NAME=sales
~~~

*Relaxed binding* maps uppercase underscore-separated names to the corresponding properties. With this approach, it is not mandatory to re-declare all four values in `application.yml`. Choose one consistent convention in your project to reduce confusion across configuration sources.

## 4. Declaring the Connection String

### 4.1. The Connection String Is a Bootstrap Address

The Couchbase Java SDK uses the connection string to contact one or more seed nodes, fetch topology information, and then open connections to required services such as Key-Value or Query. It is **not** the URL of the Couchbase Admin UI and does not guarantee that the entire network path is ready just because one hostname responds.

Illustrative forms:

~~~text
# Couchbase Server running locally (no TLS)
couchbase://127.0.0.1

# Multiple seed nodes in an internal network
couchbase://cb-node-1.internal,cb-node-2.internal

# Cluster requiring TLS
couchbases://cb.example.internal
~~~

| Prefix | Meaning | When to Use |
| --- | --- | --- |
| `couchbase://` | Bootstrap via Couchbase protocol without TLS in the URL | Local environments or self-managed networks compliant with security policy |
| `couchbases://` | Bootstrap over TLS | Cloud/managed clusters or connections requiring encryption |

The domain names in the examples are hypothetical. For Couchbase Capella or a managed cluster, obtain the exact connection string provided by the vendor, and configure the corresponding network conditions and certificate trust.

**Why can connecting to one seed node still time out?** The SDK may receive a topology containing addresses of other nodes. When the cluster sits behind NAT, Docker, a proxy, or split private/public networks, advertised addresses might be unreachable from where the application runs. You need to inspect alternate addresses, DNS, and network paths for all services the application actually uses, rather than only testing the web UI.

### 4.2. TLS, Hostname, and Certificates

With `couchbases://`, the connection needs to validate the server certificate according to the trust configuration of the JVM/SDK and deployment environment. A properly secured connection must simultaneously satisfy:

1. The endpoint used by the application resolves and is permitted over the network.
2. The server certificate is valid for the hostname being used.
3. The CA/certificate chain is trusted by the client.
4. The Couchbase account has permission to access the intended resources.

Do not switch to `couchbase://` or disable certificate verification just to bypass TLS errors in production. How certificates/trust stores are configured can vary by Spring Boot and SDK version; apply the exact instructions for the version in use.

## 5. Username, Password, and Authorization

Couchbase typically uses user-identity authentication and role-based access control (RBAC). In Spring Boot, username/password are declared **separately** from the connection string:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET}"
~~~

**Do not** embed username and password inside the connection string expecting Spring Boot to parse them out; doing so also risks exposing secrets when URLs appear in logs, traces, or configuration snapshots.

Design permissions according to actual needs:

| Application Function | Permissions to Consider |
| --- | --- |
| `findById` by document ID | KV read permission on the target collection |
| `save`, `deleteById` | Appropriate KV write/delete permissions |
| Property-based repository queries, SQL++ | Query execution permissions on the accessed keyspace and appropriate indexes |
| Creating indexes, modifying scopes/collections | Separate administrative permissions; typically reserved for migration/DBA accounts |

Read/write document permissions do not imply permission to create indexes or administer buckets. Create an **application account with least-privilege permissions** on the needed buckets/scopes/collections, and use a separate administrative account for infrastructure provisioning steps.

### 5.1. Secret Management

- Locally, pass environment variables via your IDE run configuration, terminal, or development tools; never commit real passwords.
- In production, prefer a secret manager or the runtime environment's secret-injection mechanism (for example, Kubernetes Secrets integrated with a secret management system).
- Do not print `spring.couchbase.password` to logs, diagnostic endpoints, error reports, or build output.
- When rotating passwords, redeploy or refresh instance configuration per operational procedures; verify existing connections and permissions of the new account.

An `application.yml` committed with placeholders contains no secrets. However, environment variables and secret mounts themselves must also have access controls; do not include them in technical support reports or screenshots.

## 6. Selecting the Default Bucket

### 6.1. The Bucket Must Already Exist

The property:

~~~yaml
spring:
  data:
    couchbase:
      bucket-name: sales
~~~

only **selects** the bucket named `sales`. It does not instruct Couchbase Server to create the bucket automatically. Before running the application, ensure:

- The `sales` bucket has already been created on the target cluster.
- The account in use has permissions to access the bucket and the required collections.
- Capacity, persistence, and operational policies of the bucket have been configured by an administrator.
- The scope/collection targeted by entities also exists if not using the default area.

A **wrong bucket name** can manifest differently depending on when the SDK performs I/O. Startup without errors does not guarantee the application can read/write successfully; actual verification is required.

### 6.2. Bucket, Scope, and Collection in an Entity

For example, bucket `sales` contains scope `commerce` and collection `orders`. The configuration `bucket-name: sales` pairs with the entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    private String customerId;

    protected OrderDocument() {}

    public OrderDocument(String id, String customerId) {
        this.id = id;
        this.customerId = customerId;
    }

    public String getId() {
        return id;
    }

    public String getCustomerId() {
        return customerId;
    }
}
~~~

Repository accessing the entity:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

When calling `repository.save(new OrderDocument("order::1001", "customer::42"))`, the mapping intends to write to the keyspace:

~~~text
bucket = sales
scope = commerce
collection = orders
document key = order::1001
~~~

`@Id` represents the document key, **not** a relational primary key column. Reading/writing by ID via KV generally does not require a secondary index. Conversely, queries by attribute (such as searching by `customerId`) typically use SQL++ and require the Query service, corresponding permissions, and an index on the exact collection.

If an application needs to access multiple buckets, `spring.data.couchbase.bucket-name` remains only the **default bucket**. Multi-bucket scenarios require configuring client factories/templates or an appropriate access strategy per project design; you cannot switch buckets by changing `@Collection`.

## 7. Separating Local and Production Configuration

A controllable approach is to keep shared configuration in `application.yml`, then put non-sensitive differences into profiles.

`application.yml`:

~~~yaml
spring:
  application:
    name: sales-service
  couchbase:
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
~~~

`application-local.yml`:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
  data:
    couchbase:
      bucket-name: sales_local
~~~

`application-prod.yml`:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_PROD_CONNECTION_STRING}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_PROD_BUCKET}"
~~~

The application selects the profile via `spring.profiles.active` or the `SPRING_PROFILES_ACTIVE` environment variable provided by the environment. The configuration above is only an example: both local and production still must supply `COUCHBASE_USERNAME` and `COUCHBASE_PASSWORD`; production also requires the corresponding connection string and bucket.

**Note on precedence:** Spring Boot configuration sources have a defined order of precedence; environment variables can override values defined in YAML files. When troubleshooting a setting that appears "not to take effect", identify the active profile and the final source of the property rather than editing multiple files by guesswork. Do not dump the entire environment into logs, as that could expose passwords.

## 8. Connecting to the Cluster Does Not Guarantee Bucket Access Succeeds

Configuration can be parsed and beans created, yet the first I/O can still fail if the network, credentials, bucket, or permissions are wrong. Verification should be separated into layers:

~~~mermaid
flowchart TD
    A["Read config & initialize beans"] --> B{"Cluster bootstrap?"}
    B -- "No" --> C["Check DNS, seed nodes, TLS, network"]
    B -- "Yes" --> D{"Authenticated?"}
    D -- "No" --> E["Check username, password, secrets"]
    D -- "Yes" --> F{"Open bucket & perform KV?"}
    F -- "No" --> G["Check bucket, RBAC, scope, collection"]
    F -- "Yes" --> H{"Run SQL++ query?"}
    H -- "No" --> I["Check Query service, index, permissions"]
    H -- "Yes" --> J["Access configuration verified"]
~~~

### 8.1. Minimal KV Verification

In a small project, you can check the repository in a local environment by reading a non-existent ID. If it returns `Optional.empty()` without throwing an exception, the application has successfully executed a KV read on the collection mapped by the entity.

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
class LocalCouchbaseProbe {

    @Bean
    ApplicationRunner checkCouchbase(OrderRepository orders) {
        return args -> {
            // Intentionally non-existent ID: expects Optional.empty().
            orders.findById("probe::missing");
            System.out.println("Couchbase KV read completed");
        };
    }
}
~~~

This snippet is only a **local smoke test**, not a production health endpoint. Reading by ID does not require creating test data and does not require a secondary index. If the call throws an error, verify the bucket, scope, collection, KV permissions, and connectivity to the Data service.

Do not use `findAll()` as the initial bootstrap test: that operation typically involves the Query service and indexes, making it harder to separate connection errors from query errors.

### 8.2. Query Verification After KV

Once KV works, proceed to verify SQL++ queries and indexes with a real business query. For example, finding orders by `customerId` requires an index on the exact collection:

~~~sql
CREATE INDEX ix_orders_customer_id
ON `sales`.`commerce`.`orders`(`customerId`);
~~~

Index creation should belong in a migration/infrastructure workflow with appropriate permissions, not run automatically by the application account on every startup. When read-your-own-writes consistency is needed for SQL++ results, evaluate the appropriate scan consistency; KV operations by ID and SQL++ queries have different data visibility characteristics.

## 9. Quick Troubleshooting Table

| Symptom | Check First | Resolution Path |
| --- | --- | --- |
| Cannot resolve hostname | `spring.couchbase.connection-string`, DNS | Verify domain, endpoint, and network used by the process |
| Bootstrap timeout | Seed nodes, topology, advertised node addresses, service ports | Ensure the SDK can reach all required services |
| TLS handshake/certificate error | `couchbases://` prefix, hostname, trust chain | Fix trust/certificate or use a valid endpoint |
| Authentication failed | `username`, `password`, secret source | Check credentials and rotation timing |
| Access denied | RBAC permissions on bucket/scope/collection | Grant appropriate data permissions to the application account |
| Bucket not found | `spring.data.couchbase.bucket-name` and cluster | Verify the bucket exists on the connected cluster |
| `findById` works, repository query fails | Query service, index, SQL++ permissions | Check keyspace, index, and query permissions |
| Writes to wrong collection | `@Scope`, `@Collection`, default bucket | Compare mapping against data design |
| Works locally, fails in another environment | Active profile, env overrides, network/TLS | Verify effective config values while masking secrets |

**Diagnostic principle:** determine step by step **which configuration is running → whether the cluster can be reached → whether authentication succeeds → whether KV operations work on the right collection → whether SQL++ queries work**. These layers have distinct failure boundaries; avoid increasing timeouts or changing indexes when the real issue lies in DNS or passwords.

## 10. Practice Scenario: Changing Deployment Environments

A development team has successfully run the application on a laptop with:

~~~text
connection string = couchbase://127.0.0.1
bucket = sales_local
~~~

When deploying to a cluster with TLS, the team must declare the new environment's connection details and permissions; if local fallback values are still used, the process will try to connect to the host/container it is running on.

Practice workflow:

1. Prepare a `sales_prod` bucket, `commerce` scope, and `orders` collection on the target cluster; grant necessary permissions to `sales_app_prod`.
2. Supply `COUCHBASE_PROD_CONNECTION_STRING` with a `couchbases://...` endpoint and `COUCHBASE_PROD_BUCKET=sales_prod`; supply username/password via a secret manager.
3. Select the `prod` profile and verify that runtime uses the intended property sources.
4. Check DNS, TLS, and network paths from the host/container running the application to the target cluster.
5. Perform a KV read by a test ID on the target collection, then verify querying by `customerId` once the index is ready.
6. Confirm that application logs contain no passwords and the application account does not need permissions to create buckets or indexes.

**Completion criteria:** connects to the right cluster, authenticates as the application user, reads/writes to the right bucket/scope/collection, queries work with an appropriate index, and all credentials are passed securely per environment.

## 11. Knowledge Summary

In Spring Data Couchbase, `spring.couchbase.connection-string` describes **the cluster to connect to**, `spring.couchbase.username/password` provides **the identity for authentication**, and `spring.data.couchbase.bucket-name` determines **the default bucket**. Scope and collection belong to the mapping layer or specific access configuration. The Spring Boot starter creates the necessary beans automatically, but does not create buckets or grant permissions on the Couchbase side.

Good configuration design goes hand in hand with operational practices: keeping secrets out of source code, environment-appropriate TLS and networking, least-privilege RBAC, clear profiles, and KV smoke tests before testing SQL++ queries. This lays the foundation for moving on to document mapping, repositories, `CouchbaseTemplate`, indexes, TTL, CAS, transactions, and reactive API choices without confusing configuration errors with data logic errors.
