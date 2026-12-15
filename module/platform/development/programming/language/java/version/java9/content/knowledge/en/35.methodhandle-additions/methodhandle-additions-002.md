# Lookup.defineClass and Package Boundaries

`MethodHandles.Lookup.defineClass(byte[])` was added in Java 9 to define a normal class from existing bytecode. The new class is defined using the **class loader, runtime package, and protection domain of the lookup class**. This is what makes the API useful when generating a class that needs to share the same package as an existing class, including access to package-access types and members.

The package boundary is a mandatory condition of the API: the supplied class file must declare a class name belonging to the same package as the lookup class, and the lookup must have `PACKAGE` privilege. `defineClass()` is not an API for arbitrarily choosing a package, class loader, or protection domain. If the bytecode belongs to a different package, the call is rejected.

## Objectives

- Understand the role of `MethodHandles.Lookup` in defining classes.
- Use `Lookup.defineClass(byte[])` with a valid class file.
- Understand the boundaries between package name, runtime package, and class loader.
- Understand the required `PACKAGE` privilege of the lookup.
- Know how to obtain an appropriate lookup within the same package or via `privateLookupIn()` when module rules permit.
- Distinguish `defineClass()`, `findClass()`, and `ClassLoader.defineClass()`.
- Handle bytecode errors, wrong packages, missing privileges, and duplicate definitions.
- Understand when the class initializer runs and how to manage a lookup as a capability.

## 1. What is Lookup?

`MethodHandles.Lookup` is an object representing the access context of a class. It is used to create method handles, VarHandles, and perform certain privilege-checked class-loading operations.

`MethodHandles.lookup()` is a caller-sensitive method: the lookup class is determined by the class that invoked this method. A lookup created directly inside a class typically has privileges corresponding to the accesses that class can perform in bytecode, including package access and private access of the class itself.

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
System.out.println(lookup.lookupClass().getName());
System.out.println(lookup.lookupModes());
~~~

`lookupClass()` identifies the class that serves as the root for access rights. `lookupModes()` returns a bit mask of the currently held privileges, among which `MethodHandles.Lookup.PACKAGE` is the critical privilege for `defineClass()`.

Do not obtain a lookup from a utility library and assume it represents the package of the class calling the library. If a helper calls `MethodHandles.lookup()` inside the helper itself, the lookup class is that helper. When a class needs to be defined in the caller's package, have the caller create the lookup and pass that lookup to the trusted component.

## 2. What does Lookup.defineClass(byte[]) do?

API:

~~~java
public Class<?> defineClass(byte[] bytes) throws IllegalAccessException
~~~

The method takes a byte array containing a valid class file, defines the class, and returns the corresponding `Class<?>`. By the Java SE 9 contract, the new class is defined with:

- The same class loader as the lookup class.
- The same runtime package as the lookup class.
- The same protection domain as the lookup class.

The class name in the bytecode must belong to the same package as the lookup class. For example, if the lookup class is `com.example.runtime.PluginHost`, a valid class file can be `com.example.runtime.GeneratedPlugin`. A class file named `com.example.other.GeneratedPlugin` is rejected.

~~~java
byte[] classBytes = Files.readAllBytes(Paths.get("GeneratedPlugin.class"));
Class<?> generated = lookup.defineClass(classBytes);
~~~

The method returns a defined class. It does not invoke a constructor and does not run the class initializer at the time `defineClass()` returns.

## 3. Package name and runtime package

In Java code, a package is declared at the top of a source file:

~~~java
package com.example.runtime;
~~~

The package name in the class file must match the package of the lookup class. However, when evaluating access rights at runtime, having the same package name string is not sufficient in all situations: the class loader also participates in determining the runtime package.

For example, two classes that both declare `package com.example.runtime;` but are defined by two different class loaders do not automatically belong to the same runtime package. Consequently, a package-private class or member of one class loader does not become accessible to a class with the same package name defined by another loader.

`Lookup.defineClass()` handles this boundary by always using the class loader of the lookup class. The defined class joins the runtime package corresponding to the lookup class, rather than creating a new loader.

### 3.1. Why does the same runtime package matter?

Java has four common access levels:

| Modifier | General access scope |
| --- | --- |
| `public` | Places permitted to access the type under module/accessibility rules |
| `protected` | Same package or subclass according to Java rules |
| No modifier (package-private) | Classes belonging to the same runtime package |
| `private` | Inside the declaring class and contexts permitted by Java such as nestmates |

`defineClass()` is useful when the generated class needs to call existing package-private classes or methods. If a class is defined using a different class loader, merely using the same package name is not enough to gain package access.

### 3.2. Protection domain

A protection domain is part of the security context associated with a class. `Lookup.defineClass()` uses the protection domain of the lookup class; the caller does not pass a different protection domain into this method.

Therefore, the API is suitable when the new class needs to be defined with the same loader/package/protection domain context as the class granting the lookup. If a separate loader or a separate protection domain is required, choose a class-loading mechanism designed for that purpose.

## 4. The PACKAGE privilege of a lookup

`defineClass()` requires the lookup to have `PACKAGE` access. This privilege certifies that the lookup was created by code in the corresponding runtime package, or derived from a lookup with sufficient privileges for a class in that package.

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
boolean canDefineInPackage =
    (lookup.lookupModes() & MethodHandles.Lookup.PACKAGE) != 0;

if (!canDefineInPackage) {
    throw new IllegalAccessException("Lookup has no PACKAGE access");
}
~~~

A lookup created by `MethodHandles.lookup()` inside an appropriate class normally has PACKAGE access. Conversely, `MethodHandles.publicLookup()` has only minimal public/unconditional privileges, which is insufficient to define a class with `defineClass()`.

### 4.1. Lookup.in() does not elevate privileges

`lookup.in(SomeClass.class)` creates a new lookup with a different lookup class. This method cannot grant more privileges than the original lookup. If the target class belongs to a different package, `PACKAGE` and `PROTECTED` privileges are dropped.

~~~java
MethodHandles.Lookup narrowed = lookup.in(OtherPackageType.class);
~~~

Do not use `Lookup.in()` as a way to cross package boundaries. A lookup that has lost PACKAGE access cannot restore that privilege by continuing to call `in()`.

### 4.2. privateLookupIn() in Java 9

Java 9 added `MethodHandles.privateLookupIn(targetClass, callerLookup)` to create a lookup with the context of the target class when the caller is permitted deep access to that class.

~~~java
MethodHandles.Lookup targetLookup = MethodHandles.privateLookupIn(
    TargetType.class,
    MethodHandles.lookup()
);

Class<?> generated = targetLookup.defineClass(targetBytes);
~~~

The supplied bytecode must still declare a class in the package of `TargetType`, and `targetLookup` must retain PACKAGE access.

For two classes belonging to different named modules, the access conditions of `privateLookupIn()` include:

- The caller's module must read the module containing the target class.
- The target module must open the package containing the target class to the caller's module.
- The caller's lookup must have MODULE access.

If the module conditions are not met, `privateLookupIn()` throws `IllegalAccessException`. `privateLookupIn()` is not a way to bypass module boundaries; it requires the module to declare package-opening permissions according to the rules of the Java Platform Module System.

## 5. The byte array must be a valid class file

`defineClass()` does not accept Java source code. It accepts the bytecode of a valid class or interface according to the JVM class file format.

The byte array typically comes from:

- A class file already compiled by `javac`.
- Bytecode generated by a code-generation library.
- A tool that transforms a class file and outputs a byte array.
- A build system/plugin that generated the class file beforehand.

Before calling the API, ensure:

1. The byte array is non-null and contains a valid class file.
2. The class name in the class file belongs to the exact package of the lookup class.
3. The class version and bytecode are compatible with the running runtime.
4. Necessary superclasses, interfaces, field types, and dependencies can be resolved by the corresponding class loader.
5. The class name has not been previously defined in the same namespace of the class loader.

Renaming a `.class` file on disk does not change the binary name inside the bytecode. The package boundary is checked based on the class name inside the class file, not the file path name passed to `Files.readAllBytes()`.

## 6. Defining a class is not the same as initializing a class

`Lookup.defineClass()` defines the class but does not run the class initializer (`<clinit>`). The static initializer runs only when an active use occurs according to the JVM's class initialization rules.

Example:

~~~java
Class<?> generated = lookup.defineClass(bytes);

// The class is defined; the static initializer has not necessarily run yet.
Object instance = generated.getDeclaredConstructor().newInstance();
~~~

Creating an instance via a constructor is an operation that can trigger class initialization. Reading/writing a static field or invoking a static method can also trigger initialization according to JVM rules.

Do not put important side effects in a static initializer assuming it runs immediately when `defineClass()` is called. If initialization is needed, perform an intentional active use after defining the class.

## 7. Possible errors

| Situation | Typical result | How to handle |
| --- | --- | --- |
| Lookup lacks PACKAGE access | `IllegalAccessException` | Create lookup from sufficiently privileged code in the package or use `privateLookupIn()` when modules allow |
| Bytecode belongs to another package | `IllegalArgumentException` | Generate/compile the class into the lookup class's package |
| Null byte array | `NullPointerException` | Validate bytecode source before calling |
| Malformed bytecode | `ClassFormatError` or corresponding linkage error | Check bytecode generator and class-file version |
| Bytecode fails verifier | `VerifyError` | Fix bytecode to satisfy JVM verifier rules |
| Class name already defined in that loader | `LinkageError` | Avoid duplicate binary name definitions; use a unique name or another loader if design requires |
| Unresolvable dependency | Linkage error during resolution or class usage | Ensure dependencies can be found by the appropriate loader |
| Using `publicLookup()` | Lacks PACKAGE access | Use a lookup with appropriate privileges from the target package |
| Using `lookup.in()` to another package | PACKAGE access is lost | Do not use `in()` to elevate privileges; create lookup in the proper context |
| Module does not open package to caller | `privateLookupIn()` fails with `IllegalAccessException` | Configure module readability/opens as needed |

Do not catch every `LinkageError` and continue as if the class had been defined successfully. Format, verify, duplicate definition, or dependency errors usually indicate that the bytecode or class-loading environment is wrong.

## 8. Comparing defineClass(), findClass(), and ClassLoader.defineClass()

The three APIs serve different purposes:

| API | Purpose | Loader/package |
| --- | --- | --- |
| `Lookup.defineClass(bytes)` | Defines a class from bytecode | Same loader, runtime package, and protection domain as the lookup class |
| `Lookup.findClass(name)` | Finds and loads an existing class in the lookup context | Uses the loader/access context of the lookup; does not accept a byte array to define |
| `ClassLoader.defineClass(...)` | Defines a class in a class loader | Determined by the class loader implementation; suitable when a separate namespace/loader is needed |

`findClass()` is not another variant of `defineClass()`: it finds a class by name and performs access checks, whereas `defineClass()` accepts new bytecode.

If the goal is to create a class alongside the existing class in terms of runtime package and package-private access rights, `Lookup.defineClass()` expresses that intent directly. If an independent class loader, a separate namespace, or a different protection domain is needed, design a suitable class loader instead of trying to use `Lookup.defineClass()` outside its boundaries.

## 9. Complete example running on Java 9

The example has three source files:

- `LookupDefineClassDemo.java` is in package `demo.lookup` and creates the lookup.
- `GeneratedGreeting.java` is also in `demo.lookup`; its method calls the package-private class `PackagePeer`.
- `OtherGreeting.java` is in package `demo.other` to test the package boundary.

The program reads the bytecode of the two compiled classes. It defines `GeneratedGreeting` using the lookup of `LookupDefineClassDemo`, creates an object, and calls the method. Then, it attempts to define the bytecode of `OtherGreeting` and confirms the API rejects a class from another package.

### 9.1. LookupDefineClassDemo.java

~~~java
package demo.lookup;

import java.lang.invoke.MethodHandles;
import java.nio.file.Files;
import java.nio.file.Paths;

public class LookupDefineClassDemo {
    public static void main(String[] args) throws Exception {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        byte[] samePackageBytes = Files.readAllBytes(Paths.get(args[0]));
        Class<?> defined = lookup.defineClass(samePackageBytes);
        Object instance = defined.getDeclaredConstructor().newInstance();
        Object message = defined.getMethod("message").invoke(instance);

        System.out.println("message: " + message);
        System.out.println("package: " + defined.getPackage().getName());
        System.out.println("same loader: "
            + (defined.getClassLoader() == LookupDefineClassDemo.class.getClassLoader()));
        System.out.println("same protection domain: "
            + defined.getProtectionDomain().equals(
                LookupDefineClassDemo.class.getProtectionDomain()));

        byte[] otherPackageBytes = Files.readAllBytes(Paths.get(args[1]));
        try {
            lookup.defineClass(otherPackageBytes);
            throw new AssertionError("A class from another package was accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("other package rejected: "
                + expected.getClass().getSimpleName());
        }
    }
}

class PackagePeer {
    static String marker() {
        return "package-private access works";
    }
}
~~~

### 9.2. GeneratedGreeting.java

~~~java
package demo.lookup;

public class GeneratedGreeting {
    public String message() {
        return PackagePeer.marker();
    }
}
~~~

### 9.3. OtherGreeting.java

~~~java
package demo.other;

public class OtherGreeting {
    public String message() {
        return "other package";
    }
}
~~~

Compile from the directory containing the three source files:

~~~text
javac --release 9 -d out LookupDefineClassDemo.java GeneratedGreeting.java OtherGreeting.java
~~~

Run:

~~~text
java -cp out demo.lookup.LookupDefineClassDemo out/demo/lookup/GeneratedGreeting.class out/demo/other/OtherGreeting.class
~~~

Output:

~~~text
message: package-private access works
package: demo.lookup
same loader: true
same protection domain: true
other package rejected: IllegalArgumentException
~~~

### 9.4. Explaining the result

1. `MethodHandles.lookup()` is called from `LookupDefineClassDemo`, so the lookup class is `demo.lookup.LookupDefineClassDemo`.
2. The `GeneratedGreeting` bytecode declares package `demo.lookup`, matching the lookup class's package.
3. `lookup.defineClass()` defines the class using the loader and protection domain of the lookup class.
4. `GeneratedGreeting.message()` can call `PackagePeer.marker()`, even though `PackagePeer` is not public, because both classes belong to the same runtime package.
5. `getClassLoader()` and `getProtectionDomain()` confirm the new class uses the same loader and protection domain as the lookup class.
6. `OtherGreeting` declares package `demo.other`; when this bytecode is passed to the lookup in `demo.lookup`, the API throws `IllegalArgumentException`.

The example only reads the bytecode of `GeneratedGreeting` and `OtherGreeting`; it does not load `GeneratedGreeting` prior to calling `defineClass()`. If a class with the same binary name had already been defined in that loader, the subsequent definition attempt would encounter a `LinkageError`.

## 10. Managing a lookup as a capability

`Lookup` is not merely a utility object. It represents the access rights of the lookup class. A sufficiently privileged lookup can create method handles for private members and can define classes in the runtime package if it has PACKAGE access.

Therefore:

- Only create a lookup from a class that has the exact privileges required.
- Do not let a full-privilege lookup leak where untrusted code can obtain it.
- If a lookup must be shared, share it only with trusted components and understand the privileges being granted.
- Do not use `publicLookup()` and expect it to have package/private privileges.
- Do not treat `Lookup.in()` as a privilege-escalation mechanism.

The privileges held in a lookup originate from the class that created it; code receiving a lookup cannot turn a restricted lookup into a higher-privilege lookup on its own.

## 11. Practice guidelines

1. Create the lookup from a class in the package where the new class needs to be defined.
2. Verify that the lookup has `MethodHandles.Lookup.PACKAGE` access.
3. Generate bytecode with a binary package name matching the lookup class's package.
4. Remember that the new class uses the class loader, runtime package, and protection domain of the lookup class.
5. Use `privateLookupIn()` when a target class's lookup is needed and module rules allow it.
6. Do not use `Lookup.in()` to try to bypass package boundaries or restore lost privileges.
7. Check class-file version, verifier compliance, and dependencies before defining a class.
8. Avoid defining duplicate binary names in the same class loader.
9. Remember that `defineClass()` does not run static initializers and does not invoke constructors.
10. Keep high-privilege lookups confined to trusted code.
11. Use `findClass()` when needing to look up an already existing class according to a lookup context.
12. Use a custom class loader when a separate namespace, loader, or protection domain is needed.

## 12. Self-check

- What does `Lookup.defineClass()` accept? A byte array containing a valid class file.
- Which class loader does the new class use? The class loader of the lookup class.
- Which package does the new class belong to? The runtime package of the lookup class; the binary package in the class file must match.
- Which lookup privilege is required? `PACKAGE`.
- What error does bytecode from a different package cause? `IllegalArgumentException`.
- What error does a lookup lacking PACKAGE access cause? `IllegalAccessException`.
- Can `Lookup.in()` elevate privileges? No; it only preserves or reduces privileges.
- When should `privateLookupIn()` be used? When a lookup in the target class's context is needed and module/access conditions allow it.
- Does `defineClass()` run the static initializer immediately? No.
- Do two classes with the same package name but different loaders share the same runtime package? No.
- Does `Lookup.defineClass()` allow choosing a different protection domain? No; it uses the lookup class's protection domain.
- What happens if the class has already been defined in the same loader? A `LinkageError` may occur due to duplicate definition.

## Java SE 9 API Documentation

- [MethodHandles.Lookup — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/MethodHandles.Lookup.html)
- [MethodHandles.privateLookupIn — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/MethodHandles.html)

Key takeaway: **`Lookup.defineClass()` defines bytecode in the lookup class's runtime package and requires PACKAGE access.** The class file must belong to the right package; the new class uses the same loader and protection domain, allowing it to participate in the package-private access rights of that runtime package.