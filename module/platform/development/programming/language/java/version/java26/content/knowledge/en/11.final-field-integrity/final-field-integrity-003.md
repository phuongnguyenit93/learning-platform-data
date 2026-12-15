# Default `warn` Mode on Java 26 and Warning Scope

> **Update milestone: 27-11-2026.** JEP 500 (Prepare to Make Final Mean Final) begins emitting warnings in JDK 26. In JDK 27, the default mode remains **--illegal-final-field-mutation=warn**. This is a runtime behavior change, not a preview or incubator feature. The goal is to detect code using deep reflection to modify `final` fields before a future JDK rejects such operations by default.

## 1. Why does the JDK warn when mutating a `final` field?

In Java, `final` indicates that a field is assigned only during valid initialization of an object or class. After initialization, the program can rely on the assumption that the value does not change. This assumption supports correctness, safety when sharing objects across threads, and JVM optimizations.

However, certain reflection APIs can bypass normal access checks. Code can obtain a `Field`, enable deep access, and call `Field.set(...)` to change a `final` instance field after the constructor has run.

Example:

~~~java
import java.lang.reflect.Field;

final class RuntimeConfig {
    private final String endpoint;

    RuntimeConfig(String endpoint) {
        this.endpoint = endpoint;
    }

    String endpoint() {
        return endpoint;
    }
}

public class FinalFieldMutationDemo {
    public static void main(String[] args) throws Exception {
        RuntimeConfig config =
                new RuntimeConfig("https://api.initial.example");

        Field field =
                RuntimeConfig.class.getDeclaredField("endpoint");

        if (!field.trySetAccessible()) {
            throw new IllegalStateException(
                    "Cannot access RuntimeConfig.endpoint"
            );
        }

        field.set(config, "https://api.changed.example");

        System.out.println(config.endpoint());
    }
}
~~~

On JDK 26/27 under the default configuration, if the conditions permitting mutation are met, the program still performs the assignment, but the JVM emits a warning similar to:

~~~text
WARNING: Final field endpoint in class RuntimeConfig
has been mutated reflectively by class FinalFieldMutationDemo
in unnamed module @...
WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release
unless final field mutation is enabled
~~~

The printed value may be the new endpoint. `warn` mode allows the operation to continue so applications have time to identify and fix dependencies. The warning reports which field was modified and which class/module made the modification.

**The warning appears when actually writing to the `final` field**, not merely from calling `getDeclaredField()`, `setAccessible(true)`, or `trySetAccessible()`. Reading a field via reflection is likewise not behavior warned about by JEP 500.

## 2. Exact scope of the warning

JEP 500 focuses on using **deep reflection to write `final` instance fields** through Java Platform mutation methods, including:

- `Field.set(Object, Object)`.
- Variants such as `Field.setInt`, `setLong`, `setBoolean`, `setFloat`, `setDouble`, and other primitive set methods.
- `MethodHandles.Lookup.unreflectSetter(Field)` to obtain a `MethodHandle` with write permission to a reflected `final` field.

The warning does not mean all reflection operations are wrong. Distinguish carefully:

| Operation | JEP 500 scope |
|---|---|
| Reading a private/`final` field with `Field.get(...)` | Not a mutation; does not produce a `final`-field mutation warning. |
| Calling `setAccessible(true)` or `trySetAccessible()` | Only enables bypassing access checks if allowed by module/package; this operation itself does not write the field. |
| Writing a field without the `final` modifier | Outside the scope of this warning. |
| Assigning a `final` field in a constructor or initializer per Java language rules | Not deep-reflection mutation. |
| Writing a `final` instance field of an ordinary class after initialization via reflection | In scope; defaults to `warn` in JDK 26/27 if writing is permitted. |
| Using `unreflectSetter` to create write capability for a `final` field | In the mutation method group; JFR can record it. |
| Writing `static final`, record `final` fields, or hidden-class `final` fields | Not allowed via `Field.set`, even when mutation permission is enabled. |

JEP 500 does not change normal field assignment in constructors. The example below remains a valid way to construct an immutable object:

~~~java
final class User {
    private final String id;
    private final String displayName;

    User(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }
}
~~~

The goal is to protect the immutability commitment after the object has been initialized and published to the rest of the program.

## 3. Warning scope: at most once per module

In `warn` mode, the JVM emits a warning the first time code in a module performs an illegal `final`-field mutation. At most one warning is emitted per module—not one warning per field and not one warning per write.

For example:

- If the entire application and libraries run on the classpath, they typically belong to the unnamed module. Illegal mutations in this module produce at most one warning in `warn` mode.
- If the application uses the module path, two different modules performing mutations can produce two separate warnings.
- After the first warning, subsequent mutations in the same module can continue without generating additional warnings in `warn` mode.

This keeps default warnings from flooding logs. However, it also means a single warning does not list every problematic field or call site. Use `debug` mode or JFR when you need to find all locations.

## 4. The four modes of `--illegal-final-field-mutation`

JDK 26/27 provides the option:

~~~text
--illegal-final-field-mutation=allow|warn|debug|deny
~~~

| Mode | Behavior | Purpose |
|---|---|---|
| `allow` | Allows illegal `final`-field mutation without emitting warnings. | Temporary transitional mode; should not be kept long-term. |
| `warn` | Allows mutation and emits a warning on the first occurrence per module. | Default of JDK 26/27. |
| `debug` | Allows mutation; emits a warning and stack trace for every mutation. | Locating classes, libraries, and call sites causing mutations. |
| `deny` | Denies illegal mutation; `Field.set(...)` throws `IllegalAccessException`. | Testing readiness for the strict default in a future JDK. |

Example running the application in default mode:

~~~text
java Application
~~~

Running to locate every call site:

~~~text
java --illegal-final-field-mutation=debug Application
~~~

Running to detect dependencies incompatible with future policy:

~~~text
java --illegal-final-field-mutation=deny Application
~~~

`deny` is not yet the default mode in JDK 27. Oracle documentation states that it is expected to become the default in a future release. The `--illegal-final-field-mutation` option is designed for the transition period and is expected to be removed after the default switches to `deny`.

### 4.1. `--enable-final-field-mutation` is selective permission

This option grants mutation permission to the specified modules:

~~~text
--enable-final-field-mutation=module[,module...]
~~~

For code running on the classpath:

~~~text
java --enable-final-field-mutation=ALL-UNNAMED Application
~~~

For code running on the module path:

~~~text
java --enable-final-field-mutation=app.module,legacy.mapper Application
~~~

Meaning:

- Only code belonging to the listed modules is granted `final`-field mutation permission.
- `ALL-UNNAMED` represents code in unnamed modules, typically code on the classpath.
- Other modules remain governed by `--illegal-final-field-mutation`.
- When a module is granted permission, valid mutations by that module are no longer illegal mutations and do not emit the corresponding warning.
- This option does not make `static final`, record `final`, or hidden-class `final` fields modifiable.

Do not use `ALL-UNNAMED` by default in production applications just to clean up logs. Identify which module actually needs the permission and why.

## 5. Distinguishing `--enable-final-field-mutation` from `--add-opens`

These are two distinct permissions:

- `--add-opens` allows code in another module to deep-access a package, meaning `setAccessible(true)` can succeed where applicable.
- `--enable-final-field-mutation` grants the module invoking a mutation method permission to modify `final` instance fields.

Adding only `--add-opens` **does not grant permission to write `final` fields**. JEP 500 intentionally separates permission to bypass encapsulation from permission to mutate `final` fields.

For a class in another module, an application may need both conditions:

~~~text
java ^
  --add-opens=library.module/com.example.model=app.module ^
  --enable-final-field-mutation=app.module ^
  -m app.module/com.example.Main
~~~

Where:

- `library.module/com.example.model` is the package containing the class declaring the field.
- `app.module` is the module performing deep reflection and mutation.
- `--add-opens` opens the package to the application module.
- `--enable-final-field-mutation` grants mutation permission to the application module.

If the package is already validly opened or the caller and declaring class are in the same module, `--add-opens` may not be needed. However, mutation permission must still be granted if the operation falls within the scope requiring opt-in.

## 6. Conditions for `Field.set` to write a `final` instance field

In JDK 27, `Field.set(...)` has write access to a `final` field only when **all** required conditions are satisfied:

1. `setAccessible(true)` has succeeded on the `Field`.
2. Final-field mutation has been enabled for the calling code's module.
3. An appropriate access relationship holds:
   - The declaring class and caller are in the same module; or
   - The field is `public`, the declaring class is `public`, and the package is exported to the caller module; or
   - The package declaring the field is open to the caller module.
4. The declaring class is not a record.
5. The declaring class is not a hidden class.
6. The field is not `static`.

If any condition is missing, `Field.set(...)` throws `IllegalAccessException`. These conditions are stricter than merely enabling deep access. Opening or exporting a package does not by itself grant mutation capability.

Even for `final` instance fields of ordinary classes, the Javadoc recommends that writing is only meaningful during deserialization or reconstruction of an instance with blank `final` fields, before the object is published to the rest of the program. Mutating a field after the object is already in use can cause unpredictable behavior; some code may continue observing the initial value.

### 6.1. `final` fields that cannot be mutated with `Field.set`

| Field kind | Writable via `Field.set` after `setAccessible`? | Reason |
|---|---|---|
| `static final` in a class or interface | No | It is a non-modifiable `final` field. |
| `final` field declared in a record | No | Records are designed with immutable data state. |
| `final` field declared in a hidden class | No | Deep-reflection mutation is disallowed. |
| `final` instance field of an ordinary class | Conditional | Requires `setAccessible`, module capability, and appropriate package/module access. |
| Non-`final` instance field | Per standard reflection/access rules | Not part of JEP 500 `final`-field mutation. |

Even with `--enable-final-field-mutation=ALL-UNNAMED`, the non-modifiable `final` field categories above still cannot be written using `Field.set`.

### 6.2. Example illustrating the scope

~~~java
import java.lang.reflect.Field;

final class OrdinaryConfig {
    private final String endpoint = "https://initial.example";
}

record UserRecord(String id) {}

final class Constants {
    static final String NAME = "fixed";
}

static void tryMutation(Field field, Object target, Object value)
        throws ReflectiveOperationException {

    if (!field.trySetAccessible()) {
        System.out.println("Deep access is not available");
        return;
    }

    field.set(target, value);
}
~~~

For `OrdinaryConfig.endpoint`, mutation can be allowed when the caller is granted permission and package/module access is valid; in `warn` mode, the JVM emits a warning and continues.

For `UserRecord.id` or `Constants.NAME`, enabling mutation permission does not make those fields writable. `Field.set` still throws `IllegalAccessException`.

## 7. Where do warnings appear and how to read them?

The warning message reports:

- The `final` field name.
- The class declaring the field.
- The class performing the mutation.
- The module of the code performing the mutation.
- The code location or source of the module, usually the JAR name or module location.

Example:

~~~text
WARNING: Final field maxCapacity in class com.example.Storage
has been mutated reflectively by class com.example.ResourceLibrary
in unnamed module @...
WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release
unless final field mutation is enabled
~~~

Do not rush to modify the class declaring the field just because its field name appears in the warning. The class performing the mutation is often a mapping library, serializer, dependency injection framework, ORM, or framework. Identify the call site and library version first.

## 8. Locating mutating code with `debug` and JFR

### 8.1. Using `debug` mode

Run the application:

~~~text
java --illegal-final-field-mutation=debug Application
~~~

In this mode, every permitted illegal `final`-field mutation produces a warning along with a stack trace. The stack trace shows:

- Which framework/library called the mutation method.
- Which method in the library performed the write.
- The call path from application code to the library.
- Which field was modified.

This mode is useful in integration tests or staging. Logs can become verbose if a framework performs mutations repeatedly.

### 8.2. Using Java Flight Recorder

The JDK includes the `jdk.FinalFieldMutation` JFR event to record mutations of `final` instance fields via deep reflection or obtaining a `MethodHandle` with write access via `Lookup.unreflectSetter`.

You can enable recording when running the application:

~~~text
java -XX:StartFlightRecording=filename=final-field-mutation.jfr Application
~~~

Then read the events:

~~~text
jfr print --events jdk.FinalFieldMutation final-field-mutation.jfr
~~~

The event can provide:

- The class declaring the field.
- The field name.
- The executing thread.
- The stack trace of the mutation.

JFR is suitable when you want to collect data from an integration or staging run without retaining huge debug logs. Check the recording configuration to ensure the event is enabled in the profile being used.

## 9. Why is post-initialization mutation dangerous?

### 9.1. Breaking immutability assumptions

Code receiving an object with `final` fields can trust that those values do not change after the constructor. If a framework changes a value after the object has been passed to other components, components can observe inconsistent state.

### 9.2. JVM optimizations

The JVM can exploit the immutability of `final` fields to optimize data reads. Changing a field via deep reflection after the object has already been used can lead to unpredictable behavior—for example, some code continuing to observe the old value while other code reads the new value.

Do not use reflection mutation to implement hot reloading of configuration. For mutable configuration, use a new snapshot object and swap the reference through an appropriate synchronization mechanism.

### 9.3. Safety when sharing across threads

Final-field semantics are part of the Java Memory Model. Properly completed constructors provide guarantees on `final`-value visibility when objects are shared. Post-constructor mutation is not equivalent to a valid assignment in the constructor and should not be treated as a thread-safe way to update state.

## 10. Alternatives to `final`-field mutation

| Current need | Appropriate design |
|---|---|
| Need to set values when creating an object | Constructor or static factory. |
| Need to create an object from many configuration fields | Mutable builder during construction, then produce an immutable object. |
| Need dependency injection | Constructor injection; setters only for dependencies that are genuinely mutable by design. |
| Need to deserialize an object | Use supported serialization/deserialization APIs or constructors/factories; do not write `final` fields manually after publishing the object. |
| Need to change configuration at runtime | Create a new immutable configuration snapshot and atomically swap the reference. |
| Framework needs to hydrate models | Upgrade the framework or choose a supported construction/hydration mechanism. |

Example using a builder to create an immutable object:

~~~java
final class ServiceConfig {
    private final String endpoint;
    private final int timeoutSeconds;

    private ServiceConfig(Builder builder) {
        this.endpoint = builder.endpoint;
        this.timeoutSeconds = builder.timeoutSeconds;
    }

    String endpoint() {
        return endpoint;
    }

    int timeoutSeconds() {
        return timeoutSeconds;
    }

    static final class Builder {
        private String endpoint;
        private int timeoutSeconds = 3;

        Builder endpoint(String endpoint) {
            this.endpoint = endpoint;
            return this;
        }

        Builder timeoutSeconds(int timeoutSeconds) {
            this.timeoutSeconds = timeoutSeconds;
            return this;
        }

        ServiceConfig build() {
            if (endpoint == null || endpoint.isBlank()) {
                throw new IllegalStateException("endpoint is required");
            }
            return new ServiceConfig(this);
        }
    }
}
~~~

The builder can mutate during preparation. When `build()` creates `ServiceConfig`, the `final` fields are assigned in the constructor and no reflection mutation is needed.

## 11. Migration workflow on JDK 26/27

Follow these steps to resolve warnings before the JDK moves to default `deny`:

1. **Run with the default configuration.** Use JDK 26 or 27 and record warnings across unit, integration, and staging tests.
2. **Identify the module causing warnings.** Read the field, mutator class, and module in the message. Inspect the dependency tree to find the JAR containing that library.
3. **Use `debug` or JFR.** If a module has multiple mutations, run `--illegal-final-field-mutation=debug` or collect `jdk.FinalFieldMutation` events.
4. **Upgrade libraries.** Check releases of frameworks/ORMs/serializers/dependency injection libraries for versions that no longer mutate `final` fields via deep reflection.
5. **Change the initialization model.** Use constructors, factories, builders, or immutable snapshots. Do not remove the `final` modifier just to silence warnings if the field should genuinely be immutable.
6. **Test with `deny`.** Run `--illegal-final-field-mutation=deny` in CI/staging. Grant permission only to modules with clearly identified and genuinely required exceptions.
7. **Narrow exceptions.** If a library cannot be replaced, use `--enable-final-field-mutation` for the exact module needing permission; avoid granting it to all classpath code unnecessarily.
8. **Remove transitional options.** Once dependencies are fixed, remove `--illegal-final-field-mutation=allow`, `debug`, or temporary enable permissions from production configurations.

### 11.1. Verification matrix

| Configuration | Mutation from an unenabled module | Expected result |
|---|---|---|
| JDK 26/27, default | Executes if other access conditions are valid | Warning on first occurrence in module; operation continues. |
| `--illegal-final-field-mutation=warn` | Executes if valid | Same as default behavior. |
| `--illegal-final-field-mutation=debug` | Executes if valid | Warning and stack trace for every mutation. |
| `--illegal-final-field-mutation=allow` | Executes if valid | No warning. |
| `--illegal-final-field-mutation=deny` | Denied | `Field.set` throws `IllegalAccessException`. |
| Caller module listed in `--enable-final-field-mutation` | Permitted if package/field meet remaining conditions | Not an illegal mutation; no corresponding warning. |
| `static final` / record `final` / hidden-class `final` | Cannot be written via `Field.set` | `IllegalAccessException`, even when enabled. |

## 12. Confusions to avoid

- **Confusing `warn` with blocking mutation.** In JDK 26/27, `warn` allows the mutation to continue after emitting a warning.
- **Confusing one warning with only one mutated field.** Warnings are emitted at most once per module; multiple fields/call sites may still exist.
- **Confusing `setAccessible` with permission to write `final`.** It only handles access checks. `final`-field mutation permission is a separate condition.
- **Confusing `add-opens` as a replacement for `enable-final-field-mutation`.** Opening a package does not grant the capability to write `final` fields.
- **Confusing `enable` as allowing modification of `static final` or record components.** Those field kinds remain non-modifiable.
- **Assuming every `final` field is unwritable in all circumstances.** JDK 26/27 still conditionally allows it for `final` instance fields of ordinary classes.
- **Assuming `--illegal-final-field-mutation=deny` is the JDK 27 default.** The current default remains `warn`.
- **Using `allow` as a long-term production configuration.** `allow` only suppresses warnings; it does not resolve dependencies breaking `final`-field integrity.

## 13. Hands-on exercises

Perform on JDK 27 with a classpath or module path under your control:

1. Create an ordinary class with a `private final` instance field and a class that uses reflection to write that field.
2. Run without options; record the warning and verify the mutation still executes.
3. Run again with `--illegal-final-field-mutation=debug`; identify the call site's stack trace.
4. Run with `--illegal-final-field-mutation=deny`; verify `Field.set` is rejected with `IllegalAccessException`.
5. Run with `--enable-final-field-mutation=ALL-UNNAMED`; verify the warning is suppressed when the caller is in the unnamed module and other conditions are valid.
6. Create a record with a `final` component; attempt mutation and verify it still fails even when enabled.
7. Create a `static final` field; attempt mutation and verify it cannot be written.
8. Run the application with JFR, print `jdk.FinalFieldMutation` events, and identify the field/call stack.
9. Replace reflection mutation with a constructor or builder; re-run with `deny` and verify the application still works.
10. Repeat on the module path; distinguish caller module, target package open, and mutation capability.

## 14. Pre-release checklist

- [ ] Application has been run on JDK 26/27 in default `warn` mode.
- [ ] All warnings have been attributed to specific classes, modules, and dependencies.
- [ ] Serialization, ORM, dependency injection, and mapping libraries have been audited.
- [ ] Does not rely on deep reflection to mutate `final` fields after an object has been published.
- [ ] Distinguished package openness from `final`-field mutation permission.
- [ ] Confirmed `static final`, record `final`, and hidden-class `final` fields cannot be mutated.
- [ ] Tests have been run with `--illegal-final-field-mutation=deny`.
- [ ] Any remaining enable permissions are scoped to modules that genuinely require them.
- [ ] Does not use `allow` to hide warnings in production.
- [ ] Migration tests are in place for the next JDK upgrade.

## Official references

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500)
- [Significant Changes in JDK 26 Release](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
- [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Field API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Field.html)
- [AccessibleObject API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Mutation methods — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html)
