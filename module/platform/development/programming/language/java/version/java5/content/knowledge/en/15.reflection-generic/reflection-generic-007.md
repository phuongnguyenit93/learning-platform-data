# TypeVariable and Type Bounds

## 1. Problem: What of Generics Is Visible When Running Java?

In Java, a generic declaration like `class Repository<T extends Number>` tells the compiler that type values `T` must belong to a certain type domain. When an application needs to read this declaration structure to generate schemas, validate plugins, produce API documentation, or analyze data types, Reflection provides the **`TypeVariable`** object describing the type parameter `T` and its **upper bounds**.

Example:

~~~java
import java.io.Serializable;

class NumericStore<T extends Number & Comparable<T> & Serializable> {
    public T select(T left, T right) {
        return left.compareTo(right) >= 0 ? left : right;
    }
}
~~~

Here, `T` is a *type variable* declared on the `NumericStore` class. The list of bounds is `Number`, `Comparable<T>`, `Serializable`. Reflection can retrieve this list using `getBounds()`; however, it **cannot generally infer that every `NumericStore<Integer>` object at runtime carries the type argument `Integer`**. This distinction is central when combining Reflection with the *type erasure* mechanism.

This lesson belongs to the `JAVA_VERSION_JAVA5` module, in which generics and APIs for reading generic metadata are still used in modern Java. After this lesson, you will be able to:

- Locate `TypeVariable` via `Class`, `Method`, and `Constructor`, and identify its declaration source using `getGenericDeclaration()`.
- Read `getName()` and `getBounds()`, including multiple bounds with the `&` operator and the case with no declared bounds.
- Classify each `Type` into `Class`, `ParameterizedType`, or `TypeVariable` when reading a bound.
- Distinguish the list of upper bounds, erasure of a type parameter, and concrete type arguments of a subclass.
- Read annotations on type bounds via `getAnnotatedBounds()` when an API needs additional metadata.
- Recognize the limitations of Reflection to avoid incorrect casts and design APIs with clear contracts.

## 2. How Does `TypeVariable` Fit into the Reflection Type Model?

Java Reflection has two API groups to distinguish: methods that reveal the **runtime class type** (such as `Field.getType()`) and methods that reveal the **generic declaration stored in metadata** (such as `Field.getGenericType()`).

Main interfaces in `java.lang.reflect`:

| Reflection Type | Represents | Example |
| --- | --- | --- |
| `Type` | Common interface of Java type descriptors | Any type returned by generic APIs |
| `Class<?>` | A class, interface, array type, or primitive type | `String.class`, `Number.class` |
| `ParameterizedType` | Parameterized type with concrete/type-variable arguments | `List<String>`, `Comparable<T>` |
| `TypeVariable<D extends GenericDeclaration>` | Type parameter **declared** in a class/method/constructor | `T` in `class Store<T>` |
| `WildcardType` | Wildcard question mark and its bounds | `? extends Number`, `? super Integer` |
| `GenericArrayType` | Array whose component type is a generic type not representable by `Class` | `T[]` |

Do not equate `TypeVariable` with a `Class` object. For example, the bound `Comparable<T>` is a **`ParameterizedType`**, while the argument `T` of `Comparable<T>` is in turn a `TypeVariable`. These structures can be nested across multiple levels.

Diagram of `T extends Number & Comparable<T> & Serializable`:

~~~text
TypeVariable T
  |
  +-- getName() ----------------------> "T"
  |
  +-- getGenericDeclaration() --------> NumericStore.class
  |
  +-- getBounds() --------------------> Type[]
       |
       +-- [0] Class<?> -------------> Number.class
       +-- [1] ParameterizedType ----> Comparable<T>
       |          |
       |          +-- actualTypeArguments[0] --> TypeVariable T
       |
       +-- [2] Class<?> -------------> Serializable.class
~~~

The bound list describes **declared constraints** on `T`, not a list of every concrete class that could be used as `T`.

## 3. Declaring Bounds: Single, Multiple, and No Explicit Bounds

For a type parameter, bounds can be declared using the `extends` syntax. In generics, the keyword `extends` also applies when the bound is an interface.

~~~java
class AnyBox<T> { }

class NumberBox<N extends Number> { }

class ComparableBox<E extends Comparable<E>> { }

class NumericBox<
        T extends Number & Comparable<T> & java.io.Serializable> { }
~~~

| Declaration | `getBounds()` (in order) | Erasure of Type Variable |
| --- | --- | --- |
| `<T>` | `Object` (implicit bound) | `Object` |
| `<N extends Number>` | `Number` | `Number` |
| `<E extends Comparable<E>>` | `Comparable<E>` | Raw `Comparable` |
| `<T extends Number & Comparable<T> & Serializable>` | `Number`, `Comparable<T>`, `Serializable` | `Number` |

Rules to remember:

1. The constraint list can contain **at most one concrete class**, and if present, that class must come **first**. The remaining bounds are interfaces.
2. When all bounds are interfaces, the first interface is the **first bound** and is used to determine the erasure of the type variable.
3. `getBounds()` returns each bound in **exact declaration order**. This order matters for erasure, even though interface constraints apply simultaneously in business semantics.
4. If no bound is declared at all, Reflection returns an array containing **one element `Object`**, rather than an empty array.
5. `&` here is type intersection (*intersection bounds*) in a generic declaration, not the bitwise AND of integers or boolean expressions.

A declaration `<T extends String & Runnable>` is invalid if `String` is a `final` class that does not implement `Runnable`; intersection bounds must produce a type domain satisfying Java's rules. A generic cannot arbitrarily list multiple classes as bounds.

### Why Does the First Bound Matter?

Java generics use *type erasure*. With `T extends Number & Comparable<T> & Serializable`, the erased type of `T` is `Number`. Consequently, at the bytecode signature level, a method `T select(T, T)` corresponds to `Number select(Number, Number)` in its erased representation, even though the generic signature can still describe `T` and its bounds.

If the list contains only interfaces, e.g. `<T extends Runnable & AutoCloseable>`, the erasure of `T` is `Runnable`. Do not treat erasure as the full constraint list: `getBounds()` still lets you read the remaining interfaces when generic metadata is present.

## 4. Main APIs of `TypeVariable`

`TypeVariable<D>` has parameter `D` as the generic declaration type, belonging to `GenericDeclaration`. A type variable can belong to a class, interface, generic method, or generic constructor.

| API | Meaning | Warning |
| --- | --- | --- |
| `getName()` | Returns the declared name, such as `"T"` or `"E"` | Names can be identical across different scopes |
| `getBounds()` | Returns `Type[]` describing upper bounds in order | Must not cast the whole array to `Class<?>[]` |
| `getGenericDeclaration()` | Returns the `Class`, `Method`, or `Constructor` that declared the type variable | Distinguishes two `T`s from two different declarations |
| `getAnnotatedBounds()` | Returns `AnnotatedType[]` for each bound | Used when annotations appear at type-use positions, since Java 8 |
| `getTypeName()` | String form convenient for display | Does not replace inspecting the `Type` structure |
| `getAnnotations()`/`getDeclaredAnnotations()` | Annotations attached **directly on the type parameter declaration** | Different from annotations placed on the bound itself |

To retrieve `TypeVariable`, use `getTypeParameters()` of the declaration owner:

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.TypeVariable;

class Utility<T> {
    public <U> U identity(U value) {
        return value;
    }

    static void inspect() throws NoSuchMethodException {
        TypeVariable<?>[] classVariables =
                Utility.class.getTypeParameters(); // T

        Method method = Utility.class.getDeclaredMethod(
                "identity", Object.class);
        TypeVariable<?>[] methodVariables =
                method.getTypeParameters(); // U

        System.out.println(classVariables[0].getName());
        System.out.println(methodVariables[0].getName());
    }
}
~~~

`Class.getTypeParameters()` returns the type parameters declared **directly on that class/interface**. It does not return type arguments of a usage of that class elsewhere. Similarly, `Method.getTypeParameters()` retrieves type parameters declared by the method itself; if the method merely uses `T` from the class without declaring a new type variable, the result may be an empty array.

## 5. Runnable Example: Reading the Bound List and Declaration Source

The following snippet is a **standalone example in `TypeVariableBoundsDemo.java`**, using Java 11 or later. The core type-variable APIs have existed since Java 5 generics; `getAnnotatedBounds()` and type-use annotations remain useful in modern Java.

~~~java
import java.io.Serializable;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface TrackedBound {}

class NumericStore<T extends @TrackedBound Number
        & Comparable<T> & Serializable> {

    public T select(T left, T right) {
        return left.compareTo(right) >= 0 ? left : right;
    }

    public <U extends CharSequence & Comparable<U>> U prefer(U left, U right) {
        return left.compareTo(right) >= 0 ? left : right;
    }
}

public final class TypeVariableBoundsDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        TypeVariable<?> t = NumericStore.class.getTypeParameters()[0];

        System.out.println("Name: " + t.getName());
        System.out.println("Declaration: " + t.getGenericDeclaration());

        for (Type bound : t.getBounds()) {
            System.out.println("Bound: " + bound.getTypeName());
            if (bound instanceof ParameterizedType) {
                ParameterizedType parameterized = (ParameterizedType) bound;
                System.out.println("  Raw: "
                        + parameterized.getRawType().getTypeName());
                for (Type arg : parameterized.getActualTypeArguments()) {
                    System.out.println("  Argument: " + arg.getTypeName());
                }
            }
        }

        for (AnnotatedType bound : t.getAnnotatedBounds()) {
            System.out.println("Annotated bound: " + bound.getType().getTypeName()
                    + ", tracked="
                    + bound.isAnnotationPresent(TrackedBound.class));
        }

        // Erasure của T là Number: dùng Number.class để tìm phương thức.
        Method select = NumericStore.class.getMethod(
                "select", Number.class, Number.class);
        System.out.println("Runtime parameter: "
                + select.getParameterTypes()[0].getTypeName());
        System.out.println("Generic parameter: "
                + select.getGenericParameterTypes()[0].getTypeName());

        Method prefer = NumericStore.class.getMethod(
                "prefer", CharSequence.class, CharSequence.class);
        TypeVariable<?> u = prefer.getTypeParameters()[0];
        System.out.println("Method variable: " + u.getName());
        System.out.println("Method declaration: "
                + u.getGenericDeclaration());
        System.out.println("Method first bound: "
                + u.getBounds()[0].getTypeName());
    }
}
~~~

Key output lines to observe:

~~~text
Name: T
Bound: java.lang.Number
Bound: java.lang.Comparable<T>
  Raw: java.lang.Comparable
  Argument: T
Bound: java.io.Serializable
Runtime parameter: java.lang.Number
Generic parameter: T
Method variable: U
Method first bound: java.lang.CharSequence
~~~

In addition to the lines above, the program also prints the declaration owner and the annotated bounds. The first bound `Number` is annotated with `@TrackedBound`, so `isAnnotationPresent(TrackedBound.class)` on that bound returns `true`; the remaining bounds return `false`.

To run the example, you only need one source file containing the package-private types and one `public` class matching the filename; the example requires no libraries outside the JDK. Do not treat `getTypeName()` or `toString()` output as a stable machine-readable schema format: when implementing logic, use the `Type` structure itself and the corresponding APIs.

## 6. Parameterized Bound: `Comparable<T>` Is Not `Class<?>`

A common mistake is writing:

~~~java
for (Type bound : variable.getBounds()) {
    Class<?> boundClass = (Class<?>) bound; // Có thể ClassCastException
}
~~~

This line only works when **every** bound is represented by `Class`. With `Comparable<T>`, the corresponding element is a `ParameterizedType`, so casting to `Class<?>` will fail.

How to inspect by kind:

~~~java
static void explainBound(Type bound) {
    if (bound instanceof Class<?>) {
        Class<?> raw = (Class<?>) bound;
        System.out.println("Class bound: " + raw.getName());
    } else if (bound instanceof ParameterizedType) {
        ParameterizedType parameterized = (ParameterizedType) bound;
        System.out.println("Parameterized bound: " + bound.getTypeName());
        System.out.println("Raw type: "
                + parameterized.getRawType().getTypeName());

        for (Type argument : parameterized.getActualTypeArguments()) {
            System.out.println("Argument type: " + argument.getTypeName());
        }
    } else {
        System.out.println("Other bound form: " + bound.getTypeName());
    }
}
~~~

This is a helper method to place inside a Reflection analysis class; it does not need unsafe casts. When implementing a full analyzer, you may encounter nested `TypeVariable`, `WildcardType`, and `GenericArrayType` inside type arguments.

In particular, `Comparable<T>` contains the very type variable `T` being analyzed. An unbounded recursive generic printer will easily hit the reference cycle `T → Comparable<T> → T`. You can track visited type variables with a set, or limit recursion depth when displaying the type tree.

## 7. Class Declaration Differs from Method Declaration

Consider two variables both named `T` but having completely different scopes:

~~~java
class Container<T extends Number> {
    public T read(T input) {
        return input;
    }

    public <T extends CharSequence> T echo(T input) {
        return input;
    }
}
~~~

`T` in `read` is the type parameter of **class `Container`**, whereas `T` in `echo` is **declared separately by method `echo`**, shadowing the class's type parameter name inside the method scope. They have different bounds despite having the same name.

~~~java
TypeVariable<?> classT = Container.class.getTypeParameters()[0];
Method echo = Container.class.getMethod("echo", CharSequence.class);
TypeVariable<?> methodT = echo.getTypeParameters()[0];

System.out.println(classT.getName()); // T
System.out.println(methodT.getName()); // T

System.out.println(classT.getGenericDeclaration() == Container.class); // true
System.out.println(methodT.getGenericDeclaration().equals(echo));      // true
~~~

At the declaration level, the owner matters more than the simple name. If an analysis tool builds keys solely from the string `"T"`, it may mistakenly merge two unrelated type variables.

A generic constructor can also declare type parameters before the constructor name:

~~~java
class Converter {
    public <S extends CharSequence> Converter(S input) {
        System.out.println(input.length());
    }
}
~~~

Then `Converter.class.getConstructors()[0].getTypeParameters()` can reveal the constructor's type parameter `S`. In real-world libraries, use `getConstructor(CharSequence.class)` to select the exact signature instead of depending on the order of the `getConstructors()` array.

## 8. When `extends` Is Omitted, What Does `getBounds()` Return?

A type variable without an explicit upper bound still has an implicit upper bound of `Object`:

~~~java
class Unbounded<T> {}

TypeVariable<?> variable = Unbounded.class.getTypeParameters()[0];
Type[] bounds = variable.getBounds();

System.out.println(bounds.length);      // 1
System.out.println(bounds[0] == Object.class); // true
~~~

Therefore, do not write logic assuming "`bounds.length == 0` means unbounded," because that condition does not reflect the behavior of `TypeVariable.getBounds()`.

In practice, `T extends Object` and `T` share the same erasure `Object`; if interpreting an API in business terms, the presence of the default bound does not express a specific validation rule such as "value cannot be null." **Generic bounds do not replace null checks.**

## 9. Distinguishing `TypeVariable` from `WildcardType`

Two syntaxes can look similar yet play different roles:

~~~java
class Items<T extends Number> {
    java.util.List<? extends Number> values;
}
~~~

- `T extends Number` **declares a type variable** named `T`. `Items.class.getTypeParameters()[0]` is a `TypeVariable` and `getBounds()` contains `Number`.
- `? extends Number` **is a wildcard type argument** at the generic `List` usage site. Reading the `values` field's type via `getGenericType()` and then taking the argument from `ParameterizedType` yields a `WildcardType`. Wildcards have `getUpperBounds()` and `getLowerBounds()` APIs.

With `? super Integer`, that is a **wildcard lower bound**, not a lower bound of `TypeVariable`. In Java, declaring a type variable `T` uses upper bounds; there is no syntax `<T super Integer>`.

| Property | `TypeVariable` | `WildcardType` |
| --- | --- | --- |
| Has a declared name? | Yes, such as `T` | No, written `?` |
| Common location | `class Box<T>`, `<T> T identity(T)` | `List<? extends Number>` |
| Bounds API | `getBounds()` | `getUpperBounds()`, `getLowerBounds()` |
| Has `getGenericDeclaration()`? | Yes | No |
| Interchangeable? | No | No |

Distinguishing these two kinds helps Reflection tools avoid misinterpreting a class's type parameter as a wildcard in a field/method signature.

## 10. Reading Annotations on Type Bounds

Since Java 8, annotations can be placed at type-use positions (*type-use annotation*). With the declaration:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface VisibleBound {}

class Restricted<T extends @VisibleBound Number & Comparable<T>> {}
~~~

We can retrieve metadata of **each individual bound**:

~~~java
TypeVariable<?> t = Restricted.class.getTypeParameters()[0];
for (AnnotatedType annotatedBound : t.getAnnotatedBounds()) {
    System.out.println(annotatedBound.getType().getTypeName());
    System.out.println(annotatedBound.isAnnotationPresent(
            VisibleBound.class));
}
~~~

The `Number` bound is marked; the `Comparable<T>` bound is not marked. Placing an annotation on the **type parameter declaration**, such as `class Box<@SomeAnnotation T>`, is a different position: it is not equivalent to an annotation on `T extends @VisibleBound Number`.

Reflection supports reading metadata; it **does not automatically enforce value validation or non-nullness** merely because a type-use annotation is present. A code-analysis framework or validator must understand the specific meaning of that annotation and implement appropriate logic itself. If an annotation uses `RetentionPolicy.SOURCE` or `CLASS`, it is not exposed via standard runtime Reflection.

## 11. Type Erasure Limitation: Cannot Infer `T = Integer` from Every Object

Consider two objects:

~~~java
NumericStore<Integer> first = new NumericStore<>();
NumericStore<Double> second = new NumericStore<>();

System.out.println(first.getClass() == second.getClass()); // true
~~~

Both share the same runtime class: `NumericStore`. Calling `first.getClass().getTypeParameters()` still retrieves `T` declared on `NumericStore` with its bounds. It does **not** return `Integer.class` just because the local variable `first` was declared with the type argument `Integer`.

A subclass that **explicitly declares concrete type arguments in its inheritance clause** provides different metadata:

~~~java
class IntegerStore extends NumericStore<Integer> {}

Type parent = IntegerStore.class.getGenericSuperclass();
if (parent instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) parent;
    System.out.println(
            parameterized.getActualTypeArguments()[0].getTypeName());
    // java.lang.Integer
}
~~~

`IntegerStore`'s `getGenericSuperclass()` returns a `ParameterizedType` describing how the subclass **declared** its supertype. This is information from class structure, not an operation that "recovers" erased types from arbitrary `NumericStore<T>` objects.

If the subclass remains generic, such as `class Child<U extends Number & Comparable<U> & Serializable> extends NumericStore<U>`, the supertype's type argument may continue to be a `TypeVariable` (`U`) rather than a concrete `Class`. To resolve a complex inheritance chain, tools need to map type variables level by level; reading a single `getActualTypeArguments()` is not sufficient.

### Generic Arrays and Erased Parameter Types

For a method taking a `T[]` parameter, `Method.getGenericParameterTypes()` can return a `GenericArrayType`, whereas `Method.getParameterTypes()` gives the erased array type (e.g. `Number[]` if the first bound is `Number`). For the `T select(T, T)` method in the example, `getParameterTypes()` returns `Number`, while `getGenericParameterTypes()` returns the type variable `T`.

Do not treat `getTypeParameters()` as a way to find the runtime type of individual collection elements. Java does not store `List<String>` as a separate runtime class from `List<Integer>`. When an API needs to carry generic information through runtime, it must pass a `Type`/`TypeToken` object created by library convention, or a class/interface declaration with sufficient generic signatures for Reflection to read.

## 12. Common Mistakes When Working with Bound Lists

| Mistake | Why It Is Wrong | Appropriate Approach |
| --- | --- | --- |
| Casting `Type[]` to `Class<?>[]` | A bound can be a `ParameterizedType` | Iterate over each `Type` and check the form with `instanceof` |
| Reading `getBounds()[0]` and discarding the rest | Loses additional interfaces and generic constraints | Keep the full list; only use the first bound when erasure is actually needed |
| Treating `getBounds().length == 0` as unbounded | Omitting `extends` still has bound `Object` | Handle the implicit `Object` |
| Treating two type variables named `T` as the same | `T` can belong to two different declarations | Check `getGenericDeclaration()` |
| Treating `Comparable<T>` as `Comparable.class` at all levels | The `T` argument info is in `ParameterizedType` | Read `getRawType()` along with `getActualTypeArguments()` |
| Using uncontrolled recursion to print `T extends Comparable<T>` | Can loop back onto `T` itself | Track visited elements or limit depth |
| Expecting `new Box<String>()` to reveal `String` via `getClass()` | Type erasure does not store type arguments per instance | Use metadata from supertype declarations, pass `Type`, or use appropriate APIs |
| Confusing `? super Integer` with a `TypeVariable` having a lower bound | This is a wildcard, a different API | Use `WildcardType.getLowerBounds()` |
| Assuming type-use annotations automatically validate data | Metadata does not enforce rules | Use a validator/tool that reads and applies them |
| Relying on `getTypeName()` as a durable format | Display strings are not a standard schema | Use `Type` structures and dedicated serialization contracts |

Some bytecode transformed or generated by tools may have missing, invalid generic signatures, or reference non-existent types. When writing metadata-analysis tools for plugins or external libraries, handle Reflection errors related to missing types or malformed signatures intentionally (`TypeNotPresentException`, `MalformedParameterizedTypeException`, `GenericSignatureFormatError`). This is not an everyday scenario in business applications, yet can matter for tools analyzing multiple libraries.

## 13. Practical Applications and Design Boundaries

Generic reflection is often useful when building:

- **Documentation/schema generators:** Reading generic signatures to express parameterized types, e.g. `Comparable<T>`.
- **Plugin or adapter systems:** Checking type declarations of implementation classes and reporting configuration errors when contracts are not met.
- **Data-mapping libraries:** Retaining declared type metadata to analyze nested collections, parameterized types, and generic methods.
- **Code-checking frameworks:** Reading bounds and type-use annotations to produce reports or decide handling, if the framework defines corresponding rules.

When designing tools, you should:

1. Analyze `Type` using structural branches rather than blind casts.
2. Distinguish **declared** type parameters from type arguments **used** at a position in the class hierarchy.
3. Preserve bound order; pay attention to the first bound when explaining erased signatures.
4. Define metadata lifecycle, cache if analyzing repeatedly, and measure real performance.
5. Handle invalid signatures from unexpected bytecode, without masking configuration errors.
6. Do not use Reflection to bypass private/module member access merely to read generic constraints; standard `getTypeParameters()`/`getBounds()` APIs are sufficient for this lesson's goals.

## 14. Practice Exercises

Consider the declarations:

~~~java
import java.io.Serializable;
import java.util.List;

class TaskQueue<T extends Runnable & AutoCloseable> {
    public <R extends Number & Comparable<R>> R choose(R input) {
        return input;
    }

    public List<? super Integer> results() {
        return null;
    }
}
~~~

**Questions:**

1. How many elements does `TaskQueue.class.getTypeParameters()[0].getBounds()` return? What are the first and second types? What is the erasure of `T`?
2. `choose` has its own type variable with what name? What are its bounds? Is its declaration owner the class or the method?
3. If retrieving the generic return type of `results()`, is the type argument `? super Integer` a `TypeVariable` or a `WildcardType`?
4. If replacing `class TaskQueue<T extends Runnable & AutoCloseable>` with `class TaskQueue<T>`, does `getBounds()` of `T` become an empty array?
5. Is a reflection method that reads `getBounds()[0]` and casts every bound to `Class<?>` always safe? Why?

### Guided Answers

1. `T` has **two** bounds: `Runnable` and `AutoCloseable`, both interfaces; the erasure of `T` is `Runnable` because it comes first.
2. `choose` declares `R` with `Number` and `Comparable<R>`; its declaration owner is a `Method` object. `Number` is the first bound, and `Comparable<R>` is a `ParameterizedType`.
3. The return type is `ParameterizedType` `List<? super Integer>`; its argument is a `WildcardType` with lower bound `Integer`.
4. No. The bounds array of `T` will contain one element `Object`.
5. No. For `Comparable<R>`, the element is a `ParameterizedType`, so casting directly to `Class<?>` will cause a runtime error. You must classify `Type` before reading deeper.

## 15. Application Summary

`TypeVariable` describes a **declared type parameter** in a class, method, or constructor; `getBounds()` provides the **upper bounds** in order, including the implicit `Object` bound when `extends` is omitted. Understanding `getGenericDeclaration()`, the difference between `Class` and `ParameterizedType`, the role of the first bound in erasure, and the limits of generic metadata helps you read Reflection accurately in modern Java. When analyzing tools or building frameworks, rely on the `Type` structure, avoid inferring individual object types from `getTypeParameters()`, and handle nested generic cases explicitly.
