# Private Members Within the Same Nest and Varying Access Checks Across Calling Classes

## 1. Lesson Objectives

This lesson belongs to the **Reflection Access Control** chapter of module **JAVA_VERSION_JAVA18**. The module examines Java 18 behaviors that remain useful on modern JDKs, including default UTF-8, the simple web server, Javadoc snippets, and verifying API contracts related to name resolution, reflection, and `MethodHandle`. Here we focus on cases where one class can read or invoke a private member via reflection, while another calling class is denied.

**Nest-based access control** rules were introduced in Java 11 and continue to apply on JDK 18 and later. These rules allow classes belonging to **the same nest** to access each other's private members under Java access checks. That does not mean every class in the same package has private access.

After this lesson, you will be able to:

- Distinguish **same nest**, **same package**, **same source file**, and **same module**.
- Use `Class.getNestHost()`, `Class.getNestMembers()`, and `Class.isNestmateOf(Class<?>)` to observe nests according to the JVM.
- Distinguish finding metadata (`getDeclaredField`/`getDeclaredMethod`), checking access (`canAccess`), and performing reflective access (`Field.get`/`Method.invoke`).
- Explain why a private member can be accessible from one caller yet denied from another caller.
- Understand the limits of `trySetAccessible` when enabling access-check suppression, especially across named modules.
- Accurately classify access exceptions, metadata lookup errors, and method-body errors.

## 2. The Nest Concept: A Class Relationship, Not a Package Name

Consider a top-level class with two nested classes:

```java
public class Document {
    private String title = "Draft";

    static class Reader {
        static String read(Document document) {
            return document.title;
        }
    }

    static class Writer {
        static void update(Document document) {
            document.title = "Published";
        }
    }
}
```

`Document` is the *nest host*, while `Document.Reader` and `Document.Writer` are *nestmates*. In source code like the above, all three belong to the same nest, so `Reader` and `Writer` can access the `private title` field under language access checks.

```text
Nest host: Document
  |
  +-- Document
  +-- Document$Reader  <-- same nest -->  Document$Writer

IndependentReader (top-level, even in the same package)
  |
  +-- different nest: does not automatically have permission to read Document's private members
```

Verify at runtime:

```java
System.out.println(
        Document.Reader.class.getNestHost() == Document.class); // true
System.out.println(
        Document.Reader.class.isNestmateOf(Document.Writer.class)); // true
System.out.println(
        Document.Reader.class.isNestmateOf(Document.class)); // true
```

You can also inspect `Document.class.getNestMembers()`. Do not infer access rights merely from a `$` in bytecode names or from two classes residing in the same `.java` file: nest relationships are runtime data determined by the JVM. Two separate top-level classes still belong to separate nests even when placed in the same package.

**Historical boundary:** This is a Java 11 feature that remains useful on modern JDKs; do not describe it as a feature first introduced in Java 18.

## 3. Finding a Private Member Does Not Mean Having Permission to Invoke It

A reflection check has three stages:

1. **Find metadata:** `Vault.class.getDeclaredField("secret")` finds a field declared directly in `Vault`, including private fields. `getDeclaredMethod("reveal")` works similarly for methods with the exact parameter type list.
2. **Check access at the current caller:** `field.canAccess(vault)` or `method.canAccess(vault)` evaluates reflective access rights in the context of the calling class, along with the reflection object's access-check suppression state.
3. **Execute:** `field.get(vault)` or `method.invoke(vault)` performs the actual read/call, which can throw `IllegalAccessException` if the caller lacks permission.

| API | Question Answered | What Cannot Be Concluded |
| --- | --- | --- |
| `getDeclaredField("secret")` | Does the class declare a field named `secret`? | Whether the field's value can be read |
| `getDeclaredMethod("reveal")` | Is a method declared with that exact name/signature? | Whether the method can be invoked |
| `field.canAccess(vault)` | Does the caller **currently performing the check** have permission? | That another caller will get the same result |
| `field.get(vault)` | Did reading the value succeed? | That another caller can also read it |
| `method.invoke(vault)` | Did invoking the method succeed? | That every error thrown is an access error |
| `trySetAccessible()` | Can access-check suppression be enabled? | That it can be enabled from every module in all cases |

`AccessibleObject.canAccess(Object)` depends on the caller; call sites in **different classes** can produce different outcomes even with the same target type. When calling `canAccess` on an instance field or instance method, a valid receiver must be passed; for static members and constructors, the value used for checking is `null`. Passing the wrong receiver can throw `IllegalArgumentException`.

**Point to observe:** A utility method inside the target's nest can read a private member and return the result to an external class. That **does not prove** the external class itself has permission to call `Field.get`. Access is checked at the class where the reflection call actually occurs.

## 4. Complete Example: Same Nest and Different Nest, Even in the Same Package

This is a self-contained example compilable with JDK 18 or newer. Two nested classes `NestAccessDemo.Vault` and `NestAccessDemo.NestReader` share a nest; the top-level class `IndependentReader` is written in **the same source file** yet resides in a different nest. Both receive the same `Vault` object and look up the exact same two private members.

Save as **`NestAccessDemo.java`**:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class NestAccessDemo {
    public static final class Vault {
        private final String secret = "sample-value";

        private String reveal() {
            return "revealed:" + secret;
        }
    }

    public static final class NestReader {
        public static void inspect(Vault vault) throws Exception {
            Field field = Vault.class.getDeclaredField("secret");
            Method method = Vault.class.getDeclaredMethod("reveal");

            System.out.println("nest.field.canAccess="
                    + field.canAccess(vault));
            System.out.println("nest.method.canAccess="
                    + method.canAccess(vault));

            // Caller is a nestmate, no trySetAccessible() needed.
            System.out.println("nest.field.value=" + field.get(vault));
            System.out.println("nest.method.value=" + method.invoke(vault));
        }
    }

    public static void main(String[] args) throws Exception {
        Vault vault = new Vault();

        System.out.println("nest.host="
                + Vault.class.getNestHost().getSimpleName());
        System.out.println("same.nest="
                + Vault.class.isNestmateOf(NestReader.class));
        System.out.println("other.nest="
                + Vault.class.isNestmateOf(IndependentReader.class));

        NestReader.inspect(vault);
        IndependentReader.inspect(vault);
        IndependentReader.inspectAfterOverride(vault);
    }
}

// Top-level class in a different nest, despite being in the same source file and package.
class IndependentReader {
    static void inspect(NestAccessDemo.Vault vault) throws Exception {
        Field field = NestAccessDemo.Vault.class
                .getDeclaredField("secret");
        Method method = NestAccessDemo.Vault.class
                .getDeclaredMethod("reveal");

        System.out.println("other.field.canAccess="
                + field.canAccess(vault));
        System.out.println("other.method.canAccess="
                + method.canAccess(vault));

        try {
            field.get(vault);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("other.field=IllegalAccessException");
        }

        try {
            method.invoke(vault);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("other.method=IllegalAccessException");
        }
    }

    static void inspectAfterOverride(NestAccessDemo.Vault vault)
            throws Exception {
        // Create a fresh Field so the initial verification is not skewed.
        Field field = NestAccessDemo.Vault.class
                .getDeclaredField("secret");

        // Both top-level classes in the example are in the same unnamed module.
        boolean opened = field.trySetAccessible();
        System.out.println("other.override.enabled=" + opened);
        if (opened) {
            System.out.println("other.override.canAccess="
                    + field.canAccess(vault));
            System.out.println("other.override.value=" + field.get(vault));
        }
    }
}
```

Run in a standard classpath environment:

```bash
javac NestAccessDemo.java
java NestAccessDemo
```

Expected output:

```text
nest.host=NestAccessDemo
same.nest=true
other.nest=false
nest.field.canAccess=true
nest.method.canAccess=true
nest.field.value=sample-value
nest.method.value=revealed:sample-value
other.field.canAccess=false
other.method.canAccess=false
other.field=IllegalAccessException
other.method=IllegalAccessException
other.override.enabled=true
other.override.canAccess=true
other.override.value=sample-value
```

### What Has Been Proven?

- **Same target:** `Vault` is created once and passed to both `NestReader` and `IndependentReader`.
- **Same members:** Both look up the `secret` field and `reveal` method, with no difference in name or signature.
- **Different callers:** `NestReader` is a nestmate of `Vault`; `IndependentReader` is not a nestmate. The `canAccess` results therefore differ.
- **Actual behavior tested:** `field.get` and `method.invoke` from `NestReader` succeed, while both calls from `IndependentReader` throw `IllegalAccessException`.
- **Override separated:** `trySetAccessible` is only tested after verifying default permissions, using a fresh `Field`. Enabling the override **does not alter** the `isNestmateOf` result.

The `other.override.enabled=true` output above assumes the exact running conditions described: the classes are compiled into the same unnamed module on the classpath. Do not extrapolate that result to classes belonging to two different named modules.

The string `sample-value` is dummy data only. In real projects, do not log real secrets or tokens to prove reflection access.

## 5. Why Does Each Caller Need Its Own Test?

Reflection uses information about **the class performing the operation**. When running the example from `main`:

```text
main()
  |
  +--> NestReader.inspect(vault)
  |       |
  |       +--> Field.canAccess(vault) / Field.get(vault)
  |             Direct caller: NestReader (same nest)
  |
  +--> IndependentReader.inspect(vault)
          |
          +--> Field.canAccess(vault) / Field.get(vault)
                Direct caller: IndependentReader (different nest)
```

If you changed the program so both classes called into a `ReflectionUtility.readField(...)`, the actual access check would occur inside **`ReflectionUtility`**. Then the measurement would no longer reflect the permissions of each original requesting class. Therefore, to verify nest boundaries, place `field.get` or `method.invoke` **directly inside the caller classes being compared**.

On the other hand, if you pass the same `Field` object that successfully enabled override to another caller, the override state belonging to that **reflection object** can change the access outcome. To verify **default** permissions, each caller should retrieve a fresh `Field` or `Method` without calling `setAccessible`/`trySetAccessible` beforehand.

## 6. Nestmates Differ from Module-Based Access Opening

The `trySetAccessible()` mechanism lets you request **suppression of normal Java permission checks** when API/JPMS conditions allow. It does not turn two classes into nestmates.

On modern JDKs:

- Within the same module, requesting deep access to a member via reflection is usually permitted under `AccessibleObject` rules. The classpath example above belongs to the same unnamed module, so `trySetAccessible()` returns `true`.
- When the caller belongs to **another module**, a package being `exports`ed does not mean private members in the package are opened for reflection.
- An appropriately `opens`ed package can permit another module to perform deep reflection. `setAccessible(true)` can throw `InaccessibleObjectException` if the request is unpermitted; `trySetAccessible()` indicates failure with `false` in those situations.
- Succeeding after enabling an override only confirms the access-opening mechanism for that reflection object and current context; it **does not confirm** that the caller has a nest relationship with the target class.

Module configuration example:

```java
module business.model {
    exports com.example.model;
    // Allow module inspection.tool deep access if there is a valid need:
    opens com.example.model to inspection.tool;
}
```

`exports` governs the ability to use public APIs under module conditions; `opens` permits deep reflective access to the package within the declared scope. When developing a framework, clarify module requirements in the configuration contract rather than assuming every private member can always be opened.

**Warning about the permission model:** Private access via nests is not a switch you can flip with reflection. `Class.isNestmateOf` reports a JVM-determined relationship; `trySetAccessible` affects access checking on a specific `AccessibleObject` instance.

## 7. Accurately Classifying Verification Errors

A reflection access test should distinguish which layer raised the error:

| Observation | Error / Trait | Interpretation |
| --- | --- | --- |
| Declared field not found | `NoSuchFieldException` at `getDeclaredField` | Name or declaring class mismatch |
| Method with matching signature not found | `NoSuchMethodException` at `getDeclaredMethod` | Name or parameter type list mismatch |
| Metadata present yet caller lacks permission | `IllegalAccessException` at `Field.get`/`Method.invoke` | Access check disallows the operation |
| Null or wrong-type receiver for an instance member | May be `NullPointerException`/`IllegalArgumentException` depending on operation | Wrong argument or call state, not a nest relationship issue |
| Method invoked then threw an exception itself | `InvocationTargetException` at `Method.invoke` | Inspect `getCause()` to see the error from the method body |
| Deep access request via `setAccessible(true)` rejected by JPMS | `InaccessibleObjectException` | Package/module does not permit opening access as requested |
| `trySetAccessible()` request denied | Returns `false` | Caller cannot enable override in the evaluated context |

**Do not confuse `InvocationTargetException` with `IllegalAccessException`.** If a reflective method is permitted and invoked yet its body throws `IllegalStateException`, `invoke` wraps that cause in `InvocationTargetException`. Conversely, when permission to invoke the method is absent, `IllegalAccessException` occurs at the reflection layer before the method body runs.

A caller that is a nestmate can still pass the wrong receiver, look up a nonexistent member, or invoke a method with an internal bug. The nest relationship only resolves the **permission** part, without waiving other validity conditions.

### `final` Fields Also Need Their Own Contract

In the `Vault` example, `secret` is declared `private final`. Reading via `Field.get` when the caller has sufficient permission is one case; writing back via `Field.set` is a different case with specific restrictions, especially for `final` fields. Do not extrapolate "can read private" into "permitted to mutate any private final field". Good practice is setting immutable data via constructors/factories with clear contracts.

## 8. How to Plan Tests by Caller

For the same private instance field of a public class in the described environment:

| Caller | Relationship to Target | `canAccess` Before Override | `Field.get` Before Override |
| --- | --- | --- | --- |
| Class declaring member | Same class | `true` | Succeeds |
| A nested class in the same nest | Nestmate | `true` | Succeeds |
| Another top-level class, same package | Different nest | `false` | `IllegalAccessException` |
| Another top-level class, same module | Different nest | `false` | `IllegalAccessException` |
| Caller in another named module, package exported only | Different nest | `false` for private | `IllegalAccessException` |

The table assumes a valid receiver and a fresh `Field` without override enabled. These are specific cases for a **private instance field**. Do not mechanically apply this table to public/protected/static members or cases with other access rights.

When writing a test report, record: JDK version, member declaring class, actual caller class invoking reflection, `isNestmateOf` relationship, receiver, member kind, `canAccess` result, override state, `get`/`invoke` result, and exception cause if any. Do not log real private values. You can obtain the actual JDK version via `Runtime.version()`.

## 9. Exercises with Solutions

**Exercise 1 — Is the same package enough?** `User` has `private String passwordHash`, and `Audit` is another top-level class in the same package. `Audit` finds the `Field` via `getDeclaredField`. Does it have default permission to call `field.get(user)`?

No. Metadata can be found, yet private members are not automatically opened to another top-level class just for sharing a package. When not in the same nest and without override enabled, reading fails due to access permissions.

**Exercise 2 — Where is the caller located?** `Outer.Reader` reads a private field of `Outer.Target` and returns the string to `ExternalTool`. Does `ExternalTool` have the same permission to call `Field.get` directly?

No. `Field.get` in the first check executed inside `Outer.Reader`, which is a nestmate. Moving that exact call to `ExternalTool` changes the caller evaluated for access.

**Exercise 3 — Does `trySetAccessible` change the nest?** `IndependentReader` enables override successfully and reads the field. Afterward, does `Vault.class.isNestmateOf(IndependentReader.class)` change to `true`?

No. Override does not alter the nest relationship determined by the JVM.

**Exercise 4 — Export and opens.** A named module `exports com.example.model` without `opens`ing that package to the inspecting module. Does the inspecting module have permission to use `trySetAccessible()` to read a private field of a public class?

Not by default. `exports` is not a license for deep reflection into private members. Module relationships and package-opening conditions must be evaluated.

**Exercise 5 — Which exception?** The caller is a nestmate and `Method.invoke` throws `InvocationTargetException` with cause `IllegalStateException`. Did private access fail?

No. The method was invoked and the method body threw an error. Read `getCause()` for the reason; missing permission at the reflective invocation layer typically yields `IllegalAccessException`.

## 10. Remember

1. Nestmates can access each other's private members under modern Java rules; same package or same `.java` file does not mean same nest.
2. `getDeclaredField` and `getDeclaredMethod` find metadata; they do not confirm permission to read or invoke members.
3. `canAccess` and `Field.get`/`Method.invoke` evaluate the context of **the caller performing the operation**; two different callers can receive different results.
4. `getNestHost`, `getNestMembers`, and `isNestmateOf` help verify JVM-determined nest relationships.
5. `trySetAccessible` requests suppressing access checks for a single reflection object; it does not create a nest relationship and remains subject to JPMS limits.
6. Distinguish metadata errors, access permission errors, invalid receivers, and exceptions thrown by the invoked method itself.
7. To conclude with certainty, test each caller individually on the exact JDK/module in use, keeping evidence of member, receiver, and override state.

Understanding private access boundaries within nests helps design accurate reflection tests, preserves Java encapsulation, and avoids relying on obsolete behaviors on modern JDKs.
