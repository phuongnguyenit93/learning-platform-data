# Target Module Resource Accessibility (JPMS and Nests in Java 15+)

## Objectives

In a Java application using the **Java Platform Module System (JPMS)**, being able to see a public class in another module **does not mean** you can also read every configuration file, template, or resource packaged inside that module. **Class/member** access permissions, **nestmate** relationships, and **resource** lookup permissions are related mechanisms, yet they are not identical.

This lesson helps you:

1. Distinguish the *caller* module from the **target** module and understand how Java determines resource read permissions.
2. Properly use `Module.getResourceAsStream`, `Class.getResourceAsStream`, and `ClassLoader.getResourceAsStream` in modular applications.
3. Distinguish `requires`, `exports`, `opens ... to ...`, and unconditional `opens`; understand why `exports` **is not enough** to access encapsulated resources.
4. Understand the relationship with **nestmates** and `MethodHandles.Lookup`: permission to read private members is not a license to access every resource in another module.
5. Practice with a project containing two **named modules** runnable on **JDK 17+**, demonstrating open resources, closed resources, and resources read from within the target module itself.

**Current scope:** JPMS was introduced in Java 9, nest-based access control in Java 11, and hidden-class APIs related to `Lookup` in Java 15. The public APIs and mechanisms used in this lesson still apply on modern JDKs; neither Security Manager nor legacy workarounds are used as solutions.

## 1. What is a "target module resource"?

A *resource* is typically a data file packaged alongside a module, for example:

```text
m.target
├── module-info.java
└── p
    ├── target
    │   ├── Target.java
    │   └── message.txt
    └── secret
        ├── Marker.java
        └── private.txt
```

In the layout above:

- `p.target.Target` is a **class**; it can be exported so other modules can reference it in Java code.
- `p/target/message.txt` is a **resource** located in package `p.target`.
- `p/secret/private.txt` is a resource in package `p.secret`, which can be kept private from external modules.
- `module-info.java` declares module relationships and package-level access permissions.

**Key takeaway:** the fact that code in module `m.client` compiles `import p.target.Target;` does not by itself prove `m.client` can read `p/target/message.txt` or `p/secret/private.txt`.

In JPMS, you must first distinguish:

- **Module readability:** `requires m.target;` in `m.client` lets the module read the needed dependency.
- **Package export:** `exports p.target;` lets public types in that package be accessed by other modules under Java rules.
- **Package open:** `opens p.target to m.client;` opens the package to a specific module, used for deep reflection and **checking access to non-`.class` resources**.
- **Nestmate:** a relationship between classes in the same nest serving private member access. It does not open any package or resource of a module to code calling from another module.

## 2. Resource encapsulation rules in named modules

Under the contract of `Module.getResourceAsStream(String name)`, a resource in a **named module** can be encapsulated by JPMS. Using normalized `/`-separated paths:

1. If the resource name **ends with `.class`**, that special case **is not encapsulated by this resource rule**.
2. If the resource belongs to **a package actually present in the module**, for ordinary resources such as `.txt`, `.json`, or `.properties`, the calling module must have **that package opened** to it by the target module (which may be a qualified open to the caller).
3. If the resource **is not located in a package present in the module**, this package encapsulation rule does not block locating the resource. Naturally, the resource must still actually exist and be found by the module loader.

Thus, `Module.getResourceAsStream("p/target/message.txt")` can return an `InputStream` to module `m.client` when `m.target` declares:

```java
opens p.target to m.client;
```

If it only has:

```java
exports p.target;
```

then the client module can access **public classes** but not necessarily **resources** inside that package.

Note: `getResourceAsStream` returning `null` **does not have just a single cause**. It could be an unpackaged file, wrong path, unresolved module, unopened package on the target side, or the class loader failing to locate the resource. Diagnose the cause via the build layout and module permissions rather than guessing from `null` alone.

### Common access permission table

| Declaration in `m.target/module-info.java` | Can `m.client` use public class `p.target`? | Can `m.client` find `p/target/message.txt` with `Module.getResourceAsStream`? |
| --- | --- | --- |
| `exports p.target;` | Yes, if the client module reads `m.target` | **Not from `exports` alone** |
| `exports p.target; opens p.target to m.client;` | Yes | Yes, if the resource exists |
| `exports p.target; opens p.target;` | Yes | Yes, the package is opened unconditionally |
| `opens p.target to m.client;` without `exports` | Does not allow importing public classes from another module | Resource may be accessible via `Module` if a valid reference to the `Module` object is obtained |
| `open module m.target { ... }` | Depends on `exports` for compile-time access | All packages in the module are opened unconditionally; **overly broad permissions** if only one file is needed |

Do not open an entire module just to expose one specific resource. If you want to provide a controlled piece of data, it is usually better to design a **public API on the target module** that returns just the allowed data.

## 3. Three easily confused APIs: Module, Class, and ClassLoader

### 3.1. `Module.getResourceAsStream`: explicit target module

```java
Module target = Target.class.getModule();

try (InputStream in =
        target.getResourceAsStream("p/target/message.txt")) {
    if (in == null) {
        throw new IllegalStateException("Resource not visible");
    }
    // Process content, e.g.: in.readAllBytes()
}
```

The path uses `/` separators from the module root. A leading `/` is stripped by `Module.getResourceAsStream` before lookup. This API checks **the module of the code invoking the method**; simply holding a `Module` object does not bypass encapsulation rules. It declares `throws IOException`; manage the stream with *try-with-resources*.

Strength: explicitly names the target module, avoiding guessing which class loader owns the resource. Limitation: cannot bypass package-open rules if the caller is another module.

### 3.2. `Class.getResourceAsStream`: relative or absolute path

```java
InputStream a = Target.class.getResourceAsStream("message.txt");
InputStream b = Target.class.getResourceAsStream("/p/target/message.txt");
```

With `Target` in package `p.target`:

- `"message.txt"` is resolved relatively as `p/target/message.txt`.
- `"/p/target/message.txt"` starts from the module or classpath root.

If `Target.class` belongs to a named module, `Class.getResourceAsStream` still obeys **resource encapsulation rules**. You cannot use a leading `/` or rewrite the path to bypass `opens`.

In both statements above, the `InputStream` must be closed after use. This illustrative snippet assumes `Target` and `InputStream` are imported and is not a standalone program.

### 3.3. `ClassLoader.getResourceAsStream`: even stricter conditions

```java
InputStream in = Target.class.getClassLoader()
        .getResourceAsStream("p/target/message.txt");
```

For a **non-`.class` resource inside a named module's package**, a `ClassLoader.getResourceAsStream` lookup finds it only when the package is **opened unconditionally**.

For example, the declaration:

```java
opens p.target to m.client;
```

is a **qualified open**. It allows `m.client` to read via `Module.getResourceAsStream` and `Class.getResourceAsStream`, **but is not enough for ClassLoader to return that resource**.

This is a common failure point when migrating an application from the classpath to the module path. The outcome of a `ClassLoader`-based lookup can also depend on how the class loader is implemented, resource existence, and multiple modules sharing a class loader. Therefore, when you know the target module, prefer a module-aware API or a public API provided by the target module.

## 4. Complete example: m.target and m.client

The following project demonstrates simultaneously:

- `m.client` can use the public class `Target` thanks to `exports` and `requires`.
- `m.client` can read `message.txt` via `Module` and `Class` because package `p.target` is **opened conditionally** to `m.client`.
- `m.client` **cannot** read `private.txt` in package `p.secret` because the package is not opened to the client.
- Code running **inside `m.target`** can still read resources of that same module.
- `ClassLoader.getResourceAsStream` cannot find `message.txt` when the package is only opened conditionally.
- `Marker.class` demonstrates the `.class` exception to resource encapsulation rules.
- A nested class inside `Target` accesses a private field as a nestmate, yet that **does not open `p.secret` to m.client**.
- `privateLookupIn` from the client module can obtain private access because the package is open, yet the returned lookup **does not retain MODULE privilege** when crossing a module boundary.

### 4.1. Directory structure

Create the files with the following layout:

```text
src/
├── m.target/
│   ├── module-info.java
│   └── p/
│       ├── target/
│       │   ├── Target.java
│       │   └── message.txt
│       └── secret/
│           ├── Marker.java
│           └── private.txt
└── m.client/
    ├── module-info.java
    └── q/
        └── client/
            └── Client.java
```

**File 1 — `src/m.target/module-info.java`:**

```java
// File: src/m.target/module-info.java
module m.target {
    exports p.target;
    opens p.target to m.client;
}
```

**File 2 — `src/m.target/p/target/Target.java`:**

```java
// File: src/m.target/p/target/Target.java
package p.target;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Target {
    private static final String SECRET = "NEST_OK";

    private static final class NestMember {
        private static String readSecret() {
            return SECRET;
        }
    }

    public static boolean nestAccess() {
        return Target.class.isNestmateOf(NestMember.class)
                && NestMember.readSecret().equals(SECRET);
    }

    public static String readClosedResource() throws IOException {
        try (InputStream in = Target.class.getModule()
                .getResourceAsStream("p/secret/private.txt")) {
            return in == null ? "<missing>"
                    : new String(in.readAllBytes(), StandardCharsets.UTF_8)
                            .strip();
        }
    }
}
```

**File 3 — `src/m.target/p/secret/Marker.java`:**

```java
// File: src/m.target/p/secret/Marker.java
package p.secret;

public final class Marker { }
```

`Marker` ensures `p.secret` is genuinely a **package of the target module**. If a resource sits at a path not belonging to any package of the module, encapsulation rules differ and the closed-resource demonstration would no longer hold.

**File 4 — `src/m.client/module-info.java`:**

```java
// File: src/m.client/module-info.java
module m.client {
    requires m.target;
}
```

**File 5 — `src/m.client/q/client/Client.java`:**

```java
// File: src/m.client/q/client/Client.java
package q.client;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.nio.charset.StandardCharsets;
import p.target.Target;

public final class Client {
    private static String read(InputStream in) throws IOException {
        if (in == null) {
            return "<missing>";
        }
        try (in) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8)
                    .strip();
        }
    }

    public static void main(String[] args) throws Exception {
        Module target = Target.class.getModule();
        Module client = Client.class.getModule();

        System.out.println("canRead=" + client.canRead(target));
        System.out.println("exported=" + target.isExported("p.target", client));
        System.out.println("qualifiedOpen=" + target.isOpen("p.target", client));
        System.out.println("unconditionalOpen=" + target.isOpen("p.target"));
        System.out.println("secretOpen=" + target.isOpen("p.secret", client));

        System.out.println("moduleOpenResource="
                + read(target.getResourceAsStream("p/target/message.txt"))
                        .equals("SHARED"));
        System.out.println("classRelative="
                + read(Target.class.getResourceAsStream("message.txt"))
                        .equals("SHARED"));
        System.out.println("classAbsolute="
                + read(Target.class.getResourceAsStream("/p/target/message.txt"))
                        .equals("SHARED"));
        System.out.println("clientClosedResource="
                + (target.getResourceAsStream("p/secret/private.txt") == null));
        System.out.println("targetOwnResource="
                + Target.readClosedResource().equals("PRIVATE"));

        System.out.println("loaderQualifiedUnavailable="
                + (Target.class.getClassLoader()
                        .getResourceAsStream("p/target/message.txt") == null));

        try (InputStream classFile =
                target.getResourceAsStream("p/secret/Marker.class")) {
            System.out.println("classNotEncapsulated=" + (classFile != null));
        }

        System.out.println("nestPrivateAccess=" + Target.nestAccess());
        MethodHandles.Lookup borrowed = MethodHandles.privateLookupIn(
                Target.class, MethodHandles.lookup());
        System.out.println("borrowedModuleMode="
                + ((borrowed.lookupModes() & MethodHandles.Lookup.MODULE) != 0));
    }
}
```

**File 6 — `src/m.target/p/target/message.txt`:** text content:

```text
SHARED
```

**File 7 — `src/m.target/p/secret/private.txt`:** content:

```text
PRIVATE
```

The code uses `String.strip()` when reading resources so files with or without a trailing newline yield the same test result. In real systems that must preserve exact resource whitespace, **do not strip unconditionally**; use `readAllBytes()` or decode and keep the data intact per your contract.

### 4.2. Compile and run on Linux/macOS (Bash)

From the directory containing `src`, using **JDK 17+**:

```bash
javac --release 17 -encoding UTF-8 --module-source-path src \
  -d out --module m.target,m.client

mkdir -p out/m.target/p/target out/m.target/p/secret
cp src/m.target/p/target/message.txt out/m.target/p/target/message.txt
cp src/m.target/p/secret/private.txt out/m.target/p/secret/private.txt

java --module-path out --module m.client/q.client.Client
```

### 4.3. Compile and run on Windows PowerShell

```powershell
javac --release 17 -encoding UTF-8 --module-source-path src -d out --module m.target,m.client

New-Item -ItemType Directory -Force -Path out/m.target/p/target, out/m.target/p/secret | Out-Null
Copy-Item src/m.target/p/target/message.txt out/m.target/p/target/message.txt
Copy-Item src/m.target/p/secret/private.txt out/m.target/p/secret/private.txt

java --module-path out --module m.client/q.client.Client
```

**Important:** `javac` compiles `.java` files; it **does not automatically copy** `.txt` resources into `out`. Both `cp`/`Copy-Item` commands are essential. In Maven/Gradle, configure the build to package resources into **the exact corresponding path** inside the modular JAR/output.

### 4.4. Expected stdout (verified with JDK 17-compatible code)

```text
canRead=true
exported=true
qualifiedOpen=true
unconditionalOpen=false
secretOpen=false
moduleOpenResource=true
classRelative=true
classAbsolute=true
clientClosedResource=true
targetOwnResource=true
loaderQualifiedUnavailable=true
classNotEncapsulated=true
nestPrivateAccess=true
borrowedModuleMode=false
```

**Explanation of key lines:**

- `canRead=true` and `exported=true` confirm the client has the module dependency and permission to reference the public API.
- `qualifiedOpen=true` together with `unconditionalOpen=false` shows the package is opened **only to m.client**, not broadly to every module.
- `moduleOpenResource=true`, `classRelative=true`, and `classAbsolute=true` are three successful ways for the client to access `message.txt`.
- `clientClosedResource=true` means the client's call to access resource `p.secret` returns `null`, **not** the private file's contents.
- `targetOwnResource=true` proves code running inside `m.target` itself can read resources in its own closed package. This is not the client bypassing encapsulation: the client only calls a **public method** deliberately provided by the target.
- `loaderQualifiedUnavailable=true` confirms qualified opens are insufficient for `ClassLoader.getResourceAsStream` to see ordinary resources.
- `classNotEncapsulated=true` illustrates the `.class` exception in resource lookup rules. Do not misunderstand this as permission to bypass security or reflection rules.
- `nestPrivateAccess=true` is private field access between nestmates **inside m.target**; it grants no extra permissions to the client.
- `borrowedModuleMode=false` shows that a `Lookup` obtained via `privateLookupIn` from another module does not keep the `MODULE` flag, even though `opens` permitted obtaining the private lookup.

## 5. Why doesn't nestmate membership automatically open target module resources?

The **nest** relationship is used by the JVM to check private member access between classes sharing a nest host. It is not a list of modules permitted to read resources.

In the example, `Target.NestMember` can access `Target`'s private field `SECRET`, yet that does not open `p.secret` to `m.client`. To let another module read an encapsulated resource, you still have to design one of these explicit mechanisms:

1. Declare `opens p.secret to m.client;` if you genuinely want the client module to directly access resources in that package and accept the consequence of opening the package for deep reflection.
2. Provide a **controlled public API** inside the target module, such as `Target.readClosedResource()`, returning only the data the application intentionally allows.
3. Place resources meant to be shared into a packaging structure aligned with your API policy rather than opening an entire private package just to read a single file.

A system may use hidden classes from `MethodHandles.Lookup.defineHiddenClass(..., NESTMATE)` in Java 15+. Such a hidden class has the appropriate nestmate relationship and belongs to the lookup class's runtime package/module. That **does not let an arbitrary Lookup in m.client make itself a member of module m.target**. Defining a hidden class requires appropriate lookup privileges; `NESTMATE` governs nest membership, without removing module or resource permission checks.

### 5.1. `privateLookupIn` and boundaries when crossing modules

`MethodHandles.privateLookupIn(Target.class, MethodHandles.lookup())` requires the client module to read the target module **and** the target package to be open to the client, in addition to lookup access conditions. With `opens p.target to m.client;`, the test code above obtains a private lookup.

However, when the caller and target are in **two different modules**, the returned lookup **lacks the `MODULE` mode**. Thus you cannot infer from it that it is a *full-privilege lookup* sufficient for `defineHiddenClass` inside the target module. Nor should you use `privateLookupIn` access to conclude that resources in every package of the target module are open.

Private member access, runtime class definition capability, and reading resource files are distinct API contracts. Always check **the exact method being called and the module of the calling code**.

## 6. Safe design guidelines for real-world applications

### 6.1. Prefer APIs provided by the target module when you do not want to open a package

If the target module needs to let clients read a specific template without opening the package, it can explicitly provide a public method:

```java
// Illustrative code inside a public class belonging to the target module:
public static String readTemplate() throws java.io.IOException {
    try (var in = Target.class.getResourceAsStream("message.txt")) {
        if (in == null) {
            throw new java.io.FileNotFoundException("message.txt");
        }
        return new String(in.readAllBytes(),
                java.nio.charset.StandardCharsets.UTF_8);
    }
}
```

Because the method resides in the **target module**, it can locate its own resource under module rules. The client only calls the exported API. You retain control over exported data types, caching, error handling, and application-level authorization without accidentally opening the package to deep reflection. This is the right direction when a package also holds configurations that must not be exposed.

### 6.2. Sensitive data should not be protected solely by resource encapsulation

JPMS is a module encapsulation and API/runtime access-control mechanism; it is **not a secret vault**. Files packaged in a JAR can be read using archive tools or extraction if someone possesses the file. Do not package passwords, private keys, or confidential secrets in resources expecting `opens` to protect them absolutely.

### 6.3. Do not use `--add-opens` as a default design

During debugging or special library integration, Java can be launched with flags such as:

```bash
java --add-opens m.target/p.target=m.client \
  --module-path out --module m.client/q.client.Client
```

This adjusts package-open permissions for a running process; it is **not a good substitute for an explicit module contract**. For ordinary resources, opening conditionally to `m.client` still does not make `ClassLoader.getResourceAsStream` find the file unless the package is opened **unconditionally**.

For production applications, prefer module descriptors, explicit APIs, and proper tests. Avoid opening packages overly broadly just to "make a resource discoverable."

## 7. How to diagnose when getResourceAsStream returns null

Do not assume `null` is solely a permission error. Check in order:

1. **Resource name:** `Module.getResourceAsStream` uses a `/`-separated path relative to the module root. `Class.getResourceAsStream` prepends the package if there is no leading `/`.
2. **Is the resource present in the output?** Verify the resource copy step from `src` to `out/m.target/...` or packaging into the JAR.
3. **Are you reading from the right target module?** In modular code, `Target.class.getModule()` is more reliable than guessing the module from a class loader or filename.
4. **Is the resource inside an actual package of the module?** A path resembling a package name where no package actually exists may follow different encapsulation rules.
5. **Is the package open to the calling module?** Check `target.isOpen("p.target", client)`; `isExported` cannot substitute for `isOpen`.
6. **Which API are you using?** With `ClassLoader.getResourceAsStream`, qualified opens are still not enough for ordinary resources in a named module's package.
7. **Is the data a `.class` file or an ordinary resource?** The `.class` exception applies at resource lookup, yet should not be generalized into reflection permission.
8. **Was there an I/O read error?** Once the stream is opened, use `try-with-resources` and handle `IOException`; do not swallow errors and falsely report that the resource is missing.

### Common issues table

| Issue | Reason | Fix |
| --- | --- | --- |
| `import Target` works, but `message.txt` is not visible | `exports` does not open the package for resources | Consider `opens ... to ...` or an API reading the resource inside the target |
| `target.isExported(...) == true` yet the stream is still null | Two different types of permission | Check `isOpen(package, callerModule)` |
| `Module.getResourceAsStream` can read it, but `ClassLoader.getResourceAsStream` cannot | Package is only conditionally open | Use a module-aware API; avoid forcing unconditional opens needlessly |
| Resource exists in `src` yet is missing at runtime | The compiler does not copy `.txt` files | Configure copying resources to the build output/JAR |
| `Target.class.getResourceAsStream("p/target/message.txt")` returns null | The Class API treats this as a relative path and prepends the package again | Use `"message.txt"` or `"/p/target/message.txt"` |
| Assuming nestmates can read all resources | Nests control only private member access | Use proper module `opens`/API checks |
| Using `privateLookupIn` to define a hidden class in another module | Cross-module lookup loses the `MODULE` mode | Define the class in a lookup context with sufficient privileges |
| Opening an entire module just to read one file | Overly broad permissions | Expose a public resource API or conditionally open the package |
| Switching to the module path changes resource lookup behavior | Named modules enforce encapsulation unlike the classpath | Test under a real module-path configuration |

## 8. Self-check exercises

**Exercise 1.** Module `m.target` declares `exports p.target;`; module `m.client` declares `requires m.target;`. Is `Module.getResourceAsStream("p/target/config.json")` from the client guaranteed to return a stream?

**Answer:** No. If `p.target` is a package of the target module, a `.json` resource there requires the package to be open to the caller; `exports` alone is not enough. In addition, the file must exist in the build output.

**Exercise 2.** The package is declared `opens p.target to m.client;`. Why might `ClassLoader.getResourceAsStream("p/target/config.json")` still fail to find it?

**Answer:** For an ordinary resource inside a named module's package, the `ClassLoader` method requires the package to be **opened unconditionally**; a qualified open only opens it to the named module.

**Exercise 3.** Why does calling `Target.readClosedResource()` from the client still return data, even though `p.secret` is not open to the client?

**Answer:** The actual resource read runs **inside m.target**, where the target can read its own data; the client only calls a permitted public method. This is an API decision of the target module, not the client bypassing encapsulation.

**Exercise 4.** `Target.NestMember` can access the private field `SECRET`. Does that let the client read `p/secret/private.txt`?

**Answer:** No. Nestmate access concerns private members of classes in the same nest; it does not replace JPMS resource encapsulation rules.

**Exercise 5.** Does a resource named `p/secret/Marker.class` in a named module follow the same encapsulation rules as `p/secret/private.txt`?

**Answer:** Not under `Module.getResourceAsStream`: names ending in `.class` are an exception that are not encapsulated at resource lookup time; this does not mean code has permission to invoke or reflect on that class arbitrarily.

## Key takeaways

Accessibility of **target module resources** does not depend solely on `requires` or `exports`. For an ordinary resource in an actual package of a named module, **the target module must open the package to the calling module**, unless the reading code actually executes inside the target module or a resource exception in the specification applies. `Module.getResourceAsStream` and `Class.getResourceAsStream` can honor *qualified opens*, whereas `ClassLoader.getResourceAsStream` requires *unconditional opens* for ordinary resources in a package. Nestmate relationships and `Lookup` privileges govern member/runtime-class access and **do not automatically bypass** JPMS resource access controls.

### Still-applicable official documentation

- [Java SE 17 — Module: getResourceAsStream, isOpen, isExported](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Module.html)
- [Java SE 17 — Class: getResourceAsStream, getModule, isNestmateOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html)
- [Java SE 17 — ClassLoader: getResourceAsStream and opened unconditionally rules](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html)
- [Java SE 17 — MethodHandles, privateLookupIn, and lookup modes](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html)
- [Java Language Specification — Module Declarations, §7.7](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7)
- [JEP 371 — Hidden Classes (Java 15)](https://openjdk.org/jeps/371)