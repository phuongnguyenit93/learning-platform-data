# Hands-On Practice: Multi-Provider Extension System Using ServiceLoader

## Lesson Objectives

In a Java application, you may want to add data-processing algorithms, encoders, configuration sources, notification senders, document converters, or payment strategies **without modifying the main application's source code**. A common approach is to define a **Service Provider Interface (SPI) contract**; independent components implement that contract; and the application discovers and selects implementations at runtime.

**`java.util.ServiceLoader`** is Java's standard SPI mechanism, introduced in Java 6 and still supported in Java 17 and Java SE 26. It takes a service type (typically an interface), locates **0, 1, or more providers** on the classpath or module path, and provides an API to iterate over them. The host never has to import implementation classes directly.

The hands-on exercise **"Multi-Provider Extension System Using ServiceLoader"** guides you through building a real system with:

- **One SPI JAR** containing only the `demo.spi.TextPlugin` interface.
- **One host JAR** depending solely on the SPI, using `ServiceLoader` to discover and select providers.
- **Two independent provider JARs**: `UppercasePlugin` converts text to uppercase and `BracketPlugin` wraps strings in square brackets.
- **Two provider configuration files** `META-INF/services/demo.spi.TextPlugin` packaged inside each provider JAR in UTF-8.
- **Three runtime scenarios**: zero providers, one provider, and two providers.
- **Deterministic selection** based on `id()` and `priority()`, independent of classpath/discovery order.
- **`ServiceLoader.stream()`**, `Provider.type()`, `Provider.get()`, **`reload()`**, and the limits of lazy loading and caching.
- **Two negative tests**: two providers sharing the same business ID, and a descriptor pointing to a nonexistent provider class.
- **A JPMS alternative** with `module-info.java`, `uses`/`provides`, tested separately.
- Lifecycle design, error isolation, plugin security, API compatibility, testing, and deployment checklists.

After this lesson, you will be able to explain how to extend a system simply by **adding or removing provider artifacts**, why the **SPI class identity must match** between host and providers, why **`reload()` does not automatically discover a new JAR invisible to the class loader**, and how to handle **`ServiceConfigurationError`** properly instead of silently ignoring broken configurations.

**Currency:** Source targets Java **17+** using `String.isBlank()`, `Stream.toList()`, `java.util.ServiceLoader`, standard classpath `META-INF/services`, and JPMS modules. Compilation and JAR packaging steps were executed on **OpenJDK 24.0.2 with `javac --release 17`**. Official Javadoc links reference **Java SE 17 and Java SE 26**. No obsolete legacy APIs are used in the design.

---

## 1. The Problem: Why Not Just `new` Every Provider?

Suppose a text-processing application supports two transformations:

~~~java
// ANTI-PATTERN: the host is tightly coupled to implementation classes.
TextPlugin upper = new UppercasePlugin();
TextPlugin brackets = new BracketPlugin();
~~~

Initially this looks simple. However, once a third provider, a partner plugin, or a per-tenant implementation is added, you typically have to:

1. Edit imports in the host.
2. Edit instantiation and selection logic.
3. Recompile and redeploy the host just to add an implementation.
4. Pull all provider dependencies into a single classpath/build.
5. Handle configuration, error, and ordering differences across providers directly.

A clean extension architecture keeps **dependencies pointing from implementations toward the contract**:

~~~text
                   Host Application
              knows only TextPlugin SPI
                         │
                         ▼
                   ServiceLoader
                         │
           ┌─────────────┴─────────────┐
           │                           │
           ▼                           ▼
   upper.jar provider          brackets.jar provider
   UppercasePlugin             BracketPlugin
   implements TextPlugin       implements TextPlugin
           │                           │
           └─────────────┬─────────────┘
                         ▼
                  Shared API: TextPlugin
~~~

**The host knows the interface; providers know the interface; the host does not need provider class names at compile time.** The system can add or remove JARs during **build/deployment and restart** without modifying host source code.

Distinguish clearly: **adding JARs before launch** is different from **hot-loading a new JAR into a running JVM**. `ServiceLoader` discovers providers within its class-loader/module environment, but it is **not a complete plugin hot-reload manager**.

---

## 2. Components of Java SPI

### 2.1. Service Type

A **service** is an interface or class serving as the shared contract. Example:

~~~java
package demo.spi;

public interface TextPlugin {
    String id();
    int priority();
    String apply(String input);
}
~~~

Contract rules:

- `id()` is a unique **logical** identifier for a plugin in the host's registry.
- `priority()` is an application-defined priority; for example, **lower numbers take precedence**.
- `apply(input)` produces the transformed text.

`ServiceLoader` has no built-in knowledge of `id` and `priority`: these are methods **we designed** to implement a selection policy.

### 2.2. Provider

A provider implements the service:

~~~java
package demo.providers.upper;

import demo.spi.TextPlugin;

public final class UppercasePlugin implements TextPlugin {
    public UppercasePlugin() {}

    public String id() { return "uppercase"; }
    public int priority() { return 10; }
    public String apply(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

For **classpath-based SPI**, a provider listed in `META-INF/services/...` must be a **public concrete class** implementing the service interface with a **public no-argument constructor** per the contract. `ServiceLoader` instantiates it when needed.

### 2.3. Provider Configuration File

For the service binary name `demo.spi.TextPlugin`, the resource path must be exact:

~~~text
META-INF/services/demo.spi.TextPlugin
~~~

Content in `upper.jar`:

~~~text
demo.providers.upper.UppercasePlugin
~~~

Content in `brackets.jar`:

~~~text
demo.providers.brackets.BracketPlugin
~~~

This is a **resource inside the JAR**, not Java source code and not a file path read directly by the host with `Files.readString`. `ServiceLoader` locates it through the class loader's resource lookup mechanism.

### 2.4. Host

The host calls:

~~~java
ServiceLoader<TextPlugin> loader =
        ServiceLoader.load(TextPlugin.class);
~~~

There is no `new UppercasePlugin()` or `new BracketPlugin()` anywhere in the host. It only invokes methods on `TextPlugin`.

### 2.5. Provider Count Is Dynamic

With the exact same host:

~~~text
Classpath: api.jar + host.jar
  → 0 providers

Classpath: api.jar + host.jar + brackets.jar
  → 1 provider

Classpath: api.jar + host.jar + upper.jar + brackets.jar
  → 2 providers
~~~

The application must behave validly in all three cases. **Never assume at least one provider exists**, unless deployment validation requires it and fails fast when missing.

---

## 3. Designing a Good SPI Before Writing Implementations

### 3.1. Smaller Interfaces Are Easier to Keep Compatible

Sample contract:

~~~java
public interface TextPlugin {
    String id();
    int priority();
    String apply(String input);
}
~~~

**Business definitions must be explicit:**

- Is `null` input allowed? This demo assumes non-null input.
- Is `id()` case-normalized? This demo compares verbatim without changing case.
- Does lower `priority()` win or higher? This demo favors lower numbers first.
- May `apply()` perform side effects, network calls, logging, or I/O? This demo is purely computational.
- Is an instance thread-safe? Never guess from the interface; specify it in the contract.
- Can multiple instances be created? This demo permits it.
- Should transformation errors throw exceptions or return error values? Define it explicitly.

An SPI with an ambiguous contract forces each plugin author to guess, causing friction when multiple authors contribute implementations.

### 3.2. Preserving Binary Compatibility

Providers may be compiled at a different time from the host. If you change:

~~~java
// Changing method signature: NO LONGER binary compatible.
String apply(String input, boolean strict);
~~~

while an older JAR still only defines `apply(String)`, the application can fail with linking/`AbstractMethodError` at invocation time. Never treat successful class loading of a provider as proof that all methods remain compatible.

Best practices:

1. Use semantic versioning for the SPI artifact.
2. Keep public method signatures stable whenever possible.
3. Test old provider JARs against new hosts.
4. Add `default` methods only when semantics are genuinely compatible; do not treat them as a guaranteed silver bullet.
5. When a breaking change is unavoidable, publish SPI v2 alongside a migration/adapter policy.
6. Never let a provider bundle its own incompatible copy of SPI classes.

### 3.3. Do Not Turn the SPI into the Entire Domain Model

A provider only needs the input/output contract of the capability it supplies. Avoid exposing database repositories, runtime internals, credentials, or user sessions unnecessarily. Larger surface areas increase coupling and security risk.

### 3.4. Factory SPI When Plugin Initialization Is Expensive

If a provider creates heavy connections, codecs, or engines, define the SPI as a **factory**:

~~~java
// ILLUSTRATIVE SNIPPET.
public interface EngineFactory {
    String id();
    Engine create(Config config);
}
~~~

`ServiceLoader` then instantiates the **factory provider**, while the application constructs engines only on demand. This defers resource allocation until actually needed and clarifies lifecycle ownership.

---

## 4. Hands-On Project Layout: Two Independent Provider JARs

Paths shown here are **relative paths inside the practice directory**, not part of any external repository.

~~~text
service-loader-demo/
├── src/
│   ├── api/
│   │   └── demo/spi/TextPlugin.java
│   ├── host/
│   │   └── demo/app/PluginHost.java
│   ├── upper/
│   │   └── demo/providers/upper/UppercasePlugin.java
│   └── brackets/
│       └── demo/providers/brackets/BracketPlugin.java
├── build/
│   ├── api/
│   ├── host/
│   ├── upper/
│   │   └── META-INF/services/demo.spi.TextPlugin
│   └── brackets/
│       └── META-INF/services/demo.spi.TextPlugin
├── api.jar
├── host.jar
├── upper.jar
└── brackets.jar
~~~

**At least four JARs** demonstrate true independence: API, host, and two implementations. The host compiles against **api.jar/build/api only**, never against provider sources or JARs.

Both provider JARs contain a descriptor with the exact same path `META-INF/services/demo.spi.TextPlugin`, but each file points to **its own plugin class**. `ServiceLoader` finds the resources across separate JARs through the class loader.

### 4.1. File `src/api/demo/spi/TextPlugin.java`

~~~java
package demo.spi;

public interface TextPlugin {
    String id();
    int priority();
    String apply(String input);
}
~~~

This is the entire SPI. It imports no implementation classes.

### 4.2. File `src/upper/demo/providers/upper/UppercasePlugin.java`

~~~java
package demo.providers.upper;

import java.util.Locale;
import demo.spi.TextPlugin;

public final class UppercasePlugin implements TextPlugin {
    public UppercasePlugin() {}

    public String id() {
        return "uppercase";
    }

    public int priority() {
        return 10;
    }

    public String apply(String input) {
        return input.toUpperCase(Locale.ROOT);
    }
}
~~~

**Explanation:**

- `id()` returns `"uppercase"`, the selection key for the provider.
- `priority()` returns 10, taking precedence over 20 under the demo policy.
- `Locale.ROOT` performs language-neutral uppercasing, avoiding dependence on the host's default locale.
- The public zero-arg constructor makes the class valid for **classpath provider loading**.
- No I/O initialization or secrets inside the constructor.

### 4.3. File `src/brackets/demo/providers/brackets/BracketPlugin.java`

~~~java
package demo.providers.brackets;

import demo.spi.TextPlugin;

public final class BracketPlugin implements TextPlugin {
    public BracketPlugin() {}

    public String id() {
        return "brackets";
    }

    public int priority() {
        return 20;
    }

    public String apply(String input) {
        return "[" + input + "]";
    }
}
~~~

This provider knows nothing about `UppercasePlugin`. It can be released, updated, or removed independently as long as it preserves the `TextPlugin` contract and valid classpath/module resolution.

### 4.4. Two Service Files in the Build Resource Trees

**First file:**

~~~text
build/upper/META-INF/services/demo.spi.TextPlugin
~~~

Exact contents:

~~~text
demo.providers.upper.UppercasePlugin
~~~

**Second file:**

~~~text
build/brackets/META-INF/services/demo.spi.TextPlugin
~~~

Exact contents:

~~~text
demo.providers.brackets.BracketPlugin
~~~

Put the **service binary name** in the filename and the **provider binary name** inside the file. Never put `.class`, `.java`, `new`, Maven coordinates, or `demo.spi.TextPlugin=...` in the file contents.

### 4.5. Filename, Encoding, and Whitespace

Per the Java SE 26 `ServiceLoader` Javadoc:

- Service descriptors must be **UTF-8** encoded.
- One provider class name per line.
- Blank lines and spaces/tabs surrounding names are ignored.
- `#` begins a comment; the remainder of the line is ignored.
- Duplicate entries for the **same class name** may be deduplicated during discovery.
- A file can list multiple provider class names; here each plugin JAR declares one class.

**Remember:** `ServiceLoader` deduplicates **identical provider class names** during discovery, yet **it cannot tell that two different classes both returning `id() = "uppercase"` are a duplicate business ID**. The host must reject semantic duplicates itself.

---

## 5. Host File: Discovery, Selection, Validation, and Reload

### 5.1. Complete `src/host/demo/app/PluginHost.java`

~~~java
package demo.app;

import demo.spi.TextPlugin;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.ServiceLoader;
import java.util.ServiceLoader.Provider;

public final class PluginHost {
    private PluginHost() {}

    public static void main(String[] args) {
        ServiceLoader<TextPlugin> loader = ServiceLoader.load(TextPlugin.class);
        List<Provider<TextPlugin>> descriptors = loader.stream()
                .sorted(Comparator.comparing(p -> p.type().getName()))
                .toList();
        System.out.println("discovered=" + descriptors.size());

        Map<String, TextPlugin> byId = new HashMap<>();
        for (Provider<TextPlugin> descriptor : descriptors) {
            TextPlugin plugin = descriptor.get();
            String id = plugin.id();
            if (id == null || id.isBlank()) {
                throw new IllegalStateException("Blank plugin id");
            }
            if (byId.putIfAbsent(id, plugin) != null) {
                throw new IllegalStateException("Duplicate plugin id: " + id);
            }
        }

        List<TextPlugin> ordered = new ArrayList<>(byId.values());
        ordered.sort(Comparator.comparingInt(TextPlugin::priority)
                .thenComparing(TextPlugin::id));
        for (TextPlugin plugin : ordered) {
            System.out.println("plugin=" + plugin.id() + "@"
                    + plugin.priority() + ":" + plugin.apply("java spi"));
        }

        TextPlugin selected = byId.get("uppercase");
        System.out.println("selectedUppercase="
                + (selected == null ? "NOT_FOUND" : selected.apply("java spi")));
        System.out.println("loadedIds="
                + String.join(",", ordered.stream().map(TextPlugin::id).toList()));

        loader.reload();
        System.out.println("afterReloadDescriptors=" + loader.stream().count());
    }
}
~~~

**This code is a runnable file**, not pseudocode. It imports only `demo.spi.TextPlugin` and JDK classes; it **does not import** `UppercasePlugin`, `BracketPlugin`, or any provider implementation package.

### 5.2. Host Execution Flow

~~~text
ServiceLoader.load(TextPlugin.class)
                 │
                 ▼
          stream() descriptors
                 │
                 ▼
         Sort by provider type
       (for stable printing/testing)
                 │
                 ▼
          descriptor.get()
        instantiate each provider
                 │
                 ▼
        Validate nonblank id()
                 │
                 ▼
        Duplicate ID? → fail fast
                 │
                 ▼
           Map ID → instance
                 │
                 ▼
        Sort priority asc, id asc
                 │
                 ▼
        Execute apply("java spi")
                 │
                 ▼
        Select id="uppercase"
                 │
                 ▼
        loader.reload() + recount
~~~

### 5.3. Why Separate `Provider.type()` and `Provider.get()`?

`ServiceLoader.stream()` returns **`Stream<ServiceLoader.Provider<TextPlugin>>`**. A `Provider` exposes:

- `type()`: returns the declared provider type, allowing inspection/filtering by class or annotation **before instantiation**.
- `get()`: instantiates or supplies a provider instance per the API contract.

The lines:

~~~java
List<Provider<TextPlugin>> descriptors = loader.stream()
        .sorted(Comparator.comparing(p -> p.type().getName()))
        .toList();
~~~

collect provider descriptors and sort them by class name. **They do not call `descriptor.get()`, so providers are not eagerly instantiated yet to run `apply`.** Class loading/introspection still carries cost and potential errors; "not instantiating" does not mean "not loading metadata/classes."

Inside the loop, `descriptor.get()` obtains each instance. If a constructor or provider factory fails, `ServiceConfigurationError` can be thrown.

### 5.4. Why Not Use Discovery Order to Pick a Provider?

Per the JDK specification, discovery order across multiple JARs, class loaders, and modules depends on lookup and module layers; there is no built-in priority rule you can rely on as business logic across deployments.

**Define your own policy.** The demo assigns:

~~~text
UppercasePlugin → priority=10, id=uppercase
BracketPlugin   → priority=20, id=brackets
~~~

After loading, the host sorts with:

~~~java
ordered.sort(Comparator.comparingInt(TextPlugin::priority)
        .thenComparing(TextPlugin::id));
~~~

This is a **business ordering** enforced by the host, not a `ServiceLoader` guarantee. When priorities tie, `id` breaks the tie. When two providers share the same `id`, the host throws rather than picking one arbitrarily.

### 5.5. Why Select a Provider by ID?

~~~java
TextPlugin selected = byId.get("uppercase");
System.out.println("selectedUppercase="
        + (selected == null ? "NOT_FOUND" : selected.apply("java spi")));
~~~

An application does not always want to execute every discovered provider. In practice, selection may depend on:

- Validated admin configuration.
- Format, encoding, region, or input type.
- Capabilities/methods advertised by the SPI.
- Documented priority and fallback policy.
- Tenant, license, or workload routing if permitted by policy.

**Never call `findFirst()` and assume it returns the "best" provider** without an established ordering contract.

### 5.6. Host Handling of Zero Providers

If no plugin JAR is present, `stream().toList()` is empty and the program still runs:

~~~text
discovered=0
selectedUppercase=NOT_FOUND
loadedIds=
afterReloadDescriptors=0
~~~

This is valid when plugins are optional. If the system requires at least one provider to serve traffic, **fail fast at startup** reporting the missing capability rather than failing later on live requests.

---

## 6. Compiling and Packaging JARs on Linux/macOS

In `service-loader-demo`, create the source files from Sections 4 and 5. These commands create output directories, compile independently, and package resources:

~~~bash
mkdir -p build/api build/host build/upper build/brackets
mkdir -p build/upper/META-INF/services
mkdir -p build/brackets/META-INF/services

# 1. Compile the SPI independently.
javac -encoding UTF-8 --release 17 \
      -d build/api src/api/demo/spi/TextPlugin.java

# 2. Compile the host needing ONLY the SPI, NOT providers.
javac -encoding UTF-8 --release 17 \
      -cp build/api -d build/host \
      src/host/demo/app/PluginHost.java

# 3. Compile each provider independently of the others.
javac -encoding UTF-8 --release 17 \
      -cp build/api -d build/upper \
      src/upper/demo/providers/upper/UppercasePlugin.java

javac -encoding UTF-8 --release 17 \
      -cp build/api -d build/brackets \
      src/brackets/demo/providers/brackets/BracketPlugin.java

# 4. Create UTF-8 service descriptor files.
printf '%s\n' 'demo.providers.upper.UppercasePlugin' \
      > build/upper/META-INF/services/demo.spi.TextPlugin

printf '%s\n' 'demo.providers.brackets.BracketPlugin' \
      > build/brackets/META-INF/services/demo.spi.TextPlugin

# 5. Package 4 independent JARs.
jar cf api.jar -C build/api .
jar cf host.jar -C build/host .
jar cf upper.jar -C build/upper .
jar cf brackets.jar -C build/brackets .

# 6. Verify resources are actually packaged inside the JARs.
jar tf upper.jar
jar tf brackets.jar
~~~

`jar tf` on each provider JAR must display:

~~~text
META-INF/services/demo.spi.TextPlugin
~~~

If the provider `.class` is inside the JAR but the resource file is missing, `ServiceLoader` **will find 0 providers** on the classpath, because Java does not scan all classes for implementations automatically.

### 6.1. Running All Three Variants on Linux/macOS

The classpath separator on Linux/macOS is `:`:

~~~bash
# 0 provider JARs:
java -cp "api.jar:host.jar" demo.app.PluginHost

# 1 provider:
java -cp "api.jar:host.jar:brackets.jar" demo.app.PluginHost

# 2 providers:
java -cp "api.jar:host.jar:upper.jar:brackets.jar" \
     demo.app.PluginHost
~~~

**The classpath alone determines which JARs are visible; no host source edits are required.** This is the core extensibility benefit provided by SPI/`ServiceLoader`.

---

## 7. Compiling and Running on Windows PowerShell

PowerShell 5.1 uses the same `javac`, `jar`, and `java` tools. The main differences are paths and the `;` classpath separator.

~~~powershell
New-Item -ItemType Directory -Force `
  build\api,build\host,build\upper,build\brackets | Out-Null

New-Item -ItemType Directory -Force `
  build\upper\META-INF\services,build\brackets\META-INF\services |
  Out-Null

javac -encoding UTF-8 --release 17 -d build\api `
  src\api\demo\spi\TextPlugin.java

javac -encoding UTF-8 --release 17 -cp build\api -d build\host `
  src\host\demo\app\PluginHost.java

javac -encoding UTF-8 --release 17 -cp build\api -d build\upper `
  src\upper\demo\providers\upper\UppercasePlugin.java

javac -encoding UTF-8 --release 17 -cp build\api -d build\brackets `
  src\brackets\demo\providers\brackets\BracketPlugin.java

# Use .NET to write UTF-8 without BOM, avoiding dependence on
# default encodings of certain PowerShell versions.
$enc = New-Object System.Text.UTF8Encoding($false)

[System.IO.File]::WriteAllText(
  "build\upper\META-INF\services\demo.spi.TextPlugin",
  "demo.providers.upper.UppercasePlugin" + [Environment]::NewLine,
  $enc)

[System.IO.File]::WriteAllText(
  "build\brackets\META-INF\services\demo.spi.TextPlugin",
  "demo.providers.brackets.BracketPlugin" + [Environment]::NewLine,
  $enc)

jar cf api.jar -C build\api .
jar cf host.jar -C build\host .
jar cf upper.jar -C build\upper .
jar cf brackets.jar -C build\brackets .

jar tf upper.jar
jar tf brackets.jar

java -cp "api.jar;host.jar" demo.app.PluginHost
java -cp "api.jar;host.jar;brackets.jar" demo.app.PluginHost
java -cp "api.jar;host.jar;upper.jar;brackets.jar" demo.app.PluginHost
~~~

This is PowerShell, not `cmd.exe`: the line-continuation backtick `` ` `` only works at the very end of a line with **no trailing spaces**. You can put `javac` commands on a single line if you prefer simpler syntax.

### 7.1. Checking JAR Structure Is Part of QA

A passing `javac` run does not mean the provider is properly packaged for deployment. **Verify the service descriptor is actually inside the final JAR** and that its class name matches the compiled class bytecode.

In Maven/Gradle, place the file at:

~~~text
src/main/resources/META-INF/services/demo.spi.TextPlugin
~~~

For an individual provider project, standard build tools package this resource into the JAR. When building a fat/shaded/uber JAR, you must **merge** `META-INF/services` files from all providers; never let the last provider overwrite earlier descriptors.

---

## 8. Verified Stdout: 0, 1, and 2 Providers

The outputs below are not estimates. The system was compiled and run in a temporary directory on **OpenJDK 24.0.2**, with each Java file compiled via `javac --release 17`, each provider packaged into its own JAR, and stdout matched line by line.

### 8.1. Zero Providers

Command:

~~~bash
java -cp "api.jar:host.jar" demo.app.PluginHost
~~~

On Windows, use `;` instead of `:`. Stdout:

~~~text
discovered=0
selectedUppercase=NOT_FOUND
loadedIds=
afterReloadDescriptors=0
~~~

**Explanation:** The interface and host JAR do not invent implementations. The host does not crash on an empty service collection; ID selection returns `NOT_FOUND`. `reload()` does not magically load a JAR absent from the classpath.

### 8.2. One Provider: brackets

Command:

~~~bash
java -cp "api.jar:host.jar:brackets.jar" demo.app.PluginHost
~~~

Stdout:

~~~text
discovered=1
plugin=brackets@20:[java spi]
selectedUppercase=NOT_FOUND
loadedIds=brackets
afterReloadDescriptors=1
~~~

**Explanation:** Only `BracketPlugin` is present. `id=uppercase` does not exist, so the host **does not substitute another provider** for a specific ID unless a fallback policy is configured.

### 8.3. Two Providers Simultaneously

Command:

~~~bash
java -cp "api.jar:host.jar:upper.jar:brackets.jar" demo.app.PluginHost
~~~

Stdout:

~~~text
discovered=2
plugin=uppercase@10:JAVA SPI
plugin=brackets@20:[java spi]
selectedUppercase=JAVA SPI
loadedIds=uppercase,brackets
afterReloadDescriptors=2
~~~

**Explanation:**

1. `ServiceLoader` finds both resource descriptors.
2. `Provider.get()` instantiates the implementations.
3. The host validates each `id` is non-blank and unique.
4. The host sorts **lowest priority first**: uppercase 10, brackets 20.
5. `apply("java spi")` on uppercase uses `Locale.ROOT` producing `"JAVA SPI"`.
6. Brackets wraps it into `"[java spi]"`.
7. Selecting ID `uppercase` invokes `UppercasePlugin`.
8. `reload()` clears `ServiceLoader`'s cache, then rediscovers **the same two descriptors on the classpath**.

### 8.4. A Key Property Demonstrated by These Results

**There is no `new UppercasePlugin()` anywhere in `PluginHost`, and the host compiled solely against `build/api`.** This proves decoupling via SPI rather than hardcoding provider lists.

To add a `MarkdownPlugin`, another team can build a separate JAR implementing the same SPI and descriptor. Deployment places that JAR on a compatible classpath or module path, and the host discovers it without editing imports.

---

## 9. Configuration Errors: Semantic Duplicates and ServiceConfigurationError

A multi-provider architecture needs **negative tests**, not only happy-path dual-plugin runs.

### 9.1. Two Classes Both Returning `id="uppercase"`

Add another provider class in the test project:

**File `src/duplicate/demo/providers/duplicate/DuplicateUppercasePlugin.java`:**

~~~java
package demo.providers.duplicate;

import demo.spi.TextPlugin;

public final class DuplicateUppercasePlugin implements TextPlugin {
    public DuplicateUppercasePlugin() {}

    public String id() { return "uppercase"; }
    public int priority() { return 30; }
    public String apply(String input) {
        return "duplicate:" + input;
    }
}
~~~

Descriptor in `build/duplicate/META-INF/services/demo.spi.TextPlugin`:

~~~text
demo.providers.duplicate.DuplicateUppercasePlugin
~~~

Compile:

~~~bash
mkdir -p build/duplicate/META-INF/services
javac -encoding UTF-8 --release 17 -cp build/api \
      -d build/duplicate \
      src/duplicate/demo/providers/duplicate/DuplicateUppercasePlugin.java

printf '%s\n' 'demo.providers.duplicate.DuplicateUppercasePlugin' \
      > build/duplicate/META-INF/services/demo.spi.TextPlugin

jar cf duplicate.jar -C build/duplicate .

java -cp "api.jar:host.jar:upper.jar:duplicate.jar" \
     demo.app.PluginHost
~~~

The Java command above **is expected to fail**. The host prints the discovery count, then `putIfAbsent` catches the semantic duplicate and throws:

~~~text
java.lang.IllegalStateException: Duplicate plugin id: uppercase
~~~

On OpenJDK 24.0.2, the negative test confirmed a **non-zero exit code** and a message containing `"Duplicate plugin id: uppercase"`. Do not pin exact stack traces since line numbers and launcher wrappers vary across environments.

**Important:** `ServiceLoader` deduplicates duplicate class names across descriptors. However, `UppercasePlugin` and `DuplicateUppercasePlugin` are **two different classes**; both are discovered and instantiated. Detecting duplicate `id()` values is a **business registry** concern known only to the host.

### 9.2. Descriptor Pointing to a Nonexistent Class

Create a broken JAR containing the resource:

~~~text
META-INF/services/demo.spi.TextPlugin
~~~

with contents:

~~~text
demo.providers.nonexistent.MissingPlugin
~~~

When this JAR is on the classpath and the class cannot be found/loaded, `ServiceLoader` can throw **`java.util.ServiceConfigurationError`** while discovering, iterating, or instantiating providers.

This is an **`Error`**, not a regular `Exception`. Therefore:

~~~java
// ILLUSTRATIVE SNIPPET.
try {
    for (TextPlugin plugin : ServiceLoader.load(TextPlugin.class)) {
        // ...
    }
} catch (java.util.ServiceConfigurationError error) {
    // Report plugin configuration failure and abort startup, or handle per policy.
}
~~~

**Never catch `Error` broadly and silently continue**, as that masks severe misconfigurations. Per the Javadoc, if a provider fails during iteration, the JVM may attempt to continue discovery, yet **recovery is not guaranteed**. Production systems should fail fast or validate/isolate plugin artifacts before loading them into the JVM.

The negative test with `bad.jar` confirmed a **non-zero exit code** and an error containing **`ServiceConfigurationError`**.

### 9.3. Other Causes of `ServiceConfigurationError`

- Malformed service descriptor file contents.
- Wrong package or binary class name for the provider.
- Provider implementation not visible to the class loader.
- Missing public no-argument constructor for a classpath provider.
- Abstract/non-public provider class, or does not implement the SPI.
- Constructor throws an exception.
- Linkage error, missing transitive dependency of the provider.
- Module `provides` points to a class/factory violating module rules.
- Service type inaccessible or named-module caller missing a `uses` directive.
- JAR shading dropped or overwrote service descriptors.

**Never collapse all those failures into "plugin not found"**: valid zero-provider setups differ fundamentally from broken provider configurations.

---

## 10. Lazy Loading, Caching, and Exact `reload()` Behavior

### 10.1. `ServiceLoader` Does Not Always Eagerly Create Every Provider

Per the Java SE 26 Javadoc, provider discovery and instantiation are **lazy/on-demand**. For example:

~~~java
ServiceLoader<TextPlugin> loader =
        ServiceLoader.load(TextPlugin.class);
~~~

This creates the loader object without necessarily instantiating all providers.

~~~java
for (TextPlugin plugin : loader) {
    // iterator() lazily discovers/instantiates
}
~~~

The first iterator locates classes and instantiates providers on demand. **`ServiceLoader` maintains a cache** of loaded providers; subsequent iterations reuse cached instances per the iterator contract.

### 10.2. `stream()` and Provider Descriptors

~~~java
ServiceLoader<TextPlugin> loader =
        ServiceLoader.load(TextPlugin.class);

var types = loader.stream()
        .map(ServiceLoader.Provider::type)
        .toList();
~~~

`Provider.type()` lets you inspect types/annotations before calling `Provider.get()`. Introduced in Java 9, this API remains supported.

**Distinction:** `stream()` is not a direct stream of `TextPlugin` instances; it is a stream of **Provider descriptors**. To obtain instances:

~~~java
var providers = loader.stream()
        .map(ServiceLoader.Provider::get)
        .toList();
~~~

In named modules using provider factory methods, `Provider.type()` can represent the **factory's return type** rather than the concrete implementation class; do not rely on `type()` always naming the concrete class.

### 10.3. Iterator Caching vs `Provider.get()` Assumptions

For `loader.iterator()`, the Javadoc describes caching loaded provider instances and reusing them across subsequent iterations.

For `loader.stream()`, the Javadoc describes caching discovered **provider metadata/descriptors**. Do not build lifecycle logic assuming `Provider.get()` always returns the exact same instance every time; if you need singletons, **materialize a registry and own instance lifecycles** explicitly.

For example, the host builds:

~~~java
Map<String,TextPlugin> byId = new HashMap<>();
~~~

and keeps one instance per ID throughout the run. A server application can promote this to an immutable registry after startup if providers are thread-safe or managed via factories/other policies.

### 10.4. What Does `reload()` Actually Do?

~~~java
loader.reload();
~~~

Per the Javadoc:

- **Clears `ServiceLoader`'s cache**.
- Subsequent `iterator()`/`stream()` calls **rediscover** within the currently visible class-loader/module environment.
- After `reload()`, previously created iterators/streams may fail fast with **`ConcurrentModificationException`**; discard them and obtain new ones.
- `reload()` **does not add new JAR files to the classpath**.
- `reload()` **does not replace already-loaded class definitions**, unload classes, or close provider resources.
- `reload()` is not an atomic swap of an active plugin registry.

In the demo, `afterReloadDescriptors` remains 0, 1, or 2 just like before, because the classpath did not change.

### 10.5. When Is `reload()` Useful in Real Plugin Systems?

If the host uses a **custom managed class loader** or a **`ModuleLayer`** whose visible providers change in a supported way, you may create a new `ServiceLoader` or reload its cache once the loader sees the updated providers.

With the **standard application classpath class loader**, however, copying a new JAR into a folder does not make the loader see it. Real dynamic installation requires designing:

- A new class loader with updated JAR URLs or a new module layer.
- Dependency and class-identity rules.
- Building and validating a new registry before publishing.
- Shifting in-flight requests to the new registry per policy.
- Closing old plugin resources and threads.
- Releasing old references and class loaders when unused.
- Running security and compatibility checks.

**Hot loading is a separate architectural design**, not a flag on `ServiceLoader`.

### 10.6. Thread Safety

`ServiceLoader` is **not thread-safe**. Never share a mutable `ServiceLoader` across request threads calling `iterator()`/`stream()`/`reload()` concurrently.

A safer pattern:

1. Discover providers at startup on one thread.
2. Validate IDs/capabilities.
3. Build an immutable map/list registry.
4. Inject the registry via constructor or atomic publication.
5. Swap registries only under a synchronized lifecycle.
6. Never call `reload()` while old iterators/streams remain in use.

If providers themselves are not thread-safe, restrict concurrency or instantiate per request via a factory; `ServiceLoader` does not make providers thread-safe.

---

## 11. Java 9+ Module System: `uses` and `provides`

Modern Java includes **JPMS (Java Platform Module System)**, enabling provider registration in **`module-info.java`** rather than relying exclusively on classpath resource files.

### 11.1. Service Module

~~~java
// module-info.java for module demo.api
module demo.api {
    exports demo.spi;
}
~~~

The service interface `demo.spi.TextPlugin` lives in `demo.api`. Modules compiling against it must `requires demo.api`.

### 11.2. Host Module

~~~java
// module-info.java for module demo.host
module demo.host {
    requires demo.api;
    uses demo.spi.TextPlugin;
}
~~~

**`uses` is mandatory for a named module calling `ServiceLoader`** on that service type. Without it, calling `ServiceLoader` from a named module can fail with `ServiceConfigurationError`.

**The host must not `requires demo.upper` or `requires demo.brackets`.** Direct dependency on provider modules defeats SPI decoupling.

### 11.3. Upper Provider Module

~~~java
// module-info.java for module demo.upper
module demo.upper {
    requires demo.api;
    provides demo.spi.TextPlugin
        with demo.providers.upper.UppercasePlugin;
}
~~~

The provider class is public, implements `TextPlugin`, and has a public no-arg constructor; the implementation package **does not need to be exported** for `ServiceLoader` to instantiate it via module service binding.

### 11.4. Brackets Provider Module

~~~java
// module-info.java for module demo.brackets
module demo.brackets {
    requires demo.api;
    provides demo.spi.TextPlugin
        with demo.providers.brackets.BracketPlugin;
}
~~~

`provides ... with ...` declares which provider implements the service. Multiple classes can follow `with` per module syntax. Here each module holds one provider to match the exercise.

### 11.5. Modular Compile/Run Commands

If adapting the classpath sources into a module-aware layout:

~~~text
modular-src/
├── demo.api/
│   ├── module-info.java
│   └── demo/spi/TextPlugin.java
├── demo.host/
│   ├── module-info.java
│   └── demo/app/PluginHost.java
├── demo.upper/
│   ├── module-info.java
│   └── demo/providers/upper/UppercasePlugin.java
└── demo.brackets/
    ├── module-info.java
    └── demo/providers/brackets/BracketPlugin.java
~~~

Build each module (placing the existing sources in the corresponding module tree):

~~~bash
mkdir -p mods/demo.api mods/demo.host mods/demo.upper mods/demo.brackets

javac -encoding UTF-8 --release 17 \
  -d mods/demo.api \
  modular-src/demo.api/module-info.java \
  modular-src/demo.api/demo/spi/TextPlugin.java

javac -encoding UTF-8 --release 17 --module-path mods \
  -d mods/demo.host \
  modular-src/demo.host/module-info.java \
  modular-src/demo.host/demo/app/PluginHost.java

javac -encoding UTF-8 --release 17 --module-path mods \
  -d mods/demo.upper \
  modular-src/demo.upper/module-info.java \
  modular-src/demo.upper/demo/providers/upper/UppercasePlugin.java

javac -encoding UTF-8 --release 17 --module-path mods \
  -d mods/demo.brackets \
  modular-src/demo.brackets/module-info.java \
  modular-src/demo.brackets/demo/providers/brackets/BracketPlugin.java

# Module launch, without -cp.
java --module-path mods --module demo.host/demo.app.PluginHost
~~~

This shows **how to adapt existing sources to a module-aware layout**, not commands you can run before creating that directory tree. With named modules, `uses`/`provides` in `module-info.java` is the primary registration mechanism; you do not need `META-INF/services` inside each provider module.

### 11.6. Actual Modular Test Results

A compact JPMS test using the same service contract was verified separately on **OpenJDK 24.0.2, `--release 17`**:

~~~text
MODULAR_BOTH:
providers=2
ids=brackets,uppercase

MODULAR_ONE:
providers=1
ids=uppercase
~~~

These lines come from the **compact JPMS verification run**, not stdout of the full `PluginHost` in Section 8. Both `demo.upper` and `demo.brackets` were placed on the module path, then `demo.brackets` was removed; discovery reported the exact provider counts. Named-module **`uses`** and provider-module **`provides`** were confirmed working.

### 11.7. Key Differences Between Classpath and JPMS

| Aspect | Classpath SPI | Named-Module SPI |
| --- | --- | --- |
| Provider registration | `META-INF/services/<service name>` | `module-info.java` `provides ... with ...` |
| Host usage declaration | No `module-info` needed | `uses service` |
| API module dependency | `-cp api.jar` | `requires demo.api` |
| Plugin dependency | Provider compiles against SPI JAR/classes | `requires demo.api` |
| Provider package | Public class per classpath rule | Can be encapsulated (unexported package) |
| Discovery | Class loader resources | Resolved modules / module layers |
| Ordering | Class loader resource lookup order | Module service discovery rules; never use as business priority |
| Runtime installation | Custom class-loader strategy | Custom `ModuleLayer` possible |
| Provider factory method | Not used in classpath config model | Supported in explicit named modules per Javadoc |

**Never use `ServiceLoader.loadInstalled()`** to discover normal application plugin JARs: that method uses the platform class loader and ignores providers on the application classpath or module path per its specification.

### 11.8. Dynamic `ModuleLayer`

Java offers `ServiceLoader.load(ModuleLayer layer, Class<S> service)` to discover providers within a module layer and its ancestor layers. It does **not** discover providers in unnamed modules.

Use it when your application has a modular plugin-layer architecture. Building a proper layer requires resolving module dependencies, class loaders, readability, service binding, and lifecycle. Do not introduce custom `ModuleLayer`s just to load two fixed startup providers.

---

## 12. ClassLoader and Identity: The Most Common Deployment Pitfall

### 12.1. `ServiceLoader.load` Uses the Context Class Loader

~~~java
ServiceLoader<TextPlugin> loader =
        ServiceLoader.load(TextPlugin.class);
~~~

The single-argument overload uses the **thread context class loader (TCCL)**. In many simple console apps, that is the application class loader and sees all classpath JARs.

In application servers, test runners, frameworks, or multi-layer module setups, the **TCCL can differ** from the loader that defined `TextPlugin`, altering discovery results.

You can pass an explicit class loader:

~~~java
ServiceLoader<TextPlugin> loader =
        ServiceLoader.load(
                TextPlugin.class,
                TextPlugin.class.getClassLoader());
~~~

Only do this if that class loader can actually see the desired provider JARs/module context. If plugins live in dedicated child loaders, pass the loader/layer managed by your plugin manager rather than defaulting blindly to the SPI class loader.

### 12.2. Same Binary Name Does Not Mean Same Class Identity

In Java, class identity is determined by:

~~~text
(binary name, defining ClassLoader)
~~~

If two copies of `demo.spi.TextPlugin` are defined by two different class loaders, they are **not the same `Class` object**, even with identical bytecode. A provider implementing "loader B's `TextPlugin`" is **not assignable** to "loader A's `TextPlugin`."

This often occurs when each plugin JAR bundles **its own copy of the SPI class** alongside a poorly designed child-first loader.

**Best practice:** Keep the SPI API in a module/JAR shared by host and plugin loaders via parent delegation or explicit module readability. Never shade/relocate the service interface inside individual provider artifacts.

### 12.3. ClassLoader Leaks

If a plugin is loaded in its own `URLClassLoader`, the following references can keep the old loader alive:

- Threads spawned by the plugin.
- `ThreadLocal` values.
- Static fields in shared libraries referencing plugin objects.
- `ScheduledExecutor`s, event-bus handlers, JMX registrations.
- Callbacks, listeners, and registries.
- Retained `ServiceLoader` caches or `Provider` references.
- Open files/network connections/GC roots.

Calling **`reload()` does not guarantee class unloading**. Hot plugin replacement requires stopping the plugin, closing resources, unregistering callbacks, dropping references, and managing class-loader lifecycles.

### 12.4. Never Use Untrusted Remote Classpath URLs

The `ServiceLoader` Javadoc warns that if a class loader includes remote network URLs, searching for configuration resources may connect to those URLs. Never load provider JARs or classes from unverified external sources. Loading a class or running its constructor already executes arbitrary code with the JVM process's privileges.

---

## 13. Selecting Among Multiple Implementations

### 13.1. Selection Policy Must Be Deterministic

A multi-provider system should **separate discovery from selection**:

~~~text
Discovery:
  ServiceLoader finds all valid candidates in the environment.

Validation:
  Check id/capability/version/compatibility.

Selection:
  Pick provider by config, priority, region, or feature policy.

Execution:
  Invoke the selected provider's operation.

Lifecycle:
  Close/shutdown and report metrics.
~~~

**Never hinge selection on `iterator().next()` order** without a contract guaranteeing the first returned candidate is best.

### 13.2. Breaking Priority Ties

A comparator with a deterministic tie-breaker:

~~~java
Comparator<TextPlugin> comparator =
        Comparator.comparingInt(TextPlugin::priority)
                .thenComparing(TextPlugin::id);
~~~

When two providers with distinct IDs share the same priority, sorting by `id` keeps ordering deterministic. When two providers share the same `id`, the host uses `putIfAbsent` to **fail fast**. Production code can add validators for versions, capabilities, and overlapping feature coverage.

### 13.3. Not Every Plugin Needs to Run

The host demo calls `apply` on both plugins to prove discovery. In a real system, if an input requires one specific format, invoke only the matching provider:

~~~java
// ILLUSTRATIVE SNIPPET assuming byId is populated.
TextPlugin chosen = byId.get(requestedId);
if (chosen == null) {
    throw new IllegalArgumentException(
            "Unknown plugin: " + requestedId);
}
String result = chosen.apply(input);
~~~

If `requestedId` comes from untrusted input, validate and allowlist it per policy; never let external input select a privileged provider by arbitrary ID string.

### 13.4. Provider Fallbacks and Error Categories

Distinguish clearly between:

- **No providers:** capability missing; fail fast or disable the feature.
- **Requested ID missing:** return `NOT_FOUND`/validation error.
- **Broken provider configuration:** `ServiceConfigurationError`; typically a deployment defect.
- **Provider initialization failure:** identify artifact/version/cause; typically abort startup.
- **Provider execution failure:** runtime plugin failure; wrap with policy/time budgets, avoid blind retries that repeat side effects.
- **Duplicate ID:** invalid host configuration; never pick arbitrarily.
- **Slow/unresponsive provider:** enforce timeouts/circuit breakers around network/IO so the host does not block indefinitely.

Never lump all six cases into one generic `"Plugin not available"` exception that hides root causes during incident investigation.

### 13.5. Can a Low-Priority Broken Provider Break Discovery?

Yes. Even if the host intends to choose another provider, iterating all descriptors/instantiating every candidate can throw `ServiceConfigurationError` **before selection finishes**.

Applications requiring fault isolation should validate plugin artifacts during deployment/startup, isolate untrusted providers, and define clear fail-fast vs disable-plugin policies. **Never promise `ServiceLoader` will skip a broken provider and continue**; the documentation does not guarantee full recovery.

---

## 14. Publishing with Maven/Gradle and Fat JAR Pitfalls

### 14.1. Independent Build Modules

A real project typically has:

~~~text
text-spi/
text-host/           depends on text-spi
text-upper-plugin/   depends on text-spi
text-bracket-plugin/ depends on text-spi
~~~

The host has **no compile-time dependency** on individual providers. At deployment time, provider JARs are attached to the runtime classpath or module path.

**Distinguish** `compileOnly`/`implementation`/`runtimeOnly` per your build tool's workflow, keeping the core rule: **host compiles against SPI**, deployment supplies providers.

### 14.2. Standard Resource Locations

Each plugin project contains:

~~~text
src/main/java/demo/providers/upper/UppercasePlugin.java
src/main/resources/META-INF/services/demo.spi.TextPlugin
~~~

When built properly, the service descriptor is copied into the JAR at the archive root path. Putting the resource under `src/main/java` where the build tool ignores resources causes discovery to miss the provider.

### 14.3. Fat JAR/Shading and Merging Descriptors

When bundling multiple provider JARs into one uber JAR, both archives contain:

~~~text
META-INF/services/demo.spi.TextPlugin
~~~

creating an **archive entry collision**. If the bundler keeps only one file, `ServiceLoader` sees only one provider and silently "loses" the rest.

Solution: configure **service descriptor merging/aggregation** in your build plugin (such as Maven Shade `ServicesResourceTransformer` or Gradle Shadow `mergeServiceFiles`, depending on plugin version), and inspect the **final descriptor contents** to verify both FQCNs are present.

Do not check only that `.class` files exist; check that the merged descriptor lists every intended provider.

### 14.4. Multiple Entries in One Descriptor

A single JAR can declare multiple providers:

~~~text
demo.providers.upper.UppercasePlugin
demo.providers.brackets.BracketPlugin
~~~

However, when split into independent JARs, keeping one descriptor per JAR is cleanest; `ServiceLoader` aggregates all matching resources via the class loader.

### 14.5. Verifying Resource Encoding

Across shells and CI systems, encoding defaults can introduce a UTF-8 BOM or corrupt text. **Use UTF-8 without BOM for service descriptors**, one provider name per line, and verify with `jar tf` and resource inspection. Avoid invisible Unicode characters inside class names.

---

## 15. Testing a Multi-Provider Plugin System

### 15.1. Basic Test Matrix

| Test | Runtime Artifacts | Expected |
| --- | --- | --- |
| Zero providers | `api.jar` + `host.jar` | `discovered=0` |
| One provider | `api` + `host` + `brackets` | `discovered=1`, brackets works |
| Two providers | `api` + `host` + `upper` + `brackets` | `discovered=2`, both run |
| Selection by ID | `upper` present | `selectedUppercase=JAVA SPI` |
| Missing ID | `brackets` only | `selectedUppercase=NOT_FOUND` |
| Priority ordering | 10 and 20 | `uppercase` before `brackets` |
| Reload same classpath | Unchanged JAR set | `afterReloadDescriptors` unchanged |
| Duplicate semantic ID | `upper` + `duplicate` | `IllegalStateException` |
| Nonexistent class in descriptor | `bad.jar` | `ServiceConfigurationError` |
| Missing descriptor | Class present without config | Provider not discovered |
| Wrong class loader | Loader cannot see provider | Provider not discovered |
| Broken constructor | Constructor throws | `ServiceConfigurationError` |
| Incompatible provider API | Old/mismatched SPI version | Linkage/instantiation/runtime failure |
| Fat JAR merge bug | Descriptor overwritten | Missing providers |
| JPMS two providers | `uses` + two `provides` | Both discovered |
| JPMS one provider | `uses` + one `provides` | Only present provider seen |

**Cases verified and PASS:** 0, 1, 2 providers; ID selection; priority; reload count; semantic duplicate; bad descriptor; JPMS two and one. Remaining rows form an **extended test plan**, not claimed as executed here.

### 15.2. Shared Contract Tests for Every Provider

Every provider should pass a standard compliance suite:

- `id()` is non-null and non-blank.
- `id()` is stable across repeated calls.
- `priority()` falls within documented range/semantics.
- `apply(input)` returns non-null if contract forbids null.
- Does not mutate input data or shared state against contract.
- Tests Unicode and `Locale.ROOT` if output has encoding/locale rules.
- Constructor causes no heavy or risky side effects.
- Tests invalid inputs and error mapping.
- Tests concurrency if the host invokes providers concurrently.
- Tests resource cleanup if the provider implements `AutoCloseable` or exposes `close`.
- Leaks no threads or class loaders across its lifecycle.

### 15.3. Packaging Tests Before Deployment

For each provider JAR:

1. Check `META-INF/services/...` with `jar tf`.
2. Read the descriptor and verify the exact FQCN.
3. Verify `.class` files inside the JAR have expected binary names and bytecode versions.
4. Run a host test with only that provider JAR.
5. Run the host with two or more providers.
6. Verify both runtime classpath and module path configurations.
7. Verify no duplicate SPI packages/classes are bundled.
8. If shaded, verify merged descriptors.
9. If JPMS, verify `module-info` `provides`/`uses`.
10. Test on Java 17+ and the target deployment JDK.
11. For third-party plugins, verify provenance/checksums/signatures.
12. Reject incompatible SPI versions.

### 15.4. Classpath-Order Regression Tests

On the classpath, resource lookup order affects discovery order; never assert a fixed first-discovered element unless required by contract. Tests should assert:

~~~text
Set discovered IDs = {"uppercase", "brackets"}
Ordered business priority = ["uppercase", "brackets"]
~~~

Reversing `upper.jar` and `brackets.jar` on the classpath must produce the exact same business-sorted order. This prevents "works on my machine, breaks in CI" bugs caused by incidental classpath ordering.

### 15.5. Security Tests

For plugin JARs not authored by the core team:

- Verify artifact source and provenance.
- Scan dependencies for vulnerabilities and malicious behavior.
- Audit APIs and permissions exposed by the host.
- Restrict network/file/thread access per threat model.
- Rate-limit plugin invocations and enforce timeouts.
- Ensure logs never leak secrets or PII.
- For untrusted code, **run inside an isolated process/container**, never relying on an interface boundary alone.
- Test that plugin failures, interrupts, or shutdowns never hang the host.

`ServiceLoader` is a **discovery mechanism**, not a security boundary. Plugins loaded into the same JVM generally share the host process's privileges; never load fully untrusted code in-process via SPI.

---

## 16. Logging, Observability, and Plugin System Lifecycle

### 16.1. Useful Metrics

In multi-provider production systems, track:

~~~text
plugin.discovery.count = 2
plugin.registry.count = 2
plugin.load.failure.count = 0
plugin.invocation.count{pluginId="uppercase"} = ...
plugin.invocation.errors{pluginId="brackets"} = ...
plugin.invocation.durationMs = ...
~~~

These lines are **illustrative metric schemas**, not program stdout. Keep label cardinality bounded to known plugin IDs; never attach unbounded user IDs or request IDs.

### 16.2. Startup Validation

A clean startup sequence:

~~~text
1. Load API and allowed provider artifacts
2. ServiceLoader discovery
3. Validate descriptors and constructors
4. Validate id uniqueness, versions, priorities
5. Validate configured required providers are present
6. Initialize resources and health check
7. Publish immutable plugin registry
8. Begin accepting requests
~~~

If any step fails, fail fast or degrade per documented policy. Never report `READY` while a required plugin is non-functional.

### 16.3. Shutdown

If providers own `ExecutorService`s, sockets, files, or scheduled jobs, the SPI should specify a lifecycle contract (such as an explicit `close()` method or `AutoCloseable` with ownership rules). When the host shuts down:

1. Stop accepting new work.
2. Complete or cancel in-flight tasks per policy.
3. Close provider resources.
4. Unregister listeners and management beans.
5. Release class loader references if using dynamic plugin loaders.
6. Verify zero leaked threads.
7. Emit audit/log outcomes without secrets.

`ServiceLoader.reload()` **never calls `close()` on prior provider instances**. If implementing hot-reload, the host must manage cleanup itself.

### 16.4. One Registry per Lifecycle Rule

Never pass a mutable `ServiceLoader` into request handlers. Discover and validate at startup, then serve from an immutable registry. If runtime provider sets must change:

- Build the new registry in isolation in the background.
- Validate all new providers.
- Publish the registry via an atomic reference once ready.
- Drain and close the old registry.
- Never use iterators/streams from the previous loader after reload.
- Keep a rollback plan if a new provider fails.

That is surrounding architecture, not a built-in `ServiceLoader` feature.

---

## 17. Comparing with Non-ServiceLoader Plugin Patterns

### 17.1. Hardcoded Switch

~~~java
// ANTI-PATTERN:
switch (id) {
    case "uppercase": return new UppercasePlugin();
    case "brackets": return new BracketPlugin();
    default: throw new IllegalArgumentException();
}
~~~

Drawback: the host must know and compile against every implementation. Adding a provider requires editing and rebuilding the host.

### 17.2. Reflection with Class Names from Config

~~~java
// ANTI-PATTERN: lacks type safety, validation, and allowlisting.
Class<?> clazz = Class.forName(userProvidedClassName);
Object plugin = clazz.getDeclaredConstructor().newInstance();
~~~

This introduces security risks if class names originate from untrusted input, and leaves compatibility and constructor rules to custom boilerplate. **`ServiceLoader` does not make plugin code safe**, yet it provides a standard discovery contract and cleaner packaging than instantiating arbitrary class names.

### 17.3. Dependency Injection Containers

Spring, CDI, or another DI framework can discover beans/implementations within an application context. If the application already uses DI and all providers ship inside one build/deployment, DI may fit better.

`ServiceLoader` shines for **JDK-style SPIs, extensible libraries, CLI tools, pluggable codecs, drivers, and modular systems**. The two approaches are not mutually exclusive; a framework can bridge `ServiceLoader` providers into a DI registry.

### 17.4. What `ServiceLoader` Does Not Solve on Its Own

| Problem | Covered by `ServiceLoader` | Must Build/Add |
| --- | --- | --- |
| Discovering SPI-implementing classes | Yes | Proper packaging |
| Classpath service descriptors | Yes | Creating/merging resources |
| JPMS `uses`/`provides` | Yes | Module configuration |
| Lazy loading and caching | Yes | Lifecycle policy |
| `reload()` cache clear | Yes | Hot JAR install/unload |
| Business priority | No | `priority()` and sorting |
| Semantic ID collisions | No | Registry validation |
| API version negotiation | No | Compatibility policy |
| Sandboxing untrusted code | No | Isolation/security architecture |
| Timeouts/circuit breakers | No | Execution boundary |
| Dependency injection | Not directly | DI/factory integration |
| Resource cleanup | No | `close`/shutdown lifecycle |
| Monitoring/auditing | No | Metrics/logging layer |

---

## 18. Common Errors and Fixes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `discovered=0` despite JAR present | Missing `META-INF/services` | Inspect with `jar tf` |
| Descriptor exists, provider missing | Typo in FQCN | Match package/class name |
| Provider class in wrong JAR | Class loader cannot see class | Verify runtime classpath |
| `ServiceConfigurationError` on construct | Missing public no-arg constructor | Fix classpath SPI provider |
| `ServiceConfigurationError` uncaught | Code only catches `Exception` | Catch exact `Error` at boundary if needed |
| `ClassCastException` / not a subtype | API class loaded by different loader | Share single SPI identity |
| `NoClassDefFoundError` | Missing provider dependencies | Package/deploy all dependencies |
| `AbstractMethodError` | New SPI incompatible with old provider | Semantic versioning / contract tests |
| Second provider missing | Fat JAR overwrote descriptor | Merge service resources |
| Duplicate plugin ID | Two classes return same ID | Fail fast / rename / reconfigure |
| Wrong provider invoked | Relied on discovery order | Enforce priority/ID policy |
| `findFirst()` returns unexpected provider | Ordering is not a business contract | Explicit selection |
| `reload()` still reports old count | Class loader cannot see new JAR | Proper loader/layer lifecycle |
| Iterator fails after `reload()` | Old iterator invalidated | Create new iterator/stream |
| `ConcurrentModificationException` | `reload()` called during traversal | Synchronize lifecycle |
| Memory leak after reload | Providers retain threads/references | Close/clear registries |
| Named module finds no providers | Missing `uses`/`provides` | Fix `module-info.java` |
| Provider module unresolved | Wrong module path / service binding | Check module resolution |
| Using `loadInstalled` for app JARs | Platform loader skips app JARs | Use `ServiceLoader.load` |
| `ServiceLoader.Provider.get` throws | Constructor/factory failed | Validate packaging, log cause |
| Catching `Error` and blindly continuing | Hides broken environment | Fail fast / isolation policy |
| Plugin logs API keys | Secret leak | Restrict capabilities / redact logs |
| Hot-swapping running JAR causes glitches | Classes/loader not properly reloaded | Restart or managed loader |
| Provider too slow | No timeout | Time budgets / circuit breakers |
| Provider state race | Non-thread-safe provider | Contract / per-call instances |
| Code compiles, module run fails | Missing `requires`/`uses` | Test JPMS separately |

### 18.1. Effective Debugging Order

When providers fail to appear:

1. Print the actual runtime classpath or module path safely.
2. Verify the JAR is genuinely included in the active process/class loader.
3. Inspect `jar tf provider.jar`.
4. Verify `META-INF/services/<SPI binary name>`.
5. Verify valid FQCN and UTF-8 encoding (no BOM).
6. Verify public concrete class + public no-arg constructor (or named-module provider rules).
7. Verify provider implements the **exact same `Class` object** of the SPI.
8. Inspect the TCCL (`Thread.currentThread().getContextClassLoader()`).
9. Inspect `module-info` `uses`/`provides` under JPMS.
10. Catch and log the root cause of `ServiceConfigurationError`.
11. Test with one provider first, then add the second.
12. Verify ID uniqueness and priority sorting.

**Do not resort to reflection-scanning every classpath package** as a quick fix. It is expensive, violates module boundaries, and widens the security surface.

---

## 19. Practice Exercises

1. Run all three cases (zero/one/two) and verify stdout against the lesson.
2. Remove `brackets.jar` from the classpath without editing the host, confirming only `uppercase` remains.
3. Swap the order of the two provider JARs on the classpath and verify business sorting stays identical.
4. Add a new provider `PrefixPlugin` with `id="prefix"`, `priority=15`; package its own JAR and descriptor.
5. Attach `PrefixPlugin` to the runtime classpath and verify `discovered=3`.
6. Add a provider with `priority=10` and a different ID; verify tie-breaking by `id`.
7. Create a provider whose `id()` returns blank; verify the host fails fast.
8. Create two distinct classes returning `id="uppercase"`; verify duplicate semantic ID detection.
9. List JAR entries with `jar tf` to confirm the descriptor sits inside the provider JAR.
10. Delete the descriptor while keeping `.class`; confirm `ServiceLoader` does not auto-scan classes.
11. Change one character in the descriptor's FQCN and observe `ServiceConfigurationError`.
12. Create a classpath provider with a private no-arg constructor and test the failure.
13. Have a provider constructor throw `RuntimeException` and inspect `ServiceConfigurationError` and its cause.
14. Verify the host imports no provider classes and compiles with `javac` against the API alone.
15. Refactor the host to accept the target plugin ID via CLI arguments instead of hardcoding `"uppercase"`.
16. Add a config-driven allowlist of permitted provider IDs.
17. Add `supportedFormats()` to the SPI via a compatible `default` method and run contract tests.
18. Introduce a breaking SPI change and observe an old provider failing compatibility.
19. Add a factory SPI to instantiate expensive objects lazily on demand.
20. Switch from `stream()` to `ServiceLoader.iterator()` and explain lazy/caching differences.
21. Use `Provider.type()` to inspect an annotation before calling `Provider.get()`.
22. Call `loader.reload()` and obtain a fresh iterator; never reuse the old iterator.
23. Write a test demonstrating `reload()` does not pick up a JAR outside the classpath.
24. Bundle both plugins into a fat JAR, merge descriptors, and verify both entries survive.
25. Write four `module-info.java` descriptors with `uses`/`provides` and compile/run under JPMS.
26. Omit `uses` from the host module and inspect the failure.
27. Remove a provider module from `--module-path` and observe the provider count change.
28. Experiment with `ServiceLoader.load(ModuleLayer, TextPlugin.class)` inside a managed custom layer.
29. Design a `close()` lifecycle interface and clean up during shutdown.
30. Stress a non-thread-safe provider with concurrent requests to identify synchronization needs.
31. Enforce a time budget on a provider performing I/O and verify timeout handling.
32. Build pre-deployment packaging validation for plugin artifacts.
33. Reproduce a class-identity mismatch in a sandbox by bundling duplicate copies of the SPI class.
34. Verify plugin errors never log secrets or PII.
35. Design an immutable registry with atomic hot-swapping and drain tracking.
36. Compare `ServiceLoader` against a DI container in one of your applications.
37. Write a test showing why `findFirst()` must not act as business priority.
38. Verify `src/main/resources/META-INF/services/...` paths in Maven/Gradle builds.
39. Design a Java 17/21/26 and SPI v1/v2 compatibility matrix.
40. Write an operational runbook for when a released plugin is not discovered by the host.

---

## 20. Production Readiness Checklist

- [ ] Service interface lives in a small, stable API artifact.
- [ ] Host compiles against SPI only, importing zero implementation classes.
- [ ] Providers compile against the matching public SPI contract and version.
- [ ] On the classpath, providers are public concrete classes with public no-arg constructors.
- [ ] Resource `META-INF/services/<full binary service name>` exists inside each provider JAR.
- [ ] Descriptors are UTF-8 (no BOM) containing exact full binary names.
- [ ] Maven/Gradle resource packaging is verified in the final JAR.
- [ ] Fat JAR/shading merges service descriptors instead of overwriting.
- [ ] Zero-provider case tested, or mandatory-provider fail-fast policy enforced.
- [ ] One-provider and multi-provider cases tested.
- [ ] Host validates non-blank IDs and semantic uniqueness.
- [ ] Host selects providers by config/priority/ID, never discovery order.
- [ ] Deterministic tie-breaker defined when priorities match.
- [ ] Never assume `findFirst()` picks the preferred provider.
- [ ] `ServiceConfigurationError` causes logged with redacted sensitive data.
- [ ] Provider configuration failures are never swallowed.
- [ ] Provider runtime errors have isolation/timeout/retry policies.
- [ ] `ServiceLoader.stream()` and `Provider.get()` semantics properly applied.
- [ ] Provider initialization performs no dangerous side effects.
- [ ] Mutable `ServiceLoader` is never shared unsynchronized across threads.
- [ ] `reload()` is never treated as hot-install or automatic resource closure.
- [ ] Explicit `close`/unregister lifecycle prevents class-loader and thread leaks.
- [ ] TCCL and class-loader visibility tested in the deployment environment.
- [ ] Avoid bundling multiple class-identity copies of the SPI class.
- [ ] Under JPMS: `requires`, `uses`, and `provides` declared accurately.
- [ ] Provider packages encapsulated in named modules where appropriate.
- [ ] Never rely on `loadInstalled` for application plugins.
- [ ] Binary API compatibility and Java runtime versions tested.
- [ ] Plugin JARs sourced from trusted origins with supply-chain controls.
- [ ] Untrusted plugin code never runs in-process without proper isolation.
- [ ] Secrets/credentials are never exposed indiscriminately to all providers.
- [ ] Logs and metrics keep bounded cardinality without leaking user IDs.
- [ ] Deployments include canary/rollback/health checks for plugin artifacts.
- [ ] Negative tests cover duplicate IDs, missing classes, missing descriptors, and missing dependencies.
- [ ] Required providers pass validation/health checks before marking `READY`.
- [ ] Runbook exists for missing `ServiceLoader` discoveries.

## Conclusion

**`ServiceLoader` is the current, standard, SPI-type-safe way to build a multi-provider extension system in Java.** Given one **shared API**, independent provider JARs or named modules, and valid configuration metadata, a host can discover 0, 1, or N implementations **without importing concrete implementation classes**.

Moving from demo to production requires **stable contracts and versioning**, accurate resource/module packaging, deterministic selection by ID/priority, fail-fast checks for semantic duplicates and broken descriptors, clear understanding of lazy/cache/`reload` semantics, class-loader and provider lifecycle management, plugin supply-chain security, and testing in realistic environments.

The hands-on suite was verified on OpenJDK 24.0.2 with `--release 17`: zero/one/two provider JARs produced exact expected outputs, duplicate IDs and bad descriptors were blocked, and **JPMS `uses`/`provides` with two module providers** succeeded as well. This clearly illustrates the extensibility of Java SPI: **add or remove implementations via deployment artifacts without changing host code**.

**Current Official Documentation:**

- [ServiceLoader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [ServiceLoader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html)
- [ServiceLoader.Provider — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.Provider.html)
- [ServiceConfigurationError — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceConfigurationError.html)
- [Module system — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html)
- [ModuleLayer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ModuleLayer.html)
- [URLClassLoader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLClassLoader.html)
- [JAR file specification — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html)
