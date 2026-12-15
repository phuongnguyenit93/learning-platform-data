# Integrated Practice: Reading Resources in Named Modules and Testing Reflective Access (JPMS)

## 1. Practice Objectives

The Java Platform Module System (JPMS), introduced in Java 9, packages Java components into **named modules** whose dependencies and access boundaries are declared in `module-info.java`. These module rules **remain in effect on Java 17+ and modern JDKs**.

This practice focuses on a realistic scenario: a library stores a configuration file inside an internal package, an external application attempts to read that file, and the application also uses reflection to try invoking a private method. Though seemingly unrelated, both operations depend on JPMS package export and open policies.

After completing this lab, you will be able to:

1. Create two named modules, compile them, and run them on the module path without third-party libraries.
2. Read resources via `Module.getResourceAsStream`, distinguishing access **from inside the module** versus **from another module**.
3. Recognize why `ClassLoader.getResourceAsStream` enforces stricter visibility rules for resources located in packages of named modules.
4. Distinguish `requires`, `exports`, `opens ... to ...`, and unconditional `opens`, verifying each case with actual runtime output.
5. Test deep-reflection permission with `Method.trySetAccessible()` and `Module.isOpen(packageName, otherModule)`, rather than assuming a successful `Class.forName` grants access to private members.
6. Diagnose `null` returns from resource APIs, `InaccessibleObjectException`, and resource-packaging mistakes; choose the minimal required configuration instead of opening packages broadly.

**Security guidance:** Do not use `--add-opens` broadly to paper over design issues. When external code needs data, the cleaner solution is usually a **public API exposed by the resource-owning module**; reserve `opens` for frameworks or runtime reflection use cases that genuinely require package access.

## 2. JPMS Access Layers Are Not Identical

### 2.1. Two named modules in this lab

~~~text
demo.client  -- requires -->  demo.lib
     |                           |
     | calls exported API        | package demo.lib.api
     |                           |
     | tries reading resource    | package demo.lib.internal
     | tries private reflection  |   - Secret.class
     |                           |   - secret.txt
~~~

- `demo.lib` owns code and resources in package `demo.lib.internal`, and exposes a supported API in `demo.lib.api`.
- `demo.client` declares `requires demo.lib;` to read `demo.lib`, but **readability** does not grant access to every package.
- An **exported** package lets code in other modules access its public types and public members under standard Java rules. `exports` does **not** grant deep reflection into private members.
- An **open** package lets code in authorized modules use reflection to bypass Java language access checks. For `Module.getResourceAsStream`, `opens` also governs access to non-`.class` resources located inside that package.
- `opens p to demo.client;` opens the package solely to `demo.client`; `opens p;` opens it unconditionally to every module. `open module ...` opens every package at runtime, which is usually far too broad for a well-encapsulated library.

### 2.2. Three resource-reading APIs to distinguish

| API | Path Format | Key Characteristics |
| --- | --- | --- |
| `Module.getResourceAsStream("a/b/file.txt")` | Resource path relative to module root; a leading `/` if present is stripped | When the file resides in a named module's package, external callers see it only if the package is **open to the caller module**. Callers inside the owning module can read their own module's resources. |
| `SomeClass.class.getResourceAsStream("file.txt")` | Without leading `/`, relative to `SomeClass`'s package; with leading `/`, absolute from module/classpath root | Inside a named module, still obeys encapsulation like `Module.getResourceAsStream`; cannot bypass `opens`. |
| `ClassLoader.getResourceAsStream("a/b/file.txt")` | Absolute resource name separated by `/`; **no** leading `/` | For non-`.class` resources inside a named module's package, general `ClassLoader` lookup requires the package to be **opened unconditionally** (even when called from the owning module). `opens ... to ...` is not enough. |

A call may return `null` when the file is missing, the path is wrong, the module is unresolved, the class loader cannot see it, or the resource is encapsulated. **Never infer solely from `null` that a file does not exist**, nor infer solely from `null` that access was denied.

Note that `Module.getResourceAsStream` makes an encapsulation exception for names ending in `.class`; that exists for JPMS class/resource lookup semantics, **not** as an invitation to slap a `.class` suffix onto private data files to bypass encapsulation.

### 2.3. Conditional reflection check

~~~java
Class<?> type = Class.forName("demo.lib.internal.Secret");
java.lang.reflect.Method method = type.getDeclaredMethod("token");
boolean canDeepReflect = method.trySetAccessible();
~~~

This is an **illustrative snippet**, incorporated into the full program in Section 4. Even though `Class.forName(...)` obtains the `Class<?>` object and `getDeclaredMethod(...)` inspects metadata for the private method, **invoking it** remains guarded. From another module, `trySetAccessible()` returns `false` unless the package is appropriately open. With `setAccessible(true)`, a denied call typically throws `java.lang.reflect.InaccessibleObjectException`. Plain `exports` does not permit bypassing private access checks.

Do not swallow exceptions and blindly proceed to `invoke`. Check the boolean result explicitly and fall back to a public API when reflection is not allowed.

## 3. Project Layout: Two Modules and Two Resources

Create the following directories and files. All code uses Java 17+ and applies to modern Java as well.

~~~text
jpms-resource-lab/
└── src/
    ├── demo.lib/
    │   ├── module-info.java
    │   ├── global.txt
    │   └── demo/
    │       └── lib/
    │           ├── api/
    │           │   └── Assets.java
    │           └── internal/
    │               ├── Secret.java
    │               └── secret.txt
    └── demo.client/
        ├── module-info.java
        └── demo/
            └── client/
                └── Main.java
~~~

**Convention:** `src/demo.lib` and `src/demo.client` are the source roots for each named module. `global.txt` sits **at the root of module `demo.lib`**, whereas `secret.txt` sits **inside package `demo.lib.internal`**, which is a real package because it contains `Secret.java`. This setup lets us verify encapsulation boundaries accurately.

Create the text files in UTF-8 (no BOM needed):

- `src/demo.lib/global.txt` containing only: `public-resource`
- `src/demo.lib/demo/lib/internal/secret.txt` containing only: `private-resource`

Never place real passwords, tokens, or operational secrets into resources inside a distributed artifact. The filename `secret.txt` in this lab merely demonstrates access rules; **JPMS encapsulation is not encryption and does not protect contents from someone who possesses the JAR file**.

### 3.1. `src/demo.lib/module-info.java` — initial setup keeping internal package closed

~~~java
module demo.lib {
    exports demo.lib.api;
}
~~~

Neither `opens demo.lib.internal` nor `exports demo.lib.internal` is declared. The client only receives compile-time access to `demo.lib.api`.

### 3.2. `src/demo.lib/demo/lib/api/Assets.java` — API reading from inside its own module

~~~java
package demo.lib.api;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Assets {
    private Assets() {}

    public static String readFromInside() throws IOException {
        try (InputStream in = Assets.class.getModule().getResourceAsStream(
                "demo/lib/internal/secret.txt")) {
            if (in == null) {
                throw new IOException("Resource missing");
            }
            return new String(in.readAllBytes(), StandardCharsets.UTF_8).trim();
        }
    }
}
~~~

`Assets` is exported via package `demo.lib.api`. When `Assets` invokes `getResourceAsStream`, **the caller belongs to `demo.lib` itself**, so it can read files in its internal package **without opening that package externally**.

This is the preferred pattern in real applications: the owning module reads and validates its own data and returns sanitized results through a public API, rather than letting clients reach directly into internal resources.

`try (InputStream in = ...)` ensures the stream closes even on error. `readAllBytes()` suits small files; for large files, stream in chunks with explicit size limits and encoding.

### 3.3. `src/demo.lib/demo/lib/internal/Secret.java` — class for the reflection test

~~~java
package demo.lib.internal;

public final class Secret {
    private static String token() {
        return "secret-method";
    }
}
~~~

The class is declared `public`, yet its package is unexported, so clients cannot `import demo.lib.internal.Secret;` as a normal public API. Moreover, `token()` is `private static`; even exporting the package would not make it publicly callable.

### 3.4. `src/demo.client/module-info.java` — client declaring its dependency

~~~java
module demo.client {
    requires demo.lib;
}
~~~

`requires demo.lib` lets `demo.client` read `demo.lib` so it can import `demo.lib.api.Assets`. It does **not** grant deep reflection rights and does not make resources inside closed packages visible.

### 3.5. `src/demo.client/demo/client/Main.java` — access verification program

~~~java
package demo.client;

import demo.lib.api.Assets;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;

public final class Main {
    private static String read(InputStream in) throws Exception {
        if (in == null) {
            return "DENIED_OR_MISSING";
        }
        try (in) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8).trim();
        }
    }

    public static void main(String[] args) throws Exception {
        Module library = ModuleLayer.boot().findModule("demo.lib").orElseThrow();
        String resource = "demo/lib/internal/secret.txt";

        System.out.println("Inside module: " + Assets.readFromInside());
        System.out.println("From client: "
                + read(library.getResourceAsStream(resource)));
        System.out.println("Root resource: "
                + read(library.getResourceAsStream("global.txt")));
        System.out.println("ClassLoader: "
                + read(ClassLoader.getSystemResourceAsStream(resource)));

        Class<?> secret = Class.forName("demo.lib.internal.Secret");
        Method method = secret.getDeclaredMethod("token");
        boolean allowed = method.trySetAccessible();

        System.out.println("Open to client: "
                + library.isOpen("demo.lib.internal", Main.class.getModule()));
        System.out.println("Private reflection: "
                + (allowed ? method.invoke(null) : "DENIED"));
    }
}
~~~

**Explanation of each check:**

- `ModuleLayer.boot().findModule("demo.lib")` retrieves the runtime `Module` for the library from the boot layer. Because the client `requires demo.lib`, the target module is resolved. With custom module layers, query the appropriate layer instead of assuming boot.
- `Assets.readFromInside()` demonstrates that a module **reading its own resource** differs from an external client reading it.
- `library.getResourceAsStream(resource)` is invoked **from `demo.client` code**, so package open permissions are checked against `demo.client` as the caller module.
- `library.getResourceAsStream("global.txt")` reads a resource at the **module root**, outside package `demo.lib.internal`; it remains readable even while the internal package stays closed.
- `ClassLoader.getSystemResourceAsStream(resource)` shows that general class-loader lookup does **not** behave identically to module-aware lookup.
- `Class.forName` and `getDeclaredMethod` locate the class and method metadata, whereas `trySetAccessible` tests whether language access checks may be suppressed.
- `method.invoke(null)` is valid because `token()` is `static`. Invoke only after access is granted to avoid unnecessary exceptions.

The string `DENIED_OR_MISSING` deliberately captures both possibilities so "denied" is not confused with "missing from packaging". In real environments, verify module permissions, paths, and artifact contents together (Section 7).

## 4. Compiling and Running the First Test

Ensure a full JDK (not a stripped-down runtime) is installed and `java -version` / `javac -version` succeed. Run commands from the `jpms-resource-lab` root directory.

### 4.1. Compiling sources into exploded modules

The following command runs cleanly in standard terminals as well as PowerShell because all Java source files are listed on **a single line**:

~~~bash
javac -encoding UTF-8 --module-source-path src -d mods src/demo.lib/module-info.java src/demo.lib/demo/lib/api/Assets.java src/demo.lib/demo/lib/internal/Secret.java src/demo.client/module-info.java src/demo.client/demo/client/Main.java
~~~

`--module-source-path src` indicates that subdirectories under `src` are named after modules; `-d mods` creates:

~~~text
mods/
├── demo.lib/
│   ├── module-info.class
│   └── demo/lib/
│       ├── api/Assets.class
│       └── internal/Secret.class
└── demo.client/
    ├── module-info.class
    └── demo/client/Main.class
~~~

**Important:** `javac` compiles `.java` files but **does not copy `.txt` files**. Before running, copy both resources into their matching locations in the output directory.

On **Windows PowerShell**:

~~~powershell
Copy-Item src/demo.lib/demo/lib/internal/secret.txt mods/demo.lib/demo/lib/internal/secret.txt
Copy-Item src/demo.lib/global.txt mods/demo.lib/global.txt
~~~

On **Linux/macOS**:

~~~bash
cp src/demo.lib/demo/lib/internal/secret.txt mods/demo.lib/demo/lib/internal/secret.txt
cp src/demo.lib/global.txt mods/demo.lib/global.txt
~~~

Confirm with your file manager or listing command that these files exist:

~~~text
mods/demo.lib/demo/lib/internal/secret.txt
mods/demo.lib/global.txt
~~~

Never rely on absolute development machine paths or `new File("src/...")` in production code: `src/...` paths do not exist once packaged into modular JARs. Resources must be bundled into the artifact and loaded via class or module resource APIs.

### 4.2. Running with the internal package closed

~~~bash
java --module-path mods -m demo.client/demo.client.Main
~~~

**Exact stdout** verified on JDK 21 with the initial configuration:

~~~text
Inside module: private-resource
From client: DENIED_OR_MISSING
Root resource: public-resource
ClassLoader: DENIED_OR_MISSING
Open to client: false
Private reflection: DENIED
~~~

Explanation:

1. `demo.lib.api.Assets` executes inside the resource-owning module, so it reads `private-resource` successfully.
2. `demo.client.Main` calls `library.getResourceAsStream(...)` from **outside** the closed package; the call returns `null` and our helper prints `DENIED_OR_MISSING`.
3. `global.txt` at the module root is still readable, proving the resources were copied and the Module API works.
4. Generic `ClassLoader` lookup cannot see a resource in a package that is not opened unconditionally.
5. `library.isOpen("demo.lib.internal", Main.class.getModule())` returns `false`.
6. `Method.trySetAccessible()` returns `false`, so the program cannot invoke private method `token`.

At this stage there are **no unexpected exceptions**: blocked package access is the intentional behavior of the module descriptor.

## 5. Second Test: Opening the Package **Conditionally** to the Client

Update only `src/demo.lib/module-info.java` in the **test project** to:

~~~java
module demo.lib {
    exports demo.lib.api;
    opens demo.lib.internal to demo.client;
}
~~~

The `opens ... to ...` directive allows `demo.client` specifically to access the internal package via reflection and module-aware resource lookup. It does not expose the package as a public API to other modules.

Recompile from the root directory after **clearing only the lab's `mods` output directory** (or writing to a fresh output directory), and copy both resource files again as in Section 4.1:

~~~bash
javac -encoding UTF-8 --module-source-path src -d mods src/demo.lib/module-info.java src/demo.lib/demo/lib/api/Assets.java src/demo.lib/demo/lib/internal/Secret.java src/demo.client/module-info.java src/demo.client/demo/client/Main.java
java --module-path mods -m demo.client/demo.client.Main
~~~

**Exact stdout** after copying the resources back:

~~~text
Inside module: private-resource
From client: private-resource
Root resource: public-resource
ClassLoader: DENIED_OR_MISSING
Open to client: true
Private reflection: secret-method
~~~

Two key changes:

- `Module.getResourceAsStream` from client code now reads the resource because the package is **open to `demo.client`**.
- `trySetAccessible` succeeds, so `method.invoke(null)` returns `secret-method`.

Yet `ClassLoader.getSystemResourceAsStream(...)` **still returns `null`** despite the qualified `opens`! This is not a JDK bug. Generic `ClassLoader` lookup only reveals non-`.class` resources in named-module packages when those packages are **opened unconditionally**.

If access is only meant for one specific framework or client, keep `opens ... to ...` and use a module-aware API or a public API exposed by the owning module—rather than switching to unconditional `opens` just to accommodate `ClassLoader`.

## 6. Third Test: Opening the Package Unconditionally

To observe the difference, change `module-info.java` in the **test fixture** to:

~~~java
module demo.lib {
    exports demo.lib.api;
    opens demo.lib.internal;
}
~~~

Clear the old `mods` output, recompile, and copy the resources as before. Run `java --module-path mods -m demo.client/demo.client.Main`. Output:

~~~text
Inside module: private-resource
From client: private-resource
Root resource: public-resource
ClassLoader: private-resource
Open to client: true
Private reflection: secret-method
~~~

Now `ClassLoader` can see `private-resource` because the package is opened unconditionally. In exchange, any other module with an appropriate reference can also reflect into private members of that package.

**Architectural takeaway:** "It works" does not mean the configuration is right. For internal code, prefer `exports` on a narrow facade API or `opens p to m` for the intended consumer; do not open a package to every module out of convenience. Use `opens p;` or `open module` only with clear justification, appropriate scope, and matching tests.

## 7. Experimentally Verified Comparison Table

Results across all three runs with **two named modules** and both resources properly copied into the output:

| Check | Without `opens` | `opens demo.lib.internal to demo.client` | `opens demo.lib.internal` |
| --- | --- | --- | --- |
| `Assets.readFromInside()` | `private-resource` | `private-resource` | `private-resource` |
| Client calling `Module.getResourceAsStream` in internal package | `DENIED_OR_MISSING` | `private-resource` | `private-resource` |
| Client calling `Module.getResourceAsStream("global.txt")` | `public-resource` | `public-resource` | `public-resource` |
| Client calling `ClassLoader.getSystemResourceAsStream` in internal package | `DENIED_OR_MISSING` | `DENIED_OR_MISSING` | `private-resource` |
| `library.isOpen("demo.lib.internal", clientModule)` | `false` | `true` | `true` |
| `Method.trySetAccessible()` and `invoke(null)` | `DENIED` | `secret-method` | `secret-method` |

This table reflects the visibility rules of `Module` and `ClassLoader` for **non-`.class` resources**. Verified on JDK 21; the current Java SE specifications document the same per-API rules.

To automate this, have CI execute all three variants on the module path and assert stdout line by line. Never write a "package open" test by placing all classes on the classpath, because code in the **unnamed module** follows different encapsulation rules and fails to test JPMS boundaries.

## 8. `exports` and `opens` Solve Different Problems

| Directive in `module-info.java` | Compile-time Public API | Deep Reflection into Private Members from Client | Resource in Package via `Module.getResourceAsStream` from Client |
| --- | --- | --- | --- |
| Neither `exports` nor `opens` | No | No | No |
| `exports demo.lib.internal;` | Yes (public types/members) | No | No |
| `exports demo.lib.internal to demo.client;` | Yes for `demo.client` | No | No |
| `opens demo.lib.internal to demo.client;` | Does not export public API in the `exports` sense | Yes for `demo.client` | Yes for `demo.client` |
| `opens demo.lib.internal;` | Does not replace compile-time API export | Yes for all modules | Yes for all modules |

Remember:

- `requires demo.lib;` establishes *readability*: the client can read the module, without automatically gaining access to unexported packages.
- `exports p;` exposes a package's public surface across module boundaries; it does not expose private fields/methods to deep reflection.
- `opens p to target;` grants reflective access and runtime resource visibility for package `p` to a specific target module, without allowing client source code to `import` unexported classes.
- `opens p;` is broader than `opens p to target;`. In a module descriptor, this choice governs both **who may perform deep reflection** and certain resource-lookup methods.
- If a stable public API already exists, have clients call API methods rather than altering descriptors to access internals directly.

**Common scenario:** JSON/DI/ORM frameworks use reflection to access private constructors and fields. When the framework resides in its own named module, declaring `opens model.package to framework.module;` is often more accurate than `exports model.package;`. Base the target module name on the actual framework artifact in use; do not guess names or add `ALL-UNNAMED` when the caller is already a named module.

## 9. Safe Reflection Checks: `trySetAccessible` vs. `setAccessible`

### 9.1. Differences

Two methods on `AccessibleObject` request bypassing Java language access checks:

~~~java
// Illustrative snippet inside code holding a Method variable.
if (method.trySetAccessible()) {
    Object value = method.invoke(null); // Private static method from the lab.
    System.out.println(value);
} else {
    System.out.println("No access to private method");
}
~~~

`trySetAccessible()` returns `false` if access cannot be granted, allowing clean branching rather than exception-driven control flow. With `setAccessible(true)`:

~~~java
// Diagnostic snippet on an unauthorized Method.
try {
    method.setAccessible(true);
    System.out.println(method.invoke(null));
} catch (java.lang.reflect.InaccessibleObjectException denied) {
    System.out.println("Module does not open the package to caller");
}
~~~

In the closed-package variant of this lab, `setAccessible(true)` throws `InaccessibleObjectException`. Do not catch `RuntimeException` indiscriminately and pretend reflection succeeded.

**Note:** `getDeclaredMethod` can throw `NoSuchMethodException` on a wrong name/signature; `Class.forName` can throw `ClassNotFoundException` if the class is missing from the module/path; `Method.invoke` can throw `InvocationTargetException` if the invoked method itself throws. These errors are **distinct** from a package not being `opens`-ed. Our sample uses `trySetAccessible` to cleanly isolate the "unauthorized" case before invocation.

### 9.2. Using `Module.isOpen` and `isExported` for diagnostics

~~~java
// Illustrative snippet: library is Module demo.lib; client is Module demo.client.
boolean openToClient = library.isOpen("demo.lib.internal", client);
boolean exportedToClient = library.isExported("demo.lib.internal", client);
~~~

`isOpen` reports runtime package openness; `isExported` reflects export access. Do not draw conclusions from **a single boolean alone**: Java might be running with a different module path, a custom dynamic layer, or command-line flags altering module access.

Nor do these booleans prove that `secret.txt` exists or that a method name is spelled right. Always check permissions, file layout, resource lookup, and the actual reflection call together.

### 9.3. Command-line `--add-opens` is only a controlled diagnostic/adaptation escape hatch

Against the closed-package configuration of this lab, you can **test temporarily**:

~~~bash
java --add-opens demo.lib/demo.lib.internal=demo.client --module-path mods -m demo.client/demo.client.Main
~~~

This opens `demo.lib`'s package exclusively to `demo.client` for that run without editing `module-info.java`. Behavior for `Module` lookup and reflection matches `opens ... to demo.client;`, while generic `ClassLoader` lookup still requires unconditional opens per contract.

**Do not treat `--add-opens` as a default production solution.** If you own the code, fix the descriptor or API properly. For third-party libraries outside your control, grant the narrowest scope possible, document why, and re-test on upgrades. Avoid `--add-opens ...=ALL-UNNAMED` when the actual caller is a named module unless specifically justified.

## 10. `Class.getResourceAsStream` and Path Pitfalls

### 10.1. Relative paths vs. absolute paths

Suppose `secret.txt` sits next to `Secret.class` in package `demo.lib.internal`:

~~~java
// Illustrative snippet inside demo.lib code where Secret.class lives.
Secret.class.getResourceAsStream("secret.txt");
Secret.class.getResourceAsStream("/demo/lib/internal/secret.txt");
~~~

Both calls can resolve that resource because:

- `"secret.txt"` is resolved relative to `Secret`'s package.
- `"/demo/lib/internal/secret.txt"` is treated as an absolute name, stripping the leading `/` before searching the module.

Meanwhile, `Module.getResourceAsStream("demo/lib/internal/secret.txt")` resolves from the module root without prepending a package. `ClassLoader.getResourceAsStream("demo/lib/internal/secret.txt")` also takes an absolute path, yet enforces stricter general encapsulation rules.

**Never treat these APIs as interchangeable just because their call sites look similar**: which module represents the caller, whether the resource's package is open, and how paths are normalized all matter.

### 10.2. Resource inside a package vs. resource at the module root

The `global.txt` result in this lab illustrates a file **at the module root**, outside any Java package. Conversely, `demo/lib/internal/secret.txt` belongs to `demo.lib.internal` because that package actually exists in the module. This distinction determines whether `Module.getResourceAsStream` enforces `opens`.

Never move sensitive configuration files or secrets to the module root just to "make them readable"; anyone holding the artifact can still extract files from any package or JAR entry. To protect secrets, use a secret manager or secure store backed by OS/system access controls.

### 10.3. Do not rely on IDE source directory paths

The following code may "work in the IDE" while failing proper resource packaging:

~~~java
// WRONG when assuming every production environment has a source tree:
java.nio.file.Files.readString(
        java.nio.file.Path.of("src/demo.lib/demo/lib/internal/secret.txt"));
~~~

Once packaged into a modular JAR, `src/...` vanishes. Let your build tool place resources into the compiled output and JAR, and read them with `Module`/`Class` resource APIs. For external files meant to be edited by operators at runtime, intentionally configure an external filesystem path—that is a **different use case** from bundled resources.

## 11. Packaging a Modular JAR and Post-Build Verification

Both resources must be present in `demo.lib`'s artifact. In our manual build, after compiling and copying resources, create the modular JAR:

~~~bash
jar --create --file demo.lib.jar -C mods/demo.lib .
jar --describe-module --file demo.lib.jar
~~~

`jar --describe-module` verifies the packaged module descriptor. You must still verify resources by listing JAR entries or running an integration test, because the module descriptor alone cannot prove `secret.txt` was packaged into the artifact.

On Linux/macOS:

~~~bash
jar --list --file demo.lib.jar
~~~

On Windows PowerShell, use the exact same command `jar --list --file demo.lib.jar`. The entry listing must include at least:

~~~text
module-info.class
global.txt
demo/lib/api/Assets.class
demo/lib/internal/Secret.class
demo/lib/internal/secret.txt
~~~

Entry order does not matter. Whenever you edit an `opens` directive, recompile and repackage the JAR before running on the updated module path; do not edit `module-info.java` and forget to rebuild.

In Maven or Gradle, `src/main/resources` is typically copied into the artifact per build configuration; the path **inside the JAR** is what governs `getResourceAsStream`. Inspect the actual built artifact rather than assuming source paths map identically at runtime.

## 12. Better Approach When a Module Must Control Data Access

Rather than forcing clients to know internal resource paths and opening packages, a library module can expose a narrow facade:

~~~java
package demo.lib.api;

import java.io.IOException;

public final class PublicSettings {
    private PublicSettings() {}

    public static String publicLabel() throws IOException {
        // Expose only validated data, never the entire raw config.
        return Assets.readFromInside();
    }
}
~~~

This is an **illustrative extension snippet**, not part of the five minimal `.java` files in the test lab. To compile it, save it at `src/demo.lib/demo/lib/api/PublicSettings.java` and include it in the build. Never use an API like this verbatim to leak secrets; it simply illustrates how a public facade controls what gets returned.

Reusable design principles:

1. A resource-owning module can read, validate, and return filtered data through an `exports`-ed API.
2. When clients need dynamic implementations, prefer `ServiceLoader` with proper `uses`/`provides` declarations over reflecting into private implementations.
3. Only `opens` a package when a framework or runtime genuinely requires deep reflection; use qualified `opens` when the target module is known.
4. Never store credentials or long-lived secrets in resources shipped inside JARs. Encapsulation defines an API boundary, not protection against reading the artifact file directly.
5. Write integration tests that run **on the real module path** to catch differences between IDE/classpath runs and production deployment.
6. Avoid editing `module-info.java` merely to satisfy a more convenient lookup call; first consider `Module.getResourceAsStream` from the proper caller or a module-managed API.

## 13. Diagnosing Test Failures

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| `getResourceAsStream` returns `null` even inside `Assets` | File wasn't copied to output, misspelled name, or wrong letter case | Verify `mods/demo.lib/demo/lib/internal/secret.txt` and exact entry names in the JAR. |
| `Assets` succeeds, client fails to read | Package is not open to client module | Check `module-info.java` and `Module.isOpen(package, clientModule)`. |
| `Module` lookup works, `ClassLoader` lookup still `null` | Package only has `opens ... to demo.client` | Expected behavior: `ClassLoader` requires unconditional `opens` for resources in named-module packages. |
| `trySetAccessible() == false` | Package is not open to caller module, or other Java access rules failed | Check `Module.isOpen`, actual caller module, and target method. |
| `setAccessible(true)` throws `InaccessibleObjectException` | JPMS refuses to suppress access checks | Use a public API or qualified `opens` if justified; avoid bypassing controls. |
| `Class.forName` throws `ClassNotFoundException` | Module unresolved, wrong class name, class missing from output | Check module path, dependencies, package name, and JAR entries. |
| `NoSuchMethodException` | Wrong method name or parameter types | Pass exact signature to `getDeclaredMethod(name, types...)`. |
| `IllegalAccessException` on `invoke` | Insufficient access rights on the method | Check `trySetAccessible` result before calling `invoke`. |
| `InvocationTargetException` | Invoked method threw an exception itself | Inspect `getCause()`; do not misdiagnose as an unopened module. |
| `java.lang.module.FindException` / `ResolutionException` | Module missing or unresolvable on module path | Check module names, artifacts, versions, split packages, and `requires` edges. |
| Passes on classpath, fails on module path | Classpath code runs in the unnamed module with different rules | Run explicitly via `java --module-path ... -m ...`; do not mix scopes. |
| Descriptor edited, output unchanged | Build output/JAR stale, or command runs old artifact | Clean the test output directory and rebuild; inspect with `jar --describe-module`. |

**Ordered troubleshooting workflow:**

1. Confirm code runs in a named module: `Main.class.getModule().isNamed() == true`.
2. Print `module.getName()` and inspect the active `ModuleLayer`; confirm `demo.lib` resolved.
3. Verify the resource actually exists inside the output directory or JAR under the **canonical relative path**.
4. If internal module code reads it while external code cannot, check `isOpen(package, callerModule)` and resource location.
5. If reflection fails, distinguish `ClassNotFoundException`, `NoSuchMethodException`, `trySetAccessible()==false`, `InaccessibleObjectException`, and exceptions thrown inside the target method.
6. Only after isolating the root cause decide whether to adjust descriptors or resource APIs.

Never handle missing permissions by catching broad `Throwable`/`Exception` and returning a potentially unsafe default configuration. When a file is required for correctness or security, fail clearly and fail fast.

## 14. Positive and Negative Tests to Include in CI

A solid access-control test suite should cover at least:

- **Negative – closed package:** internal resource is readable by the library module; external caller receives `null`; `trySetAccessible() == false`.
- **Positive – qualified opens:** client can read via `Module.getResourceAsStream` and perform private reflection when opened to it; generic `ClassLoader` lookup still cannot see the packaged resource.
- **Positive – unconditional opens:** generic `ClassLoader` lookup finds the resource; this test also highlights the broader exposure scope.
- **Module-root resource:** `global.txt` remains readable across all three variants.
- **Negative – missing resource packaging:** intentionally omit `secret.txt` from output/JAR to ensure tests catch missing files rather than confusing them with access denial.
- **Negative – wrong path/case:** verify especially on case-sensitive filesystems, as JAR paths are strictly case-sensitive.
- **Negative – wrong reflective method name:** distinguish `NoSuchMethodException` from missing module access.
- **Real build artifact:** run against the project's built modular JARs, not only inside the IDE.

A good test suite **must not pass `--add-opens` across the entire pipeline** if its goal is to verify module descriptors; that flag can cause negative tests to pass erroneously. Keep test module/path configurations close to production.

## 15. Self-Check Questions

**Question 1.** With `requires demo.lib;` already declared, why can `demo.client` still not read `secret.txt` inside `demo.lib.internal`?

Because `requires` only establishes module readability. Resources inside a closed package of a named module remain subject to JPMS resource encapsulation; external callers need appropriate `opens` access or must use an API exposed by the library.

**Question 2.** Why can `Assets.readFromInside()` read `secret.txt` even when `demo.lib.internal` is not `opens`-ed?

Because `Assets` belongs to the same module that owns the resource. Package openness governs callers in other modules; keeping a package private does not prevent the owning module from reading its own resources.

**Question 3.** Why does `opens demo.lib.internal to demo.client;` let `Module.getResourceAsStream` succeed while `ClassLoader.getSystemResourceAsStream` still returns `null`?

Because generic `ClassLoader` lookup for non-`.class` resources inside a named-module package requires the package to be **opened unconditionally**; qualified `opens` only authorizes the explicitly named target modules.

**Question 4.** Why does `Class.forName("demo.lib.internal.Secret")` succeed while `trySetAccessible()` returns `false`?

Because resolving a class's metadata does not grant permission to suppress Java language access checks or invoke private methods across module boundaries.

**Question 5.** Does `exports demo.lib.internal;` cause `Method.trySetAccessible()` on `private static token()` to succeed?

Not by itself. `exports` exposes the public API surface; private deep reflection from another module requires appropriate `opens` or another API-permitted mechanism.

**Question 6.** Why must you rebuild and recopy resources after every edit to `module-info.java`?

Because the JVM reads compiled module descriptors, and `javac` does not automatically copy non-Java resource files into `-d`. Running stale binaries produces results that do not reflect updated sources.

**Question 7.** Should you place a production API key in `secret.txt` and rely on omitting `opens` for security?

No. JPMS encapsulation does not prevent anyone holding the JAR from extracting its contents; use dedicated secrets management and artifact/system-level access controls.

**Question 8.** If you genuinely want clients to read one vetted configuration value, which approach is best?

Prefer an exported public facade in the library module that reads and filters data internally. Grant direct `opens` only when intentionally part of the contract, such as frameworks needing reflective package access.

## 16. Decision Summary

~~~text
Need to read a named module's resource?
    |
    +-- Code in the same module?
    |      +-- Use Class/Module resource API and close the stream.
    |
    +-- Code in another module?
           |
           +-- Public API provided by the owning module?
           |      +-- Yes: use the API; don't open packages needlessly.
           |
           +-- Must read package resource directly?
                  +-- Use Module.getResourceAsStream.
                  +-- Verify package is open to caller module.
                  +-- If unauthorized: fail-fast / narrow descriptor scope.

Need reflection on a private member?
    |
    +-- Exported public API alternative exists?
    |      +-- Yes: prefer the public API.
    |
    +-- Deep reflection across module boundary unavoidable?
           +-- Check isOpen / trySetAccessible.
           +-- Conditionally open package to the specific module if justified.
           +-- Never use Class.forName as an access check.
~~~

**Conclusion:** JPMS cleanly separates **reading a module**, **accessing its public API**, **reading runtime resources**, and **deep reflection**. A resource can exist yet be invisible from another module; a class can be resolved yet its private methods remain uninvocable. This two-module lab with three `opens` variants exposes those exact boundaries before deploying to real systems.

## 17. Current Standard References

- [Oracle Java SE 26 — `Module.getResourceAsStream`, `isOpen`, and `isExported`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html)
- [Oracle Java SE 26 — `Class.getResourceAsStream` and path rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html)
- [Oracle Java SE 26 — `ClassLoader.getResourceAsStream` in named modules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html)
- [Oracle Java SE 26 — `AccessibleObject.trySetAccessible` and `setAccessible`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Oracle Java SE 26 — `InaccessibleObjectException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html)
- [Oracle Java SE 26 — `Method.invoke` and `getDeclaredMethod`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html)
- [Oracle Java SE 26 — Java launcher `--module-path`, `--add-opens`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java Language Specification — `7.7 Module Declarations`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html#jls-7.7)
