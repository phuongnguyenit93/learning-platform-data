# Boundaries of a DSL

A Domain-Specific Language (DSL) is designed to describe and solve a class of problems within a specific domain. A DSL's boundaries define the problem domain the language seeks to express, the concepts and operations considered valid, and how the DSL interacts with external programs and environments. Defining clear boundaries keeps the language focused, easy to learn, and easy to control; boundaries that are too narrow force users to frequently escape into another language, whereas boundaries that are too broad gradually turn the DSL into a hard-to-maintain general-purpose language.

## 1. Boundaries Start from the Problem Domain

The problem domain is the area users need to model. It may be relational data querying, UI description, infrastructure configuration, building data processing pipelines, or expressing business rules. A DSL selects a portion of that domain to provide concise expressions close to the language of experts.

When defining scope, clarify:

- **Objects:** which entities exist in the domain, such as tables and columns in a database, or services and network ports in a deployment system.
- **Attributes:** which characteristics users can declare, such as data type, replica count, state, or limits.
- **Operations:** which actions the DSL permits, such as filtering, joining, deploying, or validating.
- **Rules and invariants:** which conditions must always hold true, such as a primary key column not allowing duplicates or a service requiring a valid port configuration.
- **Users and goals:** who writes DSL programs, what tasks they need to complete, and at what level they need to understand results.

Domain scope also includes what the DSL deliberately chooses not to model. For instance, a DSL describing a deployment workflow may focus on services, versions, resources, health checks, and deployment order. Editing images, managing personal documents, or performing arbitrary computations do not belong to that language's scope, even if syntax could technically be written to support them.

## 2. Distinguishing a DSL from a General-Purpose Language

A General-Purpose Language (GPL) such as Java, Python, or C# is designed to express many kinds of algorithms and applications. A DSL focuses on a narrower domain and typically provides direct concepts of that domain.

| Aspect | DSL | General-Purpose Language |
|---|---|---|
| Goal | Solve a set of tasks within a defined domain | Build many different kinds of programs |
| Vocabulary | Concepts close to the business or specialty | General programming concepts like variables, functions, types, and control structures |
| Expression style | Optimized for frequent operations in the domain | Flexible for many algorithms and architectures |
| Primary users | Domain experts, analysts, or programmers working in the domain | Programmers and software engineers across many fields |
| Limits | Intentionally limits what can be expressed | Broader expressive scope, often requiring more structure |

For example, SQL expresses queries and operations on relational data. Authors can describe the data to retrieve, filter conditions, and how to group data without manually writing loops to scan every record. However, SQL is not meant to replace the entire language used to build interfaces, manage application lifecycles, or handle every operating system task.

The difference lies in prioritized purpose and scope, not merely syntax size. A DSL can have many features, and a GPL can be used in a specific domain; what decides is which concepts the language is designed around and how it intentionally restricts expression.

## 3. Layers of Boundaries in a DSL

DSL boundaries are not just a feature checklist. They appear across multiple layers in the process of writing, checking, and executing a description.

### 3.1. Syntactic Boundaries

Syntax specifies which textual structures are accepted. It covers keywords, operators, expressions, delimiters, and how components combine. A parser uses these rules to determine the structure of a DSL program, typically producing an Abstract Syntax Tree (AST).

For example, a service configuration DSL might accept `service`, `replicas`, and `port` constructs. If a user places `replicas` in an invalid position or omits a closing block brace, the program fails to pass the syntactic boundary. Syntax should reflect how domain experts think and make errors easy to spot.

### 3.2. Semantic Boundaries

A program can be syntactically correct yet still meaningless or invalid within the domain. Semantics defines the meaning of constructs and the conditions they must satisfy.

For example, `replicas = -2` may be accepted by the parser if the value is read as an integer, yet domain rules may require the replica count to be greater than or equal to zero. Similarly, a reference to an undeclared service may be syntactically valid yet semantically wrong.

Semantic boundaries are typically enforced through type checking, reference checking, value domain validation, and invariant checking. Separating syntax errors from semantic errors makes error messages more specific and helps users understand why their description is invalid.

### 3.3. Execution Boundaries

Execution boundaries define what effects a DSL program can cause. A DSL may be interpreted directly, compiled into code of another language, translated into configuration for a system, or executed by a specialized engine.

A DSL that only describes charts may generate geometric data or images. An infrastructure deployment DSL may provision resources, modify configurations, and call external services. These two DSLs have vastly different levels of impact. Therefore, it is necessary to clearly specify which operations are allowed, which resources can be accessed, and where errors are handled.

### 3.4. Integration Boundaries

Many DSLs do not operate in isolation; instead, they are embedded in a host language or invoked from another application. Integration boundaries specify how data, functions, types, and errors are passed back and forth.

An embedded DSL can leverage the syntax and type system of its host language. A standalone DSL may have its own parser, checker, and runtime. Whichever approach is chosen, the interface between the DSL and its environment needs a clear contract: what shape inputs take, what shape outputs take, how exceptions are represented, and which component is responsible for executing external side effects.

## 4. Determining What Belongs and Does Not Belong in the DSL

A new requirement does not automatically become a DSL feature just because users want to perform it in the same file. Evaluate the requirement using these questions:

1. Does the requirement occur frequently in domain work?
2. Can it be described using concepts that domain experts understand directly?
3. Are there specific rules or invariants that the DSL can check and protect?
4. Does the new feature make existing programs harder to read or less predictable?
5. Could the requirement be handled better in the host language, a library, or an external tool?

If an operation is core, repetitive, and clearly meaningful in the domain, including it in the DSL usually makes programs easier to understand. If the operation is generic, rare, or belongs to another system's responsibility, consider keeping it at the integration layer.

For instance, in a data query DSL, filtering, grouping, and joining tables are core operations. Sending notification emails after a query completes may belong to the application using the DSL. The application can receive query results and call an email library, rather than expanding the query DSL into a language that automates every task.

## 5. Consequences of Boundaries Being Too Narrow or Too Broad

**Boundaries too narrow** leave the DSL lacking common domain operations. Users must constantly switch to host language code, manually handle details the DSL could have hidden, or build many small, inconsistent extensions. As a result, readability and productivity gains diminish.

**Boundaries too broad** cause the DSL to accumulate loosely related features, offer multiple ways to do the same thing, and struggle to maintain consistent rules. Users must learn a complex system while domain concepts no longer stand out. If a DSL begins needing variables, loops, general-purpose functions, memory management, and numerous constructs untied to the domain, the design team should examine whether a GPL or an embedded DSL is more suitable.

Some DSLs provide an escape hatch to call host language code for special cases. This is a useful balance when the interface is clearly controlled. However, if most work requires using the escape hatch, that may indicate the DSL scope was not properly defined.

## 6. Example: Boundaries of a Service Deployment DSL

Suppose a team builds a DSL to describe how an application's services are deployed. A simple description might look like this:

```text
application "shop" {
    service "api" {
        image = "shop-api:2.4"
        replicas = 3
        port = 8080
    }

    service "worker" {
        image = "shop-worker:2.4"
        replicas = 2
    }
}
```

The concepts `application`, `service`, `image`, `replicas`, and `port` belong to the deployment domain. The DSL can validate service names, image formats, replica counts, and port validity. The execution engine can translate this description into configuration understood by the deployment platform.

Within that scope, certain requirements can be considered appropriate:

- Declaring service resources and replica counts.
- Defining ports, configuration variables, and health checks.
- Declaring dependency relationships among services.
- Validating deployment rules prior to applying changes.

Tasks such as editing application source code, managing HR accounts, or writing image-processing algorithms are not direct responsibilities of this DSL. They can be handled by other tools and connected to the deployment pipeline through a defined interface.

The example also shows that syntax is only one part of the boundary. Two descriptions with identical structure can still differ in validity if one references a nonexistent service or sets a replica count outside platform-allowed limits. The semantic checker and the execution engine must enforce the same domain model to avoid inconsistent results.

## 7. Maintaining Boundaries as the DSL Evolves

The problem domain can change over time. When a new requirement arrives, the development team should evaluate whether it belongs to the DSL's core responsibility, then assess impacts on syntax, semantics, runtime, and integration interfaces.

A change that expands boundaries can invalidate old programs or alter their meaning. Therefore, compatibility, language versioning, error messages, and migration paths for legacy configurations must be considered. DSL documentation should clearly state supported concepts, known limits, and how to connect with external tools.

A DSL can be extended via modules or plugins when multiple teams need specialized concepts. Each extension needs a clear scope and contract so it does not blur the core language's meaning. Unrelated extensions should be kept independent rather than putting everything into a single shared syntax.

When designing or evaluating a DSL, start from users' actual work, identify core concepts and rules, and decide where the DSL stops and where the host language or external systems take over. A well-drawn boundary helps users express domain work accurately with minimal unnecessary detail, while keeping program behavior clear and predictable.
