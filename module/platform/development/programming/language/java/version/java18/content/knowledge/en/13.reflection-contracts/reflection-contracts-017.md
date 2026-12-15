# final, static final, and Record Fields: Checking Write Limits Under Current JDK Contracts

## 1. Why verify write limits under reflection?

In Java, the `final` keyword prevents normal Java code from reassigning a field once it has been validly initialized. When using `java.lang.reflect.Field`, the fact that a field **can be read** or **suppresses normal Java access checks** does not mean that field **can be written**.

For example, a serialization, dependency injection, or mapping library might call:

~~~java
field.trySetAccessible();
field.set(object, newValue);
~~~

The snippet above may succeed on regular fields, yet fail on `static final`, `final` fields of a `record`, or ordinary `final` fields under some modern JDK configurations.

This lesson belongs to the **Reflection Contracts** chapter of the Java 18 module. The goal is to cross-check `Field` contracts still applicable on modern JDKs, identify the difference between *permitted to access* and *permitted to mutate values*, and choose designs that avoid relying on mutating `final` fields.

## 2. Three field groups to distinguish

Consider the following data types:

~~~java
final class Account {
    private int retryCount;
    private final String accountId;

    Account(String accountId) {
        this.accountId = accountId;
    }
}

final class Defaults {
    static final int MAX_RETRIES = 3;
}

record AccountSnapshot(String accountId, int retryCount) {}
~~~

| Field | Nature | Writing via `Field.set(...)` |
| --- | --- | --- |
| `Account.retryCount` | Non-`final` instance field | Writable if access checks, data type, and valid receiver are satisfied. |
| `Account.accountId` | `final` instance field of an ordinary class | Restricted. Some deep-reflection cases previously allowed writing after opening access; newer JDKs may warn or reject under final-field mutation policies. Never treat write success as a universal guarantee. |
| `Defaults.MAX_RETRIES` | `static final` | **Cannot** be granted write access via `setAccessible(true)` or `trySetAccessible()`. |
| `AccountSnapshot.accountId` and `retryCount` | `private final` instance fields implicitly declared by a record for its components | **Cannot** be granted write access via `setAccessible(true)` or `trySetAccessible()`. |

Ordinary `final` fields, `static final` fields, and `record` component fields all report `Modifier.isFinal(field.getModifiers()) == true`. Hence checking **only** the `final` modifier is insufficient to deduce the outcome of `Field.set`.

A `record` can still declare its own **`static` fields** under Java rules. When saying "record field" in this lesson, the focus is on the **`private final` instance fields corresponding to record components**. The rule "write access cannot be granted" applies to all `final` fields declared in a record class; it does not automatically forbid writing to a **non-`final`** `static` field declared by a record.

## 3. Decision steps before `Field.set` can write

Writing via reflection can be pictured as layers of conditions:

~~~mermaid
flowchart TD
    A["Field.set(receiver, value)"] --> B{"Is Field accessible?"}
    B -->|No| X["Rejected: IllegalAccessException or access-opening error"]
    B -->|Yes| C{"Does Field belong to non-writable group?"}
    C -->|"static final; final in record; final in hidden class"| D["Not writable: IllegalAccessException"]
    C -->|No| E{"Ordinary class instance final?"}
    E -->|Yes| F["Depends on deep-reflection conditions and JDK policy; not guaranteed"]
    E -->|No| G["Check receiver, value type, and valid conversion"]
    F --> G
    G -->|Valid and permitted| H["Perform write"]
    G -->|Invalid| I["Throw appropriate exception"]
~~~

**Access permission** depends on class and field visibility, containing modules, package/module relationships, and whether suppressing access checks is permitted. **Writability** is a separate rule: enabling access does not make `static final` or record `final` fields writable.

### Role of reflection APIs

- `getDeclaredField("name")` retrieves a field declared on a class, including `private` fields; retrieving the `Field` object **grants neither read nor write permission**.
- `canAccess(receiver)` answers whether the `Field` object is currently accessible on the given receiver according to access check state. It **does not independently check** whether the field is allowed to be written.
- `trySetAccessible()` tries to enable access and returns `true`, or `false` if restricted by access/module rules. Returning `true` **does not promise** `Field.set` will succeed.
- `setAccessible(true)` tries to enable access; it can throw `InaccessibleObjectException` when crossing module boundaries is disallowed.
- `Field.get(receiver)` and `Field.set(receiver, value)` are two independent operations; reading successfully does not prove writing will succeed.

For `static` fields, the receiver can be `null`. For instance fields, the receiver must be a compatible object; passing the wrong receiver or wrong-typed value causes an error distinct from access errors, such as `IllegalArgumentException`.

## 4. Why does `setAccessible(true)` not "break" every `final`?

The Javadoc of `AccessibleObject.setAccessible` and `Field.set` clearly distinguishes **suppressing access checks** from **write access**. For fields designated as *non-modifiable final fields*, deep reflection can only open **read access**; it cannot open write access.

The key group includes:

1. **`static final` fields** declared in a class or interface.
2. **`final` fields declared in a record class**, including record component fields.
3. **`final` fields declared in a hidden class**.

Hidden classes are an additional case in modern contracts; this lesson does not rely on tricks to create hidden classes because the focus is ordinary classes and records.

These two expressions are not equivalent:

~~~java
boolean readable = field.trySetAccessible(); // Suppresses access checks when permitted.
field.set(receiver, value);                  // Write operation has its own contract.
~~~

For instance, within the same module, `trySetAccessible()` on a `static final` field can return `true` to support `get(null)`. Then `set(null, 100)` must still fail because there is no write capability. This is **not a bug in `trySetAccessible`**.

## 5. Self-running program to compare four situations

Below is a self-contained Java program. It runs on JDKs supporting records and the corresponding reflection APIs. The purpose is **observing the contract**, not providing a trick to mutate `final` fields in applications.

File `ReflectionFieldContractDemo.java`:

~~~java
import java.lang.reflect.Field;
import java.lang.reflect.Modifier;

public class ReflectionFieldContractDemo {

    static final class MutableBox {
        private int count = 1;
    }

    static final class OrdinaryFinalBox {
        private final int count;

        OrdinaryFinalBox(int count) {
            this.count = count;
        }

        int count() {
            return count;
        }
    }

    static final class Constants {
        private static final int LIMIT = 5;
    }

    record Snapshot(int count) {}

    static void inspectAndTryWrite(
            String label, Field field, Object receiver, Object newValue)
            throws Exception {

        System.out.println("\n--- " + label + " ---");
        System.out.println("modifiers = "
                + Modifier.toString(field.getModifiers()));
        System.out.println("declaring class is record = "
                + field.getDeclaringClass().isRecord());

        boolean accessible = field.trySetAccessible();
        System.out.println("trySetAccessible = " + accessible);

        if (!accessible) {
            System.out.println("Could not enable access; skipping write.");
            return;
        }

        System.out.println("reflection read before = " + field.get(receiver));

        try {
            field.set(receiver, newValue);
            System.out.println("Field.set: SUCCESS");
            System.out.println("reflection read after  = " + field.get(receiver));
        } catch (IllegalAccessException ex) {
            System.out.println("Field.set: IllegalAccessException");
        } catch (IllegalArgumentException ex) {
            System.out.println("Field.set: IllegalArgumentException: "
                    + ex.getMessage());
        }
    }

    public static void main(String[] args) throws Exception {
        MutableBox mutable = new MutableBox();
        inspectAndTryWrite(
                "mutable instance",
                MutableBox.class.getDeclaredField("count"),
                mutable, 2);

        OrdinaryFinalBox ordinaryFinal = new OrdinaryFinalBox(10);
        inspectAndTryWrite(
                "ordinary final instance",
                OrdinaryFinalBox.class.getDeclaredField("count"),
                ordinaryFinal, 20);

        inspectAndTryWrite(
                "static final",
                Constants.class.getDeclaredField("LIMIT"),
                null, 6);

        Snapshot record = new Snapshot(30);
        inspectAndTryWrite(
                "record component field",
                Snapshot.class.getDeclaredField("count"),
                record, 40);
    }
}
~~~

Compile and run on your current JDK:

~~~bash
javac ReflectionFieldContractDemo.java
java ReflectionFieldContractDemo
~~~

### How to read the results

| Situation | What to observe |
| --- | --- |
| `mutable instance` | Within the same enclosing class in the example, access can be enabled; `Field.set` writes successfully and `Field.get` reflects the new value. |
| `ordinary final instance` | **Do not assume a single fixed outcome across all JDKs.** The result depends on accessibility, field kind, and the final-field mutation policy of the JDK version/launch flags. Warnings or `IllegalAccessException` may occur; if writing succeeds, do not treat that behavior as a stable contract. |
| `static final` | Although `LIMIT`'s value can be read via reflection, attempting to write must encounter `IllegalAccessException`. |
| `record component field` | Although `Snapshot`'s `count` can be read via reflection, attempting to write must encounter `IllegalAccessException`. |

In particular, if reflection reports writing `ordinary final instance` succeeded, **do not treat that result as a promise** that compiled code, JIT-optimized code, or other threads will observe the new value consistently. Assumptions about `final` fields matter to the Java Memory Model and optimizations. Mutating after object construction completes can lead to unpredictable behavior.

The example uses no external libraries, accesses no JDK internals, and does not depend on another module opening packages. When moving to test libraries in separate modules, check the JPMS rules below.

## 6. Modern JDKs and limits on mutating ordinary `final` fields

Previously, some frameworks used deep reflection to populate `private final` instance fields of ordinary classes after object creation. That mechanism has narrow constraints and risks around immutability, object initialization, and optimization.

On modern JDKs, **final-field mutation** policies continue to tighten in favor of respecting `final`. Therefore, understand clearly:

- **There is no universal guarantee** that calling `setAccessible(true)` followed by `Field.set` on a `final` instance field will always work.
- Different JDK versions or launch options may warn, enforce permission rules, or reject deep-reflection operations mutating `final`. You must consult the documentation and settings of the **exact JDK you run**.
- Compatibility opt-ins, if provided by a JDK, do not make `static final` or record `final` fields writable via `Field.set`.
- Even when writable, mutating a `final` field after construction is still not an appropriate state-update technique for business objects.

Do not fix errors by disabling `final` enforcement globally across the application. When restoring data, prefer constructors, factory methods, or official library serialization/deserialization mechanisms.

### Do not confuse reflection with other access mechanisms

`VarHandle`, `MethodHandle`, and `MethodHandles.Lookup` provide member access under their own contracts. They are not recommended "workarounds" to mutate `static final` or record `final` fields. For instance, write mode on a `VarHandle` for a final field does not become available just because the field can be read.

Do not use internal APIs, unsupported bytecode techniques, or constant-replacement tricks to bypass `Field` rules. In particular, `static final` values that are compile-time constants may have been inlined at call sites; even altering memory through non-contract mechanisms does not mean all callers see the new value.

## 7. JPMS: opening a package solves access, not finality

On Java 18 and modern JDKs, module encapsulation is a key part of reflection.

Suppose a field resides in a module named `com.example.model` and the reflecting framework is in module `com.example.mapper`. To allow deep reflection into the model package, the providing module can explicitly declare:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.mapper;
}
~~~

`exports` mainly grants normal Java access to public types of the exported package. `opens` permits deep reflection into non-public members of the target package for the named module, per JPMS rules.

This leads to three different outcomes:

1. A `private int` in an opened package can be written via reflection if receiver and data type are valid.
2. A `private final int` in an ordinary class remains subject to the JDK's final-field mutation limits.
3. A `private static final int` or a `private final int` that is a record component remains in the **non-writable** group, even if the package is `opens`-ed.

Command-line module-opening options like `--add-opens` only alter access scope; they are not commands that remove `final` restrictions.

**Best practice:** Frameworks should request the minimum permissions needed; data libraries should expose constructors or public APIs to accept values instead of demanding deep write access to `final` fields.

## 8. Records: read structure, create a new instance instead of mutating fields

Records describe structured data with components and compiler-generated members per Java contracts. Example:

~~~java
public record OrderView(String orderId, int quantity) {

    public OrderView {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }
    }

    public OrderView withQuantity(int nextQuantity) {
        return new OrderView(orderId, nextQuantity);
    }
}
~~~

To update the quantity, instead of reflecting into field `quantity`:

~~~java
OrderView original = new OrderView("A-01", 2);
OrderView updated = original.withQuantity(3);

System.out.println(original.quantity()); // 2
System.out.println(updated.quantity());  // 3
~~~

The record's constructor is where invariants are validated. Creating a new instance via the constructor preserves all declared validation rules.

When you want to inspect a record's components, prefer the record API instead of inferring from field names:

~~~java
import java.lang.reflect.RecordComponent;
import java.util.Arrays;

RecordComponent[] components = OrderView.class.getRecordComponents();

Arrays.stream(components).forEach(component ->
        System.out.println(component.getName()
                + " : " + component.getType().getTypeName()));
~~~

`getRecordComponents()` reflects record structure at the API level. Fetching the underlying `Field` via `getDeclaredField("quantity")` may serve reading/diagnostics, yet grants no write permission.

**Shallow immutability of records:** Component fields cannot be reassigned, yet objects referenced by components can still be mutable. For instance, a record holding a `List` can point to a list whose contents are mutable. If an immutable snapshot is needed, create a defensive copy like `List.copyOf(...)` in the constructor. `Field.set` restrictions only guard against replacing the *reference inside the field*, not freezing the entire object graph automatically.

## 9. Designing mappers and deserializers without relying on `final` mutation

Suppose input data has two properties `id` and `count`. Instead of:

~~~java
// Pattern to avoid for final / record components:
// Field idField = type.getDeclaredField("id");
// idField.setAccessible(true);
// idField.set(instance, inputId);
~~~

construct the object through an initialization API with a clear contract:

~~~java
record ItemDto(String id, int count) {}

static ItemDto toDto(String id, int count) {
    return new ItemDto(id, count);
}
~~~

If using a serializer/deserializer framework, configure it to invoke constructors/factories or support records through the framework's public API. When an object is fully constructed through its constructor, invariant checks, `final` visibility guarantees, and normal Java optimizations apply according to contract.

In dependency injection systems, prefer constructor injection for required dependencies. In configuration systems, prefer creating a new immutable configuration object when settings change; for frequently updated state, use deliberately designed mutable fields alongside proper synchronization/thread safety as needed.

## 10. Systematic verification when upgrading JDKs

A proper check must distinguish **field not found**, **cannot open access**, **cannot write due to final**, and **cannot write due to wrong receiver/type**. Do not lump every error into "reflection unsupported."

| Verification question | API / signal | Interpretation |
| --- | --- | --- |
| Was the exact declared field found? | `getDeclaredField` | `NoSuchFieldException` means no field with that name on the queried declaring class. |
| Is the field `static` / `final`? | `Modifier.isStatic / isFinal` | Classify before writing; insufficient alone to deduce all permissions. |
| Is the declaring class a record? | `getDeclaringClass().isRecord()` | For record components, fields are `private final` and cannot be written via deep reflection. |
| Were access checks suppressed? | `trySetAccessible` or `setAccessible` | May fail under module rules; succeeding is still not sufficient to write. |
| Did `Field.set` throw `IllegalAccessException`? | `try/catch` | May be due to access permission or non-writability of a final field. |
| Was there `IllegalArgumentException`? | `Field.set` | Review receiver, data type, and valid conversions. |
| Does changing JDK alter ordinary final instance results? | Re-run on exact JDK/config | Record version, module configuration, warnings, and error types. |
| Does code rely on values written after construction? | Review design | Switch to constructors/factories or deliberate mutable state. |

When writing automated tests, write one test asserting **write success** for a mutable field and two tests asserting **write rejection** for `static final` and record components, assuming the fields are readable within reflection scope. Avoid writing tests that require ordinary `final` instance fields to be writable across every JDK.

A sound test suite includes:

- **Positive:** `private int count`, package/module permitted to open, write valid type, verify read-back value.
- **Negative immutable:** `private static final int LIMIT`; after obtaining read access, calling `Field.set(null, ...)` must throw `IllegalAccessException`.
- **Negative record:** `record State(int count)`; after obtaining read access, calling `Field.set(state, ...)` must throw `IllegalAccessException`.
- **Compatibility observation:** `private final int count` of an ordinary class; log JDK version, result/warnings if any, without treating write success as a universal right.

Add a case with an unopened module package to separate JPMS errors from `final` errors. Every test should use freshly constructed objects and run only in test environments; never mutate immutable fields of objects shared inside an application.

## 11. Common mistakes

### Mistake 1: "`trySetAccessible` returned true so `Field.set` will definitely work"

False. `trySetAccessible` checks/enables suppressing access checks. It does not turn `static final` or record `final` fields into writable fields.

### Mistake 2: "Every field with `Modifier.FINAL` behaves the same"

False. `final` on an ordinary class instance field differs from `static final` and `final` fields in records. Moreover, modern JDKs may enforce stricter policies on mutating `final`.

### Mistake 3: "Opening the module is enough to mutate records"

False. `opens` only grants deep access where valid; record component fields still cannot be granted write permission via `Field.set`.

### Mistake 4: "Reading back the new value means the program updated safely"

False. Mutating `final` after initialization can conflict with compiler/JIT assumptions and the memory model. Avoid building business logic on this result.

### Mistake 5: "Records are deeply immutable objects"

False. Component references cannot be reassigned, yet contents of mutable referenced objects can still change. Use defensive copies when needed.

## 12. Self-check questions

1. Why can `getDeclaredField("count")` succeed while `Field.set(...)` throws `IllegalAccessException`?
2. What is the difference between `trySetAccessible() == true` and being able to write a `static final` field?
3. Why must a `private final` instance field of an ordinary class be treated differently from a `private final` component field of a record?
4. What permission does `opens com.example.model.internal to com.example.mapper` change? Why does it not remove write restrictions on `final` in records?
5. Why should you create `new OrderView(...)` instead of reflectively updating the `quantity` field?
6. When a test writing a `private final` instance field behaves differently after a JDK upgrade, what factors should you inspect?
7. Is a record containing `List<String>` deeply immutable? What must be done to create a safe snapshot?
8. Why should `VarHandle` or internal APIs not be used as a way to "mutate" fields restricted by reflection contracts?

## 13. Remember

- **Access permission and write permission are two different contracts.** `setAccessible`/`trySetAccessible` does not guarantee `Field.set` succeeds.
- **`static final` and record `final` fields cannot be granted write access via deep reflection.** Being able to read them does not change this rule.
- **`final` instance fields of ordinary classes are subject to conditions and JDK policies.** Do not design features that rely on mutating them after initialization.
- **JPMS `opens` widens reflection scope; it does not remove finality.**
- **Prefer constructors, factories, record constructors, and deliberate mutable state** so code remains correct on current JDKs and after upgrades.
