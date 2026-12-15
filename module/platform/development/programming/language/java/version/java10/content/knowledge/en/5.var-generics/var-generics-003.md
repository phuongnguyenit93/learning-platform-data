# When Diamond Lacks Information to Infer the Desired Element Type

**Topic:** `var` and generics in Java 10 and later. This lesson explains why `var list = new ArrayList<>();` can produce a different result from `List<String> list = new ArrayList<>();`, how to detect the inferred type, and how to supply sufficient information when a specific element type is required. These rules still apply in modern Java; the complete programs are written with syntax that runs from Java 10 onward and verified on modern JDKs using `--release 10`.

## 1. Diamond (`<>`) and `var` Solve Two Different Parts

The **diamond operator** is the `<>` pair on the generic object creation side, such as `new ArrayList<>()`. Java has supported diamond since Java 7; the compiler attempts to infer the type arguments inside `<>` from the expression context and available constraints.

**`var`** (local-variable type inference, Java 10+) sits on the **left-hand side** of a declaration. It lets the compiler take the variable's type from the initializer expression instead of requiring the author to repeat the explicit type.

The two features can be combined:

~~~java
var items = new ArrayList<>();
~~~

However, on this line, **`var` does not tell the compiler that the intended element is `String`, `Integer`, or another type**. At the same time, `new ArrayList<>()` has no constructor arguments carrying element type information. Because `ArrayList<E>` has a default type bound of `Object`, the inferred type is **`ArrayList<Object>`**.

Compare the following three declarations:

~~~java
List<String> first = new ArrayList<>();    // variable type: List<String>
var second = new ArrayList<String>();      // variable type: ArrayList<String>
var third = new ArrayList<>();             // variable type: ArrayList<Object>
~~~

*The lines above are illustrative snippets; assume `java.util.List` and `java.util.ArrayList` are imported.*

In `first`, the **target type** `List<String>` on the left propagates the `String` constraint to the initializer expression; diamond can infer `E = String`. In `second`, the type argument `String` is provided directly to the constructor, so `var` infers `ArrayList<String>`. In `third`, the required element type information is missing, so `E` becomes `Object`.

The key point: **the compiler infers types when processing the declaration**, without waiting for `add(...)` statements that appear afterward to guess intent.

## 2. Why Is `var list = new ArrayList<>()` Usually Not `List<String>`?

Suppose you want to create a list that holds only usernames:

~~~java
var names = new ArrayList<>();
names.add("An");
names.add("Binh");
names.add(42); // STILL compiles: names is ArrayList<Object>
~~~

`add` calls after the declaration do not cause the `ArrayList<Object>` type to change. Since both `String` and `Integer` are `Object`, all three calls are valid. If this holds username data, the compiler no longer helps prevent adding the wrong data type as expected.

When retrieving elements:

~~~java
var names = new ArrayList<>();
names.add("An");
// String name = names.get(0); // ERROR: get(0) has type Object
Object value = names.get(0);  // valid
~~~

`names.get(0)` has a **static type** of `Object`. Even though the actual value at index 0 is a string, that does not turn the entire list into `List<String>`.

A method accepting `List<String>` also cannot accept `ArrayList<Object>`:

~~~java
static void requireStrings(List<String> strings) {
    System.out.println(strings.size());
}

// ...
var names = new ArrayList<>();
names.add("An");
// requireStrings(names); // ERROR: ArrayList<Object> is not List<String>
~~~

These are **illustrative snippets**, not complete programs. Java generics are **invariant** with respect to type arguments: `List<Object>` is not automatically a `List<String>`, just as `List<String>` is not automatically a `List<Object>`.

Therefore, when `String` is actually needed, fix it at the **source of the type constraint**, rather than casting after the list has already been created.

## 3. Ways to Supply Sufficient Information to Diamond

### Approach 1 — Declare an explicit target type

~~~java
List<String> names = new ArrayList<>();
names.add("An");
// names.add(42); // ERROR: only accepts String
~~~

The left-hand side `List<String>` clearly states the desired element type while encouraging programming against the `List` interface. Diamond infers `String` from this target type. Choose this approach when the API or data structure needs to express the type explicitly.

### Approach 2 — Keep `var` while writing the type argument in the constructor

~~~java
var names = new ArrayList<String>();
names.add("An");
// names.add(42); // ERROR: only accepts String
~~~

The inferred type of `names` is **`ArrayList<String>`**, because the constructor already supplies `String`. This is often the most direct way to create an empty, mutable collection while keeping `var`.

Similarly for a map:

~~~java
var scores = new HashMap<String, Integer>();
scores.put("Java", 10);
// scores.put("Java", "ten"); // ERROR: value must be Integer
~~~

Conversely, `var scores = new HashMap<>();` without other constraints will infer **`HashMap<Object, Object>`**.

### Approach 3 — Pass typed data into the constructor

~~~java
var names = new ArrayList<>(List.of("An", "Binh"));
names.add("Chi");
// names.add(42); // ERROR: elements must be String
~~~

Here `List.of("An", "Binh")` has type `List<String>`. The `ArrayList` constructor accepts `Collection<? extends E>`, so the compiler receives enough information to infer `E = String`. The variable's type is **`ArrayList<String>`**.

Note: `List.of(...)` creates a list that **does not allow adding/removing elements**. In the example, `new ArrayList<>(...)` creates a mutable copy; hence `names.add("Chi")` is valid. If only an unmodifiable list is needed, you can write `var names = List.of("An", "Binh");` to obtain `List<String>` without needing `ArrayList` or diamond.

### Approach 4 — Use a type witness when the data source is empty

No initial elements to infer `String`? You can supply a type argument to the factory method:

~~~java
var names = new ArrayList<>(List.<String>of());
names.add("An"); // valid: ArrayList<String>
~~~

`List.<String>of()` creates an empty `List<String>`. The constructor receives a collection with a clear type and infers `ArrayList<String>`. For an ordinary empty collection, `var names = new ArrayList<String>();` is usually shorter and easier to read; a *type witness* is useful when you need to preserve construction from an empty generic source.

## 4. Inference Context Comparison Table

| Declaration Code | Static Type of Variable | Source of Type Information |
| --- | --- | --- |
| `var a = new ArrayList<>();` | `ArrayList<Object>` | No element constraints; uses default bound |
| `List<String> a = new ArrayList<>();` | `List<String>` | Target type from the left-hand side |
| `var a = new ArrayList<String>();` | `ArrayList<String>` | Explicit type argument on the constructor |
| `var a = new ArrayList<>(List.of("a", "b"));` | `ArrayList<String>` | Type of input data to the constructor |
| `var a = new ArrayList<>(List.<String>of());` | `ArrayList<String>` | Type witness of the empty factory |
| `var a = List.of("a", "b");` | `List<String>` | Type inferred from factory arguments; no diamond |
| `var m = new HashMap<>();` | `HashMap<Object, Object>` | No constraints for key/value |
| `var m = new HashMap<String, Integer>();` | `HashMap<String, Integer>` | Two explicit type arguments |

*The expressions in the table assume `java.util.*` or the mentioned classes are imported; each row is an independent declaration.*

The `Object` rule here applies to type parameters **without additional bounds**, such as `E` in `ArrayList<E>`. Do not generalize this into "every diamond without data infers `Object`": for a generic class with a different type bound, the result can be that bound. Section 7 gives an example.

## 5. Complete Practice Program, Compilable from Java 10 Onward

Save the code into a file **`DiamondInferenceDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;

public class DiamondInferenceDemo {
    static void requireStrings(List<String> strings) {
        System.out.println("first-upper=" +
                strings.get(0).toUpperCase(Locale.ROOT));
    }

    public static void main(String[] args) {
        // No info for E: infers ArrayList<Object>.
        var loose = new ArrayList<>();
        loose.add("Java");
        loose.add(10);
        System.out.println("loose=" + loose);

        // Target type List<String> available for diamond.
        List<String> fromTarget = new ArrayList<>();
        fromTarget.add("java");
        requireStrings(fromTarget);

        // Type argument directly in constructor.
        var explicit = new ArrayList<String>();
        explicit.add("Generics");
        requireStrings(explicit);

        // Constructor receives Collection typed with String.
        var fromArgument = new ArrayList<>(List.of("An", "Binh"));
        fromArgument.add("Chi");
        requireStrings(fromArgument);
        System.out.println("fromArgument=" + fromArgument);

        // Empty source, yet type witness still supplies String.
        var emptyTyped = new ArrayList<>(List.<String>of());
        emptyTyped.add("Typed");
        requireStrings(emptyTyped);

        // For a map, supply both type arguments when creating empty.
        var scores = new HashMap<String, Integer>();
        scores.put("Java", 10);
        System.out.println("score=" + scores.get("Java"));
    }
}
~~~

Compile and run using a JDK that supports Java 10 source mode:

~~~bash
javac --release 10 DiamondInferenceDemo.java
java DiamondInferenceDemo
~~~

Standard output:

~~~text
loose=[Java, 10]
first-upper=JAVA
first-upper=GENERICS
first-upper=AN
fromArgument=[An, Binh, Chi]
first-upper=TYPED
score=10
~~~

The command `javac --release 10` requires a recent enough JDK that still supports this compilation target; if the project compiles directly with Java 17+, simply run `javac DiamondInferenceDemo.java`. The source code does not use Java features newer than Java 10.

Observe two aspects:

1. `loose` accepts two different element types, because `E` was inferred as `Object` on the declaration line.
2. `fromTarget`, `explicit`, `fromArgument`, and `emptyTyped` all have `String` elements; therefore they can all be passed to `requireStrings(List<String>)` without casting.

The program uses `Locale.ROOT` to make uppercasing in the example unambiguous, avoiding dependence on the running machine's default locale.

## 6. Intentional Error Example to Identify the Inferred Type

The snippet below **does not compile**; do not merge it into the running program. Assume `ArrayList` and `List` are imported:

~~~java
static void requireStrings(List<String> values) {}

static void demonstrate() {
    var values = new ArrayList<>();  // ArrayList<Object>
    values.add("a");

    requireStrings(values);          // ERROR: not List<String>
    String item = values.get(0);     // ERROR: get(0) returns Object
}
~~~

Two independent illustrative errors:

- `requireStrings(values)` needs `List<String>`, but the variable `values` has type `ArrayList<Object>`. Adding a string at runtime does not change the generic signature.
- `String item = values.get(0)` needs a `String`, but `get` has return type `Object` according to the `ArrayList<Object>` declaration.

**Fix the root cause:** change the declaration line to `var values = new ArrayList<String>();` or `List<String> values = new ArrayList<>();`. Then both statements become valid. Do not use raw casts, the raw `ArrayList` type, or `@SuppressWarnings` to hide the error: they weaken type checking and can shift errors to runtime.

### How to read compiler diagnostics

When you see an error like:

~~~text
incompatible types: ArrayList<Object> cannot be converted to List<String>
~~~

go back to the **initializer line** to find the element type the compiler inferred. Do not inspect only the elements that were `add`ed or assume `<>` automatically means the type the author intended.

## 7. Diamond Also Depends on Other Type Bounds

The previous examples mainly examined `ArrayList<E>` or `HashMap<K,V>`, where type parameters have no specific bound beyond `Object`. A class with a bound `T extends Number` creates a different situation.

Save as **`BoundedInferenceDemo.java`**:

~~~java
public class BoundedInferenceDemo {
    static class NumberBox<T extends Number> {
        private T value;

        void put(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    public static void main(String[] args) {
        var box = new NumberBox<>();
        NumberBox<Number> verified = box;
        verified.put(2.5);
        System.out.println("bound=" + box.get());
    }
}
~~~

Run:

~~~bash
javac --release 10 BoundedInferenceDemo.java
java BoundedInferenceDemo
~~~

Stdout:

~~~text
bound=2.5
~~~

`NumberBox<T>` requires `T extends Number`. When no other information is present, the diamond in `new NumberBox<>()` can infer **`NumberBox<Number>`**, not `NumberBox<Object>`; the assignment `NumberBox<Number> verified = box;` in the program confirms that type. The example emphasizes that the inference result depends on the **set of type constraints**, not solely on the presence or absence of `var`.

## 8. Checklist for Handling Real-World Code

When encountering a line `var x = new SomeGenericClass<>();`, check in order:

1. **What is the expected element/key/value type?** For example, `String`, `Integer`, `Map<String, List<Integer>>`.
2. **Does the constructor have arguments carrying generic information?** If it is just `<>` and a no-arg constructor, there is usually insufficient basis to determine the desired type.
3. **Is there an explicit target type?** `var` does not carry `List<String>` or `Map<String, Integer>` into the right-hand side; an explicit type declaration can.
4. **Is the actual static type compatible with subsequent APIs?** If it needs to be passed to `List<String>` or elements need to be retrieved as `String`, ensure the generic type is `String` right on the declaration line.
5. **Does the solution preserve the right collection semantics?** `List.of(...)` creates an unmodifiable list; `new ArrayList<>(...)` creates a mutable copy. Choose according to intent, not merely so the compiler can infer a type.

In most cases, pick one of two unambiguous patterns:

~~~java
List<String> names = new ArrayList<>();
// Or:
var names = new ArrayList<String>();
~~~

If the input data already has a clear type, then `var names = new ArrayList<>(existingNames);` is also reasonable, provided `existingNames` has the desired element type.

**Do not use `getClass()` to check generic type arguments:** due to *type erasure*, arguments like `String` or `Object` are normally not preserved as parameterized info on the runtime `Class`. To verify type inference, use compile-time checking, method signatures, source declarations, and assignability; do not rely on the runtime class of `ArrayList`.

## 9. Common Mistakes and Self-Check

| Situation | Consequence | How to Fix |
| --- | --- | --- |
| `var names = new ArrayList<>();` and expecting `names` to be `List<String>` | Actually infers `ArrayList<Object>` | Write `new ArrayList<String>()` or declare `List<String>` on the left |
| Adding `names.add("An")` and thinking the compiler will change the type | Inference does not re-run after declaration | Provide the right type directly in the initializer |
| `var map = new HashMap<>();` and expecting `String` key, `Integer` value | Infers `HashMap<Object,Object>` | Write `new HashMap<String,Integer>()` or `Map<String,Integer> map = new HashMap<>()` |
| Casting `(List<String>)` from a list with the wrong generic type | Risk of runtime error and loss of type safety | Fix the original declaration, verify the real data type |
| Using `List.of(...)` and then calling `add(...)` | `UnsupportedOperationException` because the list does not support add/remove | Copy into `new ArrayList<>(List.of(...))` if modification is needed |
| Believing every `new Type<>()` without arguments always yields `Object` | Ignores bounds like `T extends Number` and target typing context | Consider all bounds, constructor arguments, and target typing |

**Self-check questions:**

1. With `var result = new ArrayList<>();`, what is the type of `result`, and why does adding `result.add("Java")` not turn that type into `ArrayList<String>`?
2. Why does `List<String> result = new ArrayList<>();` allow `result.get(0)` to have type `String`?
3. Name two ways to create an empty `ArrayList<String>` that can have elements added, one of which still uses `var`.
4. With `var result = new ArrayList<>(List.of(1, 2, 3));`, where is the element type inferred from?
5. Why does `var box = new NumberBox<>();` in the `T extends Number` example not infer `NumberBox<Object>`?

**Answers:** (1) `ArrayList<Object>`, because inference happens at declaration and does not rely on subsequent `add` calls; (2) the target type propagates the `String` constraint to diamond; (3) `List<String> result = new ArrayList<>();` and `var result = new ArrayList<String>();`; (4) from the `List<Integer>` that `List.of(1, 2, 3)` passes to the constructor; (5) `Object` does not satisfy the `T extends Number` constraint, so the `Number` bound determines this under-constrained case.
