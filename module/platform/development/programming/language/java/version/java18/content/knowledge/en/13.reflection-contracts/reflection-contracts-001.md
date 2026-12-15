# Class, Method, Constructor, and Field: Required Metadata for Dynamic Invocation

> **Learning context:** This lesson belongs to the **Reflection Contracts** chapter of the `JAVA_VERSION_JAVA18` module. Among the Java 18 topics that remain useful on modern JDKs, JEP 416 changed how the JDK implements *core reflection* based on method handles, but the public contracts of `Class`, `Method`, `Constructor`, and `Field` remain the foundation for checking types, finding members, and invoking code selected at runtime. This lesson focuses on officially supported APIs, how to verify metadata, exceptions, and access boundaries; it does not rely on internal APIs or legacy behavior.

## 1. What metadata does Reflection need?

In a normal invocation, the compiler typically knows the class, constructor, and method:

~~~java
GreetingService service = new GreetingService("Hello");
String result = service.greet("Java");
~~~

With **dynamic invocation**, the class name or method name may come from configuration, a framework, a plugin mechanism, or a runtime data mapping system. In that case, the application needs to answer each question before execution:

1. **What type is this?** — `Class<?>`.
2. **Which constructor should create the object?** — `Constructor<?>`.
3. **Which method should be called, with what parameter signature?** — `Method`.
4. **Which field should be read or written, and of what type?** — `Field`.
5. **Is the member accessible from the current call site?** — modifiers, Java access rules, and module boundaries.

The four objects above represent runtime metadata; merely obtaining a `Method` or `Field` **does not execute** the method or read the field value. Behavior begins when calling `newInstance`, `invoke`, `get`, or `set`.

| Component | Commonly used metadata | Reflective action |
|---|---|---|
| `Class<?>` | Type name, superclass, interfaces, modifiers, methods/constructors/fields | Finding and verifying members |
| `Constructor<?>` | Parameter type list, modifiers, annotations, varargs | `newInstance(args...)` |
| `Method` | Name, return type, parameter type list, modifiers, annotations | `invoke(target, args...)` |
| `Field` | Field name, field type, modifiers, annotations | `get(target)`, `set(target, value)` |

**Contract limitation:** Reflection allows finding and using members that the program has permission to access. Finding a member in metadata does not automatically grant permission to use it.

## 2. `Class<?>`: the starting point to choose the right runtime type

Every Java object can provide its `Class<?>` via `getClass()`. For a type known at compile time, use `SomeType.class`. If only the type name is available at runtime, use `Class.forName(...)`.

~~~java
Class<String> known = String.class;
Class<?> actual = "hello".getClass();

// Defer class initialization when only inspecting metadata:
Class<?> loaded = Class.forName(
        "java.util.ArrayList",
        false,
        ClassLoader.getSystemClassLoader()
);
~~~

The `false` argument in the three-argument overload requests not initializing the class as a result of this `Class.forName` call itself. If you subsequently create an instance, read/write a static field, or call a static method, Java's class initialization rules still apply. The standard `Class.forName(String)` overload requests class initialization.

Useful metadata groups:

| API | Purpose | Notes |
|---|---|---|
| `getName()` | Binary name of the class | Nested classes typically contain `$`, e.g., `Outer$Inner` |
| `getSimpleName()` / `getPackageName()` | Simple name / package | Simple name may be empty for some anonymous types |
| `isInterface()`, `isEnum()`, `isRecord()` | Type classification | `isRecord()` is a modern API, usable when handling records |
| `getSuperclass()`, `getInterfaces()` | Type relationships | Result depends on the `Class` being inspected |
| `isAssignableFrom(other)` | Checks whether type `other` can be assigned to the receiving type | Useful when loading plugins or implementations |
| `getModifiers()` | Modifier bit mask of the type | Decoded with `java.lang.reflect.Modifier` |

Example of checking a type contract before allowing object creation:

~~~java
Class<?> candidate = Class.forName(className);
if (!TaskHandler.class.isAssignableFrom(candidate)) {
    throw new IllegalArgumentException(
            "Implementation must implement TaskHandler: " + className);
}
~~~

`TaskHandler` in the example above is an application-defined interface. Checking with `isAssignableFrom` helps prevent cast errors after loading, but **does not replace** a trust policy or allowlist for class names coming from untrusted sources.

### The `Class` type and generics

`Class<?>` represents a runtime type and **does not** carry information about every type argument at the use site. For example, `List<String>` and `List<Integer>` share the same runtime class of `ArrayList` when the object is an `ArrayList`. If you need to inspect generic declarations, use APIs that return `Type` such as `getGenericSuperclass()` or `Method.getGenericParameterTypes()`; do not assume you can recover the type arguments of every object.

`int.class`, `String[].class`, and `void.class` are also `Class` objects, though not all of them represent types that can be instantiated via a constructor.

## 3. Finding members: distinguishing `get...` and `getDeclared...`

Choosing the right lookup method is an essential part of the reflection contract.

| Member | API for finding public members, including inherited ones when applicable | API for finding members declared directly on the class |
|---|---|---|
| Method | `getMethod(name, parameterTypes...)`, `getMethods()` | `getDeclaredMethod(name, parameterTypes...)`, `getDeclaredMethods()` |
| Constructor | `getConstructor(parameterTypes...)`, `getConstructors()` | `getDeclaredConstructor(parameterTypes...)`, `getDeclaredConstructors()` |
| Field | `getField(name)`, `getFields()` | `getDeclaredField(name)`, `getDeclaredFields()` |

**Key distinctions:**

- `getMethod` searches for `public` methods by name and **parameter types**, considering inherited methods. `getDeclaredMethod` only considers methods declared by the class being inspected, including non-public ones; it does not search superclasses automatically.
- Constructors are not inherited. The difference between `getConstructor` and `getDeclaredConstructor` lies in searching public constructors versus all declared access levels.
- `getField` can find inherited public fields; `getDeclaredField` searches directly declared fields.
- `getDeclared...` returns metadata including private members, **which does not mean** the application is permitted to invoke/read/write those members.
- The element order returned by methods such as `getMethods()`, `getDeclaredFields()`, etc., is not guaranteed to match the declaration order in source code. If a stable order is needed to generate schemas or documentation, sort explicitly by a deterministic key.

Example of finding the right overload:

~~~java
Method index1 = String.class.getMethod("indexOf", String.class);
Method index2 = String.class.getMethod("indexOf", String.class, int.class);

// These are two different Method objects because their parameter lists differ.
System.out.println(index1.getParameterCount()); // 1
System.out.println(index2.getParameterCount()); // 2
~~~

You cannot select an overload based solely on the method name. `getMethod("indexOf")` only searches for a no-argument version, and will throw `NoSuchMethodException` if none exists.

## 4. `Method`: from metadata to dynamic invocation

`Method` describes a method. Useful checks before calling `invoke` include:

| Metadata | API | Why it is needed |
|---|---|---|
| Name and declaring class | `getName()`, `getDeclaringClass()` | Identify the exact member |
| Parameter types | `getParameterTypes()` | Select overload, verify argument passing |
| Return type | `getReturnType()` | Interpret result, avoid invalid casts |
| Generic declaration | `getGenericParameterTypes()`, `getGenericReturnType()` | Read generic type information at the declaration site |
| Modifiers | `getModifiers()` and `Modifier.isStatic(...)` | Know whether an instance receiver is required |
| Variable-arity parameter | `isVarArgs()` | Know whether the last parameter is declared as varargs |
| Compiler-generated methods | `isBridge()`, `isSynthetic()` | Avoid mistaking compiler helper methods for business APIs |
| Annotations | `getAnnotations()`, `getDeclaredAnnotations()` | Read configuration retained at runtime |

To invoke a public method on an instance:

~~~java
Method method = target.getClass().getMethod("greet", String.class);
Object returned = method.invoke(target, "Java");
~~~

For a **static method**, pass `null` as the receiver:

~~~java
Method parse = Integer.class.getMethod("parseInt", String.class);
Object number = parse.invoke(null, "42"); // Integer containing value 42
~~~

`Method.invoke` returns `Object`: primitive values are boxed; a `void` method returns `null`. An arbitrary cast after invocation can still throw `ClassCastException`. For an instance method, the receiver must have a compatible type; passing `null` as the receiver will fail.

### Exception contract when invoking a method

Code inside the invoked method may throw an exception. `Method.invoke` wraps exceptions thrown by the target invocation in `InvocationTargetException`:

~~~java
try {
    Object result = method.invoke(target, "Java");
    System.out.println(result);
} catch (InvocationTargetException e) {
    Throwable rootCause = e.getCause();
    throw new IllegalStateException("Business method failed", rootCause);
}
~~~

The snippet assumes `method` and `target` are already declared, and the call site handles or declares the other checked reflection exceptions. Do not treat `InvocationTargetException` as a metadata lookup failure; inspect `getCause()` to see the actual cause from the target method.

Other exceptions include `IllegalAccessException` when invocation permission is lacking and `IllegalArgumentException` when the receiver or arguments are incompatible.

### Generics, varargs, and parameter names

- `getParameterTypes()` reflects parameter types after **type erasure**. For example, `List.add(E)` is looked up with `List.class.getMethod("add", Object.class)`, not `String.class`.
- `getGenericParameterTypes()` returns `Type[]`, which can represent a `TypeVariable` or `ParameterizedType` from the **declaration**; it does not always indicate the type arguments of a specific object.
- `isVarArgs()` indicates how the method was declared. When using reflection, you must pass the exact array type for the final varargs parameter; do not assume `Method.invoke` automatically packs arguments like normal Java call syntax. For example, if the target method parameter is `String...`, you can pass the final argument as `(Object) new String[] {"a", "b"}` to avoid ambiguity with `invoke`'s own varargs.
- `getParameters()` provides `Parameter` metadata. Source names such as `name` are only reliable when bytecode contains parameter name information (for example, compiled with `javac -parameters`); always check `Parameter.isNamePresent()` if a framework depends on those names.

## 5. `Constructor<?>`: creating objects with the exact signature

A class can have multiple constructors; `getConstructor(String.class)` finds the **exact** public constructor taking one `String`, and throws `NoSuchMethodException` if none exists.

~~~java
Constructor<StringBuilder> constructor =
        StringBuilder.class.getConstructor(int.class);

StringBuilder builder = constructor.newInstance(64);
System.out.println(builder.capacity()); // 64
~~~

Before invoking, you can inspect `constructor.getParameterTypes()`, `getParameterCount()`, `isVarArgs()`, and `getModifiers()`. `Constructor.newInstance` returns an instance of the constructor's declaring class; if initialization code throws an exception, it can likewise be wrapped in `InvocationTargetException`.

Key distinctions to make:

- **No no-arg constructor:** calling `getConstructor()` fails; reflection does not synthesize a missing constructor.
- **Constructor exists but lacks invocation permission:** metadata can be found with `getDeclaredConstructor`, but using it still must obey Java/module access rules.
- **Abstract class/interface constructor:** an instance of an abstract class/interface cannot be created directly via reflection alone; a concrete implementation must be selected.
- **Parameter types:** when declared as `int`, look up with `int.class`, not `Integer.class`. Member lookup requires the exact signature even though some boxing/unboxing/widening conversions are supported at invocation time.

## 6. `Field`: reading metadata, reading values, writing values

`Field` is metadata about a field, not the field's value. Two basic information getters are `getType()` and `getModifiers()`; you can additionally use `getGenericType()`, `getAnnotations()`, and `isSynthetic()`.

~~~java
Field field = SomePublicType.class.getField("description");
Class<?> fieldType = field.getType();

Object current = field.get(instance);
field.set(instance, "New description");
~~~

The illustrative example above assumes `SomePublicType` declares or inherits a public, non-final field named `description` of a compatible type and `instance` is an appropriate object. For a **static field**, the receiver passed to `Field.get`/`Field.set` may be `null`.

Limitations to check:

- `Field.get`/`set` can fail due to lack of access permission, an incompatible receiver, or an incompatible written value.
- `final` expresses a constraint on field mutability. Do not build frameworks that rely on forcibly writing final fields; many kinds of final fields have special restrictions, and forced mutation can break object invariants.
- Reflection does not call setters, does not automatically run validation in setters, and does not automatically preserve domain object invariants. For business logic, it is usually better to call public methods/setters rather than writing fields directly.
- Fields can be **hidden** in a subclass; `Field.getDeclaringClass()` indicates which class the field actually belongs to. Fields do not have polymorphic dispatch like instance methods.

## 7. Complete example: loading a class, checking type, creating an instance, reading a field, and invoking a method

Create a file `ReflectionContractsDemo.java` with the following contents:

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public class ReflectionContractsDemo {

    public static class GreetingService {
        public String prefix;

        public GreetingService(String prefix) {
            this.prefix = prefix;
        }

        public String greet(String name) {
            return prefix + ", " + name;
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        // Binary name of a nested class contains '$'.
        String implementationName = args.length == 0
                ? "ReflectionContractsDemo$GreetingService"
                : args[0];

        // Inspect metadata before initializing the class.
        Class<?> implementation = Class.forName(
                implementationName,
                false,
                ReflectionContractsDemo.class.getClassLoader()
        );

        if (!GreetingService.class.isAssignableFrom(implementation)) {
            throw new IllegalArgumentException(
                    "Unsupported implementation: " + implementationName);
        }

        // Public constructor with a single String parameter.
        Constructor<?> constructor =
                implementation.getConstructor(String.class);
        Object service = constructor.newInstance("Hello");

        // Public, non-final field.
        Field prefix = implementation.getField("prefix");
        System.out.println("Prefix before: " + prefix.get(service));
        prefix.set(service, "Hi");

        // Public method: name + exact parameter type list.
        Method greet = implementation.getMethod("greet", String.class);
        System.out.println("Return type: "
                + greet.getReturnType().getTypeName());

        try {
            Object result = greet.invoke(service, "Java");
            System.out.println("Result: " + result);
        } catch (InvocationTargetException e) {
            throw new IllegalStateException(
                    "GreetingService.greet failed", e.getCause());
        }
    }
}
~~~

Compile and run with a modern JDK (Java 18 or later):

~~~shell
javac -encoding UTF-8 ReflectionContractsDemo.java
java ReflectionContractsDemo
~~~

Expected output:

~~~text
Prefix before: Hello
Return type: java.lang.String
Result: Hi, Java
~~~

**Why the example works:**

1. `Class.forName(..., false, loader)` looks up the type by binary name without requiring class initialization during metadata inspection.
2. `isAssignableFrom` verifies the loaded type is compatible with the concrete interface/type expected by the example.
3. `getConstructor(String.class)` returns metadata for the matching public constructor; `newInstance("Hello")` creates the object.
4. `getField("prefix")` finds the public field; `get` reads and `set` updates the value on the instance.
5. `getMethod("greet", String.class)` identifies the overload; `invoke` executes the instance method with receiver `service`.
6. When target code throws an exception, `InvocationTargetException.getCause()` reveals the cause needed for diagnostics.

**Customization note:** Changing the class name in CLI arguments only makes sense if the new class can be loaded by the passed class loader, satisfies `isAssignableFrom`, and exposes a public constructor, field, and method matching the example's contract. Real-world applications should use interfaces/annotations or factories to define a clear configuration contract, while controlling the list of implementations allowed to load.

## 8. Reflection access on the classpath and module path

When a program runs on the regular classpath, Java access control rules still govern public/protected/package-private/private members. When running inside **named modules**, module boundaries add important conditions.

| Situation | Meaning |
|---|---|
| Public type and public member in an appropriately `exports`-ed package | Generally callable via reflection under standard access rules |
| Obtaining `getDeclaredMethod` for a private method | Metadata is available, but invocation is not guaranteed to be permitted |
| Wanting deep reflection on a package in a named module | The owning module must `opens` the package to the calling module, or an equivalent opening mechanism must be explicitly configured |
| Package is not opened to the caller | `trySetAccessible()` may return `false`; forcing `setAccessible(true)` may throw `InaccessibleObjectException` |

For example, an **API-providing module** can export its API package and selectively open its model package to a framework:

~~~java
module demo.domain {
    exports example.api;
    opens example.model to demo.framework;
}
~~~

`opens ... to ...` applies only to the specified target module, helping limit deep reflection. That is an illustrative declaration in `module-info.java`, not content to add to the classpath example in section 7.

If you genuinely need to invoke a non-public member within permitted boundaries, use the modern API:

~~~java
Method selected = type.getDeclaredMethod("internalOperation");
if (!selected.canAccess(receiver) && !selected.trySetAccessible()) {
    throw new IllegalStateException("Module does not permit access");
}
Object value = selected.invoke(receiver);
~~~

The snippet assumes `type`, `receiver`, and the no-argument method exist and the receiver is compatible; reflection checked exceptions must be handled. `canAccess(receiver)` evaluates accessibility at the call site; for a static method, pass `null`. `trySetAccessible()` does not bypass all module boundaries. For exported public APIs, prefer normal invocation without bypassing access checks.

The fact that the JDK implements core reflection with method handles starting in Java 18 **does not** make module encapsulation optional. Do not use internal `jdk.internal.*` classes or techniques that depend on implementation internals to evade access checks.

## 9. Classifying errors by stage

When writing a framework that uses reflection, record which operation failed instead of lumping every situation into a generic "reflection failed" message.

| Stage | Common error | Interpretation and handling |
|---|---|---|
| Loading type by name | `ClassNotFoundException` | Wrong binary name, missing JAR/module, or class loader cannot see the type |
| Finding constructor/method | `NoSuchMethodException` | Wrong name, wrong public/declared scope, or mismatched parameter signature |
| Finding field | `NoSuchFieldException` | Field does not exist in the selected search scope |
| Invoking or reading/writing | `IllegalAccessException` | Access rules do not permit the operation |
| Passing arguments/receiver | `IllegalArgumentException` | Wrong argument count/types, or incompatible receiver |
| Target constructor or method throws | `InvocationTargetException` | Inspect `getCause()`; the error originated in the invoked code |
| Class initialization | `ExceptionInInitializerError` | Error during static initialization; can happen when the class begins to be used |
| Attempting to widen access | `InaccessibleObjectException` | Usually related to module encapsulation and prohibited deep reflection |

`ReflectiveOperationException` is the checked exception superclass for many reflection errors, convenient in short examples. In production services, handle cases separately when different responses are needed: misconfiguration, missing access permission, or business logic failure.

**Note:** `Class.forName`, `Constructor.newInstance`, `Method.invoke`, and `Field.get/set` do not share the exact same set of exceptions. Read each API's contract and preserve the cause when wrapping exceptions so diagnostic information is not lost.

## 10. Metadata pitfalls in dynamic systems

### 10.1. The real signature is the parameter type list

~~~java
// Valid: List.add(E) is erased to add(Object).
Method add = java.util.List.class.getMethod("add", Object.class);
System.out.println(add.getParameterTypes()[0]); // class java.lang.Object
~~~

In reflection, an overload `work(int)` differs from `work(Integer)`. If an application has a dispatcher receiving arguments from JSON or CLI, it must select the method after intentional type-conversion checks; reflection does not perform value-based overload resolution like the Java compiler.

### 10.2. Do not rely on order or unretained parameter names

`getDeclaredMethods()` does not guarantee returning elements in source order. Parameter name metadata also depends on compilation options. Frameworks that rely on annotations, parameter types, or explicitly declared metadata are generally more stable than assuming the first element is the primary action or that parameter names are always stored.

### 10.3. Bridge/synthetic methods can appear

The compiler sometimes generates bridge methods to preserve polymorphic behavior when using generics. Method-scanning tools should check `isBridge()` and `isSynthetic()` before treating every `Method` as an endpoint directly declared by a developer. Do not blindly discard these methods if the goal is full analysis of bytecode or Java behavior.

### 10.4. Having metadata does not imply permission to invoke

A public method of a class may not be accessible from the current module if its package is not properly exported. `getDeclaredMethod` does not bypass privacy either. Separate **member lookup**, **access checking**, and **execution** when designing error handling or logging.

### 10.5. Reflection has overhead, but no fixed slowdown ratio

JEP 416 reimplemented core reflection with method handles in the JDK, unifying part of the underlying implementation. The actual cost of `Method.invoke` depends on the member kind, JIT optimization capabilities, how metadata is retained, and application workload. Do not claim reflection is always slower by a fixed factor. For hot call paths with known method contracts, measure first and then consider direct calls or `java.lang.invoke.MethodHandle`; the two mechanisms have different invocation and type-checking rules.

## 11. Pre-deployment checklist for reflection in applications

| Verification question | Expected outcome |
|---|---|
| Is the type name the exact **binary name** and visible to the class loader? | `Class.forName` succeeds |
| Does the implementation conform to the required interface/base class? | `isAssignableFrom` returns `true` |
| Does the member have the exact name and parameter type list? | Lookup finds the exact overload |
| Do you need a public/inherited member or a declared member? | Use the right `get...` / `getDeclared...` pair |
| Did you check static/instance before choosing the receiver? | Compatible receiver, or `null` for static members |
| Does the code account for return type, boxing, varargs, generic erasure? | No invalid casts or mispassed arguments |
| Does the caller have permission to access the member in a named module? | No reliance on prohibited deep reflection |
| Are lookup errors separated from target code exceptions? | Stage is logged and `cause` is preserved |
| Is the field to be written legitimately mutable without breaking invariants? | Prefer public APIs and domain validation |
| Does metadata output need sorting for stability? | Sort by key instead of relying on reflection order |

## 12. Self-check exercises

1. A class has `process(String)` and `process(Object)`. Write two `getMethod` calls to find each exact overload. Why is providing only the name `"process"` insufficient?
2. A subclass inherits public `execute()` without redeclaring it. How do `getMethod("execute")` and `getDeclaredMethod("execute")` on the subclass differ?
3. What is the difference between finding a private method with `getDeclaredMethod` and successfully invoking that method in a named module?
4. Why can an application not use `Integer.class` to find a constructor that takes an `int` parameter?
5. If `Method.invoke` throws `InvocationTargetException`, how do you determine the actual error thrown by the target code?
6. When `getDeclaredMethods()` returns methods with `isBridge() == true`, what should an endpoint scanner consider?
7. Does `Class.forName(name, false, loader)` guarantee the class will never be initialized for the rest of the program? Explain.
8. To access a public API in an exported package from a named module, do you need to call `trySetAccessible()` first?
9. Why is using `Field.set` on private/final fields not a good substitute for validation in a public setter?
10. What metadata and compiler option should a framework check if it relies on parameter names from `getParameters()`?

**Remember:** `Class` identifies the runtime type; `Constructor` creates instances; `Method` describes and invokes methods by signature; `Field` describes and accesses fields. Always check types, signatures, modifiers, receivers, module boundaries, and exception causes before treating a reflection operation as valid. These public contracts remain essential on modern JDKs even though the core reflection implementation changed in Java 18.

## Official references

- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Java SE 25: `Class` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html).
- [Java SE 25: `Method` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html).
- [Java SE 25: `Constructor` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Constructor.html).
- [Java SE 25: `Field` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html).
- [Java SE 25: `AccessibleObject` API and access boundaries](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
