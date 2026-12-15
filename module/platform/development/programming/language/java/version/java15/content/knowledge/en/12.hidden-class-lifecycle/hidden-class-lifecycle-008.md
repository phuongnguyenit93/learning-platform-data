# Limits of Persisting and Restoring Objects Based on Hidden Class Names (Java 15+)

## Objectives

Understand why a **hidden class** can be created and used normally inside a running JVM, yet **cannot be restored merely by saving the class name**. Distinguish retaining references to an object/`Class` while running from persisting data to read in another run; know the limits of **Class.getName()**, **Class.forName(...)**, **ClassLoader.loadClass(...)**, and default **Java serialization**; and apply the solution of **persisting state under a stable schema**, then recreating objects at runtime if needed.

Hidden classes were introduced in **Java 15** via **MethodHandles.Lookup.defineHiddenClass(...)** and remain supported in **Java 17+**. The naming and lookup limitations covered here are current behavior, not an outdated JVM quirk.

## 1. Core problem: the display name is not a durable identifier

An ordinary class file has a **binary name** (for example **demo.Message**); source code and many tools can use that name to ask a class loader to find the class. For a hidden class, the JVM **does not publish a binary name for nominal lookup**.

A hidden class is created from bytecode via:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup()
        .defineHiddenClass(classBytes, true);
Class<?> hiddenClass = lookup.lookupClass();
~~~

This is an **illustrative snippet**, not a standalone runnable program: `classBytes` must be a `byte[]` of a valid class file in the same package as the lookup class; appropriate `Lookup` privileges are required and related errors/exceptions must be handled.

For a hidden class:

- **hiddenClass.isHidden()** returns **true**.
- **hiddenClass.getName()** returns a runtime-descriptive name shaped roughly like **original name + "/" + JVM-assigned suffix**. The **/** character makes the result **not a binary name**.
- **Class.forName(hiddenClass.getName())** cannot find that hidden class.
- **ClassLoader.loadClass(hiddenClass.getName())** also cannot find it via name-based class loading.
- **hiddenClass.getCanonicalName()** returns **null**; **hiddenClass.describeConstable()** cannot produce a nominal descriptor (returns an empty `Optional`).
- Once you hold **Class<?>**, **MethodHandles.Lookup**, or an **instance** of the hidden class, the program can still work with it under valid privileges.

**Therefore, `getName()` is useful for observation/debugging, not as a restoration key or storage ID.** Do not write the `getName()` string to a database intending to call `Class.forName(...)` to reconstruct the data type after an application restart.

## 2. Same bytecode does not mean the same runtime class

Each successful call to **defineHiddenClass(...)** causes the JVM to define **a new runtime `Class`**. Calling it twice with the **same `byte[]`** does not merge them into a shared type:

~~~java
Class<?> first = lookup.defineHiddenClass(bytes, true).lookupClass();
Class<?> second = lookup.defineHiddenClass(bytes, true).lookupClass();

System.out.println(first == second); // false
~~~

This is an illustrative snippet inside a method that already has **lookup** and **bytes**, assuming valid bytecode and `Lookup`.

**Reason:** class identity in the JVM is not "having identical bytes in the class file." A new hidden class defined by the JVM is a distinct entity from the previous hidden class. If identical bytes generate two classes implementing the same interface, objects of both can be handled through that interface, yet **their concrete runtime types are different**.

This affects:

- **Caches keyed by `Class<?>`**: a cache entry tied to an old hidden `Class` does not automatically apply to a new hidden `Class`.
- **Static state**: each hidden `Class` has its own set of static fields.
- **Reflection/MethodHandle**: a handle or `Constructor` from the old class does not automatically become a handle for the new class.
- **Logging and saving names**: different runtime name strings do not prove two classes have different behavior; conversely, using the same bytecode template does not guarantee the same `Class` identity.
- **Restoration after restart**: once the JVM exits, `Class` objects and runtime references no longer exist to be reused.

An application-managed **business ID** such as **"message-v1"** or **"pricing-rule-v2"** is much more suitable than a runtime name if you need to persist an object kind or handler type.

## 3. Connection to lifecycle and class unloading

Hidden classes are designed to be useful for dynamically generated runtime helper classes that do not need to publish a name for external lookup. By default, a hidden class **can be unloaded** even while the class loader that defined it is still retained, if no suitable references keep the class alive.

The **MethodHandles.Lookup.ClassOption.STRONG** option can request a strong relationship with the class loader. However:

1. **There is no guaranteed unloading timestamp**: the JVM/GC decides based on rules and reference state.
2. **`STRONG` does not give a hidden class a binary name**: it does not make `Class.forName` or `ClassLoader.loadClass` able to find the hidden class.
3. **Keeping `Class<?>` or an instance in a registry** enables accessing the class while **the same JVM is running**; a registry is not durable storage across restarts.
4. **Regenerating a class does not resurrect the old class's identity**: it only creates a new class with equivalent behavior when bytes and environment match.

In other words, **in-memory lifecycle management** and **durable data persistence** are two separate concerns. Do not treat class lifecycle options as an object-restoration mechanism after the JVM stops.

## 4. Limitations of persistence based on class names

Suppose a legacy system saves two fields:

~~~text
className = "com.example.GeneratedTask/0x0000000800abcd00"
payload   = "Hello"
~~~

This is only **illustrative data**; the suffix is not a stable class name.

If on read it uses:

~~~java
Class<?> type = Class.forName(savedClassName);
~~~

then with **savedClassName being the runtime name of a hidden class**, the operation cannot find that class. This happens **even within the same JVM** when looking up by that name—without waiting for the class to be GC'd or restarting.

### Why not "fix" it by stripping the `/...` suffix?

Stripping the suffix may yield the binary name recorded in the **original class file**; it does **not** become a name to find the defined hidden class again. If an ordinary class containing similar bytecode happens to exist on the classpath, `Class.forName` may find **that ordinary class**, which is still a **different `Class`** from the hidden class.

### Why not also save the bytecode and treat it as the same object?

Saving bytecode can help **recreate a new class definition** provided valid bytecode, `Lookup` privileges, package, class-file version, and runtime dependencies are guaranteed. However:

- Bytecode is **not the state of an instance**: an object's field data must be persisted separately.
- The recreated hidden class is a **new `Class`** and cannot preserve the old runtime identity.
- Redefining bytes depends on JVM version and environment compatibility.
- Input bytecode must be treated as potentially risky executable code; **never load untrusted bytecode** with high `Lookup` privileges.

Hence, saving bytecode and state is a **custom deployment/restoration mechanism**, not a name-based lookup, and is not recommended for ordinary business data when a stable DTO/schema can be used.

## 5. Can default Java serialization solve this?

**Do not treat `Serializable` + default `ObjectOutputStream`/`ObjectInputStream` as a solution for restoring hidden classes.**

A hidden class **can implement `java.io.Serializable`**, and with appropriate fields/conditions, **`ObjectOutputStream.writeObject(...)` can write** the instance to a byte stream. However, the default **`ObjectInputStream.resolveClass(...)`** mechanism must look up the **corresponding `Class` by name** in the stream, essentially using **`Class.forName(...)`**. A hidden class cannot be found by that name, so reading it back via the default mechanism **does not work like an ordinary class**.

In the example in section 7, writing the hidden class object succeeds, yet **`ObjectInputStream.readObject()`** inside the same JVM throws **`ClassNotFoundException`**. This is not merely because the application wasn't redeployed; the error stems from the non-nominal lookup nature of hidden classes.

**Distinguish several cases:**

| Case | Expected behavior |
| --- | --- |
| Ordinary class **implements `Serializable`**, compatible version and classpath | Can be written/read with default serialization under the Java serialization contract |
| Hidden class **does not** implement `Serializable` | Writing the object directly with `ObjectOutputStream` typically throws **`NotSerializableException`** |
| Hidden class **implements `Serializable`** with serializable state | Can be written to a stream, yet **default restoration cannot find the hidden class by name** |
| Saving **`Class.getName()`** of a hidden class | Cannot be reused as a **`Class.forName`** key |
| Writing a custom serialization alternative using **DTO/proxy/stable type ID** | Can restore data or create a new runtime object by design, **without preserving the old `Class` identity** |

**`serialVersionUID` is not a fix**: it helps check version compatibility of a serializable class recognized by Java serialization, but it does not turn a hidden class name into a lookable binary name.

A custom design can use **`writeReplace`** to replace the hidden object with a **serialization proxy** of an ordinary class, then use corresponding read logic to restore data or invoke a factory. However, that requires a stable storage contract, version checks, and security management; you cannot simply add `Serializable` and expect a default round-trip.

**Security:** deserializing untrusted Java data carries risks. Do not use `ObjectInputStream` indiscriminately on user-submitted data; prefer data formats with explicit schemas, enforcing type, size, and access controls.

## 6. Proper design: persist data, not runtime class names

For a system needing durable state persistence, choose a **schema independent of generated classes**, for example:

~~~text
version = 1
kind    = "message"
text    = "Hello"
~~~

At write time:

1. Read the **business state to persist** from the object via an explicit interface or API.
2. Convert it into a **DTO/snapshot** containing stable fields and a **schema version**.
3. Write the DTO using a specified format: JSON, CBOR, Protocol Buffers, or a strictly managed custom binary format.
4. Do not record **`hiddenClass.getName()`** as mandatory information for decoding.

At read time:

1. Read the data, validating **version**, **kind**, types, and size limits.
2. Migrate older schemas if supported migrations exist.
3. Construct a **DTO/named object** from the data; or if a dynamically generated runtime class is genuinely needed, invoke a **deployed factory** to create a new hidden class.
4. Restore valid state without relying on the runtime name or `Class` identity from a previous run.

If the goal is solely persisting data, recreating a hidden class is **not mandatory**. You can restore an ordinary object or DTO directly. If the system truly needs runtime code generation, the factory creates a new class **from current definitions/configurations**, then accepts the decoded payload.

**Durable identifiers should be business-managed**, not `Class.getName()` of a hidden class incidentally generated by the JVM.

## 7. Complete Java 17+ example: persisting a snapshot and recreating an object

The following program verifies all the main points:

- Defines a hidden class from valid bytecode of a template class **Template**.
- Creates two hidden classes from the same bytecode, obtaining two distinct `Class` objects.
- Confirms **`Class.forName`** cannot find the hidden class via `getName()`.
- Makes `Template` **implement `Serializable`**; writes the hidden object via `ObjectOutputStream` and then tries default deserialization, observing **`ClassNotFoundException`**.
- Persists **version/kind/text** using **`DataOutputStream`** (data independent of class name), reads it back via `DataInputStream`, and creates a **new hidden instance** from the factory.

Save to **HiddenRestoreDemo.java**:

~~~java
import java.io.*;
import java.lang.invoke.MethodHandles;
import java.nio.charset.StandardCharsets;

public class HiddenRestoreDemo {
    public interface MessageView {
        String text();
    }

    public static class Template implements MessageView, Serializable {
        @Serial private static final long serialVersionUID = 1L;
        private final String text;

        public Template(String text) {
            this.text = text;
        }

        public String text() {
            return text;
        }
    }

    public record Snapshot(int version, String kind, String text) {}

    private static byte[] templateBytes() throws IOException {
        try (InputStream in = HiddenRestoreDemo.class
                .getResourceAsStream("HiddenRestoreDemo$Template.class")) {
            if (in == null) {
                throw new IOException("Missing Template.class");
            }
            return in.readAllBytes();
        }
    }

    private static MessageView newHidden(String text) throws Exception {
        Class<?> type = MethodHandles.lookup()
                .defineHiddenClass(templateBytes(), true).lookupClass();
        return (MessageView) type.getConstructor(String.class).newInstance(text);
    }

    private static byte[] persist(Snapshot data) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(data.version());
            out.writeUTF(data.kind());
            out.writeUTF(data.text());
        }
        return buffer.toByteArray();
    }

    private static Snapshot restore(byte[] bytes) throws IOException {
        try (DataInputStream in =
                new DataInputStream(new ByteArrayInputStream(bytes))) {
            int version = in.readInt();
            String kind = in.readUTF();
            String text = in.readUTF();
            if (version != 1 || !kind.equals("message")) {
                throw new IOException("Unsupported schema");
            }
            return new Snapshot(version, kind, text);
        }
    }

    public static void main(String[] args) throws Exception {
        MessageView first = newHidden("Hello");
        MessageView second = newHidden("Hello");
        System.out.println("Hidden: " + first.getClass().isHidden());
        System.out.println("Name contains /: " + first.getClass().getName().contains("/"));
        System.out.println("Same Class: "
                + (first.getClass() == second.getClass()));

        try {
            Class.forName(first.getClass().getName());
            System.out.println("Lookup by name: success");
        } catch (ClassNotFoundException ex) {
            System.out.println("Lookup by name: ClassNotFoundException");
        }

        ByteArrayOutputStream serialized = new ByteArrayOutputStream();
        try (ObjectOutputStream out = new ObjectOutputStream(serialized)) {
            out.writeObject(first);
        }
        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(serialized.toByteArray()))) {
            in.readObject();
            System.out.println("ObjectInputStream: success");
        } catch (ClassNotFoundException ex) {
            System.out.println("ObjectInputStream: ClassNotFoundException");
        }

        Snapshot stored = new Snapshot(1, "message", first.text());
        byte[] encoded = persist(stored);
        Snapshot loaded = restore(encoded);
        MessageView recreated = newHidden(loaded.text());

        System.out.println("Schema: v" + loaded.version() + "/" + loaded.kind());
        System.out.println("Restored data: " + recreated.text());
        System.out.println("New Class: "
                + (recreated.getClass() != first.getClass()));
    }
}
~~~

Compile and run with **JDK 17 or newer** in the directory containing the file:

~~~bash
javac --release 17 -encoding UTF-8 HiddenRestoreDemo.java
java HiddenRestoreDemo
~~~

**Exact stdout**, verified with the code above compiled for Java 17 and run on JDK 24:

~~~text
Hidden: true
Name contains /: true
Same Class: false
Lookup by name: ClassNotFoundException
ObjectInputStream: ClassNotFoundException
Schema: v1/message
Restored data: Hello
New Class: true
~~~

### Explanation of each output line

1. **Hidden: true** — `newHidden()` uses **`Lookup.defineHiddenClass`** to define a new class from the bytecode of **`HiddenRestoreDemo$Template.class`**.
2. **Name contains /** — `getName()` returns a runtime-descriptive name, not a binary name. The program prints a boolean to avoid depending on the JVM-generated suffix.
3. **Same Class: false** — two `newHidden()` calls create two separate runtime classes despite identical bytecode and payload.
4. **Lookup by name: ClassNotFoundException** — `Class.forName` does not look up hidden classes, even while the instance is still referenced.
5. **ObjectInputStream: ClassNotFoundException** — because `Template` implements `Serializable`, writing the object succeeds in the example; however, the default read path tries to resolve the class descriptor by name and fails.
6. **Schema: v1/message** — the saved data contains only schema version, kind, and text, **independent of the runtime name** of the hidden class.
7. **Restored data: Hello** — the decoded payload is passed to the factory, creating a runtime object with equivalent behavior.
8. **New Class: true** — the restored object does not have the old `Class` identity, even though the business data is intact.

**Example implementation details:** the **`MessageView`** interface is a stably named type so the program can retrieve the object's text state without knowing the hidden class's name. Class **`Template`** is also a named class in source code, yet **the hidden class created from `Template`'s bytes is a brand-new class**. To make the example self-contained, the Java compiler generates the resource **`HiddenRestoreDemo$Template.class`** in the current classpath directory.

**Limitation of `DataOutputStream.writeUTF`:** this is a small-snapshot example using **modified UTF-8** with a length limit per written UTF value (at most 65,535 encoded bytes per field). It is not a general protocol for large files or a standard format implicitly understood by other applications. In real systems, choose an explicit schema/encoding such as UTF-8 JSON or a framed binary format with size bounds, data validation, and version-migration support.

The data fed to `ObjectInputStream` in the illustration was **generated by the program itself**, not untrusted external input. Never run arbitrary Java deserialization patterns on untrusted streams.

## 8. Which restoration approach fits each need?

| Purpose | Recommended approach | Limitations to remember |
| --- | --- | --- |
| Accessing a hidden object **in the same live JVM** | Retain a reference to the instance, `Class<?>`, or a valid handle | Valid only while references/runtime remain alive; may keep the class in memory longer |
| Persisting **business state** across restarts | DTO/snapshot + schema version + stable data types | Requires validation and migration rules |
| Recreating **generated class behavior** after restart | Factory from controlled business configuration/metadata, then define a new hidden class | New `Class` identity; bytecode, JVM, and `Lookup` privileges must remain compatible |
| Using **class names** to restore like a named plugin system | An ordinary class with a stable binary name and explicit access contract, if architecturally appropriate | Cannot be applied directly to hidden classes |
| Saving objects with **native Java serialization** | Only with an appropriate serialization contract and trusted source; prefer explicit proxy/DTO | Hidden classes cannot be resolved by name via default `ObjectInputStream` |
| Reducing runtime memory | Manage references and class lifecycle; consider `STRONG` only when truly needed | Unrelated to restoring objects from class names |

Even when using **ordinary classes**, saving class names does not automatically guarantee compatibility across software versions. Changing packages, renaming, altering constructors, different class loaders, structural class changes, or missing dependencies can all break restoration. For durable data, decoupling **business identifiers** from **Java implementation details** remains the safer design.

## 9. Common errors and how to avoid them

1. **Saving `hiddenClass.getName()` as a DB key.** Runtime names are not binary names; `Class.forName` cannot find them. Save a business ID and schema version instead.
2. **Assuming identical bytecode always returns the same `Class`.** Each `defineHiddenClass` creates a new runtime `Class`; identity, static fields, and caches are not shared.
3. **Confusing holding references with durable storage.** An in-memory registry can hold a running `Class`, but disappears on restart and must not be treated as a data store.
4. **Using `ClassOption.STRONG` to "preserve the class name."** `STRONG` affects the retention relationship with the class loader; it does not grant a binary name or `Class.forName` capability.
5. **Adding `Serializable` and assuming default deserialization will work.** Hidden classes are not looked up by name like ordinary classes. `writeObject` succeeding does not guarantee default `readObject` will succeed.
6. **Thinking `serialVersionUID` fixes `ClassNotFoundException`.** It only supports version compatibility checks for classes resolved during serialization; it creates no lookup mechanism for hidden classes.
7. **Fixing saved names by stripping the `/` suffix.** The remaining name may point to the ordinary template class rather than the old hidden class.
8. **Saving only bytecode without instance state.** Bytecode describes behavior/type, not per-object field values.
9. **Using `ObjectInputStream` on untrusted data.** Can introduce security vulnerabilities; prefer schema-driven data with type, size, and content validation.
10. **Omitting a schema version.** When business requirements evolve, old data becomes hard to read or silently misinterpreted.
11. **Restoring data successfully and claiming the "exact old object" was restored.** The new object and runtime `Class` have a different identity from the old ones; only the **necessary state/behavior** is rebuilt.
12. **Embedding class names directly in public wire protocols.** This introduces coupling to class loader and implementation details, making long-term client compatibility harder.

## 10. Self-check

**Question 1.** Does keeping a `Class<?>` of a hidden class in a registry make `Class.forName(hidden.getName())` work?  
**Answer:** No. Having a reference to the `Class` object does not change the rule that hidden classes cannot be looked up by binary name.

**Question 2.** Can two calls to `defineHiddenClass` from identical bytecode restore the same `Class` identity?  
**Answer:** No. They create two distinct runtime classes. Behavior can be recreated, not the old `Class` by name.

**Question 3.** If a hidden class implements `Serializable`, does `ObjectOutputStream` followed by default `ObjectInputStream` always round-trip?  
**Answer:** No. Writing may succeed, but default reading relies on resolving the class name and therefore cannot find the hidden class.

**Question 4.** Instead of saving `getName()`, what should be saved to restore business data?  
**Answer:** A stable business type identifier (**kind**), a **schema version**, and a validated **payload**, independent of runtime classes.

**Question 5.** When an application genuinely needs to run generated code again after a restart, is reading the snapshot enough?  
**Answer:** A factory/runtime must create a new class from trusted compatible configuration/bytecode, then populate valid state. The `Class` identity from the previous run is not restored.

## 11. Key takeaways

**A hidden class can be used directly while holding its `Class`/instance, yet cannot be restored solely from its class name.** A hidden class's `getName()` is not a binary name; `Class.forName` and `ClassLoader.loadClass` cannot find it. Default native serialization also relies on class-name resolution and is therefore **not a direct save/restore solution for hidden objects**.

For data that must survive restarts, **persist a stable schema instead of runtime class names**. When dynamic behavior is required, create a new hidden class via a factory and restore **state**, without expecting to resurrect the exact old `Class` identity.

## Official references

- Oracle, **Class — Hidden Classes, getName(), isHidden()**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html
- Oracle, **MethodHandles.Lookup.defineHiddenClass()**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle, **ObjectInputStream.resolveClass()**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectInputStream.html#resolveClass(java.io.ObjectStreamClass)
- Oracle, **Serializable** and deserialization warnings, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Serializable.html
- OpenJDK, **JEP 371 — Hidden Classes**: https://openjdk.org/jeps/371
