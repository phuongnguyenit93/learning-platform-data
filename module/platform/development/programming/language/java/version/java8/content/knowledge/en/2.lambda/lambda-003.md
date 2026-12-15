# Zero-Parameter, Single-Parameter, and Multi-Parameter Lambdas in Java

## Objectives

In Java 8, lambda expressions provide a concise way to write implementations of **functional interfaces**. After this lesson, you will be able to read, write, and choose the right form of lambdas with **0, 1, or multiple parameters**; know when parentheses can be omitted and when explicit types are needed; use lambdas in common Java APIs; and avoid compilation errors related to types, parameter count, blocks, and variables accessed from outside the lambda.

The core syntaxes in this lesson continue to be used in modern Java versions. The complete examples below only use APIs and syntax available since Java 8, so they can run on JDK 8 and later, including JDK 17 and 21.

## 1. What Does a Lambda Express?

A lambda expresses **behavior** passed to a site that expects a functional interface. A functional interface has exactly **one abstract method** to implement (single abstract method, abbreviated SAM). The lambda provides the body for that method. The interface may still have default or static methods; they do not increase the number of abstract methods to implement.

Two general forms:

~~~java
(param) -> expression

(param) -> {
    // Statements
}
~~~

The snippet above is a **syntax template**, not a standalone runnable program. The left side of **->** defines the parameter list; the right side is the expression or block that runs when the functional method is invoked. If a result must be returned, the expression form returns the value implicitly; the block form requires appropriate **return** statements.

For example, the **Function<String, Integer>** interface has the abstract method **Integer apply(String value)**; therefore the lambda **text -> text.length()** takes a string and returns its length. A lambda does not carry an independent function type: the **target type** such as Function, Runnable, or BiFunction determines the parameter types and return type.

Important condition: a lambda must appear in a context where a functional interface can be inferred, such as assigning to a functional-interface variable, passing to a method expecting a functional interface, or explicitly casting to a functional interface.

## 2. Zero-Parameter Lambdas: Empty Parentheses ()

When the abstract method takes no arguments, you must write **()** before the arrow:

~~~java
Runnable task = () -> System.out.println("Đang chạy");
Supplier<String> message = () -> "Sẵn sàng";
~~~

The two lines above are illustrative snippets using Runnable and java.util.function.Supplier; to compile separately, import Supplier and place them in a suitable method/class.

- **Runnable.run()** takes no parameters and returns **void**. The right-hand expression in the example is a print call.
- **Supplier<T>.get()** takes no parameters and returns a value of type T. The example returns the string "Sẵn sàng".
- Neither **runs automatically when the lambda is created**. The body only runs when **task.run()** or **message.get()** is called, or when an API calls them on your behalf.
- You cannot replace **() ->** with **->** because Java requires representing an empty parameter list with parentheses.

A block body can be used when there are multiple statements:

~~~java
Supplier<String> greeting = () -> {
    String text = "Xin chào";
    return text.toUpperCase();
};
~~~

The block form for Supplier must return a String along every valid completion path. For Runnable, the body typically just performs actions:

~~~java
Runnable log = () -> {
    System.out.println("Bắt đầu");
    System.out.println("Kết thúc");
};
~~~

Distinguish **having no parameters** from **having no return value**: those are two independent characteristics. Runnable and Supplier both take no parameters, yet differ in return type.

## 3. Single-Parameter Lambdas: Parentheses May Be Omitted

With exactly **one parameter** and letting Java infer its type, there are two equivalent forms:

~~~java
Function<String, Integer> first = text -> text.length();
Function<String, Integer> second = (text) -> text.length();
~~~

These are illustrative snippets; **import java.util.function.Function** is needed when used separately.

If you want to specify the parameter type explicitly, both the type and name must be placed inside parentheses:

~~~java
Function<String, Integer> third = (String text) -> text.length();
~~~

**Invalid:** the form **String text -> text.length()**, because when a parameter type is explicitly declared, parentheses are required.

Several common standard interfaces with a single parameter:

| Interface | Functional method | Common meaning | Lambda example |
| --- | --- | --- | --- |
| Consumer<T> | void accept(T value) | Accepts a value to perform an action | name -> System.out.println(name) |
| Function<T,R> | R apply(T value) | Transforms T into R | text -> text.length() |
| Predicate<T> | boolean test(T value) | Evaluates a condition | n -> n > 0 |
| UnaryOperator<T> | T apply(T value) | Transforms a value keeping the same type | text -> text.trim() |

Parameter names are chosen by the author; you do not have to name them x or value. Choose names that reflect their role, such as **name**, **order**, or **request**.

Java infers the parameter type from the target type. If you declare **Predicate<Integer> isPositive = n -> n > 0**, parameter n has type Integer; when writing the comparison **n > 0**, Java performs the necessary unboxing. When working heavily with primitives, interfaces like **IntPredicate** or **IntUnaryOperator** can avoid unnecessary boxing.

## 4. Multi-Parameter Lambdas: Parentheses Are Mandatory

When there are two or more parameters, you **must** enclose the list in parentheses and separate parameters with commas:

~~~java
BiFunction<Integer, Integer, Integer> add = (a, b) -> a + b;
BiPredicate<String, String> same = (a, b) -> a.equals(b);
~~~

These are illustrative snippets; BiFunction and BiPredicate are in **java.util.function**. You must not write **a, b -> a + b**.

You can specify types for **all** parameters:

~~~java
BiFunction<Integer, Integer, Integer> add =
    (Integer a, Integer b) -> a + b;
~~~

You must not mix an explicitly typed parameter with an inferred parameter in the same list; for instance, **(Integer a, b) -> a + b** is invalid. This rule keeps declarations consistent. If types are declared explicitly, all parameters must declare types; if inferred, all use bare names.

Java provides built-in two-parameter interfaces such as **BiFunction<T,U,R>**, **BiConsumer<T,U>**, **BiPredicate<T,U>**, and **BinaryOperator<T>**. For primitive operations, **IntBinaryOperator** takes two int arguments and returns int, avoiding boxing.

For **three or more parameters**, Java does not provide a standard family like TriFunction in java.util.function. You can declare a suitable functional interface yourself:

~~~java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}
~~~

This is a type declaration; it must be placed in a scope where interface declarations are allowed. Given this target type, a three-parameter lambda is valid:

~~~java
TriFunction<Integer, Integer, Integer, Integer> sumThree =
    (a, b, c) -> a + b + c;
~~~

Because the abstract method name is defined by the interface, you must call **sumThree.apply(1, 2, 3)**, not **sumThree(1, 2, 3)** directly.

**The parameter count of a lambda must equal the parameter count of the target interface's abstract method.** A single-parameter interface cannot accept a two-parameter lambda just because two values share the same data type.

## 5. Complete Java Example for All Three Forms

The following program uses from 0 to 3 parameters and demonstrates both expression and block bodies. All outputs are deterministic and do not depend on multithreaded execution order.

Create the file **LambdaParametersDemo.java**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

public class LambdaParametersDemo {

    @FunctionalInterface
    interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    public static void main(String[] args) {
        // 0 parameters, returns no result
        Runnable task = () -> System.out.println("Tác vụ đã chạy");

        // 0 parameters, returns a result
        Supplier<String> message = () -> "Sẵn sàng";

        // 1 parameter, performs an action only
        Consumer<String> welcome =
            name -> System.out.println("Chào " + name);

        // 1 parameter, explicit String type
        Function<String, Integer> length =
            (String text) -> text.length();

        // 1 parameter, returns boolean
        Predicate<Integer> isEven = n -> n % 2 == 0;

        // 2 parameters, returns sum
        BiFunction<Integer, Integer, Integer> add =
            (a, b) -> a + b;

        // 3 parameters, uses a block body and return
        TriFunction<Integer, Integer, Integer, Integer> addThree =
            (a, b, c) -> {
                int result = a + b + c;
                return result;
            };

        task.run();
        System.out.println(message.get());
        welcome.accept("An");
        System.out.println("Độ dài Java: " + length.apply("Java"));
        System.out.println("6 là số chẵn: " + isEven.test(6));
        System.out.println("2 + 3 = " + add.apply(2, 3));
        System.out.println("2 + 3 + 4 = " + addThree.apply(2, 3, 4));
    }
}
~~~

Compile and run (JDK 8+):

~~~bash
javac -encoding UTF-8 LambdaParametersDemo.java
java LambdaParametersDemo
~~~

Standard output:

~~~text
Tác vụ đã chạy
Sẵn sàng
Chào An
Độ dài Java: 4
6 là số chẵn: true
2 + 3 = 5
2 + 3 + 4 = 9
~~~

Observe the corresponding invocation methods:

| Lambda | Target interface | How it is invoked |
| --- | --- | --- |
| () -> ... | Runnable | task.run() |
| () -> "Sẵn sàng" | Supplier<String> | message.get() |
| name -> ... | Consumer<String> | welcome.accept("An") |
| (String text) -> ... | Function<String,Integer> | length.apply("Java") |
| n -> ... | Predicate<Integer> | isEven.test(6) |
| (a,b) -> ... | BiFunction<Integer,Integer,Integer> | add.apply(2,3) |
| (a,b,c) -> {...} | Custom TriFunction | addThree.apply(2,3,4) |

In every case, the **target type** specifies the argument count and return type. Java checks compatibility at compile time; it does not rely on how many variable names appear inside the body.

## 6. Expression Body and Block Body

Regardless of how many parameters a lambda has, you can choose a short expression or a multi-statement block. Be careful about how values are returned:

~~~java
Function<Integer, Integer> square = n -> n * n;

Function<Integer, Integer> squareBlock = n -> {
    int result = n * n;
    return result;
};
~~~

The two lambdas above produce equivalent results. With an **expression** body returning a value, do not write the return keyword before it. With a **block** body, you must use return to return a value when the SAM requires one.

Void form example:

~~~java
Consumer<String> print = text -> System.out.println(text);

Consumer<String> printBlock = text -> {
    System.out.println(text);
};
~~~

A method invocation expression can also be compatible with a void return when it satisfies Java's statement expression rules. Do not conclude that every value-producing expression works automatically in a void position; rely on the SAM signature and the compiler's compatibility rules.

**Semicolons:** when assigning a lambda to a variable, the entire assignment statement ends with **;**. Statements inside a block also use semicolons according to Java rules. Do not place a semicolon after the closing parenthesis of the parameter list.

## 7. Accessing Variables Outside the Lambda

A lambda can read an outer local variable if that variable is **final** or **effectively final** (assigned once and never modified afterward). This rule remains in effect in modern Java and helps avoid ambiguity when retaining local variables after the original scope ends.

Standalone program **LambdaCaptureDemo.java**:

~~~java
import java.util.function.Function;
import java.util.function.IntBinaryOperator;

public class LambdaCaptureDemo {
    public static void main(String[] args) {
        String prefix = "Mã: ";
        int offset = 5;

        Function<String, String> describe =
            code -> prefix + code;

        IntBinaryOperator addWithOffset =
            (a, b) -> a + b + offset;

        System.out.println(describe.apply("A1"));
        System.out.println(addWithOffset.applyAsInt(2, 3));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 LambdaCaptureDemo.java
java LambdaCaptureDemo
~~~

Output:

~~~text
Mã: A1
10
~~~

Here **prefix** and **offset** are not declared final, yet are never reassigned, making them effectively final. If you add **offset++** in the same method, referencing offset inside the lambda becomes invalid and the compiler reports an error.

**Key distinction:** final/effectively final constrains the **captured local variable**, not freezing every object the variable points to. If a lambda accesses a mutable object, that object can still be modified through another reference; when used with multiple threads, data safety must still be considered.

A lambda also shares a naming scope close to its declaration site: you cannot declare a lambda parameter with the same name as an existing local variable in the enclosing scope. The **this** keyword inside a lambda refers to the enclosing class object; a lambda does not create its own separate this object the way an anonymous class does.

## 8. Where Are Lambdas Used in Application Code?

Library methods frequently accept a functional interface as a parameter, so 0/1/multi-parameter syntax appears naturally:

- **0 parameters:** passing a task to an Executor via Runnable or supplying a deferred value via Supplier.
- **1 parameter:** List.forEach takes Consumer; Collection.removeIf takes Predicate; Stream.map takes Function; Optional.orElseGet takes a zero-parameter Supplier.
- **2 parameters:** List.sort takes Comparator<T> with compare(T a, T b); Map.forEach takes BiConsumer<K,V>; certain overloads of Stream.reduce take BinaryOperator<T>.
- **3 or more parameters:** use a custom functional interface when an API genuinely requires multiple arguments, or group related data into a meaningful data type to clarify the model.

Illustrative snippet (variables **names** and **scores** must be declared in an appropriate context):

~~~java
names.forEach(name -> System.out.println(name));
names.removeIf(name -> name.isEmpty());
names.sort((left, right) -> left.compareToIgnoreCase(right));
scores.forEach((name, score) ->
    System.out.println(name + ": " + score));
~~~

The first three statements illustrate one-parameter and then two-parameter lambdas with List; the last illustrates two parameters with Map.forEach. These are **API usage snippets**, not a standalone program; do not run them on their own without types and data for names/scores.

**Method references** like **System.out::println** are another concise syntax when a matching method already exists, though they cannot always replace a lambda. For this lesson, understanding how to match the **SAM parameter list** is the most important foundation.

**Lambdas do not automatically spawn threads or run asynchronously.** For example, **names.forEach(...)** on a regular List runs synchronously on the caller's call. Parallelism or asynchrony only occurs when the API and execution structure genuinely support it, not from the **->** symbol.

## 9. Common Syntax and Type Errors

| Mistake or Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| -> System.out.println("Hi") | Zero-parameter lambda is missing empty parentheses | () -> System.out.println("Hi") |
| String s -> s.length() | Explicit type on one parameter must be inside parentheses | (String s) -> s.length() |
| a, b -> a + b | Two or more parameters require parentheses | (a, b) -> a + b |
| (Integer a, b) -> a + b | Mixing explicit type and inferred type | (Integer a, Integer b) -> a + b or (a, b) -> a + b |
| (a, b) -> a + b assigned to Function<Integer,Integer> | Function's SAM takes exactly one parameter | Use BiFunction<Integer,Integer,Integer> |
| () -> "Hi" assigned to Runnable | Runnable.run() takes no arguments and returns nothing; string literal does not fit a void body | Use Supplier<String> |
| () -> { "Hi"; } | Bare string literal is not a valid statement and Supplier needs a return value | () -> { return "Hi"; } |
| (a, b) -> { a + b; } assigned to BiFunction | BiFunction needs a result; bare addition is not a valid statement | (a, b) -> { return a + b; } |
| Assuming creating a lambda executes its body | Creating a lambda only produces a callable value | Call the SAM method or pass it to an API that calls it |
| Defining TriFunction and thinking it is built into the JDK | java.util.function has no standard TriFunction | Declare @FunctionalInterface yourself when actually needed |

Another error is **insufficient type information**. For example, Java rejects assigning a lambda directly to an **Object** variable without a functional interface target type; declare a specific functional interface such as Runnable, Function, or a custom interface. When a method has multiple overloads accepting different functional interfaces, a lambda can also be ambiguous; clarify it with an intermediate typed variable or a cast to the intended interface.

## 10. Practice Exercises and Suggested Solutions

**Exercise 1 — Zero parameters.** Write a lambda that returns 42 without taking arguments. Choose **Supplier<Integer>** and call get() to obtain the result.

Hint:

~~~java
Supplier<Integer> answer = () -> 42;
System.out.println(answer.get());
~~~

This is an illustrative snippet; import Supplier and place it in a suitable method. The printed result is **42**.

**Exercise 2 — One parameter.** Write a lambda checking if a string's length is greater than 3. Choose **Predicate<String>**, name the parameter **text**, and call test().

~~~java
Predicate<String> longerThanThree = text -> text.length() > 3;
System.out.println(longerThanThree.test("Java"));
~~~

Result is **true**; the example assumes **text** is non-null and requires importing Predicate.

**Exercise 3 — Two parameters.** Write a function taking two integers and returning the larger one using **BinaryOperator<Integer>** or **IntBinaryOperator**. Avoid parallel calls or mutating shared variables because this exercise only tests lambda syntax.

~~~java
IntBinaryOperator max = (a, b) -> Math.max(a, b);
System.out.println(max.applyAsInt(7, 4));
~~~

Result is **7**; requires importing IntBinaryOperator.

**Exercise 4 — Three parameters.** Using TriFunction from the complete program, replace **(a, b, c) -> a + b + c** with a block body using an intermediate variable. Call apply(2, 3, 4) and verify the result **9**. Explain why Function and BiFunction do not match the parameter count of the interface you are using.

**Exercise 5 — Spotting errors.** Given **Function<String,Integer> f**, choose the valid expression among the three samples: **s -> s.length()**, **() -> 1**, **(a,b) -> 1**. Only the first sample has exactly one parameter compatible with apply(String), returning Integer via boxing from int.

## Takeaways

- **0 parameters:** **() -> ...**; empty parentheses cannot be omitted.
- **1 parameter:** **x -> ...** or **(x) -> ...** when type-inferred; with explicit types, write **(Type x) -> ...**.
- **2 or more parameters:** **(x, y) -> ...**; parentheses are always required; when declaring explicit types, declare them for every parameter.
- **Parameter count and return type** must match the abstract method of the target functional interface.
- **Expressions** can return a value implicitly; **blocks** require return when the functional method expects a value.
- Lambdas can reference final/effectively final local variables and still obey Java's type, naming scope, and data-safety rules.

When reading a lambda, identify the **target interface**, check **how many arguments the abstract method accepts and what it returns**, and match both sides of **->**. This approach applies consistently across Java 8 and modern JDKs in use today.
