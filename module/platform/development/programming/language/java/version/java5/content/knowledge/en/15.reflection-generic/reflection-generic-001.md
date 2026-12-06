# Class<T> and the Relationship Between Class and Instances

## 1. What Does `Class<T>` Represent?

In Java, a **regular object** stores state and has the behaviors of a data type. Meanwhile, a `java.lang.Class` object represents **runtime type information** (runtime class metadata): the type name, inheritance relationships, declared members, and other reflection capabilities.

Since Java 5, `Class` became a **generic** class in the form `Class<T>`. The type parameter `T` helps the compiler express which type this `Class` object represents; as a result, the reflection API can be more type-safe.

```java
Class<String> stringType = String.class;
Class<Integer> integerType = Integer.class;

System.out.println(stringType.getName());   // java.lang.String
System.out.println(integerType.getName());  // java.lang.Integer
```

In this code snippet:

- `String.class` produces a **class literal** referencing the `Class` object that represents `String`.
- `Class<String>` is the variable type holding the class token of `String`; **it is not a `String` object**.
- `"Hello"` is a **String object**; `String.class` is the **object describing the String type**.
- The same type loaded by the same class loader has one corresponding `Class` object; every instance of that type can reference this same type metadata.

For example:

```java
String message = "Hello";

System.out.println(message.length());           // 5: hành vi của String
System.out.println(message.getClass() == String.class); // true: kiểu runtime
System.out.println(String.class.getSimpleName());       // String
```

**Remember:** `Class<T>` answers the question **"which type?"**, whereas a variable `T` or an instance of `T` answers **"which object?"**. The two concepts are related but not interchangeable.

This mechanism remains useful in modern Java when writing APIs that accept a class token, checking types, creating objects via constructor reflection, reading annotations, or building a type-keyed component registry.

## 2. Obtaining a `Class` Object in Three Main Ways

### 2.1. `SomeType.class` — Type Known from Source Code

When the type name is already known at compile time, the clearest way is to use a class literal:

```java
Class<String> stringType = String.class;
Class<Runnable> interfaceType = Runnable.class;
Class<Thread.State> enumType = Thread.State.class;
Class<String[]> arrayType = String[].class;
```

`Class` represents not only regular classes, but also interfaces, enums, arrays, primitive types, and `void`.

```java
Class<?> primitiveType = int.class;
Class<?> noReturnType = void.class;
Class<String[]> arrayType = String[].class;

System.out.println(primitiveType.isPrimitive()); // true
System.out.println(arrayType.isArray());         // true
System.out.println(arrayType.getComponentType() == String.class); // true
```

In the case of a class literal, **no instance is needed**. This is a natural way to pass a data type into a method without having to create a sample object.

### 2.2. `object.getClass()` — Getting the Actual Type of an Instance

Every Java object inherits the `getClass()` method from `Object`. The result is the class token of the **actual runtime type**.

```java
class Animal {
}

class Dog extends Animal {
}

Animal pet = new Dog();
Class<? extends Animal> actualType = pet.getClass();

System.out.println(actualType.getSimpleName()); // Dog
System.out.println(actualType == Dog.class);    // true
```

Although the variable `pet` has the **declared type** `Animal`, the instance it holds is of type `Dog`. Therefore, `pet.getClass()` returns the `Class` object of `Dog`.

Key distinctions:

| Expression | What It Represents |
| --- | --- |
| `Animal.class` | Class token of type `Animal`, known at compile time |
| `Dog.class` | Class token of type `Dog` |
| `pet.getClass()` | Class token of the **actual object** currently held in `pet` |
| `pet instanceof Animal` | Whether the object is compatible with type `Animal` |

`getClass()` requires a non-`null` object reference; calling `nullReference.getClass()` throws `NullPointerException`. A class literal such as `Animal.class` does not have that problem.

### 2.3. `Class.forName(...)` — Finding a Type by Name at Runtime

When the type name is only known at runtime, `Class.forName` can locate and load the type by the provided binary name:

```java
public class LoadClassDemo {
    public static void main(String[] args) throws ClassNotFoundException {
        Class<?> resolved = Class.forName("java.lang.String");

        System.out.println(resolved == String.class); // true
        System.out.println(resolved.getName());       // java.lang.String
    }
}
```

`Class.forName(String)` returns `Class<?>` because the compiler cannot know in advance which type the string will represent. This method can throw `ClassNotFoundException`; the single-argument overload also requests initialization of the corresponding class if needed.

When designing applications, prefer `MyType.class` if the type is already known at compile time. Dynamic class loading is appropriate when implementing an intentional mechanism such as integrations, plugin configuration, or controlled type-name mapping.

## 3. `Class<T>` as a Type-Checked Type Token

A **type token** is a value passed into a program to tell an API which type it is operating on. With `Class<T>`, Java checks the relationship between the class token and the type `T` right at compile time.

```java
Class<String> textType = String.class;
Class<Number> numberType = Number.class;

// Không biên dịch: Integer.class có kiểu Class<Integer>
// Class<Number> invalid = Integer.class;
```

Java generics are **invariant**: even though `Integer` is a subclass of `Number`, `Class<Integer>` is not a `Class<Number>`. If you want to allow class tokens of subclasses, use a bounded wildcard:

```java
Class<? extends Number> numericType = Integer.class;
numericType = Double.class;
```

That is a useful distinction when designing APIs:

- `Class<Number>`: class token **for the exact type `Number`**.
- `Class<? extends Number>`: class token of `Number` **or a subtype**.
- `Class<?>`: class token of **any type**, when the parameter `T` is unknown or does not matter.

For example:

```java
Class<?> unknown = String.class;
unknown = int.class;
unknown = java.util.Map.class;

System.out.println(unknown.getName()); // java.util.Map
```

`Class<?>` is still a checked type and is better than the raw type `Class` because it clearly expresses that the type parameter is unknown. For reflection without knowing the class name in advance, `Class<?>` is usually the appropriate starting point.

## 4. Relationship Between Declared Type, Runtime Type, and the `Class` Object

Consider two objects of the same runtime type held through variables with different declared types:

```java
class Vehicle {
}

class Car extends Vehicle {
}

Vehicle first = new Car();
Car second = new Car();

System.out.println(first.getClass() == second.getClass()); // true
System.out.println(first.getClass() == Car.class);         // true
System.out.println(first.getClass() == Vehicle.class);     // false
```

Both `getClass()` calls return the same metadata object for the type `Car` within the same class-loading context. `==` is the natural comparison for class tokens when you need to check for the **exact same runtime type**.

However, there are two different goals:

1. **Exact same type:** `value.getClass() == Expected.class`.
2. **Belonging to the type or a subtype:** `value instanceof Expected` or `Expected.class.isInstance(value)`.

If a `Car` must be accepted where a `Vehicle` is required, comparing class tokens with `==` is too strict because `Car.class != Vehicle.class`.

One detail of the class loading system: **a runtime type's identity includes the class loader that defined the type**. Two types with the same binary name defined by different class loaders may not be the same `Class` object and do not share the same type identity. This is why plugin systems can encounter `ClassCastException` even when the class names look identical in logs.

## 5. Methods for Checking Type Relationships

`Class<T>` provides many APIs usable directly on type metadata.

| API | Question Answered | Example |
| --- | --- | --- |
| `type.isInstance(value)` | Is a non-`null` object compatible with this type? | `Number.class.isInstance(12)` |
| `type.cast(value)` | Cast the object according to the class token, checked at runtime | `String.class.cast("abc")` |
| `parent.isAssignableFrom(child)` | Can a value of type `child` be assigned to a variable of type `parent`? | `Number.class.isAssignableFrom(Integer.class)` |
| `type.asSubclass(parent)` | Is this class token a subclass/descendant of `parent`, and return a type-bounded token? | `Integer.class.asSubclass(Number.class)` |
| `type.getSuperclass()` | The direct superclass of the type | `Integer.class.getSuperclass()` |
| `type.getInterfaces()` | The interfaces declared directly matching the type | `Class<?>[]` array |

### `isInstance` Checks an Object

```java
Object value = Integer.valueOf(42);

System.out.println(Number.class.isInstance(value));  // true
System.out.println(Integer.class.isInstance(value)); // true
System.out.println(String.class.isInstance(value));  // false
System.out.println(Number.class.isInstance(null));   // false
```

When the class token is known right in code, `instanceof` is usually shorter and clearer. `isInstance` is especially useful when **the class token is a parameter**:

```java
static boolean matches(Object value, Class<?> type) {
    return type.isInstance(value);
}
```

### `isAssignableFrom` Checks Two Types

```java
System.out.println(Number.class.isAssignableFrom(Integer.class)); // true
System.out.println(Integer.class.isAssignableFrom(Number.class)); // false
System.out.println(Object.class.isAssignableFrom(String.class));  // true
```

Read it from left to right as the question: **"Can a variable of the left-hand type receive a value of the right-hand type?"** Argument order is very important.

### `asSubclass` Constrains a Class Token to a Supertype

```java
Class<?> candidate = Integer.class;
Class<? extends Number> accepted = candidate.asSubclass(Number.class);

System.out.println(accepted.getSimpleName()); // Integer

// candidate = String.class;
// candidate.asSubclass(Number.class); // ClassCastException
```

`asSubclass` checks the inheritance/implementation relationship at runtime and then returns a class token with a narrower generic type. This is a useful tool when loading a type dynamically and needing to ensure that it belongs to a specified interface or base class.

## 6. `Class<T>.cast`: Token-Checked Casting

When the target type is only known inside a `Class<T>` variable, we cannot generally write `(T) value` and still get a runtime check against the type parameter `T` itself, because `T`'s generic information is erased. `Class.cast` uses the class token to perform the corresponding check.

```java
import java.util.Objects;

public class CheckedCastDemo {
    static <T> T checkedCast(Object value, Class<T> expectedType) {
        Objects.requireNonNull(expectedType, "expectedType");
        return expectedType.cast(value);
    }

    public static void main(String[] args) {
        Object text = "Java";

        String name = checkedCast(text, String.class);
        System.out.println(name.toUpperCase()); // JAVA

        // checkedCast(text, Integer.class);
        // Ném ClassCastException: String không phải Integer
    }
}
```

With an exact `Class<T>`, the method returns `T` so the caller gets the proper type without an unchecked cast. Special cases:

- `String.class.cast(null)` **returns `null`**; `Class.cast` does not imply that the value must be non-`null`.
- `Integer.class.cast("12")` **throws `ClassCastException`**; it does not automatically parse the string `"12"` into the number `12`.
- `Class.cast` still checks against the **runtime type representable by a class token**; it does not recover erased generic arguments such as `List<String>`.

To require a non-`null` input, combine `Objects.requireNonNull(value, ...)` with `expectedType.cast(value)`. Those are two distinct conditions: **having data** and **having the right type**.

## 7. Passing `Class<T>` into a Generic API: Creating Properly Typed Objects

`Class<T>` frequently appears in APIs that need to create, retrieve, or check instances based on a type supplied by the caller. Example of creating an object using **constructor reflection** (no need to import `ReflectiveOperationException` because this exception type belongs to `java.lang`):

```java
public class FactoryDemo {
    public static final class Job {
        public Job() {
        }

        public String title() {
            return "job-ready";
        }
    }

    public static <T> T create(Class<T> type)
            throws ReflectiveOperationException {
        return type.getDeclaredConstructor().newInstance();
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Job job = create(Job.class);
        System.out.println(job.title()); // job-ready
    }
}
```

In `create`:

1. `Class<T> type` binds the return type to `T`.
2. `getDeclaredConstructor()` finds the no-argument constructor declared directly on that type.
3. `newInstance()` on the `Constructor<T>` object creates an instance and returns `T` if successful.

**Practical conditions:** the type to instantiate must be an instantiable type, have a suitable constructor, and allow access in the calling context. Interfaces, abstract classes, types without a no-argument constructor, or inaccessible constructors can cause the operation to fail. The constructor itself may throw an error, and reflection will report the corresponding exception.

Prefer `type.getDeclaredConstructor().newInstance()` over `Class.newInstance()`, which has been marked deprecated in modern Java releases. When the goal is only to invoke a constructor known at compile time, `new Job()` or an explicit factory is usually simpler than reflection.

## 8. Application Example: A Value Store Keyed by `Class<T>`

A useful pattern is using a class token as a key to store values of different types while still retrieving them through a properly typed generic API. This is a **typed heterogeneous container**.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class TypedStoreDemo {
    static final class TypedStore {
        private final Map<Class<?>, Object> values = new HashMap<>();

        public <T> void put(Class<T> type, T value) {
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(value, "value");
            values.put(type, type.cast(value));
        }

        public <T> T get(Class<T> type) {
            Objects.requireNonNull(type, "type");
            if (!values.containsKey(type)) {
                throw new IllegalArgumentException(
                        "Chưa có giá trị cho kiểu: " + type.getName()
                );
            }
            return type.cast(values.get(type));
        }
    }

    public static void main(String[] args) {
        TypedStore store = new TypedStore();
        store.put(String.class, "Hà Nội");
        store.put(Integer.class, 2026);

        String city = store.get(String.class);
        Integer year = store.get(Integer.class);

        System.out.println(city.toUpperCase());
        System.out.println(year + 1); // 2027

        // store.put(Integer.class, "wrong");
        // Lỗi kiểu khi biên dịch: Integer.class không đi cùng String
    }
}
```

Here:

- `Map<Class<?>, Object>` holds values of different types, because the map itself does not have a single type `T`.
- The `Class<T>` parameter links the **type key** and the **value type** in each `put`/`get` call.
- `type.cast(...)` is a runtime check step to avoid an unchecked cast.
- The example rejects `null` values and throws an error when a key is not registered yet; that is a **rule of the store**, not a mandatory rule of `Class<T>`.
- The store only supports **one value per class token**, and does not automatically resolve lookups along inheritance relationships. Looking up with `Number.class` will not automatically retrieve data stored under `Integer.class`.

In real systems, this pattern can be used for a small context, a dependency registry, or configuration parameters distinguished by type. If you need to store `List<String>` and `List<Integer>` as two separate keys, a plain class token is not enough, as shown in the next section.

## 9. Important Limitation: Type Erasure and `Class<T>`

Java generics use **type erasure**: most generic type arguments are not preserved as part of an object's runtime type identity.

For example:

```java
import java.util.ArrayList;
import java.util.List;

public class ErasureDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        List<Integer> scores = new ArrayList<>();

        System.out.println(names.getClass() == scores.getClass()); // true
        System.out.println(names.getClass() == ArrayList.class);   // true
    }
}
```

Both lists are instances of the same **runtime class `ArrayList`**. The `String` or `Integer` type argument in the variable declarations does not become two separate `Class` objects.

**Things that cannot be inferred using `Class<T>` alone:**

- There is no class literal `List<String>.class`. You can write `List.class`, but it represents the **raw type `List`**.
- You cannot use `instanceof List<String>` to distinguish `List<String>` and `List<Integer>`; runtime checks must target a reifiable type, such as `instanceof List<?>`.
- `List.class.isInstance(value)` only confirms that the object is a `List`, without checking the type of individual elements.
- `Class<T>.cast` does not guarantee that elements inside a collection satisfy an erased generic parameter.

Therefore, `Class<T>` is suitable when identifying a **runtime type with its own class token**. To accurately describe a structured type such as `Map<String, List<Integer>>`, you need to look at the `java.lang.reflect.Type` system or a library's **type token mechanism that retains generic information**.

### Generics Can Still Be Present in Declarations

Even though type arguments are typically erased from instances, reflection can read the **declared generic information** on a field or method, if the corresponding generic signature metadata is still present in the class file:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

public class DeclaredGenericDemo {
    static class Settings {
        List<String> labels;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = Settings.class.getDeclaredField("labels");
        Type declaredType = field.getGenericType();

        System.out.println(declaredType.getTypeName());
        // java.util.List<java.lang.String>

        if (declaredType instanceof ParameterizedType) {
            ParameterizedType p = (ParameterizedType) declaredType;
            Type itemType = p.getActualTypeArguments()[0];

            System.out.println(itemType.getTypeName());
            // java.lang.String
        }
    }
}
```

The difference lies in **where reflection looks**:

| Where You Inspect | What Can Be Retrieved? |
| --- | --- |
| `object.getClass()` | The actual runtime type of the object, e.g. `ArrayList` |
| `field.getType()` | The class token of the field type after erasure, e.g. `List.class` |
| `field.getGenericType()` | The generic declaration of the field, e.g. `List<String>` if the corresponding metadata exists |

**Do not confuse:** being able to read a `List<String>` declaration on a field does not mean every `List` object passed in at runtime is automatically checked by the JVM to ensure every element is a `String`.

## 10. Special Cases of the `Class` and Object Relationship

### 10.1. Primitive Types and `void`

`int.class`, `boolean.class`, and `void.class` are all valid class literals. However, there is no regular Java instance of a primitive type on which we directly call `getClass()` as on a reference object:

```java
Class<?> intType = int.class;
Class<?> boxedType = Integer.class;

System.out.println(intType == boxedType);          // false
System.out.println(intType.isPrimitive());         // true
System.out.println(boxedType.isPrimitive());       // false
```

**Autoboxing** can convert an `int` value into an `Integer`, but doing so does not make `int.class` and `Integer.class` the same class token. Choose `Integer.class` when the API handles wrapper objects, and `int.class` when describing a signature that uses the primitive type.

### 10.2. Arrays Have Their Own Class Tokens

```java
Class<String[]> stringsType = String[].class;

String[] values = {"A", "B"};
System.out.println(values.getClass() == stringsType); // true
System.out.println(stringsType.isArray());             // true
System.out.println(stringsType.getComponentType());    // class java.lang.String
```

`String[].class` is different from `String.class`. For multidimensional arrays, `getComponentType()` returns the type with one fewer dimension.

### 10.3. Class Tokens Do Not Depend on Whether Instances Exist

A type can exist solely as metadata to describe parameters, annotations, or a loaded class, even when no objects of that type have been created yet. This is why an API can accept `Class<SomeService>` to inspect or register a type before an instance exists.

## 11. Common Mistakes

| Mistake | Why Does It Happen? | How to Fix |
| --- | --- | --- |
| Assuming `String.class` is a `String` instance | `String.class` has type `Class<String>`, representing type metadata | Distinguish between instances and class tokens |
| Assuming `pet.getClass()` is always `Animal.class` because `pet` is declared `Animal` | `getClass()` returns the **runtime type**, which may be `Dog` | Distinguish declared type from runtime type |
| Assigning `Integer.class` to `Class<Number>` | Generics are invariant, not covariant | Use `Class<? extends Number>` |
| Comparing `obj.getClass() == Base.class` when wanting to accept subclasses | `==` only checks for the exact same runtime type | Use `Base.class.isInstance(obj)` or `instanceof` |
| Reversing the argument order of `isAssignableFrom` | The method checks assignability from the right-hand class to the left-hand class | Read as `Target.class.isAssignableFrom(Source.class)` |
| Using `Class.cast` to convert a string to a number | `cast` only checks a type cast, it does not parse strings | Use a parsing API such as `Integer.parseInt` when that is the need |
| Expecting `List<String>.class` to exist | Erasure and class literal limitations | Use `List.class` for the raw runtime type or `Type` to describe a generic declaration |
| Calling `getClass()` on a `null` variable | You cannot invoke a method on a `null` reference | Check for null or use a class literal when the type is known |
| Using `Class.newInstance()` for new code | This API is deprecated and handles exceptions and constructors poorly | Use `getDeclaredConstructor().newInstance()` |
| Automatically loading and instantiating any class name from arbitrary input | Hard to control types and initialization | Select types via a registry/allowlist and verify relationships with the expected interface |

Some errors reflect an **unclear type contract** rather than a reflection issue. For regular APIs, if the type and behavior are already known at compile time, using generics, interfaces, constructors, or factories directly is easier to maintain than loading classes by string name.

## 12. Practice Exercises

**Exercise 1 — Distinguish declared type and runtime type.** Declare `Animal a = new Dog();`. Print `Animal.class.getName()`, `a.getClass().getName()`, and check `Animal.class.isInstance(a)`. Explain why the two type names differ.

**Exercise 2 — Choose a generic token.** Write a method `boolean isNumber(Object value, Class<? extends Number> type)` using `type.isInstance(value)`. Pass `Integer.class` and `Double.class`; why is `Class<Number> type = Integer.class` invalid?

**Exercise 3 — Instantiate objects.** Write a method `<T> T create(Class<T> type)` using `getDeclaredConstructor().newInstance()`. Test it with a class that has a `public` no-argument constructor, and then with a class that only has a parameterized constructor. Explain the reflection error when there is no suitable constructor.

**Exercise 4 — Check casting.** Given `Object value = "42";`. Try `String.class.cast(value)`, `Integer.class.isInstance(value)`, and `Integer.class.cast(value)`. Why is `cast` not like a parse function?

**Exercise 5 — Erasure.** Create `List<String>` and `List<Integer>`, both using `new ArrayList<>()`. Compare `getClass()` of the two objects. Then declare a field `List<String> names` and use `Field.getGenericType()` to read the generic type information from the **field declaration**. Explain the difference between the two reflection results.

## 13. Key Takeaways

- **`Class<T>` is an object describing a runtime type**, not an instance of type `T`. The genericity of `Class<T>` helps link the class token with parameters and return values in APIs.
- **`TypeName.class`** is used when the type is known from source code; **`obj.getClass()`** gets the actual runtime type of an object; **`Class.forName`** uses a type name at runtime and returns `Class<?>`.
- **`Class<T>` is not covariant**: `Class<Integer>` is not `Class<Number>`. Use `Class<? extends Number>` or `Class<?>` when you need to express an appropriate range of types.
- `isInstance`, `cast`, `isAssignableFrom`, and `asSubclass` serve different questions about **objects, types, and inheritance**.
- `Class<T>` can be used as a **type token** to create objects, look up components, or read/write typed data; when instantiating via reflection, use `getDeclaredConstructor().newInstance()` with proper exception handling.
- **Type erasure** causes `List<String>` and `List<Integer>` not to have separate runtime class tokens. When you need to inspect the generic declaration of a field or method, use `Type` and the corresponding generic reflection APIs.
