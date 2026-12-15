# Method References and Constructor References

In Java 27, **method references** and **constructor references** are syntax constructs that pass behavior or object creation logic wherever a **functional interface** is expected. They often make code more concise than a lambda when the work to be performed already exists as a matching method or constructor.

For example, instead of writing:

~~~java
List<String> names = List.of("Lan", "Minh", "An");
names.forEach(name -> System.out.println(name));
~~~

you can write:

~~~java
names.forEach(System.out::println);
~~~

Both examples invoke **println(...)** for each name. The expression **System.out::println** is a method reference, not an immediate invocation of **println(...)** at the declaration site.

This article explains the kinds of method references, constructor references, how Java infers signatures, differences from lambdas, common errors, and usage in modern Java APIs. The examples use syntax and APIs current in Java 27, without relying on preview features or legacy APIs.

## 1. Reviewing functional interfaces and lambdas

A **functional interface** is an interface with exactly one abstract method to be implemented, according to Java's functional interface rules. The interface can still contain default methods, static methods, and other compatible declarations. The **@FunctionalInterface** annotation lets the compiler check the author's intent.

~~~java
@FunctionalInterface
interface TextTransformer {
    String transform(String text);
}
~~~

You can implement the contract with a lambda:

~~~java
TextTransformer transformer = text -> text.strip();

System.out.println(transformer.transform("  Java  ")); // Java
~~~

If you are simply calling an existing method, you can use a method reference:

~~~java
TextTransformer transformer = String::strip;

System.out.println(transformer.transform("  Java  ")); // Java
~~~

**String::strip** is compatible with the **String transform(String)** contract: the **text** argument becomes the receiver of the **strip()** call, and the resulting String is returned.

A method reference usually **does not declare its own parameter or return types**. It receives type context from the target functional interface (*target type*) and is checked for compatibility against the referenced method.

### Commonly used functional interfaces

| Interface | Abstract method | Common purpose |
|---|---|---|
| **Runnable** | **void run()** | An operation with no parameters and no return value |
| **Supplier<T>** | **T get()** | Supplies a value when called |
| **Consumer<T>** | **void accept(T value)** | Accepts and processes a value |
| **Predicate<T>** | **boolean test(T value)** | Tests a condition |
| **Function<T, R>** | **R apply(T value)** | Transforms T into R |
| **BiFunction<T, U, R>** | **R apply(T, U)** | Combines two inputs to produce a result |
| **UnaryOperator<T>** | **T apply(T value)** | Transforms a value while preserving the same type |
| **Comparator<T>** | **int compare(T a, T b)** | Compares ordering between two values |
| **IntFunction<R>** | **R apply(int value)** | Accepts an int parameter, often used to create arrays |
| **ToIntFunction<T>** | **int applyAsInt(T value)** | Turns a value into an int |

Some interfaces have methods accepting primitive types like **ToIntFunction<T>** to help avoid boxing where appropriate.

## 2. The `::` syntax and reference forms

The **::** operator creates a method or constructor reference in a context with a target type. Common forms:

| Form | Syntax | Meaning |
|---|---|---|
| Static method reference | **TypeName::staticMethod** | Calls a static method of the specified type |
| Bound instance method reference | **expression::instanceMethod** | Calls a method on an already-determined object |
| Unbound instance method reference | **ReferenceType::instanceMethod** | Takes the receiver from the functional interface's first argument |
| Superclass method reference | **super::instanceMethod** | Calls the matching superclass implementation, in a valid context |
| Constructor reference | **ClassName::new** | Creates an object when the functional method is called |
| Array constructor reference | **ElementType[]::new** | Creates an array with the size received from the functional method |

Reference expressions must appear in an **appropriate functional interface context**. The **::** token is not simply an alternative spelling for dot notation in arbitrary situations.

For example, **String::length** is not a value of an independent method type that can be assigned directly to just any variable:

~~~java
// var length = String::length; // Does not compile: missing target type.
~~~

Instead:

~~~java
java.util.function.ToIntFunction<String> length = String::length;

System.out.println(length.applyAsInt("Java")); // 4
~~~

## 3. Form 1: static method reference

For a static method, the basic syntax is:

~~~java
TypeName::methodName
~~~

For example, **Integer.parseInt(String)** takes a string and returns an **int**:

~~~java
import java.util.function.Function;

Function<String, Integer> parser = Integer::parseInt;

System.out.println(parser.apply("27")); // 27
~~~

The functional interface signature is **Integer apply(String)**, whereas the selected static method returns **int**. Converting **int** to **Integer** in the result is handled by Java through boxing.

The behaviorally equivalent lambda in this example:

~~~java
Function<String, Integer> parser = text -> Integer.parseInt(text);
~~~

### Using with Predicate

~~~java
import java.util.Objects;
import java.util.function.Predicate;

Predicate<String> present = Objects::nonNull;

System.out.println(present.test("Java")); // true
System.out.println(present.test(null));   // false
~~~

**Objects.nonNull(Object)** is a static method returning boolean, so it fits **Predicate<String>**.

### Overloaded static methods

A static method can have multiple overloads. For instance, **String.valueOf(...)** has overloads accepting various types. Java uses the **target type** and overload resolution rules to select the right method.

~~~java
import java.util.function.Function;

Function<Integer, String> toText = String::valueOf;

System.out.println(toText.apply(42)); // 42
~~~

Java does not pick an overload at random: it relies on the target functional interface's signature. When context is insufficient to distinguish valid overloads, the compiler reports an ambiguity error; clarify the target type or use a lambda.

## 4. Form 2: bound instance method reference (with receiver)

When you already have a specific object, use:

~~~java
expression::instanceMethod
~~~

Example:

~~~java
import java.util.function.Consumer;

Consumer<String> printer = System.out::println;

printer.accept("Hello Java"); // Hello Java
~~~

**System.out** is a **PrintStream** object. The method reference captures the appropriate receiver context, and **accept(String)** forwards the received value to **println(String)**.

Another example:

~~~java
import java.util.function.Predicate;

String text = "Java programming";

Predicate<String> startsWith = text::startsWith;

System.out.println(startsWith.test("Java")); // true
System.out.println(startsWith.test("Kotlin")); // false
~~~

The receiver **text** is fixed when creating the method reference; the value passed to **test(...)** becomes the argument to **startsWith(...)**.

Equivalent lambda in invocation semantics:

~~~java
Predicate<String> startsWith = prefix -> text.startsWith(prefix);
~~~

### Using `this::method` in the current class

~~~java
import java.util.function.Consumer;

class EventHandler {
    void handle(String event) {
        System.out.println("Event: " + event);
    }

    Consumer<String> callback() {
        return this::handle;
    }
}
~~~

Usage example:

~~~java
EventHandler handler = new EventHandler();

handler.callback().accept("started"); // Event: started
~~~

**this::handle** references the instance method on the current **EventHandler** object. It is convenient when supplying a callback to another API.

In a static context there is no **this** for a current object, so **this::method** cannot be written there.

## 5. Form 3: unbound instance method reference (no specific receiver)

This form has the syntax:

~~~java
ReferenceType::instanceMethod
~~~

It does not bind an object receiving the call upfront. Instead, **the first argument** of the functional interface becomes the receiver.

Example:

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;

System.out.println(length.apply("Java")); // 4
~~~

Behaviorally equivalent to:

~~~java
Function<String, Integer> length = value -> value.length();
~~~

Here, **String::length** is **not** a static method reference; **length()** is an instance method. The **String** input type of **Function<String, Integer>** supplies the receiver.

### Methods with additional parameters

~~~java
import java.util.function.BiPredicate;

BiPredicate<String, String> beginsWith = String::startsWith;

System.out.println(beginsWith.test("Java 27", "Java")); // true
System.out.println(beginsWith.test("Hello", "Java"));   // false
~~~

The functional method **test(String text, String prefix)** has two arguments:

- The first argument **text** is the receiver.
- The second argument **prefix** is passed to **text.startsWith(prefix)**.

Equivalent lambda:

~~~java
BiPredicate<String, String> beginsWith =
        (text, prefix) -> text.startsWith(prefix);
~~~

### Using as a Comparator

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> languages =
        new ArrayList<>(List.of("java", "Python", "kotlin"));

languages.sort(String::compareToIgnoreCase);

System.out.println(languages); // [java, kotlin, Python]
~~~

**String.compareToIgnoreCase(String)** takes one String parameter, whereas **Comparator<String>** takes two parameters. The first argument is the receiver, and the second argument is passed to **compareToIgnoreCase(...)**.

This approach suits case-insensitive comparison according to that method's contract. If you need user-facing text sorted according to a locale, consider **Collator** instead of assuming **compareToIgnoreCase()** applies local language rules.

## 6. Distinguishing bound vs. unbound instance method references

The two forms look similar but target different functional interfaces.

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

String word = "Java";

Supplier<Integer> bound = word::length;
Function<String, Integer> unbound = String::length;

System.out.println(bound.get());        // 4
System.out.println(unbound.apply("Hi")); // 2
~~~

| Property | **word::length** | **String::length** |
|---|---|---|
| Receiver | Already-determined **word** object | Receiver supplied by the caller |
| Functional interface in example | **Supplier<Integer>** | **Function<String, Integer>** |
| Functional arguments | No arguments | One String argument |
| Actual invocation | **word.length()** | **value.length()** |
| Reusability | Bound to the existing receiver | Usable across many instances |

You cannot directly replace **word::length** with **String::length** while keeping **Supplier<Integer>**, because the second method reference needs a receiver through its first parameter.

### Regarding static methods

For static methods, the preferred form is **TypeName::staticMethod**. Do not treat **someObject::staticMethod** as a standard way to create a bound reference to a static method; syntax and compatibility follow separate rules, and static methods have no instance receiver.

## 7. Form 4: superclass method reference with `super::`

Java allows creating a method reference to a matching superclass implementation inside an instance context.

~~~java
import java.util.function.Supplier;

class BaseMessage {
    String describe() {
        return "base message";
    }
}

class DetailedMessage extends BaseMessage {
    @Override
    String describe() {
        return "detailed message";
    }

    Supplier<String> baseDescription() {
        return super::describe;
    }
}
~~~

Example:

~~~java
DetailedMessage message = new DetailedMessage();

System.out.println(message.describe());            // detailed message
System.out.println(message.baseDescription().get()); // base message
~~~

In **baseDescription()**, **super::describe** creates a reference pointing to the superclass implementation. It differs from **this::describe**, which applies normal instance method dispatch and calls the overridden version in **DetailedMessage**.

**super::method** is valid only in contexts where Java permits accessing **super** of the current object; do not use it as a static reference outside a class or inside a static method.

This form is useful when you want to reuse a superclass operation as a callback, though you should avoid creating deep inheritance hierarchies just to use method references.

## 8. Constructor references: `ClassName::new`

A constructor reference has the syntax:

~~~java
ClassName::new
~~~

It describes how **to construct an object when the functional method is called**, rather than constructing it immediately at the reference expression.

### No-argument constructor

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> listFactory = ArrayList::new;

List<String> first = listFactory.get();
List<String> second = listFactory.get();

first.add("Java");

System.out.println(first);              // [Java]
System.out.println(second);             // []
System.out.println(first == second);    // false
~~~

**ArrayList::new** maps to the no-argument constructor matching the target type **Supplier<List<String>>**. Each call to **get()** creates a new ArrayList; **first** and **second** are independent lists.

Equivalent lambda:

~~~java
Supplier<List<String>> listFactory = () -> new ArrayList<>();
~~~

### Single-argument constructor

~~~java
import java.util.function.Function;

record Customer(String name) {}

Function<String, Customer> customerFactory = Customer::new;

Customer customer = customerFactory.apply("Lan");

System.out.println(customer.name()); // Lan
~~~

The **Customer** record has a canonical constructor taking a String, matching **Function<String, Customer>**.

### Two-argument constructor

~~~java
import java.util.function.BiFunction;

record LineItem(String sku, int quantity) {}

BiFunction<String, Integer, LineItem> lineItemFactory = LineItem::new;

LineItem item = lineItemFactory.apply("BOOK-01", 2);

System.out.println(item.sku());      // BOOK-01
System.out.println(item.quantity()); // 2
~~~

The functional method **apply(String, Integer)** is compatible with the constructor **LineItem(String, int)** thanks to unboxing **Integer** to **int**.

### Overloaded constructors

If a class declares multiple constructors, the **target type** helps select the matching constructor.

~~~java
class Message {
    private final String text;

    Message() {
        this("empty");
    }

    Message(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }
}
~~~

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

Supplier<Message> defaultMessage = Message::new;
Function<String, Message> fromText = Message::new;

System.out.println(defaultMessage.get().text()); // empty
System.out.println(fromText.apply("Ready").text()); // Ready
~~~

The same **Message::new** syntax can refer to different constructors depending on the abstract method signature of the functional interface.

## 9. Array constructor references: `T[]::new`

Java allows creating a reference to an array constructor using the syntax:

~~~java
ElementType[]::new
~~~

Example:

~~~java
import java.util.function.IntFunction;

IntFunction<String[]> stringArrayFactory = String[]::new;

String[] values = stringArrayFactory.apply(3);

System.out.println(values.length); // 3
System.out.println(values[0]);     // null
~~~

**IntFunction<String[]>** describes an operation taking an **int** array size and returning **String[]**. The method reference **String[]::new** is equivalent to:

~~~java
IntFunction<String[]> stringArrayFactory = size -> new String[size];
~~~

Similarly:

~~~java
IntFunction<int[]> numbersFactory = int[]::new;

int[] numbers = numbersFactory.apply(4);
System.out.println(numbers.length); // 4
~~~

The array size must be valid; for instance, **apply(-1)** results in a **NegativeArraySizeException** when attempting to create the array.

### Creating arrays in `Stream.toArray()`

Array constructor references are commonly used with the Stream API:

~~~java
import java.util.List;

List<String> names = List.of("Lan", "Minh", "An");

String[] array = names.stream().toArray(String[]::new);

System.out.println(array.length); // 3
~~~

**Stream.toArray(IntFunction<A[]>)** expects a factory that takes a size and returns a typed array. **String[]::new** matches that contract.

You cannot directly create an array with non-reifiable generic elements such as **new List<String>[3]**; a constructor reference is not a way to bypass generic array creation restrictions. If you need to store multiple generic lists, use **List<List<String>>**.

## 10. Target typing: why can the same `::` have different meanings?

A method reference is a **poly expression**: its interpretation and type depend on the context in which it appears, usually the functional interface on the left-hand side of an assignment or a method parameter.

Example:

~~~java
import java.util.function.Function;
import java.util.function.ToIntFunction;

Function<String, Integer> boxedLength = String::length;
ToIntFunction<String> primitiveLength = String::length;

System.out.println(boxedLength.apply("Java"));          // 4
System.out.println(primitiveLength.applyAsInt("Java")); // 4
~~~

Both refer to the instance method **String.length()** returning **int**. The first functional interface expects **Integer**, so the result is boxed; the second preserves the primitive result.

### Cannot assign directly to `Object`

~~~java
// Object reference = String::length; // Invalid.
~~~

**Object** does not define a matching functional method telling Java which signature to map **String::length** to.

If you truly need to use **var**, provide a target type via an appropriate cast:

~~~java
var length = (java.util.function.ToIntFunction<String>) String::length;

System.out.println(length.applyAsInt("Java")); // 4
~~~

In readable APIs, declaring the functional interface type directly is usually clearer than casting just to enable **var** inference.

### Passing a method reference to a generic API

~~~java
import java.util.List;

List<String> names = List.of("Lan", "Minh");

names.stream()
        .map(String::length)
        .forEach(System.out::println);
~~~

**Stream.map(...)** accepts **Function<? super T, ? extends R>**. When the source is **Stream<String>**, Java infers that **String::length** uses a String receiver and produces an Integer value after boxing when needed.

**forEach(System.out::println)** is likewise checked against the target type **Consumer<? super R>**. Each reference expression is resolved in its specific functional context.

## 11. Overloading and potential ambiguity

When a method name has multiple overloads, Java must determine which version is compatible with the target type. For example, **System.out.println(...)** has many overloads, yet:

~~~java
java.util.function.Consumer<String> printer = System.out::println;

printer.accept("Hello");
~~~

The target type **Consumer<String>** identifies the overload taking a String parameter.

### Choosing a specific target type

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;
Function<String, String> cleaned = String::strip;
~~~

Each variable clearly states its input and output types, reducing misinterpretation.

If an API method has multiple overloads accepting different functional interfaces, a method reference might match more than one overload and cause an ambiguous call. In that case, use an explicitly typed intermediate variable or an explicit lambda.

Principle:

~~~java
// When an API call is ambiguous across functional interfaces:
// 1. Declare an intermediate variable with the desired functional interface.
// 2. Or add explicit parameter types to a lambda to clarify intent.
~~~

Do not use a convoluted cast just to silence an error without understanding which signature is chosen; identifying the right overload matters more than squeezing code into fewer characters.

## 12. Generic method references and type argument inference

A method reference can point to a **generic method**. Java uses the target type to infer the type arguments of the referenced method.

For example, **Collections.emptyList()** is a generic static method:

~~~java
import java.util.Collections;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> emptyStrings = Collections::emptyList;
Supplier<List<Integer>> emptyNumbers = Collections::emptyList;

System.out.println(emptyStrings.get().isEmpty()); // true
System.out.println(emptyNumbers.get().isEmpty()); // true
~~~

You do not need to supply type arguments manually here, because **Supplier<List<String>>** or **Supplier<List<Integer>>** provides the necessary information.

### Generic constructor references

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> strings = ArrayList::new;

List<String> result = strings.get();
result.add("Java");
~~~

Java infers the appropriate type argument for ArrayList from the target type.

### When to write a lambda instead

If generic signatures are complex, writing a lambda with clear parameter names can make code easier to read or help clarify type inference:

~~~java
import java.util.function.Function;
import java.util.List;

Function<String, List<String>> wrap = value -> List.of(value);
~~~

A method reference should be chosen only when the semantics map cleanly onto the functional interface. Do not force every lambda into a method reference.

## 13. Method references and `void` return types

A functional interface like **Consumer<T>** has the method **void accept(T)**. In many cases, a method reference can still refer to a value-returning method whose invocation is valid as a statement expression; the return value is simply discarded.

Example:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> values = new ArrayList<>();

Consumer<String> addValue = values::add;

addValue.accept("Java");
addValue.accept("27");

System.out.println(values); // [Java, 27]
~~~

**List.add(E)** returns **boolean**, while **Consumer.accept(E)** returns **void**. In this context, the boolean result is ignored.

This does not automatically make every value-returning method compatible with every functional interface: parameter count/types and expression compatibility rules must still be satisfied.

If you want to use the return value of **add(E)**, choose a matching target type, such as **Predicate<String>**:

~~~java
java.util.function.Predicate<String> append = values::add;

System.out.println(append.test("extra")); // true
~~~

For a typical List, **add(E)** returns true when the operation modifies the list according to its contract.

## 14. Receiver evaluation timing: method references vs. lambdas

This is an important distinction when the expression to the left of **::** has side effects or can be null.

### Bound receivers are evaluated when creating the reference

~~~java
import java.util.function.Supplier;

class ValueHolder {
    private final String text;

    ValueHolder(String text) {
        this.text = text;
    }

    String read() {
        return text;
    }
}

ValueHolder holder = new ValueHolder("ready");
Supplier<String> reader = holder::read;

System.out.println(reader.get()); // ready
~~~

When creating **holder::read**, the receiver expression **holder** is evaluated immediately. The **read()** method still runs only when **reader.get()** is called.

### Null receiver: different exception timing

~~~java
ValueHolder holder = null;

// Supplier<String> direct = holder::read;
// Throws NullPointerException immediately when evaluating the method reference.

Supplier<String> deferred = () -> holder.read();

// deferred.get();
// Throws NullPointerException when calling the functional method.
~~~

In this example, **holder** is never reassigned so it can be captured by the lambda. When the receiver of a **bound method reference** is null, the failure occurs while constructing the reference. With the lambda **() -> holder.read()**, the method access sits inside the lambda body and is evaluated only when the functional method is invoked.

This can matter when registering callbacks that are not executed immediately.

### Receiver expressions with side effects

~~~java
import java.util.function.Supplier;

class Service {
    String message() {
        return "hello";
    }
}

class Factory {
    static Service choose() {
        System.out.println("choose()");
        return new Service();
    }

    static void demo() {
        Supplier<String> bound = choose()::message;

        System.out.println(bound.get());
        System.out.println(bound.get());
    }
}
~~~

When **demo()** is called, **choose()** executes **once** when creating **bound**, and then **message()** is called twice on that same receiver.

Compare:

~~~java
Supplier<String> deferred = () -> Factory.choose().message();

System.out.println(deferred.get());
System.out.println(deferred.get());
~~~

With the lambda, **Factory.choose()** is called **every time** **get()** runs. The two forms are not equivalent in evaluation timing or how many times side effects occur.

**Practical rule:** method references shorten code, but you must still inspect the receiver and side effects. Do not replace a lambda with a method reference merely because they look similar.

## 15. Method references do not invoke immediately or cache results

A method reference is a way to provide behavior conforming to a functional interface. It does not tell Java to execute the method immediately or automatically memoize its return value after the first call.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger counter = new AtomicInteger();

Supplier<Integer> nextNumber = counter::incrementAndGet;

System.out.println(nextNumber.get()); // 1
System.out.println(nextNumber.get()); // 2
~~~

**counter::incrementAndGet** is created once, yet every **get()** still calls the method, increments the counter, and returns the new value.

Do not use **==** between two functional interface instances to infer that method references are shared or cached. The identity of the object representing a lambda or method reference is an implementation detail irrelevant to the application contract; rely on the results and behavior promised by the API.

## 16. Exceptions and functional interface compatibility

A method reference must be compatible with the functional interface signature, including **checked exception** constraints.

For example, **Files.readString(Path)** can throw **IOException**. Because **Function<Path, String>.apply(Path)** does not declare this checked exception, it cannot be assigned directly:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// Function<Path, String> reader = Files::readString;
// Invalid because checked IOException is not declared by Function.apply.
~~~

If an API genuinely needs an operation with checked exceptions, define a matching functional interface:

~~~java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface TextReader {
    String read(Path path) throws IOException;
}
~~~

You can then reference the method:

~~~java
TextReader reader = java.nio.file.Files::readString;
~~~

When calling **reader.read(path)**, the caller must handle or declare **IOException**.

If you must adapt to an API accepting only **Function<Path, String>**, decide intentionally how to translate the checked exception (for instance, handling it at the boundary or converting it into an unchecked exception with appropriate semantics). Never use a method reference to mask error handling.

## 17. Using method references in Streams and collections

Method references appear frequently in Stream pipelines, though they are not limited to Streams.

### `map`: transforming elements

~~~java
import java.util.List;

List<String> names = List.of("  Lan  ", " Minh ", "An");

List<String> cleaned = names.stream()
        .map(String::strip)
        .toList();

System.out.println(cleaned); // [Lan, Minh, An]
~~~

**String::strip** takes a String as its receiver and returns the stripped String per the method's contract. **Stream.toList()** produces an unmodifiable list according to the API contract.

### `filter`: keeping elements matching a condition

~~~java
List<String> values = List.of("Java", "", "API");

List<String> nonBlank = values.stream()
        .filter(java.util.function.Predicate.not(String::isBlank))
        .toList();

System.out.println(nonBlank); // [Java, API]
~~~

**String::isBlank** matches **Predicate<String>**, and **Predicate.not(...)** negates the condition.

### `forEach`: processing each element

~~~java
List<String> values = List.of("A", "B", "C");

values.forEach(System.out::println);
~~~

**System.out::println** matches **Consumer<String>**. In production code, avoid assuming unguaranteed execution order or side-effect timing when switching to parallel streams; pick APIs aligned with your ordering requirements.

### `sorted`: comparators and accessor methods

~~~java
import java.util.Comparator;
import java.util.List;

record Product(String name, int price) {}

List<Product> products = List.of(
        new Product("Book", 300),
        new Product("Pen", 50),
        new Product("Notebook", 120)
);

List<Product> byPrice = products.stream()
        .sorted(Comparator.comparingInt(Product::price))
        .toList();

byPrice.forEach(product ->
        System.out.println(product.name() + ": " + product.price()));
~~~

Output:

~~~text
Pen: 50
Notebook: 120
Book: 300
~~~

**Product::price** is an unbound instance method reference to the record accessor. **Comparator.comparingInt(...)** expects **ToIntFunction<Product>**, so Java passes each Product as the receiver and retrieves the `int` from **price()** without boxing the int key inside the comparator.

### Method references outside Streams

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> values = new ArrayList<>(List.of(" java ", " api "));

values.replaceAll(String::strip);

System.out.println(values); // [java, api]
~~~

**List.replaceAll(UnaryOperator<E>)** accepts a function transforming each element in a mutable list. **String::strip** is a concise choice because the method directly expresses the operation.

## 18. When is a lambda easier to understand than a method reference?

A method reference works best when the lambda **simply forwards its arguments** to a matching method or constructor without adding further meaning. Example:

~~~java
Function<String, Integer> size = String::length;
~~~

However, a lambda is often clearer in these cases:

**Additional conditional logic:**

~~~java
java.util.function.Predicate<String> valid =
        text -> text != null && !text.isBlank();
~~~

No single method reference to **String::isBlank** can replace this entire null-safe logic.

**Passing a specific fixed argument:**

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> normalizeCase =
        text -> text.toLowerCase(Locale.ROOT);
~~~

**String::toLowerCase** does not pass **Locale.ROOT**; the zero-argument overload uses the default locale per its contract. A lambda is the clear way to supply the locale argument in the call.

**Expressing multiple steps and error handling:**

~~~java
Function<String, Integer> parsePositive = text -> {
    int number = Integer.parseInt(text.strip());

    if (number <= 0) {
        throw new IllegalArgumentException("Number must be positive");
    }

    return number;
};
~~~

Trying to force multi-step logic into chained method references is often impossible directly and makes the API harder to read.

**Ambiguous method references:** if multiple overloads match equally, a lambda with explicit parameter types or an intermediate variable helps both developers and the compiler identify the intended target.

Guiding principle: **prefer the form that expresses the right meaning with the least mental overhead**, not the fewest characters.

## 19. Common errors

| Symptom | Cause | Fix |
|---|---|---|
| **var f = String::length** fails to compile | Missing functional interface target type | Declare **Function<String, Integer>** or **ToIntFunction<String>** |
| Assigning **String::length** to **Supplier<Integer>** fails | Unbound reference requires a receiver parameter | Use **Function<String, Integer>** or **word::length** with Supplier |
| Reference to overloaded method is ambiguous | Target type lacks information or target API has multiple matching overloads | Specify a clear functional interface, or use a lambda when needed |
| Bound reference throws **NullPointerException** immediately | Receiver expression is null when creating the reference | Check receiver beforehand; use a lambda if deferred evaluation is intended |
| Using **Type::new** but constructor does not match | Parameter count/types do not match the functional method | Choose a matching target type or write a matching constructor |
| Expecting **ClassName::new** to allocate immediately | Constructor reference only provides creation behavior | Call **get()**, **apply()**, or the relevant functional method |
| Using **Function<Path, String>** for **Files::readString** | Incompatible checked exception | Use an interface with **throws IOException** or an error-handling adapter |
| Using **String[]::new** where Supplier<String[]> is expected | Array constructor requires an int length parameter | Use **IntFunction<String[]>** |
| Trying **new List<String>[...]** | Generic arrays with non-reifiable elements are prohibited | Use **List<List<String>>** or a type-safe alternative |
| Using a method reference that hides business transformation | Referenced method does not perform all required steps | Use a lambda with explicit logic |
| Assuming a reference invokes the method only once | Method references do not automatically memoize results | Distinguish creating the reference from invoking the functional method |
| Using **String::toLowerCase** when locale-neutral behavior is required | Fails to pass Locale explicitly | Use the lambda **s -> s.toLowerCase(Locale.ROOT)** |
| Passing callback mutating a collection without considering concurrency | A reference does not make external objects thread-safe | Design synchronization and side effects per actual contract |

## 20. Comprehensive example: order processing with method and constructor references

The following example can be saved as **ReferenceDemo.java**. It combines:

- **Constructor reference** to create records from input data.
- **Static method reference** to parse strings into numbers.
- **Unbound instance method reference** to access record components and transform Strings.
- **Bound instance method reference** for a printing callback.
- **Array constructor reference** to convert a Stream into an array.
- **Comparator.comparingInt(...)** with a primitive accessor.
- Logic requiring a fixed argument kept as a lambda when a method reference cannot express it directly.

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.function.BiFunction;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntFunction;
import java.util.function.ToIntFunction;

public class ReferenceDemo {
    record OrderLine(String sku, int quantity) {}

    public static void main(String[] args) {
        // Constructor reference: creates an OrderLine from two arguments.
        BiFunction<String, Integer, OrderLine> newLine = OrderLine::new;

        // Static method reference: parses quantity from String.
        Function<String, Integer> parseQuantity = Integer::parseInt;

        // Unbound instance method reference: cleans up string whitespace.
        Function<String, String> strip = String::strip;

        List<OrderLine> lines = List.of(
                newLine.apply(strip.apply("  BOOK-01  "),
                        parseQuantity.apply("3")),
                newLine.apply(strip.apply(" PEN-02 "),
                        parseQuantity.apply("5")),
                newLine.apply(strip.apply(" NOTE-03 "),
                        parseQuantity.apply("2"))
        );

        // Record accessor as an unbound method reference.
        ToIntFunction<OrderLine> quantity = OrderLine::quantity;

        int totalItems = lines.stream()
                .mapToInt(quantity)
                .sum();

        // Sort by quantity, leaving the original list unchanged.
        List<OrderLine> sorted = lines.stream()
                .sorted(Comparator.comparingInt(OrderLine::quantity))
                .toList();

        // Bound instance method reference: callback printing to console.
        Consumer<OrderLine> printLine = System.out::println;
        sorted.forEach(printLine);

        // Array constructor reference.
        IntFunction<OrderLine[]> arrayFactory = OrderLine[]::new;
        OrderLine[] array = sorted.stream().toArray(arrayFactory);

        // Lambda fits when a fixed Locale argument is required.
        Function<String, String> uppercase =
                text -> text.toUpperCase(Locale.ROOT);

        List<String> normalizedSkus = Arrays.stream(array)
                .map(OrderLine::sku)
                .map(uppercase)
                .toList();

        System.out.println("Total items: " + totalItems);
        System.out.println("Array size: " + array.length);
        System.out.println(normalizedSkus);
    }
}
~~~

Output:

~~~text
OrderLine[sku=NOTE-03, quantity=2]
OrderLine[sku=BOOK-01, quantity=3]
OrderLine[sku=PEN-02, quantity=5]
Total items: 10
Array size: 3
[NOTE-03, BOOK-01, PEN-02]
~~~

Explanation:

1. **OrderLine::new** maps to the canonical constructor **OrderLine(String, int)**. The **Integer** quantity from **BiFunction** is unboxed to **int** as needed.
2. **Integer::parseInt** is a static reference returning an integer parsed from the string; if the content is invalid, it can throw **NumberFormatException**.
3. **String::strip** is an unbound reference: the input string becomes the receiver of **strip()**.
4. **OrderLine::quantity** is used with **ToIntFunction<OrderLine>**, returning `int` and avoiding boxing for summing and key comparison.
5. **System.out::println** is a bound reference on the existing **PrintStream** object. Each **OrderLine** value is printed via the matching overload.
6. **OrderLine[]::new** receives the array size supplied by the Stream and allocates an array of the proper type.
7. Uppercasing uses a lambda to pass **Locale.ROOT**, because no single simple reference simultaneously takes the input String and binds the locale argument.

This is an in-memory data-processing example without persistence, non-console I/O, or transactions. In production software, validate inputs, error boundaries, and immutability according to business requirements.

## 21. Checklist before using `::`

- Is there a clear **functional interface** at the use site?
- Does the referenced method have the exact **parameter count, parameter types, and return type** compatible with the functional method?
- Is this a **static method**, **bound instance method**, or **unbound instance method**?
- With **ReferenceType::instanceMethod**, is the first argument genuinely the receiver?
- With **expression::method**, could the receiver be null, and does evaluating it have side effects?
- Is the constructor reference selected by the right **Supplier**, **Function**, or **BiFunction** signature?
- When creating an array, are you using **ElementType[]::new** with a matching **IntFunction<ElementType[]>**?
- Does the method have overloads that make the call hard to understand or ambiguous?
- Are checked exceptions declared or handled by the functional interface contract?
- If extra transformations, conditions, locale arguments, or error handling are needed, would a lambda express it more clearly?
- Are you mistakenly assuming a method reference runs immediately, caches results, or makes external objects thread-safe?
- Do the examples and APIs use current Java features while avoiding reliance on unguaranteed implementation details?

## Conclusion

A **method reference** lets you use an existing method as the implementation of a functional interface, via **TypeName::staticMethod**, **expression::instanceMethod**, **ReferenceType::instanceMethod**, or **super::method** in valid contexts. A **constructor reference** uses **ClassName::new** to supply object creation behavior; an **array constructor reference** uses **ElementType[]::new** to supply array allocation with a caller-specified length.

To accurately predict behavior in Java 27, always examine the **target type**, how receivers and parameters map, overload selection rules, bound receiver evaluation timing, and exception constraints. A method reference is a strong choice when it directly expresses an existing call; when multiple steps or explicit business rules are involved, **a lambda remains the right choice**.
