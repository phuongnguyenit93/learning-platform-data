# Verifying Permissions Across Same-Module, Cross-Module, Exported-Package, and Opened-Package Fixtures

## 1. Objectives and Context

This lesson belongs to the **Reflection Access Control** chapter of module **JAVA_VERSION_JAVA18**. Java 18 changed the internal JDK implementation of core reflection (JEP 416), yet the public contracts of `java.lang.reflect.Field`, `Constructor`, `AccessibleObject`, and the Java Platform Module System (JPMS) remain the foundation to verify on modern JDK versions.

The goal is to build **small, repeatable fixtures** to test each access boundary:

- Reading a `private` field via reflection from a **class in a different package but the same named module**.
- Reading a `public` field and attempting to open access to a `private` field in a **package `exports`ed** to another module.
- Performing deep reflection on a **package with `opens ... to ...`**.
- Observing a package that is **neither `exports`ed nor `opens`ed**, even though metadata can be retrieved via `Class.forName`.
- Recording results separately for `Field.canAccess`, `trySetAccessible`, `get`, and exceptions, rather than relying only on `getDeclaredField` succeeding.

**Version constraint:** The examples use supported public APIs running on JDK 18 or a compatible modern JDK. Do not use `sun.misc.Unsafe`, obsolete `--illegal-access` options, or tricks that break JDK encapsulation.

## 2. Properly Understanding the Three Permission Layers

Reflection and JPMS involve three distinct questions:

1. **Can metadata be found?** `Class.forName(...)`, `getDeclaredField(...)`, and `getDeclaredConstructor(...)` can return reflected objects even when calling code is not yet permitted to access the member.
2. **Is it accessible under normal Java rules?** `Field.get(...)`, `set(...)`, and `Constructor.newInstance(...)` check access if suppression of normal access checks has not been enabled.
3. **Is requesting deep reflection permitted?** `trySetAccessible()` attempts to enable `AccessibleObject` access-check suppression. Whether enabling succeeds depends on module location, visibility, and whether the package is opened to the calling module.

Two directives in `module-info.java` have different meanings:

| Directive | Primary Effect | When Another Module Wants to Read a `private` Field |
| --- | --- | --- |
| `exports p;` | Permits dependent reading modules to use `public` types and `public` members of package `p` under normal Java rules. | **Insufficient** to enable `trySetAccessible()` on a `private` field. |
| `opens p to m;` | Permits module `m` to use deep reflection into package `p`. | Can call `trySetAccessible()` on a `private` field when other API conditions are valid. |
| Neither `exports` nor `opens` | Keeps the package concealed from other modules. | Cannot unilaterally enable access to members via `trySetAccessible()`. |

Notes:

- `opens` **does not** substitute for `exports` for importing and directly using types in another module's source code.
- `exports` **does not** permit automatic reflective access to `private` members.
- Within the **same named module**, `trySetAccessible()` can enable access for `private` members of classes in that module, even when the two classes reside in different packages. Being in the same module does not make `private` access valid in ordinary Java syntax.
- To directly use a `public` type from another module, the calling module needs a read relationship (e.g., `requires demo.target;`) and an appropriately exported package.

## 3. Fixture Matrix to Verify

We use two named modules: `demo.target` holds the fixtures and `demo.probe` is the caller from another module.

| Fixture and Location | Module Performing Check | Tested Member | Expectation |
| --- | --- | --- | --- |
| `LocalFixture` in internal package | **Same `demo.target`**, different package | `private secret` | Initial `get` denied; `trySetAccessible() == true`. |
| `ExportedFixture` in `demo.target.api` (exported) | `demo.probe` | `public publicValue` | Direct read via `Field.get` succeeds. |
| `ExportedFixture` | `demo.probe` | `private secret` | `trySetAccessible() == false` if package is only exported. |
| `OpenFixture` in `demo.target.open` (opened specifically to `demo.probe`) | `demo.probe` | Constructor and `private secret` | `trySetAccessible() == true`; can instantiate and read field via reflection. |
| `ClosedFixture` in `demo.target.closed` | `demo.probe` | Constructor and `private secret` | `trySetAccessible() == false`. |

These predictions assume running the commands in this lesson, module descriptors exactly as provided, no extra `--add-opens`, and no special permission-granting mechanisms from the environment.

## 4. Source Code Structure

Create the files according to the tree below, right under the practice directory:

```text
src/
├── demo.target/
│   ├── module-info.java
│   └── demo/target/
│       ├── api/ExportedFixture.java
│       ├── open/OpenFixture.java
│       ├── closed/ClosedFixture.java
│       ├── internal/LocalFixture.java
│       └── local/SameModuleProbe.java
└── demo.probe/
    ├── module-info.java
    └── demo/probe/CrossModuleProbe.java
```

### 4.1. Fixture-Containing Module

File `src/demo.target/module-info.java`:

```java
module demo.target {
    exports demo.target.api;
    opens demo.target.open to demo.probe;
}
```

Here:

- `demo.target.api` is exported, letting `demo.probe` use `public` classes directly.
- `demo.target.open` is opened only to `demo.probe`; it is not exported.
- `demo.target.internal` and `demo.target.closed` are neither exported nor opened. They share the same module definition, yet are observed from two different sides.

File `src/demo.target/demo/target/internal/LocalFixture.java`:

```java
package demo.target.internal;

public final class LocalFixture {
    private String secret = "same-module";

    public LocalFixture() {
    }
}
```

File `src/demo.target/demo/target/api/ExportedFixture.java`:

```java
package demo.target.api;

public final class ExportedFixture {
    public String publicValue = "exported-public";
    private String secret = "exported-private";

    public ExportedFixture() {
    }
}
```

File `src/demo.target/demo/target/open/OpenFixture.java`:

```java
package demo.target.open;

public final class OpenFixture {
    private String secret = "opened-private";

    public OpenFixture() {
    }
}
```

File `src/demo.target/demo/target/closed/ClosedFixture.java`:

```java
package demo.target.closed;

public final class ClosedFixture {
    private String secret = "closed-private";

    public ClosedFixture() {
    }
}
```

All `secret` fields in the example are intentionally **not `final`** so the test measures only access rights. The contract for writing to `final` fields has separate restrictions on modern JDKs and should not be mixed into this test.

### 4.2. Probe in a Different Package Within the Same Module

File `src/demo.target/demo/target/local/SameModuleProbe.java`:

```java
package demo.target.local;

import demo.target.internal.LocalFixture;
import java.lang.reflect.Field;

public final class SameModuleProbe {
    public static void main(String[] args) throws ReflectiveOperationException {
        LocalFixture fixture = new LocalFixture();
        Field field = LocalFixture.class.getDeclaredField("secret");

        System.out.println("same/private canAccess before: "
                + field.canAccess(fixture));

        try {
            field.get(fixture);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("same/private direct: IllegalAccessException");
        }

        boolean enabled = field.trySetAccessible();
        System.out.println("same/private trySetAccessible: " + enabled);

        if (enabled) {
            System.out.println("same/private value: " + field.get(fixture));
            field.set(fixture, "updated-in-same-module");
            System.out.println("same/private updated: " + field.get(fixture));
        }
    }
}
```

`SameModuleProbe` and `LocalFixture` reside in different packages yet inside the same `demo.target` module. Because `secret` is `private`, the initial `get` call does not pass normal access checks. `trySetAccessible()` succeeds because the calling module and the field-declaring module are the same.

`LocalFixture` not belonging to an exported package **does not prevent** code in the same module from importing and using this `public` class.

### 4.3. Probe from Another Module

File `src/demo.probe/module-info.java`:

```java
module demo.probe {
    requires demo.target;
}
```

File `src/demo.probe/demo/probe/CrossModuleProbe.java`:

```java
package demo.probe;

import demo.target.api.ExportedFixture;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;

public final class CrossModuleProbe {
    public static void main(String[] args) throws ReflectiveOperationException {
        System.out.println("Target module resolved: "
                + ModuleLayer.boot().findModule("demo.target").isPresent());

        // Public API package: exported but not opened.
        ExportedFixture exported = new ExportedFixture();
        Field exportedPublic =
                ExportedFixture.class.getDeclaredField("publicValue");
        Field exportedPrivate =
                ExportedFixture.class.getDeclaredField("secret");

        System.out.println("export/public canAccess: "
                + exportedPublic.canAccess(exported));
        System.out.println("export/public value: "
                + exportedPublic.get(exported));

        System.out.println("export/private canAccess: "
                + exportedPrivate.canAccess(exported));
        try {
            exportedPrivate.get(exported);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("export/private direct: IllegalAccessException");
        }

        boolean exportedEnabled = exportedPrivate.trySetAccessible();
        System.out.println("export/private trySetAccessible: "
                + exportedEnabled);
        if (exportedEnabled) {
            System.out.println("export/private value: "
                    + exportedPrivate.get(exported));
        }

        // Opened-only package: use class name, no direct import.
        Class<?> openedClass =
                Class.forName("demo.target.open.OpenFixture");
        Constructor<?> openedCtor = openedClass.getDeclaredConstructor();
        boolean ctorEnabled = openedCtor.trySetAccessible();
        System.out.println("open/ctor trySetAccessible: " + ctorEnabled);
        if (!ctorEnabled) {
            throw new AssertionError("Expected opened constructor access");
        }

        Object opened = openedCtor.newInstance();
        Field openedPrivate = openedClass.getDeclaredField("secret");
        System.out.println("open/private canAccess before: "
                + openedPrivate.canAccess(opened));
        boolean openedEnabled = openedPrivate.trySetAccessible();
        System.out.println("open/private trySetAccessible: " + openedEnabled);
        if (openedEnabled) {
            System.out.println("open/private value: "
                    + openedPrivate.get(opened));
            openedPrivate.set(opened, "updated-across-modules");
            System.out.println("open/private updated: "
                    + openedPrivate.get(opened));
        }

        // Neither exported nor opened package: metadata is visible,
        // but accessing members is not automatically permitted.
        Class<?> closedClass =
                Class.forName("demo.target.closed.ClosedFixture");
        Constructor<?> closedCtor = closedClass.getDeclaredConstructor();
        System.out.println("closed/ctor trySetAccessible: "
                + closedCtor.trySetAccessible());
        Field closedPrivate = closedClass.getDeclaredField("secret");
        System.out.println("closed/private trySetAccessible: "
                + closedPrivate.trySetAccessible());
    }
}
```

In this snippet, `demo.probe` only imports `demo.target.api.ExportedFixture` because that package is exported. Classes in packages `open` and `closed` are looked up by name via `Class.forName`, allowing us to test retrieving metadata and opening access via reflection without depending on compile-time importing.

`getDeclaredConstructor` and `getDeclaredField` can return metadata even when `trySetAccessible` is not allowed. That is the exact point to observe, rather than assuming finding metadata means `get` or `newInstance` will succeed.

## 5. Compiling and Running on a Real JDK

Check the active toolchain:

```shell
java -version
javac -version
```

From the directory containing `src`, compile both named modules simultaneously:

```shell
javac --module-source-path src -d mods -m demo.target,demo.probe
```

Run the **same-module** probe:

```shell
java --module-path mods --module demo.target/demo.target.local.SameModuleProbe
```

Expected output markers:

```text
same/private canAccess before: false
same/private direct: IllegalAccessException
same/private trySetAccessible: true
same/private value: same-module
same/private updated: updated-in-same-module
```

Run the **cross-module** probe:

```shell
java --module-path mods --show-module-resolution --module demo.probe/demo.probe.CrossModuleProbe
```

Expected output markers when using the lesson's descriptors:

```text
Target module resolved: true
export/public canAccess: true
export/public value: exported-public
export/private canAccess: false
export/private direct: IllegalAccessException
export/private trySetAccessible: false
open/ctor trySetAccessible: true
open/private canAccess before: false
open/private trySetAccessible: true
open/private value: opened-private
open/private updated: updated-across-modules
closed/ctor trySetAccessible: false
closed/private trySetAccessible: false
```

`--show-module-resolution` prints extra lines describing resolved modules, so full output may be longer than the example. Those logs confirm module participation; the `canAccess`/`trySetAccessible` lines confirm **specific member permissions**.

All commands fit on a single line and work in PowerShell or equivalent terminals. If the terminal reports `demo.target` or `demo.probe` not found, verify module names, `src` layout, compilation output in `mods`, and `java --module-path`.

## 6. Analyzing Each Result and Scope of Application

### 6.1. Same Module Does Not Mean Automatic Bypass of `private`

In `SameModuleProbe`, `field.get(fixture)` is initially denied because the calling class and declaring class are two distinct classes in different packages. Once `trySetAccessible()` returns `true`, subsequent `get` and `set` operations using that same `Field` have suppression of normal access checks enabled.

This is supported behavior for classes in the same module; adding `exports demo.target.internal` is not required to read from `demo.target.local`.

### 6.2. Export Grants Public API Access; Private Remains Protected

In `CrossModuleProbe`, the calling module has `requires demo.target`. Because `demo.target.api` is exported, `ExportedFixture` and `publicValue` can be used via Java syntax and reflection.

Conversely, `private secret` in the same class is not exposed by `exports`; `trySetAccessible()` returns `false` when the package is not opened to the calling module.

A `public` field inside a `public` class in an exported package can be read with `get` without needing `trySetAccessible`. Using reflection does not automatically create a need to open packages for every operation.

### 6.3. Opens Grants Deep Reflection to the Exact Target Module

The declaration:

```java
opens demo.target.open to demo.probe;
```

permits code in `demo.probe` to request access-check suppression for constructors and fields of classes in this package, as shown by `trySetAccessible()` on the constructor and `private secret`.

Writing `import demo.target.open.OpenFixture;` in `demo.probe`'s code will fail compilation because the package is not exported. The example intentionally uses `Class.forName` to demonstrate the difference between **compile-time type-name access** and **runtime deep reflection**.

### 6.4. Closed Packages Can Still Return Metadata

In `demo.target.closed`, `Class.forName` can find the class and `getDeclaredField("secret")` can return a `Field` once the module is resolved and the class loader locates the class. Yet in this test, the package is neither exported nor opened, so another module cannot unilaterally enable access to its constructor and private field: `trySetAccessible()` returns `false`.

Do not confuse `ClassNotFoundException` (cannot find the class) with `IllegalAccessException` (not permitted to access the member) or `trySetAccessible() == false` (not permitted to enable access-check suppression). Those are distinct stages.

## 7. Changing Exactly One Condition: Opening the Exported Package via a JVM Argument

You can perform **a comparison run** after saving the baseline output:

```shell
java --module-path mods --add-opens demo.target/demo.target.api=demo.probe --module demo.probe/demo.probe.CrossModuleProbe
```

Now `demo.target.api` is additionally opened to `demo.probe` **in that process**, so the `export/private trySetAccessible` line can flip from `false` to `true`, and the program prints `export/private value` as well.

Scope notes:

- `--add-opens` serves configuration verification or integration when necessary. For code you control, prefer an explicit scoped `opens ... to ...` in the module descriptor.
- Opening `demo.target.api` **does not** simultaneously open `demo.target.closed`.
- `--add-exports` only affects accessibility of public types/members under export rules; it is not equivalent to `--add-opens` for `private` fields.
- If running tests in an IDE, Maven, or another deployment environment, record the exact module path and JVM options of the test process. Conclusions based on one shell with `--add-opens` do not represent every environment.

This is also how to build an integration test: launch each configuration in a fresh JVM, assert boolean and exception lines, and compare across configurations.

## 8. `canAccess`, `trySetAccessible`, and `setAccessible`: Using Each for Its Intended Purpose

| API | What to Know | Relevant Result |
| --- | --- | --- |
| `field.canAccess(receiver)` | Checks whether **the current caller** can access the specified field; also considers whether suppression is enabled on `Field`. | Returns `boolean`; an invalid receiver can cause `IllegalArgumentException`. |
| `field.trySetAccessible()` | Attempts to enable the flag suppressing normal access checks; subject to module, visibility, and deep reflection rules. | `true` when enabled, `false` when JPMS disallows enabling. |
| `field.setAccessible(true)` | Requests enabling the same mode, yet signals an error if the module disallows it. | Can throw `java.lang.reflect.InaccessibleObjectException`. |
| `field.get(receiver)` / `field.set(receiver, value)` | Actual operation on the member, including permission checks and receiver/value types. | Can throw `IllegalAccessException`, `IllegalArgumentException`, `NullPointerException` depending on cause. |

`canAccess` answers about access **at the time of invocation**. Provide the right receiver: an instance field requires a properly typed object, a static field requires `null`. A wrong receiver is not a valid test of `exports` or `opens`.

`trySetAccessible` does not alter `module-info.java`; it only updates the access-check suppression state of the used `AccessibleObject` when permitted. Nor does it guarantee every write is valid: data-type rules, `final` fields, and JVM invariants remain in force.

## 9. Special Note on `final` and Modern API Limits

To keep this lesson's matrix stable, all fields tested for writing are non-final fields. For `final`, especially `static final`, record fields, and certain special JVM structures, reflective writes face dedicated restrictions. A `Field` may be readable via `trySetAccessible()` yet `set` still be rejected.

Therefore:

- Use reflection to read metadata or perform clearly documented API operations when justified.
- Do not infer from `trySetAccessible() == true` that every `final` field can be modified.
- Avoid relying on mutating immutable state when designing production features or test cases.

Exact restrictions can vary across modern JDK versions; consult the `Field.set`/`AccessibleObject` Javadoc for **the exact JDK running** before writing code that depends on `final`.

## 10. Troubleshooting Common Errors

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| `package demo.target.open is not visible` on import | Package is only `opens`ed, not `exports`ed to normal Java code. | Use `Class.forName` in the reflection test or export the API appropriately if design truly requires importing. |
| `NoSuchFieldException` | Wrong field name, field is on a superclass while using `getDeclaredField`, or no such declaration. | Verify field name and declaring class. |
| `IllegalAccessException` from `Field.get` | Caller lacks normal access rights; appropriate reflective access not enabled. | Check `canAccess`, `trySetAccessible`, `module-info.java`. |
| `trySetAccessible() == false` | Caller from another module lacks access conditions or package is not opened in the right place. | Confirm caller module, `opens ... to ...`, check `--add-opens`. |
| `InaccessibleObjectException` from `setAccessible(true)` | JPMS denies opening access. | Prefer `trySetAccessible` to verify accessibility and adjust design/config appropriately. |
| `IllegalArgumentException` from `canAccess` or `get`/`set` | Wrong receiver kind; `canAccess(null)` for instance field or `canAccess(nonNull)` for static field; `set` may also receive wrong value type. | Check field kind, actual receiver, and value type. |
| `NullPointerException` from `get`/`set` | Calling `get(null)` or `set(null, value)` on an instance field. | Pass a non-`null`, properly typed receiver. |
| `ClassNotFoundException` | Wrong class name or class loader/module path lacks the target module. | Check compilation, binary class name, and module resolution. |
| `Module ... not found` | Missing module on module path or wrong module name. | Check `javac`, `java --module-path mods`, and `requires`. |

In real environments, save `java -version`, the full run command, and the relevant descriptors of both modules. If results differ from the matrix, check JVM options, JDK version, build setup, and class loaders first before assuming the reflection contract changed.

## 11. Exercises and Self-Check Questions

### Exercises

1. Run both `SameModuleProbe` and `CrossModuleProbe`; record `canAccess`, `trySetAccessible`, and corresponding exceptions.
2. Replace `opens demo.target.open to demo.probe;` with `exports demo.target.open;` in the fixture, recompile, and re-run. Explain why exporting alone does not open access to `private` fields.
3. Restore the original descriptor, then use `--add-opens demo.target/demo.target.api=demo.probe` and compare the exact `export/private trySetAccessible` line between the two runs.
4. Add a caller class inside the same `demo.target` in a different package to test `LocalFixture`; confirm there is no need to export an internal package to its own module.
5. Try calling `setAccessible(true)` on `exportedPrivate` when the package is only exported. Record the exception class (if any) and explain the outcome via JPMS.

### Questions

**1. Why does `getDeclaredField("secret")` succeeding not mean `get` is permitted?**

Because retrieving metadata and accessing the value are two different steps. Accessing the value must satisfy Java rules or be permitted to enable suppression of normal access checks.

**2. Within the same module, can every private field be read immediately via `Field.get`?**

No. If the caller lacks normal Java access to the private field, a valid step like `trySetAccessible()` is needed. Within the same module, this step is usually permitted under the `AccessibleObject` contract.

**3. How do `exports` and `opens` differ in this lesson?**

`exports` permits using public APIs from other modules that have read access; `opens` permits deep reflection by the module opened to, including non-public members, under current API limits.

**4. Can an `opens`-only package be imported directly by another module?**

Not solely via `opens`. Using types as normal Java APIs requires appropriate `exports` and a module read relationship. The purpose of `opens` is reflection.

**5. Should you configure `--add-opens` for all packages just to make all tests pass?**

No. Identify which APIs genuinely require deep reflection, open only the right packages to the right modules, and keep denied cases to verify access boundaries.

## References

- Java SE API — `AccessibleObject` and `trySetAccessible`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html
- Java SE API — `Field`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html
- Java SE API — `Constructor`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Constructor.html
- Java Language Specification — Module Declarations: https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7
- OpenJDK JEP 416 — *Reimplement Core Reflection with Method Handles*: https://openjdk.org/jeps/416

The Java SE 25 links are for referencing public APIs on modern JDKs. When verifying a specific environment, consult the documentation matching **the exact JDK version actually running the application**.
