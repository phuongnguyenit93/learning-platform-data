# Configuring TLS, Certificates, and Server Verification

## 1. The Role of TLS in Spring Data Couchbase Connections

An application can declare the right connection string, username, password, and bucket, yet still fail to connect to Couchbase when moving from a local environment to production. In many cases, the cause is **TLS, certificate chains, or a mismatched hostname** rather than a repository bug. Clearly distinguish successful network connectivity, an encrypted channel, a verified server, and a user holding sufficient data access permissions.

In the **SPRING_DATA_COUCHBASE** module, document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, and SQL++ queries all use the Couchbase Java SDK underneath. If the TLS channel or server verification is misconfigured, all of those APIs can fail regardless of whether entities have the right annotations or SQL++ indexes are fully created.

This lesson belongs to the **Connection Configuration** chapter and targets the following goals:

- Explain which risks TLS mitigates and why **encryption** does not equal **server authentication**.
- Distinguish **server certificate**, **CA/trust anchor**, **truststore**, **client certificate**, and Couchbase credentials.
- Use `couchbases://` connection strings properly and organize Spring Boot configuration.
- Understand how the SDK configures TLS policies and trusted CA sources via `ClusterEnvironment`.
- Verify hostnames via **Subject Alternative Name (SAN)**, avoiding disabling hostname verification.
- Diagnose PKIX, TLS handshake, DNS, topology, and RBAC errors at the right layer.
- Plan certificate renewal/rotation, secrets handling, rolling restarts, and KV/SQL++ checks after changes.

The examples reference the **Spring Boot 3.x** architecture, corresponding Spring Data Couchbase, and Couchbase Java SDK 3.x. Advanced APIs and properties can vary across minor versions; verify against your exact SDK/Boot version before applying to production.

## 2. What Does TLS Solve and What Does It Not Solve?

TLS protects the communication channel between the client and Couchbase endpoints through encryption, integrity checks, and server identity verification when configured properly. It reduces the risk of eavesdropping or tampering in transit.

However, the following **are not automatically solved by TLS**:

- **RBAC:** a securely connected client can still lack permission to read a collection or execute SQL++.
- **Resource existence:** TLS does not create buckets/scopes/collections or secondary indexes.
- **Consistency:** CAS, `@Version`, transactions, and scan consistency follow their own rules.
- **Performance:** unindexed queries remain slow even over a TLS channel.
- **Secrets protection:** TLS does not replace storing passwords/private keys properly at runtime.

~~~mermaid
flowchart LR
    A["Java / Spring Data App"] --> B["TLS handshake"]
    B --> C{"Server cert trusted<br/>and hostname matches?"}
    C -- "No" --> D["Reject connection"]
    C -- "Yes" --> E["TLS channel established"]
    E --> F["Couchbase authentication"]
    F --> G{"RBAC on resource?"}
    G -- "No" --> H["Access denied"]
    G -- "Yes" --> I["KV, SQL++, repository, template"]
~~~

**Principle:** send credentials and execute business operations only after the SDK's TLS mechanism verifies the endpoint according to security policy. Never use options that skip certificate validation as a "temporary workaround" in production.

## 3. Easily Confused Terms

| Term | Meaning | Application Note |
| --- | --- | --- |
| TLS server certificate | X.509 certificate presented by the Couchbase endpoint | Proves server identity if the trust chain and hostname are valid |
| CA certificate | Certificate of the Certificate Authority that signs or acts as a trust root | Used by the client as a trust anchor per policy |
| Intermediate CA | Intermediate CA in the certification path | Must chain validly to a trusted root |
| Truststore | Collection of certificates/CAs trusted by the client | Distinct from where private keys are stored |
| Keystore | Key/certificate store; can contain the client's private key | Do not treat as a default synonym for truststore |
| SAN (Subject Alternative Name) | DNS names/IPs certified by the certificate | The connected hostname must match an appropriate SAN |
| Hostname verification | Matching the endpoint name against identities in the certificate | Must not be disabled |
| Client certificate / mTLS | Certificate presented by the client to the server when required | Distinct from the CA used to verify the server |
| Couchbase credentials | Username/password or supported authentication method | Used by the server for authentication/RBAC, not a CA |

A server certificate signed by a trusted CA is still **invalid for an endpoint** if its SAN does not match the host the client connects to. Conversely, a matching SAN is insufficient if the certificate is expired or the CA chain is untrusted.

### 3.1. Certificate Verification Flow

~~~mermaid
sequenceDiagram
    participant App as Spring Data / Couchbase SDK
    participant Server as Couchbase TLS Endpoint
    participant Trust as Trusted CA Source
    App->>Server: Initiate TLS connection / SNI
    Server-->>App: Server certificate + chain
    App->>Trust: Validate certification path
    Trust-->>App: Trusted root?
    App->>App: Check expiry, constraints, and SAN/hostname
    alt Invalid certificate or hostname
      App-->>Server: Abort handshake
    else Valid
      App->>Server: Complete handshake / proceed to auth
      Server-->>App: Encrypted channel active
    end
~~~

This diagram is conceptual. Actual TLS processing is performed by the JDK and Couchbase Java SDK; applications should not write a custom certificate verifier.

## 4. Choosing `couchbase://` or `couchbases://`

The Couchbase SDK uses the URI scheme in the connection string to express the connection mode:

~~~text
# Self-managed local environment when non-TLS is allowed
couchbase://127.0.0.1

# TLS connection to a provided endpoint
couchbases://cb.example.internal
~~~

For cloud or production clusters requiring TLS, use the TLS endpoint supplied by your operator together with `couchbases://`. Never take another cluster's URI and change only the scheme without verifying that the server has TLS enabled, service ports open, and valid certificates configured.

The connection string lists **seed nodes**, not buckets/scopes/collections. Spring Data gets the default bucket from a separate configuration:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbases://cb.example.internal}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:inventory}"
~~~

In this example:

- `spring.couchbase.connection-string` specifies the cluster/seed endpoints and uses TLS.
- `spring.couchbase.username/password` are application credentials, injected from a secret source.
- `spring.data.couchbase.bucket-name` chooses the default bucket for repositories/templates.
- Scope/collection are selected via entity mapping or data-access APIs, not by the TLS scheme.

**`cb.example.internal` is illustrative only.** Replace it with the valid DNS/endpoint issued by your real system. Never keep non-production fallback endpoints in real deployment configs.

## 5. Client Trust Sources: CA and Truststore

When the server presents a certificate chain, the client must have an appropriate trust policy. Two typical cases:

1. **Public CA already trusted by runtime/SDK:** no separate CA file may be needed if the certification path and hostname are valid per SDK rules.
2. **Private CA or enterprise internal CA:** supply the proper trusted CA certificate to the SDK environment/truststore using the mechanism supported by your SDK version.

Some managed clusters provide a downloadable certificate or specific trust documentation. Never assume every cloud environment shares the same CA or requires downloading a PEM file without checking that cluster's requirements.

### 5.1. Distinguishing Root CA and Leaf Certificate

A `ca.pem` file usually holds the CA's PEM certificate, not a private key. To verify the server, prefer trusting the **right CA**/trust anchor provided by your administration team rather than unconditionally accepting an unverified leaf certificate.

Trusting a specific leaf creates tight coupling during server certificate rotation. Trusting an overly broad CA also expands which endpoints could be accepted if hostnames are not enforced. Therefore, you need **both chain validation and hostname verification**, never one in place of the other.

### 5.2. Do Not Modify the Global JRE Unnecessarily

Importing a CA into the JDK's global `cacerts` truststore affects every Java application sharing that runtime. In production containers, prefer trust managed per application or via controlled image/base-image builds with a clear CA distribution workflow.

A read-only truststore mounted per environment at runtime is easier to control than storing certificate artifacts in source directories and bundling them everywhere. Although a CA certificate is not a private key, its **integrity** and provenance remain critical: substituting the wrong trust anchor can make the client trust an unintended server.

## 6. TLS Configuration in Spring Boot: Starting from Standard Properties

In a typical Spring Boot application, keep connection and identity configuration in standard properties:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:inventory}"
~~~

In production, `COUCHBASE_CONNECTION_STRING` must receive the proper TLS endpoint. Never write real passwords in `application.yml` or sample code.

Spring Boot may offer additional SSL/TLS properties or SSL bundles depending on the **version**. Do not assume all Boot 3.x releases support the exact same property paths, trust-material loaders, or auto-configuration hooks.

**Decision workflow:**

1. Check the dependencies and Spring Boot version in use.
2. Confirm the cluster's TLS-required connection string/endpoint.
3. Confirm whether the runtime already trusts the appropriate CA.
4. If a private CA is needed, inspect the properties/SSL bundles supported by your Boot version.
5. If specialized builder settings are needed, consider Boot's customizer or explicit SDK Java config intentionally.
6. Run a real check from **inside the application runtime** and inspect TLS logs if it fails.

Never invent a property name and assume Boot will bind it automatically. An unbound YAML key may be silently ignored without providing any security effect.

## 7. Customizing TLS via Java SDK `ClusterEnvironment`

For a **pure SDK** application or when controlling the builder directly, you can supply a CA PEM via the Couchbase Java SDK security configuration.

Illustrative example using common SDK 3.x APIs:

~~~java
import java.nio.file.Path;
import com.couchbase.client.java.env.ClusterEnvironment;
import com.couchbase.client.java.env.SecurityConfig;

Path trustedCa = Path.of("/etc/couchbase/tls/ca.pem");

ClusterEnvironment environment = ClusterEnvironment.builder()
        .securityConfig(
                SecurityConfig.enableTls(true)
                        .trustCertificate(trustedCa)
        )
        .build();
~~~

Then connect to the cluster with this environment:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

String endpoint = "couchbases://cb.example.internal";
// username/password must come from runtime secrets.

Cluster cluster = Cluster.connect(
        endpoint,
        ClusterOptions.clusterOptions(username, password)
                .environment(environment)
);
~~~

Points to understand:

- `SecurityConfig.enableTls(true)` expresses the intent to use TLS via SDK config.
- `trustCertificate(...)` is one way to specify trusted material per supported SDK API; the PEM file must come from a controlled source.
- `couchbases://` and TLS configuration must be **consistent**; avoid conflicting settings.
- Configuring trust does not disable hostname verification. SAN must still match the endpoints the SDK connects to.
- The program must manage the lifecycle of the `Cluster` and `ClusterEnvironment` it creates.

Never hardcode a build-time certificate path that only exists on a developer laptop; when running in Docker/Kubernetes, mount the CA file to a path readable at runtime.

### 7.1. Closing Self-Created Resources in the Right Order

In a standalone SDK program:

~~~java
Cluster cluster = null;
try {
    cluster = Cluster.connect(
            endpoint,
            ClusterOptions.clusterOptions(username, password)
                    .environment(environment)
    );

    // Operate via cluster/bucket/collection.
} finally {
    try {
        if (cluster != null) {
            cluster.disconnect();
        }
    } finally {
        environment.shutdown();
    }
}
~~~

This avoids leaking the environment if cluster bootstrap throws an exception. In a Spring Boot application using auto-configuration, **do not** create an extra ad-hoc client alongside the existing `CouchbaseClientFactory`. Let the owner/container manage shutdown.

## 8. Using a Builder Customizer When Spring Boot Owns the Environment

When Spring Boot creates the SDK environment, the extension mechanism can be a `ClusterEnvironmentBuilderCustomizer` bean (if supported by your Boot version) rather than manually constructing a second `ClusterEnvironment` and `Cluster`.

Example using an **application-defined custom property** for the CA path:

~~~yaml
app:
  couchbase:
    trusted-ca-file: "${COUCHBASE_CA_FILE:/etc/couchbase/tls/ca.pem}"
~~~

Illustrative Java configuration:

~~~java
package com.example.inventory.config;

import java.nio.file.Path;
import com.couchbase.client.java.env.SecurityConfig;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.couchbase.ClusterEnvironmentBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CouchbaseTlsConfig {

    @Bean
    ClusterEnvironmentBuilderCustomizer tlsCustomizer(
            @Value("${app.couchbase.trusted-ca-file}") String caPath) {
        return builder -> builder.securityConfig(
                SecurityConfig.enableTls(true)
                        .trustCertificate(Path.of(caPath))
        );
    }
}
~~~

**Important note:** `app.couchbase.trusted-ca-file` is only an example property; Spring Boot does not recognize this key as SDK configuration on its own. The customizer bean is what connects that property to the builder.

A customizer is useful when you want to keep **Spring Boot as the owner** of the SDK environment while configuring custom trust material. However:

- If your current Boot version supports SSL bundles/properties for this, prefer that mechanism if it meets your needs.
- If another TLS customizer or YAML SSL config exists, verify the **final effective values** and composition order.
- Calling `securityConfig(...)` may affect security settings applied earlier; avoid accidentally overwriting other policies.
- If your project declares its own `ClusterEnvironment` bean manually, Boot customizers may not apply to that environment.
- Verify customizer APIs and trust configuration against your exact dependency versions before rollout.

Do not create two `Cluster` instances just to switch CAs; doing so can cause repositories to use a different client than the one you configured TLS on.

## 9. Hostname Verification and SAN: A Frequent Cause of Failure

A secure TLS connection must verify that the certificate was issued for **the hostname the client actually connects to**. This identity is normally represented in the certificate's `subjectAltName` extension.

Suppose the leaf certificate contains SANs:

~~~text
DNS:cb-a.example.internal
DNS:cb-b.example.internal
DNS:cb.example.internal
~~~

Connecting via `couchbases://cb.example.internal` can match this name if the chain and other conditions hold. However, connecting directly via `couchbases://10.10.1.20` cannot be verified solely by the DNS SANs above. If using an IP endpoint, the certificate needs an appropriate IP SAN per the TLS stack's verification rules.

### 9.1. Common Name Is Not a Way to "Bypass" SAN

Modern systems prioritize SAN for hostname verification. Do not rely on Common Name (CN) while ignoring SAN, and do not assume a wildcard SAN matches arbitrary subdomain depths. Wildcard rules and endpoint names must be checked against the client's hostname verification behavior.

**Example misconception:** "the certificate is signed by a valid CA, so any host presenting it is valid." That conclusion skips hostname verification and defeats endpoint impersonation protection.

### 9.2. Couchbase Has Multiple Nodes, Not Just One Hostname

The SDK typically bootstraps via a seed node and then discovers cluster topology. Subsequent operations may connect to other nodes or service endpoints advertised by the cluster.

Therefore, do not verify only the seed node's SAN; ensure **every hostname actually used by the SDK** matches the certificate at those endpoints.

~~~mermaid
flowchart TD
    A["couchbases://seed.example.internal"] --> B["Bootstrap and receive topology"]
    B --> C["Node A: cb-a.example.internal"]
    B --> D["Node B: cb-b.example.internal"]
    C --> E{"TLS certificate valid<br/>for hostname A?"}
    D --> F{"TLS certificate valid<br/>for hostname B?"}
    E -- "No" --> G["Handshake failure"]
    F -- "No" --> G
    E -- "Yes" --> H["Can proceed to KV/Query"]
    F -- "Yes" --> H
~~~

This explains why **bootstrap can succeed while KV or Query to another node fails TLS**. Inspect topology, DNS/alternate addresses, and node certificates rather than testing one seed node and assuming the cluster is ready.

## 10. TLS in Docker, Kubernetes, and Cloud Environments

In containerized environments, CA sources and hostnames must align with how networking actually operates.

### 10.1. Deployment Principles

- Supply CA/truststore files through managed deployment mechanisms; mount them at a read-only path accessible to the application.
- Never embed the server's private key inside application containers just to verify server TLS.
- Configure environment variables for endpoint, username, password, and (when needed) the CA trust path.
- Use hostnames matching both issued SANs and the topology received by the SDK.
- Test DNS/routing/ports from **inside the pod or container**, not only from a developer laptop.
- Verify NetworkPolicies, firewalls, proxies/NAT, and advertised node addresses.
- For managed services like Capella, follow the connection string, network allowlist, and certificate instructions for your specific cluster.

### 10.2. SNI and Hostnames

SNI (Server Name Indication) lets the client announce the target hostname during the TLS handshake so the server can select the right certificate in topologies that support it. Connecting via an IP literal or an alias not listed in the certificate can trigger hostname failures even when the port is open.

Do not work around this by disabling hostname verification. Fix the endpoint/DNS name, issue a certificate with matching SANs, or adjust how cluster addresses are advertised via administrative configuration.

### 10.3. TLS Ports Must Match the Service

Couchbase exposes KV, Query, and administrative services; TLS endpoints/ports depend on topology and deployment config. For example, a self-managed Couchbase environment may use **TLS KV port 11207**, yet you should not assume every cluster/cloud exposes that port directly or uses one port for all services.

Obtain port/endpoint details from the documentation or configuration of your target cluster. Verify only the exact ports and hostnames the SDK intends to use.

## 11. Distinguishing TLS Server Authentication, RBAC, and mTLS

An application typically connects over TLS following this flow:

~~~text
Client verifies server certificate
    ↓
TLS channel is established
    ↓
Client supplies Couchbase username/password
    ↓
Server checks RBAC
    ↓
Allow/deny KV or SQL++
~~~

**mTLS (mutual TLS)** adds a step where the server requests and verifies the **client's** certificate. This is not the same as the client loading a CA file to trust the server.

| Need | Related Artifacts / Data |
| --- | --- |
| Client trusts server | Server certificate chain, CA/truststore, SAN |
| Server trusts client in mTLS | Client certificate, client private key, server's CA/auth policy |
| Authorization on collections | Couchbase user/identity, RBAC, and cluster policies |
| Encryption in transit | Compatible TLS protocol version and supported ciphers |

If the cluster requires client certificate authentication, verify SDK version support, how client key/cert are supplied, CA requirements, and Couchbase Server identity mapping. **Never** try to use a `ca.pem` file as a client private key, or assume `couchbases://` enables mTLS automatically.

Private keys are sensitive secrets: provision them only to environments that truly need them, enforce least-privilege file permissions, avoid logging/committing them, and establish a dedicated rotation process. Disabling password authentication or switching auth mechanisms is a security architecture change, not a routine handshake fix.

## 12. Verifying Certificates and Endpoints with External Tools

When checking certificate provenance, you can run system tools from a host/container with network connectivity to the endpoint. The commands below are **illustrative for engineers executing in authorized environments**, not replacements for real verification through the SDK.

### 12.1. Inspecting PEM Certificate Contents

Example viewing CA/certificate file metadata:

~~~bash
openssl x509 -in /etc/couchbase/tls/ca.pem -noout -subject -issuer -dates -fingerprint -sha256
~~~

This reveals `subject`, `issuer`, validity dates, and fingerprint. To inspect SANs on the server's leaf certificate, inspect **that leaf itself**, not just the root CA file.

~~~bash
openssl x509 -in server-leaf.pem -noout -ext subjectAltName
~~~

A root CA file typically does not carry server hostname SANs; inspecting the root SAN and seeing no hostname is looking at the wrong certificate.

### 12.2. Checking Handshake to the Target Endpoint

Example for a **self-managed** deployment with TLS KV on port 11207:

~~~bash
openssl s_client \
  -connect cb.example.internal:11207 \
  -servername cb.example.internal \
  -showcerts \
  -verify_return_error
~~~

You can supply the right CA source via options such as `-CAfile /path/to/ca.pem` depending on OpenSSL version. Where supported, `-verify_hostname cb.example.internal` verifies the hostname explicitly; the command merely printing a certificate chain does not prove identity was fully verified.

**Note:** this is just one port example, not universal guidance for every Couchbase Capella/cluster deployment. If your endpoint uses other ports or the SDK discovers multiple nodes, inspect each corresponding host/port.

### 12.3. Inspecting a Java Truststore When Actually Using One

In systems using a separate PKCS#12 truststore:

~~~bash
keytool -list -v \
  -keystore /etc/app/truststore.p12 \
  -storetype PKCS12
~~~

The tool may prompt for the truststore password; avoid passing passwords on the command line where shell history is persisted if disallowed by security policy. Having a CA in a Java truststore **does not guarantee** the Couchbase SDK will use that truststore if the SDK is configured to use a different trust source. Always verify the effective configuration.

### 12.4. Limitations of OpenSSL Checks

OpenSSL and the JVM/SDK may use different trust sources, TLS policies, and hostnames. A successful `openssl s_client` test proves connectivity/certificates only to the extent it actually tests, **and does not replace** testing `Cluster.connect(...)`, KV, and SQL++ from the application itself.

## 13. Common TLS Errors and How to Diagnose Them

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| `PKIX path building failed` | Client cannot build a path to a trusted CA | CA file, intermediate chain, actual trust source |
| `SSLHandshakeException` | TLS negotiation/certificate or policy mismatch | Root cause, TLS endpoint, and handshake logs |
| `No subject alternative names matching ...` | Connected host/IP does not match SAN | Endpoint, DNS, leaf SAN, topology |
| `certificate expired` | Leaf or CA in chain has expired | `notBefore/notAfter`, rotation plan |
| `certificate not yet valid` | Certificate not yet active or system clock skewed | UTC time, clock sync, and certificate |
| Connection reset/refused | Wrong endpoint/port/TLS listener or network block | Scheme, firewall, network policy, port |
| Seed works, KV to another node fails | Invalid node address or certificate on another node | Topology, SANs on all involved endpoints |
| TLS succeeds, `AuthenticationFailure` | Wrong credentials/auth mechanism | Runtime secrets, user, and auth mechanism |
| TLS + auth succeed, `AccessDenied` | Missing RBAC permissions on keyspace or service | Roles, bucket/scope/collection, and Query |
| `findById` works, `findBySku` fails | Query/index/permissions or Query service | SQL++ index, Query endpoint; do not blame TLS |
| Some pods fail after CA rotation | Pods still hold old trust material/clients | Deployment rollout, CA mount, effective config |

A `TimeoutException` alone is not enough to conclude TLS is the issue. Identify whether the timeout happens at **bootstrap**, **Key-Value**, or **Query**. If the TLS handshake is genuinely failing, raising timeouts only makes the system wait longer.

### 13.1. Resolution Sequence for Hostname Mismatch

1. Record the endpoint the application uses, without logging secrets.
2. Verify DNS resolution in the real runtime.
3. Inspect the hostnames the SDK connects to after bootstrap, especially in multi-node clusters.
4. Read the SANs on the leaf certificate at each corresponding endpoint.
5. Request certificate re-issuance or update endpoint/topology configuration to match.
6. Test via the SDK with hostname verification **still enabled**.

Do not switch all connections to IP literals when certificates only contain DNS SANs. Do not add arbitrary host aliases just to bypass DNS if SANs do not cover those names.

### 13.2. Resolution Sequence for Trust Chain Errors

1. Identify the issuer of the leaf certificate.
2. Verify that intermediate and root CAs are issued properly.
3. Identify the exact trust source the SDK uses.
4. Update the trust anchor through an authorized management channel.
5. Reinitialize clients/deployments per your configuration-loading mechanism.
6. Verify the certificate chain and hostname from the application.

Never assume importing every CA you find into a truststore is safe: trust only CAs whose provenance is verified.

## 14. Certificate Lifecycle and Rotation Workflow

A certificate valid today can expire, be revoked per policy, or change when cluster nodes are replaced. Production designs must prepare ahead of time.

~~~mermaid
flowchart LR
    A["Monitor certificate expiry"] --> B["Prepare new cert/CA"]
    B --> C["Distribute trust material safely"]
    C --> D["Validate in staging"]
    D --> E["Rolling rollout"]
    E --> F["Check KV + SQL++ + metrics"]
    F --> G["Remove old trust when safe"]
~~~

### 14.1. If the Server Certificate Changes While the CA Remains the Same

When the trusted CA still signs the new certificate, clients can continue operating if the new chain and SANs are valid, though this depends on the application's trust model. If **leaf pinning** was chosen, a new leaf requires updating trust; pinning must therefore come with an explicit rotation plan.

### 14.2. If the CA/Trust Anchor Changes

A transition window trusting both old and new CAs simultaneously may be required when policy permits, followed by removing the old CA once the cluster has rotated and all clients are updated. Dual-CA trust should be time-bounded and carefully verified, not left active indefinitely.

### 14.3. Does a Java Process Automatically Reload a New CA?

Do not assume editing a CA file or environment variable causes a live `ClusterEnvironment`/`Cluster` to swap trust configuration on the fly. Many settings are read when creating the environment/client or TLS context. Without a verified official hot-reload mechanism, perform a rolling restart so clients initialize with the new trust material.

Never shut down a shared client from inside a repository to force certificate reload. Stop accepting new requests, let in-flight requests finish per policy, and close the application at its lifecycle boundary.

## 15. TLS and Performance, Timeouts, and Reactive

TLS incurs handshake and encryption overhead, yet that is never a reason to disable server verification in production. The Couchbase Java SDK manages connections and reuses clients; do not call `Cluster.connect(...)` per request, as that repeats bootstrap/handshake overhead.

| Concern | What to Remember |
| --- | --- |
| Connect timeout | TLS handshake can occur during connection setup; still classify the underlying error |
| KV timeout | Reads/writes on Data service after connecting; do not change CA if TLS is already healthy |
| Query timeout | SQL++ queries require the Query service and indexes, even over an encrypted channel |
| CAS/`@Version` | Controls concurrent updates, does not verify hostnames |
| TTL | Document expiration lifetime, not certificate lifetime |
| Transactions | Have their own deadlines/conditions; TLS only protects transport |
| Reactive | Still uses SDK TLS infrastructure; `Mono`/`Flux` do not bypass certificate verification |

### 15.1. Reactive Still Requires Valid TLS

With `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`, the underlying SDK connection still enforces TLS policies. A `Mono` failing with PKIX or SAN mismatch cannot be "fixed" by an infinite `retryWhen`. Fix trust/hostname at the right layer first.

A timed-out reactive mutation may have an ambiguous outcome; cancelling the subscription also does not prove the write was not applied by the server. When designing write retries, account for idempotency, CAS, or state reconciliation.

## 16. End-to-End Verification from TLS to Data

After configuring TLS, verify in order so connection security issues are not confused with mapping/index issues:

~~~mermaid
flowchart TD
    A["TLS connection to endpoint"] --> B{"Handshake + hostname valid?"}
    B -- "No" --> C["CA/chain/SAN/DNS/port"]
    B -- "Yes" --> D{"Couchbase authentication?"}
    D -- "No" --> E["Credentials/certificate auth"]
    D -- "Yes" --> F{"Bucket/collection KV accessible?"}
    F -- "No" --> G["Bucket, scope, collection, RBAC, Data"]
    F -- "Yes" --> H{"SQL++ works?"}
    H -- "No" --> I["Query service, index, Query RBAC"]
    H -- "Yes" --> J["Measure latency, error rate, and readiness"]
~~~

### 16.1. KV Smoke Test via Spring Data Client Factory

The example below is only for local/staging profiles where permissions and keyspace are already prepared:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;

@Configuration(proxyBeanMethods = false)
@Profile("local")
class CouchbaseTlsSmokeTestConfig {

    @Bean
    ApplicationRunner verifyConnectionAndKv(
            CouchbaseClientFactory factory) {

        return args -> {
            // A non-existent ID can still return a valid false result.
            boolean exists = factory.getBucket()
                    .scope("catalog")
                    .collection("products")
                    .exists("probe::missing")
                    .exists();

            System.out.println("Couchbase KV probe completed: " + exists);
        };
    }
}
~~~

This check only confirms the **Key-Value** path to the selected collection; it does not prove SQL++ indexes or Query permissions exist. Next, test an attribute-based repository query on a collection with a suitable index created.

In production, use readiness/health checks designed with bounded timeouts, rate limits, and appropriate scope, rather than running an uncontrolled synchronous command on every startup.

### 16.2. SQL++ Indexes Are Separate from TLS

Suppose `ProductDocument` maps to `inventory.catalog.products` and the repository has `findBySku`; an example index is:

~~~sql
CREATE INDEX ix_products_sku
ON `inventory`.`catalog`.`products`(`sku`);
~~~

The index must be provisioned and ready on the server. A successful TLS handshake does not create indexes; a missing index is never fixed by lowering TLS security or changing the truststore.

## 17. Practice Scenario: From Local to a TLS Cluster

A catalog service initially runs locally with:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
  data:
    couchbase:
      bucket-name: inventory
~~~

When moving to production, the operations team provides endpoint `cb.example.internal`, a CA PEM file, and an application user with permissions scoped only to `inventory.catalog.products`. After rollout, three reports arrive:

1. Some pods fail with `PKIX path building failed`.
2. Some pods bootstrap, yet KV operations to another node fail with hostname mismatch.
3. After fixing TLS, `findById` works while `findBySku` still fails.

**Practice tasks:**

1. Switch the connection string to the TLS endpoint and move credentials to environment variables/secrets.
2. Identify where the SDK obtains trust; supply the right CA to runtime and inspect the chain.
3. Compare SANs against **all hostnames actually used by the SDK**, including post-bootstrap nodes.
4. Do not use workarounds that disable hostname verification or trust all certificates.
5. Check RBAC on `inventory.catalog.products` and the Query service/index for `findBySku`.
6. Include certificate rotation in the deployment runbook, covering staging tests, rollout, and observability.
7. Propose how to prove the fixes: handshake, KV probe, SQL++ probe, and latency/error metrics.

An organizationally safe starting configuration:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: inventory

app:
  couchbase:
    trusted-ca-file: "${COUCHBASE_CA_FILE:/etc/couchbase/tls/ca.pem}"
~~~

`app.couchbase.trusted-ca-file` is a **custom application property**; if you choose to use it, you must provide Java/SSL support code that actually loads the CA. Declaring this YAML alone **will not** make Spring Boot trust `ca.pem`.

**Guided answers:** the first error lies in the trust chain/CA source; the second lies in the SAN/hostname of post-bootstrap endpoints; the third lies in the Query service, index, or SQL++ permissions. Three errors require three different inspection paths. Raising timeouts or disabling certificate validation is not the right solution.

## 18. Pre-Deployment Checklist

- [ ] Connection string uses the TLS scheme and endpoints matching actual topology when required by the environment.
- [ ] Certificate chain reaches a trusted CA; the CA is distributed from a verified source.
- [ ] Certificates are within validity dates, and all DNS names/IPs used by the SDK match SANs.
- [ ] Hostname verification stays enabled; no trust-all configuration exists in production.
- [ ] Credentials, private keys (if mTLS), and secrets are never committed or logged.
- [ ] Containers/pods can read trust files, and DNS/ports/advertised nodes are reachable.
- [ ] Spring Boot/SDK uses **one effective TLS configuration**, with no duplicate beans/clients.
- [ ] TLS handshake and authentication succeed using the least-privilege application account.
- [ ] KV probe on the right bucket/scope/collection works; SQL++ is verified separately.
- [ ] Policies exist for monitoring certificate expiration, rotating CAs, and rolling restarts when needed.

## 19. Summary

**TLS** protects data in transit and verifies server identity when configured properly. With Spring Data Couchbase, `couchbases://` connections, trust policies in `ClusterEnvironment`, certificate chains, and **SAN/hostname verification** must align with the endpoints the Couchbase SDK actually connects to.

Distinguish server certificates from CAs/truststores, mTLS client certificates, and credentials/RBAC. Disabling certificate validation is never an acceptable production fix. Fix the trust source, endpoint name, or certificate properly, then verify both KV and SQL++.

Only on top of a properly secured connection can an application reliably deploy document mapping, repositories, `CouchbaseTemplate`, SQL++ indexes, TTL, CAS, transactions, and reactive APIs with confidence in performance, consistency, and operability.
