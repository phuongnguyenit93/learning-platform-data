# Derived Names and the `Automatic-Module-Name` Attribute

When a JAR without `module-info.class` is placed on the module path, JPMS can treat that JAR as an automatic module. This module needs a name so other named modules can declare `requires`. The name can come from the `Automatic-Module-Name` manifest attribute; if the attribute is absent, the JDK derives a name from the JAR file name.

`Automatic-Module-Name` remains supported by current JDKs. It is a useful way for a library that cannot yet provide a module descriptor to still offer a stable module name for modular applications. This attribute only specifies the name; it does not turn the JAR into an explicit module and does not replace `module-info.java`.

## 1. Three cases for determining the module name

JPMS determines the name in the following order:

1. **JAR has `module-info.class`:** the name in the module descriptor is the module name. This is an explicit module.
2. **JAR lacks `module-info.class` but the manifest has `Automatic-Module-Name`:** the attribute value is the automatic module name.
3. **Neither descriptor nor attribute is present:** the JDK derives the name from the JAR file name.

The second and third cases both create an automatic module when the JAR is placed on the module path. Adding `Automatic-Module-Name` alone does not produce `requires`, `exports`, `opens`, `uses`, or `provides` declarations like a full module descriptor.

## 2. How the JDK derives a name from the JAR file name

The JDK normalizes the file name to produce a valid module name. In practice, the rules include these key steps:

1. Remove the `.jar` extension.
2. If the name has a version suffix consisting of `-` followed by a sequence starting with a digit and a dot or the end of the name, separate that suffix as the module version.
3. Replace non-alphanumeric characters with dots.
4. Collapse consecutive dots into a single dot and strip leading/trailing dots.
5. The resulting name must still consist of valid Java identifier components; otherwise, the JDK cannot create an automatic module.

Examples verified using `jar --describe-module` on JDK 24:

| JAR File Name | Automatic Module Name | Module Version |
| --- | --- | --- |
| `alpha-utils-1.2.3.jar` | `alpha.utils` | `1.2.3` |
| `my_library-2.0.jar` | `my.library` | `2.0` |
| `foo..bar-3.4.jar` | `foo.bar` | `3.4` |
| `foo-1.2.3-SNAPSHOT.jar` | `foo` | `1.2.3-SNAPSHOT` |

The version is displayed separately, for example `alpha.utils@1.2.3 automatic`; the `@1.2.3` part is not part of the module name that consumers use in `requires`.

### File names do not always yield a valid module name

Normalizing separators cannot fix every invalid name. For instance, `123-widget-1.0.jar` can produce a component `123`, starting with a digit; `foo-1x.jar` can produce a component `1x`. The JDK rejects such names when deriving a module descriptor.

JAR names can also vary by classifier, packaging method, or build conventions. If consumers rely on a derived name, renaming an artifact can accidentally change the module name and break the application's `requires` statement.

## 3. Using `Automatic-Module-Name` to keep the name stable

Place the `Automatic-Module-Name` attribute in the main attributes section of the manifest:

**`MANIFEST.MF`**

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.codec

```

The value must be a valid module name. Use a stable reverse-domain name such as `com.example.codec`; do not include the release version or the `.jar` suffix in the value.

Suppose the artifact is named `codec-5.2.jar` while the manifest declares `Automatic-Module-Name: com.example.codec`. The JDK uses `com.example.codec` as the module name. The version `5.2` can still be derived from the file name and displayed separately in the descriptor:

```text
No module descriptor found. Derived automatic module.

com.example.codec@5.2 automatic
requires java.base mandated
contains com.example.codec
```

Key point: the manifest attribute keeps the module name stable when the artifact name changes; it does not remove version metadata that can be derived from the JAR name.

## 4. Example: named module application using a JAR with `Automatic-Module-Name`

This example creates a library without `module-info.java`, sets its module name via the manifest, and uses the library from a named module.

**`library-src/com/example/codec/Codec.java`**

```java
package com.example.codec;

public final class Codec {
    public String encode(String value) {
        return "encoded:" + value;
    }
}
```

Compile the library and package the JAR:

```powershell
New-Item -ItemType Directory -Force lib-classes, lib | Out-Null
javac --release 17 -d lib-classes library-src/com/example/codec/Codec.java
jar --create --file lib/codec-5.2.jar --manifest MANIFEST.MF -C lib-classes .
```

**`consumer-src/com.example.consumer/module-info.java`**

```java
module com.example.consumer {
    requires com.example.codec;
}
```

**`consumer-src/com.example.consumer/com/example/consumer/Main.java`**

```java
package com.example.consumer;

import com.example.codec.Codec;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Codec().encode("hello"));
    }
}
```

Check the recognized module name:

```powershell
jar --describe-module --file lib/codec-5.2.jar
```

Compile and run the consumer on Windows PowerShell:

```powershell
javac --release 17 --module-path lib/codec-5.2.jar --module-source-path consumer-src -d out -m com.example.consumer
java --module-path "lib/codec-5.2.jar;out" -m com.example.consumer/com.example.consumer.Main
```

STDOUT:

```text
encoded:hello
```

The consumer uses `requires com.example.codec`, the name taken from the manifest. The consumer does not need to know that the artifact is currently named `codec-5.2.jar`, nor does it base `requires` on a package name or class name.

## 5. Verifying the name with JDK tools

`jar --describe-module` is the direct way to see how the JDK recognizes a JAR:

```powershell
jar --describe-module --file lib/codec-5.2.jar
```

For an automatic module, the output begins with `No module descriptor found. Derived automatic module.` followed by the name, version if present, the `automatic` modifier, and the contained packages.

If a JAR has an explicit module descriptor, the tool displays the name taken from `module-info.class`. Testing with a JAR containing both `module-info.class` and a manifest specifying a different name shows that the explicit name in the descriptor is used; `Automatic-Module-Name` does not override it.

Therefore, when transitioning a library from an automatic module to an explicit module, the name in `module-info.java` should retain the exact `Automatic-Module-Name` previously published. Changing the name at this step forces all consumers to modify `requires` and can cause resolution errors.

## 6. Automatic modules have broad access scope

An automatic module is a compatibility mechanism when placing an unmodularized JAR on the module path. In a JPMS configuration, an automatic module reads other modules and exports all of its own packages. This makes it easy for legacy libraries to be used from named modules without immediately declaring full boundaries.

This broad scope also means an automatic module does not provide the strong encapsulation of an explicit module. Consumers may accidentally depend on internal packages that the library never intended as API. When the library adds `module-info.class` and exports only public packages, those prior accesses may no longer compile or be permitted.

`Automatic-Module-Name` does not narrow these permissions. It only stabilizes module identity; declaring dependencies and package boundaries still requires an explicit module descriptor.

## 7. When to use and migration path

- **Use `Automatic-Module-Name`** when maintaining a JAR library that cannot yet ship `module-info.class`, while wanting consumers on the module path to have a stable name.
- **Use a fixed reverse-domain name** and preserve it across compatible releases; this name is part of the contract that consumers reference in `requires`.
- **Check with `jar --describe-module`** after every packaging run to catch unexpected derived names, malformed manifests, or unexpected detected versions.
- **Test consumers on the module path** rather than only testing execution on the classpath. The classpath places the JAR in the unnamed module; `Automatic-Module-Name` does not turn the classpath into named modules.
- **Migrate to an explicit module when ready:** add `module-info.java`, declare `requires`, `exports`, `uses`, and `provides` as needed; keep the module descriptor name matching the published automatic name.

A file-derived name should not be treated as a long-term contract for widely published libraries. A change in artifact naming conventions can change the module name even when source code and packages are unchanged. For libraries in transition, `Automatic-Module-Name` avoids that coupling; an explicit module descriptor completes the JPMS boundaries.

## 8. Common errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `module not found` when consumer uses `requires` | Name in `requires` does not match what the JDK recognizes, JAR is missing from the module path, or the manifest was not packaged properly. | Run `jar --describe-module`, inspect the manifest and module path. |
| Module name changes after version bump | Name was derived from the file name and artifact naming conventions changed. | Publish a stable `Automatic-Module-Name` or an explicit module descriptor. |
| `Invalid module name` | Normalized file name yields a component that is not a valid Java identifier. | Rename the artifact appropriately or declare a valid `Automatic-Module-Name`. |
| Manifest has the attribute, yet the name differs | JAR contains `module-info.class`, or the manifest attribute is not in the main section / missing from the final artifact. | Inspect the packaged JAR and run `jar --describe-module`. |
| Works on classpath but fails to resolve on module path | Classpath and module path follow different module rules; automatic modules are only created when the JAR is processed on the module path. | Re-check the module path, module name, and descriptor. |

## 9. Library release checklist

1. Choose a stable, valid, reverse-domain module name.
2. Put `Automatic-Module-Name` in the main section of the manifest if the JAR does not yet have `module-info.class`.
3. Verify the packaged artifact using `jar --describe-module`.
4. Compile a named module consumer with `requires` matching the exact name and run it on the module path.
5. Do not change a published module name without a compatibility plan for consumers.
6. When releasing an explicit module descriptor, keep the descriptor name matching the published automatic name and re-test exported packages.

A module name is the identity other modules use in `requires`. A file-derived name is convenient for transition but depends on artifact naming. `Automatic-Module-Name` provides a stable name for an unmodularized JAR; when the library is ready, `module-info.class` explicitly defines dependencies and access boundaries.