# More Specific Interfaces and Selected Methods in Java

When a class implements multiple interfaces, or a subinterface extends a parent interface, multiple methods with **the same name** may appear. Java needs to determine which method is inherited, which method is actually invoked, and when the compiler forces the programmer to resolve a conflict manually. These rules are especially important with **default methods** (since Java 8) and still apply in modern Java.

Three questions must be kept separate:

1. **Inheritance/overriding between interfaces:** has the method of the more specific interface (subinterface) overridden the method of the superinterface?
2. **Does the class or the interface provide the implementation?** If the class has a corresponding instance method, the class-priority rule applies; two unrelated default methods may conflict.
3. **Overload selection and dispatch:** when a method name has multiple parameter lists, Java first chooses the *appropriate signature at compile time*, then selects the *implementation to invoke at runtime* if it is an overridable instance method.

Do not collapse these three questions into a vague rule like "Java always picks the closest method." This article presents the reasoning, valid/invalid examples, design approaches, and a standalone runnable Java 17+ program.

## 1. Understanding "More Specific Interface" Precisely

An interface is a **subinterface** of another interface when it directly or indirectly `extends` that interface. Example:

```java
interface Display {
    default String label() {
        return "Display";
    }
}

interface DetailedDisplay extends Display {
    @Override
    default String label() {
        return "Detailed";
    }
}
```

This is an **illustrative definition snippet**, not a program with `main`. `DetailedDisplay` is more specific than `Display` because `DetailedDisplay extends Display`. The method `DetailedDisplay.label()` **overrides** `Display.label()`, so calls through an object implementing `DetailedDisplay` use the specialized behavior.

```java
class Card implements DetailedDisplay {}

Display view = new Card();
System.out.println(view.label()); // Detailed
```

This is an **illustrative snippet depending on the two interfaces above**. Even though the variable `view` has declared type `Display`, the actual object is `Card`, which implements `DetailedDisplay`, so the overridden default version takes effect.

**Key takeaway:** "more specific" in this context refers to the **type inheritance relationship**, not an interface having more methods, a longer name, or appearing later in the `implements` list.

## 2. Subinterface Overrides a Default Method: The Specific Version Takes Priority

Suppose:

```java
interface RootPolicy {
    default String mode() {
        return "general";
    }
}

interface StrictPolicy extends RootPolicy {
    @Override
    default String mode() {
        return "strict";
    }
}

class Service implements RootPolicy, StrictPolicy {}
```

This is an **illustrative definition**. Class `Service` intentionally lists both the parent interface and the child interface; doing so may be redundant in real API design, but it shows there is no "vote" between the two default methods. `StrictPolicy.mode` overrides `RootPolicy`'s method, so only the `strict` behavior takes effect on `Service`.

```java
Service service = new Service();
System.out.println(service.mode()); // strict

RootPolicy asRoot = service;
System.out.println(asRoot.mode());  // strict
```

Both lines print `strict`. **Casting to the parent interface type does not re-select the parent's default body**: for an overridden instance method, Java still uses the implementation matching the actual object.

If `StrictPolicy` **does not redeclare** `mode` and merely inherits it, the class still receives **one inherited declaration** from `RootPolicy`, rather than automatically creating two conflicting versions.

### Diamond Inheritance Does Not Equal Conflict

```java
interface Top {
    default String id() { return "top"; }
}

interface LeftPath extends Top {}
interface RightPath extends Top {}

class Diamond implements LeftPath, RightPath {}
```

This is an illustrative snippet. `Diamond` has two *inheritance paths* to the same `Top.id` declaration, yet there is still only one shared default implementation. `new Diamond().id()` returns `"top"`. **Two paths to the same declaration are not two independent default methods.**

If one branch specializes—for instance `LeftPath` overrides `id()` while the other branch merely inherits `Top.id()`—the overriding method on the specialized branch can eliminate the overridden parent method from the set of inherited candidates. The condition is that a real override relationship exists by signature; do not infer it from the listing order of interfaces.

## 3. "Class Wins": A Class Method Takes Priority Over an Interface Default Method

When a superclass provides a **concrete, public, compatible instance method** matching an interface's default method, the behavior from the class takes priority:

```java
class BaseService {
    public String label() {
        return "class";
    }
}

interface HasLabel {
    default String label() {
        return "interface";
    }
}

class FinalService extends BaseService implements HasLabel {}
```

The illustrative snippet above is valid. `new FinalService().label()` returns `"class"`, not `"interface"`. The class does not need to override merely to rewrite the same inherited method.

**Distinction from Section 2:** although a subinterface can be more specific than a superinterface, the **class–interface** relationship still has its own priority. When determining which method is called, you cannot look only at the `implements` clause and ignore instance methods declared or inherited by the class.

Two reminders when applying this:

- If the class **overrides** the method appropriately itself, the class's override is also chosen and serves as the dispatch target for instance calls.
- A non-`public` method from a superclass does not automatically satisfy an interface's `public` contract; the compiler still checks accessibility and override rules. Do not apply "class wins" while ignoring visibility or signatures.

## 4. Two Peer Interfaces with the Same Default Method: Must Be Resolved

When two interfaces **without a suitable subinterface relationship** both supply default methods with identical or *override-equivalent* signatures, Java does not choose one arbitrarily:

```java
interface Alpha {
    default String label() { return "A"; }
}

interface Beta {
    default String label() { return "B"; }
}

// ERROR: without overriding label(), the compiler reports a conflict.
// class InvalidService implements Alpha, Beta {}
```

This is an illustrative example; the invalid class line is commented out. The compiler does not use the order in `implements Alpha, Beta` to decide between `Alpha` and `Beta`, even if both happen to have identical bodies.

**The proper fix** is for the class to override and choose explicitly:

```java
class CombinedService implements Alpha, Beta {
    @Override
    public String label() {
        return Alpha.super.label() + "/" + Beta.super.label();
    }
}
```

This illustrative snippet requires `Alpha` and `Beta` declared above; `new CombinedService().label()` returns `"A/B"`. The syntax `Alpha.super.label()` specifies the default implementation from a valid **direct superinterface** in the class context. This is **not** a dynamic call based on variable type like `((Alpha) this).label()`; casting does not resolve a default conflict or force calling a parent body.

A completely new definition can also be provided:

```java
class PreferredService implements Alpha, Beta {
    @Override
    public String label() {
        return "custom";
    }
}
```

This is also a valid illustration. What matters is that the author confirms the choice and takes responsibility for the contracts of both interfaces.

## 5. One Default Method and One Unrelated Abstract Method

A subtler scenario exists: one interface requires an abstract method, another interface supplies a default method **with the same signature**, yet the two interfaces have no override relationship with each other:

```java
interface RequiredLabel {
    String label();
}

interface DefaultLabel {
    default String label() {
        return "default";
    }
}

// ERROR: two peer contracts do not automatically match in meaning.
// interface Ambiguous extends RequiredLabel, DefaultLabel {}
```

This is a commented-out error example. In a subinterface inheriting two *override-equivalent* declarations simultaneously—one abstract and one default—the JLS requires specifying an override explicitly rather than automatically assuming the default fulfills the abstract contract.

One way to resolve this in the subinterface:

```java
interface ResolvedLabel extends RequiredLabel, DefaultLabel {
    @Override
    default String label() {
        return DefaultLabel.super.label();
    }
}
```

This is a valid illustrative definition: `ResolvedLabel` actively overrides the method and selects `DefaultLabel`'s behavior. For a **class** implementing these peer interfaces, a suitable concrete override can be written:

```java
class ResolvedLabelClass implements RequiredLabel, DefaultLabel {
    @Override
    public String label() {
        return DefaultLabel.super.label();
    }
}
```

The class can also define its own behavior instead of delegating to a default method. **Conclusion:** "if there is a default, the abstract method in the other interface will be satisfied automatically" is a dangerous assumption. Check the override relationship and resolve it proactively.

## 6. A Subinterface Can Make a Default Method Abstract Again

A subinterface does not have to preserve the superinterface's default implementation. It can **redeclare** a default method as abstract to require implementing classes to supply one:

```java
interface OptionalLabel {
    default String label() {
        return "basic";
    }
}

interface ExplicitLabel extends OptionalLabel {
    @Override
    String label(); // becomes abstract again
}

class ExplicitCard implements ExplicitLabel {
    @Override
    public String label() {
        return "explicit";
    }
}
```

This is an illustrative definition. `new ExplicitCard().label()` returns `"explicit"`. If the override is omitted in this non-abstract class, the compiler reports an error because `ExplicitLabel` requires providing an implementation.

This capability is useful when **a specialized interface wants a stricter contract**: the superinterface has a generic fallback, whereas the subinterface rejects that generic fallback and forces implementers to decide.

Note: even when redeclared abstract, **it is still an override** of the same signature in the hierarchy and does not automatically create a new overload. If the interface has other abstract methods, whether it remains a functional interface is determined by its set of abstract methods under SAM rules, not merely by counting declarations.

## 7. A Subinterface Only Overrides the Exact Signature, Not "Swallowing" Other Overloads

**Overriding** and **overloading** are two distinct relationships:

- *Override:* a method in a subtype overrides a matching declaration based on signature relationship (*subsignature*), compatible return type, and related constraints.
- *Overload:* multiple methods sharing a name but having **different parameter lists**. They are distinct methods and can coexist.

Example:

```java
interface Formatter {
    default String render(Object value) {
        return "Object";
    }

    default String render(String value) {
        return "String";
    }
}

interface DetailedFormatter extends Formatter {
    @Override
    default String render(String value) {
        return "Detailed String";
    }
}
```

This is an illustrative definition. `DetailedFormatter` **only overrides** `render(String)`; it still inherits `render(Object)`. Having `render` in the subinterface does not make all overloads with the same name disappear.

In code:

```java
class Printer implements DetailedFormatter {}

Printer printer = new Printer();
String text = "Java";
Object obj = text;

System.out.println(printer.render(text)); // Detailed String
System.out.println(printer.render(obj));  // Object
```

This snippet depends on the definitions above. Java selects between `render(String)` and `render(Object)` based on the **compile-time type of the argument**. Variable `obj` holds an actual `String`, but its **declared type is `Object`**, so the `render(Object)` overload is chosen at compile time.

## 8. A Java Invocation Involves Two Steps: Overload Resolution and Overriding Dispatch

When encountering `object.method(argument)`, reason in order:

1. **Compile time:** find accessible methods with a matching name; determine which methods are applicable given argument types, parameter count, generic type inference, boxing/unboxing, or varargs if any. From those, select the *most-specific applicable method* under overload resolution rules.
2. **Runtime:** if the selected method is an overridable instance method, the JVM uses the appropriate implementation for the **actual runtime type of the receiving object**. An interface default method can be the inherited implementation if no class override or more specific method exists.

The two meanings of the word **"specific"** are not identical:

| Context | What does "specific" mean? | What decides it? |
| --- | --- | --- |
| Choosing default between parent and child interface | Inheritance/override relationship between interfaces | More specific subinterface |
| Choosing overload `show(Object)` vs `show(String)` | Applicable method more specific by parameter type | Static type of argument expressions, overload rules |
| Choosing body of overridden instance method | Implementation matching runtime object | Dynamic method dispatch |
| Conflict of defaults from peer interfaces | No safe default choice | Explicit override |

### Example of Selecting Overloads by Static Type

```java
static String describe(Object value) { return "Object"; }
static String describe(CharSequence value) { return "CharSequence"; }
static String describe(String value) { return "String"; }

// When placed inside a class method:
String s = "Java";
CharSequence cs = s;
Object o = s;

System.out.println(describe(s));  // String
System.out.println(describe(cs)); // CharSequence
System.out.println(describe(o));  // Object
```

This illustrative snippet has static methods and statements that must be placed in a valid class/method. **The same `"Java"` object** with three different static parameter types leads to **three different overloads selected**. The fact that the runtime object is a `String` does not cause `describe(o)` to pick `describe(String)`.

### Example of Overriding Dispatch

```java
interface Greeting {
    default String message() { return "hello"; }
}

interface WarmGreeting extends Greeting {
    @Override
    default String message() { return "hello again"; }
}

class Greeter implements WarmGreeting {}

Greeting g = new Greeter();
System.out.println(g.message()); // hello again
```

This is an illustration. The compiler resolved `Greeting.message()` as the method for the call, while the executed body is the implementation overridden in `WarmGreeting`.

### `null` and Overloads Can Cause Ambiguity

```java
static String pick(String value)  { return "string"; }
static String pick(Integer value) { return "integer"; }

// ERROR: pick(null) is ambiguous between two unrelated overloads.
// CORRECT: cast if you genuinely need to specify the overload.
String selected = pick((String) null);
```

This is an illustrative example. `String` and `Integer` have no direct subtype relationship, so neither applicable overload is more specific than the other for the argument `null`. An explicit cast or differently named API removes the ambiguity. Do not use the "which interface is more specific" rule to deduce overload outcomes in this case.

## 9. Class Beating Default Does Not Mean Static Methods Compete

A `static` method in an interface is not an instance default method, and is not inherited like a default method. Example:

```java
interface Factory {
    static String id() {
        return "factory";
    }

    default String display() {
        return "display";
    }
}

interface DetailedFactory extends Factory {}

// CORRECT:
String key = Factory.id();

// ERROR: DetailedFactory.id() (static methods are not inherited).
// ERROR: new SomeImplementation().id() (cannot call interface static method via instance).
```

This is an illustrative snippet; statements must be placed in a valid context. `Factory.id()` is accessed via the interface name that declares it. `DetailedFactory` inherits the default method `display`, but does not automatically gain static method `id`. Do not confuse **method hiding** of class static methods with **overriding** of instance/default methods.

Similarly, **private interface methods**, introduced in Java 9, are internal helpers used within the interface body; they are not inherited or overridden like public default methods. Do not include them when resolving a public call from an implementing class.

## 10. Signature, Return Type, and Generics Must Also Be Valid

Two methods sharing **the same name** is not enough to constitute an override. Java checks parameter signatures, *subsignature* rules for generic methods, and validity constraints such as return-type substitutability.

### Covariant Return Type

```java
interface Metric {
    Number value();
}

interface IntegerMetric extends Metric {
    @Override
    Integer value();
}

class CountMetric implements IntegerMetric {
    @Override
    public Integer value() {
        return 42;
    }
}
```

This is an illustrative definition. `Integer` is a subtype of `Number`, so the **covariant** return type is valid. `new CountMetric().value()` returns `Integer.valueOf(42)`. A class or interface cannot arbitrarily change the return type to an incompatible type when overriding the same signature.

### Changing Only Return Type Does Not Create a Valid Overload

```java
// ERROR: same name, same parameters, differing only in return type.
// interface Broken {
//     String read();
//     Integer read();
// }
```

This illustrates a compile-time error. Overloads are based on the **parameter list**, not distinguished solely by return type.

### Generic Erasure Can Cause Name Clashes

```java
// ERROR: two methods have the same erasure List after removing type parameters.
// interface Broken {
//     void handle(java.util.List<String> names);
//     void handle(java.util.List<Integer> ids);
// }
```

This is an illustrative example. Java generics use type erasure; two overloads differing only by type argument such as `List<String>` and `List<Integer>` cannot coexist with the same erased signature. When designing APIs with multiple generic interfaces, examine erasure and return types before assuming methods will inherit or override "naturally."

## 11. Complete Java 17+ Program

The following program illustrates all major cases in one file: a subinterface overriding a default, calling through a parent interface, **class wins**, two peer default methods resolved explicitly, a subinterface making a default abstract, and overload resolution based on static type.

Save as **InterfaceSpecificityDemo.java**:

```java
public class InterfaceSpecificityDemo {

    interface Label {
        default String label() {
            return "root";
        }
    }

    interface DetailedLabel extends Label {
        @Override
        default String label() {
            return "specific";
        }
    }

    static final class DetailedService
            implements Label, DetailedLabel {
    }

    static class ParentService {
        public String label() {
            return "class";
        }
    }

    interface HasLabel {
        default String label() {
            return "interface";
        }
    }

    static final class ClassPreferred
            extends ParentService implements HasLabel {
    }

    interface Left {
        default String action() {
            return "L";
        }
    }

    interface Right {
        default String action() {
            return "R";
        }
    }

    static final class Resolved implements Left, Right {
        @Override
        public String action() {
            return Left.super.action() + "/" + Right.super.action();
        }
    }

    interface Header {
        default String title() {
            return "header";
        }
    }

    interface StrictHeader extends Header {
        @Override
        String title(); // re-abstract default method
    }

    static final class StrictService implements StrictHeader {
        @Override
        public String title() {
            return "required";
        }
    }

    static String choose(Object value) {
        return "Object";
    }

    static String choose(CharSequence value) {
        return "CharSequence";
    }

    static String choose(String value) {
        return "String";
    }

    public static void main(String[] args) {
        DetailedService detailed = new DetailedService();
        Label asParent = detailed;

        System.out.println("direct: " + detailed.label());
        System.out.println("via parent: " + asParent.label());
        System.out.println("class wins: " +
                new ClassPreferred().label());
        System.out.println("conflict resolved: " +
                new Resolved().action());
        System.out.println("reabstracted: " +
                new StrictService().title());

        String text = "Java";
        CharSequence sequence = text;
        Object object = text;

        System.out.println("overload String: " + choose(text));
        System.out.println("overload CharSequence: " +
                choose(sequence));
        System.out.println("overload Object: " + choose(object));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac InterfaceSpecificityDemo.java
java InterfaceSpecificityDemo
```

**Expected output:**

```text
direct: specific
via parent: specific
class wins: class
conflict resolved: L/R
reabstracted: required
overload String: String
overload CharSequence: CharSequence
overload Object: Object
```

**Explanation:**

1. `DetailedLabel extends Label` and overrides `label`, so `DetailedService` uses `specific`, even when the reference variable is declared as `Label`.
2. `ClassPreferred` inherits `ParentService.label`; the class method takes effect instead of `HasLabel`'s default method.
3. `Resolved` receives two default methods from peer `Left` and `Right`, so it **must override**; it specifies both via `Left.super.action()`/`Right.super.action()`.
4. `StrictHeader` turns default `Header.title` back into abstract, forcing `StrictService` to supply an implementation, hence printing `required`.
5. The three calls to `choose` receive the same `String` object, but the argument variables have three different static types: `String`, `CharSequence`, and `Object`. That is **overloading**, not selecting a default method by a more specific interface.

## 12. Common Mistakes and How to Resolve Them

| Misconception or code pattern | Problem | Resolution |
| --- | --- | --- |
| "The interface listed later in `implements` wins" | Listing order does not resolve conflicts | Check extends/override relationships; override explicitly if independent |
| "Cast to parent interface to call parent default body" | Dynamic dispatch still selects the actual override | Design explicit delegation methods; use `Interface.super` in valid contexts |
| "Two default methods with identical bodies are accepted by Java" | Conflicts are about declarations, not body comparison | Write an override |
| "A default method automatically satisfies an abstract method from a peer interface" | Java does not assume two interface contracts are compatible | Choose behavior with an overriding declaration |
| "A class method gets overridden by an interface default method" | Contradicts class-priority rules | Check class/superclass instance methods |
| "Subinterface overriding `format(String)` loses `format(Object)`" | Overriding is per signature, not by name | Inspect each overload individually |
| "Runtime object is `String`, so `f(String)` is always selected" | Overload resolution selects by static type | Inspect declared argument types and applicability |
| "Interface static methods are inherited like defaults" | Static interface methods are not inherited like defaults | Call using the declaring interface name |
| "Differing only by return type creates two overloads" | Java does not distinguish overloads by return type alone | Change parameter list or method name |
| "Two overloads `List<String>` and `List<Integer>` are valid" | Erasure causes a name clash | Design API with different names or type models |

### Workflow for Debugging an Interface Conflict

1. Write down the **full signature** of the method: name, parameters, generic types/erasure, return type, visibility.
2. Diagram the type relationships: which interface **extends** which interface; which class **extends** which superclass and **implements** which interfaces.
3. For the same signature, check whether a subinterface **overrides** the superinterface's method.
4. Look for a matching instance method in the class/superclass; if found, check the access contract and prioritize the class.
5. If two peer default declarations exist (or an unrelated default–abstract pair), add an active override and decide the behavior.
6. If multiple **parameter lists** exist, resolve overloading via static types at the call site; do not confuse it with default conflicts.
7. Test compilation with a minimal example; add test cases for parent-typed variables, child-typed variables, multiple overloads, and `null` when needed.

## 13. Applications in Modern API Design

### Extending a Public Interface with Default Methods

Default methods help add shared behavior without forcing every implementing class to change immediately, yet can also cause conflicts when a class implements multiple interfaces. Before adding a default method to a library, check matching names/signatures in other interfaces that library consumers commonly implement.

One way to lower risk is to choose **domain-meaningful names** instead of overly generic names like `process()`, `handle()`. Although conflicts can be resolved via overriding, an API is easier to understand when users do not have to memorize many method-selection rules for routine operations.

### Placing Override Methods Where Decisions Are Expressed

When two interfaces represent two different policies, do not assume one interface wins because it sits "closer" in source code. Write an override in the implementing class or combined interface to explain why a choice was made, and test both contracts. A `default` helper can be called via `InterfaceName.super.method()` where context allows; this is an **explicit** choice, not accidental dispatch.

### Functional Interfaces with Default Methods

An interface remains a functional interface when it has exactly **one functional abstract method** even if it also has multiple default methods. A subinterface overriding a default method to specialize auxiliary behavior **does not break lambda usability**, as long as SAM rules remain satisfied:

```java
@FunctionalInterface
interface Rule {
    boolean test(String input);

    default String description() {
        return "general rule";
    }
}

@FunctionalInterface
interface NamedRule extends Rule {
    @Override
    default String description() {
        return "named rule";
    }
}

NamedRule rule = value -> value != null && !value.isEmpty();
System.out.println(rule.description()); // named rule
```

This is an **illustrative snippet**, requiring interfaces and statements to be placed in valid file locations. `NamedRule` specializing `description` is valid; the functional method remains `test`. If a subinterface adds an independent abstract method, it may stop being functional, so `@FunctionalInterface` helps the compiler verify intent.

## 14. Exercises with Guided Answers

**Exercise 1 — Subinterface and superinterface.** Given `A` with `default String name(){return "A";}` and `B extends A` overriding to return `"B"`. Class `C implements B`. For `A x = new C();`, what does `x.name()` return? **Answer:** `"B"` because `B.name` overrides `A.name` and dynamic dispatch uses the object's implementation.

**Exercise 2 — Two paths to one declaration.** `Root` declares `default ping`, `Left extends Root`, `Right extends Root`, class `Both implements Left,Right`. Is an override required? **Answer:** no, if both branches merely inherit the same `Root.ping` declaration.

**Exercise 3 — Two independent defaults.** Separate `Left` and `Right` both declare `default ping()`. A class implements both without overriding. Does it compile? **Answer:** no. Write an override that can call `Left.super.ping()` or `Right.super.ping()` in the class where call conditions are valid.

**Exercise 4 — Class wins.** `Parent` has `public String id(){return "P";}`, interface `Named` has `default String id(){return "I";}`, class `Child extends Parent implements Named`. Result? **Answer:** `"P"`.

**Exercise 5 — Distinguishing overloads.** Given `show(Object)` and `show(String)`. Variable `Object x = "hello";`; which method does `show(x)` call? **Answer:** `show(Object)` because overload selection uses static type `Object`. Assigning to `String s` selects `show(String)`.

**Exercise 6 — Re-abstracting.** `Base` has default `String label()`, `Strict extends Base` declares `String label();` without a body. What must a class implementing `Strict` do? **Answer:** define a valid `public String label()` implementation or be an abstract class.

**Exercise 7 — Generic erasure.** Can you write both `accept(List<String>)` and `accept(List<Integer>)` simultaneously in one interface? **Answer:** no; erasure makes both signatures identical. Rename or redesign the contract.

## 15. Quick Summary

- **Subinterface overrides parent's method** ⇒ the more specific method takes effect; casting to parent does not force calling the parent body.
- **Superclass/class has a matching instance method** ⇒ the class implementation takes priority over the interface default method, subject to valid override and visibility rules.
- **Two independent default methods with the same signature** ⇒ no automatic choice; override explicitly.
- **Default + abstract from unrelated interfaces** ⇒ do not assume automatic compatibility; declare an override to confirm the choice.
- **Diamond inheritance paths to the same method** ⇒ do not inherently create a conflict.
- **Overloads are chosen at compile time; overrides are dispatched at runtime** ⇒ know both the argument's static type and the receiver's actual runtime type.
- **Static/private interface methods** do not participate in default selection like public instance methods.
- The rules above are defined by the JLS and continue to apply in Java 17+ and modern JDKs.

### Official References

- [JLS `9.4.1 — Interface Method Inheritance and Overriding`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1)
- [JLS `9.4.1.3 — Inheriting Methods with Override-Equivalent Signatures`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1.3)
- [JLS `8.4.8 — Inheritance, Overriding, and Hiding`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8)
- [JLS `15.12 — Method Invocation Expressions and Overload Resolution`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12)
- [JLS `9.8 — Functional Interfaces`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.8)
