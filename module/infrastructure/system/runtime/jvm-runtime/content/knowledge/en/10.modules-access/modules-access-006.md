# Reflection, MethodHandle, and Runtime Access Permissions

Java provides two important mechanisms for working with class members at runtime: **Reflection** and **MethodHandle**. Reflection allows inspecting classes, fields, methods, constructors, and annotations via runtime metadata. `MethodHandle` provides a typed reference to an operation such as invoking a method, reading a field, or instantiating an object, with access checks performed through a `Lookup` object.

Both mechanisms are governed by Java access rules and the JPMS module system. A member can exist in a class file and be discovered via reflection yet still remain inaccessible for deep access if the declaring module's package has not been opened. Understanding the differences among `exports`, `opens`, language access rules, and `Lookup` permissions helps build frameworks, dependency injection, serializers, plugins, and runtime diagnostic tools without relying on flawed assumptions about access rights.

## Objectives

After this lesson, you will be able to:

- Use Reflection to inspect classes, fields, methods, constructors, and annotations.
- Distinguish access under Java rules from enabling deep access permissions.
- Explain the roles of JPMS `exports`, `opens`, and related command-line options.
- Use `MethodHandles.Lookup` to create `MethodHandle` instances for appropriate operations.
- Distinguish when access checks occur for Reflection versus `MethodHandle`.
- Choose the appropriate mechanism for frameworks and systematically handle runtime access errors.

## 1. What Is Reflection Used For?

Reflection is an API that allows a program to inspect and interact with class structure at runtime. The core APIs live in the `java.lang` and `java.lang.reflect` packages.

From a `Class` object, a program can:

- Retrieve the class name, superclass, interfaces, and modifiers.
- List fields, methods, and constructors.
- Read annotations and generic metadata retained in the class file.
- Read or write field values.
- Invoke methods and instantiate objects.
- Inspect properties such as bridge, synthetic, varargs, and access permissions.

Example of inspecting a class:

~~~java
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class InspectType {
    public static void main(String[] args) {
        Class<?> type = java.util.ArrayList.class;

        System.out.println("name = " + type.getName());
        System.out.println("superclass = " + type.getSuperclass());

        for (Field field : type.getDeclaredFields()) {
            System.out.println("field: " + field);
        }

        for (Method method : type.getDeclaredMethods()) {
            System.out.println("method: " + method);
        }
    }
}
~~~

Reflection is especially useful when a framework does not know in advance which concrete classes an application will supply. For example, dependency injection can locate suitable constructors; serializers can iterate over fields; test frameworks can find annotated methods; plugin loaders can inspect implemented interfaces.

### 1.1. `getMethods` and `getDeclaredMethods`

These APIs have similar names yet different scopes:

| API | Result |
|---|---|
| `getFields()` | Public fields of the class and related superclasses/interfaces under reflection rules |
| `getDeclaredFields()` | Fields declared directly in the class, including private and package-private |
| `getMethods()` | Public methods of the class and inherited public methods |
| `getDeclaredMethods()` | Methods declared directly in the class, including non-public methods |
| `getConstructors()` | Public constructors declared in the class |
| `getDeclaredConstructors()` | All constructors declared directly in the class |

`getDeclared...` methods do not automatically return inherited members. Returned arrays also have no guaranteed stable order; do not rely on array index position to identify a member.

For example, `getDeclaredMethod` locates a directly declared method:

~~~java
Method method = type.getDeclaredMethod("calculate", int.class, int.class);
~~~

Argument types must match the declared parameter types. For a parameterless method, pass an empty `Class` array or omit type arguments.

### 1.2. What Does Reflection See from Generics?

Class files can retain generic metadata in the `Signature` attribute. Reflection can therefore supply both erased types and generic types:

~~~java
Field field = Repository.class.getDeclaredField("items");

System.out.println(field.getType());
System.out.println(field.getGenericType());
~~~

`getType()` returns the erased runtime type. `getGenericType()` can return `ParameterizedType`, `TypeVariable`, `WildcardType`, or `GenericArrayType` depending on the declaration.

Generic metadata reflects the declaration in the class file. It does not allow reliably determining the actual element type of an arbitrary collection instance after the object has been created.

## 2. Java Access Permissions and Reflection

Java has four common member access levels:

| Access Level | Language Scope |
|---|---|
| `public` | Accessible from appropriate places if the class and module permit |
| `protected` | Within the same package or by inheritance subject to Java rules |
| package-private | Within the same package |
| `private` | Within the declaring class, along with special nested-class/nestmate access rules |

Reflection does not eliminate these rules. Obtaining a `Field` or `Method` object from `getDeclaredField`/`getDeclaredMethod` does not mean the program already has permission to read or invoke that member.

Example:

~~~java
class Account {
    private String email = "user@example.test";

    private void refresh() {
        System.out.println("refreshing");
    }
}
~~~

A program can locate the private field:

~~~java
Field field = Account.class.getDeclaredField("email");
~~~

Yet `field.get(account)` is still subject to access checks. If the caller lacks access permission to the member under Java rules, the operation can throw `IllegalAccessException`.

## 3. Enabling Deep Access with `AccessibleObject`

`Field`, `Method`, and `Constructor` inherit from `AccessibleObject`. This API provides mechanisms to request bypassing part of the standard language access checks:

- `canAccess(receiver)` checks whether the current caller can access the member for the given receiver.
- `trySetAccessible()` attempts to enable deep access and returns `true` or `false`.
- `setAccessible(true)` requests enabling deep access; if the module disallows it, the operation can throw `InaccessibleObjectException`.

Example:

~~~java
import java.lang.reflect.Field;

public class ReadPrivateField {
    public static String readEmail(Account account)
            throws ReflectiveOperationException {
        Field field = Account.class.getDeclaredField("email");

        if (!field.trySetAccessible()) {
            throw new IllegalAccessException(
                    "Package containing Account is not open to the calling module");
        }

        return (String) field.get(account);
    }
}
~~~

This snippet succeeds only if the caller can enable deep access under module and runtime rules. In a simple classpath application, this is usually easier to achieve. With named modules, the package declaring `Account` may have to be opened to the caller's module.

### 3.1. `canAccess` and the Receiver

`canAccess` accepts the target object for instance members. For static members, pass `null`:

~~~java
Field instanceField = Account.class.getDeclaredField("email");
boolean instanceAllowed = instanceField.canAccess(account);

Field staticField = Settings.class.getDeclaredField("region");
boolean staticAllowed = staticField.canAccess(null);
~~~

Passing an incompatible receiver can cause `IllegalArgumentException`. `canAccess` checks access permissions at call time; it does not itself enable deep access.

### 3.2. `setAccessible` Is Not Permission to Bypass Every Boundary

Within the same module, code can enable deep access subject to API conditions. Across modules, this permission depends on how the package is opened.

For a member in another module's package, enabling deep access is generally permitted only if that package is open to the caller's module. If that condition is not met:

- `trySetAccessible()` returns `false`.
- `setAccessible(true)` can throw `InaccessibleObjectException`.

Calling `setAccessible(true)` does not turn an unopened package into an open one and does not alter module descriptors.

### 3.3. `InaccessibleObjectException` and `IllegalAccessException`

These two exceptions typically appear at different stages:

| Exception | Situation |
|---|---|
| `IllegalAccessException` | A reflection operation such as `Field.get`, `Method.invoke`, or `Constructor.newInstance` lacks required access permissions |
| `InaccessibleObjectException` | Deep access cannot be enabled via `setAccessible(true)` due to access restrictions, typically module-related |

If `trySetAccessible()` returns `false`, clearly report the class, member, and package/module missing permissions. Do not catch the failure and silently ignore it, as the framework could continue running with missing or inconsistent data state.

## 4. JPMS: Readability, Exports, and Opens

The Java Platform Module System (JPMS) adds module boundaries to the access model. In a named module, a package can be declared as exported to other modules, or opened to permit deep reflection.

Three concepts must be distinguished:

- **Readability:** whether the caller module has a readability relationship to the module containing the target API.
- **Exports:** the package is published so code in other modules can use public types and members under language rules.
- **Opens:** the package is opened for deep runtime reflection, including accessing non-public members when other conditions permit.

### 4.1. `exports` for Regular API Access

Suppose a model module has:

~~~java
module com.example.model {
    exports com.example.model.api;
}
~~~

An application module declares its dependency:

~~~java
module com.example.app {
    requires com.example.model;
}
~~~

The application can use public types in `com.example.model.api` under Java access rules. Unexported internal packages do not become regular APIs for other modules.

`exports` does not mean every private field in the package can be read by frameworks using reflection. It publishes APIs under regular access rules without granting deep access to all members.

### 4.2. `opens` for Deep Reflection

If a framework needs to read private fields in an internal package, the module can open the package specifically to the framework module:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.orm;
}
~~~

In this example:

- `com.example.model.api` is an API exported for regular access.
- `com.example.model.internal` is opened to `com.example.orm` so the framework can perform deep reflection under Java conditions.

`opens` does not automatically expose the package for direct usage by other source code. It primarily grants runtime reflective access.

### 4.3. `open module`

A module can be declared as an `open module` to open all of its packages for deep reflection:

~~~java
open module com.example.model {
    exports com.example.model.api;
}
~~~

This is broader than per-package `opens`. Use it only when the module genuinely needs to permit broad deep framework access; opening individual packages to specific modules provides tighter permission scoping.

### 4.4. Modules on the Classpath

Classes running on the classpath belong to the unnamed module of their corresponding class loader. Unnamed modules expose packages more broadly than named modules and typically encounter fewer JPMS barriers to deep reflection. When moving a library from the classpath to the module path, access behavior can change because packages become subject to named module `exports` and `opens` rules.

This is a common reason legacy frameworks work on the classpath yet encounter `InaccessibleObjectException` after an application moves to the module path or adopts a JDK with stronger encapsulation.

## 5. Command-Line Options for Adjusting Module Boundaries

When a library's module descriptor cannot yet be modified, the JVM provides options to support deployment or migration:

| Option | Effect |
|---|---|
| `--add-reads` | Adds a readability relationship between two modules |
| `--add-exports` | Exports a package to a target module at runtime |
| `--add-opens` | Opens a package for deep reflection from a target module |

Example:

~~~bash
java --add-opens com.example.model/com.example.model.internal=com.example.orm -m com.example.app/com.example.app.Main
~~~

The `--add-opens` option has the form:

~~~text
--add-opens source.module/package=target.module
~~~

It opens the specified package from the source module to the target module. This is a runtime permission and does not modify `module-info.class` inside the original JAR.

Another example:

~~~bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED -jar legacy-tool.jar
~~~

This example exposes an internal package to unnamed modules to support a legacy application. JDK internal APIs are not stable contracts; depending on them can cause errors during JDK upgrades. Prefer public APIs or update libraries so these widening options are unnecessary.

Do not add these options indiscriminately just to make errors disappear. Identify the exact source module, package, target module, and required operation. Use the narrowest scope needed.

## 6. What Is `MethodHandle`?

`MethodHandle` is a typed object representing an invocable operation, such as:

- Calling an instance or static method.
- Calling a constructor.
- Reading or writing an instance/static field.
- Performing certain transformations or handle combinations.

`MethodHandle` resides in the `java.lang.invoke` package. Unlike `Method` in Reflection, a `MethodHandle` has a `MethodType` defining its parameter types and return type. The JVM can optimize invocations based on this type and associated metadata.

A `MethodHandle` does not automatically have permission to access every member. Permissions are checked when creating the handle via `MethodHandles.Lookup`.

## 7. `MethodHandles.Lookup` and Access Permissions

`Lookup` is an object representing the access privileges of a calling context. It determines which members can be found and converted into a `MethodHandle`.

### 7.1. `MethodHandles.lookup()`

`lookup()` returns a `Lookup` bound to the class calling this method. The lookup typically holds access privileges matching the calling source location, including the ability to access private members within that class itself.

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HandleExample {
    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        var lengthHandle = lookup.findVirtual(
                String.class,
                "length",
                MethodType.methodType(int.class)
        );

        int length = (int) lengthHandle.invokeExact("runtime");
        System.out.println(length);
    }
}
~~~

`findVirtual` locates an instance method and takes a `MethodType` describing parameter types and return type. In this example, `String.length` takes no parameters and returns `int`.

### 7.2. `publicLookup()`

`publicLookup()` provides a `Lookup` with restricted public privileges. It is appropriate when only public members of public types in properly exported packages need to be accessed. It is not a way to access private or package-private members.

### 7.3. `privateLookupIn()`

`privateLookupIn(targetClass, lookup)` creates a `Lookup` with private privileges inside `targetClass` if module and access conditions are satisfied. Across named module boundaries, the caller module must read the target module and the target's package must be open to the caller module.

This means `opens` in a module descriptor may be needed when a framework in another module wants to create a `MethodHandle` to a private member.

A created `Lookup` is a capability carrying specific access rights. Do not share a private `Lookup` or handles with broader privileges than the recipient needs.

## 8. Finding and Creating a `MethodHandle`

`MethodHandles.Lookup` provides multiple `find...` methods for different member kinds:

| API | Operation |
|---|---|
| `findVirtual` | Finds a dynamically dispatched instance method |
| `findStatic` | Finds a static method |
| `findSpecial` | Finds a method invoked with special semantics, e.g., `super` calls |
| `findConstructor` | Finds a constructor |
| `findGetter` | Creates a handle to read an instance field |
| `findSetter` | Creates a handle to write an instance field |
| `findStaticGetter` | Creates a handle to read a static field |
| `findStaticSetter` | Creates a handle to write a static field |

`MethodType` describes the handle's signature. Example:

~~~java
MethodType type = MethodType.methodType(
        String.class,
        String.class,
        int.class
);
~~~

The `MethodType` above describes a method taking `String` and `int` and returning `String`.

### 8.1. Creating a Handle for a Static Method

~~~java
class TextTools {
    static String repeat(String text, int count) {
        return text.repeat(count);
    }
}

MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle repeat = lookup.findStatic(
        TextTools.class,
        "repeat",
        MethodType.methodType(
                String.class,
                String.class,
                int.class
        )
);

String result = (String) repeat.invoke("JVM", 2);
~~~

The `Lookup` must have access permission to the method. If the method is non-public, the privileges of the lookup class, package, module, and member modifiers determine whether the handle can be found.

### 8.2. Creating Handles for a Field

~~~java
class UserProfile {
    public String name;
}

MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle getter = lookup.findGetter(
        UserProfile.class,
        "name",
        String.class
);
MethodHandle setter = lookup.findSetter(
        UserProfile.class,
        "name",
        String.class
);

UserProfile user = new UserProfile();
setter.invoke(user, "Minh");
String name = (String) getter.invoke(user);
~~~

The getter's parameter type includes the `UserProfile` receiver and returns `String`. The setter takes the receiver along with the `String` value and returns `void`.

### 8.3. Creating a Handle to a Private Member via `privateLookupIn`

The example below assumes the package containing `Account` is open to the caller's module:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup callerLookup = MethodHandles.lookup();
MethodHandles.Lookup privateLookup =
        MethodHandles.privateLookupIn(Account.class, callerLookup);

MethodHandle emailGetter = privateLookup.findGetter(
        Account.class,
        "email",
        String.class
);

String email = (String) emailGetter.invokeExact(account);
~~~

If the package is not open or the caller module lacks the required readability relationship, `privateLookupIn` can fail with `IllegalAccessException`. Knowing a field's name is not enough to gain access to it.

## 9. `invokeExact` and `invoke`

`MethodHandle` has two key invocation methods:

- `invokeExact` requires the call-site types to match the handle's `MethodType` exactly.
- `invoke` allows the JVM to apply certain type conversions under `asType` rules to adapt the call-site types to the handle's type.

These are signature-polymorphic methods. Parameter types and return type at the call site are recorded by the compiler into the call's bytecode descriptor.

Example:

~~~java
MethodHandle length = MethodHandles.lookup().findVirtual(
        String.class,
        "length",
        MethodType.methodType(int.class)
);

int exact = (int) length.invokeExact("JVM");
int adapted = (int) length.invoke("JVM");
~~~

With `invokeExact`, the `int` return-type cast is an essential part of the call-site signature. If the call site expects `Object` or uses a parameter type differing from the `MethodType`, the call can throw `WrongMethodTypeException`.

`invoke` offers broader type adaptation, yet conversions must still be valid. It does not turn an incompatible type into a valid one.

### 9.1. Where Do Access Checks and Type Checks Occur?

For a `MethodHandle` created with a `Lookup`:

1. `Lookup` checks access permissions when finding the member and creating the handle.
2. If handle creation succeeds, the handle carries the granted privilege.
3. Each `invoke`/`invokeExact` checks call-site type compatibility under the respective rules.
4. Target invocation executes according to the handle's semantics.

Thus, a `MethodHandle` can be viewed as a capability: whoever holds the handle can perform the operation it represents, within the bounds of type compatibility and target object state.

## 10. How Do Reflection and `MethodHandle` Differ?

| Aspect | Reflection | MethodHandle |
|---|---|---|
| Representation object | `Method`, `Field`, `Constructor` | `MethodHandle` |
| Type description | Member metadata; arguments passed via `Object[]` in many APIs | Explicit `MethodType` |
| Access check | During reflection operations; may require enabling deep access via `AccessibleObject` | During handle creation via `Lookup` |
| Invoking a method | `Method.invoke(receiver, args...)` | `invoke` or `invokeExact` |
| Target exception handling | `Method.invoke` typically wraps target exceptions in `InvocationTargetException` | Target exception is thrown directly per handle behavior |
| Data types | Often involves boxing/unboxing and `Object` | Statically typed, can use primitives directly |
| Composing operations | Primarily inspects and invokes members | Can filter, combine, adapt types, and compose handles |
| Typical use cases | Inspection tools, annotations, metadata-driven frameworks | Typed dynamic invocation, adapters, dispatch, and runtime optimization |

Do not conclude that `MethodHandle` is always faster than Reflection in every program. Performance depends on the JDK, usage patterns, call-site stability, warmup, and JIT optimizations. Choose based on semantics, access-permission model, and maintainability first; optimize only after measuring a representative workload.

### 10.1. Exception Differences

Reflection:

~~~java
try {
    method.invoke(target, arguments);
} catch (InvocationTargetException e) {
    Throwable original = e.getCause();
    // Handle exception thrown by the target method
}
~~~

`MethodHandle`:

~~~java
try {
    handle.invokeExact(target);
} catch (Throwable error) {
    // Exception from target operation is propagated directly
}
~~~

Calls to `invoke` and `invokeExact` are declared to throw `Throwable`, so calling code typically needs to catch or declare it appropriately.

## 11. Reflection and `MethodHandle` in a Modular Environment

When a framework runs inside a named module and accesses a class belonging to another module, three layers of conditions must be checked:

1. Whether the caller can see the target module and type under appropriate module relationships.
2. Whether the package is exported for ordinary API access or opened for deep reflection.
3. Whether the member satisfies `public`/`protected`/package-private/`private` rules and `Lookup` permissions.

For example, the model module:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.entity to com.example.orm;
}
~~~

ORM module:

~~~java
module com.example.orm {
    requires com.example.model;
}
~~~

The ORM framework can use deep reflection or `privateLookupIn` to access private members in `com.example.model.entity` under the opened conditions. Another module needing only public APIs should use only `com.example.model.api`.

If the entity package is not open to the ORM:

- Reflection can find the `Field` via `getDeclaredField`, yet `trySetAccessible()` returns `false`.
- `setAccessible(true)` can throw `InaccessibleObjectException`.
- `privateLookupIn` can fail with `IllegalAccessException`.

This is a module boundary configuration error, not an error caused by an incorrect field or method name.

## 12. Process for Diagnosing Runtime Access Errors

When Reflection or `MethodHandle` fails, inspect in this order:

1. Record the class name, member name, modifiers, and declaring package.
2. Determine whether the class belongs to a named module or unnamed module; record the module names of both caller and target.
3. Check module descriptors: `requires`, `exports`, and `opens`.
4. For reflection, check `canAccess` and `trySetAccessible` results; distinguish `IllegalAccessException` from `InaccessibleObjectException`.
5. For `MethodHandle`, identify which class created the `Lookup`, what privileges it holds, and whether it has sufficient access to the target.
6. If using `privateLookupIn`, verify that the caller module reads the target module and the target package is open to the caller.
7. If a temporary option is required, use `--add-opens` or `--add-exports` for the exact package and target module.
8. Prefer fixing module descriptors or updating frameworks to use public APIs when possible; avoid opening the whole module if only one package needs access.

Error messages usually include the blocked module and package names. Preserve the full message during diagnosis because it identifies the exact direction in which the package must be opened.

## 13. Notes When Designing Frameworks

Reflection and `MethodHandle` are powerful tools, yet they increase a framework's coupling to application class structure. Several principles help keep systems more stable:

- Prefer public constructors, methods, or APIs designed for extension before accessing private fields.
- If deep reflection is needed, document which packages require `opens` and which framework modules must be granted permission.
- Use `trySetAccessible` to handle missing permissions deliberately.
- Do not ask users to open all packages in a module if only one internal package is needed.
- Create private `Lookup` instances only in components that require those privileges; avoid distributing overly powerful `Lookup` instances or private `MethodHandle` objects unnecessarily.
- Cache metadata or handles when appropriate, while accounting for class loaders and class lifetimes to avoid retaining unused class loaders.
- Filter out bridge or synthetic methods when enumerating source APIs if the framework's goal requires it; retain them when analyzing actual dispatch.
- Test on both classpath and module path if a library claims to support both deployment modes.

A `MethodHandle` can be passed to another component as a capability. When handing over a handle, consider whether the recipient genuinely needs permission to invoke that operation.

## 14. Combined Example: A Framework Reading a Configuration Field

Suppose a framework needs to read a private field of an application-provided configuration class. With Reflection:

~~~java
Field field = AppConfig.class.getDeclaredField("endpoint");
if (!field.trySetAccessible()) {
    throw new IllegalStateException(
            "Application module must open the configuration package to the framework");
}

String endpoint = (String) field.get(config);
~~~

With `MethodHandle`:

~~~java
MethodHandles.Lookup lookup = MethodHandles.privateLookupIn(
        AppConfig.class,
        MethodHandles.lookup()
);

MethodHandle getter = lookup.findGetter(
        AppConfig.class,
        "endpoint",
        String.class
);

String endpoint = (String) getter.invokeExact(config);
~~~

In both cases, the package containing `AppConfig` must permit deep access from the framework module. The difference is that Reflection performs the operation through `Field` and its accessible state, whereas `MethodHandle` creates a typed handle with permissions verified at creation time.

If the framework only needs the value through an API, a better option is usually providing a public getter or configuration interface. Then the application does not need to open internal packages to the framework.

## 15. Common Misconceptions

1. **"If `getDeclaredField` finds a field, it can read the field."** False. Discovering metadata and having access permission are two separate steps.
2. **"`setAccessible(true)` always bypasses `private`."** False. JPMS can block deep reflection if the package is not open to the caller.
3. **"`exports` and `opens` are the same."** False. `exports` publishes APIs under regular access rules; `opens` permits deep reflection at runtime.
4. **"Opening a package to one module means every module can access it."** False. Qualified `opens` can restrict recipient modules.
5. **"`MethodHandles.lookup()` always has private access to every class."** False. A `Lookup` is bound to its calling context and limited by class, package, and module.
6. **"`privateLookupIn` only needs the class name."** False. Across named module boundaries, readability and a package opened to the caller are also required.
7. **"`MethodHandle` checks private access permissions on every invocation."** Typically access permissions are checked when creating the handle via `Lookup`; the created handle carries that privilege.
8. **"`MethodHandle` is always faster than Reflection."** Cannot be generalized. Must be measured on the actual JDK and workload.
9. **"Unnamed modules and named modules share the same encapsulation policy."** False. Named modules enforce explicit `exports`/`opens` boundaries; unnamed modules expose packages more broadly.

## Conclusion

Reflection enables inspecting and manipulating class structures at runtime. `MethodHandle` provides typed operations created through the privileges of `MethodHandles.Lookup`. Both are governed by Java modifiers and module boundaries; discovering a member does not automatically grant permission to access it.

In JPMS, `exports` serves regular API access, whereas `opens` grants deep reflection permission for specified packages. Reflection uses `AccessibleObject` to check or request deep access; `MethodHandle` verifies permissions when creating handles via `Lookup`. When designing frameworks or investigating runtime errors, identify the exact caller module, target module, package, modifiers, and required access type. Prefer public APIs and open packages only to the narrowest scope needed.
