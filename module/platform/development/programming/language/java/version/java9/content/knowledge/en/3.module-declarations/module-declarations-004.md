# Declaring open module and Reflection Opening Scope

JPMS controls two distinct types of access: normal API access between modules and deep access via reflection. `exports` exposes a package so code in other modules can use public types; `opens` allows code in specified modules to perform deep access via reflection into a package. If an entire module is opened using `open module`, every package in the module is opened for reflection.

Choosing the opening scope should follow the actual needs of the framework or reflective component. Opening only the exact packages and target modules keeps implementations encapsulated, reduces coupling to internal details, and maintains clear JPMS boundaries.

The content below focuses on current JPMS syntax and behavior. Examples can run with Java 17 or later.

## Learning Objectives

After this lesson, you will be able to:

- Explain the purpose of `open module` and the `opens` directive.
- Distinguish `opens` from `exports` and understand why opening a package does not mean exposing an API.
- Choose between `opens package;`, `opens package to module;`, and `open module`.
- Understand how reflection uses `trySetAccessible()`, constructors, and fields across modules.
- Use `--add-opens` appropriately when runtime configuration is needed.
- Inspect reflective access errors and restrict opening scope in a controlled manner.

## 1. Why does JPMS need a reflection-opening mechanism?

### 1.1. Strong encapsulation and reflection

A module typically keeps implementation classes in non-exported packages. This prevents other modules from directly accessing types in those packages under normal Java access rules.

However, some libraries require reflection to perform their work. For example, a JSON mapping library may need to read fields, a dependency injection container may need to invoke constructors, or an ORM may need to instantiate objects and read state through metadata.

If a package is kept strictly encapsulated, other modules may be unable to perform deep access on non-public members. JPMS provides `opens` so a module can explicitly permit this type of reflective access.

### 1.2. API access and deep access are two distinct needs

Distinguish between:

- An application calling a public method exposed by a module: this is API usage.
- A framework looking up a private field, private constructor, or internal method via reflection: this is deep access.
- An application trying to import a class in a non-exported package: this is normal code access and is not granted merely because the package is open.

`opens` serves the second need. It does not turn a package into a public API and does not replace `exports`.

## 2. Distinguishing exports and opens

| Capability | `exports` | `opens` |
| --- | --- | --- |
| Allow other modules to use public types in the package normally | Yes | No |
| Allow public API access across module boundaries | Yes | Does not grant this permission |
| Allow deep reflection into non-public members | No, exporting alone is insufficient | Yes, according to opened scope |
| Used to publish an API contract | Yes | No |
| Can be restricted to target modules | Yes, qualified exports | Yes, qualified opens |

A package can be both exported and opened if it serves both needs. For example, an API package may need normal invocation by an application and deep access by a specific framework. In that case, the two directives express two separate permissions.

### 2.1. exports

Example:

~~~java
module customer.api {
    exports com.acme.customer.api;
}
~~~

Other modules can declare `requires customer.api;` and use public types belonging to the exported package. Private members remain protected; `exports` does not automatically allow a framework to read or modify private fields via deep reflection.

Exports can be restricted to one or more modules:

~~~java
module customer.api {
    exports com.acme.customer.api to customer.app;
}
~~~

This is a qualified export. It restricts which modules can access the API in the normal way.

### 2.2. opens

Open a package to all modules at runtime:

~~~java
module customer.model {
    opens com.acme.customer.internal;
}
~~~

Open a package to a specific module:

~~~java
module customer.model {
    opens com.acme.customer.internal to customer.mapper;
}
~~~

The second directive is a qualified opens. Only module `customer.mapper` is granted deep reflective access into that package.

Opening a package does not export it for normal Java code. If `customer.app` needs to import a public type in the package, the module must still export that package appropriately.

### 2.3. Scope of qualified opens

Qualified opens is the option to consider when you know exactly which module needs reflection. It limits access to the package and avoids opening internals to every module.

The target module name must match the module name in the consumer's module descriptor. If a framework runs in the unnamed module on the classpath, `ALL-UNNAMED` can be used with the `--add-opens` command-line option; module descriptors do not declare `ALL-UNNAMED` as a normal module name.

## 3. open module: opening all packages

### 3.1. Syntax

A module can be declared as open:

~~~java
open module customer.model {
    requires java.sql;
    exports com.acme.customer.api;
}
~~~

The `open` keyword at the beginning of the module declaration makes all packages in the module open for deep reflection from other modules. This applies to both existing packages and packages added later.

An open module can still use `exports` to expose a normal API. The two mechanisms remain distinct: `open` opens reflection across all packages; `exports` allows access to public types under module rules.

### 3.2. open module does not mean exporting every package

This is an easy point to misunderstand:

- Every package of an open module is opened for reflection.
- Packages are not automatically exported.
- Other modules still cannot import types in non-exported packages as normal API.
- The module still declares dependencies with `requires`, and can declare `uses` or `provides` when needed.

An open module should not be used merely to "make all access errors disappear". It opens a very broad reflection scope and diminishes the strong encapsulation benefits of JPMS.

### 3.3. Limitations of open module

When a module already uses the `open` keyword, do not declare additional individual `opens` directives in the module descriptor. All packages are already opened by the module declaration itself; if you need to select specific packages or target modules, use a regular module with targeted `opens` directives.

Use an open module when nearly every package in the module genuinely requires deep access from frameworks or reflective components. If only a few packages require reflection, qualified opens usually expresses intent much more accurately.

## 4. How does reflection work with opens?

### 4.1. Retrieving metadata and accessing members are two separate steps

Reflection can look up classes, constructors, methods, or fields via APIs such as:

- `Class.forName(...)`
- `getDeclaredConstructor(...)`
- `getDeclaredMethod(...)`
- `getDeclaredField(...)`

Retrieving metadata does not mean deep access to the member is permitted. Before invoking a non-public constructor or reading a non-public field across module boundaries, reflective code needs the appropriate permission.

Since Java 9, `AccessibleObject.trySetAccessible()` lets code attempt to enable access. It returns `true` when access can be enabled; if the package is not appropriately opened, it returns `false`. `setAccessible(true)` can throw `InaccessibleObjectException` when module checks cannot be satisfied.

### 4.2. Conditions for deep reflection access

For a package belonging to another named module, deep reflection requires that package to be opened to the module performing reflection. The opening can come from:

- `opens package;` in the module descriptor.
- `opens package to target.module;` if the calling module is the specified target.
- `open module ...` if the whole module is open.
- Runtime option `--add-opens` at launch.

Beyond package-opening permission, the application still needs a way to locate and use the appropriate object. `opens` does not instantiate objects on its own, does not replace dependency injection, and does not automatically make another module an architectural dependency.

### 4.3. Access error example

Suppose module `model.module` has a `Person` class with a private field. If the package is not opened to the calling module, `trySetAccessible()` cannot enable deep access to that field. When calling `setAccessible(true)`, the program may receive `InaccessibleObjectException`.

The right fix is to identify the module that truly needs reflection and open the necessary package to that module, after considering whether an API can replace deep access.

## 5. Runnable example: qualified opens for a specific module

The example has two modules:

- `model.module`: contains the Person class in an internal package, without exporting the package.
- `inspector.app`: uses reflection to instantiate Person and read a private field.

Directory structure:

~~~text
src/
├── model.module/
│   ├── module-info.java
│   └── com/acme/model/internal/Person.java
└── inspector.app/
    ├── module-info.java
    └── com/acme/inspector/Main.java
~~~

### 5.1. Module model.module

File `src/model.module/module-info.java`:

~~~java
module model.module {
    opens com.acme.model.internal to inspector.app;
}
~~~

The package is opened exclusively to `inspector.app`. It is not exported, so the package remains an internal detail with respect to normal Java access.

File `src/model.module/com/acme/model/internal/Person.java`:

~~~java
package com.acme.model.internal;

import java.util.Objects;

public final class Person {
    private final String name;

    public Person(String name) {
        this.name = Objects.requireNonNull(name);
    }
}
~~~

### 5.2. Module inspector.app

File `src/inspector.app/module-info.java`:

~~~java
module inspector.app {
    requires model.module;
}
~~~

The application declares a dependency on the module containing the class. It does not import Person because the internal package is not exported.

File `src/inspector.app/com/acme/inspector/Main.java`:

~~~java
package com.acme.inspector;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;

public final class Main {
    public static void main(String[] args) throws Exception {
        Class<?> type =
                Class.forName("com.acme.model.internal.Person");

        Constructor<?> constructor =
                type.getDeclaredConstructor(String.class);

        if (!constructor.trySetAccessible()) {
            throw new IllegalStateException(
                    "Constructor package is not open");
        }

        Object person = constructor.newInstance("An");

        Field name = type.getDeclaredField("name");
        if (!name.trySetAccessible()) {
            throw new IllegalStateException(
                    "Field package is not open");
        }

        System.out.println("private name=" + name.get(person));
        System.out.println("model module=" + type.getModule().getName());
    }
}
~~~

The application looks up the class by name, enables access on the constructor and field, and reads the value. This succeeds because the package is specifically opened to `inspector.app`.

### 5.3. Compiling and running with Java 17+

From the directory containing `src`:

~~~bash
javac --release 17 --module-source-path src -d out -m model.module,inspector.app
java --module-path out -m inspector.app/com.acme.inspector.Main
~~~

Stdout output:

~~~text
private name=An
model module=model.module
~~~

If the `opens com.acme.model.internal to inspector.app;` directive is removed, `trySetAccessible()` cannot enable deep access to the constructor and field in this example. Because the package is not exported either, the application cannot use Person as a normal API type.

## 6. Comparing the three ways to open packages

| Declaration | Scope | When appropriate |
| --- | --- | --- |
| `opens p;` | All modules get reflection access to package p | Multiple modules genuinely need deep access to the same package |
| `opens p to m;` | Only module m gets reflection access to package p | The exact framework or calling module is known |
| `open module m { }` | All packages of the module are opened to all modules | Most packages require deep reflection |

When designing a module, start from the specific packages and target modules needing access. Only widen the scope when a concrete requirement cannot be met by a narrower opening.

## 7. --add-opens when launch-time configuration is needed

### 7.1. Syntax

The `--add-opens` option can open a package for a single launch without editing the module descriptor:

~~~bash
java --add-opens model.module/com.acme.model.internal=inspector.app --module-path out -m inspector.app/com.acme.inspector.Main
~~~

General structure:

~~~text
--add-opens source.module/package=target.module
~~~

Multiple target modules can be specified according to the option's syntax. `ALL-UNNAMED` is a special target when the calling code resides in the unnamed module, typically code running on the classpath.

### 7.2. When to use?

`--add-opens` is suitable for:

- Confirming which packages a framework needs opened.
- Supporting migration of a legacy application to JPMS when a library's module descriptor cannot yet be modified.
- Configuring a specific runtime environment when an integrated component has known reflection requirements.

For applications under your own control, prefer declaring `opens` explicitly in the module descriptor of the package-owning module. Command-line options are launch-specific configuration and need to be managed in scripts or deployment configurations.

### 7.3. What --add-opens does not do

- Does not add a `requires` dependency.
- Does not export the package for normal Java access.
- Does not modify source code or the module descriptor.
- Does not fix a poorly designed API.
- Should not be added broadly across many packages without identifying actual needs.

## 8. Choosing the opening scope in real projects

1. Identify which framework or module performs reflection.
2. Identify the specific packages the framework needs to access.
3. Check whether the framework can use constructors, accessors, or public APIs instead of private fields.
4. If deep reflection is required, prefer qualified opens for the target module.
5. Only use `opens p;` when multiple modules need deep access to the same package.
6. Only use `open module` when most or all packages need to be opened.
7. If the module descriptor cannot be modified yet, test `--add-opens` in a controlled runtime environment.
8. After configuring, test on the exact JDK and framework versions used in deployment.

Every opening directive should have a clear rationale. When a framework or reflection feature no longer needs a package, narrow or remove the corresponding directive.

## 9. Common mistakes

- **Using exports to fix private access errors:** export only exposes public APIs; use opens if deep reflection is truly needed.
- **Assuming opens allows importing a package:** opens does not replace exports.
- **Opening the entire module for a single private field:** use qualified opens for the specific package and target module.
- **Forgetting the application's requires declaration:** opens does not replace module dependencies.
- **Not checking the return value of trySetAccessible():** handle the false case before reading or invoking a member.
- **Calling setAccessible(true) and ignoring the error:** InaccessibleObjectException indicates that the module boundary does not allow deep access.
- **Adding too many --add-opens flags to launch commands:** overly broad scope weakens encapsulation and hides reflective dependencies.
- **Opening both API and internal packages simultaneously without reason:** open only the packages frameworks genuinely need to deeply access.

## 10. Self-assessment checklist

- [ ] Can explain the difference between exports and opens.
- [ ] Can write an `opens package;` directive and a qualified opens directive.
- [ ] Can explain that open module opens all packages for deep reflection.
- [ ] Understand that open module does not automatically export packages.
- [ ] Know the restriction on opens inside an open module declaration.
- [ ] Can use `trySetAccessible()` and handle when it returns false.
- [ ] Understand why reflection requires a package to be opened to the calling module.
- [ ] Can compile and run the two-module example.
- [ ] Know how to use `--add-opens` as a clearly scoped runtime configuration.
- [ ] Choose the narrowest opening scope that satisfies framework requirements.
