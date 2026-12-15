# Relationship Between Inferred Types and Member Accessibility in Java (Java 10+)

## 1. Objective: `var` Changes Declaration Syntax, Not Member Access Rules

From Java 10 onward, `var` lets the compiler **infer the static type of a local variable** from its initializer expression. That static type determines which **fields, methods, and members** Java code is permitted to access at compile time.

An easy-to-see example:

~~~java
var text = "Java 10";        // Inferred type: String
System.out.println(text.length()); // Valid because String has length()

Object broad = "Java 10";    // Static type: Object
// broad.length();           // Compile error: Object does not declare length()
~~~

Both `text` and `broad` can point to a `String` object, yet **the static types of the two variables differ**. With `var`, the compiler uses the type of the **right-hand expression**; with `Object`, the programmer explicitly declares a broader type.

This lesson helps you:
- Distinguish the **inferred type**, the **declared static type**, and the **actual runtime class of the object**.
- Understand why `var` can enable calling more methods when the initializer has a concrete type, yet cannot bypass Java's access rules.
- Explain how **interfaces/superclasses**, factory methods, casts, generics, and overloaded methods affect member callability.
- Grasp the difference between **checking a call by static type** and **selecting an overridden method by runtime type**.
- Recognize a special case: `var` can preserve the type of an **anonymous class** and permit using members that exist only on that anonymous class.

The standalone runnable examples in this lesson use JDK 17 or later. These rules remain useful in modern Java; no preview features are required.

## 2. Fundamental Principle: Static Type Determines Callable Members

In Java, an expression has a **static type** at compile time. When writing `reference.method()` or `reference.field`, the compiler checks against the static type of `reference`:

1. Does that type have the member being called (directly or inherited)?
2. Is the member accessible at the current location, according to `public`, `protected`, package-private, or `private`?
3. Are the arguments and return type compatible under Java's rules?
4. If it is an overloaded method, which signature applies at compile time?

Only after the call is valid does Java, for **overridable instance methods**, use *dynamic dispatch* to execute the implementation matching the actual runtime class of the object. This runtime selection **does not make a method absent from the static type valid**.

Remember: `var` does not mean "this variable always knows all methods of the runtime object." It merely lets the compiler fill in the static type from the initializer.

## 3. Using `var` with a Concrete Constructor: Preserving the Concrete Class API

Suppose class `Dog` implements interface `Pet`:

~~~java
interface Pet {
    String sound();
}

class Dog implements Pet {
    @Override
    public String sound() {
        return "woof";
    }

    public String fetch() {
        return "ball";
    }
}
~~~

*This is an illustrative type definition, not a standalone file with `main`. Section 8 contains a complete program.*

Compare:

~~~java
var dog = new Dog();  // Inferred static type is Dog
Pet pet = new Dog();  // Declared static type is Pet

dog.sound();          // Valid: Dog has sound()
dog.fetch();          // Valid: Dog has fetch()
pet.sound();          // Valid: Pet declares sound()
// pet.fetch();       // Compile error: Pet does not declare fetch()
~~~

The variable `pet` still points to a `Dog` object, yet **`fetch()` cannot be called through static type `Pet`**. To invoke a `Dog`-specific member, you need a reference with an appropriate static type or safe type narrowing.

`var dog = new Dog();` also differs from `Pet dog = new Dog();` in design: the second expresses an **interface contract**, keeping code less coupled to the implementation class.

## 4. `var` Infers the Expression Type, Not the Actual Runtime Object Class

The inference result depends on the **declared return type** of a method, the type of a source variable, or the type of a cast expression.

Example (assuming `Pet` and `Dog` as above):

~~~java
static Pet createPet() {
    return new Dog();
}

// Inside a method:
var fromFactory = createPet(); // Inferred type: Pet
// fromFactory.fetch();        // Error: Pet does not have fetch()

Pet interfaceRef = new Dog();
var copied = interfaceRef;     // Inferred type: Pet
// copied.fetch();             // Also error: source type is Pet

var direct = new Dog();        // Inferred type: Dog
direct.fetch();                // Valid

var widened = (Pet) new Dog(); // Inferred type: Pet
// widened.fetch();            // Error
~~~

**Key point:** Even though `createPet()` always returns `new Dog()` in this example, the signature `static Pet createPet()` dictates that the call expression has type `Pet`. The compiler does not inspect the method body and use the runtime class to infer the type of `fromFactory`.

Common consequences:
- If an API returns `List<String>`, then `var items = api.getItems();` has static type `List<String>`, even if the implementation may be `ArrayList<String>`.
- If a source variable is declared `Object`, then `var next = source;` infers `Object`, regardless of whether `source` currently holds a `String`.
- Casting in the initializer can widen the inferred type: `var value = (CharSequence) "Java";` infers `CharSequence`, allowing `length()` but not calling `String`'s `toUpperCase()` directly.

`var` does not remember the "original type" of an object before it was viewed through an interface, superclass, or cast. The inferred type is strictly the type of the **initializer expression** determined by Java.

## 5. Runtime Polymorphism Does Not Replace Static Type Checking

When an interface or superclass declares a method, a subclass can **override** that method. A variable of the interface/superclass type can still invoke the common method, and Java executes the overridden version at runtime.

~~~java
Pet pet = new Dog();
System.out.println(pet.sound()); // woof, calls Dog's implementation

// pet.fetch(); // Compile error: Pet does not declare fetch()
~~~

The fact that `sound()` runs `Dog`'s version does not mean `pet` has static type `Dog`. **Whether a call is permitted** and **which implementation runs** are two separate decisions.

If you want to access `Dog`-specific functionality, Java 17+ supports pattern matching with `instanceof`:

~~~java
Pet pet = new Dog();
if (pet instanceof Dog dog) {
    System.out.println(dog.fetch()); // ball
}
~~~

The `dog` variable inside the `if` branch has static type `Dog`, so `fetch()` is valid. The outer `pet` variable **remains** `Pet` and does not automatically change types. This approach is particularly useful when you genuinely need to handle implementation-specific behavior, though it should not be overused if the shared behavior can be declared on the interface.

**Do not cast blindly**:

~~~java
// Dog dog = (Dog) somePet; // May throw ClassCastException if the object is not a Dog
~~~

Pattern matching `instanceof` checks before use; choosing to cast must be based on actual conditions, not on `var`.

## 6. Fields and Methods: Different Access Behavior When Using a Superclass

Members with the same name in a superclass and subclass can trigger two different mechanisms:
- **Overridden instance methods**: Java selects the implementation by runtime class after verifying the call is valid.
- **Hidden fields (field hiding)**: field name resolution is decided by the **static type of the expression to the left of the dot**, not by the runtime class.

Create the file **VarMemberResolutionDemo.java**:

~~~java
public class VarMemberResolutionDemo {
    static class Parent {
        String label = "parent";

        String say() {
            return "parent method";
        }
    }

    static class Child extends Parent {
        String label = "child";

        @Override
        String say() {
            return "child method";
        }

        String onlyChild() {
            return "child only";
        }
    }

    public static void main(String[] args) {
        var concrete = new Child(); // Static type Child
        Parent view = concrete;     // Static type Parent
        var inferred = view;        // Inferred type Parent

        System.out.println("concrete label = " + concrete.label);
        System.out.println("view label = " + view.label);
        System.out.println("inferred label = " + inferred.label);
        System.out.println("view say = " + view.say());
        System.out.println("inferred say = " + inferred.say());
        System.out.println("concrete extra = " + concrete.onlyChild());

        // inferred.onlyChild(); // Compile error: Parent does not have onlyChild()
    }
}
~~~

Run:

~~~bash
javac VarMemberResolutionDemo.java
java VarMemberResolutionDemo
~~~

**Exact output:**

~~~text
concrete label = child
view label = parent
inferred label = parent
view say = child method
inferred say = child method
concrete extra = child only
~~~

In this example:
1. `concrete` has static type `Child`, so it sees `Child.label` and `onlyChild()`.
2. `view` has static type `Parent`, so `view.label` accesses the field `Parent.label` even though the actual object is `Child`.
3. `inferred` is declared with `var`, yet its initializer is `view` of type `Parent`; therefore `inferred.label` also reads `Parent`'s field.
4. `view.say()` and `inferred.say()` both execute `Child`'s override, because calling `say()` is already valid on `Parent`.

**Design suggestion:** do not rely on field hiding to express polymorphism. If you want behavior to vary by implementation, defining a common overridable method is clearer.

## 7. Generics and Element Types Also Determine Callable Members

`var` preserves the generic type of the initializer expression when enough information exists. Therefore, the ability to call methods on collection elements depends on the **inferred** generic type, not solely on the runtime class of each element.

~~~java
var words = new java.util.ArrayList<String>();
words.add("Java");
System.out.println(words.get(0).length()); // 4
~~~

The inferred type of `words` is `ArrayList<String>`; `words.get(0)` has static type `String`, so `length()` is valid.

Compare:

~~~java
var values = new java.util.ArrayList<>();
values.add("Java");
values.add(10);

// values.get(0).length(); // Compile error: get(0) has type Object
Object first = values.get(0);
System.out.println(first.getClass().getSimpleName()); // String
~~~

When `new ArrayList<>()` has no target type and no constructor data, diamond inference selects `Object`; `var values` is inferred as `ArrayList<Object>`. Calling `add("Java")` after the declaration **does not make the compiler re-infer `String`**.

To give the list `String` elements, you can write:

~~~java
java.util.List<String> names = new java.util.ArrayList<>();
var directNames = new java.util.ArrayList<String>();
var copiedNames = new java.util.ArrayList<>(
        java.util.List.of("An", "Binh"));
~~~

- `names`: static type `List<String>`, because the left-hand side specifies the desired generic and interface.
- `directNames`: static type `ArrayList<String>`, because the constructor explicitly writes `String`.
- `copiedNames`: static type `ArrayList<String>`, because the constructor receives an argument of type `List<String>`.

All three allow calling `String` methods on elements retrieved via `get`. However, `names` only sees methods defined on the `List` interface, whereas variables typed as `ArrayList` can also call implementation-specific methods.

**Summary:** incorrect generic inference can cause **loss of API accessibility on elements** right at compile time. Do not use `Object` or scatter casts to paper over missing generic information in the initializer.

## 8. Complete Program: `var`, Interfaces, Factories, Overloads, and Anonymous Classes

Create the file **InferredMemberAccessDemo.java**:

~~~java
import java.util.ArrayList;

public class InferredMemberAccessDemo {
    interface Speaker {
        String speak();
    }

    static final class Dog implements Speaker {
        @Override
        public String speak() {
            return "woof";
        }

        String fetch() {
            return "ball";
        }
    }

    static Speaker createSpeaker() {
        return new Dog();
    }

    static String describe(String value) {
        return "String";
    }

    static String describe(Object value) {
        return "Object";
    }

    public static void main(String[] args) {
        var concrete = new Dog();
        Speaker speaker = concrete;
        var fromSpeaker = speaker;
        var fromFactory = createSpeaker();

        System.out.println("concrete speak = " + concrete.speak());
        System.out.println("concrete fetch = " + concrete.fetch());
        System.out.println("interface speak = " + fromSpeaker.speak());
        System.out.println("factory speak = " + fromFactory.speak());

        var typed = new ArrayList<String>();
        typed.add("Java");
        System.out.println("typed length = " + typed.get(0).length());

        var broad = new ArrayList<>();
        broad.add("Java");
        Object first = broad.get(0);
        System.out.println("broad runtime = "
                + first.getClass().getSimpleName());

        var text = "Java";
        Object asObject = text;
        System.out.println("overload inferred = " + describe(text));
        System.out.println("overload Object = " + describe(asObject));

        var anonymous = new Object() {
            String label() {
                return "local";
            }
        };
        System.out.println("anonymous label = " + anonymous.label());

        if (fromFactory instanceof Dog dog) {
            System.out.println("narrowed fetch = " + dog.fetch());
        }

        // fromFactory.fetch(); // Invalid: static type Speaker
        // fromSpeaker.fetch(); // Invalid: static type Speaker
        // broad.get(0).length(); // Invalid: element type Object
        // asObject.length(); // Invalid: static type Object
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac InferredMemberAccessDemo.java
java InferredMemberAccessDemo
~~~

**Exact output:**

~~~text
concrete speak = woof
concrete fetch = ball
interface speak = woof
factory speak = woof
typed length = 4
broad runtime = String
overload inferred = String
overload Object = Object
anonymous label = local
narrowed fetch = ball
~~~

What the program demonstrates:
1. `concrete` infers type `Dog`, so `fetch()` can be called. The two variables `fromSpeaker` and `fromFactory` infer `Speaker`, so only methods belonging to the interface can be called.
2. `typed` preserves generic `String`, so `get(0).length()` is valid; `broad` keeps generic `Object`, so `length()` cannot be called directly on the result of `get(0)`.
3. The two overloads `describe(String)` and `describe(Object)` are chosen based on the **static type of the argument expression**, even though `text` and `asObject` both refer to a string.
4. `anonymous` is inferred as the anonymous class type created by `new Object() { ... }`, so calling `anonymous.label()` is valid within that scope.
5. `instanceof Dog dog` introduces a pattern variable of type `Dog` after the check, so calling `fetch()` is valid. It does not change the static type `Speaker` of `fromFactory`.

## 9. When Overloads Exist, the Inferred Static Type Directly Affects the Call

Overloading means multiple methods share the same name with different parameter lists. The compiler selects the appropriate overload based on the **static type of the arguments** and method selection rules.

~~~java
static String choose(String value) { return "String"; }
static String choose(Object value) { return "Object"; }

// Inside a method:
var text = "hello";       // String
Object broad = text;      // Object
var inferredBroad = broad; // Object

System.out.println(choose(text));          // String
System.out.println(choose(broad));         // Object
System.out.println(choose(inferredBroad)); // Object
~~~

This is an illustrative snippet requiring the `choose` methods to be placed in the same class and the `println` statements inside a method; the complete program in section 8 already demonstrates the same mechanism.

Do not confuse this with **overriding**: overloads are resolved largely at compile time; an instance method chosen by signature may execute an override at runtime. `var` does not change those existing rules, yet it affects the **static type seen by the compiler**, thereby affecting which overload is selected.

## 10. Anonymous Classes: A Special Case of Member Accessibility

When instantiating an **anonymous class**, the type of `new ... { ... }` is the concrete anonymous class type, even though that class has no name you can write in a variable declaration in the usual way.

~~~java
var helper = new Object() {
    int answer() {
        return 42;
    }
};

System.out.println(helper.answer()); // 42
~~~

In Java 10+, `var` for a local variable can preserve the **inferred type of an anonymous class**, letting the compiler know the `answer()` method within the scope of `helper`. This is a clear example showing that **the inferred type can be more specific than an explicit type a programmer would normally write**.

Compare:

~~~java
Object widened = new Object() {
    int answer() {
        return 42;
    }
};

// widened.answer(); // Error: Object does not declare answer()
~~~

The variable `widened` has static type `Object`. Even though the runtime object is an anonymous class with `answer()`, `answer()` cannot be called through `Object`.

**Limitations to remember:**
- Members must still obey Java's access and scoping rules.
- If the object is returned through a method with return type `Object` or an interface, a `var` variable at the receiving site infers the **declared** return type and does not automatically retain the anonymous class's custom API.
- You should not intentionally build many anonymous-class-only methods to construct a long-term API. When a reusable contract is needed, define a named interface or class.

## 11. Access Modifiers Are Always Checked

`var` only infers types; it **does not elevate access privileges**. If the inferred type is a concrete class, `private` members of that class remain inaccessible from an outside class without permission; `protected` and package-private continue to obey their respective Java rules.

An illustrative example using two files in the same directory as two separate top-level classes.

**SecretBox.java**:

~~~java
public class SecretBox {
    private String secret = "hidden";

    public String reveal() {
        return secret;
    }
}
~~~

**SecretBoxDemo.java**:

~~~java
public class SecretBoxDemo {
    public static void main(String[] args) {
        var box = new SecretBox();
        System.out.println(box.reveal()); // hidden

        // System.out.println(box.secret);
        // Error if uncommented: secret is private to SecretBox
    }
}
~~~

Compile and run:

~~~bash
javac SecretBox.java SecretBoxDemo.java
java SecretBoxDemo
~~~

Output:

~~~text
hidden
~~~

This example illustrates that **having static type `SecretBox` does not mean seeing every member**. Accessibility rules are a separate check alongside whether a member exists on the type.

## 12. Common Errors

| Statement or code snippet | Issue | Proper understanding / fix |
| --- | --- | --- |
| `var pet = createPet(); pet.fetch();` while `createPet(): Pet` | Inferred type is `Pet`, which lacks `fetch()` | Use the common `Pet` API; narrow the type only when truly needed |
| `var list = new ArrayList<>(); list.get(0).length();` | Inferred element type is `Object` | Specify `String` in generics or supply a typed data source |
| `Object text = "abc"; text.length();` | `Object` does not declare `length()` | Declare `String` when a string contract applies, or check `instanceof String` |
| `var x = (CharSequence) "abc"; x.toUpperCase();` | Static type `CharSequence` lacks `toUpperCase()` | Call the `CharSequence` API or use `String` when appropriate |
| Thinking `var` bypasses `private` | Access rules are still enforced | Use the `public` API or design an appropriate access interface |
| Thinking an overridden method can be called without being declared on the interface | Dynamic dispatch only happens after the call is valid | Declare shared behavior on the interface or safely narrow the type |
| Expecting `var` to select overloads by runtime object | Overload resolution is based on static type at compile time | Check the type of the argument expression; pick the type matching your goal |
| Thinking a `var` declaration always exposes more API | If the initializer has an interface type, `var` still infers the interface | Check return signatures or source types, not just runtime class names |

The error-producing statements here are **illustrative snippets or intentionally invalid commands**, not complete programs. Test the runnable examples in sections 8 and 11 using the `javac`/`java` commands shown.

## 13. Should You Choose `var` or an Explicit Type?

| Situation | Usually appropriate choice | Reason |
| --- | --- | --- |
| Local variable, initializer is clearly a concrete class and concrete API is needed | `var dog = new Dog();` | Preserves `Dog` while avoiding repeating the type name |
| Wanting to constrain code to an interface contract | `Pet pet = new Dog();` | Readers immediately see the intended abstraction level |
| Factory method returns an interface and only the shared API is used | `var pet = createPet();` or `Pet pet = createPet();` | Both have static type `Pet`; choose whichever is clearer |
| Creating an empty collection with an exact element type | `List<String> names = new ArrayList<>();` | Target type makes generic inference explicit |
| Needing custom API of an anonymous class in a narrow scope | `var local = new Object() { ... };` | `var` preserves the anonymous class type |
| Overload call sensitive to parameter type | Consider an explicit type or deliberate cast | Makes compile-time selection easier to read and control |

A good rule of thumb: **do not choose `var` just to save keystrokes**. When you need to communicate an abstract contract or ensure member callability according to an intended API, consider an explicit type. `var` shines when the initializer makes the type obvious and causes no surprises for readers.

## 14. Knowledge Self-Check

**Question 1.** Given `var value = "Java";`, why is `value.length()` valid?

**Answer:** The initializer expression has type `String`, so `value` is inferred with static type `String`; the `length()` method is declared on this type.

**Question 2.** `var pet = createPet();`, where `createPet()` is declared to return `Pet` but creates a `Dog` internally. Can `pet.fetch()` be called directly?

**Answer:** No, if `fetch()` belongs only to `Dog`. The type inferred from the method signature is `Pet`; the runtime class does not expand the valid API on the variable.

**Question 3.** How does `var numbers = new ArrayList<Integer>();` differ from `var numbers = new ArrayList<>();` regarding `numbers.get(0).intValue()`?

**Answer:** In the first declaration, the result of `get(0)` has static type `Integer`, which has `intValue()`. In the second declaration, the element type is inferred as `Object`, so `intValue()` cannot be called directly.

**Question 4.** For the same `Child`, why can a variable of type `Parent` invoke `Child.say()`'s override yet cannot invoke `Child.onlyChild()`?

**Answer:** `Parent` declares `say()`, so the call is valid; the overridden implementation is chosen at runtime. `Parent` does not declare `onlyChild()`, so the call is rejected right at compile time.

**Question 5.** Why can `var anonymous = new Object() { int code() { return 7; } };` call `anonymous.code()`?

**Answer:** `var` can infer the concrete anonymous class type of the initializer. That type declares `code()`, so the call within the variable's scope is valid. If the variable were only declared as `Object`, `code()` would not be in the available API.

**Question 6.** Does `var box = new SecretBox();` allow an outside class to directly read `box.secret` when the field is `private`?

**Answer:** No. The inferred type only determines the static type; `private` access restrictions are still fully enforced by Java.

**Question 7.** Given `var text = "Java"; Object obj = text;`, how are the overloads `describe(String)` and `describe(Object)` chosen?

**Answer:** `describe(text)` selects the `String` overload; `describe(obj)` selects the `Object` overload. Selection is based on the static type of the argument expression, not the runtime class.

## 15. Core Takeaways

1. `var` **infers a static type from the initializer**; it does not alter member access rules.
2. **Static type** determines which members are callable, and **access modifiers** determine whether those members are accessible at the call site.
3. **Runtime type** can only select the overridden implementation of a valid instance call; it does not add new methods to an interface/superclass.
4. Concrete constructors typically let `var` preserve a concrete API; source variables or factories returning interfaces cause `var` to infer the interface.
5. Inferred generics directly affect element types and callable element methods; defaulting to `Object` when type info is missing can narrow the usable API.
6. `var` with an anonymous class is useful within a local scope, but does not replace designing a named interface when a durable API is needed.

**Still-applicable references:**
- [Java Language Specification 17, §14.4 — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4).
- [JLS 17, §15.12 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12).
- [JLS 17, §6.6 — Access Control](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.6).
- [OpenJDK — Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide).
