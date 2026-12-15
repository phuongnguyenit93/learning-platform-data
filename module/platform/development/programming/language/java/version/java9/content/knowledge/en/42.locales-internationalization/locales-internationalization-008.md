# ResourceBundleProvider for Translation Services in Java 9+ (Still Applicable Today)

## 1. The Problem and When to Use It

In multilingual applications, `ResourceBundle` stores key–value pairs such as `hello=Bonjour`; source code selects text based on `Locale`. For modular applications (JPMS, with `module-info.java`), translations can reside in **separate modules**: one for French, one for Vietnamese, and so on. `ResourceBundleProvider` (introduced in Java 9 and still present in current Java SE) is an **SPI — Service Provider Interface** enabling `ResourceBundle.getBundle(...)` to discover translation packs supplied by other named modules through the `ServiceLoader` mechanism.

Use `ResourceBundleProvider` when you want to decouple translations from the calling module, package languages as separately deployable providers/modules, or build a custom way to supply `ResourceBundle` instances. If all `Messages_*.properties` files already live in the application's own module and default loading meets your needs, calling `ResourceBundle.getBundle(...)` alone is usually sufficient; there is no need to write a provider.

Distinguish three components:

| Component | Role |
| --- | --- |
| `Locale` | Describes language and optional region, e.g., `fr`, `fr-CA`, `vi-VN`. |
| `ResourceBundle` | Retrieves messages by key, with language variant lookup and fallback. |
| `ResourceBundleProvider` / `AbstractResourceBundleProvider` | SPI contract and utility base class allowing translation modules to supply `ResourceBundle` instances to other modules. |

This API is for **application resource bundles**; do not confuse it with `LocaleServiceProvider`, which supplements data for JDK locale services such as date, number, and currency formatting.

## 2. How It Works in JPMS

Suppose the calling code uses:

```java
ResourceBundle messages =
        ResourceBundle.getBundle("demo.app.Messages", Locale.FRENCH);
String greeting = messages.getString("hello");
```

`"demo.app.Messages"` is the **logical base name** of the resource set; no Java class `Messages` is required. From this base name, Java derives the **required service interface name** `demo.app.spi.MessagesProvider` using the formula:

```text
<package-of-base-name>.spi.<simple-name-of-base-name>Provider
demo.app.Messages  ->  demo.app.spi.MessagesProvider
```

Lookup flow:

1. The application module declares `uses demo.app.spi.MessagesProvider;`.
2. The translation module declares `provides demo.app.spi.MessagesProvider with demo.fr.FrenchProvider;`.
3. When `ResourceBundle.getBundle` is called, Java uses the service mechanism to find providers already **resolved** in the module layer.
4. Java tries candidate locales according to `ResourceBundle` rules. The provider receives `getBundle(baseName, locale)` and returns a matching `ResourceBundle` or **`null`** if unavailable.
5. Once a bundle is found, the caller reads keys with `getString`. If no bundle is found during lookup, `ResourceBundle.getBundle` may throw `MissingResourceException`.

A provider is not automatically used merely because its JAR file sits on disk: the module must participate in the runtime **module graph**. The hands-on example below uses `--add-modules demo.fr` to ensure this.

`AbstractResourceBundleProvider` reduces boilerplate: by default it supports the `java.properties` format; it can be configured for `java.class` and/or `java.properties`, and `toBundleName` can be overridden to map to physical resource names. If using another format such as XML or data from an external service, implement `getBundle` yourself as needed; **do not** pass `"xml"` to the `AbstractResourceBundleProvider` constructor.

## 3. Runnable Example: Application and French Translation Module

The example consists of **two named modules**. Module `demo.app` contains the calling code and the SPI interface; module `demo.fr` contains the provider along with the French translation. There is no direct dependency from the application to the French implementation.

```text
src/
├── demo.app/
│   ├── module-info.java
│   └── demo/app/
│       ├── Main.java
│       └── spi/MessagesProvider.java
└── demo.fr/
    ├── module-info.java
    └── demo/fr/
        ├── FrenchProvider.java
        └── Messages_fr.properties
```

### 3.1. Declaring the application module

**`src/demo.app/module-info.java`**

```java
module demo.app {
    exports demo.app.spi;
    uses demo.app.spi.MessagesProvider;
}
```

`exports` allows service-providing modules to see the `MessagesProvider` interface; `uses` registers the need to consume the SPI. The application module does not need `requires demo.fr`.

**`src/demo.app/demo/app/spi/MessagesProvider.java`**

```java
package demo.app.spi;

import java.util.spi.ResourceBundleProvider;

public interface MessagesProvider extends ResourceBundleProvider {
}
```

The interface is given the **exact name and package derived from the base name**. If the base name changes to `com.shop.i18n.Labels`, the corresponding SPI must be `com.shop.i18n.spi.LabelsProvider`.

### 3.2. Writing the calling code

**`src/demo.app/demo/app/Main.java`**

```java
package demo.app;

import java.util.Locale;
import java.util.ResourceBundle;

public class Main {
    public static void main(String[] args) {
        for (Locale locale : new Locale[] {
                Locale.FRENCH, Locale.CANADA_FRENCH
        }) {
            ResourceBundle bundle =
                    ResourceBundle.getBundle("demo.app.Messages", locale);
            System.out.println(
                    locale.toLanguageTag() + ": " + bundle.getString("hello"));
        }
    }
}
```

Calling with `fr-CA` illustrates the fallback mechanism: if there is no Canada-specific bundle, lookup can use the general French bundle `fr`.

### 3.3. Declaring the translation provider module

**`src/demo.fr/module-info.java`**

```java
module demo.fr {
    requires demo.app;
    provides demo.app.spi.MessagesProvider
            with demo.fr.FrenchProvider;
}
```

`requires demo.app` lets the module implement the SPI interface. `provides ... with ...` registers the implementation with the service system. There is no need to `exports demo.fr`: the provider class is declared via `provides`.

**`src/demo.fr/demo/fr/FrenchProvider.java`**

```java
package demo.fr;

import demo.app.spi.MessagesProvider;
import java.util.Locale;
import java.util.ResourceBundle;
import java.util.spi.AbstractResourceBundleProvider;

public final class FrenchProvider
        extends AbstractResourceBundleProvider
        implements MessagesProvider {

    public FrenchProvider() {
        super("java.properties");
    }

    @Override
    public ResourceBundle getBundle(String baseName, Locale locale) {
        if (!"demo.app.Messages".equals(baseName)
                || !Locale.FRENCH.equals(locale)) {
            return null;
        }
        return super.getBundle(baseName, locale);
    }

    @Override
    protected String toBundleName(String baseName, Locale locale) {
        return "demo.fr.Messages_fr";
    }
}
```

Meaning:

- `getBundle` checks for the exact base name and supports only the `fr` candidate locale; it returns `null` when unsupported so lookup can continue.
- `super.getBundle(...)` locates the bundle residing **inside the provider module** under the name returned by `toBundleName`.
- `toBundleName` maps the logical base name `demo.app.Messages` to the physical resource `demo/fr/Messages_fr.properties`. This avoids multiple named modules owning the same Java package (a **split package** error).
- The implementation class is `public` with a `public` no-argument constructor so the service loader can instantiate it.

**`src/demo.fr/demo/fr/Messages_fr.properties`**

```properties
hello=Bonjour
```

Since Java 9, `PropertyResourceBundle` prefers reading `.properties` files as UTF-8 (with an ISO-8859-1 compatibility fallback when byte sequences are invalid). For new translations, save files as UTF-8 so Vietnamese and accented French can be written directly; there is no need to escape every character as `\uXXXX`.

### 3.4. Compiling and running

From the directory containing `src/`, use JDK **17 or later**; the APIs in this article have also been available since Java 9. The following commands are for Bash/Zsh shells:

```bash
mkdir -p mods/demo.app mods/demo.fr

javac -encoding UTF-8 -d mods/demo.app \
  src/demo.app/module-info.java \
  src/demo.app/demo/app/spi/MessagesProvider.java \
  src/demo.app/demo/app/Main.java

javac -encoding UTF-8 --module-path mods -d mods/demo.fr \
  src/demo.fr/module-info.java \
  src/demo.fr/demo/fr/FrenchProvider.java

mkdir -p mods/demo.fr/demo/fr
cp src/demo.fr/demo/fr/Messages_fr.properties mods/demo.fr/demo/fr/

java --module-path mods --add-modules demo.fr \
  --module demo.app/demo.app.Main
```

On PowerShell, you can replace `cp` with `Copy-Item`; the `javac` and `java` parts keep the same meaning. **Copying `.properties` files into the output directory** is mandatory because `javac` compiles only Java code and does not copy resources automatically.

**Stdout output:**

```text
fr: Bonjour
fr-CA: Bonjour
```

This example was compiled and run on OpenJDK 24.0.2. `fr-CA` receives `Bonjour` from `fr` via candidate locale ordering, even though `FrenchProvider` only returns a bundle when the locale argument is `Locale.FRENCH`.

## 4. Applying to Real-World Translation Services

### Splitting languages into modules

Keep the base name and SPI interface stable in a shared module. Each language pack gets its own module, e.g., `demo.fr`, `demo.vi`, all declaring `provides demo.app.spi.MessagesProvider with ...` but with different implementations and resources. The application module continues calling `ResourceBundle.getBundle("demo.app.Messages", requestedLocale)` without `if/else` branches enumerating each provider.

In real packaging, make sure provider modules are resolved in the module layer; you can use module graph configuration, `--add-modules`, or service binding in packaging tools. Do not assume that every JAR on `--module-path` is loaded. When distributing multiple language packs, place resources in **different packages** to avoid split packages across named modules.

### Fallback and missing translations

`ResourceBundle` evaluates candidate locales by language, region, and variant; it may also consider the JVM's default locale and the root bundle depending on the case. For example, a request for `fr-CA` can fall back to `fr`; do not assume only a single exact file is tried. In production systems, provide a root bundle or default language with common keys and **test the fallback paths** your product requires. If no matching bundle exists, `getBundle` may throw `MissingResourceException`; if the bundle exists but lacks a key, `getString("key")` also throws `MissingResourceException`.

`getBundle` uses **caching**. Editing a translation file while a process is running does not mean updated content will appear immediately; design a reload/deployment strategy and test caching if dynamic updates are needed. UI lookup code should use stable keys, clear formatting parameters, and consistent placeholders across languages; `ResourceBundle` only handles text selection and does not automatically handle full pluralization, gender rules, or content translation.

### When to implement manually instead of extending the helper class

- **`.properties` resources or `ResourceBundle` classes inside a provider module:** prefer `AbstractResourceBundleProvider`.
- **Custom bundle name mapping:** override `toBundleName`, as shown in the example.
- **XML, databases, external translation APIs, or other formats:** implement `ResourceBundleProvider.getBundle(baseName, locale)` directly, construct/return a valid `ResourceBundle`, and handle errors, I/O, and caching appropriately. A provider can return `null` when it does not support the base name/locale.

## 5. Distinguishing from ResourceBundle.Control and Common Pitfalls

`ResourceBundle.Control` is an API for configuring bundle lookup in classpath/unnamed-module contexts. When code in a **named module** calls a `ResourceBundle.getBundle(..., ResourceBundle.Control)` overload, Java throws `UnsupportedOperationException`. Therefore, to deploy translations in separate modules, use `ResourceBundleProvider`'s `uses`/`provides` mechanism; do not copy classpath `Control.newBundle` examples directly into JPMS. This **does not mean** `ResourceBundle` or `.properties` files are obsolete.

| Symptom | Causes to check |
| --- | --- |
| `MissingResourceException` when calling `getBundle` | Wrong base name, wrong SPI naming convention, missing `uses`/`provides`, provider not resolved, `.properties` file missing from output, or provider always returning `null`. |
| `MissingResourceException` when calling `getString` | Missing key in the selected bundle and parent/fallback chain. |
| `ServiceConfigurationError` | Implementation could not be instantiated, does not properly implement the SPI, or `provides` declaration is wrong; inspect the root cause in the stack trace. |
| Right provider invoked, but resource not found | `toBundleName` mapped to the wrong name/package, file not packaged, or resource access restricted by module rules. |
| Two modules fail to resolve together | Possible **split package** if two modules share the same resource package; move resources into packages owned separately by each provider. |
| Unexpected locale or language returned | Check the passed `Locale`, default locale, candidate bundle order, and caching. |

Quick checklist when building a language module: (1) base name is a single consistent constant, (2) SPI name matches the convention exactly, (3) calling module declares `uses`, (4) translation module declares `provides` with a public implementation, (5) provider module is resolved at runtime, (6) resources are packaged with the right UTF-8 names, (7) test base locales, regional locales, missing keys, and fallback.

## 6. Self-Check Questions

1. For base name `com.shop.text.Labels`, what must the fully qualified name of the service interface be?  
   **Answer:** `com.shop.text.spi.LabelsProvider`.
2. If a provider only supports `Locale.FRENCH`, what should it return when asked for `Locale.JAPANESE`?  
   **Answer:** `null` so the search mechanism continues, rather than arbitrarily returning the French translation.
3. Why does the example place `Messages_fr.properties` in package `demo.fr` and override `toBundleName`?  
   **Answer:** to let translations live in an independent provider module, avoid a split package with `demo.app`, and map to the physical resource accurately.
4. What can happen if `--add-modules demo.fr` is omitted from the example's run command?  
   **Answer:** the provider module may not be resolved; `getBundle` fails to find the translation and may throw `MissingResourceException`.

## Official Documentation (Actively Maintained APIs)

- [`ResourceBundleProvider` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): SPI naming rules, `uses`/`provides` declarations, and `getBundle` contract.
- [`AbstractResourceBundleProvider` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/AbstractResourceBundleProvider.html): valid formats, `toBundleName` mapping, and finding resources inside the provider module.
- [`ResourceBundle` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): fallback, caching, and differences between named modules and the classpath.
- [`PropertyResourceBundle` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html): UTF-8 encoding and `.properties` file handling.