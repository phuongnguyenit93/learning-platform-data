# Information Preserved or Lost Across Representations

Static analysis does not reason directly over raw Java text the way a human reader does. Tools transform a program across multiple **representations**: source text, tokens, syntax trees, name/type-resolved structures, control-flow graphs, intermediate representations, bytecode, and abstract states. Each representation highlights one kind of information to serve a particular task. During conversion, some information is **preserved**, some is **omitted**, and some is **newly inferred or added**.

This lesson belongs to the **Program Representation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Understanding how information shifts at each step explains why source and bytecode analyzers have different capabilities, why a warning might lack a full path or exact coordinates, and why a simplified model can trigger **false positives** or miss bugs. It also sets the stage for deeper study of CFGs, data flow, abstract interpretation, and integrating Java tooling into IDEs, builds, and CI.

## 1. Distinguishing three kinds of information changes

When converting from representation A to B, ask three questions:

1. **What is preserved?** Which traits, relationships, or metadata remain observable in B?
2. **What is dropped or merged?** Which distinctions existed in A yet cannot be told apart from B alone?
3. **What is added or computed?** What new facts does B gain from name resolution, types, control models, or data-flow analysis?

For instance, the two lines below share the same computational meaning while differing in text:

~~~java
int amount = 16;     // decimal notation
~~~

Or, at the same spot in another version of the code:

~~~java
int amount = 0x10;   // hexadecimal notation
~~~

If only the **integer value 16** is retained, the new representation can no longer distinguish the two spellings. If tokens or the AST retain the **original lexeme** and position, a formatter or linter can still tell them apart. Losing surface spelling does **not automatically** mean losing execution semantics; yet it may matter greatly for style rules, auto-fixes, or source tracing.

> **Important rule:** There is no single list of lost information that applies unconditionally to every tool. AST, IR, and bytecode are families of representations; specific implementations may retain comments, source spans, local names, annotations, metadata, or custom mapping tables.

## 2. Map of representations for a Java program

~~~mermaid
flowchart TD
    S["Java source .java: characters, comments, layout"] --> L["Tokens / CST / AST"]
    L --> T["Name- and type-resolved AST"]
    T --> R["IR / CFG / SSA"]
    R --> A["Abstract state: nullness, taint, value intervals"]
    A --> F["Finding: rule, location, evidence, severity"]
    S --> C["Java compilation"]
    C --> B["Bytecode .class: instructions, types, attributes"]
    B --> J["Bytecode reader and IR"]
    J --> R
~~~

This is a **conceptual diagram**, not a mandatory strict pipeline for every product. Some tools inspect tokens/AST directly; some read bytecode; others combine multiple sources. CFG and SSA may be distinct structures both built from IR, and not every program pass touches every node in the diagram.

| Representation | What it makes easy to observe | What can be hard to observe without extra metadata |
| --- | --- | --- |
| **Source text** | Exact characters, comments, whitespace, line breaks, written names | Execution paths, resolved types, interprocedural value flows |
| **Tokens** | Keyword, identifier, literal, operator, and separator boundaries | Syntax tree, name-to-declaration links, variable values across branches |
| **CST / AST** | Expression/statement structure, operators, parent–child relations | Certain formatting details, comments, or redundant parentheses if omitted by AST |
| **Semantic AST / IR** | Referenced declarations, types, normalized operations | Certain original syntax and reverse mappings back to text spans |
| **CFG / SSA** | Blocks, branch edges, variable def–use flows | Code layout, loop syntax form, source variable names in some implementations |
| **Java bytecode** | JVM instructions, calls, JVM-level types, compiled control flow | Comments, whitespace, some local names, and source-level type details |
| **Abstract state** | Properties needed by rules: nullable, tainted, numeric intervals | Exact concrete values or correlations outside the abstract domain |
| **Finding / report** | Which rule triggered on what, chosen location and evidence | Full internal reasoning trace and every possible state |

**CST** (*concrete syntax tree*) usually preserves more syntactic detail than **AST** (*abstract syntax tree*), though exact terminology varies by library. **IR** (*intermediate representation*) is a general term for an intermediate form used for analysis or code transformation.

## 3. Running example: one method, many views

Consider this Java code:

~~~java
class Names {
    // Use a default name if caller passes none.
    static String normalize(String raw) {
        String name = raw;
        if (name == null) {
            name = "guest";
        }
        return name.trim();
    }
}
~~~

**Intended behavior:** if `raw` is `null`, `name` becomes `"guest"`; otherwise `name` keeps the input value. After the `if`, `name` is non-null on every normal execution path and `trim()` can be called safely.

### 3.1. From source to tokens: recognizing text, not yet behavior

The line:

~~~java
if (name == null) {
~~~

can be split by a lexer into:

~~~text
KEYWORD(if)  (  IDENTIFIER(name)  OPERATOR(==)
NULL_LITERAL(null)  )  {
~~~

Information **preserved** includes token order and text `name`, `==`, `null` if token objects store lexemes. Information **that may be dropped** includes whitespace and comments. An IDE-oriented lexer may keep them as *trivia*, hidden tokens, or companion source data.

A token stream alone cannot tell which local variable `name` refers to or whether the `if` branch ensures non-null before `trim()`.

### 3.2. From tokens to AST: keeping structure, dropping surface details

A simplified AST for the method body:

~~~text
Method normalize(raw: String): String
├─ VariableDeclaration(name: String, initializer: raw)
├─ IfStatement
│  ├─ Condition: Equal(name, null)
│  └─ Then: Assign(name, "guest")
└─ Return
   └─ Call(receiver: name, method: trim, arguments: [])
~~~

The AST clarifies that `name == null` is a **comparison expression**, while `name.trim()` is a **method invocation**. If an AST stores only these nodes, the comment explaining intent, spacing, and line breaks no longer reside in the tree. Those details can still be retained in a parallel token table or source file.

**New information:** the parser combined tokens into statements and expressions according to Java grammar. However, the syntax tree alone does not necessarily prove which method `trim` resolves to; that requires type and member resolution.

### 3.3. After name and type resolution: adding semantic links

With an appropriate classpath and type info, a tool can establish:

- `raw` is a `java.lang.String` parameter; `name` is a local variable of type `String`.
- Both writes and reads of `name` point to the **same local variable declaration**.
- `name.trim()` invokes `String.trim()`; the receiver is variable `name`.
- The `name == null` branch tests the nullness of the exact variable used in the `return` statement.

This information is **added** relative to raw tokens/syntactic AST. Missing libraries, types, Java versions, or framework models can degrade name/type resolution accuracy, directly affecting analysis rules.

### 3.4. From structure to CFG: shifting view from blocks of statements to execution paths

~~~mermaid
flowchart TD
    A["name = raw"] --> B{"name == null?"}
    B -->|True| C["name = \"guest\""]
    B -->|False| D["Keep name"]
    C --> E["Merge branches"]
    D --> E
    E --> F["return name.trim()"]
~~~

The control-flow graph (**CFG**) preserves possible execution paths across blocks. Here, both edges from the condition reach `trim()`, yet the true branch includes assigning `"guest"`.

A CFG does not have to preserve the syntactic form of `if`, braces, or comments. Valid transformations can yield equivalent CFGs from two differently written sources; without AST/source mappings, inspecting only the CFG makes it hard to recover exact original text.

The CFG **does not by itself conclude** the receiver of `trim()` is non-null: reaching that conclusion requires combining paths with value information.

### 3.5. SSA form: clarifying defined and used values

In **Static Single Assignment** (SSA), each versioned variable name is assigned once. An *illustrative* form for the example:

~~~text
name_0 = raw
if (name_0 == null) goto THEN else ELSE

THEN:
    name_1 = "guest"
    goto JOIN

ELSE:
    goto JOIN

JOIN:
    name_2 = phi(name_1 from THEN, name_0 from ELSE)
    result_0 = call String.trim(receiver = name_2)
    return result_0
~~~

`phi` selects the value corresponding to **the control edge taken**, not a Java method call or JVM instruction in source. SSA clarifies the provenance of `name_2` after branching and makes many data-flow algorithms easier to run.

**Preserved:** relationships among value versions, branches, and calls. **Changed:** one source variable `name` becomes multiple versioned names; source syntax structure is no longer intact. Names `name_0`, `name_1`, `name_2` are hypothetical symbols, not necessarily names appearing in actual tools.

### 3.6. From CFG/SSA to abstract states: keeping only what the rule needs

A nullness analyzer may use the domain:

- `NULL`: definitely null.
- `NON_NULL`: definitely non-null.
- `MAYBE_NULL`: may be null or non-null.

Tracking `name`:

| Position | Inferable nullness info |
| --- | --- |
| After `name = raw` | `MAYBE_NULL` absent a non-null contract on `raw` |
| Entering `name == null` true branch | `NULL` |
| After `name = "guest"` in true branch | `NON_NULL` |
| Entering false branch | `NON_NULL` because condition failed |
| At branch merge point | `NON_NULL` since both incoming paths are non-null |
| At `name.trim()` call | `NON_NULL`, no null dereference risk under these assumptions |

The analyzer does not need to know whether the exact input string is `"Alice"` or `"Bob"` to prove the final condition. That is the strength of **abstraction**: many concrete values are represented by one state tailored to the checking goal. Conversely, if checking a specific content pattern is required, keeping nullness alone is insufficient.

## 4. Compiling to bytecode: preserving execution meaning, changing representation form

For the bytecode analysis path, `javac` (or another Java compiler) translates source code into `.class` files. The JVM executes **bytecode instructions**, not source statements directly. A conceptually equivalent instruction sequence might look like:

~~~text
aload_0               ; load raw, assuming a static method
astore_1              ; store into local slot for name
aload_1
ifnonnull L_join      ; if name is non-null, skip assignment branch
ldc "guest"
astore_1
L_join:
aload_1
invokevirtual java/lang/String.trim:()Ljava/lang/String;
areturn
~~~

This is an **instruction-level illustration**, not a promise of exact ordering, offsets, or label naming from a specific compiler version. Compilers may organize branches and local slots differently while preserving equivalent behavior.

### Information usually preserved in `.class`

- Class names, method names, method descriptors, and types needed for linking, bytecode verification, and execution.
- Constant pool, method calls, jump labels/offsets, exception tables, execution-related directives.
- Certain metadata such as annotations, generic signatures, parameter names, or debug info **if the corresponding attributes were emitted and retained**.

### Information usually omitted or transformed

- Comments and most source text layout.
- Direct boundaries between high-level syntactic constructs and JVM instructions: e.g., `if`, `for`, `switch`, lambdas, or resource handling may be lowered into instruction patterns, synthetic methods, and control branches.
- Some local variable names and line positions if matching debug attributes are absent; a slot like `1` does not by itself reveal the source name `name`.
- Generic type info at the runtime descriptor level due to **type erasure**. For instance, parameter `List<String>` uses an erased descriptor; the `Signature` attribute can retain generic info for tools to read, though you should not assume every `.class` contains enough.
- Execution-irrelevant details: literal formatting (`16` vs `0x10`), redundant parentheses, indentation.

A `.class` file may contain `LineNumberTable`, `LocalVariableTable`, `LocalVariableTypeTable`, `Signature`, and other attributes. **Their presence depends on the compiler, build flags, and artifact processing**, so never conclude either "bytecode always has complete source names and locations" or "bytecode never has source metadata."

Note: the claim "compilation preserves behavior" assumes valid source code, spec-compliant compiler rules, and observable behavior under the specification. Syntax lowering, injected checks, and optimizations can make bytecode look very different from source structure; differences like debug metadata are not considered primary business behavior.

### Reverse direction: why decompilation cannot recover exact source

Decompilers can infer an equivalent Java structure from bytecode, yet lack evidence to faithfully reconstruct comments, whitespace, stripped local variable names, or literal spellings. One program can have **many source spellings** yielding the same bytecode structure. Decompiled output is *reconstructed source*, not a verifiable copy of the original text.

## 5. Losing syntactic info differs from losing semantic info

Not every kind of "loss" is alike:

| Information category | Example | Practical impact |
| --- | --- | --- |
| **Surface** | Whitespace, comments, extra parentheses | May not affect execution, yet affects formatting, quick fixes, and explaining intent |
| **Source syntax** | `for` lowered into conditional jumps | Hard to restore original loop form when reporting errors |
| **Name bindings** | Name `name` becomes a local slot | Needs metadata or mappings to show readable names |
| **High-level types** | Generics erased in JVM descriptors | Rules needing `List<String>` may lack data without `Signature` or source |
| **Paths** | Merging branches when summarizing CFG | May fail to prove a condition holds on only one branch |
| **Value relations** | Tracking nullness alone, dropping link between `flag` and `input` | May generate overly conservative warnings |
| **Data provenance** | Keeping only "tainted" without storing propagation path | Warning may be right, yet hard to explain source → sink |
| **Source location** | Only bytecode offset remains | Warnings may fail to pinpoint exact Java line/column without a matching map |

A well-designed pipeline typically **retains companion metadata alongside the primary representation**: source spans, AST links, token kinds, SSA version tables, variable provenance, IR-to-source maps, etc. What is dropped from the computational representation *can* still be stored elsewhere for diagnostics.

## 6. Abstract analysis: trading granularity for scalability

Moving from CFG/SSA to an abstract domain is not like compilation. What must be kept is not necessarily detailed program behavior, but **properties sufficient to answer a question**.

For instance, a nullness domain does not tell two different strings apart:

~~~text
Concrete values: null, "guest", "Alice", "Bob", ...
                         |
                         v
Abstract nullness: NULL, NON_NULL, MAYBE_NULL
~~~

An interval-domain analyzer can map `x` to `[0, 100]` instead of storing every value from `0` to `100`. A **taint** analyzer may store only whether data has passed through an untrusted source.

### Why do false positives happen?

Consider:

~~~java
static int lengthIfPresent(String input) {
    boolean present = input != null;
    if (present) {
        return input.length();
    }
    return 0;
}
~~~

On the execution path calling `input.length()`, `input` is definitely non-null because `present` was directly assigned `input != null`. Yet a coarse analyzer tracking only independently:

~~~text
input   -> MAYBE_NULL
present -> TRUE_OR_FALSE
~~~

and **not retaining the relation** `present ⇔ (input != null)` might flag `length()` as an NPE risk. A sharper analyzer tracking relations or tracing back `present`'s definition rules out the failure path. This is an example of a **false positive due to an overly coarse model**; it is not proof the program has a bug.

### Why do false negatives happen?

A rule can miss bugs when data sources, dynamic calls, reflection, aliasing, libraries, exceptions, or interprocedural paths fall outside the modeled scope—or because the tool made unsuitable assumptions. Shrinking an abstract domain does **not automatically** produce false negatives: a sound, conservative analysis covering all cases may over-warn yet never miss bugs for the proved property. To assess miss risk, examine the **assumptions and guarantees** of the algorithm and the program scope it processes.

### Two dimensions of precision

- **More granular:** distinguishes branches, calling contexts, objects, or variable correlations; usually cuts false positives at higher memory and time cost.
- **More aggregated:** scales faster to large problems and stays conservative for certain properties; may emit more warnings requiring review.

Teams must choose an analysis level suited to cost and risk, rather than assuming a domain with more states is always optimal.

## 7. Source mapping and provenance: preserving explanations for readers

An analyzer is useful only if developers can match findings to the right code snippet. Conversions therefore typically store **source locations** and **provenance**:

~~~text
Source statement: return name.trim();      (Names.java:8)
                     |
                     v
AST: Call(receiver = name, trim)
                     |
                     v
IR: invoke String.trim(name_2)
                     |
                     v
Finding: receiver NON_NULL / no NPE warning
~~~

Line numbers above **are purely coordinate illustrations**; real lines may shift if code is inserted or reformatted.

Mechanisms for keeping traceability:

1. **Source spans:** store start/end offsets and line/column of nodes in original source; sometimes also source file and post-Unicode-escape coordinate translation.
2. **Mapping tables:** connect AST nodes to IR statements, CFG blocks, bytecode instructions, or SSA values.
3. **Data traces:** for taint analysis, store or reconstruct the `source → propagation → sink` path and involved components.
4. **Control evidence:** record branch conditions, calls, exception paths, or predecessors supporting the conclusion.
5. **Code generation info:** tie generated code locations back to their generating source if build/tools supply the map.

When a transformation merges multiple source expressions into one IR node, one source line may map to multiple instructions and vice versa. Warning coordinates therefore do not always have a one-to-one mapping to nodes. Without metadata, diagnostics might display only a method, file, or approximate location.

## 8. Applying this when reading security and code-quality warnings

Consider a hypothetical data flow:

~~~java
String id = request.getParameter("id");  // input data
String sql = "SELECT * FROM users WHERE id = '" + id + "'";
statement.executeQuery(sql);
~~~

- **Tokens/AST** recognize calls, variables, and string concatenation.
- **Type/call resolution** identifies the roles of `request.getParameter` and `executeQuery` in the analyzed environment.
- **Data flow/taint** labels `id` as untrusted data (if source rules recognize that API), tracks it across concatenation into `sql`, and onward to the sink.
- **Finding** should show the path `getParameter → id → sql → executeQuery`; analysis depends on active library models and source–sink rules.

If a representation or rule loses provenance, the tool might report only at `executeQuery` without a trace; if it does not recognize `getParameter` as a source, it may **miss** the risk. If a tool marks every string tainted without distinguishing parameterized queries, warnings may **over-report**.

The practical fix is parameterized queries like `PreparedStatement` instead of concatenating untrusted data into SQL syntax. **The mere presence of the token `PreparedStatement` is insufficient to confirm safety**: the tool also needs to understand the exact call and how parameters enter the query.

### Questions to ask when reviewing a finding

| Question | Why does it matter? |
| --- | --- |
| Does the tool read `.java` or `.class`? | Affects available syntax, generics, annotations, variable names, and source locations |
| Is the warning based on AST patterns or flow analysis? | Determines the strength of execution-path conclusions |
| Are framework and library models present? | Missing models easily cause wrong inferences or missed sources/sinks |
| Is there a concrete path or state trace? | Helps distinguish real risks from warnings due to merged states |
| Is source-mapping metadata sufficient? | Explains why a warning displays only a method or offset |
| Does build/CI context match the IDE? | Differences in classpath, JDK, compiler flags, rulesets, or artifacts can yield different findings |

## 9. Practice: identify what was preserved or lost

**Case A.** An AST stores only `BinaryExpression(+, 1, 2)` for both `1+2` and `1 + 2`. Can the **exact** source whitespace be reconstructed from this tree alone?

**Answer:** No. The AST preserves addition and operands, not spacing details. Source text, tokens with trivia, or extra position info are needed.

**Case B.** Bytecode analysis finds `invokevirtual java/lang/String.trim`. Does it definitely know the local variable name in source was `name`?

**Answer:** No. The JVM instruction reveals the call and receiver on the stack; source variable names survive only in debug metadata if emitted, preserved, and properly mapped.

**Case C.** Both incoming branches give a variable the state `NON_NULL`. What is the state after the merge point?

**Answer:** `NON_NULL`, assuming all paths reaching the merge point are covered with no other updates. A proper nullness analysis can prove a subsequent call does not dereference `null`.

**Case D.** A tool recognizes `List<String>` in source, yet reading the method descriptor in `.class` shows only `java.util.List`. Does that prove the compiler has a bug?

**Answer:** No. Type erasure in Java strips type arguments from JVM-level descriptors; generic details may still reside in the `Signature` attribute. Check which metadata exists before concluding.

**Case E.** An analyzer keeps only `input = MAYBE_NULL` and `present = TRUE_OR_FALSE`, even though `present` was computed from `input != null`. Where can a warning inside `if (present)` stem from?

**Answer:** The model lost the correlation between the two variables. Relational analysis, definition tracing, or path-sensitive analysis can provide stronger evidence.

## 10. Conclusion and guiding principles

Remember three layers:

1. **Source and syntactic representations** answer *what was written and in what structure*.
2. **Semantic and control/data representations** answer *what the program can do and along which paths values travel*.
3. **Abstract representations and findings** answer *which properties the tool has basis to check and which warnings developers must address*.

A good transformation **does not have to retain all information inside the primary model**. It must preserve properties relevant to the goal and retain essential source links so diagnostics remain explainable. Understanding what is preserved, lost, or added helps you evaluate Java warnings more accurately, recognize tool limits, and pick the right integration into IDEs, builds, and CI.
