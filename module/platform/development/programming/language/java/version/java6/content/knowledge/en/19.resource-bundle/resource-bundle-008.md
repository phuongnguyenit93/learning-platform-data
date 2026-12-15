# ResourceBundle: Control Limitations in Named Modules and Choosing the Right Provider Mechanism

## Learning Objectives

Java `ResourceBundle` is the standard API for selecting strings and resources by `Locale`. However, since Java introduced the JPMS module system, bundle loading depends on **the calling code's module**, how bundles are packaged, and service providers. You cannot bring every classpath `ResourceBundle.getBundle(..., ResourceBundle.Control)` call over unchanged into a named module.

After this lesson, you can:

- Accurately recognize **`UnsupportedOperationException`** when calling `ResourceBundle.getBundle` overloads that accept `ResourceBundle.Control` from a **named module**, and distinguish it from `MissingResourceException` when a bundle cannot be found.
- Understand that `ResourceBundle.Control` **is still a current API** for the unnamed module/classpath—not a removed class—but has no role in customizing bundle lookup for named callers.
- Choose among the three mechanisms for your needs: **resources in the same named module**, **`ResourceBundleProvider` via `uses/provides`**, or **`Control` on the classpath**.
- Write a service interface matching the naming convention `<package of baseName>.spi.<SimpleName>Provider`, organize API/provider/consumer modules, and run them on the module path.
- Understand why `ResourceBundleControlProvider` does not resolve the named-module limitation, and when `AbstractResourceBundleProvider` can assist with resource packaging.
- Distinguish module encapsulation, resource visibility, class loaders, fallback, caching, and split-package issues.
- Run standalone Java 17+ examples verified on JDK 24: **`Control` rejected in a named module**, a working provider module, a working local bundle in a named module, and a working classpath `Control`.

**Scope:** Topic **ResourceBundle**. Content uses only APIs **still supported in modern Java** (`java.util.ResourceBundle`, `ResourceBundle.Control` within its supported scope, `java.util.spi.ResourceBundleProvider`, `AbstractResourceBundleProvider`, `ServiceLoader`, JPMS). Primary references are aligned with Java SE 26.

## 1. Why Does Control Work on the Classpath Yet Fail in a Named Module?

Suppose an application wants to use only `.properties` bundles and avoid falling back to the machine's default locale:

```java
ResourceBundle.Control propertiesOnly =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle bundle = ResourceBundle.getBundle(
        "demo.Messages", Locale.FRENCH, propertiesOnly);
```

This is an **illustrative snippet inside a method**, without full imports/`main`. For code running in the **unnamed module** (`java -cp ...`), this call is completely valid.

However, if the **call** originates from code in a **named module**, overloads taking `Control` throw:

```text
java.lang.UnsupportedOperationException
```

This is **contractual behavior** of `java.util.ResourceBundle`, not an accidental bug from a newer JDK, missing translation files, caching, or wrong bundle names.

```text
ResourceBundle.getBundle(baseName, locale, control)
                         |
          +--------------+----------------+
          |                               |
    unnamed caller                   named caller
    java -cp ...                    java --module-path...
          |                               |
  Control is supported             UnsupportedOperationException
          |                               |
  Customize search                 Use module-aware approaches:
  per classpath                    - local bundle
                                   - ResourceBundleProvider
                                   - getBundle(..., Module)
```

**Important:** Modern JDK does not automatically mean every application is a named module. Code running from a `.jar` on the classpath without a module descriptor typically belongs to the **unnamed module** even on JDK 24 or 26.

### Distinguishing Failure Types

| Symptom | Meaning |
| --- | --- |
| `UnsupportedOperationException` on a `Control` overload | The API **does not support** this call from a named module; bundle existence is not even relevant yet. |
| `MissingResourceException` on `getBundle` | Looked up via a valid mechanism, but could not find `baseName`/locale under current conditions. |
| `MissingResourceException` on `getString(key)` | Bundle found, but no matching key exists in the bundle or parent chain. |
| `NullPointerException` | A required argument to the corresponding overload is `null`. |
| `IllegalArgumentException` on a `Control` overload | Cases where a Control implementation returns invalid data per API contract. |

Do not catch every exception and convert it into a "file not found" message. For `UnsupportedOperationException`, fix **how the bundle is loaded**, not just the path.

## 2. Table of `ResourceBundle.getBundle` Overloads

| Overload | Purpose | When Caller Is a Named Module |
| --- | --- | --- |
| `getBundle(baseName)` | Uses default locale and caller's module | Supported |
| `getBundle(baseName, locale)` | Uses requested locale and caller's module | Supported |
| `getBundle(baseName, module)` | Looks up bundle on behalf of the specified module | Supported, subject to module rules |
| `getBundle(baseName, locale, module)` | Specifies both locale and target module | Supported, with encapsulation constraints |
| `getBundle(baseName, locale, loader)` | Looks up via class loader, with a special case for the caller module's loader | Supported, though not always equivalent to module lookup |
| `getBundle(baseName, control)` | Customizes loading via `Control` | **Throws `UnsupportedOperationException`** |
| `getBundle(baseName, locale, control)` | Locale and `Control` | **Throws `UnsupportedOperationException`** |
| `getBundle(baseName, locale, loader, control)` | Loader and `Control` | **Throws `UnsupportedOperationException`** |

Overloads without `Control` use default module-aware loading and can discover `ResourceBundleProvider`s. Overloads taking `Control` are documented for applications in the **unnamed module**.

A **named JAR** differs from an **unnamed JAR on the classpath**. Likewise, do not assume that because `Control` is present on the classpath or compiles cleanly, calling it at runtime from a named module will be accepted.

### Why Does the Module System Make a Difference?

JPMS introduces **named modules**, `module-info.java`, and access control rules across packages. A bundle in a named module can be encapsulated and hidden from other modules. Java provides clear paths:

1. Local bundles owned by the calling module.
2. Bundles supplied via a **service provider** following the contract.
3. Module-aware lookups taking a `Module`, still subject to access rules.

`Control` was designed for customizing lookup in classpath/unnamed-module space, not as a mechanism to bypass module encapsulation. Hence Java enforces a clear boundary rather than silently running `Control` out of context.

## 3. Control Remains Current — Within the Right Scope

`ResourceBundle.Control` **has not been removed from the modern API**. It still provides hooks:

- `getFormats(baseName)`: bundle formats for lookup.
- `getCandidateLocales(baseName, locale)`: generates the candidate locale list.
- `getFallbackLocale(baseName, locale)`: handles locale fallback, typically involving the default locale.
- `toBundleName(baseName, locale)`: how bundle names are constructed.
- `newBundle(...)`: instantiates bundles from classes, properties, or custom formats.
- `getTimeToLive(baseName, locale)` and `needsReload(...)`: cache and refresh strategy during Control-based lookups.

In an unnamed module, if you only want properties and no fallback to the default locale, you do not even need a custom subclass:

```java
ResourceBundle.Control ctl =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);
```

**Note:** `getNoFallbackControl` does not omit the base/root bundle. It disables falling back to the default locale; the base bundle can still participate in candidate searches.

If an application needs no lookup customization, use `ResourceBundle.getBundle(baseName, locale)` even on the classpath to avoid unnecessary code.

### What No Longer Applies in Named Modules

This snippet is **invalid** when run from a named module:

```java
// Do not use in a named caller:
var resource = ResourceBundle.getBundle(
        "demo.Messages", locale, myControl);
```

Assuming `locale` and `myControl` exist, the fix is not swapping `myControl` for another subclass: every overload taking `Control` is restricted for named callers. Choose a module-aware strategy instead.

## 4. Choosing a Loading Mechanism by Architecture

| Context | Recommended Approach | Reason |
| --- | --- | --- |
| Classpath/unnamed module needing custom candidates or formats | `ResourceBundle.Control` if truly needed | Supported by API |
| Named module with resources packaged in the **same module** | `getBundle(baseName, locale)` | Simplest; avoids unnecessary SPI |
| Named consumer loading bundles from **another provider module** | `ResourceBundleProvider`, `uses`, `provides` | JPMS service binding; explicit provider control |
| Named module with XML/custom-format resources | Custom `ResourceBundleProvider` or `AbstractResourceBundleProvider` helper when suitable | Avoids `Control` in named callers |
| Need lookup on behalf of a specific module | `getBundle(baseName, locale, module)` | Module-aware semantics and access rules |
| Incremental migration from classpath to JPMS | Keep `Control` in valid **unnamed** parts; move named bundles to local/provider | Avoids forcing an all-at-once migration |

**You do not need a provider merely because a project has `module-info.java`.** If translations reside inside the app module itself, no-Control `getBundle` is usually sufficient.

Conversely, if localizations are supplied by a plugin module or multiple provider modules, `ResourceBundleProvider` keeps module relationships clean and explicit.

## 5. Approach 1 — Bundle Inside the Same Named Module

Let's create `demo.local`, with a `.properties` resource inside that module.

Source layout:

```text
local-demo/
├── src/
│   └── demo.local/
│       ├── module-info.java
│       └── demo/local/LocalDemo.java
├── resources/
│   └── demo/local/messages/Labels_fr.properties
└── mods/       (created during build)
```

File `src/demo.local/module-info.java`:

```java
module demo.local {}
```

File `resources/demo/local/messages/Labels_fr.properties`:

```properties
hello=Bonjour-local
```

File `src/demo.local/demo/local/LocalDemo.java`:

```java
package demo.local;

import java.util.Locale;
import java.util.ResourceBundle;

public final class LocalDemo {
    public static void main(String[] args) {
        var bundle = ResourceBundle.getBundle(
                "demo.local.messages.Labels", Locale.FRENCH);
        if (!bundle.getString("hello").equals("Bonjour-local")) {
            throw new AssertionError("Unexpected local bundle");
        }
        System.out.println("localNoControl=true");

        var viaModule = ResourceBundle.getBundle(
                "demo.local.messages.Labels", Locale.FRENCH,
                LocalDemo.class.getModule());
        if (!viaModule.getString("hello").equals("Bonjour-local")) {
            throw new AssertionError("Module lookup failed");
        }
        System.out.println("localExplicitModule=true");
    }
}
```

### Running on Windows PowerShell

From `local-demo`:

```powershell
New-Item -ItemType Directory -Force mods | Out-Null
$files = @(Get-ChildItem src -Recurse -Filter '*.java' |
    Select-Object -ExpandProperty FullName)
javac --release 17 --module-source-path src -d mods $files

New-Item -ItemType Directory -Force "mods/demo.local/demo/local/messages" | Out-Null
Copy-Item "resources/demo/local/messages/Labels_fr.properties" "mods/demo.local/demo/local/messages/Labels_fr.properties"

java --module-path mods --module demo.local/demo.local.LocalDemo
```

### Running on Bash

```bash
mkdir -p mods
javac --release 17 --module-source-path src -d mods \
  $(find src -name '*.java')

mkdir -p mods/demo.local/demo/local/messages
cp resources/demo/local/messages/Labels_fr.properties \
   mods/demo.local/demo/local/messages/Labels_fr.properties

java --module-path mods --module demo.local/demo.local.LocalDemo
```

Verified output on JDK 24:

```text
localNoControl=true
localExplicitModule=true
```

Here neither call **passes `Control`**, so neither hits the named-module restriction. `LocalDemo.class.getModule()` returns the current module reference for the `Module`-accepting overload.

**Packaging note:** `javac` only compiles code and does not automatically copy `.properties` from `resources/`. Thus copying the resource into `mods/demo.local/demo/local/messages` is essential. In Gradle/Maven, the build pipeline must place bundles into the JAR/module artifact under the corresponding package path.

**Access restrictions:** reading resources from the **calling module** does not mean another module can read them automatically. When using the target-module overload, `ResourceBundle` still enforces resource encapsulation per `Module.getResourceAsStream`. Never open every package with `--add-opens` just to work around misplaced resources.

## 6. Approach 2 — ResourceBundleProvider for Named Modules

When a bundle is supplied by another module, modern Java uses `java.util.spi.ResourceBundleProvider`.

API signature:

```java
ResourceBundle getBundle(String baseName, Locale locale);
```

The provider returns a `ResourceBundle` for a matching `baseName`/locale pair, or `null` when unavailable. Returning `null` for unsupported locales is valid per contract.

### 6.1. Service Interface Naming Convention

For bundle baseName:

```text
com.example.messages.Messages
```

the service type **must have the fully qualified name**:

```text
com.example.messages.spi.MessagesProvider
```

Standard rule:

```text
<package of baseName> + ".spi." +
<simple name of baseName> + "Provider"
```

**You cannot** just name an interface `MyProvider` in an arbitrary package and expect `ResourceBundle.getBundle` to find it. `ResourceBundle` derives the service type from `baseName`; a wrong service name prevents the provider from being recognized even if everything compiles cleanly.

### 6.2. Consumer and Provider Modules Have Different Contracts

| Role | `module-info` |
| --- | --- |
| **API module** owning the SPI | `exports com.example.messages.spi;` |
| **Consumer module** using bundles | `requires com.example.messages.api; uses com.example.messages.spi.MessagesProvider;` |
| **Provider module** implementing SPI | `requires com.example.messages.api; provides ... with ...;` |

The provider module **does not need to export its implementation package** just for `ServiceLoader` to instantiate the class declared in `provides`. This avoids exposing internal APIs.

## 7. Complete Java 17+ Example: Provider Across Three Named Modules

The project consists of:

- `com.example.messages.api`: `MessagesProvider` interface following the naming rule.
- `com.example.messages.provider`: provider implementation for French and English.
- `com.example.app`: retrieves resource bundles from the provider via `ResourceBundle.getBundle`; verifies that the `Control` overload is rejected.

### 7.1. Layout

```text
module-demo/
├── src/
│   ├── com.example.messages.api/
│   │   ├── module-info.java
│   │   └── com/example/messages/spi/MessagesProvider.java
│   ├── com.example.messages.provider/
│   │   ├── module-info.java
│   │   └── com/example/impl/MessagesProviderImpl.java
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/App.java
└── mods/
```

### 7.2. `src/com.example.messages.api/module-info.java`

```java
module com.example.messages.api {
    exports com.example.messages.spi;
}
```

### 7.3. `src/com.example.messages.api/com/example/messages/spi/MessagesProvider.java`

```java
package com.example.messages.spi;

import java.util.spi.ResourceBundleProvider;

public interface MessagesProvider extends ResourceBundleProvider {}
```

This is the service type tied to bundle name `com.example.messages.Messages`. `ResourceBundleProvider` belongs to Java SE, not an external library.

### 7.4. `src/com.example.messages.provider/module-info.java`

```java
module com.example.messages.provider {
    requires com.example.messages.api;
    provides com.example.messages.spi.MessagesProvider
        with com.example.impl.MessagesProviderImpl;
}
```

This module provides the implementation, rather than consuming it. `provides ... with ...` lets the module system locate a valid service provider.

### 7.5. `src/com.example.messages.provider/com/example/impl/MessagesProviderImpl.java`

```java
package com.example.impl;

import com.example.messages.spi.MessagesProvider;
import java.util.ListResourceBundle;
import java.util.Locale;
import java.util.ResourceBundle;

public final class MessagesProviderImpl implements MessagesProvider {
    @Override
    public ResourceBundle getBundle(String baseName, Locale locale) {
        if (!baseName.equals("com.example.messages.Messages")) {
            return null;
        }
        String greeting;
        if (locale.equals(Locale.FRENCH)) {
            greeting = "Bonjour";
        } else if (locale.equals(Locale.ENGLISH)) {
            greeting = "Hello";
        } else {
            return null;
        }
        final String value = greeting;
        return new ListResourceBundle() {
            @Override
            protected Object[][] getContents() {
                return new Object[][] {{"hello", value}};
            }
        };
    }
}
```

The example uses an in-memory `ListResourceBundle` to avoid file dependencies. A real provider can return `PropertyResourceBundle` or bundles from other formats per contract. If the provider has no bundle for a given locale, return `null` instead of assuming it should always throw.

**This code intentionally limits itself to two locales.** The demo does not test fallback for all locales, nor does it demonstrate caching or reloading logic for a production provider.

### 7.6. `src/com.example.app/module-info.java`

```java
module com.example.app {
    requires com.example.messages.api;
    uses com.example.messages.spi.MessagesProvider;
}
```

`uses` is easy to forget. If the consumer omits it in its module descriptor, `ResourceBundle.getBundle` will not discover the provider as intended. `requires` lets the consumer read the API module containing the service interface.

Do not replace `uses com.example.messages.spi.MessagesProvider;` with `uses java.util.spi.ResourceBundleProvider;` expecting every baseName to be served: the service type **is derived from `baseName`**.

### 7.7. `src/com.example.app/com/example/app/App.java`

```java
package com.example.app;

import java.util.Locale;
import java.util.ResourceBundle;

public final class App {
    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) {
        check("namedModule", App.class.getModule().isNamed());
        var fr = ResourceBundle.getBundle(
                "com.example.messages.Messages", Locale.FRENCH);
        var en = ResourceBundle.getBundle(
                "com.example.messages.Messages", Locale.ENGLISH);
        check("providerFrench", fr.getString("hello").equals("Bonjour"));
        check("providerEnglish", en.getString("hello").equals("Hello"));
        boolean rejected = false;
        try {
            ResourceBundle.getBundle("com.example.messages.Messages",
                    Locale.FRENCH, ResourceBundle.Control.getControl(
                            ResourceBundle.Control.FORMAT_DEFAULT));
        } catch (UnsupportedOperationException expected) {
            rejected = true;
        }
        check("controlRejectedInNamedModule", rejected);
    }
}
```

Here `App.class.getModule().isNamed()` verifies **with certainty that the code is running inside a named module**. `ResourceBundle.getBundle` without `Control` finds the provider for both locales. The third check **expects** `UnsupportedOperationException` when the `Control` overload is invoked.

**Negative test result:** If the program catches the expected exception and prints `controlRejectedInNamedModule=true`, the test **passed**—it is not a failure. Conversely, if no exception were thrown, `check` would throw `AssertionError`.

### 7.8. Running with PowerShell

In `module-demo`:

```powershell
New-Item -ItemType Directory -Force mods | Out-Null

$sources = @(Get-ChildItem src -Recurse -Filter '*.java' |
    Select-Object -ExpandProperty FullName)

javac --release 17 --module-source-path src -d mods $sources

java --module-path mods --module com.example.app/com.example.app.App
```

### 7.9. Running with Bash

```bash
mkdir -p mods

javac --release 17 --module-source-path src -d mods \
  $(find src -name '*.java')

java --module-path mods --module com.example.app/com.example.app.App
```

The command uses `--module-source-path` to compile all three source modules, and `--module-path ... --module ...` to launch under JPMS. That is an **important difference** from running on the classpath. Once the module graph binds consumer and service, the provider module can be resolved and service lookup succeeds.

### 7.10. Verified Stdout on JDK 24

```text
namedModule=true
providerFrench=true
providerEnglish=true
controlRejectedInNamedModule=true
```

Each line is printed only after `check` passes. The entire example was compiled with `javac --release 17` and run on OpenJDK 24 with a successful exit code.

### 7.11. Why Not Call `ServiceLoader.load` Directly?

`ResourceBundle.getBundle` already locates `ResourceBundleProvider` implementations using the service type derived from `baseName`. Calling `ServiceLoader.load(ResourceBundleProvider.class)` manually is not an equivalent replacement. In the demo, the concrete service is `MessagesProvider`, not a generic service shared across unrelated bundles.

An application may use `ServiceLoader` directly for its own custom SPIs, but do not equate that with `ResourceBundle`'s contract.

## 8. Classpath Example: Proving Control Remains Supported

To mark the exact boundary, create an **unnamed-module** app with no `module-info.java`.

```text
classpath-demo/
├── src/
│   ├── ClasspathDemo.java
│   └── demo/Messages_fr.properties
└── out/
```

File `src/ClasspathDemo.java`:

```java
import java.util.Locale;
import java.util.ResourceBundle;

public final class ClasspathDemo {
    public static void main(String[] args) {
        ResourceBundle.Control propertiesOnly =
                ResourceBundle.Control.getNoFallbackControl(
                        ResourceBundle.Control.FORMAT_PROPERTIES);
        ResourceBundle bundle = ResourceBundle.getBundle(
                "demo.Messages", Locale.FRENCH, propertiesOnly);
        if (!bundle.getString("hello").equals("Bonjour-classpath")) {
            throw new AssertionError("Unexpected classpath bundle");
        }
        System.out.println("controlOnClasspath=true");
    }
}
```

File `src/demo/Messages_fr.properties`:

```properties
hello=Bonjour-classpath
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force out/demo | Out-Null
javac --release 17 -d out src/ClasspathDemo.java
Copy-Item src/demo/Messages_fr.properties out/demo/Messages_fr.properties
java -cp out ClasspathDemo
```

Bash:

```bash
mkdir -p out/demo
javac --release 17 -d out src/ClasspathDemo.java
cp src/demo/Messages_fr.properties out/demo/Messages_fr.properties
java -cp out ClasspathDemo
```

Actual output on JDK 24:

```text
controlOnClasspath=true
```

`Control.getNoFallbackControl` and `FORMAT_PROPERTIES` work here because the caller runs on the **classpath/unnamed module**. Do not conclude "`Control` only worked because of a `.properties` file" or "`Control` never works on newer Java." The boundary is **named vs. unnamed caller**.

## 9. ResourceBundleControlProvider vs. ResourceBundleProvider

The two API names sound similar, yet serve different roles:

| Attribute | `ResourceBundleControlProvider` | `ResourceBundleProvider` |
| --- | --- | --- |
| Returns | `ResourceBundle.Control` for a baseName | `ResourceBundle` for baseName/locale |
| Role | Customizes default `getBundle` behavior on the classpath | Supplies resource bundles via module services |
| Named-module scope | **Ignored** | **Used**, when declared properly |
| Configuration | `ServiceLoader` provider on classpath | Service type derived from baseName + `uses/provides` |
| Replaces Control when migrating to JPMS? | **No** | **Right direction** for bundles supplied by other modules |

The `ResourceBundleControlProvider` Javadoc explicitly states that **all such providers are ignored in named modules**. Therefore, creating a `ResourceBundleControlProvider` and registering it with `ServiceLoader` **will not** restore `Control` customization for named callers.

### When to Use AbstractResourceBundleProvider?

`java.util.spi.AbstractResourceBundleProvider` is a base implementation of **ResourceBundleProvider** offering shared support for loading bundles in standard formats and providing `toBundleName(...)` for resource name mapping. It is useful when modules package bundles as `java.class` / `java.properties` or organize resources in separate packages.

In the demo, `MessagesProviderImpl` returns a `ListResourceBundle` directly, so this abstract class is unnecessary. When loading resources from locale-specific packages while avoiding module split packages, `AbstractResourceBundleProvider` reduces mapping boilerplate.

**Do not mistakenly refer to `AbstractResourceBundleProvider` as a type of `ResourceBundle.Control`.** It is a helper for building providers in the module model, not a workaround for `Control` overload restrictions.

## 10. Split Packages, Resource Paths, and Module Encapsulation

JPMS forbids multiple named modules from exporting/containing overlapping packages in a resolved module graph in ways that cause split packages. If multiple provider modules ship translations under the same package path, redesign your packaging.

For example, suppose a bundle `com.example.messages.Messages` is split into modules providing French and German. You can:

- Keep an API module `com.example.messages.api` owning the service interface `com.example.messages.spi.MessagesProvider`.
- Place each provider's implementation in its own package such as `com.example.provider.fr` and `com.example.provider.de`.
- If using `.properties`, place bundle resources in distinct module/provider paths, or override `AbstractResourceBundleProvider.toBundleName(...)` to map bundle names.
- Add `provides` in each provider module and `uses` for the interface in the consumer.
- Write integration tests for module resolution, lookup, and fallback with multiple active providers.

Do not try to "fix a split package" by exporting every package; `exports` controls access, not package names or ownership conflicts.

### A Resource in a JAR Is Not Guaranteed to Be Readable

Resources inside named modules can be encapsulated. Especially across modules, **file presence in a JAR** is not sufficient proof. Verify owning modules, lookup APIs, service bindings, and `Module.getResourceAsStream` rules.

For local bundles, ensure the build tool copies `.properties` files into the output. For provider bundles, verify `uses/provides`, provider module resolution, and locale data.

Do not scatter `--add-opens ALL-UNNAMED` just to "fix" missing-resource errors. First check whether the resource belongs to the right module and contract; opening access unnecessarily widens unintended exposure.

## 11. Locale Fallback, Root Bundles, and Caching After Migration

A custom `Control` previously could intercept:

- The candidate locale list.
- Format and resource-name lookup order.
- Fallback from requested locale to default locale.
- Root bundle and parent chain.
- TTL, reload, and cache invalidation.

`ResourceBundleProvider` **is not simply a renamed `ResourceBundle.Control`**. In named modules, you must allocate responsibilities cleanly:

| Responsibility | Design Focus |
| --- | --- |
| Choosing providers | Service interface + module binding |
| Which bundles are served | `getBundle(baseName, locale)` and returning `null` when unsupported |
| Fallback and root | Per factory contract; test with nonexistent locales |
| Caching/reloading | `ResourceBundle`'s mechanism plus provider-level data strategies where needed |
| Resource lookup | Correct module/package/resource path and encapsulation |
| Nonstandard formats | Provider reads/constructs appropriate `ResourceBundle` |

**Do not infer** that the example provider for `Locale.FRENCH` and `Locale.ENGLISH` proves every fallback case. It has not tested `Locale.CANADA_FRENCH`, different default locales, root bundles, missing keys, or multiple provider modules serving one locale.

### When a Provider Returns Null

`ResourceBundleProvider.getBundle` is allowed to return `null`. That tells the runtime the provider **has no bundle** for the queried `baseName` and `locale`. `ResourceBundle.getBundle` still executes its search and fallback process per Javadoc. Do not force a provider to guess all fallback logic on every call.

### Caching Does Not Disappear

`ResourceBundle` still caches bundles per current rules. When migrating from `Control` to a provider, do not assume `Control.getTimeToLive` still intervenes for named callers.

If translations can change while the application is running, suitable options include:
- Shipping versioned immutable localization data.
- Having the provider manage its own cache/versioning and a separately tested refresh mechanism.
- Managing `ResourceBundle.clearCache()` per caller/module/class loader per contract where appropriate.

Cache invalidation is its own architectural concern; do not attempt to call a `Control` overload merely to set TTL from a named module.

## 12. Diagnosing MissingResourceException and Module Errors

When `getBundle` fails to find data, check in order:

1. **Which module is the caller in?** Check `SomeClass.class.getModule().isNamed()`.
2. **Which overload is being called?** Taking `Control` from a named caller is the **unsupported** path to fix first.
3. **Where is the bundle?** Same module, another module, or classpath?
4. **Is `baseName` right?** For `com.example.messages.Messages`, the interface must be `com.example.messages.spi.MessagesProvider`.
5. **Are module descriptors accurate?** Consumer `requires`/`uses`, provider `requires`/`provides`.
6. **Is the provider module resolved and on the module path?**
7. **Were resource files copied to output/JAR?** `javac` does not automatically package all `.properties`.
8. **Is the resource encapsulated?** Especially for cross-module lookups.
9. **Do locale and root/fallback obey the contract?** Did the provider return `null` appropriately?
10. **Does the key exist?** `getString("key")` can throw `MissingResourceException` even after the bundle is found.

**Testing tip:** always run a smoke test via `java --module-path ... --module ...`; never compile modules individually and assume service discovery works.

## 13. Decision Matrix for Control vs. Provider

| Question | What to Choose? |
| --- | --- |
| App still runs `java -cp ...` and needs custom formats? | `Control` can be valid and useful. |
| App already uses a named module with `.properties` inside the same module? | `getBundle(baseName, locale)`, without `Control`. |
| Bundles supplied by other plugin modules? | `ResourceBundleProvider` with `uses/provides`. |
| Need to parse XML resources in a named module? | Custom `ResourceBundleProvider` with safe parsing. |
| Already have a classpath `ResourceBundleControlProvider`? | Keep it in unnamed scope, but it **cannot** replace module providers. |
| Module holds a target `Module` reference and needs its bundle? | `getBundle(baseName, locale, module)` under proper access rules. |
| Need hot caching and TTL control? | Design a provider/application cache; do not pass `Control` from named callers. |
| System runs Java 17+ but is not modularized? | No rush to convert if the app is unnamed and current loading meets requirements. |

## 14. Migration Workflow from Classpath to Module Path

**Step 1:** Inventory all `ResourceBundle.getBundle` calls; categorize `Control` overloads and whether each app runs on `-cp` or `--module-path`.

**Step 2:** Determine resource ownership. Bundles inside the app module itself can move to no-Control local lookup; bundles from other modules need an SPI or module-aware lookup.

**Step 3:** If using a provider, create an interface named accurately from `baseName` in an API module with `exports`.

**Step 4:** Declare consumer `uses` and provider `provides`; verify the module graph without opening implementation packages unnecessarily.

**Step 5:** Audit formats, resource paths, package ownership, and split packages. `.properties` must be packaged in the right JAR/module, and XML/DB providers must handle data safely.

**Step 6:** Translate `Control` hooks into concrete requirements: locale fallback, format selection, root, TTL/caching, and reload. Do not assume a one-to-one rename onto a provider.

**Step 7:** Write positive + negative tests. Named `Control` must be rejected; no-Control local/provider must return expected strings; unnamed `Control` must still work if still on the classpath.

**Step 8:** Test locales: language/region, unsupported locales, root bundles, missing keys, encoding, caching, and provider selection order.

**Step 9:** Verify packaging after a release build, not just from the source tree. A JAR with misplaced resources can build green yet fail at runtime.

**Step 10:** Deploy with monitoring. When changing locale policies or loading mechanisms, confirm no unintended English fallback appears in features requiring mandatory translations.

## 15. Common Programming Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Calling `getBundle(..., Control)` in a named module | `UnsupportedOperationException` | Use no-Control or provider/module-aware lookup |
| Thinking `Control` was removed in Java 26 | Unnecessarily rewriting valid classpath apps | Distinguish named vs. unnamed callers |
| Replacing `Control` with `ResourceBundleControlProvider` in a named module | Custom Control SPI is still ignored | Use `ResourceBundleProvider` |
| Naming the service interface arbitrarily | Factory fails to find the provider | `<package>.spi.<SimpleName>Provider` |
| Forgetting `uses` in consumer | Service binding does not occur | Declare the exact service type |
| Forgetting `provides` in provider | Implementation is not published | Declare `provides ... with ...` |
| Not copying `.properties` to module output | `MissingResourceException` | Package resources at the right path |
| Confusing class loader lookup with module lookup | Fails to see named encapsulated bundles | Use `getBundle(..., Module)` or proper SPI |
| Opening all packages via `--add-opens` | Excess exposure | Fix module structure/lookup |
| Overlapping packages across multiple provider modules | Split-package conflict | Separate packages and map resources cleanly |
| Claiming `getNoFallbackControl` drops root | Misunderstanding fallback | Separate default-locale fallback from base/root |
| Provider throwing exception for unsupported locales | Blocks factory from trying other candidates | Return `null` per contract |
| Calling `ServiceLoader` on the generic interface expecting baseName lookup | Breaks service naming convention | Let `ResourceBundle` factory handle discovery |
| Ignoring cache when changing data | Serves stale translations | Design cache invalidation |
| Running tests only on the classpath | Misses JPMS restrictions | Add integration tests on the module path |

## 16. Minimum Test Suite Before Deployment

1. **Caller scope:** assert that the app genuinely runs in the named or unnamed module matching deployment.
2. **Named Control negative:** `ResourceBundle.getBundle(..., Control)` must throw `UnsupportedOperationException`.
3. **Named local positive:** `getBundle(baseName, locale)` returns the expected local bundle when resources are in the module.
4. **Named service positive:** provider accepts the right `baseName`, consumer declares `uses`, provider declares `provides`, returns the right locale.
5. **Unnamed Control positive:** `getBundle(..., Control)` finds property resources on the classpath.
6. **Missing locale:** test fallback/root for locales the product actually supports.
7. **Missing key:** system handles `MissingResourceException` per requirements.
8. **Resource visibility:** modules open/export only necessary packages rather than exposing everything.
9. **Packaging:** verify `.properties` files are copied; do not rely solely on Java compilation.
10. **Provider order:** with multiple providers, test accurate bundle/fallback selection.
11. **Caching:** test runtime resource updates if the system allows translation changes.
12. **Concurrency:** provider implementation is thread-safe when returning concurrently used bundles.
13. **Build tool:** actual launch commands match production module path/classpath.
14. **JDK support:** APIs and flags align with supported JDKs; lesson examples use `--release 17` and JDK 24.
15. **No misclassified exceptions:** distinguish unsupported overloads from missing bundles to spot design bugs.

## 17. Self-Check Questions

**1. Is `ResourceBundle.Control` obsolete and should it be removed from all Java 17+ projects?**

No. It remains supported for **unnamed modules/classpath**; the specific boundary is that `Control` overloads **do not support named callers**.

**2. If a named module calls `getBundle(baseName, Locale.FRENCH, control)` and throws `UnsupportedOperationException`, will fixing the resource path solve it?**

No. The error stems from the overload being disallowed in a named-module context. Use a no-Control lookup or an appropriate service provider.

**3. If a named module needs to read `.properties` inside the same module, must you create a new provider module?**

No. `ResourceBundle.getBundle(baseName, locale)` with properly packaged files is enough.

**4. What is the service type name for bundle baseName `com.example.messages.Messages`?**

`com.example.messages.spi.MessagesProvider`. The consumer declares `uses` on that type, and the provider declares `provides` with its implementation.

**5. Does `ResourceBundleControlProvider` bypass Control's JPMS limitation?**

No. Java SE specifies that Control providers are ignored in named modules. `ResourceBundleProvider` is the SPI for supplying bundles in module contexts.

**6. Why did the test check `App.class.getModule().isNamed()`?**

To guarantee the program is truly running inside a named module. If run on the classpath by mistake, `Control` behavior would differ completely.

**7. What should `ResourceBundleProvider.getBundle` return if it does not support a locale?**

Return `null` per contract, allowing the factory's search/fallback process to continue properly.

**8. Can `getBundle(baseName, locale, module)` bypass all encapsulation?**

No. The module-aware API remains subject to resource access rules and related service requirements.

**9. Why isn't `javac` compiling cleanly proof that a resource bundle works?**

Because `javac` does not automatically copy all `.properties`, and code may still lack `uses/provides` or module resolution. Runtime testing is required.

**10. Can an unnamed app use `Control.getNoFallbackControl(FORMAT_PROPERTIES)` to load properties only?**

Yes. That is a valid Control factory; when run on the classpath, the demo verified `controlOnClasspath=true`.

**11. If resource providers reside in separate modules, why watch out for split packages?**

JPMS enforces package ownership rules; multiple modules containing the same package conflict. Separate implementation/resource packages or use appropriate mapping.

**12. During migration, can you port `Control.getTimeToLive` directly onto a provider to set TTL?**

There is no automatic one-to-one port. You must design and test caching/reloading explicitly with your module-aware provider.

## Official References Still in Force

- [Java SE 26 — `ResourceBundle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): section *Resource Bundles and Named Modules*, overloads, and `UnsupportedOperationException`.
- [Java SE 26 — `ResourceBundle.Control`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html): format control, candidate locales, fallback, and caching.
- [Java SE 26 — `ResourceBundleProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): service naming convention, `getBundle(baseName, locale)`, and `uses/provides`.
- [Java SE 26 — `AbstractResourceBundleProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/AbstractResourceBundleProvider.html): provider implementation support.
- [Java SE 26 — `ResourceBundleControlProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleControlProvider.html): Control-supplying provider ignored in named modules.
- [Java SE 26 — `Module.getResourceAsStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html#getResourceAsStream(java.lang.String)): accessing resources in a module.
- [Java SE 26 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): service deployment with JPMS `uses/provides`.
- [Oracle Java SE 26 — Internationalization Guide](https://docs.oracle.com/en/java/javase/26/intl/internationalization-guide.pdf): overview of ResourceBundle and Control limitations in named modules.

**Takeaway:** `ResourceBundle.Control` remains useful on the classpath, but **`getBundle` overloads taking `Control` cannot be used when the caller is a named module**. For module-internal bundles, prefer `getBundle(baseName, locale)`; for modules supplying separate translations, use `ResourceBundleProvider` with proper service declarations; for classpath/unnamed modules, `Control` remains a valid choice when customization is needed. Always verify the module path, resource packaging, service bindings, and fallback/caching rules.
