# Access Restrictions for Non-`exports` and Non-`opens` Packages with `MethodHandles.Lookup`

## 1. The problem to understand

Since Java 9, the **Java Platform Module System (JPMS)** allows a **named module** to explicitly specify which packages are exposed to other modules via `exports` and which packages allow **deep reflection** via `opens`. These boundaries remain the active protection mechanism on JDK 17, 21, 25, and newer releases.

For `java.lang.invoke.MethodHandles.Lookup`, access rights are not determined solely by whether a class or method carries `public`. When code in **module `m.client`** tries to obtain a `MethodHandle` to invoke a member of a class in **module `m.library`**, the JVM evaluates **simultaneously**:

1. **Module readability**: does `m.client` read `m.library`?
2. **Is the package exported or opened?** And to which modules is that access granted?
3. **Does the class/member have an appropriate modifier?** `public`, `protected`, package-private, or `private`?
4. **Which access modes does the `Lookup` carry?** A low-privilege `Lookup` cannot access beyond the privileges it holds.
5. **The kind of access requested**: calling a `public` member via `findStatic/findVirtual` differs from obtaining a `private Lookup` via `MethodHandles.privateLookupIn`.

**Core message:**

> A `public` class in a package not `exports`-ed to the caller **does not automatically become a cross-module public API**. And `exports`-ing a package **is not equivalent to `opens`**: export enables public access under module rules; open enables deep reflection, including requesting a `private Lookup` when all conditions are satisfied.

This lesson uses two independent **named modules**, run three times with **no flags**, `--add-exports`, and `--add-opens` to prove the difference with real output. All demo source is compatible with **Java 17+**, without incubator APIs, `sun.misc.Unsafe`, `IMPL_LOOKUP`, or obsolete access-bypass tricks.

## 2. Distinguishing four concepts: `requires`, `exports`, `opens`, `Lookup`

### 2.1. `requires`: ability to read another module

Example descriptor of a client:

```java
module m.client {
    requires m.library;
}
```

This creates the relationship **`m.client` reads `m.library`**. However, **`requires` does not export any package of `m.library`**. If the library keeps a package concealed, adding `requires` alone is not enough to import/call APIs in that package.

At runtime:

```java
boolean canRead = ClientClass.class.getModule()
        .canRead(TargetClass.class.getModule());
```

This is a **snippet** assuming two classes already accessible in context; it reports a module relationship, **not** proof by itself that a package has been exported/opened.

### 2.2. `exports`: API for ordinary Java access

In the library's `module-info.java`:

```java
module m.library {
    exports lib.api;
}
```

`lib.api` can be used by code in modules reading `m.library` under normal rules, **for accessible public types/public members**. `exports` does not turn `private` methods or package-private classes into public ones.

Export targets can be restricted:

```java
exports lib.api to m.client;
```

This is a **qualified export**: only the named modules receive exports of that package under module policy. The module name must match the actual module, not the JAR name or consumer package name.

### 2.3. `opens`: enabling deep reflection

Example:

```java
module m.library {
    opens lib.model to m.client;
}
```

Package `lib.model` **does not necessarily appear as a public API when compiling client code**. Yet it is **opened at runtime to `m.client`** so that appropriate reflection APIs can inspect/access non-public members.

Per the `MethodHandles.privateLookupIn` contract, when the caller is in another module, the package must be **opened** to the caller, the caller must hold full `PRIVATE` and `MODULE` privileges, and the caller module must **read** the target module.

One can declare:

```java
opens lib.model;
```

to open the package **without restricting target modules**. Do this only if you genuinely intend to grant broad reflection access. In large frameworks, prefer **qualified opens** to specific modules rather than opening to all modules.

### 2.4. `Lookup` is a capability, not an authorized class name

`MethodHandles.Lookup` represents the **context and access privileges** used when the JVM creates a `MethodHandle` or accesses related types/classes.

```java
MethodHandles.Lookup caller = MethodHandles.lookup();
```

`lookup()` is **caller-sensitive**: the lookup carries the context of the class **actually calling** the method. Never create a high-privilege lookup in a library and hand it carelessly to an untrusted caller. Whoever holds the lookup can exercise the access rights corresponding to the capability it represents.

Unlike a `MethodHandle` that has already been created successfully, `Lookup` is responsible for checking **privileges when looking up members**; an already-granted handle can be invoked per the handle's own contract, whereas obtaining the handle in the first place requires passing the access check.

## 3. Decision table when caller is in another module

Suppose code in `m.client` **can read `m.library`**, the target class is `public`, and it has one `public static` method and one `private static` method:

| Package state in `m.library` relative to `m.client` | Call public method via `lookup().findStatic(...)` | Obtain `privateLookupIn` and access private | Can import package at compile time? |
| --- | --- | --- | --- |
| Neither `exports` nor `opens` | **No** | **No** | **No** |
| Only `exports pkg to m.client` | **Yes** | **No** | **Yes**, if class/member is sufficiently public |
| Only `opens pkg to m.client` | **Yes at runtime** with appropriate caller Lookup | **Yes**, if module is read and caller has full privileges | **No**, because open is not a compile-time export |
| Both `exports` and `opens` to client | **Yes** | **Yes**, if `privateLookupIn` conditions are met | **Yes** |
| Public `exports pkg;`, no `opens` | **Yes** | **No** for callers in other modules | **Yes** |

**Easily confused nuance:** per the `Module.isExported(package, other)` API, a package **opened to `other` is also treated as exported to `other` at *runtime***. Therefore with `--add-opens`, `Module.isExported(...)` can return `true`, even though `module-info.java` contains no new `exports` directive and another project's compiler **does not** thereby gain permission to import the concealed package.

The table assumes the target class/method is `public` for public access. If the target class is package-private or the method is private, `exports` does not change Java access modifiers; a valid privileged context is required, not merely an export flag.

## 4. Related `Lookup` APIs

### 4.1. `MethodHandles.lookup()`

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
```

This object holds the calling class's context and normally has full privileges **within the caller class's scope**. Across modules, it remains governed by **module readability**, `exports`/`opens`, and class/member privileges.

Example:

```java
MethodHandle h = lookup.findStatic(
        SomeClass.class,
        "message",
        MethodType.methodType(String.class)
);
```

This illustrative snippet requires `SomeClass` to be validly accessible and `java.lang.invoke` imported. If the class is in another module whose package is not exported to the caller, looking up the public handle can fail with `IllegalAccessException`.

### 4.2. `MethodHandles.publicLookup()`

```java
MethodHandles.Lookup minimal = MethodHandles.publicLookup();
```

`publicLookup()` has minimal **UNCONDITIONAL** privileges: it can look up public members of public classes in **unconditionally exported packages**. It is **not** a workaround around `exports`/`opens`. A qualified export/open granted only to a specific module does not make the package **unconditionally exported** for arbitrary use by `publicLookup`.

When building frameworks, choose the API matching the caller's actual privileges rather than assuming `publicLookup()` "has all public privileges."

### 4.3. `Lookup.in(target)`

```java
MethodHandles.Lookup narrowed = lookup.in(targetClass);
```

`Lookup.in(...)` changes the lookup class within API limits without **elevating privileges**. Moving to a class in a different package/module can **strip** modes such as `PACKAGE`, `PRIVATE`, or `MODULE`. It cannot be used to "jump" into a non-exported package to unlock private members.

Do not write security logic assuming `lookup.in(secretType)` automatically acquires `secretType`'s privileges.

### 4.4. `MethodHandles.privateLookupIn(targetClass, callerLookup)`

```java
MethodHandles.Lookup privileged =
        MethodHandles.privateLookupIn(targetClass, MethodHandles.lookup());
```

**For deep access across two named modules**, all conditions must hold:

1. `targetClass` is a valid reference class, not a primitive type, `void`, or array.
2. `callerLookup` carries **`PRIVATE`** and **`MODULE`** privileges.
3. The caller module **reads** the target module.
4. The target module **opens** the package containing the target class **to the caller module**.

If the access check fails, `privateLookupIn` can throw `IllegalAccessException`. If the class argument is invalid such as primitive/array, it can throw `IllegalArgumentException`.

When caller and target are in the **same module**, cross-module open/read requirements do not apply in the same way; however, valid lookup capability is still required. When `privateLookupIn` succeeds across modules, the resulting lookup has `PRIVATE` yet **loses the `MODULE` mode**; it cannot be used as a chained "master key" to open a private lookup in a third module.

**Safety warning:** a private lookup is a strong capability. The Javadoc notes that a lookup granted on an opened package also has the ability to define classes under certain API rules. Only open packages to modules that are truly trusted and require that privilege.

## 5. Hands-on project: two modules, three privilege levels

We create:

- **`m.library`**: a module containing a public API, a concealed package, and a package with qualified opens.
- **`m.client`**: a consumer module with `requires m.library`.
- The client will use `Class.forName` to obtain a `Class<?>` for the concealed package, **without importing `lib.hidden.SecretBox` directly**. Class loading and member access are two separate checks.

Source tree:

```text
lookup-lab/
├── src/
│   ├── m.library/
│   │   ├── module-info.java
│   │   └── lib/
│   │       ├── api/Greeting.java
│   │       ├── hidden/SecretBox.java
│   │       └── model/OpenedBox.java
│   └── m.client/
│       ├── module-info.java
│       └── client/Main.java
└── mods/              ← created by javac
```

**This is a real modular application**, not a two-package example running on the classpath. Placing all classes in a single unnamed module changes module export/open behavior and will not reproduce the experiment.

### 5.1. File `src/m.library/module-info.java`

```java
module m.library {
    exports lib.api;
    opens lib.model to m.client;
}
```

Explanation:

- `lib.api`: **unconditionally exported**, usable by clients reading the library with access to the public API.
- `lib.model`: **opened specifically to `m.client`**, permitting `privateLookupIn` when conditions hold, yet not a compile-time public API for all modules.
- `lib.hidden`: **neither exported nor opened**; the client module has neither public member lookup nor cross-module deep lookup by default.

### 5.2. File `src/m.library/lib/api/Greeting.java`

```java
package lib.api;

public final class Greeting {
    private Greeting() {}

    public static String message() {
        return "hello";
    }
}
```

Both the class and method are `public`, and package `lib.api` is exported. The client can import `lib.api.Greeting` normally or use `Lookup.findStatic`.

### 5.3. File `src/m.library/lib/hidden/SecretBox.java`

```java
package lib.hidden;

public final class SecretBox {
    public static String publicMessage() {
        return "hidden-public";
    }

    private static String secret() {
        return "hidden-secret";
    }
}
```

Both the class and `publicMessage` method are `public`, yet **package `lib.hidden` is neither exported nor opened**. Therefore `public` is not enough for a caller in another module to access it.

Method `secret` is also `private`; `--add-exports` alone will not make it accessible via `privateLookupIn` from outside. An opened package and matching capability are needed.

### 5.4. File `src/m.library/lib/model/OpenedBox.java`

```java
package lib.model;

public final class OpenedBox {
    private static String secret() {
        return "opened-secret";
    }
}
```

`lib.model` has `opens ... to m.client`, so the client can obtain a private lookup and access `secret` at runtime. **Not** because the private method was turned public; rather, this is deep reflection permission intentionally granted by the module owner.

### 5.5. File `src/m.client/module-info.java`

```java
module m.client {
    requires m.library;
}
```

`requires` creates the necessary **read** relationship without automatically exporting concealed packages of `m.library`.

### 5.6. File `src/m.client/client/Main.java`

```java
package client;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class Main {
    @FunctionalInterface
    interface Action {
        String call() throws Throwable;
    }

    static void test(String key, Action action) {
        try {
            System.out.println(key + "=" + action.call());
        } catch (Throwable ex) {
            System.out.println(key + "=DENIED:"
                    + ex.getClass().getSimpleName());
        }
    }

    static String publicCall(String className, String methodName)
            throws Throwable {
        Class<?> type = Class.forName(className);

        MethodHandle handle = MethodHandles.lookup().findStatic(
                type, methodName, MethodType.methodType(String.class));

        return (String) handle.invokeWithArguments();
    }

    static String privateCall(String className) throws Throwable {
        Class<?> type = Class.forName(className);

        MethodHandles.Lookup privileged =
                MethodHandles.privateLookupIn(
                        type, MethodHandles.lookup());

        MethodHandle handle = privileged.findStatic(
                type, "secret", MethodType.methodType(String.class));

        return (String) handle.invokeWithArguments();
    }

    public static void main(String[] args) throws Exception {
        Class<?> hidden = Class.forName("lib.hidden.SecretBox");
        Module library = hidden.getModule();
        Module client = Main.class.getModule();

        System.out.println("readsLibrary="
                + client.canRead(library));
        System.out.println("apiExported="
                + library.isExported("lib.api", client));
        System.out.println("hiddenExported="
                + library.isExported("lib.hidden", client));
        System.out.println("hiddenOpened="
                + library.isOpen("lib.hidden", client));
        System.out.println("modelOpened="
                + library.isOpen("lib.model", client));
        System.out.println("hiddenLoaded=" + (hidden != null));

        test("apiPublic",
                () -> publicCall("lib.api.Greeting", "message"));
        test("hiddenPublic",
                () -> publicCall("lib.hidden.SecretBox", "publicMessage"));
        test("hiddenPrivate",
                () -> privateCall("lib.hidden.SecretBox"));
        test("openedPrivate",
                () -> privateCall("lib.model.OpenedBox"));
    }
}
```

**Program purpose:**

- `Class.forName("lib.hidden.SecretBox")` attempts to **load the class** by name, without automatically reading private fields/methods or gaining package access.
- `MethodHandles.lookup().findStatic(...)` checks access to a **public member** in `client.Main`'s context.
- `MethodHandles.privateLookupIn(...)` attempts to obtain a lookup with private privileges; this step can be rejected by the module system **before** looking up the private method.
- `Module.isExported(package, client)` and `isOpen(package, client)` report **runtime** access state for the specific client.
- The `test` helper intentionally catches `Throwable` to print exception names concisely for the demo. **Do not catch every `Throwable` in production applications**: serious errors like `OutOfMemoryError` normally need separate handling. Broad catching here is solely to observe the differences across intentional test cases.

## 6. Compiling 2 modules with Java 17+ and default run

Open a terminal in the `lookup-lab` directory. Create the structure and save the exact six files at the paths listed in section 5.

**Linux/macOS with a POSIX shell** (when source paths contain no spaces):

```bash
mkdir -p mods
javac --release 17 \
    --module-source-path src \
    -d mods \
    $(find src -name '*.java')

java --module-path mods --module m.client/client.Main
```

If the project has file/directory names with spaces, use a build tool or pass file paths in a shell-safe manner rather than relying on word splitting of `$(find ...)`. This is just a small demo with simple paths.

**PowerShell on Windows**:

```powershell
New-Item -ItemType Directory -Path mods -Force | Out-Null

$javaFiles = Get-ChildItem -Path src -Recurse -Filter "*.java" |
        ForEach-Object { $_.FullName }

javac --release 17 --module-source-path src -d mods $javaFiles
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

java --module-path mods --module m.client/client.Main
```

**Output compiled and run on OpenJDK 21 with `--release 17`**, with no extra flags:

```text
readsLibrary=true
apiExported=true
hiddenExported=false
hiddenOpened=false
modelOpened=true
hiddenLoaded=true
apiPublic=hello
hiddenPublic=DENIED:IllegalAccessException
hiddenPrivate=DENIED:IllegalAccessException
openedPrivate=opened-secret
```

### 6.1. Why are these results correct?

- **`readsLibrary=true`**: `requires m.library` lets the client read the library module.
- **`apiExported=true`**: `lib.api` is exported, so the lookup for public method `Greeting.message` succeeds → `hello`.
- **`hiddenExported=false` and `hiddenOpened=false`**: package `lib.hidden` is completely concealed from `m.client`.
- **`hiddenLoaded=true`**: the class exists in a resolved module and the JVM can load it via `Class.forName`. **Successful class loading does not prove successful member access.**
- **`hiddenPublic=DENIED:IllegalAccessException`**: even though `SecretBox` and `publicMessage` are public, the module does not export the package to the caller.
- **`hiddenPrivate=DENIED:IllegalAccessException`**: `privateLookupIn` fails because package `lib.hidden` is not opened to the client.
- **`modelOpened=true` and `openedPrivate=opened-secret`**: `lib.model` has a qualified open to `m.client`; the client has a full caller lookup and reads the target module, so private lookup succeeds.

When debugging, read the **exception type and where it is thrown**. With `Lookup.findStatic`, access checks can throw `IllegalAccessException`; do not treat `ClassNotFoundException` as the only sign of a protected package.

## 7. Trying `--add-exports`: exposes the package as public API to the client only

Re-run the **same class files**, changing only the run command:

```bash
java --add-exports m.library/lib.hidden=m.client \
    --module-path mods \
    --module m.client/client.Main
```

**Verified stdout:**

```text
readsLibrary=true
apiExported=true
hiddenExported=true
hiddenOpened=false
modelOpened=true
hiddenLoaded=true
apiPublic=hello
hiddenPublic=hidden-public
hiddenPrivate=DENIED:IllegalAccessException
openedPrivate=opened-secret
```

### 7.1. Analysis

`--add-exports m.library/lib.hidden=m.client` specifies:

- Source module: `m.library`.
- Source package: `lib.hidden`.
- Module granted public access: `m.client`.

Result:
- `Module.isExported("lib.hidden", client)` becomes **true**.
- `Lookup.findStatic` on the public class/public method of `lib.hidden` succeeds.
- `Module.isOpen("lib.hidden", client)` remains **false**.
- `privateLookupIn` still gets `IllegalAccessException`.

This is direct proof that **export ≠ open**. A member's `private` modifier does not vanish merely because an export flag was used.

**Build note:** `--add-exports` can be meaningful in appropriate compile/runtime environments. In the demo, the client **does not import the concealed package** and classes are precompiled, so the flag only needs to be passed at **runtime**. If you genuinely want to compile source using `import lib.hidden.SecretBox`, design an appropriate `exports` in the module descriptor or deliberate build configuration rather than expecting a runtime flag to make the compiler accept the source.

## 8. Trying `--add-opens`: enabling deep reflection at runtime

Run a third time:

```bash
java --add-opens m.library/lib.hidden=m.client \
    --module-path mods \
    --module m.client/client.Main
```

**Verified stdout:**

```text
readsLibrary=true
apiExported=true
hiddenExported=true
hiddenOpened=true
modelOpened=true
hiddenLoaded=true
apiPublic=hello
hiddenPublic=hidden-public
hiddenPrivate=hidden-secret
openedPrivate=opened-secret
```

### 8.1. What changed?

`--add-opens m.library/lib.hidden=m.client` enables **deep reflection by `m.client`** on `lib.hidden` in `m.library` at runtime:

- `Module.isOpen("lib.hidden", client)` flips to **true**.
- `MethodHandles.privateLookupIn(SecretBox.class, MethodHandles.lookup())` can now succeed if the caller has `PRIVATE`+`MODULE` and a read edge.
- The client finds `private static secret()` via the granted lookup and invokes it successfully → `hidden-secret`.
- `Module.isExported("lib.hidden", client)` also returns **true at runtime**, because `Module.isExported(package, other)` treats a package opened to `other` as exported at runtime.

**Crucially important:** `--add-opens` **does not** turn `lib.hidden` into an exported API in the source descriptor. An `import lib.hidden.SecretBox;` line in client code **still will not compile validly based solely on a runtime open**.

### 8.2. How should the flags be used?

`--add-opens` and `--add-exports` help:

- Diagnose the cause of `IllegalAccessException` and confirm hypotheses about module boundaries.
- Configure framework access authorized by the organization when a library does not yet provide a suitable module policy.
- Migrate applications needing a compatibility phase with a plan to move to proper APIs/module descriptors.

They should **not** be a permanent default opening up entire libraries. Prefer **`exports` for public APIs** or **`opens ... to framework.module`** with explicit targets in `module-info.java`. In packaged applications, document flags in runtime/build configuration and re-test after JDK upgrades.

### 8.3. Case where client application runs on the classpath

If the consumer is not a named module and instead belongs to the **unnamed module**, the option target can be **`ALL-UNNAMED`**, for example:

```bash
java --add-opens m.library/lib.hidden=ALL-UNNAMED ...
```

The `...` in the line above is an **illustrative placeholder** for other options; not a standalone runnable command. When the consumer is **named module `m.client`** as in the demo, `=m.client` must be used. Do not grant `ALL-UNNAMED` when only a single named module needs access.

## 9. Why does `Class.forName` succeed while `Lookup.findStatic` fails?

The line of code:

```java
Class<?> type = Class.forName("lib.hidden.SecretBox");
```

only asks the JVM to **locate and load the class** by name in an environment with appropriately resolved modules. It does **not** mean the caller is permitted to:

- Write an `import` from a non-exported package at compile time.
- Create a method handle to a public member in a concealed package.
- Call private methods or access private fields.
- Define classes in the target package.
- Gain a lookup carrying the target class's privileges.

Therefore:

```java
Class<?> hidden = Class.forName("lib.hidden.SecretBox");
MethodHandle handle = MethodHandles.lookup().findStatic(
        hidden, "publicMessage", MethodType.methodType(String.class));
```

can **load the class** yet gets denied at the **`findStatic`** step under export/access rules. The demo proves this directly: `hiddenLoaded=true` alongside `hiddenPublic=DENIED:IllegalAccessException` in the default run.

In other applications, `Class.forName` can also fail due to unresolved modules, nonexistent classes, dependency/classloader issues, or initialization errors. Do not assume `Class.forName` always succeeds regardless of module boundaries; it succeeds in the demo because `m.client requires m.library` and the class is present on the module path.

## 10. Querying module state with current APIs

`java.lang.Module` provides these checks:

| API | Question it answers |
| --- | --- |
| `client.canRead(library)` | Can client currently read the library module? |
| `library.isExported("lib.api", client)` | Is the package exported to client at runtime? |
| `library.isExported("lib.api")` | Is the package **unconditionally** exported at runtime? |
| `library.isOpen("lib.model", client)` | Is the package opened to client at runtime? |
| `library.isOpen("lib.model")` | Is the package **unconditionally** opened at runtime? |
| `someClass.getModule()` | Which module does the class reside in? |
| `lookup.lookupClass()` | Which lookup class does the lookup currently carry? |
| `lookup.lookupModes()` | Which access-mode bits remain? |
| `lookup.hasFullPrivilegeAccess()` | Does the lookup have privileges matching the API's full-privilege concept? |

**Reading results accurately:**

- `isExported(package, client)` **does not check whether the client reads the module**. To evaluate caller privileges, also check `client.canRead(library)` and modifiers.
- A package **opened to client** is considered **exported to client at runtime** by the definition of `isExported(package, other)`. Therefore do not use `isExported` to conclude with certainty that the source `module-info.java` contains an `exports` line.
- `isOpen(package, client)` **does not check whether the client reads the module**. Keep the two conditions distinct.
- `lookupModes()` indicates a `Lookup`'s capability, not a replacement for checking the target member/class. Flags like `PUBLIC`, `PRIVATE`, `PACKAGE`, `MODULE`, `ORIGINAL`, and `UNCONDITIONAL` have their own rules.

Use `Module.getDescriptor()` when you need to inspect original descriptor metadata, while distinguishing that metadata from effective runtime rights that may be altered by **command-line overrides** or runtime module APIs.

## 11. `exports` and `opens` also differ at compile time

Suppose client code writes:

```java
// INTENTIONALLY INVALID with the demo's module-info.java:
import lib.hidden.SecretBox;

public class CompileErrorExample {
    public static void main(String[] args) {
        System.out.println(SecretBox.publicMessage());
    }
}
```

With `lib.hidden` not `exports`-ed, the compiler rejects the package as not visible to module `m.client` (exact wording may vary across JDKs). Opening the package with `opens lib.hidden to m.client` or passing `--add-opens` only at **runtime** does not turn that import into a compile-time API.

Conversely, client source can write:

```java
import lib.api.Greeting;

String message = Greeting.message();
```

This is a **valid snippet placed inside a method** of module `m.client`, because `lib.api` is exported and `Greeting/message` are public.

**Conclusion:** Normal public APIs should be designed via `exports`; deep reflection for serialization/DI/testing should be designed via narrowly scoped `opens`. Do not use `opens` instead of `exports` merely to allow the compiler to import a package.

## 12. Related errors and exceptions

### 12.1. `IllegalAccessException` from method handle lookup

Common case:

```java
lookup.findStatic(type, "publicMessage",
        MethodType.methodType(String.class));
```

If the target module does not export/open the appropriate package to the caller or modifiers disallow it, `Lookup.findStatic` can throw **`IllegalAccessException`**. The demo intentionally preserves the cause and prints only the exception name for easy comparison.

### 12.2. `IllegalAccessException` from `privateLookupIn`

```java
MethodHandles.privateLookupIn(type, MethodHandles.lookup());
```

If the target's package is in another module and **not opened** to the caller, this method is denied. Likewise, if the passed lookup **lacks `PRIVATE` or `MODULE`**, it is not permitted to obtain cross-module private access.

Do not fix this with `publicLookup()` because that lookup has **fewer privileges**, not more.

### 12.3. `NoSuchMethodException` is not `IllegalAccessException`

If the method does not exist or the `MethodType` signature mismatches, `NoSuchMethodException` can occur rather than a module issue. For example, `findStatic(type, "secret", methodType(int.class))` does not match a method returning `String`.

When debugging, verify **name, static/instance, parameter types, and return type** before concluding `--add-opens` is needed.

### 12.4. `InaccessibleObjectException` in reflection

With `java.lang.reflect.AccessibleObject.setAccessible(true)` on a member in an un-opened package, the JDK can throw **`java.lang.reflect.InaccessibleObjectException`**. That is a different reflection API from `MethodHandles.Lookup`; do not project reflection exception messages onto every method handle lookup.

### 12.5. `IllegalAccessError` during bytecode linking

Unlike the checked `IllegalAccessException` when the API looks up a handle, `IllegalAccessError` can occur when the JVM **resolves/links a symbolic reference** whose access is invalid at runtime. Distinguish this error from `ClassNotFoundException` or `NoClassDefFoundError` caused by missing classes/modules.

## 13. How to debug an unexported or unopened package

A workflow applicable to multi-module projects:

**Step 1 — Identify caller and target modules.**

```java
Module caller = SomeCaller.class.getModule();
Module target = targetClass.getModule();
System.out.println(caller.getName());
System.out.println(target.getName());
```

This snippet requires actual variables/classes; `getName()` returns null if a module is unnamed, so handle classpath cases separately.

**Step 2 — Check readability.**

```java
boolean readable = caller.canRead(target);
```

If false, inspect `requires`, module resolution, how the module path is run, and the direction of the read edge before focusing on export/open.

**Step 3 — Check package access for the exact target.**

```java
String pkg = targetClass.getPackageName();
boolean exported = target.isExported(pkg, caller);
boolean opened = target.isOpen(pkg, caller);
```

Distinguish **runtime exported** from **runtime opened**. For public member lookup only, export can suffice; cross-module private access generally needs open.

**Step 4 — Check what privileges the lookup has.**

```java
MethodHandles.Lookup lk = MethodHandles.lookup();
System.out.println(lk.lookupClass());
System.out.println(lk.lookupModes());
```

If receiving a lookup passed in by a third party, do not assume it still holds `MODULE`/`PRIVATE`. `Lookup.in` or crossing multiple modules may have lowered privileges.

**Step 5 — Confirm the method signature.**

```java
MethodType type = MethodType.methodType(String.class);
```

If the method name, `static`/instance, or signature does not match, the error is not caused by `exports`. Check API docs, public types, and actual parameter/return types.

**Step 6 — Reproduce in a controlled manner.**

Run sequentially with no flags, `--add-exports ...=m.client`, and `--add-opens ...=m.client`. The difference between public member lookup and private lookup pinpoints the exact missing privilege. Then choose a **long-term module design** rather than relying on an overly broad flag.

**Step 7 — Test in the actual packaged build.**

Ensure the named modules actually reside on the module path/runtime image, the client module reads the target, and required JVM flags are passed when running the app. Do not treat classpath/IDE runs as an accurate representation of named-module configuration in an image/production.

## 14. Lookup privileges are a security and API-design concern

A privileged `Lookup` is a **capability** that must be managed as a privileged resource, not a harmless configuration object. Specifically:

- **Keep packages concealed when no public API needs exporting.** If an API is for consumers, export only truly necessary packages via `exports`.
- **Open packages only to trusted modules.** For serialization or DI frameworks, `opens p to framework.module` is usually safer than opening `opens p;` unconditionally.
- **Do not expose full-privilege Lookups to untrusted code.** Control APIs that accept/return `Lookup` or `MethodHandle` instances carrying sensitive access.
- **Do not use `MethodHandles.Lookup.IMPL_LOOKUP`**, reflective hacks, or `--illegal-access` as a solution. The `--illegal-access` mechanism no longer helps bypass strong encapsulation of JDK internals on modern JDKs; use official APIs/module policies.
- **Do not use `--add-opens ...=ALL-UNNAMED` when only a single named module needs access.** Keep targets as narrow as possible.
- **Do not turn private fields into a "stable API."** Deep reflection can increase coupling when internal implementations change.
- **Do not conflate Java module privileges with filesystem permissions.** `opens` does not grant file-read rights; `exports` does not give the program administrator privileges.

For long-term public API exposure, consider building a facade/adapter class inside an exported package or an appropriate service interface, avoiding consumer coupling to library internals.

## 15. Common conceptual mistakes

### Mistake A — A `public` class in a concealed package is accessible externally

False. `public` does not bypass **named module** boundaries. In the demo, `SecretBox.publicMessage` is public yet `hiddenPublic=DENIED:IllegalAccessException` without export/open.

### Mistake B — `requires m.library` means reading every package

False. `requires` creates a **read edge**, not package exports. Only `lib.api` in the demo is unconditionally exported.

### Mistake C — `exports` enables private reflection

False. Running with `--add-exports` makes `hiddenPublic` succeed while `hiddenPrivate` remains denied.

### Mistake D — `opens` is equivalent to a compile-time export

False. `opens` is primarily for **runtime** deep reflection. `Module.isExported(package, client)` may be true at runtime due to an open, yet the Java compiler will not allow importing an unexported package in source.

### Mistake E — `Class.forName` succeeding means calling methods is permitted

False. Class loading and member access differ. The demo shows `hiddenLoaded=true` yet `findStatic` is denied.

### Mistake F — `MethodHandles.publicLookup()` has all public access rights

False. `publicLookup()` is restricted to public members of public types in **unconditionally exported** packages, not crossing qualified module boundaries.

### Mistake G — `lookup.in(target)` elevates privileges to target

False. `Lookup.in` does not increase access modes and can even drop `PRIVATE`, `PACKAGE`, and `MODULE`.

### Mistake H — An obtained private lookup can open any other module

False. A successful cross-module `privateLookupIn` drops `MODULE` in the resulting lookup, so it cannot be reused as a master key to request a new private lookup in a third module.

### Mistake I — Every lookup failure is caused by `opens`

False. It could be a nonexistent class/method, wrong `MethodType`, missing read edge, non-`static` method, or unsuitable lookup modes. Inspect the specific exception.

### Mistake J — Permanently using `--add-opens` is the cleanest solution

Not necessarily. It opens extra runtime privileges and can weaken encapsulation. Prefer intentional `exports`/`opens` design in module descriptors or official APIs; use narrowly scoped flags when compatibility requires it.

## 16. Self-assessment exercises

**Question 1.** Is `module m.client { requires m.library; }` enough to call `lib.hidden.SecretBox.publicMessage()`?

**Answer:** Not yet. The client has a read edge, yet `lib.hidden` is neither exported nor opened to the client.

**Question 2.** In the baseline run, why is `hiddenLoaded=true` while `hiddenPublic` gets `IllegalAccessException`?

**Answer:** Loading a class with `Class.forName` does not grant member access rights. `Lookup.findStatic` enforces module/package access checks and rejects concealed packages.

**Question 3.** When adding `--add-exports m.library/lib.hidden=m.client`, what becomes permitted?

**Answer:** Public member access in that package for `m.client` per access rules. The demo returns `hiddenPublic=hidden-public`, while `hiddenPrivate` remains denied.

**Question 4.** Why does `--add-opens` allow the private lookup to succeed?

**Answer:** Because the package is opened to the caller, the caller holds `PRIVATE`+`MODULE` modes, and the module reads the target. The demo returns `hiddenPrivate=hidden-secret`.

**Question 5.** Why is `hiddenExported=true` when using `--add-opens` without `exports` in the descriptor?

**Answer:** `Module.isExported(package, other)` counts an opened package as exported to `other` **at runtime**, which is not equivalent to a compile-time export.

**Question 6.** Does `privateLookupIn` have sufficient privileges if the caller uses `MethodHandles.publicLookup()`?

**Answer:** No. `publicLookup()` lacks the `PRIVATE` and `MODULE` privileges required as the caller lookup for cross-module private lookup.

**Question 7.** Can `lookup.in(targetClass)` increase privileges?

**Answer:** No. It does not increase capability, and moving to another module/package can lose certain modes.

**Question 8.** Can you use only `opens lib.model to m.client;` and then import `lib.model.OpenedBox` in client source?

**Answer:** Not from `opens` alone. The compiler requires an appropriately exported package to import, absent special controlled compile-time access configuration. Runtime deep reflection can use `Class.forName`/`privateLookupIn` as demonstrated.

**Question 9.** What is the difference between `IllegalAccessException` and `NoSuchMethodException` when looking up a handle?

**Answer:** One reflects an access check; the other can reflect a missing method or mismatched signature. Do not rush to open packages when `MethodType` is wrong.

**Question 10.** If a consumer is on the classpath (unnamed module), what flag target must be used if temporarily opening a package is needed?

**Answer:** `ALL-UNNAMED` for unnamed modules, yet use it only when genuinely required; for a specific named module, specify the module name instead of opening to the entire classpath.

## 17. Checklist before concluding a `Lookup` error

- [ ] Identify which **named/unnamed module** the caller and target classes actually belong to.
- [ ] Verify the read edge (`requires`, `Module.canRead`) between the two modules.
- [ ] Distinguish exported, opened, qualified, and completely concealed packages.
- [ ] Check access modifiers of the class/member, not just the `public` keyword.
- [ ] Check lookup class/modes, especially `PRIVATE` and `MODULE` before `privateLookupIn`.
- [ ] Use `Module.isExported(package, callerModule)` and `isOpen`, remembering runtime opens makes `isExported` true.
- [ ] Separate class loading (`Class.forName`) from member access (`findStatic`/`findVirtual`).
- [ ] Verify method name, static/instance, and `MethodType` before changing module config.
- [ ] Test `--add-exports` and `--add-opens` in a test environment to pinpoint the exact cause.
- [ ] Prefer module descriptors/public APIs, limiting deep reflection privileges to required modules.
- [ ] Avoid internal lookup hacks, `--illegal-access`, or overly broad `ALL-UNNAMED` as default fixes.
- [ ] Write positive/negative tests for exported/opened/concealed packages on the **module path**.
- [ ] Do not rely on classpath or IDE results to predict all outcomes under JPMS deployment.

## 18. Current standard documentation

1. [Oracle Java SE 25 — MethodHandles](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup`, `publicLookup`, `privateLookupIn`, caller modes/readability/opens requirements.
2. [Oracle Java SE 25 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access modes, `findStatic`, `in`, and cross-module limits.
3. [Oracle Java SE 25 — Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `canRead`, `isExported`, `isOpen`, and the meaning of opened packages for runtime export checks.
4. [Oracle Java SE 17 — Module System overview](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/module/package-summary.html): module model and descriptors, exporting/opening packages.
5. [Oracle Java SE 17 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): Java 17 compatible API used in the examples.
6. [OpenJDK — JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): Java 17 strengthens encapsulation of JDK internals; do not rely on legacy internal access paths.