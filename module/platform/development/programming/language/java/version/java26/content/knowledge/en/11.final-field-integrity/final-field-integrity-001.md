# The Role of `final` in Data Design and JVM Optimization

The `final` keyword expresses an important commitment: once a variable or field is assigned a valid value, the program does not arbitrarily replace that value. For object fields, this commitment makes the data model predictable, supports building immutable objects, and creates conditions for the JVM to optimize field reads. The Java Memory Model also specifies how threads observe the values of `final` fields after a constructor completes.

For many years, deep reflection could still modify certain `final` instance fields after an object was created. That practice breaks the assumption that code, the compiler, and the JVM rely on. JDK 26 implements JEP 500 (*Prepare to Make Final Mean Final*): emitting a warning when code uses deep reflection to illegally mutate a `final` field, preparing for future JDK releases that tighten that permission. This lesson explains both the design value of `final` and how to prepare applications for the new policy.

## 1. Where does `final` apply?

Java uses `final` for variables, fields, methods, and classes. The meaning differs by location:

| Location | Meaning | Example use |
|---|---|---|
| Local variable or parameter | Can only be assigned once after being initialized | Preventing an input reference from being reassigned inside a method |
| Instance field | Each object assigns the field once, typically in its declaration or constructor | Storing an object's ID, creation date, or immutable configuration |
| `static final` field | Class-level field assigned once at declaration or in a static initializer | Shared constants or singletons |
| `final` method | Subclasses cannot override the method | Protecting a processing step whose behavior must remain unchanged |
| `final` class | Cannot be subclassed | Designing a type that does not permit extension via inheritance |

`final` on a field does not mean the referenced object is immutable. It only prevents reassigning the field. For example:

```java
final class UserSession {
    private final List<String> roles = new ArrayList<>();

    void addRole(String role) {
        roles.add(role); // Valid: does not reassign the roles field.
    }
}
```

`roles` always references the same `ArrayList`, yet the contents of the list still change. If an immutable object is needed, you must control both the state of the referenced object and the objects it contains.

## 2. Using `final` to model immutable data

An object is predictable when its state is fully determined at initialization and does not change afterward. Use `private final` for fields describing state, assign them in the constructor, and provide no mutating operations.

```java
import java.util.List;
import java.util.Objects;

public final class UserProfile {
    private final String userId;
    private final String displayName;
    private final List<String> roles;

    public UserProfile(
            String userId,
            String displayName,
            List<String> roles) {
        this.userId = Objects.requireNonNull(userId);
        this.displayName = Objects.requireNonNull(displayName);
        this.roles = List.copyOf(roles);
    }

    public String userId() {
        return userId;
    }

    public String displayName() {
        return displayName;
    }

    public List<String> roles() {
        return roles;
    }
}
```

This class protects state across multiple layers:

- A `final` class prevents subclasses from altering the object's contract.
- `private final` fields cannot be reassigned in normal Java code.
- The constructor validates required data before the object can be used.
- `List.copyOf()` creates an unmodifiable copy of the input list, preventing the caller from modifying the original list and thereby changing the profile's state.
- There are no setters or methods that mutate state.

`List.copyOf()` only protects the list structure; it does not create a deep copy of each element. If an element is a mutable object, the caller can still mutate that object. To achieve deep immutability, use immutable elements or copy/normalize each element upon receiving the data.

For arrays, copy both on input and on return:

```java
public final class Digest {
    private final byte[] bytes;

    public Digest(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }
}
```

If you only declare `private final byte[] bytes` while keeping the array passed by the caller, the caller can still modify data inside the object. Likewise, directly returning the internal array from a getter exposes mutable state.

### 2.1. When should `final` not be used?

Do not force every field to be `final`. If business logic requires state to change over time, model it as mutable state with clear ownership and synchronization rules. For example, counters can use `AtomicLong`, and shared state can use `volatile` or locks when appropriate. Do not use reflection to mutate a `final` field in order to simulate a mutable object.

For configuration data that can be reloaded, separate the immutable snapshot from the reference pointing to the current snapshot:

```java
record AppConfig(String endpoint, int maxConnections) {}

final class ConfigService {
    private volatile AppConfig current;

    AppConfig current() {
        return current;
    }

    void reload(AppConfig next) {
        current = next;
    }
}
```

Each `AppConfig` is an immutable snapshot; the `current` field can change to switch to a new snapshot and uses `volatile` to publish the new reference to threads. This expresses the state-change requirement accurately without breaking the meaning of `final`.

## 3. Final field semantics in the Java Memory Model

JLS §17.5 specifies a special mechanism for `final` fields. When a constructor writes a value to a `final` field and finishes, a *freeze action* occurs for that field. If the object is constructed properly, other threads that only see the object after the constructor finishes are guaranteed to read the `final` value assigned in the constructor.

For example:

```java
final class Coordinates {
    final int x;
    final int y;
    int labelCode;

    Coordinates(int x, int y) {
        this.x = x;
        this.y = y;
        this.labelCode = 7;
    }
}
```

If the object finishes construction and its reference is then shared with another thread, the Java Memory Model guarantees that the thread reads the correct `x` and `y`. The `labelCode` field does not have the special guarantee of `final`; if the object is shared without a suitable happens-before relationship, another thread might not yet observe the value `7`.

This point is often misunderstood: `final` supports immutability and visibility of that field's initialized value, but it does not turn the entire object into a synchronized memory region. Mutable fields still require proper publication and synchronization mechanisms.

### 3.1. Do not let `this` escape the constructor

For the freeze action to be meaningful, do not publish the `this` reference to another thread before the constructor completes. The following example is unsafe:

```java
final class BrokenConfig {
    static volatile BrokenConfig published;
    final int timeoutMillis;

    BrokenConfig(int timeoutMillis) {
        published = this;          // this escapes too early
        this.timeoutMillis = timeoutMillis;
    }
}
```

Another thread might read `published` after the reference is written but before the constructor assigns `timeoutMillis`. In that case, the field could hold the default value `0`; declaring `final` cannot rescue an object published before initialization completes.

Assign all fields completely first, and only share the object after the constructor finishes:

```java
final class Config {
    static volatile Config published;
    final int timeoutMillis;

    Config(int timeoutMillis) {
        this.timeoutMillis = timeoutMillis;
        published = this; // Constructor assigned the field before publishing.
    }
}
```

In practical design, it is better to avoid self-publishing `this` inside a constructor. Let a factory or an object-management layer share the reference after `new` completes. Standard publication techniques such as `volatile`, `synchronized`, static initialization, or concurrent collections are still necessary when the object also has mutable fields.

### 3.2. State of referenced objects

The JLS also guarantees that when a thread sees a properly initialized `final` reference, it also sees the state of the referenced object or array at least as up to date as of the freeze action. This is useful for object graphs built completely inside a constructor.

However, post-constructor modifications on a child object are not automatically synchronized merely because the path to that object starts with a `final` field. For example, a `final List` whose elements can be added or removed later still needs its own synchronization rules.

## 4. Distinguishing compile-time constants from `final` references

A *constant variable* per the JLS is a `final` variable of primitive type or `String` initialized with a constant expression. The compiler may replace uses with the constant value directly at compile time:

```java
public final class Limits {
    public static final int MAX_RETRIES = 3;
    public static final String API_VERSION = "v2";

    public static final java.time.Duration TIMEOUT =
            java.time.Duration.ofSeconds(5);
}
```

`MAX_RETRIES` and `API_VERSION` are constant variables; `TIMEOUT` is not a constant variable even though it is `static final`. For constant variables, client code may have had the value inlined into bytecode by the compiler. If a library changes `MAX_RETRIES` from `3` to `5`, old clients may continue using `3` until they are recompiled.

`static final` on an object reference is still useful to guarantee the reference is not reassigned, but it does not mean the compiler always inlines the object into bytecode. For example, a `static final Map` or `static final Duration` is a reference initialized when the class runs.

Do not use compile-time constants for values that need to be dynamically updated from configuration. For parameters that vary by environment or need reloading, use an immutable configuration object and publish a new snapshot through an explicitly managed mutable reference.

## 5. How does `final` assist JVM optimization?

The JLS gives the compiler and JVM greater freedom when reading `final` fields compared to mutable fields. According to JLS §17.5, the compiler can:

- Keep the value of a `final` field in a register and avoid reloading it from memory when an ordinary field would have to be reloaded.
- Move reads of a `final` field across certain synchronization barriers or method calls that would have to be handled more conservatively for a mutable field.
- Leverage the invariance of the field's value to simplify expressions and optimize compiled code.

For example, if a configuration object has `final int timeoutMillis`, the JVM can optimize reads because the value is not allowed to change during the object's lifetime under normal rules. With a mutable field, the JVM must preserve the possibility that the value changes and may need to re-read it.

This should not be interpreted as meaning every `final` field is constant-folded or every program becomes faster simply by adding `final`. Actual optimization depends on usage, inlining, profiling, and JIT decisions. Design the data correctly first; benchmark with a representative workload if performance is a goal to be measured.

### 5.1. Why does mutating `final` via reflection cause problems?

Suppose a constructor assigns `x = 1`, and later a library uses reflection to change `x` to `2`. Other code may already have been JIT-compiled under the assumption that `x` does not change, keeping the old value in a register or reordering reads. The JLS permits certain non-intuitive observation outcomes when `final` is modified outside the constructor.

Mutating `final` after an object has been used also causes issues with:

- **Correctness:** different parts of the code may observe different values.
- **Thread safety:** other threads have no simple rule to know when the new value is published.
- **Security:** an object designed to be immutable—for example, one carrying identity data or security state—can be modified after passing validation.
- **JVM optimization:** the compiler must guard against mutation paths outside the constructor, weakening immutability assumptions.

## 6. JEP 500 in JDK 26: Prepare to Make Final Mean Final

JEP 500 is introduced in JDK 26. Its goal is to prepare the ecosystem for a future JDK release in which deep reflection cannot mutate `final` fields by default. JDK 26 begins with warnings so development teams can identify libraries still relying on this behavior and update them before a stricter default policy takes effect.

JDK 26 emits a warning when code uses mutation methods via deep reflection to illegally mutate a `final` instance field. The first warning per module identifies the mutated field and the module performing the mutation. The program continues under the default `warn` mode, but warnings should be addressed rather than treated as harmless log messages.

The mutation methods listed in the JDK 26 documentation include:

- `Field.set(Object, Object)` and its variants `setBoolean`, `setByte`, `setChar`, `setInt`, `setLong`, `setFloat`, `setDouble`.
- `MethodHandles.Lookup.unreflectSetter(Field)` to create a `MethodHandle` with write access to a reflected `final` field.

This rule targets `final` instance fields not belonging to a record class or hidden class. `static final` fields, record fields, and hidden-class fields do not become writable merely by enabling these permission flags. `setAccessible(true)` only suppresses certain access checks; it does not by itself grant permission to mutate `final`.

### 6.1. Opening packages and allowing mutation are two different things

For deep reflection to access a private member, the package of the class declaring the field may have to be opened to the module performing the access. However, `--add-opens` only resolves module access boundaries; it does not grant permission to mutate `final` fields under JEP 500.

Mutation permission is granted separately via `--enable-final-field-mutation` to the module containing the code performing the mutation. Even when a module is granted permission, writing must still satisfy `Field` access conditions and restrictions on which field kinds may be mutated. Do not use `--add-opens` as a substitute for the `--enable-final-field-mutation` flag.

### 6.2. The `--illegal-final-field-mutation` modes

JDK 26 provides modes to detect or block unauthorized mutation:

| Mode | Behavior |
|---|---|
| `allow` | Allows illegal mutation without warning |
| `warn` | Allows mutation but warns on the first occurrence per module; this is the JDK 26 default |
| `debug` | Like `warn`, and also prints a warning and stack trace for every mutation |
| `deny` | Blocks illegal mutation; `Field.set()` throws `IllegalAccessException` |

`allow` and `warn` are temporary compatibility modes. JDK documentation notes that `--illegal-final-field-mutation` will be removed in a future JDK release; `deny` will become the default in the future. Do not rely on `allow` mode as a long-term configuration.

Example running an application in the JDK 26 default mode:

```bash
java Application
```

To locate the exact library and call stack mutating the field:

```bash
java --illegal-final-field-mutation=debug Application
```

To test compatibility with the strict future policy:

```bash
java --illegal-final-field-mutation=deny Application
```

Running `deny` in CI or test environments helps detect dependencies needing updates early. If an application currently has modules with intentional mutation enabled, review and scope that permission to specific modules; do not grant it broadly to the entire classpath unnecessarily.

### 6.3. Scoped permission with `--enable-final-field-mutation`

If a library cannot yet be replaced and genuinely requires mutation during a transition period, JDK 26 allows granting permission to the module invoking the mutation:

```bash
# Mutation code running on the classpath (unnamed module)
java --enable-final-field-mutation=ALL-UNNAMED Application

# Mutation code belonging to named modules
java --enable-final-field-mutation=MyApplication,LegacyMapper Application
```

`ALL-UNNAMED` grants permission to code in unnamed modules. For named modules, list the module names needing permission, separated by commas. This flag does not open packages of the target module; deep reflection requirements must still be satisfied separately.

Use this flag only as a controlled exception after identifying which library needs the permission and why it cannot yet be removed. Document the enabled module, related dependency, and the plan to remove the flag after upgrading the library.

## 7. Tracking mutations with JFR

When JFR is enabled, the JDK records the `jdk.FinalFieldMutation` event for mutations via deep reflection or `Lookup.unreflectSetter`. The event includes the declaring class name, field name, thread, and stack trace to trace back to the library causing the mutation.

Example running an application with JFR recording:

```bash
java -XX:StartFlightRecording:filename=final-field-mutations.jfr \
     Application

jfr print --events jdk.FinalFieldMutation final-field-mutations.jfr
```

If no events appear in the recording, do not conclude that the entire system is definitely free of mutations. Combine JFR with `--illegal-final-field-mutation=debug`, exercise critical business flows, and inspect dependencies likely to use deep reflection.

## 8. Alternatives to mutating `final` after the constructor

When warnings indicate a library is mutating a `final` field, address it at the right design layer:

| Legacy need | Recommended design |
|---|---|
| Framework creates an empty object then assigns `private final` fields | Use constructor binding, factory, or creator/record support from the framework |
| Need to set many fields at object creation | Use a full constructor or a builder that constructs a complete object once |
| Need to change configuration at runtime | Swap an immutable snapshot via a `volatile` reference or appropriate synchronization |
| Need to update mutable state | Use properly encapsulated and synchronized mutable fields, or atomic/concurrent abstractions |
| Legacy library mutates a field of another dependency | Upgrade, replace, or fix the library to use the dependency's official API |

Records are a suitable choice for many value-carrying data types. For a serializable record, deserialization invokes the canonical constructor, allowing validation and normalization before constructing the object. This is a better model than creating an object in an invalid state and mutating fields afterward.

Java serialization has its own handling mechanism to continue supporting `Serializable` classes, including classes with `final` fields; JEP 500 is not intended to break that compatibility. That exception is for the controlled serialization mechanism and does not mean every mapping or deep reflection library is permitted to mutate `final` fields. Deserializing untrusted data still carries security risks and requires appropriate filtering and validation.

## 9. Checklist for upgrading applications to JDK 26

- [ ] Identify data classes that can be represented as immutable objects; use `private final` and validating constructors.
- [ ] Do not let `this` escape the constructor before all `final` fields are assigned.
- [ ] Check reference fields holding collections, arrays, or mutable objects; make defensive copies or use immutable types where needed.
- [ ] Distinguish compile-time constants from `static final` object references; recompile clients if a constant variable in a library changes.
- [ ] Run the full test suite and serialization, dependency injection, object mapping, and mocking flows on JDK 26.
- [ ] Use default `warn` to surface warnings; use `debug` or JFR to pinpoint exact modules and call stacks.
- [ ] Test `--illegal-final-field-mutation=deny` in CI to detect incompatible dependencies.
- [ ] Upgrade or replace libraries mutating `final` fields; prefer constructor, factory, or record binding.
- [ ] If mutation cannot yet be removed, grant `--enable-final-field-mutation` only to required modules and record the transitional exception.
- [ ] Do not treat `--add-opens` as permission to mutate `final` fields, and do not keep `allow` as a long-term production configuration.

`final` is both a data-design contract and vital information for the Java Memory Model and JVM. JDK 26 begins making that contract's integrity clearer at runtime. Applications that leverage constructors, immutable data, and safe publication will depend less on deep reflection, behave more predictably under multithreading, and be ready for future JDK releases that tighten mutation.

## References

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500)
- [Java SE 26 Migration Guide: Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
- [Java SE 26 API: Field](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html)
- [Java SE 26 API: Mutation Methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html)
- [Java SE 26 JLS §17.5: final Field Semantics](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-17.html#jls-17.5)
- [Java SE 26 API: Record](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html)
- [Java SE 26 API: Serializable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Serializable.html)
