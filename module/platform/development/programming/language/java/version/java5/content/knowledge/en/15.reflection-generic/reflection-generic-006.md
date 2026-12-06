# ParameterizedType and Actual Type Arguments

## 1. Problem: Retrieving Generic Information That Class<?> Cannot Express

Generics were introduced in Java 5 and still play a foundational role in modern APIs such as collections, `Optional`, `CompletableFuture`, and data mapping libraries. When programming with reflection, the question is often not merely "what type is this field?" but also "does this `List` declare `String` or `Long` elements?".

Suppose we have a configuration class:

```java
import java.util.List;
import java.util.Map;

public class ReportDefinition {
    private List<String> tags;
    private Map<String, List<Integer>> scores;
}
```

Two ways of reading type information of the `tags` field return results with different levels of detail:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;

Field field = ReportDefinition.class.getDeclaredField("tags");

Class<?> erased = field.getType();
Type generic = field.getGenericType();

System.out.println(erased.getTypeName());
// java.util.List

System.out.println(generic.getTypeName());
// java.util.List<java.lang.String>
```

`getType()` returns a `Class<?>` object representing the type after generic information is erased; `getGenericType()` returns the `Type` interface that can retain the declared type information in the class file's generic signature.

For the field `List<String>`, the `Type` object typically implements the **`java.lang.reflect.ParameterizedType`** interface. Through it, we read the raw type `List` and the **actual type argument** `String`.

> **Lesson scope:** Focuses on `ParameterizedType`, `getActualTypeArguments()`, `getRawType()`, and `getOwnerType()`; how they combine with `Class`, `TypeVariable`, `WildcardType`, `GenericArrayType`, and applications in reading metadata. These are all standard mechanisms still valuable in modern Java. Examples favor Java 17+ syntax for readability; generic reflection appeared in Java 5.

## 2. What Is ParameterizedType?

`ParameterizedType` is an interface in the `java.lang.reflect` package representing a **use of a type whose type parameters are filled with arguments**, such as:

- `List<String>`: the declared type `List<E>` used with argument `String`.
- `Map<String, Integer>`: the type `Map<K, V>` with two arguments `String` and `Integer`.
- `Map<String, List<Integer>>`: the second argument is itself a parameterized type.
- `List<? extends Number>`: the argument is a wildcard with an upper bound.
- `List<T>`: the argument can be a type variable, if `T` is declared in an enclosing class or method.

Two terms must be distinguished:

| Term | Example | Meaning |
|---|---|---|
| Type parameter | `E` in `interface List<E>` | Variable declared in the type definition |
| Actual type argument | `String` in `List<String>` | Argument written at **a type usage site** |
| Raw type | `List` of `List<String>` | The underlying type being parameterized |
| Runtime element type | An element currently sitting in the list | Cannot be inferred solely from `ParameterizedType` |

"Actual" here means **the type argument appearing in the type description**. It **does not mean** the runtime `List` object must contain only elements of that type; reflection reads the type signature rather than validating collection contents.

### 2.1. Three Core Methods

```java
public interface ParameterizedType extends java.lang.reflect.Type {
    Type[] getActualTypeArguments();
    Type getRawType();
    Type getOwnerType();
}
```

This is a simplified representation of the main method signatures for learning purposes, not the complete JDK source definition.

- `getActualTypeArguments()`: returns `Type[]` in the order of the type arguments at the type usage site.
- `getRawType()`: returns the `Type` representing the parameterized type; in ordinary cases this is a `Class<?>` object, such as `List.class`.
- `getOwnerType()`: returns the enclosing type for a nested type, or `null` if there is no owner under this representation.

`getActualTypeArguments()` returns **`Type[]`**, not `Class<?>[]`, because an argument can be a wildcard, type variable, generic array, or a nested `ParameterizedType`.

## 3. First Example: Extracting String from List<String>

The following standalone example reads a field and branches safely:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

public class GenericFieldDemo {

    static class Document {
        List<String> labels;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = Document.class.getDeclaredField("labels");
        Type genericType = field.getGenericType();

        if (genericType instanceof ParameterizedType parameterized) {
            Type rawType = parameterized.getRawType();
            Type[] arguments = parameterized.getActualTypeArguments();

            System.out.println(rawType.getTypeName());
            // java.util.List

            System.out.println(arguments.length);
            // 1

            System.out.println(arguments[0].getTypeName());
            // java.lang.String

            System.out.println(arguments[0] == String.class);
            // true
        }
    }
}
```

Key points:

1. `Field.getGenericType()` is the API to retrieve generic metadata of a **field declaration**.
2. Check `instanceof ParameterizedType` before casting because not every field is parameterized.
3. `arguments[0]` here is `String.class`, a `Class<?>` object, because `String` itself has no generic arguments.
4. `getActualTypeArguments()` does not read any elements of a `List` object; we can inspect the field even when no instance of `Document` has been created yet.

The syntax `instanceof ... variable` is pattern matching in modern Java (standard since Java 16); if writing for Java 5, you can use `instanceof` followed by a traditional cast.

## 4. Actual Type Arguments Are Not Necessarily Class

A typical mistake when starting with generic reflection is casting all arguments from `getActualTypeArguments()` to `Class<?>`:

```java
// Nguy hiểm: chỉ đúng nếu phần tử thực sự được biểu diễn bởi Class.
// Class<?> elementClass =
//         (Class<?>) parameterized.getActualTypeArguments()[0];
```

For `List<String>`, this cast happens to succeed. For `List<List<String>>`, `List<? extends Number>`, or `List<T>`, it can cause a `ClassCastException`.

Common forms of the `Type` interface:

| Example Declared Type | Typical Reflection Object Type |
|---|---|
| `String`, `int`, or `String[]` | `Class<?>` |
| `List<String>` | `ParameterizedType` |
| `List<? extends Number>`: element `? extends Number` | `WildcardType` |
| `List<T>`: element `T` | `TypeVariable<?>` |
| `List<String>[]` | `GenericArrayType` for generic array type |
| `Map<String, List<Integer>>` | `ParameterizedType` containing another `ParameterizedType` |

Mind map:

```mermaid
flowchart TD
    A["Type"] --> B["Class<?>"]
    A --> C["ParameterizedType"]
    A --> D["TypeVariable<?>"]
    A --> E["WildcardType"]
    A --> F["GenericArrayType"]
    C --> G["getActualTypeArguments(): Type[]"]
    G --> A
```

These are the `Type` representation branches that usually need to be handled when traversing a generic signature. When building an analyzer yourself, follow the **tree structure** instead of assuming every node is a `Class<?>`.

## 5. Reading Nested Generics: Map<String, List<Integer>>

Self-contained example:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

public class NestedGenerics {
    Map<String, List<Integer>> results;

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = NestedGenerics.class.getDeclaredField("results");
        Type type = field.getGenericType();

        if (!(type instanceof ParameterizedType mapType)) {
            throw new IllegalStateException("Expected a parameterized Map");
        }

        System.out.println(mapType.getRawType().getTypeName());
        // java.util.Map

        Type[] mapArgs = mapType.getActualTypeArguments();

        System.out.println(mapArgs[0].getTypeName());
        // java.lang.String

        if (!(mapArgs[1] instanceof ParameterizedType listType)) {
            throw new IllegalStateException("Expected List<Integer>");
        }

        System.out.println(listType.getRawType().getTypeName());
        // java.util.List

        Type[] listArgs = listType.getActualTypeArguments();
        System.out.println(listArgs[0].getTypeName());
        // java.lang.Integer
    }
}
```

Observed structure:

```text
ParameterizedType: Map<String, List<Integer>>
├─ rawType: Map.class
├─ argument[0]: Class String.class
└─ argument[1]: ParameterizedType List<Integer>
   ├─ rawType: List.class
   └─ argument[0]: Class Integer.class
```

If you want to determine the type of the values in the `Map`, you must inspect `mapArgs[1]`: this is a `ParameterizedType` for `List<Integer>`, not a `Class<?>`. Only by descending into the argument `Integer` do you find `Integer.class`.

**Rule:** a method handling `Type` may need to recurse over type arguments, owner, and component types; the depth depends on the generic structure.

## 6. TypeVariable: Why Does List<T> Not Immediately Become List<String>?

Consider a generic class and a specialized subclass:

```java
import java.util.List;

class Box<T> {
    List<T> values;
}

class StringBox extends Box<String> {
}
```

Analyzing both sites:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Field declaredField = Box.class.getDeclaredField("values");
ParameterizedType fieldType =
        (ParameterizedType) declaredField.getGenericType();

Type argument = fieldType.getActualTypeArguments()[0];
System.out.println(argument.getTypeName());
// T

Type parent = StringBox.class.getGenericSuperclass();
System.out.println(parent.getTypeName());
// Box<java.lang.String>
```

At the **declaration** `Box<T>`, the argument of `List<T>` is still the type variable `T`. `Field.getGenericType()` only reflects `List<T>`; it **does not automatically replace** `T` with `String` because you are querying the field of `Box.class`.

At the **inheritance edge** `StringBox extends Box<String>`, `getGenericSuperclass()` carries the `String` information, in the form of a `ParameterizedType` with raw type `Box` and one argument `String.class`.

### 6.1. Reading TypeVariable and Bounds

```java
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

Type typeArgument = fieldType.getActualTypeArguments()[0];

if (typeArgument instanceof TypeVariable<?> variable) {
    System.out.println(variable.getName()); // T
    System.out.println(variable.getGenericDeclaration());
    // class Box (theo cấu trúc ở trên)

    for (Type bound : variable.getBounds()) {
        System.out.println(bound.getTypeName());
        // java.lang.Object nếu T không khai báo bound riêng
    }
}
```

If declared as `class Box<T extends Number>`, then `T` will have the bound `Number`. This is the **declared bound**, not the type argument value of any arbitrary instance.

### 6.2. Inferring T = String Requires Resolving Mappings by Context

A metadata reader wanting to resolve `List<T>` in the context of `StringBox` needs to combine two pieces of information:

- `Box.class.getTypeParameters()[0]` gives the type variable `T`.
- `StringBox.class.getGenericSuperclass()` gives the argument `String` at the `Box<String>` edge.

From there, build the mapping `T → String`, and substitute `T` inside `List<T>` to obtain the type description `List<String>` in the subclass context.

With long inheritance chains, multiple interfaces, owner types, or complex bounds, the algorithm must propagate and compose type mappings across each edge. `ParameterizedType` **only provides the reflection raw materials**; there is no single standard method that automatically resolves all generics in every context.

## 7. WildcardType: Type Arguments Are ? extends and ? super

Not every generic specifies a concrete class:

```java
import java.util.List;

class BoundsHolder {
    List<? extends Number> numbers;
    List<? super Integer> consumers;
    List<?> anything;
}
```

Inspecting the `numbers` field:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;

Field field = BoundsHolder.class.getDeclaredField("numbers");
ParameterizedType list =
        (ParameterizedType) field.getGenericType();

Type argument = list.getActualTypeArguments()[0];

if (argument instanceof WildcardType wildcard) {
    System.out.println(wildcard.getUpperBounds()[0].getTypeName());
    // java.lang.Number
    System.out.println(wildcard.getLowerBounds().length);
    // 0
}
```

With `List<? super Integer>`, `getLowerBounds()` contains `Integer.class` and `getUpperBounds()` normally contains `Object.class`. With `List<?>`, the upper bound is `Object.class` and there is no explicit lower bound.

**Do not force a wildcard into a concrete Class.** `? extends Number` does not assert that the list is `List<Number>`; it describes a constraint on the element type. Reflection only reveals the declared generic constraint.

## 8. GenericArrayType: When a Signature Has a Generic Array

`String[]` can be represented by `Class<?>`, whereas an array whose component type is a generic parameterized type or type variable requires `GenericArrayType`.

```java
import java.util.List;

class ArrayHolder<T> {
    List<String>[] buckets;
    T[] items;
    String[] labels;
}
```

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

Field buckets = ArrayHolder.class.getDeclaredField("buckets");
Type bucketsType = buckets.getGenericType();

if (bucketsType instanceof GenericArrayType genericArray) {
    Type component = genericArray.getGenericComponentType();
    System.out.println(component.getTypeName());
    // java.util.List<java.lang.String>
}

Field items = ArrayHolder.class.getDeclaredField("items");
System.out.println(items.getGenericType().getTypeName());
// T[]

Field labels = ArrayHolder.class.getDeclaredField("labels");
System.out.println(labels.getGenericType() instanceof Class<?>);
// true
```

You cannot directly create a generic array with the syntax `new List<String>[10]` in Java, yet a **field declaration** of type `List<String>[]` is valid. Being able to describe the type in reflection does not mean every array-creation syntax is allowed.

If you need to traverse multiple dimensions, successively inspect `GenericArrayType.getGenericComponentType()` or `Class.getComponentType()` for reifiable arrays.

## 9. getRawType: What Information Is Removed from the Raw Type Part?

With `Map<String, List<Integer>>`:

```java
ParameterizedType type =
        (ParameterizedType) NestedGenerics.class
                .getDeclaredField("results")
                .getGenericType();

Type raw = type.getRawType();
Type[] arguments = type.getActualTypeArguments();

System.out.println(raw == Map.class); // true
System.out.println(arguments.length); // 2
```

`raw` represents `Map` **being parameterized**; the arguments `String` and `List<Integer>` are in `arguments`. In common Java type declarations, the raw type is usually `Class<?>`:

```java
if (raw instanceof Class<?> rawClass) {
    System.out.println(rawClass.getName()); // java.util.Map
}
```

The `getRawType()` signature has return type `Type`, so when writing general-purpose utilities you should still check the actual representation before using `Class<?>`-specific APIs.

**Do not confuse "raw type" in reflection with encouraging the use of raw generics in new code.** Code like `List list` drops compiler generic checking and can cause unchecked warnings. Reflection needs a reference to the raw type to represent signature structure; ordinary application code should continue declaring `List<String>` or appropriate generics.

## 10. getOwnerType: Generics of the Enclosing Class

`getOwnerType()` matters when handling a member type nested inside another type. Example:

```java
class Outer<T> {
    class Inner<U> {
    }

    class NonGenericInner {
    }
}

class NestedTypes {
    Outer<String>.Inner<Integer> nested;
    Outer<String>.NonGenericInner simpleNested;
}
```

Reading metadata:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;

Field field = NestedTypes.class.getDeclaredField("nested");
ParameterizedType nestedType =
        (ParameterizedType) field.getGenericType();

System.out.println(nestedType.getRawType().getTypeName());
// Outer$Inner

System.out.println(nestedType.getActualTypeArguments()[0].getTypeName());
// java.lang.Integer

System.out.println(nestedType.getOwnerType().getTypeName());
// Outer<java.lang.String>
```

`nestedType.getActualTypeArguments()` contains the arguments of `Inner<U>`. Meanwhile, `getOwnerType()` contains information about `Outer<String>`. If you only read the argument array of `Inner`, you **miss the type argument of the enclosing class**.

A subtle case: `Outer<String>.NonGenericInner` declares no type parameters of its own, yet the owner part is still generic. In this representation case, the `ParameterizedType` of the inner type can have `getActualTypeArguments().length == 0`; the `String` information resides in `getOwnerType()`.

Do not infer that "empty `getActualTypeArguments()` means the entire structure has no generics." Also inspect the owner if you process nested types.

## 11. Reading ParameterizedType from Fields, Methods, and Inheritance Hierarchies

`ParameterizedType` does not only appear on fields. Many reflection APIs return `Type` or `Type[]` to preserve generic signatures:

| Location to Read | API Preserving Generics | API Returning Erased Type |
|---|---|---|
| Field | `Field.getGenericType()` | `Field.getType()` |
| Method return type | `Method.getGenericReturnType()` | `Method.getReturnType()` |
| Method parameters | `Method.getGenericParameterTypes()` | `Method.getParameterTypes()` |
| Constructor parameters | `Constructor.getGenericParameterTypes()` | `Constructor.getParameterTypes()` |
| Direct superclass | `Class.getGenericSuperclass()` | `Class.getSuperclass()` |
| Direct interfaces | `Class.getGenericInterfaces()` | `Class.getInterfaces()` |
| Declared type parameters | `Class.getTypeParameters()` | No equivalent using only Class |

Example on a method:

```java
import java.util.List;
import java.util.Map;

class ReportApi {
    public Map<String, List<Long>> load(List<Integer> ids) {
        throw new UnsupportedOperationException();
    }
}
```

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;

Method method = ReportApi.class.getDeclaredMethod("load", List.class);

Type returnType = method.getGenericReturnType();
Type[] parameterTypes = method.getGenericParameterTypes();

System.out.println(returnType.getTypeName());
// java.util.Map<java.lang.String, java.util.List<java.lang.Long>>

System.out.println(parameterTypes[0].getTypeName());
// java.util.List<java.lang.Integer>
```

Notice `getDeclaredMethod("load", List.class)` still looks up by the **`Class<?>` of the parameter after erasure**; once you have the `Method`, `getGenericParameterTypes()` returns the generic structure.

Example with an interface:

```java
interface Store<T> {
    void save(T value);
}

class UserStore implements Store<String> {
    public void save(String value) {
    }
}
```

```java
Type[] interfaces = UserStore.class.getGenericInterfaces();
System.out.println(interfaces[0].getTypeName());
// Store<java.lang.String>
```

`UserStore.class.getInterfaces()[0]` only gives `Store.class`. `getGenericInterfaces()[0]` can be a `ParameterizedType` with argument `String.class`.

## 12. Type Erasure: Limitations That Reflection Cannot Overcome

One of the most important limitations is **generic type erasure**: standard Java does not store the generic arguments of each collection instance so that you can ask for them at any time.

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
List<Integer> counts = new ArrayList<>();

System.out.println(names.getClass() == counts.getClass());
// true

System.out.println(names.getClass().getTypeParameters()[0].getName());
// E — tên tham số kiểu trong khai báo ArrayList<E>
```

`names.getClass()` and `counts.getClass()` both yield `ArrayList.class`, **not** `ArrayList<String>` or `ArrayList<Integer>`. `getTypeParameters()` only gives the type variable `E` declared in `ArrayList<E>`, not what type was supplied where the object was originally instantiated.

Why did the earlier field example see `List<String>`? Because `List<String>` resides **in the compiled field signature**, not because the JVM can recover the type parameter from the contents of the `List` object itself.

| Observed Input | What Can Be Known? |
|---|---|
| `new ArrayList<String>().getClass()` | Knows the object is an `ArrayList` |
| `Field` declaring `List<String> tags` | Knows the field declares `List<String>` |
| `Method` declaring return `Map<String, Long>` | Knows the return signature `Map<String, Long>` |
| `class StringBox extends Box<String>` | Knows the superclass relationship `Box<String>` |
| A list received as `Object` without accompanying information | Cannot automatically recover erased generic arguments |

**Do not use `getActualTypeArguments()` to validate data currently inside a collection.** Actual elements can still be wrong when data is inserted via raw types, reflection, or unchecked code. JSON mapping libraries need proper validation and error reporting if source data is untrusted.

## 13. Type Token: Retaining a Generic Signature Through a Subclass

In APIs such as serializers or HTTP clients, you sometimes need to pass a `Type` describing `List<SomeDto>` to a processing function. A technique still used in modern Java is creating an **anonymous subclass** of a class with a type parameter to preserve the generic signature on the inheritance edge.

Simple utility class:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

public abstract class TypeRef<T> {
    private final Type type;

    protected TypeRef() {
        Type parent = getClass().getGenericSuperclass();

        if (!(parent instanceof ParameterizedType parameterized)) {
            throw new IllegalStateException(
                    "Create a direct subclass of TypeRef<T> "
                    + "with a concrete type argument");
        }

        Type[] arguments = parameterized.getActualTypeArguments();
        if (arguments.length != 1) {
            throw new IllegalStateException("Expected one type argument");
        }

        type = arguments[0];
    }

    public final Type type() {
        return type;
    }
}
```

How to use:

```java
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

Type first = new TypeRef<List<String>>() {}.type();
Type second =
        new TypeRef<Map<String, List<Integer>>>() {}.type();

System.out.println(first.getTypeName());
// java.util.List<java.lang.String>

System.out.println(second.getTypeName());
// java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>
```

The key point: the anonymous subclass retains the `TypeRef<List<String>>` information in its **generic superclass**, so `TypeRef`'s constructor can read `getGenericSuperclass()`.

Limitations of the illustrative pattern:

- It relies on a **direct subclass** and type arguments present in the signature. If there are multiple inheritance levels or unresolved type variables, additional resolution logic is needed.
- It does **not** make `List<String>` have runtime reified generics or automatically check elements of a collection.
- Libraries already provide equivalent types such as *type reference/type token*; prefer using the library's tested API when integrating, rather than copying a utility that lacks edge-case handling.

## 14. A Safe Type-Traversal Function by Branch

When a tool needs to display or analyze metadata generally, it should handle all variants of `Type`. The following example uses standard Java APIs and Java 17+ syntax.

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;

public final class TypePrinter {
    private TypePrinter() {
    }

    public static void print(Type type, int depth) {
        String pad = "  ".repeat(depth);

        if (type instanceof ParameterizedType p) {
            System.out.println(pad + "parameterized: " + p.getTypeName());
            System.out.println(pad + "raw: " + p.getRawType().getTypeName());

            if (p.getOwnerType() != null) {
                System.out.println(pad + "owner:");
                print(p.getOwnerType(), depth + 1);
            }

            for (Type argument : p.getActualTypeArguments()) {
                System.out.println(pad + "argument:");
                print(argument, depth + 1);
            }
        } else if (type instanceof WildcardType w) {
            System.out.println(pad + "wildcard: " + w.getTypeName());

            for (Type upper : w.getUpperBounds()) {
                System.out.println(pad + "upper bound:");
                print(upper, depth + 1);
            }

            for (Type lower : w.getLowerBounds()) {
                System.out.println(pad + "lower bound:");
                print(lower, depth + 1);
            }
        } else if (type instanceof TypeVariable<?> v) {
            System.out.println(pad + "variable: " + v.getName());
            for (Type bound : v.getBounds()) {
                System.out.println(pad + "bound:");
                print(bound, depth + 1);
            }
        } else if (type instanceof GenericArrayType a) {
            System.out.println(pad + "generic array:");
            print(a.getGenericComponentType(), depth + 1);
        } else if (type instanceof Class<?> c) {
            System.out.println(pad + "class: " + c.getTypeName());
            if (c.isArray()) {
                System.out.println(pad + "array component:");
                print(c.getComponentType(), depth + 1);
            }
        } else {
            System.out.println(pad + "other Type: " + type.getTypeName());
        }
    }
}
```

Using it with a field:

```java
Type type = NestedGenerics.class
        .getDeclaredField("results")
        .getGenericType();

TypePrinter.print(type, 0);
```

This function shows the structure of the type, but **does not replace** business checks such as depth limits, detecting unresolved type variables, DTO mapping rules, or handling malformed signatures. In environments reading metadata supplied by untrusted plugins, limiting parsing cost is also an operational requirement.

## 15. Common Errors and Error Handling

| Issue | Cause | How to Handle |
|---|---|---|
| `ClassCastException` when casting `Type` to `Class<?>` | Argument is `ParameterizedType`, `WildcardType`, or `TypeVariable` | Check `instanceof` for each branch |
| `ClassCastException` when casting `Field.getGenericType()` to `ParameterizedType` | Field declares a regular type like `String` or raw `List` | Check return type before casting |
| Only seeing `List` instead of `List<String>` | Using `Field.getType()` instead of `Field.getGenericType()` | Use `getGeneric...` APIs |
| Only seeing `T`, not seeing `String` in subclass | Reading a field of the declaring class `Box<T>` without resolving type variables through the subclass | Inspect `getGenericSuperclass()` and build type-variable mappings |
| Losing `String` in `Outer<String>.Inner<Integer>` | Only reading `getActualTypeArguments()` of `Inner` | Also check `getOwnerType()` |
| No element type from `list.getClass()` | Type erasure | Obtain metadata from field/method/subclass or pass `Type` explicitly |
| Error when reading generic metadata | Class file, generic signature, or dependency is no longer compatible | Verify binaries and signatures; handle reflection errors appropriately |

Reflection APIs reading generic signatures can throw errors such as:

- `TypeNotPresentException`: generic signature references a type that is no longer available.
- `MalformedParameterizedTypeException`: unable to create an object representing an invalid parameterized type.
- `GenericSignatureFormatError`: generic signature information in the class file is malformed.

These are situations to consider when a system loads bytecode from multiple library versions, uses plugins, or has class-file generation steps. Do not catch all `Error`s broadly and proceed as though metadata were valid.

### 15.1. Two Other Technical Pitfalls

**Comparing Type objects:** When comparing two type descriptions, generally use `equals()` and the contracts of the `Type` interfaces, rather than assuming two reflection calls always return **the exact same instance**:

```java
Type left = NestedGenerics.class
        .getDeclaredField("results").getGenericType();

Type right = NestedGenerics.class
        .getDeclaredField("results").getGenericType();

System.out.println(left.equals(right)); // true
```

**Do not "cast away" generic information:** Forms like `(Class<?>) parameterized.getRawType()` only retain the raw type such as `List.class`. If you need to build a serializer or validator for `List<String>`, carry along the **entire `Type`** and analyze the arguments; do not keep only `Class<?>` and expect to recover `String` later.

## 16. When Should ParameterizedType Be Used in Real Applications?

`ParameterizedType` is useful when an application needs to understand **declared generic signatures**:

- **Serializers/deserializers:** determining target types such as `List<OrderDto>` or `Map<String, OrderDto>`.
- **Dependency injection:** distinguishing injection points `Repository<User>` and `Repository<Order>` when a framework supports generic type keys.
- **HTTP/client libraries:** retaining response type `List<ItemDto>` for proper mapping.
- **Validation/schema tooling:** reading generic declarations on fields or methods to construct expected data structures.
- **Plugin discovery:** reading generic interfaces provided by an implementation and verifying argument types.

Conversely, when you just need to work with a `List<T>` in ordinary application code, generics at **compile time** are already safe enough without reflection. Reflection adds complexity and can break when binaries change; use it when runtime metadata is genuinely needed.

In applications using frameworks, prefer type-reading utilities provided by the framework if they already have complete rules for type variables, owners, and multi-level relationships; `java.lang.reflect` is the shared foundation for understanding and diagnosing those tools.

## 17. Hands-On Exercise with Guided Answers

**Scenario:** You are building a utility to read type declarations for report data.

```java
import java.util.List;
import java.util.Map;

class DataSchema<T extends Number> {
    List<String> names;
    Map<String, List<T>> metrics;
    List<? extends Number> values;
    List<String>[] groups;
}

class IntegerSchema extends DataSchema<Integer> {
}
```

Perform the following steps:

1. Read `DataSchema.class.getDeclaredField("names").getGenericType()`. Check whether it is a `ParameterizedType`, print `getRawType()` and the first element of `getActualTypeArguments()`.
2. Read the `metrics` field and traverse two levels to identify `Map`, `String`, `List`, and the argument `T`. Why do you not see `Integer` at this step yet?
3. Read `IntegerSchema.class.getGenericSuperclass()`, retrieve the first type argument, and explain the mapping `T → Integer`. State why `Field.getGenericType()` does not automatically turn `List<T>` into `List<Integer>`.
4. Read `values`, identify the element as `WildcardType`, and find the upper/lower bounds.
5. Read `groups`, find the `GenericArrayType` and its component type.
6. Add `Map<String, List<Integer>> table;`. Print the `Type` tree with `TypePrinter.print(...)` and verify you do not blindly cast every argument to `Class<?>`.
7. Use `new TypeRef<List<String>>() {}.type()` and compare it with `new java.util.ArrayList<String>().getClass()`. Explain why one preserves `List<String>` while the other only sees `ArrayList`.

**Expected results:**

| Expression | `Type` Kind / Core Value |
|---|---|
| Field `names` | `ParameterizedType` = `List<String>` |
| Argument of `names` | `Class<?>` = `String.class` |
| Second argument of `metrics` | `ParameterizedType` = `List<T>` |
| Argument of `List<T>` | `TypeVariable<?>` = `T` |
| Generic superclass of `IntegerSchema` | `ParameterizedType` = `DataSchema<Integer>` |
| Argument of field `values` | `WildcardType` with upper bound `Number` |
| Field `groups` | `GenericArrayType` with component `List<String>` |

Self-check criteria: use `getGeneric...` properly, check `instanceof` before casting, access arguments in order, do not confuse `type parameter` with `actual type argument`, and be able to explain the limitations of type erasure.

## 18. Core Takeaways

- `ParameterizedType` represents **a usage site of a generic type with arguments**, such as `Map<String, List<Integer>>`.
- `getActualTypeArguments()` returns **`Type[]`**, which can contain `Class`, `ParameterizedType`, `TypeVariable`, `WildcardType`, or `GenericArrayType`.
- `getRawType()` gives the raw type; `getOwnerType()` retains enclosing-class information when representing nested types.
- To inspect generics of fields, methods, superclasses, and interfaces, use the `getGeneric...` API group instead of using only APIs that return `Class<?>`.
- A `Field` declaring `List<T>` still contains `T` even when there is a subclass `Box<String>`; you must resolve type-variable mappings by context yourself.
- **Type erasure** means `list.getClass()` usually does not reveal `List<String>` or `List<Integer>` of a running object.
- When needing to retain generic descriptions at runtime, pass `Type` explicitly or use an appropriate type token. Do not equate having metadata with automatically validating data.

### Standard References

- [Java API — ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html)
- [Java API — Type](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html)
- [Java API — TypeVariable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html)
- [Java API — WildcardType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html)
- [Java API — GenericArrayType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html)
- [Java Language Specification — section 4.5, Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5)
- [Java Language Specification — section 4.6, Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6)
