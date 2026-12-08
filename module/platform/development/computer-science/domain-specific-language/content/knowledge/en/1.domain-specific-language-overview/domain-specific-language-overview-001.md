# What is a DSL and What Problem Does It Solve?

DSL stands for **Domain-Specific Language**, often translated as a **domain-specific language**. It is a language designed to describe a relatively narrow set of problems using concepts close to that domain. SQL focuses on querying relational data, regular expressions focus on describing text patterns, and CSS focuses on interface styling and layout.

The core idea of a DSL is to help the writer express directly what they want to do in a specific domain. Instead of describing every step using general-purpose programming constructs, the writer can use keywords, rules, and structures designed specifically for that task.

## 1. Why Do We Need Domain-Specific Languages?

General-purpose languages such as Python, Java, C#, or JavaScript can solve a wide variety of problems. They provide variables, data types, functions, loops, conditionals, data structures, and many other mechanisms. This flexibility is very useful when building applications, but it can sometimes force a simple business rule to be expressed through many technical details.

For example, a store has a shipping fee policy:

- Orders from 1,000,000 VND receive free shipping.
- Orders below that amount have a base fee of 30,000 VND.
- Addresses in a remote area incur an additional 15,000 VND.

In a general-purpose language, a developer can write conditional statements to calculate the fee. That approach is completely valid. However, when there are many policies, the conditions can become scattered across multiple functions or services. Business stakeholders must understand how the source code is organized just to verify a change. Similar rules also risk being rewritten in multiple places and gradually producing inconsistent results.

The problem lies in the gap between how a domain expert describes the work and how a general-purpose program must represent it. A DSL is created to narrow this gap.

## 2. What Is a DSL?

A DSL is a language with an **intentionally limited scope of use**. Its vocabulary, structures, and rules revolve around a single domain, such as data querying, UI description, infrastructure configuration, network routing, pricing, or access control checks.

A DSL typically has the following characteristics:

1. **A clear target domain.** The designer can state whether the DSL is used to query data, describe pricing rules, or define deployment workflows.
2. **Domain concepts.** The syntax can contain keywords and names close to the business domain, such as `SELECT`, `FROM`, `WHERE`, `margin`, `route`, `resource`, or `permission`, depending on the field.
3. **Defined syntax and semantics.** Syntax specifies which expressions are valid; semantics specifies what a valid expression means and how it is processed.
4. **A way to validate or execute.** A tool can parse, validate, interpret, compile, or transform the DSL into a form that another system can process.

There is no mandatory checklist of features for a language to be called a DSL. The most important point is that it is optimized for a specific domain rather than targeting every kind of problem.

### DSL vs. General-Purpose Language

| Aspect | General-Purpose Language | DSL |
|---|---|---|
| Scope | Can be used for many types of problems | Focuses on one domain or a group of tasks |
| Concepts | Provides general-purpose programming constructs | Provides concepts close to the domain's business logic |
| Primary users | Usually developers | Can include developers and domain experts, depending on design |
| Flexibility | Broad; can express many kinds of algorithms | Narrower; prioritizes expressions suited to the domain |
| Examples | Python, Java, C# | SQL, regular expressions, CSS, HCL used in Terraform |

A DSL is not necessarily shorter in every case. Its value lies in making expressions more appropriate and easier to understand for a specific job.

## 3. Familiar Examples of DSLs

| DSL | Domain of Use | What the Writer Describes |
|---|---|---|
| SQL | Relational databases | Data to read, filter, join, group, or update |
| Regular expressions (regex) | Text processing | Character patterns to search for or validate |
| CSS | Web interface presentation | Rules for colors, layout, fonts, and display states |
| HCL in Terraform | Infrastructure as code | Infrastructure resources, attributes, and relationships between them |
| Spreadsheet formula language | Table calculations | Formulas and relationships between data cells |
| GitHub Actions workflow syntax | Software development workflow automation | Trigger events, jobs, and steps in a pipeline |

Example of an SQL query:

```sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY revenue DESC;
```

The SQL snippet above directly expresses data-domain concepts: selecting columns, retrieving data from a table, filtering paid orders, grouping by customer, and sorting revenue. The writer does not have to describe how to iterate through each record, organize memory, or implement a grouping algorithm. The database management system handles the execution details.

With CSS, the writer declares which elements should have which presentation styles. With regex, the writer describes the structure of the string to match. Each language narrows its expressiveness to focus on a single task.

**Note:** YAML and JSON on their own are primarily data serialization formats and do not automatically become DSLs. However, when a system defines a specific set of fields, structures, value types, and domain semantics on top of YAML or JSON, that configuration document can act like a DSL. For example, GitHub Actions workflow syntax is represented in YAML, but the meaning of `jobs`, `steps`, and `on` comes from the workflow model defined by the platform.

## 4. What Problems Does a DSL Solve?

### 4.1. Narrowing the Gap Between Business Logic and Source Code

A DSL can use vocabulary that people in the field are already familiar with. A data specialist usually understands `SELECT`, `JOIN`, and `GROUP BY`; a frontend developer understands CSS selectors and properties; an infrastructure operator understands servers, networks, and storage resources.

When rules are written using these concepts, readers can focus on the meaning of the rule instead of decoding many implementation details. This makes communication between domain experts and developers clearer. How accessible it is also depends on syntax design and supporting tooling; not every DSL is suited for non-programmers.

### 4.2. Reducing Repetitive Code for a Class of Tasks

If a group of tasks appears frequently, a DSL can provide built-in constructs tailored to that task. The writer only specifies the necessary information or rules, while the DSL processor handles the common underlying work.

For example, instead of each team writing code to filter, sort, and paginate data following the same pattern, a system can provide a query DSL with predefined operators. This reduces duplicate code and keeps query structures consistent.

### 4.3. Limiting What Users Can Request

Because a DSL only supports a specific set of syntax and operations, the system can reject out-of-scope expressions. A pricing DSL can allow comparing amounts, checking regions, and adding surcharges, without needing to let the writer open arbitrary files or access the network.

This restriction helps validate rules earlier and reduces unintended actions. It can also create a better safety boundary when the DSL is used to accept expressions from users or external systems. Even so, a DSL still needs proper permission checks, resource limits, and input validation; narrow syntax does not automatically guarantee safety.

### 4.4. Separating Domain Rules from the Processing Program

An application can provide a stable execution engine while frequently changing rules are stored in a DSL. For example, a shipping fee service reads rules about fee rates, free-shipping thresholds, and surcharge zones. When policies change, administrators can update the rules through a controlled workflow without directly modifying the core algorithm.

This separation is useful when rules change independently of application code. It does not mean every change eliminates the need for developers: if the business domain changes fundamentally or the DSL does not yet support a new rule type, the DSL processor still needs to be extended.

### 4.5. Increasing Consistency and Verifiability

When all rules are written in the same language, the system can apply uniform data-type validation, required-field checks, invalid-name detection, and location-based error reporting. Rules are also easier to version, review, test, and compare when the DSL has appropriate tooling support.

## 5. Example: Describing a Shipping Policy with a DSL

Suppose an application needs to apply the three rules mentioned earlier: a base fee of 30,000 VND for orders under 1,000,000 VND, free shipping for orders meeting the threshold, and an additional 15,000 VND if the address is in a remote area.

An illustrative DSL could be written as follows:

```text
RULE standard_shipping
  WHEN order.subtotal < 1_000_000
  SET shipping.fee = 30_000

RULE free_shipping
  WHEN order.subtotal >= 1_000_000
  SET shipping.fee = 0

RULE remote_area_surcharge
  WHEN destination.zone == "remote"
  ADD 15_000 TO shipping.fee
```

This is a hypothetical syntax to illustrate the idea, not an existing language. For the DSL snippet to execute properly, the system must clearly define its semantics. In this example, we assume rules are evaluated in order of appearance; every rule whose condition is true is applied; `SET` assigns a value and `ADD` adds to the current value. The first two rules set the base fee, while the last rule adds a surcharge if applicable.

The same policy can be written in Python:

```python
def calculate_shipping_fee(order, destination):
    if order.subtotal >= 1_000_000:
        fee = 0
    else:
        fee = 30_000

    if destination.zone == "remote":
        fee += 15_000

    return fee
```

Both approaches can produce the same result. The difference is that the Python snippet directly describes program control steps, whereas the DSL uses `RULE`, `WHEN`, `SET`, and `ADD` concepts from the shipping-policy domain. If business staff frequently review or edit the rules, the DSL representation can be easier to discuss.

To process the DSL snippet, a system typically performs the following steps:

1. **Parsing:** reading the text and checking whether the structure follows the grammar.
2. **Semantic checking:** verifying that names like `order.subtotal` and `shipping.fee` exist, data types match, operators are allowed, and rules do not conflict with defined constraints.
3. **Generating an intermediate representation:** transforming the expression into a data structure, such as an Abstract Syntax Tree (AST), so the program can process it.
4. **Evaluating or transforming:** executing conditions and actions according to defined semantics, or compiling them into another form.
5. **Returning results and error information:** providing the calculated fee or indicating which rule failed, where it failed, and why.

This example shows that a DSL does not work automatically just because its syntax resembles natural language. A parser and processor that accurately understand its constructs are required.

## 6. Ways to Classify DSLs

There are two common classifications. They describe two different dimensions and are therefore not mutually exclusive.

### 6.1. External DSL vs. Embedded DSL

- **External DSL:** has its own syntax, usually parsed by a dedicated parser or tool. SQL and regex are familiar examples. Their syntax does not have to conform to the syntax of a host programming language.
- **Embedded (or internal) DSL:** is expressed inside a host language, leveraging that language's syntax and mechanisms. An embedded DSL can use method chaining, operators, or block structures to create a writing style that feels like its own language.

An external DSL allows independent control over syntax, but usually requires building a parser, editor support, and debugging tools. An embedded DSL can leverage the host language's ecosystem, though its syntax and authoring experience are somewhat constrained by that language.

### 6.2. Declarative DSL vs. Imperative DSL

- **Declarative:** describes the desired result, state, or conditions; the processor decides how to achieve them. SQL is generally considered declarative because a query specifies what data to retrieve without requiring the writer to spell out every data-traversal step.
- **Imperative:** describes steps or actions in sequence. An automation DSL might provide commands to execute each step of a workflow.

These two pairs of concepts should not be conflated. "External vs. embedded" refers to how a DSL is integrated and written; "declarative vs. imperative" refers to how behavior is described. An external DSL can be either declarative or imperative.

## 7. How Does a DSL Differ from Configuration Files, APIs, and Frameworks?

These concepts can be related, but they are not synonymous:

| Concept | Role | Relationship to DSL |
|---|---|---|
| Configuration file | Stores values and options to adjust a program | May just be plain data; if it has specialized syntax and semantics for describing domain rules, it can act as a DSL |
| API | Provides operations or entry points for other software to use | A fluent API can form an embedded DSL, but not every API is a DSL |
| Framework | Provides structure and mechanisms to build applications | A framework may include a DSL, but the framework itself is not necessarily a language |
| General-purpose language | Provides tools to build many types of programs | Can be used to implement or embed a DSL, but has a broader scope |

Therefore, not every YAML, JSON, or configuration snippet should be called a DSL. One must check whether that structure has a domain model, validity rules, and defined semantics.

## 8. When Should You Build or Use a DSL?

A DSL is usually worth considering when:

- A group of rules or tasks in the same domain appears repeatedly.
- Users need to express rules in business concepts rather than implementation details.
- There is a relatively stable set of operations and valid expressions can be clearly defined.
- Multiple people or systems need to read, verify, or share the same rules.
- Restricting expressive power helps reduce errors or control the actions users are allowed to request.

Conversely, a DSL may not be appropriate when the problem has only a few simple rules, when requirements change so constantly that the language must be modified frequently, or when a general-purpose language already expresses the logic clearly and maintainably. If you have to build a complex parser, debugger, documentation, and deployment tooling just to replace a few ordinary statements, the cost may outweigh the benefits.

### Questions to Ask Before Choosing a DSL

1. Is the problem domain clear enough to define its vocabulary and valid operations?
2. Will the people who need to read or edit the rules understand the concepts provided by the DSL?
3. Does the DSL measurably reduce errors, reduce duplication, or improve verifiability?
4. Who is responsible for developing, maintaining, testing, and versioning the DSL?
5. When syntax is wrong or rules conflict, can the system explain the error clearly enough for users to fix it?

## 9. Costs and Limitations to Consider

A DSL makes a domain easier to express, but creating a language also introduces an additional layer of software to maintain.

- **Design cost:** you must choose vocabulary, syntax, data types, operator precedence, and semantics for every construct. A readable syntax with ambiguous semantics leads to hard-to-find bugs.
- **Tooling cost:** a parser, validator, formatter, syntax highlighting, autocomplete, documentation, and debugging tools may all be needed when the DSL is widely used.
- **Limited expressive power:** operations outside the DSL's scope may require extending the language or calling into the host program. Continuously adding general-purpose features can make the DSL hard to understand and lose its initial advantages.
- **Change management:** changes to syntax or semantics can break existing rules. Versioning, compatibility rules, and migration paths are needed when the DSL is used across multiple systems.
- **Execution control:** access permissions, runtime duration, and resources must be bounded if expressions can trigger actions or process large datasets.

When designing a DSL, start from real scenarios in the domain and include only the necessary constructs. Each construct needs consistent meaning, understandable error messages, and test examples. A small language with clear rules is usually more useful than one with too many features that users find hard to predict.

## 10. Conclusion

A DSL is a language designed to effectively solve a group of problems within a specific domain. It helps express rules using concepts close to the field, reduces repetitive programming details, limits allowed operations, and enables consistent rule validation.

A DSL is a good fit when the benefits of specialized expression outweigh the costs of designing and maintaining the language and its tooling. When evaluating a DSL, start with the question: **who does this language help express which task more clearly, and how will the processor guarantee the meaning of those expressions?**
