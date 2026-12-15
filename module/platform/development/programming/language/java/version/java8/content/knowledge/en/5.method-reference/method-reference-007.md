# Parameter Mapping, Return Types, and Generic Methods in Java Method References

## Learning Objectives

A **method reference** uses the **::** syntax to point to an existing method or constructor when its behavior matches a **functional interface**. A method reference has no standalone function type of its own: its target type tells Java **how many parameters exist, what types they have, what return type is needed**, and how to infer generic methods or select an overload.

After this lesson, you will be able to:

- Map the parameters of a single abstract method (SAM) to static methods, instance methods with a fixed receiver, instance methods taking the receiver as an argument, and constructors.
- Distinguish the **receiver** from the declared parameters of the target method.
- Understand return-type compatibility conditions, including boxing/unboxing, widening, and **void**-returning targets.
- Use method references to **generic methods** via type inference from the functional interface; recognize when an explicit type witness is needed.
- Recognize overloads, missing target-type errors, checked exception errors, and risks when referencing mutable objects.
- Write clear code with **Function**, **BiFunction**, **Supplier**, **Consumer**, **Comparator**, Streams, and custom functional interfaces.

These rules have existed since Java 8 and remain essential knowledge in modern Java. Standalone examples use Java 8 APIs and can compile with JDK 8 or newer, including JDK 17+.

## 1. Start with the Functional Interface, Not with `::`

A familiar example:

~~~java
java.util.function.Function<String, Integer> length = String::length;
~~~

The **String::length** part does not tell the whole story on its own. However, the left-hand side **Function<String,Integer>** has the abstract method **Integer apply(String value)**. Java uses the target type to check this method reference.

You can read it in four steps:

1. **Look at the target type:** Function<String,Integer>.
2. **Find the SAM:** apply takes a String and returns an Integer.
3. **Locate the referenced method:** String.length() declares no arguments and returns int.
4. **Map:** the String argument of apply serves as the **receiver** to call length(); the int result is boxed to Integer.

Semantically equivalent lambda form:

~~~java
java.util.function.Function<String, Integer> length =
    text -> text.length();
~~~

Both merely describe behavior; only when **length.apply("Java")** is called is the result **4** computed. A method reference does not execute immediately on its own, does not spawn threads, and does not implicitly cache results.

**SAM** stands for *single abstract method*. A functional interface has exactly one abstract method to implement, even if it also includes default or static methods. A method reference, like a lambda, must be compatible with the SAM signature and cannot be assigned directly to an arbitrary type like Object without a functional interface context.

## 2. Four Method Reference Forms to Recognize

| Form | Example | How it maps |
| --- | --- | --- |
| **Class::staticMethod** | Integer::parseInt | SAM arguments are passed as arguments to the static method |
| **object::instanceMethod** | System.out::println | Receiver is pre-bound; SAM arguments go to the method's parameters |
| **Class::instanceMethod** | String::length | First SAM argument is normally the receiver; remaining arguments go to method parameters |
| **Class::new** | ArrayList::new | SAM arguments go to the chosen constructor; result is the new object |

With **Class::instanceMethod**, learners often get confused because the functional interface's parameter list can be **one longer** than the Java method's declared parameter list: the extra parameter is the receiver.

An overloaded method name can still be used with different functional interfaces. Overload selection follows Java's invocation applicability rules, considering the target type and available candidates; encountering **::** does not make the compiler pick a method arbitrarily.

## 3. Parameter Mapping: Static Methods

A static method needs no receiver to be invoked. Arguments from the SAM match the selected static method's parameters directly.

Example:

~~~java
java.util.function.ToIntFunction<String> parse = Integer::parseInt;
int number = parse.applyAsInt("42"); // 42
~~~

This is an **illustrative snippet**, requiring placement inside a suitable method or class. **ToIntFunction<String>** has SAM **int applyAsInt(String value)**; **Integer.parseInt(String)** accepts String and returns int, so the mapping is direct.

Equivalent:

~~~java
java.util.function.ToIntFunction<String> parse =
    text -> Integer.parseInt(text);
~~~

A static method can take multiple arguments:

~~~java
java.util.function.IntBinaryOperator max = Math::max;
int result = max.applyAsInt(7, 4); // 7
~~~

**IntBinaryOperator** describes **int applyAsInt(int left, int right)**. Math has multiple max overloads, and the int/int/int context leads to **Math.max(int,int)**. Do not assume a method reference picks an overload purely by name; it needs the **SAM type contract**.

### Return Types Can Be Converted

When the SAM returns **Integer** while the target method returns **int**, Java can apply boxing when valid:

~~~java
java.util.function.Function<String, Integer> parse =
    Integer::parseInt;
~~~

When the SAM returns **long**, a method returning **int** can be widened to long:

~~~java
java.util.function.ToLongFunction<String> asLong = String::length;
~~~

Compatibility does not mean every numeric conversion is permitted. For example, assigning a method returning **double** to a SAM returning **int** will not automatically narrow as the author might wish. For numbers requiring precision, evaluate overflow and precision-loss risks separately.

## 4. Fixed Receiver: `object::instanceMethod`

With **anObject::method**, the object on the left of **::** is already the receiver. Arguments supplied by the SAM match the instance method's parameters.

~~~java
java.io.PrintStream output = System.out;
java.util.function.Consumer<String> printer = output::println;
printer.accept("Hello");
~~~

This is an illustrative snippet in a valid Java context, printing **Hello**. **Consumer<String>.accept(String)** takes one parameter and returns void; PrintStream's **println(String)** method takes one String and returns void. The receiver output does not occupy any SAM parameter because it is already bound.

Another example with a fixed string receiver:

~~~java
String prefix = "ID-";
java.util.function.Function<String, String> label = prefix::concat;
System.out.println(label.apply("07")); // ID-07
~~~

Here the string **prefix** is the receiver for **String.concat(String)**; the argument "07" is passed to concat. As a lambda, the equivalent meaning is **value -> prefix.concat(value)**, provided variable capture in the lambda is valid.

### The Receiver Is Evaluated When Creating the Reference

When the left side of **::** is an **object expression**, the receiver expression is evaluated when the method reference is created. If the receiver is null, creating such a reference throws **NullPointerException**, without waiting for the SAM to be called.

~~~java
String text = null;
// java.util.function.Supplier<String> invalid = text::toString;
~~~

The reference-creation line is commented out to avoid a runtime error. Distinguish **text::toString** from **String::toString**: in the first case the receiver is fixed immediately, whereas in the second case the receiver comes from the SAM argument at call time.

Binding a mutable receiver does not mean the object's state is frozen. If state changes before get()/apply()/accept() is called, the method generally sees the new state. This is demonstrated in the complete program.

## 5. Receiver as an Argument: `Class::instanceMethod`

This is the easiest form to misread. In **String::length**, String on the left is a **type** (reference type), not a specific object yet. The SAM must supply a String argument to serve as the receiver.

~~~java
java.util.function.ToIntFunction<String> size = String::length;
int n = size.applyAsInt("hello"); // 5
~~~

Detailed mapping:

~~~text
SAM:                 int applyAsInt(String receiver)
Method reference:    String::length
Equivalent call:     receiver.length()
~~~

For an instance method that **already takes one parameter**, the functional interface typically must provide **two** arguments: the receiver and the actual argument.

~~~java
java.util.function.BiFunction<String, Integer, String> suffix =
    String::substring;

String result = suffix.apply("Java", 2); // "va"
~~~

The instance method **String.substring(int beginIndex)** takes one int parameter. Yet **BiFunction<String,Integer,String>** has two parameters: a String receiver and an Integer beginIndex (unboxed appropriately to int). Equivalent:

~~~java
java.util.function.BiFunction<String, Integer, String> suffix =
    (text, beginIndex) -> text.substring(beginIndex);
~~~

If an instance method has two actual parameters, the SAM may need three arguments. Java does not provide a standard **TriFunction** in java.util.function, though you can declare your own functional interface:

~~~java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}
~~~

This is an illustrative interface declaration that must appear where type declarations are allowed in Java. Given TriFunction:

~~~java
TriFunction<String, Integer, Integer, String> slice =
    String::substring;
String part = slice.apply("Java", 1, 3); // "av"
~~~

**String.substring(int beginIndex, int endIndex)** takes two ints. The SAM must provide a **String receiver** plus two **Integers** to unbox into int. Java selects the substring(int,int) overload over substring(int) based on fit with the SAM signature.

### Distinguishing from Static Methods

For **Integer::parseInt**, Integer is a class containing a **static method**, so there is no receiver argument. For **String::substring**, String is a type containing an **instance method**, so the first argument from the SAM is the receiver. Do not count commas mechanically in a method reference name: inspect the actual referenced method and whether it is static.

## 6. Runnable Example: Mapping Receivers, Parameters, and Return Types

Create **MethodReferenceMappingDemo.java**:

~~~java
import java.util.Comparator;
import java.util.function.BiFunction;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.ToIntFunction;

public class MethodReferenceMappingDemo {

    @FunctionalInterface
    interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    public static void main(String[] args) {
        ToIntFunction<String> length = String::length;
        BiFunction<String, Integer, String> suffix = String::substring;
        TriFunction<String, Integer, Integer, String> slice =
            String::substring;

        Function<String, String> upper = String::toUpperCase;

        String prefix = "Hello ";
        Function<String, String> greeting = prefix::concat;

        Comparator<String> alphabet = String::compareTo;

        System.out.println("Length: " + length.applyAsInt("Java"));
        System.out.println("Suffix: " + suffix.apply("Java", 2));
        System.out.println("Slice: " + slice.apply("Java", 1, 3));
        System.out.println("Upper: " + upper.apply("Java"));
        System.out.println("Concat: " + greeting.apply("Java"));
        System.out.println("Compare A/B: " +
            alphabet.compare("A", "B"));

        Consumer<String> line = System.out::println;
        line.accept("Printed via Consumer");
    }
}
~~~

Compile and run (JDK 8+):

~~~bash
javac -encoding UTF-8 MethodReferenceMappingDemo.java
java MethodReferenceMappingDemo
~~~

Exact output:

~~~text
Length: 4
Suffix: va
Slice: av
Upper: JAVA
Concat: Hello Java
Compare A/B: -1
Printed via Consumer
~~~

Explanation:

1. **String::length** takes a String receiver from ToIntFunction and returns int.
2. **String::substring** is used with two different target types: BiFunction chooses the one-index overload; TriFunction chooses the two-index overload.
3. **String::toUpperCase** maps to Function<String,String>, where the SAM argument is the receiver for the no-argument method.
4. **prefix::concat** fixes the receiver "Hello ", so the SAM only needs to supply one String argument.
5. **String::compareTo** fits Comparator<String> because SAM **compare(String,String)** has two parameters: the receiver and the object to compare against.
6. **System.out::println** pre-binds the PrintStream receiver and fits Consumer<String> taking one string and returning no result.

The example uses simple ASCII strings so the output does not depend on locale-specific case conversion. For real-world linguistic data, check locale requirements when converting upper/lower case.

## 7. Return Types: Compatibility Rules, Not Literal Name Matching

A method reference must match the **SAM's return type**, though the target method's return type does not always match the exact type name on the functional interface side.

Several cases:

| Target method return type | SAM return type | Example | Meaning |
| --- | --- | --- | --- |
| int | int | ToIntFunction<String> = String::length | Primitive match |
| int | Integer | Function<String,Integer> = String::length | Boxing int to Integer |
| int | long | ToLongFunction<String> = String::length | Primitive widening |
| String | Object | Function<String,Object> = String::toUpperCase | Reference upcast |
| String | String | Function<String,String> = String::toUpperCase | Reference match |
| Method result ignored | void | Consumer<String> = list::add | Method can be called solely for its effect |

Valid cases are governed by Java's result-compatibility rules; not every arbitrary conversion or narrowing cast is permitted. When a result can be **null**, unboxing to a primitive can throw NullPointerException at execution time; generics and target typing do not eliminate null automatically.

A notable example is **List.add(E)** returning boolean. Yet a programmer may want to use it as an action via Consumer<E>, whose SAM returns void:

~~~java
java.util.List<String> names = new java.util.ArrayList<>();
java.util.function.Consumer<String> append = names::add;
append.accept("An"); // Boolean returned from add is ignored.
~~~

This snippet illustrates inside a method. Allowing a method reference to ignore a return value **does not** make Consumer return boolean; **Consumer.accept** remains void. Avoid this approach if the returned boolean carries business meaning that should be checked.

### Return Type Mismatch Is a Compile Error

The following example is invalid:

~~~java
// java.util.function.ToIntFunction<String> x = String::toUpperCase;
~~~

**String.toUpperCase()** returns String; **ToIntFunction<String>** requires int. Java does not automatically convert String to int merely because a numeric-returning target type was provided. Specify a suitable conversion instead, such as **String::length** for length or **Integer::parseInt** if the content consists of valid digits.

### Method Return Values Can Be Ignored When the SAM Is `void`

In some cases, a void target allows ignoring a method's return value, like List.add. Do not generalize that into "any value-producing computation can be assigned to Runnable": expression form and SAM signature rules still apply. Use method references that express clear intent instead of forcing a void context onto a computation whose result truly matters.

## 8. What Is a Generic Method Reference?

A generic method declares **type parameters** at the method level itself:

~~~java
public static <T> T identity(T value) {
    return value;
}
~~~

This is an **illustrative method declaration** to be placed inside a Java class. The method's T is not yet fixed to String, Integer, or any concrete type when looking at **identity** alone. When used in a method reference, the compiler can **infer T from the target type**.

For example, if the method is in class GenericMethods:

~~~java
Function<String, String> textIdentity = GenericMethods::identity;
Function<Integer, Integer> intIdentity = GenericMethods::identity;
~~~

These two lines are illustrative; class GenericMethods and Function import are needed. Both reference the same generic declaration yet create distinct functions because **Function<String,String>** and **Function<Integer,Integer>** impose different type constraints.

### Generic Methods and Generic Classes Differ

- **Generic methods** declare their own type variables, e.g. **static <T> T identity(T item)** or **<U> U convert(...)**.
- **Generic classes** declare type variables on the class, e.g. **Box<T>**; a method of Box can use the class's T even if the method itself declares no new type parameters.
- A method reference can target generic methods, methods of generic types, or generic constructors. Identify whether a type parameter belongs to the **class** or the **method** to see where type inference occurs.

For generic methods, the compiler considers constraints from **SAM parameters**, **SAM return type**, **type variable bounds**, and overload context. A valid mapping must exist; not every combination of types is forced to fit automatically.

## 9. Generic Inference from the Target Type

Take a standard Java 8 API example:

~~~java
java.util.function.Supplier<java.util.List<String>> empty =
    java.util.Collections::emptyList;
~~~

**Collections.emptyList()** has generic declaration **<T> List<T> emptyList()**. Supplier takes no arguments and requires returning List<String>; the compiler infers T as String from the target type.

Similarly:

~~~java
java.util.function.Function<String, java.util.List<String>> single =
    java.util.Collections::singletonList;
~~~

**Collections.singletonList(T value)** returns List<T>. With **Function<String,List<String>>**, the SAM parameter is String and the SAM result is List<String>, so T is inferred accordingly. Calling **single.apply("A")** yields a single-element list containing "A".

Writing an explicit type witness when needed:

~~~java
java.util.function.Supplier<java.util.List<String>> empty =
    java.util.Collections::<String>emptyList;
~~~

The **<String>** after **::** represents **explicit type arguments for the generic method**, not generic parameters of Supplier. In many cases the compiler infers enough that the form without a type witness is easier to read.

**Do not place type arguments in the wrong position:** in a direct method invocation expression, you may see **Collections.<String>emptyList()**; in a method reference, the corresponding syntax is **Collections::<String>emptyList**. Both share the idea of specifying T, yet are two different syntactic constructs.

### Type Bounds Can Reject Invalid Types

Suppose a method is defined as:

~~~java
public static <T extends Comparable<? super T>> T larger(
        T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
~~~

T must satisfy the appropriate Comparable bound. A type not implementing comparability per the bound cannot be used with this method reference simply because you declared a BiFunction as desired. The compiler must satisfy both the generic bounds **and** SAM signature compatibility.

## 10. Complete Java Example: Generic Methods and Type Inference

Create **GenericMethodReferenceDemo.java**:

~~~java
import java.util.Collections;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Supplier;

public class GenericMethodReferenceDemo {

    public static <T> T identity(T value) {
        return value;
    }

    public static <T> List<T> twice(T value) {
        return java.util.Arrays.asList(value, value);
    }

    public static <T extends Comparable<? super T>> T larger(
            T first, T second) {
        return first.compareTo(second) >= 0 ? first : second;
    }

    public static void main(String[] args) {
        Function<String, String> echoText =
            GenericMethodReferenceDemo::identity;

        Function<Integer, Integer> echoNumber =
            GenericMethodReferenceDemo::identity;

        Supplier<List<String>> emptyStrings =
            Collections::emptyList;

        Supplier<List<String>> explicitEmpty =
            Collections::<String>emptyList;

        Function<String, List<String>> singleton =
            Collections::singletonList;

        Function<String, List<String>> repeat =
            GenericMethodReferenceDemo::twice;

        BiFunction<Integer, Integer, Integer> max =
            GenericMethodReferenceDemo::larger;

        System.out.println("Text: " + echoText.apply("Java"));
        System.out.println("Number: " + echoNumber.apply(7));
        System.out.println("Empty: " + emptyStrings.get());
        System.out.println("Explicit: " + explicitEmpty.get());
        System.out.println("Singleton: " + singleton.apply("A"));
        System.out.println("Twice: " + repeat.apply("B"));
        System.out.println("Larger: " + max.apply(4, 9));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 GenericMethodReferenceDemo.java
java GenericMethodReferenceDemo
~~~

Output:

~~~text
Text: Java
Number: 7
Empty: []
Explicit: []
Singleton: [A]
Twice: [B, B]
Larger: 9
~~~

Note carefully:

1. The same generic method **identity** can serve Function<String,String> and Function<Integer,Integer>; type T is inferred per target type.
2. **Collections::emptyList** and **Collections::<String>emptyList** both satisfy Supplier<List<String>>.
3. **Collections::singletonList** takes a String value from Function and returns List<String>.
4. **twice** is a program-declared generic method; the method reference does not invoke it until Function.apply runs.
5. **larger** has a **type bound** and must receive objects comparable per that bound; Integer meets this requirement.
6. Method references do not bypass generic type checking. If parameter and result types fail the constraints, the program will not compile.

**Note on generics and primitives:** type parameters of Function/Collections are reference types; you cannot declare Function<int,int>. When specialized primitive APIs are needed, use **IntUnaryOperator**, **ToIntFunction<T>**, etc. Boxing/unboxing may occur when a method reference connects primitives with wrappers at compatible positions.

## 11. Constructor References Also Map Parameters and Return Types

A method reference can point to a constructor via **Type::new**:

~~~java
java.util.function.Supplier<java.util.ArrayList<String>> create =
    java.util.ArrayList::new;
~~~

The no-argument constructor matches **Supplier<ArrayList<String>>**: takes no SAM parameters and returns a new ArrayList<String>.

For a constructor needing two parameters, such as a User class with constructor **User(String name, int level)**, the target type can be:

~~~java
BiFunction<String, Integer, User> factory = User::new;
~~~

This is an **illustrative snippet**, requiring a User class with a matching constructor. BiFunction provides String and Integer; the Integer value is unboxed to int when mapped to the constructor; the result is User.

Another example: **IntFunction<String[]> builder = String[]::new** is equivalent to **size -> new String[size]**, useful in array-creation APIs like **toArray(String[]::new)**. **String[]::new** is a reference to an array creator, taking an int size and returning a String[] array.

**A constructor reference does not create an object immediately at declaration**. A new object is constructed when the SAM method executes, such as **factory.apply("An", 3)**. If constructors are overloaded, the compiler selects the constructor matching the target type just like other method references.

## 12. Complete Example: Constructors, Overloads, and Mutable Receivers

Create **ConstructorAndOverloadDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Consumer;
import java.util.function.DoubleBinaryOperator;
import java.util.function.Function;
import java.util.function.IntBinaryOperator;
import java.util.function.Supplier;

public class ConstructorAndOverloadDemo {

    static final class Member {
        private final String name;
        private final int level;

        Member(String name, int level) {
            this.name = name;
            this.level = level;
        }

        String label() {
            return name + ":" + level;
        }
    }

    public static void main(String[] args) {
        BiFunction<String, Integer, Member> factory = Member::new;
        Function<Member, String> label = Member::label;

        Member member = factory.apply("An", 3);
        System.out.println("Member: " + label.apply(member));

        List<String> names = new ArrayList<>();
        Consumer<String> add = names::add;
        add.accept("A");
        add.accept("B");
        System.out.println("List: " + names);

        IntBinaryOperator maxInt = Math::max;
        DoubleBinaryOperator maxDouble = Math::max;

        System.out.println("Max int: " + maxInt.applyAsInt(3, 7));
        System.out.println("Max double: " +
            maxDouble.applyAsDouble(2.5, 1.5));

        StringBuilder builder = new StringBuilder("A");
        Supplier<String> current = builder::toString;
        builder.append("B");
        System.out.println("Current receiver: " + current.get());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ConstructorAndOverloadDemo.java
java ConstructorAndOverloadDemo
~~~

Output:

~~~text
Member: An:3
List: [A, B]
Max int: 7
Max double: 2.5
Current receiver: AB
~~~

Explanation:

- **Member::new** chooses the constructor taking String and int, based on the SAM of BiFunction<String,Integer,Member>.
- **Member::label** is an unbound instance reference: the Member passed into Function.apply is the receiver, and label() returns String.
- **names::add** is an instance reference **with a bound receiver** pointing to a specific ArrayList. SAM Consumer.accept returns void; the boolean result from add is ignored.
- **Math::max** has int and double overloads; IntBinaryOperator/DoubleBinaryOperator clearly specify the matching overload.
- **builder::toString** binds the StringBuilder receiver when creating the Supplier. After builder.append("B"), Supplier invokes toString on **the same object**, returning "AB". A fixed reference does not mean the object is immutable.

This example runs sequentially, with no concurrent data modification. When a method reference binding a mutable receiver is used by multiple threads, thread safety depends on the object and access synchronization, not on the **::** syntax itself.

## 13. Overload Selection: Same Name, Different Signatures

A class can declare multiple methods with the same name and different parameter lists. A method reference is valid only if Java can select a single method satisfying the target-type context.

Example **Math::max**:

~~~java
java.util.function.IntBinaryOperator integers = Math::max;
java.util.function.LongBinaryOperator longs = Math::max;
java.util.function.DoubleBinaryOperator doubles = Math::max;
~~~

These three lines are an illustrative snippet in a Java context, requiring proper interface imports. Each SAM has two primitive parameters and a corresponding primitive result, so Java picks the compatible overload.

**System.out::println** also has multiple overloads: no-arg, String, int, long, Object, etc. The **Consumer<String>** context provides one String, allowing selection of the println(String) overload. In a different context, the selected overload can differ.

Harder cases can be **ambiguous**: multiple methods with the same name apply without a unique valid choice. Helpful solutions typically include:

1. Declaring an intermediate variable with the desired functional interface type.
2. Clarifying parameter/return types or using an explicit lambda instead of a method reference.
3. Adding a type witness for generic methods or casting appropriately if needed.
4. Redesigning overloads in APIs you own if overload selection frequently causes confusion.

Do not pick an overload "by intuition" when the compiler reports ambiguous. Code might behave differently than expected simply because an API changes or adds a new overload; clear type context is part of maintainability.

## 14. Method References in Streams and Comparators

Method references are especially useful with Streams because the APIs already define exact functional interface signatures.

For instance, with a list of Strings:

~~~java
java.util.List<String> words =
    java.util.Arrays.asList("Java", "API", "Lambda");

java.util.List<Integer> lengths = words.stream()
    .map(String::length)
    .collect(java.util.stream.Collectors.toList());
~~~

This is an illustrative snippet inside a method. **Stream<String>.map(...)** takes Function<? super String,? extends R>. **String::length** uses the String element as receiver, returning an int boxed to Integer; the result list holds **[4, 3, 6]**.

To sum lengths without boxing each element's result:

~~~java
int totalLength = words.stream()
    .mapToInt(String::length)
    .sum(); // 13
~~~

**mapToInt** takes ToIntFunction<? super String>; the result is an IntStream. Interfaces like **Function**, **ToIntFunction**, and **Comparator** supply the target type, while the method reference supplies the implementation.

For Comparator:

~~~java
java.util.Comparator<String> byLength =
    java.util.Comparator.comparingInt(String::length);
~~~

**Comparator.comparingInt** accepts ToIntFunction<? super String>, so String::length maps to a primitive int key extractor. Meanwhile:

~~~java
java.util.Comparator<String> natural = String::compareTo;
~~~

**String::compareTo** fits Comparator<String> because SAM compare(String,String) has two arguments: the String receiver and the String object to compare against. Both examples involve sorting, yet their mapping differs.

### When Should You Use a Lambda Instead of a Method Reference?

- When you need extra conditions, null filtering, parameter transformations, or multiple combined operations.
- When an existing method's name is unclear in context.
- When overloads or generic inference make **::** syntax less clear.
- When you need to make the receiver and parameters explicit, especially with multi-argument instance methods.

For instance, **(left, right) -> left.compareToIgnoreCase(right)** can be easier for beginners to read than **String::compareToIgnoreCase**. Both work as Comparator<String>; the choice depends on clarity in context.

## 15. Checked Exceptions and Target-Type Limitations

A method reference must satisfy not only parameters and return values, but also **checked exceptions** that the target method may throw. For example, **Function<T,R>.apply** declares no checked exceptions, so you cannot directly assign a method reference to a method requiring IOException handling if that exception is not permitted by the SAM contract.

When checked exceptions are required, you can:

- Handle the exception inside a wrapper method returning an appropriate result.
- Use an application-defined functional interface with a matching **throws** signature.
- Use **Callable<V>** if it is a zero-argument task producing a result and checked exception, and the API specifically expects Callable.

**Do not blindly wrap every checked exception in RuntimeException** just to silence the compiler: maintain a clear policy regarding context, logging, error propagation, task cancellation, and data handling.

The referenced method must also be **accessible** at the site where the method reference is written (private, protected, package-private, and public rules). Method references do not bypass Java access rules.

## 16. Common Mistakes

| Mistake / Confusion | Cause | Correct understanding or fix |
| --- | --- | --- |
| Assigning **String::length** to Supplier<Integer> | No String receiver supplied | Use **ToIntFunction<String>** or fix a receiver via **someString::length** |
| Assigning **someString::length** to Function<String,Integer> | Receiver is already fixed yet the SAM demands one parameter | Use **Supplier<Integer>** or unbound **String::length** |
| Assigning **String::substring** to Function<Integer,String> | Needs String receiver, yet SAM only supplies Integer | Fix receiver **text::substring** or use BiFunction<String,Integer,String> |
| Assuming **String::substring** is always a single method | Has 1-index and 2-index overloads | Selected by SAM signature; requires 2 or 3 parameters respectively |
| Thinking **Integer::parseInt** takes an Integer receiver | parseInt is static | SAM supplies the string to parse, with no receiver |
| Thinking a method reference calls the method immediately | It describes behavior for the SAM | The body runs when the API invokes the SAM |
| Using Function<String,String> for String::length | length returns int, not String | Use Function<String,Integer> or ToIntFunction<String> |
| Using Function<int,int> | Generics accept only reference types | Use Function<Integer,Integer> or IntUnaryOperator |
| Thinking method references always avoid boxing | Depends on SAM and target method types | Use primitive APIs when appropriate; do not guess performance |
| Thinking generic methods always require a type witness | The compiler usually infers from target type | Add explicitly only if it clarifies or resolves ambiguity |
| Using a generic method with an unsatisfied type bound | Cannot infer a valid T | Verify the method's type bounds |
| Using **Object o = String::length** | Object is not a functional interface | Declare a target functional interface first |
| Referencing an API throwing IOException in Function | SAM does not declare checked exceptions | Wrap handling or select the right throws contract |
| Binding a mutable receiver expecting data not to change | Only the receiver reference is fixed | Check object state at invocation time |
| Believing any value-returning method fits every void SAM | Compatibility rules are not arbitrary | Verify exact signatures and intent of discarding the result |
| Using a comparator with inconsistent rules | Can cause mis-sorting or runtime errors | Choose a stable comparison with a clear contract |

### Difference Between Reference and Actual Call

- **Integer::parseInt** is a method reference; **Integer.parseInt("7")** is an immediate method call.
- **Collections::emptyList** is a method reference; **Collections.emptyList()** creates/retrieves a list immediately per the method's contract.
- **User::new** is a constructor reference; **new User(...)** directly constructs an object.
- **obj::method** fixes the receiver when creating the reference, whereas the method body typically runs when the SAM is called.

Do not confuse **when the receiver is located/evaluated** with **when the method executes**.

## 17. Exercises and Answers

**Exercise 1 — Identify the receiver.** Given **Function<String,Integer> f = String::length**, which argument goes into length()? Answer: the String from **f.apply("Java")** is the receiver; length() takes no declared parameters and returns int, boxed to Integer in Function.

**Exercise 2 — Method with one actual parameter.** Given **BiFunction<String,Integer,String> f = String::substring**, what does **f.apply("hello",2)** return? Answer: **"llo"**. The first String acts as receiver; the second Integer is unboxed into the int start index.

**Exercise 3 — Method with two actual parameters.** Create interface TriFunction<A,B,C,R> and assign **TriFunction<String,Integer,Integer,String> f = String::substring**. **f.apply("abcdef",1,4)** returns **"bcd"** because receiver is "abcdef", beginIndex is 1, and endIndex is 4 (exclusive of index 4).

**Exercise 4 — Generic inference.** Explain why **Supplier<List<String>> s = Collections::emptyList** is valid even though emptyList is a generic method. Answer: the target type requests List<String>, so the compiler infers the corresponding type argument; calling s.get() returns an empty list of type List<String> per the contract.

**Exercise 5 — Type witness.** Rewrite Exercise 4 with an explicit type argument. Answer: **Supplier<List<String>> s = Collections::<String>emptyList**. Generic type arguments are placed after **::** in a method reference.

**Exercise 6 — Discarded result.** Given **List<String> list = new ArrayList<>(); Consumer<String> add = list::add;**, List.add returns boolean, so does Consumer return boolean? Answer: no; accept() remains void, and the boolean value from add is unused.

**Exercise 7 — Overloads.** When Math::max is assigned to **IntBinaryOperator** versus **DoubleBinaryOperator**, is the same overload chosen? Answer: no. Each target type's SAM specifies primitive parameters/results, leading to the corresponding Math.max overload.

**Exercise 8 — Quick verification rule.** Whenever you see **Type::instanceMethod**, write out the lambda with an explicit receiver: **(receiver, arg1, ...) -> receiver.instanceMethod(arg1, ...)**, then compare against the SAM. This is a helpful reasoning aid, though not every method reference can necessarily be written as a single short lambda in all complex overload/generic cases.

## Summary

A method reference is checked within a **target-type context**. To read it correctly, identify the SAM and examine four factors:

1. **Static or instance method?** Static takes SAM arguments directly; instance may have a pre-bound receiver or use the first SAM argument as receiver.
2. **How many parameters and what types?** Count the receiver for **Type::instanceMethod**; consider boxing/unboxing and permitted Java conversions.
3. **Is the return value compatible?** Consider primitives, wrappers, reference types, valid conversions, and cases where the result is ignored when the target returns void.
4. **Are there generics, overloads, checked exceptions, or access restrictions?** The target type supports inference and method selection, yet does not bypass language constraints.

Mastering the mapping **receiver → parameters → return type → generic type arguments** enables you to read and design method references accurately in Streams, Comparators, constructor factories, and modern Java APIs.