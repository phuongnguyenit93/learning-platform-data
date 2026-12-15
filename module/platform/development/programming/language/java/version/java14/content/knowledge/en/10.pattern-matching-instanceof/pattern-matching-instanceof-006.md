# Relationship of the `instanceof` Pattern with Inheritance, Interfaces, and Casting (Java 17+)

## 1. Big picture

**Pattern matching for `instanceof`** lets a single expression both **check an object's actual type** and **declare a variable of the matching type**, instead of testing first and casting manually afterward. The feature was introduced as a preview in Java 14, became **standard in Java 16 (JEP 394)**, and continues to be supported in modern Java.

Core syntax:

```java
Object value = "Hello";

if (value instanceof String text) {
    System.out.println(text.toUpperCase()); // HELLO
}
```

In `value instanceof String text`:

1. `value` is the expression holding the object reference being tested.
2. `String` is the **target type** of the *type pattern*.
3. `text` is a **pattern variable** of type `String`. It is initialized and usable only where the compiler proves the match succeeded.
4. For any non-`String` object, or `value == null`, the check returns `false` and no valid `text` variable exists on the failing branch.

The `instanceof` pattern is commonly used when the original variable has type **superclass, interface, or `Object`**, while a handling branch needs APIs specific to a **subclass or implementing class**.

**Lesson scope:** stable type patterns in `instanceof` and their relationship with the Java type system, particularly Java 17+. The lesson uses standardized syntax, avoiding preview primitive patterns or legacy Java 14 preview flags.

## 2. Inheritance determines why a pattern can match

Suppose we have this hierarchy:

```java
interface Named {
    String name();
}

abstract class Animal implements Named {
    private final String name;

    protected Animal(String name) {
        this.name = name;
    }

    @Override
    public String name() {
        return name;
    }
}

final class Dog extends Animal {
    private final String breed;

    Dog(String name, String breed) {
        super(name);
        this.breed = breed;
    }

    String breed() {
        return breed;
    }
}

final class Cat extends Animal {
    Cat(String name) {
        super(name);
    }
}
```

The snippet above contains **illustrative type declarations**; to run standalone, use the complete program in section 9.

Relationships:

- `Dog extends Animal` and `Cat extends Animal`: `Dog` and `Cat` are **subtypes** of `Animal`.
- `Animal implements Named`: every `Dog`/`Cat` instance also satisfies the `Named` interface through inheritance.
- `Dog` defines a `breed()` method that neither the superclass `Animal` nor the interface `Named` **declares**.

Thus, given a reference of the superclass type:

```java
Animal animal = new Dog("Milo", "Beagle");

System.out.println(animal.name()); // Milo (method present on Animal)
if (animal instanceof Dog dog) {
    System.out.println(dog.breed()); // Beagle (Dog's method)
}
```

**Key point:** the static type of `animal` is `Animal`, but the runtime object is a `Dog`. `instanceof Dog dog` tests the **actual runtime object**, not just the variable's declared type. When the branch matches, `dog` has static type `Dog`, allowing `breed()` to be called.

If `animal` is `new Cat("Nora")`, `animal instanceof Dog dog` returns `false`. No conversion turns a `Cat` into a `Dog`.

### 2.1. Testing both superclass and subclass

```java
Object obj = new Dog("Milo", "Beagle");

System.out.println(obj instanceof Animal); // true
System.out.println(obj instanceof Dog);    // true
System.out.println(obj instanceof Named);  // true
System.out.println(obj instanceof Cat);    // false
```

This example is in the same scope as the class declarations above. A `Dog` object satisfies multiple types **at once**: `Dog` itself, superclass `Animal`, interface `Named`, and `Object`. `instanceof` checks compatibility with the **target type** on that object.

### 2.2. Why branch order affects behavior

Given this chain:

```java
if (obj instanceof Animal animal) {
    System.out.println(animal.name());
} else if (obj instanceof Dog dog) {
    System.out.println(dog.breed());
}
```

The `Dog` branch **will never execute** for a `Dog` object, because that object already matched the broader `Animal` branch at the top. For branches requiring specialized behavior, check **more specific types before** broader ones:

```java
if (obj instanceof Dog dog) {
    System.out.println(dog.breed());
} else if (obj instanceof Animal animal) {
    System.out.println(animal.name());
}
```

For the same `Dog` object, the second version enters the `Dog` branch. This is a consequence of `if/else if` running sequentially, **not** an automatic “most-specific pattern” selection mechanism.

## 3. `interface` and `record implements interface`

An interface defines a **contract**, while an object can belong to any implementing class. If a variable has type `Named`:

```java
Named value = new Dog("Milo", "Beagle");
System.out.println(value.name()); // Milo

if (value instanceof Dog dog) {
    System.out.println(dog.breed()); // Beagle
}
```

The code calls `name()` through the interface using **polymorphism**. A pattern is needed only when accessing details specific to `Dog`, such as `breed()`.

A `record` can also **implement an interface**:

```java
interface Named {
    String name();
}

record Badge(String name, int level) implements Named {}
```

The auto-generated `name()` accessor of the record is `public String name()`, satisfying `Named.name()`. A record is implicitly `final` and cannot `extends Animal`, yet **it can implement interfaces**:

```java
Named item = new Badge("STAFF", 3);

System.out.println(item.name()); // STAFF

if (item instanceof Badge badge) {
    System.out.println(badge.level()); // 3
}
```

**Selection table by static type:**

| Reference type | Actual object | Pattern check | Result |
| --- | --- | --- | --- |
| `Object` | `new Dog(...)` | `instanceof Dog dog` | Matches |
| `Animal` | `new Dog(...)` | `instanceof Dog dog` | Matches |
| `Named` | `new Dog(...)` | `instanceof Animal animal` | Matches |
| `Named` | `new Badge(...)` | `instanceof Badge badge` | Matches |
| `Named` | `new Badge(...)` | `instanceof Dog dog` | Does not match |
| `Object` | `null` | `instanceof Named named` | Does not match |

If the code only needs `name()`, call **`item.name()` on the `Named` interface** rather than repeatedly branching on `Dog`, `Cat`, and `Badge`. Pattern matching is appropriate when you genuinely need specialized branches or when inspecting heterogeneous inputs.

## 4. `instanceof` patterns and casting: similarities and differences

### 4.1. Traditional approach: check then explicit cast

```java
static String oldStyle(Object input) {
    if (input instanceof Dog) {
        Dog dog = (Dog) input; // Explicit cast after check
        return dog.breed();
    }
    return "not dog";
}
```

This is an **illustrative method inside a class that has type `Dog`**. It remains valid in modern Java; it is simply longer and prone to bugs when checking one type and casting to another.

### 4.2. Pattern approach: check and bind in one step

```java
static String withPattern(Object input) {
    if (input instanceof Dog dog) {
        return dog.breed(); // dog already has type Dog
    }
    return "not dog";
}
```

The business result is equivalent: `dog` is a reference to **the same checked object**. Java does not create another `Dog` instance or invoke a constructor. The pattern reduces type-name repetition and lowers the chance of check/cast mismatches.

### 4.3. Unchecked casting can throw `ClassCastException`

```java
Object obj = new Dog("Milo", "Beagle");

// If you skip checking and cast to the wrong type:
String name = (String) obj; // ClassCastException at runtime
```

This snippet **intentionally fails at runtime**, because the static type `Object` permits casting to `String`, yet the actual object is a `Dog`. `if (obj instanceof String s)` returns `false` instead of performing an invalid cast.

Distinctions:

- **`instanceof` (type pattern):** checks the type relationship at runtime; if unmatched, returns `false` and binds no pattern variable.
- **Cast `(T) expr`:** a type conversion expression that either succeeds or throws `ClassCastException` if the runtime object is incompatible.
- **Upcast:** `Dog dog = ...; Animal a = dog;` or `Named n = dog;` is usually implicit and needs neither `instanceof` nor an explicit cast.
- **Downcast:** going from `Animal`/`Named`/`Object` to `Dog` requires compatibility checking; a type pattern is usually the clearest choice when `Dog`-specific methods are needed.

**Do not use `instanceof` only to check and then cast to the same type a second time**; the pattern variable already carries the target type.

### 4.4. Polymorphism reduces the need for casting

Given:

```java
static String showName(Named value) {
    return value.name();
}
```

both `showName(new Dog("Milo", "Beagle"))` and `showName(new Badge("STAFF", 3))` work **without any pattern**. The method is dispatched via the interface contract and the object's implementation. When designing APIs, prefer shared superclass/interface methods; use patterns when behavior truly depends on the subtype.

## 5. Pattern variable scope (*flow scoping*)

A pattern variable can only be used where the compiler proves the pattern **matched**. This is **flow scoping**, rather than simply looking at curly braces.

### 5.1. `if` and the `&&` operator

```java
static boolean isLongText(Object value) {
    if (value instanceof String text && text.length() >= 5) {
        return true;
    }
    return false;
}
```

On the right-hand side of `&&`, `text` is already valid because the left-hand condition must be `true` before Java evaluates the right-hand side (**short-circuit AND**). The `instanceof String text` pattern both ensures `String` type and avoids casting to call `length()`.

### 5.2. Negation and early return

```java
static String upperOrFallback(Object input) {
    if (!(input instanceof String text)) {
        return "not string";
    }
    return text.toUpperCase(java.util.Locale.ROOT);
}
```

The `return text...` line after `if` is valid because execution continues only when `instanceof String` succeeded. `text` remains within the definitely-matched scope.

This example also shows that when `input == null`, the result is `"not string"`; patterns do not match `null`.

### 5.3. `||` does not guarantee the pattern matched

```java
// INTENTIONALLY INVALID — illustrates compile error:
static boolean invalid(Object value) {
    return value instanceof String text || text.isEmpty();
}
```

The right-hand side of `||` can execute **when the left-hand side is false**, so `text` is not guaranteed to be assigned. `javac` may report `cannot find symbol: variable text`. Do not fix this by casting there; write an appropriate condition instead, such as:

```java
static boolean valid(Object value) {
    return value instanceof String text && !text.isEmpty();
}
```

The right formula depends on the business intent. `&&` in the second snippet means “is a String and not empty”, not a mechanical replacement for every `||` expression.

### 5.4. Pattern variables do not exist by default in `else`

```java
if (obj instanceof Dog dog) {
    System.out.println(dog.breed()); // dog is valid
} else {
    System.out.println("Not a dog");
    // dog.breed(); // INVALID: no matched dog in else
}
```

Two separate `if` branches can declare pattern variables with the same name in non-overlapping scopes, though clear names are preferable to prevent confusion.

## 6. Type compatibility at compile time

`instanceof` is **not** an arbitrary check between any pair of types. The compiler must determine that the check/cast could be valid under Java's type relationships and language constraints.

Example with unrelated final classes:

```java
// INTENTIONALLY INVALID:
static boolean impossible(String text) {
    return text instanceof Integer number;
}
```

`String` and `Integer` are both `final` classes without a compatible subtype relationship; the compiler knows a value with static type `String` can never be an `Integer`. The error occurs **at compile time**, rather than returning `false` at runtime.

Conversely, when the expression has static type `Object` or a sufficiently general interface, multiple runtime implementations are possible:

```java
static boolean isInteger(Object value) {
    return value instanceof Integer number && number > 0;
}
```

This is valid: an `Object` can refer to an `Integer` instance. The pattern variable `number` has type `Integer`, so `number > 0` unboxes for numeric comparison.

### 6.1. Beware always-matching patterns and source release

Type pattern rules have one difference across Java releases:

```java
// Illustrative example, do not put in the Java 17 program in section 9:
String text = "hello";
if (text instanceof String same) {
    System.out.println(same);
}
```

- With **`javac --release 17`**, the case where static type `String` is already a subtype of pattern type `String` is rejected by the compiler; it treats it as an unnecessary pattern check.
- With **`javac --release 21`** (and modern Java releases supporting *unconditional type patterns*), this snippet is accepted and still **does not match if the value is `null`**.
- Even if a release permits it, when you already have a `String` variable `text`, usually **use `text` directly** or check `text != null` if that is what you actually need, rather than writing a redundant pattern.

This is a **compiler-rule change depending on `--release`**, so when a project targets Java 17 you must verify with `--release 17` rather than extrapolating from newer JDKs.

## 7. Interfaces, generics, and runtime checking limits

Java generics use **type erasure**, so type arguments like `String` in `List<String>` are not always present at runtime to test via `instanceof`.

Valid example:

```java
Object obj = java.util.List.of("one", "two");

if (obj instanceof java.util.List<?> list) {
    System.out.println(list.size()); // 2
}
```

`List<?>` is a type that can check for a list whose element type is **unknown**. Accessing `list.get(0)` yields `Object`; it cannot automatically be assigned to `String` without further checking.

Example that **does not compile** from an `Object` variable:

```java
// INTENTIONALLY INVALID:
Object obj = java.util.List.of("one", "two");
if (obj instanceof java.util.List<String> words) {
    System.out.println(words.get(0));
}
```

The compiler cannot verify the `String` argument of `List<String>` from an `Object` this way; the type argument is not reifiable runtime information of the object. Avoid blind `(List<String>)` casts, which trigger unchecked warnings and risk failures when reading elements. When you must guarantee every element is a `String`, check each element or validate data per the API contract.

**Important nuance:** the rules for `instanceof` with parameterized types also depend on the **expression's static type and the validity of casting conversion**. Do not mechanically conclude that every concrete type argument after `instanceof` is forbidden. The `Object` → `List<String>` case above is invalid; `List<?>` is the most appropriate general option for data with unknown element types.

### 7.1. Arrays carry component type information at runtime

Unlike erased generic type arguments, Java arrays retain their component type for runtime checks:

```java
Object data = new String[] {"a", "b"};

if (data instanceof String[] names) {
    System.out.println(names.length); // 2
}
```

This can be helpful when handling mixed inputs from legacy libraries. Still, prefer clear input interfaces/types instead of repeated type checks whenever possible.

## 8. When to use `instanceof`, when to use polymorphism?

| Need | Preferred approach | Reason |
| --- | --- | --- |
| Invoke shared behavior `name()` on any `Named` object | `value.name()` via interface | No need to know the subtype |
| Need `Dog`-specific method `breed()` | `if (value instanceof Dog dog)` | Guarded, gives a properly typed `Dog` variable |
| Accept `Object` at an API boundary and classify data | Pattern with explicit fallback branches | Dynamic input needs runtime inspection |
| Handle multiple types sharing behavior where a common interface is feasible | Design a common interface/polymorphic method | Avoids scattered `instanceof` branches |
| Prevent `ClassCastException` when narrowing from supertype to subtype | Pattern before calling subtype methods | Avoids blind casts |
| Logic based on record fields | Type pattern (Java 17+) or record pattern if the project uses Java 21+ | Keeps feature and version requirements distinct |
| Only checking `null` on a variable that already has the needed type | `value != null` | A pattern may be redundant |

**Record patterns** (deconstruction) are a separate mechanism, standardized in Java 21, that can test a record type and extract its components in one pattern. This lesson focuses on **type patterns** like `obj instanceof Badge b`, which are Java 17+ compatible. When upgrading to record patterns, you must still respect subtype/interface constraints, `null` handling, and variable scoping per your target version's specification.

### 8.1. Do not rely on type switching for every business change

If adding a new subclass forces updating dozens of `if (x instanceof SubType)` blocks, revisit the design: move shared behavior into an interface or abstract superclass method. Patterns shine at **processing boundaries** (parsers, adapters, event dispatch, plugin payloads, logging) or when subtypes have genuinely distinct capabilities.

## 9. Standalone Java 17+ program with verified output

Save to the exact file **`PatternHierarchyDemo.java`**:

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class PatternHierarchyDemo {
    interface Named { String name(); }

    static abstract class Animal implements Named {
        private final String name;

        protected Animal(String name) {
            this.name = Objects.requireNonNull(name);
        }

        @Override
        public String name() { return name; }
    }

    static final class Dog extends Animal {
        private final String breed;

        Dog(String name, String breed) {
            super(name);
            this.breed = Objects.requireNonNull(breed);
        }

        String breed() { return breed; }
    }

    static final class Cat extends Animal {
        Cat(String name) { super(name); }
    }

    record Badge(String name, int level) implements Named {}

    static String describe(Object object) {
        if (object instanceof Dog dog && dog.breed().startsWith("B")) {
            return "dog:" + dog.name() + ":" + dog.breed();
        }
        if (object instanceof Badge badge) {
            return "badge:" + badge.name() + "#" + badge.level();
        }
        if (object instanceof Named named) {
            return "named:" + named.name();
        }
        if (object instanceof List<?> list) {
            return "list-size:" + list.size();
        }
        return "other";
    }

    static String upperOrFallback(Object input) {
        if (!(input instanceof String text)) {
            return "not string";
        }
        return text.toUpperCase(Locale.ROOT);
    }

    static String legacyDogBreed(Object input) {
        if (input instanceof Dog) {
            Dog dog = (Dog) input;
            return dog.breed();
        }
        return "not dog";
    }

    static String interfaceDispatch(Named value) {
        return value.name();
    }

    public static void main(String[] args) {
        Object dog = new Dog("Milo", "Beagle");
        System.out.println(describe(dog));
        System.out.println(describe(new Cat("Nora")));
        System.out.println(describe(new Badge("STAFF", 3)));
        System.out.println(describe(List.of("one", "two")));
        System.out.println(describe(null));
        System.out.println(upperOrFallback("java"));
        System.out.println(upperOrFallback(7));
        System.out.println("legacy=" + legacyDogBreed(dog));
        System.out.println("interface="
                + interfaceDispatch(new Badge("TEAM", 1)));

        try {
            String forced = (String) dog;
            System.out.println(forced);
        } catch (ClassCastException ex) {
            System.out.println("bad cast -> ClassCastException");
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 PatternHierarchyDemo.java
java PatternHierarchyDemo
```

**Exact** output:

```text
dog:Milo:Beagle
named:Nora
badge:STAFF#3
list-size:2
other
JAVA
not string
legacy=Beagle
interface=TEAM
bad cast -> ClassCastException
```

### Output explanation

1. **`dog:Milo:Beagle`**: the variable has static type `Object`, while the object is a `Dog`; the `Dog dog` pattern matches and `dog.breed().startsWith("B")` is true.
2. **`named:Nora`**: `Cat` matches neither `Dog` nor `Badge`, yet inherits `Animal` implementing `Named`; thus it matches `Named named`.
3. **`badge:STAFF#3`**: `Badge` is a record implementing `Named`, and the `Badge` branch precedes the broader interface branch so it is selected.
4. **`list-size:2`**: the `List` object matches `List<?> list`; `size()` can be called without knowing element types.
5. **`other`**: `null` matches no type pattern.
6. **`JAVA`**: `upperOrFallback` uses pattern negation plus early return; `text` is valid after the guard.
7. **`not string`**: `Integer` does not match `String`, returning the safe fallback.
8. **`legacy=Beagle`**: checking the type then casting manually still works, though it is more verbose.
9. **`interface=TEAM`**: `Badge`'s `name()` satisfies `Named`; invoking through the interface requires no pattern.
10. **`bad cast -> ClassCastException`**: directly casting an `Object` variable referencing a `Dog` to `String` fails at runtime; the exception is intentionally caught.

## 10. Compile-time errors vs. runtime errors to distinguish

### Error A — Trying to use a pattern variable after `||`

```java
// WrongScope.java — INTENTIONALLY INVALID:
class WrongScope {
    static boolean f(Object obj) {
        return obj instanceof String s || s.isEmpty();
    }
}
```

With `javac --release 17 WrongScope.java`, the compiler cannot find `s` on the right-hand side of `||`. The pattern variable is not guaranteed to be bound if the left-hand side is false.

### Error B — Using an uncheckable generic type argument

```java
// NonReifiable.java — INTENTIONALLY INVALID:
import java.util.List;

class NonReifiable {
    static boolean f(Object data) {
        return data instanceof List<String> words;
    }
}
```

With `javac --release 17 NonReifiable.java`, the compiler reports `Object cannot be safely cast to List<String>`. You can check `List<?>`, then inspect elements if the application truly requires element typing.

### Error C — Test/cast with no compatible type relationship

```java
// INTENTIONALLY INVALID:
String text = "A";
boolean match = text instanceof Integer; // String and Integer are incompatible
```

This is a **compile-time** error; Java forbids such an impossible conversion expression. If the variable has type `Object`, then `obj instanceof Integer` compiles and yields `false` when the object is not an `Integer`.

### Error D — Unguarded cast

```java
Object value = new Object();
String text = (String) value; // COMPILES, throws ClassCastException at runtime
```

This is a **runtime** error, unlike Error C. Fix it by designing APIs with proper types or using `if (value instanceof String s)` and then using `s`.

### Error E — Redundant pattern and Java 17/21 difference

```java
// AlwaysTrue.java — unnecessary test:
class AlwaysTrue {
    static boolean f(String text) {
        return text instanceof String value;
    }
}
```

With `--release 17`, the compiler rejects the unconditional pattern; with `--release 21`, the example above compiles. Do not confuse language-level rules with rules across all modern JDKs. For code supporting both Java 17 and Java 21+, replace it with `return text != null;` if the actual goal is checking non-`null`.

## 11. Self-assessment exercises

**Question 1:** Given `Animal a = new Dog("Milo", "Beagle");`, why does `a.name()` compile while `a.breed()` fails to compile?

**Answer:** Static type `Animal` guarantees `name()`, and does not declare `breed()`. Use `if (a instanceof Dog dog) { dog.breed(); }` when subtype-specific behavior is needed.

**Question 2:** Given `Named n = new Badge("STAFF", 3);`, why is `n.name()` valid while `n.level()` is invalid?

**Answer:** `Named` only exposes `name()`. The pattern `n instanceof Badge badge` allows calling `badge.level()` if the runtime object is truly a `Badge`.

**Question 3:** Given `Object o = null; if (o instanceof Object x) { ... }`, does execution enter the `if` branch?

**Answer:** No. Type patterns via `instanceof` do not match `null`, even when the target type is `Object`.

**Question 4:** Why is `if (o instanceof String s && s.length() > 3)` valid while `if (o instanceof String s || s.length() > 3)` is invalid?

**Answer:** With `&&`, the right-hand side is evaluated only when the pattern matched and `s` is initialized; with `||`, the right-hand side may execute when the pattern is false.

**Question 5:** Given `Object o = List.of("A");`, can you check `o instanceof List<String> words`?

**Answer:** Not written that way, because the generic element type cannot be safely checked from `Object`. Use `List<?>` to check the list type and validate elements separately.

**Question 6:** To print the name of every `Named`, should you use `if (n instanceof Dog d) ... else if (n instanceof Badge b) ...` or `n.name()`?

**Answer:** `n.name()` is the better choice because the shared behavior is already on the interface. Patterns are only needed when handling subtype-specific properties or behavior.

**Question 7:** Can two objects of different classes that both implement `Named` both match `instanceof Named named`?

**Answer:** Yes. Interface tests check the implemented runtime type, without requiring objects to share the same concrete class.

## 12. Practical coding checklist

- [ ] Identify the expression's static type (`Object`, superclass, interface) and the runtime types that may appear.
- [ ] Use `obj instanceof SubType value` when subtype-specific APIs are needed, and use `value` instead of casting a second time.
- [ ] Prefer shared methods on the superclass/interface when the task does not depend on the subtype.
- [ ] Order `if/else if` branches from specific → broad when an object can match multiple types.
- [ ] Remember that `null` never matches an `instanceof` type pattern.
- [ ] Respect flow scoping: `&&` and guard-return can keep the pattern variable valid; `||`/`else` do not do so automatically.
- [ ] Do not blindly cast from `Object`; distinguish compile-time unrelated-type errors from runtime `ClassCastException`.
- [ ] For generics, use `List<?>` when checking an object with unknown elements; do not infer `List<String>` from runtime.
- [ ] Check the actual `--release` level, especially unconditional pattern rule differences between Java 17 and Java 21.
- [ ] Avoid preview syntax if the project only uses standard features; use stable Java 16+ type patterns.

## Authoritative references still applicable

- [Oracle Java 17 — Pattern Matching for instanceof](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html): examples of subclass relationships, casts, and pattern variable scope.
- [Java Language Specification, Java SE 25 — §15.20.2 The instanceof Operator](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2): type checking, cast compatibility, and runtime rules of `instanceof`.
- [Java Language Specification, Java SE 25 — §6.3 Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3): flow scoping of pattern variables with `&&`, `||`, `!`, and `if`.
- [Oracle Java 16 — Java Language Changes](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html): milestone when `instanceof` pattern matching became standard.