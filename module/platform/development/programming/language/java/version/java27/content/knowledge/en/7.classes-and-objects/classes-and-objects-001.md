# Class Declaration, Object Creation, and Member Access

In Java 27, a **class** is the construct used to define a reference type. A class describes the data an object holds and the operations the object provides. An **object** is an instance created from a class while the program is running.

To work with classes and objects, you need to understand three main operations:

1. Declaring a class along with members such as fields, constructors, and methods.
2. Creating an object from a concrete class using an object creation expression, typically with the **new** keyword.
3. Accessing fields or calling methods through an object reference while obeying member access rules.

This article focuses on the class and object syntax and behavior applicable in Java 27, including how to distinguish between instance members and static members.

## 1. Classes and objects

A class can be viewed as a general description for a group of objects of the same type. For example, a **Book** class can describe information about a book such as its title, author, and operations to display that information.

Each **Book** object created is a separate instance. Instances may have different field values, yet they follow the same structure and methods defined by the class.

~~~java
class Book {
    String title;
    String author;

    void printDetails() {
        System.out.println(title + " - " + author);
    }
}
~~~

The **Book** class declares two fields, **title** and **author**, and one method, **printDetails()**. When creating two objects from this class, each object has its own instance state.

~~~java
Book firstBook = new Book();
Book secondBook = new Book();

firstBook.title = "Effective Java";
firstBook.author = "Joshua Bloch";

secondBook.title = "Java Concurrency in Practice";
secondBook.author = "Brian Goetz";

firstBook.printDetails();
secondBook.printDetails();
~~~

Two objects can call the same method, and the method operates on the fields of the specific instance receiving the call.

In real-world application code, you should control field access and protect object state by declaring fields **private**, then providing appropriate constructors and methods. The initial example above is only meant to illustrate the relationship between a class and its instances.

## 2. Class declaration structure

The basic syntax of a class:

~~~java
[access-modifier] class ClassName {
    // Fields
    // Constructors
    // Methods
    // Nested types
}
~~~

Where:

- **access-modifier** determines the access scope of the class if it is declared at the top level or inside another type.
- **class** is the keyword for declaring a class.
- **ClassName** is the class name, usually a noun written in PascalCase.
- The class body lies between the pair of curly braces and contains the members.

Example:

~~~java
public class Product {
    private String name;
    private double price;

    public Product(String name, double price) {
        this.name = name;
        this.price = price;
    }

    public String getName() {
        return name;
    }

    public double getPrice() {
        return price;
    }
}
~~~

### Top-level classes and file names

A top-level class is declared directly within a compilation unit, not inside another class. A top-level class can be declared **public** or without an access modifier (package-private).

According to standard Java source organization rules, if a compilation unit declares a **public** top-level class, the corresponding source file name must match that class name and have the **.java** extension. For example, **public class Product** is placed in the file **Product.java**.

A source file may declare multiple non-public top-level types, but each type must still have a distinct name within the package. Placing each public class in its own file keeps the source code structure clear and easy to maintain.

### Class members

Common members include:

| Member | Role | Example |
|---|---|---|
| Field | Stores state or data of a class/object | **private String name;** |
| Constructor | Sets initial state when creating an instance | **Product(String name) { ... }** |
| Instance method | Performs an operation on an instance | **getName()** |
| Static field | Stores shared data at the class level | **static int productCount;** |
| Static method | Performs an operation at the class level | **static int getProductCount()** |
| Nested type | Declares a type scoped within another type | **static class Builder { ... }** |

A class can have multiple fields, constructors, and methods. Members are accessed according to name scope, access modifiers, and calling context.

## 3. Fields: object and class data

Fields are declared inside the class body, outside method and constructor bodies. Instance fields belong to each individual object; each instance has its own storage copy. **static** fields belong to the class and are shared.

~~~java
class User {
    private String username;              // Instance field
    private static int registeredUsers;   // Static field
}
~~~

If two **User** objects are created, each object has its own **username** field. Conversely, **registeredUsers** is a single static field associated with the **User** class.

### Default values of fields

Fields are assigned default values based on their type when the object or class is initialized:

| Field type | Default value |
|---|---|
| **byte**, **short**, **int**, **long** | Corresponding 0 |
| **float**, **double** | Corresponding 0.0 |
| **char** | NUL character (code 0) |
| **boolean** | **false** |
| Reference types | **null** |

Example:

~~~java
class Defaults {
    int count;
    boolean active;
    String label;

    void print() {
        System.out.println(count);  // 0
        System.out.println(active); // false
        System.out.println(label);  // null
    }
}
~~~

This rule applies to fields and array elements. Local variables in a method do not automatically receive a default value; they must be assigned before being read according to definite assignment rules.

### Encapsulating state with private

Fields are typically declared **private** so external code cannot arbitrarily modify the object's state:

~~~java
class BankAccount {
    private final String accountNumber;
    private long balanceInCents;

    BankAccount(String accountNumber, long openingBalanceInCents) {
        this.accountNumber = accountNumber;
        this.balanceInCents = openingBalanceInCents;
    }

    public long getBalanceInCents() {
        return balanceInCents;
    }

    public void deposit(long amountInCents) {
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        balanceInCents += amountInCents;
    }
}
~~~

External code can call **deposit()** to change the balance through the rules provided by the class. External code cannot directly access **balanceInCents** because the field is **private**.

Encapsulation helps a class control how state is read and modified. A public method can validate input data, enforce object invariants, and perform necessary operations.

## 4. Constructors: initializing objects

A constructor is a special member invoked when creating an instance. A constructor has the exact same name as the class and declares no return type, not even **void**.

~~~java
class Customer {
    private String name;

    public Customer(String name) {
        this.name = name;
    }
}
~~~

When executing **new Customer("Lan")**, Java creates the instance and calls the corresponding constructor. The constructor establishes the initial state for the object.

### No-argument constructor

A class can declare a constructor with no parameters:

~~~java
class Session {
    private boolean active;

    public Session() {
        active = true;
    }
}
~~~

When creating an object:

~~~java
Session session = new Session();
~~~

### Parameterized constructor

A constructor can accept data to set up state:

~~~java
class Rectangle {
    private final double width;
    private final double height;

    public Rectangle(double width, double height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }

        this.width = width;
        this.height = height;
    }

    public double area() {
        return width * height;
    }
}
~~~

Usage:

~~~java
Rectangle rectangle = new Rectangle(4.0, 5.0);
System.out.println(rectangle.area()); // 20.0
~~~

Validating parameters in the constructor prevents an object from being created with an invalid state.

### Default constructor and explicitly declared constructors

If a class declares no constructors at all, the compiler provides a parameterless **default constructor**. This default constructor performs initialization according to Java rules and invokes the appropriate superclass constructor.

~~~java
class EmptyService {
    // No constructor declared.
    // The compiler provides a default constructor.
}
~~~

You can create an instance with:

~~~java
EmptyService service = new EmptyService();
~~~

If a class has already declared at least one constructor, the compiler does not automatically generate a default constructor. Example:

~~~java
class Customer {
    private final String name;

    Customer(String name) {
        this.name = name;
    }
}
~~~

Calling **new Customer()** is invalid because the class only has a constructor taking one parameter. If you need to create objects without arguments, declare that constructor explicitly.

You should distinguish a compiler-generated **default constructor** from a developer-written no-argument constructor. Both take no parameters, but their origin and bodies differ.

### Constructor overloading

A class can declare multiple constructors with different parameter lists (constructor overloading):

~~~java
class UserProfile {
    private final String username;
    private final String displayName;

    UserProfile(String username) {
        this(username, username);
    }

    UserProfile(String username, String displayName) {
        this.username = username;
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

The constructor **UserProfile(String username)** invokes another constructor in the same class using **this(...)**. This approach consolidates initialization logic in one place and avoids code duplication.

## 5. this: reference to the current object

Inside an instance method or constructor, **this** refers to the current object. It is commonly used to distinguish fields from parameters or local variables with the same name.

~~~java
class Employee {
    private final String name;

    Employee(String name) {
        this.name = name;
    }

    public String getName() {
        return this.name;
    }
}
~~~

In the constructor, **name** on the right-hand side is the parameter, while **this.name** on the left-hand side is the instance field.

**this** can also be used to invoke another method on the same object:

~~~java
class Printer {
    public void printLine(String message) {
        System.out.println(message);
    }

    public void printWelcome() {
        this.printLine("Welcome");
    }
}
~~~

Use **this(...)** inside a constructor to call another constructor of the same class:

~~~java
class Point {
    private final int x;
    private final int y;

    Point() {
        this(0, 0);
    }

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}
~~~

A constructor can delegate directly to at most one other constructor in the same class using **this(...)**. Do not create recursive constructor invocation chains, because initialization must terminate.

You cannot use **this** in a static context because static methods or initializers are not associated with a specific instance.

## 6. Creating objects with new

A typical object creation expression has the form:

~~~java
ClassName variableName = new ClassName(arguments);
~~~

Example:

~~~java
Customer customer = new Customer("Lan");
~~~

Components:

- **Customer** on the left is the reference type of the variable.
- **customer** is the reference variable name.
- **new** requests creating a new instance.
- **Customer("Lan")** selects the matching constructor and passes the argument.

Upon successful creation, the **new** expression yields a reference to the newly created object. The variable **customer** stores that reference so code can access the instance.

### Each new creates a new instance

~~~java
Customer first = new Customer("Lan");
Customer second = new Customer("Lan");
~~~

Two **new** expressions create two independent instances, even if the passed arguments are identical. The **==** comparison between two reference variables checks whether they point to the same object; it does not compare field contents.

### Multiple reference variables can point to the same object

~~~java
Customer first = new Customer("Lan");
Customer alias = first;

System.out.println(first == alias); // true
~~~

The assignment **alias = first** copies the reference value. It does not create a new instance and does not copy the object's entire state.

If an object has mutable state, changes made through one reference will be visible when accessing the same object through the other reference. This is why it is important to clearly understand the difference between a reference variable and the referenced object.

### Null references

A reference variable can hold the value **null**, meaning it currently refers to no object:

~~~java
Customer customer = null;
~~~

You cannot invoke an instance method or access an instance field through a **null** reference. That operation throws a **NullPointerException** at runtime:

~~~java
Customer customer = null;
// customer.getName(); // Throws NullPointerException at runtime
~~~

If a reference may be **null**, check before accessing it or design the API to prevent unintended null values. You can use **Objects.requireNonNull()** at appropriate boundaries to validate required inputs:

~~~java
import java.util.Objects;

class GreetingService {
    public void greet(String name) {
        Objects.requireNonNull(name, "name");
        System.out.println("Hello, " + name);
    }
}
~~~

## 7. Accessing fields and calling methods

Once you have a reference to an object, use the dot operator (**.**) to access permitted members:

~~~java
reference.fieldName
reference.methodName(arguments)
~~~

Example:

~~~java
class Lamp {
    private boolean on;

    public void turnOn() {
        on = true;
    }

    public boolean isOn() {
        return on;
    }
}

Lamp deskLamp = new Lamp();

deskLamp.turnOn();
System.out.println(deskLamp.isOn()); // true
~~~

In the example, **deskLamp.turnOn()** calls an instance method on the object referenced by **deskLamp**. Because field **on** is private, code outside the class cannot write **deskLamp.on**; state is accessed through public methods.

### Accessing instance members

Instance fields and instance methods require a concrete object to determine which state or behavior is being operated on:

~~~java
Lamp firstLamp = new Lamp();
Lamp secondLamp = new Lamp();

firstLamp.turnOn();

System.out.println(firstLamp.isOn());  // true
System.out.println(secondLamp.isOn()); // false
~~~

The two objects have independent state. Calling **turnOn()** on **firstLamp** does not affect **secondLamp**.

### Accessing static members

**static** members belong to the class. They should be accessed using the class name rather than through an instance:

~~~java
class IdGenerator {
    private static int nextId = 1;

    public static int next() {
        return nextId++;
    }
}

int firstId = IdGenerator.next();
int secondId = IdGenerator.next();
~~~

**nextId** is shared across calls to the static method of class **IdGenerator**. No **IdGenerator** object needs to be created to call **next()**.

A static method cannot directly access instance fields or call instance methods without a reference to a concrete object. It can accept a reference as a parameter and then operate on that object.

~~~java
class User {
    private String name;

    User(String name) {
        this.name = name;
    }

    public static void printName(User user) {
        System.out.println(user.name);
    }
}
~~~

In **printName()**, the code accesses the field through the **user** reference. If **user** is null, the access will throw a NullPointerException.

## 8. Access modifiers for classes and members

Access modifiers determine which code is permitted to use a class or member. The four common access levels are:

| Modifier | Access scope |
|---|---|
| **public** | Accessible from code permitted to see the type/member according to package and module rules |
| **protected** | Accessible within the same package and in subclasses according to protected rules |
| No modifier (package-private) | Accessible only from types in the same package |
| **private** | Accessible only within the body of the class or declaring type according to Java's private rules |

Example:

~~~java
package com.example.catalog;

public class Product {
    public String publicCode;
    protected String category;
    String internalLabel;
    private double cost;
}
~~~

Another class in the same package can access package-private and protected members according to Java rules. A class outside the package cannot access **internalLabel** simply by creating a **Product** object. **private** members cannot be accessed directly from external classes.

For top-level classes, only **public** or package-private can be used. Nested classes inside another type can use the access modifiers appropriate for their declaration site.

### Designing appropriate access control

A common design practice is:

- Declare a class **public** when it is a type used by other packages.
- Keep fields **private** to protect state.
- Only make methods or constructors **public** when they are part of the API to be exposed.
- Use package-private for implementation details that only need to be shared among classes in the same package.
- Use **protected** when the design genuinely needs extension points for subclasses or code in the same package.

Do not make every field public just for convenience of external code. A class's API should provide meaningful actions and validate data properly.

## 9. Comprehensive example: declaring a class, creating and using objects

The following example combines private fields, a constructor, instance methods, a static field, a static method, object creation, and member access.

File **Book.java**:

~~~java
import java.util.Objects;

public class Book {
    private final String title;
    private final String author;
    private static int createdCount;

    public Book(String title, String author) {
        this.title = Objects.requireNonNull(title, "title");
        this.author = Objects.requireNonNull(author, "author");
        createdCount++;
    }

    public String getTitle() {
        return title;
    }

    public String getAuthor() {
        return author;
    }

    public void printDetails() {
        System.out.println(title + " - " + author);
    }

    public static int getCreatedCount() {
        return createdCount;
    }
}
~~~

File **BookDemo.java**:

~~~java
public class BookDemo {
    public static void main(String[] args) {
        Book first = new Book("Effective Java", "Joshua Bloch");
        Book second = new Book("Java Concurrency in Practice", "Brian Goetz");

        first.printDetails();
        second.printDetails();

        System.out.println(first.getTitle());
        System.out.println(Book.getCreatedCount());

        Book alias = first;
        System.out.println(first == alias); // true
        System.out.println(first == second); // false
    }
}
~~~

Output:

~~~text
Effective Java - Joshua Bloch
Java Concurrency in Practice - Brian Goetz
Effective Java
2
true
false
~~~

Explanation:

- **Book** is the class describing the structure of a book.
- **title** and **author** are private final instance fields, set in the constructor.
- **createdCount** is a static field shared by all **Book** instances.
- The constructor takes two parameters, checks that they are non-null, and sets the fields using **this**.
- **getTitle()**, **getAuthor()**, and **printDetails()** are instance methods, called via an object reference.
- **getCreatedCount()** is a static method, called using the class name **Book**.
- **alias** receives the same reference as **first**, so **first == alias** is true. **second** is created by another **new** expression, so it is a different instance.

## 10. Common mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Cannot create an object with **new ClassName()** | The class lacks a matching constructor, or it is an abstract class | Declare a matching constructor or instantiate a concrete class |
| Writing a constructor like a method with a return type | Constructors have no return type and must match the class name | Remove the return type and use the exact class name |
| Calling an instance method from a static context without an object | Instance methods require a specific instance | Create or receive an object reference and call the method on it |
| Accessing a private field from an external class | The **private** modifier restricts access | Provide appropriate methods to read or modify state |
| Encountering NullPointerException | The reference holds **null** when accessing a member | Check for null or ensure the reference is properly initialized |
| Two variables unexpectedly modify the same object | Both variables hold the same reference | Clarify object sharing; create a new instance if separate objects are needed |
| Calling **new ClassName()** when no no-arg constructor exists | The class already declared another constructor, so no default constructor is generated | Explicitly declare a no-arg constructor if the API needs it |
| Accessing a static member through an object | Confusing class-level members with instance members | Call using the class name to clearly express semantics |

## 11. Best practices

When designing and using classes, keep in mind:

- Each class should represent a meaningful concept or responsibility in the program.
- Use nouns for class names and verbs or verb phrases for method names to make code readable.
- Declare fields **private** and expose only necessary access operations.
- Use constructors to establish valid state as soon as an instance is created.
- Use **final** for fields that do not need reassignment after initialization.
- Distinguish instance members from static members and choose the corresponding invocation style.
- Check potentially null references before calling methods or accessing fields.
- Do not confuse reference assignment with creating or copying an object.
- Keep the public API small and clear, and keep implementation details package-private or private where appropriate.

When reading Java 27 code, identify which class defines the type, which constructor is invoked, which variables hold references to instances, and which members are accessible. Mastering these points helps you create objects properly, manage state safely, and structure programs according to Java's object-oriented model.
