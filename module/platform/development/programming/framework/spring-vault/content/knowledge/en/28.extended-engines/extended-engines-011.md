# Aligning Server Capabilities with Client Versions

## 1. Why Must Both Sides Be Aligned?

A Java application can compile cleanly against Spring Vault yet still fail at runtime: the Vault server lacks the required secrets engine, the engine is mounted under a different name, a plugin does not expose the expected endpoint, a feature is restricted to Vault Enterprise, or the workload token has not been granted permissions.

The reverse also occurs: the Vault server has a new secrets engine or custom plugin, while the Spring Vault version in use lacks a dedicated Java interface for it. In that case, the application can still interact with the HTTP API endpoints via `VaultOperations.read(…)`, `VaultOperations.write(…)`, or an appropriate HTTP client, provided the server, plugin, and policy support them.

For the **SPRING_VAULT** module, this directly affects KV secret access, workload authentication, tokens/leases, Transit encryption, PKI, and extended engines such as Database, AWS, SSH, TOTP, or custom plugins. Execution capability must be verified against **a specific business requirement**, rather than simply concluding "new Spring Vault + new Vault server" equals compatibility.

Lesson objectives:

- Distinguish **Spring Vault client** version, **Vault server** version, **secrets engine/plugin** version, edition, and mount configuration.
- Verify which endpoints Vault actually supports using inventory evidence and integration tests.
- Decide when to use specialized APIs versus generic `VaultOperations` or an HTTP client.
- Separate missing server features from wrong mounts, missing policies, and JSON schema mismatches.
- Build a compatibility matrix and upgrade workflow to minimize risk for Java workloads.

**Working definition:** A feature is considered *available to a workload* when the client can invoke the API, the server/plugin implements the exact endpoint, the mount is configured, the identity holds the required permissions, and both response and side effects satisfy the tested business contract.

## 2. Six Compatibility Layers to Verify

| Layer | Values to Record | Example Failure |
| --- | --- | --- |
| **Application/client** | JDK, Spring Boot, Spring Cloud Vault, `spring-vault-core` version | Method exists in newer Javadocs but is absent from the built JAR |
| **Vault server** | Server version, Community/Enterprise, seal/HA/namespace status | Enterprise feature unavailable on the current cluster |
| **Plugin/engine** | Engine type, plugin name, configured/running version | Plugin is registered, yet the mount is running an older version |
| **Mount/config** | Mount path, KV version, PKI role, Transit key, TTL, options | Code calls `transit/` while the engine is mounted at `payments-transit/` |
| **Permissions/connectivity** | Auth method, Vault token, ACLs, namespace, TLS | Token has `read`, whereas the endpoint requires `update` |
| **Behavior** | HTTP method, request/response, lease, revocation, error shape | JSON structure changed, or leases are not handled |

One layer passing does not imply the remaining layers pass. Specifically, **Vault server version is not Spring Vault client version**, **plugin version is not Vault server version**, and **KV engine version 1/2 is not Vault server API version**.

### 2.1. Example: Same Word "Version," Different Meanings

~~~text
Java app:
  spring-vault-core = <version in runtime dependencies>
  Java/JDK          = <JVM runtime version>

Vault cluster:
  server version    = <version from vault status>
  edition           = <Community / Enterprise>

Secrets engine:
  mount path        = secret/
  engine type       = kv
  KV API version    = 2
  plugin version    = <running plugin version>

Workload:
  namespace         = <namespace if applicable>
  auth role         = <workload role>
  ACL               = read secret/data/orders/config
~~~

These fields must be gathered from each actual runtime environment. Never assume that because client code is "newer" than the server it is guaranteed compatible: each project maintains its own versioning and changelog.

## 3. Inventorying the Vault Server, Engines, and Plugins

Use the Vault CLI authenticated against a **test/staging environment** with appropriate inventory permissions:

~~~bash
# Installed CLI version; does not necessarily match the server.
vault version

# Server version, sealed/HA status, connectivity to the cluster.
vault status

# Which engines are mounted, and at what mount paths?
vault secrets list

# Needed to inspect KV options, plugin version, and running version.
vault secrets list -detailed

# Plugins registered in the catalog; requires appropriate admin permissions.
vault plugin list secret
~~~

| Information Source | Meaning | What Cannot Be Inferred |
| --- | --- | --- |
| `vault version` | Locally installed CLI version | Does not verify the remote Vault server binary version |
| `vault status` | Status and server version of the connected cluster | Does not show whether a specific plugin/role is healthy |
| `vault secrets list` | Enabled mount paths and engine types | Does not prove endpoints under a mount execute properly |
| `vault secrets list -detailed` | Options, TTLs, and mount plugin version/running version | Does not prove application token ACLs |
| `vault plugin list secret` | Plugins present in the catalog | Does not prove a plugin is mounted or running |

Corresponding HTTP APIs are also useful in inventory tooling:

- `GET /v1/sys/health` reports status, `version`, and some HA info; codes 200/429/472/473/501/503 represent health states, not "feature supported" flags. Some health endpoint requests must target the root namespace.
- `GET /v1/sys/mounts` and `GET /v1/sys/mounts/{path}` list mounted engines and configs, though inventory permissions may be restricted.
- `GET /v1/sys/plugins/catalog` lists cataloged plugins, which is insufficient to confirm which plugin runs at a specific mount.
- `POST /v1/sys/capabilities-self` returns the capabilities of the **current token** across a list of paths.

Example checking a workload token in staging:

~~~bash
# Run using VAULT_TOKEN of the identity under inspection.
vault token capabilities secret/data/orders/config
vault token capabilities payments-transit/encrypt/orders-key
vault token capabilities pki_int/issue/orders-server
~~~

**Distinguish permissions from capability:** an `update` capability on `payments-transit/encrypt/orders-key` does not prove Transit is mounted, the key exists, the algorithm is supported, or the request body is valid. Conversely, `deny` can result from a policy or namespace rather than the server lacking the endpoint.

If runtime tokens cannot read `sys/mounts`, operations or deployment pipelines with dedicated permissions should provide an inventory snapshot. Never grant admin permissions over all mounts solely for health checks.

### 3.1. Plugin Versions Must Be Checked at the Mount

Vault supports auth, secret, and database plugins. External/discrete plugins can have version lifecycles independent of the Vault server; the same plugin type may run on multiple mounts at different versions. `vault secrets list -detailed` shows **Version** and **Running Version** when available; these two values can differ if configuration changed without reloading the plugin.

Therefore, a compatibility report must record the **running version**, not just the version in the plugin catalog. A plugin can be registered in the catalog yet still fail at runtime due to startup, dependency, or binary issues.

## 4. Map of Specialized vs. Generic APIs in Spring Vault

Spring Vault offers convenient extensions for several secrets engines, but not every Vault plugin has a matching Java interface.

| Feature / Engine | Typical Java Entry Point | What Must Be Verified |
| --- | --- | --- |
| KV v1 | `VaultKeyValueOperations` with `KeyValueBackend.KV_1` | Mount runs KV v1; path omits `data/` |
| KV v2 | `VaultKeyValueOperations` with `KeyValueBackend.KV_2` | Mount runs KV v2; `data/`/`metadata/` paths, CAS/versioning |
| Transit | `VaultOperations.opsForTransit(path)` | Exact Transit mount, key, algorithm, context, and ACLs |
| PKI | `VaultOperations.opsForPki(path)` | Issuer/CA/role, SAN, TTL, issue/sign ACLs |
| Transform (Enterprise) | `VaultTransformOperations` if client supports it | Edition/license, role, template, mount, and policy |
| Token/System | Specialized Vault token/system operations APIs | Token scope, endpoint, capability |
| Database credentials | `VaultOperations.read("database/creds/{role}")` | Database plugin, role, lease, username/password schema |
| AWS/SSH/TOTP/custom | `VaultOperations.read/write` or HTTP client | Plugin-specific path, method, body, schema, TTL |

**Rule:** Specialized Java interfaces assist with mapping and save assembling paths/responses manually, **but they do not create engines on the server**. Conversely, the absence of a dedicated Java interface does not mean the server lacks support for that engine.

Modern Spring Vault supports generic `read` (HTTP GET), `write` (HTTP POST), `list`, `delete`, and lower-level HTTP callbacks. For engine APIs requiring PATCH, specialized DELETE, or methods outside existing helpers, select the appropriate client/method per the API docs. Never try to turn POST into PATCH simply by changing the path.

## 5. Classic Case: KV v1 vs. KV v2

The same `kv` engine type can serve two API versions:

~~~text
Mount secret/ running KV v1:
  GET /v1/secret/orders/config

Mount secret/ running KV v2:
  GET /v1/secret/data/orders/config
  GET /v1/secret/metadata/orders/config
~~~

This is the **KV API version**, not the Vault HTTP API `/v1` prefix or Vault server version. One Vault server can simultaneously serve KV v1 at `legacy-secret/` and KV v2 at `secret/`.

Once a mount is known to be KV v2:

~~~java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

VaultKeyValueOperations kv =
        vaultOperations.opsForKeyValue("secret", KeyValueBackend.KV_2);

VaultResponse result = kv.get("orders/config");
// 'orders/config' is relative to the 'secret/' mount.
~~~

If code selects KV v2 while the mount runs v1, a request goes to `secret/data/orders/config`, which the v1 engine does not support. That is a mount/API mapping error, **not evidence that the Vault server is too old**.

Starting in **Spring Vault 4.1**, the `opsForKeyValue(String path)` overload can auto-detect the KV backend version by querying Vault. This single-argument method **depends on client version**: code calling it will not compile if the JAR in use lacks that API. Auto-detection also depends on metadata endpoints and policies; in tightly restricted environments, explicitly configure the KV version and use the explicit overload after verification.

CLI reference:

~~~bash
vault kv get -mount=legacy-secret orders/config
vault kv get -mount=secret orders/config
~~~

The Vault CLI masks several HTTP path differences. When writing HTTP clients directly, cross-check the real engine API paths rather than relying solely on a CLI command succeeding.

## 6. Extended Engine Case: Database Credentials

Suppose the environment has the Database engine at `database/` and a `orders-readonly` role configured to issue short-lived PostgreSQL credentials. Spring Vault can call the generic `VaultOperations.read(String)` API:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersDbCredentials {

    private final VaultOperations vault;

    public OrdersDbCredentials(VaultOperations vault) {
        this.vault = vault;
    }

    public CredentialLease requestCredential() {
        // This GET creates dynamic credentials and a lease in Vault.
        // Call only when business logic actually needs credentials issued.
        VaultResponse response =
                vault.read("database/creds/orders-readonly");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Vault returned no credentials per verified contract");
        }

        Map<String, Object> fields = response.getData();
        Object rawUser = fields.get("username");
        Object rawPassword = fields.get("password");

        if (!(rawUser instanceof String username) || username.isBlank()
                || !(rawPassword instanceof String password)
                || password.isBlank()) {
            throw new IllegalStateException(
                    "DB credential schema is not yet supported");
        }

        return new CredentialLease(
                username, password, response.getLeaseId());
    }

    public record CredentialLease(
            String username, String password, String leaseId) {}
}
~~~

Mandatory preconditions for this example:

1. Spring Vault client includes `VaultOperations.read` and `VaultResponse`.
2. Server has mounted the Database engine at `database/`, configured the DB connection plugin, and created role `orders-readonly`.
3. Workload token holds `read` capability on `database/creds/orders-readonly`.
4. Response includes `data.username`, `data.password`, and valid lease metadata; credentials have been tested against the DB with expected privileges.
5. Application manages TTL/leases, renewal/revocation, and connection pool swapping upon expiration.

**Important:** Even though it uses HTTP GET, this endpoint **has side effects**: Vault creates dynamic credentials and a lease. Never call it every second in a liveness probe, and never fetch credentials merely to "test if the endpoint exists." A record holding a password is only a modeling illustration; in production, minimize variable lifetime, never log/serialize passwords, and protect crash dumps.

A custom engine might use `POST my-engine/issue` with a completely different schema. Never hardcode a database parser across all new engines. Consult documentation for the **exact running plugin version** and build a matching data model.

## 7. Enterprise Features and Custom Plugins

A client may include `VaultTransformOperations`, yet a Vault Community cluster lacks the corresponding Transform feature. Upgrading a Java JAR does not alter the server's edition, license, engine mounts, or ACLs.

| Observed Evidence | What Can Be Claimed | What Cannot Yet Be Claimed |
| --- | --- | --- |
| `VaultTransformOperations` class exists in JAR | Client can call the Java API | Server has the Transform engine, license, and policy |
| Plugin `my-plugin` appears in catalog | Plugin is registered with Vault | Plugin is mounted or healthy at runtime |
| `vault secrets list` shows `my-plugin/` | Engine is declared at that mount | Specific Running Version or endpoint behaves properly |
| API succeeds with a lab root token | Endpoint works under broad privileges | Workload token has corresponding permissions |
| API returns HTTP 200 | One request succeeded | Schema, lease, and side effects satisfy domain needs |

External plugins also involve binary/OCI runtime, Vault plugin protocol/SDK, external service dependencies, and running versions. A registered plugin may fail to initialize or be incompatible with the server when serving requests. Inspect server/plugin health logs in an environment with operator access.

If a new engine exposes an API not yet wrapped by Spring Vault, choose between two verified options:

- Call the endpoint via `VaultOperations.read/write` when HTTP GET/POST and JSON schemas fit.
- Use an HTTP client integrated with Vault authentication/session/TLS and the documented method when PATCH, DELETE, custom headers, or non-standard responses are required.

Never build an automatic "fallback" to another endpoint just because it returns 200: that can weaken data protection or escalate permissions.

## 8. Workflow to Determine Whether a Feature Is Truly Available

~~~mermaid
flowchart TD
 A["Finalize business need and target endpoint"] --> B["Check API of Spring Vault version being built"]
 B --> C{"Specialized Java method exists?"}
 C -->|Yes| D["Use matching interface and exact mount path"]
 C -->|No| E["Select generic Vault HTTP API per contract"]
 D --> F["Check Vault edition/server/plugin Running Version"]
 E --> F
 F --> G{"Engine/role/key configured at mount?"}
 G -->|No| H["Report missing config/feature to operations"]
 G -->|Yes| I["Verify workload token, namespace, and ACLs"]
 I --> J{"Required capabilities present?"}
 J -->|No| K["Adjust policy or identity per least privilege"]
 J -->|Yes| L["Run integration contract test on test/staging Vault"]
 L --> M{"Schema and side effects match?"}
 M -->|Yes| N["SUPPORTED: evidence ready for rollout"]
 M -->|No| O["BLOCKED/UNKNOWN: record root cause and remediation"]
~~~

A feature **must not be marked SUPPORTED** simply because the server version exceeds a threshold noted in a changelog. Beyond version numbers, mount/role configuration, permissions, and behavioral tests must all pass.

Record these fields for each feature:

| Attribute | Illustrative Example |
| --- | --- |
| Feature ID | `db-orders-readonly` |
| Vault API | `GET database/creds/orders-readonly` |
| Mount/engine/plugin | `database/` and running database plugin |
| Client API | `VaultOperations.read(String)` |
| Spring Vault/JDK | Actual versions in runtime |
| Vault server/edition | Version and Community/Enterprise from environment |
| Plugin Running Version | From mount inventory |
| Identity and policy | Workload auth role, `read` on exact path |
| Response contract | `username`, `password`, `lease_id`, `lease_duration` |
| Test | Issue credential, connect to DB, revoke lease |
| Outcome | `SUPPORTED`, `BLOCKED`, or `UNKNOWN` plus evidence |

`UNKNOWN` is a valid status when an environment or identity has not yet been provided for testing. Never turn "no evidence of missing feature" into "supported."

## 9. Resolving Client Dependencies Accurately

In Java, the version loaded at runtime can differ from the version directly visible in a Gradle/Maven declaration due to BOMs, starters, or dependency mediation.

Example with Maven:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.vault:spring-vault-core
~~~

Example with Gradle:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-vault-core \
  --configuration runtimeClasspath
~~~

These commands are suggestions for learners to run in their own projects; no build was executed here. When using a Spring Cloud Vault starter, also check the Spring Boot/Spring Cloud versions and the `spring-vault-core` version resolved in the dependency graph.

**Javadocs must match the actual client version.** For example, Spring Vault 4.1 docs specify Java SE 17+ and introduce new overloads for KV backend detection; do not assume those APIs exist in every 3.x/4.0 release. When a new method is needed, read the changelog/migration guide and upgrade the client according to your project's framework compatibility matrix. A general baseline listed in Getting Started does not imply every newly added Vault server endpoint works against every Vault version meeting that baseline.

On the Vault side, record accurately:

~~~text
environment          : staging
vault_endpoint       : https://vault-staging.example.test
vault_server_version : <from live cluster>
vault_edition        : <from live cluster>
vault_namespace      : <if applicable>
engine_mount         : database/
engine_type          : database
plugin_running_ver   : <from inventory>
spring_vault_version : <from runtime JAR>
jdk_runtime_version  : <from runtime>
workload_auth        : <Kubernetes/AppRole/...>
workload_identity    : <role name, not Vault token>
feature_endpoint     : database/creds/orders-readonly
~~~

Placeholder values must be filled using live facts from **the same environment at the same testing time**. If production differs from staging in plugin version or mount, staging test results cannot certify full production support.

## 10. Safe Capability Detection

Some endpoints like `sys/health` do not verify specific features. Other endpoints labeled "read" have side effects, such as `database/creds/...` issuing credentials, `pki/issue/...` issuing certificates, and `transit/keys/.../rotate` rotating keys.

Never call resource-creating endpoints on every startup, readiness probe, or liveness probe just to ask whether the server supports them.

Recommended verification sequence:

1. **Static client check:** lock down library version, methods, request models, and deployment feature flags.
2. **Admin inventory:** inspect Vault server edition, mounts, plugin Running Version, KV options, and relevant roles/configs.
3. **ACL check:** use the workload identity to check capabilities on the exact endpoint (without assuming capability guarantees request validity).
4. **Read-only probe:** call only endpoints *documented as side-effect-free* at controlled frequencies.
5. **Contract integration test:** execute data-creating operations in an isolated test Vault/database and revoke/clean up resources per lifecycle.
6. **Runtime guard:** if evidence is missing or contract checks fail, trigger alerts, return explicit errors, or disable dependent functionality per approved configuration.

Example application feature flag config:

~~~yaml
app:
  vault:
    extended:
      enabled: true
      mount: database
      role: orders-readonly
      contract: database-dynamic-creds-v1
~~~

Here `contract` is merely an identifier **assigned by the application team** to tie into test results, not an API version promised by the Vault server. Never treat `enabled=true` as proof that the server supports the feature.

### 10.1. Error Control and Traceability

For a failed request, log operation type, endpoint template, permitted mount/role names, server/plugin/client versions, HTTP status code, request ID, and latency. Never write Vault tokens, AppRole SecretIDs, PKI private keys, database passwords, sensitive ciphertexts, or Transit plaintexts into logs or traces.

| Symptom | Likely Cause | Next Check |
| --- | --- | --- |
| Java reports `cannot find symbol` | Method absent from client JAR or wrong import | Check runtime dependencies and version-matched Javadoc |
| 404 on `secret/data/...` | KV v1, wrong mount, missing key, or nonexistent endpoint | Check mount options, KV version, namespace, and exact path |
| 403 at `sys/mounts` | Identity lacks inventory permissions | Ask ops role for inventory; do not treat as missing engine |
| 403 at business endpoint | ACL/auth role/namespace/parameter constraint denied | Inspect workload token and actual path/method |
| 400/405 | Body/parameter/method incompatible with API/plugin version | Check endpoint docs for exact version and HTTP method |
| 5xx/timeout | Vault/plugin/backend/DB/HA or network error | Check server/plugin logs, circuit breakers, timeouts, bounded retries |
| HTTP 200 yet Java mapping fails | JSON schema differs from contract | Inspect sanitized body, required fields, and data types |
| Staging OK, production fails | Plugin version, edition, mount, or policy mismatch | Compare manifests and run smoke test with real identity |

In particular, **403/404 is not sufficient to conclude the server lacks a feature**. The system may simply lack permissions or target the wrong namespace/mount. Classification must rely on multiple pieces of evidence rather than infinite retries or automatically falling back to riskier APIs.

## 11. Layered Compatibility Testing

| Test Layer | Verifies | Does Not Verify |
| --- | --- | --- |
| Unit test / mock | Mapping code, error branches, method existence | Real server mounts, ACLs, or plugins |
| HTTP contract test with stub | Method/path/body, JSON mapping, error codes | Whether real Vault implements that exact contract |
| Integration test with test Vault | Engine/role/policy, real requests, and side effects | Whether production is configured identically |
| Staging smoke test | Real staging stack versions work together | Whether production has identical versions/permissions |
| Controlled production canary | New workload version runs in production at small scope | Long-term TTL/lease/scale issues emerging over time |

For the Database engine, a meaningful integration test:

1. Uses a test Vault and test database; mounts the engine and plugin at the **target version**.
2. Provisions database connection/role `orders-readonly` with ACLs granting only `read` on the credential issuance path.
3. Invokes the app via `VaultOperations.read("database/creds/orders-readonly")`.
4. Verifies `data.username`, `data.password`, lease metadata, and actual DB user privileges on the test database.
5. Revokes the lease or lets it expire per scenario, verifying the credential is invalidated per plugin/backend behavior.
6. Tests wrong mounts, nonexistent roles, unauthorized tokens, and backend outages; confirms errors leak no credentials.
7. Records Vault server/plugin Running Version, Spring Vault/JDK, mount options, identity, and test timestamp.
8. Repeats after changing any version, policy, mount, or schema.

Example assertions in an integration test:

~~~java
VaultResponse response =
        vaultOperations.read("database/creds/orders-readonly");

assertNotNull(response);
assertNotNull(response.getData());
assertInstanceOf(String.class, response.getData().get("username"));
assertInstanceOf(String.class, response.getData().get("password"));
assertFalse(((String) response.getData().get("username")).isBlank());
~~~

Because this request creates a lease, **the test must clean up resources** and never print `password` to test reports. If your project's JUnit version lacks `assertInstanceOf`, substitute an equivalent assertion.

For KV, verify v1/v2, CAS, and metadata; for Transit, verify key/algorithm/context and encrypt/decrypt/rewrap; for PKI, verify issuer, role, TTL, SAN, and CA chain; for other plugins, verify exact operations against the plugin schema.

## 12. Upgrading Safely

There is no universal rule that server-first or client-first upgrades apply to every situation. The right order is governed by the target feature and corresponding compatibility documentation.

1. **Snapshot current state:** record server/edition, plugin Running Version, mounts/options, Spring Vault/JDK, auth/policies, and passing test suites.
2. **Define the new feature:** specify endpoints and contracts; review release notes for Vault, plugins, Spring Vault, and dependency-managing frameworks.
3. **Test in a target-like environment:** use matching plugins/mounts/identities and configs; run regression tests for related KV, token/lease, Transit, and PKI flows.
4. **Upgrade layer by layer safely:** server/plugin first if endpoints require a newer server; client first if source code needs new methods, provided remaining layers stay compatible.
5. **Run integration/contract tests and test rollback:** verify existing data/leases keep working and error handling remains safe.
6. **Canary rollout:** enable the feature flag at small scope and watch 4xx/5xx rates, latency, renew/revoke, and auth/schema errors.
7. **Update manifest:** record exact running versions/configs and PASS evidence for future upgrades.

Never "fix" errors by switching mount paths blindly or stripping policy checks just to get a 200 response. For secret-managing engines, an API returning 200 while hitting the wrong namespace/key or bypassing versioning/rotation remains a security/business defect.

## 13. Comprehensive Practice Exercise

Suppose a service requires two capabilities: issuing Database credentials via `database/` and encrypting data via Transit mounted at `payments-transit/`. Operations states that the staging cluster already has both mounts.

Gather evidence according to this table:

| Feature | Endpoint | Client API | Minimum Permission | Tests |
| --- | --- | --- | --- | --- |
| DB credential | `GET database/creds/orders-readonly` | `VaultOperations.read` | `read` | Schema, DB connection, TTL/lease, revocation |
| Transit encrypt | `POST payments-transit/encrypt/orders-key` | `opsForTransit("payments-transit")` | `update` | Ciphertext, key version, round-trip in test |

For each feature, inspect server version/edition, actual plugin/mount, identity policy, schema, and side effects. Conclude `SUPPORTED`, `BLOCKED`, or `UNKNOWN` with evidence. If Database returns 403 while Transit succeeds, check the Database policy **before** proposing a Vault server upgrade. If the Database plugin version differs between staging and production, record it in the deployment risk log.

Sample report template:

~~~text
Environment         : staging
Feature             : db-orders-readonly
Vault server/edition: <from environment>
Plugin Running Ver  : <from mount>
Spring Vault + JDK  : <from runtime>
Mounted engine      : database/
Auth / ACL          : <verified identity and capabilities>
Contract test       : PASS / FAIL / NOT_RUN
Decision            : SUPPORTED / BLOCKED / UNKNOWN
Reason / evidence   : <test id, HTTP status, sanitized error path>
~~~

Never fabricate version numbers or mark PASS without executing real tests. For sensitive credentials, record only test metadata and sanitized error codes.

## 14. Self-Assessment Questions

1. Why can Java code using `opsForTransit` still fail at runtime even with a recent Spring Vault version?
2. How do `Vault server version`, `plugin Running Version`, and `Spring Vault client version` differ?
3. Why is `vault plugin list secret` insufficient to prove a plugin is actively serving endpoints at a mount?
4. When Spring Vault lacks a dedicated class for a new engine, what options do you have?
5. How does the KV v2 API differ from KV v1, and how does that relate to mount options?
6. Why is an `update` permission from `sys/capabilities-self` insufficient to guarantee a request will succeed?
7. Why is `GET database/creds/orders-readonly` unsuitable as a per-second probe?
8. Does having `VaultTransformOperations` on the client guarantee Vault Community supports Transform?
9. What evidence is required to conclude that a new engine's schema/lease behavior meets business needs?
10. If production runs a different plugin version than staging, what additional testing and documentation are required before rollout?

## References

- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultOperations Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — Getting Started, platform requirements](https://docs.spring.io/spring-vault/reference/introduction/getting-started.html)
- [Spring Vault — Vault repositories and mount metadata](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
- [HashiCorp Vault — HTTP API and compatibility](https://developer.hashicorp.com/vault/api-docs)
- [HashiCorp Vault — System Health API](https://developer.hashicorp.com/vault/api-docs/system/health)
- [HashiCorp Vault — System Mounts API](https://developer.hashicorp.com/vault/api-docs/system/mounts)
- [HashiCorp Vault — Capabilities Self API](https://developer.hashicorp.com/vault/api-docs/system/capabilities-self)
- [HashiCorp Vault — Plugin ecosystem and versioning](https://developer.hashicorp.com/vault/docs/plugins)
- [HashiCorp Vault — Secrets list and Running Version](https://developer.hashicorp.com/vault/docs/commands/secrets/list)
- [HashiCorp Vault — Plugin Catalog API](https://developer.hashicorp.com/vault/api-docs/system/plugins-catalog)
