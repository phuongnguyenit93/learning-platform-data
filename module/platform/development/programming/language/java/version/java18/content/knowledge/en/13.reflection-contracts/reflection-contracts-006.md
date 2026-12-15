# getParameterTypes(), getReturnType(), getDeclaringClass(), and isVarArgs() for Describing Invocations

## 1. Objectives and context

In Java, `java.lang.reflect.Method` lets you read a method's signature at runtime. When building API inspectors, command dispatchers, serializers, annotation-driven frameworks, or diagnostic systems, we need to know **what parameters a method takes, what type it returns, which class declares it, and whether it is varargs**.

Four methods reflect distinct aspects:

- `getParameterTypes()`: sequence of formal parameter types, in declaration order.
- `getReturnType()`: declared return type of a `Method`.
- `getDeclaringClass()`: class or interface that actually declares the member.
- `isVarArgs()`: whether the method or constructor was declared with a variable-arity parameter.

This lesson belongs to the **Reflection Contracts** chapter of the `JAVA_VERSION_JAVA18` module. The module focuses on Java 18 changes that remain useful on modern JDKs, including default UTF-8, Simple Web Server, Javadoc snippets, and verifying API contracts related to name resolution, reflection, and MethodHandles. For reflection, Java 18 introduced JEP 416 reimplementing Core Reflection on top of method handles; however, **the public API contracts of the methods in this lesson remain valid on modern JDKs**. We verify public APIs rather than relying on internal classes or old reflection tricks.

**Expected outcome:** after this lesson, you will be able to read `Method`/`Constructor` metadata, print readable signatures, look up the exact method overload, describe varargs accurately, distinguish metadata from actual invocation, and self-test edge cases.

## 2. API map: Method, Constructor, Executable, and Member

`Method` and `Constructor<?>` are two kinds of executables, both extending `java.lang.reflect.Executable`. Both implement `Member`.

~~~text
                  java.lang.reflect.Member
                         ^
                         |
                  java.lang.reflect.Executable
                      /          \
                     /            \
                 Method       Constructor<?>
~~~

Related methods:

| Method | Primary declaration site | Result | Applicability |
| --- | --- | --- | --- |
| `getParameterTypes()` | `Executable` (specialized by `Method`/`Constructor`) | `Class<?>[]` | Methods and constructors |
| `getReturnType()` | `Method` | `Class<?>` | Methods only |
| `getDeclaringClass()` | `Member` contract, implemented on executables | `Class<?>` (constructor has specialized return type `Class<T>`) | Methods and constructors |
| `isVarArgs()` | `Executable` | `boolean` | Methods and constructors |

Important note: **`Constructor` does not have `getReturnType()`**. A constructor creates an instance, but in Core Reflection it is not modeled as a method whose return type is the constructed class. When writing code using `Executable` for both, branch with `instanceof Method` before reading a return type.

## 3. `getParameterTypes()`: list of formal parameter types

Signature:

~~~java
Class<?>[] parameterTypes = method.getParameterTypes();
~~~

Contract:

1. Returns an array of `Class` objects representing the types of the **formal parameters**.
2. Element order preserves parameter order in the method/constructor signature.
3. If there are no parameters, returns an array of length `0`, not a `null` parameter list.
4. Results describe **declared types after type erasure**; full generic type arguments are not preserved.
5. For `int` or `boolean`, the corresponding element is `int.class`, `boolean.class`; for arrays, `String[].class` or `int[].class`.

Example:

~~~java
public static String format(String prefix, int count) {
    return prefix.repeat(count);
}
~~~

Lookup:

~~~java
Method format = Api.class.getMethod("format", String.class, int.class);
Class<?>[] params = format.getParameterTypes();

System.out.println(params.length);             // 2
System.out.println(params[0] == String.class); // true
System.out.println(params[1] == int.class);    // true
~~~

**Do not confuse formal parameter types with arguments passed in a call.** `format(String, int)` has two fixed parameter types; whether called with `"ha", 2` or `"x", 5`, `getParameterTypes()` remains `[String.class, int.class]`.

### 3.1. Looking up overloads by exact type

~~~java
public static void send(String value) { }
public static void send(int value) { }
~~~

Lookup with `Class.getMethod`:

~~~java
Method byText = Api.class.getMethod("send", String.class);
Method byInt  = Api.class.getMethod("send", int.class);
~~~

`getMethod` uses the method name and parameter types to find a public member, including some inherited methods. It does not search by runtime argument values. Do not use `Integer.class` when the signature actually requires primitive `int`: those are two different `Class` objects.

If you need to find a method declared directly in a class regardless of access level, you can use `getDeclaredMethod`. However, **finding metadata does not mean permission to invoke the method**, especially with Java module boundaries and restricted access.

### 3.2. Generic parameters and type erasure

Example:

~~~java
public static List<String> copy(List<String> values) {
    return List.copyOf(values);
}
~~~

`getParameterTypes()[0]` returns `List.class`, not a `Class<List<String>>` carrying element types. To describe the full generic signature:

~~~java
Method copy = Api.class.getMethod("copy", List.class);
System.out.println(copy.getParameterTypes()[0].getTypeName());
// java.util.List

System.out.println(copy.getGenericParameterTypes()[0].getTypeName());
// java.util.List<java.lang.String>
~~~

`getGenericParameterTypes()` returns `Type[]`, which may contain `ParameterizedType`, `TypeVariable`, or other types. It can carry generic info from the class file signature, yet does not turn an erased generic type into a separate runtime class.

### 3.3. Implicit parameters and constructors

`getParameterTypes()` is defined on `Executable` in general. Some constructors have implicit parameters beyond what is directly visible in source declarations, such as a non-static inner class constructor needing a reference to the enclosing instance. Hence, when describing complex constructors, **do not infer parameter count solely by counting names visible in source**.

`getParameterCount()` is a related method giving the number of formal parameters reported by reflection; `getParameters()` provides `Parameter[]` along with flags like `isImplicit()` and `isSynthetic()` when explaining parameter origins. Parameter names are not necessarily stored by default: `Parameter.isNamePresent()` depends on compilation metadata, typically requiring `javac -parameters`.

## 4. `getReturnType()`: return type of a method

Signature:

~~~java
Class<?> returnType = method.getReturnType();
~~~

This method describes the **declared return type** in the method signature, not the dynamic type of the object returned in a single execution.

| Method declaration | Result of `getReturnType()` |
| --- | --- |
| `String name()` | `String.class` |
| `int count()` | `int.class` |
| `void touch()` | `void.class` |
| `String[] values()` | `String[].class` |
| `List<String> names()` | `List.class` due to type erasure |

Example:

~~~java
Method touch = Api.class.getMethod("touch");
System.out.println(touch.getReturnType() == void.class); // true

Method format = Api.class.getMethod("format", String.class, int.class);
System.out.println(format.getReturnType() == String.class); // true
~~~

Distinguish from `Method.invoke`:

- `getReturnType()` returns `Class<?>` describing the declared type.
- `invoke(...)` runs the method and returns `Object`. Primitive results are boxed (e.g., `int` becomes `Integer`), and `void` methods cause `invoke` to return `null`.
- If a method is declared to return `Object` yet one run returns a `String` instance, `getReturnType()` is still `Object.class`.

For generics:

~~~java
Method copy = Api.class.getMethod("copy", List.class);
System.out.println(copy.getReturnType() == List.class); // true
System.out.println(copy.getGenericReturnType().getTypeName());
// java.util.List<java.lang.String>
~~~

`getGenericReturnType()` can preserve generic descriptions as a `Type`; `getReturnType()` remains the erased `Class`.

## 5. `getDeclaringClass()`: where is the member declared?

Signature:

~~~java
Class<?> owner = method.getDeclaringClass();
~~~

Returns the `Class` representing the **class or interface that declares this member**, not necessarily the class you used to find the method, nor necessarily the class of the receiver object.

Example:

~~~java
public static class Parent {
    public String category() {
        return "parent";
    }
}

public static class Child extends Parent {
}
~~~

Even when looking up the method on `Child.class`:

~~~java
Method inherited = Child.class.getMethod("category");
System.out.println(inherited.getDeclaringClass() == Parent.class); // true
~~~

Because `category()` is declared in `Parent`, `getDeclaringClass()` returns `Parent.class`. `Child` merely **inherits** that method.

### 5.1. Do not confuse with dynamic dispatch

When `Child` overrides a method of `Parent`, an instance invocation through `Method.invoke` can perform **dynamic dispatch** based on the receiver's runtime type:

~~~java
public static class Parent {
    public String category() { return "parent"; }
}
public static class Child extends Parent {
    @Override
    public String category() { return "child"; }
}
~~~

~~~java
Method baseMethod = Parent.class.getMethod("category");
System.out.println(baseMethod.getDeclaringClass() == Parent.class); // true
System.out.println(baseMethod.invoke(new Child()));                // child
~~~

The metadata of `baseMethod` still points to the declaration in `Parent`, yet invoking it on a `Child` instance executes the corresponding override. Therefore, `getDeclaringClass()` **does not predict which method body will be selected in every virtual call**.

### 5.2. The source of `Method` also matters

- `Child.class.getMethod("category")` searches public members and can return inherited methods.
- `Child.class.getDeclaredMethod("category")` inspects only methods declared by `Child`; if `Child` does not override it, `category()` will not be found.
- `getMethods()` contains declared or inherited public methods; array order is not guaranteed.
- `getDeclaredMethods()` contains methods declared directly in the class/interface, excluding inherited methods.

`getDeclaringClass()` is a property of the **found `Method`**, and should not be confused with `Class.getDeclaringClass()`: that method on `Class` refers to an enclosing class if the class is a nested member.

## 6. `isVarArgs()`: distinguishing `...` from an array parameter

`Executable.isVarArgs()` returns `true` if the executable was **declared** to take a variable number of arguments. This is a signature flag, not merely a check of whether the last parameter is an array.

Consider two methods:

~~~java
public static String join(String... parts) {
    return String.join("|", parts);
}

public static String joinArray(String[] parts) {
    return String.join("|", parts);
}
~~~

In terms of runtime parameter type, both have `String[].class` at the end. However:

~~~java
Method a = Api.class.getMethod("join", String[].class);
Method b = Api.class.getMethod("joinArray", String[].class);

System.out.println(a.getParameterTypes()[0] == String[].class); // true
System.out.println(b.getParameterTypes()[0] == String[].class); // true
System.out.println(a.isVarArgs()); // true
System.out.println(b.isVarArgs()); // false
~~~

Thus the accurate formula for identifying varargs is `isVarArgs()`, not checking `getParameterTypes()[last].isArray()`.

### 6.1. Multi-parameter signatures

~~~java
public static void log(String level, Object... values) { }
~~~

Reflection describes:

- `getParameterTypes()` returns `[String.class, Object[].class]`.
- `isVarArgs()` returns `true`.
- Formal parameter count is `2`, even though normal Java calls can write `log("INFO")`, `log("INFO", 1)`, or `log("INFO", 1, 2)`.

`...` can only be placed on the last parameter of a method/constructor declaration. It is represented as an array type when using reflection to describe formal parameters.

### 6.2. The varargs flag does not auto-pack arguments on reflective invocation

Method:

~~~java
public static String join(String... parts) {
    return String.join("|", parts);
}
~~~

Normal Java calls can write:

~~~java
Api.join("a", "b");
~~~

However, `Method.invoke(Object, Object...)` is an API with its own varargs parameter on **`Method.invoke` itself**. When invoking target `join` reflectively, you must supply **one formal argument** of type `String[]` for the target method:

~~~java
Method join = Api.class.getMethod("join", String[].class);

// Right: one actual argument of the target method is String[].
Object value = join.invoke(null, (Object) new String[] {"a", "b"});
System.out.println(value); // a|b
~~~

The `(Object)` cast is important: it keeps the Java compiler from unpacking the `String[]` array into `Method.invoke`'s argument list. Conversely:

~~~java
join.invoke(null, "a", "b"); // IllegalArgumentException: wrong number of arguments
~~~

`isVarArgs()==true` does not make `Method.invoke` collect `"a"` and `"b"` into an array for the target method. This is a common bug when writing dynamic dispatchers.

## 7. Constructor: has parameters, declaring class, and varargs, but no return type

The following APIs work on constructors:

~~~java
Constructor<Api> ctor =
        Api.class.getConstructor(String.class, int[].class);

Class<?>[] parameters = ctor.getParameterTypes();
Class<Api> owner = ctor.getDeclaringClass();
boolean variable = ctor.isVarArgs();
~~~

If the class defines:

~~~java
public Api(String label, int... flags) { }
~~~

Then:

| Question | Result |
| --- | --- |
| `ctor.getParameterTypes()[0]` | `String.class` |
| `ctor.getParameterTypes()[1]` | `int[].class` |
| `ctor.getDeclaringClass()` | `Api.class` |
| `ctor.isVarArgs()` | `true` |
| `ctor.getReturnType()` | **No such method on Constructor** |

With `Constructor.newInstance(Object... initargs)`, reflective invocation must likewise supply an array argument for a varargs formal parameter:

~~~java
Api instance = ctor.newInstance("demo", new int[] {1, 2, 3});
~~~

For a non-static inner class constructor, do not forget the implicit enclosing instance argument that reflection sees in the signature. Cases like record compact constructors or compiler-added parameters should also be verified against actual `getParameterTypes()` rather than guessed from source.

## 8. Complete example: describing signatures and invoking via reflection

Create a single file `ReflectionCallContractsDemo.java`:

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Executable;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class ReflectionCallContractsDemo {

    public static class Parent {
        public String category() {
            return "parent";
        }

        public String inheritedOnly() {
            return "inherited";
        }
    }

    public static class Child extends Parent {
        @Override
        public String category() {
            return "child";
        }
    }

    public static class Api {
        public Api(String label, int... flags) {
            // Constructor with final formal parameter int[].
        }

        public static String format(String prefix, int count) {
            return prefix.repeat(count);
        }

        public static String join(String... parts) {
            return String.join("|", parts);
        }

        public static String joinArray(String[] parts) {
            return String.join("|", parts);
        }

        public static List<String> copy(List<String> values) {
            return List.copyOf(values);
        }

        public static void touch() {
        }
    }

    static String parameters(Executable executable) {
        return Arrays.stream(executable.getParameterTypes())
                .map(Class::getTypeName)
                .collect(Collectors.joining(", ", "(", ")"));
    }

    static void printMethod(Method method) {
        System.out.printf(
                "%s#%s%s -> %s; varArgs=%s%n",
                method.getDeclaringClass().getSimpleName(),
                method.getName(),
                parameters(method),
                method.getReturnType().getTypeName(),
                method.isVarArgs());
    }

    static void printConstructor(Constructor<?> constructor) {
        System.out.printf(
                "new %s%s; varArgs=%s%n",
                constructor.getDeclaringClass().getSimpleName(),
                parameters(constructor),
                constructor.isVarArgs());
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Method format = Api.class.getMethod(
                "format", String.class, int.class);
        Method join = Api.class.getMethod(
                "join", String[].class);
        Method joinArray = Api.class.getMethod(
                "joinArray", String[].class);
        Method copy = Api.class.getMethod(
                "copy", List.class);
        Method touch = Api.class.getMethod("touch");
        Constructor<Api> constructor = Api.class.getConstructor(
                String.class, int[].class);

        printMethod(format);
        printMethod(join);
        printMethod(joinArray);
        printMethod(copy);
        printMethod(touch);
        printConstructor(constructor);

        Method inherited = Child.class.getMethod("inheritedOnly");
        System.out.println("inherited owner: "
                + inherited.getDeclaringClass().getSimpleName());

        Method base = Parent.class.getMethod("category");
        System.out.println("dynamic dispatch: "
                + base.invoke(new Child()));

        System.out.println("generic parameter: "
                + copy.getGenericParameterTypes()[0].getTypeName());
        System.out.println("generic return: "
                + copy.getGenericReturnType().getTypeName());

        System.out.println("join invoke: "
                + join.invoke(null, (Object) new String[] {"a", "b"}));

        try {
            join.invoke(null, "a", "b");
        } catch (IllegalArgumentException ex) {
            System.out.println("wrong arity detected");
        }

        Api object = constructor.newInstance(
                "tag", new int[] {1, 2});
        System.out.println("constructed: "
                + (object != null));
    }
}
~~~

Run:

~~~bash
javac ReflectionCallContractsDemo.java
java ReflectionCallContractsDemo
~~~

Expected output:

~~~text
Api#format(java.lang.String, int) -> java.lang.String; varArgs=false
Api#join(java.lang.String[]) -> java.lang.String; varArgs=true
Api#joinArray(java.lang.String[]) -> java.lang.String; varArgs=false
Api#copy(java.util.List) -> java.util.List; varArgs=false
Api#touch() -> void; varArgs=false
new Api(java.lang.String, int[]); varArgs=true
inherited owner: Parent
dynamic dispatch: child
generic parameter: java.util.List<java.lang.String>
generic return: java.util.List<java.lang.String>
join invoke: a|b
wrong arity detected
constructed: true
~~~

This example verifies using stable Java SE APIs; it requires no preview features, special JVM flags, or access to internal JDK classes.

### 8.1. Interpreting the output under the four contracts

- `Api#join(java.lang.String[])` and `Api#joinArray(java.lang.String[])` have the **same parameter type**, yet `isVarArgs()` differs.
- `Api#touch() -> void` uses `getReturnType() == void.class`, rather than producing a return object of type `Void`.
- `Child.class.getMethod("inheritedOnly")` finds the inherited public method, yet its real owner is `Parent`.
- `Parent.class.getMethod("category").invoke(new Child())` returns `child` due to dynamic dispatch; the `Method`'s owner remains `Parent`.
- `List<String>` becomes `List.class` in `getParameterTypes()` and `getReturnType()`, while generic metadata remains readable via `Type`.
- For `join.invoke`, the `String[]` array is **one argument** of the target method; passing two separate `String` values causes `IllegalArgumentException`.

## 9. Designing a call descriptor that accounts for varargs

If you only call `getParameterTypes()` and print `Class.getTypeName()`, the end of a varargs method prints `java.lang.String[]` rather than `java.lang.String...`. At runtime that type is right, yet a tool displaying readable Java signatures may want to restore `...` from the `isVarArgs()` flag.

A descriptor function:

~~~java
import java.lang.reflect.Executable;
import java.lang.reflect.Method;

public final class SignatureRenderer {

    public static String describe(Method method) {
        Class<?>[] types = method.getParameterTypes();
        StringBuilder signature = new StringBuilder();

        signature.append(method.getDeclaringClass().getTypeName())
                .append('#')
                .append(method.getName())
                .append('(');

        for (int i = 0; i < types.length; i++) {
            if (i > 0) {
                signature.append(", ");
            }

            Class<?> type = types[i];
            if (method.isVarArgs() && i == types.length - 1) {
                // The final varargs parameter has an array type.
                signature.append(type.getComponentType().getTypeName())
                        .append("...");
            } else {
                signature.append(type.getTypeName());
            }
        }

        signature.append(") -> ")
                .append(method.getReturnType().getTypeName());

        return signature.toString();
    }
}
~~~

For instance, with `join(String... parts)`, the renderer output looks like:

~~~text
ReflectionCallContractsDemo$Api#join(java.lang.String...) -> java.lang.String
~~~

In this function:

- `getDeclaringClass()` provides the owner.
- `getName()` provides the method name.
- `getParameterTypes()` provides order and erased types.
- `isVarArgs()` decides when to render the final parameter as `T...` instead of `T[]`.
- `getReturnType()` provides the return type.

For constructors, you can reuse parameter-list building via `Executable`, but **never** call `getReturnType()` on a constructor. You can present it as `new Owner(...)` or the constructor name depending on UI needs.

### 9.1. Purpose of the renderer function

The function above serves **preliminary signature display**, not a canonical JVM format or a full overload resolver. It does not describe generic type arguments, annotations, receivers, `throws` clauses, method type parameters, or synthetic/bridge metadata. When richer signatures are needed:

- `Method.toGenericString()` describes the method including type parameters.
- `Executable.getGenericParameterTypes()` and `Method.getGenericReturnType()` describe generics as `Type`.
- `Method.isBridge()` and `isSynthetic()` detect compiler-generated methods.
- `getModifiers()` and `Modifier` check `public`, `static`, `abstract`.
- `getExceptionTypes()` and `getGenericExceptionTypes()` describe `throws`.

Do not stuff all of those methods into the same renderer if the goal is simply answering the four core questions.

## 10. From metadata to invocation: boundaries to remember

The four APIs in this lesson return **declared metadata of an executable**. They do not themselves perform access checks, argument conversions, or final target body resolution for an invocation.

### 10.1. Metadata does not replace access checks

~~~java
Method method = SomeClass.class.getDeclaredMethod("hidden");
Class<?> owner = method.getDeclaringClass();
Class<?> resultType = method.getReturnType();
~~~

You can read metadata of a non-public method via `getDeclaredMethod` in some contexts, but that does not guarantee you can `invoke` it. Accessibility still depends on modifiers, module exports/opens, the caller, and current reflection rules.

When checking permissions of a reflective object, `canAccess(receiver)` and `trySetAccessible()` are public APIs to consider according to need and module policy; **do not use tricks that mutate internal fields of `Method` or break encapsulation**. On modern JDKs, techniques relying on implementation internals are obsolete and unsupported.

### 10.2. Reflection does not resolve overloads from runtime values

A dispatcher receiving the name `"send"` and object `Integer.valueOf(3)` cannot just call `getMethod("send", Integer.class)` and expect to find `send(int)`. `Class.getMethod` looks up exact formal parameter types, whereas a normal Java call can apply unboxing or compile-time overload resolution.

Build an explicit overload-selection strategy:

1. List candidates matching method name and formal parameter count.
2. Compare `getParameterTypes()` with argument types and allowed conversions.
3. Handle `isVarArgs()` as a dedicated case if variable-arity calls are supported.
4. Check accessibility.
5. Only then call `Method.invoke` with the exact number of actual arguments matching formal parameters.

Do not write an "overload resolver" using `getMethod(name, args.getClass())` and assume it matches the Java compiler.

### 10.3. Caution with compiler-generated methods

When iterating `getDeclaredMethods()`, a class may contain compiler-generated methods, including bridge methods supporting generics and covariant returns.

~~~java
for (Method method : SomeClass.class.getDeclaredMethods()) {
    if (method.isBridge() || method.isSynthetic()) {
        continue; // When the goal is describing only developer-declared APIs.
    }
    System.out.println(method.toGenericString());
}
~~~

Whether to filter or keep bridge methods depends on your goal. Bytecode analysis tools may need them; human-facing API tools usually want to avoid duplicating equivalent methods. **Do not rely on the order returned by `getMethods()` or `getDeclaredMethods()`**; sort explicitly when deterministic output is required.

## 11. Table distinguishing commonly confused concepts

| Question | Use | Do not confuse with |
| --- | --- | --- |
| What formal parameter types does a method take? | `getParameterTypes()` | Actual types of arguments in a call |
| How many formal parameters? | `getParameterCount()` or length of type array | Number of arguments written in a Java varargs call |
| What generic type arguments exist? | `getGenericParameterTypes()` | `Class<?>[]` after type erasure |
| What type does the method declare it returns? | `Method.getReturnType()` | Runtime type of the returned object |
| What does the generic signature return? | `getGenericReturnType()` | Erased `getReturnType()` |
| Who declares the method? | `Method.getDeclaringClass()` | Class used for lookup or receiver's class |
| Is the method varargs? | `isVarArgs()` | Checking only whether the last parameter `isArray()` |
| What parameters does a constructor take? | `Constructor.getParameterTypes()` | `Method.getReturnType()` (constructors do not have one) |
| Can the method be invoked successfully? | Check access, receiver, args, and `invoke` | Reading only the four metadata methods |
| Is the method overridden on invocation? | Java dynamic dispatch rules | Plain `getDeclaringClass()` |

## 12. Common mistakes and fixes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Expecting `getParameterTypes()` to return `List<String>`. | Returns `Class<?>[]` after erasure. | Use `getGenericParameterTypes()` to view generic `Type`. |
| Calling `getReturnType()` on `Executable` or `Constructor`. | This API only exists on `Method`. | Branch with `instanceof Method`. |
| Confusing return type `void` with `Void.class`. | `void` is represented by `void.class`. | Compare against `void.class`; `invoke` on void method returns `null`. |
| Treating `Child.class` as owner of an inherited method. | Declaring class may be superclass/interface. | Read `getDeclaringClass()` of the found `Method`. |
| Thinking `getDeclaringClass()` predicts body on `invoke`. | Instance methods use dynamic dispatch by receiver. | Separate owner metadata from runtime dispatch. |
| Detecting varargs via `lastType.isArray()`. | Normal methods can also take arrays. | Use `isVarArgs()`. |
| Calling `getMethod("join", String.class)` for `join(String...)`. | Formal parameter is `String[]`. | Pass `String[].class` on lookup. |
| Calling `join.invoke(null, "a", "b")`. | `Method.invoke` does not pack two args into target's array. | Use `join.invoke(null, (Object) new String[] {"a", "b"})`. |
| Looking up primitive overload via wrapper class. | `int.class` and `Integer.class` differ. | Look up by declared formal parameter. |
| Relying on order of `getMethods()`. | Order is not guaranteed. | Sort explicitly for deterministic output. |
| Counting constructor parameters from source and ignoring implicit parameters. | Some constructors have compiler-injected parameters. | Inspect actual `Constructor` metadata. |
| Assuming reading metadata implies permission to call a private method. | Access control and module boundaries differ from reading signatures. | Check access permissions; do not break encapsulation. |

## 13. Verification checklist on your JDK

After running the example in section 8:

1. `getParameterTypes()` of `format` must return two types in order: `String.class` and `int.class`.
2. `getReturnType()` of `format` must be `String.class`; for `touch` it must be `void.class`.
3. `getDeclaringClass()` of `inheritedOnly` looked up through `Child.class` must be `Parent.class`.
4. `isVarArgs()` of `join(String...)` must be `true`, while `joinArray(String[])` must be `false`.
5. `getParameterTypes()` of both methods must contain `String[].class`.
6. `getParameterTypes()` of `copy(List<String>)` must contain `List.class`, while `getGenericParameterTypes()` gives `List<String>`.
7. `join.invoke(null, (Object) new String[] {"a", "b"})` must succeed; reflective invocation with two separate actual arguments `"a", "b"` must be rejected due to argument count mismatch.
8. `Constructor<Api>` must have formal parameter list `String.class`, `int[].class` and `isVarArgs()==true`.
9. `base.invoke(new Child())` must produce the result of `Child`'s override; `base.getDeclaringClass()` stays `Parent.class`.
10. Signature descriptions must not depend on the order methods appear in a `Method[]` array.

Assertions can be enabled when extending the example:

~~~java
assert Api.class.getMethod("join", String[].class).isVarArgs();
assert !Api.class.getMethod("joinArray", String[].class).isVarArgs();
assert Api.class.getMethod("touch").getReturnType() == void.class;
~~~

Since `Class.getMethod` throws a checked exception, place those three assertions in a method with `throws ReflectiveOperationException` (such as `main` in section 8). Run with `java -ea ReflectionCallContractsDemo` to enable assertions; without `-ea`, Java normally ignores `assert` statements.

## 14. Self-assessment exercises

### Exercise 1 — Overloaded signatures

Given:

~~~java
public static void save(String value) { }
public static void save(int value) { }
~~~

How do you look up the second overload accurately?

**Answer:**

~~~java
Method method = Api.class.getMethod("save", int.class);
~~~

`int.class` differs from `Integer.class`. `getParameterTypes()[0] == int.class`.

### Exercise 2 — Array or varargs?

Given:

~~~java
public static void render(String[] items) { }
public static void print(String... items) { }
~~~

Both have formal parameter type `String[].class`. How do you identify which method has varargs?

**Answer:** Use `isVarArgs()`: `render` returns `false`, `print` returns `true`.

### Exercise 3 — Void return type

Given `public static void refresh() { }`. Is `getReturnType()` equal to `Void.class`?

**Answer:** No. The result is `void.class`. If invoked successfully via `Method.invoke`, the return value from the reflection API is `null`.

### Exercise 4 — Declaring class vs. subclass

`Base` declares public `run()`, and `Derived extends Base` does not override it. Look up `Derived.class.getMethod("run")`. What does `getDeclaringClass()` return?

**Answer:** `Base.class`, because the method is declared in `Base`.

### Exercise 5 — Dynamic dispatch

`Base` declares `String run()`, and `Derived` overrides it. `Method base = Base.class.getMethod("run")`, then `base.invoke(new Derived())`. Does `base.getDeclaringClass()` change to `Derived.class`?

**Answer:** No. The `Method` metadata remains `Base.class`. The instance invocation can run `Derived`'s override due to dynamic dispatch.

### Exercise 6 — Generic parameter types

A method takes `List<String>`. Why is `getParameterTypes()[0]` equal to `List.class`?

**Answer:** Because of type erasure. Use `getGenericParameterTypes()` if you need to describe type arguments retained in generic metadata.

### Exercise 7 — Reflective varargs invocation

Given `public static String merge(String... parts)`. Which statement is correct?

~~~java
Method merge = Api.class.getMethod("merge", String[].class);
~~~

**Answer:**

~~~java
Object result = merge.invoke(null, (Object) new String[] {"x", "y"});
~~~

You must supply one actual argument of type `String[]` to the target. `merge.invoke(null, "x", "y")` does not automatically pack two strings into an array for the target method.

### Exercise 8 — Constructors and return types

`Constructor<?> ctor = Api.class.getConstructor(String.class)`. Can you call `ctor.getReturnType()`?

**Answer:** No. `Constructor` has `getParameterTypes()`, `getDeclaringClass()`, `isVarArgs()`, and `newInstance()`, but does not have `getReturnType()`. Use `ctor.getDeclaringClass()` if you need the class declaring the constructor.

## Summary

- `getParameterTypes()` returns `Class<?>` objects of formal parameters **in declaration order**; these are erased types, not full generic signatures.
- `Method.getReturnType()` describes the declared return type, including `void.class` for `void`. Constructors lack this API.
- `getDeclaringClass()` tells where the member is declared, not necessarily the class used to look up the method or the runtime class of the receiver.
- `isVarArgs()` is the `...` declaration flag; a normal method taking `T[]` is not automatically varargs.
- Reflection describes a varargs method with an array-typed final parameter. When using `Method.invoke`, the caller must pass one array as the corresponding actual argument, without relying on automatic packing for the target.
- `getGenericParameterTypes()` and `getGenericReturnType()` assist in describing generics; `isBridge()`, `isSynthetic()`, and `getModifiers()` support advanced signature-analysis tools.
- Metadata does not replace access checks, overload resolution, dynamic dispatch, or testing program behavior.
- Public Core Reflection contracts remain useful on modern JDKs; do not depend on pre-JEP 416 internal Reflection implementation details.

## Official references

1. [Oracle — Method, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html): `getReturnType()`, `getParameterTypes()`, `getDeclaringClass()`, `isVarArgs()`, `invoke()`, `isBridge()`.
2. [Oracle — Executable, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Executable.html): common contract on formal parameter types, parameter count, generic types, varargs, and implicit parameters.
3. [Oracle — Constructor, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Constructor.html): constructor metadata and `newInstance()`; distinction from Method's return type.
4. [Oracle — Class, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): `getMethod()`, `getDeclaredMethod()`, `getMethods()`, and `getDeclaredMethods()`.
5. [Oracle — The Java Language Specification, Java SE 26, §4.6 Type Erasure](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.6): distinguishing erased `Class<?>` from generic metadata.
6. [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Core Reflection implementation change in Java 18, keeping focus on using public API contracts.
