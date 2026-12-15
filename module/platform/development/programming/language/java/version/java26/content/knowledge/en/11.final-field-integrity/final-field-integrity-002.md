# Warnings on Mutating `final` via Deep Reflection Starting in Java 26

## Objectives

After this lesson, you can:

- Explain why mutating a `final` field after an object is initialized undermines program integrity.
- Identify which reflection operations can write to a `final` instance field.
- Understand JDK 26's new warnings under JEP 500 and the scope of affected fields.
- Distinguish deep reflection access rights from permission to mutate `final` fields.
- Use `--illegal-final-field-mutation` to detect libraries that still mutate `final` fields.
- Enable `--enable-final-field-mutation` only for modules that truly require it during migration.
- Test applications with `deny` mode and replace `final` mutations with appropriate designs.

## 1. Why do `final` fields need protection?

In Java, `final` indicates that a field is assigned only during valid initialization. For an instance field, the value is normally set in the field declaration or constructor and then remains unchanged throughout the object's lifetime.

~~~java
final class ServerConfig {
    private final String host;
    private final int port;

    ServerConfig(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
~~~

Once an object is created, other parts of the program can rely on the assumption that `host` and `port` do not change. This supports:

- **Correctness:** configuration state does not unexpectedly change after being validated.
- **Thread safety:** `final` fields enjoy initialization and safe-publication guarantees under the Java Memory Model if the object is constructed properly.
- **JVM optimization:** the compiler and JIT can rely on the stability of `final` fields to optimize reads and value usage.
- **Security:** libraries or untrusted code have a harder time modifying an object's internal invariants after it has been created.

However, for many years, deep reflection could bypass this boundary. Code with deep access to a field could call `setAccessible(true)` and then use `Field.set(...)` to mutate certain `final` instance fields after the constructor. This undermines the meaning of `final` and makes it difficult for the runtime to rely on the invariants provided by the language and JMM.

## 2. How can deep reflection mutate a `final` field?

Deep reflection allows code to access private members or members in non-exported packages, provided package-opening and access conditions are met.

The example below illustrates the legacy approach of using reflection to mutate a `final` instance field:

~~~java
import java.lang.reflect.Field;

final class UserConfig {
    private final String role;

    UserConfig(String role) {
        this.role = role;
    }

    String role() {
        return role;
    }
}

public class FinalFieldMutationDemo {
    public static void main(String[] args) throws Exception {
        UserConfig config = new UserConfig("reader");

        Field role = UserConfig.class.getDeclaredField("role");
        role.setAccessible(true);
        role.set(config, "administrator");

        System.out.println(config.role());
    }
}
~~~

On JDK 26, if permission to mutate `final` fields has not been granted to the module calling reflection, the operation above is still allowed in the default mode, but the JVM emits a warning. For the example running on the classpath, the calling module is the unnamed module; the warning appears at most once for that module.

This example should not be treated as a recommended object-configuration technique. It merely illustrates the behavior that JEP 500 is placing on a path toward restriction.

## 3. What does JEP 500 change in JDK 26?

JEP 500 is titled **Prepare to Make Final Mean Final**. JDK 26 begins warning when code uses deep reflection to mutate a `final` field without the calling module having been explicitly granted permission.

An example warning looks like:

~~~text
WARNING: Final field role in class com.example.UserConfig
has been mutated reflectively by class com.example.LegacyMapper
in unnamed module @...

WARNING: Use --enable-final-field-mutation=ALL-UNNAMED to avoid a warning
WARNING: Mutating final fields will be blocked in a future release
unless final field mutation is enabled
~~~

The message helps identify:

- Which field was mutated.
- Which class declares that field.
- Which class/module performed the mutation.
- The option to grant explicit permission if that case is genuinely necessary.

JDK 26 defaults to `warn` mode: an illegal mutation still executes, but a warning is emitted the first time a module performs this behavior. At most one warning is emitted per calling module, not one warning per field.

This is a preparatory phase. In a future release, the default behavior will switch to denying `final`-field mutations if the calling module has not been granted permission. JEP 500 aims to ensure `final`-field integrity by default.

## 4. Scope: which operations and field kinds are affected?

The mutation methods in Java SE capable of writing to a non-static `final` field include:

- `Field.set(Object, Object)`
- `Field.setBoolean(Object, boolean)`
- `Field.setByte(Object, byte)`
- `Field.setChar(Object, char)`
- `Field.setInt(Object, int)`
- `Field.setLong(Object, long)`
- `Field.setFloat(Object, float)`
- `Field.setDouble(Object, double)`
- `MethodHandles.Lookup.unreflectSetter(Field)`

JEP 500 focuses on the ability to mutate **final instance fields** after an object has been initialized. Cases to distinguish:

| Case | Mutability via mutation methods |
|---|---|
| `final` instance field of an ordinary class | May be allowed if access conditions and mutation permission are satisfied |
| `static final` field | Not allowed to mutate via this mechanism |
| `final` field of a record | Not allowed to mutate via this mechanism |
| `final` field of a hidden class | Not allowed to mutate via this mechanism |
| Reading a `final` field via reflection | Not the mutation behavior JEP 500 warns about |
| Calling `Field.set` on a non-`final` field | Not subject to this `final`-field mutation restriction |

`setAccessible(true)` does not make every `final` field writable. Existing restrictions on `static final` fields, records, and hidden classes still apply.

Nor does JEP 500 turn every reflective access into an error. Reading fields, invoking methods, or accessing non-`final` members remains subject to current reflection and strong encapsulation rules.

## 5. Two independent conditions: opening packages and granting mutation permission

This is the most important point when handling warnings.

For a module to use deep reflection to mutate a `final` instance field in JDK 26, two layers of permission must be distinguished:

1. **Deep access permission:** the package containing the declaring class must be open to the module performing reflection. For named modules, this may require `opens` in the module descriptor or `--add-opens` at runtime.
2. **Final-field mutation permission:** the module performing the operation must be granted permission via `--enable-final-field-mutation`.

These two permissions do not substitute for each other.

- `--add-opens` allows deep reflection to reach members in a package; it does not by itself grant permission to mutate `final` fields under JEP 500.
- `--enable-final-field-mutation` grants the calling module permission to mutate `final` instance fields in already-opened packages; it does not by itself open packages or bypass strong encapsulation.
- Simply calling `setAccessible(true)` does not mean the module has been granted permission to mutate `final` fields.

For example, an application has a named module `legacy.mapper` that needs to mutate a `final` instance field in package `com.example.model` within module `domain.model`:

~~~bash
java \
  --add-opens=domain.model/com.example.model=legacy.mapper \
  --enable-final-field-mutation=legacy.mapper \
  -m app.main/com.example.Main
~~~

The illustrative syntax above must be adjusted to the application's actual module names, packages, and main module. Open only the exact package to the exact calling module. Do not broaden it to `ALL-UNNAMED` or `ALL-MODULE-PATH` without a specific reason.

## 6. Modes of `--illegal-final-field-mutation`

This option determines how the JVM handles `final`-field mutations without explicit permission:

| Value | Behavior |
|---|---|
| `allow` | Allows mutation without warning |
| `warn` | Allows mutation and warns on the first occurrence per module |
| `debug` | Allows mutation, emitting a warning and stack trace for every mutation |
| `deny` | Denies mutation; `Field.set` throws `IllegalAccessException` |

In JDK 26:

- `warn` is the default.
- `allow`, `warn`, and `debug` serve the transition period.
- `deny` can be enabled early to detect compatibility failures before this behavior becomes the default in a future release.
- The `--illegal-final-field-mutation` option is a transitional mechanism and will be removed in a future release.

Example running the default mode explicitly:

~~~bash
java --illegal-final-field-mutation=warn -jar app.jar
~~~

To find every mutation site and obtain stack traces:

~~~bash
java --illegal-final-field-mutation=debug -jar app.jar
~~~

To test runnability when `final`-field mutation is denied:

~~~bash
java --illegal-final-field-mutation=deny -jar app.jar
~~~

`allow` mode should only be a temporary measure when keeping an application running while identifying dependencies that need replacement. It should not be adopted as a long-term configuration.

## 7. Selective permission with `--enable-final-field-mutation`

If a legacy library cannot yet be replaced and genuinely needs to mutate `final` instance fields, the application can grant explicit permission to the calling module.

### Code running on the classpath

Classes on the classpath belong to the unnamed module. Permission can be granted to all classpath code:

~~~bash
java --enable-final-field-mutation=ALL-UNNAMED -jar app.jar
~~~

This option has broad scope: all code on the classpath is granted permission to mutate `final` instance fields when the target package is open to it. Use it only after identifying the required dependency and when narrowing to a named module is not possible.

### Code running on the module path

Specify the module performing the mutation:

~~~bash
java --enable-final-field-mutation=legacy.mapper,legacy.serializer \
     -m app.main/com.example.Main
~~~

Modules not in the list are still treated as unpermitted. Remember that the package declaring the field must also be open to the corresponding module.

### Combining permission with `deny` mode

You can enable strict mode system-wide while permitting specific approved modules:

~~~bash
java \
  --enable-final-field-mutation=legacy.mapper \
  --illegal-final-field-mutation=deny \
  -m app.main/com.example.Main
~~~

In this configuration, module `legacy.mapper` can still mutate `final` instance fields if the target package is open to it. Other unpermitted modules will be denied.

The purpose of `--enable-final-field-mutation` is to create an intentional, auditable exception. It is not a substitute for updating libraries.

## 8. Finding which library is mutating `final` fields

Warnings usually originate from frameworks, serializers, mappers, dependency injection libraries, or test tools rather than directly from business code.

Root-cause investigation workflow:

1. Run the application on JDK 26 with the default configuration or `--illegal-final-field-mutation=debug`.
2. Collect warnings and stack traces across key business flows.
3. Identify the calling module, JAR, library version, class, and mutated field.
4. Look for a newer library version that no longer mutates `final` fields.
5. If no fix exists yet, report upstream or replace the library; grant temporary permission only after a clear assessment.
6. Re-run with `--illegal-final-field-mutation=deny` to verify the execution paths have been resolved.

### Using JDK Flight Recorder

When JFR is enabled, the JDK records the `jdk.FinalFieldMutation` event for `final` instance field mutations via deep reflection and when creating a `MethodHandle` setter with `Lookup.unreflectSetter(Field)`. The event records the declaring class, field name, thread, and stack trace.

Start the application with JFR:

~~~bash
java -XX:StartFlightRecording:filename=final-field-audit.jfr \
     -jar app.jar
~~~

After the application executes the flows under inspection, read the events:

~~~bash
jfr print --events jdk.FinalFieldMutation final-field-audit.jfr
~~~

JFR can be combined with `--enable-final-field-mutation` if you need to observe already-permitted mutations. Do not use `deny` in the same measurement run if the goal is to record successful mutations, because a denied operation does not produce a successful mutation event.

## 9. Replacing deep reflection mutation with proper design

The sustainable fix is to eliminate the need to change `final` fields after the constructor has run.

| Previous need | Alternative direction |
|---|---|
| Deserializing by creating an empty object then writing to `final` fields | Use a constructor/canonical constructor or factory supported by the framework |
| Dependency injection writing directly to `private final` fields | Use constructor injection |
| Mapper writing to `final` fields of domain objects | Create objects via constructor, builder, or factory |
| Tests modifying `final` fields to force state | Create fixtures via constructor/factory or inject fake dependencies |
| Updating configuration after an object is created | Create a new immutable config instance and swap the reference in the managing component |
| Framework needing to reconstruct objects from data | Use official serialization/deserialization APIs and a JDK-compatible framework version |

### Constructor injection

Instead of letting a framework create an object and then mutate fields:

~~~java
final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }
}
~~~

The framework should invoke the constructor with the required dependencies. Fields remain `final`, and state is complete as soon as the object is created.

### Creating a new immutable configuration

If configuration needs to change over time, do not mutate a `final` field of an existing object. Create a new value instead:

~~~java
record AppConfig(String endpoint, Duration timeout) {}

final class ConfigHolder {
    private volatile AppConfig current;

    ConfigHolder(AppConfig initial) {
        this.current = initial;
    }

    AppConfig current() {
        return current;
    }

    void reload(AppConfig next) {
        current = Objects.requireNonNull(next);
    }
}
~~~

Here the `AppConfig` object remains immutable; the holder swaps the reference to the new configuration. This is a different design from mutating a `final` field inside an existing object.

## 10. Common misconceptions

- **"Having `setAccessible(true)` means I can modify `final`."** Incorrect. Deep reflection access and `final`-field mutation permission are two separate conditions; JDK 26 adds the mutation-permission mechanism.
- **"Adding `--add-opens` eliminates the warning."** Incorrect. Opening a package permits deep access, but it does not grant permission to mutate `final` fields under JEP 500.
- **"JDK 26 already blocks `final` mutation completely."** Incorrect. By default, JDK 26 warns and still permits illegal operations; `deny` mode is what rejects them.
- **"Granting permission to a module opens all packages."** Incorrect. The package declaring the field must still be opened to the calling module.
- **"`ALL-UNNAMED` applies to only one library."** Incorrect. It grants permission to code in all unnamed modules, which typically includes the entire classpath.
- **"Every `final` field can be mutated if permission is granted."** Incorrect. `static final`, record `final` fields, and hidden-class `final` fields are outside the supported mutation scope.
- **"The warning is just log noise that can be ignored."** Unwise. It signals that a dependency relies on behavior that will be restricted in a future release.

## 11. Checklist for upgrading an application to JDK 26

- [ ] Run tests and representative business flows on JDK 26.
- [ ] Collect default warnings about `final`-field mutation.
- [ ] Use `--illegal-final-field-mutation=debug` to capture stack traces when needed.
- [ ] Use JFR and filter `jdk.FinalFieldMutation` events to inspect mutations in long-running flows.
- [ ] Identify the calling module and responsible library version.
- [ ] Upgrade, replace, or fix libraries so they do not mutate `final` fields.
- [ ] Do not treat `--add-opens` as a way to resolve the warnings.
- [ ] Use `--enable-final-field-mutation` only for modules that genuinely require it and have been evaluated.
- [ ] Run with `--illegal-final-field-mutation=deny` alongside approved exception permissions.
- [ ] Phase out transitional options before upgrading to a release with a stricter default.

## 12. Status and impact on applications

JEP 500 is implemented in JDK 26. This is a runtime behavior change for deep-reflective mutation of `final` fields, not a preview feature, and does not require `--enable-preview`.

The related options are JVM flags:

- `--illegal-final-field-mutation` controls how unpermitted mutations are handled during the transition period.
- `--enable-final-field-mutation` explicitly grants permission to calling modules in exceptional cases.
- `--add-opens` remains a separate mechanism for opening packages to deep reflection in the module system.

JDK 26 warns by default; a future release will switch the default to denying unpermitted mutations. Do not bind application code to these transitional flags as a long-term contract. Upgrade libraries and eliminate `final`-field mutation behavior before the next JDK upgrade.

## Conclusion

Starting in JDK 26, deep-reflective mutation of `final` instance fields is no longer silent: the JVM emits a warning the first time a module performs an illegal mutation. JEP 500 separates package-opening permissions for deep reflection from `final`-field mutation permission granted via `--enable-final-field-mutation`. Use `--illegal-final-field-mutation=debug` or JFR to locate libraries causing mutations, then prioritize upgrading or replacing those libraries. Testing with `deny` helps prepare for future releases when denying mutations becomes the default. Keeping `final` fields immutable from initialization is a safe design direction aligned with the goals of Java 26.

## References

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500)
- [Oracle JDK 26 Migration Guide – Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
- [Java SE 26 API – Mutation methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html)
- [Java 26 java Command – --enable-final-field-mutation and --illegal-final-field-mutation](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [JEP 500 – Quality Outreach Heads-up: JDK 26 warnings](https://inside.java/2026/05/15/quality-heads-up/)
- [Avoiding Final Field Mutation – Inside Java](https://inside.java/2026/04/27/avoiding-final-field-mutation/)
