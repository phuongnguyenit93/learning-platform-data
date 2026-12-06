# Ephemeral Vault Server for Integration Testing

## 1. Why Do You Need a Real Vault in Tests?

In the **SPRING_VAULT** module, Java applications connect to HashiCorp Vault using `VaultTemplate`, authenticating by workload identity and ACL policies to operate on KV secrets, tokens/leases, Transit encryption, PKI, or dynamic database credentials. Unit tests with Mockito can verify a Java method calls the right arguments, but cannot answer:

- Are Spring Vault endpoints compatible with the Vault version in use?
- Is the KV v2 path `kv/data/...` or `kv/...`, and does the role have the right capabilities?
- Is an unauthorized Vault token actually rejected, or did a mock return unexpected data?
- Does Transit return properly formatted ciphertext, does PKI issue certificates per role, and does the database plugin create and revoke usernames?
- How does the application handle HTTP 403/404, token expiration, lease renewal, and connection loss?

To answer these, we run an **ephemeral Vault server** for each test run or test suite, seed fixtures, and call the real API from Java. This server exists solely for testing and is destroyed afterward; production secrets or root tokens are never used.

A common choice is **Testcontainers for Java** with `VaultContainer`: Testcontainers starts a Vault container, exposes a random port on the test host, waits until the container is ready, and cleans up the container with the test lifecycle. This lesson covers practical usage, limitations of Vault dev mode, and integration with Spring Boot.

### Expected outcomes after this lesson

1. Distinguish unit tests, integration tests with an ephemeral Vault, and production-like testing.
2. Start an ephemeral Vault dev container using Testcontainers/JUnit 5.
3. Prepare a KV v2 mount, policies, and a least-privilege workload token.
4. Use `VaultTemplate` to read allowed secrets and verify unauthorized write requests are rejected.
5. Manage initialization, fixture isolation, TLS/auth, Config Data, timeouts, and cleanup.
6. Design extended tests for Transit, PKI, database leases, and failure scenarios.

## 2. Choosing the Right Testing Level

| Test Type | Real Vault server? | Good for verifying | Does not prove |
|---|---|---|---|
| Unit test with mock `VaultOperations` | No | Request/response mapping logic, validation, Java exception handling | ACLs, paths, Vault behavior |
| HTTP contract test with fake server | No, HTTP simulation only | Serialization, URL/method, error mapper, HTTP retries | Real Vault policies, leases, backend behavior |
| Integration test with Vault dev/Testcontainers | **Yes** | Real Vault API, KV v1/v2, policies, auth, Transit/PKI fixtures | HA, KMS auto-unseal, production performance |
| Integration test with Vault + DB/other containers | **Yes** | Dynamic DB credentials, SQL grants, revocation, real networking | Full production cluster characteristics |
| Staging/prod-like E2E | **Yes** | Kubernetes auth, TLS, namespaces, audit, distributed infrastructure | Not ephemeral; costly and requires operational process |

**Practical rule:** use the smallest test capable of catching the target class of bugs. Unit tests run fast for business logic; a focused integration test suite running a real Vault is necessary to verify engine configuration, ACLs, and server responses.

## 3. How Does Vault Dev Mode Differ from Production Vault?

`VaultContainer` typically starts Vault in **development mode**:

- Vault is already initialized and unsealed, requiring no production bootstrap flow.
- Has a **test-only root token**, passed when creating the container.
- Data usually lives in memory or ephemeral storage; once the container is destroyed, fixtures disappear.
- The Vault API is real, capable of enabling secrets engines and declaring policies.
- HTTPS, HA/raft clusters, standby/failover, KMS auto-unseal, enterprise namespaces, audit configuration, and production network policies **are not fully simulated**.

The dev mode root token **is only for building fixtures**. Authorization tests must authenticate using a workload token with a restricted policy—never use the root token to prove an operation is allowed or denied.

Do not treat a successful KV `GET` with the root token as proof that production Kubernetes/AppRole policies are correct. Real workload auth models require additional testing with Kubernetes or an infrastructure-appropriate auth method.

### Where must "ephemerality" be guaranteed?

| Layer | Scope that should be ephemeral | Reason |
|---|---|---|
| Vault container | Each test class or independent suite | Avoid interfering with other Vault clusters |
| Root token | A dedicated test-only value | Never reuse production credentials |
| Mount/role/policy | Test-prefixed names created during setup | No impact on real applications |
| Lease/secret | Issued during tests and expired/destroyed with container | Avoid retaining accounts or PKI artifacts outside test environment |
| Host port | Random port mapped by Testcontainers | No dependency on `localhost:8200` |
| Network | Only accessible to required CI/test environment | Never expose Vault dev tokens to the Internet |

If multiple test suites need to run in parallel, create fixtures with distinct logical namespaces or prefixes rather than letting classes mutate the same global key or policy.

## 4. Architecture of an Integration Test

~~~mermaid
sequenceDiagram
    participant J as JUnit 5
    participant T as Testcontainers
    participant V as Vault dev container
    participant A as Operator VaultTemplate
    participant W as Workload VaultTemplate

    J->>T: Initialize VaultContainer
    T->>V: Start dev server / expose port
    V-->>T: Ready
    J->>A: Create root client for fixtures only
    A->>V: Mount KV v2, write secret, create ACL policy
    A->>V: Create least-privilege token with test policy
    V-->>A: Return token for workload
    J->>W: Create VaultTemplate with least-privilege token
    W->>V: Read allowed secret
    V-->>W: KV v2 data
    W->>V: Attempt unauthorized write
    V-->>W: Permission denied
    J->>T: End test
    T->>V: Stop/remove container and fixtures
~~~

In the diagram, `operator` and `workload` are **two clients with different tokens**. They may share the same container endpoint while having different access privileges.

An important case: the Vault container may start successfully while fixture setup fails, or fixtures succeed while the workload token was not assigned the right policy. Tests must therefore verify **each step independently**, never inferring "application configured properly" solely from "container running".

## 5. Dependencies and Runtime Environment

For a Spring Boot project using Java 17+ and JUnit Jupiter, the required components are:

~~~xml
<!-- Maven dependencies excerpt; versions managed by the project's BOM. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>vault</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

If the project does not use a Spring Boot/Testcontainers BOM or matching dependency management, you must declare compatibility-tested versions; do not copy this snippet assuming dependencies resolve in every Maven project. With Gradle, the corresponding artifacts are declared in `testImplementation`.

Gradle example (when versions are already managed by the project):

~~~kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:vault")
    testImplementation("org.testcontainers:junit-jupiter")
}
~~~

Prerequisites before running:

- Docker Engine or a compatible Testcontainers runtime accessible from the test JVM.
- Ability to pull an approved Vault image to the local machine or internal registry.
- Sufficient CPU/RAM/disk resources to start containers.
- No CI network policy blocking the Docker daemon, mapped ports, or container networks.
- No security software preventing test containers from creating networks.

**Do not silently disable tests when Docker is absent in CI** if integration tests are a quality gate. For local runs when Docker is unavailable, separate integration test profiles/tasks clearly; in CI, either fail explicitly or skip under a transparent policy.

## 6. JUnit 5 + Testcontainers Example: KV v2 and Real ACLs

The following code is **a logically self-contained integration test**. It creates a Vault container, enables an isolated KV v2 mount, writes a secret via the operator, creates a least-privilege ACL policy, issues a workload token, and tests **allowed read / denied write**.

Requires Java 17+ for text blocks, compatible Spring Vault/Testcontainers versions, and an available Vault image. The image `hashicorp/vault:1.16.2` is an illustrative pin only: for real projects, pin a tested and approved tag/digest.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.VaultException;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;
import org.testcontainers.containers.VaultContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class TemporaryVaultIntegrationTest {

    // Valid only inside the Vault dev container. Never use in staging/prod.
    private static final String DEV_ROOT_TOKEN = "dev-only-root-token";

    @Container
    static final VaultContainer<?> VAULT =
        new VaultContainer<>(
            DockerImageName.parse("hashicorp/vault:1.16.2"))
            .withVaultToken(DEV_ROOT_TOKEN);

    static VaultTemplate template(String token) {
        URI uri = URI.create(
            "http://" + VAULT.getHost() + ":" + VAULT.getMappedPort(8200));

        return new VaultTemplate(
            VaultEndpoint.from(uri),
            new TokenAuthentication(token));
    }

    @Test
    void kvV2ReadAllowedButWriteDeniedByAcl() {
        VaultTemplate operator = template(DEV_ROOT_TOKEN);

        // Admin fixture: isolated test mount, not relying on default secret/.
        operator.write(
            "sys/mounts/kv-it",
            Map.of("type", "kv",
                   "options", Map.of("version", "2")));

        VaultKeyValueOperations adminKv = operator.opsForKeyValue(
            "kv-it", KeyValueBackend.KV_2);

        adminKv.put(
            "apps/orders/config",
            Map.of("mode", "integration-test"));

        // Policy grants KV v2 read, denies write/update.
        String policy = """
            path "kv-it/data/apps/orders/*" {
              capabilities = ["read"]
            }
            """;

        operator.write(
            "sys/policies/acl/orders-it-readonly",
            Map.of("policy", policy));

        // Issue a restricted token without inheriting default policy.
        VaultResponse issued = operator.write(
            "auth/token/create",
            Map.of("policies", List.of("orders-it-readonly"),
                   "no_default_policy", true,
                   "ttl", "5m"));

        assertNotNull(issued);
        assertNotNull(issued.getAuth());
        String workloadToken =
            (String) issued.getAuth().get("client_token");
        assertNotNull(workloadToken);

        VaultTemplate workload = template(workloadToken);
        VaultKeyValueOperations workloadKv = workload.opsForKeyValue(
            "kv-it", KeyValueBackend.KV_2);

        VaultResponse allowed =
            workloadKv.get("apps/orders/config");

        assertNotNull(allowed);
        assertNotNull(allowed.getData());
        assertEquals("integration-test",
                     allowed.getData().get("mode"));

        // Same token must be blocked when attempting to overwrite data.
        assertThrows(
            VaultException.class,
            () -> workloadKv.put(
                "apps/orders/config",
                Map.of("mode", "overwritten")));
    }
}
~~~

### Why is this example more meaningful than a mock?

- `VaultContainer` runs a **real Vault server** and Testcontainers orchestrates start/stop.
- `operator` invokes `sys/mounts`, `sys/policies/acl`, and `auth/token/create` to set up fixtures.
- The token returned from `auth/token/create` is used exclusively by `workload`. Never pass the root token into the subject whose permissions are being tested.
- `KeyValueBackend.KV_2` instructs Spring Vault to map logical path `apps/orders/config` to the appropriate KV v2 API.
- The positive case confirms the mount, secret, and token work; the negative case with the same token proves Vault enforces the ACL.
- The container is managed by the JUnit Jupiter extension; when tests finish, container resources are cleaned up per Testcontainers configuration.

**Scope caveat:** the example uses a single test method in a fresh container. If splitting into multiple methods while keeping `@Container static`, the `kv-it` mount persists from the previous method; move fixture creation to `@BeforeAll` or generate unique names, and specify cleanup explicitly. If the app uses Spring Boot and `@SpringBootTest`, integrate the Vault endpoint/token with the Spring context at the proper initialization phase.

### Regarding the return value of `auth/token/create`

Vault's token creation API returns the token under `auth.client_token`; on `VaultResponse`, the `auth` section is read via `getAuth()`. Do not put this token into assertion messages, loggers, or raw response logs. If the API/client version returns an unexpected response, fail the test rather than falling back to the root token.

In production, workloads typically use Kubernetes/AppRole auth rather than an operator issuing tokens directly. Token creation here is purely a **fixture to verify ACLs**. It does not prove Kubernetes auth or AppRole configuration is set up properly.

## 7. KV v2 Paths and Permissions to Test

KV v2 has an API organization that matters for integration tests:

| Logical Operation | Actual API path on mount `kv-it` | Typical ACL capability required |
|---|---|---|
| Read secret `apps/orders/config` | `kv-it/data/apps/orders/config` | `read` |
| Write secret `apps/orders/config` | `kv-it/data/apps/orders/config` | `create` / `update` depending on operation |
| List keys `apps/orders/` | `kv-it/metadata/apps/orders` | `list` |
| Read metadata/key versions | `kv-it/metadata/apps/orders/config` | `read` when metadata is needed |

The example policy grants only `read` on `kv-it/data/apps/orders/*`, so updating the secret must fail. If a test case expects `list` without granting it on `metadata`, that test case will receive 403 even if `read` on `data` is configured properly.

Test **both valid requests and denied requests**. A passing result with a root token is not enough to prove ACLs. A negative test failing because Vault is not running does not prove the policy works either.

## 8. Testcontainers Lifecycle and Isolation Strategies

Testcontainers supports two common scopes in JUnit 5:

| Declaration | Typical Lifecycle | Pros | Risks |
|---|---|---|---|
| `@Container static` | One container per test class | Saves startup time | Test methods may share state |
| `@Container` instance | Container per test instance/method (per JUnit lifecycle) | Stronger isolation | Slower execution, higher resource usage |

When using the `@Testcontainers` extension, `@Container` fields are started/stopped with the lifecycle. Placing a container in a singleton shared across multiple classes can cause Testcontainers to stop the container before a Spring Boot context finishes, breaking subsequent test classes.

**Do not enable global container reuse by default in CI**, especially for Vault containers holding test tokens/secrets. Reuse saves local time, but can leave behind policies, leases, or keys from prior runs. In this lesson on ephemerality and isolation, prefer non-reused containers.

### Isolating fixtures during parallel runs

- Use distinct mount prefixes: `kv-it-<runId>` or create independent containers.
- Use suite-specific policy prefixes: `orders-it-readonly` and delete when fixtures require it.
- Do not assume Enterprise namespaces exist in OSS Vault dev.
- Each test writes its own keys, preventing `test A` from overwriting data used by `test B`.
- For Transit and PKI, keys/issuers/roles within the same mount share state; isolate mounts or run serially when necessary.
- For dynamic database credentials, use a dedicated test PostgreSQL instance because revocations/SQL statements have side effects outside the Vault container.

**Recommendation:** start with one `VaultContainer` per test class with independent fixtures; only optimize to a shared container after verifying parallel isolation and Spring context lifecycles.

## 9. Testing Spring Boot: Distinguishing Runtime VaultTemplate from Config Data

This is the most common source of bugs when integrating an ephemeral Vault with Spring Boot.

### 9.1. Runtime integration: creating VaultTemplate from the container endpoint

The example in section 6 reads the host/port after Testcontainers starts and constructs `VaultTemplate` directly. This suits testing `VaultOperations` at runtime: KV, Transit, PKI, tokens/leases. It **does not require** Spring Cloud Vault Config Data import.

If you want to inject `VaultTemplate` into services via the Spring context, you can provide a `@TestConfiguration` creating the bean from the started container, while consistently managing lifecycle and avoiding collisions with existing `VaultTemplate` auto-configuration.

### 9.2. Config Data integration: Vault must be ready earlier

If the application has:

~~~yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "http://127.0.0.1:8200"
      authentication: TOKEN
~~~

Spring Cloud Vault may read secrets **during the Config Data phase**, before `ApplicationContext` finishes creating beans. Thus, **do not assume** `@DynamicPropertySource` setting `spring.cloud.vault.uri` and token suffices across all Boot/Cloud versions: dynamic test properties can be applied too late relative to Config Data import.

Three approaches to consider:

1. **Tests without Config Data:** disable import in a dedicated test profile and test via `VaultTemplate`/`VaultOperations`; this is the scope of the example above.
2. **Real Config Data tests:** start Vault **before Spring Boot processes Config Data**, supplying `spring.cloud.vault.uri`, authentication, and token via an early configuration source appropriate for your Boot/Cloud version; manage stop/cleanup after the context closes.
3. **Property precedence tests:** configure a dedicated startup fixture and assert on `Environment` to prove the Vault property source loaded; do not only check whether a runtime bean can read a secret.

If tests use `spring.config.import=optional:vault://`, do not interpret `optional` as ignoring all network/TLS/ACL errors. Check Spring Cloud Vault documentation for your version; a mandatory secret must fail fast when its required source is unavailable.

### 9.3. A maintainable integration test split

Separate two test groups:

- **`VaultRuntimeIT`:** uses Testcontainers + `VaultTemplate` directly; tests APIs, permissions, and secrets engines.
- **`VaultBootstrapIT`:** starts Vault from an appropriate test launcher/initializer, then boots Spring Boot with Config Data import; tests property sources, authentication, and fail-fast behavior.

Do not force both groups into one complex test class and hack bean ordering via bean overriding or hardcoded localhost.

## 10. Standard Fixtures: Policies, Workload Identity, Engines, and Secrets

Integration test reliability depends on accurate setup. A fixture needs to define the resources that must exist before running:

| Resource | Created by | Post-setup check |
|---|---|---|
| Vault dev instance and test root token | Testcontainers | HTTP API ready, container healthy |
| Dedicated KV v2 mount | Operator fixture | Version 2 enabled with `data`/`metadata` APIs |
| KV keys/versions | Operator fixture | Reads back exact seeded data |
| ACL policy | Operator fixture | Reads back policy and tests capabilities |
| Workload token or auth role | Operator fixture | Has required permissions, no excess privileges |
| Transit mount/key | Operator fixture | Encrypt/decrypt succeeds with authorized token |
| PKI mount/issuer/role | Operator fixture | Valid issue succeeds, out-of-role request rejected |
| Database connection/role | Operator + PostgreSQL test fixture | Generated credentials work and are revoked properly |
| Token/lease TTL | Fixture sets reasonably short values | Renew/re-auth/revoke follows expected lifecycle |

In the KV v2 example, we do not rely on the dev server's default `secret/` mount; instead we explicitly create `kv-it`. This reduces differences across image/version upgrades.

**Only enable engines needed for each test suite.** A KV test should not spin up a CA, database plugin, and Transit if unused; doing so increases latency, flakiness risk, and troubleshooting difficulty.

## 11. Testing Auth and ACLs with Workload Tokens

In production, `ClientAuthentication` is typically configured with Kubernetes auth or AppRole. In Vault dev tests, there are two levels:

**Level A — Verify ACLs:** operator creates a policy and a token holding that policy; Spring Vault uses `TokenAuthentication` to execute requests. Matches the goal "is the path/capability right or wrong".

**Level B — Verify auth method:** the test additionally sets up an auth mount, role, and test credentials (e.g., AppRole). Then the real `ClientAuthentication` intended for the application runs, acquires a token, and checks policies. Matches the goal "does the application log in with the right method and receive the right permissions".

Kubernetes auth inside a standalone Vault container **does not automatically simulate Kubernetes API service account identity**. If you need to test real Kubernetes auth, you need an appropriate K8s environment with service account JWTs, issuer, CA/JWKS, roles, and auth backend configuration. Never fabricate a fake JWT and conclude production workload auth works.

### Minimum ACL matrix

| ID | Identity | API Request | Outcome |
|---|---|---|---|
| A01 | Test operator | `POST sys/mounts/kv-it` | Succeeds during fixture setup |
| A02 | Workload reader | `GET kv-it/data/apps/orders/config` | Succeeds |
| A03 | Workload reader | `POST kv-it/data/apps/orders/config` | Vault rejects (missing write permission) |
| A04 | Workload reader | `GET kv-it/data/apps/payments/config` | Vault rejects unless another policy grants access |
| A05 | Workload reader | `POST sys/policies/acl/orders-it-readonly` | Vault rejects (cannot administer policies) |
| A06 | Invalid/expired token | `GET kv-it/data/apps/orders/config` | Rejected at authentication, distinct from ACL error |

For negative cases, do not only use `assertThrows(Exception.class)`; if earlier fixture setup failed, the test could also "pass". Run positive cases first, inspect the status/error category, and verify forbidden operations **actually leave state unchanged**.

## 12. Extending Integration: Transit Encryption and PKI

The ephemeral Vault container can test additional secrets engines.

### Transit encryption

Fixture (operator) enables the mount and creates an isolated key:

~~~bash
# Run in test Vault using the container's operator token.
vault secrets enable -path=transit-it transit
vault write -f transit-it/keys/orders-it-key
~~~

Then create an appropriate workload policy:

~~~hcl
path "transit-it/encrypt/orders-it-key" {
  capabilities = ["update"]
}

path "transit-it/decrypt/orders-it-key" {
  capabilities = ["update"]
}
~~~

Important assertions:

1. Encode plaintext to Base64 as required by the Transit API.
2. Valid encrypt returns ciphertext formatted as `vault:vN:...`.
3. Decrypting that ciphertext returns the original plaintext.
4. A token lacking `update` is rejected.
5. Encrypting/decrypting with the wrong key or context is properly rejected.
6. If testing rotation, use a dedicated key; do not reuse ciphertext from other test classes.

Do not assert that two encryptions produce identical ciphertext: algorithms may use random nonces. Compare the decrypted data and version prefix instead of comparing full ciphertext strings.

### PKI certificates

PKI fixtures are more involved because they require a CA/issuer, issuing role, and name constraints. A test should prove:

- With role `orders-server-it`, a CN/SAN under `apps.example.test` receives a valid certificate.
- Out-of-domain names, disallowed wildcards, or TTLs exceeding constraints are rejected per role config.
- Returned certificates have expected SANs, validity, and issuer; secret private keys never appear in logs.
- Workload tokens cannot modify `pki-it/roles/*` or issuer configuration.

Do not conclude a PKI policy is correct solely from HTTP 200; inspect the actual certificate and check expiration, Subject Alternative Names, Extended Key Usage, and CA chain.

## 13. Extending Integration: Dynamic Database Credentials

Run a Vault container **and** a test PostgreSQL container. The Database secrets engine needs network connectivity from Vault to PostgreSQL to create, renew, and revoke SQL accounts.

~~~mermaid
flowchart LR
    J["JUnit test"] --> V["Vault Testcontainer"]
    V --> P["PostgreSQL Testcontainer"]
    J --> W["Spring Vault workload client"]
    W --> V
    J --> D["JDBC with dynamic credential"]
    D --> P
~~~

**Critical networking warning:** `VaultContainer.getHost()` and `getMappedPort(8200)` are the address from the **host test JVM** to Vault. When the **Vault container connects to the PostgreSQL container**, do not use `localhost` or PostgreSQL's mapped host port; place both on a **Testcontainers Network** and use the **network alias and container port**.

Required test cases:

| Case | Data/Condition | Expectation |
|---|---|---|
| D01 | `database/creds/orders-readonly` | Vault issues username/password, lease ID, and TTL |
| D02 | JDBC using dynamic user | `SELECT` permitted per SQL grants |
| D03 | JDBC using readonly user | `INSERT`/`UPDATE` rejected by PostgreSQL due to permissions |
| D04 | Renew lease | Lease duration extended within configured limits |
| D05 | Revoke lease | **New** connections using the old account are rejected after successful cleanup |
| D06 | PostgreSQL temporarily unreachable | Vault reports plugin/SQL error; raw password not logged |
| D07 | Multiple credentials on same role | Each lease belongs to its issued account, no accidental cross-revocation |

Keep in mind that JDBC sessions opened prior to revocation may stay open depending on PostgreSQL/plugin behavior; testing a fresh login and checking the DB account state is the primary proof. Verify SQL grants by creating test tables with real schema/permissions; a successful `SELECT 1` does not prove the user can read business tables.

## 14. Tokens, Leases, and Time in Tests

Testing with a real Vault catches bugs easily hidden by mocks:

- Tokens have TTLs and can expire; `SessionManager` may re-auth or renew.
- Database credentials return `lease_id`, `lease_duration`, and `renewable`.
- `SecretLeaseContainer` manages renewal/rotation on its own lifecycle, which does not automatically mean the application's JDBC layer swapped its connection pool.
- PKI certificate TTLs and Transit key versions depend on roles/engines.
- Vault dev mode runs on real clocks and real scheduling; tests depending on millisecond precision tend to be flaky.

### Designing stable TTL tests

**Do not** set TTLs to a few hundred milliseconds and wait with a fixed `Thread.sleep`. Use valid TTLs short enough for integration tests and poll conditions with a bounded deadline.

Pseudo-code example:

~~~text
deadline = current_monotonic_time + 30 seconds
repeat until deadline:
    inspect lease state / test a new login / observe event
    if expected terminal state reached:
        PASS
    else:
        wait a short bounded interval
FAIL with diagnostic metadata only
~~~

When the API supports explicit revocation, testing revocation is faster and more deterministic than waiting for TTL expiration. Every lease test must clean up, even when assertions fail; if a database container runs alongside Vault, ensure accounts are revoked or the DB container is also destroyed.

### Distinguishing two types of failures

| Symptom | Check |
|---|---|
| Vault token expired | Workload gets authentication failure when calling Vault |
| Database account invalidated | JDBC login fails even though the Vault token may still be valid |
| Vault server stopped | Network/HTTP from Java to Vault fails |
| Database server stopped | Both Vault database plugin and JDBC may fail |
| Lease revoked | Account may be dropped/locked; inspect cleanup and new connections |

Never "fix" tests by extending root token lifetimes or granting all capabilities to the workload. Tests must prove permission boundaries remain intact.

## 15. Testing Connection Loss and Retries

An ephemeral server lets you construct scenarios unit tests struggle to represent. However, stopping `VaultContainer` inside the same test class breaks fixtures and other tests; use a separate container or test suite for fault injection.

Useful scenarios:

1. **Vault not ready:** app must wait reasonably for readiness or fail fast per configuration.
2. **Vault disconnects mid-run:** in-flight requests must time out finitely rather than hanging indefinitely.
3. **HTTP 403:** token may be valid but lacks ACLs; tests must distinguish this from connection errors.
4. **HTTP 404:** secret/role does not exist or API path is wrong; must not default to 403.
5. **Token expired:** client may renew/re-auth, but retries must use an approved workload identity.
6. **Lease renew/revoke error:** lifecycle manager must log safe metadata and report status.
7. **Wrong TLS CA:** test in a separate TLS-enabled Vault environment; dev HTTP tests do not prove production TLS configuration.

### Retries are not a cure-all

- Never retry `403 permission denied` indefinitely; inspect policies, auth, and request paths.
- Never unconditionally retry calls that create **dynamic credentials**, issue PKI certificates, or write data, because the first request may have succeeded on Vault while the client lost the response, causing duplicate side effects.
- Use bounded retries with backoff for transient/network errors; track duration and attempt counts to avoid overloading Vault.
- Never fall back to a root token when a workload encounters an error.

For operations that create side effects, logs/traces should only record the operation, path template, request ID (if any), and error category; never log tokens or secrets.

## 16. Logging, Audit, and Secret Leak Checks in Tests

A Vault dev container also holds **test secret values**: root token, workload tokens, PKI private keys, and database passwords. Do not casually print them to build logs just because they are "dev tokens".

Practices to apply:

- Do not `System.out.println(response)` or log `VaultResponse`; `data` may contain passwords/private keys.
- Do not include `auth.client_token` in `AssertionError`, test names, CI logs, or exception messages.
- Canary/test secret values must never collide with any production credentials.
- If enabling a Vault audit device in tests, protect log artifacts; audit logs still contain metadata and some un-HMAC'd fields.
- You can use `VaultResponse.getRequestId()` (when populated) to correlate Java events with `request.id` in audit logs.
- Root tokens appear only in operator-controlled test setup; never copy such logs into public issue trackers.

An additional security test can intentionally write a canary `integration-secret-marker-123` to KV v2 and scan application log/trace output to confirm the canary appears in no unauthorized lines. This test **differs** from verifying the canary is absent in Vault audit logs; audit logs have their own HMAC and masking rules.

## 17. CI/CD: From Local Runs to Quality Gates

Suggested test structure:

~~~text
unitTest:
  no Docker, no Vault server calls

integrationTest:
  requires Docker/Testcontainers
  start Vault test container
  setup fixture
  run positive + negative assertions
  stop Vault container
  publish test report (no secrets)

stagingE2E:
  runs against production-like environment
  Kubernetes/AppRole, TLS, Vault namespace, network policy
  tests real lifecycles and granted permissions
~~~

**Each tier has a distinct goal.** Do not replace staging E2E with root-token Vault dev tests; likewise, do not force all unit tests to start Vault to solve unrelated problems.

CI principles:

- Pin the Vault image version/digest; upgrade versions in a reviewed change and re-run the integration suite.
- Do not use the `latest` image if reproducibility matters.
- Use isolated Docker networks, dynamic mapped ports, and never hardcode `localhost:8200` for every job.
- Prepare an image cache if registry access is restricted.
- Set sensible startup timeouts; distinguish image pull failures from Vault health-check failures.
- Do not configure CI to silently skip tests when Docker is missing if tests are a quality gate.
- Clean up containers and networks via lifecycle hooks, including interrupted jobs.
- Do not retain raw logs containing tokens in build artifacts.

### Warning on container reuse and parallelism

Testcontainers supports container reuse in local development, but it should not be used for CI Vault integration tests without a complete cleanup strategy. A leftover `orders-it-readonly` policy from a prior run can make a test think setup succeeded even when the new setup actually failed.

To group tests and save startup time, group tests sharing the same fixture in one class and run tests modifying the same mount/role/key sequentially. Do not abuse one project-wide singleton `VaultContainer` where test classes share root permissions and a single database.

## 18. Troubleshooting: When the Ephemeral Vault Server Fails

| Symptom | Common Cause | How to Fix |
|---|---|---|
| `Could not find a valid Docker environment` | Docker daemon/permissions not ready | Verify Docker from JVM/CI runner; do not silently skip tests |
| Container takes too long to start | Image pull, low resources, health/wait strategy | Check Docker logs and deadlines; pin image used in CI |
| HTTP connection refused on `localhost:8200` | Hardcoded port instead of mapped port | Read `getHost()` + `getMappedPort(8200)` after start |
| HTTP 403 even though root fixture succeeded | Workload token missing policy or wrong path | Inspect policy, check capabilities, do not fall back to root token |
| HTTP 404 on KV v2 | Wrong mount, `data`/`metadata` mix-up, or unseeded key | Check mount options/version, key fixture, and actual path |
| `permission denied` creating mount/policy | Fixture setup using workload client | Use operator test client strictly for setup |
| `mount already exists` | Repeated fixture setup on shared container | Create mount once, isolate names, or make setup idempotent with checks |
| `NoUniqueBeanDefinitionException` | Manually creating `VaultTemplate` alongside auto-config | Choose bean owner, use `@Qualifier` and clear test config |
| Spring Boot fails before `@DynamicPropertySource` takes effect | Vault Config Data needs connection earlier | Start container before Config Data phase, or separate runtime tests |
| PKI test fails despite valid certificate | CA/issuer/role not prepared or TTL/SAN mismatch | Explicitly set up issuer/role and inspect actual certificate |
| Database credentials returned but JDBC fails | Vault container cannot reach DB container, SQL grants/TLS wrong | Use Testcontainers Network aliases and check SQL grants |
| Test fails intermittently waiting for lease | TTL too short, fixed `sleep`, slow CI CPU | Poll with deadline and pick reasonable TTL |
| Container left running after tests | Manual run without cleanup, reuse, or abrupt job kill | Verify lifecycle and CI cleanup |

**Short runbook:**

1. Identify whether the test uses runtime `VaultTemplate` or loads Vault Config Data at boot.
2. Check container started/ready state, host/port mapping, and image version.
3. Verify the operator fixture created mounts, policies, and secrets/keys/roles as expected.
4. Identify which token is making the request: root fixture or least-privilege workload.
5. Check exact API paths and Vault status/responses (secrets redacted).
6. Distinguish 403 ACL, 404 missing path, backend errors, and network errors.
7. Check test isolation/lifecycle, especially when multiple test classes run in parallel.

## 19. Hands-On Exercises with Completion Criteria

### Exercise A — KV v2 and least privilege

Starting from `TemporaryVaultIntegrationTest`, expand a test method:

- Read `kv-it/data/apps/orders/config` successfully with the workload token.
- Write to the same path with the workload token and verify rejection.
- Read `kv-it/data/apps/payments/config` and verify rejection.
- Verify the token cannot modify `sys/policies/acl/orders-it-readonly`.
- The root fixture may create test secrets but must not be used in ACL verification assertions.

**Pass** when all cases run against a real Vault test container and assert exact error categories; does not count as passing if Vault is unreachable.

### Exercise B — Transit and ciphertext

In another `VaultContainer`, enable a Transit mount, create key `orders-it-key`, grant a policy allowing `encrypt`/`decrypt` but denying `keys/*/rotate`. Perform a round-trip encode plaintext → encrypt → decrypt. Attempt to rotate using the workload token and verify rejection.

**Pass** when decrypted plaintext equals input plaintext and the unauthorized administrative command is blocked by Vault.

### Exercise C — Spring Boot Config Data

Create a separate integration test that starts Vault before Spring Boot loads `spring.config.import=vault://`, seeds config keys matching `spring.application.name`, boots the application, and asserts properties exist in `Environment`. Then run a case lacking read permission to confirm the application fails fast per configuration.

**Pass** when the test proves Vault startup timing aligns with the Config Data lifecycle, not merely that `VaultTemplate.read` can fetch a secret post-boot.

### Exercise D — Dynamic credential lease

Start Vault + PostgreSQL on a shared Testcontainers network. Define a readonly database role, acquire dynamic credentials, test an allowed `SELECT` and a forbidden `UPDATE`, then revoke the lease and attempt a **new** JDBC login using the old user.

**Pass** when the dynamic user receives proper SQL permissions and is disabled after revocation, without printing username/password to CI logs.

## 20. Self-Check Questions

1. Why does a Mockito test returning `VaultResponse` not prove a Vault ACL policy is correct?
2. In `TemporaryVaultIntegrationTest`, what is the root token used for, and why is it never used in the negative test step?
3. Why can a `VaultContainer` be ready while the application still gets 403?
4. Why can `@Container static` leak state between test methods?
5. What endpoints do `getHost()`/`getMappedPort(8200)` connect? Why does the Vault container need a network alias to reach the PostgreSQL container?
6. When using `spring.config.import=vault://`, why might `@DynamicPropertySource` fail to supply the Vault URI before startup?
7. When testing database credential revocation, why should you test a new JDBC login instead of only checking an already-open connection?
8. Are ACL testing, Kubernetes auth testing, and PKI role testing all the same test?
9. If a negative integration test passes because Vault was unavailable, what additional evidence is needed to confirm the policy actually rejected the request?
10. What data must never be printed to build logs even when using a Vault dev container?

## 21. Summary

An **ephemeral Vault server** enables Spring Vault integration testing against the **real Vault API**, rather than only mocking Java methods. Testcontainers/JUnit 5 lets you spin up a Vault dev container, create KV v2 mounts, ACL policies, and workload tokens, and verify both allowed and denied cases. The admin token is strictly for fixtures; the application uses a least-privilege token.

When testing **SPRING_VAULT**, distinguish runtime `VaultTemplate` from Config Data bootstrap loading, separate KV/Transit/PKI/Database layers, manage timed tokens/leases carefully, and isolate fixtures between tests. Testcontainers is well suited for verifying integration logic and Vault semantics, while Kubernetes auth, TLS, HA, and production infrastructure must be validated at an appropriate E2E tier.

A reliable integration test suite must have a **positive baseline, negative assertions with verified causes, cleanup, zero secret leaks, and repeatable execution in CI**.

### References

- [Testcontainers for Java — Vault module](https://java.testcontainers.org/modules/vault/)
- [Testcontainers for Java — JUnit 5 integration](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Testcontainers for Java — Networking](https://java.testcontainers.org/features/networking/)
- [HashiCorp Vault — Dev server](https://developer.hashicorp.com/vault/docs/concepts/dev-server)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — ACL policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [Spring Vault — VaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Cloud Vault — Config Data API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
