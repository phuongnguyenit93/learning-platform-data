# Choosing Vocabulary, Concepts, and Expressive Level by User Role

A Domain-Specific Language (DSL) is a language designed to describe a problem domain or a specific group of tasks. A good DSL helps users express what they need using concepts familiar from their work. It does not force users to understand every detail of the underlying engine, database, framework, or infrastructure.

DSL design therefore starts with the users and the decisions they need to make—not with picking YAML, JSON, or a parser. Vocabulary, concepts, and expressive level must match the tasks, knowledge, permissions, and responsibilities of the person writing the specification. The same requirement may need different forms of expression for business experts, programmers, and operators.

In declarative programming, a DSL can describe queries, rules, constraints, data pipelines, policies, or desired states. The author states the desired outcome or conditions; the engine interprets the specification, plans, and executes. The DSL must clearly define the boundary between what the user declares and the behavior the engine is responsible for.

## 1. Start from the Users and Their Work

No single DSL is optimal for every user group. Before choosing vocabulary, determine who writes specifications, who reads them, who approves them, and who is accountable when outcomes are wrong.

| User | Primary task | What they need to see |
|---|---|---|
| Business expert | Express policies, conditions, and exceptions | Business terms, realistic examples, reasons for approval/rejection |
| Data analyst | Select data, filter, and aggregate | Data fields, filters, groupings, aggregations |
| Programmer | Integrate the DSL into applications | Data types, APIs, ASTs, validation, testability |
| Operator | Configure and tune environments | Resources, limits, states, errors, deployment impact |
| Administrator / policy owner | Control permissions and changes | Scope of application, audit, approval, versioning, rollback |

A business expert may understand "priority order" without knowing `customer.priority_flag = true`. An operator may understand "three replicas" without wanting to write raw Deployment API structures directly. A programmer, on the other hand, needs to know exactly which fields are bound, what data types they have, and where errors are reported.

### Analyze Tasks Before Interviewing for Vocabulary

Ask users:

- What do they need to describe: queries, policies, workflows, or desired states?
- Which nouns and verbs do they naturally use when explaining their work?
- Do they need to write from scratch or mostly edit existing templates?
- Do they understand nested structures, Boolean expressions, and data types?
- Do they need to preview expected results before applying changes?
- Which mistakes carry major consequences and must be prevented?
- What degree of expressive power do they need?
- Who will read and maintain the specifications six months from now?

Observe how they currently solve their tasks. The vocabulary users actually use is usually more reliable than terms invented by the engineering team in a meeting room.

## 2. Use the Ubiquitous Language of the Domain

In Domain-Driven Design, Ubiquitous Language is the shared language used consistently by the development team and domain experts in communication, models, and source code.

A DSL should reflect this shared language:

- Use the same name for the same concept.
- Avoid using one word for multiple different meanings.
- Distinguish between states, actions, conditions, and outcomes.
- Keep business exceptions and boundaries in the model.
- Avoid letting internal database field names dictate the public vocabulary.

For example, a sales system has these concepts:

| Domain term | Meaning to align on |
|---|---|
| Paid order | Payment has been successfully confirmed |
| Accepted order | Order passed business checks to proceed |
| Ready-to-ship order | Goods are prepared and delivery conditions are met |
| Priority customer | Customer holds a specific membership or policy |
| Service region | Area where the delivery method is supported |

Avoid using "processed" if users might interpret it as paid, packed, or shipped. Ambiguous terms leak into the DSL and make results hard to explain.

### Create a Glossary with Examples and Counterexamples

A good glossary does more than state definitions. It should include:

- Official name.
- Business definition.
- Valid examples.
- Near-miss invalid cases.
- Concept owner.
- Relationships with other concepts.

For instance, "paid order" must be distinguished from "payment requested" and "accepted by payment gateway." These states may differ in timing and guarantees.

## 3. Choose Meaningful Nouns, Verbs, and Operators

DSL vocabulary typically consists of:

- **Nouns:** `Order`, `Customer`, `Product`, `Region`, `Replica`, `Dataset`.
- **Attributes:** `status`, `total`, `delivery method`, `capacity`.
- **Verbs:** `include`, `exclude`, `require`, `match`, `group`, `sort`, `ensure`.
- **Operators:** `equals`, `greater than`, `within`, `before`, `and`, `or`, `not`.
- **Domain values:** `PAID`, `CANCELLED`, `PRIORITY`, `HOME_DELIVERY`.

Names should clarify target and intent. For example:

~~~text
include orders where status is PAID
~~~

is easier to read than:

~~~text
select rows where st = 2
~~~

but only if `orders`, `status`, and `PAID` are genuinely stable concepts for the users.

### Match Verbs to Operation Types

Do not mix verbs that denote querying with verbs that denote state mutation:

| Intent | Suitable verbs | Example |
|---|---|---|
| Read data | `find`, `select`, `list`, `show` | Find paid orders |
| Check conditions | `require`, `match`, `validate` | Require an active customer |
| Compute | `calculate`, `derive`, `aggregate` | Calculate order total |
| Request change | `create`, `reserve`, `release`, `ensure` | Reserve inventory |
| Describe desired state | `ensure`, `maintain`, `declare` | Ensure three replicas |

The verb `ensure` may imply that a controller will continuously reconcile until the state is reached. The verb `create` usually describes a specific request to create something new. These two terms are not interchangeable in every DSL.

### Avoid Cryptic Abbreviations

Names like `ordSt`, `custFlg`, or `pmtOK` may be short for legacy authors but create friction for newcomers, business experts, and documentation search tools. Only use abbreviations when they are standard domain terms documented in the glossary.

## 4. Choose the Right Level of Abstraction

The expressive level is the amount of detail the user must specify. A DSL that is too low-level forces users to manipulate technical structures. A DSL that is too high-level may hide important decisions and prevent users from expressing exceptions.

Consider three levels:

1. **Business level:** describes goals using domain work concepts.
2. **Model level:** describes conditions, relationships, policies, and limits.
3. **Execution level:** describes APIs, tables, classes, resources, or engine operations in detail.

Example for shipping:

**Business level**

~~~text
Prioritize delivering paid orders for priority customers.
~~~

**Model level**

~~~text
priority =
    paymentStatus is PAID
    AND customerTier is PRIORITY
~~~

**Execution level**

~~~sql
SELECT o.id
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.payment_status = 'PAID'
  AND c.tier = 'PRIORITY';
~~~

No single level is always better. Business users may need the first level to author policies; programmers need the model level for review; database engineers need SQL and execution plans for optimization.

### Signs a DSL Is Too Low-Level

- Users must know internal table, column, or class names.
- Policies contain extensive join, index, or transaction details even though users do not manage them.
- A schema change breaks many public specifications.
- Users must copy boilerplate just to express a simple business concept.

### Signs a DSL Is Too High-Level

- Users cannot see which conditions are actually being applied.
- Important defaults are hidden.
- Common exceptions cannot be expressed.
- The engine makes decisions on the user's behalf that require explicit approval.
- It is impossible to explain why an entity was selected or excluded.

### Keep Control in the Right Place

Users should control the decisions within their responsibility. The engine should automatically choose implementation details that do not affect the public contract, such as choosing a SQL execution plan or optimizing filter evaluation order when semantics allow.

A policy author can decide "the order must be paid." They do not necessarily need to choose which index to use. However, if the engine silently decides "priority customers get free shipping" without approval from the policy owner, the DSL has overstepped its authority.

## 5. Choose the DSL Form Based on User Skills and Environment

A DSL can be represented in several forms. Syntax is not semantics itself; the same model can have multiple expressive surfaces.

| Form | Strengths | Limitations | Best suited when |
|---|---|---|---|
| Custom text language | Close to domain language, flexible expression | Requires grammar, parser, tooling, and diagnostics | Users need to write complex policies/workflows |
| YAML/JSON | Easy to generate and parse with common tools, supports nesting | Lots of braces/indentation, verbose and hard for non-technical users | Configuration, manifests, structured rules |
| Fluent API | Type checking and IDE support | Usually requires knowing the host language | Programmers building queries/rules in code |
| Annotations | Close to classes/methods, convenient for metadata | Constrained by placement and framework semantics | Code-bound configuration |
| Decision tables | Easy to inspect combinations of conditions and outcomes | Hard to express recursive structures or large workflows | Policies with many clear branches |
| UI/visual builder | Accessible, can guide users | Expressive limits and easily becomes cluttered | Business users frequently editing rules |

### External DSL and Internal DSL

An **External DSL** has its own syntax, read by a parser independently of the host language—for example, a YAML rule file or a domain-specific query language.

An **Internal DSL** uses the syntax and capabilities of the host language. For example:

~~~java
Specification<Order> eligible =
    where(Order::paymentStatus).is(PAID)
        .and(Order::isNotCancelled)
        .and(Order::hasActiveCustomer);
~~~

Internal DSLs typically inherit type checking, IDE support, and compilation from the host language. External DSLs can be easier to hand over to non-programmers, but the design team must build the parser, schema, diagnostics, and versioning.

### Do Not Choose YAML Simply Because It Is Popular

YAML works well for structured configuration, but it does not automatically make policies understandable. Multi-level configurations with `all`, `any`, `not`, `field`, `operator`, and `value` can be harder to read than a small DSL statement.

Conversely, a custom natural-like language may read cleanly in simple examples yet become hard to parse, validate, and version once exceptions are added. Test with real users on real tasks before locking in syntax.

## 6. One Model, Multiple Expressive Surfaces

Separate the conceptual model and semantics from concrete syntax. For instance, a free-shipping rule could be entered from a UI, YAML, or a fluent API, then normalized into the same AST (Abstract Syntax Tree).

~~~text
DSL text / YAML / UI / Fluent API
               |
               v
        Parser / Adapter
               |
               v
          Domain AST
               |
               v
       Validation / Type check
               |
               v
       Planning / Interpretation
               |
               v
          Runtime engine
~~~

The AST represents the structure and meaning of the specification, for example:

~~~text
And(
  Equals(paymentStatus, PAID),
  NotEquals(orderStatus, CANCELLED),
  Or(
    GreaterThanOrEqual(total, threshold),
    Equals(customerTier, PRIORITY)
  )
)
~~~

Different surfaces can produce the same AST. As a result, the engine does not need separate business logic for YAML, UI, and the fluent API.

### The AST Should Contain Domain Concepts

Do not leave the AST as a tree of arbitrary strings:

~~~text
Operator("==", Field("x"), Literal("1"))
~~~

when the domain already has clearer types:

~~~text
Equals(
  Order.PaymentStatus,
  PaymentStatus.PAID
)
~~~

Typed nodes with domain identifiers enable better validation, diagnostics, migration, and explainability.

## 7. Design Simple and Consistent Grammar

Grammar defines which structures are accepted. Example of a small rule DSL:

~~~text
rule       := "rule" identifier "when" expression "then" action
expression := disjunction
disjunction := conjunction ("or" conjunction)*
conjunction := term ("and" term)*
term       := predicate | "not" term | "(" expression ")"
predicate  := path comparator literal
comparator := "is" | "is not" | "greater than" | "within"
~~~

This grammar specifies that `AND` has higher precedence than `OR`. If the language needs different precedence, update the grammar and documentation accordingly. Users can also use parentheses to state intent explicitly.

### Some Grammar Principles

- Use the same notation for the same concept.
- Avoid offering multiple syntaxes for the same meaning unless necessary.
- Use parentheses for nested expressions.
- Limit depth and length if the DSL is supplied by external users.
- Do not mimic host language syntax too closely if semantics differ.
- Error messages should pinpoint the location and expected structure.

### Vocabulary May Evolve, Semantics Must Stay Stable

For example, a DSL might accept both `is paid` and `status is PAID` during a transition period. Both should normalize to the same typed node. Aliases need documentation, a support window, and a deprecation plan.

Never let an alias carry slightly different semantics just because the phrasing looks similar.

## 8. Data Type and Operator Rules

A reliable DSL must know each field's data type and which operations are valid.

| Type | Typically suitable operators | Example |
|---|---|---|
| Boolean | `is`, `is not` | `customer is active` |
| Number/Money | `equals`, `greater than`, `between` | `total is at least 500000` |
| String | `equals`, `contains`, `starts with` | `code starts with VN-` |
| Enum | `is`, `is one of` | `status is PAID` |
| Date/Time | `before`, `after`, `within` | `created within last 7 days` |
| Set/List | `contains`, `any`, `all`, `none` | `every line is available` |
| Entity reference | `belongs to`, `has relation` | `order belongs to customer` |

Do not allow comparing `Money` with a `Date` merely because both might be stored as numbers or strings at the storage layer.

### Domain Types Are Better Than Storage Types

If a field represents money, the DSL should understand `Money` with currency and precision. Do not expose a bare decimal if users might confuse 100 USD with 100 VND.

If a field represents time, clarify whether it is a timezone-aware instant or a local date-time. If a field represents status, use a domain enum instead of internal numeric codes.

### Literals and Coercion

The DSL must define:

- Can `5` be compared with `5.0`?
- Does the string `"5"` automatically convert to a number?
- Is string comparison case-sensitive?
- Which timezone interprets the date `2026-12-09`?
- Does a monetary value have a default currency?
- Is a missing field different from an explicit `null`?

Implicit coercion makes writing shorter but easily produces unexpected results. For policies affecting money, access rights, or resources, prefer explicit types and specific validation errors.

## 9. Define Semantics for AND, OR, NOT, and Missing Values

The DSL must clearly publish:

- Does `AND` require all branches to be true, or are there other rules?
- Is `OR` inclusive or exclusive (`exactly-one`)?
- Does `NOT` over an `unknown` value return `unknown`, `false`, or an error?
- Is a nonexistent path treated as a configuration error or missing data?
- Does `all` on an empty list return `true` or get rejected?
- Is evaluation order guaranteed?
- Can the engine optimize/reorder expressions?

Do not rely on familiar syntax to infer semantics. A DSL using the keyword `and` may define `null` handling differently from SQL or Java.

### Three-Valued Model

If data can be unknown, the DSL may produce outcomes:

- `TRUE`: condition proven true.
- `FALSE`: condition proven false.
- `UNKNOWN`: insufficient information to conclude.

Some systems choose fail-closed: `UNKNOWN` does not permit sensitive actions. Some workflows keep a `pending` state while awaiting data. The decision must follow risk and domain requirements and be clearly documented.

### Do Not Use Expressions to Hide Action Ordering

Conditions should describe evaluation. If you need "check permission, then write audit, then send notification," describe it using a workflow or sequence with explicit ordering semantics. Do not put side effects inside predicates and hope `AND`/`OR` will invoke them in the right order.

## 10. Choosing Vocabulary via a Practical Example

Suppose users need to configure a free-shipping policy.

Business requirements:

- The order must be paid and not cancelled.
- The customer is active.
- The total meets a threshold, or the customer is in the priority tier.
- The delivery method is supported.

### Overly Technical Style

~~~yaml
all:
  - field: payment_status
    op: EQ
    value: 2
  - field: order_status
    op: NE
    value: 9
  - field: customer.active_flag
    op: EQ
    value: 1
  - any:
      - field: total_amount
        op: GTE
        value: 500000
      - field: customer.tier_code
        op: EQ
        value: 3
~~~

Users must know column names, status codes, operator types, and internal data structures.

### Domain-Aligned Style

~~~text
policy free-shipping:
  require order is paid
  require order is not cancelled
  require customer is active
  require order total is at least 500000 VND
      or customer tier is PRIORITY
  require delivery method is HOME or STORE_PICKUP
~~~

This is easier for policy owners to read, though the engine must still define exact precedence, money types, null handling, and states.

### Operator-Oriented Style

~~~yaml
policy: free-shipping
enabled: true
appliesTo:
  market: VN
conditions:
  all:
    - order.paymentStatus: PAID
    - order.status:
        not: CANCELLED
    - customer.active: true
    - any:
        - order.total:
            gte:
              amount: 500000
              currency: VND
        - customer.tier: PRIORITY
    - order.deliveryMethod:
        in: [HOME, STORE_PICKUP]
~~~

Operators may need a structure that can be diffed, reviewed, and deployed via a configuration pipeline. Policy owners may need a form or phrasing closer to business language. Both interfaces can produce the same AST and pass through a single validation suite.

### Which Level Should You Choose?

Try giving each user group real tasks:

- Create a new policy from requirements.
- Find out why an order did not qualify for free shipping.
- Change the threshold from 500,000 to 600,000 VND.
- Add a new delivery method.
- Review changes before applying them.

Measure completion time, error counts, assistance needed, and result explainability. The right expressive form is the one that helps the right user group complete the right tasks—not the one that looks closest to natural language.

## 11. Designing Result Explanations and User-Facing Errors

A DSL must not only accept input; it must help users understand what the engine interpreted.

For example, instead of reporting only:

~~~text
Rule evaluation: FALSE
~~~

it should be able to explain:

~~~text
Not eligible for free shipping:
- Order is paid: passed
- Order is not cancelled: passed
- Customer is active: passed
- Order total meets threshold: failed
- Customer is priority tier: failed
~~~

### Diagnostics Should Have Multiple Layers

- **Syntax error:** invalid syntax, pinpointing line/column and relevant token.
- **Name resolution error:** field, function, or concept not found.
- **Type error:** incompatible data types.
- **Semantic error:** invalid or contradictory combination of conditions.
- **Authorization error:** user lacks permission for a field or action.
- **Runtime error:** data, provider, or resource failed during execution.

Do not collapse every error into "invalid rule." Users need to know whether they must fix syntax, field names, data types, permissions, or runtime data.

### Preview and Explain

Before applying a policy, users can be allowed to:

- View the AST or normalized expression.
- Inspect referenced fields and data sources.
- Dry-run against sample data or an authorized snapshot.
- See how many records/resources will be affected.
- Inspect why each branch passed, failed, or evaluated to unknown.
- View warnings about cost, permissions, and side effects.

Preview does not replace concurrency control. Data can change between preview and apply; if guarantees are needed, versioning, transactions, or re-validation mechanisms are required.

## 12. Restricting Expressiveness to Protect Users and Systems

A DSL does not need to allow everything the host language can do. If a DSL allows calling arbitrary Java methods, raw SQL fragments, or shell commands, users can accidentally or intentionally trigger out-of-scope side effects.

You should:

- Expose only permitted fields and functions.
- Separate pure functions from side-effecting commands.
- Limit evaluation depth, node count, size, and duration.
- Apply appropriate timeouts, quotas, and concurrency limits.
- Enforce access control per tenant, resource, and policy owner.
- Block queries or expressions that could read out-of-scope data.
- Never execute arbitrary code from untrusted configurations.
- Audit policy changes and application actions.

### Separate Queries, Rules, and Actions

A construct might have three parts:

~~~text
when:
  order is paid
  AND customer is active

then:
  mark order as eligible
  publish EligibilityGranted
~~~

The `when` part is a condition. The `then` part is an action with side effects. The DSL must define whether actions run once or every time the rule is evaluated, how retries work, how idempotency is ensured, and how failures recover.

For DSLs intended only to describe queries or policies, keep evaluation pure and move side effects to separately controlled APIs or commands.

### Expressive Permissions Must Match Authorization

A user permitted to adjust a policy threshold is not necessarily authorized to change data sources, create credentials, or run infrastructure commands. Authorization should be checked both at validation time and at execution time—never rely solely on hiding an option in the UI.

## 13. Preventing a DSL from Becoming a General-Purpose Language

A DSL loses focus when you keep adding:

- General-purpose loops.
- Mutable variables and assignments.
- Arbitrary user-defined functions.
- Complex control flow.
- Direct filesystem or network access.
- Reflection and dynamic loading mechanisms.

Those capabilities can turn a DSL into a general-purpose programming language that is hard to sandbox and maintain.

Not every DSL must be tiny. A workflow DSL may need branching, retries, timeouts, and compensation. However, every construct should serve the specific domain and carry tested semantics.

### Signs to Use the Host Language Instead of Expanding the DSL

- Users need to write general-purpose algorithms.
- The DSL must add too many control structures to meet requirements.
- Almost every expression has to invoke a custom function.
- There is no concise way to explain the semantics of a construct.
- Parser, tooling, and migration costs exceed the benefits of the DSL.

At that point, a typed API in Java or a domain model library may be a better choice.

## 14. Versioning and Vocabulary Evolution

A DSL often outlives a single application release. Field names, enums, and policies can change as the domain or organization evolves.

An evolution plan should specify:

- Schema/grammar version.
- Old names and new names.
- How long compatibility aliases remain supported.
- How deprecated constructs are detected.
- Rules for automatic migration versus migration requiring review.
- Ability to read legacy policies.
- How to roll back policy versions.
- Compatibility between producers and consumers.

For example:

~~~yaml
version: 2
policy: free-shipping
conditions:
  all:
    - order.paymentStatus: PAID
    - customer.membershipTier: PRIORITY
~~~

If `customer.tier` is renamed to `customer.membershipTier`, the parser can support the old alias for a transition period while emitting warnings. Never silently change the semantics of an old field.

### Distinguish Renaming from Changing Meaning

- Renaming while preserving meaning: can use aliases or migrations.
- Changing meaning: requires versioning or an intentional policy change.
- Removing fields: clarify whether legacy policies can still be read, evaluated, or migrated.
- Adding enum values: determine how older consumers handle new values.

Changing "priority customer" to "premium customer" might just be a rename, or it might represent a change in membership criteria. Review with domain experts before treating two terms as equivalent.

## 15. User-Centered DSL Design Process

A practical process may include:

1. Select a user group and a specific task.
2. Collect examples, terminology, exceptions, and how they explain decisions.
3. Build a glossary and conceptual model.
4. Define the decision-making authority of specification authors.
5. Choose business, model, or execution level for each part.
6. Select the DSL form: text, YAML/JSON, fluent API, annotations, tables, or UI.
7. Define AST and semantics independently of syntax.
8. Define data types, operators, null handling, and precedence.
9. Implement parser/adapters, validation, and diagnostics.
10. Design preview, explain, and audit capabilities.
11. Verify expressiveness limits, permissions, and execution costs.
12. Test with users on real-world tasks.
13. Measure errors, completion time, and support needed.
14. Establish versioning and migration before wide adoption.

### Evaluating Usability

| Criterion | Evaluation question |
|---|---|
| Learnability | Can newcomers author a simple policy? |
| Expressiveness | Can users express real-world cases? |
| Readability | Can others understand a policy without the author explaining it? |
| Error prevention | Do syntax and validation prevent common mistakes? |
| Explainability | Can outcomes and condition branches be explained? |
| Safety | Can users cause unauthorized side effects? |
| Evolvability | Can schemas and vocabulary change without breaking old policies? |
| Performance | Does the engine evaluate specifications within resource limits? |

Do not just ask "Do you like this syntax?" Assign tasks and observe whether users complete them accurately, independently, and understand the outcomes.

## 16. Common Design Mistakes

### Designing Around the Implementation Team's Preferences

A DSL may be convenient to parse yet alien to its users. Prioritize the domain's ubiquitous language and validate with the people doing the work.

### Exposing Database Field Names as Public Vocabulary

Database schemas frequently change for storage optimization. A public DSL should rely on a stable domain model with a mapping layer.

### Mixing Queries with Actions

Condition evaluation should not silently send emails, charge money, or create resources. If the DSL supports actions, define a separate side-effect contract.

### Hiding Important Decisions Behind Defaults

Defaults for timezones, currencies, nulls, retries, or access control can alter results. Surface and document any defaults that impact business behavior.

### Allowing Too Many Equivalent Syntaxes

Multiple ways to write the same intent increase parser, documentation, and migration costs. Add aliases only when user demand is clear.

### Lacking Diagnostics and Explainability

Users do not know why a policy is invalid or why a record did not match. Report error locations and reasons using domain concepts.

### Lacking Versioning

Renaming fields or enums can break stored policies. Require schema versions, deprecation warnings, and migrations.

### Using a DSL Where None Is Needed

If there is only a small configuration and all users are programmers, a typed API or simple configuration may be easier to maintain than a new language.

## 17. Vocabulary and Expressive Level Review Checklist

Before releasing a DSL, verify:

- Have primary user groups and their tasks been identified?
- Do terms originate from the domain's ubiquitous language?
- Are nouns, verbs, and states clearly defined?
- Are queries, rules, commands, and desired states clearly separated?
- Does the abstraction level hide decisions that users need to control?
- Are users forced to know unnecessary implementation details?
- Does the DSL form match user skills and review workflows?
- Is the AST independent of syntax?
- Are data types, nulls, precedence, and coercion clearly defined?
- Do diagnostics pinpoint locations and causes in domain language?
- Are preview/explain and auditing available for critical changes?
- Does expressive power match user permissions?
- Are resource limits and side-effect boundaries enforced?
- Have versioning and migration been designed?
- Have users tested real tasks and has feedback been measured?

## Conclusion

Effective DSL design begins with users and the tasks they need to accomplish. Vocabulary must reflect the domain's ubiquitous language; nouns, verbs, and states need stable definitions; and the abstraction level must give users control over the exact decisions within their responsibility. Text DSLs, YAML/JSON, fluent APIs, annotations, decision tables, and UIs are different surfaces that can all represent a single domain model. Separate syntax from the AST and semantics, define data types and missing-value handling, provide diagnostics and explainability, restrict side effects according to permissions, and validate with real tasks. A good DSL lets users express intent accurately in the language of their work while enabling the engine to execute that intent consistently, safely, and verifiably.
