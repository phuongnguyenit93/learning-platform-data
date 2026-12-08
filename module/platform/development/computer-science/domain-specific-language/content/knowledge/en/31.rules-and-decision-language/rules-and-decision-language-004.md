# Decision Tables

In a Domain-Specific Language (DSL) for rules and decisions, a **decision table** is a way of representing a set of rules using columns of conditions and outcomes. Each row describes a case: when the conditions in that row are satisfied, the system applies the corresponding action or returns the corresponding outcome. Instead of writing deeply nested `if`/`else` branches, designers can view all cases in a single table, compare them, and spot missing or overlapping situations.

For example, a retail service needs to determine the shipping fee based on area, order value, and membership type:

| Area | Order Value | Membership | Shipping Fee |
|---|---:|---|---:|
| Inner city | From 1,000,000 VND | Any | 0 VND |
| Inner city | Under 1,000,000 VND | VIP | 10,000 VND |
| Inner city | Under 1,000,000 VND | Standard | 25,000 VND |
| Suburban | Any | Any | 40,000 VND |

Upon receiving an order, the engine evaluates the input data, finds matching rows according to the table's policy, and returns the shipping fee. The table allows business experts to inspect rules without reading control-algorithm details.

In a DSL, a decision table can be source syntax transformed by a parser into a decision model, checked by a validator, and executed by an interpreter or code generator. To achieve reliable semantics, the DSL must define data types, condition matching rules, policies when multiple rows match, handling when no row matches, and priority rules among outcomes.

## 1. What Is a Decision Table?

A decision table is a tabular representation of decision logic. Input columns describe conditions to evaluate; output columns describe results or actions; each row is a rule or a possible case.

A table typically has:

- **Input columns:** Input values or expressions for the decision.
- **Condition entries:** Conditions or value ranges required in each row.
- **Output columns:** Outcomes, statuses, or actions to return.
- **Rule rows:** Independent rule rows.
- **Hit policy:** Policy determining how to handle zero, one, or multiple matching rows.
- **Metadata:** Name, version, description, owner, and effective scope of the table.

### 1.1. One Row Is One Rule

A rule row describes a combination of conditions. For example, if `total` is greater than or equal to 1,000,000 VND and `customerType` is `VIP`, then `discountRate` equals 10%. Conditions can include comparisons, ranges, sets of values, expressions, or wildcards.

### 1.2. Input Columns and Output Columns

Input columns take data from the request, context, or previous decision results. Output columns define return values or selected actions. A table can have multiple inputs and multiple outputs.

### 1.3. A Decision Table Is Not an Ordinary Data Table

Data tables usually store records; each row is an entity or observation. Decision tables store logic; each row is an evaluated rule. Therefore, row order, overlap, and hit policy can directly affect execution results.

### 1.4. A Decision Table Is Not Necessarily a Truth Table

Truth tables typically enumerate Boolean combinations of logical variables. Decision tables can use numbers, strings, enums, dates/times, value ranges, sets, and domain expressions. They can also return multiple types of outputs instead of just `true`/`false`.

### 1.5. A Decision Table Does Not Replace All Workflows

Decision tables are suited for choosing outcomes from data and rules. Workflows describe sequences of actions over time, dependencies, and states. A decision can be called from a workflow, while the workflow typically orchestrates what happens after the decision is made.

## 2. When Should a Decision Table Be Used?

Decision tables are especially useful when a business process combines multiple conditions and must be reviewed by both software developers and domain experts.

### 2.1. Multiple Input Conditions

If a decision depends on age, region, transaction value, customer type, and profile status, `if`/`else` branches can quickly become unreadable. A table lets conditions sit side by side.

### 2.2. Rules Need Review by Business Experts

Business staff can inspect rows, compare conditions, and confirm outcomes without needing to understand programming language control syntax.

### 2.3. Policies Change Frequently

Tables can be versioned and updated as a rule artifact. Some systems allow updating decision tables independently of orchestration code, after validation and publishing a new version.

### 2.4. Completeness Needs Checking

Value ranges or condition combinations can miss an input region. Decision tables make gaps visible and allow tools to analyze coverage.

### 2.5. Duplicate Rules Need Detection

Two rows may describe the same condition yet return different outcomes. A validator can detect overlaps and prompt the designer to choose a hit policy or fix the rules.

### 2.6. Outcomes Need Explanation

The engine can return rule IDs or a list of matched rows. This helps operators explain why an application was accepted, a transaction was rejected, or a price was chosen.

## 3. Structure of a Decision Table

A decision table is typically modeled with metadata, input definitions, output definitions, and rule rows.

### 3.1. Metadata

Metadata identifies the table and describes its purpose:

~~~text
decision-table shipping-fee {
    description = "Calculate shipping fee for orders"
    version = "1.0"
}
~~~

Names and syntax are illustrative. The DSL must define naming scope, versioning approach, and which metadata fields are required.

### 3.2. Input Definitions

Input definitions declare names, types, and how values are obtained:

~~~text
inputs {
    area: DeliveryArea
    total: Money<VND>
    memberType: MemberType
}
~~~

Input definitions enable condition checking and prevent comparing incompatible types.

### 3.3. Output Definitions

Output definitions declare outcome types:

~~~text
outputs {
    shippingFee: Money<VND>
}
~~~

Outputs can be scalars, enums, records, or sets of values depending on the DSL's capabilities.

### 3.4. Rule Rows

Each row assigns conditions to inputs and values to outputs. Stable rule names or IDs assist auditing, testing, and outcome explanation.

### 3.5. Hit Policy

The hit policy determines what happens when multiple rows match simultaneously. It is part of the table's semantics, not merely display formatting.

## 4. Reading Conditions in Each Cell

A condition cell represents the value domain an input must satisfy for the row to be considered a match.

### 4.1. Equality

A cell with value `VIP` can mean `memberType` must equal `VIP`.

### 4.2. Wildcard

A wildcard symbol means the row does not constrain that input. For example, any membership type satisfies the condition in the `memberType` column.

### 4.3. Comparisons

A cell can express:

~~~text
< 1000000 VND
>= 1000000 VND
!= SUSPENDED
~~~

Supported operators must match the data type. Not every type has an ordering for greater-than or less-than comparisons.

### 4.4. Value Ranges

Conditions can use closed or open intervals:

~~~text
[18, 65)
~~~

This range includes 18 and excludes 65. The DSL must specify notation and endpoint semantics.

### 4.5. Value Sets

A cell can accept one of multiple values:

~~~text
in {HANOI, HCMC, DANANG}
~~~

Sets should have homogeneous element types and rules for handling duplicate values.

### 4.6. Expressions

Some DSLs allow expressions:

~~~text
total > minimumOrderValue
~~~

Expressions must be type-checked, restricted from side effects, and evaluated against a consistent context. If an expression depends on data that changes during evaluation, results can be hard to reproduce.

### 4.7. Missing Values and Null

An unprovided input differs from an input whose value is `null`. The DSL must distinguish `missing`, `null`, and a default value. Whether wildcards include `null` must also be defined.

## 5. Declaring Decision Tables in a DSL

A declarative DSL can represent a table directly in a source file.

~~~text
decision-table shipping_fee {
    inputs {
        area: DeliveryArea
        total: Money<VND>
        member: MemberType
    }

    outputs {
        fee: Money<VND>
    }

    hit-policy = UNIQUE

    rules {
        when area == NOI_THANH
         and total >= 1000000 VND
        then fee = 0 VND

        when area == NOI_THANH
         and total < 1000000 VND
         and member == VIP
        then fee = 10000 VND

        when area == NOI_THANH
         and total < 1000000 VND
         and member == STANDARD
        then fee = 25000 VND

        when area == NGOAI_THANH
        then fee = 40000 VND
    }
}
~~~

This example illustrates a table with the `UNIQUE` policy. The engine must ensure no two rows match a valid input simultaneously; if they do, it is a hit policy violation error.

### 5.1. Row-and-Column Syntax

Another DSL might use an explicit table:

~~~text
decision-table shipping_fee
    hit-policy UNIQUE

| area        | total          | member   | fee       |
| NOI_THANH   | >= 1000000 VND | -        | 0 VND     |
| NOI_THANH   | < 1000000 VND  | VIP      | 10000 VND |
| NOI_THANH   | < 1000000 VND  | STANDARD | 25000 VND |
| NGOAI_THANH | -              | -        | 40000 VND |
~~~

The dash symbol simply means wildcard in this example. A real-world DSL must choose a symbol that does not conflict with valid values.

### 5.2. Rule IDs

Each row can have an ID:

~~~text
rule R_SHIP_001:
    when area == NOI_THANH and total >= 1000000 VND
    then fee = 0 VND
~~~

Stable rule IDs are useful for auditing and monitoring. If IDs are auto-generated from row numbers, inserting a row can change the IDs of all subsequent rules.

### 5.3. Rule Descriptions

A rule can carry a description explaining its business meaning, policy source, or effective date. Descriptions do not replace execution conditions, but they help review and operations.

## 6. Common Hit Policies

Hit policies define how the engine handles the number of matching rows. Various standards and products use different names or variants; the DSL must publish the exact semantics of the dialect it supports.

| Hit policy | General Meaning |
|---|---|
| UNIQUE | At most one row may match |
| FIRST | Select the first matching row in order |
| ANY | Multiple rows may match if outputs are equivalent |
| PRIORITY | Select the outcome with the highest priority |
| COLLECT | Gather outcomes from all matching rows |
| RULE ORDER | Return outcomes in row order |
| OUTPUT ORDER | Return outcomes in output priority order |

### 6.1. UNIQUE

`UNIQUE` requires no more than one row to match an input. If no row matches, the outcome depends on the default/no-match policy. If multiple rows match, the engine reports a non-unique decision error.

`UNIQUE` fits when designers want each input case to have exactly one specific rule and overlaps are modeling errors.

### 6.2. FIRST

`FIRST` selects the first matching row in declaration order. Subsequent rows are not used for that evaluation's result.

This policy is useful when order is an intentional part of the policy, such as placing exception rules before general rules. However, adding or reordering rows can change results, so ordering must be reviewed and tested.

### 6.3. ANY

`ANY` allows multiple rows to match simultaneously if their outputs are equivalent according to defined equality rules. If rows match together but return different outputs, the engine reports a conflict.

`ANY` is useful when there are multiple ways to describe the same outcome and designers want to permit overlaps while disallowing conflicting outcomes.

### 6.4. PRIORITY

`PRIORITY` picks the output with the highest priority among the outputs of matching rows. Priority is typically determined by ordering within the output domain or dedicated metadata.

For example, a risk-classification decision may return `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL`. If multiple rules match, `PRIORITY` can choose the most severe level according to the published order.

### 6.5. COLLECT

`COLLECT` gathers outputs of all matching rows. The result is usually a list or set. Some dialects allow collectors like `SUM`, `MIN`, `MAX`, or `COUNT` over numeric outputs.

~~~text
hit-policy = COLLECT
aggregate = SUM
~~~

For instance, multiple surcharge rules may match together and each row contributes a fee. The engine sums those fees to compute the total surcharge.

### 6.6. RULE ORDER

`RULE ORDER` returns outputs of all matching rows in declaration order. It preserves rule ordering, which can be useful when order carries meaning for the consumer.

### 6.7. OUTPUT ORDER

`OUTPUT ORDER` returns results according to output priority order rather than declaration order. This requires an explicit comparison order or priority.

### 6.8. Hit Policies Must Match Result Types

`COLLECT` requires collectible outputs; `SUM` requires numeric outputs or types with defined addition; `PRIORITY` requires output ordering. Validators should reject nonsensical combinations rather than letting runtime fail late.

## 7. No-Match Policy and Default Results

Hit policies usually describe cases where rows match. The DSL must also specify what happens when no row matches.

### 7.1. No Matching Row

If an input falls outside all conditions, the engine may return a no-match result, a default value, an unknown status, or a diagnostic. Behavior depends on the business domain.

### 7.2. Default Output

A table can declare a default:

~~~text
default {
    decision = MANUAL_REVIEW
}
~~~

A default should be distinguished from a wildcard row. A wildcard row is a rule that can match alongside other rules; a default usually applies only after the engine determines no rule matched.

### 7.3. Reject or Fail Closed

For security, access control, or transaction approval decisions, a no-match may need to reject or route to review. Missing rules should not default to permitting.

### 7.4. Optional Result

Some APIs may return an `Optional` or a `DecisionResult` with a `NO_MATCH` status. This lets the caller decide the next action, though care must be taken that callers do not ignore the status.

### 7.5. Distinguishing No-Match from Evaluation Error

No-match means evaluation succeeded but no row satisfied its conditions. Evaluation error means evaluation could not complete, such as missing a required input or an error while computing an expression. The two cases need distinct diagnostics.

## 8. Table Completeness

A table is complete when every input in the valid domain is handled according to intended semantics.

### 8.1. Input Domain

To check completeness, the valid value domain of each input must be known. If `age` is a non-negative `Integer`, the domain may be 0 and above; if `area` is an enum, the domain is the set of declared members.

### 8.2. Coverage

Coverage indicates how much of the input domain or condition combinations are covered by rules. For small finite domains, all combinations can be enumerated; for continuous domains, interval and boundary analysis is needed.

### 8.3. Gaps

A gap is a valid input region that matches no row. For example, a fee table has `total` under 100,000 and over 500,000, omitting the interval from 100,000 to 500,000.

### 8.4. Wildcards and Completeness

A wildcard can cover a broad domain, but it can also make specific rules unreachable or cause overlaps. Tools should display the region covered by a wildcard.

### 8.5. Conditional Completeness

A table may be complete within an input domain already restricted by a prior decision. Therefore, validators should understand constraints and dependencies rather than checking every theoretically possible type value.

### 8.6. Defaults Do Not Replace Coverage Analysis

A default ensures an outcome on no-match, but it can mask a gap in business logic. Tools should distinguish coverage from specific rules versus fallback from a default.

## 9. Overlap, Conflict, and Uniqueness

Overlap occurs when two or more rows simultaneously satisfy a single input. Overlap can be an error or allowed behavior depending on the hit policy.

### 9.1. Unintended Overlap

Suppose two rows both match when `total` is greater than 1,000,000 VND, yet one row returns a 10% discount and the other returns a 20% discount. Under `UNIQUE`, this is an error; under `FIRST`, order determines the result.

### 9.2. Equivalent Overlap

Two rows may match simultaneously and return the same output. `ANY` permits this situation, though it is still worth considering whether to merge the rules to avoid duplicate maintenance.

### 9.3. Conflict Detection

A validator can compare row conditions to detect intersections. For complex expressions, the tool may not be able to fully prove intersection; in that case, it should report an `unknown` status rather than claiming no overlap exists.

### 9.4. How Does Priority Resolve Conflicts?

`PRIORITY` only resolves conflicts according to declared output priority. It does not prove that conditions are correct or that business priorities are sensible.

### 9.5. Unreachable Rules

A row may never be selected because an earlier `FIRST` row covers its entire domain or its condition is contradictory. Validators should warn about unreachable rules.

### 9.6. Dead Rules

A dead rule is a rule that cannot match under any valid input. It can indicate a faulty condition, a changed data schema, or an obsolete rule that is no longer needed.

## 10. Rule Ordering and Precedence

Row order may or may not carry meaning depending on the hit policy.

### 10.1. Order-Independent Policies

`UNIQUE` and `ANY` should not use row order to resolve conflicts. `PRIORITY` uses declared output priority order, not necessarily row position.

### 10.2. FIRST and RULE ORDER

With `FIRST`, row order determines the winning rule. With `RULE ORDER`, row order determines the order of returned outcomes. Therefore, changing row position is a logic change that can impact production.

### 10.3. Specificity

Some DSLs provide a policy selecting the most specific rule, such as prioritizing a condition with more constraints. Specificity must be defined by an explicit algorithm; the engine should not guess that a longer condition is always more important.

### 10.4. Explicit Priority

Priority can be declared on individual rules:

~~~text
rule urgent_case priority 100:
    when risk == CRITICAL
    then route = IMMEDIATE_REVIEW
~~~

If rule priority is used, define tie-breakers when equal and how it combines with the hit policy.

### 10.5. Do Not Mix Implicit Precedences

Combining row order, rule priority, output priority, and specificity without an overarching rule makes tables hard to predict. Choose one primary hit policy and add secondary mechanisms only when clearly needed.

## 11. Data Types and Condition Matching

Decision tables are only reliable when inputs, conditions, and outputs are type-checked.

### 11.1. Numeric

Integers, decimals, and currencies need appropriate comparison operations. For `Money`, specify currency and rounding rules; do not compare two amounts in different currencies as if they shared a unit.

### 11.2. String

String matching may be case-sensitive or case-insensitive. Specify Unicode normalization, trimming, and collation if text comparison carries business meaning.

### 11.3. Enum

Enums restrict input and output domains. Validators can detect nonexistent values before runtime.

### 11.4. Date and Time

Temporal conditions must specify timezone, instant, local date, and interval boundaries. For example, "before 17:00" requires knowing which timezone applies and whether 17:00 itself is included.

### 11.5. Duration

`Duration` is a span of time, not an absolute date/time. Comparing `Duration` values requires consistent units or conversion to a canonical representation.

### 11.6. Collection

Conditions can check element existence, subset relationships, or element count. The DSL must specify whether collection equality is ordered, set-based, or multiset-based.

### 11.7. Records and Objects

A condition can access fields of an input object. Semantic analysis must verify field existence and access permissions.

### 11.8. Coercion

Do not silently convert the string `"100"` to a number in all contexts. Coercion must be explicitly defined to avoid comparing strings with numbers in unintended ways.

## 12. Null, Missing, and Unknown

These three states can produce different outcomes in decision logic.

### 12.1. Null

`Null` represents a value explicitly defined as absent or empty according to the data model.

### 12.2. Missing

`Missing` means an input field was not provided. It may indicate a schema error or an optional field.

### 12.3. Unknown

`Unknown` can occur when data is not yet determined or an expression cannot be evaluated due to missing information. Some DSLs use three-valued logic (`true`/`false`/`unknown`).

### 12.4. Comparing with Null

In many languages, regular comparisons with `null` do not return `true` or `false` as users expect. The DSL must define operators like `is null`, `is missing`, or `exists` instead of relying on implicit behavior.

### 12.5. Unknown in Conditions

If a condition returns `unknown`, the engine may treat the row as non-matching, report an error, or propagate `unknown` according to dedicated semantics. Rules must be consistent across operators and hit policies.

### 12.6. Do Not Turn Data Errors into No-Match

If a required input is missing, treating all rows as non-matching can lead to wrong fallbacks. Usually, inputs should be validated before evaluating the table.

## 13. Expressions and Functions in Decision Tables

A decision table can use expressions to describe conditions more complex than direct comparisons.

### 13.1. Input Expressions

Inputs can be computed from context:

~~~text
input customerAge = yearsBetween(customer.birthDate, today())
~~~

Expressions need a return type and error-handling rules.

### 13.2. Condition Expressions

Conditions can combine multiple properties:

~~~text
customer.active
and order.total >= policy.minimum
and order.country in policy.allowedCountries
~~~

### 13.3. Pure Functions

Pure functions should be preferred in conditions: identical inputs yield identical outputs with no side effects. Calling APIs or mutating state during evaluation makes results hard to reproduce and hard to test.

### 13.4. Input Snapshots

The engine should evaluate all rows against the same input snapshot. If data changes while checking rows, two rules could be evaluated on different states.

### 13.5. Timeouts and Limits

Complex expressions or domain functions need time and resource bounds. A decision table must not be able to cause infinite loops or unbounded queries.

### 13.6. Evaluation Errors

If a function throws an error, the engine must distinguish computation errors from `false` conditions. It can halt the entire table, mark the rule as failed, or use an error policy, provided the behavior is defined.

## 14. Multiple Outputs and Result Types

A decision table can return multiple fields instead of a single value.

### 14.1. Multiple Output Columns

For example, a loan decision may return:

- `decision`: `APPROVE`, `REJECT`, or `REVIEW`.
- `interestRate`: interest rate percentage.
- `creditLimit`: credit limit.
- `reasonCode`: reason code.

### 14.2. Output Records

Results can be packaged into a typed record:

~~~text
type LoanDecision = {
    decision: DecisionStatus
    interestRate: Percentage
    creditLimit: Money<VND>
    reasonCode: String
}
~~~

### 14.3. Output Consistency

Output columns may have cross-field constraints. For example, `REJECT` must not return a positive `creditLimit`; `APPROVE` requires an `interestRate`. Validators can check schemas or constraints after computing outputs.

### 14.4. Output Nullability

An output may not apply in a particular branch. Declare nullable or union types rather than leaving cells blank with unclear meaning.

### 14.5. Output Aggregation

With `COLLECT`, each row may return a record. The aggregator must specify whether the result is a list, a set, or an aggregation operation, and how duplicate elements are handled.

## 15. Combining Multiple Decision Tables

A large decision can be split into smaller tables to manage individual business parts.

### 15.1. Decision Chaining

~~~mermaid
flowchart TD
    A[Customer information] --> B[Risk classification table]
    B --> C[Risk category]
    C --> D[Credit limit determination table]
    D --> E[Credit limit]
    E --> F[Final decision table]
    F --> G[Approve / Reject / Review]
~~~

### 15.2. Dependencies

A decision graph requires a clear ordering. A downstream table is only evaluated once its dependent inputs have values.

### 15.3. Reuse

A customer classification table can be used by multiple workflows. Tables should be versioned and identified so callers know exactly which policy is applied.

### 15.4. Avoiding Dependency Cycles

If table A needs B's output and B needs A's output, standard sequential evaluation is impossible. Cycles must be detected or handled using specially designed fixed-point resolution semantics.

### 15.5. Composed Decisions

A decision service may invoke multiple tables and combine outcomes. Record decision IDs, each table's version, and input snapshots to explain the overall result.

## 16. Decision Tables and Other Rule Forms

Rule DSLs can support multiple logic representations. Each suits a different class of problem.

| Representation | Best suited when |
|---|---|
| Decision table | Many condition-outcome combinations need comparison |
| If/else | Short control flow with clear ordering |
| Decision tree | Sequential branching and questions need visualization |
| Rule set | Many independent rules can activate |
| Truth table | Finite Boolean logic |
| State machine | Behavior depends on states and events over time |
| Workflow | Orchestrating steps, tasks, and dependencies |

### 16.1. Decision Trees

Decision trees represent condition checks branch by branch. They can be easy to read with few sequential questions, but many condition combinations can create deep trees with repeated branches.

### 16.2. Rule Sets

Rule sets can allow multiple independent rules to activate together and produce side effects. Decision tables usually focus on mapping inputs to outputs, though a DSL may support action-describing outputs.

### 16.3. State Machines

State machines describe current state, events, and state transitions. A decision table can be used to decide transitions or guards, but it does not describe the entire lifecycle on its own.

### 16.4. If/else

`If`/`else` fits small control logic. As conditions and exceptions grow, decision tables help separate rule data from control flow.

## 17. Integration with Decision Model and Notation

Decision Model and Notation (DMN) is an OMG standard for modeling decisions and decision requirements, in which decision tables are a key representation.

### 17.1. Decision Requirements Graph

DMN can describe decisions, input data, and dependencies between them using a Decision Requirements Graph (DRG). This helps designers see which data or other decisions a decision depends on.

### 17.2. FEEL

DMN uses Friendly Enough Expression Language (FEEL) for expressions in models. FEEL has dedicated semantics for types, ranges, lists, and expressions. Another DSL should not claim FEEL compatibility without implementing the relevant specification properly.

### 17.3. Hit Policies

DMN defines hit policies such as `Unique`, `First`, `Any`, `Priority`, `Collect`, `Rule Order`, and `Output Order`. A DSL may choose to support a subset or provide extended policies, but differences must be documented clearly.

### 17.4. Import/Export

If a DSL needs to exchange decision models with DMN tools, metadata, expressions, types, hit policies, and outputs must be mapped. Not every DSL syntax can be converted losslessly to DMN.

### 17.5. Standards and Implementations

A product may support part of a standard or provide proprietary extensions. Documentation must clearly state compatibility levels, versions, and limitations so users are not misled.

## 18. Validation and Static Analysis

Validators check decision tables before publishing or execution.

### 18.1. Structural Validation

Check that the table has input and output definitions, valid column counts, enough cells per row, and no duplicate rule IDs.

### 18.2. Type Validation

Check that input, condition, and output types are compatible. For example, disallow comparing `Money` with `Date` or assigning `String` to a `Boolean` output unless a conversion is declared.

### 18.3. Hit Policy Validation

`UNIQUE` requires overlap analysis; `ANY` requires checking output equivalence in overlapping regions; `COLLECT` requires compatible outputs and aggregators.

### 18.4. Completeness Analysis

Analyze uncovered input regions and display examples or constraints causing gaps.

### 18.5. Redundancy Analysis

Two rules with equivalent conditions and identical outputs may be redundant. Tools can warn so owners decide whether to merge them or keep them for audit reasons.

### 18.6. Unreachable Rules

Detect rules completely shadowed by an earlier rule under `FIRST`, or rules that cannot be satisfied due to contradictory conditions.

### 18.7. Expression Safety

Check whether called functions are allowed in a decision context, whether they have side effects, and whether they can consume excessive resources.

### 18.8. Static Analysis Limits

For general expressions or external data, tools may not be able to prove overlap or completeness. Results should have `proven`, `disproven`, or `unknown` statuses rather than making overconfident claims.

## 19. Executing Decision Tables at Runtime

The runtime receives inputs, normalizes data, evaluates rows, and applies the hit policy to produce a result.

### 19.1. Input Binding

Callers provide values by name or record structure. The engine checks required fields, types, and constraints before starting matching.

### 19.2. Normalization

If the DSL allows normalization such as trimming strings or normalizing enums, this should happen in a defined step. Do not silently alter original data using undocumented rules.

### 19.3. Row Evaluation

The engine evaluates a row's conditions. For `AND` conditions, it can stop when one condition is `false` if expressions are pure and side-effect free. If the DSL has short-circuit semantics, specify them.

### 19.4. Match Collection

The engine collects matching rows or stops early under the `FIRST` policy. For other policies, it may need to evaluate every row to determine the final outcome.

### 19.5. Hit Policy Application

After determining the match set, the engine applies `UNIQUE`, `ANY`, `PRIORITY`, `COLLECT`, or the declared policy.

### 19.6. Result Object

The result should contain outputs, decision/table ID, version, match status, applied rule IDs, and diagnostics if any. Callers can use metadata for auditing without re-querying source.

### 19.7. Determinism

The same table version and the same input snapshot must produce the same outcome if expressions do not use time, randomness, or unpinned external sources.

## 20. Performance and Optimization

A decision table may contain hundreds or thousands of rules. The engine needs to optimize while preserving semantics.

### 20.1. Precompiling Conditions

Parsers and semantic analyzers can convert conditions into an intermediate representation to avoid reparsing on every evaluation.

### 20.2. Indexing by Input

Equality conditions on enums or keys can be indexed to reduce the number of rows examined. Range conditions can use interval indexes when beneficial.

### 20.3. Short-Circuiting

When the policy allows, the engine can stop as soon as the outcome is known. `FIRST` can typically stop after the first matching row; `UNIQUE` must continue far enough to detect a second matching row.

### 20.4. Decision Cache

Results can be cached by input key if the decision is pure, dependent data is versioned, and cache invalidation is defined. Do not cache decisions that depend on time or external state without including them in the key.

### 20.5. Batch Evaluation

Some workloads evaluate many inputs. A batch API can reduce overhead, provided each input has its own context and result.

### 20.6. Profiling

Track the number of rows evaluated, evaluation time, rule matches, and expression cost. Do not log sensitive inputs in profiling logs.

### 20.7. Do Not Optimize by Altering Order

Reordering rules can change `FIRST` or `RULE ORDER`. Optimizers may reorder only when semantic equivalence is proven.

## 21. Testing Decision Tables

Testing should cover individual rules, condition boundaries, overlaps, no-match, and hit policies.

### 21.1. Per-Row Tests

Create at least one representative input to confirm each rule can match and return the expected output.

### 21.2. Boundary Tests

For conditions `total < 1,000,000` and `total >= 1,000,000`, test values just below, equal to, and just above the threshold. For date ranges, test endpoints as well.

### 21.3. No-Match Tests

Create inputs matching no row and verify the default, rejection, or `NO_MATCH` result.

### 21.4. Overlap Tests

Create inputs intentionally matching multiple rows. Verify `UNIQUE` raises an error, `FIRST` selects the row in order, `ANY` checks output equivalence, and `COLLECT` returns all results.

### 21.5. Type and Missing Input Tests

Test wrong-type inputs, missing fields, `null`, `unknown`, and out-of-domain values.

### 21.6. Property-Based Testing

Generate many inputs within the domain to check invariants such as no negative fees, limits never exceeding caps, or decisions never entering contradictory states.

### 21.7. Pairwise and Combinatorial Testing

When there are many inputs, all combinations can be too large. Pairwise or combinatorial testing picks a set of cases covering interactions between pairs or key groups of conditions.

### 21.8. Regression Tests

Any rule change can alter old decisions. Store inputs/outputs of important cases to compare across versions.

### 21.9. Golden Decision Tests

Store fixtures containing inputs, expected outputs, and expected rule IDs. This detects unintended changes in hit policies or rule ordering.

### 21.10. Explanation Tests

Beyond outputs, verify rule IDs and reason codes so users can trace why an outcome was chosen.

## 22. Versioning and Rule Lifecycle Management

Decision tables often reflect business policies effective over time. Versions and lifecycles must be clearly managed.

### 22.1. Immutable Versions

A released version should be treated as immutable. Modifying rules creates a new version so old decisions can be reproduced.

### 22.2. Effective Dates

Tables can have effective start and end timestamps. Specify timezone, endpoints, and behavior when two versions have overlapping effective intervals.

### 22.3. Draft and Published

Drafts can be edited and tested; published versions are used by the runtime. Publishing should tie into validation and approval under governance workflows.

### 22.4. Rollback

It should be possible to revert to a previous version if a new version causes errors. Rollback must specify whether it applies to new decisions, in-flight decisions, or both.

### 22.5. Audit History

Record who created, edited, approved, what changed, and which version was deployed. History should not store only the final content.

### 22.6. Migration

Renaming inputs, output types, or hit policies can break callers. Schema versioning, migration notes, and compatibility checks are required before release.

## 23. Explaining Results and Auditability

A good rule system must be able to explain the decisions it makes.

### 23.1. Matched Rule IDs

The engine can return IDs of matched rules. With `FIRST`, that is the selected rule; with `COLLECT`, it is all rules contributing to the result.

### 23.2. Decision Trace

Traces can record normalized inputs, rows examined, each condition's result, rule matches, and the hit policy. Sensitive data should be masked or access-controlled.

### 23.3. Reason Codes

Outputs can include reason codes such as `HIGH_RISK`, `INSUFFICIENT_DATA`, or `VIP_DISCOUNT`. Stable reason codes assist reporting and customer support.

### 23.4. Explainability for Business Users

An interface can display an explanation such as "Order is inner-city and has a value of at least 1,000,000 VND, so shipping is free." Explanations should be generated from rule metadata and actual inputs.

### 23.5. Do Not Over-Store Data

Audits need enough data to reproduce decisions without storing unnecessary personal data or credentials. Filtered input snapshots or access-controlled references to records can be used.

### 23.6. Correlation IDs

Linking decision IDs with requests, workflows, and transactions enables tracing from initial input to final action.

## 24. Security and Permission Governance

Decision tables can determine access rights, approvals, pricing, and transaction limits. Therefore, table changes can have major impacts.

### 24.1. Edit Permissions

Only authorized users may create or edit decision tables. View, test, and publish permissions can be separated.

### 24.2. Approval Workflow

Sensitive policies may require peer review or two-person approval before publishing. Workflows must record the approved version.

### 24.3. Separation of Duties

The rule author and the publisher can be two separate roles to reduce the risk of uncontrolled changes.

### 24.4. Input Trust

Do not assume inputs from callers are trustworthy. Validate schema, domain, authorization, and data sources before evaluation.

### 24.5. Expression Sandbox

If the DSL permits arbitrary expressions, restrict callable functions, side effects, time, and memory. Do not execute untrusted scripts with main runtime privileges.

### 24.6. Versioning and Integrity

Released rule artifacts can be signed or checksummed to detect out-of-band modifications. The runtime only loads versions from trusted sources.

### 24.7. Sensitive Decision Data

Inputs may contain financial data or identifying information. Traces and reports require proper access control, retention, and redaction.

## 25. Integrating Decision Tables with Workflows and APIs

A decision table is often one step in a broader process.

### 25.1. Calling from a Workflow

~~~text
workflow approve_order {
    task load_order
    task decide after success(load_order) {
        use decision-table order_approval
    }
    task notify after success(decide)
}
~~~

The workflow is responsible for fetching data and orchestrating; the decision table returns the business outcome.

### 25.2. Decision Service API

A decision table can be exposed via an API that accepts an input record and returns output alongside metadata. The API needs versioned endpoints or decision versions so callers control changes.

### 25.3. Error Mapping

No-match, invalid input, evaluation error, and conflict should have distinct error codes. Callers need to distinguish business errors from technical errors.

### 25.4. Transaction Boundaries

Decision evaluation should generally be a pure operation. If subsequent side effects occur such as database writes or message publishing, the workflow or service layer is responsible for transactions and retries.

### 25.5. Idempotency

If a decision triggers actions, callers must ensure retried requests do not produce duplicate side effects. The decision table only returns a result; idempotency mechanisms usually live in the business processing layer.

## 26. Comprehensive Example: Order Approval Decision

Suppose a system needs to decide whether an order is automatically approved, rejected, or routed for manual review. Inputs include total value, customer status, and risk level.

### 26.1. Input and Output Model

~~~text
enum CustomerStatus {
    ACTIVE
    NEW
    SUSPENDED
}

enum RiskLevel {
    LOW
    MEDIUM
    HIGH
    CRITICAL
}

enum ApprovalDecision {
    APPROVE
    REJECT
    MANUAL_REVIEW
}
~~~

Input record:

~~~text
type OrderContext = {
    total: Money<VND>
    customerStatus: CustomerStatus
    risk: RiskLevel
}
~~~

Output record:

~~~text
type ApprovalResult = {
    decision: ApprovalDecision
    reasonCode: String
}
~~~

### 26.2. Decision Table

| Total Value | Customer | Risk | Decision | Reason |
|---|---|---|---|---|
| Any | SUSPENDED | Any | REJECT | CUSTOMER_SUSPENDED |
| Any | Any | CRITICAL | REJECT | CRITICAL_RISK |
| Over 50,000,000 VND | Any | Any | MANUAL_REVIEW | HIGH_VALUE |
| Any | NEW | HIGH | MANUAL_REVIEW | NEW_CUSTOMER_HIGH_RISK |
| Up to 50,000,000 VND | ACTIVE | LOW | APPROVE | STANDARD_APPROVAL |

This table illustrates that multiple rules can overlap. For instance, a high-value order with `CRITICAL` risk satisfies both the `CRITICAL` risk row and the high-value row. Thus, an appropriate hit policy must be selected or conditions redesigned.

### 26.3. Intentional Use of FIRST

If policy dictates that suspended customers and critical risks must be handled first, `FIRST` can be used in the order:

1. `SUSPENDED` customer.
2. `CRITICAL` risk.
3. High value.
4. New customer with high risk.
5. Auto-approval condition.

In this case, row position is part of the logic and must be tested.

### 26.4. Designing UNIQUE by Partitioning Domains

If `UNIQUE` is desired, domains must be split so there is no overlap. Risk conditions can be specified first, followed by partitioning value and customer status into disjoint combinations. The validator must confirm no intersection between rows within the valid domain.

### 26.5. No-Match

If no row matches, the system can return `MANUAL_REVIEW` with reason code `NO_MATCH` or report an error if the table is expected to cover all cases. The choice must align with policy and should not implicitly permit the transaction.

### 26.6. Decision Trace

The result should include decision table ID, version, matched rule ID, output, and correlation ID. Operators can determine why the order was approved or routed for review.

## 27. Common Mistakes

### 27.1. Not Declaring a Hit Policy

When multiple rows match, the engine may not know whether to pick one or collect all. The hit policy must be stated explicitly and validated.

### 27.2. Using FIRST Without Managing Order

Inserting a row at the top can change outcomes. Treat row reordering as a logic change requiring review and regression testing.

### 27.3. Overly Broad Wildcards

Wildcards can make a rule cover too many cases and shadow specific rules below it. Overlap and reachability analysis is required.

### 27.4. Ignoring No-Match

If no row matches, the runtime may return an unclear status or the caller may mishandle it. Declare a default or no-match policy.

### 27.5. Mixing Null with Missing

Data not sent and data explicitly set to `null` can carry different business meanings. The schema must distinguish them.

### 27.6. Comparing Incompatible Types

Comparing amounts in different currencies or timestamps in different timezones can yield wrong results. Use domain types and explicit conversions.

### 27.7. Putting Side Effects in Conditions

Calling APIs or updating state during matching makes results order-dependent and prone to repeated execution. Conditions should be pure and reproducible.

### 27.8. Not Checking Coverage

Tables may lack value ranges or status combinations. Completeness analysis and boundary testing are required.

### 27.9. Not Versioning Policies

Editing an active table directly makes historical decisions impossible to explain. Publish immutable versions and store the version in traces.

### 27.10. Not Explaining Outcomes

Returning only `APPROVE` or `REJECT` may be insufficient for auditing. Include appropriate rule IDs, reason codes, and traces.

### 27.11. Treating All Overlaps as Errors

Policies such as `COLLECT` or `PRIORITY` are designed to handle multiple matching rows. Analyze overlaps according to the hit policy rather than forbidding all of them.

### 27.12. Assuming All Overlaps Are Safe

`FIRST` or `PRIORITY` can hide business conflicts. Even when the policy allows overlaps, ordering and priority levels must still be checked and explained.

## 28. Principles for Designing Decision Tables in a DSL

A good rule and decision DSL helps authors express logic clearly, checkably, and explainably.

### 28.1. Typed Input/Output Definitions

Each column needs a name, type, source, and constraints. Avoid letting the engine infer types from individual cell values.

### 28.2. Explicit Hit Policies

Declare `UNIQUE`, `FIRST`, `ANY`, `PRIORITY`, `COLLECT`, or supported policies. Verify that output schemas are compatible with the policy.

### 28.3. Clear No-Match Handling

Define a default, rejection, optional result, or error. Do not leave callers to guess state when no rows match.

### 28.4. Completeness and Overlap Analysis

Tools should detect gaps, overlaps, unreachable rules, and redundancy within provable limits.

### 28.5. Pure Conditions

Restrict expression side effects and use consistent input snapshots so outcomes are reproducible.

### 28.6. Explainable Outputs

Retain rule IDs, reason codes, decision versions, and trace metadata for auditing and operational support.

### 28.7. Immutable Versioning

Policy changes create new versions; manage effective dates, approvals, and rollbacks cleanly.

### 28.8. Boundary and Conflict Testing

Test each row, boundaries, no-match, overlaps, and hit policies. Maintain regression cases for critical decisions.

### 28.9. Separating Decisions from Orchestration

Decision tables return results; workflows or services orchestrate side effects. This separation keeps tables easy to test and reuse.

### 28.10. Publishing DSL Semantics

Documentation must define cell syntax, wildcards, ranges, null, equality, ordering, priority, aggregation, and evaluation errors. Avoid letting behavior implicitly depend on implementation details.

## 29. Key Terms to Remember

| Term | Meaning |
|---|---|
| Decision Table | Table representing rules via conditions and outcomes |
| Input Column | Column declaring input data for a decision |
| Output Column | Column declaring outcomes of a decision |
| Rule Row | A rule row containing conditions and outputs |
| Hit Policy | Policy handling zero, one, or multiple matching rows |
| UNIQUE | Requires at most one row to match |
| FIRST | Selects the first matching row in order |
| ANY | Permits multiple matching rows if outputs are equivalent |
| PRIORITY | Selects the output with the highest priority |
| COLLECT | Gathers outcomes from all matching rows |
| RULE ORDER | Returns outcomes in row declaration order |
| OUTPUT ORDER | Returns outcomes in output priority order |
| Wildcard | Condition placing no restriction on an input |
| No-match | No row satisfies its conditions |
| Completeness | Degree of coverage over the valid input domain |
| Coverage Gap | Input region covered by no rule |
| Overlap | Input region causing multiple rows to match simultaneously |
| Conflict | Multiple rules producing incompatible outcomes |
| Unreachable Rule | Rule that cannot be selected for any valid input |
| Decision Requirements Graph | Graph describing dependencies between decisions |
| DMN | OMG's decision modeling standard |
| FEEL | Expression language used in DMN |
| Decision Trace | Evaluation trace and rules applied |
| Reason Code | Code explaining a decision outcome |
| Effective Date | Time at which a policy version takes effect |
| Regression Test | Test detecting unintended changes to prior outcomes |

Decision tables help express business logic as conditions and outcomes that can be read, compared, and verified. In a DSL, a decision table needs typed inputs/outputs, clear condition syntax, an explicit hit policy, and published no-match behavior. Completeness, overlap, conflict, and unreachable-rule analyses help uncover flaws before release; runtime traces, versions, and reason codes help explain decisions after deployment. When conditions are kept pure, policies are versioned, and boundary cases are tested, decision tables become a maintainable rule organization suited for collaboration between domain experts and development teams.
