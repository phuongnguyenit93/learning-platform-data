# Testing Access Permissions, Misconfigurations, and Version Compatibility in Spring Data Couchbase

A **Spring Data Couchbase** application can pass all unit tests and still fail in production within the first minute of deployment: `repository.findById(...)` succeeds while `findByStatus(...)` fails Query authorization; credentials can connect to the bucket yet lack collection permissions; the repository points to the wrong scope sharing the same collection name; a newer Java SDK alters exception classes or mapping behavior; or CI runs with Administrator credentials and misses missing production roles.

Testing **access security**, **misconfigurations**, and **version compatibility** must happen together, while **never** lumping every failure into a single “Couchbase failed to connect” bucket. A strong test suite answers three distinct questions:

1. **Permissions:** Which resources is this identity *allowed* to read/write/query/modify? Do unauthorized actions **genuinely fail**?
2. **Configuration:** Is the app using the right endpoints, TLS certificates, bucket, scope, collection, indexes, converters, and runtime settings?
3. **Compatibility:** Has the exact combination of Java, Spring Boot, Spring Data Couchbase, Couchbase Java SDK, and Couchbase Server been verified against actual APIs and semantics?

This lesson belongs to the **Testing** chapter of the `SPRING_DATA_COUCHBASE` module. In an application spanning document mapping, repositories, `CouchbaseTemplate`, SQL++, CAS/`@Version`, TTL, transactions, and reactive APIs, these scenarios must be exercised end-to-end across **API/service → repository/Template → SDK/KV/Query Service → real documents**. Never substitute mocked `CouchbaseRepository` tests and assume every resource and role exists on deployment.

## 1. Testing Strategy: Three Layers, Multiple Boundaries

```mermaid
flowchart TD
    A["Code / service / request"] --> B["Authentication + authorization"]
    B --> C["Spring Data Repository / CouchbaseTemplate"]
    C --> D["Couchbase Java SDK"]
    D --> E["KV Service / Query Service"]
    E --> F["bucket.scope.collection + indexes"]
    G["JDK + Spring Boot + Spring Data + SDK BOM"] --> C
    H["TLS + credentials + connection string"] --> D
    I["Couchbase Server RBAC"] --> E
    J["Testcontainer / staging representative server"] --> F
```

A proper strategy combines:

| Test Layer | Purpose | What Can Be Concluded? |
| --- | --- | --- |
| Authorization/domain unit tests | User A has no access to tenant B; DTO cannot pick actor or collection | Domain policy works on simulated inputs; **does not verify Server RBAC**. |
| Context/configuration tests | Beans, profiles, property binding, repository scans, credential providers selected | Spring context has expected wiring; **does not prove Server grants permissions**. |
| Couchbase integration tests | Real connection, KV/SQL++/CAS/TTL/transactions, and role allow/deny | Real infrastructure and mapping proof. |
| Multi-version compatibility tests | Multiple supported dependency/server image combinations | Regression behavior across tested combinations. |
| Preproduction smoke tests | Deployment TLS, network, roles, indexes, and keyspaces | Catches environment drift, using test data and least-privilege credentials. |

**Rule:** a test passes only when it observes the **exact expected outcome**. “An exception was thrown” is not proof that authorization worked; the exception could come from a stopped cluster, bad SQL++ syntax, missing index, or timeout.

## 2. Distinct Identities to Test Separately

A deployment may involve:

| Identity | Role | Should Never Be Granted |
| --- | --- | --- |
| Provisioning/migration operator | Creates buckets/scopes/collections/indexes and roles during bootstrap | Never use as the daily runtime service credential. |
| Application KV writer | Reads/writes entities in permitted collections | Full Admin, index administration if unneeded. |
| Application Query reader | SQL++ `SELECT` on permitted collections | Query `UPDATE`/`DELETE` if the app is read-only. |
| Background worker | Writes scoped to its delegated job | Wildcard access across all tenants/collections unnecessarily. |
| Test admin/setup | Provisions fixtures in isolated test environments | Must never “leak” into the app-under-test. |
| API user/tenant principal | Calls services per user permissions | Not a Couchbase Server credential directly controlled by clients. |

There are **two authorization layers**:

1. **Spring Security / business authorization:** Alice can confirm orders in tenant A, not tenant B.
2. **Couchbase RBAC:** the technical account used by the service holds KV/Query roles on designated collections.

Even if the Couchbase account can read all orders, the app must still enforce per-user ownership/tenancy. Conversely, passing business authorization will not save a KV call if the service credential lacks the right Server role.

## 3. Couchbase RBAC Separates KV from SQL++

Couchbase Server RBAC defines multiple roles, including:

| Intent | Role to Evaluate | What Cannot Be Inferred |
| --- | --- | --- |
| KV GET document | `data_reader` on target keyspace | Does not automatically permit SQL++ `SELECT`. |
| KV insert/upsert/replace/remove | `data_writer`, typically paired with read for read-modify-write | Does not automatically permit SQL++ `UPDATE`. |
| SQL++ `SELECT` | `query_select` on collection | Does not automatically permit KV GET/replace. |
| SQL++ `INSERT` | `query_insert` | Does not imply `UPDATE`/`DELETE`. |
| SQL++ `UPDATE` | `query_update` | Does not imply `SELECT`/`INSERT`. |
| SQL++ `DELETE` | `query_delete` | Does not imply KV remove. |
| Create/modify indexes | `query_manage_index` | Should not be granted at runtime when migrations provision indexes. |
| List indexes | `query_list_index` | Does not permit creating indexes. |
| Manage scopes/collections | `scope_admin` / Manage Scopes | Should not grant data read/write automatically. |

Exact role names and assignment scopes must be verified against your **running Couchbase Server version**. Certain query shapes may also require privileges on indexes or additional referenced keyspaces. This table is a starting point for **least-privilege** design, not a complete permission policy.

### Why KV Read Roles Are Insufficient for Repository Finders

`repository.findById(id)` normally uses key-based KV, whereas derived query `findByStatus("NEW")` normally uses Query Service / SQL++. If the credential only holds `data_reader`, `findById` may succeed while the SQL++ finder is denied even though the document exists.

This is a **mandatory negative test** because developing with Full Admin accounts hides missing roles. Query privileges must be granted on the exact collection referenced by the query, even when entity annotations point to the right scope and collection.

## 4. Role Assignment and Credential Management Rules

Couchbase roles can be scoped by bucket, scope, or collection. You should:

- Use dedicated application accounts per workload with independent policies.
- Scope privileges down to the collection level wherever possible.
- Separate provisioning roles from runtime roles.
- Use a secret manager or deployment environment injection; never commit passwords/connection secrets to Git or logs.
- Exercise both **allow paths** and **deny paths** using the exact credentials used in the production profile.
- Explicitly verify Query roles for repository methods executing SQL++.
- Test credential rotation and revocation, not only initial startup connectivity.
- Define a policy for user/role changes while SDK connection pools are live.

**Never turn a permission test into a script that creates a Full Admin account and hands it to the service for all tests.** Use test admin solely for setup/cleanup; when verifying permissions, create a separate client with the restricted account.

## 5. Least-Privilege Matrix Across Three Collections

Suppose:

```text
shop.commerce.orders
shop.operations.outbox_events
shop.private.payments
```

An order-confirmation service reads/writes orders, an outbox dispatcher reads/updates outbox, and neither may read payments.

| Actor | orders KV | orders SQL++ SELECT | outbox KV | outbox SQL++ SELECT | payments KV |
| --- | --- | --- | --- | --- | --- |
| `order-api` | Allow read/write | Allow `SELECT` if finder exists | Deny if app does not write outbox directly | Deny | Deny |
| `outbox-dispatcher` | Deny | Deny | Allow read/write | Allow `SELECT` if polling with SQL++ | Deny |
| `payment-service` | Deny or strictly scoped contract | Deny | Deny | Deny | Allow per responsibility |
| `setup-admin` | Provisioning in test-only environment | Optional per fixture | Provisioning | Provisioning | Provisioning |

This is an **illustrative security policy**, not a server RBAC declaration. For a transactional outbox written by `order-api`, `order-api`'s roles must align accordingly: you cannot both “deny all outbox writes” and expect order+outbox commits to succeed. Every cell in the matrix must reflect actual architecture.

## 6. Tests Must Prove Both Allow and Deny

A test suite matrix might include:

| ID | User/Credential | Operation | Expectation |
| --- | --- | --- | --- |
| RB01 | app reader | KV GET orders | Succeeds. |
| RB02 | app reader | KV UPSERT orders | Denied due to missing write role. |
| RB03 | KV reader lacking `query_select` | SQL++ `SELECT` orders | Denied due to missing Query privilege. |
| RB04 | Query-only reader lacking `data_reader` | KV GET orders | Denied due to missing KV privilege. |
| RB05 | app writer | GET/replace CAS orders | Succeeds when required roles are granted. |
| RB06 | app writer scoped only to orders | GET payments | Denied. |
| RB07 | `SELECT`-only account | SQL++ `UPDATE` orders | Denied. |
| RB08 | runtime app | `CREATE INDEX` | Denied when index management is separated. |
| RB09 | setup admin | `CREATE INDEX` on test collection | Succeeds. |
| RB10 | revoked service credential | KV/Query after permission change | Denied once new permissions take effect. |
| RB11 | tenant A app user | Service API updates tenant B | HTTP 403/domain error per policy; DB unchanged. |
| RB12 | same ID in two collections | SDK GET outside permitted scope | Denied; never falls back to default collection. |

Before running negative tests, run a **positive control**: confirm the same server/service is ready, keys exist, SQL++ is valid, and indexes are provisioned. If a negative test fails because the server is down, that is an **infrastructure failure**, not a security PASS.

## 7. Spring Boot Configuration: Endpoints and Buckets

A typical Spring Boot 3.x configuration:

```yaml
spring:
  couchbase:
    connection-string: "couchbase://127.0.0.1"
    username: "orders_app"
    password: "INJECT_VIA_SECRET_MANAGER"
  data:
    couchbase:
      bucket-name: "shop"
```

This is a **learning sample**: placeholder passwords are not real passwords; production must pull from a secret manager/secret mount and redact logs. When using TLS, configure schemes/certificates per Boot/SDK version and environment (Couchbase Capella typically uses `couchbases://`).

**Do not reuse Boot 3.x configuration assumptions to claim every property stays identical in Boot 4.x.** When upgrading, inspect configuration property metadata, migration guides, and integration tests. Properties documented in the deployed release's reference are the source of truth.

### Configuration Layers to Keep Distinct

- `spring.couchbase.*`: SDK connection details, authentication, cluster environment.
- `spring.data.couchbase.bucket-name`: bucket used by Spring Data auto-configuration when an SDK `Cluster` exists.
- `@Scope`/`@Collection` on entities or Template overrides: scope/collection routing.
- Index/Query Service: requires indexes and Query roles matching the SQL++ workload.
- Security policies: governed independently by Couchbase user roles and service-level authorization.

### Misconfigured Yet Still “Connectable”

If Bucket A and Bucket B both exist, a wrong-bucket config can still bootstrap cleanly. If two scopes both contain an `orders` collection, save/find through the same misrouted repository can self-pass. Tests must independently inspect **the exact target keyspace**, rather than merely asserting save-then-find succeeds.

## 8. Distinguishing Connection, Authentication, and Authorization Errors

| Error | Typical Symptom | Primary Oracle |
| --- | --- | --- |
| Wrong DNS/connection string | Bootstrap timeout / unreachable | Check endpoints, SDK diagnostics, network. |
| TLS missing CA or hostname mismatch | TLS handshake / certificate validation failure | Truststore, SANs, `couchbases://` scheme. |
| Wrong username/password | Authentication failure | Test with a known-good test credential; verify secret source. |
| Non-existent / inaccessible bucket | Bucket open/`waitReady` or operation failure | Admin/setup metadata + scoped credential. |
| Wrong scope/collection | `CollectionNotFound` / missing data / wrong target | SDK raw GET at exact keyspace + collection manifest. |
| Missing KV role | KV get/upsert denied | Role allow/deny tests. |
| Missing Query role | SQL++ finder permission error | Query-only vs KV-only tests. |
| Missing index | Query planner reports no usable index or needs scan role | Provision index first, inspect `EXPLAIN`/query error. |
| Changed converter/type alias | Mapping exception, entity missed by query | Raw JSON + versioned contract tests. |
| Wrong SDK/Spring dependencies | Linkage/class/method error or behavior drift | Resolved dependency graph + compatibility tests. |

**Important:** the SDK may intentionally avoid distinguishing certain auth and bucket-visibility failures for security reasons. Never write logic assuming “`AuthenticationFailureException` always means wrong password”. Examine service context, configuration, and test preconditions.

## 9. TLS and Certificates: Testing the Secure Connection Path

Use `couchbases://` for TLS connections with properly configured CAs/truststores. Couchbase Capella and self-managed Couchbase Server handle certificates differently; default trusted CAs vary by target and SDK version.

Maintain at least:

1. **Positive test:** connect with the provisioned certificate/truststore; verify KV reads and SQL++ queries succeed when roles allow.
2. **Negative test:** TLS connection with an invalid CA or mismatched hostname must fail per certificate verification policy.
3. **No-downgrade test:** environments requiring TLS must never silently fall back to non-TLS connections.
4. **Certificate rotation:** when CA/certs rotate, new clients connect cleanly and rotation runbooks exist.
5. **Secret safety:** never print private keys, passwords, or access tokens in CI logs or serialized exceptions.

Never use `trustAllCertificates(true)` or disable hostname verification as a “fix” for failing TLS tests and accidentally ship it to production. If a test environment uses a self-signed CA, **explicitly configure that CA in the test truststore**.

## 10. Wrong Bucket/Scope/Collection Must Be Caught by an Independent Oracle

Entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id private String id;
    private String status;
    @Version private long version;

    public OrderDocument() {}
    public OrderDocument(String id, String status) {
        this.id = id;
        this.status = status;
    }
    public String getId() { return id; }
    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }
    public long getVersion() { return version; }
}
```

Repository:

```java
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

Suppose the document ID is `it::route::<uuid>`. After `repository.save(entity)`, read raw KV via the SDK:

```java
String id =
    "it::route::" + java.util.UUID.randomUUID();

OrderDocument saved =
    orderRepository.save(
        new OrderDocument(id, "NEW")
    );

var expectedCollection = sdkCluster.bucket("shop")
    .scope("commerce")
    .collection("orders");

var result = expectedCollection.get(id);
var body = result.contentAsObject();

assertEquals("NEW", body.getString("status"));
assertEquals(saved.getVersion(), result.cas());
```

This is an **integration test body**, requiring a test cluster, repository, and JUnit imports. It checks the raw SDK keyspace **independently of the repository path**. Checking with `repository.findById(id)` alone allows two calls misrouted to the wrong scope to pass together.

### A Negative Routing Test

Seed the **same ID** in `shop.commerce.orders` and `shop.archive.orders_history` with different `status` values; verify the target repository/Template returns the status from the expected collection. Never reuse CAS from collection A as the version for B; CAS belongs to a document in a specific keyspace.

## 11. Custom Template Configurations and Multi-Bucket Setups

When multiple `CouchbaseClientFactory` or `CouchbaseTemplate` beans exist:

- Verify which bucket each Template targets.
- Test `withScope`/`withCollection` or the matching fluent API.
- Never assume `inScope("commerce")` switches the bucket bound to a Template.
- Test converters, custom conversions, callbacks, and auditing independently on each Template.
- Verify repository scanning uses the right operations/`templateRef` when customizing multiple repositories.
- Never reuse admin test contexts/beans on production paths with broad privileges.

**Successfully injecting a Template does not prove it uses the right bucket, credentials, or lifecycle callbacks.**

## 12. Query/Index: Separate Missing Permissions from Missing Indexes

The same query:

```sql
SELECT o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

can fail because:

- The user lacks `query_select`.
- Query Service is unavailable.
- The collection index is missing or not online yet.
- The server forbids unindexed sequential scans.
- The keyspace, alias, or SQL++ syntax is wrong.
- The query joins multiple keyspaces and one lacks privileges.

Testing sequence:

1. Provision keyspaces and indexes using the **setup identity**, not the runtime app.
2. Wait for index online / Query Service readiness—never arbitrary fixed sleeps.
3. Run the query with the setup identity to confirm SQL++ validity.
4. Run with the app identity holding `query_select`: assert success.
5. Run with a KV-only identity: assert **authorization failure**.
6. Run against the same entity/collection with an intentionally missing index in an isolated test: assert **query planner/index failure**, **never** conflating it with an RBAC failure.

Query Service tests must state expected scan consistency. Right after KV saves, SQL++ indexes can lag; `REQUEST_PLUS` helps tests read newly indexed data when required. However, it **does not create missing indexes** or fix missing privileges.

## 13. Smoke Tests with Least-Privilege Credentials

A post-deployment smoke test should:

1. Verify the service opens the bucket and targets the right scope/collection.
2. KV `GET` a harmless known fixture key if the app needs reads.
3. KV `INSERT/REPLACE` with a unique test key and clean up if the app needs writes.
4. Scoped SQL++ `SELECT` on the collection if the app uses finders.
5. Confirm the app does not run `CREATE INDEX` or manage users at runtime.
6. Confirm denied access to forbidden collections using a dedicated test account.
7. Verify TLS/CA/hostname and timeout budgets.
8. Verify events/auditing/@Version CAS if part of the release contract.

**Never run smoke tests that write real-looking data into production collections and call `deleteAll()` to clean up.** Use only permitted fixture prefixes and idempotent cleanup.

## 14. Testcontainers for Couchbase: Isolated, Reproducible Environments

Testcontainers provides a Couchbase module; basic form:

```java
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.utility.DockerImageName;

CouchbaseContainer container =
    new CouchbaseContainer(
        DockerImageName.parse(
            System.getProperty("test.couchbase.image")
        )
    ).withBucket(new BucketDefinition("shop_test"));
```

Example **targets Testcontainers 2.x** (packages/coordinates differ in 1.x); set system property `test.couchbase.image` to a CI-approved image tag. Start the container via `@Container`/`@Testcontainers` or a matching lifecycle.

**Never mix Testcontainers 1.x and 2.x imports.** Testcontainers 2.x uses `org.testcontainers:testcontainers-couchbase`; 1.x projects typically use `org.testcontainers:couchbase` and different packages. Manage versions via the Testcontainers BOM or aligned build constraints.

### Why Testcontainers Alone Is Insufficient for Real RBAC Testing

Test containers bootstrap with admin credentials to provision buckets/indexes/roles. If the Spring application uses **that same admin credential**, all negative permission tests become meaningless. RBAC tests must **create a restricted app account**, build a separate `Cluster` with that account, and test both allow and deny.

Provision real scopes/collections inside the container whenever entities use `@Scope/@Collection`; `withBucket(...)` creates only the bucket per module contract. Never assume scopes/collections exist automatically.

## 15. Spring Boot @ServiceConnection and @DynamicPropertySource

On supported Spring Boot/Testcontainers versions, `@ServiceConnection` supplies Couchbase connection details:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest(properties =
    "spring.data.couchbase.bucket-name=shop_test")
@Testcontainers
class CouchbaseConnectionIT {

    @Container
    @ServiceConnection
    static CouchbaseContainer couchbase =
        new CouchbaseContainer(
            DockerImageName.parse(
                System.getProperty("test.couchbase.image")
            )
        ).withBucket(new BucketDefinition("shop_test"));

    @Test
    void contextLoads() {
        // Test KV/Query operations separately after provisioning.
    }
}
```

This class is a **connection skeleton** and does not test roles, collections, or queries until provisioned. Spring Boot 3.x requires `spring-boot-testcontainers` and Testcontainers Jupiter. Boot 4 may reorganize test modules/imports; check your exact release/version.

If using `@DynamicPropertySource` instead of `@ServiceConnection`, bind the container's connection string, username, password, and bucket name for your version. **Never declare both and guess which wins**: `@ServiceConnection` can take precedence over standard properties, skewing expected test credentials.

## 16. Testing a Client with Restricted Credentials Independently

After setup creates a narrowly scoped RBAC user, construct a **separate SDK `Cluster`**:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;

Cluster limited = Cluster.connect(
    testConnectionString,
    "orders_readonly",
    testReadOnlyPassword
);

try {
    var orders = limited.bucket("shop_test")
        .scope("commerce")
        .collection("orders");

    var existing = orders.get(existingId);
    assertNotNull(existing.contentAsObject());

    // This must be denied because the credential is read-only.
    // Never assert just "any error": classify the authorization error.
    assertExpectedAuthorizationFailure(() ->
        orders.upsert(
            "it::deny::" + java.util.UUID.randomUUID(),
            JsonObject.create().put("status", "NEW")
        )
    );
} finally {
    limited.disconnect();
}
```

`assertExpectedAuthorizationFailure` is a **test-project helper**: it must verify that the exception/cause/error context returned by that SDK version represents a permission error, while positive controls prove the cluster and collection are ready. It is **not a built-in JUnit or Couchbase SDK API**.

Distinguish permission errors from authentication errors. A test expecting `AuthorizationFailureException` must never pass when the cluster is unreachable, the username is wrong, or the bucket hasn't been provisioned.

## 17. Helper Pattern to Classify Exceptions per SDK Version

In Couchbase Java SDK 3.x, many errors extend `com.couchbase.client.core.error.CouchbaseException`. Specific exceptions such as `AuthenticationFailureException`, `CasMismatchException`, `CollectionNotFoundException`, and query planning/authorization errors may surface directly or through Spring exception translation/wrapping.

Build a helper along these lines:

```text
expectAuthorizationDenied(operation):
    assert preconditions with setup identity
    execute with limited identity
    capture exception and its cause chain
    assert classified as permission-denied
    assert NOT classified as:
        timeout
        authentication failure
        missing collection
        syntax/index failure
    check no unexpected mutation in raw KV oracle
```

In repository tests, exceptions may pass through Spring Data exception translation. Do not assert full message strings containing host addresses, roles, or server-language substrings; messages vary across versions. When upgrading the SDK, check error codes/contexts and exception mapping before updating test expectations.

### Preventing “False Positives” with Postcondition Checks

After a negative write throws, use the setup/admin test identity to **read that key** and confirm no document was created or modified. If the write timed out ambiguously, reclassify it rather than claiming authorization denied. If the key was written despite expecting deny, that is a **security regression**.

## 18. Testing Credential Lifecycles: Rotation, Revocation, and Least Privilege

Testing “password works at startup” is insufficient. In production, secrets rotate, roles change, and client pools hold open connections.

Controlled test scenario:

1. Create a temporary account with read-only permissions on a test collection.
2. Confirm KV GET on a fixture key succeeds and mutations are denied.
3. Rotate the password via provisioning API with the setup identity—never touch production credentials.
4. Connect a **new SDK `Cluster`** with the new secret; confirm permissions remain intact.
5. Connect a new `Cluster` with the old secret; confirm authentication is rejected once the change takes effect.
6. Revoke the collection role and wait for RBAC propagation if needed; confirm operations are denied.
7. Verify whether the app reconnects/refreshes secrets per its deployment design or requires a planned restart.

Do not assume existing connections drop instantaneously upon role revocation; auth/authz caching and propagation timing depend on Server/SDK. Use explicit test timeouts, observe propagation, and **never use fixed sleeps** to assume outcomes.

### Testing the Least-Privilege Principle

Include a test proving the runtime service lacks Admin, Manage Scopes, or Query Manage Index roles. You can inspect assigned roles via the management API in a privileged setup step, while **never** running administrative queries with runtime credentials solely to prove lack of privilege.

## 19. Fault Injection: Misconfiguration Matrix

| ID | Intentional Misconfiguration | Expected Result | Must Never Be Confused With |
| --- | --- | --- | --- |
| CFG01 | Connection string points to non-existent host | Bootstrap/network failure | Authorization denied. |
| CFG02 | Wrong password | Authentication failure | Missing index. |
| CFG03 | Valid username, no KV role | KV permission failure | `DocumentNotFound`. |
| CFG04 | Has KV role, lacks `query_select` | SQL++ finder permission failure | Query syntax error. |
| CFG05 | Wrong bucket name | Bootstrap/bucket access failure per API | Unexplained timeout. |
| CFG06 | Non-existent scope | Keyspace/collection error | Real empty result. |
| CFG07 | Same-named scope in different bucket | Can misread if routing is wrong | Valid data just because IDs match. |
| CFG08 | Wrong TLS CA | TLS validation failure | Wrong password. |
| CFG09 | Non-TLS in TLS-required environment | Connection blocked by policy | App silently downgrading. |
| CFG10 | Query index not provisioned | Query planner/index error or scan role per config | Missing RBAC `query_select`. |
| CFG11 | Wrong document key prefix | KV NotFound in right collection | Repository mapping bug. |
| CFG12 | `@Scope/@Collection` not scanned properly | Reads/writes unintended collection | SDK/server lacking collection support. |
| CFG13 | Two `CouchbaseTemplate`s, wrong one injected | Writes to wrong bucket/keyspace | Transaction conflict. |
| CFG14 | Missing callback/auditing config | Audit metadata absent | Server failing to issue CAS. |
| CFG15 | Test bean profile leaks into production | Wrong actor/Clock/test keyspace | Spring Data schema bug. |

Never run intentional fault scenarios against production data or shared credentials. Use an isolated test profile/cluster, reset fixtures, change one variable at a time, and restore settings afterward.

## 20. Application Startup Alone Does Not Prove Operations Work

A Spring `ApplicationContext` can construct `Cluster`, `Bucket`, or repository beans without **executing** every KV/Query operation the app uses.

Therefore tests must step through all layers:

```text
Context starts
    |
    +--> Cluster can connect / bucket ready
    |
    +--> KV GET existing key
    +--> KV INSERT unique key + GET oracle
    +--> KV REPLACE with CAS / stale CAS
    |
    +--> SQL++ SELECT (permissions + index)
    +--> SQL++ UPDATE only if app requires DML role
    |
    +--> Repository mapped document
    +--> Converter, @Version, and auditing
    |
    +--> Tenant isolation and negative access
```

**Never treat an “UP” health indicator as proof that every collection and query route has permissions.** Health checks may test only one connection path while repository finders hit Query Service under separate roles.

### Avoid Triggering Writes During Startup

Smoke-test writes should use explicit test fixture/key prefixes and clear permissions. Never run `deleteAll()` or automatic `CREATE INDEX` during production startup just to ensure “the app is ready”. Index provisioning belongs in deployment/migration steps managed by an authorized operator.

## 21. Compatibility Is a Multi-Dimensional Matrix

An application stack must verify:

```text
JDK runtime / compiler target
   + Spring Boot release
      + Spring Framework release
         + Spring Data release train
            + spring-data-couchbase
               + Couchbase Java SDK
                  + Couchbase Server / Capella version
                     + Testcontainers + image / Test framework
```

Do not check only `spring-data-couchbase` and assume every other layer is compatible. A method may compile on SDK 3.x while needing a newer Couchbase Server feature/role; a Spring Boot test package may relocate across major releases; or a newer Spring Data release may require the corresponding Spring Framework generation.

**Rule:** prefer the Spring Boot BOM/release train for dependency selection; override the SDK or Spring Data only with documented compatibility, regression tests, and a rollback plan.

## 22. Historical Spring Boot / Spring Data / SDK Matrix Illustration

Spring Data Couchbase documentation lists version pairings for released lines:

| Spring Boot | Spring Data Couchbase | Reference Couchbase Java SDK Dependency |
| --- | --- | --- |
| **3.2.x** | **5.2.x** | **3.3.x** in Spring Data Couchbase 5.2 docs. |
| **3.3.x** | **5.3.x** | **3.6.x** in Spring Data Couchbase 5.3 docs. |
| **3.4.x** | **5.4.x** | **3.7.x** in Spring Data Couchbase 5.4 docs. |
| Newer lines | Resolve via actual release BOM | Never infer SDK versions from historical tables. |

These are **examples from past release docs**, not permanent support guarantees for every patch release. Some reference pages can lag behind newer releases; when migrating, inspect **resolved dependencies**, release notes, and the active SDK–Server matrix.

Do not mix Spring Data Commons 3.x/4.x, Spring Framework 6.x/7.x, and Boot major releases arbitrarily by pinning one transitive library alone.

### Server Support Is a Separate Dimension

Couchbase Java SDK classifies SDK–Server pairings:

- **Supported:** officially supported/QA'd under vendor policy.
- **Compatible:** tested/compatible, though possibly not fully recommended.
- **Unsupported:** outside official support scope.

Merely *connecting* to a server does not prove the combination is supported—especially for transactions, Query/Index features, collection-level RBAC, or TLS behavior. Consult the official matrix for your release and deployment date.

## 23. Inspect Resolved Versions Instead of Guessing from Build Files

The following commands are **guidance for learners/CI**, not commands executed while authoring this lesson:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-couchbase \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency java-client \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-data-commons \
  --configuration runtimeClasspath

./gradlew dependencies \
  --configuration runtimeClasspath
```

With Maven:

```bash
./mvnw dependency:tree
./mvnw help:effective-pom
```

Record the **resolved dependency graph** rather than reading only declared lines. BOMs, constraints, and transitives can resolve a different actual version than expected.

### Signs of Dependency Drift

- Two Couchbase SDK versions appear in the dependency tree.
- `spring-data-commons` is forced outside the release train.
- Spring Framework/Boot major versions are misaligned.
- Reactor Core/Jackson is overridden beyond the tested BOM.
- Testcontainers modules and core belong to different major versions.
- An unrelated dependency pulls in an unexpected SDK version.
- A CVE patch override was applied without running regression and integration tests.

Never fix errors by excluding all SDK transitives and adding an arbitrary version. Verify compilation, runtime linkage, and server features.

## 24. Version Fingerprint for Every Integration Test Run

Record an environment fingerprint in test reports:

```text
git commit / artifact digest
Java runtime version + vendor
Spring Boot / Spring Framework versions
Spring Data Couchbase / Commons versions
Couchbase Java SDK version
Couchbase Server version + edition
Testcontainers version
Docker image digest / approved tag
TLS mode
enabled services: KV, QUERY, INDEX, ...
RBAC fixture / index manifest version
bucket.scope.collection
test profile
```

**Never log** passwords, access tokens, private keys, credentialed URIs, or full configs containing secrets. When a test fails in CI yet passes locally, the fingerprint isolates Java patches, server images, Query Indexes, or roles immediately.

Use approved image tags or explicit digests in CI—never floating tags. During migrations, test both the current server version **and** the candidate to separate pre-existing issues from regressions.

## 25. Passing Compilation Does Not Prove Runtime Compatibility

Three distinct error groups:

| Group | Symptoms | How to Test |
| --- | --- | --- |
| Compile-time | Missing class/import, signature mismatch | Compile with exact BOM/JDK. |
| Runtime/linkage | `NoSuchMethodError`, `NoClassDefFoundError`, `AbstractMethodError` | Boot Spring context and run SDK/Repository operations. |
| Behavioral | Changed JSON mapping, CAS, TTL, query semantics | Contract tests with raw KV oracle and domain outcomes. |

Java SDK 2.x code uses different packages/exceptions from SDK 3.x. Treat the **Javadoc of the resolved version** as authoritative rather than copying snippets from guides for another version. Context startup alone is insufficient: some methods link only when callbacks, Queries, or transactions execute.

## 26. Spring Boot Major-Release Migrations

When upgrading Spring Boot/Spring Framework:

1. Read the major migration guide and Spring Data release notes.
2. Check minimum JDK, Gradle/Maven plugins, and Java toolchains.
3. Verify renamed or removed configuration properties.
4. Check auto-configured `Cluster`, `CouchbaseTemplate`, and `CouchbaseClientFactory`.
5. Check repository/entity scanning, auditing callbacks, and converters.
6. Check `@DataCouchbaseTest`, `@ServiceConnection`, and relocated package imports.
7. Check Spring Security principals/`ReactiveSecurityContext`.
8. Run regressions against both the current **and candidate** Server versions.
9. Prepare a rollback plan for indexes and document schemas.

Never assume Boot 3.x and Boot 4.x share identical test configuration APIs. Callback types in Spring Data Couchbase also evolve across versions—for example, mapping objects may use `Document` in older Javadoc vs `CouchbaseDocument` in newer releases. Tests must compile against the exact target version.

## 27. JSON Schema and Converter Compatibility

An integration test should check not only save/find, but also raw JSON and CAS:

```java
OrderDocument saved = orderRepository.save(
    new OrderDocument(id, "NEW")
);

var result = sdkCluster.bucket("shop_test")
    .scope("commerce")
    .collection("orders")
    .get(id);

var body = result.contentAsObject();

assertEquals("NEW", body.getString("status"));
assertEquals(saved.getVersion(), result.cas());
```

This **test fragment** uses the entity from Section 10, requiring fixtures, repository, SDK `Cluster`, and JUnit assertions. Add assertions for `@Field`, custom converters, `@TypeAlias`, date/time formats, and audit metadata where used.

### Legacy Documents

Legacy data tests cover:

- Old `_class`/type aliases and `schemaVersion` values.
- Different timestamp formats/timezones.
- Missing new fields and optional/null handling.
- Nested documents, arrays, and enum values.
- SDK-created JSON lacking type discriminators.
- Legacy documents lacking created/modified metadata.
- Expiry/TTL and custom conversions.

If mappings are no longer backward-compatible, write dedicated migration tests—never test migrations on production collections. Keep versioned golden JSON fixtures with volatile fields like CAS or live timestamps stripped.

## 28. @Version/CAS When Upgrading Framework or SDK

Couchbase maps `@Version` to **CAS**, not a counter.

- `@Version long` typically uses `0L` as the new-entity sentinel.
- `@Version Long` typically uses `null` as the new-entity sentinel.
- New entities may already carry an assigned ID.
- Partial SQL++ projections lacking CAS can make subsequent saves unsafe.
- Direct SDK writers do not automatically apply Spring Data optimistic locking.
- Never increment CAS with `version++`.

### Create–Edit–Conflict Test Flow

1. Create an entity with a preset ID and new-version sentinel.
2. Save → verify creation auditing.
3. Reload from repository and compare CAS against the SDK.
4. Load the same CAS into two independent writers.
5. Writer A saves successfully; writer B saves stale.
6. Confirm the optimistic locking error is properly classified, not treated as a generic timeout.
7. Read the raw document to confirm writer B did not overwrite it.
8. Modify the document via a direct SDK writer; verify a stale Spring Data save detects the CAS mismatch.

Do not assert identical wrapper exception classes across every release; Spring Data translates from SDK errors. Inspect causes/error contexts matching your dependency versions.

## 29. SQL++ Query Mapping, Type Discriminators, and Indexes

Derived queries may rely on discriminators/metadata aliases differently from raw SQL++ `SELECT` queries returning a few fields. Therefore:

- For report-only queries, use DTOs/projections.
- When materializing entities to re-save, queries must select ID/CAS metadata matching your version.
- Verify custom `@Query` definitions have accurate keyspaces, type filters, indexes, and Query privileges.
- Test field names after custom conversions.
- Include at least one SQL++ finder test whenever the service uses them; `findById` alone is insufficient.
- Test Query Scan Consistency to separate index lag from permission errors.

Example:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderQueryRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByStatus(String status);
}
```

This method needs Query Service, `query_select` role, and a matching index. The runtime app does not necessarily need permission to create indexes.

### Index Migrations

1. Provision indexes using the migration identity.
2. Confirm both old and new queries return expected results.
3. Verify query plans do not fall back to unapproved scans.
4. Confirm runtime identity has `SELECT` without `query_manage_index` when duties are separated.
5. Readiness checks detect building indexes rather than misreporting authorization failures.
6. Never execute SQL DDL to create indexes from tenant input.

## 30. Reactive, Auditing, TTL, and Transaction Regressions

| Feature | Test |
| --- | --- |
| `ReactiveCouchbaseRepository.save` | Publisher subscribed; document stored in right collection. |
| `@EnableReactiveCouchbaseAuditing` | Actor pulled from Reactor context; timestamps persisted cleanly. |
| `ReactiveAuditorAware` | Two concurrent subscribers never mix principals. |
| Reactive Template | Custom Template fires expected callbacks/auditing. |
| CAS | Two competing reactive writers suffer no lost updates. |
| TTL/expiry | Lifetime follows server policy; `preserveExpiry` honored where needed. |
| SDK transactions | Order + outbox commit/rollback; retry/ambiguous outcomes handled. |
| Spring transactions | Transaction manager/operator genuinely enlisted. |
| Direct SQL++ DML | Does not trigger Spring Data auditing automatically. |
| Candidate SDK/Server | Required features operate properly on target server. |

Use `StepVerifier` in tests; never call `block()` casually on production event loops. CAS retries must re-read, re-validate, and re-save rather than blindly retrying a stale entity.

## 31. Tenant Authorization: Test Both API and DB

Suppose Alice may write only to tenant Acme, while the Couchbase service credential can access multiple collections.

| Request | Expectation |
| --- | --- |
| Alice GETs own order in Acme | Succeeds. |
| Alice PATCHes own order in Acme | Succeeds when domain preconditions pass. |
| Alice PATCHes Globex order | 403/404 per policy; zero mutations. |
| Anonymous PATCHes order | 401/403; zero mutations. |
| Alice requests routing to Globex scope | Service refuses routing outside authorized scope. |
| Alice sends `createdBy=admin` or `tenantId=globex` in body | Untrusted fields ignored or rejected. |

Use Spring Security test utilities like `@WithMockUser`, `WebTestClient`, or authenticated test principals. **These test only the application layer** and do not prove Couchbase Server RBAC.

After a negative request, use the setup SDK identity to read the target document in the exact keyspace and assert **status, CAS, and audit fields remained unchanged**. If the API returns 404 instead of 403 to prevent resource enumeration, test per that security contract; what matters is zero data leaks and zero mutations.

## 32. Index Management Permissions: Separate Runtime from Provisioning

A common deployment trap: developer environments use Admin so the app creates indexes at startup; production uses least-privilege credentials and fails startup if DDL still runs.

Test design:

1. Create indexes via CI/migration identity holding `query_manage_index`.
2. Wait for index online / Query Service readiness.
3. Boot the app using a runtime identity lacking index-management roles.
4. Execute SQL++ finders using the index.
5. Assert runtime user **cannot** `CREATE`/`DROP INDEX`.
6. Record index manifest versions/query plans for critical queries.

If an app intentionally creates indexes at startup, either grant the required role deliberately or extract provisioning. In multi-replica deployments, avoid letting multiple app instances run uncoordinated DDL concurrently.

## 33. Coverage Matrix by Access Path

| Test Type | KV get | Repository save | SQL++ finder | SDK direct | Reactive | Transaction |
| --- | --- | --- | --- | --- | --- | --- |
| Wrong keyspace | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Authentication | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| RBAC deny | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Tenant isolation | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TLS | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Index absent | — | — | ✓ | Query only | Query branch | Query branch |
| CAS conflict | Read metadata | ✓ | Mapping | ✓ | ✓ | ✓ |
| Auditing | No auto-save | ✓ | Read mapping | Manual | ✓ | Transaction boundary |
| Type discriminator | Read mapping | ✓ | ✓ | ✓ | ✓ | ✓ |
| TTL | Read metadata | ✓ | Query semantics | ✓ | ✓ | Transaction policy |
| SDK/Server support | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

Checkmarks indicate coverage scope needed, not that one single test covers every case. Group suites by security risk and runtime feature to stay focused.

## 34. Designing a Non-Flaky CI Pipeline

```mermaid
flowchart TD
    A["Pull request"] --> B["Compile + unit tests"]
    B --> C["Context/property tests"]
    C --> D["Testcontainers integration"]
    D --> E["RBAC allow/deny + KV/Query"]
    E --> F["CAS/auditing/reactive/transaction"]
    F --> G["Approved compatibility matrix"]
    G --> H["Staging smoke/canary"]
```

**On every PR:** compile with exact BOM/JDK; auth/clock unit tests; context wiring; one standard Couchbase image with KV+Query and RBAC fixtures; core mapping/CAS/security tests.

**Nightly / pre-release:** candidate Server, candidate SDK versions, TLS/secret rotation, transaction fault injection, multi-tenant/multi-bucket, index/query plans, legacy JSON migrations.

**Flakiness governance:** use readiness checks for services/indexes, bounded backoff for eventual consistency where that is real semantics, and explicit timeouts. Never retry until a denied action turns into allow; never catch-all and pass. When CI lacks Docker, mark integration tests skipped per explicit policy—**never** claim real Couchbase was verified.

## 35. Minimum Test Plan: Preconditions, Operation, Oracle, Cleanup

Each integration test case should follow a uniform structure:

| Field | Example |
| --- | --- |
| **Preconditions** | Bucket/scope/collection provisioned, fixture key exists, roles assigned, Query Index ONLINE. |
| **Actor/credentials** | Read-only or writer app user scoped to specific collection. |
| **Operation** | KV GET, KV CAS replace, repository finder, or SQL++ `UPDATE`. |
| **Expected outcome** | Success, deny, stale CAS, or missing index—exactly one expected outcome. |
| **Independent oracle** | SDK raw GET or setup identity reading Server metadata/JSON. |
| **Cleanup** | Delete test key via setup identity on test cluster; never blanket `deleteAll`. |
| **Diagnostics** | Secret-scrubbed SDK error context, connection/SDK/Server versions. |

A negative test passes ONLY when:

- Positive controls confirm cluster/keyspace/indexes are ready.
- The intended restricted credentials were used.
- The operation failed for the **right reason**.
- Zero unauthorized mutations occurred on the server.
- No premature cleanup hid errors before the oracle inspected state.

### Test Isolation

Use unique document keys per test run with prefixes distinct from real business data. When parallel tests share a collection, keep data setup and cleanup independent; one test wiping all documents invalidates sibling tests.

## 36. Release Gate Matrix

| ID | Scenario | Must PASS Before Release? |
| --- | --- | --- |
| G01 | Dependency graph matches BOM/release train | Yes. |
| G02 | Java/toolchain meets required version | Yes. |
| G03 | TLS/hostname/CA and valid credentials | Yes. |
| G04 | KV read/write with least-privilege app account | Yes if workflow needs it. |
| G05 | Deny KV write with read-only account | Yes. |
| G06 | Query `SELECT` allowed with `query_select` | Yes if app uses SQL++. |
| G07 | Query `SELECT` denied with KV-only account | Yes. |
| G08 | Runtime account cannot create indexes | Yes when provisioning is separated. |
| G09 | Wrong bucket/scope/collection detected | Yes. |
| G10 | JSON mapping + legacy fixtures | Yes. |
| G11 | `@Version` CAS stale updates | Yes if app uses optimistic locking. |
| G12 | Create/update auditing | Yes if audit metadata is part of contract. |
| G13 | Tenant API deny causes zero DB mutations | Yes. |
| G14 | Reactive principal isolation | Yes if app uses reactive. |
| G15 | TTL/expiry policy regression | Yes if business relies on TTL. |
| G16 | Transaction rollback/ambiguous outcomes | Yes if workflow uses transactions. |
| G17 | Spring Data/SDK/Server candidate matrix | Yes before version upgrades. |
| G18 | Error translation accurately classified | Yes for critical failure paths. |
| G19 | Logging leaks zero secrets | Yes. |
| G20 | CI confirms integration tests actually ran | Yes. |

**Never make a test pass by ignoring exceptions or weakening expectations after flakiness.** Permission and tenant-isolation tests are security gates: if they cannot run, release policies must state the risk clearly rather than reporting PASS.

## 37. Symptom-Driven Diagnostic Runbook

### Case A: findById Passes, findByStatus Fails

1. Check whether the finder uses SQL++.
2. Verify `query_select` role on the target collection.
3. Verify Query Service and SQL++ syntax.
4. Check index existence, online status, and query plan.
5. Check type filters / mapping metadata.
6. If empty right after KV insert, check scan consistency / index lag.
7. Run SDK KV GET to inspect the raw document.

**Never slap on Full Admin immediately**; test the exact minimum required privilege.

### Case B: Dev Passes, Production Fails

1. Diff version fingerprints.
2. Compare credentials and roles **without exposing secrets**.
3. Compare connection schemes, TLS CAs, and hostnames.
4. Compare buckets/scopes/collections and index manifests.
5. Compare Query Service, cluster edition, and Server features.
6. Compare config profiles, auto-configuration, and custom Templates.
7. Run smoke tests using the right-roled app identity in a representative staging environment.

### Case C: Version Upgrade Compiles, Fails at Runtime

1. Print the resolved dependency graph and BOM; never guess from declared versions.
2. Check JDK runtime vs compile target.
3. Inspect exception causes: linkage, classpath, mapping, query, TLS, or permissions.
4. Run minimal startup + KV + Query tests against the old Server image.
5. Run the same suite against the candidate Server image.
6. Isolate dependency changes from Server changes.
7. If schema/index mutations were applied, evaluate rollback feasibility before downgrading.

### Case D: Security Test Passes Even Though Unauthorized Users Can Write

1. Check whether the test uses an admin `Cluster` or admin Spring credentials.
2. Verify the assertion checks the exact target keyspace.
3. Confirm negative tests assert permission errors rather than generic exceptions.
4. Check application-user authorization and Couchbase RBAC separately.
5. Read the document with the setup oracle to catch actual writes.
6. When `@ServiceConnection` is active, remember connection details may override properties the test thought it injected.

## 38. Implementation and Code Review Checklist

- [ ] Maintain an inventory of every app/worker and the exact keyspaces it accesses.
- [ ] Separate setup/admin credentials from runtime credentials.
- [ ] Scope each runtime identity's roles to bucket/scope/collection.
- [ ] Distinguish KV `data_reader`/`data_writer` from SQL++ `query_select`/`query_update`/...
- [ ] Exclude `query_manage_index` at runtime when indexes are provisioned externally.
- [ ] Test both allow and deny, not just the happy path.
- [ ] Back negative tests with positive controls and SDK oracles.
- [ ] Test API tenant authorization independently from Couchbase RBAC.
- [ ] Test credential rotation/revocation without logging secrets.
- [ ] Enforce TLS truststores, hostnames, `couchbases://`, and no-downgrade policies.
- [ ] Never use `trustAllCertificates` in production.
- [ ] Manage connection/bucket/profile configs via secret/deployment configuration.
- [ ] Verify Repositories/Templates target the right `bucket.scope.collection`.
- [ ] Test custom Templates, converters, and callbacks separately.
- [ ] Exercise both KV and SQL++ finders whenever the workload uses both.
- [ ] Provision and wait for Query Indexes before testing; separate index-creation roles.
- [ ] Select appropriate query scan consistency for read-after-write tests.
- [ ] Resolve and record the dependency graph in test reports.
- [ ] Maintain a JDK–Boot–Framework–Data–SDK–Server matrix.
- [ ] Align Testcontainers module/core and Spring Boot test integration versions.
- [ ] Never use floating image tags in critical CI pipelines.
- [ ] Maintain regression tests for golden/legacy JSON fixtures from older versions.
- [ ] Verify `@Version`/CAS and `@CreatedDate`/`@CreatedBy` stay accurate post-upgrade.
- [ ] Verify reactive subscriptions, Reactor context, and transactions where used.
- [ ] Test TTL/`preserveExpiry`/transactions against Server feature support.
- [ ] Account explicitly for direct SQL++/SDK calls bypassing callbacks.
- [ ] Include tests for bad credentials, wrong keyspace, missing index, and TLS failures.
- [ ] Classify errors accurately rather than catching all exceptions and passing.
- [ ] Never call `deleteAll()` against production for cleanup.
- [ ] Record secret-free environment fingerprints on test runs.
- [ ] Report unrun/skipped tests transparently instead of reporting PASS.
- [ ] Enforce rollback and compatibility gates before major upgrades.

## 39. Applied Questions

**Question 1.** Does an account with `data_reader` on `shop.commerce.orders` automatically run SQL++ `SELECT`?

**Answer:** No. `data_reader` is a KV privilege; Query Service requires Query roles such as `query_select`.

**Question 2.** A negative test for `orders.upsert(...)` throws a timeout. Does that prove RBAC blocked the writer?

**Answer:** No. You must classify the authorization error and confirm the server/keyspace is ready; timeouts prove nothing about permission enforcement.

**Question 3.** Why can repository save/find tests miss routing bugs?

**Answer:** Two operations pointing to the same wrong collection can pass together. Read independently with the Java SDK at the exact target keyspace.

**Question 4.** Should you grant Full Admin to the app-under-test for convenient index setup?

**Answer:** Not when testing RBAC. Provision with a setup identity and test with a least-privilege runtime identity.

**Question 5.** Does a Boot app starting cleanly prove SQL++ finders work?

**Answer:** No. Query Service, indexes, and Query privileges are often exercised only when the finder executes.

**Question 6.** After upgrading Spring Data, CAS values no longer increment like a counter. Is that a bug?

**Answer:** No. CAS is an opaque token issued by Couchbase; there is no guarantee of +1 increments per mutation.

**Question 7.** Does a passing `@WithMockUser` test prove collection-level Couchbase RBAC?

**Answer:** No. It tests application-layer security; server RBAC requires SDK/Repository integration with restricted credentials.

**Question 8.** When `@ServiceConnection` is used, why might username/password properties in a test be ignored?

**Answer:** `ServiceConnection` supplies `ConnectionDetails` with higher precedence than standard Boot properties; verify which identity actually connects.

**Question 9.** Should TLS handshake errors be fixed by disabling certificate verification?

**Answer:** No. Trust the right CA/hostname, verify chains and TLS schemes, and never disable verification in production.

**Question 10.** If Testcontainers runs with an admin account, are permission tests meaningful?

**Answer:** Not if the app-under-test also uses admin. Provision a restricted account and test allow/deny with it.

**Question 11.** Why test legacy JSON after upgrading converters?

**Answer:** Older documents may use different aliases/date formats, missing fields, or nested conversions; reading/saving them can lose data or fail mapping.

**Question 12.** Aside from RBAC, why might a SQL++ query right after insert return empty?

**Answer:** Index lag, scan consistency, type discriminators, missing index, or wrong query filters/keyspace. A raw KV oracle distinguishes them.

**Question 13.** Should a cluster-wide index permission be granted when querying only one collection?

**Answer:** No. Scope privileges tightly by keyspace and separate setup/migration from runtime.

**Question 14.** When upgrading the Couchbase SDK, which failure classes should be tested?

**Answer:** Authentication/authorization, not-found, index/query failures, CAS conflicts, ambiguous timeouts, TLS, and transaction outcomes per SDK version.

## 40. Suggested Practice Exercises

Build a mini project with two collections:

```text
shop_test.commerce.orders
shop_test.private.payments
```

**Exercise A — RBAC.** Provision user `orders_reader` with KV read on `orders` and zero write/query roles. Verify `GET orders` passes, `UPSERT orders` denies, `SELECT orders` denies, and `GET payments` denies. Then grant `query_select` strictly on `orders` and verify the finder passes.

**Exercise B — Misconfigurations.** Run the suite with a wrong bucket name, non-existent scope, bad TLS CA, and missing index. Write a helper classifying error classes and contexts. Never pass a test simply because some exception occurred.

**Exercise C — Keyspace.** Seed the same ID in both collections with different statuses. Repository `save` → SDK raw GET verifies the right collection. Write a negative test with a misrouted Template and confirm the oracle catches it.

**Exercise D — Versions.** Run the suite under BOM-managed versions and a vendor-supported candidate. Save version fingerprints and compare raw JSON, CAS, query results, TLS, and role behavior.

**Exercise E — Reactive/CAS.** Two distinct principals save concurrently via the reactive repository; assert auditing never mixes actors. Two writers read the same CAS; one stale writer must be rejected and raw server state preserved.

**Completion criteria:** the test suite clearly classifies every failure as **authn**, **authz**, **configuration/keyspace**, **query/index**, **version/linkage**, **concurrency**, or **infrastructure**. Any unclassified error must fail the suite with actionable diagnostics rather than faking a security PASS.

## 41. Conclusion

Testing **access permissions** in Spring Data Couchbase requires separating **Couchbase Server RBAC** from **application authorization**, and distinguishing KV roles from SQL++ roles. Testing **misconfigurations** must simulate wrong endpoints, credentials, TLS, buckets, scopes, collections, Query Indexes, and Template routing—using raw SDK oracles and precise error classification to prevent false positives.

Testing **version compatibility** must verify both the **Java–Spring Boot–Spring Data–Java SDK–Couchbase Server** dependency graph and real runtime behavior: document mapping, CAS, auditing, TTL, transactions, and reactive pipelines. Rely on BOMs and supported compatibility matrices rather than guessing version mixes.

A release is trustworthy only when **both positive and negative tests enforce clear preconditions**, skipped checks are reported honestly, and data/operations are verified in the **exact `bucket.scope.collection`** under least-privilege credentials.

## References

1. [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html): distinguishing `data_reader`, `data_writer`, and SQL++ Query roles across bucket/scope/collection scopes.
2. [Couchbase Server — Manage Users and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html): creating users/groups and RBAC scopes.
3. [Couchbase Server — RBAC REST API](https://docs.couchbase.com/server/current/rest-api/rbac.html): role assignment and account provisioning.
4. [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html): Couchbase connection config, bucket auto-configuration, repository scanning.
5. [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `CouchbaseConnectionDetails`, service connection precedence.
6. [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer` and `BucketDefinition` (check 1.x/2.x alignment).
7. [Spring Data Couchbase — Installation and Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html): Spring Boot/Spring Data/SDK compatibility examples and dependency setup.
8. [Couchbase Java SDK — Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html): SDK–Server and Spring Data Couchbase matrix.
9. [Spring Data Commons — Dependencies](https://docs.spring.io/spring-data/commons/reference/dependencies.html): release train/BOM.
10. [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): TLS, `couchbases://`, certificates, and network resolution.
11. [Couchbase Java SDK — Error Codes](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): error categories, timeouts, authentication/authorization, and service errors.
12. [Spring Data Couchbase — Mapping Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version`, CAS, auditing, mapping.
13. [Spring Data Couchbase — Scope/Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): keyspace routing with repositories/Templates.
14. [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): transaction APIs and constraints to test.
15. [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): runtime JDK/Framework/Gradle/Maven requirements per Boot release.
