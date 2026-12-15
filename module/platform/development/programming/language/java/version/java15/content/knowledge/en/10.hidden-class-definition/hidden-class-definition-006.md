# Java 15 — Returned `Lookup` and `lookupClass()` of the Newly Created Hidden Class

## 1. Objective and Problem to Understand

Since Java 15, the `MethodHandles.Lookup.defineHiddenClass(...)` API allows defining a **hidden class** from classfile bytes. An easily confused detail is that **the return value is not `Class<?>`**, nor is it a `MethodHandle`: the method returns a **new `MethodHandles.Lookup`**, whose **lookup class is the newly defined hidden class itself**.

This lesson focuses on answering five questions:

1. Where do the calling class's initial `Lookup` and the `Lookup` returned by `defineHiddenClass(...)` differ?
2. What do you get by calling `returnedLookup.lookupClass()`, and why must you retain that `Class<?>`?
3. How do you use the returned `Lookup` to obtain constructor/method handles, even when members of the hidden class are `private`?
4. What misunderstandings commonly occur with `lookupClass()`, `getClass()`, `Class.forName(...)`, and access contexts?
5. How do the `initialize` parameter, `lookupModes`, and passing a privileged `Lookup` affect runtime code-generation frameworks?

The core APIs remain supported in modern JDKs without needing preview features. Practical examples can be compiled with `--release 15` or `--release 17` depending on additional APIs used.

## 2. Three Different Objects: `host Lookup`, `returned Lookup`, and `Class<?>`

Consider the illustrative snippet inside **a method**:

~~~java
MethodHandles.Lookup host = MethodHandles.lookup();
MethodHandles.Lookup generated =
        host.defineHiddenClass(classFileBytes, true);
Class<?> hiddenType = generated.lookupClass();
~~~

In this snippet, `classFileBytes` is a `byte[]` containing a valid classfile whose package matches `host.lookupClass()`. Meaning of each variable:

| Value | Java type | Represents | What to remember |
| --- | --- | --- | --- |
| `host` | `MethodHandles.Lookup` | Lookup context and access privileges of the **calling class** | `host.lookupClass()` remains the calling class |
| `generated` | `MethodHandles.Lookup` | Lookup context of the **new hidden class** | `generated.lookupClass()` returns the newly created hidden class |
| `hiddenType` | `Class<?>` | Class object representing the **specific hidden class definition** | Can be passed to `findConstructor`, `findVirtual`, reflection, `isHidden()` checks |
| `instance` (if created later) | Object implementing an interface/superclass | An instance of the hidden class | `instance.getClass() == hiddenType` if properly created from that class |

`MethodHandles.lookup()` operates based on the calling class's context and returns a `Lookup` with corresponding privileges. `defineHiddenClass(...)` uses that context to define a new class and then **returns a new `Lookup`**. The call **does not mutate `host` into `generated`** and does not alter `host.lookupClass()`.

**`Lookup.lookupClass()` is not `Object.getClass()`**:

~~~java
Class<?> lookedUp = generated.lookupClass(); // hidden class
Class<?> lookupType = generated.getClass();  // MethodHandles.Lookup.class
~~~

The snippet above is illustrative inside a method. `lookupClass()` states **which class is the context for member lookups**; `getClass()` states **what Java type the `generated` object itself is**. If you mistakenly call `getClass()` and pass it to `findConstructor(...)`, you are operating on `MethodHandles.Lookup` instead of the newly created hidden class.

### 2.1. Relationship Diagram

~~~text
MethodHandles.lookup()
          |
          v
host Lookup
lookupClass() = Host.class
          |
          | defineHiddenClass(classfileBytes, initialize, options...)
          v
returned Lookup (a new Lookup)
lookupClass() = HiddenClass<?> (Class.isHidden() == true)
          |
          +--> findConstructor(hiddenType, ...)
          |          |
          |          v
          |      MethodHandle --> instance
          |
          +--> findVirtual(hiddenType, "methodName", ...)
          |          |
          |          v
          |      MethodHandle --> invoke member
          |
          +--> lookupClass() --> specific Class<?> of hidden class
~~~

You can also define **multiple hidden classes** from `host`. Each definition returns a `Lookup` for **that specific new class**. If the same bytecode array is defined twice, the two resulting `Class<?>` objects are **two distinct definitions**; do not infer from the source bytecode name that they must be identical.

## 3. Contract of `defineHiddenClass(...)` and `lookupClass()`

Core API signature:

~~~java
MethodHandles.Lookup defineHiddenClass(
        byte[] bytes,
        boolean initialize,
        MethodHandles.Lookup.ClassOption... options)
        throws IllegalAccessException
~~~

This is an **illustrative signature**; the method belongs to `MethodHandles.Lookup`, not a standalone function to copy verbatim into a Java file.

| Parameter / return value | Meaning |
| --- | --- |
| `bytes` | Bytecode following the JVM classfile structure; must be valid, have a runtime-supported version, and describe a class in the same package as the lookup class |
| `initialize` | `true` asks the JVM to initialize the hidden class during definition; `false` allows deferring until initialization is needed |
| `options` | Options such as `NESTMATE` or `STRONG` when required by design |
| Return value | A **new `Lookup`** whose `lookupClass()` context is the newly defined hidden class |

In modern JDKs, the returned `Lookup` has **original access** and **full privilege access** for the new hidden class. That enables a framework to use `returnedLookup.findConstructor(...)`, `findVirtual(...)`, or `findStatic(...)` to create method handles with access checks anchored on the **hidden class**. It **does not grant unrestricted access to every class/module in the JVM**.

`lookupClass()` returns a `Class<?>`, without needing to cast by the hidden class's name. It is a **real class object**, usable as:

~~~java
Class<?> type = generated.lookupClass();
boolean hidden = type.isHidden();
ClassLoader loader = type.getClassLoader();
~~~

This is an illustrative snippet inside a method, with `generated` being a successfully defined lookup. The `ClassLoader` and runtime package/module of the hidden class follow rules tied to the original lookup class; having a defining loader **does not turn the hidden class into a class lookupable by name through the loader**.

### 3.1. Privilege Conditions When Defining

`defineHiddenClass(...)` requires `host` to have **full privilege access** and the bytecode to be permitted for definition in the corresponding module/package. For instance:

- `MethodHandles.lookup()`, when called in your own class, normally produces a `Lookup` suitable for defining a hidden class in that class's package.
- `MethodHandles.publicLookup()` only has public access rights within its limits and **lacks sufficient privileges** to define a hidden class.
- Bytecode merely declaring a class name in another package will not bypass access checks; the API validates the package and classfile structure.

Errors can arise during definition, linking, initialization, or handle usage: `IllegalAccessException` for insufficient privileges, `IllegalArgumentException` for a different package, `ClassFormatError` / `VerifyError` for an invalid classfile, `UnsupportedClassVersionError` for an unsupported classfile version, and other linking errors. Avoid catching `Throwable` broadly and ignoring it; record diagnostically useful causes without leaking sensitive data.

## 4. Runnable Example: Getting the Returned `Lookup`, Finding a Private Constructor and Private Method

To focus on the `Lookup` API rather than writing a bytecode generator from scratch, the program below **reads the `.class` file of a nested class just produced by `javac`**. This is a way to demonstrate the mechanism; in real frameworks, bytes typically come from a runtime bytecode generator.

Save the entirety as **`LookupReturnDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.function.IntUnaryOperator;

public class LookupReturnDemo {
    public static final class Code implements IntUnaryOperator {
        private final int offset;

        private Code(int offset) {
            this.offset = offset;
        }

        @Override
        public int applyAsInt(int value) {
            return value + offset;
        }

        private String describe() {
            return "offset=" + offset;
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes;
        try (InputStream input = LookupReturnDemo.class
                .getResourceAsStream("LookupReturnDemo$Code.class")) {
            if (input == null) {
                throw new IllegalStateException("No class bytes");
            }
            bytes = input.readAllBytes();
        }

        MethodHandles.Lookup host = MethodHandles.lookup();
        MethodHandles.Lookup generated =
                host.defineHiddenClass(bytes, true);
        Class<?> actualClass = generated.lookupClass();

        System.out.println("hostIsHost=" +
                (host.lookupClass() == LookupReturnDemo.class));
        System.out.println("generatedIsHidden=" + actualClass.isHidden());
        System.out.println("differentFromNamed=" +
                (actualClass != Code.class));
        System.out.println("generatedFullPrivilege=" +
                generated.hasFullPrivilegeAccess());

        MethodHandle constructor = generated.findConstructor(
                actualClass, MethodType.methodType(void.class, int.class));
        IntUnaryOperator instance =
                (IntUnaryOperator) constructor.invoke(7);
        MethodHandle describe = generated.findVirtual(
                actualClass, "describe",
                MethodType.methodType(String.class));

        System.out.println("result=" + instance.applyAsInt(35));
        System.out.println("private=" + (String) describe.invoke(instance));
        System.out.println("instanceIsGenerated=" +
                (instance.getClass() == actualClass));

        try {
            host.findVirtual(actualClass, "describe",
                    MethodType.methodType(String.class));
            System.out.println("hostCanAccessPrivate=true");
        } catch (IllegalAccessException expected) {
            System.out.println("hostCanAccessPrivate=false");
        }

        try {
            Class.forName(actualClass.getName());
            System.out.println("foundByName=true");
        } catch (ClassNotFoundException expected) {
            System.out.println("foundByName=false");
        }
    }
}
~~~

Compile and run on a JDK supporting `--release 15`:

~~~bash
javac --release 15 LookupReturnDemo.java
java LookupReturnDemo
~~~

**Verified exact stdout:**

~~~text
hostIsHost=true
generatedIsHidden=true
differentFromNamed=true
generatedFullPrivilege=true
result=42
private=offset=7
instanceIsGenerated=true
hostCanAccessPrivate=false
foundByName=false
~~~

### 4.1. Reading the Output Step by Step

**`hostIsHost=true`:** After creating the hidden class, `host.lookupClass()` **is still** `LookupReturnDemo.class`. `host` did not have its target class changed.

**`generatedIsHidden=true`:** `generated.lookupClass()` returns the newly created class; `Class.isHidden()` properly returns `true`.

**`differentFromNamed=true`:** The named `Code.class` compiled by `javac` and the hidden class created by `defineHiddenClass(...)` are **two different classes**, even though the hidden class was built from the same original bytes of `Code`.

**`generatedFullPrivilege=true`:** The returned `Lookup` has full privilege in the context of the new hidden class, so it can obtain handles to `private` members of that class itself.

**`result=42`:** `generated.findConstructor(actualClass, MethodType.methodType(void.class, int.class))` creates a method handle to the `private Code(int)` constructor of the hidden class. Calling the handle with `7` creates an instance, after which `applyAsInt(35)` returns `42`.

**`private=offset=7`:** `generated.findVirtual(actualClass, "describe", MethodType.methodType(String.class))` looks up the `private` method on the hidden class. `describe.invoke(instance)` succeeds because the handle was created in the **privileged context of the returned Lookup**.

**`instanceIsGenerated=true`:** The value of `instance.getClass()` is `actualClass`. Any code holding the instance can use the known `IntUnaryOperator` interface without needing the hidden class's name.

**`hostCanAccessPrivate=false`:** The `host` context is the calling class. By default, a hidden class is not added to the calling class's nest; hence `host.findVirtual(...)` to a `private` member of the hidden class is denied. This is crucial proof that **the original Lookup and the returned Lookup have different privilege contexts**. If a framework needs the hidden class to share a nest, it must explicitly decide whether to use `ClassOption.NESTMATE`; do not assume the two contexts are identical by default.

**`foundByName=false`:** `Class.forName(actualClass.getName())` cannot locate the hidden class. The name returned by `getName()` is not an ordinary binary name usable for direct linking. Therefore, keep the `Class<?>`, `Lookup`, or `MethodHandle` obtained upon creation.

### 4.2. Why Use `findConstructor` Instead of Casting to `(Code)`?

The hidden class created from `Code`'s classfile bytes is **not identical** to `LookupReturnDemo.Code` loaded normally by `javac`. Casting a hidden class instance directly to `Code` is wrong in type identity. The example uses **`IntUnaryOperator`** as a public contract that both types implement, then uses the handle to instantiate the object.

A framework can also define its own interface, such as `GeneratedOperation`, and return values of that interface to business logic. This keeps a clean boundary: generated code handles runtime details, while callers rely on a stable contract.

## 5. `lookupClass()` Does Not Initialize the Class: Role of `initialize`

Defining a class, obtaining a `Lookup`, and calling `lookupClass()` is not the same as **executing the static initializer**. The `initialize` parameter of `defineHiddenClass(bytes, initialize)` decides whether to proactively request immediate initialization. When `initialize=false`, the class is defined and linked, yet may initialize only upon first use per Java rules.

Save standalone file **`LookupInitializationDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class LookupInitializationDemo {
    public static class Generated {
        static {
            System.out.println("generated initialized");
        }

        public static String message() {
            return "ready";
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes;
        try (InputStream in = LookupInitializationDemo.class
                .getResourceAsStream(
                        "LookupInitializationDemo$Generated.class")) {
            if (in == null) {
                throw new IllegalStateException("No bytecode");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup generatedLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, false);
        Class<?> generatedType = generatedLookup.lookupClass();

        System.out.println("lookup returned");
        System.out.println("isHidden=" + generatedType.isHidden());

        MethodHandle message = generatedLookup.findStatic(
                generatedType, "message",
                MethodType.methodType(String.class));

        System.out.println("method handle ready");
        System.out.println("message=" + (String) message.invoke());
    }
}
~~~

~~~bash
javac --release 15 LookupInitializationDemo.java
java LookupInitializationDemo
~~~

**Exact stdout:**

~~~text
lookup returned
isHidden=true
method handle ready
generated initialized
message=ready
~~~

Calling `generatedLookup.lookupClass()` and creating a handle to `message` did not yet require the initializer to run. When actually invoking the static method via the handle, the JVM initializes the class and prints `generated initialized` before returning `"ready"`. If you change `defineHiddenClass(bytes, false)` to `defineHiddenClass(bytes, true)`, the hidden class's initializer runs during the definition step, before the `lookup returned` line.

**Practical point:** `lookupClass()` retrieves the `Class<?>` object for the Lookup's context; it **is not a constructor invocation** and does not create an instance on its own. This matters for classes with expensive static initialization or side effects.

## 6. The Returned Lookup Is a Privileged Capability: `lookupModes()` and Privilege Reduction

A `Lookup` is not merely a "pointer to a class". It also records the **privileges used to look up members**. Two lookups with the same `lookupClass()` can still **differ in `lookupModes()`**, and thus differ in their ability to obtain handles to `private` methods, fields, or constructors.

In modern JDKs:

- `hasFullPrivilegeAccess()` indicates whether the lookup has full access privileges per the API.
- `lookupModes()` returns a bitmask of currently permitted access modes.
- `dropLookupMode(int)` creates a **new, more restricted Lookup**, without mutating the original lookup.
- `MethodHandles.publicLookup()` is only for permitted public access, insufficient for calling `defineHiddenClass`.
- The `MethodHandles.Lookup.ORIGINAL` bit has been present in the API since **Java 16**; do not use this constant when targeting `--release 15` compilation compatibility. This is distinct from the existence of a **returned Lookup having original access**, which has been part of the hidden class definition mechanism since Java 15.

The example below uses `Lookup.ORIGINAL`, so **compile with Java 17+**. Save **`LookupPrivilegeDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class LookupPrivilegeDemo {
    public static class Generated {
        private static String secret() {
            return "private";
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes;
        try (InputStream in = LookupPrivilegeDemo.class
                .getResourceAsStream(
                        "LookupPrivilegeDemo$Generated.class")) {
            if (in == null) {
                throw new IllegalStateException("No bytes");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup host = MethodHandles.lookup();
        MethodHandles.Lookup generated =
                host.defineHiddenClass(bytes, false);
        Class<?> type = generated.lookupClass();
        MethodHandles.Lookup restricted =
                generated.dropLookupMode(MethodHandles.Lookup.PRIVATE);

        System.out.println("generatedOriginalAccess=" +
                ((generated.lookupModes()
                        & MethodHandles.Lookup.ORIGINAL) != 0));
        System.out.println("restrictedTargetsHidden=" +
                (restricted.lookupClass() == type));
        System.out.println("restrictedFullPrivilege=" +
                restricted.hasFullPrivilegeAccess());

        try {
            restricted.findStatic(
                    type, "secret",
                    MethodType.methodType(String.class));
            System.out.println("restrictedCanCallPrivate=true");
        } catch (IllegalAccessException expected) {
            System.out.println("restrictedCanCallPrivate=false");
        }

        System.out.println("originalCanCallPrivate=" +
                (String) generated.findStatic(
                        type, "secret",
                        MethodType.methodType(String.class)).invoke());

        try {
            MethodHandles.publicLookup()
                    .defineHiddenClass(bytes, false);
            System.out.println("publicLookupCanDefine=true");
        } catch (IllegalAccessException expected) {
            System.out.println("publicLookupCanDefine=false");
        }
    }
}
~~~

~~~bash
javac --release 17 LookupPrivilegeDemo.java
java LookupPrivilegeDemo
~~~

**Exact stdout:**

~~~text
generatedOriginalAccess=true
restrictedTargetsHidden=true
restrictedFullPrivilege=false
restrictedCanCallPrivate=false
originalCanCallPrivate=private
publicLookupCanDefine=false
~~~

### 6.1. Interpreting the Privilege Results

- `generatedOriginalAccess=true`: the returned Lookup has the `ORIGINAL` bit per the Java 17+ API; this is part of full privilege access.
- `restrictedTargetsHidden=true`: reducing privileges via `dropLookupMode(PRIVATE)` retains the **same lookup class**. `lookupClass()` alone does not tell the whole privilege story.
- `restrictedFullPrivilege=false` and `restrictedCanCallPrivate=false`: the restricted lookup can no longer be used to look up `private` methods.
- `originalCanCallPrivate=private`: the original `generated` lookup **was not mutated**, and can still access the hidden class's `private` method via a method handle.
- `publicLookupCanDefine=false`: public lookup lacks the full privilege access required by `defineHiddenClass(...)`.

**Design principle:** do not pass a privileged returned Lookup to untrusted plugins or code. If another component only needs to run a specific behavior, prefer returning an **interface instance** or an appropriately access-checked handle. Sharing an entire Lookup may grant further ability to create handles to members the recipient should not access.

## 7. `lookupClass()` Does Not Help Look Up Hidden Classes by Name

Every hidden class still has a `Class<?>` and can have `getName()` called on it. However, a hidden class's name includes a JVM-generated suffix and is **not a valid binary name** to pass into `Class.forName(...)`. There is no stable naming scheme you can save in a database and use to locate the hidden class again via a loader in a later run.

Comparing tasks:

| Task to perform | Proper approach |
| --- | --- |
| Get the Java type of the newly defined hidden class | `Class<?> type = returnedLookup.lookupClass()` |
| Check whether the created class is a hidden class | `type.isHidden()` |
| Create an instance via an accessible constructor | `returnedLookup.findConstructor(type, MethodType.methodType(void.class, ...))` then invoke the handle |
| Find a `private` method of the hidden class | `returnedLookup.findVirtual(...)` / `findStatic(...)` with the exact name and `MethodType` |
| Use an object of a class with no public name | Expose via an interface/superclass or a known method handle |
| Identify cached generated code | A stable logical key of the expression/configuration plus version metadata |
| Look up the hidden class again via `Class.forName(type.getName())` | **Unsupported** |

If the same bytes are defined twice, do not expect to get the "same class" so instances can be cast interchangeably as a concrete type. Instances can be handled via a shared interface, yet the two created `Class<?>` objects have distinct identities. Account for this before a framework designs caching, serialization, registries, and cross-module call paths.

## 8. Using the Returned Lookup in a Runtime Code-Generation Framework

A typical framework follows a pipeline:

1. **Define a stable contract:** an interface or method signature that external application code will use.
2. **Generate bytecode at runtime:** possibly from templates, expressions, proxies, bytecode compilers, or specialized tools. `defineHiddenClass` **does not accept Java source text**.
3. **Obtain an appropriate Lookup:** a full-privilege lookup of a host class in the target package/module. The classfile must match the lookup class's package and JVM version.
4. **Define and retain the result:**

   ~~~java
   MethodHandles.Lookup returned =
           ownerLookup.defineHiddenClass(bytes, false);
   Class<?> generatedType = returned.lookupClass();
   ~~~

   This snippet is illustrative: `ownerLookup` and `bytes` are prepared beforehand by a trusted runtime component.

5. **Look up members via the returned Lookup:** obtain handles for the needed constructors/methods. Ensure the `MethodType` is exact, such as `void.class` in constructor descriptors and matching constructor parameter types.
6. **Provide the contract to the client:** return an instance via an interface or an agreed-upon method handle. If the client is not trusted, do not expose a returned Lookup carrying more privileges than needed.
7. **Manage cache and lifecycle:** a hidden class can unload when no longer reachable if `STRONG` is not chosen. However, retaining `Class<?>`, method handles, Lookups, instances, or caches can extend its lifetime. The JVM does not promise fixed unloading timing.

### 8.1. Defining Once and Reusing

For example, if the expression `x -> x + 7` appears many times, a framework normally does not need to call `defineHiddenClass(...)` on every request. It can cache a **factory/handle** by an immutable key derived from the expression and configuration. Maintaining caches requires policies for size, lifetime, and eviction so class metadata does not accumulate. Do not use the hidden class's dynamic name as a key because it is not a stable business identity.

### 8.2. When Is `ClassOption.NESTMATE` Needed?

The `NESTMATE` option lets the hidden class join the original lookup class's nest so it can access appropriate private members under JVM rules. However, it **is not required** for the returned Lookup to access `private` methods **of the hidden class itself**, as `LookupReturnDemo` proved.

Distinguish:

- **Returned Lookup accessing private members of the hidden class:** possible because the lookup has the context/privileges of the new hidden class.
- **Hidden class accessing private members of the host or host accessing private members of the hidden class:** requires checking nest relationships and privileges; `NESTMATE` applies when the design intends the two classes to share a nest.
- **Public lookup accessing arbitrary private members in a package:** not permitted.

These are three separate access-control questions. Do not add `NESTMATE` as a generic "bug-fix flag" for any `IllegalAccessException`.

## 9. Common Mistakes and How to Diagnose Them

**Mistake 1 — Assuming `defineHiddenClass` directly returns `Class<?>`.**  
Incorrect; it returns `MethodHandles.Lookup`. Retrieve `Class<?>` via `returnedLookup.lookupClass()`. This lets you immediately use appropriate privileges to find members after definition.

**Mistake 2 — Calling `returnedLookup.getClass()` to get the hidden class.**  
`getClass()` returns the class of the **Lookup object**. Call `lookupClass()`, without dropping the word "lookup".

**Mistake 3 — Calling `host.lookupClass()` after definition and thinking it is the hidden class.**  
The host Lookup does not mutate its context. The `returned` variable holds the hidden class's lookup; verify with `isHidden()`.

**Mistake 4 — Calling `host.findVirtual(hiddenType, privateMethod, ...)` and being surprised it is rejected.**  
Privileges depend on the **Lookup being used**. In the example, the host is not in the hidden class's nest by default and cannot look up its private member; the returned Lookup can.

**Mistake 5 — Converting bytecode into a hidden class and expecting to cast instances to the original named type.**  
The newly defined hidden class is a **different type**, even with identical classfile bytes. Use a shared interface/superclass or handles.

**Mistake 6 — Saving `type.getName()` and calling `Class.forName(...)` later.**  
Hidden classes have no binary name lookupable by name like ordinary classes. Retain the `Class<?>` or handle within the framework's lifecycle.

**Mistake 7 — Thinking `lookupClass()` also runs the static initializer.**  
It only retrieves the Class object. With `initialize=false`, the initializer can run when invoking a static method via a handle or when the JVM needs initialization under normal rules.

**Mistake 8 — Checking only `lookupClass()` while forgetting `lookupModes()`.**  
Two Lookups on the same class can have different privileges. `dropLookupMode(PRIVATE)` reduces privileges while leaving the original Lookup unmodified.

**Mistake 9 — Looking up a constructor with the wrong `MethodType`.**  
`findConstructor` takes a `MethodType` with **return type `void.class`**, plus the constructor's parameter list. Wrong signatures lead to lookup errors such as `NoSuchMethodException`.

**Mistake 10 — Assuming `publicLookup()` can define hidden classes too.**  
`defineHiddenClass` requires full privilege access. Public lookup lacks sufficient privileges, as confirmed by the third example.

**Mistake 11 — Reading bytecode from the wrong package or version.**  
The classfile must be valid, have a JVM-supported version, and be in the same package as the lookup class. Ensure the generator produces proper classfiles rather than "fixing" it by opening unnecessary permissions.

**Mistake 12 — Treating "hidden" as a sandbox mechanism.**  
No. Hidden classes still execute bytecode with the capabilities of the current program; do not run bytecode from untrusted sources merely because it cannot be looked up by name.

## 10. Code Review Checklist When Using the Returned Lookup

- [ ] `MethodHandles.lookup()` or a valid lookup is obtained from a class/package holding the required privileges.
- [ ] Bytecode comes from a trusted source and the classfile has the right version and same package.
- [ ] `defineHiddenClass(...)` is assigned to a **`MethodHandles.Lookup` variable**, not confused with `Class<?>`.
- [ ] `Class<?> hiddenType = returned.lookupClass()` is retained to look up members.
- [ ] `hiddenType.isHidden()` is verified in framework tests where appropriate.
- [ ] `findConstructor/findVirtual/findStatic` use the **returned Lookup** when the hidden class's privileges are needed.
- [ ] `MethodType` matches the bytecode signature; constructors are described with `void.class`.
- [ ] Nothing relies on the hidden class's `getName()` to find it again via `Class.forName`.
- [ ] Lookup privileges do not leak outside trust boundaries; only necessary instances/handles are exposed.
- [ ] `initialize` is chosen intentionally, especially for classes with static initializers.
- [ ] When reducing privileges with `dropLookupMode`, `lookupModes()`/`hasFullPrivilegeAccess()` are checked appropriately.
- [ ] Caches and handle/Class/Lookup lifetimes are managed; immediate unloading on function exit is not assumed.

## 11. Self-Check and Answers

**Question 1.** What type does `host.defineHiddenClass(bytes, true)` return?  
**Answer:** `MethodHandles.Lookup`; call `lookupClass()` on that Lookup to obtain the `Class<?>` of the newly defined hidden class.

**Question 2.** After creating the hidden class, does `host.lookupClass()` automatically switch to the hidden class?  
**Answer:** No. The original Lookup keeps its own class context; the returned Lookup is a new object whose lookup class is the hidden class.

**Question 3.** Is `generated.getClass() == generated.lookupClass()` true?  
**Answer:** No. The left side is `MethodHandles.Lookup.class`, while the right side is the hidden class.

**Question 4.** Can you obtain a handle to a `private` constructor of a hidden class via the returned Lookup?  
**Answer:** Yes, using `findConstructor(hiddenType, MethodType.methodType(void.class, ...))` and the corresponding privileges. The example instantiated an object via a `private` constructor and returned `result=42`.

**Question 5.** Does `lookupClass()` require running the static initializer?  
**Answer:** No. With `initialize=false`, the example program obtained the Class and MethodHandle first, and the initializer ran only when invoking the static method.

**Question 6.** After `dropLookupMode(PRIVATE)`, does `restricted.lookupClass()` change its target class?  
**Answer:** No. The target class remains the same, but access privileges are reduced; the `private` method can no longer be found in the example.

**Question 7.** Does `Class.forName(hiddenType.getName())` reload that same hidden class?  
**Answer:** No. A hidden class has no binary name usable for that name-based lookup mechanism.

**Question 8.** When is `NESTMATE` needed?  
**Answer:** When the design requires the hidden class to join a nest to permit private access between nestmates per JVM rules; it is not needed merely for the returned Lookup to access private members of the hidden class itself.

**Question 9.** Why should you not pass the returned Lookup to an untrusted plugin?  
**Answer:** A Lookup is a capability granting authority to create method handles to members accessible to that lookup; passing it can grant privileges beyond what the plugin needs.

**Question 10.** Can Java 15 API code use `MethodHandles.Lookup.ORIGINAL` when compiled with `--release 15`?  
**Answer:** No; the `ORIGINAL` constant was added to the API in Java 16. The third example uses `--release 17`. `defineHiddenClass` and `lookupClass()` have existed since Java 15.

## 12. Official References

- [Java SE 26 — `MethodHandles.Lookup.defineHiddenClass`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)): contract of the returned Lookup on the hidden class, privileges, and exceptions.
- [Java SE 26 — `Lookup.lookupClass()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#lookupClass()): class context of a Lookup and its relationship to access checks.
- [Java SE 26 — `Lookup.dropLookupMode()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#dropLookupMode(int)): creating a privilege-restricted lookup without modifying the original lookup.
- [Java SE 26 — `MethodHandles.lookup()` and `publicLookup()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): Lookup sources and privilege-level differences.
- [Java SE 15 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): original API when hidden classes were standardized in Java 15.
- [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): design rationale, hidden classes, and contract with class loaders/JVM.