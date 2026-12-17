# Initializing Clients with URL, Database or Bucket, Organization, and Token

> **Chapter:** Java Client  
> **Scope:** Choose the right Java client for InfluxDB 1.x, 2.x, or 3.x; configure the server address, database/bucket, organization, and credentials; create clients using factories or options builders; manage connection lifecycles and avoid common configuration errors. Examples prioritize the official API of each generation without mixing configuration models across versions.

## 1. Learning Objectives

After this lesson, learners can:

1. Choose the right Java client artifact for the InfluxDB generation being connected.
2. Distinguish server URL from database, bucket, and organization.
3. Understand how tokens used in InfluxDB 2.x/3.x differ from username/password in the InfluxDB 1.x API.
4. Initialize an InfluxDB 2.x client using URL, token, organization, and bucket.
5. Initialize a client via the `InfluxDBClientOptions` builder for explicit configuration.
6. Initialize an InfluxDB 1.x client using URL, username/password, database, and retention policy.
7. Recognize cases where InfluxDB 1.8+ uses the v2 compatibility API.
8. Initialize an InfluxDB 3 client using host URL, database token, and database.
9. Manage the client along the application lifecycle, close resources properly, and protect credentials.
10. Diagnose wrong URL, wrong organization/bucket/database, insufficient token permissions, or client/server version mismatches.

## 2. First, Choose the Right Java Client

InfluxData maintains different Java clients for different API generations. Class names may look similar, but packages, initialization parameters, and query protocols differ.

| Server | Java artifact | Core initialization parameters | Data model |
|---|---|---|---|
| InfluxDB 1.x | `org.influxdb:influxdb-java` | URL, username/password; then select database and retention policy | Database, retention policy, InfluxQL |
| InfluxDB 2.x / Cloud TSM | `com.influxdb:influxdb-client-java` | URL, API token, organization, bucket | Organization, bucket, token, Flux, and API v2 |
| InfluxDB 1.8+ via v2 compatibility API | `com.influxdb:influxdb-client-java` or v1 client | URL, compatibility token, organization `-`, bucket as `database/retention_policy` | API v2 compatibility on server 1.8+ |
| InfluxDB 3 Core | `com.influxdb:influxdb3-java` | Host URL, database token, database | Database, token, SQL/InfluxQL; queries via Arrow Flight |

### 2.1. Java and Client Library Versions

Official documentation versions verified at the time of writing:

| Client | Reference version | JDK requirement |
|---|---:|---|
| `influxdb-java` for v1 | Use a stable release suitable for the project from Maven Central | Java 8+ per README |
| `influxdb-client-java` for v2 | 8.0.0 | Java 17+; 6.x branch for projects needing older JDKs |
| `influxdb3-java` for v3 | 1.11.0 | Java 17+ |

Do not pick a client solely because the artifact name contains "Java". The v2 client is not the v3 client; the v1 client does not provide full InfluxDB 2.x organization/bucket features.

## 3. Understanding Connection Parameters

### 3.1. URL or Host

The URL identifies the server address called by the application. It typically includes scheme, hostname, and port:

~~~text
http://localhost:8086
https://influx.example.internal:8086
https://<cloud-region-host>
~~~

Common default ports:

- InfluxDB 1.x and 2.x: the HTTP API usually listens on port `8086`.
- InfluxDB 3 Core: defaults typically use port `8181` for the server endpoint.

For InfluxDB Cloud, retrieve the exact URL for your region/cluster from the admin console. Do not derive a Cloud URL by appending an organization or bucket name.

The URL passed to the client is the server base URL. Do not manually append `/api/v2/write`, `/api/v2/query`, or `/query` to the URL parameter when the client library constructs those endpoints automatically.

### 3.2. Database and Bucket

Database and bucket are two distinct concepts:

- InfluxDB 1.x uses a database containing retention policies.
- InfluxDB 2.x uses a bucket to store time-series data and retention configuration.
- InfluxDB 3.x uses a database; do not pass a bucket following the v2 client model.

A bucket is not merely another name for a database. It is the data storage and retention scope in the v2 model.

### 3.3. Organization

An organization is the administrative boundary in InfluxDB 2.x/Cloud TSM. An organization contains buckets, users, authorizations, tasks, and related resources.

The v2 client can configure a default organization so write/query APIs do not have to receive the organization on every call. An organization does not replace a bucket: one organization can contain many buckets.

InfluxDB 1.x has no organization in its native model. The InfluxDB 3 client uses a database and database token; do not pass an organization into standard v3 constructors.

### 3.4. Token, Username, and Password

| Generation | Common credentials | Required permissions |
|---|---|---|
| InfluxDB 1.x native API | Username/password | Read/write permissions on the appropriate database |
| InfluxDB 2.x | API token | Read and/or write on target buckets; token is bound to an organization |
| InfluxDB 3.x | Database token | Read/write permissions on the selected database |
| InfluxDB 1.8+ v2 compatibility | Compatibility token, typically expressed as `username:password` | Per-user/database permissions and compatibility API enabled |

A token only authenticates identity and granted permission scopes. Having a token does not mean the application can read/write every bucket or database.

## 4. Preparing Before Client Initialization

Before writing Java code, confirm the following information:

1. Server version and product: InfluxDB OSS/Enterprise/Cloud 1.x, 2.x, or 3.x.
2. Exact base URL, including http/https scheme and port.
3. Target database or bucket already exists, or the user/token has permission to create it if the application manages it.
4. Exact organization if using InfluxDB 2.x.
5. Token/username/password of the right type for the API the client uses.
6. Token has the minimum required permissions: write-only for writers, read-only for readers, read/write when the application needs both.
7. Valid TLS certificate and network route if connecting over HTTPS, proxy, or firewall.
8. JDK compatible with the client library version.

### 4.1. Do Not Put Credentials in the URL

Do not embed tokens, usernames, or passwords in the URL:

~~~text
https://user:password@influx.example.internal:8086
https://influx.example.internal:8086?token=secret-token
~~~

URLs can appear in logs, exceptions, metrics, or monitoring dashboards. Pass credentials through the client API via the proper parameters and use your deployment platform's secret manager/environment injection.

## 5. Adding Dependencies to a Java Project

### 5.1. InfluxDB 2.x — Maven

The v2 Java client is published on Maven Central:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Version 8.0.0 requires Java 17 or higher. If the project still runs an older JDK, the client README directs you to the 6.x branch; verify the compatibility matrix and release notes before pinning a version.

### 5.2. InfluxDB 2.x — Gradle

~~~kotlin
dependencies {
    implementation("com.influxdb:influxdb-client-java:8.0.0")
}
~~~

### 5.3. InfluxDB 3.x — Maven

The v3 Java client has a separate artifact:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

Version 1.11.0 raises the minimum requirement to JDK 17. The query path uses Apache Arrow Flight/gRPC; the runtime requires JVM settings compatible with Arrow per the release documentation.

### 5.4. InfluxDB 3.x — Gradle

~~~kotlin
dependencies {
    implementation("com.influxdb:influxdb3-java:1.11.0")
}
~~~

### 5.5. InfluxDB 1.x — Maven

The native v1 client has the artifact:

~~~xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>2.25</version>
</dependency>
~~~

Version 2.25 is the reference release for the v1 artifact in examples. When a project has its own BOM or dependency management, pin compatible versions in one unified place. Do not take a version from `influxdb-client-java` or `influxdb3-java` and put it on the v1 artifact.

## 6. Reading Credentials from the Environment

Example using environment variables:

~~~bash
export INFLUX_URL="https://influx.example.internal:8086"
export INFLUX_TOKEN="replace-with-a-scoped-token"
export INFLUX_ORG="factory-ops"
export INFLUX_BUCKET="factory-raw"
~~~

Java:

~~~java
String url = requireEnv("INFLUX_URL");
String tokenValue = requireEnv("INFLUX_TOKEN");
String org = requireEnv("INFLUX_ORG");
String bucket = requireEnv("INFLUX_BUCKET");

char[] token = tokenValue.toCharArray();

static String requireEnv(String name) {
    String value = System.getenv(name);
    if (value == null || value.isBlank()) {
        throw new IllegalStateException(
            "Missing required environment variable: " + name
        );
    }
    return value;
}
~~~

In production examples, the `requireEnv` helper should reside in a dedicated configuration class. Do not log tokens, do not commit `.env` files containing secrets, and do not pass tokens as command-line arguments if the platform exposes process arguments.

## 7. Initializing InfluxDB 2.x with the Factory

This is the most concise initialization when URL, token, organization, and bucket are already known.

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;

public final class InfluxConnection {

    public static void main(String[] args) {
        String url = requireEnv("INFLUX_URL");
        char[] token = requireEnv("INFLUX_TOKEN").toCharArray();
        String org = requireEnv("INFLUX_ORG");
        String bucket = requireEnv("INFLUX_BUCKET");

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket)) {
            System.out.println("InfluxDB 2.x client initialized");
            // Inject/reuse client for application operations.
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
~~~

Factory overload:

~~~java
InfluxDBClientFactory.create(url, token, org, bucket);
~~~

Meaning of each parameter:

| Parameter | Example value | Role |
|---|---|---|
| url | `https://influx.example.internal:8086` | InfluxDB 2.x base URL |
| token | `char[]` | Authorized API token |
| org | `factory-ops` | Default organization |
| bucket | `factory-raw` | Default bucket for write operations |

The created client provides sub-APIs such as Write API, Query API, and Management APIs. URL/token/org/bucket are configured once on the client rather than passed manually to every operation.

### 7.1. Initializing with URL and Token Only

If an application needs multiple buckets or organizations, create the client at the server/token level and pass org/bucket into each appropriate API call:

~~~java
InfluxDBClient client =
    InfluxDBClientFactory.create(url, token);
~~~

Then, with the blocking Write API, pass the organization and bucket directly into the write method:

~~~java
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.write.Point;

WriteApiBlocking writeApi =
    client.getWriteApiBlocking();

// point is a Point instance created by the application.
writeApi.writePoint(otherBucket, org, point);
~~~

The `writePoint(bucket, org, point)` overload specifies the target per write. For queries, choose the bucket in the Flux source and pass the organization if the query method requires it. Do not assume the client infers the bucket from the token.

## 8. Initializing InfluxDB 2.x with InfluxDBClientOptions

When explicit configuration is needed or you want to extend HTTP options, use the options builder.

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;

char[] token = requireEnv("INFLUX_TOKEN").toCharArray();

InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .url(requireEnv("INFLUX_URL"))
    .authenticateToken(token)
    .org(requireEnv("INFLUX_ORG"))
    .bucket(requireEnv("INFLUX_BUCKET"))
    .build();

try (InfluxDBClient client = InfluxDBClientFactory.create(options)) {
    // Use the configured client.
}
~~~

Both approaches below create a v2 client with the same core configuration:

~~~java
InfluxDBClientFactory.create(url, token, org, bucket);
~~~

~~~java
InfluxDBClientFactory.create(
    InfluxDBClientOptions.builder()
        .url(url)
        .authenticateToken(token)
        .org(org)
        .bucket(bucket)
        .build()
);
~~~

The options builder is appropriate when you need additional HTTP client settings, log levels, timeouts, or TLS per the API of your exact library version. Only enable body-level logging in controlled test environments because requests/responses may contain sensitive data.

## 9. Organization and Bucket in InfluxDB 2.x

### 9.1. Organization Is the Administrative Context

An organization defines the resource scope in InfluxDB 2.x. Tokens must be created in the appropriate organization and hold permissions on the target buckets.

If the organization name is wrong or the token belongs to another organization, requests may return 401/403 or resource not found even if the server URL is correct.

### 9.2. Bucket Is Where Data Is Stored

A bucket consists of a name, an organization, and retention rules. When creating a client with a default bucket, the Write API can use that bucket without passing it every time.

A bucket is not a database in InfluxDB 1.x. When migrating a v1 application to v2, map database + retention policy to buckets according to your migration plan.

### 9.3. Token Scope Must Match

| Task | Minimum permission |
|---|---|
| Write metrics only | Write on the target bucket |
| Read dashboards only | Read on the source bucket |
| Read and write | Read + Write on the respective buckets |
| Create buckets/organizations/tokens | Corresponding administrative permissions; do not use a regular writer token |

Do not use an operator/admin token for every microservice. Create dedicated tokens per workload so they can be revoked or rotated without impacting other applications.

## 10. Initializing InfluxDB 1.x with the Native Java Client

The InfluxDB 1.x native API uses databases and retention policies. The official Java client is artifact `org.influxdb:influxdb-java` with package `org.influxdb`.

### 10.1. Connecting with URL and Username/Password

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;

public final class InfluxV1Connection {

    public static void main(String[] args) {
        String url = requireEnv("INFLUX_URL");
        String username = requireEnv("INFLUX_USERNAME");
        String password = requireEnv("INFLUX_PASSWORD");
        String database = requireEnv("INFLUX_DATABASE");
        String retentionPolicy = System.getenv("INFLUX_RETENTION_POLICY");

        InfluxDB client =
            InfluxDBFactory.connect(url, username, password);

        try {
            client.setDatabase(database);
            if (retentionPolicy != null && !retentionPolicy.isBlank()) {
                client.setRetentionPolicy(retentionPolicy);
            }
            // Reuse the configured InfluxDB v1 client.
        } finally {
            client.close();
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
~~~

`InfluxDBFactory.connect()` creates the connection to the server; the database and retention policy are selected after the client is created. This is an important difference from the v2 factory, where org/bucket are usually passed directly at initialization.

### 10.2. Database and Retention Policy

| Parameter | Meaning |
|---|---|
| URL | Address of InfluxDB 1.x, typically port 8086 |
| Username/password | Credentials of the InfluxDB 1.x user |
| Database | Target database for queries/writes |
| Retention policy | Policy inside the database; for example, `autogen` or `one_day_only` |

If `setRetentionPolicy()` is not called, the server may use the database's default retention policy. In applications requiring explicit retention control, set the policy explicitly and verify it exists.

### 10.3. Connecting Without Authentication

A lab InfluxDB 1.x server may have authentication disabled:

~~~java
InfluxDB client = InfluxDBFactory.connect("http://localhost:8086");
~~~

Only use this connection style when the server genuinely does not require authentication, typically an isolated local/lab environment. Do not disable authentication to fix 401 errors in production.

### 10.4. InfluxDB 1.x Does Not Have Native Organizations or Buckets

Do not pass org or bucket to the native v1 client. If a guide asks for those two values when the server is InfluxDB 1.x, it is likely using the v2 compatibility API rather than the native v1 API.

## 11. InfluxDB 1.8+ and the v2 Compatibility API

InfluxDB 1.8.0 introduced several v2-compatible API endpoints. This enables the v2 client to work with InfluxDB 1.8+ within the scope of supported endpoints.

When using the v2 Java client with the compatibility API:

- The URL still points to the InfluxDB 1.8+ server.
- `org` uses `-` per the compatibility convention.
- `bucket` represents the database and retention policy in the form `database/retention_policy`.
- The compatibility token is usually the string `username:password` converted to a char array.
- Querying Flux via `/api/v2/query` requires corresponding Flux configuration on InfluxDB 1.8+.

Example v2 client configuration:

~~~java
String username = requireEnv("INFLUX_USERNAME");
String password = requireEnv("INFLUX_PASSWORD");

char[] compatibilityToken =
    (username + ":" + password).toCharArray();

InfluxDBClient client = InfluxDBClientFactory.create(
    "http://localhost:8086",
    compatibilityToken,
    "-",
    "factory/autogen"
);
~~~

The v2 client also provides a dedicated factory for InfluxDB 1.8+ servers:

~~~java
InfluxDBClient client = InfluxDBClientFactory.createV1(
    "http://localhost:8086",
    username,
    password.toCharArray(),
    "factory",
    "autogen"
);
~~~

`createV1()` accepts database and retention policy explicitly without manually mapping them to org/bucket. For native v1 applications using only InfluxQL, `influxdb-java` is usually more direct and easier to understand. For applications migrating gradually to the v2 API, verify the exact compatibility endpoints, Flux enablement, authentication, and feature limitations of the running 1.8 server.

Do not use `username:password` as a token for standard InfluxDB 2.x/Cloud TSM. The v1.8+ compatibility token is a special case.

## 12. Initializing InfluxDB 3 Core with the v3 Java Client

InfluxDB 3 has its own client `influxdb3-java` and package `com.influxdb.v3.client`. The constructor accepts host URL, database token, and database.

### 12.1. Initializing with Credential Parameters

~~~java
import com.influxdb.v3.client.InfluxDBClient;

public final class InfluxV3Connection {

    public static void main(String[] args) {
        String host = requireEnv("INFLUX_URL");
        char[] token =
            requireEnv("INFLUX_DATABASE_TOKEN").toCharArray();
        String database = requireEnv("INFLUX_DATABASE");

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {
            System.out.println("InfluxDB 3 client initialized");
            // Reuse client for write/query operations.
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
~~~

Standard constructor:

~~~java
InfluxDBClient.getInstance(host, token, database);
~~~

| Parameter | Meaning |
|---|---|
| host | Host URL of the InfluxDB 3 instance |
| token | Database token with required permissions |
| database | Database used for writes and queries |

Do not pass organization or bucket into this constructor. That belongs to the v2 client model.

### 12.2. Maven Dependency and JDK

InfluxDB 3 Java client v1.11.0 requires JDK 17 or higher. Versions from v1.11.0 raise the minimum JDK to 17; projects on an older JDK cannot simply bump the dependency version while keeping the same runtime.

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

### 12.3. JVM Configuration for Apache Arrow

The v3 client uses Arrow Flight for queries. Current Java client documentation requires opening a JDK package for Arrow when running on Java 9+ with Arrow 16+:

~~~bash
java \
  --add-opens=java.base/java.nio=org.apache.arrow.memory.core,ALL-UNNAMED \
  -jar target/application.jar
~~~

If this JVM option is omitted, the application may encounter JDK/Arrow internal access errors at startup or when executing queries. Use the exact JVM options required by the client release documentation; do not add unnecessary `--add-opens` flags indiscriminately.

### 12.4. v3 Queries Use Arrow Flight/gRPC

The v3 Java client combines a write client with a Flight client to query SQL/InfluxQL. Therefore:

- The write path may succeed over HTTP while queries still fail if the Flight/gRPC route is blocked.
- Firewalls, proxies, or load balancers must allow the query protocol/port exposed by the InfluxDB 3 deployment.
- The base URL must match the InfluxDB 3 cluster host, not an InfluxDB 1.x/2.x port 8086 URL.

Do not conclude the token is invalid if writes succeed but Flight queries fail; check the network path and gRPC first.

## 13. Comparing the Three Initialization Patterns

| Aspect | InfluxDB 1.x native | InfluxDB 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Java package | `org.influxdb` | `com.influxdb.client` | `com.influxdb.v3.client` |
| Factory/constructor | `InfluxDBFactory.connect()` | `InfluxDBClientFactory.create()` | `InfluxDBClient.getInstance()` |
| URL/host | `http://host:8086` | `http(s)://host:8086` | `http(s)://host:8181` default |
| Auth | Username/password | API token | Database token |
| Primary namespace | Database | Organization + bucket | Database |
| Retention | Retention policy | Bucket retention | Database retention/config per product |
| Query interface | InfluxQL | Flux; some APIs/clients support InfluxQL | SQL or InfluxQL |
| Query transport | HTTP | HTTP API v2 | Arrow Flight/gRPC via v3 client |

A common mistake is using valid credentials with the wrong client family. For instance, an InfluxDB 2.x token does not turn a native v1 client into a v2 client; an InfluxDB 3 database is not a v2 bucket either.

## 14. Managing the Client Lifecycle

### 14.1. Do Not Create a Client per Point

The client holds HTTP connections, serializers, buffers, and internal resources. In long-running applications, create the client at the application/service scope and reuse it per connection configuration.

Avoid the following pattern inside an ingest loop:

~~~java
for (SensorReading reading : readings) {
    try (InfluxDBClient client =
             InfluxDBClientFactory.create(url, token, org, bucket)) {
        // Create and close a client for every reading: avoid this.
    }
}
~~~

This pattern repeatedly creates/closes HTTP resources, adds overhead, and can cause the system to open excessive unnecessary connections.

### 14.2. Close the Client at the Right Time

For short-lived programs, use try-with-resources:

~~~java
try (InfluxDBClient client =
         InfluxDBClientFactory.create(url, token, org, bucket)) {
    // Application work.
}
~~~

For Spring or long-running services:

- Create the client within the bean/application lifecycle.
- Inject the client into services that need it.
- Close the client when the application context stops.
- Do not create a separate client per request if using the same endpoint and credentials.

### 14.3. Do Not Confuse the Client with the Write API

In v2, `InfluxDBClient` is the root client; `makeWriteApi()` creates the asynchronous Write API while `getWriteApiBlocking()` returns the blocking Write API. In client 8.x, `getWriteApi()` is deprecated; use `makeWriteApi()` for new asynchronous flows. When using asynchronous `WriteApi`, flush/close `WriteApi` properly per library guidance before closing the client or terminating the process to avoid losing buffered data.

## 15. Credential Security and Network Configuration

### 15.1. Least Privilege

- Writers only need write permission on the target bucket/database.
- Readers only need read permission on the source bucket/database.
- Only administrative services need permissions to create buckets, organizations, or authorizations.
- Do not use root/admin credentials in routine ingestion applications.

### 15.2. TLS and Certificates

Production should use HTTPS/TLS. If the server uses an internal CA, install the CA chain into the appropriate trust store or configure TLS via the client version's API. Do not disable certificate verification to work around trust errors; fix the trust chain or hostname mismatch.

### 15.3. Rotating Tokens

When rotating tokens:

1. Create a new token with the same least-privilege scope.
2. Update the application's secret store/environment.
3. Restart/reload the application according to procedure.
4. Confirm the new connection succeeds.
5. Revoke the old token after all instances have switched over.

Do not print tokens to logs while debugging 401/403 errors. Log the token ID/secret reference if traceability is needed, never the plaintext secret.

## 16. Troubleshooting Initialization Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Connection refused / timeout | Wrong host/port, server not running, firewall | Check base URL, port, and health endpoint |
| 401 Unauthorized | Wrong token/password or revoked token | Check secret source, token type, and server version |
| 403 Forbidden | Valid credentials but insufficient permissions | Grant read/write on the right bucket/database |
| Bucket not found | Wrong bucket or bucket belongs to another organization | Check bucket name/ID and org |
| Database not found | Wrong v1/v3 database or database not created | Check database name on the right server |
| InfluxQL/Flux query fails on v1.8+ | Compatibility endpoint or Flux not enabled | Check v1.8 configuration and API endpoint |
| Java `NoSuchMethodError` | Runtime pulled multiple client/transitive versions | Inspect dependency tree and resolve version conflicts |
| Compile error on JDK 11 | Using v2 client 8.x or v3 1.11.x | Use JDK 17+ or a compatible client version |
| Arrow/`InaccessibleObjectException` | Missing required JVM `--add-opens` | Add JVM options per v3 client documentation |
| v3 writes succeed but queries fail | Flight/gRPC port or route is blocked | Check network, proxy, TLS, and Flight endpoint |
| TLS handshake failed | Untrusted CA, hostname mismatch, or protocol policy | Check certificate chain and host |
| Connects successfully but writes to wrong place | Wrong default org/bucket/database | Compare initialization parameters with actual bucket/database |

### 16.1. Distinguishing URL Errors from Authorization Errors

Do not rotate tokens when the real issue is an incorrect URL. Diagnose in order:

1. Resolve hostname and establish a TCP connection to the right port.
2. Verify the TLS handshake if using HTTPS.
3. Check the server version/API family.
4. Verify credentials are sent in the right format/type.
5. Verify permissions and namespace (org/bucket/database).

## 17. Hands-On Exercise: Choosing and Initializing the Right Client Generation

### Step 1 — Identify the Server

Record the server version, URL, product, and namespace:

~~~text
Server: InfluxDB OSS 2.x
URL: http://localhost:8086
Organization: factory-ops
Bucket: factory-raw
Token: read/write token for factory-raw
~~~

### Step 2 — Add the v2 Dependency

Add `com.influxdb:influxdb-client-java:8.0.0` to the Maven/Gradle project and confirm the project uses JDK 17+.

### Step 3 — Initialize the Client

~~~java
InfluxDBClient client = InfluxDBClientFactory.create(
    requireEnv("INFLUX_URL"),
    requireEnv("INFLUX_TOKEN").toCharArray(),
    requireEnv("INFLUX_ORG"),
    requireEnv("INFLUX_BUCKET")
);
~~~

Confirm values come from the right deployment; do not print the token to the console.

### Step 4 — Try Switching Configuration by Generation

If switching the lab to native InfluxDB 1.x:

- Change the artifact to `org.influxdb:influxdb-java`.
- Use URL + username/password.
- Select database and retention policy.

If switching the lab to InfluxDB 3 Core:

- Change the artifact to `com.influxdb:influxdb3-java`.
- Use host + database token + database.
- Configure Arrow Flight JVM flags per the release.

### Step 5 — Verify Lifecycle

- Client is created once at the application scope.
- Secrets are not stored in source control.
- Token has properly scoped permissions.
- Client closes when the application stops.
- If using async writes, `WriteApi` is flushed/closed properly.

## 18. Self-Assessment Questions

1. What default parameters does the InfluxDB 2.x Java client need at initialization?  
   **Answer:** URL, API token, organization, and bucket.

2. Does organization replace bucket?  
   **Answer:** No. Organization is the administrative scope; bucket is where data and retention are stored.

3. Does the native InfluxDB 1.x Java client use tokens and organizations?  
   **Answer:** No. It uses URL, username/password, database, and retention policy.

4. Does the InfluxDB 3 Java client require a database or a bucket?  
   **Answer:** A database along with host URL and database token.

5. Can the InfluxDB 2.x client be used with InfluxDB 1.8+?  
   **Answer:** Yes, within the supported v2 compatibility API; compatibility organization/bucket and endpoints must be configured properly.

6. Why should you not create a client per point?  
   **Answer:** It incurs overhead from creating/closing HTTP resources and connections; reuse the client across the application lifecycle.

7. How do 401 and 403 differ?  
   **Answer:** 401 usually means invalid credentials; 403 usually means authenticated but lacking permissions.

8. Why might InfluxDB 3 writes succeed while queries fail?  
   **Answer:** Queries use Arrow Flight/gRPC; the network/proxy may allow HTTP writes while blocking Flight.

9. What minimum JDK do v2 client 8.0.0 and v3 1.11.0 require?  
   **Answer:** JDK 17.

10. Should tokens be embedded in URLs or committed to Git?  
    **Answer:** No. Use a secret manager or environment injection and restrict token permissions.

## 19. Pre-Deployment Checklist

- [ ] Identified the exact server product and major version.
- [ ] Selected the right Java client artifact/package.
- [ ] JDK is compatible with the client version.
- [ ] URL is the base URL with proper scheme/host/port, without manually appended API paths.
- [ ] Identified the right database or bucket per server version.
- [ ] Identified the organization if using InfluxDB 2.x.
- [ ] Token/username/password matches the authentication type.
- [ ] Credentials hold least-privilege permissions on the right namespace.
- [ ] Tokens come from secret store/environment, not hard-coded.
- [ ] TLS certificates are properly verified.
- [ ] InfluxDB 3 query path has a network route for Arrow Flight/gRPC.
- [ ] Client is reused across the application lifecycle.
- [ ] Client and `WriteApi` are properly closed/flushed on shutdown.
- [ ] Checked 401/403, URL, and namespace errors separately.
- [ ] Pinned dependency versions and checked for dependency conflicts.

## 20. Official References

1. [InfluxDB 2 Java client library — product documentation](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/).
2. [InfluxDB 2 Java client — official repository and factory examples](https://github.com/influxdata/influxdb-client-java).
3. [InfluxDB 2 Java client — release notes and JDK compatibility](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md).
4. [InfluxDB 1 Java client — official repository and native connection example](https://github.com/influxdata/influxdb-java).
5. [InfluxDB 1 Java client 2.25 release](https://github.com/influxdata/influxdb-java/releases/tag/influxdb-java-2.25).
6. [InfluxDB 1.8+ API compatibility and client libraries](https://docs.influxdata.com/influxdb/v1/tools/api_client_libraries/).
7. [InfluxDB 2 API — token authentication and endpoints](https://docs.influxdata.com/influxdb/v2/api-guide/).
8. [InfluxDB 2 Java client API — WriteApiBlocking](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html).
9. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
10. [InfluxDB 3 Java client — release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/).
11. [InfluxDB 3 Java client — source and Java runtime requirements](https://github.com/InfluxCommunity/influxdb3-java).

**Key takeaway:** Choose the client according to the server version before filling in credentials. InfluxDB 1.x uses URL + username/password + database/retention policy; InfluxDB 2.x uses URL + token + organization + bucket; InfluxDB 3.x uses host + database token + database. Keep these models separate, use least-privilege tokens, and manage the client across the application lifecycle to prevent authentication errors, writing to the wrong namespace, and secret leaks.
