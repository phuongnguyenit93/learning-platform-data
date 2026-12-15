# Class Method Priority Rules When Implementing Interfaces in Java

Since Java 8, an interface can declare a **`default method`**: an instance method with a built-in body, designed to provide default behavior for implementing classes. This mechanism makes it possible to add new behavior to an interface in many cases without forcing every existing implementing class to rewrite the method. However, when both a **class** and an **interface** provide methods with override-equivalent signatures, Java must decide which method is used.

The central rule is **"class methods win over interface defaults" — a valid class instance method takes precedence over the corresponding `default` method of an interface**. If a class implementing an interface already has a matching concrete method, declared directly or inherited from a superclass, then the class's method determines the behavior when invoked. This rule remains part of the current Java Language Specification; it is not a temporary Java 8 workaround.

Example:

```java
interface Greeter {
    default String greet() {
        return "Hello from interface";
    }
}

class Parent {
    public String greet() {
        return "Hello from class";
    }
}

class Child extends Parent implements Greeter {
}
```

`Child` does not redeclare `greet()`, but **inherits the public concrete method from `Parent`**. Therefore:

```java
Child child = new Child();
System.out.println(child.greet()); // Hello from class
```

This article explains **why the class takes priority**, the true scope of the rule, important exceptions such as an **abstract method of a superclass**, how to handle **two interfaces with colliding defaults**, and how to avoid design bugs when changing APIs.

## 1. Background: What Is an Interface `default` Method?

In modern Java, an interface can declare abstract methods, `default` methods, `static` methods, and `private` methods (since Java 9). A `default` method is an instance method with a body:

```java
interface Notifier {
    default String channel() {
        return "email";
    }
}
```

An implementing class does not have to override it:

```java
class BasicNotifier implements Notifier {
}

String channel = new BasicNotifier().channel(); // "email"
```

If a class defines its own method satisfying the same contract, the class's method will be called:

```java
class SmsNotifier implements Notifier {
    @Override
    public String channel() {
        return "sms";
    }
}

String channel = new SmsNotifier().channel(); // "sms"
```

**Distinction:** `default` differs from `static`. An interface `static` method is invoked using the interface name, such as `Notifier.someStaticMethod()` if that method exists; it is not a default instance method inherited by objects through the same mechanism.

The short examples above are **illustrative snippets in a valid Java context**, not complete standalone files. A complete runnable program is presented in Section 9.

## 2. Main Rule: Concrete Methods in a Class Take Priority

Keep this order of reasoning in mind:

1. Check whether the concrete class **declares a matching instance method**.
2. If not, check the **superclass chain** for an inherited matching concrete instance method.
3. If a valid class method already exists, that method takes priority over an interface `default` with an override-equivalent signature.
4. Only if there is no concrete class method do you consider `default` methods inherited from interfaces, specificity among interfaces, and possible conflicts.
5. Always check **signature, return type, access visibility, `throws`, and overriding rules**; merely sharing a name does not make it valid.

Example of a class declaring the method directly:

```java
interface Message {
    default String text() {
        return "interface";
    }
}

class DirectMessage implements Message {
    @Override
    public String text() {
        return "class";
    }
}
```

`new DirectMessage().text()` returns `"class"`.

This is a clear **class self-override** case with no ambiguity. A more confusing case is when **the subclass does not override**, yet inherits the method from a superclass.

### 2.1. Methods Inherited from a Superclass Also Take Priority

```java
interface Named {
    default String name() {
        return "from interface";
    }
}

class Base {
    public String name() {
        return "from superclass";
    }
}

class Derived extends Base implements Named {
}
```

`Derived` inherits `Base.name()`, so:

```java
Derived value = new Derived();
System.out.println(value.name()); // from superclass
```

The key point is that **`Base` does not need to know the `Named` interface exists**. `Derived` also does not need to redeclare `name()` for the class priority rule to take effect. This behavior preserves the class hierarchy's behavior when an interface adds a default method with a matching signature.

### 2.2. Calling Through an Interface-Typed Variable Still Uses the Class Method

A common misconception: "If you cast the object to the interface, Java will call the default method." Incorrect. Instance method calls still use dynamic dispatch to select the object's implementation:

```java
Named named = new Derived();
System.out.println(named.name()); // from superclass
```

Casting `(Named) value` **does not change the object's implementation**; it only changes the static type the compiler uses to check the call. In the case above, `Base.name()` is the method selected for execution.

Therefore, do not use casting to an interface as a way to "bypass" the class implementation to invoke a default.

## 3. Why Does Java Place Classes Above Interfaces?

Interfaces serve to declare a **contract**, while default methods supply a reusable implementation when a class does not yet have a matching method. Meanwhile, a class declaring or inheriting a concrete method usually represents **the existing behavior of the class hierarchy**.

If a library adds a new default method to an interface and Java suddenly replaced a method a superclass already supplied, existing programs could change behavior unexpectedly. The class-priority rule helps prevent that situation in contract-compatible cases.

However, it **does not guarantee every interface change is backward-compatible**. Adding a default method can still cause conflicts with another interface, override validity errors, or compatibility issues in a specific design. Always test implementing classes when extending public interfaces.

## 4. The Class-Priority Rule Does NOT Remove Contract Requirements

Saying "class wins" does not mean any same-named method in a class automatically fits. For a class method to genuinely satisfy a public interface instance method, it must have an appropriate overriding signature and obey Java's constraints.

### 4.1. Access Visibility Must Not Be Narrower

Abstract and default instance methods of an interface are normally **`public`**. A class method implementing or overriding them must have sufficient access. The following example is intentionally invalid:

```java
interface Visible {
    default String label() {
        return "interface";
    }
}

class TooNarrow implements Visible {
    // DOES NOT COMPILE: package-private visibility is narrower than public.
    String label() {
        return "class";
    }
}
```

Java will not "ignore the class method and automatically use the default." A definition whose signature overrides a public method with narrower access is a **compile error**. Fix by declaring it `public`:

```java
class Correct implements Visible {
    @Override
    public String label() {
        return "class";
    }
}
```

A `private` or `static` method also cannot be arbitrarily used to replace a matching public instance method of an interface. Overriding and static/instance rules must still be obeyed.

### 4.2. Return Type and Checked Exceptions Must Be Valid

If an interface has `default String label()`, a class cannot override it with an incompatible return type like `int label()`. Java allows **covariant return types** for reference types when overriding rules are met, but does not allow arbitrarily changing types.

Similarly, an overriding method cannot broaden the set of **checked exceptions** beyond the overridden contract. For example:

```java
interface Readable {
    default String read() {
        return "default";
    }
}

// DOES NOT COMPILE if this declaration is used:
// class Reader implements Readable {
//     @Override
//     public String read() throws java.io.IOException {
//         return "file";
//     }
// }
```

Reason: `Readable.read()` does not declare `throws IOException`. Even when "class wins," the overriding signature must still satisfy the interface's contract. `RuntimeException` is an unchecked exception and follows different rules regarding declaration requirements.

### 4.3. Same Name with Different Parameter List Is Overloading, Not Overriding

```java
interface Converter {
    default String convert(String value) {
        return "interface:" + value;
    }
}

class BaseConverter {
    public String convert(int number) {
        return "class:" + number;
    }
}

class ConverterImpl extends BaseConverter implements Converter {
}
```

Here `convert(int)` and `convert(String)` have **different signatures**; they are overloads and do not compete for the same override slot. Therefore:

```java
ConverterImpl c = new ConverterImpl();
System.out.println(c.convert(7));       // class:7
System.out.println(c.convert("Java"));  // interface:Java
```

Do not apply the slogan "class wins" merely because two methods share the name `convert`. You must compare **override-equivalent signatures** (same name and equivalent parameters under Java rules, taking generics/erasure into account when relevant).

## 5. Important Case: An `abstract` Method from a Superclass

This point is often underexplained. **A superclass having a matching `abstract` method can prevent an interface default method from serving as an automatic implementation**. In that case, a concrete class must provide a valid implementation; do not conclude "the interface has a default so that is enough."

Example:

```java
abstract class AbstractBase {
    public abstract String getValue();
}

interface HasDefault {
    default String getValue() {
        return "interface default";
    }
}

// DOES NOT COMPILE: ConcreteMissing has not implemented
// AbstractBase's abstract getValue() method.
// class ConcreteMissing extends AbstractBase implements HasDefault {
// }
```

How to fix:

```java
class ConcreteValue extends AbstractBase implements HasDefault {
    @Override
    public String getValue() {
        return "implemented in class";
    }
}
```

`new ConcreteValue().getValue()` returns `"implemented in class"`.

Careful explanation: in the Java Language Specification, the presence of an abstract method declared in a superclass has specific rules when a class inherits equivalent methods from an interface. It is not simply "the abstract method runs instead of the default method"; **an abstract method has no body to run**. Contractually, the abstract requirement from the class hierarchy is not treated as satisfied solely by the default in this scenario.

If the subclass itself has implemented a matching concrete method, that concrete method fulfills the obligation, becoming an ordinary instance of the class-priority rule.

### 5.1. An Abstract Class Can Still Carry Unfulfilled Obligations

An intermediate abstract class can continue carrying the obligation to provide `getValue()`. There is no need to force it to be concrete if no suitable implementation exists yet:

```java
abstract class Intermediate
        extends AbstractBase implements HasDefault {
    // Remains abstract.
}
```

This snippet illustrates a context containing the `AbstractBase` and `HasDefault` declarations above. Concrete subclasses of `Intermediate` must still satisfy the abstract method.

## 6. If There Is No Class Method: Which Interface Default Is Chosen?

The class-priority rule solves only part of the picture. When no matching concrete class method exists, Java examines the interface inheritance hierarchy.

### 6.1. More Specific Subinterface Takes Priority

Suppose a subinterface overrides its parent interface's default:

```java
interface BasicGreeting {
    default String greet() {
        return "basic";
    }
}

interface FriendlyGreeting extends BasicGreeting {
    @Override
    default String greet() {
        return "friendly";
    }
}

class FriendlyUser implements FriendlyGreeting {
}
```

`new FriendlyUser().greet()` returns `"friendly"`. `FriendlyGreeting.greet()` overrides the parent interface's version and is the more specific choice. There is no conflict between **two independent defaults** here, because they share an inheritance relationship and the subinterface default overrides the parent default.

A class implementing both `BasicGreeting` and `FriendlyGreeting` also does not create two independent defaults: the subinterface's method still overrides the parent interface's method in that structure.

### 6.2. Two Unrelated Interfaces with Same-Signature Defaults: Conflict Must Be Resolved

```java
interface Left {
    default String side() {
        return "left";
    }
}

interface Right {
    default String side() {
        return "right";
    }
}

// DOES NOT COMPILE: two independent defaults conflict.
// class Ambiguous implements Left, Right {
// }
```

The class must **override the method** and decide how to combine or choose behavior:

```java
class Resolved implements Left, Right {
    @Override
    public String side() {
        return Left.super.side() + "+" + Right.super.side();
    }
}
```

`new Resolved().side()` returns `"left+right"`. The syntax `Left.super.side()` and `Right.super.side()` is used in the context of directly implementing the corresponding interfaces to explicitly invoke the chosen defaults.

Do not treat the order in `implements Left, Right` as a priority order. Java **does not** automatically pick the interface listed first.

### 6.3. If a Matching Concrete Method Exists from a Superclass, a Two-Default Conflict Can Be Resolved by Class Rules

```java
class BaseSide {
    public String side() {
        return "base";
    }
}

class BothWithBase extends BaseSide implements Left, Right {
}
```

`new BothWithBase().side()` returns `"base"`. Here there is a matching public concrete instance method from `BaseSide`, so the class does not need to override merely to pick between the two defaults `Left` and `Right`.

Contrast with `Ambiguous`: `Ambiguous` lacks a matching class method, so the compiler cannot pick one of the two independent defaults automatically.

### 6.4. An Abstract Interface and an Independent Default Interface Also Need Attention

Do not assert "as long as there is one default with the same signature, the compiler will use it." If two interfaces **without an appropriate override relationship** provide an abstract method and a default with override-equivalent signatures, a conflict error can also occur when a class tries to inherit both.

```java
interface Required {
    String status();
}

interface Provided {
    default String status() {
        return "provided";
    }
}

// DOES NOT COMPILE: inherited method conflict.
// class MissingResolution implements Required, Provided {
// }
```

The class can resolve this with a valid implementation:

```java
class StatusResolved implements Required, Provided {
    @Override
    public String status() {
        return "resolved";
    }
}
```

Clearly distinguish this scenario from a subinterface overriding/resolving a parent's method, and from an abstract method declared in a **superclass** (Section 5).

## 7. Differences Between `Object` and Interface Defaults

Every Java class (except `Object` itself) resides in a hierarchy rooted at `Object`. Public methods such as `toString()`, `equals(Object)`, and `hashCode()` hold a special place in Java.

An interface **cannot declare a default method with a signature override-equivalent to a non-private method of `Object`**. The following example is a compile error:

```java
interface BadDescription {
    // DOES NOT COMPILE:
    // default String toString() {
    //     return "from interface";
    // }
}
```

The snippet above is commented out to highlight the rule; as written, `BadDescription` is an empty interface that compiles, but uncommenting `default toString()` produces an error.

If you want objects to have a custom string representation, the class should override `toString()`:

```java
interface Described {
    default String description() {
        return "description from interface";
    }
}

class RecordLike implements Described {
    @Override
    public String toString() {
        return description();
    }
}
```

`description()` is a different name that does not collide with `Object.toString()`. `RecordLike.toString()` is a class-defined method; it can call the interface's default `description()` without the interface trying to override `Object`.

Note: an interface may **abstractly declare** methods compatible with `Object` in situations permitted by Java; the key prohibition here is declaring a **`default`** equivalent to a non-private `Object` method. Do not conflate these two points into "an interface cannot mention `toString`."

## 8. Explicitly Invoking Superclass and Interface Methods

### 8.1. `super.method()` Is a Superclass Call

If a subclass overrides a method and wants to call the superclass implementation, use `super.method()`:

```java
interface Greeting {
    default String greeting() {
        return "interface";
    }
}

class GreeterBase {
    public String greeting() {
        return "base";
    }
}

class SpecialGreeter extends GreeterBase implements Greeting {
    @Override
    public String greeting() {
        return "special>" + super.greeting();
    }
}
```

`new SpecialGreeter().greeting()` is `"special>base"`. `super.greeting()` calls along the superclass chain; it does not implicitly instruct Java to call `Greeting`'s default.

### 8.2. `InterfaceName.super.method()` Selects a Specific Default When Valid

The syntax `Left.super.side()` in `Resolved implements Left, Right` (Section 6) is used to choose a default method from a direct superinterface where Java rules permit. It is useful when intentionally coordinating two interfaces:

```java
class PreferLeft implements Left, Right {
    @Override
    public String side() {
        return Left.super.side();
    }
}
```

`new PreferLeft().side()` returns `"left"`. This is a deliberate decision by the class, not a compiler default priority.

Do not confuse this syntax with casting `((Left) object).side()`. Casting **does not** force execution of `Left`'s default `side`; a normal call still dispatches according to the object's implementation.

### 8.3. Should You Call a Default When a Class Method Has Already Won?

Sometimes code wants to reuse part of an interface's default behavior. In that case, you can override in the class and call `InterfaceName.super.method()` if the context satisfies JLS constraints (notably that the interface is valid in the direct superinterface list and not shadowed by a more specific interface override).

However, only invoke it explicitly when it is **genuinely a business choice**, rather than trying to force the compiler to bypass the class-wins rule. If inheritance relationships become complex, a clearer solution is often extracting shared behavior into a separate method or composed object.

## 9. Complete Java Program Verifying the Rules

Create the file **`ClassMethodPriorityDemo.java`**. The program uses `default` syntax available since Java 8 and supported APIs; compile and run on JDK 17+ (while remaining Java 8–compatible).

```java
public class ClassMethodPriorityDemo {

    interface Greeter {
        default String greet() {
            return "interface";
        }
    }

    static class Parent {
        public String greet() {
            return "class";
        }
    }

    static class Child extends Parent implements Greeter {
        // Inherits method from Parent, no override needed.
    }

    static class Direct implements Greeter {
        @Override
        public String greet() {
            return "direct";
        }
    }

    interface Basic {
        default String label() {
            return "basic";
        }
    }

    interface Specific extends Basic {
        @Override
        default String label() {
            return "specific";
        }
    }

    static class SpecificImpl implements Specific {
    }

    interface Left {
        default String side() {
            return "left";
        }
    }

    interface Right {
        default String side() {
            return "right";
        }
    }

    static class Resolved implements Left, Right {
        @Override
        public String side() {
            return Left.super.side() + "+" + Right.super.side();
        }
    }

    static class SideBase {
        public String side() {
            return "base";
        }
    }

    static class BothWithBase extends SideBase
            implements Left, Right {
    }

    static abstract class AbstractBase {
        public abstract String value();
    }

    interface WithValue {
        default String value() {
            return "default value";
        }
    }

    static class ConcreteValue extends AbstractBase
            implements WithValue {
        @Override
        public String value() {
            return "implemented";
        }
    }

    public static void main(String[] args) {
        Child child = new Child();

        System.out.println("Inherited class: " + child.greet());

        Greeter interfaceView = child;
        System.out.println("Interface view: "
                + interfaceView.greet());

        System.out.println("Direct class: "
                + new Direct().greet());

        System.out.println("Specific interface: "
                + new SpecificImpl().label());

        System.out.println("Resolved defaults: "
                + new Resolved().side());

        System.out.println("Two defaults with class: "
                + new BothWithBase().side());

        System.out.println("Abstract obligation: "
                + new ConcreteValue().value());
    }
}
```

Compile and run:

```bash
javac ClassMethodPriorityDemo.java
java ClassMethodPriorityDemo
```

**Exact stdout:**

```text
Inherited class: class
Interface view: class
Direct class: direct
Specific interface: specific
Resolved defaults: left+right
Two defaults with class: base
Abstract obligation: implemented
```

Explanation of results:

1. `Child` inherits `Parent.greet()`; the concrete class method takes priority over the default `Greeter.greet()`. Thus the first line prints `class`.
2. A reference of type `Greeter` points to the same `Child` object; dispatch still calls the class method, so the second line is also `class`.
3. `Direct` declares its own override and returns `direct`.
4. `Specific` is a subinterface overriding `Basic.label()`, so `SpecificImpl` uses the more specific default and prints `specific`.
5. `Resolved` resolves two independent defaults using `Left.super.side()` plus `Right.super.side()`, giving `left+right`.
6. `BothWithBase` has a public concrete `SideBase.side()`, so it does not need to resolve the two `Left`/`Right` defaults manually; prints `base`.
7. `ConcreteValue` implements `AbstractBase`'s abstract obligation instead of automatically using `WithValue.value()`'s default; prints `implemented`.

Because the methods return constant strings and the program has no network I/O, randomness, or non-deterministic collection ordering, the stdout above can be verified directly.

## 10. Summary Decision Table

| Scenario | What Java does | What you should do |
| --- | --- | --- |
| Class declares a public concrete method matching the interface default signature | Uses the class method | Use `@Override` to make intent clear |
| Class inherits a public concrete method from a superclass | Class method takes precedence | Test when adding new interfaces |
| Calling variable is interface-typed, but object belongs to the class above | Still dispatches to the class implementation | Do not cast to look for the default |
| Superclass declares an equivalent abstract method | Default does not automatically erase the abstract obligation | Concrete class must implement |
| Subinterface overrides parent interface's default | Subinterface default takes effect | Organize inheritance relationships cleanly |
| Two unrelated interfaces share the same default | Conflict if no resolving class method exists | Override and select/combine explicitly |
| Two interfaces share a default, but a matching public concrete superclass method exists | Class method takes precedence | No override needed merely to pick an interface |
| Two independent interfaces, one abstract and one matching default | Can conflict when inherited | Override in the class or redesign the hierarchy |
| Class method shares the name but has different parameters | Overload, not override | Check exact signatures |
| Class method has narrower access than the interface method | Override/implementation error | Use appropriate access, typically `public` |
| Incompatible return type or checked `throws` | Compile error | Maintain a valid override contract |
| Interface tries to declare `default toString()` | Invalid | Override `toString()` in the class or use another method name |

## 11. Common Mistakes

### Mistake 1 — "The interface listed first in `implements` wins"

There is no priority rule based on written position:

```java
class Example implements Left, Right {
    @Override
    public String side() {
        return Right.super.side();
    }
}
```

Here the result is `right` because **the class chose it itself**, not because `Right` was written on the right or left. If the class omits the override and has no other matching class method, the two independent defaults will conflict.

### Mistake 2 — "You can cast to invoke the default"

`((Greeter) child).greet()` still invokes the implementation in `Parent` in Section 9's example. Variable type does not alter instance method dispatch behavior.

### Mistake 3 — "A superclass `abstract` method can run and beat a default"

`abstract` only declares a contract and has no body. It can prevent a default from automatically satisfying the method, yet a concrete class must still supply an implementation. Do not say "the abstract method runs."

### Mistake 4 — "Same name means the same method"

`convert(int)` and `convert(String)` have different signatures; they do not create an override conflict merely by sharing a name. Especially with generics, also check erasure and override-equivalent rules.

### Mistake 5 — "Class wins means any class method is valid"

An overriding method must satisfy access, return type, checked exceptions, static/instance, and other rules. Java reports a compile error when the contract is violated, rather than arbitrarily falling back to the default.

### Mistake 6 — "Default methods are the modern way to override `Object.toString` in an interface"

Java does not allow declaring a `default` override-equivalent to corresponding non-private methods of `Object`. Place shared behavior under another name or override `toString` in the class.

### Mistake 7 — "Adding a default is guaranteed not to break clients"

Adding a default aids compatibility in many situations, but does not guarantee all class/interface hierarchies will continue compiling. Watch especially for conflicts with independent interfaces and incompatible override definitions.

## 12. How to Design and Test Safely

**When designing an interface with a new default method:**

1. Check whether that interface is implemented across multiple class hierarchies.
2. Check the signature of the method being added, especially easily colliding names like `name`, `status`, `execute`.
3. Check whether an equivalent public concrete method exists in a superclass, and accept that the class implementation takes priority.
4. Check whether independent co-implemented interfaces declare a default or abstract method with the same signature.
5. Verify return type, access, checked exceptions, and override constraints.
6. Write unit tests for the concrete class and for calls through interface-typed variables; both should generally give consistent results under dynamic dispatch.
7. If conflicts arise, consider explicit overrides or separating behavior rather than using `implements` ordering as a "fix."
8. Write Javadoc for the default method: default meaning, preconditions, and expectations for overriding implementations.

**When maintaining a class that implements multiple interfaces:**

- Prefer explicit overrides when business behavior needs to be clearer than a default.
- Use `@Override` on class methods overriding an interface contract.
- If inheriting a method from a superclass, do not write a duplicate override just to "make sure it wins"; only add an override when it clarifies logic or protects the contract.
- Distinguish `super.method()` (class hierarchy) from `InterfaceName.super.method()` (specific interface default in a valid context).
- Use build/CI tools and tests when updating an interface in a shared library.

## 13. Self-Check Questions

1. `class C extends P implements I`, where `P` has concrete `public String id()` and `I` has `default String id()`. If `C` does not override, which method is called? Why?
2. If a variable is declared as `I x = new C()`, does calling `x.id()` use `I`'s default?
3. Two independent interfaces `A` and `B` both have `default void run()`. Must concrete class `X implements A, B` override if there is no matching class method? When does the class rule resolve it?
4. If a superclass has `public abstract void work()` and an interface has `default void work()`, can a concrete class skip implementing `work()`?
5. Why is `default String toString()` invalid in an interface? How can it be designed instead?
6. If a class has `run(int)` and an interface has `default run(String)`, do the two methods compete for the same override?
7. Can `((A) obj).run()` be used to force `A`'s default to run when the class already overrode the method?

**Conclusion:** for instance methods with a valid overriding contract, **class first, interface default second**. The rule applies to concrete methods **declared directly** or **inherited from a superclass**, regardless of the variable type at the call site. However, when facing a superclass `abstract` method, multiple interface defaults, incompatible signatures, or `Object` restrictions, apply Java's full inheritance and overriding rules rather than relying on a single slogan.

## Official References

- Java Language Specification (Java SE 25), **`8.4.8 — Inheritance, Overriding, and Hiding`**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8
- Java Language Specification (Java SE 25), **`8.4.8.4 — Inheriting Methods with Override-Equivalent Signatures`**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.4
- Java Language Specification (Java SE 25), **`9.4 — Abstract Method Declarations / Default Methods`**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4
- Oracle Dev.java, **Overriding and Hiding Methods**: https://dev.java/learn/inheritance/overriding/
