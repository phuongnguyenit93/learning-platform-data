# Spring Boot Configuration, Certificates, Authentication, and Runtime Environments

Spring Data Elasticsearch helps Spring applications work with Elasticsearch through repositories, entity mapping, and `ElasticsearchOperations`. In real-world environments, applications also need to configure cluster addresses, timeouts, TLS certificates, authentication details, and different values across local, test, staging, and production.

A solid connection configuration must ensure the application connects to the right cluster, verifies the server's identity, transmits credentials securely, and holds just enough permissions for the required operations. Runtime configuration must also support multiple nodes, observe connection errors, and close resources properly according to the application lifecycle.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module guides indexing, full-text search, and document data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search; while practicing shard administration, query optimization, security, backups, and connecting via Java or Spring Data Elasticsearch. Within the **Spring Data Elasticsearch** chapter, this lesson focuses on Spring Boot configuration, TLS certificates, authentication, and runtime environment management.

## 1. Connection components in Spring Boot

When adding Spring Data Elasticsearch to a Spring Boot application, the components typically involved include:

- **Spring Data Elasticsearch:** provides entity mapping, repositories, and `ElasticsearchOperations`.
- **Elasticsearch Java API Client:** sends requests to Elasticsearch and maps requests/responses.
- **Spring Boot auto-configuration:** creates connection beans based on dependencies and configuration in application properties.
- **Elasticsearch cluster:** receives requests over HTTP(S), authenticates, and enforces access permissions.

Main dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
</dependency>
~~~

When a project uses the Spring Boot parent or BOM, let dependency management choose compatible versions of Spring Data Elasticsearch and Elasticsearch Java API Client. Avoid independently upgrading a client library or Spring Data to a version different from the set managed by Spring Boot without checking the compatibility matrix.

Spring Boot can automatically configure the required beans when matching dependencies are found. Therefore, a typical application only needs to declare properties and inject a repository or `ElasticsearchOperations`. Create manual client configurations only when special connection behavior not covered by auto-configuration is required.

## 2. Configuring cluster addresses and timeouts

Spring Boot uses the **spring.elasticsearch** property group to configure connections.

Example `application.yml` for a local environment:

~~~yaml
spring:
  elasticsearch:
    uris: http://localhost:9200
    connection-timeout: 2s
    socket-timeout: 30s
~~~

For a production cluster using HTTPS and multiple nodes:

~~~yaml
spring:
  elasticsearch:
    uris: https://es-node-1.example.net:9200,https://es-node-2.example.net:9200,https://es-node-3.example.net:9200
    connection-timeout: 3s
    socket-timeout: 45s
~~~

Important properties:

| Property | Meaning | How to choose |
|---|---|---|
| spring.elasticsearch.uris | List of cluster endpoints | Use hostnames and HTTPS when running in production |
| spring.elasticsearch.connection-timeout | Maximum time to establish a connection | Choose based on network latency and initialization requirements |
| spring.elasticsearch.socket-timeout | Time waiting for data on the socket | Choose based on workload and valid query execution time |
| spring.elasticsearch.username | Username for Basic Authentication | Configure only when the cluster uses Basic Auth |
| spring.elasticsearch.password | Corresponding password | Retrieve from runtime secrets |
| spring.elasticsearch.path-prefix | Endpoint prefix when passing through a proxy with a path prefix | Set only when the infrastructure actually requires it |

A URI list allows the client to connect to multiple nodes. This gives the application fallback options when an endpoint is unavailable. However, all URIs must belong to the same cluster and have valid certificates for the hostnames used by the client.

Connection timeout and socket timeout have different meanings. Connection timeout limits the time spent establishing a connection; socket timeout limits the time waiting for data during communication. A socket timeout that is too low can abort valid requests; one that is too high can leave threads waiting too long when the cluster encounters issues. Measure against actual workloads and combine with application-level timeouts.

Do not increase timeouts to mask an overloaded cluster. When timeouts occur, inspect latency, thread pools, shard counts, networking, and cluster capacity.

## 3. Managing configuration by environment

Do not use the same endpoints and credentials across local, test, and production. Spring Profiles allow separating configuration by environment.

Example shared configuration in `application.yml`:

~~~yaml
spring:
  application:
    name: catalog-service
  profiles:
    active: ${SPRING_PROFILES_ACTIVE:local}
~~~

Local configuration in `application-local.yml`:

~~~yaml
spring:
  elasticsearch:
    uris: http://localhost:9200
    connection-timeout: 2s
    socket-timeout: 30s
~~~

Production configuration in `application-prod.yml`:

~~~yaml
spring:
  elasticsearch:
    uris: ${ELASTICSEARCH_URIS}
    username: ${ELASTICSEARCH_USERNAME}
    password: ${ELASTICSEARCH_PASSWORD}
    connection-timeout: 3s
    socket-timeout: 45s
~~~

Activate a profile via environment variable:

~~~bash
SPRING_PROFILES_ACTIVE=prod
~~~

Endpoints and credentials are supplied when the application runs. Do not commit passwords, API keys, private keys, or truststore passwords to Git. Do not write credentials to logs when printing the entire `Environment` or configuration objects.

With Docker or Kubernetes, supply secrets via secret mounts or managed environment variables. Restrict secret read permissions to the right workloads and rotate credentials according to operational policies.

Default placeholders can be used for non-sensitive values such as timeouts or local endpoints. Do not put a default password in configuration files, even if intended only for local environments.

## 4. TLS and server certificates

When a cluster enables HTTPS, the client needs to verify the TLS certificate presented by Elasticsearch. Typically, administrators provide the CA certificate that signed the cluster's HTTP certificate. The application needs to trust that CA to verify the certificate chain.

Basic TLS flow:

~~~mermaid
sequenceDiagram
    participant App as Spring Boot
    participant ES as Elasticsearch
    App->>ES: TLS ClientHello
    ES-->>App: Server certificate + certificate chain
    App->>App: Verify CA, validity and hostname
    App->>ES: HTTPS request + authentication
    ES-->>App: HTTPS response
~~~

Three factors must be verified:

- **Trust chain:** the certificate is signed by a CA trusted by the application.
- **Hostname verification:** the hostname in the URI matches the certificate's Subject Alternative Name (SAN).
- **Validity:** the certificate is currently valid and has not been revoked according to organizational policy.

Do not disable hostname verification or use a trust-all `SSLContext` to resolve certificate errors. Those approaches defeat server identity verification and create the risk of connecting to the wrong endpoint.

### Creating a truststore from a CA certificate

If the organization provides a PEM-format CA certificate, the CA can be imported into a PKCS#12 truststore:

~~~bash
keytool -importcert \
  -alias elasticsearch-http-ca \
  -file http_ca.crt \
  -keystore es-truststore.p12 \
  -storetype PKCS12
~~~

The command prompts for trust confirmation and may ask for a truststore password. Only import CAs from a trusted source verified through administrative channels.

There are two common ways for an application to use the CA:

1. Use a dedicated truststore and create an `SSLContext` scoped to the Elasticsearch connection.
2. Configure a JVM-wide truststore using system properties if deployment policy prefers sharing a truststore across the entire JVM.

A dedicated truststore scopes trust specifically to the Elasticsearch connection. A JVM-wide truststore affects other TLS connections in the same process, so consider carefully when the application calls multiple services.

## 5. Using Spring Boot SSL Bundles

Spring Boot supports SSL Bundles to package truststore, keystore, and `SSLContext` configurations by name. This feature is available in Spring Boot versions that support SSL Bundles; check the documentation for your project's version before applying it.

Example truststore declaration:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        elasticsearch:
          truststore:
            location: file:/run/secrets/es-truststore.p12
            password: ${ELASTICSEARCH_TRUSTSTORE_PASSWORD}
            type: PKCS12
~~~

The bundle named `elasticsearch` contains the CA used to verify the server certificate. The application can obtain an `SSLContext` from `SslBundles` and attach it to Elasticsearch's HTTP client via `RestClientBuilderCustomizer`.

Example:

~~~java
import javax.net.ssl.SSLContext;

import org.springframework.boot.autoconfigure.elasticsearch.RestClientBuilderCustomizer;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ElasticsearchTlsConfiguration {

    @Bean
    RestClientBuilderCustomizer elasticsearchTlsCustomizer(
            SslBundles sslBundles) {

        SSLContext sslContext = sslBundles
            .getBundle("elasticsearch")
            .createSslContext();

        return builder -> builder.setHttpClientConfigCallback(
            httpClientBuilder ->
                httpClientBuilder.setSSLContext(sslContext)
        );
    }
}
~~~

`RestClientBuilderCustomizer` allows customizing the low-level REST client auto-configured by Spring Boot. This configuration keeps Elasticsearch client and repository creation within Spring Boot's auto-configuration mechanism while adding the `SSLContext` for HTTPS connections.

If the Spring Boot or Spring Data version in use provides a different SSL configuration mechanism, use the corresponding API for that version. Avoid creating an independent client while the application still uses the auto-configured client, as that easily leads to two different sets of timeouts, credentials, and connection pools.

## 6. Mutual TLS with a client certificate

Some environments require mutual TLS (mTLS): the server verifies the client's certificate in addition to the client verifying the server's certificate.

In that case, the SSL Bundle needs both a truststore and a keystore:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        elasticsearch:
          truststore:
            location: file:/run/secrets/es-truststore.p12
            password: ${ELASTICSEARCH_TRUSTSTORE_PASSWORD}
            type: PKCS12
          keystore:
            location: file:/run/secrets/es-client.p12
            password: ${ELASTICSEARCH_KEYSTORE_PASSWORD}
            key-password: ${ELASTICSEARCH_PRIVATE_KEY_PASSWORD}
            type: PKCS12
~~~

- **Truststore** contains the CA or certificate used to verify the Elasticsearch HTTP endpoint.
- **Keystore** contains the client certificate and private key used by the application during the TLS handshake.
- **Private key password** can be declared separately via `key-password` if it differs from the keystore password; both must be protected as secrets.

The `SSLContext` created from the bundle can use both trust material and key material. The Elasticsearch side must also be configured to require or accept the appropriate client certificate. The client certificate must be mapped to an identity and role according to the cluster's security configuration.

mTLS authenticates identity at the TLS layer. It does not automatically grant read or write permissions on indices. After the handshake, Elasticsearch must still enforce authorization based on the configured user, API key, or security identity mechanism.

Do not share a broadly privileged client certificate across multiple applications if separate identities can be issued. When a certificate expires or is compromised, a process for replacement, revocation, and redeployment must be in place.

## 7. Basic Authentication

Elasticsearch supports Basic Authentication via username and password when security is enabled. Spring Boot can configure this directly:

~~~yaml
spring:
  elasticsearch:
    uris: ${ELASTICSEARCH_URIS}
    username: ${ELASTICSEARCH_USERNAME}
    password: ${ELASTICSEARCH_PASSWORD}
~~~

Use a dedicated service account for the application. Do not use `elastic` or a superuser account in business application runtimes.

Roles should grant permissions per index and operation. Example role for a catalog application reading and writing on the `products-*` index group:

~~~json
PUT /_security/role/catalog-app
{
  "indices": [
    {
      "names": [
        "products-*"
      ],
      "privileges": [
        "read",
        "write",
        "create_index",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

Privileges must be adjusted to the actual behavior of the application. If the application only searches, grant `read` and the necessary metadata privileges. If the application creates indices or updates mappings itself, add the corresponding privileges; do not grant `manage` or broad cluster privileges just to avoid permission errors.

Separate migration/schema management accounts from runtime accounts whenever possible. An application serving daily traffic usually does not need permissions to delete indices, manage users, or modify cluster settings.

## 8. Authentication with API keys

API keys are suitable when you want to issue dedicated credentials to an application or workload that can be revoked independently of user/password accounts.

When using an API key, the client sends the header:

~~~http
Authorization: ApiKey BASE64_ENCODED_ID_AND_KEY
~~~

The value after `ApiKey` is the Base64 encoding of the string `id:api_key` issued by Elasticsearch. Do not generate IDs or keys manually; obtain them from the API key creation endpoint and store them as secrets.

With Spring Boot, a default header can be added using `RestClientBuilderCustomizer`. The following example demonstrates building the header from two values injected at runtime:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

import org.apache.http.Header;
import org.apache.http.message.BasicHeader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.elasticsearch.RestClientBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ElasticsearchApiKeyConfiguration {

    @Bean
    RestClientBuilderCustomizer apiKeyCustomizer(
            @Value("${app.elasticsearch.api-key-id}") String id,
            @Value("${app.elasticsearch.api-key}") String apiKey) {

        String raw = id + ":" + apiKey;
        String encoded = Base64.getEncoder().encodeToString(
            raw.getBytes(StandardCharsets.UTF_8)
        );

        Header authorization = new BasicHeader(
            "Authorization",
            "ApiKey " + encoded
        );

        return builder -> builder.setDefaultHeaders(
            new Header[] { authorization }
        );
    }
}
~~~

Declare the keys via environment variables or a secret store:

~~~yaml
app:
  elasticsearch:
    api-key-id: ${ELASTICSEARCH_API_KEY_ID}
    api-key: ${ELASTICSEARCH_API_KEY}
~~~

When using an API key, do not simultaneously configure username/password unless intentional. Avoid creating multiple `RestClientBuilderCustomizer` beans that both call `setDefaultHeaders`, because a later customizer can replace the previous header list. If combining an API key and an `SSLContext`, merge the changes into a single customizer or ensure callbacks do not overwrite one another.

API keys must still be granted least-privilege permissions. Set an appropriate expiration, rotate keys periodically, and revoke old keys after new credentials have been successfully rolled out.

## 9. Combining API key and SSL Bundle

A production configuration may require both a CA truststore and an API key. In that case, both changes can be combined on the same `RestClientBuilder`:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

import javax.net.ssl.SSLContext;

import org.apache.http.Header;
import org.apache.http.message.BasicHeader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.elasticsearch.RestClientBuilderCustomizer;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ElasticsearchConnectionSecurityConfiguration {

    @Bean
    RestClientBuilderCustomizer elasticsearchSecurityCustomizer(
            SslBundles sslBundles,
            @Value("${app.elasticsearch.api-key-id}") String id,
            @Value("${app.elasticsearch.api-key}") String apiKey) {

        SSLContext sslContext = sslBundles
            .getBundle("elasticsearch")
            .createSslContext();

        String raw = id + ":" + apiKey;
        String encoded = Base64.getEncoder().encodeToString(
            raw.getBytes(StandardCharsets.UTF_8)
        );

        Header authorization = new BasicHeader(
            "Authorization",
            "ApiKey " + encoded
        );

        return builder -> {
            builder.setDefaultHeaders(new Header[] { authorization });
            builder.setHttpClientConfigCallback(httpClientBuilder ->
                httpClientBuilder.setSSLContext(sslContext)
            );
        };
    }
}
~~~

This example applies when the Spring Boot version provides the corresponding `SslBundles` and `RestClientBuilderCustomizer`. If proxies, connection pools, or custom hostname verification are also needed, integrate them into the same HTTP client configuration while preserving default certificate verification.

Do not log the raw value, encoded value, `Authorization` header, or API key. Base64 is only encoding, not secret encryption.

## 10. Configuring mapping and repositories at the Spring Data layer

A successful connection only solves the transport layer. A Spring Data application still needs the corresponding entity and repository.

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Double)
    private Double price;

    public Product() {
    }

    // Constructors, getters and setters
}
~~~

Repository:

~~~java
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {
}
~~~

Spring Data uses the configured client to execute repository operations. If the application needs more flexible queries, `ElasticsearchOperations` or `ElasticsearchClient` can be injected as needed.

Entity annotations describe mappings at the Spring Data layer, but you must still ensure the actual schema in the cluster is compatible. When the application uses index templates or separate schema migrations, explicitly control automatic index creation and avoid having multiple components modify mappings unexpectedly.

## 11. Secret management and credential lifecycle

Credentials should be managed as sensitive data:

- Use a secret manager, Kubernetes Secret, or Docker Secret instead of values hardcoded directly in the repository.
- Restrict secret read access to the necessary processes and operators.
- Do not pass secrets via command-line arguments that easily appear in process listings or shell history.
- Do not log `Authorization` headers, passwords, private keys, or truststore passwords.
- Separate credentials across local, test, staging, and production.
- Rotate API keys/passwords/certificates on a schedule or when an incident occurs.
- Revoke old credentials after all instances are using the new credentials.
- Have a credential rollback procedure in case a new rollout fails.

When rotating an API key, you can create a new key with the same permissions, update the secret, roll out the application, verify connectivity, and then revoke the old key. Avoid revoking the active key before the new instances are ready.

For certificates, monitor expiration dates and prepare to replace CA or client certificates ahead of expiration. If the CA changes, a transition period trusting both the old and new CAs may be needed so rollout does not disrupt connections.

## 12. Timeouts, connection pools, and resilience

An Elasticsearch connection is a long-lived application resource. Do not create a new `RestClient` or `ElasticsearchClient` for each incoming HTTP request to the application.

Spring Boot auto-configuration manages client bean lifecycles. When configuring a client manually, ensure transport resources and the low-level REST client are closed when the application context shuts down.

Some operational principles:

- Declare multiple URIs from the same cluster when topology permits.
- Use connect timeout to bound connection establishment time.
- Use socket timeout according to request SLAs.
- Monitor pool saturation, connection failures, and request latency.
- Avoid infinite retries on authentication errors or data errors.
- Apply bounded retries for transient errors, using backoff and jitter where appropriate.
- For bulk/index operations, design per-item retries and ensure idempotency.
- Do not treat a timeout as a reason to automatically resend every write operation; the first request may have already been processed by the server before the client lost the response.

If an index operation uses a stable ID, resending the same document can be idempotent under application logic. For update operations that increment a counter or run non-idempotent scripts, blind retries can apply the data change twice. Determine the semantics of each operation.

## 13. Health checks, readiness, and runtime observability

When using Spring Boot Actuator, the health indicator can help detect when Elasticsearch is unavailable. Distinguish between:

- **Liveness:** the process is alive and can continue running.
- **Readiness:** the instance is ready to accept traffic.
- **Dependency health:** whether Elasticsearch can accept requests at the time of the check.

Do not mechanically include Elasticsearch in liveness checks. If the cluster temporarily loses connectivity, Kubernetes could trigger mass restarts of the application even though the issue lies in an external dependency. Readiness can reflect the dependency if the application truly cannot serve requests when Elasticsearch is unreachable.

Example health details configuration:

~~~yaml
management:
  endpoint:
    health:
      show-details: when_authorized
      probes:
        enabled: true
~~~

If using a readiness health group containing the Elasticsearch indicator, verify the indicator ID in the running Spring Boot version and assess the impact when the cluster becomes unreachable. Do not expose health details or endpoint/credential information to unauthorized users.

Metrics to monitor:

- Success and failure rates of Elasticsearch requests.
- p50, p95, and p99 latency of search/index/bulk operations.
- Count of timeouts, connection resets, and TLS handshake failures.
- HTTP status codes 401, 403, 429, and 5xx.
- Pool usage and number of pending connections.
- Bulk item failure rate and number of rejected documents.
- Cluster health, node availability, and indexing/search thread pools on the Elasticsearch side.

Use a correlation ID to link application logs with Elasticsearch requests. Do not log full documents or sensitive information when investigating errors.

## 14. Symptom-based troubleshooting

| Symptom | Common cause | Troubleshooting direction |
|---|---|---|
| PKIX path building failed | JVM does not trust the CA that signed the certificate | Import the right CA into the truststore or SSL Bundle |
| SSLHandshakeException | Issue with certificate chain, protocol, client certificate, or hostname | Check certificates, SAN, CA, and mTLS configuration |
| No subject alternative names matching | URI hostname does not match the certificate SAN | Use a hostname matching the certificate or reissue the certificate |
| HTTP 401 | Missing, invalid, or expired credentials | Check Basic Auth/API key and runtime secrets |
| HTTP 403 | Authenticated but lacking privileges | Check role, index pattern, and required actions |
| Connection refused | Wrong host/port or service not listening | Check URI, service, port, and firewall |
| Connect timeout | Network route, DNS, or unresponsive node | Check DNS, firewall, routing, and node status |
| Socket timeout | Slow request, overloaded cluster, or network interruption | Measure latency, inspect thread pools and workload |
| HTTP 429 | Cluster rejected due to resource pressure | Reduce concurrency and batch size, and retry with backoff |
| Mapping/parsing error | Document does not match mapping | Check entity, JSON, mapping, and ingest pipeline |
| Cannot create index | Missing permissions or incompatible schema/index template | Check privileges, templates, and create-index behavior |

When investigating TLS, verify system time, certificate valid-from date, and expiration date. An incorrect system clock can make a valid certificate appear not yet valid or already expired.

When investigating 401/403, distinguish authentication from authorization. 401 usually indicates the identity was not accepted; 403 usually indicates the identity was authenticated but lacks permission to perform the operation. Do not fix 403 by granting superuser privileges.

## 15. Testing configuration across environments

There should be at least three layers of verification:

**Configuration check:** verify that profiles, URIs, timeouts, and SSL Bundle names are loaded properly. Do not print secret values.

**Connectivity check:** in a test or staging environment, initialize the Spring context and execute a lightweight operation such as checking the cluster or reading permitted index metadata.

**Integration testing:** run repositories/`ElasticsearchOperations` against a test cluster with security and TLS similar to production. Use a separate test CA and restricted credentials; do not use production secrets in CI.

A deployment checklist can include:

1. Confirm Spring Boot, Spring Data Elasticsearch, and Elasticsearch Java API Client versions are compatible.
2. Confirm the active runtime profile.
3. Confirm all URIs belong to the right cluster and hostnames match the certificate.
4. Confirm the truststore/SSL Bundle is readable from the runtime container.
5. Confirm credentials or API keys are still valid.
6. Confirm the role has the right permissions on the required indices.
7. Test timeouts and connection pools under representative load.
8. Verify health/readiness probes and alerts.
9. Verify graceful shutdown and credential/certificate rotation.
10. Confirm logs contain no secrets or sensitive payloads.

## 16. Common configuration mistakes

- **Using HTTP in production when the cluster requires HTTPS:** the client cannot establish TLS and may transmit credentials over an unprotected connection.
- **Trusting all certificates:** defeats server identity verification.
- **Using an IP in the URI when the certificate only has a DNS SAN:** hostname verification fails.
- **Putting passwords in `application.yml` and committing to Git:** leaks long-lived credentials.
- **Using a superuser account for the application:** increases blast radius if credentials are compromised.
- **Creating a new client per request:** wastes connection pools and resources.
- **Setting timeouts too low:** valid requests get aborted when the cluster is busy.
- **Retrying every error:** can duplicate write operations and add load when the cluster is already overloaded.
- **Customizer configurations overwriting each other's callbacks:** SSL, authentication, or pool settings are lost depending on application order.
- **Creating a manual client alongside auto-configuration:** repositories and services may end up using different connections.
- **Including Elasticsearch in liveness unintentionally:** a dependency outage can trigger an application restart storm.

## 17. Production configuration checklist

- [ ] Spring Data Elasticsearch dependency is managed by a compatible Spring Boot version.
- [ ] URIs use HTTPS and point to the correct cluster.
- [ ] Multiple endpoints are configured appropriately for the topology.
- [ ] Connect timeout and socket timeout fit the workload.
- [ ] CA certificate is verified and configured via truststore/SSL Bundle.
- [ ] Hostname verification is preserved.
- [ ] mTLS is configured when the environment requires client certificates.
- [ ] Basic Auth or API key is chosen according to security policy.
- [ ] Credentials are granted least-privilege access per index.
- [ ] Secrets are injected from a secret manager or runtime secret store.
- [ ] Secrets or `Authorization` headers are never logged.
- [ ] Clients are not created per request.
- [ ] Health, readiness, metrics, and alerts are configured.
- [ ] Retries are bounded and aligned with operation semantics.
- [ ] Credential and certificate rotation procedures exist.
- [ ] Integration tests run with TLS and security similar to production.

Spring Data Elasticsearch runs reliably when connection settings, TLS, authentication, and runtime behavior are managed as part of application operations. Use Spring Boot auto-configuration when appropriate, add customizers only for special requirements, verify certificates thoroughly, and issue least-privilege credentials. Separating configuration by profile, monitoring health/latency, and testing rotation will help applications connect safely across environments.
