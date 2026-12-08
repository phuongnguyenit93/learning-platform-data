# HTTPS Connections, CA Certificates, and Authentication in Elasticsearch

Elasticsearch stores and searches documents that may contain business data, customer records, or operational telemetry. When an application connects to a cluster, establishing a network connection is only the first step: the application must also verify the server's identity and prove its own authorization to access resources. This lesson explains how **HTTPS/TLS**, **CA certificates**, **Basic authentication**, **API keys**, and **authorization** work together for secure, debuggable, and resilient connectivity.

This lesson belongs to the **Environment** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document indexing and full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. Within this lesson, we build a trustworthy connection layer before using those features.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish transport encryption, server identity verification, client authentication, and authorization.
2. Explain the roles of CA certificates, server certificates, hostnames/SANs, and truststores.
3. Connect over HTTPS using `curl`/`curl.exe` without disabling certificate verification.
4. Choose between Basic authentication and API keys, apply least privilege, and manage secrets.
5. Configure HTTPS connectivity for Java or Spring Boot/Spring Data Elasticsearch.
6. Diagnose TLS errors, `401 Unauthorized`, and `403 Forbidden`.

## 2. Four Verification Layers of an Elasticsearch Connection

Suppose an application calls `https://es.example.internal:9200`. For a request to execute, the following layers must align:

| Layer | Mechanism | Question |
|---|---|---|
| Transport channel | HTTPS/TLS | Is traffic encrypted and integrity-protected in transit? |
| Server identity | X.509 certificate, CA, hostname/SAN | Is this actually the intended server? |
| Client identity | Username/password, API key, or equivalent mechanism | Who does Elasticsearch recognize the client as? |
| Authorization | Roles, index/cluster privileges | What actions is that identity permitted to perform? |

```text
Application (curl, Java, Spring Boot)
     |
     | 1. TLS handshake: server presents certificate
     | 2. Client checks CA, chain, expiration, and hostname
     | 3. Client sends HTTP Authorization over TLS
     v
Elasticsearch HTTPS API (typically :9200)
     |
     | 4. Authenticate identity
     | 5. Check permissions on API/index
     v
Search / index documents / aggregation / admin
     |
     v
HTTP response over HTTPS channel
```

**HTTPS does not automatically grant access.** A client can pass certificate verification yet receive `401` because valid credentials were not sent. An authenticated client can still receive `403` if it lacks permission for the requested API. Conversely, a request that fails the TLS handshake never reaches the stage of receiving an HTTP status from Elasticsearch.

Note two distinct TLS channels:

- **HTTP TLS:** protects client-facing REST API traffic, typically on port `9200`.
- **Transport TLS:** protects communication between Elasticsearch nodes, typically on port `9300`.

Certificates/CAs and settings for these two channels can differ; when configuring an application, make sure to use the **HTTP CA** or trust chain of the actual HTTPS endpoint.

## 3. CAs, Server Certificates, and Truststores

### 3.1. What Is a CA Certificate For?

The server presents an X.509 certificate during the TLS handshake. The certificate contains a public key, allowed hostnames, issuing authority, and validity period. A server certificate is signed directly or via intermediate certificates by a **Certificate Authority (CA)**. The client verifies the signature and trust chain up to a CA it trusts.

| Term | Role | Needs Protection as a Secret? |
|---|---|---|
| CA certificate | Public certificate used by clients to verify the trust chain | No, though its origin must be verified as trustworthy |
| Server certificate | Certificate presented by the HTTPS endpoint to clients | No, though it must be valid and match the server |
| Server private key | Private key paired with the server certificate | **Yes; never distribute to clients** |
| Truststore | Store of trusted CAs/certificates used by a client | Protect integrity; normally contains no private keys |
| Keystore | Store holding certificates and potentially private keys of an entity | Yes if it holds private keys or passwords |

With public CAs already trusted by the OS/JVM, clients may not need a separate CA file. If Elasticsearch uses an internal CA, self-signed CA, or auto-generated CA, clients must be supplied the trusted CA via a secure channel.

### 3.2. Why Can a Valid CA Still Fail?

Clients also enforce **hostname verification**. For instance, if the certificate only contains SAN `DNS:es-node.internal` while the application calls `https://127.0.0.1:9200`, TLS can fail even though the certificate is signed by a trusted CA.

Verification typically checks:

1. Signature chain leads to a trusted CA.
2. Certificate is within its validity dates and system clocks are accurate.
3. The URL's DNS name or IP matches a **Subject Alternative Name (SAN)**.
4. Certificate usage constraints, TLS protocol, and cipher suites match.

**Switching between DNS and IP can break TLS.** The proper fix is to connect using a hostname listed in the SAN or reissue the certificate covering the required name.

### 3.3. Where Does Elasticsearch Place the HTTP CA?

In many recent Elasticsearch 8.x installations, automatic security setup configures HTTPS on the HTTP layer, creates initial admin credentials, and writes a CA file commonly named `config/certs/http_ca.crt`. However, the exact path depends on the package, container, volumes, and setup. Existing clusters or custom PKI deployments may not have this file.

Never assume every cluster uses the default auto-generated CA. Obtain the **actual HTTPS endpoint**, **correct CA/chain**, **certificate hostname**, and **appropriate credentials** from your cluster administrator or deployment process.

## 4. Preparing Connection Details

Before running commands, confirm the following details:

| Item | Illustrative Example | Notes |
|---|---|---|
| Endpoint | `https://es.example.internal:9200` | Hostname must match SAN; port matches REST API |
| HTTP CA | `http_ca.crt` | Obtained from a trusted source when using a private CA |
| Username | `app_reader` | Account with appropriate permissions |
| Password/API key | Value retrieved from secret manager | Never store in Git, code, or logs |
| Operation scope | `read` on index `products_demo` | Prefer least privilege |
| Client runtime | Local, Docker, Kubernetes, VM | DNS and CA path must be valid inside the runtime environment |

### 4.1. Verifying the HTTP CA Fingerprint

OpenSSL commands to inspect certificate details:

```bash
openssl x509 -in http_ca.crt -noout -subject -issuer -dates
openssl x509 -in http_ca.crt -noout -fingerprint -sha256
```

Compare the fingerprint against information received **through a trusted channel independent of the unverified endpoint**. Downloading a CA from an untrusted host and immediately trusting its fingerprint does not prove the server's identity.

You can also inspect the certificate chain presented live by the server:

```bash
openssl s_client -connect es.example.internal:9200 \
  -servername es.example.internal \
  -showcerts \
  -CAfile http_ca.crt </dev/null
```

Inspect the verification status, expiration date, and server certificate SANs. These commands assume a POSIX shell and OpenSSL; on Windows, adjust syntax or run inside a bash environment.

## 5. Connecting Over HTTPS with curl

### 5.1. Linux/macOS/bash

Assuming a test Elasticsearch instance at `localhost:9200` with a certificate valid for `localhost`:

```bash
curl --cacert ./http_ca.crt \
  --user elastic \
  'https://localhost:9200/'
```

`--cacert` specifies the CA used to verify the server; `--user elastic` lets curl prompt interactively for the password when needed. On success, `GET /` typically returns JSON describing the cluster and version.

Search example:

```bash
curl --cacert ./http_ca.crt \
  --user elastic \
  --header 'Content-Type: application/json' \
  --request POST \
  'https://localhost:9200/products_demo/_search' \
  --data '{"query":{"match_all":{}},"size":2}'
```

The `products_demo` index is illustrative; it must exist and the account must hold appropriate permissions. The `elastic` account is a superuser typically used while setting up test environments; production applications should use dedicated identities with minimal privileges.

### 5.2. Windows PowerShell

In Windows PowerShell, invoke `curl.exe` to avoid the built-in `curl` alias in some PowerShell versions:

```powershell
curl.exe --cacert ".\http_ca.crt" --user elastic "https://localhost:9200/"
```

Example retrieving up to two results from an index without sending a JSON body:

```powershell
curl.exe --cacert ".\http_ca.crt" --user elastic "https://localhost:9200/products_demo/_search?size=2"
```

Keep in mind that PowerShell JSON quoting rules differ from `cmd.exe`; test body quoting carefully for complex requests. Avoid passing real passwords inline via `--user elastic:password`, as command-line arguments and shell history may be logged.

### 5.3. Interpreting Responses Correctly

- **TLS handshake failure:** typically reports certificate, hostname, or protocol errors; the request never reached the API layer.
- **HTTP `200`:** the endpoint processed the request successfully under the current permissions.
- **HTTP `401 Unauthorized`:** missing or invalid credentials.
- **HTTP `403 Forbidden`:** identity authenticated successfully, but lacks permission for the operation.
- **HTTP `404 Not Found`:** path or resource does not exist in the request context; does not mean TLS failed.

## 6. Credentials: Basic Authentication and API Keys

### 6.1. Basic Authentication

HTTP Basic uses a header formatted as `Authorization: Basic <base64(username:password)>`. Base64 is merely encoding; it **does not protect secrets from anyone who can read HTTP traffic**, which is why HTTPS is mandatory.

```http
GET /_security/_authenticate HTTP/1.1
Host: es.example.internal:9200
Authorization: Basic <BASE64_CREDENTIAL>
```

This shows the wire format for illustration. In practice, `curl --user` and HTTP clients generate the header automatically. Identity is verified against Elasticsearch's configured authentication realms. User accounts suit human/role management; automated applications must also plan password management and secret lifecycles.

Never put real passwords in URLs, configuration files committed to Git, commands logged in CI/CD pipelines, or training materials.

### 6.2. API Keys for Services

API keys suit applications needing a scoped identity that can expire and be revoked independently. Example creating an index-read API key from Kibana Dev Tools using an identity authorized to create API keys:

```http
POST /_security/api_key
{
  "name": "products-reader-training",
  "expiration": "1d",
  "role_descriptors": {
    "products_reader": {
      "indices": [
        {
          "names": ["products_demo"],
          "privileges": ["read", "view_index_metadata"]
        }
      ]
    }
  }
}
```

API key permissions are also bounded by the permissions of the identity that created the key. The key above is scoped to reading data, without permission to write documents or administer the cluster.

The creation response typically contains `id`, `api_key`, and `encoded`; `encoded` is the Base64 representation of `id:api_key` used in the header:

```http
GET /products_demo/_search HTTP/1.1
Host: es.example.internal:9200
Authorization: ApiKey <ENCODED_API_KEY>
```

Equivalent with curl:

```bash
curl --cacert ./http_ca.crt \
  --header 'Authorization: ApiKey <ENCODED_API_KEY>' \
  'https://es.example.internal:9200/products_demo/_search'
```

In this example, `<ENCODED_API_KEY>` is a placeholder. In real environments, load the key from a secret manager or platform injection mechanism. Do not paste real keys into commands recorded in shell history; configure your HTTP client to read credentials from a secret store. The secret key value is normally returned only at creation time; if lost or suspected compromised, issue a new key and invalidate the old one.

Invalidate a key via the `_invalidate` API with appropriate privileges:

```http
POST /_security/api_key/_invalidate
{
  "ids": ["<API_KEY_ID>"]
}
```

Operational lifecycle should follow: create least-privilege key → store securely → set expiration → rotate → invalidate old key. Avoid sharing a single over-privileged API key across multiple applications.

### 6.3. Client Certificates and Mutual TLS

Some environments require clients to present their own certificate during the TLS handshake (**mTLS**); Elasticsearch can integrate a PKI realm to authenticate clients accordingly. This requires a client certificate and private key **belonging to the client**.

This differs from a client merely loading the **server's CA** to verify HTTPS. If a cluster only requires Basic auth or API keys, having a trusted CA on the client does not mean you need to configure mTLS.

## 7. Java: Using a CA to Build an SSLContext

Java typically relies on the JVM truststore or a dedicated truststore/`SSLContext`. There are three approaches:

1. Trust public CAs in the default JVM truststore when applicable.
2. Create a dedicated truststore containing Elasticsearch's CA.
3. Load the PEM CA in Java and construct a custom `SSLContext` for the HTTP client.

The example below uses **Elasticsearch Java API Client 8.x** with the REST client and compatible Apache HttpClient 4.x. On other client versions, the HTTP transport classes and dependencies may differ; check your exact client version before applying.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.JsonData;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.apache.http.auth.AuthScope;
import org.apache.http.auth.UsernamePasswordCredentials;
import org.apache.http.impl.client.BasicCredentialsProvider;
import org.apache.http.ssl.SSLContexts;
import org.elasticsearch.client.RestClient;

import javax.net.ssl.SSLContext;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;

public class ElasticsearchTlsExample {
    public static void main(String[] args) throws Exception {
        String caPath = System.getenv("ES_CA_CERT");
        String username = System.getenv("ES_USERNAME");
        String password = System.getenv("ES_PASSWORD");
        if (caPath == null || username == null || password == null) {
            throw new IllegalStateException("Missing Elasticsearch connection settings");
        }

        Certificate ca;
        try (InputStream in = Files.newInputStream(Path.of(caPath))) {
            ca = CertificateFactory.getInstance("X.509")
                    .generateCertificate(in);
        }

        KeyStore trustStore = KeyStore.getInstance(KeyStore.getDefaultType());
        trustStore.load(null, null);
        trustStore.setCertificateEntry("es-http-ca", ca);
        SSLContext sslContext = SSLContexts.custom()
                .loadTrustMaterial(trustStore, null)
                .build();

        BasicCredentialsProvider credentials = new BasicCredentialsProvider();
        credentials.setCredentials(
                AuthScope.ANY,
                new UsernamePasswordCredentials(username, password));

        try (RestClient restClient = RestClient.builder(
                new HttpHost("es.example.internal", 9200, "https"))
                .setHttpClientConfigCallback(builder -> builder
                        .setSSLContext(sslContext)
                        .setDefaultCredentialsProvider(credentials))
                .build()) {
            RestClientTransport transport =
                    new RestClientTransport(restClient, new JacksonJsonpMapper());
            ElasticsearchClient client = new ElasticsearchClient(transport);
            var response = client.search(s -> s
                    .index("products_demo")
                    .size(1)
                    .query(q -> q.matchAll(m -> m)), JsonData.class);
            System.out.println("hits=" + response.hits().hits().size());
        }
    }
}
```

Key points:

- `ES_CA_CERT` points to the PEM CA certificate whose provenance the client has verified.
- `ES_USERNAME` and `ES_PASSWORD` are supplied from the runtime environment; never log variables holding secrets.
- The host `es.example.internal` must match the HTTPS endpoint's certificate. If deployed behind a load balancer, use the DNS name covered by the endpoint certificate.
- The `products_demo` index must exist and the credentials must hold `read` permission; the test query returns at most one hit.
- The example uses Basic auth for clarity; to use an API key, configure the `Authorization: ApiKey ...` header via the appropriate HTTP client/SDK mechanism.

## 8. Spring Boot and Spring Data Elasticsearch

On Spring Boot versions **supporting SSL bundles and bundle integration for the Elasticsearch REST client**, you can configure a PEM CA and Basic credentials:

```yaml
spring:
  ssl:
    bundle:
      pem:
        es-http:
          truststore:
            certificate: file:/etc/app/certs/http_ca.crt

  elasticsearch:
    uris: https://es.example.internal:9200
    username: ${ES_USERNAME}
    password: ${ES_PASSWORD}
    restclient:
      ssl:
        bundle: es-http
```

This illustrates a Spring Boot 3.x release supporting the corresponding properties; property names and behavior may differ when upgrading Spring Boot/Spring Data or the Elasticsearch client. Always verify against the documentation for your version.

When using `spring-boot-starter-data-elasticsearch`, repositories and `ElasticsearchOperations` still operate under the permissions of the configured credentials. Successful HTTPS connectivity does not guarantee the application has permission to create indices, write documents, or inspect metadata.

### 8.1. CA Paths Inside Containers

When running the application in Docker/Kubernetes:

- `file:/etc/app/certs/http_ca.crt` must exist **inside the application container**.
- `localhost` inside the application container resolves to that container itself, not automatically to the Elasticsearch container.
- The DNS/service name used to reach the cluster must appear in the presented certificate's SAN.
- Mount the CA and inject secrets from the environment's secret management system. Never bake server private keys into application images.

### 8.2. Using API Keys with Spring

`spring.elasticsearch.username`/`password` properties in the example configure Basic auth. To use an API key, configure the HTTP client/transport to send `Authorization: ApiKey <encoded>` and retrieve the key from a secret store. The exact customizer or transport configuration hook depends on your Spring Boot/Spring Data version; never assume putting an API key into the `password` property produces API key authentication.

## 9. Diagnosing Connection Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `curl: (60) SSL certificate problem` | Untrusted CA or certificate chain | Verify `--cacert`, chain, and intermediate CAs |
| `PKIX path building failed` in Java | Java truststore/`SSLContext` missing CA | Confirm the right CA and verify the HTTP client uses the intended `SSLContext` |
| `No subject alternative names matching` | URL does not match SAN | Use a DNS/IP listed in the certificate or reissue the certificate |
| `certificate has expired` | Certificate expired or wrong system clock | Verify system time and replace certificate per procedure |
| `wrong version number` or handshake failure | HTTP/HTTPS mismatch or TLS incompatibility | Confirm scheme, port, and TLS endpoint |
| `Connection refused` or timeout | Network or service issue | Check service status, firewall, DNS, proxy, and network policies |
| HTTP `401` | Credentials missing, wrong, expired, or revoked | Verify Basic/API key credentials and header format |
| HTTP `403` | Insufficient privileges | Check roles, index privileges, and API key descriptors |
| HTTP `404` | Missing resource or path | Verify endpoint, index, and path once TLS/auth succeed |

### 9.1. Layered Troubleshooting Sequence

**Step 1.** Verify URL and port; the REST API is typically on `9200`, not the transport port. Check DNS, network reachability, reverse proxies, and load balancers.

**Step 2.** Verify the CA fingerprint from a trusted source, the server chain, and the hostname in SAN. Never trust an arbitrary CA or skip hostname verification.

**Step 3.** Run `curl --cacert ... --user ...` against `GET /`. If TLS fails, focus on trust and endpoint configuration before debugging accounts.

**Step 4.** If you get `401`, check credentials and headers. You can call `GET /_security/_authenticate` to see which identity Elasticsearch resolves, if the security setup allows it.

**Step 5.** If you get `403`, inspect permissions on the specific API and index. For instance, an API key with only `read` can search but cannot write documents; never grant superuser privileges just to make errors go away.

**Step 6.** When `curl` succeeds but Java fails, compare JVM `SSLContext`/truststore, URL hostname, mounted files, proxies, environment variables, and HTTP client versions.

### 9.2. Why Not Use `-k` or `--insecure`?

These options bypass curl's certificate verification. They can mask CA/hostname errors while completely removing protection against spoofed servers. When sending Basic or API key credentials, the client risks leaking secrets to an untrusted endpoint.

Instead of disabling TLS verification, fix the root cause: use the legitimate CA, include the full chain, align DNS/SANs, synchronize clocks, and rotate expired certificates.

## 10. Secure Operations

### 10.1. Identities and Permissions

- Use dedicated application accounts or API keys per service and task; do not share the `elastic` superuser across business workloads.
- Grant only the index and API privileges truly needed—for example, separating `read` from `write`, `manage`, and cluster permissions.
- Set appropriate key expirations, maintain rotation and invalidation procedures, and revoke immediately upon suspected exposure.
- Never rely solely on client-supplied query filters to isolate sensitive data; enforce authorization at a trusted layer.

### 10.2. Managing Certificates and Secrets

- Distribute CA certificates from trusted channels; keep server private keys and CA private keys strictly confidential.
- Never record passwords, API keys, or Authorization headers in Git, logs, public docs, or screenshots.
- Be cautious with verbose/trace logging, which can inadvertently log request headers.
- Monitor certificate expiration dates, schedule CA/certificate rotations, perform controlled key replacement, and update application truststores when rotating CAs.
- Monitor system clocks on clients and servers because certificate validity depends on accurate time.

### 10.3. Behind a Load Balancer or Reverse Proxy

```text
Java client -- HTTPS --> Load balancer / reverse proxy
                                 |
                                 | HTTPS or appropriately secured internal channel
                                 v
                            Elasticsearch HTTP API

Elasticsearch node A <-- transport TLS --> Elasticsearch node B
```

The client verifies the **certificate presented at the outer HTTPS termination endpoint**. If TLS terminates at the proxy, the certificate/CA the client must trust may differ from the HTTP certificate Elasticsearch uses on the backend. Protect the hop from proxy to Elasticsearch as well, according to your architecture and security requirements.

## 11. Practice Exercises

**Exercise 1 — Verified HTTPS connection.** On a test cluster, obtain the endpoint and HTTP CA via a trusted process; verify the SHA-256 fingerprint, run `curl --cacert` against `GET /`, and record the HTTP status and how hostname matching was confirmed. Do not include passwords in your report.

**Exercise 2 — Distinguishing CA vs. credential errors.** In a controlled test environment, pass a wrong CA to observe a TLS failure, then use the right CA with a wrong password to observe `401`. Change only one variable at a time; never use `--insecure`.

**Exercise 3 — Least-privilege API key.** Create a test index and an API key granted `read` on that index. Test `_search`, then attempt a write operation and explain why the write is rejected. Invalidate the key when finished.

**Exercise 4 — Spring Boot with an internal CA.** Configure the HTTPS URI, SSL bundle (if supported by your version), and credentials via environment variables. Run the app in a container and verify the CA path, DNS, and SAN; compare against `curl` output from the same environment.

### Self-Check Questions

1. How does a CA certificate differ from a server private key? Which file should be given to clients?
2. Why can a client with the right CA still fail hostname verification?
3. Why do `401` and `403` not mean TLS failed?
4. What operations should a `read`-only API key be permitted and denied?
5. Why is `curl --insecure` the wrong fix for a CA error when sending credentials?
6. If `curl --cacert` succeeds while Java throws `PKIX path building failed`, what should you inspect?
7. When accessing Elasticsearch through a load balancer, which component's certificate must the client trust?

## 12. Takeaways and Next Steps

A reliable Elasticsearch connection requires the **right HTTPS endpoint**, a **valid trust chain and hostname**, **valid credentials**, and **scoped permissions**. Troubleshoot layer by layer—from networking/TLS up to authentication and authorization—rather than bypassing errors by turning off certificate verification.

Once the connectivity layer is solid, you can safely practice mappings, indexing, Query DSL, relevance scoring, aggregations, vector search, and Java/Spring Data Elasticsearch integration, while also designing timeouts, retries, monitoring, security, snapshots, and certificate/credential rotation for real operations.
