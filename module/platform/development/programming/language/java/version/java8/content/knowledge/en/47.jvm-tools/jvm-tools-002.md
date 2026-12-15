# Capture, Allocation, and Implementation-Dependent Limits in Java

> **Module:** Java 8 — **JVM and Tools**. This article focuses on how lambda expressions and method references **capture** data from the enclosing scope, how the JVM/runtime may create or reuse function objects, JIT allocation optimizations, and limits originating from the class file/JVM/runtime. It clearly separates **what the Java Language Specification guarantees** from **details of javac, HotSpot, or a specific JVM**. The rules presented still apply in current Java.

## 1. What is capture?

A lambda can use data declared outside the lambda body. Taking data from that enclosing scope is called **capture**.

~~~java
int minimum = 10;

IntPredicate accepted = value -> value >= minimum;
~~~

The lambda has its own parameter `value`, but it also uses `minimum` from the enclosing method. Therefore, `minimum` is a captured variable.

In an application, capture commonly appears when:

- Passing a filter predicate to `Stream.filter`.
- Creating callbacks for GUIs, event handlers, or listeners.
- Submitting tasks to an executor.
- Creating a comparator based on an external configuration.
- Creating a parameterized predicate or mapper.
- Using a method reference with a specified receiver, such as `service::handle`.

Capture can make code concise and expressive. However, to understand the behavior accurately, three points in time must be separated:

1. **Evaluation:** the lambda expression or method reference is evaluated and produces a function object reference.
2. **Capture:** the required values from the outer context are bound to the function object according to language semantics.
3. **Invocation:** the functional interface's method is called and the lambda/method body executes.

Evaluating a lambda does not mean the lambda body runs immediately.

~~~java
int minimum = 10;
IntPredicate accepted = value -> value >= minimum;

// The lambda body only runs when test is called.
boolean result = accepted.test(12);
~~~

This is a valid Java 8 example. Creating `accepted` and calling `accepted.test(12)` are two distinct operations.

## 2. The effectively final rule when capturing local variables

Java allows a lambda to use a local variable, method parameter, or exception parameter from the enclosing scope when that variable is:

- `final`; or
- **effectively final**: not declared `final`, but after being assigned a value, never reassigned or incremented/decremented in a way that changes the binding.

### 2.1. A final variable

~~~java
final int minimum = 10;

IntPredicate accepted = value -> value >= minimum;
~~~

The variable `minimum` cannot be reassigned after initialization, so it can be captured.

### 2.2. An effectively final variable

~~~java
int minimum = 10;

IntPredicate accepted = value -> value >= minimum;

// Valid: minimum has never been reassigned.
boolean result = accepted.test(12);
~~~

Adding the `final` keyword is unnecessary. The compiler checks the effectively final condition at compile time.

### 2.3. Reassigning after capture is a compile error

~~~java
int minimum = 10;
IntPredicate accepted = value -> value >= minimum;

// COMPILE ERROR:
// minimum = 20;
~~~

If uncommented and `minimum` is reassigned, the program is no longer valid because the captured variable is not effectively final.

### 2.4. Incrementing or decrementing also breaks effectively final

~~~java
int count = 0;
Runnable task = () -> System.out.println(count);

// COMPILE ERROR:
// count++;
~~~

`count++` mutates the variable's value, so the variable is no longer effectively final. This rule also applies to `++count`, `--count`, and other assignments.

### 2.5. Method parameters are also subject to this rule

~~~java
static Runnable createTask(int retries) {
    return () -> System.out.println(retries);
}
~~~

`retries` is a method parameter. It can be captured because it is not reassigned inside the method.

### 2.6. Why did Java introduce this rule?

A normal local variable has a lifetime tied to a method invocation. However, a lambda can be returned outward, stored, or executed after the method has finished.

If a lambda could directly read/write an arbitrarily changing local variable, semantics and synchronization across calls would become complex. The effectively final rule establishes clearly which binding value is used when creating the lambda.

**Important:** effectively final restricts changing the **variable/reference**, not making the referenced object immutable or thread-safe. The next section distinguishes between these two.

## 3. Capturing primitive values vs. capturing references

### 3.1. Primitive: capturing the value

~~~java
int limit = 5;
IntPredicate aboveLimit = number -> number > limit;
~~~

The lambda uses the value of `limit` at capture time according to Java semantics. Because `limit` is effectively final, outer code cannot reassign this variable afterward.

This should not be described as a commitment to a physical heap layout or a specific field in a generated class. The JLS specifies **observable behavior**, while internal storage is up to the implementation.

### 3.2. Reference: capturing the value of the reference

~~~java
StringBuilder text = new StringBuilder("Java");

Supplier<String> read = () -> text.toString();

text.append(" 8");

System.out.println(read.get()); // Java 8
~~~

The variable `text` is not reassigned to another object, so it is effectively final. The lambda retains access to the **same StringBuilder object**. When the object's contents change, calling `read.get()` sees the new contents.

What is captured is the reference value; it is not a deep copy of the entire object.

### 3.3. A final reference does not make the object immutable

~~~java
final List<String> names = new ArrayList<String>();

Runnable add = () -> names.add("Java");

// Valid: names still points to the same List.
add.run();
~~~

`names` cannot point to a different List, but the List's contents can still be modified. `final` only prevents reassigning the reference.

Similarly, `Collections.unmodifiableList` only creates a view that disallows modification through that view; it does not guarantee the source object is immutable if another reference can still modify the source.

### 3.4. Do not use arrays or holders to bypass the rule while ignoring semantics

~~~java
int[] counter = {0};

Runnable task = () -> counter[0]++;

task.run();
~~~

This snippet compiles because the variable `counter` is not reassigned. The lambda mutates an **array element**, not the local variable `counter`.

This is one way to represent mutable state, but you need to consider:

- Is mutable state actually needed?
- Will multiple threads access it concurrently?
- Who is responsible for synchronization?
- Would `AtomicInteger`, `LongAdder`, a lock, or a dedicated state-owning object be more appropriate?

Do not use an array holder just to get past the compiler if it makes the code harder to read or introduces a race condition.

### 3.5. Capturing a reference is not a deep copy

~~~java
List<String> original = new ArrayList<String>();
original.add("A");

Supplier<Integer> size = () -> original.size();

original.add("B");

System.out.println(size.get()); // 2
~~~

The lambda observes the same List. If a snapshot at lambda creation time is needed, create an explicit snapshot:

~~~java
List<String> snapshot =
        Collections.unmodifiableList(new ArrayList<String>(original));

Supplier<Integer> sizeAtCreation = () -> snapshot.size();
~~~

This is an illustrative example; the snapshot is a shallow structural copy. If elements in the List are mutable objects, the copy still holds references to those objects.

## 4. Capture in loops

### 4.1. Do not capture a changing traditional `for` loop control variable

~~~java
List<Runnable> tasks = new ArrayList<Runnable>();

for (int i = 0; i < 3; i++) {
    // COMPILE ERROR:
    // tasks.add(() -> System.out.println(i));
}
~~~

`i++` mutates the variable `i`, so `i` is not effectively final.

### 4.2. Create a final/effectively final variable per iteration

~~~java
List<Runnable> tasks = new ArrayList<Runnable>();

for (int i = 0; i < 3; i++) {
    final int current = i;
    tasks.add(() -> System.out.println(current));
}
~~~

Each iteration creates a new `current` variable bound to that iteration's value. The lambdas retain their respective values.

### 4.3. Enhanced `for` has different semantics

~~~java
String[] labels = {"A", "B", "C"};
List<Runnable> tasks = new ArrayList<Runnable>();

for (String label : labels) {
    tasks.add(() -> System.out.println(label));
}
~~~

An enhanced-for variable is treated as a separate variable per iteration according to language rules, so it can be captured directly if not reassigned inside the loop body.

Do not confuse this with the control variable of a standard `for (int i=...)` loop.

### 4.4. Caution when creating asynchronous tasks

~~~java
for (int i = 0; i < 3; i++) {
    final int jobNumber = i;
    executor.submit(() -> process(jobNumber));
}
~~~

This is an appropriate pattern: each task gets its own job number value. However, capturing the right value does not guarantee execution order or completion order of the tasks. If order matters, design a queue/sequence or wait for results according to the contract.

## 5. Capturing `this` and object fields

### 5.1. In a lambda, `this` is the enclosing instance

~~~java
final class Formatter {
    private final String prefix;

    Formatter(String prefix) {
        this.prefix = prefix;
    }

    Supplier<String> prefixSupplier() {
        return () -> this.prefix;
    }
}
~~~

Inside the lambda body, `this` refers to the enclosing `Formatter` instance. A lambda does not create its own `this` context like an anonymous inner class.

### 5.2. A lambda can read mutable fields

~~~java
final class Counter {
    private int value;

    Runnable task() {
        return () -> System.out.println(value);
    }

    void increment() {
        value++;
    }
}
~~~

The lambda reads the `value` field of the same object. If `increment()` runs before invoking the Runnable, the new value is read under normal field access rules.

If multiple threads read/write the field, visibility and atomicity must be handled just like any other Java code. Capturing `this` does not create a memory barrier and does not automatically add `synchronized`.

### 5.3. Capturing `this` can keep an entire object graph alive longer

~~~java
class Controller {
    private final LargeCache cache = new LargeCache();

    Runnable createCallback() {
        return () -> cache.refresh();
    }
}
~~~

If the callback is registered with a long-lived event source, the lambda may hold a reference to `Controller`. Via `this`, the entire object graph reachable from the controller may remain reachable and not be reclaimed by the garbage collector.

When the callback is no longer needed:

- Unregister the listener/callback.
- Remove the reference from the registry/queue when work finishes.
- Avoid capturing the entire object just to use a small value.
- Consider extracting the needed data into a smaller object.

This is a **lifetime and reachability** issue, not the lambda itself causing a memory leak. A reference still held by a long-lived structure is the cause.

### 5.4. Static contexts have no `this`

In a static method, no enclosing instance `this` exists. A lambda inside a static method can capture effectively final local variables and call static members, but cannot reference instance fields directly without an appropriate object reference.

## 6. Method references can also capture

Method references are not always stateless. There are different forms:

| Syntax | Meaning | Is a receiver captured? |
| --- | --- | --- |
| `Type::staticMethod` | Calls static method | No instance receiver |
| `object::instanceMethod` | Calls method on specified object | Yes, the specified receiver |
| `Type::instanceMethod` | Receiver is passed as input parameter | Does not capture a specific receiver |
| `Type::new` | Calls constructor when functional method runs | Does not capture a pre-created object |
| `this::instanceMethod` | Calls method on enclosing object | Yes, `this` |

### 6.1. Bound method reference

~~~java
StringBuilder builder = new StringBuilder("Java");
Supplier<String> text = builder::toString;

builder.append(" 8");

System.out.println(text.get()); // Java 8
~~~

`builder::toString` determines the receiver to be the `builder` object when the method-reference expression is evaluated. When the functional method runs, it invokes `toString()` on that receiver.

### 6.2. Unbound method reference

~~~java
Function<String, String> trim = String::trim;

System.out.println(trim.apply(" Java ")); // Java
~~~

`String::trim` has not selected a specific String receiver yet. The receiver is passed in when `apply` is called.

### 6.3. A bound receiver can keep an object alive longer

~~~java
Runnable callback = service::refresh;
~~~

The method reference holds the receiver `service`. If the callback lives long, `service` and its object graph may be kept alive with it. Callback lifecycles must be managed just like lambdas capturing `this`.

### 6.4. Do not confuse a method reference with a method call

~~~java
service::refresh  // Creates a function object from a method reference.
service.refresh() // Calls the method immediately at this location.
~~~

The two expressions have different meanings. The first produces a value that can be passed around; the second executes the method.

## 7. Capture, evaluation, and invocation do not mean allocating a new object

The JLS specifies that normal evaluation of a lambda expression produces a reference to an instance of the target functional interface type. However, an implementation is permitted to:

- Allocate a new object.
- Return an existing suitable instance.
- Use different instances or the same instance across evaluations.
- Organize captured data differently depending on the implementation.

Therefore, programs **must not rely on the object identity of a lambda**.

### 7.1. Do not compare lambdas with ==

~~~java
Supplier<String> first = () -> "Java";
Supplier<String> second = () -> "Java";

// Do not use the result of first == second to infer semantics.
~~~

The two expressions are at two different code locations. There is no portable guarantee that they are the same or different objects.

Even when the same expression is evaluated multiple times, the implementation may reuse an instance or create another instance.

### 7.2. Do not synchronize on a lambda

~~~java
Runnable callback = () -> performWork();

// Do not use callback as an identity-based lock.
synchronized (callback) {
    // Critical section.
}
~~~

Lambda identity is not guaranteed. Use an explicitly declared and managed lock object:

~~~java
private final Object lock = new Object();

synchronized (lock) {
    // Critical section.
}
~~~

### 7.3. Do not use a lambda's identityHashCode as an ID

`System.identityHashCode(lambda)` is not a business ID or stable identifier. It is not guaranteed to be unique and is not guaranteed to remain the same across creations/serialization/deserialization.

If you need to identify a callback or task, assign a separate ID according to the application contract.

### 7.4. Stateless lambdas are not guaranteed to be cached

~~~java
Runnable task = () -> doWork();
~~~

This lambda captures no local variables, but there is no guarantee that the runtime always caches a single instance. One implementation may reuse an instance; another may allocate.

### 7.5. Capturing lambdas do not necessarily allocate an object every time

~~~java
int limit = 10;
IntPredicate predicate = value -> value > limit;
~~~

The runtime may create an object containing capture information or use another mechanism. Do not write a performance model based on the assumption "every lambda evaluation = one new heap object".

**Usage rule:** write code according to the functional interface's semantics; measure allocations with appropriate tools if performance is an actual requirement.

## 8. javac, invokedynamic, and LambdaMetafactory

### 8.1. This is an implementation strategy, not language syntax

With modern javac and common Java targets, lambdas are usually compiled via the `invokedynamic` bytecode instruction and bootstrap linkage related to `LambdaMetafactory`.

Conceptual model:

~~~text
Java source lambda
       |
       v
Compiler generates bytecode / bootstrap metadata
       |
       v
invokedynamic call site
       |
       v
LambdaMetafactory or appropriate linkage
       |
       v
Functional-interface object
       |
       v
Invoke functional interface method
~~~

`LambdaMetafactory` is an API in `java.lang.invoke`. Current documentation describes that linkage may create a new class or reuse an appropriate class; capture may allocate a new function object or return an existing one.

### 8.2. Do not assume generated classes have fixed names

Internal class names, number of classes, how captured arguments are stored, bootstrap methods, and bytecode details are implementation/compiler dependent. They can vary across:

- javac and other compilers.
- JDK versions.
- JVM implementations.
- Optimization settings and class loading.

Do not write production code depending on generated class names like `SomeClass$$Lambda$1` or accessing private synthetic fields of a lambda.

### 8.3. javap is useful for learning, not as an application contract

Bytecode can be inspected:

~~~bash
javac --release 8 CaptureAllocationDemo.java
javap -c -v CaptureAllocationDemo
~~~

When viewing the output, look at `invokedynamic`, bootstrap methods, and implementation methods. The output helps understand what the compiler/runtime is doing in a specific build; it is **not** proof that every compiler or JVM must do it the same way.

### 8.4. Do not invoke LambdaMetafactory manually for ordinary tasks

`LambdaMetafactory` serves advanced linkage, frameworks, or runtime code generation. For ordinary applications, writing lambdas/method references directly keeps code readable and lets the compiler/JVM choose the appropriate strategy.

Only use low-level `MethodHandle`/`CallSite` when there is a specific architectural requirement and the benefit has been measured/verified.

## 9. JIT, escape analysis, and allocation optimization

### 9.1. Source code does not directly reflect final heap allocations

A lambda may be created in source, but the JIT can inline methods, analyze object lifetimes, and optimize away allocations if semantics allow.

This means:

- You cannot count object allocations simply by counting `->` tokens in source.
- You cannot conclude a lambda is slower than a method call just because it has object-like syntax.
- You cannot conclude a lambda is free just because a small benchmark shows no allocations.
- Results depend on compiler, runtime, warmup, call-site profile, and workload.

### 9.2. Escape analysis

Escape analysis analyzes whether an object escapes the current method or thread. In HotSpot, this information can support eliminating certain allocations and locks when the object does not need to exist as a separate object.

### 9.3. Scalar replacement

If an object does not escape and the compiler can prove how it is used, some object allocations can be eliminated; fields can be treated as individual values in optimized machine code.

This is a JIT optimization, **not a guarantee that every lambda or captured object will be scalar-replaced**.

### 9.4. Do not call this optimization default stack allocation

HotSpot documentation describes escape analysis and scalar replacement; HotSpot does not simply move every non-escaping object into a heap object with a stack address. Scalar replacement can eliminate the need to allocate the object rather than creating a full object on the stack.

### 9.5. Lambdas escaping a method

~~~java
static Supplier<String> create() {
    String label = "Java";
    return () -> label;
}
~~~

The lambda is returned to the caller and can be used after `create()` finishes. The implementation must preserve capture semantics; the caller can still read the value of `label`.

It must not store a pointer to a local stack frame whose lifetime has ended. How the runtime maintains the captured value is an implementation detail.

### 9.6. Escaping through a field or collection

~~~java
static final List<Runnable> callbacks =
        new ArrayList<Runnable>();

static void register(String name) {
    callbacks.add(() -> System.out.println(name));
}
~~~

The lambda is kept in the collection longer than the `register` method. The captured value must remain available when the callback runs. If the collection is global/long-lived, captured references may also live long.

### 9.7. Allocation elimination does not change semantics

The compiler may only optimize when observable results remain valid under Java semantics. You must not rely on optimizations to skip side effects, skip exceptions, or alter execution order required by the language.

## 10. Capture and thread safety

### 10.1. Effectively final does not mean the object is thread-safe

~~~java
List<String> items = new ArrayList<String>();

Runnable task = () -> items.add("Java");
~~~

`items` is effectively final, but `ArrayList` is not inherently thread-safe. If multiple tasks concurrently add/remove/read, synchronization or an appropriate concurrent data structure is required.

### 10.2. Capture does not establish a happens-before relationship

Placing a lambda into a variable or invoking a functional method does not automatically establish a happens-before relationship for all mutable data referenced by the lambda.

If submitting tasks via `ExecutorService`, the executor has its own memory consistency rules for submission and task execution; however, post-submission mutations and other shared fields must still be properly managed.

### 10.3. Use AtomicInteger when a shared mutable counter is needed

~~~java
AtomicInteger count = new AtomicInteger();

Runnable task = () -> count.incrementAndGet();
~~~

`AtomicInteger` provides atomic operations for counters. It fits certain counting problems; it does not replace transactions or locks when multiple fields must change consistently together.

### 10.4. Use synchronized when invariants require multiple operations together

~~~java
Object lock = new Object();
List<String> values = new ArrayList<String>();

Runnable task = () -> {
    synchronized (lock) {
        values.add("Java");
    }
};
~~~

The lock is a separately managed object. Every read/write path sharing the same invariant must follow the same synchronization protocol.

### 10.5. Do not mutate captured state from multiple threads without a policy

A lambda may run on an executor, scheduler, or arbitrary callback thread depending on the API used. Do not assume the lambda body always runs on the thread that created it. Define thread ownership, visibility, ordering, and cancellation.

## 11. Capture can retain memory unexpectedly

### 11.1. Capturing all of `this` to use one small field

~~~java
class ReportService {
    private final LargeRepository repository = new LargeRepository();
    private final String reportName = "daily";

    Runnable callback() {
        return () -> System.out.println(reportName);
    }
}
~~~

The lambda references the field through the enclosing instance. If the callback lives long, the reference to `ReportService` may keep `repository` and its associated object graph alive.

If appropriate, capture only the needed value:

~~~java
Runnable callback() {
    final String name = reportName;
    return () -> System.out.println(name);
}
~~~

The compiler/runtime still decides the representation, but in terms of the object graph, the lambda does not need the enclosing instance to read the field if it only needs an immutable String value.

### 11.2. Capturing a large collection when only a number is needed

~~~java
List<Order> orders = loadOrders();

int countAtCreation = orders.size();
Runnable callback = () -> logCount(countAtCreation);
~~~

If the callback only needs the count, capturing the count can avoid retaining the entire collection. This is a lifetime-based design choice; it is not a demand for the compiler to allocate fewer objects.

### 11.3. Listeners need an explicit lifecycle

When registering a callback with an event bus, scheduler, or GUI component, determine:

- Who owns the listener?
- When is it registered?
- When is it unregistered?
- Does the callback retain a reference to a view/controller/session?
- Can it run after resources are closed?

A short lambda does not guarantee a proper lifecycle on its own.

## 12. Implementation-dependent limits: three layers must be distinguished

The phrase “implementation-dependent limits” can refer to several kinds of limits. They should not be collapsed into a single number for captures.

| Limit layer | Who specifies it? | Examples |
| --- | --- | --- |
| Java language rules | JLS | Captured local variables must be final/effectively final |
| Class file / JVM structure | JVMS | Constant pool, method code, locals, parameters, array dimensions limits |
| Runtime / OS resources | JVM implementation and environment | Heap, stack, metaspace, thread count, object allocation |

### 12.1. The JLS does not specify a universal maximum number of captured variables

There is no Java rule like “a lambda can capture at most N local variables” shared across all compilers/JVMs.

However, the compiler must produce a valid representation under class-file/JVM constraints. If an implementation represents captured values via method descriptors or call-site parameters, descriptor limits may become relevant. That **does not turn method parameter limits into an independent capture limit guaranteed by the JLS**.

### 12.2. Some structural class-file/JVM limits

The JVMS specifies general limits, not specific to lambdas:

| Component | Specified structural limit | Meaning |
| --- | --- | --- |
| Constant pool of a class/interface | Limited by a 16-bit count field; spec describes max 65,535 entries | Total constants, class/method/field references, and related data |
| Bytecode of a method | `code_length < 65,536` bytes | A method's code array cannot be arbitrarily long |
| Local-variable slots | Maximum 65,535 slots | `long` and `double` use two slots |
| Operand-stack depth | `max_stack` field has a limit of 65,535 values/units per JVMS | `long`/`double` occupy two units |
| Method descriptor parameters | Maximum 255 parameter units | Instance methods count an extra slot for `this`; `long`/`double` take two |
| Array dimensions | Maximum 255 dimensions | Constraint of JVM array instructions/type descriptors |
| Fields/methods in a class file | 16-bit count field, spec limit 65,535 | Structural limit of a class/interface |

These numbers are structural limits of the class file/JVM, **not application design recommendations**. A compiler may hit smaller practical limits in some cases due to bytecode generation, metadata, or resources.

### 12.3. Do not deduce “255 captured variables”

The 255 parameter unit limit belongs to method descriptors. A compiler may represent a lambda using a call site and an implementation method taking captured arguments; however, that lowering is an implementation strategy.

Do not use 255 as a business constant or validation rule for the number of variables a lambda captures. If the compiler reports descriptor/code/class-file too large, reduce method complexity, split helpers, or redesign data objects.

### 12.4. Heap and object size limits depend on the runtime

`Runtime.getRuntime().maxMemory()` indicates the maximum heap size the JVM will attempt to use under the current configuration. This value is not:

- Free heap space at the time of calling.
- The maximum size of a single object.
- A guarantee that a specific allocation will succeed.
- Total memory of the entire process, native memory, metaspace, and stacks.

Object allocation can fail with `OutOfMemoryError`. Maximum object size also depends on the VM, object layout, GC, alignment, heap size, and OS.

### 12.5. Stack, metaspace, and threads also have their own limits

- Per-thread stacks can run out of space and lead to `StackOverflowError`.
- Class metadata uses a separate runtime memory area (for example, metaspace in HotSpot).
- Thread/native stacks and OS thread resources are limited.
- Excessive class loading or keeping classloaders alive can increase metadata usage.
- A callback/lambda retaining an object graph can increase heap retention even if the function object itself is small.

### 12.6. There is no single `-Xmx`/`-Xss` value suitable for every environment

`-Xmx` and `-Xss` are launcher/runtime options commonly used to configure heap/stack on supporting JVMs. Suitable values depend on workload, container limits, OS, GC, thread count, and latency goals.

Do not copy a number from a laptop to production without measuring memory footprint and concurrency.

## 13. Class-file limits are not a lambda bug

If a class contains too many constants or a method is too large, the compiler may report errors such as code too large, constant pool too large, or unable to generate a valid class file.

Those errors can appear in a class with many lambdas, but can also occur in Java code that uses no lambdas at all.

Typical remediation steps:

1. Split an oversized method into smaller methods with clear responsibilities.
2. Move generated code or large constant tables into appropriate classes/resources.
3. Reduce duplicate constants if generated source creates excessive metadata.
4. Inspect bytecode with `javap -c -v` when you need to identify which method/constant pool is too large.
5. Do not alter source just to fit an imaginary lambda limit.

**Do not invent a capture limit not present in the JLS.** Read the compiler error message and match it against the actual class-file/JVM constraint the compiler reports.

## 14. Measuring allocation and performance properly

### 14.1. Do not use System.nanoTime on a single short run to draw conclusions

The JVM involves class loading, interpreter, JIT compilation, warmup, GC, and background factors. A single measurement easily reflects startup noise rather than steady-state performance.

### 14.2. Use JMH for microbenchmarks

JMH is a dedicated JVM benchmarking tool. When measuring lambdas/method references:

- Include warmup iterations.
- Include multiple measurement iterations and forks.
- Use realistic inputs to prevent dead-code elimination.
- Avoid creating benchmarks where the compiler can precompute results.
- Measure both throughput/latency and allocations if appropriate.
- Do not compare two snippets with different semantics or different workloads.

### 14.3. Use a profiler to inspect actual allocations

Depending on the JDK and environment, you can use Java Flight Recorder (JFR), async-profiler allocation profiling, or equivalent tools. Verify tool support for the deployed runtime.

Do not conclude object counts by looking at source code or calling `System.gc()`.

### 14.4. Escape analysis can skew benchmarks if poorly designed

If an object does not escape and the result is not observed, the JIT may eliminate the allocation or computation. A benchmark must make results meaningfully observable without adding side effects that distort the workload.

### 14.5. Measure full application workload before optimizing captures

Major costs usually lie in I/O, boxing, collection growth, synchronization, parsing, networking, or algorithms. Do not replace lambdas with anonymous classes/loops solely on the assumption that lambdas always allocate more objects.

## 15. Complete Java 8 program: capture, references, and method references

This example tests:

1. Capturing an effectively final local variable.
2. Creating a separate capture per loop iteration.
3. Capturing a reference to StringBuilder and observing object mutation.
4. Capturing a receiver via a bound method reference.
5. Capturing the enclosing instance via `this`.
6. A static method reference requiring no receiver.
7. Capturing a method parameter in a factory.
8. Composing predicates in a primitive stream.
9. Reading max heap info without assuming a specific size.

Save as **CaptureAllocationDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.function.IntPredicate;
import java.util.function.Supplier;

public final class CaptureAllocationDemo {
    static final class Prefixer {
        private final String prefix;

        Prefixer(String prefix) {
            this.prefix = prefix;
        }

        String apply(String value) {
            return prefix + value;
        }

        Supplier<String> captureThis() {
            return () -> prefix;
        }
    }

    private static boolean isPositive(int value) {
        return value > 0;
    }

    private static IntPredicate thresholdAt(int threshold) {
        return value -> value >= threshold;
    }

    public static void main(String[] args) {
        int minimum = 10;
        IntPredicate atLeastMinimum = value -> value >= minimum;
        System.out.println("effectively final capture = "
                + atLeastMinimum.test(12));

        List<IntPredicate> perIteration = new ArrayList<IntPredicate>();
        for (int i = 0; i < 3; i++) {
            final int currentThreshold = i;
            perIteration.add(value -> value >= currentThreshold);
        }
        System.out.println("loop captures = "
                + perIteration.get(0).test(0) + ","
                + perIteration.get(1).test(0) + ","
                + perIteration.get(2).test(0));

        StringBuilder state = new StringBuilder("before");
        Supplier<String> readState = () -> state.toString();
        state.append("-after");
        System.out.println("captured reference sees mutation = "
                + readState.get());

        StringBuilder receiver = new StringBuilder("bound");
        Supplier<String> boundMethod = receiver::toString;
        receiver.append("-receiver");
        System.out.println("bound method reference = " + boundMethod.get());

        Prefixer prefixer = new Prefixer("Java-");
        Function<String, String> boundInstanceMethod = prefixer::apply;
        System.out.println("bound instance method = "
                + boundInstanceMethod.apply("8"));
        System.out.println("this capture = "
                + prefixer.captureThis().get());

        IntPredicate statelessMethodReference =
                CaptureAllocationDemo::isPositive;
        System.out.println("stateless method reference = "
                + statelessMethodReference.test(5));

        IntPredicate capturedPredicate = thresholdAt(7);
        System.out.println("captured parameter = "
                + capturedPredicate.test(7) + ","
                + capturedPredicate.test(6));

        List<Integer> values = Arrays.asList(-2, -1, 0, 1, 2, 3);
        long count = values.stream().mapToInt(Integer::intValue)
                .filter(statelessMethodReference)
                .filter(thresholdAt(2))
                .count();
        System.out.println("composed predicates = " + count);

        System.out.println("runtime max heap is positive = "
                + (Runtime.getRuntime().maxMemory() > 0L));
    }
}
~~~

Compile with a JDK supporting Java 8 target:

~~~bash
javac --release 8 CaptureAllocationDemo.java
java CaptureAllocationDemo
~~~

Directly on JDK 8, you can use `javac CaptureAllocationDemo.java` then `java CaptureAllocationDemo`. All APIs in the source exist since Java 8.

**Compiled and verified stdout:**

~~~text
effectively final capture = true
loop captures = true,false,false
captured reference sees mutation = before-after
bound method reference = bound-receiver
bound instance method = Java-8
this capture = Java-
stateless method reference = true
captured parameter = true,false
composed predicates = 2
runtime max heap is positive = true
~~~

### 15.1. Explaining the output

- `effectively final capture = true`: the lambda uses the local variable `minimum=10`.
- `loop captures = true,false,false`: each predicate holds threshold 0, 1, and 2; the tested value is 0.
- `captured reference sees mutation = before-after`: the lambda holds a reference to StringBuilder, which was appended after lambda creation.
- `bound method reference = bound-receiver`: the determined receiver is the same StringBuilder.
- `bound instance method = Java-8`: the method reference invokes an instance method on `Prefixer`.
- `this capture = Java-`: the lambda returns the field of the enclosing instance.
- `stateless method reference = true`: method reference to a static method checking positive numbers.
- `captured parameter = true,false`: the `thresholdAt(7)` factory creates a predicate configured with threshold.
- `composed predicates = 2`: in the list, the two numbers 2 and 3 are both positive and greater than or equal to 2.
- `runtime max heap is positive = true`: the demo only verifies the JVM provides a positive max heap value in the running runtime; it does **not** fix a byte count or infer object limits.

### 15.2. Why not print the count of lambda allocations?

The JLS allows implementations to allocate new instances or reuse existing instances; the JIT can also eliminate some allocations. Therefore, printing a fixed count would be misleading if treated as a Java contract.

If allocations must be measured, use a benchmark/profiler on the exact JDK, JVM flags, workload, and deployment environment.

## 16. Common mistakes

### Mistake 1 — Capturing a local variable and then reassigning it

The variable is not effectively final and the compiler rejects it. **Fix:** create a separate final/effectively final variable if you need to snapshot the value.

### Mistake 2 — Thinking a final reference makes the object immutable

The reference does not change, but the object may be mutable. **Fix:** choose an immutable object or manage state/concurrency separately.

### Mistake 3 — Capturing a reference and expecting a deep copy

Lambdas hold the reference per semantics, rather than copying the whole graph. **Fix:** create an explicit snapshot/copy when needed.

### Mistake 4 — Using an array holder to bypass effectively final

The code may run, but it creates hard-to-read mutable shared state. **Fix:** use a holder with clear semantics like AtomicInteger or an object owning the state.

### Mistake 5 — Capturing an incrementing `for` loop control variable

The variable is not effectively final. **Fix:** create a final variable per loop iteration.

### Mistake 6 — Thinking capturing a variable captures a stack pointer

This is not Java semantics. **Fix:** understand language guarantees; do not rely on internal stack/heap layouts.

### Mistake 7 — Confusing capture with invocation

Creating a lambda does not mean the lambda body runs immediately. **Fix:** separate evaluation/capture from functional method invocation.

### Mistake 8 — Thinking `this` in a lambda is the lambda object

In a lambda, `this` is the enclosing instance. **Fix:** remember lexical semantics of lambdas.

### Mistake 9 — Capturing an entire service just to take one small value

This can keep a large object graph alive longer. **Fix:** capture minimal data and manage listener lifecycles.

### Mistake 10 — Thinking method references are always stateless

`service::handle` captures the receiver. **Fix:** distinguish bound and unbound method references.

### Mistake 11 — Thinking a bound method reference calls the method upon creation

The expression creates a function object; the method is called when the functional method runs. **Fix:** separate receiver binding and invocation.

### Mistake 12 — Comparing lambdas with ==

Identity is not guaranteed. **Fix:** compare results/behavior or use a separate business ID.

### Mistake 13 — Synchronizing on a lambda

Object identity is not stable under the contract. **Fix:** create a dedicated lock object.

### Mistake 14 — Using identityHashCode as a key or ID

Not guaranteed unique or durable. **Fix:** use an application-managed identifier.

### Mistake 15 — Thinking stateless lambdas are always cached

Implementations may reuse or allocate anew. **Fix:** do not rely on caching behavior.

### Mistake 16 — Thinking capturing lambdas always allocate a new object every time

The runtime can reuse suitable objects and the JIT can optimize. **Fix:** measure real allocations.

### Mistake 17 — Treating invokedynamic as a language requirement

It is a common compiler/runtime strategy, not the only way required by the JLS. **Fix:** do not depend on bytecode details in business logic.

### Mistake 18 — Depending on generated lambda class names

Names/class layouts are implementation details. **Fix:** use the functional interface contract.

### Mistake 19 — Assuming escape analysis always eliminates allocations

Optimization depends on runtime profile and analyzability. **Fix:** do not write correctness/performance assumptions based on optional optimizations.

### Mistake 20 — Calling scalar replacement stack allocation

These are two different concepts. **Fix:** accurately describe that some object allocations can be eliminated and fields handled as scalar values.

### Mistake 21 — Thinking effectively final guarantees thread safety

It only protects the local binding, not the mutable object. **Fix:** use appropriate synchronization/atomic/concurrent collections.

### Mistake 22 — Using long-lived lambda callbacks without unregistering listeners

Callbacks can retain object graphs and resources longer. **Fix:** manage registration/unregistration.

### Mistake 23 — Assuming every JVM has the same heap/object-size limit

Resources depend on VM/OS/config. **Fix:** measure and configure in actual deployment.

### Mistake 24 — Confusing 255 method parameter units with 255 captured variables

There is no such portable deduction. **Fix:** understand this is a method descriptor limit; lambda representation is chosen by the implementation.

### Mistake 25 — Mistaking class-file code limits as a lambda-specific limit

The code length limit applies to all methods. **Fix:** split oversized methods/classes along reasonable boundaries.

### Mistake 26 — Using Runtime.maxMemory as free heap

It is the configured maximum heap limit, not free heap space. **Fix:** use proper metrics and profilers.

### Mistake 27 — Benchmarking a lambda once with nanoTime

Warmup/JIT/GC skew the results. **Fix:** use JMH with warmup, forks, inputs, and an allocation profiler.

### Mistake 28 — Adding uncontrolled side effects to stop benchmark optimization

This can alter the workload being measured. **Fix:** use JMH Blackhole/proper benchmark design.

### Mistake 29 — Using serialized lambdas as a long-term storage format

Serialized lambdas contain implementation details and constraints on captured values. **Fix:** serialize an application-owned DTO/schema.

### Mistake 30 — Optimizing captures before having metrics

Latency may come from I/O, boxing, other allocations, or algorithms. **Fix:** profile first, optimize measured bottlenecks.

## 17. Checklist when designing lambdas and callbacks

Before capturing, ask yourself:

1. Is the local variable final/effectively final?
2. Am I capturing a primitive value or an object reference?
3. Is the referenced object mutable?
4. Does the lambda run immediately or after the method finishes?
5. Is the lambda stored in a long-lived collection/listener/executor?
6. Does capturing `this` retain a large object graph?
7. Does a bound method reference retain the receiver longer than expected?
8. Do multiple threads read/write the captured object concurrently?
9. Is an Atomic/lock/concurrent collection needed?
10. Am I relying on lambda object identity?
11. Am I assuming a lambda always allocates anew?
12. Is low-level LambdaMetafactory really needed?
13. Can a simpler method reference/lambda be written?
14. Is the method/class approaching class-file limits?
15. Have allocations been measured with JMH/profiler?
16. Have the exact JVM, heap, stack, and container limits been checked?
17. Are callbacks unregistered when resources close?
18. Is there serialization or persistence of lambdas? If so, is there a more durable schema?

### 17.1. Testing matrix

| Case | What to verify |
| --- | --- |
| Capture final local | Compiles and produces correct result |
| Capture effectively final local | Compiles |
| Reassign captured local | Compile-time error |
| Increment captured local | Compile-time error |
| Capture primitive | Value matches capture time |
| Capture mutable reference | Same object, mutations observable |
| Capture `this` | `this` is enclosing instance |
| Bound method reference | Correct selected receiver |
| Unbound method reference | Receiver supplied at invocation |
| Capture in `for` loop | Each iteration has its own value |
| Capture in enhanced-for | Verify per-iteration semantics |
| Callback returned from method | Captured value remains usable |
| Long-lived callback | Does not retain object graph/resources unexpectedly |
| Multi-threaded lambda execution | Shared mutable state is safe |
| Lambda identity comparison | Code does not rely on identity |
| Different runtimes | Same functional interface behavior |
| Different compilers | No dependency on class names/bytecode layout |
| JIT enabled/disabled | Same semantic results |
| Allocation profiling | Measured on warmed-up workload |
| Large class files | Properly identify limits and split code sensibly |

## 18. Self-check questions

**Question 1.** What is capture in a lambda?

**Answer:** Using a local variable, parameter, `this`, or receiver from the enclosing scope of a lambda to produce a function object that can use those values upon invocation.

**Question 2.** What condition must a captured local variable satisfy?

**Answer:** It must be final or effectively final.

**Question 3.** Does an effectively final variable need to be declared with the `final` keyword?

**Answer:** No. The compiler infers it from the variable not being reassigned.

**Question 4.** Why does capturing a local primitive differ from capturing an object reference?

**Answer:** A primitive is a primitive value; a reference is a value pointing to an object. Mutations to the object remain observable through the same reference.

**Question 5.** Does a `final` reference make an object immutable?

**Answer:** No. It only prevents reassigning the reference.

**Question 6.** Can an incrementing `for`-loop variable be captured directly?

**Answer:** No if that variable is not effectively final. Create a final/effectively final variable per iteration.

**Question 7.** What does `this` inside a lambda point to?

**Answer:** The enclosing instance, not a separate `this` object of the lambda.

**Question 8.** Does `service::handle` capture?

**Answer:** Yes. It is a bound method reference; the receiver `service` is determined when the expression is created.

**Question 9.** Does `Type::instanceMethod` capture a specific receiver?

**Answer:** No. The receiver is supplied as input when the functional method is called.

**Question 10.** Does lambda evaluation immediately run the lambda body?

**Answer:** No. It produces a function object reference; the body runs upon functional method invocation.

**Question 11.** Does the JLS require every lambda evaluation to allocate a new object?

**Answer:** No. An implementation may allocate a new instance or refer to an existing suitable instance.

**Question 12.** Can `==` be used to determine whether two lambdas are the same object?

**Answer:** You must not rely on that result; identity is not guaranteed.

**Question 13.** Should you synchronize on a lambda?

**Answer:** No. Use a dedicated lock object with a clear lifecycle.

**Question 14.** Are stateless lambdas guaranteed to be cached?

**Answer:** No. Reuse/allocation is an implementation detail.

**Question 15.** Are capturing lambdas guaranteed to create a new object every time?

**Answer:** No. Implementations may reuse suitable instances.

**Question 16.** Is invokedynamic a requirement of the JLS?

**Answer:** No. It is a common strategy of javac/runtime, not a language guarantee.

**Question 17.** What does LambdaMetafactory do?

**Answer:** It supports linkage to create/reuse function objects for functional interfaces from an implementation method handle.

**Question 18.** What is escape analysis used for?

**Answer:** Analyzing whether an object escapes a method/thread, thereby supporting optimizations like eliminating certain allocations/locks.

**Question 19.** Does scalar replacement mean an object is allocated on the stack?

**Answer:** No. It can eliminate the object allocation and treat fields as scalar values.

**Question 20.** Does effectively final protect a mutable object from race conditions?

**Answer:** No. It only restricts reassigning the local binding; the object still needs a concurrency policy.

**Question 21.** Why can a callback keep a service object alive for a long time?

**Answer:** The lambda/method reference captures `this` or the receiver; while the callback remains reachable, the object graph can remain reachable.

**Question 22.** Does the JVM have a fixed maximum number of captured local variables across all implementations?

**Answer:** The JLS does not specify an independent capture number. Compilers/runtimes must still obey class-file/JVM limits appropriate for the chosen representation.

**Question 23.** What does the 255-parameter limit apply to?

**Answer:** Method descriptor parameter units in the JVM, including the `this` slot for instance methods and two units for long/double; not a portable “255 lambda captures” limit.

**Question 24.** What does `Runtime.maxMemory()` return?

**Answer:** The maximum amount of heap the JVM will attempt to use under the current configuration, not free heap or maximum object size.

**Question 25.** How should lambda allocations be measured?

**Answer:** Use an appropriate benchmark/profiler such as JMH and allocation profiling on the real workload/JDK, not counting objects from source syntax.

## 19. Summary

- **Capture** allows lambdas/method references to use data from the enclosing context. Evaluation, capture, and invocation are distinct moments in time.
- Captured local variables, parameters, and exception parameters must be **final or effectively final**.
- Capturing primitives and capturing references have different semantics. An effectively final reference can still point to a mutable object.
- In a lambda, `this` is the enclosing instance. Bound method references like `service::handle` hold the selected receiver.
- **There is no guarantee that a lambda is freshly allocated each time**. The runtime may create an object or reuse a suitable existing one; identity is unpredictable.
- javac commonly uses `invokedynamic`/`LambdaMetafactory`, but bytecode, class names, and object layouts are implementation details.
- The JIT/HotSpot may use escape analysis and scalar replacement to eliminate certain allocations; optimizations are not contracts for code to rely on.
- Capturing `this`/receivers can retain object graphs longer; manage callback lifecycles and memory retention.
- **The JLS does not set a universal maximum number of captured variables**. The JVMS has general class-file limits such as constant pool, method code, locals, parameters, and array dimensions.
- Heap, stack, object size, and thread capacity depend on the JVM/OS/configuration; measure on the actual runtime.
- **The Java 8 demo compiled and ran** to verify effectively-final capture, per-loop capture, mutable references, bound method references, `this`, and predicate composition.

### Official references

- [Java Language Specification 8 — Lambda Expressions, `15.27](https://docs.oracle.com/javase/specs/jls/se8/html/jls-15.html#jls-15.27)
- [Java Language Specification 26 — Lambda Expressions, `15.27](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.27)
- [Java Language Specification 26 — Effectively final variables, `4.12.4](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.12.4)
- [Java Virtual Machine Specification 26 — Class File Format and Limits, `4](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-4.html)
- [Java SE 26 API — LambdaMetafactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/LambdaMetafactory.html)
- [Oracle JDK 8 — HotSpot Escape Analysis](https://docs.oracle.com/javase/8/docs/technotes/guides/vm/performance-enhancements-7.html)
- [Oracle JDK 24 — HotSpot Virtual Machine Performance Enhancements](https://docs.oracle.com/en/java/javase/24/vm/java-hotspot-virtual-machine-performance-enhancements.html)
- [Java SE 8 API — Runtime.maxMemory](https://docs.oracle.com/javase/8/docs/api/java/lang/Runtime.html#maxMemory--)
- [Java SE 8 API — IntPredicate](https://docs.oracle.com/javase/8/docs/api/java/util/function/IntPredicate.html)
- [Java SE 8 API — Supplier](https://docs.oracle.com/javase/8/docs/api/java/util/function/Supplier.html)
