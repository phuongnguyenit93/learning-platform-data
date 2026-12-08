# Core Terminology of Domain-Specific Languages (DSLs)

A Domain-Specific Language (DSL) is a language designed to describe a class of problems or tasks within a specific field. Rather than providing vast numbers of constructs to solve every kind of problem, a DSL focuses on the concepts, rules, and operations that practitioners in that field routinely use.

Familiar examples include SQL for querying data, CSS for describing interface styling, regular expressions for describing string patterns, and query languages in analytics systems. Each language has its own expressive scope, vocabulary, and rules.

To understand DSLs, one must grasp the terms describing the **problem domain**, **writing rules**, **meaning**, **program processing**, and the **relationship between a DSL and other programming languages**. These terms are interconnected: the problem domain determines what the language must express; syntax governs how it is written; semantics governs what it means; and the processor turns that description into actions or results.

## 1. Domain – Problem Domain

A **domain** is the field or problem area that a DSL targets. A domain can be a business field such as banking, insurance, and logistics; or a technical activity such as database querying, network routing, build configuration, and testing.

A domain typically includes:

- **Entities / Objects:** the things being described or processed, such as orders, customers, data tables, or routes.
- **Attributes / Properties:** information about an object, such as order value, shipping status, or a column's data type.
- **Rules:** conditions and constraints governing objects, such as applying a discount only when an order total exceeds a threshold.
- **Operations:** actions users need to perform, such as filtering, sorting, calculating, routing, or deploying.
- **Specialized concepts:** terminology that people in the domain use to communicate with one another.

The clearer the domain boundaries, the easier it is to give the DSL a consistent design. If a DSL tries to cover too many kinds of problems, it can drift toward a general-purpose programming language and lose the benefits of specialization.

### Domain Model

A **domain model** is a conceptual model describing the important objects in the domain, their attributes, relationships, and rules among them. It serves as the foundation for deciding which keywords, expressions, and structures the DSL needs.

For example, in the order-pricing domain, a domain model might include:

- `Order`: an order.
- `Customer`: a customer.
- `total`: total order value.
- `customer.level`: customer tier.
- `discount`: discount amount or rate.
- Rule: member customers receive a discount if the order reaches a certain threshold.

A good DSL reflects the domain model through concepts that users understand. If the domain model is unclear, the language easily ends up with overlapping keywords, conflicting rules, or awkward structures.

### Domain Expert

A **domain expert** is someone who deeply understands the business or field that the DSL serves. They may not be programmers, yet they know the terminology, exceptions, rules, and real-world scenarios.

DSL designers need to collaborate with domain experts to determine:

1. What do users commonly need to express?
2. Which concepts have clear meaning in the field?
3. Which rules always hold true, and which depend on context?
4. Do users need to read, write, or merely configure descriptions?

Involving domain experts helps the DSL express real-world problems rather than merely mirroring internal software organization.

## 2. DSL vs. General-Purpose Language

A **General-Purpose Language (GPL)** is a programming language designed to solve many types of problems. Java, Python, C#, and JavaScript are common examples.

A DSL focuses on one domain; a GPL provides broader expressive power. This difference lies in design goals, not merely program length or keyword count.

| Aspect | DSL | GPL |
|---|---|---|
| Scope | One domain or narrow group of tasks | Many types of problems |
| Vocabulary | Close to domain concepts | General programming concepts |
| Constructs | Optimized for specific tasks | Flexible for many solution approaches |
| Target users | Can include domain experts and developers | Usually software developers |
| Reusability | Strong within the domain | Broad across many domains |
| Trade-offs | Limited expressiveness outside the domain | May require more code to describe a specialized task |

For example, an SQL statement:

```sql
SELECT name, price
FROM Product
WHERE price > 100;
```

directly expresses a data query. If writing the same operation in a GPL, a developer might have to call APIs, iterate over a dataset, and build filter conditions manually. SQL is more concise in the data-querying domain because its syntax and semantics were designed for that job.

A DSL does not have to be simple or intended solely for non-programmers. A DSL can still include data types, nested expressions, scoping rules, and complex extension mechanisms.

### DSL, API, and Configuration Language

These three concepts are related but not synonymous:

- **API (Application Programming Interface):** a set of interfaces other programs can invoke. An API can be exposed through functions, classes, methods, or protocols.
- **Configuration language:** a way of declaring values and options to adjust system behavior. JSON, YAML, and TOML are commonly used for this purpose.
- **DSL:** a language whose concepts and rules are organized around a specific domain.

A configuration file may contain only key-value pairs. When it acquires specialized structure, expressions, and semantics to describe rules in a domain, it can act like a DSL. Similarly, an API whose calls are designed into an expressive syntax close to natural language can form an internal DSL.

## 3. Vocabulary – DSL Vocabulary

**Vocabulary** is the set of words, symbols, and names users can write in a DSL. The vocabulary should reflect the specialized language of the domain.

For example, a pricing-policy DSL might use words such as:

- `product`, `customer`, `order`
- `when`, `otherwise`
- `discount`, `tax`, `shipping`
- `eligible`, `greaterThan`, `between`

Vocabulary can include:

- **Keyword:** a word with special meaning defined by the language, such as `SELECT`, `FROM`, and `WHERE` in SQL.
- **Identifier:** a name chosen by the writer for a variable, rule, field, or object, depending on the DSL's rules.
- **Literal:** a value written directly, such as the number `100`, string `"active"`, or Boolean value `true`.
- **Operator:** a symbol or word representing an arithmetic or comparison operation, such as `+`, `>=`, `AND`.
- **Delimiter:** parentheses, commas, semicolons, or braces used to group and separate constructs.

A DSL must clearly establish which words are keywords, which names users define themselves, and which symbols carry special meaning. This helps writers avoid confusion and helps processors parse text consistently.

## 4. Syntax

**Syntax** is the set of rules defining how an expression or program must be written to be considered formally valid.

Syntax answers the question: *Is this construct written according to the language's formal rules?* Syntax alone does not answer whether the construct has valid business meaning or produces the expected result.

For example:

```sql
SELECT name
FROM Customer
WHERE active = true;
```

is a query with familiar SQL structure. Writing `SELECT FROM WHERE name Customer` might use valid words, yet the arrangement does not follow syntax.

### Grammar

**Grammar** is the formal description of syntactic rules. A grammar specifies which components can appear and how they combine.

A simple grammar rule can be written in EBNF notation as follows:

```ebnf
query       = select_clause, from_clause, [where_clause] ;
select_clause = "SELECT", column_list ;
from_clause   = "FROM", identifier ;
where_clause  = "WHERE", condition ;
column_list   = identifier, {",", identifier} ;
condition     = identifier, comparison, literal ;
comparison    = "=" | ">" | "<" | ">=" | "<=" ;
```

This is a simplified illustrative grammar, not a complete SQL specification. It shows that a query consists of a select clause, a source clause, and an optional condition clause.

In grammar notation:

- **Terminal symbol:** a symbol or word appearing directly in text, such as `SELECT` or `=`.
- **Non-terminal symbol:** a name representing a construct that can be expanded by another rule, such as `query` or `condition`.
- **Production rule:** a rule describing how a non-terminal symbol expands into other components.
- **Optional element:** a part that may appear or be omitted, often denoted by square brackets in EBNF.
- **Repetition:** a part that may appear zero or more times, often denoted by curly braces in EBNF.

### Lexical Syntax and Grammatical Syntax

The parsing process usually separates two levels:

- **Lexical analysis:** groups characters into tokens, such as recognizing `SELECT` as a keyword, `Customer` as an identifier, and `100` as a number.
- **Syntactic analysis:** checks how tokens combine according to the grammar, such as verifying a query has `SELECT` and `FROM` clauses in the proper order.

Thanks to this separation, errors like invalid characters can be caught at the lexical step, while missing clauses or misordered components can be caught at the syntactic step.

## 5. Concrete Syntax and Abstract Syntax

**Concrete syntax** describes how users write programs, including keywords, punctuation, delimiters, and formatting.

**Abstract syntax** describes the meaningful structure of a program after discarding many presentation details. This structure is usually represented as a tree.

For example, the following two expressions may be formatted differently yet share the same structure:

```text
price >= 100
```

```text
price>=100
```

If whitespace carries no meaning in that DSL, both produce the same abstract structure.

### Token

A **token** is a small syntactic unit recognized by the lexical analyzer. A token typically carries a type and its associated text value.

For the expression `price >= 100`, an illustrative token sequence is:

| Text | Token Type |
|---|---|
| `price` | Identifier |
| `>=` | Comparison operator |
| `100` | Numeric literal |

Tokens are the output of lexical analysis; they do not yet convey the full relationships among components.

### Parse Tree

A **parse tree** is a tree showing how a token sequence is derived from grammar rules. This tree usually retains extensive detail about syntactic structure.

### Abstract Syntax Tree (AST)

An **AST** is a tree representation of program structure at the conceptual level. Each node represents a component such as a comparison, function call, declaration, or value.

For `price >= 100`, the AST can be simplified as:

```text
        GreaterThanOrEqual
           /          \
      Identifier     Number
        "price"       100
```

The AST typically serves as input for semantic checking, optimization, interpretation, or code generation. It enables the processor to work with meaningful structures rather than re-parsing character strings at every step.

## 6. Semantics

**Semantics** is the defined meaning and behavior for a valid language construct. If syntax answers "how is it written?", semantics answers "what does this construct mean and what must the system do?"

For example, the expression:

```text
order.total >= 1000000
```

may be syntactically valid. To determine semantics, the DSL must also specify:

- Which object `order` refers to and whether it exists in the current context?
- Is `total` a numeric property of `order`?
- In which currency unit does `>=` compare?
- If `order.total` has no value, how is the condition handled?

A construct can be syntactically valid yet semantically invalid. For instance, referencing a non-existent field `unknownField` may parse successfully but be rejected during semantic checking.

### Static Semantics and Dynamic Semantics

- **Static semantics:** rules that can be checked before execution, such as whether an identifier is declared, whether data types are compatible, and whether a function receives the right number of arguments.
- **Dynamic semantics:** specifies what happens when the program executes, such as how expressions are computed, how conditions are applied, and what values are returned.

This distinction helps determine which errors should be caught early and which behaviors can only be known when running with actual data.

## 7. Parser, Interpreter, and Compiler

These terms refer to components or programs that process a DSL. They can be organized differently depending on the architecture.

### Parser

A **parser** takes token input and checks structure against the grammar. A parser usually builds a parse tree or an AST. In some systems, lexical analysis is integrated or tightly coupled with the parser.

A parser answers questions about structure. It does not necessarily execute the meaning of the program.

### Interpreter

An **interpreter** directly interprets DSL structures to carry out the defined behavior. For example, an interpreter can traverse the AST of pricing rules, evaluate conditions, and calculate a discount rate.

A common advantage is being able to execute descriptions without generating a standalone program file. However, performance, debuggability, and state management depend on the interpreter's design.

### Compiler

A **compiler** translates a DSL program from its source form or intermediate representation into another form for execution or further processing. Compilation targets can be machine code, bytecode, code in another language, or an intermediate representation.

A compiler typically performs steps such as parsing, semantic checking, AST transformation, and code generation. Not every compiler has the same number of steps or the same kind of output.

### Code Generation

**Code generation** is the step of producing target code from an AST or intermediate representation. For instance, a validation-rule DSL might be translated into Java code, SQL, or a custom executable format.

### Runtime

A **runtime** is the environment providing services needed while a program runs, such as data access, built-in function calls, state management, or operations in the target system.

A DSL may need its own runtime if its statements depend on domain services. Another DSL might compile to an existing platform and use that platform's runtime.

### Illustrative Processing Flow

```mermaid
flowchart TD
    A["DSL Text"] --> B["Lexical Analysis"]
    B --> C["Token Stream"]
    C --> D["Parser"]
    D --> E["AST"]
    E --> F["Semantic Analysis"]
    F --> G{"Valid?"}
    G -- "No" --> H["Error Message"]
    G -- "Yes" --> I{"Processing Mode"}
    I -- "Interpret" --> J["Interpreter"]
    I -- "Compile" --> K["Compiler / Code Generation"]
    J --> L["Runtime and Result"]
    K --> L
```

The diagram is a general model. A real system may combine, iterate, or reorder certain steps.

## 8. Type System

A **type system** is a set of rules classifying values and determining which operations may be performed on them. A type system helps prevent inappropriate uses of data.

For example, if `order.total` is numeric, comparing it with `1000000` can be valid. If `order.total` is a date value, that comparison may make no sense under the DSL's rules.

Related terms:

- **Type:** classification of values, such as Integer, Decimal, String, Boolean, or Date.
- **Type checking:** the process of verifying whether operations and arguments match specified types.
- **Type error:** an error that occurs when using a value of an unexpected type.
- **Type inference:** a mechanism that determines types from context without requiring explicit declarations everywhere.
- **Static typing:** type checking performed primarily before execution.
- **Dynamic typing:** some type decisions or checks performed at runtime.

A DSL does not require a complex type system. A small configuration DSL might support only strings, numbers, and Booleans; a data-analytics DSL might require table, column, set, and time types.

## 9. Scope, Binding, and Evaluation

These three terms help explain how names in a DSL are resolved and how expressions produce values.

### Scope

**Scope** is the region in a program where a name or declaration is valid. For example, a variable declared inside a rule block may only be usable within that block.

A DSL must define the scope of variables, aliases, parameters, and declared names. Otherwise, the same name could cause ambiguous interpretations across different parts of a program.

### Binding

**Binding** is associating a name with the entity it represents, such as a variable with a value, a function name with a function definition, or a field name with a data attribute.

For example, in `customer.level`, the processor must determine which object `customer` points to and which attribute `level` refers to on that object.

### Evaluation

**Evaluation** is the process of computing an expression's value according to the DSL's semantics.

For example, if `order.total = 1200000`, the expression `order.total >= 1000000` evaluates to `true`. If the DSL supports logical operators, a larger expression can combine multiple conditions to reach a decision.

## 10. Embedded DSLs and External DSLs

Two common ways of building a DSL are embedding the DSL in a host language or designing the DSL as an independent language.

### Embedded DSL (Internal DSL)

An **Embedded DSL**, also called an **Internal DSL**, is expressed using the syntax and capabilities of a *host language*. Designers leverage the host language's syntax, type system, libraries, and tooling to create a writing style close to the domain language.

For example, a Kotlin DSL can use lambdas with receivers and extension functions to create declarative constructs. Gradle Kotlin DSL is an example of describing build configurations using Kotlin syntax.

Advantages:

- Leverages the host language's existing compiler, IDE, type system, and tooling.
- Easy to combine with existing application code and libraries.
- Can reduce the cost of building a custom parser.

Limitations:

- Syntax is constrained by the host language.
- Users usually need to know at least part of the host language.
- Error messages sometimes reflect host-language details rather than domain concepts.

### External DSL

An **External DSL** has its own syntax and rules, processed by a parser, interpreter, or compiler built for that language.

SQL and regular expressions are familiar examples of languages with their own syntax. An application can store an SQL statement or regular expression as text and pass it to the corresponding processor.

Advantages:

- Can design syntax tailored to the domain and target users.
- Better control over grammar, error messages, and specialized tooling.
- Separates the specification language from the application's implementation language.

Limitations:

- Requires building or integrating a parser and supporting tools.
- Must define, document, and maintain both syntax and semantics.
- Integrating with application code requires clear interfaces.

| Criterion | Embedded DSL | External DSL |
|---|---|---|
| Syntax | Based on host language | Has its own syntax |
| Parser | Usually uses the host language's parser | Usually needs a dedicated parser or specialized tool |
| Integration | Direct with host code | Through a processor or integration interface |
| Tooling | Leverages host tooling | May require dedicated tooling |
| Suitable when | Users accept the host language and deep integration is needed | Independent, domain-close syntax is needed or aimed at a separate user group |

## 11. Composition and Abstraction

### Composition

**Composition** is the ability to combine smaller components to form larger expressions or descriptions. For example, two conditions can be combined with `AND` or `OR`; multiple rules can be combined into a policy.

Composability enables a DSL to express complex scenarios while still reusing basic components. However, the language must clearly specify operator precedence, expression grouping, and conflict handling.

### Abstraction

**Abstraction** is hiding implementation details and providing concepts at a level suited to the user. For example, someone writing a pricing policy only needs to describe conditions and discount rates; they do not need to know how the system queries the database or updates transactions.

A DSL with good abstraction lets users focus on domain intent. With too little abstraction, users must deal with many technical details. With too much, they may lose control over necessary edge cases.

## 12. End-to-End Example: Discount Rules DSL

Suppose a sales system needs to allow business staff to describe discount rules. We design an illustrative DSL:

```text
rule "member-discount" {
    when order.total >= 1000000
    then discount = 10%
}
```

This is a hypothetical syntax for learning terminology, not a language with a real parser.

We can analyze the example using the concepts learned:

1. **Domain:** managing discount policies for orders.
2. **Domain model:** includes `Order`, `total`, and `discount`.
3. **Vocabulary:** `rule`, `when`, `then`, `order`, `total`, `discount`.
4. **Syntax:** a rule has a name, a condition after `when`, and an action after `then`.
5. **Grammar:** specifies the placement of the rule name, condition block, and action block.
6. **Tokens:** keywords, identifiers, numbers, comparison operators, braces, and the percent sign.
7. **AST:** could consist of a `Rule` node, a `GreaterThanOrEqual` condition node, and an `AssignDiscount` action node.
8. **Semantics:** if the order total meets the threshold, the system applies a 10% discount; otherwise, the rule does not trigger.
9. **Type checking:** `order.total` must have an appropriate numeric type; `discount` must accept a valid percentage value.
10. **Interpreter:** reads the AST, retrieves the order total, evaluates the condition, and produces the applied discount result.

This example shows how a DSL turns a business rule into a structured description. As a result, users can change the threshold or discount rate by editing the description instead of directly modifying application algorithms. The system must still validate inputs and clearly define how to handle cases such as orders missing a total or multiple rules applying simultaneously.

## 13. Quick Terminology Reference Table

| Term | Core Meaning | Question to Answer |
|---|---|---|
| Domain | The problem area the DSL serves | What kind of work does the language solve? |
| Domain model | Conceptual model of the domain | What objects, attributes, and rules exist? |
| Domain expert | Person versed in the domain | What are the real rules and exact terms? |
| Vocabulary | Set of words and symbols of the DSL | What names can users write? |
| Syntax | Formal rules of how to write | Is this structure valid? |
| Grammar | Formal specification of syntax rules | How are components combined? |
| Token | Unit recognized from text | What category does this character sequence belong to? |
| Parse tree | Tree showing derivation by grammar | By which rules was the token sequence formed? |
| AST | Tree representing abstract structure | What meaningful components make up the program? |
| Semantics | Meaning and behavior of constructs | What does this valid construct do? |
| Type system | Rules for classifying and using values | Are operations and data compatible? |
| Scope | Effective range of a name | Where can this name be used? |
| Binding | Linking a name to an object or value | What does this name represent? |
| Evaluation | Computing an expression's value | What result does the expression yield? |
| Parser | Structural analyzer | Does the input conform to the grammar? |
| Interpreter | Direct evaluator and executor | What needs to be done per the DSL structure? |
| Compiler | Program translator | What form is the DSL translated into? |
| Code generation | Generating target code | What code or representation is produced? |
| Runtime | Execution environment | What services does the program need when running? |
| Embedded DSL | DSL based on host language syntax | How far can it leverage the host language? |
| External DSL | DSL with its own syntax | What dedicated parser and tooling are needed? |
| Composition | Combining components | How do small expressions form larger descriptions? |
| Abstraction | Hiding implementation details | What intent should users focus on? |

## 14. Common Misconceptions

**Confusing syntax with semantics.** An expression can be written according to formal rules yet still reference a non-existent field or produce invalid behavior. Syntax checks form; semantics defines interpretation and behavior.

**Assuming a DSL is always a simple language.** A DSL focuses on a narrow domain, but that domain can have complex rules. A DSL might need a type system, scoping, error checking, and optimization.

**Assuming every configuration file is a DSL.** A configuration file is just configuration data if it lacks significant domain-specific language and semantics. A configuration format with expressions and domain rules can evolve into a DSL.

**Assuming a DSL must have its own compiler.** A DSL can be interpreted, translated into API calls, compiled to another language, or processed by a rule engine. The choice depends on goals and deployment environment.

**Assuming Embedded DSLs and External DSLs differ only by file extension.** The main difference is whether the DSL builds on a host language's syntax or has independent syntax. File extensions do not determine that nature.

## 15. How to Apply These Terms When Analyzing a DSL

When encountering a new DSL, you can analyze it in the following order:

1. Identify the **domain** and target user group.
2. List the **domain model**: objects, attributes, relationships, and rules.
3. Gather the **vocabulary** from documentation and domain experts' terminology.
4. Read examples to recognize **syntax** and infer **grammar** rules.
5. Determine how text is converted into **tokens**, a parse tree, or an **AST**.
6. Learn the **semantics**: what meaning and behavior does each valid construct have?
7. Inspect the **type** system, **scope**, and binding mechanism if supported by the DSL.
8. Determine whether the DSL is **embedded** or **external**.
9. Identify the processing components: **parser**, **interpreter**, **compiler**, code generation, and **runtime**.
10. Try one valid example, one syntactically invalid example, and one syntactically valid but semantically invalid example to understand the language's boundaries.

## 16. Self-Check Questions

1. What is a DSL's domain? Give one example of a business domain and one example of a technical domain.
2. Why should a DSL reflect the domain model and vocabulary of its users?
3. Distinguish syntax and semantics using an example of an expression that is syntactically valid yet semantically invalid.
4. What role does a grammar play in defining valid structures?
5. How do a token, a parse tree, and an AST differ?
6. What tasks do a parser, an interpreter, and a compiler handle?
7. What kinds of errors can a type system catch before a program runs?
8. How does an Embedded DSL differ from an External DSL?
9. Why can a configuration language be considered a DSL in some cases but not in all cases?
10. Using the discount DSL example above, identify the domain, vocabulary, condition, action, and rule semantics.

When able to answer these questions, learners can read a DSL description and determine which domain it addresses, which rules govern how constructs are written, what those constructs mean, and how the system processes them.
