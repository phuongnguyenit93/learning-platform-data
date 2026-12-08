# Internal DSLs and External DSLs

## 1. Two Ways to Build a Domain-Specific Language

A Domain-Specific Language (*DSL*) is a language designed to express problems in a specific field. SQL focuses on querying data, regular expressions describe text patterns, and CSS describes interface styling. A DSL usually provides a smaller set of concepts and rules than a general-purpose programming language, enabling users to express work in that field concisely and clearly.

There are two common ways to create a DSL:

- An **internal DSL** is built inside the syntax of a general-purpose programming language, called the *host language*. The DSL leverages the host language's syntax, data types, functions, and tooling.
- An **external DSL** has its own syntax and grammar. It is parsed and processed by a dedicated parser, interpreter, compiler, or specialized application component.

Both target a business domain. The main distinction is how the writer expresses the DSL and how the system understands that expression: an internal DSL relies on the host language's parser; an external DSL has its own syntactic rules.

## 2. Internal DSLs

### 2.1. Concept and How They Work

An internal DSL is a library or API designed so that code using the library looks like a small language dedicated to a domain. That code remains a valid program under the host language's syntax. The host language's compiler or interpreter parses the syntax first; functions, classes, data types, and operators provided by the library determine the specialized meaning.

For example, a team might build a Kotlin DSL to describe queries:

```kotlin
val adults = query<Person> {
    where { age >= 18 }
    orderBy { lastName ascending }
    limit(20)
}
```

The snippet above is an illustrative example of a hypothetical DSL API. `query`, `where`, `orderBy`, `ascending`, and `limit` are components defined by the library. Lambda block syntax and function calls still conform to Kotlin. The library can convert those calls into a query structure and execute it over an in-memory collection or translate it into a database statement.

Another approach is using chained method calls (*fluent interface*):

```python
pipeline = (
    workflow("nightly")
    .when_(cron("0 2 * * *"))
    .run("backup")
    .notify("ops")
)
```

This Python example is also an internal DSL: the function calls and chained dots are parsed by Python using standard syntax, while the library defines the meaning of `workflow`, `when_`, `run`, and `notify`.

### 2.2. Commonly Used Techniques

The following techniques are often combined to create the feel of writing a dedicated language:

1. **Fluent interface:** returning the current object or a related object to chain multiple method calls into an ordered expression.
2. **Builder pattern:** using a builder object to collect configuration step by step, then producing the completed configuration or model.
3. **Lambdas and closures:** allowing users to pass a short block of code into a DSL function. The host language remains responsible for parsing that block.
4. **Data types and typed APIs:** representing domain concepts with classes, enums, generics, and specialized types to restrict valid operations.
5. **Operator overloading or syntactic sugar:** in languages that support it, operators can be redefined so expressions resemble domain notation. Use sparingly to avoid making code hard to understand.

A good internal DSL typically designs its API around domain concepts rather than merely renaming technical functions. For instance, a pricing-rules DSL should feature concepts like `customer`, `order`, `condition`, and `discount`, instead of forcing users to manipulate implementation details like nested maps or configuration strings directly.

### 2.3. Advantages

- **Leverages the existing ecosystem:** can use the host language's IDE, autocomplete, code navigation, debugger, formatter, compiler, and checking tools.
- **Convenient integration:** the DSL can directly call existing functions and libraries, share data types with the rest of the application, and participate in the same build pipeline.
- **Early type checking:** if the API is well designed, many errors such as passing the wrong type or invoking invalid operations can be caught at compile time.
- **Lower initial implementation cost:** the development team mainly designs the API and execution model, without necessarily writing a lexer and parser from scratch.
- **Accessible to developers familiar with the host language:** users do not need to learn an entirely new syntax.

### 2.4. Limitations

- **Constrained by host language syntax:** the DSL can struggle to introduce completely free-form notation. A natural domain expression may have to be written as function calls or nested structures.
- **Dependence on the host language:** users must know at least the basic rules of that language. Changing the host language may require redesigning the DSL.
- **Error messages may lack domain context:** syntax or type errors sometimes appear as host-language errors, making them hard to explain in business terms.
- **Blurred boundary between DSL and general code:** if the API allows arbitrary host-language code, reading, validating, or restricting the DSL's behavior becomes harder.
- **Not automatically safe:** executing user-supplied lambdas or code can permit access to unintended resources. It is important to define who may write code and with what permissions it runs.

An internal DSL is suitable when writers are primarily developers, the application already uses a stable host language, and integration with existing code matters more than having completely independent syntax.

## 3. External DSLs

### 3.1. Concept and How They Work

An external DSL has its own defined syntax, independent of any general-purpose programming language's syntax. Users write content in that language; a dedicated component reads the content, checks its structure, and determines its meaning.

For example, a promotions system might define a rule language like this:

```text
rule "vip-discount" {
    when customer.tier == "GOLD" and order.total >= 10000000
    then discount.percent = 15
}
```

This is a hypothetical syntax for an external DSL. It is not Kotlin, Python, or SQL syntax. The application owning the DSL must define keywords like `rule`, `when`, `and`, `then`, block structure, value types, and the meaning of each expression. After reading the rule, the application can evaluate the condition and apply the corresponding discount.

Familiar languages with external DSL characteristics include:

- **SQL:** describes queries and manipulations over relational data.
- **Regular expressions:** describes patterns to match in text.
- **CSS:** describes presentation rules for HTML or XML documents.
- **GraphQL:** describes the structure of data a client requests from a GraphQL API.
- **HCL in Terraform:** describes infrastructure configurations using Terraform's concepts.

These examples vary in scope and complexity, but all have syntax processed according to the language's own rules.

### 3.2. Processing Stages of an External DSL

An external DSL system typically has the following stages. Simpler DSLs may merge several stages, while larger languages may add more steps.

```text
Source text
    |
    v
Lexer / lexical analyzer
    |
    v
Parser / syntactic analyzer
    |
    v
AST / abstract syntax tree
    |
    v
Semantic and type checking
    |
    v
Interpreter, compiler, or code generator
    |
    v
Execution result
```

1. **Lexical analysis (*lexing*):** splits text into tokens such as keywords, variable names, numbers, strings, and delimiters.
2. **Syntactic analysis (*parsing*):** checks whether the token sequence conforms to the grammar, then builds a syntactic structure.
3. **AST construction:** represents the program as a tree of meaningful nodes, such as `Rule`, `Condition`, `And`, `Comparison`, and `Discount`.
4. **Semantic checking:** verifies properties that pure syntax cannot guarantee, such as whether the `customer.tier` field exists, whether comparisons use compatible types, and whether the discount rate is within allowed limits.
5. **Execution or transformation:** an interpreter traverses the AST to execute it; a compiler translates the AST into code or another intermediate form; a code generator can translate the DSL into SQL, JSON, or configuration for another system.

Separating these stages helps the system produce specific errors. For example, `when customer.tier =` can be a syntax error because the expression is incomplete; `customer.unknownField` can be a semantic error because the field does not exist; and a discount of `150` can violate a business rule even though syntax and data types are valid.

### 3.3. Advantages

- **Freedom in syntax design:** the language can use keywords, expressions, and structures close to how domain experts express the work.
- **Separation from the implementation language:** DSL writers do not need to know the language in which the application is built.
- **Restricted expressive power:** the DSL only exposes permitted operations, helping control which configurations or rules users are allowed to declare.
- **Easy multi-platform support:** if semantics are well defined, multiple applications or programming languages can share the same DSL format.
- **Specialized user experience:** the system can provide error messages in domain terms, pre-execution validation, syntax documentation, and custom editing tools.

### 3.4. Limitations

- **Higher build and maintenance costs:** requires defining a grammar, parser, data model, semantic checks, and execution or translation mechanisms.
- **Tooling investment:** autocomplete, formatting, navigation, debugging, and syntax highlighting may require custom IDE plugins or a language server.
- **Language versioning needed:** changes to syntax or semantics can break older DSL files. The system needs compatibility rules and upgrade paths.
- **Adds another language to learn:** users must understand the DSL's syntax, data types, limits, and error rules.
- **Safety still must be ensured:** syntactically valid input does not guarantee safe content. The execution engine must restrict permissions, resources, and allowed operations.

An external DSL is suitable when an independent format is needed, writers are not necessarily the application's developers, the host language's syntax is too awkward or unnatural for the business domain, or multiple systems need to share a common language.

## 4. Comparing Internal DSLs and External DSLs

| Criterion | Internal DSL | External DSL |
|---|---|---|
| Syntax | Follows the host language, shaped via APIs and libraries | Has its own grammar |
| Parsing | Uses the host language's compiler/parser | Uses a dedicated parser or specialized tool |
| Implementation | Typically functions, classes, builders, lambdas, and data types | Typically includes lexer/parser, AST, semantic checks, and executor or code generator |
| Development tooling | Leverages the host language's IDE and tools | May require dedicated tooling or additional IDE integration |
| Typical users | Developers using the host language | Domain experts, configuration authors, or developers across platforms |
| Syntactic freedom | Constrained by the host language | Higher, since custom syntax can be defined |
| Application integration | Usually direct and convenient | Requires a translation or DSL execution layer |
| Initial cost | Usually lower if the host language has suitable features | Usually higher due to building language infrastructure |
| Design risks | Hard-to-read API, host-language lock-in, overly broad execution privileges | Complex grammar, hard-to-diagnose errors, version compatibility issues |

Neither kind is universally better than the other. The choice depends on who writes it, the deployment environment, the degree of syntactic freedom required, and long-term language maintenance costs.

## 5. Same Domain, Two Ways to Express It

Suppose we need the names of people aged 18 or older. With an internal query DSL built in Kotlin, the code might look like this:

```kotlin
val names = query<Person> {
    where { age >= 18 }
    select { name }
}
```

With the external DSL SQL, the same intent can be expressed as follows:

```sql
SELECT name
FROM Person
WHERE age >= 18;
```

Both snippets express a similar operation but go through two different mechanisms. The Kotlin snippet is parsed by the Kotlin compiler; functions in the query library construct the meaning of the internal DSL. The SQL snippet is parsed by the database management system's SQL parser or an SQL tool according to SQL grammar.

This example also shows that a DSL snippet appearing inside application source code does not make it an internal DSL. If a Java program contains an SQL string and sends that string to a database, SQL is still an external DSL: SQL syntax has its own parser and semantics, even though the string sits inside a Java file.

## 6. Hybrid Cases and Classification Boundaries

In practice, a product can use both types of DSLs. For example, an application has an external DSL for operators to declare rules in configuration files. The application reads the file, parses it into an AST, validates rules, and transforms the AST into domain objects. Application code might additionally provide an internal DSL so developers can create the same kind of rules directly in the host language.

Several points to distinguish:

- **Data formats are not automatically DSLs.** JSON and YAML mainly define how to represent data. A YAML file only becomes a DSL usage when the application assigns specialized semantics to its structure and fields, such as describing a build pipeline or infrastructure.
- **Where text is placed does not determine DSL type.** SQL inside a Java string is still external SQL; conversely, a Kotlin API can form an internal DSL even if the code is written in a project configuration file.
- **The boundary can be a spectrum.** A language with a tiny custom syntax embedded within host-language syntax is sometimes described as an embedded DSL. When classifying, look at which parser is responsible for understanding the syntax and semantics of the expression.
- **Naming does not determine nature.** A library with "DSL" in its name does not automatically create a readable DSL. Quality still depends on whether the API accurately reflects domain concepts and appropriately bounds operations.

## 7. How to Choose the DSL Type for a Problem

Before implementing, determine who will write the DSL and what they need to express.

**Consider an internal DSL when:**

- Writers are primarily developers already familiar with the host language.
- The DSL needs to frequently invoke application data types, functions, and libraries.
- You want to leverage the existing compiler, IDE, debugger, and build process.
- The business domain can be expressed clearly with builders, lambdas, or fluent APIs.
- The team wants to validate a specialized API before investing in an independent language.

**Consider an external DSL when:**

- Writers are domain experts or operators who should not write programs in the host language.
- Host-language syntax is too heavy or unnatural for the business domain.
- A shared format is needed across applications, programming languages, or platforms.
- Strict control is required over which operations a DSL document can ask the system to perform.
- Sufficient resources exist to maintain a parser, semantic checker, documentation, tooling, and version compatibility.

You can start with an internal DSL to validate the domain model and required operations. If demand later arises to let multiple teams or non-programmers declare the same content, the team can design an external DSL and translate both representations into a shared domain model. This is a viable path, though not a mandatory rule: migration costs should be considered from the outset.

## 8. Design Principles to Keep in Mind

Whichever type you choose, a useful DSL requires clear and consistent semantics.

1. **Start from the domain model:** identify the key nouns, actions, conditions, and constraints of the field before choosing syntax.
2. **Keep scope just right:** include only capabilities that serve the problem. Too many features make the DSL hard to learn and hard to control.
3. **Clarify types and valid values:** specify data types, default values, numeric bounds, units of measurement, and how missing values are handled.
4. **Design helpful error messages:** point out location, cause, and how to fix it. For business DSLs, messages should use terms writers understand.
5. **Separate parsing from execution when needed:** an intermediate model like an AST helps validate, optimize, log, preview, and transform without immediately running the input.
6. **Manage permissions and resources:** specify which data the DSL can read, which services it can call, and which files or state it can modify; set time and memory limits when executing untrusted content.
7. **Have a compatibility strategy:** if the DSL is stored in files and persists long-term, plan syntax versioning, migration, and handling of older documents.
8. **Document with realistic examples:** users need to know syntax, semantics, valid cases, error cases, and expected outcomes.

## 9. Conclusion

An internal DSL creates a small language via an API inside a host programming language. It is usually easier to integrate and leverages existing tooling, but must accept syntactic constraints and dependence on the host language. An external DSL has its own grammar, allowing expressions tailored closely to the domain and separating writers from the implementation language, but requires investment in a parser, validation, tooling, and version management.

When choosing, start from who will write the DSL, the level of syntactic freedom needed, integration requirements, and long-term maintainability. The ultimate goal is to help users express domain concepts accurately in a way that is easy to understand, verifiable, and safe to execute.
