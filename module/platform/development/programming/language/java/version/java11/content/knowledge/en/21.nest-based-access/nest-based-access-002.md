# Private access between classes in the same nest (Java 11)

**Nest-based access control** is a change in the **Java Virtual Machine (JVM)** introduced in **Java 11** via **JEP 181**. A top-level class and the classes/interfaces nested inside it are typically compiled into separate `.class` files, yet remain parts of the **same source-code unit**. Java 11 enables the JVM to recognize that they belong to the **same nest** and allows those classes to directly access each other's `private` members.

Valid example:

```java
public class Vault {
    private String code = "secret";

    static class Reader {
        String read(Vault vault) {
            return vault.code; // Valid: Reader belongs to the same nest as Vault.
        }
    }
}
```

This is only an **illustrative code snippet**, without a `main` method. This access syntax **was already valid at the Java language level before Java 11**. What is new in Java 11 is **how the JVM enforces access control**: the compiler can emit bytecode that directly accesses the `private` member, rather than adding a `synthetic` method with broader visibility as a bridge.

**Important to remember:** *private between nestmates* is **not** *private between all classes in the same package*, and it is **not** a mechanism to bypass Java module security. Another top-level class, even if located in the same `.java` file or the same package, does not automatically belong to this nest.

This lesson belongs to the **Nest-based access** group in Java 11. The concepts, class-file attributes, reflection methods, and JVM rules here remain relevant in modern JDKs. When practicing, you should use a vendor-supported JDK and compile with `javac --release 11` for Java 11 compatibility, rather than relying on an older runtime that no longer receives security updates.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the concepts of **nest host**, **nest member**, and **nestmate**.
2. Distinguish `private` rules in **Java source code** from access-checking rules in **JVM bytecode**.
3. Write examples where an outer class, static nested classes, non-static inner classes, and nested types access each other's `private` members.
4. Understand why **Java 8 typically used synthetic accessors**, whereas compilers targeting Java 11 can use **direct access**.
5. Read the `NestHost` and `NestMembers` class-file attributes using `javap -v`.
6. Use `Class.getNestHost()`, `Class.getNestMembers()`, and `Class.isNestmateOf(...)` to inspect nest structure.
7. Understand cases that are **not in the same nest**: two top-level classes in the same file/package, inheritance, or custom class names containing `$`.
8. Understand constraints related to **runtime packages**, class loaders, modules, reflection, and `MethodHandles.Lookup`.
9. Diagnose errors when mixing old/new bytecode or inconsistent build/class-loader configurations.
10. Verify Java 11 programs, bytecode, and reflection with tests that produce clear stdout.

## 2. What is a nest?

A **nest** is a group of classes/interfaces that the JVM allows to share **`private`** access. In the standard Java compilation model, a top-level class is the **nest host**, while classes/interfaces declared directly or indirectly nested inside it are **nest members**.

Example:

```text
Source: Store.java
   |
   +-- public class Store              (nest host)
       |
       +-- static class Reader         (nest member)
       +-- static class Writer         (nest member)
       +-- class Inner                 (nest member)
       +-- interface Validator         (nest member)

Java 11 compiler can generate:
   Store.class
   Store$Reader.class
   Store$Writer.class
   Store$Inner.class
   Store$Validator.class
```

These class files are **separate JVM classes**, yet the JVM knows they belong to the same nest when metadata is valid. Therefore, `Store$Reader` can access `private` fields of `Store` and of `Store$Writer` where Java source syntax permits.

### Three concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Nest host** | The class/interface representing the nest | `Store` |
| **Nest member** | A class/interface that records its host | `Store$Reader` |
| **Nestmates** | Two classes/interfaces that have the **same nest host** | `Store$Reader` and `Store$Writer` |

An ordinary class that does not participate in a multi-member nest still **belongs to a nest consisting of itself**. Thus every class has a nest host, even a top-level class with no nested classes.

**Not an inheritance relationship.** Being nestmates does not require `extends` or `implements` between them. Conversely, a subclass does not automatically gain permission to read a superclass's `private` members just by inheriting from it. A nest is an **internal access relationship** among types compiled together in a valid structure.

### Why are nests needed if Java already allowed nested classes to read private members?

Java source already allowed nested parts of a declaration to access appropriate `private` members. However, before Java 11, the JVM typically enforced `private` per **class declaring the member**, while each nested class was a separate `.class` file. The compiler had to add an intermediate access mechanism to preserve Java source semantics.

JEP 181 brings the JVM closer to the model Java developers have long understood: **members of the same nest are treated as a single unit for private access**. Changes occur primarily in the **class file format**, **linker/access checks**, and **compiler output**, without adding a new Java keyword.

## 3. Before and after Java 11: synthetic accessors and direct access

Suppose:

```java
public class Box {
    private int number = 17;

    static class Reader {
        int read(Box box) {
            return box.number;
        }
    }
}
```

This is a **valid source fragment**, without `main`.

### When compiling for Java 8

The compiler must preserve `private` visibility in Java source, yet the JVM under the older model had no nestmate metadata. It typically generated a helper method of the form:

```java
// Illustrates the meaning of compiler-generated bytecode, NOT
// source code you should write yourself.
static int access$000(Box box) {
    return box.number;
}
```

The actual name and sequence number `access$...` are decided by the compiler. This **synthetic accessor** method has permission to access `private` because it resides in the very class that owns the member. Instead of accessing the field directly, `Reader` calls that accessor.

This was a historical workaround to maintain Java language compatibility, with drawbacks:

- Adds extra members to the class file.
- The accessor typically has **package-private access in bytecode**, broadening the access surface within the runtime package compared to the `private` intent in source.
- Adds intermediate methods and metadata for the compiler/runtime to manage.
- When analyzing stack traces/bytecode, methods appear that do not exist in source.

**Not all synthetic methods are historical nest accessors.** The Java compiler also uses synthetic members for other features. Java 11 only **eliminates the accessors needed for private access between nestmates**, rather than removing all members marked `ACC_SYNTHETIC`.

### When compiling for Java 11

The compiler can write nest metadata into the `.class` files, letting the JVM understand that `Box` and `Box$Reader` are nestmates. The bytecode of `Reader.read` is permitted to access `Box.number` directly; **there is no need to generate `access$000` just to read that field**.

```text
Java source
     |
     +---- javac --release 8 ----> class file version 52.0
     |                           + synthetic accessors (when needed)
     |
     +---- javac --release 11 ---> class file version 55.0
                                 + NestMembers/NestHost
                                 + direct private access
```

Note: `--release 8` is used here for **historical bytecode comparison**, **not as a recommendation to run Java 8 in production**. Use a supported JDK for compiling and analyzing. For code that needs `Class.getNestHost()` or `isNestmateOf()`, you must compile at Java **11 or higher** because those APIs do not exist in Java 8.

## 4. Example 1 — outer class, two static nested classes, and an inner class reading each other's private members

This is a standalone program demonstrating **inside-out access**, **between two sibling nested classes**, **outside-in to a nested class**, and **inside a non-static inner class**.

Create the file **`NestmateAccessDemo.java`**:

```java
import java.util.Arrays;
import java.util.stream.Collectors;

public final class NestmateAccessDemo {
    private final String ownerSecret = "owner-secret";
    private final int value = 11;

    private String ownerMethod() {
        return "private-method";
    }

    static final class Reader {
        private final String readerSecret = "reader-secret";

        private String readOwner(NestmateAccessDemo owner) {
            return owner.ownerSecret + " / " + owner.ownerMethod();
        }

        private String readWriter(Writer writer) {
            return writer.writerSecret;
        }
    }

    static final class Writer {
        private final String writerSecret = "writer-secret";

        private String readReader(Reader reader) {
            return reader.readerSecret;
        }
    }

    private final class Inner {
        private int sumWithOne() {
            return value + 1;
        }
    }

    public static void main(String[] args) {
        NestmateAccessDemo owner = new NestmateAccessDemo();
        Reader reader = new Reader();
        Writer writer = new Writer();

        System.out.println("Reader -> outer: " + reader.readOwner(owner));
        System.out.println("Reader -> writer: " + reader.readWriter(writer));
        System.out.println("Writer -> reader: " + writer.readReader(reader));
        System.out.println("Outer -> reader: " + reader.readerSecret);
        System.out.println("Inner -> outer: " + owner.new Inner().sumWithOne());

        System.out.println("Reader host: " +
                Reader.class.getNestHost().getSimpleName());
        System.out.println("Reader/Writer nestmates: " +
                Reader.class.isNestmateOf(Writer.class));
        System.out.println("Reader/OtherTopLevel nestmates: " +
                Reader.class.isNestmateOf(OtherTopLevel.class));
        System.out.println("OtherTopLevel host: " +
                OtherTopLevel.class.getNestHost().getSimpleName());

        String members = Arrays.stream(
                        NestmateAccessDemo.class.getNestMembers())
                .map(Class::getSimpleName)
                .sorted()
                .collect(Collectors.joining(", "));
        System.out.println("Nest members: " + members);
    }
}

final class OtherTopLevel {
}
```

### Compile and run

Use a currently supported JDK whose compiler supports `--release 11`:

```sh
javac --release 11 -encoding UTF-8 NestmateAccessDemo.java
java NestmateAccessDemo
```

**Exact stdout:**

```text
Reader -> outer: owner-secret / private-method
Reader -> writer: writer-secret
Writer -> reader: reader-secret
Outer -> reader: reader-secret
Inner -> outer: 12
Reader host: NestmateAccessDemo
Reader/Writer nestmates: true
Reader/OtherTopLevel nestmates: false
OtherTopLevel host: OtherTopLevel
Nest members: Inner, NestmateAccessDemo, Reader, Writer
```

### Explanation of the accesses that occurred

**Line 1 — Reader → Outer:** `Reader.readOwner` reads `owner.ownerSecret` and calls `owner.ownerMethod()`, both `private` in `NestmateAccessDemo`. Because `Reader` is nested inside the host, Java source accepts it and the Java 11 JVM can allow direct access.

**Line 2 — Reader → Writer:** `Reader.readWriter` reads `writer.writerSecret`, even though this field is `private` and declared in a **sibling nested class**, not in Outer. The two classes have the **same nest host**.

**Line 3 — Writer → Reader:** access is bidirectional within the bounds of valid source declarations: `Writer` also reads `Reader.readerSecret`. This does not require the two classes to inherit from one another.

**Line 4 — Outer → Reader:** the outer class `NestmateAccessDemo` reads a `private` field of `Reader`. There is no need to add a getter just to communicate between parts of the same nested construct.

**Line 5 — Inner → Outer:** `Inner` is a **non-static inner class** with an enclosing `NestmateAccessDemo` instance. It reads `value` and returns `12`. Private access between nestmates is **different** from an inner class holding a reference to an outer instance; these are two related mechanisms, not synonyms.

**Lines 6–7 — runtime metadata:** `Reader.class.getNestHost()` returns the host; `Reader.class.isNestmateOf(Writer.class)` is `true` because they share a host.

**Lines 8–9 — another top-level class:** `OtherTopLevel` is placed in the **same `.java` file** yet is not declared *inside* `NestmateAccessDemo`, so it is an **independent nest**. `isNestmateOf` returns `false`.

**Line 10 — member listing:** we **sort** by `getSimpleName()` for a stable result. The order of nest members after the host is unspecified by the `Class.getNestMembers()` specification, so **do not rely on the returned array order** when writing tests.

### How do static nested and non-static inner differ?

| Property | `static class Reader` | `class Inner` |
| --- | --- | --- |
| Has an enclosing outer instance in Java's structure? | Not automatically | Yes |
| Can be instantiated directly without an outer object? | Yes | Usually requires an outer instance |
| Can be a nestmate with outer? | Yes | Yes |
| Can access outer's `private static` members? | Yes, per Java source rules | Yes |
| Can access outer's `private instance` members? | Yes if it has **an outer object to reference** | Can reference the enclosing outer instance |
| Is a subclass of outer? | No | No |

**Nest membership does not automatically create an outer object.** A static nested class that wants to read a `private instance` member of outer still needs a reference to that object, such as the `owner` parameter in the program above.

### Private constructors are also covered by nest access

JVM nestmate access covers not only fields and methods, but also **private constructors**. Example source fragment placed inside a host class:

```java
static final class Token {
    private final int value;

    private Token(int value) {
        this.value = value;
    }
}

static final class TokenFactory {
    static Token create() {
        return new Token(7); // Valid within the same nest.
    }
}
```

This is a **code snippet nested inside an outer class**, not a standalone `main` program. It does not make the `private` constructor public to an external top-level class.

## 5. Three new nest reflection methods since Java 11

The `java.lang.Class` API has three core methods:

| API | Result | When to use |
| --- | --- | --- |
| `getNestHost()` | `Class<?>` representing the nest's host | Identify which nest a class belongs to |
| `getNestMembers()` | `Class<?>[]` containing the host and members | Inspect nest metadata, test structure |
| `isNestmateOf(Class<?> other)` | `boolean` | Check whether two classes share the same nest host |

All three have existed since **Java 11**. Do not look for them in the Java 8 class library and do not use them with source target `--release 8`.

### `getNestHost()`

`Reader.class.getNestHost()` in the program above returns `NestmateAccessDemo.class`. `OtherTopLevel.class.getNestHost()` returns **`OtherTopLevel.class` itself** because it is a single-member nest.

For classes not participating in a multi-member nest, **the host is the class itself**. Types representing primitives, arrays, and `void` are also reflected as single-member nests per the Java 11 specification.

### `isNestmateOf`

Two `Class` objects are nestmates if they share the same nest host. A class is a nestmate **with itself**. However:

- Same package is **not enough**.
- Same class loader is **not enough**.
- Same module is **not enough**.
- Two classes sharing an interface or superclass is **not enough**.
- Having the same prefix before `$` in the filename is **not enough**.

### `getNestMembers()` and ordering

Java 11's `getNestMembers()` returns the host as the first element, then lists other members **in an unspecified order**. The documentation also permits duplicate entries in the result under specification conditions; therefore, production code must not use fixed indices assuming `Reader` is element 1 and `Writer` is element 2.

When comparing in unit tests, convert to a set of class identifiers or sort before checking. You should not treat the order emitted by a specific JDK as a stable contract across versions/compilers.

### Do not use metadata as an authorization mechanism

The calls above **only observe** existing nest relationships. There is no standard Java API like `joinNest(...)` for an arbitrary class. You cannot call `getNestHost()` and somehow "register" an unrelated class to read another class's private members.

## 6. Example 2 — how do Java 8 and Java 11 bytecode differ?

To directly observe the effect of JEP 181, use a source file that **does not use APIs introduced only in Java 11**. That way it can be compiled twice with `--release 8` and `--release 11` using the same JDK supporting both targets.

Create the file **`NestBytecodeProbe.java`**:

```java
public final class NestBytecodeProbe {
    private final int secret = 41;

    private int privateMethod() {
        return secret + 1;
    }

    static final class Accessor {
        int read(NestBytecodeProbe owner) {
            return owner.secret + owner.privateMethod();
        }
    }

    public static void main(String[] args) {
        System.out.println("Private field + method: " +
                new Accessor().read(new NestBytecodeProbe()));
    }
}
```

Compile at Java 11 level:

```sh
javac --release 11 -encoding UTF-8 NestBytecodeProbe.java
java NestBytecodeProbe
```

**Stdout:**

```text
Private field + method: 83
```

Why 83? `secret = 41` and `privateMethod() = 42`, so `41 + 42 = 83`.

### Comparing class files with `javap`

Run in the directory containing the source file and Java tools. On shells supporting `mkdir`:

```sh
mkdir -p bytecode8 bytecode11
javac --release 8 -d bytecode8 NestBytecodeProbe.java
javac --release 11 -d bytecode11 NestBytecodeProbe.java

javap -p -classpath bytecode8 NestBytecodeProbe
javap -p -classpath bytecode11 NestBytecodeProbe

javap -v -classpath bytecode11 NestBytecodeProbe
javap -v -classpath bytecode11 'NestBytecodeProbe$Accessor'

javap -c -p -classpath bytecode8 'NestBytecodeProbe$Accessor'
javap -c -p -classpath bytecode11 'NestBytecodeProbe$Accessor'
```

The `'...'` around class names with `$` prevents the shell from interpreting `$Accessor` as a variable. On Windows, PowerShell also accepts single-quoted strings for the class name argument; the `mkdir -p` command may need to be replaced with `New-Item -ItemType Directory -Force ...`. Some modern JDKs warn that `--release 8` is old/obsolete; this is solely an exercise to analyze class-file differences.

**Points verifiable from the output, independent of accessor numbering:**

| Check | When targeting Java 8 | When targeting Java 11 |
| --- | --- | --- |
| Class file version | `52.0` | `55.0` |
| Synthetic accessor for private access from nested class | May see `access$...` | No such accessor needed |
| `NestMembers` in host | Absent | Present |
| `NestHost` in `Accessor.class` | Absent | Present |
| Private access bytecode | May call bridge method | Can access member directly |
| Program output | `83` | `83` |

The numbering `access$000`, `access$100`, method ordering, constant pool indices, and `javap` formatting may differ across compilers. **Do not write tests that rely on a fixed accessor identifier number.**

**Bytecode experiment:** the two targets produce the **same program output**, yet different class files. When targeting 11, the host records `NestMembers` and the nested class records `NestHost`, so no bridge is needed to perform the private access in the example.

### Do not depend on a Java 8 runtime in production

The `--release 8` comparison aims to explain **why JEP 181 exists**, not to defend an older compilation target or recommend running an unsupported runtime. New projects should use a maintained JDK and choose `--release` according to the product's actual compatibility contract.

## 7. Two new class-file attributes: `NestHost` and `NestMembers`

JEP 181 updates the JVM class file format. In Java 11 (class-file version `55.0`), nest metadata is primarily represented via:

| Attribute | Where it typically appears | Meaning |
| --- | --- | --- |
| **`NestMembers`** | On the **nest host** | The host lists the names of classes/interfaces belonging to the nest |
| **`NestHost`** | On a **nest member** | The member declares its nest host |

Example from `NestBytecodeProbe`:

```text
NestBytecodeProbe.class
    NestMembers:
        NestBytecodeProbe$Accessor

NestBytecodeProbe$Accessor.class
    NestHost: class NestBytecodeProbe
```

This **illustrates what information to look for in `javap -v`**, not a guarantee of an identical byte-for-byte dump across different JDKs. Class files also contain other attributes such as `InnerClasses` and, for local/anonymous classes, `EnclosingMethod`; **they do not replace `NestHost`/`NestMembers` when the JVM needs to determine nest-based private access**.

### Bidirectional confirmation is required

It is not enough for a class to unilaterally claim that its host is some well-known class:

1. The member declares its host via `NestHost`.
2. The host lists the member via `NestMembers`.
3. The JVM verifies the appropriate relationship, including the **same runtime package** constraint.
4. If the relationship is valid, the two classes can participate together in private access checks.

A bytecode generator cannot seize permission to read a library's private members simply by creating a class with a similar name or writing an arbitrary `NestHost`. Nest membership is verified by the JVM; it is not a "friends list" unilaterally declared by an untrusted class.

### What roles do packages and class loaders play?

A **runtime package** is not merely the string `package com.example`. In the JVM model, classes loaded by different class loaders can belong to different identities/runtime packages, even if their source package names are identical. Nest members must satisfy the JVM's package/runtime constraints; a plugin loaded by an independent loader is not allowed to join an application class's nest by name alone.

With modules, module/class-loader and package-ownership constraints still apply. Nests are not a backdoor past module encapsulation.

### What if nest metadata is wrong or inconsistent?

For example, the host does not list the member, the member points to the wrong host, a class file is missing, or there is a loader conflict. Depending on resolution timing and the **JDK version**, you may see `IllegalAccessError` or another linkage/validation error; `getNestMembers()` has also seen checking behavior evolve across JDK releases.

**Do not depend on a single exception type to design business flows.** Java 15 adjusted how the JVM handles broken nest metadata to be more consistent: a class with an invalid nest relationship may be treated as **self-hosted** while private access remains denied. When encountering errors, inspect the build/class loader/class files rather than weakening `private`.

## 8. Local classes and anonymous classes can also be nestmates

A nest does not consist solely of named `static class` and `inner class` declarations. The Java 11 compiler can also place **local classes** and **anonymous classes** into the same nest as the enclosing construct.

Create the standalone program **`LocalNestDemo.java`**:

```java
public class LocalNestDemo {
    private final int secret = 7;

    void show() {
        class Local {
            private int doubled() {
                return secret * 2;
            }
        }
        Runnable anonymous = new Runnable() {
            @Override
            public void run() {
                System.out.println("Anonymous reads: " + secret);
            }
        };
        System.out.println("Local reads: " + new Local().doubled());
        System.out.println("Local nest host: " +
                Local.class.getNestHost().getSimpleName());
        System.out.println("Anonymous nestmate: " +
                anonymous.getClass().isNestmateOf(LocalNestDemo.class));
        anonymous.run();
    }

    public static void main(String[] args) {
        new LocalNestDemo().show();
    }
}
```

Compile/run:

```sh
javac --release 11 -encoding UTF-8 LocalNestDemo.java
java LocalNestDemo
```

**Exact stdout:**

```text
Local reads: 14
Local nest host: LocalNestDemo
Anonymous nestmate: true
Anonymous reads: 7
```

**Explanation:** the local class `Local` and the anonymous class created in `show()` access the host's `private secret` field. Both classes can have metadata linking them to the nest host `LocalNestDemo`. Sequence numbers in generated filenames like `$1` or `$2` are **not** a stable API; do not rely on them to locate classes or grant permissions.

**Note on lambdas:** lambda expressions are typically implemented via other mechanisms (such as `invokedynamic` and a runtime-generated implementation). Do not assume that every lambda always produces a class file with a fixed name and `NestHost` like local/anonymous classes. If analyzing lambdas, check the actual tools/JDK and do not rely on generated implementation names.

## 9. Example 3 — reflection checks access inside and outside the nest

Nest-based access also interacts with **core reflection**. Java 11 allows private access to be evaluated according to the nest relationship between the **caller** and the class owning the member; a caller in the same nest can reflectively access a private member without manually forcing access open. However, a caller **outside the nest** is not permitted merely because it is in the same source file.

Create the file **`ReflectionNestDemo.java`**:

```java
import java.lang.reflect.Field;

public class ReflectionNestDemo {
    private static final class Item {
        private final String secret = "visible-to-nest";
    }

    public static void main(String[] args) throws Exception {
        Item item = new Item();
        Field field = Item.class.getDeclaredField("secret");
        System.out.println("Same-nest reflective read: " + field.get(item));
        System.out.println("Other-top-level reflective read: " +
                Outsider.tryRead(field, item));
        System.out.println("Host: " + Item.class.getNestHost().getSimpleName());
    }
}

final class Outsider {
    static String tryRead(Field field, Object target) throws Exception {
        try {
            return (String) field.get(target);
        } catch (IllegalAccessException expected) {
            return "denied";
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 ReflectionNestDemo.java
java ReflectionNestDemo
```

**Exact stdout:**

```text
Same-nest reflective read: visible-to-nest
Other-top-level reflective read: denied
Host: ReflectionNestDemo
```

Why?

- `ReflectionNestDemo.main` is a caller in the same nest as `Item`. `private` access is granted when `Field.get` checks permissions.
- `Outsider.tryRead` is a **method declared in another top-level class**; that is the actual caller of `Field.get`. Because `Outsider` does not belong to `Item`'s nest, private access is denied by default with `IllegalAccessException`.
- The program **never calls `setAccessible(true)`**. The goal is to demonstrate nestmate private access, not to simulate bypassing encapsulation.

### `setAccessible` and modules are not nest access

Reflection provides mechanisms such as `AccessibleObject.setAccessible(...)` and `trySetAccessible()`. These are **different mechanisms**, subject to access-control rules and module opens. Do not interpret JEP 181 as "automatically letting every class reflectively read every private field":

- A caller that is a valid nestmate can be granted private access under JVM rules.
- A non-nestmate caller is still checked for access.
- Requesting to suppress access checks for another caller depends on module encapsulation, permissions, and related conditions.
- A package may need to be appropriately `opens` for deep reflection from another module; **`exports` is not synonymous with `opens`**.
- Do not add `--add-opens` indiscriminately as a workaround for poorly designed class separation.

For regular code, keep direct `private` access **within proper Java source scope** and use intentional public/package-private APIs for communication outside the nest. Reflection should be reserved for frameworks/tooling when there is a clear reason.

## 10. Same package, same file, or same module is still not enough

These are the cases to distinguish:

| Relationship | Automatically nestmates? | Explanation |
| --- | --- | --- |
| Outer and a static nested class inside it | Usually yes (when compiler emits valid metadata) | Same nested structure |
| Two static nested classes in the same outer | Usually yes | Same nest host |
| Outer and non-static inner class | Usually yes | Same nested structure and valid runtime metadata |
| Local/anonymous class inside outer | Can be, as demonstrated | Compiler places it in the nest |
| Two top-level classes in the same `.java` file | **No** | Separate top-level declarations |
| Two top-level classes in the same package | **No** | Package-level access is not nest-private |
| Subclass in another package | **No** | Inheritance does not grant private access |
| Two classes in the same module | **No** | Module membership does not create a nest |
| A class named `Outer$Fake` | **No** | Class name does not substitute for attributes/validation |
| Classes with same name/package but different loaders | **Not enough** | Runtime identity and access constraints |
| Class with self-declared `NestHost` without host approval | **No** | Requires valid metadata/validation |

### Invalid example in Java source

```java
class Account {
    private int pin = 1234;
}

class Auditor {
    int read(Account account) {
        return account.pin; // COMPILE ERROR: pin has private access.
    }
}
```

This is a **counterexample designed to cause a compile error**, not a complete runnable program. `Account` and `Auditor` are two **top-level classes**; placing them in the same file or the same package still does not make `Auditor` a nestmate. Do not fix it by making `pin` `public` unless there is a genuine requirement to expose the data.

If valid functionality needs to be provided, define an intentional API (for example, a PIN verification method instead of exposing the PIN), following the principle of least privilege. **Nests are not a reason to widen member visibility.**

## 11. Interaction with inheritance, interfaces, and constructors

### `private` is not `protected`

A subclass can use members allowed by `public`/`protected`/package-private rules; it **does not automatically read `private` members** of its superclass. This did not change in Java 11. If a subclass is simultaneously a nestmate due to a valid nesting relationship, the access it has is **because of the nest**, not because of `extends`.

### Nested interfaces and nested types

Java source can declare an interface nested inside a class/interface; the compiler can place them in the same nest, with the private members allowed by the language. In Java 11, interfaces can have `private` methods (since Java 9) to share logic among default/static methods within the interface itself. JVM nest-based access also applies to eligible **classes and interfaces**.

There is no need to write `NestHost`/`NestMembers` in Java source; `javac` generates the class-file metadata.

### Private constructors in a nest

When a factory and target class are nestmates in a valid source structure, the factory can invoke the target's **private constructor**. However, `private` does not automatically permit an external subclass to call that constructor via `super(...)`. Do not confuse nestmate access with inheritance rules.

## 12. MethodHandles.Lookup and private access rights

JEP 181 also affects JVM-level permission checks related to **method handles**. `java.lang.invoke.MethodHandles.Lookup` represents a caller's access rights, and a lookup with sufficient `PRIVATE` capability in the proper context can access a nestmate's private members under current rules.

Common APIs:

| API | Role |
| --- | --- |
| `MethodHandles.lookup()` | Creates a lookup carrying the caller's privileges |
| `lookup.findGetter(...)` | Finds a field getter method handle according to access modes |
| `lookup.findVirtual(...)` | Finds a method handle for an instance method per permitted access |
| `MethodHandles.privateLookupIn(...)` | Requests a private lookup on a target class **when privilege and module conditions allow** |
| `lookup.lookupModes()` | Inspects the lookup's current privileges |

**Do not infer solely from `isNestmateOf(...) == true` that any method handle lookup created at any caller has full `PRIVATE` privileges.** Caller conditions, access modes, module relations, class loaders, and how the lookup is created/transformed still matter.

`privateLookupIn` is also **not** an arbitrary way to fix missing nest metadata or cross module boundaries. With named modules, deep access may require the target package to be opened under proper conditions. Inspect `IllegalAccessException` errors and fix the module/API design rather than automatically opening an entire package containing secrets.

### Do we need to rewrite source to use MethodHandles to "use nests"?

**No.** In regular Java source, the compiler and JVM handle nestmates underneath. Use `MethodHandles` only when an application/framework truly needs dynamic invocation or the performance characteristics of a specialized mechanism. Writing code such as:

```java
return owner.ownerSecret;
```

inside a permitted nested class is clearer than a chain of reflective lookups just to access the same field.

## 13. Bytecode compatibility and JDK upgrades

A practical issue when upgrading Java is that **changing source code alone is not enough**. Builds may use multiple compiler targets and distribute class files to different runtimes.

### Basic compatibility rules

- Class files targeting **Java 11** use format version **55.0** and can contain `NestHost`/`NestMembers`; they require a **Java 11 or later** JVM to load.
- Class files targeting **Java 8** use version **52.0**; when `javac` needed to overcome private restrictions under older bytecode, it could emit synthetic accessors.
- **Running a version 52.0 file on a new JDK does not automatically upgrade it to version 55.0**, nor does it add nest metadata.
- If you must support JVMs older than Java 11, do not compile production artifacts into Java 11 class files. Instead, choose a compatible target according to your **platform support policy**.
- Do not arbitrarily copy a new class file while keeping an old class file from the same nested construct: nest metadata can become out of sync.

### Risk of partial builds

For example, if you recompile `Outer$Inner.class` targeting Java 11 while keeping an old `Outer.class` without `NestMembers`. The new bytecode may attempt to access `Outer.privateField` directly while the JVM cannot confirm a valid nest relationship. The result can be a linkage/access failure.

Common causes:

1. Stale build cache.
2. Replacing only a single `.class` file inside a JAR.
3. Multi-release JAR with release-specific class files placed in the wrong location.
4. Java agent/bytecode transformer stripping or altering nest metadata.
5. Shading/obfuscation renaming classes without consistently updating `NestHost`/`NestMembers`.
6. Custom class loaders loading the nested class and host under incompatible runtime identities.
7. Very old bytecode tools that do not understand the new attributes of class version 55.

**Proper fix:** perform a clean rebuild of the entire group of nested classes with a supported toolchain; update bytecode transformers, packagers, agents, or obfuscators; use `javap -v` to check host/member attributes; run integration tests in a realistic runtime. **Do not** fix it by turning all fields into `public`.

### Note on error behavior differences across JDK releases

JDKs after Java 11 adjusted certain details of invalid nest-metadata checks. Therefore, an error such as `IllegalAccessError` or `LinkageError` on malformed bytecode need not have the exact same message/specific type between Java 11 and modern JDKs. What **does not change** is that private access is not automatically granted when the nest relationship is invalid.

Do not write business logic based on a specific exception message string from the JVM. Track down the root build or class-loader issue.

## 14. Impact on encapsulation and API design

Nest-based access **preserves** the meaning of `private` in source design, instead of forcing the compiler to generate package-private accessors to simulate it.

### Benefits

- Reduces the need for **compiler-generated synthetic accessors** for private access between nested classes.
- The JVM directly recognizes a code unit with nesting relationships.
- Increases consistency between source-level intent and bytecode-level access control.
- Provides clear metadata for compilers, reflective APIs, and tooling.
- Makes bytecode analysis of large class structures more accurate.

**Do not promise a specific speed improvement.** The JIT could already inline historical synthetic accessors. Benchmark real workloads before claiming performance gains; the important benefit here is **an accurate access-control model and bytecode that cleanly reflects intent**.

### A large nest can become an overly broad trust zone

All nested classes in the same nest can use private access at the JVM level within source-rule limits. Therefore, when placing a helper inside a class containing secrets, treat that helper as **part of the same trusted deployment unit**.

- Do not tuck untrusted plugins/extensions into the same nested construct merely for convenient access to private fields.
- Do not store secrets in a private field and assume every nested helper automatically forms a separate security boundary.
- If two components should not know each other's internals, consider splitting them into top-level classes and exposing a **minimal, controlled API**.
- Use access modifiers according to intent: `private` for internal details; `package-private` for intentional package-internal APIs; `public` for public contracts.
- Do not use reflection/bytecode tricks as a substitute for a clear API between modules.

Private is an **access-restriction mechanism of the language and JVM**, not a runtime data-protection solution against every actor running in a privileged process. For data secrets, you also need memory security, process boundaries, key management, and authorization.

## 15. Common mistakes

| Misconception / implementation error | Why it is wrong | How to handle |
| --- | --- | --- |
| "Java 11 newly allows inner classes to read outer's private members" | Java source already allowed many cases previously | State accurately: the JVM **gained nest access**, eliminating `javac`'s need for bridges |
| "Same `.java` file means same nest" | Two top-level declarations are in different nests | Read the nesting structure and `getNestHost()` |
| "Same package means nestmate" | Package-private and nest-private are different | Check `isNestmateOf` |
| "Subclasses read superclass's private members" | Inheritance does not turn `private` into `protected` | Use APIs as designed |
| "Java 11 JVM has no synthetic methods left" | Synthetic methods serve many other purposes | Expect fewer accessors only for nest private access |
| "`NestMembers` has a stable order" | Member order is not guaranteed | Sort or compare as sets in tests |
| "A name with `$` means nested" | Names alone do not prove metadata/source structure | Inspect `NestHost`/`NestMembers` and bytecode |
| "A class declaring `NestHost` on its own is enough" | The host must also accept the member, in the same runtime package | Use valid compiler/metadata |
| "Target-8 class files running on JDK 25 automatically become nestmate bytecode" | The JVM does not inject attributes into old files | Recompile targeting 11+ when appropriate |
| "Copy only the new `Inner.class` to the server" | Host and member metadata can diverge | Clean rebuild/redeploy the whole group |
| "`getNestMembers()[1]` is definitely `Reader`" | No member order guarantee | Look up by `Class<?>`, not by index |
| "`getNestHost` grants permissions by itself" | Metadata API is read-only | Do not treat as a bypass |
| "A static nested class automatically has an outer instance" | `static` does not hold an outer instance automatically | Pass a valid reference |
| "Use `setAccessible(true)` to fix any private error" | Can cross design boundaries and be rejected by modules | Fix structure/API and use reflection only with justification |
| "Java 11 nests allow arbitrary cross-module private access" | Runtime package/module constraints still apply | Respect module boundaries |
| "If `javap -v` shows private access, anyone can call it" | Bytecode access is checked by the JVM per caller/nest | Distinguish nestmates from external classes |
| "Whenever you see `IllegalAccessError`, widen visibility to public" | May be caused by inconsistent class files or class loaders | Inspect build/attrs before changing the API |
| "Java 11 forces changing every nested class" | No new mandatory source syntax | Only update toolchain/tests if needed |

## 16. Tests to have when upgrading a project

| Test | What to verify |
| --- | --- |
| Outer reads nested class's private field | Compiles and runs validly |
| Nested class reads outer's private field/method | Compiles and runs validly |
| Two sibling nested classes read each other's private members | Compiles and runs validly |
| Private constructor between nested classes | Accessible only within valid source-level scope |
| `Class.getNestHost` | Members point to the right host |
| `Class.isNestmateOf` | Nestmates return true; other top-level classes return false |
| `Class.getNestMembers` | Contains expected host and members, without relying on order |
| Local/anonymous class | Field access and nest host are correct when compiled targeting 11 |
| `--release 11` bytecode | `NestMembers` on host and `NestHost` on member |
| `--release 8` bytecode for comparison | Sees bridge accessor when compiler needs it, not confused with source code |
| Same-nest reflection | Validly reads private field when caller is in the same nest |
| Outside-nest reflection | Cannot automatically read private members without authorization |
| Mixed/stale class files | Build pipeline detects it, clean build resolves it |
| Class loader/agent/shading | Does not strip or corrupt nest attributes |
| Java 11 compatibility | Toolchain targets 11, program runs on a valid JDK |

Testing does not strictly require a Java 8 runtime. Use a maintained JDK to **analyze target-8 class files**; the goal is to confirm the differences introduced by JEP 181, not to operate an obsolete runtime.

## 17. Hands-on exercises

### Exercise 1 — Analyze access permissions

Run `NestmateAccessDemo.java`. For each output line, identify the **caller**, the **class declaring the private member**, and the **nest host**. Explain why `Reader` can read `Writer.writerSecret` even without being a subclass.

### Exercise 2 — Compare static nested and inner class

Replace `private final class Inner` with a static nested class. Observe that the code reading `value` of the outer class can no longer be used without a reference to an outer instance. Update the nested class constructor to accept `NestmateAccessDemo owner`. This is an exercise about **outer instances**, not about changing nest permissions.

### Exercise 3 — Private constructor

Add a `private static class Token` (declared as a nested member) with a `private` constructor and a sibling nested factory class that creates `new Token(...)`. Verify the compiler accepts it. Then try creating `Token` from an unauthorized top-level class; explain the compile error.

### Exercise 4 — Inspect Java 8 and Java 11 bytecode

Run the commands from section 6 and answer:
1. Why is the output of both binaries `83`?
2. Which `access$...` methods might appear when targeting Java 8?
3. In which files do `NestMembers` and `NestHost` appear when targeting 11?
4. Why can `--release 11` not run on JVM 8?

### Exercise 5 — Verify the nest list

Do not assume the second element of `getNestMembers()` is `Reader`. Write a test using `Arrays.asList(...)` or `Set.of(...)` comparing membership by `Class<?>`. Why is this approach more resilient when changing JDKs/compilers?

### Exercise 6 — Local and anonymous

Run `LocalNestDemo.java`. Add another local class that can read the `secret` field. Check `getNestHost()` and `isNestmateOf(...)`. Do not rely on the `$1`/`$2` numbering in filenames.

### Exercise 7 — Reflection and modules

Run `ReflectionNestDemo.java`. Why does `Field.get` succeed inside the host, yet fail when called inside `Outsider`? Describe the conditions under which deep reflection can validly cross module boundaries when a framework has a legitimate reason, and why that is a **separate concern** from nest access.

### Exercise 8 — Debug a post-upgrade error

An artifact has `Outer.class` targeting Java 8 while `Outer$Inner.class` targets Java 11. At runtime, a private access error is reported. Propose an inspection order:
- Class file versions, `javap -v`;
- `NestHost`/`NestMembers` metadata;
- Build cache/JAR packaging/shading;
- Class loaders and runtime;
- Clean rebuild and running tests.

Do not fix it by opening every private member to public.

### Completion checklist

- [ ] Know that nest-based access is **JEP 181 of Java 11**, primarily changing the JVM/class file.
- [ ] Know that nested classes accessing private members in source **was already valid before Java 11**.
- [ ] Distinguish nest host, nest member, and nestmates.
- [ ] Know `NestMembers` on the host, `NestHost` on the member, and relationship validation rules.
- [ ] Do not confuse same package/file/module with same nest.
- [ ] Use `getNestHost`, `getNestMembers`, and `isNestmateOf` properly from Java 11.
- [ ] Can run all four examples: nest access, bytecode probe, local/anonymous, and reflection.
- [ ] Distinguish target-8 synthetic accessors from target-11 direct private access.
- [ ] Understand runtime package/class-loader conditions and the risk of mixing class files.
- [ ] Do not use reflection/`--add-opens` as an arbitrary workaround to bypass `private`.
- [ ] Keep targets/applications on supported JDKs, without relying on legacy runtimes.

## 18. Official and still-applicable references

1. [OpenJDK — JEP 181: Nest-Based Access Control](https://openjdk.org/jeps/181) — goals, motivation, and design of nest-based access.
2. [Java SE 11 — java.lang.Class](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html) — `getNestHost()`, `getNestMembers()`, `isNestmateOf(...)` (introduced in Java 11).
3. [Java SE 11 — JVMS §4.7.28 NestHost](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.28) — structure of the `NestHost` attribute.
4. [Java SE 11 — JVMS §4.7.29 NestMembers](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.29) — structure of the `NestMembers` attribute.
5. [Java SE 11 — JVMS §5.4.4 Access Control](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.4) — private access checking when nestmates are present.
6. [Java SE 11 — JLS §6.6 Access Control](https://docs.oracle.com/javase/specs/jls/se11/html/jls-6.html#jls-6.6) — access rules in Java source.
7. [Java SE 11 — java.lang.invoke.MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — access modes and method-handle lookup.
8. [Oracle JDK 11 Release Notes — JEP 181](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html) — confirms bytecode/JVM changes do not alter Java language semantics.
9. [Oracle JDK 15 Release Notes — Nestmate validation changes](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html) — context on how behavior with malformed nest metadata changed across JDKs.
10. [Java SE 25 — java.lang.Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html) — nest reflection APIs continue to exist on modern LTS JDKs.

**Conclusion:** since Java 11, the JVM recognizes **classes/interfaces in the same nest** and can check `private` access directly, without needing compiler-generated synthetic bridge methods just to simulate what was already valid in Java source. To analyze correctly, inspect **nest host/members** via `Class` and `javap`, distinguish it from package/loader/module access, and keep class files of the entire nested group **consistently compiled and packaged**.