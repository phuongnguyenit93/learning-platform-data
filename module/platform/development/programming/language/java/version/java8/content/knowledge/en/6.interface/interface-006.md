# Invoking Default Implementations with InterfaceName.super in Java

## Objectives

Since Java 8, **interfaces can declare `default` methods with a body**, allowing default behavior to be added to a contract without forcing every implementing class to rewrite that method. When a class **overrides** a `default` method, or when two interfaces provide conflicting default implementations, Java provides the **`InterfaceName.super.method(...)`** syntax to invoke a specific default implementation from a **valid superinterface**.

This remains part of the current Java language. It is useful for extending existing behavior, resolving diamond conflicts, and maintaining clear interface contracts.

After this lesson, you will:

- Write and read the `InterfaceName.super.method(arguments)` syntax accurately.
- Distinguish `this.method()`, `super.method()`, and `InterfaceName.super.method()`.
- Understand default method inheritance rules, priority order between classes and interfaces, and cases where two interfaces conflict.
- Invoke an interface's default directly within an implementing class or inside a **subinterface**.
- Know the limitations regarding **direct superinterfaces**, instance scope, and requiring a matching `default` implementation.
- Verify a Java 17+ program with exact output and avoid examples that only look right on paper.

## 1. Why Does Java Have Default Methods?

First consider an interface containing an abstract contract and a default behavior:

~~~java
interface Greeter {
    String name();

    default String greeting() {
        return "Xin chào, " + name();
    }
}
~~~

`name()` has no body, so an implementing class must supply the behavior. `greeting()` is a **`default`** method with a body. A class can inherit the implementation as-is:

~~~java
class BasicGreeter implements Greeter {
    @Override
    public String name() {
        return "Mai";
    }
}
~~~

When called:

~~~java
Greeter value = new BasicGreeter();
System.out.println(value.greeting());
~~~

output:

~~~text
Xin chào, Mai
~~~

A `default` method is an **instance method**, invoked on an object; it is not a `static` method and not code that runs immediately when declaring the interface. In the example, `greeting()` calls `name()` on that same object.

If a class wants to change the greeting message, it can override `greeting()`. Yet when it only wants to **wrap extra behavior** around the default implementation, rewriting the entire body duplicates code and risks drifting from the contract. The `Greeter.super.greeting()` syntax solves this need.

## 2. The `InterfaceName.super.method(...)` Syntax

General form:

~~~java
InterfaceName.super.methodName(argument1, argument2);
~~~

For example, a class implementing `Greeter` and overriding `greeting()`:

~~~java
class FormalGreeter implements Greeter {
    @Override
    public String name() {
        return "Lan";
    }

    @Override
    public String greeting() {
        return Greeter.super.greeting() + "!";
    }
}
~~~

If `Greeter` is a **direct superinterface** of the class as shown above, the call `Greeter.super.greeting()` selects **`Greeter`'s `default greeting()` implementation**, then appends an exclamation mark.

~~~java
Greeter value = new FormalGreeter();
System.out.println(value.greeting());
~~~

Output:

~~~text
Xin chào, Lan!
~~~

**Core point:** inside `FormalGreeter`'s `greeting()` implementation, calling `this.greeting()` would re-invoke the current override and cause infinite recursion. Using `Greeter.super.greeting()` is how you directly request the **default version** inherited from the interface.

### Comparing Three Ways to Call

| Syntax | Meaning | Notes |
| --- | --- | --- |
| `this.greeting()` | Calls the method on the current object using dynamic dispatch | Inside `greeting()` itself, may re-invoke the override and cause recursion |
| `super.greeting()` | Calls a qualifying implementation from the **class superclass** under class `super` rules | Not the syntax for selecting a default interface by name |
| `Greeter.super.greeting()` | Calls the matching `default` implementation from superinterface `Greeter` | Only valid in inheritance/qualifying contexts per the Java Language Specification |

`InterfaceName.super` is not a variable holding a separate "parent object" and cannot be passed around as an arbitrary value. It is a special syntactic form for a **super method invocation** at permitted code locations.

## 3. When There Is Only One Default Method and the Class Does Not Override

An implementing class **is not required** to write `InterfaceName.super` to use a default method:

~~~java
interface Versioned {
    default String version() {
        return "v1";
    }
}

class Service implements Versioned {
}
~~~

Calling `new Service().version()` is enough. Java selects the inherited method via method lookup rules.

Only when the class wants to alter the return value and **reuse the default implementation** does it need:

~~~java
class CustomizedService implements Versioned {
    @Override
    public String version() {
        return Versioned.super.version() + "-custom";
    }
}
~~~

This avoids copying the `"v1"` literal into the subclass. If the interface changes its default logic in a future API version, the class still receives that change via `Versioned.super.version()`. However, **this also creates a dependency on the default behavior**: evaluate business compatibility when upgrading libraries.

## 4. Diamond Conflict: Two Interfaces Sharing a Default Method

A very practical case is when a class implements two interfaces that have no subtype relationship with each other, yet **both supply a default method with the same signature**:

~~~java
interface EmailChannel {
    default String channel() {
        return "EMAIL";
    }
}

interface SmsChannel {
    default String channel() {
        return "SMS";
    }
}
~~~

If declared as:

~~~java
// Invalid: two conflicting channel() default methods exist.
// class NotificationChannel implements EmailChannel, SmsChannel {
// }
~~~

the compiler rejects the concrete class because it cannot arbitrarily choose `EmailChannel.channel()` or `SmsChannel.channel()`. **Java does not "pick the leftmost interface" or rightmost interface in `implements`.**

### Override and Explicitly Select the Desired Implementation

~~~java
class NotificationChannel implements EmailChannel, SmsChannel {
    @Override
    public String channel() {
        return EmailChannel.super.channel()
                + "+" + SmsChannel.super.channel();
    }
}
~~~

Now:

~~~java
System.out.println(new NotificationChannel().channel());
~~~

Output:

~~~text
EMAIL+SMS
~~~

The compiler knows both interfaces are **direct superinterfaces** of the class, and each supplies a matching default method. The class overrode the method to define the conflict-resolution rule: combining both channels in the desired order.

### Calling Both Is Not Mandatory

You are completely free to decide that one of the two behaviors should prevail:

~~~java
class EmailPreferredChannel implements EmailChannel, SmsChannel {
    @Override
    public String channel() {
        return EmailChannel.super.channel();
    }
}
~~~

What is mandatory is that **the class must resolve the conflict syntactically**; choosing one branch, combining both, or writing a new implementation is a business design decision.

**Do not turn `InterfaceName.super` into a trick to bypass contracts.** If two interfaces represent different meanings despite sharing a method name, mechanically combining their results may be wrong. Read the Javadoc and determine the real purpose of each default method.

## 5. Java Priority Rule: Class Beats Interface

Java has an important rule often expressed as **class wins**. When a matching concrete instance method is already implemented in the class hierarchy and an interface simultaneously provides a default method with the same signature, **the version from the class** is normally selected.

Example:

~~~java
class BasePrinter {
    public String header() {
        return "CLASS";
    }
}

interface HeaderProvider {
    default String header() {
        return "INTERFACE";
    }
}

class DerivedPrinter extends BasePrinter implements HeaderProvider {
}
~~~

Calling:

~~~java
System.out.println(new DerivedPrinter().header());
~~~

Output:

~~~text
CLASS
~~~

**No override is needed** in `DerivedPrinter` because the concrete method from class `BasePrinter` satisfies the `header()` contract. Therefore, you should not think that an interface having a `default` will override an existing class method.

Also distinguish **class wins over interface** from the situation with **two default methods from peer interfaces**: in the second case, the class normally must override as in the `NotificationChannel` example.

### When Multiple Related Inherited Interfaces Exist

If a subinterface overrides a parent interface's default, **the more specific version in the inheritance relationship** is normally the one inherited; Java does not treat every default method across the entire inheritance tree as peer choices.

Example:

~~~java
interface ParentPolicy {
    default int score() {
        return 10;
    }
}

interface ChildPolicy extends ParentPolicy {
    @Override
    default int score() {
        return ParentPolicy.super.score() + 5;
    }
}
~~~

An ordinary class implementing `ChildPolicy` will receive `score()` returning `15`. `ChildPolicy`'s method explicitly specifies reusing `ParentPolicy`'s default. This is an example of **invoking a default implementation directly inside a subinterface**.

## 6. `InterfaceName.super` Inside a Subinterface Itself

An interface is allowed to **extend** another interface and supply a new `default` override. It can call the default inherited from its direct superinterface:

~~~java
interface PriceRule {
    default int apply(int value) {
        return value + 2;
    }
}

interface PremiumPriceRule extends PriceRule {
    @Override
    default int apply(int value) {
        return PriceRule.super.apply(value) * 3;
    }
}
~~~

With input `4`:

~~~text
PriceRule.apply(4) = 6
PremiumPriceRule.apply(4) = 18
~~~

Specifically, `PremiumPriceRule` calls `PriceRule.super.apply(4)` to get `6`, then multiplies by three to get `18`. This is helpful when a subinterface wants to **adjust a default behavior** while still respecting the base contract.

From a design perspective, a subinterface can also **redeclare an abstract method** in place of a default method to force the final class to provide a new implementation. In that case, attempting to call a non-existent or ineligible default implementation along the selected branch will not magically become valid just because an earlier ancestor previously had a default method.

## 7. Direct Superinterface: The Most Common Error-Causing Limitation

`InterfaceName.super.m()` **does not** allow selecting an arbitrary ancestor interface across the entire inheritance graph. Java enforces strict rules on **direct superinterfaces** of the enclosing class or interface and cases where the qualifier is shadowed by a more specific inheritance branch.

### Valid Case

~~~java
interface Root {
    default String value() {
        return "root";
    }
}

interface Middle extends Root {
    @Override
    default String value() {
        return Root.super.value() + "-middle";
    }
}

class Leaf implements Middle {
    @Override
    public String value() {
        return Middle.super.value() + "-leaf";
    }
}
~~~

`Root` is a direct superinterface of `Middle`, so `Root.super.value()` is used **inside `Middle`**. `Middle` is a direct superinterface of `Leaf`, so the class uses `Middle.super.value()`.

~~~java
System.out.println(new Leaf().value());
~~~

Output:

~~~text
root-middle-leaf
~~~

### Invalid Case: Jumping Straight Through an Indirect Branch

~~~java
// Invalid: Root is not a direct superinterface of Leaf.
class WrongLeaf implements Middle {
    @Override
    public String value() {
        return Root.super.value();
    }
}
~~~

Even though `Middle extends Root`, that **does not** allow `WrongLeaf` to call `Root.super.value()` from an ineligible location. Call `Middle.super.value()` when it is the direct superinterface with a valid default, or change the API design if an independently published operation is required.

### Do Not "Bypass" the Rule with a Redundant Superinterface

Consider:

~~~java
interface Basic {
    default String get() {
        return "basic";
    }
}

interface Enhanced extends Basic {
    @Override
    default String get() {
        return "enhanced";
    }
}
~~~

A class writing `implements Basic, Enhanced` cannot freely use `Basic.super.get()` to skip `Enhanced`'s override. Java places restrictions on **qualified superinterface invocations** when a direct superclass or a more specific direct superinterface is a subtype of the qualifier. Do not treat adding `Basic` to `implements` as a way to "jump over" a method already overridden by a more specific branch.

When an older version is needed for reuse, the right design is usually calling `Basic.super.get()` **inside `Enhanced` itself** and exposing an appropriate behavior to implementing classes.

## 8. Super Calls Only Work in Permitted Contexts

### A. This Is an Instance Call, Not a Static Utility Call

~~~java
interface Logger {
    default void write() {
        System.out.println("log");
    }
}

class LoggingService implements Logger {
    @Override
    public void write() {
        Logger.super.write(); // Valid: instance override.
    }
}
~~~

You cannot arbitrarily place `Logger.super.write()` inside a **static method** lacking an instance context. `Logger.super` refers to the superinterface of the object executing the code, not a way to invoke a static method on an interface.

### B. Do Not Use for Interface Static Methods

Interface static methods are called through the interface name:

~~~java
interface Config {
    static String key() {
        return "app";
    }
}

String value = Config.key();
~~~

`Config.super.key()` is **not** an alternative syntax for `Config.key()`. Static interface methods **are not inherited like default instance methods**.

### C. Do Not Use for Abstract Methods Without an Implementation

~~~java
interface Task {
    void execute();
}
~~~

`Task` only declares abstract `execute()` and supplies no default body. Attempting to call `Task.super.execute()` **does not conjure a body to execute**; the compiler rejects such an assumed call.

### D. Access Rules Still Apply

`InterfaceName.super.method()` does not bypass `private`, accessibility, or other language constraints. Since Java 9, interfaces can contain **private methods** for internal reuse within default/static methods; private methods are not default methods and do not become invocation targets from implementing classes via `InterfaceName.super`.

If a method takes parameters and returns a value, you must still pass arguments of valid types and handle checked exceptions matching the signature. There are no special exemptions for boxing, generics, or exceptions just because `super` is used.

## 9. The Default Call Still Runs on the Current Object

`InterfaceName.super.m()` selects **the default method body** to begin executing; it **does not create a separate interface object**. Inside the default body, `this` remains the receiver object being invoked, and other instance calls within it can continue to be **dynamically dispatched**.

Returning to:

~~~java
interface Greeter {
    String name();

    default String greeting() {
        return "Xin chào, " + name();
    }
}

class FormalGreeter implements Greeter {
    @Override
    public String name() {
        return "Lan";
    }

    @Override
    public String greeting() {
        return Greeter.super.greeting() + "!";
    }
}
~~~

When `Greeter.super.greeting()` executes, it calls `name()` on `FormalGreeter`, returning `"Lan"`. Thus the result is `"Xin chào, Lan!"`. No separate "instance of `Greeter`" is created to handle `name()`.

This is especially important if the default body invokes other overridden methods or mutates object state. **Selecting a default body does not mean turning off polymorphism inside that body.**

## 10. Complete Java 17+ Example, Standalone Compile and Run

Create the file **`InterfaceSuperDemo.java`**:

~~~java
public class InterfaceSuperDemo {

    interface Greeter {
        String name();

        default String greeting() {
            return "Xin chao, " + name();
        }
    }

    static class User implements Greeter {
        @Override
        public String name() {
            return "Mai";
        }

        @Override
        public String greeting() {
            return Greeter.super.greeting() + "!";
        }
    }

    interface Left {
        default String source() {
            return "Left";
        }
    }

    interface Right {
        default String source() {
            return "Right";
        }
    }

    static class Both implements Left, Right {
        @Override
        public String source() {
            return Left.super.source()
                    + " & " + Right.super.source();
        }
    }

    interface Parent {
        default int points() {
            return 10;
        }
    }

    interface Child extends Parent {
        @Override
        default int points() {
            return Parent.super.points() + 5;
        }
    }

    static class Player implements Child {
        @Override
        public int points() {
            return Child.super.points() * 2;
        }
    }

    static class Base {
        public String title() {
            return "class";
        }
    }

    interface Caption {
        default String title() {
            return "interface";
        }
    }

    static class Derived extends Base implements Caption {
        // Concrete method of Base beats default of Caption.
    }

    public static void main(String[] args) {
        System.out.println("user=" + new User().greeting());
        System.out.println("both=" + new Both().source());
        System.out.println("player=" + new Player().points());
        System.out.println("class-wins=" + new Derived().title());
    }
}
~~~

Use JDK 17 or a modern JDK supporting the `--release 17` option:

~~~bash
javac --release 17 InterfaceSuperDemo.java
java InterfaceSuperDemo
~~~

**Exact stdout:**

~~~text
user=Xin chao, Mai!
both=Left & Right
player=30
class-wins=class
~~~

### Why Do Those Exact Results Occur?

1. `User.greeting()` calls `Greeter.super.greeting()`. `Greeter`'s body calls `name()` implemented by `User`, returning `"Mai"`, and `User` appends `!`.
2. `Both.source()` must resolve two default methods with matching signatures. It calls `Left.super.source()` and `Right.super.source()` and joins the two strings into `"Left & Right"`.
3. `Child.points()` gets `10` from `Parent.super.points()` and adds `5` to make `15`. `Player.points()` calls `Child.super.points()` and doubles it to `30`.
4. `Derived` does not need to override `title()`. The concrete method from superclass `Base` takes priority, so the result is `"class"` rather than `"interface"`.

All major syntax in this example — **default interface methods, qualified super invocation, multiple interfaces** — has been supported since Java 8 and **remains valid today**. You can recompile with `javac --release 8 InterfaceSuperDemo.java` on modern JDKs that still support that release target. Choosing `--release 8` should only be used when compatibility verification is needed, not as a recommendation to deploy new applications on outdated runtimes.

## 11. Three Examples That Intentionally Fail to Compile

The following snippets are for compiler analysis; **do not merge them into `InterfaceSuperDemo.java` above**.

### Error 1: Two Default Methods Without an Override

~~~java
interface A {
    default void show() {
        System.out.println("A");
    }
}

interface B {
    default void show() {
        System.out.println("B");
    }
}

// Invalid: inherited defaults conflict.
// class Bad implements A, B {
// }
~~~

**Fix:** class `Bad` must supply `public void show()` and state the desired behavior. For instance, it can call `A.super.show()`, `B.super.show()`, or new behavior.

### Error 2: Qualifier Is Not a Direct Superinterface

~~~java
interface Root {
    default void action() {
        System.out.println("root");
    }
}

interface Middle extends Root {
}

class BadLeaf implements Middle {
    public void run() {
        // Invalid: Root is not a direct superinterface.
        // Root.super.action();
    }
}
~~~

**Fix:** when `Middle` is a direct superinterface and inherits default `action()`, consider `Middle.super.action()` if `Middle`'s contract allows it. Do not assume a class can invoke any ancestor interface by name.

### Error 3: Calling via `super` as If an Instance Method Were Static

~~~java
interface Notification {
    default void emit() {
        System.out.println("sent");
    }
}

class BadStatic implements Notification {
    static void helper() {
        // Invalid in a static context:
        // Notification.super.emit();
    }
}
~~~

**Fix:** call on an appropriate instance via the public API if the goal is executing the behavior, or place default reuse inside a valid instance method of the implementing class.

In your IDE, read the exact `javac` error, check **whether the method actually has a default body**, whether the qualifier is in a valid direct-superinterface relationship, and whether the call is in a permitted context.

## 12. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`InterfaceName.super` calls a separate superinterface object." | No. It is a qualified invocation to a default implementation using the current instance. |
| "Any ancestor interface can be called using `Ancestor.super.m()`." | False. Requires direct superinterface and other validity conditions. |
| "When two default methods collide, Java picks the first-listed interface." | False. The class must resolve the conflict when two unrelated branches have competing defaults. |
| "Adding `implements A, B` lets me freely skip `B`'s override." | False. Restrictions apply when a more specific superinterface has already overridden the method. |
| "A class that already has a concrete method gets overridden by an interface default." | False. Class methods take priority in method inheritance. |
| "`this.m()` inside an override is equivalent to `I.super.m()`." | False. `this.m()` can re-invoke the override itself and cause recursion. |
| "`InterfaceName.super.m()` works for static/abstract/private methods." | False. The target must be a qualifying default implementation with appropriate access/context. |
| "You can write `super.super.m()` to reach further ancestors." | No. That is not valid Java syntax. |
| "Removing `default` still lets subclass code call `I.super.m()`." | No. Once the default implementation is gone, calls depending on it fail to compile. |
| "`InterfaceName.super` is an obsolete Java 8 feature." | False. It remains the standard tool for resolving default interface behavior in modern Java. |

## 13. When to Use `InterfaceName.super` vs. Design Differently

**Use it when:**

- A class wants to **add behavior before/after** a default method while keeping the default logic.
- A class implements two interfaces that share a default method signature and needs to choose/combine them transparently.
- A subinterface wants to **extend** a direct superinterface's default, e.g., adding post-processing while reusing the base contract.

**Consider another design when:**

- The business logic of two interfaces genuinely differs and combining both default methods makes no sense.
- You constantly need to reach "across levels" through multiple interface layers, signaling that the API needs a helper or a more clearly named method.
- Default method semantics change across library versions: classes calling `InterfaceName.super` can change behavior after an upgrade even if client code did not change.
- An algorithm needs to be shared independently of inheritance. You can extract a utility/service or a separately named method and let both default methods and classes share it. That aligns better with composition and isolated testing.

**Redesign example:** if `BasicPolicy.super.calculate()` is really a shared calculation needed by every class, a clearly named method `PolicyMath.calculateBase(...)` can be easier to reuse and test than twisting the inheritance tree just to call `super`. Choose based on API stability and responsibility boundaries, not because `InterfaceName.super` is always good or always bad.

## 14. Interaction with Generics, Overloads, and Checked Exceptions

An `I.super.method(args)` call is still a **method invocation** in Java:

- If the default method has multiple arguments, you must pass the right count/types (or varargs if declared).
- If the default method is generic, the compiler must infer or receive valid type arguments.
- If the default method declares checked exceptions, the caller must catch or redeclare them.
- In an override relationship, return types and access levels must be valid.
- If a default method invokes another method on `this`, dispatch for that call still uses the actual implementation.

Short example:

~~~java
interface Formatter<T> {
    default T normalize(T value) {
        return value;
    }
}

class TextFormatter implements Formatter<String> {
    @Override
    public String normalize(String value) {
        return Formatter.super.normalize(value).strip();
    }
}
~~~

`Formatter<String>` supplies default `String normalize(String)` after generic substitution; the class calls `Formatter.super.normalize(value)` and then applies `String.strip()`. `strip()` was introduced in **Java 11**, so this snippet requires Java 11+ JDK/APIs even though default methods and `InterfaceName.super` have existed since Java 8.

If you need `--release 8` compatibility, replace `strip()` with cleanup behavior fitting your needs; do not assume `trim()` and `strip()` are identical for all Unicode characters.

### Impact of Call Order

When a class combines defaults from two interfaces, call order can matter if they have **side effects**. For instance, default methods might write logs or update state via other instance methods. Calling `A.super.m(); B.super.m();` versus `B.super.m(); A.super.m();` is not necessarily equivalent.

If a project uses multiple threads concurrently, `InterfaceName.super` also **does not provide synchronization automatically**. Thread safety depends on the default code, state, and how the object is used; review and test against the application's contract.

## 15. Testing Behavior When Overriding Defaults

You should test both **the overriding class's behavior** and **the default method contract** it reuses:

1. Normal case: is the result after wrapping the default correct?
2. Multiple interfaces case: did the class choose the right defaults and combination order?
3. Subinterface case: does the `Child.super` version incorporate the intended inherited logic?
4. Side effects: does the default method invoke another instance method that the subclass overrode?
5. After library refactoring: did changing the default method break results the class relies on?

Example conditions independent of standard input/output:

~~~java
if (!"Xin chao, Mai!".equals(new InterfaceSuperDemo.User().greeting())) {
    throw new AssertionError("Greeting contract violated");
}

if (!"Left & Right".equals(new InterfaceSuperDemo.Both().source())) {
    throw new AssertionError("Default conflict resolution violated");
}

if (new InterfaceSuperDemo.Player().points() != 30) {
    throw new AssertionError("Parent/Child default reuse violated");
}
~~~

The snippet above consists only of **illustrative assertions** that can be placed in test code once `InterfaceSuperDemo` is compiled and accessible under package/visibility rules. With JUnit Jupiter, equivalent `assertEquals(...)` calls can be used; in real applications, test using the framework actively maintained by the project.

## 16. Practice Exercises

**Exercise 1 — Adding to default behavior.** Given `interface Printable` with `default String print() { return "base"; }`. Write class `Decorated` overriding `print()` to return `"[base]"` without copying the `"base"` string.

**Exercise 2 — Two conflicting default methods.** Write `interface A` and `interface B`, each with `default int level()` returning 2 and 3 respectively. Write a class implementing both to return the sum 5 using `A.super.level() + B.super.level()`. Why does a class without an override fail?

**Exercise 3 — Inheritance layers.** Given `Root` with default `count()` returning 1, `Middle extends Root` overriding the default to add 2, `Leaf implements Middle` overriding to add 3. Write valid qualified calls; the final value must be 6.

**Exercise 4 — Class wins.** Given `Base` with concrete `name()` returning `"class"`; `Named` with default `name()` returning `"interface"`; `Derived extends Base implements Named`. Predict the result of `new Derived().name()` and explain using priority rules.

**Exercise 5 — Avoiding recursion.** In class `C implements I`, if `C.m()` overrides `I.m()` and calls `this.m()`, what happens? Write the call to `I`'s default assuming `I` is a valid direct superinterface.

**Exercise 6 — Wrong context.** Why can `I.super.m()` not be called inside a static utility method? Distinguish it from `I.staticMethod()`.

**Exercise 7 — Indirect inheritance.** If `Middle extends Root` and `Leaf implements Middle`, can `Leaf` use `Root.super.m()` to access `Root`'s default? Explain the direct-superinterface restriction and the right way to call.

**Exercise 8 — Contracts with side effects.** Two interfaces have default methods that both write logs. When a class calls both versions, how does call order affect things? Write a test verifying event order if required by business rules.

## 17. Summary

- `InterfaceName.super.method(...)` is a **qualified super method invocation** used to invoke a qualifying `default` implementation from a **superinterface** in a valid instance context.
- A class can override a default method and **wrap** extra behavior around it by calling the default version, avoiding code duplication.
- When two peer interfaces provide default methods with conflicting signatures, the class must **resolve the conflict**; each branch can be invoked via `A.super.m()`, `B.super.m()`.
- The **class wins** rule prioritizes methods from the class hierarchy before competing interface default methods.
- `Parent.super.m()` can be invoked **inside a subinterface** directly extending `Parent`, and a class can then use `Child.super.m()` if `Child` is an eligible direct superinterface.
- **You cannot reach through arbitrary ancestor interfaces**: direct-superinterface constraints and branch specificity are meaningful restrictions.
- **Do not use this syntax for static/abstract/private methods** or from static contexts. Nor does `InterfaceName.super` create a separate object.
- Code inside a default method still executes on the **current object**; instance calls inside a default remain dynamically dispatched where applicable.
- Introduced in Java 8, this feature **remains valuable in modern Java**, though you must verify baselines when examples combine newer APIs like `String.strip()`.

## 18. Official References

- Java Language Specification, **`9.4 Interface Member Declarations`** and **`9.4.3 Interface Method Body`** (default method rules): https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html
- Java Language Specification, **`15.12 Method Invocation Expressions`**, especially **`15.12.3`**, invoking methods via superinterfaces: https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12.3
- Java Language Specification, **`8.4.8 Inheritance, Overriding, and Hiding`** and related class/interface rules: https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html
- Oracle Java Tutorial, **Default Methods** (introduces the concept from Java 8): https://docs.oracle.com/javase/tutorial/java/IandI/defaultmethods.html
- Java SE 17 API, **String.strip()**, a Java 11 API often used when overriding string-processing defaults: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#strip()

When building current systems, prioritize the **JLS and Javadoc matching your target JDK** for edge cases. Java 8 tutorials show where the feature originated, not a substitute for currently supported Java specifications.
