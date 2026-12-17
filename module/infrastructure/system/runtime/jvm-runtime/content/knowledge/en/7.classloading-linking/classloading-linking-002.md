# Verification and Checking Bytecode Validity and Type Safety

## Lesson Objectives

Before the JVM executes bytecode, it needs to determine whether the class file is properly formatted and whether the instructions inside comply with the virtual machine's rules. A class file may be produced by `javac`, another compiler, a bytecode generator, or an instrumentation tool. Regardless of its origin, the bytecode must still satisfy constraints on data types, the operand stack, local variables, control flow branches, and method invocations.

The **verification** phase during linking checks those constraints. It enables the JVM to reject many forms of structurally invalid bytecode or invalid type usage before the code executes. Understanding the verifier helps you read a `VerifyError`, analyze `StackMapTable`, and investigate errors caused by bytecode generation libraries or class file transformation tools.

After this lesson, you will be able to:

- Distinguish class file format checking from bytecode verification.
- Explain how the verifier checks local variables, the operand stack, and types at control flow points.
- Read the role of `StackMapTable`, `max_stack`, and `max_locals` in a class file.
- Understand why uninitialized references inside constructors are tracked separately by the verifier.
- Identify common causes of `VerifyError` and choose an appropriate investigation approach.
- Distinguish bytecode type safety from business logic correctness and system-wide security.

## 1. Where Does Verification Sit in the Class Lifecycle?

When the JVM needs to use a class, that class is loaded and linked. Linking consists of three conceptual tasks: verification, preparation, and resolution. Only after the class is prepared and initialized according to Java rules does the JVM execute the class's methods when the program calls them.

```mermaid
flowchart TD
    A["Class file is found"] --> B["Loading: create Class definition"]
    B --> C["Linking"]
    C --> D["Verification: check bytecode"]
    D --> E["Preparation: prepare static data"]
    E --> F["Resolution: resolve references"]
    F --> G["Initialization: run static initializers"]
    G --> H["Execute methods"]
```

The diagram shows the conceptual order. The JVM may defer certain linking tasks, especially resolution, until a reference needs to be used. Therefore, the moment a linking error surfaces may depend on the execution path. However, bytecode must be verified before the JVM allows the corresponding instructions to run.

Let us distinguish the first two checks:

- **Class file format checking:** checks whether the class file has a valid binary structure, such as magic number, version, constant pool, attributes, and data lengths.
- **Bytecode verification:** checks whether the instructions inside the `Code` attribute comply with the JVM's type and control-flow rules.

A structurally malformed class file may be rejected with `ClassFormatError`. A readable class file containing bytecode that violates rules may lead to `VerifyError`. The two errors occur at different checking layers.

## 2. What Does the Verifier Guarantee?

JVM bytecode is a typed instruction set. Each instruction specifies the types of values it pops from the operand stack, the types of values it pushes onto the stack, and how it uses local variables or class references. The verifier analyzes control-flow paths to verify that every instruction is used with a valid type state.

For example, `iadd` requires two `int` values on the operand stack. If bytecode pushes a reference onto the stack and then executes `iadd`, that state is invalid. Similarly, `getfield` requires a reference compatible with the class declaring the field; `ireturn` is only valid in a method whose return type is compatible with `int`.

The verifier checks these main groups of constraints:

1. **Instruction structure:** valid opcodes, valid operands, and branch offsets pointing to valid instruction boundaries.
2. **Local variables:** every slot being read must have an initialized value of an appropriate type on all paths that can reach that instruction.
3. **Operand stack:** stack height and value types must match each opcode; the stack must neither underflow nor exceed declared limits.
4. **Control flow:** merged branch paths must have compatible type states; return or exception-throwing instructions must follow method rules.
5. **Invocations and member access:** receiver, arguments, return type, and field/method references must match their descriptors.
6. **Arrays and references:** operations must use the proper reference kind, index, and element type according to bytecode rules.
7. **Constructors:** uninitialized references and an uninitialized `this` inside a constructor must be used according to special rules.
8. **Exception handlers:** the type state at handler entry must be valid and the operand stack must start with an appropriate exception object.

Verification does not test-run the program with all possible input data. It analyzes the structure and type states derivable from bytecode; hence it cannot prove that a program is free of business bugs, deadlocks, algorithmic errors, or unauthorized application-level access.

## 3. Data Types Tracked by the Verifier

The verifier does not rely solely on variable names in source code. Variable names might not even remain in the class file if the compiler omits debug metadata. Instead, the verifier tracks the type of each local variable slot and each value on the operand stack.

Common type categories in the verifier model include:

| Category | Example | Meaning During Verification |
|---|---|---|
| Integer | `int`; `boolean`, `byte`, `char`, `short` once pushed onto the operand stack | Used with the `i*` instruction family |
| Float | `float` | Used with the `f*` instruction family |
| Long | `long` | Category 2 value, occupies two local variable slots |
| Double | `double` | Category 2 value, occupies two local variable slots |
| Reference | instance, array, interface reference | Used with `aload`, `getfield`, invoke, and reference instructions |
| Null | `null` | Assignable to references; handled specially by the verifier when merging types |
| Uninitialized reference | Value from `new` before constructor completion | May only be used according to special initialization rules |
| Top / unusable | Slot without a valid value or unusable in the current state | Must not be read as a regular value |

Small primitive types like `byte`, `short`, `char`, and `boolean` are handled on the operand stack as integers. `long` and `double` are category 2; most other types are category 1. This detail is important when reading stack manipulation instructions such as `dup`, `dup2`, `pop`, and `pop2`.

For example, the method:

```java
static int calculate(int count, long total) {
    int next = count + 1;
    return next;
}
```

has local variable slots for `count`, `total`, and `next`. In a static method, `count` starts at slot 0; `long total` occupies the next two slots; `next` uses the slot following `total`. The verifier must know which slot holds an integer type, which holds a long value, and which slots can be read at each instruction.

## 4. Checking the Operand Stack and Local Variables

### 4.1. Every Opcode Has a Type Contract

Every opcode has a contract regarding the state before and after execution. For example:

| Opcode | Required State Before Instruction | Result After Instruction |
|---|---|---|
| `iload_0` | Local slot 0 contains an integer | Pushes the integer onto the operand stack |
| `istore_1` | Operand stack has an integer on top | Stores the integer into local slot 1 |
| `iadd` | Two integers on top of the stack | Replaces the two integers with one result integer |
| `aload_0` | Local slot 0 contains a valid reference | Pushes the reference onto the stack |
| `getfield` | Stack has a matching object reference | Reads the field and pushes the value per descriptor |
| `putfield` | Stack has a matching object reference and properly typed value | Writes the value into the field |
| `ireturn` | Method returns `int`, stack has result integer | Ends the frame and returns the integer to the caller |

Valid example:

```text
iload_0
iconst_1
iadd
istore_1
```

The first two instructions push two integers onto the stack, `iadd` produces a new integer, and `istore_1` stores the result. If `iconst_1` is replaced by an instruction producing a reference while keeping `iadd`, the verifier detects an incompatible operand type.

### 4.2. Local Variables Must Be Initialized on All Paths

Consider the Java code:

```java
static int choose(boolean condition) {
    int result;
    if (condition) {
        result = 10;
    } else {
        result = 20;
    }
    return result;
}
```

The compiler generates bytecode such that both branches write an integer into `result`'s local slot before the return instruction reads that slot. The verifier checks the state at the merge point and confirms the slot has integer type across all paths.

If one branch skips the assignment and still reaches `ireturn`, the bytecode can be rejected because the local slot has no valid value. While standard Java compilers catch uninitialized local variables at compile time, the verifier acts as an independent runtime safeguard, especially important for class files generated or transformed outside a Java compiler.

### 4.3. Stack and Local Variable Limits

The `Code` attribute in a class file declares:

- `max_stack`: maximum depth of the operand stack in the method.
- `max_locals`: number of local variable slots required.
- `code_length` and the bytecode array.
- Exception table and additional attributes.

Bytecode must not access local slots outside the range of `max_locals`, nor create a stack state exceeding `max_stack`. These limits are structural bounds that the verifier and JVM enforce when checking a method.

## 5. Checking Control-Flow Merge Points

A method can have multiple execution paths. The verifier must check the type state in every basic block and at points where multiple branches converge on the same offset.

For example:

```java
static Number select(boolean useInteger) {
    Number value;
    if (useInteger) {
        value = Integer.valueOf(10);
    } else {
        value = Double.valueOf(2.5);
    }
    return value;
}
```

One branch puts an `Integer` into the local variable, while the other puts a `Double`. Both are subtypes of `Number`. At the merge point, the verifier needs a compatible state type so subsequent instructions can use the local variable as a `Number`.

If two branches introduce types that cannot be merged according to verifier rules, or if one branch has a different stack height than the other, the class file may be invalid. The stack state at a merge point must have a matching height and compatible corresponding types per JVM rules.

```mermaid
flowchart TD
    A["Read condition"] --> B{"Which branch?"}
    B -->|"true"| C["Push / store Integer"]
    B -->|"false"| D["Push / store Double"]
    C --> E["Merge point: common compatible type Number"]
    D --> E
    E --> F["Use as Number and return"]
```

The verifier does not need to know the source variable was named `value`. It only needs to know the type state of the slot or stack value at the corresponding offset.

## 6. StackMapTable and Stack Map Frames

### 6.1. Role of StackMapTable

In modern class files, the `StackMapTable` attribute provides frames describing the type state at key control-flow points, typically basic blocks starting at branch targets or exception handlers. Each frame describes the types of local variables and the operand stack at the corresponding offset.

Frame information helps the verifier check bytecode efficiently and confirm that converging branches have compatible states. The verifier still checks instructions between frames; stack maps are not an assertion that the entire method is already safe.

`StackMapTable` can use compressed frame formats to avoid repeating the entire local variable state at every point. Common formats seen in `javap -v` output include:

- `same_frame`: local state is identical to the previous frame and the operand stack is empty.
- `same_locals_1_stack_item_frame`: locals match the previous frame, and the operand stack has one value.
- `append_frame`: adds some locals compared to the previous frame.
- `chop_frame`: removes some trailing locals compared to the previous frame.
- `full_frame`: fully describes both local variables and the operand stack.

These frame type names frequently appear in class file analysis output. From a practical standpoint, what matters is that a frame describes the type state at an offset; the verifier compares it against the state inferred while stepping through instructions.

### 6.2. Inspecting StackMapTable with javap

Create an example:

```java
public class BranchFrames {
    static Number choose(boolean flag) {
        if (flag) {
            return Integer.valueOf(7);
        }
        return Double.valueOf(3.5);
    }

    static int positiveOrZero(int value) {
        if (value > 0) {
            return value;
        }
        return 0;
    }
}
```

Compile and inspect the class file:

```bash
javac BranchFrames.java
javap -c -v BranchFrames
```

In the output, locate the `Code` section of each method and its `StackMapTable` attributes. Match the frame offsets with the jump targets in the bytecode. A simple method may have very few frames; methods with many branches, handlers, and complex reference types generally contain more frame information.

From Java 6 class file version 50 onward, the newer stack-map-frame-based type-checking verifier is the primary verification mechanism per specification; version 50 has historical compatibility exceptions. For older class files, the JVM may use the older type-inference verifier. When working with tool-generated bytecode, ensure frames are generated or updated appropriately for the target class file version.

### 6.3. Why Does Instrumentation Easily Cause VerifyError?

Bytecode instrumentation can insert instructions before or after a code block, shift branch offsets, add exception handlers, or alter types on the stack. If the tool fails to update offsets and stack map frames consistently, the verifier can detect a mismatch between the declared state and the inferred state.

For instance, suppose an agent inserts a logging call in the middle of code where the operand stack holds a reference and an integer. If the inserted instructions consume the wrong value or fail to restore the stack as before, subsequent instructions may receive an incorrect type. Even if the inserted code looks valid on its own, failing to recompute frames at branch targets can still cause the bytecode to be rejected.

## 7. Uninitialized References and Constructors

The verifier tracks a reference produced by `new` before its constructor completes using a special type state. This is important because a partially initialized object must not be used freely as a normal instance.

Java example:

```java
class Message {
    private final String text;

    Message(String text) {
        this.text = text;
    }
}

class MessageFactory {
    static Message create() {
        return new Message("hello");
    }
}
```

The bytecode for object creation typically contains the sequence:

```text
new           # Message
dup
ldc           # "hello"
invokespecial # Message.<init>(Ljava/lang/String;)V
astore_1
```

After `new`, the reference is considered uninitialized. `invokespecial` invokes the `<init>` constructor. Only when the constructor completes normally does the corresponding reference become an initialized reference usable as a regular object.

Inside a constructor, `this` initially also has an uninitialized state (`uninitializedThis`). The constructor must perform an appropriate constructor call to the superclass or another constructor in the same class per Java/JVM rules before using `this` as an initialized object. This prevents bytecode from accessing an object in an invalid initialization state.

If a constructor throws an exception, the uninitialized reference cannot continue to be used on that execution path as if the constructor had succeeded. The verifier enforces specific rules for uninitialized states and exception paths arising during initialization.

## 8. Checking Method Calls, Fields, and Arrays

The verifier uses descriptors in the constant pool to check operand types when invoking methods or accessing fields. For example:

```java
class Order {
    long id;

    long id() {
        return id;
    }

    static Order create(long id) {
        Order order = new Order();
        order.id = id;
        return order;
    }
}
```

For `getfield Order.id:J`, the descriptor `J` indicates the read value is a `long`. `putfield` requires a compatible receiver and a `long` value. On method invocations, the verifier checks argument count and types, the receiver, and the return type against the method descriptor.

Typical checks include:

- `invokevirtual` and `invokeinterface` require a compatible receiver reference along with properly typed arguments.
- `invokestatic` does not require a receiver instance; arguments must still match the descriptor.
- `getfield`/`putfield` require an object reference; `getstatic`/`putstatic` reference static fields.
- `iaload` requires an integer-element array reference and an integer index; `aaload` reads a reference from a reference array.
- `areturn` requires a reference compatible with the method's declared return type.

The verifier checks the static type validity of bytecode. Certain conditions such as whether a runtime reference is `null`, whether an array index is within bounds, or whether an actual object's runtime type matches an operation still require runtime checks. Thus, valid bytecode can still throw `NullPointerException`, `ArrayIndexOutOfBoundsException`, or `ClassCastException` if runtime data does not fit.

## 9. Exception Handlers Must Also Have Valid Type States

Each method can declare an exception table inside the `Code` attribute. This table describes protected bytecode ranges and their corresponding handlers. The verifier checks handler entry points to ensure the local variable state is valid and the operand stack contains an exception reference matching the handler type.

For example:

```java
static int parse(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

When an exception handler is triggered, the JVM places the exception object onto the handler's operand stack. The handler bytecode can store it using `astore` and handle it. The handler stack does not simply keep whatever operands happened to be on the stack at the throwing instruction; the JVM transitions to the handler entry state according to exception-handling rules.

When an instrumentation tool adds a handler, it must accurately compute the protected range, handler target, exception type, and stack map frame. A handler with the right offset but a wrong frame can still prevent the class from passing verification.

## 10. Verification Does Not Equal Complete Security

The phrase "type safety" may lead learners to assume the verifier proves an application is completely secure. That is not true. Verification checks that bytecode adheres to JVM structural and type rules, helping protect runtime integrity. It does not prove that:

- The program has no logic bugs or data-processing errors.
- The application is free of deadlocks, resource leaks, or excessive CPU usage.
- Users only access data they are authorized to view.
- Native libraries or JNI code will not corrupt process memory.
- Called APIs will not perform dangerous actions.
- The application runs inside a complete security sandbox.

Class loaders, the module system, OS permissions, runtime configuration, and application design all contribute to the overall security posture. Do not use "the bytecode was verified" as justification for running untrusted code with broad system privileges.

## 11. Common Errors Related to Verification

| Error | Checking Layer or Typical Cause |
|---|---|
| `ClassFormatError` | Malformed class file structure, invalid constant pool, or invalid attributes |
| `UnsupportedClassVersionError` | Runtime does not support the class file's major version |
| `VerifyError` | Bytecode violates type, stack, branch, constructor, or stack map frame rules |
| `NoSuchMethodError` | Method reference does not exist in the loaded runtime class definition |
| `NoSuchFieldError` | Field reference does not exist or is no longer compatible |
| `IllegalAccessError` | Member access is invalid under runtime access rules |
| `IncompatibleClassChangeError` | Member usage is incompatible with the runtime definition, e.g., static vs. instance |
| `ClassCastException` | Reference cast fails at runtime even though bytecode passed verification |

`VerifyError` is typically tied to invalid bytecode. Linkage errors such as `NoSuchMethodError` or `NoSuchFieldError` can appear when a class file was compiled against a different library version than the one loaded at runtime. Do not lump all the errors above into a single "bad bytecode" bucket; identify the exact phase and reference involved.

## 12. VerifyError Investigation Workflow

When an application reports `java.lang.VerifyError`, preserve the full stack trace and follow this sequence:

1. **Identify the rejected class.** Read the class name, loader, and method/bytecode offset in the message if available.
2. **Identify the class file source.** Check which JAR, build directory, class loader, or bytecode generation/instrumentation tool provided the class.
3. **Inspect the actual class file.** Run `javap -c -v` on the exact loaded class file, not just the source code.
4. **Inspect the `Code` attribute.** Check `max_stack`, `max_locals`, bytecode offsets, exception table, and method descriptor.
5. **Read `StackMapTable`.** Compare frames at branch targets and handlers against types inferred from incoming instructions.
6. **Check constructors and invokes.** Look for uninitialized references, `invokespecial <init>`, receivers, and argument types.
7. **Check class file version and toolchain.** Confirm the target JDK, compiler, bytecode library, agent, or instrumentation framework are compatible.
8. **Create a minimal reproducible class file.** If caused by code generation, reduce the method to a small example to pinpoint the instruction or frame rejected by the verifier.

Useful commands:

```bash
# Check the JDK version in use
java -version
javac -version

# View detailed bytecode and metadata of a class
javap -c -v -p -classpath app.jar com.example.Target

# Request the JVM to verify classes during execution
java -Xverify:all -cp app.jar com.example.Main
```

`javap` must point to the exact classpath or JAR containing the class file under inspection. If multiple versions with the same name exist, verify which version the class loader actually loaded; inspecting a different file on disk will not explain the error in the running instance.

Do not disable verification to bypass errors in production. If a tool generates bad bytecode, fix the generation or transformation step, update stack map frames, and re-test the class file against the exact target runtime version.

## 13. Lab Exercise: Observing Bytecode and the Verifier

Create `VerifyDemo.java`:

```java
public class VerifyDemo {
    static Number choose(boolean flag) {
        Number result;
        if (flag) {
            result = Integer.valueOf(7);
        } else {
            result = Double.valueOf(3.5);
        }
        return result;
    }

    static int sumPositive(int[] values) {
        int sum = 0;
        for (int value : values) {
            if (value > 0) {
                sum += value;
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        System.out.println(choose(true));
        System.out.println(sumPositive(new int[] { 2, -1, 4 }));
    }
}
```

Steps:

1. Compile with `javac VerifyDemo.java`.
2. Run `javap -c -v VerifyDemo` and locate `Code`, `StackMapTable`, `max_stack`, and `max_locals` for the methods.
3. Read the branches in `choose`. Identify the reference type produced in each branch and the compatible type at the return point.
4. Read the loop in `sumPositive`. Identify the local variables holding the array, current element, and sum; locate the conditional branches.
5. Run with `java -Xverify:all VerifyDemo` and observe the program running normally.
6. If an instrumentation library or bytecode generator is available in a test environment, toggle instrumentation on this class and compare the class file before and after using `javap -v`. Do not modify production class files to create test errors.

Record one frame and explain: which offset is described, which local variable holds which type, what values are on the operand stack, and why the incoming control-flow paths to that offset are compatible.

## Takeaways

Verification is part of linking, checking whether bytecode obeys JVM type and control-flow rules. The verifier tracks local variables, the operand stack, descriptors, branches, exception handlers, and uninitialized references. `StackMapTable` describes type states at key points to support verification of modern class files. `VerifyError` typically requires inspecting the exact runtime class file, bytecode offsets, and stack map frames. Bytecode that passes verification can still contain business bugs or runtime errors; type safety is not a comprehensive security guarantee.
