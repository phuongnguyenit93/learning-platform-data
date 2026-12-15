# String Concatenation via invokedynamic and StringConcatFactory in Java

Since Java 9, the Java compiler uses the **invokedynamic** mechanism for ordinary string concatenation expressions. The dynamic call is linked to bootstrap methods in **StringConcatFactory**, allowing the JVM to choose an implementation suited to the data types and optimize it at runtime.

As a result, source code can continue to be written naturally with the string concatenation operator, while the compiler and JVM gain additional information to optimize converting operands into strings. Typical applications should continue using the + operator for clearly structured concatenation expressions; StringConcatFactory is the underlying mechanism used by the compiler and also an API for specialized dynamic call site construction.

## 1. String concatenation in the Java language

The + operator performs concatenation when one operand is of type String. For example:

~~~java
String message = "User " + name + " has " + count + " items.";
~~~

The expression still obeys Java semantics:

- Operands are evaluated in left-to-right order.
- Non-String values are converted to a string representation according to Java string conversion rules.
- A null reference value is represented as the string "null".
- If there is no String operand, + may still be arithmetic addition.
- The result of the concatenation expression is a String.

Strings can be concatenated with primitives, objects, method call results, and constants. The compiler must preserve the observable result of the expression when translating it into bytecode.

Example:

~~~java
String user = "An";
int score = 95;
String message = "user=" + user + ", score=" + score;
~~~

Source code does not need to call StringConcatFactory directly. Since Java 9, javac can emit an invokedynamic instruction for this expression and let the JVM link the call when needed.

## 2. What is invokedynamic?

**invokedynamic** is a JVM bytecode instruction used to invoke a method through a call site linked by a bootstrap method. Unlike a normal method invocation with a direct symbolic reference to the target method, invokedynamic describes the call type and specifies a bootstrap method to create a CallSite.

For string concatenation, the compiler emits an invokedynamic whose descriptor reflects the operands and the String return type. For example, a call site may have the type:

~~~text
(String, int)String
~~~

It takes a String and an int, then returns a String.

When the JVM links the call site for the first time, it invokes the bootstrap method with the following key information:

1. **Lookup:** a MethodHandles.Lookup object representing the lookup context of the class containing the call site.
2. **Name:** the call site name.
3. **MethodType:** the parameter types and return type of the dynamic call.
4. **Bootstrap arguments:** static constants stored with the call site, depending on the bootstrap method.

The bootstrap method returns a CallSite whose target is compatible with the MethodType. The JVM uses that target for subsequent executions of the call site.

~~~text
Java source code
   |
   | javac
   v
Bytecode with invokedynamic
   |
   | first-time linkage
   v
Bootstrap method
   |
   | StringConcatFactory
   v
CallSite with target MethodHandle
   |
   | subsequent invocations
   v
Create String per Java semantics
~~~

Key point: invokedynamic is not a string concatenation algorithm. It is a dynamic call linkage mechanism. StringConcatFactory provides specialized bootstrap methods for creating call sites for string concatenation.

## 3. Role of StringConcatFactory

StringConcatFactory resides in package java.lang.invoke and has been provided since Java 9. The API has two primary bootstrap methods:

~~~java
CallSite makeConcat(
    MethodHandles.Lookup lookup,
    String name,
    MethodType concatType
)
~~~

~~~java
CallSite makeConcatWithConstants(
    MethodHandles.Lookup lookup,
    String name,
    MethodType concatType,
    String recipe,
    Object... constants
)
~~~

Both return a CallSite capable of performing string concatenation according to the type declared in concatType.

### makeConcat

makeConcat is used when every part of the result comes from the dynamic parameters of the call site. The return type of concatType is String; the parameters are the values to be concatenated.

Example type:

~~~text
(String, int, boolean)String
~~~

The call site accepts three dynamic arguments and produces a string from those values.

### makeConcatWithConstants

makeConcatWithConstants allows combining:

- Dynamic arguments passed when invoking the call site.
- Constants passed to the bootstrap method at linkage time.
- Fixed text embedded directly in the recipe.

This fits expressions such as:

~~~text
"user=" + user + "; status=ACTIVE; count=" + count
~~~

The compiler can represent the fixed text and constants directly in bootstrap arguments, while user and count are dynamic arguments on each call.

## 4. Recipe: distinguishing dynamic arguments and constants

A recipe is a string describing the order of parts that form the result. Besides ordinary text characters, a recipe uses two special markers:

| Marker | Meaning |
|---|---|
| U+0001, written in Java code as \u0001 | Replaced by the next dynamic argument of the call site |
| U+0002, written in Java code as \u0002 | Replaced by the next constant in the bootstrap constants array |

Example recipe:

~~~java
"user=\u0001; status=\u0002; count=\u0001"
~~~

With MethodType:

~~~text
(String, int)String
~~~

and constants:

~~~java
new Object[] {"ACTIVE"}
~~~

the parts are assembled in order:

1. Fixed text "user=".
2. First dynamic argument, of type String.
3. Fixed text "; status=".
4. First constant, value "ACTIVE".
5. Fixed text "; count=".
6. Second dynamic argument, of type int.

If invoked with ("An", 3), the result is:

~~~text
user=An; status=ACTIVE; count=3
~~~

The number of U+0001 markers must match the number of dynamic arguments in MethodType. The U+0002 markers must match the provided bootstrap constants. The recipe and constants list must be constructed in sync; if the count or data types mismatch, call site creation may fail.

The marker characters are control characters, not two-character strings consisting of a backslash and a digit. When reading bytecode with javap, they are typically displayed in escaped form for readability.

## 5. MethodType defines the call site contract

MethodType describes the exact invocation signature:

~~~java
MethodType type =
    MethodType.methodType(String.class, String.class, int.class);
~~~

This type is equivalent to:

~~~text
(String, int)String
~~~

For StringConcatFactory:

- The return type must be String.
- The parameters are the dynamic values used in the concatenation.
- Each argument's type determines how that value is converted to a string.
- The parameter count must match the recipe if using makeConcatWithConstants.

MethodType is not only for compile-time checking. It is part of the linkage contract between invokedynamic, the bootstrap method, and the CallSite.

When constructing a call site manually, create the MethodType with the exact actual types of the arguments. Do not rely on implicit casts by the Java compiler at the call site to fix an incorrect descriptor.

## 6. Call site linkage workflow

A string concatenation expression translated by the compiler into invokedynamic typically goes through the following steps:

1. **Compiler analyzes the expression:** identifies dynamic operands, fixed text parts, and data types.
2. **Compiler creates a constant-pool entry:** an InvokeDynamic entry referencing the bootstrap method and the call site descriptor.
3. **JVM encounters the call site:** when the invokedynamic instruction is executed for the first time, the JVM begins the linkage process.
4. **Bootstrap method runs:** StringConcatFactory receives Lookup, the call site name, MethodType, and bootstrap arguments.
5. **CallSite is returned:** the call site's target has a type compatible with the descriptor.
6. **Call site is used:** subsequent invocations go through the linked target; JIT can further optimize the hot path.

Linkage does not mean every string concatenation must invoke the bootstrap method again. The bootstrap method sets up the call site; the call site's target is used for subsequent calls.

## 7. Why does Java 9 use invokedynamic for string concatenation?

JEP 280 introduced this implementation to improve optimization capabilities for string concatenation. The compiler does not need to hardcode a specific sequence of bytecode operations for every expression. Instead, it describes the concatenation via a typed call site and lets StringConcatFactory/JVM choose the implementation.

Design benefits:

- **Compiler emits more stable bytecode:** concatenation implementation details are not baked into every instruction sequence.
- **JVM receives richer context:** the bootstrap receives the types of all operands and the expression structure.
- **Runtime-specific optimization:** the JVM can select a strategy suited to primitive, reference, and constant data.
- **JIT can optimize the call site:** hot execution paths can be inlined or optimized based on runtime information.
- **Semantic compatibility:** expressions must still produce results consistent with Java's string concatenation rules.

Do not interpret these benefits as a guarantee that every string concatenation in every workload is uniformly faster. Actual results still depend on operand count, string sizes, call frequency, allocation, JIT warm-up, and the overall workload.

## 8. Ordinary string concatenation and when to use other APIs

For expressions with a finite, clear number of parts to join, use the + operator:

~~~java
String message = "user=" + user + ", score=" + score;
~~~

This is readable, and modern compilers already handle it via invokedynamic.

For accumulating many parts in a loop, consider StringBuilder to clearly express a buffer updated across multiple steps:

~~~java
StringBuilder result = new StringBuilder();

for (String part : parts) {
    if (result.length() > 0) {
        result.append(", ");
    }
    result.append(part);
}

String joined = result.toString();
~~~

For elements with a delimiter, dedicated APIs can be clearer:

~~~java
String joined = String.join(", ", parts);
~~~

Or use StringJoiner when prefix/suffix are needed:

~~~java
StringJoiner joiner = new StringJoiner(", ", "[", "]");
joiner.add("red");
joiner.add("green");
joiner.add("blue");

String colors = joiner.toString();
~~~

Choose the API based on the structure of the task and readability, not solely on assumptions about allocation counts. Do not manually call StringConcatFactory for ordinary concatenation; the compiler already does that.

## 9. Calling StringConcatFactory directly

In libraries that build call sites or specialized runtime tools, you can invoke the bootstrap method and obtain a MethodHandle from the CallSite.

Example:

~~~java
MethodType type =
    MethodType.methodType(String.class, String.class, int.class);

CallSite callSite = StringConcatFactory.makeConcatWithConstants(
    MethodHandles.lookup(),
    "concat",
    type,
    "user=\u0001; status=\u0002; count=\u0001",
    "ACTIVE"
);

MethodHandle target = callSite.dynamicInvoker();
String result = (String) target.invokeExact("An", 3);
~~~

Here:

- Lookup is the lookup context of the current class.
- The call site name is "concat".
- MethodType declares two dynamic arguments String and int, returning String.
- The recipe contains two dynamic argument markers and one constant marker.
- "ACTIVE" is the constant inserted at marker U+0002.
- dynamicInvoker() returns a MethodHandle representing the CallSite's target.

The invokeExact call must match the MethodType exactly. In the example, the first argument is String, the second argument is int, and the result is cast to String.

Calling makeConcatWithConstants directly in the example is an ordinary Java call to the factory to illustrate the bootstrap contract. It does not automatically turn that line into an invokedynamic bytecode instruction. Real invokedynamic instructions appear when the compiler emits a call site in bytecode or when a class file declares the corresponding bootstrap linkage.

## 10. Runnable Java example: compiler and factory

The following program compares two approaches:

- the compiler handling a regular + expression.
- the program calling StringConcatFactory to create a CallSite with a recipe and constant.

~~~java
import java.lang.invoke.CallSite;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.StringConcatFactory;

public class StringConcatIndyExample {
    static String compilerConcat(String name, int count) {
        return "user=" + name + ", count=" + count;
    }

    static String factoryConcat(String name, int count) throws Throwable {
        MethodType type =
            MethodType.methodType(String.class, String.class, int.class);

        CallSite callSite = StringConcatFactory.makeConcatWithConstants(
            MethodHandles.lookup(),
            "concat",
            type,
            "user=\u0001; status=\u0002; count=\u0001",
            "ACTIVE"
        );

        MethodHandle target = callSite.dynamicInvoker();
        return (String) target.invokeExact(name, count);
    }

    public static void main(String[] args) throws Throwable {
        System.out.println("compiler=" + compilerConcat("An", 3));
        System.out.println("factory=" + factoryConcat("An", 3));
    }
}
~~~

Save in file StringConcatIndyExample.java, compile and run with Java 9 or later:

~~~shell
javac --release 9 -Xlint:all StringConcatIndyExample.java
java StringConcatIndyExample
~~~

Exact stdout output:

~~~text
compiler=user=An, count=3
factory=user=An; status=ACTIVE; count=3
~~~

Analysis:

1. compilerConcat uses the + operator. When compiled with Java 9, javac emits an invokedynamic call site for the dynamic concatenation expression.
2. factoryConcat creates a MethodType for two dynamic arguments and a String return value.
3. makeConcatWithConstants links the recipe with an ACTIVE constant.
4. dynamicInvoker obtains the CallSite's MethodHandle; invokeExact invokes the target with exact types.
5. The two approaches produce different results because the factory's recipe includes status=ACTIVE; both follow the semantics described.

## 11. Inspecting bytecode with javap

You can verify that the compiler emits invokedynamic using:

~~~shell
javap -c -v StringConcatIndyExample
~~~

In the output, look for the entries:

~~~text
InvokeDynamic
BootstrapMethods
java/lang/invoke/StringConcatFactory.makeConcatWithConstants
~~~

Part of the bytecode may look like:

~~~text
invokedynamic #... // InvokeDynamic #...:makeConcatWithConstants:(Ljava/lang/String;I)Ljava/lang/String;
~~~

Under BootstrapMethods, you will see a bootstrap handle pointing to:

~~~text
java/lang/invoke/StringConcatFactory.makeConcatWithConstants
~~~

and bootstrap arguments with a recipe containing dynamic/constant markers.

Constant-pool indices such as #7 or #35 may vary by compiler version, class name, and program content. When inspecting, rely on the bootstrap method name, descriptor, and recipe rather than comparing hardcoded index numbers.

You can use javap -c to view bytecode instructions and -v to view the constant pool along with BootstrapMethods. This is how to verify compiler output without guessing from source code.

## 12. Limitations and optimization considerations

StringConcatFactory gives the JVM optimization opportunities, but it does not eliminate the cost of creating the resulting String. Each result still needs a string representation adhering to Java semantics.

When evaluating performance, pay attention to:

- **Allocation:** number and size of resulting strings, as well as any intermediate objects.
- **Operand conversion:** cost of converting objects or primitives to strings.
- **String length:** larger strings incur higher copy and allocation costs.
- **Call frequency:** an expression executed once differs from one inside a hot loop.
- **JIT warm-up:** measurements taken too early may reflect the interpreter path or unstable compilation.
- **GC pressure:** many temporary strings can increase allocation volume and collection activity.
- **Contention:** application performance is also affected by threads and shared resources.

Do not optimize by writing convoluted code merely because you guess the compiler will emit a certain bytecode form. Measure under a representative workload, use a profiler or controlled benchmark, and favor code structure that expresses intent clearly.

When benchmarking, avoid concatenating strings inside the measurement loop without controlling input data, dead-code elimination, and warm-up. Use JMH for microbenchmarks needing reliability, then confirm in the real application.

## 13. Common mistakes

- **Thinking invokedynamic is a concatenation algorithm:** it is a linkage mechanism; StringConcatFactory provides specialized bootstraps.
- **Thinking the bootstrap method runs again for every concatenation:** the bootstrap sets up the CallSite; subsequent calls use the linked target.
- **Confusing recipe markers U+0001 and U+0002:** the former is a dynamic argument, the latter is a bootstrap constant.
- **Mismatch between marker count and MethodType/constants:** call site creation may fail.
- **Declaring the wrong return type in MethodType:** StringConcatFactory requires a String return type.
- **Calling invokeExact with mismatched types:** MethodHandle invocation requires an exact descriptor match.
- **Assuming calling the factory directly is an invokedynamic instruction:** that is a Java API call; invokedynamic is a bytecode instruction with bootstrap linkage.
- **Calling StringConcatFactory manually in business code:** the + operator is usually the clear choice; the compiler already uses the appropriate mechanism.
- **Assuming every + expression is faster than every alternative:** performance depends on workload, allocation, and JIT.
- **Using + to accumulate unboundedly in a loop without measuring:** consider StringBuilder, StringJoiner, or String.join depending on task structure.
- **Comparing constant-pool index numbers across two builds:** indices can change; read the bootstrap name and descriptor instead.
- **Measuring performance with a single run:** warm-up, representative workload, and proper benchmarking tools are needed.

## 14. Official references

- StringConcatFactory — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/StringConcatFactory.html — bootstrap methods, MethodType, recipe, and constants.
- CallSite — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/CallSite.html — target and dynamicInvoker.
- MethodHandle — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html — invokeExact and invocation types.
- Java Virtual Machine Specification, invokedynamic: https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-6.html#jvms-6.5.invokedynamic — linkage and execution of the invokedynamic instruction.
- JEP 280: Indify String Concatenation: https://openjdk.org/jeps/280 — design of string concatenation via invokedynamic since Java 9.
