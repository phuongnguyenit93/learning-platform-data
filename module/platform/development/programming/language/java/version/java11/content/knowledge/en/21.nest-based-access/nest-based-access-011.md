# Nest-based access: Compatibility with class generators, instrumentation, and artifact shrinkers (Java 11+)

## Objectives and scope

**Nest-based access control** (JEP 181) was introduced in Java 11 so that classes belonging to the same *nest* can directly access each other's `private` members at the JVM level. Instead of relying on compiler-generated synthetic accessors for a nested class to call private fields/methods of an enclosing class, Java 11 bytecode can use the nest relationship described in the class file.

This feature remains active in newer JDKs, yet places an important responsibility on **class generators, bytecode instrumentation, agents, minifiers/obfuscators, shrinkers, and shaders**: tools must read, write, rename, strip, or preserve nest structures accurately.

This lesson helps you:

- Understand the two attributes `NestHost` and `NestMembers`, the **bidirectional declaration** requirement, plus runtime packages and Java 11's class-file major version **55**.
- Distinguish a genuine nested class from a generator-created class whose name contains `$` or resides in the same package.
- Verify nestmates using `Class.getNestHost()`, `getNestMembers()`, `isNestmateOf(Class<?>)`, and `javap -v -p`.
- Design generators/transformers without breaking private access, stack map frames, and class-loader identity.
- Understand the limitation of `java.lang.instrument.Instrumentation`: **you cannot alter `NestHost`/`NestMembers` of an already-loaded class via retransform/redefine**.
- Perform relocation, shading, shrinking, and JAR packaging while keeping metadata and referenced classes consistent.
- Run a real **Java 11 program compiled with `--release 11`**, verifying results both from a classes directory and from a JAR.
- Design smoke tests and CI matrices to catch bugs in the **post-transformation artifact**, not solely in the initial source.

**Special Note:** use only knowledge that remains valid. Examples are Java 11-compatible, and references include modern JVM specifications. Do not teach bypassing the verifier or automatically changing private to public.

## 1. What is a nest in the Java Virtual Machine?

A nest is a group of classes or interfaces allowed to access each other's private members. One class serves as the **nest host**; the remaining classes in the nest are **members**. You can view this group as a unit of private access control, yet the JVM still defines **each class in a separate class file**.

Illustrative example:

```java
public class Outer {
    private int secret = 42;

    private static class Reader {
        static int read(Outer outer) {
            return outer.secret;
        }
    }
}
```

This is solely **illustrative source** and contains no `main` method. With `javac --release 11`, the compiler generates `Outer.class` and `Outer$Reader.class`. The relationship is represented roughly as:

```text
Outer.class                        Outer$Reader.class
  class-file 55                      class-file 55
  NestMembers:                       NestHost:
    Outer$Reader                       Outer
         |                              |
         +---- bidirectional check -----+
                   private access
```

Starting from Java 11, `NestHost` and `NestMembers` are attributes belonging to class-file version 55 and above. Access is not granted merely based on name syntax or a subclass sitting in the same package in source code.

### Two attributes with different meanings

| Attribute | Location | Role |
| --- | --- | --- |
| `NestMembers` | Class acting as host | Lists classes recognized by the host as nest members |
| `NestHost` | Class acting as member | Indicates the host from which the member claims nestmate status |

The host automatically belongs to its own nest. A class without `NestHost` is treated as its own host; if it also lacks `NestMembers`, the nest contains **only one class**.

**The JVM requires a consistent bidirectional relationship:** the member points to the host and the host publishes the member in its list. The member must also belong to the **same runtime package** as the host—meaning not merely matching the text in `package demo.example;`, but also matching the identity of the defining class loader.

### Do not confuse with other nested-class metadata

| Attribute | Function | Replaces NestHost/NestMembers? |
| --- | --- | --- |
| `InnerClasses` | Describes nested/inner classes, class modifiers, and info used by reflection | **No** |
| `EnclosingMethod` | Records the enclosing method/constructor of a local or anonymous class | **No** |
| `Signature` | Describes generic signatures used by reflection/tooling | **No** |
| `RuntimeVisibleAnnotations` | Retains runtime annotations for frameworks | **No** |
| `NestHost/NestMembers` | Nest membership rules and private access rights | **Yes, these exact attributes are required** |

A tool may need to preserve multiple attributes for reflection, DI, or serialization. However, **preserving `InnerClasses` is not enough to substitute for `NestHost/NestMembers`** when bytecode relies on nestmate private access.

## 2. Why do class generators or transformers easily cause bugs?

Typical pipeline:

```text
Java source / generator
       |
       v
.class (constant pool, methods, NestHost/NestMembers, ...)
       |
       +--> instrument bytecode / javaagent
       |
       +--> obfuscate / relocate / shade
       |
       +--> shrink unused classes
       |
       +--> package JAR / application image
       |
       v
JVM load + link + verify + access checks
       |
       v
application + framework reflection
```

If a transformer does not understand newer class-file versions, it may:

- Fail to parse/write class-file 55 or higher.
- Copy only method bodies and accidentally **drop nest attributes**.
- Rename classes in the constant pool without updating host/member names.
- Move a member to another package, causing the nest to lose the same runtime package.
- Rewrite bytecode without maintaining a valid `StackMapTable`.
- Shrink away a class invoked via reflection or listed in metadata.
- Define a proxy with a different class loader and assume sharing a package name grants private access.
- Attempt to alter nest topology when a class is **already loaded**, which Instrumentation does not support.

**Successful compilation does not mean the artifact is safe.** Some bugs surface **when loading classes, resolving private methods, calling reflection, or running in a different class loader**. Therefore, you must test the final artifact after bytecode transformation.

## 3. A name with `$` and same package do not create a nestmate

A class named `Outer$Proxy` by a generator is not necessarily a nested class of `Outer`. In Java, `$` is a valid identifier/binary-name character; it **does not grant private access on its own**.

Example of two cases:

```text
Case A: Outer.class + Outer$Reader.class
  - Reader was generated by the compiler from a nested class.
  - Has NestHost; host has matching NestMembers.
  - Can be nestmates.

Case B: Outer.class + Outer$Proxy.class
  - Proxy was defined as an independent top-level class.
  - Merely named with '$', lacking proper membership.
  - NOT automatically a nestmate.
```

Even when A and B are in the same package on disk, the actual class loader and metadata still decide.

### `MethodHandles.Lookup.defineClass(byte[])` in Java 11

The `Lookup.defineClass` API defines a class in the same runtime package, class loader, and protection domain as the lookup class when `PACKAGE` privileges permit. This is useful for generators needing classes in the same package, **yet it does not automatically add that class to the nest**.

A class defined in the right package can have appropriate package-private access, yet **private access to another nest** is a separate matter. Do not take a successful `defineClass` call as proof of nestmate access.

Newer JDKs have a hidden-class API with the `NESTMATE` option; that **does not belong to Java 11**, so it must not be used in examples requiring `--release 11` compilation. If a library wishes to use newer JDK APIs, it must cleanly separate runtime baselines.

### How to create a properly authorized member

A generator working with class files must:

1. Identify the real host and all intended members.
2. Write `NestMembers` consistently on the host.
3. Write `NestHost` pointing to the right host on the member.
4. Keep class names/packages/loading contexts aligned.
5. Emit bytecode, descriptors, and access flags per specification.
6. Ensure host/members are defined into the JVM in a valid state.
7. Never use nest-creation capability to bypass application security policies.

A trustworthy tool can do this **before classes are defined**. You should not grant broader private access than actually needed, or change members between public/private unreasonably just to pass verification.

## 4. Complete Java 11 example: real nestmates vs. a class with a generated-looking name

The program `NestToolingDemo.java` tests three private-access paths:

- `Reader`, a real member, reads the host's private field.
- `Bridge`, a real member, calls a private method of member `Calculator`.
- `NestToolingDemo$Generated`, a **top-level class** in the same package with `$` in its name, is **not** a nestmate.

In addition, the program retrieves `getNestMembers()` and counts methods named with accessor pattern `access$...`. That count is a property of the **javac-compiled fixture**, not a rule that all synthetic methods disappear in Java 11.

### 4.1. File `NestToolingDemo.java`

```java
package demo.nest;

import java.lang.reflect.Method;
import java.util.Arrays;

public final class NestToolingDemo {
    private final String label = "nested-ok";
    private static final int SECRET = 41;

    private static final class Reader {
        static String read(NestToolingDemo host) {
            return host.label;
        }
    }

    private static final class Calculator {
        private static int plusOne() {
            return SECRET + 1;
        }
    }

    private static final class Bridge {
        static int readOtherNestedPrivate() {
            return Calculator.plusOne();
        }
    }

    public static void main(String[] args) {
        Class<?> host = NestToolingDemo.class;
        Class<?> reader = Reader.class;
        Class<?> generatedLooking =
                NestToolingDemo$Generated.class;

        if (!reader.isNestmateOf(host)
                || generatedLooking.isNestmateOf(host)) {
            throw new AssertionError(
                    "Unexpected nest relationship");
        }
        if (!"nested-ok".equals(
                Reader.read(new NestToolingDemo()))) {
            throw new AssertionError(
                    "Private access failed");
        }
        if (Bridge.readOtherNestedPrivate() != 42) {
            throw new AssertionError(
                    "Sibling private access failed");
        }

        Class<?>[] members = host.getNestMembers();
        long accessors = Arrays.stream(
                new Class<?>[] {
                    host, Reader.class,
                    Calculator.class, Bridge.class
                })
                .flatMap(c -> Arrays.stream(
                        c.getDeclaredMethods()))
                .map(Method::getName)
                .filter(name -> name.startsWith("access$"))
                .count();

        System.out.println(
                "host=" + reader.getNestHost().getSimpleName());
        System.out.println("nestedIsNestmate="
                + reader.isNestmateOf(host));
        System.out.println("generatedLookingIsNestmate="
                + generatedLooking.isNestmateOf(host));
        System.out.println("privateValue="
                + Reader.read(new NestToolingDemo()));
        System.out.println("siblingPrivateResult="
                + Bridge.readOtherNestedPrivate());
        System.out.println("memberCount=" + members.length);
        System.out.println("syntheticAccessors=" + accessors);
    }
}

// Separate top-level class, merely having '$' in its name.
final class NestToolingDemo$Generated {
    private NestToolingDemo$Generated() { }
}
```

**Note the host's closing `}`:** `NestToolingDemo$Generated` is declared **outside** the host, so it is **not** a nested class, even though it shares the source file and package. The purpose is to simulate **how a generator might name a class**; the program does not invoke ASM/Byte Buddy.

### 4.2. Compile and run

Save the file as `NestToolingDemo.java`, then:

```bash
javac --release 11 -encoding UTF-8 -d out NestToolingDemo.java
java -cp out demo.nest.NestToolingDemo
```

**Stdout verified in practice after compiling with `--release 11`:**

```text
host=NestToolingDemo
nestedIsNestmate=true
generatedLookingIsNestmate=false
privateValue=nested-ok
siblingPrivateResult=42
memberCount=4
syntheticAccessors=0
```

**Interpretation:**

1. `getNestHost()` on `Reader` returns `NestToolingDemo`.
2. `Reader.class.isNestmateOf(host)` is `true`.
3. `NestToolingDemo$Generated` has a nested-looking name, yet `isNestmateOf` is `false`.
4. `Reader` accesses the host's private `label`.
5. `Bridge` calls private method `Calculator.plusOne()`; result `42`.
6. The nest contains the host and three member classes: `Reader`, `Calculator`, `Bridge`, totaling `4`.
7. The compiler generated no methods starting with `access$` in this fixture.

When using `Class.getNestMembers()` in real code, **do not rely on member order**. The Javadoc specifies only that the host is at the first position; the order of other members is not guaranteed. If you need to verify specific membership, use `isNestmateOf(...)` or compare sets of classes.

## 5. Inspecting class files with `javap -v -p`

After building:

```bash
javap -v -p -classpath out demo.nest.NestToolingDemo
javap -v -p -classpath out 'demo.nest.NestToolingDemo$Reader'
```

Single quotes around a binary name with `$` are safe in Bash/PowerShell. In Windows CMD, double quotes can be used. Full `javap` output is long; the **important items** are:

```text
// Excerpt describing items to look for, not full javap output.
major version: 55

// Host:
NestMembers:
  demo/nest/NestToolingDemo$Reader
  demo/nest/NestToolingDemo$Calculator
  demo/nest/NestToolingDemo$Bridge

// Reader member:
NestHost: class demo/nest/NestToolingDemo
```

Member ordering in the illustration is **not a JVMS guarantee**. Practical test results confirmed:

- Class major version = **55**.
- Host has the `NestMembers` attribute.
- Member Reader has the `NestHost` attribute.

Grepping `NestHost` in the constant pool is **not enough** to prove membership. You must inspect the attributes of the examined class and **run real runtime tests**.

### Java 11 runtime reflection APIs

| API | Result / meaning |
| --- | --- |
| `getNestHost()` | Host class of the nest to which the `Class` belongs |
| `getNestMembers()` | List of `Class` members belonging to the same nest; may hit linkage errors if metadata is broken |
| `isNestmateOf(otherClass)` | Whether two classes share a valid nest host |

These APIs remain current in newer JDKs. They do **not** prove a class is lexically nested in source; that information requires appropriate class-declaration APIs and other metadata.

## 6. Packaging JARs and inspecting the distribution artifact

A common bug: unit tests pass in the IDE/`target/classes` yet the released JAR is missing a nested class, loses attributes after shrinking, or renames out of sync.

After compiling:

```bash
jar --create --file demo.jar -C out .
jar tf demo.jar
java -cp demo.jar demo.nest.NestToolingDemo
```

In testing, the **JAR run produced all 7 stdout lines identically** to running from the classes directory. This verifies just the simple packaging pipeline of this fixture.

Inspect the final JAR:

```bash
javap -v -p -classpath demo.jar demo.nest.NestToolingDemo
javap -v -p -classpath demo.jar 'demo.nest.NestToolingDemo$Reader'
```

**Checks inside the JAR:**

- `demo/nest/NestToolingDemo.class`.
- `demo/nest/NestToolingDemo$Reader.class`.
- `demo/nest/NestToolingDemo$Calculator.class`.
- `demo/nest/NestToolingDemo$Bridge.class`.
- Host/member metadata is consistent in the **final distribution artifact**.
- The classes actually run and private access incurs no linkage/access errors.

Do not check only `jar tf`: having all class filenames does not guarantee valid Nest attributes. Conversely, a host whose `NestMembers` points to a class deleted after shrinking can cause reflection paths like `getNestMembers()` to fail. Running `javap` and smoke tests is essential.

## 7. Java agents and instrumentation: timing of changes is decisive

### 7.1. Load-time transformers

A `ClassFileTransformer` invoked right before the JVM defines a class can generate/transform class bytes. If a tool **renames, generates, or drops classes**, it must ensure host/member nest metadata is already consistent before the JVM needs it.

Must control:

1. Input/output class-file versions, at least major 55 if using Nest attributes.
2. `NestHost` on members, `NestMembers` on the host.
3. Class names in constant pool, method/field descriptors, and references.
4. Runtime package, class-loader, and module constraints.
5. `StackMapTable`, frames, and invokes if method bodies change.
6. The possibility of host/member being defined at different times.
7. Class-file/linkage errors must be tested as build/runtime errors, not hidden behind broad catches that proceed with broken bytecode.

**There is no unrestricted right to "add any class to any nest."** Nest relationships grant strong private access; only trusted generators/agents should manipulate this metadata.

### 7.2. Already-loaded classes: `retransformClasses` and `redefineClasses`

Per the **Java 11** `java.lang.instrument.Instrumentation` Javadoc, once a class is defined, the two methods:

- `Instrumentation.retransformClasses(...)`
- `Instrumentation.redefineClasses(...)`

**must not change `NestHost` or `NestMembers`**. Nor are they tools to arbitrarily add/remove/rename fields and methods or change inheritance.

Therefore:

- You cannot load a class and then use retransform to add a new nest member to the host.
- You cannot "hotfix" a JAR with broken nest relocation by patching nest attributes on an already-loaded class.
- You can instrument **method bodies** if nest metadata is preserved and retransform/redefine rules, bytecode verifier rules, and JVM capabilities are respected.
- If a different topology is required, fix it at **build/load time before class definition** or redesign the API/proxy.

Do not conflate this limitation with load-time transformers. Unaccepted changes can result in `UnsupportedOperationException`, `UnmodifiableClassException`, `ClassFormatError`, or other linkage errors depending on context; do not assert a fixed exception message.

### 7.3. Older agents and class-file version 55

If an agent's bytecode library does not understand `NestHost`/`NestMembers`:

- It may fail to parse/write the class.
- It may drop unknown attributes.
- It may recompute frames incorrectly when inserting branches/instructions.
- It may rewrite private invocations wrongly.
- It may create proxies in another loader, causing a runtime-package mismatch.

The fix is to **upgrade the bytecode library/agent** to support reading/writing the product's target class files and test with the real agent. Do not disable the verifier, do not change private to public, and do not force usage of tools compatible only with old class files.

## 8. ASM, Byte Buddy, Javassist, and modern generators

For any bytecode transformation framework, verify:

- It supports **major version 55** when consuming Java 11 bytecode, and higher major versions if the product compiles on newer JDKs.
- It understands and preserves `NestHost`/`NestMembers`, not just `InnerClasses`.
- It consistently updates class names during relocation.
- It validates method bytecode and `StackMapTable` after adding instructions.
- It manages privileges/lookups properly for target class loaders/modules.

For example, in an ASM-style visitor API there are callbacks named:

```text
visitNestHost(hostInternalName)
visitNestMember(memberInternalName)
```

These are illustrative API names from a bytecode toolkit, **not a runnable Java SE program**. The chosen library and version must support these callbacks together with the target class-file version.

### Do not hardcode an old toolkit version

When a project targets Java 11 yet runs on a newer JDK, a tool may encounter newer bytecode from dependencies built on higher JDKs. Testing only a small project's own class-file 55 input is not enough to guarantee an agent can read every dependency. Maintain a test matrix covering the **highest class-file major version possible in the dependency tree** and the real runtime.

The **newer JDK Class-File API** can be an option for a tool built for newer runtimes, yet it does not exist in the Java 11 baseline. If code must compile with `javac --release 11`, do not put it in main source without appropriate version separation.

## 9. Shading/relocation: update all class-name references synchronously

Suppose originally:

```text
lib.core.Outer
lib.core.Outer$Reader
```

After shading:

```text
app.shaded.lib.core.Outer
app.shaded.lib.core.Outer$Reader
```

If only `Outer` is moved while keeping the member in the old package, the runtime package no longer matches. If both files are renamed without updating nest attributes, the member may point to a nonexistent old host or the host may not publish the new member.

You must inspect:

- Binary class names and class references in the constant pool.
- `NestHost` and `NestMembers`.
- `InnerClasses`/`EnclosingMethod`, plus necessary generic/annotation metadata.
- Field/method descriptors, method handles, invokedynamic/condy references when present.
- Class-name strings read by frameworks via reflection or config, if any.
- `META-INF/services` and resources for `ServiceLoader`.
- `module-info.class`/module descriptors when the JAR is modular.
- Multi-release JAR variants under `META-INF/versions/11` or other versions.
- JAR signatures and manifests if the artifact is signed.

Do not think "renaming the class file" is complete relocation. Bytecode must be updated **everywhere a reference to the class exists** per contract. Digitally signed artifacts must also be re-signed after bytecode modification; do not keep old signatures as proof the new artifact is intact.

### Multi-release JARs

For a JAR containing multiple versions under the same binary name, the runtime may select different class files depending on the JDK and manifest flags. Tooling must process nest metadata in **the variants actually executed**, not only the default classes at the JAR root. In particular, a pipeline building targets for both Java 11 and newer Java must test the exact version selected by the class loader.

## 10. Shrinking/obfuscation: preserve topology or update accurately

Shrinkers are allowed to remove unused classes, yet there are many usage paths **invisible to a static call graph**, such as reflection, dependency injection, serialization, JNI, annotation scanning, or service loading.

When processing nests, ensure:

1. Classes actually invoked at runtime are not deleted.
2. If a class is validly removed, the host's nest metadata no longer holds stale references to that member when the contract requires it.
3. Surviving members have the right `NestHost`, and the host has matching `NestMembers`.
4. Renaming/obfuscation updates references inside attributes alongside other bytecode.
5. `InnerClasses`, `EnclosingMethod`, `Signature`, and related annotations are kept/regenerated if frameworks require them.
6. Reflection keep rules are based on **actual usage**, not a rule like "keep every class with `$`."

Per current ProGuard documentation, `NestHost` and `NestMembers` are **essential class-file attributes** that ProGuard automatically preserves and handles as needed. However, do not assume every version or every other shrinker shares that behavior; inspect the actual output of your chosen tool.

**Keeping attributes ≠ keeping classes.** A shrinker might preserve nest metadata yet still delete unused classes; if the host's list is not updated, reflection can fail. Conversely, keeping all classes yet dropping `NestHost`/`NestMembers` can break private access.

**Do not keep all classes with `$` in their names just to avoid errors**: besides nested classes, there are generator-created names, and keeping everything can bloat the artifact. Write keep rules aligned with DI/serialization/proxy contracts and run smoke tests after shrinking.

## 11. ClassLoader, JPMS, and reflection

### Actual runtime package

Two classes named `demo.nest.Outer` and `demo.nest.Outer$Member` defined by **two different defining class loaders** will not automatically have nestmate access:

```text
ParentLoader:
  demo.nest.Outer

ChildLoader:
  demo.nest.Outer$Member

Same package name != same runtime package
```

In plugin or hot-loading applications, this is a common source of bugs. Log class-loader identity (and module context if needed) in diagnostics; do not log secrets.

### JPMS differs from nest membership

- `exports` on a package to another module controls public API access under JPMS.
- `opens` enables certain deep-reflection scenarios per module policy.
- A `MethodHandles.Lookup` with appropriate privileges can access permitted members.

Yet **none of these automatically creates a nestmate relationship**. A tool must not use `setAccessible(true)` as a workaround for broken metadata/class loaders, especially when a module is not open.

### Reflection can hit LinkageError

`Class.getNestMembers()` does not merely read name strings: the runtime may need to load/verify members. If a member is missing or declares the wrong host, the reflection call can throw `LinkageError`. Do not test merely by printing the host name after shrinking; actually invoke real private methods and verify membership.

## 12. Common errors and how to handle them

| Symptom | Possible cause | Diagnostic direction |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Class-file bytecode newer than JDK/runtime | Check major version with `javap`, runtime JDK |
| `ClassFormatError` | Generator wrote malformed constant pool/attribute | Inspect class file per JVMS, check tool |
| `VerifyError` | Instrumented method/frames invalid | Check `StackMapTable`, invokes, branch targets |
| `IllegalAccessError` | Private access no longer valid | Inspect `NestHost`/`NestMembers`, runtime package |
| `IncompatibleClassChangeError` | Linkage or nest relationship wrong on an execution path | Check host/member mapping, loader |
| `NoClassDefFoundError` | JAR missing referenced member/class | `jar tf`, class loader, keep rules |
| `LinkageError` from `getNestMembers` | Host/member references inconsistent or unloadable | Class files and missing classes |
| `ClassNotFoundException` during framework scan | Reflected class name wrong after shading | Update config/resources/keep rules |
| Agent cannot retransform | Tried to alter `NestHost`/`NestMembers` after load | Fix before definition, do not hotfix |
| Runs fine from IDE yet breaks in JAR | Shader/shrinker/packager modified classes | Run integration tests from final artifact |
| No private access despite same package | Not in same nest or different class loader | `isNestmateOf`, `getNestHost`, loader identity |
| Framework loses nested class | Reflection/annotations/`InnerClasses` shrunk away | Preserve metadata and classes per contract |

The actual exception depends on **when the JVM loads, links, resolves, verifies, or executes**. Do not promise that a broken class file will always throw one exact error type; record the call path and bytes of the compiled artifact.

## 13. CI/CD tool-compatibility testing strategy

| Verification layer | What to do |
| --- | --- |
| Source → class file | Compile `--release 11`, run unit tests for private access |
| Class-file metadata | `javap -v -p` checks major 55 and Nest attributes |
| Transformer | Run under real agent/tool, check methods/verifier/private access |
| Shading | Verify class names and references after relocation, valid class loaders |
| Shrinking | Verify keep rules, existing classes/members, and host list |
| Packaging | `jar tf` + `javap` on the **final JAR** |
| Runtime reflection | `getNestHost/getNestMembers/isNestmateOf` succeed without error |
| Integration | Run real private call paths and frameworks through the release artifact |
| Version matrix | Real JDK 11 and newer production runtimes; active tool versions |
| Security | Do not relax private access, disable the verifier, or open modules indiscriminately |

**Sample workflow for the example:**

```bash
javac --release 11 -encoding UTF-8 -d out NestToolingDemo.java
java -cp out demo.nest.NestToolingDemo
javap -v -p -classpath out demo.nest.NestToolingDemo
javap -v -p -classpath out 'demo.nest.NestToolingDemo$Reader'
jar --create --file demo.jar -C out .
jar tf demo.jar
java -cp demo.jar demo.nest.NestToolingDemo
javap -v -p -classpath demo.jar 'demo.nest.NestToolingDemo$Reader'
```

**Distinguish compiler from runtime:** `javac --release 11` on a newer JDK ensures Java 11 API/class-file target compatibility, **yet does not by itself prove** the program runs on a machine with an actual JDK 11. If the product declares support for a Java 11 runtime, CI must execute a pass on real JDK 11, alongside testing on the newer production JDK.

**Do not test only `target/classes`:** test the artifact after agent/shading/shrinking, because those steps can alter class files even when the initial source is completely accurate.

## 14. Exercises and self-check

**Exercise 1.** A generator creates `Outer$Proxy` in the same package as `Outer`. Is it guaranteed to access `Outer`'s private members? **No**; a name with `$` and source package do not establish a nest.

**Exercise 2.** A member has `NestHost=Outer`, yet the host does not list the member in `NestMembers`. Is the nest relationship valid? **No**, bidirectional confirmation is missing.

**Exercise 3.** An agent has already loaded `Outer.class` and then calls `retransformClasses` to add a new member to `NestMembers`. Is that valid? **No**, the API forbids changing nest attributes this way.

**Exercise 4.** Can a load-time transformer reconstruct `NestHost`/`NestMembers` before class definition? **Yes**, if the result is valid and host/member are synchronized; do not extend this conclusion to retransforming already-loaded classes.

**Exercise 5.** After shrinking, `getNestMembers()` fails because a member was deleted. Should you fix it by generating a dummy member with the same name? **No**. Ensure required classes are kept, or have the shrinker update topology and test the exact contract.

**Exercise 6.** Relocating the host to `app.shaded` while leaving the member in the old package. Risk? **Loss of same runtime package**; private access can fail.

**Exercise 7.** Two classes have identical package names yet are defined by two different class loaders. Are they guaranteed to be in the same nest? **No**.

**Exercise 8.** A tool preserves `InnerClasses` yet strips `NestHost`/`NestMembers`. Is Java 11 private access still guaranteed? **No**, those are two different kinds of metadata.

**Exercise 9.** `javap -v` displays major **55**—which target does that correspond to? **Java 11**.

**Exercise 10.** Why is running unit tests from a classes directory not enough? Because shading/shrinking/packaging can alter class names/attributes; you must test the **post-transformation JAR**.

**Exercise 11.** Does `syntheticAccessors=0` prove no synthetic methods exist anywhere in Java 11? **No**, it only shows no accessors with that prefix existed in this fixture.

**Exercise 12.** What are the three nest reflection APIs? `getNestHost()`, `getNestMembers()`, `isNestmateOf(...)`.

### Pre-release checklist

1. Is the class-file version supported by the bytecode library?
2. Are `NestHost` and `NestMembers` bidirectionally consistent?
3. Do generated classes avoid relying on `$` to claim private access?
4. Are host/members in the right matching runtime package/class loader?
5. Does the agent avoid altering nest topology after load?
6. Does relocation update references in class attributes and bytecode?
7. Does the shrinker keep needed classes/metadata and prune invalid references?
8. Do reflection APIs and framework scanning still work?
9. Does the final artifact run on JDK runtimes within the supported range?
10. Are policy-violating workarounds widening private/module access avoided?

## References

- [OpenJDK JEP 181 — Nest-Based Access Control](https://openjdk.org/jeps/181): design and motivation for nest-based access since Java 11.
- [Oracle Java SE 11 — java.lang.Class](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html): `getNestHost`, `getNestMembers`, `isNestmateOf`.
- [JVMS Java SE 25 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html): `NestHost`/`NestMembers` and class-file rules.
- [JVMS Java SE 25 — Loading, Linking, Access Control](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html): runtime nest membership and private access.
- [Oracle Java SE 11 — Instrumentation](https://docs.oracle.com/en/java/javase/11/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): redefine/retransform restrictions on Nest attributes.
- [Oracle Java SE 11 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineClass(byte[])`, lookup capabilities, and packages.
- [Oracle Java SE 25 — java.lang.Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): nest APIs remain current.
- [ProGuard Manual — Attributes](https://www.guardsquare.com/manual/configuration/attributes): `NestHost` and `NestMembers` are essential attributes in ProGuard.
- [Oracle Java SE 11 — javap](https://docs.oracle.com/en/java/javase/11/tools/javap.html): disassembling and inspecting class files.
- [Oracle Java SE 11 — jar](https://docs.oracle.com/en/java/javase/11/tools/jar.html): packaging and listing JARs.
- [OpenJDK JEP 238 — Multi-Release JAR](https://openjdk.org/jeps/238): JDK-specific class variants in a single artifact.

**Conclusion:** nest-based private access depends on **class-file metadata and class identity when loaded by the JVM**, not merely source code or names containing `$`. Class generators, javaagents, shaders, and shrinkers must validly preserve or regenerate `NestHost/NestMembers` and related references. Use `javap`, reflection, and private-access smoke tests—especially **after packaging the artifact**—to prove the Java 11+ application still works properly.