# `--illegal-final-field-mutation` for Target-JDK Testing and Diagnostics

Starting in JDK 26, when a library uses deep reflection to change the value of a `final` field after an object has been initialized, the JVM emits a warning by default. This change is part of JEP 500 — Prepare to Make Final Mean Final. Its goal is to help applications discover dependencies breaking the immutability promised by `final` in Java, before a future JDK denies such operations by default.

The `--illegal-final-field-mutation` option lets you test this behavior according to the runtime's policy. With JDK 26 and JDK 27, the default mode is `warn`: the illegal operation is still allowed to proceed, but the JVM emits a warning the first time per calling module. You can run `debug` to obtain stack traces, or `deny` to test the stricter behavior of a future JDK in advance. This option is a temporary transitional tool; JDK documentation explicitly notes it will be removed in a future release.

## Learning objectives

After this lesson, you can:

- Explain why modifying a `final` field after initialization weakens integrity, safety, and JVM optimization capability.
- Distinguish reflection access rights from permission to modify `final` fields.
- Use `--illegal-final-field-mutation=warn`, `debug`, `deny` and understand the temporary role of `allow`.
- Distinguish `--illegal-final-field-mutation` from `--enable-final-field-mutation` and `--add-opens`.
- Test applications with JDK 26/27 against the target runtime, collecting warnings, stack traces, and JFR events.
- Identify dependencies causing mutation and choose long-term compatible fixes.

## 1. Why does Java restrict modifying `final` fields?

A `final` field is assigned in a declaration, initializer, or constructor. Once the object is created, the program can rely on the assumption that the value does not change. That assumption makes source code easier to reason about, supports safety when sharing objects across threads, and allows the JVM to optimize field reads.

Deep reflection previously allowed libraries to bypass part of encapsulation to read and write `private` fields. For example, a library could call `setAccessible(true)` and then use `Field.set(...)` to mutate a `final` field after the constructor. That creates risks:

- **Breaking object invariants:** the constructor may have validated data and built consistent state, yet another library mutates a field later without re-running those checks.
- **Harder reasoning about concurrency:** other code may already have read or shared the object assuming the field does not change. Modifying it after publishing the object can cause parts of the program to observe inconsistent state.
- **Weakening optimizations:** the JIT can optimize assuming `final` fields do not change. If that assumption is violated, the JVM must be more conservative with optimizations such as constant folding and keeping loaded values.
- **Increasing attack surface:** a dependency with deep reflection access can modify configuration, identity, or state that the application expects to be immutable.

JEP 500 implements an "integrity by default" approach: applications must explicitly allow which modules may mutate `final` fields via deep reflection. JDK 26 starts with warnings so development teams find dependencies needing upgrades or replacement; a future JDK will switch the default to denial.

## 2. Which operations are controlled?

JEP 500 focuses on modifying **final instance fields after an object has been initialized** via deep reflection and related mutation methods. Key APIs include:

- `Field.set(Object, Object)`.
- Primitive methods such as `Field.setInt`, `setLong`, `setBoolean`, `setByte`, `setChar`, `setShort`, `setFloat`, and `setDouble`.
- `MethodHandles.Lookup.unreflectSetter(Field)` to create a `MethodHandle` with write access to a field.

Example of a library changing configuration after an object has been created:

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

public class FinalFieldMutationDemo {
    public static void main(String[] args) throws Exception {
        ServiceConfig config = new ServiceConfig("https://prod.example");

        var field = ServiceConfig.class.getDeclaredField("endpoint");
        if (!field.trySetAccessible()) {
            throw new IllegalStateException("Cannot open field access permission");
        }

        field.set(config, "https://test.example");
        System.out.println(config.endpoint());
    }
}
```

On JDK 26 or JDK 27 with the default configuration, the operation in the example is allowed to proceed while generating a warning because the calling module has not been granted `final`-field mutation permission. If run with `--illegal-final-field-mutation=deny`, `Field.set` fails with `IllegalAccessException`.

Not every way of assigning a `final` field is affected. Assigning a value in a field declaration, instance initializer, or constructor is normal Java initialization. This change targets using reflection after initialization to mutate a field.

Certain kinds of fields cannot be made writable by these mutation methods at all:

- `static final` fields.
- `final` fields of a record class.
- `final` fields of a hidden class.

`--enable-final-field-mutation` does not turn these field kinds into modifiable fields. It only grants permission for supported `final` instance field cases that satisfy other access conditions.

## 3. Two gates: accessible and permitted to mutate

`setAccessible(true)` succeeding no longer means a `final` field can be modified. Distinguish two questions:

1. **Is reflection allowed to access the member?** This depends on access control, modules, and package openness. If access cannot be enabled, `trySetAccessible()` returns `false` or `setAccessible(true)` may throw `InaccessibleObjectException`.
2. **Is the calling module granted permission to mutate `final` fields?** Starting in JDK 26, the calling module needs `final`-field mutation capability. Otherwise, the operation is considered illegal and `--illegal-final-field-mutation` decides whether the JVM warns, allows, or denies it.

For an ordinary `final` instance field, relevant conditions include:

- `setAccessible(true)` succeeded for that `Field`.
- `final`-field mutation is enabled for the module of the code performing the mutation.
- The field belongs to an ordinary class, not a record or hidden class.
- The field is not `static`.
- Module/package access rules permit the caller to access it: same module, appropriate `public`/exported case, or package opened to the calling module per API conditions.

Therefore, `--add-opens` and `--enable-final-field-mutation` do not substitute for each other:

| Configuration | Role | Automatically grants permission to mutate `final`? |
|---|---|---|
| `--add-opens=module/package=caller` | Opens the package for deep reflection | No |
| `--enable-final-field-mutation=caller` | Grants `final`-field mutation capability to the calling module | Does not automatically open packages |
| Both aligned properly | Satisfies module/package and capability conditions | Can allow mutating supported `final` instance fields |
| `--illegal-final-field-mutation=deny` | Rejects mutations considered illegal | Grants no permission; only chooses handling when permission is absent |

In classpath applications, the caller belongs to the unnamed module; the value typically used to grant capability is `ALL-UNNAMED`. In module-path applications, specify the exact name of the module containing the code performing the mutation. Do not grant permission to the module declaring the field if another library is the caller executing `Field.set`.

## 4. Modes of `--illegal-final-field-mutation`

The option is set when launching the JVM:

```text
--illegal-final-field-mutation=allow
--illegal-final-field-mutation=warn
--illegal-final-field-mutation=debug
--illegal-final-field-mutation=deny
```

| Mode | Behavior | Purpose |
|---|---|---|
| `allow` | Allows illegal `final`-field mutations to proceed without warnings | Use only temporarily to preserve behavior while investigating |
| `warn` | Allows mutations to proceed and emits a warning on the first occurrence per caller module; at most one warning per module | Default mode of JDK 26 and JDK 27; detects problematic dependencies without stopping the application |
| `debug` | Like `warn`, but emits a warning and stack trace for every illegal mutation | Pinpoints the exact code path and library performing the operation |
| `deny` | Denies illegal mutations; writing via `Field` fails with `IllegalAccessException` | Tests compatibility with the stricter future policy |

Two points to remember:

- `warn` reports at most once per calling module, not one warning per field. If multiple libraries sit on the classpath, they all belong to the unnamed module, so the warning may appear only once even with many call sites.
- `debug` emits a stack trace for every illegal mutation, so logs can grow very large. Use it in test environments or controlled reproductions rather than enabling it indiscriminately on high-load systems.

`--illegal-final-field-mutation` is a temporary transitional option, and launcher documentation notes it will be removed in a future release. The JDK's plan is to make `deny` the default; do not depend long-term on `allow` or `warn` to keep mutation behavior working.

## 5. `--enable-final-field-mutation` is a capability allowlist

If you have identified a legacy library that genuinely needs to mutate `final` instance fields and cannot yet replace it, the application can grant permission to the exact calling module:

**Code on the classpath:**

```bash
java --enable-final-field-mutation=ALL-UNNAMED -jar app.jar
```

**Code on the module path:**

```bash
java --enable-final-field-mutation=com.example.legacyserializer,com.example.compat -m com.example.app/com.example.Main
```

This option is a more sustainable compatibility choice than `--illegal-final-field-mutation=allow`: it scopes capability by module instead of altering the JVM's reaction to illegal mutations system-wide. Nevertheless, it remains an exception for risky behavior. Enable it only for modules that truly require it, and the target field's package must still satisfy package-opening/access rules.

If the application uses the module path, for example the module declaring the field needs to open the package to the library module:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.legacyserializer;
}
```

Runtime may simultaneously require:

```bash
java \
  --enable-final-field-mutation=com.example.legacyserializer \
  -m com.example.app/com.example.Main
```

`opens` allows deep reflection into the package; `--enable-final-field-mutation` grants mutation permission to the caller. If you only add `--add-opens` without enabling capability, `final`-field mutation warnings may still appear on JDK 26/27. If you only enable capability while the package is not open and does not satisfy a valid access case, `setAccessible` or the mutation still fails.

## 6. Testing against the target JDK

Do not rely on the JDK installed for compilation when evaluating runtime behavior. `--illegal-final-field-mutation` is a Java launcher/JVM option; run the application using the exact `java` binary of the target JDK.

Check the runtime first:

```bash
java --version
```

On Windows PowerShell, use `where.exe java` to see launchers on `PATH`; on macOS/Linux use `which java`. If the application runs inside a container, service wrapper, IDE, or deployment script, verify the exact `java` command that environment actually launches. `javac --version` does not prove the JVM running the application is the same JDK.

As of 27-11-2026:

| Runtime | Behavior related to JEP 500 |
|---|---|
| JDK 25 and below | Does not yet have JDK 26's JEP 500 warning policy; do not use old-JDK runs to conclude readiness |
| JDK 26 | `warn` is the default; supports `allow`, `warn`, `debug`, `deny`, and `--enable-final-field-mutation` |
| JDK 27 | Continues emitting warnings on deep-reflection mutation; `warn` remains the default per JDK 27 launcher docs |
| Future JDK | Planned to switch default to `deny` and remove transitional options; check exact release docs before upgrading |

For another target JDK, verify `java --help` and the `java` command documentation for that exact version. Do not assume a future runtime keeps all temporary modes or the same default.

## 7. Practical diagnostic workflow

An effective workflow can be split into four runs.

### Step 1: Run with default `warn`

```bash
java -jar app.jar
```

On JDK 26/27, watch standard error for messages like:

```text
WARNING: Final field endpoint in class com.example.ServiceConfig
has been mutated reflectively by class com.example.LegacyMapper
in unnamed module @... (file:/.../legacy-mapper.jar)
WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release unless
final field mutation is enabled
```

The message reports the modified field, mutating class, calling module, and library location if available. Record the dependency/version and business flow that triggered the warning. Because the warning appears only once per module, do not use the warning count to estimate how many fields are mutated.

### Step 2: Run `debug` to find call sites

```bash
java --illegal-final-field-mutation=debug -jar app.jar
```

`debug` prints a warning with a stack trace for every illegal mutation. Use the stack trace to locate the dependency's class and method, then check whether a newer version removes this operation. If the issue occurs only during deserialization, ORM initialization, configuration binding, or running a test framework, reproduce that exact flow.

### Step 3: Collect with JFR

JDK Flight Recorder has the `jdk.FinalFieldMutation` event to record `final` instance field mutations via deep reflection or creating a setter `MethodHandle` from a reflected field. You can run:

```bash
java -XX:StartFlightRecording:filename=final-field-audit.jfr -jar app.jar
jfr print --events jdk.FinalFieldMutation final-field-audit.jfr
```

The event can provide the declaring class, field name, thread, and stack trace. JFR is useful when observing an integration run or longer test environment. Do not send recording files externally if they contain sensitive information about classpaths, file paths, or internal application operations.

### Step 4: Run `deny` as a compatibility check

```bash
java --illegal-final-field-mutation=deny -jar app.jar
```

If the application or a dependency still relies on illegal mutation, that operation fails with `IllegalAccessException`. This is an important test before upgrading the JDK. If a module has already been allowed mutation via `--enable-final-field-mutation`, keep the exact necessary allowlist in the test; otherwise, the test may fail due to missing capability even though production intentionally grants permission.

Do not use `--illegal-final-field-mutation=allow` as a final test result: this mode hides warnings and retains the behavior that needs to be removed.

## 8. Test matrix in CI and deployment environments

Maintain a dedicated test profile to catch dependency regressions:

| Stage | Recommended configuration | Goal |
|---|---|---|
| Developer local | Target JDK, default `warn` | Notice warnings during development |
| CI diagnostic | `--illegal-final-field-mutation=debug` on selected test suites | Capture stack traces to attribute responsibility to dependencies/call sites |
| CI compatibility | `--illegal-final-field-mutation=deny` | Expose illegal operations before release |
| Production | No mutation enabled unless needed; if unavoidable, minimal module allowlist | Limit permissions and avoid relying on global transitional modes |

You do not necessarily have to run the entire test suite twice with `debug` and `deny` on every build if cost is high. You can run a representative integration test suite covering deserialization, dependency injection, ORM, serialization, and configuration flows. What matters is running tests on the same major JDK and close to the actual launcher configuration.

When testing multiple JDKs, clearly document which runtime each command uses. For example:

```bash
# JDK 26
"$JDK26_HOME/bin/java" --illegal-final-field-mutation=deny -jar app.jar

# JDK 27
"$JDK27_HOME/bin/java" --illegal-final-field-mutation=deny -jar app.jar
```

On Windows PowerShell, use paths `& "$env:JDK26_HOME\bin\java.exe" ...` and `& "$env:JDK27_HOME\bin\java.exe" ...`. Environment variables are examples only; substitute the JDK paths actually installed in CI.

## 9. How to address mutating dependencies

Once you locate a library causing warnings, prioritize in order:

1. **Upgrade the library:** look for a version supporting JDK 26/27 that does not mutate `final` fields after the constructor.
2. **Use official configuration/constructor/factory APIs:** replace reflective mutation with constructors, builders, intentionally non-`final` setters, or hooks provided by the library.
3. **Use an appropriate serialization mechanism:** if the library must reconstruct objects, choose a deserialization mechanism supporting constructors/factories or serialization proxies instead of arbitrarily writing to already-published `final` fields.
4. **Fix or replace the dependency:** if the library is unmaintained, consider a patched fork or replacing it with another library.
5. **Temporary exception:** only when immediate removal is impossible, enable `--enable-final-field-mutation` for the exact caller module and open the exact required package; document the reason, owner, and removal plan.

Do not mutate a `final` field of an object already shared across threads to change runtime configuration. If configuration needs to change, model it with a new immutable object and swap the reference at an appropriate synchronization point, or use a mutable state type with explicit synchronization.

## 10. Common misconceptions

| Misconception | Reality |
|---|---|
| If `setAccessible(true)` succeeds, `Field.set` can definitely mutate `final` fields | No. Starting in JDK 26, `final`-field mutation capability and other field/module conditions are also checked |
| `--add-opens` eliminates JEP 500 warnings | No. `opens` handles deep reflection access; `--enable-final-field-mutation` grants the separate capability |
| `--illegal-final-field-mutation=deny` makes all `final` field writes in Java fail | No. It targets illegal reflective `final`-field mutation; assignments in constructors/initializers remain normal |
| `--enable-final-field-mutation=ALL-UNNAMED` allows mutating any `final` field | No. It only grants capability to callers in unnamed modules; fields must still be supported kinds and meet access conditions |
| `warn` emits one warning for every field write | No. `warn` is capped at one warning per caller module |
| No warning means no `final`-field mutation | Not necessarily. Code may already be enabled; use JFR to observe permitted mutations |
| Running cleanly on JDK 25 proves dependencies are JDK 26+ compatible | No. JDK 25 does not enforce JEP 500's warning policy |
| `allow` can be kept as a long-term configuration | Unwise. It is a transitional mode that will be removed; prioritize eliminating dependency mutations |

## 11. Hands-on exercise

Create a `ServiceConfig` class with a `private final String endpoint` field, a constructor assigning an initial value, and a getter reading the value. Create another class that uses reflection to call `setAccessible(true)` and `Field.set(...)` after the object has been created.

**Requirements:**

1. Compile the example and run on JDK 26 with the default configuration.
2. Re-run with `--illegal-final-field-mutation=warn`, record the warning, and identify the calling module.
3. Run with `--illegal-final-field-mutation=debug`, locate the stack trace leading to the `Field.set` line.
4. Run with `--illegal-final-field-mutation=deny`, verify `IllegalAccessException`, and explain why the object was not changed.
5. Run with `--enable-final-field-mutation=ALL-UNNAMED` to observe the difference when the caller is on the classpath and the package is accessible.
6. Enable JFR, create a recording, and use `jfr print --events jdk.FinalFieldMutation` to find the event.
7. Move the example into two named modules; open only the required package and grant capability only to the module performing the mutation.
8. Propose how to replace reflective mutation with a constructor or factory so no `final`-field mutation flags are needed at all.

**Expected outcomes:**

- Learners distinguish package-opening errors from missing mutation capability errors.
- `warn` allows the operation to proceed while reporting once per module; `debug` provides per-occurrence stack traces; `deny` rejects illegal mutations.
- `--enable-final-field-mutation` and `--add-opens` have distinct roles and must both be satisfied when deep reflection into another module's package is required.
- JFR can discover mutations even when the operation is permitted, avoiding relying solely on warnings for inventory.
- The final solution eliminates the need to mutate `final` fields after an object has been initialized.

## References

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500): goals, warning roadmap, and `final`-field mutation restrictions.
- [Preparing for final Field Mutation Restrictions — JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html): guide to `warn`, `debug`, `deny`, `--enable-final-field-mutation`, and JFR diagnostics.
- [The `java` Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): syntax and behavior of launcher options.
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): confirmation of modes and default in JDK 27.
- [Field — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html): conditions for `Field.set` to have write access to `final` instance fields.
- [Mutation methods — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html): mutation methods and capability-granting rules.
- [MethodHandles.Lookup — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `unreflectSetter` behavior with `final` fields.
- [JDK 27 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): updates on `final`-field mutation warnings in JDK 27.
- [Avoiding Final Field Mutation — Inside Java](https://inside.java/2026/04/27/avoiding-final-field-mutation/): alternatives to reflective mutation in frameworks and libraries.
