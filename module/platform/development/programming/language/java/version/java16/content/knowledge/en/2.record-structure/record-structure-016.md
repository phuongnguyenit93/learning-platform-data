# Using `javap` to Inspect Components, Constructors, and Generated Members

## 1. Why Use `javap` When Learning Records?

When declaring a record, source code is usually shorter than a regular class because Java automatically provides many members based on the record header. To see what the compiler placed into the bytecode file, you can use the `javap` tool bundled with the JDK.

`javap` is a class file disassembler. It reads `.class` files and displays information about classes, fields, constructors, methods, descriptors, attributes, and bytecode. When used with records, the tool helps inspect and cross-check:

- Components declared in the record header.
- Instance fields corresponding to components.
- The canonical constructor.
- Accessors for each component.
- Default value methods such as `equals(Object)`, `hashCode()`, and `toString()`.
- Methods, static fields, or constructors explicitly declared by the developer.

Records were finalized in Java 16. The class file information and `javap` usage in this lesson still apply to modern Java.

Lesson objectives:

- Compile a record into a class file for inspection.
- Choose appropriate `javap` options for each kind of information.
- Read the `Record` attribute and component descriptors.
- Cross-check fields, canonical constructor, accessors, and value methods.
- Distinguish compiler-generated parts from developer-declared parts.
- Understand the limits of bytecode inspection and avoid depending on implementation details.

## 2. Preparing a Record for Inspection

Create the file `src/demo/Person.java`:

~~~java
package demo;

import java.util.Objects;

public record Person(String name, int age) {
    public static final int ADULT_AGE = 18;

    public Person {
        name = Objects.requireNonNull(name, "name").strip();

        if (name.isEmpty()) {
            throw new IllegalArgumentException("name is required");
        }
        if (age < 0) {
            throw new IllegalArgumentException("age must be non-negative");
        }
    }

    public boolean isAdult() {
        return age >= ADULT_AGE;
    }
}
~~~

The record has two components:

- `name` of type `String`.
- `age` of type `int`.

In addition to auto-generated members, the source code declares:

- A compact canonical constructor to normalize and validate data.
- Instance method `isAdult()`.
- Static final constant `ADULT_AGE`.

Compile using JDK 16 or later:

~~~bash
javac --release 16 -d out src/demo/Person.java
~~~

Meaning of options:

- `--release 16` tells the compiler to compile targeting the Java 16 platform, including corresponding language level, APIs, and class file format.
- `-d out` places output class files into the `out` directory following package structure.
- `src/demo/Person.java` is the source file.

After compilation, the file to inspect is at `out/demo/Person.class`.

You can confirm tool versions:

~~~bash
javac --version
javap --version
~~~

Use the `javap` from the JDK in use to avoid mismatches between compilers and disassembly tools from different JDKs.

## 3. Commonly Used `javap` Options

`javap` has many options. The following are most useful when inspecting records:

| Option | Meaning | When to Use |
| --- | --- | --- |
| `-p` or `-private` | Shows private members as well. | View private component fields and non-public members. |
| `-s` | Shows internal type signatures/descriptors. | Cross-check JVM types of fields and methods. |
| `-c` | Disassembles method bytecode. | See how constructors and methods execute. |
| `-v` or `-verbose` | Displays detailed class file information. | View the `Record` attribute, flags, descriptors, and bootstrap metadata. |
| `-constants` | Displays values of eligible `static final` constants. | Inspect constant variables. |
| `-l` | Displays line number and local variable tables if present. | Correlate bytecode with source code while debugging. |
| `-classpath` | Specifies where to locate classes. | Inspect classes in a separate build directory. |

View public and private structure:

~~~bash
javap -classpath out -p demo.Person
~~~

View descriptors:

~~~bash
javap -classpath out -p -s demo.Person
~~~

View bytecode:

~~~bash
javap -classpath out -p -c demo.Person
~~~

View complete metadata:

~~~bash
javap -classpath out -p -v demo.Person
~~~

You can combine options, such as `-p -c -v`. For an initial inspection, `javap -classpath out -p -v demo.Person` usually provides enough information to locate components and methods.

## 4. Reading the Field and Method List

Run:

~~~bash
javap -classpath out -p demo.Person
~~~

The abbreviated output looks similar to:

~~~text
Compiled from "Person.java"
public final class demo.Person extends java.lang.Record {
  private final java.lang.String name;
  private final int age;
  public static final int ADULT_AGE;
  public demo.Person(java.lang.String, int);
  public java.lang.String name();
  public int age();
  public boolean isAdult();
  public final boolean equals(java.lang.Object);
  public final int hashCode();
  public final java.lang.String toString();
}
~~~

Display order and detailed modifiers may vary across compilers or JDKs. Focus on the structure and signatures:

### Fields Corresponding to Components

The two lines:

~~~text
private final java.lang.String name;
private final int age;
~~~

show that the record has `private final` instance fields corresponding to components `name` and `age`.

There are no extra instance fields in the example. The constant `ADULT_AGE` is a `static final` field, not a component.

### Canonical Constructor

The line:

~~~text
public demo.Person(java.lang.String, int);
~~~

is the canonical constructor, accepting the exact parameters corresponding to components in header order.

Because the record declared a compact canonical constructor, the compiler still generates a constructor with the full parameter list and executes the validation/normalization written in the body. Compact syntax only shortens the source code; it does not remove the constructor from the class file.

### Accessors

The two methods:

~~~text
public java.lang.String name();
public int age();
~~~

are the component accessors. Accessor names match component names and have no `get` prefix.

### Record Value Methods

`equals(Object)`, `hashCode()`, and `toString()` are present even though they were not declared in the example source code. These are the methods records provide implicitly when the developer does not declare them explicitly.

### Developer-Declared Members

`isAdult()` appears because the source declares this method. `ADULT_AGE` is an explicitly declared static member.

`javap` tells you which methods exist in the class file; to determine whether a method is implicit or explicit, cross-check the class file against the source code and Java language rules.

## 5. Reading Descriptors with the `-s` Option

The JVM uses descriptors to represent field and method types in class files. Descriptors do not look like Java type syntax in source code.

Run:

~~~bash
javap -classpath out -p -s demo.Person
~~~

Important descriptors in the example:

| Member | Java Type | Descriptor |
| --- | --- | --- |
| Field `name` | `String` | `Ljava/lang/String;` |
| Field `age` | `int` | `I` |
| Constructor `Person(String, int)` | No return type in Java source | `(Ljava/lang/String;I)V` |
| Accessor `name()` | `String` | `()Ljava/lang/String;` |
| Accessor `age()` | `int` | `()I` |
| Method `isAdult()` | `boolean` | `()Z` |
| Method `equals(Object)` | `boolean` | `(Ljava/lang/Object;)Z` |

Common descriptor notations:

| Descriptor | Type |
| --- | --- |
| `I` | `int` |
| `Z` | `boolean` |
| `J` | `long` |
| `D` | `double` |
| `V` | `void` |
| `Ljava/lang/String;` | Reference type `java.lang.String` |
| `[I` | Array `int[]` |
| `[Ljava/lang/String;` | Array `String[]` |

Constructor descriptors end with `V` because constructors do not return a value in JVM descriptors. The constructor's name in the class file is `<init>`; when presenting in Java syntax, `javap` displays the class name.

Descriptors are useful when reading bytecode, checking overloads, or analyzing APIs at the JVM level. In everyday Java usage, you never write descriptors manually when declaring records.

## 6. Finding the `Record` Attribute with `-v`

Record components do not appear only as fields and accessors. A record's class file also contains a `Record` attribute storing component metadata.

Run:

~~~bash
javap -classpath out -p -v demo.Person
~~~

Look for the section headed:

~~~text
Record:
  java.lang.String name;
    descriptor: Ljava/lang/String;
  int age;
    descriptor: I
~~~

This is the key section for cross-checking the record header:

- Component names are stored in the `Record` attribute.
- Component types are stored as descriptors.
- Component order is preserved according to the record header.
- This metadata allows tools and reflection to recognize record structure.

Distinguish three related yet different things:

1. **Record component:** an entry in the record header and class file metadata.
2. **Component field:** the corresponding `private final` field stored in the class.
3. **Accessor:** the public method reading the component.

They are related, yet not the same member. `javap -v` lets you see the `Record` attribute alongside fields and methods in the class file.

## 7. Inspecting the Canonical Constructor with `-c`

Use:

~~~bash
javap -classpath out -p -c demo.Person
~~~

In the constructor section, you can see bytecode performing operations corresponding to the source code:

- Invoking the superclass constructor `java.lang.Record`.
- Checking `name` is non-null.
- Calling `strip()` to normalize the string.
- Checking that name is non-empty and age is non-negative.
- Assigning final values to component fields using field-write bytecode instructions.

Common JVM instructions when reading constructors:

| Instruction | General Meaning |
| --- | --- |
| `aload_0` | Pushes `this` reference onto the operand stack. |
| `aload_1`, `iload_2` | Loads corresponding parameter or local variable. |
| `invokespecial` | Invokes a constructor or certain special methods. |
| `invokevirtual` | Invokes an instance method. |
| `invokestatic` | Invokes a static method. |
| `putfield` | Writes an instance field. |
| `getfield` | Reads an instance field. |
| `if...` | Conditional branch. |
| `athrow` | Throws an exception. |
| `return` | Returns from a void method/constructor. |

With a compact canonical constructor, the compiler appends component assignments after the body when the constructor completes normally. Therefore, when reading bytecode, you can observe `putfield` instructions even though the compact constructor source code did not write `this.name = name` or `this.age = age`.

Do not conclude that one exact bytecode sequence is mandatory across all JDKs. Compilers may rearrange instructions, use different local slots, or optimize, provided Java semantics are preserved.

## 8. Inspecting Accessors and Generated Methods

A component's default accessor normally reads the corresponding field. For `name()`, bytecode may look roughly like:

~~~text
public java.lang.String name();
  Code:
     0: aload_0
     1: getfield      #...  // Field name:Ljava/lang/String;
     4: areturn
~~~

The `age()` accessor is similar, reading a primitive `int` field.

If a record explicitly declares an accessor, `javap` will show the method compiled from that implementation. Therefore, merely seeing a `name()` method in output is not enough to assert it was compiler-generated; check the source code.

Default `equals()`, `hashCode()`, and `toString()` methods may use `invokedynamic` with a bootstrap method dedicated to records. In verbose output, you may see `BootstrapMethods` and a reference to `java.lang.runtime.ObjectMethods.bootstrap`.

This is a compiler/JDK class file implementation detail. When learning Java, focus on semantics: default record methods are based on components under record rules. Do not write code depending on constant pool indices, bootstrap indices, or specific bytecode sequences.

## 9. Distinguishing Implicit and Explicit Members

The table below uses the `Person` record from the start of the lesson:

| Member | Declared in Source? | Present in Class File? | Notes |
| --- | --- | --- | --- |
| Field `name` | Not declared separately; created by component | Yes | `private final` field matching component. |
| Field `age` | Not declared separately; created by component | Yes | `private final` field matching component. |
| Canonical constructor | Present in compact form | Yes | Compiler generates full constructor matching header. |
| Accessor `name()` | No | Yes | Provided by compiler since not overridden. |
| Accessor `age()` | No | Yes | Provided by compiler since not overridden. |
| `equals(Object)` | No | Yes | Default value method. |
| `hashCode()` | No | Yes | Default value method. |
| `toString()` | No | Yes | Default value method. |
| `isAdult()` | Yes | Yes | Developer-declared method. |
| `ADULT_AGE` | Yes | Yes | Developer-declared `static final` field. |
| `Record` attribute | Not written directly | Yes | Component metadata in class file. |

If a record overrides `equals`, `hashCode`, or `toString`, the class file will contain the implementation matching the source code. If an accessor is written manually, the accessor method still appears, with bytecode reflecting the custom implementation.

## 10. Inspecting Nested or Generic Records

`javap` can also be used with nested records. Example:

~~~java
package demo;

public class Order {
    public record Line(String sku, int quantity) {}
}
~~~

Compile:

~~~bash
javac --release 16 -d out src/demo/Order.java
~~~

The binary name of a nested record uses `$`:

~~~bash
javap -classpath out -p -v 'demo.Order$Line'
~~~

Enclose the class name in single quotes so the `$` character is not interpreted as a variable by the shell:

~~~powershell
javap -classpath out -p -v 'demo.Order$Line'
~~~

Generic records can also be inspected:

~~~java
package demo;

public record Box<T>(T value) {}
~~~

Run:

~~~bash
javac --release 16 -d out src/demo/Box.java
javap -classpath out -p -v demo.Box
~~~

In the class file, field descriptors reflect the erased type; the `Signature` attribute stores the generic signature when present. Therefore, when inspecting generic records, distinguish JVM-level descriptors from the generic `Signature` attribute used for generic type metadata.

## 11. Practical Inspection Workflow

When verifying a record in a project, you can follow this sequence:

1. Locate the record source file and package.
2. Compile using a JDK matching the project's source/target version.
3. Locate the directory containing compiled class files.
4. Use `javap -p` to list fields, constructors, and methods.
5. Use `javap -s` to check descriptors.
6. Use `javap -v` to inspect the `Record` attribute, flags, and generic `Signature`.
7. Use `javap -c` to read bytecode of constructors, accessors, or methods under analysis.
8. Cross-check output against source and the JLS; do not treat bytecode details as an API promise.

Sample commands:

~~~bash
javac --release 16 -d out src/demo/Person.java
javap -classpath out -p demo.Person
javap -classpath out -p -s demo.Person
javap -classpath out -p -c demo.Person
javap -classpath out -p -v demo.Person
~~~

In Maven or Gradle projects, class files usually sit in the project's build output directory. Simply point `-classpath` to the root directory containing the corresponding package; there is no need to run a fresh build if up-to-date class files of the right version already exist.

## 12. Limitations and Common Mistakes

1. **Running `javap` on a source file:** `javap` inspects class files; compile source to `.class` first.
2. **Omitting the package when naming the class:** use the fully qualified name such as `demo.Person` and point `-classpath` accurately.
3. **Omitting `-p`:** private fields may not appear in the default listing; add `-p` to view them.
4. **Using only `-c` while looking for the `Record` attribute:** bytecode disassembly does not replace verbose metadata; use `-v` to inspect the `Record` attribute.
5. **Confusing components with fields:** components have their own metadata in the `Record` attribute, alongside corresponding fields and accessors.
6. **Assuming every shown method is compiler-generated:** developer-written methods are also in the class file; cross-check source code to classify them.
7. **Depending on specific bytecode of `equals`/`hashCode`/`toString`:** compilers may use `invokedynamic`/`ObjectMethods` or other spec-compliant implementations.
8. **Confusing descriptors with generic types:** descriptors reflect JVM types after erasure; also check the `Signature` attribute when inspecting generics.
9. **Using `javap` from an incompatible JDK:** use a tool capable of reading the class file version under inspection.
10. **Treating `javap` output as a language contract:** rely on the JLS and Java API for semantics; `javap` is only an observation tool for compiled artifacts.

## 13. Practice Exercises

1. Compile `record Person(String name, int age)` with `javac --release 16`. Use `javap -p` to list fields and methods.
2. Use `javap -v` and locate the `Record` attribute. Note the component names, types, and order.
3. Use `javap -s` to record descriptors of the constructor and both accessors.
4. Use `javap -c` to locate `putfield` instructions in the canonical constructor. Explain which components they relate to.
5. Add an instance method to the record, recompile, and verify the new method in the output.
6. Explicitly declare an accessor for one component, then use `javap -c` to view the compiled implementation.
7. Declare generic record `Box<T>(T value)`. Compare its descriptor and `Signature` attribute.
8. Declare nested record `Order.Line` and inspect the corresponding class file using its `$` binary name.
9. Explain why bytecode order or constant pool indices should not be relied upon as compatibility guarantees across JDKs.

## Key Takeaways

`javap` is the JDK tool for inspecting compiled class files. Use `-p` to view private members as well, `-s` to view descriptors, `-c` to disassemble bytecode, and `-v` to read detailed metadata. For records, the `Record` attribute reveals component metadata; `private final` fields, the canonical constructor, and accessors show how the structure maps into the class file; default `equals`, `hashCode`, and `toString` also appear even when not written directly in source. Cross-check class files with source code and the JLS to distinguish implicit from explicit members. Descriptors, constant pools, and bytecode help you understand how compilers represent records, yet implementation details can vary across JDKs; record semantics are the contract to rely on.

**Official references:**

- [Java Development Kit Tools Specification – javap](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javap.html)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Virtual Machine Specification – The Record Attribute](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-4.html#jvms-4.7.30)
- [Java Virtual Machine Specification – Descriptors, Section 4.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-4.html#jvms-4.3)
