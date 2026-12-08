# DSL vs. General-Purpose Languages

In computer science, a programming language can be designed to solve many types of problems, or focused on expressing a specific group of tasks. These two design directions are commonly referred to as **General-Purpose Languages** (*GPL*) and **Domain-Specific Languages** (*DSL*).

The core difference lies in **scope and design purpose**. A general-purpose language provides general tools for building many types of programs. A DSL provides expressions close to the concepts of a single field, helping users describe work in that field more concisely and clearly.

## 1. What Is a General-Purpose Language?

A general-purpose language is designed to be usable across many different fields. With a language such as Python, Java, C#, or C++, developers can build web applications, process data, write command-line tools, develop games, control devices, or implement algorithms.

To support a broad scope, a general-purpose language typically provides a general set of constructs, such as:

- Variables and data types to represent information.
- Conditional statements and loops to control execution flow.
- Functions, classes, and modules to organize programs.
- Data structures and error-handling mechanisms.
- Libraries and interfaces to connect with the operating system, network, databases, or other services.

These components are not tightly coupled to a single domain. Developers combine them in ways suited to the problem they are solving.

For example, Python can be used to read files, call APIs, analyze data, or build servers. The language itself does not restrict the writer to any single one of those tasks.

## 2. What Is a DSL?

A DSL is a language whose syntax, concepts, and rules are designed around a specific **problem domain** (*domain*). That domain could be querying data, formatting documents, describing UIs, configuring infrastructure, building software, or testing.

Some common examples:

| DSL | Domain of Use | Primary Expression |
|---|---|---|
| SQL | Querying and manipulating relational data | Selecting tables, columns, conditions, and how to group or sort data |
| CSS | Web interface presentation | Selecting elements and declaring display rules |
| Regular expressions (regex) | Searching and validating text patterns | Describing character sequences to match |
| Makefile | Automating the build process | Declaring targets, dependencies, and commands to run |
| Terraform's HCL | Describing infrastructure | Declaring resources and desired configuration |

These examples use different writing styles, yet all have vocabulary and constructs tied to a specific task. Users express intent within that domain instead of having to construct every step out of general-purpose constructs.

For example, in SQL, `SELECT`, `FROM`, `WHERE`, and `ORDER BY` directly represent query operations. Readers can recognize the statement's purpose without inspecting a loop iterating over each record.

## 3. Comparing DSLs and General-Purpose Languages

| Criterion | DSL | General-Purpose Language |
|---|---|---|
| Scope | Focuses on one domain or a group of related tasks | Targets many types of domains and problems |
| Design goal | Express domain concepts naturally, concisely, and with rules | Provide a general foundation for building many types of software |
| Vocabulary | Usually uses domain terminology and concepts | Uses general programming concepts such as variables, functions, types, and control flow |
| Style of description | Can focus on describing results, rules, configurations, or models | Can describe arbitrary algorithms, state, and execution workflows |
| Flexibility | Convenient within its designed scope; may struggle to express things outside the domain | More flexible when solving new problems or combining multiple fields |
| Users | May target domain experts, developers, or both | Primarily targets people who build and maintain software |
| Execution tooling | Usually requires a domain-specific parser, interpreter, engine, or tool | Usually has a general-purpose compiler or runtime along with a library ecosystem |

These are design tendencies, not an absolute checklist of rules. A DSL can have complex features, and a general-purpose language can still provide libraries that enable domain-specific coding styles.

### 3.1. Scope and Expressive Power

A general-purpose language tries to provide building blocks that can be combined to solve many types of problems. In return, the writer often has to combine multiple constructs themselves to express a domain-specific operation.

A DSL narrows its scope to make domain operations direct. An SQL query can express filtering, column selection, and sorting in one short construct. A regex expression can describe a text pattern using symbols dedicated to string matching.

This brevity is advantageous when tasks are repetitive and domain concepts are clear. However, if a requirement falls outside the DSL's scope, users may need to combine the DSL with another language or move that processing to a general-purpose program.

### 3.2. Vocabulary and Level of Abstraction

A DSL usually names concepts that practitioners in the field are already familiar with. For example, SQL uses tables, rows, columns, and joins. CSS uses selectors, properties, and values to describe presentation.

A general-purpose language provides programming-level concepts. The writer may need to represent a business concept using data types, functions, classes, or control structures. This approach offers high customizability, though it sometimes creates a gap between how domain experts think and how the program is written.

### 3.3. Control Over How Execution Happens

A DSL can let users describe **what they want** so the domain engine decides **how to execute it**. SQL is a typical example: the query describes the data to retrieve; the database management system can choose a suitable execution plan.

In a general-purpose language, developers usually have more direct control over processing steps, operation order, and program state. This is a tendency rather than a hard boundary: general-purpose languages also have declarative libraries, and DSLs can allow describing detailed execution workflows.

## 4. One Problem, Two Ways to Express It

Suppose we need to get the names and salaries of employees in the `Engineering` department whose salary is greater than 50,000, sorted by salary in descending order.

With SQL, the requirement can be written as follows:

```sql
SELECT name, salary
FROM employees
WHERE department = 'Engineering'
  AND salary > 50000
ORDER BY salary DESC;
```

The statement directly uses data-query concepts: source table, filter condition, columns to retrieve, and result ordering.

With Python, it can be written in a more general way as follows:

```python
result = sorted(
    (
        {"name": employee["name"], "salary": employee["salary"]}
        for employee in employees
        if employee["department"] == "Engineering"
        and employee["salary"] > 50000
    ),
    key=lambda employee: employee["salary"],
    reverse=True,
)
```

The Python snippet shows how data is iterated over, conditions are checked, result records are constructed, and the list is sorted. Python can perform many tasks beyond this query, so its constructs are not restricted to the database domain.

Both snippets express the same requirement at two different levels of abstraction. SQL provides syntax dedicated to querying and delegates execution optimization to the database management system. Python provides general-purpose constructs for developers to organize processing steps. In a real application, Python can easily send the SQL query to the database and then continue processing the results.

## 5. External DSLs and Embedded DSLs

DSLs can be implemented in several ways. Two commonly discussed forms are external DSLs and embedded/internal DSLs.

An **external DSL** has its own syntax and is typically parsed or executed by a specialized tool. SQL, CSS, regex, and Terraform configurations are familiar examples. DSL files can be written, checked, and run using tools specific to that domain.

An **embedded DSL** is expressed inside a *host language*, usually through the host language's syntax, functions, objects, or APIs. For example, a library can provide function calls named closely after business concepts so users can describe queries, web routes, or test scenarios. Because it shares the host language's environment, an embedded DSL typically leverages existing compilers, data types, libraries, and debugging tools.

The boundary between these two forms is not always sharp. An embedded DSL can look like its own language, while an external DSL can still call or be called from a program written in a general-purpose language.

## 6. Why Do We Need DSLs?

A DSL is useful when a domain has stable concepts and users frequently need to describe the same kinds of rules or operations.

**Common benefits:**

- **Expresses intent in the domain's language:** command names and constructs are close to how experts describe the work.
- **Reduces boilerplate code:** one specialized construct can replace many general processing steps.
- **Easy to read and discuss:** domain practitioners can read or discuss rules without tracking every implementation detail.
- **Contextual validation:** tools can detect invalid configurations or statements based on domain rules.
- **Restricted operations:** a DSL can allow only necessary actions, making configurations easier to control.

**Costs and limitations to consider:**

- **Narrow scope:** new requirements outside the domain can be hard to express.
- **Tooling build cost:** a custom DSL may require a parser, validator, runtime, documentation, and development environment.
- **Separate learning curve:** users still have to learn the DSL's syntax, rules, and tools.
- **Integration and debugging:** mechanisms are needed to connect with existing languages, systems, and workflows.
- **Ecosystem dependency:** tool quality, compatibility, and long-term support directly affect DSL adoption.

Thus, a DSL does not automatically make a system simpler. Its value depends on whether the benefits of expressing work in the domain outweigh the costs of designing, maintaining, and integrating it.

## 7. When to Use a DSL vs. When to Use a General-Purpose Language?

A DSL is appropriate when the work has a relatively clear scope, repeats frequently, and has a shared set of concepts that users need to express. For example, querying data typically uses SQL; describing web page styling typically uses CSS; describing infrastructure resources can use Terraform's HCL.

A general-purpose language is appropriate when building new algorithms, coordinating multiple systems, handling complex logic, or combining multiple fields. Python, Java, or C# can serve as the base language to build an application while invoking specialized DSLs when needed.

In many systems, a good choice is to **combine both**. For instance, a Java application can use SQL to query data; a Python tool can read configurations, call APIs, and generate CSS files. The general-purpose language orchestrates the entire program, while DSLs express the parts with specialized rules.

When deciding whether to create a new DSL, consider the following questions:

1. Is the problem domain clear and stable enough to define its own vocabulary, syntax, and rules?
2. Do multiple people need to describe the same kind of operations without wanting to write general-purpose code?
3. Does the DSL reduce errors or make rules easier to read than a regular API or library?
4. Can the team maintain the parser, validator, documentation, tooling, and compatibility over time?

If a library or simple configuration already meets the need well, creating an additional language may not yield enough benefit.

## 8. Common Misconceptions

**A DSL does not have to be short or easy to learn.** A DSL can have complex syntax, many rules, and specialized tooling. Its goal is to fit the domain, not necessarily to minimize character count or difficulty.

**A DSL is not only for non-programmers.** Many DSLs are used daily by developers to query data, configure builds, write tests, or describe infrastructure.

**A general-purpose language can still be specialized within a project.** The fact that a team uses Python exclusively for data processing does not turn Python into a DSL; Python's design scope remains general-purpose.

**The boundary between a DSL and a GPL is not based solely on computational power.** A DSL can support very powerful expressions and logic. What decides the distinction is whether the language is designed around a specific domain or aimed at many different domains.

**One system can use multiple languages.** Combining DSLs with general-purpose languages is common practice, because each type of language handles the part of the work it expresses most effectively.

## 9. Key Takeaways

- General-purpose languages provide broad constructs for building many kinds of software.
- A DSL focuses on a single domain and provides syntax, vocabulary, or models suited to work in that domain.
- DSLs often make specialized rules more concise, readable, and checkable; in return, their scope and ecosystem may be narrower.
- The two language types complement each other. An application can use a general-purpose language for orchestration and DSLs to describe specialized tasks.

## 10. Self-Check Questions

1. Why is Python considered a general-purpose language even if it is used primarily for data analysis in a project?
2. Through which keywords and concepts does SQL demonstrate domain specificity?
3. State one benefit and one cost of building a custom DSL for a field.
4. In an employee management application, which parts could use a general-purpose language and which parts could use a DSL?
5. Why is combining a DSL with a general-purpose language often more useful than trying to use a single language type for every job?
