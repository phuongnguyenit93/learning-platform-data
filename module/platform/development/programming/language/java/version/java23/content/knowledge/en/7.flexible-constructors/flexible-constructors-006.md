# Flexible Constructors

## Initializing Fields Before `super` in Permitted Cases

Starting from Java 25, **Flexible Constructor Bodies** is a stable Java language feature under [JEP 513](https://openjdk.org/jeps/513). On JDK 25, 26, and 27, certain statements can be written in a constructor before an explicit `super(...)` or `this(...)` invocation. Preview does not need to be enabled to use this feature.

An important case is assigning values to certain instance fields of the class currently being created before the superclass constructor runs. This capability helps the subclass prepare necessary state before the superclass constructor calls a method that the subclass may override. However, the rules do not permit arbitrary use of the object being initialized: only field assignments meeting the conditions of the Java Language Specification are valid.

The statement section before the explicit constructor invocation is called the *prologue*; the section after that invocation is the *epilogue*. The *early construction context* includes the prologue and also the argument expressions of `super(...)` or `this(...)`, so the same restrictions on accessing the object being created also apply to arguments passed to the constructor.

### Why Initialize Fields Before `super(...)`?

When creating an object, Java allocates memory for fields and assigns default values before running constructors. For numeric types, the default value is typically `0`; for `boolean`, `false`; for reference types, `null`.

A superclass constructor can invoke an instance method overridden in a subclass. Java still uses dynamic dispatch during object initialization, so the subclass method can run before the subclass's field initializers are executed.

The following example can print `0` in `Base`'s constructor, even though `Child` declares `state = 42`:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private int state = 42;

    @Override
    void printState() {
        System.out.println(state);
    }
}

class Demo {
    public static void main(String[] args) {
        Child child = new Child();
        child.printState();
    }
}
```

Output:

```text
0
42
```

The `printState()` call in `Base()` runs before `Child`'s `state = 42` initializer. Therefore, the first call reads the default value `0`; only after the superclass constructor finishes does `Child`'s initializer assign `42`.

### Permitted Case: Assigning a Field Without an Initializer

Flexible Constructor Bodies allow a constructor to assign an instance field declared in that same class before calling `super(...)`, if the field meets the following conditions:

- The field is an instance field of the class declaring the constructor, not a field inherited from a superclass.
- The field declaration has no initializer. This is a field not initialized at its declaration site, commonly called a *blank field* or a *blank final field* if marked `final`.
- In the early construction context, the field appears only on the left-hand side of a simple assignment `=`. Reading the field's current value in the same context is disallowed.
- The assignment does not appear inside a lambda expression or an inner class declaration created within the early construction context.

The following example is valid on JDK 25 and later:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final int state;

    Child(int input) {
        if (input < 0) {
            throw new IllegalArgumentException("input must not be negative");
        }

        // state is a blank final field of Child itself.
        // The assignment occurs before Base() runs.
        this.state = input;
        super();
    }

    @Override
    void printState() {
        System.out.println("state = " + state);
    }
}

class Demo {
    public static void main(String[] args) {
        new Child(42);
    }
}
```

Output:

```text
state = 42
```

In `Child`'s prologue, the program checks the parameter and assigns `this.state`. Only then does `super()` call the `Base` constructor; when `Base` calls `printState()`, `Child`'s overridden method reads `state`, which already has the value `42`.

The `state` field can be `final` because it has no initializer and is assigned exactly once. Definite assignment rules still apply: every valid path of the constructor must assign the blank final field before the constructor ends, and that field cannot be assigned a second time.

### Disallowed Assignments

The most important condition is that the field must have no initializer and the assignment must not read the object being initialized. The following table illustrates common cases:

In the table, `name` and `count` are understood to be instance fields of the class being created, unless the row explicitly states an inherited field.

| Code in prologue | Valid? | Reason |
|---|---|---|
| `this.name = input;` | Yes, if `name` is a blank field of the current class | `this` is used only as the target of a permitted field assignment. |
| `name = input;` | Yes, under the same condition and when the name is not shadowed by a local variable/parameter | Field of the current class on the left-hand side of a simple assignment. |
| `int size = input.length();` | Yes | Only reads the parameter and invokes a method on the parameter object. |
| `name++;` or `name += 1;` | No | These operators need to read the current value of the field. |
| `this.count = this.count + 1;` | No | The right-hand side reads a field of the object being initialized; use a local variable or parameter instead. |
| `this.printState();` or `printState();` | No | Invokes an instance method of the object being initialized. |
| `this::printState` or `super.printState()` | No | Creates a method reference to the instance being created or accesses a member via `super`. |
| `System.out.println(this);` | No | Passes or observes the object being initialized. |
| `super.name = input;` or `name = input;` where `name` is an inherited instance field | No | Cannot access superclass fields in the subclass's early construction context. |

In addition, a field that already has an initializer cannot be assigned early:

```java
class Child extends Base {
    private int state = 10;

    Child(int input) {
        // Compilation error: state already has an initializer in its declaration.
        this.state = input;
        super();
    }
}
```

If you need to assign a field before `super(...)`, remove the initializer from the declaration and perform a valid assignment in the prologue. Do not replace a simple assignment with a compound assignment, increment/decrement, or an expression that reads the field's value.

### Statements Allowed in the Prologue

The prologue is the statement section preceding the explicit constructor invocation. In this section, you can perform tasks that do not reference the instance being created, such as:

- Validating parameters and throwing exceptions if data is invalid.
- Computing intermediate values from parameters or local variables.
- Calling static methods to normalize or transform data.
- Creating and using an independent object that does not need the instance being created as an enclosing instance.
- Assigning blank instance fields of the class being created under the stated conditions.

Argument expressions of `super(...)` also belong to the early construction context. For example, `super(this.limit)` is invalid because it reads a field of the instance being created; if you need to pass a value, compute it from parameters or local variables before the `super(...)` call.

For example, validation logic can be extracted into a static method:

```java
class Child extends Base {
    private final String code;

    Child(String rawCode) {
        String normalized = Child.normalize(rawCode);
        this.code = normalized;
        super();
    }

    private static String normalize(String rawCode) {
        if (rawCode == null || rawCode.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }
        return rawCode.trim().toUpperCase();
    }
}
```

`normalize` is a static method, so it does not need access to the `Child` instance being created. The return value is stored in a local variable and then assigned to the blank final field `code` before `super()`.

### Initialization Order and Significance of the Prologue

According to JLS §12.5, the initialization of a normal class object proceeds in the following main order:

1. Java allocates memory for the object and assigns default values to instance fields across the entire class hierarchy.
2. Parameters are assigned for the invoked constructor.
3. Statements in the constructor's prologue run, if any.
4. The explicit `super(...)` or `this(...)` constructor invocation executes. If the constructor has no explicit invocation, Java performs an implicit `super()` call before the constructor body.
5. Once the superclass constructor chain completes, Java runs instance field initializers and instance initializers of the current class in textual order.
6. The epilogue runs, i.e., the statements after the explicit constructor invocation.

Therefore, to assign a field before the superclass constructor runs, you must place the assignment in the prologue and write an explicit `super(...)` call afterward. If that call is omitted, Java inserts an implicit `super()` before the statements in the constructor body; those statements are no longer a prologue.

This ordering also explains why subclass field initializers cannot replace early assignment. Those initializers run only after the superclass constructor completes.

### Nested Class Case

The early construction context restricts access only to the instance of the class being created. Inside an inner class constructor, the enclosing class's object is a different instance; therefore, members of the enclosing instance can be accessed if a valid reference to it exists.

```java
class Outer {
    private int registrations;

    private void register() {
        registrations++;
    }

    class Inner extends Base {
        Inner() {
            // Outer.this is the enclosing instance, not the Inner being created.
            Outer.this.register();
            super();
        }
    }
}
```

Conversely, you cannot create an inner class whose creation requires the current `this` instance of the class being initialized as its enclosing instance. For example, `new InnerHelper()` in the prologue of `Outer`'s constructor is invalid if `InnerHelper` is a member inner class of `Outer`.

### Record Constructors

Records have their own constructor rules. The canonical constructor initializes the component fields and cannot explicitly call `super(...)` or `this(...)`. A noncanonical constructor must call the canonical constructor via `this(...)`; statements that prepare data and validate parameters can appear before that call.

```java
record Pair<T extends Number>(T x, T y) { }

record Rectangle(float width, float height) {
    Rectangle(Pair<Float> corner) {
        float widthValue = corner.x().floatValue();
        float heightValue = corner.y().floatValue();

        if (widthValue < 0 || heightValue < 0) {
            throw new IllegalArgumentException("dimensions must not be negative");
        }

        // Delegates to the canonical constructor, which initializes components.
        this(widthValue, heightValue);
    }
}
```

In this case, the prologue uses input data to compute and validate. Assigning `width` and `height` is performed by the canonical constructor. Do not apply the blank-field assignment before `super(...)` of regular classes to record component fields.

### History and Status by JDK

| JDK | JEP | Status |
|---|---|---|
| Java 22 | [JEP 447](https://openjdk.org/jeps/447) | First preview under the name *Statements before super(...)*. |
| Java 23 | [JEP 482](https://openjdk.org/jeps/482) | Second preview, renamed *Flexible Constructor Bodies* and added the ability to assign fields of the current class before a constructor invocation. |
| Java 24 | [JEP 492](https://openjdk.org/jeps/492) | Third preview. |
| Java 25 | [JEP 513](https://openjdk.org/jeps/513) | Finalized and became a stable part of Java. |
| Java 26–27 | — | Continues to use the stable feature; no preview flag needed. |

Because the feature was finalized in Java 25, source code targeting JDK 25 or later does not need `--enable-preview`. Older examples tied to Java 22–24 previews are only of historical relevance; in current development, rely on the specification and compiler of the deployed JDK.

### Compiling and Running

With JDK 25 or later, code using Flexible Constructor Bodies can be compiled without enabling preview:

```bash
javac --release 25 Demo.java
java Demo
```

If the project uses JDK 27, `--release 25` can be specified to limit the target language and APIs to Java 25, the first release with the stable feature. Do not add `--enable-preview` for this feature.

### Usage Recommendations

- Use assignment before `super(...)` when the superclass may call an overridable method and the subclass method needs a blank field to already hold a value while the superclass constructor is running.
- Assign only fields declared in the current class itself without an initializer; for a blank `final` field, ensure every constructor path assigns it exactly once.
- Use parameters, local variables, and static helpers to validate or prepare values. Do not read fields, call instance methods, or pass `this` in the prologue.
- Do not treat this feature as a reason to call overridable methods in constructors. A safer design is usually to avoid calling overridable methods in superclass constructors; early assignment only addresses cases where specific initialization order control is needed.

### References

- [Flexible Constructor Bodies — Java SE 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [JEP 482: Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482)
- [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492)
- [JEP 447: Statements before super(...) (Preview)](https://openjdk.org/jeps/447)
- [Java Language Specification, Java SE 25 — §6.5.6.1 Simple Expression Names](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.5.6.1)
- [Java Language Specification, Java SE 25 — §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7)
- [Java Language Specification, Java SE 25 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5)
