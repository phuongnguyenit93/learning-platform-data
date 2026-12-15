# `--enable-final-field-mutation` and Scoped Module Permissions

Java uses `final` to signify that a field is assigned during initialization and not arbitrarily modified afterward. For many years, however, deep reflection could bypass encapsulation boundaries to rewrite certain `final` instance fields after the constructor had run. That practice weakens the immutability contract that source code, the Java Memory Model, and the JIT rely on.

JEP 500, **Prepare to Make Final Mean Final**, initiates the roadmap to tighten this behavior in Java 26. Java 26 and Java 27 still allow an illegal write via deep reflection by default, while emitting a warning. A future release will deny unpermitted writes by default. When a legacy library genuinely needs to be kept running, `--enable-final-field-mutation` allows selectively granting permission to the **module containing the code performing the write**. This is a runtime option, not a preview feature. [JEP 500](https://openjdk.org/jeps/500) · [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) · [Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html).

Point to remember: permission is granted to the caller's module (the library or application calling `Field.set`), while the package declaring the field must grant the caller reflective access under module rules. These two conditions are independent. `--enable-final-field-mutation` does not automatically open packages; `--add-opens` does not automatically grant permission to write `final` fields.

## 1. Which operations does JEP 500 apply to?

JEP 500 focuses on Java APIs capable of rewriting `final` instance fields after an object has been initialized. These mutation methods include:

- `Field.set(Object, Object)` and primitive overloads such as `setInt`, `setLong`, `setBoolean`, `setByte`, `setChar`, `setShort`, `setFloat`, and `setDouble`.
- `MethodHandles.Lookup.unreflectSetter(Field)` when creating a `MethodHandle` with write access to a reflected field.

For example, calling `field.setAccessible(true)` can permit deep access to a `private` field if module/package conditions are met. However, `setAccessible(true)` succeeding no longer implies the caller can write a `final` field. Write permission is checked separately when calling a mutation method.

```java
Field field = Settings.class.getDeclaredField("endpoint");
field.setAccessible(true);
field.set(settings, "https://replacement.example");
```

Starting in Java 26, the write on the last line is the behavior governed by JEP 500. `setAccessible(true)` does not trigger a JEP 500 warning; the warning or exception occurs when code performs an illegal write.

JEP 500 does not forbid valid assignments in constructors, field initializers, or initializer blocks. Nor does it turn an ordinary field into an immutable one. The scope here is mutation methods used to modify `final` fields after an object has already been initialized.

## 2. Conditions to write a `final` field

Under the `Field.set` contract in Java 27, a `final` field has write access only when all of the following conditions are true. Let `D` be the class declaring the field, and let the caller be the class/module invoking the mutation method.

1. `setAccessible(true)` has succeeded on the `Field` object.
2. `final`-field mutation is enabled for the caller's module.
3. At least one valid access relationship holds:
   - `D` and the caller are in the same module; or
   - the field is `public`, `D` is `public`, and `D`'s package is exported to the caller module; or
   - the package containing `D` is open to the caller module.
4. `D` is not a record class.
5. `D` is not a hidden class.
6. The field is not `static`.

If the caller is not enabled yet the field is reflectively accessible, `--illegal-final-field-mutation` determines how that write is handled: default `warn` allows the write and warns; `deny` throws `IllegalAccessException`. If `setAccessible(true)` fails, that call throws `InaccessibleObjectException` before `Field.set` is reached. `static final`, record `final` fields, and hidden-class `final` fields never have write access, even when the caller is enabled. Opening a package via `opens` in the module descriptor or `--add-opens` at startup does not substitute for the `final`-field mutation permission condition.

| Field | Writable via deep reflection after Java 26? | Explanation |
|---|---|---|
| `final` instance field of an ordinary class | Conditional. | Requires caller permission, reflective access, and suitable package/module access. |
| `static final` field | No. | `setAccessible(true)` only enables reading; does not grant write access. |
| `final` field declared in a record | No. | Record component state cannot be modified via mutation methods. |
| `final` field declared in a hidden class | No. | Hidden-class `final` fields cannot be written via this mechanism. |
| Non-`final` field | Outside JEP 500 scope. | Still governed by normal reflection/module access rules. |

The Javadoc also emphasizes that writing `final` fields is only meaningful during deserialization or reconstruction of objects with blank `final` fields, before the object is handed to other parts of the program. Writing after the object has already been shared can produce unpredictable results; some code may continue observing the old value due to optimization assumptions.

References: [Java 27 `Field.set`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Field.html) · [Java 27 `AccessibleObject`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html) · [Java 27 `MethodHandles.Lookup.unreflectSetter`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).

## 3. Which modules does `--enable-final-field-mutation` grant permission to?

This option takes a list of modules containing code permitted to mutate `final` instance fields. It grants permission to the **caller module**, not the module declaring the class/field being modified.

| Value | Caller scope granted permission | When to use |
|---|---|---|
| `ALL-UNNAMED` | All code running in unnamed modules, typically code on the classpath. | The application or library performing the write is on the classpath. |
| `com.example.mapper` | Named module `com.example.mapper`. | The mapper library is the caller and runs as a named module. |
| `com.example.mapper,com.example.serializer` | The two listed named modules. | Only these two modules need compatibility with legacy behavior. |

Example granting permission to classpath code:

```bash
java --enable-final-field-mutation=ALL-UNNAMED -jar application.jar
```

Example granting permission to one or more named modules:

```bash
java --enable-final-field-mutation=com.example.mapper,com.example.serializer \
     --module-path mods \
     -m com.example.application/com.example.application.Main
```

Module names must be Java module names, not package names, class names, JAR names, or the name of the module declaring the field. For example, if `com.example.mapper` calls `Field.set` to mutate a field in module `com.example.domain`, the module that needs permission is `com.example.mapper`.

This permission is configured at JVM startup. JEP 500 restricts granting permission to modules in the boot layer; modules created in a user-defined `ModuleLayer` cannot be targeted by this list. `ALL-UNNAMED` has broad scope for code in unnamed modules, so use it only when the caller genuinely resides on the classpath and cannot be moved to a named module.

### Example distinguishing caller module and target module

Suppose an application has the following structure:

```text
com.example.domain       declares class Account and final field id
com.example.mapper       uses reflection to restore Account.id
```

`--enable-final-field-mutation=com.example.domain` grants permission to code in the domain module. However, the code calling `Field.set` is in the mapper module, so that is not the module needing permission. The correct configuration is:

```bash
java --enable-final-field-mutation=com.example.mapper ...
```

If the mapper runs on the classpath instead of the module path, use `ALL-UNNAMED`. Identify the module from the JDK 26/27 warning stack trace; the warning prints the module name of the code performing the write.

## 4. Why are `opens` or `--add-opens` still needed?

`--enable-final-field-mutation` only grants mutation capability to the caller module. For `Field.setAccessible(true)` to bypass Java access checks, the target module must also permit deep reflection.

For named modules, a specific package can be opened to the caller module in `module-info.java`:

```java
module com.example.domain {
    exports com.example.domain.model;
    opens com.example.domain.model to com.example.mapper;
}
```

Or opened at launch time:

```bash
java \
  --enable-final-field-mutation=com.example.mapper \
  --add-opens=com.example.domain/com.example.domain.model=com.example.mapper \
  --module-path mods \
  -m com.example.mapper/com.example.mapper.Main
```

The syntax of `--add-opens` is:

```text
--add-opens=target-module/target-package=caller-module
```

For caller code on the classpath, use `ALL-UNNAMED` on the receiving side:

```bash
java \
  --enable-final-field-mutation=ALL-UNNAMED \
  --add-opens=com.example.domain/com.example.domain.model=ALL-UNNAMED \
  -jar application.jar
```

`exports` and `opens` have different meanings. `exports` permits accessing `public` types/members under module rules; `opens` permits deep reflection. For a `private` field in another module's package, the package normally needs to be open to the caller for `setAccessible(true)` to succeed. Dynamically calling `Module::addOpens` after the JVM starts does not substitute for a package being opened in the module descriptor or via `--add-opens` at startup for the `final`-field write condition.

| Configuration | Effect | Automatically grants `final`-field mutation permission? |
|---|---|---|
| `--enable-final-field-mutation=...` | Enables mutation capability for selected caller modules. | Yes, though other access conditions are still required. |
| `opens package to caller` in `module-info.java` | Opens the package for deep reflection from the caller. | No. |
| `--add-opens=target/package=caller` | Opens the package at startup so the caller can use deep reflection. | No. |
| `--illegal-final-field-mutation=deny` | Rejects unpermitted mutations. | No; this is a handling policy, not a permission list. |

If `setAccessible(true)` fails because the package is not open, the application may receive `InaccessibleObjectException`. Adding `--enable-final-field-mutation` will not fix that error. If the package is open but the caller has not been granted permission, behavior is governed by `--illegal-final-field-mutation`.

## 5. Modes of `--illegal-final-field-mutation`

This option controls how the JVM handles a `final`-field mutation considered illegal. It applies system-wide, not just to a single module. Java 26 and Java 27 have four modes:

| Mode | Behavior | Role |
|---|---|---|
| `warn` | Allows the illegal write to proceed while emitting a warning on the first occurrence per caller module. At most one warning per module. | Default in JDK 26 and JDK 27; used to detect dependencies needing upgrades. |
| `debug` | Allows the illegal write to proceed, while emitting a warning and stack trace for every mutation. | Pinpointing exact code sites and libraries causing mutations. |
| `deny` | Denies illegal writes; `Field.set` throws `IllegalAccessException`. | Testing application readiness for the strict default in a future release. |
| `allow` | Allows all illegal writes without warning. | Only a temporary measure; will be removed in the future. |

Commonly used commands:

```bash
# Default in Java 26/27: warns once per caller module
java --illegal-final-field-mutation=warn -jar application.jar

# Investigation: warning and stack trace for every illegal mutation
java --illegal-final-field-mutation=debug -jar application.jar

# Strict testing: every illegal mutation must fail
java --illegal-final-field-mutation=deny -jar application.jar
```

`--illegal-final-field-mutation` does not decide which modules are granted permission; `--enable-final-field-mutation` does that. When running `deny` alongside a list of enabled modules, modules in the list can still mutate if `Field` and package conditions are met. Modules not enabled will be denied.

JEP 500's roadmap is to switch the default to `deny` in a future release; Java 27 is still in the warning phase. The `--illegal-final-field-mutation` option is also explicitly marked for future removal. Do not assume Java 27 already denies by default or pick a specific future version when the documentation has not yet announced that milestone. [JDK 27 `java` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 6. Hands-on with two named modules

The following example simulates a mapper library restoring `Account.id` via reflection. This is a deliberate test to observe caller permissions and `warn`/`deny` modes; it intentionally writes the field after the constructor to create a migration scenario. Do not use the value read back after this write in business logic: the Javadoc considers writing `final` fields meaningful only when reconstructing an object with blank `final` fields before the object is shared.

### Module declaring the field

`src/com.example.domain/module-info.java`:

```java
module com.example.domain {
    exports com.example.domain.model;
    opens com.example.domain.model to com.example.mapper;
}
```

`src/com.example.domain/com/example/domain/model/Account.java`:

```java
package com.example.domain.model;

public final class Account {
    private final String id;

    public Account(String id) {
        this.id = id;
    }

    public String id() {
        return id;
    }
}
```

### Module performing the mutation

`src/com.example.mapper/module-info.java`:

```java
module com.example.mapper {
    requires com.example.domain;
}
```

`src/com.example.mapper/com/example/mapper/Main.java`:

```java
package com.example.mapper;

import com.example.domain.model.Account;
import java.lang.reflect.Field;

public class Main {
    public static void main(String[] args) throws Exception {
        Account account = new Account("created-by-constructor");

        Field id = Account.class.getDeclaredField("id");
        id.setAccessible(true);
        id.set(account, "restored-by-mapper");

        System.out.println(account.id());
    }
}
```

### Compile and run

Compile both modules:

```bash
javac --module-source-path src -d out \
  -m com.example.domain,com.example.mapper
```

Run with the mapper module granted permission:

```bash
java --module-path out \
  --enable-final-field-mutation=com.example.mapper \
  -m com.example.mapper/com.example.mapper.Main
```

Because package `com.example.domain.model` is open to `com.example.mapper`, `setAccessible(true)` succeeds. The module performing `Field.set` is `com.example.mapper`, so that is the module specified in `--enable-final-field-mutation`.

### Testing different configurations

| Runtime configuration | Expected result in JDK 27 |
|---|---|
| No `--enable...`, no `--illegal...` | The illegal write can still run and emits one warning for `com.example.mapper`. |
| `--illegal-final-field-mutation=debug` | The write still runs; emits a warning and stack trace every time. |
| `--illegal-final-field-mutation=deny` | `Field.set` throws `IllegalAccessException`. |
| `--enable-final-field-mutation=com.example.mapper` | Caller is granted permission; if the package is open and the field is eligible, the write runs without being considered illegal. |
| `--enable-final-field-mutation=com.example.domain` | Permission granted to the wrong module; mapper remains an unenabled caller. |
| Mapper enabled correctly, but `opens`/`--add-opens` removed for the private field in domain module | `setAccessible(true)` cannot cross the module boundary; the write cannot execute. |

To verify the effect of `--add-opens` separately, remove the `opens` line in `module-info.java` and run:

```bash
java --module-path out \
  --enable-final-field-mutation=com.example.mapper \
  --add-opens=com.example.domain/com.example.domain.model=com.example.mapper \
  -m com.example.mapper/com.example.mapper.Main
```

Here the two permissions are granted independently: `--enable-final-field-mutation` grants mutation capability to `mapper`; `--add-opens` lets `mapper` deep-reflect into the `model` package.

## 7. Diagnosing libraries mutating `final` fields

Code causing mutation usually resides in serialization, mapping, dependency injection, mocking, or persistence libraries. The warning reports the field name, declaring class, and caller module. Do not rush to add `ALL-UNNAMED`; first identify which library performs the write.

### Using `debug` mode

Run the application with:

```bash
java --illegal-final-field-mutation=debug -jar application.jar
```

Each illegal mutation produces a warning and stack trace. Find the first frame belonging to a library or your application code to locate what needs upgrading or replacing.

### Using JDK Flight Recorder

JFR records the `jdk.FinalFieldMutation` event when code mutates a `final` instance field via deep reflection or obtains a setter `MethodHandle` via `Lookup.unreflectSetter`. The event reports the declaring class, field name, thread, and stack trace.

Start JFR recording:

```bash
java -XX:StartFlightRecording:filename=final-field-mutation.jfr,dumponexit=true \
     -jar application.jar
```

After the application exits or the recording has been dumped, read the events:

```bash
jfr print --events jdk.FinalFieldMutation final-field-mutation.jfr
```

JFR is useful when mutations occur only in a rare business flow or when observing many requests in staging. For a small reproduction, `--illegal-final-field-mutation=debug` generally provides faster feedback.

## 8. Recommended migration workflow

1. **Run on JDK 26 or 27 with default `warn`.** Collect all warnings in integration tests and staging; do not check only startup because mutations may occur in a late business branch.
2. **Enable `debug` or JFR.** Identify the exact caller module, library, declaring class, and modified field.
3. **Upgrade dependencies.** Check whether newer library releases support Java 26/27 and avoid mutating `final` fields. This is the preferred resolution.
4. **Change how objects are created.** Prefer constructor injection, factories, builders, serialization proxies, or explicitly designed object-restoration APIs. Do not mutate `final` fields after an object has been shared.
5. **Test with `deny`.** Run `--illegal-final-field-mutation=deny` to find any unpermitted writes. If errors remain, fix the offending library or code before releasing.
6. **Enable only truly unremovable exceptions.** If a library must mutate `final` fields and cannot yet be upgraded/replaced, grant permission to the exact caller module. Also verify the target package is properly opened to the caller.
7. **Narrow the scope.** Prefer specific module names. Use `ALL-UNNAMED` only when the caller resides on the classpath and scoping to all unnamed modules is acceptable.
8. **Re-test on the target JDK.** Keep runtime flags in managed deployment configurations and re-verify behavior after each JDK or library upgrade.

Do not use `--illegal-final-field-mutation=allow` as a long-term production configuration. This mode hides all illegal mutations and will be removed in the future. Also do not add `--enable-final-field-mutation=ALL-UNNAMED` just to silence warnings; that preserves risky dependencies and grants broader permission than needed.

## 9. Common misconceptions

| Misconception | Reality |
|---|---|
| Enabling the module declaring the field is enough. | You must enable the module of the caller invoking the mutation method. |
| `--enable-final-field-mutation` opens private packages. | No; the package must still be open or satisfy corresponding access conditions for `setAccessible(true)` to succeed. |
| `--add-opens` allows writing `final` fields. | No; it only resolves deep reflection access and does not grant `final`-field mutation capability. |
| `--illegal-final-field-mutation=deny` denies all `final` fields, even for enabled modules. | It denies illegal mutations; enabled modules can still write if all other conditions are satisfied. |
| Java 27 already defaults to `deny`. | No; Java 27 still defaults to `warn`. `deny` is the planned default for a future release not yet fixed in current documentation. |
| Any `final` field can be written if the flag is added. | `static final`, record `final` fields, and hidden-class `final` fields still cannot be written via mutation methods. |
| A warning proves the application is already broken. | In JDK 26/27, a warning indicates the mutation still proceeds but will be blocked under the future roadmap if unaddressed. |
| Adding `--enable...` makes the code safer. | It maintains compatibility for selected callers; mutating `final` still weakens immutability and can cause optimization issues. |

## 10. Checklist before granting permission

- [ ] Identified the exact code invoking `Field.set` or `Lookup.unreflectSetter`.
- [ ] Identified the caller module from warnings, stack traces, or JFR events.
- [ ] Confirmed no alternative library version exists that avoids mutating `final` fields.
- [ ] Understood that `--enable-final-field-mutation` grants permission by caller module.
- [ ] If the caller is on the classpath, evaluated the broad scope of `ALL-UNNAMED`.
- [ ] If the caller is a named module, used the exact module name in a comma-separated list.
- [ ] Confirmed the target module opens the necessary package to the caller or satisfies `public`/export conditions.
- [ ] Verified the field is non-static and does not belong to a record class or hidden class.
- [ ] Tested `--illegal-final-field-mutation=deny` to detect unpermitted mutations.
- [ ] If enabling is mandatory, kept the module list minimal and tested on the deployment JDK.
- [ ] Established a plan to remove the exception once the dependency is upgraded or object design is fixed.

## Official references

- [JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500)
- [Java SE 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Java SE 27 — `Field`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Field.html)
- [Java SE 27 — `AccessibleObject`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Java SE 27 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Preparing for final Field Mutation Restrictions — JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Avoiding Final Field Mutation — Inside.java](https://inside.java/2026/04/27/avoiding-final-field-mutation/)

*Content updated: 27-11-2026. JDK 26 and 27 still warn by default (`warn`); use `deny` in migration testing and grant permission only to specific modules when a dependency mutating `final` fields cannot be eliminated.*
