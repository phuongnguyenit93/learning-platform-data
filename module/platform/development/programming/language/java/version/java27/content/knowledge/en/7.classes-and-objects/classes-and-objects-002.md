# Fields, Instance Methods, and Static Members

## 1. Members of a Java class

A Java class describes the data and behavior of objects of that type. Declarations placed directly inside a class body can be fields, constructors, methods, nested classes, or other type members. In this article, the focus is on fields and methods, along with the difference between members tied to individual objects and members tied to the class.

Two key categories:

- **Instance members** belong to a specific object. Each object has its own instance state; an instance method is called on an object and can access that state.
- **Static members** belong to the class. Static fields are shared by objects of the class; static methods are called via the class name and have no current object.

~~~mermaid
flowchart TD
    A[Class BankAccount] --> B[Static state]
    A --> C[Instance state]
    B --> D[NEXT_ID, accountCount]
    C --> E[Object A: id, balance]
    C --> F[Object B: id, balance]
    D --> E
    D --> F
~~~

For example, two bank accounts have separate balances yet share a counter of how many accounts have been created. The balance is instance state; the shared counter is static state.

## 2. Fields and local variables

A **field** is a variable declared inside a class or record body, outside method bodies, constructors, and local blocks. Fields represent the state of an object or shared state of a class.

~~~java
public class Product {
    private String name;                 // Instance field
    private java.math.BigDecimal price;  // Instance field

    private static int productCount;     // Static field

    public void printName() {
        String prefix = "Product: ";      // Local variable
        System.out.println(prefix + name);
    }
}
~~~

In the example:

- **name** and **price** are instance fields; each Product object holds its own values.
- **productCount** is a static field; all Product objects within the same loaded class definition share this single variable.
- **prefix** is a local variable for a method invocation; it is not a field and does not become part of the object's state.

Fields are assigned default values when the memory for the object or class is initialized. For instance, integer fields default to **0**, boolean fields default to **false**, and reference fields default to **null**. Local variables have no usable default value; the compiler requires a local variable to be definitely assigned before it is read.

~~~java
public class Defaults {
    int count;             // 0
    boolean enabled;       // false
    String label;          // null

    void run() {
        int attempts;
        // System.out.println(attempts); // Compile error: not yet assigned
        attempts = 1;
        System.out.println(attempts);
    }
}
~~~

Do not rely on default values to represent business state when doing so causes ambiguity. Initialize fields according to the class invariants—such as an opening balance, order status, or an empty collection.

## 3. Instance fields: per-object state

Instance fields store data that varies per object. When two objects are created from the same class, each object has its own copy of the fields:

~~~java
public class UserProfile {
    private String displayName;
    private int loginCount;

    public UserProfile(String displayName) {
        this.displayName = displayName;
    }

    public void recordLogin() {
        loginCount++;
    }

    public String displayName() {
        return displayName;
    }

    public int loginCount() {
        return loginCount;
    }
}
~~~

~~~java
UserProfile alice = new UserProfile("Alice");
UserProfile bob = new UserProfile("Bob");

alice.recordLogin();
alice.recordLogin();
bob.recordLogin();

System.out.println(alice.loginCount()); // 2
System.out.println(bob.loginCount());   // 1
~~~

Updating Alice's **loginCount** does not alter Bob's state. Each object has its own identity, and instance fields form part of the state of that identity.

A field can be a primitive type or a reference type. If a field has a reference type, the object holds the reference value to another object; it does not automatically copy the referenced object. Consequently, multiple objects can reference the same collection or mutable object. When designing a class, explicitly decide what data is shared and who has permission to mutate it.

## 4. Static fields: class-level shared state

Declaring a field with the **static** keyword creates a class-level member. A static variable is associated with the loaded class definition rather than being created separately for each object. It is commonly used for shared data such as constants, immutable registries, counters, or carefully controlled shared configuration.

~~~java
public class Session {
    private static long createdCount;
    private final long id;

    public Session(long id) {
        this.id = id;
        createdCount++;
    }

    public long id() {
        return id;
    }

    public static long createdCount() {
        return createdCount;
    }
}
~~~

~~~java
Session first = new Session(101);
Session second = new Session(102);

System.out.println(first.id());             // 101
System.out.println(second.id());            // 102
System.out.println(Session.createdCount()); // 2
~~~

**id** is an instance field because each session has its own identifier. **createdCount** is a static field because the Session class maintains a shared counter.

Static members should be accessed via the class name, such as **Session.createdCount()**. This call style clearly indicates that the member belongs to the class. Java allows certain static accesses through a reference expression, but that style easily misleads readers into thinking the member belongs to an object.

Static fields are initialized during class initialization. Each class defined by a class loader has its own static state; if the same class name is loaded by two different class loaders, they are two distinct class definitions and do not share static fields with each other.

## 5. Constants and static final

The **final** keyword prevents reassigning a variable after it has been initialized. The **static final** combination is commonly used to declare class-level constants:

~~~java
public final class Limits {
    public static final int MAX_RETRIES = 3;
    public static final java.time.Duration REQUEST_TIMEOUT =
        java.time.Duration.ofSeconds(5);

    private Limits() {
    }
}
~~~

Public constant names typically use uppercase letters and underscores. They can be accessed as **Limits.MAX_RETRIES**. Values declared final should have stable meaning and not depend on the state of individual objects.

Understand that **final** on a reference field only prevents changing the reference after initialization; it does not automatically make the referenced object immutable. Example:

~~~java
private static final java.util.List<String> ROLES =
    new java.util.ArrayList<>();

void addRole(String role) {
    ROLES.add(role); // Still able to mutate the list contents
}
~~~

If an unmodifiable list is needed, an immutable collection factory can be used:

~~~java
private static final java.util.List<String> ROLES =
    java.util.List.of("ADMIN", "EDITOR", "VIEWER");
~~~

For compile-time constants, Java may inline the value into the compiled bytecode of call sites. If a library changes the value of a public primitive or String constant, dependent applications may need to recompile to pick up the new value. Configuration values that may change per run or need dynamic loading should not be modeled as compile-time constants.

## 6. Instance methods

Instance methods are declared without **static**. They are called on an object and can read or modify that object's instance fields. Inside an instance method, **this** refers to the current object.

~~~java
public class Counter {
    private int value;

    public Counter(int initialValue) {
        this.value = initialValue;
    }

    public void increment() {
        this.value++;
    }

    public void add(int amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        this.value += amount;
    }

    public int value() {
        return this.value;
    }
}
~~~

~~~java
Counter first = new Counter(10);
Counter second = new Counter(100);

first.increment();
second.add(5);

System.out.println(first.value());  // 11
System.out.println(second.value()); // 105
~~~

The call **first.increment()** executes against first's state; **second.add(5)** executes against second's state. The same method code is used for multiple objects, but each call has its corresponding receiver and instance state.

**this** is commonly used to distinguish fields from parameters of the same name, as in **this.value = value**, or to pass the current object to another method. **this** cannot be used in a static context because there is no current object there.

## 7. Static methods

Static methods belong to the class and are invoked using the class name. They have no implicit instance receiver and cannot directly access instance fields or call instance methods without a reference to an object.

~~~java
public final class Temperature {
    private Temperature() {
    }

    public static double celsiusToFahrenheit(double celsius) {
        return celsius * 9.0 / 5.0 + 32.0;
    }

    public static boolean isAbsoluteZero(double celsius) {
        return Double.compare(celsius, -273.15) == 0;
    }
}
~~~

~~~java
double fahrenheit = Temperature.celsiusToFahrenheit(25.0);
System.out.println(fahrenheit); // 77.0
~~~

Static methods are suitable for operations that do not need instance state, such as conversions, validation functions, factory methods, or utilities with explicit inputs and outputs. They can access static fields and invoke other static methods of the class.

If instance state is needed, accept the object as a parameter or invoke instance methods through a reference:

~~~java
public class Invoice {
    private final java.math.BigDecimal total;

    public Invoice(java.math.BigDecimal total) {
        this.total = total;
    }

    public java.math.BigDecimal total() {
        return total;
    }

    public static java.math.BigDecimal totalOf(Invoice invoice) {
        return invoice.total();
    }
}
~~~

Do not turn every method into a static method just because it can be written that way. When behavior belongs to an object and needs to protect the object's state invariants, instance methods usually model it better.

## 8. Distinguishing instance and static access

Basic access rules:

| Call site | Instance field/method | Static field/method |
|---|---|---|
| Instance method | Direct access via the current object | Direct access via the class |
| Static method | Requires an explicit object reference | Direct access |
| Outside the class | Via an object and appropriate access permission | Preferably via the class name and appropriate access permission |
| Constructor | Can initialize object state | Can read or update class state |

Illustrative example:

~~~java
public class Example {
    private int instanceValue = 10;
    private static int sharedValue = 20;

    public void instanceMethod() {
        System.out.println(instanceValue); // Valid
        System.out.println(sharedValue);   // Valid
        staticMethod();                    // Valid
    }

    public static void staticMethod() {
        System.out.println(sharedValue);   // Valid
        // System.out.println(instanceValue); // Compile error
        // instanceMethod();                 // Compile error
        // System.out.println(this);         // Compile error
    }

    public static void main(String[] args) {
        Example example = new Example();
        System.out.println(example.instanceValue);
        example.instanceMethod();
        Example.staticMethod();
    }
}
~~~

A static method can create objects or receive objects via parameters; what is restricted is implicit instance access. From outside, access is still governed by **public**, **protected**, package access, and **private**. The static keyword does not replace encapsulation.

## 9. Field initialization and initialization order

Fields can be initialized directly at their declaration site. Static field initializers and static initializer blocks run during class initialization; instance field initializers and instance initializer blocks run during object creation.

~~~java
public class InitializationOrder {
    private static int nextCode = 100;
    private static final String CLASS_MARKER = initializeClassMarker();

    private final int code = nextCode++;
    private final String instanceMarker = initializeInstanceMarker();

    static {
        System.out.println("Static initializer");
    }

    {
        System.out.println("Instance initializer");
    }

    public InitializationOrder() {
        System.out.println("Constructor: " + code);
    }

    private static String initializeClassMarker() {
        System.out.println("Static field initializer");
        return "CLASS";
    }

    private String initializeInstanceMarker() {
        System.out.println("Instance field initializer");
        return "INSTANCE";
    }
}
~~~

Within a class, field initializers and initializer blocks of the same kind execute in textual order. Class initialization executes static initialization in declaration order; superclasses are initialized before subclasses. Class initialization occurs only when the JVM performs a triggering action according to Java rules, such as creating an instance, calling a static method declared in the class, or accessing a static field that is not a compile-time constant.

During object creation, instance fields first receive default values. The constructor chain invokes the superclass constructor; after superclass initialization completes, the current class's initializers and corresponding constructor body execute according to language rules. When a constructor delegates to another constructor in the same class via **this(...)**, the constructor chain initializes the instance only once.

Keep initializers simple and predictable. Avoid calling overridable methods from a constructor because the subclass method could be dispatched before subclass fields have finished initializing.

## 10. Static method hiding and instance method overriding

These two concepts are not the same:

- **Overriding:** a subclass instance method replaces inherited behavior from the superclass; the call is dynamically resolved according to the actual runtime type of the object.
- **Hiding:** a static method with the same signature in a subclass hides the static method of the same name in the superclass; selection is based on the type used for the reference, not the runtime type of the object.

~~~java
class Parent {
    static String category() {
        return "Parent";
    }

    String description() {
        return "Parent instance";
    }
}

class Child extends Parent {
    static String category() {
        return "Child";
    }

    @Override
    String description() {
        return "Child instance";
    }
}
~~~

~~~java
Parent value = new Child();

System.out.println(value.category());    // Parent: static method chosen by reference type
System.out.println(value.description()); // Child: instance method dispatched by object
System.out.println(Child.category());    // Child
~~~

Although Java allows invoking a static method through a reference expression like **value.category()**, doing so easily confuses readers. Always call using the class name: **Parent.category()** or **Child.category()**. Static methods cannot be overridden polymorphically; the **@Override** annotation is invalid on a static method.

## 11. Safe field and method design

Fields should generally have **private** access so the class controls how state is read and modified. Expose public methods based on business needs rather than exposing fields directly. This allows validating data, maintaining invariants, and changing internal storage without breaking external contracts.

~~~java
public class BankAccount {
    private final String accountNumber;
    private java.math.BigDecimal balance;

    public BankAccount(
            String accountNumber,
            java.math.BigDecimal openingBalance) {
        this.accountNumber = java.util.Objects.requireNonNull(accountNumber);
        this.balance = java.util.Objects.requireNonNull(openingBalance);

        if (openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Opening balance cannot be negative");
        }
    }

    public String accountNumber() {
        return accountNumber;
    }

    public java.math.BigDecimal balance() {
        return balance;
    }

    public void deposit(java.math.BigDecimal amount) {
        java.util.Objects.requireNonNull(amount);
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        balance = balance.add(amount);
    }
}
~~~

Here, **accountNumber** does not change after initialization; **balance** is updated only via the validated **deposit** method. Users of the class cannot directly assign a negative balance.

If a mutable object is returned from a getter, encapsulation can still be broken because the caller can modify the internal object. Consider returning an immutable type, a *defensive copy*, or an unmodifiable view depending on the data contract.

## 12. Static state, lifecycle, and multithreading safety

Mutable static fields are shared across multiple objects and multiple threads. The **static** keyword does not automatically provide synchronization, visibility, or atomicity. If multiple threads read/write a static variable without proper coordination, the program may suffer race conditions or inconsistent data.

~~~java
public class RequestMetrics {
    private static long requestCount;

    public static void recordRequest() {
        requestCount++; // Not safe when called concurrently by multiple threads
    }

    public static long requestCount() {
        return requestCount;
    }
}
~~~

The increment **requestCount++** is a read-add-write operation; it is not atomic. If a concurrent counter is needed, **AtomicLong** can be used:

~~~java
public final class RequestMetrics {
    private static final java.util.concurrent.atomic.AtomicLong REQUEST_COUNT =
        new java.util.concurrent.atomic.AtomicLong();

    private RequestMetrics() {
    }

    public static long recordRequest() {
        return REQUEST_COUNT.incrementAndGet();
    }

    public static long requestCount() {
        return REQUEST_COUNT.get();
    }
}
~~~

For complex state involving multiple fields that must be updated consistently, choose an appropriate synchronization mechanism such as **synchronized**, locks, or suitable immutable/atomic designs. **volatile** provides visibility and access ordering under the memory model, but does not make compound updates like **count++** atomic.

Mutable static state also lives for the lifetime of the class in its class loader. It can make tests depend on execution order, retain data across requests, or impede class loader unloading in plugin environments. Prefer explicitly passed dependencies and state with a clear lifecycle; use mutable static state only when there is an architectural reason and access is controlled.

## 13. Instance fields in records and record limitations

Records are suited for modeling data with well-defined components. Record components generate corresponding instance fields, which are **final**, along with accessors and automatically generated methods. A record can declare static fields and static methods like an ordinary class.

~~~java
public record Point(int x, int y) {
    public static final Point ORIGIN = new Point(0, 0);

    public static Point origin() {
        return ORIGIN;
    }

    public int manhattanDistance() {
        return Math.abs(x) + Math.abs(y);
    }
}
~~~

Components **x** and **y** represent the instance state of each Point. **ORIGIN** is a shared static field. The **manhattanDistance()** method is an instance method because it computes using the object's components; **origin()** is a static method because it does not need a current Point.

Records do not allow declaring arbitrary additional instance fields outside the record components. If a model requires additional mutable instance state, consider using a regular class. A record's final fields also do not deeply make referenced objects immutable; if a component is a mutable collection, input data must be protected according to the record's contract.

## 14. Choosing between instance and static

| Design question | Usually suitable choice |
|---|---|
| Does the value differ between objects? | Instance field |
| Is the data a constant or shared policy? | Static final |
| Does the behavior need to read/update the current object's state? | Instance method |
| Does the computation depend only on input parameters and need no current object? | Static method |
| Mutable shared state? | Static field only with clear lifecycle management and synchronization |
| Must data be protected from external mutation? | Private fields, accessors, and invariant checks |

Some common design mistakes:

| Symptom | Cause | Resolution |
|---|---|---|
| Every object unexpectedly has the same value | Using static for data that should be per-object | Change to an instance field |
| Static method cannot access a field | The field is an instance member and there is no current object | Pass the object in or use an instance method |
| Modifying one object changes another | Objects share the same mutable reference | Create a copy or use immutable data |
| Counter is inaccurate under multiple threads | Non-atomic static field updates | Use atomics or a synchronization mechanism |
| Static final value still changes | final only locks reference reassignment | Use an immutable object or unmodifiable copy |
| Calling a static method gives confusing results | Calling static via a reference whose type differs from runtime type | Call via the class name |
| Constructor calls subclass behavior too early | Calling an overridable method inside a constructor | Avoid calling overridable methods during initialization |

## 15. Checklist when designing fields and methods

- [ ] Determine whether data belongs to individual objects or is shared at the class level.
- [ ] Use instance fields for per-object state and static fields for genuinely shared data.
- [ ] Initialize fields according to class invariants rather than relying on default values.
- [ ] Keep fields private and expose behavior through appropriate methods.
- [ ] Use **this** to clearly denote the current object inside instance methods.
- [ ] Use static methods for behavior that does not require instance state.
- [ ] Invoke static members by class name to reflect proper ownership scope.
- [ ] Distinguish static method hiding from instance method overriding.
- [ ] Use static final for constants and ensure referenced objects are immutable when needed.
- [ ] Control concurrency when mutable static state is shared across threads.
- [ ] Define the lifecycle and ability to reset static state in testing.
- [ ] Understand record instance field limitations when modeling data.

Good field and method design starts with identifying who owns state and how long that state lives. Instance members describe each object; static members describe data or behavior belonging to the class. When ownership scope, mutability, and synchronization mechanisms are made explicit, Java classes are easier to use, easier to test, and safer as applications grow.
