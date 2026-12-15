# Probing Features and Capabilities Instead of Guessing from Release Names

## Goals and Context: API Evolution in Modern Java

As APIs evolve across Java releases, the critical operational question is **"does the running environment actually provide and permit this capability?"**. The answer cannot rely solely on labels like "Java 17," "Java 21," a library version, or a release name. The very same JDK release can be packaged with different module sets, use different security providers, carry different configuration flags, and interact with different external environments.

After this lesson, you will be able to:

1. Distinguish **compilation baseline**, **JVM release**, **modules in the runtime image**, **resolved modules**, **implementation/provider**, **supported vs. enabled configuration**, **application policy**, and **actual operation success**.
2. Probe capabilities with official APIs such as `ModuleFinder.ofSystem()`, `ModuleLayer.boot().findModule(...)`, `MessageDigest.getInstance(...)`, `SSLContext.getSupportedSSLParameters()`, and `ToolProvider.findFirst(...)`.
3. Distinguish `ENABLED`, `UNAVAILABLE`, `DISABLED_BY_POLICY`, and `FAILED`; design conditional fallbacks without silently altering communication or security contracts.
4. Write a standalone Java 17+ program and test suite covering both supported and unsupported paths; verify on a full JDK and a `jlink`-built image.

Modules and service providers belong to modern Java, introduced with the Java Platform Module System (JPMS) in Java 9. This lesson prioritizes APIs and practices still applicable to current JDKs; examples use a **Java 17 baseline** so code compiles cleanly and is straightforward to test.

## 1. What Can a "Version" Answer, and What Can It Not?

The JVM version records compatibility milestones at the language, class-file, and standard-API levels. For example, on Java 10 and newer:

```java
int runtimeFeature = Runtime.version().feature();
```

This is a **snippet**, not a standalone program. `Runtime.version()` existed in Java 9, but **the `feature()` method was introduced in Java 10**; if you need to run directly on Java 9, do not call `feature()` in code compiled against a Java 9 baseline.

All of the conclusions below are unfounded:

```java
// WRONG mental model examples: a release label is not a feature probe.
boolean sha3Ready = Runtime.version().feature() >= 9;
boolean httpClientReady = Runtime.version().feature() >= 11;
boolean tls13Negotiated = Runtime.version().feature() >= 11;
```

Why are they wrong?

- The `SHA3-256` algorithm name appeared in Java 9, yet it still requires an active security provider supplying its implementation.
- HTTP Client is a standard API since Java 11 in the `java.net.http` module; a custom runtime image may have excluded that module. Even a module present in the image is not guaranteed to be resolved in the module layer your application uses.
- TLS 1.3 may be supported by the provider yet disabled in endpoint configuration or fail to negotiate with the peer. The JVM release name does not prove a session negotiated TLS 1.3.

Also **do not compare release names as strings**:

```text
"9".compareTo("17") > 0  // true in lexicographical order, wrong in version-number order
```

Use `Runtime.version()`, vendor/build metadata, toolchain info, and manifests for **diagnostics**. Probe at the appropriate layer to determine **actual capability**.

## 2. Map of Support Layers

| Layer | Question Checked | Appropriate Tool/API | What Is Still Not Guaranteed? |
| --- | --- | --- | --- |
| Build/API | Can source use APIs within the committed Java baseline? | `javac --release 17`, CI compile/test. | Does not guarantee optional providers or modules exist on the target host. |
| JVM version | What is the running JVM's feature release? | `Runtime.version().feature()`, `java --version`. | Does not tell whether a specific feature is enabled or stripped from the image. |
| Runtime image | Is the system module packaged in the image? | `ModuleFinder.ofSystem().find(name)`, `java --list-modules`. | The module might not be resolved in the layer. |
| Module layer | Is the module found in the active layer? | `ModuleLayer.boot().findModule(name)` or custom layer. | Does not grant `exports/opens` access or prove the API works. |
| Class/method | Does the API signature exist at runtime? | `Class.forName`, `Class.getMethod` for dynamic compatibility. | Does not reveal dependencies, policy, permissions, or execution behavior. |
| Service/provider | Is there an implementation for the capability? | `getInstance(...)`, `ServiceLoader`, `ToolProvider.findFirst`. | The provider might be broken, disallowed by policy, or fail on execution. |
| Configuration | Is the feature supported by the implementation and enabled? | `SSLContext` supported/default params; config/feature flags. | Does not prove peer, network, certificates, or real workload success. |
| Operation | Does the concrete task succeed per contract? | Integration tests, exception handling, output verification. | Does not guarantee network, files, or credentials will not change afterward. |

A decision should return `ENABLED` only after verifying **the conditions relevant to the operation**:

```text
Business request
     |
Is the feature permitted by policy?
     | no -> DISABLED_BY_POLICY
     | yes
Is the required implementation/module/provider present?
     | no -> UNAVAILABLE
     | yes
Checked required config/executability?
     | no -> FAILED/UNAVAILABLE depending on cause
     | yes
Execute operation and verify result
     | success -> COMPLETED
     | failure -> FAILED (with cause)
```

Depending on the capability, checks can run at startup, before accepting a request class, or at execution time. You do not need to rerun every probe on every request when state is stable; conversely, never permanently cache startup probe results for things that depend on networks, files, credentials, or peers.

## 3. Modules Installed in an Image vs. Resolved Modules

Java 9 introduced JPMS, enabling applications to inspect which system modules actually exist in the runtime image:

```java
// Snippet: using java.lang.module.ModuleFinder.
boolean installed = ModuleFinder.ofSystem()
        .find("java.net.http").isPresent();

// Module in the boot layer:
boolean resolved = ModuleLayer.boot()
        .findModule("java.net.http").isPresent();
```

`ModuleFinder.ofSystem()` inspects **modules in the runtime image**, whereas `ModuleLayer.boot().findModule(...)` searches modules resolved in **the boot layer or a parent layer**. These are two different questions: a module can exist in the image yet remain unresolved.

Additional notes:

- Applications may define modules in a **custom `ModuleLayer`**. If a feature belongs to a plugin loaded into its own layer, inspect that layer rather than assuming the boot layer holds every module.
- Even when a module is present and resolved, `requires`, `exports`, and `opens` boundaries still apply. `findModule` does not grant reflection access or allow using unexported packages.
- For application modules on the module path, `ModuleFinder.ofSystem()` does not list every user-supplied module; it looks only at **system modules**. Use the corresponding module finder or layer for external modules.
- The `java.net.http` module was introduced in Java 11. A Java 17/21 runtime built with `jlink` can exclude it; running a higher release **does not guarantee** it is present.

To inspect the image on the actual deployment host:

```bash
java --version
java --list-modules
```

When using a custom image, invoke the `java` binary **inside that image** to avoid accidentally picking up another JDK from `PATH`. `--list-modules` output is packaging evidence, not an API or network test result.

## 4. Cryptographic Providers: Probe Algorithms Instead of Java Milestones

JCA provides a mechanism to look up implementations by algorithm name. Example:

```java
// Snippet; requires importing MessageDigest, NoSuchAlgorithmException, Optional.
Optional<MessageDigest> trySha3() {
    try {
        return Optional.of(MessageDigest.getInstance("SHA3-256"));
    } catch (NoSuchAlgorithmException noProvider) {
        return Optional.empty();
    }
}
```

`MessageDigest.getInstance("SHA3-256")` queries **registered security providers**, returning an actual implementation or throwing `NoSuchAlgorithmException`. This is far more accurate than `Runtime.version().feature() >= 9`. For diagnostics, you can inspect `digest.getProvider().getName()`. Avoid hardcoding provider names unless the contract specifically requires one.

Handling must follow the contract:

1. If an algorithm is **mandatory** for a data format or protocol, missing implementations must report **UNAVAILABLE** or fail startup. Never silently substitute `SHA-256` for `SHA3-256` merely because both produce 256 bits.
2. If a protocol **allows negotiation** among algorithms, choose from a policy-approved list and record the selected name in metadata.
3. Having a provider does not ensure operations succeed; test vectors and length/output checks on real data uncover misconfiguration or broken implementations.
4. Catch only `NoSuchAlgorithmException` to represent **provider lacks the algorithm**. Do not catch broad `Exception` or `Error` and label everything "unsupported"; class-linkage errors or broken providers are distinct failures.

Java release metadata remains useful in technical support logs, but never as a substitute for `getInstance` results.

## 5. TLS: Supported, Enabled, and Negotiated Are Three Different States

With JSSE:

```java
SSLContext ssl = SSLContext.getDefault();
String[] supported = ssl.getSupportedSSLParameters().getProtocols();
String[] enabledByDefault = ssl.getDefaultSSLParameters().getProtocols();
```

This is a **snippet**; import `javax.net.ssl.SSLContext` and handle exceptions appropriately.

- **Supported**: protocols the `SSLContext`'s provider implements; does not mean a protocol is recommended or allowed at an endpoint.
- **Default-enabled**: protocols enabled in the context's default configuration; individual sockets/engines may configure differently.
- **Actually enabled**: the configuration on an `SSLSocket` or `SSLEngine` right before the handshake.
- **Negotiated**: the actual protocol/cipher agreed upon **after a successful handshake** and policy-compliant peer verification.

Seeing `TLSv1.3` in supported protocols is **not enough** to claim a connection used TLS 1.3. Inspect the negotiated protocol/cipher, trust/certificates, endpoint identification, ALPN (if required by the protocol), remote peer, and security constraints.

Likewise, never downgrade to a policy-violating protocol just because the current environment appears "not to support" the newer option. If security configuration mandates a protocol, fail explicitly when it is unavailable.

## 6. Services and Optional Tools

A JVM running an application does not necessarily include the Java compiler. Java 9 introduced `ToolProvider`:

```java
boolean canCompileDynamically =
        java.util.spi.ToolProvider.findFirst("javac").isPresent();
```

A runtime image built from a module subset can omit `jdk.compiler`, even when the JVM shares the same release number as a full JDK. If dynamic compilation is optional, disable that capability cleanly when `javac` is absent. If dynamic compilation is mandatory, startup can fail with a clear message. `findFirst("javac")` only shows that the tool provider exists; it does not prove project compilation will succeed.

For project-defined plugins/providers, use `ServiceLoader` instead of guessing from JAR versions:

```java
// Illustrative snippet: ReportExporter is an app-defined SPI.
for (ReportExporter exporter :
        java.util.ServiceLoader.load(ReportExporter.class)) {
    if (exporter.supports("pdf")) {
        // Select only after checking config/policy and testing functionality.
    }
}
```

`ServiceLoader` discovers implementations via `provides ... with ...` module declarations or service descriptors depending on classpath/module path. A library claiming "supports PDF" on its website does not mean the provider is packaged and registered in this deployment. If a provider fails or throws `ServiceConfigurationError`, record it accurately as a provider error rather than assuming the feature is harmlessly absent.

## 7. APIs Newer Than Baseline: Limited Signature Probing

Suppose an application must run on **Java 17+** while wanting to use **virtual threads**, stabilized in Java 21. Source compiled with `javac --release 17` cannot directly call `Thread.ofVirtual()`, because that signature does not exist in Java 17.

You can query the **public signature** via reflection:

```java
// Method snippet using Java 17 or earlier APIs:
static boolean hasVirtualThreadBuilder() {
    try {
        Thread.class.getMethod("ofVirtual");
        return true;
    } catch (NoSuchMethodException absent) {
        return false;
    }
}
```

This only establishes that the method exists; it does not verify thread execution, resource permissions, or performance. To actually use it, there are three sound options:

- Raise the **baseline** to Java 21, call the API directly, and declare the deployment requirement.
- Isolate a Java 21 adapter into a separate artifact/source set, load the adapter only when the environment meets the contract, and test it on Java 21.
- Use reflection/`MethodHandles` behind a narrow compatibility boundary and thoroughly test both lookup and invocation branches; avoid making core business logic depend pervasively on reflection.

Compiling a class containing calls to a newer API under Java 21 and wrapping it in `if (version >= 21)` is **not enough** for an artifact to run on Java 17: class-file version, direct linkage, and module/API availability must all align. A class can fail to load before the `if` condition ever runs.

For **preview/incubator** features, their presence in a JDK release does not mean they are stable or enabled by default. Rely on official status and build/runtime flags for that exact release. Avoid treating preview features as compatibility guarantees across future releases.

## 8. Complete Java 17+ Program

The following program probes **multiple real capability layers** in one pass, without network access or third-party libraries. It uses the release version **solely to verify the baseline**, and separately checks modules, cryptographic providers, TLS supported/default protocol sets, the compiler tool, and application policy.

Save as **`CapabilityCheckDemo.java`**:

```java
import java.lang.module.ModuleFinder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Optional;
import java.util.Set;
import java.util.spi.ToolProvider;
import javax.net.ssl.SSLContext;

public final class CapabilityCheckDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static Optional<MessageDigest> availableDigest(String algorithm) {
        try {
            return Optional.of(MessageDigest.getInstance(algorithm));
        } catch (NoSuchAlgorithmException unavailable) {
            return Optional.empty();
        }
    }

    private static String decision(boolean supported, boolean permitted) {
        if (!permitted) return "DISABLED_BY_POLICY";
        return supported ? "ENABLED" : "UNAVAILABLE";
    }

    public static void main(String[] args) throws Exception {
        int feature = Runtime.version().feature();
        check(feature >= 17, "Requires Java 17+");
        System.out.println("PASS runtime version recorded as metadata");

        boolean installed = ModuleFinder.ofSystem()
                .find("java.net.http").isPresent();
        boolean resolved = ModuleLayer.boot()
                .findModule("java.net.http").isPresent();
        check(!resolved || installed, "Resolved system module must exist");
        System.out.println("PASS installed and resolved modules inspected");

        Optional<MessageDigest> sha3 = availableDigest("SHA3-256");
        if (sha3.isPresent()) {
            check(sha3.get().digest("abc".getBytes(StandardCharsets.UTF_8))
                    .length == 32, "Incorrect SHA3-256 length");
        }
        check(availableDigest("UNSUPPORTED-DIGEST-DEMO").isEmpty(),
                "Unknown digest must be unavailable");
        System.out.println("PASS JCA provider probed and absent path tested");

        SSLContext tls = SSLContext.getDefault();
        Set<String> supported = new HashSet<>(Arrays.asList(
                tls.getSupportedSSLParameters().getProtocols()));
        Set<String> enabledByDefault = new HashSet<>(Arrays.asList(
                tls.getDefaultSSLParameters().getProtocols()));
        check(supported.containsAll(enabledByDefault),
                "Defaults must be supported by provider");
        System.out.println("PASS TLS supported and default-enabled checked");

        boolean compilerTool = ToolProvider.findFirst("javac").isPresent();
        check(!compilerTool || ModuleFinder.ofSystem()
                .find("jdk.compiler").isPresent(),
                "javac provider requires its module in system image");
        System.out.println("PASS tooling availability probed");

        check("ENABLED".equals(decision(true, true)), "Enabled case");
        check("UNAVAILABLE".equals(decision(false, true)), "Unavailable case");
        check("DISABLED_BY_POLICY".equals(decision(true, false)),
                "Policy-denied case");
        System.out.println("PASS support and policy treated separately");
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 --release 17 CapabilityCheckDemo.java
java CapabilityCheckDemo
```

Stdout when run successfully on JDK 24 with JSSE:

```text
PASS runtime version recorded as metadata
PASS installed and resolved modules inspected
PASS JCA provider probed and absent path tested
PASS TLS supported and default-enabled checked
PASS tooling availability probed
PASS support and policy treated separately
ALL CHECKS PASSED
```

**Reading the results accurately:**

1. `PASS runtime version recorded as metadata` states only that the example runs on a Java 17 or higher baseline. Do not use it to infer algorithms, modules, or protocols.
2. `PASS installed and resolved modules inspected` verifies logical consistency between resolved system modules and modules present in the image. It does **not** claim `java.net.http` exists in every runtime.
3. `PASS JCA provider probed and absent path tested` verifies the supported path when `SHA3-256` has a provider and the negative branch for a nonexistent algorithm name. If SHA-3 is **mandatory**, business code must fail when `sha3.isEmpty()`.
4. `PASS TLS supported and default-enabled checked` verifies that the default-enabled set is a subset of the context's supported set. This is **not** a handshake test. The demo requires `SSLContext.getDefault()` to construct a context; if an environment lacks a JSSE provider, it must report a missing capability.
5. `PASS tooling availability probed` checks only the `javac` tool provider and consistency with the system module; it does not invoke the compiler.
6. The `decision(...)` assertions test **policy first, capability second**. A feature that has an implementation yet is forbidden by policy must evaluate to `DISABLED_BY_POLICY`, not `ENABLED`.

These PASS lines report **verification of the detection and handling logic**. They omit printing raw `installed`, `resolved`, `sha3.isPresent()`, or `compilerTool` booleans because those vary by runtime. In deployment diagnostics, log concrete values alongside the relevant provider, image, or operation.

## 9. Deciding Safe Fallbacks

A probe must not unilaterally change protocols. Categorize outcomes clearly:

| Status | Meaning | Action |
| --- | --- | --- |
| `ENABLED` | Implementation exists, policy allows it, and prerequisites are verified. | Proceed, while still handling runtime errors during the operation. |
| `UNAVAILABLE` | Required module, provider, method, or service is absent. | Report missing capability, disable optional feature, or fail startup if required. |
| `DISABLED_BY_POLICY` | Capability may exist, yet application/organization policy forbids it. | Do not try to activate it or fall back around the policy. |
| `FAILED` | Operation encountered an I/O, network, certificate, permission, initialization, or bug failure. | Report exact cause; retry/fail per contract. |

Examples:

- A service supports exporting reports as **CSV or JSON** and the JSON plugin is absent: offering CSV is fine if users/protocol accept it.
- A signing protocol specifies **SHA3-256**: if the provider is missing, **do not** silently fall back to SHA-256.
- TLS policy mandates TLS 1.3: if the endpoint cannot negotiate it, **do not** downgrade to a prohibited protocol.
- An optional live-build tool lacks `jdk.compiler`: you can disable the "Compile" action without disrupting data reading.
- Modules are complete, yet reading a file is denied: that is a permissions or resource error, not a sign that "the JDK release is unsupported."

If a feature is **mandatory and static** (such as a core module or required cryptographic provider), check it at startup or readiness. If a feature **depends on mutable external state** (network connections, file resources, tokens/permissions), handle failures at operation time and never treat a startup probe as a lifetime guarantee.

## 10. Both Build Baseline and Runtime Image Require Verification

### 10.1. `--release` Locks Down Source APIs

```bash
javac --release 17 CapabilityCheckDemo.java
```

`--release 17` instructs the compiler to compile against Java 17's language/standard APIs and matching class-file target. It prevents accidentally calling APIs introduced only in newer releases. Simply passing `-source 17 -target 17` on a newer JDK is not fully equivalent to `--release 17` if code can still reference APIs from the newer JDK.

However, `--release` **does not package** optional modules/providers, configure services, or guarantee everything in the target runtime image works. Thus, pipelines need both **compile tests and integration tests** on deployed artifacts/images.

### 10.2. `jlink` and Dependency Analysis

`jlink` builds an image from selected modules and their dependencies. Two images of the same Java feature release can contain different modules and providers. Inspect the actual production artifact:

```bash
# Sample commands: replace paths with your actual image and artifact.
path/to/runtime-image/bin/java --list-modules
jdeps --print-module-deps path/to/application.jar
```

`jdeps` performs **static** bytecode analysis: it may miss optional providers, reflection-loaded dependencies, `ServiceLoader` entries, config-driven class names, or native libraries. Pair it with tests on the real image. In particular, running `java --list-modules` from the build JDK is **not** equivalent to inspecting modules in the deployed runtime image.

For plugins in a custom `ModuleLayer`, inspect that layer's modules and services. For traditional classpath deployments, inspect the corresponding class loaders and library metadata; do not conflate every issue with system modules.

### 10.3. APIs Compiled Yet Missing at Runtime

Different cases produce different failures:

- `UnsupportedClassVersionError`: the runtime does not understand the class's bytecode version.
- `NoClassDefFoundError`, `ClassNotFoundException`: the class cannot be loaded or found along the active path.
- `NoSuchMethodError`: binary expected a method at link time, yet the runtime class lacks that method.
- `NoSuchAlgorithmException`: no provider supports the requested JCA algorithm name.
- `ServiceConfigurationError`: malformed service provider configuration or broken implementation.

Never collapse all of these into "Java is too old." Each error has a distinct cause and remedy. When using optional APIs newer than the baseline, avoid **direct linkage before the guard**; isolate newer implementations in conditionally loaded code or raise the baseline when requirements permit.

## 11. Recommended Test Matrix

| Scenario | Setup / Fixture | Assertion |
| --- | --- | --- |
| Proper baseline | `javac --release 17`, run on supported JDK | Compiles and runs; APIs exist in baseline. |
| Two different JDKs | JDK 17 and 21+, or two vendors | Logs distinct versions, yet capability logic never relies solely on version. |
| Optional module stripped | `jlink` runtime image without `java.net.http` | `ModuleFinder.ofSystem()` returns absent; corresponding feature disables/reports cleanly. |
| Module present but unresolved | Module in image yet outside boot graph | Installed true vs. resolved false; does not assume API loads cleanly. |
| Algorithm present | Provider supplies `SHA3-256` | `getInstance` works; digest matches test vector. |
| Algorithm missing | Fixture provider or name `UNSUPPORTED-DIGEST-DEMO` | Takes `UNAVAILABLE` branch without swallowing unexpected errors. |
| Feature disabled | Config `feature.enabled=false`, capability true | `DISABLED_BY_POLICY` takes precedence. |
| TLS supported but disabled | Supported includes TLSv1.3, enabled excludes it | Never claims a TLS 1.3 handshake succeeded. |
| Compiler tool absent | Image omits `jdk.compiler` | `ToolProvider.findFirst("javac")` is absent and handled per optional/required rule. |
| Optional API on older baseline | Java 17 without `Thread.ofVirtual()` | Reflection signature returns false; adapter is not direct-linked before guard. |
| Broken provider | Test provider throws initialization/config error | `FAILED` with cause, not mislabeled unsupported. |
| Network or credential changes | Integration test revokes permissions or drops peer | Operation reports accurate error with bounded recovery. |

Isolate decision logic for unit testing with synthetic inputs, such as `decision(supported, permitted)` in the demo. True integration tests validate `ModuleFinder`, JCA providers, JSSE, and module layouts. Running solely on a developer's full JDK does not prove missing-module or missing-provider paths in production are handled.

A small abstraction can help:

```java
// Architectural snippet; application-defined interface.
interface CapabilityProbe {
    boolean isModuleResolved(String name);
    boolean hasDigestProvider(String algorithm);
    boolean supportsTlsProtocol(String protocol);
}
```

For larger products, consider returning multi-state outcomes instead of bare `boolean` (`supported`, `disabled`, `unavailable`, `error` with cause); never report "unsupported" when the provider actually failed or policy forbade the feature.

## 12. Common Mistakes

| Mistake | Consequence | Alternative |
| --- | --- | --- |
| Using `version >= N` to conclude every API/provider exists. | Fails on custom images, different providers, or disabled config. | Probe the right layer and run functional tests. |
| Comparing version strings directly. | Wrong ordering for multi-digit numbers. | Use the version API as metadata, not as a capability probe. |
| Checking only `Class.forName`. | Class exists, yet dependencies, permissions, providers, or methods may be missing. | Verify signatures and run bounded operations. |
| Confusing module installed with resolved. | Assumes a module is in the graph when it is not. | Check both `ModuleFinder.ofSystem` and the right `ModuleLayer`. |
| Confusing TLS supported with negotiated. | Overstates connection security level. | Inspect endpoint config and post-handshake session state. |
| Concluding the JVM is "too old" because `javac` is missing. | Misdiagnoses custom runtimes. | Probe tool provider and module packaging. |
| Catching all exceptions and returning `false`. | Hides code bugs, policy blocks, certificates, I/O, or service errors. | Catch specific unsupported exceptions; surface all other failures clearly. |
| Silently swapping cryptographic algorithms or security protocols. | Violates contracts and can weaken security. | Fall back only when the contract permits. |
| Direct-linking newer APIs inside an older baseline artifact. | Compile/link/load fails before runtime guards execute. | Use adapters, narrowly scoped reflection, or raise the baseline. |
| Not testing the production image. | Modules, providers, and permissions differ from the build host. | Run CI against the actual deployed artifact/runtime image. |
| Probing once and assuming resources stay ready forever. | Fails to handle network, file, or credential state changes. | Handle failures at operation time. |

## 13. Self-Practice Questions

1. Two processes both report Java 21, yet only one has `java.net.http`. Explain the `jlink` mechanism that creates this difference and name two probes to run.
2. Why is "SHA3-256 was introduced in Java 9" insufficient to guarantee a custom provider/environment can compute it?
3. If `TLSv1.3` appears in supported protocols yet is absent from an `SSLEngine`'s enabled list, what should you conclude? What must be inspected after the handshake?
4. If business policy disables a feature while an implementation is available, is the state `UNAVAILABLE` or `DISABLED_BY_POLICY`? Why?
5. An app must run on Java 17 yet wants to use `Thread.ofVirtual()` on Java 21. Why does `--release 17` reject direct calls, and what approaches allow safe API evolution?
6. Run `CapabilityCheckDemo` across multiple runtimes: add logs for installed/resolved modules, digest providers, and tool providers. Why do the PASS lines in the example not mean "every capability is enabled"?
7. Why cannot `jdeps` completely find providers loaded via reflection or `ServiceLoader`? What verification step is required after packaging an image?

## Takeaways

- **Version is metadata/baseline; capability is a property of the runtime environment and actual operation.**
- Separately verify **modules in image**, **resolved modules**, **implementation/provider**, **supported vs. enabled**, **policy**, and **operation**.
- Use official APIs across JPMS, JCA, JSSE, `ServiceLoader`, and `ToolProvider`; avoid guessing from release or provider names.
- When a feature is missing, report the exact cause. Fallback is allowed only when **permitted by contract and policy**.
- Compile with the proper `--release`, test on real runtime images, and include negative tests.

### Applicable Standard Documentation

- [Java SE 21 — Runtime.Version](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.Version.html) — `feature()` and version information structure.
- [Java SE 21 — ModuleFinder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/module/ModuleFinder.html), [ModuleLayer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ModuleLayer.html) — system modules/images and module layers.
- [Java SE 21 — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html) — algorithms and JCA providers.
- [Java SE 21 — SSLContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html) — supported and default-enabled lists.
- [Java SE 21 — ToolProvider](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/spi/ToolProvider.html), [jdk.compiler](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/module-summary.html) — tool providers at runtime.
- [Java SE 21 — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html) — `Thread.ofVirtual()` since Java 21.
- [Java SE 21 — javac](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html), [jlink](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jlink.html) — `--release` and custom runtime images.
