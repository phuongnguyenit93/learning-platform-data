# Variables, Scope, Initialization, and final Assignment Constraints

In Java 27, a variable is a name associated with a value of a defined type. When declaring a variable, the program determines the variable's type and scope of use; when initializing or assigning, the program provides a value for that variable. The **final** keyword places an additional constraint that a variable may be assigned only once.

Understanding how to declare, scope, initialize, and assign variables helps avoid compilation errors, control object state, and write more readable code. The rules below are the Java language rules currently in effect in JDK 27.

## 1. Declaring and using variables

A local variable declaration typically takes the form:

~~~java
int age = 27;
String language = "Java";
~~~

Where:

- **int** and **String** are the types of the variables.
- **age** and **language** are the variable names.
- The part to the right of the equals sign provides the initial value.

Java is a statically typed language: a variable's type is determined at compile time. A variable declared with type **int** cannot be assigned a **String** object.

~~~java
int count = 10;
count = 12;       // Valid: the new value still has type int
// count = "twelve"; // Compilation error: String is not int
~~~

You can declare a variable first and initialize it later, provided the variable is assigned a value before the program reads it:

~~~java
int result;
result = 42;
System.out.println(result);
~~~

It is important to distinguish three operations:

| Term | Meaning | Example |
|---|---|---|
| Declaration | Introduces the variable name and type | **int score;** |
| Initialization | Assigns the first value to the variable | **int score = 10;** |
| Reassignment | Changes the value of an already initialized variable | **score = 15;** |

### Type inference with var

For local variables, Java supports the **var** keyword so the compiler infers the type from the initializer expression:

~~~java
var message = "Hello, Java";
var total = 27;
~~~

Here, **message** has type **String**, and **total** has type **int**. **var** does not make Java a dynamically typed language; the type is still determined at compile time.

**var** is only used in local variable declaration contexts permitted by the language. For a regular local variable declaration, an initializer expression is required to infer the type. **var** is also used for **enhanced for** loop variables and resource variables in **try-with-resources**, according to the type inference rules of each context. Do not use **var** to declare fields, method parameters, or return types.

Example with an **enhanced for** loop:

~~~java
for (var language : java.util.List.of("Java", "Kotlin")) {
    System.out.println(language);
}
~~~

You can combine **var** with **final**:

~~~java
final var language = "Java";
~~~

The **language** variable is inferred as **String** and cannot be reassigned.

## 2. Variable kinds and scope

Java has the following common variable kinds:

- **Local variable:** declared inside a method body, constructor, block, or a control structure.
- **Parameter:** receives the value passed in when calling a method, constructor, or lambda.
- **Instance field:** belongs to an object; each object has its own field state.
- **Static field:** belongs to the class; instances of the class share a single static field.

Example:

~~~java
class Counter {
    private int value;                 // Instance field
    private static int createdCount;   // Static field

    Counter(int initialValue) {        // initialValue is a parameter
        value = initialValue;
        createdCount++;
    }

    void increment(int amount) {       // amount is a parameter
        int nextValue = value + amount; // Local variable
        value = nextValue;
    }
}
~~~

### Scope of a local variable

Scope is the region of source code in which a variable name can be used directly. For a local variable declared in a block, the scope begins at the declaration and extends to the end of that block.

~~~java
void calculate() {
    int base = 10;

    if (base > 0) {
        int bonus = 5;
        int result = base + bonus;
        System.out.println(result);
    }

    // base is still in scope here.
    // bonus and result are out of scope.
}
~~~

A pair of curly braces creates a new block. A variable declared in an inner block cannot be used after the block ends.

A variable declared in the initialization part of a **for** loop is in scope only within that **for** statement:

~~~java
for (int index = 0; index < 3; index++) {
    System.out.println(index);
}

// index is no longer in scope here.
~~~

A method parameter has scope within the corresponding method or constructor body. A lambda parameter has scope within the lambda body:

~~~java
java.util.function.IntUnaryOperator doubleValue =
        number -> number * 2;
~~~

The **number** parameter can only be used within this lambda expression.

A variable declared in a **catch** block can only be used within the corresponding catch block. Similarly, a resource variable declared in the resource specification of **try-with-resources** is in scope within the resource declaration list and the corresponding **try** body.

### Scope of a field

A field is declared in the class body and can be used in the class's methods or constructors according to Java's access rules.

~~~java
class Account {
    private int balance;

    void deposit(int amount) {
        balance += amount;
    }

    int getBalance() {
        return balance;
    }
}
~~~

The **balance** field is the state of each **Account** object. Each object has its own value. If a field is declared **static**, the field belongs to the class and is shared:

~~~java
class Account {
    private static int accountCount;
}
~~~

Name scope and access control are two different concepts. Scope determines where a name can appear in source code; modifiers such as **private**, **protected**, and **public** determine which code is permitted to access a member under Java's access rules.

### Variable shadowing

A local variable or parameter may have the same name as a field. In that case, an unqualified name inside the method refers to the nearest local variable or parameter. Use **this** to explicitly refer to the current object's field:

~~~java
class Person {
    private String name;

    Person(String name) {
        this.name = name;
    }

    void rename(String name) {
        this.name = name;
    }
}
~~~

In the constructor and method above, **name** is the parameter; **this.name** is the field.

Java does not allow redeclaring a local variable with the same name as a local variable or parameter that is already in an enclosing scope. This rule helps avoid ambiguity between variables of the same name in nested blocks.

## 3. Variable initialization and default values

How initialization works depends on the kind of variable.

### Fields are assigned default values

When an object is created or a class is initialized, fields receive default values according to their type before explicit initializers and constructors complete initialization.

| Field type | Default value |
|---|---|
| **byte**, **short**, **int**, **long** | 0 of the corresponding type |
| **float**, **double** | 0.0 of the corresponding type |
| **char** | NUL character, Unicode code 0 |
| **boolean** | **false** |
| Reference types such as **String**, arrays, or objects | **null** |

Example:

~~~java
class Defaults {
    int number;
    boolean enabled;
    char marker;
    String name;

    void print() {
        System.out.println(number);  // 0
        System.out.println(enabled); // false
        System.out.println((int) marker); // 0
        System.out.println(name);    // null
    }
}
~~~

Array elements are also initialized with the default value corresponding to the element type:

~~~java
int[] values = new int[3];
// All elements initially equal 0.
~~~

### Local variables must be initialized before being read

Local variables do not automatically receive default values. The compiler requires proof that the variable has been assigned on every path that can reach the point where the variable is read.

~~~java
void printValue() {
    int value;
    // System.out.println(value); // Compilation error: value has not been initialized

    value = 100;
    System.out.println(value);   // Valid
}
~~~

This rule is called **definite assignment**. It is a compile-time check that detects reading a local variable that does not yet have a value.

For example, when assigning in conditional branches, every branch that can reach the read statement must provide a value:

~~~java
void printTimeout(boolean useFastMode) {
    int timeout;

    if (useFastMode) {
        timeout = 5;
    } else {
        timeout = 30;
    }

    System.out.println(timeout);
}
~~~

If the **else** branch is omitted, the compiler cannot prove that **timeout** is assigned in all cases before printing, so the program will not compile.

### Explicit field initialization

You can assign a value to a field directly at its declaration:

~~~java
class UserPreferences {
    private String language = "vi";
    private int pageSize = 20;
}
~~~

Or assign it in a constructor:

~~~java
class User {
    private String username;

    User(String username) {
        this.username = username;
    }
}
~~~

Initializing directly at the declaration is suitable for default values shared across all objects. A constructor is suitable when the value depends on data passed in at object creation time.

## 4. Assignment constraints of final

The **final** keyword can be applied to local variables, parameters, and fields. When a variable is declared **final**, that variable can be assigned only once. Once initialized or assigned a value, the variable cannot be reassigned.

### final with local variables

You can initialize it directly at declaration:

~~~java
final int maxAttempts = 3;
// maxAttempts = 5; // Compilation error: cannot reassign a final variable
~~~

You can also declare a **final** variable first and assign it exactly once later:

~~~java
final int port;
port = 8080;

System.out.println(port);
~~~

The compiler applies definite assignment rules to **final** variables. If the variable is read, Java must prove it has been assigned on every path that can reach the read; at the same time, there must not be any path that assigns the variable a second time.

The following example is valid because each branch assigns exactly once:

~~~java
final int retryLimit;

if (isProduction()) {
    retryLimit = 5;
} else {
    retryLimit = 2;
}

System.out.println(retryLimit);
~~~

The following example is invalid because the variable could be assigned a second time:

~~~java
final int retryLimit = 3;
// retryLimit = 5; // Compilation error
~~~

### final with fields

**final** fields are commonly used when a value must be set during object creation and the reference or field value must not change afterward.

~~~java
class ServerConfig {
    private final String host;
    private final int port;

    ServerConfig(String host, int port) {
        this.host = host;
        this.port = port;
    }
}
~~~

The **final** fields above are blank final fields: they are declared without being initialized in place. Every constructor must ensure that final instance fields are assigned before the constructor completes normally. If there are multiple constructors, every initialization path must satisfy this requirement; a constructor can call another constructor using **this(...)** to share initialization logic.

You can initialize a **final** field directly at declaration:

~~~java
class ApplicationInfo {
    private final String name = "Learning Platform";
}
~~~

A **static final** field can be initialized at its declaration or in a static initializer:

~~~java
class NetworkDefaults {
    static final int DEFAULT_PORT = 8080;

    static final String DEFAULT_HOST;

    static {
        DEFAULT_HOST = "localhost";
    }
}
~~~

A blank static final field must be assigned in a static initializer before class initialization completes. The field cannot be reassigned after it has been initialized.

### final with parameters

A parameter declared **final** cannot be reassigned inside the method or constructor:

~~~java
void send(final String message) {
    System.out.println(message);
    // message = "Changed"; // Compilation error
}
~~~

This protects the binding between the parameter name and the input value within the scope of the method body.

### final does not make an object immutable

When a **final** variable holds a reference, **final** prevents reassigning that reference. It does not automatically make the state of the referenced object immutable.

~~~java
import java.util.ArrayList;
import java.util.List;

class Example {
    void run() {
        final List<String> names = new ArrayList<>();

        names.add("An");       // Valid: modifies object state
        names.add("Binh");     // Valid

        // names = new ArrayList<>(); // Error: reassigning a final reference
    }
}
~~~

In the example, the **names** variable always references the same list object, but the contents of the list can still change. To have an immutable object, you need to use data types and API designs that guarantee the object's state cannot be modified; simply adding **final** to a reference variable is not enough.

## 5. Effectively final variables and lambdas

A local variable or parameter is called **effectively final** if it is not declared with the **final** keyword, yet after initialization it is never reassigned. This concept allows lambdas and local classes to use the variable without explicitly writing **final**.

~~~java
int multiplier = 2;

java.util.function.IntUnaryOperator scale =
        value -> value * multiplier;

System.out.println(scale.applyAsInt(5)); // 10
~~~

**multiplier** is effectively final because after being initialized to 2, the program does not reassign this variable.

If a reassignment is added:

~~~java
int multiplier = 2;
multiplier = 3;

java.util.function.IntUnaryOperator scale =
        value -> value * multiplier;
~~~

The code above does not compile because **multiplier** was reassigned and is no longer effectively final. A local variable or parameter used by a lambda must be **final** or **effectively final**.

This rule applies to captured local variables and parameters. A lambda can still access and mutate fields through an appropriate object; the effectively final rule for local variables does not make all fields immutable.

## 6. Constant variables and static final

A common declaration for shared configuration values is:

~~~java
class Limits {
    static final int MAX_CONNECTIONS = 100;
}
~~~

**static** indicates the field belongs to the class; **final** restricts field assignment to a single initialization. By Java naming conventions, constants are usually written in uppercase letters with words separated by underscores.

You should distinguish a **static final** field from a *compile-time constant*. A variable is a constant variable as defined by Java only when it is a **final** variable of primitive type or **String**, initialized with a compile-time constant expression.

Example:

~~~java
static final int MAX_USERS = 500;
static final String DEFAULT_LANGUAGE = "vi";
~~~

Conversely, a **static final** field of a reference type such as **List** is not a compile-time constant merely because it has these two modifiers. It is still a reference initialized once; the referenced object may remain mutable if its type allows it.

## 7. Distinguishing scope, lifetime, and accessibility

These three concepts are related but not synonymous:

| Concept | Question to answer | Example |
|---|---|---|
| Scope | In which region of source code can the variable name be used? | A local variable in an **if** block is only usable inside that block |
| Lifetime | During what period does the variable's value or state exist while the program runs? | An instance field is tied to the lifecycle of the object |
| Accessibility | Which source code is permitted to access the member? | A **private** field is accessed directly within the scope permitted by Java |

Scope is a language rule and is checked at compile time. Lifetime relates to execution and memory management. You should not assume that every local variable necessarily corresponds to a fixed slot on the stack; the compiler and JVM may optimize storage as long as observable program behavior is preserved.

## 8. Common errors and how to handle them

| Symptom | Cause | How to handle |
|---|---|---|
| Reading a local variable before assignment | Local variables do not have default values | Initialize at declaration or ensure every branch assigns before reading |
| Reassigning a **final** variable | The variable was already initialized or assigned earlier | Assign only once; if the value needs to change, remove **final** |
| Unexpected **null** field value | Reference fields default to **null** if not explicitly initialized | Initialize the field or validate data before use |
| Unable to access a variable after a block | The variable is out of its declaration scope | Declare the variable in an enclosing block if needed in a wider scope |
| Mistakenly using a field instead of a parameter | A parameter or local variable shadows the field name | Use **this.fieldName** to reference the field |
| Lambda reports variable must be final or effectively final | The local variable was reassigned after initialization | Create a stable value to capture or redesign the computation |
| Assuming a list cannot change because its reference is final | **final** only prevents reassigning the reference variable | Use an immutable type or API if you need to protect the object's contents |

Some practical guidelines:

- Initialize local variables close to where they are used so readers can easily trace where the value comes from.
- Use the smallest scope appropriate for the variable's purpose to reduce mutable state.
- Use **final** when a variable should receive only one value throughout its scope; this expresses intent clearly and enables compiler checking.
- Use **private final** for fields that must be set upon object creation and do not need reassignment afterward.
- Distinguish final references from immutable objects when designing data.
- When a variable is used by a lambda, keep it effectively final if the value needs to be stably captured.

## 9. Comprehensive example

The following example combines fields, parameters, local variables, block scope, and **final**:

~~~java
class Order {
    private final String orderId;
    private final int itemCount;
    private static final int MAX_ITEMS = 100;

    Order(String orderId, int itemCount) {
        if (itemCount < 0 || itemCount > MAX_ITEMS) {
            throw new IllegalArgumentException("Invalid item count");
        }

        this.orderId = orderId;
        this.itemCount = itemCount;
    }

    int calculateUnits(int multiplier) {
        final int baseUnits = itemCount;
        int totalUnits = baseUnits * multiplier;

        if (totalUnits > MAX_ITEMS) {
            int excess = totalUnits - MAX_ITEMS;
            System.out.println("Excess units: " + excess);
            totalUnits = MAX_ITEMS;
        }

        return totalUnits;
    }

    String getOrderId() {
        return orderId;
    }
}
~~~

In the example:

- **orderId** and **itemCount** are **final** instance fields, initialized in the constructor.
- **MAX_ITEMS** is a **static final** field shared by the class.
- **orderId** and **itemCount** in the constructor are parameters; **this.orderId** and **this.itemCount** refer to the fields.
- **baseUnits** is a **final** local variable, assigned once.
- **totalUnits** is a local variable that can be reassigned when clamping the quantity.
- **excess** is only in scope inside the **if** block and cannot be used after the block ends.

When reading or writing Java code, identify what kind of variable it is, where its name is in scope, when it is initialized, and whether it is allowed to be reassigned. With **final**, check both the initial assignment point and every possible assignment path to ensure the program complies with Java 27 compiler rules.
