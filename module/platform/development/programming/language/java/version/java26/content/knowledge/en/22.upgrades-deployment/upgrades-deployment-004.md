# Auditing Deep Reflection and Dependencies on Final Field Mutation

Java uses `final` to express immutable state after an object is constructed. Nevertheless, some libraries have historically used deep reflection to overwrite the values of `final` instance fields after construction, typically for dependency injection, mapping, serialization, ORM, or test fixtures. This practice undermines the JVM's immutability assumptions and can make optimizations based on `final` less reliable.

**JEP 500 — Prepare to Make Final Mean Final** begins emitting warnings for this behavior in JDK 26. JDK 27 retains warning mode by default; a future JDK will deny unauthorized mutations by default. Therefore, upgrading applications to JDK 26/27 requires auditing source code, dependencies, and runtime behavior, then fixing or replacing libraries that still rely on final-field mutation.

## 1. Scope of JEP 500 changes

Deep reflection refers to using the Reflection API to access members not publicly exported or opened in the ordinary way, such as obtaining a private field via `getDeclaredField()` and calling `setAccessible(true)` or `trySetAccessible()`.

Several methods can write values into a `final` instance field after the object has been constructed:

- `Field.set(Object, Object)` and the primitive overloads `setBoolean`, `setByte`, `setChar`, `setInt`, `setLong`, `setFloat`, and `setDouble`.
- `MethodHandles.Lookup.unreflectSetter(Field)` to create a MethodHandle with write access to the reflected field.

Example behavior to audit:

```java
Field field = Config.class.getDeclaredField("region");
field.setAccessible(true);
field.set(config, "ap-southeast-1"); // Mutating a final field after construction
```

`setAccessible(true)` or `trySetAccessible()` by itself is not the mutation operation. The warning occurs when code actually writes to the final field via a mutation method. For MethodHandles, the relevant operation is `unreflectSetter` on a `Field`.

JEP 500 focuses on deep-reflection mutation of **ordinary final instance fields**. The following cases do not belong to fields mutable through these mutation methods:

| Field | Mutable via deep reflection? | Reason |
| --- | --- | --- |
| `private final` instance field of an ordinary class | Conditionally | Requires package access and mutation capability |
| `static final` field | No | Not an eligible mutable final instance field |
| Final field of a record | No | Immutability of record components is protected |
| Final field of a hidden class | No | Hidden class final fields do not permit this mutation |
| Final field assigned in constructor | Yes | Normal Java initialization, not deep-reflection mutation |

This change does not prohibit the Reflection API in general. Reading private fields, invoking private methods, or writing to non-final fields remain governed by standard access/module rules. Distinguish access errors caused by module encapsulation from errors caused by final-field mutation.

## 2. How do JDK 26 and JDK 27 handle this?

When code performs an unauthorized final-field mutation, JDK 26/27 by default allows the operation to proceed while emitting a warning. The first warning is issued at most once per module performing the mutation; if the entire application sits on the classpath, those libraries usually belong to the unnamed module, so you may see only one warning even if multiple mutation sites exist.

| Mode | Behavior | When to use? |
| --- | --- | --- |
| `allow` | Allows mutation without warnings | Only as a short-term measure during investigation |
| `warn` | Allows mutation and warns on first occurrence per module | Default in JDK 26/27 |
| `debug` | Allows mutation, prints warning and stack trace per occurrence | Investigating call sites in test/staging |
| `deny` | Rejects unauthorized mutation; `Field.set` throws `IllegalAccessException` | CI and staging to verify readiness for the future |

`deny` will become the default in a future JDK. The `--illegal-final-field-mutation` option is also a transitional tool slated for removal in a future release; do not design long-term operations around `allow` or `warn`.

JDK 27 continues to emit warnings under JEP 500. Do not assume upgrading from 26 to 27 automatically resolves legacy dependencies; continue auditing and testing with `deny`.

## 3. Two independent conditions: package openness and mutation capability

For deep reflection to write to an ordinary final instance field, it must satisfy Reflection API access checks and hold final-field mutation capability for the calling module.

- **Package openness/access:** the package declaring the field must be open to the module performing deep reflection, or satisfy appropriate public access conditions.
- **Mutation capability:** the calling code's module must be granted permission via `--enable-final-field-mutation`.

`--add-opens` only grants deep access to a package. It does **not** grant capability to mutate final fields and does not suppress JEP 500 warnings by itself. Conversely, `--enable-final-field-mutation` does not open closed packages on its own.

For example, if module `legacy.mapper` needs to mutate a field in package `com.example.model` of module `app.model`:

```bash
java \
  --enable-final-field-mutation=legacy.mapper \
  --add-opens=app.model/com.example.model=legacy.mapper \
  -m app.main/com.example.Main
```

If the calling code resides on the classpath (unnamed module), the capability option can specify `ALL-UNNAMED`; the package must still be opened to unnamed modules:

```bash
java \
  --enable-final-field-mutation=ALL-UNNAMED \
  --add-opens=app.model/com.example.model=ALL-UNNAMED \
  -jar application.jar
```

Use these examples strictly as controlled exceptions when a dependency cannot yet be replaced. Do not globally add `--enable-final-field-mutation=ALL-UNNAMED` or `--add-opens` solely to silence warnings without identifying the specific libraries and packages involved.

## 4. Starting the audit from the JDK 26 runtime

Before modifying dependencies, run the application on JDK 26 with the default `warn` configuration. Use a representative workload rather than just a startup smoke test:

```bash
java -jar application.jar
```

Read all of standard error and save the warnings. A warning contains key details:

- The mutated field name and its declaring class.
- The class performing the mutation.
- The module of the calling code.
- The path to the JAR/module containing the calling code.

For instance, a warning might indicate `configValue` in `InternalService` was mutated by `BeanPropertyField` from `library-utils.jar`. Here, `library-utils` is the dependency to investigate, and `InternalService` is where the field is declared.

Do not conclude the system is clean simply because no warning appeared in a single run. `warn` prints at most one warning per module; mutating code paths might also trigger only under specific profiles, deserialization flows, tests, or special production data.

## 5. Using debug mode to pinpoint each call site

In development or staging environments, enable `debug` to obtain a stack trace for every mutation:

```bash
java --illegal-final-field-mutation=debug -jar application.jar
```

The stack trace identifies the call site inside the library or application code. Record at minimum:

| Information | Purpose |
| --- | --- |
| Declaring class and field | Identifies which object model is being mutated |
| Caller class/module | Identifies the library or module performing the mutation |
| JAR path/version | Maps the call site to a concrete dependency |
| Stack trace | Identifies the framework feature or code path triggering mutation |
| Test/profile/request | Reproduces and verifies the fix afterward |

Avoid leaving `debug` enabled continuously in high-load production without assessing log volume and observability overhead. Use it in controlled test runs, or use JFR to collect call stacks under a representative workload.

## 6. Auditing with JDK Flight Recorder

JFR includes the `jdk.FinalFieldMutation` event. This event records mutations of final instance fields via deep reflection or `Lookup.unreflectSetter(Field)`, including the declaring class, field name, and stack trace.

Launch the application with a recording:

```bash
java \
  -XX:StartFlightRecording:filename=final-field-audit.jfr,settings=default \
  -jar application.jar
```

Exercise the target business scenarios, then stop the application or dump the recording. Inspect events:

```bash
jfr print --events jdk.FinalFieldMutation final-field-audit.jfr
```

To summarize the recording:

```bash
jfr summary final-field-audit.jfr
```

JFR is useful when a single run involves multiple modules, many code paths, or per-module warnings lack sufficient granularity. Events carry stack traces so you can trace from the mutated field back to the calling library. Protect recording files like operational logs because stack traces can reveal package names, classes, and internal details.

JFR only records mutations covered by the event during execution. It does not replace source/dependency reviews and does not prove every code path ran. An audit must cover all relevant profiles and workloads.

## 7. Searching for traces in source code and dependencies

Static search helps find direct call sites in team-maintained code. For example, using `rg`:

```bash
rg -n "setAccessible|trySetAccessible|unreflectSetter" src test
rg -n "Field::set|\.setBoolean\(|\.setByte\(|\.setChar\(|\.setInt\(|\.setLong\(|\.setFloat\(|\.setDouble\(" src test
```

Results are only candidate sites. `setAccessible` may only be used to read a field or invoke a private method; trace through to see if a write occurs. Conversely, frameworks may wrap reflection inside helpers that string searches miss.

Inspect the dependency tree to identify libraries used at runtime:

```bash
# Maven
./mvnw dependency:tree

# Gradle
./gradlew dependencies --configuration runtimeClasspath
```

Correlate JFR/stack traces with the dependency tree, SBOM, and JAR versions to locate transitive dependencies. Do not check only direct dependencies: the mutating library may be pulled in transitively by a framework, ORM, serializer, or mocking tool.

## 8. Building an inventory table before fixing

Create an inventory entry for each confirmed mutation:

| Mutated field/class | Caller/module | Dependency/version | Triggering flow | Remediation | Status |
| --- | --- | --- | --- | --- | --- |
| `Config.region` | `BeanPropertyField` | `library-utils:1.x` | Bind config | Upgrade library or use constructor binding | Open |
| `Entity.id` | ORM enhancement | `orm-core:old` | Load entity | Upgrade ORM, use constructor/factory mapping | Open |
| `Fixture.value` | Test helper | `test-support:old` | Unit test | Use constructor or factory in tests | Open |

Categorize each case:

1. **Team-owned code:** fix directly and add regression tests.
2. **Dependency with an available fix:** upgrade to a version supporting the new JDK; check release notes and compatibility matrix.
3. **Unmaintained dependency:** replace with a supported library or a controlled fork containing the fix.
4. **Case requiring a temporary workaround:** isolate the module and package needing permission; document owner, justification, scope, and removal deadline.

Do not add runtime flags before the inventory pinpoints exactly which modules and fields actually require mutation.

## 9. Replacing final-field mutation with explicit initialization design

The sustainable solution is setting values during object creation rather than mutating after construction.

### Using constructor injection

Previously, frameworks might instantiate an object and then mutate final fields via reflection:

```java
final class ApiClientConfig {
    private final URI endpoint;
    private final Duration timeout;

    ApiClientConfig(URI endpoint, Duration timeout) {
        this.endpoint = endpoint;
        this.timeout = timeout;
    }
}
```

The container should invoke the constructor with resolved dependencies:

```java
ApiClientConfig config = new ApiClientConfig(endpoint, timeout);
```

For dependency injection frameworks, prefer constructor injection or framework-supported factory methods. Do not instantiate an empty object and assign final fields afterward.

### Using static factories or builders

When an object has many options:

```java
final class StorageConfig {
    private final Path directory;
    private final int maxEntries;

    private StorageConfig(Path directory, int maxEntries) {
        this.directory = directory;
        this.maxEntries = maxEntries;
    }

    static StorageConfig create(Path directory, int maxEntries) {
        if (maxEntries <= 0) {
            throw new IllegalArgumentException("maxEntries must be positive");
        }
        return new StorageConfig(directory, maxEntries);
    }
}
```

The factory validates inputs and constructs a complete object. If using a builder, the builder holds temporary mutable state; the final object still receives all final fields via its constructor.

### Using records for suitable data carriers

```java
record UserSettings(String locale, ZoneId zone, boolean enabled) {}
```

Records fit immutable data with well-defined components. Serializers or mappers should invoke the record's canonical constructor instead of writing directly to component fields.

### For serialization and object mapping

- Choose serializers supporting constructors/factories or creator annotations.
- Use intermediate DTOs and map them to immutable domain objects via constructors.
- For ORMs, prefer framework versions supporting constructor mapping or official materialization mechanisms.
- If a framework requires mutable entities, consider non-final fields/setters for state genuinely managed by the ORM; enforce invariants at domain boundaries.

Do not change all fields to non-final just to make warnings disappear. Choose an object model suited to the data lifecycle and validate invariants at valid initialization/update points.

## 10. Handling test frameworks and mocking

Some older test helpers or mocking libraries mutate final fields to put objects into arbitrary states. Replace them with:

- Constructor/factory fixtures creating objects in the desired test state.
- Builders or fixture factories with explicit APIs.
- Constructor dependency injection to substitute collaborators with fakes/mocks.
- Construction/static-method mocking if supported by modern frameworks and genuinely needed by the test.

Do not mutate final fields in tests simply to bypass fixture design. If a mocking library triggers warnings, upgrade its version first and re-run the entire test suite, including tests using agents/instrumentation.

## 11. Testing with deny before deployment

After addressing warnings, run the full test suite and staging workloads with:

```bash
java --illegal-final-field-mutation=deny -jar application.jar
```

In CI, maintain a dedicated job running integration tests with `deny`. If tests fail, the stack trace and module identify which dependency still needs fixing. `deny` only rejects mutations lacking granted capability; if the application enabled `--enable-final-field-mutation` for a specific module, mutations from that module remain permitted provided other access conditions are met.

Recommended test matrix:

| Runtime | Mode | Goal |
| --- | --- | --- |
| JDK 25 | Default | Baseline prior to JEP 500 warnings; do not use this result to claim compatibility |
| JDK 26 | `warn` or `debug` | Discover mutating modules, fields, and call sites |
| JDK 26 | `deny` | Catch code early that will fail once restrictions become default |
| JDK 27 | `warn` | Confirm warnings still do not appear after upgrading runtime |
| JDK 27 | `deny` | Verify forward compatibility with future policy |

Execute unit tests, integration tests, startup paths, config reloads, deserialization, ORM loads/saves, cache warm-ups, plugin loading, and production-only flows. A passing test suite that misses old code paths does not prove dependencies are clean.

## 12. Controlled workarounds when dependencies cannot yet be replaced

Oracle recommends against using `--illegal-final-field-mutation` and `--enable-final-field-mutation` in long-term operations. If a dependency cannot be updated/replaced immediately, `--enable-final-field-mutation` grants capability selectively to the modules requiring mutation.

Temporary example for a single module:

```bash
java \
  --enable-final-field-mutation=legacy.mapper \
  --add-opens=app.model/com.example.model=legacy.mapper \
  --illegal-final-field-mutation=deny \
  -m app.main/com.example.Main
```

In this configuration, `legacy.mapper` is granted capability; all other modules are still enforced under `deny`. Keep package opening scoped to the exact package and exact module. Document the dependency/version, exception rationale, owner, deadline, and replacement issue. When upgrading the library, remove both the capability and package opening if no other deep reflection need remains.

For classpath applications, `ALL-UNNAMED` covers all code in the unnamed module, giving broader scope than a single library. Use it only when the dependency cannot run in its own named module; consider modularizing the dependency to narrow permissions.

Do not use `--illegal-final-field-mutation=allow` to hide warnings in production. This mode suppresses audit signals and is recommended by Oracle only as a short-term stopgap while deciding remediation.

## 13. Applying the policy to Docker, services, and deployments

Validate `deny` in CI before applying it to production. Once all dependencies are resolved, place the option in the application launcher configuration so every instance enforces the same policy.

Docker exec-form example:

```dockerfile
ENTRYPOINT ["java", "--illegal-final-field-mutation=deny", "-jar", "/app/application.jar"]
```

systemd example:

```ini
[Service]
ExecStart=/usr/bin/java --illegal-final-field-mutation=deny -jar /opt/app/application.jar
```

This serves as a pre-check before the JDK switches its default to deny. When a future JDK removes `--illegal-final-field-mutation`, remove the flag from launchers; retain intentional capability configs only while an approved exception remains active.

Avoid setting `--enable-final-field-mutation=ALL-UNNAMED` in `JAVA_TOOL_OPTIONS` at the machine level or in shared container base images. That environment variable can affect child Java processes and other applications in the same environment, making exception scope hard to control.

## 14. Common misconceptions

| Misconception | Reality |
| --- | --- |
| `setAccessible(true)` is always banned | It still serves deep reflection; final-field mutation adds a separate policy |
| Adding `--add-opens` alone allows mutating final fields | Package openness does not grant final-field mutation capability |
| Enabling `--enable-final-field-mutation` opens all packages | Capability and package access are two separate requirements |
| JDK 27 already switched default to deny | JDK 27 still warns; deny is the planned default for a future JDK |
| No warning means no mutation | Default warnings fire at most once per module; the workload may not have hit the call site |
| Only application source code needs auditing | Frameworks and transitive dependencies are frequent mutation sources |
| `static final`, record, and hidden class fields can also be mutated like normal fields | These groups are not ordinary final instance fields mutable via deep reflection |
| `deny` blocks all reflection | `deny` only rejects unauthorized final-field mutation; other reflection follows access/module rules |
| JFR replaces all other audits | JFR records mutations captured by the event; source/dependency reviews and workload coverage remain necessary |

## 15. Upgrade checklist

- [ ] Ran the application on JDK 26 with default `warn` and saved all warnings.
- [ ] Ran `--illegal-final-field-mutation=debug` in test/staging to capture stack traces per mutation.
- [ ] Collected JFR `jdk.FinalFieldMutation` under representative workloads.
- [ ] Searched source for `setAccessible`, `trySetAccessible`, `Field.set*`, and `unreflectSetter`.
- [ ] Correlated callers with the dependency tree, JAR versions, and modules.
- [ ] Classified every finding: internal code, upgradable dependency, replaceable dependency, or temporary exception.
- [ ] Preferred constructors/factories/builders/record mapping over post-construction final mutation.
- [ ] Upgraded frameworks, ORMs, serializers, DI, and mocking libraries to supported versions.
- [ ] Ran unit/integration/production-like tests on JDK 26 with `deny`.
- [ ] Re-ran on JDK 27 with `deny` and verified all deployment profiles.
- [ ] Applied `--enable-final-field-mutation` only to truly irreplaceable modules, with minimal package openings.
- [ ] Recorded owners, rationales, dependency versions, and deadlines for every exception.
- [ ] Removed unneeded flags and package openings after upgrading dependencies.

## Key takeaways

- JEP 500 emits warnings starting in JDK 26 when deep reflection mutates ordinary final instance fields; JDK 27 continues warning.
- A future JDK will deny unauthorized mutations by default.
- Mutation methods to audit are `Field.set*` and `MethodHandles.Lookup.unreflectSetter(Field)`.
- `warn` emits at most one warning per module; `debug` prints stack traces for every occurrence; `deny` throws `IllegalAccessException` for unauthorized mutations.
- `--add-opens` opens packages; `--enable-final-field-mutation` grants capability. Neither replaces the other.
- Use warnings, `debug`, and JFR to locate mutating libraries; combine with dependency trees and source search.
- Prioritize upgrading/replacing dependencies or switching to constructors/factories/builders/record mapping.
- Run tests with `--illegal-final-field-mutation=deny` on JDK 26/27 before upgrading production runtimes.
- Keep temporary capabilities restricted to specific modules when dependencies cannot be replaced; avoid `ALL-UNNAMED` if module isolation is possible.
- Never treat `--illegal-final-field-mutation=allow` as a long-term deployment solution.

## References

- [Preparing for Final Field Mutation Restrictions — Oracle JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html) — warnings, modes, JFR, and migration workflow.
- [Mutation Methods, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html) — methods capable of writing ordinary final instance fields and capability requirements.
- [The `java` Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — `--enable-final-field-mutation` and `--illegal-final-field-mutation`.
- [Significant Changes in JDK 26 Release](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html) — JEP 500 in JDK 26.
- [Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — continued warnings in JDK 27.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — official JDK 27 release details.
- [Avoiding Final Field Mutation — Inside.java](https://inside.java/2026/04/27/avoiding-final-field-mutation/) — design alternatives to mutation.
- [Quality Outreach Heads-up: JDK 26 Warnings About Final Field Mutation — Inside.java](https://inside.java/2026/05/15/quality-heads-up/) — guidance for library and application maintainers.
- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500) — goals and roadmap for strengthening final-field immutability.
