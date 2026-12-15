# countedLoop and iteratedLoop

MethodHandles.countedLoop and MethodHandles.iteratedLoop are two loop combinators added in Java 9. They create a new MethodHandle representing a loop from component MethodHandles: an initialization handle, a handle determining the iteration count or iterator, and a loop body handle.

Unlike regular for/foreach loops, loop combinators describe control flow using specifically typed MethodHandles. This approach is useful when building MethodHandle combinators, adapters, or pipelines where the body and data source are selected dynamically. For fixed logic in application code, standard Java loops are usually easier to read and maintain.

## 1. Overview of the two combinators

The two main methods available since Java 9:

~~~java
static MethodHandle countedLoop(
        MethodHandle iterations,
        MethodHandle init,
        MethodHandle body
)

static MethodHandle iteratedLoop(
        MethodHandle iterator,
        MethodHandle init,
        MethodHandle body
)
~~~

**countedLoop** runs for a number of iterations determined by a MethodHandle returning int. The counter starts at 0 and increments by 1 after each iteration.

**iteratedLoop** traverses elements provided by an Iterator. If the iterator handle is null, the combinator uses Iterable.iterator() on the input Iterable argument.

Both can maintain an accumulator: a value initialized once, passed into body on each iteration, updated with the value returned by body, and returned when the loop finishes.

## 2. MethodHandle and signature as the loop contract

The supplied handles must have compatible signatures. A signature can be viewed in the form:

~~~text
(returnType) (parameterTypes...)
~~~

For example, a body accepting a String accumulator and an int counter and returning String has type:

~~~text
(String, int)String
~~~

MethodHandles.countedLoop does not accept an arbitrary lambda and infer all types automatically. It inspects the MethodTypes of the handles to determine how to wire them. If the signatures are incompatible, creating the loop handle may throw IllegalArgumentException.

When creating handles via Lookup.findStatic, findVirtual, or other factories, declare the MethodType matching the target method:

~~~java
MethodType.methodType(
        String.class,
        String.class,
        int.class
)
~~~

Here the first argument is the return type; subsequent arguments are the parameter types in order.

## 3. countedLoop with an iteration count

Three-parameter overload:

~~~java
MethodHandles.countedLoop(iterations, init, body)
~~~

There are three handles:

- **iterations**: required, returns int and determines the number of iterations.
- **init**: optional, initializes the accumulator if body returns a non-void value.
- **body**: required, executes once per iteration.

With accumulator type V and external parameters A..., the general signatures are:

~~~text
iterations: (A...)int
init:       (A...)V
body:       (V, int, A...)V
result:     (A...)V
~~~

Body receives the current accumulator first, the zero-based counter next, and then the external parameters. The value returned by body becomes the accumulator for the next iteration.

Equivalent logic example:

~~~java
V value = init(args);
int count = iterations(args);

for (int i = 0; i < count; i++) {
    value = body(value, i, args);
}

return value;
~~~

This is pseudocode illustrating the execution flow. Actual MethodHandles are invoked according to MethodType, not by directly calling Java variables as in the pseudocode.

If body returns void, there is no accumulator:

~~~text
body:   (int, A...)void
result: (A...)void
~~~

In this case body receives only the counter and external parameters.

If iterations returns 0 or a negative number, the condition i < count is false from the start so body does not run. For a body with an accumulator, the initializer still supplies the initial result value.

## 4. countedLoop with a start/end range

Java 9 also provides a four-parameter overload:

~~~java
MethodHandles.countedLoop(start, end, init, body)
~~~

Both start and end handles return int. The counter runs from start, inclusive, up to end, exclusive. The step increment is always 1.

General signatures:

~~~text
start: (A...)int
end:   (A...)int
init:  (A...)V
body:  (V, int, A...)V
result:(A...)V
~~~

For example, with start = 2 and end = 5, body receives counters 2, 3, 4 in order. When start is greater than or equal to end, body is not called; the accumulator remains the init value.

This overload is useful when representing an index range without manually subtracting start from the counter. If a step other than 1, complex termination conditions, or updating multiple state variables is needed, another general loop combinator or a standard Java loop can be used.

## 5. iteratedLoop traversing an Iterator

Overload:

~~~java
MethodHandles.iteratedLoop(iterator, init, body)
~~~

Components:

- **iterator**: optional, a MethodHandle returning Iterator or a subtype.
- **init**: optional, initializes the accumulator if body returns a value.
- **body**: required, receives each iterator element and updates the accumulator or performs a void action.

With accumulator V, element T, and external parameters A..., the signature forms are:

~~~text
iterator: (A...)Iterator
init:     (A...)V
body:     (V, T, A...)V
result:   (A...)V
~~~

If body returns void:

~~~text
body:   (T, A...)void
result: (A...)void
~~~

When the iterator handle is null, the combinator uses behavior equivalent to Iterable.iterator() on the input Iterable argument. In the common case where body receives only the accumulator and the element, the loop handle is invoked with an Iterable.

Pseudocode:

~~~java
Iterator<T> it = iterator(input);
V value = init(input);

while (it.hasNext()) {
    T item = it.next();
    value = body(value, item, input);
}

return value;
~~~

If the iterator is empty, body does not run and the loop returns the init value. If there is no accumulator because body returns void, the loop simply traverses and executes body for each element.

## 6. How to choose the iterator handle

There are two common approaches:

**Leave iterator as null**

Use when the loop input is an Iterable and you want the combinator to call iterator() automatically:

~~~java
MethodHandle loop = MethodHandles.iteratedLoop(
        null,
        init,
        body
);
~~~

With body of form (V,T)V and init taking no parameters, the loop handle accepts an Iterable as its argument.

**Provide an iterator handle**

Use when needing to obtain an Iterator from an object or parameters in a custom way:

~~~java
MethodHandle iterator = lookup.findVirtual(
        Iterable.class,
        "iterator",
        MethodType.methodType(Iterator.class)
);
~~~

The iterator handle must return Iterator or a subtype. The parameters of the iterator handle help determine the external parameters of the loop handle; init and body must be compatible with that list.

Do not create a new iterator on each body call. The iterator is obtained to start the loop, then consumed sequentially via hasNext() and next().

## 7. Accumulator and void body

An accumulator is useful when each iteration needs to build an aggregated result:

- countedLoop: accumulating a sum, building a string, updating state.
- iteratedLoop: collecting elements, computing statistics, constructing a result from an Iterable.

Body must return the exact accumulator type. For example, if init returns StringBuilder, body must also return StringBuilder.

If body returns void, the loop has no accumulator and the result of the loop handle is also void. This fits cases where each element simply triggers an action, such as logging or mutating an existing object.

Do not declare init to return one type and write body to return a different type. The return type of body determines the accumulator type V; init must be compatible with V.

## 8. External parameters passed through each iteration

Loop combinators can accept additional external parameters A... alongside the accumulator and counter/element. These parameters are typically immutable data throughout a single loop execution, such as:

- A prefix to prepend to each string.
- A comparison threshold.
- A configuration or context.
- A target object being updated.

For countedLoop, iterations and init can receive external parameters; body receives the accumulator, the counter, and those parameters.

For iteratedLoop, the iterator handle can receive parameters to produce the Iterator; init and body must have signatures compatible with the external parameters. When iterator is null, the input Iterable serves as the traversal source according to the combinator's rules.

Only parameters declared in the MethodType can be passed into the loop handle. You cannot arbitrarily add an argument at invocation time if the loop handle lacks a corresponding parameter.

## 9. Checking MethodType and invoking

Every MethodHandle has a MethodType:

~~~java
MethodType type = loop.type();
System.out.println(type);
~~~

This helps confirm the input and output types of the loop after composition. It is especially useful when handles are constructed dynamically or composed from multiple sources.

There are two common ways to invoke:

- **invokeExact** requires the types at the call site to match the handle's MethodType exactly.
- **invoke** allows type conversions supported by MethodHandle.asType, though it does not convert arbitrary mismatched types automatically.

If types do not match, WrongMethodTypeException may occur. If components fail constraints when creating the combinator, MethodHandles.countedLoop or iteratedLoop may throw IllegalArgumentException.

When debugging, print type() for each component handle and for the final loop. This is often the fastest way to catch parameter-ordering or return-type errors.

## 10. Runnable example with Java 17+

Create the file **MethodHandleLoopDemo.java**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;
import java.util.List;

public class MethodHandleLoopDemo {
    static int fourIterations() {
        return 4;
    }

    static String emptyText() {
        return "";
    }

    static String appendIndex(String value, int index) {
        return value + (index + 1);
    }

    static int addIndex(int sum, int index) {
        return sum + index;
    }

    static StringBuilder newText() {
        return new StringBuilder();
    }

    static StringBuilder appendWord(StringBuilder result, String word) {
        if (result.length() > 0) {
            result.append(", ");
        }
        return result.append(word);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle iterations = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "fourIterations",
                MethodType.methodType(int.class)
        );
        MethodHandle initText = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "emptyText",
                MethodType.methodType(String.class)
        );
        MethodHandle append = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "appendIndex",
                MethodType.methodType(
                        String.class,
                        String.class,
                        int.class
                )
        );

        MethodHandle counted = MethodHandles.countedLoop(
                iterations,
                initText,
                append
        );
        String countedResult = (String) counted.invokeExact();
        System.out.println("countedLoop: " + countedResult);

        MethodHandle start = MethodHandles.constant(int.class, 2);
        MethodHandle end = MethodHandles.constant(int.class, 5);
        MethodHandle initSum = MethodHandles.constant(int.class, 0);
        MethodHandle add = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "addIndex",
                MethodType.methodType(int.class, int.class, int.class)
        );
        MethodHandle range = MethodHandles.countedLoop(
                start,
                end,
                initSum,
                add
        );
        int rangeSum = (int) range.invokeExact();
        System.out.println("countedLoop range sum: " + rangeSum);

        MethodHandle initBuilder = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "newText",
                MethodType.methodType(StringBuilder.class)
        );
        MethodHandle appendWord = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "appendWord",
                MethodType.methodType(
                        StringBuilder.class,
                        StringBuilder.class,
                        String.class
                )
        );
        MethodHandle iterated = MethodHandles.iteratedLoop(
                null,
                initBuilder,
                appendWord
        );
        List<String> words = Arrays.asList("red", "green", "blue");
        StringBuilder iteratedResult =
                (StringBuilder) iterated.invoke((Iterable<String>) words);
        System.out.println("iteratedLoop: " + iteratedResult);
    }
}
~~~

Compile and run:

~~~bash
javac MethodHandleLoopDemo.java
java MethodHandleLoopDemo
~~~

Stdout output:

~~~text
countedLoop: 1234
countedLoop range sum: 9
iteratedLoop: red, green, blue
~~~

The first example uses countedLoop with four iterations, counter from 0 to 3; body appends index + 1 to the String accumulator.

The second example uses the start/end overload. The counter runs through 2, 3, 4 so the accumulator sum equals 9.

The third example uses iteratedLoop with iterator as null. The combinator obtains the iterator from the Iterable words and appends each element in source order.

The example was compiled with the Java 9 API using javac --release 9 and run on JDK 24.0.2.

## 11. Common mistakes

**Wrong body parameter order:** countedLoop passes the accumulator before the counter; iteratedLoop passes the accumulator before the element. Check MethodType instead of guessing.

**Body returning the wrong type:** if body produces accumulator V, the return type must be V and init must produce V.

**Iterations handle not returning int:** countedLoop requires an int return type; another type makes the signature invalid.

**Iterator handle not returning Iterator:** iteratedLoop requires Iterator or a subtype. If left null, the input must satisfy the default Iterable contract.

**Assuming end is inclusive:** the start/end overload runs up to end exclusive.

**Using an already exhausted iterator:** each loop execution needs an iterator suitable for a fresh traversal. Reusing an Iterator already at the end may result in body never running.

**Forgetting type erasure:** Iterator<T> has its generic type erased at runtime. Converting to type T can trigger ClassCastException or unboxing errors if an element is not of the expected type.

**Confusing invoke with invokeExact:** invokeExact requires an exact call-site descriptor; invoke supports conversions according to MethodHandle rules.

**Using loop combinators for every loop:** combinators increase signature and debugging complexity. For fixed business loops, for/foreach is usually clearer.

## 12. When should they be used?

Use countedLoop when the iteration count is supplied dynamically as a MethodHandle or when needing to encapsulate a counting loop into a MethodHandle for further composition with other combinators.

Use the start/end overload when needing to traverse an int range with an inclusive start and exclusive end.

Use iteratedLoop when the Iterator/Iterable data source is determined dynamically or when wanting to represent a per-element transformation as a MethodHandle.

Use the general MethodHandles.loop combinator when multiple loop variables, multiple termination conditions, or a loop structure more complex than the countedLoop/iteratedLoop wrappers is needed.

Do not pick combinators merely because they are new or seem faster. Measure performance on real workloads and prioritize readable, testable structures.

## 13. Design checklist

- Choose countedLoop for iteration counts or index ranges; choose iteratedLoop for Iterator.
- Declare exact MethodTypes for iterations, iterator, init, and body.
- Check whether body has an accumulator or returns void.
- With an accumulator, ensure init and body use the same type V.
- Remember the counter in countedLoop starts at 0 or start, and end is exclusive.
- With iteratedLoop(null, ...), supply a properly typed Iterable.
- Inspect type() of the loop handle before invoking when composing dynamically.
- Use invokeExact when the call site has an exact matching descriptor; use invoke when supported conversions are needed.
- Handle exceptions from init, iterator, or body at the calling layer.
- Use a standard Java loop if that is the simplest expression.

## References

- [MethodHandles — Java SE 24 API: countedLoop](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.html#countedLoop(java.lang.invoke.MethodHandle,java.lang.invoke.MethodHandle,java.lang.invoke.MethodHandle))
- [MethodHandles — Java SE 24 API: iteratedLoop](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.html#iteratedLoop(java.lang.invoke.MethodHandle,java.lang.invoke.MethodHandle,java.lang.invoke.MethodHandle))
- [MethodHandle — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandle.html)