# Distinguishing Current Warnings from Planned Restrictions in Future Releases

Starting in JDK 26, using deep reflection to write to a `final` field is no longer silent: the JVM emits a warning when code performs this operation. In JDK 26 and JDK 27, the default mode still permits the write while warning so developers can find and fix dependencies. A future JDK release is expected to deny unpermitted writes by default, throwing `IllegalAccessException`.

This is the roadmap described in **JEP 500 — Prepare to Make Final Mean Final**. The goal is to restore the trustworthy meaning of `final`: once an object is initialized, other code cannot silently modify its `final` fields via reflection. This supports correctness, safety, and JVM optimizations based on the assumption that `final` values do not change.

This lesson belongs to module **JAVA_VERSION_JAVA26**. Its content focuses on identifying current warnings, distinguishing them from reflection access errors, testing `deny` behavior to prepare for future JDK releases, and addressing libraries still writing to `final` fields. Do not predict a specific version number for when default `deny` will take effect if release documentation has not confirmed it.

## 1. Roadmap from JDK 25 to future JDK releases

| Version | Behavior regarding `final`-field mutation |
|---|---|
| JDK 25 and earlier | Deep reflection can write to certain `final` instance fields if access conditions are bypassed; operations typically happen without dedicated warnings |
| JDK 26 | Defaults to `--illegal-final-field-mutation=warn`: writes are still allowed, but a warning is emitted at most once per module performing mutation |
| JDK 27 | Continues warning along the same JEP 500 roadmap; control and permission options remain available |
| Future JDK | Expected to deny unpermitted `final`-field mutations by default; write operations rejected with `IllegalAccessException` |

The key point is that JDK 26 does not alter `final` declaration syntax and does not prohibit all reflection operations. Warnings target writing to `final` fields after an object has been initialized using deep reflection mechanisms. Reading `final` fields remains supported when access rights are valid.

JDK 27 continues emitting warnings so libraries have additional time to migrate. Therefore, do not treat running error-free on JDK 26 or JDK 27 as proof that an application is already compatible with future restrictions. Proactively run your test suite in `deny` mode.

## 2. What is deep-reflection mutation of a `final` field?

Deep reflection lets code access non-public members, crossing normal access boundaries when module conditions permit. A familiar example is:

    Field field = SomeClass.class.getDeclaredField("value");
    field.setAccessible(true);
    field.set(target, replacement);

If `value` is a `final` instance field belonging to an ordinary class, `Field.setAccessible(true)` succeeding no longer means `Field.set(...)` is necessarily permitted. Starting in JDK 26, `final`-field mutation permission must also exist for the module of the code performing the write.

Relevant mutation methods include:

- `java.lang.reflect.Field.set(...)` and methods `setBoolean`, `setByte`, `setChar`, `setShort`, `setInt`, `setLong`, `setFloat`, and `setDouble`.
- `MethodHandles.Lookup.unreflectSetter(Field)` when creating a `MethodHandle` with write access to a reflected `final` field.

JDK 26/27 warnings identify the modified field, the class declaring the field, and the module of the code performing the operation. In practice, mutation sources typically come from serialization libraries, dependency injection, ORMs, mappers, test frameworks, or mocking frameworks.

## 3. Which `final` fields can be written?

The JDK does not allow deep reflection to write every `final` field. Distinguish fields that can be granted mutation permission from fields that cannot be modified via Reflection API mutation methods.

| Field kind | Write permission via `Field.set` after enabling deep reflection |
|---|---|
| `final` instance field in an ordinary class | May be permitted if full access conditions are met and `final`-field mutation is enabled for the caller |
| `static final` field | Writing not permitted |
| `final` field declared in a record | Writing not permitted |
| `final` field declared in a hidden class | Writing not permitted |
| `final` instance field whose package is not open to the caller | Cannot be written; cannot pass the deep reflection condition in the first place |

Restrictions on `static final`, records, and hidden classes are not bypassed by `--enable-final-field-mutation`. This option does not turn an inherently non-modifiable field into a writable one.

Changing a `final` instance field after the object has been published to other code can also produce unpredictable behavior. Other threads or JIT-optimized code may continue observing the old value. Therefore, do not use reflective mutation as a mechanism for updating object state in applications.

## 4. Two separate conditions: opening packages and enabling mutation permission

One of the most common misunderstandings is thinking `--add-opens` allows writing `final` fields. In fact, there are two independent control layers:

1. **Deep reflection permission:** the caller must be able to access members of the declaring class. This may require `opens` in the module descriptor or `--add-opens` at runtime.
2. **Final-field mutation permission:** the module containing the code performing the write must be enabled via `--enable-final-field-mutation`, or the write will be handled according to `--illegal-final-field-mutation`.

For example, a package of module `model.module` is opened to the module performing reflection, `injector.module`:

    module model.module {
        opens com.example.model to injector.module;
    }

Then the JVM needs to enable mutation permission for the writing module:

    java --enable-final-field-mutation=injector.module \
         --module-path mods \
         -m injector.module/com.example.injector.Main

If you do not want to edit `module-info.java`, you can open the package at launch time:

    java --add-opens=model.module/com.example.model=injector.module \
         --enable-final-field-mutation=injector.module \
         --module-path mods \
         -m injector.module/com.example.injector.Main

`--add-opens` resolves reflection access to the package. `--enable-final-field-mutation` resolves `final`-field write permission for code in module `injector.module`. One option does not replace the other.

For code running on the classpath, the application code's module is the unnamed module. You can enable permission for all classpath code with:

    java --enable-final-field-mutation=ALL-UNNAMED -cp app.jar com.example.Main

For packages belonging to a named module, that package still needs to be open to the caller per module rules. Enabling `ALL-UNNAMED` does not automatically open all packages of named modules.

## 5. Reproducing the warning on JDK 26

The following example creates a class with a `final` instance field and uses reflection to write to that field. This is probe code to observe warnings; it is not an application design pattern.

    import java.lang.reflect.Field;

    final class RuntimeSettings {
        private final String endpoint;

        RuntimeSettings(String endpoint) {
            this.endpoint = endpoint;
        }

        String endpoint() {
            return endpoint;
        }
    }

    public class FinalFieldMutationProbe {
        public static void main(String[] args) throws Exception {
            RuntimeSettings settings =
                    new RuntimeSettings("https://api.example.test");

            Field field =
                    RuntimeSettings.class.getDeclaredField("endpoint");

            field.setAccessible(true);
            field.set(settings, "https://other.example.test");

            System.out.println("Probe completed");
        }
    }

Compile with JDK 26:

    javac -d out src/FinalFieldMutationProbe.java

Run with JDK 26 in default mode:

    java -cp out FinalFieldMutationProbe

The JVM will emit a warning that the `final` field `endpoint` was mutated reflectively. In the default `warn` mode, the write is still allowed to execute if other access and mutation conditions are valid. The warning is emitted at most once per module performing mutation.

Do not use the value printed by a getter as evidence of application behavior. Mutating a `final` field after initialization can lead to differences between the value observed via reflection and the value read by compiled/JIT-optimized code. The probe's sole purpose is to detect code paths performing writes.

## 6. Four modes of `--illegal-final-field-mutation`

JDK 26 provides the `--illegal-final-field-mutation` option to control how the JVM handles unpermitted writes:

| Value | Behavior |
|---|---|
| `allow` | Allows unpermitted writes, emits no warning |
| `warn` | Allows writes and emits a warning at most once per module; default since JDK 26 |
| `debug` | Allows writes, emits a warning with stack trace for every mutation |
| `deny` | Rejects unpermitted writes; `Field.set` throws `IllegalAccessException` |

Run the probe in `debug` mode:

    java --illegal-final-field-mutation=debug -cp out FinalFieldMutationProbe

This mode is useful when you need the stack trace of every mutation, especially if multiple libraries perform the operation.

Run the probe in `deny` mode:

    java --illegal-final-field-mutation=deny -cp out FinalFieldMutationProbe

If the module performing the mutation has not been enabled, the write will fail with `IllegalAccessException`. This is a vital test to catch failures before the JDK switches to default `deny`.

The `--illegal-final-field-mutation` option is a transitional tool and is marked in JDK documentation for removal in a future release. Do not build long-term production configurations on `allow` or `warn`; use them to investigate and migrate code.

## 7. When should `--enable-final-field-mutation` be used?

`--enable-final-field-mutation` permits specified modules to perform `final`-field mutation when other reflection conditions are already satisfied.

With named modules:

    java --enable-final-field-mutation=legacy.mapper,legacy.orm \
         --module-path mods \
         -m application.module/com.example.Main

With the classpath:

    java --enable-final-field-mutation=ALL-UNNAMED \
         -cp app.jar com.example.Main

This option should only be used when a library genuinely needs to write `final` fields and currently cannot be removed, replaced, or upgraded. Grant permission to the exact needed named module instead of enabling it for the entire classpath.

Selective permission can be combined with `deny` mode so all remaining modules are strictly checked:

    java --illegal-final-field-mutation=deny \
         --enable-final-field-mutation=legacy.mapper \
         --module-path mods \
         -m application.module/com.example.Main

In this example, module `legacy.mapper` is allowed to perform its required mutation. Other modules without this permission will be denied if they attempt to write `final` fields.

Enabling permission does not make mutation safe or recommended. It is merely a controlled exception to keep an application running during migration. Nor does this permission allow mutating `static final` fields, record fields, or hidden-class fields.

## 8. Distinguishing common errors

| Symptom | Cause | Resolution |
|---|---|---|
| `WARNING: Final field ... has been mutated reflectively` | Mutation was permitted in `warn` mode, but the caller lacks `final`-field mutation permission | Locate the library and call site; run `debug` or JFR |
| `InaccessibleObjectException` when calling `setAccessible(true)` | Package is not open to the caller module or deep-reflection access conditions are not met | Check `opens`, `--add-opens`, and the module containing the declaring class |
| `IllegalAccessException` when calling `Field.set(...)` | `deny` mode, caller lacks mutation permission, or the field is non-modifiable | Check `--enable-final-field-mutation` and the field kind |
| `IllegalArgumentException` when calling `Field.set(...)` | Receiver object is the wrong type or value is incompatible with the field type | Check the receiver and value type |
| `setAccessible(true)` succeeds but `Field.set(...)` fails | Reflection access permission and `final`-field mutation permission are two separate conditions | Enable mutation permission selectively if genuinely needed; do not merely add `--add-opens` |

In particular, `InaccessibleObjectException` and `IllegalAccessException` do not share the same meaning. The first typically occurs when reflection access cannot yet be opened. The second can occur at the `final`-field write step when the caller lacks mutation permission or the field belongs to an unmodifiable category.

## 9. Finding mutating libraries with stack traces and JFR

Warnings usually appear at application runtime rather than at compile time. A library might perform mutation during object initialization, data deserialization, dependency injection, or running tests. Therefore, both the real application and the integration test suite need checking.

### Using `debug` mode

Run the full application or test suite with:

    java --illegal-final-field-mutation=debug -jar application.jar

Every mutation emits a warning and stack trace. Find the first frame belonging to a library or your project's code to pinpoint what needs upgrading or changing.

### Using Java Flight Recorder

JFR includes the **`jdk.FinalFieldMutation`** event recording `final` instance fields changed via deep reflection or a setter `MethodHandle` created from a reflected field. The event contains the declaring class, field name, thread, and stack trace.

Start recording:

    java -XX:StartFlightRecording:filename=final-field-mutation.jfr,dumponexit=true \
         -cp out FinalFieldMutationProbe

After the program exits, inspect the events:

    jfr print --events jdk.FinalFieldMutation final-field-mutation.jfr

Recording can be enabled for a longer integration test session to catch libraries that mutate only in infrequent business flows. No application logic changes are needed just to collect events.

When reviewing results, record at least:

- Name of the module performing the mutation.
- Class and name of the modified `final` field.
- Library and version containing the call site.
- Business feature triggering the mutation.
- Replacement library version or code-fix option.

## 10. Migrating libraries still writing `final` fields

Prioritize resolution in the following order:

1. **Upgrade the library:** check whether a newer version eliminates reflective `final`-field mutation or already supports JDK 26 or later.
2. **Use constructors or factories:** pass values when creating the object instead of creating the object and then writing `final` fields.
3. **Fix the data model:** if a value genuinely must change during the object's lifetime, design that field as mutable with appropriate synchronization rather than declaring it `final` and mutating via reflection.
4. **Use supported serialization APIs:** verify whether the library's object-restoration mechanism is compatible with current `final`-field integrity rules.
5. **Replace legacy frameworks:** if a framework is unmaintained and has no support plans, consider replacing it.
6. **Scoped temporary permission:** only when immediate migration is not possible, enable `--enable-final-field-mutation` for the exact required module and schedule removing that permission.

Libraries that typically need reviewing include JSON/XML mappers, ORMs, dependency injection, serializers, mocking frameworks, proxy generators, and testing libraries. Do not assume a library is obsolete simply because it emits a warning; check the current version and JDK 26/27 support documentation before deciding.

Avoid solving the issue by switching to `sun.misc.Unsafe`, JNI, or other internal mechanisms to write `final` fields. Those approaches bypass the integrity goal, create implementation dependencies, and can introduce other compatibility or security risks.

## 11. Pre-JDK-upgrade testing workflow

1. Run the application and full test suite on JDK 26 in default mode to collect warnings.
2. Re-run with `--illegal-final-field-mutation=debug` to capture the stack trace of each mutation.
3. Use JFR event `jdk.FinalFieldMutation` if mutations must be detected in long or hard-to-reproduce business flows.
4. Upgrade or replace libraries performing mutation.
5. Re-run with `--illegal-final-field-mutation=deny` to find any unhandled mutations.
6. If an essential library cannot yet be migrated, enable permission for the exact module using `--enable-final-field-mutation`, keeping `deny` mode for all remaining modules.
7. Run integration and deployment tests using the exact JDK, module path, classpath, and JVM arguments of production.
8. Record every enabled exception, decision owner, and removal plan.

Do not test only unit tests. Frameworks may mutate `final` fields only during a deserialization, proxy, or injection flow exercised by integration tests. Real paths must be executed and JFR recordings checked before concluding no mutations remain.

## 12. Misconceptions to avoid

- **A warning means the write was blocked:** false. In the default `warn` mode of JDK 26/27, the write is still permitted if other conditions are met.
- **`--add-opens` allows writing `final` fields:** false. It only resolves deep reflection access; the caller still needs `final`-field mutation enabled.
- **`--enable-final-field-mutation` allows writing any `final` field:** false. `static final`, record fields, and hidden-class fields still cannot be modified with these mutation methods.
- **No warning means no mutation:** not necessarily. The module may already have permission granted, the application might not hit the relevant code path, or the recording may not cover that execution flow.
- **`--illegal-final-field-mutation=allow` can be used long-term:** unwise. This is a transitional mode and the option is expected to be removed.
- **`final` is only a compiler convention:** incorrect. `final` semantics relate to correctness, object-publication safety, and JVM optimizations.
- **Switching to `Unsafe` is a sustainable fix:** no. It creates an even lower-level access path and does not solve the design root cause.

## 13. Pre-release checklist

1. Have you run on JDK 26 or JDK 27 to observe warnings?
2. Have you identified the mutating module, library, and call site?
3. Have you checked `Field.set` and `Lookup.unreflectSetter` in your code or dependencies?
4. Have you distinguished `opens` permission from `--enable-final-field-mutation` permission?
5. Have you checked `final` fields belonging to records, hidden classes, or `static`?
6. Have you tested the entire test suite with `--illegal-final-field-mutation=deny`?
7. Do all remaining exceptions have module-scoped permission and an owner?
8. Have `allow`/`warn` options been removed from long-term configurations wherever possible?
9. Have you re-tested on the exact production runtime and deployment configuration?

JDK 26 and JDK 27 are in a warning phase preparing for stronger restrictions in the future. The reliable preparation path is finding libraries writing `final` fields, fixing or upgrading them, and then running tests in `deny` mode. Retain selective mutation permission only for dependencies that genuinely cannot yet be migrated.

## Official documentation

- [JEP 500 — Prepare to Make Final Mean Final](https://openjdk.org/jeps/500): goals, warning roadmap, and `final`-field mutation restrictions.
- [Oracle — Preparing for final Field Mutation Restrictions (JDK 26)](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html): default warning, four handling modes, per-module permissions, stack traces, and JFR.
- [Java SE 26 API — Field](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html): access conditions and non-modifiable `final` fields.
- [JDK 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): syntax of `--enable-final-field-mutation` and `--illegal-final-field-mutation`.
- [Oracle — Significant Changes in JDK 26 Release](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): confirmation that JDK 26 emits deep-reflection mutation warnings.
- [Oracle — Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirmation that the warning roadmap continues in JDK 27.
- [Java SE 26 JLS — Subsequent Modification of final Fields](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): `final`-field semantics and limits of post-initialization modification.
- [Oracle — Flight Recorder API Programmer's Guide](https://docs.oracle.com/en/java/javase/26/jfapi/flight-recorder-api-programmers-guide.pdf): how to create recordings and read events with JFR tools.

As of 27-11-2026, both JDK 26 and JDK 27 warn under the JEP 500 roadmap. Official documentation describes default `deny` as a change for a future JDK release, without fixing a specific release number in this article.
