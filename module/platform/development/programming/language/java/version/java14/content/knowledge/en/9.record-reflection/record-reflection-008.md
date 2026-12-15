# Access Control When a `record` Resides in a Module (JPMS and Reflection)

## 1. The Problem to Solve

When using `record` in modern Java, having a `public` modifier on a class **does not automatically** mean every other module has permission to use or invoke its members via reflection. The Java Platform Module System (JPMS) adds **package/module** boundaries alongside the `public`, `private`, `protected`, and package-private modifiers.

A record typically has:

- Type name, header, and **record components**, e.g. `record Employee(String name, int level)`.
- A *canonical constructor* to initialize all components.
- Public accessors corresponding to each component, e.g. `name()`, `level()`.
- Component backing fields that are `private final` and `equals`, `hashCode`, `toString` methods generated per record semantics unless overridden.

However, when a record resides in a **named module**, access permissions for code in another module also depend on `module-info.java`:

- **`requires`:** the consuming module must read the module containing the record.
- **`exports`:** exposes a package for using `public` types and `public` members under normal Java semantics, including public reflection.
- **`opens`:** permits **deep reflection** into the opened package, such as requesting to bypass Java access checks via `setAccessible(true)`.
- **Neither `exports` nor `opens`:** the package is encapsulated against other modules, even if a class inside is declared `public`.

Records first appeared in preview in Java 14, yet **have been official since Java 16**. The reflection APIs `Class.isRecord()`, `Class.getRecordComponents()`, and `java.lang.reflect.RecordComponent` are used stably on JDK 17/21+. This lesson uses current standard syntax, without `--enable-preview` or workarounds tied to old preview releases.

## 2. Do Not Confuse the Four Access Layers

| Mechanism | What does it govern? | Example |
| --- | --- | --- |
| `public record` | The record type has `public` accessibility at the Java language level | `public record Employee(...) {}` |
| `requires module.name;` | The consuming module reads the required module | `requires com.acme.records;` |
| `exports package.name;` | Allows other modules to use `public` types/members in the package | `exports com.acme.records.api;` |
| `opens package.name to module.name;` | Allows the named module to perform **deep reflection** into the package at runtime | `opens com.acme.records.internal to com.acme.records.consumer;` |

There are two critical distinctions:

**First, `public` still goes hand in hand with package boundaries.** A `public record` in a package that is **not exported** cannot be `import`-ed and used directly by code in another module, even if that other module has `requires`. Reading a source module does not mean all packages of that source module are exposed.

**Second, `exports` differs from `opens`.** `exports` is mainly for **public APIs, compile-time and runtime access**; `opens` is for **runtime reflection**, including when reflection wants to access non-public members via `setAccessible(true)`. Opening (`opens`) a package **does not** allow types in that package to be `import`-ed from another module. Both can be configured when necessary, though internals should not be opened without reason.

Calling `setAccessible(true)` **is not a master key bypassing all module boundaries**. Inside a named module, the JVM can reject the request when the package has not been appropriately opened, typically with `InaccessibleObjectException`.

## 3. What Does Reflection See of a Record?

Typical APIs:

```java
import java.lang.reflect.RecordComponent;

Class<?> type = SomeRecord.class;
boolean isRecord = type.isRecord();

if (isRecord) {
    for (RecordComponent component : type.getRecordComponents()) {
        System.out.println(component.getName());
        System.out.println(component.getType());
        System.out.println(component.getAccessor());
    }
}
```

This is an **illustrative snippet placed inside a method**, where `SomeRecord` is a record the calling code can validly reference. The APIs:

- `Class.isRecord()` returns `true` if `Class<?>` describes a record.
- `Class.getRecordComponents()` returns a **`RecordComponent[]` array in declared component order**; for non-record classes, the result is `null` (check `isRecord()` first).
- `RecordComponent.getName()` gets the component name, `getType()` gets the raw type, and `getGenericType()` returns generic type info (if any).
- `RecordComponent.getAccessor()` gets the `Method` object corresponding to the accessor, e.g., method `name()` of `record Employee(String name, int level)`.
- `Class.getDeclaredConstructor(...)` finds a constructor by parameter types; `Constructor.newInstance(...)` invokes the constructor reflectively.

**Being able to read metadata does not mean having permission to call methods or instantiate objects.** Possessing a `Class<?>` or `Method` object does not bypass access checks. Under JPMS, calling `Method.invoke(...)` / `Constructor.newInstance(...)` or attempting `setAccessible(true)` remains governed by module and package rules.

This point is especially important when a framework detects a record with `isRecord()` and then wants to instantiate it via the canonical constructor. The framework must have appropriate access to the package containing the record; discovering a record does not automatically grant permission to execute every operation on it.

## 4. Complete Example: Three Packages, Two Modules

To observe the difference between `exports`, `opens`, and a closed package, use a small project with **two named modules**:

- `com.acme.records` contains three records across three packages: public API, internal opened for reflection, and a closed package.
- `com.acme.records.consumer` is the module consuming the public record while also running reflective experiments.

### 4.1 File Structure

```text
src/
├── com.acme.records/
│   ├── module-info.java
│   └── com/acme/records/
│       ├── api/Employee.java
│       ├── internal/InternalKey.java
│       └── secret/SecretKey.java
└── com.acme.records.consumer/
    ├── module-info.java
    └── com/acme/records/consumer/Main.java
```

The module and package names in this example are illustrative. The `src/<module-name>/...` directory layout is used by `javac --module-source-path`.

### 4.2 Module Providing the Records

**`src/com.acme.records/module-info.java`**

```java
module com.acme.records {
    exports com.acme.records.api;
    opens com.acme.records.internal to com.acme.records.consumer;
}
```

The three packages have different policies:

1. `com.acme.records.api` is **exported** to every module that reads `com.acme.records`.
2. `com.acme.records.internal` is **opened** specifically to `com.acme.records.consumer` so that module can perform deep reflection, without being exported.
3. `com.acme.records.secret` appears in neither `exports` nor `opens`, so it remains a closed package to the consumer.

**`src/com.acme.records/com/acme/records/api/Employee.java`**

```java
package com.acme.records.api;

public record Employee(String name, int level) {}
```

**`src/com.acme.records/com/acme/records/internal/InternalKey.java`**

```java
package com.acme.records.internal;

public record InternalKey(String code) {}
```

**`src/com.acme.records/com/acme/records/secret/SecretKey.java`**

```java
package com.acme.records.secret;

public record SecretKey(String code) {}
```

All three records are declared `public`, and all have accessors and canonical constructors. **It is `module-info` that governs the scope within which the consumer module can use them.** In this example, the records declare no extra validation so access-permission checks are not mixed up with business logic.

### 4.3 Module Consuming the Records

**`src/com.acme.records.consumer/module-info.java`**

```java
module com.acme.records.consumer {
    requires com.acme.records;
}
```

`requires` allows the consumer to read the provider module. It does not automatically export the `internal` and `secret` packages.

**`src/com.acme.records.consumer/com/acme/records/consumer/Main.java`**

```java
package com.acme.records.consumer;

import com.acme.records.api.Employee;
import java.lang.reflect.Constructor;
import java.lang.reflect.InaccessibleObjectException;
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;

public class Main {
    public static void main(String[] args) throws Exception {
        Employee employee = new Employee("Lan", 3);
        System.out.println("exported.name=" + employee.name());
        System.out.println("exported.isRecord=" + Employee.class.isRecord());
        for (RecordComponent c : Employee.class.getRecordComponents()) {
            System.out.println("exported." + c.getName() + "="
                    + c.getAccessor().invoke(employee));
        }

        Class<?> internal =
                Class.forName("com.acme.records.internal.InternalKey");
        System.out.println("opened.isRecord=" + internal.isRecord());
        System.out.println("opened.component="
                + internal.getRecordComponents()[0].getName());
        Constructor<?> constructor =
                internal.getDeclaredConstructor(String.class);
        constructor.setAccessible(true);
        Object instance = constructor.newInstance("INT-7");
        Method accessor = internal.getDeclaredMethod("code");
        accessor.setAccessible(true);
        System.out.println("opened.value=" + accessor.invoke(instance));

        Class<?> secret =
                Class.forName("com.acme.records.secret.SecretKey");
        System.out.println("closed.isRecord=" + secret.isRecord());
        System.out.println("closed.component="
                + secret.getRecordComponents()[0].getName());
        try {
            secret.getDeclaredConstructor(String.class).setAccessible(true);
            System.out.println("closed.deepReflection=unexpected");
        } catch (InaccessibleObjectException ex) {
            System.out.println("closed.deepReflection=denied");
        }
    }
}
```

Explanation:

- You can `import com.acme.records.api.Employee` and call `employee.name()` because package `api` is `exports`-ed and the consumer has `requires`.
- `Employee.class.getRecordComponents()` retrieves metadata; `getAccessor().invoke(employee)` invokes the `public` accessors successfully under the public access of the exported package.
- `Class.forName("com.acme.records.internal.InternalKey")` finds the class once the module is resolved and the class is visible to the class loader. We can inspect `isRecord()` and metadata. Package `internal` is not exported, yet has `opens ... to com.acme.records.consumer`, so `setAccessible(true)` on the canonical constructor and accessor is permitted, and `newInstance`/`invoke` succeed.
- `Class.forName("com.acme.records.secret.SecretKey")` can still obtain the `Class<?>` object in this illustrative runtime layout. Reading metadata `code` **does not grant deep reflection permission**. `setAccessible(true)` on `SecretKey`'s constructor is denied because package `secret` is neither exported nor opened to the consumer.
- Catching `InaccessibleObjectException` indicates **missing permission at the module boundary**; do not mistake this for a record constructor bug or an issue with argument `"INT-7"`.

### 4.4 Compile and Run

Open a terminal in the directory containing `src`. Use JDK 17 or later. The command below lists files explicitly so it does not depend on whether the shell supports extended globbing:

```bash
javac --release 17 -encoding UTF-8 --module-source-path src -d mods \
  src/com.acme.records/module-info.java \
  src/com.acme.records/com/acme/records/api/Employee.java \
  src/com.acme.records/com/acme/records/internal/InternalKey.java \
  src/com.acme.records/com/acme/records/secret/SecretKey.java \
  src/com.acme.records.consumer/module-info.java \
  src/com.acme.records.consumer/com/acme/records/consumer/Main.java

java --module-path mods \
  -m com.acme.records.consumer/com.acme.records.consumer.Main
```

The multi-line command uses `\` for line continuation in Bash; on PowerShell/Windows you can write each command on **a single line** while keeping the corresponding paths. Java's `--module-source-path`, `--module-path`, and `-m` syntax is identical across platforms.

**Exact stdout:**

```text
exported.name=Lan
exported.isRecord=true
exported.name=Lan
exported.level=3
opened.isRecord=true
opened.component=code
opened.value=INT-7
closed.isRecord=true
closed.component=code
closed.deepReflection=denied
```

The example has been verified with the compiler in `--release 17` mode: both modules compile cleanly, the program runs, and it produces the exact 10 lines above.

## 5. Comparing Two Operations: Inspecting Metadata vs. Using Components

A type-scanning system can do two very different things:

**Only describing record structure:**

```java
Class<?> type =
        Class.forName("com.acme.records.secret.SecretKey");

if (type.isRecord()) {
    for (RecordComponent c : type.getRecordComponents()) {
        System.out.println(c.getName() + ": "
                + c.getType().getSimpleName());
    }
}
```

This snippet is inside a method, assuming the module has been resolved and `Class.forName` loads the class. In the example, it can print `code: String` even though package `secret` is not opened. Being able to query metadata **does not** guarantee permission to access methods or constructors.

**Instantiating an object via reflection:**

```java
Class<?> type =
        Class.forName("com.acme.records.internal.InternalKey");
var ctor = type.getDeclaredConstructor(String.class);
ctor.setAccessible(true); // Permitted because package is opened to this module.
Object obj = ctor.newInstance("ABC");
```

The same `setAccessible(true)` operation on `SecretKey`'s constructor in the closed package is rejected in the example. In particular, **never catch all `InaccessibleObjectException` errors and silently ignore them**: determine the module configuration, package, target object, and where reflection is performed.

### Cases to Distinguish

| Operation | Package only `exports` | Package only `opens` to caller | Package neither `exports` nor `opens` |
| --- | --- | --- | --- |
| Import and use `public record` at compile time | Yes, if module reads it | No | No |
| Call public constructor/accessor via normal Java API | Yes | Cannot write direct reference from another module | No |
| Reflect on public members with normal access checks | Yes, for public classes/members | Do not assume; use deep reflection if needed | No |
| `setAccessible(true)` on private members or constructor of non-exported public type | Not via `exports` alone | May be permitted for a caller granted `opens` on that package | Denied under strong encapsulation |
| Read record metadata once `Class<?>` is obtained | Possible | Possible | Possible, yet grants no usage rights |

In the table, "possible" for metadata means **after the `Class` object has already been obtained**. Finding/loading the class still depends on module resolution, class loader, whether the class exists, and other runtime conditions.

## 6. Record Components Are `private final`: `opens` Does Not Make Them Mutable

For:

```java
public record Employee(String name, int level) {}
```

Java generates `private final` component backing fields (corresponding to `name` and `level`) and public accessors `name()`, `level()`. If a module has appropriate deep reflection permissions, reflection can **read** private fields when access checks pass. However, **record final fields are non-modifiable final fields** under the reflection API: `setAccessible(true)` does not grant permission to overwrite an initialized component.

The example below only **illustrates an invalid intent**, not code that should be run:

```java
// Do not use reflection to mutate record components.
var field = Employee.class.getDeclaredField("name");
field.setAccessible(true); // Also depends on package/module access.
field.set(employee, "Other"); // Invalid: final component field of a record.
```

In modern Java, to "change" a record's data, **create a new record** using the appropriate constructor. Do not design frameworks assuming they can create an empty instance and populate components via reflection like a setter-based bean.

## 7. If a Framework Needs Reflection: Which Packages to Open?

When implementing a serializer, mapper, dependency injector, ORM, validator, or metadata-driven object factory, determine the **actual scope of reflection required**:

1. **Reading/writing via public API and public record's canonical constructor:** if the framework can operate using public APIs, using `exports` and normal public calls is usually the clearest starting point. Do not open entire modules automatically if unnecessary.
2. **Framework needs `setAccessible(true)` on non-public types/members or non-exported packages:** consider `opens` on that package to the **framework's module name** if integration allows. In the example, the consumer name is `com.acme.records.consumer`; real projects must use the exact target module name.
3. **Only specific modules are allowed deep reflection:** prefer `opens some.package to target.module;` instead of opening to all modules.
4. **Package is public API consumed directly:** publish with `exports` (if needed); do not replace `exports` with `opens` and expect external code to `import` types.
5. **Framework supports records via constructor binding:** prefer that mechanism when suitable; do not assume the framework needs to mutate `private final` fields via reflection.

Illustrative module descriptor (syntax illustration only; names are not from a specific framework):

```java
module demo.domain {
    exports demo.domain.api;
    opens demo.domain.dto to demo.serializer;
}
```

The descriptor assumes the two packages `demo.domain.api` and `demo.domain.dto` actually exist, along with a named module `demo.serializer` used to perform reflective access. When using the Java module path, configure modules so the relevant modules resolve properly.

**Do not open an entire module just to fix a single error.** Java supports `open module ...` syntax allowing deep reflection into all packages, but that policy is broader than `opens some.package to ...`; when handling sensitive data or library modules, prefer minimal-scope opening.

## 8. Why `--add-opens` Is Not a Default Design

Some legacy projects or insufficiently configured libraries use the JVM option `--add-opens` to open packages at runtime. This mechanism can be helpful during testing, controlled compatibility work, or system migration, yet **should not be treated as a long-term substitute for proper `module-info.java` design** if you control the module source code.

Illustrative syntax example:

```bash
java --add-opens com.acme.records/com.acme.records.secret=com.acme.records.consumer \
  --module-path mods \
  -m com.acme.records.consumer/com.acme.records.consumer.Main
```

Depending on the package-opening option, **the test program above can change its output** at the `closed.deepReflection` step. This is expected behavior when granting extra runtime permissions, not proof that the package is exported or importable from source. Do not use this option without understanding the source module, package, target module, and impact on strong encapsulation.

Do not use `--illegal-access` as a solution for new code: use `exports`/`opens`, public APIs, or modern Java framework configuration instead. `--illegal-access` is no longer an appropriate approach to rely on in current JDKs.

## 9. Common Errors and How to Handle Them

| Symptom | Possible cause | Approach |
| --- | --- | --- |
| Cannot `import` a public record in another named module | Package is not `exports`-ed, even though the module has `requires` | Configure `exports` (possibly qualified exports) if the type is API |
| `Class.forName` fails | Module not resolved, wrong class name, class loader cannot see class | Check module path, `requires`, package/class name, loader |
| `Class.isRecord()` returns `true` yet `Method.invoke` fails | Metadata and execution permission are two separate steps | Check package `exports`/`opens` and Java member accessibility |
| `setAccessible(true)` throws `InaccessibleObjectException` | Package is not open to the calling module | Limit reflection or add appropriate `opens ... to ...` |
| Added `opens`, yet import still fails | `opens` does not expose API at compile time | Consider `exports` if direct references are truly needed |
| Used `exports`, then tried reading private fields via deep reflection | `exports` does not grant permission to bypass `private` | Use public API, or `opens` the appropriate scope if needed |
| Tried using `Field.set(...)` to modify a record component | Component fields are non-modifiable `final` | Create a new record instance |
| Saw `getRecordComponents() == null` and iterated as an array | The inspected type is not a record | Check `isRecord()` or `null` first |
| Opened all packages with `open module` when only one DTO needed it | Reflection permissions granted too broadly | Open only the minimal packages and target modules |

To diagnose access errors, distinguish **compile errors**, **`IllegalAccessException` during reflection invocation**, and **`InaccessibleObjectException` when attempting to make a member accessible**. Errors can have different messages and must be handled according to the specific access boundary, rather than mechanically adding `setAccessible`.

## 10. Checking Permissions at Runtime with the Module API

Besides `module-info.java`, Java provides APIs to inspect a module's state:

```java
Module owner = Employee.class.getModule();
Module caller = Main.class.getModule();

System.out.println(owner.isExported(
        "com.acme.records.api", caller));
System.out.println(owner.isOpen(
        "com.acme.records.internal", caller));
System.out.println(owner.isOpen(
        "com.acme.records.secret", caller));
```

This snippet **applies only inside the `Main` class of the multi-module example** above with those types imported. With the `module-info.java` declarations above, the three values are:

```text
true
true
false
```

`Module.isExported(packageName, otherModule)` checks whether a package is exported to the target module; `Module.isOpen(packageName, otherModule)` checks whether a package is open to the target module. They are useful for clarifying access assumptions, yet **do not open packages themselves** and do not replace testing actual invocations. A module having permission to open a package does not mean every reflection call will succeed: target object, method signature, arguments, and other reflection rules must still hold.

## 11. Recommended Workflow When Writing Modular Record Code

1. **Identify which records are public API.** Put records in exported packages if other modules need to import them and call accessors/constructors at normal Java level.
2. **Identify who performs reflection and why.** Only reading metadata via `Class.isRecord()`/`getRecordComponents()`, or actually instantiating objects and accessing members?
3. **Choose `exports` or `opens` according to need**, not treating the two as synonyms. Use `opens ... to ...` when only a single module should be allowed deep reflection.
4. **Keep components valid at creation time.** Records can use compact constructors to validate/normalize, rather than relying on mutating `private final` fields via reflection after creation.
5. **Test on the actual module path.** Running tests on the classpath can lose named-module context and hide `exports`/`opens` misconfigurations. With JPMS, compile/run using `--module-source-path`, `--module-path`, and `-m` as in the example.
6. **Test at least three categories:** exported package, package opened only to the reflective caller, and closed package; compare metadata discovery against actual constructor/accessor invocations.

**Takeaway:** Records remain fully subject to Java and JPMS access-control rules. `public` governs accessibility at the class/member level; `requires` establishes module reading; `exports` publishes API; `opens` permits deep reflection at runtime. You can inspect a record's metadata and still **lack permission to instantiate or access instances**, and `setAccessible(true)` does not bypass strong encapsulation. Designing properly scoped modules is the safe and sustainable approach in modern Java.

### Official References

- [Java Language Specification — Record Classes (JLS §8.10)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10)
- [Java Language Specification — Modules (JLS §7.7)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html#jls-7.7)
- [Java Platform Module System — ModuleDescriptor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/module/ModuleDescriptor.html)
- [Java SE — RecordComponent](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Java SE — AccessibleObject.setAccessible](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/AccessibleObject.html#setAccessible(boolean))
