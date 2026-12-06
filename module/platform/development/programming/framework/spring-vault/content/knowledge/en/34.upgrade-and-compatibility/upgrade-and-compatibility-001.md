# Inventorying Vault, Spring, and HTTP Transport Versions

A Java application using **Spring Vault** may work fine today yet fail after upgrading Spring Boot, changing the Java runtime, updating the HTTP client, or upgrading the Vault server. The cause is not necessarily a change in the `VaultTemplate` API: sometimes a dependency changes transitively, the TLS truststore differs, a different default client is selected, or an auth method/secrets engine enforces new behavior.

In the **Upgrade and Compatibility** chapter of the `SPRING_VAULT` module, the first step is to **accurately inventory the running versions and transport choices** before attempting an upgrade. This connects to the entire Spring Vault application lifecycle: workload authentication, Vault policy permissions, KV secrets, tokens/leases, Transit encryption, PKI, monitoring, and integration tests.

**The expected outcome** is a verifiable record: *which exact version the Vault server is running, which versions of Spring Vault/Spring Framework/Spring Boot the Java client is loading, and which HTTP transport/TLS configuration requests actually travel through*. This serves as input evidence for the change plan; it is not a guarantee that every pair of versions will be compatible just because the code compiles.

> **Key principle:** **Declared dependency ≠ resolved dependency ≠ running JAR ≠ actually selected transport.** You must collect all four; never infer from `pom.xml`/`build.gradle` and conclude that production uses those exact versions.

## 1. Why Inventory Layer by Layer?

An actual request traverses multiple layers, and layers can be upgraded independently:

```mermaid
flowchart TD
    A["Java Application<br/>Java runtime / Spring Boot"] --> B["Spring Framework + Spring Vault"]
    B --> C["VaultTemplate / VaultOperations<br/>VaultClient or version-appropriate client"]
    C --> D["HTTP abstraction<br/>RestTemplate / RestClient / WebClient"]
    D --> E["Actual transport<br/>JDK HttpClient / Apache / Reactor Netty / Jetty"]
    E --> F["TLS truststore, proxy, DNS, pool, timeout"]
    F --> G["Load balancer / Vault Agent / Vault cluster"]
    G --> H["Vault server version<br/>auth + KV/Transit/PKI engines"]
```

Questions with **different answers**:

- `vault version` on a laptop reports the **Vault CLI binary**, not whether the server the application connects to runs the same version.
- `java -version` on a developer's machine reports the JDK on that machine, not whether the JDK inside a production container or pod is identical.
- `spring-vault-core` in a build file shows the requested dependency, not necessarily the final version after BOMs, dependency management, constraints, or conflict resolution run.
- Using `VaultTemplate` in an application does not prove by itself that it uses Apache HttpClient, `RestTemplate`, or JDK `HttpClient`. The path depends on the Spring Vault generation, wiring, classpath dependencies, and request factory/connector configuration.
- A new Vault server is not necessarily what breaks the application; changes to policies, KV mount versions, TLS certificates, or auth roles can produce similar symptoms.

To avoid misattributing root causes, record versions **before and after the change** alongside system state, test results, and collection sources.

## 2. Minimum Baseline Profile Before Upgrading

| Group | Must Record | Evidence Source |
|---|---|---|
| **Vault server** | Version, build date if disclosed, edition, node/cluster, Vault namespace if any | `vault status` and `/v1/sys/seal-status` on the target endpoint |
| **Vault CLI/Agent** | CLI version; Vault Agent version if a sidecar/agent is used | `vault version`/binary info from the exact container/host |
| **Secrets engines/auth** | Mount path, KV v1/v2, mount type, auth method, and related roles | Deployment config and mount/tune APIs per granted permissions |
| **JDK/JVM** | Java feature + patch version, vendor, runtime image/digest | `java -version` directly inside the runtime |
| **Spring** | Spring Boot, Spring Framework, Spring Vault core, Spring Cloud Vault if used | Build dependency graph + runtime JAR metadata |
| **Other dependencies** | Spring Security, Jackson, Spring Web/WebFlux, HTTP client, Reactor if used | Resolved runtime classpath |
| **HTTP stack** | Client API, **selected** request factory/connector, implementation, and version | Spring configuration, runtime diagnostics, HTTP instrumentation |
| **TLS/network** | CA trust source, truststore type, TLS protocol, mTLS, proxy/LB, and timeout/pool | Redacted deployment config, safe handshake/probe |
| **Artifact** | Commit SHA, application version, container image digest, deployment time | Build metadata, registry/orchestrator |
| **Functional tests** | Auth, KV, token/lease, Transit, PKI, timeout, HTTP status | Integration tests run with test tokens/secrets |

For each row, separate **“observed”** from **“inferred from configuration”**. If permissions to query the Vault server are missing or the runtime request factory cannot be determined, record `UNKNOWN` and the reason rather than filling in an “approximate” version.

## 3. Inventorying the Exact Vault Server Version

### 3.1. Distinguishing Vault CLI from Vault Server

Example operator commands:

```bash
# Version of the vault CLI running on the current machine/container.
vault version

# Server status at VAULT_ADDR (may differ from CLI version).
vault status -format=json
```

`vault version` checks the **client binary**. `vault status` queries the server and typically displays `Version`, `Build Date`, sealed status, HA mode, and some cluster details. The `vault status` command returns **exit code 2 if Vault is sealed**, so an inventory script should not treat every non-zero exit code as “unable to retrieve info” and discard the output; check the sealed state separately.

In HA environments, nodes may be undergoing a rolling upgrade and therefore not all share the same version at every moment. Record the **observation timestamp**, the endpoint or node queried, and the traffic scope passing through the load balancer. Do not treat querying a single hostname once as proof that every node has been upgraded.

### 3.2. Using the Status API When Vault CLI Is Unavailable

Standard API for observing seal status:

```http
GET /v1/sys/seal-status
```

Shell example with verified TLS:

```bash
# Run on an inventory machine that trusts the right CA; do not use -k.
curl --fail-with-body --silent --show-error \
  --cacert /path/to/vault-ca.pem \
  "https://vault.example.internal:8200/v1/sys/seal-status"
```

The response may contain:

```json
{
  "initialized": true,
  "sealed": false,
  "version": "X.Y.Z",
  "build_date": "<build-date-if-disclosed>",
  "storage_type": "raft"
}
```

This is an **abbreviated illustrative JSON**, not data captured from an actual cluster. The `sys/seal-status` endpoint does not require a client token under standard API rules, but **version/build information may be redacted** by listener security configuration. If you see `version=""` or `n/a`, record `NOT_DISCLOSED`; do not attempt to access admin APIs with a root token solely to retrieve this information.

The command above only checks endpoint reachability. A cluster returning sealed/standby is not the same as a ready cluster serving all traffic. Do not use the status API in place of real KV/Transit and authentication functional tests.

### 3.3. Recording Additional Vault Components That Affect Compatibility

Server version info alone does not reflect the full workload contract. At minimum, record:

| Component | What to Know | Examples of Differences |
|---|---|---|
| **Auth mount** | `auth/kubernetes/`, `auth/approle/`, JWT, or cloud auth; role config | Login endpoint, TTL, bound claims, audience, policies |
| **KV mount** | Whether `secret/` is KV v1 or KV v2 | KV v2 HTTP paths include `data/`, `metadata/`, and versions |
| **Transit mount** | Key name, key type, minimum key version, derived/context | Encrypt/decrypt policies and ciphertext format |
| **PKI mount** | Issuer/role, chain/trust, TTL, and algorithm | Certificate request/response, private key, and SAN |
| **Database engine** | Dynamic/static role, lease TTL, connection plugin | Credential lifecycle and lease renewal |
| **Namespace** | `X-Vault-Namespace` header if using Vault Enterprise | Logical paths may look identical while scopes differ |
| **Vault Agent/proxy** | Agent version and whether auto-auth/caching is used | Can alter how clients obtain tokens, cache responses, and handle TLS |

Only use admin APIs to inspect mounts/auth when authorized, and never include full role credentials, bootstrap secrets, or sensitive auth config in reports. Typically the record only needs **mount type, tuning, and policy fingerprint/ID, not secret contents**.

## 4. Inventorying Java, Spring Boot, Spring Framework, and Spring Vault

### 4.1. Versions Are Related, Not Synonymous

A Spring Boot application can have the following version layers:

```text
Container OS / runtime image
  └── Java vendor + feature + patch (e.g., Java 17/21/...)
      └── Spring Boot version
          └── Spring Framework version
              ├── spring-web / spring-webflux
              ├── Spring Vault (spring-vault-core)
              ├── Spring Cloud Vault (if used)
              ├── Jackson and codecs
              └── HTTP transports / TLS provider
```

Spring Boot manages many dependencies via its BOM. If Spring Cloud Vault is used, there is also typically a **Spring Cloud release train/BOM** that must be compatible with the Spring Boot line. `spring-vault-core` can be pulled in **directly** or **transitively** through the Spring Cloud Vault starter.

For newer Spring Vault generations, official documentation may require a specific Spring Framework/Java line. **Do not apply documentation from Spring Vault `current` to an application running an older Spring Vault version**. Always select the **exact documentation version** when evaluating Java, Spring Framework, and HTTP stack requirements.

Example of a major change: **Spring Vault 4.x** introduces/continues developing the `VaultClient` API backed by `RestClient`; `VaultTemplate` constructors relying on `RestTemplateBuilder` or `ClientHttpRequestFactory` were marked deprecated in the **4.1** Javadoc in favor of constructors based on `VaultClient`. This does not mean every earlier Spring Vault version has the same client abstraction or the same default transport. Always check the API of the version your application actually uses.

### 4.2. Getting the Actual Running JDK

In the container/pod or host running the application, run:

```bash
java -version
```

Record: Java feature version, patch/build, vendor, CPU architecture, and JVM flags affecting networking/TLS. If the application is deployed in a container, the **build JDK** and **runtime JDK** may differ. Building on a newer Java version does not prove an older runtime can execute the generated bytecode.

Where non-sensitive Java runtime diagnostics are available:

```java
String runtime = System.getProperty("java.runtime.version");
String vendor = System.getProperty("java.vendor");
String javaHome = System.getProperty("java.home");

// Only record runtime/vendor in an inventory with proper access control.
// javaHome is an infrastructure path: it may not need to be exported externally.
```

Do not call `System.getenv()` and print every environment variable to “inventory” the app; this easily leaks `VAULT_TOKEN`, `SECRET_ID`, JWTs, or passwords.

### 4.3. Reading Spring Versions at Runtime Without a Token

You can read versions from APIs and loaded JAR metadata:

```java
import org.springframework.boot.SpringBootVersion;
import org.springframework.core.SpringVersion;
import org.springframework.vault.core.VaultTemplate;

public final class SpringRuntimeInventory {

    public static void main(String[] args) {
        String bootVersion = SpringBootVersion.getVersion();
        String frameworkVersion = SpringVersion.getVersion();
        String vaultVersion =
                VaultTemplate.class.getPackage().getImplementationVersion();

        System.out.println("Spring Boot: " + bootVersion);
        System.out.println("Spring Framework: " + frameworkVersion);
        System.out.println("Spring Vault: " + vaultVersion);
    }
}
```

This example is a **diagnostic** method and does not require calling Vault. `getImplementationVersion()` depends on the JAR's `MANIFEST.MF` and **may return `null` when running from an IDE, exploded classes, or other packaging**. In that case, do not guess the version; check the resolved dependency graph and artifact metadata. If you do not want the application printing to the console, collect versions via authorized build/runtime inventory tooling.

Do not expose detailed version/system information in business API endpoints. A version inventory is operational/security data and should be stored in internal reports with appropriate read permissions.

## 5. Finding Actual Dependency Versions with Gradle

For Gradle projects, the commands below are **instructions for your environment** and do not need to be executed while reading:

```bash
# Gradle wrapper version + Java version used by Gradle.
./gradlew --version

# Actual runtime dependency tree after resolution.
./gradlew dependencies --configuration runtimeClasspath

# Trace Spring Vault and Spring Framework resolution.
./gradlew dependencyInsight \
  --dependency spring-vault-core \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-web \
  --configuration runtimeClasspath

# Check Apache HttpClient driver (if present).
./gradlew dependencyInsight \
  --dependency httpclient5 \
  --configuration runtimeClasspath
```

On Windows, use `.\gradlew.bat` or the corresponding wrapper command. These commands output dependency metadata rather than secret values; however, the output can reveal internal repository paths and should be stored in appropriate build artifact storage.

**What to look for in the output:**

- `requested` and **`selected`** may differ due to the Spring Boot BOM, Spring Cloud BOM, platform constraints, and conflict resolution.
- `spring-vault-core` may resolve to a different version than the direct dependency in the build file.
- `spring-web`/`spring-webflux` and `spring-core` must align with a compatible Spring Framework line.
- Having `httpclient5` on the classpath **does not prove** the Vault client uses it. The transport may be wired manually or another transport may take precedence.
- `jackson-databind` and Jackson 2/3 artifacts must be cross-checked against the Spring Framework/Vault version in use; this is a common source of serialization errors in major upgrades.

In multi-module builds, run `dependencyInsight` **on the project that actually packages the application**, for example:

```bash
./gradlew :payment-service:dependencyInsight \
  --dependency spring-vault-core \
  --configuration runtimeClasspath
```

`payment-service` is an illustrative module name; do not infer a subproject's runtime dependencies from the root project's dependencies.

### Why Checking Versions in `build.gradle` Alone Is Not Enough

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

This Gradle Kotlin DSL snippet **intentionally omits versions**. It assumes the project has appropriate dependency management/BOM to resolve them. Conversely, even when versions are explicitly declared, constraints, strict versions, or platforms can still alter them. Always inventory **resolved artifacts**, not declared syntax.

For long-term audit records, use dependency lockfiles or an SBOM generated from the exact build artifact, tagged with commit SHA and image digest. Never manually edit versions in a BOM just to force a report to show expected values.

## 6. Inventorying Versions with Maven

For Maven, use:

```bash
# Maven version and Java version used by Maven.
mvn --version

# Application dependency tree.
mvn dependency:tree

# Optionally filter to groups of interest.
mvn dependency:tree -Dincludes=org.springframework.vault,org.springframework

# Print effective POM when tracing dependencyManagement.
mvn help:effective-pom
```

For multi-module projects, run in the exact module that packages the app or pass the appropriate `-pl` module option. In Maven, the dependency tree can reflect dependencies managed by a parent POM or BOM import; not every version is declared in each `<dependency>`.

Cross-reference the artifacts:

| Maven Coordinate | Role | When Present? |
|---|---|---|
| `org.springframework.vault:spring-vault-core` | Spring Vault client API, `VaultTemplate` | When the app uses Spring Vault core |
| `org.springframework.boot:spring-boot` | Spring Boot runtime | Spring Boot applications |
| `org.springframework:spring-core` | Spring Framework base | Most Spring applications |
| `org.springframework:spring-web` | Blocking HTTP abstraction | When using Spring MVC/RestClient/compatible Spring Vault |
| `org.springframework:spring-webflux` | Reactive WebClient | When the app/reactive client requires it |
| `org.springframework.cloud:spring-cloud-vault-config` | Spring Cloud Vault config integration | Only when the app uses it |
| `org.apache.httpcomponents.client5:httpclient5` | Apache HttpClient 5 | When this driver is on the runtime classpath |
| `io.projectreactor.netty:reactor-netty-http` | Reactor Netty transport | When the project selects the corresponding WebFlux/Netty stack |

This is a **reference list**, not a requirement that all artifacts be present simultaneously. A plain `spring-vault-core` app may not use Spring Cloud Vault. Do not assume WebFlux is active simply because Reactor appears in an unrelated branch of the dependency tree.

## 7. HTTP Transport: Inventorying Three Distinct Layers

The difference between a working API and a slow/failing one often lies in the transport:

```text
Business code
   |
   +-- VaultTemplate / VaultOperations
            |
            +-- Spring Vault client abstraction
                     |
                     +-- HTTP API layer:
                     |      RestTemplate / RestClient (imperative)
                     |      WebClient (reactive)
                     |
                     +-- ClientHttpRequestFactory / ClientHttpConnector
                              |
                              +-- JDK HttpClient
                              +-- Apache HttpComponents
                              +-- Reactor Netty
                              +-- Jetty
```

**Do not confuse `RestClient` with JDK `HttpClient`.** `RestClient` is a Spring Framework API, whereas JDK `HttpClient` is a lower-level HTTP transport implementation. Likewise, `WebClient` does not guarantee Reactor Netty is the transport when the connector can be customized.

Spring Vault 4.1 documentation describes `VaultClient` as the HTTP client API for Vault backed by `RestClient`, supporting imperative/reactive HTTP drivers depending on dependencies/configuration. In older generations, `VaultTemplate` may be built using `RestTemplate`/`RestOperations`. Therefore, the inventory must record the **library generation** before inspecting the actual client; do not copy 4.1 configuration into a 2.x/3.x project without checking its Javadoc.

### 7.1. Transport Details to Record

| Item | Question to Answer | Example Inventory Value |
|---|---|---|
| Client API | `VaultTemplate`, `VaultClient`, `ReactiveVaultTemplate`? | “`VaultTemplate`” |
| Spring HTTP client | `RestTemplate`/`RestClient`/`WebClient`? | “`RestClient`” |
| Transport engine | JDK/Apache/Jetty/Reactor Netty? | “Apache HttpClient 5” |
| Library version | Resolved driver version | “per `dependencyInsight`, not yet runtime-verified” |
| TLS | TLS versions, truststore/CA, mTLS? | “TLS via private CA” |
| Network | Proxy, mesh sidecar, gateway, L4/L7 LB? | “service mesh terminating/enforcing mTLS” |
| Timeouts | Connect, read/response, pool acquire | “values from redacted deploy config” |
| Pool | Max per route, total, keep-alive, eviction | “per active config” |
| Observability | HTTP client metrics/traces, retries, error translation | “Micrometer + custom Vault spans” |

Clearly mark whether a value was **observed at runtime** or only found **in configuration**. Seeing `httpclient5` on `runtimeClasspath` does not guarantee `VaultTemplate` uses it, especially when the app creates its own `ClientHttpRequestFactory` or `VaultClientCustomizer`.

### 7.2. How to Determine Which Transport Is Actually Used

Prioritize evidence in this order:

1. **Actual beans/configuration**: where `VaultClient`/`VaultTemplate`, `RestClient`, or `WebClient` and its request factory/connector are created. If Spring Cloud Vault is used, check customizers/settings applied by auto-configuration.
2. **Resolved runtime dependencies**: check for JDK client, Apache HttpComponents 5, Reactor Netty, Jetty; use this to narrow candidates, **do not conclude from the classpath alone**.
3. **Runtime telemetry/tracing and redacted thread dumps**: signs of transport threads/connection pools; do not log raw HTTP headers or Vault responses.
4. **A real probe against a Vault lab**: verify connection reuse, timeouts, and TLS verification; limit requests and never alter production config just to test.
5. **Client configuration specific to that Spring Vault version**: compare against the exact version's Javadoc and “HTTP Client Support” documentation.

With Spring Vault 4.1, `VaultClient` configuration can select the corresponding request factory. **Illustrative** example:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;

// Requires Apache HttpClient 5 on the runtime classpath.
// This snippet only creates the client; it does not configure auth/session lifecycle.
VaultClient vaultClient = VaultClient.builder()
    .endpoint(VaultEndpoint.create("vault.example.internal", 8200))
    .requestFactory(new HttpComponentsClientHttpRequestFactory())
    .build();
```

Production still requires configuring HTTPS, TLS trust, timeouts/pools, and appropriate authentication/session management. **Do not copy a transport-selection snippet while omitting SSL or session configuration.** If you use a custom client that bypasses `VaultTemplate` or `SessionManager`, you can lose supported token renewal and error handling.

### 7.3. Changes to Watch Across Spring Vault Generations

Items to compare across major releases:

- Public client API: do `VaultTemplate`/`VaultOperations` still retain the methods and constructors in use?
- Which constructors/methods are deprecated, or has client configuration shifted from `RestTemplate` to `VaultClient`/`RestClient`?
- Does the default transport change depending on the classpath, especially when Apache HttpClient/Netty/Jackson are added?
- JSON serialization: Jackson 2 vs. Jackson 3, Java Time/record modules, codecs, and DTO type compatibility?
- Exception mapping: are `400`/`403`/`404`/`429`/`5xx` statuses still translated into the exceptions your application handles properly?
- Auth/`SessionManager`: do token login, lookup/renew, and re-authentication flows match the baseline?
- Endpoint operations such as `opsForVersionedKeyValue`, `opsForTransit`, and `opsForPki`: do they preserve the expected payload contract?

**Do not treat deprecated as removed**: it is a warning to plan an API migration before the removal release. Conversely, code compiling with an old constructor is not sufficient proof that client/session/TLS behavior remains unchanged.

## 8. TLS and Proxies Are Compatibility Too, Not Just JAR Versions

When changing the HTTP transport or Java runtime, application behavior can shift:

- **TLS truststore:** How are private CAs loaded? Via JVM `javax.net.ssl.trustStore`, container CA store, or client-specific SSL configuration?
- **Hostname verification/SNI:** Does the certificate have a SAN matching the Vault hostname behind DNS/LB?
- **TLS protocols/cipher suites:** Newer JDKs may disable older protocols/ciphers. Verify that the Vault listener, proxy, and client share compatible protocols.
- **mTLS:** Where client certificates/private keys are stored, expiration, role mapping; do not put private keys into reports.
- **Proxy/service mesh:** `HTTPS_PROXY`/`NO_PROXY`, sidecar interception, header forwarding; Vault namespaces and token headers must not leak through untrusted proxies.
- **Timeout/pool:** connect timeout, response timeout, pool acquire timeout, connection idle/keep-alive; switching transports can alter defaults and increase p99 latency.
- **HTTP redirects/standby:** verify HA/standby redirects, retries during leader failover, and proper preservation of authentication.

Command to inspect the certificate chain using OpenSSL in an **authorized environment**:

```bash
# Do not pass client keys/private keys via the command line.
openssl s_client \
  -connect vault.example.internal:8200 \
  -servername vault.example.internal \
  -verify_return_error </dev/null
```

This command observes the handshake and certificate chain; it does not verify that the Java application uses the same truststore. If the output shows a missing CA inside the container, inspect the JVM's actual truststore and Spring Vault HTTP transport configuration. **Never use `curl -k`, `trustAll`, or disable hostname verification** to work around upgrade errors.

### What Must Not Be Collected in the Inventory

Do not copy `VAULT_TOKEN`, JWTs, `role_id/secret_id`, truststore passwords, client private keys, `auth.client_token` responses, KV values, Transit plaintext/ciphertext, or dynamic database credentials.

What may be recorded:

- Logical config key names or **non-sensitive** secret references.
- Vault auth method and role names restricted to authorized operators.
- Public CA/certificate fingerprints and X.509 expiration dates if policy permits.
- Client library versions, request factory class names, and sanitized timeout/pool configs.
- Probe pass/fail results and HTTP status codes **without response bodies**.

## 9. Creating a Reviewable Inventory Table

The template below is an **illustrative manifest**. `UNKNOWN` means evidence is not yet available; `x.y.z` is a **placeholder and does not represent an installed version**.

```yaml
inventory:
  service: payment-gateway
  environment: staging
  captured_at: "<UTC ISO-8601 timestamp>"
  artifact:
    commit: "<git-sha>"
    image_digest: "<sha256-image-digest>"
  vault:
    server_version: "UNKNOWN"
    version_source: "/v1/sys/seal-status on target endpoint"
    cli_version: "UNKNOWN"
    namespace: "not-used-or-redacted"
    kv_mount: "secret/"
    kv_version: 2
    auth_mount: "auth/kubernetes/"
  runtime:
    java_version: "UNKNOWN"
    java_vendor: "UNKNOWN"
    spring_boot: "UNKNOWN"
    spring_framework: "UNKNOWN"
    spring_vault_core: "UNKNOWN"
    spring_cloud_release_train: "NOT_USED"
    jackson_generation: "UNKNOWN"
  http:
    vault_client_abstraction: "VaultTemplate"
    spring_http_api: "UNKNOWN"
    transport_implementation: "UNKNOWN"
    transport_version: "UNKNOWN"
    tls_ca_source: "configured-through-approved-runtime"
    connection_pool: "UNKNOWN"
    timeouts: "UNKNOWN"
  evidence:
    build_runtime_graph: "NOT_COLLECTED"
    runtime_metadata: "NOT_COLLECTED"
    target_vault_probe: "NOT_COLLECTED"
    integration_tests: "NOT_RUN"
```

Do not put this manifest directly into `application.yml` as runtime application configuration: this is a **reporting format**, not a Spring Boot or Spring Vault schema. Update it from build/runtime evidence and restrict access appropriately.

### 9.1. Recording the Provenance of Every Value

Example inventory session:

| Component | Observed Value | Collection Method | Confidence |
|---|---|---|---|
| Vault CLI | `CLI_X.Y.Z` | `vault version` on jump host | **Only** identifies CLI on the jump host |
| Vault server | `VAULT_X.Y.Z` | `GET /sys/seal-status` against staging hostname | Identifies endpoint at probe time |
| Spring Vault | `SPRING_VAULT_X.Y.Z` | Service build `dependencyInsight` + runtime manifest | Strong when matching image digest |
| HTTP transport | `UNKNOWN` | Dependency graph only | Insufficient to determine active factory |
| TLS chain | `VALID_FOR_TARGET` | Handshake test from container runtime | Proves trust/hostname under test conditions |

Tokens such as `CLI_X.Y.Z`/`VAULT_X.Y.Z` are example values only. The goal is to know **why a value is trusted** and **the scope within which the evidence holds**.

### 9.2. Separating Baseline and Target

```text
BASELINE (currently running)
  Java A + Boot B + Framework C + Spring Vault D
  HTTP transport E + Vault server F
  -> auth/KV/Transit/PKI/lease tests PASS

TARGET (planned)
  Java A' + Boot B' + Framework C' + Spring Vault D'
  HTTP transport E' + Vault server F'
  -> accept only when corresponding tests PASS
```

Do not change all of A–F simultaneously without a compelling reason: changing fewer variables helps isolate failures. For major framework upgrades, Java/Spring Boot/Spring Cloud may need to move together per the official compatibility matrix; in that case, treat them as a **jointly tested upgrade unit**.

## 10. From Inventory to a Compatibility Matrix

No single “latest Spring Vault version” number is enough to decide an upgrade. Build a matrix along the **axes that actually affect the client**:

| Axis | What to Cross-Check | Minimum Test |
|---|---|---|
| Vault server × Spring Vault | Auth/secret APIs and features supported by Vault server | `VaultTemplate` KV read, token renew, Transit encrypt |
| Spring Boot × Spring Framework | Framework line managed by Boot/BOM | Context startup, conflict-free dependency graph |
| Spring Cloud Vault × Spring Cloud release train | Which release train supports which Boot line | Config Data import, profiles, Vault auth at bootstrap |
| Spring Vault × Java | JDK requirements of the target version | JVM startup, bytecode/API compatibility |
| Spring Vault × Jackson | Mapper/codec generation, date/time, and response DTOs | JSON mapping for KV v1/v2, PKI/Transit/Database |
| Spring Vault × HTTP transport | Request factory, timeouts, proxy, TLS, and exception mapping | Login/read/encrypt with target transport |
| Vault × auth mount/role | Path, policy, bound audience/claims, and TTL | Workload login and ACL enforcement |
| Vault × secrets engine config | KV v1/v2, Transit key, PKI role/issuer, dynamic lease | Expected payloads, rotation/expiry, and error cases |

### Priority Sources for Confirming Compatibility

1. **Spring Vault reference & Javadoc for the exact target version**, especially “Dependencies”, “HTTP Client Support”, and “Vault Client Access”.
2. **Spring Boot documentation** and the dependency management/BOM for the exact release.
3. **Spring Cloud release train mapping** if using Spring Cloud Vault; do not arbitrarily pair any Spring Cloud version with a new Boot release.
4. **HashiCorp Vault release notes + API docs** for the target server version, especially auth, KV, Transit, PKI, and relevant breaking changes.
5. **Integration tests using a real workload identity in a lab**, because no compatibility matrix knows all of an application's policies, proxies, TLS setup, and internal business flows.

When consulting the `current` Spring Vault docs, note that they may have moved to a newer line than your application. Requirements such as Jackson 3 or the `VaultClient` API may **apply only to newer generations** and should not be assumed backward for older Spring Vault projects.

## 11. Mandatory Smoke Test Suite After Version Changes

At minimum, a Spring Vault application must verify operational behavior, **not just compilation**:

| Scenario | Test Action in Vault Lab | PASS Criteria |
|---|---|---|
| **TLS/transport** | Connect to target hostname via valid CA | Certificate-verified handshake succeeds; appropriate timeouts/pools |
| **Authentication** | Log in with a valid workload role | Receives token with expected policy/TTL; token not logged |
| **KV v2** | Read synthetic versioned secret, test missing key | Correct `data.data`/`Versioned<T>`; `404` handled safely |
| **ACL negative** | Attempt KV write with read-only token | Vault denies request; no unintended privilege escalation |
| **Session lifecycle** | Renew/reauth with short lab TTL | Does not re-login on every request; expired token handled |
| **Transit encrypt** | Encrypt synthetic plaintext, check `vault:vN:...` prefix | No plaintext leakage; receives valid ciphertext |
| **Transit decrypt** | Run only with dedicated decrypt role | Decrypts exact bytes; encrypt-only role cannot decrypt |
| **PKI issue/sign** | Use lab role/CSR and test CA | Certificate has expected SAN/chain; private key handled safely |
| **Dynamic secret lease** | Obtain synthetic/test DB credentials | Lease/TTL/renew/revoke match expectations; valid rotation |
| **HTTP errors** | Inject `400`/`403`/`404`/`429`/`5xx`, timeouts | Proper exception classification; bounded retries |
| **Observability** | Inspect test metrics/traces | Login/read/encrypt latencies recorded; no body/token logged |
| **HA/redirect** | Run failover in Vault lab if architecture uses HA | Client handles failover/redirects per contract |

Tests do not need production secrets. Use tokens, KV keys, Transit keys, and PKI roles scoped strictly to the test environment, then revoke/clean up per procedure. Never run Vault dev mode in production clusters or grant root tokens to automated tests.

### Why Choose Engine-Specific Smoke Tests?

A single successful `GET /sys/health` proves only part of server status. It does not prove that:

- The workload's auth role can log in from the new JDK/HTTP transport.
- `VaultTemplate` still reads KV v2 and version metadata correctly.
- Transit encrypt accepts plaintext with the expected Base64/codec handling.
- PKI returns certificates that the new Java parser can still read.
- Token refresh and database leases do not fail due to timeouts or clock skew.
- HTTP status/exception mapping still ensures the application fails closed.

Test **based on the service's actual responsibilities**, rather than a generic list of endpoints the service does not use.

## 12. Inventory-Driven Upgrade and Rollback Method

### Step 1 — Lock Down the Baseline

Collect the inventory for production/staging from **environment-specific** sources, recording image digest, commit SHA, Java runtime, resolved dependencies, Vault server version, and runtime HTTP transport. Verify that no two environments share the same artifact name with different contents.

### Step 2 — Select Targets from the Support Matrix

Read release notes for Vault, Spring Boot, Spring Framework, Spring Vault, and Spring Cloud Vault if used. Note deprecated/removed APIs, runtime requirements, dependency upgrades, and transport/Jackson changes. Do not pick a version number in isolation while ignoring the BOM.

### Step 3 — Upgrade in a Dedicated Branch

Change only the necessary version group and update corresponding configurations; inspect `runtimeClasspath`/`dependency:tree` to confirm resolved versions. For Spring Vault 4.x, specifically compare `VaultClient`/`RestClient` changes against legacy `RestTemplate` usage and constructor Javadocs.

### Step 4 — Test Across Multiple Layers

Run offline unit/contract tests first; then run integration tests against a Vault lab with equivalent TLS/auth/policies/engines. Only promote changes to staging once token, KV, Transit/PKI, and HTTP error tests pass.

### Step 5 — Canary and Observe

Limit rollout to a subset of instances and monitor p50/p95/p99 login/read/encrypt latencies, `403`/`404`/`5xx` rates, token renewal failures, handshake errors, and readiness transitions. Compare against the baseline under **the same traffic and measurement conditions**; do not claim improvement across dissimilar workloads.

### Step 6 — Prepared Rollback

Rolling back an **artifact/client configuration** can be fast, whereas rolling back a **Vault server or data format** may not be simple, especially after modifying engine settings, keys, mount schemas, or storage formats. Have a backup/snapshot plan, compatibility window, and pre-approved rollback procedure following official HashiCorp documentation; never attempt to downgrade a Vault server simply by swapping the binary.

```mermaid
flowchart TD
    A["Baseline inventory"] --> B["Choose target versions<br/>per support matrix"]
    B --> C["Resolve dependency graph<br/>and transport config"]
    C --> D["Unit + HTTP contract tests"]
    D --> E{"PASS?"}
    E -->|No| F["Fix dependency/API/transport"]
    F --> C
    E -->|Yes| G["Vault lab integration tests"]
    G --> H{"PASS?"}
    H -->|No| F
    H -->|Yes| I["Staging/canary + observe"]
    I --> J{"SLO, errors, and security PASS?"}
    J -->|Yes| K["Controlled rollout"]
    J -->|No| L["Execute planned rollback"]
```

## 13. Common Inventory Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Recording `vault version` as the Vault server version | Misreports the CLI version on the operator machine | Check `vault status` or `sys/seal-status` on the target endpoint |
| Treating `build.gradle` as the resolved version | Misses BOMs, constraints, and conflicts | Run `dependencyInsight` on `runtimeClasspath` |
| Assuming laptop JDK matches container JDK | Runtime incompatible with new bytecode/TLS | Run `java -version` inside the running image |
| Concluding Apache is active because `httpclient5` is on the classpath | Client may use a different request factory | Verify wiring and runtime diagnostics |
| Treating `RestClient` as JDK `HttpClient` | Misses implementation changes | Separate the API layer from the transport engine |
| Using Spring Vault `current` docs for an older project | Uses nonexistent APIs, Jackson, or transports | Select Javadoc for the exact version |
| Ignoring Spring Cloud Vault/BOM | Mismatched Boot-compatible release train | Record the train and verify Boot/Cloud mapping |
| Upgrading client while keeping an unsuitable truststore | TLS handshake failure | Check CA trust, hostname, and mTLS before rollout |
| Disabling TLS verification to pass smoke tests | MITM risk and Vault secret exposure | Fix the certificate chain/truststore properly |
| Checking only Vault server health | Misses ACL, KV v2, and Transit failures | Run engine tests matching the workload |
| Logging tokens/responses in inventory logs | Credential leakage | Store only redacted versions/configs |
| Omitting commit/image digest | Cannot reproduce the measured artifact | Tie the inventory to build and image digests |
| Upgrading server and client together without a baseline | Hard to isolate root cause on failure | Fix axes and roll out in phases |
| No rollback design for data/backend | Difficult to downgrade Vault safely | Review official backup/restore/migration procedures |

## 14. Operations Handoff Inventory Checklist

- [ ] Vault CLI and **Vault server** are recorded on **two separate rows**.
- [ ] Vault server version is collected from the exact endpoint/namespace, with timestamp and HA status noted.
- [ ] Mounts and auth methods used by the workload are known, especially KV v1/v2.
- [ ] Java runtime version/vendor of the **running container** (not just build machine) is recorded.
- [ ] Spring Boot, Spring Framework, Spring Vault, and Spring Cloud Vault/release train (if any) are recorded.
- [ ] **Resolved runtime** dependency graph is captured, not just declared versions.
- [ ] Jackson and relevant HTTP client versions are recorded.
- [ ] Client API (`VaultTemplate`/`VaultClient`/reactive), Spring HTTP layer, and actual transport are identified.
- [ ] TLS trust source, hostname verification, proxy/mesh, connection pool, and timeouts are recorded.
- [ ] Confirmed no `VAULT_TOKEN`, secret IDs, passwords, private keys, or plaintext/ciphertext appear in the inventory.
- [ ] Manifest includes image digest, commit, and evidence source per field.
- [ ] Baseline → target comparison, release notes, and exact-version support matrix are prepared.
- [ ] Smoke tests with workload identity and synthetic secrets cover KV, auth, Transit/PKI, token/lease, and HTTP errors.
- [ ] Canary plan, baseline metrics, and rollback plan are reviewed before production changes.

## 15. Self-Check Questions

1. Why is `vault version` on an operator's machine not proof of the Vault server version a service calls?
2. During an HA rolling upgrade, does a single `sys/seal-status` result from a load balancer represent the whole cluster?
3. `build.gradle` declares Spring Vault version A, yet `dependencyInsight` selects B. Which version must be recorded for the runtime classpath?
4. How do you verify which JDK a pod is running when CI uses a different JDK?
5. Distinguish `VaultTemplate`, `RestClient`, and Apache HttpClient 5 by the role of each layer.
6. Why does finding `httpclient5` in the dependency tree not prove the Vault client uses it?
7. Why must the Spring Cloud release train be included in the inventory table if the app has `spring-cloud-starter-vault-config`?
8. When moving to a new Spring Vault generation, beyond API compilation, what must be verified regarding Jackson, TLS, and sessions?
9. If `sys/seal-status` does not disclose `version`, should you use a root token to force retrieval of the version?
10. Why might KV v2 reads succeed while Transit encrypt fails after an upgrade?
11. On a `403` error, what factors should be compared before concluding “the new Spring Vault version has a bug”?
12. Why can rolling back a Vault server be harder than rolling back an application JAR/container?

**Remember:** A Spring Vault upgrade inventory tracks **versions and actual runtime behavior across the entire connection path**: Vault server and mounts, resolved Java/Spring dependencies, client abstraction, HTTP implementation, TLS/proxy, and session/token lifecycle. A version list without evidence sources or workload-based tests is just a list of assumptions, not a trustworthy compatibility record.

## Official Documentation

- [Spring Vault — Dependencies and Spring Framework Requirements](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
- [Spring Vault — Getting Started and Java/Vault Requirements](https://docs.spring.io/spring-vault/reference/introduction/getting-started.html)
- [Spring Vault — HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html)
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [Spring Vault — VaultTemplate Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Boot — Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [Spring Cloud — Release Train and Spring Boot Support](https://docs.spring.io/spring-cloud-release/reference/index.html)
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [HashiCorp Vault — status CLI](https://developer.hashicorp.com/vault/docs/commands/status)
- [HashiCorp Vault — /sys/seal-status API](https://developer.hashicorp.com/vault/api-docs/system/seal-status)
- [HashiCorp Vault — HTTP API](https://developer.hashicorp.com/vault/api-docs)
- [HashiCorp Vault — Upgrade Documentation](https://developer.hashicorp.com/vault/docs/upgrading)
