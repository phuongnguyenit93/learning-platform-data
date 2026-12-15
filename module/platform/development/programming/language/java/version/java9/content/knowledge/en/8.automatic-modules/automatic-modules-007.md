# Avoiding Dependency on Names Derived from JAR File Names

When a JAR without `module-info.class` is placed on the module path, JPMS can treat it as an automatic module. If the manifest does not declare `Automatic-Module-Name`, the JDK derives the module name from the JAR file name. This name can change when the build system renames the artifact, adds a classifier, or adjusts release conventions. Any named module declaring `requires` on the old name may no longer be able to resolve the dependency.

For libraries not yet ready for an explicit module descriptor, the right approach is to publish a stable name using `Automatic-Module-Name`. Consumers then depend on the module name chosen as a contract, rather than depending on how the artifact is named in each build.

## 1. Module name and JAR file name are two different things

A library can have several identities:

- **Artifact file name:** for example `codec-1.0.jar`, `codec-1.0-sources.jar`, or `codec-1.0-linux.jar`.
- **Artifact coordinates:** group, artifact, and version used by Maven/Gradle repositories.
- **Java package name:** for example `com.example.codec`.
- **JPMS module name:** the name used in `requires`, for example `com.example.codec`.

These names are related by convention but are not automatically identical. Package `com.example.codec` does not force the module name to be `com.example.codec`; Maven coordinates do not determine the module name either. For an automatic module, the default name is derived from the JAR name according to JDK rules.

For example, a library published as `codec-utils-1.0.jar` may be recognized as `codec.utils`. If the pipeline changes the artifact to `codec-core-1.0.jar`, the derived name can become `codec.core`, even though packages and source code have not changed. Consumers declaring `requires codec.utils` will not find the old module when only the new artifact is present.

## 2. Why do derived names easily cause compatibility failures?

A derived name depends on artifact naming conventions, whereas `requires` is part of the consumer's module descriptor. Several packaging changes can change the name:

- Changing `artifactId` or the JAR file name.
- Adding or removing classifiers such as `core`, `client`, `all`, or `platform`.
- Changing hyphens, underscores, or other separators such that the normalized name differs.
- Changing release conventions or naming patterns in the pipeline.

The JDK may strip the version segment from the JAR name and normalize separators into dots. Therefore, do not guess the module name from the file name; verify it with `jar --describe-module`. A derived name can also be invalid if a component starts with a digit or fails Java identifier rules.

The version shown after `@`, for example `codec.utils@1.0 automatic`, is module version metadata. Consumers still write `requires codec.utils;`; JPMS does not use versions in `requires` as a dependency version selector. Placing two versions of the same module name on one module path does not create a version-selection mechanism.

## 3. Publishing a stable name with `Automatic-Module-Name`

For a JAR without `module-info.class`, place the `Automatic-Module-Name` attribute in the main attributes of the manifest:

**`MANIFEST.MF`**

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.codec

```

Choose a valid, stable name following reverse-domain conventions. Do not include a version, classifier, or `.jar` extension in the name. This name will be used by named modules in `requires` and must stay consistent across compatible releases.

When a JAR has this attribute and lacks a module descriptor, the JDK uses the manifest value as the automatic module name, even when the file name changes. The version can still be detected separately from the file name:

```text
No module descriptor found. Derived automatic module.

com.example.codec@1.0 automatic
requires java.base mandated
contains com.example.codec
```

`Automatic-Module-Name` only stabilizes module identity. The JAR remains an automatic module: it reads other modules and exports its own packages per automatic module rules. This attribute does not produce an explicit list of `requires`, `exports`, `opens`, `uses`, or `provides`.

## 4. Verification example: renaming the artifact while preserving module name

This example creates a library without `module-info.java`, declares the module name in the manifest, and copies the JAR to a different artifact name. The consumer compiles against the first artifact and runs against the renamed artifact.

**`library-src/com/example/codec/Codec.java`**

```java
package com.example.codec;

public final class Codec {
    public String encode(String value) {
        return "encoded:" + value;
    }
}
```

Compile the library:

```powershell
New-Item -ItemType Directory -Force lib-classes, lib | Out-Null
javac --release 17 -d lib-classes library-src/com/example/codec/Codec.java
```

Set the module name in the manifest and create the artifacts:

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.codec

```

```powershell
jar --create --file lib/codec-1.0.jar --manifest MANIFEST.MF -C lib-classes .
Copy-Item -LiteralPath lib/codec-1.0.jar -Destination lib/codec-renamed-1.0.jar
jar --describe-module --file lib/codec-1.0.jar
jar --describe-module --file lib/codec-renamed-1.0.jar
```

Both artifacts are recognized as `com.example.codec@1.0 automatic`, despite having different file names.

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

Compile the consumer with the first JAR, then run with the renamed JAR:

```powershell
javac --release 17 --module-path lib/codec-1.0.jar --module-source-path consumer-src -d out -m com.example.consumer
java --module-path "lib/codec-renamed-1.0.jar;out" -m com.example.consumer/com.example.consumer.Main
```

STDOUT:

```text
encoded:hello
```

The consumer only depends on the module name `com.example.codec`. It does not need to change `requires` when the artifact is renamed from `codec-1.0.jar` to `codec-renamed-1.0.jar`.

## 5. Comparison with a JAR lacking a stable name

If the `Automatic-Module-Name` attribute is omitted, the same library may be recognized by file name:

```powershell
jar --create --file lib/codec-utils-1.0.jar -C lib-classes .
Copy-Item -LiteralPath lib/codec-utils-1.0.jar -Destination lib/codec-core-1.0.jar
jar --describe-module --file lib/codec-utils-1.0.jar
jar --describe-module --file lib/codec-core-1.0.jar
```

The JDK will derive two different names, corresponding to `codec.utils@1.0 automatic` and `codec.core@1.0 automatic`. If the consumer declares `requires codec.utils` while runtime only provides `codec-core-1.0.jar`, resolution fails with an error saying module `codec.utils` was not found.

This shows that a derived name is a byproduct of packaging. A file name change can alter the module contract without any change in library source code.

## 6. Integrating the attribute into the build process

Do not merely edit a single JAR file's manifest manually after building, because the next build can overwrite the change. Configure the attribute in packaging settings so every released artifact receives the same name.

With Gradle Kotlin DSL in `build.gradle.kts`:

```kotlin
tasks.jar {
    manifest {
        attributes["Automatic-Module-Name"] = "com.example.codec"
    }
}
```

With Maven, configure `maven-jar-plugin` to write the attribute into the JAR manifest:

```xml
<plugin>
    <artifactId>maven-jar-plugin</artifactId>
    <configuration>
        <archive>
            <manifestEntries>
                <Automatic-Module-Name>com.example.codec</Automatic-Module-Name>
            </manifestEntries>
        </archive>
    </configuration>
</plugin>
```

In the release pipeline, verify the final artifact instead of solely trusting build configuration. You can run `jar --describe-module --file path/to/library.jar` to confirm the name actually recognized by the JDK.

## 7. Transitioning from an automatic module to an explicit module

`Automatic-Module-Name` is a useful bridge when a library lacks a module descriptor. When the library is ready to be modularized, add `module-info.java` and preserve the exact published name:

```java
module com.example.codec {
    exports com.example.codec;
}
```

When the JAR contains `module-info.class`, the name in the descriptor determines the module name; `Automatic-Module-Name` in the manifest does not override the descriptor. Therefore, the new explicit name must match the previously used automatic name if you want consumers to keep `requires com.example.codec;` unchanged.

Moving to an explicit module also requires reviewing which packages consumers are using. Automatic modules export all packages; explicit modules only allow access through exported packages. Publish intentional APIs and test consumers before releasing to avoid exposing or accidentally closing a package that users depend on.

## 8. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `module not found` after renaming JAR | Consumer requires the old derived name, while the new JAR has a different module name. | Add a stable `Automatic-Module-Name` and republish; test consumers on the module path. |
| `Invalid module name` | Name derived from file name does not form valid Java identifier components. | Use an appropriate artifact name or declare a valid `Automatic-Module-Name`. |
| Different artifacts share the same module name | File name normalization produces colliding names. | Choose a unique, clear, stable module name; check the entire module path. |
| `Automatic-Module-Name` has no effect | JAR actually has `module-info.class`, manifest is not in the final artifact, or consumer is running on the classpath. | Inspect the JAR's manifest and descriptor with `jar --describe-module`; verify the JAR is on the module path. |
| Switching to explicit module causes consumer access errors | New descriptor does not export a package the consumer previously accessed via the automatic module. | Define the public API, export needed packages, and test compatibility. |

Do not assume a package name, Maven `artifactId`, or JAR name equals the module name. Those values might happen to match in one build with no guarantee they will always match.

## 9. Pre-release checklist

1. Choose a stable, valid module name containing no version/classifier.
2. Put `Automatic-Module-Name` in the manifest's main attributes if the artifact lacks `module-info.class`.
3. Verify every classifier or artifact variant to be supported uses the expected module name.
4. Run `jar --describe-module` on the packaged JAR in the pipeline.
5. Compile and run a named consumer with `requires` matching the published module name.
6. When renaming the artifact, test the consumer without editing `requires`.
7. When adding an explicit descriptor, keep the same module name and re-verify exported packages.

Avoid relying on names derived from JAR file names by publishing a stable module name. `Automatic-Module-Name` keeps the `requires` contract independent of how builds name artifacts; when the library is ready, an explicit module descriptor continues to preserve that identity and clearly defines API boundaries.