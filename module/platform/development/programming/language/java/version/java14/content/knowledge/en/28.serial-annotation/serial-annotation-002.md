# Applicable Targets Are Fields and Methods Related to the Serialization Contract — @Serial in Java

> **Scope:** Java 14 → **Serial Annotation**. `java.io.Serial` was added in **Java 14** and remains present in Java SE 17, 21, and 25. This lesson focuses on **which fields and methods are permitted and meaningful when annotated with `@Serial`**, along with the signature and role of each member in **Java Object Serialization**. Examples use Java 17+ and current APIs, without relying on preview or removed mechanisms. Java serialization is still supported, but safety and compatibility must be weighed seriously before using it for new data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that `@Serial` is a **compile-time marker/checking annotation**, not a way to "enable" serialization or make the JVM automatically discover arbitrary methods.
2. Distinguish two constraints: `@Target({ElementType.METHOD, ElementType.FIELD})` is a **syntactic constraint**; the list of **seven special serialization members** is a **semantic constraint**.
3. Recall accurately the **two fields**: `serialVersionUID`, `serialPersistentFields` and the **five methods**: `writeObject`, `readObject`, `readObjectNoData`, `writeReplace`, `readResolve`.
4. Recognize the difference between the three **`private`** methods and the two object-replacement methods that may use appropriate access modifiers.
5. Know when `@Serial` is meaningless: non-`Serializable` classes, enums, certain `Externalizable` members, and special mechanisms on records.
6. Use `javac --release 17 -Xlint:serial` to catch some invalid declarations; understand why **warnings are not always compile errors** and the compiler does not guarantee catching all mistakes.
7. Compile/run a complete example containing **two fields + five methods**, serialize and then deserialize program-generated data to verify which callbacks actually run.
8. Distinguish `@Serial` from `@Override`, the Javadoc tag `@serial`, and `@SuppressWarnings("serial")`.
9. Interpret properly the impact of `serialVersionUID` on versioning, `serialPersistentFields` on serial form, and method hooks on saved/restored data.
10. Apply a review checklist to avoid wrong field types, wrong method parameters, accidentally causing a serialization hook to be skipped, or deserializing untrusted data.

**Summary:** Not just any method/field in a class that `implements Serializable` should be annotated with `@Serial`. The annotation is reserved for **members defined by the Java Object Serialization Specification as having a special role**.

## 2. `java.io.Serial`: TARGET Is FIELD and METHOD, but Semantics Are Stricter

The standard API declaration shows:

```java
@Target({ElementType.METHOD, ElementType.FIELD})
@Retention(RetentionPolicy.SOURCE)
public @interface Serial { }
```

This is an **API signature description** (not code for recreating the annotation in your project). There are three things to understand:

- **`FIELD`:** You can place `@Serial` on a Java field declaration. However, only **two special field names** are effective under the serialization contract.
- **`METHOD`:** You can place it on a Java method declaration. However, only **five kinds of method hooks** under the serialization contract match the intended purpose.
- **`SOURCE`:** The annotation exists in source code for compiler checking; it does not need to be retained in bytecode/class files at runtime and **is not a runtime switch** that alters `ObjectOutputStream`/`ObjectInputStream` behavior.

If you place `@Serial` on a **class, constructor, method parameter, local variable, or record component**, that declaration **is not an applicable annotation target**, which is normally a compiler error per `@Target` semantics. For example:

```java
import java.io.Serial;

@Serial // WRONG: @Serial does not have target TYPE.
public class WrongPlace { }
```

This is an **intentionally invalid snippet, not a runnable example**. `javac` may report `annotation interface not applicable to this kind of declaration`.

**Distinguish from specialized validation:** If `@Serial` is placed on **a field** whose name/signature is unrelated to serialization, the annotation is in a valid spot regarding `@Target`; however, **semantically** it is wrong. According to the `Serial` Javadoc, compilers are *encouraged* to warn on such invalid cases. Thus exact warning behavior may vary across compilers/versions/options; `@Serial` does not turn every mistake into a mandatory compile error.

### 2.1. Comparison with `@Override`

`@Override` requires a method to actually override/implement a supertype method. However, Java serialization hooks like `private writeObject(ObjectOutputStream)` are not methods of the `Serializable` interface; that interface is a **marker interface** and declares no hook methods.

`@Serial` has a similar goal of checking special declarations, but it **does not check overriding**. Annotating `private writeObject` with `@Override` would be wrong. Conversely, `@Serial` must not be used on an ordinary method merely because it is overridden.

Example:

```java
class Something implements java.io.Serializable {
    @java.io.Serial
    private static final long serialVersionUID = 1L;
}
```

This class is **already** serializable due to `implements Serializable`; `@Serial` merely marks the `serialVersionUID` field as part of the contract. **Removing the annotation does not disable serialization**, nor does it change the UID value.

## 3. Complete List: Two Fields and Five Methods

According to the Java SE 25 `java.io.Serial` Javadoc:

| Kind | Special Member | Standard Declaration Form | Meaning |
| --- | --- | --- | --- |
| Field 1 | `serialVersionUID` | `private static final long serialVersionUID` | UID of the serialized form, used for class compatibility checking. |
| Field 2 | `serialPersistentFields` | `private static final ObjectStreamField[] serialPersistentFields` | Declares the list of serial-form fields under Java Object Serialization. |
| Method 1 | `writeObject` | `private void writeObject(ObjectOutputStream out) throws IOException` | Customizes writing state and optional data of a `Serializable` class. |
| Method 2 | `readObject` | `private void readObject(ObjectInputStream in) throws IOException, ClassNotFoundException` | Customizes reading/restoring state from the stream. |
| Method 3 | `readObjectNoData` | `private void readObjectNoData() throws ObjectStreamException` | Handles the case where a serializable class in the receiver's hierarchy has no corresponding data in the stream. |
| Method 4 | `writeReplace` | `Object writeReplace() throws ObjectStreamException` | Specifies a replacement object to write; access modifier may differ from `private`. |
| Method 5 | `readResolve` | `Object readResolve() throws ObjectStreamException` | Specifies a replacement object for the deserialized object; access modifier may differ from `private`. |

**Signature note:** The table shows the **standard Javadoc forms**. Parameters may take any name (`out`, `stream`); the `throws` list is shown per contract, which does not mean a method must declare every checked exception if its body cannot throw them. During code review, check **name, parameter types, access, return type**, and class context; do not treat `@Serial` as a way to rescue a broken signature.

**Two groups must not be conflated:** `writeExternal(ObjectOutput)` and `readExternal(ObjectInput)` of `Externalizable` are **interface methods and require `@Override`**, not among the five `@Serial` methods listed in the `Serial` Javadoc. Section 9 explains this.

### 3.1. A Skeleton Containing All Seven Members

```java
import java.io.*;

final class Profile implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    @Serial
    private static final ObjectStreamField[] serialPersistentFields = {
        new ObjectStreamField("name", String.class)
    };

    private String name;

    @Serial
    private void writeObject(ObjectOutputStream out) throws IOException {
        out.defaultWriteObject();
    }

    @Serial
    private void readObject(ObjectInputStream in)
            throws IOException, ClassNotFoundException {
        in.defaultReadObject();
    }

    @Serial
    private void readObjectNoData() throws ObjectStreamException {
        throw new InvalidObjectException("Missing Profile data");
    }

    @Serial
    private Object writeReplace() throws ObjectStreamException {
        return this;
    }

    @Serial
    private Object readResolve() throws ObjectStreamException {
        return this;
    }
}
```

This is a **declaration skeleton**, without `main`; a full runnable example is in Section 8. The `writeReplace`/`readResolve` methods here return `this` to **illustrate callbacks**, not because every class needs both. In real projects, **only declare the hooks you need**; do not add all of them just to have every annotation.

## 4. First Field: `serialVersionUID`

`serialVersionUID` helps the Object Serialization mechanism identify the version of the serial form. Standard form:

```java
import java.io.Serial;
import java.io.Serializable;

public final class Invoice implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final String number;

    public Invoice(String number) {
        this.number = number;
    }

    public String number() {
        return number;
    }
}
```

This is a standalone class that **compiles**, though it has no `main` so it is only an API example.

Requirements for the field:

- Exact name: **`serialVersionUID`**.
- Type **`long`**, not `int`, `Long`, or `String`.
- Meaningful form per contract: **`private static final long`**.
- Value is usually a constant `1L` or a stable value managed by the project.
- Placing `@Serial` on this exact field makes clear it is a **serial UID**, not a business entity version number or arbitrary API schema version.

### 4.1. Why Not Leave Everything to the Generated UID?

If a `Serializable` class does not declare an explicit UID, the runtime computes a default UID from certain characteristics of the class. Changing members/signatures or build differences can affect that UID, causing `InvalidClassException` when deserializing old data.

When a project genuinely has **Java-serialized data that must be stored long-term and remain compatible across versions**, declare a controlled UID. However, **keeping the same UID does not automatically guarantee data compatibility between two versions**. You must still manage field names/types, hierarchy, constructors, custom read/write logic, and version migration.

**Do not confuse UID with security:** A matching UID does not authenticate the data source; changing the UID does not protect the application from malicious deserialized data.

### 4.2. Similarly Named Fields Are Not Recognized

```java
class WrongUid implements java.io.Serializable {
    @java.io.Serial
    private static final int serialVersionUID = 1; // WRONG TYPE.
}
```

This is a **snippet intentionally violating the serialization contract**, not a pattern to run. `@Serial` does not turn an `int` into a valid UID. `javac` with the appropriate lint option can warn when it recognizes a specially named member with the wrong type/modifiers.

Names like `serialVersionId` or `serialID` are also **not** recognized by the runtime as `serialVersionUID`. A compiler might not catch every typo on an arbitrary field even when annotated. Therefore, reviewing and testing the serial form remains necessary.

## 5. Second Field: `serialPersistentFields`

Special declaration:

```java
import java.io.ObjectStreamField;
import java.io.Serial;

@Serial
private static final ObjectStreamField[] serialPersistentFields = {
    new ObjectStreamField("name", String.class)
};
```

This is an **illustrative field snippet placed inside a class implementing `Serializable`**, not a standalone Java file. It specifies the field names and types that the serial form is meant to represent.

### 5.1. How It Differs from Regular Java Fields

Normally, default serialization of a `Serializable` class writes **non-`static`, non-`transient` instance fields**. If a class has:

```java
private String name;
private int age;
private transient String cache;
private static int globalCounter;
```

then by default `name` and `age` are serializable data (if their types/values can be serialized); `cache` and `globalCounter` are not part of the instance state written by default.

`serialPersistentFields` lets a class define its own **list of serialized fields**, useful when keeping a stable serial form even as implementation fields evolve over time. This mechanism is defined by the Java Object Serialization Specification and remains supported, though it **easily introduces mismatches** if corresponding read/write logic is not implemented.

### 5.2. Non-Standard Configurations Are Ignored by the Runtime

To be recognized, the field requires:

- Exact name `serialPersistentFields`.
- Type **`ObjectStreamField[]`** (array).
- Modifiers **`private static final`**.
- Array elements containing descriptors with names and types matching the desired serial form.

If declared with the wrong modifiers/type, the Object Serialization Specification states the behavior is **as if the special field were not declared**. `@Serial` does not fix this runtime behavior; it helps express intent and gives the compiler an opportunity to warn.

### 5.3. When the Serial Form Differs from Instance Fields

If the serial fields list **differs from the class's actual field layout**, `defaultWriteObject()`/`defaultReadObject()` will not always do what you want. When mapping logical fields that have no corresponding physical field, use `ObjectOutputStream.PutField` and `ObjectInputStream.GetField` in custom `writeObject`/`readObject` per the specification.

**Do not drop a field from the serial form merely by removing it from `serialPersistentFields` if old data must still be decoded.** You need a compatibility plan (migrating defaults, missing fields, validation) and tests using bytes produced by actual releases.

### 5.4. Not Needed in Every Class

If default serialization suffices, `serialPersistentFields` is usually unnecessary. Do not add an array manually just to attach `@Serial`: it creates an extra serial form to maintain. In the hands-on example in Section 8, the array has **one field matching the physical field `name`**, making it easy to verify the runtime invokes all annotated members as expected.

## 6. Three Private Method Hooks: `writeObject`, `readObject`, `readObjectNoData`

These are special methods **discovered by the serialization runtime by name and signature**, not methods declared by the `Serializable` interface, and they do not behave like ordinary overridden methods.

### 6.1. `writeObject(ObjectOutputStream)`

Standard form:

```java
@Serial
private void writeObject(ObjectOutputStream out) throws IOException {
    out.defaultWriteObject();
}
```

Role: controls how the class's state is written. `defaultWriteObject()` writes the default serializable fields (or fields described via `serialPersistentFields`). If you want to write **optional data**, you can append with `out.writeInt(...)`/`writeObject(...)` per the `ObjectOutputStream` protocol, and there must be a matching `readObject` reading the exact format.

**What not to do:** Change it to `public void writeObject(...)` thinking that is a valid customization hook. For `Serializable`, the contract specifies the write method as **`private`**, and with the wrong access modifier, the runtime will not treat it as the class's special `writeObject` as you expect.

### 6.2. `readObject(ObjectInputStream)`

Standard form:

```java
@Serial
private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    in.defaultReadObject();
}
```

Role: reads back state and validates invariants. If using a custom write format, it must read in the exact order/types written by the writer.

**Security and correctness:**

- Deserialized data can create an object **without going through a constructor in the usual way**; validate class invariants in `readObject` or use the serialization proxy pattern when appropriate.
- Do not accept invalid values merely because they appear in the stream.
- `defaultReadObject()` does not prove data is safe; it only restores fields.
- You can throw `InvalidObjectException` when data violates the class contract.

Example checking after restore:

```java
@Serial
private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    in.defaultReadObject();
    if (name == null || name.isBlank()) {
        throw new InvalidObjectException("name must not be blank");
    }
}
```

This snippet assumes the class has a `String name` field. This is **not** the only pattern: you must determine the business data invariants and validity rules for each serial form.

### 6.3. `readObjectNoData()`

Standard form:

```java
@Serial
private void readObjectNoData() throws ObjectStreamException {
    throw new InvalidObjectException("No data for required class");
}
```

This method is called in situations where **the class hierarchy during deserialization has no corresponding data segment for that class**, for example a compatible hierarchy change where a new class appears on the receiving side.

**Common confusion:** `readObjectNoData` is **not** a callback run after every `readObject`, nor does it run whenever an instance field is missing from the stream. It applies strictly to the "no data for a class at a hierarchy level" case per the serialization specification.

When a default field is missing due to a compatible schema evolution, the field normally receives its corresponding **default value** (`0`, `false`, `null`) or is handled via custom logic; do not use `readObjectNoData` as a generic catch-all for missing fields.

### 6.4. Must Be `private`, Not `@Override`

The three methods above should be declared `private` as stated in the Javadoc. An invalid example:

```java
class BadWrite implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    @Serial
    public void writeObject(ObjectOutputStream out) throws IOException {
        out.defaultWriteObject();
    }
}
```

**Intentionally wrong, do not run.** `-Xlint:serial` on Java 21 `javac` was tested and produced a warning with the core message: **`serialization-related method writeObject not declared private`**. If `-Werror` is used, this warning fails the build.

**Note:** `writeObject` is not an arbitrary "log object however you want" function; the runtime only looks for the specified form. Naming it `writeObjects` or taking `DataOutputStream` declares an ordinary method, not the `writeObject` hook.

## 7. Two Replacement Method Hooks: `writeReplace` and `readResolve`

These two methods **differ** from the three methods above in access modifier and purpose.

### 7.1. `writeReplace()`

Standard form:

```java
@Serial
private Object writeReplace() throws ObjectStreamException {
    return this;
}
```

The `Serial` Javadoc allows **any-access-modifier** for `writeReplace`; using `private` in the example is just a choice, not a strict requirement like `writeObject`.

When applicable under the serialization protocol, the runtime may ask the object to **nominate a replacement object** to write to the stream. An example application is the **serialization proxy pattern**, where a serializable proxy holds stable data instead of the actual implementation object.

If the method returns `this`, as in the exercise, it **does not change the object being written**; its main purpose is demonstrating that the runtime recognizes the hook.

### 7.2. `readResolve()`

Standard form:

```java
@Serial
private Object readResolve() throws ObjectStreamException {
    return this;
}
```

Role: after deserialization creates an object, the method can specify a **replacement** object returned to the caller. This is useful when controlling canonical instances or proxy resolution, though great care is required regarding invariants, subtypes, and object graphs.

**Do not assume** `readResolve` is always called if the stream cannot construct the object properly, the class cannot be deserialized, or serialization is blocked beforehand. It is not a mechanism for repairing arbitrary corrupt data.

### 7.3. Access Modifiers and Inheritance

Unlike `writeObject`/`readObject`/`readObjectNoData`, which are `private` methods and not inherited, `writeReplace` and `readResolve` may have access levels compatible with Java/serialization inheritance rules.

An implementation might use `protected Object writeReplace()` or `protected Object readResolve()` as needed. This does **not** mean "more public is always better": widening access requires design and can affect inheritance/subclass semantics. If inheritance is not needed, using `private` minimizes the API surface.

**Do not use `@Override` instead of `@Serial` just because these two methods can be inherited**: they are still protocol hooks, not methods of the `Serializable` interface.

## 8. Runnable Program: All Two Fields and Five Methods

The program below was verified on **JDK 21**, compiled with `--release 17 -Xlint:serial`. It serializes a program-created `Profile` into a `byte[]` and deserializes it back. **Do not use this example to read byte streams from untrusted sources.**

Save file **`SerialContractsDemo.java`**:

```java
import java.io.*;

public class SerialContractsDemo {
    static final class Profile implements Serializable {
        @Serial
        private static final long serialVersionUID = 1L;

        @Serial
        private static final ObjectStreamField[] serialPersistentFields = {
                new ObjectStreamField("name", String.class)
        };

        private String name;

        Profile(String name) {
            this.name = name;
        }

        @Serial
        private void writeObject(ObjectOutputStream out) throws IOException {
            System.out.println("writeObject");
            out.defaultWriteObject();
        }

        @Serial
        private void readObject(ObjectInputStream in)
                throws IOException, ClassNotFoundException {
            in.defaultReadObject();
            System.out.println("readObject");
        }

        @Serial
        private void readObjectNoData() throws ObjectStreamException {
            throw new InvalidObjectException("Missing Profile data");
        }

        @Serial
        private Object writeReplace() throws ObjectStreamException {
            System.out.println("writeReplace");
            return this;
        }

        @Serial
        private Object readResolve() throws ObjectStreamException {
            System.out.println("readResolve");
            return this;
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes;

        try (var output = new ByteArrayOutputStream();
             var stream = new ObjectOutputStream(output)) {
            stream.writeObject(new Profile("Ada"));
            stream.flush();
            bytes = output.toByteArray();
        }

        try (var stream = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            Profile restored = (Profile) stream.readObject();
            System.out.println("name=" + restored.name);
        }
    }
}
```

Compile/run on **Java 17+**:

```bash
javac --release 17 -Xlint:serial SerialContractsDemo.java
java SerialContractsDemo
```

**Exact stdout of the example:**

```text
writeReplace
writeObject
readObject
readResolve
name=Ada
```

### 8.1. Why Are There Four Hook Lines Instead of Five?

Actual execution order:

1. `ObjectOutputStream.writeObject(new Profile("Ada"))` begins writing the object.
2. `writeReplace()` is recognized before writing to choose a replacement object. Here it returns `this`, so nothing is replaced.
3. `writeObject(ObjectOutputStream)` is called to write serializable fields; `defaultWriteObject()` writes `name`.
4. When reading, `readObject(ObjectInputStream)` is called and `defaultReadObject()` restores `name`.
5. `readResolve()` runs after the object is restored, returning `this`.
6. `main` prints `name=Ada`.
7. `readObjectNoData()` **does not run** because the stream contains the complete data segment for class `Profile`. The method is properly declared/annotated, but executes only in the special hierarchy scenario noted in Section 6.3.

**The two fields** `serialVersionUID` and `serialPersistentFields` **are not callbacks**, so they do not print separate lines. The JVM uses their metadata while handling serialization.

### 8.2. Why Does the Example Only Use Data Written by Itself?

Java native object serialization can instantiate complex object graphs with many classes restored. Deserializing data from untrusted sources increases the risk of gadget chains, logic in constructors/hooks, or excessive resource consumption. `@Serial` **does not** validate data or restrict which classes are read.

Here the data is written by code running inside the same process and read back via `ByteArrayInputStream`, strictly for **practicing the API within a trusted boundary**. When designing real systems, also see `ObjectInputFilter` and the data-transfer considerations in Section 13.

### 8.3. Note on `serialPersistentFields` in the Sample

`new ObjectStreamField("name", String.class)` matches the physical field `private String name`. Therefore, `defaultWriteObject()`/`defaultReadObject()` works properly. If you change the serialized field to another name without writing mapping code, the demo may no longer preserve data as expected.

### 8.4. Do Not Implement All Seven Members Unless Needed

This lesson uses all members so you can **see the contract of `@Serial`**, not to recommend that every `Serializable` class define all five hooks. In typical applications, `serialVersionUID` may be the only special member declared; simple classes usually do not need custom `readObject` or `writeObject`.

## 9. Important Note: `Externalizable` Does Not Use All `Serializable` Hooks

`Externalizable` **extends `Serializable`**, but defines a different protocol:

```java
public interface Externalizable extends Serializable {
    void writeExternal(ObjectOutput out) throws IOException;
    void readExternal(ObjectInput in)
            throws IOException, ClassNotFoundException;
}
```

These two methods are required by the interface, so they need **`@Override`**, not `@Serial`. The `Serial` Javadoc specifies that the following members **have no effect** in an `Externalizable` class:

- `private void writeObject(ObjectOutputStream)`;
- `private void readObject(ObjectInputStream)`;
- `private void readObjectNoData()`;
- `private static final ObjectStreamField[] serialPersistentFields`.

Because `Externalizable` writes/reads state via `writeExternal`/`readExternal`, those hooks and special field are ignored by its mechanism. Annotating them with `@Serial` is **semantically wrong** even though they are syntactically still a FIELD/METHOD. A compiler with lint enabled may warn "not effective in an Externalizable class".

**What remains appropriate:** `serialVersionUID` still plays a role, so `@Serial` on the UID field is valid. `writeReplace` and `readResolve` can also apply to `Externalizable` objects under the serialization contract. Do not mistakenly conclude that "`Externalizable` can never use `@Serial`."

### 9.1. Runnable Example: `@Serial` on UID, `@Override` on the Two Interface Methods

Save file **`ExternalDemo.java`**:

```java
import java.io.*;

public class ExternalDemo {
    public static class Packet implements Externalizable {
        @Serial
        private static final long serialVersionUID = 1L;

        private int id;

        // Externalizable requires a public no-arg constructor.
        public Packet() { }

        Packet(int id) {
            this.id = id;
        }

        @Override
        public void writeExternal(ObjectOutput out) throws IOException {
            out.writeInt(id);
        }

        @Override
        public void readExternal(ObjectInput in)
                throws IOException, ClassNotFoundException {
            id = in.readInt();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] data;

        try (ByteArrayOutputStream bytes = new ByteArrayOutputStream();
             ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(new Packet(7));
            out.flush();
            data = bytes.toByteArray();
        }

        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(data))) {
            Packet copy = (Packet) in.readObject();
            System.out.println("id=" + copy.id);
        }
    }
}
```

Compile/run:

```bash
javac --release 17 -Xlint:serial ExternalDemo.java
java ExternalDemo
```

**Exact stdout:**

```text
id=7
```

The program was verified on JDK 21, `--release 17`.

**Explanation:** The runtime uses **`writeExternal`** and **`readExternal`** because the class implements `Externalizable`. Since they are interface methods, use `@Override`. `@Serial` only marks the UID field in this example.

**Avoid misunderstanding:** `@Serial` does not replace `Externalizable`'s `public no-arg constructor`. If the class lacks a compliant public no-arg constructor, restoring an `Externalizable` object can fail.

### 9.2. Intentionally Wrong Experiment on Externalizable

```java
class BadExternal implements java.io.Externalizable {
    @java.io.Serial
    private static final long serialVersionUID = 1L;

    @java.io.Serial
    private void writeObject(java.io.ObjectOutputStream out)
            throws java.io.IOException { }

    public BadExternal() { }

    @Override
    public void writeExternal(java.io.ObjectOutput out)
            throws java.io.IOException { }

    @Override
    public void readExternal(java.io.ObjectInput in)
            throws java.io.IOException, ClassNotFoundException { }
}
```

This snippet **intentionally misuses `@Serial` semantically** on `writeObject`. `Externalizable` ignores this hook; the compiler may warn when running `javac -Xlint:serial`. Do not treat the warning as proof the method is called: the right action is to **remove the erroneous method** and let `writeExternal`/`readExternal` perform the writing/reading.

## 10. Enum and Record: Same Java Types, Different Serial Form Contracts

### 10.1. Enum: Fixed UID and Ineffective Hooks

A Java enum has a special serialization mechanism: enum constants are restored by **enum constant name**. According to the Java Object Serialization Specification, every enum has a **fixed `serialVersionUID` of `0L`** and an enum's custom UID/persistent fields declarations are ignored. The custom hooks `writeObject`, `readObject`, `readObjectNoData`, `writeReplace`, and `readResolve` are also ignored in enums.

Therefore:

```java
enum Priority {
    LOW, HIGH;

    @java.io.Serial // SEMANTICALLY WRONG: enums do not use a custom UID field.
    private static final long serialVersionUID = 123L;
}
```

This is an **invalid illustrative snippet**, not a recommended pattern. Do not try to control an enum's serial form with `@Serial` on ignored fields or hooks. If you need a stable persistence schema independent of enum constant names, store data identifiers under a separate protocol/schema.

### 10.2. Record: Uses Canonical Constructor, Ignores Certain Hooks

A `record` that `implements Serializable` is serialized by its **record components**. During deserialization, the runtime reconstructs the component values and then invokes the record's **canonical constructor**; this behavior remains supported by the Object Serialization Specification.

For a serializable record:

- `writeObject`, `readObject`, and `readObjectNoData` in the style of ordinary classes **are ignored**;
- `serialPersistentFields` is also **ignored**, because the serial form is determined by the record components;
- `writeReplace` and `readResolve` **can be used** to specify replacement objects;
- A record has a default `serialVersionUID` of `0L` if undeclared; UID matching is **waived** for records per the specification.

Minimal record example:

```java
import java.io.Serializable;

public record Receipt(String code, long cents)
        implements Serializable {
}
```

This is a valid type definition on Java 17+, though without `main`.

**Do not write `@Serial private void readObject(...)` inside a record expecting it to be called for validation.** If you need to check record invariants upon deserialization, the canonical constructor is the place to design appropriately. If you want to replace the object during serialization/deserialization, review `writeReplace`/`readResolve` specifically per the specification.

### 10.3. Comparison Table by Class Kind

| Kind | `serialVersionUID` | `serialPersistentFields` | `writeObject/readObject/readObjectNoData` | `writeReplace/readResolve` |
| --- | --- | --- | --- | --- |
| Ordinary `implements Serializable` class | Meaningful | Meaningful | Meaningful if signature is valid | Meaningful if signature is valid |
| `implements Externalizable` class | Meaningful | **Not used** | **Not used** | Can be meaningful |
| `enum` | Ignored, runtime uses UID 0 | Ignored | Ignored | Ignored |
| `record implements Serializable` | Special rules (default 0; UID mismatch waived) | Ignored | Ignored | Can be meaningful |
| Non-`Serializable` class | No serialization meaning | No meaning | No meaning | No meaning |

The table describes **effectiveness in the serialization mechanism**, not merely whether Java syntax allows declaring such a field/method. For types with special mechanisms, **an annotation in a syntactically valid spot is not necessarily semantically valid**.

## 11. Checking with `javac -Xlint:serial` and Understanding Warning Limits

`javac` has the **`serial`** lint category. On JDK 17+:

```bash
javac --release 17 -Xlint:serial SerialContractsDemo.java
```

Depending on the source code, the compiler may warn about: missing UID, wrong modifier on a serialization method, or an annotated field/method that has no effect in its context. To treat warnings as build errors:

```bash
javac --release 17 -Xlint:serial -Werror SerialContractsDemo.java
```

With the valid `SerialContractsDemo.java` from Section 8, both commands **compile cleanly** on JDK 21.

### 11.1. Reproducible Warning Example

Save **`BadSerialDemo.java`**:

```java
import java.io.*;

class BadSerialDemo implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    @Serial
    public void writeObject(ObjectOutputStream output)
            throws IOException {
    }
}
```

`javac` on JDK 21 with:

```bash
javac --release 17 -Xlint:serial BadSerialDemo.java
```

produces a warning with the core text:

```text
warning: [serial] serialization-related method writeObject not declared private
1 warning
```

Line positions, carets `^`, file paths, and parts of diagnostic formatting can differ across compilers/versions, so the block above quotes only the **core message**, not verbatim full stderr.

**Conclusion:** `@Serial` does not fix a method's modifiers. If code declares `public writeObject`, it is still **not** the special `private` hook under the Java Object Serialization Specification. Change the method to the proper signature and test serialize/deserialize.

### 11.2. Which Mistakes Are Compilation Errors vs. Warnings?

- `@Serial` placed on a class (`TYPE`) **violates `@Target`** → compiler error under Java annotation rules.
- `@Serial` placed on `writeObject` with the wrong modifier → **may be reported as a warning** by the compiler with `-Xlint:serial`.
- `@Serial` placed on an ignored member in `Externalizable` or a record → **may be reported as a warning** by the compiler.
- An ordinary method/field whose name is not among the seven members may **not produce a warning** in some versions/invocations, because the Javadoc says compilers are *encouraged* to validate. Do not treat a "clean compile" as confirmation that every `@Serial` is meaningful.

In a JDK 21 test, code placing `@Serial` on a method `writeObjects(ObjectOutputStream)` (plural) did not necessarily receive the same kind of warning as `writeObject` with the wrong modifier. That is why lint **assists**, but does not replace code review and runtime tests.

### 11.3. `@SuppressWarnings("serial")` Does Not Replace `@Serial`

`@SuppressWarnings("serial")` **controls compiler warnings**, such as certain missing-UID cases; it does not add a UID, does not mark a method hook, and does not fix the serial form.

`@Serial` clarifies intent and enables checking serialization-related declarations; it is not meant to suppress warnings of any kind.

**Do not use `@SuppressWarnings("serial")` to hide a `writeObject` with the wrong signature** if the class's intent is custom serialization. Fix the method properly.

## 12. Difference Between the `@Serial` Annotation and the `@serial` Javadoc Tag

Despite similar names, these are **two different mechanisms**:

| Element | Where Written | Role |
| --- | --- | --- |
| `@Serial` | Annotation on a **field/method declaration** | Checks/signals that the member belongs to the serialization contract. |
| `@serial` | Javadoc comment | Documents a serializable field and serialized form. |
| `@serialField` | Javadoc comment | Describes an entry in `serialPersistentFields`. |
| `@serialData` | Javadoc comment | Describes custom data written by `writeObject` or `writeExternal`. |

Documentation example:

```java
/**
 * Stabilizes the user code when written to an object stream.
 * @serial serialized user code
 */
private String code;
```

This is a **field snippet**. `@serial` in Javadoc is **not** the `java.io.Serial` annotation; it does not appear like `@Serial` before a declaration. Conversely, `@Serial` **does not replace serialized-form documentation**, especially when data must remain compatible with released versions.

**Practical point:** In APIs that need to persist object streams long-term, specifying the serialized form and versioning rules matters more than adding annotations for neatness.

## 13. Security: `@Serial` Does Not Make Native Deserialization Safe

Although Java serialization remains supported, deserializing complex object graphs from **untrusted** sources carries serious risks: gadget chains, object construction side effects, resource exhaustion, or data violating invariants.

**`@Serial` does not do any of the following:**

- It does not authenticate the sender or received bytes.
- It does not block malicious classes from being deserialized.
- It does not limit depth, references, arrays, or object graph size.
- It does not grant reflection access.
- It does not prevent serialization proxies/hooks from being invoked.
- It does not automatically encrypt or sign object stream contents.

### 13.1. Mitigations When the Application Must Deserialize

- Prefer **data with an explicit schema and an appropriate parser** when designing new protocols, rather than sending arbitrary Java object graphs across trust boundaries.
- If forced to read native Java serialization, read only from managed/authorized sources, design class allowlists, and enforce resource limits.
- Java provides `ObjectInputFilter` and deserialization filtering mechanisms; study how to configure filters **appropriate to your application** and target JDK. Filters are **one layer of defense**; they do not replace data-source controls and invariant checks.
- For classes with `readObject`, check invariants and throw `InvalidObjectException` on invalid data.
- Read streams under restricted privileges and resources; monitor metrics, timeouts, and errors suited to the system.

A conceptual example of a resource filter:

```java
import java.io.ObjectInputFilter;

// Illustrates the configuration idea inside a method:
ObjectInputFilter filter =
        ObjectInputFilter.Config.createFilter(
                "maxdepth=5;maxrefs=100;maxarray=1000;!*");
// The pattern above is extremely strict, rejecting every unallowed class;
// do not apply it verbatim to a real application.
```

**This is an illustrative snippet, not a runnable program or production configuration.** Filter patterns must be designed around the actual classes to accept, stream data types, resource ceilings, and environment policies. Having `@Serial` on fields/methods has no direct bearing on whether a filter accepts a class.

### 13.2. Do Not Try to Solve Everything with UID

`serialVersionUID` helps with **serial-form compatibility checking**, not security checksums or tamper-proof unique identifiers. An attacker can craft a stream with a matching UID descriptor; therefore, code review and operations must treat trusted byte sources as far more important than the presence of a UID.

## 14. Process for Adopting `@Serial` in a Codebase

If a project already has classes implementing `Serializable`, a controlled rollout is:

1. **Find the right targets:** Identify classes implementing `Serializable` or `Externalizable`, enums, and records; do not apply blindly to every type.
2. **Check intent:** Is the class actually serialized, or did it implement the interface solely because of a library requirement? Must its binary serialized form be preserved across versions?
3. **Check special UID:** If `serialVersionUID` exists, verify `private static final long` and whether its value governs versioning.
4. **Check `serialPersistentFields`:** If present, verify type `ObjectStreamField[]`, serialized fields configuration, and related read/write mapping.
5. **Check methods:** `writeObject`/`readObject`/`readObjectNoData` must be `private` with the exact signature; `writeReplace`/`readResolve` must have valid signatures and not read/write mismatched formats.
6. **Add `@Serial`:** Only on fields/methods that are genuinely meaningful, not on every ordinary field.
7. **Run compiler lint:** `javac --release 17 -Xlint:serial` or configure the compiler/IDE in your build tool (Maven/Gradle) accordingly.
8. **Do not rely solely on lint:** Review schemas, runtime behavior, enum/record/`Externalizable` special cases, and paths the compiler might not warn about.
9. **Test round-trip:** Serialize a trusted instance, deserialize it, and verify data/invariants appropriately.
10. **Test compatibility:** If older version bytes must be read, maintain controlled stream fixtures and test against newer versions.
11. **Test failure paths:** UID mismatch, missing fields, invalid values, missing libraries/providers, filter class rejections; do not swallow all exceptions.
12. **Audit security:** Are there inbound untrusted streams? Are filters, allowlists, resource limits, and error handling in place?
13. **Document serial form:** Use Javadoc tags when a public compatibility contract is needed.
14. **Do not mis-optimize:** Adding `@Serial` does not speed up serialization or alter the wire format, so do not benchmark before/after as if it were a runtime feature.

### 14.1. Quick Review Checklist

| Question | Expected Outcome |
|---|---|
| Is the annotation on a field/method? | Valid `@Target`, not placed on a class/parameter/constructor. |
| Does `serialVersionUID` have the right type? | `private static final long`. |
| Does `serialPersistentFields` have the right type? | `private static final ObjectStreamField[]`. |
| Does `writeObject` have the right name/parameter/visibility? | `private void writeObject(ObjectOutputStream)`. |
| Does `readObject` have the right signature? | `private void readObject(ObjectInputStream)`. |
| Is `readObjectNoData` used properly? | `private void readObjectNoData()`; not invoked in normal round-trips. |
| Do `writeReplace`/`readResolve` have valid signatures? | No parameters; return appropriate replacement object. |
| Does the class kind need special handling? | Check enum, record, `Externalizable`. |
| Are there compiler warnings? | Run `-Xlint:serial`, review all diagnostics. |
| Does serialized data preserve invariants? | Test old/new data and filter layers as needed. |
| Are business methods accidentally annotated? | Do not put `@Serial` on normal methods. |
| Is the annotation trusted alone for security? | No: need filters, source trust, resource limits. |

## 15. Common Errors

| Statement or Mistake | Why It Is Wrong | How to Fix |
|---|---|---|
| "`@Serial` goes on a `Serializable` class." | Target is only `FIELD`/`METHOD`. | Place on valid special members. |
| "Every instance field should have `@Serial`." | Annotation is not for ordinary fields like `name`, `age`. | Only `serialVersionUID` or `serialPersistentFields`. |
| "`@Serial` marks a class as `Serializable`." | Only `implements Serializable` (or an inherited hierarchy) determines serializability. | Define the type contract separately. |
| "`@Serial` remains visible via runtime reflection." | Retention is `SOURCE`. | Do not use runtime reflection to check for the annotation. |
| "`serialVersionUID` can be `int`." | Java serialization requires the special field to be `long`. | Use `private static final long`. |
| "Having the same UID guarantees reading all old streams." | Compatibility also depends on serial form/hierarchy. | Test actual version compatibility. |
| "`serialPersistentFields` can be `List<ObjectStreamField>`." | Special field requires `ObjectStreamField[]`. | Use exact type and modifiers. |
| "`public writeObject` is a serialization hook." | `writeObject` must be `private`. | Fix signature and run lint/runtime tests. |
| "`readObjectNoData` runs when a field is missing." | It applies when no data exists for a class in the hierarchy. | Distinguish missing class data from a missing field. |
| "`writeReplace` must be `private` like `writeObject`." | Javadoc specifies any-access-modifier. | Use a modifier suited to the design. |
| "`Externalizable.writeExternal` should have `@Serial`." | Not among the seven annotation members. | Use `@Override` for interface methods. |
| "`Externalizable`'s `writeObject` runs on write." | `Externalizable` uses `writeExternal`. | Do not declare ineffective hooks. |
| "Enums can customize serial form with `@Serial`." | Enums have a special protocol and UID 0, ignoring hooks. | Persist codes/names under another schema if needed. |
| "Records read via normal `readObject` hooks." | Records use the canonical constructor. | Validate in the record constructor and read the record spec. |
| "No warnings means certainly correct." | Compilers are only encouraged to check semantic misuse. | Combine lint, code review, and actual tests. |
| "`@SuppressWarnings("serial")` fixes a wrong UID." | It only suppresses warnings, not the serialization contract. | Fix the actual field. |
| "`@Serial` protects object streams from malicious input." | The annotation is not a filter. | Use trusted sources, `ObjectInputFilter`, safe schemas. |

## 16. Self-Check Exercises

### Exercise 1 — Identify Targets

Among class, method, field, constructor, and parameter, which locations does `@Serial` allow syntactically?

**Answer:** Only **field and method**. Semantically, it must be a special serialization member with the proper type/context.

### Exercise 2 — Count Members

How many special members in total are in the `@Serial` list?

**Answer:** **Seven**: two fields (`serialVersionUID`, `serialPersistentFields`) and five methods (`writeObject`, `readObject`, `readObjectNoData`, `writeReplace`, `readResolve`).

### Exercise 3 — Distinguish Ordinary Fields

Is `@Serial private String name;` inside a class implementing `Serializable` valid?

**Answer:** Misused. `name` is an ordinary data field; it may be serialized by the default mechanism, but it is not one of the two special fields that take `@Serial`.

### Exercise 4 — Modifier of `writeObject`

Is `@Serial public void writeObject(ObjectOutputStream out)` invoked by the runtime as a special hook?

**Answer:** Not per the contract. The serialization hook method has a **`private void`** signature; `javac` with `-Xlint:serial` may warn about the wrong modifier.

### Exercise 5 — Role of `serialPersistentFields`

If `serialPersistentFields` is declared as `private static final List<ObjectStreamField>`, the compiler may compile the declaration. Is it treated as a valid special field?

**Answer:** No. The special field's type must be **`ObjectStreamField[]`**, not `List`. The annotation does not change the type or format.

### Exercise 6 — `readObjectNoData`

Does a normal round-trip program for an instance always invoke `readObjectNoData`?

**Answer:** No. This hook is for the case where a class in the hierarchy has no corresponding data segment in the stream.

### Exercise 7 — Externalizable

You need to write an `id` field of an `Externalizable` class. Should you use `@Serial writeObject` or `@Override writeExternal`?

**Answer:** Use **`@Override public void writeExternal(ObjectOutput)`**; read via `@Override readExternal(ObjectInput)`. `@Serial` may be placed on a meaningful UID field, but not on those two interface methods.

### Exercise 8 — Enum

Does adding `@Serial` to `serialVersionUID = 7L` on an enum change the recorded UID?

**Answer:** No. Enums have a fixed UID of **0L**; the declaration is ignored by the serialization mechanism.

### Exercise 9 — Record

A `record implements Serializable` wants to validate its components upon deserialization. Can it rely on `@Serial private readObject` like a regular class?

**Answer:** No. Record deserialization invokes the **canonical constructor**; a special `readObject` is ignored. Enforce invariants in the canonical constructor and consult the record serialization contract.

### Exercise 10 — Runtime Behavior of `@Serial`

If you remove `@Serial` from a properly declared `private void writeObject(ObjectOutputStream)`, does serialization suddenly stop calling the method?

**Answer:** No. The runtime uses the special method's **signature/contract**, without requiring the annotation. However, removing the annotation loses the compiler checking/assistance signal.

### Exercise 11 — Testing with `-Xlint:serial`

The compiler does not warn about a misspelled method `writeObjects`. Can you conclude that method is a valid hook?

**Answer:** No. You must check the name/signature against the spec and test actual runtime behavior. `javac` is not guaranteed to catch all semantic misuse.

### Exercise 12 — Security

A service receives bytes from the Internet and calls `new ObjectInputStream(...).readObject()`. Does adding `@Serial` to the DTO make the data safe?

**Answer:** No. `@Serial` is an annotation for code checking; you must evaluate trust boundaries, filter classes/resources with `ObjectInputFilter` if native serialization is unavoidable, and consider safer schema-based protocols.

## 17. Official Still-Applicable Sources

1. [Java SE 25 — `java.io.Serial`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serial.html): `@Target(METHOD,FIELD)`, `@Retention(SOURCE)`, **two fields and five methods**, semantic misuse cases (non-`Serializable`, enum, `Externalizable`); API **Since 14**.
2. [Java SE 17 — `java.io.Serial`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Serial.html): verifying availability for `javac --release 17` examples.
3. [Java SE 25 — `Serializable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serializable.html): marker interface and meaningful serialization hooks.
4. [Java SE 25 — `Externalizable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Externalizable.html): `writeExternal`/`readExternal` and `public` no-arg constructor.
5. [Java Object Serialization Specification — System Architecture](https://docs.oracle.com/en/java/javase/25/docs/specs/serialization/serial-arch.html): `serialPersistentFields`, writing/reading objects, enum/record differences, and Javadoc serial tags.
6. [Java SE 25 — `ObjectOutputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectOutputStream.html): `defaultWriteObject`, `PutField`, writing custom data.
7. [Java SE 25 — `ObjectInputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectInputStream.html): `defaultReadObject`, `GetField`, reading state, and special cases.
8. [Java SE 25 — `ObjectStreamField`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectStreamField.html): describes elements of `serialPersistentFields`.
9. [Java SE 25 — `ObjectInputFilter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectInputFilter.html): deserialization filtering/control, not a substitute for secure design.
10. [Java SE 25 — `javac` tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-Xlint:serial`, `-Werror`, and compiler warnings.
11. [Java Object Serialization Specification — Versioning](https://docs.oracle.com/en/java/javase/25/docs/specs/serialization/version.html): how serial form/UID interacts with class evolution and compatibility.
12. [Oracle Java Serialization FAQ](https://www.oracle.com/java/technologies/javase/serializationfaq-jsp.html): distinguishing `@serial`, `@serialField`, `@serialData` in Javadoc from source annotations.

**Final takeaway:** `@Serial` **targets only FIELD/METHOD** and semantically applies strictly to the **2 special fields + 5 special methods** of Java Object Serialization in an appropriate class context. It **does not** enable serialization, alter the wire format, fix invalid signatures, or protect input. For `Externalizable`, enums, and records, follow **the protocol specific to that type**; verify with `javac -Xlint:serial` combined with runtime tests and code review, rather than relying on the annotation alone.