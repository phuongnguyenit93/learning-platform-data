# Lambda, invokedynamic, and LambdaMetafactory in Java 8+

## 1. Goal: from lambda syntax to how the JVM links the call

Since Java 8, we can pass behavior as a value:

~~~java
Predicate<String> notEmpty = text -> !text.isEmpty();
Function<String, String> trim = String::trim;
~~~

The two expressions above create objects implementing a **functional interface**. Only when the interface's abstract method is called do the lambda body or the referenced method run.

To understand how the JVM accomplishes that, three layers must be distinguished:

- **Lambda expression / method reference:** syntax and semantics in the Java language.
- **invokedynamic:** an instruction in JVM bytecode that uses a bootstrap method to link a dynamic call site to a method handle.
- **LambdaMetafactory:** a bootstrap factory in the **java.lang.invoke** package that creates a function object implementing a functional interface based on a MethodHandle.

**Key point:** a lambda is a feature of the Java language; invokedynamic is a dynamic linkage mechanism of the JVM; LambdaMetafactory is an API designed to support the evaluation of lambdas and method references. The three concepts are closely related but are not the same thing.

These APIs have existed since Java 8 and remain documented in current Java SE. This article uses **javap**, **MethodHandle**, **MethodType**, **CallSite**, **metafactory**, and **altMetafactory**; it does not rely on legacy mechanisms.

## 2. Functional interface as the target type of a lambda

A **functional interface** is an interface with a single abstract method function contract (often called SAM). It can be declared with **@FunctionalInterface**:

~~~java
@FunctionalInterface
interface Formatter {
    String format(String value);
}
~~~

A lambda must match the signature of this method:

~~~java
Formatter upper = value -> value.toUpperCase();
System.out.println(upper.format("java"));
// JAVA
~~~

The target type **Formatter** tells the compiler:

- The lambda takes one parameter of type String.
- The lambda returns String.
- When **format** is called, the body is executed.

Standard interfaces in **java.util.function** are also functional interfaces:

| Interface | Abstract method | Purpose |
| --- | --- | --- |
| **Runnable** | run() | Work that takes no parameters and returns no result |
| **Supplier<T>** | get() | Supplies a value |
| **Consumer<T>** | accept(T) | Accepts a value and returns no result |
| **Predicate<T>** | test(T) | Checks a condition and returns boolean |
| **Function<T,R>** | apply(T) | Transforms T into R |
| **UnaryOperator<T>** | apply(T) | Transforms T into T |
| **IntUnaryOperator** | applyAsInt(int) | Transforms int into int |

**@FunctionalInterface** helps the compiler check the contract; this annotation does not create a separate runtime mechanism. An interface can still declare **default methods**, **static methods**, and methods compatible with Object methods without losing its functional nature.

**A lambda does not have an independent type like a concrete class in source code.** It is checked against a functional interface target type in an assignment, invocation, or cast context.

## 3. Lambda expression: create behavior first, execute body later

A lambda can be written with an expression body or a block body:

~~~java
Function<Integer, Integer> square = number -> number * number;

Consumer<String> print = value -> {
    System.out.println("Value = " + value);
};
~~~

Evaluating a lambda expression produces an object of the target functional interface. **The body does not run immediately when the object is created**; the body runs when the SAM method is called.

~~~java
Function<Integer, Integer> square = number -> {
    System.out.println("lambda body runs");
    return number * number;
};

System.out.println("before apply");
System.out.println(square.apply(5));
~~~

Output:

~~~text
before apply
lambda body runs
25
~~~

This is the difference between **evaluating a lambda** and **calling a method on the lambda object**. The runtime mechanism needs to create/supply the function object first; the behavior inside is executed when the caller invokes the SAM.

**A lambda is not a new thread.** Writing a lambda only creates callable behavior; to run concurrently, you still have to submit it to a Thread, Executor, CompletableFuture, or appropriate concurrency mechanism.

## 4. Target typing and overload resolution

The compiler determines the parameter types and return type of a lambda from the **target functional interface type**:

~~~java
Predicate<String> valid = text -> text.length() >= 3;
Function<String, Integer> length = text -> text.length();
Consumer<String> output = text -> System.out.println(text);
~~~

The same body **text -> text.length() >= 3** can match Predicate<String>, but does not match Function<String,Integer> because the result is boolean instead of Integer.

When overloads accept multiple functional interfaces with similar signatures, a lambda can make the call **ambiguous**:

~~~java
static void process(Predicate<String> test) { }
static void process(Function<String, Boolean> test) { }

// Can be ambiguous because the lambda matches both function types:
process(text -> text.isEmpty());
~~~

You can disambiguate with a target type/cast or by renaming the API:

~~~java
process((Predicate<String>) text -> text.isEmpty());
~~~

**Do not try to guess a lambda's type from parameter names alone.** Look at method overloads, generic types, and return types. Method references are also type-checked against the target type.

## 5. Method reference: a shorthand for method-calling behavior

A method reference uses the **::** operator and still requires a target functional interface.

Four common forms:

~~~java
// Static method reference
Function<String, Integer> parse = Integer::parseInt;

// Instance method of a specific object
Function<String, String> trim = String::trim;

// Instance method via a passed-in object
BiFunction<String, String, String> replace =
        String::replace;

// Constructor reference
Supplier<StringBuilder> builder = StringBuilder::new;
~~~

In the **String::trim** example, the passed-in String object becomes the receiver when trim() is called. With **service::handle**, the receiver service is already specified in the method reference expression.

A method reference is not a different kind of function object from a lambda; it is also converted into an object of the target functional interface type. **Javac typically uses invokedynamic and LambdaMetafactory for both lambdas and method references**.

Choose the style based on clarity: if simply referencing a method with a matching signature, a method reference is usually concise; if validation, logging, or conversion is needed, a lambda body is easier to read.

## 6. Capturing and non-capturing lambdas

A **non-capturing lambda** does not use variables from outside:

~~~java
Runnable task = () -> System.out.println("ready");
~~~

A **capturing lambda** uses one or more values from the enclosing scope:

~~~java
int factor = 3;
IntUnaryOperator multiply = value -> value * factor;
System.out.println(multiply.applyAsInt(7));
// 21
~~~

In the second example, **factor** is the value that must be captured. The JVM needs to provide this value to the function object so that when applyAsInt is called, the body can compute the result correctly.

Conceptually, a lambda can be viewed as a function object constructed from:

- A method handle describing the implementation.
- Capture arguments, if any.
- Arguments passed to the SAM method on each invocation.

**Without captures**, the factory does not need to take capture arguments. With captures, the factory target has corresponding parameters, and lambda evaluation supplies those values.

You should not assume a non-capturing lambda is always a singleton or that a capturing lambda always creates a new object on every evaluation; identity and allocation are implementation details not guaranteed in that way.

## 7. The effectively final rule when capturing local variables

A local variable referenced inside a lambda must be **final or effectively final**:

~~~java
int base = 10;
IntUnaryOperator addBase = value -> value + base; // Valid
~~~

The following example is invalid:

~~~java
int base = 10;
IntUnaryOperator addBase = value -> value + base;
base++; // Compile error: base is no longer effectively final
~~~

Reason: a lambda captures local values according to language rules, rather than creating a binding that allows the lambda to mutate the local variable later.

If capturing an object reference:

~~~java
List<String> names = new ArrayList<>();
Runnable addName = () -> names.add("Ada");
addName.run();
System.out.println(names);
~~~

The variable **names** is not reassigned, so it is effectively final. **The object it references can still be mutable**; the effectively final rule does not make the object immutable and does not automatically provide thread safety.

If multiple threads modify a captured object concurrently, synchronization, a concurrent collection, or an appropriate state management design is still required.

## 8. `this` in a lambda differs from an anonymous class

In a lambda, **this** means **this of the enclosing scope**, not a new instance representing the lambda:

~~~java
class Service {
    private final String name = "billing";

    Runnable task() {
        return () -> System.out.println(this.name);
    }
}
~~~

In the lambda above, `this` is the Service object.

An anonymous class has different semantics:

~~~java
Runnable task = new Runnable() {
    @Override
    public void run() {
        System.out.println(this.toString());
    }
};
~~~

In an anonymous class, `this` refers to the anonymous class instance. This is an important difference when refactoring code from an anonymous class to a lambda.

A lambda also cannot declare constructors or instance fields like a regular class. If you need an object with complex state/method lifecycles, a concrete class may express intent more clearly.

## 9. invokedynamic is the JVM's dynamic linkage instruction

**invokedynamic** is a JVM bytecode instruction added in Java 7. It allows a call site to be linked by a **bootstrap method**, instead of selecting the target only through regular static/virtual method invocation.

In Java 8, javac uses invokedynamic to support lambda expressions and method references.

The general flow can be understood as:

~~~text
Java source:
    Function<String, String> f = String::trim;
                  |
                  v
Compiler generates class file:
    CONSTANT_InvokeDynamic
    BootstrapMethods
    MethodHandle / MethodType / static arguments
                  |
                  v
JVM resolves dynamic call site:
    invokes bootstrap method
                  |
                  v
CallSite + target MethodHandle
                  |
                  v
Create/capture function object
                  |
                  v
Invoke SAM method when application uses object
~~~

**invokedynamic is not a Java API that you call directly like a normal method.** It is an instruction in bytecode; Java source uses lambdas/method references, while the compiler and JVM create/link the call site.

Nor should invokedynamic be equated with reflection. It is a JVM-level dynamic linkage mechanism with its own type descriptors and bootstrap protocol.

## 10. Dynamic call sites and bootstrap methods

Each **invokedynamic** location in bytecode is a specific **dynamic call site**. In the class file, call site information is associated with:

- An invocation name.
- A MethodType describing the call site's signature.
- A bootstrap method handle.
- Static bootstrap arguments in class-file metadata.

When the JVM resolves the call site, the bootstrap method is called to return a **CallSite**. The CallSite holds a target MethodHandle with a type compatible with the dynamic call site's descriptor.

After the call site is linked, subsequent executions go through the linked target. The bootstrap is not a call re-executed like the lambda body on every SAM invocation.

**Distinguish three moments:**

1. **Linkage:** the JVM resolves the call site and calls the bootstrap method.
2. **Capture:** the call site's target is called to create/supply the function object, along with capture values if any.
3. **Invocation:** the application calls the SAM method on the function object; the implementation method is executed.

One bootstrap site can be used multiple times to capture function objects. Once created, a function object can also receive multiple invocations.

## 11. BootstrapMethods and the constant pool in a class file

A class file can contain a **CONSTANT_InvokeDynamic** constant pool entry and an attribute named **BootstrapMethods**.

BootstrapMethods stores:

- The method handle of the bootstrap method.
- The list of static arguments passed to the bootstrap.
- Information for the JVM to resolve the dynamic call site.

For lambdas, static arguments typically describe the SAM method type, the implementation method handle, and the dynamic method type to apply.

In **javap -v** output, you will commonly see entries like:

~~~text
InvokeDynamic
BootstrapMethods
REF_invokeStatic java/lang/invoke/LambdaMetafactory.metafactory
REF_invokeStatic java/lang/invoke/LambdaMetafactory.altMetafactory
~~~

Names like **lambda$...** sometimes appear as synthetic implementation methods generated by the compiler for the lambda body. Specific names and layouts can vary across compilers and versions.

**Do not write production code that depends on synthetic method names, constant-pool indices, or runtime class names of lambdas.** They are compiler/VM details.

## 12. What does LambdaMetafactory do?

**java.lang.invoke.LambdaMetafactory** is a final class providing methods that help create function objects implementing one or more interfaces by delegating to a **MethodHandle**.

The primary methods are:

~~~java
LambdaMetafactory.metafactory(...)
LambdaMetafactory.altMetafactory(...)
~~~

**metafactory** is the standard, simpler version. **altMetafactory** expands configurability, for example:

- The function object can implement additional marker interfaces.
- Additional bridge method signatures can be generated.
- The function object can be requested to be Serializable.

The Javadoc describes the three phases **linkage, capture, and invocation**. The returned CallSite acts as a factory creating function objects; the implementation method is referenced by a MethodHandle.

**The API has existed since Java 8 (Since 1.8)** and was designed to support the evaluation of lambda expressions and method references in the Java language.

## 13. Six parameters of metafactory

Standard signature:

~~~java
public static CallSite metafactory(
        MethodHandles.Lookup caller,
        String interfaceMethodName,
        MethodType factoryType,
        MethodType interfaceMethodType,
        MethodHandle implementation,
        MethodType dynamicMethodType)
        throws LambdaConversionException;
~~~

Meaning:

| Parameter | Meaning |
| --- | --- |
| **caller** | Lookup context and access privileges of the caller class |
| **interfaceMethodName** | Name of the SAM method to implement |
| **factoryType** | Signature of the CallSite target; parameters are capture variables, return type is the target interface |
| **interfaceMethodType** | Signature of the interface's SAM method |
| **implementation** | Direct MethodHandle to the method/constructor implementing the logic |
| **dynamicMethodType** | Signature checked at invocation; usually identical to interfaceMethodType in simple cases |

A common point of confusion is that **factoryType is not the SAM signature**. FactoryType describes creating the object; interfaceMethodType describes the method called on the object.

The implementation handle may accept extra capture parameters. These parameters are placed in the factory target before the SAM method arguments when the implementation is called.

If parameter/return types do not satisfy LambdaMetafactory's adaptation rules, linkage can fail with **LambdaConversionException**.

## 14. MethodHandle, MethodType, and CallSite

Three important types in the **java.lang.invoke** package:

**MethodHandle** is a typed reference to callable behavior. It can reference a static method, instance method, constructor, or certain other invocation forms.

**MethodType** precisely describes the parameter type list and return type of a method handle or call site.

**CallSite** holds the target MethodHandle linked to a dynamic call site. Its target must have a type compatible with the descriptor required by the JVM.

Example creating a MethodHandle to a static method:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle handle = lookup.findStatic(
        Calculator.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));
~~~

The snippet above requires a Calculator class with a **static int add(int a, int b)** method. It is an illustrative snippet, not a standalone program.

**MethodHandle has its own type checking.** Using invokeExact requires an exact invocation type; if the compile-time type does not match the MethodHandle type, you can get **WrongMethodTypeException**. invoke allows broader adaptation.

## 15. Understanding factoryType through a capture example

Suppose we have a functional interface:

~~~java
@FunctionalInterface
interface Formatter {
    String format(String value);
}
~~~

The implementation method needs a captured prefix and a value from the SAM:

~~~java
static String addPrefix(String prefix, String value) {
    return prefix + value;
}
~~~

The signatures take the form:

~~~text
factoryType:
    (String capturedPrefix) -> Formatter

interfaceMethodType:
    (String value) -> String

implementation:
    (String prefix, String value) -> String

dynamicMethodType:
    (String value) -> String
~~~

When the factory target receives **"Hello, "**, it creates a Formatter that has captured that prefix. When the caller calls **formatter.format("JVM")**, the implementation receives two arguments in the order **captured prefix** then **value from SAM**.

This is why an implementation method can have more parameters than the SAM method. Capture arguments are part of the factory signature, not parameters that the caller must pass each time format is called.

## 16. altMetafactory: bridge methods, marker interfaces, and Serializable

**altMetafactory** is a more general version of metafactory. It takes an Object array of arguments with additional metadata and flags.

Three notable flags:

| Flag | Purpose |
| --- | --- |
| **FLAG_BRIDGES** | Requests additional method signatures that need to bridge to the implementation |
| **FLAG_MARKERS** | Requests that the function object implement additional interfaces |
| **FLAG_SERIALIZABLE** | Requests that the function object be Serializable |

Example of a lambda target that is an intersection of Runnable and Serializable:

~~~java
Runnable task = (Runnable & Serializable) () -> {
    System.out.println("run");
};
~~~

Javac can use **altMetafactory** to create an object implementing both Runnable and Serializable. In javap -v output, you can see the bootstrap method pointing to LambdaMetafactory.altMetafactory.

**Do not serialize lambdas as a durable application data format.** Serializable lambdas use **SerializedLambda** and require **$deserializeLambda$** support in the capturing class. Changing class names, method names, or implementation structure can affect deserialization capability; if long-term storage is needed, define an explicit DTO/schema/version.

## 17. Runnable Java program: lambda, method reference, and metafactory

Create the file **LambdaInvokeDynamicDemo.java**. The program uses Java 8 syntax and can compile on JDK 8 and later. Direct calls to LambdaMetafactory are included in the example to study how linkage parameters relate to each other; **ordinary applications should write lambdas/method references and let the compiler generate the bootstrap call sites**.

~~~java
import java.io.Serializable;
import java.lang.invoke.CallSite;
import java.lang.invoke.LambdaMetafactory;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

public class LambdaInvokeDynamicDemo {
    @FunctionalInterface
    public interface Formatter {
        String format(String value);
    }

    private static String addPrefix(String prefix, String value) {
        return prefix + value;
    }

    private static Formatter createWithMetafactory(String prefix)
            throws Throwable {
        MethodHandles.Lookup caller = MethodHandles.lookup();
        MethodHandle implementation = caller.findStatic(
                LambdaInvokeDynamicDemo.class,
                "addPrefix",
                MethodType.methodType(
                        String.class, String.class, String.class));

        CallSite factory = LambdaMetafactory.metafactory(
                caller,
                "format",
                MethodType.methodType(Formatter.class, String.class),
                MethodType.methodType(String.class, String.class),
                implementation,
                MethodType.methodType(String.class, String.class));

        return (Formatter) factory.getTarget().invokeExact(prefix);
    }

    public static void main(String[] args) throws Throwable {
        int factor = 3;
        IntUnaryOperator multiply = value -> value * factor;
        Function<String, String> trim = String::trim;
        Formatter formatter = createWithMetafactory("Hello, ");

        Runnable serializableLambda =
                (Runnable & Serializable) () -> { };

        System.out.println("capturing lambda: " +
                multiply.applyAsInt(7));
        System.out.println("method reference: [" +
                trim.apply("  Java  ") + "]");
        System.out.println("manual metafactory demo: " +
                formatter.format("JVM"));
        System.out.println("serializable intersection: " +
                (serializableLambda instanceof Serializable));
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 LambdaInvokeDynamicDemo.java
java LambdaInvokeDynamicDemo
~~~

**Verified stdout:**

~~~text
capturing lambda: 21
method reference: [Java]
manual metafactory demo: Hello, JVM
serializable intersection: true
~~~

You can compile the same source targeting Java 8 using a newer JDK:

~~~bash
javac -Xlint:-options --release 8 LambdaInvokeDynamicDemo.java
java -cp . LambdaInvokeDynamicDemo
~~~

On an actual JDK 8, use **javac LambdaInvokeDynamicDemo.java** and **java LambdaInvokeDynamicDemo**; the --release option was added in later JDKs.

**Explanation of the direct metafactory part:**

- **lookup.findStatic(...)** creates a direct MethodHandle to addPrefix(String,String).
- **factoryType** is (String)Formatter, because prefix is the capture argument.
- **interfaceMethodType** is (String)String, matching the Formatter.format signature.
- The implementation handle takes two Strings: the captured prefix and the value from the invocation.
- **factory.getTarget()** is a MethodHandle that creates a Formatter; invokeExact(prefix) performs the capture.

**Limitation:** direct invocation of LambdaMetafactory here is a lab for understanding linkage. The Javadoc warns that uses other than evaluating lambda expressions/method references in the Java language are outside the intended design and behavior is not guaranteed as a general-purpose factory API.

## 18. Using javap to inspect invokedynamic in the class file

After compiling, run:

~~~bash
javap -classpath . -c -v -p LambdaInvokeDynamicDemo
~~~

Options:

- **-c:** displays the bytecode of each method.
- **-v:** displays the constant pool, bootstrap methods, and detailed metadata.
- **-p:** also displays private members.

With the tested JDK compiler targeting Java 8, the key sections look like:

~~~text
major version: 52

InvokeDynamic #0:applyAsInt:(I)Ljava/util/function/IntUnaryOperator;
InvokeDynamic #1:apply:()Ljava/util/function/Function;
InvokeDynamic #2:run:()Ljava/lang/Runnable;

BootstrapMethods:
  REF_invokeStatic java/lang/invoke/LambdaMetafactory.metafactory
  REF_invokeStatic java/lang/invoke/LambdaMetafactory.metafactory
  REF_invokeStatic java/lang/invoke/LambdaMetafactory.altMetafactory
~~~

**Major version 52** is a Java 8 class file. The three call sites illustrate:

- **applyAsInt:(I)IntUnaryOperator:** the factory accepts one int capture (factor).
- **apply:()Function:** the method reference String::trim requires no capture arguments.
- **run:()Runnable:** the lambda targets an intersection with Serializable; the compiler uses altMetafactory.

BootstrapMethods also contains the implementation MethodHandle. For the capturing lambda, the tested output shows a synthetic method of the form **lambda$main$0:(II)I**, taking the captured factor and the input to applyAsInt.

**Treat this only as representative output.** Constant-pool indices, synthetic method names, and class-file layout can change across javac versions. Do not hard-code these names in applications.

## 19. Why is lambda identity not guaranteed?

The JLS allows the runtime to **create a new object or reuse an existing object** when evaluating a lambda. The identity of the result is unpredictable across implementations or across evaluations.

Therefore, do not write logic relying on:

~~~java
Runnable first = () -> System.out.println("x");
Runnable second = () -> System.out.println("x");

boolean same = first == second; // No identity contract to rely on.
~~~

You should also avoid:

- Using a lambda as a monitor in synchronized.
- Using System.identityHashCode(lambda) as a durable ID.
- Relying on lambda.getClass().getName() to identify the kind of logic.
- Relying on a lambda's toString() to format data.

If stable identity is needed, create an explicit domain object/key. If functions need to be cached, design a cache with its own key and lifecycle rather than relying on the runtime identity of a lambda.

## 20. Does capturing always mean allocating a new object?

No. The JLS and LambdaMetafactory allow the implementation to choose a new object or an existing instance. In some situations, a non-capturing lambda may be reused. With a capturing lambda, the factory receives capture arguments; the runtime may optimize as permitted by the implementation.

**Do not infer the following rules:**

- Every lambda expression always creates a new class.
- Every time execution passes a lambda line, a new object is always allocated.
- A non-capturing lambda is guaranteed to be a singleton.
- A capturing lambda always allocates exactly one object per call.
- invokedynamic automatically makes code faster than every anonymous class.

The JIT may inline or optimize some cases, but performance depends on workload, JVM, escape analysis, allocation, and call pattern. If performance is a real requirement, measure with an appropriate benchmark (such as JMH) instead of guessing from syntax.

## 21. How do lambdas, anonymous classes, and method references differ?

| Aspect | Lambda | Anonymous class | Method reference |
| --- | --- | --- | --- |
| Purpose | Concisely define SAM behavior | Create an unnamed class instance, can add state/methods | Reference an existing method/constructor |
| Target | Functional interface | Class or interface | Functional interface |
| this | `this` of the enclosing scope | `this` of the anonymous object | Per the referenced receiver |
| Own fields | Cannot declare like a class | Can declare fields | No |
| Runtime implementation | Compiler/JVM flexible | Anonymous class in class file | Usually same lambda linkage mechanism |
| When appropriate | Small behavior, passing callbacks | Need dedicated state/object behavior | A method already has the exact logic |

Not every anonymous class should be converted into a lambda. If an anonymous class uses multiple fields, overrides multiple methods, needs its own `this`, or has a clear object structure, a concrete class may be easier to understand and maintain.

A method reference is appropriate when the body simply forwards to an existing method. If validation, logging, or transformation is needed, a lambda usually expresses it better.

## 22. Bridge methods and generic functional interfaces

A generic functional interface can undergo **type erasure** during compilation:

~~~java
Function<String, Integer> parseLength = text -> text.length();
~~~

In source, apply is seen as taking String and returning Integer. In bytecode after erasure, the generic signature of Function uses Object. The compiler/runtime must ensure casting and adaptation match the chosen types.

**LambdaMetafactory.altMetafactory** supports FLAG_BRIDGES to request additional method signatures needed for bridging/adaptation when a function object must implement multiple VM method signatures corresponding to one logical method.

**Do not write bridge methods manually just because you see them in javap.** Bridges are a signature compatibility mechanism, typically generated by the compiler/runtime to preserve generic/erasure semantics. Read the source contract and target functional interface before drawing conclusions.

## 23. Common exceptions and linkage errors

Several errors can appear at different stages:

| Error | Typical stage | Cause |
| --- | --- | --- |
| **IllegalAccessException** | Finding MethodHandle | Lookup lacks access privileges to the method/constructor |
| **LambdaConversionException** | Calling metafactory directly | Factory/SAM/implementation MethodTypes violate linkage invariants |
| **WrongMethodTypeException** | Invoking MethodHandle | Compile-time type of invokeExact does not match method handle type |
| **ClassCastException** | Invocation/adaptation | Runtime value does not match the required type |
| **BootstrapMethodError** | JVM resolves invokedynamic | Bootstrap method failed, did not return an appropriate CallSite, or linkage failed |
| **NullPointerException** | Executing lambda body or dereferencing capture | Null captured object/reference |

**BootstrapMethodError is not a normal business error of the lambda body.** It reports a failure linking the bootstrap call site. When it occurs, inspect the cause to find the underlying error such as LambdaConversionException or WrongMethodTypeException.

Lambda bodies also follow the checked exception rules of the functional interface. For example, **Runnable.run()** declares no checked exceptions; **Callable.call()** declares throws Exception. If a referenced method throws a checked exception incompatible with the SAM target, the compiler will report an error or require a wrapper/functional interface with matching throws.

Do not use catch(Throwable) to swallow all lambda errors in an application. Only catch error types that the layer can sensibly handle; linkage errors usually require fixing code/compiler/provider/configuration.

## 24. Lambda serialization: enable only when clearly needed

A lambda is **not Serializable by default** just because it implements a functional interface. You can choose an intersection target:

~~~java
Runnable task = (Runnable & Serializable) () -> work();
~~~

When the target interface is Serializable (or an intersection type containing Serializable), the lambda object can be created as serializable. The compiler may use **altMetafactory** and the corresponding flag.

The serialization mechanism uses **SerializedLambda**, and the capturing class requires the helper method **$deserializeLambda$**. Captured values must also be suitable for serialization.

**Do not use serialized lambdas as a long-term storage or communication format between application versions** without an explicit compatibility contract. Changing method names, class names, capture structures, or compiler output can affect deserialization.

If you need to persist a task or callback, store a **task identifier + DTO parameters + schema version**, then map to an implementation using a registry at runtime. That is a more durable contract than depending on lambda implementation details.

## 25. Common mistakes and how to check them

1. **Thinking a lambda is a standalone method.** It is an expression that produces an object of a functional interface.
2. **Thinking the body runs immediately on lambda assignment.** The body runs when the SAM method is called.
3. **Not identifying the target type.** A lambda needs a functional interface target type in an assignment/invocation/cast context.
4. **An interface with multiple abstract methods.** It is no longer a suitable SAM target, except for methods accounted for under functional interface rules.
5. **Capturing a local variable and then reassigning it.** Locals must be final/effectively final.
6. **Thinking effectively final makes an object immutable.** It only restricts reassigning the variable, not locking object state.
7. **Using `this` as if the lambda had its own instance.** Lambdas use lexical `this` from the enclosing scope.
8. **Thinking invokedynamic directly calls the lambda body.** The call site typically creates/captures the function object; SAM invocation calls the implementation.
9. **Thinking the bootstrap method runs on every SAM call.** Bootstrap handles call-site linkage; the target is used after linkage.
10. **Thinking every lambda always generates a separate class file.** Implementation classes/objects are runtime details.
11. **Thinking non-capturing lambdas are always singletons.** There is no identity guarantee.
12. **Comparing lambdas with ==.** The JLS does not guarantee identity.
13. **Using a lambda as a monitor.** Identity is not stable across implementations/evaluations.
14. **Thinking invokedynamic is only for lambdas.** It is a general-purpose dynamic linkage mechanism of the JVM.
15. **Thinking all compilers must generate the exact same bytecode.** The JLS allows implementation flexibility; javap output depends on the compiler.
16. **Confusing factoryType with SAM MethodType.** FactoryType contains capture parameters and returns the functional interface.
17. **Passing a MethodHandle with the wrong type to metafactory.** Linkage invariants can fail.
18. **Calling invokeExact with an inaccurate type.** You may get WrongMethodTypeException.
19. **Using direct LambdaMetafactory as a general-purpose callback creation API.** The Javadoc states that uses beyond evaluating lambdas/method references are outside the intended design.
20. **Relying on lambda$... names or hidden implementation classes.** These are compiler/runtime details.
21. **Enabling Serializable for all lambdas.** Serialization has overhead, security, and compatibility implications.
22. **Assuming the serializable tag guarantees captured objects are serializable.** Capture values must also satisfy the conditions.
23. **Thinking a lambda creates a thread.** It only describes behavior; an executor/thread determines execution.
24. **Thinking capturing a mutable object is automatically thread-safe.** Separate concurrency control is needed.
25. **Optimizing performance by intuition.** Measure real workloads with an appropriate benchmark.

## 26. Learning and debugging checklist with tools

When you need to understand a specific lambda, follow this order:

1. Identify the **target functional interface type** and SAM method.
2. Note the input/output types of the SAM.
3. Identify which variables the lambda **captures**.
4. Check whether local captures are effectively final.
5. Compile with the desired target JDK.
6. Use **javap -c -v -p** to inspect invokedynamic, constant pool, and BootstrapMethods.
7. Find the bootstrap method: LambdaMetafactory.metafactory or altMetafactory.
8. Inspect static arguments to determine SAM MethodType, implementation MethodHandle, and dynamic MethodType.
9. Identify which capture parameters the factory signature has.
10. Use synthetic classes/methods in the output only as debugging clues, not as an API contract.
11. If there is a linkage error, read the BootstrapMethodError cause.
12. If there is an invocation error, check MethodType, access, and adaptation.
13. If there is a performance issue, benchmark both baseline and actual implementation.
14. If there is serialization, verify SerializedLambda/captured values and version compatibility.

**Sample commands:**

~~~bash
javac --release 17 -d out LambdaInvokeDynamicDemo.java
java -cp out LambdaInvokeDynamicDemo
javap -classpath out -c -v -p LambdaInvokeDynamicDemo
~~~

For a Java 8 target, use **javac --release 8** on a newer JDK or javac directly on JDK 8. Java 8 class files have major version **52**; class files must be run on a JVM supporting the corresponding version.

## 27. Exercises with answers

**1.** What type does the lambda x -> x * 2 need so the compiler knows x is an int?  
**Answer:** A target functional interface such as IntUnaryOperator or a cast/assignment with a matching type.

**2.** Does a lambda body run at variable assignment time or when the SAM is called?  
**Answer:** When the SAM method is called; lambda evaluation creates/supplies the function object.

**3.** Does Runnable r = () -> work() automatically create a thread?  
**Answer:** No. It is only a Runnable object; it must be handed to a Thread/Executor to run on a thread.

**4.** Why is int factor=2; lambda x -> x*factor valid?  
**Answer:** factor is effectively final.

**5.** Can factor be reassigned after the lambda captures it?  
**Answer:** No, the compiler reports an error because factor is no longer effectively final.

**6.** Inside a lambda in an instance method, what is `this`?  
**Answer:** `this` of the enclosing instance, not a separate object of the lambda.

**7.** Which Java version added invokedynamic?  
**Answer:** Java 7; Java 8 uses it in javac to support lambdas/method references.

**8.** Which version introduced LambdaMetafactory?  
**Answer:** Java 8 (Since 1.8).

**9.** What type does a bootstrap method return?  
**Answer:** CallSite or a subtype of CallSite per the JVM linkage contract.

**10.** What does factoryType describe?  
**Answer:** The factory target signature, in which parameters are capture values and the return type is the functional interface.

**11.** What does interfaceMethodType describe?  
**Answer:** The signature of the SAM method to implement.

**12.** What is the implementation argument of metafactory?  
**Answer:** A direct MethodHandle to the method/constructor containing the implementation behavior.

**13.** When are capture values passed?  
**Answer:** When the CallSite's target factory is called to create/capture the function object.

**14.** When is the lambda body executed?  
**Answer:** When the function object's SAM method is called.

**15.** What additional features does altMetafactory support?  
**Answer:** Bridge method signatures, marker interfaces, and Serializable via flags.

**16.** Why shouldn't lambda1 == lambda2 be used to determine whether two lambdas represent the same logic?  
**Answer:** Lambda identity is not guaranteed by the JLS; the runtime may create new instances or reuse existing ones.

**17.** What information does javap -v help find?  
**Answer:** Constant pool, InvokeDynamic entries, BootstrapMethods, method handles, and method types.

**18.** What might a BootstrapMethodError indicate?  
**Answer:** The bootstrap method or linkage of the dynamic call site failed; inspect the cause to find the root error.

**19.** Should you call LambdaMetafactory manually in every application to create callbacks?  
**Answer:** No. The API is designed primarily as a bootstrap for lambdas/method references; regular source lambdas are easier to read and handled by the compiler.

**20.** Is a serializable lambda suitable as a long-term storage protocol?  
**Answer:** No; use an explicit DTO/schema/version.

## 28. Current official Java documentation

- **LambdaMetafactory (Java SE 26):** describes linkage/capture/invocation, metafactory, altMetafactory, flags, type invariants, and API note: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/LambdaMetafactory.html
- **MethodHandle (Java SE 26):** invocation, invokeExact, adaptation, and method handle types: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html
- **MethodHandles.Lookup (Java SE 26):** lookup context, access privileges, and findStatic/findVirtual: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- **MethodType (Java SE 26):** describes parameter/return types of method handles and call sites: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html
- **CallSite (Java SE 26):** dynamic call site target and CallSite forms: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/CallSite.html
- **Java Language Specification, §9.8:** functional interface: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html
- **Java Language Specification, §15.27:** lambda parameters, body, target typing, and runtime evaluation/identity: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html
- **Java Virtual Machine Specification, §6.5 invokedynamic:** dynamic call site and bootstrap resolution: https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-6.html
- **Java Virtual Machine Specification, §4.7.23 BootstrapMethods:** class-file attribute storing bootstrap methods and static arguments: https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html
- **Oracle Java 8 VM Guide — Support for Non-Java Languages:** describes bootstrap methods, CallSite, and invokedynamic: https://docs.oracle.com/javase/8/docs/technotes/guides/vm/multiple-language-support.html

**Verification level of the example:** LambdaInvokeDynamicDemo.java was compiled and run targeting Java 17 and Java 8. Output from both runs was identical. javap -v -p on the major version 52 class file confirmed invokedynamic sites for capturing lambda, method reference, and serializable intersection; BootstrapMethods pointed to metafactory and altMetafactory. Synthetic method names and constant-pool indices are output of the tested compiler, not a guarantee across all JDKs.

**Conclusion:** source lambdas represent behavior via functional interfaces; javac uses invokedynamic to create dynamic call sites; LambdaMetafactory links call sites with MethodHandles and creates function objects. Separating **linkage, capture, and invocation** helps when reading bytecode, debugging MethodType/BootstrapMethodError failures, and avoiding reliance on runtime details not guaranteed by Java.
