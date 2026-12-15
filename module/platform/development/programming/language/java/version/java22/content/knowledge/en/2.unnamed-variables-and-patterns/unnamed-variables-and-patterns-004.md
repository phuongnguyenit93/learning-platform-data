# Using Unnamed Variables in Loops When Only Side Effects or Iteration Counts Matter

## Goal

In a loop, a program sometimes needs to perform an action for each element or simply count the number of elements. The value of the current element is not used in the loop body. Declaring a named variable in this case can easily mislead readers into thinking the loop body will use that value.

Starting in Java 22, the underscore `_` can be used to declare an unnamed variable. With enhanced `for`, this style clearly expresses that the loop still receives each element while the program intentionally ignores its value.

The Unnamed Variables and Patterns feature was finalized in Java 22 under JEP 456. It is an official feature that does not require enabling preview. The current JLS still allows declaring unnamed variables in `for` statements.

## Ignoring the Element When Only Side Effects Are Needed

Suppose an application receives a list of data lines and needs to record a progress hit for each line. If reading the line contents is unnecessary, a variable name like `line` is redundant:

~~~java
static void recordVisits(Iterable<String> lines, Runnable recordVisit) {
    for (String line : lines) {
        recordVisit.run();
    }
}
~~~

The loop body does not use `line`. That variable can be replaced with an unnamed variable:

~~~java
static void recordVisits(Iterable<String> lines, Runnable recordVisit) {
    for (String _ : lines) {
        recordVisit.run();
    }
}
~~~

The `_` explicitly states that each element is pulled solely to drive one iteration. The side effect lives in the loop body, while the element value is unneeded.

`var` can be used if you want the compiler to infer the element type:

~~~java
static void recordVisits(Iterable<String> lines, Runnable recordVisit) {
    for (var _ : lines) {
        recordVisit.run();
    }
}
~~~

Use an explicit type like `String _` when the element type helps readers understand the data being traversed. Use `var _` when the type is already clear from the right-hand expression and repeating the type does not help.

## Counting Elements Without Naming Each Element

A common case is counting the elements of an array or an `Iterable` without keeping or inspecting each element's value.

~~~java
static int countElements(Iterable<?> elements) {
    int total = 0;

    for (Object _ : elements) {
        total++;
    }

    return total;
}
~~~

Each iteration receives the next element and increments `total`. The unnamed variable keeps focus on what the program actually needs: the number of elements traversed.

For arrays or collections that already provide a property or method for size, prefer reading that directly:

~~~java
int arrayCount = orderIds.length;
int listCount = orders.size();
~~~

The loop is useful when the input only provides an `Iterable` and there is no direct way to obtain the count. In that case, counting requires iterating through the elements, which has linear complexity in the number of elements. Keep in mind that iterating may consume the iterator, trigger data reads, or fail to terminate if the source is infinite.

## Unnamed Variables in Basic for Loops

Java also allows declaring an unnamed variable in the initialization section of a basic `for`. This case is useful when an initialization expression has a side effect yet returns a value the program does not need.

~~~java
static int logLoopStart() {
    System.out.println("Starting loop");
    return 0;
}

static void runThreeTimes() {
    for (int i = 0, _ = logLoopStart(); i < 3; i++) {
        System.out.println("Performing work");
    }
}
~~~

Here:

- `i` is a named variable because the condition and update expression need to read and modify it.
- `logLoopStart()` is called exactly once when the loop initializes.
- The return value of `logLoopStart()` is assigned to the unnamed variable and discarded.
- The loop body runs three times.

This is a narrow use case. If you simply want to call a method before the loop, you can invoke it in a separate statement before the `for` loop; there is no need to create an unnamed variable just to shorten the code. The example above illustrates the language's capability when an initialization expression needs to sit alongside the control variable declaration.

## Do Not Use `_` as a Counter Variable

An unnamed variable cannot be referenced in expressions. Therefore, the following code is invalid:

~~~java
// Compile error: cannot read or update an unnamed variable.
for (int _ = 0; _ < 10; _++) {
    performTask();
}
~~~

If a counter is needed to control the loop, keep a variable name:

~~~java
for (int i = 0; i < 10; i++) {
    performTask();
}
~~~

In this example, `i` is not a redundant variable: the condition `i < 10` and the expression `i++` must reference it. An unnamed variable is only appropriate when a value is initialized and does not need to be read or updated by name in the code.

## When Should It Be Used?

| Situation | Appropriate Form | Reason |
|---|---|---|
| Traversing each element when the loop body does not need the element value | `for (Order _ : orders)` | Clearly states the element is intentionally ignored. |
| Counting elements of an `Iterable` with no size API | `for (Object _ : elements) total++` | Only the iteration count is needed, not the element name. |
| Calling an initialization expression with a side effect and ignoring its return value in a basic `for` | `int i = 0, _ = initialize()` | Expresses that the return value is unused. |
| Using an index to access elements or control iteration count | Use a named variable like `i` | The loop condition or body needs to read that variable. |
| Processing the contents of each element | Use a named variable like `order` | The loop body needs the element value. |

## Rules to Remember

- Only the single underscore `_` is reserved for unnamed variables. `_item` remains a normal variable name.
- An unnamed variable can be initialized, but cannot be referenced in source code.
- In an enhanced `for`, the unnamed variable is still initialized with each element in traversal order; the loop body still executes once per element.
- If you need to use the element value, give the variable a meaningful name.
- If an array or collection already provides its count via `length` or `size()`, you should generally use that directly rather than iterating just to count.
- This feature has been an official part of Java since JDK 22. `--enable-preview` is not required when compiling or running programs using unnamed variables.

## Conclusion

Use `_` in loops when an element is pulled solely to sustain iterations, execute side effects, or count elements. This style helps code clearly express the intent to ignore the value. When the variable participates in the condition, update expression, or data processing inside the loop body, continue using a meaningful variable name.

## References

- [JEP 456 – Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [Oracle Java 22 – Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/22/language/unnamed-variables-and-patterns.html)
- [Java Language Specification, Java SE 26 – Declarations and the for Statement](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls26.pdf)
- [Oracle Java 26 – Java Language Changes Summary](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-summary.html)
