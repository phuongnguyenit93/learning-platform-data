# Class.forName, ClassLoader.loadClass, and Name Lookup Behavior for Hidden Classes

## 1. Key Point to Understand

Since Java 15, Java supports **hidden classes** through `MethodHandles.Lookup.defineHiddenClass(...)`. A hidden class is a real class defined by the JVM: it can have methods, be instantiated, execute code, and be represented by a `Class<?>` object. However, **a hidden class has no valid *binary name* for name-based class-loading mechanisms to look it up again**.

Direct consequences:

- **`Class.forName(...)` cannot find a hidden class by name.**
- **`ClassLoader.loadClass(...)` also cannot find a hidden class by name.**
- `Class.getName()` still returns a name string for a hidden class, yet that name contains a `/` and **is not a binary name** usable with those two APIs.
- If code already holds the hidden class's `Class<?>` or the `MethodHandles.Lookup` returned at definition time, it can still operate on the class. "Hidden" does not mean the class does not exist or can never be invoked.

This is the behavior specified in current Java APIs, applicable on Java 17+ and newer versions, without relying on legacy techniques or deprecated APIs.

## 2. How Do Ordinary Classes and Hidden Classes Differ?

An ordinary class has a **binary name**, such as `com.example.OrderService` or `com.example.Outer$Nested`. This name is used to look up classes through familiar mechanisms:

```java
Class<?> a = Class.forName("java.lang.String");
Class<?> b = ClassLoader.getSystemClassLoader()
        .loadClass("java.lang.String");
```

Both calls can return `String.class` under normal class-loading conditions.

With a hidden class, the JVM allows defining a class from bytecode **without registering it for lookup via a binary name**. Although a hidden class has an associated class loader, the class loader cannot retrieve the hidden class through normal mechanisms using only a name string.

| Property | Ordinary Class (Named Class) | Hidden Class |
| --- | --- | --- |
| Has a valid binary name | Yes | No |
| `Class.getName()` | Usually returns binary name | Returns form `N + "/" + suffix` |
| `Class.forName(name)` | Can be found given an appropriate loader | Cannot find the hidden class |
| `ClassLoader.loadClass(name)` | Can be found given an appropriate loader | Cannot find the hidden class |
| `Class.isHidden()` | `false` | `true` |
| Has a `Class<?>` object | Yes | Yes |
| Can invoke members via appropriate handle/reflection | Yes | Yes, given privileges and reference |
| `Class.describeConstable()` | Usually has a nominal descriptor when applicable | Returns `Optional.empty()` |

**Note:** The `/` inside a hidden class's name string does not turn it into a resource path or an ordinary JVM class-file name. The string carries a JVM-attached suffix and should not be stored as a stable identifier.

## 3. How Exactly Does `Class.forName` Work?

`Class.forName(String className)` uses the class name to ask the JVM to find/load the class in the class-loader context associated with the caller. For an ordinary class:

```java
Class<?> type = Class.forName("java.util.ArrayList");
```

The result is `ArrayList.class` in a normal class-loading environment. If the name cannot be found, `ClassNotFoundException` is thrown. This single-argument overload can also trigger **class initialization** if the class has not yet been initialized.

The overload specifying the loader and initialization option:

```java
Class<?> type = Class.forName(
        "java.util.ArrayList",
        false,
        Thread.currentThread().getContextClassLoader()
);
```

The `false` argument indicates not to initialize the class during this call. However, it **does not change the rule for hidden classes**: whether you call `Class.forName(name)` or `Class.forName(name, false, loader)`, you still cannot find a hidden class by name.

In addition, `Class.forName(Module module, String name)` is another overload that looks up a class by binary name in the specified module and returns `null` when not found; it likewise does not bypass the "hidden" property.

## 4. How Exactly Does `ClassLoader.loadClass` Work?

`ClassLoader.loadClass(String name)` is the name-based class-loading API in the class-loader hierarchy. It typically checks already-loaded classes and delegates searches before defining a class itself. For an ordinary class, the result can be the corresponding `Class<?>`:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Class<?> type = loader.loadClass("java.util.ArrayList");
```

Ordinary `loadClass` **does not automatically initialize the class**; this distinguishes it from `Class.forName(String)`. Finding a class also depends on the actual class loader used, modules, and relevant access rules.

For a hidden class, **having a `ClassLoader` does not mean it can be looked up by name**. Even when:

```java
hidden.getClassLoader() == NamedType.class.getClassLoader()
```

evaluates to `true`, the call:

```java
loader.loadClass(hidden.getName());
```

still cannot locate the hidden class via name-based loading. The difference lies in *how hidden classes are defined and identified by the JVM*, not simply the absence of a class loader.

## 5. Why Can `Class.getName()` Not Be Reused?

Suppose an ordinary class has binary name `example.Worker`. When defining a hidden class from bytecode with that source name, the JVM may generate a display name matching the pattern:

```text
example.Worker/0x0000...  (illustrative form)
```

Here, `example.Worker` comes from the class file, and the segment after `/` is the suffix attached to the hidden class. **The exact suffix is not guaranteed to be identical across runs or JDKs**; never write unit tests comparing the full name string against a fixed suffix.

In Java, an ordinary class's *binary name* never has the form `N/suffix`. Therefore:

```java
String hiddenName = hidden.getName();
Class<?> again = Class.forName(hiddenName); // ClassNotFoundException
```

This is expected behavior under the API contract, even while `hidden` is a live `Class<?>` reference and the class is actively usable.

`hidden.getCanonicalName()` also returns `null` because hidden classes have no canonical name in the Java language. `hidden.describeConstable()` returns an empty `Optional` because the class cannot be represented by a nominal `ClassDesc` descriptor.

## 6. Creating a Hidden Class and Retaining References via `Lookup`

The current API to create a hidden class is:

```java
MethodHandles.Lookup hiddenLookup = MethodHandles.lookup()
        .defineHiddenClass(
                classBytes,
                true,
                MethodHandles.Lookup.ClassOption.NESTMATE
        );

Class<?> hidden = hiddenLookup.lookupClass();
```

Components:

- `classBytes`: valid class-file bytecode in the same runtime package as an appropriately privileged lookup.
- `true`: asks the JVM to initialize the hidden class during definition.
- `NESTMATE`: adds the hidden class to the same nest as the lookup class when nestmate access rules are needed; omit this option if the scenario does not need it.
- `hiddenLookup`: the returned `Lookup` object whose lookup class is the newly defined hidden class.
- `hiddenLookup.lookupClass()`: returns the `Class<?>` object for later use **without needing to look it up again by name**.

`defineHiddenClass` was introduced in Java 15 and requires a lookup with appropriate privileges. It is not a way for users to pass any arbitrary class name and get back an existing hidden class. The application or framework that defines a hidden class must retain the `Lookup`, `Class<?>`, instance, or method handles it needs to keep using.

## 7. Runnable Java 17+ Example: Comparing Ordinary and Hidden Class Lookup

The example uses an **ordinary nested class** as a bytecode template. After compiling, we read the template's `.class` file and call `defineHiddenClass` to create *a distinct class* from those bytes. This gives us both an ordinary class and a hidden class to observe the difference.

Create the file **`HiddenClassNameLookupDemo.java`**:

```java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HiddenClassNameLookupDemo {
    static class Template {
        static String message() {
            return "hello hidden";
        }
    }

    public static void main(String[] args) throws Throwable {
        Class<?> named = Template.class;
        String resource = "/" + named.getName().replace('.', '/') + ".class";
        byte[] bytes;

        try (InputStream input = named.getResourceAsStream(resource)) {
            if (input == null) {
                throw new IllegalStateException("Missing class bytes: " + resource);
            }
            bytes = input.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup = MethodHandles.lookup()
                .defineHiddenClass(
                        bytes,
                        true,
                        MethodHandles.Lookup.ClassOption.NESTMATE
                );
        Class<?> hidden = hiddenLookup.lookupClass();
        ClassLoader loader = HiddenClassNameLookupDemo.class.getClassLoader();

        System.out.println("namedHidden=" + named.isHidden());
        System.out.println("hidden=" + hidden.isHidden());

        System.out.println("namedViaForName=" +
                (Class.forName(named.getName()) == named));
        System.out.println("namedViaLoader=" +
                (loader.loadClass(named.getName()) == named));
        System.out.println("hiddenNameHasSlash=" +
                hidden.getName().contains("/"));

        try {
            Class.forName(hidden.getName());
            System.out.println("hiddenViaForName=true");
        } catch (ClassNotFoundException ex) {
            System.out.println("hiddenViaForName=false");
        }

        try {
            loader.loadClass(hidden.getName());
            System.out.println("hiddenViaLoader=true");
        } catch (ClassNotFoundException ex) {
            System.out.println("hiddenViaLoader=false");
        }

        System.out.println("sameDefiningLoader=" +
                (hidden.getClassLoader() == named.getClassLoader()));
        System.out.println("hiddenDescribeConstable=" +
                hidden.describeConstable().isPresent());

        MethodHandle handle = hiddenLookup.findStatic(
                hidden, "message", MethodType.methodType(String.class)
        );
        System.out.println("callHidden=" + (String) handle.invokeExact());
    }
}
```

Using JDK **17 or later**, compile normally so the nested class file is also produced, then run:

```bash
javac HiddenClassNameLookupDemo.java
java HiddenClassNameLookupDemo
```

**Exact output** (verified by compiling targeting Java 17 and running on JDK 24):

```text
namedHidden=false
hidden=true
namedViaForName=true
namedViaLoader=true
hiddenNameHasSlash=true
hiddenViaForName=false
hiddenViaLoader=false
sameDefiningLoader=true
hiddenDescribeConstable=false
callHidden=hello hidden
```

### Result Analysis

1. `namedHidden=false`: `Template.class` is an ordinarily compiled and loaded nested class. `hidden=true`: the new class created by `defineHiddenClass` is hidden.
2. `namedViaForName=true` and `namedViaLoader=true`: both APIs find the **ordinary `Template` class** by its binary name.
3. `hiddenNameHasSlash=true`: the name returned by `Class.getName()` for the hidden class contains `/`, showing it is not a valid binary name.
4. `hiddenViaForName=false` and `hiddenViaLoader=false`: both name-based lookups throw `ClassNotFoundException`; the `try/catch` converts those into `false` output.
5. `sameDefiningLoader=true`: the ordinary class and the hidden class share the **same defining class loader**, yet that does not make the hidden class discoverable by name.
6. `hiddenDescribeConstable=false`: `Class.describeConstable()` cannot create a nominal class descriptor for a hidden class.
7. `callHidden=hello hidden`: even though name lookup fails, we can still invoke the hidden class's method through a `MethodHandle` obtained from `hiddenLookup`.

`String resource` locates the `.class` file of the nested `Template` on the classpath. This example is designed to run after **`javac` followed by `java`**, when `HiddenClassNameLookupDemo$Template.class` is present in the output directory. Do not delete the nested class file before running.

The `throws Throwable` clause on `main` is used for the demo program because `MethodHandle.invokeExact` can throw `Throwable`; production applications should use an appropriate exception-handling strategy.

## 8. What Happens If You Try Taking the Part Before `/`?

Sometimes the **substring before `/`** matches the binary name of an ordinary class (such as `Template` in the example). When calling:

```java
String prefix = hidden.getName().split("/")[0];
Class<?> found = Class.forName(prefix);
```

`found` may simply be the **ordinary class**, if the loader can see a class with that binary name. This **does not mean you found the hidden class**: the ordinary class and the hidden class are two distinct classes, even when created from the same source bytecode.

In the example above, `Class.forName(named.getName()) == named` is `true`, whereas `Class.forName(hidden.getName())` fails. Never strip a hidden class's suffix to identify or reconstruct it.

## 9. "Hidden" Does Not Mean "Non-Reflectable" or "Completely Secure"

Hidden classes are designed to restrict **nominal dependencies and name-based lookup** from other classes. They do not automatically create a sealed security boundary:

- Holding `Class<?>`, you can still query `isHidden()`, `getDeclaredMethods()`, `getClassLoader()`, etc., subject to applicable privileges and reflection rules.
- Holding an instance of the hidden class, `instance.getClass()` still returns the hidden class's `Class<?>`.
- Holding a sufficiently privileged `MethodHandles.Lookup`, you can use `findStatic`, `findVirtual`, or suitable handles to invoke members.
- Java access rules and module restrictions remain in effect; hidden classes do not automatically grant access to everything.

Therefore, when a framework defines a hidden class to implement an internal feature, designing a **reference-retention mechanism** for objects that need to be used is more important than trying to look up the class via `Class.forName`.

## 10. Practical Uses and Limits

Some libraries and runtimes use hidden classes for dynamic code generation, lambda implementation support, or temporary execution units. The benefits typically relate to preventing generated classes from becoming public names that external code depends on, and allowing lifecycle-appropriate reclamation independent of the class loader.

However, do not assume that **every** dynamically generated class is a hidden class or that a strange name with `/` suffices to prove hidden status. Use `Class.isHidden()` for accurate checking. For loading plugins by name, reflection from configuration, or classpath scanning based on binary names, design around **ordinary classes discoverable by name** or register `Class<?>`/handles directly within your framework.

A configuration system that persists only the `hidden.getName()` string expecting to call `Class.forName(...)` on a future run to recreate the hidden class will not work: that name is not a loadable identifier key and typically carries a JVM-generated suffix.

## 11. Common Mistakes

1. **Seeing a non-empty `hidden.getName()` and assuming `forName` will find it.** False: a hidden class's `getName()` is not a binary name, so neither name-based loading API finds it.
2. **Seeing `hidden.getClassLoader()` is non-null and assuming `loadClass` can retrieve it.** False: a hidden class has a class loader, yet it is not registered in the binary-name lookup mechanism.
3. **Passing the substring before `/` and concluding you found the hidden class.** If that succeeds, the result may be the ordinary class sharing that prefix; compare `Class<?>` objects to distinguish them.
4. **Trying `Class.forName(name, false, loader)` to bypass the limitation.** The `initialize=false` flag affects initialization only, not hidden-class discovery.
5. **Printing the entire suffix in tests and comparing against a fixed string.** Hidden class suffixes are unstable across runs and JDKs. Assert `isHidden()` and behavior rather than the suffix value.
6. **Assuming "cannot be found by name" means "cannot be invoked."** If you retain `Lookup`, `Class<?>`, a method handle, or a valid instance, the class can still be used.
7. **Using hidden classes as a security barrier.** They do not replace access control; their primary property is disallowing nominal reference by name.
8. **Assuming `ClassLoader.loadClass` and `Class.forName` always have identical initialization behavior.** `Class.forName(String)` can initialize the class; `ClassLoader.loadClass(String)` normally only loads the class without initializing it immediately.

## 12. Retention Checklist

- Was the class defined by `Lookup.defineHiddenClass`? Check `Class.isHidden()`.
- Need to **look it up again from a name string**? `Class.forName`/`ClassLoader.loadClass` do not support hidden classes.
- Already holding the `Lookup` returned at definition time? Use `lookup.lookupClass()` and appropriate `MethodHandle`s.
- Already holding an instance of the hidden class? Use `object.getClass()` to obtain `Class<?>`.
- Writing tests? Watch out for unstable hidden name suffixes; test booleans and behavior rather than literal names.
- Designing a plugin/registry that needs loading by class name? Either store `Class<?>`/handles or use ordinary classes with binary names.

**Technical conclusion:** a hidden class is still an executable class in the JVM, yet it is not identified by a binary name for name-based class-lookup systems to find. This distinction is directly reflected across `isHidden()`, `getName()`, `Class.forName`, `ClassLoader.loadClass`, and `Lookup`.

## Official, Still-Valid References

- [Oracle Java SE 26 — `Class`, Hidden Classes section](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): confirms hidden classes have no binary name and cannot be found by `Class.forName` or `ClassLoader.loadClass`.
- [Oracle Java SE 26 — `MethodHandles.Lookup.defineHiddenClass`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)): signature, lookup requirements, obtaining the hidden class's `Lookup`, and access privileges.
- [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): hidden-class design introduced in Java 15.
- [Oracle Java SE 26 — `ClassLoader.loadClass`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html#loadClass(java.lang.String)): loading ordinary classes by name and exceptions.

The rules above remain the current Java contract. The examples use official APIs from Java 15 and compile with source level Java 17 or higher.
