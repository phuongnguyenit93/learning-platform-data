# Distinguishing JVM mechanisms from language access rules — Nest-based access in Java 11+

## 1. The problem and key conclusion

Starting in **Java 11**, **JEP 181 — Nest-Based Access Control** allows classes/interfaces belonging to the **same nest (nestmates)** to directly access each other's `private` members at the **JVM level**. This is a change in **access-checking rules when linking/executing bytecode**, not new syntax, and it **does not broaden the `private` rules of the Java language**.

In Java source code, having a nested class read a `private` member of its outer class or a nested sibling has long been valid. JDK 11 brings how the JVM checks permissions closer to the nesting concept Java source already had, so `javac` no longer needs to generate synthetic accessor methods in many cases as before.

Remember three **distinct** layers:

1. **Java source/JLS:** `javac` evaluates whether an access expression is valid according to declaration scope, names, modifiers, types, and language rules.
2. **Class file/JVMS:** `javac` writes separate class files, which may contain `NestHost` and `NestMembers` attributes to describe the nest.
3. **JVM runtime:** when linking/executing a reference to a `private` member, the JVM checks whether the caller belongs to the **same valid nest** as the class declaring the member.

**Do not interpret** this as "Java 11 lets any two classes in the same package access each other's private members." Also **do not interpret** this as "since the JVM checks nestmates, any way of writing a Java source expression is valid."

This lesson uses **Java 11 rules that still apply on modern JDKs**; examples are compiled with `javac --release 11`, featuring both a **successful compilation** case and an **intentionally rejected** case.

## 2. Access rules at the Java language layer: JLS 6.6.1

In Java, a member's access modifier affects **where the member can be used in source**. According to the **Java Language Specification (JLS) §6.6.1**, `private` can be accessed within the **body of the enclosing top-level type where the member is declared**. That includes code in nested types inside that top-level type.

Overview table:

| Member modifier | Java source rule (overview) | Changed by nest-based access? |
| --- | --- | --- |
| `public` | Accessible if type, module, and related conditions permit | No |
| `protected` | Same-package or subclass rules, with access-context constraints | No |
| *package-private* (no modifier) | Accessible from the same package when conditions are met | No |
| `private` | Accessible within the body of the **enclosing top-level type of the declaration** | **Unchanged in source** |

Note: the JLS also has specific rules for subtypes, nested types, protected access, name resolution, generic types, and modules. The table states only the core scope and does not replace the full JLS.

### 2.1. Outer class, nested class, and sibling nested class

This Java code is **valid**:

```java
public class Container {
    static class Secret {
        private final int number = 7;

        private int doubled() {
            return number * 2;
        }
    }

    static class Reader {
        static int read(Secret secret) {
            return secret.number;      // Valid.
        }

        static int calculate(Secret secret) {
            return secret.doubled();   // Valid.
        }
    }
}
```

Both `Container.Secret` and `Container.Reader` reside inside the **same top-level type `Container`**, so per the **JLS** the access expressions are valid. This does not require `Reader` to extend `Secret`; the two classes have a **nesting** relationship, not an **inheritance** relationship.

If the outer class declares a private field, a nested class can use that field when it has a proper instance or when the field is static. If a nested class declares a private constructor/method/field, other code inside the same top-level type can also reference it per the corresponding rules.

### 2.2. Two top-level classes in the same package still lack private access

The following example is **intentionally wrong** (not to be used as runnable code):

```java
package demo;

class Alpha {
    private int secret = 42;
}

class Beta {
    int read(Alpha alpha) {
        return alpha.secret; // COMPILE ERROR: private access.
    }
}
```

`Alpha` and `Beta` may be in the same package, or even in the **same `.java` file**, yet they are **not** within the same top-level type body. Per the JLS, `Beta` cannot access `Alpha.secret`.

`package-private` is a different access level from `private`. If functionality must be exposed between two top-level classes in the same package, design appropriate APIs/methods or consider package-private when encapsulation requirements match; **do not rely on Nest-based access to break private**.

### 2.3. Subclasses do not automatically get private access to superclass

```java
class Parent {
    private int secret = 42;
}

class Child extends Parent {
    int read() {
        // return secret; // Invalid: private is not inherited.
        return 0;
    }
}
```

This is an illustrative snippet; the invalid line is commented out. A subclass **is not a nestmate merely by extending**. Java still requires using access APIs intentionally provided by the superclass, or code must sit inside a valid nesting scope per the JLS. Do not confuse `private` with `protected`.

## 3. What does the JVM do differently since Java 11?

Each nested class in Java is compiled into a separate class file, such as:

```text
Container.class
Container$Secret.class
Container$Reader.class
```

The JVM operates on separate class files. Before the nestmates mechanism, direct `private` access between two separate class files was not allowed by the JVMS; the compiler often generated **synthetic accessors** (for example, helper methods named `access$...`) so valid Java source programs could still run.

Since **JEP 181 in Java 11**, the JVM recognizes a **nest**: a group of classes/interfaces permitted mutual access to each other's `private` members, provided metadata and runtime conditions are valid. `javac` can compile direct access to private fields/methods/constructors without relaxing modifiers or adding an intermediate accessor solely because class files are separate.

### 3.1. Nest host and nest members

A **nest host** is the class/interface that manages a nest. Other members are called **nest members**.

In class-file version **55.0** (Java 11), two key attributes are:

| Class-file attribute | Placed on which class? | Role |
| --- | --- | --- |
| `NestMembers` | Nest host | Lists classes/interfaces permitted by the host to join the nest |
| `NestHost` | Non-host nest member | Points to its host class/interface |

Example:

```text
NestAccessDemo.class
  NestMembers:
    NestAccessDemo$Vault
    NestAccessDemo$Reader

NestAccessDemo$Vault.class
  NestHost: class NestAccessDemo

NestAccessDemo$Reader.class
  NestHost: class NestAccessDemo
```

These names and relationships match the test program in section 7. The `NestMembers` and `NestHost` attributes must **match each other** per JVMS rules. You cannot arbitrarily edit a class file to claim membership in another class's nest without host recognition.

**`InnerClasses` does not replace `NestHost/NestMembers`:** `InnerClasses` primarily describes nested-type structure for class files and tools; `private` nest access in the JVM must rely on valid nest checks. `EnclosingMethod` is likewise metadata about the local/anonymous class context, not a blanket license to call any private member.

### 3.2. Where does the JVM check permissions?

Per the **Java Virtual Machine Specification (JVMS) §5.4.4 — Access Control**, during resolution/linking of a reference to a class, field, or method, the JVM checks whether the caller is allowed to access the target.

For a `private` member, the condition the JVM cares about is whether the caller is in the same **nest** as the class/interface declaring the member. Sharing a package name is **not enough**. A nest must satisfy **runtime package**, **nest host**, and membership-declaration checks.

It should not be said that the JVM "dropped all private checks" after Java 11. In reality, the JVM **changed the condition for permitting private access** from the same single class to the same **valid nest**.

### 3.3. Runtime package is not simply the same package line

In the JVMS, a **runtime package** is tied to both **package name and defining class loader**. If two classes have the same `package demo;` line yet are defined by two different class loaders, they **do not automatically** belong to the same runtime package. Nestmates must satisfy runtime-package limits and corresponding metadata; related classes normally share the same loader and runtime module.

Because a runtime package is bound to a runtime module, nest-based access is not a mechanism to cross **module boundaries**. `module-info.java`, exports/opens, and module rules still serve their own role. Do not use same-nest access as a reason to drop class-loader, module, or code-loading controls.

### 3.4. What if metadata is invalid or missing?

A class file that declares no `NestHost` is typically **its own host**; if it also lists no `NestMembers`, it forms a **singleton nest** consisting of just that class.

If a class file declares a nest incorrectly, the host does not recognize the member, or the runtime package mismatches, checking can hit **`IncompatibleClassChangeError`**. If the caller lacks permission to access the target member, the JVM can report **`IllegalAccessError`**. These errors occur at the **bytecode linking/execution layer**, distinct from the compile-time message "`private has private access`" detected by `javac` in source.

Do not promise that any arbitrary broken class file will always throw one exact exception type before all other operations; resolution, loading, and validation ordering also matter.

## 4. Comparing the three control layers: compiler, JVM, and reflection

| Question | Java source / compiler | JVM / runtime | Reflection / Method Handles |
| --- | --- | --- | --- |
| Who decides? | `javac` per JLS | JVM per JVMS / class-file metadata | Reflection/lookup APIs and related access rules |
| Check layer | When compiling source | When loading/linking/resolving/executing references | When looking up/reading/invoking members via API |
| Do nestmates matter? | Nested Java source already has lexical access per JLS | Java 11 JVM grants **direct private access between valid nestmates** | APIs can honor nestmates while also applying their own checks |
| Two top-level classes in same package? | Cannot read each other's private members | Not nestmates merely due to package | No automatic private access |
| Class in another module? | Must follow type/module rules | Must follow runtime/package/module rules | Additional lookup, export/open, and accessibility conditions |
| Common errors | Compile-time error | `IllegalAccessError`/`IncompatibleClassChangeError` when relevant issues occur | `IllegalAccessException`/`InaccessibleObjectException` or appropriate lookup error |

### 4.1. Class.getNestHost, getNestMembers, isNestmateOf

Since **Java 11**, `java.lang.Class` provides:

```java
Class<?> host = SomeClass.class.getNestHost();
Class<?>[] members = SomeClass.class.getNestMembers();
boolean same = A.class.isNestmateOf(B.class);
```

These are **APIs for observing nest relationships**, not APIs asking the JVM to "grant private access" to any class.

- `getNestHost()` returns the host of the current nest; for a singleton nest, returns that class itself.
- `getNestMembers()` returns an array of members. **The host is at position 0**, while the order of remaining members is **not guaranteed**; if stable output is needed, sort before printing.
- `isNestmateOf(other)` returns `true` if two classes/interfaces belong to the same nest (including a class with itself). Do not infer from filenames or `$` prefixes.

**Caution:** `getNestMembers()` is not synonymous with `getDeclaredClasses()`; they ask two different questions. The nest API reflects the JVM access group, which can include compiler-generated types for nested constructs; `getDeclaredClasses()` primarily reflects member classes/interfaces declared inside the class. Do not conclude a class is a nestmate merely because its binary name contains `$`.

For arrays, primitives, and `void`, the Java 11 Javadoc describes returning the corresponding singleton nest. In cases of malformed class files or unloadable classes, some introspection APIs may throw errors per the Javadoc; the hands-on example in section 7 uses valid class files.

### 4.2. Nest-based access does not allow arbitrary setAccessible calls

Java reflection (such as `Field`, `Method`, `Constructor`), `MethodHandles.Lookup`, and the Java Platform Module System have **separate rules** regarding callers, access rights, and opened packages.

Example:

```java
Field field = A.class.getDeclaredField("secret");
// field.setAccessible(true); // Do not assume this always succeeds.
```

This is an explanatory snippet requiring `import java.lang.reflect.Field;` and a suitable class `A`. `setAccessible(true)` is not a default right of every caller: Java modules and reflective-access limits can reject it, for example with `InaccessibleObjectException`. Do not disable module encapsulation just to read private members in production applications.

`MethodHandles.privateLookupIn(...)` also requires a caller with appropriate lookup privileges and respects module boundaries. **JEP 181 provides no magic for arbitrary code to become a nestmate** or bypass reflection API validation steps.

### 4.3. Distinguishing bytecode capability from Java source validity

At the **JVM layer**, class files with valid nest metadata are permitted private access between nestmates. The bytecode specification does not require them to have been produced by `javac` itself.

At the **Java source layer**, `javac` still enforces the JLS: one top-level class cannot directly read private members of an independent top-level class merely because one might want to "put them in the same nest." Using a bytecode generation tool to construct a nest not present in Java syntax **does not extend the JLS** and is not a recommended API design approach.

## 5. Why is JEP 181 useful even without adding new syntax?

Nest-based access closes a gap between the **language** and **how the compiler emits bytecode**:

```text
Java source rules:
  Container.Reader is valid when reading Container.Secret's private member
                  │
                  ▼
javac --release 11:
  Container.class
  Container$Reader.class   + NestHost: Container
  Container$Secret.class   + NestHost: Container
  Container.class          + NestMembers: Reader, Secret
                  │
                  ▼
JVM:
  Verifies both classes are in the same valid nest
  Permits direct private getfield/invoke...
```

**Important benefits:**

- Reduces the need for the compiler to generate synthetic methods bridging class files belonging to the same source construct.
- Keeps the member with the `private` modifier in the class file while enabling the JVM to execute valid access between nestmates.
- Supports a more consistent access-checking model for core reflection and method handles in nestmate contexts.
- Useful for bytecode analysis tools, code-generation libraries, and understanding `javap` output.

**What it does not change:**

- The meaning of `public`, `protected`, *package-private*, and `private` in Java source.
- The fact that `private` is not inherited.
- Whether a top-level class in the same package can access another class's private members.
- Resolution rules for methods, types, modules, and class-loader boundaries outside nest scope.
- Business data security, authentication, and service-level access control.

An ordinary Java program **does not need to call nest APIs** to obtain access that is already valid; the compiler and JVM handle the mechanism. `getNestHost()`/`getNestMembers()` are introspection/diagnostic tools when you need to understand class files.

## 6. Java 11 example: nested siblings accessing private members directly

Create the file **`NestAccessDemo.java`**. The program contains:

- `NestAccessDemo`: **top-level host**.
- `Vault`: static nested class with a **private constructor**, **private field**, and **private method**.
- `Reader`: static nested sibling, directly using all three private members of `Vault`.
- `Outside`: **another top-level class in the same compilation unit/package**, not a nestmate.

For stable output, the program sorts names from `getNestMembers()`, rather than relying on member ordering after the host.

```java
import java.util.Arrays;
import java.util.stream.Collectors;

public class NestAccessDemo {
    static class Vault {
        private final int code;

        private Vault(int code) {
            this.code = code;
        }

        private String label() {
            return "vault:" + code;
        }
    }

    static class Reader {
        static Vault create(int code) {
            return new Vault(code);  // Sibling's private constructor.
        }

        static int read(Vault v) {
            return v.code;           // Sibling's private field.
        }

        static String describe(Vault v) {
            return v.label();        // Sibling's private method.
        }
    }

    public static void main(String[] args) {
        Vault vault = Reader.create(42);
        boolean same = Vault.class.isNestmateOf(Reader.class);
        boolean external = Vault.class.isNestmateOf(Outside.class);

        if (!same || external
                || Reader.read(vault) != 42
                || !Reader.describe(vault).equals("vault:42")
                || Vault.class.getNestHost() != NestAccessDemo.class) {
            throw new AssertionError("Nest access validation failed");
        }

        String names = Arrays.stream(
                NestAccessDemo.class.getNestMembers())
                .map(Class::getSimpleName)
                .sorted()
                .collect(Collectors.joining(", "));

        System.out.println("nest host = "
                + Vault.class.getNestHost().getSimpleName());
        System.out.println("nest members = [" + names + "]");
        System.out.println("siblings = " + same);
        System.out.println("same-package top-level nestmate = "
                + external);
        System.out.println("private constructor = "
                + (vault != null));
        System.out.println("private field = "
                + Reader.read(vault));
        System.out.println("private method = "
                + Reader.describe(vault));
        System.out.println("ALL CHECKS PASSED");
    }
}

class Outside {
    // Same package/compilation unit, yet not inside NestAccessDemo.
}
```

Run in the directory containing the file:

```bash
javac --release 11 NestAccessDemo.java
java NestAccessDemo
```

**Verified compiled/executed output:**

```text
nest host = NestAccessDemo
nest members = [NestAccessDemo, Reader, Vault]
siblings = true
same-package top-level nestmate = false
private constructor = true
private field = 42
private method = vault:42
ALL CHECKS PASSED
```

### 6.1. Why is each line right?

- `nest host = NestAccessDemo`: class `Vault` is recorded as a member of the nest hosted by the outer top-level class `NestAccessDemo`.
- `nest members = [...]`: the host and two nested classes belong to the same nest. The list is **sorted** so no unspecified ordering is assumed.
- `siblings = true`: `Vault.class.isNestmateOf(Reader.class)` returns true.
- `same-package top-level nestmate = false`: `Outside` is not a nested member of `NestAccessDemo`, despite being in the same source file and default package.
- `private constructor = true`: `Reader.create` successfully invokes `new Vault(code)` despite the `private` constructor.
- `private field = 42`: `Reader` directly accesses `v.code`.
- `private method = vault:42`: `Reader` directly invokes `v.label()`.
- `ALL CHECKS PASSED`: the program checks both nest relationships and data rather than relying on output that merely "looks right."

### 6.2. Inspecting bytecode with javap

After `javac --release 11` generates class files, run:

```bash
javap -v -p NestAccessDemo
javap -v -p 'NestAccessDemo$Reader'
javap -v -p 'NestAccessDemo$Vault'
```

These commands inspect class files; single quotes around names containing `$` prevent the shell from expanding variables in some environments. `javap` is included in the JDK.

In the verified output:

```text
major version: 55
...
NestHost: class NestAccessDemo
```

The command on `NestAccessDemo$Reader` shows **classfile major version 55** and `NestHost`. The host's class file records `NestMembers` listing the two members.

In `Reader`'s bytecode, there are **direct** references such as:

```text
invokespecial ... // Method NestAccessDemo$Vault."<init>":(I)V
getfield      ... // Field NestAccessDemo$Vault.code:I
invokevirtual ... // Method NestAccessDemo$Vault.label:()Ljava/lang/String;
```

The `...` represents index/offset locations printed by `javap`, which can vary by compiler; it is not mandatory bytecode syntax. The core point is that these instructions access **a `private` member of another class file in the same nest**, rather than calling a compiler-generated synthetic accessor `access$...`.

**Do not confuse class-file version with Java runtime version:** `--release 11` requests Java 11-compatible syntax/API and class files, yet you can still run the result on a newer JDK.

## 7. Intentional negative test: same-package top-level class is rejected

Keep the class files compiled in section 6. Create a separate file **`DeniedSamePackage.java`** next to `NestAccessDemo.java`:

```java
public class DeniedSamePackage {
    public static void main(String[] args) {
        System.out.println(
                NestAccessDemo.Reader.create(5).code);
        // INTENTIONALLY WRONG: Vault.code is private.
    }
}
```

Run:

```bash
javac --release 11 -cp . DeniedSamePackage.java
```

**Expected result: compilation FAILS** because `code` has `private access` in `Vault`. The exact message may differ across JDKs and system locales; do not hardcode exact line numbers or full messages as golden output.

This case was verified in the test environment: `javac` returned a non-zero exit code, with diagnostics containing the phrase `private access`. This is a **Java source rule error**, not a runtime `IllegalAccessError`. The file is designed **not to compile**, so do not include it in the compilation command for the successful program in section 6.

### 7.1. If access is desired, how should it be done?

Choose a **valid source design**, depending on encapsulation needs:

1. Move the coordinating logic into a nested class inside the same top-level type if it is genuinely an internal part of the same abstraction.
2. Provide a `public` or *package-private* method with appropriate checks/conditions, instead of exposing the private field directly.
3. Use an API interface or service aligned with business responsibilities; do not manually edit class-file attributes to "open private."

Nest-based access supports the compiler/JVM for valid code, **not** arbitrary resource delegation to any caller.

## 8. Common confusions about nested types, class files, and the JVM

### 8.1. Nested source does not mean inheritance

A `static nested class`, an inner class, a local class, or an anonymous class has a nesting relationship with its top-level type; they do not become subclasses of the outer class merely by being declared inside it.

Conversely, a `class Child extends Parent` in the same package has an inheritance relationship, and does not automatically belong to `Parent`'s nest. A nest is an **access-structure/metadata relationship**, distinct from the superclass chain.

### 8.2. Same binary name prefix is not enough

The name `Outer$Inner` is a class-file convention for Java nested classes and can be used by bytecode generation tools. **The JVM does not verify nestmates simply by checking a name prefix.** Proper host/member attributes, the same runtime package, and necessary validation are required.

### 8.3. Same source file is also not enough

In the same file, you can declare one `public class Main` plus multiple package-private top-level classes. Those independent top-level classes **do not automatically belong to `Main`'s nest**. The `Outside` and `DeniedSamePackage` examples prove this.

### 8.4. Looking only at InnerClasses is not enough

`javap -v` can print `InnerClasses`, `NestHost`, and `NestMembers` together. `InnerClasses` helps describe declaration structure; **JVM nest access** relies on conditional host/member relationships, not merely whether a type has `$` or appears in `InnerClasses`.

### 8.5. "Private is inherited" after Java 11 is false

`private` is not inherited as a normally accessible member. Nested siblings can call private members due to **the JLS's lexical enclosing rules** and the JVM's nestmate mechanism, not because of `extends`.

### 8.6. Reflection still has boundaries

`Class.isNestmateOf` is introspection; it does not automatically alter `Field` or `Method` permissions. Calling `setAccessible(true)`, `MethodHandles.privateLookupIn`, or accessing modules is not a default privilege of any caller. Always respect encapsulation and module boundaries.

### 8.7. Different class loaders can invalidate a nest

Same source package name with **different defining class loaders** creates separate runtime packages, so metadata can no longer establish a valid nest between them. In plugin/agent/custom-class-loader applications, pay special attention to linkage errors and class identity instead of assuming matching class names always denote the same class.

## 9. Common errors and how to distinguish them

| Symptom | Detection layer | Possible cause | How to handle |
| --- | --- | --- | --- |
| `javac: ... has private access` | Java source / compiler | Access from an independent top-level type | Fix source / access API / lexical nesting |
| `IllegalAccessError` when running class file | JVM resolution / access | Caller not allowed to access member, nest mismatch, or binary differs from expectation | Inspect class files, runtime classes, called method, and nest metadata |
| Nest-related `IncompatibleClassChangeError` | JVM nest validation | Inconsistent host/member declarations or wrong runtime package | Recompile class files synchronously; check class loader / shading |
| `NoClassDefFoundError` | JVM loading / resolution | Missing class or error resolving nest host/member | Check deployment, classpath / modulepath / class loader |
| `getNestMembers` returns fewer/unexpected entries | Introspection | Class-file version, host/member metadata, or class kind differs from expectation | Run `javap -v`, distinguish member classes from nest members |
| `getNestMembers` order differs | Introspection | Order after host is not guaranteed | Sort before comparing/displaying |
| `isNestmateOf` false despite same package | JVM / Class API | Same package is not synonymous with same nest | Check host and attributes |
| `access$...` appears in old binaries | Previous-generation compiler/class file | May be a synthetic accessor for nested private access | Understand bytecode history; not an application API |
| Reflection denied | Reflection / module | Member visibility, lookup rights, package not opened | Use properly authorized APIs; avoid opening modules indiscriminately |
| "`A.class == B.class`" false despite same name | Class loader | Class identity includes defining loader | Check loaders and runtime packages |
| Editing bytecode `NestHost` on one side fails | JVMS validation | Member claims host but host does not recognize it | Do not forge invalid nest metadata; use proper compiler/toolchain |
| Type/field inaccessible despite same nest | Other JLS/JVMS conditions | Type accessibility, name resolution, module, or other constraint | Determine whether the error is compile-time or runtime |

## 10. Knowledge self-check

**Question 1.** Does Java 11 allow two top-level classes in the same package to read each other's `private` members?  
**Answer:** No. In Java source, `private` still follows the body scope of the top-level type enclosing the declaration; same package is not enough.

**Question 2.** `Container.Reader` is a sibling of `Container.Vault`. Can `Reader` call `Vault.privateMethod()`?  
**Answer:** Yes, if the Java expression is valid within the same top-level type and the corresponding type/instance is available; in the JVM, the class files must belong to the same valid nest.

**Question 3.** Why is JEP 181 still useful if source code was already valid before Java 11?  
**Answer:** Previously, the JVM checked `private` at the level of individual class files, so the compiler often added intermediate accessors. Java 11 enables direct private access between valid nestmates in the JVM, aligning better with source.

**Question 4.** What are `NestHost` and `NestMembers` used for?  
**Answer:** Members record their host in `NestHost`; the host lists members in `NestMembers`. The JVM uses them to identify the group permitted same-nest private access.

**Question 5.** Can `Class.isNestmateOf` be used to "add" two classes into a nest?  
**Answer:** No. It is a **query/check** method returning a boolean; it does not modify class files or access permissions.

**Question 6.** Does `getNestMembers()` always order nested classes according to their declaration order in source?  
**Answer:** No. Apart from the host at the first position, the remaining order is not guaranteed.

**Question 7.** Why is a class named `Outer$Another` not necessarily a nestmate of `Outer`?  
**Answer:** The JVM does not rely on name prefixes; it requires valid nest metadata and runtime-package/loader conditions.

**Question 8.** Does a subclass of `Vault` automatically become a nestmate to read private fields?  
**Answer:** No. Inheritance and nest membership are two distinct relationships; `private` is not inherited as an accessible member.

**Question 9.** When encountering a private error in `javac` versus `IllegalAccessError` at runtime, is it the same cause?  
**Answer:** Not necessarily. One is a compile-time JLS check; the other is a JVMS/linkage check of running class files. Diagnose at the right layer.

**Question 10.** Does JEP 181 open `private` across module boundaries or waive package-open requirements for reflection?  
**Answer:** No. Nests must satisfy runtime-package/loader and corresponding access rules; reflection/modules enforce separate checks.

## 11. Summary

```text
JLS / javac (source)
  ├─ private valid within body of enclosing top-level type
  ├─ nested siblings can access each other
  └─ two top-level classes in same package CANNOT read each other's private
             |
             v
Java 11 class files (major 55)
  ├─ NestHost on member
  └─ NestMembers on host
             |
             v
JVMS / JVM (runtime)
  ├─ identifies same valid nest, same runtime package
  ├─ checks private permission at resolution
  └─ permits direct private field/method/constructor access between nestmates
```

**Most important takeaway:** JEP 181 extends **how the JVM verifies `private` access between class files with a nest relationship**, and **does not alter `private` access permissions of Java source programs**. Valid compilation scope is still determined by the JLS; compiled bytecode must still be re-verified by the JVM per the JVMS.

To understand a specific case, ask in order: **is source valid per JLS?** → **do class files have correct `NestHost/NestMembers`?** → **do runtime package/class loader/module match?** → **does the JVM accept the private reference at resolution?**

### Official references that still apply

- [OpenJDK — JEP 181: Nest-Based Access Control](https://openjdk.org/jeps/181)
- [Java SE 11 — JLS §6.6.1: Determining Accessibility, private rule within top-level type](https://docs.oracle.com/javase/specs/jls/se11/html/jls-6.html#jls-6.6.1)
- [Java SE 11 — JVMS §5.4.4: JVM Access Control and nestmate test](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.4)
- [Java SE 11 — JVMS §4.7.28: NestHost Attribute](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.28)
- [Java SE 11 — JVMS §4.7.29: NestMembers Attribute](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.29)
- [Java SE 11 — java.lang.Class: getNestHost/getNestMembers/isNestmateOf](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html)
- [Java SE 11 Release Notes — JEP 181 and language compatibility](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html)
- [Java SE 25 — JVMS §5.4.4, nestmate mechanism remains specified](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html#jvms-5.4.4)