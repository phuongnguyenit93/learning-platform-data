# Local Variable Slots, Operand Stack, and Per-Invocation Data

Every time a Java method is invoked, the JVM creates a **stack frame** to hold the state of that invocation. The frame contains a local variables area, an operand stack, and data supporting method execution. When the method returns or an exception escapes the method, the corresponding frame is removed from the running thread's JVM stack.

The two structures most important to understand inside a frame are **local variables** and the **operand stack**. Local variables store parameters and local variables in indexed slots. The operand stack is a temporary stack that bytecode uses to fetch operands, perform computations, pass arguments when invoking methods, and receive return values.

Each invocation has its own state. Therefore, when a method calls itself recursively, each invocation has an independent frame with its own parameter values and local variables. Frames belong to a thread; objects pointed to by reference variables are typically stored on the heap and can be accessed by multiple threads.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role and lifecycle of a stack frame in the JVM.
2. Determine how parameters and local variables map to local variable slots.
3. Distinguish slots of a static method from those of an instance method.
4. Explain why long and double occupy two slots in the local variable array.
5. Trace changes on the operand stack across bytecode instructions.
6. Describe how method calls, return values, and exceptions use frames.
7. Distinguish per-invocation data from objects on the heap and class metadata.
8. Relate frames, local variables, and the operand stack to recursion, StackOverflowError, thread dumps, and JIT.

## 1. What Is a Stack Frame?

### 1.1. One Method Call Creates One Frame

The JVM uses a separate JVM stack for each thread. When a thread invokes a Java method, the JVM creates a new frame for that invocation and places it on top of the stack. The caller method's frame remains underneath while the called method is running.

When the called method completes normally, its frame is removed from the stack and control returns to the caller method. If an exception is not handled within the current method, the JVM removes that frame and continues searching for an exception handler in the caller's frame.

~~~text
A running thread:

Top of stack
+------------------------------+
| Frame: calculate()           |  <- currently executing method
|   local variables            |
|   operand stack              |
+------------------------------+
| Frame: processOrder()        |  <- caller
|   local variables            |
|   operand stack              |
+------------------------------+
| Frame: main()                |
|   local variables            |
|   operand stack              |
+------------------------------+
Bottom of stack
~~~

Each thread has its own JVM stack. Two threads can call the same method simultaneously, and each call creates a frame on its respective thread's stack. They do not share each other's local variable slots or operand stack.

### 1.2. Logical Components of a Frame

In the JVM model, a frame has these main components:

| Component | Role |
|---|---|
| Local variable array | Stores parameters and local variables addressed by slot index. |
| Operand stack | Holds temporary values for bytecode to perform operations and invoke methods. |
| Runtime constant pool reference | Links the frame to the runtime constant pool of the class declaring the current method, supporting dynamic linking. |
| Other execution data | Implementation-specific information needed to return to the caller, handle exceptions, and support runtime operations. |

The local variable array and operand stack are the two structures used directly by bytecode. Supporting data may be organized differently across JVM implementations.

A frame is a logical concept of the JVM specification. Do not think of every frame as always being a Java object accessible from the program. The JVM may use internal memory regions and optimizations to execute frames.

### 1.3. Frame Lifecycle

~~~mermaid
flowchart TD
    A["Thread executes caller method"] --> B["Encounters method invocation instruction"]
    B --> C["Create frame for new invocation"]
    C --> D["Initialize parameters and local variables"]
    D --> E["Execute bytecode on operand stack"]
    E --> F{"Method completes?"}
    F -->|"Normal return"| G["Retrieve return value if any"]
    G --> H["Pop current frame"]
    H --> I["Resume caller"]
    F -->|"Unhandled exception"| J["Search for exception handler"]
    J -->|"Handler exists in frame"| K["Jump to handler"]
    J -->|"No handler"| L["Unwind frame"]
    L --> M["Search handler in caller"]
~~~

A frame exists for as long as the invocation requires it. A recursive call creates an additional frame for each call level. As recursion unwinds, frames are removed in reverse order.

### 1.4. Invocation Data Differs from Class and Object Data

Three data scopes must be distinguished:

- **Invocation data:** parameters, local variables, and intermediate values of a single call; represented inside the frame.
- **Object data:** fields of an object and state that multiple threads may reference together; typically stored on the heap.
- **Class data:** metadata, method information, runtime constant pool, and static data; belongs to the class's runtime structures.

Example:

~~~java
class Counter {
    static int totalCreated;

    int value;

    int add(int delta) {
        int result = value + delta;
        return result;
    }
}
~~~

In an invocation of add:

- this and delta are parameters in local variable slots.
- result is a local variable in the frame.
- value is a field of the Counter object.
- totalCreated is a static field attached to the Counter class.

The result variable of two invocations of add are two independent values in two frames. The value field belongs to the object referenced by this. If two threads call the method concurrently on the same object, they have separate frames yet can read or write the value field together; synchronization and the Java Memory Model must be considered in that case.

## 2. Local Variable Array and Slots

### 2.1. What Is a Slot?

The local variable array is an area containing values addressed by non-negative integer indices starting at 0. Each position is called a **slot**.

Bytecode does not access variables by Java names like count or result. It reads and writes by slot, for example:

- iload_0: loads an int from slot 0 onto the operand stack.
- aload_1: loads a reference from slot 1 onto the operand stack.
- istore_2: pops an int from the operand stack and stores it in slot 2.
- astore_3: pops a reference from the operand stack and stores it in slot 3.

Variable names in source code mainly serve programmers and debugging tools. Variable name information may appear in the class file's LocalVariableTable if the compiler emits debug metadata, but bytecode operates on slots.

### 2.2. Static Methods Have No this Slot

For a static method, the first slot is used for the first parameter. There is no this parameter because the method is not invoked on a specific instance.

~~~java
static int multiply(int left, int right) {
    int result = left * right;
    return result;
}
~~~

A typical slot layout:

| Slot | Value |
|---:|---|
| 0 | left |
| 1 | right |
| 2 | result |

This layout fits the illustrative method. The compiler can reuse slots for variables whose lifetimes do not overlap; therefore, do not infer that every source variable always has its own dedicated slot lasting throughout the method.

### 2.3. Instance Methods Have a this Slot

For an instance method, slot 0 holds the this reference. Parameters are placed after this in declaration order and according to the number of slots each data type occupies.

~~~java
class Account {
    private int balance;

    int deposit(int amount) {
        int updated = balance + amount;
        balance = updated;
        return updated;
    }
}
~~~

Typical local variable slot layout:

| Slot | Value |
|---:|---|
| 0 | this |
| 1 | amount |
| 2 | updated |

When bytecode needs to read the balance field, it loads this onto the operand stack and uses a field-access instruction. The balance field is not inside the frame's local variable array; it is state belonging to the Account object.

### 2.4. Data Types Affect Slot Count

In the JVM's local variable array model:

- int, float, and boolean, byte, char, short when represented on the operand stack use one slot.
- Object or array references use one slot.
- long and double occupy two consecutive slots.

Static method example:

~~~java
static long calculate(int count, long offset, double factor, Object marker) {
    long result = offset + count;
    if (marker != null) {
        result += (long) factor;
    }
    return result;
}
~~~

Parameter layout:

| Slot | Content |
|---:|---|
| 0 | count (int) |
| 1–2 | offset (long) |
| 3–4 | factor (double) |
| 5 | marker (reference) |
| 6–7 | result (long), in a typical compiler layout |

This method requires at least 8 slots if result is placed at slots 6–7. The actual local variable layout is generated by the compiler; use javap to inspect slots and the max_locals limit in the method's Code attribute.

The two slots of a long or double represent a single logical value. Each slot cannot be treated as an independent variable readable by ordinary int instructions.

### 2.5. max_locals and Slot Scope

In a method's Code attribute, the class file contains max_locals, which is the number of slots in the local variable array needed for that method.

max_locals must accommodate the parameters and local variables used by bytecode. For instance methods, the this slot is counted as well. Since long and double take two slots, they increase the required slot count.

A slot can be reused for another variable when the two variables' lifetimes do not overlap. This explains why two differently named variables in source code can appear at the same slot index across different bytecode segments.

Example:

~~~java
static void example(boolean condition) {
    if (condition) {
        int first = 10;
        System.out.println(first);
    } else {
        int second = 20;
        System.out.println(second);
    }
}
~~~

first and second do not need to exist simultaneously. The compiler can place them in the same slot if bytecode generation permits. Variable names do not dictate slots; liveness and the compiler's slot allocation strategy determine the actual layout.

### 2.6. Instructions for Reading and Writing Local Variables

Common bytecode instructions:

| Instruction | Function |
|---|---|
| iload, iload_n | Reads an int from a local variable slot. |
| lload, lload_n | Reads a long. |
| fload, fload_n | Reads a float. |
| dload, dload_n | Reads a double. |
| aload, aload_n | Reads a reference. |
| istore, istore_n | Writes an int. |
| lstore, lstore_n | Writes a long. |
| fstore, fstore_n | Writes a float. |
| dstore, dstore_n | Writes a double. |
| astore, astore_n | Writes a reference. |
| iinc | Increments or decrements a local int by a signed constant. |

The suffixes _0, _1, _2, _3 are short instruction forms for common slot indices. For higher indices or increment values outside the short instruction range, bytecode can use the general form or the wide prefix.

~~~text
iload_0
iload_1
iadd
istore_2
~~~

The sequence above reads two integers at slots 0 and 1, adds them on the operand stack, and stores the result in slot 2.

### 2.7. Local Variable Slots Are Not CPU Registers

A slot is a JVM bytecode concept, not a physical CPU register. When the interpreter runs, the JVM manages local variables according to the frame model. When JIT compiles, values may be placed in CPU registers, stored on the native stack, eliminated if no longer needed, or reconstructed during deoptimization.

Therefore, do not deduce from slot 0 that the value always resides in the first CPU register or at a fixed memory offset. Slots define how bytecode references values in the JVM model.

## 3. Operand Stack

### 3.1. The Operand Stack Is a Temporary Stack

Each frame has its own operand stack. When a method starts, the operand stack is empty. Bytecode instructions push values onto the stack, pop values off the stack, or replace a group of values with a result.

The operand stack follows the LIFO (Last In, First Out) principle: the most recently pushed value is generally the first value popped.

Example:

~~~text
Empty stack:      []
iconst_2:         [2]
iconst_3:         [2, 3]
iadd:             [5]
istore_0:         []
~~~

After iconst_2 and iconst_3, two integers sit on the stack. iadd pops those two values, adds them, and pushes the result 5 onto the stack. istore_0 pops the result and writes it into local variable slot 0.

### 3.2. max_stack

A method's Code attribute contains max_stack, describing the maximum required depth of the operand stack in slot units under the JVM model.

Example:

~~~java
static int add(int a, int b) {
    return a + b;
}
~~~

A typical bytecode sequence:

~~~text
0: iload_0
1: iload_1
2: iadd
3: ireturn
~~~

The deepest operand stack is 2 int values before executing iadd. Thus max_stack is at least 2 for this simple method. The exact value in the class file is generated by the compiler.

For long and double, remember the category 2 value rule and how the JVM counts stack depth in slots. When analyzing bytecode, do not merely count visual elements while ignoring sizes in the JVM model.

### 3.3. Operand Stack Manipulation Instructions

Several key instructions:

| Instruction | General effect |
|---|---|
| pop | Discards one category 1 value at the top of the stack. |
| pop2 | Discards one category 2 value or two category 1 values in valid forms. |
| dup | Duplicates the top category 1 value on the stack. |
| dup2 | Duplicates one category 2 value or two category 1 values in valid forms. |
| swap | Swaps the top two category 1 values on the stack. |
| iadd, ladd, fadd, dadd | Adds two values of the same type group and pushes the result. |
| getfield | Pops an object reference, reads a field, and pushes the field value. |
| putfield | Pops an object reference and a value, writes the field. |

Stack manipulation instructions have type and category constraints. pop or swap cannot be used arbitrarily on any combination of values. The bytecode verifier checks stack shape and data types at control-flow points.

### 3.4. Category 1 and Category 2

In the JVM operand stack model:

- Category 1 includes values such as int, float, reference, and smaller primitive types represented as int.
- Category 2 includes long and double.

This classification matters for instructions like dup, pop2, and dup2. For example, dup only duplicates a category 1 value. If the top of the stack is a long, bytecode must use the instruction form appropriate for category 2.

### 3.5. The Stack Must Be Consistent Across Control Branches

Consider the code:

~~~java
static int choose(boolean flag, int a, int b) {
    if (flag) {
        return a + 1;
    }
    return b + 2;
}
~~~

Bytecode can branch. At control-flow merge points, the verifier needs to determine valid stack state and types. One branch cannot leave an extra value on the operand stack while another branch leaves the stack empty if the merge point requires the same state.

This is one reason bytecode cannot simply be an arbitrary sequence of instructions. Stack depth and value types must match across valid control-flow paths.

## 4. Tracing a Method Through Local Variables and Operand Stack

### 4.1. Simple Addition Example

~~~java
static int sum(int left, int right) {
    int result = left + right;
    return result;
}
~~~

Slot layout:

| Slot | Content |
|---:|---|
| 0 | left |
| 1 | right |
| 2 | result |

Common bytecode:

~~~text
0: iload_0
1: iload_1
2: iadd
3: istore_2
4: iload_2
5: ireturn
~~~

Progression:

| Instruction | Local variables | Operand stack |
|---|---|---|
| Start | left=a, right=b, result uninitialized | [] |
| iload_0 | Unchanged | [a] |
| iload_1 | Unchanged | [a, b] |
| iadd | Unchanged | [a+b] |
| istore_2 | result=a+b | [] |
| iload_2 | Unchanged | [a+b] |
| ireturn | Frame about to end | int value returned to caller |

This example shows that local variables hold named data or parameters of an invocation, while the operand stack is where instructions perform temporary operations.

### 4.2. Instance Method Reading a Field

~~~java
class Cart {
    private int itemCount;

    int addItems(int quantity) {
        return itemCount + quantity;
    }
}
~~~

Parameter layout:

| Slot | Content |
|---:|---|
| 0 | this |
| 1 | quantity |

Conceptual bytecode sequence:

~~~text
aload_0
getfield Cart.itemCount
iload_1
iadd
ireturn
~~~

Walkthrough:

1. aload_0 loads the this reference onto the operand stack.
2. getfield pops the object reference, reads itemCount, and pushes the int value onto the stack.
3. iload_1 loads quantity onto the stack.
4. iadd adds the two integers.
5. ireturn returns the result to the caller.

The itemCount field resides in the Cart object on the heap. The frame only holds the this reference, the quantity parameter value, and needed temporary values.

### 4.3. References Are Passed by Value

When calling a method with an object argument, the reference value is passed into the callee's local variable. The JVM does not copy the entire object into the new frame.

~~~java
static void rename(StringBuilder builder) {
    builder.append("-updated");
}
~~~

The rename frame contains a reference to the StringBuilder. The StringBuilder object remains on the heap. If the caller and callee both hold references to the same object, mutations to the object's state can be observed by the caller after the method returns.

Reassigning the builder variable inside the callee only changes that frame's local slot; it does not automatically change the caller's reference variable.

### 4.4. Method Calls Create New Frames

Consider:

~~~java
static int increment(int value) {
    return value + 1;
}

static int calculate(int base) {
    int next = increment(base);
    return next * 2;
}
~~~

When calculate calls increment:

- The calculate frame stays on the JVM stack.
- The JVM creates the increment frame at the top of the stack.
- The argument value base is placed into increment's local variable slot.
- increment executes on its own operand stack.
- When increment returns, its frame is removed.
- The return value is placed onto calculate's operand stack for the next instruction to use.

~~~mermaid
sequenceDiagram
    participant T as Thread
    participant C as Frame calculate
    participant I as Frame increment
    T->>C: Call calculate(base)
    C->>I: invoke increment(base)
    Note over C: Frame calculate is preserved
    Note over I: local slot 0 = value
    I->>I: Compute value + 1
    I-->>C: ireturn result
    Note over I: Frame increment is popped
    C->>C: Multiply result by 2
    C-->>T: Return result
~~~

The caller does not lose its state while the callee runs. The caller frame keeps its own local variables and operand stack; after the callee returns, the caller continues from the call site.

## 5. Per-Invocation Data and Recursion

### 5.1. Each Recursive Call Has Its Own Frame

Example:

~~~java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

When calling factorial(3), the invocations have different parameters:

~~~text
Top of stack
+------------------------------+
| factorial(1)                 |
| local slot 0: n = 1          |
+------------------------------+
| factorial(2)                 |
| local slot 0: n = 2          |
+------------------------------+
| factorial(3)                 |
| local slot 0: n = 3          |
+------------------------------+
| caller                       |
+------------------------------+
Bottom of stack
~~~

Each frame holds its own n. When factorial(1) returns 1, that frame is removed; factorial(2) resumes and computes 2 * 1; then factorial(3) computes 3 * 2.

Frames of the same method can share the same slot indices, yet they are distinct data areas because they belong to different invocations.

### 5.2. StackOverflowError

Recursion without a base case or an overly deep call chain can cause the JVM stack to exceed its limit. When no more frames can be created, the JVM may throw StackOverflowError.

~~~java
static void recurse() {
    recurse();
}
~~~

Each time recurse calls itself, a new invocation is created. With no base case, frames continue being pushed onto the stack until the limit is reached.

StackOverflowError is typically a sign of:

- Infinite recursion.
- Deeper-than-expected recursion.
- Excessively deep nested call chains.
- Callbacks or event handlers forming a call cycle.

Increasing the stack size with a JVM option like -Xss may shift the threshold, but it does not fix an infinite recursion logic bug. Furthermore, larger per-thread stacks can increase memory consumption when the application creates many threads.

### 5.3. Stack Frames Are Not Heap Objects

A frame belongs to the thread's JVM stack. It is not managed like an ordinary object in the Java heap. When the frame finishes, the corresponding invocation state is no longer used under the execution model.

However, a local variable may hold a reference to an object on the heap. While that reference is live and considered needed by the JVM, the object may remain reachable from the thread stack. After the invocation ends, if no other reference paths remain, the object becomes eligible for collection by GC.

Do not conclude that every local slot is always a GC root for the entire duration of a frame's existence. The JVM uses liveness information and internal metadata to determine which references must be considered at safepoints.

## 6. Method Calls, Arguments, and Return Values

### 6.1. Arguments Move from Operand Stack to Local Variables

Before a method invocation instruction, bytecode places the receiver (for instance methods) and arguments onto the operand stack in the order required by the call instruction. The method descriptor specifies the number and types of arguments.

When the call executes, the JVM creates the callee frame and initializes the corresponding local variable slots from the receiver and arguments. These values become the new invocation's parameters.

Example:

~~~java
static int combine(int a, int b) {
    return a * 10 + b;
}

static int run() {
    return combine(4, 7);
}
~~~

In run, bytecode must push two arguments onto the operand stack before calling combine. When combine starts, the new frame has slot 0 holding 4 and slot 1 holding 7.

### 6.2. Invocation Instructions

Common JVM method invocation instructions:

| Instruction | Common use case |
|---|---|
| invokestatic | Invokes a static method. |
| invokevirtual | Invokes an instance method with virtual dispatch. |
| invokeinterface | Invokes a method through an interface. |
| invokespecial | Certain special calls such as constructors, private methods, or appropriate calls to superclass methods. |
| invokedynamic | Dynamically linked call via a bootstrap method, commonly used by lambdas and certain language/runtime mechanisms. |

The invoke instructions pop the receiver and arguments from the operand stack according to the descriptor, perform the appropriate invocation process, and resume the caller when the callee completes.

Not all calls use the same dispatch mechanism. invokestatic has no receiver; invokevirtual and invokeinterface need to determine the implementation matching the runtime object type; invokespecial has specific target-selection rules; invokedynamic relies on dynamic linkage.

### 6.3. Return Values Go Back to the Caller

A method with a non-void return type uses the matching return instruction:

| Instruction | Result type |
|---|---|
| ireturn | int and smaller types represented as int |
| lreturn | long |
| freturn | float |
| dreturn | double |
| areturn | reference |
| return | void |

When the callee executes a return instruction, the callee frame is removed. If there is a result, that value is placed onto the caller's operand stack for the caller to continue using.

~~~text
Caller frame:
    operand stack before invoke: [arg1, arg2]

Call callee:
    create new frame
    local variables receive arg1, arg2
    callee executes

Callee return:
    remove callee frame
    push result onto caller operand stack

Caller frame:
    operand stack after invoke: [result]
~~~

If the method returns void, no result value is pushed onto the caller's operand stack.

## 7. Exceptions and Frame Unwinding

### 7.1. Exceptions Are Checked in the Current Frame First

When an exception is thrown, the JVM searches for a matching exception handler in the currently running method. The class file contains an exception table describing protected bytecode regions, catchable exception types, and handler locations.

If a matching handler is found, the JVM transfers control to the handler in the current frame. The operand stack at the handler entry point is set up according to exception handler rules; the throwable is placed on the stack for the handler bytecode to process.

Example:

~~~java
static int parseOrDefault(String value) {
    try {
        return Integer.parseInt(value);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
~~~

If parsing succeeds, the method returns the integer. If NumberFormatException is thrown, the JVM finds the corresponding handler and jumps to the exception-handling code within the same invocation.

### 7.2. Unwinding When No Handler Exists

If the current frame has no matching handler:

1. The JVM removes the current frame from the stack.
2. The exception propagates to the calling method.
3. The JVM searches for a handler in the caller's frame.
4. The process repeats until a handler is found or the exception escapes the thread.

~~~mermaid
flowchart TD
    A["Exception thrown in current frame"] --> B{"Matching handler exists?"}
    B -->|Yes| C["Push throwable onto operand stack"]
    C --> D["Run handler in current frame"]
    B -->|No| E["Pop current frame"]
    E --> F{"Caller frame exists?"}
    F -->|Yes| G["Search handler in caller"]
    G --> B
    F -->|No| H["Exception escapes thread"]
~~~

This process is called stack unwinding. It explains why a stack trace displays the call chain from the exception point back toward the caller.

### 7.3. finally and Cleanup

The Java compiler must ensure the finally block executes according to language semantics when control leaves try/catch normally or via a handled exception as appropriate. Bytecode may contain multiple cleanup paths or metadata to support handling.

However, finally is not a guarantee of cleanup if the process is forcibly killed, the JVM crashes, or Runtime.halt() is called. Also, do not confuse finally with a shutdown hook: finally is tied to the control flow of a single invocation; a shutdown hook is tied to the normal shutdown process of the entire JVM.

## 8. Frames, Threads, and Memory

### 8.1. Each Thread Has Its Own Stack

Each Java thread has its own JVM stack. Therefore:

- Thread A's local variable slots are not shared with Thread B.
- An invocation's operand stack cannot be directly accessed by another thread.
- Each thread has a chain of frames reflecting its own active calls.

However, objects on the heap can be referenced by multiple threads simultaneously. Private local variables do not mean the referenced object is private.

~~~text
Thread A                         Thread B
+----------------------+         +----------------------+
| Frame processA       |         | Frame processB       |
| local slot 0: ref ---+----+    | local slot 0: ref ---+---+
| operand stack        |    |    | operand stack        |   |
+----------------------+    |    +----------------------+   |
                            |                               |
                            v                               v
                     +-------------------------------------------+
                     | Heap: SharedOrder                         |
                     | state = ...                               |
                     +-------------------------------------------+
~~~

If two threads modify the same object without proper synchronization, the application can suffer a race condition. Private JVM stacks do not replace synchronized, volatile, locks, or concurrency utilities.

### 8.2. References in Frames and Garbage Collection

Object references can appear in local variable slots or on the operand stack. The JVM must identify live references so GC does not mistakenly reclaim objects still in use.

Optimized JVMs may use metadata such as OopMaps to describe reference locations at safepoints. When JIT has eliminated or moved values out of bytecode-model slots, debug and liveness metadata help the JVM determine the corresponding state.

Consequently, a heap dump may show that an object is still retained by a thread or runtime reference path, yet may not always directly display every local variable value as written in source code. The ability to inspect local variables depends on debug information, tooling, and JVM state.

### 8.3. Frames and Native Methods

The frame model in this lesson focuses on Java methods. When a thread enters a native method, the JVM uses an implementation-appropriate native mechanism. Native code may have stack frames at the native thread level and manage resources outside the Java heap.

Thus, a Java stack trace may not fully explain all native activity. When errors involve JNI or native libraries, also inspect native stacks, crash logs, and process analysis tools.

## 9. Frames in an Optimized JVM

### 9.1. Bytecode Model and JIT Reality

The JVM specification describes each Java invocation as having a logical frame. However, when JIT optimizes, some methods may be inlined into the caller method. In that case, machine code may not create a separate physical frame corresponding to each Java call as viewed in bytecode.

Example:

~~~java
static int square(int value) {
    return value * value;
}

static int total(int value) {
    return square(value) + 10;
}
~~~

If JIT inlines square into total, the machine code can perform the multiplication directly inside total's code. The call to square no longer requires a separate control transfer in the optimized machine code.

This does not alter program semantics. The JVM keeps sufficient metadata to support stack walking, exceptions, GC, and deoptimization. When needed, the JVM can reconstruct logical frames so runtime tools display accurate stack traces.

### 9.2. Deoptimization Can Reconstruct Frame State

JIT can optimize by keeping values in registers, eliminating intermediate variables, or inlining methods. If optimization assumptions no longer hold, the JVM can deoptimize and restore the required Java state.

Restored state may include:

- Live local variable values.
- Values on the operand stack at the transition point.
- Bytecode offset to resume from.
- Previously inlined logical frames.

Therefore, the frame remains an essential model even when machine code does not preserve the bytecode-style frame structure.

### 9.3. Stack Traces Are Not Necessarily Physical Stack Copies

A stack trace represents the logical call chain observable by the JVM. When JIT inlines methods, stack traces can still show inlined logical methods thanks to metadata. Conversely, some local variable information may no longer be available if the compiler optimized it away or lacked corresponding debug metadata.

When analyzing thread dumps, distinguish:

- The logical method chain shown in the stack trace.
- Implementation-level execution frames.
- Local variable values that a debugger may or may not be able to recover.

## 10. Observing Slots and Operand Stack with JDK Tools

### 10.1. Using javap

Create an example class:

~~~java
public class SlotDemo {
    static long calculate(int count, long offset, double factor, Object marker) {
        long result = offset + count;
        if (marker != null) {
            result += (long) factor;
        }
        return result;
    }

    int addTo(int delta) {
        return delta + 1;
    }
}
~~~

Compile and inspect bytecode:

~~~bash
javac SlotDemo.java
javap -c -v -p SlotDemo
~~~

Key items to check:

- max_locals: number of local variable slots the method requires.
- max_stack: maximum depth of the operand stack in slot units.
- iload, lload, dload, aload: how bytecode reads parameters/variables.
- istore, lstore, dstore, astore: how bytecode writes variables.
- getfield/putfield: operations on instance fields.
- invoke*: how bytecode calls methods.
- ireturn/lreturn/areturn/return: how invocations end.

With the -v option, javap additionally displays the Code attribute, exception table, and class file metadata. Variable names may appear if the class file contains a LocalVariableTable.

### 10.2. Viewing Thread Dumps

While an application is running, you can capture a thread dump with:

~~~bash
jcmd PID Thread.print
~~~

Replace PID with the actual process ID. Thread dumps show thread states and stack trace chains. They are useful for:

- Finding threads executing overly deep call chains.
- Identifying blocked threads or threads waiting on locks.
- Detecting recursion or abnormal call cycles.
- Seeing which methods are active when the system hangs.

Thread dumps typically do not display all local variable values. To inspect variable values, you need a debugger or a tool capable of reading local variables and corresponding debug information.

### 10.3. Using JFR to View Runtime Stack Traces

Java Flight Recorder can record stack traces for events such as allocations, lock contention, thread parking, and certain runtime activities. Stack traces help correlate an event with the active call chain.

For example, when investigating high allocation rates, JFR can show which method created objects and the caller chain leading to allocation. This data helps separate objects created by a specific invocation from long-lived data on the heap.

Available events and detail levels depend on recording configuration and JDK version. Not all local variables are recorded in JFR.

### 10.4. Reading Errors by Frame Structure

| Symptom | Related components | Investigation direction |
|---|---|---|
| StackOverflowError | JVM stack and frame chain | Check recursion, call cycles, and call depth. |
| VerifyError | Bytecode, local variables, and operand stack | Check value types, stack depth, and bytecode instrumentation. |
| ClassCastException | Reference value in frame and object type | Check runtime object type and defining class loader. |
| NullPointerException | Reference in local variable, operand stack, or field | Identify null value at the failing instruction and associated call path. |
| Thread BLOCKED | Current frame and lock ownership | Inspect stack trace and the monitor/lock the thread is waiting on. |
| Objects living longer than expected | Reference from frame or other reference paths | Use a heap dump and analyze GC roots/retained paths. |
| Local values hard to view in debugger | JIT optimization and debug metadata | Check debug symbols, inlining, and deoptimization state. |

## 11. Misconceptions to Avoid

1. **Assuming a method has only one frame across the entire JVM.** Every invocation has its own frame; two threads calling the same method have separate frames, and recursion creates multiple frames.
2. **Assuming slot 0 is always the first parameter.** For instance methods, slot 0 holds this; for static methods, slot 0 is typically the first parameter.
3. **Assuming long and double occupy one slot.** In the local variable array, they occupy two consecutive slots.
4. **Assuming Java variable names are what bytecode uses for access.** Bytecode uses slot indices; variable names may only be stored additionally in debug metadata.
5. **Assuming local variable slots are CPU registers.** Slots belong to the bytecode model; JIT may place values in registers or optimize variables away.
6. **Assuming objects are stored in the frame when a local variable references them.** Frames store reference values; objects typically reside on the heap.
7. **Assuming the operand stack can be accessed arbitrarily like an array.** The operand stack follows LIFO, and bytecode instructions obey type/category rules.
8. **Assuming stack frames always have the exact physical shape of the specification model.** The JVM can inline and optimize, while preserving semantics and the ability to reconstruct logical state.
9. **Assuming private thread stacks make objects thread-safe.** Threads can still share objects on the heap.
10. **Assuming thread dumps always show all local variable values.** Stack traces generally show methods and locations; local variable values require a debugger and appropriate metadata.

## Conclusion

The local variable array and operand stack are two core structures inside a JVM stack frame. Local variable slots store parameters and local variables by index; the operand stack holds temporary values for bytecode to perform calculations, access fields, invoke methods, and return results. For instance methods, slot 0 holds this; long and double occupy two consecutive slots.

Every method invocation creates a separate logical frame on the thread's JVM stack. The caller frame is retained while the callee runs, then resumes when the callee returns. Exceptions can cause the JVM to unwind frames along the caller chain until a handler is found. When reading bytecode, thread dumps, or analyzing StackOverflowError, trace local variable slots, the operand stack, and each invocation's lifecycle to accurately understand execution state.
