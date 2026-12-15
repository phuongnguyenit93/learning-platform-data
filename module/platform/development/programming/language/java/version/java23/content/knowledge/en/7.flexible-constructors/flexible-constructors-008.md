# Constructor Chaining via this and Initialization Order

In Java, a constructor can call another constructor in the same class using **this(...)**. This chaining lets multiple overloads share a single initialization flow, reducing code duplication and keeping object creation rules consistent.

Starting in Java 25, **Flexible Constructor Bodies** were standardized under JEP 513. A constructor can execute certain validation or data preparation statements before a **this(...)** or **super(...)** call. To understand the behavior accurately, one must distinguish the part running before the constructor call (prologue), the part running after the call (epilogue), and when Java runs field initializers and instance initializer blocks.

This article uses Java 23 as a historical milestone, while examples and recommendations use stable syntax from Java 25 onward. Rules are checked against Java Language Specification (JLS) 27, so enabling preview is unnecessary when using a modern JDK.

## 1. Constructor chaining with this(...)

A **this(...)** call instructs Java to invoke another constructor overload of the current class itself. It does not create a new object; all constructors in the chain initialize the single object being created.

Simple example:

    public class User {
        private final String name;
        private final int age;

        public User(String name) {
            this(name, 0);
        }

        public User(String name, int age) {
            this.name = name;
            this.age = age;
        }
    }

When running **new User("An")**, the single-parameter constructor calls the two-parameter constructor. The second constructor performs the state assignments. As a result, field assignment logic resides in only one place.

A constructor can have at most one explicit constructor invocation: **this(...)** or **super(...)**. Both calls cannot appear together in the same constructor. The **this(...)** call must select a valid overload in the same class. If a call chain directly or indirectly loops back to the original constructor, the program fails to compile due to a recursive constructor invocation.

### When to use this(...)?

- Providing default values for a simpler overload.
- Normalizing or parsing input before passing to the primary constructor.
- Centralizing invariant checks and field assignments in one constructor chosen as the common initialization point.
- Keeping overloads short, avoiding copying the same initialization block.

Do not create overly long constructor chains or let each overload initialize the same field under different rules. Choose one constructor responsible for establishing the complete state, while other overloads only prepare parameters and delegate using **this(...)**.

## 2. Flexible Constructor Bodies and current status

Before Java 25, a **this(...)** or **super(...)** call had to be the first statement in a constructor. That meant checking multiple conditions or computing parameters often had to be placed inside argument expressions or moved into helper methods.

Flexible Constructor Bodies allow placing certain statements before a constructor invocation. The statements before the call form the **prologue**; the statements after the call form the **epilogue**.

| Version | JEP | Status |
|---|---|---|
| Java 22 | JEP 447 — Statements before super(...) | First preview |
| Java 23 | JEP 482 — Flexible Constructor Bodies | Second preview |
| Java 24 | JEP 492 — Flexible Constructor Bodies | Third preview |
| Java 25 | JEP 513 — Flexible Constructor Bodies | Standardized, no longer preview |
| Java 26–27 | JEP 513 | Continues as a stable language feature |

Therefore, projects using Java 25 or later can use prologue and epilogue without preview flags. In Java 23, this was still a preview feature of JEP 482; old preview launch commands should not be used as configuration for a modern Java project.

### Current constructor structure

    public class Example {
        public Example(String raw) {
            // Prologue: validate or prepare data
            String normalized = normalize(raw);

            this(normalized, 1);

            // Epilogue: runs after the delegated constructor
            System.out.println("Single-parameter constructor completed");
        }

        public Example(String value, int mode) {
            super();
            // Epilogue of this constructor
            System.out.println(value + ", mode=" + mode);
        }

        private static String normalize(String value) {
            return value == null ? "" : value.strip();
        }
    }

In the example, the single-parameter constructor does work in the prologue before calling **this(...)**. Only after the two-parameter constructor and its related initialization finish do the statements after **this(...)** execute.

The prologue belongs to the **early construction context**. Its purpose is to prepare for creating the object, not to operate on a completed object. Suitable parameters, local variables, expressions, and static methods can be used for validation or computation. You cannot read fields of the instance being created, call instance methods, use **this**, or access instance members via **super** in this context.

Java 25 also allows assigning certain fields of the class being created in the prologue, if the field has no initializer. This exception does not allow reading the just-assigned field immediately in the prologue. Fields that already have an initializer cannot be assigned early in this way, because field initializers run only after the superclass constructor finishes. For constructors delegating via **this(...)**, the most maintainable approach is usually to use the prologue to validate and prepare parameters, and let the target constructor assign state.

A prologue can throw an exception to stop object creation before the delegated constructor or superclass constructor begins running. You cannot use **return** to exit a prologue before the constructor call.

### If neither this(...) nor super(...) is written

If a constructor contains no explicit constructor invocation and the class is not **Object**, Java inserts an implicit **super()** call. The body written by the developer is treated as the epilogue. Thus, the following constructor still calls the superclass's no-arg constructor before running the print statement:

    public class Report {
        public Report() {
            System.out.println("Report constructor body");
        }
    }

This implicit rule works only if the superclass has an accessible no-arg constructor. If no suitable constructor exists, you must call **super(arguments)** explicitly.

## 3. Execution order when chaining with this(...)

A **this(...)** call recursively processes the target constructor before returning to the remainder of the calling constructor. Crucially, instance initializers and field initializers of a class run only in the constructor branch that performs the **super(...)** call (explicit or implicit), and do not re-run for every constructor in the **this(...)** chain.

Object creation can be understood in the following order:

1. Java allocates memory for the object. All instance fields of the class and its superclasses are set to default values such as **0**, **false**, or **null**.
2. The constructor invoked by the **new** expression receives its parameters. If there is a prologue, the prologue runs before the constructor call.
3. If the constructor calls **this(...)**, Java evaluates arguments from left to right and then processes the delegated constructor on the same object. If the target constructor also calls **this(...)**, the process continues deeper. Prologues in this chain execute from the outer constructor to the inner constructor.
4. The chain must eventually reach a constructor that calls **super(...)** or uses an implicit **super()**. Superclass constructors continue being processed by the same rules, up to **Object**.
5. When the superclass constructor completes, Java runs field initializers and instance initializer blocks of the current class in textual order within the class declaration.
6. The epilogue of the constructor calling **super(...)** runs. After that constructor finishes, the constructors that delegated via **this(...)** resume their epilogues in turn, from the innermost constructor back to the outermost constructor.

For a subclass, the subclass's prologue can run before the superclass constructor. However, the subclass's field initializers and instance initializer blocks run only after the superclass constructor returns. This is an important distinction when the superclass calls an overridable method in its constructor.

### Flow diagram of this(...)

    new Item(...)
        |
        v
    Outer constructor's prologue
        |
        v
    this(...) -> Invoked constructor's prologue
        |
        v
    Next this(...) (if any)
        |
        v
    super(...) or implicit super()
        |
        v
    Superclass constructor
        |
        v
    Field initializers and instance initializers of the current class
        |
        v
    Epilogue of the constructor calling super(...)
        |
        v
    Epilogue of the nearest delegating constructor
        |
        v
    ... returning to the outermost constructor's epilogue

A **this(...)** call does not cause the class's initializers to run again. Each class's initializers in the hierarchy execute once during object initialization, after its corresponding superclass constructor completes.

Static field initializers and static initializer blocks belong to class initialization, not to the constructor chain of individual objects. They run when the class is initialized according to JLS rules, and only once per class definition by a class loader.

## 4. Complete example of initialization order

The following example includes a constructor delegating with **this(...)**, a constructor calling **super(...)**, a field initializer, and an instance initializer block:

    class Parent {
        Parent(String code) {
            System.out.println("1. Parent constructor: " + code);
        }
    }

    public class Item extends Parent {
        private String code = mark("2. Field initializer");
        private int level;

        {
            System.out.println("3. Instance initializer block");
        }

        public Item(String rawCode) {
            String normalized = normalize(rawCode);
            if (normalized.isEmpty()) {
                throw new IllegalArgumentException("code is required");
            }

            this(normalized, 1);

            System.out.println("5. Item(String) epilogue");
        }

        public Item(String code, int level) {
            super(code);
            this.code = code;
            this.level = level;
            System.out.println("4. Item(String, int) epilogue");
        }

        private static String normalize(String value) {
            return value == null ? "" : value.strip();
        }

        private static String mark(String message) {
            System.out.println(message);
            return "default";
        }

        public static void main(String[] args) {
            new Item("  A-17  ");
        }
    }

Output:

    1. Parent constructor: A-17
    2. Field initializer
    3. Instance initializer block
    4. Item(String, int) epilogue
    5. Item(String) epilogue

Explanation:

- **Item(String)** runs its prologue first. The static method **normalize** normalizes the parameter, and the check can throw an exception before calling another constructor.
- **this(normalized, 1)** passes the same object to **Item(String, int)**. The target constructor calls **super(code)**.
- The **Parent** constructor finishes first. Then **Item**'s field initializer runs, followed by **Item**'s instance initializer block, in exact declaration order within the class.
- The epilogue of **Item(String, int)** assigns final values to the fields and prints the fourth line.
- When the target constructor returns, the epilogue of **Item(String)** continues and prints the fifth line.

The **code** field has an initializer, so a constructor prologue cannot assign this field early. It receives the value **default** from the field initializer after **Parent** completes, and is then assigned **A-17** in the target constructor's epilogue. The example shows that the field initializer does not run for each overload; it runs once during initialization of the **Item** part of the object.

## 5. Why does this order matter?

### Preventing the superclass from observing fields at default values

Java allows dynamic dispatch in constructors. If a superclass constructor calls an overridable method, the subclass version can run before the subclass's field initializers execute. In that case, the overridden method can see the field's default value.

Flexible Constructor Bodies allow assigning a field without an initializer in the prologue before **super(...)**, so the superclass constructor does not observe that field at its default value. Remember that the prologue cannot read fields or call instance methods. If a field already has an initializer, Java executes the initializer after the superclass constructor completes and does not permit early assignment of that field in the prologue.

For constructors chained via **this(...)**, identify which constructor in the chain actually calls **super(...)** and when the superclass calls overridden methods. Only add a prologue when it solves a specific requirement regarding input validation or early state; do not put logic dependent on the object into the prologue.

### Validating before causing side effects

If a superclass constructor opens files, registers listeners, or allocates resources, checking parameters in the prologue rejects invalid input before those side effects occur. When a constructor uses **this(...)**, validating in the outermost constructor can stop the entire chain before the target constructor is called.

Still, validation should be consistent across overloads. If multiple constructors accept the same input data, consolidate validation rules into a static method or an appropriate target constructor to avoid each overload applying different criteria.

## 6. Common mistakes

| Mistake | Why it is wrong | How to handle |
|---|---|---|
| Calling **this(...)** and then calling **super(...)** in the same constructor | A constructor has at most one explicit constructor call | Let the delegated constructor call **super(...)** |
| A constructor directly or indirectly calling itself | Creates an unending recursive chain; a compilation error | Design a target constructor that does not call back into the chain |
| Reading fields or calling instance methods before **this(...)** | The prologue is an early construction context; the object is not ready for use | Use parameters, local variables, or static methods |
| Assuming initializers run on every overload | Constructors calling **this(...)** only delegate; initializers do not re-run | Put default assignment logic in field initializers or the target constructor |
| Assuming the outer constructor's epilogue runs before the target constructor | **this(...)** must complete before statements after the call execute | Trace flow according to recursive call and return order |
| Using prologue syntax on an older JDK as if it were stable | Before Java 25, this feature was preview or unavailable | Upgrade JDK to 25+ and configure source/release accordingly |

Another design mistake is calling overridable methods from a superclass constructor. Even when initializer order is understood, letting a constructor invoke polymorphic logic can expose a subclass while incomplete. Avoid calling overridable methods in constructors, or call only methods explicitly designed to be safe during initialization.

## 7. Organizing maintainable constructors

- Choose one constructor as the primary initialization point: this constructor calls **super(...)** and establishes complete state.
- Other overloads use **this(...)** to supply default values, convert inputs, or delegate.
- Use the prologue to validate parameters and prepare values to pass; keep it independent of instance state.
- Assign fields in the prologue only when needed to ensure the superclass constructor sees an early value, and the field has no initializer.
- Place processing needing access to **this** after the **this(...)** or **super(...)** call, i.e., in the epilogue.
- Keep constructor chains short, with a clear single direction and no circular calls.
- Check the order of field initializers and instance initializer blocks by reading top-to-bottom within the class body.

When an overload differs from the primary constructor only in default values, you can still place the **this(...)** call on the first line. Flexible Constructor Bodies add the ability to prepare data when needed; they do not require every constructor to have a prologue.

## 8. Compatibility scope

| Environment | Recommendation |
|---|---|
| Java 25 and later | Use Flexible Constructor Bodies as a stable feature, without enabling preview |
| Java 23 | JEP 482 was only in second preview; use only when intentionally maintaining an old preview project |
| Java 22 | JEP 447 was the initial preview; do not use as a foundation for new code today |
| Java 21 and earlier | **this(...)** or **super(...)** calls must be at the start of the constructor per that version's rules |

If a library must support multiple JDK levels, choose the lowest source compatibility level as the compilation baseline. You cannot put a Java 25 syntax prologue in source code and expect a Java 21 compiler to accept it. You can keep legacy-compatible constructors with **this(...)** as the first statement and move validation into argument expressions or static methods.

## 9. References

1. [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — version standardized in Java 25.
2. [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — preview status in Java 24.
3. [JEP 482: Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) — preview status in Java 23.
4. [JEP 447: Statements before super(...) (Preview)](https://openjdk.org/jeps/447) — first preview in Java 22.
5. [Oracle Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — prologue, epilogue, and early construction context.
6. [Java Language Specification 27 — §8.8.7 Constructor Body and §8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html) — constructor syntax, **this(...)**, **super(...)** invocations, and cycle restrictions.
7. [Java Language Specification 27 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html) — order of prologue, constructor invocation, initializers, and epilogue.
8. [Oracle Java SE 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — confirms JEP 513 is a stable feature starting in Java 25.
