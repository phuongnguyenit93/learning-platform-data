# Method Declarations, Return Types, and Access Scope in Java

A method is a construct that describes a behavior that can be invoked in a Java program. A method can accept parameters, perform processing, return a result, or simply perform an action without returning a value. When declaring a method, you must specify its name, return type, parameter list, body, and modifiers such as `public`, `private`, or `static`.

In Java 27, methods are typically declared inside a class, interface, enum, or record. Compact source files also allow writing method declarations at the top level of the file; the compiler treats these declarations as members of an implicitly declared class. The rules below apply to current Java and do not rely on removed syntax.

## 1. Structure of a Method Declaration

A method declaration in a class has the general form:

```java
[access-modifier] [other-modifiers] ReturnType methodName(
        ParameterList
) [throws ExceptionTypes] {
    // method body
}
```

Example:

```java
public static int calculateTotal(int price, int quantity) {
    return price * quantity;
}
```

Components:

| Component | Example | Meaning |
|---|---|---|
| Access modifier | `public` | Determines where the method can be accessed |
| Other modifier | `static` | Declares that the method belongs to the class |
| Return type | `int` | The type of value the method returns |
| Method name | `calculateTotal` | The name used when calling the method |
| Parameters | `int price, int quantity` | Input data |
| Body | `{ return ...; }` | The statements executed when invoked |
| Throws clause | `throws IOException` | Declares the exceptions that may be thrown |

In the example above, the method accepts two `int` parameters, multiplies them together, and returns an `int` result.

Method names are conventionally written in camelCase and should describe an action, such as `calculateTotal`, `findUserById`, `isEligible`, or `printReport`. Methods that test a condition often have names starting with `is`, `has`, `can`, or `should`.

### 1.1. Where Are Methods Declared?

In a normal compilation unit, a method declaration must reside inside a type such as a class, interface, enum, or record. Example:

```java
public class Calculator {
    public int add(int first, int second) {
        return first + second;
    }
}
```

A class can declare multiple methods. Each method can have its own access level, return type, parameters, and modifiers.

Since Java 25, compact source files allow writing method declarations directly in the file without explicitly declaring a class:

```java
int add(int first, int second) {
    return first + second;
}

void main() {
    IO.println(add(10, 20));
}
```

In JDK 27, this is an official language feature. The compiler places these top-level methods and fields into an implicitly declared class. When organizing a multi-class application or building an API that needs to be referenced by other types, you should use explicitly declared types.

## 2. Method Return Types

The return type indicates the type of value that the method provides to its caller. Java allows the return type to be a primitive type, a reference type, or `void`.

### 2.1. Methods Returning a Primitive Type

A method can return `int`, `long`, `double`, `boolean`, `char`, and other primitive types:

```java
public class Temperature {
    public double toFahrenheit(double celsius) {
        return celsius * 9.0 / 5.0 + 32.0;
    }

    public boolean isFreezing(double celsius) {
        return celsius <= 0.0;
    }
}
```

When invoking the method, the invocation expression has the declared return type:

```java
Temperature temperature = new Temperature();

double fahrenheit = temperature.toFahrenheit(25.0);
boolean freezing = temperature.isFreezing(-2.0);
```

The variable receiving the result must be compatible with the return type. Java can apply permitted conversions in an assignment context, but it does not automatically allow arbitrary narrowing conversions.

### 2.2. Methods Returning a Reference Type

A method can also return an object, array, interface, or other reference type:

```java
public class UserService {
    public String normalizeName(String name) {
        return name == null ? "" : name.trim();
    }

    public int[] createScores() {
        return new int[] { 85, 90, 96 };
    }
}
```

The return type can be an interface, helping the method reduce coupling to a specific implementation:

```java
import java.util.List;

public class CourseService {
    public List<String> getCourseNames() {
        return List.of("Java", "SQL", "HTTP");
    }
}
```

A method returning a reference can return `null` if the method's contract permits it. However, the meaning of `null` should be clearly defined; in modern APIs, you can consider `Optional<T>` when you want to explicitly express that a result may not exist.

### 2.3. `void` Methods

`void` indicates that the method does not supply a result value to the caller. This kind of method typically performs an action such as printing information, updating state, or writing data:

```java
public class MessagePrinter {
    public void printWelcome(String name) {
        System.out.println("Welcome, " + name + "!");
    }
}
```

Inside a `void` method, `return;` can be used to exit early:

```java
public void printName(String name) {
    if (name == null || name.isBlank()) {
        return;
    }

    System.out.println(name);
}
```

You must not write `return expression;` in a `void` method. Conversely, a method with a non-`void` return type must return a compatible value on every execution path that can complete normally.

### 2.4. The `return` Statement

The `return` statement terminates the current method invocation. If the method has a return type, the expression after `return` must be compatible with that type:

```java
public int max(int first, int second) {
    if (first > second) {
        return first;
    }

    return second;
}
```

If not every branch returns a value, the compiler reports an error:

```java
// Invalid: an execution path reaches the end of the method.
public int classify(int value) {
    if (value > 0) {
        return 1;
    }
}
```

This can be fixed by handling the remaining case completely:

```java
public int classify(int value) {
    if (value > 0) {
        return 1;
    }

    return 0;
}
```

With a reference return type, the returned value must be convertible to the declared type. For example, a method declared to return `Number` can return an `Integer` object, because `Integer` is a subclass of `Number`.

### 2.5. The Return Type Is Not Part of the Method Signature

The return type is part of a method declaration, but it is not used on its own to distinguish overloads. Two methods cannot differ only in their return types:

```java
// Invalid: same name and same parameter list.
int calculate(int value) {
    return value;
}

// double calculate(int value) {
//     return value;
// }
```

When you need to provide different results, change the parameter list or give the method a different name.

## 3. Parameters and Arguments

A parameter is a variable declared in the method's parameter list. An argument is the value or expression passed in when calling the method.

```java
public int multiply(int number, int factor) { // number and factor are parameters
    return number * factor;
}

int result = multiply(6, 7); // 6 and 7 are arguments
```

### 3.1. Required Parameters and Multiple Parameters

A method may have no parameters, one parameter, or multiple parameters:

```java
public void reset() {
    // Takes no input.
}

public double calculateArea(double width, double height) {
    return width * height;
}
```

When calling a method with parameters, the number and types of arguments must match a valid invocation. The order of arguments corresponds to the order of parameters.

Java does not have syntax for declaring default parameter values as some other languages do. If multiple calling forms are needed, you can use overloading or handle optional values in the method body.

### 3.2. Passing Parameters by Value

Java always passes arguments by value (pass-by-value). For primitive types, the value is copied into the parameter. For reference types, the reference value is copied; the parameter and the caller's variable may refer to the same object, but reassigning the parameter does not make the caller's variable point to a new object.

Example with a primitive type:

```java
public class ParameterDemo {
    static void changeNumber(int value) {
        value = 100;
    }

    public static void main(String[] args) {
        int number = 10;
        changeNumber(number);
        System.out.println(number); // 10
    }
}
```

Example with a reference type:

```java
import java.util.ArrayList;
import java.util.List;

public class ParameterDemo {
    static void addItem(List<String> items) {
        items.add("Java"); // modifies the referenced object
    }

    static void replaceList(List<String> items) {
        items = new ArrayList<>(); // only reassigns the copy of the reference
        items.add("SQL");
    }

    public static void main(String[] args) {
        List<String> languages = new ArrayList<>();
        addItem(languages);
        replaceList(languages);

        System.out.println(languages); // [Java]
    }
}
```

The `addItem` method mutates the shared object, so the change is visible at the call site. `replaceList` only reassigns the local parameter variable, so `languages` still refers to the original list.

### 3.3. `final` Parameters

A parameter can be declared with the `final` modifier. When this is done, the parameter variable cannot be reassigned within the method body:

```java
public int addTax(final int price, final int tax) {
    // price = 100; // error: price is final
    return price + tax;
}
```

For a `final` reference parameter, you cannot assign the parameter to another object, but you can still modify the object's state if the object's type allows it.

### 3.4. Variable-Length Parameters (varargs)

Varargs allows passing a variable number of arguments for the last parameter. The syntax uses an ellipsis after the type:

```java
public int sum(int... numbers) {
    int total = 0;

    for (int number : numbers) {
        total += number;
    }

    return total;
}
```

It can be called with zero, one, or multiple arguments:

```java
int empty = sum();
int one = sum(5);
int many = sum(1, 2, 3, 4);
```

Inside the method, a varargs parameter is treated as an array. Each method declaration can have at most one varargs parameter, and that parameter must appear at the end of the parameter list:

```java
public void log(String category, String... messages) {
    for (String message : messages) {
        System.out.println("[" + category + "] " + message);
    }
}
```

When invoking an overload with a varargs parameter, Java prioritizes applicable overload resolutions that do not require varargs first. Therefore, having many overloads can make calls confusing or ambiguous; design parameter lists clearly.

## 4. Access Modifiers and Access Scope

Access modifiers determine where source code can access a method. Java has four access levels: `public`, `protected`, package-private (no modifier written), and `private`.

| Modifier | Within declaring class | Other class in same package | Subclass in another package | Unrelated class in another package |
|---|---|---|---|---|
| `public` | Yes | Yes | Yes | Yes, if the type and package are accessible |
| `protected` | Yes | Yes | Yes, per protected rules | No |
| Package-private | Yes | Yes | No | No |
| `private` | Yes | No | No | No |

Actual access also depends on the accessibility of the enclosing type and module boundaries. For example, a `public` method in a package that is not exported by its module still cannot be used by other modules as public API.

### 4.1. `public`

`public` allows any code that has access to the enclosing type to invoke the method, provided package and module rules are also satisfied:

```java
package com.example.service;

public class UserService {
    public String getDisplayName() {
        return "Guest";
    }
}
```

A class in another package can call this method if the `UserService` class and its containing package are accessible.

### 4.2. `private`

`private` restricts access to the declaring type and nested types within the same top-level nest according to Java's access rules. This is how internal logic is encapsulated:

```java
public class BankAccount {
    private long balance;

    public void deposit(long amount) {
        if (amount > 0) {
            balance += amount;
        }
    }

    public long getBalance() {
        return balance;
    }
}
```

External code cannot access `balance` directly, but can interact with it through the provided methods. Other members in the same class can access private members; Java also allows instances of the same class to access each other's private members.

### 4.3. Package-private

If no access modifier is written, the method has package-private access. Only code in the same package can access this method (outside the declaring class):

```java
package com.example.internal;

class CacheStore {
    void clearExpiredEntries() {
        // Used only within the package.
    }
}
```

Package-private is suitable for internal helper methods that classes in the same package need to use, without exposing them in the external API.

### 4.4. `protected`

`protected` allows access from the declaring class, classes in the same package, and subclasses according to Java's rules. When a subclass is in a different package, protected access is restricted by the subclass context; it cannot be treated as public access for arbitrary objects.

```java
package com.example.base;

public class Vehicle {
    protected void startEngine() {
        System.out.println("Engine started");
    }
}
```

```java
package com.example.car;

import com.example.base.Vehicle;

public class Car extends Vehicle {
    public void start() {
        startEngine(); // protected access via inheritance
    }
}
```

Use `protected` when a method is an extension point for subclasses or a member that needs to be shared within the package. Avoid using it merely because you want to allow every other class to access it.

## 5. Scope and Accessibility

Scope and access modifiers are related, but they are not synonymous:

- **Scope** determines the region of source code in which a declared name can be used.
- **Accessibility** determines whether a declaration can be accessed from the current source location according to member, package, and module rules.

A method name is a member of the type that declares it. A call can use the simple name in an appropriate context, or call it through an object or class name:

```java
class Formatter {
    String trim(String text) {
        return text.strip();
    }

    String format(String text) {
        return trim(text); // calls method on the same instance
    }
}
```

For an instance method, a call without an explicit receiver is usually equivalent to calling on `this` in an instance context. For a static method, it can be called via the class name:

```java
class NumberTools {
    static int square(int value) {
        return value * value;
    }
}

int result = NumberTools.square(5);
```

### 5.1. Scope of Parameters and Local Variables

Parameters are in scope throughout the method body. Local variables are in scope from their point of declaration to the end of their enclosing block:

```java
public int calculate(int input) {
    int result = input * 2;

    if (result > 10) {
        int bonus = 5;
        result += bonus;
    }

    // bonus is no longer in scope here
    return result;
}
```

Local variables must be definitely assigned before they are read. Unlike fields, local variables do not automatically receive a default value:

```java
public int invalidExample() {
    int result;
    // return result; // error: result might not have been initialized
    result = 0;
    return result;
}
```

### 5.2. Static and Instance Methods

Instance methods are invoked on an object and can access instance state via `this`. Static methods belong to the class and do not have `this`:

```java
public class Counter {
    private int value;
    private static int createdCount;

    public Counter() {
        createdCount++;
    }

    public void increment() {
        value++;
    }

    public int getValue() {
        return value;
    }

    public static int getCreatedCount() {
        return createdCount;
    }
}
```

Usage:

```java
Counter first = new Counter();
first.increment();

System.out.println(first.getValue());
System.out.println(Counter.getCreatedCount());
```

A static method cannot directly access instance fields or instance methods without an object. If it needs to use instance state, accept an object via a parameter or call the instance method on a specific object.

## 6. Other Method Modifiers

In addition to access modifiers, a method declaration can have other modifiers to specify how it is used.

| Modifier | Meaning |
|---|---|
| `static` | The method belongs to the class, with no `this` |
| `final` | Subclasses cannot override the method |
| `abstract` | Declares a method without a body; the enclosing type must allow abstract methods |
| `synchronized` | Executes the method under the monitor lock of the object or class |
| `default` | Declares a method with a body inside an interface |
| `private` in an interface | Internal helper method for other methods in the interface |

Not all modifiers can be combined arbitrarily. For example, a method cannot be both `abstract` and `final`, because one requires subclasses to provide an implementation while the other forbids overriding. An `abstract` method also has no execution body.

### 6.1. Abstract Methods

An abstract method declares only the signature, ending with a semicolon. A normal class containing an abstract method must be declared abstract; interfaces can also declare abstract methods. Enums have their own rule: if an enum declares an abstract method, each enum constant must provide an implementation in a constant-specific class body.

```java
abstract class Shape {
    public abstract double area();

    public void printArea() {
        System.out.println(area());
    }
}
```

A concrete class extending `Shape` must implement the missing abstract methods:

```java
class Circle extends Shape {
    private final double radius;

    Circle(double radius) {
        this.radius = radius;
    }

    @Override
    public double area() {
        return Math.PI * radius * radius;
    }
}
```

### 6.2. Methods in Interfaces

An interface can declare abstract methods, default methods, static methods, and private methods:

```java
interface Auditable {
    void audit(); // implicitly public abstract

    default void auditWithMessage(String message) {
        System.out.println(message);
        audit();
        writeInternalLog();
    }

    static boolean isValidId(long id) {
        return id > 0;
    }

    private void writeInternalLog() {
        System.out.println("Audit operation");
    }
}
```

Methods without a body in an interface are `public abstract` by default. Default methods have a body and are inherited by instances of implementing classes. Static methods are called via the interface name; private methods serve only internal logic within the interface.

### 6.3. Final Methods and Overriding

A final method cannot be overridden in a subclass:

```java
class BaseService {
    public final void validateRequest() {
        System.out.println("Common validation");
    }
}
```

When overriding an inherited method, the new method must not reduce the access level of the original method. The `@Override` annotation helps the compiler verify that the method actually overrides an overridable method:

```java
class Parent {
    public Number getValue() {
        return 10;
    }
}

class Child extends Parent {
    @Override
    public Integer getValue() {
        return 20;
    }
}
```

This example uses a covariant return type: the overriding method can return a subtype reference of the return type declared by the original method.

## 7. Method Overloading

Overloading allows declaring multiple methods with the same name in the same type, provided their parameter lists differ in number, types, or order of parameter types:

```java
public class Converter {
    public String toText(int value) {
        return Integer.toString(value);
    }

    public String toText(double value) {
        return Double.toString(value);
    }

    public String toText(boolean value) {
        return Boolean.toString(value);
    }

    public String toText(int value, int radix) {
        return Integer.toString(value, radix);
    }
}
```

The call is chosen by the compiler based on the method name and argument types at compile time. This is overload resolution.

Important rules:

- They can differ in the number of parameters.
- They can differ in the types of parameters.
- They can differ in the order of parameter types.
- Changing only parameter variable names does not create a new overload.
- Changing only the return type does not create a new overload.
- Adding or removing access/`static` modifiers also does not create a new overload.

Invalid example:

```java
class InvalidOverload {
    int find(int id) {
        return id;
    }

    // Invalid: differs only in return type.
    // long find(int id) {
    //     return id;
    // }
}
```

Avoid designing overloads where a single call can match multiple methods equally well. For example, a call passing `null` can be ambiguous if there are overloads accepting two unrelated reference types:

```java
void print(String value) { }
void print(Integer value) { }

// print(null); // error: reference to print is ambiguous
```

This can be resolved by explicit casting or by designing the API with different method names or parameter groupings.

## 8. The `throws` Clause and Exceptions

A method can declare the checked exceptions it may throw using a `throws` clause. This informs callers that they need to handle or further declare those exceptions:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileReaderService {
    public String readText(Path path) throws IOException {
        return Files.readString(path);
    }
}
```

Callers can use `try-catch`:

```java
try {
    String content = new FileReaderService().readText(Path.of("notes.txt"));
    System.out.println(content);
} catch (IOException exception) {
    System.err.println("Cannot read file: " + exception.getMessage());
}
```

The `throws` clause is not a return type and is not part of the signature used to distinguish overloads. Unchecked exceptions such as `RuntimeException` are not required to be declared in `throws`.

## 9. Method Signatures and Distinguishing Them from Constructors

The method signature is used in overloading and overriding rules. Essentially, a signature consists of the method name and the formal parameter types, taking into account Java's generic type rules.

A signature does not include:

- The return type.
- Parameter variable names.
- Access modifiers.
- `static`, `final`, or `synchronized` modifiers.
- The `throws` clause.

A constructor is not a method. A constructor has a name tied to the class, declares no return type, and is invoked when creating an object with `new`. Example:

```java
class Product {
    private final String name;

    Product(String name) { // constructor
        this.name = name;
    }

    public String getName() { // method
        return name;
    }
}
```

Do not write `void Product(...)` if you intend to declare a constructor; that syntax declares a method named `Product` with return type `void`.

## 10. Designing Usable and Maintainable Methods

A good method should have a clear responsibility, an understandable name, and a reasonable parameter list. Some practical guidelines:

- Use verbs that describe actions: `calculatePrice`, `sendNotification`, `findById`.
- Choose a return type that accurately represents the result; use `void` when only performing an action.
- Keep the access level as narrow as possible to satisfy usage needs. Only expose a method publicly when it truly belongs to the API to be provided.
- Break complex processing into small methods with clear names.
- Avoid methods with too many parameters; consider grouping related data into an appropriate type.
- Avoid unintended state mutations; clearly document side effects if the method updates data.
- Use `@Override` when overriding methods so the compiler can help detect errors.
- Avoid ambiguous overloads or methods with similar meanings but hard-to-predict parameter rules.

Example of a class with a small public API and internal processing steps:

```java
public class OrderService {
    public double calculateFinalPrice(double price, double discountRate) {
        validateInputs(price, discountRate);

        double discount = calculateDiscount(price, discountRate);
        return price - discount;
    }

    private void validateInputs(double price, double discountRate) {
        if (price < 0 || discountRate < 0 || discountRate > 1) {
            throw new IllegalArgumentException("Invalid price or discount rate");
        }
    }

    private double calculateDiscount(double price, double discountRate) {
        return price * discountRate;
    }
}
```

Callers only need to know how to invoke `calculateFinalPrice`. The validation and discount calculation steps are encapsulated in private methods.

## 11. Common Mistakes

| Mistake | Cause | How to Fix |
|---|---|---|
| Missing `return` | A method has a return type, but an execution path completes normally without returning a result | Add a compatible return statement for all branches |
| Returning the wrong type | The expression after return cannot be converted to the return type | Choose the appropriate type or convert explicitly |
| Using `return value;` in a `void` method | `void` has no result value | Use `return;` or omit return if execution reaches the end |
| Calling a private method from another class | Access scope is restricted to the declaring type | Provide an appropriate public/protected method if it is needed as API |
| Calling an instance method from a static context without an object | Static methods have no `this` | Create/receive an object and call the method on that object |
| Thinking Java passes objects by reference | The parameter receives a copy of the reference value | Understand that Java is always pass-by-value |
| Creating overloads that differ only by return type | The return type does not distinguish overload signatures | Change the parameter list or method name |
| Putting varargs in the middle of the parameter list | Varargs must be the last parameter | Move the varargs parameter to the end of the list |
| Overriding with a narrower access level | Overriding rules disallow reducing access | Keep the access level equal or broader |
| Confusing a constructor with a method | Constructors have no return type | Distinguish constructor and method syntax |

## 12. Practice Exercises

### Exercise 1: Declaring a Method to Calculate Area

Create a `Rectangle` class with a `calculateArea` method that accepts width and height of type `double` and returns the area. If either dimension is negative, handle it by throwing `IllegalArgumentException`.

### Exercise 2: Distinguishing `void` and Return Types

Write two methods:

- `printSummary(String name, int score)` that prints information to the screen and has return type `void`.
- `isPassed(int score)` that returns a `boolean` based on a score threshold of your choice.

### Exercise 3: Access Control

Create an `Account` class with a private `balance` field, a public `deposit` method, and a private `validateAmount` method. Explain why external code cannot call `validateAmount` directly.

### Exercise 4: Overloading

Create a `MessageFormatter` class with three overloads named `format`: one taking a `String`, one taking a `String` and an `int`, and one taking a varargs `String...` parameter. Try different calls and explain which overload is selected.

### Exercise 5: Pass-by-Value

Write a method that takes an `int` variable and a `List<String>`. Try changing the integer parameter's value, adding an element to the list, and reassigning the list parameter. Observe the differences at the call site.

## 13. Summary

A method declaration specifies the name, return type, parameters, body, and modifiers. The return type can be a primitive type, a reference type, or `void`; a method with a return type must provide a compatible value on every normal execution path. Parameters receive arguments via pass-by-value; varargs allow receiving a variable number of arguments and must be placed at the end of the parameter list.

Java's four access levels are `public`, `protected`, package-private, and `private`. Scope determines the region of source code where a declared name can be used, whereas accessibility determines whether code at that location is permitted to access the member. Modifiers such as `static`, `final`, `abstract`, and related modifiers control how a method behaves.

Overloading distinguishes methods by their parameter lists, not their return types. Constructors are separate constructs for initializing objects, not methods. When designing an API, choose descriptive names, accurate return types, and the narrowest access scope that meets your requirements.

## References

- [Java Language Specification, Java SE 27 — §8.4 Method Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4)
- [Java Language Specification, Java SE 27 — §8.4.2 Method Signature](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.2)
- [Java Language Specification, Java SE 27 — §6.6 Access Control](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.6)
- [Java Language Specification, Java SE 27 — §14.17 The return Statement](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.17)
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
