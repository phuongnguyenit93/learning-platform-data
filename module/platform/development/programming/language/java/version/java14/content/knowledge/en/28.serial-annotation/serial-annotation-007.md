# Maintaining a Library's `Serializable` Contract with `@Serial`

## 1. The Problem: A Library Must Still Read Data Written by Previous Versions

A Java library may have published a data type implementing `Serializable` so other applications can persist state, exchange objects with a trusted internal component, or continue reading already-released Java Object Serialization binary files. Once users have stored those files, **changing a library class is not just a matter of editing the source API**: you must also consider the **serialized data contract** (*serialized form*).

Since **Java 14**, `java.io.Serial` (written `@Serial`) helps mark the special declarations participating in Java's serialization mechanism. This annotation **remains current in Java 17/21/25 and newer JDKs**.

**Key focus:** If a library **truly remains committed to supporting `Serializable`**, maintain that contract intentionally: declare a stable `serialVersionUID`, place `@Serial` in the right spots so the compiler catches signature mistakes, protect invariants during deserialization, test compatibility against data created by older versions, and restrict which data is allowed to be read. **Do not add Java native serialization to a new API merely because `@Serial` looks concise.**

**Three things not to confuse:**

1. **`implements Serializable`** is a runtime mechanism enabling Java Object Serialization to process an object under serialization rules.
2. **`@Serial`** is a source annotation helping compilers and code readers identify special declarations; it **does not generate a serial form, bump versions, or encrypt data**.
3. **`serialVersionUID`** is the version identifier of a class's serialized form under Java serialization; it is **not** a Maven version, library release number, or general schema-migration tool.

If a project **no longer has a `Serializable` contract**, adding `@Serial` or `implements Serializable` is not a requirement of modern Java. For new protocols, APIs, or file formats, consider data formats with explicit schemas, versioning, and input controls instead of defaulting to Java native serialization.

## 2. When Does Continuing to Use `Serializable` Make Sense?

The best reason is not "because Java can," but **an existing compatibility constraint**:

- The library has a public `Serializable` type, and clients have already persisted objects via `ObjectOutputStream`.
- A controlled internal module reads back objects created by a previous library version.
- Migration data must be read during a planned transition period.
- The API promised serializability of a type in its compatibility documentation; breaking that contract breaks users.
- An internal cache/job-state uses Java serialization with pinned versions and risk controls, accepting no byte streams from untrusted sources.

**Do not assume:** not every Java library needs to be serializable, and not every type implementing `Serializable` is a forever-stable contract. Before modifying, verify **the library's own API documentation and compatibility policy**.

### Decision Matrix

| Context | Usually Reasonable Decision |
| --- | --- |
| Public library with a committed serial form | Maintain it, add `@Serial`, and test old files |
| `.ser` data needing migration to a new format | Build a safe migration tool with backups and a deprecation timeline |
| New API transmitting data over a network | Prefer a format with an explicit schema and payload validation |
| Receiving untrusted bytes from the Internet | **Avoid Java native deserialization**; annotations do not make input safe |
| Ephemeral values living only within one process | Reconsider whether a serialized form is actually needed |
| Library relying on another serializer (JSON/CBOR/Protobuf) | `@Serial` does not replace that serializer's annotations or schema |

**Do not confuse `@Serial` with `@java.beans.Transient` or `transient`:** `transient` controls part of instance data under default serialization rules; `@Serial` only marks a **declaration belonging to the serialization mechanism**.

## 3. Where Does `@Serial` Apply?

According to the current official Java SE Javadoc:

```java
@Target({ElementType.METHOD, ElementType.FIELD})
@Retention(RetentionPolicy.SOURCE)
public @interface Serial { }
```

This is an **API syntax diagram**, not a request to redeclare `@interface Serial` yourself. In applications, **`import java.io.Serial`** from the JDK.

**`SOURCE` retention:** the annotation only needs to exist in source code for compiler checking; it is not runtime metadata for frameworks to find via reflection. The absence of `@Serial` in classfiles does not stop serialization from working.

Meaningful locations for a `Serializable` class:

| Declaration | Important Signature/Rules | When Used |
| --- | --- | --- |
| `serialVersionUID` | `private static final long` | Specifies the version of the serialized form |
| `serialPersistentFields` | `private static final ObjectStreamField[]` | Controls the serial form's field list if truly needed |
| `writeObject` | `private void writeObject(ObjectOutputStream) throws IOException` | Customizes writing (typically calls `defaultWriteObject`) |
| `readObject` | `private void readObject(ObjectInputStream) throws IOException, ClassNotFoundException` | Customizes reading, validates and restores invariants |
| `readObjectNoData` | `private void readObjectNoData() throws ObjectStreamException` | Special scenario in class hierarchy evolution |
| `writeReplace` | `Object writeReplace() throws ObjectStreamException`, any access modifier | Substitutes a serial proxy/representative object before writing |
| `readResolve` | `Object readResolve() throws ObjectStreamException`, any access modifier | Substitutes an object after reading, e.g., restoring a canonical instance |

The `throws` clauses in the table reflect the specified signatures; Java may allow declaring an appropriate **subset** of checked exceptions. Name, return type, access level, parameter count/order, and class context **must be exact** for the Java serialization runtime to recognize the hook.

Common declaration pattern:

```java
import java.io.Serial;
import java.io.Serializable;

final class UserSettings implements Serializable {
    @Serial
    private static final long serialVersionUID = 12L;

    private String theme;
    private transient String accessToken;
}
```

This is an **illustrative class definition**, not a program with `main`. Two key points: `serialVersionUID` is not written as an instance field; `accessToken` is `transient`, so it is skipped by **default serialization**.

### Marking Does Not Mean Executing

For instance, this annotation **does not turn an arbitrary method into a serialization hook**:

```java
@Serial
private void readObject(String value) {
    // Wrong signature; serialization does not call this method.
}
```

`@Serial` does not fix the signature. When `-Xlint:serial` is enabled, the compiler can warn on invalid structure (verified using `javac --release 17` on a modern JDK):

```text
warning: [serial] sole parameter of serialization-related method readObject must have type ObjectInputStream to be effective rather than type String
```

**Does not necessarily produce a compile error by default:** the Javadoc says compilers **are encouraged** to check and warn, without guaranteeing all compilers/JDKs enforce the same policy. `-Xlint:serial` assists detection in `javac`; when warnings must block CI, `-Werror` can be added after cleaning up genuinely relevant warnings.

## 4. What Does the Serialization Contract Include?

With **default Java serialization**, the serialized form typically consists of **non-`static`, non-`transient` instance fields**, together with type metadata and class identifiers per the Java Object Serialization Specification.

`serialVersionUID` helps the deserialization mechanism check the version of the corresponding type. If omitted, the JVM may **compute a default UID based on class characteristics**. When a library ships to consumers, an auto-computed UID can change due to code edits not meant to alter the serial form, causing `InvalidClassException` when reading old data.

Declare it proactively:

```java
@Serial
private static final long serialVersionUID = 7L;
```

**Do not bump `serialVersionUID` on every Maven release.** When modifying a class whose serial form remains compatible, keeping the same UID lets versions exchange data within the bounds of the specification.

On the other hand, **keeping the same UID does not guarantee all changes are compatible**. For example, changing the type of an identically named field, switching between `Serializable`/`Externalizable`, changing deserialization preconditions, or altering the class/hierarchy incompatibly can cause errors or corrupt data semantics.

### Common Kinds of Changes

| Change in New Version | Compatibility Likelihood | What Must Be Verified |
| --- | --- | --- |
| Adding a reference instance field | Usually reads old streams; new field value is `null` | Provide appropriate default/migration |
| Adding a primitive field | Usually receives default value, e.g., `0` or `false` | Do not confuse with valid business data |
| Removing an old field | New version usually ignores stream data for fields no longer in the serial form | Is losing that information acceptable? |
| Renaming a field | Equivalent to dropping the old name and adding a new name in many cases | Explicit migration |
| Changing the type of an identically named field | May be incompatible, failing on read | Inspect stream and test with real v1 files |
| Modifying ordinary methods | Does not necessarily affect the serialized form when UID stays fixed | Does post-restore behavior remain right? |
| Adding `transient` to a previously persisted field | Alters serial form; old data is no longer populated as before | Is migration needed? |
| Changing `serialVersionUID` | Old streams may be rejected with `InvalidClassException` | Only do when intentionally breaking compatibility |
| Adding custom `readObject` | Can handle legacy data, yet carries runtime bug risk | Use `defaultReadObject` properly and test migration |
| Changing package/class name | Usually breaks binary serialized-name lookup | Requires dedicated adapter/migration strategy |

**Lesson:** Java serialization version compatibility is a **data contract**, not just a clean build. Keep golden fixtures (serialization files produced by released versions) and run them against new versions.

## 5. Preserving Invariants and Sensitive Data

For a `Serializable` class, deserialization **does not work like calling a normal constructor** of that class itself. Setters or validation inside a `Serializable` class's constructor **do not automatically re-run** when `ObjectInputStream` restores an instance.

Therefore, for a library managing stateful invariants, merely writing:

```java
public Session(String userId) {
    if (userId == null) throw new IllegalArgumentException();
}
```

is **insufficient** to protect the deserialization path. You must design state validation when the object is restored—typically in `readObject` throwing `InvalidObjectException`, or using a deliberate **serialization proxy** if architecturally appropriate.

### Safer Customization with `readObject`

```java
@Serial
private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    in.defaultReadObject();
    if (userId == null || userId.isBlank()) {
        throw new InvalidObjectException("Invalid userId");
    }
}
```

This is an **illustrative hook inside a `Serializable` class**, requiring a `userId` field and imports for the relevant `java.io` APIs. `defaultReadObject()` restores fields via the default mechanism, and then we validate the invariant.

**Important:** `readObject` is not a place to trust that the entire object graph is safe simply because the outer class holds valid data. Nested objects also need control, and deserializing untrusted data remains a severe security hazard.

### Sensitive Fields: `transient` Is Not Encryption

```java
private transient String accessToken;
```

This helps exclude the field from the **default serial form**. However:
- A custom `writeObject`, `writeReplace`, or another object can still actively write sensitive data into the stream if miswritten.
- A `transient` field **will not restore automatically** upon reading. The application must design how to safely re-establish state.
- `transient` **does not encrypt** the byte stream and does not protect saved `.ser` files.
- Avoid keeping secrets in objects with a public serialized form whenever possible, and test what actually gets stored.

`transient` values disappearing after restoration is **intended behavior**, not a compatibility bug.

## 6. Complete Java 17+ Example: Maintaining the Contract, Marking `@Serial`, and Safer Reading

The example below uses a nested `LibraryState` class (representing a library type) with:

- Fixed `serialVersionUID = 7L`.
- Two persistent fields: `userId` and `retryCount`.
- One `transient` field: `accessToken`, omitted from default writing.
- Two serialization hooks `writeObject`/`readObject` marked with `@Serial`.
- Invariant validation in `readObject`.
- `ObjectInputFilter` restricting classes and object-graph complexity in **a test on program-generated data**.

Save all of it to **`SerializableContractDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InvalidObjectException;
import java.io.IOException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.ObjectStreamClass;
import java.io.ObjectStreamField;
import java.io.Serial;
import java.io.Serializable;
import java.util.Arrays;
import java.util.stream.Collectors;

public class SerializableContractDemo {
    static final class LibraryState implements Serializable {
        @Serial
        private static final long serialVersionUID = 7L;

        private String userId;
        private int retryCount;
        private transient String accessToken;

        LibraryState(String userId, int retryCount, String accessToken) {
            if (userId == null || userId.isBlank() || retryCount < 0) {
                throw new IllegalArgumentException("Invalid state");
            }
            this.userId = userId;
            this.retryCount = retryCount;
            this.accessToken = accessToken;
        }

        @Serial
        private void writeObject(ObjectOutputStream out) throws IOException {
            out.defaultWriteObject();
        }

        @Serial
        private void readObject(ObjectInputStream in)
                throws IOException, ClassNotFoundException {
            in.defaultReadObject();
            if (userId == null || userId.isBlank() || retryCount < 0) {
                throw new InvalidObjectException("Invalid serialized state");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        LibraryState original = new LibraryState("alice", 3, "never-persist");
        byte[] encoded;
        try (ByteArrayOutputStream bytes = new ByteArrayOutputStream();
             ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(original);
            out.flush();
            encoded = bytes.toByteArray();
        }

        LibraryState copy;
        try (ObjectInputStream in =
                     new ObjectInputStream(new ByteArrayInputStream(encoded))) {
            in.setObjectInputFilter(ObjectInputFilter.Config.createFilter(
                    "maxdepth=8;maxrefs=32;maxbytes=4096;" +
                    "SerializableContractDemo$LibraryState;java.base/*;!*"));
            copy = (LibraryState) in.readObject();
        }

        ObjectStreamClass descriptor = ObjectStreamClass.lookup(LibraryState.class);
        String fields = Arrays.stream(descriptor.getFields())
                .map(ObjectStreamField::getName)
                .sorted()
                .collect(Collectors.joining(","));

        System.out.println("userId=" + copy.userId);
        System.out.println("retryCount=" + copy.retryCount);
        System.out.println("tokenRestored=" + (copy.accessToken != null));
        System.out.println("serialVersionUID=" + descriptor.getSerialVersionUID());
        System.out.println("serialFields=" + fields);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:serial SerializableContractDemo.java
java SerializableContractDemo
```

**Stdout verified on OpenJDK (compiled with `--release 17`):**

```text
userId=alice
retryCount=3
tokenRestored=false
serialVersionUID=7
serialFields=retryCount,userId
```

### Explaining the Output

1. `userId=alice` and `retryCount=3`: both fields are restored from the stream, and `readObject` accepts the invariant.
2. `tokenRestored=false`: `accessToken` is `transient` and excluded from the default serial form.
3. `serialVersionUID=7`: `ObjectStreamClass` confirms the actual UID is the declared value, not a JDK or build version.
4. `serialFields=retryCount,userId`: only serialized fields appear in the serial-form descriptor; the list is sorted in code so stdout does not depend on descriptor traversal order.
5. `ObjectInputFilter` bounds the graph in the demo scenario, **without making Java deserialization safe for arbitrary untrusted sources**.

**Note:** `LibraryState` is a `static` nested class, so its binary name is `SerializableContractDemo$LibraryState`; the filter must match that exact name. In a real library, renaming a class/package/nested class changes the identifier used during deserialization and impacts backward compatibility with old data.

### Why Write `writeObject` Only to Call `defaultWriteObject`?

This lesson includes that hook to illustrate `@Serial` annotation placement and contract management. If a class **does not need** custom writing, **there is no need to write `writeObject` just for completeness**: default serialization handles eligible fields automatically. Keep APIs simple whenever possible.

For `readObject`, the example has a clear reason: **re-validating invariants** after data is restored. Sensitive immutable classes may need another pattern such as a serialization proxy; that is a separate design decision.

## 7. Real Compatibility Testing: v1 Writes a File, v2 Reads the File

This is an especially important case for libraries with a serialized-form contract. Running a round-trip with **a single version** is not enough: v2 code might write and read v2 files fine yet **fail to read files already released by v1**.

This example creates **two versions with the same binary class name `example.compat.Preferences`** in **two separate classpath directories**. Version v1 only has field `theme`. Version v2 adds `locale` while keeping `serialVersionUID = 4L`. When reading the old file, the new field gets `null`, and v2 assigns a default value in `readObject`.

### 7.1. Layout

```text
project/
├── v1/example/compat/
│   ├── Preferences.java
│   └── Writer.java
├── v2/example/compat/
│   ├── Preferences.java
│   └── Reader.java
└── build/
    ├── v1/
    └── v2/
```

**Do not compile both `example.compat.Preferences` definitions into the same output directory or classpath.** The goal is to reproduce two library releases across time accurately.

### 7.2. `v1/example/compat/Preferences.java`

```java
package example.compat;

import java.io.Serial;
import java.io.Serializable;

public final class Preferences implements Serializable {
    @Serial
    private static final long serialVersionUID = 4L;

    private String theme;

    public Preferences(String theme) {
        this.theme = theme;
    }

    public String display() {
        return theme;
    }
}
```

### 7.3. `v1/example/compat/Writer.java`

```java
package example.compat;

import java.io.FileOutputStream;
import java.io.ObjectOutputStream;

public final class Writer {
    public static void main(String[] args) throws Exception {
        try (ObjectOutputStream out = new ObjectOutputStream(
                new FileOutputStream(args[0]))) {
            out.writeObject(new Preferences("dark"));
        }
        System.out.println("v1Written=dark");
    }
}
```

`Writer` writes v1 data to the path passed in `args[0]`. The hands-on example uses `prefs.ser` in a test directory; **do not run against an existing production file**.

### 7.4. `v2/example/compat/Preferences.java`

```java
package example.compat;

import java.io.InvalidObjectException;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.Serial;
import java.io.Serializable;

public final class Preferences implements Serializable {
    @Serial
    private static final long serialVersionUID = 4L;

    private String theme;
    private String locale;

    @Serial
    private void readObject(ObjectInputStream in)
            throws IOException, ClassNotFoundException {
        in.defaultReadObject();
        if (theme == null || theme.isBlank()) {
            throw new InvalidObjectException("Missing theme");
        }
        if (locale == null) {
            locale = "vi-VN";
        }
    }

    public String display() {
        return theme + "," + locale;
    }
}
```

**Key takeaway:** v2 **keeps UID `4L`** and the same binary class name. The v1 file contains no `locale` field, so when `defaultReadObject()` restores under the v2 schema, `locale` is `null`. The `readObject` hook supplies the fallback `vi-VN`; it does not need to rename `theme`.

Do not change the UID to `5L` merely because library version 2 was released, because doing so can make reading v1 files fail before migration can happen.

### 7.5. `v2/example/compat/Reader.java`

```java
package example.compat;

import java.io.FileInputStream;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class Reader {
    public static void main(String[] args) throws Exception {
        try (ObjectInputStream in = new ObjectInputStream(
                new FileInputStream(args[0]))) {
            in.setObjectInputFilter(ObjectInputFilter.Config.createFilter(
                    "maxdepth=8;maxrefs=30;maxbytes=4096;" +
                    "example.compat.Preferences;java.base/*;!*"));
            Preferences p = (Preferences) in.readObject();
            System.out.println("v2Read=" + p.display());
        }
    }
}
```

The filter in `Reader` is configured for a trusted-data demo, restricting classes/resources. If a real system must read more complex graphs, you must **design the filter around real data types** and evaluate scoping/merging with the application's global filter.

### 7.6. Cross-Version Test Commands

On Bash/Linux/macOS inside the `project` directory:

```bash
mkdir -p build/v1 build/v2

javac --release 17 -Xlint:serial -d build/v1 v1/example/compat/Preferences.java v1/example/compat/Writer.java
javac --release 17 -Xlint:serial -d build/v2 v2/example/compat/Preferences.java v2/example/compat/Reader.java

java -cp build/v1 example.compat.Writer prefs.ser
java -cp build/v2 example.compat.Reader prefs.ser
```

On Windows PowerShell, create directories with:

```powershell
New-Item -ItemType Directory -Force build\v1,build\v2 | Out-Null
```

Then run the same two `javac` commands and two `java` commands, using `/` paths accepted by the JDK on Windows.

**Verified stdout (each version compiled separately and run with `--release 17`):**

```text
v1Written=dark
v2Read=dark,vi-VN
```

The result proves **one specific case** of serial-form evolution: **adding an optional reference field while keeping the UID/binary class name**, combined with a default policy in `readObject`.

**What this case does NOT prove:** that every future change is compatible, that v1 can read every file created by v2, or that malicious payloads can be deserialized safely. CI should add tests in both v1→v2 and v2→v1 directions **if the product promises bidirectional compatibility**, along with sample files from actual releases.

## 8. Library Upgrade Policy: Preserving the Serial Form

For real libraries, establish a controlled change process.

### 8.1. Before Editing a Class

1. Confirm whether the class is a **public `Serializable` contract** and who persists/reads those objects.
2. Store `.ser` files created by previous releases in a secure test repository (never commit customer data to source repositories).
3. Record `serialVersionUID`, package/class name, and the list of fields that will be serialized.
4. Identify `transient` fields, externally re-derived state, and invariants needing validation.
5. Classify the change: additive compatible, schema evolution needing migration, or intentional compatibility break.
6. Document clearly which version may read from which version.

### 8.2. When Changing Code

- Keep `@Serial private static final long serialVersionUID` at a stable value if preserving the serial form.
- Add `@Serial` only to hooks that are genuinely needed; do not create empty hooks just to "have all annotations."
- Avoid casually renaming fields already present in legacy data.
- For new fields, define **default values and semantics** when old streams omit those fields.
- Validate restored objects just like newly constructed ones: do not bypass invariants, permissions, or validation.
- If using `serialPersistentFields`, treat it as a **manual schema** requiring thorough testing alongside `PutField`/`GetField`.
- Do not switch from `Serializable` to `Externalizable` expecting to keep the same wire format.

### 8.3. In CI

```bash
javac --release 17 -Xlint:serial -Werror SerializableContractDemo.java
```

This illustrates controlling warnings when building one source file; with Maven/Gradle, integrate the equivalent compiler flags into the build configuration. If the project has warnings from unrelated areas, triage them before enabling `-Werror`, rather than disabling all checks over an unclear warning.

In addition to lint, test:

| Test | Expectation |
| --- | --- |
| Compile with `-Xlint:serial` | No wrongly signatured `@Serial` declarations |
| `ObjectStreamClass.lookup(type).getSerialVersionUID()` | UID matches contract |
| Same-version serialize and deserialize | Logical data/fields preserved |
| Deserializing golden files from old versions | No UID/schema failures; new fields receive valid fallbacks |
| Adding/removing/changing fields | Matches allowed evolution rules |
| Broken invariants / null / invalid values | Rejected via `InvalidObjectException` or appropriate mechanism |
| Sensitive data | Does not unexpectedly leak into serialized fields |
| Filter allowlists and graph limits | Rejects out-of-scope graphs/types |
| Corrupt/truncated data | Failures handled gracefully without corrupting original data |
| Version rollback (if promised) | Old version reads new files or migration path exists |
| JPMS encapsulation | Runtime has required modules without relying on broad `--add-opens` |

**Real tests beat relying on lint alone.** `@Serial` can catch broken declarations, but it cannot detect an intentional field rename or a mistaken application compatibility policy.

## 9. Deserialization Security: `@Serial` Is Not a Security Barrier

**This is mandatory in modern libraries:** Java deserialization of untrusted bytes risks executing unwanted behavior, abusing object graphs, and exhausting resources. **Avoid deserializing untrusted data** whenever possible.

When a legacy contract forces reading persisted data:

- Accept streams only from trusted, architecturally authenticated sources.
- Bound input size **before** constructing `ObjectInputStream` whenever possible.
- Use an `ObjectInputFilter` tailored to **actual data types**, capping depth, references, array length, and bytes.
- Apply a strict allowlist; do not assume `UNDECIDED` means allowed. A `!*` pattern or rejecting undecided classes shrinks attack surface when properly designed.
- Validate deserialized data, especially invariants, external inputs, and nested objects.
- Keep JDK and dependencies updated, and control who is permitted to produce serialized data.
- Do not treat filters as a substitute for refusing untrusted data; filters also have limits (for instance, not all primitive/`String` data is checked the same way as standalone object classes).

Example filter configured for the **demo type**:

```java
ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
        "maxdepth=8;maxrefs=32;maxbytes=4096;" +
        "SerializableContractDemo$LibraryState;java.base/*;!*");
in.setObjectInputFilter(filter);
```

This is **illustrative code**, assuming `in` is an `ObjectInputStream` and `ObjectInputFilter` is imported. This pattern fits the `LibraryState` demo, but **is not a universal filter for every library**; real data graphs may include multiple dependent classes requiring case-by-case review.

### What `@Serial` Does NOT Do

- Does not implement `Serializable`.
- Does not supply `serialVersionUID` if you haven't declared it.
- Does not automatically validate invariants when `readObject` is absent.
- Does not guarantee default serial-form compatibility across every release.
- Does not prevent gadget chains or deserialization vulnerabilities.
- Does not encrypt the byte stream or enforce file permissions.
- Is not synonymous with the `@serial` Javadoc tag: Javadoc `@serial`/`@serialField` are documentation tags; `@Serial` is a **Java annotation** in `java.io`.

**If you only need to store configuration data:** a text/binary format with an explicit schema and active validation is usually easier to audit and upgrade. Retaining Java native serialization should be a reasoned decision, not a default.

## 10. Special Cases: `Externalizable`, Enum, and Record

### 10.1. `Externalizable`

`Externalizable` extends `Serializable` but relies on the `writeExternal(ObjectOutput)` and `readExternal(ObjectInput)` contract, along with distinct object-instantiation requirements. Therefore:

- `@Serial` on `serialVersionUID` can still be meaningful.
- `@Serial` is **not used** to mark `writeExternal` or `readExternal`: they are **not among the five serialization hooks** specified by `@Serial`.
- `writeObject`, `readObject`, `readObjectNoData`, and `serialPersistentFields` are not used by `Externalizable` the way ordinary `Serializable` classes use them; annotating them with `@Serial` in that context is **semantically wrong**.

If a library currently uses `Externalizable`, maintain its external-form contract properly or plan a dedicated migration. Do not switch casually to default `Serializable` while keeping the same UID hoping it stays compatible.

### 10.2. `enum`

Enums have Java's dedicated serialization mechanism, where the UID is defined by special rules (`0L`). Ordinary hooks and custom `serialVersionUID` fields do not have the same effect as in normal `Serializable` classes. **Do not add `@Serial` to ineffective hooks or UIDs in an enum** merely from applying a template mechanically.

### 10.3. `record`

Records can implement `Serializable`, but Java serialization for records has its own rules: it uses record components / canonical constructors and **ignores custom hooks such as `readObject`/`writeObject`/`readObjectNoData`, as well as `serialPersistentFields`**. `writeReplace` and `readResolve` have dedicated support rules. A record's default UID is `0L` if not explicitly declared; UID matching rules also differ from ordinary classes.

Therefore, **do not copy `readObject` verbatim from a traditional `Serializable` class into a record** expecting to control deserialization: that hook will not be invoked as you assume. If a library class currently has a traditional serialized form, migrating to a record is a separate compatibility decision requiring thorough testing.

**Only apply `@Serial` to mechanisms that are genuinely effective in that class kind.**

## 11. Common Mistakes When Maintaining a Library

| Mistake | Consequence | Modern Best Practice |
| --- | --- | --- |
| Omitting `serialVersionUID` so the JVM computes it | Class edits can alter UID and cause `InvalidClassException` | Declare `@Serial private static final long serialVersionUID` intentionally |
| Bumping UID on every release | Unnecessarily breaks reading older streams | Change UID only as an intentional incompatible-change strategy |
| Assuming `@Serial` guarantees compatibility | Annotation only helps check declarations | Golden-file tests and migration policy |
| Putting `@Serial` on arbitrary methods | Hook ignored by runtime; compiler may warn | Use only Javadoc-listed declarations |
| Writing `readObject(String)` | Wrong signature, validation never runs | Proper `readObject(ObjectInputStream)` |
| Relying solely on constructors to validate restored objects | `Serializable` class constructor does not run like fresh creation | Validate inside valid restoration mechanism |
| Adding new fields without handling old streams | Receives `null`/`0` invalid for business logic | Choose fallbacks, validate schema |
| Renaming persisted fields | Old data may no longer map as expected | Explicit migration policy |
| Storing tokens in regular fields | Secrets can appear in the stream | Exclude sensitive data, use `transient` or safe proxy |
| Using `transient` and expecting automatic restoration | Excluded from default form | Re-initialize after restoration when needed |
| Treating `ObjectInputFilter` as a 100% security guarantee | Does not eliminate every deserialization risk | Avoid untrusted streams and apply defense in depth |
| Opening serialized data uploaded directly by clients | Risk of attack or DoS | Do not use native Java deserialization for untrusted sources |
| Writing custom `readObject` yet forgetting `defaultReadObject` when needed | Fields not restored per default form | Read data per defined contract |
| Using `@Serial` on `writeExternal` | Not a hook specified by the annotation | Distinguish `Serializable` and `Externalizable` |
| Using `@Serial` on ignored enum/record hooks | Thinking code runs while runtime skips it | Understand enum/record serialization rules |
| Testing only single-version round-trips | May fail to read historical data | Cross-version compatibility tests |
| Ignoring binary class name | Renaming package/class prevents loading stream | Preserve names or build migration |
| Running `-Xlint:serial` yet ignoring warnings | Broken hooks are silently skipped | Triage warnings and enforce CI gates |

## 12. Self-Check Questions with Answers

**Q1.** When is `@Serial` most meaningful?  
**Answer:** When a library **is actively maintaining** a `Serializable` contract, needing the compiler to recognize special serialization declarations and assist in maintaining the serial form.

**Q2.** Does `@Serial` make a class not implementing `Serializable` serializable?  
**Answer:** No. The annotation does not replace the marker interface or JDK serialization logic.

**Q3.** Should `serialVersionUID` be incremented with every library release?  
**Answer:** No. Keep it stable while the serial form remains compatible; the UID is not a release number.

**Q4.** Why could v2 still read the v1 file after adding the `locale` field in the example?  
**Answer:** Same binary class name and UID `4L`; the new field is absent from the old stream so it defaults to `null`, and then `readObject` applies the fallback `vi-VN`.

**Q5.** Does `@Serial` have runtime retention?  
**Answer:** No. `@Retention(SOURCE)`: its purpose is supporting compile-time checking.

**Q6.** Which methods are allowed to have `@Serial` on an ordinary `Serializable` class?  
**Answer:** `writeObject`, `readObject`, `readObjectNoData`, `writeReplace`, and `readResolve`, with valid signatures; additionally, two special fields are `serialVersionUID` and `serialPersistentFields`.

**Q7.** Why validate inside `readObject`?  
**Answer:** Restoring an object does not run the `Serializable` class's own constructor validation as fresh instantiation does; missing/corrupt data can violate invariants.

**Q8.** How do you prevent `accessToken` from being written by default serialization?  
**Answer:** Use `transient` or deliberately design a safe serial form, while ensuring custom hooks do not write secrets themselves.

**Q9.** Is `.ser` data from the Internet safe just because the class uses `@Serial` and `ObjectInputFilter`?  
**Answer:** No. Avoid untrusted deserialization; filters reduce risk per policy but are not an absolute guarantee.

**Q10.** Why does `@Serial` not apply to `writeExternal`?  
**Answer:** `writeExternal` belongs to the `Externalizable` mechanism, not among the hooks listed for the `@Serial` annotation.

**Q11.** What is the most important test when upgrading?  
**Answer:** Reading **real serialized files produced by prior versions**, checking UID, field data, schema migration/invariants, filters/security, and supported contracts.

**Q12.** How do `@Serial` and the Javadoc tag `@serial` differ?  
**Answer:** `@Serial` is a Java annotation marking declarations; `@serial` is a documentation tag describing the serialized form.

## 13. Conclusion and Official Sources

**Maintenance principle:** If a library **still has a `Serializable` contract to maintain**, use `@Serial` to clarify serialization declarations, keep `serialVersionUID` aligned with policy, validate invariants on read, avoid writing sensitive data, enforce defensive filter policies, and **test reading files from prior library versions**.

The recommended workflow is:

```text
Confirm existing Serializable contract
       ↓
Document serialVersionUID and serialized form
       ↓
Annotate valid declarations with @Serial
       ↓
Lint + round-trip tests on new version
       ↓
Read golden files from previous versions
       ↓
Test schema migration, invariants, security
       ↓
Release and retain fixtures for long-term testing
```

**Official documentation (APIs still supported in current Java):**

- [Oracle Java SE 25 — `java.io.Serial`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serial.html): `@Target`/`@Retention(SOURCE)`, list of valid fields/methods, and ineffective contexts.
- [Oracle Java SE 17 — `java.io.Serial`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Serial.html): API since Java 14, usable on Java 17+.
- [Oracle Java SE 25 — `Serializable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Serializable.html): serialization hook mechanisms and type contract.
- [Oracle Java SE 25 — Java Object Serialization Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/serialization/serial-arch.html): serial form, serializable fields, and class evolution.
- [Oracle Java SE 25 — `ObjectInputFilter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectInputFilter.html): class filtering and resource limits during deserialization.
- [Oracle Java SE 25 — Serialization Filters](https://docs.oracle.com/en/java/javase/25/core/java-serialization-filters.html): guidance on choosing filters and combining policies.
- [Oracle — Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html): protecting invariants and sensitive data against deserialization.