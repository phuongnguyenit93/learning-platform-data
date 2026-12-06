# Reading the Compatibility Matrix Before Changing JDK, Boot, Spring-WS, or WSS4J

A Spring Web Services project rarely has only a single dependency. The SOAP runtime typically combines the JDK, Spring Boot, Spring Framework, Spring-WS, JAXB, SAAJ or Axiom, WSS4J, Apache Santuario, an XML Security provider, an HTTP client, and logging/observability libraries. Upgrading a single component in isolation can alter APIs, namespaces, the selected provider, XML parsing behavior, TLS defaults, or security algorithms.

Therefore, before changing the JDK, Boot, Spring-WS, or WSS4J, read the **compatibility matrix of the entire release train**. The fact that a version exists on Maven Central does not mean it is compatible with the remaining components or supported by the vendor. A passing build is also insufficient to prove SOAP interoperability.

This lesson belongs to the **Upgrades and Migration** chapter of the `SPRING_WEB_SERVICES` module. The module covers contract-first SOAP development with Spring Web Services, XSD/WSDL design, JAXB, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Migration must evaluate **binary/source compatibility, XML/JAXB behavior, SOAP wire format, cryptographic policy, and operations**.

The examples target Java 17+ and Spring Framework/Spring-WS generations that use Jakarta APIs; the specific Java baseline must be taken from the release notes and system requirements of the exact version chosen. Maven/Gradle snippets are structural templates and must be replaced with a verified release train. There is no additional SPECIAL_NOTE for this lesson.

## Learning Objectives

1. Build a compatibility matrix before upgrading JDK, Boot, Framework, Spring-WS, and WSS4J.
2. Distinguish between a version that exists, a version that is compatible, and a version that is supported.
3. Understand the impact of migrating from `javax.*` to `jakarta.*`, JAXB runtime, SAAJ providers, and XML security libraries.
4. Use the Spring Boot BOM/dependency management to avoid mixing release trains.
5. Detect dependency convergence issues, transitive overrides, and duplicate providers.
6. Plan a migration sequence with verifiable incremental changes.
7. Verify WS-Security signature, encryption, UsernameToken, certificates, and algorithm policy after an upgrade.
8. Design test gates for build, contract, SOAP interoperability, TLS, performance, and rollback.
9. Separate dependency migration issues from contract or application change issues.

## 1. Why Read the Compatibility Matrix First?

~~~mermaid
flowchart TD
    A["JDK / JVM"] --> B["Spring Boot platform"]
    B --> C["Spring Framework"]
    C --> D["Spring Web Services"]
    D --> E["SOAP message factory"]
    E --> F["SAAJ provider / Axiom"]
    D --> G["JAXB API + runtime"]
    D --> H["WSS4J"]
    H --> I["XML Security / Santuario"]
    H --> J["Crypto provider / keystore"]
    D --> K["HTTP transport / client"]
    C --> L["Servlet container"]
    E --> M["XML parser / Transformer"]
~~~

Each edge carries its own constraints:

- The JDK determines the class-file level, APIs included in the JDK, TLS provider, crypto defaults, and module behavior.
- Spring Boot manages dependency versions via its BOM; Spring Framework and Spring-WS must belong to a compatible release train.
- Spring-WS requires a SOAP API/provider matching the `javax` or `jakarta` generation.
- The JAXB API and implementation must be compatible in namespace, runtime, and generated code.
- WSS4J depends on XML Security/Santuario, StAX, cryptographic libraries, and how security headers are parsed/processed.
- SAAJ/Axiom determines the message model, MIME handling, caching, and serialization.
- The container/HTTP stack determines the servlet namespace, TLS, connection pool, and request limits.

A `NoSuchMethodError` can occur due to a binary mismatch even when source compiles; a `ClassNotFoundException` can happen because a provider/runtime is missing; a SOAP Fault `InvalidSecurity` may appear even with unchanged application code because WSS4J/Santuario changed how tokens or algorithms are handled.

## 2. What Dimensions Should the Compatibility Matrix Cover?

Do not build a table with only artifacts and versions. At minimum, the matrix needs:

| Component | What to Verify | Primary Source |
| --- | --- | --- |
| JDK | Supported Java versions, bytecode target, TLS/crypto behavior | Vendor system requirements, JDK release notes |
| Spring Boot | Supported JDK, managed Framework line, dependency BOM | Boot reference/release notes |
| Spring Framework | Compatible Boot line, Jakarta baseline, deprecations | Framework release notes |
| Spring-WS | Supported Framework/Java line, SOAP API, SAAJ/Axiom | Spring-WS reference/release notes |
| JAXB | `javax` or `jakarta`, API/runtime alignment, XJC generated code | Jakarta XML Binding/provider docs |
| SAAJ | SOAP API namespace, implementation/provider selection | Spring-WS/provider docs |
| Axiom | Spring-WS adapter and Axiom core version compatibility | Spring-WS/Axiom release notes |
| WSS4J | Spring-WS integration, Java baseline, supported security actions | WSS4J release notes |
| Santuario/XML Security | WSS4J transitive range, XML Signature/Encryption behavior | Apache Santuario docs |
| Crypto provider | JDK/provider algorithm availability and policy | Provider/JDK documentation |
| Servlet container | Jakarta Servlet version and Boot compatibility | Boot/container docs |
| HTTP client | TLS, timeout, pooling, proxy, streaming behavior | Client library docs |

### 2.1. A Downloadable Version Is Not Necessarily a Compatible Version

Three concepts must be distinguished:

- **Available:** the artifact is published and the repository can resolve it.
- **Compatible:** upstream documentation/test matrix indicates the components can work together.
- **Supported:** the combination falls under the vendor/project support policy and continues to receive security/bug fixes.

A combination may build by forcing transitive versions yet not be tested or supported upstream. When an incident occurs, overriding dependencies can make it hard for maintainers to reproduce.

### 2.2. Control the Release Train via a Single Version Management Source

If using Spring Boot, prefer the versions managed by the Boot BOM. Do not independently upgrade `spring-core`, `spring-context`, `spring-ws-core`, or WSS4J one by one to the latest release. If an override is necessary, you must have compatibility evidence and a regression test clearly explaining why.

With Spring Framework/Spring-WS used standalone without Boot, manage the matrix yourself: Framework line, WS line, SOAP API/provider, JAXB runtime, WSS4J, and Java baseline.

### 2.3. Project Matrix Template

| Dimension | Current baseline | Target candidate | Evidence | Gate |
| --- | --- | --- | --- | --- |
| JDK | Current production version | Target JDK | Vendor supported matrix | Compile + runtime tests |
| Spring Boot | Current BOM | New BOM | Boot release notes | Context + integration tests |
| Spring Framework | BOM-managed | Version selected by target BOM | Framework compatibility | No linkage errors |
| Spring-WS | Current version | Supported target version | WS reference/release notes | SOAP contract suite |
| JAXB API/runtime | Current provider | Aligned API + runtime | Namespace/provider docs | Generated clients |
| SAAJ/Axiom | Current message factory | New provider or kept as-is | Provider docs | SOAP 1.1/1.2 + MTOM |
| WSS4J/Santuario | Current dependency graph | Verified transitive set | WSS4J release notes | WS-Security interop |
| Servlet/container | Current runtime | Container compatible with target Boot/JDK | Container matrix | HTTP/TLS integration |
| Partner clients | Confirmed Java/.NET stack | Unchanged or has a plan | Partner test evidence | Certification/UAT |

Fill in versions/tags and evidence links for the **exact target release**. If a cell lacks evidence, mark it UNKNOWN and treat it as a blocker before production rather than guessing.

## 3. Changing the JDK: More Than Just Changing sourceCompatibility

### 3.1. Check the Java Baseline of the Entire Release Train

Read the system requirements of Boot, Framework, Spring-WS, WSS4J, and the providers. The component with the highest baseline can determine the minimum runtime. At the same time, check build plugins, compiler, test runner, JAXB/XJC toolchain, Maven/Gradle wrapper, and container image.

Distinguish between:

- **Build JDK:** the JVM running Maven/Gradle and compiler plugins.
- **Compile target/release:** the bytecode/API level to which source is compiled.
- **Runtime JDK:** the JVM running the production application.
- **Toolchain JDK:** the JVM/tool used for XJC, tests, or code generation.

You can compile to a target lower than the build JDK, but you cannot call APIs that only exist in a newer runtime if the app must run on an older runtime.

### 3.2. Check TLS and Cryptographic Defaults

Changing the JDK can alter default TLS protocols/cipher suites, truststore behavior, disabled algorithms, provider ordering, and certificate path validation. For SOAP secured by HTTPS/mTLS or WS-Security X.509, check:

- Server/client certificate chain and hostname verification.
- TLS protocol/cipher compatibility with partners.
- Key algorithm/key size and certificate signature algorithm.
- Keystore format/type and alias lookup.
- Trust anchor, intermediate certificate, and expiry handling.
- Algorithms disabled by the JDK security policy.
- XML Signature canonicalization/digest/signature algorithms supported by partners.

Do not weaken JVM-wide security properties just to make a legacy partner work without risk approval, scope isolation, and a migration plan.

### 3.3. Build Tools and Generated Sources

Upgrading the JDK requires checking the Maven/Gradle wrapper, compiler plugin, test plugin, annotation processors, XJC, and code-generation tasks. Generated source can differ when the JAXB tool version changes even if the XSD does not. Save the generated source diff and inspect APIs/QNames/annotations instead of regenerating and committing without review.

## 4. Upgrading Spring Boot and Spring Framework Along the Release Train

### 4.1. The Boot BOM Is a Set of Versions Managed Together

Spring Boot dependency management selects versions for libraries belonging to the platform. When changing the Boot version, inspect the dependency graph diff because many artifacts may change even if you did not directly edit their dependency declarations.

Do not use a strategy of “new Boot + keep a few old Spring Framework jars + latest Spring-WS”. Unless explicit upstream guidance allows it, keep Spring Framework modules on the same line managed by the target Boot release. Some runtime errors only surface when code calls a method newer than the API actually loaded.

### 4.2. Distinguish Boot Upgrades from Application Dependency Upgrades

| Change | Typical Risk | What to Check |
| --- | --- | --- |
| Boot parent/BOM | Many transitive versions change | Dependency diff + integration suite |
| Spring Framework | API/deprecation, proxy/transactions, Servlet integration | Compile + context + endpoint tests |
| Spring-WS | Message factory/interceptor/client behavior | SOAP contract + wire tests |
| Servlet container | Jakarta Servlet baseline, filters, error handling | HTTP integration/TLS |
| Logging/APM | Pattern/encoder/agent changes | Redaction/security tests |

Do not bundle every major upgrade into a single commit if you need to pinpoint regressions easily. You can upgrade the Boot platform first, then handle compile/runtime migrations and SOAP provider issues in separate commits.

### 4.3. Maven: Use Parent or BOM Consistently

Example using the Boot parent (placeholder version must be replaced with a verified release):

~~~xml
<parent>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-parent</artifactId>
  <version>${boot.version}</version>
  <relativePath/>
</parent>

<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web-services</artifactId>
  </dependency>
</dependencies>
~~~

If not using the Boot parent, import the `spring-boot-dependencies` BOM in `dependencyManagement` and still declare versionless dependencies for artifacts managed by the BOM. Avoid manually pinning versions that overlap with the BOM without good reason.

### 4.4. Gradle: Use platform/BOM

~~~kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:${bootVersion}"))
    implementation("org.springframework.boot:spring-boot-starter-web-services")
}
~~~

This is a Kotlin DSL example. If the Boot plugin already configures dependency management, do not redundantly import the platform in a way that creates confusing precedence. Verify the actual resolution result using Gradle dependency insight.

## 5. javax to jakarta: Namespace and Ecosystem Migration

### 5.1. Not a Simple Package Rename

Jakarta EE APIs previously under the `javax.*` namespace moved many enterprise APIs to `jakarta.*`. This change is binary incompatible at the type level: `javax.xml.bind.JAXBContext` and `jakarta.xml.bind.JAXBContext` are two different classes. A library compiled against the old API namespace cannot be treated as a drop-in replacement for the new namespace.

Pay special attention to:

- JAXB annotations/runtime and generated source imports.
- SAAJ SOAP APIs/provider packages.
- Servlet API and Spring Boot generation.
- Validation API/implementation if SOAP requests use Bean Validation.
- Activation/DataHandler APIs for attachments/MTOM.
- JAX-WS/JAXB code generation tools and plugin versions if used by the project.

### 5.2. Source Code Might Mix Both Namespaces, but Runtime Breaks Easily

A project might compile if both API jars sit on the classpath, but that does not mean object models/interceptors can exchange types between them. Generated classes carrying annotations from a different namespace than the runtime marshaller may go unrecognized or fail binding.

Do not solve this by adding both API dependencies and hoping the provider figures it out. Lock in the target namespace, upgrade the matching provider, and regenerate/migrate code in a controlled manner.

### 5.3. XSD/WSDL Do Not Necessarily Change Namespaces When Java Packages Change

XML namespaces in a contract are QNames on the wire; generated Java packages are implementation mappings. Changing package imports from `javax` to `jakarta` does not automatically require changing XSD `targetNamespace` or operation QNames. Keep the wire contract unchanged when only migrating the runtime and the contract is unchanged; confirm with before/after golden SOAP fixtures.

### 5.4. Generated Classes and Binding Customizations

When changing JAXB/XJC generation:

1. Pin the tool version, binding files, and catalog/resolver inputs.
2. Generate into a clean directory to avoid leftover stale generated sources.
3. Diff class names, imports, annotations, element QNames, enum constants, and adapter mappings.
4. Compile client/server within the matching runtime namespace.
5. Marshal/unmarshal old and new fixtures; compare XML infoset/QNames, not just string formatting.
6. Check schema validation/default/nillable/presence behavior.

Do not hand-edit generated sources to make the build pass if the next generation step will overwrite them. Put customizations into an XJB/binding file or a separate mapper.

## 6. Upgrading WSS4J and XML Security Libraries

### 6.1. WSS4J and Santuario Must Be Treated as a Unit

WSS4J processes WS-Security actions/token profiles and depends on XML Security/cryptographic libraries. Upgrading Santuario or WSS4J independently can change XML Signature/Encryption parsing, algorithm support, secure validation defaults, ID resolution, or exception behavior.

Practical rules:

- Read the WSS4J release notes and dependency requirements of the target version.
- Prefer the transitive versions managed/tested by that WSS4J release.
- Do not override XML Security/Santuario independently just because a scanner reports a newer version; identify a compatible patched version.
- Check the Java security provider, Bouncy Castle, or other providers if the application uses them.
- Verify algorithm policies and certificate/key strength with partners.

### 6.2. WS-Security Behaviors to Retest

| Capability | Regression Checks to Run |
| --- | --- |
| UsernameToken PasswordText | Callback/password validation, encoding, timestamp freshness |
| UsernameToken PasswordDigest | Nonce, Created, replay cache, shared secret semantics |
| X.509 Signature | Trust chain, key selection, signature verification, and signed parts |
| XML Encryption | Key transport, data encryption, decrypt order, and content type |
| Timestamp | Clock skew, expiry, created/expiry semantics |
| Derived keys / tokens | Profile/action compatibility if currently in use |
| SOAP 1.1/1.2 | Fault mapping, SOAP headers, and action behavior |
| WS-Addressing | Action/To/MessageID and endpoint routing |

If the new version rejects a signature a partner currently uses, do not rush to enable an insecure algorithm globally. Collect the algorithm URI and key/cert properties from safe metadata; confirm policy/vendor support, then build a migration plan with the partner.

### 6.3. XML Signature Is Not Just Checking a Signature

Signature verification depends on the canonicalization transform, digest algorithm, signature algorithm, ID attributes, reference resolution, namespace handling, and which element is actually signed. Regression tests must catch XML Signature Wrapping (XSW), ID ambiguity, and cases where the Body is verified while the endpoint reads a different node.

Verify that the security engine validates the exact required SOAP Body/Headers and that the application processes those same verified nodes. Do not test only a valid signature; verify that a tampered Body, duplicate IDs, wrapping, external references, and untrusted keys are all rejected.

### 6.4. TLS and WS-Security Are Different Protection Layers

A JDK/provider upgrade can affect TLS handshakes and certificate paths; a WSS4J upgrade can affect message-level signature/encryption. Run separately:

- HTTP TLS/mTLS tests with production-like truststore/client certs.
- WS-Security signing/encryption interop tests over real HTTP transport.
- End-to-end tests with Java/.NET partners or golden signed fixtures.
- Tests for rotated/expired certs, unknown CA, weak algorithms, and clock skew.

Do not treat a passing TLS handshake as proof that XML Signature passes, or vice versa.

## 7. Reading the Dependency Graph Instead of Guessing from Build Files

### 7.1. Maven: Inspect the Dependency Tree and Convergence

~~~powershell
mvn -DskipTests dependency:tree
mvn -DskipTests dependency:tree -Dincludes=org.springframework,org.springframework.ws,org.apache.wss4j,org.apache.santuario
mvn help:effective-pom
~~~

Inspect resolved versions, dependency paths, and exclusions. Use Maven Enforcer (for example, dependency convergence/require upper bound according to policy) to detect version drift. Enforcer rules must be configured appropriately; do not enable rules mechanically if the BOM performs intentional dependency mediation.

### 7.2. Gradle: dependencyInsight

~~~powershell
.\gradlew dependencies --configuration runtimeClasspath
.\gradlew dependencyInsight --dependency spring-ws-core --configuration runtimeClasspath
.\gradlew dependencyInsight --dependency wss4j-ws-security-common --configuration runtimeClasspath
.\gradlew dependencyInsight --dependency xmlsec --configuration runtimeClasspath
~~~

Inspect both compile and runtime configurations. A dependency may compile cleanly while `runtimeClasspath` pulls in a different implementation/provider due to transitive dependencies or constraints.

### 7.3. Detecting Duplicate APIs/Providers

What to look for:

- The same Spring Framework module appearing in multiple versions.
- Multiple implementations/providers for the same JAXB API namespace.
- SAAJ API and implementation mismatch, or provider discovery selecting an unintended provider.
- Both `javax` and `jakarta` API jars unintentionally brought onto the classpath.
- WSS4J/Santuario versions overridden outside WSS4J's dependency range.
- Two XML parser/Transformer providers altering provider selection.
- BC/provider jars on the classpath with a different version than expected by the security configuration.

The dependency tree is the first step; when runtime still selects an unexpected provider, inspect classloader/provider discovery and the effective runtime image/container. Do not log secrets/system properties to debug the classpath.

## 8. A Verifiable Migration Workflow

### 8.1. Split Migration into Baselined Steps

~~~mermaid
flowchart TD
    A["Freeze current baseline"] --> B["Capture dependency graph + test results"]
    B --> C["Choose target release train"]
    C --> D["Verify official compatibility evidence"]
    D --> E["Upgrade JDK/build tool"]
    E --> F["Upgrade Boot/Framework platform"]
    F --> G["Align Spring-WS + JAXB/SAAJ/Axiom"]
    G --> H["Align WSS4J + Santuario/providers"]
    H --> I["Run SOAP and security regression suites"]
    I --> J{"All gates pass?"}
    J -- "No" --> K["Isolate incompatibility or rollback"]
    J -- "Yes" --> L["Canary / partner certification"]
    L --> M["Production rollout + monitor"]
~~~

Not every project requires this exact order; you may be constrained by the minimum JDK of the target Boot or vendor. The key point is that each step has its own baseline, dependency diff, and test results so you can pinpoint which change caused a regression.

### 8.2. Capture Baseline Before Making Changes

Record:

- JDK vendor/version, JVM args, and relevant security properties.
- Boot/Framework/Spring-WS/WSS4J/Santuario resolved versions.
- SOAP WSDL/XSD artifacts and hashes.
- JAXB generated source/API snapshot.
- Test fixtures for SOAP 1.1/1.2, WS-Addressing, UsernameToken, X.509, signature/encryption, and MTOM.
- TLS trust/key material **by metadata/fingerprint only**; never copy private keys into reports.
- Throughput, p95/p99, heap/RSS/GC, and fault distribution.
- Current partner/client versions and integration sign-off.

A baseline helps distinguish migration regressions from pre-existing behavior.

### 8.3. Upgrade Dependencies in Related Groups

Upgrade the platform group (JDK + Boot/Framework) first; then align Spring-WS and the message factory; then JAXB/SAAJ/Axiom; finally WSS4J/Santuario/crypto providers if not forced together by the BOM. If the Boot BOM upgrades all transitives at once, use dependency diffs and test gates to isolate changes; do not try to force every artifact back to an old version against the platform.

Keep each commit/PR focused on one clear goal: toolchain, namespace migration, provider replacement, WSS4J policy adjustment, or application API cleanup.

## 9. Post-Migration Test Gates

### 9.1. Build and Runtime Gate

- Compile with the target JDK; verify source/generated classes contain no unintended references to old namespaces.
- Run unit tests and context startup on the exact target runtime JDK/container image.
- Verify classpath/linkage: no `NoSuchMethodError`, `NoClassDefFoundError`, or `ClassCastException` from duplicate classloader types.
- Verify dependency convergence/exclusions and provider discovery.
- Run native/container packaging and a production-like startup command.

### 9.2. Contract and SOAP Interoperability Gate

| Test | What to Verify |
| --- | --- |
| WSDL/XSD publication | WSDL URL, imports/includes, QNames, and schema hashes remain stable |
| SOAP 1.1 | Envelope namespace, SOAPAction, headers, faults |
| SOAP 1.2 | Content-Type/action parameter, fault code/reason/detail |
| JAXB | Marshal/unmarshal old/new golden fixtures, nil/default/order |
| Spring-WS endpoint | PayloadRoot mapping, interceptors, validation, resolvers |
| Spring-WS client | WebServiceTemplate, sender, timeout, faults, response extraction |
| WS-Addressing | Action/To/MessageID and routing |
| MTOM/SwA | Content-ID, DataHandler/attachments, streaming, and size limits |
| Partner clients | Generated Java/.NET clients from published WSDLs |

Do not just assert Java object equality; verify wire-level SOAP Envelopes, QNames, HTTP headers, and Fault behavior.

### 9.3. WS-Security and Certificate Gate

Test at least:

- Valid and invalid UsernameToken PasswordText/PasswordDigest.
- Timestamp expiry, clock skew, and replay detection.
- X.509 trusted/untrusted/expired certificates, rotation, and chain validation.
- Valid signature, tampered signature, unsigned Body/header, duplicate IDs, and wrapping attempts.
- Encryption/decryption, algorithm allowlist, and rejection of unsupported/weak algorithms.
- TLS server certificate, hostname, client certificate/mTLS, and truststore.
- Cross-version interop with WSS4J/partner stacks currently in production.

Negative security tests are just as important as the happy path: invalid messages must be rejected before any business side effect occurs.

### 9.4. Performance and Observability Gate

Compare baseline vs. target with identical payload sizes, concurrency, and data fixtures:

- p50/p95/p99 latency, throughput, and timeout rate.
- Heap/RSS, allocation, GC pauses, and temporary attachment storage.
- Connection pool, in-flight requests, and thread utilization.
- SOAP Fault distribution and parser/security rejection categories.
- Log redaction/trace propagation unchanged; no new secrets/PII exposed.

Do not raise timeouts or heap just to mask a regression before identifying the bottleneck.

## 10. Canary Rollout, Partner Certification, and Rollback

### 10.1. Rollout by Traffic Cohort

1. Deploy to test/staging with production-like certificates, WSDLs, and partner fixtures.
2. Run smoke/interoperability tests with a representative group of partners/clients.
3. Send limited canary traffic, monitoring fault categories, TLS failures, latency, CPU/heap, and WSS4J validation outcomes.
4. Expand by partner or endpoint, with clear ownership and rollback triggers.
5. Maintain compatibility with old clients/contracts during the announced deprecation window.

### 10.2. Rollback Must Cover Both Binaries and Configuration

Rollback is not just swapping container images. You need to know whether the migration changed:

- Database/schema/config secrets or keystore/truststore formats.
- JAXB generated artifacts/WSDL publication.
- Security algorithms, certificate aliases, or key rotation state.
- Message factory behavior, attachment cache/storage, and temp directories.
- Contract response shape or endpoint routing.

If the migration changed the keystore format or rotated keys, rolling back to the old binary may fail to read the new keystore. Keep backups/compatible formats, dual trust during the migration window if policy allows, and a rehearsed rollback playbook.

### 10.3. Rollback Triggers

Define measurable thresholds upfront:

- Partner WS-Security failures exceeding the baseline threshold.
- Abnormal spike in TLS/mTLS handshake failures.
- Increase in SOAP Faults or HTTP 5xx per operation.
- p95/p99 latency, timeouts, or memory/GC exceeding budget.
- WSDL/client interop regression or contract validation failures.
- Security redaction/provider validation failures.

Rollback does not replace root-cause investigation; record the release ID, dependency manifest, partner cohort, and start time of the regression for analysis.

## 11. Anti-Patterns When Upgrading a SOAP Stack

| Anti-Pattern | Why It Is Dangerous | How to Handle It |
| --- | --- | --- |
| Picking the latest version of every dependency | Mixes release trains and transitive APIs | Use a verified BOM/matrix |
| Forcing a single Spring Framework module version | Causes binary mismatches | Stay on the same release line managed by the platform |
| Overriding Santuario for a CVE without checking WSS4J | Can break signature/encryption behavior | Choose a compatible fix from upstream guidance |
| Running only unit tests | Misses HTTP/SOAP/provider/partner behavior | Run SOAP integration + interop suite |
| Compiling on a new JDK but running untested on an old JDK | Runtime API/class-file mismatches | Test on the exact target runtime/container |
| Mixing javax and jakarta APIs | Two incompatible type systems | Pick one consistent runtime namespace |
| Regenerating JAXB and ignoring diffs | Alters QNames, adapters, enum/presence mapping | Pin XJC and review generated diffs |
| Disabling secure algorithm validation to let a partner pass | Lowers security globally | Scope policy migration and partner upgrade |
| Testing only valid signatures | Misses wrapping/duplicate IDs/tampering | Run negative security tests |
| Upgrading providers directly in production | Hard to isolate regressions | Staging, canary, rollback |
| Skipping WSDL fixture/schema hashes | Fails to catch contract drift | Pin published artifacts and wire tests |
| Changing multiple major components in one change | Cannot trace regression cause | Split migration into gated steps |

## 12. Decision Rules When the Matrix Is Incomplete

### 12.1. Go/No-Go

| Evidence Status | Decision |
| --- | --- |
| Clear official JDK/Boot/Framework/WS matrix; clean dependency graph; SOAP and security suites pass | May proceed to planned canary |
| Artifacts resolve but no compatibility evidence found | Not ready for production; create a spike/compatibility test or ask maintainer/vendor |
| Dependency overrides outside the BOM lack regression evidence | No-go for wide rollout |
| JAXB namespace/provider not yet aligned | No-go; resolve type/runtime alignment first |
| Partner security interop untested | Staging only; do not enable secured production traffic |
| Any negative security test or signature coverage failure | Absolute no-go until fixed |
| Performance over budget or rollback unrehearsed | Hold wide rollout |

### 12.2. Store Compatibility Evidence with the Release

Each upgrade should archive:

- Compatibility matrix with full versions and verification date.
- Links to release notes/system requirements for major components.
- Dependency tree/lockfile/SBOM of the runtime artifact.
- WSDL/XSD hashes and generated client versions.
- Test reports: contract, TLS, positive/negative WS-Security, partner interop, load.
- Exception/override rationale and approver.
- Canary metrics, rollback triggers, and rehearsal results.

This serves as the engineering record to reproduce the exact release; never put private keys, passwords, raw tokens, or production payloads into these artifacts.

## 13. Pre-Upgrade Checklist

### Compatibility

- Target JDK selected and minimum/maximum supported versions verified?
- Boot BOM, Framework, Spring-WS, and Servlet container form a supported combination?
- JAXB API/runtime/codegen use the same namespace and provider?
- SAAJ/Axiom provider identified with no duplicate implementations?
- WSS4J/Santuario/crypto provider use compatible dependency versions?
- No unproven dependency overrides?

### Migration

- Current dependency graph, runtime config, and baseline tests captured?
- Phased plan in place with owners assigned for potential regressions?
- Generated JAXB diffs and wire contract diffs reviewed?
- TLS/certificate/keystore migration rehearsed with rollback?
- Old/new WSDL clients and partner certification tests ready?

### Release

- Build/context startup passes on the target JDK/container?
- SOAP 1.1/1.2, faults, WS-Addressing, MTOM, and contract fixtures pass?
- Positive/negative WS-Security, X.509, timestamp/replay, and algorithm policy pass?
- Performance/heap/GC/latency within budget?
- Logs/traces remain redacted with no secrets leaked?
- Canary, alert thresholds, and binary/config/key rollback rehearsed?

## 14. Practice Exercises

**Exercise 1.** An application resolves a new Spring-WS version, but no release matrix confirms the Framework/Boot combination. Why is "Maven build passed" insufficient for upgrading production?

**Exercise 2.** The Boot BOM upgrades Spring Framework and JAXB transitive versions. List the artifacts that need to be checked beyond directly declared dependencies.

**Exercise 3.** A project has generated classes using `javax.xml.bind.annotation`, while the new runtime provides Jakarta JAXB. Can you fix this simply by adding both API JARs? Explain.

**Exercise 4.** After changing the JDK, HTTPS calls to a partner succeed, but the WS-Security signature is rejected. Separate the layers that need investigation.

**Exercise 5.** The dependency tree shows WSS4J and Santuario have been overridden. What evidence must be gathered before keeping those overrides?

**Exercise 6.** Why must JAXB generated output be tested against old SOAP fixtures instead of just asserting that the Java model compiles?

**Exercise 7.** Design a regression matrix for UsernameToken PasswordDigest, X.509 signature, XML encryption, and timestamp after upgrading WSS4J.

**Exercise 8.** A partner uses a legacy signature algorithm rejected by the new JDK security policy. Outline a safe handling process instead of weakening disabled algorithms JVM-wide.

**Exercise 9.** When should you keep the existing SAAJ/Axiom provider even when Spring-WS is upgraded? What compatibility evidence is required?

**Exercise 10.** Propose Maven/Gradle checks to find duplicate Spring modules, JAXB providers, and XML security versions.

**Exercise 11.** A migration changes the keystore format and aliases. Why might rolling back solely by redeploying the old image fail?

**Exercise 12.** Sequence a canary rollout for a SOAP server serving three Java/.NET partners with separate WS-Security certificates.

**Exercise 13.** Distinguish binary compatibility, source compatibility, wire compatibility, and operational compatibility using SOAP examples.

**Exercise 14.** A valid signature test passes, yet a tampered Body is also accepted by the endpoint. What must stop immediately, and which tests are missing?

**Exercise 15.** Create a compatibility matrix with columns Current, Target, Evidence, Owner, Gate, and Rollback trigger for a Spring-WS project you are familiar with.

### Core Answer Hints

- **1–2:** Upstream compatibility evidence and the resolved dependency diff are required, not just resolution/compilation.
- **3:** The two namespaces are distinct types; align generated sources, API, and runtime rather than mixing them arbitrarily.
- **4–5:** Check TLS/JDK and WSS4J/Santuario/XML Signature separately; overrides require upstream guidance, tests, and rationale.
- **6–7:** Generated model/QName/presence and WS-Security actions are wire behaviors requiring golden/interoperability fixtures.
- **8–9:** Security owner/vendor/partner must agree on a replacement algorithm; provider changes require dedicated matrix/tests.
- **10–12:** Dependency insight/tree, provider discovery, artifact rollback, and canary by partner cohort.
- **13–15:** Verify source/API, XML wire payload, runtime/provider/security, and operations independently; the matrix must tie evidence to gates.

## References

- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/) — system requirements, dependency management, build systems, and migration guides.
- [Spring Boot Supported Versions](https://spring.io/projects/spring-boot) — Boot release lines and support lifecycle.
- [Spring Framework Reference](https://docs.spring.io/spring-framework/reference/) — framework requirements, Jakarta baseline, and upgrade guidance.
- [Spring Web Services Reference 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — Spring-WS configuration, message factories, SOAP clients, endpoints, and WS-Security integration.
- [Apache WSS4J](https://ws.apache.org/wss4j/) — supported versions, configuration, and WS-Security actions.
- [Apache Santuario XML Security for Java](https://santuario.apache.org/javaindex.html) — XML Signature/Encryption implementation and release information.
- [Jakarta XML Binding](https://jakarta.ee/specifications/xml-binding/) — JAXB API/specification, providers, and generated binding model.
- [Jakarta SOAP with Attachments](https://jakarta.ee/specifications/soap-attachments/) — SAAJ API and release information.
- [Apache Axiom](https://ws.apache.org/axiom/) — SOAP/XML object model and streaming support.
- [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/) — dependency tree and dependency analysis.
- [Gradle Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html) — platforms, constraints, and dependency insight.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) — TLS protocol/certificate configuration.

**Key takeaway:** upgrading a SOAP stack is a change to a dependency graph, not a single version bump. Choose a supported release train, lock in the JDK and namespace, keep the Spring Boot BOM consistent, treat WSS4J/Santuario together, pin JAXB/providers, and verify with SOAP wire fixtures, partner clients, TLS, and negative security tests. Roll out only when evidence, metrics, and a rehearsed rollback are in place.
