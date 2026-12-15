# `NestHost` and `NestMembers` in class files — nest-based access control since Java 11

## 1. The problem Java 11 solves

In Java source, a nested class (`nested class`), an enclosing class (`enclosing class`), and other classes nested inside the same class can reference each other's `private` members when the language's access rules permit.

Example:

```java
public class Example {
    private static int secret = 42;

    static class Reader {
        static int read() {
            return secret;  // Valid in Java source.
        }
    }
}
```

Each class is compiled into **a separate class file**, such as `Example.class` and `Example$Reader.class`. On targets older than Java 11, the JVM did not understand `private` access between two different class files in this sense; `javac` typically had to generate **synthetic accessor methods** to carry out the call through an intermediary with appropriate access level.

Since **Java 11, JEP 181 — Nest-Based Access Control**, the JVM understands the concept of a **nest**: a set of classes/interfaces permitted to directly access each other's `private` members. That relationship is declared using **two attributes at the `ClassFile` level**:

- **`NestHost`:** a member class declares **who is the host of the nest to which it belongs**.
- **`NestMembers`:** the host class publishes **which classes/interfaces are permitted to be members of its nest**.

The decisive point: **bidirectional declaration and JVM validation of the relationship**, rather than an arbitrary class unilaterally claiming to belong to another class's nest. Both attributes start from **class-file major version 55.0**, corresponding to Java 11, and remain in effect in current JVMs.

**Lesson focus:** the format of the two attributes, the host–members relationship, membership validation conditions, connection to `private` access, how to use `javap -v` and `Class.getNestHost/getNestMembers/isNestmateOf`, binary compatibility when building/mixing class files, and how to distinguish nest metadata from traditional nesting metadata.

> **Essence:** `NestHost` and `NestMembers` are **binary metadata used by the JVM for access control**, not Java annotations or an API allowing every class in the same package to read each other's `private` members.

## 2. Visualizing a nest

Suppose the source:

```java
public class Vault {
    private static String rootSecret = "ROOT";

    static class Reader {
        private static String ownSecret = "READER";
    }

    static class Writer {
        private static String ownSecret = "WRITER";
    }
}
```

Normally `javac --release 11 Vault.java` generates:

```text
Vault.java
   |
   +-- Vault.class           (nest host)
   +-- Vault$Reader.class    (nest member)
   +-- Vault$Writer.class    (nest member)
```

Metadata conceptually:

```text
Vault.class
  NestMembers:
    Vault$Reader
    Vault$Writer

Vault$Reader.class
  NestHost: class Vault

Vault$Writer.class
  NestHost: class Vault
```

The JVM allows `Vault`, `Vault$Reader`, and `Vault$Writer` to be **nestmates**, so `private` members can be accessed from the bytecode of those classes subject to other relevant access rules. For Java source, the compiler still enforces language policy; JVM support for private nestmate access does not turn Java source expressions that are otherwise forbidden into valid ones.

**The host is also a member** of the nest it hosts, yet `NestMembers` on the host usually **only lists the remaining classes/interfaces**, without needing to repeat the host itself. A class **without** `NestHost` is considered its own nest host. If it also does not list `NestMembers`, it is a **singleton nest**.

### One-way relationship is not enough

```text
Reader  --NestHost--> Vault
Vault   --NestMembers--> Reader, Writer
Writer  --NestHost--> Vault

=> Reader, Vault, Writer can share a nest if the
   run-time package and metadata validation conditions are met.
```

If there is only `Reader.NestHost=Vault` while `Vault` does **not** list `Reader`, the relationship **is not accepted**. This is an important security constraint: the creator of a class file cannot simply write `NestHost` pointing to a class with private data and obtain `private` read access.

## 3. Where does `ClassFile` store attributes?

The `ClassFile` structure per JVMS §4.1:

```text
ClassFile {
    u4             magic;               // 0xCAFEBABE
    u2             minor_version;
    u2             major_version;
    u2             constant_pool_count;
    cp_info        constant_pool[constant_pool_count - 1];
    u2             access_flags;
    u2             this_class;
    u2             super_class;
    u2             interfaces_count;
    u2             interfaces[interfaces_count];
    u2             fields_count;
    field_info     fields[fields_count];
    u2             methods_count;
    method_info    methods[methods_count];
    u2             attributes_count;
    attribute_info attributes[attributes_count];
}
```

`NestHost` and `NestMembers` reside in **`attributes[]` of the entire `ClassFile`**, not inside a specific `field_info` or `method_info`.

An attribute in general:

```text
attribute_info {
    u2 attribute_name_index;
    u4 attribute_length;
    u1 info[attribute_length];
}
```

`attribute_name_index` points to a `CONSTANT_Utf8_info` in the constant pool, containing the literal name `"NestHost"` or `"NestMembers"`. The remaining fields of the two attribute types are presented in sections 4 and 5.

| Component | Meaning | Do not confuse with |
| --- | --- | --- |
| `major_version=55` | Java 11 bytecode format | Does not mean Java source must use new syntax |
| `constant_pool` | Holds symbolic references, class names, attribute-name UTF8, etc. | Not a permission list on its own |
| `ClassFile.attributes[]` | Metadata of the entire class/interface | Not a runtime annotation |
| `NestHost` | Member declares its host | Not a superclass |
| `NestMembers` | Host publishes authorized members | Not a list of all subclasses |
| `InnerClasses` | Metadata reflecting a class/member relationship in source/binary | Does not replace nest authorization |
| `EnclosingMethod` | Metadata of a local/anonymous class with its lexical enclosing method if present | Does not define the nest host |

The class-file format uses **big-endian** for multi-byte values `u2`, `u4`. For `u2`, the value is unsigned 16-bit; `u4` is unsigned 32-bit. Calculating offsets must follow the **structure being parsed**, because the constant pool contains entries of varying lengths.

## 4. Binary format of `NestHost_attribute`

Per JVMS §4.7.28:

```text
NestHost_attribute {
    u2 attribute_name_index;
    u4 attribute_length;
    u2 host_class_index;
}
```

Interpretation:

| Field | Size | Constraint / meaning |
| --- | --- | --- |
| `attribute_name_index` | 2 bytes | Valid index into constant pool; entry must be `CONSTANT_Utf8_info("NestHost")` |
| `attribute_length` | 4 bytes | **Equals 2**, since the payload is only one `u2` |
| `host_class_index` | 2 bytes | Valid index into constant pool, entry of type `CONSTANT_Class_info` pointing to the declared host |

**Total size of the `NestHost_attribute` structure:** 2 + 4 + 2 = **8 bytes** in the attributes area (excluding constant pool entries). The `attribute_length` field has value **2**, because it does **not** count the 6-byte attribute header.

### Example reading via `javap -v`

Suppose `NestAttributesDemo$A.class` is compiled for Java 11:

```text
NestHost: class NestAttributesDemo
```

This line is how `javap` displays the reference from `host_class_index` to the host class. Some `javap` versions may differ in how they display constant-pool index details, but the meaning of the attribute does not change.

### What `NestHost` does not do

- Does not store public/private keys or a user's authentication credentials.
- Does not change the Java superclass or inheritance graph.
- Does not mean a class named `$Inner`; the nest host is determined via metadata, not inferred from the `$` character.
- Does not turn classes in the **same package** into nestmates if the host has not authorized them.
- Does not guarantee the JVM has already loaded or verified the host as soon as the class file is read; checks may be performed when access control/reflection is needed.

## 5. Binary format of `NestMembers_attribute`

Per JVMS §4.7.29:

```text
NestMembers_attribute {
    u2 attribute_name_index;
    u4 attribute_length;
    u2 number_of_classes;
    u2 classes[number_of_classes];
}
```

Interpretation:

| Field | Size | Constraint / meaning |
| --- | --- | --- |
| `attribute_name_index` | 2 bytes | Points to `CONSTANT_Utf8_info("NestMembers")` |
| `attribute_length` | 4 bytes | **2 + 2 × number_of_classes** |
| `number_of_classes` | 2 bytes | Number of entries in the `classes[]` array |
| `classes[]` | 2 bytes per entry | Each value is an index to a `CONSTANT_Class_info` of a host-authorized member |

If a host lists **two members**, `number_of_classes=2`, `attribute_length=2+2×2=6`. The total byte count of the attribute structure is **2+4+6=12**, excluding the constant pool.

If there are n members, the payload is not an array directly holding binary name strings; it contains **n constant-pool indices**, each leading to `CONSTANT_Class_info` and then to the class/interface name.

### Why does `NestMembers` usually not list the host itself?

The host already belongs to its own nest by definition. `NestMembers` is used to **authorize other classes/interfaces** to claim they belong to the host. When you call `getNestMembers()` in Java reflection, **the host appears** in the resulting array, because the API returns **all members of the nest** rather than copying the raw array of indices from the attribute verbatim.

### Structural constraints

The JVMS specifies:

- In a `ClassFile`, there is **at most one** instance of the **`NestHost`** attribute.
- Similarly, there is **at most one** instance of `NestMembers`.
- **Both `NestHost` and `NestMembers` must not appear in the same `ClassFile`**. A host cannot simultaneously claim to be a member of another host.
- Both attributes are defined **starting from class-file version 55.0 (Java 11)**.
- `NestMembers` lists the classes/interfaces that the host **permits to claim membership**; **the reverse condition must still hold**: each actual member must have `NestHost` pointing to the exact host and must be in the same run-time package.
- Entries that do not satisfy JVMS conditions are ignored during corresponding access checks; simply having a host list an arbitrary name is not enough to grant private access.
- A host having `NestMembers` does not need to turn the list into source-level inner class relationships; the metadata has direct security meaning to the VM.

**Do not use a class-file editing tool to insert/modify `NestMembers` without verifying preservation of the bidirectional relationship.** Errors may surface at runtime when resolving `private` accesses, even if JAR packaging or compiling the caller side earlier appeared to succeed.

## 6. JVM procedure for validating nestmate access

JVMS §5.4.4 — Access Control describes a **nestmate test** when bytecode in class D references a `private` field/method declared by class C.

Conceptually:

```text
isNestmate(D, C):

  If D == C:
      succeed

  Host_D = resolveNestHost(D)
  Host_C = resolveNestHost(C)

  If Host_D and Host_C are the SAME run-time class/interface:
      succeed
  Otherwise:
      deny private access
```

In the `resolveNestHost(M)` step:

1. If `M` **does not have** `NestHost`, then `M`'s host is `M` itself.
2. If it has `NestHost`, the JVM resolves `host_class_index` to a class/interface `H`.
3. Checks that `H` and `M` are in the **same run-time package**.
4. Checks that `H` has a `NestMembers` attribute.
5. Checks that `H`'s `NestMembers` attribute **lists the exact class/interface name M**.
6. If all conditions hold, `H` is a valid host. Otherwise, membership is invalid; the access process fails according to the JVMS mechanism.

### "Same run-time package" is not simply the same package string

In the JVMS, a run-time package depends on **the package name and the defining class loader**. Two classes with the same `package demo;` created by **two different defining class loaders** belong to **two different run-time packages**. Module layer constraints may also be involved because each run-time package belongs to a corresponding run-time module.

Therefore, private access cannot be bypassed by:

```text
Creating a class named "demo.Vault$Injected"
Setting package to "demo"
Writing NestHost pointing to "demo.Vault"
Loading via a different class loader
```

Having the same name does not mean having the same runtime identity. In addition to the class loader, the host must **authorize membership** via `NestMembers`; this is the primary barrier of the mechanism.

### What errors occur when metadata is inconsistent?

Per JVMS Java 11, when resolving a nest host for a class with a `NestHost` attribute where the host is not in the same run-time package, lacks `NestMembers`, or does not list the member, the check can result in **`IncompatibleClassChangeError`**. When an actual `private` access is denied, you may also observe **`IllegalAccessError`**; this class is a **subclass of `IncompatibleClassChangeError`**.

Other loading/linking errors such as `NoClassDefFoundError` or `ClassFormatError` can occur depending on the type of malformed metadata/missing class file and when the JVM detects it. Do not hardcode the expectation that every nest error must produce a single specific exception.

**Important:** conditions are evaluated when resolution/access control is needed; the JVM is not required to reject every class file with mismatched information **at the exact moment the class is loaded**, because there are multiple valid linking points. A program may run up to the point where the private reference is used before throwing an error.

## 7. Complete Java 11 example: host, member, sibling, and same-package class

Create the file **`NestAttributesDemo.java`**:

```java
import java.util.Arrays;
import java.util.stream.Collectors;

public final class NestAttributesDemo {
    private static final String SECRET = "HOST";

    private static String readA() {
        return A.hidden();
    }

    static final class A {
        private static String hidden() {
            return "A";
        }

        static String readHost() {
            return SECRET;
        }

        static String readB() {
            return B.hidden();
        }
    }

    static final class B {
        private static String hidden() {
            return "B";
        }
    }

    public static void main(String[] args) {
        System.out.println("crossPrivate=" + readA() + ","
                + A.readHost() + "," + A.readB());

        System.out.println("host=" +
                A.class.getNestHost().getSimpleName());

        System.out.println("hostOfHost=" +
                NestAttributesDemo.class.getNestHost().getSimpleName());

        System.out.println("siblingNestmates=" +
                A.class.isNestmateOf(B.class));

        System.out.println("nearbyNestmate=" +
                A.class.isNestmateOf(Nearby.class));

        System.out.println("members=" +
                Arrays.stream(NestAttributesDemo.class.getNestMembers())
                        .map(Class::getName)
                        .sorted()
                        .collect(Collectors.joining(",")));

        System.out.println("nearbyHost=" +
                Nearby.class.getNestHost().getSimpleName());
    }
}

class Nearby { }
```

**Run with JDK 11+**:

```bash
javac --release 11 NestAttributesDemo.java
java NestAttributesDemo
```

**Verified stdout from compiling with `--release 11` and running:**

```text
crossPrivate=A,HOST,B
host=NestAttributesDemo
hostOfHost=NestAttributesDemo
siblingNestmates=true
nearbyNestmate=false
members=NestAttributesDemo,NestAttributesDemo$A,NestAttributesDemo$B
nearbyHost=Nearby
```

### Explanation

- `readA()` is a private method on the host that calls `A.hidden()`, a private method on a member. `A.readB()` calls a private method on **sibling** `B`. `A.readHost()` accesses a private field of the host. All three directions are valid because they share a nest and Java source permits it.
- `A.class.getNestHost()` returns `NestAttributesDemo.class` because `A` records `NestHost` pointing to the host.
- The host is its own nest host: `getNestHost()` on `NestAttributesDemo.class` returns that same class.
- `A.class.isNestmateOf(B.class)` is `true` because the two classes share a valid host.
- `Nearby` is in the same **unnamed package** in the example, yet is **not** listed in `NestMembers` and does not declare `NestHost`. It is its own singleton nest; `A.class.isNestmateOf(Nearby.class)` is `false`.
- `getNestMembers()` contains the host and the two members; the example **sorts by name** so stdout is stable. The Javadoc does not guarantee the order of elements after the host.
- Do not use `getNestMembers().length == 3` as a universal validation check across all nested programs; the number of classes in a nest can include various local/anonymous/interface types depending on source/bytecode.

## 8. Viewing `NestHost` and `NestMembers` directly with `javap -v`

After `javac --release 11 NestAttributesDemo.java`, in the directory containing the `.class` files:

```bash
javap -v NestAttributesDemo
javap -v 'NestAttributesDemo$A'
javap -v 'NestAttributesDemo$B'
javap -p NestAttributesDemo
```

With PowerShell, also use single-quoted strings so the `$` in the binary name is not interpreted as a variable:

```powershell
javap -v NestAttributesDemo
javap -v 'NestAttributesDemo$A'
javap -v 'NestAttributesDemo$B'
javap -p NestAttributesDemo
```

Important excerpts from the verified output:

```text
# javap -v NestAttributesDemo
major version: 55
...
NestMembers:
  NestAttributesDemo$B
  NestAttributesDemo$A

# javap -v 'NestAttributesDemo$A'
major version: 55
...
NestHost: class NestAttributesDemo
```

The position and display order of `NestMembers` depend on compiler version and internal order, **not a mandatory JVMS ordering**. There is no requirement for a bytecode inspector to print A before B. To test set membership, compare names as a set or sort explicitly.

### Verifying direct access direction

In `javap -c -p NestAttributesDemo`, the `readA()` method can display a direct call like:

```text
invokestatic  #... // Method NestAttributesDemo$A.hidden:()Ljava/lang/String;
```

In class `NestAttributesDemo$A`, code reading `SECRET` and calling `B.hidden()` has the corresponding symbolic references. `javac --release 11` **does not need to generate synthetic accessors just to cross `private` across the nest** in this case.

To view methods and modifiers (including compiler-generated ones):

```bash
javap -p NestAttributesDemo
javap -p 'NestAttributesDemo$A'
```

**Do not use the absence of all `ACC_SYNTHETIC` methods to conclude a build is broken or valid:** the compiler can still generate synthetic members for **other purposes**. What this example demonstrates is that direct private nestmate access can occur **without synthetic accessors like `access$000` for this access itself**.

### Note when filtering logs

`javap -v` can display the names `NestHost`/`NestMembers` both in the **constant pool** and in the **attribute section**. Do not treat a literal line `Utf8 NestHost` in the constant pool as proof that the attribute is attached in the right place; check the actual attributes section too.

## 9. Reading `major_version`: how does Java 11 differ from Java 8?

| Java target | Major version | Can compiler emit nest attributes? | Common cross-class private mechanism |
| --- | --- | --- | --- |
| `--release 8` | **52** | **No `NestHost/NestMembers`** | Synthetic accessors in some nested patterns |
| `--release 10` | **54** | Does not yet have the two new attributes | Synthetic accessors when needed |
| `--release 11` | **55** | **Yes** | JVM understands nestmates and grants direct private access |
| Current JDK with newer targets | Greater than 55 | Nest mechanism remains in effect | Modern compilers/runtimes use nest metadata as needed |

**This is not advice to continue targeting Java 8:** it is merely a historical comparison to understand why `NestHost/NestMembers` metadata exists in modern class files and why bytecode from the same source can differ across build targets.

Small Java 8 example, purely for inspection:

```java
public final class LegacyAccessDemo {
    private static String secret = "HOST";

    static class Inner {
        static String read() {
            return secret;
        }
    }

    public static void main(String[] args) {
        System.out.println(Inner.read());
    }
}
```

Compile separately into a `legacy` directory to avoid mixing class files:

```bash
javac --release 8 -d legacy LegacyAccessDemo.java
javap -p -classpath legacy LegacyAccessDemo
javap -v -classpath legacy LegacyAccessDemo
```

On the tested compiler, `javap -p` showed:

```text
public final class LegacyAccessDemo {
  private static java.lang.String secret;
  public LegacyAccessDemo();
  public static void main(java.lang.String[]);
  static java.lang.String access$000();
  static {};
}
```

And `javap -v` had:

```text
major version: 52
```

There is no `NestMembers` because target 8 cannot carry attributes defined starting at version 55. The compiler generated `access$000()` as an intermediary to read the host's private field. Java 11 makes the corresponding access direct at the VM level via the new metadata.

**Do not arbitrarily mix compile outputs from two targets**: some class files carry nest attributes while others do not, even with the same package and host name. If compatibility with a Java 8 runtime is required, you must use a Java 8-compatible build target and accept the corresponding code generation mechanism. A `class` with major 55 **cannot run on a JVM supporting at most major 52**.

## 10. `InnerClasses`, `EnclosingMethod`, and Nest attributes are not the same thing

Before Java 11, class files already had `InnerClasses` and `EnclosingMethod`. Yet these are **not proof that a class is granted private nestmate access** under the new JVMS.

| Attribute / API | Meaning | Used to authorize `private` nest access? |
| --- | --- | --- |
| `InnerClasses` | Information about nested/member class declarations, outer/inner names/access flags | **Not directly** |
| `EnclosingMethod` | Information about lexical enclosing method/constructor of local/anonymous classes | **No** |
| `NestHost` | Member specifies its nest host | **Yes, combined with host authorization** |
| `NestMembers` | Host publishes authorized members | **Yes, combined with member declaration** |
| `Class.getDeclaringClass()` | Member class declaration link via reflection | **Not synonymous with nest host** |
| `Class.getEnclosingClass()/getEnclosingMethod()` | Lexical enclosing context link | **Not synonymous with nest authorization** |
| `Class.getNestHost()/getNestMembers()/isNestmateOf()` | Observes the runtime nest determined by JVMS/API | Suitable for checking nests, subject to loading/validation |

**Important point:** a local or anonymous class can **reside in a nest** even if it is not listed by `getDeclaredClasses()` on the outer class. Conversely, a name containing `$`, a superclass relationship, or being in the same package does not automatically create membership.

### Java 11 example: member, local, and anonymous

Save **`NestLocalDemo.java`**:

```java
import java.util.Arrays;
import java.util.stream.Collectors;

public class NestLocalDemo {
    private static int hidden = 7;

    interface Named {
        int read();
    }

    static class Member {
        static int read() {
            return hidden;
        }
    }

    public static void main(String[] args) {
        class Local implements Named {
            public int read() {
                return hidden;
            }
        }

        Named anonymous = new Named() {
            public int read() {
                return hidden;
            }
        };

        System.out.println("local=" + new Local().read());
        System.out.println("anonymous=" + anonymous.read());

        System.out.println("declared=" +
                Arrays.stream(NestLocalDemo.class.getDeclaredClasses())
                        .map(Class::getName)
                        .sorted()
                        .collect(Collectors.joining(",")));

        System.out.println("nestMembers=" +
                Arrays.stream(NestLocalDemo.class.getNestMembers())
                        .map(Class::getName)
                        .sorted()
                        .collect(Collectors.joining(",")));
    }
}
```

Compile and run:

```bash
javac --release 11 NestLocalDemo.java
java NestLocalDemo
```

**Verified stdout:**

```text
local=7
anonymous=7
declared=NestLocalDemo$Member,NestLocalDemo$Named
nestMembers=NestLocalDemo,NestLocalDemo$1,NestLocalDemo$1Local,NestLocalDemo$Member,NestLocalDemo$Named
```

Explanation:

- `getDeclaredClasses()` only returns **declared member classes/interfaces** per the reflection contract (here `Member` and `Named`); it does not return the local class `Local` or the anonymous class.
- `getNestMembers()` includes the host and the nestmates for which the compiler wrote metadata—here `NestLocalDemo$1` (anonymous) and `NestLocalDemo$1Local` (local).
- Synthetic/numeric names of local/anonymous classes are a compiler detail; do not hardcode them in application logic.
- `javap -v NestLocalDemo` can show both local and anonymous classes in `NestMembers`.
- **Member counts and binary names** may change if you edit source code or if a compiler emits different classes; the core semantics are the nest relationship rather than literal names.

## 11. Reflection API on `java.lang.Class`: three methods since Java 11

### `Class<?> getNestHost()`

Returns the class/interface considered the **host** of the nest containing the receiver. If a class has no `NestHost`, the host is itself; for array classes, primitive types, and `void`, the result is the queried `Class` itself.

```java
Class<?> host = NestAttributesDemo.A.class.getNestHost();
System.out.println(host == NestAttributesDemo.class); // true
```

**Edge case:** per the Java 11 Javadoc, if a linkage error occurs while retrieving the host or the host does not list the receiver as a member, `getNestHost()` may treat the receiver as a **singleton nest** and return `this`. Do not treat that fallback result as "the class file is definitely valid for all private access."

### `Class<?>[] getNestMembers()`

Returns the classes/interfaces in the nest. The **first** element of the array is the nest host, while the order of the remaining elements is **unspecified**; duplicates are permitted by the API. For a standalone class, array, primitive, or `void`, the result may contain only `this`.

```java
Class<?>[] members = NestAttributesDemo.class.getNestMembers();
System.out.println(members[0] == NestAttributesDemo.class); // true
```

The method may throw `LinkageError` if a problem occurs when loading/validating a nest member or host, per the Javadoc. When using it in inspection tools, catch/report errors clearly rather than swallowing them and claiming metadata is valid.

### `boolean isNestmateOf(Class<?> other)`

Returns `true` when two classes/interfaces belong to the **same nest** and `false` otherwise. In the example:

```java
boolean sameNest = NestAttributesDemo.A.class
        .isNestmateOf(NestAttributesDemo.B.class);
boolean differentNest = NestAttributesDemo.A.class
        .isNestmateOf(Nearby.class);

System.out.println(sameNest);      // true
System.out.println(differentNest); // false
```

Do not interpret `isNestmateOf` as "classes in the same package," "superclass/subclass classes," or "classes sharing `$` in their names." It is based on the identity of the nest host according to the JVM.

### Reflection is not a bytecode parser

`Class.getNestMembers()` does not return `u2` constant-pool indices or raw `attribute_length` values. It returns **runtime Class objects after resolution/validation**. To view the raw format, use `javap -v` or a bytecode/class-file parser that understands the corresponding major version and JVMS.

In newer JDKs, there is a `java.lang.classfile` API (introduced after Java 11) for manipulating class files; **do not put it in a program that must run with `--release 11`**. For the goals of this lesson, `javap -v` and the Java 11 `Class` APIs are sufficient.

## 12. Class-file metadata does not map 1:1 to Java syntax

In source, developers create nested/member/local/anonymous classes according to language rules. In class files, the JVM operates on independent **classes and interfaces** linked together via metadata.

Hence there are several boundaries to know:

- The Java compiler normally picks the outermost enclosing class as the host for related nested/local/anonymous classes, yet **the nest concept belongs to JVM metadata** and cannot be reliably deduced merely by parsing `$` in binary names.
- A host's `NestMembers` can list classes that do not appear in `Class.getDeclaredClasses()` because local/anonymous classes are not member classes in reflection semantics.
- A subclass of `Vault` in another class file **does not automatically become a nestmate** merely due to inheritance. `protected`/`public` accessibility is a separate mechanism.
- A top-level class `Nearby` in the same package **does not automatically join the nest** by sharing a package.
- Editing only `InnerClasses` to claim `Nearby` is a nested class **does not grant private access**; the JVM relies on `NestHost`/`NestMembers` and the run-time package.
- With class-loader transformers or bytecode weaving, host/member metadata must be kept consistent when renaming/moving/repackaging classes. Modifying only `InnerClasses` is no longer sufficient.

**Security:** the fact that one class can read another's `private` members via metadata does not mean all source code in the same module has that permission. Nest membership is one part of JVM access control, while JPMS module boundaries, reflection access, `MethodHandles.Lookup` privileges, and class-loader identity have related rules that cannot be assumed "automatically open."

## 13. Why is bidirectional metadata necessary for safety?

Suppose someone can supply `Attacker.class` bytecode and wants to read `private` members of `Vault.class`. If the JVM only checked `Attacker.NestHost=Vault`, that party could unilaterally declare itself a member.

Java 11 additionally requires the host's consent via `Vault.NestMembers`:

```text
Attacker.class:
  NestHost: Vault

Vault.class:
  NestMembers: [Vault$Reader, Vault$Writer]

Check:
  Is Attacker present in Vault.NestMembers?  NO
  => Cannot prove Attacker belongs to Vault's nest
  => No private nestmate access permission
```

Even if `Attacker` is renamed to `Vault$Attacker`, **the binary name does not grant permission**. If the host does not list it, it is still denied.

If two classes are loaded through **different defining class loaders**, even with the same package string, the **same run-time package** condition is also not satisfied. This is one reason to pay attention to class-loader identity when running plugin architectures, application servers, and instrumentation agents.

### Caution: a host can authorize arbitrary members in the same run-time package

Nest metadata is a **binary contract**. When a system has control over building both host and member class files, it can deliberately organize nests differently from typical source shapes as long as it satisfies the JVMS. Therefore, you should not rely on an assumption that "only classes named `Outer$Inner` can be nestmates."

At the library-protection level, do not trust unverified bytecode artifacts, and do not run an untrusted agent/plugin with permission to replace system class files. Nest verification does not replace code signing, artifact integrity, supply-chain controls, or sandboxing/isolation.

## 14. Diagnosing `IllegalAccessError`/`IncompatibleClassChangeError` after builds

A common scenario with code generation or incremental builds:

1. Compile `Host` together with `Host$Member` on Java 11; the host has `NestMembers`, and the member has `NestHost`.
2. Later deploy an older or different `Host.class` while still using `Host$Member.class` from the new build.
3. The member directly calls a `private` method/field of the host.
4. When the JVM checks permissions, metadata is missing/inconsistent, so the member lacks that access permission and may hit a linkage/access error.

In an intentional test: keeping `BrokenNest$Inner.class` compiled for Java 11 while replacing `BrokenNest.class` with a file of the same name that does not list the nest member. The original produced:

```text
value=42
```

After mixing artifacts, the test threw an error like:

```text
java.lang.IllegalAccessError:
  class BrokenNest$Inner tried to access private field
  BrokenNest.secret
  ... current type is not listed as a nest member
```

This is the result of a **fixture mixing incompatible class files**, not an application design pattern. `IllegalAccessError` inherits from `IncompatibleClassChangeError`; the exact message is implementation-dependent and tests should not depend on the full message string.

### Practical investigation steps

1. Check which class directly caused the error in the stack trace, and which class is the target of the `private` field/method.
2. On the **actual running JAR/build**, extract/inspect `javap -v -classpath your.jar 'package.Host'` and `'package.Host$Inner'`.
3. Check `major version`: whether the class file targets 11 or 8, compiler version, and multi-release JAR variant if applicable.
4. Verify the member has `NestHost` pointing to the host; the host has `NestMembers` listing the exact member; and both are in the same run-time package/defining loader.
5. Check the classpath/module path for duplicate classes/JARs, shaded packages, stale incremental build outputs, or code transformers that do not handle the attributes.
6. Clean-build **all** related modules/JARs with a consistent target; avoid rebuilding only the member while keeping an old host.
7. Re-run unit/integration tests in a class-loader/module environment matching deployment; do not run only a standalone `.java` source file.
8. Do not fix the error by making all fields `public`, disabling access checks, or bypassing module integrity. Those are workarounds that weaken encapsulation and mask the root cause.

**Tooling note:** some older bytecode tools do not understand class-file version 55 or do not preserve `NestHost/NestMembers` when rewriting. Only use bytecode library versions that support the target runtime and preserve/adjust security-relevant metadata completely.

## 15. Guide to inspecting with `javap` in JARs/packages

Useful commands:

```bash
# Class-path containing the exact deployed artifact
javap -v -classpath app.jar 'com.example.Outer'

javap -v -classpath app.jar 'com.example.Outer$Inner'

# View declarations only, including private/synthetic members
javap -p -classpath app.jar 'com.example.Outer'

# View method bytecode
javap -c -p -classpath app.jar 'com.example.Outer$Inner'
```

For classes with **modules** or a runtime image, specify the appropriate module path for `javap`. Do not guess which JAR version is being loaded if multiple class loaders exist: obtain evidence of the class resource path/module/class loader from deployment diagnostics, then inspect that exact binary.

### What to record in a bug report

- JDK/runtime and compiler version; the `javac --release` used.
- `major version` of the host and members.
- `NestMembers` on the host, `NestHost` on the members.
- Binary names and defining class loaders (especially with plugins/containers).
- JPMS module names if module boundaries are involved.
- Full stack trace and the private access being resolved.
- Build/shading/instrumentation steps and where artifacts could have been mixed.
- If binaries were built for Java 8: that is a **different target**—do not expect nest attributes in class-file major 52.

Do not attach unvetted binaries or sensitive data in public bug reports.

## 16. Frequently confused points

| Statement | Correct conclusion |
| --- | --- |
| `NestHost` is the superclass | **False**; it is the nest host, not inheritance |
| `NestMembers` lists all subclasses | **False**; it lists authorized nest members |
| A class with `NestHost` automatically gets `private` access | **False**; the host must list it and runtime package conditions must hold |
| Same package name is enough | **False**; same run-time package (package name + defining loader) and reciprocity are required |
| Every class in a package is a nestmate | **False**; `Nearby` in the same package remains independent |
| `InnerClasses` confirms nest membership | **False**; it is metadata about nesting, not bidirectional permission |
| `EnclosingMethod` can replace `NestHost` | **False** |
| `getDeclaredClasses()` and `getNestMembers()` are the same | **False**; local/anonymous classes can belong to the nest without being declared members |
| A host with `NestMembers` must also have `NestHost` | **False**; the JVMS forbids both attributes on the same class |
| The host must be listed in `NestMembers` | **No**; the host is automatically a member of its own nest |
| `NestMembers` on the host determines reflection array order | **No**; the JVM API only guarantees the host is first, remaining order is undefined |
| Java 8 class files can validly carry `NestHost` | **No**; the attribute is defined starting at major 55 |
| Creating `Outer$Injected.class` in the same package grants private access | **No**; name and package are not enough |
| `getNestHost()` always throws on bad metadata | **Not necessarily**; Java 11 reflection has singleton fallback behavior in some cases |
| Having the word `NestHost` in `javap -v`'s constant pool is enough | **No**; the actual attribute must appear at class level |
| Nestmates permit all reflective access | **No**; reflection and JPMS have separate accessibility rules |
| Java 11 needs no compiler-generated methods at all | **No**; it only eliminates the need for accessors for certain private nest accesses |
| Compiling with `--release 11` runs on a JDK 8 runtime | **No**; major 55 exceeds Java 8's supported level |
| Changing `NestHost` via a binary patch is always accepted | **No**; the JVM checks reciprocity/run-time package and other constraints |
| A member of one nest can host a second nest by recording both attributes | **No**; the same `ClassFile` cannot have both |

## 17. Self-check questions — with answers

**1.** From which class-file major version do `NestHost` and `NestMembers` appear?

**Answer:** **55.0**, Java 11. Both are attributes in `ClassFile.attributes[]`.

**2.** What is the value of `NestHost_attribute.attribute_length` and why?

**Answer:** **2**, because the payload consists only of a single `u2 host_class_index`; the six header bytes are not counted in `attribute_length`.

**3.** If `NestMembers` has 3 entries, what is `attribute_length`?

**Answer:** `2+2×3=8` bytes (consisting of `u2 number_of_classes` and 3 `u2` indices). Total including the attribute header is 14 bytes.

**4.** Class `A` records `NestHost=B`, yet `B.NestMembers` does not contain `A`. Can `A` read `B`'s `private` members thanks to `NestHost`?

**Answer:** No. The JVM requires bidirectional verification and the same run-time package; missing host authorization results in an access/linkage failure.

**5.** A class has `NestMembers` but no `NestHost`. Who is the host?

**Answer:** That class itself. It is the host of the nest containing the authorized members in `NestMembers`.

**6.** A class has neither attribute. Who is it a nestmate with?

**Answer:** It is a singleton nest of itself (with no other nestmate classes automatically). The JVM still considers that class to have itself as its nest host.

**7.** Must `getNestMembers()` return members in the order recorded in the attribute?

**Answer:** No. The Javadoc guarantees element 0 is the host; other elements have an unspecified order and duplicates are allowed.

**8.** Does `getDeclaredClasses()` list anonymous/local classes in the nest?

**Answer:** Not in the sense of declared member classes. The `NestLocalDemo` example shows `getNestMembers()` includes anonymous/local classes, whereas `getDeclaredClasses()` does not.

**9.** What command can be used to view `NestHost`?

**Answer:** `javap -v 'NestAttributesDemo$A'` (or the fully qualified binary name). In PowerShell/POSIX shells, quote the name to avoid `$` expansion.

**10.** Why might `Class.getNestHost()` on a member return itself even though the class file declares a different host?

**Answer:** Per the Java 11 API, under certain linkage errors or when the host does not recognize membership, reflection treats the class as a singleton nest and returns `this`; this is not proof that the original metadata was valid.

**11.** When does Java 11 allow `A` to read `B.privateMethod()` even without a subclass relationship?

**Answer:** When `A` and `B` actually belong to the same JVM-recognized nest and the relevant Java source/runtime rules permit it. This relationship does not require inheritance.

**12.** `Nearby` is in the same package as `NestAttributesDemo`, yet `isNestmateOf` is `false` — why?

**Answer:** Same package is only a necessary condition for membership; `Nearby` does not have a valid `NestHost` pointing to the host and is not authorized by the host.

**13.** Are two classes with the same package name but different defining class loaders considered to be in the same run-time package?

**Answer:** No. A run-time package is determined by **package name and defining loader**.

**14.** How do `InnerClasses` and `NestMembers` differ?

**Answer:** `InnerClasses` describes declaration/nesting relationships; `NestMembers` is the list of authorized nest members used by the JVM for private access control, together with `NestHost`.

**15.** Why might `javac --release 8` generate `access$000` for a nested class?

**Answer:** Class-file 52 lacks nest attributes; the older target compiler had to generate synthetic accessors in certain cases to cross private access between two class files.

**16.** What does an `IllegalAccessError` saying "not listed as a nest member" after deployment suggest?

**Answer:** Host/member class files were built/shaded/packaged out of sync, or the class loader/runtime package changed. Inspect both `NestHost/NestMembers` ends on the actual runtime artifacts and clean-rebuild.

**17.** Is a class file containing both `NestHost` and `NestMembers` valid?

**Answer:** No. JVMS §4.7.29 forbids both existing together in a single `ClassFile`.

**18.** Can you change `private` members to `public` to dodge all metadata errors?

**Answer:** That breaks encapsulation and is not a recommended fix. Proper class-file metadata must be preserved and builds/repackaging must be done consistently.

**19.** Why does the `NestMembers` attribute not need to list the host, while `Class.getNestMembers()` returns the host too?

**Answer:** The attribute provides the list of **other members authorized by the host**, whereas the API reflects the **entire nest**, of which the host is implicitly a member.

**20.** If the compiler generates a local class `Host$1Local` and an anonymous class `Host$1`, can those classes appear in `NestMembers`?

**Answer:** Yes. The verified Java 11 example demonstrated both; do not restrict membership to names containing `$Inner` declared directly in the class body.

## 18. Official and still-valid documentation

- [JEP 181 — Nest-Based Access Control](https://openjdk.org/jeps/181): goals, JVM/class-file changes, and the nest-based private access model introduced in Java 11.
- [Java SE 11 JVMS §4.1 — ClassFile Structure](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.1): header format, constant pool, class-level attributes, and major 55.
- [Java SE 11 JVMS §4.7.28 — NestHost](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.28): binary format, `attribute_length=2`, `host_class_index`.
- [Java SE 11 JVMS §4.7.29 — NestMembers](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.29): member list, `attribute_length=2+2*n`, at-most-one rule, and incompatibility with `NestHost` on the same class.
- [Java SE 11 JVMS §5.4.4 — Access Control](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.4): nestmate test, run-time package validation, host authorization condition, and access/linkage errors.
- [Oracle Java SE 11 — `java.lang.Class`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html): `getNestHost()`, `getNestMembers()`, `isNestmateOf()` (available since Java 11), reflection characteristics, and error handling.
- [Java SE 26 JVMS §4.7.28–29](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html): nest attributes remain part of the current class-file specification; not deprecated APIs.
- [Java SE 26 JVMS §5.4.4](https://docs.oracle.com/javase/26/docs/specs/jvms/jvms-5.html#jvms-5.4.4): nestmate access rules continue to apply.
- [Oracle Java SE 11 — `javap`](https://docs.oracle.com/en/java/javase/11/tools/javap.html): use `-v` to view class-file attributes, `-p` to view private members, and `-c` to view bytecode.

**Remember:** `NestHost` answers **"whose nest do I belong to?"**; `NestMembers` answers **"which classes/interfaces does the host recognize as members?"**. The JVM grants `private` nestmate access only when **both sides are consistent and in the same run-time package**. To verify in practice, compile Java 11 with `javac --release 11`, use `javap -v` to inspect the two attributes and the Java 11 reflection APIs; do not equate a nest with inheritance, packages, or `InnerClasses`.