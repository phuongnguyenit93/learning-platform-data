# Core Concepts of Domain-Specific Languages

A Domain-Specific Language (abbreviated as **DSL**) is a language designed to describe a set of problems, rules, or tasks belonging to a specific knowledge domain. To understand and design a DSL properly, one must first define the domain the language serves: which concepts exist in the domain, who uses them, which rules govern them, and what work needs to be expressed.

In this topic, **domain scope** is the boundary of the business or technical world that the DSL intends to model. That scope determines the vocabulary, statement structures, meaning of DSL programs, and also what the language deliberately does not allow expressing. A DSL with appealing syntax that does not accurately reflect domain scope forces users to think the way a computer does rather than the way they solve problems.

## 1. Domain

A **domain** is an area of activity or knowledge with its own concepts, objects, rules, and goals. A domain can be business-oriented, scientific, or technical.

Examples:

- In e-commerce, the domain may include products, shopping carts, orders, payments, refunds, and promotion rules.
- In infrastructure management, the domain may include servers, networks, deployment zones, resources, dependencies, and access policies.
- In data processing, the domain may include tables, fields, filters, joins, groupings, and aggregations.
- In UI design, the domain may include components, layouts, colors, typography, states, and screen breakpoints.

A domain is not synonymous with an application, a programming language, or an implementation technology. A sales application may contain multiple distinct domains such as inventory management, payments, and shipping. Conversely, a domain such as scheduling may appear across many applications and be implemented using many technologies.

A DSL is built around a domain and users' tasks within that domain. Therefore, the first question is not "which syntax should we use?" but "what kind of problem do users need to describe or solve?"

### 1.1. Defining Domain Boundaries

Domain boundaries indicate which portion of the real world the DSL models. Boundaries that are too broad bloat the language, introducing many unrelated concepts and making it hard to learn. Boundaries that are too narrow force users to switch back and forth between the DSL and conventional source code for steps belonging to the same workflow.

When defining boundaries, clarify:

1. **Goal:** what does the DSL help users describe, validate, query, or automate?
2. **Users:** are DSL authors domain experts, programmers, administrators, or multiple groups collaborating?
3. **Objects:** which entities, values, resources, or events need to be represented?
4. **Rules:** which conditions, limits, invariants, and policies determine valid behavior?
5. **Tasks:** which operations do users commonly perform, and in what order?
6. **Out of scope:** which tasks should be delegated to a general-purpose programming language, another system, or an external workflow?

The "out of scope" part is just as important as the "in scope" part. For example, a DSL describing shipping policies may allow declaring delivery zones, weight limits, and surcharge calculations. It does not necessarily have to describe network protocols, administration screens, or how data is persisted into a database.

### 1.2. Domains and Bounded Contexts

In Domain-Driven Design (DDD), a **bounded context** is a boundary within which a domain model and vocabulary have a consistent meaning. This is a useful concept when defining DSL scope, even though not every DSL needs to be structured according to DDD.

One word can carry different meanings in different contexts. For instance, "account" in the payments domain may be a vehicle for recording balances; in the authentication domain, it may be an identity used for login. If a DSL tries to merge these two meanings into a single concept without distinguishing contexts, statements easily become ambiguous.

When a domain spans multiple contexts, one can design separate DSLs, clearly bounded language sections, or a modular shared language. The choice depends on whether the contexts share the same model and rules.

## 2. Domain Model

A **domain model** is a structured representation of the key concepts and rules in a domain. It serves as a bridge between domain experts' understanding and the constructs the DSL provides to authors.

A domain model typically includes:

- **Entities:** objects with identity and lifecycle, such as an order or a delivery route.
- **Value objects:** values defined by their contents, such as a date range, an address, or a weight.
- **Relationships:** how concepts link together, such as an order containing multiple line items.
- **Business rules:** conditions determining valid behavior, such as an order being eligible for refund only after payment.
- **Events:** occurrences in the domain, such as an order being confirmed or a shipment delivered.
- **Operations:** meaningful actions in the domain, such as calculating shipping fees, allocating stock, or applying discounts.

A domain model does not necessarily match a database schema or class structure in code. A database describes storage; a domain model describes meaning and rules. One domain entity may be stored across multiple tables, or multiple domain concepts may be represented in a single storage structure.

A DSL should expose the parts of the model that users need to manipulate. Not every internal detail needs to appear in the language. For example, authors of shipping policies need to declare zones, timeframes, and fee levels; they usually do not need to know which indexing structure the system uses to find matching routes.

### 2.1. Domain Rules and Invariants

**Domain rules** describe business-meaningful conditions or behaviors. **Invariants** are conditions that must always remain true in valid states of the model.

Examples:

- A package's weight must be greater than 0.
- A discount amount must not exceed the limit allowed by policy.
- A time range must have an end time later than its start time.
- A route applies only to areas served by the carrier.

These rules should be expressed using domain concepts and domain-level error messages. The message "package weight must be greater than 0 kg" helps users understand the issue far better than a generic data-type error such as "invalid value."

## 3. Domain Vocabulary and Ubiquitous Language

**Domain vocabulary** is the set of terms that users and systems use to talk about concepts in the domain. A good DSL uses words that domain users recognize and interpret with the same meaning.

In DDD, **ubiquitous language** is a system of terminology used consistently by domain experts and the development team across discussions, models, and source code. A DSL can turn this ubiquitous language into concrete syntactic constructs.

For example, in the shipping domain, terms might include `khu_vuc`, `khoang_cach`, `khoi_luong`, `thoi_gian_giao`, `phi_co_ban`, and `phu_phi`. If domain experts use the phrase "service area," the DSL should not arbitrarily call that same concept a "node" simply because the internal system represents it as a graph vertex.

When building vocabulary:

- Prefer terms currently used by domain users.
- Clearly define near-synonyms or easily confused words.
- Avoid using one word for two different concepts in the same context.
- Use consistent names across documentation, syntax, error messages, and supporting tools.
- Introduce technical terms into the DSL only when users genuinely need to work with those technical concepts.

Clear vocabulary makes a DSL readable, yet familiar words still require exact semantics. A word like "priority" could refer to rule evaluation order, severity level, or precedence in processing. DSL documentation must specify which meaning was chosen.

## 4. Domain-Specific Language (DSL)

A DSL is a language whose **expressive scope is optimized for one domain or one family of tasks**. It provides constructs for users to express intent at an abstraction level suited to that domain.

Familiar examples:

| Language | Primary domain or task |
|---|---|
| SQL | Querying and manipulating relational data |
| Regular expressions | Describing string patterns and matching |
| CSS | Describing web UI presentation |
| HTML | Describing web document content structure |
| Terraform HCL | Declaring infrastructure and resource configuration |
| Makefile | Declaring targets and dependencies in a build process |

A DSL can be small, consisting of just a few statements, or very rich. What makes it a DSL is not the number of keywords or parser complexity, but the fact that its language constructs are chosen to express a specific domain effectively.

### 4.1. DSLs vs. General-Purpose Programming Languages

A General-Purpose Language (GPL) such as Java, Python, or C# can solve many kinds of problems. A DSL focuses on a narrower scope and typically expresses domain intent more directly.

| Criterion | DSL | General-Purpose Programming Language |
|---|---|---|
| Scope | One domain or family of tasks | Many domains and task types |
| Vocabulary | Close to domain concepts | Close to computation and program structure concepts |
| Expression | Optimized for target tasks | Flexible and broadly extensible |
| Users | May include domain experts without programming backgrounds | Usually requires programming knowledge |
| Reusability | Usually focused within the domain | Usually used across many types of systems |

These are tendencies rather than absolute boundaries. A DSL can still have variables, functions, expressions, or data types. A general-purpose language can also provide libraries and syntax that make solving a domain more convenient.

### 4.2. A DSL Is More Than a Configuration File

Configuration files typically supply values for predefined options, such as toggling features on/off or setting a server address. A DSL can do more: it can have rules, expressions, iteration constructs, dependency relationships, and its own execution semantics.

Even so, the boundary between configuration and a DSL is not absolute. A configuration format with sufficiently rich structure and semantics can also be viewed as a declarative DSL. What we call it matters less than understanding precisely what users are allowed to describe and how the system interprets those descriptions.

## 5. Syntax and Semantics

Two core components of every language are **syntax** and **semantics**.

- **Syntax** specifies how to write a valid expression or program: keywords, delimiters, element ordering, nesting rules, and statement structure.
- **Semantics** specifies what a valid expression means and what behavior or outcome it produces.

For example, the statement `giam_gia 10%` may be syntactically valid if the language permits declaring percentage discounts. Yet semantics still has to answer: does the discount apply to individual products or the entire order, is it calculated before or after tax, and is there a maximum cap?

A program can be syntactically valid yet semantically wrong in the domain. For instance, `khoi_luong = -2 kg` may be accepted by the parser because it recognizes a negative number and a unit of measure, but the domain validator must reject it because weight cannot be negative in the model under consideration.

### 5.1. Concrete Syntax and Abstract Syntax

**Concrete syntax** is the form users see and write. It includes keywords, brackets, commas, indentation, and how values are written.

**Abstract syntax** is the meaningful structure the system extracts after parsing text. This structure is typically represented as an Abstract Syntax Tree (AST) or an equivalent intermediate model.

For example, the two ways of writing below can express the same intent if the DSL defines them as equivalent:

```text
phi_co_ban = 30000
phu_phi_km = 5000
```

```text
cuoc_phi {
    co_ban: 30000
    moi_km: 5000
}
```

The textual forms differ, yet the abstract model can contain the same base fee and per-kilometer fee. Separating concrete syntax from the abstract model allows changing notation without rewriting all domain logic.

### 5.2. Grammar

A **grammar** describes the rules for combining symbols to form valid programs. For textual DSLs, a grammar can be described using EBNF, PEG, or an equivalent format.

Illustrative example of a condensed grammar:

```ebnf
policy       = "chinh_sach", identifier, "{", rule*, "}" ;
rule         = base_fee | distance_fee | free_shipping ;
base_fee     = "phi_co_ban", number, currency ;
distance_fee = "moi_km", number, currency ;
free_shipping = "mien_phi_khi", expression ;
```

The grammar states that a policy has a name and a body containing fee rules. It does not yet fully describe business meaning, such as which currencies are supported or when the free-shipping condition is evaluated. Those belong to semantics and domain validation rules.

## 6. How DSLs Are Processed and Executed

After a user writes DSL code, the system must analyze and transform the content into a form that can be validated or executed. A common pipeline includes:

1. **Lexing:** splitting text into tokens such as keywords, identifiers, numbers, and symbols.
2. **Parsing:** checking how tokens combine according to the grammar and building a syntax structure.
3. **Semantic checking:** verifying that names exist, value types match, references are valid, and domain rules are satisfied.
4. **Building an intermediate model:** converting the syntax structure into a domain model or an intermediate representation convenient for processing.
5. **Execution or transformation:** interpreting the model, compiling to another form, generating code, or creating configuration for a target system.

Not every DSL needs all of these steps in formal detail. A small DSL may be read directly by a simple parser; a large DSL may require multiple phases and a type system.

### 6.1. Embedded DSLs and External DSLs

An **embedded DSL** is built inside a host language. It leverages the host language's syntax, data types, functions, and tooling to create notation close to the domain language.

For example, a Java library can provide a method-chaining API to describe queries. An embedded DSL in Kotlin can leverage lambdas and extension functions to create declarative constructs.

The advantage of an embedded DSL is easy integration with the existing ecosystem, reusing the host language's compiler and tools. The limitation is that syntax remains constrained by the host language; sometimes users must accept brackets, types, or rules that feel unnatural to the domain.

An **external DSL** has its own syntax and processor, usually written in separate files or environments. SQL and CSS are familiar examples of languages with their own syntax.

An external DSL enables finer control over authoring experience and error messages, though the development team must build or integrate parsers, checkers, documentation, and supporting tooling. The choice depends on domain complexity, target users, and how necessary custom syntax is.

### 6.2. Interpretation, Compilation, and Code Generation

A DSL can be processed in several ways:

- **Interpretation:** reading the DSL model and directly executing the corresponding behavior.
- **Compilation:** translating the DSL into another executable form, such as bytecode or host-language code.
- **Translation:** converting the DSL into another language or format, such as SQL, JSON, or target platform configuration.
- **Code generation:** generating source code or deployment files from the DSL model.
- **Static analysis:** checking validity without executing real actions, such as detecting conflicting rules or undeclared resources.

These choices do not alter the domain essence of the DSL. They are implementation decisions about how to realize the defined semantics.

## 7. Expressive Scope of a DSL

Domain scope determines what the DSL is about; expressive scope determines which actions and relationships users can describe within that domain.

A DSL typically needs to specify the following aspects clearly:

### 7.1. Supported Concepts

List objects, attributes, events, operations, and rules users can declare. Add a concept only when it has clear meaning in the domain and serves a practical task.

### 7.2. Permitted Operations

Decide whether the DSL describes only desired state (declarative), a sequence of actions (imperative), or a combination of both. For example, an infrastructure DSL declaring "need three servers" differs from an imperative DSL commanding "create the first server, then create the second server."

### 7.3. Limits and Conditions

Define value domains, units of measurement, quantity limits, dependency relationships, and validity conditions. If the DSL has data types for currency, duration, or distance, specify how units are converted and compared.

### 7.4. Composability

How can users combine rules or modules? Can declarations inherit, override, reference, or be reused? If so, specify precedence order and conflict resolution.

### 7.5. What Cannot Be Expressed

A DSL does not need to become a full-fledged programming language. If users need an arbitrary algorithm, filesystem access, or external service calls, provide controlled extension points or delegate that work to the host language. Expanding scope simply because it is technically possible often makes the language hard to understand and hard to keep safe.

## 8. Example: DSL Describing Shipping Fee Policies

Suppose a business needs operations staff to declare shipping fee calculation rules. The goal of the DSL is to describe policies using terms staff understand, after which the system uses the policy to calculate shipping fees for orders.

An illustrative DSL snippet might be written as follows:

```text
chinh_sach giao_hang_noi_thanh {
    tien_te: VND
    phi_co_ban: 30000
    phi_moi_km: 5000

    mien_phi_khi {
        gia_tri_don_hang >= 500000
    }

    gioi_han_khoi_luong: 20 kg
    khu_vuc_ap_dung: noi_thanh
}
```

This is hypothetical syntax to explain concepts, not a language with a working parser. The structure above expresses several domain concepts:

- `chinh_sach` creates a named policy.
- `tien_te` specifies the currency used in the policy.
- `phi_co_ban` and `phi_moi_km` represent components of the fee formula.
- `mien_phi_khi` contains the condition for qualifying for free shipping.
- `gioi_han_khoi_luong` sets a limit on the package.
- `khu_vuc_ap_dung` restricts the geographic scope of the policy.

### 8.1. Determining What Belongs to the Domain

Concepts such as "order," "order value," "kilometer," "weight," "zone," and "shipping fee" belong to the shipping or rating domain. They should appear in the DSL if staff need them to author policies.

Details such as policy storage table names, SQL statements, database server addresses, or query optimization algorithms do not belong to the expressive scope operations staff need to see. The implementation system can use those details underneath.

### 8.2. Defining Semantics

For the DSL snippet above to have exact meaning, the language documentation must additionally specify:

- Whether fees are calculated using actual road distance, straight-line distance, or distance provided by the carrier.
- Whether the free-shipping condition is checked before or after discount codes are applied.
- Whether an order of exactly 500,000 VND qualifies for free shipping. With the `>=` operator, the answer is yes.
- Whether weight exceeding 20 kg is rejected, incurs a surcharge, or falls back to another policy.
- Where `noi_thanh` is defined and which locations it includes.
- How results are rounded and how missing distance data is handled.

Without defining these points, two systems could parse the same DSL yet compute different results. That is a semantic issue, not a syntax formatting issue.

### 8.3. Validation

A DSL validator can detect:

- Negative `phi_co_ban` or an invalid currency type.
- Unsupported currency units.
- `khu_vuc_ap_dung` referencing an undeclared zone.
- `gioi_han_khoi_luong` having a value of 0 or less.
- Two rules with the same priority having conflicting conditions.
- A condition using an attribute that does not exist in the order model.

Error messages should pinpoint the location, concept, and how to fix it. For example: "`gioi_han_khoi_luong` must be greater than 0 kg" is more helpful than "validation failed."

## 9. Distinguishing DSLs from APIs, Libraries, and Data Formats

These mechanisms can serve the same domain, yet provide different experiences and levels of abstraction.

| Mechanism | How do users interact with it? | Typical role |
|---|---|---|
| DSL | Write expressions or declarations in domain syntax | Describe domain intent and rules |
| API | Call functions, methods, or endpoints per contract | Integrate functionality across components |
| Library | Use packaged code through an API | Reuse algorithms and functionality |
| Data format | Record structured data such as JSON or YAML | Exchange and store data |
| General-purpose programming language | Write general algorithms and control structures | Build many kinds of software |

These boundaries can overlap. JSON or YAML can serve as the syntax for a declarative DSL. A fluent API can feel like an embedded DSL. A library can provide a DSL interpreter. Therefore, evaluate semantics and usage goals rather than relying solely on file extensions or statement appearance.

## 10. Process for Defining and Designing Domain Scope

A practical process can proceed through the following steps:

1. **Collect use cases:** observe real work, such as which policies are commonly written, who writes them, who reads them, and what errors typically occur.
2. **Select core tasks:** identify the repetitive group of tasks the DSL needs to handle well. Avoid starting with the desire to create a language that "can do everything."
3. **Map concepts:** record entities, values, relationships, events, rules, and terms of the domain.
4. **Set boundaries:** state clearly what the DSL supports and what falls under other systems or tools.
5. **Align on vocabulary:** confirm naming with domain experts; define ambiguous or easily confused terms.
6. **Design syntax:** choose notation suited to users, information volume, and editing tools.
7. **Define semantics:** describe precisely how each construct is interpreted, checked, and executed.
8. **Build validators:** detect syntax errors, reference errors, type mismatches, and domain rule violations.
9. **Test with users:** use real examples to see if users can express intent naturally and read it back easily.
10. **Refine in a controlled manner:** add concepts or syntax only when there is a clear domain need; update documentation and tests accordingly.

These steps can iterate. When testing reveals that users must use a term inconsistent with how they work, the issue may lie in the chosen domain model or boundaries rather than merely naming.

## 11. Criteria for Evaluating a Good DSL Scope

A sound DSL scope typically exhibits the following traits:

- **Focused:** constructs all serve one domain or a related group of tasks.
- **Understandable:** domain users can read and explain programs without understanding implementation details.
- **Consistent:** each term and construct has a stable meaning within the chosen scope.
- **Sufficiently expressive:** users complete target tasks without constantly escaping into other source code.
- **Bounded:** out-of-scope behaviors are recognized and handled deliberately.
- **Validatable:** domain rules can be verified prior to execution or deployment.
- **Evolvable:** mechanisms exist to extend, version, and preserve compatibility as the domain changes.

There is no single syntax or abstraction level suited to every DSL. A DSL for technical specialists can accept complex expressions; a DSL for business staff may need clear declarative structures and fewer symbols. The key criterion is alignment among language, domain, and users.

## 12. Common Mistakes When Defining a Domain

### 12.1. Choosing Scope Based on Implementation Structure

If the DSL directly mirrors table names, classes, endpoints, or internal structures, users must understand how the system is built just to use the language. Start from domain concepts; map to implementation structures in the processing layer behind.

### 12.2. Mixing Multiple Inconsistent Domains

A DSL attempting to describe payments, shipping, authorization, and UI in the same model easily produces ambiguous vocabulary and overlapping rules. Check whether those parts genuinely share a model or should be separated into distinct contexts or modules.

### 12.3. Over-Modeling

Putting every imaginable concept into the first version makes the DSL hard to learn and increases maintenance cost. Start with high-frequency or high-value tasks, then expand based on usage evidence.

### 12.4. Pretty Syntax with Ambiguous Semantics

A concise statement can still lead to different interpretations. Specify application order, default values, effective scope, conflict resolution, and behavior when data is missing.

### 12.5. Failing to Define Error Cases

A DSL must clearly state what happens when references do not exist, data has the wrong type, conditions cannot be satisfied, or two rules conflict. Detecting errors early and reporting them in domain language helps users fix issues accurately.

### 12.6. Coupling the DSL Too Tightly to One Platform

If domain concepts are tied to specifics of a single tool, switching platforms may force users to rewrite the entire DSL. Keep the domain model stable whenever possible and place platform translation inside the processor.

## 13. Key Terms to Remember

| Term | Meaning |
|---|---|
| Domain | Field of problem or knowledge served by the language |
| Domain scope | Boundary of concepts and tasks under the DSL's responsibility |
| Domain model | Structured representation of domain concepts, relationships, and rules |
| Ubiquitous language | Unified vocabulary between domain experts and the development team |
| Bounded context | Boundary within which a model and vocabulary have consistent meaning |
| DSL | Language optimized to express a specific domain or family of tasks |
| Syntax | Rules governing the form and structure of expressions |
| Semantics | Meaning and behavior of valid expressions |
| Grammar | Rules for combining symbols to form valid structures |
| AST | Tree representing the abstract structure of a program |
| Embedded DSL | DSL built inside a host language |
| External DSL | DSL with its own syntax and processor |

When analyzing a DSL, always connect three questions together: **which domain does the language serve, what do users need to express in that domain, and how does the system understand and process those expressions?** Answering these three questions clearly helps establish domain scope before diving into syntax or implementation technology.
