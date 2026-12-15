# ServiceConfigurationError and Diagnosing Misconfigurations in Java ServiceLoader

## Learning objectives

After this lesson, you will be able to:

1. Understand what **java.util.ServiceConfigurationError** reports, and how it differs from having no providers and from a provider's business logic errors.
2. Identify whether an error occurred during **discovery**, **loading**, or **instantiation** when using **ServiceLoader**.
3. Diagnose Service Provider Interface (SPI) configurations on the **classpath/JAR** and in the **Java Platform Module System (JPMS)**.
4. Use messages, **cause**, stack traces, artifact inspection, and class loaders to find root causes rather than masking errors.
5. Design appropriate handling for required services or optional plugins and write tests preventing configuration errors from recurring.

**Scope:** Standard JDK APIs still supported in modern Java versions; examples run on **JDK 17+**. Classpath-based scenarios remain valid in modern Java projects. No deprecated libraries or internal JDK APIs are needed.

## 1. What is ServiceConfigurationError?

**java.util.ServiceConfigurationError** is a class **extending java.lang.Error**. ServiceLoader uses it when a problem occurs while **locating, loading, or instantiating a provider** for a service. It is not an **Exception**, nor is it a normal signal that the provider list is empty.

A consumer typically only knows the **Service/SPI** contract, such as **GreetingService**. Providers register themselves via **META-INF/services/** on the classpath or **provides ... with ...** in **module-info.java** in named modules. ServiceLoader reads that registration and supplies implementations to the consumer.

~~~text
Consumer
  │
  ├── ServiceLoader.load(Service.class)
  │
  └── iterate iterator()/stream()
        │
        ├── discover provider declarations
        ├── load and check provider class/method
        ├── create instance on demand
        └── return instance implementing Service
                  │
                  └── only then does consumer invoke business methods
~~~

If this pipeline hits an invalid registration or a provider cannot be created, **ServiceConfigurationError** can arise. However, three outcomes must be distinguished:

| Outcome | Meaning | How to handle |
| --- | --- | --- |
| **No providers** (empty iterator/stream) | No provider was discovered within the active scope | If the provider is required, report missing configuration at the application layer; if optional, proceed per policy |
| **ServiceConfigurationError** | An error occurred while ServiceLoader located/loaded/created a provider or checked ServiceLoader usage preconditions | Report a clear configuration error, preserving cause/stack trace to fix the artifact or deployment |
| **Error in a business method** after obtaining an instance | The provider is executing a specific operation and that operation failed | Handle per business contract; do not assume by default it is an SPI registration error |

**Important:** Having no providers does **not automatically** make ServiceLoader throw ServiceConfigurationError. For example, **findFirst()** can return **Optional.empty()** if no valid provider is found and no error occurred during discovery.

### Why does this class extend Error?

An SPI configuration error indicates a serious problem with runtime configuration or the ability to load providers. Therefore, it should not be treated by default as a user error that can be retried indefinitely. However, at a plugin initialization boundary, an application **may catch ServiceConfigurationError specifically** to add diagnostic information, wrap a clear message, or perform a controlled startup failure. Avoid broad **catch (Throwable)** or **catch (Error)** blocks that could mask other severe JVM errors.

## 2. When errors occur: ServiceLoader's laziness

ServiceLoader **locates and instantiates providers on demand**. Therefore, creating a loader object does not mean all providers have loaded successfully.

APIs to know:

| API | What happens | Where to check for errors |
| --- | --- | --- |
| **ServiceLoader.load(Service.class)** | Creates a loader using the thread context class loader; in named modules also checks module service-declaration preconditions | May fail right at the call if the caller module lacks appropriate **uses** or the service is inaccessible |
| **loader.iterator()** | Obtains an iterator for lazy traversal | When calling **hasNext()**, **next()**, or a **for-each** loop |
| **loader.stream()** | Creates a stream of **ServiceLoader.Provider<S>** | During a terminal/traversal operation that causes providers to be located or loaded |
| **Provider.type()** | Gets the provider type to inspect metadata without requesting instantiation yet | Traversing to obtain the Provider may already fail during loading |
| **Provider.get()** | Gets/instantiates an instance via constructor or provider method | May fail here due to constructor/factory |
| **loader.reload()** | Clears the loader's provider cache so the next traversal reloads within the current scope | Does not load JARs from disk into an old class loader, does not fix metadata, and is not a hot-deployment solution |

Illustrative example, **not a standalone Java program**:

~~~java
ServiceLoader<MyService> loader = ServiceLoader.load(MyService.class);

// If a provider is misconfigured, the error can appear during iteration:
try {
    for (MyService service : loader) {
        // Consumer already has an instance here.
        use(service);
    }
} catch (ServiceConfigurationError error) {
    // Report the error with stack trace/cause at the right bootstrap boundary.
    throw new IllegalStateException("Failed to initialize MyService SPI", error);
}
~~~

**use(service)** and **MyService** above are application placeholders, not built-in JDK APIs. The catch style in the example is directional; if **use** itself throws ServiceConfigurationError, the catch boundary would encompass that error too. In real code, **separate the discovery/instantiation phase from the business invocation phase**, as shown in the runnable example in Section 4.

### Iterator and stream are not identical

- **Iterator<S>** returns instances of type **S** directly; instantiation failures typically occur in **hasNext()/next()**.
- **Stream<Provider<S>>** lets you read **type()** and filter providers before **get()**; locating/loading providers can still fail while the stream is consumed.
- After encountering an iteration error, Java can only attempt to find the next provider on a **best-effort** basis; there is no guarantee every error can be skipped safely. If a required configuration is broken, fix the configuration rather than continuing to iterate indefinitely.

## 3. Common causes still seen in modern Java

### 3.1. When running with classpath and META-INF/services

The classpath remains a supported deployment mechanism. The provider JAR or output directory must contain the file:

~~~text
META-INF/services/<fully-qualified binary name of the service>
~~~

For example, for service **demo.spi.GreetingService**, the file name must be:

~~~text
META-INF/services/demo.spi.GreetingService
~~~

The file content is a list of **fully qualified binary names of providers**, one per line:

~~~text
demo.providers.HelloProvider
demo.providers.OtherProvider
~~~

Common errors:

| Symptom or cause | Why it happens | How to verify |
| --- | --- | --- |
| Wrong path or wrong service file name | ServiceLoader cannot find the right resource | Inspect JAR contents and **META-INF/services/** path; compare with **Service.class.getName()** |
| File lists **demo.providers.MissingProvider**, but class is absent at runtime | ServiceLoader reads the registration but cannot load the class | Verify package/class name, deployed artifacts, and runtime classpath |
| Provider does not **implements/extends** service | Registered type is incompatible with the contract | Check `implements` and the actual contract copy at runtime |
| Provider class is not public or lacks the **public no-arg constructor** required for classpath configs | ServiceLoader cannot instantiate the provider per contract | Inspect access modifiers and constructors of the actual class in the JAR |
| Constructor or static initialization fails | Cannot create provider; cause usually pinpoints the deeper reason | Read the **getCause()** chain and full stack trace; check required dependencies/config |
| Provider dependency missing or wrong version | Provider is found but cannot be linked/loaded/initialized | Check actual classpath; look for causes like **NoClassDefFoundError** or linkage compatibility errors |
| Service file has syntax errors or is unreadable | File must be properly formatted and **UTF-8** encoded | Inspect the actual resource in the artifact for stray characters, comments, and naming rules |
| Fat/shaded JAR packages resources incorrectly | When merging JARs, a **META-INF/services/** file can be lost or overwritten | Inspect the **final** deployed artifact; configure the build tool's service-file merging |

Service files allow blank lines, leading/trailing whitespace, and comments starting with **#**. Duplicate provider names are ignored; **repeating the same name is not itself a configuration error**. However, multiple distinct providers may coexist and require an explicit selection policy.

On the classpath, do not use JPMS's **public static provider()** as a substitute for a constructor. Providers declared in **META-INF/services/** must satisfy classpath-provider instantiation rules.

### 3.2. When running with named modules (JPMS)

With named modules, declarations live in **module-info.java**:

~~~java
// In the consumer module (illustrative, assuming com.example.spi is the API module):
module com.example.app {
    requires com.example.spi;
    uses demo.spi.GreetingService;
}
~~~

~~~java
// In the provider module:
module com.example.provider {
    requires com.example.spi;
    provides demo.spi.GreetingService
        with demo.providers.HelloProvider;
}
~~~

These are **two illustrative module descriptors**, not two files with the same name in one directory. The module containing the contract must export the corresponding API package. The provider module must be **resolved** by the runtime in the appropriate module graph/layer.

Characteristic issues:

- **Missing uses**: a consumer module calls ServiceLoader for a service without declaring **uses**; this can cause **ServiceConfigurationError immediately at load(...)**.
- **Missing provides**: a provider module has an implementation class but does not publish it via **provides ... with ...**; then the consumer typically sees no provider (not necessarily throwing ServiceConfigurationError).
- **Provider module unresolved**: having the JAR on the module path does not guarantee every provider joins the module graph. Check launch options, root modules, service binding, and module layers. Do not fix this by adding a direct **requires** from consumer to provider when the goal is SPI decoupling.
- **Invalid provides declaration**: provider class does not exist, does not match the contract, lacks a valid constructor/factory, or instantiation fails.
- **Mixing up classpath and module path**: named-module declarations are not fully equivalent to classpath service resources. Confirm the JAR's actual runtime path.

In **named modules**, ServiceLoader also supports a **public static** no-arg **provider method** named exactly **provider**, returning a type compatible with the service. A provider module can register a factory class with this method without the factory class directly implementing the service. This approach **does not apply** to providers packaged on the classpath or in automatic modules, which require an appropriate provider constructor. This is a currently supported JPMS mechanism, not deprecated.

## 4. Runnable example: diagnosing valid providers, broken config, and no providers

This example uses **JDK 17+** in **classpath** mode without external libraries. It separates three phases: **discovery/instantiation**, **broken-configuration handling**, and **business execution**. That prevents the initialization catch from accidentally masking business errors.

### 4.1. Project structure

~~~text
spi-diagnostics/
├── src/
│   └── demo/
│       ├── spi/GreetingService.java
│       ├── providers/HelloProvider.java
│       └── app/DiagnoseService.java
└── resources/
    └── META-INF/
        └── services/
            └── demo.spi.GreetingService
~~~

**src/demo/spi/GreetingService.java**

~~~java
package demo.spi;

public interface GreetingService {
    String greeting();
}
~~~

**src/demo/providers/HelloProvider.java**

~~~java
package demo.providers;

import demo.spi.GreetingService;

public final class HelloProvider implements GreetingService {
    public HelloProvider() {}

    @Override
    public String greeting() {
        return "Hello Java";
    }
}
~~~

**src/demo/app/DiagnoseService.java**

~~~java
package demo.app;

import demo.spi.GreetingService;
import java.util.ArrayList;
import java.util.List;
import java.util.ServiceConfigurationError;
import java.util.ServiceLoader;

public final class DiagnoseService {
    public static void main(String[] args) {
        List<GreetingService> providers = new ArrayList<>();

        try {
            ServiceLoader<GreetingService> loader =
                    ServiceLoader.load(GreetingService.class);

            for (GreetingService provider : loader) {
                providers.add(provider);
            }
        } catch (ServiceConfigurationError error) {
            System.err.println("INVALID_PROVIDER_CONFIGURATION");

            if (Boolean.getBoolean("service.diagnostics")) {
                error.printStackTrace(System.err);
            }

            System.exit(2);
            return;
        }

        if (providers.isEmpty()) {
            System.out.println("NO_PROVIDER");
            return;
        }

        for (GreetingService provider : providers) {
            System.out.println(
                    provider.getClass().getName() + ": " + provider.greeting());
        }
    }
}
~~~

To keep the handling transparent:

- **try/catch** wraps only **ServiceLoader.load** and the loop retrieving instances; when the SPI configuration is broken, the program prints an error token and exits with code 2.
- Only when **-Dservice.diagnostics=true** is enabled does the program print the detailed stack trace. In production, log with context and redact sensitive data; never log tokens, passwords, or secret config contents.
- Once discovery finishes, calling **greeting()** happens **outside the catch** for ServiceLoader errors. If business logic fails, it is handled according to its own policy.
- The **NO_PROVIDER** token represents an empty list, not a ServiceConfigurationError.

**resources/META-INF/services/demo.spi.GreetingService**

~~~text
demo.providers.HelloProvider
~~~

This file must remain **UTF-8** when packaged. For a simple run from an output directory, copy it to the same classpath root as the **.class** files.

### 4.2. Compiling and running successfully

The commands below use a Bash shell (Linux/macOS, Git Bash, or equivalent) in the **spi-diagnostics** directory:

~~~bash
mkdir -p out/META-INF/services
javac -encoding UTF-8 -d out \
    src/demo/spi/GreetingService.java \
    src/demo/providers/HelloProvider.java \
    src/demo/app/DiagnoseService.java
cp resources/META-INF/services/demo.spi.GreetingService \
   out/META-INF/services/
java -cp out demo.app.DiagnoseService
~~~

**Exact stdout:**

~~~text
demo.providers.HelloProvider: Hello Java
~~~

On PowerShell, replace **mkdir -p** and **cp** with **New-Item -ItemType Directory -Force** and **Copy-Item** respectively. The **javac** and **java** commands stay the same, though shell line-continuation syntax differs.

### 4.3. Intentionally creating a broken configuration

Replace **only the resource in the out directory** with a non-existent provider class:

~~~bash
printf '%s\n' 'demo.providers.MissingProvider' \
    > out/META-INF/services/demo.spi.GreetingService
java -cp out demo.app.DiagnoseService
~~~

**Exact stderr** from the error-handling code above:

~~~text
INVALID_PROVIDER_CONFIGURATION
~~~

The program returns **exit code 2**. A provider is declared, yet the class does not exist, so iterating ServiceLoader throws ServiceConfigurationError. On this run, Java does not print an additional stack trace because the diagnostic flag is off.

To view the underlying error, run:

~~~bash
java -Dservice.diagnostics=true -cp out demo.app.DiagnoseService
~~~

You will still see **INVALID_PROVIDER_CONFIGURATION**, followed by a stack trace showing **ServiceConfigurationError** and details about the provider. **Stack trace text and line numbers vary across JDK versions/execution paths**, so do not test by comparing the entire stack trace as a fixed string.

### 4.4. Comparing with no registered provider

Delete the **registration file only inside out** and run again:

~~~bash
rm out/META-INF/services/demo.spi.GreetingService
java -cp out demo.app.DiagnoseService
~~~

**Exact stdout:**

~~~text
NO_PROVIDER
~~~

The difference: with no registration resource, the loader returns an empty list; the application explicitly prints **NO_PROVIDER**. When the resource exists but declares an invalid class, the loader throws **ServiceConfigurationError**.

The delete/edit commands in this section modify only **output artifacts for testing**; the source file under **resources/** keeps its valid configuration.

## 5. Error diagnosis workflow in real projects

When seeing **java.util.ServiceConfigurationError**, inspect from the active runtime back to source declarations in order. The goal is finding the **first error with a concrete cause**, rather than blindly changing all dependencies.

### Step 1: Capture enough trace data to compare

Record:

- Timing and operation that failed: during **ServiceLoader.load**, at **iterator.hasNext()/next()**, while consuming **stream()**, or at **Provider.get()**.
- **Fully qualified service name** and **provider** mentioned in the message, if any.
- **exception class**, **message**, **getCause()**, nested causes, and application stack frames; the JDK often includes helpful context right inside the message.
- JDK version, how **classpath/module path** is launched, the list of actually deployed artifacts, and the class loader or module layer mechanism.
- Whether the error occurs only in one environment, when building a fat JAR, or when running from an IDE.

Diagnostic example, **placed inside an existing catch at the bootstrap boundary**:

~~~java
System.err.println("Service load failed: " + error.getMessage());
Throwable cause = error.getCause();
while (cause != null) {
    System.err.println("Caused by " + cause.getClass().getName()
            + ": " + cause.getMessage());
    cause = cause.getCause();
}
~~~

This snippet is an **illustration to embed in a program**, not a standalone Java file. In production, use a logger, correlation IDs, and sensitive-data filtering; print full stack traces only in controlled diagnostic channels. **Cause may be null**, so do not guess causes without data.

### Step 2: Compare actual service with resources in the artifact

For the classpath, check exact matches:

~~~text
SERVICE = demo.spi.GreetingService
RESOURCE = META-INF/services/demo.spi.GreetingService
PROVIDER = demo.providers.HelloProvider
~~~

Useful commands:

~~~bash
jar --list --file app.jar
jar --list --file provider.jar
~~~

Look for **META-INF/services/demo.spi.GreetingService** and **demo/providers/HelloProvider.class** in the relevant JARs. **jar --list** does not modify artifacts; file names inside JARs are case-sensitive. To inspect the service file contents directly, extract with a suitable archive tool into a separate inspection folder. Compare the **running artifact**, not just **src/main/resources** before the build.

With Maven/Gradle, check resource copying, JAR packaging, dependency packaging, and **META-INF/services/** merging if producing a fat/shaded JAR. Never assume a file present in sources is guaranteed to exist in the final artifact.

### Step 3: Check the class loader and search scope

**ServiceLoader.load(Service.class)** defaults to the **thread context class loader**. In containers, plugin apps, application servers, or multi-class-loader environments, classes/resources may exist yet be invisible to the active loader.

The debug snippet below **serves classpath/unnamed-module cases only**:

~~~java
ClassLoader cl = Thread.currentThread().getContextClassLoader();
String resource = "META-INF/services/" + MyService.class.getName();

System.out.println("TCCL: " + cl);
if (cl != null) {
    var urls = cl.getResources(resource);
    while (urls.hasMoreElements()) {
        System.out.println("Service resource: " + urls.nextElement());
    }
}
~~~

**MyService** is the application interface; this snippet must be inside a method that throws or handles **IOException**. Such resource lookup **does not replace** checking **provides** declarations in named modules. Print URLs/loader names only in diagnostic environments; avoid exposing sensitive paths in public logs.

If you need to specify a class loader explicitly, the current API supports:

~~~java
ServiceLoader<MyService> loader =
        ServiceLoader.load(MyService.class, chosenClassLoader);
~~~

This is an illustrative snippet; **chosenClassLoader** must be the appropriate application class loader. Do not blindly switch to **ServiceLoader.loadInstalled(...)**: that API uses the platform class loader and will likely miss providers on the application classpath/module path.

### Step 4: Check JPMS requirements when using named modules

- Does the consumer module declare **requires** on the contract-exporting module and **uses** for the service?
- Does the provider module declare **provides Service with Provider** with exact names? Do **provider()**/constructors meet the rules?
- Is the provider module already present in the module graph/layer queried by the ServiceLoader call?
- Are there duplicate copies of the contract or class/module split issues preventing the provider from being assignable to the service?
- If building a custom **ModuleLayer**, are you using the matching load scope, such as **ServiceLoader.load(layer, Service.class)** when discovering providers in that layer?

The difference between **module not resolved** and **resolved, yet provider could not be instantiated** dictates the investigation path. Adding to the module path does not automatically ensure every provider is selected for activation.

### Step 5: Investigate instantiation and dependency failures

If the provider class is present yet still fails:

1. Verify the provider has a **public no-argument constructor** matching its registration, or a public static **provider()** returning the right service in a named module.
2. Read the **root cause**: missing config files, missing dependencies, resource permissions, required environment variables, static initialization errors, or binary version mismatches.
3. Try instantiating the provider in an isolated test **with the exact same runtime dependencies** to tell whether the error lies in the provider itself or in discovery.
4. Avoid heavy side effects in constructors when possible; prefer explicit factories/lifecycles when providers need network, credentials, or expensive resources.

**ClassNotFoundException/NoClassDefFoundError/LinkageError** and constructor errors can appear in the cause chain, though there is no single message string across all JDKs. Focus on error type, location, and actual dependencies.

## 6. Proper error handling at application boundaries

### Required providers: fail fast with a clear message

If the application cannot function properly without a provider, check early at startup. You can translate **ServiceConfigurationError** into a meaningful startup error while **preserving the cause**:

~~~java
try {
    ServiceLoader<MyService> loader = ServiceLoader.load(MyService.class);
    MyService service = loader.findFirst().orElseThrow(
            () -> new IllegalStateException("No MyService provider configured"));
    register(service);
} catch (ServiceConfigurationError error) {
    throw new IllegalStateException(
            "MyService provider configuration is broken; check modules/JARs", error);
}
~~~

This is illustrative code embedded in bootstrap; **MyService** and **register** are application-defined. If the contract requires **exactly one** provider, **findFirst()** is not enough to catch conflicts: enumerate all providers and validate count/IDs. Do not treat the first provider as the default business priority.

### Optional plugins: skip only under an explicit policy

If a plugin is optional, the application can:

- Discover plugins individually, inspect them, and isolate enabled/disabled state per policy.
- Log the service name, provider, cause, and plugin disabled status.
- Continue **only when** the application does not depend on the failing plugin's capabilities; if a plugin participates in security, data integrity, payments, or mandatory paths, skipping it can be dangerous.
- Proactively pick a configured, tested fallback; never rely on random retries after hitting ServiceConfigurationError.

Once a traversal fails, the iterator's ability to continue is **best effort**, not guaranteed recovery. **Do not write infinite retry loops** or catch errors and ignore them by default just to make the system appear falsely healthy.

### Limits of reload and concurrency

**reload()** makes the loader clear its discovered/created cache, but:

- It does not fix a mispackaged **META-INF/services/** file.
- It does not guarantee the class loader can see libraries just replaced on disk.
- It does not destroy or close old instances already held by consumers.
- It does not turn ServiceLoader into a full hot-swap or plugin deployment mechanism.

**ServiceLoader is not thread-safe**. If multiple threads iterate or call **reload()** on the same loader, synchronize access or run discovery once at startup and distribute an appropriate immutable result. Each provider has its own thread safety and lifecycle, which must be evaluated per its contract.

## 7. Tests that catch configuration errors before deployment

Do not only test whether the provider class compiles. Test the **actual runtime artifact**, because SPI bugs often sit at packaging boundaries:

| Test | Expectation |
| --- | --- |
| Valid service file, loadable provider | Provider discovered and instantiated successfully; contract tests pass |
| No provider | Empty list or application-defined missing-provider error; not misclassified as ServiceConfigurationError |
| Service file points to non-existent class name | ServiceConfigurationError thrown during discovery/loading when iterating |
| Provider has type incompatible with service | Configuration error thrown; fix contract copy or implementation class |
| Constructor/factory throws exception | Failure during instantiation; cause helps pinpoint original bug |
| Named module lacks **uses** | Consumer module cannot use ServiceLoader per contract; caught in modular launch tests |
| Provider module lacks **provides** or is unresolved | Provider not discovered; verify module graph/layer |
| Fat JAR or final distribution | Service resources and provider classes remain intact after packaging |
| Multiple providers | Verify selection policy/duplicate IDs; no implicit dependency on loader order |

In CI, run smoke tests using the **exact production packaging** (module path or classpath) with only officially deployable dependencies. Unit-testing **new Provider()** directly is necessary but **not sufficient** to prove ServiceLoader will discover the provider.

### Common misconceptions

1. **"No provider found" = "ServiceConfigurationError"**: false. An empty list and a broken registration are two distinct states.
2. **"ServiceLoader.load(...) succeeded with no error, so config is valid"**: false. Many errors surface only when the iterator/stream is actually consumed or **Provider.get()** is called.
3. **"Calling reload() picks up a new plugin JAR"**: false. The class loader/module layer and runtime artifacts still determine visibility.
4. **"Having Provider.class is enough"**: false. You need resource or **provides** registration, matching contract, valid constructor/factory, and dependencies.
5. **"Catch every Error so the app keeps running"**: unsafe. To diagnose SPI errors, catch only **ServiceConfigurationError** at a designed boundary, log clear context, and fail fast or fall back per business rules.
6. **"Only checking source files"**: insufficient. Builds or packaging tools can drop SPI metadata; always verify deployed artifacts.
7. **"Everything thrown when calling a provider is a ServiceLoader error"**: false. Errors inside business methods after obtaining an instance do not automatically become ServiceConfigurationError.

## 8. Self-check questions

1. What differs between a service having no providers and a registration file listing a wrong provider name? State where each is detected.
2. Why can **ServiceLoader.load(...)** succeed while **iterator.next()** or **Provider.get()** throws an error?
3. On the classpath, which exact paths inside a JAR must you check to verify SPI packaging?
4. With named modules, what are the distinct roles of **requires**, **uses**, and **provides ... with ...**?
5. A provider fails to instantiate due to a missing dependency. In what order will you collect the message/cause and inspect artifacts?
6. When is it acceptable to disable a failing plugin, and when must startup fail?
7. Why should all business calls not be placed inside the same catch block meant for ServiceConfigurationError?

## Key takeaways

**ServiceConfigurationError** signals a **provider configuration/discovery/loading/instantiation** failure in ServiceLoader. Reliable diagnostics distinguish **no provider** from **misconfigured provider**, observe **when the error is thrown**, inspect **message/cause**, verify **META-INF/services or module-info.java**, check the **class loader/module layer**, and test the **final runtime artifact**. After fixing a configuration, re-verify with a real startup smoke test.

**Official JDK documentation:**

- [ServiceLoader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): API, provider deployment, error rules, caching, and concurrency.
- [ServiceLoader.Provider — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.Provider.html): **type()**, **get()**, instantiation rules, and errors.
- [ServiceConfigurationError — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceConfigurationError.html): **Error** inheritance and exception semantics.
