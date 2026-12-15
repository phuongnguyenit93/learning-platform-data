# Multiple Default Method Conflicts in Java Interfaces

## Learning Objectives

A Java class can **implement multiple interfaces**. Since Java 8, an interface can also declare a **default method**: a method with a built-in implementation inherited by implementing classes under certain conditions. This raises an important question: **if two interfaces both supply a default method with the same signature, which method does Java pick?**

This article focuses on explaining the exact mechanism for handling default method conflicts, how class methods and more specific interfaces take priority, how overriding resolves ambiguous situations, and the **InterfaceName.super.method()** syntax to invoke a specific default implementation. You will also distinguish real conflicts from inheriting the same method through multiple branches, recognize cases where a default method collides with an abstract method, and understand key constraints when designing APIs.

These rules remain in force in modern Java. The complete examples use Java 8 syntax and run on JDK 8, 17, 21, and newer compatible versions.

## 1. What Is a Default Method and Why Can It Cause Conflicts?

First, look at an interface containing a method with a body:

~~~java
interface Named {
    default String name() {
        return "Default";
    }
}
~~~

This is an **illustrative type declaration snippet**. In Java 8+, an instance method in an interface marked **default** has a body and can be used by implementing classes if there is no higher-priority method or mandatory conflict to resolve.

A class that only implements `Named` can call that method:

~~~java
class Service implements Named {
}

Service service = new Service();
System.out.println(service.name()); // Default
~~~

These two snippets illustrate the idea and must be placed within the proper scope of a valid Java file; they are not yet a standalone program. `Service` does not have to write `name()` itself because it already has a default method.

Now consider two independent interfaces:

~~~java
interface Left {
    default String name() {
        return "Left";
    }
}

interface Right {
    default String name() {
        return "Right";
    }
}
~~~

If a class **implements Left, Right**, both provide a no-argument **name()** method returning **String**. There is no inheritance relationship making one interface clearly more specific than the other. Java **does not pick arbitrarily**, nor does it prioritize by the written order in the `implements` list. The class must resolve the conflict explicitly.

The goal of this design is to save readers from guessing execution behavior when two valid implementations carry different meanings.

## 2. Direct Conflict Case: Two Default Methods with the Same Signature

The example below **intentionally fails to compile**, because a class receives two peer default implementations without overriding:

~~~java
interface Left {
    default String label() {
        return "L";
    }
}

interface Right {
    default String label() {
        return "R";
    }
}

// Invalid if conflict resolution is omitted:
// class Bad implements Left, Right { }
~~~

The interfaces in this snippet are valid declarations; the `Bad` line is placed in a comment so non-runnable code is not introduced accidentally. The error lies in **Bad** not specifying a single unified implementation for **label()**.

**Common fix:** override the method in the implementing class.

~~~java
class Good implements Left, Right {
    @Override
    public String label() {
        return "Good";
    }
}
~~~

Now `Good` provides **one clear definition**, removing any ambiguity. The **@Override** annotation helps the compiler verify you are actually overriding a matching method. It is not required syntactically, yet should be used to catch typos in names or signatures.

**Note on access level:** interface methods are public under the contract, so the overriding method must be **public**; you cannot use private or protected to reduce access permissions.

The class does not have to pick one default verbatim. It can provide new behavior, or invoke one or more specific defaults using the special syntax presented next.

## 3. Calling the Exact Default Method Needed: InterfaceName.super.method()

In a class implementing multiple interfaces, after overriding, you sometimes still want to leverage an interface's existing logic:

~~~java
class Good implements Left, Right {
    @Override
    public String label() {
        return Left.super.label() + "+" + Right.super.label();
    }
}
~~~

**Left.super.label()** invokes `Left`'s default implementation using Java's **qualified super** call rule. **Right.super.label()** invokes `Right`'s implementation. This differs from **super.label()** without an interface name, which is used in a superclass context.

You must not use **Left.label()** for a default instance method as if it were a static method. Nor should you write **new Left()** because interfaces cannot be instantiated directly.

The **InterfaceName.super.method()** syntax is only valid in appropriate contexts and inheritance relationships, notably when the interface name designates a valid **direct superinterface** of the enclosing type and the default method is accessible along that branch. An interface inherited and overridden by a child branch can make calling back through the parent branch's name disallowed. With multiple nested classes/interfaces, do not assume you can arbitrarily call any ancestor default just by writing any name before **.super**.

### Runnable Java Example: Two Independent Interfaces

Create the file **DefaultMethodConflictDemo.java**:

~~~java
public class DefaultMethodConflictDemo {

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

    static final class Combined implements Left, Right {
        @Override
        public String label() {
            return Left.super.label() + " + " + Right.super.label();
        }
    }

    public static void main(String[] args) {
        Combined combined = new Combined();
        System.out.println(combined.label());
        System.out.println(((Left) combined).label());
        System.out.println(((Right) combined).label());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 DefaultMethodConflictDemo.java
java DefaultMethodConflictDemo
~~~

Output:

~~~text
Left + Right
Left + Right
Left + Right
~~~

**Why are all three lines identical?** The expression **((Left) combined).label()** only changes the **reference type** used to call the method; it does not change the actual object and does not tell Java to bypass `Combined`'s override. The instance call still dispatches to `Combined`'s **label()** method.

To call a specific default version, you must use **Left.super.label()** or **Right.super.label()** **from inside a valid implementation** such as `Combined`'s override body. Casting to an interface is not a way to select a default version.

**The order** of names in **implements Left, Right** does not determine priority. Swapping to **implements Right, Left** still requires the exact same override in Java.

## 4. Practical Priority Rule: Class Before Interface

When a concrete instance method from a **superclass** matches the signature of an interface default method, the class method **takes priority**.

~~~java
interface Greeting {
    default String message() {
        return "Interface";
    }
}

class Base {
    public String message() {
        return "Class";
    }
}

class Child extends Base implements Greeting {
}
~~~

This is an illustrative declaration snippet. Calling **new Child().message()** uses the implementation from **Base**, so it returns **"Class"**.

The rule is often summarized as **"class wins"**: a method inherited from the class hierarchy takes priority over an interface default method when applicable.

Subtle point: if **a superclass has a matching abstract method**, a subclass that has not yet provided a concrete implementation cannot rely solely on an interface default method as an automatic way to fulfill the abstract method's promise. That case can require the subclass to implement it explicitly. Therefore, the "class wins" rule must not be misunderstood as "an abstract method already has a body to run."

Do not apply this rule to a **static method** with the same name: a static method is not a default instance method; check static hiding rules and signatures separately before concluding.

### Program Verifying Class Wins

Create the file **ClassAndInterfacePriorityDemo.java**:

~~~java
public class ClassAndInterfacePriorityDemo {

    interface Greeting {
        default String message() {
            return "Interface";
        }
    }

    static class Base {
        public String message() {
            return "Class";
        }
    }

    static final class Child extends Base implements Greeting {
    }

    public static void main(String[] args) {
        Child child = new Child();

        System.out.println("Direct: " + child.message());
        Greeting asInterface = child;
        System.out.println("Via interface: " + asInterface.message());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ClassAndInterfacePriorityDemo.java
java ClassAndInterfacePriorityDemo
~~~

Output:

~~~text
Direct: Class
Via interface: Class
~~~

There is no conflict to resolve because the concrete method **Base.message()** takes precedence. Changing the variable type to `Greeting` does not alter runtime dispatch.

## 5. More Specific Subinterface Takes Priority

Now look at two interfaces **with an inheritance relationship**:

~~~java
interface Parent {
    default String category() {
        return "Parent";
    }
}

interface Child extends Parent {
    @Override
    default String category() {
        return "Child";
    }
}
~~~

If a class implements `Child`, it receives the default version **Child.category()**, because `Child` overrode `Parent`. Even if the class also lists `Parent` as a superinterface in `implements`, the more specific default in `Child` still takes priority by inheritance.

This principle is often stated as **"most specific interface wins"**. It is not based on name ordering in `implements`, but on the **extends** relationship of the interfaces and which definitions remain in effect.

Example:

~~~java
class Choice implements Parent, Child {
}

System.out.println(new Choice().category()); // Child
~~~

This is an illustrative snippet requiring `Parent`/`Child` declarations and placing the call inside a Java method. Java accepts `Child` as a subinterface with a default overriding `Parent`; no override is needed in `Choice` just to pick one of the two.

**Important:** do not generalize this to "whichever interface appears later wins." Only a genuine specialized inheritance relationship changes the selection.

## 6. A Diamond Does Not Necessarily Have a Conflict

A **diamond inheritance** case can be formed by two interface branches inheriting from a single root:

~~~text
           Origin
          /      \
      BranchA   BranchB
          \      /
           Result
~~~

If **Origin** defines a default method, while **BranchA** and **BranchB** both inherit that exact version without **overriding it themselves**, `Result` does not face two independent implementations. It has only **one original default method**, seen along two inheritance paths.

Example:

~~~java
interface Origin {
    default String id() {
        return "Origin";
    }
}

interface BranchA extends Origin {
}

interface BranchB extends Origin {
}

class Result implements BranchA, BranchB {
}
~~~

This is an illustrative snippet. Calling **new Result().id()** returns **"Origin"** and requires no override to resolve a conflict.

If `BranchA` and `BranchB` **each override id() with a different default**, `Result` again faces two peer defaults and must resolve it explicitly.

In other words: having **two inheritance paths** does not mean having **two independent default implementations**. You must trace the ultimate origin and any overrides along each branch.

## 7. A Complete Example for Specific Interfaces and Diamonds

Create the file **SpecificityAndDiamondDemo.java**:

~~~java
public class SpecificityAndDiamondDemo {

    interface Parent {
        default String name() {
            return "Parent";
        }
    }

    interface Child extends Parent {
        @Override
        default String name() {
            return "Child";
        }
    }

    static final class Specific implements Parent, Child {
    }

    interface Origin {
        default String tag() {
            return "Origin";
        }
    }

    interface BranchA extends Origin {
    }

    interface BranchB extends Origin {
    }

    static final class Diamond implements BranchA, BranchB {
    }

    public static void main(String[] args) {
        System.out.println("Specific interface: " +
            new Specific().name());
        System.out.println("Shared-root diamond: " +
            new Diamond().tag());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 SpecificityAndDiamondDemo.java
java SpecificityAndDiamondDemo
~~~

Output:

~~~text
Specific interface: Child
Shared-root diamond: Origin
~~~

The two lines illustrate two **different** rules:

1. **Specific** receives `Child.name()` because `Child` overrides the default from `Parent` and is more specific.
2. **Diamond** inherits only a single `Origin.tag()` implementation across two branches, so there is no real conflict.

These are rules determined at compile time, not based on the JVM guessing a branch while the program runs.

## 8. A Subinterface Inheriting Two Independent Defaults Must Also Handle Them

Conflicts do not occur only in classes with **implements A, B**. An **interface** can extend two independent interfaces that both define a default method:

~~~java
interface A {
    default String source() {
        return "A";
    }
}

interface B {
    default String source() {
        return "B";
    }
}

// Invalid if left unresolved:
// interface C extends A, B { }
~~~

Here `C` also needs an explicit decision. One way is to **redefine the default method right in C**:

~~~java
interface C extends A, B {
    @Override
    default String source() {
        return A.super.source() + "/" + B.super.source();
    }
}
~~~

These are illustrative declaration snippets that must be placed in an appropriate file context. When `C` defines a new default, ordinary classes implementing `C` can use the resolved method without overriding it themselves.

Another way is to **redeclare the method as abstract in C**:

~~~java
interface C extends A, B {
    @Override
    String source();
}
~~~

This is an **alternative approach** and cannot coexist with the `C`-with-default example above in the same name scope. Declaring it abstract states that **C does not choose an implementation itself**, and concrete classes implementing `C` must supply a matching method. This approach helps when each implementing class needs its own policy.

### Default and Abstract Methods Do Not Have the Same Meaning

When a subinterface redeclares a method as abstract, it can **strip the inherited default** from the contract for classes implementing along that branch. Therefore, do not assume that merely having a default in an ancestor guarantees subclasses can use it without writing code.

Having another interface declare only an abstract method with the same signature must also be evaluated across the entire set of inherited interfaces. You cannot assume abstract + default automatically reconcile like two same-signature abstract methods.

## 9. Complete Example: Resolving Conflicts in a Subinterface

Create the file **InterfaceCompositionDemo.java**:

~~~java
public class InterfaceCompositionDemo {

    interface AuditA {
        default String audit() {
            return "AuditA";
        }
    }

    interface AuditB {
        default String audit() {
            return "AuditB";
        }
    }

    interface Auditable extends AuditA, AuditB {
        @Override
        default String audit() {
            return AuditA.super.audit() + " | " +
                AuditB.super.audit();
        }
    }

    static final class Job implements Auditable {
    }

    public static void main(String[] args) {
        Auditable job = new Job();
        System.out.println(job.audit());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 InterfaceCompositionDemo.java
java InterfaceCompositionDemo
~~~

Output:

~~~text
AuditA | AuditB
~~~

Here **Auditable** is where the result-combining policy is expressed. **Job** simply implements `Auditable` and does not write `audit()` itself, because the `Auditable` interface already supplies a clear default.

If the two behaviors cannot or should not be combined, a better design may be declaring `audit()` abstract in `Auditable`, forcing each class to choose, or refactoring to separate the two roles so they do not share one method name for two different meanings.

## 10. When Only the Name Matches While Signatures Differ

Two methods with the same name do not necessarily conflict. Example:

~~~java
interface TextFormatter {
    default String format(String text) {
        return "[" + text + "]";
    }
}

interface NumberFormatter {
    default String format(int number) {
        return "#" + number;
    }
}
~~~

The methods have **different parameter lists**. A class implementing both can have two overloads `format(String)` and `format(int)`. With a `String` argument, Java uses the method taking `String`; with an `int`, Java uses the method taking `int`.

However, when overloads can simultaneously match a call (for instance passing `null` to two unrelated reference types), the compiler can still report an **ambiguous method invocation** at the call site. That is **ambiguity during overload selection**, distinct from **a conflict of two same-signature defaults at class declaration**.

### Return Type Alone Is Not Enough to Distinguish Overloads

Java **does not allow overloading by return type alone**. If two methods have the same name and parameter types/order yet return two incompatible types, requiring one implementation type to inherit both may be **unsolvable by overriding alone**, because Java cannot declare a single method satisfying both incompatible result types.

Conceptual example:

~~~java
interface Alpha {
    default String status() {
        return "A";
    }
}

interface Beta {
    default Integer status() {
        return 1;
    }
}

// Invalid: class Incompatible implements Alpha, Beta { }
~~~

This snippet intentionally illustrates an **invalid case**; the class is commented out. `Alpha.status()` and `Beta.status()` share an empty parameter list, yet their return types have no compatible override relationship. This cannot be fixed simply by writing a `status()` method returning both `String` and `Integer`. You must redesign the API, rename, or separate responsibilities.

**Declared `throws` exceptions** also do not make two methods different overloads. When overriding, obey checked exception and return-type constraints of the overridden methods.

## 11. `Object` Methods and Interface Static Methods

Not everything that looks like an "interface method" is a default method.

### Public Methods of `Object`

An interface **cannot supply a default implementation overriding public methods of `Object`** such as `equals(Object)`, `hashCode()`, or `toString()`. For example:

~~~java
// Invalid:
// interface Illegal {
//     default String toString() {
//         return "X";
//     }
// }
~~~

Java handles corresponding public methods of `Object` under special rules to prevent interface defaults from replacing these foundational behaviors. When you need to customize `toString()`, write an override in a concrete class.

### Static Methods in Interfaces

An interface can have static methods:

~~~java
interface Tools {
    static String version() {
        return "v1";
    }
}
~~~

A static method **is not a default instance method and is not inherited like an instance method**. The call is **Tools.version()**, not a default instance method automatically mixed into classes implementing `Tools`.

Even if multiple interfaces declare static methods with the same name, that does not create a **default method** conflict under the mechanism studied here. Avoid confusing the two concepts just because both are declared in interfaces.

### Private Interface Methods in Modern Java

Since **Java 9**, interfaces can have private methods to reuse internal logic among default/static methods. This remains a usable feature on modern JDKs, though **it is not Java 8 syntax**. Private methods in an interface are not inherited by implementing classes like public default methods and do not participate in this kind of conflict.

## 12. Impact on Functional Interfaces and Lambdas

A functional interface needs exactly one **abstract method** matching SAM rules; it can still have default methods:

~~~java
@FunctionalInterface
interface Formatter {
    String format(String text);

    default String decorate(String text) {
        return "**" + format(text) + "**";
    }
}
~~~

When used:

~~~java
Formatter formatter = text -> text.toUpperCase();
System.out.println(formatter.decorate("java")); // **JAVA**
~~~

This is an illustrative snippet that must be placed in a valid context. **decorate** has an implementation, so it does not increase the abstract method count; `Formatter` still accepts lambdas. That is why default methods allow many APIs to add new behavior without forcing every implementing class to rewrite code.

However, if an interface inherits from two interfaces with **matching-signature defaults**, it must still resolve the conflict under language rules; adding the **@FunctionalInterface** annotation does not pick a default automatically. The compiler may report a conflict error or an invalid SAM count when the abstract contract no longer fits.

**Do not overuse defaults** merely to avoid writing implementations in classes. Default methods fit when there is a **sensible default behavior for all implementing classes**, without arbitrarily relying on internal state found only in one concrete type.

## 13. When Should You Override vs. Change the Design?

Choose a strategy matching the business semantics:

| Scenario | Approach to consider | Reason |
| --- | --- | --- |
| Two independent defaults collide on signature, and one behavior fits the class | Override in the class and select the desired logic | Clear decision right at the point of use |
| Two independent defaults collide on signature and can be combined sensibly | Override and call `A.super`/`B.super` | Reuses existing implementations |
| Multiple classes share the same resolution | Place the default override in a common subinterface | Centralizes policy, reduces duplication |
| Each class needs its own rule | Declare abstract in a subinterface or require class overrides | Avoids forcing a wrong common rule across contexts |
| Two defaults share a name but have completely different meanings | Redesign/rename methods or use composition | Avoids confusing long-term contracts |
| Two methods have the same signature but incompatible return types | Redesign the API | Cannot be solved by a single valid override |
| Interface default collides with a concrete class method | Use the class method by priority rule, or override intentionally | Prevents dispatch misunderstandings |
| Two branches inherit one original default | Usually no override needed | There are not two independent implementations to pick from |

**Composition** can be simpler than making a class implement too many interfaces whose default behaviors are hard to coordinate. For instance, a class holds two separate helper objects for logging and metrics rather than inheriting two interfaces that both want to define `record()` with different meanings. Multiple inheritance via interfaces is not always the most natural representation.

For widely used APIs, adding a default method to an interface can help compatibility with old classes, yet can also **create new conflicts** if clients simultaneously implement another interface with a matching method. Thus API evolution still requires testing source/binary compatibility in realistic inheritance scenarios; no default addition can be treated as unconditionally safe.

## 14. Decision Flowchart for Multiple Same-Named Methods

~~~text
A class/interface sees multiple methods with the same name
                      |
                      v
          Do the signatures actually collide?
             /                   \
            No                   Yes
            |                      |
     Consider overloads     Is there a higher-priority
     at actual call sites   matching class method?
                              /              \
                            Yes               No
                             |                |
                      Prioritize matching  Does a subinterface have
                      class method         a specialized override?
                                            /           \
                                          Yes           No
                                           |             |
                                     Use more      Are there multiple peer
                                     specific      independent defaults?
                                     default         /        \
                                                    No        Yes
                                                    |          |
                                             Check shared   Must resolve via
                                             origin & other override or
                                             constraints    redesign
~~~

The diagram is a reasoning aid, not a replacement for all detailed rules on subsignatures, return types, abstract methods, static methods, and inheritance relationships. When facing a compile error, inspect the exact signature rather than comparing method names alone.

## 15. Common Mistakes

| Misconception or code pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| "`implements A, B` means `A` always wins" | `implements` order does not pick a default | Override or rely on a more specific interface |
| "Two defaults share a signature, so Java picks the first" | No priority between two independent defaults | Provide an explicit override |
| "Cast to `A` to invoke `A`'s default" | Instance dispatch still finds the override on the actual class | Call `A.super.method()` in a valid context |
| "`super.method()` is equivalent to `A.super.method()`" | Class `super` and qualified interface `super` differ | Specify `A.super` when you need `A`'s default |
| "`A.super.method()` can call any ancestor interface" | Restricted by direct superinterface and override rules | Check extends/implements relationships and context |
| "Two diamond branches always conflict" | They may point to one shared default | Trace the ultimate defining source |
| "A subinterface also uses `implements` instead of `extends`" | Interfaces inherit interfaces using `extends` | Use `interface C extends A, B` |
| "Interface `default` always beats a class method" | Concrete class methods take precedence | Inspect the class hierarchy first |
| "Can override using a `private` method" | Interface methods are public per contract | Use `public` when overriding |
| "Two methods differing in return type are overloads" | Return type does not distinguish signatures | Pick different names/contracts if incompatible |
| "Interface static methods get mixed into classes" | Interface static methods are not inherited like defaults | Call via `InterfaceName.method()` |
| "Adding a default method cannot affect client code" | Can cause conflicts with other interfaces | Audit simultaneously implemented interfaces |
| "Switching to a lambda resolves conflicts automatically" | Lambdas only implement a SAM, not pick between two defaults | Fix interface structure or implement an override |
| "`@Override` changes priority rules" | The annotation only assists override checking | Method selection rules remain governed by Java |

## 16. Self-Check Exercises

### Exercise 1: Two Independent Defaults

Given:

~~~java
interface A {
    default int number() { return 1; }
}

interface B {
    default int number() { return 2; }
}
~~~

**Task:** declare a class `C implements A, B` such that `number()` returns **3**.

**Suggested answer:**

~~~java
class C implements A, B {
    @Override
    public int number() {
        return A.super.number() + B.super.number();
    }
}
~~~

The two snippets are illustrative examples and must be placed in an appropriate shared declaration scope. `C` cannot be left empty because two independent defaults share the signature.

### Exercise 2: Superclass or Interface?

Given a `Base` with **public String name()** returning `"Class"` and an interface `I` with **default String name()** returning `"Interface"`. `Child extends Base implements I` without overriding. What does **Child.name()** return?

**Answer:** `"Class"`, because the concrete method inherited from the superclass takes priority.

### Exercise 3: More Specific Interface

Given `Parent` with default `greet()` returning `"Parent"`. `Child extends Parent`, overriding default `greet()` to return `"Child"`. Class `Test implements Parent, Child`. What is the result of **new Test().greet()**?

**Answer:** `"Child"`, because `Child` is a more specific inheriting interface and overrode `Parent`'s default.

### Exercise 4: Shared-Root Diamond

`Origin` has default `id()`, `Left extends Origin`, `Right extends Origin`, and `Neither implements Left, Right`. Neither branch overrides `id()`. Does `Neither` need to override `id()`?

**Answer:** not just to resolve a conflict, because both branches inherit the same default from `Origin`.

### Exercise 5: Incompatible Return Types

If `A` has **default String get()** and `B` has **default Integer get()**, can a class implementing `A, B` resolve it with **public Object get()**?

**Answer:** no. **Object** is not a return type capable of validly overriding both `String` and `Integer` in that situation. The two return contracts are incompatible; the interfaces must be redesigned.

### Exercise 6: Subinterface Resolving a Conflict

Two interfaces `A` and `B` both have **default void log()**. State how to create `interface C extends A, B` so classes implementing `C` do not have to resolve the conflict themselves.

**Answer:** `C` declares a new **default void log()** and can call **A.super.log()** and **B.super.log()** in the designed order. If `C` instead declares `log()` abstract, concrete classes implementing `C` must implement it themselves.

### Exercise 7: Distinguishing Static Methods

If `A` and `B` both have **static String version()**, must class `X implements A, B` override `version()` to resolve a default conflict?

**Answer:** no. Interface static methods are not default instance methods. Call `A.version()` or `B.version()` depending on context.

### Exercise 8: Observing Dispatch

If `Combined implements Left, Right` and overrides **public String label()**, why does **((Left) combined).label()** still invoke the override?

**Answer:** because casting only changes the visible static type at the call site, not the object's actual runtime class. Instance method dispatch uses the matching implementation of the actual class. To call a specific default, use qualified interface super syntax where valid.

## Summary

With multiple default methods, Java prioritizes **a class method** when applicable, or **a default from a more specific inheriting interface**. If there are **two independent, peer default implementations with the same signature**, there is no automatic selection: the class or subinterface must **override**, or the designer must change the model.

The **InterfaceName.super.method()** syntax lets you invoke a specific default in valid contexts, whereas **casting** to an interface does not. Multi-branch diamonds conflict only when competing definitions actually exist; inheriting a single root default does not inherently conflict.

In modern Java code, treat default methods as an **intentional shared behavioral contract**, prefer meaningful method names, limit interfaces with overlapping responsibilities, and test the impact when extending APIs.
