# Module Boundaries and `MethodHandles.Lookup` When Packaging (Java 15+)

> **Scope:** How Java enforces access control between modules when code is compiled, packaged into JARs, and run on the module path; how `MethodHandles.Lookup` interacts with those access rights; and the significance of `Lookup.defineHiddenClass`, an API formally added in Java 15. The principles and APIs below still apply on modern JDKs. Examples run on JDK 17 and above.

## 1. Which boundaries must be distinguished?

An application may work fine when libraries sit together on the classpath yet hit access errors once converted into **named modules** on `--module-path`. The reason is that Java simultaneously enforces language visibility rules (`public`, `private`, package-private), module rules (which modules are read, which packages are exported/opened), and the access privileges of a `Lookup` object.

| Component | What does it decide? | Example |
| --- | --- | --- |
| `module-info.java` | Which modules a module depends on; which packages are public API or opened for reflection | `requires`, `exports`, `opens` |
| `requires other.module` | The current module **reads** the other module, allowing resolution of suitably exported APIs | `requires demo.vault` |
| `exports p` | Code in other modules can compile against and access `public` types/members in package `p`, provided they read the module | `exports demo.vault.api` |
| `opens p to m` | Module `m` is allowed deep reflection into package `p` at runtime, subject to API rules | `opens demo.vault.api to demo.client` |
| `MethodHandles.Lookup` | Carries the calling class context and access modes usable to obtain `MethodHandle`s or define classes | `MethodHandles.lookup()` |
| `ClassLoader` and package name | Determines class identity/runtime package; classes in the same package name across different loaders/modules do not inherit each other's access | `defineHiddenClass` must use the right context |

**`exports` does not mean `opens`.** Exporting permits using `public` APIs under normal access rules; it does not grant access to private fields/methods. Opening serves primarily runtime deep reflection; it does not make a package importable and compilable as public API from another module. Code crossing module boundaries may need `requires`, `exports`, and `opens` depending on the operation.

Checklist when module A wants to access a member of a class in module B:

1. Does A read B (`requires` or an appropriate readability edge)?
2. Is the class publicly accessible via a package `exports`ed to A, or does the operation require `opens` to A?
3. Are the class/member modifiers and the actual privileges of `Lookup` sufficient?
4. When dynamically creating a class, do the package location, loader, and module match the `Lookup` being used?

## 2. Privileges of `MethodHandles.Lookup`

`MethodHandles.lookup()` captures a lookup for the **actual class calling this method**, not where a `Lookup` reference is later passed. It checks access when creating a `MethodHandle`, such as via `findVirtual`, `findStatic`, `findGetter`, or `findConstructor`; invoking the created handle does not repeat all initial lookup access checks.

Common options:

- `MethodHandles.lookup()`: a lookup bound to the calling class, typically holding full privileges for that class's context. `hasFullPrivilegeAccess()` checks whether the lookup holds both `PRIVATE` and `MODULE` access.
- `MethodHandles.publicLookup()`: intended for publicly accessible `public` APIs; grants neither private nor package access. Notably, it does not substitute for a module-scoped lookup when a qualified export is required.
- `lookup.in(Target.class)`: switches the target lookup class, which can **drop** modes such as `PRIVATE`, `PACKAGE`, and `MODULE`. This is not a privilege-escalation mechanism.
- `MethodHandles.privateLookupIn(Target.class, callerLookup)`: requests a lookup with private access to `Target`. Requires the initial `callerLookup` to have `PRIVATE` and `MODULE`; when the target resides in **another module**, the caller's module must read the target module and the target's package must be `opens` to the caller. A cross-module returned lookup holds private access in the target, yet **no longer retains `MODULE` access**, so `hasFullPrivilegeAccess()` returns `false`.
- `Lookup.defineHiddenClass(bytes, initialize, options)`: requires **full privilege access** and bytecode declaring a class in the same package as the lookup class. You cannot use a lookup that has lost `MODULE` to define a hidden class, even if `privateLookupIn` already permitted looking up private members.

**Security principle:** Never pass a full-privilege `Lookup` as a general utility to untrusted code. It is an access capability; keep dynamic class creation inside the trusted module and expose a narrow API to consume the result.

## 3. Complete example: two modules, private access, and hidden class

This example uses a library module `demo.vault` and a caller module `demo.client`. The library exports its public API, opens the package only to the client module, and defines a hidden class itself from bytecode packaged inside its JAR.

Directory layout:

```text
src/
├── demo.vault/
│   ├── module-info.java
│   └── demo/vault/api/
│       ├── Vault.java
│       ├── HiddenTemplate.java
│       └── HiddenFactory.java
└── demo.client/
    ├── module-info.java
    └── demo/client/
        └── Main.java
```

**`src/demo.vault/module-info.java`**

```java
module demo.vault {
    exports demo.vault.api;
    opens demo.vault.api to demo.client;
}
```

`exports` allows the client to import `Vault` and `HiddenFactory`. `opens ... to demo.client` is an intentional qualified open, allowing `demo.client` specifically to use `privateLookupIn` for private member lookup without opening the entire module.

**`src/demo.vault/demo/vault/api/Vault.java`**

```java
package demo.vault.api;

public final class Vault {
    private final String token = "internal-42";

    public String status() {
        return "ready";
    }
}
```

**`src/demo.vault/demo/vault/api/HiddenTemplate.java`**

```java
package demo.vault.api;

final class HiddenTemplate {
    static String message() {
        return "generated-ok";
    }
}
```

`HiddenTemplate` is a compiled template class file packaged in the JAR. It is not a hidden class at compile time; a **new class instance** becomes hidden only when `defineHiddenClass` receives this file's bytecode.

**`src/demo.vault/demo/vault/api/HiddenFactory.java`**

```java
package demo.vault.api;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class HiddenFactory {
    private HiddenFactory() {}

    public static String inspect() throws Throwable {
        byte[] bytes;
        try (InputStream in =
                     HiddenFactory.class.getResourceAsStream("HiddenTemplate.class")) {
            if (in == null) {
                throw new IOException("Missing HiddenTemplate.class in package");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, true);
        Class<?> hiddenType = hiddenLookup.lookupClass();

        MethodHandle message = hiddenLookup.findStatic(
                hiddenType, "message", MethodType.methodType(String.class));

        return hiddenType.isHidden() + ":" + (String) message.invoke();
    }
}
```

Here, `MethodHandles.lookup()` is created **inside** `HiddenFactory`, in the same module and package as `HiddenTemplate` bytecode; therefore it retains full privilege and is permitted to define a hidden class. `getResourceAsStream` reads bytecode stored inside the JAR/module itself, without depending on source directories at runtime. `defineHiddenClass(bytes, true)` defines and initializes the new class; `lookupClass()` returns the `Class<?>` of the hidden class to obtain a handle invoking `message`.

**`src/demo.client/module-info.java`**

```java
module demo.client {
    requires demo.vault;
}
```

**`src/demo.client/demo/client/Main.java`**

```java
package demo.client;

import demo.vault.api.HiddenFactory;
import demo.vault.api.Vault;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class Main {
    public static void main(String[] args) throws Throwable {
        Vault vault = new Vault();
        MethodHandles.Lookup caller = MethodHandles.lookup();

        MethodHandle status = caller.findVirtual(
                Vault.class, "status", MethodType.methodType(String.class));
        System.out.println("status=" + (String) status.invoke(vault));

        MethodHandles.Lookup deep =
                MethodHandles.privateLookupIn(Vault.class, caller);
        MethodHandle token = deep.findGetter(Vault.class, "token", String.class);
        System.out.println("token=" + (String) token.invoke(vault));
        System.out.println(
                "crossModuleFullPrivilege=" + deep.hasFullPrivilegeAccess());

        System.out.println("hidden=" + HiddenFactory.inspect());
    }
}
```

### Compiling, packaging modular JARs, and running

From the directory containing `src/`, using JDK 17+; the core APIs in this example have been available since Java 15:

```bash
javac --module-source-path src -d mods -m demo.vault,demo.client

mkdir dist
jar --create --file dist/demo.vault.jar -C mods/demo.vault .
jar --create --file dist/demo.client.jar -C mods/demo.client .

java --module-path dist --module demo.client/demo.client.Main
```

Expected output:

```text
status=ready
token=internal-42
crossModuleFullPrivilege=false
hidden=true:generated-ok
```

Explanation:

1. `caller.findVirtual` succeeds because client `requires demo.vault`, package `demo.vault.api` is `exports`ed, and `status()` is `public`.
2. `privateLookupIn` succeeds because in addition to `caller`'s full privilege, `opens demo.vault.api to demo.client` is present. It reads the private `token`, yet the resulting lookup drops `MODULE` mode across module boundaries, so it prints `false`.
3. `HiddenFactory.inspect()` executes inside **the module owning the bytecode**, defines a hidden class in the same package, and accesses it via the returned lookup. The client only invokes a public API and needs no class-definition privileges.
4. Both JARs must contain `module-info.class` at their root; `demo.vault.jar` must also contain `demo/vault/api/HiddenTemplate.class`. If the template class is missing, `getResourceAsStream` returns `null` and the example fails meaningfully.

You can inspect the module descriptors directly from the packaged artifacts:

```bash
jar --describe-module --file dist/demo.vault.jar
jar --describe-module --file dist/demo.client.jar
```

## 4. Java 15 hidden classes: why do they relate to packaging?

Hidden classes were introduced in Java 15 via JEP 371 as a standard API requiring no preview flag. They serve frameworks/runtimes generating code at runtime, such as lambda implementations, proxies, or short-lived dynamic logic. Unlike ordinary classes:

- `Lookup.defineHiddenClass` accepts `.class` bytecode and returns a `Lookup` pointing to the new class. The bytecode must declare an internal class name in **the same package** as the lookup class; the runtime package, class loader, and module are determined by the lookup.
- A hidden class has a real runtime identity usable via `Class<?>`, reflection, or an existing `MethodHandle`; however, it **has no ordinary binary name** discoverable via `Class.forName` or `ClassLoader.loadClass`. Do not use its name as a config key, plugin name, or public API.
- By default, a hidden class is not strongly held by its class loader like a normal class, allowing reclamation once no relevant references remain. `Lookup.ClassOption.STRONG` establishes a stronger relationship with the class loader when a longer lifetime is needed.
- `Lookup.ClassOption.NESTMATE` is used when the hidden class needs to belong to the same nest as the lookup class, for example to access private members of the nest host; it is not required for calling the package-private method in the example.
- `initialize=true` initializes the hidden class upon definition; `false` defers initialization until first use. Either way, the bytecode must be valid and use a class-file version supported by the running JVM.

**Most critical boundary:** `opens` to another module enables deep reflection via `privateLookupIn`, yet that cross-module lookup **lacks full privilege for `defineHiddenClass`**. If a dynamic code-generating library needs to define classes in another module's package, design a trusted factory executing in the target module or a controlled privileged delegation interface; never assume opening a package suffices.

## 5. When does the build succeed yet runtime fail?

| Symptom | Common cause | Design-sound fix |
| --- | --- | --- |
| `package ... is not visible` during `javac` | Missing `requires` or package not `exports`ed to the calling module | Declare proper dependency and export needed APIs |
| `IllegalAccessException` from `privateLookupIn` | Target module package not `opens` to caller module, caller does not read target module, or input lookup lacks privileges | Use scoped `opens p to m`, check module graph and source lookup |
| `IllegalAccessException` from `defineHiddenClass` | Lookup lacks `PRIVATE`/`MODULE`, or passed through cross-module `privateLookupIn` | Define inside the module owning the package with a full-privilege lookup |
| `IllegalArgumentException` about package when defining hidden class | Bytecode's package name differs from the lookup class's package | Generate/package the right binary name and place the factory in the matching package |
| `ClassFormatError` or `UnsupportedClassVersionError` | Invalid bytecode or class-file version newer than running JVM | Use a compiler/generator emitting valid bytecode compatible with the runtime |
| `Missing HiddenTemplate.class in package` | JAR/shading/minimizer stripped `.class` resources read by the factory | Check JAR contents and resource packaging rules |
| `ClassNotFoundException` when using a hidden class name | Hidden classes cannot be reloaded via ordinary name lookup | Retain the `Class<?>` or method handles returned by the factory |
| Runs on classpath, fails on module path | Named modules enforce readability/export/open rules and different resolution than classpath | Inspect `module-info.class`, runtime paths, and module graph; do not rely on implicit private access |

**Note:** `InaccessibleObjectException` commonly occurs with Core Reflection (`setAccessible`) when blocked by module encapsulation; the `Lookup` operations in the example primarily throw `IllegalAccessException`. Do not lump all errors together as "corrupted JAR."

To isolate runtime access failures, the JVM also supports `--show-module-resolution`; you can try this diagnostic command:

```bash
java --show-module-resolution --module-path dist --module demo.client/demo.client.Main
```

To verify the effect of `opens` in a test environment, you can remove the `opens` directive from the descriptor and run with the diagnostic option `--add-opens demo.vault/demo.vault.api=demo.client`. This is a startup permission grant and should not be used long-term to mask a poorly designed module contract.

## 6. Checklist for library/framework authors

1. **Identify packages to export.** Export only packages serving as a `public` contract; keep implementation packages unexported to avoid locking APIs to internal details.
2. **Distinguish compile-time and runtime access.** Use `requires`/`exports` for normal calls; add `opens ... to ...` only for concrete reflection needs. Avoid `open module` unless full openness is genuinely required.
3. **Place lookup creation in the right location.** `MethodHandles.lookup()` reflects the calling class; put the factory inside the proper module/package if it needs to define classes. Never assume `lookup.in(...)` or cross-module `privateLookupIn(...)` grants class-definition rights.
4. **Package all bytecode.** Verify the JAR includes `module-info.class` and every class/resource read by factories; do not confuse `src/` with runtime classpath. Re-check after shading/minimization.
5. **Compile for the target runtime.** If releasing for a specific JDK version, configure `javac --release <version>` accordingly; building on a new JDK does not guarantee class files run on older JVMs.
6. **Test in packaged mode.** Run actual JARs from `--module-path` with `--module` just like deployment, in addition to IDE tests; test both reflection paths and hidden-class factories.
7. **Minimize package opening.** Deep `opens` access can enable private manipulation and normal class definition inside the package via appropriate APIs. Grant it only to genuinely trusted modules; prefer factories/public APIs with clear contracts.
8. **Do not rely on hidden class names.** Keep references to `Class<?>`/`MethodHandle` when needed; consider lifecycle and `STRONG` according to actual needs.

## 7. Self-check understanding

- **Is `exports p` alone enough to read a `private` field from another module?** No. The conditions of `privateLookupIn` are required, including the target package being opened to the caller across modules.
- **Can `privateLookupIn` across modules be used to call `defineHiddenClass`?** No, because the resulting lookup lacks `MODULE` and does not have full privilege.
- **Is a hidden class simply the template `HiddenTemplate.class` loaded normally?** No. `HiddenTemplate.class` is input bytecode; `defineHiddenClass` defines a brand-new class with a distinct hidden identity.
- **Does placing a JAR on `--module-path` automatically make every package public API?** No. A named module exposes only `exports`ed packages, while `opens` controls deep reflective access.
- **Does a module need to open the package containing its factory to the client when the factory creates hidden classes itself?** No. The factory runs in the same module and uses its own lookup; the client only needs access to the exported public API.

## Official documentation

- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): design and purpose of hidden classes in Java 15.
- [Java API — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): lookup privileges, `privateLookupIn`, `defineHiddenClass`, `NESTMATE`, and `STRONG`.
- [Dev.java — Introduction to Modules](https://dev.java/learn/modules/intro/): `requires`, `exports`, `opens`, and access boundaries.
- [javac Tool Reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--module-path`, and module packaging.
