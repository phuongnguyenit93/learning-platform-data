# Type Inference from Methods Returning Interfaces vs. Concrete Classes with `var`

When writing `var result = someMethod();`, Java infers **the variable's static type from the compile-time type of the method call expression**. For an ordinary method without type parameters to infer, that is the **return type declared in the selected method's signature**, rather than the actual class of the object the method creates at runtime.

This is an important aspect of `var`, present since Java 10 and **still applicable in modern Java**: `var` shortens local variable declarations, yet it does not introduce dynamic typing and does not "see through" an interface to expose every implementation-specific method.

## 1. Declared Type and Actual Class Are Two Different Things

Look at the following method:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> loadNames() {
    return new ArrayList<>(List.of("An", "Bình"));
}
~~~

*This is a method snippet that must be placed inside a class; it is not a standalone program.*

In `static List<String> loadNames()`, **`List<String>` is the public return type per the signature**, while `new ArrayList<>(...)` creates an actual runtime object of class `ArrayList`. The caller sees the `List<String>` contract:

~~~java
var names = loadNames();       // Inferred: List<String>
String first = names.get(0);   // Valid: get is a List method
names.add("Mai");              // Callable per List; mutability depends on the object

// names.ensureCapacity(20);  // Compile error: List does not declare ensureCapacity
~~~

`ArrayList` has `ensureCapacity`, yet `names` was inferred as `List<String>`. The fact that the method currently returns an `ArrayList` **does not change `names`'s static type to `ArrayList<String>`**.

You can observe the actual runtime class via `names.getClass()`, though that result does not alter compile-time type-checking rules. A method is allowed to return a different implementation class on a later call, as long as it satisfies the declared return type.

**Three layers of information to distinguish:**

1. **Signature at the call site:** what type the method declares it returns (e.g., `List<String>`).
2. **Type inferred by `var`:** the type of the method call expression according to the compiler (typically `List<String>` as in the signature above).
3. **Runtime object class:** the actual object (e.g., `ArrayList`, `LinkedList`, or another matching class).

## 2. When a Method Declares an Interface Return Type

If the signature is `List<String>`, `Collection<String>`, `Map<String, Integer>`, or another interface, a variable declared with `var` receives **that interface type along with the corresponding generic type arguments**.

~~~java
static java.util.Collection<String> loadCollection() {
    return new java.util.ArrayList<>(java.util.List.of("A", "B"));
}

// Placed inside a method:
var items = loadCollection(); // Collection<String>
System.out.println(items.size());
~~~

Readers can use methods declared on `Collection` (`size`, `iterator`, `contains`, etc.). You cannot call `items.get(0)` because `Collection` has no `get(int)`, even when the actual object is an `ArrayList`.

This reflects the principle of *programming to an interface*: the caller relies on the public contract. Changing the internal implementation of `loadCollection()` generally does not require editing caller code if the signature and promised behavior stay intact.

| Signature or expression at call site | Type inferred by `var` | Point to remember |
| --- | --- | --- |
| `List<String> fetch()` | `List<String>` | Only `List` API and supertypes are callable |
| `Collection<String> fetch()` | `Collection<String>` | Lacks `List`'s `get(int)` |
| `Map<String, Integer> fetch()` | `Map<String, Integer>` | Preserves generic type parameters |
| `Object fetch()` | `Object` | Does not infer the class of the returned object |
| `ArrayList<String> fetch()` | `ArrayList<String>` | Can also use `ArrayList`-specific API |

Rows in the table are **independent example signatures**; you cannot place multiple `fetch()` methods with the same name and parameters differing only in return type inside the same Java class.

## 3. When a Method Declares a Concrete Class Return Type

If a method **declares** a return type of `ArrayList<String>`, the type inferred by `var` is `ArrayList<String>`:

~~~java
static java.util.ArrayList<String> loadArrayList() {
    return new java.util.ArrayList<>(java.util.List.of("An", "Bình"));
}

// Placed inside a method:
var names = loadArrayList();  // ArrayList<String>
names.ensureCapacity(20);    // Valid: ArrayList method
~~~

Note: `ensureCapacity(20)` only adjusts internal capacity; it does not add 20 elements to the list.

Compare the two cases:

~~~java
var a = loadNames();      // List<String>, per loadNames() signature
var b = loadArrayList();  // ArrayList<String>, per loadArrayList() signature

// a.ensureCapacity(20);  // Compile error
b.ensureCapacity(20);     // Valid
~~~

Both `a` and `b` may point to `ArrayList` objects, yet their static types differ. There is no type re-inference step at runtime.

Sometimes it is wise to explicitly declare the interface type even when the method returns a concrete class:

~~~java
java.util.List<String> names = loadArrayList();
~~~

This makes clear that subsequent code only needs the `List` contract. Conversely, `var names = loadArrayList();` picks the exact `ArrayList<String>` type; that is a valid choice when the concrete type is useful and clear.

## 4. Runnable Program: Same Object Class, Two Static Types

Save as **`VarFromMethodReturnDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

public class VarFromMethodReturnDemo {
    static List<String> asInterface() {
        return new ArrayList<>(List.of("An", "Bình"));
    }

    static ArrayList<String> asConcrete() {
        return new ArrayList<>(List.of("An", "Bình"));
    }

    public static void main(String[] args) {
        var byInterface = asInterface();  // Static type: List<String>
        var byConcrete = asConcrete();    // Static type: ArrayList<String>

        System.out.println("interface first=" + byInterface.get(0));
        System.out.println("interface runtime="
                + byInterface.getClass().getSimpleName());
        System.out.println("concrete runtime="
                + byConcrete.getClass().getSimpleName());

        // Valid: LinkedList<String> also implements List<String>.
        byInterface = new LinkedList<>(List.of("Mai"));

        // Valid: byConcrete has static type ArrayList<String>.
        byConcrete.ensureCapacity(20);

        System.out.println("reassigned first=" + byInterface.get(0));

        // Invalid (if uncommented):
        // byInterface.ensureCapacity(20);  // List has no such method
        // byConcrete = new LinkedList<String>(); // Not an ArrayList<String>
    }
}
~~~

Run with **JDK 17 or later** (the syntax used in the example is Java 10 compatible):

~~~bash
javac VarFromMethodReturnDemo.java
java VarFromMethodReturnDemo
~~~

`stdout` output:

~~~text
interface first=An
interface runtime=ArrayList
concrete runtime=ArrayList
reassigned first=Mai
~~~

How to read the output:

- `byInterface` has type **`List<String>`** because `asInterface()` declares it so; initially the actual object is `ArrayList`.
- `byConcrete` has type **`ArrayList<String>`** because `asConcrete()` declares it so. Thus `ensureCapacity` is callable.
- `byInterface` is allowed to receive a new `LinkedList<String>` afterward because both implement `List<String>`. Assignment does not change `byInterface`'s static type.
- `byConcrete` cannot receive `LinkedList<String>` because that is not an `ArrayList<String>`.

Do not use `getClass()` as a basis for deciding which methods can be called in source code. It describes the object's class at **runtime**, whereas method call checks rely on the static type.

## 5. Variable Type Also Depends on the Receiver Object's Type

Java selects a method signature using type information at the **call site**. This is notable when an implementation class overrides a method and declares a more specific return type (*covariant return type*).

~~~java
import java.util.ArrayList;
import java.util.List;

interface NameSource {
    List<String> load();
}

class LocalNameSource implements NameSource {
    @Override
    public ArrayList<String> load() {
        return new ArrayList<>(List.of("An"));
    }
}

// Lines placed inside a method:
NameSource source = new LocalNameSource();
var fromInterface = source.load();            // List<String>

LocalNameSource concreteSource = new LocalNameSource();
var fromConcrete = concreteSource.load();     // ArrayList<String>
~~~

Both use the same `LocalNameSource` implementation object, yet `source.load()` is analyzed using static type `NameSource` and thus has type `List<String>`. `concreteSource.load()` uses the overridden signature on `LocalNameSource`, returning `ArrayList<String>`.

Java still uses dynamic dispatch to execute the appropriate implementation; **dynamic dispatch does not turn `var` into a dynamic type**. If inference differs from expectations, inspect both **the type of the variable/expression before the dot** and the selected method signature.

## 6. Generics: Why Reading Just the Signature Isn't Always Enough

With generic methods, the return type can contain type parameters like `T`. The compiler infers `T` from arguments and valid context **before** arriving at the final type of the method call expression. `var` takes that expression's type.

Standard library examples:

~~~java
import java.util.Collections;
import java.util.List;

// Declarations placed inside a method:
var unknown = Collections.emptyList();          // List<Object>
List<String> expected = Collections.emptyList(); // List<String>
var explicit = Collections.<String>emptyList();  // List<String>
var byArgument = Collections.singletonList("An");// List<String>
~~~

`Collections.emptyList()` has a generic signature like `<T> List<T> emptyList()`. When assigned to `List<String> expected`, the target type from the left helps infer `T = String`. With `var unknown`, **there is no `List<String>` target type from the left-hand variable**, and the call has no arguments indicating `T`, so the inferred type in this case is `List<Object>`.

Two ways to make a `List<String>` intent clear:

~~~java
List<String> names = Collections.emptyList();
var names2 = Collections.<String>emptyList();
~~~

Meanwhile, `Collections.singletonList("An")` has a `String` argument, providing the evidence needed to infer a `List<String>` result even when `var` is on the left.

**Careful:** `Collections.emptyList()` and `List.of(...)` return lists that do not support adding/removing elements per their API; this property comes from the list-creating method, **not from `var`**. `List<String>` describes the element type and API, without promising that the list is mutable.

### Methods Declared to Return `Object`

~~~java
static Object loadText() {
    return "Java";
}

// Inside a method:
var value = loadText();        // Object, even though the actual object is String
// value.length();             // Compile error: Object has no length()
String text = (String) value;  // Explicit cast; safe only when the actual class matches
~~~

If an API always returns `String`, updating its signature to `String loadText()` when consistent with the contract makes calling code much easier to read. Avoid casting merely to compensate for an overly broad return-type contract, unless the API genuinely requires a broad type and you handle cast safety properly.

## 7. `var` Does Not Alter Generic Rules or Mutability

With `var names = asInterface();`, the `String` type argument is preserved. Hence:

~~~java
var names = asInterface(); // List<String>
names.add("Mai");         // Valid for the ArrayList returned in the example
// names.add(123);        // Compile error: Integer is incompatible with String
~~~

`var` does not skip generic type checking and does not replace `List<String>` with an "arbitrary list".

Similarly, `final var names = asInterface();` has static type `List<String>` while forbidding **reassigning the `names` variable**. It does not prevent `names.add("Mai")` if the underlying object allows mutation. `final` and `var` address two separate concerns: locking reassignment and static type inference.

For a method returning the `List<String>` interface, the interface itself does not determine whether the list is mutable. One method might return a mutable `ArrayList`; another might return an unmodifiable `List.of(...)`. Do not rely on `var` variable naming to deduce mutability.

## 8. Choosing Explicit Types vs. `var` in Real-World Code

| Situation | What to write? | Reason |
| --- | --- | --- |
| `loadNames()` returns `List<String>` and context is clear | `var names = loadNames();` | Concise, while preserving the `List<String>` contract |
| Readers cannot guess the return type from the method name | `List<String> names = loadNames();` | Makes the API visible right at the declaration |
| Intentionally programming to the interface even though factory returns `ArrayList` | `List<String> names = asConcrete();` | Explicitly documents interface dependency |
| Genuinely need `ArrayList`-specific methods and API returns `ArrayList` | `var buffer = asConcrete();` | Accurately infers the concrete type |
| Calling a generic factory without enough info for `T` | `List<String> names = Collections.emptyList();` | Keeps the desired element type explicit |
| Want a reference variable assigned only once | `final var names = loadNames();` | Does not alter inferred type, yet blocks reassignment |

**Practical rule:** When reading `var x = service.method();`, check **the return signature of `method()` on the static type of `service`**. If it is a generic method, also check type-argument inference rules at the call. If the type is not easy to guess and affects how the variable is used, writing an explicit type is a good choice.

Method signatures must always declare a valid return type; `var` cannot be used as a method return type. It is a type-inference mechanism for variable declaration sites supported by Java, especially local variables with initializer expressions.

## 9. Self-Check Exercise

Assume the following methods are declared as shown (each signature inside an appropriate class):

~~~java
static java.util.List<String> api() {
    return new java.util.ArrayList<>();
}

static java.util.ArrayList<String> concreteApi() {
    return new java.util.ArrayList<>();
}

static Object genericApi() {
    return "Hello";
}
~~~

Inside another method, consider:

~~~java
var a = api();
var b = concreteApi();
var c = genericApi();

// a.ensureCapacity(10);
// b.ensureCapacity(10);
// c.length();
~~~

**Questions:** What are the static types of `a`, `b`, and `c`, respectively? Which of the last three method call lines would compile if uncommented? How might the actual runtime types differ from the static types?

**Answers:**

1. `a` is `List<String>`, even though `api()` returns an `ArrayList` object. You cannot call `a.ensureCapacity(10)` because `List` does not declare that method.
2. `b` is `ArrayList<String>`, so `b.ensureCapacity(10)` is valid.
3. `c` is `Object`, even though it actually holds a `String`. You cannot call `c.length()` because `Object` has no `length()` method.
4. All three objects can have concrete runtime classes different from their static types: `a` and `b` are actually `ArrayList`; `c` is `String`. The static type is what Java uses to check the calls in the example.

## 10. Things to Remember

- **`var` takes the compile-time type of the expression.** For ordinary method calls, that type ties to the return signature selected at the call site.
- **Method declares an interface** → `var` variable normally gets the interface type, even if the actual object is a concrete class.
- **Method declares a concrete class** → `var` variable gets the concrete class type, unless special generic rules alter the result.
- **With generics**, the expression's type also depends on type-argument inference and call context; `var` does not supply a target type like `List<String> names = ...`.
- **Static type differs from runtime class**; `getClass()` does not make additional methods available on the variable's static type.

References: [Java Language Specification — Local Variable Declarations (§14.4)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.4) and [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286).
