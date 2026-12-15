# Executable and the Common Model of Methods and Constructors in Java Reflection

## Learning Objectives

In Java Reflection, **`java.lang.reflect.Executable`** is the abstract class that models the shared characteristics of **methods** and **constructors**. Its two familiar subclasses are **`java.lang.reflect.Method`** and **`java.lang.reflect.Constructor<T>`**. This API is especially useful when you need to inspect **parameter metadata**: count, types, names, annotations, varargs, synthetic/implicit parameters, and generic/annotated type information.

`Executable` and the `java.lang.reflect.Parameter` ecosystem were introduced in Java 8; they **are still used in modern Java** for frameworks, dependency injection, routing, serialization, validation, API analysis tools, and test infrastructure. Java Reflection **does not** guarantee by itself that parameter names are always present or that every private member is accessible from any module.

After this lesson, you will be able to:

- Explain why `Method` and `Constructor<?>` are both `Executable`, yet **not completely identical**.
- Retrieve shared metadata: `getParameterCount()`, `getParameters()`, `getParameterTypes()`, `getGenericParameterTypes()`, `getAnnotatedParameterTypes()`, and `getParameterAnnotations()`.
- Distinguish a **`Parameter` object** from a **parameter's type**, as well as declaration annotations from type-use annotations.
- Understand the meaning of the **`-parameters`** compiler flag and `Parameter.isNamePresent()`.
- Check `isVarArgs()`, `isSynthetic()`, `isImplicit()`, `getExceptionTypes()`, `getTypeParameters()`, and `getAnnotatedReceiverType()`.
- Choose the right API when invoking a method (`Method.invoke`) or instantiating an object (`Constructor.newInstance`).
- Handle lookup, overloading, erasure, checked exceptions, and module accessibility restrictions.
- Run a complete Java 17+ example with deterministic output and understand common pitfalls.

## 1. Relationship Between Executable, Method, and Constructor

You can visualize the class hierarchy as follows:

~~~text
java.lang.reflect.AccessibleObject
  └── java.lang.reflect.Executable  (abstract)
        ├── java.lang.reflect.Method
        └── java.lang.reflect.Constructor<T>
~~~

**`Executable` is an abstraction for reading shared characteristics**, not a class you instantiate with `new Executable()`. It represents members that **declare behavior with a parameter list**:

- `Method`: a method declared in a class or interface. It has a name and a return type, and can be executed via `invoke`.
- `Constructor<T>`: a constructor of a class. It is used to create an instance via `newInstance`; a constructor **does not have a return type in Java declaration syntax** like a method does.
- `Executable`: the shared API for parameters, generic type parameters, exception declarations, varargs, parameter/type annotations, modifiers, and declaring class.

Example showing how a method and a constructor differ:

~~~java
class Product {
    private final String code;

    Product(String code) {           // constructor
        this.code = code;
    }

    String code() {                  // method
        return code;
    }
}
~~~

When reflecting:

~~~java
Constructor<Product> ctor =
        Product.class.getDeclaredConstructor(String.class);

Method method =
        Product.class.getDeclaredMethod("code");
~~~

Both `ctor` and `method` can be referenced through an `Executable` variable:

~~~java
Executable first = ctor;
Executable second = method;
~~~

This is **illustrative code** that requires importing `java.lang.reflect.*` and handling `NoSuchMethodException`. You can apply shared parameter-reading logic to both without creating two nearly identical utility methods.

**Do not confuse `Executable` with `java.lang.Runnable` or `java.util.concurrent.Executor`.** `Executable` is a **reflection metadata** model for methods and constructors, not an interface for submitting tasks to a thread for execution.

## 2. Most Important Shared APIs

Below are the key methods of `Executable`:

| API | Information | Notes |
| --- | --- | --- |
| `getName()` | Executable name | Constructors typically use a name representing the class, not a method name chosen by the author |
| `getDeclaringClass()` | Class/interface declaring the executable | Distinguish declaring class from the runtime class of an object |
| `getModifiers()` | Modifier bitmask | Use `Modifier.isPublic(...)`, `Modifier.isStatic(...)`, etc. |
| `getParameterCount()` | Parameter count at the reflection level | May include implicit/synthetic parameters in special cases |
| `getParameters()` | `Parameter[]` array in declaration/reflection order | Names may be missing if compiled without `-parameters` |
| `getParameterTypes()` | `Class<?>[]` after erasure | Does not preserve full `List<String>` information |
| `getGenericParameterTypes()` | `Type[]` | Preserves generic declaration structure when corresponding metadata is present |
| `getAnnotatedParameterTypes()` | `AnnotatedType[]` | Provides annotations on parameter **types** |
| `getParameterAnnotations()` | `Annotation[][]` | Provides annotations on parameter **declarations** |
| `getTypeParameters()` | `TypeVariable<?>[]` | Generic type parameters declared by the method/constructor itself |
| `getExceptionTypes()` | `Class<?>[]` | Exception types declared in `throws` after erasure |
| `getGenericExceptionTypes()` | `Type[]` | Generic `throws` types when applicable |
| `getAnnotatedExceptionTypes()` | `AnnotatedType[]` | Type annotations on exception types |
| `isVarArgs()` | Whether varargs is declared | The last parameter is typically an array type in reflection |
| `isSynthetic()` | Whether the executable is compiler-generated | Not synonymous with synthetic parameters |
| `getAnnotatedReceiverType()` | Type use of the receiver, if present | May return `null` depending on context |
| `toGenericString()` | Declaration representation with generic info | Useful for debugging; do not parse instead of using structured APIs |

Note that `getParameterTypes()`, `getGenericParameterTypes()`, and `getAnnotatedParameterTypes()` all inspect the parameter list, but return **three different levels of information**. Choose the right one for your goal.

### Parameter Types Through Erasure

Example:

~~~java
class Service {
    void save(java.util.List<String> records) {
    }
}
~~~

For `Service.save`:

- `getParameterTypes()[0]` is `java.util.List.class`.
- `getGenericParameterTypes()[0]` may be a `ParameterizedType` representing `List<String>`.
- `getAnnotatedParameterTypes()[0]` is an `AnnotatedType` node describing the type use of `List<String>`, including type annotations and declared type arguments if any.

Do not take `getParameterTypes()[0]` and expect it to be a special object representing `List<String>`; **type erasure** is a foundational property of Java generics.

## 3. How to Obtain an Executable from a Class

The usual starting point is `Class<?>`. You can look up a method or constructor by name/signature:

~~~java
Method method =
        Service.class.getDeclaredMethod(
                "save", java.util.List.class);
~~~

Constructor:

~~~java
Constructor<Service> ctor =
        Service.class.getDeclaredConstructor();
~~~

This is an example where `Service` has a discoverable no-arg constructor. `getDeclaredMethod` and `getDeclaredConstructor` look up members **declared directly** on the class, including private members (though **invocation** is still subject to access checks). They do not traverse all inherited methods the same way `getMethod` does.

Distinction:

| `Class` API | Returned Object | Primary Lookup Scope |
| --- | --- | --- |
| `getMethod(name, types...)` | `Method` | Public methods, including inherited ones found by the API |
| `getDeclaredMethod(name, types...)` | `Method` | Directly declared methods, regardless of modifier |
| `getMethods()` | `Method[]` | Public methods listed by the API |
| `getDeclaredMethods()` | `Method[]` | Directly declared methods |
| `getConstructor(types...)` | `Constructor<T>` | Public constructors of the class |
| `getDeclaredConstructor(types...)` | `Constructor<T>` | Directly declared constructors, regardless of modifier |
| `getConstructors()` | `Constructor<?>[]` | Public constructors |
| `getDeclaredConstructors()` | `Constructor<?>[]` | Directly declared constructors |

**Do not rely on the order** of `getDeclaredMethods()` or `getDeclaredConstructors()` to assume the "first" method is the one you want. When overloads exist, select by exact **name and parameter types**, or filter by a clear contract.

### Lookup Uses Erased Types, Not Generic Type Arguments

Suppose you have the method:

~~~java
static <T extends Number> T identity(T value) {
    return value;
}
~~~

When looking it up via reflection:

~~~java
Method m = Example.class.getDeclaredMethod(
        "identity", Number.class);
~~~

`T extends Number` has an **erasure of `Number`**, so the parameter for reflective lookup is `Number.class`, not `Integer.class` or an imaginary `Class<T>`.

For varargs:

~~~java
void join(String... parts) {
}
~~~

the reflective parameter type is **`String[].class`**:

~~~java
Method m = Example.class.getDeclaredMethod(
        "join", String[].class);
~~~

For an overloaded method, passing the wrong `Class<?>` to `getDeclaredMethod` usually throws `NoSuchMethodException`; there is no "runtime overload resolution like normal Java code" automatically picking the closest match for you.

## 4. Parameter: Modeling a Reflected Parameter

`Executable.getParameters()` returns an array of `java.lang.reflect.Parameter`:

~~~java
Executable executable = method;
Parameter[] parameters = executable.getParameters();
~~~

Each `Parameter` tells you:

| `Parameter` API | Meaning |
| --- | --- |
| `getName()` | Stored parameter name, or a synthesized name if metadata is missing |
| `isNamePresent()` | Whether name metadata is actually present in the class file via the corresponding mechanism |
| `getType()` | `Class` of the parameter type after erasure |
| `getParameterizedType()` | `Type` preserving generic information |
| `getAnnotatedType()` | `AnnotatedType` of the parameter type |
| `getAnnotations()` / `getAnnotation(...)` | Annotations on the parameter declaration |
| `getModifiers()` | Parameter modifiers at the reflection level |
| `isVarArgs()` | Whether the parameter is the final varargs element |
| `isImplicit()` | Implicit parameter according to language/compiler rules |
| `isSynthetic()` | Compiler-generated parameter marked as synthetic |
| `getDeclaringExecutable()` | The `Executable` that owns the parameter |

`Parameter` is a **metadata object**, not the argument value passed during a method execution. Reflection lets you read the **declaration**; it does not automatically keep a history of values passed by callers to the method.

### Parameter Order

The elements in `getParameters()` correspond to the parameter list that reflection sees on the executable. Most regular methods reflect the exact list in source. However, the compiler can generate **implicit/synthetic** parameters in certain constructors or language constructs, so do not assume every parameter was explicitly written by the author.

Especially when writing a framework that supports many kinds of classes, check `isImplicit()`, `isSynthetic()`, names, modifiers, and how the compiler generated the class file. Do not decide behavior based solely on index `0` if a constructor can have compiler-generated parameters.

## 5. Parameter Names: Why Is `javac -parameters` Needed?

Example source code:

~~~java
public void register(String username, int retries) {
}
~~~

If you want reflection to retrieve the names **`username`** and **`retries`**, compile with:

~~~bash
javac -parameters --release 17 Sample.java
~~~

The `-parameters` flag instructs `javac` to write parameter name metadata into the class file so `Parameter` can read it at runtime.

When reading:

~~~java
for (Parameter p : method.getParameters()) {
    System.out.println(p.getName() + " / " + p.isNamePresent());
}
~~~

With a build that preserves name metadata, the reflected names can be `username` and `retries`, and `isNamePresent()` is `true` for the corresponding parameters.

If name metadata is **not** present, reflection may return runtime-synthesized names such as `arg0` and `arg1`, and `isNamePresent()` is `false`. These synthesized names are not an API contract for determining business rules.

**Important distinctions:**
- `-parameters` stores parameter names for reflection.
- Debug information such as `-g` does not replace the `MethodParameters` metadata used by `Parameter.isNamePresent()`. Do not treat names shown in an IDE/debugger as a guarantee that names also appear via the reflection API.
- The `-parameters` flag must be configured **in the actual build**, including Maven/Gradle or the compiler used on CI, not just in a one-off test command on a developer machine.
- If a class is produced by another compiler, bytecode transformer, or code generator, verify metadata after the build; do not assume identical behavior to `javac`.

### Parameter Names Are Not Validation Rules

Having a parameter named `username` does not make Java automatically require the data to be a valid username; `retries` does not automatically check that it is greater than 0. A parameter name is just **metadata**, while validation depends on the logic or framework processing it.

An API may choose to rely on annotations or explicit configuration instead of parameter names if it needs stability against refactoring or obfuscation. Renaming `username` can affect name-based systems, so the contract should be documented.

## 6. Simple Example: One Metadata Reader for Both Method and Constructor

Instead of two separate functions:

~~~java
static void inspectMethod(Method method) {
    System.out.println(method.getParameterCount());
}

static void inspectConstructor(Constructor<?> constructor) {
    System.out.println(constructor.getParameterCount());
}
~~~

you can use **one** function accepting `Executable`:

~~~java
static void inspect(Executable executable) {
    System.out.println(executable.getName());
    for (Parameter parameter : executable.getParameters()) {
        System.out.println(parameter.getType().getTypeName());
    }
}
~~~

Calling it:

~~~java
inspect(SomeClass.class.getDeclaredMethod("run", String.class));
inspect(SomeClass.class.getDeclaredConstructor(String.class));
~~~

The snippets above are **illustrative code assuming `SomeClass` has those exact two members**, requiring imports and handling `NoSuchMethodException`. The key point is **polymorphism at the reflection layer**: a caller can pass either a `Method` or a `Constructor<?>` and the shared code still works.

### When Must You Drop Down to the Specific Subclass?

`Executable` does not provide a common `execute` operation to replace two different mechanisms. When you want to call a method:

~~~java
Object result = method.invoke(receiver, args);
~~~

when you want to instantiate an object:

~~~java
Object instance = constructor.newInstance(args);
~~~

These two APIs **belong to two different subclasses**. If code receives an arbitrary `Executable` and needs to execute it, it must distinguish `instanceof Method` and `instanceof Constructor<?>`, check accessibility, and handle exceptions appropriately for each case.

## 7. Declaration Annotations vs. Type-Use Annotations

This is a very important distinction in modern Java Reflection. Consider these two annotations:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface NamedInput {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface TaggedType {
    String value();
}
~~~

A method can be written as:

~~~java
void send(
        @NamedInput("request")
        @TaggedType("non-empty-text") String payload) {
}
~~~

`@NamedInput` is on the **parameter declaration**. `@TaggedType` is on the **type use `String`**. The two kinds of metadata can be read through different APIs.

~~~java
Parameter parameter = method.getParameters()[0];

NamedInput name = parameter.getAnnotation(NamedInput.class);
TaggedType tag = parameter.getAnnotatedType()
                          .getAnnotation(TaggedType.class);
~~~

Equivalent at the `Executable` level:

~~~java
java.lang.annotation.Annotation[][] declarations =
        executable.getParameterAnnotations();

AnnotatedType[] annotatedTypes =
        executable.getAnnotatedParameterTypes();
~~~

**Do not assume** an annotation targeting `TYPE_USE` will appear when calling `parameter.getAnnotation(...)` on the parameter declaration, or that an annotation targeting `PARAMETER` will appear in `getAnnotatedType()`. If a framework supports both, it needs to read the right location.

### `@Retention` Determines Runtime Visibility

If an annotation needs to be retrieved via `getAnnotation(...)` at runtime, it usually must have:

~~~java
@Retention(RetentionPolicy.RUNTIME)
~~~

The default retention is `CLASS` if omitted. `CLASS` does not guarantee the annotation is exposed through standard runtime reflection. `RUNTIME` allows reading the metadata, but **does not automatically run validation**.

For example, a marker `@NonNull` defined only with `@Target(TYPE_USE)` does not automatically make `javac` forbid null; a checker or contract-enforcing logic is needed.

## 8. Parameter Types: Raw, Generic, and Annotated

Suppose:

~~~java
class Handler {
    void process(
            java.util.List<@TaggedType("item") String> names) {
    }
}
~~~

For the method `process`:

~~~java
Executable executable =
        Handler.class.getDeclaredMethod(
                "process", java.util.List.class);
~~~

Three perspectives:

**1. Class type after erasure**

~~~java
Class<?> raw =
        executable.getParameterTypes()[0];

// raw == java.util.List.class
~~~

**2. Generic type**

~~~java
java.lang.reflect.Type type =
        executable.getGenericParameterTypes()[0];

// type may be a ParameterizedType for List<String>
~~~

**3. Type with type annotations**

~~~java
AnnotatedType annotated =
        executable.getAnnotatedParameterTypes()[0];
~~~

If you want to read metadata inside `List<@TaggedType String>`, when the annotated type is `AnnotatedParameterizedType`:

~~~java
java.lang.reflect.AnnotatedParameterizedType listType =
        (java.lang.reflect.AnnotatedParameterizedType) annotated;

AnnotatedType element =
        listType.getAnnotatedActualTypeArguments()[0];
~~~

`element.getAnnotation(TaggedType.class)` retrieves the annotation on the **String type** inside the list. This is why `AnnotatedType` cannot be replaced by `Class<?>` in every tool.

## 9. Generic Methods and Type Parameters of an Executable

`Executable.getTypeParameters()` returns the **type parameters declared by the method or constructor itself**, not automatically every type parameter of the enclosing class.

Example:

~~~java
class Tools {
    static <T extends Number> T identity(T value) {
        return value;
    }
}
~~~

Reflection:

~~~java
Method identity =
        Tools.class.getDeclaredMethod(
                "identity", Number.class);

java.lang.reflect.TypeVariable<?>[] vars =
        identity.getTypeParameters();
~~~

`vars.length` is `1` and `vars[0].getName()` is `"T"`. `getParameterTypes()[0]` is `Number.class` due to erasure of `T extends Number`.

If a class `Box<T>` has a method that does not declare its own generic type parameters, `method.getTypeParameters()` may be empty even though the method uses the class's type variable `T`. When you need the **class's** type parameters, read `Box.class.getTypeParameters()`.

### Generic Exception Types

Generic methods can declare type variables in their `throws` clause within Java's rules. `getGenericExceptionTypes()` preserves the `Type` structure, while `getExceptionTypes()` reduces them to `Class<?>` after erasure. If there are annotations on exception types, `getAnnotatedExceptionTypes()` provides access to type-use metadata.

**Documenting** this difference is important if a framework needs to publish generic API signatures rather than only processing runtime classes.

## 10. Varargs: Still an Array in Metadata

Example:

~~~java
public String combine(String... parts) {
    return String.join("|", parts);
}
~~~

In source, a caller can invoke `combine("a", "b")`, but in reflection:

- `Executable.isVarArgs()` returns `true`.
- `getParameterTypes()` contains a final parameter type of `String[].class`.
- `getParameters()[lastIndex].isVarArgs()` indicates whether that final parameter is a varargs parameter.

To look it up:

~~~java
Method combine =
        Example.class.getDeclaredMethod(
                "combine", String[].class);
~~~

Do not write `getDeclaredMethod("combine", String.class)` just because callers usually pass a single string. Reflection uses the **post-compilation method signature**.

### Invoking a Varargs Method via `Method.invoke`

`Method.invoke(Object receiver, Object... args)` itself takes `Object... args`. Therefore, to pass a **`String` array as a single argument to the target method**, you can write:

~~~java
Object result = combine.invoke(
        receiver, (Object) new String[]{"a", "b"});
~~~

This is **illustrative code** with `combine` as a `Method` and `receiver` as an appropriate target object. Casting the array to `Object` distinguishes the array meant as **one argument** for the target method from the varargs of `Method.invoke` itself.

**Do not treat reflective `invoke` as an overload resolver that automatically handles all varargs like normal Java syntax.** Reflection operates on an already-resolved method and argument array; passing the wrong shape can cause `IllegalArgumentException`.

## 11. Implicit and Synthetic Parameters

This is why a tool needs to read metadata carefully instead of always assuming `getParameterCount()` equals the number of parameter names visible in source.

- **Implicit parameter**: a parameter introduced into the method/constructor model by a language construct, not necessarily written in source as a normal formal parameter.
- **Synthetic parameter**: a parameter generated by the compiler and marked with synthetic information.
- `Parameter.isImplicit()` and `Parameter.isSynthetic()` are provided so tools can distinguish them when appropriate metadata is present.

Cases such as a **non-static inner class constructor**, enum constructors, or compiler-generated classes can carry parameters that do not correspond 1-to-1 with a normal source parameter list.

Practical points:

1. For a **non-static inner class** constructor, the compiler may need to pass the enclosing instance.
2. For a **static nested class**, there is normally no enclosing-instance argument like a non-static inner class has.
3. For a **record**, constructor parameters have their own name/modifier/metadata rules starting in Java versions that support records; inspect the specific API/bytecode rather than assuming every constructor behaves like a regular class.
4. Compilers, code generators, and bytecode enhancers can add synthetic methods or parameters.
5. If a tool depends on **names or implicit/synthetic status**, check `isNamePresent()`, `isImplicit()`, and `isSynthetic()` on the actual build.

Do not use this example as encouragement to manually patch bytecode based on assumptions. The goal is to accurately read the real data reported by reflection.

## 12. Return Type: A Key Difference Between Method and Constructor

`Method` has its own APIs:

~~~java
Class<?> returnType = method.getReturnType();
java.lang.reflect.Type genericResult =
        method.getGenericReturnType();
~~~

`getReturnType()` returns `void.class` for a `void` method; `getGenericReturnType()` handles generic result types.

A constructor **does not** have a return type in Java declaration syntax, because its job is to initialize an instance. When you want to obtain an instance via reflection:

~~~java
Object instance = constructor.newInstance(arguments);
~~~

Do not write `constructor.getReturnType()` the way you call `Method.getReturnType()`, because that is **not** a common API exposed on `Executable`.

`Executable` has common annotated-type APIs (such as `getAnnotatedReturnType()`), but **do not infer from the presence of a shared method name that a constructor has a declared return type like a method**. When writing tools that process return-value contracts, you usually need to distinguish `Method` and `Constructor<?>` semantically.

### `getAnnotatedReceiverType`

`Executable.getAnnotatedReceiverType()` lets you query type-use metadata of the **receiver** when an applicable receiver exists. In many static methods, the result may be `null` because there is no receiver instance.

This is a useful corner case for static analyzers. Do not confuse the receiver type with the **first regular parameter**, and do not assume every method has receiver annotations. Code handling receiver metadata must check for `null`.

## 13. Modifiers, Declaring Class, and Executable Name

`Executable.getModifiers()` returns a bitmask. Use `java.lang.reflect.Modifier` to interpret it:

~~~java
int flags = executable.getModifiers();

boolean isPublic = Modifier.isPublic(flags);
boolean isStatic = Modifier.isStatic(flags);
~~~

These methods are not business validation. Modifiers only describe properties of the declaration according to the language/bytecode.

`getDeclaringClass()` returns the class or interface that owns the declaration:

~~~java
Class<?> owner = executable.getDeclaringClass();
~~~

If you obtain an inherited public method via reflection on a subclass, **the declaring class may be a superclass or interface**. Do not assume the owner is always the class on which you called `getMethod(...)`.

For `getName()`:
- `Method.getName()` is the method name, such as `"save"`.
- `Constructor.getName()` describes the declaring class's name per the reflection contract, not a method named `"<init>"` used as a public Java source identifier.

**Do not parse `toString()` / `toGenericString()` to extract parameter names, modifiers, or generic types.** Dedicated structured APIs are less error-prone and clearer.

## 14. Complete Java 17+ Program: Same API for Method and Constructor

Create the file **`ExecutableMetadataDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Constructor;
import java.lang.reflect.Executable;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.lang.reflect.Parameter;

public class ExecutableMetadataDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface Label {
        String value();
    }

    static final class Order {
        private final String customer;
        private final int quantity;

        public Order(@Label("buyer") String customer, int quantity) {
            this.customer = customer;
            this.quantity = quantity;
        }

        public String summarize(
                @Label("prefix") String prefix,
                int multiplier) {
            return prefix + customer + ":" + (quantity * multiplier);
        }

        public static <T extends Number> T identity(T value) {
            return value;
        }

        public String join(String... parts) {
            return String.join("|", parts);
        }
    }

    static void inspect(Executable executable) {
        String kind = executable instanceof Constructor<?>
                ? "constructor" : "method";
        System.out.println("kind=" + kind);
        System.out.println("parameters=" +
                executable.getParameterCount());

        for (Parameter p : executable.getParameters()) {
            Label label = p.getAnnotation(Label.class);
            String labelValue =
                    label == null ? "-" : label.value();

            System.out.println("param=" + p.getName()
                    + ":" + p.getType().getSimpleName()
                    + ":named=" + p.isNamePresent()
                    + ":label=" + labelValue);
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Constructor<Order> constructor =
                Order.class.getDeclaredConstructor(
                        String.class, int.class);

        Method summarize =
                Order.class.getDeclaredMethod(
                        "summarize", String.class, int.class);

        Method identity =
                Order.class.getDeclaredMethod(
                        "identity", Number.class);

        Method join =
                Order.class.getDeclaredMethod(
                        "join", String[].class);

        inspect(constructor);
        inspect(summarize);

        System.out.println("return=" +
                summarize.getReturnType().getSimpleName());

        System.out.println("generic-parameter=" +
                identity.getTypeParameters()[0].getName());

        System.out.println("erased-parameter=" +
                identity.getParameterTypes()[0].getSimpleName());

        System.out.println("static=" +
                Modifier.isStatic(identity.getModifiers()));

        System.out.println("varargs=" + join.isVarArgs());

        System.out.println("last-varargs=" +
                join.getParameters()[0].isVarArgs());

        Order order = constructor.newInstance("Lan", 3);
        Object result = summarize.invoke(
                order, "order=", 2);

        System.out.println("invoke=" + result);
    }
}
~~~

Compile with JDK 17 or newer supporting `--release 17` and **enable parameter name retention**:

~~~bash
javac --release 17 -parameters ExecutableMetadataDemo.java
java ExecutableMetadataDemo
~~~

**Exact stdout when compiled with `-parameters`:**

~~~text
kind=constructor
parameters=2
param=customer:String:named=true:label=buyer
param=quantity:int:named=true:label=-
kind=method
parameters=2
param=prefix:String:named=true:label=prefix
param=multiplier:int:named=true:label=-
return=String
generic-parameter=T
erased-parameter=Number
static=true
varargs=true
last-varargs=true
invoke=order=Lan:6
~~~

### Checking Why the Example Compiles and Runs Correctly

1. `Order` is a **static nested class**, so its constructor is declared as `Order(String,int)` and can be looked up with those exact two `Class<?>` objects; there is no mandatory enclosing-instance argument as with a non-static inner class.
2. `@Label` has `RUNTIME` retention and `PARAMETER` target, so `Parameter.getAnnotation(Label.class)` returns the marker on the two annotated parameters.
3. `-parameters` causes the compiler to record the names `customer`, `quantity`, `prefix`, and `multiplier`; `isNamePresent()` is `true` when name metadata is retained.
4. `summarize(String,int)` returns `String`, so `getReturnType().getSimpleName()` is `String`.
5. `identity` declares the type parameter `<T extends Number>`; `getTypeParameters()[0].getName()` is `T`. When using `getDeclaredMethod`, the parameter is erased to `Number.class`.
6. `Modifier.isStatic(...)` returns `true` for `identity`.
7. `join(String... parts)` is varargs; reflection sees a single `String[]` array parameter. `join.isVarArgs()` and `getParameters()[0].isVarArgs()` are both `true`.
8. `constructor.newInstance("Lan", 3)` creates an `Order`; `summarize.invoke(order, "order=", 2)` produces `"order=Lan:6"`.
9. `main` declares `throws ReflectiveOperationException`, which is the superclass of the relevant checked reflection exceptions in this snippet (`NoSuchMethodException`, `InstantiationException`, `IllegalAccessException`, `InvocationTargetException`). Neither `summarize` nor the constructor here **declares any additional business checked exceptions** to handle.

**Note:** If you omit `-parameters` when compiling, the printed **parameter names** and `named` values will change according to the actual metadata present; the example no longer guarantees the stdout above. Use the exact compile command shown when comparing output verbatim.

### Lessons from the Example

`inspect(Executable executable)` is shared by both the constructor and the method, yet execution remains separate:

- `constructor.newInstance(...)` creates an object.
- `summarize.invoke(...)` invokes the looked-up method on that instance.

For introspection, `Executable` reduces code duplication; for actual invocation, you must use the specific `Method` or `Constructor<?>` type.

## 15. Invocation and Exception Handling

Method invocation:

~~~java
Object value = method.invoke(receiver, arguments);
~~~

Constructor invocation:

~~~java
Object created = constructor.newInstance(arguments);
~~~

Both operations are subject to type checks, access checks, and exceptions. Common errors:

| Situation | Exception / Meaning |
| --- | --- |
| Signature not found | `NoSuchMethodException` during lookup |
| Access not permitted | `IllegalAccessException` in applicable cases |
| Wrong argument count or types | `IllegalArgumentException` |
| Invoked method/constructor throws an exception | May be wrapped in `InvocationTargetException` |
| Constructor belongs to an abstract class | Cannot instantiate an abstract type; `InstantiationException` may be thrown in applicable cases |
| Attempting to open access to a module-restricted member | May throw `InaccessibleObjectException` or fail to open accessibility |

**Important:** `InvocationTargetException` carries the exception thrown by the code **inside the invoked method or constructor**. A call that succeeds at the reflection layer can still fail because the invoked logic threw an exception. When debugging, inspect `getCause()` on the wrapper instead of only logging `InvocationTargetException`.

### Caution with Accessible Members and Java Modules

Since Java 9, JPMS (Java Platform Module System) enforces strong encapsulation rules for modules. Calling `setAccessible(true)` or `trySetAccessible()` is not a pass to cross every module boundary. Deep reflection into non-public members of libraries or the JDK can be rejected if the package is not appropriately opened.

In modern frameworks, you should:
- Prefer public APIs whenever possible.
- Avoid depending on internal JDK APIs.
- If deep reflection is necessary, understand `exports`/`opens` for the module containing the relevant package.
- Avoid using command-line flags that open all modules without clear justification and controls.
- Use `MethodHandles` where appropriate for architecture/performance, while still respecting access control rules.

Reflection should manage access permissions as part of API design, not as a default mechanism to bypass Java's security checks.

## 16. Executable Metadata in Real-World Frameworks

### A. Router / Dependency Injection

A framework needs to:
1. Locate the appropriate constructor.
2. Read `Parameter[]` of the constructor.
3. Inspect annotations such as `@Named` or `@Qualifier` on **declarations**.
4. Read the parameter's raw/generic type to determine the dependency.
5. Define a policy when parameter names are absent due to missing `-parameters`.
6. Create the instance via an appropriate invocation mechanism with contextual error handling.

`Executable` lets a framework use one shared parameter-reading pipeline for both constructor injection and method injection, while **dependency resolution** itself is framework behavior, not built into the JDK.

### B. HTTP Endpoint / RPC

A system may inspect method parameter metadata to map routes, query params, or bodies. You must distinguish:
- Source parameter names (which may be missing).
- Framework-specific annotations like `@PathVariable`/`@RequestParam`.
- Type arguments such as `List<Order>`.
- Whether validation annotations are actually processed by a runtime processor.

Do not assume an annotation with the same name in a different framework carries the same meaning; the library's package, version, and contract determine that.

### C. API Documentation Tools

A doc generator can output:
- `getDeclaringClass()`, `getName()`.
- Generic types and annotations of parameters.
- Modifiers and exceptions.
- Differences between methods and constructors.
- Parameter names if stored.

If you only print `toGenericString()` and use regex to parse out types, you are bypassing the structured APIs Java already provides.

### D. Unit Tests for Metadata

A test can verify `-parameters` is enabled:

~~~java
Method method =
        Service.class.getDeclaredMethod(
                "execute", String.class);

Parameter p = method.getParameters()[0];

if (!p.isNamePresent()) {
    throw new AssertionError(
            "Compile with -parameters");
}
~~~

This is **illustrative code**: it requires `Service.execute(String)` and handling lookup exceptions in the test. If a framework relies on real names, testing the actual built artifact catches misconfigurations early.

## 17. Common Misconceptions That Cause Bugs

1. **"Executable has a shared `invoke` method."** No; use `Method.invoke` or `Constructor.newInstance`.
2. **"Methods and constructors are identical because both extend `Executable`."** They share metadata, but differ in semantics, lookup, and invocation.
3. **"`getParameterTypes` returns full generics."** No; it returns `Class<?>[]` after erasure. Use `getGenericParameterTypes()` when needed.
4. **"Reflection always sees source parameter names."** No; it depends on class-file metadata, typically requiring `javac -parameters`.
5. **"If debug symbols exist, `isNamePresent` must be true."** No; debug local variable tables do not replace `MethodParameters` metadata.
6. **"`Parameter` is a runtime argument."** No; it describes the declaration, not values passed during a call.
7. **"`getParameterCount` always equals the number of parameters visible in source."** Not strictly; implicit/synthetic parameters exist in some cases.
8. **"A non-static inner class constructor has no extra parameters."** It may require an enclosing-instance argument.
9. **"A varargs method receives each element in reflection as a separate parameter."** No; a varargs parameter is represented as an array in the signature.
10. **"`getDeclaredMethod(..., String.class)` finds a method taking `List<String>`."** No; lookup uses `List.class` for a generic `List` parameter.
11. **"An annotation on a parameter type and an annotation on the declaration are the same."** No; they use different reflection APIs.
12. **"`@Retention(RUNTIME)` automatically runs validation."** No; it only keeps metadata readable at runtime.
13. **"`setAccessible(true)` bypasses every module boundary."** No; JPMS enforces access restrictions.
14. **"`getDeclaredMethods` is ordered like source code."** No such ordering guarantee exists.
15. **"You can call `Method.getReturnType` directly on `Executable`."** No; `getReturnType()` is an API on `Method`.
16. **"A method's `getTypeParameters()` always includes the class's type parameters."** No; those are two separate declaration scopes.
17. **"Errors inside an invoked method propagate unwrapped."** They may be wrapped in `InvocationTargetException`.
18. **"Reflection automatically validates business rules based on names and annotations."** No; an implemented validator/checker/framework is required.

## 18. Practice Exercises

**Exercise 1 — One `inspect` function.** Create a class `Account` with constructor `Account(String id)` and method `void rename(String label)`. Use one `inspect(Executable e)` method to print the parameter count and parameter types of both.

**Exercise 2 — Comparing three views.** Write a method `void accept(List<String> values)`; via reflection, call `getParameterTypes()`, `getGenericParameterTypes()`, and `getAnnotatedParameterTypes()`. Explain why the first only sees `List.class`.

**Exercise 3 — Parameter names.** Compile the same class containing `void send(String address, int retries)` once with `-parameters` and once without. Observe `getName()` and `isNamePresent()`; why should production code not rely on `arg0` names?

**Exercise 4 — Annotation locations.** Define `@Target(PARAMETER)` and `@Target(TYPE_USE)` annotations. Place both on a single parameter, then read them via `Parameter.getAnnotation` and `Parameter.getAnnotatedType().getAnnotation`, respectively.

**Exercise 5 — Generic method.** Write `static <T extends Number> T pass(T value)`. Why does `getDeclaredMethod("pass", Integer.class)` fail to find this signature, whereas `Number.class` works?

**Exercise 6 — Varargs.** Given `String join(String... pieces)`, specify the `Class<?>` needed for reflective lookup and how to call `Method.invoke` passing a `String` array as a single argument.

**Exercise 7 — Reflective invocation.** Use `Constructor.newInstance` to create an instance, then use `Method.invoke` to call a public method. Catch the appropriate exceptions and explain the role of `InvocationTargetException.getCause()`.

**Exercise 8 — Implicit/synthetic.** Contrast a `static` nested class and a non-static inner class with respect to the enclosing instance. Explain why tools reading constructor metadata must check `Parameter.isImplicit()`/`isSynthetic()` rather than only counting source parameters.

**Exercise 9 — Overloading.** A class has `process(String)` and `process(Object)`. How do you use `getDeclaredMethod` to select one exact signature? Why is passing only the method name insufficient?

**Exercise 10 — Modules.** If `setAccessible(true)` fails on a private member of another module, what should you inspect in `module-info.java`? Why should opening all modules not be the default solution?

## 19. Checklist for Using Executable Safely in Modern Systems

When building a library or framework that uses Reflection:

1. **Choose the right lookup scope**: public inherited vs. directly declared members.
2. **Identify signatures explicitly**: name + erased parameter types.
3. **Use `Executable` for shared metadata**, and distinguish `Method`/`Constructor` when invoking.
4. **Do not assume reflected ordering** of method/constructor lists.
5. **Check name metadata** with `isNamePresent()`; configure `-parameters` in the build if needed.
6. **Read types according to purpose**: `Class<?>` vs. `Type` vs. `AnnotatedType`.
7. **Read annotations from the right location**: parameter declaration vs. type use.
8. **Inspect `implicit`/`synthetic`/`varargs`** when mapping complex parameters.
9. **Do not treat names or annotations as automatic validation**.
10. **Check access rules** for visibility and JPMS modules.
11. **Handle invoked errors** via `InvocationTargetException` and its cause.
12. **Test on the actual built artifact**, especially metadata emitted by compilers/plugins.
13. **Avoid relying on internal JDK APIs** or assumptions that break encapsulation.
14. **Account for generic erasure limits**, and do not infer per-instance type arguments solely from `getClass()`.

## 20. Summary

- `Executable` is the **common abstract class for `Method` and `Constructor<T>`** in Java Reflection, used to access parameter metadata and shared executable characteristics.
- `getParameters()` returns `Parameter[]`; `Parameter` exposes name, type, annotations, varargs, implicit/synthetic status, and declaring executable.
- **Parameter names are only reliable when metadata is stored**, typically via `javac -parameters`; `isNamePresent()` is a required check.
- **`getParameterTypes()` differs from `getGenericParameterTypes()` and `getAnnotatedParameterTypes()`**, corresponding to raw/erased, generic, and annotated types.
- `Method.invoke` and `Constructor.newInstance` are **two distinct execution mechanisms**; `Executable` does not unify them into a single call.
- Reflection can throw lookup, access, invocation, and module-access errors; handle them in the appropriate context.
- Reading metadata **does not automatically enforce validation** and does not bypass type erasure.
- These APIs were introduced in Java 8 and **remain applicable in Java 17+ and current Java releases**; when combining them with modern features like JPMS or records, verify against the Javadoc/JLS for your target JDK.

## 21. Official References

1. Java SE 17 API, **Executable**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Executable.html
2. Java SE 17 API, **Parameter**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Parameter.html
3. Java SE 17 API, **Method**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html
4. Java SE 17 API, **Constructor**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Constructor.html
5. Java SE 17 API, **Type** and **AnnotatedType**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Type.html and https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedType.html
6. Java SE 17 API, **Modifier**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Modifier.html
7. Java SE 17 API, **InvocationTargetException**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationTargetException.html
8. Java SE 17 API, **InaccessibleObjectException**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html
9. JDK 17, **javac -parameters**: https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html
10. Java Language Specification, **`8.4 Method Declarations` and `8.8 Constructor Declarations`**: https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html

When using parameter metadata to build a public contract in a framework, verify annotation targets/retention, how the compiler generates the class file, the `-parameters` flag, and module access on the exact JDK used by your project. Those are the factors that determine whether a Reflection-based system operates reliably—not the number of APIs the code calls.