# `@Serial`: Annotation Retention Phase and Effect on the Compiler (Java 14+)

## 1. The Problem: Serialization Declarations Are Easy to Miswrite Without Noticing

Java Object Serialization uses fields and methods with **special names and signatures** to determine how objects are written or restored. For example, a class implementing `java.io.Serializable` may declare `serialVersionUID`, `writeObject`, or `readObject`.

A very common mistake is writing a method that looks like a serialization hook, but has the **wrong parameter**:

```java
// Wrong for its intended purpose: ObjectOutputStream will not call this method.
private void writeObject(String text) {
    // ...
}
```

Java still sees this as a valid method named `writeObject`. Therefore, the code compiles even though Java serialization **does not use** that method as a hook. Without real testing, the bug can reach production.

Since **Java 14**, package `java.io` has provided the **`@Serial`** annotation to indicate that a field or method **must be a special member of Java Object Serialization**, enabling the compiler to warn when its structure/meaning is inappropriate:

```java
import java.io.Serial;

@Serial
private static final long serialVersionUID = 1L;
```

This is a **snippet**, not a complete class. This field must be placed inside a class designed to support serialization.

**Lesson goal:** understand `@Retention(SOURCE)`, the difference between source code and bytecode, how the compiler checks `@Target` and the validity of serialization hooks, how to use `-Xlint:serial`/`-Werror`, and why **`@Serial` does not alter serialization behavior at runtime**.

### Version Milestones

- `java.io.Serial` has **`Since: 14`** in the Java 14 and modern Java Javadocs.
- `@Serial` is an **official API**, not a preview feature, incubator module, or legacy API.
- Examples compile with **Java 17+**, without needing `--enable-preview`; the main example is also verified with `javac --release 14`.
- Although Java Object Serialization remains supported, **avoid deserializing untrusted data**: `@Serial` is a code-checking tool, **not a runtime security tool**.

## 2. Official Metadata: `@Target` and `@Retention`

The Javadoc describes the `java.io.Serial` annotation as follows:

```java
@Target({ElementType.METHOD, ElementType.FIELD})
@Retention(RetentionPolicy.SOURCE)
public @interface Serial {
}
```

This is a **minimal representation**, not the full JDK source code. `Serial` is provided by the JDK in the `java.base` module.

| Property | Value | Consequence |
| --- | --- | --- |
| Full name | `java.io.Serial` | Can be imported via `import java.io.Serial;` |
| `@Target` | `METHOD`, `FIELD` | Only placed on methods/fields, not on classes/constructors |
| `@Retention` | `SOURCE` | Present in source, **not retained in `.class` files** |
| First version | Java 14 | `javac --release 13` lacks this API |
| Purpose | Help detect invalid serialization declarations | Compiler/lint can check before runtime |
| Runtime behavior | None from the annotation itself | Java serialization recognizes methods/fields by its own contract |

**Do not confuse `@Serial` with `implements Serializable`.** A class does not become serializable merely because one of its fields has `@Serial`. Conversely, a properly structured `Serializable` class still serializes **even without `@Serial`**, as long as its serialization members are declared correctly.

### Java's Three Retention Levels

| Retention | Exists in `.java` source | Present in `.class` | Readable via standard runtime reflection? |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Yes | **No** | **No** |
| `RetentionPolicy.CLASS` | Yes | Yes | No |
| `RetentionPolicy.RUNTIME` | Yes | Yes | Yes |

`@Serial` has **`SOURCE`** retention: the compiler reads it while processing source, but uses of the annotation **are not written** into bytecode. Annotated fields and methods **are still compiled normally**; only the `@Serial` metadata does not accompany them to runtime.

### Annotation Lifecycle Diagram

```text
.java file containing @Serial
        |
        v
javac parses syntax and models members
        |
        +--- checks location against @Target
        |
        +--- may emit warnings about special fields/hooks
        |    (depends on compiler, lint, version)
        |
        +--- compile-time annotation processors
        |    can observe SOURCE annotations
        v
Emits .class file
        |
        +--- fields and methods remain
        +--- @Serial annotation is GONE
        v
Runtime / reflection / ObjectInputStream
        |
        +--- reflection does not see @Serial on members
        +--- serialization still finds members by
             name, signature, visibility, and its own rules
```

**Conclusion on "when it is retained":** `@Serial` is kept in **source code and compiler analysis**, without existing as a runtime annotation on members. Therefore:

- `field.isAnnotationPresent(Serial.class)` returns **`false`**.
- `method.isAnnotationPresent(Serial.class)` also returns **`false`**.
- `java.io.Serial.class` is still a type loadable from the Java library; **that does not mean** annotation instances on fields/methods are preserved.
- Do not design a runtime framework expecting to read `@Serial` to decide whether a method is a hook.

## 3. Valid Uses of `@Serial` per the Javadoc

The official Javadoc lists **two fields** and **five methods** that are special in Java Object Serialization. Only these declarations, in a context where they are actually effective, should bear `@Serial`.

### Two Special Fields

| Field | Required Structure | Role |
| --- | --- | --- |
| `serialVersionUID` | `private static final long serialVersionUID` | Version ID of the serialized form |
| `serialPersistentFields` | `private static final ObjectStreamField[] serialPersistentFields` | Declares the persistent field set of a custom serialized form |

Valid example with the most common field:

```java
import java.io.Serial;
import java.io.Serializable;

class PaymentRecord implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final long amount;

    PaymentRecord(long amount) {
        this.amount = amount;
    }
}
```

`PaymentRecord.java` compiles when the JDK supports `@Serial`. `amount` is an ordinary data field and **does not need `@Serial`**.

`serialPersistentFields` is less common and must be designed deliberately. **Do not create an empty array just to have another `@Serial` field**: this field affects the serialized form and can cause written data to differ from expectations.

### Five Special Methods

The `@Serial` Javadoc lists these methods:

```java
// Signature snippet; must be placed in an appropriate class to take effect.
@Serial private void writeObject(ObjectOutputStream out)
        throws IOException;

@Serial private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException;

@Serial private void readObjectNoData()
        throws ObjectStreamException;

@Serial Object writeReplace()
        throws ObjectStreamException;

@Serial Object readResolve()
        throws ObjectStreamException;
```

This is an **illustrative list of signatures, NOT a standalone Java file**. The first three hooks require `private` per serialized-form rules; `writeReplace` and `readResolve` allow valid access modifiers per the specification. Signatures must match **name, return type, parameters, and accessibility**; the `throws` clause documents the exceptions typically declared, though it **is not part of determining the JVM method descriptor**.

Purposes:

- `writeObject`: customizes how an object is written, commonly using `out.defaultWriteObject()` combined with extra logic.
- `readObject`: customizes how it is read, commonly using `in.defaultReadObject()` and checking invariants.
- `readObjectNoData`: handles the case where the serialization stream lacks data for a class per the specification.
- `writeReplace`: replaces the object to be written with another object.
- `readResolve`: replaces the object after restoration.

**Only define hooks when truly needed.** For simple data classes, default serialization may already suffice; adding `writeObject`/`readObject` arbitrarily increases the risk of format, logic, and security bugs.

### What Should NOT Be Annotated with `@Serial`?

- Ordinary data fields, such as `private String username;`.
- Helper methods such as `private void validate();`.
- Classes, interfaces, constructors, parameters, local variables: outside `@Target`.
- `writeExternal`/`readExternal` of `Externalizable`: not among the 5 `@Serial` methods.
- Hooks with a similar name but wrong signature, such as `writeObject(String)`.
- Members in a class where the serialization mechanism **does not use** them, such as `serialVersionUID` in an enum.

## 4. How Does the Compiler React? Two Distinct Levels of Checking

### A. Wrong `@Target` Location → Compile Error

`@Target({METHOD,FIELD})` is a Java language constraint. If you put `@Serial` on a class, `javac` rejects it immediately **even without `-Xlint:serial`**:

```java
import java.io.Serial;

@Serial
class WrongTarget {
}
```

On OpenJDK 21 with `javac --release 17`, this example **fails to compile**, with the error:

```text
error: annotation interface not applicable to this kind of declaration
```

This is a **compile error** about annotation placement, not an evaluation of whether the class is `Serializable`.

### B. Valid FIELD/METHOD but Invalid Serialization Structure → Usually a Warning

Example:

```java
import java.io.*;

class WrongSerial implements Serializable {
    @Serial
    private static final int serialVersionUID = 1; // Wrong: int instead of long.

    @Serial
    private void writeObject(String text) { } // Wrong: String parameter.
}
```

Both declarations are still a **FIELD** and a **METHOD**, so they do not violate `@Target`. However, they **do not satisfy the contract** for special members of Java Object Serialization.

**The `@Serial` Javadoc does not guarantee that every invalid declaration causes a compile error.** The documentation says "compilers are encouraged to validate ... and issue a warning." Consequences:

- Some structural errors are caught by `javac` as `[serial]` warnings.
- Detection coverage depends on JDK/compiler and lint settings.
- Semantic mistakes can occur without a compiler warning.
- `@Serial` **does not automatically fix** field types, method signatures, or serialized-form structure.
- "Compiled cleanly" cannot be taken as proof that every serialization hook will run.

### Enabling `-Xlint:serial`

```bash
javac --release 17 -Xlint:serial WrongSerial.java
```

In an OpenJDK 21 test run, the build **returned exit code 0 but emitted warnings** along the lines of:

```text
warning: [serial] serialVersionUID must be of type long in class WrongSerial
warning: [serial] sole parameter of serialization-related method writeObject must have type ObjectOutputStream to be effective rather than type String
```

The lines above show the core warning text, omitting paths/line numbers to stay environment-independent. **Warnings do not fail the build by themselves.**

### Turning Warnings into Build Errors with `-Werror`

```bash
javac --release 17 -Xlint:serial -Werror WrongSerial.java
```

Once `javac` emits a warning, `-Werror` turns the outcome into a **compilation failure**, with a message like:

```text
error: warnings found and -Werror specified
```

`-Werror` performs no additional semantic analysis; it only **promotes already-detected warnings** to errors. It can also affect other warning categories if enabled together.

### `-Xlint:serial` Is Not Only for `@Serial`

The compiler can also warn about **a `Serializable` class missing an explicit `serialVersionUID`**, even if `@Serial` is not used at all:

```java
import java.io.Serializable;

class MissingUid implements Serializable {
    private int value;
}
```

If appropriate for the application's compatibility contract, declaring an explicit UID helps manage serialized-form versions. However, **`@Serial` itself does not generate a UID** and does not replace data-versioning design.

### Do Not Assume the Compiler Catches Every Misuse

The Javadoc clearly distinguishes **the meaning the annotation is intended to express** from **the diagnostics compilers are encouraged to emit**. For example:

```java
import java.io.Serial;

class WrongContext {  // Does not implement Serializable.
    @Serial
    private static final long serialVersionUID = 1L;
}
```

This is a **semantically invalid usage** because the field sits in a non-serializable class. However, when tested with `javac` 21 `-Xlint:serial`, the compiler **emitted no warning for this specific case**. Likewise, `@Serial` on a normal method like `helper()` is not guaranteed to produce a warning.

**Lesson:** `@Serial` is a **compile-time aid**, not a formal verifier that every serialization declaration is valid. Code review and serialize/deserialize testing are still needed.

## 5. Complete Java 17+ Example: `SOURCE` Disappears Yet Hooks Still Run

This program will:

1. Define an `Account` class that `implements Serializable`.
2. Annotate `serialVersionUID`, `writeObject`, and `readObject` with `@Serial`.
3. Serialize an object to an **in-memory** byte array, then deserialize it back.
4. Verify that both serialization hooks were actually invoked.
5. Use reflection to prove `@Serial` is not present on the field/method at runtime.

Create file **`SerialRetentionDemo.java`**:

```java
import java.io.*;

public class SerialRetentionDemo {
    static class Account implements Serializable {
        @Serial
        private static final long serialVersionUID = 42L;

        private final int points;

        static boolean wrote;
        static boolean read;

        Account(int points) {
            this.points = points;
        }

        @Serial
        private void writeObject(ObjectOutputStream out)
                throws IOException {
            wrote = true;
            out.defaultWriteObject();
        }

        @Serial
        private void readObject(ObjectInputStream in)
                throws IOException, ClassNotFoundException {
            in.defaultReadObject();
            read = true;
        }
    }

    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        try (ObjectOutputStream out =
                new ObjectOutputStream(bytes)) {
            out.writeObject(new Account(73));
        }

        Account restored;
        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(bytes.toByteArray()))) {
            restored = (Account) in.readObject();
        }

        boolean fieldVisible = Account.class
                .getDeclaredField("serialVersionUID")
                .isAnnotationPresent(Serial.class);

        boolean methodVisible = Account.class
                .getDeclaredMethod(
                        "writeObject", ObjectOutputStream.class)
                .isAnnotationPresent(Serial.class);

        if (restored.points != 73
                || !Account.wrote || !Account.read
                || fieldVisible || methodVisible) {
            throw new AssertionError(
                    "Serialization or retention mismatch");
        }

        System.out.println("points=" + restored.points);
        System.out.println("writeHookCalled=" + Account.wrote);
        System.out.println("readHookCalled=" + Account.read);
        System.out.println("fieldAnnotationAtRuntime=" + fieldVisible);
        System.out.println("methodAnnotationAtRuntime=" + methodVisible);
    }
}
```

**Compile and run:**

```bash
javac --release 17 -Xlint:serial -encoding UTF-8 SerialRetentionDemo.java
java SerialRetentionDemo
```

**Exact standard output verified on OpenJDK 21:**

```text
points=73
writeHookCalled=true
readHookCalled=true
fieldAnnotationAtRuntime=false
methodAnnotationAtRuntime=false
```

### Why Are Hooks Called Even Though the Annotation Is Absent at Runtime?

`ObjectOutputStream.writeObject` invokes the exact `writeObject(ObjectOutputStream)` method recognized by serialization; `ObjectInputStream.readObject` invokes `readObject(ObjectInputStream)`. They do not need a runtime annotation named `@Serial` to operate.

`wrote` and `read` are updated in the two hooks; `points` is written and restored via `defaultWriteObject`/`defaultReadObject`. The check in the program uses `AssertionError` to prevent printing false success if data or conditions do not hold.

Having `isAnnotationPresent(Serial.class)` return `false` on `serialVersionUID` and `writeObject` is the **expected behavior under `SOURCE` retention**. The field/method still exists in bytecode; only the annotation is not recorded.

**Demo scope:** Serialization and deserialization run strictly on data generated by the program itself. Do not extend this example to reading object streams from the Internet or untrusted files without security controls.

### Inspecting the Classfile with `javap`

You can inspect bytecode details:

```bash
javap -v -p 'SerialRetentionDemo$Account.class'
```

The command uses single quotes so Bash does not expand the `$` character in the nested class name. When checking annotation descriptors, look for `Ljava/io/Serial;`; in the classfile compiled on OpenJDK 21, that descriptor is absent.

**Be careful with string searches:** `java.io.Serializable` contains the substring prefix `java.io.Serial`, so searching for too short a substring can produce a **false positive**. Rely on annotation metadata/descriptors or reflection rather than merely grepping a prefix.

### Java 14 Verification

`SerialRetentionDemo.java` also compiled successfully with:

```bash
javac --release 14 -encoding UTF-8 SerialRetentionDemo.java
```

This confirms the `@Serial` API has existed since target Java 14. The code is written for current Java 17+ and needs no preview flags.

## 6. `Externalizable` and Enum Cases

### `Externalizable` Has Its Own Contract

`java.io.Externalizable` extends `Serializable` but uses:

```java
void writeExternal(ObjectOutput out) throws IOException;
void readExternal(ObjectInput in)
        throws IOException, ClassNotFoundException;
```

These two signatures are the `Externalizable` API, **not in the list of five serialization methods intended for `@Serial`**.

In `Externalizable`, `writeObject`, `readObject`, `readObjectNoData`, and the `serialPersistentFields` field have no effect as they do for ordinary `Serializable` classes. The `@Serial` Javadoc explicitly states not to annotate those ineffective declarations.

**Do not put `@Serial` on `writeExternal`/`readExternal` merely because they relate to serialization.** That reflects a misunderstanding of the annotation's purpose.

### Enums Have a Special Serialization Mechanism

Enums have their own serialized-form rules, with `serialVersionUID` defined as `0L`; many ordinary-class serialization hooks are ignored.

Example of **what not to do**:

```java
import java.io.Serial;

enum WrongEnum {
    A;

    @Serial
    private static final long serialVersionUID = 1L;
}
```

In an OpenJDK 21 test with `-Xlint:serial`, `javac` warned that the `serialVersionUID` field **is not effective in an enum**. Do not add a UID to an enum to handle versioning like a normal class: it will not behave as you expect.

### Syntactically Valid FIELD/METHOD Placement Does Not Mean Semantically Valid

The `@Serial` Javadoc states that using the annotation is semantically invalid when placed on:

- Fields/methods in a non-`Serializable` class.
- Hooks with valid signatures in a class kind where serialization does not use them.
- Hooks in an enum.
- Special methods/fields that are ineffective for `Externalizable`.
- Ordinary methods/fields outside the supported list.

The compiler **may not report all** of these cases. Follow the valid list and understand how the class actually serializes.

## 7. `@Serial` Differs from `@Override` and Javadoc `@serial`

### Comparison with `@Override`

The `@Serial` Javadoc likens it to `@Override` in terms of **marking intent for compiler checking**. However, this is **not a guarantee that both annotations have the same enforcement level**:

| Criterion | `@Override` | `@Serial` |
| --- | --- | --- |
| Marks | Method overriding/implementing a method | Special field/method of Java serialization |
| Retention | `SOURCE` | `SOURCE` |
| Visible via runtime reflection? | No | No |
| Compiler checking | Language override rules | Javadoc encourages checking and semantic warnings |
| Where can it be placed? | Method | `FIELD` or `METHOD` |
| Does removing the annotation change main behavior? | Method still overrides if signature matches | Serialization still follows signature and class contract |

Common point: the annotation aids review and compile-time feedback, **not a runtime switch**.

### Distinguishing `@Serial` from `@serial` in Javadoc

The two spellings **differ**, including capitalization:

- `@Serial`: Java **annotation** in code, read by compiler/lint; package `java.io`.
- `@serial`: **Javadoc tag** in `/** ... */` comments, used to document the serialized form.
- `@serialData`: Javadoc tag describing data written by a serialization method.
- `@serialField`: Javadoc tag related to `serialPersistentFields`.

Example:

```java
import java.io.*;

class Invoice implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    /** @serial Amount in the smallest integer unit. */
    private long minorUnits;
}
```

`@serial` in a comment **does not replace** `@Serial`. It serves documentation generation; the `@Serial` annotation serves declaration checking.

## 8. QA Measures in CI and Code Review

### Compiler Checklist

1. **Right Java 14+ target?** Do not compile source using `@Serial` with `--release` earlier than Java 14.
2. **Right import?** `import java.io.Serial;`, do not declare a custom annotation with the same name in another package.
3. **Right target?** Only `FIELD` or `METHOD`; never on a class/constructor.
4. **Right field?** `serialVersionUID` must be `private static final long`; `serialPersistentFields` if used must have the right type/meaning.
5. **Right hook?** Check name, parameters, return type, modifiers, and class context.
6. **Enable `-Xlint:serial`** in CI to surface serialization warnings, including missing UIDs.
7. **Consider `-Werror`** once the codebase is warning-free and policy is clear.
8. **Do not treat zero warnings as proof of correct logic.** Test actual serialization round-trips.
9. **Do not use runtime reflection to look for `@Serial`** due to `SOURCE` retention.
10. **Test compatibility** if the class has a serialized form persisted across releases.

### Data Quality and Safety Checklist

- Do not use `ObjectInputStream` to deserialize data from untrusted sources.
- When working with serialized data is unavoidable, design **`ObjectInputFilter`** and policies for source/class allowlists/object-graph limits per security guidelines.
- Do not rely on `@Serial` as a substitute for managing compatibility via `serialVersionUID` and the serialized form.
- When modifying a hook or serialized field, write regression tests for data produced by previous versions.
- Do not add unnecessary `writeObject`/`readObject`; custom hooks can introduce risk.
- Log only necessary information; avoid logging sensitive data in serialized payloads or debug output.
- For new protocols/data formats, evaluate safer, transparent, versioned alternatives rather than defaulting to Java native serialization.

## 9. Common Errors and Misconceptions

| Misconception | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| "`@Serial` is stored in `.class`" | `@Retention(SOURCE)` drops the annotation during compilation | Do not expect runtime metadata |
| "Not seeing `@Serial` via reflection is a bug" | That is the expected result | Inspect the actual field/method, not the annotation |
| "`@Serial` automatically enables `Serializable`" | Does not change the interface/class contract | Implement `Serializable` when business logic needs it |
| "Every invalid `@Serial` is a compile error" | Compilers are encouraged to warn, not required for all cases | `-Xlint:serial`, review, tests |
| "`-Werror` finds bugs `javac` did not warn about" | It only promotes existing warnings | Do not skip tests |
| "Put `@Serial` on every instance field" | Only two special fields are valid | Choose the exact fields/methods |
| "An empty `serialPersistentFields` array is always harmless" | It alters the serialized form | Do not add without a design |
| "An `int` UID is still valid" | `serialVersionUID` requires `long` | Use `private static final long` |
| "`writeObject(String)` is a serialization hook" | Invalid signature | `writeObject(ObjectOutputStream)` |
| "`Externalizable.writeExternal` needs `@Serial`" | Not among the five Javadoc-listed methods | Follow the separate `Externalizable` contract |
| "`enum` needs a UID field like ordinary `Serializable` classes" | Enum serialization defines a special UID | Do not add ineffective fields |
| "`@serial` in comments is the Java annotation" | That is a Javadoc tag | Distinguish uppercase `@Serial` |
| "`@Serial` automatically protects deserialization" | Has no runtime security effect | Source trust, filters, resource limits |

## 10. Self-Check Questions

**1. What is the retention policy of `@Serial`?**

`SOURCE`. The annotation exists in source code but is not stored as a runtime annotation in the classfile.

**2. Why does `getDeclaredField(...).isAnnotationPresent(Serial.class)` return `false`?**

Because the annotation is discarded at compile time; the Java member still exists, but the `SOURCE` marker does not.

**3. Can `@Serial` be placed on a class?**

No. It targets only `FIELD` and `METHOD`; placing it on a class is a compile error even without lint enabled.

**4. If `writeObject` takes `String` instead of `ObjectOutputStream`, when might the error be detected?**

During compilation with `-Xlint:serial`, `javac` may emit a warning about an ineffective signature. Runtime serialization will not use the wrong-signature method as a hook.

**5. Does `-Werror` guarantee catching every misuse of `@Serial`?**

No. It only turns existing warnings into build failures; semantic errors that the compiler does not warn about still require code review/testing.

**6. Does `@Serial` make a class automatically implement `Serializable`?**

No. The annotation does not change a class's serialization contract.

**7. What are the two special fields in the `@Serial` list?**

`serialVersionUID` and `serialPersistentFields`, with the appropriate modifiers/types.

**8. Can `@Serial` mark `Externalizable.writeExternal`?**

That is not its intended purpose: that method belongs to the `Externalizable` contract, not among the five serialization hooks described by `@Serial`.

**9. Are `@Serial` and `@serial` the same?**

No. `@Serial` is a Java annotation; `@serial` is a Javadoc tag in comments.

**10. Why does the round-trip example still run the hooks even though the annotation disappears?**

Because Java serialization discovers hooks via name/signature/visibility and class contract, not via a runtime `@Serial` annotation.

## 11. Official Still-Applicable Sources

- [Oracle Java 25 — `java.io.Serial`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serial.html): `SOURCE` retention, `FIELD/METHOD` target, valid declarations, and compiler warning recommendations.
- [Oracle Java 14 — `java.io.Serial`](https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/io/Serial.html): confirms the API has existed since Java 14.
- [Oracle Java 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-Xlint:serial` and `-Werror`.
- [Oracle Java 25 — RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html): `SOURCE`, `CLASS`, `RUNTIME`.
- [Oracle Java 25 — Serializable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serializable.html): contract of serialization-related methods.
- [Java Object Serialization Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/serialization/index.html): serialized-form model, hooks, and limitations.

**Takeaway:** `@Serial` was added in **Java 14**, is a **`SOURCE`** annotation, and is used solely to **assist compile-time checking of serialization declarations**. It **does not exist at runtime**, does not make hooks work by itself, and does not force the compiler to catch every misuse. When Java Object Serialization is needed, combine `@Serial`, `-Xlint:serial`, round-trip testing, and security controls.