# Flow Through the Intermediate Representation

A DSL (*Domain-Specific Language*) is typically written in syntax close to the task the user wants to describe. However, computers do not directly understand the business meaning of a DSL file. The processing tool must read the text, determine its structure, check rules, and transform that content into a form that an engine or target platform can execute.

In many architectures, DSL content is passed through one or more **intermediate representations** (*Intermediate Representation – IR*) before execution or code generation. An IR is a structured representation of a program sitting between the input language and final execution. Thanks to the IR, the parser, semantic analysis, transformation passes, and backend can be organized into relatively independent components.

The general flow can be pictured as follows:

```text
DSL file
   |
   v
Lexical and syntactic analysis
   |
   v
AST (Abstract Syntax Tree)
   |
   v
Semantic analysis and validation
   |
   v
IR (Intermediate Representation)
   |
   v
Transformation / optimization steps
   |
   v
Backend: interpreter, code generator, or engine
   |
   v
Execution on the target environment
```

This is a conceptual model. A small DSL may skip some layers, use the AST as the IR, or execute directly after parsing. A large system may have multiple IRs and multiple backends.

## 1. Why Is an Intermediate Representation Needed?

If a DSL has only a simple syntax and a single way of executing, tooling can translate directly from syntactic structure to execution commands. As the language grows, this approach easily causes the parser, domain rules, and runtime execution to become tightly coupled.

An IR creates a shared representation for different components to work with. It serves several important roles:

- **Decoupling syntax from semantics:** how users write a program does not have to match how the engine stores or executes it.
- **Normalizing representation:** multiple ways of writing the same thing can be converted into a unified form.
- **Reusing analysis:** multiple backends can consume the same IR.
- **Organizing transformations:** validation, macro expansion, simplification, or optimization steps can operate on a clean structure.
- **Supporting validation and diagnostics:** tooling can validate structure and data types before execution.
- **Enabling extensibility:** new backends or transformation steps can be added without rewriting the entire parser.

For example, a pipeline DSL might allow users to write `filter`, `select`, and `sort` in a readable order. The IR can represent them as operation nodes with resolved input types, output types, and parameters. Both a local backend and a distributed backend can share that same representation.

## 2. Representation Layers in the Processing Flow

### 2.1. Source Text and Tokens

The initial input is usually DSL text. The lexical analysis (*tokenization*) step reads the character stream and produces tokens such as keywords, identifiers, numbers, strings, operators, and delimiters.

For example, a hypothetical DSL statement:

```text
select name, salary from employees where salary > 50000
```

Can be split into tokens:

```text
SELECT
IDENTIFIER("name")
COMMA
IDENTIFIER("salary")
FROM
IDENTIFIER("employees")
WHERE
IDENTIFIER("salary")
GREATER_THAN
NUMBER(50000)
```

Tokens typically carry source locations such as line number, column, or character span. This information helps tooling pinpoint errors at the right spot in the DSL file.

### 2.2. Concrete Syntax Tree and AST

The parser (*syntax parser*) receives tokens and checks whether they follow the DSL grammar. The parser may build a **Concrete Syntax Tree** (*CST*) that preserves many syntactic details, such as parentheses, commas, and statement terminators.

From the CST, or directly from tokens, tooling usually constructs an **Abstract Syntax Tree** (*AST*). The AST retains the structure meaningful to the program and omits many formatting details.

Example expression:

```text
price * quantity + shipping
```

Can be represented by an AST:

```text
        Add
       /   \
    Multiply  Name("shipping")
     /   \
 Name("price") Name("quantity")
```

The tree shows that multiplication is grouped before addition according to operator precedence rules. An AST is useful for checking and transformation because every node kind has a clear meaning.

### 2.3. Intermediate Representation (IR)

An IR is an internal representation designed to serve one or more processing goals. It may resemble an AST, but it is typically more normalized and enriched with semantic information.

An IR can store:

- Operation kinds and relationships between operations.
- Data types of expressions and results.
- Resolved references to variables, functions, tables, or resources.
- Input and output schemas/types of each step.
- Precomputed constant values.
- Information on dependencies, scopes, or side effects of operations.
- Source locations to trace errors back to the original DSL snippet.

There is no single IR format for every DSL. The IR should reflect the concepts downstream steps actually need while remaining stable enough for multiple components to use.

## 3. Semantic Analysis Before Creating or Finalizing the IR

A program can be syntactically valid yet semantically incorrect. For instance, a DSL might accept the syntax `salary + name`, yet if `salary` is numeric and `name` is a string and adding those two types is unsupported, the program is semantically invalid.

Semantic analysis typically performs the following tasks:

### 3.1. Name Resolution

Variable, table, function, field, or resource names must be linked to their corresponding declarations. Tooling can build a *symbol table* to store names, scopes, types, and declaration metadata.

For example, in the expression `salary > 50000`, the tool needs to know which field `salary` is, which data source it belongs to, and what type it has. If a name does not exist or is ambiguous, a semantic error must be raised.

### 3.2. Type Checking

The system checks whether operations and connections match data types. In a pipeline DSL, the output of one step must be compatible with the input of the next step. In a query DSL, comparisons must be valid for the types of both sides.

Some DSLs are statically typed, checking before execution. Other DSLs may check partly at compile time and partly at runtime. The level of checking depends on the goals and capabilities of the language.

### 3.3. Domain Rule Checking

Beyond language rules, tooling must also check domain-specific conditions. For example:

- A pipeline must not have two primary data sources if the DSL supports only one source.
- A state in a workflow must not transition to an invalid state.
- A deployment resource must have required fields such as name or region.
- A data operation must receive the exact required number of arguments.

These rules can be checked during analysis, configuration validation, or prior to execution depending on system capabilities.

### 3.4. Attaching Semantic Information to the Representation

After name resolution and type checking, the IR can store resolved references rather than retaining raw name strings. For example, a `Field("salary")` node can be converted into a reference to column 3 in the input schema, with type `Decimal`.

This saves the backend from repeating name lookup and type inference. However, the IR must retain enough source information so that if the backend detects an error it can still report the corresponding location in the DSL.

## 4. Transformation Flow from AST to IR

The process of converting an AST to an IR is often called lowering or IR construction. The goal is to turn a structure close to source syntax into a representation better suited for downstream processing.

Common operations include:

1. **Removing syntactic details:** dropping parentheses or delimiters that are no longer needed once structure is determined.
2. **Name resolution:** replacing unresolved names with references to declarations or resources.
3. **Structural normalization:** converting equivalent syntactic forms into a single internal form.
4. **Adding types and metadata:** attaching data types, source locations, and information needed by the backend.
5. **Lowering abstraction level:** translating a high-level statement into smaller operations the engine understands.

For example, a DSL might allow:

```text
repeat 3 times {
    send("hello")
}
```

If the runtime has no `repeat` instruction, the lowering step can turn this construct into a loop in the IR. If the runtime has a dedicated repeat operation, the IR can preserve a `Repeat` node. The decision depends on engine architecture and required transformations.

## 5. End-to-End Example: Data Query DSL

Consider the following hypothetical query DSL:

```text
from employees
where department == "Engineering" and salary > 50000
select name, salary
sort salary descending
```

The goal is to retrieve the name and salary of employees in the Engineering department earning over 50,000, sorted by salary descending.

### 5.1. AST After Parsing

The parser can produce a conceptual structure:

```text
Query
├── Source("employees")
├── Filter
│   └── And
│       ├── Equal(Field("department"), String("Engineering"))
│       └── GreaterThan(Field("salary"), Number(50000))
├── Project
│   ├── Field("name")
│   └── Field("salary")
└── Sort
    └── Order(Field("salary"), DESC)
```

At this stage, fields may still just be text names. The parser knows the query structure but does not necessarily know the `employees` schema.

### 5.2. Semantic Analysis

Suppose the source schema is:

| Field | Type |
|---|---|
| `id` | Integer |
| `name` | String |
| `department` | String |
| `salary` | Decimal |

The tool confirms that `department` and `name` are strings, `salary` is a decimal, the comparison with `50000` is valid, and the sort field exists.

After this step, field references in the IR can be bound to internal identifiers and data types:

```text
FieldRef(id=2, name="department", type=String)
FieldRef(id=3, name="salary", type=Decimal)
FieldRef(id=1, name="name", type=String)
```

The IDs here merely illustrate field positions in the schema. A real system might use symbol IDs, column handles, or other object references.

### 5.3. Pipeline-Style IR

A pipeline-style IR can represent the same query as a sequence of operations:

```text
Scan(table="employees")
  -> Filter(
       And(
         Equal(Column(2), Literal("Engineering")),
         GreaterThan(Column(3), Literal(50000))
       )
     )
  -> Project(columns=[Column(1), Column(3)])
  -> Sort(keys=[Column(3, DESC)])
```

The IR clearly describes the processing steps in order. Table and column names are resolved, expressions are structured, and the backend can translate these nodes into an appropriate execution strategy.

### 5.4. IR Transformations

An optimization pass can push filtering closer to the data source (*predicate pushdown*) if supported by the backend. Another transformation can read only the required columns instead of loading entire records (*projection pushdown*).

For example, if the source is a relational database, the backend can generate equivalent SQL. If the source is a CSV file, the engine can perform filtering and sorting in its data processor. The same logical IR can be implemented in multiple ways, provided query semantics are preserved.

## 6. Common Forms of IR

An IR does not have just one form. Choosing a structure depends on the type of DSL and the operations to be performed.

### 6.1. Tree-Based IR

A tree-based IR maintains parent-child relationships between expressions and operations. It fits nested expressions, hierarchical configurations, and recursive transformations.

Examples: ASTs, expression trees, query trees, or rule trees. This structure easily reflects operator precedence and nested scopes.

### 6.2. Graph-Based IR

A graph-based IR represents nodes and dependency edges. It fits pipelines, dataflows, or programs where one result can be consumed by multiple operations.

For example, a DAG (*Directed Acyclic Graph*) can represent data processing steps. The engine can identify independent nodes to run in parallel, if semantics and resources permit.

### 6.3. Linear Instruction IR

Some systems convert programs into a list of instructions or bytecode. Each instruction performs a small operation such as loading a constant, reading a variable, adding, calling a function, or jumping to another location.

Simple example:

```text
LOAD_CONST 2
LOAD_CONST 3
ADD
STORE result
```

This form is convenient for a virtual machine or interpreter because the runtime can read and execute one instruction at a time.

### 6.4. Multi-Level IR

A system may use multiple IRs at different abstraction levels:

- A high-level IR keeps domain operations such as `Join`, `Filter`, `DeployResource`, or `ApproveOrder`.
- A lower-level IR translates them into data operations, control instructions, or runtime calls.
- A machine-near IR or bytecode represents instructions the target environment can execute.

High-level IR preserves domain meaning, making domain-specific optimizations convenient. Low-level IR is closer to the execution environment, though it can be harder to read and transform at the domain level.

## 7. IR Transformation and Optimization Passes

Once the IR is built, the system can run a sequence of *transformation passes*. Each pass takes a representation, checks conditions, and produces a transformed representation.

Common pass types:

### 7.1. Normalization

Brings equivalent constructs into a uniform form. For example, the expression `a >= b` can be kept as is or rewritten as the negation of `a < b`, depending on which operations the IR supports.

### 7.2. Macro or High-Level Construct Expansion

A convenience command can be expanded into more primitive operations. For example, `retry 3 times` can be lowered into control flow and error checks supported by the runtime.

### 7.3. Constant Folding

If an expression contains only constants, tooling can precompute the result:

```text
Before: Add(Literal(10), Multiply(Literal(2), Literal(3)))
After:  Literal(16)
```

This reduces runtime work, but is only valid if the computation has no side effects and obeys the exact arithmetic rules of the DSL.

### 7.4. Eliminating Unnecessary Operations

If a step has no effect on observable results, the system can remove it. For example, an identity data conversion can be omitted if it is guaranteed to have no side effects.

### 7.5. Domain-Specific Optimizations

An IR can enable applying DSL-specific rules. For data queries, filters can be pushed down to the source or projections merged. For workflow DSLs, independent steps can be detected for parallel scheduling. For computational DSLs, compatible operations can be fused.

### 7.6. Lowering to a Lower Level

A lowering pass converts high-level operations into those supported by the downstream backend. A DSL may have multiple lowering stages, from a domain model to an execution model, and then to bytecode or platform instructions.

## 8. Backend: Executing or Generating Code from IR

Once the IR is ready, the backend decides how to turn it into execution results. A DSL architecture can support multiple backends:

**Interpreter:** traverses the IR and directly executes each node or instruction. This is easy to implement for small DSLs, supports rapid testing, and can provide operation-level error messages.

**Code generator:** translates the IR into source code of another language such as Java, JavaScript, SQL, or a custom target language. Generated code can then be compiled or run in the corresponding environment.

**Bytecode generator:** translates the IR into bytecode for a virtual machine. The runtime reads bytecode and executes instructions according to defined rules.

**Specialized engine:** interprets the IR using a data, workflow, rules, or infrastructure deployment engine. The backend can plan and orchestrate resources in a domain-appropriate way.

| Backend | Output | Best-fit scenarios |
|---|---|---|
| Interpreter | Direct execution result | Small DSLs, interactive use, configs, or scripts |
| Code generator | Target language source code | Leveraging existing compilers and ecosystems |
| Bytecode generator | Bytecode | Custom virtual machines or runtimes |
| Specialized engine | Execution plans or tasks | Queries, workflows, pipelines, business rules |

A shared IR does not automatically guarantee that every backend can support every program. Each backend must declare the set of features, data types, and operations it can execute. If the IR contains an operation unsupported by the backend, the system must report a clear error or select another backend.

## 9. Preserving Semantics Across Transformation Steps

The most important requirement of an IR pipeline is preserving program meaning. A transformation is valid only when the result has observable behavior equivalent to the input according to the DSL's semantics.

For example, two filters can be merged into one condition `A AND B` if they have no side effects and evaluation order does not change the result. If a condition calls a function that may write data or throw exceptions, reordering can alter program behavior.

When designing an IR and its passes, define:

- Expression evaluation order.
- Rules for handling null values, errors, and exceptions.
- Numeric types, precision, and type conversion rules.
- Side-effecting behavior such as writing data, calling services, or mutating state.
- Concurrency rules and execution order if the engine runs in parallel.
- Default behaviors and compatibility across DSL versions.

Do not apply optimizations simply because two expressions look similar. Semantic rules must guarantee that a transformation is safe within the scope of the DSL.

## 10. Error Diagnostics and Tracing Back to Source Code

As a program moves through multiple representations, errors can be detected at many stages:

| Stage | Example error | Useful error reporting |
|---|---|---|
| Tokenization | Invalid character | Point to character position in file |
| Parsing | Missing closing delimiter or malformed structure | Point to line, column, and expected construct |
| Semantic analysis | Nonexistent field name | State the name and lookup scope |
| Type checking | Comparing two incompatible types | State actual type and expected type |
| IR validation | IR node missing required input | State operation and violated condition |
| Backend | Target environment does not support operation | State unsupported feature and backend involved |
| Runtime | Actual data fails condition | State running operation and error context |

To support diagnostics, the AST and IR should retain source locations or metadata linking back to the original code snippet. When an operation is generated from multiple DSL snippets, the system can store one or more *source provenance* entries to report errors more accurately.

When transforming the IR, avoid accidentally dropping necessary source information. If the backend reports an error on an optimized node, tooling can use metadata to point back to the DSL statement the user needs to fix.

## 11. Designing an IR for a DSL

An IR too close to source syntax may force the backend to understand too many language details. An IR too low-level loses domain meaning and makes domain-specific optimizations difficult. The design must balance both goals.

### 11.1. Identify IR Consumers

List the components that will read or transform the IR: validator, optimizer, interpreter, code generator, debugger, or visualization tool. What fields does each component need?

### 11.2. Choose the Abstraction Level

Keep domain operations if they are meaningful for optimization or diagnostics. Lower constructs that backends do not need or cannot execute directly.

### 11.3. Define Types and Invariants

Each IR node should have clear rules regarding input types, output types, required parameters, and validity conditions. A validated IR should guarantee basic invariants so downstream passes do not have to re-check everything.

### 11.4. Retain Source Information

Store source locations, original identifiers, or provenance needed so debuggers and error messages can link the IR back to the DSL file.

### 11.5. Define Pass Boundaries

Each pass should have clear inputs, outputs, and preconditions. For example, a type resolution pass takes an AST with unresolved names and returns an IR with resolved references. A constant folding pass takes a valid IR and returns an equivalent IR with constant expressions folded.

### 11.6. Have a Versioning Strategy

If the IR is persisted to disk, exchanged across processes, or used as a plugin interface, consider schema versioning and compatibility. If the IR is only an internal structure within a single run, changes can be simpler, though dependencies between passes still need to be controlled.

## 12. Pseudocode Example: Pipeline Through IR

The pseudocode below illustrates how a tool might organize the steps. This is a conceptual design, not the API of a specific framework.

```java
ProgramAst ast = parser.parse(sourceText);

SemanticContext context = semanticAnalyzer.analyze(ast, domainSchema);

IrModule ir = irBuilder.lower(ast, context);

irValidator.validate(ir);

IrModule optimized = optimizer.run(ir, List.of(
    new ConstantFoldingPass(),
    new NormalizeExpressionsPass(),
    new DomainOptimizationPass()
));

ExecutionPlan plan = backend.compile(optimized);

ExecutionResult result = runtime.execute(plan);
```

Layers are separated by responsibility:

- `parser` checks syntactic structure and builds the AST.
- `semanticAnalyzer` resolves names, types, and domain rules.
- `irBuilder` converts the AST along with semantic info into the IR.
- `irValidator` verifies IR invariants.
- `optimizer` runs passes that can transform the IR.
- `backend` produces an execution plan or target code.
- `runtime` executes the plan in the appropriate environment.

In a real implementation, some layers may be merged, or the backend may handle both planning and execution. What matters is clearly defining the inputs, outputs, and responsibilities of each stage.

## 13. When to Use One IR, Multiple IRs, or No Separate IR

**One IR** fits when the DSL has a relatively stable abstraction level, few backends, and transformations that are not overly complex. A single IR reduces maintenance overhead.

**Multiple IRs** fit when a system has multiple lowering stages, very different backends, or needs optimizations at different levels. A high-level IR can preserve domain meaning; a low-level IR describes runtime operations.

**No separate IR needed** when the DSL is very small, has only one execution strategy, and the AST is sufficient for an interpreter to run directly. In this case, the AST can act as the internal representation. Do not add an IR layer merely because compiler architectures typically include one.

When deciding, weigh conversion overhead, the cost of keeping schemas synchronized, debugging complexity, and the practical benefits the IR provides.

## 14. Common Design Pitfalls

**Coupling backends directly to source syntax:** when syntax changes, every backend may have to be updated. A stable IR reduces this coupling.

**Putting every detail into the IR:** an overly large IR contains unused fields and becomes hard to maintain. Keep only information needed by downstream stages or diagnostics.

**Losing source information too early:** once the IR loses links to locations in the DSL file, errors in optimization or execution become hard to explain to users.

**Not defining IR invariants:** passes may make conflicting assumptions about types, ordering, or node state, causing hard-to-find bugs. Specify validity conditions for each IR level.

**Optimizations that alter semantics:** reordering side-effecting operations, changing rounding rules, or altering null handling can produce different results. Every pass must adhere to DSL semantics.

**Using one IR for all backends despite differing capabilities:** the IR may express features a backend does not support. Check capabilities or provide backend-specific lowering steps.

**Creating too many intermediate layers:** each conversion adds cost and complicates debugging. Only add a layer when it creates a useful boundary or serves a concrete need.

## 15. Key Takeaways

- An IR is a structured representation sitting between DSL source and execution or target code.
- The flow typically consists of tokenization, parsing, AST, semantic analysis, IR construction, transformation passes, and backend.
- The AST emphasizes syntactic structure; the IR is designed for processing, optimization, or execution and can carry additional semantic information.
- An IR can be a tree, graph, instruction list, or multi-level representation.
- A backend can be an interpreter, code generator, bytecode generator, or specialized engine.
- IR transformations must preserve DSL semantics and retain sufficient source information for diagnostics.
- Not every DSL needs a separate IR; structure should reflect actual scale and requirements.

## 16. Self-Check Questions

1. Why does a DSL tool often convert programs through an IR before execution?
2. How does an AST differ from an IR in usage goals and level of semantic information?
3. What problems does semantic analysis solve that the parser cannot determine from syntax alone?
4. Describe how a DSL query statement is transformed into a pipeline IR.
5. Give two examples of IR transformations and the conditions required for them to preserve semantics.
6. What advantage does a graph-based IR offer when representing data pipelines?
7. Why should source locations be preserved in the IR after lowering?
8. When can an AST be used directly as the representation for an interpreter without a separate IR?
