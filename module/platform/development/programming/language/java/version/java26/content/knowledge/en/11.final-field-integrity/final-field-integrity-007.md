# Constructors, Factories, and Designs Avoiding Post-Initialization Mutation

An object with strong integrity should complete setting its required state during creation. `final` fields express that a field's reference is assigned once in a constructor or initializer and not replaced afterward. Constructors, static factories, and builders are the tools to produce an already-valid object before publishing it to the rest of the program.

This topic becomes even more important starting in JDK 26. JEP 500 begins warning when code uses deep reflection to mutate `final` fields after initialization. That warning prepares for a later phase in which unauthorized mutation will be denied by default. Properly designing constructors and factories keeps applications independent of reflection's ability to break `final`.

## 1. What does `final` protect?

For `final` instance fields, Java requires the field to be assigned in a constructor or class initializer and prevents it from being reassigned in normal Java code after the constructor completes. `static final` fields are assigned at declaration or in a static initializer. These are language rules governing normal Java source code.

`final` protects the reference or value of the field; it does not automatically make the entire object graph immutable:

```java
import java.util.List;

final class User {
    private final List<String> roles;

    User(List<String> roles) {
        this.roles = roles;
    }

    List<String> roles() {
        return roles;
    }
}
```

The `roles` reference cannot be reassigned to a different list after the constructor, but the original list can still be mutated via an external reference or via the value returned by `roles()`. To create an immutable snapshot, copy the input data and do not expose mutable structures.

`final` fields also carry safe-initialization semantics in the Java Memory Model. When a constructor finishes normally and `this` does not escape externally before initialization completes, other threads can observe the established values of `final` fields upon receiving a reference to the object. This is no reason to omit safe publication or synchronization for mutable state changed after the constructor.

## 2. Constructors must produce a valid state

A constructor is the right place to:

- Validate required parameters and reject invalid data.
- Normalize input data before assignment.
- Create defensive copies for mutable collections, maps, or arrays.
- Assign all `final` fields so the object has no half-initialized state.

Example:

```java
import java.util.Collection;
import java.util.Objects;
import java.util.Set;

public final class AccessPolicy {
    private final String tenantId;
    private final Set<String> permissions;

    public AccessPolicy(String tenantId, Collection<String> permissions) {
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        if (tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must not be blank");
        }
        this.permissions = Set.copyOf(
                Objects.requireNonNull(permissions, "permissions"));
    }

    public String tenantId() {
        return tenantId;
    }

    public Set<String> permissions() {
        return permissions;
    }
}
```

`Set.copyOf` creates an unmodifiable snapshot and does not retain the mutable collection passed by the caller. If the caller modifies the original collection after the constructor, `AccessPolicy` does not change. `Set.copyOf` is a shallow copy: if elements inside are mutable objects, those objects can still change. Therefore, element types should also be immutable or copied separately.

Validate parameters before assigning if validation can fail. This prevents the constructor from leaving an escaped object that is only partially assigned. If the constructor throws an exception, no object is returned to the caller as a valid instance.

## 3. Static factories create complete objects

A static factory is a static method that returns an already-constructed instance. It can carry a domain-meaningful name, validate data, choose an implementation, or return a shared instance. A factory does not need to create an object and then use reflection or setters to populate `final` fields.

```java
import java.util.Collection;
import java.util.Objects;
import java.util.Set;

public final class AccessPolicy {
    private final String tenantId;
    private final Set<String> permissions;

    private AccessPolicy(String tenantId, Collection<String> permissions) {
        Objects.requireNonNull(tenantId, "tenantId");
        if (tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must not be blank");
        }
        this.tenantId = tenantId;
        this.permissions = Set.copyOf(permissions);
    }

    public static AccessPolicy of(
            String tenantId,
            Collection<String> permissions) {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(permissions, "permissions");

        if (tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must not be blank");
        }
        return new AccessPolicy(tenantId, permissions);
    }
}
```

The `of(...)` factory clearly expresses how to create a policy from input data. A private constructor retains control of instantiation within the class. The returned object already has all required fields populated.

A factory can read configuration, parse data, or select an implementation before calling the constructor. Distinguish the data-preparation step from mutating state after the object has been published. If the object needs to be registered with an event bus or registry, construct the complete instance first, then register it afterward:

```java
import java.util.Objects;

public final class PriceListener {
    private final PricingRules rules;

    private PriceListener(PricingRules rules) {
        this.rules = Objects.requireNonNull(rules);
    }

    public static PriceListener register(
            PricingRules rules,
            EventBus eventBus) {
        PriceListener listener = new PriceListener(rules);
        eventBus.register(listener); // Constructor has completed.
        return listener;
    }
}
```

If registration fails, the factory should handle unregistering or cleaning up created resources per `EventBus`'s contract. Do not let a constructor invoke callbacks, start threads, or register `this` while the object's fields are not yet finished being set.

## 4. Builders for objects with many options

When an object has many optional parameters, a builder makes call sites easier to read. A builder can be mutable during the configuration phase; the resulting object must still be constructed completely inside `build()`. The builder should not continue sharing its mutable collections with the created instance.

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ReportOptions {
    private final Path output;
    private final List<String> columns;

    private ReportOptions(Builder builder) {
        this.output = Objects.requireNonNull(builder.output, "output");
        this.columns = List.copyOf(builder.columns);
    }

    public static Builder builder() {
        return new Builder();
    }

    public Path output() {
        return output;
    }

    public List<String> columns() {
        return columns;
    }

    public static final class Builder {
        private Path output;
        private final List<String> columns = new ArrayList<>();

        public Builder output(Path output) {
            this.output = output;
            return this;
        }

        public Builder addColumn(String column) {
            columns.add(Objects.requireNonNull(column));
            return this;
        }

        public ReportOptions build() {
            if (columns.isEmpty()) {
                throw new IllegalStateException("At least one column is required");
            }
            return new ReportOptions(this);
        }
    }
}
```

`ReportOptions` only receives a snapshot from the builder via `List.copyOf`. After `build()` returns, subsequent `addColumn()` calls on the builder do not change the already-created object. `build()` can be called multiple times to create multiple distinct snapshots.

A builder is not a reason to add setters to the resulting object. Keep setters on the builder; keep the final instance's fields `private final`.

## 5. Defensive copying for collections and arrays

The JDK's immutable collection APIs are useful when creating snapshots:

| Input data | How to create a snapshot | Notes |
|---|---|---|
| `List<T>` | `List.copyOf(input)` | Resulting collection is unmodifiable; mutable elements can still change |
| `Set<T>` | `Set.copyOf(input)` | Does not retain the original collection; iteration order should not be relied upon as a contract |
| `Map<K,V>` | `Map.copyOf(input)` | Shallow copy of both keys and values; does not accept null keys/values |
| Array | `input.clone()` | Must clone on input and on return if bidirectional protection is needed |
| Date/time | Prefer `Instant`, `LocalDate`, `Duration` | Avoid retaining legacy mutable types such as `Date` unless needed for compatibility |

Example with arrays:

```java
import java.util.Objects;

public final class KeyMaterial {
    private final byte[] encoded;

    public KeyMaterial(byte[] encoded) {
        this.encoded = Objects.requireNonNull(encoded).clone();
    }

    public byte[] encoded() {
        return encoded.clone();
    }
}
```

Cloning prevents callers from modifying the internal array via either the original array or the returned array. For secret data, copying creates extra copies in memory; plan sensitive-data clearing carefully and do not log contents. If using a `SecretKey` type or specialized key-management API, prefer that API's contract instead of holding unmanaged byte-array copies yourself.

A `Collections.unmodifiableList(input)` wrapper only blocks modifications through the wrapper; if the caller still holds `input`, they can still mutate the contents behind the wrapper. To create a snapshot, use `List.copyOf(input)` or copy first before wrapping.

## 6. Avoiding letting `this` escape the constructor

An object should not be published to other code before its constructor completes. Common error-prone cases:

- Calling an overridable method from a constructor.
- Registering `this` with a listener, event bus, or registry.
- Passing `this` to a callback, executor, or new thread.
- Starting a thread that might read the object before fields are finished being set.

Example to avoid:

```java
import java.util.Objects;

public final class CacheRefresher {
    private final Config config;

    public CacheRefresher(Config config, EventBus bus) {
        bus.register(this); // this escapes before the constructor finishes.
        this.config = Objects.requireNonNull(config);
    }
}
```

Fix the design by assigning fields first and registering after the constructor has returned, typically via a factory or lifecycle owner:

```java
import java.util.Objects;

public final class CacheRefresher {
    private final Config config;

    private CacheRefresher(Config config) {
        this.config = Objects.requireNonNull(config);
    }

    public static CacheRefresher create(Config config, EventBus bus) {
        CacheRefresher refresher = new CacheRefresher(config);
        bus.register(refresher);
        return refresher;
    }
}
```

A factory does not eliminate every concurrency issue, but it creates a clear boundary: the instance is shared only after the constructor completes. If startup or resource-closing actions exist, manage them with an explicit lifecycle API; do not use reflective field mutation to inject state after initialization.

## 7. Constructor binding instead of field injection into `final`

Some legacy frameworks instantiate a bean using an empty constructor and then use deep reflection to write fields, including `final` fields. That practice conflicts with preserving `final` integrity and will face stricter restrictions as the JDK moves toward denying illegal mutations.

Prefer:

- Constructor injection for required dependencies.
- Static factories or factories invoked by the dependency injection container.
- Constructor binding for JSON/configuration binding.
- Records or appropriate immutable types for data-only DTOs.
- Framework versions that support current JDKs and do not require mutating `final` fields after construction.

Example DTO that can use a record when components fit:

```java
import java.net.URI;
import java.time.Duration;
import java.util.Objects;
import java.util.Set;

public record ServerConfig(
        URI endpoint,
        Duration requestTimeout,
        Set<String> allowedHosts) {

    public ServerConfig {
        Objects.requireNonNull(endpoint, "endpoint");
        Objects.requireNonNull(requestTimeout, "requestTimeout");
        allowedHosts = Set.copyOf(Objects.requireNonNull(allowedHosts, "allowedHosts"));
        if (requestTimeout.isNegative() || requestTimeout.isZero()) {
            throw new IllegalArgumentException("requestTimeout must be positive");
        }
    }
}
```

Records automatically provide `final` components and a canonical constructor. The compact constructor enables validating, normalizing, and copying before values are stored. However, a record is still only shallowly immutable if a component is a mutable object.

If a library does not yet support constructor binding, upgrade or replace the library. Do not assume `setAccessible(true)` is always sufficient to write `final` fields; starting in JDK 26, there is also a separate mutation-permission mechanism.

## 8. JDK 26 and JEP 500: warnings when mutating `final` via deep reflection

JEP 500, **Prepare to Make Final Mean Final**, is implemented starting in JDK 26. Its goal is to transition toward *integrity by default*: Java code can rely on the commitment that `final` values are not arbitrarily altered after an object is initialized.

The relevant mutation methods include:

- `Field.set(Object, Object)` and variants `setBoolean`, `setInt`, `setLong`, `setFloat`, `setDouble`, ...
- `MethodHandles.Lookup.unreflectSetter(Field)` to obtain a setter handle for a reflected field.

In JDK 26 and JDK 27, the first time a module performs an illegal deep-reflection mutation, a warning is emitted by default. Mutation can still continue in `warn` mode, but applications must address the warning because a future JDK will reject those operations by default.

Mutation capability is more restricted than merely calling `setAccessible(true)`:

1. `setAccessible(true)` must succeed. If the target class is in another module, access conditions must be satisfied, typically by opening the package to the calling module; same-module or `public` fields in exported packages may satisfy the corresponding access rules.
2. The calling module must be granted capability via `--enable-final-field-mutation`.
3. Mutation methods only permit modifying eligible `final` instance fields. `static final` fields, record-class fields, and hidden-class fields cannot be mutated via this mechanism.

`--add-opens` or `setAccessible(true)` alone does not grant mutation capability. Conversely, `--enable-final-field-mutation` does not by itself grant deep access to the target class. Access permission and capability are two separate conditions. JEP 500 focuses on writing `final` fields; it does not forbid reading fields via reflection and does not change how non-`final` fields are written.

These rules concern mutation through the reflection/`MethodHandles` APIs named in JEP 500. They do not forbid assigning `final` fields in valid constructors or initializers, nor do they turn a mutable collection into an immutable one.

## 9. Runtime flags for detection and testing

JDK 26 supports two groups of flags:

| Flag | Meaning |
|---|---|
| `--illegal-final-field-mutation=allow` | Allows illegal mutation without warning; should only be used temporarily during investigation |
| `--illegal-final-field-mutation=warn` | Allows mutation but warns on the first occurrence per module; this is the default of JDK 26 and JDK 27 |
| `--illegal-final-field-mutation=debug` | Allows mutation and prints a warning with a stack trace for every mutation |
| `--illegal-final-field-mutation=deny` | Denies illegal mutation; `Field.set` throws `IllegalAccessException` |
| `--enable-final-field-mutation=ALL-UNNAMED` | Grants capability to code on the classpath (unnamed modules) |
| `--enable-final-field-mutation=moduleA,moduleB` | Grants capability to the listed modules on the module path |

Example running a classpath application to locate libraries mutating `final`:

```bash
java --illegal-final-field-mutation=debug -jar application.jar
```

After identifying and updating the relevant libraries, run in strict mode:

```bash
java --illegal-final-field-mutation=deny -jar application.jar
```

`deny` mode helps detect dependencies on behavior that will be rejected in the future early. If an unreplaceable library requires a temporary exception, grant capability only to the module that genuinely needs it while ensuring the target package is opened as required. Example for classpath code:

```bash
java --enable-final-field-mutation=ALL-UNNAMED -jar application.jar
```

This is an operational exception, not a long-term design fix. `--illegal-final-field-mutation` is a transitional flag and will be removed in the future; do not build long-term production configurations around `allow` or `warn`.

## 10. Library upgrade and testing workflow

When migrating an application to JDK 26 or later, follow this order:

1. Run the application in default mode and collect `final`-field mutation warnings.
2. Run with `--illegal-final-field-mutation=debug` to identify the mutating module, class, and stack trace.
3. Update frameworks or libraries to versions supporting constructor binding, factories, or records; check library release notes.
4. For custom code, replace field injection and reflective setters with constructors/factories; use builders only during object construction.
5. Add defensive copies for collections, maps, and arrays; inspect nested mutable components.
6. Run integration tests with `--illegal-final-field-mutation=deny` and address any `IllegalAccessException`.
7. Retain `--enable-final-field-mutation` only for modules with a genuine evaluated need; document the reason, package-opening scope, and removal plan.
8. Inspect the JFR `jdk.FinalFieldMutation` event if you need to observe mutations under real workloads.

Do not merely suppress warnings to keep logs clean. Warnings are evidence of a dependency that may fail when the runtime switches to denying mutation by default.

## 11. Key takeaways

- Assign required `final` fields in constructors or initializers; return the object only after it is valid.
- Static factories provide naming and control over instantiation; builders may be mutable but must create a snapshot in `build()`.
- Copy collections using `List.copyOf`, `Set.copyOf`, `Map.copyOf`; clone arrays on input and return if bidirectional protection is needed.
- `final` does not create deep immutability; the referenced object can still be mutable.
- Do not let `this` escape the constructor via listeners, callbacks, threads, or overridable methods.
- Prefer constructor injection, factories, and record binding over field injection into `final`.
- Starting in JDK 26, JEP 500 warns on deep-reflection mutation; JDK 26/27 default to `warn`, while `deny` tests compatibility with future changes.
- `--enable-final-field-mutation` is only an intentional exception; `--add-opens` alone does not grant permission to mutate `final`.

## References

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500)
- [Java SE 26 Migration Guide: Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
- [Java SE 26 API: Mutation methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html)
- [Java SE 26 API: Field](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html)
- [Java SE 27 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Inside Java: Avoiding Final Field Mutation](https://inside.java/2026/04/27/avoiding-final-field-mutation/)
- [Inside Java: Quality Outreach — JDK 26 Final Field Mutation Warnings](https://inside.java/2026/05/15/quality-heads-up/)
- [Java Language Specification: Final Field Semantics](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html)
