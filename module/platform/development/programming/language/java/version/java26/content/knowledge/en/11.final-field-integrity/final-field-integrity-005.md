# Restrictions on `static final`, Records, and Hidden Classes

`final` is a commitment that a field is assigned only during valid initialization. However, deep reflection previously allowed some libraries to modify `final` instance fields after the constructor had run. This undermines object integrity: code may rely on the value remaining constant while another library silently overwrites it.

**JEP 500 — Prepare to Make Final Mean Final** begins tightening this starting in JDK 26. JDK 26 and JDK 27 emit warnings when code uses deep reflection to mutate modifiable `final` instance fields. Certain kinds of fields are already *non-modifiable* and cannot be written via reflection: `static final` in any class/interface, `final` fields of records, and `final` fields of hidden classes. These restrictions cannot be bypassed with `setAccessible`, `--add-opens`, or `--enable-final-field-mutation`.

## 1. Deep reflection and `final`-field integrity

Ordinary reflection allows inspecting metadata and accessing members according to access-control rules. *Deep reflection* means bypassing part of encapsulation to access `private` members, typically via `AccessibleObject.setAccessible(true)` or `trySetAccessible()`.

For a `final` field, three actions must be distinguished:

- **Reading the field:** may be permitted if appropriate access rights hold.
- **Enabling accessible:** bypasses certain Java access checks; this does not by itself grant permission to write a `final` field.
- **Writing the field:** must satisfy separate Reflection API conditions and the JVM's `final`-field mutation policy. Certain categories of fields are always unwritable.

Example of an ordinary class:

```java
final class ServiceConfig {
    private final String endpoint;

    ServiceConfig(String endpoint) {
        this.endpoint = endpoint;
    }

    String endpoint() {
        return endpoint;
    }
}
```

A library might look up the `endpoint` field, call `trySetAccessible()`, and then call `Field.set(...)`. Prior to JDK 26, this could succeed if access conditions were satisfied. Starting in JDK 26, the first mutation in a module emits a warning by default. JDK 27 continues this warning behavior.

JEP 500's goal is to restore the trustworthy meaning of `final`. When the JVM can trust that a field is not modified outside initialization, it has stronger grounds to optimize reads, and programs become easier to reason about regarding object state and concurrency correctness.

## 2. Three field categories that cannot be mutated via reflection

Java SE defines the following categories as *non-modifiable final fields*. When `setAccessible(true)` succeeds, it only permits reading the field; `Field.set(...)` and corresponding mutation methods still cannot write to it.

| Field category | Example | Writable via deep reflection? | Why |
| --- | --- | --- | --- |
| `static final` declared in any class or interface | primitive constants, `String`, object references | No | `static final` values are treated as immutable after initialization; constant variables may also be inlined by the compiler |
| `final` field declared in a record class | Fields corresponding to record components | No | Record values are established via the constructor/canonical constructor; records are designed as data aggregates with stable state |
| `final` field declared in a hidden class | Fields of classes created via `Lookup.defineHiddenClass(...)` | No | Hidden classes may be dynamically created and optimized by the runtime/framework assuming `final` fields do not change |

`--enable-final-field-mutation` only grants the capability to mutate eligible `final` instance fields of ordinary classes. This option does not unlock write access for the three categories above.

### `static final`: primitives, `String`, and object references

```java
final class GlobalSettings {
    static final int DEFAULT_PORT = 443;
    static final String SCHEME = "https";
    static final Object TOKEN = new Object();
}
```

None of the three fields can be written via `Field.set(...)`, even though `TOKEN` is an object reference rather than a constant variable per the JLS. A `static final` object reference cannot be swapped for another object via reflection. However, if the referenced object is mutable, internal state within that object can still change via its own API; `final` protects the reference, not making the object deeply immutable.

For primitives or `String` initialized with constant expressions, the compiler can inline the value at call sites. Attempting to mutate a `static final` constant via reflection is therefore both disallowed and not a valid way to change configuration.

### Record: create a new instance via constructor

```java
record UserProfile(String id, String displayName) {}

UserProfile original = new UserProfile("u-01", "An");
UserProfile renamed = new UserProfile(original.id(), "Bình");
```

Record component fields are `final` and cannot be mutated via reflection. `setAccessible(true)` does not change that. If a different value is needed, create a new record instance via the canonical constructor or an application-defined factory/copy method.

Record does not imply deep immutability: a component can point to a mutable collection. Even so, the record's component reference itself still cannot be replaced via reflection.

### Hidden class: do not use reflection to mutate `final` state

Hidden classes are typically generated dynamically by frameworks or the runtime via `MethodHandles.Lookup.defineHiddenClass(...)`. Hidden classes are not looked up like ordinary classes by binary name; they are useful for dynamically generated code and internal implementations.

`final` fields declared in a hidden class are always non-modifiable. If a framework needs initialization data, pass that data to the hidden class's constructor or factory when creating the instance. Do not design an object lifecycle assuming an instance can be created first and its `final` fields mutated via reflection afterward.

## 3. `setAccessible(true)` does not mean write permission

The following example can read a `static final` field if access control allows it, but the write operation will fail:

```java
import java.lang.reflect.Field;

Field field = GlobalSettings.class.getDeclaredField("DEFAULT_PORT");
field.setAccessible(true);

int current = field.getInt(null); // Readable if accessible succeeded
System.out.println(current);

field.setInt(null, 8443); // IllegalAccessException: static final is non-modifiable
```

For a record:

```java
record UserProfile(String id) {}

UserProfile user = new UserProfile("u-01");
Field field = UserProfile.class.getDeclaredField("id");
field.setAccessible(true);

System.out.println(field.get(user));
field.set(user, "u-02"); // IllegalAccessException: record final field is non-modifiable
```

`setAccessible(true)` can itself throw `InaccessibleObjectException` if the module/package does not permit opening access. If it succeeds on a non-modifiable `final` field, that access is sufficient only for reading; `Field.set` still throws `IllegalAccessException`.

`--add-opens` likewise only opens packages so deep reflection can access members. It does not turn `static final`, record fields, or hidden-class `final` fields into writable fields.

## 4. Comparison with `final` instance fields of ordinary classes

JDK 26 does not prohibit every `final`-field mutation in all circumstances. A `final` instance field of an ordinary class can still be written via deep reflection if all of the following conditions are satisfied:

1. `setAccessible(true)` succeeds for the `Field`.
2. Mutation is enabled for the module of the code performing the write.
3. An appropriate access basis holds: the target class and calling code are in the same module; or the field/class is `public` in an appropriately exported package; or the package declaring the field is open to the calling module.
4. The field is an instance field, not `static`.
5. The class declaring the field is neither a record class nor a hidden class.

If any condition fails, `Field.set(...)` throws `IllegalAccessException`. Opening a package via `--add-opens` resolves encapsulation, whereas `--enable-final-field-mutation` grants mutation capability to the calling module. The two options serve different purposes.

The example below illustrates a `final` instance field in an ordinary class:

```java
import java.lang.reflect.Field;

final class LegacyConfig {
    private final String endpoint;

    LegacyConfig(String endpoint) {
        this.endpoint = endpoint;
    }

    String endpoint() {
        return endpoint;
    }
}

public class FinalFieldMutationDemo {
    public static void main(String[] args) throws Exception {
        LegacyConfig config = new LegacyConfig("https://old.example");

        Field field = LegacyConfig.class.getDeclaredField("endpoint");
        if (!field.trySetAccessible()) {
            throw new IllegalStateException("Package is not accessible");
        }

        field.set(config, "https://new.example");
        System.out.println(config.endpoint());
    }
}
```

On JDK 26/27, if mutation has not been enabled for the calling module, the JVM still permits the operation by default while emitting a warning on the first occurrence in that module. It can be intentionally enabled for classpath code with:

```bash
java --enable-final-field-mutation=ALL-UNNAMED -cp out FinalFieldMutationDemo
```

For module-path applications, specify the name of the module containing the code performing the mutation:

```bash
java --module-path mods --enable-final-field-mutation=com.example.migrator -m com.example.app/com.example.Main
```

If the field resides in a package of another module, that package must also be open to the calling module, for example:

```bash
java --module-path mods --enable-final-field-mutation=com.example.migrator --add-opens=com.example.model/com.example.config=com.example.migrator -m com.example.app/com.example.Main
```

This is a temporary compatibility path for ordinary classes; it does not apply to `static final`, record `final` fields, or hidden-class `final` fields. Reflection documentation also recommends writing `final` instance fields only during deserialization/reconstruction of objects with blank `final` fields, before the object is published to the rest of the program. Mutating a field after the object is in use can lead to unpredictable behavior.

## 5. Two JDK 26/27 options with distinct roles

The JDK provides two options related to `final`-field mutation:

| Option | Scope | Purpose |
| --- | --- | --- |
| `--enable-final-field-mutation=...` | Grants capability to specified modules | Allows those modules to mutate eligible `final` instance fields via deep reflection |
| `--illegal-final-field-mutation=...` | Policy for unenabled mutations | Warns, prints stack traces, temporarily allows, or denies unpermitted mutations |

Modes of `--illegal-final-field-mutation`:

| Mode | Behavior on JDK 26/27 |
| --- | --- |
| `allow` | Allows illegal `final`-field mutation without warning |
| `warn` | Allows mutation and emits a warning on the first occurrence per module; this is the current default |
| `debug` | Allows mutation; emits a warning and stack trace for each mutation |
| `deny` | Denies unenabled mutation and throws `IllegalAccessException` |

These modes do not bypass categories of fields that are inherently non-modifiable. For instance, running with `--illegal-final-field-mutation=allow` still does not make `static final`, record fields, or hidden-class `final` fields writable.

JDK 27 continues defaulting to `warn`. Launcher documentation notes that `deny` will become the default in a future JDK release; `--illegal-final-field-mutation` is also expected to be removed once the transition completes. Accordingly, `allow` should not be used as a long-term production configuration.

## 6. Finding which library is mutating `final` fields

Mutations typically come from serialization libraries, dependency injection, ORMs, mocking libraries, or object-mapping frameworks. Rather than guessing which library is responsible, run the application in `debug` mode:

```bash
java --illegal-final-field-mutation=debug -jar application.jar
```

The JVM emits a warning with a stack trace for each unenabled mutation. The stack trace shows which library calls `Field.set(...)` or creates a setter handle from a reflected `final` field.

You can also record with Java Flight Recorder (JFR):

```bash
java -XX:StartFlightRecording:filename=final-field-audit.jfr -jar application.jar
jfr print --events jdk.FinalFieldMutation final-field-audit.jfr
```

The `jdk.FinalFieldMutation` event records mutations of `final` instance fields via deep reflection or `Lookup.unreflectSetter(...)` with write access. The event provides the declaring class, field name, thread, and stack trace to trace back to the mutating dependency.

JFR neither makes a mutation valid nor records a denied write as if it succeeded. Use events to discover mutations that actually occurred during the exercised workload; run sufficient business flows, tests, and initialization paths to increase coverage.

## 7. Testing compatibility with `deny` mode

After updating libraries, run tests and the application with:

```bash
java --illegal-final-field-mutation=deny -jar application.jar
```

If the application still runs through initialization, deserialization, and request-handling flows, that provides stronger evidence that the code no longer depends on unpermitted mutations. If a module genuinely requires mutation during a transition period, it can be selectively enabled for that module:

```bash
java --module-path mods --enable-final-field-mutation=com.example.legacyserializer --illegal-final-field-mutation=deny -m com.example.app/com.example.Main
```

Combining the two options keeps approved modules working while mutations from other modules are denied. Use opt-in only when a library cannot be upgraded or replaced immediately; document the module, package, field, and plan to remove the exception.

## 8. Alternative designs

| Legacy need | Appropriate approach |
| --- | --- |
| Mutating `static final` to change configuration after class loading | Move configuration into a configuration object created at startup; use dependency injection or immutable configuration snapshots |
| Mutating a record component | Create a new record via the canonical constructor or a factory/copy method |
| Mutating a `final` field of a hidden class | Pass data into the constructor/factory when creating the hidden-class instance |
| Framework assigning `final` instance fields after the constructor | Update the framework to use constructor binding, factory, or supported deserialization mechanisms |
| Frequently changing state after object creation | Use a mutable field with proper encapsulation and synchronization instead of declaring `final` and mutating via reflection |

Do not use `Unsafe`, native code, or other `MethodHandle` workarounds to bypass these restrictions. `MethodHandles.Lookup.unreflectSetter(Field)` is explicitly listed among the mutation methods in JDK documentation and is also subject to the `final`-field mutation policy. Switching from `Field.set` to `unreflectSetter` does not solve compatibility.

## Takeaways

- JEP 500 begins warning on deep-reflective mutation of `final` instance fields in JDK 26; JDK 27 still warns by default.
- `static final` in any class/interface, record `final` fields, and hidden-class `final` fields are non-modifiable; `setAccessible(true)` only enables reading.
- `--enable-final-field-mutation` does not unlock these three non-modifiable categories.
- `final` instance fields of ordinary classes can be written only when package/access conditions are valid and the calling module is granted the capability.
- `--add-opens` resolves encapsulation; it does not by itself grant permission to mutate `final` fields.
- Use `--illegal-final-field-mutation=debug` or JFR event `jdk.FinalFieldMutation` to locate mutating libraries.
- Run with `--illegal-final-field-mutation=deny` to verify compatibility with the future default direction.
- Prefer constructors, factories, record copies, and immutable configuration instead of mutating `final` fields after initialization.

## References

- [JEP 500 — Prepare to Make Final Mean Final](https://openjdk.org/jeps/500) — roadmap for strengthening `final`-field integrity.
- [Preparing for final Field Mutation Restrictions, Java SE 26](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html) — warnings, the two launcher options, JFR, and migration guidance.
- [Field, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html) — write access conditions and list of non-modifiable `final` fields.
- [Mutation Methods, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html) — `Field.set*` and `Lookup.unreflectSetter`.
- [The `java` Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — `--enable-final-field-mutation` and `--illegal-final-field-mutation`.
- [Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — confirms `final`-field mutation warnings continue to apply in JDK 27.
- [The `java` Command, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `warn`/`debug`/`allow`/`deny` modes and roadmap toward `deny`.
- [JLS 26 §8.10 — Record Classes](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10) — semantics of record classes and component fields.
