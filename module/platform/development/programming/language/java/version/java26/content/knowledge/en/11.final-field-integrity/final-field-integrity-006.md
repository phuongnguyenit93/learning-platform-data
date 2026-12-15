# Identifying Frameworks or Libraries Still Mutating `final` Fields

Starting in JDK 26, the JVM warns when code uses deep reflection to rewrite an object's `final` field after the constructor has run. This change is part of JEP 500: Prepare to Make Final Mean Final. The goal is to let applications rely on the meaning of `final`, improve correctness, and pave the way for safer JVM optimizations.

The issue commonly originates from libraries or frameworks rather than directly from business code. Categories to inspect include dependency injection using field injection, JSON/XML mapping libraries, ORM/hydration, custom serializers, object cloning libraries, mocking/test tools, and libraries that construct objects via reflection. Do not conclude a specific framework is problematic merely because it uses reflection; identify the exact version, configuration, and actual call path.

Both JDK 26 and JDK 27 emit warnings by default for unpermitted deep-reflection operations. In a future release, the default behavior will switch to denying the operation. This lesson guides you through finding dependencies causing mutation, distinguishing package access permission from `final`-field mutation permission, testing `deny` mode, and replacing unsuitable object-initialization patterns.

## 1. What does JEP 500 change?

In Java, `final` fields are expected to receive their value only during object initialization. Prior to JDK 26, however, code could use reflection to open access and then write to a non-static `final` field:

~~~java
Field field = Config.class.getDeclaredField("timeout");
field.setAccessible(true);
field.set(config, 30);
~~~

This practice breaks the contract published by the class. Other code may rely on the assumption that a `final` value does not change after the constructor finishes. The JVM may also optimize `final`-field reads based on that assumption. When a library silently modifies a `final` field, observed results can become inconsistent between reflective access and normal access.

JEP 500 initiates the process of tightening `final`-field writes via deep reflection:

| Version | Key behavior |
|---|---|
| JDK 25 and earlier | Deep reflection can write certain non-static `final` fields if access conditions permit; no JEP 500 warning |
| JDK 26 | Still allows illegal mutations by default, but warns on the first occurrence per caller module |
| JDK 27 | Continues warning under JEP 500 policy; `debug` or `deny` can be used to locate and block |
| Future release | Expected to switch default to `deny`; the JDK will reject unpermitted mutations |

JEP 500 is not a preview feature. It is a runtime behavior change in JDK 26; no preview flag is required to use or test it.

## 2. Distinguishing deep access from `final`-field mutation permission

These two permissions are independent:

- **Deep reflection access** allows code to access non-public members via reflection, typically using `setAccessible(true)` or `trySetAccessible()`.
- **Final field mutation permission** allows the calling code's module to perform write operations on non-static `final` fields under conditions defined by the JDK.

Therefore, opening a package does not automatically grant permission to mutate `final` fields. Conversely, granting `final`-field mutation permission does not automatically open private packages to another module.

For a `private final` field in another module, both conditions are normally required:

1. The package containing the class declaring the field is opened to the library's module.
2. The calling module is granted `final`-field mutation permission.

Example when the library runs on the classpath and the target class is in a named module:

~~~sh
java \
  --add-opens=app.model/com.example.model=ALL-UNNAMED \
  --enable-final-field-mutation=ALL-UNNAMED \
  -jar application.jar
~~~

If the library runs inside a named module, replace `ALL-UNNAMED` with the corresponding calling module name:

~~~sh
java \
  --add-opens=app.model/com.example.model=framework.module \
  --enable-final-field-mutation=framework.module \
  -m app.main/com.example.Main
~~~

These options only illustrate how to grant permissions when necessary. When the calling module is on the classpath, `ALL-UNNAMED` applies to all code in unnamed modules and cannot be scoped down to an individual JAR. If narrower permission is desired, consider packaging the library as a named module and granting permission only to that module.

### 2.1. Conditions for `Field.set` to write a `final` field

In JDK 26, writing a `final` field via `Field` mutation methods can succeed only when the relevant conditions are met:

- Access on the `Field` object has been enabled with `setAccessible(true)`.
- The calling code's module is granted `final`-field mutation permission.
- Module access rules permit the operation: same module, or `public` field/class in an appropriately exported package, or the package is open to the caller.
- The field is non-static.
- The class declaring the field is neither a record nor a hidden class.

Some fields can never be modified with `Field.set`, even when `setAccessible(true)` succeeds:

- `static final` fields in any class or interface.
- `final` fields declared in a record.
- `final` fields declared in a hidden class.

The mutation methods tracked by the JDK include `Field.set` and its corresponding primitive setters, along with `MethodHandles.Lookup.unreflectSetter(Field)`. Obtaining a `Field` object or calling `setAccessible(true)` does not prove that `final`-field write permission has been granted.

### 2.2. Why isn't `--add-opens` enough?

Consider a library that already has package-opening permission:

~~~sh
java --add-opens=app.model/com.example.model=ALL-UNNAMED -jar application.jar
~~~

This option resolves deep access into the package. If the caller has not been granted `final`-field mutation permission, JDK 26 still treats writing the `final` field as illegal and emits a warning. When running with `deny`, the operation is rejected.

Do not add `--add-opens` indiscriminately to suppress warnings. Read the warning to identify the caller and target package, then decide whether the library genuinely needs deep access.

## 3. Identifying library categories that may write `final` fields

A framework may use reflection to read annotations, look up constructors, invoke factories, or read `private` fields without ever writing `final` fields. Only code paths that actually perform mutation fall within JEP 500's warning scope.

| Library category | Risky implementation pattern | Alternative to inspect |
|---|---|---|
| Dependency injection | Creates an empty object then assigns dependencies into `private final` fields | Constructor injection or a factory invoked by the framework |
| JSON/XML/object mapper | Creates an object without a constructor then writes each field | Creator constructor, record, factory, or builder |
| ORM and hydration | Restores entities by assigning `final` fields directly | Constructor/factory mapping or hydration APIs supported by the framework |
| Custom serializer | Uses `Field.set` to restore data into `final` fields | Serialization proxy, record proxy, or constructor mapping |
| Mocking and test utilities | Mutates `final` fields to inject dependencies or set test state | Constructor seam, factory, interface, or supported test APIs |
| Clone/copy utilities | Calls `clone` then replaces a `final` field with a new copy | Copy constructor or static copy factory |
| Configuration frameworks | Creates a bean first then rewrites `final` fields | Constructor binding or immutable configuration objects |

These are design patterns to investigate, not a list of frameworks guaranteed to emit warnings. Behavior varies by version and configuration. A newer version may have moved to constructor binding, while an older adapter still uses reflection.

Also distinguish JEP 500 warnings from all other mechanisms that write `final` fields. JEP 500 focuses on the reflection and `MethodHandles` mutation methods specified in the documentation. Internal mechanisms, JNI, or `Unsafe` have separate rules; seeing no JEP 500 warning does not prove the entire dependency tree has no path writing `final` fields.

## 4. Reading warnings to find the exact dependency

JDK 26 defaults to `warn` mode. The first time a module performs an illegal `final`-field mutation, the JVM emits a warning like:

~~~text
WARNING: Final field timeout in class com.example.Config
has been mutated reflectively by class com.vendor.mapper.FieldWriter
in unnamed module @... (file:/.../mapper.jar)
WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release unless
final field mutation is enabled
~~~

The warning reports:

- The name of the `final` field being written.
- The class declaring the field.
- The class performing the mutation.
- The caller's module.
- The code source location, often helping identify the JAR containing the library.

Within a module, `warn` mode emits at most one warning. A single warning does not mean only one field or one call site is affected. If you want to see every mutation with its stack trace, use `debug` mode.

### 4.1. Enabling `debug` to obtain stack traces

~~~sh
java --illegal-final-field-mutation=debug -jar application.jar
~~~

`debug` allows mutations to continue while printing a warning and stack trace for each illegal mutation. Use the stack trace to locate the library method performing `Field.set` or `unreflectSetter`, then record the dependency and version in your migration report.

When running your test suite, exercise critical business flows: application startup, bean creation, configuration reading, payload deserialization, entity hydration, object cloning, and running tests. A library that only writes a `final` field in an uncommon code branch might not appear during a short smoke test.

## 5. Using JFR to profile `final`-field mutations

JDK 26 includes a JFR event named `jdk.FinalFieldMutation`. The event records `final` instance field mutations via deep reflection or creating a field-writing `MethodHandle` via `Lookup.unreflectSetter`. The event can provide the declaring class, field name, thread, and stack trace.

Start the application with JFR:

~~~sh
java \
  -XX:StartFlightRecording=filename=final-field-audit.jfr \
  --illegal-final-field-mutation=warn \
  -jar application.jar
~~~

After executing the business flows to inspect, view the events:

~~~sh
jfr print --events jdk.FinalFieldMutation final-field-audit.jfr
~~~

JFR is useful when collecting evidence over a long run or in a staging environment. The event reflects mutations that were performed; an operation rejected by `deny` where no mutation occurred does not produce a corresponding mutation event. To see blocked illegal attempts or when stack traces per attempt are needed, use `debug` or `deny` in a dedicated test.

JFR and `debug` serve two different goals:

| Tool | Best used when |
|---|---|
| `warn` | You want quick detection during normal runs with minimal log output |
| `debug` | You want stack traces for every illegal mutation |
| JFR | You want structured events collected across long workloads for later analysis |
| `deny` | You want to test whether the application still depends on illegal mutations |

## 6. Creating a small program to reproduce the warning

Create `FinalMutationProbe.java`:

~~~java
import java.lang.reflect.Field;

public class FinalMutationProbe {

    static final class Config {
        private final int timeout = 10;

        int timeout() {
            return timeout;
        }
    }

    public static void main(String[] args) throws Exception {
        Config config = new Config();

        Field field = Config.class.getDeclaredField("timeout");
        field.setAccessible(true);

        field.setInt(config, 30);

        System.out.println("Reflection read: " + field.getInt(config));
        System.out.println("Normal read: " + config.timeout());
    }
}
~~~

Compile:

~~~sh
javac FinalMutationProbe.java
~~~

Run in each mode:

~~~sh
java FinalMutationProbe
java --illegal-final-field-mutation=debug FinalMutationProbe
java --illegal-final-field-mutation=deny FinalMutationProbe
~~~

In JDK 26's default mode, the illegal mutation is allowed to proceed while emitting a warning on the first occurrence for the unnamed module. In `debug` mode, a warning with a stack trace is emitted each time. In `deny` mode, `Field.setInt` throws `IllegalAccessException` for the illegal mutation.

Do not rely on field values read back after mutation to write application logic. The `Field` API warns that mutating a `final` field outside instance reconstruction before the object is shared can yield unpredictable results; some code may continue reading the old value due to optimizations or how the JVM handles `final` fields.

## 7. Running strict testing with `deny`

This is an essential step to know whether the application still depends on illegal mutations:

~~~sh
java --illegal-final-field-mutation=deny -jar application.jar
~~~

In CI or a test profile, run the entire integration test suite with `deny`. Do not add `--enable-final-field-mutation` for the module under audit; if the caller has been granted permission, that mutation is no longer considered illegal and will not be denied.

If the project already has broad permission flags, create a test profile without those flags. For classpath code, also check launch configurations and the executable JAR's manifest if the project declares `Enable-Final-Field-Mutation`.

The expected outcome is that initialization, binding, and deserialization flows operate without needing illegal `final`-field writes. If `deny` causes tests to fail, use the exception stack trace to identify the library to upgrade or replace.

## 8. Distinguishing platform serialization from ordinary serializers

JEP 500 governs ordinary deep-reflection mutation. The default Java platform serialization mechanism has its own field-restoration path for `Serializable` objects. This mechanism is maintained separately and does not mean every JSON, XML, or mapper library is exempt from JEP 500 rules. If an application-written `readObject` method calls `Field.set` to assign a `transient final` field, that `Field.set` call is still ordinary deep-reflection mutation and is subject to JEP 500 rules.

Some serialization libraries may use `ReflectionFactory` or the platform serialization mechanism intended for `Serializable`. That is a critical internal API with special scope and should not be treated as a general replacement for constructors. Adding `Serializable` to a class solely to avoid warnings can bring complex protocols, invalid-data risks, and long-term compatibility constraints.

Processing paths should be categorized specifically:

- `ObjectInputStream` and platform serialization have special handling for `Serializable`.
- Custom serializers using `Field.set` on `private final` fields follow the deep-reflection path and are subject to JEP 500 rules.
- A library using `ReflectionFactory` for `Serializable` may take a special path that does not emit JEP 500 warnings.
- Records are restored via their canonical constructor under the record serialization protocol; `final` component fields cannot be modified with `Field.set`.

Therefore, checking for warnings is necessary but not sufficient proof of every way a library reconstructs objects. Read the serializer's documentation, inspect stack traces, and test with actual model classes.

## 9. Alternatives to mutation in frameworks and libraries

### 9.1. Dependency injection: prefer constructor injection

Do not create an object and then write dependencies into `final` fields. Have the constructor accept all required dependencies:

~~~java
final class PaymentService {
    private final PaymentRepository repository;
    private final Clock clock;

    PaymentService(PaymentRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }
}
~~~

The container can locate the appropriate constructor, resolve dependencies, and invoke the constructor. `final` fields are assigned during valid initialization; no `Field.set` is needed.

### 9.2. Object mappers: use creator, record, or factory

For data models, you can use a record so data is passed through the canonical constructor:

~~~java
record Customer(String id, String displayName, int level) { }
~~~

If an ordinary class is needed, the serializer should support a constructor or static factory designated via annotations/configuration. For classes with invariants, constructors/factories can validate data before creating the object.

Do not create an empty object and then bulk-write `private final` fields. That bypasses validation and can produce instances in an invalid state.

### 9.3. Serializers: use a serialization proxy or intermediate data

A common approach is converting an object into a separate representation and then reconstructing the object via a constructor or factory. The serialization proxy pattern uses an intermediate representation so the target object's `final` state never needs direct mutation.

For JSON/YAML/Protobuf formats, an intermediate record or DTO can be used and converted to the domain object via a constructor. This also helps control versioning and validation.

### 9.4. Clone/copy: use a copy constructor or static factory

If cloning requires replacing a `final` collection with a new copy, consider a copy constructor:

~~~java
final class UserProfile {
    private final List<String> roles;

    UserProfile(List<String> roles) {
        this.roles = List.copyOf(roles);
    }

    UserProfile copy() {
        return new UserProfile(roles);
    }
}
~~~

There is no need to call `Object.clone` and then use reflection to replace a `final` field. A copy constructor or static factory can prepare the data before assigning fields in the constructor.

### 9.5. Tests and mocking: create seams instead of mutating `final` fields

If a test needs to swap a dependency or configuration value, use constructor injection, a factory, an interface, or a test fixture. For classes that cannot be changed, prefer framework-supported test APIs and upgrade the mocking library. Do not add JVM-wide mutation permission just so a test utility can mutate a `final` field.

## 10. When should mutation permission be considered?

The long-term goal is to not depend on deep reflection to mutate `final` fields. However, an essential library may not yet have a replacement version and cannot be fixed immediately. In that case, the application owner can explicitly grant permission to the calling module.

Example for classpath code:

~~~sh
java --enable-final-field-mutation=ALL-UNNAMED -jar application.jar
~~~

Example for a named module:

~~~sh
java --enable-final-field-mutation=framework.module -m app.main/com.example.Main
~~~

If the target package is private in another module, it must still be opened to the caller per module rules. The enable flag does not replace `--add-opens`.

Principles for temporary use:

- Grant permission to the exact calling module; avoid `ALL-UNNAMED` if the library can run in a named module.
- Document the dependency, version, mutated class/field, and why it cannot yet be replaced.
- Have an issue or upgrade plan to remove the flag.
- Keep strict `deny` tests in another pipeline to catch regressions.
- Do not use `--illegal-final-field-mutation=allow` as a long-term production configuration; it is a transitional mode and will be removed.
- Do not add the flag across all environments merely to hide warnings.

Note: `--illegal-final-field-mutation` controls how unpermitted mutations are handled system-wide; `--enable-final-field-mutation` grants permission to specific caller modules. The two options serve different purposes.

## 11. Workflow for auditing dependencies before a JDK upgrade

For a large application, the following workflow can be applied:

1. **Inventory dependencies**: record frameworks, serializers, ORMs, DI containers, mocking libraries, and test plugins along with their actual resolved versions.
2. **Check release documentation**: look for JDK 26/27 compatibility notes, issues regarding `final`-field mutation, constructor binding, and record support.
3. **Run with JDK 26 default**: capture `stderr` to collect warnings. Record caller module, class, field, and code source.
4. **Run `debug` in staging/test**: capture stack traces for each mutation to pinpoint the method and JAR.
5. **Record JFR for long workloads**: analyze `jdk.FinalFieldMutation` events by class, field, and stack trace.
6. **Run strict `deny`**: do not enable mutation permission for the module under audit; run integration tests and key business flows.
7. **Upgrade or replace libraries**: prefer versions already using constructors/factories, records, or appropriate deserialization mechanisms.
8. **Re-test**: keep `deny` in CI to prevent new dependencies from reintroducing mutation.
9. **Narrow temporary permissions**: only if replacement is truly not yet possible, grant permission to the required caller module and set a deadline for resolution.

Do not inspect only unit tests. Libraries may only write `final` fields during application context startup, deserializing special payloads, creating proxies, cloning objects, or running a specific test branch. Exercise critical production scenarios as well.

## 12. Diagnostic table

| Symptom | Possible cause | Resolution |
|---|---|---|
| JDK 26 emits a warning at startup | A dependency uses deep reflection to write a `final` field | Use `debug` or JFR to find the caller |
| Only one warning despite many classes | `warn` limits output to at most one warning per caller module | Run `debug` to see every mutation |
| `--add-opens` does not silence the warning | The package is open, but the caller lacks `final`-field mutation permission | Identify the caller module; prioritize fixing the dependency |
| `deny` causes `IllegalAccessException` | An unpermitted illegal mutation exists | Use the stack trace to upgrade/replace the library |
| Mutation still runs under `deny` | The caller was granted permission via `--enable-final-field-mutation` or an equivalent mechanism | Check all JVM flags and manifests; remove permissions during audit |
| No JEP 500 warning, yet the object still changes | The library may use another mechanism such as platform serialization or an internal/native path | Inspect the implementation, documentation, and corresponding diagnostic tools |
| Framework creates objects without needing to mutate `final` fields | The framework uses constructors/factories or another API | No permission needed; keep `deny` tests |
| Error occurs only with named modules | Package not open or caller module not enabled | Distinguish `--add-opens` from `--enable-final-field-mutation` |
| Cannot write `final` component of a record | Record `final` fields are non-modifiable | Use the canonical constructor or create a new record |

## 13. Status and scope of application in JDK 26/27

JEP 500 is a runtime behavior change already included in JDK 26. JDK 27 continues warning on deep-reflection mutation cases; this is neither a preview nor an incubator API.

| Component | Status |
|---|---|
| JEP 500 in JDK 26 | Implemented; defaults to `warn` |
| JEP 500 in JDK 27 | Continues `warn`; `debug` and `deny` can be used |
| `--enable-final-field-mutation` | Explicit opt-in mechanism for caller modules when genuinely needed |
| `--illegal-final-field-mutation` | Transitional option with `allow`, `warn`, `debug`, `deny`; expected to be removed in the future |
| Default `deny` | Direction for a future release; do not assign a specific version number until officially announced |

JEP 500 applies to deep-reflective `final`-field mutation through the mutation methods specified in the documentation. Do not confuse this change with prohibiting all `final` fields from being read via reflection, or blocking all deserialization operations.

## 14. Checklist for identifying libraries still mutating `final` fields

- [ ] Ran the application on JDK 26 or JDK 27 and saved warnings.
- [ ] Ran `--illegal-final-field-mutation=debug` to capture stack traces.
- [ ] Identified the calling class, module, JAR, and dependency version.
- [ ] Checked DI, ORM, serializer, mapper, clone utility, and test frameworks.
- [ ] Distinguished deep reflection from special serialization mechanisms.
- [ ] Checked whether the target field is `static final`, a record field, or a hidden-class field.
- [ ] Understood that `--add-opens` does not by itself grant `final`-field mutation permission.
- [ ] Ran tests with `--illegal-final-field-mutation=deny` and removed enable permissions in the audit profile.
- [ ] Upgraded or replaced libraries to use constructors/factories/records where possible.
- [ ] If temporary permission is still needed, scoped it to the caller module and documented a removal plan.
- [ ] Kept strict tests in CI to detect new dependencies reintroducing mutation.

## References

- [JEP 500 — Prepare to Make Final Mean Final](https://openjdk.org/jeps/500): goals, scope, and roadmap for tightening `final`-field mutation.
- [Preparing for final Field Mutation Restrictions — Java SE 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html): warnings, the two runtime options, `debug`, `deny`, and JFR.
- [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirms JDK 27 continues warning on deep-reflection mutation.
- [Java SE 26 Field API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html): access conditions and non-modifiable fields.
- [Java SE 26 Mutation Methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html): mutation methods and `final`-field mutation permissions.
- [Avoiding Final Field Mutation — Inside Java](https://inside.java/2026/04/27/avoiding-final-field-mutation/): replacement patterns for DI, serialization, cloning, and constructor-based initialization.
- [Java SE 26 ObjectInputStream API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputStream.html): platform serialization mechanism and record handling.
