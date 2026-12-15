# Nested Records and `static` Context in Modern Java

## 1. Objectives and Version Context

A record is a data-carrying class type in Java: the `record` header declares the *record components*; Java provides the corresponding `private final` component fields, accessors, canonical constructor, `equals`, `hashCode`, and `toString`. Records are well-suited for DTOs, domain values, and intermediate data that require a clear set of components. A record is a `final` class, can declare its own methods, and guarantees only **shallow immutability** if its components hold mutable objects.

**Accurate historical milestone:** Java 14 introduced records as a *preview* feature (JEP 359); in **Java 16**, records became finalized (JEP 395). This lesson uses the stable semantics and syntax of **Java 17 and later**, without preview flags or outdated restrictions from the experimental phase.

A record can be declared in three places:

| Declaration form | Example | Implicitly `static`? | Usage scope |
| --- | --- | --- | --- |
| **Top-level record** | `record Point(int x, int y) {}` | No; `static` is not allowed at the top level | Package-level type name |
| **Member record** inside a class/record/interface | `class Graph { record Edge(int from, int to) {} }` | **Yes** | Member of the enclosing type |
| **Local record** inside a block | `void run() { record Score(int value) {} }` | **Yes** | Only within the block scope |

According to **JLS 8.10**, *every nested record is implicitly static*: this includes both **member records** and **local records**. Even when written inside an instance method, an inner class, or another record, a nested record has no implicit reference to an enclosing class instance.

After this lesson, you will be able to distinguish nested records from inner classes, use member/local records within the proper scope, validly access static members of the enclosing class, pass required instance data explicitly, organize records inside generic classes/interfaces/inner classes, and diagnose compilation errors accurately.

## 2. What Does Implicitly `static` Mean?

For a member record:

```java
class Geometry {
    record Point(int x, int y) {
        int manhattan() {
            return Math.abs(x) + Math.abs(y);
        }
    }
}
```

This is a valid **type declaration**. In code that has access to `Geometry.Point`, we can write:

```java
Geometry.Point p = new Geometry.Point(3, 4);
System.out.println(p.manhattan()); // 7
```

There is no need to instantiate `Geometry`. Adding `static` before `record Point(...)` in the class body is also valid, though **redundant**, because a member record is already static. Similarly, a `record` inside another record is also a static member record.

Keep in mind that `static` here refers to **the nested type and its relationship to an enclosing object**, **not** that only a single record object exists. Each `new Geometry.Point(...)` still creates a new object. Component fields `x` and `y` are the instance state of each `Point`. Only fields declared `static` inside the record body are class variables.

### 2.1. Difference Between a Member Record and a Non-Static Inner Class

```java
class Office {
    private final String name;

    Office(String name) {
        this.name = name;
    }

    class Employee {
        String officeName() {
            return name; // Inner class has an enclosing Office instance.
        }
    }

    record Badge(String id) {
        String display() {
            return id; // Component belongs to Badge itself.
        }
    }
}
```

This snippet only declares types and does not contain `main`.

- `Employee` is an **inner class**: from the outside, it typically must be created using `office.new Employee()`, where `office` is an `Office` instance. It can access `name` of the enclosing instance.
- `Badge` is a **nested member record**: created with `new Office.Badge("E01")` (where accessible). It is **not implicitly tied** to an `Office` instance; `Office`'s `name` is not available inside `Badge`.
- `this` inside an instance method of `Badge` refers to the current `Badge` object. There is no `Office.this` for this record.
- `private` member access between types in the same nest in Java does not automatically create an enclosing object. Having permission to access a member of `Office` is different from having an `Office` instance to access it on.

Therefore, **removing the `static` keyword** from a member record does not turn it into an inner class. A nested record has no non-static version that captures an enclosing instance.

### 2.2. A Nested Record Still Has Its Own Instance Methods

```java
class IdFactory {
    private static final String PREFIX = "ID-";

    record Key(String code) {
        String label() {
            return PREFIX + code.strip();
        }
    }
}
```

`Key.label()` is an **instance** method that uses `Key`'s own `code` component and `IdFactory`'s **static** field `PREFIX`. Both accesses are valid. If `PREFIX` were an instance field of `IdFactory`, `label()` could not refer to `PREFIX` directly like this.

A record can also declare `static` methods of **the record itself**:

```java
record Metric(int count) {
    static final int UNIT = 10;

    int scaled() {
        return count * UNIT;
    }

    static Metric zero() {
        return new Metric(0);
    }
}
```

`scaled()` operates on a `Metric` instance; `zero()` is a static factory. Being `static` as a nested type declaration does not force **every method** inside the record to be static.

## 3. Local Records: Data Structures Used Only Within a Block

A local record is declared **inside a block**, typically a method body, to model a tuple of data for a small algorithm. For example, a result-aggregation step:

```java
void summarize(int bonus) {
    record Score(String student, int points) {
        int finalPoints() {
            return points + 1;
        }
    }

    Score score = new Score("An", bonus);
    System.out.println(score.finalPoints());
}
```

This is **a method that needs to be placed inside a class**. With `bonus = 9`, it prints `10`. The line `new Score("An", bonus)` reads `bonus` directly in the enclosing method and **passes the value into the `points` component**. Inside `Score.finalPoints()`, the code reads `points`, not `bonus` directly.

**Characteristics of a local record:**

1. **Implicitly static**, even when declared inside an instance method.
2. Has no implicit enclosing instance of the class containing the method.
3. **Does not capture local variables** of the enclosing method, even `final` or *effectively final* variables. It also cannot directly reference enclosing method parameters.
4. Cannot directly access instance fields or instance methods of the enclosing class without an explicit object reference.
5. Can use `static` members that are in scope and obey Java access rules.
6. The local record's name is valid only within its block; it does not create a public member type like `Outer.Score`.
7. **Must not specify the `static` modifier** on a local record; even though its static nature is implicit, local declaration grammar does not permit this keyword. It also cannot be declared `public`, `private`, or `protected` like a member class.

Compare with a regular **local class**: a local class can capture an *effectively final* outer variable, whereas a **local record cannot**. This is an important distinction when introducing records into algorithms processing streams, grouping, or sorting.

## 4. Comprehensive Program: Member, Local, Generic, and Inner Classes

**File `NestedRecordsDemo.java`, Java 17+:**

```java
import java.util.Objects;

public class NestedRecordsDemo {
    private static final String PREFIX = "ID-";
    private final String owner;

    NestedRecordsDemo(String owner) {
        this.owner = owner;
    }

    // Member record: implicitly static.
    public record Item(String name, int quantity) {
        public Item {
            name = Objects.requireNonNull(name, "name").strip();
            if (name.isEmpty() || quantity < 0) {
                throw new IllegalArgumentException("invalid item");
            }
        }

        public String label() {
            return PREFIX + name + ":" + quantity;
        }
    }

    private record Audit(String action, int number) {}

    void showLocal(int extra) {
        // Local record: implicitly static even inside an instance method.
        record Score(String student, int points) {
            String display() {
                return student + ":" + points + "@" + PREFIX;
            }
        }

        Score score = new Score("An", extra);
        System.out.println(score);
        System.out.println(score.display());
    }

    // A non-static inner class may still declare a member record.
    public class Session {
        public record Task(String title, int size) {}

        void showTask() {
            System.out.println(new Task("compile", 3));
        }
    }

    // An enclosing generic type does not supply type parameters to a nested record.
    static class Container<T> {
        record Cell<U>(U value) {}
    }

    public static void main(String[] args) {
        NestedRecordsDemo outer = new NestedRecordsDemo("Team");
        Item item = new Item("  Pen  ", 2);

        System.out.println(item);
        System.out.println(item.label());
        System.out.println(outer.owner);
        System.out.println(new Audit("created", 1));

        outer.showLocal(9);
        outer.new Session().showTask();

        Session.Task job = new Session.Task("review", 2);
        System.out.println(job);
        System.out.println(new Container.Cell<String>("ok"));
        System.out.println(Item.class.isRecord());
    }
}
```

Compile using standard Java 17 rules and run:

```bash
javac --release 17 -encoding UTF-8 NestedRecordsDemo.java
java NestedRecordsDemo
```

**Exact stdout:**

```text
Item[name=Pen, quantity=2]
ID-Pen:2
Team
Audit[action=created, number=1]
Score[student=An, points=9]
An:9@ID-
Task[title=compile, size=3]
Task[title=review, size=2]
Cell[value=ok]
true
```

### 4.1. Analysis of Key Mechanisms

- `Item` is a **public member record**. Its instance method `label()` uses the enclosing class's static `PREFIX` and `Item`'s own two components. It does not access `owner`; `owner` belongs to a specific `NestedRecordsDemo` instance.
- `Item`'s compact canonical constructor `public Item { ... }` normalizes the name and validates the quantity. Thus, the name `"  Pen  "` is stored as `"Pen"`. Canonical constructor rules apply to nested records just like any other record.
- `Audit` is declared `private`; the enclosing class can still use it, while code outside its access scope cannot. Implicitly static does **not** mean public.
- Local record `Score` validly reads static `PREFIX`. Parameter `extra` is only read inside `showLocal` to **pass as `points`**; `Score.display()` does not capture `extra`.
- `Session` is a **non-static inner class**. To run its method, the code constructs `outer.new Session()`. By contrast, `Task` is a member record inside `Session` and is therefore **implicitly static**: `new Session.Task("review", 2)` **does not require a `Session` object**.
- `Container<T>` is a generic class. `Cell<U>` declares its own type parameter `U`, because a static record does not automatically use the enclosing class's type parameter `T`.
- `Item.class.isRecord()` is a reflection API reporting whether this `Class` object represents a record. The program printing `true` verifies the class kind, not the existence of an enclosing instance.

## 5. Records Declared Inside Non-Static Inner Classes: Java 16+

The `Session.Task` case often surprises developers. Prior to Java 16, older rules restricted declaring static members inside inner classes. **Java 16 and later relaxed this restriction**, including for implicitly static member records. Therefore, in modern Java, the following example is valid:

```java
class Outer {
    class Inner {
        record Job(int id) {}
    }
}
```

This is a **type-declaration snippet** without `main`. Wherever accessible, you can write:

```java
Outer.Inner.Job job = new Outer.Inner.Job(7);
System.out.println(job.id()); // 7
```

There is no need for `new Outer().new Inner()` to instantiate `Job`, because `Job` is **not an inner class** even though it is declared inside `Inner`. The qualified name `Outer.Inner.Job` only indicates **where the type is declared**.

**Do not re-learn Java 14 preview limitations** as current rules. Official Java 17/25 documentation confirms that member records inside inner classes have been valid since Java 16.

## 6. Non-Capture Errors: From "static context" to Passing Inputs Explicitly

### 6.1. Intentionally Non-Compiling Example

**File `InvalidCapture.java`:**

```java
class InvalidCapture {
    private int base = 10;

    void test(int delta) {
        record Sum(int value) {
            int total() {
                return value + base + delta;
            }
        }
    }
}
```

`javac` rejects `base` and `delta` when referenced directly inside the local record. `base` is an instance field of the enclosing class; `delta` is a parameter of the enclosing method. A static nested record **has no enclosing object and does not capture parameters**, even though the record is declared right inside `test(...)`.

You do not fix this by adding or removing `static` on the record. The right way is to pass those values as components, or pass in a context object **explicitly**.

### 6.2. Runnable Fix: Turning Context into Record Components

**File `ExplicitStateDemo.java` — Java 17+:**

```java
public class ExplicitStateDemo {
    private static final int OFFSET = 100;
    private final String region;

    ExplicitStateDemo(String region) {
        this.region = region;
    }

    record Reading(String region, int raw) {
        String label() {
            return region + ":" + (raw + OFFSET);
        }
    }

    void print(int raw) {
        record Tag(String region, int raw) {
            String text() {
                return region + "=" + (raw + OFFSET);
            }
        }

        // This is an instance method, so reading region and raw is valid.
        Tag tag = new Tag(region, raw);
        System.out.println(tag.text());
        System.out.println(new Reading(region, raw).label());
    }

    public static void main(String[] args) {
        new ExplicitStateDemo("north").print(7);
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ExplicitStateDemo.java
java ExplicitStateDemo
```

**Exact stdout:**

```text
north=107
north:107
```

At the call `new Tag(region, raw)`, reading `region` and `raw` happens inside **the instance method `print`**, where they are well-defined. After `Tag` is created, all needed data resides in `Tag`'s `region` and `raw` components. `Tag.text()` only reads its own components and the static `OFFSET`.

If the record needs to hold a reference to another object, you can declare an object-typed component, such as `record Snapshot(Owner owner, String name) {}`; then access it via `owner.someMethod()` after ensuring `owner` is valid. That is an **explicitly passed dependency** that may affect object lifetime, not an implicit `Outer.this` reference.

### 6.3. Comparison with a Capturing Local Class

```java
void compare(int bonus) {
    class LocalClass {
        int sum(int n) {
            return n + bonus; // Valid if bonus is effectively final.
        }
    }

    record LocalRecord(int n) {
        // int sum() { return n + bonus; } // Invalid.
    }

    System.out.println(new LocalClass().sum(3));
    System.out.println(new LocalRecord(3).n());
}
```

This is an **illustrative method snippet**, not a standalone program. `LocalClass` can capture `bonus` because the variable is effectively final. `LocalRecord` cannot capture `bonus` because it is implicitly static. To use `bonus` inside the record, change the header to `record LocalRecord(int n, int bonus)` and construct `new LocalRecord(3, bonus)`.

## 7. Generic Outer Classes and Static Context Boundaries

A member record inside a generic class **does not automatically inherit** the enclosing class's type parameter.

**Invalid code, rejected by the compiler:**

```java
class OuterGeneric<T> {
    record Entry(T value) {}
}
```

The error means: `non-static type variable T cannot be referenced from a static context`. Here, `T` is a type parameter of `OuterGeneric<T>`; a nested record does not depend on an instance or parameterization of the outer class.

**Correct approach: declare a separate type parameter on the record.**

```java
class OuterGeneric<T> {
    record Entry<U>(U value) {}

    Entry<T> wrap(T value) {
        return new Entry<>(value);
    }
}
```

`Entry<U>` has an independent type parameter `U`. The `wrap` method of the outer generic class is allowed to use `T`, so it can call `new Entry<>(value)` to create an `Entry<T>`. For a static member record, the usage type usually takes the form `OuterGeneric.Entry<String>` (if access rules allow), without needing an `OuterGeneric<String>` instance.

Similarly, a local record inside a generic method cannot directly read the enclosing method's type parameter `T`; it can declare its own `record Cell<U>(U value) {}` and receive inputs from code outside the record.

## 8. Records in Interfaces and Records in Other Records

### 8.1. An Interface Can Contain a Record

**File `InterfaceRecordDemo.java` (Java 17+):**

```java
interface Requests {
    record Command(String name) {}
}

public class InterfaceRecordDemo {
    public static void main(String[] args) {
        Requests.Command value = new Requests.Command("send");
        System.out.println(value.name());
    }
}
```

```bash
javac --release 17 InterfaceRecordDemo.java
java InterfaceRecordDemo
```

Output:

```text
send
```

A **member type declared inside an interface** is implicitly `public static`. Therefore, `Requests.Command` is a public/static nested member record wherever `Requests` itself is accessible. For an API used from another package, the interface must be placed as `public` in its own file according to Java rules; `Command` being public does not automatically make a package-private interface public.

### 8.2. A Record Containing a Member Record

```java
record Order(String orderId, int amount) {
    record Line(String sku, int units) {}
}
```

`Order.Line` is also implicitly static; `new Order.Line("P01", 2)` does not require an `Order` object. If business requirements genuinely tie `Line` to a specific order, put `orderId` or an explicit link in a component rather than inferring a relationship from how the types are nested.

A nested record can also have validating constructors, static helpers, implement interfaces, or declare other member types. Standard record rules still apply: final class, final component fields, and no additional instance fields outside components.

## 9. Scope and Accessibility Rules

A nested record can be **`public`, `protected`, `private`, or package-private** if the member-type declaration site allows it. `private record CacheKey(String key)` makes sense when a class needs an internal cache key type; being implicitly static does not make it accessible everywhere. A `public` record nested in a `public` class can become part of the API, with callers using type names like `Api.Response`.

By contrast, a local record resides inside a block with **local scope** and cannot be used as a named type outside the block in normal syntax. Do not try to apply `public`/`private` modifiers to a local record. If a local record's data must be returned publicly from a method, consider promoting the contract to a member or top-level record so the API is clear.

| Need | Suitable declaration location | Reason |
| --- | --- | --- |
| DTO used across multiple modules | Top-level record | Independent package-level type name |
| Result type tightly coupled to an API | Member record in class/interface | Names like `Service.Result` show logical grouping |
| Key/value type used only by enclosing class | `private` member record | Keeps the external API clean |
| Temporary data for a computation/stream | Local record in a method | Small scope; avoids polluting class-wide member types |
| Data appearing only inside a non-static inner class | Member record in inner class (Java 16+) | Holds no outer instance; valid in Java 17+ |
| Need to capture method state | Pass via record components or consider a local class | Records do not implicitly capture state |
| Need generic types | Declare type parameters on the record | Nested records do not inherit outer type variables automatically |

**Design principle:** Declare a record in the smallest scope sufficient for its consumers. A record being implicitly static reduces coupling to the enclosing object's lifecycle, but a component holding a mutable object still needs defensive-copy control when true immutability is required.

## 10. Common Errors and Fixes

### Error A — Reading an Outer Class Instance Field by Direct Name

```java
class CustomerView {
    private String title = "VIP";

    record Label(String text) {
        // String full() { return title + text; } // INVALID
    }
}
```

`Label` has no `CustomerView.this`. Fix by declaring `record Label(String title, String text)` and passing `title` into the constructor inside a method of `CustomerView`.

### Error B — Assuming a Local Record Captures Effectively Final Variables

```java
void render(String prefix) {
    record Piece(String text) {
        // String show() { return prefix + text; } // INVALID
    }

    Piece ok = new Piece(prefix + "A"); // VALID.
}
```

You cannot use `prefix` directly inside a method of `Piece`; passing a value from `render` when calling the constructor is valid. If the record should retain `prefix` as well, declare a separate component.

### Error C — Writing `static` in a Local Record Declaration

```java
void demo() {
    // static record Item(int id) {} // INVALID: static modifier on local declaration.
    record Item(int id) {}           // VALID.
}
```

In a **member declaration**, `static record Item(...)` is permitted but redundant. In a **local declaration**, the `static` keyword is forbidden even though a local record is implicitly static.

### Error D — Using `T` from a Generic Outer Class

```java
class Store<T> {
    // record Box(T value) {} // INVALID.
    record Box<U>(U value) {} // VALID.
}
```

A static nested record must declare its own generic parameters or take concrete types. The outer generic class's `T` is not captured.

### Error E — Misunderstanding Records Inside Inner Classes

```java
class Enclosing {
    class Inner {
        record Code(int value) {}
    }
}

// Where accessible:
// Enclosing.Inner.Code code = new Enclosing.Inner.Code(42);
```

This syntax is valid on Java 17+. There is no need to create `new Enclosing().new Inner()` just to instantiate `Code`. `Inner` is an inner class, while `Code` is an implicitly static nested record.

### Error F — Thinking All `static` Means Shared State

Two objects `new Metric(1)` and `new Metric(2)` have different `count` components. `record Metric(int count)` has an instance component; nested static only means there is no outer instance, not that `count` becomes a shared static field.

### Error G — Ignoring Invariants and Mutability in Nested Records

Nesting a record inside a class does not automatically guarantee "valid" data or deep immutability. With `record Group(List<String> members)`, the source list can still be mutated if only the reference is stored. For proper invariants, use a compact canonical constructor and `List.copyOf(members)` to copy the list structure, while keeping mutable elements in mind.

### Error H — Relying on Java 14 Preview Documentation

Records have been a standard feature since Java 16; on Java 17+ you do not need `--enable-preview`. Also do not repeat the old restriction claiming inner classes cannot contain records: that rule changed in Java 16.

## 11. Self-Check Exercises

1. **Member record:** create `class Warehouse` with `static final String ZONE = "A"` and member `record Location(String shelf, int number)`. Write `label()` using `ZONE` and the components; demonstrate that no `Warehouse` instance is needed.
2. **Inner class comparison:** add `class Scanner` (non-static) inside `Warehouse`. Write code to create `Scanner` and then `Location`; identify which case requires an outer object.
3. **Local record:** inside a method `calculate(int bonus)`, create `record Item(int base, int bonus)`. Pass `bonus` via the constructor and use it inside a method of `Item`.
4. **Intentional error:** change `Item`'s method to access `bonus` directly from the enclosing method instead of the component; use `javac` to observe the error, then fix it.
5. **Generics:** declare `class Holder<T>` containing `record Cell<U>(U value)` and `Cell<T> wrap(T item)`. Explain why `record Cell(T value)` fails.
6. **Inner class containing a record:** write `class Outer { class Inner { record Job(int id) {} } }` and instantiate `new Outer.Inner.Job(7)`. Identify the lowest Java version where this syntax is a finalized feature.
7. **Scope:** compare using `private record CacheKey(...)` inside a service with a local record used only in a single `map` operation. State the rationale for each placement.
8. **Interface:** declare `interface Commands { record Request(String action) {} }` and call `new Commands.Request("run")` from the same package.
9. **Advanced:** refactor a record that depends on an instance field of an outer class to a solution that passes context into the constructor; verify that no implicit reference remains.

**Answer guidelines:** (1) static member records can use static members; (2) inner classes need an outer instance, member records do not; (3–4) local records do not capture method variables, though the constructor can receive the value; (5) declare separate generic parameters; (6) records finalized in Java 16, examples run on Java 17+; (7) use the smallest scope sufficient for the contract; (8) interface member types are implicitly public/static; (9) explicit dependency via a component.

## 12. Official Documentation

- **Java Language Specification, Java SE 25, `8.10 — Record Classes:** classification of top-level/member/local records and the rule that **nested records are implicitly static**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10
- **JLS `8.1.3 — Inner Classes and Enclosing Instances:** distinguishing inner classes, nested classes, and enclosing instances: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.3
- **JLS `14.3 — Local Class and Interface Declarations:** scope, modifiers, and local record rules: https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.3
- **Oracle Java 25, Record Classes**, sections *Local Record Classes* and *Static Members of Inner Classes*: https://docs.oracle.com/en/java/javase/25/language/records.html
- **Oracle Java 17, Record Classes:** guide to stable records on JDK 17: https://docs.oracle.com/en/java/javase/17/language/records.html
- **OpenJDK JEP 395 — Records:** finalized feature since Java 16 and relaxation of static members in inner classes: https://openjdk.org/jeps/395

**Key takeaway:** *A nested declaration site does not mean a record holds an enclosing instance.* Both member and local records are **implicitly static** and do not capture outer state automatically. Pass all required data via components or explicit arguments so your code is verifiable and aligned with modern Java.