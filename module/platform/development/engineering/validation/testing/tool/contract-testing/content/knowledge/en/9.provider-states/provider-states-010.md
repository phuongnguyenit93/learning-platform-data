# Limiting Access Permissions of the State-Preparation Mechanism

In Pact provider verification, an interaction is meaningful only when the provider is in the right precondition. If Order Service expects Inventory Service to return `409/INSUFFICIENT_STOCK`, the verifier must set a SKU's stock to 0 before sending the request. This is typically performed by a **`@State`-annotated provider state handler**; when the verifier runs remotely, a **state-change endpoint** or equivalent fixture-setup mechanism may be needed.

The ability to create, delete, and mutate test data is useful, yet also a sensitive privilege. A handler can alter inventory, accounts, user permissions, idempotency keys, or order statuses. Using a high-privilege shared database account, exposing setup endpoints to public networks, or letting Pact artifacts specify arbitrary SQL can turn a testing helper into an uncontrolled access path.

**Lesson objective:** design provider state preparation according to the **least privilege** principle, restrict environments and mutable resources, separate verifier permissions from consumer permissions, protect test data, verify security boundaries, and govern these permissions in CI/CD. Examples use Java/Spring Boot, Pact JVM, Pact Broker, and an Inventory Service with a reservation API.

## 1. What is a provider state and what can it do?

A consumer can describe an interaction:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact insufficientStock(PactDslWithProvider builder) {
    return builder
        .given("SKU-901 has no available stock")
        .uponReceiving("a reservation request when stock is exhausted")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-901")
            .integerValue("quantity", 2))
        .willRespondWith()
        .status(409)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "INSUFFICIENT_STOCK"))
        .toPact();
}
```

`given(...)` declares a condition required **before provider verification issues the request**. It does not alter the database itself. On the provider side, the team owning Inventory Service maps this state name to a controlled setup function, for example:

```java
@State("SKU-901 has no available stock")
void noAvailableStock() {
    inventoryFixture.setAvailable("SKU-901", 0);
}
```

Here `inventoryFixture` is a project-built test utility; `@State` belongs to the Pact provider integration, while the method name and fixture operations are chosen by the provider team.

**Critical trust boundary:** A Pact artifact may **request a state already supported by the provider**, but must never have authority to define new code, SQL statements, or permissions on the provider. The provider owner must control **which states are allowed, with what parameters, in which environment, and under what identity**.

Three roles must stay separated:

| Role | Permitted actions | Actions that should be disallowed |
|---|---|---|
| **Consumer author** | Write Pact interactions and needed state names/parameters | Running arbitrary SQL, unlocking production, or creating admin accounts |
| **Provider verifier** | Read Pact, request valid state setup, send requests, verify responses | Accessing all databases, bypassing authorization, calling unrelated admin APIs |
| **Provider state handler/fixture** | Set up exact authorized test data | Modifying other tenants' data, wiping whole systems, accessing production secrets |

Treat state setup as a **write-privileged surface** requiring governance like migrations or test-data management, not a harmless utility.

## 2. Data flow and trust boundaries

```mermaid
flowchart TD
    A[Consumer code + Pact interactions] --> B[Pact Broker / Pact file]
    B --> C[Provider verifier CI]
    C --> D{State name and params allowed?}
    D -->|No| X[Fail closed: reject setup]
    D -->|Yes| E[Provider state handler]
    E --> F[Test-only fixture service]
    F --> G[(Isolated database / broker)]
    C --> H[HTTP request per Pact]
    H --> I[Real provider application]
    I --> G
    I --> J[Actual HTTP response]
    J --> C
```

This flow spans two distinct privilege planes:

- **Test control plane:** loading Pacts, requesting state preparation, seeding data, cleaning up data, and publishing results.
- **API data plane:** sending requests like a normal client and verifying responses, including the API's own authentication/authorization.

Never use the administrative privileges of state setup as the identity for the HTTP request under verification. For example, a state handler may seed a reservation owned by `tenant-order-test`, yet the verifier must still send requests with an appropriate principal/role to test real API authorization. If every request runs as a test superuser, the `403 Forbidden` branch may never get tested.

### 2.1. Two state-setup deployment models

**Model A — In-process handler inside the test JVM:** JUnit Jupiter provider verification boots the Spring Boot test context, invokes `@State` methods directly within the test JVM, and sends HTTP requests to the provider on a test port. This is usually simpler because no setup endpoint needs to be exposed over HTTP.

**Model B — Remote setup:** the verifier runs in a separate process/container or the provider runs in an independent test environment. A state-setup mechanism over HTTP, messaging, or jobs may prepare data. This introduces a new network surface requiring identity, authorization, network access, and endpoint lifecycle controls.

Whenever Model A meets your needs, **do not add a remote setup endpoint** merely for convenience. Shrinking the attack surface is an effective way to enforce least privilege.

## 3. Threat model: what can go wrong with overly broad permissions?

| Risk source | Excessive permission | Possible consequence | Priority control |
|---|---|---|---|
| Unexpected Pact state name/params | Handler executes dynamic actions from strings | Unintended data access/deletion | State name allowlist, schema, parameter validation |
| CI runner uses DB admin account | Access across all schemas/databases | Modifies/deletes out-of-scope data | Dedicated test account, minimal grants |
| Public state endpoint | Anyone with URL can trigger setup | Resets data, creates users, alters state | Never deploy to production; private network + strong auth |
| Test and production share credentials | Setup accidentally connects to production | Production data incident | Separate accounts, secrets, endpoints, infrastructure |
| Unscoped tenant in state handler | Can mutate any tenant | Cross-tenant data leak or corruption | Fixed test tenants, row isolation, ownership checks |
| Cleanup uses whole-table `DELETE` | Overly broad permission and scope | Wipes another job's test data | Delete by namespace/run ID, dedicated environments |
| Pact/CI logs contain secrets | Credential leaks in artifacts/logs | Unauthorized access to other systems | Redaction, secret managers, artifact access controls |
| Provider state bypasses API auth | Test requests always treated as admin | False confidence on `401/403` | Keep real security chain, separate test identities |
| Ungoverned Broker/Pact artifacts | Unknown state names and untrusted inputs | Triggers bugs or uncontrolled mutations | Pin contract versions, review, fail unknown states |

The risk surface is not limited to network endpoints. A `@State` method running purely inside a test JVM can still cause damage if the test runner holds network reachability and credentials to the wrong environment.

## 4. Applying the least privilege principle to provider states

A secure design should satisfy **five simultaneous limits**:

1. **Purpose limitation:** each state prepares only the precondition needed for a specific interaction group; provide no general-purpose admin tool.
2. **Environment limitation:** operates strictly in designated test environments, never gated solely on a client-supplied `X-Test-Mode` header.
3. **Resource limitation:** modifies only required test tables, rows, topics, queues, or tenants.
4. **Identity and lifetime limitation:** uses dedicated identities/credentials, short-lived tokens, and privileges scoped to the CI run where possible.
5. **Observability and recovery limitation:** minimal audit trail, cleanable data, and verification failures leave no uncontrolled shared state behind.

An easy rule of thumb:

> State setup needs enough privilege to **create the exact test context**, and zero privilege to **alter behavior or data outside that context**.

For instance, testing out-of-stock only needs setting `available=0` for one SKU in a test tenant. It does not need a superuser account able to edit prices, customer profiles, roles, or payment tables.

## 5. Letting the provider own the allowed state list

Never build a dynamic dispatcher that reads a state name and invokes arbitrary methods/SQL based on that string. Instead, write explicit handlers managed in the provider repository:

```java
@State("SKU-901 has no available stock")
void noStock() {
    fixture.resetReservationsFor("tenant-pact", "SKU-901");
    fixture.setAvailable("tenant-pact", "SKU-901", 0);
}

@State("SKU-901 has five units available")
void enoughStock() {
    fixture.resetReservationsFor("tenant-pact", "SKU-901");
    fixture.setAvailable("tenant-pact", "SKU-901", 5);
}
```

This brings three benefits: state names clearly convey meaning, mutations are reviewable in code, and a Pact cannot demand a new unapproved state and silently run arbitrary code.

**Unknown states must fail verification.** Never map unrecognized state names to a "default no-op success" because tests could run against wrong data and report false positives.

### 5.1. Avoid "execute anything" setup APIs

Designs to **avoid**:

```json
{
  "action": "executeSql",
  "sql": "DELETE FROM reservations",
  "database": "any"
}
```

Or:

```json
{
  "state": "run-command",
  "params": {
    "command": "some shell command"
  }
}
```

State handlers must never turn inputs from Pact artifacts into SQL/shell execution, file paths, or admin commands. Even if the Broker is internal, artifacts pass through many authors, branches, and CI systems; treat fields supplied by another party as **limited-trust data**.

## 6. Provider-state parameters: input data is not a blank check

Pacts can describe parameterized states, for example:

```json
{
  "name": "stock level for test SKU",
  "params": {
    "sku": "SKU-901",
    "available": 0
  }
}
```

Parameters help reuse handlers. Yet if a handler accepts `sku`, `tenant`, or `available` directly and writes to the database without bounds, an unexpected Pact could mutate arbitrary SKUs or set stock to negative/extreme values.

Java example following **validate-before-write**, using a project-provided fixture API:

```java
@State("stock level for test SKU")
void setStockLevel(Map<String, Object> params) {
    Object skuValue = params.get("sku");
    Object availableValue = params.get("available");

    if (!(skuValue instanceof String sku)
            || !sku.matches("SKU-TEST-[0-9]{1,5}")) {
        throw new IllegalArgumentException(
            "Only dedicated test SKUs are allowed");
    }

    if (!(availableValue instanceof Number amount)
            || amount.intValue() < 0
            || amount.intValue() > 20
            || amount.doubleValue() != amount.intValue()) {
        throw new IllegalArgumentException(
            "Invalid test stock quantity");
    }

    fixture.setAvailable(
        "tenant-pact", sku, amount.intValue());
}
```

Key ideas:

- **Do not take tenant from Pact params** without an authorized, verified reason; use a fixed test tenant.
- Restrict SKUs to a test namespace so real product codes cannot be updated.
- Enforce range and type bounds on quantity.
- Reject any invalid value loudly instead of rounding or substituting a "default".
- Fixture operations accept only vetted fields.

This illustrates Pact JVM `Map` state params; deserialized numeric types may vary across versions. In real projects, convert types explicitly, reject `NaN`/Infinity/overflow, and use proper DTO/test-fixture validators. When dynamic parameters are unnecessary, the fixed handlers in the previous section are **simpler and safer**.

## 7. Database accounts for state setup: separate from admin and production

One design approach uses a pre-created **dedicated test database/schema**, granting fixtures only needed credentials. In the test pipeline:

- Account `inventory_app_test`: normal runtime privileges for the provider application.
- Account `inventory_fixture_writer`: privileges to modify only the exact test tables/rows needed for state setup.
- Account `inventory_migration_test`: schema migration privileges when provisioning the test environment; do not keep this in the verification runtime if unneeded.
- **Zero production credentials** in any of the accounts above.

Illustrative matrix:

| Principal | Permissions to grant | Permissions to avoid |
|---|---|---|
| `inventory_fixture_writer` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` on required fixture tables in test DB | `CREATE DATABASE`, `DROP SCHEMA`, user/role changes, production access |
| `inventory_app_test` | Normal application runtime grants on test DB | Admin privileges or access to other schemas |
| `inventory_migration_test` | DDL needed during provisioning | Being used as the state handler's default datasource |
| Verifier process | Invoke allowed handlers/state endpoints | Full-privilege DB credentials if unnecessary |
| Consumer CI | Run Pact mock and publish contracts | Connecting to provider DB or internal setup endpoints |

Exact role/grant setup differs across PostgreSQL, SQL Server, and MySQL. Do not run `GRANT ALL PRIVILEGES` for convenience; identify the exact tables fixtures touch and grant only those rights.

### 7.1. Least privilege also applies at the row level

`UPDATE inventory` on a test table is still broad if multiple jobs share that table. You can add:

- Per-job test tenants/namespaces.
- Allowed prefixes on test SKU numbers.
- Row-level security where database and architecture support it.
- Data keyed by test run ID.
- A dedicated DB container per pipeline.
- Purpose-built fixture methods instead of handing raw `JdbcTemplate` to every handler.

The strongest defense is usually a **disposable isolated data environment** paired with credentials valid solely inside that environment.

### 7.2. Never casually restore production backups

Real customer data must never be copied raw into verification environments. If realistic structure is needed, use synthetic datasets or properly anonymized data governed by data-management policies. Pact interactions and logs must also contain no PII, tokens, or real passwords.

## 8. Fixture services with a narrow mutation surface

One way to limit privileges in code is having `@State` handlers call a **specialized fixture API** rather than general-purpose admin repositories.

Spring test-source-set example skeleton:

```java
@Component
final class InventoryTestFixture {

    private static final String TENANT = "tenant-pact";

    private final JdbcTemplate jdbc;

    InventoryTestFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void setAvailable(String sku, int available) {
        if (!sku.matches("SKU-TEST-[0-9]{1,5}")
                || available < 0 || available > 20) {
            throw new IllegalArgumentException(
                "Out-of-scope provider-state mutation");
        }

        int updated = jdbc.update(
            "UPDATE test_inventory " +
            "SET available = ? " +
            "WHERE tenant_id = ? AND sku = ?",
            available, TENANT, sku
        );

        if (updated != 1) {
            throw new IllegalStateException(
                "Test inventory row is not available");
        }
    }
}
```

The example assumes table `test_inventory` already exists and is seeded in the test DB. `JdbcTemplate` uses parameter binding for values rather than string-concatenating parameters into SQL. If 0 or more than 1 row updates, the fixture fails loudly instead of silently ignoring or mutating out-of-scope rows.

**Note:** prefix checks in Java are only one defensive layer; credentials, databases, and tenants must still be isolated. Never assume `sku.startsWith("SKU-TEST-")` protects production if the DB connection account has broad write rights.

Real applications may need to reset related reservation rows, seed stock before updating, or run in suitable transactions. Each such operation needs a narrowly scoped dedicated method, never an open `executeAnything(...)` API.

## 9. Configuring Pact provider verification in the same test JVM

In simple cases, JUnit Jupiter invokes `@State` handlers during verification. Test skeleton:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("InventoryService")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryTestFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(
                new HttpTestTarget("localhost", port)
            );
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-TEST-901 has no available stock")
    void unavailable() {
        fixture.setAvailable("SKU-TEST-901", 0);
    }

    @State("SKU-TEST-901 has five units available")
    void available() {
        fixture.setAvailable("SKU-TEST-901", 5);
    }
}
```

This skeleton assumes a registered fixture bean in the test context, real provider controller, seeded test database, and matching Pact interactions. `@PactFolder` illustrates local contract delivery; when using Pact Broker, configure Broker sources and selectors separately.

Boundaries in this approach:

- `@State` handlers are written by the **provider team** inside the test class.
- The verifier only picks **an already registered state** by name and sends the request per Pact.
- The fixture may mutate only the test DB within defined constraints.
- Provider requests go through `HttpTestTarget`, never returning fake responses from fixtures.
- No public HTTP state-setup endpoint needs to be exposed.

A green test only means something under the right provider configuration, test data, and executed interactions. JUnit reporting "0 tests" or missing provider state handlers must never count as passing verification.

## 10. When is a remote state-change endpoint required?

Some architectures cannot run `@State` in the same JVM as the provider—for instance, when the verifier runs in a separate container while the provider deploys to an isolated test environment. Teams may then need an endpoint or service orchestrating fixture setup.

Illustrative **example protocol**, not a mandatory standard Pact endpoint across every stack:

```http
POST /internal/test-support/provider-state HTTP/1.1
Content-Type: application/json
Authorization: Bearer <short-lived-ci-credential>

{
  "state": "SKU-TEST-901 has no available stock",
  "params": {},
  "action": "setup"
}
```

Some Pact verifier tools support configuring a state-change URL or corresponding callback, yet endpoint names, body schemas, authentication, and setup/teardown invocations depend on the tool/version. Check the **actual configuration capabilities of your verifier**; never ship an example endpoint into production assuming every Pact tool calls it.

To be designed safely, such an endpoint must simultaneously:

1. **Exist only in isolated test environments.** When feasible, keep it out of production builds/deployments altogether.
2. **Be reachable only via private network** or loopback if co-hosted; never expose it on public ingress.
3. **Require dedicated authentication and authorization** for identity `pact-state-setup`, avoiding hardcoded long-lived secrets.
4. **Accept only defined POST/operations**, exposing no arbitrary shell/SQL/URL APIs.
5. **Accept only pre-registered states and params**, validating inputs and bounding sizes.
6. **Mutate only test-namespace resources**, using least-privilege DB/broker accounts.
7. **Enforce rate limits, timeouts, and auditing**, preventing unbounded control by a verifier.
8. **Fail closed** on missing auth, unregistered states, out-of-range inputs, or non-test environments.

**An "internal" endpoint is not automatically safe.** If reachable from every pod in a cluster, a compromised service could invoke it. NetworkPolicy/security groups and application-level authorization must work together.

## 11. Never grant setup privileges via a client-supplied header

A dangerous anti-pattern:

```java
// Example to AVOID:
if ("true".equals(request.getHeader("X-Test-Mode"))) {
    bypassAuthorization();
    resetInventory();
}
```

Any client able to send that header can trigger elevated privileges if that code runs in an environment with matching routes. Nor should you rely solely on `spring.profiles.active=test`, since a deployment misconfiguration could enable that profile unintentionally.

Safer strategies:

- Keep state setup in the **test source set**, test-only containers, or a service deployed strictly in testing infrastructure.
- Enforce deployment policy checks confirming production artifacts **contain no** setup routes/admin beans where architecture allows.
- If sharing the same artifact is unavoidable, layer defenses: deployment-controlled profiles, private networks, dedicated identities, state allowlists, and test-only DB credentials.
- Keep the production API's security filter chain active for Pact verification requests that genuinely verify authentication/authorization.

### 11.1. Boundary between setup privilege and request identity

Suppose a consumer test expects:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"code":"ACCESS_DENIED"}
```

The state handler may create a reservation owned by `tenant-pact`. However, the HTTP request hitting the provider must carry an identity **unauthorized to view** that reservation so the security layer genuinely returns `403`. If the verifier passes the fixture writer's credentials or bypasses authorization, the test may return `200` and stop testing the real behavior.

Separation:

| Identity type | Permitted | Disallowed |
|---|---|---|
| **State setup identity** | Creating/setting fixtures in test DB or calling setup endpoint | Acting as principal for all user requests |
| **Authenticated test user** | Calling APIs under a specific role | Mutating fixtures directly, escalating roles |
| **Unauthenticated request** | Testing 401/challenges | Receiving secrets or privileges from test framework |
| **Broker CI identity** | Reading Pacts/publishing results within scope | Accessing databases or admin endpoints unnecessarily |

If the API requires JWTs, use dedicated test issuers/keys and tightly scoped claims in the test environment. Never embed production signing keys or real user tokens in Pact artifacts.

## 12. Keeping authorization tests meaningful

Some teams resolve unexpected `401/403`s during provider verification by disabling Spring Security completely in tests. That is acceptable **only if security lies completely outside the boundary being verified and has separate tests**, and must never be cited as proof that the provider meets authorization contracts.

Examples of interactions worth verifying:

| Provider state | Request identity | Expected response |
|---|---|---|
| Reservation exists in tenant A | Tenant A principal with read role | `200` and valid body |
| Reservation exists in tenant A | Tenant B principal | `403` or `404` per resource-hiding policy |
| Reservation exists | No credentials | `401` if endpoint requires auth |
| Reservation does not exist | Authorized principal | `404` |
| Stock equals 0 | Principal authorized to reserve | `409/INSUFFICIENT_STOCK` |

State setup only prepares the resource. The decision on whether it may be read/modified remains with the provider's security/domain logic when the verifier sends the request.

**Never** accept a `200` for Principal B and edit the Pact to "match implementation". If the contract mandates tenant isolation, returning `200` is a security vulnerability to fix in the provider or test wiring.

## 13. Multi-tenancy: scoping resources by owner and namespace

For multi-tenant APIs, a state like "reservation exists" lacks critical info. At minimum, specify:

- Which tenant owns the reservation.
- Which tenant the request principal belongs to.
- Which test owns the dataset and idempotency key.
- Which tenants the state handler is permitted to seed inside.

Meaningful state name example:

```text
reservation res-test-901 belongs to tenant-pact-a
```

And the fixture permits only registered test tenants:

```java
private static final Set<String> ALLOWED_TENANTS =
    Set.of("tenant-pact-a", "tenant-pact-b");

void prepareReservation(String tenant, String reservationId) {
    if (!ALLOWED_TENANTS.contains(tenant)
            || !reservationId.startsWith("res-test-")) {
        throw new IllegalArgumentException(
            "Out-of-scope reservation fixture");
    }

    fixtureRepository.createOrReplaceTestReservation(
        tenant, reservationId);
}
```

The snippet assumes the repository uses parameterized queries and a restricted test datasource. In real multi-tenant systems, add **row-level security**, separate schemas, or separate databases so protection holds even if application checks are missed.

A good suite checks not only that "tenant B cannot read A's data" but also that state setup **cannot create test data outside allowed tenants**.

## 14. Cleanup must also carry restricted permissions

Teams often write state handlers intending:

```text
Before each interaction:
  TRUNCATE inventory
  INSERT known data
```

While simple, this is dangerous on shared DBs or namespaces: it can wipe another interaction's data and demands broader DDL/locking privileges than necessary.

Cleanup strategies in order of preference:

1. **Ephemeral test database/container per pipeline:** discard the entire environment when the job ends; simple scoping.
2. **Dedicated namespace/tenant/test run:** delete only rows matching the job's `test_run_id` or tenant.
3. **Idempotent state:** update exact controlled test records, e.g., `SET available=0 WHERE tenant_id=? AND sku=?`.
4. **Controlled teardown:** if tooling supports teardown callbacks, delete only resources created by the invocation; still handle skipped teardown on crashes.
5. **TTL/garbage collection:** sweep orphaned test resources by ownership and age rather than running blanket deletes.

Teardown is never an absolute guarantee: processes get killed, networks drop, or verification crashes mid-way. Maintain environment-level isolation/cleanup rather than trusting `@AfterEach` or post-test callbacks alone.

### 14.1. Repeatability and parallel tests

Two verifications may both target `SKU-TEST-901` and set different stock levels. One expects 0, the other expects 5, making outcomes schedule-dependent. Beyond flakiness, shared fixtures can obscure permission boundaries.

Choose one approach:

- Give each test run distinct SKUs/tenants while staying inside the allowed test namespace.
- Provision separate databases/containers.
- Use locks or serialize a test group when isolation is infeasible, documenting rationale and bounds.
- Keep provider states independent without relying on previously executed interactions.

## 15. Restricting permissions on brokers and auxiliary systems

Provider states sometimes prepare message brokers, caches, object storage, or search indexes. Apply the same least-privilege principle to each system.

| System | Scope to grant | Scope to avoid |
|---|---|---|
| Database | Test schema/tables, rows scoped to run/tenant | DBA/superuser, production DB |
| Kafka/RabbitMQ | Test topics/queues with designated prefix/namespace | Cluster-wide broker admin, deleting production topics |
| Redis/cache | Test key prefixes and test DB/instance | `FLUSHALL` on shared instances |
| Object storage | Test bucket/prefix with minimal read/write/delete | Deleting shared buckets or reading customer objects |
| Search index | Dedicated test index | Reindexing/deleting production collections |
| Test identity provider | Restricted test principals and roles | Managing real users or minting global admins |
| Pact Broker | Reading matching Pacts; publishing verifications under provider version | Unnecessary admin tokens for runners |

A "user exists and is authorized" state does not need system-wide admin creation rights. If role-bearing users are needed, use a **test identity service** with role allowlists or pre-seeded data, never allowing Pact params to request `ROLE_SUPER_ADMIN` arbitrarily.

For event-driven contracts, preparing a test message never justifies publishing to production topics. Event headers and message keys must also use synthetic values free of sensitive data.

## 16. Pact Broker does not grant authority to control the provider

Pact Broker stores contracts and verification results; it is not an authorization engine for state mutations. A consumer might publish a new Pact requesting:

```json
{
  "name": "stock level for test SKU",
  "params": {
    "sku": "SKU-TEST-901",
    "available": 0
  }
}
```

When reading Pacts, the provider verifier must:

1. Select proper consumer versions/branches per policy.
2. Invoke only provider states **registered and vetted** by the provider.
3. Validate params before touching any data.
4. Never download/execute arbitrary scripts attached to artifacts.
5. Record verification results against the matching provider version.

**Pact authors are not provider administrators.** Even once a new Pact is published, it has no authority to force the provider to create arbitrary users, invoices, or sensitive records outside vetted, implemented handlers.

CI systems should use distinct identities:

- Consumer CI: publishes Pacts under consumer version.
- Provider CI: reads Pacts within verification scope.
- Provider verification publisher: posts results for the exact provider/version, if workflow requires.
- Fixture service: writes test data inside an isolated environment.

If one token accumulates too many privileges, narrow its scopes or shorten its lifetime. Never hardcode Broker credentials or DB passwords in test sources or `pact.json`.

## 17. Managing secrets, tokens, and sensitive data

Provider-state mechanisms can leak secrets via logs or artifacts even without public endpoints.

Places to guard:

- Pact interaction bodies/headers: never record `Authorization: Bearer <real token>` or live session cookies.
- Provider state parameters: never put passwords, PII, secrets, or private keys into Pacts.
- CI logs: redact authentication headers, connection strings, tokens, and error payloads.
- Build artifacts: store Pact/verification reports under proper ACLs.
- Test environment variables: inject via secret managers with tight scope, rotation, and expiration.
- Fixture logs: log state name, test run ID, and outcome without dumping entire records holding personal data.
- Trace/correlation IDs: useful for debugging; never substitute for authorization or act as secret keys.

When testing login or token refresh, use **synthetic accounts** and dedicated test issuers/secrets, never real user credentials. If verification credentials ever leak, they must be valid solely in isolated test environments and easy to revoke.

## 18. Validating environment config before permitting setup

A defense-in-depth check inside test fixtures:

```java
@Component
final class ProviderStateEnvironmentGuard {

    private final Environment environment;

    ProviderStateEnvironmentGuard(Environment environment) {
        this.environment = environment;
    }

    void requireAllowedEnvironment() {
        boolean testProfile = Arrays.asList(
            environment.getActiveProfiles()
        ).contains("pact-provider-verification");

        String dbUrl = environment.getProperty(
            "spring.datasource.url", "");

        if (!testProfile ||
                !dbUrl.contains("inventory_pact_test")) {
            throw new IllegalStateException(
                "Provider state setup is not allowed here");
        }
    }
}
```

This is an **illustrative guard**, not a complete security boundary. Substring checks against JDBC URLs can be spoofed or misconfigured; active Spring profiles can be misapplied. Real systems must enforce at the infrastructure layer that:

- Production secrets are never issued to verification CI jobs.
- Test service accounts lack network routes/permissions to production DBs.
- Test databases/containers are provisioned separately with clear identities.
- Production deployments contain no test-only routes/permissions, or cannot enable them through routine runtime config.
- Policy-as-code/CI deployment gates block manifests enabling test endpoints in production.

**In-code guards are a secondary layer**, never an excuse to run high-privilege credentials in the same runtime.

## 19. Testing the permission boundaries of state setup itself

Do not leave policies solely on paper. Write negative tests confirming setup **cannot cross its boundaries**.

| Test case | Expectation |
|---|---|
| Invoke unregistered state | Setup fails explicitly without running arbitrary fallback |
| `sku=PROD-SKU-1` in params | Rejected before touching database |
| `tenant=tenant-real` | Rejected or consumer disallowed from passing non-allowlisted tenants |
| `available=-1` or huge number | Validation fails |
| Unauthenticated request to remote state endpoint | `401`/`403` or network-blocked |
| Identity `pact-state-setup` calls another admin operation | Denied |
| CI runner attempts to reach production DB | No network route/credentials |
| Set up one run, inspect another tenant/run | Out-of-scope records unchanged |
| Cleanup while other jobs' data exists | Deletes only resources owned by permitted run |
| Same `@State` invoked twice | Outcome is idempotent or handled per design |

These test cases are **examples for teams to build in real deployment environments**, not commands run within this lesson. In architectures using security groups or `NetworkPolicy`, testing from unauthorized network segments may require a dedicated security pipeline with proper permissions and visibility.

### 19.1. Ensure 401/403 tests are never bypassed unintentionally

Beyond testing state setup, test the API:

```text
Given: reservation belonging to tenant-pact-a exists
When:  principal tenant-pact-b calls GET reservation
Then:  provider returns 403 or 404 per API policy

Given: reservation exists
When:  request lacks authentication credentials
Then:  provider returns 401 if API requires authentication
```

Here the fixture writer can create the reservation, while the HTTP request must flow through the security chain under the simulated consumer's identity. If tests apply `permitAll()` across all routes, both interactions lose their value.

## 20. Handling setup errors: fail closed without masking mismatches

When provider state setup fails, report a **setup error** rather than continuing verification in an unknown state.

For example, if the fixture cannot find the SKU:

```java
int affected = jdbc.update(
    "UPDATE test_inventory SET available = ? "
        + "WHERE tenant_id = ? AND sku = ?",
    0, "tenant-pact", "SKU-TEST-901"
);

if (affected != 1) {
    throw new IllegalStateException(
        "Expected exactly one test inventory row");
}
```

Conditions that must fail loudly:

- State name does not exist.
- Params fail schema or range checks.
- Cannot connect to test database.
- Updating 0 or more than 1 row unexpectedly.
- Fixture invisible inside the request's transaction.
- Remote state endpoint rejected due to missing permissions.
- Unable to clean up or isolate data per policy after tests.

Never return fake success and let the provider return `404/409`, misleading developers into debugging an API bug. Separate failure reports:

| Failure kind | Evidence to surface | Action |
|---|---|---|
| **Provider state setup failed** | State name, run ID, validation/permission/fixture reason | Fix permissions, params, environment, or fixture |
| **Provider response mismatch** | Interaction, expected/actual status/headers/body | Investigate implementation vs. contract |
| **Provider verification not executed** | 0 interactions, failed to load Pact/skipped tests | Fix CI/JUnit/Broker selectors |
| **Provider integration invariant failed** | Multi-step stateful test result | Investigate business logic/transactions |

Never blindly "retry setup infinitely" on `403` or validation errors; those are permission/config bugs that do not self-heal. Bounded retries suit only transient infrastructure glitches on idempotent operations.

## 21. Trade-offs when reducing permissions

Lower privileges can make setup more involved, yet that friction is a helpful design signal.

**Problem:** handler lacks permission to create an admin role needed to test `403`.

**Approach:** pre-seed test users/roles in a data image or test identity provider, then let handlers select existing user fixtures. If new accounts must be created, grant access through a dedicated test API with a role allowlist.

**Problem:** fixture needs to wipe the entire database for stable tests.

**Approach:** provision a database/container per test job, or scope fixtures by namespace/run ID. Never grant `DROP DATABASE` to every Pact state handler.

**Problem:** verifier lives outside the provider's network.

**Approach:** move the verifier into the same private test network/cluster or use controlled short-lived tunnels/identities. Never open public ingress for state setup just to simplify CI.

**Problem:** test endpoint must reside in the same codebase as the app.

**Approach:** prefer a separate test module/build; if impossible, combine deployment policies, profiles, network controls, authentication, and isolated test DB accounts. Never treat `@Profile` alone as a security boundary.

**Problem:** a consumer wants to add a new state.

**Approach:** the consumer proposes a business precondition; the provider reviews it and adds a narrowly scoped handler. Contract review is collaborative coordination, not handing write access to Pact authors.

## 22. Enforcing permission policies in CI/CD

A secure contract testing pipeline can be divided into gates:

```mermaid
flowchart TD
    A[Consumer CI generates and publishes Pact] --> B[Provider CI selects matching Pacts]
    B --> C[Provision isolated test environment]
    C --> D[Issue least-privilege credentials]
    D --> E[Validate state name and params]
    E -->|Valid| F[Setup fixture in test namespace]
    E -->|Rejected| X[Fail verification]
    F --> G[Provider verification on real app]
    G --> H[Supplementary stateful/security tests]
    H --> I[Clean environment and revoke secrets]
    I --> J[Publish result under provider version]
    J --> K[can-i-deploy evaluates compatibility]
```

Controls at each stage:

1. **Pre-provision:** run only on authorized runners; validate Pact sources/branches/versions per policy.
2. **Provision:** isolated test DB/broker/identity with zero production routes or secrets.
3. **Credential issuance:** per-job credentials, never DBA accounts or Broker admin tokens.
4. **Setup:** allowlist states and params; audit and reject any out-of-scope mutation.
5. **Verification:** send requests to the real provider implementation; keep committed security behaviors active.
6. **Post-checks:** provider integration tests verify idempotency, tenant isolation, concurrency, and TTL where applicable.
7. **Cleanup:** remove only the run's test resources, destroy containers/namespaces where feasible, revoke credentials.
8. **Publish:** attach Pact content and verification results to exact consumer/provider versions.
9. **Deploy:** `can-i-deploy` uses recorded compatibility evidence; it does not audit fixture permission safety itself.

Never publish a "PASS" verification result if state setup failed or zero interactions actually executed. Pipelines must distinguish `setup error`, `contract mismatch`, and `no tests executed`.

## 23. Operations, auditing, and incident response for leaked permissions

Even in test environments, retain enough telemetry to detect anomalous setup activity.

A sensible audit record can include:

```json
{
  "runId": "ci-verify-901",
  "provider": "InventoryService",
  "state": "SKU-TEST-901 has no available stock",
  "environment": "pact-test",
  "resourceScope": "tenant-pact",
  "outcome": "SUCCESS",
  "timestamp": "2026-12-12T10:30:00Z"
}
```

Never log raw DB credentials, bearer tokens, or bodies holding user data. If a state endpoint is called outside CI windows, from an unfamiliar identity, or with a disallowed state, log and alert appropriately.

If setup credentials leak:

- Revoke/rotate affected credentials and tokens.
- Audit mutations inside the test namespace.
- Verify the endpoint was never exposed to production.
- Destroy the affected test environment and regenerate synthetic data.
- Inspect artifacts/logs to pinpoint the leak.
- Fix scope/network/policies before re-enabling verification.

Never merely rotate a password while leaving a public setup endpoint open; fix the underlying cause that allowed out-of-scope access.

## 24. Checklist for designing secure provider-state mechanisms

- [ ] Every state has a clear business purpose with a provider-approved name.
- [ ] Unknown states fail verification, with no dispatcher executing arbitrary commands.
- [ ] State parameters enforce schemas, type bounds, ranges, and resource allowlists.
- [ ] Tenants, SKUs, reservations, and test run IDs are confined to test namespaces.
- [ ] Raw SQL, shell commands, file paths, or arbitrary URLs are never accepted from Pact params.
- [ ] Local in-JVM `@State` is preferred when a remote state endpoint is unnecessary.
- [ ] Any remote endpoint is non-public and protected by network isolation plus authentication/authorization.
- [ ] Test setup cannot be enabled merely by a header sent by any HTTP client.
- [ ] Production artifacts/deployments neither contain nor can activate setup paths by design.
- [ ] Fixtures use least-privilege database/broker credentials with zero production secrets.
- [ ] Permissions are scoped strictly to required tables, rows, topics, buckets, and tenants.
- [ ] Blanket cleanup commands are never run on shared environments.
- [ ] State setup is idempotent, order-independent, and free of races with parallel jobs.
- [ ] State fixtures are visible to real HTTP requests from the provider verifier.
- [ ] Provider request identities remain separate from state-setup identities.
- [ ] `401`/`403` interactions still pass through real security behavior under test.
- [ ] Negative tests cover disallowed states, bad params, out-of-scope tenants, and unauthenticated endpoints.
- [ ] Pact/CI logs and artifacts contain no tokens, PII, passwords, or production secrets.
- [ ] Broker, CI, and fixtures use separated identities and scopes.
- [ ] Setup failures are neither swallowed nor mislabeled as provider response mismatches.
- [ ] Cleanup and credential revocation run even when CI jobs fail.
- [ ] Verification results attach to exact Pacts and provider versions.
- [ ] CI/CD enforces gates preventing state endpoints from deploying outside intended environments.

**Conclusion:** provider state preparation is essential to Pact provider verification, yet is also a capability with authority to **mutate system data**. The answer is neither disabling state setup nor handing verifiers admin rights for convenience; it is **restricting state allowlists, validating parameters, isolating environments, using minimal credentials, and separating setup authority from API call identities**. When these boundaries are backed by negative tests, auditing, and CI/CD policies, Pact verification validates real provider behavior without turning a contract-testing tool into an over-privileged admin backdoor.