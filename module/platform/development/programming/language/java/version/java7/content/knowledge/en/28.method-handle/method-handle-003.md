# MethodHandles.Lookup and Access Control Checking in Java

**Topic:** Java 7 — MethodHandle  
**Lesson:** `MethodHandles.Lookup` and access control checking  
**Version used:** JDK 17 and later. `MethodHandle`, `MethodType`, and `MethodHandles.Lookup` appeared in Java 7 and **remain current APIs**. Several important additions arrived after Java 7, including `privateLookupIn`, `VarHandle`, the Java Platform Module System (JPMS), and `Lookup.ORIGINAL`; this lesson uses APIs supported in Java 17/21 and avoids deprecated JDK internal access tricks.

## 1. The Problem: Finding a Method Does Not Guarantee Permission to Call It

In Java, a method can exist even though not every caller is allowed to use it:

```text
public class Account {
    private long balance;
    private void audit() { ... }
    public String id() { ... }
}

Caller outside Account:
    - Calls id() if class/member/module permits.
    - Cannot automatically call audit() or read balance.
```

Language access mechanisms include `public`, `protected`, package-private, and `private`. Since Java 9, JPMS also enforces **module readability**, `exports`, and `opens` constraints. Locating a method by name, signature, or reflection does not imply permission to execute it.

`MethodHandles.Lookup` is a **factory for access-checked `MethodHandle` instances**. A `Lookup` stores a **lookup class** (representing the privileges of the code that created it) along with **lookup modes**; methods such as `findStatic` and `findVirtual` use that context to decide whether a handle to a member may be created.

The key distinction from thinking in terms of reflective invocation:

- **Handle creation:** `Lookup` checks class/member/lookup modes/module at *lookup* time.
- **Handle invocation:** a successfully created `MethodHandle` does not repeat Java access checks against every caller on each invocation; instead, it checks **types and execution requirements**.
- **Consequence:** a handle is a **capability** that grants permission to invoke the member. Do not pass a private handle or a privileged `Lookup` to untrusted code.
- **There is no way to "set Lookup to public" and invoke arbitrary private methods.** Context-switching operations have security conditions; they can even **reduce privileges**.
- **An existing but inaccessible member** differs from **a nonexistent member**; failure cases throw different exception types.

### 1.1. Visualizing the flow

```text
Code in class A calls MethodHandles.lookup()
                  |
                  v
Lookup{lookupClass=A, modes=...}
                  |
                  +--- findStatic/findVirtual/findGetter/findConstructor
                  |                |
                  |       Check class/member/module/access
                  |                |
                  |          +-----+------+
                  |          |            |
                  |      Allowed        Denied
                  |          |            |
                  |      MethodHandle  IllegalAccessException
                  |          |
                  |       invokeExact/invoke
                  |          |
                  v          v
           Does not grant extra access at invocation time
```

## 2. Concepts to Know

| Name | Meaning | Example |
| --- | --- | --- |
| `MethodHandles` | Utility class to create lookups and combine handles | `MethodHandles.lookup()` |
| `MethodHandles.Lookup` | Context/factory **carrying access privileges** when finding methods/fields/constructors | `Lookup lookup = MethodHandles.lookup()` |
| `MethodHandle` | Typed reference to a permitted callable/method/field operation | `lookup.findStatic(...)` |
| `MethodType` | Describes the **return type** and **parameter types** of a method | `methodType(int.class,int.class,int.class)` |
| `lookupClass()` | Class that `Lookup` uses as its access-checking context | Class where `MethodHandles.lookup()` was called |
| `lookupModes()` | Bitmask of currently held privilege modes | `PRIVATE`, `PACKAGE`, `MODULE`, ... |
| `publicLookup()` | Minimally privileged factory for public APIs | `Math.max`, `String.toUpperCase` |
| `Lookup.in(target)` | Switches lookup class within prior privilege bounds | Does not elevate privileges |
| `privateLookupIn(target,caller)` | Creates a lookup with private capability **when deep-reflection conditions permit** | Target in another nest, within a compatible module |
| `dropLookupMode(mode)` | Creates a new lookup with **reduced privileges** | No longer has private access |
| `findSpecial` | Creates a handle for an `invokespecial`-style call, requiring very specific context | Call similar to `super.method()` |
| `VarHandle` | Java 9 API for variable access and access modes, including atomic operations | `lookup.findVarHandle(...)` |

**`Lookup` is not an SQL execution object or a login system.** "Access rights" here means **Java/JVM/JPMS access rules for class members**, not OS/user account permissions or database privileges.

### 2.1. Why is this still useful?

Method handles are used in runtime frameworks, dynamic language runtimes, dependency injection, serializers, property binding, dynamic dispatch, and compilers targeting `invokedynamic`. They allow creating a typed operation and reusing it once access checks succeed.

**Do not use method handles merely to replace every direct Java call.** If code already knows the method at compile time, `object.method()` syntax is usually simpler and more type-safe. `Lookup` is especially valuable when names and signatures are known only at runtime, while still respecting access control.

## 3. Obtaining a Context-Bound Lookup with MethodHandles.lookup()

The method:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
```

is **caller-sensitive**: it identifies **the class actually calling `MethodHandles.lookup()`**. The lookup's privileges do not automatically become those of whichever code later holds a reference to it.

A static helper in class A that calls `MethodHandles.lookup()` and returns the object to B still returns a lookup with **A's context**, not B's context. This has major security implications if A has private members.

### 3.1. Standalone program: lookup class and modes

Create `LookupIdentityDemo.java`:

```java
import java.lang.invoke.MethodHandles;
public class LookupIdentityDemo {
  static final class Nested {
    static MethodHandles.Lookup ownLookup() { return MethodHandles.lookup(); }
  }
  public static void main(String[] args) {
    MethodHandles.Lookup caller = MethodHandles.lookup();
    MethodHandles.Lookup nested = Nested.ownLookup();
    MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
    System.out.println("lookup-class=" + caller.lookupClass().getSimpleName());
    System.out.println("nested-lookup-class=" + nested.lookupClass().getSimpleName());
    System.out.println("caller-full-privilege=" + caller.hasFullPrivilegeAccess());
    System.out.println("public-has-private=" + ((publicOnly.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0));
    System.out.println("public-unconditional=" + ((publicOnly.lookupModes() & MethodHandles.Lookup.UNCONDITIONAL) != 0));
    System.out.println("previous-lookup-null=" + (caller.previousLookupClass() == null));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LookupIdentityDemo.java
java LookupIdentityDemo
```

**Verified stdout:**

```text
lookup-class=LookupIdentityDemo
nested-lookup-class=Nested
caller-full-privilege=true
public-has-private=false
public-unconditional=true
previous-lookup-null=true
```

**Analysis:** the two `lookup()` calls sit in two different classes. `lookupClass()` records that difference regardless of who calls `Nested.ownLookup()`. `hasFullPrivilegeAccess()` is a current API, though it should not be treated as a self-elevation mechanism. `publicLookup()` carries the `UNCONDITIONAL` mode, **not an "all-access because public" lookup**.

**Demo characteristics:** runs on the classpath/unnamed module without special flags. The `lookupClass` and caller privilege results match the standard JDK 17+ contract.

### 3.2. lookupModes is a bitmask, not a single integer level

Do not compare `lookupModes()==1` and conclude "public". Privileges involve multiple interacting bits, and JPMS adds module checks. Test individual flags with `&`:

```java
boolean canPrivate = (lookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
```

This is a snippet. **Having the `PRIVATE` bit does not prove access to every private member of every class.** The lookup class, nest, package, module readability/opens, and access rules still govern access.

## 4. Access Modes in Java 17+

The constants:

| Mode | Meaning | What to remember |
| --- | --- | --- |
| `PUBLIC` | Access public members per class/module rules | Does not mean all source code is accessible |
| `PRIVATE` | Private access capability within eligible lookup class/nest scope | Not global private access |
| `PROTECTED` | Supports protected access per JVM rules | Has extra receiver restrictions across packages |
| `PACKAGE` | Package-private access within the same runtime package | Does not bypass JPMS |
| `MODULE` | Lookup bound to a context module per module rules | Required alongside `PRIVATE` for `privateLookupIn` |
| `ORIGINAL` | Marks an original lookup created by `lookup()` or valid bootstrap context | Current mode since Java 16, not a privilege setter |
| `UNCONDITIONAL` | Public access capable of reading any module when packages are exported unconditionally | `publicLookup()` normally carries this mode |

**Do not conflate `PUBLIC` and `UNCONDITIONAL`** into the same flag. `publicLookup()` is defined with minimal privileges, but the `UNCONDITIONAL` mode permits access to **public classes in unconditionally exported packages** of modules.

### 4.1. Modes do not tell the whole story

For example, a lookup with `PUBLIC`:

- Can find a public method of a **public class** in an appropriately exported package.
- May fail when the class containing the method is **package-private**.
- May fail if the package in a named module is **not exported** to the lookup class's module.
- Cannot automatically find private members just because the name and signature match.

A lookup with `PRIVATE` in A also cannot automatically access private members of a class B in another nest. When needed and permitted, use `privateLookupIn(B.class,lookup)`, subject to module `opens`.

### 4.2. When are permissions checked?

Lookup factory methods such as `findVirtual`, `findStatic`, `findGetter`, and `findConstructor` check access **when creating the handle**. Once created, the handle can be invoked according to its type.

**Do not assume that every method-handle transformation like `asType` performs another round of Java access checking.** `asType` only adapts types via supported conversions; it does not turn an illegal lookup into a legal one.

## 5. publicLookup for Accessing Ordinary Public APIs

If a framework only needs public classes and public methods of exported APIs, `publicLookup()` is usually a **lower-privilege** choice than passing a full caller lookup.

```java
MethodHandles.Lookup pub = MethodHandles.publicLookup();
MethodHandle max = pub.findStatic(
    Math.class, "max", MethodType.methodType(int.class, int.class, int.class));
```

This snippet requires imports. `Math` belongs to `java.base` and its public methods are accessible.

### 5.1. Program: findStatic, findVirtual, and findConstructor

Create `PublicMembersDemo.java`:

```java
import java.lang.invoke.*;
public class PublicMembersDemo {
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup pub = MethodHandles.publicLookup();
    MethodHandle max = pub.findStatic(Math.class, "max",
        MethodType.methodType(int.class, int.class, int.class));
    MethodHandle upper = pub.findVirtual(String.class, "toUpperCase",
        MethodType.methodType(String.class));
    MethodHandle make = pub.findConstructor(StringBuilder.class,
        MethodType.methodType(void.class, String.class));
    int biggest = (int) max.invokeExact(7, 12);
    String greeting = (String) upper.invokeExact("hello");
    StringBuilder buffer = (StringBuilder) make.invokeExact("start");
    System.out.println("max=" + biggest);
    System.out.println("upper=" + greeting);
    System.out.println("constructor=" + buffer);
    System.out.println("virtual-parameter-count=" + upper.type().parameterCount());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PublicMembersDemo.java
java PublicMembersDemo
```

**Verified stdout:**

```text
max=12
upper=HELLO
constructor=start
virtual-parameter-count=1
```

### 5.2. What must MethodType describe?

`MethodType.methodType(int.class,int.class,int.class)` represents a method returning `int` and taking two `int` values.

With `findVirtual(String.class,"toUpperCase",methodType(String.class))`, the supplied method type **excludes the receiver**. However, the resulting handle has one `String` receiver parameter, so `upper.type().parameterCount()` is **1**. This is a common source of confusion when constructing `MethodType`.

With `findConstructor(StringBuilder.class,methodType(void.class,String.class))`, the supplied type describes a constructor with **void return type**, whereas the **resulting handle** returns the created object, `StringBuilder`. Do not set the constructor input return type to `StringBuilder.class` just because `new StringBuilder(...)` yields an object.

### 5.3. Both class and member must be checked

A method declared `public` inside a **package-private class** cannot automatically be found by `publicLookup()`. Similarly, if the module containing the class does not `exports` the required package, the `public` keyword is not enough.

## 6. Lookup Has Private Access Within the Same Nest

Java 11+ explicitly represents nestmates in class files: an outer class and its static nested classes can be nestmates. `MethodHandles.lookup()` in the outer class can create handles to private members of a nested class in the same nest under standard access rules.

**This does not mean** another class with a similar name or in the same package is considered a nestmate. The nest relationship is a JVM/bytecode property, not a naming convention.

### 6.1. Program: reading a private field and calling a private method of a nestmate

Create `NestmatePrivateDemo.java`:

```java
import java.lang.invoke.*;
public class NestmatePrivateDemo {
  private static final class Vault {
    private String code = "internal";
    private String reveal(int n) { return code + "-" + n; }
  }
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup lookup = MethodHandles.lookup();
    MethodHandle getter = lookup.findGetter(Vault.class, "code", String.class);
    MethodHandle reveal = lookup.findVirtual(Vault.class, "reveal",
        MethodType.methodType(String.class, int.class));
    Vault vault = new Vault();
    String read = (String) getter.invokeExact(vault);
    String result = (String) reveal.invokeExact(vault, 7);
    System.out.println("nestmates=" + NestmatePrivateDemo.class.isNestmateOf(Vault.class));
    System.out.println("private-field=" + read);
    System.out.println("private-method=" + result);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all NestmatePrivateDemo.java
java NestmatePrivateDemo
```

**Verified stdout:**

```text
nestmates=true
private-field=internal
private-method=internal-7
```

**Explanation:** the outer class's lookup has appropriate privileges within the nest. It creates a `findGetter` handle for `code` and a `findVirtual` handle for `reveal(int)`. When invoking the handles, the `Vault` receiver type must match; the returned `String` is cast to the exact type.

A class **outside the nest**, even in the same package, normally cannot call private methods like this directly. Do not confuse a package-private class with a private nested class.

### 6.2. Access rules differ from reflection setAccessible

With method handles, **create a Lookup with appropriate privileges** and use the corresponding factory method. Trying to force reflection access via `setAccessible(true)` is not a general safe shortcut when JPMS restricts deep reflection. In particular, modern JDKs **do not** open every `java.base` package to applications merely because a class name is known.

If a framework is legitimately authorized to use `privateLookupIn`, it should use that mechanism rather than relying on unsupported internal APIs or flags that relax encapsulation across the entire JVM.

## 7. privateLookupIn: Accessing Another Class's Private Members When Permitted

Since Java 9, the API:

```java
MethodHandles.Lookup deep =
    MethodHandles.privateLookupIn(Target.class, MethodHandles.lookup());
```

allows creating a lookup with `Target` as its context class and private capability **if deep-reflection access conditions are satisfied**.

Core conditions:

1. Caller lookup has **both `PRIVATE` and `MODULE` access**.
2. If target is in the same module, deep lookup is permitted per access rules.
3. If target is in another module, the caller's module must **read** the target module, and the target module must **open** the package containing the class to the caller module (or open it unqualified).
4. `privateLookupIn` **does not bypass module encapsulation** and is not a "bypass all private" switch.
5. A lookup after transitioning to another module may **lose the `MODULE` mode**, so it cannot be reused arbitrarily to create further private lookups in a third module.

### 7.1. Program: another top-level class in the same unnamed module

Create `PrivateLookupInDemo.java` (one file containing one public class and one package-private class):

```java
import java.lang.invoke.*;
class DeepTarget {
  private static String hidden() { return "deep-ok"; }
}
public class PrivateLookupInDemo {
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup caller = MethodHandles.lookup();
    boolean denied = false;
    try {
      caller.findStatic(DeepTarget.class, "hidden", MethodType.methodType(String.class));
    } catch (IllegalAccessException ex) { denied = true; }
    MethodHandles.Lookup deep = MethodHandles.privateLookupIn(DeepTarget.class, caller);
    MethodHandle handle = deep.findStatic(DeepTarget.class, "hidden",
        MethodType.methodType(String.class));
    String result = (String) handle.invokeExact();
    System.out.println("ordinary-denied=" + denied);
    System.out.println("private-lookup-result=" + result);
    System.out.println("target-lookup-class=" + (deep.lookupClass() == DeepTarget.class));
    System.out.println("deep-private-mode=" + ((deep.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PrivateLookupInDemo.java
java PrivateLookupInDemo
```

**Verified stdout:**

```text
ordinary-denied=true
private-lookup-result=deep-ok
target-lookup-class=true
deep-private-mode=true
```

**Analysis:** `PrivateLookupInDemo` and `DeepTarget` are two top-level classes in **different nests**, so the initial caller lookup cannot access `DeepTarget.hidden()` even though they share a package. `privateLookupIn` creates a deep lookup on `DeepTarget` because both reside in the same unnamed module. It can then look up the private static method.

This is **not** proof that the same works for arbitrary classes in any named module. Under JPMS, `opens` and readability determine access.

### 7.2. When not to use privateLookupIn

- You already have an appropriate public API.
- Private access is not designed or documented as an extension point.
- The target module does not open the package to the caller module.
- Sensitive data must not be exposed to plugins or consumer code.
- You just want to "get past an illegal access error" without understanding the contract.
- Behavior depends on internal implementation details that may change across JDK/vendor versions.

**Being granted access does not mean a private API is stable.** Even if a private lookup succeeds, private members may be renamed or change signatures across library versions; versioning, tests, and integration contracts are required.

## 8. Why publicLookup Cannot Touch Private Classes or Members

`publicLookup()` is intended for public APIs, not full-privileged lookups. You must check **the accessibility of the enclosing class** alongside the member's own modifier.

### 8.1. Program: a package-private class with a public method is still denied

Create `PublicLookupDenialDemo.java`:

```java
import java.lang.invoke.*;
class PackagePrivateLibrary {
  public static String exposedMethod() { return "method-is-public"; }
}
public class PublicLookupDenialDemo {
  private static String secret() { return "hidden"; }
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
    boolean classDenied = false;
    try {
      publicOnly.findStatic(PackagePrivateLibrary.class, "exposedMethod",
          MethodType.methodType(String.class));
    } catch (IllegalAccessException ex) { classDenied = true; }
    boolean memberDenied = false;
    try {
      publicOnly.findStatic(PublicLookupDenialDemo.class, "secret",
          MethodType.methodType(String.class));
    } catch (IllegalAccessException ex) { memberDenied = true; }
    MethodHandle parse = publicOnly.findStatic(Integer.class, "parseInt",
        MethodType.methodType(int.class, String.class));
    int value = (int) parse.invokeExact("42");
    System.out.println("package-private-class-denied=" + classDenied);
    System.out.println("private-method-denied=" + memberDenied);
    System.out.println("public-parse-int=" + value);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PublicLookupDenialDemo.java
java PublicLookupDenialDemo
```

**Verified stdout:**

```text
package-private-class-denied=true
private-method-denied=true
public-parse-int=42
```

The lookup of `PackagePrivateLibrary.exposedMethod` is rejected **even though the method is public**, because its enclosing class is not public. `PublicLookupDenialDemo.secret` is a private method of a public class, so it is likewise inaccessible to `publicLookup`. By contrast, `Integer.parseInt` is a public API in an exported package.

**Do not replace this with an unconditional `setAccessible(true)` call.** Sustainable solutions are designing a clear public API contract, or (for legitimate framework use cases) using `privateLookupIn` after the module owner intentionally opens the package.

## 9. Lookup.in Is Not privateLookupIn

`Lookup.in(Class<?> newLookupClass)` creates a new lookup with a **different lookup class**, but **grants no extra privileges**. Moving to a class outside the nest can **drop `PRIVATE`**; moving across packages can drop `PACKAGE`; moving across modules can drop `MODULE` and trigger additional cross-module checks.

**Correct mental model:**

```text
MethodHandles.lookup() in A has A's privileges
              |
              +-- lookup.in(B.class)
              |      switches context, may lose privileges; DOES NOT elevate
              |
              +-- privateLookupIn(B.class, lookup)
                     can create a private lookup for B
                     ONLY IF access and module opens permit
```

### 9.1. Program: moving to a same-package sibling drops PRIVATE

Create `LookupInRestrictionDemo.java`:

```java
import java.lang.invoke.*;
class SiblingAccess {
  private static String privateMethod() { return "private"; }
  static String packageMethod() { return "package-ok"; }
}
public class LookupInRestrictionDemo {
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup original = MethodHandles.lookup();
    MethodHandles.Lookup moved = original.in(SiblingAccess.class);
    boolean privateLost = (moved.lookupModes() & MethodHandles.Lookup.PRIVATE) == 0;
    boolean packageRetained = (moved.lookupModes() & MethodHandles.Lookup.PACKAGE) != 0;
    boolean denied = false;
    try {
      moved.findStatic(SiblingAccess.class, "privateMethod",
          MethodType.methodType(String.class));
    } catch (IllegalAccessException ex) { denied = true; }
    MethodHandle inPackage = moved.findStatic(SiblingAccess.class, "packageMethod",
        MethodType.methodType(String.class));
    String result = (String) inPackage.invokeExact();
    System.out.println("private-mode-lost=" + privateLost);
    System.out.println("package-mode-preserved=" + packageRetained);
    System.out.println("private-lookup-denied=" + denied);
    System.out.println("package-method=" + result);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LookupInRestrictionDemo.java
java LookupInRestrictionDemo
```

**Verified stdout:**

```text
private-mode-lost=true
package-mode-preserved=true
private-lookup-denied=true
package-method=package-ok
```

`SiblingAccess` is a top-level class in a different nest but the same package/module as the main demo. `Lookup.in` switches context, retains appropriate package access, yet **does not preserve `PRIVATE`** for a class in another nest. Consequently, the package-private method can be found, whereas the private method cannot.

### 9.2. Moving across multiple modules is more complex

Under Java SE 17/21, a lookup teleported across modules can record `previousLookupClass()`. Public access checks may then depend on **both the current lookup class and the previous lookup class**, and teleporting to a third module can strip all privileges. Therefore, do not write a generic helper assuming `lookup.in(anyClass)` can always access any public method without testing readability and exports.

**Do not oversimplify cross-module access to a same-package-name check.** Two packages with identical names in different modules or classloaders may be distinct runtime packages.

## 10. dropLookupMode: Reducing Privileges Before Handing Off to Another Component

`Lookup.dropLookupMode(int)` creates **a new lookup** with the specified mode removed (along with dependent modes per API rules). It does not mutate the original `Lookup`.

Examples:

```java
MethodHandles.Lookup full = MethodHandles.lookup();
MethodHandles.Lookup reduced =
    full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
```

This is a snippet. `reduced` cannot create private handles relying on `full`'s previous `PRIVATE` privilege. However, **`MethodHandle` objects already created** before dropping privileges **are not revoked**.

### 10.1. Program: dropping privileges does not revoke already issued handles

Create `DropModesDemo.java`:

```java
import java.lang.invoke.*;
public class DropModesDemo {
  private static String secret() { return "already-authorized"; }
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup full = MethodHandles.lookup();
    MethodHandle alreadyFound = full.findStatic(DropModesDemo.class, "secret",
        MethodType.methodType(String.class));
    MethodHandles.Lookup restricted = full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
    boolean privateGone = (restricted.lookupModes() & MethodHandles.Lookup.PRIVATE) == 0;
    boolean denied = false;
    try {
      restricted.findStatic(DropModesDemo.class, "secret", MethodType.methodType(String.class));
    } catch (IllegalAccessException ex) { denied = true; }
    String oldResult = (String) alreadyFound.invokeExact();
    MethodHandles.Lookup noModule = full.dropLookupMode(MethodHandles.Lookup.MODULE);
    System.out.println("restricted-private-gone=" + privateGone);
    System.out.println("new-private-lookup-denied=" + denied);
    System.out.println("existing-handle=" + oldResult);
    System.out.println("module-and-package-gone=" +
        ((noModule.lookupModes() & (MethodHandles.Lookup.MODULE | MethodHandles.Lookup.PACKAGE)) == 0));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DropModesDemo.java
java DropModesDemo
```

**Verified stdout:**

```text
restricted-private-gone=true
new-private-lookup-denied=true
existing-handle=already-authorized
module-and-package-gone=true
```

### 10.2. Why not use dropLookupMode as a revocation mechanism?

Dropping privileges on a **new factory** only restricts handles **created in the future with that factory**. `alreadyFound` is already a capability to invoke the private method; it keeps working.

If an application requires **runtime permission revocation**, you need authorization checks inside the target operation/proxy itself, revocable switchpoints, or an appropriate control plane; **simply dropping modes on a Lookup does not revoke distributed handles**.

### 10.3. Watch out for mode dependencies

Per Javadoc:

- Dropping `PRIVATE` may also remove dependent modes such as `PROTECTED`/`ORIGINAL`.
- Dropping `PACKAGE` removes both package and private access.
- Dropping `MODULE` removes module, package, and private access.
- Dropping `PUBLIC` can leave the lookup with no access privileges.

Do not hard-code integer bitmask values as invariants across JDK contexts; if code relies on specific rights, re-read `lookupModes()` and test the exact operations permitted.

## 11. Distinguishing Not-Found Errors from Access-Denied Errors

Exception groups during handle creation:

| Operation | Target missing or mismatched | Target exists but access denied |
| --- | --- | --- |
| `findStatic` | `NoSuchMethodException` | `IllegalAccessException` |
| `findVirtual` | `NoSuchMethodException` | `IllegalAccessException` |
| `findConstructor` | `NoSuchMethodException` | `IllegalAccessException` |
| `findGetter`/`findSetter` | `NoSuchFieldException` | `IllegalAccessException` |
| `findVarHandle` | `NoSuchFieldException` | `IllegalAccessException` |
| `privateLookupIn` | Target object/class is invalid for lookup; argument error per API | `IllegalAccessException` when lacking privilege |
| `invokeExact` | Handle exists, but call-site descriptor is wrong | `WrongMethodTypeException` |
| Target invocation throws | Not a lookup error | Target exception can propagate directly as `Throwable` |

**Note the distinction:** not every `IllegalAccessException` means the member is `private`. An inaccessible class, an unexported module, a missing package mode, protected receiver restrictions, or a dropped lookup mode can also cause lookup failure.

### 11.1. Program: name error, signature error, and access error

Create `LookupFailuresDemo.java`:

```java
import java.lang.invoke.*;
public class LookupFailuresDemo {
  private static String secret() { return "secret"; }
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup pub = MethodHandles.publicLookup();
    boolean inaccessible = false, missing = false, wrongSignature = false;
    try {
      pub.findStatic(LookupFailuresDemo.class, "secret", MethodType.methodType(String.class));
    } catch (IllegalAccessException ex) { inaccessible = true; }
    try {
      pub.findStatic(Math.class, "thisMethodDoesNotExist",
          MethodType.methodType(int.class, int.class, int.class));
    } catch (NoSuchMethodException ex) { missing = true; }
    try {
      pub.findStatic(Math.class, "max", MethodType.methodType(String.class, int.class, int.class));
    } catch (NoSuchMethodException ex) { wrongSignature = true; }
    MethodHandle max = pub.findStatic(Math.class, "max",
        MethodType.methodType(int.class, int.class, int.class));
    System.out.println("denied-member-illegal-access=" + inaccessible);
    System.out.println("missing-name-no-such-method=" + missing);
    System.out.println("wrong-type-no-such-method=" + wrongSignature);
    System.out.println("known-method-result=" + (int)max.invokeExact(4, 9));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LookupFailuresDemo.java
java LookupFailuresDemo
```

**Verified stdout:**

```text
denied-member-illegal-access=true
missing-name-no-such-method=true
wrong-type-no-such-method=true
known-method-result=9
```

**Third scenario:** the method name `Math.max` exists, but no overload **returns String for two ints**. `findStatic` requires an exact `MethodType` match under method resolution; the JVM does not treat "a String could hold digits" as a match.

### 11.2. Handle errors in the right place

- For names/signatures from configuration: verify version contracts and log class + method signature safely.
- For `IllegalAccessException`: inspect lookup class, modes, visibility, and module exports/opens rather than blindly adding JVM `--add-opens` for every package.
- For `NoSuchMethodException`: verify return/parameter types and static vs virtual.
- For `NoSuchFieldException`: verify field name/type; Java does not convert a static field into an instance field.
- For `WrongMethodTypeException` during invocation: inspect the method handle's `type()` and the call-site descriptor.
- Do not catch `Throwable` broadly and return `null`, hiding application bugs.

## 12. invokeExact and invoke: Same Handle, Different Type Adaptation Levels

`MethodHandle.invokeExact` requires the **call-site descriptor** to match `MethodHandle.type()` exactly, including the return type. It does not perform implicit widening/narrowing or boxing conversions as programmers might expect.

`MethodHandle.invoke` can apply `asType`-compatible conversions, yet **that does not mean every type can be converted**. If no conversion exists or a runtime cast fails, an exception is still thrown.

### 12.1. Program: mismatch with invokeExact

Create `InvokeTypeDemo.java`:

```java
import java.lang.invoke.*;
public class InvokeTypeDemo {
  public static void main(String[] args) throws Throwable {
    MethodHandle max = MethodHandles.publicLookup().findStatic(Math.class, "max",
        MethodType.methodType(int.class, int.class, int.class));
    int valid = (int) max.invokeExact(5, 9);
    boolean wrongType = false;
    try {
      int unused = (int) max.invokeExact(5L, 9L);
      System.out.println("unexpected=" + unused);
    } catch (WrongMethodTypeException ex) { wrongType = true; }
    MethodHandle upper = MethodHandles.publicLookup().findVirtual(String.class, "toUpperCase",
        MethodType.methodType(String.class));
    String adapted = (String) upper.invoke((Object) "hello");
    System.out.println("exact-result=" + valid);
    System.out.println("exact-long-args-rejected=" + wrongType);
    System.out.println("invoke-adapts-object=" + adapted);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeTypeDemo.java
java InvokeTypeDemo
```

**Verified stdout:**

```text
exact-result=9
exact-long-args-rejected=true
invoke-adapts-object=HELLO
```

**Why is it different?** `max` has type `(int,int)int`. A call site with two `long` arguments does not match even though both are integer types. `upper` has type `(String)String` and `invoke((Object)"hello")` allows the runtime to cast the `Object` argument to `String` validly in this case.

**Do not use `invokeWithArguments` for every call on a hot path:** it is convenient for dynamic arguments, but conversions/boxing and varargs overhead can be significant. Choose the invocation style based on actual runtime needs and performance benchmarks.

### 12.2. The result cast is part of the call-site signature

With `invokeExact`, the expression:

```java
int result = (int) max.invokeExact(5, 9);
```

has call-site return type `int`. Accidentally using return type `Object` or discarding the return value of a non-void method can trigger `WrongMethodTypeException` even when all arguments match. At code boundaries with dynamic type information, inspect `handle.type()` first.

## 13. findSpecial and Protected Access

`Lookup.findSpecial(refc,name,type,specialCaller)` creates a handle equivalent to an `invokespecial` call, bypassing certain virtual overriding rules to invoke a method directly on a superclass/interface in a permitted context.

**It is not a "hack to call a superclass private method from any class."** Javadoc requires `specialCaller` to match the lookup class and private capability; JVM verification and access checks still apply.

### 13.1. Program: virtual dispatch vs calling Parent implementation

Create `FindSpecialDemo.java`:

```java
import java.lang.invoke.*;
public class FindSpecialDemo {
  static class Parent {
    public String hello() { return "parent"; }
  }
  static class Child extends Parent {
    @Override public String hello() { return "child"; }
    String callParent() throws Throwable {
      MethodHandles.Lookup fromChild = MethodHandles.lookup();
      MethodHandle base = fromChild.findSpecial(Parent.class, "hello",
          MethodType.methodType(String.class), Child.class);
      return (String) base.invokeExact(this);
    }
  }
  public static void main(String[] args) throws Throwable {
    Child child = new Child();
    System.out.println("virtual-dispatch=" + child.hello());
    System.out.println("special-parent=" + child.callParent());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FindSpecialDemo.java
java FindSpecialDemo
```

**Verified stdout:**

```text
virtual-dispatch=child
special-parent=parent
```

`child.hello()` uses virtual dispatch to `Child`'s override. Conversely, `findSpecial(Parent.class,...,Child.class)` is invoked **from inside Child** with a Lookup bound to `Child`; the resulting handle invokes `Parent`'s implementation just like `super.hello()`.

**If you move `MethodHandles.lookup()` to a helper class lacking the corresponding privilege**, the `specialCaller`/access check can fail. Do not place it in a global utility expecting it to preserve `super` semantics for arbitrary classes.

### 13.2. Protected across packages: additional receiver restriction

For a `protected` member in another package, the lookup class normally must be a valid subclass; Javadoc also specifies that the receiver type in the handle may be **narrowed** to the lookup subclass or a subtype. Thus, a handle may reject arbitrary instances of the superclass even though the method declaration resides on that superclass.

**Do not use `findVirtual(Base.class,"protectedMethod",...)` with an arbitrary `Base` instance to bypass protected access.** The handle's receiver type reflects the JVM constraints within the lookup context.

## 14. VarHandle and Field Access Rights

Java 9 added `VarHandle`, suited for field reads/writes and various atomic operations. `Lookup.findVarHandle` also applies **class/member access checks** when creating the VarHandle.

`findVarHandle(Target.class,"field",int.class)` differs from `findGetter` in the set of operations VarHandle supports: for instance `getVolatile`, `setVolatile`, and `compareAndSet` when the field, mode, and variable type allow them.

### 14.1. Program: private volatile field and CAS

Create `LookupVarHandleDemo.java`:

```java
import java.lang.invoke.*;
public class LookupVarHandleDemo {
  private static final class Counter {
    private volatile int value = 5;
  }
  public static void main(String[] args) throws Exception {
    MethodHandles.Lookup full = MethodHandles.lookup();
    VarHandle field = full.findVarHandle(Counter.class, "value", int.class);
    Counter counter = new Counter();
    int before = (int) field.getVolatile(counter);
    boolean changed = field.compareAndSet(counter, 5, 9);
    int after = (int) field.getVolatile(counter);
    boolean publicDenied = false;
    try {
      MethodHandles.publicLookup().findVarHandle(Counter.class, "value", int.class);
    } catch (IllegalAccessException ex) { publicDenied = true; }
    System.out.println("initial=" + before);
    System.out.println("cas-success=" + changed);
    System.out.println("after=" + after);
    System.out.println("public-access-denied=" + publicDenied);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LookupVarHandleDemo.java
java LookupVarHandleDemo
```

**Verified stdout:**

```text
initial=5
cas-success=true
after=9
public-access-denied=true
```

Because this is a private field of a nested class in the same nest, the original lookup has permission to create the `VarHandle`. `publicLookup` lacks permission to access both the private nested class and the member. `compareAndSet` checks/updates atomically per variable access semantics; it **does not** make every object holding this field thread-safe for other unsynchronized business operations.

### 14.2. Field type is part of the lookup

If a field is declared as `int`, calling `findVarHandle(Target.class,"value",long.class)` is not a way to ask the JVM to convert `int` to `long`. Variable lookup requires the exact name/type; a type mismatch is typically reported as failing to find a field with that signature.

### 14.3. Final fields

You cannot freely create a legitimate setter for arbitrary `final` fields merely because you hold a private lookup. Java/JVM protects finality; `findSetter` normally rejects final fields, and a VarHandle setter on a read-only variable can throw an unsupported access mode exception. Do not rely on unsafe mutation of final fields to build new serialization or runtime systems.

## 15. JPMS: exports for Public API, opens for Deep Reflection

This is a critical topic in modern Java.

### 15.1. Two different questions

- **`exports package`:** allows other modules to access **public types/members** in the package under JPMS rules. This is the prerequisite for ordinary Java code and public method-handle lookups.
- **`opens package`:** allows **deep reflection** on non-public members of the package from designated modules within the corresponding module readability/lookup permissions. This is the key prerequisite for cross-module `privateLookupIn`.

**`exports` does not automatically equal `opens`.** A library with a public API can still enforce strict encapsulation over its private implementation.

### 15.2. Example module-info.java intentionally opening a specific package

Library module:

```java
module library.core {
    exports com.example.api;
    opens com.example.internal to client.app;
}
```

Application module:

```java
module client.app {
    requires library.core;
}
```

**These are two snippets belonging to two separate `module-info.java` files**, not a single combined standalone Java program. `client.app` can access the public API from `com.example.api`. To perform a deep lookup on a class in `com.example.internal`, the application must also obtain the target `Class<?>` legitimately, hold a caller lookup with full privileges, and obey the specified `opens`.

Pseudocode example for a framework **authorized by the owner**:

```java
Class<?> target = Class.forName("com.example.internal.Widget");
MethodHandles.Lookup caller = MethodHandles.lookup();
MethodHandles.Lookup deep = MethodHandles.privateLookupIn(target, caller);
// Only then look up the private member by exact name and signature.
```

This is a **snippet** assuming valid modules, classes, and dependencies, not a shortcut that works automatically merely because `Class.forName` loads the class. Cross-module `privateLookupIn` requires **module reads + opens + caller modes**.

### 15.3. JDK modules do not open private APIs freely

`java.base` exports public Java APIs such as `java.lang.String`, yet **does not open all of `java.lang`** to modules on the classpath by default. Thus `publicLookup()` can find `String.isEmpty()`, whereas `privateLookupIn(String.class,MethodHandles.lookup())` is denied without explicit opening.

### 15.4. Runnable program: export does not mean open

Create `JpmsOpensDemo.java`:

```java
import java.lang.invoke.*;
public class JpmsOpensDemo {
  public static void main(String[] args) throws Throwable {
    Module javaBase = String.class.getModule();
    Module thisModule = JpmsOpensDemo.class.getModule();
    boolean namedBase = javaBase.isNamed();
    boolean callerUnnamed = !thisModule.isNamed();
    boolean exported = javaBase.isExported("java.lang", thisModule);
    boolean opened = javaBase.isOpen("java.lang", thisModule);
    boolean privateDenied = false;
    try {
      MethodHandles.privateLookupIn(String.class, MethodHandles.lookup());
    } catch (IllegalAccessException ex) { privateDenied = true; }
    MethodHandle isEmpty = MethodHandles.publicLookup().findVirtual(String.class, "isEmpty",
        MethodType.methodType(boolean.class));
    boolean empty = (boolean) isEmpty.invokeExact("");
    System.out.println("java-base-named=" + namedBase);
    System.out.println("caller-unnamed=" + callerUnnamed);
    System.out.println("java-lang-exported=" + exported);
    System.out.println("java-lang-not-open=" + !opened);
    System.out.println("deep-lookup-denied=" + privateDenied);
    System.out.println("public-string-method=" + empty);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all JpmsOpensDemo.java
java JpmsOpensDemo
```

**Verified stdout on default classpath without `--add-opens`:**

```text
java-base-named=true
caller-unnamed=true
java-lang-exported=true
java-lang-not-open=true
deep-lookup-denied=true
public-string-method=true
```

**Important note:** The output for `java-lang-not-open` and `deep-lookup-denied` was verified in a **configuration without module-opening flags**. If an application intentionally runs with `--add-opens java.base/java.lang=ALL-UNNAMED`, the openness results will differ. This lesson does not recommend enabling that flag as a default workaround.

### 15.5. Why avoid widespread --add-opens?

Opening internal packages solely to avoid fixing code that calls private members can:

- Expand the attack/access surface for other libraries and plugins targeting the same module.
- Cause the program to depend on unstable implementation details.
- Mask the lack of a clear extension-point contract.
- Cause failures when deployed to environments without those flags.
- Violate the principle of least privilege.

**Prefer public APIs and qualified `opens ... to specific.module;`** when deep reflection is genuinely needed in an intentional architecture. Not every package in a library needs to be opened.

## 16. Lookup as a Capability: Guarding Against Privilege Leaks

An original lookup created **inside a highly privileged class** can be passed to other code. Javadoc describes sharing a lookup as equivalent to delegating the authority to **create method handles** with the capabilities of the original lookup class. This is why caution is needed in plugin systems or metadata frameworks.

### 16.1. Program: leaking a privileged Lookup allows obtaining private handles

Create `LookupCapabilityDemo.java`:

```java
import java.lang.invoke.*;
public class LookupCapabilityDemo {
  private static final class Vault {
    private static String secret() { return "sensitive"; }
    static MethodHandles.Lookup privileged() { return MethodHandles.lookup(); }
  }
  public static void main(String[] args) throws Throwable {
    MethodHandles.Lookup leaked = Vault.privileged();
    MethodHandle secret = leaked.findStatic(Vault.class, "secret",
        MethodType.methodType(String.class));
    String output = (String) secret.invokeExact();
    MethodHandles.Lookup reduced = leaked.dropLookupMode(MethodHandles.Lookup.PRIVATE);
    boolean prevented = false;
    try {
      reduced.findStatic(Vault.class, "secret", MethodType.methodType(String.class));
    } catch (IllegalAccessException ex) { prevented = true; }
    System.out.println("privileged-lookup-exposes-private=" + output.equals("sensitive"));
    System.out.println("restricted-lookup-blocks-new-private=" + prevented);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LookupCapabilityDemo.java
java LookupCapabilityDemo
```

**Verified stdout:**

```text
privileged-lookup-exposes-private=true
restricted-lookup-blocks-new-private=true
```

In this example, `Vault` deliberately hands out a Lookup with private privileges to other code in the same JVM. The recipient uses that lookup to obtain a method handle to a private method. Dropping modes on **a new lookup** blocks new private lookups, but does not revoke handles already created from the privileged lookup.

**Security message:** do not expose `MethodHandles.lookup()` through a public API over internal data without an explicit trust boundary. Pass **specific handles** to controlled operations, or only a public/restricted lookup; validate callers and authorization at the application layer.

### 16.2. Safeguards frameworks should apply

1. **Capability minimization:** provide only the exact method handles required rather than a full privileged Lookup.
2. **Trust boundary:** only internal trusted code should receive a private Lookup.
3. **Module boundaries:** export public APIs, and open deep reflection only to the specific modules that need it.
4. **Validation:** class/member names and MethodTypes from metadata must be validated.
5. **No secret leaks:** do not log method handles that lead to secrets or reflect private values.
6. **Operation authorization:** do not treat JVM access privileges as end-user permissions; target methods must still check business authorization.
7. **Lifecycle:** handles are not revoked when you drop modes on another Lookup.
8. **Compatibility:** private members are not stable extension contracts.
9. **Error classification:** distinguish missing member, access denied, and wrong method type.
10. **Testing:** write tests verifying both allowed and denied cases under production module configurations.

## 17. Common API Confusions

### 17.1. findStatic vs findVirtual

- `findStatic` creates a handle for a static method, taking no receiver.
- `findVirtual` creates a handle for an instance method, with the receiver at **the front of handle.type()**.
- Using the wrong factory for the same name/signature can cause lookup failure, typically via `IllegalAccessException` or resolution errors depending on the case.

**Example:** `Math.max(int,int)` is static, so `findStatic(Math.class,"max",methodType(int,int,int))` is right. `String.toUpperCase()` is an instance method, so `findVirtual(String.class,"toUpperCase",methodType(String))` is right.

### 17.2. findConstructor

`findConstructor(Class<?> refc,MethodType type)` requires a MethodType with **void** return type, while the resulting handle returns the target object. A private constructor can only be found when the Lookup has private access in an appropriate context.

### 17.3. findGetter/findSetter

These two factories check field name/type and static-vs-instance. `findGetter` for an instance field differs from `findStaticGetter` for a static field. `findSetter` is rejected for many `final` field cases, even if you know the field name.

### 17.4. findVarHandle

`VarHandle` enables variable access with multiple memory/atomic access modes; it has its own type and coordinate requirements rather than the same invocation signature as `MethodHandle`. Creating a VarHandle still obeys Java access rules.

### 17.5. unreflect

`Lookup.unreflect(Method)` creates a handle from a `java.lang.reflect.Method`. This is not unrestricted access: access checks according to the lookup and reflection accessible flag still apply. When a non-public `Method` has been legitimately made accessible, Javadoc documents specific nuances; do not replace understanding them with calling `setAccessible` everywhere.

### 17.6. caller-sensitive methods

Certain APIs rely on caller identity, such as `Class.forName` in relevant cases. Only a Lookup with the `ORIGINAL` mode and proper access privileges can create handles to caller-sensitive methods. A public or reduced Lookup does not automatically have that authority. Do not assume a transformed lookup retains the same rights as the original factory once `ORIGINAL` is lost.

## 18. Workflow for Diagnosing IllegalAccessException in MethodHandles.Lookup

When `findVirtual`/`findStatic`/`findGetter` fails due to access:

```text
IllegalAccessException
         |
         v
(1) Is the enclosing class accessible from lookup class?
         |
         +-- No -> public class? package exports? module reads?
         |
         +-- Yes
                |
                v
(2) What is the member modifier? public/private/protected/package?
                |
                v
(3) Do lookup.lookupClass() + lookupModes() hold the right privileges?
                |
                v
(4) Same nest/package/runtime module, or cross-module?
                |
                v
(5) If deep reflection: is target package opened to caller module?
                |
                v
(6) If in/drop was used: did the lookup already restrict itself?
                |
                v
(7) If handle exists: do callsite MethodType/invokeExact match?
                |
                v
Use public API, correct Lookup, or intentional module openness
```

**Do not "fix" this by adding `--add-opens` to every package before classifying the error.** The root cause might simply be calling `findStatic` instead of `findVirtual`, wrong return type, wrong receiver, or the member genuinely not existing.

### 18.1. What if the code already obtained the handle?

Once a handle is created, `WrongMethodTypeException` at invocation time is a **call-site typing issue**, not a lookup `IllegalAccessException`. Fix the `MethodType` and result cast, or use `asType`/`invoke` per the documented conversion contract.

### 18.2. What about checking NoSuchMethodException?

Inspect both return and parameter types completely; methods may be overloaded, bridge methods, or affected by generic erasure. `MethodType` uses **runtime classes**, not source generic type names. With Java generics, erased types can differ from source-code intuition.

Do not assume a method name is unique; overloads with different parameters require selecting the exact signature.

## 19. Production Risks When Creating Handles Dynamically

### 19.1. Lookup does not replace business authorization

A handle for `Account.withdraw(...)` may be callable under Java access rules, yet the method must still check actual user permissions, transaction limits, and audit rules. Java access modifiers are only one encapsulation layer inside the JVM.

### 19.2. Dynamic names can be abused

If a framework accepts class/method names from users and creates handles using a privileged Lookup, an attacker could request access to members outside the business API. **Allowlist classes, members, and method signatures**, minimize lookup capabilities, and never let users submit arbitrary `privateLookupIn` requests.

### 19.3. Do not give plugins the host's original Lookup

`Lookup` is a capability. If a plugin only needs to call a public method, supply `publicLookup` or an approved specific handle; do not return `MethodHandles.lookup()` from a privileged host class.

### 19.4. Module access differs from classloader isolation

JPMS and Java access control are not a sandbox guaranteeing safety against arbitrary untrusted bytecode inside the same process. If your threat model includes malicious code, you need process isolation, OS permissions, runtime constraints, and proper security architecture—not just `Lookup`.

### 19.5. Do not use undocumented JDK internals

Reaching into `jdk.internal.*` or `sun.misc.*` to avoid `IllegalAccessException` relies on implementation details and may break on newer JDKs. Per the Special Note, stick to Java 17/21 public APIs and explicit `opens` when legitimate; hacking encapsulation is not recommended.

## 20. Performance and Caching

### 20.1. Avoid pointless repeated handle creation

`Lookup` may perform class/member resolution and access checks when creating a handle. In a runtime framework, a handle to a repeatedly invoked method should typically be **cached by Class + MethodType + operation kind + classloader/module context**.

However, improper caching can cause:

- Retaining a classloader alive unnecessarily (memory leaks in app servers/plugin reloads).
- Returning a handle from the wrong classloader even though the class name matches.
- Keeping a sensitive MethodHandle longer than needed.
- Failing to distinguish between private-privileged and public lookups.
- Bypassing module openness/privilege boundaries.
- Caching stale lookup failures after module/classloading context changes.

### 20.2. Do not benchmark with a single System.nanoTime

`invokeExact` can perform well when the JVM optimizes a stable call site, yet there is no guarantee it always outperforms direct Java calls or reflection across every workload.

Professional benchmarking (e.g., JMH):

1. Initialize the handle outside the measured hot loop when measuring invocation.
2. Separate lookup creation cost from invocation cost.
3. Warm up the JIT and run multiple forks/iterations.
4. Use exact `MethodType` and avoid unnecessary boxing.
5. Keep identical operation semantics across direct call, reflection, and method handle.
6. Ensure results are consumed to avoid compiler dead-code elimination.
7. Benchmark under realistic runtime, module, and classloader settings.
8. Never sacrifice access validation for throughput.
9. Measure memory and caching costs too.
10. Never generalize results across all JVM architectures.

## 21. Comparing Reflection, MethodHandle, and VarHandle

| Characteristic | Core Reflection | MethodHandle + Lookup | VarHandle + Lookup |
| --- | --- | --- | --- |
| API | `java.lang.reflect.Method`/`Field`/`Constructor` | `java.lang.invoke.MethodHandle` | `java.lang.invoke.VarHandle` |
| Access check | Reflection checks at invocation or accessible override per rules | Lookup checks at handle creation | Lookup checks at VarHandle creation |
| Invocation typing | `Method.invoke` uses Object/varargs and conversions | `invokeExact`/`invoke` with MethodType and call-site signatures | Coordinates + access modes |
| Virtual methods | Reflection invokes method per receiver rules | `findVirtual`, `findSpecial` | Not a factory for method calls |
| Private access across modules | `opens`/accessible rules | `privateLookupIn` + module rules | `findVarHandle` with suitable lookup |
| Atomic mutation | No built-in general CAS API | Can call a method that provides CAS | `compareAndSet` and supported access modes |
| Use when | Framework metadata/annotations/inspection | Dynamic method invocation, linkage, adapters | Variable access semantics, atomics, memory ordering |

**Do not judge a tool as "stronger" simply because it can call private methods.** The goal is designing clean contracts, access controls, and performance/memory trade-offs for your application.

## 22. Common Mistakes and Fixes

| Anti-pattern | What is wrong | Fix |
| --- | --- | --- |
| `publicLookup().findStatic` calling a private method | Public lookup lacks private privileges | Use a public API or an authorized lookup |
| Public method inside a package-private class | Enclosing class is inaccessible | Design a public class/API, or use an authorized lookup |
| `lookup.in(Target.class)` to "elevate privileges" | `in` only switches context, often reducing rights | Use `privateLookupIn` if the module permits |
| `privateLookupIn` on an unopened module | JPMS blocks deep reflection | Owner intentionally configures `opens ... to ...` |
| `MethodHandles.lookup()` in a utility class expecting caller privileges | `lookupClass` is the actual call site | Create the lookup at the right class/trust boundary |
| Handing a private Lookup to an untrusted plugin | Capability leak | Supply public/restricted lookup or specific safe handles |
| `dropLookupMode` thinking old handles are revoked | Existing handles are not revoked | Manage capability lifecycle/auth guards |
| Checking only `lookupModes() & PRIVATE` | Ignores nest/package/module/class visibility | Verify all applicable access rules |
| Calling `findVirtual` with a type containing the receiver | `findVirtual`'s `MethodType` **excludes** the receiver | Declare only the method's parameters |
| `findConstructor` type returning the object type | Constructor input `MethodType` must return void | `methodType(void.class,...)` |
| Using `findStatic` for an instance method | Wrong operation kind | `findVirtual` |
| Using `findGetter` for a static field | Wrong operation kind | `findStaticGetter` |
| Wrong return type in MethodType | Lookup fails to match the method | Use the exact runtime signature |
| `invokeExact` passing `long` instead of `int` | Non-exact call site | Fix types/casts or intentionally adapt |
| Catching `NoSuchMethodException` for all access failures | Misses `IllegalAccessException` | Classify failures accurately |
| Assuming `invoke` converts every `Object` | Not every adaptation is valid | Read `MethodHandle.asType` rules |
| Calling `findSpecial` with arbitrary `specialCaller` | Requires valid lookup/private context | Create lookup in the appropriate class |
| Protected cross-package with arbitrary superclass receiver | JVM receiver constraint | Receiver must conform to the lookup subclass |
| Using a setter on a final field | Finality is an access restriction | Use immutable design/constructors |
| Claiming `exports` means `opens` | Public API differs from deep reflection | Declare module directives properly |
| Using `--add-opens` broadly | Widens privilege and compatibility risk | Public API or qualified `opens` |
| Using unsupported JDK internal APIs | Fragile across JDK versions | Java 17+ public APIs |
| Caching handles solely by String class name | Classloader/module collisions | Key by `Class` identity/signature/context |
| Relying on Java `private` alone to block user requests | Not business authorization | Enforce authorization at the business layer |
| Logging private method arguments and secrets | Data leak | Redact logs and manage privileges |
| Dynamic `privateLookupIn` from user input | Large attack surface | Strict allowlist / deny-by-default |
| Asserting module openness in an environment with `--add-opens` | Flags alter results | Test under accurate JVM configuration |

## 23. Code Review Checklist

1. Does the use case genuinely need dynamic MethodHandle, or is a direct Java call simpler?
2. Is the Lookup created in the **right caller class**?
3. Are `lookupClass()` and `lookupModes()` properly understood?
4. Does the code distinguish `publicLookup()` from `lookup()`?
5. Is it clear that `UNCONDITIONAL` differs from `PUBLIC` mode?
6. Was visibility checked for both the **enclosing class** and the member?
7. Which nest, package, or runtime module does the member belong to?
8. If the target is in another module, are module reads/exports/opens configured properly?
9. Does the code avoid using `Lookup.in` as a way to elevate private access?
10. Is `privateLookupIn` called only when the caller has `PRIVATE` + `MODULE` and the module permits it?
11. Are you aware that cross-module lookups can lose privileges after teleporting?
12. Does the public API avoid exposing a full privileged Lookup?
13. Are privileges reduced via `dropLookupMode` when passing to less-trusted code?
14. Are you aware that already created handles are **not revoked** when creating a reduced lookup later?
15. Are `MethodType` signatures accurate for static/virtual/constructor lookups?
16. Is the receiver accounted for in `MethodHandle.type()` while **omitted** from `findVirtual`'s input type?
17. Are static vs instance fields handled with the matching factory?
18. Are you aware that final fields do not generally allow writable setters?
19. Are `NoSuchMethodException`, `NoSuchFieldException`, and `IllegalAccessException` distinguished?
20. Is `WrongMethodTypeException` handled/prevented when an `invokeExact` call site mismatches?
21. Does the code avoid catching `Throwable` broadly and masking target errors?
22. If using `findSpecial`, is the caller context valid?
23. If accessing a protected member across packages, does the receiver satisfy subclass restrictions?
24. If using `VarHandle`, are access modes and coordinate types right?
25. Does the code avoid abusing reflection accessible overrides to bypass modules?
26. Does the code avoid depending on encapsulated JDK internal APIs?
27. Does it use current Java 17+ APIs rather than legacy workarounds, per the Special Note?
28. Do unit tests cover both allowed and denied lookups?
29. Are tests executed under the exact module/classloader/JVM flags used in production?
30. Is application security boundary separated from JVM member access?
31. Do caches avoid leaking classloaders or privileged handles?
32. Has every path that exposes a Lookup or private MethodHandle been reviewed?

## 24. Hands-On Exercises

**Exercise 1 — Lookup identity.** Run `LookupIdentityDemo`, add another nested class with a static method calling `MethodHandles.lookup()`, and compare `lookupClass()`. What determines the class recorded in the lookup?

**Exercise 2 — Mode flags.** For `lookup()` and `publicLookup()`, print each bit `PUBLIC`, `PRIVATE`, `PACKAGE`, `MODULE`, and `UNCONDITIONAL`. Do not use numeric equality to guess privilege levels.

**Exercise 3 — Public operations.** Run `PublicMembersDemo`; replace `Math.max` with `Math.min` using the exact `MethodType` and verify stdout.

**Exercise 4 — Virtual receiver.** Create a handle to `String.substring(int)` with `findVirtual` and inspect `handle.type()`. Why is the `String` receiver in the handle type but omitted from the lookup `MethodType`?

**Exercise 5 — Constructor.** Use `findConstructor` to instantiate `StringBuilder("hello")` and append text. Explain why the input `MethodType` returns `void`.

**Exercise 6 — Nestmates.** Run `NestmatePrivateDemo`, then move `Vault` to an unrelated top-level class. What changes regarding private access?

**Exercise 7 — privateLookupIn.** Run `PrivateLookupInDemo` and explain why the original caller lookup cannot see the private member of an unrelated top-level class.

**Exercise 8 — Public denial.** Run `PublicLookupDenialDemo`, change the package-private class to a public top-level class in its own file, and compare behavior. Do not make a private method public just to pass a test without evaluating the API contract.

**Exercise 9 — in vs privateLookupIn.** Run `LookupInRestrictionDemo`, compare the modes of `original` and `moved`, and verify `privateLookupIn` under module rules.

**Exercise 10 — Drop rights.** Run `DropModesDemo` and try dropping `PACKAGE`, `MODULE`, and `PUBLIC`. Observe the cascading effects on the mode bits.

**Exercise 11 — No revocation.** Explain why a handle created before `dropLookupMode` remains callable. Design an API with runtime revocation or an authorization guard if business logic requires it.

**Exercise 12 — Failure taxonomy.** Run `LookupFailuresDemo` and add a lookup for a nonexistent field via `findGetter` to catch `NoSuchFieldException` separately.

**Exercise 13 — invokeExact.** Run `InvokeTypeDemo`, change the return type to `Object`, and observe `WrongMethodTypeException`. Compare with `invoke`.

**Exercise 14 — findSpecial.** Run `FindSpecialDemo`, move `MethodHandles.lookup()` to another helper class, and observe where the access check fails; do not alter production code to bypass rules.

**Exercise 15 — VarHandle.** Run `LookupVarHandleDemo`, add `getAndAdd` on an eligible field, and verify CAS and memory access semantics.

**Exercise 16 — Module export/open.** Run `JpmsOpensDemo` with default settings. Write two `module-info.java` snippets with `exports` and qualified `opens`, explaining how deep lookup differs from public lookup.

**Exercise 17 — Secure capability sharing.** Run `LookupCapabilityDemo`, replace the privileged Lookup with `publicLookup`, and explain why private access is blocked.

**Exercise 18 — Lookup cache.** Design a cache key using `Class<?>` identity, method name, `MethodType`, operation kind, and lookup authority context; outline classloader-leak and privilege-leak risks.

**Exercise 19 — Framework architecture.** Design a plugin host that allows plugins to invoke only an allowlisted set of public methods; never return the host's original Lookup or arbitrary private handles.

**Exercise 20 — Review modules.** Create a library module with an exported public API and an unopened private implementation. Write an integration test verifying that public lookup PASSES while deep lookup FAILS; then add a qualified `opens` for the test module and compare behavior.

## 25. Summary

- `MethodHandles.Lookup` is a **factory retaining an access-checking context**, whereas `MethodHandle` is a typed operation already authorized at creation time.
- `MethodHandles.lookup()` is **caller-sensitive**: the lookup class is the actual call site, not a future caller of a helper method.
- `publicLookup()` carries minimal privileges, accessing public types/members of exported packages per contract; it cannot invoke arbitrary private members.
- `findStatic`, `findVirtual`, `findConstructor`, `findGetter`/`findSetter`, and `findVarHandle` all depend on lookup authority.
- `Lookup.in(target)` **does not elevate privileges**; it can reduce private/package/module access.
- `privateLookupIn(target,lookup)` can grant a private lookup when **caller modes, module readability, and `opens`** permit; it does not bypass JPMS.
- `dropLookupMode` produces a reduced-privilege lookup and **does not revoke already issued method handles**.
- `IllegalAccessException` indicates an access failure; `NoSuchMethodException`/`NoSuchFieldException` indicates no member with that signature was found; `WrongMethodTypeException` typically occurs when invoking with a mismatched call-site descriptor.
- `findSpecial` requires the proper calling class and private authority; cross-package protected access imposes receiver constraints.
- Java 17+ includes `ORIGINAL`, `VarHandle`, and JPMS; all remain relevant without relying on obsolete workarounds.
- **Never expose a privileged Lookup or private MethodHandle to untrusted code**, and never substitute JVM member access for business authorization.

## Official Documentation (Current APIs)

- [MethodHandles.Lookup — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access checking, modes, public/private lookup, findStatic/findVirtual/findSpecial, cross-module teleport, dropLookupMode, and member resolution failures.
- [MethodHandles.Lookup — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): baseline API support for Java 17.
- [MethodHandles — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, `privateLookupIn`, and caller-sensitive contracts.
- [MethodHandle — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact`, `invoke`, `asType`, and privileges once a handle is created.
- [MethodType — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodType.html): method signatures and call-site type descriptors.
- [VarHandle — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/VarHandle.html): variable access modes and memory ordering.
- [WrongMethodTypeException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): call-site type mismatch on method handles.
- [Module — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Module.html): `isExported`, `isOpen`, `canRead`.
- [Java Language Specification §6.6 — Access Control](https://docs.oracle.com/javase/specs/jls/se21/html/jls-6.html#jls-6.6): Java access control.
- [Java Virtual Machine Specification §5.4.4 — Access Control](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-5.html#jvms-5.4.4): JVM access rules.
