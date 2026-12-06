# Relationship Between Spring Vault, Spring Boot, and the Spring Cloud Release Train

In Java applications using HashiCorp Vault, there are two common integration approaches: calling Vault APIs via **Spring Vault**'s `VaultTemplate`, or letting **Spring Cloud Vault** inject secrets from Vault into Spring Boot configuration at startup. The two approaches can be combined, but they belong to different dependency layers. Choosing the wrong Spring Cloud release train for your Spring Boot version can cause the application to fail before it ever authenticates a workload or reads a KV secret.

**Chapter:** Versions and Dependencies. **Learning objectives:** distinguish Spring Vault Core, Spring Cloud Vault, and Spring Boot; understand how BOMs/release trains determine which versions go together; configure Maven/Gradle dependencies; inspect which versions are actually resolved; and upgrade safely when applications still use KV secrets, tokens/leases, Transit encryption, or PKI.

> **Reference baseline: 2026-11-25.** The version table uses official releases published up to this date. Spring Cloud, Spring Boot, and Spring Vault follow separate release schedules; always review release notes, support status, and the dependency tree of the **exact patch** before deploying.

## 1. Three Similar Names, Not Three Versions of the Same Library

| Component | Typical Dependency / BOM | Responsibility |
| --- | --- | --- |
| **Spring Boot** | `org.springframework.boot:spring-boot-dependencies` or `spring-boot-starter-parent` | Manages Spring Framework baseline, Jackson, HTTP clients, logging, testing, and startup/auto-configuration |
| **Spring Cloud release train** | `org.springframework.cloud:spring-cloud-dependencies` | Selects **a compatible set of module versions** for Spring Cloud Config, Commons, Vault, Gateway, Kubernetes, etc., aligned with a Spring Boot generation |
| **Spring Cloud Vault** | `org.springframework.cloud:spring-cloud-starter-vault-config` (with `spring-cloud-vault-config`) | Integrates Vault as a configuration source for `Environment`, Config Data, authentication, secret backends, and lifecycle mechanisms |
| **Spring Vault Core** | `org.springframework.vault:spring-vault-core` | Direct Vault client library: `VaultTemplate`, KV, authentication, tokens/leases, Transit, PKI |
| **HashiCorp Vault Server** | Separate service, not a Maven dependency | Stores/maintains secrets and policies, enforces ACLs, runs Transit/PKI, issues tokens/leases |

**Spring Cloud Vault builds on top of Spring Vault Core.** When you add the Cloud Vault starter, `spring-vault-core` is typically already on the classpath as a transitive dependency. Therefore, distinguish clearly:

- **Spring Vault 4.1.2**: version of the `spring-vault-core` library.
- **Spring Cloud Vault 5.1.0**: version of **one module** within Spring Cloud.
- **Spring Cloud 2026.0.0**: version of the **release train/BOM**, not the version number of the Cloud Vault starter.
- **Spring Boot 4.2.0**: application baseline version; the Boot BOM manages Spring Framework 7.1.0 and many other components.

There is no rule like "Spring Boot 4.x implies Spring Cloud Vault 4.x." Major version numbers across these components are assigned independently.

```text
  Java runtime (JDK)
         │
         ▼
  Spring Boot parent / BOM ──► Spring Framework, Jackson, HTTP client...
         │
         │  Choose the Spring Cloud release train compatible with Boot
         ▼
  Spring Cloud BOM (spring-cloud-dependencies)
         │
         ▼
  Spring Cloud Vault starter / config
         │  uses
         ▼
  Spring Vault Core (VaultTemplate, auth, token/lease, Transit, PKI)
         │  HTTPS / Vault API + workload policy
         ▼
  HashiCorp Vault Server
```

**When you only need `VaultTemplate`** to read/write KV or call Transit/PKI, a plain Spring Framework application can use `spring-vault-core` directly without requiring a Spring Cloud release train or Spring Boot. **When you want to import secrets as application configuration** in Spring Boot, `spring-cloud-starter-vault-config` and the matching release train are usually the better fit.

## 2. What Problem Does a Release Train Solve?

Spring Cloud consists of multiple projects moving at different release speeds. A release train (for example, **2025.1.x – Oakwood**) is **a coordinated set of module versions aligned with a Spring Boot generation**, published via the `spring-cloud-dependencies` BOM. A service release of a train might include Spring Cloud Vault 5.0.4, Spring Cloud Config 5.0.7, and Spring Cloud Commons 5.0.5; the modules **do not necessarily share the same patch number**.

The Spring Boot BOM and Spring Cloud BOM complement each other:

1. **The Boot parent/BOM** determines the Spring Framework baseline, Jackson, and most core dependencies for the application.
2. **The Cloud BOM** selects the versions of **Spring Cloud modules**, including Spring Cloud Vault, matching Boot.
3. **Spring Cloud Vault** depends on Spring Vault Core; the Core version is managed through the dependency management of the chosen stack.
4. **The dependency resolver** (Maven/Gradle) decides the final version; direct overrides, BOM imports, transitive dependencies, and resolution rules can affect the outcome.

Importing a BOM only **manages versions**—it does not add libraries to the classpath by itself. You still need to declare `spring-cloud-starter-vault-config` in `dependencies` to use the starter.

> **A release train is not proof that every newly discovered vulnerability is patched.** When a CVE affects Spring Vault Core, you must verify the exact `spring-vault-core` version actually resolved, even if you are on the latest train release.

## 3. Spring Boot ↔ Spring Cloud ↔ Spring Cloud Vault Matrix

The rows below are based on release announcements, compatibility documentation, and official module lists as of **2026-11-25**:

| Spring Boot | Spring Framework Baseline | Spring Cloud Release Train | Spring Cloud Vault in Listed Train | Status and Notes |
| --- | --- | --- | --- | --- |
| **4.2.x** | **7.1.x** | **2026.0.x – Paddington**; GA **2026.0.0** | **5.1.0** | New train announced 2026-11-20, based on Boot **4.2.0** |
| **4.0.x / 4.1.x** | **7.0.x** | **2025.1.x – Oakwood**; release **2025.1.5** | **5.0.4** | Compatibility with Boot 4.1.x declared starting from **2025.1.2** |
| **3.5.x** | **6.2.x** | **2025.0.x – Northfields**; release **2025.0.3** | **4.3.3** | 2025.0.3 released 2026-06-11; 2025.0.x line **OSS support ended 2026-06-30** |
| **3.4.x** | **6.2.x** | **2024.0.x – Moorgate** | **4.2.x** branch | OSS end-of-life reached; use only while maintaining legacy systems with an upgrade plan |
| **3.2.x / 3.3.x** | **6.1.x** | **2023.0.x – Leyton** | **4.1.x** branch | Boot 3.3 supported from train 2023.0.2; OSS end-of-life reached |

In this table, **5.1.0 / 5.0.4 / 4.3.3 are Spring Cloud Vault version numbers**, not Spring Vault Core. For example, Spring Cloud **2026.0.0** ships Spring Cloud Vault **5.1.0** while noting the underlying library upgrade to **Spring Vault 4.1**. Do not infer the patch number of `spring-vault-core` from the train version: inspect the dependency tree to confirm.

**Choosing by scenario:**

- New project choosing **Boot 4.2.0**: pair **Cloud 2026.0.0** with Cloud Vault starter **5.1.0**; also inspect the actual Spring Vault Core patch.
- Existing project on **Boot 4.1.x**: pair **Cloud 2025.1.5** with Cloud Vault **5.0.4**; do not bump only the starter to the 5.1 branch while keeping Boot 4.1.
- Project on **Boot 3.5.x**: historically compatible with Cloud **2025.0.x**, but that train reached end of OSS support in mid-2026; establish an upgrade plan or appropriate security support path.
- If you encounter `spring-cloud-starter-vault-config:5.1.0` in a Boot 3.5 or Boot 4.0 project, inspect the entire BOM: that is a sign of mixing Spring Cloud generations.

Sources: [Spring Cloud – Compatibility & EOL Table](https://spring.io/projects/spring-cloud/), [Spring Cloud 2026.0.0 GA](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/), [Spring Cloud 2025.1.5 GA](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/), [Spring Cloud 2025.0.3](https://spring.io/blog/2026/06/11/spring-cloud-2025-0-3-aka-northfields-has-been-released/), and [Spring Boot 4.2 – System Requirements](https://docs.spring.io/spring-boot/system-requirements.html).

### Do Not Confuse Compatibility with Active Support

A `Boot 3.5 + Cloud 2025.0` stack may still be binary-compatible yet **no longer receive new OSS patches** once its support window closes. Evaluate all three together:

1. API/ABI compatibility across Boot, Framework, Cloud, and Vault.
2. Support status of each release line and available security patches.
3. Operational compatibility with your system's authentication methods, secrets engines, and Vault policies.

## 4. Maven Example: Spring Boot 4.2.0 + Spring Cloud 2026.0.0

This minimal example uses Java 17, the Spring Boot parent to manage core dependencies, and the Spring Cloud BOM to select the matching Cloud Vault starter version:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>vault-cloud-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2026.0.0</spring-cloud.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>${spring-cloud.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-vault-config</artifactId>
        </dependency>
    </dependencies>
</project>
```

**Reading the POM:**

- Boot parent **4.2.0** manages Spring Framework **7.1.0** and most core dependencies; Java 17 is the documented minimum for Boot 4.2.
- Cloud BOM **2026.0.0** selects the matching Cloud Vault starter; there is no need to specify `<version>5.1.0</version>` manually on the starter.
- The starter transitively pulls in `spring-cloud-vault-config` and Spring Vault Core. Do not declare `spring-vault-core` a second time with an arbitrary version unless you have a clear need and have analyzed the dependency graph.
- This POM only expresses **dependency relationships**. An application still needs startup code, Vault connectivity, CA/TLS trust, workload identity, roles, and valid policies to actually work.

## 5. Gradle Kotlin DSL Example with the Same Version Set

For `build.gradle.kts` using the Spring Boot plugin and dependency management plugin:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
    id("io.spring.dependency-management") version "1.1.7"
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencyManagement {
    imports {
        mavenBom("org.springframework.cloud:spring-cloud-dependencies:2026.0.0")
    }
}

dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-vault-config")
}
```

This Gradle example **intentionally omits the version on the starter**: it is managed by the Cloud BOM. If your project already uses a version catalog, native Gradle platform, or another dependency management mechanism, stick to a single clear version-management strategy and inspect actual resolved versions with `dependencyInsight`.

For **Boot 4.1**, change both the Boot plugin and the Cloud BOM to a published compatible pair (for example, Boot **4.1.3** + Cloud **2025.1.5**). Switching only the Cloud BOM to `2026.0.0` while keeping Boot 4.1 can introduce version conflicts and step outside the published compatibility matrix.

## 6. Vault Configuration When Using the Spring Cloud Vault Starter

With Spring Boot, Spring Cloud Vault uses the **Config Data API** to load secrets as properties in `Environment` early in the startup lifecycle. In `application.yml`, here is an example for a workload running on Kubernetes with Vault role `orders-read`:

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-read
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      kv:
        enabled: true
        backend: secret
```

These **hostname and role values are illustrative** and must be replaced with real environment details. The application uses the ServiceAccount token to log in to Vault; the Vault role must map to the right namespace/ServiceAccount, and the policy should permit only the necessary secrets. Never place root tokens, client secrets, or sensitive KV values in Git or logs.

With `spring.config.import: "vault://"`, Cloud Vault exposes permitted KV entries in Spring `Environment` according to the configured context/profile. Reading configuration via `@ConfigurationProperties`/`@Value` differs from actively manipulating secrets with `VaultTemplate`. For instance:

- Static JDBC settings loaded at boot: **Cloud Vault Config Data** is usually appropriate.
- Reading a KV key on demand or encrypting data with Transit: use **Spring Vault Core / `VaultTemplate`**.
- PKI certificates or credentials with **short leases and lifecycles**: you must explicitly design renewal/rotation, how the application refreshes credentials, and lease-expiration handling; loading config once at startup does not automatically make every client pick up rotated credentials.

Remember to distinguish **KV v1 from KV v2**: data and metadata paths differ; a wrong mount/path or missing `read` policy causes errors even when all library versions match perfectly.

Sources: [Spring Cloud Vault – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html), [Config Data API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html), [Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html).

## 7. Do You Need the Spring Cloud BOM If You Only Need Spring Vault Core?

**Not required.** For example, an application using Spring Framework 7 where code calls `VaultTemplate` directly for Transit, PKI, or KV:

```xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
    <version>4.1.2</version>
</dependency>
```

This snippet is **a single dependency**, not a complete POM. Spring Vault 4.x targets Spring Framework 7 and supports Jackson 3 (while preserving a Jackson 2 compatibility path); the application needs an appropriate JSON mapper and HTTP client. With Boot, prefer versions managed by the BOM; with plain Spring Framework, manage Framework, Jackson, and HTTP client versions together consistently.

Adding `spring-vault-core` does not bring in Spring Cloud Vault's `vault://` loading into Spring `Environment`. Conversely, when you already use the Cloud Vault starter, you usually do not need a separate Core declaration to call `VaultTemplate`.

| Requirement | Primary Dependency Choice | Version Management |
| --- | --- | --- |
| Java/Spring Framework calling Vault APIs directly | `spring-vault-core` | Pick Vault Core matching Framework and JDK; verify companion dependencies |
| Spring Boot loading secrets into `application.yml`/`Environment` | `spring-cloud-starter-vault-config` | Boot BOM + **compatible Cloud BOM** |
| Both loading config and actively calling KV/Transit/PKI | Cloud Vault starter + using Core on the classpath | Use one consistent BOM set; override Core only with justification |

## 8. Watch Out for Spring Vault Core Security Patches

On **2026-11-19**, Spring released **Spring Vault Core 4.0.5 and 4.1.2** to fix **CVE-2026-41698** (path traversal caused by unsanitized secret path parameters). Just one day later, Spring Cloud released **2025.1.5** and **2026.0.0**. Because projects release independently, **you cannot assume from the release train number alone that the resolved Core dependency is already 4.0.5 or 4.1.2**.

Recommended handling process:

1. Run `dependency:tree` or `dependencyInsight` and record the **actual resolved `spring-vault-core` version**.
2. Cross-check the [CVE fix announcement](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/) and corresponding release notes to determine whether you need the patch on the 4.0 or 4.1 branch.
3. Prefer a newer release train/BOM that already manages the patched version. If none is available yet and an urgent patch is required, you can test **overriding the Core artifact specifically to the fixed patch** within the same generation, followed by full integration testing before release.
4. Remove temporary overrides once the BOM catches up and re-verify the dependency tree.

Example of an **intentional override** in Maven, applied only after verifying that the current BOM still resolves Spring Vault Core below **4.1.2**:

```xml
<dependencyManagement>
    <dependencies>
        <!-- Core patch prioritized in the application POM -->
        <dependency>
            <groupId>org.springframework.vault</groupId>
            <artifactId>spring-vault-core</artifactId>
            <version>4.1.2</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>2026.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

**This is a conditional patching tactic**, not a template to copy into every application. Never force Spring Vault Core 4.1.x into a Spring Boot 3.5 / Framework 6.2 stack or an older Cloud Vault generation. Nor does a Spring Vault Core patch replace defining tight Vault policies, keeping secrets out of logs, and enforcing workload-level access control.

## 9. Verifying the Versions Your Application Actually Uses

### Maven

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
```

In the dependency tree, check at minimum: `spring-boot`, `spring-core`, `spring-cloud-vault-config`, `spring-cloud-starter-vault-config`, `spring-vault-core`, and Jackson. `help:effective-pom` is helpful to inspect inherited or imported dependency management.

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-cloud-vault-config
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-core
```

On Windows, use `gradlew.bat` when needed. Check both **`compileClasspath`** and **`runtimeClasspath`** if packaged execution behaves differently. Versions requested in build files may differ from resolved versions due to BOMs, conflict resolution, or overrides.

### Common Errors and What to Check First

| Symptom | Where to Investigate |
| --- | --- |
| `CompatibilityNotMetException` at startup | Check whether Boot and Cloud BOMs form an officially compatible pair; fix the version pairing before considering disabling the compatibility verifier |
| `NoSuchMethodError` / `NoClassDefFoundError` in Spring classes | Look for Spring Framework 6.x mixed with 7.x, or Spring Cloud Vault/Core from a different generation; inspect the runtime dependency tree |
| KV values not loaded into properties | Is the Cloud Vault starter present? Is `spring.config.import: vault://` configured? Are app name/profile, mount, and read permissions right? |
| Missing `VaultTemplate` / Vault beans | Check starter/auto-configuration, application type, and bean setup; declaring Core standalone does not guarantee Boot auto-configuration |
| Vault returns `403 Forbidden` | Check workload authentication, policy paths/capabilities, namespace, and expired tokens; ACL errors are not automatically BOM issues |
| `404`, empty secret, or wrong structure | Check KV v1/v2, mount/path, context/profile, and actual data in Vault |
| Connection errors/timeouts, PKI/Transit failures | Check TLS/CA, DNS, timeouts, engine permissions, and lease/renewal; separate integration bugs from dependency issues |

**Recommended smoke tests:** start up using real workload authentication; read an authorized KV secret; test a denied path; verify token expiration/renewal timing; and if the app uses Transit/PKI, test encrypt/decrypt or certificate issuance/renewal. Run these tests against a test Vault configured with production-like policies, and never store secrets in logs or test reports.

## 10. Upgrade Workflow for a Running System

Suppose a system currently runs **Boot 3.5 + Cloud 2025.0 + Cloud Vault 4.3**, while also calling `VaultTemplate` in code:

1. **Snapshot the current state:** JDK, Boot version, Spring Framework, Cloud train, Cloud Vault, Spring Vault Core, Jackson, and any overrides. Save the dependency tree output in the upgrade record.
2. **Select a published target:** e.g., Boot **4.2.0 + Cloud 2026.0.0**; review JDK requirements and breaking changes for Boot 4 / Framework 7 and Spring Cloud Vault 5.x.
3. **Upgrade the Boot baseline and Cloud BOM together.** Do not swap Cloud Vault starter 4.3 to 5.1 alone while leaving Boot 3.5 untouched.
4. **Review configuration and code:** Config Data `vault://`, Spring Cloud Vault properties, `VaultTemplate` beans, HTTP client/Jackson, Transit encryption, PKI, session/token/lease logic, and deprecated APIs.
5. **Evaluate Core security patches:** check the latest advisories against the resolved `spring-vault-core` version; override only with clear rationale and testing.
6. **Deploy with observability:** monitor auth/ACL errors, secret-read and lease-renewal failures, timeouts, and restarts/rollouts; keep a synchronized rollback plan for the BOM/Boot pair and config.

If you cannot upgrade Boot yet due to system constraints, verify the support policy of your current release train and obtain patches through the appropriate channel. **Starting up successfully does not mean a version set still receives security support.**

## 11. Checklist Before Locking a Version Set

- [ ] JDK in CI and production meets Boot/Framework requirements.
- [ ] Spring Cloud release train is compatible with the **exact Boot minor/patch** per Spring documentation.
- [ ] Cloud Vault starter and `spring-vault-core` resolve to the verified set; no unintended overrides exist.
- [ ] Core version has been checked against **security advisories**; patches are not skipped simply because the BOM/train is recent.
- [ ] `spring.config.import`, workload auth, Vault namespace, ACLs, and KV mounts work in the test environment.
- [ ] Token/lease flows, Transit/PKI, and Vault error paths are tested per application functionality.
- [ ] No tokens, passwords, private keys, or plaintext secrets are committed to source code or logged.

**Rule of thumb:** pick **Spring Boot** first → look up the compatible **Spring Cloud release train** → let the BOM choose the **Spring Cloud Vault starter** → verify the resolved **Spring Vault Core** version and security patch level → test against your system's real **Vault Server, workload identity, and policies**.

### Official Sources to Cross-Check

1. [Spring Cloud – Release Train Compatibility and Support Status](https://spring.io/projects/spring-cloud/)
2. [Spring Cloud 2026.0.0 – Paddington, 2026-11-20](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/)
3. [Spring Cloud 2025.1.5 – Oakwood, 2026-11-20](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/)
4. [Spring Cloud 2025.0.3 – Northfields, End of OSS Support](https://spring.io/blog/2026/06/11/spring-cloud-2025-0-3-aka-northfields-has-been-released/)
5. [Spring Cloud Release – Documentation and Module Versions](https://docs.spring.io/spring-cloud-release/reference/index.html)
6. [Spring Cloud Vault – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html)
7. [Spring Cloud Vault – Config Data API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
8. [Spring Boot 4.2 – System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
9. [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
10. [Spring Vault 4.0.5 and 4.1.2 – CVE-2026-41698 Patch, 2026-11-19](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
