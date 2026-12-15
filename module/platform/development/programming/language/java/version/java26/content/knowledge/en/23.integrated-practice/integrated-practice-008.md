# Detecting Final Field Mutation and Fixing Design or Dependencies

Fields declared `final` are designed to receive their value during object initialization and retain that value after the constructor completes. However, some libraries have used deep reflection to write into `private final` fields after an object has already been constructed—often to deserialize data, inject dependencies, build test fixtures, or map database records. That practice breaks Java's immutability assumptions and can cause the JVM to optimize based on the initial value while reflective code writes a different value.

JEP 500 — Prepare to Make Final Mean Final — begins tightening this behavior in JDK 26. When code uses deep reflection to mutate a `final` instance field, JDK 26 emits a warning the first time a module performs that operation. JDK 27 retains warning mode by default. A future JDK release is expected to reject unauthorized mutations with `IllegalAccessException`. Therefore, when upgrading, you should identify the library mutating fields, move object creation to constructors/factories, or replace the dependency with one supporting proper initialization.

This is an official JDK 26 runtime behavior change, not a preview or incubator API. The options `--illegal-final-field-mutation` and `--enable-final-field-mutation` are compatibility controls during the transition period; they do not turn post-construction `final` mutation into a sustainable design.

## 1. Why Mutating `final` After Object Creation Is a Problem

Consider a configuration object:

```java
public final class EndpointConfig {
    private final URI endpoint;
    private final Duration timeout;

    public EndpointConfig(URI endpoint, Duration timeout) {
        this.endpoint = Objects.requireNonNull(endpoint);
        this.timeout = Objects.requireNonNull(timeout);
    }

    public URI endpoint() {
        return endpoint;
    }

    public Duration timeout() {
        return timeout;
    }
}
```

The constructor establishes all required state before the object is published to the rest of the application. `final` fields allow readers and the JVM to rely on the assumption that field values do not change after construction completes.

`final` on a reference does not make the referenced object immutable. For instance, a `final List` prevents assigning another list to the field, but does not prevent calling `add` or `remove` on that list. If immutable data is needed, you must also control the inner object's state, such as using `List.copyOf` to create an unmodifiable copy.

Mutating `final` fields after construction causes several problems:

- Other code may already have read the old value or published the object to another thread.
- The JVM may optimize reads of `final` fields based on `final` semantics; reflective mutation is not a standard state-update mechanism applications can rely upon.
- Objects can temporarily exist in an invalid state, such as missing dependencies or configuration populated only after a method runs.
- Behavior can vary across runtimes, JDK vendors, compilation approaches, and field types.

If a value needs to change during an object's lifecycle, model it as mutable state with a clear API and synchronization rules. If a value must be immutable, pass it into a constructor or factory before publishing the object.

## 2. Identifying the Exact Scope of JEP 500

JEP 500 focuses on mutating `final` instance fields via deep reflection. A common case is a library obtaining a `Field`, calling `setAccessible(true)` or `trySetAccessible()`, and then calling `Field.set(...)` or one of `Field.setInt()`, `setLong()`, `setBoolean()`, etc., to write a value.

The following methods are referred to as mutation methods in Java SE:

- `Field.set(Object, Object)` and variants `setBoolean`, `setByte`, `setChar`, `setInt`, `setLong`, `setFloat`, `setDouble`.
- `MethodHandles.Lookup.unreflectSetter(Field)` when creating a `MethodHandle` with write access to a `final` field.

Situations to distinguish:

| Field/activity | Writability via reflection |
|---|---|
| Normal, non-final field | Follows standard Java/module access rules |
| Non-static `final` field of an ordinary class | Controlled by accessibility, mutating module, and `illegal-final-field-mutation` mode |
| `static final` field | Cannot be written by `Field` mutation methods |
| `final` field in a `record` | Cannot be written by `Field` mutation methods |
| `final` field in a hidden class | Cannot be written by `Field` mutation methods |
| Reading a `final` field | Not a mutation; reading is not prohibited by JEP 500 |
| Assigning a `final` field in a constructor/initializer per Java language rules | Valid, not a deep-reflection mutation |

`setAccessible(true)` only requests bypassing standard Java access checks when module rules permit. It does not by itself grant permission to mutate `final` fields. For `final` instance fields, write access also depends on whether the calling code's module is permitted to mutate `final` fields and whether the package declaring the field is open to that module.

`--add-opens` alone does not permit mutating `final` fields. It only satisfies the package openness requirement for deep reflection. `--enable-final-field-mutation` controls the module of the code performing the mutation; these are two separate conditions.

`VarHandle` is not a workaround to write `final` fields either. If a `VarHandle` references a `final` field, write and atomic-update access modes are unsupported. `unreflectSetter(Field)` obeys the same mutation rules as `Field.set`.

## 3. Reproducing a Reflective `final` Mutation Case

Here is code of the sort that can appear in a legacy mapping or injection library:

```java
import java.lang.reflect.Field;
import java.net.URI;

EndpointConfig config = new EndpointConfig(
        URI.create("https://api.example.test"),
        Duration.ofSeconds(2));

Field endpointField =
        EndpointConfig.class.getDeclaredField("endpoint");

if (!endpointField.trySetAccessible()) {
    throw new IllegalStateException("Cannot access endpoint field");
}

// JDK 26/27: this operation may emit a warning.
endpointField.set(config, URI.create("https://other.example.test"));
```

On the classpath, the target class's package usually resides in the unnamed module; with named modules, the package must be opened to the calling module for `trySetAccessible()` to succeed. Beyond that, writing a `final` instance field is still governed by the `final`-field mutation rules.

In JDK 26 and JDK 27, the default `warn` mode still allows illegal operations to proceed while emitting a warning on a module's first mutation. This is a transition period to discover dependencies. Do not treat the fact that a program still runs as proof that the code is compatible with future policy.

## 4. Finding Mutation Sites via Warnings and Stack Traces

### Default Warning on JDK 26/27

Warnings typically identify:

- The `final` field name.
- The class declaring the field.
- The class performing the mutation.
- The module and JAR location of the calling code.

Example message format:

```text
WARNING: Final field endpoint in class com.example.EndpointConfig
has been mutated reflectively by class com.vendor.mapper.FieldWriter
in unnamed module (file:/app/lib/legacy-mapper.jar)
WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release
unless final field mutation is enabled
```

By default, only the first warning per mutating module is emitted. A library may mutate multiple fields or mutate the same field repeatedly without logs emitting a warning for each occurrence. To find all call sites, run in debug mode.

### Running with `--illegal-final-field-mutation=debug`

```powershell
java --illegal-final-field-mutation=debug -jar application.jar
```

Debug mode emits a warning and stack trace for every illegal `final`-field mutation via deep reflection. The stack trace helps pinpoint the exact library method, the application class that invoked the library, and the JAR containing that code.

Put this option into test or staging environments with representative workloads. Exercise startup flows, deserialization, requests, background jobs, plugins, ORM, and rarely called features. Running only a startup smoke test may miss mutations triggered solely when reading a specific data format or hitting a specific endpoint.

### Using JFR Event `jdk.FinalFieldMutation`

When Java Flight Recorder is enabled, the JVM provides the `jdk.FinalFieldMutation` event for `final` instance field mutations via deep reflection and cases using `Lookup.unreflectSetter(Field)` to obtain a writable `MethodHandle`.

Record a flight recording:

```powershell
java -XX:StartFlightRecording=filename=final-field-mutations.jfr -jar application.jar
```

After the application runs through the target workload:

```powershell
jfr print --events jdk.FinalFieldMutation final-field-mutations.jfr
```

The event includes the declaring class, field name, executing thread, and stack trace. JFR is useful when you need a time-stamped trace, want to correlate mutation events with requests or execution paths, and analyze the recording after the workload completes.

Do not stop at the field name. Identify the library and JAR version in the stack trace, determine why the library needs to write the field, and check whether a newer version supports constructor binding, creators, records, or another initialization mechanism.

## 5. Testing with `deny` Mode

JDK 26/27 supports these modes:

| Option | Behavior |
|---|---|
| `--illegal-final-field-mutation=allow` | Allows illegal mutations without warnings |
| `--illegal-final-field-mutation=warn` | Allows illegal mutations, warning on the first per module; this is the current default |
| `--illegal-final-field-mutation=debug` | Allows illegal mutations, emitting a warning and stack trace each time |
| `--illegal-final-field-mutation=deny` | Rejects illegal mutations; `Field.set` throws `IllegalAccessException` |

To uncover compatibility issues before a future JDK switches to `deny` by default, run tests with:

```powershell
java --illegal-final-field-mutation=deny -jar application.jar
```

During migration, run `deny` without enabling `--enable-final-field-mutation` for all modules. That way, execution paths still relying on deep-reflection mutation will surface failures during testing.

If an older dependency cannot be replaced immediately, you can temporarily allow the exact mutating module via `--enable-final-field-mutation`. For example, for code on the classpath:

```powershell
java --enable-final-field-mutation=ALL-UNNAMED -jar application.jar
```

For code on the module path, pass the list of mutating module names:

```powershell
java --enable-final-field-mutation=com.vendor.legacy.mapper,com.example.compat -m com.example.app/com.example.Main
```

This option permits code in the specified modules to perform reflective `final`-field mutations when the package declaring the field is accessible under module rules. It does not itself open the package of the module containing the target class.

If the target package must be opened for a legacy library, `--add-opens` may be needed for `setAccessible` to succeed, but it does not replace `--enable-final-field-mutation`. The example below is a temporary compatibility setup for code on the classpath:

```powershell
java --enable-final-field-mutation=ALL-UNNAMED --add-opens=com.example.domain/com.example.model=ALL-UNNAMED -jar application.jar
```

Use broad settings like `ALL-UNNAMED` only when you have confirmed the mutating code lives on the classpath and cannot yet be migrated. With named modules, prefer naming the specific module. Document the dependency, reason for keeping it, owner, and removal criteria in the upgrade plan.

`--illegal-final-field-mutation` is a transitional option expected to be removed in the future. `allow` should only be used temporarily while investigating; do not use it to hide warnings in production. `--enable-final-field-mutation` is a compatibility opt-in for specified modules; the ultimate goal remains removing the dependency on mutation.

## 6. Finding Call Sites in Source Code and Dependencies

Static search is helpful for finding code owned by the application team:

```powershell
rg -n "setAccessible|trySetAccessible|unreflectSetter|Field\.set|setInt\(|setLong\(|setBoolean\(" src
```

This search produces a list of sites to review, not proof that every match mutates a `final` field. `setAccessible` may only be reading a field; `Field.set` may write non-final fields; wrappers/helpers may obscure the actual call.

When reviewing dependencies:

1. Use stack traces from debug mode or JFR to identify the JAR, class, and method.
2. Read the library's release notes and check whether newer versions still use deep reflection to set `final` fields.
3. Inspect library configuration options: constructor binding, creators/factories, record support, custom deserializers, or immutable mapping.
4. Test the exact library version on JDK 26/27 with `--illegal-final-field-mutation=deny`.
5. If a dependency is unmaintained, evaluate replacing it or writing an application-managed adapter/factory.

`jdeps` cannot prove an application does not mutate `final` fields because mutations can happen via reflection, method handles, configuration, or dynamically loaded dependencies. `jdeprscan` is likewise not a detector for `final`-field mutation. Runtime warnings, debug mode, JFR, and `deny`-mode testing are the direct signals for this behavior.

## 7. Fixing the Design with Constructors or Factories

### Replacing Field Injection with Constructor Injection

Older designs often instantiate an incomplete object and rely on reflection to populate fields:

```java
final class PaymentService {
    private final PaymentGateway gateway;

    // Legacy framework creates instance first, then mutates field via reflection.
}
```

Switch to constructor injection:

```java
final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }
}
```

The dependency injection container should select the constructor and supply dependencies upon instantiation. If the current framework supports only field injection for this case, upgrade or switch the framework/binding strategy to support constructor injection.

### Using a Factory for Complex Configuration

Move reading, parsing, and configuration validation into a factory. The domain object receives only validated values:

```java
record EndpointConfig(URI endpoint, Duration timeout) {
    EndpointConfig {
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(timeout);

        if (!endpoint.isAbsolute()) {
            throw new IllegalArgumentException("Endpoint must be absolute");
        }
        if (timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("Timeout must be positive");
        }
    }

    static EndpointConfig from(Properties properties) {
        URI endpoint = URI.create(
                properties.getProperty("service.endpoint"));
        Duration timeout = Duration.ofMillis(
                Long.parseLong(properties.getProperty("service.timeout-ms")));
        return new EndpointConfig(endpoint, timeout);
    }
}
```

For records, the canonical constructor is where components are initialized. Record `final` fields cannot be written using `Field` mutation methods; mapping libraries must call the constructor or an appropriate creator.

### Using a Builder to Gather Inputs, Constructor to Freeze State

A builder does not need to mutate fields on the target object. The builder can be mutable while collecting inputs, and then construct a complete object:

```java
final class ClientOptions {
    private final URI baseUri;
    private final Duration timeout;
    private final int maxAttempts;

    private ClientOptions(Builder builder) {
        this.baseUri = Objects.requireNonNull(builder.baseUri);
        this.timeout = Objects.requireNonNull(builder.timeout);
        this.maxAttempts = builder.maxAttempts;
    }

    static final class Builder {
        private URI baseUri;
        private Duration timeout = Duration.ofSeconds(3);
        private int maxAttempts = 2;

        Builder baseUri(URI value) {
            this.baseUri = value;
            return this;
        }

        Builder timeout(Duration value) {
            this.timeout = value;
            return this;
        }

        Builder maxAttempts(int value) {
            this.maxAttempts = value;
            return this;
        }

        ClientOptions build() {
            if (maxAttempts < 1) {
                throw new IllegalArgumentException("maxAttempts must be positive");
            }
            return new ClientOptions(this);
        }
    }
}
```

The builder can mutate its own fields before `build()` is called. The `ClientOptions` object receives a snapshot of the values in its constructor and never needs mutation after creation.

## 8. Choosing Fixes by Dependency Type

| Mutation source | Preferred fix |
|---|---|
| Dependency injection | Switch to constructor injection or container-invoked factories |
| JSON/XML binder | Choose constructor/creator binding, a custom deserializer constructing a complete object, or a library version supporting immutable objects |
| ORM/data mapper | Use constructor mapping/immutable mapping if the framework supports it; otherwise map rows to a mutable persistence DTO and construct domain objects via constructor |
| Mocking/test fixture | Inject interfaces/collaborators via constructor; use factories or fixture builders instead of mutating fields on constructed objects |
| Configuration framework | Parse and validate configuration first, then construct an immutable config object |
| Plugin/serialization library | Upgrade the library, use serialization creators/proxies or formats supporting constructor binding; test old and new payloads |
| Unmaintained library | Replace the dependency or wrap it in a controlled adapter/factory; keep opt-in mutation during transition only if strictly unavoidable |

For ORMs, do not assume all frameworks support the same immutable entity model. Check constructor, proxy, lazy loading, dirty checking, and mapping requirements for the exact framework/version. If a framework requires a mutable persistence model, keep that model at the persistence boundary and convert to immutable domain objects after loading data.

For JSON/XML mapping, verify that the binder actually calls constructors/creators. Adding an annotation or enabling a setting named `immutable` is not enough; verify via integration tests on the target JDK and confirm no mutation warnings or events remain.

## 9. When State Genuinely Needs to Change

Not every field should be `final`. If a value represents legitimate mutable state over an object's lifetime, express that with an explicit API:

```java
final class RefreshableToken {
    private volatile Token currentToken;

    RefreshableToken(Token initialToken) {
        this.currentToken = Objects.requireNonNull(initialToken);
    }

    Token current() {
        return currentToken;
    }

    void refresh(Token newToken) {
        currentToken = Objects.requireNonNull(newToken);
    }
}
```

This example allows replacing the value via `refresh()` with `volatile` visibility semantics. If updates require compare-and-set, multi-step atomicity, or coordination across threads, consider `AtomicReference` and define concurrency invariants clearly.

Do not remove `final` merely to silence warnings. Before turning a field mutable, be able to answer:

- Which component is allowed to update it?
- When is an update allowed?
- Which threads may read/write concurrently?
- Is `volatile`, a lock, or an atomic operation required?
- How is the new value validated and published?

If there is no clear answer, the field should most likely be initialized once via a constructor or factory.

## 10. Do Not Use Other APIs to Bypass Restrictions

The following are not migration solutions:

- Using `VarHandle` to write `final` fields. Write/update access modes are not supported for `final` fields.
- Using `MethodHandles.Lookup.unreflectSetter(Field)` to skirt the rules. This is also a mutation method and is subject to the same restrictions.
- Switching to `sun.misc.Unsafe`, JNI, or bytecode manipulation just to preserve legacy behavior. They do not establish a public, stable Java SE contract for mutating `final` fields.
- Adding `--add-opens` hoping it grants mutation rights. Package openness and `final`-field mutation permission are separate requirements.
- Converting every field to non-final without evaluating invariants and thread safety.
- Using `--illegal-final-field-mutation=allow` or enabling `--enable-final-field-mutation` application-wide to hide warnings long-term.

The goal of JEP 500 is to make the meaning of `final` more trustworthy. Finding another workaround to keep writing fields preserves the very dependency the migration needs to remove.

## 11. Step-by-Step Migration Practice

Suppose an application has a legacy mapping dependency using reflection to set `private final` fields in `EndpointConfig`. Follow this workflow:

1. Run the existing test suite on JDK 26 or 27 and collect `final`-field mutation warnings.
2. Rerun with `--illegal-final-field-mutation=debug` to capture stack traces for all illegal mutations.
3. Record the field, mutating class, module name, and JAR containing the library.
4. Look for a newer library version with constructor/creator binding; if unavailable, evaluate a custom mapper or replacement dependency.
5. Refactor `EndpointConfig` to use constructor/record/factory initialization and move validation to creation time.
6. Run integration tests for valid data, missing fields, null values, legacy payloads, and parse-error cases.
7. Remove any `--add-opens` or `--enable-final-field-mutation` flags added solely for that dependency.
8. Run the full workload with `--illegal-final-field-mutation=deny`; verify no `IllegalAccessException` from mutation, warnings, or unexpected JFR events remain.

Migration output should preserve evidence: which dependency/version changed, that the constructor or creator is invoked, that legacy data tests pass, and that the application runs in `deny` mode without unexpected mutation permissions.

## 12. Post-Refactor Testing Matrix

| Area | Check | Expected result |
|---|---|---|
| Initialization | Create object via constructor/factory | All `final` fields hold valid values before publication |
| Validation | Null, out-of-range values, missing config | Constructor/factory rejects with clear error |
| Reflection | Run `--illegal-final-field-mutation=debug` | No illegal mutations left in application flows |
| Deny mode | Run `--illegal-final-field-mutation=deny` | Core features do not rely on illegal `final`-field mutation |
| Dependencies | Run actual production JARs/frameworks | No legacy library silently writing `final` fields |
| Serialization/mapping | Round-trip or read legacy and new data | Values restored through supported constructor/creator |
| Concurrency | Publish object to other threads after init | No partial state or post-publication mutation |
| Regression | Compare behavior before/after dependency swap | Business API and output data uphold contract |
| JFR | Print `jdk.FinalFieldMutation` from recording | No events outside approved transitional exceptions |

For serialization tests, merely verifying that a deserialized object has expected values is insufficient if a third-party library is being swapped. Also inspect the implementation path or JFR/runtime diagnostics to ensure it no longer performs deep-reflection mutation. Built-in Java Serialization has its own object-restoration mechanism; do not generalize that mechanism to every JSON/XML binder or ORM.

## 13. Status and Applicability on JDK 26/27

| Item | JDK 26 | JDK 27 |
|---|---|---|
| JEP 500 | Begins emitting warnings when deep reflection mutates `final` instance fields | Continues emitting warnings |
| `--illegal-final-field-mutation=warn` | Default; allows illegal mutations and warns at most once per module | Still the default |
| `--illegal-final-field-mutation=debug` | Warning and stack trace for each illegal mutation | Available for diagnostics similarly |
| `--illegal-final-field-mutation=deny` | `Field.set` rejects illegal mutations with `IllegalAccessException` | Used to test readiness for future changes |
| `--enable-final-field-mutation` | Allows specified modules to mutate when other access checks pass | Still available in launcher |
| Default `deny` | Not yet active | Not yet active; expected in a future JDK |

JEP 500 does not require `--enable-preview` and introduces no preview API to replace field mutation. The mutation-control options are launcher flags; do not treat them as APIs inside application code.

## 14. Key Takeaways

- JDK 26 begins warning when deep reflection mutates `final` instance fields; JDK 27 still defaults to `warn`.
- Default warnings emit only once per mutating module; use `--illegal-final-field-mutation=debug` for stack traces of every illegal mutation.
- JFR event `jdk.FinalFieldMutation` records the field, declaring class, thread, and stack trace.
- Run `--illegal-final-field-mutation=deny` in testing to catch dependencies incompatible with future policy.
- `--enable-final-field-mutation` permits specified calling modules; the target package must still be accessible. `--add-opens` alone does not permit mutation.
- `static final`, `final` fields in `record`s, and hidden classes cannot be written by `Field` mutation methods.
- `VarHandle` does not provide write access to `final` fields; `Lookup.unreflectSetter(Field)` follows the same mutation rules.
- Prefer constructor injection, factories, builders, record canonical constructors, and library constructor/creator bindings.
- If state genuinely needs to change, use a mutable field with explicit update APIs and synchronization rules.
- Do not use `allow` flags, `Unsafe`, or reflection workarounds to mask dependencies; remove, replace, or fix the mutating library.

## References

- [Oracle JDK 26 Migration Guide: Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
- [Oracle JDK 27 Migration Guide: Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html)
- [JDK 26 Release Notes: JEP 500 — Prepare to Make Final Mean Final](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 27 Migration Guide: Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Java SE 26 API: Field](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html)
- [Java SE 26 API: Mutation methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html)
- [Java SE 26 API: MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Java SE 26 API: VarHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [Java SE 26 API: ObjectInputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputStream.html)
- [Java SE 27 java command: final-field mutation options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
