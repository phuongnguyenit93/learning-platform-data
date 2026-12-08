# What is an External DSL?

In Domain-Specific Language (*DSL*) design, there are two common ways to create syntax for users: embedding domain expressions inside an existing programming language (*internal or embedded DSL*), or building a language with its own syntax (*external DSL*). This lesson focuses on **external DSLs**: the concept, how to recognize them, processing architecture, how to integrate them into applications, and the trade-offs when choosing one.

An external DSL lets users describe a task using notation and rules designed specifically for the domain. For example, a data specialist writes SQL queries, an administrator declares infrastructure configuration with HCL, or a policy manager describes conditions in a rule language. An application or specialized tool reads that description and translates it into appropriate actions.

## 1. Definition of an External DSL

An **External DSL** is a domain-specific language whose syntax and expression rules are defined independently of the syntax of a host programming language (*host language*). Users write descriptions in that language; a dedicated processor or supporting tool parses and interprets, executes, or transforms the content.

An external DSL typically has the following characteristics:

- **Dedicated syntax:** has its own set of keywords, constructs, delimiters, or symbols.
- **Defined grammar:** specifies which constructs are considered valid.
- **Domain semantics:** specifies what each construct expresses and what behavior it produces.
- **Suitable processor:** has a parser, interpreter, compiler, or engine that understands the language.
- **Interface-based integration:** the application passes text, files, or data models to the processor, then receives results or errors.

For example, SQL has its own query syntax such as `SELECT`, `FROM`, and `WHERE`. The author does not need to express queries using Java or Python loop statements. A database management system parses the SQL statement, checks structure and semantics, plans the query, and executes it.

An external DSL can be stored in files, entered in an editor, received via an API, or generated automatically. How it is stored does not determine whether it is an external DSL; the core point is that the language has independent expression rules and is processed as a separate language.

## 2. What Does “External” Mean?

The word **external** refers to the language and expression boundary, not necessarily to a physical location or where the program runs.

A DSL is considered external when the author uses a syntax with its own specification, rather than writing domain constructs in the syntax of the host language. For example, a Java application can read a `.policy` file, parse it with a parser written in Java, and execute the rules using the application's services. The description language is still an external DSL even though the parser and runtime live inside the same Java application.

Therefore, several misconceptions should be avoided:

- An external DSL does not mean the language must run on an external server.
- An external DSL does not necessarily have to be created by a third-party vendor.
- An external DSL is not required to be a standalone executable program.
- An external DSL does not necessarily need its own file extension.
- An external DSL does not have to be a text language; a visual language can also have independent syntax and semantics.

The distinguishing point lies in whether the user describes the problem in a domain language independent of the syntax of the application's implementation language.

## 3. Distinguishing External DSLs and Internal DSLs

An **Internal DSL**, also called an **embedded DSL**, leverages the syntax and features of a host language to create an expression style close to the domain. An external DSL has its own language and syntax rules, usually requiring a dedicated processor.

| Criterion | External DSL | Internal / Embedded DSL |
|---|---|---|
| Syntax | Has independent syntax | Based on host language syntax |
| Grammar | Defined for the DSL | Primarily governed by the host language |
| Parsing | Usually requires a dedicated parser or tool | Usually uses the host language's parser |
| Users | May only need to know domain concepts | Usually need to know host language syntax to some degree |
| Integration | Via parser, runtime, API, or intermediate model | Directly via host functions, classes, lambdas, and libraries |
| Tooling | May require a separate editor, formatter, and debugger | Can leverage the host's IDE and tooling |
| Syntax design capability | Higher degree of control | Constrained by the host language |

Example of an external rule description:

```text
policy "member-discount" {
    when order.total >= 1000000
    then discount = 10%
}
```

An internal DSL expression in Kotlin might look like this:

```kotlin
policy("member-discount") {
    whenCondition { order.total >= 1_000_000 }
    thenAction { discount = 10.percent }
}
```

Both examples describe the same business intent, but the writing style differs. The first example relies on the grammar of a hypothetical policy language. The second uses Kotlin expressions and functions provided by a library. Both are illustrative only, not the syntax of any specific framework.

External DSLs are often suitable when non-programmers need to read or edit descriptions, or when the domain requires an expression style markedly different from the host language. Internal DSLs are often advantageous when the primary users are programmers and direct integration with application code is needed.

## 4. How Do External DSLs Differ from Data Formats and Configuration Files?

A JSON, YAML, or TOML file can hold configuration, but not every configuration file is a DSL. Data formats primarily specify how data is represented and exchanged. A DSL also needs specialized concepts, structures, and semantics to describe work within a domain.

For example, a YAML file that merely declares an application name and network port may simply be configuration data:

```yaml
application:
  name: catalog
  port: 8080
```

An infrastructure configuration language may provide resource reference expressions, declaration blocks, dependency rules, and semantics for creating or modifying resources. In that case, it acts as an external DSL for the infrastructure management domain.

The following questions can help identify one:

1. Does the language have a specialized set of concepts and vocabulary for a domain?
2. Does it have its own syntax or structural rules?
3. Do those constructs have defined meanings and behaviors?
4. Is there a processor that understands those constructs to produce domain outcomes?

A data format can be used as the syntactic foundation for a DSL. The boundary does not depend on the file extension, but on its semantics and how it is used.

## 5. Common Forms of External DSLs

External DSLs do not have only one presentation form.

### 5.1. Textual DSLs

Users write keywords, expressions, and constructs according to a grammar. Familiar examples:

- **SQL:** describes data queries and manipulations.
- **Regular expressions:** describe patterns to match in strings.
- **CSS:** describes presentation rules for documents or user interfaces.
- **HCL:** describes infrastructure resources and configurations.
- **Specialized policy or workflow languages:** describe conditions, actions, and paths in a domain.

### 5.2. Declarative DSLs

Users describe the desired state or required relationships; the engine determines how to reach that state.

For example, an infrastructure resource description file may declare that a server must exist with certain properties. The processing tool compares the description against the current state and plans the changes.

### 5.3. Graphical DSLs

Users build models using nodes, edges, icons, or drag-and-drop blocks. The tool may store the model as a graph or transform it into an intermediate representation.

For example, a workflow designer may use Start, Task, Decision, and End blocks. Even though users do not write keywords directly, the tool still has to define which structures may be connected and what they mean at execution time.

### 5.4. Hybrid DSLs

A system can combine text files, expressions, tables, and visual interfaces. For example, users build a flow using a diagram and then enter conditional expressions inside each node. These forms can all be converted into a common internal model.

## 6. Processing Architecture of an External DSL

Because an external DSL has its own syntax, source text must be transformed into a representation that a machine can understand. A pipeline typically consists of the following steps:

1. Read source text.
2. Perform lexical analysis to produce tokens.
3. Parse according to the grammar to produce a parse tree or AST.
4. Check semantics and data types.
5. Transform the AST into an execution model or intermediate representation.
6. Interpret, compile, or pass requests to the domain engine.
7. Return results, error messages, and trace information.

Not every system separates every step into an independent component. A parser generator may combine the lexer and parser; an engine may check semantics while building the model; some DSLs only translate into configuration for another system.

### 6.1. Lexical Analysis

A **Lexer** reads a sequence of characters and groups them into units called **tokens**. A token typically has a type, a value, and a position in the source file.

For the expression:

```text
order.total >= 500000
```

a simple token sequence might be:

| Text | Token Type |
|---|---|
| `order` | Identifier |
| `.` | Member access |
| `total` | Identifier |
| `>=` | Comparison operator |
| `500000` | Numeric literal |

The lexer can skip whitespace or comments if the grammar specifies they do not affect structure. It also detects lexical errors such as unclosed string quotes, unsupported characters, or invalid literals.

### 6.2. Grammar – The Grammar of a DSL

A **Grammar** is a set of formal rules defining how tokens are combined into valid structures. The grammar helps the parser know whether a statement is in the right order, has all required parts, and has the right form.

An external DSL can use EBNF to describe its grammar. For example, the hypothetical policy language in this lesson could use abbreviated rules:

```ebnf
policy       = "policy", string, "{", rule, { rule }, "}" ;
rule         = "when", condition, "then", action ;
condition    = path, comparison, literal ;
path         = identifier, { ".", identifier } ;
comparison   = ">=" | "<=" | "==" | "!=" | ">" | "<" ;
action       = identifier, "=", literal ;
literal      = number | string | boolean ;
```

These rules illustrate only a small subset. They show:

- **Terminal:** words or symbols that appear literally, such as `policy`, `when`, and `>=`.
- **Non-terminal:** names representing structures, such as `policy`, `rule`, and `condition`.
- **Production rule:** a rule describing how a non-terminal is formed from terminals and other non-terminals.
- **Repetition:** a structure that may appear multiple times, denoted by curly braces in EBNF.
- **Optionality:** a structure that may or may not appear, usually denoted by square brackets in EBNF.

The grammar must be strict enough for the parser to analyze consistently, yet readable enough for domain users to learn and write.

### 6.3. Parsing

A **Parser** receives a stream of tokens and checks them against the grammar. If valid, the parser usually builds a parse tree or AST. If invalid, the parser returns a syntax error along with the location or offending construct.

For example, if the grammar requires each rule to have `when` and `then`, a snippet missing the action part after `then` will not be parsed as a complete rule.

There are many parsing techniques, such as recursive descent, LL, LR, and grammar-generated parsers. The choice depends on language complexity, grammar extensibility, and error-reporting requirements.

### 6.4. AST – Abstract Syntax Tree

An **Abstract Syntax Tree (AST)** represents the meaningful structure of a program as a tree. An AST usually omits formatting details such as whitespace and comments.

For example, the expression `order.total >= 500000` can be represented as follows:

```text
        GreaterThanOrEqual
           /          \
      Property       Number
       /   \          500000
    order  total
```

The AST allows subsequent steps to work with structured components. An interpreter can evaluate the comparison node; a compiler can transform that node into code or another representation.

### 6.5. Semantic Analysis

A statement can match the grammar and still be invalid in the domain. **Semantic analysis** checks the meaning and validity of the structure.

For example:

```text
order.unknownProperty >= 500000
```

This construct may be syntactically valid if the grammar allows property access. However, if the domain model has no `unknownProperty` attribute, the expression must be rejected during the semantic step.

Common checks include:

- Does the identifier or property exist?
- Are the data types on both sides of the comparison compatible?
- Is the action allowed in the current context?
- Are references within proper scope and permissions?
- Do values satisfy domain constraints?

### 6.6. Interpreter, Compiler, and Engine

After parsing and validation, the system must determine how to process the DSL.

- **Interpreter:** directly traverses the AST or internal model and performs the corresponding behavior.
- **Compiler:** translates the DSL into code or another representation, such as bytecode, SQL, Java code, or configuration for a runtime.
- **Domain engine:** receives the parsed model and executes specialized functionality, such as a query engine, workflow engine, or rule engine.

Processing approaches can be combined. A DSL can be compiled into an intermediate model and then handed over to a workflow engine for execution.

## 7. Syntactic and Semantic Analysis Must Be Separated

Syntax answers the question “is the structure written according to the rules?”. Semantics answers “what does that structure mean in the domain and is it allowed?”.

For example, consider a hypothetical policy language:

```text
policy "shipping" {
    when order.total >= "high"
    then freeShipping = true
}
```

If the grammar allows comparing a path to any literal, the expression can pass the parsing step. But if `order.total` has type Decimal while `"high"` is a String, semantic analysis will detect a type error.

| Situation | Appropriate Detection Step | Example |
|---|---|---|
| Missing closing brace | Parsing | Unterminated policy block |
| Invalid character | Lexical analysis | Symbol not in token set |
| Non-existent property | Semantic analysis | `order.unknown` |
| Type mismatch in comparison | Type checking | Decimal compared to String |
| Value exceeds business constraint | Domain validation | Discount percentage greater than limit |
| Error calling a service | Runtime | Shipping service does not respond |

Clearly separating error classes helps users fix the actual issue. Error messages should state the location, offending element, cause, and suggested fix when possible.

## 8. Integrating an External DSL into an Application

An external DSL usually does not perform every task on its own. It describes domain intent, while the application or engine provides data, services, and execution permissions.

A common integration approach:

1. The application receives a DSL file or string.
2. The parser transforms the content into an AST.
3. The semantic analyzer validates it against the existing domain model and schema.
4. The system creates an internal model or execution plan.
5. The runtime invokes permitted services.
6. Results and errors are returned to the application or user.

For example, a Java application can provide a parser for policy files, map identifiers in the DSL to domain objects, and use a rule engine to evaluate conditions. Java is the implementation language of the parser and runtime; users still write policies in the external DSL.

### Integration Interfaces

A DSL can connect to an application through several types of interfaces:

- **File interface:** the application reads files containing definitions.
- **API interface:** clients send DSL text or parsed models over an API.
- **Database interface:** DSL definitions are stored and versioned in a database.
- **Editor integration:** an IDE or web tool provides syntax highlighting, autocompletion, and error checking.
- **Runtime integration:** the engine receives the DSL model to execute or coordinate with domain services.

The interface should specify encoding, language version, input schema, size limits, access permissions, and error reporting format.

### Trust Boundaries and Permissions

An external DSL may be provided by business users or other systems. Therefore, the application should not assume all content is trustworthy by default.

Secure design requires:

- Allowing only operations and functions explicitly exposed to the DSL.
- Validating data and types before execution.
- Limiting execution time, memory, nesting depth, or step counts as appropriate.
- Checking permissions of the creator, editor, and executor of a definition.
- Avoiding direct execution of arbitrary code from the DSL as host-language code.
- Recording change history and execution results.

The goal is to let users describe domain work without unintentionally granting unrestricted access to the application or operating system.

## 9. Real-World Examples of External DSLs

The examples below show that external DSLs appear in many fields. They vary in complexity and execution style, but all provide specialized expression for a domain.

### 9.1. SQL – Data Query Domain

SQL lets users describe the data to retrieve and filter conditions using query syntax:

```sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

The author focuses on the dataset and query conditions. The database engine parses the SQL, validates tables and columns, determines data types, plans the query, and executes it against the data.

SQL can be sent from a Java or Python application as a string. Placing SQL inside host language code does not turn SQL syntax into Java or Python syntax; SQL remains a separate language with its own grammar and semantics.

### 9.2. Regular Expressions – String Pattern Matching Domain

A regular expression (regex) describes a text pattern using specialized symbols:

```regex
^[A-Z]{2}-[0-9]{6}$
```

The pattern above matches a string consisting of two uppercase letters, a hyphen, and six digits, requiring the entire string to match. The `^` and `$` symbols denote the start and end of the string; `{2}` and `{6}` denote repetition counts; `[A-Z]` and `[0-9]` denote character sets.

The regex engine interprets the pattern and applies it to the input string. Regexes are often passed as strings in a host language, but the pattern itself still follows the separate regex language.

### 9.3. CSS – UI Presentation Domain

CSS describes presentation rules for document elements:

```css
.card {
    display: grid;
    gap: 1rem;
    padding: 1rem;
}
```

Selectors identify target elements; declarations specify properties and values. The browser reads the stylesheet, parses it, builds a rule model, and applies the cascade and layout to render the page.

### 9.4. HCL – Infrastructure Description Domain

HCL (*HashiCorp Configuration Language*) is used to describe infrastructure configurations and resources. An abbreviated example:

```hcl
resource "example_server" "web" {
  name  = "catalog-web"
  size  = "small"
  image = "stable"
}
```

Users describe desired resources using blocks and attributes. The corresponding tool reads the configuration, checks references, compares against managed state, and plans changes. Specific syntax and semantics depend on the tool and provider in use.

### 9.5. Hypothetical Policy DSL

A commerce application might provide a DSL for business specialists to declare free-shipping conditions:

```text
policy "free-shipping" {
    when order.total >= 500000
    then shipping.fee = 0
}
```

The application needs to define the concepts `order`, `total`, `shipping`, and `fee`, along with their data types and applicability rules. The parser checks structure; the semantic analyzer verifies properties; the rule engine evaluates conditions on a specific order.

This is a hypothetical design example illustrating how to create an external DSL for a commerce domain, not an existing language.

## 10. Benefits of External DSLs

### 10.1. Expressions Close to the Domain

Keywords and constructs can reflect the terminology domain experts use. Readers focus on business rules or desired outcomes rather than implementation language details.

### 10.2. Separating Description from Implementation

A DSL definition can be stored independently of application source code. When business rules change, the team can update definitions through an appropriate management workflow without necessarily modifying core algorithms.

This separation must be designed carefully: the DSL still depends on data contracts, supported actions, and runtime versions.

### 10.3. Controlling Syntax and Semantics

The development team can decide which constructs are allowed, which data types exist, which expressions are supported, and which actions can be invoked. This provides a basis for validating descriptions before execution.

### 10.4. Ability to Restrict User Capabilities

A properly designed DSL exposes only the operations needed for the domain. Users can write rules or describe workflows without needing permission to execute every feature of the host language.

This restriction supports authorization and reduces error scope, though it does not automatically guarantee security. The runtime still must validate data and execution permissions.

### 10.5. Serving Multiple Tools

The same DSL definition can be read by an editor, validator, documentation generator, and runtime if those components share a grammar, semantics, or intermediate model. This keeps rules from being interpreted differently across tools.

### 10.6. Supporting Pre-Execution Checks and Analysis

Parsers and semantic analyzers can catch structural errors, non-existent references, incompatible types, or conflicting rules before a workflow or policy is applied to live data.

## 11. Costs and Limitations of External DSLs

### 11.1. Cost of Building the Processor

The team must define a grammar, build or integrate a lexer/parser, create an internal model, and handle semantics. For a DSL with many expressions, scopes, and data types, this effort can be substantial.

### 11.2. Maintaining a Tooling Ecosystem

A useful language typically needs editor support, syntax highlighting, a formatter, diagnostics, a debugger, documentation, and examples. With only a parser and no supporting tools, users may struggle to learn and fix errors.

### 11.3. Risks in Readability and Syntax Design

Syntax that resembles natural language too closely can be ambiguous; overly technical syntax can be hard for domain experts to use. A DSL must be consistent in keywords, ordering, delimiters, and expression composition.

### 11.4. Integration Cost

The DSL must connect to the domain model, data, APIs, permissions, and runtime. When the domain model changes, old DSL definitions may become invalid. The system needs appropriate error reporting, compatibility handling, and migration mechanisms.

### 11.5. Risk of Creating an Overly Large Language

If syntax is continually added to handle every special case, the DSL can grow nearly as complex as a GPL while lacking a mature ecosystem and tooling. Domain scope must be kept clear; new capabilities should arise from real needs and have consistent semantics.

### 11.6. Execution Risks

A DSL can trigger resource-intensive queries, long loops, or unintended operations if the runtime lacks limits. Resource limits, permissions, version control, and an audit trail commensurate with the impact of actions are required.

| Benefit | Accompanying Cost or Limitation |
|---|---|
| Syntax close to the domain | Must design and maintain a grammar |
| Separating definitions from application code | Requires a stable integration contract |
| Controlling expressive capability | Must build semantic validation |
| Users can write rules themselves | Requires good editor support, documentation, and error messages |
| Pre-execution validation possible | Must keep validator consistent with runtime |
| Limiting allowed operations | Runtime still must enforce permissions and resource limits |

## 12. When Should You Choose an External DSL?

An external DSL is appropriate when one or more of the following hold:

- Target users need to express rules in domain terminology and should not have to write code in the host language.
- The host language's syntax cannot clearly represent the domain structure.
- Definitions need to be stored, exchanged, reviewed, or versioned independently of the application.
- Multiple tools need to read the same definition under a unified grammar.
- The set of operations needs to be restricted so users can only describe what the domain allows.
- The language has a sufficiently stable lifecycle and usage demand to justify the cost of building tooling.

An external DSL may be unnecessary if there are only a few simple configuration options, all users are programmers, or a host-language library already expresses the domain clearly. In that case, an API or internal DSL can reduce development and maintenance costs.

### Decision Questions

| Question | If the Answer is “Yes” |
|---|---|
| Are primary users unfamiliar with the host language? | Consider independent syntax close to domain language |
| Is the domain structure very different from the host language structure? | Consider an external DSL |
| Do definitions need to be edited independently of application releases? | Consider storing and managing the DSL as a separate artifact |
| Do multiple tools need to understand the same description? | Consider a shared grammar and intermediate model |
| Does the language only consist of a few key–value pairs? | A configuration format may already suffice |
| Do only programmers use it and is library integration a priority? | An internal DSL may be more suitable |

No single choice fits every project. You must evaluate users, domain complexity, frequency of change, control capabilities, and maintenance costs throughout the lifecycle.

## 13. General Architecture of an External DSL System

An external DSL system can usually be divided into layers by responsibility. This separation allows changing syntax, domain models, or execution methods without making every component directly depend on the others.

```mermaid
flowchart TD
    A["DSL file or text"] --> B["Lexer and Parser"]
    B --> C["AST"]
    C --> D["Semantic Analyzer"]
    D --> E{"Valid?"}
    E -- "No" --> F["Diagnostics"]
    E -- "Yes" --> G["Domain Model or IR"]
    G --> H["Interpreter / Compiler"]
    H --> I["Domain Runtime / Engine"]
    I --> J["Execution Result"]
    F --> K["Editor or CLI"]
    J --> K
```

Main layers:

- **Source layer:** ingests DSL content, filename, encoding, and language version.
- **Front end:** lexer, parser, and semantic analyzer. This is the part that understands syntax and validates structure.
- **Intermediate representation (IR):** a standardized intermediate model of the DSL's meaning so downstream components do not need to depend directly on source text.
- **Back end:** interpreter, compiler, or adapter converting the model into target system operations.
- **Runtime:** provides the data, services, permissions, and resources required for execution.
- **Tooling:** editor, CLI, formatter, validator, debugger, documentation, and observability tools.

Not every DSL needs every layer. A small language can be converted by the parser directly into commands for an engine. A large DSL may need an IR to support multiple runtimes or multiple output types.

### Why Is an Intermediate Model Needed?

An IR (*Intermediate Representation*) is a structured representation sitting between DSL source code and execution. For example, a rule DSL can be converted into a list of conditions and actions; a workflow DSL can be converted into a graph of nodes and transitions.

An IR provides several benefits:

- Reduces coupling between the parser and runtime.
- Allows multiple syntactic sources to produce a single execution model.
- Supports optimization, static analysis, or documentation generation.
- Facilitates inspecting and displaying structure after parsing.
- Can support multiple backends without rewriting the parser.

The IR must preserve enough information to execute the semantics properly. Accidentally discarding source location or type information can make error reporting or explaining results difficult.

## 14. Steps for Designing an External DSL

DSL design should start from the problem and the users in the domain. Syntax is only one part of the design.

### Step 1: Identify Users and Goals

Clarify who will write, read, review, and execute the DSL. Are the users business experts, administrators, developers, or an automated configuration generator? What kind of work do they need to describe, and what level of control is needed?

### Step 2: Define Domain Boundaries

List objects, properties, events, actions, rules, and specialized concepts. Specify what lies within the DSL's scope and what belongs to the application or underlying system.

### Step 3: Build the Domain Model and Semantics

Define the meaning of each concept, data types, operations, naming scopes, and behavior. Address both normal cases and missing data, errors, and exceptions.

### Step 4: Choose the Form of Expression

Decide whether the DSL will use text, graphics, or a combination. If using text, choose consistent constructs: declarations, expressions, blocks, statements, or tables. The syntax should be clear enough for users to recognize structure without memorizing too many arbitrary conventions.

### Step 5: Specify the Grammar

Write the grammar and create sets of valid and invalid examples. The grammar needs to specify keywords, identifiers, literals, operators, precedence, delimiters, and nesting rules.

### Step 6: Build the Parser and Semantic Analyzer

The parser builds an AST or IR. The semantic analyzer checks identifiers, types, scopes, references, and domain constraints. Both parts must provide diagnostics detailed enough for authors to fix errors.

### Step 7: Build the Runtime or Compiler

Determine how descriptions are turned into outcomes: interpretation, compilation, calling an engine, or generating configuration. Clearly restrict the actions and permissions the DSL can use.

### Step 8: Build Supporting Tooling

Provide documentation, examples, syntax highlighting, auto-completion, a formatter, and a validator as appropriate. For widely used DSLs, supporting tooling is a key part of the language experience.

### Step 9: Manage Versioning and Compatibility

When grammar or semantics change, establish how old definitions are handled. You can use a version field, migration tools, deprecation warnings for constructs scheduled for removal, or support multiple runtime versions during a transition period.

### Step 10: Test with Real-World Scenarios

Test common descriptions, edge cases, invalid data, and error behavior. Domain experts should confirm that DSL outputs accurately reflect business rules.

## 15. Versioning an External DSL

A DSL is a contract between the definition author and the processor. When the language changes, both sides need a way to identify versions and understand which constructs are supported.

Common types of changes:

- **Additive changes:** adding new keywords, properties, or operations without breaking old definitions.
- **Semantic changes:** keeping syntax unchanged while changing how it is interpreted. This change can have major impact because old files still parse, yet produce different results.
- **Breaking changes:** removing keywords, altering required structures, or changing data types.
- **Deprecation:** marking a construct to be removed in a future version.

Some management principles:

1. Clearly define the DSL version or schema that a file uses.
2. Document grammar and semantic changes.
3. Run compatibility checks before executing old definitions.
4. Provide deprecation notices and a reasonable transition period.
5. If migration is needed, build conversion tools and let users preview changes.
6. Maintain traceability of which definition version produced an execution result.

In particular, never change semantics silently. An old policy re-executed in the future must exhibit predictable and explainable behavior.

## 16. Common Misconceptions

**Thinking an external DSL must run outside the application.** External describes syntax independent of the host language. The parser and runtime can reside directly inside the application using the DSL.

**Thinking an external DSL always requires a large compiler.** A DSL can be processed by a small parser, interpreter, rule engine, query engine, or configuration converter. The architecture depends on the goal.

**Thinking a file with a custom extension is automatically a DSL.** File extensions only help identify formats. A DSL needs domain vocabulary, structure, and semantics.

**Thinking JSON or YAML is always a DSL.** They are common data formats. A system may use them as the syntax for a DSL, but that depends on the structures and semantics defined by the system.

**Thinking external DSL users do not need technical understanding.** The syntax may be close to business concepts, but users still need to understand domain concepts, data, and the consequences of the rules they declare.

**Thinking the grammar is the entire language.** The grammar only defines formal structure. A language also needs semantics, types, scopes, runtime behavior, and error rules.

**Thinking a DSL is completely independent of the application.** A DSL still depends on the domain model, actions, data, and runtime provided by the application. It is independent in syntax, not necessarily independent of the execution environment.

## 17. How to Analyze an External DSL

When reading a new DSL, the following sequence can be used:

1. Identify the domain and user group the language serves.
2. Find keywords, identifiers, literals, and operators.
3. Identify the grammar: declaration structures, expressions, and nesting rules.
4. Learn what AST or intermediate model the parser produces.
5. Determine the semantics of each construct and supported data types.
6. Locate the execution component: interpreter, compiler, or domain engine.
7. Identify what data, APIs, and permissions the application provides.
8. Examine error reporting, pre-execution validation, and runtime observability.
9. Check versioning and compatibility mechanisms.
10. Try a valid example, a syntactically invalid example, and a syntactically valid but semantically invalid example.

This sequence helps you understand both how to write the language and how it is used in real systems.

## 18. Self-Check Questions

1. What is an external DSL? Which characteristic of a language does the word “external” refer to?
2. Why can an external DSL still be processed inside a Java application?
3. How does an external DSL differ from an internal DSL in syntax and integration approach?
4. Is a JSON or YAML file always a DSL? Explain with an example.
5. What tasks do the lexer, parser, and semantic analyzer perform?
6. How do grammar and semantics differ?
7. How does an AST or IR help a DSL processor?
8. Give two examples of external DSLs in different domains and explain what they describe.
9. Which tools help users write and fix external DSLs?
10. Why can a semantic change break compatibility even when syntax does not change?
11. When should you choose an external DSL over an internal DSL?
12. If building a DSL to describe shipping policies, how would you define its vocabulary, conditions, actions, and execution permissions?

Once able to answer these questions, learners can recognize an external DSL, explain its boundary with a host language, describe its processing pipeline, and evaluate the components required to bring the language into an application.
