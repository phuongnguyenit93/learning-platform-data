# Distinguishing Reflection Reads, Package Opening, and `final` Mutation Permission

*Status verified against JDK 26 as of 27/11/2026.*

JEP 500 – **Prepare to Make Final Mean Final** begins restricting mutation of `final` fields via deep reflection starting in JDK 26. The goal is to protect the integrity of data that the program and JVM are permitted to assume does not change after initialization.

When working with reflection, three independent permissions must be separated:

1. **Reading a field:** is the caller allowed to read the field value via `Field.get()`?
2. **Opening a package:** is the caller allowed to bypass Java access checks to read private members via deep reflection?
3. **Mutating `final`:** is the caller's module granted the capability to mutate `final` instance fields?

`setAccessible(true)` and `--add-opens` relate to deep access permissions. `--enable-final-field-mutation` grants `final`-mutation permission to the calling module. Opening a package does not by itself grant permission to mutate `final`; granting mutation permission does not by itself open packages.

## 1. Reading a field via reflection is not the same as mutating it

Reflection can read `public` fields under normal access rules. For a `private` field in another module, the caller needs the package to be opened to its module to enable deep reflection.

Example class to read:

```java
package com.example.model;

public final class Settings {
    private final String endpoint = "https://api.example.com";
}
```

Reading the field:

```java
import java.lang.reflect.Field;

public class ReadPrivateField {
    static String readEndpoint(Object settings)
            throws ReflectiveOperationException {

        Class<?> settingsClass = Class.forName("com.example.model.Settings");
        Field field = settingsClass.getDeclaredField("endpoint");

        if (!field.trySetAccessible()) {
            throw new IllegalAccessException(
                    "Package is not open to this caller"
            );
        }

        return (String) field.get(settings);
    }
}
```

`trySetAccessible()` attempts to set the `accessible` flag and returns `false` if deep access cannot be enabled. `setAccessible(true)` can be used instead; it throws `InaccessibleObjectException` when permission cannot be enabled. Do not use `isAccessible()` in new code because that method is deprecated; if you need to check current access, use `canAccess(receiver)`.

Reading a `final` value with `Field.get()` is not `final`-field mutation. JEP 500 does not require enabling `--enable-final-field-mutation` merely to read `final` fields. However, the caller must still have access to the member according to Java and module rules.

## 2. Opening packages for deep reflection

In the module system, a package can be exported or opened. These two mechanisms serve different purposes:

| Mechanism | Meaning | Use case |
|---|---|---|
| `exports` | Allows other modules to access `public` types and members of the package under Java rules | Public APIs between modules |
| `opens` | Allows deep reflection on types and members of the package | Frameworks needing to read `private` members, such as mappers or serializers |
| `--add-exports` | Grants `public` access at runtime for a specific package | Temporary compatibility with public APIs in an unexported module |
| `--add-opens` | Opens deep reflection at runtime for a specific package | Temporary compatibility for frameworks needing access to `private` members |

Example module declaring a scoped open package:

```java
module model {
    exports com.example.api;
    opens com.example.model to app;
}
```

Here, module `app` can use deep reflection on package `com.example.model`. If the module descriptor cannot be edited, the package can be opened at launch time:

```bash
java --add-opens model/com.example.model=app \
     --module-path mods -m app/com.example.Main
```

For code on the classpath, the caller belongs to the unnamed module:

```bash
java --add-opens model/com.example.model=ALL-UNNAMED \
     --module-path mods -cp app.jar com.example.Main
```

Opening a package allows `trySetAccessible()` or `setAccessible(true)` to succeed on `private` members. It does not grant permission to mutate `final` fields. `--add-exports` likewise does not replace `--add-opens` when a framework needs to read `private` members.

## 3. JDK 26 separates read access from `final` mutation permission

For a non-static `final` field in an ordinary class (not a record class or hidden class), the reflection API may allow reading after enabling accessibility. Write permission is checked separately at the time a mutation method such as `Field.set()` is called.

For a mutation to be considered valid on JDK 26, all of the following must be satisfied simultaneously:

- `setAccessible(true)` or `trySetAccessible()` has successfully enabled access for the `Field`.
- The caller's module has been granted `final`-field mutation permission via `--enable-final-field-mutation`.
- The declaring class and caller satisfy module access conditions: same module, or `public` field/class in an appropriately exported package, or the declaring class's package is open to the caller's module.
- The field is non-static and does not belong to a non-modifiable `final` field category.

Therefore, a successful `setAccessible(true)` call does not guarantee that `Field.set()` will succeed. Similarly, `--enable-final-field-mutation` does not by itself grant permission to read `private` members if the package is not open.

### Example: readable, but without write permission

Suppose the package is already open to the caller:

```java
Field field = Settings.class.getDeclaredField("endpoint");
field.setAccessible(true);

String value = (String) field.get(settings); // Readable
field.set(settings, "https://new.example.com"); // Requires separate mutation permission
```

If the caller has not been granted `final`-field mutation permission, JDK 26 allows the mutation by default while emitting a warning. When running in `deny` mode, the write call is rejected with `IllegalAccessException`.

## 4. Granting mutation permission to the right calling module

Depending on deployment, the caller may belong to the unnamed module (code on the classpath) or a named module (code on the module path).

Allowing code on the classpath:

```bash
java --enable-final-field-mutation=ALL-UNNAMED \
     -cp app.jar com.example.Main
```

Allowing specific named modules:

```bash
java --enable-final-field-mutation=app,serializer \
     --module-path mods \
     -m app/com.example.Main
```

The value of `--enable-final-field-mutation` is a list of calling modules granted permission, or `ALL-UNNAMED` for code on the classpath. This flag does not specify target packages and does not automatically open packages.

If it is necessary both to read `private` fields and to write `final` instance fields of another module, both usually must be configured:

```bash
java \
  --add-opens=model/com.example.model=app \
  --enable-final-field-mutation=app \
  --module-path mods \
  -m app/com.example.Main
```

In this example, module `app` is the caller needing mutation permission, and package `com.example.model` in module `model` is opened to `app`. If the caller runs on the classpath, replace `app` with `ALL-UNNAMED` in both appropriate places.

This is a compatibility exception for cases where it is genuinely necessary. Do not enable `ALL-UNNAMED` out of habit, as it grants mutation capability to all code on the classpath.

## 5. `final` fields that cannot be mutated with `Field.set()`

Even when a package is open and the caller is granted mutation permission, some `final` fields remain *non-modifiable final fields*. `setAccessible(true)` only opens read access; mutation methods still throw `IllegalAccessException`.

| Field kind | Readable via reflection if accessible | Writable via `Field.set()` |
|---|---|---|
| `static final` in a class or interface | Possible | No |
| `final` field declared in a record class | Possible | No |
| `final` field declared in a hidden class | Possible | No |
| Non-static `final` in an ordinary class | Possible | Only when all access conditions are met and mutation permission is granted |

Example:

```java
record User(String id, String name) {}

final class RuntimeConfig {
    static final String APPLICATION_NAME = "Inventory";
    private final String region = "ap-southeast-1";
}
```

Record component fields are `final` fields and cannot be mutated via deep reflection. `APPLICATION_NAME` is `static final` and thus cannot be mutated either. `region` is a non-static `final` field in an ordinary class; it is the only field category in this example eligible for mutation under JDK 26's opt-in mechanism.

Do not confuse the ability to mutate a `final` instance field with the ability to mutate `static final`. Java already protects `static final` from mutation via these mutation methods; `--enable-final-field-mutation` does not change that.

## 6. How does JDK 26 warn?

JDK 26 begins the transition phase under JEP 500. When code performs a `final`-field mutation without being granted explicit permission, the default `warn` mode still allows the mutation to proceed while emitting a warning on the first mutation by each caller module.

Example warning:

```text
WARNING: Final field endpoint in class com.example.model.Settings
has been mutated reflectively by class com.example.mapper.FieldMapper
in unnamed module ...
WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release unless
final field mutation is enabled
```

The warning identifies the mutated field, the class performing the mutation, and the caller's module. With the classpath, multiple libraries may share the unnamed module; therefore, a single warning does not mean only one mutation site exists. By default, at most one warning is emitted per caller module.

Modes of `--illegal-final-field-mutation`:

| Mode | Behavior in JDK 26 | Purpose |
|---|---|---|
| `allow` | Allows illegal mutation without warning | Should only be used temporarily |
| `warn` | Allows mutation and warns on the first occurrence per module | JDK 26 default |
| `debug` | Allows mutation; emits warning and stack trace each time | Locating the exact offending code site |
| `deny` | Rejects illegal mutation; `Field.set()` throws `IllegalAccessException` | Testing readiness for the strict future default |

`--illegal-final-field-mutation` is a transitional option and is expected to be removed when the new default policy takes effect. In the future, rejecting mutations will become the default. `--enable-final-field-mutation` is a clearly scoped opt-in mechanism for modules that genuinely require compatibility.

## 7. Why doesn't `--add-opens` replace `--enable-final-field-mutation`?

This is a common misunderstanding when upgrading applications from older JDKs.

`--add-opens` only addresses deep access rights. It allows reflection to bypass Java access checks for opened packages. JEP 500 adds another gate: the caller must be granted permission to mutate `final` fields.

| Configuration | Reading `private` field | Writing ordinary `final` instance field |
|---|---|---|
| Package not open, mutation not granted | No deep access unless caller has normal access rights | Invalid |
| Only `--add-opens` | Readable | JDK 26 warns by default but allows; `deny` mode rejects |
| Only `--enable-final-field-mutation` | Does not automatically open private packages | Insufficient if caller lacks field access |
| Package open and mutation granted to caller | Readable | Valid if the field is not in a non-modifiable category |
| Package open, mutation granted, but field is `static final`/record/hidden-class `final` | Readable | Still unmodifiable |

`Module.addOpens()` at runtime also does not grant permission to write `final` fields. The Java 26 API explicitly states that opening a package via this method does not allow the target module to obtain a `MethodHandle` with write access to `final` fields. Configure module openness and `final` mutation capability upfront with the exact required scope.

## 8. `MethodHandles` are also subject to `final`-field restrictions

JEP 500 does not apply only to `Field.set()`. `MethodHandles.Lookup.unreflectSetter(Field)` is a mutation method and must satisfy equivalent `final`-field mutation conditions.

Example:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Field;

static MethodHandle finalFieldSetter(Field field)
        throws IllegalAccessException {

    field.setAccessible(true);

    return MethodHandles.lookup().unreflectSetter(field);
}
```

This snippet obtains a `MethodHandle` with write access only if the field and caller satisfy all conditions. Creating the handle itself requests mutation permission; JEP 500 cannot be bypassed by switching from `Field.set()` to `MethodHandle`.

Read APIs such as `Field.get()` or getter method handles are not mutation methods. Clarify whether code only reads or requests write access before adjusting modules and JVM options.

## 9. How to find libraries mutating `final` fields

In practice, mutations typically come from serializers, dependency injection frameworks, ORMs, mappers, mocking frameworks, or object-reconstruction libraries. Find the root cause before granting global permissions.

**Approach 1: run `debug` mode**

```bash
java --illegal-final-field-mutation=debug \
     -jar application.jar
```

The JDK emits a warning and stack trace for each illegal mutation. The stack trace helps identify the library, method, and call site that need updating.

**Approach 2: use JDK Flight Recorder**

```bash
java -XX:StartFlightRecording=filename=final-fields.jfr \
     -jar application.jar

jfr print --events jdk.FinalFieldMutation final-fields.jfr
```

The `jdk.FinalFieldMutation` event records `final` instance fields modified via deep reflection or obtaining a setter `MethodHandle` via `unreflectSetter()`. The event provides the declaring class, field name, thread, and stack trace when the recording is configured to capture stack traces.

Run checks across representative functional flows: application startup, data deserialization, dependency initialization, database reads/writes, request handling, and integration tests. Running only startup may miss mutations occurring in rarely executed business branches.

## 10. Replacing mutations with proper design

Do not retain `final`-field mutation merely to avoid fixing an old library. Choose refactoring aligned with the actual goal:

| Legacy purpose | Alternative direction |
|---|---|
| Deserializing an object by creating an empty object then writing `final` fields | Use a constructor or factory supported by the serializer; prefer constructor-based deserialization |
| Dependency injection writing `private final` fields after object creation | Inject via constructor |
| ORM writing `final` fields after constructing an entity | Use constructor mapping or a hydration mechanism supported by the framework |
| Mocking framework mutating `final` fields | Update the framework and use supported extension/mock APIs |
| Tests needing to substitute configuration values | Pass dependencies via constructor or factory in tests |
| Framework needing to reconstruct special objects | Isolate mutation permission to the exact module and exact use case during transition |

`final` fields allow the program to rely on values remaining unchanged after initialization. If an object needs to change configuration or state during its lifetime, use controlled mutable fields, immutable replacement, or new objects rather than breaking the `final` contract.

## 11. Upgrade and testing workflow

1. Upgrade to JDK 26 in a test environment and keep the default configuration to observe warnings.
2. Run the full integration test suite and representative workloads; save warning logs.
3. Re-run with `--illegal-final-field-mutation=debug` to locate libraries and call sites causing mutations.
4. Update or replace libraries where mutation can be avoided; prefer constructors, factories, and official APIs.
5. If a mandatory use case remains, identify the exact caller module and target package to open; grant `--enable-final-field-mutation` with minimal scope.
6. Run tests with `--illegal-final-field-mutation=deny` alongside genuinely needed opt-in permissions.
7. Confirm no mutations remain outside the approved list; monitor JFR and test infrequent paths.
8. Remove unneeded transitional flags before deploying to production.

Example strict check for classpath code allowing no illegal `final` mutations at all:

```bash
java --illegal-final-field-mutation=deny \
     -jar application.jar
```

If a library still requires legitimate mutation on a non-static `final` field of an ordinary class, permission must be intentionally granted to that module and the corresponding package opened. `deny` mode still rejects mutations outside the opt-in scope or belonging to non-modifiable categories.

## 12. Key points to remember when designing APIs

- `final` expresses state fixed after initialization; do not use reflection to turn it into a mutable field.
- Reading `private` fields and mutating `final` fields are two different permissions.
- `setAccessible(true)` bypasses Java access checks when allowed by the module/package; it does not grant `final` mutation capability.
- `--add-opens` opens packages for deep reflection; it does not grant permission to mutate `final`.
- `--enable-final-field-mutation` grants capability to the caller module; it does not automatically open target packages.
- `static final`, record `final`, and hidden-class `final` fields cannot be mutated with mutation methods.
- Both `Field.set()` and `Lookup.unreflectSetter()` are subject to `final`-field restrictions.
- JDK 26 defaults to `warn`; use `debug` to trace and `deny` to verify future compatibility.
- Do not enable `ALL-UNNAMED` or `allow` as a long-term solution for library bugs.

## References

1. [JEP 500 – Prepare to Make Final Mean Final](https://openjdk.org/jeps/500)
2. [Oracle – Preparing for final Field Mutation Restrictions, JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
3. [Oracle Java SE 26 API – Field.setAccessible](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html#setAccessible(boolean))
4. [Oracle Java SE 26 API – Field mutation methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html)
5. [Oracle Java SE 26 API – Module.addOpens](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html#addOpens(java.lang.String,java.lang.Module))
6. [Oracle – Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
7. [Inside.java – Quality Outreach Heads-up: JDK 26 Final Field Mutation Warnings](https://inside.java/2026/05/15/quality-heads-up/)
