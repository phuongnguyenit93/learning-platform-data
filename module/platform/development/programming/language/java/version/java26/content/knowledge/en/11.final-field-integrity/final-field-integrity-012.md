# Planning Library Upgrades and Narrowing Required Integration Permissions

## Objectives

After this lesson, you can:

- Inventory libraries and application components that may mutate `final` instance fields via deep reflection.
- Use warnings, `debug` mode, and JFR to identify the exact calling module, field, and execution path.
- Evaluate library versions, replace or upgrade dependencies still relying on `final`-field mutation.
- Build a testing roadmap using `--illegal-final-field-mutation=deny`.
- Narrow `--enable-final-field-mutation` to the exact named module requiring an exception.
- Distinguish `final`-field mutation permission from package-opening permission via `--add-opens`.
- Manage transitional exceptions, test for regressions, and remove permissions once libraries are fixed.

## 1. Why is a migration plan needed?

JEP 500, **Prepare to Make Final Mean Final**, begins changing Java behavior starting in JDK 26. Deep reflection could previously be used to mutate `final` instance fields after an object was initialized. JDK 26 emits a warning when a calling module performs a mutation without explicit permission. The current default is `warn`; a future release is expected to deny unpermitted mutations.

The impact is not limited to code written by the application team. Many frameworks and libraries may construct objects by allocating first and populating fields afterward, or use reflection to restore state. Categories commonly needing review include:

- JSON/XML serializers and deserializers.
- ORMs, data mappers, and object mappers.
- Dependency injection, proxy, and object-creation frameworks.
- Testing libraries, mocks, fixtures, and instrumentation tools.
- Session, cache, or object-graph restoration frameworks.
- Internal code calling `Field.set()` or `MethodHandles.Lookup.unreflectSetter()`.

The migration goal is to eliminate unnecessary dependencies on `final`-field mutation, and then keep only the narrowest-scoped exceptions if a legacy component cannot yet be replaced.

## 2. Properly understanding the two permissions to separate

When deep reflection intends to mutate a `final` instance field, two independent conditions must be checked:

1. **Is the package open to the calling module?** Deep reflection into another module's package requires that package to be opened with `opens` or `--add-opens`, per module system rules.
2. **Is the calling module permitted to mutate `final` fields?** JDK 26 uses `--enable-final-field-mutation` to grant this permission.

For example, a library in module `legacy.mapper` needs to write a `private final` field in package `com.example.model` inside module `domain.model`:

~~~bash
java \
  --add-opens=domain.model/com.example.model=legacy.mapper \
  --enable-final-field-mutation=legacy.mapper \
  -m app.main/com.example.Main
~~~

In this example:

- `--add-opens` opens the exact target package to the calling module.
- `--enable-final-field-mutation` grants mutation permission to the calling module `legacy.mapper`.
- The module declaring the field and the module performing the mutation play different roles; permission is granted to the **caller module**, not the module owning the field.

If the package is not open, reflection may fail with an access error such as `InaccessibleObjectException` before reaching the mutation step. If the package is open but the calling module lacks permission, JDK 26 emits a warning in default mode; `deny` mode rejects the mutation.

Do not use `--add-opens` as a way to resolve JEP 500 warnings. Opening a package does not grant permission to mutate `final` fields. Conversely, granting mutation permission does not automatically open packages and does not bypass strong encapsulation.

## 3. Phase 1: inventory and locate where mutations occur

Start by recording the entire actual environment:

- JDK vendor, version, and build used in production, staging, and CI.
- List of direct and transitive dependencies, exact versions, module names, and actual loaded JARs.
- Frameworks/plugins performing serialization, mapping, injection, proxying, or instrumentation.
- JVM options, module path/classpath, existing `opens`, and configured `final`-field mutation permissions.
- Key object-creation execution paths: startup, requests, batch jobs, import/export, cache restore, tests, and shutdown.

You can preliminarily search source code and internal code for notable calls:

~~~java
setAccessible(true)
trySetAccessible()
Field.set(...)
Field.setInt(...)
Lookup.unreflectSetter(...)
~~~

Static searching is only an orientation step. Frameworks may hide operations inside compiled dependencies, so finding none of those strings in source code does not prove an application is safe.

After static inventory, run the application on JDK 26 with the default or specify explicitly:

~~~bash
java --illegal-final-field-mutation=warn -jar app.jar
~~~

Collect warnings across representative business flows. JDK 26 emits at most one warning per calling module in `warn` mode, so one warning does not mean only one field or one call site is affected.

### Using `debug` to obtain stack traces

When you need to identify specific call sites, run:

~~~bash
java --illegal-final-field-mutation=debug -jar app.jar
~~~

`debug` mode allows mutations to proceed while emitting a warning and stack trace for every mutation. From the stack trace, determine:

- The module and class performing the mutation.
- The class declaring the field and the field name.
- The JAR or dependency containing the caller.
- The library version.
- The execution path and data causing the library to perform the operation.

Do not save only the warning text. Also save the dependency tree, classloader/module context, and runtime configuration so it can be reproduced.

### Using JFR to inspect long-running flows

Java Flight Recorder has the `jdk.FinalFieldMutation` event to observe `final`-field mutations via deep reflection and setter `MethodHandle`s created with `unreflectSetter(Field)`. You can enable recording at startup:

~~~bash
java -XX:StartFlightRecording:filename=final-field-audit.jfr \
     -jar app.jar
~~~

After exercising the flows to inspect, filter the events:

~~~bash
jfr print --events jdk.FinalFieldMutation final-field-audit.jfr
~~~

Use JFR to supplement evidence when default warnings are capped at once per module or when the operation only occurs in an infrequent path. Run sufficient business scenarios, because a short recording cannot prove all code paths were checked.

## 4. Phase 2: classify severity and ownership

After identifying call sites, categorize by resolution approach:

| Category | Example | Resolution approach |
|---|---|---|
| Team-owned code | Internal reflection helpers, custom mappers | Fix the design and eliminate mutation |
| Dependency with newer version | Serializer/framework already supporting constructors or factories | Upgrade and test |
| Unmaintained dependency | Legacy library with no fix | Replace or isolate |
| Dependency not immediately replaceable | Legacy system relying on mutation in a critical path | Create a narrowly scoped exception with an owner and resolution deadline |
| Unused mutation | Warning from old test/tool or dead code path | Remove dependency/call site and verify with tests |

Record at least the following fields for each finding:

- Calling module and module containing the declaring class.
- Class, field, and call stack.
- Dependency/JAR and version.
- Reproduction scenario.
- Criticality of the execution path.
- Replacement library version or upstream issue.
- Responsible owner, remediation status, and target date to remove the exception.

Do not grant permission to the whole application just because one library causes a warning. Pinpoint the exact module performing the mutation and evaluate whether that library can be upgraded, replaced, or isolated.

## 5. Phase 3: upgrade or replace libraries

Prioritize resolution in this order:

1. **Upgrade to a version supporting JDK 26 without mutating `final` fields.** Read library release notes, migration guides, and issues; do not infer solely from a higher version number.
2. **Switch to constructor/factory APIs.** Serializers or mappers should construct objects with complete state via constructors, record canonical constructors, or supported factories.
3. **Replace unmaintained dependencies.** Choose libraries that still support the target JDK, maintain security update policies, and do not require `final`-field mutation.
4. **Isolate legacy components.** If immediate replacement is not possible, place it behind a separate adapter/module so permission scope and data paths are controlled.
5. **Remove old permission configurations after updating.** Do not leave `--enable-final-field-mutation` in place merely because it was added during an earlier fix.

When upgrading dependencies, also check transitive dependencies. Upgrading a top-level library while still pulling in an older version performing mutation may fail to resolve the warning.

Do not use a lower-level mechanism such as `sun.misc.Unsafe` to bypass the policy. That preserves the integrity problem and can create hard-to-maintain internal dependencies. `VarHandle` is not an alternative API for writing to `final` fields either; `final` field handles only support appropriate read operations.

## 6. Phase 4: narrow `final`-field mutation permissions

If after upgrading there remains a dependency that must mutate `final` instance fields during a transition period, grant permission to the specific calling module.

### Module path case

Example where only module `legacy.mapper` requires permission:

~~~bash
java \
  --enable-final-field-mutation=legacy.mapper \
  --illegal-final-field-mutation=deny \
  -m app.main/com.example.Main
~~~

If the target package is not open, `opens` must be configured separately. Do not add all application modules to the list just to avoid a warning.

### Classpath case

Classes on the classpath belong to the unnamed module. The option:

~~~bash
java --enable-final-field-mutation=ALL-UNNAMED -jar app.jar
~~~

grants permission to all code in unnamed modules, typically covering all code on the classpath. This is a broad exception; it cannot distinguish one legacy JAR from application code or other dependencies.

If only one library on the classpath needs permission, there is no way to use `ALL-UNNAMED` to restrict it to that JAR alone. Consider:

- Moving the component to a named module if the library ecosystem supports it and packaging allows.
- Isolating the legacy component into a separate process/service with an explicit data-exchange protocol.
- Replacing the library with an implementation that does not need to mutate `final` fields.
- Using `ALL-UNNAMED` only temporarily after accepting the blast radius and establishing a removal plan.

### Granting permission only to modules in the boot layer

The module list of `--enable-final-field-mutation` applies to modules loaded in the boot layer. When planning, verify the actual module name and where it is loaded. Do not assume modules created dynamically in another layer will be granted permission by the same list.

Mutation permission is a configuration controlled by the application operator. Libraries should not request or enable this permission for themselves. Keep permission decisions in launchers, service definitions, or deployment configurations managed by the application owner.

## 7. Combining `deny` with an allowlist during transition

`deny` mode is very useful for verifying that all unpermitted mutations have been eliminated:

~~~bash
java --illegal-final-field-mutation=deny -jar app.jar
~~~

On the first test run, run without `--enable-final-field-mutation`. This exposes every execution path still relying on unpermitted mutation.

If an exception has been approved and must be kept temporarily, re-run with permission for the exact module:

~~~bash
java \
  --enable-final-field-mutation=legacy.mapper \
  --illegal-final-field-mutation=deny \
  -m app.main/com.example.Main
~~~

Then the enabled module can continue mutating if the target package is open; remaining modules are denied. Maintain two separate test results:

- **Without allowlist:** confirms the application and dependencies can run without needing `final`-field mutation.
- **With temporary allowlist:** confirms the exception is confined to the approved module and other modules remain denied.

Do not treat a `deny` test with an allowlist as proof that the application has no mutations left. The allowlist represents the remaining permitted exception.

## 8. Managing exceptions as migration debt

Every retained permission must have clear governance metadata:

| Field | Information to record |
|---|---|
| Enabled module | Exact module name or `ALL-UNNAMED` |
| Reason | Specific dependency and behavior not yet removable |
| Owner | Team or person responsible for remediation |
| Package-opening scope | Target package and opened module |
| Dependency version | Currently used version and planned replacement version |
| Deadline | Milestone to upgrade or remove the exception |
| Removal criteria | Which tests must pass before removing permission |

Do not use an open-ended exception with no deadline. Review the permission list on every library upgrade or JDK upgrade. Once a dependency no longer mutates, remove both the mutation permission and any unneeded package openings.

Nor should `--illegal-final-field-mutation=allow` be kept by default to avoid warnings. That mode hides findings and removes the migration signal.

## 9. Integrating checks into CI/CD

A suitable pipeline can be broken down into steps:

~~~text
Build dependency graph
          |
          v
Run tests on JDK 26 with warn
          |
          v
Collect warning, debug trace and JFR
          |
          v
Upgrade/replace offending dependencies
          |
          v
Run tests with deny and no allowlist
          |
          +---- failure ---> Identify remaining call sites
          |                         |
          |                         v
          |                  Fix or approve narrow exception
          |                         |
          +<------------------------+
          |
          v
Run tests with approved named-module allowlist
          |
          v
Verify unrelated modules remain denied
          |
          v
Record remaining exceptions and owners
~~~

Suggested CI jobs:

- **Discovery job:** runs integration tests on JDK 26 with `warn` or `debug`; archives logs and JFR artifacts.
- **Compatibility job:** runs with `deny` and no allowlist; fails if any execution path still depends on mutation.
- **Exception job:** if approved exceptions exist, runs with the minimal allowlist and verifies other modules are not granted permission.
- **Upgrade job:** inspects dependency trees, lockfiles, and framework versions to prevent older dependencies from being pulled back in.
- **Release gate:** requires owners to confirm the list of exceptions, justifications, and deadlines before releasing.

Do not run only unit tests. Mutations can happen when deserializing real data, restoring sessions, handling requests, or running integration tests. Those code paths must be covered.

## 10. Handling rollbacks and deployment incidents

If after enabling `deny` a production flow fails:

1. Capture the exception and stack trace to identify the module/call site.
2. Compare the dependency tree and JVM flags between the new release and the previous one.
3. Determine whether the package was opened properly or the failure is due to missing mutation permission.
4. Check whether the library has a compatible patch.
5. If service restoration is urgent, roll back the application version or apply an evaluated temporary exception scoped to the exact module.
6. Create an issue with an owner and a deadline to remove the permission; retain logs so the root cause is not lost.

Do not add `ALL-UNNAMED` to production as an immediate reflex upon seeing `IllegalAccessException`. It may restore application execution while simultaneously granting broad permission to all classpath code. If a temporary measure is required, prefer modularizing or isolating the dependency to limit scope.

## 11. Changes to verify when upgrading the JDK

JDK 26 implements JEP 500 with `warn` as the default mode. Transitional modes of `--illegal-final-field-mutation` include:

| Mode | Behavior |
|---|---|
| `allow` | Allows mutation without warning |
| `warn` | Allows and warns at most once per calling module |
| `debug` | Allows, warns, and prints stack trace for every mutation |
| `deny` | Rejects unpermitted mutations |

In a future release, the default will become stricter and mutations without explicit permission will be denied. Do not tie plans to a specific version number unless a JEP or release note confirms that milestone; instead, run `deny` tests directly in your pipeline for proactive detection.

JEP 500 is a runtime behavior change, not a preview feature. `--enable-preview` is not needed to use the modes above. Transitional flags should not be treated as long-term configuration APIs; the goal is eliminating the need for mutation, not keeping flags forever.

## 12. Migration completion checklist

- [ ] Recorded JDK vendor/build and all actual dependencies.
- [ ] Executed representative flows on JDK 26 with `warn`.
- [ ] Used `debug` or JFR to identify call sites still mutating.
- [ ] Classified internal code versus external dependencies.
- [ ] Upgraded or replaced libraries that have fixed releases.
- [ ] Eliminated application-owned call sites.
- [ ] Tested `deny` without an allowlist in CI.
- [ ] Every remaining exception has a module owner, reason, and deadline.
- [ ] Avoided `ALL-UNNAMED` if scoping to a named module is possible.
- [ ] `--add-opens` opens only required packages to exact caller modules.
- [ ] Verified that enabled modules reside in the boot layer.
- [ ] Tested serialization, ORM, injection, testing, and data-restoration paths.
- [ ] Removed mutation permissions and package openings after dependencies were fixed.
- [ ] Scheduled re-testing when upgrading to the next JDK.

## Conclusion

Migration under JEP 500 should start by observing mutations on JDK 26, identifying the responsible modules and dependencies, and then upgrading or replacing libraries. `deny` mode without an allowlist is the key test proving execution paths no longer rely on illegal mutations. If exceptions remain, grant permission only to the named module that genuinely requires it, open only the exact package to the caller, and track exceptions with an owner and remediation deadline. Avoid `ALL-UNNAMED` whenever dependencies can be isolated, and remove all transitional permissions once libraries are compatible.

## References

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500)
- [Oracle JDK 26 Migration Guide – Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
- [Java SE 26 API – Mutation methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html)
- [Java 26 java Command – --enable-final-field-mutation and --illegal-final-field-mutation](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Inside Java – Avoiding Final Field Mutation](https://inside.java/2026/04/27/avoiding-final-field-mutation/)
- [Inside Java – JEP 500 Quality Outreach Heads-up](https://inside.java/2026/05/15/quality-heads-up/)
