# Selecting a Small Domain for a Practice DSL Project

A successful Domain-Specific Language (DSL) project usually starts from a sufficiently concrete problem. If the chosen domain is too broad, the team will have to model too many concepts, rules, and exceptions before they can produce a working program. If the chosen domain is too narrow or lacks recurring rules, a DSL may offer no advantage over configuration or a few ordinary functions.

**Selecting a small domain** means identifying a business scope with clear boundaries, specific users, and terminology and rules stable enough to be expressed in a specialized language. A small scope helps the team learn how to turn domain concepts into syntax, data types, semantics, and a runtime without having to solve the entire business system from the start.

A domain suitable for a practice project usually has identifiable inputs and outputs, several expressible rules, realistic examples, and a way to verify results. For instance, instead of building a DSL for all of e-commerce, one can start with a DSL that determines free-shipping eligibility for an order. Instead of modeling an entire bank, one can choose a DSL that checks eligibility for a sample credit limit approval.

Selecting a small domain does not mean picking an arbitrary problem. It requires understanding the problem, users, data, boundaries, and success criteria before starting language design.

## 1. What is a business domain?

### 1.1. The concept of a domain

A domain is the area of knowledge and activity that a system or group of users cares about. A domain has:
- Its own concepts and terminology.
- Objects and relationships.
- Rules and constraints.
- Processes or events.
- Participant roles.
- Input data and results.

For example, an appointment scheduling domain has concepts such as Appointment, Resource, TimeSlot, Availability, and CancellationPolicy. A pricing domain has Product, Price, Discount, CustomerTier, and EffectiveDate.

### 1.2. Bounded context

A bounded context is a boundary within which a domain model and its terminology have consistent meaning. A term may carry a different meaning in another context.

For example, Status in the order domain might be PENDING, PAID, or CANCELLED; Status in the shipping domain might be CREATED, IN_TRANSIT, or DELIVERED. All statuses should not be merged into a single shared enum if their semantics differ.

### 1.3. Small domain in a practice project

A small domain is a portion of a bounded context that can be described and verified within the project timeframe. It does not need to be an entire industry. For example:
- Evaluating free-shipping eligibility.
- Checking whether an application file has all required documents.
- Classifying support tickets.
- Determining role-based access permissions.
- Choosing the next step in a workflow.
- Checking promotion eligibility conditions.

### 1.4. Business problem and domain

A business problem is what users want to solve. A domain is the scope of related concepts and rules. A good DSL emerges from a recurring problem within a domain, not from the desire to invent a new syntax.

### 1.5. Domain expert

A domain expert is someone who understands the real-world rules and exceptions. This person may be a business specialist, operations staff member, analyst, or experienced user. The team building the DSL needs to consult with them to avoid guessing semantics.

## 2. Why start with a small domain?

### 2.1. Reduce the scope to model

A small domain limits the number of entities, types, rules, and workflows. The team can focus on model quality and semantics instead of continually expanding scope.

### 2.2. Easy to verify

A domain with clear inputs and outputs makes it easy to create examples and tests. For example, an order has a total amount, delivery region, and customer tier; the result is the shipping fee and the reason applied.

### 2.3. Easy to discuss with users

Users can confirm a concrete rule more easily than a broad statement like "automate all sales operations."

### 2.4. Limit over-engineering

If starting with a large domain, the team easily adds abstractions for unknown use cases. A small scope helps create only the syntax and types needed for the current problem.

### 2.5. Can expand later

A small domain can become the kernel for a larger project. Once there is evidence of need, the team can expand into adjacent domains or create plugins.

### 2.6. Complete an end-to-end cycle

A practice project should go through the full cycle:
1. Describe the problem.
2. Choose terminology.
3. Design the DSL.
4. Parse and validate.
5. Evaluate or generate.
6. Test.
7. Try with realistic examples.

A small domain helps complete this cycle within a manageable scope.

## 3. Criteria for selecting a suitable domain

### 3.1. Has a concrete problem

Be able to describe what difficulty users are facing. For example: operations staff must read many conditions to determine whether an order qualifies for free shipping.

### 3.2. Has recurring rules

A DSL fits when many decisions share a similar structure and change according to data or policy. If there is only one simple operation, a function or configuration may suffice.

### 3.3. Has stable terminology

Users can agree on the names and meanings of concepts. If each person uses a different term, the domain vocabulary must be clarified first.

### 3.4. Has clear inputs and outputs

Input data and results can be listed:
- Input: customer tier, order total, region.
- Output: shipping decision, fee, reason.

### 3.5. Has boundaries

It is possible to state clearly what is inside and outside the project. For example, the DSL only decides the shipping fee; it does not process payments, create shipping labels, or manage inventory.

### 3.6. Has realistic examples

A domain expert can provide cases that are:
- Normal.
- Boundary.
- Exceptional.
- Conflicting.
- Missing data.
- Changing rules.

### 3.7. Has a way to verify

Expected results can be determined for a set of examples or compared against decisions confirmed by a subject-matter expert.

### 3.8. Safe sample data can be obtained

The team can use synthetic data or anonymized data. The project should not depend on personal data or production systems without proper authorization.

### 3.9. Has an appropriate scale

The number of concepts, rules, and data types must match the team's time, skills, and tooling. There is no need to pick a domain with hundreds of states just to prove what the DSL can do.

### 3.10. Provides value over the current approach

The DSL should make describing, reviewing, checking, or changing rules easier. If a simple configuration table is already enough, a DSL may not be the right choice.

## 4. Distinguishing suitable and unsuitable domains

| Indicator | Suitable domain | Unsuitable domain yet |
|---|---|---|
| Rules | Many recurring rules | Only a single simple condition |
| Terminology | Commonly understood by users | Defined differently by each person |
| Input/output | Identifiable | Depends on many unclear systems |
| Scope | Can be bounded | Spans the entire organization |
| Verification | Has examples and expected results | Has no oracle or data |
| Change | Has policies users need to manage | Logic changes constantly and is poorly understood |
| DSL value | Easier to read and review than code/config | New syntax makes the work harder |

### 4.1. Domain too broad

For example, "enterprise management" includes sales, accounting, human resources, inventory, purchasing, and reporting. These are multiple different bounded contexts, unsuitable as a first domain.

### 4.2. Domain too vague

"AI makes smart decisions" does not describe inputs, outputs, rules, or correctness criteria. It must be narrowed down to a specific decision.

### 4.3. Domain without stable rules

If decisions rely entirely on subjective judgment and conditions cannot be described, a rule DSL may not fit. A workflow, form, or other decision-support tool may be needed.

### 4.4. Domain overly dependent on external systems

A problem requiring dozens of services, real-time data, and production access may be too large for a first project. Dependencies can be mocked, or an independent portion can be chosen.

## 5. Starting from users and tasks

### 5.1. Identify personas

Document who will write, read, review, or operate the DSL:
- Domain analyst.
- Business operator.
- Developer.
- Administrator.
- Auditor.

Each persona has different technical familiarity and needs.

### 5.2. Identify tasks

Describe the task in the form:
- What input do users receive?
- What decision must they make?
- Which rules or data do they rely on?
- What output do they produce?
- Who uses the output next?

### 5.3. Observe the current process

Learn how users are currently doing the work:
- Spreadsheet.
- Form.
- Rule engine.
- Code.
- Checklist.
- Instruction manual.
- Manual communication.

Note where work is repetitive, error-prone, or hard to review.

### 5.4. Collect examples and exceptions

Ask the domain expert for several anonymized real-world cases:
- Easy cases.
- Near-threshold cases.
- Missing-data cases.
- Cases where two rules apply together.
- Approved exception cases.

### 5.5. Identify the verifier

A project needs to know who has the authority to confirm that a rule is business-correct. Developers should not decide semantics on their own simply because the implementation is easier.

## 6. Building a domain vocabulary

### 6.1. Core terminology

List commonly used nouns, verbs, states, and conditions. For example, in the free-shipping domain:
- Order.
- Customer.
- Region.
- ShippingMethod.
- OrderTotal.
- Eligibility.
- ShippingFee.

### 6.2. Define terms

Each term needs a brief definition, an example, and a unit if applicable. "Total" could mean pre-tax total, post-tax total, or post-discount total; this must be specified clearly.

### 6.3. Synonyms

If users use multiple words for the same concept, choose a canonical term and record aliases. Avoid letting the same word carry two meanings.

### 6.4. Homonymous terms across domains

If OrderStatus and PaymentStatus differ, use distinct names or namespaces. Do not merge them just because both are statuses.

### 6.5. Glossary

A small glossary might include:

| Term | Definition | Example |
|---|---|---|
| OrderTotal | Total order value according to the selected policy | 1.200.000 VND |
| CustomerTier | Customer tier | GOLD |
| Region | Delivery region | INNER_CITY |
| Eligible | Qualifies according to the rule set | true |
| ShippingFee | Final shipping fee | 0 VND |

### 6.6. Verify vocabulary with users

Give the glossary to the domain expert to read and ask them to revise it. If terminology cannot be agreed upon, syntax should not be locked down yet.

## 7. Identifying objects, attributes, and relationships

### 7.1. Entity

An entity is an object with identity in the domain, such as Customer, Order, or Shipment.

### 7.2. Value object

A value object is defined by its value, such as Money, Percentage, DateRange, or Address. Domain types help avoid confusion between scalars of the same representation.

### 7.3. Attribute

List the fields necessary for the decision. Do not pull in the entire database schema if the DSL only needs a few fields.

### 7.4. Relationship

Identify relationships:
- One Order belongs to one Customer.
- One Order has many OrderItems.
- One Region has many ShippingZones.
- One Customer has one Tier at decision time.

### 7.5. Cardinality and nullability

Clearly document one-to-one, one-to-many, optional, and required relationships. Fields that can be null need explicit semantics.

### 7.6. Data ownership

Identify which data source is the source of truth. The DSL can accept a snapshot input instead of directly accessing multiple systems in the first project.

## 8. Identifying rules and decisions

### 8.1. Rule inventory

List rules in natural language before writing the DSL:
- Orders meeting the threshold receive free shipping.
- VIP customers receive a fee reduction.
- Certain regions incur a surcharge.
- Bulky items do not qualify for free shipping.

### 8.2. Condition and action

Each rule needs:
- Trigger condition.
- Result or action.
- Priority level if any.
- Business rationale.
- Enabled/disabled status.
- Owner.

### 8.3. Decision table

A decision table helps uncover missing combinations:

| VIP | Total meets threshold | Bulky item | Result |
|---|---|---|---|
| No | No | No | Standard fee |
| No | Yes | No | Free shipping |
| Yes | No | No | Reduced fee |
| Yes | Yes | No | Free shipping |
| Any | Any | Yes | Bulky surcharge |

The table is only an example; the policy owner must confirm priority among conditions.

### 8.4. Conflict and precedence

If two rules match together, decide whether to:
- Combine results.
- Pick the highest-priority rule.
- Run all actions.
- Report a conflict.
- Use a published resolver.

Do not let behavior depend arbitrarily on file ordering.

### 8.5. Boundary cases

For a threshold of 1,000,000 VND, test 999,999, 1,000,000, and 1,000,001. For effective dates, test before, exactly at, and after the transition time.

### 8.6. Default behavior

Determine the outcome when no rule matches. Do not default to approve or allow if the policy requires failing closed.

### 8.7. Side effects

For a first domain, prefer describing pure decisions if possible. Sending emails, charging payments, or updating systems can be modeled as command outputs to limit scope.

## 9. Defining the input and output contract

### 9.1. Input

List required fields and types:
~~~text
OrderInput {
    total: Money
    region: RegionCode
    bulky: Boolean
    customerTier: CustomerTier
}
~~~

### 9.2. Output

Results should be concrete:
~~~text
ShippingDecision {
    eligible: Boolean
    fee: Money
    reasonCodes: List<ReasonCode>
}
~~~

### 9.3. Context

Evaluation time, tenant, policy version, or locale may be needed. Only put values in context that actually affect semantics.

### 9.4. Error

Identify errors caused by:
- Missing or mistyped input.
- Missing reference data.
- No matching rule.
- Multiple conflicting rules.
- Dependency failure.
- Incompatible policy version.

### 9.5. Explainability

If users need to know why a result occurred, output should contain reason codes or a decision trace, not just a Boolean.

## 10. Setting scope boundaries

### 10.1. In-scope

Write a list of features to implement. For example:
- Accept OrderInput.
- Evaluate shipping rules.
- Return ShippingDecision.
- Explain applied rules.
- Support a sample dataset.

### 10.2. Out-of-scope

State clearly what will not be built:
- Creating real shipping orders.
- Payment processing.
- Inventory management.
- Calculating fees directly from carriers.
- Customer account management.
- Production integration.

### 10.3. Non-goals

Non-goals help prevent accidental expansion. A project choosing the shipping domain does not need to become an e-commerce platform.

### 10.4. Interface with external systems

If data from another system is needed, define the contract and use fixtures or fake adapters in the initial phase.

### 10.5. Scope change

New requirements must be evaluated by value, cost, and timeline impact. Do not add every exception case ad hoc mid-project.

## 11. Evaluating scale and feasibility

### 11.1. Number of concepts

Count the necessary entities, value objects, enums, and relationships. If there are too many concepts, narrow the use case.

### 11.2. Number of rules

Estimate the number of rules and conditions. A small set with heavy interaction can be harder than many independent rules.

### 11.3. Semantic complexity

Assess:
- Is there stateful behavior?
- Are there side effects?
- Is there time or concurrency?
- Are there transactions?
- Are there multiple data sources?
- Is authorization required?

### 11.4. Data availability

Determine whether fixtures and expected outputs can be created. Without data or a domain expert, project risk rises.

### 11.5. Skills and toolchain

Assess whether the team can implement the parser, runtime, and test harness within the timeframe. There is no need to choose a domain requiring technology the team cannot yet operate.

### 11.6. Feasibility spike

Try one simple rule from DSL source to output. If a small vertical slice cannot be completed, adjust scope before expanding.

## 12. Candidate domain scoring matrix

### 12.1. Criteria

Each domain can be scored from 1 to 5 on:
- Concrete problem.
- Rule repeatability.
- Vocabulary stability.
- Clear input/output.
- Data availability.
- Verifiability.
- Boundable scope.
- DSL value over code/config.
- Risk level and dependencies.
- User interest level.

### 12.2. Illustrative matrix

| Criterion | Free shipping | Ticket classification | Full ERP |
|---|---:|---:|---:|
| Concrete problem | 5 | 4 | 2 |
| Recurring rules | 5 | 4 | 4 |
| Stable vocabulary | 4 | 4 | 2 |
| Clear input/output | 5 | 4 | 2 |
| Sample data | 5 | 4 | 2 |
| Bounded scope | 5 | 4 | 1 |
| Verifiability | 5 | 3 | 2 |
| Illustrative total | 34 | 27 | 15 |

Scores only help structure comparisons. Record the rationale for each score and do not treat the total score as an automatic decision.

### 12.3. Weights

If criteria vary in importance, weights can be used. For example, in a learning project, verifiability and scope may matter more than production integration.

### 12.4. Disqualifying risks

A domain may be disqualified despite a high total score if it lacks a domain expert, lacks lawful data, or cannot have expected results determined.

## 13. Small domains well suited for practice

### 13.1. Free-shipping policy

Input:
- Order total.
- Customer tier.
- Region.
- Item type.

Output:
- Free-shipping eligibility.
- Final fee.
- Reason code.

Advantages: clear rules, thresholds, enums, and conflicts.

### 13.2. Promotion eligibility conditions

Input:
- Customer tier.
- Product category.
- Order total.
- Time.
- Coupon.

Output:
- Eligible.
- Discount amount.
- Reason.

Limit the number of promotion types and stacking rules.

### 13.3. Application document check

Input:
- Application type.
- Submitted documents.
- Expiration date.
- Customer group.

Output:
- Complete/incomplete.
- Missing documents.
- Reason code.

Suitable for practicing validation and decision tables.

### 13.4. Support ticket classification

Input:
- Category.
- Severity.
- Customer tier.
- Normalized keywords or metadata.

Output:
- Queue.
- Priority.
- SLA class.

Can start with explicit rules without needing machine learning yet.

### 13.5. Expense approval workflow

Input:
- Amount.
- Department.
- Request type.
- Approver role.

Output:
- Approval path.
- Required approvals.
- Terminal status.

Suitable for state transitions, though the number of states must be bounded.

### 13.6. Resource access policy

Input:
- Principal role.
- Resource type.
- Action.
- Context.

Output:
- Allow/deny.
- Reason.

This domain is valuable, though attention must be paid to security semantics and default deny.

## 14. Domains usually too large for a first project

### 14.1. Comprehensive ERP

An ERP spans many bounded contexts and interconnected workflows. One can select a slice such as purchase approval rules.

### 14.2. Banking core

Transactions, ledgers, compliance, fraud, and settlement carry high requirements. One can choose an illustrative policy with simulated data rather than implementing real business operations.

### 14.3. Healthcare record platform

Sensitive data and complex clinical semantics. One can choose completeness-checking rules for a simulated form if domain review is available.

### 14.4. General automation language

A language that does everything easily becomes a general-purpose language. Choose a specific automation type such as ticket routing or workflow approval.

### 14.5. AI policy for all cases

"AI decides everything" lacks clear inputs/outputs and an oracle. Pick a small, evaluable decision instead.

## 15. Writing a project brief for the selected domain

### 15.1. Problem statement

Describe:
- Who faces the problem?
- What task is difficult?
- Why is the current approach inadequate?
- What is the desired outcome?

### 15.2. Domain boundary

Specify context, actors, entities, rules, and dependencies.

### 15.3. Glossary

Include terms and definitions confirmed by the domain expert.

### 15.4. Rule catalog

List rule ID, condition, result, priority, and source of truth.

### 15.5. Input/output schema

Define fields, types, required flags, nullability, units, and errors.

### 15.6. Example set

Prepare:
- Happy path.
- Boundary.
- Invalid input.
- No-match.
- Conflict.
- Exception.

### 15.7. Scope and non-goals

State in-scope, out-of-scope, and simulated dependencies.

### 15.8. Success criteria

For example:
- Domain experts can read the rules.
- Compiler catches invalid fields.
- Runtime returns deterministic decisions.
- Every decision includes reason codes.
- Test suite covers rules and boundaries.
- New rules can be added without modifying the runtime core.

## 16. Complete example: selecting the free-shipping domain

### 16.1. Problem

Operations staff must check many conditions to determine whether an order qualifies for free shipping. Rules are stored in spreadsheets, and it is often hard to tell which rule determined the outcome.

### 16.2. Users

- Operations analyst writes policies.
- Developer integrates the runtime.
- Support staff reads reason codes.
- Domain owner confirms conditions.

### 16.3. Vocabulary

- Order.
- CustomerTier.
- Region.
- BulkyItem.
- ShippingFee.
- FreeShippingEligibility.

### 16.4. Input

~~~text
OrderInput {
    orderTotal: Money
    customerTier: CustomerTier
    region: RegionCode
    containsBulkyItem: Boolean
}
~~~

### 16.5. Output

~~~text
ShippingDecision {
    eligible: Boolean
    fee: Money
    reasons: List<ReasonCode>
}
~~~

### 16.6. Sample rules

~~~text
rule FreeShippingByTotal {
    when order.orderTotal >= 1000000 VND
      and not order.containsBulkyItem
    then shippingFee = Money.zero(VND)
}

rule PremiumShippingBenefit {
    when order.customerTier == PREMIUM
      and not order.containsBulkyItem
    then shippingFee = Money.zero(VND)
}

rule BulkySurcharge {
    when order.containsBulkyItem
    then shippingFee = 50000 VND
}
~~~

This example also requires a policy resolver if multiple rules match together. The business owner must confirm precedence and how fees combine.

### 16.7. Out-of-scope

The project does not:
- Call shipping carriers.
- Generate shipping labels.
- Process fee payments.
- Manage inventory.
- Update production orders.

### 16.8. Success criteria

An analyst can write policies; the compiler checks types and field names; the runtime evaluates inputs; results include the fee and reasons; tests verify thresholds and conflicts.

## 17. Validating the domain before freezing scope

### 17.1. Domain walkthrough

Invite the domain expert to walk through examples and ask them to explain each decision. Record where they disagree.

### 17.2. Counterexample

Ask: "Is there any case where the data looks like this, yet the result must differ?" This question helps uncover missing attributes or unclear boundaries.

### 17.3. Rule conflict workshop

Make two or more conditions true simultaneously. Determine the resolver and business rationale.

### 17.4. Missing data workshop

Discuss missing fields, nulls, defaults, and stale data. Do not assume missing equals false or zero on your own.

### 17.5. Boundary workshop

Specify thresholds, effective dates, timezones, units, and precision.

### 17.6. Feasibility prototype

Write one rule end-to-end. If many workarounds or external dependencies are needed, re-evaluate the domain.

### 17.7. Scope freeze

Once the brief is confirmed, record the version and approver. New requests go through a change process.

## 18. Common mistakes

### 18.1. Picking a domain because it sounds interesting

An appealing idea without users, rules, or data will be hard to finish. Start from a real problem.

### 18.2. Choosing an entire industry

An industry is not a bounded context. Narrow down to a specific decision or workflow.

### 18.3. Ignoring the domain expert

Developers may understand data structures without knowing business exceptions. Someone must confirm semantics.

### 18.4. Writing syntax before understanding the domain

Starting from a grammar tempts the team to force the business into a preconceived syntax. Understand vocabulary and rules first.

### 18.5. Not defining the output

Without knowing what the DSL must return, it is hard to define the type system, runtime, and tests.

### 18.6. Not defining defaults and no-match

A rule set with no matches needs an intentional result. Do not accidentally allow operations.

### 18.7. Introducing side effects too early

Sending emails or updating production complicates the project. Start with decision outputs and simulated commands.

### 18.8. Using real data unnecessarily

Sensitive data increases risk and cost. Use synthetic or anonymized fixtures.

### 18.9. Having no success criteria

Without success criteria, the team easily keeps adding features without knowing whether the project is complete.

### 18.10. Scope creep

Each new request looks small, yet together they can turn the project into a massive platform. Record and evaluate changes before accepting them.

## 19. Process for selecting a small domain

A practical process may include:
1. **Gather problems:** interview users and observe repetitive tasks.
2. **Propose candidate domains:** list a few concrete scopes.
3. **Define the bounded context:** choose a unified vocabulary and goal.
4. **Identify users:** who writes, reads, reviews, and operates the DSL.
5. **Build a glossary:** define entities, value objects, states, and terms.
6. **Build a rule catalog:** conditions, results, priorities, and exceptions.
7. **Define input/output:** schema, types, nullability, units, and errors.
8. **Draw scope boundaries:** in-scope, out-of-scope, and external dependencies.
9. **Collect examples:** normal, boundary, invalid, conflict, and no-match.
10. **Score feasibility:** data, verification, timeline, skills, and risks.
11. **Build a vertical slice:** one DSL source running to a result.
12. **Write the project brief:** problem, scope, rules, schema, and success criteria.
13. **Confirm with the domain owner:** lock down semantics and scope.
14. **Manage changes:** any scope expansion goes through review.

## 20. Self-assessment questions

1. How do a domain and a bounded context differ?
2. Why should a DSL project start with a small domain?
3. What signs indicate a domain is suitable for a DSL?
4. When is ordinary configuration or a regular function good enough compared to a DSL?
5. What role does a domain expert play in selecting a domain?
6. Why is a glossary needed before designing syntax?
7. How do entities, value objects, and relationships help define the data model?
8. How does a decision table help uncover rule conflicts?
9. How do in-scope and out-of-scope help control scope creep?
10. How do you evaluate the verifiability of a domain?
11. What sections should a project brief contain?
12. Why should you try a small vertical slice before expanding?
13. Which domains are usually too broad for a first project?
14. How do you define measurable success criteria?

## Conclusion

Selecting a small domain is the foundational step of a practice DSL project. The domain needs a concrete problem, identifiable users, consistent vocabulary, recurring rules, clear inputs/outputs, and a way to verify results. Bounded context boundaries help the team avoid merging concepts with different semantics, while the project brief defines what is in and out of scope.

An effective process starts by observing tasks and talking with domain experts, then creating a glossary, rule catalog, schema, decision table, and example set. The team evaluates feasibility through data, complexity, dependencies, and a small vertical slice before locking scope. When the right domain is chosen, the DSL can solve a real problem, demonstrate the value of a specialized language, and build a foundation that can expand when need is proven.
