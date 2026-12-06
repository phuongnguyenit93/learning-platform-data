# Choosing the Right Spring Vault Line for Java and Spring Framework

When bringing HashiCorp Vault into a Java application, the first decision is not how to call `VaultTemplate.read()` but **choosing a set of versions that work together**. Spring Vault provides APIs to access KV secrets, authenticate by workload identity, manage tokens and leases, perform Transit encryption, use PKI, and run Vault administrative operations. However, a Spring Vault library that is too new for the application's Spring Framework can fail immediately at startup; one that is too old makes security updates and integration harder.

**Learning objectives:** read version constraints across Java, Spring Framework, Spring Boot, Spring Vault, and Spring Cloud Vault; choose the right dependencies for a new or running project; inspect which dependencies are actually resolved and verify compatibility before upgrading.

> **Reference baseline: 2026-11-25.** The patch numbers below are a snapshot at the time of writing, not a guarantee that they remain the latest. When implementing, cross-check the [Spring Vault project page](https://spring.io/projects/spring-vault/) and the documentation for the **exact version** you are selecting.

## 1. Distinguishing the Version Layers

| Component | Role | What to Check |
| --- | --- | --- |
| **JDK** | Compiles and runs the Java application | JDK version in CI, at build time, in the Docker image, and in production |
| **Spring Framework** | Foundation for DI, HTTP clients, conversion, and reactive APIs used by Spring Vault | The actual `6.1.x`, `6.2.x`, `7.0.x`, or `7.1.x` line on the classpath |
| **Spring Boot** (if used) | Manages Spring Framework and many other library versions via a BOM | Which parent/BOM is imported; which framework version is resolved from the BOM |
| **Spring Vault** | Java library calling Vault directly, providing `VaultTemplate`, authentication APIs, and secrets engine support | Version of `org.springframework.vault:spring-vault-core` |
| **Spring Cloud Vault** (optional) | Integrates Vault into Spring Environment / Config Data and manages startup configuration | Spring Cloud release train matching Spring Boot; the starter may pull in Spring Vault |
| **HashiCorp Vault Server** | Server handling authentication, ACLs, KV, Transit, PKI, and lease issuance | Server version, secrets engine types/mounts, and policies; cannot be inferred from the Spring Vault version number |

The numbers `4.1.2` for **Spring Vault**, `4.1.x` for **Spring Boot**, and `7.0.x` for **Spring Framework** do not share the same meaning. Do not pick libraries by matching major numbers; start from the **actual Spring Framework line** and the requirements of the Spring Vault release.

A typical Spring Boot application has the following dependency relationship:

```text
JDK (build/runtime)
  └── Spring Boot BOM (if using Boot)
        └── Spring Framework
              └── Spring Vault Core (accessing VaultTemplate, KV, Transit, PKI...)
                    └── HashiCorp Vault Server

Spring Cloud BOM → Spring Cloud Vault starter → Spring Vault Core
                   (if secrets need to be loaded into application configuration)
```

## 2. Spring Vault Line Selection Table

The table below uses the **patch releases published in official documentation** as of 2026-11-25. The Spring Framework column indicates the minimum documented for that **corresponding patch release**; for other patches in the same line, you must re-check that patch's documentation.

| Spring Vault | Spring Framework per Version Docs | Minimum Java | Selection Context |
| --- | --- | --- | --- |
| **3.1.3** (3.1.x line) | **6.1.12+**, recommended to stay on 6.1.x | **17** | Projects still on Spring Framework 6.1; common when maintaining Spring Boot 3.2/3.3 |
| **3.2.1** (3.2.x line) | **6.2.19+**, recommended to stay on 6.2.x | **17** | Projects using Framework 6.2; common with Spring Boot 3.4/3.5 |
| **4.0.5** (4.0.x line) | **7.0.11+** | **17** | Projects already on Framework 7, following the 4.0 branch for patches |
| **4.1.2** (4.1.x line) | **7.0.11+** | **17** | Default choice for new projects using Framework 7 once related dependencies are confirmed |

**How to read the table:**

- The pairs Framework 6.1 ↔ Spring Vault 3.1 and Framework 6.2 ↔ Spring Vault 3.2 are the starting points for existing applications. Do not put Spring Vault 4.x onto Framework 6.x and expect the dependency resolver to sort out conflicts automatically.
- Spring Vault 4.x raises the baseline to **Spring Framework 7**, but **does not require Java 21**: Java 17 remains the published minimum. Newer JDKs can be used when the full stack and runtime environment support them.
- Spring Boot 4.0/4.1 runs on Framework 7.0; that is the natural context to consider Spring Vault 4.0/4.1. If using Spring Boot 4.2 / Framework 7.1, verify the BOM and run integration tests; the minimum Framework 7.0.11 entry alone does not prove every Framework 7.1 combination has been tested.
- Getting Started documentation for some Spring Vault 3.x branches still contains a historical Java SE 6 line. **Do not use that line as a deployment baseline**: Spring Framework 6.x requires **Java 17 or higher**.

Reference sources: [Spring Vault 3.1 dependencies](https://docs.spring.io/spring-vault/reference/3.1/introduction/dependencies.html), [3.2 dependencies](https://docs.spring.io/spring-vault/reference/3.2/introduction/dependencies.html), [4.0 dependencies](https://docs.spring.io/spring-vault/reference/4.0/introduction/dependencies.html), [4.1 dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html), and [Spring Framework overview](https://docs.spring.io/spring-framework/reference/7.0/overview.html).

### Decision Process

1. **Lock the Java runtime:** check `java -version` in the real environment and the build's Java toolchain. If still on Java 8/11, plan a JDK upgrade before picking any line in the table.
2. **Identify the resolved Spring Framework version:** rely on `spring-core`, `spring-context`, `spring-web`, or the Boot BOM—not just the version declared in a single direct dependency.
3. **Match library generations:** Framework 6.1 → Spring Vault 3.1; Framework 6.2 → 3.2; Framework 7 → Spring Vault 4.x. For new projects using Framework 7, start from the latest stable patch of the 4.1 line.
4. **Choose the integration approach:** if you only need `VaultTemplate`/Transit/PKI APIs, use `spring-vault-core`; if you need secrets loaded as properties at startup, consider `spring-cloud-starter-vault-config` and the Spring Cloud BOM.
5. **Review security patches and the actual Vault environment:** inspect security advisories, ACLs, workload authentication methods, KV v1/v2 mounts, leases, and Transit/PKI on your system's Vault server.
6. **Pin the version set and run tests:** inspect the dependency tree, then run at least one integration test against Vault with policies equivalent to the runtime environment.

### Selection Examples

| Scenario | Recommended Action |
| --- | --- |
| Java 17 + Spring Boot 3.5 + Spring Framework 6.2 | Start by evaluating Spring Vault **3.2.x** and compatible patches; do not upgrade Spring Vault to 4.x independently while Framework is still 6.2 |
| Java 21 + Spring Boot 4.1 + Spring Framework 7.0 | Consider **Spring Vault 4.1.2**, keep the Boot BOM, and test Jackson and the HTTP client |
| Java 17 + Spring Framework 6.1 in a long-lived app | Stay on the **3.1.x** branch while unable to upgrade, check support/patch status, and plan a coordinated Framework + Spring Vault upgrade |
| Spring Boot 4.2 + Framework 7.1 | Verify the release train and runtime compatibility, and run integration tests with Spring Vault before locking versions |

## 3. Declaring Dependencies When Using Spring Vault Core Directly

The primary artifact is **`org.springframework.vault:spring-vault-core`**. It provides `VaultTemplate` for working with KV secrets, authentication, tokens, leases, Transit, and PKI. Pick a concrete patch version that is reproducible in CI; avoid dynamic versions or `-SNAPSHOT` in production.

### Maven: Application Already Using Spring Boot 4.0/4.1 BOM

In a `pom.xml` that already has the matching Spring Boot parent or dependency management, add:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
        <version>4.1.2</version>
    </dependency>

    <!-- Jackson 3: version managed by the Spring Boot 4.x BOM -->
    <dependency>
        <groupId>tools.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

This example **assumes the Spring Boot BOM is already present** and manages Jackson 3. If you are writing a plain Spring Framework application without Boot, you must manage Spring Framework, Jackson, HTTP client, and related library versions consistently yourself (for example, by importing the Spring Framework BOM). Do not copy the Jackson dependency snippet without a `version` into a POM that lacks a BOM.

### Gradle Kotlin DSL: Application Already Using Spring Boot 4.0/4.1 BOM

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    // Jackson 3 version managed by the Spring Boot BOM
    implementation("tools.jackson.core:jackson-databind")
}
```

The Gradle snippet also assumes Spring Boot dependency management is configured. For Spring Framework 6.2 / Spring Boot 3.5, replace the Spring Vault dependency with the matching line:

```xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
    <version>3.2.1</version>
</dependency>
```

In a Boot 3.x project, keep the Spring Framework and Jackson 2 set managed by the Boot 3.x BOM. Do not introduce the Jackson 3 artifact group `tools.jackson.core` simply because you saw it in an example meant for Spring Vault 4.x.

### Special Note on Jackson in Spring Vault 4.x

Spring Vault 4.x supports Jackson 3 and maintains compatibility with Jackson 2, but **does not pull Jackson in transitively just to choose one for your application**. For new programs using Framework 7, prefer Jackson 3 (`tools.jackson.core:jackson-databind`) and keep its version aligned with the BOM. When both Jackson 2 and 3 are present, Spring Vault prefers Jackson 3. Therefore, verify both the **dependency tree** and actual JSON/POJO serialization instead of relying solely on a successful compilation.

Sources: [Spring Vault 4.1 dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html) and [Spring Vault 4.0 GA](https://spring.io/blog/2025/11/18/spring-vault-4-0-goes-ga/).

## 4. How Does Spring Vault Core Differ from Spring Cloud Vault?

**Spring Vault Core** fits when your code actively calls `VaultTemplate`, reads/writes KV, creates ciphertext with Transit, signs/issues certificates via PKI, or manages tokens and leases programmatically. Applications can use it without Spring Boot.

**Spring Cloud Vault** fits when a Spring Boot application needs to pull values from Vault into the `Environment` system and configuration loading lifecycle. A typical starter dependency is:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-vault-config</artifactId>
</dependency>
```

In this case, **import the Spring Cloud BOM matching your Spring Boot version** and let the release train manage the starter and its transitive libraries; avoid forcing `spring-vault-core` independently to a different line. For example, [Spring Cloud release train compatibility](https://spring.io/projects/spring-cloud/) lists Spring Cloud 2025.0.x for Boot 3.5.x and 2025.1.x for Boot 4.0.x/4.1.x (subject to published release train patch notes). Check the exact patch details and resolved BOM.

Since Spring Boot 2.4 / Spring Cloud Vault 3.0, the preferred way to import configuration is the **Config Data API**, e.g., `spring.config.import: vault://`, rather than assuming every project needs `bootstrap.yml`. Configuration import, workload authentication methods, and policies are configured per environment.

Do not add both the starter and core with two different version numbers just because you need both config loading and direct `VaultTemplate` calls. Check which `spring-vault-core` version the starter actually resolves; only override it when you have a clear compatibility rationale and have tested it.

Sources: [Spring Cloud Vault Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html), [Spring Cloud compatibility](https://spring.io/projects/spring-cloud/).

## 5. Check the Running Version, Not Just the Declared Version

A POM may declare Spring Vault 4.1.2, yet `spring-core` at runtime gets overridden down to 6.x by a BOM or another dependency. This situation commonly triggers `NoSuchMethodError`, `NoClassDefFoundError`, `ClassNotFoundException`, or bean creation failures at startup.

**With Maven:**

```bash
java -version
mvn -version
mvn dependency:tree
mvn help:effective-pom
```

In the output, look for `spring-vault-core`, `spring-core`, `spring-context`, `spring-web`, `spring-cloud-vault-config`, and `jackson-databind`. For dependencies with conflicting versions, check which branch wins during Maven resolution.

**With Gradle:**

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jackson-databind
```

On Windows you can replace `./gradlew` with `gradlew.bat`. Inspect **`runtimeClasspath`**, because a successful build does not guarantee the packaged and executed versions are right. If the application uses Spring Boot / Spring Cloud BOMs, inspect the resolved versions rather than guessing from the starter name.

For deployed services, also verify the JDK inside the container image and the final packaged artifact versions. Changing Java on a developer's workstation does not automatically change Java in the production runtime.

## 6. When Upgrading from Spring Vault 3.x to 4.x

This is a **platform-level upgrade**: Spring Vault 4.0 moves the baseline to Spring Framework 7, adds `RestClient` support, adapts to Jackson 3 (while keeping a Jackson 2 compatibility path), and removes several deprecated APIs. Spring Vault 4.1 adds APIs for secret/certificate access and lifecycle management such as `VaultClient` and lifecycle abstractions. Therefore, simply changing `<version>3.2.1</version>` to `4.1.2` is usually not enough.

A verifiable upgrade plan:

1. Record the currently running `JDK + Spring Boot/BOM + Spring Framework + Spring Cloud (if any) + Spring Vault` stack; confirm the project can move to **Framework 7**.
2. Upgrade Boot/BOM and related Spring libraries together in one wave, addressing compilation changes from removed/updated APIs; pay special attention to custom HTTP client, authentication, session manager, and object mapping code.
3. Choose a supported Spring Vault 4.x patch, standardize on Jackson 3 or an intentional Jackson 2 setup, and remove obsolete dependency overrides.
4. Run tests against Vault using real **workload identity** (e.g., Kubernetes, JWT, or AppRole), with ACLs granting only the exact required paths; do not use a root token as proof of production integration.
5. Test KV v1/v2, token/lease renewal, Transit encrypt/decrypt, PKI issue/renew, and how the application reacts when Vault returns `403`, `404`, or times out. Cross-check APIs and behavior against the **exact version's** documentation.

**Do not equate client compatibility with Vault server compatibility.** KV v1 and KV v2 have different paths and APIs; a policy can block requests even when Maven dependencies are completely accurate. Likewise, an expired token or missing Transit/PKI permissions is a configuration or access-control issue, not automatically a Spring Vault version mismatch.

## 7. Security and Acceptance Criteria Before Locking Versions

On **2026-11-19**, Spring announced **Spring Vault 4.0.5 and 4.1.2** with a fix for **CVE-2026-41698** (path traversal related to unsanitized secret path parameters). This is why you should not randomly pick a 4.0.0/4.1.0 release just because it belongs to the right line. For the 3.x branch, check security advisories, support status, and the corresponding patch delivery channel; never assume an older branch is safe based solely on an API compatibility matrix.

Before accepting a version set, verify that:

- It builds and runs on the **production JDK**; the dependency tree does not mix Framework 6 and 7 or conflicting patches.
- Spring Vault, Spring Framework, and Spring Cloud (if used) align with the same tested BOM/release train.
- TLS connections, workload authentication method, Vault policies, and KV mounts are correct in the test environment.
- One secret-read flow, one Transit encryption or PKI certificate issuance flow (per service scope), and one token/lease expiration scenario behave as expected.
- Network errors or Vault unavailability are handled with timeouts, observable logs/metrics, and **no plaintext secrets or tokens written to logs**.
- The chosen patch has been re-checked against the release page and security advisories on the application's release date.

## 8. Takeaways

**Java 17+ → identify Spring Framework → choose the matching Spring Vault line → let the BOM manage related libraries → inspect actual resolved dependencies → run integration tests against Vault.** For new applications on Spring Framework 7.0, Spring Vault **4.1.2** is a solid starting baseline as of 2026-11-25. For applications still on Framework 6.x, prefer a controlled upgrade path and evaluate patch availability rather than merely swapping dependency numbers.

### Official Sources to Re-verify

- [Spring Vault – Project Page and Releases](https://spring.io/projects/spring-vault/)
- [Spring Vault 3.1 – Dependencies](https://docs.spring.io/spring-vault/reference/3.1/introduction/dependencies.html)
- [Spring Vault 3.2 – Dependencies](https://docs.spring.io/spring-vault/reference/3.2/introduction/dependencies.html)
- [Spring Vault 4.0 – Dependencies](https://docs.spring.io/spring-vault/reference/4.0/introduction/dependencies.html)
- [Spring Vault 4.1 – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
- [Spring Vault 4.0.5 and 4.1.2 – Security Announcement, 2026-11-19](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
- [Spring Framework – Overview](https://docs.spring.io/spring-framework/reference/7.0/overview.html)
- [Spring Cloud – Release Train Compatibility](https://spring.io/projects/spring-cloud/)
