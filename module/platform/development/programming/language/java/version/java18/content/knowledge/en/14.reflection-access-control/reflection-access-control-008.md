# Named Modules, Unnamed Modules, and Purposeful Package Opening Configuration

## Lesson Objectives

In modern Java, finding a `Field` or `Method` via Core Reflection **does not mean** being permitted to read, write, or invoke that member. Beyond `public`, `protected`, package-private, and `private` access levels, the Java Platform Module System (JPMS) also determines which packages are **exported** for public API usage and which packages are **opened** for *deep reflection*.

This lesson belongs to the **Reflection Access Control** chapter of module `JAVA_VERSION_JAVA18`. The module explores Java 18 changes that remain useful on modern JDKs, including default UTF-8, Simple Web Server, Javadoc snippets, name resolution, Reflection, and MethodHandles. Within the scope of this lesson, we use current JPMS/Core Reflection contracts without relying on tricks that break into JDK internals or obsolete access-relaxation mechanisms. Java 18's JEP 416 changed how Core Reflection is implemented on top of method handles, yet did not remove the public module-access rules explained below.

After this lesson, you will be able to:

- Distinguish **named modules**, **unnamed modules**, and **automatic modules**.
- Explain the role of `requires`, `exports`, `opens`, and `open module` across access layers.
- Distinguish permission to call public APIs from permission to access private members via reflection.
- Configure `opens package to named.module` following the principle of least privilege.
- Use `--add-opens source.module/package=target.module` and `ALL-UNNAMED` purposefully when needed.
- Inspect modules and package-opening state via `Class.getModule()`, `Module.isNamed()`, and `Module.isOpen()`.
- Distinguish `canAccess`, `trySetAccessible`, `setAccessible`, `IllegalAccessException`, and `InaccessibleObjectException`.
- Compile a two-named-module example yourself and compare outcomes before and after opening a package.

## 1. A Module Is the Unit of Access Encapsulation

A Java class at runtime belongs to a `java.lang.Module` object. You can query it directly:

~~~java
Module module = String.class.getModule();
System.out.println(module.getName());  // java.base
System.out.println(module.isNamed());  // true
~~~

`java.base` is a **named module** of the JDK. If an application class is compiled and run on the **class path** in the traditional way, that class normally belongs to the **unnamed module** of its corresponding class loader:

~~~java
Module ownModule = MyMain.class.getModule();
System.out.println(ownModule.isNamed()); // false, if MyMain is on the class path
System.out.println(ownModule.getName()); // null, if it is an unnamed module
~~~

This does not mean all code on the classpath always shares a single `Module` across every class loader: there can be multiple unnamed modules, as each class loader can define an unnamed module. Also do not confuse an **unnamed module** with an **unnamed package**: a class in a named package can still belong to an unnamed module.

### 1.1. Three Common Categories

| Module Kind | How It Typically Appears | Characteristics Regarding Packages |
| --- | --- | --- |
| Explicit named module | Has `module-info.java` or a corresponding descriptor on the module path | Access rights depend on declared or additionally configured `exports` and `opens` |
| Unnamed module | Code on the class path, without an assigned JPMS name | All packages of the module are exported and opened; high compatibility with non-modular code |
| Automatic module | JAR without `module-info.class` treated automatically as a module on the module path | **Has a module name**, yet all packages are exported and opened to aid gradual migration to JPMS |

An automatic module is **not** an unnamed module. `Module.isNamed()` returns `true` for an automatic module, even though its export/open reach is broader than a strictly encapsulated explicit named module.

### 1.2. Readability and Visibility Are Not the Same

In `module-info.java`:

~~~java
module demo.inspector {
    requires demo.domain;
}
~~~

`requires demo.domain` makes module `demo.domain` **readable** by module `demo.inspector` in the dependency graph. However, it **does not** automatically grant access to all packages/classes/members of `demo.domain`.

The access layer still depends on whether a package is exported/opened to the calling module and what access level the member has. For Core Reflection, the `AccessibleObject` specification has a subtle detail: when checking reflective access to a member, Java language checks are performed assuming readability, rather than simply applying all `requires` rules of ordinary linking. This **does not** mean `requires` or module resolution can be ignored when compiling/running a modular application.

## 2. How Does `exports` Differ from `opens`?

Consider a module providing domain objects:

~~~java
module demo.domain {
    exports demo.api;
    opens demo.model to demo.inspector;
}
~~~

These two directives serve two different purposes.

### 2.1. `exports`: Providing a Public API

~~~java
exports demo.api;
~~~

Code in another module can reference `public` types of `demo.api` by name at compile time, provided module readability requirements are met. `public` members are accessible under Java rules, including through normal reflection.

However, **exporting a package does not grant deep reflection access to private fields/private methods** of classes in that package for callers in another module. If you have a `private String token` in a public class inside an exported-only package, `Field.trySetAccessible()` from another module generally cannot enable bypass based on `exports` alone.

### 2.2. `opens`: Permitting Deep Reflection at Runtime

~~~java
opens demo.model to demo.inspector;
~~~

This configuration allows module `demo.inspector` to perform deep reflection on classes/members in package `demo.model`, per the `AccessibleObject` contract. It **does not** turn classes in the package into an API that can be normally imported from module `demo.inspector` at compile time.

The unqualified form:

~~~java
opens demo.model;
~~~

opens that package to **all modules**. The form with `to`:

~~~java
opens demo.model to demo.inspector;
~~~

opens only to the named module(s) listed (multiple names may be comma-separated). When you know which framework or tool needs deep reflection, prefer the **qualified opens** form to limit scope.

### 2.3. Decision Table

| Configuration of Package `demo.model` | Import Public Type from Another Module | Deep Reflection into Private Member from Another Module |
| --- | --- | --- |
| Neither exported nor opened | No | No |
| `exports demo.model;` | Yes, if module dependencies match | Not from export alone |
| `exports demo.model to demo.client;` | Only the listed modules | Not from export alone |
| `opens demo.model;` | Not from `opens` alone at compile time | Yes, when conforming to the Reflection contract |
| `opens demo.model to demo.inspector;` | Not from `opens` alone at compile time | Yes for `demo.inspector` |
| Both `exports` and `opens` | Public API accessible per export | Deep reflection per opened targets |

**Note:** `opens` also affects reflective access to public types at runtime. This table emphasizes the most important difference between a *compile-time public API* and *deep reflection*. Do not interpret "not exported" as "can never be accessed via reflection": an opened package can be reflected even if it is not exported.

### 2.4. `open module` Is Broader Than Individual `opens`

You can write:

~~~java
open module demo.domain {
    exports demo.api;
}
~~~

Then **every package** in the module is opened for deep reflection. This is a much broader choice than `opens demo.model to demo.inspector`. Inside an `open module`, separate `opens` directives may not be declared: module grammar forbids it.

`open module` is useful for modules intentionally designed for broad reflective framework access, yet is not a good default setting for libraries wanting clear encapsulation.

## 3. Current Permission-Checking APIs

Public APIs allow inspection without relying on internal JDK fields:

~~~java
Class<?> type = ...;
Module owner = type.getModule();
Module caller = Inspector.class.getModule();

System.out.println(owner.isNamed());
System.out.println(owner.getName());
System.out.println(owner.isOpen(type.getPackageName(), caller));
System.out.println(owner.isExported(type.getPackageName(), caller));
~~~

### 3.1. `Module.isOpen(package, target)` and `Module.isOpen(package)`

- `isOpen(package, target)` answers whether the package is open at least to module `target`.
- `isOpen(package)` only checks **unqualified** opening.
- `opens demo.model to demo.inspector` can make `isOpen("demo.model", inspectorModule)` return `true`, while `isOpen("demo.model")` returns `false`.
- For an unnamed module, packages are broadly opened to all modules; the corresponding `isOpen` methods return `true`.
- `isOpen` does not check whether `target` reads the owning module.

Therefore, do not rely solely on `owner.isOpen(package)` to conclude whether a named caller has been granted qualified `opens`.

### 3.2. `canAccess`, `trySetAccessible`, `setAccessible`

~~~java
Field field = target.getClass().getDeclaredField("note");

System.out.println(field.canAccess(target)); // caller's current usage permission
boolean enabled = field.trySetAccessible();   // attempt enabling bypass if contract allows
if (enabled) {
    System.out.println(field.get(target));
}
~~~

| API | Role | On Failure |
| --- | --- | --- |
| `AccessibleObject.canAccess(receiver)` | Checks whether the current caller can use this reflected member | Returns `false` if inaccessible; throws `IllegalArgumentException` if receiver is invalid |
| `trySetAccessible()` | Attempts to enable the flag suppressing Java language access checks | Returns `false` if unable to enable due to access/module limits |
| `setAccessible(true)` | Requests enabling the same mechanism, not automatically granted | Throws `InaccessibleObjectException` if unable to enable |
| `Field.get(receiver)` or `Method.invoke(receiver, ...)` | Executes the reflective action | Can throw `IllegalAccessException` if insufficient permission and bypass not enabled |

Several subtle points:

1. `getDeclaredField()` can find metadata for a private field, yet finding it does not mean having permission to read it.
2. `trySetAccessible()` changes the access flag on **the reflected object** (if permitted), does not change `private` to `public` in source, and does not edit `module-info`.
3. A package opened to the calling module **permits** enabling bypass; it does not make every private field suddenly pass access checks before `trySetAccessible()` is called.
4. For instance fields/methods, `canAccess(receiver)` requires a compatible receiver. For static fields/methods or constructors, `null` must be passed.
5. `AccessibleObject.isAccessible()` is deprecated because its name is misleading: it reflects the bypass flag, **not** a check of the caller's access permission. On modern JDKs, use `canAccess` and `trySetAccessible`.

## 4. Complete Example: Two Named Modules, Opening the Right Package to the Right Caller

The example has two modules:

- `demo.domain` provides a public factory in package `demo.api` and keeps the data-holding class in package `demo.model`.
- `demo.inspector` uses the public factory to receive an object, then reads a private field via reflection.

We **do not export package `demo.model`**. Instead, that package is **conditionally opened** to the inspector module.

### 4.1. Source Structure

~~~text
src/
├── demo.domain/
│   ├── module-info.java
│   └── demo/
│       ├── api/
│       │   └── CustomerFactory.java
│       └── model/
│           └── Customer.java
└── demo.inspector/
    ├── module-info.java
    └── demo/
        └── inspector/
            └── InspectMain.java
~~~

### 4.2. Data-Providing Module

`src/demo.domain/module-info.java`:

~~~java
module demo.domain {
    exports demo.api;
    opens demo.model to demo.inspector;
}
~~~

`src/demo.domain/demo/model/Customer.java`:

~~~java
package demo.model;

public final class Customer {
    private final String note;

    public Customer(String note) {
        this.note = note;
    }
}
~~~

`src/demo.domain/demo/api/CustomerFactory.java`:

~~~java
package demo.api;

import demo.model.Customer;

public final class CustomerFactory {
    private CustomerFactory() {
    }

    public static Object create() {
        return new Customer("example-only");
    }
}
~~~

Note: `demo.api` is exported, so module inspector can `import demo.api.CustomerFactory`. `demo.model` is not exported, so module inspector cannot import `demo.model.Customer` as a normal dependency, even though class `Customer` is declared `public`.

The factory returns `Object` so external code does not need to name `Customer`. The actual object can still be inspected via `getClass()`.

### 4.3. Reflection-Inspecting Module

`src/demo.inspector/module-info.java`:

~~~java
module demo.inspector {
    requires demo.domain;
}
~~~

`src/demo.inspector/demo/inspector/InspectMain.java`:

~~~java
package demo.inspector;

import demo.api.CustomerFactory;
import java.lang.reflect.Field;

public final class InspectMain {

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Object customer = CustomerFactory.create();
        Class<?> type = customer.getClass();

        Module owner = type.getModule();
        Module caller = InspectMain.class.getModule();

        System.out.println("owner: " + owner.getName());
        System.out.println("caller: " + caller.getName());
        System.out.println("named: " + owner.isNamed());
        System.out.println("open to caller: "
                + owner.isOpen("demo.model", caller));
        System.out.println("open to all: "
                + owner.isOpen("demo.model"));

        Field note = type.getDeclaredField("note");

        System.out.println("canAccess before: "
                + note.canAccess(customer));

        boolean enabled = note.trySetAccessible();
        System.out.println("trySetAccessible: " + enabled);

        System.out.println("canAccess after: "
                + note.canAccess(customer));

        if (enabled) {
            System.out.println("note: " + note.get(customer));
        }
    }
}
~~~

### 4.4. Compiling and Running

From the directory containing `src/`:

~~~bash
javac --module-source-path src -d mods -m demo.domain,demo.inspector
java --module-path mods -m demo.inspector/demo.inspector.InspectMain
~~~

Expected output:

~~~text
owner: demo.domain
caller: demo.inspector
named: true
open to caller: true
open to all: false
canAccess before: false
trySetAccessible: true
canAccess after: true
note: example-only
~~~

Explanation:

1. `owner.isNamed()` is true because `Customer` belongs to named module `demo.domain`.
2. `isOpen("demo.model", caller)` is true because the package is opened to `demo.inspector`.
3. `isOpen("demo.model")` is false because the package is **not** unconditionally opened to all modules.
4. `Field.getDeclaredField("note")` obtains metadata for the private field.
5. `canAccess(customer)` is initially false because the member remains `private` and the bypass flag is not yet enabled.
6. `trySetAccessible()` succeeds thanks to qualified opens.
7. After enabling the flag, `Field.get(customer)` reads the sample data.

**Key takeaway:** opening a package does not change a member's modifiers on its own. It permits the caller to use APIs supporting bypass when genuinely needed and permitted.

### 4.5. Removing `opens` to Observe the Error

Try changing `demo.domain`'s descriptor to:

~~~java
module demo.domain {
    exports demo.api;
    // Does not open demo.model.
}
~~~

Recompile and re-run both commands from Section 4.4. The important output lines will change:

~~~text
open to caller: false
open to all: false
canAccess before: false
trySetAccessible: false
canAccess after: false
~~~

There is no `note: example-only` line because the example checks `enabled` before reading the field. If `trySetAccessible()` is replaced with `setAccessible(true)` in this situation, the call can throw `InaccessibleObjectException`. Trying `note.get(customer)` when bypass is not permitted can produce `IllegalAccessException`.

The error is not in `getDeclaredField()`; metadata can still be found. What is denied is **deep access** from another module into an unopened package.

## 5. Configuring `--add-opens` When You Cannot Yet Edit module-info

Sometimes you own a tool, framework, or deployment configuration yet cannot edit the `module-info.java` of the data-providing module. The Java launcher has an option:

~~~text
--add-opens source.module/package=target.module
~~~

For example, after removing the `opens` directive from `demo.domain`, we can permit our inspector via a runtime option:

~~~bash
java --module-path mods --add-opens demo.domain/demo.model=demo.inspector -m demo.inspector/demo.inspector.InspectMain
~~~

Then package `demo.model` is additionally opened to `demo.inspector` **during this run**, even without an `opens` directive in `module-info`.

### 5.1. Opening for Code on the Class Path

`ALL-UNNAMED` is a special value indicating **all unnamed modules**, typically including code running on the class path:

~~~bash
java --add-opens demo.domain/demo.model=ALL-UNNAMED ...
~~~

This value **does not** mean "all modules": a tool running inside named module `demo.inspector` is not granted deep reflection merely because you opened to `ALL-UNNAMED`.

If only one named module needs permission, specify that exact name:

~~~text
--add-opens demo.domain/demo.model=demo.inspector
~~~

If both a named framework and a classpath library need permission, configure the necessary targets. However, treat every permission opening as a design and maintenance decision, not a trick to bypass authorization issues.

### 5.2. Distinguishing Three Commonly Confused Options

| Mechanism | What Permission Does It Grant? | Does It Resolve Deep Reflection on Private Fields? |
| --- | --- | --- |
| `requires demo.domain;` | Module read relationship, for Java module dependencies | No |
| `--add-exports demo.domain/demo.model=demo.inspector` | Lets the target module use the package's public types/members per access rules | Not from export alone |
| `--add-opens demo.domain/demo.model=demo.inspector` | Opens the package for reflective access by the target module | Can permit `trySetAccessible()` on private members per contract |

`--add-exports` is not a synonym for `--add-opens`. If the error is `InaccessibleObjectException` when attempting to open a private member in a package of a named module, **adding an export does not solve the missing deep reflection permission**.

### 5.3. Do Not Revert to Obsolete Mechanisms

On modern JDKs, do not rely on `--illegal-access` to broadly open internal JDK packages: that option is obsolete and is no longer an effective access-relaxation tool. If a dependency still requires deep reflection into JDK internals, prefer upgrading it to use public APIs; only use `--add-opens` at the specific package level when there is a clear compatibility reason and you understand the risks.

Nor should you arbitrarily open internal JDK packages merely because a test fails. This lesson focuses on your own application packages, with access granted purposefully.

## 6. Unnamed Modules: Easy to Reflect Own Packages, Yet Cannot Break Any Named Module

To see how an unnamed module works, create a separate example on the class path.

`src-plain/demo/classpath/ClassPathMain.java`:

~~~java
package demo.classpath;

import java.lang.reflect.Field;

public final class ClassPathMain {
    public static void main(String[] args) throws Exception {
        PlainBox box = new PlainBox();
        Module owner = PlainBox.class.getModule();

        System.out.println("module named: " + owner.isNamed());
        System.out.println("module name: " + owner.getName());
        System.out.println("package open: "
                + owner.isOpen("demo.classpath"));

        Field note = PlainBox.class.getDeclaredField("note");
        System.out.println("before: " + note.canAccess(box));
        System.out.println("enabled: " + note.trySetAccessible());
        System.out.println("after: " + note.canAccess(box));
        System.out.println("note: " + note.get(box));
    }
}

final class PlainBox {
    private final String note = "sample";
}
~~~

Compile and run on the class path:

~~~bash
javac -d out src-plain/demo/classpath/ClassPathMain.java
java -cp out demo.classpath.ClassPathMain
~~~

Expected output:

~~~text
module named: false
module name: null
package open: true
before: false
enabled: true
after: true
note: sample
~~~

Explanation:

- `PlainBox` belongs to an unnamed module because it runs on the class path.
- An unnamed module exports and opens its packages to all modules. In this example, the caller is also in the same unnamed module so `trySetAccessible()` can succeed.
- Field `note` remains `private`. It is only readable after enabling bypass.
- When code on the class path tries deep reflection **into another named module**, access depends on whether **the target's owning module** opens the package to unnamed callers.

This example does not prove that "the classpath is always allowed to read every field in the JDK or every named module". It only illustrates the rules applying to packages **residing inside an unnamed module**.

## 7. Verifying `ALL-UNNAMED` with a Caller on the Class Path

From the two-named-module example in Section 4, keep `demo.domain` with descriptor:

~~~java
module demo.domain {
    exports demo.api;
    opens demo.model to demo.inspector;
}
~~~

Now `demo.model` is only opened to **named module `demo.inspector`**, not to all classpath code.

Create a third program in an **unnamed module** that can call the public factory yet wants to reflect the private field.

`src-plain/demo/classpath/ClasspathInspect.java`:

~~~java
package demo.classpath;

import demo.api.CustomerFactory;
import java.lang.reflect.Field;

public final class ClasspathInspect {

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Object customer = CustomerFactory.create();
        Class<?> type = customer.getClass();

        Module owner = type.getModule();
        Module caller = ClasspathInspect.class.getModule();

        System.out.println("caller named: " + caller.isNamed());
        System.out.println("owner open to caller: "
                + owner.isOpen("demo.model", caller));

        Field note = type.getDeclaredField("note");
        boolean enabled = note.trySetAccessible();
        System.out.println("enabled: " + enabled);

        if (enabled) {
            System.out.println("note: " + note.get(customer));
        }
    }
}
~~~

### 7.1. Compiling the Classpath Caller

Suppose module `demo.domain` has already been compiled into `mods/demo.domain` as in Section 4:

~~~bash
javac --module-path mods --add-modules demo.domain -d out src-plain/demo/classpath/ClasspathInspect.java
~~~

`--add-modules demo.domain` ensures the module is included in the graph and public package `demo.api` is available to the classpath caller.

### 7.2. Running When Not Yet Opened to Unnamed Modules

~~~bash
java --module-path mods --add-modules demo.domain -cp out demo.classpath.ClasspathInspect
~~~

Output:

~~~text
caller named: false
owner open to caller: false
enabled: false
~~~

Even though `CustomerFactory` is an exported public API, private members of `Customer` in package `demo.model` remain unopened to the unnamed caller. This demonstrates that **an unnamed module opens its own packages to all modules**, rather than being allowed to freely deep-reflect into every other named module.

### 7.3. Running When Purposefully Opened to `ALL-UNNAMED`

~~~bash
java --module-path mods --add-modules demo.domain --add-opens demo.domain/demo.model=ALL-UNNAMED -cp out demo.classpath.ClasspathInspect
~~~

Output:

~~~text
caller named: false
owner open to caller: true
enabled: true
note: example-only
~~~

Only one package of `demo.domain` is additionally opened to unnamed modules. This is completely different from turning `demo.domain` into an `open module`, because `open module` opens **all** packages.

**Note on broad permissions:** `ALL-UNNAMED` does not designate a single JAR. It covers every eligible unnamed module in the runtime process, including classpath libraries other than the intended tool. When possible, convert tools requiring deep reflection into named modules and use qualified opens to that exact module.

## 8. Automatic Modules Are Named Modules, Not Unnamed Modules

When a JAR without a module descriptor is placed on the **module path** under the automatic module mechanism, the JVM can treat it as an **automatic named module**.

Key characteristics:

- `Module.isNamed()` is `true`.
- Its name can come from `Automatic-Module-Name` in the manifest or be derived from the JAR filename per module path rules.
- An automatic module can be named in `requires` of another module.
- It normally reads other modules in the configuration, including unnamed modules.
- Packages of an automatic module are broadly **exported and opened** to support gradual transition to JPMS.

Therefore:

| Characteristic | Unnamed Module | Automatic Module |
| --- | --- | --- |
| Has a JPMS name | No | Yes |
| `Module.isNamed()` | `false` | `true` |
| `Module.getName()` | `null` | Module name |
| Exported/opened packages | All packages | All packages |
| Can be named in `requires` | No | Yes |
| Configure `opens p to named.target` via `module-info.java` | No | Only when converted to an explicit named module with a descriptor |
| Suitable for applying least-privilege opening policy | Not via `module-info` | Needs conversion to an explicit named module |

**An automatic module is a transitional step**, not proof that a library is strictly encapsulated. Placing a regular JAR onto the module path can change module identity while its packages remain broadly exported and opened.

You can observe module identity:

~~~java
Module module = SomeLibraryClass.class.getModule();

System.out.println(module.isNamed());
System.out.println(module.getName());

if (module.getDescriptor() != null) {
    System.out.println(module.getDescriptor().isAutomatic());
}
~~~

For an unnamed module, `getDescriptor()` returns `null`; for an explicit named module, `isAutomatic()` returns `false`. `SomeLibraryClass` here is a placeholder for a class from an actual library, not a JDK-provided class.

## 9. Designing Package Opening Configurations Following Least Privilege

An application can use Reflection in many situations: an ORM reading entity private fields, dependency injection invoking constructors, a serializer accessing properties, a test framework inspecting state, or a plugin manager reading annotations. Not every scenario needs deep reflection.

### 9.1. Ask Before Opening

1. Does the framework need to access a **public API** or **private/package-private members**?
2. Which module does the target class belong to? Use `targetClass.getModule()` to verify instead of guessing from the package name.
3. Is the caller executing reflection inside a named, automatic, or unnamed module?
4. Can a public constructor, getter, factory, interface, or purposeful API replace private reflection?
5. If deep reflection must be used, **which package** contains the member needing access?
6. Can it be opened only to **one named module** via `opens package to framework.module`?
7. Does permission belong in the source descriptor or only temporarily via a launcher option?
8. Is there a plan to review and narrow any `--add-opens` currently in use?

### 9.2. Common Configurations

| Need | Preferred Choice | Avoid |
| --- | --- | --- |
| Expose library API | `exports demo.api;` | `opens`ing all packages just to expose public APIs |
| Named framework needs private fields | `opens demo.model to framework.module;` | `opens demo.model;` if not needed by every caller |
| Classpath tool temporarily needs deep reflection | Controlled `--add-opens demo.domain/demo.model=ALL-UNNAMED` | Opening many packages or JDK internals unconditionally |
| Unsure which package needs reflection | Measure actual errors and consult framework docs | Automatically converting the whole module into an `open module` |
| Same-module code reads private members via reflection | `trySetAccessible()` after evaluating need | Opening packages outside the module unnecessarily |

### 9.3. `Module.addOpens` Is Not "Arbitrarily Open Any Module"

`Module.addOpens(package, targetModule)` can update package-opening permissions at runtime under valid conditions, yet it does not let any caller automatically open a secret package of another module at will. This API has a contract checking the caller and the module owning the package.

If you control the source of the providing module, `module-info.java` is usually the clearest and easiest to review. If a framework supports a controlled self-registration/opening mechanism, evaluate it based on the framework's public API and contract rather than undocumented internal behavior.

### 9.4. Opens Does Not Permit Every Kind of Operation

Granting deep reflection **does not mean** every operation is permitted:

- `Field.get` and `Field.set` still depend on member kind, data types, receiver, and specific restrictions.
- Certain `final` fields cannot be altered via reflective write access even when the bypass flag is enabled; policies on final fields continue to be tightened in modern JDKs.
- `Method.invoke` can throw exceptions from target method execution, or report argument/receiver errors.
- `MethodHandles.privateLookupIn` relates to package openness yet has other `Lookup` and module conditions, not a way to bypass JPMS.

The example in this lesson **only reads** a private field. That is sufficient verification of package opening permission without relying on modifying `final` field values.

## 10. Step-by-Step Reflection Error Diagnostic Workflow

When encountering `InaccessibleObjectException` or `IllegalAccessException`, do not rush to add unrestricted `--add-opens`.

### Step 1 — Identify the Member's Owner

~~~java
Class<?> targetType = target.getClass();
Module source = targetType.getModule();

System.out.println("module=" + source.getName());
System.out.println("package=" + targetType.getPackageName());
~~~

If inspecting a `Method`/`Field` belonging to a superclass or interface, use `member.getDeclaringClass()` to identify **the module containing the class declaring the member**, rather than assuming the receiver's module.

### Step 2 — Identify the Module Actually Calling Reflection

~~~java
Module callingModule = InspectMain.class.getModule();
System.out.println("caller=" + callingModule.getName());
System.out.println("named=" + callingModule.isNamed());
~~~

With frameworks, the actual caller may be a class inside the framework library, not the business-code class creating instances. Find **the module of the code calling `trySetAccessible()`**, rather than inferring from the application class.

### Step 3 — Check Whether the Package Is Open to the Caller

~~~java
Class<?> declaringClass = field.getDeclaringClass();
Module owner = declaringClass.getModule();
Module caller = InspectMain.class.getModule();

System.out.println(owner.isOpen(
        declaringClass.getPackageName(), caller));
~~~

If the result is `false` and you genuinely need private access from another module, consider `opens package to caller.module` or a `--add-opens` scoped to the exact package/target.

### Step 4 — Check Direct Access and Bypass

~~~java
boolean direct = field.canAccess(receiver);
boolean enabled = field.trySetAccessible();

System.out.println("direct=" + direct);
System.out.println("enabled=" + enabled);
~~~

Do not call `field.get(receiver)` after `enabled=false` if the caller lacks direct access. Branch handling or report a clear configuration error.

### Step 5 — Classify Errors Accurately

| Symptom | Typical Meaning | Resolution |
| --- | --- | --- |
| `getDeclaredField` finds it yet `canAccess` is false | Metadata is readable; direct action is blocked | Check modifiers, receiver, and module |
| `trySetAccessible` is false | Cannot enable bypass under current permissions | Check whether the package is open to the caller |
| `setAccessible(true)` throws `InaccessibleObjectException` | Bypass request denied | Do not add random flags; identify owner package/target |
| `Field.get` throws `IllegalAccessException` | Member access action is unpermitted | Check access and bypass state |
| `canAccess` throws `IllegalArgumentException` | Wrong receiver type or improper `null` usage | Use proper object for instance members; `null` for static/constructors |
| `NoSuchFieldException` | Requested member not found on queried class | Check name, declaring class, inheritance, and `getDeclaredField` usage |
| Compile error importing an unexported package's class | Missing export or using internal API outside public contract | Use purposeful public API; do not swap `opens` for `exports` |

### Step 6 — Verify Consequences and Scope Limits

After adding `opens` or `--add-opens`, re-run tests and confirm:

- Only necessary modules are granted permission.
- Internal packages are not exported more broadly than intended.
- Normal code still accesses through public APIs rather than private reflection.
- Other errors such as wrong argument types or missing members are not masked by permission configs.
- For test frameworks or serializers, test cases run in the exact class loader and runtime module graph matching production.

## 11. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| "Having `requires` lets you read every private field of a dependency." | `requires` only establishes a module read relationship. | Check `opens` and `AccessibleObject` permissions. |
| "`exports` and `opens` are the same." | Export serves public APIs; opens serves runtime reflective access. | Pick the right mechanism for the need. |
| "If a package is exported, `setAccessible(true)` on a private member always succeeds." | Export is insufficient to deep-reflect private members from another module. | Open only the exact package when genuinely needed. |
| "`opens p to inspector` also opens to all classpath code." | Qualified opens only grants access to the named module(s) listed. | Use `ALL-UNNAMED` if the caller is an unnamed module with valid reason. |
| "`ALL-UNNAMED` includes all named modules too." | This value targets unnamed modules only. | Named callers must be explicitly named. |
| "A class in a named package must belong to a named module." | A named package differs from a named module. | Use `Class.getModule().isNamed()`. |
| "An automatic module is just an unnamed module." | An automatic module has a name and can be `requires`ed. | Inspect descriptor and module identity. |
| "`Module.isOpen(p)` false means nobody can deep-reflect." | A package can be conditionally opened to another module. | Use `isOpen(p, callerModule)`. |
| "`trySetAccessible()` turns a private member into public." | It only enables bypass on the reflected object if allowed. | Do not view it as changing modifiers or module descriptors. |
| "Finding `Field` means you can read its value." | Metadata discovery and field access are two different steps. | Check `canAccess` and `trySetAccessible`. |
| "`--add-exports` fixes every `InaccessibleObjectException`." | Deep reflection requires package-opening permission, not just public export. | Use `--add-opens` for the exact package/target if needed. |
| "`open module` can declare extra `opens p`." | Java grammar forbids `opens` inside `open module`. | Choose one of the two strategies. |
| "`--illegal-access` is the modern solution to open JDK internals." | The option is obsolete and does not relax access on modern JDKs. | Upgrade dependencies; only use purposeful `--add-opens` when needed. |
| "Opens means you can modify every `final` field." | Deep reflection permission and reflective mutation permission differ. | Do not depend on reflective writes to `final` fields. |

## 12. Self-Assessment Exercises

### Exercise 1 — Does a Public API Need opens?

Module:

~~~java
module demo.lib {
    exports demo.api;
}
~~~

`demo.client` has `requires demo.lib`, and only needs to call a public method of a public class in `demo.api`. Does `opens demo.api` need to be added?

**Answer:** No. Export already serves the public API. Only consider `opens` if deep reflection into non-public members from another module is required.

### Exercise 2 — Is Export Enough for Private Reflection?

Package `demo.api` is exported, yet `public class Service` has `private String key`. A caller in another module finds the field via `getDeclaredField("key")`. Relying on export alone, is `trySetAccessible()` guaranteed to succeed?

**Answer:** No. Finding metadata does not grant deep access. The package must be opened to the caller (or satisfy another condition of the `AccessibleObject` contract, such as being in the same module).

### Exercise 3 — Qualified opens

~~~java
module demo.domain {
    opens demo.model to demo.inspector;
}
~~~

Suppose `owner` is `demo.domain`, `inspector` is module `demo.inspector`, and `other` is another named module:

~~~java
owner.isOpen("demo.model", inspector); // ?
owner.isOpen("demo.model", other);     // ?
owner.isOpen("demo.model");            // ?
~~~

**Answer:** Respectively `true`, `false`, `false`. This is qualified opens, not unconditional opening.

### Exercise 4 — Classpath Caller

A tool running from the classpath needs private reflection into `demo.domain/demo.model`, yet the package is only opened to named `demo.inspector`. Does the tool have automatic permission?

**Answer:** No. If approved, use the runtime option:

~~~text
--add-opens demo.domain/demo.model=ALL-UNNAMED
~~~

`ALL-UNNAMED` is broader than granting to a single named module, so document the reason clearly.

### Exercise 5 — Automatic Module

A JAR without `module-info.class` is treated as an automatic module on the module path. What does `Module.isNamed()` return? Are its packages broadly exported/opened?

**Answer:** `true` and yes. An automatic module has a name, yet all packages are exported/opened to aid gradual migration to JPMS.

### Exercise 6 — Before and After Bypass

Package `demo.model` is opened to `demo.inspector`. Field `Customer.note` is private. Before calling `trySetAccessible()`, is `field.canAccess(customer)` from the inspector guaranteed to be `true`?

**Answer:** No. In the example, `canAccess` is initially `false`. `trySetAccessible()` succeeds thanks to `opens`, after which the field can be read on the reflected object.

### Exercise 7 — Two Exceptions

Distinguish two different situations:

1. `setAccessible(true)` cannot enable bypass because of JPMS.
2. `Field.get(receiver)` is called when the caller lacks permission and has not enabled bypass.

**Answer:** The first case can throw `InaccessibleObjectException`; the second case can throw `IllegalAccessException`.

### Exercise 8 — Choosing the Minimal Configuration

Framework `demo.inspector` only needs private access to `demo.model`. Which configuration should you choose?

~~~java
open module demo.domain {
    exports demo.api;
}
~~~

or:

~~~java
module demo.domain {
    exports demo.api;
    opens demo.model to demo.inspector;
}
~~~

**Answer:** The second configuration grants permission for the exact package and target module. `open module` broadly opens all packages to every module.

### Exercise 9 — Module of Runtime Class or Declaring Member?

The runtime object belongs to a subclass, yet the private field is declared in a superclass. To determine which module/package needs to be opened, do you use `receiver.getClass()` or `field.getDeclaringClass()`?

**Answer:** Use `field.getDeclaringClass()` and then retrieve `getModule()` and `getPackageName()`. Field permissions depend on the class **declaring the member**, not automatically the receiver's module.

### Exercise 10 — Package Is Open, Do All Operations Succeed?

`source.isOpen(packageName, caller)` returns `true`. Can you assert that every `Method.invoke` and `Field.set` will succeed?

**Answer:** No. Valid receiver/arguments, appropriate bypass state when accessing non-public members, and other member conditions are still required. Opening a package also does not guarantee `final` fields can be modified.

## 13. Checklist Before Opening a Package

- [ ] Identified the module of the **class declaring the member**, not guessed from the runtime class.
- [ ] Identified whether the caller invoking reflection is in a named, automatic, or unnamed module.
- [ ] Distinguished public API needs (`exports`) from private reflection (`opens`).
- [ ] Preferred public APIs, factories, or interfaces if possible.
- [ ] If opens is needed, chose **specific package** and **specific target**.
- [ ] If using `ALL-UNNAMED`, understood the scope covers multiple libraries on the classpath.
- [ ] Verified with `Module.isOpen(package, caller)` and `trySetAccessible()`.
- [ ] Do not use deprecated `isAccessible()` or obsolete `--illegal-access`.
- [ ] Confirmed reflective operations still obey member restrictions.
- [ ] Have tests for both opened and denied cases.
- [ ] If using `--add-opens`, recorded the reason, configuration location, and when to review narrowing it.

## Summary

- **Named modules** have explicit export/open policies. **Unnamed modules** export/open their own packages; **automatic modules** have names yet export/open packages broadly.
- `requires` establishes a module read relationship; `exports` serves public APIs; `opens` enables reflective access, including the ability to enable deep access when the contract is satisfied.
- `opens p to target.module` limits permission by caller. `opens p` opens to all modules; `open module` opens all packages and cannot use additional `opens` directives.
- `getDeclaredField` reads metadata, `canAccess` checks current permissions, `trySetAccessible` attempts to enable bypass, and `setAccessible(true)` can throw `InaccessibleObjectException` when prohibited.
- `Module.isOpen(package, caller)` is the right check for qualified opens; `isOpen(package)` does not reflect permissions granted specifically to named callers.
- `--add-opens source/package=target` is a useful runtime configuration when needed, yet `ALL-UNNAMED` does not mean all named modules.
- Do not confuse `--add-exports` with `--add-opens`, do not use obsolete `--illegal-access`, and do not open an entire module just to handle one private field.
- Prefer public APIs, minimal package-opening configurations, and testing on the application's actual module graph/class loader.
- JPMS/Core Reflection contracts still apply on modern JDKs; there is no need to rely on pre-JEP 416 Reflection implementation details.

## Official Reference Sources

1. [Oracle — Java Language Specification, Java SE 26, Section 7.7 Module Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.7): named/unnamed modules, `requires`, `exports`, `opens`, and `open module`.
2. [Oracle — AccessibleObject, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `canAccess`, `trySetAccessible`, `setAccessible`, and caller-based reflective access.
3. [Oracle — Module, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): `isNamed`, `getName`, `isOpen`, `isExported`, and `addOpens`.
4. [Oracle — ModuleDescriptor, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleDescriptor.html): normal/open/automatic modules and exported/opened packages.
5. [Oracle — Migrating from JDK 8 to Later JDK Releases, Java SE 26](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html): how to use `--add-opens` and `--add-exports` when migrating applications.
6. [Oracle — The java Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): module path, `--add-modules`, and launcher options.
7. [OpenJDK — JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): strong encapsulation and removal of obsolete broad relaxation mechanisms.
8. [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Core Reflection implementation change in Java 18, without losing the public API contract.
