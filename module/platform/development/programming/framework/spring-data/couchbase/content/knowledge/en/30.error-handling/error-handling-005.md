# Authentication, Authorization, DNS, and Certificate Errors in Spring Data Couchbase

> **Goal:** Systematically recognize and handle **authentication**, **authorization/RBAC**, **DNS and DNS-SRV**, **network bootstrap**, and **TLS/CA/hostname/certificate rotation** errors when using Spring Data Couchbase or the Java SDK. After this lesson, you will know how to verify error boundaries, configure secure connections, design least-privilege roles for Repositories, `CouchbaseTemplate`, and SQL++, handle reactive errors, implement safe logging, readiness checks, retries, and fault-injection testing **without disabling TLS or granting admin privileges to mask errors**.

In the **SPRING_DATA_COUCHBASE** module, Java applications use document mapping, Spring Data Repositories, `CouchbaseTemplate`, and the Couchbase Java SDK to work with buckets/scopes/collections. SQL++ queries require the Query Service and typically use indexes (some Server versions support sequential scans when eligible); KV operations require the Data Service; TTL, CAS, durability, transactions, and reactive APIs place additional requirements on permissions, connections, and error handling. Authentication or TLS failures usually happen **before the application reads a single document**, so they must never be turned into "no Product found" or trigger ad-hoc creation of collections/indexes.

**Running context:** An e-commerce application connects to Couchbase and stores Products in `catalog.commerce.products`. `GET /products/{id}` reads via KV, while `GET /products?category=keyboard` uses SQL++. After rotating a service account password or certificate, only one group of APIs fails. To fix it accurately, answer in order: **did we resolve the right endpoint? did the TLS handshake succeed? did the server accept our credentials? does the account have the right permission for that operation?**

## 1. Four Error Boundaries That Must Not Be Mixed Up

```mermaid
flowchart TD
    A["Spring Data Repository / CouchbaseTemplate / SDK"] --> B["DNS A/AAAA/SRV, seed nodes"]
    B --> C{"Endpoint resolved and TCP connected?"}
    C -->|No| D["DNS / network / allowlist / alternate address"]
    C -->|Yes| E{"TLS handshake and server identity valid?"}
    E -->|No| F["CA / truststore / SAN / expired / protocol"]
    E -->|Yes| G{"Service account / client cert auth succeeded?"}
    G -->|No| H["Authentication: user / password / certificate identity"]
    G -->|Yes| I{"Authorized on target keyspace/service?"}
    I -->|No| J["Authorization / RBAC: KV / Query / Index / management"]
    I -->|Yes| K["Execute KV / SQL++ and process data"]
    K --> L["Document missing, index, CAS, TTL, conversion..."]
```

This is a diagnostic diagram; it does not assert that every SDK request passes through these states sequentially in Java. TLS, networking, and service discovery may happen during bootstrap or while opening connections to individual nodes/services. A `Cluster.connect` call returning an object **does not guarantee** all service sockets are ready or that the account holds sufficient permissions for every operation.

| Error group | Core question | Example signals |
| --- | --- | --- |
| **DNS/service discovery** | Do hostnames/SRV resolve to the right node list? | `UnknownHostException`, DNS SRV warning, timeout |
| **Network** | Can the client reach the TCP endpoints advertised by the cluster? | Connection refused, timeout, `RequestCanceledException` |
| **TLS/trust** | Can the client verify server identity and certificate chain? | `SSLHandshakeException`, `PKIX path building failed`, hostname mismatch |
| **Authentication** | Does the server recognize the credentials/client identity? | SDK `AuthenticationFailureException`, SASL/auth error |
| **Authorization** | Does that identity hold KV/Query/Index rights on this resource? | Access denied, permission error, Query authorization failure |
| **Domain/data** | Secure infra was reached, so is the data valid? | `Optional.empty()`, `DocumentNotFoundException`, CAS conflict |

**Note:** the top-level exception seen in the application may be a **wrapped SDK error** (e.g., `CouchbaseException` with `ErrorContext`) rather than an outer `UnknownHostException`/`SSLHandshakeException`. Always inspect the **cause chain** and request context rather than parsing text solely from `getMessage()`.

## 2. Sample Dataset and Access Paths

Suppose the test environment has:

| Component | Assumed value | Role |
| --- | --- | --- |
| Cluster endpoint | `cb.example.internal` or provisioned Capella endpoint | DNS seed / TLS name |
| Bucket | `catalog` | Data storage |
| Scope | `commerce` | Business namespace |
| Collection | `products` | Product documents |
| Key | `product::KB-101` | Used with KV `get` |
| Service account | `svc_catalog_api` | Application's Couchbase identity |
| Query index | `idx_products_tenant_category` | Supports queries by tenant/category |
| Business tenant | `shop-a` | Application-level authorization, **never equal to DB user** |

Sample document with ID `product::KB-101`:

```json
{
  "_class": "catalog-product",
  "sku": "KB-101",
  "name": "TKL Mechanical Keyboard",
  "tenantId": "shop-a",
  "category": "keyboard",
  "priceMinor": 1450000,
  "active": true
}
```

Document key and CAS are Couchbase metadata and do not necessarily appear as `id`/`version` JSON fields. `_class` is an illustrative mapping type discriminator; actual field names depend on Spring Data configuration. **Never treat `tenantId` or `_class` alone as proof that an HTTP caller is authorized to read the document.**

### Entity and Repository

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@TypeAlias("catalog-product")
@Scope("commerce")
@Collection("products")
public class Product {
    @Id private String id;
    @Version private long version;
    private String sku;
    private String name;
    private String tenantId;
    private String category;
    private Long priceMinor;
    private Boolean active;

    public Product() {}
    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    // Remaining getters/setters per project conventions.
}
```

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND tenantId = $tenant AND category = $category")
    List<Product> findForTenant(
        @Param("tenant") String trustedTenantId,
        @Param("category") String category
    );
}
```

`findById(id)` typically uses the KV path; `findForTenant` uses SQL++ and requires **Query Select permission + plan/index/scan**. Both share the same Couchbase connection identity, yet the permissions they need **are not identical**.

### Direct SDK on the same keyspace

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

Collection products = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products");

var result = products.get("product::KB-101");
```

**Do not confuse** `cluster.bucket("catalog").defaultCollection()` with `catalog.commerce.products`: reading the wrong collection throws `DocumentNotFoundException` for a valid ID, completely unrelated to authentication.

## 3. Authentication, Authorization, and User-Level Security

**Authentication** answers: *who is the client connecting to Couchbase?* Typically a service account's username/password or an X.509 client certificate if configured.

**Authorization (RBAC)** answers: *which operations on which resources is the authenticated identity allowed to run?* Couchbase Server uses RBAC with distinct permissions for KV, SQL++, index management, scope/collection management, etc.

**Application user authorization** answers: *is this HTTP user or tenant allowed to view Product KB-101?* That is a service-layer business rule—it is not automatically enforced simply because Couchbase accepted `svc_catalog_api`'s password.

| Scenario | True meaning | Usually appropriate HTTP response |
| --- | --- | --- |
| HTTP user not logged in | Application user authentication failed | `401` per security framework |
| HTTP user forbidden to edit Product | Domain authorization failed | `403`/`404` per non-disclosure policy |
| Couchbase service account has wrong password | Backend authentication/config failure | `5xx`/readiness fail; **do not** ask the user to log in again |
| Couchbase service account lacks Query Select | Backend RBAC failure for SQL++ | Internal `5xx`/degraded search; never report empty category |
| Wrong TLS CA/hostname | Unable to verify server identity | Serve no data; fix trust/DNS/cert |
| KV key absent over valid connection | Data absent | `404` if contract requires |

**Never "fix" database permission errors by granting Full Administrator to the application user.** That hides missing roles while exposing excessive read/write/admin blast radius. Grant the least-privilege role only after verifying exact operations and keyspaces.

## 4. Username/Password Authentication and Spring Boot Configuration

Example `application.yml` for Spring Boot 3.x (verify properties against your project version):

```yaml
spring:
  couchbase:
    connection-string: ${COUCHBASE_CONNECTION_STRING}
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: catalog
```

These three YAML expressions are **Spring property placeholders** resolved from process environment variables. Never commit passwords into Git, samples, or logs; use a Secret Manager or Kubernetes Secrets with rotation, restricted read permissions, and auditing.

**Warning:** If the application extends `AbstractCouchbaseConfiguration` or builds `Cluster`/`CouchbaseClientFactory` beans manually, Java configuration can override or replace auto-configuration. When debugging, inspect the **active runtime beans/configuration**, not only `application.yml`.

### Direct Java SDK connection

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import java.time.Duration;

String connectionString =
    System.getenv("COUCHBASE_CONNECTION_STRING");
String username = System.getenv("COUCHBASE_USERNAME");
String password = System.getenv("COUCHBASE_PASSWORD");

Cluster cluster = Cluster.connect(
    connectionString,
    ClusterOptions.clusterOptions(username, password)
);
cluster.waitUntilReady(Duration.ofSeconds(10));
```

This snippet assumes environment variables exist and are valid, the cluster is provisioned, and the application calls `cluster.disconnect()` on shutdown. Waiting for readiness alone does not confirm **the account holds required roles on every collection**: run controlled KV/SQL++ checks with the exact application principal.

### Service accounts are not admin accounts

SDK documentation often uses `Administrator` in lab examples for brevity, yet production should:

- Use separate accounts per **workload/privilege tier** where feasible.
- Scope RBAC tightly to specific buckets/scopes/collections instead of wildcards.
- Separate the **runtime app account** from the **migration/DDL account**.
- Store secrets in a dedicated secret store, never log secret values, and never embed them in URI query strings.
- Maintain rotation schedules, rollback plans, and post-rotation readiness checks.
- Never share one credential across dev, staging, and production.

### Wrong username/password vs. missing permissions

| Scenario | Typical symptom | Resolution |
| --- | --- | --- |
| Non-existent username or wrong password | `AuthenticationFailureException`/SASL auth failure | Verify secret, identity source, password |
| Stale secret after rotation | New pods work, old pods fail auth | Check rollout/secret refresh and reconnects |
| Account disabled/deleted | Auth fails after deploy or RBAC edit | Audit user management |
| Account authenticated yet lacks role | KV/Query reports permission denied | Grant **exact operation/keyspace role**; do not blindly reset password |
| LDAP auth changed | SASL mechanism/LDAP connectivity failure | Check LDAP config, TLS, and SDK auth settings |
| Client certificate unmapped to user | Client-cert authentication failure | Check cert identity mapping and server RBAC |

**Never distinguish authentication from authorization solely by Query Service HTTP status** without inspecting the full SDK error category. A permission error may be wrapped in another exception depending on SDK/query codes and server versions. Log error type, operation, service, and trace ID—never parse messages containing secrets.

## 5. `AuthenticationFailureException` and Credential Sources

The Java SDK defines `com.couchbase.client.core.error.AuthenticationFailureException`; authentication errors from services may surface as this class or as `CouchbaseException` with varying error contexts.

### Adapter pattern classifying initialization/KV errors

```java
import com.couchbase.client.core.error.AuthenticationFailureException;
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class ProductKvAdapter {
    private final Collection products;

    public ProductKvAdapter(Collection products) {
        this.products = products;
    }

    public JsonObject getRaw(String id) {
        try {
            return products.get(id).contentAsObject();
        } catch (AuthenticationFailureException ex) {
            throw new BackendIdentityException(
                "Couchbase authentication failed", ex
            );
        } catch (CouchbaseException ex) {
            throw new ProductStorageException(
                "Product read unavailable", ex
            );
        }
    }
}
```

`BackendIdentityException` and `ProductStorageException` are **application-defined exceptions**, not part of the Java SDK. Authentication exceptions can occur **during bootstrap before the adapter calls `get()`**, so catching inside this method **does not cover the full connection lifecycle**; add dedicated startup/readiness error classification.

### Why shouldn't wrong-password errors be retried repeatedly per request?

When credentials are invalid, every retry with the same secret fails; rapid retries can:

- overload the auth service/cluster;
- flood logs and alerts;
- mask a secret-rotation incident;
- delay 5xx responses without adding diagnostic value.

On clear auth failures, **fail readiness / fail fast**, investigate configuration/secrets, and reconnect only after identity/config changes or under a controlled backoff policy. **Never log or echo passwords** to "prove the credentials are valid".

### LDAP and SASL are a special case

The Couchbase SDK provides `PasswordAuthenticator` and SASL mechanisms. Under LDAP configurations, the server may require SASL PLAIN; SDK docs note enabling it via `onlyEnablePlainSaslMechanism()` when appropriate. However, **PLAIN is unsafe over unencrypted connections**, so the recommended deployment enables **TLS `couchbases://`** and configures authentication per official docs.

Never treat "enable PLAIN" as a universal trick for every `AuthenticationFailureException`. First confirm whether the backend genuinely uses LDAP, what mechanism the server requires, and whether TLS encrypts the link.

### Prevent secret leaks in error messages

```java
// Not recommended:
logger.error("Couchbase login failed for {} with {}", username, password);
```

Instead, use structured logging containing a **controlled instance/service-account alias** (if needed), exception class, trace ID, and environment. Never log passwords, private keys, full connection strings containing userinfo, or raw tokens.

## 6. RBAC: An Account Can Read KV Yet Fail SQL++

Couchbase RBAC separates privileges by operation. For `catalog.commerce.products`:

| Task | Typical Couchbase role | Scope to restrict to |
| --- | --- | --- |
| `collection.get(id)` | `data_reader` | `catalog.commerce.products` |
| `collection.insert/replace/remove` | `data_writer` | `catalog.commerce.products` |
| SQL++ `SELECT ... FROM products` | `query_select` | `catalog.commerce.products` |
| SQL++ `INSERT/UPDATE/DELETE` | Appropriate `query_insert`/`query_update`/`query_delete` | Target collection |
| Create/drop/build indexes | `query_manage_index` and related roles | Migration/provisioner |
| Manage bucket/scope/collection | Appropriate resource admin role | Admin automation only |
| Indexless fallback queries | `query_use_sequential_scans` where supported | Target keyspace, load-controlled |

Verify exact role names against your **Couchbase Server/Capella edition and version**. `data_reader` grants KV reads and **does not automatically include SQL++ Query Select**; `data_writer` does not automatically allow SQL++ `UPDATE`. Never infer Query privileges just because `Repository.findById` works.

### Diagnosing diverging KV vs. SQL++ permissions

```java
// KV: Data Reader suffices for GET by ID.
var product = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products")
    .get("product::KB-101");
```

```sql
-- SQL++: requires Query Select on the named collection.
SELECT p.sku, p.category
FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a";
```

KV can succeed while SQL++ is denied if the account lacks `query_select`. Conversely, an account holding Query Select without KV Data Reader can run queries while `get(id)` fails. **Do not "fix" this by rewriting attribute queries into KV** when the feature genuinely needs multi-document filtering; grant the required role properly.

### Application roles vs. migration roles

| Account | Purpose | Roles to AVOID |
| --- | --- | --- |
| `svc_catalog_api` | KV read/write Product, SELECT by category | Full Administrator, index DDL |
| `svc_catalog_reporting` | Read-only SQL++ reporting | KV writer, DELETE, cluster admin |
| `svc_catalog_migration` | CI/CD provisioning/index/schema migrations | Credentials mounted in runtime APIs |
| `svc_catalog_ops` | Status diagnostics, controlled metadata reads | Shared user across all microservices |

**Least privilege** limits blast radius if credentials leak and distinguishes security bugs from query bugs. If temporary elevated rights are ever granted for troubleshooting, track them through an audited change workflow and **revoke on schedule**—never leave wildcard roles active indefinitely.

## 7. DNS: Unresolvable Hostnames Are Not Wrong Passwords

Before authenticating, the client must discover the cluster's network addresses. Relevant DNS record types include:

| Record | Purpose | Notes |
| --- | --- | --- |
| `A` | Hostname → IPv4 | Used by SDK during direct bootstrap |
| `AAAA` | Hostname → IPv6 | Requires IPv6 routing if returned |
| `SRV` | Service name → list of bootstrap nodes/ports | Useful for Capella and self-managed clusters |
| `CNAME` | Alias pointing to another hostname | Per Couchbase docs, DNS-SRV targets should point to A records, not CNAMEs |
| `TXT` | System-specific DNS metadata | Does not replace SRV records for the SDK |

When DNS fails to resolve the seed hostname, you may see `UnknownHostException` in the cause chain, bootstrap warnings, or outer request timeouts/cancellations. **Never rotate credentials or grant admin roles to fix DNS.**

### Diagnostic commands from the application host

In an authorized environment:

```powershell
Resolve-DnsName cb.example.internal -Type A
Resolve-DnsName cb.example.internal -Type AAAA
Resolve-DnsName _couchbases._tcp.cb.example.internal -Type SRV
```

On Linux, use `dig`/`nslookup` equivalently:

```bash
dig A cb.example.internal
dig AAAA cb.example.internal
dig SRV _couchbases._tcp.cb.example.internal
```

These are **suggested diagnostic commands**, not executed results. Run them from the **actual container/pod/VPC** hosting the application, because developer laptops and cluster pods often use different resolvers and networks. In minimal containers lacking `dig`, use approved debug tooling instead of installing ad-hoc packages in production.

### DNS investigation questions

1. Is the hostname in the connection string exact—no whitespace, typos, or wrong-region host?
2. Does the pod's resolver receive A/AAAA/SRV responses?
3. Are private DNS zones, split-horizon DNS, VPNs, conditional forwarding, or search domains altering resolution?
4. Do DNS TTL caches and returned node lists match the current cluster?
5. Are the resolved A/AAAA targets routable? Successful DNS resolution **does not guarantee TCP connectivity**.
6. Does the TLS certificate SAN match the **actual hostname used by the client**? Using an IP instead of an FQDN can break TLS verification.

### DNS failures that only surface when scaling

A pod on node A has healthy DNS resolution and networking, while a pod on node B has broken DNS config. The load balancer splits traffic across pods, causing intermittent errors. Group failures by **pod/host/zone/region**, not solely global timeout counts.

## 8. DNS-SRV for the Couchbase Java SDK

The Java SDK supports **DNS-SRV bootstrap**, especially useful when Couchbase Capella supplies a single endpoint. For TLS, an example record looks like:

```text
_couchbases._tcp.cb.example.internal.
  SRV 0 0 11207 node1.example.internal.
  SRV 0 0 11207 node2.example.internal.
  SRV 0 0 11207 node3.example.internal.
```

This illustrates a zone/record view, not exact syntax for every DNS provider. For non-TLS connections, the SRV prefix may be `_couchbase._tcp` with default KV port `11210`; **production should use TLS wherever supported**, especially for cloud links.

### Conditions for the SDK to use SRV

Per Java SDK documentation:

- The connection string must specify **a single seed hostname** without an explicit port, e.g., `couchbases://cb.example.internal`.
- `io.enableDnsSrv` must be enabled (enabled by default in modern Java SDKs).
- The DNS server must return valid `_couchbases._tcp...` records with valid targets.
- Supplying multiple seed hosts or a hostname + explicit port causes the SDK **not to perform SRV bootstrap**.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

Cluster cluster = Cluster.connect(
    "couchbases://cb.example.internal",
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env
            .ioConfig(io -> io.enableDnsSrv(true))
        )
);
```

`username`/`password` are secret variables retrieved from a Secret Manager or secure config; no literal credentials are shown. For Capella, always use the connection string **supplied by the cluster**, never guessed hostnames/IPs.

### SRV fails yet bootstrap may continue

The SDK may log:

```text
DNS SRV lookup failed, proceeding with normal bootstrap.
```

When SRV lookup fails, the SDK can fall back to **A-record bootstrap** on the seed hostname. Thus an SRV warning is not always the direct cause of a total outage; some setups still connect. However, if Capella/the cluster relies on SRV for node discovery or the A-record returns unreachable endpoints, fallback will not save it.

**Proper diagnosis:** inspect SRV records, A/AAAA fallback, bootstrap logs, returned topology, and network paths to targets—never conclude 100% root cause from the string "DNS SRV failed" alone.

### SRV records for self-managed clusters

Couchbase recommends SRV targets point to hostnames with A records rather than CNAME targets. SRV priority/weight generally do not act like an HTTP load balancer across SDK nodes. Never invent SRV records for other services or point them at load balancers unable to handle the node-level connections the SDK requires.

### Private networking and Capella

Capella may require IP allowlists or private endpoints/VPC peering depending on topology. If DNS resolves yet a firewall/allowlist drops packets, the symptom is a connection timeout—**not `AuthenticationFailureException`**. Verify allowed IPs/NAT egress and regional TLS endpoints; never expose cluster IPs/ports unnecessarily.

## 9. Multi-Node Bootstrap and Alternate Addresses

The Couchbase SDK does not behave like an HTTP client talking forever to one hostname. After bootstrap, the SDK receives **cluster topology** and connects directly to multiple nodes hosting their respective services/ports.

```mermaid
sequenceDiagram
    participant App as Spring Boot App
    participant DNS
    participant Seed as Bootstrap Endpoint
    participant KV as KV Node
    participant Query as Query Node
    App->>DNS: A/AAAA and DNS-SRV lookup
    DNS-->>App: Seed host(s)
    App->>Seed: TCP + TLS + bootstrap auth
    Seed-->>App: Cluster topology / service addresses
    App->>KV: KV connection
    App->>Query: Query connection
    Note over App,Query: Every node/service must be reachable + TLS valid
```

**An open TCP port on a seed node does not prove all nodes or the Query Service are reachable.** Common scenarios:

- Initial startup/readiness succeeds, yet queries routed to another node time out.
- An app outside the VPC receives internal cluster IPs that are unroutable.
- Switching between private and public endpoints while keeping stale network resolution settings.
- TLS certificates include SANs for hostname A, while cluster topology advertises hostname/IP B omitted from SANs/cert chains.

### Network resolution in the SDK

The SDK offers `io.networkResolution` with modes such as `AUTO`, `DEFAULT`, and `EXTERNAL`. Proper selection depends on the cluster's **alternate address mapping**:

```java
import com.couchbase.client.core.env.NetworkResolution;

Cluster cluster = Cluster.connect(
    connectionString,
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env
            .ioConfig(io -> io.networkResolution(
                NetworkResolution.EXTERNAL
            ))
        )
);
```

Set `EXTERNAL` only if the cluster is configured with alternate addresses for external clients. Never copy this option blindly into every app; `AUTO` is usually the sensible starting point. When network topology changes, review full routing and TLS certificates for every advertised hostname.

### Checking TCP sockets by service role

Typical ports depending on deployment:

| Service/path | Typical self-managed port | Role |
| --- | --- | --- |
| KV non-TLS | `11210` | Data Service |
| KV TLS | `11207` | Secure Data Service |
| Cluster management non-TLS | `8091` | Bootstrap/admin |
| Cluster management TLS | `18091` | Secure bootstrap/admin |
| Query non-TLS | `8093` | Query Service |
| Query TLS | `18093` | Secure Query Service |

These are **common ports**, not a complete firewall list for every deployment. Capella/private endpoints, alternate ports, proxies, and cluster configs may differ. Never open public ports solely from this table without an approved network policy.

PowerShell TCP connectivity check example:

```powershell
Test-NetConnection node1.example.internal -Port 11207
Test-NetConnection node1.example.internal -Port 18093
```

A passing TCP check **does not validate TLS handshakes, Query permissions, or returned data**. Measure from where the Java app actually runs, not only from a developer's laptop.

## 10. Isolating Network, DNS, TLS, and Auth Errors in Order

A `RequestCanceledException` or timeout may surface when bootstrap fails at a lower layer:

| Signal | Where to look first | What NOT to do |
| --- | --- | --- |
| `UnknownHostException`, NXDOMAIN | Hostname, DNS resolver, SRV/A/AAAA | Change password |
| `Connection refused` | Port/service not listening, firewall reject | Grant Full Administrator |
| TCP timeout | Routes/allowlists/NAT/firewalls, advertised nodes | Disable TLS |
| `SSLHandshakeException` | Trust chain, SAN, expiry, protocol, client cert | Skip CA verification |
| `AuthenticationFailureException` | Account/password/client identity | Increase Query timeout |
| KV read OK, SQL++ auth error | Query Select RBAC | Create indexes to dodge RBAC |
| SDK handle exists, operation fails | Bootstrap/lazy connection | Assume handle proves readiness |
| Single pod fails after rotation | Secrets/truststores mounted/refreshed unevenly | Infinite cluster-wide retries |

### Diagnose from the real runtime environment

1. Capture **service name / trace ID / pod ID / deployment version** without exposing passwords.
2. Verify the **runtime-resolved** connection string (masking sensitive parts).
3. Check A/AAAA/SRV from inside the pod and inspect post-bootstrap cluster topology.
4. Check routes/allowlists to every target node and port.
5. Verify TLS chain, truststore, SANs, and certificate validity dates.
6. Verify account authentication, then RBAC **with real operations**.
7. Only after clearing those layers should you analyze query plans, indexes, and document mapping.

**Never raise timeouts to 60 seconds for a misspelled hostname**: that only adds latency and queues waiting requests. Timeouts are observable symptoms; they do not by themselves identify DNS, TLS, or auth as root cause.

## 11. TLS: Connection Encryption Differs from Identity Verification

`TLS (Transport Layer Security)` provides an encrypted channel and lets the client verify the server's identity. In the Couchbase Java SDK, `couchbases://` is the recommended scheme to enable TLS (note the trailing **s**). `couchbase://` does not enable TLS automatically.

For self-managed Couchbase Server, confirm edition/configuration supports TLS; Couchbase Capella supports TLS. Never drop down to unencrypted `couchbase://` to "fix" certificate errors in production.

### Three requirements for client verification of the server

1. **The server certificate has a trust chain** leading to a CA trusted by the SDK/JVM.
2. **The hostname used by the client matches a Subject Alternative Name (SAN)** on the server certificate per verification rules; connecting by IP when the cert lists only DNS names fails.
3. **The certificate is currently valid** (notBefore/notAfter dates, signature/protocol), and the server presents the complete chain.

```mermaid
flowchart TD
    A["Client: couchbases://cb.example.internal"] --> B["TCP to node/endpoint"]
    B --> C["Server presents X.509 certificate chain"]
    C --> D{"CA trusted?"}
    D -->|No| E["PKIX / trust anchor / unknown CA"]
    D -->|Yes| F{"Hostname matches SAN?"}
    F -->|No| G["Hostname verification failure"]
    F -->|Yes| H{"Certificate valid dates/protocol?"}
    H -->|No| I["Expired / not yet valid / handshake"]
    H -->|Yes| J["TLS handshake succeeded"]
    J --> K["SASL password or client-cert authentication"]
    K --> L["RBAC for KV / Query"]
```

A successful TLS handshake **does not prove** username/password validity; likewise, holding Query Select does not bypass CA trust errors.

### Distinguishing common TLS errors

| Clue in cause chain | Common cause | Fix |
| --- | --- | --- |
| `PKIX path building failed` | CA chain missing from JVM/SDK trust anchors | Install cluster CA via a trusted channel |
| `unable to find valid certification path` | Missing root/intermediate CA | Check truststore and server chain |
| `CertificateExpiredException` | Certificate expired | Rotate certificate per policy |
| `CertificateNotYetValidException` | Before `notBefore` or skewed system clock | Check cert validity and host clock |
| Hostname/IP mismatch | SAN omits the connected name/IP | Use matching FQDN or issue valid cert |
| `SSLHandshakeException` | General handshake failure | Inspect cause: CA, protocol, cipher, client-auth |
| `bad_certificate` / client cert rejected | mTLS identity/chain/client key mismatch | Check client cert and server mapping |
| `handshake_failure` | No shared TLS protocol/cipher or mTLS mismatch | Review policies and server/client versions |

**Never make exception message substrings part of business logic.** This table is a diagnostic aid; a trust error may surface wrapped in `CouchbaseException`/`RequestCanceledException` with the TLS error deep in the cause chain.

## 12. Configuring Java SDK TLS and CA Trust

### Case 1: Capella or a CA already trusted by SDK/JVM

Java SDK docs note that modern SDKs **bundle Capella's standard root certificates**; when connecting to Capella normally, supply the provided `couchbases://` connection string and valid credentials.

With Couchbase Server and a CA present in the **JVM truststore**, SDK 3.4+ can trust it without explicit `trustCertificate` calls. Older SDKs or private CAs may require explicit configuration.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

Cluster cluster = Cluster.connect(
    "couchbases://cb.example.internal",
    ClusterOptions.clusterOptions(username, password)
);
```

This is a connection template; hostnames and valid certificates must belong to authorized infrastructure. Never substitute `127.0.0.1`/an IP unless that IP is present in the cert's SAN.

### Case 2: Private CA supplied via trusted file

If the cluster uses a private CA not in the JVM truststore, configure the server CA explicitly:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.core.env.SecurityConfig;
import java.nio.file.Path;

Path caCert = Path.of("/etc/couchbase/tls/cluster-ca.pem");

Cluster cluster = Cluster.connect(
    "couchbases://cb.example.internal",
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env
            .securityConfig(SecurityConfig.trustCertificate(caCert))
        )
);
```

This follows `SecurityConfig.trustCertificate(Path)` from the Java SDK docs. Some versions allow lambda configuration:

```java
.environment(env -> env.securityConfig(
    sec -> sec.trustCertificate(caCert)
))
```

**A CA file is not a client private key.** It contains the certificate clients use to verify servers, and must still be distributed from a trusted source over a secure channel. Never download an arbitrary certificate from a suspect endpoint and blindly trust it—that legitimizes rogue servers.

### Multiple CAs

The SDK offers `trustCertificates(List<X509Certificate>)` or `trustManagerFactory(TrustManagerFactory)` to configure trust roots as needed. Pick **one** clear trust mechanism and govern the truststore tightly; never dump unverified certificates into a truststore just to force a connection through.

### JVM truststores inside containers

Java uses JDK truststores (such as `cacerts`). A certificate might be trusted on a laptop yet untrusted inside a Docker/Kubernetes image because:

- JDK versions differ;
- the container image uses a different truststore or omits the corporate root CA;
- the CA secret is mounted at the wrong path or lacks read permissions;
- a new CA was mounted on disk while the running JVM/SDK pool still holds the old trust context;
- a proxy's CA chain differs from production.

Always inspect the **runtime truststore inside the actual pod/image**. A `keytool` command passing on a developer workstation does not prove production trusts the CA.

## 13. Hostname Verification and the IP Address Trap

Suppose the server certificate lists SAN `DNS:cb.example.internal`. Using:

```text
couchbases://cb.example.internal
```

succeeds when DNS, CA, and network match. Switching to:

```text
couchbases://10.0.2.15
```

is not automatically valid; the certificate would need a matching IP SAN (or the hostname in use must appear in the SAN with proper routing). **Using IPs to "bypass DNS" triggers TLS identity errors or routes clients to the wrong node.**

### Other common mistakes

- The cert includes a SAN for the seed FQDN only, omitting advertised node names that the SDK connects to later.
- A load balancer/proxy terminates TLS using a certificate for a different name.
- Switching between private/public endpoints without updating certificates/domains.
- Pointing DNS at a new cluster before its TLS certificates are deployed.
- Wildcard certificates not matching deeper subdomains per TLS matching rules.

### Never disable certificate verification

Never enable `trustAll`, insecure trust managers, disabled hostname verification, or downgrade to plaintext `couchbase://` in production. Doing so lets spoofed endpoints steal credentials or tamper with query results. If diagnostics require inspecting a chain/hostname, use lab inspection tools **without altering production security settings**.

To fix a hostname mismatch: verify authorized endpoints, DNS/topology, and SANs; then use the proper FQDN or issue a valid certificate through PKI instead of disabling identity checks.

## 14. Client Certificate Authentication (mTLS)

**Server certificate trust** and **client certificate authentication** serve two different roles:

- Server certificate: lets the **client verify the server** it connects to.
- Client certificate: lets **Couchbase Server verify the client's identity** when certificate authentication is enabled.

Couchbase Server Enterprise supports X.509 client certificate authentication, and the Java SDK provides `CertificateAuthenticator`. An mTLS deployment typically needs both server CA trust and a client certificate/private key, paired with server-side identity → Couchbase user/role mapping.

### SDK example using a client keystore

```java
import com.couchbase.client.core.env.CertificateAuthenticator;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import java.security.KeyStore;
import java.nio.file.Path;

// Application helper loading KeyStore from a secured secret volume.
KeyStore clientKeyStore = loadClientKeyStoreSecurely();

CertificateAuthenticator auth =
    CertificateAuthenticator.fromKeyStore(
        clientKeyStore,
        keyStorePassword
    );

Cluster cluster = Cluster.connect(
    "couchbases://cb.example.internal",
    ClusterOptions.clusterOptions(auth)
        .environment(env -> env
            .securityConfig(sec -> sec
                .trustCertificate(Path.of("/etc/couchbase/tls/cluster-ca.pem"))
            )
        )
);
```

`loadClientKeyStoreSecurely()` and `keyStorePassword` are **illustrative placeholders**, not built-in APIs. Depending on SDK version, `CertificateAuthenticator` can also be built from a keystore path, private key/certificate chain, or key manager factory.

### mTLS-specific failure modes

| Issue | Symptom | Remediation |
| --- | --- | --- |
| Client cert expired | TLS handshake/client auth fails | Rotate client cert/identity on schedule |
| Client private key mismatches cert | Cannot build TLS client-auth context or handshake fails | Provision matching keystore pair |
| Wrong keystore password | Keystore/key load fails | Verify secret and keystore format |
| Cluster does not trust client-cert CA | Server rejects client certificate | Install proper client-auth CA on server |
| Wrong identity mapping | TLS succeeds while auth/RBAC fails | Check subject/username mapping and roles |
| Client cert holds overly broad roles | Larger blast radius on key compromise | Least privilege, key rotation, auditing |

**Never place private keys in source code, logs, exception responses, or public container images.** Secret volumes require strict file permissions, rotation, and auditing. Client certificate auth does not imply all HTTP users share identical permissions.

## 15. Rotating CAs, Certificates, and Passwords Safely

A poorly executed certificate rotation can disconnect entire microservices, especially if pods cache old CAs in memory or nodes serve mismatched certificates.

### Trust-root overlap workflow (reference pattern)

1. **Inventory:** record current CAs, node/service names, SANs, expiration dates, SDK/JVM versions, and truststore distribution paths.
2. **Prepare new CA:** distribute the new CA alongside the old CA to applications under appropriate trust policies, where PKI and SDK allow.
3. **Verify in staging:** test DNS, TLS handshakes, certificate chains, node topology, and KV/SQL++ using least-privilege accounts.
4. **Rotate server certificates** per cluster/proxy plan, ensuring complete SANs and chains.
5. **Roll/reconnect pods:** verify new instances load updated truststores/secrets; watch handshake failures.
6. **Verify both KV and Query paths**, across nodes/zones; monitor error rates and latency.
7. **Retire old CA** after the approved overlap window while monitoring for straggler clients.

### Password rotation also needs zero-downtime planning

If the database accepts only one password per user at a time, updating the secret and restarting pods **does not guarantee zero downtime** without a rollover plan. Use two equivalently scoped service accounts during a controlled window, migrate instance groups to the new identity, and revoke the old account after verification.

**Never use a secondary Admin account as a fallback** when runtime credentials fail. Maintain clear rollback/rotation procedures and audits rather than silently escalating privileges.

## 16. Spring Data Exception Translation and Cause Chains

Spring Data Couchbase provides `CouchbaseExceptionTranslator` to convert **eligible data-access errors** from the Couchbase SDK into `org.springframework.dao.DataAccessException`. Translation depends on error type, call site, and library version; there is no guarantee that **every** TLS/DNS failure maps to one fixed Spring subclass.

| Call path | Exception/application behavior to examine |
| --- | --- |
| `Cluster.connect(...)`/`waitUntilReady(...)` | SDK/bootstrap exceptions, timeouts, TLS/cause chains |
| Direct SDK `collection.get(id)` | `CouchbaseException`/auth/KV errors; does not pass through Repository translator |
| `ProductRepository.findById` | Spring Data access exception or wrapped/propagated native exception depending on case |
| `CouchbaseTemplate` | Spring Data mapping and template exception handling |
| `ProductRepository.findForTenant` | Query Service, permission/query errors; may be handled by translator |
| `ReactiveCouchbaseRepository` | Publisher error signal, potentially Spring class/SDK cause |
| SDK `ReactiveCollection` | SDK error signal; not translated by Spring by default |

### Never ignore the root cause

Suppose production logs show a stack trace:

```text
DataAccessResourceFailureException
  caused by CouchbaseException
    caused by SSLHandshakeException
      caused by ValidatorException: PKIX path building failed
```

This is an **illustrative chain**, not a guaranteed fixed trace. Reading only the outermost `DataAccessResourceFailureException` might mislead a developer into thinking "the cluster is overloaded", raising timeouts, and leaving the missing CA unfixed.

Another exception shows `AuthenticationFailureException` with context indicating user rejection. Fixing the CA will not help if TLS already succeeded; inspect credential/identity sources instead.

### Helper to inspect cause chains for internal diagnostics

```java
import java.util.ArrayList;
import java.util.List;

public final class ExceptionClassifier {
    private ExceptionClassifier() {}

    public static List<String> causeTypes(Throwable error) {
        List<String> types = new ArrayList<>();
        Throwable current = error;
        int maxDepth = 12;

        while (current != null && maxDepth-- > 0) {
            types.add(current.getClass().getSimpleName());
            Throwable next = current.getCause();
            if (next == current) {
                break;
            }
            current = next;
        }
        return types;
    }
}
```

This helper **lists only class names**, avoiding messages that could leak credentials, endpoints, or payloads. It is not a full classifier by itself: SDK errors may carry `ErrorContext`, suppressed exceptions, and sub-requests; combine it with operation, service, and real network/TLS signals.

### Actions by verified layer

| Verified finding | Action |
| --- | --- |
| Bad DNS/SRV or unreachable advertised node | Fix resolver/routing/allowlists/topology |
| Untrusted TLS CA or mismatched SAN | Fix trust/cert/hostname via PKI |
| Wrong secret credentials | Rotate/update the right identity |
| Missing RBAC for Query/collection | Grant least-privilege role via access workflow |
| Missing bucket/collection | Provision/migrate or run incident recovery |
| SQL++ returns no rows | Check predicates/type filter/index consistency |
| Missing document ID | Domain not found per contract |

**Never use a catch-all `catch (RuntimeException)` returning HTTP 404**; that masks infrastructure and security incidents as "Product missing".

## 17. Reactive: DNS/TLS/Auth Errors Are `onError`, Not Empty

In Reactor, `ReactiveCouchbaseRepository`/`ReactiveCouchbaseTemplate` and the reactive SDK emit failures via **error signals**. A missing document ID is different:

```java
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {
}
```

```java
public Mono<Product> requireProduct(String id) {
    return reactiveProductRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(id)
        ));
}
```

`ProductNotFoundException` is an application-defined class. `findById` normally emits `Mono.empty()` when absent. On TLS, DNS, credential, Query permission, or cluster-unavailable failures, the publisher must preserve the **error signal** instead of turning into empty.

### Anti-pattern: masking every error as not found

```java
// Do NOT do this: turns all infrastructure failures into absent data.
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

### Mapping a clear authentication error

```java
import com.couchbase.client.core.error.AuthenticationFailureException;

return reactiveProductRepository.findById(id)
    .onErrorMap(
        AuthenticationFailureException.class,
        ex -> new BackendIdentityException(
            "Database credentials rejected", ex
        )
    )
    .switchIfEmpty(Mono.error(
        new ProductNotFoundException(id)
    ));
```

This assumes the raw SDK exception reaches this operator. **If Spring Data wrapped it inside `DataAccessException`**, `onErrorMap(AuthenticationFailureException.class, ...)` will not match directly; classify inside a verified adapter or cause-chain predicate. Never rely solely on `ex.getMessage().contains("auth")`.

### `doOnError` for observability

```java
return reactiveProductRepository.findById(id)
    .doOnError(ex -> logger.warn(
        "product_read_failed causeTypes={}",
        ExceptionClassifier.causeTypes(ex)
    ))
    .switchIfEmpty(Mono.error(new ProductNotFoundException(id)));
```

`logger` is the application logger. `doOnError` observes **without fixing the error**. When publishers retry, control log volume via sampling/metrics by operation type and trace ID instead of printing thousands of duplicate entries.

### Reactive SDK vs. reactive Repository

```java
import com.couchbase.client.java.ReactiveCollection;
import reactor.core.publisher.Mono;

public Mono<String> rawSku(ReactiveCollection collection, String id) {
    return collection.get(id)
        .map(result -> result.contentAsObject().getString("sku"));
}
```

This uses the reactive SDK directly; it does not apply Spring Data's `MappingCouchbaseConverter`/`CouchbaseExceptionTranslator` simply because Spring Boot is present. Any `CouchbaseException` (including auth or timeouts) must be classified explicitly at the gateway.

### Reactive retries must be conditional

```java
import java.time.Duration;
import reactor.util.retry.Retry;

return reactiveProductRepository.findById(id)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(150))
            .filter(ex -> isRetryableReadFault(ex))
    );
```

`isRetryableReadFault` is application-implemented based on exception classes, request context, and idempotent read semantics. **Never retry invalid credentials, untrusted TLS, permanent DNS NXDOMAIN, or RBAC denials.** Account for internal SDK retries and HTTP deadlines to prevent retry storms. Never attach unconditional `retry()` to mutations facing ambiguous timeouts.

## 18. API Error Handling: Couchbase Errors Are Not HTTP Login Errors

An error boundary should translate technical signals into stable client error codes:

| Issue | Suggested application code | Usually appropriate HTTP status |
| --- | --- | --- |
| HTTP user unauthenticated | `USER_NOT_AUTHENTICATED` | `401` |
| HTTP user forbidden from viewing Product | `PRODUCT_FORBIDDEN` | `403`, or `404` per policy |
| SDK service account wrong password | `BACKEND_IDENTITY_INVALID` | `500`/`503` per severity and API contract |
| Missing RBAC on collection/SQL++ | `BACKEND_PERMISSION_DENIED` | Internal `500`/`503` |
| Broken DNS/TLS/trust | `BACKEND_CONNECTION_UNAVAILABLE` | `503` or `500` depending on cause |
| Product ID absent in valid keyspace | `PRODUCT_NOT_FOUND` | `404` |
| SDK mutation ambiguous timeout | `WRITE_OUTCOME_UNKNOWN` | Reconciliation status / dedicated response |

**HTTP 401** means the HTTP caller must authenticate with the **application**; **SDK AuthenticationFailure** means the application's backend was rejected by Couchbase. Never send `WWW-Authenticate` to HTTP users simply because a database password rotated.

### Example domain exceptions

```java
// In a real project, each public class lives in its own Java file.
public class BackendIdentityException extends RuntimeException {
    public BackendIdentityException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class ProductStorageException extends RuntimeException {
    public ProductStorageException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class ProductNotFoundException extends RuntimeException {
    public ProductNotFoundException(String id) {
        super("Product was not found");
    }
}
```

These exceptions are **application-defined**, not Spring/SDK classes. `cause` is preserved for internal investigation; public messages are controlled by the API handler.

### Safe `ProblemDetail`

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductErrorAdvice {
    @ExceptionHandler(BackendIdentityException.class)
    public ProblemDetail backendAuth(BackendIdentityException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        pd.setTitle("Product service unavailable");
        pd.setDetail("Please try again later.");
        return pd;
    }

    @ExceptionHandler(ProductNotFoundException.class)
    public ProblemDetail missing(ProductNotFoundException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        pd.setTitle("Product not found");
        pd.setDetail("The requested product was not found.");
        return pd;
    }
}
```

This is a **minimal pattern**, not exhaustive handling; production needs DNS/TLS/RBAC classification, trace IDs, validation, and fallbacks aligned with security policy. Never return `ex.getMessage()` or verbatim `ErrorContext` to HTTP callers; they may expose hostnames, keyspaces, document IDs, or infrastructure internals.

### Return 503 or 500?

A transient disconnection fits `503 Service Unavailable`. A permanent deployment misconfiguration (CA/credentials/hostname) may be treated as **server misconfiguration** and return `500`, depending on API contract. More important than the specific 5xx code is **never confusing backend security failures with user 401/403** and attaching codes/traces so operators pinpoint the root cause.

## 19. Readiness: Verify Connectivity Matching Actual Features

A successful application startup does not mean Couchbase is ready for all business flows. `Cluster.connect(...)` can initialize the client before all services are discovered. The Java SDK provides `waitUntilReady(Duration)` to wait for bootstrap/readiness within a bounded deadline.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;
import java.time.Duration;

Cluster cluster = /* securely configured bean or SDK instance */;
cluster.waitUntilReady(Duration.ofSeconds(15));

Bucket bucket = cluster.bucket("catalog");
bucket.waitUntilReady(Duration.ofSeconds(15));
```

`waitUntilReady` checks service readiness per SDK rules; it **does not test every KV/SQL++ operation across every collection** and does not replace authorization testing. An app can still:

- Pass cluster/bucket readiness while lacking `Query Select` → search fails.
- Have KV ready while Query nodes/endpoints remain unreachable → read-by-ID works, search fails.
- Connect to Capella from pod A while pod B lacks IP allowlisting → uneven readiness.
- Hold stale CA trust in some pods after rotation → partial TLS failures.
- Rotate passwords in Secret Manager without reloading/reconnecting → auth fails until lifecycle refresh runs.

### Readiness differs from liveness

| Signal | Question | Typical response |
| --- | --- | --- |
| **Liveness** | Is the JVM/process still healthy or deadlocked? | Restart only when genuinely stuck |
| **Readiness** | Should this pod receive traffic for Couchbase-dependent features? | Stop routing traffic to unready pods |
| **Startup** | Have configs, TLS, identities, and keyspaces been provisioned? | Gate rollouts/migrations |
| **Feature health** | KV checkout works, while SQL++ search hits RBAC error? | Degrade affected feature appropriately |

Never collapse transient backend failures into liveness failures, which triggers Kubernetes restart loops and reconnect storms. For **persistent** post-deploy auth/cert errors, restarting will not help until secrets/CAs/configs are corrected.

### Recommended startup workflow

```mermaid
flowchart TD
    A["Load config and secrets from authorized source"] --> B["Verify host/TLS configuration"]
    B --> C["SDK connect + bounded waitUntilReady"]
    C --> D{"Connect/TLS/Auth succeeded?"}
    D -->|No| E["Fail readiness + alert; keep error internal"]
    D -->|Yes| F["Smoke test KV on required collections"]
    F --> G["Read-only SQL++ smoke test if feature needs it"]
    G --> H{"RBAC and query plan satisfied?"}
    H -->|No| E
    H -->|Yes| I["Mark feature readiness passing"]
```

Smoke tests must be **safe and lightweight**: never insert fake Products in production on every probe, never run full collection scans, and never log real business records. Metadata/index management rights belong to migrations/provisioners, not readiness accounts.

## 20. Logging and Metrics for Security/Connectivity Incidents

An incident saying "Cannot connect to Couchbase" must be split by **failure layer**. A single `couchbase_error_total` metric cannot tell whether to page the DNS, IAM, PKI, or database operations team.

### Suggested metrics

| Example metric name | What it measures | What to avoid |
| --- | --- | --- |
| `couchbase_dns_failure_total` | A/AAAA/SRV resolution failures | Do not label with arbitrary user-supplied hostnames |
| `couchbase_bootstrap_failure_total` | Cluster initialization failures | Do not assume all are auth |
| `couchbase_tls_handshake_failure_total` | TLS failures | Never log private cert material |
| `couchbase_certificate_expiry_days` | Days remaining on deployed certificates | Monitor every endpoint and CA |
| `couchbase_backend_auth_failure_total` | Backend credential/client identity failures | Never label with passwords |
| `couchbase_rbac_denied_total` | Permission denials by operation/service | Do not expose keys/data |
| `couchbase_kv_latency` | KV latency histogram | Do not label document IDs |
| `couchbase_sqlpp_latency` | SQL++ latency histogram | Do not label raw query text |
| `couchbase_retry_total` | Retry counts/reasons per SDK category | Avoid high-cardinality labels |
| `couchbase_readiness_failure_total` | Failed readiness probes per feature | Avoid alert storms |

These are **suggested metric names**, not defaults built into the Couchbase Java SDK, Spring Data, or Micrometer. Align actual names and labels with your project's Micrometer/OpenTelemetry setup.

### What should logs contain?

```text
traceId        = <correlation-id>
service        = catalog-api
operation      = product.findForTenant
backendService = QUERY
failureLayer   = RBAC
errorCategory  = QUERY_PERMISSION_DENIED
clusterAlias   = catalog-prod   # Not a full URL containing secrets
deployment     = release-2026-11-25
actionRequired = verify_query_select
```

This illustrates **a sample log structure**; `failureLayer` must be assigned from verified evidence rather than labeling "RBAC" just because an exception mentions `Authentication`. `QUERY_PERMISSION_DENIED` is an **application-defined category**, not a guaranteed SDK class name. Avoid logging usernames or user data unless operationally required and permitted.

### How is `ErrorContext` helpful?

SDK `CouchbaseException` typically provides `context()` to examine operations, services, retry reasons, and endpoints. Context **may be `null`** and schemas vary by request type. Example logging context type without raw dumps:

```java
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.context.ErrorContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CouchbaseErrorLogger {
    private static final Logger log =
        LoggerFactory.getLogger(CouchbaseErrorLogger.class);

    public static void record(
            String operation, CouchbaseException ex) {
        ErrorContext ctx = ex.context();
        log.warn("db_error operation={} exception={} contextType={}",
            operation,
            ex.getClass().getSimpleName(),
            ctx == null ? "none" : ctx.getClass().getSimpleName()
        );
    }
}
```

When deep investigation is needed, extract approved fields, mask sensitive values, enforce retention and access controls, and never return `ctx.toString()` in API responses.

### Never use string matching to drive auth decisions

```java
// Anti-pattern: SDK/Server messages can change across versions.
if (ex.getMessage().contains("certificate")) {
    return Mono.empty();
}
```

A TLS failure is not an "empty document". Rely on exception classes/cause chains, TLS handshake events, SDK error contexts, operations, and configuration. Unit test every classification change against multi-layered wrapped errors.

## 21. Quick Diagnostic Table by Symptom

| Symptom | Primary suspect | Verification steps |
| --- | --- | --- |
| All pods fail right after secret rotation | New password/CA out of sync | Secret mounts, config versions, reconnects |
| Only zone B pods time out | Zone DNS resolver/routing/allowlist | Test from pod, egress NAT, and topology |
| `UnknownHostException` on startup | DNS A/AAAA fails to resolve | Endpoint name, private zone, resolver |
| SRV warning yet KV still runs | SRV fell back to A bootstrap | Check seeds/topology before declaring outage |
| SRV returns hosts yet targets fail | Routing/firewall/allowlist/alternate address | TCP to nodes and service ports |
| `PKIX path building failed` | Root/intermediate CA untrusted | Runtime truststore / CA bundle |
| Hostname mismatch | SAN omits connected hostname/IP | Cert SANs and connection string |
| `CertificateExpiredException` | Expired cert / missed rotation | Cert expiry dates, PKI records |
| Pods fail TLS after base image update | JDK truststore changed | JDK version / image `cacerts` |
| TLS OK, auth fails | Wrong username/password/client identity | Service account and secret config |
| KV get OK, SQL++ SELECT denied | Missing Query Select on collection | RBAC for exact scope/collection |
| SQL++ SELECT OK, KV get denied | Missing Data Reader | KV RBAC |
| Insert fails, get OK | Missing Data Writer or CAS/domain error | SDK class, permissions, operation |
| DDL CREATE INDEX denied | Lacks index management role | Use migration principal |
| TLS to seed OK, query node times out | Advertised topology/network/TLS on other node | Alternate addresses, node SANs |
| Capella connection times out | IP allowlist/private endpoint, egress, DNS-SRV | VPC/allowed IPs/SSL route |
| `findById` empty, no exception | Document ID absent | Right keyspace/TTL; do not touch CA |
| `@Query` empty while KV sees doc | Discriminator/predicate/index consistency | `#n1ql.filter`, tenant filter, Query context |
| Reactive API returns 404 on TLS failure | Broad `onErrorResume(...Mono.empty())` | Fix error signal handling |
| Still failing auth after endless retries | Persistent misconfiguration | Fail readiness; fix identity/trust |

**Recommended diagnostic order:** DNS → TCP/routing → TLS/CA/SAN → Backend authentication → Operation/keyspace RBAC → bucket/scope/collection → Query/index → data/mapping. A failure in an earlier layer can surface as a timeout in a later layer; **find the root cause** instead of merely tweaking timeouts.

## 22. Transient Errors and Retries: When Are They Allowed?

| Error group | Retry immediately in request? | Reason |
| --- | --- | --- |
| DNS NXDOMAIN from fixed wrong hostname | No | Retrying does not fix config |
| Temporarily unavailable DNS resolver | Bounded retry in bootstrap/read possible | Only with evidence of transience |
| TCP connect timeout during rebalance | Backoff retry possible per operation | Avoid retry storms |
| Untrusted TLS CA | No | Fix trust policy/cert |
| Expired-cert TLS handshake failure | No | Rotate certificate |
| Wrong DB username/password | No | Fix identity/config |
| RBAC permission denied | No | Grant proper role via governance |
| Transient KV read timeout | Bounded retry possible | Idempotent read, valid deadline |
| KV write ambiguous timeout | **Do not retry blindly** | Write may already have applied |
| `@Query` returns zero rows | Not an error | 0 rows is a valid result |

The SDK runs an internal retry strategy and some errors may be ambiguous. When application code adds retries, account for **idempotency, side effects, overall deadlines, max attempts, and backoff/jitter**. For transactions/orders/payments, enforce business-level idempotency; never assume "retrying is safe" just because an exception subclasses `RuntimeException`.

## 23. Diagnostic Toolkit from the Application Runtime Environment

Troubleshooting DNS and TLS requires more than Java `try/catch` blocks. Root causes may live in the OS, container image, DNS resolver, firewall, private endpoint routing, or certificate trust chain.

### Checking DNS from the command line

```bash
# From the affected pod/host, in an authorized environment:
getent hosts cb.example.internal
dig A cb.example.internal
dig SRV _couchbases._tcp.cb.example.internal
```

These commands apply to Linux environments. `getent` uses the container's NSS resolver and can return different results than `dig` when `/etc/hosts`/search paths/lookup settings are involved—a useful diagnostic clue.

In minimal containers lacking CLI utilities, use an approved debug image sharing the same network namespace; **never tweak production DNS live just to experiment**.

### Checking TLS chains and hostnames

```bash
# Diagnose TLS to an authorized endpoint.
openssl s_client \
  -connect cb.example.internal:11207 \
  -servername cb.example.internal \
  -verify_hostname cb.example.internal \
  -showcerts < /dev/null
```

Output helps identify chains, validity dates, and hostname mismatches. `openssl s_client` tests a handshake to **one endpoint only**; the SDK still connects to other nodes/services not covered by that single test. Never pass Couchbase passwords, private keys, or sensitive values on diagnostic command lines that may land in shell history or logs.

### Checking certificate dates/SANs from an authorized file

```bash
openssl x509 -in /etc/couchbase/tls/cluster-ca.pem \
  -noout -subject -issuer -dates
```

This inspects the mounted **CA certificate file**; it does not by itself prove the server presents the right leaf certificate or that the JVM trusts that CA. To inspect the server's leaf certificate, verify the endpoint handshake and SANs.

### Inspecting a JVM truststore

```bash
keytool -list -keystore /path/to/truststore.p12 \
  -storetype PKCS12
```

This requires authorized keystore passwords/secret access; avoid passing passwords verbatim on the command line like `-storepass actualSecret` where shell history or process inspection can leak them. Never edit a production base image's truststore in place: update the image/secret config and roll out cleanly.

### Checking permissions with the application principal

A safe read-only SQL++ check if the account holds Query Select:

```sql
SELECT META(p).id AS documentId, p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a"
LIMIT 1;
```

In labs you may bind tenant parameters. In production, use a trusted tenant context and avoid querying or printing customer data to uncontrolled debug screens. **An Admin query succeeding does not prove the application principal holds the same privilege.**

### Each check validates one layer independently

| Check | Proves | Does NOT prove |
| --- | --- | --- |
| DNS A/SRV lookup | Resolver returns records | TCP/TLS/auth succeed |
| TCP port check | Socket connects | Certs/credentials/SQL++ roles match |
| OpenSSL handshake | TLS to one specific endpoint | Full SDK topology or Query RBAC across nodes |
| SDK `waitUntilReady` | SDK reached requested readiness level | Every collection and role is right |
| KV `get` with real account | KV reads key in collection | `query_select` or DDL rights |
| SQL++ `SELECT` with real account | Query reads keyspace | KV Data Writer or index creation |
| Client-cert integration test | mTLS identity works in test | Production cert is unexpired |

## 24. Safe Integration Testing Plan

**Never break connectivity or revoke permissions in production just to test.** Provision isolated test environments with dedicated clusters/keyspaces/service accounts/CAs, and mock exception classification in unit tests.

### Layered testing matrix

| Test | Isolated environment setup | Expected observation |
| --- | --- | --- |
| Wrong password | Test user + bogus secret | Auth fails, not turned into 404 |
| Non-existent user | Unprovisioned test username | Auth fails, no infinite retries |
| Missing Data Reader | Omit KV role on test collection | KV get denied |
| Data Reader without Query Select | Grant KV read only | KV OK, SQL++ SELECT fails |
| Query Select without Data Reader | Grant query role only | SQL++ SELECT OK, KV GET denied |
| Missing Data Writer | Read-only role on test collection | KV insert/replace denied |
| Missing Query Manage Index | Least-privilege app account | Index DDL denied |
| Wrong DNS hostname | Endpoint with no record | DNS/bootstrap failure, not bogus auth failure |
| Wrong SRV record | Test private DNS zone | Warning/fallback or bootstrap failure |
| Blocked by TCP firewall | Test namespace/network policy | Timeout, no privilege escalation |
| Missing CA trust | Test cluster private CA | TLS handshake fails, no plaintext downgrade |
| SAN mismatches FQDN | Valid test cert for different host | Hostname verification fails |
| Expired certificate | Expired test cert in lab | TLS fails, expiry alert |
| Wrong client keystore | mTLS with mismatched private key | Client-auth/handshake failure |
| Overlapping CA rotation | Both old/new CAs trusted in window | Old and new pods keep working |
| Rolling password rotation | Two planned test identities | Zero outage when plan followed |
| Reactive TLS error | Stub publisher emits error | Never becomes `Mono.empty()` |
| HTTP backend auth failure | Stub gateway throws domain backend error | Public 5xx response leaks no secrets |
| Single-zone DNS failure | Two test pod groups | Errors attributed by pod/zone |

### Unit test: backend identity is not Product not found

A unit test for `ProductErrorAdvice` can invoke the handler directly without starting Couchbase:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

class ProductErrorAdviceTest {
    @Test
    void backendAuthFailureDoesNotBecomeHttp401() {
        ProductErrorAdvice advice = new ProductErrorAdvice();
        BackendIdentityException ex =
            new BackendIdentityException(
                "DB authentication failed",
                new RuntimeException("internal")
            );

        ProblemDetail problem = advice.backendAuth(ex);

        assertEquals(
            HttpStatus.SERVICE_UNAVAILABLE.value(),
            problem.getStatus()
        );
        assertFalse(
            problem.getDetail().contains("internal")
        );
    }
}
```

This verifies **handler policy**, not that the real SDK always throws a single exception class. With Spring MVC/WebFlux, add web-layer tests to verify response headers, content types, and trace IDs.

### Unit test: reactive errors are never swallowed

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveAuthErrorTest {
    @Test
    void preservesBackendFailure() {
        RuntimeException failure =
            new BackendIdentityException(
                "DB identity invalid",
                new IllegalStateException("test")
            );

        Mono<String> result = Mono.<String>error(failure)
            .switchIfEmpty(Mono.just("NOT_FOUND"));

        StepVerifier.create(result)
            .expectErrorMatches(
                ex -> ex instanceof BackendIdentityException
            )
            .verify();
    }
}
```

This snippet requires the `reactor-test` dependency. It proves `switchIfEmpty` does not mask error signals, though it does not test real TLS/SDK networking. Never write tests that "pass" by calling `onErrorResume(ex -> Mono.empty())`.

### Dual-API integration scenario

1. Write a sample Product to a **test collection** using a test admin account, then close the admin connection.
2. Connect as `svc_catalog_api_test` holding `data_reader` on the collection.
3. Verify KV `get(id)` succeeds while SQL++ `@Query` is denied without `query_select`.
4. Grant `query_select` **only on the test collection**, open a fresh connection/session per test plan, and verify SQL++ SELECT succeeds.
5. Read via both Spring Data Repository and direct SDK, verifying domain mapping and HTTP policy.
6. Revoke test roles on teardown and inspect audit logs.

To avoid breaking shared test environments, isolate accounts and collections per test suite, enforce reliable teardown, and lock tests that mutate shared roles.

### Certificate rotation test

- Use a test CA and a server certificate whose SAN matches the test hostname.
- Run one pod/client trusting only the old CA and another trusting both old and new CAs.
- Swap to a server certificate signed by the new CA via an approved lab procedure.
- Verify the client trusting the new CA stays connected while the old-CA-only client fails as expected.
- Conclude with a proper truststore rollout—never disable hostname verification just to make tests "pass".

**This is a proposed test plan**, not tests executed during the authoring of this guide.

## 25. Hands-On Exercises with Answers

Exercises assume `catalog.commerce.products`, account `svc_catalog_api`, and endpoint `cb.example.internal`. When running against a real cluster, use an **isolated lab** only. All passwords, certificate paths, and hostnames in snippets are examples; **never include real secrets in submissions or logs**.

### Exercise 1 — Wrong password or missing document?

**Prompt:** `repository.findById("product::KB-101")` throws an SDK authentication error after a service account password change. The frontend wants to display "Product does not exist".

**Answer:** Incorrect. Without reading the document, absence cannot be concluded. Inspect secret sources, rotation state, user status, and connectivity. The backend should fail readiness or return `5xx` per API policy—never Product 404.

### Exercise 2 — Is backend authentication HTTP 401?

**Prompt:** Account `svc_catalog_api` is rejected by Couchbase while the HTTP caller still carries a valid application access token.

**Answer:** Do not return HTTP 401 to the caller. `AuthenticationFailureException` concerns the **database connection identity**, distinct from HTTP user authentication. Handle it as a backend availability/configuration incident with a public message.

### Exercise 3 — KV reads work, `@Query` denied

**Prompt:** The account holds `data_reader` for `commerce.products`. `findById` works, yet SQL++ `findForTenant` fails with permission denied.

**Answer:** KV `data_reader` does not grant `query_select`. Request the exact Query Select role on the **specific collection**—never escalate to Full Administrator. Afterward, verify query plans/indexes and tenant filters separately.

### Exercise 4 — SQL++ reads work, KV update fails

**Prompt:** A reporting account holds `query_select`, yet a task calling `collection.replace` is denied.

**Answer:** Query Select does not grant KV Data Writer. First ask whether the reporting account **should ever mutate data**. If not, remove the write; if genuinely needed, isolate identities and grant `data_writer` on the exact keyspace through approval.

### Exercise 5 — Should `query_manage_index` be granted to the API?

**Prompt:** `@Query` is slow due to a missing index, and a developer wants to grant index management rights to `svc_catalog_api` so it can run `CREATE INDEX`.

**Answer:** No. Keep DDL inside a separate migration/provisioner account. Design indexes via `EXPLAIN`, wait for `online`, and then open traffic. Runtime APIs must never alter index schemas on failed requests.

### Exercise 6 — DNS fails to resolve, developer resets password

**Prompt:** The cause chain shows `UnknownHostException` for `cb.example.internal`. A developer proposes resetting the Couchbase password.

**Answer:** Wrong layer. Check `A/AAAA/SRV` from the pod's resolver, private DNS, split horizon, network namespaces, and endpoint spelling. Passwords matter **only after the client reaches the server** and starts authentication.

### Exercise 7 — DNS-SRV warning yet service still runs

**Prompt:** The SDK logs `DNS SRV lookup failed, proceeding with normal bootstrap`, while KV `get` still succeeds.

**Answer:** The SDK fell back to A-record bootstrap. It is not an immediate outage, yet you must investigate why SRV failed, whether the fallback seed exposes the full topology, and whether node replacements/scaling could later cause an outage.

### Exercise 8 — SRV inactive with multiple seed hosts

**Prompt:** The connection string is `couchbases://node1.example.com,node2.example.com`, and the team expects the SDK to query a DNS-SRV record.

**Answer:** Per Java SDK docs, DNS-SRV bootstrap requires a **single seed hostname** with no explicit port. Listing multiple seed hosts puts the SDK on the standard bootstrap path. For Capella/SRV, use the exact single endpoint provided.

### Exercise 9 — Using an IP to bypass DNS

**Prompt:** The cert SAN lists only `DNS:cb.example.internal`, so a developer switches the connection string to `couchbases://10.0.2.15`.

**Answer:** TLS hostname verification fails because the certificate lacks `IP:10.0.2.15` in its SAN. Fix DNS/FQDN resolution or issue a proper certificate; **never disable identity verification**.

### Exercise 10 — `PKIX path building failed`

**Prompt:** After updating the container base image, all pods on the new image throw PKIX errors while old-image pods keep running.

**Answer:** Compare JDKs, truststores, CA bundles, and mount paths inside the **actual images**. The cluster's root/intermediate CA is likely missing from the new truststore. Distribute the organization-approved CA securely and roll out; never enable insecure trust managers.

### Exercise 11 — Expired certificate vs. expired password

**Prompt:** `SSLHandshakeException` wraps `CertificateExpiredException`, while the service account's password is still valid.

**Answer:** The failure is **TLS certificate validity**, not the password. Rotate the endpoint/client certificate via PKI and verify chains/SANs and host clocks. Resetting passwords will not help.

### Exercise 12 — Valid cert yet hostname mismatch

**Prompt:** The certificate is unexpired and signed by the right CA, yet clients hit hostname mismatch after swapping load balancers.

**Answer:** "Unexpired" satisfies only one condition. Inspect SANs, connection-string hostnames, proxy TLS termination, SRV targets, and alternate addresses. Connect using a name listed in the SAN or issue a certificate matching the active name.

### Exercise 13 — Does mTLS still need server CA trust?

**Prompt:** The SDK uses `CertificateAuthenticator` with a client keystore holding cert/private key, while the server uses a private CA.

**Answer:** Yes, **server CA trust** is still needed so the client verifies the server. The client cert authenticates the client to the server; it does not replace server verification in the opposite direction. Handshake/auth will also fail if the server lacks the client CA or identity mapping.

### Exercise 14 — Wrong client keystore password

**Prompt:** Java code fails to construct `KeyStore` before calling `Cluster.connect`.

**Answer:** Check keystore format, mounted file path, password, and file read permissions. This is a **local private-key/cert loading error** before the SDK sends any request—not `DocumentNotFoundException` or an index error. Never log the keystore password.

### Exercise 15 — Capella DNS works yet connection times out

**Prompt:** `dig SRV` returns valid targets, yet the SDK cannot connect from Kubernetes.

**Answer:** DNS is only one step. Check Capella allowed IPs, egress NAT, private endpoint/VPC routing, firewalls/proxies, advertised node ports, and TLS. Test from the actual pod and account; never assume working DNS implies authentication failed.

### Exercise 16 — One Query node unreachable while KV stays healthy

**Prompt:** `get(id)` succeeds while `findForTenant` times out. The cluster has multiple nodes using alternate addresses.

**Answer:** Beyond RBAC/Query indexes, check routing to the **Query Service node**, `io.networkResolution` (`AUTO/EXTERNAL/DEFAULT`), topology-advertised endpoints, and TLS certificates on that node. Reachability to one seed node does not guarantee all service nodes are reachable.

### Exercise 17 — Reactive pipeline swallowing TLS errors

**Prompt:**

```java
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

**Answer:** Every error—including TLS handshake, auth, and RBAC—becomes an empty Publisher and likely HTTP 404. Prefer:

```java
return reactiveProductRepository.findById(id)
    .switchIfEmpty(Mono.error(
        new ProductNotFoundException(id)
    ));
```

For specific failures, use `onErrorMap`/adapter classification while preserving causes and tracing. Never catch broadly to fake empty data.

### Exercise 18 — Secret rotation mid-rollout across pods

**Prompt:** Three pods pick up the new secret and connect, while two pods keep the old password; the load balancer produces sporadic errors.

**Answer:** Tag metrics/logs by pod/deployment/secret-version (never logging secret values), inspect lifecycle reload/reconnect logic, and use overlapping rotation or dual identities with controlled rollouts. Never raise SDK timeouts across pods.

### Exercise 19 — Should backend auth failures retry forever?

**Prompt:** The SDK throws `AuthenticationFailureException`, and the application wraps every request in `Retry.backoff(1000, ...)`.

**Answer:** No. Bad credentials fail deterministically until secrets/users are fixed. Fail readiness, alert operators, and avoid retry storms; if automated rotation exists, keep startup/reconnect retries bounded and tied to config reloads.

### Exercise 20 — Protecting logs

**Prompt:** A developer proposes logging the full `connectionString`, username/password, and entire `ErrorContext` in production.

**Answer:** No. Credentials, private keys, and sensitive context fields can leak. Log **approved error codes, service, operation, trace ID, masked node alias, exception class, and retry reasons**, restricting log access and retention. Never put raw secrets into metric labels.

### Exercise 21 — Scoping RBAC properly

**Prompt:** An app only needs KV Product reads and category SELECTs in `catalog.commerce.products`; an admin proposes cluster-wide wildcard roles.

**Answer:** Grant `data_reader` and `query_select` scoped strictly to the **named collection**, adding other privileges only for proven use cases. Never grant Data Writer, Query Manage Index, or Full Administrator if unneeded.

### Exercise 22 — Post-CA-rotation debugging steps

**Prompt:** A self-managed Couchbase CA was just rotated. The SDK is modern and `couchbases://` is set, yet some pods report TLS errors.

**Answer:** Verify old/new CA overlap, leaf chains and SANs on every node, pod secret mounts/truststore versions, JDK/SDK versions, reconnect behavior, and network topology. Where a CA is missing, distribute the verified CA and roll out—never downgrade to plaintext or disable hostname verification.

## 26. Comprehensive Incident Study: Only Search Failed After Certificate Rotation

### Symptoms

Service `catalog-api` exposes two endpoints:

- `GET /products/{id}` reads KV via Spring Data Repository.
- `GET /products?category=keyboard` queries via `@Query`/Query Service.

After a certificate rotation and private-endpoint migration, KV lookups still succeeded on most pods, while the search API returned `503`/timeouts. Developers saw SQL++ working in Query Workbench under the Administrator account, concluded "index bug", and proposed creating a new primary index.

### Three simultaneous changes

1. PKI issued new certificates for `cb-node*.example.internal`, yet rollout across nodes was uneven.
2. Private DNS/alternate addresses updated Query node targets, while some pods held stale resolver caches.
3. `svc_catalog_api`'s roles were modified, dropping `query_select` on `catalog.commerce.products` while retaining `data_reader` for KV.

**Conclusion:** **Multiple overlapping failures** can occur at once rather than a single exception. Working KV does not rule out Query-node TLS/routing errors, and Admin success in Workbench does not prove `svc_catalog_api` has RBAC rights.

### Evidence matrix

| Observation | What it proves | What it does NOT prove |
| --- | --- | --- |
| KV `get(id)` OK on pod A | KV connection/auth/roles to involved nodes work | Query roles or Query-node TLS work |
| Workbench Admin SELECT OK | Keyspace/index/query work for Admin | Application user holds permission |
| SRV returns new nodes | DNS SRV discovery has records | A/AAAA targets, TCP, and TLS are valid |
| Some pods hit `PKIX failed` | Trust/chain issue on those connections | Password is wrong |
| App account Query permission denied | Missing RBAC or mis-scoped role | Certificate expired |
| Index online | Query planner has a usable index | Network/credentials to Query Service work |

### Ordered recovery runbook

1. **Stay safe:** do not grant Full Administrator at runtime, do not disable TLS, and do not blindly create/drop production indexes.
2. **Group by pod/zone:** compare configs, secret versions, container images/JDKs, resolver outputs, and trace IDs.
3. **DNS/network:** from failing pods, test A/AAAA/SRV, private endpoint routing, alternate addresses, and TCP to advertised Query nodes.
4. **TLS:** verify CA trust inside each pod, inspect seed and Query-node chains/SANs/expiry, and execute PKI roll-forward/rollback per plan.
5. **Identity:** verify `svc_catalog_api` authenticates with the active secret without asking support users for passwords.
6. **RBAC:** test read-only SQL++ SELECT **as the application principal** on the named collection; restore scoped `query_select` if missing.
7. **Query/index:** only after clearing the layers above should you inspect `EXPLAIN`/index states if search remains slow or failing.
8. **Readiness:** keep unready pods out of traffic, redeploy truststores/secrets/SDK configs, and validate across all zones.
9. **Observe:** compare TLS/auth/RBAC error counts, latency, search success rates, and pending/timeout counts.
10. **Postmortem:** update rotation checklists, service-account role manifests, DNS/PKI smoke tests, and certificate-expiry alerts.

### What NOT to do

```text
Wrong fixes:
  - disable TLS / hostname verification
  - give service account Full Administrator
  - retry every request forever
  - catch all exceptions and return []
  - create a primary index without EXPLAIN
  - replace couchbases:// with couchbase:// in production
```

Those shortcuts may hide symptoms temporarily while raising the risk of credential theft, unauthorized access, data loss, or masking an active incident.

## 27. Self-Check Questions

1. **What question does Authentication answer?** Does the server recognize the Couchbase identity presented by the client?
2. **What question does Authorization/RBAC answer?** Which operations on which keyspaces/services is the authenticated identity allowed to perform?
3. **Is HTTP 401 always appropriate on SDK `AuthenticationFailureException`?** No; backend auth differs from HTTP user auth.
4. **Does `data_reader` allow SQL++ SELECT?** Not by default; `query_select` is required.
5. **Does `data_writer` automatically grant SQL++ UPDATE?** No; SQL++ DML has separate roles.
6. **Does `query_select` imply KV `get(id)` is permitted?** Not automatically.
7. **Should a runtime API account hold `query_manage_index`?** No if it only queries; separate the DDL principal.
8. **Does successful DNS resolution prove TLS will succeed?** No.
9. **Does a passing TCP connect prove the password is right?** No.
10. **Which layer does `UnknownHostException` point to?** DNS/service discovery.
11. **Which layer does `PKIX path building failed` point to?** Certificate chain / CA trust.
12. **Is `SSLHandshakeException` always caused by an untrusted CA?** No; it can be SANs, expired certs, or protocols/mTLS.
13. **Can using an IP instead of a hostname break TLS?** Yes, if the SAN does not match the IP.
14. **How does `couchbases://` differ from `couchbase://`?** The former enforces TLS secure connections.
15. **Does Capella usually require custom CA setup on modern SDKs?** Usually no thanks to bundled standard Capella roots; exceptions include custom proxies/CAs or older SDKs.
16. **Should a self-signed private CA be trusted without verifying its origin?** No.
17. **Does a server CA certificate replace a client private key in mTLS?** No.
18. **Does an mTLS client certificate replace RBAC?** No; the mapped identity still needs roles.
19. **Why might an SRV warning not cause an outage?** The SDK can fall back to A-record bootstrap.
20. **Will SRV definitely run with two seed hosts?** No; Java SDK SRV requires a single seed hostname without a port.
21. **Does one TCP-reachable seed prove the Query node is reachable?** No.
22. **Which problem does `io.networkResolution` address?** Selecting alternate addresses in cluster topology; it does not fix bad RBAC or certs.
23. **Does `Cluster.connect` succeeding mean every Query is authorized?** No.
24. **Does `waitUntilReady` replace RBAC smoke tests?** No.
25. **Does `Mono.empty()` mean backend auth failed?** No; Repository empty normally represents absent data.
26. **Is `onErrorResume(ex -> Mono.empty())` safe for all errors?** No.
27. **Will retrying an authentication failure fix a wrong password?** No if configuration stays unchanged.
28. **Should raw `ErrorContext`/passwords be logged?** No; guard sensitive data carefully.
29. **Who handles DB credential failures caused by rotation?** App/DB/secret/PKI operations teams following runbooks—never push it onto HTTP users.
30. **What is the first step when KV works yet SQL++ is denied?** Verify Query permissions, Query endpoints, and exact error classes using the application identity before touching indexes.

## 28. Security and Error-Handling Review Checklist

- [ ] Connection strings use official endpoints, with `couchbases://` wherever TLS is required.
- [ ] No hardcoded credentials, passwords, or client private keys in source code or logs.
- [ ] Spring Boot runtime/Java config loads the right secrets and buckets per environment.
- [ ] Service accounts are separate from admin accounts and granted least-privilege roles.
- [ ] KV `data_reader/data_writer` and SQL++ `query_select/query_update` are verified independently.
- [ ] DDL/index management rights belong to migration principals, not runtime APIs.
- [ ] Tenant authorization is enforced in services rather than relying on shared DB RBAC.
- [ ] DNS A/AAAA/SRV checks are run from real pods/containers, not only developer laptops.
- [ ] DNS-SRV seed hostnames follow required format and target rules without relying blindly on fallback.
- [ ] Endpoints and advertised nodes have valid routing and firewall/allowlist rules.
- [ ] Alternate addresses/`io.networkResolution` are verified against real network topology.
- [ ] TLS certificate chains are trusted via verified CAs; no `trustAll` or plaintext downgrades.
- [ ] Certificate SANs match the FQDNs/endpoints used by the SDK.
- [ ] Certificate validity/expiration is monitored with advance alerts before expiry.
- [ ] Client certs/mTLS (if used) store private keys in secret stores with proper role mapping.
- [ ] CA/credential rotations follow overlap/rollback plans and verify pod/JDK truststores.
- [ ] SDK `waitUntilReady` uses bounded deadlines; feature smoke tests verify actual KV/SQL++ rights.
- [ ] Readiness and liveness are kept separate to prevent restart storms.
- [ ] Spring Data exception translation preserves causes/context; direct SDK errors are classified explicitly.
- [ ] Reactive streams preserve error signals without swallowing TLS/auth/RBAC into `Mono.empty()`.
- [ ] Retries enforce backoff, deadlines, and idempotency; permanent config errors are never retried endlessly.
- [ ] User HTTP 401/403 stays distinct from backend 5xx and Product not found 404.
- [ ] `ProblemDetail` never leaks stack traces, credentials, internal IPs, or raw `ErrorContext`.
- [ ] Metrics/logs capture DNS/TLS/auth/RBAC error layers, trace IDs, and pods/zones without PII.
- [ ] Certificate/RBAC/DNS fault tests run in isolated labs with clean rollback.

## Official References

- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): `couchbases://`, trusting CAs, DNS-SRV, alternate addresses, bootstrap/readiness.
- [Couchbase Java SDK — Client Settings](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html): `security.enableTls`, `trustCertificate`, `trustCertificates`, `trustManagerFactory`, `io.enableDnsSrv`, `io.networkResolution`.
- [Couchbase Java SDK — Authentication](https://docs.couchbase.com/java-sdk/current/howtos/sdk-authentication.html): password/SASL, `PasswordAuthenticator`, LDAP, client certificates, `CertificateAuthenticator`, and RBAC.
- [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): SDK error categories including `AuthenticationFailure`, timeouts, and request cancellation.
- [Couchbase Java SDK — Troubleshooting Cloud Connections](https://docs.couchbase.com/java-sdk/current/howtos/troubleshooting-cloud-connections.html): Capella DNS-SRV, allowlists, TLS, and proxies.
- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): `ErrorContext`, retry strategies, and timeout semantics.
- [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html): Data Reader, Data Writer, Query Select/Update, query index roles, and RBAC.
- [Couchbase Server — Manage Users, Groups, and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html): scoping permissions by bucket/scope/collection.
- [Couchbase Server — GRANT Statement](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/grant.html): granting keyspace roles via admin workflows.
- [Couchbase Server — Query without Indexes](https://docs.couchbase.com/server/current/indexes/query-without-index.html): sequential scans and the `Query Use Sequential Scans` permission.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entities, scope/collection, ID/CAS metadata.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): Repositories, `@Query`, type filters, and SQL++.
- [Spring Data Couchbase — CouchbaseExceptionTranslator API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/CouchbaseExceptionTranslator.html): exception translation boundary.
- [Spring Framework — Data Access Exception Hierarchy](https://docs.spring.io/spring-framework/reference/data-access/dao.html): meaning of `DataAccessException`.
- [Spring Framework — REST Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` and HTTP exception handling.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `Mono.empty`/`onErrorMap`/`onErrorResume`/`doOnError`.

**Key takeaway:** To diagnose **authentication, authorization, DNS, and certificate** errors in Spring Data Couchbase, trace from **DNS → TCP/network → TLS/CA/SAN → service account authentication → KV/SQL++ RBAC → data resources**. Backend `AuthenticationFailureException` is not user HTTP 401; `data_reader` does not grant `query_select`; DNS-SRV warnings are not necessarily outages; trusted certs must still match hostnames; mTLS client certs do not replace roles; and a `Cluster.connect` handle does not prove every service is ready. **Never disable TLS, never grant Full Administrator to bypass errors, and never swallow reactive errors into empty.** Use trusted CAs, least-privilege credentials/roles, bounded readiness checks, capped retries, and layered observability to recover safely.
