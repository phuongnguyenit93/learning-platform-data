# API Verification — Packaging Required Resources, Service Providers, and Metadata (Java 11)

## 1. Why can a successfully compiled API still fail upon release?

A library can pass `javac` yet still fail when deployed as a `.jar` or custom runtime image: a public class is not `exports`-ed from its module; a `.properties`/template file is left behind; `ServiceLoader` cannot find the provider; `META-INF/services` files get overwritten when building a fat JAR; or module/version metadata differs from what was tested.

Therefore, **API verification** must inspect both the **static contract** and the **actual distribution artifact**:

- **API contract:** module name, exported packages, public interfaces/classes, method signatures, exception/behavioral contracts, and dependency modules.
- **Service Provider Interface (SPI):** a published interface, swappable implementations, provider registration mechanism, and how `ServiceLoader` discovers providers.
- **Resources:** default configs, templates, schemas, resource bundles, text, or binary files that the runtime must read from the artifact.
- **Metadata:** `module-info.class`, `META-INF/MANIFEST.MF`, service configuration files, versions, and packaging/distribution entries.
- **Runtime resolution:** which modules/providers are present in the layer and custom runtime; ability to read resources without wrong paths or encapsulation blocks.
- **Integration smoke test:** a consumer executing an API operation **from the exact released JAR**, not only test classes on the IDE classpath.

This lesson uses **Java 11** and the tools **`javac`, `jar`, `java`, `jdeps`, `jlink`**. JPMS and `ServiceLoader` APIs remain used in modern JDKs; obsolete Applet/Java Web Start guidance is avoided. `--release 11` verifies Java 11 source/platform APIs, yet **running on the target runtime is still required** if the product commits to supporting a specific JDK/vendor release.

**Learning outcome:** build and verify an application with three named modules, two resource files, and one service provider; distinguish classpath vs module path; run the app from JARs and from a `jlink` image; integrate appropriate checks into CI.

## 2. Checklist of components to preserve when packaging

| Component | Typical file/location | What to verify | Symptom if missing |
| --- | --- | --- | --- |
| API interface/class | `com/example/contract/FormatService.class` | Correct signature, modifiers, package | `ClassNotFoundException`, compile/link error |
| Explicit module descriptor | `module-info.class` at **modular JAR root** | `requires`, `exports`, `uses`, `provides` | Incorrect graph/module visibility |
| Module dependencies | `requires com.example.contract` | Matching module present at runtime | `Module not found` |
| Internal resource | `META-INF/demo/prefix.txt` | Exact path and content present | `getResourceAsStream` returns null |
| Metadata resource | `META-INF/demo/api.properties` | Version key and encoding | Missing metadata at startup |
| Provider declaration on module path | `provides Service with Implementation` | Present in `module-info.class` | `ServiceLoader` does not see provider |
| Provider descriptor on classpath | `META-INF/services/<service-FQCN>` | UTF-8 file, exact class names | Provider not registered |
| JAR manifest | `META-INF/MANIFEST.MF` | Main-Class/version/Automatic-Module-Name if used | Missing entry point or metadata |
| Resource bundles/schemas | `*.properties`, `*.json`/`*.xml` | Parser, charset, locale, path | Runtime fails only for one locale/feature |
| License/notice if required | `LICENSE`, `NOTICE`, `META-INF/*` | Per distribution policy | Release compliance violation |
| Optional native libraries | `.so`, `.dll`, `.dylib` | Matching OS/ABI/arch | `UnsatisfiedLinkError` |

Not every API needs all these files. **Avoid adding service descriptors or metadata "just to complete a list"** if the library does not provide an SPI or distribute in that model. The goal is an artifact containing **exactly and sufficiently what the runtime genuinely requires**.

Three verification tiers must be separated:

1. Having files in the **source tree** is not enough.
2. Having `.class` files in **compiled output** is not enough.
3. The **final JAR / linked image** must contain the files and execute properly just as consumers will use it.

In particular, `javac` does not automatically copy arbitrary `.properties`/`.txt` resources. Build tools can copy from `src/main/resources` or `assets`, yet only **opening the final JAR and running a test** confirms the full packaging chain.

## 3. Verifying APIs under JPMS: `public` does not replace `exports`

The Java Platform Module System (JPMS, Java 9+) adds module boundaries:

| Directive | Function | Example |
| --- | --- | --- |
| `requires M` | This module reads M | `requires com.example.contract;` |
| `requires transitive M` | Dependency propagates through readability graph | When API signatures expose types from M |
| `exports package` | Package becomes API for modules reading this module | `exports com.example.contract;` |
| `exports package to M` | Exports only to named modules | Friend API, not general public |
| `opens package` | Allows deep reflection/resource lookup under JPMS | Frameworks needing reflective access |
| `uses Service` | Module has code calling `ServiceLoader` for the service | `uses com.example.contract.FormatService;` |
| `provides Service with Impl` | Module registers an implementation of the service | `provides FormatService with PrefixFormatter;` |

Even an interface marked `public` can be **inaccessible from another module** if its containing package is not `exports`-ed. Conversely, `opens` is not a substitute for `exports` when consumers need to compile normal code calling the interface.

**Distinguish ABI from module visibility:** a consumer can be blocked from reading a class due to missing `exports` even when method signatures are completely right. Removing `exports` changes the **public API contract**, not merely runtime configuration.

**Distinguish service consumer/provider:** the consumer should `requires` the module containing the **service interface**, and also `uses` the interface. It **does not need a static dependency on the implementation module** if the goal is swappable plugins. The provider module is the one that `provides` the implementation. A provider can exist on disk yet **not be resolved into the module graph**, so you must also verify how the app runs or links an image.

## 4. Hands-on lab: API contract, provider, and consumer

Build an application with three modules:

```text
com.example.contract
  exports com.example.contract
  public interface FormatService
          ^
          |
com.example.impl
  requires com.example.contract
  provides FormatService with PrefixFormatter
  file META-INF/demo/prefix.txt
          ^
          |
com.example.app
  requires com.example.contract
  uses FormatService
  file META-INF/demo/api.properties
```

The service is `FormatService.format(String)`. The provider reads the prefix **inside its own JAR**; the app reads version metadata **inside the app JAR**. Success means all four output lines from the app appear accurately, confirming API visibility, SPI discovery, resource packaging, and runtime execution all work.

File structure:

```text
project/
├── src/
│   ├── com.example.contract/
│   │   ├── module-info.java
│   │   └── com/example/contract/FormatService.java
│   ├── com.example.impl/
│   │   ├── module-info.java
│   │   └── com/example/impl/PrefixFormatter.java
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/App.java
├── assets/
│   ├── impl/META-INF/demo/prefix.txt
│   └── app/META-INF/demo/api.properties
├── mods/      (created during compilation)
└── mlib/      (holds packaged JARs)
```

### 4.1. Contract module

**`src/com.example.contract/module-info.java`**

```java
module com.example.contract {
    exports com.example.contract;
}
```

**`src/com.example.contract/com/example/contract/FormatService.java`**

```java
package com.example.contract;

public interface FormatService {
    String format(String value);
}
```

Export only the **API package**. Adding/changing a method's parameter type can cause source/binary incompatibility for consumers; both the module descriptor and Java API signatures must be checked when bumping versions.

### 4.2. Provider module

**`src/com.example.impl/module-info.java`**

```java
module com.example.impl {
    requires com.example.contract;

    provides com.example.contract.FormatService
            with com.example.impl.PrefixFormatter;
}
```

**`src/com.example.impl/com/example/impl/PrefixFormatter.java`**

```java
package com.example.impl;

import com.example.contract.FormatService;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;

public final class PrefixFormatter implements FormatService {
    public PrefixFormatter() {}

    @Override
    public String format(String value) {
        try (InputStream in = PrefixFormatter.class.getResourceAsStream(
                "/META-INF/demo/prefix.txt")) {
            if (in == null) {
                throw new IllegalStateException("prefix resource missing");
            }

            String prefix = new String(
                    in.readAllBytes(), StandardCharsets.UTF_8).trim();
            return prefix + " " + value;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
```

**`assets/impl/META-INF/demo/prefix.txt`**

```text
Hello,
```

Four points to check:

1. `PrefixFormatter` is a public class implementing `FormatService` with a **public no-arg constructor**, convenient for `ServiceLoader`.
2. The `provides ... with ...` descriptor points to the exact class name. **Exporting the implementation package `com.example.impl` is not required** just for `ServiceLoader` in a named module to locate the provider.
3. The prefix is read via `getResourceAsStream`, not `Files.readString("src/...")`. In production, the `src` directory usually does not exist.
4. The resource is placed in `META-INF/demo`, not in a Java package subject to JPMS encapsulation. This is an intentional choice for the test, **not** a place to store secrets.

### 4.3. Consumer module

**`src/com.example.app/module-info.java`**

```java
module com.example.app {
    requires com.example.contract;
    uses com.example.contract.FormatService;
}
```

**`src/com.example.app/com/example/app/App.java`**

```java
package com.example.app;

import com.example.contract.FormatService;
import java.io.InputStream;
import java.util.Iterator;
import java.util.Properties;
import java.util.ServiceLoader;

public final class App {
    public static void main(String[] args) throws Exception {
        Properties p = new Properties();
        try (InputStream in = App.class.getResourceAsStream(
                "/META-INF/demo/api.properties")) {
            if (in == null) {
                throw new IllegalStateException("api metadata missing");
            }
            p.load(in);
        }

        String version = p.getProperty("api.version");
        if (!"1.0".equals(version)) {
            throw new IllegalStateException("bad API metadata");
        }
        System.out.println("api.version=" + version);

        Iterator<FormatService> it =
                ServiceLoader.load(FormatService.class).iterator();
        if (!it.hasNext()) {
            throw new IllegalStateException("provider not resolved");
        }

        FormatService service = it.next();
        if (it.hasNext()) {
            throw new IllegalStateException(
                    "expected exactly one provider");
        }

        System.out.println("provider=" + service.getClass().getName());
        System.out.println("message=" + service.format("Java 11"));
        System.out.println("verified=true");
    }
}
```

**`assets/app/META-INF/demo/api.properties`**

```properties
api.version=1.0
```

**Observations on the consumer:**

- `requires com.example.contract` ensures consumer code can access the API type.
- `uses com.example.contract.FormatService` declares SPI usage under JPMS.
- `ServiceLoader.load(...)` discovers providers lazily. Provider errors may surface while iterating `hasNext()/next()`, not only during `load()`.
- The demo intentionally requires **exactly one provider** for deterministic output. Real plugin systems may have multiple providers; discovery order must not be treated as a stable contract.
- `Properties.load(InputStream)` here reads ASCII. For Unicode values, check Java properties format rules and choose `Reader`/UTF-8 or proper escapes.
- There are clear failure assertions for missing metadata, unresolved provider, and missing provider resources. A test that only checks a provider class exists without calling `format(...)` will miss resource-omission bugs.

## 5. Compiling Java code with `--release 11`

Open a terminal in the `project` directory. On a POSIX shell:

```bash
mkdir -p mods mlib

javac --release 11 \
  --module-source-path src \
  -d mods \
  -m com.example.contract,com.example.impl,com.example.app
```

In Windows PowerShell, after creating the `mods` and `mlib` directories, the `javac` command can also be written on one line:

```powershell
javac --release 11 --module-source-path src -d mods -m com.example.contract,com.example.impl,com.example.app
```

Components:

- `--release 11` tells the compiler to use Java 11 public platform APIs and emit target 11 classfiles.
- `--module-source-path src` uses subdirectories named after **module names**, such as `src/com.example.impl`.
- `-d mods` outputs classes to `mods/com.example.*`.
- `-m` lists the modules to compile.

**Warning:** successful compilation only proves `.java` and `module-info.java` are valid. `javac` **does not automatically copy** `assets/.../prefix.txt` or `api.properties` into the output. The packaging step must explicitly specify which resources travel with each artifact.

**A good build needs clean conditions:** avoid stale `mods` retaining classes deleted from source in an earlier compile. In CI, create a fresh build directory per job or clean only the target build directory; never delete arbitrary filesystem paths.

## 6. Creating modular JARs containing both classes and resources

Create the three JARs (POSIX shell):

```bash
jar --create --file mlib/com.example.contract.jar \
  -C mods/com.example.contract .

jar --create --file mlib/com.example.impl.jar \
  -C mods/com.example.impl . \
  -C assets/impl META-INF/demo/prefix.txt

jar --create --file mlib/com.example.app.jar \
  -C mods/com.example.app . \
  -C assets/app META-INF/demo/api.properties
```

In PowerShell, write **each command on a single line**, without copying POSIX `\` line continuations:

```powershell
jar --create --file mlib/com.example.contract.jar -C mods/com.example.contract .
jar --create --file mlib/com.example.impl.jar -C mods/com.example.impl . -C assets/impl META-INF/demo/prefix.txt
jar --create --file mlib/com.example.app.jar -C mods/com.example.app . -C assets/app META-INF/demo/api.properties
```

**`-C DIR entry`** changes the base directory for the added entries. Inside the provider JAR, the final resource path must be **`META-INF/demo/prefix.txt`**, not `assets/impl/META-INF/demo/prefix.txt`. Likewise, `module-info.class` must sit at the root of the JAR, not inside `mods/com.example.impl/module-info.class` inside the artifact.

Because the source modules were compiled by `javac`, a JAR containing `module-info.class` becomes an **explicit modular JAR**. This is a Java 9+ mechanism still used in Java 11/17/21+.

### 6.1. Inspecting the contents of the JAR itself

```bash
jar --list --file mlib/com.example.contract.jar
jar --list --file mlib/com.example.impl.jar
jar --list --file mlib/com.example.app.jar
```

Entries that must be present:

| Artifact | Key entries |
| --- | --- |
| `com.example.contract.jar` | `module-info.class` and `com/example/contract/FormatService.class` |
| `com.example.impl.jar` | `module-info.class`, `com/example/impl/PrefixFormatter.class`, and `META-INF/demo/prefix.txt` |
| `com.example.app.jar` | `module-info.class`, `com/example/app/App.class`, and `META-INF/demo/api.properties` |

`jar` normally adds `META-INF/MANIFEST.MF`. Having a manifest does not compensate for a missing provider declaration in the module descriptor, and the manifest **does not automatically load resource files**.

Do not assert byte-for-byte ZIP entry ordering: ordering can vary by tool/build. Better checks verify **files exist, at exact paths, with expected sizes/contents/encodings**, and no secrets appear. A resource entry that exists with wrong content still causes runtime failure.

### 6.2. Why is a post-packaging smoke test needed?

A JAR can contain a resource while code requests the wrong path; a provider module can contain the class without `provides`; or the implementation can throw in its constructor. `jar --list` cannot prove any of these work. The test must reach **`service.format("Java 11")`** and check the return value.

This is why a unit test directly calling `new PrefixFormatter()` is insufficient: it **bypasses ServiceLoader discovery and module resolution**. Similarly, running from an IDE with source resource folders on the path can look fine while the release JAR is missing files.

## 7. Checking module descriptors and API exports

Use `jar --describe-module`:

```bash
jar --describe-module --file mlib/com.example.contract.jar
jar --describe-module --file mlib/com.example.impl.jar
jar --describe-module --file mlib/com.example.app.jar
```

For the provider module, key lines look like:

```text
requires com.example.contract
requires java.base mandated
provides com.example.contract.FormatService with com.example.impl.PrefixFormatter
contains com.example.impl
```

The tool may also print the file URL, module version, or other fields. **Do not hardcode an absolute build-machine path** into assertions.

Code review questions:

1. Does the contract module actually **`exports com.example.contract`**?
2. Does the provider module **`requires` the contract** and **`provides` the service** with the exact implementation class?
3. Does the app module **`requires` the contract** and **`uses` the service**?
4. Was an implementation package accidentally exported?
5. Do two modules define the same package or include an unwanted dependency?
6. Is there an unstable module name because a JAR was packaged as an **automatic module** instead of an explicit module?

**Module metadata is part of the API contract.** Changing from `exports com.example.contract` to omitting the export breaks consumers even without changing a single byte of `FormatService` source.

### 7.1. A module version label does not guarantee semantic compatibility

You can record a module version when creating the JAR:

```bash
jar --create --file mlib/com.example.contract.jar \
  --module-version 1.0 \
  -C mods/com.example.contract .
```

This is an **alternative** to the earlier contract JAR creation command, not a mandatory step to re-run on the same file. `--module-version 1.0` records module version metadata; it **does not** automatically guarantee API/ABI compatibility, nor does it replace a Maven/Gradle dependency resolver.

If `FormatService.format(String)` is changed to `format(Object)`, old consumers can hit compile/link errors even if metadata still says `1.0`. Run API diff/binary compatibility checks and execute old consumers against the new artifact.

### 7.2. Manifest differs from module descriptor

`META-INF/MANIFEST.MF` can hold `Main-Class`, `Implementation-Version`, `Automatic-Module-Name`, `Multi-Release`, and other build-specific entries.

- `Main-Class` suits executable JARs run with `java -jar`. The demo runs via `java -m module/main`, so `Main-Class` is unnecessary.
- `Implementation-Version` aids release traceability, not JPMS enforcement.
- `Automatic-Module-Name` gives a stable module name to a JAR **without `module-info.class`** when used as an automatic module. It does not override an explicit module's name.
- `Multi-Release: true` is appropriate only when genuinely packaging a multi-release JAR with a properly structured `META-INF/versions/N`. Never add it just to "have metadata".
- Metadata must never contain passwords, tokens, connection strings, or sensitive internal paths.

## 8. Running the app from real JARs and verifying the provider

After creating the three JARs:

```bash
java --module-path mlib \
  --add-modules com.example.impl \
  --module com.example.app/com.example.app.App
```

In PowerShell:

```powershell
java --module-path mlib --add-modules com.example.impl --module com.example.app/com.example.app.App
```

**Deterministic output with complete artifacts:**

```text
api.version=1.0
provider=com.example.impl.PrefixFormatter
message=Hello, Java 11
verified=true
```

Actually verified using `javac --release 11` and running the trio of modular JARs on modern OpenJDK. Values are deterministic because the demo requires exactly one provider, fixed resources, and prints no timestamps or temporary paths.

**Why `--add-modules com.example.impl`?** It ensures the provider module is **resolved into the graph**, rather than merely sitting in a directory on disk. Under JPMS, a JAR residing on the module path is not necessarily included in an active module layer. Using an explicit provider root for the test makes the result clear and reproducible.

If the provider is missing, the app reports **`provider not resolved`**. If the provider is found yet its resource was omitted, the app reports **`prefix resource missing`**. These two messages belong to **two distinct layers of failure**; do not fix either by throwing on an arbitrary classpath.

### 8.1. When multiple providers exist

`ServiceLoader` can return multiple implementations; provider discovery order **is not a global priority contract**. Real applications should select based on ID, capability, policy-defined priority, or detect ambiguity. The demo code enforces exactly one provider **purely for test scope**; in plugin ecosystems, never assume the first implementation returned is "the right one".

### 8.2. ServiceConfigurationError is not the same as no provider

When a provider descriptor is malformed, a class cannot be loaded, a constructor is missing, or initialization throws, `ServiceLoader` can throw `ServiceConfigurationError` during iteration. Do not simply count 0 and log "no implementation found". Log the cause/phase sufficiently **without leaking sensitive info**, and fail fast when the provider is a required dependency.

## 9. Distinguishing service registration on module path vs classpath

A foundational point in Java 11: **explicit named modules** and **classpath/unnamed modules** use different provider registration mechanisms.

### 9.1. Named modules: `uses`/`provides`

In the demo:

```java
// In the consumer's module-info.java:
uses com.example.contract.FormatService;

// In the provider's module-info.java:
provides com.example.contract.FormatService
        with com.example.impl.PrefixFormatter;
```

These are **directive excerpts**, valid only inside `module-info.java`. For named modules, adding a `META-INF/services` file is not required for `ServiceLoader` to find an implementation declared via `provides`. The provider package does not need `exports` solely for service registration.

### 9.2. Classpath: `META-INF/services/<FQCN>`

When deploying a provider as a JAR on the **classpath**, it sits in the unnamed module and must be declared via a service configuration file:

```text
META-INF/services/com.example.contract.FormatService
```

File contents — one provider FQCN per line:

```text
com.example.impl.PrefixFormatter
```

`ServiceLoader` rules on Java 11:

- Filename is the **fully qualified binary name of the service interface**, exact case.
- File is **UTF-8** encoded.
- May contain `#` comments and blank lines; each provider name must be valid.
- Implementation must be a loadable class with a valid instantiation mechanism. For traditional classpath providers, a public no-arg constructor is expected.
- With multiple dependencies containing service descriptors, fat/shaded JARs must **merge entries**, not overwrite one descriptor with another.
- Do not include nonexistent class names; failure occurs **when ServiceLoader iterates the provider**.
- Do not use a **simple class name** or module name as the filename; only the interface's FQCN is valid.

**When both deployment modes are needed**, a JAR can ship both an explicit `module-info.class` and the corresponding classpath service descriptor, provided you **test both module path and classpath**. In a named module, providers are advertised via `provides`; an unnamed-module service descriptor does not replace that directive. Avoid duplicate registrations and verify counts per deployment policy.

### 9.3. Quick comparison

| Environment | Provider registration | Consumer requires | Key check |
| --- | --- | --- | --- |
| Explicit named modules | `module-info: provides ... with ...` | `requires` + `uses` | Provider module resolved |
| Classpath/unnamed modules | `META-INF/services/<service-FQCN>` | API interface visible on classpath | UTF-8 descriptor, classload/no-arg ctor |
| Mixed deployment | Each part follows its own mechanism | Appropriate classloader/layer | No lost or duplicate providers |
| Custom `jlink` image | Named module providers in image | Complete graph | Run `image/bin/java` |
| Plugin-defined `ModuleLayer` | Layer's named modules/services | ServiceLoader uses the right layer | Real discovery and instantiation |

**Do not equate** "implementation implements interface" with "provider discovered by `ServiceLoader`". `ServiceLoader` does not automatically scan all `.class` files to infer providers.

## 10. Resource lookup and JPMS encapsulation

### 10.1. Absolute vs relative resource path

Executed code:

```java
try (InputStream in = PrefixFormatter.class.getResourceAsStream(
        "/META-INF/demo/prefix.txt")) {
    if (in == null) {
        throw new IllegalStateException("prefix resource missing");
    }
    // Read resource inside PrefixFormatter's module.
}
```

- A leading `/` indicates an **absolute resource name**.
- Without a leading `/`, `Class.getResourceAsStream` resolves the name **relative to the class's package**.
- Having a resource on the filesystem at build time does not ensure it is at the right path inside the JAR.
- Do not read packaged files via `Paths.get("src/...")`; the source tree usually does not exist on servers or inside `jlink` images.
- Close `InputStream` with try-with-resources. For UTF-8 text, specify `StandardCharsets.UTF_8`.

### 10.2. Resource encapsulation in named modules

Under JPMS, non-`.class` resources can be **encapsulated** if placed inside a module package not `opens`-ed to the accessing module. Therefore:

- `Class.getResourceAsStream`, `Module.getResourceAsStream`, and `ClassLoader.getResourceAsStream` can have different access rules depending on caller/module.
- Do not infer from `jar --list` showing `com/example/impl/config.properties` that any arbitrary module can read that file.
- If a resource is a **private implementation detail**, have its owning module read it internally via the appropriate class/module API.
- If a resource is a **public API resource**, design a clear path/access policy, consider `opens` only when truly needed, and test from a consumer module.
- Placing resources in `META-INF/demo` avoids belonging to a Java module package and simplifies the demo, yet **does not make the data inside secret/secure**.

**Do not add blanket `opens ...` solely to fix resource lookup.** It widens the reflective access surface. Analyze path, caller, ownership, and actual requirements first.

### 10.3. Properties and encoding

In the demo, `api.version=1.0` is ASCII, so `Properties.load(InputStream)` reads it accurately. If a resource is UTF-8 text containing Vietnamese without traditional escapes, use an appropriate `Reader`:

```java
try (java.io.Reader reader = new java.io.InputStreamReader(
        in, java.nio.charset.StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

This is an **excerpt**, requiring valid `InputStream in` and `Properties properties` variables. Do not assume `Properties.load(InputStream)` and `load(Reader)` share identical encoding semantics.

### 10.4. Resource paths can also be part of the API contract

If external plugins or consumers are **documented** to read `/META-INF/demo/schema.json`, changing that path can be a runtime breaking change even when all Java method signatures stay intact. Conversely, a resource used solely inside a provider is an implementation detail, **with no obligation to preserve the path forever** externally.

An API spec should clearly state what is publicly supported: Java types, SPI names, resource names, metadata keys, supported versions, and error behavior.

## 11. Verifying with `jdeps`, `javap`, and module validation

### 11.1. `jdeps` for static dependencies

```bash
jdeps --module-path mlib --check com.example.app
```

The tool analyzes module/class dependencies. In the example, the app requires `com.example.contract` and `java.base`. Output may include "Module descriptor", "Suggested module descriptor", and "Transitive reduced graph"; **do not assert the exact full text**, as formatting varies across JDKs.

**`jdeps` does not verify:**

- That `prefix.txt` or `api.properties` exists.
- That the provider constructor runs cleanly.
- That `ServiceLoader` finds the implementation at runtime.
- Reflection or class names constructed dynamically from `String`.
- Full API/ABI compatibility across two releases.

That is why it must pair with **artifact inspection + runtime smoke tests**.

### 11.2. `javap` to inspect public method signatures

```bash
javap --module-path mlib \
  --module com.example.contract \
  -public com.example.contract.FormatService
```

You should see the interface with method `String format(String)`. However, a single `javap` printout **does not compare against an older API version**, so it cannot alone certify binary compatibility. For externally released libraries, use baseline API/ABI diffs, compile older consumers when appropriate, and run integration tests.

### 11.3. Validate the module graph

```bash
java --module-path mlib --validate-modules
```

Helps detect certain module metadata/conflict problems, yet **does not attempt to load resources** or invoke API methods. A "valid" module graph can still lack a provider/module omitted by root selection; real operational testing is required.

## 12. Packaging a custom runtime with `jlink`

`jlink` builds a runtime image containing selected named modules and their transitive dependencies. Using the three packaged JARs:

```bash
jlink --module-path mlib \
  --add-modules com.example.app,com.example.impl \
  --output image
```

Run **Java inside the image** rather than the system JDK:

```bash
./image/bin/java -m com.example.app/com.example.app.App
```

On Windows:

```powershell
.\image\bin\java.exe -m com.example.app/com.example.app.App
```

**Output must match the module-path run:**

```text
api.version=1.0
provider=com.example.impl.PrefixFormatter
message=Hello, Java 11
verified=true
```

All `jlink` steps and execution from the actual image were verified with Java 11-targeted code on modern OpenJDK. **Running inside the image is a separate check**, because the image might omit a module, resource, or runtime facility present in a developer's full JDK.

### 12.1. Is `--bind-services` necessary?

Java 11 `jlink --bind-services` links **service provider modules** and dependencies via service binding:

```bash
jlink --module-path mlib \
  --add-modules com.example.app \
  --bind-services \
  --output image-with-services
```

This is a **variant to test**, not mandatory for the demo. It can pull in more JDK provider modules than expected, enlarging the image. For an app wanting exactly one provider, `--add-modules com.example.app,com.example.impl` as in the demo expresses an explicit choice.

When using `--bind-services`, measure image size, list modules, and test the exact provider count. Do not assume a provider is inside the image merely because its module JAR sat on the build machine.

### 12.2. Image QA steps

- Run `image/bin/java --list-modules` to verify contract, app, impl, and required JDK modules.
- Run `image/bin/java -m ...` to confirm output and resources.
- Verify the image was built with the **exact JDK vendor/version/architecture** intended for deployment.
- Do not assume a minimal image includes `javac`, `jar`, or `jdeps` — they may not be linked in.
- Rebuild and redeploy the image upon **JDK security updates**; updating the host's full JDK does not update previously packaged images.

## 13. Other metadata to consider in real libraries

### 13.1. `Automatic-Module-Name`

A JAR **without `module-info.class`** can become an automatic module when placed on the module path. When a stable module name is needed before migrating to explicit JPMS, manifest `Automatic-Module-Name` can help. However:

- It does **not** replace `requires`/`exports`/`uses`/`provides` designed in an explicit module.
- Once `module-info.class` exists, the module name is declared in the descriptor.
- Automatic modules have broader read/export package behavior; do not equate them with explicit modules during API review.
- When migrating, test consumers/providers with the new module name and graph.

### 13.2. Multi-release JARs and `META-INF/versions`

Multi-release JARs allow shipping per-Java-version classes/resources when necessary. If used:

- Include `Multi-Release: true` in the manifest and entries under `META-INF/versions/N`.
- Root classes must run on the published baseline Java version.
- Version-specific classes and module metadata must be tested on each target runtime.
- Do not add a `/11` variant just because the course targets Java 11; the shared demo is sufficient.
- Use `jar --describe-module`/`jdeps` with the appropriate version flag and test on both Java 11 and newer JDKs.

### 13.3. Traceability and supply chain

Metadata for version, artifact checksum, build commit, license/notice, SBOM, or provenance may be required by your organization. That is a **release process** requirement, not an automatic requirement of `ServiceLoader`.

Always verify the artifact **downloaded from the release repository**, not only the local build directory. Keep dependency origins and versions explicit so running builds can be reproduced and patched when needed. Never store private keys, tokens, or credentials inside a JAR for deployment convenience.

## 14. Common failures and root-cause analysis

| Symptom | Possible cause | Check/fix |
| --- | --- | --- |
| `package ... is not visible` | Missing `exports` or `requires` | Compare `module-info.java`/`jar --describe-module` |
| `Module com.example.impl not found` | Provider JAR missing from module path/image | Check mlib, roots, module name |
| `provider not resolved` | Missing `provides` or provider unresolved | `module-info.class`, `--add-modules`, `ServiceLoader` |
| `ServiceConfigurationError` | Wrong descriptor/class/constructor or provider init failed | Check cause and SPI declaration |
| `prefix resource missing` | Resource omitted or wrong path in provider JAR | `jar --list` + `getResourceAsStream` |
| `api metadata missing` | App JAR missing properties | Inspect files inside app artifact |
| `NoSuchMethodError` | Runtime binary API differs from compile time | API diff, dependency graph, consumer test |
| `ClassNotFoundException` | Class/JAR missing or wrong classloader | Check artifact and classpath/module path |
| `InaccessibleObjectException` | Deep reflection blocked by JPMS | Inspect `opens`/framework contract, avoid blanket opens |
| Multiple providers | Duplicated service descriptors or multiple modules | Enforce explicit provider selection policy |
| Runs in IDE, fails from JAR | IDE includes `src`/test resources on path | Run artifact in a clean build |
| Fat JAR keeps only one SPI | `META-INF/services/*` overwritten | Configure descriptor merging |
| `jlink` run fails on provider | Image omits provider or resource | `--add-modules`/`--bind-services` and smoke test |
| `jar -tf` shows file, code misses it | Wrong resource name/caller/module encapsulation | Check `Class.getResourceAsStream` rules |
| `java -jar` differs from `java -m` | Different entry point/module graph | Define the exact deployment mode |
| Resource bundle wrong locale/encoding | File not copied or parser/charset mismatch | Test each locale with real artifact |

### Do not cure every error with `--add-opens`

`--add-opens` can work around certain deep-reflection restrictions, yet it **does not** create missing resources, fix missing provider declarations, and widens the access surface. For missing `prefix.txt`, fix the **packaging path**; for a missing provider, fix the **service/module graph**.

### A discovered provider can still fail at runtime

`ServiceLoader` returning `PrefixFormatter` only verifies part of the flow. If the provider calls `format(...)` and `prefix.txt` is missing, failure still occurs. Therefore, smoke tests must **execute real operations with safe fixtures**, not stop at counting providers.

## 15. Integrating into CI/CD: static checks then dynamic checks

An API artifact verification pipeline should include gates:

| Gate | Checks | Does not replace |
| --- | --- | --- |
| Compile | `javac --release 11`, module compilation | Resource packaging |
| JAR inventory | `jar --list`, assert file paths | Loading/parsing resources |
| Module metadata | `jar --describe-module` | Provider runtime instantiation |
| Static dependencies | `jdeps --check`, `--validate-modules` | Reflection/service/resource checks |
| API compatibility | Public API snapshot/diff and consumer tests | Module graph if not tested separately |
| Service discovery | `ServiceLoader` finds expected providers | Provider operation/resource correctness |
| Resource smoke | Provider/app opens file from JAR, validates content | Data/security review |
| Custom runtime | `jlink` + running `image/bin/java` | Image update policy |
| Release security | Credential scanning, license/SBOM, checksums | Semantic compatibility |

Illustrative POSIX workflow:

```bash
# Assumes src/ and assets/ files created per section 4.
mkdir -p mods mlib

# Compile API contract + provider + consumer.
javac --release 11 --module-source-path src -d mods \
  -m com.example.contract,com.example.impl,com.example.app

# Package per section 6, including resource files.
jar --create --file mlib/com.example.contract.jar \
  -C mods/com.example.contract .
jar --create --file mlib/com.example.impl.jar \
  -C mods/com.example.impl . -C assets/impl META-INF/demo/prefix.txt
jar --create --file mlib/com.example.app.jar \
  -C mods/com.example.app . -C assets/app META-INF/demo/api.properties

# Static metadata/dependency checks.
jar --list --file mlib/com.example.impl.jar
jar --describe-module --file mlib/com.example.impl.jar
jdeps --module-path mlib --check com.example.app

# Run consumer from release JARs.
java --module-path mlib --add-modules com.example.impl \
  -m com.example.app/com.example.app.App

# Verify provider/resources after jlink as well.
jlink --module-path mlib \
  --add-modules com.example.app,com.example.impl --output image
./image/bin/java -m com.example.app/com.example.app.App
```

This is an **illustrative test sequence**, not a complete CI pipeline: in CI, create a **clean** build directory, check exit codes, assert presence/contents, verify stdout, and do not reuse an existing `image` output (`jlink` normally rejects an already-existing output path).

### 15.1. Do Maven/Gradle change the principles?

No. Even though Maven/Gradle automatically copy `src/main/resources`, QA must still check the **artifact after shading/minimization**:

- Optimizers may consider provider classes "unused" because they are loaded dynamically by `ServiceLoader`.
- Service descriptors in fat JARs must be **merged**; if overwritten, a provider disappears.
- Resource filters may alter encoding, paths, or metadata values.
- Compilation/module graph tests do not guarantee the final artifact works inside a custom image.
- If deploying via both classpath and JPMS, include integration tests for both paths.

### 15.2. API compatibility must consider existing consumers

Suppose an older library version exported `FormatService.format(String)`, and a new version changes it to `format(Object)`. `Implementation-Version` or `--module-version 1.0` metadata does not prevent runtime errors. A release process should preserve an API baseline, compare signatures, and **run real consumers** against the candidate release artifact.

Beyond method signatures, if the public API documents a fixed resource path or fixed service type name, changing them can also be a **behavioral/runtime breaking change** even when `javap` reports nothing.

## 16. Practice exercises with answers

**Exercise 1.** `FormatService` is a `public interface`, yet the app module reports the package is not visible. Where is the error?

**Answer:** The contract module needs `exports com.example.contract` and the app needs `requires com.example.contract`. `public` does not cross JPMS boundaries.

**Exercise 2.** The provider JAR contains `PrefixFormatter.class`, yet `ServiceLoader` returns empty when run on the module path. Are all requirements met?

**Answer:** No. A named provider module needs `provides FormatService with PrefixFormatter`; the module must be **resolved** in the graph/layer. Having only the implementation class is not enough.

**Exercise 3.** Is `exports com.example.impl` required for `ServiceLoader` to instantiate the provider from a named module?

**Answer:** No, given a valid service declaration and constructor/provider method. Exporting an implementation package can expose unnecessary API surface.

**Exercise 4.** The app runs in the IDE yet fails with `api metadata missing` when running the JAR. Where should you fix it?

**Answer:** Check that `META-INF/demo/api.properties` is actually inside the app JAR with the right path/encoding; do not look only at `src`.

**Exercise 5.** When the provider is present, why can `prefix resource missing` still occur?

**Answer:** `ServiceLoader` only proves the provider was discovered/instantiated. The implementation's own resource may still have been left out during packaging. Smoke tests must call `format(...)`.

**Exercise 6.** How must a classpath JAR register `FormatService`?

**Answer:** A UTF-8 file `META-INF/services/com.example.contract.FormatService` containing the provider FQCN `com.example.impl.PrefixFormatter`. In named modules, use `provides`.

**Exercise 7.** Why not use `jdeps --check` as the sole check?

**Answer:** `jdeps` analyzes static dependencies; it does not verify resources, provider constructor execution, or dynamic behavioral changes. Runtime tests are required.

**Exercise 8.** Is `jar --list` enough to conclude a resource file is readable?

**Answer:** No. Resource lookup path, module encapsulation, or content/encoding could still be wrong. Read it via the API from the real artifact.

**Exercise 9.** `jlink` builds successfully, yet running the app inside the image does not find the provider. What should you investigate?

**Answer:** Verify the provider module is in the image via `--add-modules` or service binding, check `provides`/`uses`, and run a smoke test from `image/bin/java`.

**Exercise 10.** When should `Automatic-Module-Name` be used?

**Answer:** For a JAR **without an explicit `module-info.class`** intended to serve as an automatic module with a stable name. It does not replace an explicit module's descriptor.

**Exercise 11.** Should `--bind-services` be configured for every custom image?

**Answer:** No. It can pull in extra providers/dependencies; if exactly one provider is needed, explicit roots are usually easier to control. Either way, test the actual output image.

**Exercise 12.** An API still declares `api.version=1.0` yet renamed a method. Does the metadata guarantee old consumers remain compatible?

**Answer:** No. Version metadata is for traceability; compare public API signatures and run old consumers against the new artifact.

**Exercise 13.** Should `META-INF/demo/prefix.txt` be treated as a public API contract?

**Answer:** Only if the developer **publishes** that other consumers may depend on that path/format. If used solely internally by the provider, it is an implementation detail.

**Exercise 14.** Should an API key be put into `api.properties` packaged inside the JAR?

**Answer:** No. Anyone holding the JAR can unpack and inspect it. Secrets belong in proper secret/configuration management systems per deployment policy.

## 17. Pre-release verification checklist

- [ ] Defined the **API contract**: module name, exported packages, public types, and method signatures?
- [ ] Compiled with `--release 11` and run on all committed supported runtimes?
- [ ] `module-info.class` at the **modular JAR root** with the right module name?
- [ ] Consumer has `requires`/`uses`, provider has `requires`/`provides` correspondingly?
- [ ] Provider implementation has a valid constructor/provider method and avoids unintentionally exporting internal packages?
- [ ] Provider module is **resolved**, not merely present as a JAR file on disk?
- [ ] Non-class resources are **copied at the exact paths** into the final artifact?
- [ ] `Properties`/text resources have defined charsets and schemas?
- [ ] `jar --list` and `jar --describe-module` verified expected entries/directives?
- [ ] For classpath, `META-INF/services/<service-FQCN>` is UTF-8 with valid provider class names?
- [ ] When building fat JARs, service descriptors were merged and resources were not stripped?
- [ ] `jdeps`/module validation ran, without **replacing runtime smoke tests**?
- [ ] Tests run from the **real JAR**, not reading resources/implementations from IDE test classpaths?
- [ ] Tests invoke `ServiceLoader` and **execute API methods**, not merely counting providers?
- [ ] When using `jlink`, tested **image/bin/java** with all providers/resources?
- [ ] Manifest/module version/Automatic-Module-Name used properly without contradictions?
- [ ] If using a Multi-Release JAR, tested the exact runtime versions and resource variants?
- [ ] No secrets, private keys, test credentials, or unauthorized data packaged?
- [ ] Release artifact has version/checksum and a process to rebuild images on JDK updates?
- [ ] CI checks API/binary compatibility and runs consumers against the final distribution?

## 18. Summary and references

**Remember:** a Java 11 API usable outside the source tree needs **complete classes + module visibility + resources + service registration + metadata + runtime graph**. Successful compilation is only the first condition; severe failures often appear only when running the released JAR or linked image.

The four lines of output:

```text
api.version=1.0
provider=com.example.impl.PrefixFormatter
message=Hello, Java 11
verified=true
```

simultaneously confirm that **app metadata loaded**, **`ServiceLoader` discovered the right provider**, **the provider read the prefix resource**, and **the API method worked**. This is a far more valuable smoke test than merely checking that a `.class` file exists in an archive.

**Applicable Oracle/OpenJDK sources and guides:**

- [Oracle Java SE 11 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/ServiceLoader.html): providers in named modules, `META-INF/services` on classpath, instantiation, and errors.
- [Oracle Java SE 11 — `Module`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Module.html): named modules and resource encapsulation.
- [Oracle Java SE 11 — `Class.getResourceAsStream`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html): resource lookup paths and module constraints.
- [Oracle Java SE 11 — `Properties`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Properties.html): `load(InputStream)`/`load(Reader)` and encoding.
- [Oracle Java SE 11 — `javac`](https://docs.oracle.com/en/java/javase/11/tools/javac.html): `--release` and module compilation.
- [Oracle Java SE 11 — `jar`](https://docs.oracle.com/en/java/javase/11/tools/jar.html): modular JARs, `-C`, `--list`, `--describe-module`, and module metadata.
- [Oracle Java SE 11 — `jdeps`](https://docs.oracle.com/en/java/javase/11/tools/jdeps.html): static dependencies/module graph.
- [Oracle Java SE 11 — `jlink`](https://docs.oracle.com/en/java/javase/11/tools/jlink.html): custom runtimes and `--bind-services`.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): JPMS foundation.
- [OpenJDK JEP 238 — Multi-Release JAR Files](https://openjdk.org/jeps/238): versioned classes/resources.
- [Dev.java — `jar`](https://dev.java/learn/jvm/core-tools/jar/): packaging JARs on modern JDKs.
- [Dev.java — `jlink`](https://dev.java/learn/jvm/core-tools/jlink/): service binding and custom images.
