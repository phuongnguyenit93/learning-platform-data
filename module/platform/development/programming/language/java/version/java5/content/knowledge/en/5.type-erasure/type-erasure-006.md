# Reifiable Types and Runtime-Checkable Type Information

Generics were introduced in Java 5 so the compiler can check type relationships such as `List<String>`, `Map<String, Integer>`, and `<T> T identity(T value)`. However, **not all type information in source code can be checked on an object at runtime**. The primary reason is the **type erasure** mechanism.

The concept of **reifiable type** explains which types have enough information at runtime to perform checks like `instanceof`. Properly distinguishing reifiable and non-reifiable types helps you use `Class<T>`, reflection, and generic arrays accurately, while avoiding the belief that an `instanceof List<?>` check can confirm every element inside is a `String`.

## 1. What is a reifiable type?

In Java's type model, a type is **reifiable** when its runtime representation has sufficient information for the JVM to perform corresponding type identification. Some general types are non-reifiable because type argument parts like `<String>` or `<Integer>` are erased during compilation.

Example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> scores = new ArrayList<Integer>();

System.out.println(names.getClass() == scores.getClass()); // true
```

Both objects above belong to runtime class `java.util.ArrayList`. The JVM does not create separate `ArrayList<String>` and `ArrayList<Integer>` classes for the two type arguments. Even so, the compiler still distinguishes `List<String>` and `List<Integer>` when checking `add` calls, `get` result types, and assignments between variables.

**Reifiable does not mean the object does not use generics.** For example, `List<?>` is a parameterized type yet is still reifiable. What matters is **whether the information needed for runtime checking is actually retained**.

## 2. Which types are reifiable in Java?

| Type category | Example | Reifiable? | Explanation |
| --- | --- | --- | --- |
| Primitive types | `int`, `boolean`, `double` | **Yes** | The JVM knows primitive types explicitly. |
| Non-parameterized class/interface types | `String`, `Number`, `Runnable` | **Yes** | The runtime class/interface exists concretely. |
| Generic types in raw form | `List`, `Map` | **Yes** | Only identifies the class/interface, cannot check type arguments. |
| Parameterized types where **all** arguments are unbounded `?` | `List<?>`, `Map<?, ?>`, `Class<?>` | **Yes** | Does not require the JVM to distinguish concrete type arguments. |
| Arrays with reifiable element types | `String[]`, `int[]`, `List<?>[]` | **Yes** | The array's component type can be checked at runtime. |
| Generic types with concrete arguments | `List<String>`, `Map<String, Integer>` | **No** | Concrete type arguments are not retained for checking on individual objects. |
| Generic types using bounded wildcards | `List<? extends Number>`, `List<? super Integer>` | **No** | No longer a form containing only unbounded `?`. |
| Type parameters | `T`, `E`, `K`, `V` | **No** | The actual type of a type parameter is not reconstructed per object at runtime. |
| Arrays of non-reifiable element types | `List<String>[]`, `T[]` | **No** | Cannot fully check element types after type erasure. |

A few easily confused forms:

```java
// Reifiable:
List<?> unknownElements;
Map<?, ?> unknownEntries;
String[] names;
List<?>[] groups;

// Non-reifiable:
List<String> strings;
List<? extends Number> numbers;
Map<String, ?> stringKeys;
```

`Map<String, ?>` is still **non-reifiable**, because its first type argument is `String`, not `?`. For parameterized types, the condition to be reifiable here is that **all type arguments** are unbounded wildcards; just one `?` is not enough.

## 3. What does type erasure erase and what does it keep?

The Java compiler uses *type erasure* to convert generic code into bytecode compatible with Java's runtime model. Put simply:

1. A type parameter without an explicit bound is typically replaced with the default bound `Object` in relevant places; if bounded, the erased type is based on the **first bound**.
2. Where necessary, the compiler inserts type casts to maintain behavior compatible with source-level type checking.
3. In certain inheritance/overriding cases of generic methods, the compiler generates a **bridge method** to keep dispatch working properly after type erasure.

Example:

```java
public final class Holder<T> {
    private final T value;

    public Holder(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }
}
```

With unbounded `T`, places using `T` in bytecode are typically based on `Object`. When writing:

```java
Holder<String> box = new Holder<String>("Java");
String text = box.getValue();
```

the compiler uses generic info to ensure the result matches `String`, and can insert a `String` type check when reading the post-erasure result. This check is useful, but **does not mean the JVM keeps `String` as a separate type argument for the `box` object**.

With bounded parameters, e.g. `<T extends Number>`, the erased type of `T` is `Number`. Therefore, you should not oversimplify that *every* `T` is replaced with `Object`.

**Point to distinguish:** some generic **declarations** are still saved in metadata so reflection can read them. But the existence of declaration metadata does not mean the JVM knows the type arguments of **every created object** or can check `List<String>` directly at runtime.

## 4. `instanceof`: how far can it check?

### 4.1. Checking class/interface or unbounded wildcard

When receiving data typed as `Object`, you can check whether the object is a `List` using the reifiable type `List<?>`:

```java
import java.util.ArrayList;
import java.util.List;

Object input = new ArrayList<String>();

if (input instanceof List<?>) {
    List<?> items = (List<?>) input;
    System.out.println("So phan tu: " + items.size());
}
```

`input instanceof List<?>` is **valid since Java 5** and answers the question: "Does this object implement `List`?". It **does not check** whether the elements are `String`, `Integer`, or another type. `instanceof` returns `false` if the object is `null`.

### 4.2. Cannot use `instanceof List<String>` to check elements

```java
Object input = new java.util.ArrayList<String>();

// KHÔNG hợp lệ với kiểu đầu vào Object:
// if (input instanceof java.util.List<String>) { }
// if (input instanceof java.util.List<? extends Number>) { }
```

The types in the checks above are all **non-reifiable**. The JVM can know the object is a `List`, but cannot distinguish `List<String>` and `List<Integer>` at runtime solely from generic type arguments.

Similarly, you cannot check `value instanceof T` inside a generic method because `T` is a non-reifiable type parameter:

```java
public static <T> void illustrateInvalidCheck(Object value) {
    // Không biên dịch:
    // boolean matches = value instanceof T;
}
```

To check runtime types, you must pass **checkable type information** explicitly, such as `Class<T>`.

### 4.3. Pattern matching syntax in modern Java

Since Java 16, you can combine a reifiable check with a pattern variable to avoid repeating casts:

```java
// Java 16+, không phải cú pháp Java 5.
if (input instanceof List<?> items) {
    System.out.println(items.size());
}
```

The rule regarding **which types can be checked** stays the same: the new syntax does not help determine the `String` argument in `List<String>` of an object only known via `Object`.

## 5. `Class<?>`, `Class<T>`, and the limits of runtime information

A `Class` object describes a class/interface (or primitive type, array) at runtime. Use `Class<T>` when a method needs to associate a concrete type with its result:

```java
public static <T> T checkedCast(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}
```

```java
String text = checkedCast("Java", String.class);
Integer count = checkedCast(Integer.valueOf(5), Integer.class);

// Biên dịch được nhưng ném ClassCastException khi chạy:
// String wrong = checkedCast(Integer.valueOf(5), String.class);
```

`String.class` is a `Class<String>` object; `Class.cast` checks the runtime class and returns a result of type `T`. If `value` is `null`, `cast` returns `null`. When `value` does not match, the method throws `ClassCastException`.

This is a useful tool for checking a **concrete class type**, but cannot be used to check an erased generic type argument:

```java
Class<?> stringClass = String.class;
Class<?> listClass = java.util.List.class;

System.out.println(stringClass.isInstance("ok")); // true
System.out.println(listClass.isInstance(
        new java.util.ArrayList<Integer>()));       // true

// Không biên dịch:
// Class<?> invalid = java.util.List<String>.class;
```

`List.class` only represents the `List` class/interface, not a `Class<List<String>>` carrying `String` element info. Therefore, `List.class.isInstance(value)` is similar in runtime checking meaning to `value instanceof List<?>`.

**Distinguish two uses of `Class`:** `Class<?>` is a reifiable type suitable when you do not yet care about the specific class; `Class<T>` in a method signature relates `expectedType` and the return type `T`. However, **`Class<String>` itself is a non-reifiable parameterized type**, even though the object this variable references still accurately represents the runtime class `String`.

## 6. Reflection can read generic declarations, but cannot recover all erased types

Reflection provides APIs since Java 5 such as `Field.getGenericType()`, `Method.getGenericReturnType()`, `ParameterizedType`, and `TypeVariable`. They read information about **types declared in classes/methods**, if present in metadata; they do not automatically infer the types of all elements in a running `List` object.

Example:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

public class ReflectionExample {
    private List<String> labels;

    public static void main(String[] args) throws Exception {
        Field field = ReflectionExample.class.getDeclaredField("labels");
        Type declaration = field.getGenericType();

        System.out.println(declaration); // java.util.List<java.lang.String>

        if (declaration instanceof ParameterizedType) {
            ParameterizedType parameterized =
                    (ParameterizedType) declaration;
            Type elementType = parameterized.getActualTypeArguments()[0];
            System.out.println(elementType); // class java.lang.String
        }
    }
}
```

Reflection here sees that **field `labels` is declared as `List<String>`**. It does not say that any arbitrary `ArrayList` object carries a `String` type tag at runtime, nor does it prove the field's current contents always obey the declaration if the program used raw types or unsafe operations.

That limitation can be observed as follows:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> quantities = new ArrayList<Integer>();

System.out.println(names.getClass() == quantities.getClass()); // true
System.out.println(names.getClass()); // class java.util.ArrayList
```

The *type token* pattern like `Class<T>` fits when a concrete runtime class needs checking. For types with nested generic structures (such as `Map<String, List<Integer>>`), some libraries use type representations based on `Type` or subclasses carrying declaration metadata; **`Class<?>` alone is not enough to describe that entire structure**. Libraries still have to parse and validate data themselves according to their own contracts.

## 7. Why can `List<?>[]` be created but not `List<String>[]`?

Java arrays store component type information at runtime and perform checks on element assignment. With a `String[]` array, the JVM detects if someone tries to insert a non-`String` object through a wider-typed array variable:

```java
Object[] values = new String[2];
values[0] = "Java";

// Biên dịch được, nhưng ném ArrayStoreException khi chạy:
// values[1] = Integer.valueOf(10);
```

If Java allowed directly creating `new List<String>[2]`, the runtime array would lack the ability to check the `<String>` argument of each `List` element after type erasure. Therefore, creating arrays with non-reifiable component types is forbidden:

```java
// Không biên dịch:
// List<String>[] invalid = new List<String>[2];
// T[] unknownArray = new T[2]; // Bên trong mã có tham số kiểu T.
```

Conversely, `List<?>` is reifiable so it can be used as an array's element type:

```java
import java.util.Arrays;
import java.util.List;

List<?>[] groups = new List<?>[2];
groups[0] = Arrays.asList("Java", "Generics");
groups[1] = Arrays.asList(10, 20);

Object first = groups[0].get(0); // Kiểu đọc an toàn là Object.
```

This array only requires each element to be a `List`; it **does not constrain** all inner lists to contain the same element type. Using `List<List<String>>` is better when needing to store multiple lists and preserve `String` element types from compile time:

```java
import java.util.ArrayList;
import java.util.List;

List<List<String>> batches = new ArrayList<List<String>>();
batches.add(new ArrayList<String>());
// batches.add(new ArrayList<Integer>()); // Không biên dịch.
```

## 8. Validating real data when receiving only `Object`

Suppose an API receives a value from an external source typed as `Object`. After checking `input instanceof List<?>`, you **only know it is a list**. If the application needs a `List<String>` containing all non-null strings, you must check each element and create an explicitly typed copy:

```java
import java.util.ArrayList;
import java.util.List;

public final class StringListValidator {
    private StringListValidator() {
    }

    public static List<String> copyStrings(Object input) {
        if (!(input instanceof List<?>)) {
            throw new IllegalArgumentException("Dau vao phai la List");
        }

        List<?> source = (List<?>) input;
        List<String> result = new ArrayList<String>();

        for (Object item : source) {
            if (!(item instanceof String)) {
                // Quy tắc nghiệp vụ ở đây: không chấp nhận phần tử null.
                throw new IllegalArgumentException("Phan tu phai la String khac null");
            }
            result.add((String) item);
        }
        return result;
    }
}
```

```java
import java.util.Arrays;
import java.util.List;

Object incoming = Arrays.asList("A", "B");
List<String> safeCopy = StringListValidator.copyStrings(incoming);
System.out.println(safeCopy); // [A, B]

// Ném IllegalArgumentException vì có phần tử Integer:
// StringListValidator.copyStrings(Arrays.asList("A", 10));
```

**Why create a copy?** Iterating and checking only verifies the state of the list **at the time of checking**. If you keep a reference to a list that can still be modified elsewhere, the data could change afterward. Creating a new `ArrayList<String>` by adding only checked elements gives the application a list whose newly copied input data has been validated. If you continue sharing a mutable copy, API users still need to manage subsequent modifications.

**Limit of content checking:** an empty list does not let you infer whether the original list was declared `List<String>` or `List<Integer>`. Checking each element only validates **existing values** against business rules. For nested types, you must traverse and check each level, instead of expecting a single `instanceof` to verify an entire `Map<String, List<Integer>>`.

## 9. Complete Java 5 example: observing runtime type kinds

The following code can be placed in `ReifiableTypesDemo.java` and compiled with Java 5 syntax. It summarizes using `List<?>`, `Class<T>`, element validation, and arrays of reifiable types.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ReifiableTypesDemo {
    public static <T> T checkedCast(Object value, Class<T> expected) {
        return expected.cast(value);
    }

    public static List<String> checkedStrings(Object input) {
        if (!(input instanceof List<?>)) {
            throw new IllegalArgumentException("Not a List");
        }

        List<?> source = (List<?>) input;
        List<String> copy = new ArrayList<String>();
        for (Object item : source) {
            if (!(item instanceof String)) {
                throw new IllegalArgumentException("Not a String: " + item);
            }
            copy.add((String) item);
        }
        return copy;
    }

    public static void main(String[] args) {
        List<String> texts = new ArrayList<String>();
        texts.add("Java");

        List<Integer> counts = new ArrayList<Integer>();
        counts.add(Integer.valueOf(5));

        // Cùng một lớp runtime, dù có đối số kiểu khác nhau.
        System.out.println(texts.getClass() == counts.getClass()); // true

        Object value = texts;
        System.out.println(value instanceof List<?>); // true
        System.out.println(List.class.isInstance(value)); // true

        List<String> copy = checkedStrings(value);
        String first = copy.get(0);
        System.out.println(first); // Java

        String word = checkedCast("reifiable", String.class);
        System.out.println(word); // reifiable

        List<?>[] groups = new List<?>[2];
        groups[0] = Arrays.asList("A", "B");
        groups[1] = Arrays.asList(10, 20);
        System.out.println(groups[1].get(0)); // 10

        try {
            checkedStrings(counts);
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected non-String element");
        }

        // Không biên dịch nếu bỏ //:
        // boolean exact = value instanceof List<String>;
        // Class<?> exactClass = List<String>.class;
        // List<String>[] arrays = new List<String>[2];
    }
}
```

The program shows: the JVM identifies a list via `instanceof List<?>` or `List.class`, yet to reliably build a list containing only `String` from untyped data, elements must be validated. This approach remains useful in modern Java when handling untrusted data, system integration, and APIs receiving `Object`.

## 10. Common misconceptions to avoid

### 10.1. "Non-reifiable" does not mean losing all type checking

Even though `List<String>` is non-reifiable, the compiler still knows that `add` needs a `String`-compatible value and `get` returns a `String` value in source code. Type erasure does not make generics useless; it limits the information the JVM can use to check **objects at runtime**.

### 10.2. `instanceof List<?>` does not confirm `List<String>`

A `List<Integer>` also passes the `instanceof List<?>` check. If you need a collection holding values under a specific contract, check those values and use an appropriate data structure.

### 10.3. Raw types and unchecked casts can cause *heap pollution*

*Heap pollution* is the situation where a variable of a parameterized generic type references data that does not actually follow the declared type. It can arise via raw types, unchecked casts, or certain operations with generic arrays/varargs. The following example is **only for recognizing the bug**, not for practical usage:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List raw = names;           // Raw type: có cảnh báo từ trình biên dịch.
raw.add(Integer.valueOf(7)); // Cảnh báo unchecked.

// Biên dịch được nhưng có thể ném ClassCastException khi đọc:
// String name = names.get(0);
```

Prefer keeping `List<String>` or `List<?>` suited to the need and avoid casting to `List<String>` from an object only checked via `instanceof List<?>`. If untyped data is unavoidable, place validation at the API boundary.

### 10.4. Reflection cannot automatically verify the generic contents of an object

`Field.getGenericType()` can tell you a **field was declared** as `List<String>`; `Object.getClass()` only returns the actual class of the object such as `ArrayList`. Do not use declaration info to assume a list received from an external source already has elements of the right type.

### 10.5. `List<?>` is reifiable but not an immutable list

`List<?>` allows reading elements as `Object`, and prevents adding an arbitrary object because the element type is unknown. However, operations such as `clear()` or `remove()` can still be valid if the list supports modification. **Reifiable**, **type safety**, and **mutability** are three separate concerns.

## 11. Self-check exercises

1. Classify `Object`, `List<?>`, `List<String>`, `Map<?, ?>`, `Map<String, ?>`, `int[]`, `List<?>[]`, and `List<Integer>[]` into reifiable or non-reifiable; explain the classification criteria.
2. Given `Object input = new ArrayList<Integer>();`, predict the results of `input instanceof List<?>`, `List.class.isInstance(input)`, and explain why `input instanceof List<String>` cannot be used to determine element types.
3. Write a method `static List<Integer> copyIntegers(Object value)` that checks whether the object is a list and accepts only non-`null` `Integer` elements; create a safe copy without an unchecked `List<Integer>` cast.
4. Explain why `String[] words = new String[2]` is valid, `new List<String>[2]` is invalid, and `new List<?>[2]` is valid.
5. Declare a class with a field `Map<String, Integer> counts`, then use `Field.getGenericType()` to read both type arguments. Try creating a `HashMap<String, Integer>` and calling `getClass()` to explain why the two operations report different kinds of information.

**Remember:** reifiable describes **types that have sufficient information for identification at runtime**. `String`, `List<?>`, and `List<?>[]` are reifiable examples; `List<String>`, `List<? extends Number>`, and `T` are non-reifiable. `instanceof` along with `Class<T>` helps check runtime classes, whereas **specific generic arguments of elements are not automatically checked by the JVM** after type erasure. When needing to guarantee the contents of a collection received from untyped data, check the elements against the contract and construct an explicitly typed value.
