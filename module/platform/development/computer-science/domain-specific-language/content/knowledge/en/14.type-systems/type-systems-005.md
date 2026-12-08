# Type Parameterization and Generics in Type Systems

A Domain-Specific Language (DSL) often has to work with many kinds of data: numbers, strings, dates and times, currencies, domain objects, lists, and results of computations. If every data type required a separate structure or function, the system would have extensive code duplication and be hard to extend. Conversely, if an overly general type were used for every value, the system would lose type-checking capability and might detect errors too late.

**Type parameterization** allows a type or component to be defined with one or more type parameters. When using it, the author supplies concrete types for those parameters. **Generics** are the common mechanism for declaring and using types or functions that have type parameters.

For example, instead of creating separate list types for integers, strings, and customers, we can define a general list type:

~~~java
List<Integer> numbers;
List<String> names;
List<Customer> customers;
~~~

In all three cases, the List structure is reused; the argument in angle brackets specifies the element type. This mechanism increases reusability, preserves type information, and helps detect errors before the program runs.

In a DSL, parameterization can appear in data types, expressions, functions, converters, AST nodes, schemas, or execution components. Designing generics requires balancing reusability with type-system complexity. A DSL does not have to support every generic feature of a general-purpose programming language; it should only provide the level of parameterization suited to its domain and users.

## 1. What Are Parameterized Types and Generics?

### 1.1. Regular Types

A regular type describes a set of values and the valid operations on those values. For example:

~~~text
Integer
String
Boolean
Customer
Order
~~~

If there is an Order type, the system can define properties such as order ID, total amount, and status. The Customer type describes a customer and related properties.

A regular type typically fixes the structure and data types of its internal components. When the same structure is needed for multiple element types, without generics the development team might have to create many nearly identical types.

### 1.2. Type Parameters

A **type parameter** is a placeholder name representing a type not yet specified at declaration time. For example:

~~~text
List<T>
~~~

T is a type parameter. When using List<Integer>, T is replaced by Integer; when using List<Customer>, T is replaced by Customer.

This can be visualized as:

~~~text
Generic declaration: List<T>
                         |
             +-----------+-----------+
             |                       |
             v                       v
      List<Integer>           List<Customer>
          T = Integer              T = Customer
~~~

Type parameters are often named with uppercase letters or meaningful names such as T, E, K, V, R. This is merely a naming convention; semantics are determined by the parameter's position and its constraints.

### 1.3. Generic Declarations and Parameterized Types

We should distinguish:

| Concept | Meaning | Example |
|---|---|---|
| Generic declaration | Defines a structure with type parameters | List<T> |
| Type parameter | Type variable used in the declaration | T |
| Type argument | Concrete type passed into a parameter | Integer |
| Parameterized type | A generic type after supplying type arguments | List<Integer> |
| Raw type | Using a generic while omitting type arguments in Java | List |

A generic declaration is a template. A parameterized type is a usage of that template with concrete types.

### 1.4. Generics Are Not Dynamic Types

Generics do not mean a variable can arbitrarily accept any type. For example, List<Integer> describes a list of Integer elements. The type system can prevent adding a String to that list.

~~~java
List<Integer> scores = new ArrayList<>();
scores.add(95);
scores.add(88);
// scores.add("excellent"); // compile-time type error
~~~

This differs from a list holding Object without specific constraints. Generics preserve element type information and check usage.

## 2. Why Is Parameterization Needed?

### 2.1. Reusing Structures

A data structure such as a list, set, key-value pair, or result can be used with many data types.

Without generics, a team might have to create:

~~~text
IntegerList
StringList
CustomerList
OrderList
~~~

These types often repeat the same logic for adding, removing, searching, and iterating elements. Generics allow a single definition:

~~~text
List<T>
~~~

and varying the element type as needed.

### 2.2. Preserving Type Information

A general API might return Object, forcing the caller to cast:

~~~java
Object value = values.get(0);
Customer customer = (Customer) value;
~~~

With generics:

~~~java
Customer customer = customers.get(0);
~~~

The element type is preserved in the API signature. The compiler can check assignments and method calls, reducing manual casts and `ClassCastException` errors.

### 2.3. Expressing Relationships Between Types

Generics do not just describe a single element type. They can also express relationships between inputs and outputs.

For example, a conversion function can take T and return R:

~~~java
R map(T value, Function<T, R> converter)
~~~

The signature indicates that the result type depends on the converter's output type. As a result, the type system can preserve this relationship across multiple calls without casting.

### 2.4. Reusing Algorithms

A search, sort, map, or validation algorithm can operate on many types, provided those types support the operations the algorithm needs.

For example, an algorithm finding the maximum value needs to know how to compare two elements. The type parameter can be bounded by a comparable interface rather than requiring every object to share one concrete type.

### 2.5. Early Error Checking

Generics move certain errors from runtime to analysis or compile time. If a function requires List<Customer>, passing List<Order> can be rejected before the program executes.

This is especially useful in DSLs with nested expressions or multi-step data transformations. The type system can catch incompatibilities right at the call site.

## 3. Declaring Generic Types

### 3.1. Generic Classes

In Java, a class can declare type parameters:

~~~java
public class Box<T> {
    private T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public void set(T value) {
        this.value = value;
    }
}
~~~

Box<T> can hold a value of type T. When instantiating:

~~~java
Box<String> title = new Box<>("DSL");
Box<Integer> count = new Box<>(3);
~~~

In Box<String>, T is String. In Box<Integer>, T is Integer.

### 3.2. Generic Interfaces

Interfaces can also be parameterized:

~~~java
public interface Repository<T, ID> {
    T findById(ID id);
    void save(T entity);
    void deleteById(ID id);
}
~~~

Repository<T, ID> describes a repository for entity type T and identifier type ID.

A concrete implementation:

~~~java
public final class CustomerRepository
        implements Repository<Customer, Long> {

    @Override
    public Customer findById(Long id) {
        // Find customer by identifier
        return null;
    }

    @Override
    public void save(Customer entity) {
        // Save customer
    }

    @Override
    public void deleteById(Long id) {
        // Delete by identifier
    }
}
~~~

Interfaces enable contract reuse without forcing every domain to use the same entity type or the same ID type.

### 3.3. Multiple Type Parameters

A generic can have multiple parameters:

~~~java
public record Pair<K, V>(K key, V value) {}
~~~

Pair<String, Integer> has a String key and an Integer value.

A result type can use two parameters:

~~~text
Result<T, E>
~~~

Here T is the data type on success, and E is the error type. One way of modeling it can have two branches: Success<T> and Failure<E>.

### 3.4. Type Parameters in Fields and Methods

In a generic class, type parameters can be used for:

- Data fields.
- Method parameters and return types.
- Element types in lists.
- Objects created or passed to other components.
- Types of an implemented interface.

Every usage site of T must obey the constraints imposed by the generic declaration.

### 3.5. Type Parameter Naming Conventions

Common conventions:

| Name | Common Meaning |
|---|---|
| T | Type, a general type |
| E | Element, element of a collection |
| K | Key |
| V | Value |
| R | Result or Return type |
| ID | Identifier type |

For complex generics, meaningful names can be more readable than single letters. What matters is that names do not obscure the parameter's role and are used consistently.

## 4. Generic Methods and Generic Functions

### 4.1. Methods with Their Own Type Parameters

A method can declare type parameters independent of the class's type parameters:

~~~java
public static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("List is empty");
    }
    return values.get(0);
}
~~~

The `<T>` notation before the return type indicates the method declares type parameter T. When calling:

~~~java
String name = first(List.of("Lan", "Minh"));
Integer score = first(List.of(90, 85));
~~~

The compiler infers T from the arguments and usage context.

### 4.2. Generic Functions in a DSL

A DSL can allow declaring generic functions:

~~~text
function first<T>(items: List<T>): T {
    return items[0]
}
~~~

The function takes a list of elements of type T and returns an element of the same type T. When calling:

~~~text
first<Integer>(scores)
first<Customer>(customers)
~~~

Type arguments can be written explicitly. A DSL may also support type inference so users only need to write:

~~~text
first(scores)
~~~

In that case, the type checker determines T based on the type of scores.

### 4.3. Transformation Functions Between Two Types

A transformation function typically has two type parameters:

~~~java
public static <T, R> List<R> map(
        List<T> source,
        Function<T, R> converter) {
    List<R> result = new ArrayList<>();
    for (T item : source) {
        result.add(converter.apply(item));
    }
    return result;
}
~~~

Example:

~~~java
List<String> names = List.of("Lan", "Minh");
List<Integer> lengths = map(names, String::length);
~~~

Here T is String and R is Integer. The signature expresses the relationship between the source list, conversion function, and result list.

### 4.4. Generic Methods in Non-Generic Classes

A class does not need type parameters to contain generic methods:

~~~java
public class TypeUtilities {
    public static <T> T identity(T value) {
        return value;
    }
}
~~~

The type parameter belongs to the method, not the class. Each call can infer a different T.

## 5. Type Parameter Bounds

### 5.1. Why Are Bounds Needed?

A generic function may need to perform operations on T. However, if T can be any type, the system cannot know whether T supports that operation.

For example, an algorithm finding the maximum element needs to compare two elements. Not every type has a natural ordering comparison.

A **type bound** or **constraint** describes the conditions that a type argument must satisfy.

### 5.2. Upper Bounds

In Java, an upper bound restricts the type argument to be a subtype of a specified class or interface:

~~~java
public static <T extends Number> double sumAsDouble(
        List<T> values) {
    double total = 0;
    for (T value : values) {
        total += value.doubleValue();
    }
    return total;
}
~~~

T extends Number permits calling doubleValue() because every accepted type T inherits from Number.

In Java, the extends keyword is used for both classes and interfaces when declaring bounds.

### 5.3. Multiple Bounds

A type parameter can be bounded by multiple types:

~~~java
public static <T extends Number & Comparable<T>> T max(
        T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

T must both be a Number and implement Comparable<T>. In Java syntax, if there is a superclass, it must come first, followed by interfaces.

### 5.4. Bounds Relating Parameters

Bounds can describe relationships between multiple type parameters:

~~~java
public static <T, R> R convert(
        T source,
        Function<? super T, ? extends R> converter) {
    return converter.apply(source);
}
~~~

Here the type of converter relates to T and R. The type checker must ensure the passed value can be accepted by the function and the result can be assigned to type R.

### 5.5. Constraints in a DSL Type System

A DSL can use its own constraint syntax:

~~~text
function maximum<T where T supports Comparable<T>>(
    values: List<T>
): T
~~~

This means T must support comparison with another value of type T. The illustrative syntax is not a universal standard; the DSL must clearly define the meaning of supports, how it is checked, and error messages when a type does not satisfy it.

Constraints can be based on:

- Inheriting or implementing an interface.
- Having a set of methods or properties.
- Supporting a specific operation.
- Being convertible to another type.
- Satisfying a type condition between parameters.

Not every business requirement should be turned into a type bound. A condition like "verified customer" is usually a runtime value or permission check, not a property of the Customer type in general.

## 6. Wildcards and Variance in Java

### 6.1. What Is a Wildcard?

A wildcard (`?`) represents an unknown type at a generic usage site. It is often used to write more flexible APIs without naming a type parameter.

Example:

~~~java
List<?> values;
~~~

List<?> is a list of an unknown element type. Elements can be read as Object, but an arbitrary value other than null cannot be added because the compiler does not know the list's actual type.

### 6.2. Upper-Bounded Wildcards

~~~java
List<? extends Number> numbers;
~~~

The element type of the list is some subtype of Number. Elements can be read as Number:

~~~java
Number value = numbers.get(0);
~~~

However, an arbitrary Integer cannot be added because the actual list might be List<Double>.

### 6.3. Lower-Bounded Wildcards

~~~java
List<? super Integer> destinations;
~~~

The element type is Integer or a supertype of Integer, such as Number or Object. An Integer can be added:

~~~java
destinations.add(10);
~~~

When reading, the only general safe type is Object because the list could have been declared with element type Object.

### 6.4. The PECS Rule

A commonly used mnemonic is PECS:

- **Producer Extends:** if the structure mainly supplies values to read, use extends.
- **Consumer Super:** if the structure mainly receives values to write, use super.

Example:

~~~java
public static double sum(List<? extends Number> values) {
    double total = 0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total;
}

public static void addDefaults(
        List<? super Integer> destination) {
    destination.add(10);
    destination.add(20);
}
~~~

PECS is an API design guideline, not a substitute for understanding actual types. For APIs that both read and write, consider using a named type parameter or splitting into separate methods.

### 6.5. Invariance of Generics in Java

In Java, even though Integer is a subtype of Number, List<Integer> is not a subtype of List<Number>.

~~~java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // invalid
~~~

If that assignment were allowed, the recipient could add a Double into a list originally containing only Integers. Thus, generic classes in Java are invariant in their type parameters unless wildcards are used to express appropriate read/write relationships.

### 6.6. Variance in General

In type systems, variance describes how subtype relationships between type arguments affect subtype relationships between generic types.

| Kind | Meaning | General Description |
|---|---|---|
| Covariance | Preserves subtype direction | If A is a subtype of B, Container<A> can be a subtype of Container<B> |
| Contravariance | Reverses subtype direction | If A is a subtype of B, Consumer<B> can be a subtype of Consumer<A> |
| Invariance | No subtype relation inferred | Container<A> and Container<B> are not directly substitutable |

Java expresses variance mainly through use-site wildcards. Some other languages allow declaring variance directly on the class or interface type parameter.

## 7. Generics and the DSL Type System

### 7.1. Parameterizing Domain Types

A DSL can define general collection types:

~~~text
List<T>
Set<T>
Map<K, V>
Optional<T>
~~~

These types can be used with domain types:

~~~text
List<Order>
Map<CustomerId, Customer>
Optional<Payment>
~~~

The type checker must know the number of type parameters, their positions, and applicable constraints.

### 7.2. Generic Expressions

An expression node can carry its result type:

~~~text
Expression<T>
~~~

An integer literal has type Expression<Integer>; a customer reference has type Expression<Customer>. A comparison node can take two compatible expressions and return Expression<Boolean>.

Example:

~~~text
greaterThan<T>(
    left: Expression<T>,
    right: Expression<T>
): Expression<Boolean>
~~~

This function requires both sides to have the same type T. If the DSL allows comparing different types, a clear conversion rule or type relationship is needed.

### 7.3. Generic Functions in a Rule Engine

A rule engine can define general transformation functions:

~~~text
map<T, R>(
    values: List<T>,
    transform: Function<T, R>
): List<R>
~~~

When applied:

~~~text
map<Order, Money>(orders, order -> order.total)
~~~

The result is List<Money>. If type inference is capable enough, users can omit the explicit type arguments.

### 7.4. Generics for Results and Errors

A DSL calling services may need to represent success or failure:

~~~text
Result<T, E>
~~~

Examples:

~~~text
Result<Customer, LookupError>
Result<Payment, PaymentError>
~~~

This type preserves both the success data type and the error type. It also makes the author aware of handling both branches instead of relying on an unexplained null value.

### 7.5. Generics for Schemas and AST Nodes

In the DSL implementation, generics can help retain node data types:

~~~java
public interface Expression<T> {
    T evaluate(EvaluationContext context);
}
~~~

A literal:

~~~java
public final class LiteralExpression<T> implements Expression<T> {
    private final T value;

    public LiteralExpression(T value) {
        this.value = value;
    }

    @Override
    public T evaluate(EvaluationContext context) {
        return value;
    }
}
~~~

Expression<Integer> can be used where an integer expression is required; Expression<Boolean> can be used as a condition. This design puts some type guarantees into the AST structure and reduces casts in the interpreter.

However, when the AST is constructed dynamically from text, the parser still needs a semantic analyzer to determine types. Generics in Java source code do not automatically prove that the user's DSL content is valid.

## 8. Type Inference

### 8.1. Concept

Type inference is the process where the system automatically determines type arguments based on context, function arguments, expression types, or constraints.

Java example:

~~~java
List<String> names = List.of("Lan", "Minh");
~~~

The compiler can infer the element type is String from the target context.

A generic method call:

~~~java
String firstName = first(names);
~~~

The compiler can infer T is String.

### 8.2. Inference from Arguments

With the function:

~~~text
function identity<T>(value: T): T
~~~

When called:

~~~text
identity("hello")
~~~

The type checker infers T is String from the argument's type.

### 8.3. Inference from Multiple Arguments

With the function:

~~~text
function choose<T>(left: T, right: T): T
~~~

If one argument is Integer and the other is Decimal, the type system must determine whether a suitable common type exists. Depending on rules, it may infer Number, Decimal, or reject because no implicit conversion is allowed.

Type inference should not automatically convert data in a way that loses precision or changes domain meaning.

### 8.4. Inference from Return Type and Context

Some type systems also use the target type to infer generic parameters. For example:

~~~text
let result: List<Customer> = emptyList()
~~~

Context indicates the element type needs to be Customer even though the call has no arguments providing that information.

If multiple solutions satisfy the constraints, the type system needs a clear selection rule or requires the user to write explicit types.

### 8.5. When Are Explicit Types Needed?

Explicit types are useful when:

- Inference lacks sufficient information.
- Multiple common types could be chosen.
- Clarifying intent for readers.
- Selecting a specific overload or generic branch.
- A conversion could cause data loss.

A DSL should support both inference and explicit type annotations at important positions.

## 9. Limitations and Challenges of Generics

### 9.1. Signature Complexity

A signature with many parameters and bounds can be hard to read:

~~~java
<T extends Comparable<? super T>, R extends Serializable>
Map<R, List<T>> transform(...)
~~~

Generics express type relationships accurately but can also make APIs hard to understand. Use meaningful parameter names, split complex methods, and avoid adding unnecessary bounds.

### 9.2. Ambiguous Type Inference

When there are multiple overloads, multiple bounds, or complex common types, the compiler may fail to infer. Users must write explicit types or change how the expression is written.

The DSL needs error messages clearly stating which type parameter is undetermined and which constraints conflict.

### 9.3. Compatibility with Dynamic Types

Some DSLs allow variables whose types are determined at runtime or data without a fixed schema. In such cases, static generics can be hard to apply fully.

Dynamic types can be used at data ingestion boundaries, then validated and converted to known types before executing domain operations.

### 9.4. Overhead for Compiler and Type Checker

Generics increase the work of the type analyzer: substituting parameters, solving constraints, inferring, checking subtypes, and detecting type recursion.

For a small DSL, the system may only need simple generics and a limited number of bounds. Advanced features should be added only when real needs and adequate diagnostics exist.

### 9.5. Type Erasure in Java

Java uses type erasure for generics. Type parameter information is mainly checked at compile time and erased or replaced by bounds in bytecode.

For example, List<String> and List<Integer> both use the same runtime class List. Therefore:

~~~java
List<String> names = new ArrayList<>();
List<Integer> scores = new ArrayList<>();
~~~

At runtime, normal checks cannot be used like:

~~~java
// if (value instanceof List<String>) { ... }
~~~

because type arguments are not fully retained for checking in that way.

Erasure maintains compatibility with older Java code but imposes several limitations:

- Cannot directly instantiate an object of T using `new T()`.
- Cannot generically create an array of element type T.
- Cannot overload solely based on List<String> and List<Integer> because their erased signatures collide.
- Cannot check `instanceof` against a concrete parameterized type like List<String>.

### 9.6. Raw Types and Unchecked Operations

Java still permits raw types for compatibility with legacy code:

~~~java
List values = new ArrayList();
values.add("hello");
values.add(42);
~~~

Raw types discard type information. When retrieving elements, callers may have to cast and risk runtime errors. The compiler typically emits unchecked warnings to indicate that type guarantees have been weakened.

In new code, full generic types should be used and unchecked warnings handled at controlled boundaries.

### 9.7. Generics and Primitive Types in Java

Java generics use reference types, so `List<int>` cannot be written directly. Wrappers such as Integer, Long, or Double must be used.

~~~java
List<Integer> scores = new ArrayList<>();
~~~

Boxing and unboxing can incur overhead or cause `NullPointerException` when unboxing a null value. For large datasets, specialized primitive collections can be considered if performance requires it.

## 10. Reified Generics and Erased Generics

### 10.1. Erased Generics

With erased generics, type parameter information is not fully retained at runtime. Java is a common example.

Advantages:

- Compatible with older runtime models.
- No need to generate a separate runtime class for every type argument.
- Reduces some runtime generic implementation overhead.

The limitation is that the runtime cannot directly inspect every type argument, and some operations require type tokens or extra metadata.

### 10.2. Reified Generics

With reified generics, type parameter information is retained at runtime to the extent specified by the language. This can support runtime type checks or operations based on type arguments.

Different languages and mechanisms support reification in different ways. Do not assume every language with generics retains full type information at runtime.

### 10.3. Type Tokens and Metadata

In Java, when type parameter information is needed at runtime, an object representing the type such as Type or a dedicated token class can be used. Some libraries use an anonymous subclass to capture generic type metadata.

Conceptual example:

~~~java
TypeToken<List<String>> token = new TypeToken<>() {};
~~~

This is a library technique, not a feature that changes Java's type erasure. It simply provides type metadata that libraries can read.

## 11. Generics, Subtyping, and the Substitution Principle

### 11.1. Subtype Relationships

If Dog is a subtype of Animal, a Dog object can be used where Animal is required:

~~~java
Animal pet = new Dog();
~~~

However, with invariant generics in Java:

~~~java
List<Dog> dogs = new ArrayList<>();
// List<Animal> animals = dogs; // invalid
~~~

If allowed, the recipient could add a Cat to a list meant only for Dogs. That breaks type safety.

### 11.2. Producers and Consumers

A generic type can produce T values for users to read, consume T values for users to write, or do both.

- Producers that only return T data can usually use covariance.
- Consumers that only accept T data can usually use contravariance.
- Components that both read and write usually require invariance or a different API design.

In Java, wildcards help describe these positions:

~~~java
void readAnimals(List<? extends Animal> source)
void addDogs(List<? super Dog> destination)
~~~

### 11.3. Variance Declarations in Other Languages

Some languages allow declaring variance directly on an interface or class type parameter. For instance, an interface that only produces T can be declared covariant.

When designing a DSL, decide between declaration-site or use-site variance. Declaration-site variance can make APIs cleaner, but the type checker must ensure type parameters are used only in valid positions.

## 12. Generics in DSL Models and APIs

### 12.1. Collection Types

DSLs often need collection types:

~~~text
List<T>
Set<T>
Map<K, V>
Sequence<T>
~~~

Each type must define:

- Number and role of type parameters.
- Whether element ordering is preserved.
- Whether duplicate elements are permitted.
- Whether key types require hashing or equality.
- Whether operations mutate the collection.

Do not merely name a generic without defining collection semantics.

### 12.2. Optional and Result

An Optional<T> type represents a value that may be absent. Result<T, E> represents a result that can succeed or fail.

~~~text
Optional<Customer>
Result<Payment, PaymentError>
~~~

These types clarify possibilities in API contracts. They avoid using null for multiple distinct meanings such as "no data," "not found," and "processing error."

### 12.3. Function Types

A DSL can represent function types:

~~~text
Function<T, R>
Predicate<T>
Comparator<T>
~~~

Function<T, R> takes T and returns R; Predicate<T> takes T and returns Boolean; Comparator<T> compares two T values according to a rule.

These function types support higher-order functions such as map, filter, and sort.

### 12.4. Generic Types for Expressions

When a DSL has a type-safe AST, Expression<T> describes an expression producing a value of type T.

~~~text
Expression<Integer>
Expression<Money>
Expression<Boolean>
~~~

An arithmetic operator can accept Expression<Number> according to typing rules defined by the DSL. A condition in a rule engine typically requires Expression<Boolean>.

The type checker can detect using Expression<Money> in a position requiring Boolean before execution.

### 12.5. Generics for Adapters and Providers

An adapter can be defined in terms of input and output data types:

~~~text
Adapter<Request, Response>
Converter<Source, Target>
Repository<Entity, Id>
~~~

This allows different modules to implement the same contract while preserving concrete domain types.

### 12.6. Generics and Dynamic Schemas

If the DSL supports externally loaded schemas, type parameters may be determined at compile time or when loading the schema. Decisions needed:

- Are types fixed per program?
- Can the schema change between two executions?
- Do compiled programs need re-checking when the schema changes?
- Are type arguments stored in documents or only in memory?

If types depend on dynamic schemas, the runtime needs a way to verify that the actual schema still matches the types the program was checked against.

## 13. Type Inference and Generics in a DSL Compiler

### 13.1. General Steps

A type checker supporting generics typically needs to:

1. Collect type parameters and bounds from declarations.
2. Analyze types of actual arguments.
3. Generate constraints between type parameters and known types.
4. Solve constraints to find suitable types.
5. Check bounds and subtype relationships.
6. Substitute type parameters with solutions in the result type.
7. Report errors if no solution exists or multiple unresolvable solutions exist.

Example:

~~~text
function identity<T>(value: T): T
identity(42)
~~~

The type checker creates constraint T = Integer and infers result Integer.

### 13.2. Unification

Unification is a technique for finding substitutions for type variables to make two type expressions compatible.

For example, with:

~~~text
List<T> = List<String>
~~~

the simple solution is T = String.

With nested types:

~~~text
Map<String, List<T>> = Map<String, List<Customer>>
~~~

the system can infer T = Customer by comparing corresponding structures.

A simple DSL can use basic unification. If it supports subtyping, variance, overloading, and recursive generics, the inference algorithm becomes more complex.

### 13.3. Subtype Constraints

Two types do not always need to be equal. A call may require an argument type to be a subtype of a bound:

~~~text
T <: Number
~~~

This notation reads T is a subtype of Number. The type checker must solve subtype relationships alongside equality or conversion constraints.

### 13.4. Inference Failure

For example, the function:

~~~text
function sameType<T>(left: T, right: T): T
~~~

is called with Integer and Customer. If the two types have no permitted common type or valid conversion, inference must fail.

A good message should state:

- The type parameter being inferred.
- The types collected from each argument.
- Conflicting constraints.
- How to fix it, such as an explicit conversion or using a common type.

### 13.5. Limiting Inference for Comprehensibility

More powerful inference can make syntax shorter, but also makes errors harder to explain. A user-oriented DSL can restrict inference to predictable cases and require explicit type declarations at important boundaries.

## 14. Higher-Kinded Types and Higher Levels of Abstraction

### 14.1. Type Constructors

A generic type such as List<T> can be viewed as a type constructor: it takes a type T and produces a new type List<T>.

Similarly:

~~~text
Optional<T>
Result<T, E>
Map<K, V>
~~~

### 14.2. Parameterizing Over Type Constructors

In some advanced type systems, a parameter can represent a type constructor rather than just a concrete type. This is the idea of higher-kinded types.

Conceptual example:

~~~text
Functor<F>
  map<A, B>(value: F<A>, transform: Function<A, B>): F<B>
~~~

F is a constructor taking one type parameter. List, Optional, or another container type can provide the matching structure if it satisfies the contract.

### 14.3. When Are They Needed?

Higher-kinded types help abstract common operations across multiple kinds of containers. However, they make the type system and error messages more complex.

An ordinary business DSL usually does not need this feature. Consider it only when the domain or foundational library genuinely has shared operations over multiple type constructors and the development team can maintain the corresponding tooling.

## 15. Generics and Type Recursion

### 15.1. Recursive Structures

A type can contain values of the same type or a related generic type:

~~~text
Tree<T>
  Leaf(value: T)
  Branch(left: Tree<T>, right: Tree<T>)
~~~

Tree<Integer> is a tree holding integers; Tree<Customer> is a tree holding customers.

### 15.2. Generic Recursive Types in ASTs

An expression can contain subexpressions of the same type:

~~~text
Expression<T>
  Literal<T>
  Conditional<T>
  FunctionCall<T>
~~~

A conditional node can contain a Boolean expression and two branches with the same result type T. The type checker must ensure the two branches are compatible.

### 15.3. Recursive Bounds

Some declarations require a type parameter to reference itself through an interface:

~~~java
public interface Comparable<T> {
    int compareTo(T other);
}
~~~

Type T is compared against a value of the same type T. This is a common form of recursive bound in generics.

When a DSL supports recursive type bounds, the checking algorithm must be bounded to avoid infinite recursion or excessive resource consumption.

## 16. Generics and Performance

### 16.1. Generics Do Not Mean Slow

Generics are primarily an abstraction and type-checking mechanism. Runtime cost depends on the language, compilation method, and data types used.

In Java, type erasure means many parameterized types share a single runtime class. Still, boxing/unboxing, interface dispatch, or general-purpose data structures can affect performance.

### 16.2. Specialized Generics

Some languages or runtimes can generate specialized code for each type argument—for example, one version for integers and one for floating-point numbers. This avoids boxing and allows deeper optimization, but can increase code size and compile times.

### 16.3. Choosing Based on Domain Needs

In DSLs processing large datasets, generic types enable pipeline reuse. If performance becomes an issue, measure before choosing specialization, primitive collections, or a custom backend.

Do not sacrifice type-system clarity based merely on assumptions that generics always incur significant overhead.

## 17. Designing Generics for a DSL

### 17.1. Start from Actually Needed Type Relationships

Identify which structures need reuse and which type relationships the DSL must preserve. For example, List<T> may be essential; a full higher-kinded type system may not be.

### 17.2. Limit the Number of Parameters

Many type parameters make signatures hard to read. Each parameter should represent a distinct role and have clear naming or documentation.

### 17.3. Use Bounds Purposefully

Add bounds only when the algorithm needs a specific capability. Avoid overly restrictive type constraints that exclude types that could work validly.

### 17.4. Specify Variance

If the DSL has subtyping, determine where generics are invariant, covariant, or contravariant. Do not leave users guessing whether List<Dog> can substitute for List<Animal>.

### 17.5. Design Bounded Type Inference

Inference should be predictable. When a unique type cannot be inferred, the system should require explicit typing and explain the missing constraint.

### 17.6. Integrate with Dynamic Types at Boundaries

Data from JSON, APIs, or users may not yet have static types. Validate and convert such data into domain types before using it in generic expressions.

### 17.7. Diagnostics Using DSL Concepts

Instead of merely reporting that type variable T fails a bound, messages should explain the actual type, expected type, and required domain operation.

### 17.8. Document with Concrete Examples

Every generic API should include examples with multiple type arguments, inferred cases, rejected cases, and how to resolve errors.

## 18. Comprehensive Example: Generics in an Order-Processing DSL

Suppose a DSL needs to express a pipeline for reading orders, transforming data, and producing results.

### 18.1. Basic Types

~~~text
Order
Customer
Money
PaymentError
~~~

### 18.2. Generic Types

~~~text
List<T>
Optional<T>
Result<T, E>
Function<T, R>
~~~

### 18.3. Generic Function Declaration

~~~text
function map<T, R>(
    values: List<T>,
    transform: Function<T, R>
): List<R>
~~~

### 18.4. Usage

~~~text
let orders: List<Order> = loadOrders()

let totals: List<Money> =
    map(orders, order -> order.total)
~~~

From the input type List<Order> and the return type Money of order.total, the type checker infers:

- T = Order.
- R = Money.
- The result is List<Money>.

### 18.5. Fallible Results

~~~text
function loadPayment(
    orderId: OrderId
): Result<Payment, PaymentError>
~~~

The caller must handle both branches:

~~~text
match loadPayment(order.id) {
    Success(payment) -> confirm(payment)
    Failure(error) -> recordFailure(error)
}
~~~

Generics preserve Payment in the success branch and PaymentError in the failure branch. This structure makes the function contract clearer than an untyped result or null value.

### 18.6. Type Constraints

If a function needs to sort a list:

~~~text
function sort<T where T supports Comparable<T>>(
    values: List<T>
): List<T>
~~~

The type checker accepts T only if it has suitable comparison capability. If Order has no natural ordering, the user must pass a Comparator<Order> or select a specific sort property.

## 19. Common Mistakes When Using Generics

### 19.1. Using Object Instead of Parameterized Types

Using Object for every value loses type information and increases the need for casting. Use generics when a structure can preserve a clear type relationship.

### 19.2. Using Raw Types

Raw types bypass generic checking and can cause errors to appear at runtime. New code should keep full type arguments.

### 19.3. Confusing Subtyping with Generic Subtyping

Integer being a subtype of Number does not mean List<Integer> is a subtype of List<Number> in Java. Understand invariance and wildcards.

### 19.4. Using Wildcards Everywhere

Wildcards can make signatures hard to read when there is no actual variance need. If a relationship across multiple positions is required, a named type parameter is usually clearer.

### 19.5. Overly Strong Bounds

A function that only needs to read values yet demands an unnecessary concrete type limits reusability. Bound by the required capability, not a concrete implementation class if an interface can be used.

### 19.6. Ambiguous Type Inference

If multiple types could satisfy constraints, the compiler should not implicitly pick one that could lose data. Require explicit types or clear conversion rules.

### 19.7. Expecting Full Runtime Generics in Java

Type erasure removes type argument information at runtime. When inspecting or deserializing generic types is needed, use appropriate metadata or type tokens.

### 19.8. Using Generics for Value Conditions

Generics describe relationships between types, not every business condition. "Paid order" is a value state; "T implements Comparable" is a type constraint. Place rules at the right layer.

## 20. Self-Assessment Questions

1. How does a type parameter differ from a type argument?
2. Why can List<T> replace many specialized list classes?
3. How does a generic method differ from a generic class?
4. What do bounds help the type checker guarantee?
5. Distinguish upper-bounded and lower-bounded wildcards in Java.
6. What does PECS mean when designing APIs?
7. Why cannot List<Integer> be assigned to List<Number> in Java?
8. What information does type inference use to determine type parameters?
9. What limitations does type erasure create?
10. When should a DSL use simple generics and when does it need variance or higher-kinded types?

## Conclusion

Type parameterization and generics allow types, functions, and data structures to be defined for reuse across many concrete types while preserving type relationships. Type parameters create templates; type arguments specify concrete usage. Bounds restrict permitted types, type inference can deduce types automatically, and variance describes how subtyping interacts with generics.

In DSLs, generics can appear in collections, results, functions, expressions, AST nodes, repositories, and adapters. The level of support should match the language's goals. A useful type system should have readable signatures, just-enough bounds, predictable inference, clear diagnostics, and clear compatibility rules with dynamic data. When designed properly, generics enable DSLs to reuse structures while protecting data type consistency.
