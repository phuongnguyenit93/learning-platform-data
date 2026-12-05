# Upgrading Spring Data LDAP, Spring LDAP, and the JDK

## Learning Objectives

After this lesson, you will be able to:

1. Build a compatibility matrix across the JDK, Spring Boot, Spring Framework, Spring Data LDAP, and Spring LDAP before changing dependencies.
2. Distinguish the roles of Spring Data LDAP repositories, Spring LDAP core/ODM, and JDK JNDI to know which components actually need upgrading.
3. Use the Spring Boot BOM or appropriate BOMs to manage versions, avoiding manual mixing of incompatible Spring module generations.
4. Choose a target JDK, aligning the build JDK, runtime JDK, and CI/CD toolchains.
5. Identify API, validation, and behavior changes when upgrading Spring LDAP, including `AttributeSchema`, `LdapQueryBuilder`, `DirContextAdapter`, and ODM.
6. Address security advisories related to empty-password binds, LDAP test servers, and the filter builder prior to release.
7. Upgrade TLS/LDAPS configuration and test repositories, `LdapTemplate`, `LdapClient`, schemas, ACLs, filters, and authentication on a test directory.
8. Roll out in phases, monitor for errors, and prepare rollback when a new version is incompatible with the actual LDAP server.

This lesson belongs to the **Deployment** chapter of the `SPRING_DATA_LDAP` module. The module enables Java applications to access LDAP directory services via Spring Data LDAP repositories, map hierarchical entries to Java objects, work with DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, secure connections, and directory testing. Library upgrades must preserve those contracts across build, runtime, and LDAP server environments.

## 1. Understanding the Components to Upgrade

A Spring Data LDAP application typically spans multiple versioned layers:

| Component | Role | Example |
| --- | --- | --- |
| JDK | Runtime, compiler, JNDI, and TLS provider | JDK 17, 21, 25 |
| Spring Boot | Auto-configuration, starters, dependency management | `spring-boot-starter-data-ldap` |
| Spring Framework | Container and core utilities | `spring-context`, `spring-core` |
| Spring Data Commons | Shared repository infrastructure | `spring-data-commons` |
| Spring Data LDAP | Repositories and Spring Data LDAP integration | `spring-data-ldap` |
| Spring LDAP | `ContextSource`, `LdapTemplate`, `LdapClient`, ODM, and utilities | `spring-ldap-core`, `spring-ldap-odm` |
| LDAP server | Data, schema, ACLs, TLS, and referrals | OpenLDAP, Active Directory, or another directory |

These components **do not share the same release schedule or version numbers**. Spring Data LDAP 4.2.0 and Spring LDAP 4.2.0 happen to share the same version number in the current reference release train, but you should not infer that versions always match across generations. Rely on **official BOMs and compatibility matrices**.

### 1.1. Spring Data LDAP and Spring LDAP Address Two Different Layers

- **Spring Data LDAP** provides the repository abstraction, ODM integration, and Spring Data query declarations.
- **Spring LDAP** provides direct directory APIs such as `ContextSource`, `LdapTemplate`, `LdapClient`, `LdapQueryBuilder`, and `LdapNameBuilder`.
- **JDK JNDI** provides foundational APIs such as `javax.naming.Name`, `DirContext`, `Attributes`, `ModificationItem`, and the LDAP provider.

Example repository belonging to Spring Data LDAP:

```java
public interface PersonRepository
        extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByLoginId(String loginId);
}
```

If a service calls:

```java
ldapTemplate.search(query, mapper);
```

that operation belongs directly to Spring LDAP. Both depend on Spring Framework, the JDK, and the same directory configuration.

**Upgrading a single JAR alone may not be enough.** For example, bumping `spring-data-ldap` to a newer version while keeping an overly old `spring-data-commons` can trigger `NoSuchMethodError`, `NoClassDefFoundError`, or repository initialization failures.

### 1.2. Identifying the Right Dependencies for Your Needs

If using Spring Data LDAP repositories, the Spring Boot starter is usually the simplest option:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

There is no need to add separate versions for individual Spring Data/Spring LDAP modules when the Boot BOM already manages them.

If the application only uses Spring LDAP core without repositories, `spring-ldap-core` or the corresponding Spring Boot LDAP starter may suffice. If you use extras like LDIF, ODM, or LDAP testing, declare the required module per the documentation for your exact version.

## 2. Reference Compatibility Matrix as of 26-11-2026

The versions below represent **stable milestones published by Spring documentation at the time of writing**, illustrating a synchronized upgrade target:

| Component | Reference Milestone | Notes |
| --- | --- | --- |
| Spring Boot | **4.2.0** | GA on 19-11-2026 |
| Java | **17 or newer** | Boot 4.2 supports up to Java 27 |
| Spring Framework | **7.1.0 or newer** | Managed at a compatible version by Boot 4.2 |
| Spring Data Release Train | **2026.1.0** | BOM managing compatible Spring Data modules |
| Spring Data LDAP | **4.2.0** | Version in train 2026.1.0 |
| Spring LDAP | **4.2.0** | Current stable in Spring LDAP documentation |
| Maven | **3.6.3 or newer** | Supported by Boot 4.2 |
| Gradle | **8.14 or newer in 8.x, or 9.x** | Cross-check project plugins and wrapper |

This is a **reference configuration**, not a requirement that every application immediately upgrade to Boot 4.2. If your project remains on Boot 3.x, use that Boot line's dependency management and inspect the Spring Data/Spring LDAP versions managed by its BOM.

Official sources:

- Spring Boot 4.2.0 System Requirements: Java 17+, Spring Framework 7.1+, Maven/Gradle baselines.
- Spring Data Release Train 2026.1.0: Spring Data LDAP 4.2.0.
- Spring Boot managed dependency coordinates: `spring-data-ldap`, `spring-ldap-core`, `spring-ldap-odm`, and `spring-ldap-test` artifacts.

### 2.1. Choose an LTS JDK Instead of Just the Latest JDK

Spring Boot 4.2.0 supports a broad JDK range, but production environments must account for **support lifetimes, security patches, container images, and JDK vendors**.

At the time of this lesson:

- **Java 17** is the minimum required by Spring Boot 4.2.
- **Java 21** is a widely adopted LTS option.
- **Java 25** is a newer LTS, suitable once libraries, build plugins, container base images, and your organization have validated it.
- Java 26/27 are feature releases; avoid choosing them solely for a higher version number if your organization requires long support cycles.

Java 25 is an LTS release per Oracle's roadmap. Support timelines and update terms differ by JDK distributor; check the policy of the vendor your system uses.

### 2.2. Never Mix Versions by Guesswork

An example you **should not** assemble manually:

```text
Spring Boot:       4.2.0
Spring Framework:  6.2.x
Spring Data LDAP:  4.2.0
Spring LDAP:       3.3.x
JDK:               17
```

This combination can violate compatibility contracts even though every artifact resolves from Maven Central. Errors often surface only when Spring initializes repositories, injects beans, or invokes methods with changed signatures.

Choose **one primary BOM** as the source of version truth, then inspect the dependency tree to see the actual versions resolved by the build.

## 3. System Inventory Before Upgrading

Do not start by editing version numbers in `pom.xml` or `build.gradle`. First determine which components your application uses and which LDAP contracts depend on them.

### 3.1. Record the JDK and Build Tools

Run on both the build/CI host and runtime environment:

```bash
java -version
javac -version
mvn -v
./gradlew --version
```

On Windows, you can use `gradlew.bat --version`.

Record:

- The actual JDK used by Maven/Gradle.
- The JDK inside the production container.
- `JAVA_HOME` on CI runners and developer machines.
- Maven/Gradle wrapper versions.
- Current compiler release/target settings.
- Whether `jlink`, custom runtime images, or GraalVM native images are used.

**The JDK invoked by the `java` command is not necessarily the JDK used by the build tool.** Maven Toolchains or Gradle Java Toolchains may select a different JDK.

### 3.2. Inspect the Dependency Tree

Maven:

```bash
mvn help:effective-pom

mvn dependency:tree \
  -Dincludes=org.springframework.data:*,org.springframework.ldap:*,org.springframework:spring-*
```

Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-data-ldap \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-ldap-core \
  --configuration runtimeClasspath
```

Check:

- Are multiple versions of `spring-data-commons` present simultaneously?
- Is `spring-data-ldap` managed by the BOM?
- Are `spring-ldap-core` and `spring-ldap-odm` mismatched in generation?
- Are dependencies overridden via `resolutionStrategy`, Maven properties, or another dependency management block?
- Are legacy Spring JARs packaged directly inside the application's `lib/` directory?

### 3.3. Catalog Active LDAP APIs and Behaviors

| Area | Examples to Review |
| --- | --- |
| Repositories | `LdapRepository`, `@EnableLdapRepositories`, derived queries, `@Query` |
| ODM | `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, custom converters |
| Queries | `LdapQueryBuilder`, `LdapQuery`, `SearchScope`, `fromQuery(...)` |
| Core API | `LdapTemplate`, `LdapClient`, `ContextSource` |
| Authentication | `authenticate`, `DirContextAuthenticationStrategy`, empty/null passwords |
| Writes | `bind`, `rebind`, `unbind`, `modifyAttributes`, `rename` |
| Connections | Pooling, referrals, timeouts, LDAPS, StartTLS |
| Testing | `spring-ldap-test`, `EmbeddedLdapServer`, UnboundID, LDIF fixtures |
| Schema | Custom attribute names, custom `objectClass`, multi-valued attributes |

Beyond code, document **server behaviors** you rely on:

- Base DNs and search scopes.
- Schemas/`objectClass` and required attributes.
- ACLs per bind identity.
- Matching rules for DNs, `member`, `uniqueMember`, and `uid`.
- Referrals, paging, and size/time limits.
- `member`/`memberOf` group mechanisms.
- Certificate chains, hostnames, and truststores.
- Replica topology and read-after-write behavior.

A newer library does not automatically fix existing schemas, ACLs, or LDAP data. If the server forbids reading `member`, upgrading Spring LDAP cannot turn that denial into valid access.

### 3.4. Save Comparable Before-and-After State

Before changing dependencies, record:

1. Effective POM or dependency graph.
2. Current test results.
3. A representative LDIF fixture set.
4. Results of critical queries (DN, `objectClass`, expected attributes).
5. Connect/bind/search latencies in the test environment.
6. Approved TLS, referral, and timeout configurations.

Never put passwords, tokens, personal data, or unsanitized production LDIFs into test artifacts.

## 4. Managing Versions with a BOM

### 4.1. Spring Boot Projects with Maven

With Spring Boot 4.2.0, you can use the parent POM to inherit Boot's dependency management:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The example picks Java 21 to illustrate an LTS JDK. If your organization chooses Java 25, update `java.version` and toolchains accordingly after checking all plugins/dependencies.

**Do not specify explicit versions** for `spring-data-ldap`, `spring-data-commons`, or `spring-ldap-core` if the Boot BOM manages them. If you have a reason to override, verify compatibility and security advisories for that exact line.

If not using `spring-boot-starter-parent`, import the `spring-boot-dependencies` BOM under `dependencyManagement`, following the same rule of not manually pinning BOM-managed artifacts.

### 4.2. Spring Boot Projects with Gradle

Groovy DSL example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

The Boot plugin and dependency management plugin resolve compatible versions. With Gradle Kotlin DSL, syntax differs slightly, while the BOM and toolchain principles remain identical.

### 4.3. Projects Not Using Spring Boot

If the application uses standalone Spring Framework and Spring LDAP:

- Use the **Spring Data BOM** to manage Spring Data modules, including Spring Data LDAP.
- Use the **Spring Framework BOM** to keep `spring-core`, `spring-context`, `spring-beans`, and Framework modules aligned.
- Declare the Spring LDAP version matching the release's compatibility matrix.
- Never bump `spring-data-ldap` while leaving `spring-data-commons` on an older version.

Maven dependency management example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>2026.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-framework-bom</artifactId>
            <version>7.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-ldap</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ldap</groupId>
        <artifactId>spring-ldap-core</artifactId>
        <version>4.2.0</version>
    </dependency>
</dependencies>
```

This illustrates version management for a specific reference target. Standalone projects must verify the **Spring Framework baseline** required by their chosen Spring Data/Spring LDAP releases before adopting this configuration.

## 5. Aligning JDK Upgrades Between Build and Runtime

### 5.1. Separating Build JDK and Runtime JDK

An application can be compiled with JDK 25 yet run on a JDK 17 runtime image if target bytecode/APIs remain compatible. Conversely, compiling cleanly on a newer JDK **does not guarantee** an older runtime image has the expected modules, providers, or TLS behavior.

Check all three layers:

| Layer | Question |
| --- | --- |
| Compiler | What Java version is the source/bytecode target? |
| Build tool | Which JDK runs Maven/Gradle? |
| Runtime | Which JRE/JDK runs in production containers/VMs? |

With Spring Boot 4.2, Java 17 is the baseline. When picking 21 or 25, verify vendor support, container images, monitoring agents, third-party LDAP libraries, and organizational policy.

### 5.2. Configuring Maven Compiler Release

If the project does not inherit from Boot parent, you can set:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

`--release` restricts usable Java APIs to the target release. It is better than merely setting `source` and `target`, though **it does not replace** testing on the actual runtime.

### 5.3. Configuring Gradle Java Toolchains

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Toolchains enforce consistent builds across developer laptops and CI. Ensure CI runners have or can download the right JDK, and production containers run the intended version.

### 5.4. JNDI Still Uses the `javax.naming` Namespace

Spring LDAP uses JDK JNDI, for example:

```java
import javax.naming.Name;
import javax.naming.directory.DirContext;
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;
```

Do not rewrite these imports to `jakarta.naming` merely because you upgraded Spring Framework or Spring Boot. JNDI is part of Java SE, not a Servlet/JPA API that migrated namespaces in the same way.

If using `module-info.java`, verify `java.naming`; if building minimal runtime images with `jlink`, also include the LDAP provider module `jdk.naming.ldap` and required TLS/crypto modules. Never strip modules just because the app compiles on a full JDK.

## 6. Spring LDAP Changes to Review

Read the **What's New**, release notes, and upgrade notes for every skipped version. When jumping across multiple generations, do not read only the final target release notes.

### 6.1. `AttributeSchema` Validation in Spring LDAP 4.2

Spring LDAP 4.2 adds validation for `AttributeSchema`: LDAP attribute names must convert into a **valid Java identifier** within the schema API context.

Check this if your application:

- Declares custom attribute schemas.
- Uses custom attribute names containing hyphens, dots, or characters invalid in Java identifiers.
- Relies on ODM/converters driven by attribute metadata.
- Generates schema metadata dynamically from configured attribute names.

Do not rename attributes in production LDAP just to satisfy new code. Identify which API validates the names, test custom mappings, use explicit mappings where appropriate, or access entries via `LdapTemplate` when schema metadata does not fit.

### 6.2. `DirContextAdapter` and Multi-Valued Operations

Spring LDAP 4.2 adds options to customize how `DirContextAdapter` removes attribute values:

- In some cases the adapter can **remove individual values** from a multi-valued attribute.
- In others it must **replace the entire attribute** per matching/schema semantics.
- `setMayRemoveByValue` lets you control behavior per attribute.

If your application updates `member`, `mail`, `telephoneNumber`, or other multi-valued attributes, test:

1. Does adding one value preserve existing values?
2. Does removing one value accidentally replace the entire attribute?
3. Does the attribute have an equality matching rule supporting remove-by-value?
4. When two clients update concurrently, can lost updates occur?
5. Does `groupOfNames.member` retain at least one value as required by schema?

Never assume mutating a Java collection and calling update has identical semantics across versions.

### 6.3. `LdapClient` Gains a Post-Processing Extension Point

Spring LDAP 4.2 adds `LdapClient.Builder#dirContextPostProcessor` to customize `DirContextAdapter` post-processing.

If your application uses `LdapClient`, review the release notes and check existing custom post-processors, converters, mappings, or context adapter logic. This is an extension hook; there is no need to add code solely for an upgrade if your application does not need it.

### 6.4. Checking ODM and Repositories

Given an entity:

```java
@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String loginId;

    @Attribute(name = "cn")
    private String commonName;
}
```

Verify:

- `@Id Name dn` still populates properly, especially relative vs. full DNs against the base.
- `@Entry.base` and `ContextSource.base` are not concatenated twice.
- Attributes whose LDAP names differ from Java property names map properly.
- Multi-valued attributes have appropriate converters.
- Custom `ContextMapper`/`AttributesMapper` implementations do not depend on internal implementation details.
- Repository derived queries still generate accurate filters.
- Custom queries do not drop mandatory filter conditions.
- Renames/moves do not leave caches or loaded objects holding stale DNs.

Never rely on one simple repository test to conclude all ODM operations remain compatible. Test reads, creates, modifies, renames, and deletes against the real schema.

## 7. Security Advisories to Address During Upgrade

Upgrading LDAP libraries requires checking security advisories for the **exact artifacts and version branches**. Three advisories below are especially relevant to Spring LDAP.

### 7.1. CVE-2026-41720: Authentication Bypass via Empty Password

Affected versions of Spring LDAP fail to reject binds with a non-empty username/DN and an empty or null password. Per RFC 4513, this is an **unauthenticated simple bind**; servers permitting it can return success while granting only anonymous authorization state.

| Affected Branch per Advisory | Fixed Version |
| --- | --- |
| Spring LDAP 4.0.0–4.0.3 | 4.0.4 or newer in fixed line |
| Spring LDAP 3.3.0–3.3.7 | 3.3.8 or newer in fixed line |
| Spring LDAP 3.2.0–3.2.17 | 3.2.18 (Enterprise Support) |
| Spring LDAP 2.4.4 and earlier | 2.4.5 (Enterprise Support) |
| 4.1 line | 4.1.0 included the fix per release announcement |

Even on patched versions, applications should **reject null/empty passwords before calling `authenticate` or `bind`**:

```java
public boolean authenticate(String loginId, String password) {
    if (loginId == null || loginId.isBlank()
            || password == null || password.isEmpty()) {
        return false;
    }

    return ldapTemplate.authenticate(
        query()
            .base("ou=people")
            .where("uid").is(loginId),
        password
    );
}
```

Test at least three cases: valid password, wrong password, and empty/null password. Do not merely mock the method; test against an actual test LDAP server to verify bind semantics.

### 7.2. CVE-2026-59367: Embedded Test LDAP Server Listening on All Network Interfaces

This advisory affects **`spring-ldap-test`**. `EmbeddedLdapServer` in affected versions listens on all network interfaces using publicly known hardcoded admin credentials. Anyone able to reach that port can read, add, modify, or delete entries in the test directory.

Affected versions published by Spring:

- Spring LDAP 4.1.0–4.1.2.
- Spring LDAP 4.0.0–4.0.6.
- Spring LDAP 3.3.0–3.3.9.
- Spring LDAP 3.2.0–3.2.19.
- Spring LDAP 2.4.6 and earlier.

Corresponding fixes:

| Branch | Fixed Version |
| --- | --- |
| 4.1.x | 4.1.3 |
| 4.0.x | 4.0.7 |
| 3.3.x | 3.3.10 |
| 3.2.x | 3.2.20 (Enterprise Support) |
| 2.4.x | 2.4.7 (Enterprise Support) |

This is a **test fixture** risk, not a claim that production LDAP connections are exposed. Still, test servers on shared CI runners, containers with published ports, or shared development networks can be accessed unintentionally.

When upgrading:

1. Check the `spring-ldap-test` version in **`testRuntimeClasspath`**, not just runtime.
2. Upgrade to the fixed release of your branch or a newer stable branch.
3. Never expose test LDAP ports to untrusted networks.
4. Use network isolation and dummy data for fixtures.
5. Never use an embedded test server as a production directory.

### 7.3. CVE-2026-59368: `LdapQueryBuilder` May Drop the Original Filter

In affected versions, creating a builder from an existing `LdapQuery` via `fromQuery(...)` and then specifying a new filter can **silently drop** the original filter. This can make queries broader than intended and bypass an important filtering condition.

Affected branches and fixes:

| Branch | Fixed Version |
| --- | --- |
| 4.1.x | 4.1.3 |
| 4.0.x | 4.0.7 |
| 3.3.x | 3.3.10 |
| 3.2.x | 3.2.20 |

In fixed versions, adding a new filter to a builder created via `fromQuery(LdapQuery)` is rejected with `IllegalStateException` instead of silently replacing the filter. `fromQuery(...)` is also deprecated in favor of `withQuery(...)`.

For example, when creating a new query from an existing query's settings while **supplying a new filter**, use the new API and write the full final filter explicitly:

```java
LdapQuery baseQuery = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson")
    .build();

LdapQuery byEmail = LdapQueryBuilder
    .withQuery(baseQuery)
    .filter(
        "(&(objectClass=inetOrgPerson)(mail={0}))",
        email
    )
    .build();
```

`withQuery(...)` copies the source query's properties **except its filter**. That is why the example explicitly includes `objectClass` again in the new filter. If your goal is to keep the original filter and append conditions, combine the old filter explicitly instead of assuming the builder preserves it.

**Action during upgrade:** find every call to `LdapQueryBuilder.fromQuery(...)`, review the final filter, and add tests asserting that tenant/OU/objectClass/authorization constraints are preserved.

### 7.4. Security Matrix When Evaluating Versions

At the time of this lesson, Spring LDAP 4.2.0 is the current stable release and lies outside the affected ranges listed in the three advisories above. If maintaining an older branch, do not simply compare major/minor numbers; use the **patched release of that exact branch** or a supported upgrade plan.

Never rely on a static CVE table instead of checking the latest advisories at release time. Before every release, check Spring Security Advisories and run dependency scanners across the entire dependency tree, including test scope.

## 8. Configuring LDAPS/TLS After Upgrading Spring Boot

Spring Boot 4.2 adds **SSL bundle support for LDAP** on auto-configured `LdapContextSource`. This groups trust material into named, reusable configuration without writing permissive trust managers.

### 8.1. Configuring a Truststore with an SSL Bundle

Example `application.yml`:

```yaml
spring:
  ssl:
    bundle:
      jks:
        ldap-client:
          truststore:
            location: "file:/run/secrets/ldap-truststore.p12"
            password: "${LDAP_TRUSTSTORE_PASSWORD}"
            type: "PKCS12"

  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
    ssl:
      bundle: "ldap-client"
```

Meaning:

- `spring.ssl.bundle.jks.ldap-client` defines trust material named `ldap-client`.
- `truststore.location` points to the truststore containing required CAs/certificates.
- `spring.ldap.ssl.bundle` binds that bundle to the auto-configured LDAP client.
- `ldaps://` uses TLS from connection start.
- Bind and truststore passwords come from secrets/environment, never committed to the repository.

If relying solely on platform default trust material, Spring Boot also offers `spring.ldap.ssl.enabled=true`. Either way, verify hostnames, certificate chains, and the server's TLS policy.

### 8.2. LDAPS and StartTLS Are Not the Same Configuration

| Mechanism | Characteristics | How to Configure |
| --- | --- | --- |
| LDAPS | TLS from connection start on `ldaps://` endpoints | `spring.ldap.ssl.bundle` or `spring.ldap.ssl.enabled` on auto-configured `ContextSource` |
| StartTLS | Opens LDAP then upgrades connection to TLS | `DirContextAuthenticationStrategy` such as `DefaultTlsDirContextAuthenticationStrategy` and an appropriate SSL socket factory |

Boot's LDAP SSL bundle applies to **LDAPS** connections. Do not treat it as StartTLS configuration, and never mix `ldap://` with an LDAPS SSL bundle property in the same URL list.

### 8.3. If Defining a Custom `ContextSource`

The SSL bundle properties above apply to **auto-configured `LdapContextSource`**. If the app creates its own `LdapContextSource`, `PooledContextSource`, or custom `ContextSource`, configure TLS on that bean appropriately.

When replacing the auto-configured `ContextSource`, check:

- Is the custom bean marked `@Primary` if needed?
- Does `LdapTemplate` use the intended `ContextSource`?
- Are URL, base DN, bind principal, and credentials wired correctly?
- Does the pool close/release contexts cleanly?
- Are truststore and hostname verification still enforced?

Never disable certificate verification or fall back to `ldap://` just to work around a post-upgrade error.

## 9. Controlled Upgrade Process

Break the work into verifiable changes with clear ownership.

### Step 1: Freeze Baseline

- Run the current test suite and save results.
- Record the dependency tree / effective POM.
- Record build/runtime JDK versions.
- Save dummy LDIF fixtures and key queries.
- Export/back up data per operations policy before changes that could affect LDAP data.
- Confirm old rollback artifacts and images remain available.

### Step 2: Choose the Target Matrix

Decide explicitly:

- Are you upgrading Spring Boot to 4.2.0?
- If staying on an earlier Boot version, which Spring Data/Spring LDAP line does its BOM support?
- Is the target JDK 21 or 25?
- Does the app use Spring Data repositories, ODM, `LdapTemplate`, `LdapClient`, LDIF, or the test server?
- Do third-party dependencies rely on Spring Framework/JNDI?

Document target versions in a release doc or pull request. Avoid letting individual developers override modules ad hoc.

### Step 3: Upgrade JDK and Build Tools

- Update JDK installed on CI.
- Update Maven/Gradle wrapper to a Boot-supported version.
- Configure compiler release/toolchains.
- Update build and runtime container base images.
- Run a build on the target JDK before changing LDAP behavior if architecture permits staging.

This separates JDK/build-tool failures from Spring dependency issues.

### Step 4: Upgrade Spring Boot/BOM and Spring Data LDAP

With Boot, update the **Boot version** first and let the BOM manage Spring modules. For standalone projects, import compatible Spring Data and Spring Framework BOMs and pin the Spring LDAP version matching the matrix.

After changing versions:

- Remove obsolete version overrides.
- Inspect the dependency tree.
- Confirm only one generation of Spring Framework is present.
- Inspect `spring-data-commons`, `spring-data-ldap`, `spring-ldap-core`, `spring-ldap-odm`, and `spring-ldap-test`.
- Confirm test artifacts are not stuck on an older version.

### Step 5: Fix Affected Code and Configuration

Focus on:

- `LdapQueryBuilder.fromQuery(...)` and potentially dropped filters.
- Empty/null password checks before bind.
- Custom `AttributeSchema` and custom LDAP attribute names.
- ODM converters, `@Attribute`, `@Id`, multi-valued attributes.
- `DirContextAdapter` and value removal/replacement semantics.
- TLS/SSL bundles or StartTLS.
- Custom `ContextSource` and connection pools.
- Embedded LDAP server test fixtures.

Avoid refactoring entire repositories just to adopt newer APIs when existing APIs remain supported and unaffected. Fix impacted spots and test thoroughly.

### Step 6: Run Layered Tests

1. Compile and unit tests.
2. Context startup tests: beans, auto-configuration, repository scanning.
3. LDAP integration tests: bind/search/modify/rename/delete against a test server.
4. TLS tests: valid/invalid CA, hostname, LDAPS, and StartTLS if used.
5. Authorization tests: ACLs, group membership, primary group, and caches.
6. Security regression tests: empty passwords and filter preservation.
7. Runtime tests inside the actual JDK/container image.

### Step 7: Staging/Canary Rollout

- Use the same LDAP server product/schema/ACLs as production.
- Compare query results between old and new versions using test data or approved shadow reads.
- Monitor bind errors, timeouts, referrals, searches, mapping, and TLS.
- Ramp traffic only after confirming accurate results.
- Keep old artifacts/container images ready for fast rollback.

### Step 8: Finalize and Document

- Update the actual version matrix.
- Document API/configuration changes made.
- Record test outcomes, security scan results, and rollback readiness.
- Confirm operations teams are aware of the new JDK/runtime image.
- Keep monitoring post-release security advisories.

## 10. Regression Test Suite Specific to Spring Data LDAP

Compiling cleanly after an upgrade is not enough. Verify real behavior against a directory server with production-like schema and ACLs.

### 10.1. JDK and JNDI Checks

| Scenario | What to Verify |
| --- | --- |
| Run app on target JDK | JVM boots; JNDI/LDAP provider modules are present |
| Build toolchain differs from runtime | Target bytecode/APIs remain runtime-compatible |
| `java.naming` in custom runtime | JNDI APIs load cleanly |
| `jdk.naming.ldap` in jlink image | LDAP provider can be located |
| TLS handshake on new JDK | Certificates, protocols, ciphers, and hostname match |
| Swap CA/truststore | Client rejects untrusted certificates |
| Referrals/pooling | Contexts close cleanly; no connection leaks |

### 10.2. Spring Data Repository and ODM Checks

| Scenario | What to Verify |
| --- | --- |
| Repository scanning | Repository interfaces instantiate cleanly |
| Derived query by `uid` | Filter and search base are accurate |
| Custom `@Query` | Filter keeps all required conditions |
| `@Entry` and `@Id Name` | DN maps properly |
| Custom `@Attribute` name | Attribute reads/writes properly |
| Multi-valued attributes | Adding/removing one value preserves remaining values |
| Rename/move | New DN reflected; references reconciled |
| Missing attribute | Mapper handles null/missing values cleanly |
| Custom converters | Data types behave identically pre- and post-upgrade |
| Case/matching rules | Queries match real server schema rules |

### 10.3. Authentication and Security Checks

| Case | Expected Result |
| --- | --- |
| User + valid password | Bind authentication succeeds |
| User + wrong password | Rejected |
| User + empty password | Application rejects before binding |
| User + null password | Application rejects before binding |
| Locked/expired user | Follows system account policy |
| Service account binds yet lacks ACL | Search/modify handled cleanly without assuming access |
| Filter builder from existing query | Security conditions preserved |
| Group membership | Direct/nested/primary groups match directory |
| CI test server | Does not listen on untrusted networks |
| Invalid TLS certificate | Client rejects without bypassing checks |

### 10.4. Write Verification Tests

Use a dedicated fixture, for example:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

Tests:

- Add a user to `developers`.
- Remove a single member and confirm remaining members stay intact.
- Update an entry with a Unicode/special-character DN.
- Attempt removing the last member of `groupOfNames` and confirm schema handling.
- Rename/move a user and verify DN references.
- Test a read-only account to confirm the server rejects modifications.
- Read back data after writing instead of trusting client responses alone.

Never run write fixtures against production. Never put real credentials or real user data in test LDIFs.

## 11. Build-Tool Verification After Changes

### 11.1. Maven

```bash
mvn -U clean verify

mvn dependency:tree \
  -Dincludes=org.springframework.data:*,org.springframework.ldap:*,org.springframework:spring-*
```

To inspect the resolved POM:

```bash
mvn help:effective-pom
```

Cross-check output against your chosen version matrix. `mvn clean verify` must run on the expected CI JDK/toolchain.

### 11.2. Gradle

```bash
./gradlew clean test

./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-data-ldap \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-ldap-core \
  --configuration runtimeClasspath
```

Also inspect `testRuntimeClasspath` to ensure `spring-ldap-test` is not pinned to a vulnerable version.

### 11.3. Source Compatibility and Runtime Image Checks

If using Java modules:

```java
module com.example.directory {
    requires java.naming;
    // Other required application and Spring modules.
}
```

If building a runtime with `jlink`, verify the runtime image includes JNDI and the LDAP provider module. If using containers, run smoke tests **inside the final image**, not solely on a developer workstation.

## 12. Deployment, Observability, and Rollback

### 12.1. Signals to Monitor

| Signal | What to Detect |
| --- | --- |
| LDAP connect/bind failures | Wrong credentials, TLS, DNS, or server policies |
| Search latency/errors | Filter/base/scope, ACLs, timeouts, referrals |
| ODM mapping errors | Custom attributes, converters, schemas |
| Authentication failures | Empty passwords, bind DNs, account locks |
| Membership lookup differences | `member`, `memberOf`, primary/nested groups |
| Connection pool usage | Context leaks, pool sizing, idle connections |
| TLS errors | Certificate expiry, hostname, truststore |
| Test fixture network exposure | Embedded server listening beyond intended scope |

Logs should record operation types and error categories without bind passwords, tokens, or full filters containing personal data. Never treat an empty search caused by ACLs as “user definitely does not belong to the group.”

### 12.2. Rollback Is More Than Reverting a JAR

If the new version already wrote to LDAP or changed schemas, rolling back the artifact does not automatically restore data.

A rollback plan must clarify:

1. Are the old artifact/container image available and runnable on the current runtime?
2. If the JDK changed, does the old image require the older JDK?
3. Are old TLS/SSL bundle configurations still supported?
4. Were any schema/LDIF/ACL changes applied during the upgrade?
5. Were any data writes or membership changes made that need reconciliation/restoration?
6. Do caches/tokens/sessions contain DNs or authorities generated by the new version?

Prefer rolling back code/config before making hard-to-reverse data changes. If schema or data already changed, follow a tested recovery plan rather than merely redeploying the old image.

## 13. Common Upgrade Failures

| Symptom | Likely Cause | Remediation |
| --- | --- | --- |
| `NoSuchMethodError` after deploy | Spring Data Commons or Framework version mismatch | Use a BOM; inspect dependency tree |
| `ClassNotFoundException` for JNDI | Runtime image missing Java modules | Check `java.naming` and LDAP provider module |
| Runs locally but fails in container | Build JDK vs. runtime JDK mismatch or missing truststore | Test inside the final image |
| Repository bean fails to initialize | Incompatible Spring Data LDAP/Commons versions or bad scanning | Check BOM and `@EnableLdapRepositories` |
| ODM fails to map custom attribute | Validation/schema/converter changes | Review `AttributeSchema`, `@Attribute`, and converters |
| Search returns more results after upgrade | Original filter dropped when using `fromQuery(...)` | Upgrade to fixed version, switch to `withQuery(...)`, test final filter |
| Login succeeds with empty password | Affected Spring LDAP version or missing input validation | Upgrade to fixed version and reject null/empty passwords |
| Test LDAP accessed from another host | Affected embedded test server version | Upgrade `spring-ldap-test` and isolate network |
| LDAPS handshake fails | Unconfigured CA/truststore/hostname or SSL bundle | Check certificates and URLs |
| StartTLS stops working | Confused StartTLS with LDAPS SSL bundle | Use appropriate `DirContextAuthenticationStrategy` and socket factory |
| `memberOf` missing | Unsupported by directory, operational attribute, ACL, or primary group | Verify server semantics and explicit attribute requests |
| Multi-valued attribute loses values | ODM/adapter used replace instead of remove-by-value | Inspect `DirContextAdapter` and Modify semantics |
| Connection pool exhausted | Contexts not closed/released or sizing changed | Check lifecycle and load tests |
| App rolled back yet user roles stay wrong | DNs/group memberships/caches were mutated | Reconcile LDAP data and invalidate caches |

## 14. Practice Exercise

An application currently runs:

```text
JDK:               11
Spring Boot:       2.x
Spring Data LDAP:  individually declared dependency version
Spring LDAP:       older transitive version
LDAP:              LDAPS, groupOfNames.member
Build:             Maven
```

The team wants to upgrade to a modern stack supporting repositories, `LdapTemplate`, an LTS JDK, and updated security fixes.

**Question A.** Why should you not merely bump `spring-data-ldap` while leaving `spring-data-commons` and Spring Framework unchanged?

**Question B.** If choosing Spring Boot 4.2.0, what is the minimum JDK, and which runtime JDK should you verify beyond the build JDK?

**Question C.** If the project uses the Spring Boot BOM, do you need to declare explicit versions for `spring-ldap-core` and `spring-data-ldap`?

**Question D.** Why must you also check `spring-ldap-test` in `testRuntimeClasspath`?

**Question E.** A query builder is created from an existing query via `fromQuery(...)` and then given a new filter. What risk did advisory CVE-2026-59368 describe?

**Question F.** If a user submits an empty password, why must the application reject it even if the LDAP server might reject it too?

**Question G.** Boot 4.2 uses an SSL bundle for `ldaps://`. Can you use that exact property to configure StartTLS?

**Question H.** Why is mocking `LdapTemplate` insufficient to declare an upgrade successful?

**Question I.** If a user rename updated their DN while a group still holds the old `member`, does rolling back the JAR automatically restore group membership?

### Answer Hints

- **A:** Spring Data and Framework modules have tight compatibility contracts; version skew causes binary linkage or repository startup failures.
- **B:** Spring Boot 4.2 requires Java 17 or newer; verify the JDK inside production containers/VMs and the actual JDK used by CI.
- **C:** No, when managed by the BOM; override only with clear justification and verified compatibility.
- **D:** Test artifacts also have dedicated security advisories; test fixtures can open an LDAP port with hardcoded credentials.
- **E:** The original filter can be silently dropped when setting a new filter, losing security constraints; upgrade to a patched version and use `withQuery(...)` with an explicit complete filter.
- **F:** Simple bind with a non-empty DN and empty password can become an unauthenticated bind on servers allowing it, failing to prove a valid password.
- **G:** No. Boot's LDAP SSL bundle applies to LDAPS; StartTLS requires an appropriate authentication strategy and socket factory.
- **H:** Mocks do not test schema, ACLs, TLS, binds, referrals, matching rules, replicas, or actual server behavior.
- **I:** No. Code rollback does not revert directory data; memberships must be reconciled and restored with a dedicated plan.

## 15. Key Takeaways

- **Upgrade according to a compatibility matrix**, never by isolated JAR version numbers.
- With Spring Boot, prefer **the Boot BOM and matching starters**; for standalone projects, align Spring Data and Spring Framework via their BOMs.
- **Verify build and runtime JDKs separately**; Spring Boot 4.2 requires Java 17+, while production should pick a supported LTS JDK.
- When upgrading Spring LDAP, inspect ODM, custom `AttributeSchema`, multi-valued attributes, query builders, and connection/TLS configuration.
- Remediate advisories **CVE-2026-41720**, **CVE-2026-59367**, and **CVE-2026-59368** with patched versions on your branch; still block empty passwords and test final filters.
- Test against a real directory or isolated test container to confirm **bind, search, schema, ACLs, TLS, group membership, and write semantics**.
- Roll out incrementally, monitor errors, and prepare rollback across **code, runtime, configuration, and LDAP data**.

## References

1. [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) — Java, Spring Framework, Maven, and Gradle baselines.
2. [Spring Boot 4.2 — Working with NoSQL Technologies / LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html) — starters, auto-configuration, `LdapContextSource`, repositories, and LDAP SSL bundles.
3. [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html) — dependencies managed by the Boot BOM.
4. [Spring Data LDAP — Dependencies](https://docs.spring.io/spring-data/ldap/reference/data-commons/dependencies.html) — Spring Data BOM and Spring Data LDAP versions.
5. [Spring Data LDAP — Upgrade Notes](https://docs.spring.io/spring-data/ldap/reference/commons/upgrade.html) — reading release upgrade notes.
6. [Spring LDAP — Getting Spring LDAP](https://docs.spring.io/spring-ldap/reference/getting-spring-ldap.html) — starters, version overrides, and dependency alignment.
7. [Spring LDAP — What's New](https://docs.spring.io/spring-ldap/reference/whats-new.html) — per-release changes.
8. [Spring LDAP — API Reference](https://docs.spring.io/spring-ldap/reference/api/java/index.html) — `LdapTemplate`, `LdapClient`, ODM, and query APIs.
9. [Spring Security Advisories — CVE-2026-41720](https://spring.io/security/cve-2026-41720/) — authentication bypass with empty password.
10. [Spring Security Advisories — CVE-2026-59367](https://spring.io/security/cve-2026-59367/) — embedded test LDAP server using fixed credentials and listening on all network interfaces.
11. [Spring Security Advisories — CVE-2026-59368](https://spring.io/security/cve-2026-59368/) — `LdapQueryBuilder` may drop existing filters.
12. [Spring LDAP 2026.06 Releases](https://spring.io/blog/2026/06/08/spring-ldap-releases-2026-06/) — empty-password bind fixes.
13. [Spring LDAP 4.2.0 Reference](https://docs.spring.io/spring-ldap/reference/) — 4.2 stable reference and API documentation.
14. [Spring Boot 4.2.0 Release](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/) — GA release and notable changes.
15. [Oracle Java SE Support Roadmap](https://www.oracle.com/technetwork/java/javase/documentation/eol-135779.html) — Oracle JDK LTS releases and support timelines.
16. [Oracle Java 25 Release](https://www.oracle.com/news/announcement/oracle-releases-java-25-2025-09-16/) — Java 25 LTS announcement.
17. [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) and [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html) — LDAP protocol and simple bind.
18. [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — user/group schema and attributes.
