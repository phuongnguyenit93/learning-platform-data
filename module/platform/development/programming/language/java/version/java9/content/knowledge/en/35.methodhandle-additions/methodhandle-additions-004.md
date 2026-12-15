# Composing Loops with loop, whileLoop, and doWhileLoop

## 1. Why does MethodHandles have combinators for loops?

A `MethodHandle` represents a specifically typed invocation. In addition to looking up and invoking a method, Java 9 added combinators in `MethodHandles` to compose multiple small handles into a complete control flow.

The three loop-related combinators:

- `whileLoop(init, pred, body)`: checks the condition before each execution of the loop body.
- `doWhileLoop(init, body, pred)`: runs the body first, then checks the condition.
- `loop(clauses...)`: a more general combinator supporting multiple loop variables and multiple coordinating clauses.

The combinators return a new `MethodHandle`. When the resulting handle is invoked, the JVM executes the looping flow described by the component handles. They are not new Java loop syntax and do not accept arbitrary lambdas; each component must be a MethodHandle with a matching signature.

## 2. Data types and roles of component handles

For the two convenience combinators `whileLoop` and `doWhileLoop`, you can think of a loop state variable of type `V` and fixed input parameters of types `A...`:

| Component | General signature | Role |
|---|---|---|
| `init` | `(A...) -> V` | Produces the initial state |
| `pred` | `(V, A...) -> boolean` | Decides whether to continue or stop |
| `body` | `(V, A...) -> V` | Produces the next state |
| Loop handle | `(A...) -> V` | Executes the loop and returns the final state |

`A...` are the input parameters of the entire loop. They remain unchanged across iterations; `V` is the state variable updated after each call to body.

If body returns `void`, the loop has no state variable of type `V` and the result of the loop handle is also `void`. The initializer is optional; when `init == null`, the loop variable is initialized to the default value of its corresponding type.

Crucially, the signatures must match. The predicate must return a primitive `boolean`; the body must accept the current state and return the next state of the same type. External parameters must be compatible across the handles.

## 3. whileLoop: checking the condition before the body

Signature:

~~~java
MethodHandle whileLoop(
        MethodHandle init,
        MethodHandle pred,
        MethodHandle body)
~~~

Equivalent execution order:

~~~java
V state = init(arguments);
while (pred(state, arguments)) {
    state = body(state, arguments);
}
return state;
~~~

The predicate is called before each execution of body. If the predicate returns false on the first check, body does not run at all.

Example counting from 0 up to a limit:

~~~java
static int zero(int limit) {
    return 0;
}

static boolean below(int counter, int limit) {
    return counter < limit;
}

static int increment(int counter, int limit) {
    return counter + 1;
}
~~~

When these handles are combined, the loop handle has type `(int)int`. Calling it with limit 3 returns 3; calling it with limit 0 returns 0 because the predicate is false from the start.

## 4. doWhileLoop: running the body at least once

Signature:

~~~java
MethodHandle doWhileLoop(
        MethodHandle init,
        MethodHandle body,
        MethodHandle pred)
~~~

Equivalent execution order:

~~~java
V state = init(arguments);
do {
    state = body(state, arguments);
} while (pred(state, arguments));
return state;
~~~

The main difference is that body is called before the predicate. Therefore, if the initializer produces state 0 and body increments by 1, calling `doWhileLoop(...).invokeExact(0)` returns 1. Body always runs at least once, provided initialization and body complete normally.

The parameter order of the factory also reflects usage: `init, body, pred`. Do not mistakenly pass `init, pred, body` as in `whileLoop`.

## 5. loop: the general combinator with multiple clauses

`MethodHandles.loop` allows describing a loop using one or more clauses. Each clause is an array of up to four MethodHandles in exact order:

~~~java
MethodHandle[] clause = {
    init,  // initializer
    step,  // updates the loop variable
    pred,  // exit condition
    fini   // computes the result when this clause exits
};

MethodHandle loop = MethodHandles.loop(clause);
~~~

A component may be omitted with `null`. Present positions are kept in order; an array shorter than four elements is treated as padded with trailing null values.

Meaning of each position:

- **init**: runs once before the loop to initialize the clause's state variable. Init receives the external loop parameters, not loop variables because they have not been created yet.
- **step**: updates the state variable on each iteration. The return value of step becomes the new current value.
- **pred**: returns a boolean to decide whether to exit. When pred returns false, the loop calls the corresponding finalizer.
- **fini**: produces the return value when that clause's predicate requests exit. If a clause does not have an appropriate finalizer, the loop's result may be void depending on the structure of the clauses.

Loop variables are ordered according to clause order. Functions other than init can accept the created loop variables along with the loop's external parameters. Functions that do not need all parameters can omit trailing parameters according to the combinator's connection rules.

### Execution order of generic loop

When invoking the loop handle:

1. Inits are executed in clause order to create the loop variables.
2. In each iteration, each clause is processed in order.
3. For each clause, step runs before pred.
4. If step returns a value, the corresponding state variable is updated immediately and the new value can be observed by subsequent functions.
5. If pred returns false, fini of that clause is called and its result is returned from the entire loop.
6. If all predicates always return true, the loop has no normal exit path; it stops only if a handle throws an exception or there is another exit mechanism in the logic.

Common pitfall: generic `loop` is not like a single `while` loop with the predicate at the top. Within each clause, step runs before pred. If you need predicate-before-body semantics, use `whileLoop` for a more direct and readable expression.

## 6. Generic loop example: computing factorial with two state variables

We can express `factorial(n)` with two loop variables:

- `counter`: loop counter, initially 0, incremented by 1 each iteration.
- `accumulator`: accumulator, initially 1, multiplied by the new counter each iteration.

The first clause only updates counter. The second clause initializes accumulator, multiplies accumulator by counter, checks the condition, and returns accumulator upon completion.

~~~java
static int one(int limit) {
    return 1;
}

static int incrementCounter(int counter, int accumulator, int limit) {
    return counter + 1;
}

static int multiply(int counter, int accumulator, int limit) {
    return counter * accumulator;
}

static boolean keepGoing(int counter, int accumulator, int limit) {
    return counter < limit;
}

static int result(int counter, int accumulator, int limit) {
    return accumulator;
}
~~~

The clauses are assembled as follows:

~~~java
MethodHandle[] counterClause = {
    null,
    MH_incrementCounter
};

MethodHandle[] accumulatorClause = {
    MH_one,
    MH_multiply,
    MH_keepGoing,
    MH_result
};

MethodHandle factorial = MethodHandles.loop(
        counterClause, accumulatorClause);
~~~

Counter has no initializer so it uses the default value 0. Accumulator is initialized to 1. Each iteration of the generic loop increments counter first, then multiplies accumulator by the new counter, and then checks `counter < limit`. When the condition is false, the finalizer returns accumulator.

With `limit = 5`, the values step by step are:

| Iteration | Counter after step | Accumulator after step | Predicate |
|---:|---:|---:|---|
| 1 | 1 | 1 | true |
| 2 | 2 | 2 | true |
| 3 | 3 | 6 | true |
| 4 | 4 | 24 | true |
| 5 | 5 | 120 | false |

The final result is 120. With limit 0, the loop still executes one step before the predicate; counter becomes 1, accumulator remains 1, the predicate is false, and the finalizer returns 1. This example clearly illustrates the step-before-predicate order of generic `loop`.

## 7. Complete Java program: all three combinators

The example below creates MethodHandles using `MethodHandles.lookup().findStatic`, then composes `whileLoop`, `doWhileLoop`, and `loop`. The source code can be compiled and run standalone.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class MethodHandleLoopDemo {
    private static int zero(int limit) {
        return 0;
    }

    private static boolean below(int counter, int limit) {
        return counter < limit;
    }

    private static int increment(int counter, int limit) {
        return counter + 1;
    }

    private static int one(int limit) {
        return 1;
    }

    private static int incrementCounter(
            int counter, int accumulator, int limit) {
        return counter + 1;
    }

    private static int multiply(
            int counter, int accumulator, int limit) {
        return counter * accumulator;
    }

    private static boolean keepGoing(
            int counter, int accumulator, int limit) {
        return counter < limit;
    }

    private static int result(
            int counter, int accumulator, int limit) {
        return accumulator;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodType intFromInt =
                MethodType.methodType(int.class, int.class);
        MethodType boolFromTwoInts =
                MethodType.methodType(boolean.class, int.class, int.class);
        MethodType intFromTwoInts =
                MethodType.methodType(int.class, int.class, int.class);
        MethodType intFromThreeInts =
                MethodType.methodType(
                        int.class, int.class, int.class, int.class);
        MethodType boolFromThreeInts =
                MethodType.methodType(
                        boolean.class, int.class, int.class, int.class);

        MethodHandle init = lookup.findStatic(
                MethodHandleLoopDemo.class, "zero", intFromInt);
        MethodHandle pred = lookup.findStatic(
                MethodHandleLoopDemo.class, "below", boolFromTwoInts);
        MethodHandle body = lookup.findStatic(
                MethodHandleLoopDemo.class, "increment", intFromTwoInts);

        MethodHandle whileLoop =
                MethodHandles.whileLoop(init, pred, body);
        MethodHandle doWhileLoop =
                MethodHandles.doWhileLoop(init, body, pred);

        int whileResult = (int) whileLoop.invokeExact(3);
        int doWhileResult = (int) doWhileLoop.invokeExact(3);
        int doWhileZero = (int) doWhileLoop.invokeExact(0);

        System.out.println("whileLoop(3) = " + whileResult);
        System.out.println("doWhileLoop(3) = " + doWhileResult);
        System.out.println("doWhileLoop(0) = " + doWhileZero);
        System.out.println("whileLoop type = " + whileLoop.type());
        System.out.println("doWhileLoop type = " + doWhileLoop.type());

        MethodHandle one = lookup.findStatic(
                MethodHandleLoopDemo.class, "one", intFromInt);
        MethodHandle incrementCounter = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "incrementCounter", intFromThreeInts);
        MethodHandle multiply = lookup.findStatic(
                MethodHandleLoopDemo.class, "multiply", intFromThreeInts);
        MethodHandle keepGoing = lookup.findStatic(
                MethodHandleLoopDemo.class,
                "keepGoing", boolFromThreeInts);
        MethodHandle result = lookup.findStatic(
                MethodHandleLoopDemo.class, "result", intFromThreeInts);

        MethodHandle[] counterClause = {
            null, incrementCounter
        };
        MethodHandle[] accumulatorClause = {
            one, multiply, keepGoing, result
        };

        MethodHandle factorial = MethodHandles.loop(
                counterClause, accumulatorClause);

        int factorialFive = (int) factorial.invokeExact(5);
        int factorialZero = (int) factorial.invokeExact(0);

        System.out.println("loop factorial(5) = " + factorialFive);
        System.out.println("loop factorial(0) = " + factorialZero);
        System.out.println("generic loop type = " + factorial.type());
    }
}
~~~

Save the source code in `MethodHandleLoopDemo.java`, compile, and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all MethodHandleLoopDemo.java
java MethodHandleLoopDemo
~~~

Output:

~~~text
whileLoop(3) = 3
doWhileLoop(3) = 3
doWhileLoop(0) = 1
whileLoop type = (int)int
doWhileLoop type = (int)int
loop factorial(5) = 120
loop factorial(0) = 1
generic loop type = (int)int
~~~

The example can also be compiled with `javac --release 9 -Xlint:all`. The `loop`, `whileLoop`, and `doWhileLoop` combinators are all available since Java 9; the `invokeExact` call syntax requires the type at the call site to match the MethodHandle type exactly.

## 8. MethodType and compatibility checking

Before creating a loop handle, the component MethodHandles must have compatible signatures. You can inspect them with:

~~~java
System.out.println(init.type());
System.out.println(pred.type());
System.out.println(body.type());
System.out.println(loop.type());
~~~

For the `whileLoop` example:

~~~text
init: (int)int
pred: (int, int)boolean
body: (int, int)int
loop: (int)int
~~~

The first parameter of predicate/body is the state variable; the second parameter is the loop parameter `limit`. The resulting loop handle only accepts the loop parameter `limit`, while the state is maintained internally.

If the types are incompatible or the generic clauses cannot be connected according to the rules, the combinator throws `IllegalArgumentException` when creating the loop handle. If an `invokeExact` call has a call-site type differing from the handle type, `WrongMethodTypeException` can occur. Therefore, check `MethodType` early, before executing on the main path.

## 9. Which combinator to choose?

| Requirement | Recommended | Reason |
|---|---|---|
| Condition checked before each iteration | `whileLoop` | Clear semantics like while |
| Body must run at least once | `doWhileLoop` | Clear semantics like do-while |
| Multiple state variables or multiple exit conditions | `loop` | Each clause has its own init/step/pred/fini |
| Iterating a known number of times | `countedLoop` | Combinator specialized for iteration counts |
| Traversing an Iterator | `iteratedLoop` | Combinator specialized for Iterator |

Although `loop` can describe many loop shapes, do not use it for every case. Convenience combinators are usually more readable and require less signature matching. Use generic `loop` when you need to coordinate multiple loop variables or multiple predicates/finalizers.

## 10. Common mistakes

- **Swapping the parameter order of doWhileLoop:** the signature is `init, body, pred`, unlike `whileLoop`.
- **Assuming whileLoop always runs the body:** if the predicate is initially false, body is not called.
- **Assuming doWhileLoop can run 0 times:** body always runs at least once if initialization and body complete normally.
- **Confusing the order of generic loop:** within each clause, step runs before predicate; do not assume the predicate runs at the start of the iteration.
- **Wrong predicate return type:** the predicate must return primitive `boolean`.
- **Mismatched state type:** the initializer and step of the same variable must have compatible/identical return types per combinator rules.
- **Confusing loop parameters with loop variables:** external parameters remain constant across iterations; loop variables are initialized and updated internally.
- **Overlooking the finalizer:** in generic loop, the finalizer of the exiting clause determines the return value.
- **Creating a loop with no exit path:** if all predicates always return true, the loop will not terminate normally.
- **Calling invokeExact with a mismatched type:** verify `MethodHandle.type()` and the static type at the call site.
- **Using overly complex generic loops:** prefer whileLoop/doWhileLoop when there is only one state variable and one condition.

## 11. Checklist when composing MethodHandle loops

1. Does the loop need to check the predicate before or after the body?
2. What type is the state variable, and does the initializer return that exact type?
3. Does the predicate return boolean and accept the correct state variable and external parameters?
4. Does the body accept the current state and return the next state of the correct type?
5. For generic loop, is each clause arranged in the right init/step/pred/fini positions?
6. Do the clauses share the same loop variable ordering and compatible loop parameters?
7. Is there at least one normal exit path, and does the finalizer return the expected result?
8. Does the resulting MethodHandle type match the `invokeExact` call?

## 12. References

- [MethodHandles — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/MethodHandles.html)
- [MethodHandles — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html)
- [MethodHandle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html)