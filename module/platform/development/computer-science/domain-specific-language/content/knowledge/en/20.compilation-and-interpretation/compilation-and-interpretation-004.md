# Intermediate Representation

## 1. Intermediate Representation in Compilation and Interpretation

A Domain-Specific Language (DSL) is typically written to describe rules, configurations, queries, or workflows in a specific domain. To execute that content, DSL tooling must transform the source text into a representation that a machine can analyze, validate, optimize, and execute.

An **Intermediate Representation (IR)** is a program representation situated between the source language and the execution form or target code. An IR preserves the structure and meaning needed for subsequent processing steps while potentially discarding details that exist solely for surface syntax.

For example, a user writes:

~~~text
pipeline "paid-orders" {
    source "orders.csv"
    filter status == "PAID" and amount > 100
    output "paid-orders.csv"
}
~~~

The parser can build an AST containing the pipeline declaration, data source, filter expression, and output. A lowering step can translate the AST into an IR that explicitly describes the read, filter, and write operations:

~~~text
%source = read_csv("orders.csv")
%condition1 = field(%source, "status") == "PAID"
%condition2 = field(%source, "amount") > 100
%selected = filter %source where (%condition1 AND %condition2)
write_csv(%selected, "paid-orders.csv")
~~~

This is an illustrative IR, not the standard syntax of a specific tool. It makes operations and intermediate values explicit so the compiler can check types, optimize, or lower to another backend.

An IR does not have to be machine code or bytecode. It can be a tree, graph, instruction list, three-address form, SSA, bytecode for a virtual machine, or a custom typed data structure. The level of abstraction is chosen based on the DSL's goals and the backends to be supported.

## 2. Why Does a Compiler Need Intermediate Representation?

If a compiler directly converts every DSL construct into target code, the parser, semantic checker, optimizer, and backend can become tightly coupled. Adding a new syntax or a new backend might require modifying many parts of the system.

An IR creates a boundary between how users write programs and how the system executes them.

Primary purposes:

1. **Decoupling the source language from backends.** Multiple DSL syntaxes can lower into the same IR and then share analysis and optimization steps.
2. **Separating syntax from execution semantics.** The AST keeps structure close to source; the IR can explicitly represent operations and control flow.
3. **Normalizing programs.** Different syntactic forms with identical meaning can be lowered to a single unified structure.
4. **Optimization.** The compiler can analyze and transform the IR without dealing directly with every surface detail of the DSL.
5. **Supporting multiple platforms.** A single IR can be translated into Java, SQL, bytecode, machine code, or a workflow engine.
6. **Inspection and debugging.** An IR can be printed, persisted, or inspected independently of the parser.
7. **Reusing compiler infrastructure.** Capabilities like data-flow analysis, type checking, or code generation can be shared over the IR.

A good IR reduces coupling between components. However, adding an IR also introduces design, translation, and maintenance costs. A very small DSL with a single simple backend can sometimes work fine directly from the AST. An IR shows clearer value when the language has many operation types, needs optimization, or must support multiple execution targets.

## 3. Position of IR in the Compiler Pipeline

A compilation pipeline typically has the following structure:

~~~text
DSL source
    |
    v
Lexer / Parser
    |
    v
AST
    |
    v
Name resolution and type checking
    |
    v
Lowering to IR
    |
    v
IR validation and optimization
    |
    v
Backend lowering
    |
    v
Target code / bytecode / execution plan
    |
    v
Runtime or target platform
~~~

This is a conceptual model. A compiler can have multiple IRs at different levels and multiple lowering steps. Some systems perform part of semantic checking while constructing the IR; others use an IR right from the start without building a separate AST.

### 3.1. AST and IR

An AST (Abstract Syntax Tree) typically reflects the meaningful structure of the source language. An IR is typically organized for analysis, optimization, or execution.

DSL example:

~~~text
let total = price * quantity
output total
~~~

Simplified AST:

~~~text
Program
├── VariableDeclaration("total")
│   └── Multiply
│       ├── Name("price")
│       └── Name("quantity")
└── OutputStatement
    └── Name("total")
~~~

An instruction-based IR:

~~~text
%0 = load price
%1 = load quantity
%2 = multiply %0, %1
store total, %2
%3 = load total
output %3
~~~

The AST preserves declarations and expression structure from the source language. The IR breaks reading, multiplying, storing, and outputting into individual operations.

| Criterion | AST | IR |
|---|---|---|
| Focus | Meaningful syntactic structure | Operations and relationships needed by compiler/runtime |
| Relation to DSL | Usually close to source structure | Can be more independent of source syntax |
| Language details | Can retain distinct declaration and expression kinds | Can normalize many constructs to a small instruction set |
| Optimization | Possible | Usually more convenient for many optimizations |
| Backend | Can generate code directly | Can be shared across multiple backends |
| Source info | Usually attached to source locations | Needs to keep or propagate source mappings for diagnostics |

The boundary is not absolute. A normalized AST can serve as an IR; a tree-based IR can resemble an AST. What matters is the purpose and invariants of the representation, not its label.

### 3.2. Semantic Analysis Before Creating IR

Before lowering, the compiler usually needs to resolve names, check types, and validate domain rules.

For example:

~~~text
filter amount > "large"
~~~

The parser can build a valid AST because the expression structure is syntactically correct. Yet if `amount` is numeric and `"large"` is a string, the comparison may be invalid by type. The compiler should catch the error before producing executable IR, or clearly mark errors if the IR is built for further analysis.

### 3.3. Multiple Tiers of IR

A compiler can have:

- High-level IR (HIR): keeps operations close to DSL concepts.
- Mid-level IR (MIR): normalizes structures and makes control flow and values more explicit.
- Low-level IR (LIR): close to virtual machine instructions or target architecture.

Naming and tier counts are not rigid standards. The goal is for each tier to have a clear abstraction level and contract.

## 4. Common Forms of IR Representation

IRs take many shapes. No single form fits every compiler.

### 4.1. Tree-Based IR

A tree-based IR preserves containment relationships among expressions and operations:

~~~text
Filter
├── Input
│   └── ReadCSV("orders.csv")
└── Condition
    └── GreaterThan
        ├── Field("amount")
        └── Constant(100)
~~~

Tree form is close to an AST, easy for representing nested expressions, and convenient for recursive visitors. However, values reused multiple times or complex control-flow branches can be awkward to represent solely through parent-child relationships.

### 4.2. Instruction-List IR

A linear instruction list represents each operation as an instruction:

~~~text
%1 = load_field "amount"
%2 = const 100
%3 = greater_than %1, %2
%4 = filter %input, %3
~~~

Each instruction has an opcode, operands, and optionally a result. This form is convenient for interpreters, instruction validation, and local optimizations.

### 4.3. Three-Address Code

Three-address code (TAC) is an IR form in which each instruction typically has at most one primary operator and a small number of operands, usually three addresses consisting of a destination and two sources.

For example:

~~~text
t1 = price * quantity
t2 = discount * quantity
t3 = t1 - t2
~~~

TAC turns complex expressions into a sequence of simple steps. Names `t1`, `t2`, `t3` are temporary values. This form makes data-flow analysis and optimization easier than deeply nested expressions.

The name "three-address" does not mean every instruction in every IR has exactly three fields. Jumps, function calls, or memory accesses may have their own structures.

### 4.4. Control-Flow Graph

A control-flow graph (CFG) represents control flow using basic blocks and transition edges. Each basic block is a sequence of instructions with a single entry point and a single exit point per IR rules; control enters a block only at the start and leaves through a terminator at the end.

DSL example:

~~~text
if amount > 100 {
    apply_discount()
} else {
    use_standard_price()
}
~~~

Simplified CFG:

~~~text
          [entry]
              |
       [check amount > 100]
          /         \
       true         false
        /             \
[apply_discount] [standard_price]
        \             /
          [merge]
              |
           [exit]
~~~

CFGs are useful for branch optimization, reachability analysis, liveness, dominance, and control-flow transformations.

### 4.5. SSA Form

Static Single Assignment (SSA) is an IR form where each variable or virtual value is assigned exactly once. When a value can arrive from multiple branches, SSA uses a phi node to merge values at the join point.

For example:

~~~text
if condition:
    x = 10
else:
    x = 20
use(x)
~~~

Simplified SSA representation:

~~~text
entry:
    branch condition, then, else

then:
    x1 = 10
    jump merge

else:
    x2 = 20
    jump merge

merge:
    x3 = phi(x1, x2)
    use(x3)
~~~

The phi node selects the value corresponding to the incoming edge entering `merge`. SSA makes definition-use relationships explicit, supporting constant propagation, dead code elimination, and many other analyses.

### 4.6. Bytecode

Bytecode is instruction code in binary or a compact encoded form for a virtual machine. It is usually closer to the runtime's instruction set than HIR or TAC.

Illustrative stack bytecode example:

~~~text
LOAD price
LOAD quantity
MUL
STORE total
~~~

Bytecode can be interpreted directly or compiled further to machine code by a JIT compiler. Not every IR is bytecode; bytecode is a common representation choice when a DSL has a custom runtime or VM.

## 5. High-Level IR and Low-Level IR

An IR can keep domain concepts at a high level or lower them into operations closer to the machine.

### 5.1. High-Level IR

HIR can contain instructions such as:

~~~text
%orders = read_table("orders")
%paid = filter_rows %orders where status == "PAID"
%totals = group_and_sum %paid by customer_id, amount
write_table %totals to "summary"
~~~

Instructions like `filter_rows` or `group_and_sum` are close to DSL concepts. HIR maps easily back to domain rules and is convenient for policy checking and data-structure optimizations.

### 5.2. Low-Level IR

LIR breaks operations down into primitive steps:

~~~text
%row = iterator_next %source
%status = load_field %row, 0
%c1 = compare_equal %status, "PAID"
branch_if %c1, block_keep, block_next
~~~

LIR depends less on syntax or high-level concepts, though it typically requires more instructions and is harder for domain users to read.

### 5.3. Reasons for Keeping Multiple Tiers

HIR is convenient for domain optimizations, such as pushing filters down to a database or fusing two projections. LIR is convenient for register allocation, bytecode generation, or machine code emission. Keeping both lets each step operate at the right level.

Do not create too many tiers just to subdivide names. Each IR should have a clear purpose, verifiable transformations, and benefits large enough to justify maintenance overhead.

## 6. Data Structures of an IR

An instruction-based IR typically needs the following components:

| Component | Purpose |
|---|---|
| Module or Program | Unit containing functions, blocks, or declarations |
| Function | Group of instructions with inputs and a result |
| Basic block | Sequence of instructions with sequential control flow |
| Instruction | A concrete operation |
| Operand | Value, constant, symbol, or reference |
| Result | Value produced by an instruction |
| Type | Type of a value or instruction |
| Terminator | Block-ending instruction such as return, branch, or jump |
| Source location | Link back to original DSL position |
| Metadata | Information for debugging, optimization, or backend |

Example structure:

~~~text
Module
└── Function "calculate"
    ├── Parameters: price, quantity
    └── BasicBlock entry
        ├── %1 = multiply price, quantity
        ├── %2 = constant 0.08
        ├── %3 = multiply %1, %2
        └── return %3
~~~

### 6.1. Opcode

The opcode identifies the operation kind, such as `add`, `multiply`, `load`, `store`, `call`, `branch`, or `return`. A small opcode set keeps the interpreter and optimizer simpler.

Opcodes should have clear semantics: operand types, operand count, result type, side effects, and error conditions. If the same opcode behaves inconsistently depending on context, optimizations may become unsafe.

### 6.2. Operand

An operand can be:

- A temporary value produced by another instruction.
- A constant such as a number, string, or Boolean.
- A function parameter.
- A symbol or resource address.
- A branch target block.
- A type or metadata depending on the instruction.

Distinguishing operands from results helps determine definition-use relationships in the IR.

### 6.3. Terminator

In a CFG, a basic block typically ends with a terminator such as:

- `return`: terminates the function.
- `jump`: transfers to another block.
- `branch`: selects one of several blocks based on a condition.
- `switch`: selects a block based on a value.
- `throw`: transfers to exception handling or exits under the error model.

A block should not contain normal instructions after its terminator. This is an invariant that a verifier can check.

## 7. Lowering: Translating AST to IR

Lowering is the process of converting a higher-level representation into a more concrete one closer to the backend. This process can occur across multiple tiers.

Example AST:

~~~text
Multiply
├── Add
│   ├── Name("price")
│   └── Name("shipping")
└── Name("quantity")
~~~

Lowering to TAC:

~~~text
t1 = load price
t2 = load shipping
t3 = add t1, t2
t4 = load quantity
t5 = multiply t3, t4
~~~

### 7.1. Mapping Expressions

For expressions, the AST builder or IR generator can recurse:

1. Lower the left child expression.
2. Lower the right child expression.
3. Emit the instruction for the current operator.
4. Return the temporary value created by the instruction.

For addition, the lowering function can return an IR value representing the sum. The parent node uses that value as its operand.

### 7.2. Mapping Statements

An assignment statement:

~~~text
total = price * quantity
~~~

can become:

~~~text
%price = load_variable "price"
%quantity = load_variable "quantity"
%product = multiply %price, %quantity
store_variable "total", %product
~~~

If the IR uses SSA, the assignment can create a new version of the value rather than mutating a named variable.

### 7.3. Mapping Conditionals

An `if`/`else` construct in the AST is usually lowered to blocks and branches:

~~~text
%condition = greater_than %amount, 100
branch_if %condition, then_block, else_block
~~~

Then each branch is lowered into its own block and ends with a jump to a merge block if needed.

### 7.4. Mapping Loops

A loop can be lowered into condition-check blocks, a loop body, and an exit point:

~~~text
entry:
    jump loop_header

loop_header:
    %continue = compare_less %index, %length
    branch_if %continue, loop_body, loop_exit

loop_body:
    process %index
    %next = add %index, 1
    jump loop_header

loop_exit:
    return
~~~

This is an illustrative form. How loop variables and updated values are handled depends on whether the IR uses SSA.

## 8. Basic Blocks and Control-Flow Graphs

A basic block is a sequence of instructions where control enters at the beginning of the block and exits at the end. There are no jumps into the middle of the block; the terminating instruction decides where execution goes next.

### 8.1. Identifying Basic Blocks

Positions that typically start a basic block:

- Function entry.
- Target of a branch or jump.
- Instruction immediately following a control-transfer terminator.

A block-splitting algorithm typically:

1. Identifies leaders: the first instruction, all jump targets, and instructions immediately following control transfers.
2. Starts a block at each leader.
3. Collects subsequent instructions up to the next leader or terminator.
4. Adds CFG edges from each block's terminator to its target blocks.

### 8.2. Control Edges

A block can have:

- No successors if it ends the function or throws an error.
- One successor for an unconditional jump.
- Two successors for a Boolean branch.
- Multiple successors for a switch or dispatch.

Predecessors are blocks with edges entering the current block. Predecessor and successor information supports control-flow analysis.

### 8.3. Reachability

A block is reachable if there is a path from entry to that block. Unreachable blocks may contain code that can never execute and are candidates for dead code elimination.

Do not delete a block merely because no direct edge from entry is visible; traverse the entire graph and account for special rules such as exception handlers or secondary entry points.

### 8.4. Dominance

Block A dominates block B if every path from entry to B must pass through A. Dominance helps determine where a computation can be placed so that it always executes before another block, and serves as the foundation for several SSA construction algorithms.

## 9. Static Single Assignment (SSA)

SSA ensures each value is defined once. Instead of reassigning the same variable, the compiler creates a new version for each definition.

Example source:

~~~text
x = 1
x = x + 2
output x
~~~

SSA:

~~~text
x1 = 1
x2 = add x1, 2
output x2
~~~

### 9.1. Why Is SSA Useful?

- Each use can link directly to a specific definition.
- Def-use chains are explicit.
- Constant propagation easily determines values.
- Dead code elimination can detect unused definitions.
- Data-flow analysis and optimizations can become simpler.

### 9.2. Phi Nodes

When a value arrives from multiple branches, the compiler uses a phi node at the merge block:

~~~text
if condition:
    rate = 0.1
else:
    rate = 0.2
apply(rate)
~~~

SSA:

~~~text
entry:
    branch_if condition, then, else

then:
    rate1 = 0.1
    jump merge

else:
    rate2 = 0.2
    jump merge

merge:
    rate3 = phi [rate1, then], [rate2, else]
    call apply(rate3)
~~~

The phi node picks the value matching the predecessor that entered `merge`. It is not a regular function call; it is a special SSA construct.

### 9.3. Phi Nodes and Blocks

In classical SSA, phi nodes sit at the start of a basic block and have one input per predecessor edge. If the CFG changes, affected phi nodes must be updated to stay consistent.

Some IRs use block arguments instead of explicit phi nodes. In that style, values are passed as parameters to the target block. Both approaches express the same value-merging idea.

### 9.4. SSA Does Not Automatically Guarantee Every Optimization Is Valid

SSA makes value relationships clear, yet the compiler must still preserve side effects, exceptions, memory ordering, and arithmetic semantics. Single assignment alone does not imply two instructions can be reordered or deleted.

## 10. Data Types in IR

IRs usually attach types to values or instructions so the verifier and optimizer know which operations are valid.

For example:

~~~text
%1 : i32 = const 10
%2 : i32 = const 20
%3 : i32 = add %1, %2
%4 : bool = greater_than %3, %1
~~~

### 10.1. Static Types

In a typed IR, each value has a defined type. The verifier can check:

- Operands of `add` have compatible numeric types.
- Branch condition has Boolean type.
- Functions are called with matching parameter counts and types.
- Return value matches the result type.
- Loads/stores use valid types and memory regions.

### 10.2. Dynamic Types

A DSL may use dynamic typing or allow some values whose types are known only at runtime. The IR can retain dynamic types, tagged values, or runtime type-check instructions.

For example:

~~~text
%value = load_dynamic "amount"
%number = check_or_convert_number %value
~~~

If conversion fails, the runtime needs to raise an error mappable back to the source DSL expression.

### 10.3. Domain Types

HIR can retain rich types such as `Money`, `Timestamp`, `CustomerId`, or `Table<Order>`. During lowering, these types can be represented using primitive types or backend structures. Do not strip domain information too early if optimization steps need special rules such as currencies or timezones.

### 10.4. Types and Conversions

If two types are incompatible, the compiler can:

- Report an error.
- Insert an explicit conversion if semantics permit.
- Keep a `cast` or `convert` instruction in the IR.
- Defer checking to runtime if dynamic typing is part of the DSL.

Every conversion must specify rules for precision, overflow, nullability, and errors.

## 11. Optimizations on IR

IR enables the compiler to apply principled transformations. Every optimization must preserve program semantics, including return values, side effects, errors, and observable ordering.

### 11.1. Constant Folding

Precomputing expressions containing only constants:

~~~text
t1 = multiply 3, 4
t2 = add t1, 2
~~~

Can be simplified to:

~~~text
t2 = 14
~~~

Only valid if the DSL's arithmetic rules allow precomputation and do not alter behavior regarding overflow, precision, exceptions, or data types.

### 11.2. Constant Propagation

If the compiler knows a value does not change:

~~~text
t1 = 100
t2 = greater_than amount, t1
~~~

It can replace uses of `t1` with the constant `100`. Under SSA, each definition has a single value, making value tracking more straightforward.

### 11.3. Dead Code Elimination

Instructions producing unused values without side effects can be removed:

~~~text
t1 = add 2, 3
t2 = multiply amount, 10
output t2
~~~

If `t1` is unused and `add` causes no error or side effect under DSL semantics, that instruction can be deleted.

### 11.4. Common Subexpression Elimination

If the same pure expression is evaluated multiple times with identical operands and no intervening relevant state changes, the compiler can reuse the result:

~~~text
t1 = multiply price, quantity
t2 = multiply price, quantity
~~~

One multiplication can be kept and uses of `t2` replaced with `t1`. Do not apply mechanically to function calls with side effects, mutable state reads, or time-dependent results.

### 11.5. Copy Propagation

If an instruction simply copies a value:

~~~text
t1 = load amount
t2 = copy t1
t3 = add t2, 10
~~~

The compiler can replace `t2` with `t1` and remove the copy if no debugging requirement or other constraint needs that instruction kept.

### 11.6. Strength Reduction

Replacing a more expensive operation with an equivalent cheaper one:

~~~text
t1 = multiply index, 2
~~~

On some backends, a bit shift or addition can be used when appropriate. Equivalence depends on numeric types, overflow, and target architecture; the compiler must obey published semantics.

### 11.7. Dead Branch Elimination

If a branch condition is constant:

~~~text
branch_if true, block_a, block_b
~~~

The compiler can keep `block_a` and remove the path to `block_b` if no other mechanism reaches `block_b`. After removing the branch, the CFG and phi nodes must be updated.

## 12. Domain-Specific Optimizations in HIR

A major benefit of HIR is preserving DSL-specific operations for domain optimization.

For example:

~~~text
%a = filter_rows %table where status == "PAID"
%b = project_columns %a [customer_id, amount]
%c = aggregate %b by customer_id sum(amount)
~~~

HIR allows recognizing this as a pipeline of table operations. The compiler can:

- Push filters closer to the data source (predicate pushdown).
- Read only required columns (projection pruning).
- Fuse compatible steps.
- Pick suitable join or aggregation orders.
- Offload part of the work to a database or query engine.

### 12.1. Predicate Pushdown

If the data source is a database, filter conditions can be pushed into the source query to reduce rows transferred:

~~~text
read_table("orders")
filter status == "PAID"
~~~

can become a query with an equivalent `WHERE` clause.

This transformation is safe only when semantics for `null`, data types, collation, timezones, and comparison functions align between the DSL and the backend. If the backend interprets comparisons differently from the DSL, pushing predicates down can change results.

### 12.2. Projection Pruning

If subsequent steps use only `customer_id` and `amount`, the compiler can avoid reading other columns. This reduces I/O and memory.

### 12.3. Operator Fusion

Two `map` or `filter` steps can be fused if the transformation preserves ordering, errors, and side effects. If a step can emit observable errors or write logs, fusion must preserve corresponding behavior.

### 12.4. Backend-Capability-Driven Optimization

HIR can lower differently per backend:

- A SQL backend can push filters and aggregates down to the database.
- An in-memory backend can use iterators and vectorized operations.
- A distributed backend can create stages and shuffles.
- A workflow backend can turn each operation into a task node.

Keeping a shared HIR allows reusing language logic; the backend is responsible for mapping operations to platform-specific capabilities.

## 13. Verifier and IR Invariants

Before and after optimization, the compiler should verify that the IR is valid. An IR verifier is the component that confirms structures obey the representation's contract.

Common invariants:

1. Every block has a valid terminator.
2. Every branch targets an existing block within the same function or module per rules.
3. Every operand references a defined value or valid parameter.
4. Values are used where their definitions are available under dominance or SSA rules.
5. Operand and result types match the opcode.
6. Phi nodes have inputs corresponding to predecessors.
7. No regular instruction appears after a terminator.
8. Symbol and function references are resolved or marked dynamic by design.
9. Source metadata does not corrupt relationships between IR and source.
10. Memory effect and side effect rules are declared consistently.

A verifier catches bugs in lowering or the optimizer close to where the bug occurred. If invalid IR reaches the backend, bugs may manifest as wrong code or hard-to-trace crashes.

### 13.1. Checking After Each Transformation

During compiler development, the verifier can run after every pass:

~~~text
AST lowering
    |
    v
Verify IR
    |
    v
Constant folding
    |
    v
Verify IR
    |
    v
Control-flow simplification
    |
    v
Verify IR
    |
    v
Backend lowering
~~~

Checking repeatedly identifies which pass introduced an invalid structure. Once the compiler stabilizes, the verifier policy can differ between development mode and production.

## 14. Code Generation from IR

The backend receives IR and translates it into a form the target platform can execute.

### 14.1. Java Backend

A DSL can lower IR to Java source or bytecode. Example IR:

~~~text
%1 = load price
%2 = load quantity
%3 = multiply %1, %2
return %3
~~~

can emit equivalent Java:

~~~java
BigDecimal value = price.multiply(quantity);
return value;
~~~

The compiler must ensure Java numeric types and operations match DSL semantics. If the DSL uses exact decimals, do not substitute `double` merely because code generation is simpler.

### 14.2. SQL Backend

HIR representing filters and aggregates can be lowered to SQL:

~~~sql
SELECT customer_id, SUM(amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
~~~

The backend must map table names, columns, types, and functions. It must also handle differences in `null`, strings, dates/times, collation, and database transaction semantics.

### 14.3. Bytecode or VM Backend

If the DSL has a dedicated virtual machine, the backend can translate IR into its instruction set:

~~~text
LOAD_FIELD 0
PUSH_CONST 100
GT
JUMP_IF_FALSE L1
CALL apply_discount, 0
L1:
RETURN
~~~

Bytecode must clearly define stack effects, operand types, jump labels, calling conventions, and error rules.

### 14.4. Multiple Backends

One HIR can lower to multiple targets:

~~~text
                 HIR
               /  |  \
              v   v   v
            SQL  Java  VM bytecode
~~~

This is useful when the DSL must run across multiple environments. However, each backend must implement the same semantics. Features unsupported by a backend must be detected and reported clearly rather than silently producing different results.

## 15. IR for Interpreters and Virtual Machines

Not every compiler produces source code or machine code. An interpreter can execute IR directly.

### 15.1. Instruction Dispatch

The interpreter reads instructions and invokes corresponding operations:

~~~text
LOAD_CONST 10
LOAD_CONST 20
ADD
STORE_LOCAL 0
~~~

A VM can use a stack machine or a register machine:

- A stack machine pops operands from the stack and pushes results back.
- A register machine reads and writes numbered virtual registers or slots.

### 15.2. Stack-Based IR

For example:

~~~text
PUSH 10
PUSH 20
ADD
STORE_LOCAL 0
~~~

Two constants are pushed onto the stack; `ADD` pops them and pushes the sum; `STORE_LOCAL` saves the result into local slot `0`.

### 15.3. Register-Based IR

For example:

~~~text
LOAD_CONST r0, 10
LOAD_CONST r1, 20
ADD r2, r0, r1
STORE_LOCAL 0, r2
~~~

Each instruction specifies exactly where to read and write. This form makes data relationships explicit and can be convenient for certain optimizations.

### 15.4. Interpreter and JIT

An interpreter can execute bytecode directly. A JIT compiler (Just-In-Time compiler) can take frequently executed IR or bytecode segments and compile them to machine code at runtime.

A JIT must preserve semantics and manage optimization assumptions. If optimizations rely on types or mutable state, the runtime may need guards and deoptimization when assumptions no longer hold.

## 16. Debugging and Source Mapping

As a compiler converts from DSL to IR and then to target code, users still need to see errors at original source positions.

### 16.1. Source Locations on IR

Instructions can retain source spans:

~~~text
%3 = multiply %1, %2
source = daily.dsl:4:20-4:35
~~~

If an instruction fails or runtime raises an error, the engine can point to the DSL expression that generated it.

### 16.2. Source Maps Across Multiple Tiers

If one HIR instruction lowers into multiple LIR instructions, each can retain the same source location or map back to the original HIR node. When generating SQL or Java, the backend can keep mappings from output segments to IR instructions and DSL sources.

### 16.3. Debug Views

A DSL toolchain can provide views:

- AST to inspect how the parser understood source structure.
- HIR to inspect normalized domain operations.
- CFG/SSA to inspect control flow and data flow.
- Bytecode to inspect runtime instructions.
- Source map to navigate from instructions back to DSL lines.

These views help locate whether a bug lies in the parser, semantic analyzer, lowering, optimizer, or backend.

### 16.4. Optimization and Debugging

An optimizer may delete, merge, or move instructions. For meaningful debugging, the compiler must preserve enough metadata to explain where transformed instructions originated. A synthesized instruction may link to multiple source spans; there is not always a single unique position.

## 17. Managing Multiple IR Versions

As the DSL evolves, the IR may change as well. Backends, plugins, or stored bytecode files may depend on the IR version.

Several decisions must be specified:

- Is the IR purely an internal structure within one compilation, or is it persisted long-term?
- Are external plugins permitted to introduce new instructions?
- Do opcodes have versions or schemas?
- Is older bytecode supported by newer runtimes?
- When types or calling conventions change, is migration required?
- Which capability set must a backend declare?

If IR is cached or distributed over a network, a format version and compatibility rules are needed. Do not assume internal structures can change arbitrarily while all old artifacts continue working.

### 17.1. Stable IR and Internal IR

A compiler can maintain a frequently changing internal IR alongside a more stable bytecode format for the runtime. Separating the two goals lets the team optimize the compiler without forcing the runtime or plugins to update on every small change.

### 17.2. Backend Capabilities

A backend may support a specific set of operations. Before code generation, the compiler should determine whether the IR contains instructions unsupported by the backend.

For example, a SQL backend may not support a custom HIR function. The compiler can:

- Lower that function into an equivalent SQL expression.
- Call a UDF if the environment permits.
- Offload that portion of work to another runtime.
- Report a clear capability error.

Unsupported instructions must not be skipped while continuing to emit code with wrong results.

## 18. Testing IR and Transformations

IR should be tested at the structural, semantic, and execution levels.

### 18.1. Lowering Tests

For each key DSL construct:

1. Write source input.
2. Specify expected AST.
3. Specify expected IR or IR invariants.
4. Run lowering.
5. Compare structure or normalized printed output.

### 18.2. Verifier Tests

Construct valid IR and intentionally broken IR:

- Block missing a terminator.
- Branch pointing to a nonexistent block.
- Operand used before definition in an invalid case.
- Phi node missing an input for a predecessor.
- Opcode given incompatible types.

The verifier must accept valid structures and reject invalid ones with diagnostics clear enough for developers.

### 18.3. Optimization Tests

For an input program, compare results before and after optimization in the same environment under identical conditions. Cover side effects, exceptions, `null`, overflow, execution order, and edge cases.

Do not compare only the final return value. An optimization might preserve the final value while altering service call counts, file writes, or notification ordering.

### 18.4. Differential Testing

If an interpreter and an independent backend exist, run the same DSL on both and compare results, diagnostics, and observable side effects. This helps uncover semantic discrepancies between backends.

### 18.5. Regression Tests

Save known DSL and IR cases. When modifying lowering or the optimizer, re-run them to ensure existing programs do not change behavior unexpectedly.

## 19. End-to-End Example: From DSL to IR and Execution

Consider the DSL:

~~~text
pipeline "high-value-orders" {
    source "orders.csv"
    filter amount >= 100
    let fee = amount * 0.05
    output fee to "fees.csv"
}
~~~

This example is simplified and assumes `amount` is referenced in the context of each record.

### 19.1. AST

~~~text
Pipeline
├── Name("high-value-orders")
├── Source("orders.csv")
├── Filter
│   └── GreaterOrEqual
│       ├── Field("amount")
│       └── Number(100)
├── Let("fee")
│   └── Multiply
│       ├── Field("amount")
│       └── Number(0.05)
└── Output
    ├── Name("fee")
    └── Path("fees.csv")
~~~

The AST preserves constructs matching the source language.

### 19.2. HIR

~~~text
%orders = read_csv("orders.csv")
%filtered = filter_rows %orders where amount >= 100
%with_fee = map_rows %filtered:
    fee = amount * 0.05
write_csv %with_fee select fee to "fees.csv"
~~~

HIR preserves read, filter, per-record transformation, and output operations. The compiler can optimize the pipeline according to domain rules.

### 19.3. CFG-Based LIR

~~~text
entry:
    %source = open_csv "orders.csv"
    %iterator = make_iterator %source
    jump loop_header

loop_header:
    %row = next %iterator
    %has_row = is_present %row
    branch_if %has_row, loop_body, loop_exit

loop_body:
    %amount = load_field %row, "amount"
    %keep = greater_or_equal %amount, 100
    branch_if %keep, write_row, loop_header

write_row:
    %fee = multiply %amount, 0.05
    write_field %row, "fee", %fee
    write_output_row "fees.csv", %row
    jump loop_header

loop_exit:
    close %source
    return
~~~

LIR explicitly describes the loop, condition, branches, and I/O operations. A real implementation must add read/write error handling, resource cleanup on failure, and schema rules.

### 19.4. Execution

An interpreter or backend can execute the instructions. If opening `orders.csv` fails, the runtime produces an error mapped back to the `source` statement. If writing `fees.csv` fails, the error links to `output`. If an optimizer runs, it must preserve the pipeline's error-handling policy and side effects.

This example shows each tier's role:

- AST helps understand source structure.
- HIR preserves domain operations.
- LIR makes control flow and concrete operations explicit.
- Runtime performs operations on data and resources.

## 20. Common Mistakes When Designing an IR

### 20.1. Creating an IR That Merely Copies the AST

If an IR keeps every AST node intact without adding value for lowering, optimization, or backends, it may simply add an extra translation layer. Define a concrete purpose for the IR.

### 20.2. Lowering Too Low Too Early

If HIR immediately turns every domain operation into primitive load/store instructions, the compiler may lose information needed for domain optimizations like predicate pushdown or query plan selection.

### 20.3. Keeping Too Much Source Syntax in IR

An execution-focused IR does not necessarily need all parentheses, literal spellings, or comments. If a formatter or refactoring tool needs them, keep an appropriate CST/source metadata rather than forcing every backend to carry full syntactic details.

### 20.4. Failing to Define Instruction Types and Side Effects

The optimizer needs to know whether an instruction is pure or has side effects, whether it can throw errors, which memory regions it reads/writes, and what operand types it expects. Lacking this contract can lead to miscompilation.

### 20.5. Lacking a Verifier

Broken IR can travel deep into the backend and cause hard-to-trace failures. A verifier should check structure and types at key boundaries.

### 20.6. Losing Source Mapping

When the runtime sees only instructions or bytecode, users struggle to find the DSL location causing an error. Propagate source locations through lowering and code generation.

### 20.7. Using One IR for Every Purpose

A single representation can be too high-level for a backend or too low-level for domain optimizations. Multiple IR tiers can help if each tier has a distinct responsibility.

### 20.8. Optimizing Without Considering Error Semantics

Two expressions may produce the same value in normal cases yet differ in how they raise errors or trigger side effects. Optimization must preserve all observable behavior under the DSL contract.

## 21. Process for Designing an IR for a DSL

When designing an intermediate representation, you can follow these steps:

1. **Identify backends and runtimes.** List target platforms, execution requirements, and capabilities to support.
2. **Define the IR's goal.** Choose a representation serving normalization, optimization, execution, or multiple targets.
3. **Choose the abstraction level.** Decide whether the IR retains domain operations or breaks down into primitive instructions.
4. **Define values and types.** Specify operands, results, constants, symbols, and type rules.
5. **Define control flow.** Choose basic blocks, terminators, branches, and loop representations.
6. **Define memory and side effects.** Specify loads, stores, function calls, I/O, exceptions, and observable ordering.
7. **Define source metadata.** Preserve links to the AST or source spans.
8. **Write lowering.** Map each AST kind or domain operation to IR.
9. **Build a verifier.** Check structure, types, control flow, and data relationships.
10. **Design optimization passes.** Give each pass applicability conditions and semantic guarantees.
11. **Build backends or an interpreter.** Translate IR into target code or execute directly.
12. **Test across tiers.** Compare results, errors, and side effects before/after optimization and across backends.
13. **Manage versioning if needed.** Specify a stable format when IR or bytecode is persisted or exchanged.

Not every DSL needs SSA, a dedicated CFG, or multiple IR tiers. Choose structures based on actual complexity and compiler needs.

## 22. Self-Check Questions

1. What is an intermediate representation (IR), and where does it sit in the compiler pipeline?
2. Distinguish between AST and IR using an example expression or pipeline.
3. Name common IR forms: tree-based, instruction list, TAC, CFG, SSA, and bytecode.
4. How do high-level IR and low-level IR differ in abstraction level?
5. What is a basic block? What role does a terminator play?
6. How does a control-flow graph represent control flow?
7. What does SSA require of assignments? In what cases is a phi node used?
8. Through what steps does lowering turn a nested expression into TAC?
9. Name at least four optimizations performed on IR and the conditions required for them to be safe.
10. Why can HIR support predicate pushdown and projection pruning?
11. Which invariants should an IR verifier check?
12. Why must source mappings be preserved across multiple IR tiers?
13. Compare an interpreter executing bytecode with a backend emitting Java or SQL.
14. Why must retries, exceptions, and side effects be considered during optimization?
15. Design a simple IR for a DSL consisting of source, filter, transform, and output; describe its operands, types, and control flow.
