# Local Variables, Operand Stack, and How Bytecode Manipulates Data

Java source code describes data using variables, expressions, statements, and method calls. Upon compilation, the compiler translates these constructs into bytecode stored in a class file. Bytecode does not operate directly on variable names from the source code. When a method runs, the JVM creates a stack frame; this frame has a local variable area to hold parameters and local variables, along with an operand stack where instructions pop operands, compute values, and place results.

Understanding these two structures enables systematic bytecode reading: knowing where a value is loaded from, where it currently resides, which instruction consumes it, and how the result is stored or returned. This is foundational for understanding class files, the bytecode verifier, method invocations, and how the JVM executes a program before the JIT optimizes hot code.

This lesson belongs to the **Class file and bytecode** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores the inner workings of the JVM from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize runtime behavior.

After this lesson, you will be able to:

- Describe the roles of the local variable array and operand stack in a stack frame.
- Determine how parameters, local variables, and references are placed into local variable slots.
- Trace the operand stack state across each bytecode instruction.
- Identify instruction groups used to load, store, compute, access fields/arrays, invoke methods, and return results.
- Explain the roles of max_locals, max_stack, and debug info in the Code attribute.
- Use javap to inspect class file bytecode and correlate instructions with corresponding Java code.

## 1. A Method Executes Inside a Stack Frame

Every time a method is invoked, the JVM creates a new frame for that invocation. A frame holds data supporting method execution, including:

1. **Local variable array:** slots holding parameters and local variables.
2. **Operand stack:** a stack area for instructions to pop operands and push results.
3. **Reference to the runtime constant pool of the current class:** supports dynamic linking operations, such as symbol resolution in method calls or field accesses.

When the method returns normally or throws an exception that unwinds the stack, that invocation's frame is popped off the stack. Each thread has its own JVM stack, so method invocations across threads have separate frames.

### Diagram of a Frame

~~~text
Executing method
+-------------------------------------------+
| Stack frame                               |
|                                           |
| Local variable array                      |
| +---------------------------------------+ |
| | slot 0: this or first parameter       | |
| | slot 1: next parameter                | |
| | slot 2: local variable                | |
| | ...                                   | |
| +---------------------------------------+ |
|                                           |
| Operand stack                             |
| +---------------------------------------+ |
| | value at top of stack                 | |
| | value underneath                      | |
| | ...                                   | |
| +---------------------------------------+ |
|                                           |
| Runtime constant pool reference           |
+-------------------------------------------+
~~~

This is the logical model of the JVM. How a specific JVM implementation lays out frames in physical memory is an implementation detail. When reading bytecode, use the local variables and operand stack model to reason about instruction state.

## 2. Local Variable Array: Parameters and Local Variables

The local variable array is a sequence of slots indexed starting at 0. Bytecode uses slot indices to read or write values; variable names such as **count**, **message**, or **total** are not mandatory parts of instructions.

### Slot 0 in Instance and Static Methods

For instance methods, slot 0 holds the reference to the current object, i.e., **this**. Parameters are placed sequentially afterward in declaration order.

~~~java
class Invoice {
    int calculate(int quantity, int unitPrice) {
        int total = quantity * unitPrice;
        return total;
    }
}
~~~

For the call **invoice.calculate(3, 100)**, the local variable slots can be understood as follows:

| Slot | Content | Meaning |
|---:|---|---|
| 0 | reference to invoice | this |
| 1 | 3 | quantity |
| 2 | 100 | unitPrice |
| 3 | computed value | total |

For static methods, there is no **this**, so slot 0 holds the first parameter.

~~~java
static int calculate(int quantity, int unitPrice) {
    int total = quantity * unitPrice;
    return total;
}
~~~

In the static method above:

| Slot | Content |
|---:|---|
| 0 | quantity |
| 1 | unitPrice |
| 2 | total |

### long and double Use Two Slots

In the JVM's local variable array model, values of type **long** and **double** occupy two consecutive local variable slots. Other types occupy one slot. For example:

~~~java
static double compute(int count, long offset, double factor) {
    double result = count + offset * factor;
    return result;
}
~~~

Parameter layout:

| Slot | Content |
|---:|---|
| 0 | count |
| 1 | first slot of offset |
| 2 | second slot of offset |
| 3 | first slot of factor |
| 4 | second slot of factor |
| 5 | first slot of result (if allocated this slot by compiler) |
| 6 | second slot of result |

The second slot of a **long** or **double** is not an independent variable for the program to read as a separate value. The two slots combined represent one category 2 value in the JVM model.

The JVM specification also dictates that **boolean**, **byte**, **char**, and **short** types are handled using computational type **int** in many operand stack operations. Thus, we commonly see instructions from the **iload**, **istore**, and **i*** arithmetic groups for these values.

### Slots Can Be Reused

Two local variables with non-overlapping lifetimes can share the same slot once the earlier variable is no longer needed. The compiler can also optimize variable layout based on control flow and type information.

Therefore, do not assume slot counts or slot indices always match source-code variable declaration order one-to-one. Inspect the bytecode and debug metadata of the specific class file.

### max_locals and LocalVariableTable

In a method's Code attribute, the **max_locals** field specifies the number of local variable slots required by that method, including slots used for parameters.

**LocalVariableTable** is optional debug info that may record variable names, descriptors, slot indices, and the bytecode ranges over which variables are in scope. This table is not required for the JVM to execute the method. If a class file is compiled without retaining corresponding debug information, **javap -l** may not display local variable names.

## 3. Operand Stack: Where Instructions Perform Computations

The operand stack is a LIFO (last in, first out) stack area. Most instructions manipulate data according to the pattern:

- Read or pop one or more values from the top of the stack.
- Perform an operation.
- Push the result back onto the stack, or consume the values without producing a result.

Each frame owns its own operand stack. When a method is called, the caller prepares the receiver and arguments on its operand stack in the order required by the invoke instruction. When the called method finishes, its return value (if any) is placed onto the caller frame's operand stack.

### Addition Example

~~~java
static int add(int left, int right) {
    return left + right;
}
~~~

Representative bytecode generated by javac looks like:

~~~text
iload_0
iload_1
iadd
ireturn
~~~

Interpretation:

1. **iload_0** reads slot 0 and pushes the value left onto the operand stack.
2. **iload_1** reads slot 1 and pushes right on top of left.
3. **iadd** pops the two values from the top of the stack, adds them, and pushes the sum back.
4. **ireturn** pops the int value from the top of the stack and returns it to the caller.

Stack state after each instruction:

| Instruction just executed | Operand stack (bottom → top) |
|---|---|
| Start | empty |
| iload_0 | left |
| iload_1 | left, right |
| iadd | left + right |
| ireturn | frame ends and returns int |

The operand stack is not a named-variable storage area. It is an intermediate workspace used by instructions to pass values between computation steps.

### Computation Example with an Intermediate Variable

~~~java
static int calculate(int base, int factor) {
    int result = base + factor * 2;
    return result;
}
~~~

A common bytecode sequence:

~~~text
iload_0
iload_1
iconst_2
imul
iadd
istore_2
iload_2
ireturn
~~~

Tracing the stack:

| Instruction | Operation | Operand stack after instruction |
|---|---|---|
| iload_0 | load base | base |
| iload_1 | load factor | base, factor |
| iconst_2 | push constant 2 | base, factor, 2 |
| imul | multiply top two values | base, factor * 2 |
| iadd | add top two values | base + factor * 2 |
| istore_2 | pop result and store into slot 2 | empty |
| iload_2 | load result | result |
| ireturn | return result | frame ends |

In this example, the value is stored into local slot 2 and then reloaded to return. A different compiler or compiler version may produce an equivalent instruction sequence with a different arrangement, though the stack state at control points must still remain valid per the JVM specification.

### max_stack

The **max_stack** field in the Code attribute indicates the maximum depth required of the operand stack in the method, measured in stack units defined by the specification. This value is determined when the class file is generated.

In the **calculate** example, the stack reaches its maximum depth right after **iconst_2**, when three int values sit on the stack. For category 2 values like **long** and **double**, depth must be calculated according to JVM slot rules; do not merely count logical elements on the stack.

## 4. Bytecode Instruction Groups for Data Manipulation

Instruction names typically indicate the data type or operation. The prefixes **i**, **l**, **f**, and **d** correspond to computational types int, long, float, and double respectively; the prefix **a** is normally used for references.

### Constants and Loading Values

| Instruction | Role |
|---|---|
| iconst_0, iconst_1, ... | Push small int constants encoded directly in the opcode |
| bipush | Push a byte constant sign-extended to int |
| sipush | Push a short constant sign-extended to int |
| ldc | Load a constant from the runtime constant pool |
| iload, lload | Load an int or long from a local variable slot |
| fload, dload | Load a float or double |
| aload | Load a reference from a local variable slot |

Some variants like **iload_0**, **iload_1**, and **aload_0** encode small indices directly inside the opcode for a more compact representation. For larger indices or larger constants, instructions may require additional operands.

### Storing Values

| Instruction | Role |
|---|---|
| istore | Pop an int from the operand stack and write it to a local variable slot |
| lstore | Pop a long and write it to local variable slots |
| fstore | Pop a float and write it to a slot |
| dstore | Pop a double and write it to two slots |
| astore | Pop a reference and write it to a slot |

Example:

~~~java
static int normalize(int input) {
    int value = input;
    value = value + 10;
    return value;
}
~~~

An instruction sequence may load **input** with **iload**, store it in a slot with **istore**, reload it with **iload**, push a constant via **bipush** or an appropriate constant instruction, execute **iadd**, and then write the result back with **istore**.

### Arithmetic Operations

| Group | Examples | Meaning |
|---|---|---|
| Addition | iadd, ladd, fadd, dadd | Add two operands |
| Subtraction | isub, lsub, fsub, dsub | Subtract |
| Multiplication | imul, lmul, fmul, dmul | Multiply |
| Division | idiv, ldiv, fdiv, ddiv | Divide |
| Remainder | irem, lrem, frem, drem | Modulo remainder |
| Negation | ineg, lneg, fneg, dneg | Negate operand |
| Bit shifts | ishl, ishr, iushr, lshl, lshr, lushr | Left/right bit shifts |
| Bitwise logic | iand, ior, ixor, land, lor, lxor | AND, OR, XOR |

For example, **iadd** consumes two int values at the top of the stack and pushes a resulting int value. **ladd** operates on two long values. Integer arithmetic instructions do not automatically check for overflow; integer overflow behavior follows Java type rules.

Integer division by 0 can throw **ArithmeticException**. Floating-point division follows IEEE 754 rules, so its behavior differs from int division.

### Type Conversions

Instructions like **i2l**, **i2f**, **l2i**, **f2d**, and **d2i** convert values between computational types. Some conversions lose precision or truncate fractional parts.

~~~java
static long convert(int count) {
    long value = count;
    return value;
}
~~~

Bytecode can use **i2l** to convert int to long before storing or returning. The compiler only emits conversions when required by expression type semantics.

### Comparisons and Branching

Control-flow instructions read values from the operand stack and decide whether to jump to another bytecode offset:

- **ifeq**, **ifne**, **iflt**, **ifge**, **ifgt**, **ifle** compare one int against 0.
- **if_icmpeq**, **if_icmpne**, **if_icmplt** and variants compare two ints.
- **if_acmpeq**, **if_acmpne** compare references by identity.
- **goto** transfers control unconditionally.
- **tableswitch** and **lookupswitch** represent switch branches.
- **ifnull** and **ifnonnull** check whether a reference is null.

Example:

~~~java
static int abs(int value) {
    if (value < 0) {
        return -value;
    }
    return value;
}
~~~

The compiler may emit a conditional instruction such as **ifge** to jump past the negation branch when the value is non-negative. The operand stack supplies the value to test; the variable **value** remains in its local slot if needed later.

### Array Access

Arrays are referenced by an object reference. Array load/store instructions pop the reference, index, and possibly value from the operand stack.

| Instruction | Element Type |
|---|---|
| iaload / iastore | int |
| laload / lastore | long |
| faload / fastore | float |
| daload / dastore | double |
| aaload / aastore | reference |
| baload / bastore | byte or boolean |
| caload / castore | char |
| saload / sastore | short |
| arraylength | gets array length |

Example:

~~~java
static int readAt(int[] values, int index) {
    return values[index];
}
~~~

Conceptual operation flow:

1. Push the reference of **values** onto the operand stack.
2. Push **index**.
3. **iaload** pops the array reference and index, reads the int element, and pushes the value onto the stack.
4. **ireturn** returns that value.

Array load/store instructions can throw exceptions if the reference is null or the index is out of bounds.

### Accessing Object and Class Fields

| Instruction | Role |
|---|---|
| getfield | Read an instance field from an object |
| putfield | Write an instance field |
| getstatic | Read a static field |
| putstatic | Write a static field |

Example:

~~~java
class Box {
    int value;

    int read() {
        return value;
    }

    void write(int next) {
        value = next;
    }
}
~~~

In the instance method **read**, **aload_0** can load **this**; **getfield** uses the object reference to read the **value** field, then pushes the int onto the operand stack. In **write**, bytecode loads **this** and the parameter **next**, and then **putfield** consumes both values in the order required by the instruction to write the field.

For static fields, instructions do not need an object receiver. The field is identified via a symbolic reference in the class file and resolved by the JVM when needed.

### Invoking Methods

Common method invocation instructions:

| Instruction | Typical Case |
|---|---|
| invokestatic | Invoke a static method |
| invokevirtual | Invoke an instance method using virtual dispatch |
| invokespecial | Invoke a constructor, private method, or certain special calls |
| invokeinterface | Invoke a method via an interface |
| invokedynamic | Invoke via a dynamically linked call site mechanism |

Before an invoke instruction, the operand stack holds the receiver (if applicable) and the arguments matching the method descriptor. The instruction consumes the receiver/arguments; if the method returns a value, that value is pushed onto the caller frame's operand stack.

Example:

~~~java
static int twice(int value) {
    return value * 2;
}

static int calculate(int input) {
    return twice(input) + 1;
}
~~~

In **calculate**, bytecode loads **input**, calls **twice** using **invokestatic**, receives the returned int on the operand stack, pushes the constant 1, then adds and returns the result.

For instance calls, the receiver is normally loaded before arguments. For example, **box.read()** requires the reference to **box** on the operand stack before calling **invokevirtual** or an appropriate invoke instruction.

### Creating Objects and Initializing Constructors

A common bytecode pattern when creating an object:

~~~java
Box box = new Box();
~~~

~~~text
new           // create uninitialized object and push reference onto stack
dup           // keep one reference to use after constructor
invokespecial // call Box.<init>
astore        // store initialized reference into local slot
~~~

**new** creates the object and places an uninitialized reference onto the operand stack. **dup** duplicates the reference on top of the stack. **invokespecial** calls the **<init>** constructor; after initialization, the remaining reference can be stored in a local variable.

The bytecode verifier tracks the special state of uninitialized references to ensure the constructor is invoked properly before the reference is used as an initialized object.

### Return

Return instructions depend on the result type:

- **ireturn** returns an int computational type.
- **lreturn** returns a long.
- **freturn** returns a float.
- **dreturn** returns a double.
- **areturn** returns a reference.
- **return** completes a void method.

The return instruction pops the result (if any) from the operand stack and completes the current frame.

## 5. Stack Manipulation: Rearranging Values on the Operand Stack

Some instructions do not perform arithmetic; instead, they alter the arrangement of values on the stack:

- **pop** discards one category 1 value.
- **pop2** discards one category 2 value or two category 1 values per rules.
- **dup**, **dup_x1**, **dup_x2** duplicate and insert a category 1 value at specified positions.
- **dup2**, **dup2_x1**, **dup2_x2** operate on one category 2 value or two category 1 values in valid stack forms.
- **swap** exchanges the top two category 1 values on the stack.

These instructions have very specific type rules. You cannot arbitrarily apply **dup** to every value combination; the verifier checks whether the stack form is valid for the instruction.

### Why Is dup Needed?

When creating an object, bytecode needs one reference for the constructor call and another reference to continue using the object after the constructor completes. **dup** retains the needed reference.

The compiler may also use stack manipulation instructions in complex expressions or when preparing values for method invocations. When reading bytecode, trace the stack from left to right and note which values are duplicated, consumed, or retained.

## 6. Descriptors and Data Types in Class Files

Bytecode instructions specify operations, whereas descriptors specify parameter and return types of fields or methods.

Descriptor examples:

| Java declaration | Descriptor |
|---|---|
| int | I |
| long | J |
| float | F |
| double | D |
| reference to String | Ljava/lang/String; |
| int[] | [I |
| String[] | [Ljava/lang/String; |
| void method(int, long) | (IJ)V |
| String method() | ()Ljava/lang/String; |

Method descriptors have the form:

~~~text
(parameter-descriptors)return-descriptor
~~~

Example:

~~~java
static long sum(int count, long offset) {
    return count + offset;
}
~~~

The descriptor is:

~~~text
(IJ)J
~~~

It indicates the method takes an int and a long, and returns a long. Descriptors help the JVM and bytecode verifier validate method calls, operand stack value types, and return values.

## 7. The Bytecode Verifier and Stack Validity

The JVM does not blindly read and execute instructions. Class file verification checks numerous conditions to ensure bytecode validity. A critical aspect is the state of local variables and the operand stack at points in the control flow.

The verifier checks, for example, that:

- Instructions reading a slot read a value of a compatible type.
- Integer operations receive appropriate int values on the operand stack.
- Method calls have a receiver and arguments matching the descriptor.
- Control-flow branches do not merge conflicting stack states.
- Return values match the method's return type.
- Uninitialized references follow rules before being used as initialized objects.

### StackMapTable

A class file may contain a **StackMapTable** attribute inside the Code attribute. Stack map frames describe the type states of local variables and the operand stack at specific offsets, which is particularly useful for verifying branching control flow.

For example, after an if/else branch, the verifier needs to know that the branches converge at an offset with compatible stack states. StackMapTable provides the necessary type information in class file format.

StackMapTable is not a runtime log of variable values. It is type metadata serving bytecode verification.

### max_stack and max_locals

The Code attribute contains information such as:

- **max_stack**: maximum required depth of the operand stack.
- **max_locals**: number of local variable slots required.
- **code_length** and the bytecode array.
- Exception table.
- Sub-attributes such as LineNumberTable, LocalVariableTable, or StackMapTable if present.

These limits inform the JVM of the logical frame size required and help verify bytecode validity.

## 8. Reading Bytecode with javap

The JDK provides the **javap** tool to disassemble class files. This tool is very useful when inspecting what instructions the compiler emitted for a Java expression.

### Creating an Example

Save the file **StackExample.java**:

~~~java
public class StackExample {
    static int calculate(int base, int factor) {
        int result = base + factor * 2;
        return result;
    }

    static int add(int left, int right) {
        return left + right;
    }

    static int readAt(int[] values, int index) {
        return values[index];
    }

    public static void main(String[] args) {
        System.out.println(calculate(10, 3));
    }
}
~~~

Compile:

~~~bash
javac -g StackExample.java
~~~

The **-g** option asks the compiler to retain appropriate debug info such as line numbers and the local variable table.

View bytecode:

~~~bash
javap -c StackExample
~~~

View constant pool, descriptors, Code attribute, and stack maps as well:

~~~bash
javap -c -v -l StackExample
~~~

A representative output excerpt for **calculate** may look like:

~~~text
static int calculate(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iconst_2
     3: imul
     4: iadd
     5: istore_2
     6: iload_2
     7: ireturn
~~~

The bytecode address (offset) in the first column shows the instruction's position within the code array. These offsets are not Java line numbers. Different compilers or JDK versions may generate a different yet semantically equivalent instruction sequence.

### Viewing max_stack and max_locals

In the verbose output, look for the Code section of the method:

~~~text
Code:
  stack=3, locals=3, args_size=2
~~~

Meaning:

- **stack=3** is max_stack.
- **locals=3** is max_locals.
- **args_size=2** is the logical argument count of the method in this static example.

Displayed labels may vary by javap version. Cross-reference them with the fields in the class file's Code attribute.

### Viewing Variable Names and Line Numbers

For a class compiled with **-g**, you can inspect debug tables using:

~~~bash
javap -c -l StackExample
~~~

**LineNumberTable** maps bytecode offsets to corresponding source lines. **LocalVariableTable** can show variable names, descriptors, slots, and active ranges. This data supports debuggers and analysis tools; the JVM does not need source variable names to execute instructions.

## 9. A Java Expression Flowing Through Local Variables and the Operand Stack

Consider:

~~~java
static int score(int base, int bonus, int multiplier) {
    int adjusted = base + bonus;
    return adjusted * multiplier;
}
~~~

A typical compilation:

~~~text
iload_0
iload_1
iadd
istore_3
iload_3
iload_2
imul
ireturn
~~~

For a static method, slots 0, 1, and 2 hold **base**, **bonus**, and **multiplier** respectively; slot 3 holds **adjusted**.

Execution flow:

1. Load base.
2. Load bonus.
3. Add the two values on the stack.
4. Store the sum into slot 3.
5. Load adjusted from slot 3.
6. Load multiplier from slot 2.
7. Multiply the two values.
8. Return the int.

The key observation is how data moves between the two areas:

- The local variable array holds values needed across parts of the method.
- The operand stack holds intermediate values for subsequent instructions.

If an expression contains nested operations, the compiler typically loads operands onto the stack, executes operations in order, and pushes results back onto the stack. If a result must be kept across multiple instructions, the compiler may store it in a local variable slot.

## 10. Exceptions and Operand Stack State

The Code attribute may contain an exception table specifying protected bytecode regions and corresponding handlers. When a matching exception is thrown inside a protected region, the JVM transfers control to the handler.

Upon entering an exception handler, the operand stack is initialized with the exception object so the handler can store or process it. Intermediate expression values from before the exception occurred do not continue to be used as a normal stack from the prior path.

Example:

~~~java
static int divide(int left, int right) {
    try {
        return left / right;
    } catch (ArithmeticException ex) {
        return 0;
    }
}
~~~

Bytecode for integer division can use **idiv**. If the divisor is 0, an exception is thrown and control flow jumps to the handler described in the exception table. Inside the handler, the exception reference is present on the operand stack so code can store it in a local slot or call a handling method.

When reading bytecode with try/catch, do not follow instructions purely sequentially. Check the exception table and branches leading to handlers.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| A local variable is always a separate object on the heap. | Local slots store values or references; the objects that references point to may reside on the heap. |
| Java variable names appear inside bytecode instructions. | Instructions mainly use slot indices, constant pool indices, and offsets; variable names may appear in debug metadata. |
| The operand stack is the Java thread stack. | The operand stack is a logical part of each stack frame; the JVM stack holds the thread's frames. |
| Each Java operation maps to one instruction. | An expression is normally implemented using multiple load, compute, store, and branch instructions. |
| long uses only one local slot. | long and double occupy two local variable slots in the JVM model. |
| max_stack is the number of local variables. | max_stack is the maximum depth of the operand stack; max_locals is the count of local slots. |
| LocalVariableTable is mandatory. | It is optional debug metadata; bytecode still executes when variable names are absent. |
| Bytecode is always identical across compiler versions. | Bytecode may differ while remaining semantically equivalent and compliant with the JVM specification. |
| javap -c displays CPU machine code. | javap -c displays disassembled JVM bytecode, not native machine code generated by the JIT. |

## 12. Self-Check Exercises

### Exercise 1: Identifying Local Variable Slots

~~~java
static double compute(int count, long offset, double factor) {
    double result = count + offset * factor;
    return result;
}
~~~

**Question:** Which slots do the parameters start at? Why do the slots for **offset** and **factor** occupy more than one position?

**Hint:** Remember that static methods have no **this**; long and double occupy two local variable slots.

### Exercise 2: Tracing the Operand Stack

~~~java
static int calculate(int base, int factor) {
    return base + factor * 2;
}
~~~

**Question:** After each instruction **iload_0**, **iload_1**, **iconst_2**, **imul**, and **iadd**, what values are on the operand stack?

**Hint:** Write the state from bottom to top of the stack. **imul** consumes two values and pushes one result.

### Exercise 3: Reading Field Access Instructions

~~~java
class Box {
    int value;

    int read() {
        return value;
    }
}
~~~

**Question:** Why does the bytecode need to load **this** before executing **getfield**? Where does the read value go next?

**Hint:** The object reference is the operand identifying the instance field; the field value is pushed onto the operand stack.

### Exercise 4: Distinguishing Load/Store and Field Access

A method receives a **Box** object, reads **box.value**, adds 1, and writes the result back.

**Question:** Which instructions can be used to load the box reference, read the field, perform the addition, and write the field? Explain the roles of local slots and the operand stack.

**Hint:** Look into **aload**, **getfield**, **iconst_1**, **iadd**, and **putfield**.

### Exercise 5: Analyzing a Class File

Compile **StackExample.java** with **javac -g**, then run **javap -c -v -l StackExample**.

**Question:** Find **max_stack**, **max_locals**, the descriptor of **calculate**, the method's instructions, and LocalVariableTable. What changes if compiled without retaining debug metadata?

**Hint:** Cross-reference the Code attribute with the line number and local variable tables.

## 13. Checklist for Reading Bytecode

When analyzing a method, read in the following order:

1. Check the descriptor to know parameter types and the return type.
2. Identify local variable slots, remembering slot 0 of an instance method is **this**.
3. Read each instruction and update the operand stack state.
4. For loads/stores, trace values moving between local slots and the operand stack.
5. For operations, note how many operands are popped and what result type is pushed.
6. For fields, arrays, and invokes, identify the references/arguments consumed by the instruction.
7. Check branches, the exception table, and StackMapTable when control flow is not linear.
8. Use max_stack, max_locals, and debug metadata to understand the Code attribute structure.

The local variable array provides slot-based storage for parameters and local variables. The operand stack is where bytecode pops operands, performs computations, and passes results between instructions. Once you grasp these two structures, you can systematically read bytecode from a class file and explain how the JVM executes Java expressions at the instruction level.
