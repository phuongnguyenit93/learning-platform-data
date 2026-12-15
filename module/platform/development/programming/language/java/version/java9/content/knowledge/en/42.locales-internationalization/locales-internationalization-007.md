# ResourceBundle in Named Modules and Resource Access Control (JPMS)

## 1. Problem to Understand

Starting in Java 9 and still applying in modern Java versions, a **named module** (declared with `module-info.java`) enforces resource encapsulation boundaries. A `.properties` file placed on the module path is not automatically visible to all code in the application, even when modules share the same class loader.

`ResourceBundle` solves retrieving messages by `Locale`; JPMS decides which code can locate a bundle residing inside a module. Two separate questions must be answered:

1. **Who is making the call?** Code inside the same module that contains the bundle, or code in another module?
2. **Which access path is used?** `ResourceBundle.getBundle(...)` from the calling module, `getBundle(..., Module)` targeting a specified module, `Module.getResourceAsStream(...)`, or the `ResourceBundleProvider` service mechanism?

Goal: encapsulate bundles alongside their consuming code when appropriate; expose only the APIs or resources that truly need sharing; understand why a bundle can exist on disk yet lookup still reports it missing.

## 2. Bundles, Base Names, and Physical Paths

A bundle family may consist of:

~~~text
demo/catalog/i18n/Labels.properties
demo/catalog/i18n/Labels_vi.properties
demo/catalog/i18n/Labels_en.properties
demo/catalog/i18n/Labels_en_US.properties
~~~

- The **base name** used in Java is `demo.catalog.i18n.Labels`, without `.properties` or language suffixes.
- `Locale.forLanguageTag("vi")` searches for matching candidates such as `Labels_vi.properties`; `Locale.forLanguageTag("en-US")` prioritizes specific variants before more general ones.
- `Labels.properties` is the root bundle. Keys missing in a child bundle can be looked up along the parent bundle chain. If the key is absent across the search chain, `getString` throws `MissingResourceException`.
- If no translation is found for the requested locale, `getBundle` may try the process's default locale before falling back to the root bundle; therefore, do not infer from the `Locale` argument that the returned translation necessarily matches that locale. Use `bundle.getLocale()` to check which bundle was actually selected.
- In modern Java, `PropertyResourceBundle` reads `.properties` files using **UTF-8 by default** (with an ISO-8859-1 retry mechanism on invalid input). Save files consistently in UTF-8, especially for Vietnamese.

Dot-separated names in `getBundle` map to `/`-separated paths. The module name (`demo.catalog`) and the package containing the bundle (`demo.catalog.i18n`) are two independent concepts: do not prepend the module name onto the base name yourself.

## 3. Runnable Example: Bundle Used Within Its Own Named Module

This is the preferred approach when a module owns both its translations and the API returning messages. Other modules call the public API and do not need direct access to internal resource files.

Project structure:

~~~text
src/
  demo.catalog/
    module-info.java
    demo/catalog/api/Texts.java
    demo/catalog/i18n/Labels.properties
    demo/catalog/i18n/Labels_vi.properties
    demo/catalog/i18n/Labels_en.properties
  demo.app/
    module-info.java
    demo/app/Main.java
~~~

`src/demo.catalog/module-info.java`:

~~~java
module demo.catalog {
    exports demo.catalog.api;
}
~~~

`src/demo.catalog/demo/catalog/api/Texts.java`:

~~~java
package demo.catalog.api;

import java.util.Locale;
import java.util.ResourceBundle;

public final class Texts {
    private Texts() {}

    public static String greeting(Locale locale) {
        ResourceBundle bundle =
                ResourceBundle.getBundle("demo.catalog.i18n.Labels", locale);
        return bundle.getString("greeting");
    }
}
~~~

Three `.properties` files (UTF-8):

~~~properties
# Labels.properties
greeting=Hello (default)!
~~~

~~~properties
# Labels_vi.properties
greeting=Xin chào!
~~~

~~~properties
# Labels_en.properties
greeting=Hello!
~~~

`src/demo.app/module-info.java`:

~~~java
module demo.app {
    requires demo.catalog;
}
~~~

`src/demo.app/demo/app/Main.java`:

~~~java
package demo.app;

import demo.catalog.api.Texts;
import java.util.Locale;

public class Main {
    public static void main(String[] args) {
        System.out.println(Texts.greeting(Locale.forLanguageTag("vi")));
        System.out.println(Texts.greeting(Locale.ENGLISH));
    }
}
~~~

Compile (run from the directory containing `src`; each `javac` command below is a single line):

~~~bash
javac -encoding UTF-8 --module-source-path src -d mods src/demo.catalog/module-info.java src/demo.catalog/demo/catalog/api/Texts.java src/demo.app/module-info.java src/demo.app/demo/app/Main.java
mkdir -p mods/demo.catalog/demo/catalog/i18n
cp src/demo.catalog/demo/catalog/i18n/*.properties mods/demo.catalog/demo/catalog/i18n/
java --module-path mods -m demo.app/demo.app.Main
~~~

If using Windows PowerShell, replace just the `mkdir` and `cp` commands with:

~~~powershell
New-Item -ItemType Directory -Force mods/demo.catalog/demo/catalog/i18n | Out-Null
Copy-Item src/demo.catalog/demo/catalog/i18n/*.properties mods/demo.catalog/demo/catalog/i18n/
~~~

Output:

~~~text
Xin chào!
Hello!
~~~

**Why does this work?** `ResourceBundle.getBundle(String, Locale)` is called from `Texts`, which belongs to `demo.catalog`, so it looks up the bundle in the context of that module itself. `exports demo.catalog.api` only lets `demo.app` use the `Texts` type. There is no need to `exports` or `opens` the package containing translations just so `Texts` can read a bundle inside the same module.

Packaging note: `javac` only compiles Java code; `.properties` files must be copied/packaged into the output directory or JAR of the **right module**, preserving the package path. In Gradle/Maven, the build's resources configuration replaces manual copying.

## 4. `exports`, `opens`, and Resource Read Access Are Three Different Things

| Scenario | Appropriate access approach | Rule to remember |
| --- | --- | --- |
| Code uses its own module's bundle | `ResourceBundle.getBundle(baseName, locale)` | Looks up by caller module; usually no need to open the bundle package externally. |
| Another module only needs the messages | An exported Java API (`exports`), e.g., `Texts.greeting` | Translations remain an internal detail; consumers declare `requires` on the API module. |
| Another module needs to fetch a specific module's bundle directly | `ResourceBundle.getBundle(baseName, locale, module)` | Target module must be resolved; access is subject to resource encapsulation rules. |
| Another module needs to read an arbitrary file | `Module.getResourceAsStream("a/b/file.txt")` | Checks whether the package containing the resource is open to the calling module. |
| Multiple modules supply translations like plugins | `ResourceBundleProvider` + `uses`/`provides` | The service mechanism is the right sharing path for bundles distributed in provider modules. |

Distinguishing directives in `module-info.java`:

- `exports p;` allows modules reading this module to use **public types** in `p` at compile time and runtime. It **does not automatically open** `p` for encapsulated resource lookup.
- `opens p;` unconditionally opens `p` for deep runtime reflection and also grants access to resources in the package under `Module.getResourceAsStream` rules.
- `opens p to demo.consumer;` opens only to the specified module; appropriate when granting narrow access.
- `requires other.module;` establishes module readability; it **does not replace** `opens` on the module containing the resources.

Technical rule for `Module.getResourceAsStream`: if the resource path lies in **an actual package belonging to a named module**, a caller in another module can locate it only if the package is open at least to the caller. `.class` files are excluded from this resource encapsulation; resources at paths that do not correspond to a package in the module are likewise not encapsulated under that condition. Therefore, do not treat placing `.properties` in an arbitrary folder as an access-control boundary; to verify encapsulation, identify the module's actual packages.

**Common pitfall:** `ClassLoader.getResourceAsStream`/`getResource` only finds non-`.class` resources inside a named module's package when that package is **unconditionally** open, even when the call originates from the module itself. To read module resources, prefer APIs taking a `Module` or `Module.getResourceAsStream` instead of relying on `ClassLoader` search.

## 5. Direct Cross-Module Example: Opening the Package to the Caller

Suppose `demo.messages` contains `sample/pack/Labels_vi.properties` and a `Marker` class in the same package (so `sample.pack` is truly a package of the module).

`src/demo.messages/module-info.java`:

~~~java
module demo.messages {
    opens sample.pack to demo.consumer;
}
~~~

`src/demo.messages/sample/pack/Marker.java`:

~~~java
package sample.pack;

final class Marker {}
~~~

`src/demo.messages/sample/pack/Labels.properties`:

~~~properties
greeting=Hello
~~~

`src/demo.messages/sample/pack/Labels_vi.properties`:

~~~properties
greeting=Xin chao
~~~

`src/demo.consumer/module-info.java`:

~~~java
module demo.consumer {
    requires demo.messages;
}
~~~

`src/demo.consumer/consumer/Main.java`:

~~~java
package consumer;

import java.util.Locale;
import java.util.ResourceBundle;

public class Main {
    public static void main(String[] args) {
        Module source = ModuleLayer.boot()
                .findModule("demo.messages")
                .orElseThrow();

        ResourceBundle bundle = ResourceBundle.getBundle(
                "sample.pack.Labels",
                Locale.forLanguageTag("vi"),
                source
        );
        System.out.println(bundle.getString("greeting"));
    }
}
~~~

Compile both modules together, copy the resources, then run:

~~~bash
javac -encoding UTF-8 --module-source-path src -d mods src/demo.messages/module-info.java src/demo.messages/sample/pack/Marker.java src/demo.consumer/module-info.java src/demo.consumer/consumer/Main.java
mkdir -p mods/demo.messages/sample/pack
cp src/demo.messages/sample/pack/*.properties mods/demo.messages/sample/pack/
java --module-path mods -m demo.consumer/consumer.Main
~~~

Output:

~~~text
Xin chao
~~~

If you remove `opens sample.pack to demo.consumer;` in this example, the call from `demo.consumer` cannot see the bundle and may throw `MissingResourceException`. Adding `exports sample.pack;` **does not grant** that resource read access. If code in another module genuinely needs to call `getBundle(..., Module)` directly, open only the exact package to that specific module; do not open the entire module out of habit.

`ModuleLayer.boot().findModule(...)` only finds modules **already resolved** in the boot layer. In the example, `requires demo.messages` ensures the target module is present; a module name merely sitting on the module path without being resolved will not be loaded automatically by `findModule`.

For raw files not using `ResourceBundle`, the corresponding syntax is:

~~~java
// Illustrative snippet placed in code of a module granted read access.
Module source = ModuleLayer.boot().findModule("demo.messages").orElseThrow();
try (var in = source.getResourceAsStream("sample/pack/Labels_vi.properties")) {
    if (in == null) {
        throw new IllegalStateException("Resource khong duoc tim thay/truy cap");
    }
    // Read InputStream here; try-with-resources will close the stream.
}
~~~

`Module.getResourceAsStream` takes a **path** using `/`; `ResourceBundle.getBundle` takes a **base name** using `.`. The two APIs serve different needs: one fetches bytes, while the other selects translations/locales and looks up keys.

## 6. Bundle Located in Another Provider Module: `ResourceBundleProvider`

When a product splits translations across multiple modules (e.g., one provider per language), the current standard extension mechanism is `java.util.spi.ResourceBundleProvider` and `java.util.spi.AbstractResourceBundleProvider`. The service interface name must follow this convention:

~~~text
baseName:       demo.i18n.Labels
service type:   demo.i18n.spi.LabelsProvider
                └─ package of baseName + ".spi."
                   + simple name "Labels" + "Provider"
~~~

A minimal example consists of three modules:

**API module `demo.api`:**

~~~java
// module-info.java
module demo.api {
    exports demo.i18n.spi;
}
~~~

~~~java
// demo/i18n/spi/LabelsProvider.java
package demo.i18n.spi;

import java.util.spi.ResourceBundleProvider;

public interface LabelsProvider extends ResourceBundleProvider {}
~~~

**Translation module `demo.vi`:**

~~~java
// module-info.java
module demo.vi {
    requires demo.api;
    provides demo.i18n.spi.LabelsProvider
            with demo.vi.VietnameseLabels;
}
~~~

~~~java
// demo/vi/VietnameseLabels.java
package demo.vi;

import demo.i18n.spi.LabelsProvider;
import java.util.Locale;
import java.util.ResourceBundle;
import java.util.spi.AbstractResourceBundleProvider;

public final class VietnameseLabels
        extends AbstractResourceBundleProvider
        implements LabelsProvider {

    public VietnameseLabels() {
        super("java.properties");
    }

    @Override
    public ResourceBundle getBundle(String baseName, Locale locale) {
        if (!"vi".equals(locale.getLanguage())) {
            return null; // This provider does not support other locales.
        }
        return super.getBundle(baseName, locale);
    }
}
~~~

File `demo.vi/demo/i18n/Labels_vi.properties`:

~~~properties
hello=Xin chào từ nhà cung cấp!
~~~

**Consumer module `demo.client`:**

~~~java
// module-info.java
module demo.client {
    requires demo.api;
    uses demo.i18n.spi.LabelsProvider;
}
~~~

~~~java
// demo/client/Main.java
package demo.client;

import java.util.Locale;
import java.util.ResourceBundle;

public class Main {
    public static void main(String[] args) {
        ResourceBundle bundle = ResourceBundle.getBundle(
                "demo.i18n.Labels", Locale.forLanguageTag("vi"));
        System.out.println(bundle.getString("hello"));
    }
}
~~~

Organize the source files under `src/<module-name>/...` matching the paths listed above; compile the corresponding `module-info.java` and `.java` files using `javac --module-source-path src -d mods ...`, then copy `Labels_vi.properties` into `mods/demo.vi/demo/i18n/`. Run:

~~~bash
java --module-path mods -m demo.client/demo.client.Main
~~~

Output when the provider module is resolved and registered as a service:

~~~text
Xin chào từ nhà cung cấp!
~~~

Execution flow: `demo.client` declares `uses`, `demo.vi` declares `provides`; `ResourceBundle` locates the service by the exact name `LabelsProvider` and invokes the provider's `getBundle`. `AbstractResourceBundleProvider` reads the bundle residing inside **the provider's own module**. A provider that does not serve the requested locale can return `null` so the system tries another provider or an appropriate search path.

There is no need to `exports` the implementation package of `demo.vi` to the client. Choose the provider mechanism when translations are extension components loaded as services; for simple internal messages, the approach in section 3 requires less configuration.

## 7. Decision Flow and Practical Pitfalls

1. **Does the bundle belong to the same module as the calling code?** Use `ResourceBundle.getBundle(baseName, locale)`. Verify the base name and where the build copied `.properties`.
2. **Do external callers only need the translated result?** Expose a narrow public API via `exports`; keep the bundle internal like `Texts` in section 3.
3. **Must external callers read the bundle/file directly?** You can use `getBundle(..., Module)` or `Module.getResourceAsStream`; verify the target module is resolved and the package is open to the caller if resources are encapsulated. Avoid broad `opens` if only one consumer needs access.
4. **Do translation packs come from independent provider modules?** Design the service interface following `<base-package>.spi.<BaseName>Provider`; add `uses` in the consumer, `provides` in the provider, and verify service resolution at runtime.

Common pitfalls:

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `MissingResourceException` despite source file existing | Build failed to copy `.properties`, wrong base name, wrong module, encapsulated package | Check JAR/`mods`, exact name and path; check `opens` if reading externally. |
| `getString("x")` reports missing key | `x` is absent from the selected bundle and parent chain | Keep compatible key sets across languages; add the key to the root bundle. |
| Wrong language displayed | Fallback to the default locale occurred | Log `bundle.getLocale()` and add the needed translation. |
| `ClassLoader.getResourceAsStream(...)` returns `null` | Resource belongs to a named module package not unconditionally open | Use `Module.getResourceAsStream`/`ResourceBundle` with the right context; do not open packages broadly just to satisfy `ClassLoader`. |
| Has `requires`/`exports` yet resource is still invisible | Reading another module does not grant package-open access | Distinguish `requires`, `exports`, and `opens`; add `opens p to consumer` when needed. |
| Provider is never invoked | Interface name does not match `baseName`, missing `uses`/`provides`, or provider not resolved | Check module descriptors and module path; test with an actual launch. |
| Trying to use `ResourceBundle.Control` inside a named module | `getBundle(..., Control)` overloads are unsupported from named modules and throw `UnsupportedOperationException` | Use `Module`-accepting overloads or the `ResourceBundleProvider` model as appropriate. |

**On access control:** UI message bundles should not contain secrets. `opens` is a decision about runtime visibility of packages/resources, not an encryption or user identity control mechanism. Do not use `--add-opens` as a permanent configuration substitute for proper API/package design; it is a runtime environment override tool, not a fix for resource ownership modeling.

**On caching:** `ResourceBundle` caches bundles. Replacing a `.properties` file on disk inside a running process does not mean the next lookup will load the new content; test with a fresh launch when verifying packaged translations, or build a controlled reload mechanism if runtime updates are truly required.

## 8. Self-Check Questions

- If `demo.app` calls `Texts.greeting(...)` successfully, can `demo.app` read `demo.catalog.i18n.Labels` directly? **No, that does not follow**: permission to use a public API does not grant open access to a resource package.
- If `ResourceBundle.getBundle(..., Module)` throws `MissingResourceException`, does that guarantee the file does not exist? **No**: the file may be encapsulated, the module may be unresolved, the base name may be wrong, or the resource may not have been packaged by the build.
- When supporting an independent language in another module, should you `exports` the bundle package or use `ResourceBundleProvider`? **Prefer a provider** when it is genuinely a translation plugin architecture; `exports` does not replace service configuration.
- When printing Vietnamese text, must every character be converted to `\uXXXX`? **No**: UTF-8 `.properties` sources are the current standard practice.

## Official API Documentation

- [`ResourceBundle` — Resource Bundles and Named Modules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ResourceBundle.html)
- [`Module.getResourceAsStream` — resource encapsulation rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html#getResourceAsStream(java.lang.String))
- [`ClassLoader` — package opening conditions for resource lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html)
- [`ResourceBundleProvider` — SPI for bundles in provider modules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/ResourceBundleProvider.html)
- [`AbstractResourceBundleProvider` — helper for loading provider-internal bundles](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/AbstractResourceBundleProvider.html)
- [`PropertyResourceBundle` — properties file encoding rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PropertyResourceBundle.html)