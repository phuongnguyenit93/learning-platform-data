# Business Rules

A business rule is a statement meaningful to an organization's operations that describes conditions, limits, policies, or ways of making decisions within a domain. Rules may determine who is allowed to perform an action, when an order is accepted, how a discount level is calculated, or what data must be present before a workflow proceeds. In a Domain-Specific Language (DSL), business rules are represented using concepts close to how domain experts articulate work, so that programs can read, validate, and execute them consistently.

Business rules bridge organizational policy and software behavior. They help software reflect how the domain operates while clarifying the DSL's boundaries: the language should model only the policies and decisions belonging to the domain it serves. Details such as how to open a network connection, store objects in memory, or send a SQL query usually belong to the implementation layer, unless those themselves are concepts domain users need to control.

## 1. What Is a Business Rule?

A business rule expresses what the organization or domain requires to be true, permitted, prohibited, or computed according to a policy. It can usually be stated in natural language before being translated into a DSL.

Examples in the sales domain:

- An order is confirmed only when it contains at least one item.
- Gold-tier customers receive a 10% discount on eligible products.
- Orders with a total value of 2,000,000 VND or more receive free shipping.
- Payment is not accepted if the payment method has expired.

These statements describe sales policies. They differ from technical requirements such as "use HTTP/2," "cache for 30 seconds," or "encrypt data with a specific algorithm." A business rule may lead to a technical choice, but the rule itself is defined by the domain's meaning and goals.

A rule typically has three basic components:

1. **Condition:** the circumstances or data to be evaluated.
2. **Conclusion or outcome:** what is determined when the condition is satisfied.
3. **Scope and exceptions:** the subjects, timeframe, channels, or cases to which the rule applies, along with exempted situations.

For example, "If the customer is Gold tier and the product is in the promotional list, apply a 10% discount to that product" has customer tier and product status as its condition; the discount rate as its outcome; and eligible products in the campaign as its scope. If the policy includes time limits, quantity limits, or exceptions, those factors must also be described.

## 2. Distinguishing Business Rules from Technical Logic

In a software system, business logic and technical logic coexist, yet they answer different questions.

| Type of logic | Question answered | Example |
|---|---|---|
| Business rule | What does the organization want to decide or require? | Orders over 2,000,000 VND receive free shipping |
| Domain validation | Is the data valid according to domain concepts? | Order quantity must be greater than 0 |
| Application logic | When and in what sequence are features invoked? | After the order is confirmed, create a payment request |
| Technical detail | How does the system implement the functionality? | Send an HTTP request to the payment gateway and write logs |

The boundary between groups can depend on the system. For example, the rule "an account may have at most three active login sessions" may be an organizational security policy. Storing session counters in Redis is a technical detail. An account policy DSL can represent the three-session limit without needing to describe how Redis operates.

A useful distinction is to ask whether a domain expert can confirm the statement as true or false based on the organization's policies and operations. If the answer depends primarily on libraries, protocols, data structures, or deployment platforms, that content usually belongs to the technical layer.

## 3. Common Types of Rules

Business rules can serve several roles. Categorizing them helps choose the right representation in a DSL.

### 3.1. Constraint Rules

A constraint rule defines a mandatory condition or limit that must not be violated. It is commonly used to validate data or prevent an invalid state.

Examples:

- The quantity of a line item must be a positive integer.
- A contract end date must not precede its start date.
- A locked account cannot create new transactions.

A constraint can be checked at data entry, upon saving data, or immediately before performing an action. The DSL needs to specify when checks occur and how errors are reported so users know which data violated the rule.

### 3.2. Derivation Rules

A derivation rule produces a value or conclusion from known facts.

Examples:

- Line item subtotal equals unit price multiplied by quantity.
- A customer is classified as Silver tier if total annual spending reaches the specified threshold.
- An order is marked as priority delivery if it meets service type and address conditions.

Derivation rules should clearly state input data, formula or conditions, result type, and how missing data is handled. Avoid having two rules compute the same value using different formulas without a mechanism to determine which rule takes effect.

### 3.3. Decision Rules

A decision rule maps one or more conditions to an outcome, such as approve, reject, categorize, or select a fee tier.

For example, an underwriting policy may decide credit limits based on credit score and income. When multiple conditions combine, a decision table is often easier to read and cross-check than a chain of nested conditions.

### 3.4. Action and Event-Reaction Rules

Some rules specify actions to take when an event occurs, such as creating a review request when a transaction exceeds a threshold or routing a case to manual inspection. These are rules that can trigger external side effects.

Business decisions should be separated from the technical actions executing those decisions. A rule may state "require manual review"; the application or execution engine is responsible for creating the task, sending notifications, and recording the outcome. This separation makes rules easier to test and prevents repeated evaluations from accidentally sending duplicate notifications or creating duplicate transactions.

## 4. Representing Rules in a DSL

A DSL can offer multiple forms of representation. The choice depends on policy complexity, rule authors, and validation needs.

### 4.1. Conditional Expressions

For simple rules, conditional expressions are usually clear enough:

```text
rule "free-shipping" {
    when order.total >= 2000000
    then order.shippingFee = 0
}
```

The DSL snippet above states that when total order value reaches the threshold, shipping fee is set to zero. Names `order.total` and `order.shippingFee` are domain concepts. The DSL can check data types, currency units, field update permissions, and valid thresholds.

Another DSL might use a form closer to natural language:

```text
when order.total is at least 2_000_000 VND
then shipping is free
```

Concrete syntax may vary, but semantics must be clear: whether the compared value is the total before or after discount, whether the threshold is inclusive, and which order types the rule applies to.

### 4.2. Decision Tables

When a decision depends on multiple conditions, a decision table helps present combinations systematically.

Illustrative example of a shipping fee policy:

| Order total | Delivery zone | Priority member | Outcome |
|---|---|---|---|
| From 2,000,000 VND | Any | Any | Free |
| Under 2,000,000 VND | Inner city | Yes | Free |
| Under 2,000,000 VND | Inner city | No | Standard fee |
| Under 2,000,000 VND | Suburbs | Any | Zone-based fee |

Tables help domain experts spot missing cases or overlapping conditions. When translating into a DSL, clearly define "Any," priority order if multiple rows match, and behavior when no row matches.

### 4.3. Decision Trees

A decision tree expresses questions step by step. It is useful when a decision has a clear sequence of checks, such as determining whether an application requires additional review. Each node is a condition, each branch is a possible result, and each leaf is a final decision.

Trees can be intuitive with a moderate number of branches. If the number of conditions grows rapidly, a decision table or structured rule set may be easier to manage. Regardless of form, evaluation order and the path leading to an outcome must be explainable.

### 4.4. Structured Rule Sets

A DSL can allow declaring multiple independent rules:

```text
rule "minimum-order-value" {
    when order.itemCount == 0
    then reject order with "Order must have at least one item"
}

rule "gold-member-discount" {
    when customer.tier == Gold and item.isEligibleForPromotion
    then apply discount 10 percent to item
}
```

This structure makes it easy to name, describe, group, and version individual rules. A rule name should reflect its business intent. The description can record policy source, owner, effective date, and change rationale.

## 5. Data and Context for Rule Evaluation

A rule can be evaluated accurately only when input data has clear meaning and timing. The DSL needs to specify which facts are available, where they come from, and whether they can change during evaluation.

Questions to resolve include:

- **Data types:** which types represent monetary amounts, quantities, dates, rates, and states?
- **Units:** which currency applies to monetary amounts; are durations measured in seconds, minutes, or days; do rates use percentages or decimals?
- **Missing data:** if customer tier or date of birth is unknown, is the condition treated as false, unknown, or an error?
- **Timing:** does the rule use data as of order creation, payment, or processing time?
- **Data source:** are facts retrieved from profiles, transactions, configuration, or external services?
- **Consistency:** are facts read from a single consistent snapshot, or can they come from different points in time?

For example, the rule "a customer receives a discount if they are a Gold member" needs to know the membership tier at the time the offer is applied. If membership tier changes between order creation and payment, the system must have a clear policy on when the tier is locked in.

Unknown values must be handled explicitly. If a DSL silently treats missing data as `false`, a policy may wrongly reject or approve cases. Some DSLs use three-valued logic (`true`, `false`, `unknown`) or require mandatory data to be validated prior to evaluation. Whichever choice is made must be documented in the language semantics.

## 6. Evaluation Semantics and Rule Conflicts

When multiple rules apply simultaneously, the DSL must define how they are evaluated and how results are combined. Otherwise, programs may produce different results depending on execution order or runtime implementation.

### 6.1. Evaluation Order

Several common models exist:

- **Declaration-order evaluation:** rules are processed in the order they appear in the document.
- **Explicit priority:** each rule has a priority level; higher-priority rules are evaluated first or take precedence.
- **Simultaneous condition matching:** the system finds all matching rules and then applies a defined combination policy.
- **Inference on new facts:** the outcome of one rule can become a fact triggering another rule.

Each model has its own strengths and risks. Declaration order is easy to understand, yet reordering a file can change results. Explicit priority is easier to control, though a convention is needed when two rules share the same priority. Multi-step inference is flexible, yet requires controlling loops and termination conditions.

### 6.2. Conflicting Rules

Conflicts occur when multiple applicable rules produce incompatible outcomes. For example, one rule sets shipping fee to zero while another requires charging a zone-based fee. The DSL must define a conflict resolution policy such as priority, more specific scope, mutual exclusion, or reporting an error when configurations contradict.

The runtime should not arbitrarily pick a rule. If a field may hold only one final value, the language should detect cases where multiple rules write to that field without a combination mechanism. If multiple rules are allowed to accumulate, such as independent surcharges, the combination operation must also be clearly specified.

### 6.3. Loops and Inference Chains

In an inference model, rule A may produce a fact that triggers rule B, and then rule B modifies a condition of A. Without limits, the process can loop indefinitely or yield unstable results.

A DSL can prevent dependency cycles, cap evaluation steps, allow only certain result types to serve as new facts, or require rules to be monotonic in certain inference models. Error messages should point out the chain of rules causing the issue so authors can fix the configuration.

## 7. Rule Validation and Error Messages

Business rules should be checked at multiple stages. Some errors can be caught before running; others surface only with real data.

**Static checks** can detect:

- Invalid syntax or missing required components.
- References to nonexistent fields, types, or objects.
- Comparisons of incompatible types.
- Mismatched units, such as comparing different currencies without a defined conversion.
- Duplicate rule names, unsatisfiable conditions, or conflicts determinable from configuration.

**Runtime checks** can detect:

- Input data that is missing or out of allowed range.
- Failure to fetch required facts from an external source.
- No rule matching the current case.
- Multiple rules producing conflicting results.
- Errors while executing a requested post-decision action.

Good error messages should state the rule name, relevant data or condition, actual value if safe to display, and how to fix it. For example: "Rule `minimum-order-value` rejected the order because it has no line items" is more helpful than a generic "Rule failed."

Rule configuration errors must be distinguished from valid rejection outcomes. An order failing to qualify for a promotion can be a normal business outcome, whereas an expression referencing a nonexistent field is an error in the DSL program. Clear classification helps the application decide whether to proceed, ask the user to fix data, or have an administrator fix the policy.

## 8. Testing and Explaining Outcomes

Rules often encode critical policies, so there must be a way to test them independently of underlying technical components.

A test suite should cover:

- **Typical cases:** common data and expected outcomes.
- **Condition boundaries:** just below, equal to, and just above thresholds.
- **Exceptions:** exempted subjects or special scopes.
- **Missing and mistyped data:** verifying behavior when information is incomplete.
- **Overlapping conditions:** multiple rules matching at the same time.
- **No matching rules:** verifying default behavior.
- **Time transitions:** rules taking effect or expiring at specified timestamps.

For example, for the 2,000,000 VND free shipping threshold, test order totals of 1,999,999, 2,000,000, and 2,000,001 VND. These three cases clarify whether the condition is "greater than" or "greater than or equal to."

Beyond the final outcome, the system can provide a rule trace: facts used, which rules were considered, which conditions evaluated true or false, which rules fired, and why the outcome was selected. Traces help business experts verify policies and help engineers debug issues. Sensitive data should be restricted in logs and shown only to authorized viewers.

## 9. Rule Lifecycle and Change Management

Business policies change frequently with markets, contracts, regulations, or internal decisions. If rules are scattered across source code, finding and updating them can be time-consuming and easily create inconsistent policy versions.

A rule management lifecycle may include:

1. **Capture:** record policies from authorized owners and define goals.
2. **Clarification:** turn natural language statements into unambiguous conditions, outcomes, scopes, and exceptions.
3. **Modeling:** choose suitable expressions, decision tables, or rule constructs in the DSL.
4. **Validation:** domain experts confirm meaning; tools check syntax, types, and conflicts.
5. **Testing:** run typical, boundary, exception, and regression cases.
6. **Approval and release:** record approvers, versions, and effective dates.
7. **Monitoring:** inspect actual outcomes, evaluation traces, and feedback to spot issues.

A rule may need governance attributes such as a stable identifier, human-readable name, description, owner, policy source, version, status, and validity period. Not every DSL needs all of these fields, but systems with frequently changing policies should consider them from the start.

When updating rules, determine whether changes apply only to new transactions or also to in-flight transactions. The rule version used to make an important decision may need to be saved for later explanation or auditing. If a rule takes effect from a specific date, the system must define the time zone and how start and end timestamps are handled.

## 10. Comprehensive Example: Order Eligibility DSL

Suppose a store uses a DSL to describe basic policies when confirming an order:

```text
rule "order-must-have-items" {
    when order.items.count == 0
    then reject order with "Order must have at least one item"
}

rule "positive-quantity" {
    when exists item in order.items where item.quantity <= 0
    then reject order with "Item quantity must be greater than 0"
}

rule "gold-discount" {
    when customer.tier == Gold
         and order.createdAt is within promotion.activePeriod
    then apply 10 percent discount to eligible items
}

rule "free-shipping" {
    when order.totalAfterDiscount >= 2000000 VND
    then set order.shippingFee to 0 VND
}
```

This example shows multiple rule types coexisting: product constraints, quantity checks, applying discount policies, and deriving shipping fees. Names `order`, `customer`, `promotion`, and `item` belong to the domain model. The DSL must clearly define at which step `totalAfterDiscount` is calculated, whether `activePeriod` is inclusive at both endpoints, and how rejection rules take precedence over discount calculation rules.

An evaluation pipeline can execute in stages:

1. Validate order data and basic constraints.
2. If data is valid, identify currently active promotional programs.
3. Compute discounts for eligible items.
4. Compute total after discount.
5. Evaluate shipping fee rules.
6. Return the decision along with reasons and a trace of applied rules.

The order above is an execution policy that must be specified. If the DSL allows rules to run in arbitrary order, it must have a dependency or staging mechanism to ensure `totalAfterDiscount` has been calculated before evaluating shipping fees.

The example also shows that business rules should not unilaterally perform every application operation. The DSL can decide whether an order is valid and determine fee amounts. The e-commerce application is then responsible for persisting the order, calling the payment gateway, and sending notifications according to integration contracts.

## 11. Principles for Designing Rules in a DSL

A DSL that supports business rules well should strive for the following principles:

- **Use domain vocabulary:** names of objects, attributes, and actions should closely match how business practitioners refer to them.
- **One rule, one clear purpose:** name rules after the decision or policy they represent.
- **Express conditions explicitly:** avoid implicit assumptions about units, timing, scope, and missing data.
- **Predictable outcomes:** specify ordering, priority, combination, and fallback behavior when no rule matches.
- **Explainable errors:** pinpoint the relevant rule and condition rather than reporting only a generic runtime failure.
- **Independently testable:** allow supplying input data and verifying expected outputs without running the entire system.
- **Controlled change:** store version, policy source, effective time, and approval metadata when needed.
- **Bounded side effects:** separate decisions from technical actions with external effects, while controlling permissions and data accessible to the runtime engine.

Business rules are how a domain's policies and knowledge are brought into structured programs. When a DSL clearly expresses conditions, outcomes, exceptions, and application timing, domain experts can read and confirm policies while the system checks and executes them consistently. Good boundaries keep rules focused on business decisions, while applications and infrastructure handle integration and operational details.
