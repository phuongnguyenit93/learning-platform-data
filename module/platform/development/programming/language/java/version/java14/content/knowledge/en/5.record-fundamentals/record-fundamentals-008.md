# Inheritance Restrictions and Interface Implementation of Java Records

## 1. A Record Is a Class, But with a Fixed Inheritance Contract

A `record` is **a special kind of class** tailored for data explicitly defined by a list of *record components*. Example:

~~~java
record Product(String id, long priceCents) {}
~~~

Java automatically generates the essential members: `private final` fields for `id` and `priceCents`, accessors `public id()` and `public priceCents()`, a matching constructor, along with `equals`, `hashCode`, and `toString`. In the type model, a `record` is still a class—it can contain instance methods, declare `static` methods, and **implement interfaces**. However, it **does not participate in regular class inheritance**.

Rules that apply in modern Java:

- Every record class has a **fixed direct superclass**, `java.lang.Record`; `java.lang.Record` extends `java.lang.Object`. This relationship is established automatically by Java.
- Record declaration syntax **has no `extends` clause**. You cannot write `extends BaseClass`, `extends Record`, or `extends Object`.
- Every record class is **implicitly `final`**. No class or record is allowed to extend it. You can write `final record ...`, though the `final` keyword is redundant.
- A record **cannot be declared `abstract`, `sealed`, or `non-sealed`**. The practical reason: a record itself is a concrete class with no subclasses to complete unimplemented methods or extend state.
- A record **can use `implements`** to implement one or more interfaces, including generic interfaces or sealed interfaces when `permits` conditions are satisfied.

Records became a stable feature in **Java 16**; the hands-on examples below use **Java 17+**, without relying on old preview syntax. Although this chapter sits in the Java 14 module, the rules presented are those currently applicable.

Quick decision table:

| Declaration or Relationship | Valid? | Explanation |
| --- | --- | --- |
| `record Point(int x, int y) {}` | Yes | Normal record class |
| `final record Point(int x, int y) {}` | Yes | Explicit `final` is allowed but unnecessary |
| `record Point(int x, int y) implements Printable {}` | Yes, if interface is satisfied | Records can implement interfaces |
| `record Point(int x, int y) implements A, B {}` | Yes, if both A and B are satisfied | Java permits multiple interfaces |
| `record Child(int x) extends Parent {}` | No | Record syntax has no `extends` |
| `record Child(int x) extends Record {}` | No | Superclass `Record` is implicitly fixed and cannot be declared explicitly |
| `class Child extends Point {}` | No | `Point` is `final` |
| `abstract record Point(int x) {}` | No | Records cannot be `abstract` |
| `sealed record Point(int x) {}` | No | Records cannot be `sealed` |
| `record Success(String id) implements Result {}` with `sealed interface Result permits Success` | Yes | A record is a leaf implementation type, implicitly `final` |

Examples named `Printable`, `A`, `B`, and `Result` in the table assume corresponding interface declarations exist.

## 2. Distinguishing Superclass from Superinterface

Suppose we have the declarations:

~~~java
interface Coded {
    String code();
}

interface Displayable extends Coded {
    default String label() {
        return "Code=" + code();
    }
}

record Ticket(String code) implements Displayable {}
~~~

Here:

1. `Ticket` has **direct superclass `java.lang.Record`**, not `Displayable`.
2. `Ticket implements Displayable`; since `Displayable extends Coded`, a `Ticket` object is simultaneously a `Displayable` and a `Coded`.
3. The record auto-generates the `public String code()` accessor. This method satisfies `Coded`'s `String code()` contract without redeclaration.
4. `label()` is a `default` method in interface `Displayable`, inherited by the record and able to call `code()`.
5. `Ticket` remains a subtype of `Record` and `Object`. You can use `instanceof Record`, `getClass()`, and appropriate methods inherited from `Object`.

The type relationships can be depicted as:

~~~text
java.lang.Object
    ↑ superclass
java.lang.Record
    ↑ superclass (implicit, fixed)
Ticket  —— implements ——> Displayable —— extends ——> Coded
    (final)
~~~

The `implements` arrow describes an interface contract and does not change the superclass. Do not confuse “cannot `extends` a class” with “has no subtype relationships”: records can use polymorphism through interfaces normally.

## 3. A Record Can Implement Multiple Interfaces

Java allows a record to list multiple interfaces separated by commas in `implements`, for example:

~~~java
record Purchase(String code, int priceCents)
        implements Displayable, Priced, Comparable<Purchase> {
    @Override
    public int compareTo(Purchase other) {
        return Integer.compare(this.priceCents, other.priceCents);
    }
}
~~~

This is an **illustrative declaration**, assuming `Displayable` and `Priced` are suitably defined; the complete program appears in Section 5.

Each interface requires something different:

- `Displayable` requires `code()` via `Coded`, and brings `default label()`. The `String code` record component already produces a matching accessor.
- `Priced` requires `int priceCents()`. The `int priceCents` component produces the exact accessor, so no extra code is needed.
- `Comparable<Purchase>` requires `compareTo(Purchase)`. No record component generates `compareTo`, so it must be implemented explicitly—for example, using `Integer.compare` to avoid overflow bugs in subtraction comparisons.

Even though a record is implicitly `final`, interface-typed variables can still reference record objects:

~~~java
Displayable display = new Purchase("P-01", 1200);
Priced priced = (Priced) display;
Comparable<Purchase> order = (Comparable<Purchase>) display;
~~~

This snippet illustrates usage within a scope where those interfaces and records are already defined; it is **not a standalone program**. Casts succeed when the runtime object actually implements the target interface. In real code, prefer declaring variables directly with the appropriate interface type when possible, avoiding unnecessary casts.

There is no “single interface only” limit for records. The constraint is that the interface contracts must be mutually compatible: method signatures, return types, abstract methods, and conflicts between `default` methods must all be resolved.

## 4. Generated Accessors Can Satisfy Interfaces, But Won't Guess Names for You

Each record component `T property` generates accessor `public T property()`, for example:

~~~java
record User(String name, int age) {}
~~~

This record automatically has `name()` and `age()`. If an interface declares `String name()`, then `User` only needs `implements HasName` (assuming `HasName` requires only that method).

However, if the interface requires `String getName()`, the `name()` accessor **does not share the same signature**. The record must explicitly add `getName()`:

~~~java
interface HasDisplayName {
    String getName();
}

record User(String name, int age) implements HasDisplayName {
    @Override
    public String getName() {
        return name;
    }
}
~~~

This is a self-contained type-declaration snippet without a `main` method. `@Override` lets the compiler verify that the method genuinely implements the contract. Java does not automatically infer `getName()` from a `name` component.

If an interface requires an incompatible return type, the record fails to compile. For example, `interface Named { String name(); }` cannot be satisfied by `record WrongAccessor(int name) implements Named {}` because the generated accessor is `int name()`. You cannot define another `String name()` alongside it just to have a different return type, because Java does not overload methods by return type. Redesign the component or the interface contract instead.

Also note: a record can **explicitly declare an accessor** for a component, yet that accessor must still obey record rules (e.g., return type must match the component type, appropriate access level). A record cannot add new instance fields to “support” implementing an interface; per-instance state must be modeled via components.

## 5. Runnable Program: Regular, Generic, and Sealed Interfaces

Create the file **`RecordInterfaceDemo.java`**. The program uses nested types inside `RecordInterfaceDemo` to fit in a single file; nested records are implicitly `static`.

~~~java
import java.util.Objects;

public class RecordInterfaceDemo {
    interface Coded {
        String code();
    }

    interface Displayable extends Coded {
        default String label() {
            return "Code=" + code();
        }
    }

    interface Priced {
        int priceCents();
    }

    record Purchase(String code, int priceCents)
            implements Displayable, Priced, Comparable<Purchase> {
        Purchase {
            Objects.requireNonNull(code, "code");
            if (priceCents < 0) {
                throw new IllegalArgumentException("priceCents < 0");
            }
        }

        @Override
        public int compareTo(Purchase other) {
            return Integer.compare(this.priceCents, other.priceCents);
        }
    }

    sealed interface Outcome permits Accepted, Declined {
        String status();
    }

    record Accepted(String reference) implements Outcome {
        @Override
        public String status() {
            return "OK";
        }
    }

    record Declined(String reason) implements Outcome {
        @Override
        public String status() {
            return "ERROR";
        }
    }

    public static void main(String[] args) {
        Purchase first = new Purchase("P-01", 1200);
        Purchase second = new Purchase("P-02", 900);

        Displayable description = first;
        Priced price = first;
        Comparable<Purchase> comparable = first;

        System.out.println(description.label());
        System.out.println("price=" + price.priceCents());
        System.out.println("compare=" + comparable.compareTo(second));
        System.out.println("accessor=" + first.code());
        System.out.println("record=" + (first instanceof Record));
        System.out.println("super="
            + first.getClass().getSuperclass().getSimpleName());
        System.out.println("value=" + first);

        Outcome outcome = new Accepted("R-1");
        System.out.println("outcome=" + outcome.status());
        System.out.println("outcomeIsRecord=" + (outcome instanceof Record));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 RecordInterfaceDemo.java
java RecordInterfaceDemo
~~~

Exact stdout:

~~~text
Code=P-01
price=1200
compare=1
accessor=P-01
record=true
super=Record
value=Purchase[code=P-01, priceCents=1200]
outcome=OK
outcomeIsRecord=true
~~~

Analysis:

- `description.label()` calls the interface's `default` method, which invokes the `code()` accessor implicitly generated by the record.
- `price.priceCents()` calls the accessor satisfying `Priced`.
- `compareTo(second)` is explicitly implemented by the record; `Integer.compare(1200, 900)` returns `1`.
- `first instanceof Record` is `true`; `getSuperclass().getSimpleName()` yields `Record`, proving the direct superclass is `java.lang.Record`.
- `toString()` provides the default record representation including record name and components. This behavior is provided by the record class, not by the `Displayable` interface.
- `Outcome` is a **sealed interface**, allowing only the types in `permits` to implement it directly. Both records `Accepted` and `Declined` are permitted implementations. Since each record is already `final`, neither needs nor can declare `non-sealed`.
- `Purchase` has a compact constructor validating inputs and adds `compareTo`; having methods and validation logic does not make the record extendable.

### A Sealed Interface Does Not Turn a Record into a Sealed Record

Distinguish these two declarations:

- **Valid:** `sealed interface Outcome permits Accepted, Declined`; records `Accepted` and `Declined` implement this interface as listed in `permits`.
- **Invalid:** `sealed record Accepted(String reference) {}`; a record cannot carry the `sealed` modifier.

Records fit naturally as **leaves of a controlled interface hierarchy**. When you need a hierarchy for result variants, use a sealed interface as the parent type and concrete records as the data variants. Java 17 supports both records and sealed interfaces as stable features, without preview flags.

## 6. Generic Interfaces, Default Methods, and Composition

When an interface has an abstract contract method whose name does not match any component, the record must implement that method. With `Supplier<T>`, a component named `value` generates `value()`, not `get()`; the record must implement `get()`. If two interfaces provide two `default` methods with the same signature and no precedence relationship resolves them, the record must override the method to eliminate the conflict.

Because a record cannot extend a domain class to reuse state and behavior, the typical design approach is **composition**: hold a shared data object in a record component and delegate when needed.

The following program illustrates all three capabilities. Create the file **`RecordAdditionalExamples.java`**:

~~~java
import java.util.function.Supplier;

public class RecordAdditionalExamples {
    interface HasName {
        String name();
    }

    interface HasDisplayName {
        String getName();
    }

    record FullName(String name) implements HasName, HasDisplayName {
        @Override
        public String getName() {
            return name;
        }
    }

    record Box<T>(T value) implements Supplier<T> {
        @Override
        public T get() {
            return value;
        }
    }

    record BaseInfo(String id) {}
    record Details(BaseInfo base, String description) {}

    interface Left {
        default String label() {
            return "Left";
        }
    }

    interface Right {
        default String label() {
            return "Right";
        }
    }

    record Both(String name) implements Left, Right {
        @Override
        public String label() {
            return Left.super.label() + "+" + Right.super.label();
        }
    }

    public static void main(String[] args) {
        HasName named = new FullName("Mai");
        HasDisplayName displayed = new FullName("Mai");
        Supplier<String> box = new Box<>("ready");
        Details details = new Details(new BaseInfo("A-01"), "OK");

        System.out.println("name=" + named.name());
        System.out.println("getter=" + displayed.getName());
        System.out.println("supplier=" + box.get());
        System.out.println("composition=" + details.base().id());
        System.out.println("defaults=" + new Both("sample").label());
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 RecordAdditionalExamples.java
java RecordAdditionalExamples
~~~

Exact stdout:

~~~text
name=Mai
getter=Mai
supplier=ready
composition=A-01
defaults=Left+Right
~~~

What the example demonstrates:

- `HasName.name()` is satisfied by the accessor auto-generated from component `name`, whereas `HasDisplayName.getName()` is explicitly implemented.
- `Box<T>` is a generic record and validly implements `Supplier<T>`. Java does not generate `get()` from `value()`.
- `Details` **contains** `BaseInfo` as a component; it does not `extends BaseInfo`. Two records can still organize layered data without class inheritance.
- `Left` and `Right` both define `default label()`. `Both` must override it and can explicitly invoke each interface's method using `Left.super.label()` and `Right.super.label()`.

Composition does not create a subtype relationship: `Details` **is not** a `BaseInfo`, even though it holds a `BaseInfo base` component. If two types need to conform to a shared contract, have both `implements` the same interface and use interface polymorphism.

## 7. Compile-Time Error Cases to Recognize

Below are **intentionally invalid examples**; do not merge them into the runnable programs from Sections 5 and 6.

### Cannot Write `extends` in a Record Declaration

~~~java
class Parent {}
record WrongExtends(int id) extends Parent {} // compile error
~~~

`javac` rejects the `extends` syntax after the header `record WrongExtends(int id)`. Even replacing `Parent` with `java.lang.Record` is invalid.

### Cannot Subclass a Record

~~~java
record BaseRecord(int id) {}
class ChildRecord extends BaseRecord {} // compile error
~~~

The core `javac` message is that you cannot inherit from `final BaseRecord`. Records are always leaves in the class hierarchy, even though they can be subtypes of interfaces.

### Cannot Omit an Interface's Abstract Method

~~~java
interface Action {
    void act();
}
record MissingMethod(int id) implements Action {} // compile error
~~~

A record cannot be `abstract` to defer `act()` to a subclass, so it must implement the method itself or not implement that interface:

~~~java
record CompletedAction(int id) implements Action {
    @Override
    public void act() {
        System.out.println("Action id=" + id);
    }
}
~~~

The second snippet is a valid type declaration; calling `act()` on `CompletedAction(3)` prints `Action id=3`.

### Interface Requires a Different Return Type from the Generated Accessor

~~~java
interface Named {
    String name();
}
record WrongAccessor(int name) implements Named {} // compile error
~~~

The record generates `int name()`, whereas the interface contract requires `String name()`. Those return types are incompatible. Either choose component `String name`, adjust the interface contract, or use a separate method name with explicit conversion.

### Cannot Mark a Record as `abstract` or `sealed`

~~~java
abstract record AbstractRecord(int id) {} // compile error
sealed record SealedRecord(int id) {}     // compile error
~~~

If you need an **abstract root type** with a fixed set of implementations, use an interface (optionally `sealed`) and concrete records. If you need a **superclass holding shared state** that subclasses genuinely must inherit, choose a regular class: records are not designed for that relationship.

## 8. Sound Design: When to Use Records + Interfaces?

**Fit for records** when a type carries a fixed set of values, has clear data identity via components, and you want multiple objects to conform to a shared interface. For example, an API has `Outcome` comprising `Accepted` and `Declined`, both handled through `Outcome.status()`. Records keep components in `private final` fields by default, helping model mostly unchanging data.

**Choose a regular class** if the design genuinely requires extending a concrete superclass, adding separate instance state outside components, or building a class hierarchy where behavior is overridden in subclasses. Do not try to make a record serve as a base class and then attempt to `extends` it elsewhere.

A few distinctions to keep in mind:

1. **`final` does not mean deep immutability.** If a component is a `List`, `Map`, or mutable object, the record's field reference is `final` while the object inside can still change. When the contract requires unchanging data, copy/defend mutable data in the constructor or accessor.
2. **Interfaces do not add instance fields to a record.** `default` methods can provide shared behavior based on accessors; however, interfaces are not places to store per-instance state.
3. **Getter-style accessor names are not inferred automatically.** Component `id` generates `id()`; an interface requiring `getId()` forces you to implement `getId()` if you want to keep that contract.
4. **Do not place long business calculations inside an accessor if it alters component semantics.** Write a dedicated method to express behavior, while keeping accessors consistent with the stored component values under the record model.
5. **Libraries/frameworks requiring a custom superclass may not work with records.** Check actual integration contracts: a record cannot `extends` an abstract base class, even if a framework expects it.
6. **Good design order:** define interface contracts → choose components matching exposed data → check if accessors naturally satisfy interface methods → add missing methods → resolve default conflicts → pick a `sealed interface` when the set of variants should be closed.

## 9. Quick Self-Check

**Question 1.** Why does `record B(int n) extends A {}` fail to compile even if `A` were `java.lang.Record`?  
Because record grammar has no `extends` clause; the `Record` superclass is assigned implicitly.

**Question 2.** With `record User(String id) implements Identified {}` where `interface Identified { String id(); }`, do you need to rewrite `id()`?  
No. The `public String id()` accessor is generated by the compiler and directly satisfies the interface contract.

**Question 3.** Does `record User(String id) implements Identified {}` work automatically when `interface Identified { String getId(); }`?  
No. `id()` and `getId()` are different method names; you must implement `getId()`.

**Question 4.** Can a record implement `Comparable<RecordType>`?  
Yes, provided the record implements `compareTo(RecordType)` with the matching signature.

**Question 5.** Can a record implement a `sealed interface`?  
Yes, provided it is a direct implementation permitted by `permits` (or satisfies permitted subtype rules in the same compilation unit). The record remains `final`; you cannot declare the record `sealed`.

**Question 6.** To reuse data from another record, should you use `extends` or a component holding that object?  
Use **composition** via a component or a shared interface depending on the actual relationship. Holding data as a component does not create class inheritance.

## Official Specification Documentation

- Java Language Specification (JLS) 26, §8.10 *Record Classes*: modifier restrictions, fixed superclass, implementing interfaces, components, and accessors: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10
- JLS 26, §9.4 *Interface Member Declarations*: abstract methods, `default` methods, and overriding rules: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.4
- JLS 26, §8.1.6 *Permitted Direct Subclasses*: implementing classes and sealed type rules: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.1.6
- OpenJDK JEP 395 *Records* (stable feature since Java 16): https://openjdk.org/jeps/395
- OpenJDK JEP 409 *Sealed Classes* (stable feature since Java 17): https://openjdk.org/jeps/409