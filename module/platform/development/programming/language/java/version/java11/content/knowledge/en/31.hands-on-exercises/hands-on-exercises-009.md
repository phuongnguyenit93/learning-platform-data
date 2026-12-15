# Hands-on: Inspecting Nest Structures and Dynamic Constants via Bytecode (Java 11+)

**Topic:** Java 11 — Hands-on. **Goal:** generate `.class` files yourself, inspect bytecode with `javap`, and identify two JVM-level mechanisms: *nest-based access control* (a group of classes permitted to access each other's `private` members) and *dynamic constant / condy* (a constant resolved by the JVM via a bootstrap method). Both mechanisms remain supported in modern JVMs; this exercise uses Java 11 class-file version 55 for clear observation.

## 1. Preparation and Observation Criteria

You need JDK 11 or later with `java`, `javac`, and `javap`. For the dynamic constant part, you need Maven 3.6.3+ and the public ASM library (`org.ow2.asm:asm:9.11.1`). When practicing on a newer JDK, still compile source code for Java 11 using `--release 11` or the equivalent Maven configuration. Run commands inside the directory containing each exercise's files.

After this lesson, you should be able to point out directly:

1. Which class is the *nest host*, which class is a *nest member*, and locate `NestMembers` / `NestHost` in `javap -v`.
2. Which bytecode instruction directly invokes a `private` method on a nestmate, and why that access is legal.
3. The `CONSTANT_Dynamic` entry, `BootstrapMethods`, and the `ldc` instruction in the generated `.class` file.
4. Why a constant's bootstrap is resolved once per entry in the runtime constant pool, even when code invokes the method containing `ldc` multiple times.

`javap -v -p` prints the constant pool, class version, attributes, and private methods; `javap -c -p` focuses on bytecode instructions. Index numbers like `#7` and `#17` in the constant pool can vary across compiler tools: compare **attribute names, entry kinds, descriptors, and opcodes**, rather than relying on hardcoded indices.

## 2. What Is a Nest and How Does the JVM Check It?

In Java, nested classes are typically compiled into separate `.class` files. Since Java 11 (JEP 181), the JVM defines a **nest**: a group of classes/interfaces sharing the same nest host that can directly access each other's `private` members under JVM access checking. Java's `private` language access rules did not change; the JVM understands the relationship between class files instead of forcing the compiler to synthesize bridge methods for nested-class access.

A nest is described by two class-level attributes (class-file major version **55**, i.e., Java 11):

- **`NestMembers`**: appears on the **host**, listing the classes/interfaces permitted by the host to claim membership.
- **`NestHost`**: appears on each **member**, naming the host that the class claims to belong to. The host is a member of its own nest and never carries both `NestHost` and `NestMembers` on the same class.

The JVM recognizes the relationship as valid only when the member points to the host, the host lists the member, and the classes belong to the same *runtime package* (same package name **and** same defining class loader at runtime). When `NestHost` is absent, a class is its own host; this singleton nest is valid. `InnerClasses` only records class-file metadata about nested classes and **does not grant `private` access by itself**.

Java provides useful reflection APIs since Java 11: `Class.getNestHost()`, `Class.getNestMembers()`, and `Class.isNestmateOf(Class<?>)`. They let you verify nest relationships without guessing from filenames containing `$`.

## 3. Lab A — Compile a Nested Class and Inspect Bytecode

Create **`NestBytecodeLab.java`** in a new directory:

~~~java
public class NestBytecodeLab {
    private static int secret = 42;

    private static String secretText() {
        return "nest=" + secret;
    }

    static class Inner {
        static String readHost() {
            return secretText();
        }
    }

    public static void main(String[] args) {
        System.out.println(Inner.readHost());
        System.out.println(Inner.class.getNestHost() == NestBytecodeLab.class);
        System.out.println(NestBytecodeLab.class.isNestmateOf(Inner.class));
    }
}
~~~

Compile and run:

~~~bash
javac --release 11 NestBytecodeLab.java
java NestBytecodeLab
~~~

**Verified stdout output:**

~~~text
nest=42
true
true
~~~

The generated class files are `NestBytecodeLab.class` and `NestBytecodeLab$Inner.class`. To prevent the shell from interpreting `$` in the class name, wrap the second class name in single quotes on Bash/PowerShell (on Windows `cmd.exe`, use double quotes):

~~~bash
javap -v -p NestBytecodeLab
javap -v -p 'NestBytecodeLab$Inner'
javap -c -p 'NestBytecodeLab$Inner'
~~~

**Markers to locate in the output** (these are representative excerpts, not the full `javap` output):

~~~text
// NestBytecodeLab.class
major version: 55
NestMembers:
  NestBytecodeLab$Inner

// NestBytecodeLab$Inner.class
major version: 55
NestHost: class NestBytecodeLab

// Inner.readHost() method
0: invokestatic #... // Method NestBytecodeLab.secretText:()Ljava/lang/String;
~~~

Meaning of each indicator:

- Major 55 proves the class file uses the Java 11 format. Newer JDKs can emit a higher major version if `--release 11` is omitted.
- `NestMembers` is in the host; `NestHost` is in the member. This relationship is the class-file data the JVM uses during access checks.
- `invokestatic` calls `NestBytecodeLab.secretText()` **directly**, even though that method is declared `private` on the host. This is the single most important observation about nestmates.
- The constant pool `Methodref` entry points straight to the target method; it is not an invocation through an intermediate `access$...` synthetic method.

Try extending the code by adding `static class AnotherInner` to the host, recompiling, and observing the updated `NestMembers` list. Then print `NestBytecodeLab.class.getNestMembers()` to compare reflection results against the class-file attributes. There is no need to relax `private` visibility just for nested classes to read valid members within the same nest.

## 4. What Is a Dynamic Constant?

A **dynamic constant (condy, JEP 309)** is a constant pool entry of type **`CONSTANT_Dynamic` (tag 17)** resolved to a value by the JVM via a *bootstrap method* when first needed. In `javap -v`, a `Dynamic` entry references:

- An index of the bootstrap method in the **`BootstrapMethods`** attribute table.
- A `NameAndType` holding the constant's **name** and **field descriptor**, for example `GREETING:Ljava/lang/String;`.
- A bootstrap method handle; the bootstrap can also accept additional static arguments if encoded in the class file.

For an example using `ldc`, the resolution flow can be visualized as:

~~~text
bytecode: ldc #k
     |
     v
runtime constant pool: CONSTANT_Dynamic (tag 17)
     |
     v
BootstrapMethods -> method handle + optional static arguments
     |
     v
JVM invokes bootstrap to resolve -> validates type -> caches resolved result
     |
     v
ldc pushes value onto operand stack
~~~

A standard bootstrap takes three arguments supplied by the JVM: `MethodHandles.Lookup` for the class requesting resolution, `String` for the constant's name, and `Class<?>` for the expected constant type. The bootstrap returns a value compatible with the descriptor; the example below returns `String`. Any extra static arguments follow those three parameters. The JDK also provides `java.lang.invoke.ConstantBootstraps` with standard bootstraps such as `nullConstant`, `primitiveClass`, `enumConstant`, and `getStaticFinal`.

**Do not confuse these three concepts:**

| Concept | In class file / bytecode | Purpose |
| --- | --- | --- |
| `CONSTANT_String` or regular constant | Constant pool entry whose value is statically represented | `ldc` loads a pre-existing constant |
| `CONSTANT_Dynamic` (tag 17) | `Dynamic` entry + `BootstrapMethods`; typically loaded via `ldc` (or `ldc_w`, `ldc2_w` depending on type/index size) | Resolves a constant **value** via a bootstrap |
| `CONSTANT_InvokeDynamic` (tag 18) | `InvokeDynamic` entry + `invokedynamic` opcode | Resolves a **call site** to perform a dynamic invocation |

Condy is **not synonymous** with a `static final` field, is not synonymous with `invokedynamic`, and does not mean the bootstrap runs every time `ldc` executes. A single entry in a class's runtime constant pool is resolved once and reused for that class; resolution also records failure if resolution fails. A class loaded separately by another class loader has its own runtime constant pool.

The `javac` compiler **does not automatically emit a simple condy example from a plain Java string**. Since our goal is to inspect `CONSTANT_Dynamic` directly, we will use ASM to emit a valid class file, then examine it with `javap` and the JVM.

## 5. Lab B — Generate `CONSTANT_Dynamic` with ASM and Observe `ldc`

Create a small Maven project with this structure:

~~~text
condy-lab/
├── pom.xml
└── src/main/java/CondyLab.java
~~~

Contents of **`pom.xml`**: compiles source compatible with Java 11 and uses ASM 9.11.1 (released October 2026). These are public ASM APIs; no `jdk.internal.*` packages are used.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>condy-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>11</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.ow2.asm</groupId>
            <artifactId>asm</artifactId>
            <version>9.11.1</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Contents of **`src/main/java/CondyLab.java`**:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;

import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.ConstantDynamic;
import org.objectweb.asm.Handle;
import org.objectweb.asm.MethodVisitor;

import static org.objectweb.asm.Opcodes.*;

public class CondyLab {
    private static int calls;

    // Public bootstrap method whose signature matches the handle in the class file.
    public static String resolve(MethodHandles.Lookup caller, String name, Class<?> type) {
        calls++;
        System.out.println("bootstrap: " + name + ", type=" + type.getSimpleName()
                + ", count=" + calls);
        return "Hello from " + name;
    }

    public static void main(String[] args) throws Exception {
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        writer.visit(V11, ACC_PUBLIC | ACC_SUPER,
                "GeneratedCondy", null, "java/lang/Object", null);

        Handle bootstrap = new Handle(
                H_INVOKESTATIC,
                "CondyLab",
                "resolve",
                "(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/String;",
                false
        );

        ConstantDynamic constant = new ConstantDynamic(
                "GREETING", "Ljava/lang/String;", bootstrap);

        MethodVisitor method = writer.visitMethod(
                ACC_PUBLIC | ACC_STATIC, "message", "()Ljava/lang/String;", null, null);
        method.visitCode();
        method.visitLdcInsn(constant);
        method.visitInsn(ARETURN);
        method.visitMaxs(0, 0);  // ASM computes stack/local sizes because of COMPUTE_MAXS.
        method.visitEnd();
        writer.visitEnd();

        Path output = Path.of("generated");
        Files.createDirectories(output);
        Files.write(output.resolve("GeneratedCondy.class"), writer.toByteArray());

        try (URLClassLoader loader = new URLClassLoader(
                new URL[]{output.toUri().toURL()}, CondyLab.class.getClassLoader())) {
            Class<?> generated = Class.forName("GeneratedCondy", true, loader);
            Method message = generated.getMethod("message");
            System.out.println("call1: " + message.invoke(null));
            System.out.println("call2: " + message.invoke(null));
        }
    }
}
~~~

Explanation of key parts:

1. `writer.visit(V11, ...)` produces a major version 55 class file. `GeneratedCondy` only needs one static `message()` method in this example.
2. `Handle(H_INVOKESTATIC, ...)` defines an invokable bootstrap: `CondyLab.resolve(Lookup, String, Class) : String`. Descriptor strings use JVM type syntax (`L...;`) and internal binary names with `/`.
3. `new ConstantDynamic("GREETING", "Ljava/lang/String;", bootstrap)` requests a `String` value symbolically named `GREETING`.
4. `visitLdcInsn(constant)` emits bytecode to load a dynamic constant, not `invokedynamic`. `ARETURN` returns the loaded `String`.
5. The code writes `GeneratedCondy.class`, then loads and invokes its method via a `URLClassLoader`; two calls verify how many times the bootstrap executes. `caller` is the `Lookup` argument passed by the JVM; the example does not need to use it.

Run **in the directory containing `pom.xml`** (double quotes around the last argument work on Bash/PowerShell/Windows cmd):

~~~bash
mvn -q compile exec:java "-Dexec.mainClass=CondyLab"
~~~

**Verified stdout** on a modern JDK compiled with `--release 11`:

~~~text
bootstrap: GREETING, type=String, count=1
call1: Hello from GREETING
call2: Hello from GREETING
~~~

The `bootstrap` line appears **only once**, even though `message()` is invoked twice: each invocation still executes `ldc`, but the corresponding `CONSTANT_Dynamic` entry has already been resolved. This is JVM symbolic-reference caching, not because the `calls` variable remembers the value. The counter is strictly an observation aid.

Now inspect the actually generated class file:

~~~bash
javap -v -p generated/GeneratedCondy.class
javap -c -p generated/GeneratedCondy.class
~~~

In the `-v` output, locate these landmarks (`#...` indices and comment formatting may vary):

~~~text
major version: 55
#... = Dynamic       #0:#...  // #0:GREETING:Ljava/lang/String;
...
public static java.lang.String message();
  Code:
     0: ldc           #...    // Dynamic #0:GREETING:Ljava/lang/String;
     2: areturn
...
BootstrapMethods:
  0: #... REF_invokeStatic CondyLab.resolve:(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/String;
~~~

How to trace the chain in order: from the **`ldc`** opcode -> constant pool **`Dynamic`** entry index -> `NameAndType` (`GREETING`, `Ljava/lang/String;`) -> entry 0 in **`BootstrapMethods`** -> method handle **`REF_invokeStatic`** pointing to `CondyLab.resolve`. That chain of evidence proves this is a dynamic constant rather than a literal String.

## 6. Comparing the Two Labs and What Not to Infer

| Question | Nest (Lab A) | Dynamic constant (Lab B) |
| --- | --- | --- |
| Confirming data in `javap -v` | `NestMembers` on host and `NestHost` on member | `Dynamic` in constant pool and `BootstrapMethods` |
| Notable bytecode behavior | `invokestatic` invokes nestmate's `private` method | `ldc` loads value resolved/being resolved via bootstrap |
| Related JVM mechanism | Access control check across classes in a nest | Symbolic reference resolution and value type checking |
| How to verify at runtime | `getNestHost()` / `isNestmateOf()` return true; private call succeeds | Bootstrap logs once; two calls return identical value |
| Boundary to remember | Host/member must mutually validate and share a runtime package | Constant resolves per runtime constant pool entry, not per `ldc` execution |

**Common misconceptions:**

- "The name `Outer$Inner` proves they are in the same nest": false; the name only hints at structure. Check both attributes and, if needed, reflection APIs.
- "`InnerClasses` alone grants `private` access": false; the JVM relies on nest rules when granting nestmate access.
- "`CONSTANT_Dynamic` calls the bootstrap every time the constant is read": false; the resolved result for the same runtime constant pool entry is reused.
- "`Dynamic` and `InvokeDynamic` are the same": false; one produces a **value** consumed by `ldc`, while the other resolves a **call site** for `invokedynamic`.
- "Declaring `static final` in Java must make `javap` show `Dynamic`": false; many values compile to literals, `ConstantValue`, or regular initialization bytecode.
- "Java 11 is the maximum runtime for major 55 classes": false; newer JVMs can still load valid Java 11 class files. Conversely, a JVM that does not support major 55 cannot run them.

## 7. Troubleshooting When Running Yourself

- **`javap` cannot find the class:** check filename, working directory, and classpath; quote names containing `$` appropriately for your shell. A **JDK** is required for `javap`; a JRE alone may omit it.
- **Not seeing major 55:** check `javac --release 11` or `maven.compiler.release`. Do not confuse the running JDK version with the class-file version.
- **Not seeing `NestHost` / `NestMembers`:** make sure you are inspecting both newly compiled `.class` files from Lab A, not differently named files or stale builds.
- **Not seeing `Dynamic`:** inspect `generated/GeneratedCondy.class` written by ASM, not `CondyLab.class` (which only holds the code that *generates* the class). Seeing `invokedynamic` for string concatenation in another class is not evidence of condy.
- **`BootstrapMethodError` or `IllegalAccessError`:** check the descriptor, return type, bootstrap method accessibility, and host/member relationships. When invoking via reflection, errors inside the method may be wrapped in `InvocationTargetException`; inspect `getCause()` for the root cause. Do not bypass access checks or use internal JDK APIs to fix it.
- **Maven cannot download ASM:** check connectivity to Maven Central and the artifact version, then re-run once the dependency is available.

## 8. Self-Check Comprehension Questions

1. In Lab A, which file contains `NestMembers`, and which contains `NestHost`? Which opcode proves `Inner` directly invokes `private secretText()`?
2. Why are `InnerClasses` and `$` in filenames insufficient to conclude two classes are nestmates?
3. In Lab B, point out the `Dynamic` entry, the `ldc` opcode, and the `BootstrapMethods` table together; which indices link these three landmarks?
4. Change the name `GREETING` to `TITLE` in the `ConstantDynamic` constructor, re-run, and predict the exact stdout lines. Then explain why only one bootstrap log line still appears.
5. If you create **two distinct `ConstantDynamic` entries** and use both, what should you expect for the number of bootstrap invocations? (Hint: resolution is tied to each runtime constant pool entry; distinct entries can be resolved separately.)

**Completion criteria:** obtain both pairs of evidence, consisting of (a) `NestMembers` + `NestHost` and direct `invokestatic`; (b) `Dynamic` + `BootstrapMethods` + `ldc`, along with stdout proving the bootstrap ran only once for the two-call example. You should be able to explain *why* the JVM behaves this way, not merely recognize keywords.

## 9. Applicable Reference Documentation

- [JEP 181 — Nest-Based Access Control](https://openjdk.org/jeps/181): motivation and nestmate access rules.
- [JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309): goals and design of condy.
- [Java Virtual Machine Specification, `4.7.28 and `4.7.29](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html#jvms-4.7.28): `NestHost` / `NestMembers` attributes.
- [Java Virtual Machine Specification, `4.4.10](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html#jvms-4.4.10): `CONSTANT_Dynamic` and `CONSTANT_InvokeDynamic` structures.
- [JDK 11 — ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html): standard bootstraps since Java 11.
- [ASM — release versions](https://asm.ow2.io/versions.html): bytecode generation/analysis library releases; example uses ASM 9.11.1.

The nest and condy attributes were introduced in Java 11 and remain part of the modern class-file/JVM specification. The examples use public tools and APIs, avoiding obsolete approaches or JDK-internal APIs.