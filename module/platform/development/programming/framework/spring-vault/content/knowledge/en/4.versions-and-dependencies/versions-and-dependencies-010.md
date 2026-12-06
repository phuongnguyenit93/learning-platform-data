# Reading APIs, Release Notes, and Documentation for Your Exact Version Line

**SPRING_VAULT** helps Java applications access HashiCorp Vault via `VaultTemplate`/`VaultOperations`, authenticate using workload identity and access policies, manage KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, and integration testing. Yet when you find an example online, a seemingly valid Java snippet **might not exist in the Spring Vault version your application actually runs**. Conversely, an older guide may recommend a `@Deprecated` constructor or a cloud SDK from the wrong generation.

**Chapter: Versions and Dependencies.** This lesson presents a verifiable workflow to **read Spring Vault APIs, release notes, and documentation for the exact line you are using**. Do not guess from Spring Boot or Spring Cloud version numbers; first identify the **actual resolved artifact**, then open the matching Reference, Javadoc, release tag, changelog, and advisories.

After studying this lesson, you will be able to:

1. Identify the actual `spring-vault-core` version in Maven/Gradle, even when pulled in by the Spring Cloud Vault starter.
2. Select Reference/Javadoc for the 3.x, 4.0, or 4.1 line matching your classpath, recognizing `Since`, `Deprecated`, and API signatures.
3. Read release notes in **order of impact**: features, breaking changes, deprecations/removals, dependency upgrades, bug fixes, and security.
4. Distinguish documentation across **Spring Vault Core**, **Spring Cloud Vault Config**, **Spring Boot**, **Spring Cloud release trains**, and **HashiCorp Vault Server**.
5. Cross-check a KV/Auth/Transit/PKI example against Vault roles, policies, tokens/leases, and server HTTP APIs before moving to production.

> **Reference date: 2026-11-25.** Spring announced **Spring Vault 4.0.5 and 4.1.2** on 2026-11-19; both patches fix **CVE-2026-41698**. This lesson uses the **4.1.x** branch in examples while still showing how to look up **3.2.x** and **4.0.x**. "Latest," "current" labels, and website redirects **can change after this date**; never skip verifying versions at build and deploy time.

## 1. Four Version Numbers That Are Commonly Confused

In a Spring Boot + Spring Cloud Vault system, you may see all of these numbers at once:

| Component | Example at Reference Date | What Does It Govern? |
| --- | --- | --- |
| **Spring Boot** | `4.2.0` | Manages Framework baseline, JSON, HTTP, lifecycle, and Boot auto-configuration |
| **Spring Cloud release train** | `2026.0.0` | BOM coordinating multiple Cloud projects with a compatible Boot line |
| **Spring Cloud Vault Config** | `5.1.0` | Integrates Vault with `Environment`/Config Data and `spring.cloud.vault.*` properties |
| **Spring Vault Core** | `4.1.2` | Contains `VaultTemplate`, `VaultClient`, KV/Transit/PKI, authentication, and session/lease management |
| **HashiCorp Vault Server** | Version deployed by operations | Determines server APIs/secrets engines, mounts, policies, auth roles, and server capabilities |

**These numbers do not all "increment together."** The Spring Cloud **2026.0.0** announcement lists Spring Cloud Vault **5.1.0** and notes Cloud Vault upgraded to **Spring Vault 4.1.0**. Therefore, release train `2026.0.0` or starter `5.1.0` **does not prove** runtime Core is already patched to `4.1.2`. Inspect the dependency tree/lockfile. Likewise, Vault Server docs may describe newer endpoints that an older Core library does not yet wrap in a convenient Java API.

```text
spring-boot-dependencies:4.2.0
                │
spring-cloud-dependencies:2026.0.0
                │
spring-cloud-starter-vault-config
                │
        spring-cloud-vault-config:5.1.x
                │
         spring-vault-core:4.1.x      ◄─ check actual PATCH
                │
         Vault Server /v1/...        ◄─ check engine, mount, role, policy
```

This diagram shows **conceptual relationships**, not a literal tree from a specific project. Selected versions can change due to BOMs, dependency management, constraints, `exclude` rules, or lockfiles.

Sources: [Spring Cloud 2026.0.0 GA](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/), [Spring Cloud Vault Reference](https://docs.spring.io/spring-cloud-vault/reference/), [Spring Vault Project](https://spring.io/projects/spring-vault/).

## 2. Start from the Actual Version in Your Application

### 2.1. Maven: Inspect What Resolves, Not Just What Is Written in the POM

```bash
# Record the JDK and Maven running in CI/container
mvn -version

# Inspect parent, BOMs, and dependencyManagement after aggregation
mvn help:effective-pom

# View the full selected tree, including transitive dependencies
mvn dependency:tree

# Focus on Core and Spring Cloud Vault
mvn dependency:tree -Dincludes=org.springframework.vault:spring-vault-core
mvn dependency:tree -Dincludes=org.springframework.cloud:spring-cloud-vault-config

# When you want to see nodes omitted due to duplicates/conflicts
mvn dependency:tree -Dverbose
```

**Hypothetical** sample output:

```text
com.example:orders-api:jar:1.0.0
\- org.springframework.cloud:spring-cloud-starter-vault-config:jar:5.1.0
   \- org.springframework.cloud:spring-cloud-vault-config:jar:5.1.0
      \- org.springframework.vault:spring-vault-core:jar:4.1.0
```

This illustrates how to read the **selected Core version**, **not** a claim that every Spring Cloud Vault 5.1.0 build always yields those exact branches. In this hypothetical case, review advisories and consider upgrading Core to patched `4.1.2` **if within your tested compatibility range**.

### 2.2. Gradle: Select the Right Configuration

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-cloud-vault-config
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-core
```

In Gradle output, `requested -> selected` shows the chosen version; `dependencyInsight` explains why (BOM, platform, conflict resolution, constraints, or lockfile). In multi-module builds, run the command on the **module whose runtime you are inspecting**, because the root project does not necessarily share the same graph. On Windows, use `gradlew.bat`.

**Three items to record in your lookup notes:**

1. `org.springframework.vault:spring-vault-core`: the **exact version**, e.g., `4.1.2`.
2. `spring-framework`/`spring-web`, Jackson, Reactor/WebFlux, Spring Data, and related cloud SDKs: **actual versions on the runtime classpath**.
3. Dependency origin: **declared directly** or **pulled transitively** from the Cloud Vault starter, BOM, or another module.

For `spring-vault-core`, distinguish **4.1.2** from **4.1.0**, even though both belong to the **4.1.x** line. Line-level Javadoc usually suffices for API signatures, whereas **patch release notes** reveal bug fixes, dependency upgrades, and advisories.

## 3. Source Priority Order When Looking Up Answers

No single page answers every question. Pick sources by purpose:

| Question You Are Solving | Source to Open First | Why |
| --- | --- | --- |
| How to configure KV, Transit, PKI, auth, leases | **Spring Vault Reference** for the exact Core line | Explains concepts, configuration, examples, and API scope |
| Does this method/constructor/parameter exist in my running version? | **Javadoc** for the exact line/patch, or JAR sources of that version | Shows Java signatures, generics, `Since`, `Deprecated`, exceptions |
| What did 4.1 add compared to 4.0? | **GitHub release notes/tags**, migration guides, tag comparisons | Highlights new features, fixes, dependency bumps, removed APIs |
| Issue appeared after updating from 4.1.1 to 4.1.2 | **Release tag 4.1.2** and linked issues/commits | Isolates patch changes from broad 4.1 line changes |
| Is `spring.config.import: "vault://"` valid? | **Spring Cloud Vault Reference** for your Cloud Vault line | Covers Config Data / auto-configuration, not Core-only `VaultTemplate` |
| Which Boot goes with which Cloud train? | **Spring Cloud project/release train notes** + Boot docs | Prevents pairing incompatible Cloud BOMs and Boot versions |
| What do Vault KV v2, Transit, or PKI server endpoints actually expect? | **HashiCorp Vault API/engine docs** + Vault Server version | Spring Java APIs abstract parts of HTTP paths and envelopes |
| Is there a CVE to patch in Core? | **Spring Security Advisories** and patch announcements | Affected conditions and patched branches differ from feature notes |
| Suspecting docs lag behind or differ from code | **Source code at the git tag**, artifact Javadoc, project tests | Verifies actual implementation instead of guessing from stale examples |

**Warning:** blogs, forum answers, and search snippets help orient you, yet may reference milestones, RCs, SNAPSHOTs, old class names, or unsupported settings. Finalize guidance only after checking docs for your **resolved version**.

## 4. Choosing Reference and Javadoc for Your Exact Line

### 4.1. Verified Documentation URL Table

| Using | Line Reference | Line Javadoc | Patch Release Notes Source |
| --- | --- | --- | --- |
| **3.2.x** | [Reference 3.2 – VaultTemplate](https://docs.spring.io/spring-vault/reference/3.2/vault/imperative-template.html) | [Javadoc 3.2 – VaultTemplate](https://docs.spring.io/spring-vault/reference/3.2/api/java/org/springframework/vault/core/VaultTemplate.html) | [Spring Vault GitHub Releases](https://github.com/spring-projects/spring-vault/releases) and the `3.2.n` tag in use |
| **4.0.x** | [Reference 4.0 – VaultTemplate](https://docs.spring.io/spring-vault/reference/4.0/vault/imperative-template.html) | [Javadoc 4.0 – VaultTemplate](https://docs.spring.io/spring-vault/reference/4.0/api/java/org/springframework/vault/core/VaultTemplate.html) | [Release 4.0.5](https://github.com/spring-projects/spring-vault/releases/tag/4.0.5) when checking patched releases |
| **4.1.x** | [Reference 4.1 – VaultTemplate](https://docs.spring.io/spring-vault/reference/4.1/vault/imperative-template.html) | [Javadoc 4.1 – VaultTemplate](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/core/VaultTemplate.html) | [Release 4.1.2](https://github.com/spring-projects/spring-vault/releases/tag/4.1.2) when checking patched releases |

**30-second exercise:** open the Javadoc of `VaultTemplate` for 3.2, then 4.0, then 4.1; compare **Constructor Summary** and **Method Summary**. On 3.2, find `RestTemplateBuilder`; 4.0 has `RestClientBuilder`; 4.1 introduces constructors taking `VaultClient`. You will immediately see why code snippets from articles targeting different versions **cannot be copied verbatim** even for the same class name.

**Special note on the website:** line-specific URLs such as `/reference/4.1/...` may **redirect to the canonical URL** `/reference/...`. What renders may follow the current stable branch and cached metadata from another point in time. **Always read the actual version banner on the page**, not just the URL path or search result title. To verify a **specific patch**, use the Reference/Javadoc links inside that patch's **GitHub release tag** and confirm the opened page matches.

`https://docs.spring.io/spring-vault/reference/` typically points to the **current release**; someday it will move to 4.2+. Thus it is **not a permalink** for 4.0 or 3.2 code behavior. Likewise, docs under `/reference/4.1/` can update with 4.1.x patches; if investigating a bug specific to 4.1.0, check the 4.1.0 release tag and source.

Sources: [Spring Vault Reference](https://docs.spring.io/spring-vault/reference/), [Spring Vault 4.1.2 release – Links](https://github.com/spring-projects/spring-vault/releases/tag/4.1.2).

### 4.2. Recommended Reading Order for Javadoc

For a class or interface, read in this order:

1. **Package + version banner:** e.g., `org.springframework.vault.core.VaultTemplate`, and confirm whether the Javadoc is for Spring Vault 4.1 or 3.2.
2. **Declaration:** which interfaces the class implements; can business code depend on `VaultOperations` instead of the concrete class?
3. **Constructor Summary:** which constructors exist, whether `Deprecated` or `Since` appears, and whether parameters take `SessionManager`, `VaultClient`, or `RestTemplateBuilder`.
4. **Method Summary:** exact names, overloads, generic return types, nullability; does `get` return `VaultResponse`, `VaultResponseSupport<T>`, or `Mono`?
5. **Method Details:** parameter/path descriptions, exceptions, thread-safety, and preconditions such as KV v1/v2, namespace, or lease TTL.
6. **See Also / Related Types:** follow links to `VaultOperations`, `VaultKeyValueOperations`, `VaultToken`, `SessionManager`, or `ReactiveVaultOperations`.
7. **Since / Deprecated for removal:** `Since: 4.1` = absent in 4.0; `Deprecated since 4.1` = still present in 4.1 with a recommended replacement; only when absent from the artifact is it **removed**.

**Do not mistake `@Deprecated` for a runtime error.** It signals a migration path to plan for, not that the app is broken today. **Do not assume `Since: 4.1` is supported in 4.0** just because a "current" page mentions that method.

## 5. Reading Real APIs: Examples from 3.x → 4.0 → 4.1

The following snippets show **changes at the client-initialization layer**, not changes across the entire business API.

### 5.1. 3.x Line: `RestTemplateBuilder`

Javadoc 3.2 defines `VaultTemplate(RestTemplateBuilder)` and `VaultTemplate(RestTemplateBuilder, SessionManager)`. Application code can use:

```java
// Spring Vault 3.2.x: variables configured at the infrastructure layer
VaultOperations vault = new VaultTemplate(restTemplateBuilder, sessionManager);
```

Here `restTemplateBuilder` is **`org.springframework.vault.client.RestTemplateBuilder`**, not to be confused with Spring Boot's builder class of the same name. When porting from older frameworks, verify both the **import statement** and signature.

### 5.2. 4.0 Line: `RestClientBuilder` on Spring Framework 7

Javadoc 4.0 provides `VaultTemplate(RestClientBuilder, SessionManager)`:

```java
// Spring Vault 4.0.x: RestClientBuilder and SessionManager constructed beforehand
VaultOperations vault = new VaultTemplate(restClientBuilder, sessionManager);
```

`RestClientBuilder` here belongs to `org.springframework.vault.client`. 4.0 keeps some `RestTemplate` compatibility paths, yet **having `RestClient` support does not mean `VaultClient` exists yet**. Check Spring Framework 7, JSON mappers, HTTP transport, and APIs removed from older versions.

### 5.3. 4.1 Line: `VaultClient` and New Constructors

Javadoc 4.1 documents `VaultTemplate(VaultClient, SessionManager)` with **`Since: 4.1`**:

```java
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

// Valid starting in 4.1+: called from configuration
VaultOperations createVaultOperations(VaultClient client,
                                     SessionManager sessionManager) {
    return new VaultTemplate(client, sessionManager);
}
```

This is a **method snippet**, not a standalone Java file; `client` must be configured with HTTPS, timeouts, `VaultEndpoint`, and needed customizers, while `sessionManager` must handle workload authentication properly. Starting in 4.1, constructors accepting older `RestTemplateBuilder`/`ClientHttpRequestFactory` types are marked **deprecated**, though not immediately removed.

### 5.4. Business APIs Often Need No Changes

Example reading a secret with explicit mount and version:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

VaultResponse readOrdersConfig(VaultOperations vault) {
    return vault
            .opsForKeyValue("secret", KeyValueBackend.KV_2)
            .get("orders/config");
}
```

Here `secret` is the **KV mount** and `orders/config` is the relative path inside the mount. The domain method `opsForKeyValue(mount, KeyValueBackend.KV_2)` works consistently across all versions supporting it; **do not** prepend `secret/data/` to the `get` argument.

Starting in 4.1, an overload `opsForKeyValue(String mount)` auto-detects the KV version, which queries mount info on the Vault server. **Do not switch to the new overload just to shorten code** if mount-discovery permissions are untested in production. When specific KV versions are needed, use `opsForVersionedKeyValue`.

**Lesson from Javadoc:** verify signatures in the exact version, keep domain APIs when they meet requirements, and change HTTP, converter, or session initialization only where release notes/Javadoc direct.

Sources: [VaultTemplate Javadoc 3.2](https://docs.spring.io/spring-vault/reference/3.2/api/java/org/springframework/vault/core/VaultTemplate.html), [4.0](https://docs.spring.io/spring-vault/reference/4.0/api/java/org/springframework/vault/core/VaultTemplate.html), [4.1](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/core/VaultTemplate.html), [4.1.0 release](https://github.com/spring-projects/spring-vault/releases/tag/4.1.0).

## 6. How to Read Release Notes from Major Features to Small Patches

A GitHub page like `/releases/tag/4.1.2` typically groups notes into sections:

| Release Notes Section | Questions to Answer | Example Impact on SPRING_VAULT |
| --- | --- | --- |
| **New Features** | Which APIs/engines were added? Method names, `Since`, config flags | Spring Vault **4.1.0** introduces `VaultClient`, `ManagedSecret`, `CertificateContainer`, and KV version detection |
| **Breaking Changes / Removals** | Which classes, constructors, options, or dependencies were removed or changed contract? | **4.0.0** bumps to Framework 7 and drops older deprecated APIs; legacy code must be audited |
| **Deprecations** | Which APIs remain available with a replacement path? When might they be removed? | `RestTemplate` customization paths in 4.1 encourage migrating to `VaultClient` |
| **Bug Fixes** | Do real bugs affect paths, auth, JSON, or rotation? | **4.1.2** fixes a case where concurrent failed certificate rotations could overwrite a pending retry |
| **Dependency Upgrades** | To which versions were Spring Framework, Data, Reactor, Jackson, Security bumped? | **4.1.2** lists Framework **7.0.11**, Reactor **2025.0.9**, Spring Data **2026.0.3**, Jackson 3 **3.1.8** |
| **Security Advisories** | Which CVEs apply, which patch fixes them, and under what conditions? | **CVE-2026-41698** fixed in **4.0.5/4.1.2** |
| **Documentation** | Which guides were added or updated? | Credential rotation examples or client access updates |

### 6.1. Read the Exact Source Release and Compare Tags

Example upgrading from `4.1.0` to `4.1.2`:

1. Open [tag 4.1.0](https://github.com/spring-projects/spring-vault/releases/tag/4.1.0) to understand **features present since the start of the 4.1 line**.
2. Open [tag 4.1.2](https://github.com/spring-projects/spring-vault/releases/tag/4.1.2) to inspect **bug fixes and dependency upgrades in the patch**.
3. To explain code-level changes, open [compare 4.1.0...4.1.2](https://github.com/spring-projects/spring-vault/compare/4.1.0...4.1.2) or linked commits/issues, distinguishing public API changes from internal implementation changes.
4. Confirm the **resolved artifact** is 4.1.2 and re-run tests—reading release notes does not update `pom.xml` or lockfiles by itself.

**Never read only the "Features" section.** A patch release may focus purely on security fixes, concurrency, HTTP/JSON dependencies, or TLS—things far more critical than new features for a secrets-management service.

### 6.2. Release Notes Summary Template for a Pull Request

```text
Library:     org.springframework.vault:spring-vault-core
From → To:   4.1.0 → 4.1.2
Target:      Spring Boot 4.2.x + Cloud Vault 5.1.x (if using starter)
Why:         Fix CVE-2026-41698 and pick up bug fixes
Public API:  Checked against 4.1 Javadoc and active call sites
Classpath:   Resolved Spring Framework, Jackson, Reactor, Spring Data versions
Tests:       Workload auth, KV v1/v2, token/lease, Transit, PKI, TLS, 403
Evidence:    Release tag + advisory + dependency tree + integration test
Rollback:    Revert BOM/override/lockfile and artifact together
```

This is an illustrative template; only record "Tests: PASS" after CI/tests actually complete. If errors appear after upgrading, compare **actual versions, API deltas, and config changes** first rather than immediately blaming Vault Server.

Sources: [Release 4.1.0](https://github.com/spring-projects/spring-vault/releases/tag/4.1.0), [Release 4.1.2](https://github.com/spring-projects/spring-vault/releases/tag/4.1.2), [Spring Vault 4.0.5/4.1.2 announcement](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/).

## 7. Read Security Advisories Separately from General Guides

A recent example at the time of writing is **CVE-2026-41698: Spring Vault Path Traversal via unsanitized secret path parameter**. Spring's **2026-11-19** announcement specifies fixes in **Spring Vault 4.0.5** and **4.1.2**. When assessing impact:

1. Verify the **runtime** `spring-vault-core` version via the dependency tree; do not use the Cloud Vault starter version as a proxy.
2. Read the [official advisory](https://spring.io/security/cve-2026-41698/) to confirm **affected versions** and impacted APIs/conditions; do not assume every Vault app is exposed identically.
3. Match the patch to your **active Framework/Boot/Cloud branch**; do not force Core 4.1 onto Spring Framework 6 just to get a higher patch number.
4. Audit **secret paths from untrusted sources**: never concatenate arbitrary absolute URLs, `../`, encoded traversal sequences, or inputs that select namespaces or Vault endpoints.
5. Keep Vault tokens **least-privilege**, granting `read`/`write` only on exact required KV/Transit/PKI paths, monitor 403 errors, and enforce TLS.
6. Write integration tests proving out-of-keyspace paths are rejected; never run tests with a root token as proof that policies are right.

**A patch does not replace security design.** Similarly, `@Deprecated` is not a security advisory: it communicates API evolution, whereas an advisory pinpoints vulnerabilities and fixed branches. Read **both** when upgrading dependencies.

## 8. Read Spring Cloud Vault by Exact Line—Do Not Apply Core Examples Mechanically

**Spring Vault Core** provides `VaultTemplate`, `VaultOperations`, `VaultClient`, and token/lease APIs. **Spring Cloud Vault Config** loads secrets into Spring `Environment`, configuring `spring.config.import` and `spring.cloud.vault.*` properties. Both docs may discuss the same authentication method while giving **different setup instructions**.

Example that **only applies with a compatible Spring Cloud Vault starter**:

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
      kv:
        enabled: true
        backend: secret
```

Addresses, roles, and mounts are illustrative. The pod needs a ServiceAccount JWT, a Vault Kubernetes auth mount/role, and matching policies. **If the app only adds `spring-vault-core`, this YAML does not enable Cloud Vault's Config Data loader.**

Cloud Vault pages to check by version line:

- [Spring Cloud Vault 5.0 – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/5.0/quickstart.html) when using **Cloud Vault 5.0.x**.
- [Spring Cloud Vault 5.1 – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/5.1/quickstart.html) when using **Cloud Vault 5.1.x**.
- [Spring Cloud Vault current](https://docs.spring.io/spring-cloud-vault/reference/) only when intentionally checking the latest line **after verifying the version banner**.
- [Spring Cloud releases](https://spring.io/projects/spring-cloud/) to confirm Cloud train / Boot compatibility.

**Match the question to the right doc set:** asking "why isn't `spring.config.import=vault://` loading properties?" belongs in **Spring Cloud Vault Config Data**. Asking "since when does `VaultTemplate(VaultClient, SessionManager)` exist?" belongs in **Spring Vault Core Javadoc**. Asking "how does KV v2 delete differ from destroy?" requires comparing **Spring Vault's versioned KV API and HashiCorp Vault's KV v2 API**. Looking in the wrong doc repo leads to editing the wrong dependency.

## 9. Complete Walkthrough: Finding the Right Docs for KV, Auth, Transit, PKI, and Leases

Suppose `orders-api` runs `spring-vault-core:4.0.5`, authenticates via Kubernetes, and retrieves leased database credentials; the team spots an article mentioning `ManagedSecret` and `CertificateContainer`.

| Task | Right Source | Technical Decision |
| --- | --- | --- |
| Check whether `ManagedSecret` exists in 4.0.5 | Release **4.1.0** + Javadoc **4.0** and **4.1** | Do not call 4.1-only APIs in a 4.0 codebase |
| Read KV v2 via `VaultOperations` | 4.0 KV Reference + 4.0 `VaultKeyValueOperations` Javadoc | Use the explicit `KeyValueBackend.KV_2` overload |
| Log in using Kubernetes JWT | 4.0 Authentication Reference + Vault Server Kubernetes auth docs | Verify role, bound ServiceAccount, namespace, audience, TTL |
| Renew token and database credential leases | 4.0 Authentication / Lease lifecycle Reference | Separate **token lifecycle** from **secret lease lifecycle** |
| Encrypt via Transit with an existing key | 4.0 Transit API Reference + Vault Transit server docs | `opsForTransit` requires Vault policies on encrypt/decrypt paths |
| Issue PKI certificates | 4.0 PKI API Reference + Vault PKI server docs | Match role/TTL; automatic rotation depends on version-specific APIs |
| Upgrade Core to 4.1 for managed rotation | 4.1.0 release notes + 4.1 Javadoc + compatibility matrix | Plan a full upgrade and test JSON/HTTP/auth/lease/PKI, not a bare version bump |
| Diagnose 403 after version change | Vault policy/auth docs + redacted HTTP response/trace | A 403 alone does not prove a Java API bug |

**Mind the Vault Server layer:** a KV v2 HTTP request targets `secret/data/...`, while Spring's domain call `opsForKeyValue("secret", KV_2).get("orders/config")` accepts the relative path `orders/config`. Reading Vault HTTP API docs while ignoring the Spring domain layer often causes `data/` to be prepended twice.

**Mind token vs. lease:** `SessionManager` manages the Vault token, whereas dynamic credentials carry their own `lease_id`/TTL. When reading rotation API docs, verify whether the API refreshes the **token**, the **database credential**, the **TLS certificate**, or merely returns a response. A bean loaded once at startup does not automatically push rotated credentials into application datasources or SSL contexts.

## 10. When Official Docs Conflict or Examples Fail to Compile

Sometimes **reference prose lags behind the Javadoc** of a new patch or line, or the website redirects to another version. Follow this verification sequence:

1. Re-read the **exact version you are building** (e.g., `4.1.2`) and the **Javadoc version banner**.
2. Check **imports** and parameter types: `RestTemplateBuilder` in Spring Vault differs from builders of the same name in other frameworks; AWS SDK v1 uses `com.amazonaws.*`, while SDK v2 uses `software.amazon.awssdk.*`.
3. Compare overloads/constructors in the matching-line Javadoc, paying close attention to `Since`/`Deprecated`.
4. If Javadoc remains unclear, inspect **source at the release tag** for that exact version, then check related tests or commits.
5. Compile or run an integration test **in your own project** to confirm; never add extra SDKs "just in case" or toss in random `exclude`s.
6. Document evidence and scope constraints: "example valid for 4.1.2+", "requires Spring Framework 7", "requires KV v2", "requires mount discovery permission."

**Real 4.1 example:** `AwsIamAuthenticationOptions` Javadoc uses AWS SDK v2's `software.amazon.awssdk.auth.credentials.AwsCredentialsProvider`, while some older guide sections still mention `BasicAWSCredentials` from AWS SDK v1. Copying code from prose without checking **artifact Javadoc** fails to compile. Similarly, the 4.1 GCP IAM builder uses `credentials(...)`; older snippets may show a different method name. In such cases, **trust the actual API signature of your resolved version**, then pick the matching SDK.

**Do not treat every source change as public API:** classes in `internal`, implementation details, package-private types, or test fixtures can change without breaking-change announcements. Prefer documented public interfaces like `VaultOperations` unless intentionally extending lower layers.

Sources: [AWS IAM options Javadoc 4.1](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/authentication/AwsIamAuthenticationOptions.AwsIamAuthenticationOptionsBuilder.html), [GCP IAM options Javadoc 4.1](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthenticationOptions.GcpIamCredentialsAuthenticationOptionsBuilder.html), [Spring Vault Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html).

## 11. Standard Lookup Workflow for a Ticket or Upgrade PR

| Step | Action | Evidence to Save |
| --- | --- | --- |
| **1. Record runtime versions** | Maven `dependency:tree` / Gradle `dependencyInsight`; check JDK and Framework | Coordinates for Core, Cloud Vault, Boot, Framework, and version source |
| **2. Pick exact docs line** | Reference/Javadoc for **3.2**, **4.0**, or **4.1** | URL + version banner + lookup date |
| **3. Verify API** | Constructors, imports, `Since`, `Deprecated`, return types, exceptions | Links to class/method Javadoc and replacement plan |
| **4. Read release delta** | Old tag, new tag, commit/issue comparisons | Features, bug fixes, dependency shifts, removals |
| **5. Check security** | Spring Advisories for relevant CVEs | Affected versions, fixed versions, required mitigations |
| **6. Check Cloud/Boot** | Cloud train matching Boot; starter distinct from Core | BOMs and runtime classpath without mixed generations |
| **7. Read Vault Server docs** | KV version, auth role, Transit/PKI paths, and ACLs | Required engine/mount/policy/TTL |
| **8. Test** | Compile/build, test auth/KV/lease/Transit/PKI and 403/404/TLS errors | Real CI and test outputs, never assumptions |
| **9. Review & document** | Cite versioned source URLs rather than generic "latest" links | PR explains why the API matches the running version |

### Self-Check Exercise

Suppose you receive a task: "use constructor `VaultTemplate(VaultClient, SessionManager)` to replace an old `RestTemplateCustomizer` in a service running Spring Vault 4.0.5":

1. Confirm `spring-vault-core` resolves to **4.0.5**.
2. Open [VaultTemplate Javadoc 4.0](https://docs.spring.io/spring-vault/reference/4.0/api/java/org/springframework/vault/core/VaultTemplate.html) and [Javadoc 4.1](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/core/VaultTemplate.html).
3. Observe that the constructor accepting `VaultClient` carries `Since: 4.1`; you **cannot** drop that code into a 4.0.5 project merely by fixing imports.
4. Decision: either stay on the `RestClientBuilder` path supported in 4.0 for now, or plan a coordinated upgrade of Core and aligned dependencies to 4.1.
5. Read [release notes 4.1.0](https://github.com/spring-projects/spring-vault/releases/tag/4.1.0) and [4.1.2](https://github.com/spring-projects/spring-vault/releases/tag/4.1.2), check advisories, and test Vault auth, KV, tokens/leases, and HTTP/TLS.

**Key answer:** matching class names do not guarantee matching constructors; always check **`Since`** against your actual version.

## 12. Checklist When Reading Any Spring Vault Example

- [ ] I know the exact resolved version of `org.springframework.vault:spring-vault-core` from Maven/Gradle **runtime**.
- [ ] I know whether I am reading **Spring Vault Core** or **Spring Cloud Vault**, and whether Boot/Cloud BOMs align.
- [ ] The Reference/Javadoc page displays the **right line and patch**; redirects or "current" pages have not misled me.
- [ ] I verified `Since`, `Deprecated`, overloads, imports, and return types for the APIs I plan to call.
- [ ] I read release notes from old to new version, covering bug fixes, dependency upgrades, removals, and migration notes.
- [ ] I cross-checked relevant advisories (especially CVE-2026-41698 for affected branches).
- [ ] JSON mapper, HTTP transport, Reactor/Spring Data/cloud SDK match the stack generation and sit on the runtime classpath.
- [ ] Vault Server exposes the right engine/mount/auth role, with least-privilege Vault policies for KV/Transit/PKI.
- [ ] Token TTL/lease/rotation and 401/403/404/TLS errors are tested on the actual version.
- [ ] PRs or internal docs record **exact versions + versioned source links + verification results**, not vague "latest" links.

**Key takeaway:** a reliable lookup starts from the **resolved artifact**, moves to **version-matched Javadoc/Reference**, cross-checks **patch release tags and advisories**, and finishes by **testing against Vault Server with real policies**. That is how you prevent API mismatches when building high-security secrets integrations.

### Official References

1. [Spring Vault – Project and Release Lines](https://spring.io/projects/spring-vault/)
2. [Spring Vault – Current Reference (always check the version banner)](https://docs.spring.io/spring-vault/reference/)
3. [Spring Vault 3.2 – VaultTemplate Reference](https://docs.spring.io/spring-vault/reference/3.2/vault/imperative-template.html)
4. [Spring Vault 3.2 – VaultTemplate Javadoc](https://docs.spring.io/spring-vault/reference/3.2/api/java/org/springframework/vault/core/VaultTemplate.html)
5. [Spring Vault 4.0 – VaultTemplate Javadoc](https://docs.spring.io/spring-vault/reference/4.0/api/java/org/springframework/vault/core/VaultTemplate.html)
6. [Spring Vault 4.1 – VaultTemplate Javadoc](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/core/VaultTemplate.html)
7. [Spring Vault 4.1.0 – Release Notes](https://github.com/spring-projects/spring-vault/releases/tag/4.1.0)
8. [Spring Vault 4.1.2 – Release Notes / Javadoc Links](https://github.com/spring-projects/spring-vault/releases/tag/4.1.2)
9. [Spring Vault 4.0.5 – Release Notes](https://github.com/spring-projects/spring-vault/releases/tag/4.0.5)
10. [Spring Vault 4.0.5 and 4.1.2 – Patch Announcement 2026-11-19](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
11. [Spring – CVE-2026-41698 Advisory](https://spring.io/security/cve-2026-41698/)
12. [Spring Cloud Vault 5.0 – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/5.0/quickstart.html)
13. [Spring Cloud Vault 5.1 – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/5.1/quickstart.html)
14. [Spring Cloud 2026.0.0 GA and Release Train](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/)
15. [Spring Cloud – Release Train Compatibility](https://spring.io/projects/spring-cloud/)
16. [Maven – Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
17. [Gradle – Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
18. [HashiCorp Vault – API Documentation](https://developer.hashicorp.com/vault/api-docs)
