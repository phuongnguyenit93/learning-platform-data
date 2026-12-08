# Modeling Examples

## 1. The Role of Examples in Domain Modeling

When designing a Domain-Specific Language (DSL), the development team needs to understand how users perform work in the domain before deciding which concepts, rules, and constructs the language should provide. Process documentation or glossaries often offer an overview, yet they may not fully reveal how concepts collaborate in concrete situations.

A **domain example** describes a real or plausible scenario, including context, data, operations, rules, and expected outcomes. By collecting and analyzing examples, the team can uncover:

- Objects and concepts that appear repeatedly.
- Attributes and relationships meaningful to the work.
- Operations users perform and their ordering.
- Conditions making an operation valid or invalid.
- Different cases that obey the same underlying rule.
- Exceptions, limits, and discrepancies in how users interpret concepts.

Modeling examples is the process of turning concrete scenarios into a structured domain model. This model tells the DSL design team what the language must express and how tooling must interpret expressions.

An example is not a complete model of the whole domain. A single example reflects only one case. Multiple purposefully chosen examples are needed to distinguish general rules from incidental details, and to test whether the proposed model explains diverse scenarios.

## 2. How Does a Domain Example Differ from a Domain Model?

These two concepts are related but not identical:

- **Domain example:** describes a concrete case—such as a pipeline reading an orders file, filtering paid orders, grouping by customer, and summing amounts.
- **Domain model:** represents the general concepts, attributes, relationships, rules, and behaviors capable of explaining many cases—such as data source, field, filter, grouping, aggregation, and output target.

Examples provide the data and scenarios from which the model is derived. Conversely, the model explains examples and predicts how new cases should be handled.

| Aspect | Concrete Example | Derived Domain Model |
|---|---|---|
| Data source | File `orders.csv` | A data source with name, format, and schema |
| Data field | `status`, `customer_id`, `amount` | A field with name and data type |
| Condition | Keep only records where `status = PAID` | Conditional expression referencing fields and values |
| Grouping | Group by `customer_id` | Grouping operation accepting one or more keys |
| Aggregation | Sum `amount` | Aggregation operation applying a function to an eligible field |
| Output | File `customer-revenue.csv` | An output target with format and location |

If the team keeps only raw examples, it knows how to process one specific file yet not how to describe another pipeline. If it builds an abstract model without checking against examples, the model risks becoming overly theoretical or missing real-world needs.

## 3. Selecting Examples to Explore the Domain

Model quality depends heavily on the quality and diversity of examples. Do not pick only the easiest cases or examples invented solely by the language design team. Collect scenarios from users, existing workflows, sample data, configurations, source code, and past incidents.

### 3.1. Types of Examples to Include

A useful example set typically covers:

| Example Type | Purpose | Example in a Data-Processing DSL |
|---|---|---|
| Happy path | Identify primary flow and common usage | Read valid CSV, filter, group, aggregate, and write output |
| Common variants | Find what varies across cases | Change filter condition or grouping key |
| Edge cases | Clarify boundaries and special data handling | Empty file, `null` values, negative numbers, or special characters in field names |
| Invalid cases | Identify rejection rules and diagnostics | Aggregating a string-typed field with `sum` |
| Exceptional cases | Understand failure or interruption handling | Unreadable input file or missing required field |
| Large-scale cases | Clarify performance and resource requirements | Datasets with tens of millions of records |
| Context-dependent cases | Uncover role- or environment-dependent rules | Only a specific user group may read sensitive data sources |

Not every DSL needs every type of example. Pick types fitting the domain and the consequences of errors. A DSL purely for document formatting may not need execution permissions modeled the way an infrastructure-control DSL does.

### 3.2. Choosing Representative Examples

Representative examples should reflect work users actually perform. When selecting, consider:

- Frequency of occurrence.
- Importance to business outcomes.
- Diversity in data, workflows, and users.
- Conditions or constraints that frequently cause errors.
- Observability of inputs and expected results.

An example set made up of nearly identical cases can mislead the team into assuming a concept always has the same shape. Conversely, an example set full of rare edge cases can make the model overly complicated. Start with common scenarios, then add high-impact variants and edge cases.

### 3.3. Recording Examples Structurally

Each example should carry enough detail for others to understand and verify. You can use the following template:

| Field | Content to Record |
|---|---|
| Example ID | Unique identifier, e.g., `EX-PIPE-001` |
| Scenario title | Short, recognizable description |
| User and goal | Who performs it, what outcome they want |
| Context | Conditions or workflow leading to the scenario |
| Inputs | Data, resources, or configurations used |
| Steps | Operations in business order |
| Rules | Applicable conditions, limits, and constraints |
| Expected outcome | Output or state after completion |
| Error cases | Required behavior when inputs or operations are invalid |
| Source and confidence | Provider, document, or verifying data |

Recording the source helps distinguish examples observed in real workflows from hypothetical examples created by the team to test the model.

## 4. Running Example: Modeling a Revenue Reporting Pipeline

Suppose a data analytics team regularly produces customer revenue reports. The current process reads an order file, keeps paid orders, groups by customer ID, sums amounts, and writes results to a new file.

### 4.1. Natural-Language Scenario Description

A user provides the request:

> Read order data from `orders.csv`. Keep only orders with status `PAID`. Group the remaining orders by `customer_id`, calculate the sum of `amount` for each customer, and write the result to `customer-revenue.csv`.

At this stage, do not rush to convert the request into DSL syntax. First identify the goal, inputs, steps, and output.

| Component | Value in Scenario |
|---|---|
| User | Data analyst |
| Goal | Produce total revenue per customer |
| Source | `orders.csv` |
| Filter condition | `status` equals `PAID` |
| Grouping key | `customer_id` |
| Aggregation | Sum `amount` |
| Output | `customer-revenue.csv` |

### 4.2. Identifying Input Data

Suppose the input file has the following structure:

```csv
order_id,customer_id,status,amount
O-1001,C-01,PAID,120.50
O-1002,C-02,PENDING,80.00
O-1003,C-01,PAID,35.00
O-1004,C-03,PAID,210.00
O-1005,C-02,PAID,45.00
```

From this data, the team identifies fields and data types:

| Field | Expected Data Type | Role |
|---|---|---|
| `order_id` | String | Order identifier |
| `customer_id` | String | Customer key used for grouping |
| `status` | String or status type | Filter criterion |
| `amount` | Decimal | Value being aggregated |

This is an illustrative schema. In a real system, data types must come from a data contract or authoritative source. Inspecting just a few sample rows is not enough to assert every record obeys the same types and constraints.

### 4.3. Describing Steps and Outcomes

After filtering, the remaining records are O-1001, O-1003, O-1004, and O-1005. When grouped by `customer_id`, the aggregated result is:

| customer_id | Total amount |
|---|---:|
| C-01 | 155.50 |
| C-02 | 45.00 |
| C-03 | 210.00 |

This result confirms understanding with the user. If the user expects amounts to include tax, apply currency conversion, or exclude refunded orders, those rules must be asked about and documented. Never infer them solely from the field name `amount`.

### 4.4. From Concrete Example to Domain Concepts

Analyzing the scenario reveals the following concepts:

| Domain Concept | Meaning | Related Attributes or Details |
|---|---|---|
| Data source | Where records are supplied from | Location, format, schema |
| Field | An attribute in a record | Name, data type, nullability |
| Record | One unit of input data | Value set matching schema |
| Predicate | Expression deciding whether a record is kept | Field, operator, value |
| Filter | Selects records satisfying a condition | Input source and predicate |
| Group key | Identifies which group a record belongs to | One or more fields |
| Aggregate | Computes a value from records in a group | Function, input field, result type |
| Output | Where results are written | Location, format, output schema |

These names form the initial domain vocabulary. Confirm with users that they match how users understand their work. For instance, one team may call the operation "aggregation," while another distinguishes "metric calculation" from "aggregation." Vocabulary differences may indicate areas where the model needs further clarification.

## 5. Building a Conceptual Model from Examples

Once several examples are gathered, identify stable concepts and their relationships. A conceptual model describes the domain clearly enough for both users and developers to understand, without yet being tied to the syntax or class structures of a specific programming language.

### 5.1. Categorizing Concepts

A helpful step is classifying discovered elements:

- **Entity:** an object with its own identity and lifecycle in the domain. For instance, a saved pipeline has an identifier and can be updated across versions.
- **Value:** data defined by its value, needing no independent identity. For instance, a field name, file path, or predicate expression.
- **Collection:** a group of elements sharing a role. For instance, a list of steps in a pipeline or a list of grouping keys.
- **Operation:** an action transforming data or producing results. For instance, filtering, grouping, aggregating, and outputting.
- **Rule:** a condition that must be satisfied. For instance, `sum` applies only to supported numeric types.
- **State:** the condition of an object during its lifecycle. For instance, a pipeline run can be pending, running, succeeded, or failed.

Do not assume every noun in an example must become an entity or class in the model. Examine its role, lifecycle, identity, and how users interact with that concept.

### 5.2. Identifying Relationships and Multiplicity

The pipeline example can be modeled with the following relationships:

- A pipeline has one or more ordered processing steps.
- A filter step references a predicate expression.
- A predicate expression references a field and a comparison value.
- A group step has one or more grouping keys.
- An aggregate step has one or more calculation expressions.
- A pipeline has an output target.

Simple conceptual representation:

```text
Pipeline
  ├── Source
  ├── Step (1..n)
  │     ├── Filter
  │     │     └── Predicate
  │     │           ├── Field
  │     │           └── Value
  │     ├── GroupBy
  │     │     └── Field (1..n)
  │     └── Aggregate
  │           └── AggregateExpression (1..n)
  └── Output
```

This diagram is an illustrative conceptual model, not a mandatory class structure. In a more detailed model, `Step` can be a general type with specialized forms such as `FilterStep`, `GroupStep`, and `AggregateStep`. Representation should follow semantics and extensibility needs.

### 5.3. Describing Attributes and Data Types

Each concept needs enough attributes to distinguish and validate it. Example:

| Concept | Attribute | Type or Value Domain | Illustrative Constraint |
|---|---|---|---|
| Source | `path` | Path string | Must not be empty |
| Source | `format` | CSV, JSON, Parquet... | Must be a supported format |
| Field | `name` | String | Must exist in source schema |
| Field | `type` | Data type | Used to validate operators and aggregations |
| Predicate | `operator` | `=`, `!=`, `>`, `<`, `in`... | Operator must be compatible with field type |
| GroupBy | `keys` | List of fields | Contains at least one valid field |
| AggregateExpression | `function` | `sum`, `count`, `min`, `max`... | Function must be supported |
| Output | `path` | Path string | Must not conflict with input if domain forbids overwriting |

Constraints in the table are examples. Exact rules must be determined from the domain, system, and user requirements.

## 6. Modeling Rules and Semantics

A domain model does not just list nouns and relationships. It must also explain what an operation means, when it is allowed, and what results it produces.

### 6.1. Validity Rules

For the revenue-reporting pipeline, we can identify several rules:

1. A data source must be declared before referencing its fields.
2. Field names in filter predicates must exist in the source schema.
3. Comparison operators must be compatible with the types of the field and comparison value.
4. Grouping keys must reference valid fields.
5. `sum` applies only to numeric types supported by the runtime.
6. Every output column name must be unique in the result.
7. Output target must be specified and the runner must have write permissions there.

Rules should be written explicitly, avoiding vague phrasing such as "valid data" or "appropriate input."

### 6.2. Rules for Special Values

Initial examples may lack nulls, negative numbers, or malformed values. When expanding the example set, the team must determine desired behavior:

| Situation | Question to Clarify |
|---|---|
| `amount` field is `null` | Ignore, treat as 0, keep in a separate group, or raise an error? |
| `amount` is negative | Valid for refunds or adjustments? |
| `status` is lowercase like `paid` | Is comparison case-sensitive or case-insensitive? |
| `customer_id` is missing | Drop record, place in an unknown group, or fail the pipeline? |
| Empty file | Emit an empty result or report an error? |
| Two fields share the same name after transformation | Are there renaming rules or conflict errors? |

There is no default right answer across all domains. Decisions must rest on data semantics and user expectations. If no answer is available yet, log it as an item to verify instead of silently picking a behavior.

### 6.3. Operation Ordering Rules

Step ordering can affect results. For instance, filtering before grouping can produce different results from grouping first and filtering on aggregated outputs. Thus, the model must specify which operations are allowed in which positions and what data shape each operation accepts.

For a simple pipeline, a linear data flow can be defined:

```text
Source -> Filter -> GroupBy -> Aggregate -> Output
```

If the DSL supports branching, joining datasets, or parallel operations, the model must represent a dependency graph instead of assuming every step has only one predecessor and one successor.

## 7. From Domain Model to DSL Example

Once concepts and rules are clear enough, the team can try expressing the scenario in hypothetical DSL syntax. The aim is checking whether the model can be written naturally and consistently.

Example:

```text
pipeline "customer-revenue" {
    source "orders.csv" format csv

    filter status == "PAID"

    group_by customer_id

    aggregate total_amount = sum(amount)

    output "customer-revenue.csv" format csv
}
```

This is illustrative syntax, not representing any specific DSL or tool. Each part traces back to the domain model:

| DSL Construct | Represented Domain Concept | Checks Required |
|---|---|---|
| `pipeline` | Pipeline | Workflow name and scope |
| `source` | Data source | Format and source schema |
| `filter` | Filter | Field, operator, value, and data types |
| `group_by` | Grouping | Grouping keys exist and are valid |
| `aggregate` | Aggregation | Function, input type, and result name |
| `output` | Output target | Path, format, and write permissions |

Every syntactic construct must have corresponding semantics. For example, `filter status == "PAID"` must mean keeping records whose `status` field equals the string `PAID` under defined comparison rules. If the DSL leaves `null` handling or case sensitivity unspecified, results remain ambiguous.

### 7.1. Distinguishing the Domain Model and DSL Syntax

The domain model answers "which concepts exist and how do they relate?" DSL syntax answers "how do users write those concepts?" The two are related, yet should not be equated.

For example, the filtering concept can be written in multiple syntaxes:

```text
filter status == "PAID"
```

Or:

```text
where(status, equals, "PAID")
```

Or configuration style:

```yaml
filter:
  field: status
  operator: equals
  value: PAID
```

Written forms can differ while expressing the exact same concept if semantics are defined consistently. A solid domain model lets syntax change without arbitrarily changing domain meaning.

## 8. Using Examples to Detect Gaps in the Model

After drafting an initial model, check it against each example one by one. For every case, ask:

- Can the model express all inputs and outputs?
- Is any concept misused or ambiguously named?
- Are any rules assumed without confirmation?
- Do two examples use the same operation name with different semantics?
- Does the model require ad-hoc exceptions for a single case?
- When adding a new example, does the model require fundamental structural changes?

If an example cannot be expressed by the model, there are three possible causes:

1. The example falls outside the defined DSL scope.
2. The model is missing an important concept or rule.
3. The example description is unclear or source data has issues.

Do not immediately add a new field or keyword just to handle one example. First determine whether it is a common need, a meaningful variant, or an exception best handled outside the DSL.

## 9. Turning Examples into Test Cases

Domain examples can become the basis for testing both the language and execution engine. When an example has clear inputs and expected results, the team can test whether the parser, semantic analyzer, and runtime behave properly.

### 9.1. Testing Valid Cases

For the revenue-reporting pipeline example, specify:

- Valid DSL input parses into the corresponding pipeline structure.
- Source name, fields, grouping keys, and aggregation functions are recognized accurately.
- Execution results match the expected customer revenue table.
- Output format and destination follow the declaration.

### 9.2. Testing Invalid Cases

Error examples test detection and explanation capabilities:

| DSL or Error Scenario | Expected Check Outcome |
|---|---|
| `filter unknown_field == "PAID"` | Reports field does not exist in source schema |
| `aggregate total = sum(status)` | Reports field type is incompatible with `sum` |
| `group_by` with no keys | Reports missing grouping key if semantics require at least one |
| Output missing path | Reports missing output target info |
| Source with unsupported format | Reports invalid or unsupported format |

Error messages should pinpoint the location or element involved, state the violated condition, and suggest a fix when possible.

### 9.3. Separating Syntax, Semantic, and Result Tests

One example can serve multiple testing layers:

| Test Layer | What to Verify | Example |
|---|---|---|
| Syntax analysis | Is the structure grammatically valid? | Missing closing brace triggers a syntax error |
| Semantic checking | Are references and operations valid? | `sum` rejects string-typed fields |
| Execution | Are computed results accurate? | Total revenue for C-01 equals 155.50 |
| Integration | Does tooling work against real sources and targets? | Reads CSV and writes CSV per config |

Separating these layers clarifies whether a failure comes from syntax, model, rules, or runtime execution.

## 10. Modeling Variants and Commonalities

When you have multiple examples, compare them to find similarities and differences. Similarities can become shared DSL constructs; differences can become parameters, options, or separate concepts.

Consider three requests:

1. Calculate revenue by customer from paid orders.
2. Count orders by status.
3. Find the maximum order value per region.

These examples share several concepts: data source, filter predicate, grouping key, aggregation function, and output. They vary in predicate, grouping field, and aggregation function.

| Component | Example 1 | Example 2 | Example 3 |
|---|---|---|---|
| Source | `orders.csv` | `orders.csv` | `orders.csv` |
| Filter | `status == PAID` | Optional | Can filter by time |
| Group | `customer_id` | `status` | `region` |
| Aggregate | `sum(amount)` | `count(order_id)` | `max(amount)` |
| Result | Revenue per customer | Order count per status | Max order per region |

From this, the DSL can provide a common pipeline structure with varying parameters. However, avoid premature generalization. If two operations have substantially different semantics, forcing them into one construct can make the language confusing.

### 10.1. Distinguishing Real Commonalities from Surface Similarity

Two examples may use the same word "group" with different meanings. For instance, grouping records by data key is not necessarily the same as grouping users by access permissions. Do not merge concepts merely because they share a name or are both represented as lists.

Compare:

- Business goal of the operation.
- Inputs and outputs.
- Validity rules.
- Lifecycle and relationships with other concepts.
- Potential future changes.

If these factors differ, keep two distinct concepts and share implementation machinery only at the technical layer where appropriate.

## 11. Example of Modeling States and Transitions

Not every domain consists solely of data and transformations. Some DSLs describe stateful workflows—such as approval requests, service deployments, or order processing. In those cases, examples must clarify states, events, transition conditions, and accompanying actions.

Example deployment request states:

```text
Draft -> Validated -> Approved -> Deployed
                    \-> Rejected
```

The model can include:

| Component | Meaning | Example |
|---|---|---|
| State | Current condition | `Draft`, `Approved`, `Deployed` |
| Event | Triggering event | `Submit`, `Approve`, `Reject`, `Deploy` |
| Guard | Condition allowing state transition | Approved only after config check passes |
| Action | Action during state transition | Create deployment record or send notification |
| Transition | State transition rule | `Approved` moves to `Deployed` upon successful deploy |

Examples must cover both valid and invalid transitions. For instance, a request in `Draft` cannot deploy directly if the workflow mandates validation and approval steps first.

From examples, the team can extract invariants: a request can deploy only after approval; terminal states cannot revert to draft if the domain forbids it. These rules can be checked statically by the DSL or enforced at runtime.

## 12. Practical Workflow for Modeling Examples

Use the following workflow during a domain discovery session or when prototyping a DSL:

1. **Define investigation goals.** State whether the team aims to understand workflows, data, rules, or exceptions.
2. **Collect scenarios.** Gather examples from users, documents, configurations, and existing processes.
3. **Record inputs, operations, and outcomes.** Do not skip conditions, assumptions, and encountered errors.
4. **Highlight domain terms.** Capture nouns, verbs, states, and rules mentioned by users.
5. **Categorize concepts.** Identify entities, values, actions, relationships, and states where justified.
6. **Find shared rules.** Compare multiple examples to spot commonalities and variants.
7. **Draft the conceptual model.** Represent concepts, attributes, relationships, and constraints.
8. **Test expressing with the DSL.** Write a few hypothetical expressions to check if the model reads clearly.
9. **Validate against examples.** Check happy paths, variants, edge cases, and invalid cases.
10. **Update the model and record decisions.** Save confirmed items, open assumptions, and rationale for changes.

This workflow is iterative. When testing the model against new examples, the team may discover missing concepts, unclear rules, or overly broad scope. Return to analysis rather than forcing the example into the current model.

## 13. Common Mistakes When Modeling Examples

### 13.1. Relying on Only One Example

One example cannot reveal all variants and exceptions. A model inferred from a single case becomes tightly bound to that specific data or workflow. Collect diverse examples before generalizing.

### 13.2. Mistaking Sample Data for Domain Rules

A sample file may contain five fields, yet that does not prove the domain always has only five fields. One status appearing in data does not mean it is the only status. Distinguish what is observed from rules that are confirmed.

### 13.3. Turning Every Noun into a Class

Not every word appearing in a description needs to become an entity or separate type. Create a concept only when it carries clear domain meaning, owns specific attributes or rules, or must be referenced independently.

### 13.4. Ignoring Expected Outcomes

If an example lacks expected outputs or states, the team struggles to define operation semantics and write tests. Write down expected outcomes before using an example to evaluate the model.

### 13.5. Introducing Syntax Too Early

Writing keywords and braces before agreeing on concepts can lead the team to warp the model to fit chosen syntax. Establish meaning and rules first, then experiment with ways to express them.

### 13.6. Skipping Error and Boundary Cases

Modeling only happy paths leaves the DSL accepting broken configurations or producing unpredictable results. Add invalid examples, empty inputs, missing fields, and conflicting conditions.

### 13.7. Over-Generalization

Not every difference belongs behind a generic parameter. An overly generalized model complicates syntax and obscures domain meaning. Unify only when examples genuinely share semantics.

### 13.8. Failing to Record Assumptions

Decisions such as "null values are ignored" or "comparisons are case-insensitive" heavily impact outcomes. Until confirmed by users, log them as assumptions and specify how to verify them.

## 14. Practice Templates

### 14.1. Example Description Template

```text
Example ID:
Scenario Title:
Example Source: (user / documentation / data / hypothetical)

User:
Goal:
Context:

Inputs:
  - ...

Steps:
  1. ...
  2. ...

Rules and Constraints:
  - ...

Expected Outcomes:
  - ...

Error or Edge Cases:
  - ...

Assumptions to Verify:
  - ...
```

### 14.2. Domain Model Extraction Template

| Category | Concept | Definition | Attributes / Relationships | Rules | Reference Examples |
|---|---|---|---|---|---|
| Entity | [Name] | [Meaning] | [Details] | [Constraints] | [Example IDs] |
| Value | [Name] | [Meaning] | [Type] | [Constraints] | [Example IDs] |
| Action | [Name] | [Meaning] | [Inputs / Outputs] | [Conditions] | [Example IDs] |
| State | [Name] | [Meaning] | [Transitions] | [Conditions] | [Example IDs] |

### 14.3. Example-to-DSL Alignment Template

| Intent in Example | Domain Concept | Proposed DSL Construct | Semantic Rules | Test Result |
|---|---|---|---|---|
| [Description] | [Concept] | [Expression] | [Rules] | [Pass / Fail / Unverified] |

This template creates links across user needs, the model, syntax, and behavior. When changes occur, the team can trace which examples or rules are impacted.

## 15. Self-Check Questions

1. Distinguish a domain example from a domain model. Why are both needed during DSL design?
2. Name at least four types of examples to collect when modeling a domain and explain each type's purpose.
3. For the revenue-reporting pipeline example, identify the data source, fields, filter, grouping key, aggregation, and output.
4. Distinguish entities, values, actions, and rules using examples from a domain you know.
5. Why must behavior be defined for `null`, missing fields, and incompatible data types?
6. How do a domain model and DSL syntax differ? How can one domain concept be expressed in multiple syntaxes?
7. Create two examples with the same goal but different data or conditions, then highlight shared parts and variants in the model.
8. Pick an invalid example and describe how the DSL should detect and explain that error.
