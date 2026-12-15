# Diamond in Java: Class Type Parameters vs. Constructor Type Parameters

## 1. Why Distinguish Two Kinds of Type Parameters?

In Java, a **generic class** (a class with type parameters) and a **generic constructor** (a constructor with its own type parameters) are two independent concepts. They can appear together in the same class, but each type parameter has its **own declaration site, scope, and purpose**.

- A **class type parameter** is declared right after the class name: `class Box<T>`. It describes the data type associated with an instance of that class, such as `Box<String>`.
- A **constructor type parameter** is declared right before the constructor name: `<U> Box(U input)`. It belongs exclusively to that constructor invocation and does not automatically become a class type parameter.
- The **diamond operator** `<>` in `new Box<>(...)` asks the compiler to **infer the class's type parameters**. If the constructor also declares its own type parameter, the compiler can **infer the constructor type parameter independently** from the arguments.
- `T` and `U` are merely conventional names for *type variables*. These names are not runtime values; `T` is commonly written for a class's type, while `U` indicates an independent constructor type.

Diamond was introduced in Java 7 and remains a frequently used syntax in modern Java, including Java 17+. This lesson focuses on how it interacts with **class** type parameters and **constructor** type parameters.

## 2. Terminology: Type Parameter and Type Argument

Consider the declaration:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

- `T` in `class Box<T>` is a **type parameter**: a type parameter declared by the class.
- `String` in `Box<String>` is a **type argument**: a concrete type passed when using the class.
- `new Box<String>("hello")` explicitly specifies the type argument `String`.
- `new Box<>("hello")` uses diamond: the programmer does not repeat `String` on the `new` side, and the compiler must infer the corresponding type.
- `Box(T value)` uses `T` from the class. This constructor **does not declare a new type parameter**, because there is no `<U>` before the name `Box`.

Example:

```java
Box<String> text = new Box<>("hello");
Box<Integer> number = new Box<>(42);

String first = text.get();      // type-checked at compile time
Integer second = number.get();  // no manual cast needed
```

In the two calls above, `T` for the first object is `String`, and for the second object is `Integer`. Diamond only replaces writing type arguments on the right-hand side; **it does not remove type constraints**.

**Distinction:** `Box<String>` is a *parameterized type* (a type with an applied type argument); `Box<T>` is an expression using the type parameter within the class declaration's scope.

## 3. Class Type Parameters: `class Box<T>`

The type parameter `T` is declared on the class and used in class-scoped members, such as instance fields, parameter types, return types of instance methods, and constructors.

```java
final class Repository<T> {
    private T current;

    Repository(T initial) { // uses the class's T; this constructor is not independently generic
        current = initial;
    }

    T get() {
        return current;
    }

    void set(T replacement) {
        current = replacement;
    }
}
```

```java
Repository<String> names = new Repository<>("Lan");
names.set("Minh");
String value = names.get();

// names.set(100); // compile error: expects String, cannot pass int/Integer
```

With `Repository<String>`, the compiler binds operations using `T` to `String`. **Primitive type arguments cannot be declared**, such as `Repository<int>`; use the wrapper `Integer` or other reference types.

A class type parameter can also have a *bound*:

```java
class NumericBox<T extends Number> {
    private final T number;

    NumericBox(T number) {
        this.number = number;
    }

    double valueAsDouble() {
        return number.doubleValue();
    }
}
```

```java
NumericBox<Integer> a = new NumericBox<>(42);
NumericBox<Double> b = new NumericBox<>(3.5);

// NumericBox<String> invalid = new NumericBox<>("abc");
// Error: String does not satisfy the bound T extends Number.
```

Inside a generic class, `T` **cannot be used directly in a static context** such as `static T shared;`, because a static member is shared across all parameterized instantiations. A static method can **declare its own type parameter** (for example `static <U> U identity(U value)`), but that `U` is not the class's `T`.

## 4. A Constructor's Own Type Parameter: `<U> Box(...)`

A constructor can declare its own type parameter right **before the constructor name**; if there is a modifier such as `public`, the modifier precedes the type parameter list.

```java
final class Parcel<T> {
    private final T value;
    private final String tag;

    public <U extends CharSequence> Parcel(T value, U tag) {
        this.value = value;
        this.tag = tag.toString();
    }

    public T value() {
        return value;
    }

    public String tag() {
        return tag;
    }
}
```

Here there are two independent type variables:

| Type variable | Declaration site | Purpose and scope |
| --- | --- | --- |
| `T` | `class Parcel<T>` | Data type of `value`, used for instance fields and methods of the class |
| `U` | `<U extends CharSequence> Parcel(...)` | Type of the `tag` argument during the **constructor call**, bounded by `CharSequence` |
| `String` / `Integer` | At usage `Parcel<String>`, `Parcel<Integer>` | Concrete type arguments applied to `T` |
| `String` / `StringBuilder` | Inferred from the `tag` argument at constructor call | Possible type arguments applied to `U` |

`<U extends CharSequence>` requires the `tag` argument to belong to a type implementing `CharSequence`, so inside the constructor you can call `toString()` and corresponding operations. However, `U` **does not exist as a class type parameter** outside the constructor's scope: you cannot declare a class-level field `private U other;` just because the constructor declared `U`.

Visualizing the meaning:

```java
Parcel<Integer> p1 = new Parcel<>(42, "id");
Parcel<String> p2 = new Parcel<>("book", new StringBuilder("v2"));
```

- For `p1`, the **class type parameter** `T` is inferred/fixed as `Integer`; the **constructor type parameter** `U` is inferred as compatible with `String`.
- For `p2`, `T` is `String`; `U` is inferred as compatible with `StringBuilder`.
- `U` does not have to match `T`. A constructor can read auxiliary data of a different type from the data stored by the object.
- A **non-generic constructor** that simply uses `T` from the class (like `Box(T value)`) still works with diamond; **not every constructor of a generic class is a generic constructor**.

### 4.1. Non-generic classes can still have generic constructors

A generic constructor **does not require its enclosing class to be generic**:

```java
final class Printer {
    private final String text;

    public <U> Printer(U item) {
        text = String.valueOf(item);
    }

    public String text() {
        return text;
    }
}
```

```java
Printer one = new Printer(99);        // U is inferred as compatible with Integer
Printer two = new Printer("hello");   // U is inferred as compatible with String
```

`Printer` has no class-level type parameters, so there is nowhere to write `new Printer<>()`. Yet its constructor has `<U>`, and the compiler still infers `U` from the passed argument. This demonstrates that **generic constructors** and **diamond** are two distinct mechanisms.

### 4.2. Bounded constructor type parameters

You can place a separate bound on a constructor type parameter:

```java
final class Measurement<T> {
    private final T id;
    private final double magnitude;

    public <U extends Number> Measurement(T id, U reading) {
        this.id = id;
        this.magnitude = reading.doubleValue();
    }
}
```

```java
Measurement<String> ok = new Measurement<>("A1", 12.5);

// Measurement<String> invalid = new Measurement<>("A1", "12.5");
// Error: String does not satisfy U extends Number.
```

Here `T` is `String` from `Measurement<String>`, while `U` must belong to the `Number` hierarchy per the constructor declaration. Diamond cannot bypass these type constraints.

## 5. How Does Diamond Infer the Class Type?

### 5.1. Looking at the assignment's target type

```java
List<String> names = new ArrayList<>();
Map<String, Integer> counts = new HashMap<>();
Parcel<Number> parcel = new Parcel<>(3.5, "decimal");
```

With `List<String> names = new ArrayList<>();`, the target type from the left-hand side tells the compiler that the type argument `E` of `ArrayList<E>` must match `String`. Thus you can write `new ArrayList<>()` instead of repeating `new ArrayList<String>()`.

With `Parcel<Number> parcel = new Parcel<>(3.5, "decimal");`:

- The target type contributes the constraint `T = Number` for class `Parcel<T>`.
- The argument `3.5` (boxed to `Double`) is compatible with parameter `T` being `Number`.
- The argument `"decimal"` is used to infer the constructor's type parameter `U`; it satisfies `CharSequence`.
- The static type of `parcel.value()` is `Number`, not automatically `Double` just because the passed value was 3.5.

The compiler combines **target type context**, **constructor arguments**, **type bounds**, and Java's inference rules. There is no simplistic rule that diamond "always takes the type from the first argument" or "always takes the type from the left-hand side".

### 5.2. Why can `var` change inference?

`var` (available since Java 10 and still used today) asks the compiler to infer the local variable's type from the **initializer expression**. It does not supply a specific target type like `List<String>`.

```java
List<String> typed = new ArrayList<>(); // E is String
var inferred = new ArrayList<>();       // E is Object in this example

typed.add("Lan");
inferred.add("Lan");
inferred.add(42);                      // valid: List<Object>

// List<String> other = inferred;       // error: ArrayList<Object> is not List<String>
```

With `new ArrayList<>()` having no arguments constraining `E` and no target type specifying the element type, the compiler can infer `Object`. By contrast:

```java
var value = new Box<>(42); // class T inferred as Integer from argument 42
```

The goal is not to avoid `var`, but **not to assume diamond always infers the intended business type when context lacks sufficient information**. When an exact type is needed, write the target type or type arguments explicitly.

### 5.3. Type inference in method calls and `return`

Beyond assignments, other target typing contexts also enable type inference:

```java
static List<String> emptyNames() {
    return new ArrayList<>();
}

static void useStrings(List<String> names) {
    System.out.println(names.size());
}

// When called inside a method:
useStrings(new ArrayList<>());
```

This is standard Java 17+ behavior; certain target-type inference cases were expanded across Java versions. The key lesson is to **evaluate types from the context at the compilation site**, not from what the program later does with the object.

## 6. How to Write Constructor Type Arguments Explicitly

When a generic constructor declares `<U>`, the compiler can usually infer `U`, so the most common style remains:

```java
Parcel<Integer> parcel = new Parcel<>(7, "tag");
```

When you need to specify the **constructor's type argument explicitly**, the syntactic position is **immediately after the `new` keyword, before the class name**:

```java
Parcel<Integer> explicit = new <String> Parcel<Integer>(7, "tag");
```

How to read it:

- `<String>` **right after `new`** is the type argument for the **constructor's** parameter `U`.
- `<Integer>` **after `Parcel`** is the type argument for the **class's** parameter `T`.
- `7` is the actual argument for the parameter of type `T`; `"tag"` is the argument for `U`.
- The two pairs of angle brackets have **different positions and roles**.

**Critical rule:** In an object creation expression, if you write **explicit constructor type arguments** after `new`, you **must not use diamond for the class's type arguments**.

```java
Parcel<Integer> valid = new <String> Parcel<Integer>(7, "tag");

// Parcel<Integer> invalid = new <String> Parcel<>(7, "tag");
// Compile error: cannot combine explicit constructor type arguments with <>.
```

The reason lies in Java's type inference rules: inferring class type arguments can interact with constraints on constructor type arguments; Java grammar/semantics forbid that combination. In normal code, **letting the compiler infer both** via `new Parcel<>(7, "tag")` is concise, clear, and preserves type safety.

Do not confuse `new <String> Parcel<Integer>(...)` with `new Parcel<String>(...)`: both contain `String`, but in **different positions**, so they bind to **different type parameter lists**.

## 7. Complete Java 17+ Program and Output

Here is a program demonstrating at once: class type parameter `T`, constructor type parameter `U`, diamond, a generic constructor in a non-generic class, and explicit constructor type arguments.

Save as **`DiamondConstructorDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class DiamondConstructorDemo {

    static final class Parcel<T> {
        private final T value;
        private final String tag;

        public <U extends CharSequence> Parcel(T value, U tag) {
            this.value = value;
            this.tag = tag.toString();
        }

        public T value() {
            return value;
        }

        public String tag() {
            return tag;
        }
    }

    static final class Printer {
        private final String text;

        public <U> Printer(U item) {
            this.text = String.valueOf(item);
        }

        public String text() {
            return text;
        }
    }

    public static void main(String[] args) {
        Parcel<Integer> a = new Parcel<>(42, "id");
        Parcel<String> b = new Parcel<>("book", new StringBuilder("v2"));
        Parcel<Number> c = new Parcel<>(3.5, "decimal");

        Parcel<Integer> explicit =
                new <String> Parcel<Integer>(7, "tag");

        Printer p = new Printer(99);
        List<String> names = new ArrayList<>();
        names.add("Lan");

        System.out.println(a.value() + ":" + a.tag());
        System.out.println(b.value() + ":" + b.tag());
        System.out.println(c.value() + ":" + c.tag());
        System.out.println(explicit.value() + ":" + explicit.tag());
        System.out.println("printer=" + p.text());
        System.out.println("name=" + names.get(0));
    }
}
```

Run with JDK 17 or newer:

```bash
javac DiamondConstructorDemo.java
java DiamondConstructorDemo
```

**Exact stdout:**

```text
42:id
book:v2
3.5:decimal
7:tag
printer=99
name=Lan
```

Output explanation:

1. `a`: class type `T = Integer`, constructor receives `tag` of type `String` satisfying `U extends CharSequence`.
2. `b`: class type `T = String`, `tag` argument uses `StringBuilder`, still valid because `StringBuilder implements CharSequence`.
3. `c`: target type `Parcel<Number>` helps select `T = Number`; `Double` from 3.5 is compatible with `Number`.
4. `explicit`: explicitly specifies both type arguments, `U = String` right after `new` and `T = Integer` after `Parcel`.
5. `Printer`: non-generic class with generic constructor; `U` is inferred from `99`.
6. `ArrayList<>`: type argument `String` comes from the target variable `List<String>`.

This program uses the exact API forms and syntax still supported in modern Java; no external dependencies or libraries outside the JDK are needed.

## 8. Type Parameter Scope and Type Safety

### 8.1. Class type parameters outlive a single constructor call

A class's type parameter `T` can appear in the signatures of fields, constructors, and instance methods:

```java
final class Holder<T> {
    private final T item;

    Holder(T item) {
        this.item = item;
    }

    T get() {
        return item;
    }
}
```

`Holder<String>` guarantees `get()` has static type `String`. Conversely, a constructor's type parameter `U` belongs only to **that constructor declaration's scope**; it does not turn a regular class into `Holder<U>` or give a class field the type `U`.

Do not write `<T>` again before the constructor name unless you **genuinely intend to declare a new type parameter**: reusing the class's type parameter name shadows the outer name and makes the API confusing. Using `U` or `V` for additional type parameters helps readers tell them apart.

### 8.2. Generic types are invariant

The two types `Holder<String>` and `Holder<Object>` have no direct inheritance relationship merely because `String extends Object`:

```java
Holder<String> strings = new Holder<>("hello");

// Holder<Object> objects = strings; // compile error: generic invariance
```

Diamond does not change that invariance. When designing an API that accepts multiple types, use bounded wildcards (`? extends T` or `? super T`) appropriately; do not cast blindly to bypass compile errors.

### 8.3. Generics undergo type erasure at runtime

Java generics check type safety primarily at **compile time**. Type argument information does not create a distinct runtime class for each `T`:

```java
System.out.println(
        new ArrayList<String>().getClass()
        == new ArrayList<Integer>().getClass()); // true
```

Therefore:

- `<>` **does not create a new kind of runtime object**. It is syntax supporting compile-time type inference.
- You cannot check an object using `instanceof ArrayList<String>` because a type with a concrete type argument is not reifiable for such a runtime check. When a runtime check is needed, you can use a reifiable type like `ArrayList<?>` and then validate contents per the API contract.
- A generic constructor also does not store the "inferred type `U`" as a runtime value to query directly.

## 9. Common Mistakes When Using Diamond and Constructors

### Mistake 1: Confusing `new Box()` with `new Box<>()`

```java
List<String> safe = new ArrayList<>();

// List<String> raw = new ArrayList(); // raw type, may trigger unchecked warning
```

`new ArrayList()` uses a **raw type**; type arguments are omitted at the call, which can trigger warnings from `javac -Xlint:rawtypes,unchecked` and weakens type checking. `new ArrayList<>()` requests type inference and preserves context-appropriate generic checking.

### Mistake 2: Thinking a generic constructor must be defined on a generic class

```java
final class Report {
    public <U> Report(U source) {
        System.out.println(source);
    }
}

Report report = new Report(42);
```

Valid. `Report` is not a generic class; `U` is only a constructor type parameter. Because the class has no type parameters, **do not write** `new Report<>()`.

### Mistake 3: Writing diamond at a type declaration or trying to use it with explicit constructor type arguments

```java
// class Box<> { }                         // wrong: generic declaration requires type parameter name
// Parcel<Integer> p = new <String> Parcel<>(7, "tag"); // wrong: cannot combine
```

In a class declaration, use `class Box<T>`. In object creation, use `new Box<>(...)` when you want the compiler to infer class type arguments.

### Mistake 4: Mistaking a type parameter name for a concrete type name

`<T>` and `<U>` in declarations are **type variables**, not references to Java classes named `T` or `U`. Meanwhile, `<String>` and `<Integer>` in usage expressions are **type arguments**.

Renaming a type parameter from `T` to `E` throughout its declaration scope does not change type semantics, provided there are no name collisions.

### Mistake 5: Thinking constructor type `U` must match class type `T`

In `Parcel<T>`, the constructor takes `(T value, U tag)` and constrains `U extends CharSequence`; `Parcel<Integer>` can perfectly well take a `"tag"` string. The two type parameters play independent roles.

### Mistake 6: Missing inference context when using diamond

`var list = new ArrayList<>();` does not automatically know you intend to store `String`. If you want a list of strings, write `List<String> list = new ArrayList<>();` or supply a concrete type like `new ArrayList<String>()`.

### Mistake 7: Assuming the compiler permits every syntactic combination

`new <String> Parcel<Integer>(7, "tag")` is valid for a generic constructor; `new <String> Parcel<>(7, "tag")` is invalid. This is a compile-time error due to Java's language rules, not an IDE-specific limitation.

### Mistake 8: Thinking diamond infers types from code executed later

Inference takes place at the **instantiation expression**, using target type, arguments, and relevant bounds. Statements executed after `new` do not alter the type already inferred for the newly created object.

## 10. Exercises and Answers

**Exercise 1.** In `class Pair<K,V>`, what kinds of type parameters appear in `Pair<String,Integer> p = new Pair<>("age", 20);`?  
**Answer:** `K` and `V` are **both class type parameters of `Pair`**; `String` and `Integer` are class type arguments. Unless the constructor declares its own `<U>`, it has no separate type parameter.

**Exercise 2.** Given `class C<T> { <U> C(U value) {} }` and `C<Integer> c = new C<>("hello");`: what does the compiler infer?  
**Answer:** The class's `T` is `Integer` from the target type; the constructor's `U` is inferred as compatible with `String` from `"hello"`. `T` does not need to relate to `U`.

**Exercise 3.** With `Parcel<T>` from the example, how do `new <String> Parcel<Integer>(7, "tag")` and `new Parcel<>(7, "tag")` differ syntactically?  
**Answer:** The first explicitly specifies `U = String` and `T = Integer`. The second lets the compiler infer type arguments from context and arguments; both can instantiate `Parcel<Integer>` in an appropriate context.

**Exercise 4.** Is `new <String> Parcel<>(7, "tag")` valid?  
**Answer:** No. Once explicit constructor type arguments are passed after `new`, `<>` cannot be used for class type arguments in the same expression.

**Exercise 5.** Why does `var items = new ArrayList<>();` not have type `ArrayList<String>` just because `items.add("a")` is called afterward?  
**Answer:** Because inference occurs at `new ArrayList<>()` with no `String` target type context and no constructor argument constraining `E`; the result here is `ArrayList<Object>`. Adding an element later does not change the variable's type.

**Exercise 6.** Can a class without `<T>` declare `public <U> MyClass(U value)`?  
**Answer:** Yes. That is a generic constructor in a non-generic class, where `U` has constructor-only scope.

## 11. Summary and Official References

| Topic | Key rule |
| --- | --- |
| `class Container<T>` | `T` is a class type parameter; used in signatures of instance members and constructors |
| `<U> Container(U input)` | `U` is the constructor's own type parameter, existing only within constructor scope |
| `Container<String> x` | `String` is the concrete type argument for the class's `T` |
| `new Container<>(...)` | `<>` asks to infer class type arguments from context; constructor type arguments (if any) are inferred separately |
| `new <String> Container<Integer>(...)` | `String` is passed to the generic constructor; `Integer` is passed to the generic class |
| `new <String> Container<>(...)` | Invalid: explicit constructor type arguments cannot be combined with diamond |
| `new Container(...)` | Raw type when `Container` is a generic class; avoid because it loses type checking |
| Runtime | Type erasure: diamond/type arguments do not create separate runtime classes per type |

**Takeaway:** **Class type parameters** define an object's type, while **constructor type parameters** describe type information belonging only to the instantiation call. **Diamond** helps the compiler infer **class** type arguments; if the constructor is also generic, its type arguments are resolved independently under the same type-checking system. Use `<>` when context is sufficient, and keep generic declarations clear to benefit from Java's type safety.

Current specification sources:

- [Java Language Specification, `8.8.4 — Generic Constructors](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.8.4).
- [Java Language Specification, `15.9 — Class Instance Creation Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.9).
- [Java Language Specification, `18 — Type Inference](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-18.html).
