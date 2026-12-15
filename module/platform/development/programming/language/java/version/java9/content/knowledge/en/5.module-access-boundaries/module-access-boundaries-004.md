# `opens` and Deep Reflective Access to Members

In the Java Platform Module System (JPMS), the **opens** keyword specifies which packages are permitted for deep reflective access. This is an important mechanism for frameworks that need to read or write private fields, invoke non-public constructors, instantiate objects from metadata, or map data at runtime.

Since Java 9, access between modules is explicitly controlled. A package can be exported so other modules can use its public API in standard Java code, opened so other modules can perform deep reflection, or granted both permissions if the architecture genuinely requires it. Understanding this distinction helps applications stay compatible with frameworks while preserving encapsulation boundaries.

The directives and APIs covered below remain available in modern JDKs. The practical examples use syntax compatible with Java 17 and later.

## 1. Standard Reflection vs. Deep Reflection

Reflection allows a program to inspect classes, methods, constructors, fields, and annotations at runtime. For example, **Class.getDeclaredFields()** lists fields declared directly in a class, while **getDeclaredConstructor()** looks up a constructor by parameter types.

Two levels of access must be distinguished:

- **Accessing already-permitted members:** the program uses reflection to find and invoke a public method or read a public field that Java access rules and module boundaries already permit.
- **Deep reflection:** the program asks reflection to bypass part of the normal access checks to operate on `private`, package-private, or `protected` members. A typical example is calling **Field.setAccessible(true)** or **trySetAccessible()** before reading a private field.

Before JPMS, many libraries could use deep reflection on the classpath without declaring which packages permitted access. When the module system is applied, a module can keep internal packages closed. Other modules cannot arbitrarily perform deep access into that package merely because they obtained a `Class` or `Field` object.

The **opens** directive is the explicit way to grant deep reflection permission at the package level. This permission is defined in the module descriptor or added at launch time via the **--add-opens** option.

## 2. Distinguishing `exports` and `opens`

**exports** and **opens** both concern packages, but they serve two different kinds of access.

| Directive | Purpose | Standard Java Code Access | Deep Reflection |
|---|---|---|---|
| **exports p;** | Publishes the public API of package p | Yes, for modules reading this module | Does not automatically grant access to private members |
| **exports p to m;** | Publishes the public API to module m | Yes, only for the specified module | Does not automatically grant deep reflection |
| **opens p;** | Opens package p for deep reflection | Does not publish an API to import and compile against like `exports` | Yes, for all modules |
| **opens p to m;** | Opens package p to module m | Does not publish an API to import and compile against like `exports` | Yes, only for module m |
| **open module x { ... }** | Opens all packages of module x for deep reflection | Still requires `exports` if other modules must use a public API | Yes, for all modules |

For example, a module can publish a stable API while keeping its implementation closed:

~~~java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.internal to com.example.serializer;
}
~~~

In this example:

- Client modules can import and call public types in **com.example.orders.api**, provided they read **com.example.orders**.
- Module **com.example.serializer** can use deep reflection on types in **com.example.orders.internal**.
- Other modules do not receive deep reflection rights into the **internal** package.
- The **opens** permission does not turn the **internal** package into an API that can be directly imported at compile time.

A package can be both **exports** and **opens** if both needs exist. However, grant only the exact permission required for each package; opening an entire package just so one framework can read a few fields weakens module boundaries unnecessarily.

## 3. Declaring `opens` in `module-info.java`

The **opens** directive is placed inside the module declaration in **module-info.java**. There are two main forms.

### 3.1. Opening a Package to All Modules

~~~java
module com.example.domain {
    opens com.example.domain.model;
}
~~~

Any other module can use deep reflection on types in the **com.example.domain.model** package. This approach is appropriate when multiple trusted frameworks or plugins need access to the same package and opening that permission broadly is an intentional architectural choice.

### 3.2. Opening a Package Selectively

~~~java
module com.example.domain {
    opens com.example.domain.model to
            com.example.json,
            com.example.persistence;
}
~~~

This is a qualified `opens`. Only modules **com.example.json** and **com.example.persistence** receive deep reflection rights into **com.example.domain.model**.

Qualified `opens` is usually the better choice when specific framework or integration modules are known. The names in the **to** clause are actual module names, typically declared in the **module-info.java** of the receiving modules.

### 3.3. `open module`

If every package in a module needs to be opened for reflection, you can declare:

~~~java
open module com.example.legacyintegration {
    requires java.sql;
    requires com.example.persistence;
}
~~~

**open module** opens all packages of the module for deep reflection from other modules. Directives such as **exports**, **requires**, **uses**, and **provides** retain their normal meanings.

An `open module` cannot declare additional **opens** directives inside it. If only one or a few packages need to be opened, use **opens** on individual packages to restrict permissions more clearly.

## 4. Using Reflection APIs to Check and Enable Access

Common reflection APIs:

- **Class.getDeclaredField(name):** finds a field declared directly in the class, including private fields.
- **Field.trySetAccessible():** attempts to allow reflection to bypass normal Java access checks. Returns `true` if access was enabled; returns `false` if it could not be enabled.
- **Field.setAccessible(true):** requests enabling access. If the module has not opened the required package, the operation may throw **InaccessibleObjectException**.
- **Field.get(object):** reads the field value after appropriate access has been established.
- **AccessibleObject.canAccess(object):** checks whether the reflection object can currently access the member with the supplied receiver.

**trySetAccessible()** is useful when the application wants to handle an unopened package in a controlled way. If it returns `false`, the program can report a clear configuration error or fall back to a public API instead of failing later.

Example:

~~~java
Field field = type.getDeclaredField("secret");
if (!field.trySetAccessible()) {
    throw new IllegalStateException("Package is not open to this module");
}
Object value = field.get(instance);
~~~

Calling **getDeclaredField()** alone does not mean reading a private field is permitted. Access is checked when the program attempts to bypass access checks or use the member. Therefore, check the result of **trySetAccessible()** before calling **get**, **set**, or the corresponding method.

**opens** does not alter a field's modifier and does not turn a private field into a public one. It grants permission for reflection in authorized modules to perform deep operations according to Java rules.

## 5. Scoping Permissions by Module and by Package

When investigating a reflection error, identify three pieces of information:

1. **Module containing the target class:** the module owning the package that has the field, constructor, or method the framework wants to access.
2. **Package containing the member:** the **opens** directive must open the exact package declaring the target class. Opening a parent package does not automatically open subpackages.
3. **Module performing reflection:** if using qualified `opens`, the module name in the **to** clause must match the module containing the reflection code at runtime.

For example, the following packages are three independent packages:

- **com.example.model**
- **com.example.model.internal**
- **com.example.model.internal.mapping**

Declaring **opens com.example.model.internal;** does not open **com.example.model.internal.mapping**. If a framework needs deep reflection into both packages, each package must be opened individually, or consider **open module** if the entire module genuinely needs to be open.

For applications using the classpath, libraries typically belong to the unnamed module. In that case, qualified `opens` in a module descriptor cannot list **ALL-UNNAMED** as a receiving module name. The **--add-opens** command-line option supports this case.

## 6. Using `--add-opens` When Runtime Configuration Is Needed

**--add-opens** is a JVM option to open a package to another module without modifying the source module's module descriptor. Syntax:

~~~text
--add-opens <source-module>/<package>=<target-module>
~~~

Example opening package **java.lang** of module **java.base** to all code running on the classpath:

~~~bash
java --add-opens=java.base/java.lang=ALL-UNNAMED -jar application.jar
~~~

Example opening an application's internal package to a specific framework module:

~~~bash
java --add-opens=com.example.domain/com.example.domain.internal=com.example.serializer -m com.example.app/com.example.app.Main
~~~

Keep these distinctions clear:

- **source-module** is the module owning the package to open.
- **package** is the exact package name, not a directory path.
- **target-module** is the module being granted permission; **ALL-UNNAMED** is used for libraries running in the unnamed module.
- This option takes effect at runtime for the launched process. It does not replace **exports** for compiling code that imports public APIs.

**--add-opens** is useful during legacy application migration or when third-party libraries do not yet fully support JPMS. Treat it as an intentional compatibility configuration: document the package, target module, reason it is needed, and the framework version expected to remove it.

Avoid adding a slew of JDK packages to the launch command just to make errors disappear. First look for supported public APIs instead of accessing internal implementations. For modules belonging to the application itself, prefer declaring required permissions in **module-info.java** so configuration is managed alongside source code.

## 7. Complete Example: Opening an Internal Package Only to the Reflecting Module

This example involves two named modules:

- **com.example.model** contains an object-creation API and an internal class with a private field.
- **com.example.inspector** uses reflection to read the private field. The `model` module opens its internal package only to the `inspector` module.

Directory structure:

~~~text
src/
  com.example.model/
    module-info.java
    com/example/model/api/CustomerFactory.java
    com/example/model/internal/CustomerRecord.java
  com.example.inspector/
    module-info.java
    com/example/inspector/Main.java
~~~

**File src/com.example.model/module-info.java:**

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.inspector;
}
~~~

**exports** allows module `inspector` to call the public factory. **opens** grants deep reflection permission into the internal package specifically to module `inspector`.

**File src/com.example.model/com/example/model/api/CustomerFactory.java:**

~~~java
package com.example.model.api;

import com.example.model.internal.CustomerRecord;

public final class CustomerFactory {
    private CustomerFactory() {
    }

    public static Object create(String email) {
        return new CustomerRecord(email);
    }
}
~~~

The factory returns **Object** so module `inspector` does not need to import the internal type. A public API can still instantiate internal objects and pass them across the module boundary.

**File src/com.example.model/com/example/model/internal/CustomerRecord.java:**

~~~java
package com.example.model.internal;

public final class CustomerRecord {
    private final String email;

    public CustomerRecord(String email) {
        this.email = email;
    }
}
~~~

The **email** field is private. The package **com.example.model.internal** is not exported; module `inspector` has deep reflection access solely because of the qualified `opens`.

**File src/com.example.inspector/module-info.java:**

~~~java
module com.example.inspector {
    requires com.example.model;
}
~~~

**File src/com.example.inspector/com/example/inspector/Main.java:**

~~~java
package com.example.inspector;

import com.example.model.api.CustomerFactory;
import java.lang.reflect.Field;

public class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        Object customer = CustomerFactory.create("customer@example.test");
        Field email = customer.getClass().getDeclaredField("email");

        if (!email.trySetAccessible()) {
            throw new IllegalStateException("Package is not open to this module");
        }

        System.out.println("Private email: " + email.get(customer));
    }
}
~~~

Compile both modules using JDK 17 or later, from the root directory containing **src**:

~~~bash
mkdir out
javac --release 17 --module-source-path src -d out -m com.example.model,com.example.inspector
java --module-path out -m com.example.inspector/com.example.inspector.Main
~~~

Exact output:

~~~text
Private email: customer@example.test
~~~

The output shows that module `inspector` can read the private field because the internal package was opened to the right module. If you remove the directive **opens com.example.model.internal to com.example.inspector;**, **trySetAccessible()** cannot enable deep reflection and the example stops with the message indicating the package is not open.

In real applications, avoid returning **Object** just to use reflection if the API can provide suitable business methods. This example intentionally uses `Object` to illustrate a scenario where a framework receives an instance via a public API but needs to read metadata or fields of an internal implementation.

## 8. Strong Encapsulation in Modern JDKs

JPMS was introduced in Java 9. Over subsequent releases, the JDK strengthened the encapsulation of internal packages. Starting in Java 17, strong encapsulation of JDK internal APIs is enforced by default under JEP 403.

This means applications should not rely on deep reflective access into JDK implementations as a stable contract. An older library might once have accessed private fields in **java.base** and only emitted a warning on older Java runtimes; when running on a modern JDK, that operation can be blocked.

When encountering **InaccessibleObjectException**, proceed in this order:

1. Identify the class, package, and source module named in the stack trace.
2. Identify the module performing reflection, or determine whether the library is running in the unnamed module.
3. Check whether a version of the framework supporting the target JDK is already available.
4. Look for a supported public API to replace accessing internal implementations.
5. If deep access cannot be removed yet, add a narrowly scoped **opens** or a temporary **--add-opens** for the exact module and package.
6. Document the reason and conditions for removing the compatibility setting; retest when upgrading the JDK or framework.

The **--illegal-access** option used during the early transition period of JPMS was removed in Java 17. Do not use it as a solution for new applications. If explicit runtime opening is needed, **--add-opens** is the corresponding option; if the module descriptor can be edited, declare **opens** in **module-info.java**.

## 9. Design and Operational Notes

- **Open the right package:** **opens** applies per package. Subpackages are not automatically opened with their parent package.
- **Restrict receiving modules:** qualified `opens` reduces access scope compared to opening a package to all modules.
- **Do not confuse with `exports`:** opening for reflection does not publish a public API for other modules to import at compile time.
- **Do not confuse with `open module`:** `open module` opens all packages for reflection; only use it when every package needs that permission.
- **Prefer public APIs:** if a framework can operate via constructors, getters, setters, or official extension APIs, consider that approach before granting deep reflection.
- **Track dependencies:** ORM frameworks, serializers, dependency injection containers, or testing tools may need packages opened to map or instantiate objects. Identify the module actually performing reflection before adding directives.
- **Verify runtime module names:** actual module names may differ from Maven/Gradle artifact names. Use the module descriptor or **jar --describe-module** to confirm when needed.
- **Review configuration per environment:** JVM arguments in IDEs, test runners, containers, and production may differ. Ensure **--add-opens** settings are passed to the right JVM process.
- **Do not open JDK packages indiscriminately:** accessing internal APIs can break across JDK updates. Migrate to supported APIs whenever possible.
- **Test access permissions:** write tests verifying the framework can read necessary members and tests confirming other packages remain closed if the architecture requires restricted access.

## 10. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| **trySetAccessible()** returns `false` | Package is not open to the reflecting module | Add qualified `opens` for the exact package and receiving module, or use a public API |
| **setAccessible(true)** throws **InaccessibleObjectException** | JPMS blocked bypassing access checks | Check source module, package, and target module; add **--add-opens** only when truly needed |
| Added **opens** but still fails | Opened the wrong package or wrong receiving module | Verify the target class's package and the module containing the reflection code |
| Java code cannot import a class in an opened package | Confused **opens** with **exports** | Add **exports** if compile-time public API access is required |
| Framework running on classpath is still blocked | Framework is in the unnamed module, but qualified `opens` lists only a named module | Consider **--add-opens=module/package=ALL-UNNAMED** in JVM arguments |
| Subpackage still cannot be deep-accessed | **opens** does not apply recursively to subpackages | Open each required package individually |
| Application relies on **--illegal-access** | Using a transitional option removed in Java 17 | Upgrade the framework and replace with a supported API or narrowly scoped **--add-opens** |
| All packages are open when only one package needs it | Overly broad use of **open module** | Switch to qualified `opens` for the needed package |

## 11. Checklist Before Declaring `opens`

- [ ] Identified the exact classes and packages that truly require deep reflection.
- [ ] Identified the source module owning the package.
- [ ] Identified the module performing reflection at runtime.
- [ ] Considered public APIs or integration approaches that do not require private access.
- [ ] Selected unqualified **opens**, qualified `opens`, or **open module** with the minimum required scope.
- [ ] Not using **opens** as a substitute for **exports** when importing public APIs is needed.
- [ ] If using **--add-opens**, placed the flag on the right JVM process and documented the reason.
- [ ] Not relying on **--illegal-access** or accessing legacy internal APIs.
- [ ] Examples and integration tests run on the target JDK.
- [ ] Verified other packages remain closed if architectural requirements demand access restrictions.

## 12. References

- [Java Language Specification — Module Declarations, §7.7](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7)
- [Java Language Specification — Module Imports and Exports, §7.7.2](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7.2)
- [Java SE API — java.lang.Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html)
- [Java SE API — AccessibleObject](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Java SE API — InaccessibleObjectException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
