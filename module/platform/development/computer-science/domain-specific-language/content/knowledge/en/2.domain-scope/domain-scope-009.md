# What a DSL Does Not Cover

A Domain-Specific Language (DSL) is created to express work within a defined problem domain. A narrow scope is what gives a DSL its value: users work with concepts close to their field instead of having to use a general-purpose language to express every operation.

However, a real-world problem domain usually sits inside a larger system. A DSL may describe data queries, UI layouts, routing rules, or infrastructure configurations, yet the application still needs to communicate with other systems, authenticate users, handle errors, operate, monitor, and meet organizational requirements. These parts may lie outside the scope the DSL was designed to address.

Understanding **what a DSL does not cover** helps use the language for its intended purpose, avoid unrealistic expectations, and design sensible integration boundaries. This does not mean every DSL lacks all of these capabilities. A DSL can extend into adjacent areas, provided the semantics, responsibilities, and costs of those extensions are clearly defined.

## 1. Domain Scope Is the Boundary of the DSL

A DSL is usually designed around three elements:

- **Domain concepts:** objects users care about, such as tables, columns, orders, server resources, routes, or UI components.
- **Domain rules:** valid conditions and relationships, such as data filtering conditions, dependencies between resources, or layout rules.
- **Domain operations:** actions users can request, such as querying, provisioning resources, applying styles, or running a workflow step.

These elements determine what is meaningful in the DSL. Statements outside that scope may lack corresponding syntax, lack defined interpretation, or be unprocessable by the execution engine.

For example, SQL provides a language to define and manipulate data in database management systems. It can query orders, update statuses, and define data constraints. Yet an ordinary SQL statement does not fully describe the screen a customer sees, customer support workflows, how a web application is deployed, or how staff handle a dispute.

A good DSL does not need to cover every activity of the organization using it. It needs to solve its chosen slice of work well and provide clear boundaries so the rest is handled by appropriate tools or components.

## 2. A DSL Does Not Replace a General-Purpose Programming Language

General-Purpose Programming Languages (GPLs) are designed to solve a wide variety of problems. They typically provide data structures, functions, modules, control flow, error handling, I/O, and library integration mechanisms.

A DSL can express a portion of work very effectively, yet usually does not provide all capabilities required to build a complete system.

### 2.1. Example: SQL and an Order Management Application

SQL can express fetching unpaid orders:

~~~sql
SELECT order_id, customer_id, total
FROM orders
WHERE status = 'PENDING';
~~~

The query specifies the data to retrieve. To build a complete feature for order-processing staff, the application still needs other parts:

- Authenticating staff and checking access permissions.
- Displaying the order list in a user interface.
- Allowing users to select an order and confirm an action.
- Calling a payment service or shipping service if the workflow requires it.
- Handling timeouts, network errors, and invalid responses.
- Recording action history and notifying outcomes.

SQL can participate in parts of the system, such as storing permissions, recording history, or updating data. However, SQL queries do not by themselves produce the entire user experience and business workflow above. The application needs a general-purpose language, framework, or dedicated services to coordinate those components.

### 2.2. DSLs and Host Languages

Some DSLs are embedded in a general-purpose programming language. That general-purpose language is often called the **host language**. Users write domain descriptions using DSL syntax, then use the host language to connect, control, or extend behavior.

Example of Gradle's Kotlin DSL:

~~~kotlin
tasks.register("packageApp") {
    dependsOn("compileJava")

    doLast {
        println("Packaging application")
    }
}
~~~

Gradle DSL describes tasks and dependency relationships. The `doLast` body contains Kotlin code executed when the task runs. When complex logic is needed, authors can use Kotlin capabilities or invoke a specialized tool.

This combination keeps the DSL focused on the software build domain while the host language handles general-purpose logic. However, it also means users need to understand the boundary between DSL syntax and host-language code.

## 3. A DSL Does Not Automatically Solve Adjacent Problem Domains

A real system typically combines multiple domains. A DSL created for one domain does not implicitly understand the concepts and rules of another domain.

### 3.1. Example: CSS and Application Interfaces

CSS describes how UI elements are presented:

~~~css
.notice {
  padding: 1rem;
  border: 1px solid #888;
  border-radius: 0.5rem;
}
~~~

This rule adjusts spacing, border, and corner radius of a component. It does not by itself decide:

- Whether the current user is allowed to see the notice.
- Which database supplies the notice content.
- When the notice is created or sent.
- Whether the user has read the notice yet.
- Which API needs to be called to update status.

Those tasks belong to application logic, data, and server-side services. CSS can interact with HTML and JavaScript in a web page, yet each technology retains its own role and semantics.

### 3.2. Example: Infrastructure DSLs and Application Behavior

An infrastructure management tool can use declarative configuration to describe required servers, networks, and storage resources. The tool can plan creating or updating those resources.

This does not guarantee that the application deployed on those servers will operate correctly on its own. Tasks such as handling business requests, validating input data, managing login sessions, sending emails, or computing results still belong to the application and its services.

Similarly, infrastructure configuration can specify server counts or load-balancing rules, yet cannot by itself prove that application code is bug-free or that user experience meets business requirements.

### 3.3. When a DSL Extends into Another Domain

A DSL can be extended to support concepts from an adjacent domain. For example, a deployment tool might provide configuration for servers, networks, environment variables, and post-deployment command steps.

When extending, determine:

- Which domain the new concepts belong to and how they relate to existing concepts.
- Which component is responsible for execution.
- Which rules are inherited and which need separate definition.
- How errors are reported when two configuration sections conflict.
- What knowledge users need in order to use the extension.

Continuously adding unrelated capabilities causes a DSL to lose focus and become hard to learn, hard to test, and hard to maintain.

## 4. A DSL Does Not Automatically Guarantee Non-Functional Qualities

DSLs generally help express functional aspects of a domain, yet a system must also satisfy non-functional requirements such as performance, security, reliability, scalability, observability, and resilience.

Some DSLs can provide configuration related to these requirements. For example, an infrastructure DSL may allow choosing service replica counts; a query DSL may express result limits; a routing DSL may configure timeouts. Even so, having a configuration property does not mean the system is automatically guaranteed the corresponding quality.

### 4.1. Performance

A syntactically valid query can still run slowly due to large data volumes, unsuitable indexes, stale statistics, or poor execution plans.

~~~sql
SELECT *
FROM transactions
WHERE customer_id = 12345;
~~~

The query expresses the filtering goal accurately, yet performance depends on table structure, record count, indexes, statistics, and how the database management system executes it. A query DSL does not by itself guarantee that a query meets a specific latency threshold.

It is necessary to measure against realistic data and environments, analyze execution plans, and optimize at the right component.

### 4.2. Security

A configuration can be syntactically valid yet grant overly broad permissions. A query can return technically accurate data that the current user should not be allowed to view.

For example, filtering by order status does not replace checking whether the user has permission to access that order. Authentication and authorization must be enforced at the responsible layer, such as the application, identity service, or database security policies.

A DSL can provide ways to describe security policies, yet the system must still verify how policies are enforced, their blast radius, and potential privilege bypasses.

### 4.3. Reliability and Resilience

A DSL may describe replica counts, timeouts, or retry policies. Yet resilience also depends on the state of services, data, networks, failure domains, and how partial failures are handled.

For example, automatically retrying a payment request can charge twice if the service lacks idempotency mechanisms. Simply adding a retry configuration does not solve the whole problem. Proper design for idempotency, transaction keys, state tracking, and handling uncertain outcomes is required.

### 4.4. Observability and Operations

Configuration describing a system does not replace collecting logs, metrics, traces, alerts, and incident response procedures. A service can be deployed successfully yet remain hard to operate if there are no signals to detect failures or runbooks to resolve them.

These requirements must be designed alongside the system. A DSL may support configuring part of them, yet operational responsibility also involves the platform and people.

## 5. A DSL Does Not Automatically Understand Full Business Context

A DSL can process only the concepts, data, and rules that have been defined or supplied to the execution engine. It does not automatically infer organizational intent or resolve every exception in actual operations.

For example, a rule may express that orders above a certain amount require approval. Yet to determine whether that rule is appropriate, the organization must still clarify:

- Whether the amount is calculated before or after tax and discounts.
- Who has authority to approve.
- Which exchange rate converts multi-currency orders.
- What happens when the approver is absent.
- Whether exceptions exist for special customers or product categories.
- Which details must be retained for audit purposes.

If these concepts are not yet defined, a DSL cannot invent an accurate policy on its own. Designers must clarify requirements with domain experts and turn those decisions into verifiable rules.

### 5.1. Input Data May Be Incomplete or Wrong

A DSL can check structure and data types, yet formally valid data is not necessarily business-valid.

For example, a date field may contain a valid date that is nonetheless a delivery date earlier than the order date. A customer code may match the expected format yet not exist in the system. An order may have a valid total amount that does not match its line items.

Distinguish among:

- **Syntax checking:** does the statement follow the language's structure?
- **Type and structural checking:** do values match expected types, fields, and formats?
- **Domain constraint checking:** does data satisfy business rules?
- **Contextual checking:** is the operation appropriate given current state and user permissions?

A DSL can support multiple validation levels, yet the validation scope must be clearly defined. Successful parsing must never be treated as proof that data or business logic is correct.

## 6. A DSL Does Not Automatically Manage All External Effects

During execution, a DSL program may need to interact with databases, filesystems, APIs, networks, message queues, or third-party services. A DSL typically describes requirements at the domain level, while actual communication is handled by the execution engine, libraries, or platform.

Issues that may lie outside a DSL's scope include:

- Credentials and lifecycle of access keys.
- Network connectivity, DNS, proxies, and TLS certificates.
- Rate limits, quotas, and costs of external services.
- Timeouts, retries, and handling indeterminate responses.
- Consistency across multiple systems.
- Cases where an operation took place on an external system but the response was lost.

For example, a workflow DSL may describe a step sending a request to a shipping service. That statement does not by itself ensure the shipping service is up, credentials are valid, or the request is not processed twice.

It is necessary to determine which component manages connectivity, errors, security, and consistency. Even if a DSL hides all of these details, its documentation must still explain behavior when external systems fail.

## 7. A DSL Does Not Automatically Define Transaction Boundaries and Consistency

In systems with multiple related operations, correct outcomes also depend on how operations are coordinated.

For example, an ordering workflow may include:

1. Creating the order.
2. Reserving inventory.
3. Collecting payment.
4. Creating a shipping request.
5. Sending a customer notification.

If payment collection succeeds while creating the shipment fails, the system must decide which state to keep the order in, whether to refund or retry, and how to avoid creating duplicate shipping requests.

A DSL may describe step ordering or certain transaction policies. Yet guarantees of atomicity, isolation, consistency, and durability depend on the transaction model and execution platform. A database transaction typically covers only a single resource boundary; it does not automatically form an atomic transaction across multiple independent services.

For distributed workflows, the system may need mechanisms such as sagas, compensating actions, idempotency keys, outbox patterns, or event processing. Choosing the right mechanism is an architectural and business decision, not merely a DSL syntax issue.

## 8. A DSL Does Not Replace Testing, Documentation, and Development Workflows

A DSL can help express requirements consistently and enable configuration checks. However, it does not by itself prove that the entire system operates correctly.

Supporting activities must be considered:

- **Unit testing:** verifying logic or components in small scope.
- **Integration testing:** verifying interactions among the DSL, execution engine, and external systems.
- **End-to-end testing:** verifying actual workflows from start to finish.
- **Security testing:** verifying permissions, sensitive data protection, and access paths.
- **Performance testing:** measuring response times, throughput, and resource utilization.
- **Version management:** tracking changes to the DSL, configurations, and semantics.
- **Operational documentation:** explaining how to deploy, monitor, and recover from failures.

For example, CI configuration can describe steps for running tests, yet the configuration itself does not guarantee those tests cover enough cases. A deployment configuration may be valid yet still cause outages if changes are incompatible with the application version or existing data.

A DSL is part of the development process. Final quality must be verified through testing and real-world operation.

## 9. Signs That a Requirement Lies Outside the DSL

When using a DSL, requirements exceeding the current scope can be recognized through several signs:

| Sign | Potential issue | Remedy |
| --- | --- | --- |
| Need a concept absent from the DSL | No expression with clear semantics exists | Consider extending the DSL if the concept belongs to the domain |
| Must write extensive workaround code around a simple config | DSL lacks suitable integration points or extensibility | Use an API, plugin, or host language |
| Same DSL is used to drive multiple unrelated domains | Language scope is too broad and hard to understand | Split into smaller DSLs or define module boundaries |
| Valid statement yields business-wrong results | Missing constraints or missing context | Add domain rules and data validation |
| Configuration succeeds yet system fails operational requirements | Missing non-functional checks or platform capacity | Add monitoring, testing, and operational policies |
| Cannot handle external system failures | Integration responsibilities are unclear | Define timeouts, retries, compensation, and indeterminate-state handling |
| Users frequently escape the DSL to write general-purpose code | DSL no longer fits the majority of requested tasks | Consider a general-purpose language or redesign boundaries |

Not every sign calls for extending the DSL. If a requirement is a rare operation belonging to another component's responsibility, calling an API or using a specialized tool is often more reasonable.

## 10. How to Design DSL Boundaries

When building a DSL, define scope from the beginning and document what is supported, what is delegated, and what lies outside its goals.

### 10.1. Identify Users and Primary Tasks

Answer the following questions:

- Who will write and read the DSL?
- What tasks are they solving?
- Which concepts appear frequently?
- What outputs need to be validated or executed?
- Which operations require special permissions?

A DSL for data analysts may prioritize queries and data transformations. A DSL for infrastructure engineers may prioritize resources and dependencies. Do not bring an entire general-purpose language's syntax into a DSL simply because it is possible.

### 10.2. Explicitly Document Supported and Unsupported Parts

Language documentation should clearly state:

- Supported objects, statements, and data types.
- Constraints and evaluation rules.
- Actions with side effects.
- Limits regarding resources, environments, and integration.
- How unsupported syntax or features are handled.
- Responsibilities delegated to the host language, runtime, or other services.

Error messages should indicate location and cause so users know whether a statement has a syntax error, type error, domain rule violation, or requests a nonexistent capability.

### 10.3. Choose Suitable Extension Mechanisms

There are several ways to connect a DSL with the rest of the system:

**Use APIs or libraries:** keep the DSL scope small; the application calls APIs to perform general-purpose tasks or tasks in other domains.

**Embed the DSL in a host language:** use DSL syntax for domain descriptions and the host language for control logic, integration, or exception handling.

**Use plugins or extensions:** allow adding capabilities modularly, with clear contracts for data types, lifecycle, and execution permissions.

**Combine multiple DSLs:** each DSL handles one domain, and an integration layer or higher-level workflow coordinates them.

No single mechanism fits every system. The choice depends on users, complexity, safety requirements, and deployment approach.

### 10.4. Avoid Unbounded Expansion

Every new feature adds design cost for syntax, semantic definition, testing, documentation, and backward compatibility. Before adding a capability, determine:

- Do many users need this capability?
- Does it belong to the same problem domain?
- Can it be solved with existing APIs or plugins?
- Does it create ambiguous expressions or conflicts?
- Can the execution engine reliably support and test that behavior?

A focused DSL with good boundaries is generally easier to learn and maintain than a DSL attempting to become a tool for everything.

## 11. Comprehensive Example: Query DSL in an E-Commerce System

Suppose a development team builds an internal DSL for data analysts. The DSL allows selecting datasets, filtering orders, grouping by customer, and summing revenue.

A hypothetical description might look like this:

~~~text
dataset orders
where status == "PAID"
group by customer_id
calculate revenue = sum(total)
sort by revenue descending
~~~

This DSL can cover querying and aggregating order data. For the system to be usable in a real environment, many responsibilities remain to be handled:

| Responsibility | What can the query DSL do? | Component typically responsible |
| --- | --- | --- |
| Selecting and aggregating data | Express datasets, conditions, and calculations | Query execution engine and database |
| User authentication | May reference roles or policies if designed to | Identity and access control system |
| Protecting sensitive data | May support filtering or masking rules | Security layer, data policies, and database |
| Rendering reports | Not the primary goal of a query DSL | Reporting application or UI |
| Scheduling report runs | May describe schedule parameters if supported by DSL | Scheduler or workflow system |
| Emailing reports | May request an action if integrated | Email service and orchestrator |
| Tracking errors and performance | May emit execution telemetry | Logging, metrics, tracing, and monitoring systems |

The table above separates expressive capability from execution responsibility. A product may integrate all these features into a single interface, yet that does not automatically make them part of the query DSL's semantics.

If the team decides to add syntax for emailing reports, they must clearly decide whether this is an extension of the DSL or a step in a separate workflow DSL. They must specify which users are permitted to send, how recipient addresses are validated, how sensitive data is handled, and how failures in the email service behave. Simply adding a `send` keyword does not address these requirements.

## 12. Conclusion

A DSL is valuable because it focuses on a single problem domain and provides expressions close to that domain's concepts. Its scope does not implicitly encompass all application logic, adjacent business domains, non-functional requirements, system integration, operations, and human decisions.

A DSL can be extended or combined with general-purpose languages, APIs, plugins, and other DSLs. When doing so, clearly state who is responsible for each part, which semantics are guaranteed, and which limits remain.

When encountering a new requirement, determine whether it belongs to the domain the DSL serves, whether the DSL has sufficient information to express it accurately, and which component is responsible for execution. If the requirement lies outside scope, route it to the appropriate tool or component; extend the DSL only when the new capability truly serves the domain and can be clearly defined, tested, and maintained.
