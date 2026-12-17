# LinkageError, NoSuchMethodError, and Incompatible Library Errors

## Lesson Objectives

After this lesson, you will be able to:

- Explain why an application that compiles cleanly can still fail when the JVM loads or links classes.
- Distinguish missing-class errors, missing-method/field errors, member-kind change errors, and access permission errors.
- Explain `LinkageError`, `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, `IncompatibleClassChangeError`, and `NoClassDefFoundError`.
- Recognize API changes that break binary compatibility and understand why compile-time dependencies can differ from runtime dependencies.
- Investigate the actual JAR version loaded using `javap`, dependency trees, class-loading logs, and JDK tools.
- Propose verifiable fixes when an application encounters incompatible library errors.

## 1. Why Does Compilation Succeed While Runtime Still Fails?

The compiler checks source code against the classes and libraries present in the build environment. During compilation, the compiler writes symbolic references to classes, fields, and methods into `.class` files. These references describe the class name, member name, and descriptor the JVM needs to locate the exact component at runtime.

The runtime environment can differ from the build environment. For example:

- The application was compiled against `library-api-2.jar`, which contains the method `calculateTotal(int, int)`.
- Upon deployment, the classpath contains `library-api-1.jar`, a version that does not yet have that method.
- The JVM loads classes from the older JAR, while the application's bytecode still requires the method seen by the compiler.
- When the JVM resolves the method reference, it cannot find a method with the required name and descriptor, so it throws `NoSuchMethodError`.

This is a binary linkage error. The application's `.class` file may be completely structurally valid and have passed compilation, yet the API assumptions it references no longer hold true for the classes actually loaded.

This kind of error commonly appears after upgrading or downgrading dependencies, deploying with a missing JAR, using the wrong classpath, loading multiple copies of the same library, or changing class/interface structure across versions.

## 2. Where Linkage Sits in the Class Lifecycle

The JVM does not simply read bytecode and execute it immediately. A class goes through loading, linking, and initialization steps. In the JVM model, linking comprises verification, preparation, and resolution; resolution may be performed eagerly or deferred depending on the implementation and when a reference is needed.

```mermaid
flowchart TD
    A[Class loader finds and reads bytes] --> B[Loading: create class definition]
    B --> C[Linking]
    C --> D[Verification: check class and bytecode]
    D --> E[Preparation: allocate static fields and default values]
    E --> F[Resolution: resolve symbolic references]
    F --> G[Initialization: run static initializers]
    G --> H[Use class and execute methods]
    F --> X{Is reference valid?}
    X -->|No| Y[LinkageError or specific linkage error]
    X -->|Yes| G
```

The diagram depicts the conceptual order. The JVM may resolve certain symbolic references later than initial linking, when the instruction or member is actually used. Hence, a linkage error can appear only when a code branch executes for the first time, even though the class was loaded earlier.

### 2.1. What Is a Symbolic Reference?

A class file does not necessarily store memory addresses of methods or fields. Instead, the constant pool stores symbolic references such as:

- `CONSTANT_Class`: class or interface name.
- `CONSTANT_Fieldref`: reference to a class field.
- `CONSTANT_Methodref`: reference to a class method.
- `CONSTANT_InterfaceMethodref`: reference to an interface method.
- `CONSTANT_NameAndType`: member name and corresponding descriptor.

When a reference is needed, the JVM resolves it according to JVMS rules. This process locates the relevant class/interface, inspects the member, and checks access permissions. If the reference cannot be satisfied, the JVM may throw an error in the `LinkageError` family.

For example, bytecode may contain a call to method `com.example.PriceCalculator.calculateTotal:(II)I`. The descriptor `(II)I` specifies two `int` parameters and an `int` return type. If runtime only has `calculateTotal(long, long)` or a method returning `long`, the descriptor does not match the old reference.

At the JVM level, a method descriptor includes the return type. Java source does not permit overloading solely by return type, yet changing the return type between two library versions still breaks binary compatibility because the binary descriptor changes.

### 2.2. Verification Differs from Resolution

These two steps are often confused:

- **Verification** checks the validity of the class file and bytecode: structure, operand stack types, control flow, and JVM constraints.
- **Resolution** turns symbolic references into corresponding runtime references while checking conditions such as existence of the class, method/field, and access permissions.

A class can pass verification yet fail during method resolution because the runtime library lacks a method required by bytecode. Conversely, structurally invalid or type-invalid bytecode can be rejected right during verification with `VerifyError`.

## 3. `LinkageError` and Common Subclasses

`LinkageError` is an `Error` subclass indicating the JVM encountered an issue linking one class with other classes or interfaces. It is not an ordinary business exception. Common subclasses include:

| Error | Common Meaning | Typical Causes |
|---|---|---|
| `NoSuchMethodError` | Method required by bytecode not found | Method removed, renamed, parameter types changed, or return type changed |
| `NoSuchFieldError` | Referenced field not found | Field removed, renamed, or structure changed |
| `AbstractMethodError` | Runtime needs to invoke an abstract method for which the receiver lacks a matching implementation | Interface or superclass changed; older implementation has not provided the new method |
| `IncompatibleClassChangeError` | Class/interface kind or structure is incompatible with compile-time assumptions | Class changed to interface, or static method changed to instance and vice versa |
| `IllegalAccessError` | Bytecode no longer has permission to access a member it compiled against | Reduced visibility or changed module/access boundaries |
| `NoClassDefFoundError` | JVM needs a class definition but cannot find or use it | Missing class at runtime, or class previously failed initialization |
| `VerifyError` | Bytecode failed verification | Malformed generated/transformed bytecode or incompatible with runtime types |
| `ClassFormatError` | Class file is malformed or structurally invalid | Corrupted artifact or bytecode generator produced an invalid file |

`NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, `IllegalAccessError`, and certain structural-change errors are specific forms of `IncompatibleClassChangeError`. They all sit under the `LinkageError` branch.

Not every error arising while running an application is a `LinkageError`. For instance, `ClassCastException`, `NullPointerException`, configuration errors, or network errors have different causes, even if they occasionally appear after changing dependencies.

## 4. `NoSuchMethodError`: Method Existed at Compile Time, Missing at Runtime

### 4.1. How It Happens

`NoSuchMethodError` typically occurs when bytecode contains a symbolic reference to a method, yet the class/interface loaded by the JVM at runtime does not provide a matching method with the name and descriptor required by the reference.

Changes that can cause this error include:

- Removing the method from the library.
- Renaming the method.
- Changing the parameter list or parameter types.
- Changing the return type, which alters the binary descriptor.
- Moving the method to another type in a way that prevents the old symbolic reference from resolving.
- Runtime loading the wrong library version that lacks the method the application compiled against.

For example, an application compiles against the API:

```java
package com.example.billing;

public class PriceCalculator {
    public int calculateTotal(int price, int quantity) {
        return price * quantity;
    }
}
```

The application's bytecode references the method with descriptor `(II)I`. If runtime loads a class version that only has:

```java
package com.example.billing;

public class PriceCalculator {
    public long calculateTotal(long price, long quantity) {
        return price * quantity;
    }
}
```

then the new method has descriptor `(JJ)J`, which differs from `(II)I`. The JVM does not automatically adapt the old call to the new call simply because the method names match. When resolving the old reference, the JVM can throw `NoSuchMethodError`.

### 4.2. Reproducing With Two Library Versions

You can reproduce the error in a small project by creating two versions of the same API.

**Version 1 — used to compile the application:**

```java
package com.example.billing;

public class PriceCalculator {
    public int calculateTotal(int price, int quantity) {
        return price * quantity;
    }
}
```

**Application compiled against Version 1:**

```java
import com.example.billing.PriceCalculator;

public class Checkout {
    public static void main(String[] args) {
        var calculator = new PriceCalculator();
        System.out.println(calculator.calculateTotal(120, 3));
    }
}
```

**Version 2 — placed onto the runtime:**

```java
package com.example.billing;

public class PriceCalculator {
    public long calculateTotal(long price, long quantity) {
        return price * quantity;
    }
}
```

If `Checkout` is compiled against Version 1 yet run with Version 2, bytecode still requires `(II)I`; the runtime class only provides `(JJ)J`. This is a classic example of a binary compatibility error.

### 4.3. How to Read the Error Message

The message may look like:

```text
Exception in thread "main" java.lang.NoSuchMethodError:
  'int com.example.billing.PriceCalculator.calculateTotal(int, int)'
    at com.example.Checkout.main(Checkout.java:7)
```

Break the information into three parts:

1. **Error type:** `NoSuchMethodError` indicates the symbolic reference to the method could not be resolved.
2. **Method sought:** the class name, method name, and signature shown in the message tell you what bytecode expected.
3. **Call site:** the stack trace tells you where the application performed the call. It does not necessarily tell you where the wrong dependency was loaded from; you must trace the actual class origin.

If the message states incompatible static/instance method or abstract method, pay attention to the specific error subtype rather than grouping all situations under `NoSuchMethodError`.

## 5. Distinguishing Closely Related Linkage Errors

### 5.1. `NoSuchMethodError` and `NoSuchFieldError`

Both errors share the same nature: bytecode requests a member via a symbolic reference, yet runtime cannot find a matching member.

```java
// Bytecode was compiled against this field:
public static final String VERSION = "v1";
```

If the field is removed from the runtime class or its descriptor/type changes, the old reference can fail with `NoSuchFieldError`.

Note: compile-time `static final` constants of primitive or `String` type can be embedded directly into client bytecode by the compiler. In that case, the client does not necessarily read the field at runtime, so changing the constant's value does not always produce `NoSuchFieldError`. To check whether a client actually references the field or inlined the value, use `javap -c -v`.

### 5.2. `AbstractMethodError`

`AbstractMethodError` typically occurs when the JVM needs to dispatch a method, yet the actual runtime class of the object does not supply a matching concrete implementation.

For example, an older interface version has:

```java
public interface PaymentProcessor {
    void pay();
}
```

An implementation compiled against this version:

```java
public class CardProcessor implements PaymentProcessor {
    public void pay() {
        // Process payment
    }
}
```

Later, the interface is updated to add an abstract method:

```java
public interface PaymentProcessor {
    void pay();
    void refund();
}
```

If runtime pairs the new interface with the old implementation and the application calls `refund()` on `CardProcessor`, the implementation may lack the corresponding method. The JVM can throw `AbstractMethodError` when dispatching the call.

In plugin systems or containers, this situation can happen when an API interface is upgraded while a plugin has not been rebuilt.

### 5.3. `IncompatibleClassChangeError`

This error indicates a class/interface or member usage changed in a way incompatible with the assumptions recorded in bytecode.

For example, a client compiled against a static method:

```java
public class IdGenerator {
    public static String nextId() {
        return "A-100";
    }
}
```

Yet runtime loads a class having an instance method with the same name:

```java
public class IdGenerator {
    public String nextId() {
        return "A-100";
    }
}
```

Client bytecode uses a static invocation, whereas the runtime class defines an instance method. This is an incompatible change in method kind; the JVM can throw `IncompatibleClassChangeError`.

Other situations include a class referenced as a class while runtime defines it as an interface, or vice versa.

### 5.4. `IllegalAccessError`

A method or field may still exist, yet no longer be accessible from client bytecode. For instance, a library changes a `public` method to package-private or `private`, or changes module configuration, removing the access right the client relied upon.

```java
// Old library version
public class TokenService {
    public String issue() { return "token"; }
}
```

```java
// New library version
public class TokenService {
    private String issue() { return "token"; }
}
```

If the client was compiled to call `issue()` and runtime loads the new version, the JVM can throw `IllegalAccessError`. This error differs from `NoSuchMethodError`: the member still exists, yet access permissions no longer satisfy the reference.

### 5.5. `NoClassDefFoundError` and `ClassNotFoundException`

These two errors are often loosely called "missing class", yet they arise in different contexts:

| Situation | Typical Outcome |
|---|---|
| Application calls `Class.forName("...")` or `ClassLoader.loadClass()` and the class is not found | `ClassNotFoundException` — checked exception |
| JVM resolves a symbolic reference to a class but cannot locate the required definition | `NoClassDefFoundError` — `LinkageError` |
| Class previously failed during initialization and is later used again | Can encounter `NoClassDefFoundError` with a message like `Could not initialize class` |

Therefore, when seeing `NoClassDefFoundError`, do not check only whether the JAR exists. Inspect earlier logs for an initial class initialization failure, dependency loading failure, or a class loader unable to define the class.

## 6. Binary Compatibility and Risky API Changes

A Java library can be source-compatible without being binary-compatible, or vice versa. Once a client has been compiled, its bytecode depends on the class structure and descriptors seen by the compiler at build time.

Changes that commonly carry a risk of breaking binary compatibility include:

| Library Change | Runtime Risk |
|---|---|
| Removing or renaming a method called by clients | `NoSuchMethodError` |
| Changing parameter types or return type of a method | `NoSuchMethodError` because old descriptor no longer matches |
| Removing or renaming a field read/written by clients | `NoSuchFieldError` |
| Reducing visibility of a method/field | `IllegalAccessError` |
| Changing a static method to an instance method or vice versa | `IncompatibleClassChangeError` |
| Adding an abstract method to an interface unimplemented by older implementations | Possibly `AbstractMethodError` on invocation |
| Changing a class to an interface or interface to a class | Possibly `IncompatibleClassChangeError` or related linkage error |
| Changing hierarchy or inheritance relationships incompatibly | Can cause linkage, verification, or dispatch errors depending on case |

Not every API change breaks compatibility. For instance, adding a new overloaded method usually does not break older client bytecode as long as the old method remains with the same descriptor and access permissions. However, adding an abstract method to an interface can affect older implementations; adding a default method can be problematic if it introduces inheritance conflicts or ambiguity in method selection rules.

When evaluating a library version upgrade, examine both API binary compatibility and behavioral changes. A library may keep signatures intact while changing semantics, causing the application to run yet produce wrong business results. Conversely, linkage errors usually indicate structural or access issues at the JVM level.

## 7. Inconsistent Dependencies: Compile Classpath vs. Runtime Classpath

### 7.1. Why Can the Two Classpaths Differ?

Build tools typically separate dependencies used for compiling, testing, and running. An artifact can appear in multiple versions due to transitive dependencies, plugins, other modules, or runtime configuration.

For example:

- Module `checkout-service` declares `billing-api:2.0`.
- Another library pulls in `billing-api:1.4`.
- The build tool's version resolution rules or exclude/force configurations determine the final version.
- During packaging, an older JAR might still get copied into the `lib` directory or container image.
- Runtime loads a different version than the one used during compilation.

The result can be `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, or another error depending on the differences between the two versions.

### 7.2. Version Conflicts and Dependency Mediation

Maven and Gradle have different dependency version resolution rules. Reading `pom.xml` or `build.gradle` alone is not enough to know exactly which JAR ends up on the runtime classpath.

With Maven, inspect the dependency tree:

```bash
mvn dependency:tree -Dverbose
```

Look for artifacts with multiple versions, dependencies marked omitted for conflict, or transitive paths pulling in older versions.

With Gradle, check dependency insight on the runtime configuration:

```bash
./gradlew dependencyInsight --dependency billing-api --configuration runtimeClasspath
```

This command reveals why a version was selected and which dependency requested it. Configuration names may vary by project type; for typical JVM applications, `runtimeClasspath` is a useful starting point.

### 7.3. Classpath Order and Duplicate Classes

If multiple JARs contain the same class name, a class loader may load the version found first according to its search order. Classpath ordering, container configuration, plugin loaders, or frameworks can yield different outcomes across local, CI, and production environments.

For example, two JARs both contain:

```text
com/example/billing/PriceCalculator.class
```

The application may accidentally load the old copy even though the new library also exists in the deployment directory. Verifying "the new JAR was copied" is insufficient; you must verify which source the class loader loaded the class from.

### 7.4. Shading and Relocation

Some applications bundle dependencies into a single large JAR or use shading to relocate library packages. If shading configuration is incomplete, the artifact can contain stale class copies, service metadata, or inconsistently relocated resources. This can create conflicts or prevent runtime from finding expected components.

When using shaded/fat JARs, inspect the exact final artifact being deployed. A build dependency tree only shows inputs to packaging; it does not prove the final JAR contains no duplicate classes or broken resources.

## 8. Class Loaders and Type Identity

### 8.1. Same Class Name Does Not Necessarily Mean the Same Type

In the JVM, class identity is not based solely on binary name. The class loader that defined the class is also part of its identity. Two classes with the same name defined by two different class loaders can be two distinct types.

This commonly occurs in:

- Application servers running multiple applications in the same JVM.
- Plugin systems with separate class loaders.
- Hot-reload frameworks or modules with independent class loader lifecycles.
- Applications loading multiple library versions in isolated class loaders.

For example, an object created by `com.example.Model` in class loader A cannot necessarily be cast to `com.example.Model` defined by class loader B. The application may encounter `ClassCastException` despite both classes displaying the exact same name.

### 8.2. Parent Delegation and Isolation Scope

Class loaders typically locate classes according to a delegation strategy. The common parent-first model asks the parent loader to try loading the class first, and only then does the child loader search its own scope. Some frameworks use child-first or custom rules to isolate library versions.

Differences in delegation can cause the same application to load classes from different sources across environments. When investigating, record both the class name and the class loader that defined the class.

### 8.3. Class Loader Constraints and Linkage Errors

The JVM enforces constraints to ensure types shared across method and class loader boundaries do not conflict. If loaders define types with the same name that fail to satisfy required constraints, the JVM can reject linking or throw a linkage error. In plugin systems, design boundary APIs using types shared from a parent loader or common API module, rather than letting each plugin load an independent copy of exchanged types.

## 9. Investigating Which Class Was Actually Loaded

### 9.1. Printing Class Origin When Code Can Be Modified

To see where a class was loaded from, you can print `CodeSource`:

```java
import java.security.CodeSource;

static void printOrigin(Class<?> type) {
    CodeSource source = type.getProtectionDomain().getCodeSource();
    System.out.println("Class: " + type.getName());
    System.out.println("Loader: " + type.getClassLoader());
    System.out.println("Source: " + (source == null ? "unknown" : source.getLocation()));
}
```

`CodeSource` may have no value or may not reflect every detail of a custom class loader. Even so, it is a useful quick check for classes loaded from standard JARs or directories.

### 9.2. Enabling Class-Loading Logs

On JDK 9 and later, you can enable class loading logs:

```bash
java -Xlog:class+load=info -jar application.jar
```

Logs help determine which class was loaded and its source as visible to the JVM. On JDK 8, you can use:

```bash
java -verbose:class -jar application.jar
```

In production, class-loading logs can be quite verbose. Limit duration or filter by package/class name during collection to reduce data volume.

### 9.3. Viewing Class Loader Statistics

For a running process, `jcmd` can provide class loader statistics:

```bash
jcmd <pid> VM.classloader_stats
```

This command is useful when suspecting multiple class loaders, retained plugin loaders, or abnormal growth in class counts. It does not replace locating the source of a specific class, yet it helps understand the JVM's class loading structure.

## 10. Using `javap` to Compare APIs and Descriptors

`javap` reads class files without running the application. It helps confirm which methods/fields actually exist in the JAR being inspected.

### 10.1. Viewing Methods and Descriptors

```bash
javap -classpath billing-api.jar -p -s com.example.billing.PriceCalculator
```

- `-p` displays non-public members as well.
- `-s` displays field and method descriptors.

Example output might show:

```text
public int calculateTotal(int, int);
  descriptor: (II)I
```

If the runtime version instead shows:

```text
public long calculateTotal(long, long);
  descriptor: (JJ)J
```

then you have proof the binary API differs from what the old client requires.

### 10.2. Viewing Client Bytecode

```bash
javap -classpath application.jar -c -v com.example.Checkout
```

Look for `Methodref`, `InterfaceMethodref`, or method invocation instructions. Confirm the class name, method name, and descriptor in the constant pool. Compare that descriptor against `javap` output on the runtime JAR.

### 10.3. Inspecting the Exact Artifact

If a project has multiple build directories, container layers, or JAR copies, run `javap` on the exact artifact being deployed. Checking a file in the local Maven cache does not prove runtime uses that file. Similarly, inspecting a class in one JAR is insufficient if the class loader actually loaded a same-named copy from another JAR.

## 11. Diagnostic Workflow for Incompatible Library Errors

When encountering `NoSuchMethodError` or another linkage error, follow this sequence:

1. **Read the full stack trace.** Record the error type, class, method, descriptor if present, call site, `Caused by`, and earlier messages.
2. **Identify the class loader and class source.** Enable class-loading logs or print `CodeSource` if possible. Confirm which class was loaded and from which JAR/directory.
3. **Check runtime dependencies.** Use `mvn dependency:tree`, Gradle `dependencyInsight`, manifests, fat JAR contents, and the actual classpath.
4. **Read the client's symbolic reference.** Use `javap -c -v` to identify the method/field and descriptor requested by bytecode.
5. **Read the runtime class API.** Use `javap -p -s` on the exact loaded JAR to verify member existence, descriptor, and visibility.
6. **Classify the error.** Determine whether it is a missing method, missing field, static/instance change, missing abstract implementation, access error, missing class, or verification error.
7. **Fix dependencies or build targets.** Choose a compatible version, remove duplicates, adjust dependency mediation, or recompile all clients/plugins against the target API.
8. **Verify deployment artifacts.** Confirm the classpath and JARs inside the image/service match the tested configuration.
9. **Run integration tests on the actual runtime.** Execute the application using the exact JDK, class loaders, module path, and dependency set of the deployment environment.

Do not handle `NoSuchMethodError` by catching `LinkageError` and continuing normally. This error indicates bytecode and the runtime API disagree; continuing can leave the application in an untrusted state.

## 12. Common Remediation Approaches

### 12.1. Aligning Dependencies

If the application needs a method available only in a newer version, ensure that version is on the runtime classpath and not overridden by another dependency. Inspect the dependency tree and packaged artifact after fixing.

### 12.2. Recompiling the Client Against the Target Runtime API

If the deployment environment must keep an older library, you may need to update source code to use only APIs present in that version and recompile. Simply changing the dependency name in the build file is insufficient if bytecode still references the newer descriptor.

### 12.3. Preserving Old APIs When Developing Libraries

If you maintain a library consumed by multiple applications, consider keeping old methods and adding overloads or adapters where possible. For breaking changes, release a new major version, provide clear migration guides, and give clients time to transition.

### 12.4. Reviewing Class Loaders in Plugins/Containers

If plugins require different library versions, clearly define class loader boundaries and shared API types. Avoid letting objects from one loader pass through an interface defined independently in another loader. When types must be shared, place common APIs in a parent loader or shared module used by plugins.

### 12.5. Do Not Edit Descriptors by Hand

Do not manually patch bytecode or constant pools merely to silence `NoSuchMethodError`. Changing a descriptor in the client without adjusting semantics, stack maps, types, and related calls can introduce verification errors or other runtime failures. Rebuild from source or use controlled bytecode transformation tools, then test the output artifact.

## 13. Preventing Binary Linkage Errors in CI/CD

A solid build and deployment pipeline should:

- Lock or manage dependency versions intentionally; avoid uncontrolled transitive dependency drift.
- Inspect the dependency tree of runtime configurations, not just the compile classpath.
- Produce reproducible artifacts and deploy the exact tested artifact.
- Inspect fat JAR, shaded JAR, or `lib` directory contents to detect duplicate classes.
- Run integration tests with the exact production JDK and dependency set.
- For public libraries, use binary compatibility checking tools between versions before releasing.
- Version plugin and host APIs; test older plugins against newer hosts if backward compatibility is required.
- Record class origins, library versions, and JVM version in diagnostic information during incidents.

Static compatibility checks can catch many API changes that break binary compatibility, yet they cannot replace runtime testing. Reflection, service loading, dynamic proxies, method handles, and custom class loaders can create dependencies that static analysis tools do not fully see.

## 14. Connections to Other JVM Runtime Topics

- **Class loading:** the class loader decides which definition gets loaded. Loading the wrong version can lead to linkage errors even when the intended JAR exists.
- **Verification:** bytecode with invalid types or structure can be rejected with `VerifyError` before a method executes.
- **Resolution:** symbolic references to classes, fields, and methods are resolved per JVM rules; missing or incompatible errors typically surface here or when the reference is used.
- **Initialization:** a failed static initializer can cause later uses of the class to hit `NoClassDefFoundError`; this is a different cause than a missing JAR.
- **JIT:** the JIT optimizes bytecode that has already been accepted and linked; it cannot synthesize a method missing from the runtime class.
- **Memory and class unloading:** retained references to a class loader can prevent classes from unloading, keeping metadata alive and contributing to Metaspace pressure.
- **Threads and JFR:** linkage errors may surface only on the thread or task that first reaches a call site; logs and recordings help pinpoint the timing and context.

## 15. Post-Lesson Self-Check

1. Why can an application that compiles cleanly against a new JAR still throw `NoSuchMethodError` when run with an older JAR?
2. How do `NoSuchMethodError` and `AbstractMethodError` differ?
3. Why can changing a method's return type break binary compatibility even when its name and parameters are unchanged?
4. Distinguish `ClassNotFoundException` and `NoClassDefFoundError`.
5. A method still exists, yet changed from `public` to `private`. Which linkage error can occur?
6. Why can two classes with the same name loaded by two different class loaders be type-incompatible?
7. Use `javap -p -s` and `javap -c -v` to compare the descriptor required by a client against the descriptor provided by the runtime library.
8. Why is the build dependency tree insufficient to prove the production classpath has no duplicate JARs?
9. When seeing `NoClassDefFoundError: Could not initialize class`, which earlier error do you need to look for?

## Takeaways

`LinkageError` typically indicates compiled bytecode relies on a class, method, field, or access right that no longer matches the definition loaded by the JVM. `NoSuchMethodError` is the case where a method referenced by name and descriptor cannot be found at runtime; related errors such as `NoSuchFieldError`, `AbstractMethodError`, `IncompatibleClassChangeError`, `IllegalAccessError`, and `NoClassDefFoundError` help classify the specific cause more precisely. During investigation, identify the exact class loader and class source, inspect runtime dependencies, compare descriptors with `javap`, and then align versions or rebuild the client. The sustainable safeguard is testing against the exact artifact and runtime to be deployed.
