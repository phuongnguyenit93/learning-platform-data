# The Code Attribute, Exception Table, and Debugging Information

In a `.class` file, the bytecode for each method is stored in the **Code attribute**. This attribute contains the sequence of instructions executed by the JVM, frame limits for the operand stack and local variables, the exception table, and sub-attributes such as source line number mappings. When a program throws an exception, the JVM uses the exception table to find a matching handler. When a debugger pauses at a bytecode offset, line number and local variable information help the tool correlate runtime state with source code.

These three groups of data serve different goals: bytecode and frame limits support execution; the exception table handles control transfer when exceptions occur; debug metadata supports observability and debugging. Understanding their structure helps in reading `javap -v`, analyzing stack traces, understanding why a debugger cannot display variable names, and distinguishing between `Code`, `Exceptions`, and `StackMapTable`.

## 1. Attributes in the Class File Structure

A class file is organized into sections such as the magic number, version, constant pool, access flags, class info, interfaces, fields, methods, and attributes. Many extensible details of a class file are represented as attributes.

Each attribute has a common structure:

```text
attribute_info {
    u2 attribute_name_index;
    u4 attribute_length;
    u1 info[attribute_length];
}
```

- `attribute_name_index` points to a `CONSTANT_Utf8_info` entry in the constant pool containing the attribute's name, such as `Code` or `LineNumberTable`.
- `attribute_length` is the length of the `info` payload in bytes, excluding the 6-byte header made up of the two fields above.
- `info` has a format specific to each attribute type.

Attributes can appear in different locations. For example, `Code` resides in `method_info`; `LineNumberTable` and `LocalVariableTable` reside inside `Code`; `SourceFile` resides at the class level. Location is part of the meaning: you cannot arbitrarily move an attribute from the method level to the class level.

Some attributes are essential for describing executable code or supporting bytecode verification; others merely assist tooling. The JVM may ignore unrecognized attributes according to JVMS rules, though that does not mean you can arbitrarily omit data required by valid bytecode. For instance, `LineNumberTable` can be absent and a method will still run, whereas the `Code` attribute of a normal Java method is where the method's instructions themselves reside.

## 2. Where Is the Code Attribute Located and What Does It Contain?

Every method containing Java code to execute normally has a `Code` attribute. An `abstract` or `native` method has no method body bytecode and therefore no `Code` attribute. For methods with code, this attribute holds the bytecode and the data needed to construct a frame upon method invocation.

General structure according to the JVMS:

```text
Code_attribute {
    u2 attribute_name_index;
    u4 attribute_length;
    u2 max_stack;
    u2 max_locals;
    u4 code_length;
    u1 code[code_length];
    u2 exception_table_length;
    exception_table_item exception_table[exception_table_length];
    u2 attributes_count;
    attribute_info attributes[attributes_count];
}

exception_table_item {
    u2 start_pc;
    u2 end_pc;
    u2 handler_pc;
    u2 catch_type;
}
```

`attribute_name_index` must point to the name `Code`. `attribute_length` covers everything after the `Code` attribute header, including frame limits, bytecode, the exception table, and sub-attributes.

| Field | Meaning |
|---|---|
| `max_stack` | Maximum depth of the operand stack in the method's frame, measured in slots. |
| `max_locals` | Number of slots in the frame's local variable array. |
| `code_length` | Number of bytes in the bytecode array. |
| `code[]` | Opcodes and operands of the method. |
| `exception_table[]` | Protected bytecode regions and corresponding handler locations. |
| `attributes[]` | Metadata attached to the code, such as line numbers, local variables, and stack maps. |

For the `Code` attribute, `code_length` must be greater than 0 and less than 65,536 bytes. Offsets in the exception table and sub-attributes are measured from the start of the `code[]` array, not from the start of the `.class` file.

## 3. How Do `max_stack` and `max_locals` Relate to a Frame?

When a method is invoked, the JVM creates a frame for that invocation. A frame has a local variable area, an operand stack, and data for dynamic linking. `max_stack` and `max_locals` describe the maximum capacity required for the first two structures.

### 3.1 Operand Stack and `max_stack`

Bytecode instructions typically pop operands from the operand stack, perform an operation, and push the result back onto the stack. For example, `iadd` pops two `int` values from the top of the stack and pushes their sum. `max_stack` specifies the maximum depth needed for the method's instructions to execute validly.

The `long` and `double` types occupy two slots in the operand stack model; all other types occupy one slot. Thus, `max_stack` is not simply the number of highest-level Java values coexisting at once, but the number of slots according to JVM rules.

### 3.2 Local Variable Array and `max_locals`

Local variables and method parameters are stored in the frame's local variable array. Each variable has a slot index. `long` and `double` occupy two consecutive slots; other types occupy one slot.

For instance methods, slot 0 normally holds `this`. Subsequent parameters occupy slots according to the method descriptor. For `static` methods, there is no `this` slot, so the first parameter starts at slot 0.

Example:

```java
public class PriceCalculator {
    public int total(int quantity, long unitPrice) {
        int discount = 2;
        return quantity * (int) unitPrice - discount;
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
```

In `total`, the conceptual slots are:

| Slot | Content |
|---:|---|
| 0 | `this` |
| 1 | `quantity` (`int`) |
| 2 and 3 | `unitPrice` (`long`) |
| 4 | `discount` (`int`) |

Therefore, the method needs at least 5 local variable slots. In `add`, the two parameters `left` and `right` use slots 0 and 1, requiring at least 2 slots. The compiler can reuse slots for variables with non-overlapping lifetimes; the slot count does not necessarily equal the total number of variables written in the source code.

## 4. Exception Table: How Does the JVM Find a Handler?

The exception table resides inside the `Code` attribute. Each entry describes a protected instruction range, the start offset of the handler, and the exception type the handler catches.

| Field | Meaning |
|---|---|
| `start_pc` | Bytecode offset starting the protected region, inclusive. |
| `end_pc` | Bytecode offset ending the protected region, exclusive. |
| `handler_pc` | Offset of the first instruction in the exception handler. |
| `catch_type` | Index into `CONSTANT_Class_info` representing the exception type to catch; value 0 indicates a handler catching all exception types. |

When an instruction in the range `[start_pc, end_pc)` throws an exception, the JVM searches for a matching entry in exception table order. A handler with a specific `catch_type` matches only if the exception is type-compatible with the specified class. An entry with `catch_type = 0` is a catch-all handler, often used by compilers in certain implementations of `finally` or cleanup logic.

If a matching handler is found, the JVM transfers control to `handler_pc`. The operand stack upon entering the handler contains the thrown exception object; handler bytecode typically stores it into a local variable using `astore`. If no matching handler exists in the current method, the exception propagates up to the caller per JVM exception-handling rules.

### 4.1 `try/catch` Example

Source code:

```java
public class Divider {
    public static int divide(int left, int right) {
        try {
            return left / right;
        } catch (ArithmeticException ex) {
            return -1;
        }
    }
}
```

Integer division by zero can throw `ArithmeticException`. The compiler emits bytecode for the division and a handler to return `-1`. When viewed with `javap`, the structure can be illustrated as follows (actual offsets and labels depend on the compiler):

```text
public static int divide(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: idiv
     3: ireturn
     4: astore_2
     5: iconst_m1
     6: ireturn
  Exception table:
     from    to  target type
         0     3       4   Class java/lang/ArithmeticException
```

This entry protects instructions from offset 0 up to, but not including, offset 3. If `idiv` throws `ArithmeticException`, the JVM jumps to offset 4; the handler stores the exception into slot 2 and returns the constant `-1`.

The snippet above only illustrates the meaning of the table, not a guarantee that every `javac` version produces those exact offsets. Compilers may rearrange instructions, add labels, or emit different bytecode while preserving identical behavior.

### 4.2 `finally` and Catch-All Handlers

A `finally` block must execute on normal exit paths and exceptional exit paths, per language rules. The compiler translates this requirement into bytecode and exception table entries. A common implementation strategy creates a catch-all handler (`catch_type = 0`) to run cleanup and rethrow the original exception; cleanup code may also be placed along normal exit paths.

Example:

```java
static void process() {
    try {
        doWork();
    } finally {
        releaseTemporaryState();
    }
}
```

Do not assume `finally` always maps to exactly one catch-all entry or a single bytecode block. Actual structure depends on the compiler and version. Inspect the bytecode and exception table if you need to determine the exact control flow.

### 4.3 `try-with-resources` and Suppressed Exceptions

`try-with-resources` is translated by the compiler into `close()` calls and logic preserving the primary exception. If the body throws an exception and `close()` also throws an exception, the closing error is normally added to the primary error's suppressed exceptions list via `Throwable.addSuppressed()`.

Consequently, `try-with-resources` bytecode can be much longer than the source code and contain multiple handlers/cleanup branches. When reading the exception table, inspect the surrounding bytecode around handlers to understand how resource closing and error handling are implemented.

## 5. Distinguishing the Exception Table from the `Exceptions` Attribute

These two concepts have similar names but different functions:

| Component | Location | Function |
|---|---|---|
| Exception table | Inside the `Code` attribute | Defines instruction ranges and handlers for JVM runtime exception handling. |
| `Exceptions` attribute | Method level | Records the list of exceptions declared in a method's `throws` clause (usually checked exceptions; unchecked exceptions can also be declared). |

Example:

```java
import java.io.IOException;

public class ConfigReader {
    public static String read() throws IOException {
        throw new IOException("configuration unavailable");
    }
}
```

`throws IOException` may be recorded in the `Exceptions` attribute. It does not create a handler and does not catch exceptions itself. If the method body has no `try/catch`, the exception propagates to the caller. Conversely, a method can have an exception table catching `RuntimeException` or other exceptions without declaring them in `throws`.

The JVM does not use the `Exceptions` attribute to decide whether to catch an exception at runtime the way the exception table does. This list primarily stores method declaration information for compilers, reflection, and tools.

## 6. Sub-Attributes for Debugging and Verification

The `Code` attribute can contain multiple sub-attributes. They describe source line locations, variable names, generic signatures, stack maps, and instruction-attached metadata.

| Sub-Attribute | Content | Purpose |
|---|---|---|
| `LineNumberTable` | Maps bytecode offsets to source line numbers. | Debuggers display the current line and stack traces map to source code. |
| `LocalVariableTable` | Variable name, descriptor, slot, and active bytecode offset range. | Debuggers display local variable names and values when metadata is available. |
| `LocalVariableTypeTable` | Generic signatures of local variables. | Debugging tools can display richer generic types than erased descriptors. |
| `StackMapTable` | Stack map frames at specific offsets. | Assists the bytecode verifier in checking types and frame state. |
| Runtime visible/invisible type annotations | Annotations attached to type locations in code. | Tools and runtime process annotations per visibility policy. |

Not all of these are debug metadata. `LineNumberTable` and `LocalVariableTable` primarily support debugging; `StackMapTable` pertains to bytecode verification and class file validity.

### 6.1 `LineNumberTable`

`LineNumberTable` contains pairs of `start_pc` and `line_number`. `start_pc` is the bytecode offset starting the region that tools can correlate with the corresponding line number.

Example:

```text
LineNumberTable:
  line 5: 0
  line 6: 4
  line 7: 9
```

When the JVM is at offset 6, the debugger can map it to line 6 based on the nearest preceding matching entry. Not every opcode has a distinct line; one source line may generate many bytecode instructions, and the compiler may map multiple offsets to the same line.

If a class file lacks `LineNumberTable`, the method can still run, but debuggers usually show only the method name and bytecode offset or an unknown line position. Stack traces may also display `Unknown Source` when required source info is missing.

### 6.2 `LocalVariableTable`

Each entry of `LocalVariableTable` contains the following main fields:

```text
local_variable_table_entry {
    u2 start_pc;
    u2 length;
    u2 name_index;
    u2 descriptor_index;
    u2 index;
}
```

- `start_pc` and `length` define the bytecode range over which the variable is in scope.
- `name_index` points to the variable name in the constant pool.
- `descriptor_index` points to the descriptor describing the JVM type.
- `index` is the slot in the local variable array.

Example display from `javap`:

```text
LocalVariableTable:
  Start  Length  Slot  Name       Signature
      0      12     0  quantity   I
      0      12     1  unitPrice  J
      4       8     3  discount   I
```

Descriptor `I` represents `int`, and `J` represents `long`. This table helps debuggers find the variable name for a slot at a given bytecode offset. If the compiler reuses slots, two different variables can share the same slot over different intervals.

`LocalVariableTable` is optional metadata. If omitted, the JVM executes bytecode normally; debuggers may display names like `local1` or slot indices, or omit variables depending on the tool.

### 6.3 `LocalVariableTypeTable`

JVM descriptors normally reflect types after type erasure. For example, `List<String>` has descriptor `Ljava/util/List;`, which does not directly store the generic argument `String` in the descriptor.

`LocalVariableTypeTable` can provide the generic signature for local variables:

```text
LocalVariableTypeTable:
  Start  Length  Slot  Name    Signature
      0      20     1  names   Ljava/util/List<Ljava/lang/String;>;
```

This enables debuggers or analysis tools to display richer generic types. This attribute is also optional metadata and does not alter how the JVM executes instructions.

### 6.4 `StackMapTable`

`StackMapTable` stores stack map frames describing the type state of the operand stack and local variables at specific bytecode offsets. The bytecode verifier uses this information to check type consistency across branches, loops, or handlers.

For instance, after an `if` branch, the verifier needs to know what type slot 1 holds and what structure the operand stack has at the merge point of control paths. Stack map frames supply the information needed for verification without needing to re-analyze every execution path in an unbounded manner.

`StackMapTable` is not a source line number table and does not directly serve variable-name display in debuggers. A class file can fail with `VerifyError` if stack maps or bytecode violate verification rules.

## 7. Class-Level and Method-Level Metadata Relevant to Debuggers

Not all debugger-supporting information resides inside the `Code` attribute.

| Attribute | Typical Location | Purpose |
|---|---|---|
| `SourceFile` | Class level | Stores the source filename associated with the class, commonly used in stack traces. |
| `SourceDebugExtension` | Class level | Can store extended source mapping info, such as SMAP for languages compiled to JVM bytecode. |
| `MethodParameters` | Method level | Stores method parameter names and flags when the compiler is instructed to emit corresponding metadata. |
| `LineNumberTable` | Inside `Code` | Maps offsets to source lines. |
| `LocalVariableTable` | Inside `Code` | Maps slots and offset ranges to local variable names/descriptors. |

`MethodParameters` is not synonymous with `LocalVariableTable`. If reflection needs to read parameter names, `javac -parameters` instructs the compiler to emit the appropriate parameter name metadata. `-g:vars`, by contrast, controls local variable information for debugging. These two needs are distinct.

## 8. Generating and Preserving Debug Information During Compilation

With `javac`, commonly used debug options are:

```bash
# Generate full debug info
javac -g -d out src/com/example/Divider.java

# Select specific debug info types
javac -g:source,lines,vars -d out src/com/example/Divider.java

# Generate no debug info
javac -g:none -d out src/com/example/Divider.java

# Emit parameter name metadata so reflection can read it
javac -parameters -d out src/com/example/Divider.java
```

Normally, `javac` emits source and line number info by default; `-g` requests full debug information including local variables; `-g:none` disables debug information; `-g:source,lines,vars` selects specific groups. IDE or build tool configurations can override these options, so inspect the generated `.class` files rather than relying solely on settings shown in the IDE.

In production builds, keeping or stripping local variable metadata is a trade-off involving debuggability, artifact size, and information exposed when inspecting class files. Stripping debug metadata does not make bytecode secure against reverse engineering; it only removes hints such as variable names and line positions.

## 9. Reading the Code Attribute with `javap`

`javap` is a JDK tool for reading class file details. Useful options include:

| Option | Output |
|---|---|
| `-c` | Displays method bytecode. |
| `-v` or `-verbose` | Displays class file details, constant pool, and attributes. |
| `-l` | Displays line number and local variable tables if present. |
| `-p` or `-private` | Displays private members as well. |
| `-s` | Displays internal type signatures of fields and methods. |

Example:

```bash
javac -g -d out src/com/example/Divider.java
javap -classpath out -p -c -l -v com.example.Divider
```

The output lets you examine sequentially:

1. The constant pool and attribute names.
2. Method descriptors and access flags.
3. `Code`, `stack`, `locals`, and bytecode instructions.
4. `Exception table` with protected ranges, handlers, and exception types.
5. `LineNumberTable`, `LocalVariableTable`, and `StackMapTable` if present.

When reading the output, distinguish bytecode offsets from source line numbers. Offsets are byte positions within the code array; line numbers come from `LineNumberTable`. Also distinguish slot indices from variable names; variable names come from `LocalVariableTable` and should not be inferred from `max_locals` alone.

## 10. Investigation Workflow When a Debugger Lacks Lines or Variables

When an IDE fails to display accurate lines or local variables, check in order:

1. **Verify the actual class file:** see which JAR or directory the class is loaded from, avoiding analysis of stale builds.
2. **Check `LineNumberTable`:** run `javap -v -l`; if missing, the build may have stripped source/line metadata.
3. **Check `LocalVariableTable`:** if missing, the compiler may not have emitted variable info or may have optimized/reused slots.
4. **Check source mapping:** verify that the source filename, source root, and source code version match the running artifact.
5. **Check stack frames:** the JIT may inline or optimize code, causing variable states observed in a debugger to differ from source-code intuition. Recordings or appropriate debug modes may be needed.
6. **Check bytecode and exception table:** if stopping in an unexpected handler or line, inspect actual offsets, branches, and protected regions.

When a stack trace shows `Unknown Source`, `SourceFile` or required line info may be missing. When it shows a filename without line numbers, check `LineNumberTable`. When a debugger lacks local variable names, check `LocalVariableTable` and compiler configuration.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `max_stack` is the number of local variables. | It is the maximum depth of the operand stack measured in slots. |
| `max_locals` is the number of variables declared in source. | It is the number of slots needed for the local variable array; slots can be reused and `long`/`double` take two slots. |
| The exception table is the `throws` list. | The exception table describes runtime handlers; the `Exceptions` attribute stores exceptions declared in `throws` (usually checked exceptions). |
| All exceptions must be declared in the `Exceptions` attribute. | Runtime exceptions can be thrown and handled without declaration; bytecode handlers are described separately. |
| `LineNumberTable` dictates how bytecode runs. | It supports mapping offsets to source lines; missing this table does not prevent method execution. |
| `LocalVariableTable` is where the JVM stores variable values. | Variable values reside in the frame; this table only maps names/descriptors to slots and offset ranges. |
| `StackMapTable` is debug metadata. | It assists the verifier in checking frame type states at bytecode points. |
| Stripping debug info makes a class impossible to decompile. | Bytecode and class structures remain intact; only certain hints aiding readability/debugging are removed. |

## 12. Key Takeaways

- The `Code` attribute resides inside a method and contains bytecode, `max_stack`, `max_locals`, the exception table, and sub-attributes.
- `max_stack` measures operand stack depth in slots; `max_locals` measures local variable array slots.
- The exception table uses `[start_pc, end_pc)` to define protected ranges; `handler_pc` is the handler entry point, and `catch_type = 0` is a catch-all.
- The exception table differs from the `Exceptions` attribute: one controls runtime exception handling, while the other records exceptions declared in `throws` (usually checked exceptions).
- `LineNumberTable` maps bytecode offsets to source lines; `LocalVariableTable` maps slots and scopes to variable names/descriptors.
- `LocalVariableTypeTable` can store generic signatures; `StackMapTable` supports bytecode verification and is not a source line table.
- `SourceFile`, `SourceDebugExtension`, and `MethodParameters` are other attributes that can support tools and debuggers.
- Use `javap -v -c -l -p` to inspect bytecode, exception tables, and metadata; verify the exact running artifact before investigating debugger issues.
