# Object Creation, Field Access, and Control Flow Instructions

## Learning Objectives

In JVM bytecode, familiar operations such as `new`, reading/writing fields, accessing array elements, `if`, `for`, and `switch` are represented by specific instructions. Each instruction interacts with local variables, the operand stack, or references to runtime class structures. When reading `javap -c`, you need to understand these instructions to trace how the JVM allocates objects, mutates state, and decides execution branches.

This lesson focuses on three groups of operations: creating objects and arrays, accessing fields and elements, and controlling flow via branches and jump tables. After this lesson, you will be able to:

- Explain the roles of `new`, `dup`, `invokespecial`, and array allocation instructions.
- Read `getfield`, `putfield`, `getstatic`, `putstatic`, and array element load/store instructions.
- Trace values in local variables and on the operand stack while reading bytecode.
- Identify branching instructions, loops, `switch`, and exception-handling paths.
- Use `javap -c -v` to correlate Java code with the bytecode emitted by the compiler.

## 1. Two Places Holding Data During Method Execution

Each method invocation creates a stack frame on the calling thread's JVM stack. Inside a frame, two crucial areas for reading bytecode are **local variables** and the **operand stack**.

- **Local variables** are slots holding parameters and local variables. Instructions such as `iload`, `aload`, `istore`, or `astore` move values between local variables and the operand stack.
- **The operand stack** is the working stack that bytecode instructions use to pop operands and push results. Arithmetic, field access, method invocation, and branching instructions typically consume or produce values on this stack.

For example, the Java method:

```java
static int add(int left, int right) {
    return left + right;
}
```

Can be represented by equivalent bytecode:

```text
iload_0       // push local variable 0 onto the operand stack
iload_1       // push local variable 1 onto the operand stack
iadd          // pop two ints, add, and push the result
ireturn       // return the int at the top of the stack to the caller
```

In this static method, the two parameters reside in slots 0 and 1. For instance methods, slot 0 normally holds `this`, so the first parameter usually starts at slot 1. Types `long` and `double` occupy two local variable slots in the JVM model; remaining types like `int`, reference, and `float` occupy one slot. The operand stack is described in terms of value units and the type of each value.

Simple diagram when executing `iadd`:

```mermaid
flowchart LR
    A["Local 0: left"] --> C["iload_0"]
    B["Local 1: right"] --> D["iload_1"]
    C --> S["Operand stack: left, right"]
    D --> S
    S --> E["iadd"]
    E --> R["Operand stack: result"]
    R --> F["ireturn"]
```

Bytecode instructions are checked by the verifier for types and stack height. An execution path cannot treat an `int` as if it were a reference or terminate a method with an invalid stack.

## 2. Object Creation: new, dup, and invokespecial

### 2.1. The `new` Instruction Allocates an Object

In Java code, the `new` operator typically both allocates an object and calls a constructor:

```java
User user = new User("An");
```

At the bytecode level, those two actions are separate steps. The `new` instruction references a class in the constant pool and instructs the JVM to create an uninitialized object. The uninitialized reference is pushed onto the operand stack. The constructor is invoked using `invokespecial` with the special method name `<init>`.

A common bytecode sequence:

```text
new           # User
dup
ldc           # "An"
invokespecial # User.<init>(Ljava/lang/String;)V
astore_1
```

Explanation of each instruction:

1. `new User`: allocates the object and pushes the uninitialized reference onto the stack.
2. `dup`: duplicates the reference at the top of the stack. One copy serves as the receiver for the constructor, while the other is kept for assignment to the variable.
3. `ldc`: loads the string constant from the constant pool onto the stack.
4. `invokespecial User.<init>`: invokes the constructor of `User`.
5. `astore_1`: pops the initialized reference from the stack and stores it into local variable slot 1.

`dup` appears because constructors return `void`. After `invokespecial`, there is no return value to keep the reference. The duplicate created beforehand keeps the object reference on the stack.

Conceptual stack diagram:

```mermaid
flowchart TD
    A["new User: [uninitialized ref]"] --> B["dup: [ref, ref]"]
    B --> C["ldc 'An': [ref, ref, String]"]
    C --> D["invokespecial <init>: [initialized ref]"]
    D --> E["astore_1: store ref in local 1"]
```

The verifier tracks the special state of uninitialized references. Code cannot arbitrarily use that reference as a normal object before an appropriate constructor completes. If the constructor throws an exception, the object is never exposed for use as an initialized instance.

### 2.2. Constructors and `invokespecial`

Constructors in a class file are named `<init>` and have a descriptor returning `V` (void). They are not ordinary methods invoked via `invokevirtual`. `invokespecial` is also used for certain other special calls, such as superclass constructors or private/super method calls per JVM rules.

Example:

```java
class Animal {
    Animal() {
        System.out.println("Animal constructed");
    }
}

class Dog extends Animal {
    Dog() {
        super();
        System.out.println("Dog constructed");
    }
}
```

The `Dog()` constructor calls the `Animal` constructor using a special invocation. Initializing the superclass before the subclass is a core part of Java semantics. When reading bytecode, look for `aload_0` (pushing `this` onto the stack) followed by `invokespecial Animal.<init>()V` inside the `Dog` constructor.

### 2.3. Default Field Initialization and Constructor Assignments

When an object is allocated, instance fields receive default values by type: 0 for numbers, false for boolean, null for references. Afterward, the constructor and instance initializers perform explicit assignments.

```java
class Counter {
    private int value;

    Counter(int initial) {
        value = initial;
    }
}
```

The assignment `value = initial` in the constructor is represented by loading `this`, loading `initial`, and then using `putfield`. There is no separate bytecode instruction named "initialize field"; writing a field always uses the corresponding field access instruction.

## 3. Creating and Accessing Arrays

Arrays are objects in the JVM. An array has a fixed length once created, and elements are accessed using zero-based indices.

### 3.1. Creating One-Dimensional Arrays

For primitive arrays, bytecode uses `newarray`:

```java
int[] scores = new int[3];
```

Common bytecode sequence:

```text
iconst_3
newarray int
astore_1
```

`iconst_3` pushes length 3 onto the stack. `newarray int` pops the length, allocates an `int` array, and pushes the array reference onto the stack. `astore_1` stores the reference into a local variable.

For reference arrays, `anewarray` is used:

```java
String[] names = new String[2];
```

```text
iconst_2
anewarray java/lang/String
astore_1
```

`multianewarray` is used when creating multidimensional arrays with multiple dimensions specified in a single expression, such as `new int[2][3]`. Multidimensional arrays in Java are actually arrays holding references to other arrays; rows can have different lengths if allocated separately.

### 3.2. Reading and Writing Array Elements

Bytecode uses load/store instruction groups matching the element type:

| Element Type | Read Element | Write Element |
|---|---|---|
| `int` | `iaload` | `iastore` |
| `long` | `laload` | `lastore` |
| `float` | `faload` | `fastore` |
| `double` | `daload` | `dastore` |
| reference | `aaload` | `aastore` |
| `byte` or `boolean` | `baload` | `bastore` |
| `char` | `caload` | `castore` |
| `short` | `saload` | `sastore` |

Example:

```java
int[] scores = new int[3];
scores[1] = 95;
int result = scores[1];
```

Equivalent bytecode looks like:

```text
iconst_3
newarray int
astore_1
aload_1
iconst_1
bipush 95
iastore
aload_1
iconst_1
iaload
istore_2
```

To write an element, the stack must contain the array reference, index, and value in the exact order required by the instruction. `iastore` consumes all three. To read, `iaload` consumes the reference and index and pushes the `int` value onto the stack.

### 3.3. Length Checks and Array Access Errors

The `arraylength` instruction retrieves an array's length. For example, `scores.length` is typically represented by `aload` to push the reference followed by `arraylength`.

Array access instructions perform null checks and bounds checks per JVM semantics. If the reference is `null`, the operation throws `NullPointerException`. If the index is negative or greater than or equal to the array length, the operation throws `ArrayIndexOutOfBoundsException`.

For reference arrays, `aastore` also checks whether the element type being written is compatible with the runtime component type of the array. If incompatible, the JVM throws `ArrayStoreException`.

## 4. Accessing Instance and Static Fields

A class file stores field descriptions in the `fields` table. When bytecode accesses a field, the instruction references the class name, field name, and descriptor in the constant pool. The JVM resolves that reference and checks access permissions per relevant rules.

### 4.1. Instance Fields: getfield and putfield

`getfield` reads a field from an object. `putfield` writes a value into an object's field.

Example:

```java
class Account {
    private int balance;

    void deposit(int amount) {
        balance = balance + amount;
    }

    int getBalance() {
        return balance;
    }
}
```

The body of `deposit` typically has an equivalent form:

```text
aload_0
dup
getfield      # Account.balance:I
iload_1
iadd
putfield      # Account.balance:I
return
```

Explanation:

1. `aload_0` pushes `this` onto the stack.
2. `dup` keeps a copy of `this` for the subsequent write operation.
3. `getfield` retrieves `balance` from the object and pushes the int value onto the stack.
4. `iload_1` loads the `amount` parameter.
5. `iadd` adds the two values.
6. `putfield` consumes the object reference and new value to update the field.

This is why `balance += amount` is not an atomic operation. It consists of a read, a computation, and a write. If multiple threads update the same field without proper synchronization, race conditions and lost updates can occur.

`getfield` and `putfield` require a valid object reference. If the reference is `null`, the JVM throws `NullPointerException`.

### 4.2. Static Fields: getstatic and putstatic

Static fields belong to the class rather than a specific instance. Bytecode uses `getstatic` to read and `putstatic` to write.

```java
class Metrics {
    static int total;

    static void increment() {
        total++;
    }
}
```

The body of `increment` typically looks like:

```text
getstatic     # Metrics.total:I
iconst_1
iadd
putstatic     # Metrics.total:I
return
```

The instruction does not need a `this` reference; the field reference in the constant pool identifies the class and static field. Accessing a static field is one of the actions that can trigger class initialization per Java rules, if the class has not yet been initialized.

`total++` is also not atomic. Using `static` does not automatically make a field safe for concurrent access. If multiple threads update it, consider `AtomicInteger`, `synchronized`, locks, or an appropriate synchronization mechanism.

### 4.3. Field Descriptors

The descriptor in the constant pool indicates the field's type in JVM format:

| Java Type | Descriptor |
|---|---|
| `boolean` | `Z` |
| `byte` | `B` |
| `char` | `C` |
| `short` | `S` |
| `int` | `I` |
| `long` | `J` |
| `float` | `F` |
| `double` | `D` |
| reference `java.lang.String` | `Ljava/lang/String;` |
| `int[]` | `[I` |
| `String[]` | `[Ljava/lang/String;` |

For example, `Account.balance:I` means the `balance` field of class `Account` has descriptor `I`, which is `int`. Descriptors help the JVM identify the exact field reference during linking and resolution.

## 5. Operand Stack Manipulation Instructions

When reading bytecode, some instructions only alter the order or count of values on the operand stack without accessing the heap or invoking methods.

| Instruction | General Effect |
|---|---|
| `dup` | Duplicate the value at the top of the stack |
| `dup_x1`, `dup_x2` | Duplicate the top value and insert it below one or more values according to valid operand forms |
| `dup2`, `dup2_x1`, `dup2_x2` | Variants operating on one two-slot value or two one-slot values |
| `pop` | Discard one single-slot value at the top |
| `pop2` | Discard one two-slot value or two single-slot values |
| `swap` | Swap the top two single-slot values |

These instructions have type and value-form constraints; they cannot be applied arbitrarily to any combination. They commonly appear in compiler-generated bytecode to preserve references, arrange receivers and arguments, or discard unused values.

The `new`, `dup`, `invokespecial` sequence in Section 2 illustrates why `dup` is useful. Another example is when the compiler needs to keep a reference on the stack while computing a new field value.

You do not need to memorize every `dup_x*` variant to begin reading bytecode. Track the types and order of values on the stack; consult the JVM specification when you need to determine exact valid stack forms.

## 6. Control Flow with Branch Instructions

Bytecode does not store `if`, `while`, or `for` structures like source code. The compiler translates them into comparisons, conditional jumps, and unconditional jumps. Each branch normally references a bytecode offset within the same method.

### 6.1. Conditional Branches with Integers

Common instructions:

| Instruction | Branch Condition |
|---|---|
| `ifeq` | int value on stack equals 0 |
| `ifne` | int value differs from 0 |
| `iflt` / `ifle` | Less than 0 / less than or equal to 0 |
| `ifgt` / `ifge` | Greater than 0 / greater than or equal to 0 |
| `if_icmpeq` | Two ints are equal |
| `if_icmpne` | Two ints differ |
| `if_icmplt` / `if_icmple` | First int less than / less than or equal to second int |
| `if_icmpgt` / `if_icmpge` | First int greater than / greater than or equal to second int |
| `goto` | Unconditional jump |

Example:

```java
static String grade(int score) {
    if (score >= 60) {
        return "pass";
    }
    return "fail";
}
```

Bytecode can be equivalent to (offsets below are illustrative only; actual offsets depend on the constant pool and instruction lengths):

```text
iload_0
bipush        60
if_icmplt     L_fail
ldc           # "pass"
areturn
L_fail:
ldc           # "fail"
areturn
```

Specific offsets depend on the class file and how the compiler lays out instructions. When reading `javap -c`, use the offset labels at the start of each line to identify jump targets rather than relying on illustrative numbers above.

### 6.2. Reference and Null Comparisons

For references, bytecode provides:

- `if_acmpeq` and `if_acmpne`: compare two references by identity, i.e., whether they point to the same object.
- `ifnull` and `ifnonnull`: test whether a reference is `null`.

Comparing `a == b` on two references typically uses `if_acmp*`. The `a.equals(b)` method is a method invocation, usually `invokevirtual` or an appropriate invoke form; it is not equivalent to reference identity comparison.

### 6.3. `for` and `while` Loops

Example:

```java
static int sum(int[] values) {
    int result = 0;
    for (int i = 0; i < values.length; i++) {
        result += values[i];
    }
    return result;
}
```

The compiler typically emits the following steps:

1. Initialize variable `i` in a local variable.
2. Compare `i` against `values.length`.
3. If the condition is false, jump to the return section.
4. If true, read the array element and add it to `result`.
5. Increment `i` using `iinc`.
6. Use `goto` to jump back to the condition check.

Instructions you might see:

```text
iconst_0
istore_1       // result = 0
iconst_0
istore_2       // i = 0
...            // check i < values.length
...            // read values[i] and add to result
iinc 2, 1      // i++
goto ...       // jump back to condition
...            // return result
```

`iinc index, constant` increments an int local variable at the specified slot without needing to push the value onto the operand stack. This instruction is commonly seen in counting loops.

Corresponding control-flow diagram:

```mermaid
flowchart TD
    A["Initialize result and i"] --> B{"i < values.length?"}
    B -->|"Yes"| C["Read values[i]"]
    C --> D["Add to result"]
    D --> E["iinc: i++"]
    E --> B
    B -->|"No"| F["ireturn result"]
```

Bytecode for `while` has a similar shape: checking the condition at the top or bottom depending on source structure, then using branches to repeat or exit. Compilers are not forced to preserve the exact syntactic form written by the programmer.

## 7. Switch Instructions: tableswitch and lookupswitch

For a `switch` on `int`, `char`, `short`, `byte`, or certain equivalent expressions, the compiler can emit `tableswitch` or `lookupswitch`.

- **`tableswitch`:** suited when keys fall within a relatively dense range. The class file stores a contiguous key range and corresponding jump targets; unmatched keys go to the default branch.
- **`lookupswitch`:** suited when keys are sparse. The class file stores sorted key/target pairs; unmatched keys go to default.

Dense keys example:

```java
static String monthType(int month) {
    switch (month) {
        case 1:
        case 2:
        case 3:
            return "quarter-1";
        case 4:
        case 5:
        case 6:
            return "quarter-2";
        case 7:
        case 8:
        case 9:
            return "quarter-3";
        case 10:
        case 11:
        case 12:
            return "quarter-4";
        default:
            return "invalid";
    }
}
```

With contiguous keys in the example, the compiler can typically choose `tableswitch`. The exact choice depends on the compiler and the shape of the key set. With sparse integer keys like `10`, `500`, `9000`, the compiler usually has reason to choose `lookupswitch`.

Sparse-key switch example:

```java
static String httpLabel(int status) {
    switch (status) {
        case 200: return "ok";
        case 404: return "not-found";
        case 503: return "unavailable";
        default: return "other";
    }
}
```

Do not infer performance solely from the name `tableswitch` or `lookupswitch`. The JIT can optimize execution paths; actual performance depends on key distribution, profiles, and implementation. The goal when reading bytecode is to understand control paths and jump targets.

A `switch` on `String` is normally compiled into steps that compute hashes, compare strings, and branch to the matching case; there is not necessarily a direct `tableswitch` on `String` objects. A `switch` on enums may also involve ordinal mapping steps or compiler-generated helper structures.

## 8. Control Flow with Exceptions

Exceptions alter execution flow through a different mechanism than conditional branches. The `athrow` instruction throws an exception object. The JVM searches for a matching exception handler in the current method; if none exists, the frame is unwound and the search continues in the caller.

Example:

```java
static int parseOrZero(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException e) {
        return 0;
    }
}
```

In the class file, the method's exception table describes protected bytecode ranges and handler locations:

| Field | Meaning |
|---|---|
| `start_pc` | Offset starting the protected region |
| `end_pc` | Offset ending the region, exclusive of this offset |
| `handler_pc` | Offset starting the exception handling code |
| `catch_type` | Exception type to catch; a special value can represent a handler catching all matching types |

When a handler is selected, the exception object is placed onto the handler's operand stack. Handler code typically saves it into a local variable with `astore` or uses it directly in a subsequent call.

`try`, `catch`, and `finally` are Java language constructs. Compilers generate corresponding handler regions and cleanup blocks; bytecode has no single instruction named `finally`. In newer Java versions, some `try-with-resources` constructs also need to handle primary and suppressed exceptions, making the bytecode much longer than the source code.

## 9. Combined Example and How to Read It with javap

Create the file `BytecodeWalkthrough.java`:

```java
public class BytecodeWalkthrough {
    private int value;
    private static int created;

    public BytecodeWalkthrough(int initial) {
        this.value = initial;
        created++;
    }

    public int update(int delta) {
        value += delta;
        return value;
    }

    public static int sumPositive(int[] values) {
        int sum = 0;
        for (int i = 0; i < values.length; i++) {
            if (values[i] > 0) {
                sum += values[i];
            }
        }
        return sum;
    }

    public static String label(int code) {
        switch (code) {
            case 200: return "ok";
            case 404: return "not-found";
            case 503: return "unavailable";
            default: return "other";
        }
    }

    public static void main(String[] args) {
        BytecodeWalkthrough demo = new BytecodeWalkthrough(10);
        int[] values = { 4, -2, 7 };
        System.out.println(demo.update(5));
        System.out.println(sumPositive(values));
        System.out.println(label(404));
        System.out.println(created);
    }
}
```

Compile and inspect bytecode:

```bash
javac BytecodeWalkthrough.java
javap -c -p -v BytecodeWalkthrough
```

Options:

- `-c`: prints method bytecode.
- `-p`: shows private members as well.
- `-v`: shows the constant pool, descriptors, stack/local limits, exception table, and detailed metadata.

When reading the output, locate each method and trace the following instruction groups:

| Java Code | Common Bytecode Instructions |
|---|---|
| `new BytecodeWalkthrough(10)` | `new`, `dup`, `bipush` or `iconst`, `invokespecial`, `astore` |
| `this.value = initial` | `aload`, `iload`, `putfield` |
| `created++` | `getstatic`, `iconst_1`, `iadd`, `putstatic` |
| `value += delta` | `aload`, `dup`, `getfield`, `iload`, `iadd`, `putfield` |
| `values.length` | `aload`, `arraylength` |
| `values[i]` | `aload`, `iload`, `iaload` |
| `if (values[i] > 0)` | int comparison and an `if_icmp*` instruction or equivalent branch form |
| `i++` | `iinc` |
| `switch (code)` | `lookupswitch` or `tableswitch` depending on keys and compiler |

Exact bytecode can vary across `javac` versions, compilation options, and expression optimizations. Treat the table above as a recognition map rather than a fixed output that must match every offset.

## 10. A Systematic Way to Read Bytecode

When analyzing a method in `javap -c`, follow this order:

1. **Read the descriptor and access flags.** Determine whether the method is static or instance, parameter types, and return type. If it is an instance method, remember slot 0 is normally `this`.
2. **Identify local variables.** Use `iload`, `aload`, `istore`, `astore`, and `iinc` to track parameters and local variables.
3. **Trace the operand stack.** For each instruction, note the values popped from the stack and pushed onto it. This is particularly helpful for `dup`, field instructions, and invokes.
4. **Look for heap interactions.** `new`, array instructions, `getfield`, `putfield`, `getstatic`, and `putstatic` typically mark points of object creation or data access.
5. **Look for control transfer points.** Read `if*`, `goto`, `tableswitch`, `lookupswitch`, `ireturn`, `areturn`, and `athrow` to reconstruct branches.
6. **Check the exception table.** An exceptional exit path may not appear as a `goto` in the main flow.
7. **Cross-reference offsets.** Follow jump targets printed in the output, then check stack types at control-flow merge points.

With `javap -v` output, `StackMapTable` supplies stack map frames supporting bytecode verification. At merge points where multiple branches meet, the verifier needs to know what types the local variables and operand stack hold. If paths lead to incompatible type states, the class file may be rejected during verification.

## 11. Common Errors When Reading or Executing Bytecode

| Symptom | Potentially Related Cause |
|---|---|
| `VerifyError` | Type-invalid bytecode, unbalanced stack, or verification rule violation |
| `NullPointerException` on `getfield`/`putfield` or array instruction | Reference used as receiver/array is `null` |
| `ArrayIndexOutOfBoundsException` | Array access index is outside `[0, length)` |
| `ArrayStoreException` | Writing a reference incompatible with the array's runtime component type |
| `NoSuchFieldError` | Field reference in bytecode no longer matches the class definition at runtime |
| `IllegalAccessError` | Compiled code references a member, but runtime access checks forbid access |
| `IncompatibleClassChangeError` | Member usage is no longer compatible with the class definition, e.g., static/instance mismatch |
| `ExceptionInInitializerError` | Error raised during class initialization, typically in a static initializer |

When encountering linkage errors, inspect the class file actually loaded, runtime library versions, and constant pool references. When encountering data errors, check the reference, index, and element type at the corresponding instruction. Do not assume an error in source code always maps one-to-one to a single bytecode instruction.

## 12. Practice Exercises

1. Compile `BytecodeWalkthrough.java` with `javac`.
2. Run `javap -c -p BytecodeWalkthrough` and locate the constructor. Highlight `new`, `dup`, `invokespecial`, `putfield`, and `putstatic`.
3. Locate the `update` method. Trace the operand stack across `getfield`, `iadd`, and `putfield`. Explain why `value += delta` needs to read and then write the field.
4. Locate `sumPositive`. Identify array creation/reading instructions, condition checks, jumps when an element is non-positive, and the loop's `iinc`.
5. Locate `label`. Determine whether the compiler used `tableswitch` or `lookupswitch`, then list the jump target for each key.
6. Run `javap -c -v BytecodeWalkthrough`. Read the descriptors of fields `value` and `created`; locate `StackMapTable` and the exception table if any method handles exceptions.
7. Change an `if` branch to a different condition, recompile, and compare the bytecode. Note that the compiler may change offsets or instruction ordering.

Your practice output should be a brief annotation for each method in which you record which local variable holds each Java variable, what values the stack consumes/produces, which instructions access the heap, and which branches dictate execution paths.

## Summary

`new` allocates an object; the `<init>` constructor is invoked separately via `invokespecial`. Arrays use `newarray`, `anewarray`, or `multianewarray`, while elements are accessed via the `*aload` and `*astore` groups. Instance fields use `getfield`/`putfield`; static fields use `getstatic`/`putstatic`. Constructs like `if`, loops, and `switch` are compiled into comparisons, branches, `iinc`, `tableswitch`, or `lookupswitch`. When reading bytecode, trace local variables, the operand stack, heap references, branch offsets, and the exception table to reconstruct execution flow.
