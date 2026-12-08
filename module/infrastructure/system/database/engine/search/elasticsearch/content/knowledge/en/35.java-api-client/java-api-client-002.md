# Configuring Transport, HTTPS, CA, API Key, and Connection Lifecycle

The Elasticsearch Java API Client provides typed Java APIs for applications to send requests and read responses from Elasticsearch. The client requires a transport layer to perform HTTP communication, JSON conversion, and connection management. In production environments, the transport must also be configured with HTTPS, trust the Certificate Authority (CA), send an API key, set appropriate timeouts, and be closed properly when the application stops.

Connection design directly affects security and stability. An application should reuse a client throughout the process lifecycle, verify the server's certificate, retrieve credentials from a secret manager, and scope API key permissions. Do not create a new client for every request or disable TLS verification to bypass certificate errors.

## 1. Java API Client and Transport Architecture

The Java API Client consists of three main layers:

| Component | Responsibility |
|---|---|
| `ElasticsearchClient` | High-level API providing typed requests/responses such as search, index, bulk, and cluster info |
| `ElasticsearchTransport` | Connects the high-level API with the HTTP client, serializes requests, and deserializes responses |
| Low-level REST client | Manages HTTP connections, connection pooling, TLS, headers, timeouts, and sends requests to Elasticsearch |

Request flow:

```mermaid
flowchart TD
    A[Java Application] --> B[ElasticsearchClient]
    B --> C[ElasticsearchTransport]
    C --> D[Low-level REST client]
    D --> E[HTTPS + CA verification + API key]
    E --> F[Elasticsearch HTTP endpoint]
    F --> G[JSON Response]
    G --> D
    D --> C
    C --> B
    B --> A
```

In the examples of this lesson, the transport uses `RestClientTransport` combined with the low-level `RestClient`. This is an HTTP transport for the REST API. It is not the internal transport protocol between Elasticsearch nodes on default port `9300`. Java applications typically connect to the HTTP endpoint, which defaults to `9200`.

With newer client versions that include the low-level REST 5 client option, use the exact transport adapter provided by that library version. The `RestClientTransport` examples below apply to the Java API Client line integrated with the classic `elasticsearch-rest-client`; do not mix packages or dependencies of the two low-level client types in the same configuration.

## 2. Selecting Versions and Declaring Dependencies

Use a Java API Client with the same major version as the Elasticsearch server and check the compatibility matrix for the specific version. Keep the `elasticsearch-java` and low-level REST client versions synchronized to avoid API or HTTP dependency mismatches.

Maven example:

```xml
<properties>
    <elasticsearch.version>8.17.4</elasticsearch.version>
    <jackson.version>2.17.2</jackson.version>
</properties>

<dependencies>
    <dependency>
        <groupId>co.elastic.clients</groupId>
        <artifactId>elasticsearch-java</artifactId>
        <version>${elasticsearch.version}</version>
    </dependency>

    <dependency>
        <groupId>org.elasticsearch.client</groupId>
        <artifactId>elasticsearch-rest-client</artifactId>
        <version>${elasticsearch.version}</version>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>${jackson.version}</version>
    </dependency>
</dependencies>
```

`8.17.4` is only an illustrative version. When deploying, replace it with a Java API Client/REST client version compatible with your cluster and manage the Jackson version through your project's dependency management. If the application already uses another JSON-P mapper, you can configure that mapper instead of Jackson.

## 3. Basic HTTP Connection

In an isolated development environment, you can connect to an HTTP endpoint without TLS enabled:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

RestClient restClient = RestClient.builder(
    new HttpHost("localhost", 9200, "http")
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

ElasticsearchClient client = new ElasticsearchClient(transport);
```

Do not use unencrypted HTTP for production traffic traversing untrusted networks. When Elasticsearch has default security enabled or is deployed to production standards, use HTTPS and verify the CA.

Verify the connection using the `info()` API:

```java
var info = client.info();
System.out.println("Cluster: " + info.clusterName());
System.out.println("Version: " + info.version().number());
```

If the call returns cluster information, the application has connected and authenticated successfully against this endpoint. This is a simple smoke test; you still need to verify permissions on the indices the application actually uses.

## 4. HTTPS and CA Certificate

When Elasticsearch uses HTTPS, the server presents a certificate during the TLS handshake. The Java client must trust the CA that signed that certificate and verify whether the endpoint's hostname matches the Subject Alternative Name (SAN) in the certificate.

In self-managed environments, Elasticsearch typically provides its own CA certificate, such as `http_ca.crt`. Applications should obtain the CA certificate from a trusted distribution channel and add it to the trust configuration. Do not blindly trust a certificate downloaded from an untrusted endpoint without verifying its fingerprint or issuing source.

### Creating an SSLContext from a CA certificate

The example below uses `CertificateFactory` to read an X.509 CA, create an in-memory trust store, and build an `SSLContext`:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import javax.net.ssl.SSLContext;
import org.apache.http.ssl.SSLContexts;

Path caPath = Path.of("/etc/app/certs/http_ca.crt");

CertificateFactory certificateFactory = CertificateFactory.getInstance("X.509");
Certificate caCertificate;
try (InputStream input = Files.newInputStream(caPath)) {
    caCertificate = certificateFactory.generateCertificate(input);
}

KeyStore trustStore = KeyStore.getInstance("pkcs12");
trustStore.load(null, null);
trustStore.setCertificateEntry("elasticsearch-http-ca", caCertificate);

SSLContext sslContext = SSLContexts.custom()
    .loadTrustMaterial(trustStore, null)
    .build();
```

This is a trust store containing only the specified CA. If the application must access multiple HTTPS services with different CAs, combine trust stores appropriately instead of accidentally dropping CAs the application needs. A CA file is not a private key and does not need to be kept secret like an API key, but its integrity and provenance must be protected.

### Creating a REST client using HTTPS

After obtaining the `SSLContext`, configure the endpoint with the `https` scheme:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder.setSSLContext(sslContext)
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

ElasticsearchClient client = new ElasticsearchClient(transport);
```

The REST client keeps its default hostname verification mechanism. The hostname in `HttpHost` must match a SAN in the certificate. Do not add `NoopHostnameVerifier`, disable certificate validation, or use a trust-all strategy in production.

If the certificate is signed by a public CA already present in the JVM's default trust store, creating a custom `SSLContext` may not be necessary. Even so, the application must still use `https` and preserve hostname verification.

## 5. Connecting to Multiple Nodes or Through a Load Balancer

The REST client can accept multiple HTTP endpoints to select another node when one endpoint is unavailable:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-data-01.internal", 9200, "https"),
    new HttpHost("es-data-02.internal", 9200, "https"),
    new HttpHost("es-data-03.internal", 9200, "https")
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder.setSSLContext(sslContext)
).build();
```

The endpoints must have certificates matching their respective hostnames and be reachable from the application's runtime. If the infrastructure provides a stable HTTPS load balancer, the application can connect to that endpoint instead of listing individual nodes. When using a load balancer, health checks, timeouts, and TLS termination/upstream TLS must be configured appropriately for Elasticsearch.

Do not use the `9300` transport address in `HttpHost` for the Java REST client. Do not include internal node addresses that the application cannot route to in the endpoint list.

## 6. API Key Authentication

For service-to-service communication, an API key is usually preferable to sharing user passwords. Create an API key on Elasticsearch using an account with credential management privileges:

```http
POST _security/api_key
{
  "name": "orders-service",
  "expiration": "30d",
  "role_descriptors": {
    "orders-reader": {
      "cluster": [],
      "indices": [
        {
          "names": ["orders-*"],
          "privileges": ["read", "view_index_metadata"]
        }
      ]
    }
  }
}
```

The key creation response contains an `encoded` field. Store this value immediately in a secret manager; do not put it in source code, `application.yml`, Git, logs, or command-line arguments. An API key only holds effective permissions within the intersection of the creating user's privileges and the declared role descriptors; create keys from a least-privilege identity.

### Sending the API key in the Authorization header

With the low-level `RestClient`, you can configure default headers:

```java
import org.apache.http.Header;
import org.apache.http.message.BasicHeader;

String encodedApiKey = secretProvider.get("ELASTICSEARCH_API_KEY");

Header[] defaultHeaders = new Header[] {
    new BasicHeader("Authorization", "ApiKey " + encodedApiKey)
};

RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setDefaultHeaders(defaultHeaders)
 .setHttpClientConfigCallback(httpClientBuilder ->
     httpClientBuilder.setSSLContext(sslContext)
 )
 .build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);
ElasticsearchClient client = new ElasticsearchClient(transport);
```

`encodedApiKey` is the `encoded` value returned by the create API key endpoint, not the `id` or raw `api_key` alone. The header must have the `ApiKey` prefix followed by a space. Do not log the header value in interceptors or HTTP wire logging.

If the application uses Basic authentication, you can configure a credentials provider in the HTTP client, but you should not embed usernames/passwords in source code. For production applications, per-service API keys are typically easier to scope, rotate, and revoke.

## 7. Managing CA, API Keys, and Rotation

CA certificates and API keys have different lifecycles:

| Component | Is it a secret? | When it changes | What the application needs to do |
|---|---|---|---|
| CA certificate | Not a private secret, but integrity must be protected | When the CA is replaced or the trust chain changes | Update trust store, verify chain and hostname |
| Server certificate | Contains public key; private key stays on server | Upon expiration or rotation | Usually no client change needed if the trusted CA remains and SANs are valid |
| API key | Yes, it is an authentication credential | Upon rotation, expiration, or revocation | Load new key into secret manager and initialize/update client header |
| Client private key (if mTLS) | Yes | Upon certificate rotation or revocation | Update key/certificate and appropriate `SSLContext` |

The API key rotation process should follow this order:

1. Create a new API key with appropriate permissions and expiration.
2. Store the new key in the secret manager.
3. Update the application to use the new key; if headers are built at client initialization, replace the client or use a designed credential reload mechanism.
4. Call an API to verify identity and a representative business operation.
5. Confirm all instances are using the new key.
6. Invalidate the old key after the transition succeeds.

When a CA is about to be replaced, you can deploy a trust store containing both the old CA and the new CA before the server switches certificates to the new CA. Only after all endpoints use the new certificate and clients verify it successfully should you remove the old CA from the trust store. This transitional approach avoids a period where clients fail to trust the server.

## 8. Timeouts, Connection Pool, and HTTP Client Configuration

The REST client manages a connection pool and reuses connections. Set timeouts according to workload characteristics rather than letting requests wait indefinitely. With the classic low-level REST client, you can configure timeouts and the pool as follows:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setRequestConfigCallback(requestConfigBuilder ->
    requestConfigBuilder
        .setConnectTimeout(5_000)
        .setConnectionRequestTimeout(5_000)
        .setSocketTimeout(60_000)
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder
        .setSSLContext(sslContext)
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(50)
).build();
```

Meaning of the parameters:

| Parameter | Meaning | How to choose |
|---|---|---|
| Connect timeout | Maximum time to open a connection to the endpoint | Keep short to detect unreachable endpoints quickly |
| Connection request timeout | Time waiting to acquire a connection from the pool | Monitor if the pool saturates or concurrency is too high |
| Socket timeout | Time waiting for response data on the socket | Choose based on latency and request type; bulk/reports may need longer than regular search |
| Max connections | Maximum number of connections in the pool | Balance against concurrency, number of endpoints, and server limits |

Timeouts are not all the same: connect timeout governs socket establishment, connection request timeout governs waiting on the pool, and socket timeout governs waiting for the response. Increasing all timeouts to very large values can mask bottlenecks and hold application threads for long periods.

Do not size the pool overly large without measuring. Too many concurrent connections can increase pressure on Elasticsearch, proxies, and the operating system. Monitor pool utilization, request latency, thread pool rejections, and open connection counts to tune.

## 9. Calling APIs with the Java Client

After initializing `ElasticsearchClient`, use the typed API to call Elasticsearch. Example fetching cluster information:

```java
var info = client.info();
System.out.println(info.clusterName());
System.out.println(info.version().number());
```

Example searching documents:

```java
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

SearchResponse<OrderDocument> response = client.search(s -> s
        .index("orders")
        .size(20)
        .query(q -> q
            .term(t -> t
                .field("status")
                .value("PAID")
            )
        ),
    OrderDocument.class
);

for (Hit<OrderDocument> hit : response.hits().hits()) {
    OrderDocument order = hit.source();
    System.out.println(hit.id() + " -> " + order);
}
```

`OrderDocument` is a POJO/record defined by the application and must be compatible with the document structure in the index. If the API returns an authentication error, check credentials; if it returns an authorization error, check role descriptors and index privileges. `client.info()` succeeding does not prove the key has search permission on `orders`.

## 10. Exception Handling and Retries

Synchronous calls can typically throw `IOException` on I/O/transport errors and `ElasticsearchException` when the server returns an error decoded by the client. Distinguish connection errors, TLS errors, HTTP errors, and business errors:

```java
try {
    var info = client.info();
    System.out.println(info.clusterName());
} catch (IOException e) {
    // DNS, TCP, TLS, timeout, or I/O error
    logger.error("Cannot communicate with Elasticsearch", e);
} catch (co.elastic.clients.elasticsearch._types.ElasticsearchException e) {
    // Elasticsearch returned an HTTP/API error, e.g., 401, 403, or 4xx/5xx
    logger.error("Elasticsearch API request failed", e);
}
```

Do not retry all errors the same way:

- `401`: stop retrying bad credentials; check the API key/secret and rotation.
- `403`: retrying will not help if permissions have not changed; fix roles/privileges.
- `400`: usually an invalid request/mapping/query; fix the payload.
- `429`: can be retried within limits using exponential backoff and jitter, while reducing concurrency/backpressure.
- `502`, `503`, `504`, or transient connection errors: consider bounded retries if the operation is safe and the request deadline remains sufficient.
- Timeouts on write operations: do not assume the request was not executed; check idempotency or read state before resending.

For write operations, use stable document IDs or an idempotency strategy where appropriate to reduce the risk of creating duplicate documents when the client misses a response that the server already processed. Do not retry infinitely, as that can amplify an outage.

## 11. Connection Lifecycle and Closing Resources

`RestClient` owns the connection pool, sockets, and underlying HTTP resources. `RestClientTransport` wraps the low-level client for use by the Java API Client. When the application stops, close the transport once to release both transport and low-level client resources.

Standalone program example:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setDefaultHeaders(defaultHeaders)
 .setHttpClientConfigCallback(httpClientBuilder ->
     httpClientBuilder.setSSLContext(sslContext)
 )
 .build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

try {
    ElasticsearchClient client = new ElasticsearchClient(transport);
    var info = client.info();
    System.out.println(info.clusterName());
} finally {
    transport.close();
}
```

Do not create and close the client per web request. For a server application, initialize a shared client for the entire process or application context, then close it on application shutdown. Do not close the transport while requests or async operations are still using it.

### Using in Spring Boot

In Spring, you can register the transport as a singleton bean and let Spring invoke `close()` when the context stops:

```java
@Configuration
public class ElasticsearchClientConfiguration {

    @Bean(destroyMethod = "close")
    ElasticsearchTransport elasticsearchTransport() throws Exception {
        RestClient restClient = RestClient.builder(
            new HttpHost("es-prod.internal", 9200, "https")
        ).setDefaultHeaders(loadApiKeyHeader())
         .setHttpClientConfigCallback(httpClientBuilder ->
             httpClientBuilder.setSSLContext(loadSslContext())
         )
         .build();

        return new RestClientTransport(
            restClient,
            new JacksonJsonpMapper()
        );
    }

    @Bean
    ElasticsearchClient elasticsearchClient(ElasticsearchTransport transport) {
        return new ElasticsearchClient(transport);
    }
}
```

`loadApiKeyHeader()` and `loadSslContext()` represent configuration components that read secrets/CA from protected sources. Do not hardcode real values into the class. Only one bean should own the transport lifecycle; do not register another bean that also closes the low-level client if that would close resources twice.

### Async client

If using `ElasticsearchAsyncClient`, the async client shares the same transport and connection pool:

```java
ElasticsearchAsyncClient asyncClient = new ElasticsearchAsyncClient(transport);

var future = asyncClient.search(s -> s
        .index("orders")
        .query(q -> q.matchAll(m -> m)),
    OrderDocument.class
);

future.whenComplete((response, error) -> {
    if (error != null) {
        logger.error("Async Elasticsearch search failed", error);
    } else {
        logger.info("Found {} orders", response.hits().total().value());
    }
});
```

Do not close the transport before futures that depend on it complete. Manage timeouts, cancellation, and backpressure of async workloads just like other asynchronous resources in the application.

## 12. Diagnosing Common Connection Errors

| Symptom | Common cause | What to check |
|---|---|---|
| `Connection refused` | Wrong port, service not listening, or firewall reject | Check host/port and HTTP listener |
| `Connect timed out` | Route/firewall/security group issue or unresponsive endpoint | Check DNS and TCP from the application's runtime environment |
| `PKIX path building failed` | JVM does not trust the CA chain | Load the correct CA into `SSLContext`/trust store |
| Hostname verification failed | Certificate SAN does not match hostname | Use a valid DNS name or reissue a certificate with matching SANs |
| TLS handshake failure | Incompatible protocol, cipher, CA, or mTLS | Check server/client TLS config and certificate chain |
| HTTP `401` | Missing or invalid API key/credentials | Check `Authorization` header, key validity, and secret injection |
| HTTP `403` | Identity lacks required privileges | Check role descriptors and index/API permissions |
| HTTP `429` | Server overloaded or request concurrency too high | Reduce concurrency, backoff, and monitor thread pools |
| HTTP `502/503/504` | Proxy/upstream or node not ready | Check load balancer, upstream health, and timeouts |
| Long wait on connection pool | Pool lacks connections or requests hold connections too long | Check timeouts, concurrency, and pool metrics |

An independent verification sequence can be run from the application's host/container:

```bash
# Check TCP
nc -vz es-prod.internal 9200

# Check HTTPS with CA
curl --cacert /etc/app/certs/http_ca.crt \
  --connect-timeout 5 https://es-prod.internal:9200/

# Check API key and identity (retrieve key from secret manager)
curl --cacert /etc/app/certs/http_ca.crt \
  -H "Authorization: ApiKey $ES_API_KEY" \
  https://es-prod.internal:9200/_security/_authenticate
```

A `401` response on the first check can be normal if no credentials were sent; it proves the HTTPS endpoint answered. The final check must return a valid identity to confirm the API key.

## 13. Production Deployment Checklist

- [ ] Select a Java API Client with the same major version and verify compatibility with the Elasticsearch server.
- [ ] Declare the correct Java API Client, low-level REST client, and JSON mapper dependencies.
- [ ] Use an HTTPS endpoint and the correct HTTP port; do not confuse it with transport port `9300`.
- [ ] Load the CA certificate from a trusted source and keep default hostname verification enabled.
- [ ] Do not use trust-all, `NoopHostnameVerifier`, or `--insecure` in production.
- [ ] Create a dedicated API key for the service with least-privilege index/cluster permissions.
- [ ] Store the API key in a secret manager; do not hardcode or log the `Authorization` header.
- [ ] Configure the endpoint list or load balancer to match the topology.
- [ ] Set connect, connection-request, and socket timeouts according to the workload.
- [ ] Configure the connection pool based on concurrency and measured metrics.
- [ ] Reuse a singleton client/transport across the application lifetime.
- [ ] Close the transport on application shutdown and wait for async operations to complete.
- [ ] Have a rotation process for API keys and CAs/certificates, and re-verify after rotation.
- [ ] Classify 401, 403, 429, timeout, and 5xx errors to retry appropriately.

The Java API Client operates reliably when transport, HTTPS, CA, credentials, and connection pools are configured as part of the application lifecycle. Verify certificates and hostnames, use least-privilege API keys, reuse a shared client, and close the transport when the process stops. This organization helps applications protect credentials, avoid resource leaks, and handle connection errors in a controlled manner.
