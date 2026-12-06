# Distinguishing List<?> from List<Object>

`List<?>` and `List<Object>` look similar because when reading elements, both can return results typed as `Object`. However, they represent **two different type contracts**:

- `List<?>` is a list with an **unknown element type**. The actual list could be `List<String>`, `List<Integer>`, `List<Object>`, or another reference type. The `?` is called an *unbounded wildcard* (a wildcard without an explicit bound).
- `List<Object>` is a list whose **element type is explicitly declared as `Object`**. Users of a variable with this type can add reference values belonging to many different classes, provided the list allows modification.

This distinction originates from Java 5 *generics* and remains important in every modern version of Java. Understanding it correctly helps design reusable methods for many lists while preserving compile-time type safety.

## 1. Recap: `List<T>` Does Not Automatically Become `List<Object>`

In Java, `String` inherits from `Object`:

```java
String name = "Java";
Object value = name; // Hợp lệ: String là một Object
```

However, **`List<String>` is not a subtype of `List<Object>`**, even though `String` is a subtype of `Object`. Generic types like `List<T>` are by default **invariant** (*invariance*) with respect to their type parameters:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");

// Không biên dịch:
// List<Object> objects = names;

// Hợp lệ:
List<?> unknownElements = names;
```

Why must the assignment `List<Object> objects = names` be forbidden? If allowed, we could add an `Integer` through the `objects` variable, while the original list requires every element to be a `String`:

```java
// Giả sử phép gán trên được cho phép (thực tế Java từ chối):
// List<Object> objects = names;
// objects.add(Integer.valueOf(42));
// String first = names.get(1); // Vi phạm hợp đồng List<String>
```

`List<?>` addresses the need to **accept lists of any element type** without allowing arbitrary wrong-typed values to be added to that list.

## 2. `List<?>`: A List with an Undetermined Element Type

With `List<?>`, the compiler knows each element belongs to some reference type, yet **does not know exactly what that type is** at the site where the variable is used. Consequently, multiple kinds of lists can be assigned to the same variable:

```java
import java.util.ArrayList;
import java.util.List;

List<String> strings = new ArrayList<String>();
List<Integer> integers = new ArrayList<Integer>();
List<Object> objects = new ArrayList<Object>();

List<?> items;
items = strings;  // Hợp lệ
items = integers; // Hợp lệ
items = objects;  // Hợp lệ
```

### 2.1. Reading elements through `List<?>`

We can call `get`, iterate with a loop, and process elements at the `Object` level:

```java
import java.util.List;

public static void printValues(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

This method is useful when processing does not depend on the specific element type. The same method can accept `List<String>`, `List<Integer>`, or `List<Object>`.

```java
import java.util.Arrays;

printValues(Arrays.asList("Java", "Generics"));
printValues(Arrays.asList(10, 20, 30));
```

The static type of `values.get(0)` is `Object`. One cannot assume it is `String` merely because at one particular call site we passed `List<String>`:

```java
public static void inspect(List<?> values) {
    Object first = values.get(0); // Hợp lệ nếu danh sách không rỗng

    // Không biên dịch:
    // String text = values.get(0);
}
```

Note that `get(0)` throws `IndexOutOfBoundsException` when the list is empty. Wildcards govern type relationships; they do not guarantee the list has elements.

### 2.2. Why can't an arbitrary element be added?

Look at the following code:

```java
public static void tryAdding(List<?> values) {
    // Không biên dịch:
    // values.add("Java");
    // values.add(Integer.valueOf(10));
    // values.add(new Object());
}
```

If the list is pointing to `List<Integer>`, adding `"Java"` would break the list's type contract. If the list is pointing to `List<String>`, adding `Integer` or `Object` is also wrong. Because the compiler does not know the actual element type, it forbids adding any arbitrary reference object.

**Type-level exception:** the call `values.add(null)` is allowed to compile because `null` is assignable to every reference type. This **does not guarantee the operation will succeed at runtime**: an unmodifiable list can throw `UnsupportedOperationException`, and some implementations may reject `null`.

### 2.3. `List<?>` does not mean an immutable list

Wildcards restrict operations that **write specifically typed values**, rather than turning a mutable list into a read-only list. The following operations remain type-valid:

```java
import java.util.List;

public static void removeFirstIfPresent(List<?> values) {
    if (!values.isEmpty()) {
        values.remove(0); // Có thể xóa phần tử
    }
}

public static void clearIfSupported(List<?> values) {
    values.clear(); // Có thể xóa tất cả phần tử
}
```

`remove(Object)`, `remove(int)`, `clear()`, and where applicable `set(index, null)` are also not forbidden just because of the wildcard. Runtime results still depend on the specific list: for instance, a list returned by `Arrays.asList(...)` allows `set` yet forbids changing the number of elements.

If the goal is to prevent data modification, design the API and list object around **immutability/unmodifiability** requirements instead of relying on `?`.

## 3. `List<Object>`: A List Whose Type Parameter Is Truly `Object`

With `List<Object>`, the compiler knows the declared element type is `Object`. Since every ordinary Java class is a subtype of `Object`, a mutable list of this kind accepts many different reference values:

```java
import java.util.ArrayList;
import java.util.List;

List<Object> records = new ArrayList<Object>();
records.add("An");
records.add(Integer.valueOf(25));
records.add(Boolean.TRUE);
records.add(new Object());

Object item = records.get(1);
```

Primitive types such as `int` cannot serve directly as type arguments. However, Java 5 supports *autoboxing*, so `records.add(25)` is also valid and will box the `int` value into an `Integer`.

The following method takes a list declared explicitly as `List<Object>` and adds a new event to it:

```java
import java.util.List;

public static void appendEvent(List<Object> events, Object event) {
    events.add(event);
}
```

```java
import java.util.ArrayList;
import java.util.List;

List<Object> events = new ArrayList<Object>();
appendEvent(events, "CREATED");
appendEvent(events, Integer.valueOf(200));

List<String> names = new ArrayList<String>();
// Không biên dịch:
// appendEvent(names, "CREATED");
```

Do not change every `List<?>` parameter into `List<Object>` just because both read elements as `Object`. Doing so would inadvertently reject valid calls with `List<String>`, `List<Integer>`, `List<Customer>`, and other typed lists.

## 4. Operation Comparison Table

Suppose `unknown` has type `List<?>`, `objects` has type `List<Object>`, and both refer to a mutable list. The table below addresses **compile-time type checking**; actual support for mutating data at runtime is still decided by the concrete list.

| Question or Operation | `List<?>` | `List<Object>` |
| --- | --- | --- |
| Accepts reference from `List<String>`? | **Yes** | **No** |
| Accepts reference from `List<Integer>`? | **Yes** | **No** |
| Accepts reference from `List<Object>`? | **Yes** | **Yes** |
| Assign `get(0)` to an `Object` variable? | **Yes** | **Yes** |
| Call `add("hello")`? | **No** | **Yes** |
| Call `add(new Object())`? | **No** | **Yes** |
| Call `add(null)`? | **Yes** | **Yes** |
| Call `size()`, `contains(...)`? | **Yes** | **Yes** |
| Call `remove(0)` or `clear()`? | **Yes** | **Yes** |
| What is the declared element type? | An **unknown** reference type | **`Object`** |

The core difference lies in **the permission to add typed data and the range of list types accepted**, not in the fact that both return `Object` when calling `get`.

## 5. Choosing Method Parameter Types: Practical Cases

### 5.1. Only need to read or iterate without preserving element type: choose `List<?>`

```java
import java.util.List;

public static int countNonNull(List<?> values) {
    int count = 0;
    for (Object value : values) {
        if (value != null) {
            count++;
        }
    }
    return count;
}
```

This signature makes clear that the method counts elements without caring whether the list contains `String`, `Integer`, or any other type. There is no reason to force callers to convert data into `List<Object>`.

### 5.2. Need to add multiple kinds of objects to a single list: choose `List<Object>` when the contract fits

```java
import java.util.List;

public static void appendMetadata(List<Object> destination) {
    destination.add("source=api");
    destination.add(Integer.valueOf(202));
}
```

This function needs a list that can accept both strings and integers. `List<Object>` is the direct way to express that, although in real domain design, a dedicated data class or structured record type is usually easier to check and maintain than mixing everything under `Object`.

### 5.3. Need to preserve the element type in the output: use a type parameter `<T>`

If you need to accept `List<String>` to return `String`, and `List<Integer>` to return `Integer`, neither `List<?>` nor `List<Object>` fully describes that relationship. Declare a dedicated type parameter:

```java
import java.util.List;
import java.util.NoSuchElementException;

public static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new NoSuchElementException("Danh sach rong");
    }
    return values.get(0);
}
```

```java
import java.util.Arrays;

String name = first(Arrays.asList("An", "Binh"));
Integer number = first(Arrays.asList(10, 20));
```

Here, `T` appears in both the parameter type `List<T>` and the return type `T`, preserving the type relationship when calling the method. With `List<?>`, the direct return type of `get` is only `Object`.

## 6. Bounded Wildcards When a Specific Type Family Is Needed

`List<?>` is very flexible, yet only guarantees reading elements as `Object`. If a method needs to work with `Number`, then `List<? extends Number>` is a more accurate choice:

```java
import java.util.List;

public static double sum(List<? extends Number> numbers) {
    double result = 0.0;
    for (Number number : numbers) {
        result += number.doubleValue();
    }
    return result;
}
```

```java
import java.util.Arrays;

double a = sum(Arrays.asList(1, 2, 3));
double b = sum(Arrays.asList(1.5, 2.5));
```

`List<? extends Number>` accepts `List<Integer>` and `List<Double>`, and allows reading elements as `Number`; an arbitrary `Number` cannot be added to the list because the concrete element type is unknown.

When the goal is to put `Integer` values into a destination list, use the lower bound `? super Integer`:

```java
import java.util.List;

public static void addDefaults(List<? super Integer> destination) {
    destination.add(Integer.valueOf(10));
    destination.add(Integer.valueOf(20));
}
```

This signature accepts `List<Integer>`, `List<Number>`, or `List<Object>`. Conversely, when reading data from `List<? super Integer>`, the safe result is only known at the `Object` level.

Thus, there are three cases to distinguish:

| Design Goal | Appropriate Type |
| --- | --- |
| Only care about elements as arbitrary objects | `List<?>` |
| Need to read values belonging to `Number` or a subclass | `List<? extends Number>` |
| Need to add `Integer` to a destination with a matching type | `List<? super Integer>` |

The **PECS** (*Producer Extends, Consumer Super*) rule helps remember when a list acts as a source producing elements or a destination receiving elements. It is a helpful design rule, not a substitute for inspecting each method's specific contract.

## 7. Wildcard Capture Example: Still Able to Safely Manipulate Same-Type Elements

The `?` argument is treated by the compiler as an unknown type that can be **captured** (*capture*) into a dedicated type parameter inside a helper method. Thanks to that, two elements of `List<?>` can be swapped without knowing which class they belong to:

```java
import java.util.List;

public final class ListTools {
    private ListTools() {
    }

    public static void swapFirstTwo(List<?> values) {
        if (values.size() < 2) {
            return;
        }
        swapCaptured(values);
    }

    private static <T> void swapCaptured(List<T> values) {
        T first = values.get(0);
        values.set(0, values.get(1));
        values.set(1, first);
    }
}
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Binh", "Chi"));
ListTools.swapFirstTwo(names);
System.out.println(names); // [Binh, An, Chi]
```

In the public method, `List<?>` allows accepting any list type. Inside the private method, `<T>` preserves the element type when reading and writing back values of **that very same list**. This does not let `swapFirstTwo` add an arbitrary `Integer` into `List<String>`. Calling `set` still requires a list that supports element replacement. You can also use `Collections.swap(List<?>, int, int)` from the standard library for swapping in practice.

## 8. Misconceptions to Avoid

### 8.1. `List<?>` is not a shorthand for `List<Object>`

`?` does not mean "elements have exact type `Object`". It expresses "an undetermined type" and therefore can represent a list of `String`, `Number`, a domain class, or `Object`.

### 8.2. Being able to read `Object` does not mean permission to write `Object`

Reading an element from `List<?>` is always safe when assigned to `Object`, because every reference type is compatible with `Object`. However, writing an arbitrary `Object` into the list could break the real element type, so the compiler rejects it.

### 8.3. Wildcards cannot replace mutability contracts

`List<?>` still exposes methods that modify the list structure. When implementing an API that only observes data, keep the method body from mutating the list; if you need to expose a list that cannot be modified externally, use a mechanism matching that contract.

### 8.4. Cannot overload solely using `List<?>` and `List<Object>`

The two methods below with the same name and parameter count **cannot coexist** in a single class:

```java
// Không biên dịch nếu khai báo cả hai:
// void process(List<?> values) { }
// void process(List<Object> values) { }
```

Due to *type erasure*, both signatures erase to the same parameter form `List`, causing a method signature conflict. Generic information controls types at compile time, yet does not generate two separate overloads in bytecode in this case.

### 8.5. Avoid the raw type `List`

Writing `List` without type arguments uses the **raw type**. This syntax is retained for compatibility with legacy code, yet weakens type checking and can emit warnings. If you simply need to accept any list type, use `List<?>`. If you need a list that genuinely holds `Object` references to which new ones can be added, declare `List<Object>`.

## 9. Complete Java 5 Program

Put the code below into a file `WildcardVsObject.java` to observe the differences between the two types. All syntax used has existed since Java 5.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class WildcardVsObject {
    public static void printAll(List<?> values) {
        for (Object value : values) {
            System.out.println(value);
        }
    }

    public static void appendMixedValues(List<Object> values) {
        values.add("Java");
        values.add(Integer.valueOf(5));
    }

    public static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("List must not be empty");
        }
        return values.get(0);
    }

    public static void main(String[] args) {
        List<String> languages = new ArrayList<String>(
                Arrays.asList("Java", "Kotlin"));

        List<Integer> years = new ArrayList<Integer>(
                Arrays.asList(2004, 2005));

        // List<?> nhận được các danh sách có kiểu phần tử khác nhau.
        printAll(languages);
        printAll(years);

        String language = first(languages);
        Integer year = first(years);

        List<Object> mixed = new ArrayList<Object>();
        appendMixedValues(mixed);
        printAll(mixed);

        System.out.println(language); // Java
        System.out.println(year);     // 2004

        // Không biên dịch nếu bỏ //:
        // List<Object> invalid = languages;
        // appendMixedValues(languages);

        List<?> view = languages;
        Object element = view.get(0);
        System.out.println(element); // Java

        // Không biên dịch nếu bỏ //:
        // view.add("Go");
    }
}
```

`printAll` demonstrates the flexibility of `List<?>`; `appendMixedValues` shows when `List<Object>` fits; `first` preserves the output type via `<T>`. The three signatures serve three different needs and should not be used interchangeably by rote.

## 10. Self-Check Questions

1. Why is `List<String>` assignable to `List<?>` yet not assignable to `List<Object>`? Use the scenario of adding an `Integer` to explain.
2. In `void inspect(List<?> values)`, what is the static type of `values.get(0)`? Why is calling `values.add(new Object())` disallowed?
3. Does `values.add(null)` compile with `List<?>`? Is it guaranteed to succeed at runtime for every `List` implementation?
4. Why can `List<?>` still call `clear()`, yet should not be called a read-only list?
5. If a requirement is to accept both `List<Integer>` and `List<Double>` to compute a sum, should you use `List<?>`, `List<Object>`, or `List<? extends Number>`? Explain the ability to call `doubleValue()`.
6. Write `<T> T last(List<T> values)` returning the last element, and explain why the method preserves the concrete type for the caller better than a method returning `Object`.

**Remember:** `List<?>` is the natural choice when **the element type is unknown and does not need to be fixed**; `List<Object>` represents a list whose **declared element type is `Object`**, capable of adding objects of multiple classes when the list permits modification. When you need to maintain a relationship between input type and output type, use a named type parameter such as `<T>`; when only reading or writing within a type hierarchy, consider bounded wildcards `extends` or `super`.
