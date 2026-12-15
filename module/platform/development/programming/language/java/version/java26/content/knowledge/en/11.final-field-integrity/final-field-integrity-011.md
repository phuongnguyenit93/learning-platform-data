# Testing with `deny` Mode to Detect Dependencies

JDK 26 begins warning when Java code uses deep reflection to write to a `final` field after an object has been initialized. By default, the illegal operation is still allowed to execute and the JDK emits a warning to give systems time to find libraries still depending on this behavior. In a future release, `deny` mode will become the default.

The proactive way to test is to run the entire application and test suite with the JVM option **--illegal-final-field-mutation=deny**. When a module attempts to write to a `final` field without granted permission, `Field.set()` or the corresponding mutation method throws `IllegalAccessException`. This error helps locate the exact dependency that needs upgrading or changing before the JDK's default behavior becomes stricter.

This is a JDK behavior change under JEP 500 – *Prepare to Make Final Mean Final*, not a preview feature. `--enable-preview` is not needed to use the testing options in this lesson.

## 1. Understanding the exact scope of JEP 500

In Java, `final` fields are initialized in a constructor or initializer and are expected to retain their values after the object is created. Previously, however, deep reflection could cross encapsulation boundaries, access `private` fields, and change certain `final` fields of already-initialized objects.

JEP 500 begins tightening that behavior in JDK 26. The goal is to preserve object-state integrity: other code can trust that `final` values do not change unexpectedly after initialization. This supports correctness, safety, and JVM optimization capability.

Controlled mutation methods include:

- `Field.set(Object, Object)`.
- `Field.setBoolean()`, `setByte()`, `setChar()`, `setShort()`, `setInt()`, `setLong()`, `setFloat()`, and `setDouble()`.
- `MethodHandles.Lookup.unreflectSetter(Field)` to obtain a `MethodHandle` with write permission to a reflected `final` field.

The scope of this lesson is writing `final` fields through the Reflection API and mutation methods specified by JEP 500. Do not extrapolate this test result as proof that all memory access or all native code is already controlled by the `deny` option.

Some fields cannot be opened for writing via this mechanism at all:

- `static final` fields.
- `final` fields declared in a record.
- `final` fields declared in a hidden class.

For these kinds of fields, do not use `--enable-final-field-mutation` to attempt writes. Design data via constructors, factories, or APIs published by the owning class.

## 2. Distinguishing reflection access from `final`-field modification permission

`setAccessible(true)` and permission to modify `final` fields are two different conditions.

For a mutation method to write to an ordinary `final` field, the main conditions must be satisfied:

1. `setAccessible(true)` succeeded for the `Field` object.
2. The module containing the code performing the mutation is granted `final`-field modification permission via `--enable-final-field-mutation`.
3. The declaring class and caller satisfy one of the access relationships specified by the API: same module; or the field and declaring class are `public` in an appropriately exported package; or the package declaring the field is open to the caller module.
4. The field is an instance field in an ordinary class, not a `static`, record, or hidden-class field.

This can be understood with a diagram:

~~~text
Field.setAccessible(true) succeeds
                 |
                 v
Is caller module enabled for final-field mutation?
                 |
          +------+------+
          |             |
         No            Yes
          |             |
          v             v
   Illegal           Package / module of
   mutation          declaring class permits
          |             |
          v             v
  --illegal-final-     Is the field an
  field-mutation      instance final field
  decides how         in an ordinary class?
  to handle            |
                 +-----+-----+
                 |           |
                No          Yes
                 |           |
                 v           v
              Denied      Mutation may
                          be permitted
~~~

`--add-opens` only addresses deep access into a package. It does not grant `final`-field mutation permission to the caller module. Thus, adding `--add-opens` without `--enable-final-field-mutation` does not make an illegal mutation valid.

Conversely, `--enable-final-field-mutation` does not automatically open a package closed by the module system. For named modules, suitable `opens` must be designed in the module descriptor or configured to open the package to the exact caller module.

Do not confuse `IllegalAccessException` with `InaccessibleObjectException`:

| Error | Typical meaning |
|---|---|
| `InaccessibleObjectException` at `setAccessible(true)` | The module system does not permit opening deep access to the member/package |
| `IllegalAccessException` at `Field.set()` | Lacks permission to write to the `final` field, or the field belongs to a non-modifiable kind |
| `IllegalArgumentException` at `Field.set()` | Target object or new value is incompatible with the field type |

Distinguishing exactly where the error occurs helps find the root cause faster. The `deny` test focuses on cases where the caller can obtain reflection access but is not permitted to modify `final` fields.

## 3. Control modes in JDK 26

The `--illegal-final-field-mutation` option controls how the JVM handles a `final`-field write considered illegal:

| Mode | Behavior | Purpose |
|---|---|---|
| `allow` | Allows illegal mutation without warning | Temporary measure while investigating |
| `warn` | Allows mutation and warns on the first occurrence per caller module | Default of JDK 26 and JDK 27 |
| `debug` | Allows mutation; prints a warning and stack trace for each illegal mutation | Tracing every call site |
| `deny` | Rejects illegal mutation with `IllegalAccessException` | Testing compatibility with future policy |

Key point: `deny` only rejects illegal mutations. If the caller module is explicitly granted permission via `--enable-final-field-mutation` and remaining access conditions are met, that mutation is still permitted.

JDK 26 and JDK 27 still use `warn` as the default. JDK documentation states that `deny` will become the default in a future release; do not assume a specific release milestone without an official announcement.

The `--illegal-final-field-mutation` option is expected to be removed after the transition period. Use it to find and fix dependencies, not to turn `allow` into a long-term operational configuration.

## 4. Creating a small program to verify `deny` mode

Create `FinalFieldDenyProbe.java`:

~~~java
import java.lang.reflect.Field;

public class FinalFieldDenyProbe {

    static final class Settings {
        private final String endpoint;

        Settings(String endpoint) {
            this.endpoint = endpoint;
        }

        String endpoint() {
            return endpoint;
        }
    }

    public static void main(String[] args) throws Exception {
        Settings settings = new Settings("https://before.example.test");

        Field field = Settings.class.getDeclaredField("endpoint");
        field.setAccessible(true);

        System.out.println("Before: " + settings.endpoint());

        field.set(settings, "https://after.example.test");

        System.out.println("After: " + settings.endpoint());
    }
}
~~~

Class `Settings` and the caller reside in the same unnamed module because the example runs on the classpath. `setAccessible(true)` can succeed, but the unnamed module has not been granted `final`-field mutation permission. Consequently, the write operation is illegal in the default configuration.

Compile with JDK 26:

~~~powershell
javac -d out src\FinalFieldDenyProbe.java
~~~

Run in each mode:

~~~powershell
# JDK 26 default: warn
java -cp out FinalFieldDenyProbe

# Explicitly specify warn
java --illegal-final-field-mutation=warn -cp out FinalFieldDenyProbe

# Print stack trace for every illegal mutation
java --illegal-final-field-mutation=debug -cp out FinalFieldDenyProbe

# Deny illegal mutation
java --illegal-final-field-mutation=deny -cp out FinalFieldDenyProbe
~~~

Expected results:

| Command | Result |
|---|---|
| Default or `warn` | Value is changed and the JVM emits a warning |
| `debug` | Value is changed; warning with stack trace |
| `deny` | `Field.set()` throws `IllegalAccessException`; the `After` print line does not execute |

An example warning looks like:

~~~text
WARNING: Final field endpoint in class FinalFieldDenyProbe$Settings
has been mutated reflectively by class FinalFieldDenyProbe
in unnamed module ...
WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release unless
final field mutation is enabled
~~~

The JVM emits at most one warning in `warn` mode per caller module. Thus, a single `warn` run may not display all modified fields in the same module. Use `debug` to get a warning and stack trace for every illegal mutation.

### Testing the effect of the allow-list

Re-run the example with:

~~~powershell
java --illegal-final-field-mutation=deny --enable-final-field-mutation=ALL-UNNAMED -cp out FinalFieldDenyProbe
~~~

In the classpath example, `ALL-UNNAMED` grants permission to code in unnamed modules. Because the package containing `Settings` is also accessible from a caller in the same module, the mutation can succeed even though the general handling mode is `deny`.

This is a test to understand the allow-list mechanism, not a default configuration to put into production. If you use it in CI for the entire classpath, you have granted a broad exception and may mask dependencies that need fixing.

## 5. Testing module and package cases

In modular applications, the caller and the class declaring the field may belong to two different modules. For example:

- `com.example.model` contains class `Settings` and declares the package.
- `com.example.legacy` contains the library performing reflection.

If the caller belongs to `com.example.legacy`, the package-opening configuration must target that caller. It can be declared in the module containing the target class:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.legacy;
}
~~~

The caller module also needs mutation permission granted at launch:

~~~powershell
java --enable-final-field-mutation=com.example.legacy --illegal-final-field-mutation=deny --module-path mods -m com.example.app/com.example.app.Main
~~~

If using `--add-opens` instead of `opens` in `module-info.java`, the package must still be opened in the right direction:

~~~powershell
java --add-opens=com.example.model/com.example.model.internal=com.example.legacy --enable-final-field-mutation=com.example.legacy --illegal-final-field-mutation=deny --module-path mods -m com.example.app/com.example.app.Main
~~~

`--enable-final-field-mutation` specifies the module performing the mutation, not the module declaring the field. Do not use the target module name in place of the caller module.

For code running on the classpath, the special value is `ALL-UNNAMED`. For code on the module path, list only caller modules that genuinely require permission. Avoid granting permission to all modules if only one legacy library needs it.

## 6. Running `deny` across the entire application and dependencies

A probe program only confirms the JVM is handling the option properly. It does not discover all dependencies of an application. Real execution paths must be run with the actual dependency graph.

Areas to test:

- Application startup and configuration loading.
- Dependency injection, object mapping, and configuration binding.
- ORM, persistence, proxies, and object hydration.
- Serialization/deserialization and data conversion.
- JSON/XML frameworks, mappers, and validation.
- Mocking, test fixtures, test data builders, and testing libraries.
- Plugins, extensions, dynamically loaded modules, and integration libraries.
- Error-handling, recovery, configuration-reload flows, and background tasks.

Libraries are typically where deep reflection occurs rather than business code. An application may pass unit tests yet still fail when running migrations, handling a rare payload type, starting a plugin, or executing an untested deserialization branch.

Follow the workflow:

1. Run the application with the current JDK 26 or JDK 27.
2. Run the test suite with `--illegal-final-field-mutation=deny`.
3. Run integration tests and end-to-end tests with the same JVM flag.
4. Exercise business operations that use reflection or framework mapping.
5. Record exceptions, declaring classes, and caller libraries.
6. Upgrade or replace the mutating dependency.
7. Re-run the same test suite in `deny` mode.
8. Create an allow-list only if an essential dependency cannot yet be fixed and has a documented technical justification.

Do not merely run one simple test and conclude the application is ready. You must cover actual deployed dependencies and execution paths.

## 7. Integrating `deny` mode into Gradle and Maven

### Gradle

Set the flag on the JVM running tests:

~~~kotlin
tasks.withType<Test>().configureEach {
    jvmArgs("--illegal-final-field-mutation=deny")
}
~~~

If the project has multiple types of test tasks, check all corresponding tasks, including unit tests, integration tests, and per-module tests. Tasks running the application via `JavaExec` also need the flag if you want to test that launcher:

~~~kotlin
tasks.withType<JavaExec>().configureEach {
    jvmArgs("--illegal-final-field-mutation=deny")
}
~~~

`Test` configuration applies only to the test-runner JVM. It does not automatically add the flag to the JVM running the Gradle daemon, production JVMs, or application processes launched outside Gradle.

### Maven Surefire and Failsafe

For Maven Surefire, add the flag to the forked JVM used to run tests:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--illegal-final-field-mutation=deny</argLine>
    </configuration>
</plugin>
~~~

If the project uses JaCoCo or another plugin that also configures `argLine`, merge existing options rather than overwriting them. Integration tests run via Maven Failsafe need similar configuration in that plugin.

This flag must be passed to the exact JVM running tests. Adding it to `javac` compiler arguments has no effect because it is a `java` command option.

### CI checks

In the pipeline, explicitly record:

- JDK vendor and version.
- Gradle wrapper or Maven version.
- Whether the JVM actually received `--illegal-final-field-mutation=deny`.
- Which test tasks and integration tests ran.
- Which dependencies were upgraded or replaced.
- Any remaining exceptions, if present.

Run the same configuration on developer machines and CI. Do not have the IDE run tests with `deny` while the pipeline or another test JVM still uses default `warn`.

## 8. Using `debug` to find call sites and JFR to inventory mutations

### `debug` mode

When you do not yet know which library is modifying `final` fields, run the application with:

~~~powershell
java --illegal-final-field-mutation=debug -jar app.jar
~~~

The JVM prints a warning and stack trace for every illegal mutation. The stack trace helps identify:

- The modified field and its declaring class.
- The class performing the mutation.
- The JAR or module containing the caller.
- The call path from the application to the library.

This is a suitable way to identify the dependency causing warnings while allowing the application to continue running during investigation. After finding the root cause, switch back to `deny` to confirm the fix eliminated the dependency.

### Java Flight Recorder

JDK 26 provides the JFR event `jdk.FinalFieldMutation`. The event can record `final` instance field mutations via deep reflection or obtaining a `MethodHandle` with write access via `Lookup.unreflectSetter(Field)`.

An inventory run can be performed with mutation permission explicitly enabled:

~~~powershell
java -XX:StartFlightRecording:filename=final-field-mutations.jfr --enable-final-field-mutation=ALL-UNNAMED -jar app.jar
~~~

After the application executes the flows to check, read the events:

~~~powershell
jfr print --events jdk.FinalFieldMutation final-field-mutations.jfr
~~~

The event can provide the declaring class, field name, thread, and stack trace. This is helpful for compiling a list of libraries needing updates.

This is a separate inventory run: `--enable-final-field-mutation=ALL-UNNAMED` grants permission to classpath code, so it no longer tests the denial policy for those modules. Use `debug` or `deny` in a separate run to test illegal behavior. When a mutation is rejected by `deny`, there is no successful field change to record as a mutation event.

Protect JFR files as internal diagnostic data. Stack traces may contain package names, file paths, and deployment details of the application.

## 9. Searching for traces in source code and dependencies

You can search for related APIs in source code:

~~~powershell
rg -n --glob "*.java" "setAccessible|trySetAccessible|getDeclaredField|unreflectSetter" src test
rg -n --glob "*.java" "\.set(Boolean|Byte|Char|Short|Int|Long|Float|Double)?\s*\(" src test
~~~

Search results are only a list of places to review. Not every `setAccessible()` call modifies a `final` field; a library might only read the field. Likewise, `set()` may be a normal business setter rather than `Field.set()`.

For external dependencies:

- Inspect stack traces in `debug` mode to identify the caller JAR and version.
- Use Gradle or Maven dependency reports to find direct and transitive dependencies.
- Check library release notes for JDK 26 support and changes regarding `final`-field mutation.
- Update to a fixed version or replace the library with an implementation that does not need to write `final` fields.
- Re-run integration tests with `deny` to verify.

Do not try to solve this by adding `--add-opens` for every package. Opening packages only addresses deep access; it does not resolve dependence on mutating `final` fields.

## 10. Fixing common dependencies

| Dependency source | Resolution direction |
|---|---|
| Dependency injection writing into `private final` fields | Use constructor injection or a factory provided by the owning class; upgrade the framework if it still uses mutation |
| Object mapper assigning `final` fields after creating the object | Configure constructor binding, creator, or supported factory |
| ORM loading data into `final` fields | Use mapping suited to the persistence model and a supported ORM version; avoid manually writing `final` fields |
| Serialization framework creating objects via reflection | Upgrade the framework and use supported serialization/deserialization mechanisms for the class |
| Mocking framework replacing `final` fields to create fixtures | Upgrade the framework; prefer factories, constructors, or test doubles |
| Configuration library mutating objects after initialization | Use a builder/mutable configuration before creating an immutable object |
| Unmaintained legacy library | Replace or isolate the component; grant mutation permission only if unremovable and controlled |

Example migrating from post-initialization mutation to a constructor:

~~~java
import java.util.Objects;

// Legacy design, needing a default value then modified by a library after creation:
final class LegacyServiceConfig {
    private final String endpoint;

    LegacyServiceConfig() {
        this.endpoint = "unset";
    }
}

// New design, passing data at initialization:
final class ServiceConfig {
    private final String endpoint;

    ServiceConfig(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }
}
~~~

In the second design, dependency injection or the object mapper passes the value to the constructor/factory. No post-initialization state change on the object is needed.

If configuration must change during the application's lifetime, do not use reflection to mutate `final` fields. Replace the entire immutable config object with a new instance through a well-designed synchronization point, or use a mutable data type with appropriate APIs and synchronization rules.

## 11. When is allow-listing `final`-field mutation necessary?

The primary goal is removing the dependency. Consider `--enable-final-field-mutation` only when:

- The dependency is genuinely required by the system.
- No compatible alternative version exists.
- The dependency cannot be fixed or replaced within the current timeline.
- The scope of fields and packages has been identified.
- The risk is accepted and a plan exists to remove the exception.

Example with a named-module library:

~~~powershell
java --enable-final-field-mutation=com.example.legacy --illegal-final-field-mutation=deny -jar app.jar
~~~

In this example, only caller module `com.example.legacy` is granted mutation permission. The package declaring the `final` field must still be open to the caller module per module system rules.

For classpath libraries:

~~~powershell
java --enable-final-field-mutation=ALL-UNNAMED --illegal-final-field-mutation=deny -jar app.jar
~~~

`ALL-UNNAMED` covers code in unnamed modules, so its scope is much broader than allow-listing one named module. Avoid this configuration if you can modularize or replace the dependency. Do not add it merely to make CI green again.

Maintain an exception record containing the caller module, target package, dependency, reason, owner, and review deadline. Running `deny` alongside an allow-list keeps the system rejecting all other unpermitted modules.

## 12. Test matrix to record

| Test case | Configuration | Result to verify |
|---|---|---|
| Probe with ordinary `final` instance field | Mutation not enabled, `warn` | Mutation runs with a warning |
| Probe with ordinary `final` instance field | Mutation not enabled, `debug` | Mutation runs with a warning and stack trace |
| Probe with ordinary `final` instance field | Mutation not enabled, `deny` | Mutation fails with `IllegalAccessException` |
| Probe with caller module enabled | `--enable-final-field-mutation` and `deny` | Mutation can run if package/access conditions are satisfied |
| `private` field in another module's package not open to caller | No suitable deep reflection access | `setAccessible(true)` may fail before the mutation step |
| `static final`, record, or hidden-class field | Any allow-list | Not writable via this mechanism; verify API denial |
| Application and full test suite | `deny`, no broad allow-list | Business flows complete without relying on illegal mutation |

A run is considered passing only when business tests and integration tests have run with sufficient coverage, no illegal mutations are rejected by `deny`, and any remaining exceptions (if any) are clearly bounded.

## 13. Common testing pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `deny` still allows a mutation | Caller module was enabled via `--enable-final-field-mutation` | Check all VM arguments, especially `ALL-UNNAMED` |
| `setAccessible(true)` throws `InaccessibleObjectException` | Package is not open to the caller | Check module descriptor and encapsulation boundaries; do not confuse with `final`-field permission |
| `Field.set()` throws `IllegalAccessException` | Mutation not permitted or field is unmodifiable | Identify caller module, field kind, and API conditions |
| No warning seen on a second mutation | `warn` emits at most one warning per caller module in a process | Use `debug` for a stack trace of each mutation |
| Unit tests pass but production fails | Production paths or dependencies were not tested | Run integration/end-to-end tests with the exact dependency graph |
| JFR has no events when running `deny` | Mutation was blocked, so no successful write occurred | Use `debug` to locate blocked calls; run a separate JFR inventory when needed |
| Added `--add-opens` yet `deny` still rejects | Opening a package does not grant `final`-field mutation permission | Fix the dependency or grant permission to the caller module for an approved exception |
| Enabling `ALL-UNNAMED` makes tests pass | All classpath code was granted permission | Remove the broad allow-list and re-run `deny` to find the actual dependency |

## 14. Practical lab

Perform using JDK 26 or JDK 27. No preview flags are needed.

1. Compile `FinalFieldDenyProbe` and run in default mode. Record the warning and value after mutation.
2. Re-run with `--illegal-final-field-mutation=debug`. Identify the caller class, module, and stack trace.
3. Run with `--illegal-final-field-mutation=deny`. Verify `Field.set()` throws `IllegalAccessException`.
4. Try `--enable-final-field-mutation=ALL-UNNAMED` with `deny`. Explain why the classpath caller is permitted to mutate in this example.
5. Remove `--enable-final-field-mutation` but add `--add-opens` in a named-module example. Verify that opening a package does not by itself grant `final`-field mutation permission.
6. Create a test case for a record or `static final` field and confirm an allow-list cannot make it modifiable.
7. Enable JFR in a separate inventory run and read `jdk.FinalFieldMutation` to identify the field and call stack.
8. Run the application's test suite with `deny`, including unit tests, integration tests, and key startup/serialization/mapping paths.
9. Upgrade the mutating dependency or replace it with constructor/factory binding.
10. Re-run all tests with `deny` without broad permissions. Document any remaining exceptions and reasons if genuinely required.

**Completion criteria:** explain the difference between deep reflection permission and `final`-field mutation permission; run the probe in `warn`, `debug`, and `deny`; recognize `IllegalAccessException` and `InaccessibleObjectException`; identify the mutating module/library using stack traces or JFR; configure `deny` for test JVMs; eliminate the dependency or keep allow-lists minimal; verify the application runs on JDK 26 and JDK 27 without relying on illegal mutations.

## 15. Official references

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500) — goals and roadmap for restricting `final`-field modification via deep reflection.
- [Oracle JDK 26 Migration Guide: Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html) — `allow`, `warn`, `debug`, `deny` modes, allow-lists, and how to locate mutating code.
- [Java 26 Field API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html) — `setAccessible` conditions, writability, and non-modifiable fields.
- [Java 26 Mutation Methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html) — list of mutation methods and permission-granting rules.
- [Java 26 java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — syntax of the two JVM options `--enable-final-field-mutation` and `--illegal-final-field-mutation`.
- [Java 27 Migration Guide: Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html) — corresponding guide for JDK 27.
- [Java 27 java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — confirmation of JDK 27 modes and default.
- [Inside Java: Avoiding Final Field Mutation](https://inside.java/2026/04/27/avoiding-final-field-mutation/) — alternative design approaches to reflection mutation.

JDK 26 and JDK 27 still default to `warn` at the time of writing. Use `deny` in CI and test environments to detect dependencies early, then fix libraries or object initialization structures. Do not rely on a temporary compatibility flag remaining available in future JDK releases.
