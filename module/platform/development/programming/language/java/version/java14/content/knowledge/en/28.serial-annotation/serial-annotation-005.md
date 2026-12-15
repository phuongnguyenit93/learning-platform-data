# Distinguishing `@Serial` from Automatic Runtime Data Mutation

> **Topic:** Java 14 → *Serial Annotation* → **Distinguishing `@Serial` from Automatic Runtime Data Mutation**. The `java.io.Serial` annotation has existed since **Java 14** and remains supported in **Java SE 25**. It serves **compile-time declaration checking**, not a runtime data transformer. This lesson uses **Java 17+** examples and current Java Object Serialization mechanisms, without relying on legacy APIs or preview features.

## 1. Core Conclusion

**`@Serial` does not automatically encrypt, sanitize, normalize, filter, mask, convert types, update, or modify object contents at runtime.** It does not enable serialization on its own, nor does it cause a method to be invoked if that method lacks the signature required by the serialization protocol.

The annotation has the declaration:

~~~java
@Target({ElementType.METHOD, ElementType.FIELD})
@Retention(RetentionPolicy.SOURCE)
public @interface Serial {
}
~~~

This is an **abbreviated description** of the standard definition, not code you need to declare yourself; in your program, import `java.io.Serial` from the JDK. From `@Retention(SOURCE)` follows an important point: **the `@Serial` marker is used at the source/compile level and is not kept as a runtime annotation for reflection to find**.

**Quick Comparison Table:**

| Question | Does `@Serial` do it itself? | What actually decides? |
| --- | --- | --- |
| Marks which declarations are intended to participate in Java serialization? | **Yes**, for the compiler/source-analysis tools | The `@Serial` annotation |
| Helps warn on wrong name/signature/type of certain serialization members? | **Possibly**, depending on compiler and lint settings | Compiler declaration checking, e.g. `javac -Xlint:serial` |
| Makes a class `Serializable`? | **No** | `implements java.io.Serializable` or another mechanism per class kind |
| Decides which fields are saved by default? | **No** | Java Serialization rules: non-`static`, non-`transient`; or valid `serialPersistentFields` |
| Automatically omits tokens/passwords when writing an object? | **No** | Field design, `transient`, custom serialization, keeping secrets out of the stream |
| Automatically invokes or generates `readObject`/`writeObject`? | **No** | Real methods with the **exact signature** and `ObjectInputStream`/`ObjectOutputStream` protocol |
| Automatically normalizes strings with `strip()` on read? | **No** | Code written by the developer inside `readObject` or other logic |
| Automatically chooses a replacement object on serialize/deserialize? | **No** | `writeReplace` / `readResolve` with valid signatures and execution result |
| Automatically increments `serialVersionUID` when the class changes? | **No** | Value of the `serialVersionUID` field or serialization's default UID computation |
| Protects the application from deserializing untrusted data? | **No** | Avoiding untrusted deserialization, `ObjectInputFilter`, and security policies |

**Accurate takeaway:** `@Serial` helps express intent and catch certain mistakes **when writing code**. Actual changes in the byte stream and runtime objects are determined by **the protocol together with declarations/methods that are genuinely effective**.

## 2. Why Is This Annotation Easy to Misunderstand?

Many developers are accustomed to framework annotations that influence runtime processing—for example, annotations inspected by a framework to choose JSON conversion behavior. Seeing `@Serial` placed on `readObject` or `serialVersionUID`, a learner might assume:

> "Thanks to adding `@Serial`, the JVM starts calling the method or transforming the data automatically."

**That is false.** Java Object Serialization already had rules recognizing **special names, modifiers, and signatures** long before. `@Serial` was added so human readers and compiler tools know that a declaration is *intended* for use in the serialization mechanism.

Picture two phases:

~~~text
COMPILE PHASE
    source code
      @Serial private void readObject(...)
        |
        +-- compiler can check name, type, context
        |
        +-- compiles into class file
             (@Serial has SOURCE retention)

RUNTIME PHASE
    ObjectInputStream.readObject()
        |
        +-- protocol looks up genuinely valid methods
        +-- reads data fields
        +-- invokes valid hook if class defines one
        +-- runs exact statements written by the developer
        |
        +-- object is restored / possibly replaced
             NOT due to presence of @Serial
~~~

Even though the annotation is present in source code for compiler checking, the runtime **does not search for `@Serial` on a method** to decide whether to use that method. If you remove the annotation while keeping the method, signature, and logic intact, Java serialization behavior still follows those declarations.

### Comparison with `@Override`

`@Override` helps the compiler verify override intent, but it does not itself create the override relationship at runtime. Similarly, `@Serial` assists in checking serialization-member declaration intent, but **the annotation itself does not trigger serialization or alter the data stream**.

Do not generalize this comparison to "all Java annotations exist only for the compiler." **Other annotations are retained until runtime and processed by frameworks.** The statement "no runtime effect" here applies specifically to **`java.io.Serial`**, per its `RetentionPolicy.SOURCE` definition.

## 3. Which Declarations Are Supported by `@Serial`?

According to the Java SE 25 Javadoc, there are **two fields** and **five methods** related to Java Object Serialization that are intended to be marked with `@Serial`.

### 3.1. Two Special Fields

~~~java
@Serial
private static final long serialVersionUID = 1L;

@Serial
private static final ObjectStreamField[] serialPersistentFields = {
        new ObjectStreamField("name", String.class)
};
~~~

This snippet belongs **inside an appropriate class that `implements Serializable`**, and requires importing `java.io.Serial` and `java.io.ObjectStreamField`. Do not copy these two fields into every class without a real need.

- `serialVersionUID` specifies the **UID used to verify compatibility between the class and the stream**. The actually meaningful type and modifiers are `private static final long`. `@Serial` does not choose `1L`, nor does it auto-increment the version.
- `serialPersistentFields` declares the **set of serialized-form fields** instead of the default field list when used properly with matching mapping logic. It is the `ObjectStreamField[]` array together with serialization methods that can alter the serialized form; the annotation merely marks intent.

**Distinction:** removing `@Serial` alone while keeping valid `serialVersionUID` and `serialPersistentFields` **does not alter the serialization protocol**. Conversely, changing `serialVersionUID` from `1L` to `2L` can make old streams incompatible, **even while `@Serial` stays untouched**.

### 3.2. Five Special Methods

| Method with Expected Signature | Role When Runtime Applies Rules | What Role Does `@Serial` Play? |
| --- | --- | --- |
| `private void writeObject(ObjectOutputStream out) throws IOException` | Writes customized state of the class | Marks/checks declaration; **does not write data itself** |
| `private void readObject(ObjectInputStream in) throws IOException, ClassNotFoundException` | Reads state; may validate or transform data | Marks/checks declaration; **does not invoke if signature is wrong** |
| `private void readObjectNoData() throws ObjectStreamException` | Handles missing data for this class when restoring a class hierarchy | Does not generate default values or invoke arbitrary methods |
| `Object writeReplace() throws ObjectStreamException` | Allows replacing the object written to the stream with another object | Does not choose the replacement object itself |
| `Object readResolve() throws ObjectStreamException` | Can return a replacement object after reading | Does not create singletons or alter object identity itself |

In the table, `ObjectOutputStream`/`ObjectInputStream`/`ObjectStreamException` reside in `java.io`; the table shows **signature templates**, not methods every class is forced to have. For `writeReplace` and `readResolve`, the Javadoc permits **multiple access levels** under specific rules rather than only `private`; do not impose `writeObject`'s modifier rule onto those two methods.

Example of a **real** method that processes data:

~~~java
@Serial
private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    in.defaultReadObject();
    name = name.strip();
}
~~~

This is a **method snippet placed in a class with a `String name` field**, not a standalone runnable file. Trimming leading/trailing whitespace happens because of **the `name = name.strip();` statement written by the developer**, **not** because `@Serial` is present. `in.defaultReadObject()` restores the default serializable fields before the custom logic runs.

**Wrong signatures are not fixed by adding the annotation.** For example, `readObject(String text)` is not the serialization callback expected by `ObjectInputStream`; `@Serial` may help the compiler warn about the mismatch, but it **does not convert `String` into `ObjectInputStream`** or turn it into a valid hook.

## 4. What Does the Runtime Mechanism Actually Do?

### 4.1. A Class Must Participate in Serialization per Java's Rules

~~~java
import java.io.Serializable;
import java.io.Serial;

final class Invoice implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private String customer;
    private int amount;
    private transient String accessToken;
}
~~~

This is an **illustrative compilable class**, without a `main` method. `implements Serializable` marks eligibility to participate in the Java serialization protocol. Merely having `@Serial` on a field or method **does not turn an ordinary class into `Serializable`**.

With default serialization of an ordinary serializable class:

- **Non-`static`, non-`transient` fields** are treated as part of the serialized state per the rules; `customer` and `amount` are examples.
- **`transient` fields** are skipped during default writing; `accessToken` **is not restored from the stream** by the default mechanism.
- **`static` fields** belong to the class rather than per-instance state, so they are not written as instance fields in default serialization.
- After deserialization, an unrestored `transient` field holds its type's default value (e.g., `null` for a reference), unless code logic reassigns it.

**Do not think `@Serial` automatically hides sensitive data.** `transient` is a rule of the default serialized form, not a complete security solution: custom `writeObject` can still explicitly write sensitive data to the stream, so code review is required.

### 4.2. What Makes Data Change When Read?

If a class has a **valid** `readObject` containing:

~~~java
in.defaultReadObject();
name = name.strip();
~~~

then the read object may have `name` stripped of whitespace. Two **separate** things occur:

1. The runtime recognizes the method by the **name, signature, and accessibility** defined by the Java Serialization Specification.
2. The statement `name.strip()` mutates the state after restoration.

`@Serial` may appear on that method so the compiler knows the intent, **but it takes no part in either of those two runtime actions**. Removing the annotation does not delete the `strip()` statement and does not delete the method.

Conversely, if you only declare:

~~~java
@Serial
private static final long serialVersionUID = 1L;
~~~

then no statement says `name` should be trimmed, uppercased, encrypted, or reassigned. The round-trip result of `name` does not spontaneously change just because the UID field is annotated.

### 4.3. Why Is `serialVersionUID` Not a Data-Migration Tool?

`serialVersionUID` participates in **compatibility checking** between the stream's class descriptor and the runtime class; incompatibility can cause `InvalidClassException`. It is **not** a version migration engine:

- It does not automatically map old field names to new ones.
- It does not automatically normalize or update recorded values.
- It does not automatically generate `readObject` to patch schemas.
- It does not guarantee that class structure changes are backward-compatible.

If the serialized form must evolve across versions, design compatibility according to the Java Object Serialization Specification, using special hooks/fields when appropriate or choosing a format with explicit schema/versioning. `@Serial` **only tells the compiler that this is a serialization-related declaration**.

## 5. Complete Runnable Example: With and Without `@Serial` Behave Identically

The following exercise **uses no external files or untrusted data**. It serializes objects into an in-memory `byte[]` and deserializes **bytes created by the program itself**. The goal is to demonstrate a causal relationship:

- Having `@Serial` on `serialVersionUID` without custom `readObject` → `text` **is not automatically trimmed**; `transient` field becomes `null`.
- Having `@Serial` on `readObject` with `strip()` code → string is trimmed because of the actual code.
- **Removing `@Serial` from `readObject` while keeping the exact signature and `strip()` code** → runtime result **is still trimmed identically**.
- Reflection cannot find `@Serial` at runtime because retention is `SOURCE`.

**Single file: `SerialBehaviorDemo.java`**

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serial;
import java.io.Serializable;

public class SerialBehaviorDemo {
    private static final class Plain implements Serializable {
        @Serial
        private static final long serialVersionUID = 1L;
        private final String text;
        private transient String token;

        Plain(String text, String token) {
            this.text = text;
            this.token = token;
        }
    }

    private static final class MarkedHook implements Serializable {
        @Serial
        private static final long serialVersionUID = 1L;
        private String text;

        MarkedHook(String text) {
            this.text = text;
        }

        @Serial
        private void readObject(ObjectInputStream in)
                throws IOException, ClassNotFoundException {
            in.defaultReadObject();
            text = text.strip();
        }
    }

    private static final class UnmarkedHook implements Serializable {
        @Serial
        private static final long serialVersionUID = 1L;
        private String text;

        UnmarkedHook(String text) {
            this.text = text;
        }

        // Exact signature, but WITHOUT @Serial.
        private void readObject(ObjectInputStream in)
                throws IOException, ClassNotFoundException {
            in.defaultReadObject();
            text = text.strip();
        }
    }

    private static Object roundTrip(Object value)
            throws IOException, ClassNotFoundException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        try (ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(value);
        }

        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(bytes.toByteArray()))) {
            return in.readObject();
        }
    }

    public static void main(String[] args) throws Exception {
        Plain plain = (Plain) roundTrip(
                new Plain("  An  ", "token"));

        MarkedHook marked = (MarkedHook) roundTrip(
                new MarkedHook("  An  "));

        UnmarkedHook unmarked = (UnmarkedHook) roundTrip(
                new UnmarkedHook("  An  "));

        System.out.println("plain=[" + plain.text + "]");
        System.out.println("transientToken=" + plain.token);
        System.out.println("markedHook=[" + marked.text + "]");
        System.out.println("unmarkedHook=[" + unmarked.text + "]");
        System.out.println("annotationVisibleAtRuntime=" +
                Plain.class.getDeclaredField("serialVersionUID")
                        .isAnnotationPresent(Serial.class));
    }
}
~~~

**Compile and run with JDK 17 or later:**

~~~bash
javac --release 17 -encoding UTF-8 SerialBehaviorDemo.java
java SerialBehaviorDemo
~~~

**Exact stdout verified on JDK 24:**

~~~text
plain=[  An  ]
transientToken=null
markedHook=[An]
unmarkedHook=[An]
annotationVisibleAtRuntime=false
~~~

### 5.1. Explaining Each Output Line

**`plain=[  An  ]`:** `Plain` has `@Serial` on `serialVersionUID`, but no method transforming `text`. The string value keeps **both leading and trailing spaces** after the round-trip.

**`transientToken=null`:** field `token` is not written by default serialization because it is declared `transient`. That mechanism is completely unrelated to `@Serial`. If you remove `transient` and change nothing else, the field can become part of the default serialized state (unless the class defines a custom serialized form).

**`markedHook=[An]`:** `MarkedHook` has a valid `readObject`; after `in.defaultReadObject()`, the program calls `text.strip()`. Becoming `An` is the effect of the **method body**.

**`unmarkedHook=[An]`:** `UnmarkedHook` has the **same method signature and logic**, only without `@Serial`. The runtime still invokes the hook and trims identically. This is direct proof that the annotation **is not an execution switch**.

**`annotationVisibleAtRuntime=false`:** reflection on the field that had `@Serial` in source **cannot see this annotation**, because `java.io.Serial` has `SOURCE` retention. That does not prove the serialization field/method is absent—only that the annotation is not kept for runtime reflection.

### 5.2. What the Example Does NOT Prove

- `MarkedHook` and `UnmarkedHook` have **different class names**, so do **not** infer that the two byte streams of two differently named classes are byte-for-byte identical.
- Do not infer that every `Serializable` class should write a custom `readObject`; default serialization is simpler when no special behavior is needed.
- Do not use this example as a recipe for deserializing network/user data: `ObjectInputStream` reading untrusted data carries security risks and must be avoided or strictly controlled.
- Do not conclude that Java serialization data is generally suitable for public APIs, JSON, cross-service messaging, or long-term persisted schemas.

**The test proves behavioral equivalence regarding `strip()`, not identical stream formats across different class names.**

## 6. How Does the Compiler Help When `@Serial` Is Present?

This annotation was added to assist **declaration checking** in the spirit of `@Override`, especially because Java serialization relies on **special methods** rarely invoked directly from code. If miswritten:

~~~java
import java.io.Serial;
import java.io.Serializable;

class BadSerialDeclaration implements Serializable {
    @Serial
    private static final int serialVersionUID = 1;

    @Serial
    private void readObject(String text) {
    }
}
~~~

This is an **intentionally wrong example**, **not to be copied into production**. It has at least two issues:

1. `serialVersionUID` must have type `long`, not `int`. A wrongly typed field does not become the special UID merely because of the annotation.
2. `readObject(String)` is not the special `readObject(ObjectInputStream)`. Java serialization does not use this method to restore state, even with `@Serial`.

On JDK 24, running:

~~~bash
javac --release 17 -Xlint:serial BadSerialDeclaration.java
~~~

emits **two warnings** about the UID not having type `long` and `readObject`'s parameter not being `ObjectInputStream`. **The exit code of the test compile is 0** — these are warnings, not mandatory build-blocking errors. Exact diagnostic wording and checking depth vary by JDK/compiler.

**Distinguish three things:**

- The `@Serial` Javadoc **encourages** compilers to verify whether the annotation is on a valid field/method and context. Do not assume every compiler catches every mistake.
- `-Xlint:serial` can surface additional serialization warnings, such as a `Serializable` class missing a UID. It is neither a runtime test tool nor a security tool.
- If a project requires zero-warning lint, a strict CI policy (such as `-Werror` per your tooling) can be combined, but first read and fix the root cause rather than suppressing warnings blindly.

**Important:** the broken code above can still **compile and run** with default serialization behavior; that further shows `@Serial` **does not make the runtime recognize invalid declarations**.

## 7. When Does Data Actually Change? Table of Causes

| Source Change | Can Change Runtime / Serialized Form? | Why |
| --- | --- | --- |
| Adding/removing `@Serial` alone on an already valid declaration | **No**, the annotation itself does not change the protocol | `SOURCE` retention, compiler-level intent |
| Adding `implements Serializable` to an eligible class | **Yes** | Class joins the Java serialization protocol |
| Making a regular field `transient` | **Yes** | Default serialized fields change |
| Making an instance field `static` | **Yes** | `static` fields are excluded from default instance state |
| Adding a validly signatured `readObject` with field-mutating code | **Yes** | Runtime calls hook; body code mutates state |
| Changing logic inside `readObject` while keeping `@Serial` | **Yes** | Executed logic differs |
| Removing `@Serial` while keeping a valid `readObject` method | **No**, considering only the annotation | Hook still has the right name/signature |
| Changing `serialVersionUID` | **Can** change ability to read old streams | Class descriptor compatibility check |
| Changing valid `serialPersistentFields` | **Yes** | Serialized fields list can differ |
| Adding valid `writeReplace`/`readResolve` | **Yes** | Can substitute the object written/read |
| Changing only comments or Javadoc `@serial` | Does not alter runtime serialization | Documentation/descriptive metadata, not a hook |
| Modifying a `record` class | Can alter the record's serialized form | Record protocol has its own rules, not driven by `@Serial` |

**Useful review question:** "If I remove only the `@Serial` annotation and leave everything else untouched, will serialization behavior change?" With `java.io.Serial`, **no**. If there is a difference, investigate what other code or build change happened rather than blaming the annotation.

## 8. Do Not Confuse `@Serial` with Similar Names

### 8.1. `@Serial` (Annotation) vs. `@serial` (Javadoc Tag)

Two different syntaxes:

~~~java
/**
 * User-visible display name.
 * @serial Stored name exactly as provided.
 */
private String name;

@Serial
private static final long serialVersionUID = 1L;
~~~

This snippet sits inside a serializable class that imports `java.io.Serial`.

- `@Serial` with **uppercase S**, preceding a declaration, is understood by the Java compiler as the `java.io.Serial` annotation type.
- `@serial` with **lowercase s**, inside a **Javadoc comment**, documents the serialized form; the `javadoc` tool can use it when generating serialized-form documentation.
- Neither **automatically transforms field values**, and they serve two different purposes: **declaration checking** and **documentation**.

### 8.2. `@Serial` vs. JSON Framework Serialization

A JSON framework may use runtime-retained annotations or its own configuration to rename properties, ignore fields, format dates, and so on. `java.io.Serial` is **not** an annotation for Jackson, Gson, JPA, or a JSON encoding mechanism.

For example:

~~~text
Java Object Serialization:
    Serializable + ObjectOutputStream/ObjectInputStream
    + writeObject/readObject/serialPersistentFields/serialVersionUID
    + @Serial is a compiler-assisting marker

JSON serialization:
    JSON library and value model, configuration, mapping rules
    + @Serial does not decide JSON properties
~~~

A class with `@Serial` is not automatically serialized to JSON under any special rules. To define a JSON contract, use the serializer/schema and configuration suited to the library your project uses.

### 8.3. `Serializable` (Interface) vs. `@Serial` (Annotation)

~~~java
final class Data implements java.io.Serializable {
    @java.io.Serial
    private static final long serialVersionUID = 1L;
}
~~~

- `Serializable` is a **marker interface**, meaningful at runtime for Java serialization.
- `@Serial` is a **source annotation** for checking and expressing the role of special fields/methods.
- A non-serializable class with only `@Serial` does not become serializable.
- A class already implementing `Serializable` still works **without `@Serial`**; however, using the annotation in the right places makes code clearer and catches errors earlier.

## 9. Special Cases Still Relevant Today

### 9.1. `Externalizable`

`java.io.Externalizable` **extends `Serializable`**, but its protocol uses `writeExternal(ObjectOutput)` and `readExternal(ObjectInput)` along with constructor requirements. These methods are **not** among the five special methods for `@Serial` listed in the Javadoc table.

According to the `java.io.Serial` Javadoc, in an `Externalizable` class, declarations of `writeObject`, `readObject`, `readObjectNoData`, and `serialPersistentFields` **are not used by its protocol**. Annotating those ineffective declarations is semantically wrong; do not think `@Serial` brings them back into play.

If `Externalizable` is needed, understand the full protocol, public no-arg constructor requirement, and data risks; it is **not** a shortcut for automatic data sanitization.

### 9.2. `enum`

Java enums have a special serialization mechanism. According to the Javadoc, a `serialVersionUID` declared by an enum **does not govern versioning like an ordinary serializable class**; enums have a fixed UID of `0L`. Special serialization methods `writeObject`/`readObject`/`readObjectNoData`/`writeReplace`/`readResolve` in an enum **are not used** as in regular classes.

Putting `@Serial` on an ineffective declaration **cannot make an enum change its serialization protocol**. To understand how enum values are restored, consult the enum section of the Java Serialization Specification rather than applying ordinary-class rules.

### 9.3. `record` Implementing `Serializable`

**Records** have their own serialization protocol stabilized in modern Java. Record components define the data; during deserialization, the **canonical constructor** is invoked to instantiate the record. Methods `writeObject`, `readObject`, and `readObjectNoData` defined on a record **are ignored**, as is `serialPersistentFields`; however, `writeReplace` and `readResolve` can still participate under applicable rules.

Thus, even a syntactically valid `@Serial` source annotation **does not turn methods ignored by record serialization into active hooks**. If a record needs input validation, enforce invariants in its constructor and understand the current record/serialization protocol thoroughly.

### 9.4. Nested Classes and Version Evolution

When using Java serialization on nested/inner classes, pay attention to limitations of non-`static` inner classes, enclosing instance structures, and compatibility. Do not treat adding `@Serial` as a fix for class evolution, UID, or serialized-state bugs. When long-term data storage is required, plan versioning and test reading old data.

## 10. Common Reasoning Errors

| Misconception | Reality | How to Verify |
| --- | --- | --- |
| "`@Serial` encrypts the field automatically." | The annotation does not encrypt content. | Read source and round-trip a sample object. |
| "Having `@Serial` makes the class `Serializable`." | Requires its own serializability mechanism. | Check `implements` and test `ObjectOutputStream`. |
| "Adding `@Serial` to `readObject` makes the runtime start calling it." | Runtime calls it because the signature is valid, not due to the annotation. | Use the `MarkedHook`/`UnmarkedHook` demo. |
| "Removing `@Serial` stops the hook from running." | The hook still runs if the signature remains valid. | Compare output of both classes in the example. |
| "`@Serial` removes passwords from the stream." | Default serial fields and writing code decide. | Use `transient`/data minimization; review custom hooks. |
| "`serialVersionUID` transforms data to the new version." | UID primarily checks compatibility. | Test reading streams across class versions. |
| "`@Serial` appears when reflection inspects annotations at runtime." | `SOURCE` retention; not stored in classfile. | `isAnnotationPresent(Serial.class) == false`. |
| "The compiler definitely errors if `@Serial` is misused." | Javadoc encourages checking/warnings; policy varies by compiler/options. | Run `javac -Xlint:serial`, observe diagnostics. |
| "`@Serial` replaces `@serial` in Javadoc." | One is an annotation; the other is a documentation tag. | Inspect Java source and serialized-form docs. |
| "`@Serial` controls JSON/JPA mapping." | Unrelated to those frameworks. | Check serializer/framework configuration. |
| "With `@Serial`, `ObjectInputStream` is safe for unknown data." | Deserializing untrusted input carries severe risk. | Avoid untrusted input; design filters/data policies. |
| "Adding `@Serial` to a record/enum method makes it work." | Records and enums have special serialization rules. | Check the spec and test the specific type. |
| "Every `static` or `transient` field gets written just because of the annotation." | Default protocol does not write them as instance state. | Round-trip, inspect bytes/state and custom hooks. |

## 11. Security Principles When Using Java Object Serialization

**`@Serial` is not a security tool.** Java Object Serialization can reconstruct object graphs, load classes, and trigger corresponding callbacks during deserialization. **Reading untrusted byte streams with `ObjectInputStream` carries major risks** and should not be the default choice for messages from users or untrusted services.

Measures to consider:

1. **Avoid native deserialization for untrusted data** whenever possible; use a data format with an explicit schema and an appropriate parser.
2. If a system must use Java serialization, apply an appropriate **`ObjectInputFilter`** to restrict classes, graph depth, reference count, and array/stream sizes; use stream-specific or JVM-wide filters per your architecture.
3. Enforce resource limits and business authentication/authorization; **filters do not automatically make all logic safe**.
4. Do not embed secrets in streams; `transient` helps default serialization skip a field, but custom hooks must still be reviewed.
5. Do not believe the `@Serial` annotation sanitizes, validates, encrypts, or blocks gadget attacks.
6. Write tests reading old data and checking object invariants after deserialization when the serial form is a real contract.

**Important:** the `roundTrip` example in Section 5 deserializes only **bytes freshly generated by the program itself in memory**, to teach the API. Do not turn that snippet into an endpoint reading arbitrary network bytes simply because it compiles and runs.

## 12. Code Review and CI Checklist

- [ ] The class is actually `Serializable` if using Java Object Serialization; `@Serial` does not replace the marker interface.
- [ ] `@Serial` is placed only on Java-defined serialization-related fields/methods with the exact signature and context.
- [ ] `serialVersionUID`, when declared, is `private static final long` with a value chosen by the team per compatibility policy.
- [ ] `serialPersistentFields`, if used, has the exact type and matching mapping logic.
- [ ] `writeObject`, `readObject`, `readObjectNoData` have exact signatures; `readResolve`/`writeReplace` follow their contract.
- [ ] Do not confuse a `SOURCE` annotation with a runtime serialization hook.
- [ ] Every state transformation has **explicit code statements and tests**, not just an annotation.
- [ ] `transient`/`static` fields follow default serialization rules properly.
- [ ] Test both **annotated hooks and unannotated hooks** if demonstrating that the source annotation creates no runtime behavior.
- [ ] Compile with `-Xlint:serial` on a pinned JDK/toolchain; inspect and resolve necessary warnings.
- [ ] Do not write tests that depend on exact wording from one specific `javac` version.
- [ ] Do not apply ordinary-class rules mechanically to enums, `Externalizable`, or records.
- [ ] For untrusted data, restrict or avoid Java native deserialization; use `ObjectInputFilter` and permission/resource checks when unavoidable.
- [ ] Document the serialized form if it is a compatibility contract, rather than relying solely on adding `@Serial`.

## 13. Practice Exercises

1. Run `SerialBehaviorDemo` on JDK 17+ and explain the real cause of **each** stdout line.
2. Remove `@Serial` from `MarkedHook.readObject` without changing the signature/body. Predict and verify the runtime result.
3. Remove `text = text.strip();` while keeping `@Serial`. How does `text` change? Why?
4. Remove `transient` from `Plain.token`. On round-trip, is `token` restored? Is the `@Serial` annotation involved?
5. Use reflection to check whether `Plain.serialVersionUID` has `@Serial` at runtime. Why does `false` match the Javadoc?
6. Compile `BadSerialDeclaration.java` with `-Xlint:serial`, distinguishing compile-time warnings from which hooks the serialization runtime will actually recognize.
7. Change `serialVersionUID` and try reading previously saved data. Distinguish **compatibility checking** from **data migration**.
8. Write a `Serializable` class with `writeObject`/`readObject` to write and read a value in a custom format. Then remove `@Serial` and verify the same logic still works.
9. Describe the difference between a valid `serialPersistentFields` field and the `@Serial` placed on it.
10. Explain how to handle untrusted data if an application must read a Java serialized stream. Why does `@Serial` alone not help?
11. Why is `@serial` in Javadoc not `@Serial` in Java code? Find an example of documenting a serialized form.
12. Compare an ordinary class with a `record implements Serializable`: why shouldn't `@Serial` be used to "activate" `readObject` on a record?

## 14. Official Still-Applicable Documentation

- [Oracle Java SE 25 – `java.io.Serial`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serial.html): `METHOD/FIELD` scope, `Retention(SOURCE)`, two serialization-related fields and five methods, encouraging compiler warnings for invalid declarations.
- [Oracle Java SE 25 – `Serializable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serializable.html): meaning of the marker interface and special serialization methods.
- [Oracle Java SE 25 – `ObjectInputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectInputStream.html): default deserialization, `readObject`, and security warnings when reading untrusted data.
- [Oracle Java SE 25 – `ObjectOutputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectOutputStream.html): writing state and custom protocols with `writeObject`.
- [Oracle Java SE 25 – Java Object Serialization Specification, System Architecture](https://docs.oracle.com/en/java/javase/25/docs/specs/serialization/serial-arch.html): `serialPersistentFields`, special methods, enum and record rules.
- [Oracle Java SE 25 – `ObjectInputFilter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectInputFilter.html): filtering classes and limiting resources during deserialization.
- [Oracle Java SE 25 – `javac` manual](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-Xlint:serial` and warning-control options.

**Takeaway:** **`@Serial` is a source-code marker helping the compiler recognize serialization-related declarations.** It **does not mutate runtime data**. If data changes after serialize/deserialize, look at **`transient`, serialized fields, `serialVersionUID` compatibility, custom `writeObject`/`readObject`, `writeReplace`/`readResolve`, or application logic**. Those are the components that determine behavior.