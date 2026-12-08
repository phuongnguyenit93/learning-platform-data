# Linking the Model to Requirements

When building a Domain-Specific Language (DSL), the domain model describes the concepts, relationships, rules, and behaviors that exist in the business domain. Requirements describe what stakeholders need the system or DSL to support. These two artifacts must be explicitly linked to ensure the model reflects real needs and every important requirement has a way to be implemented, verified, and tracked.

**Linking the model to requirements** is the practice of establishing and maintaining traceable relationships among requirements, business evidence, domain model elements, DSL constructs, implementation components, and test cases. This linkage shows why a model element exists, which requirement it satisfies, and which parts of the model or DSL must be reviewed when a requirement changes.

If requirements and the model are managed separately, teams easily build a technically elegant model that solves the wrong problem; conversely, a requirement can be overlooked when translating into concepts, rules, or DSL syntax. Bidirectional traceability helps teams maintain alignment from domain discovery through DSL design, implementation, testing, and maintenance.

## 1. What Roles Do Requirements and the Domain Model Play?

### Requirements Describe Needs and Desired Outcomes

A **requirement** states a capability, rule, quality, or constraint that the solution must satisfy. Requirement sources can include business goals, policies, regulations, usage scenarios, user feedback, integration contracts, or operational environment limits.

In a DSL project, requirements can address many dimensions:

- Users need to describe a business workflow in a readable language.
- An order can be confirmed only when payment is valid.
- A shipment must not exceed the quantity of stock available for dispatch.
- The DSL must detect errors referencing undeclared concepts.
- Only an authorized role may approve a rule.
- The system must record change history and the acting user.
- DSL programs must integrate with the existing inventory management system.

Requirements should describe what needs to be achieved and acceptance conditions, rather than prematurely dictating internal solutions like specific class names, database tables, or functions.

### The Domain Model Describes Structure and Rules of the Domain

A **domain model** provides a structured representation of concepts meaningful in the business and relationships among them. Depending on the approach, the model may include:

- **Concepts and glossary terms:** order, line item, customer, payment, shipment.
- **Entities:** objects with identity and lifecycle, such as an order or delivery note.
- **Value objects:** values defined by content, such as a date range, address, or monetary amount with currency.
- **Relationships:** an order consists of multiple order lines; a delivery batch belongs to an order.
- **Attributes and data types:** order code, quantity, status, creation timestamp.
- **Invariants and rules:** quantity must be positive; a cancelled order cannot continue to dispatch.
- **Behaviors and events:** confirm order, reserve stock, payment succeeded, deliver order.
- **States and state transitions:** newly created, awaiting payment, confirmed, in delivery, completed, or cancelled.
- **Roles and permissions:** order creator, warehouse staff, approver, administrator.

The domain model creates shared semantics so domain experts, DSL designers, and implementers share a consistent understanding. It is not necessarily the database schema or application class diagram. One domain concept may be implemented across several tables, services, or components; similarly, a storage table does not automatically become a domain concept.

### Relationship Between the Two

Requirements and the domain model complement each other. Requirements explain why a capability or rule is needed; the domain model clarifies which concepts and relationships are required to express that rule. Modeling can also uncover unstated requirements—for instance, when discovering an object has a lifecycle or a state needing governance.

Do not assume a one-to-one mapping where each requirement corresponds to exactly one class or each class serves only one requirement. One requirement can span multiple model elements; one model element can support multiple requirements. This relationship is usually many-to-many and must be recorded explicitly.

## 2. Types of Requirements to Link

Before linking, categorize requirements to pick suitable model elements and verification methods.

| Requirement Type | Content | Example in Order Processing Domain |
|---|---|---|
| Functional requirement | Capability or action the system must support. | Users can create orders and add order lines. |
| Business rule | Condition, policy, or limit determining business outcome. | Orders can be confirmed only after payment is accepted. |
| Data requirement | Information to store, exchange, validate, or protect. | Each order line must reference a valid item and have positive quantity. |
| State and lifecycle requirement | Valid states and transition conditions. | A delivered order cannot transition back to awaiting payment. |
| Authorization requirement | Which role can view, create, modify, or approve objects. | Only authorized staff can approve cancelling an order after dispatch. |
| Non-functional requirement | Quality or attribute of the solution. | Validate a DSL file within agreed response time limits. |
| Integration requirement | How data and behavior are exchanged with external systems. | Upon successful payment, the system receives a confirmation event from the payment gateway. |
| Constraint | Legal, organizational, technical, or platform limit. | Currency codes must follow the organization's approved code catalog. |

A single requirement can span multiple categories. For example, a rule requiring approval history logs is both a functional requirement and tied to auditing, security, and data retention. Record all relevant aspects rather than forcing every requirement into a single label.

## 3. What Is Requirements Traceability?

**Requirements traceability** is the ability to follow relationships between a requirement and its origins, design elements, implementation artifacts, and verification evidence. In a DSL project, traceability must pass through the domain model because that is where business needs are turned into the semantics the DSL must express.

Traceability typically operates in two directions:

- **Forward traceability:** moving from a requirement to model elements, DSL constructs, implementation components, and tests. The purpose is knowing where the requirement is addressed.
- **Backward traceability:** moving from a model element, DSL construct, or built feature back to the requirement or business justification. The purpose is knowing why the element exists and avoiding building ungrounded components.

For example, requirement `REQ-ORDER-04` states an order can be confirmed only after payment succeeds. Forward traceability shows the requirement connects to `Order`, `Payment`, the `CONFIRMED` state, the `PaymentAccepted` event, transition rules, and corresponding tests. Backward traceability from the transition rule must point to the requirement or policy that originated it.

Conceptual diagram:

~~~mermaid
flowchart LR
    S[Sponsors, users, policies] --> R[Identified requirement]
    U[Usage scenarios] --> R
    R --> M[Domain model]
    M --> D[DSL constructs and semantics]
    D --> I[Implementation components]
    R --> T[Test cases]
    M --> T
    D --> T
    T --> E[Verification evidence]
~~~

The diagram shows common relationships, not a rigid one-way waterfall. During discovery, modeling can surface new requirements; testing can expose unclear requirements; user feedback can prompt the team to refine the model.

## 4. Writing Traceable Requirements

To link effectively, requirements must be written clearly and tracked with stable identifiers. A vague statement such as "the system processes orders properly" is insufficient to identify model elements or tests demonstrating compliance.

### Breaking Large Requirements into Verifiable Statements

Each requirement should focus on one primary meaning with observable conditions and outcomes. Example:

**Overly vague statement:** "Orders must be processed safely."

**More specific statements:**

- `REQ-ORD-01`: The system moves an order to `CONFIRMED` only when a valid payment confirmation exists for that order.
- `REQ-ORD-02`: Each order line in an order must reference an item currently active for sale.
- `REQ-ORD-03`: The quantity of each order line must be a positive integer.
- `REQ-ORD-04`: Every order status change must record timestamp, actor, and previous/next statuses.

These requirements can be linked to concrete model elements and checked with examples. Splitting does not mean erasing context: preserve links to overarching goals, policies, or higher-level requirements.

### Fields to Record for Each Requirement

| Field | Meaning |
|---|---|
| ID | Unique identifier, stable across edits. |
| Title | Short heading summarizing content. |
| Statement | What the system or DSL must satisfy. |
| Source | Person, team, policy, contract, or scenario originating the requirement. |
| Rationale | Goal or risk the requirement addresses. |
| Type | Functional, rule, data, non-functional, integration, or constraint. |
| Priority | Agreed necessity level or execution order. |
| Acceptance criteria | Observable conditions verifying the requirement. |
| Owner | Person or role responsible for confirming meaning. |
| Status | Proposed, clarifying, approved, in progress, verified, or superseded. |
| Version and history | Timestamp, reason, and summary of changes. |

Not every project needs a complex requirements management tool. For small scopes, a spreadsheet or structured document can suffice, provided identifiers are not arbitrarily changed and links are maintained.

### Writing Acceptance Criteria

**Acceptance criteria** describe conditions verifying that a requirement is satisfied. A Given–When–Then structure works well:

~~~text
Given: Order ORD-100 is in PENDING_PAYMENT status
       and has no valid payment confirmation.
When:  The order confirmation workflow is invoked.
Then:  The order does not transition to CONFIRMED
       and the system returns a missing-payment reason.
~~~

These criteria help pinpoint required model elements: order status, payment info, transition guard, and rejection outcome. They also provide examples for testing DSL semantics.

## 5. Linking Requirements to Domain Model Elements

Not every requirement links to the same kind of model element. Choose the model element that accurately expresses the requirement's business meaning.

| Requirement Content | Potentially Related Model Element | Questions to Confirm |
|---|---|---|
| An object with its own identity | Entity | Does the object have a lifecycle and need tracking over time? |
| A composite value | Value object | Is the value defined wholly by content and should it be immutable? |
| Objects are related | Association or composition | Does the relationship have multiplicity, ownership direction, or separate lifecycle? |
| A condition that must always hold | Invariant or constraint | Must the condition hold at all times or only during a specific action? |
| A business action | Domain behavior or operation | Which object does the action affect and what conditions allow it? |
| A change that occurred | Domain event | When is the event emitted and who needs to react? |
| Object lifecycle | States and state transitions | Which states are valid and which events trigger transitions? |
| Actors have restricted permissions | Roles and authorization policies | Do permissions depend on role, object, state, or context? |
| System quality | Architectural or operational constraint | In which component and under what conditions is the quality measured? |
| Exchanging with external systems | Integration contract or port | Who owns data, protocol, errors, and responsibilities? |

A performance requirement—such as validating a DSL file within a specified time—is usually not represented as an attribute on a domain entity. It can link to the parser, semantic analyzer, input scale, and performance benchmarks. Links must reflect where the requirement is actually fulfilled and verified.

### Choosing the Right Abstraction Level

The domain model should preserve the domain's language and rules. Translating a requirement straight into technical artifacts like table `ORDER_TBL` or class `OrderRepositoryImpl` risks conflating the domain model with storage design or application architecture.

For example, the requirement "an order has one or more order lines" should first be modeled as a relationship between `Order` and `OrderLine` along with a line-count rule. Only afterward does the implementation team decide how to store that relationship. The DSL should represent concepts and rules at a level domain users understand.

### Specifying Trace Relationship Types

Writing simply that a requirement "relates to" a class is rarely enough. Use relationships with clear meanings, such as:

- **realizes:** a model element provides structure or behavior fulfilling the requirement.
- **constrains:** a requirement places a limit on a model element or behavior.
- **refines:** a lower-level element or requirement elaborates a higher-level statement.
- **depends on:** satisfying one requirement relies on another element or capability.
- **validates:** a test case or piece of evidence checks the requirement.
- **derived from:** a requirement or element is derived from another source or requirement.
- **conflicts with:** two statements cannot both be satisfied under the same conditions.

Relationship names can vary by team, but their meanings must be defined in project conventions. Do not assign `realizes` merely because an element happens to mention the same term as the requirement.

## 6. Running Example: Order Processing Domain Model

Suppose a team builds a DSL to describe order processing policies and workflows. The DSL needs to let business analysts declare rules for confirmation, stock reservation, shipping, and cancellation. From discussions, the team collects initial requirements.

### Requirements List

| ID | Requirement Statement | Typical Acceptance Criteria |
|---|---|---|
| REQ-01 | Each order has a unique identifier and contains at least one order line. | Cannot create an order without lines or with a duplicate ID. |
| REQ-02 | Each order line references a valid product and has a positive integer quantity. | A line missing a product or having quantity 0 is rejected. |
| REQ-03 | An order is confirmed only when a valid payment has been accepted. | A confirmation request without payment leaves order status unchanged. |
| REQ-04 | The system reserves stock only when available inventory meets requested quantity. | Cannot reserve a quantity exceeding available stock. |
| REQ-05 | A delivered order cannot be cancelled through the standard cancellation flow. | Cancelling a delivered order is rejected or routed to an approved exception workflow. |
| REQ-06 | Every order status change must record actor and timestamp history. | Each state transition produces an audit trail entry. |

These are illustrative statements. In a real project, the team must confirm definitions of "valid payment," "available inventory," "delivered," and "approved exception" with the business owner.

### Conceptual Domain Model

Concepts can be identified as follows:

| Concept | Meaning | Key Relationships or Rules |
|---|---|---|
| `Order` | Order with identity and lifecycle. | Has one or more `OrderLine`; has status; has status transition history. |
| `OrderLine` | Line item in an order. | References one `Product`; has positive integer `quantity`. |
| `Product` | Item that can be ordered. | Has code and commercial status. |
| `Payment` | Payment transaction related to an order. | Has outcome and reference to the corresponding order. |
| `InventoryItem` | Inventory record of an item at a location. | Has available quantity and reserved quantity. |
| `Reservation` | Stock quantity held for an order. | Cannot exceed available quantity at reservation time. |
| `Shipment` | Delivery details for an order or partial order. | Has delivery status and delivery-completion event. |
| `OrderStatusHistory` | Audit trail of status changes. | Records previous/next status, timestamp, and actor. |

This model can be represented as a conceptual relationship diagram:

~~~mermaid
classDiagram
    class Order {
      +OrderId id
      +OrderStatus status
      +confirm()
      +cancel()
    }
    class OrderLine {
      +Quantity quantity
    }
    class Product {
      +ProductId id
      +ProductStatus status
    }
    class Payment {
      +PaymentStatus status
      +Money amount
    }
    class InventoryItem {
      +Quantity available
      +reserve(quantity)
    }
    class Reservation {
      +Quantity quantity
    }
    class Shipment {
      +ShipmentStatus status
    }
    class OrderStatusHistory {
      +OrderStatus fromStatus
      +OrderStatus toStatus
      +Instant changedAt
      +ActorId changedBy
    }
    Order "1" --> "1..*" OrderLine
    OrderLine "*" --> "1" Product
    Order "1" --> "0..*" Payment
    Order "1" --> "0..*" Reservation
    Reservation "*" --> "1" InventoryItem
    Order "1" --> "0..*" Shipment
    Order "1" --> "0..*" OrderStatusHistory
~~~

The diagram shows one possible way to model the domain. Multiplicities, whether an order has multiple payments or shipments, and how reservations are managed must be confirmed against real business rules.

### Requirement-to-Model Traceability Table

| Requirement | Related Model Elements | Relationship | How Verified |
|---|---|---|---|
| REQ-01 | `Order`, `OrderLine`, `OrderId` | `realizes`, `constrains` | Test creating orders without lines, duplicate IDs, and valid orders. |
| REQ-02 | `OrderLine`, `Product`, `Quantity` | `constrains` | Test product references and quantity values. |
| REQ-03 | `Order`, `Payment`, `OrderStatus`, `confirm()` | `constrains`, `realizes` | Test state transitions with accepted and unaccepted payments. |
| REQ-04 | `InventoryItem`, `Reservation`, `reserve()` | `constrains`, `realizes` | Test reserving within and exceeding available stock. |
| REQ-05 | `OrderStatus`, `cancel()` | `constrains` | Test cancelling orders in active and delivered states. |
| REQ-06 | `OrderStatusHistory`, transition events | `realizes`, `validates` | Test that every transition produces a trail entry with actor and timestamp. |

This table is a design-clarification tool. It does not replace detailed specifications of requirements or the model. Each link should navigate to the concrete requirement definition, model element, and test evidence.

### Expressing Part of the Rules in the DSL

Once the domain model and requirements are confirmed, the team can design a DSL construct for users to express rules. Hypothetical example:

~~~text
order_policy StandardOrder {
    require order.lines.count >= 1
    require each order.lines has line.quantity > 0
    require each order.lines references active Product

    transition Order.PENDING_PAYMENT -> Order.CONFIRMED
        when payment.status == ACCEPTED

    reserve inventory for order
        only when inventory.available >= order.requestedQuantity

    prohibit cancel Order
        when order.status == DELIVERED

    audit every Order.status change
        with actor, previousStatus, newStatus, timestamp
}
~~~

The snippet above illustrates how requirements flow through the domain model to become DSL constructs. It is not a standard syntax. The design team must define the semantics of `require`, `transition`, `reserve`, `prohibit`, and `audit`, including static checks, runtime handling, and error messages.

## 7. Linking Non-Functional Requirements to the Model

Non-functional requirements are often overlooked when teams only build traceability tables between functional requirements and domain entities. Yet these requirements also need accountable components and verification methods.

| Non-Functional Requirement | Potentially Related Component or Attribute | Verification Evidence |
|---|---|---|
| Performance | Parser, semantic analyzer, model size, and data structures. | Benchmark processing time on representative inputs against agreed limits. |
| Security | Roles, access policies, data sources, and execution environment. | Permission tests, unauthorized-access tests, and configuration reviews. |
| Auditability | Domain events, change history, actor IDs, and timestamps. | Verify ability to trace back any specific decision or change. |
| Maintainability | Model modularity, shared rules, DSL versioning, and documentation. | Trial changing a rule and evaluate blast radius. |
| Integrability | Data types, communication contracts, adapters, and concept mappings. | Contract tests against external systems. |
| Reliability | Execution states, transactions, error handling, and recovery mechanisms. | Test dependency failures, retries, consistency, and recovery. |
| Usability | DSL terminology, syntax structure, error diagnostics, and editor tooling. | Observe users completing tasks and collect feedback. |

A requirement such as "the DSL is easy to use" must be refined with target users, representative tasks, and observable criteria. One can measure task completion time, error rates, or comprehension of diagnostics. Then link the requirement to syntax design, documentation, editor tooling, and diagnostics.

## 8. Organizing a Traceability Matrix

A **traceability matrix** is a straightforward way to manage relationships between requirements and other artifacts. For a DSL project, the matrix can include multiple columns:

| Requirement ID | Source / Scenario | Model Element | DSL Component | Test | Status |
|---|---|---|---|---|---|
| REQ-01 | UC-ORDER-01 | `Order`, `OrderLine` | `order`, `line` declarations | TEST-ORDER-01 | Linked |
| REQ-02 | UC-ORDER-01 | `Product`, `Quantity` | `references`, `require` | TEST-ORDER-02 | Linked |
| REQ-03 | UC-ORDER-02 | `Payment`, `OrderStatus` | `transition ... when` | TEST-ORDER-03 | Linked |
| REQ-04 | UC-INVENTORY-01 | `InventoryItem`, `Reservation` | `reserve inventory` | TEST-INVENTORY-01 | Linked |
| REQ-05 | POLICY-CANCEL-01 | `OrderStatus`, `cancel()` | `prohibit cancel` | TEST-ORDER-05 | Needs exception confirmation |

The matrix can live in a spreadsheet, requirements management tool, modeling repository, or linked documentation repo. What matters is that every ID stays stable and links can be updated when content changes.

### Many-to-Many Matrices

One requirement can involve many model elements, and one model element can satisfy many requirements. Therefore, the matrix should allow multiple links per row or store links in a separate relationship table.

For example, `OrderStatus` may participate in REQ-03, REQ-05, and REQ-06. That does not mean the three requirements overlap; they use the same status concept for different purposes. Conversely, REQ-03 requires `Order`, `Payment`, `OrderStatus`, and confirmation behavior to be fully represented.

When a project grows, store relationships as independent records:

| Source ID | Relationship | Target ID | Rationale |
|---|---|---|---|
| REQ-03 | constrains | MODEL-ORDER-STATUS | Rule restricts conditions for moving to CONFIRMED. |
| REQ-03 | constrains | MODEL-PAYMENT | Condition relies on payment status. |
| MODEL-ORDER-STATUS | realized-by | DSL-TRANSITION | DSL provides syntax declaring state transitions. |
| REQ-03 | validated-by | TEST-ORDER-03 | Verifies both permitted and rejected confirmation cases. |

Storing links separately enables querying, filtering, reporting, and recording rationale for each individual link.

## 9. Process for Linking the Model to Requirements

An implementation workflow can be divided into the following steps.

### Step 1: Collect Sources and Define Requirement Scope

Gather business goals, policies, usage scenarios, regulations, integration contracts, and user feedback. Determine which parts lie inside the domain being modeled. Record the source and who can confirm each statement.

### Step 2: Clarify and Decompose Requirements

Split broad statements into requirements with clear meanings, categorize them, and define acceptance criteria. Record assumptions and open questions. If two stakeholders state conflicting requirements, log the conflict and the authority responsible for resolving it.

### Step 3: Build the Domain Model from Business Evidence

Identify glossary terms, entities, value objects, relationships, rules, behaviors, events, and states. Each key concept needs a definition and examples. Avoid creating an element merely because it appears as a noun in a requirement; understand its role and semantics first.

### Step 4: Link Requirements to Model Elements

For each requirement, ask which elements implement, constrain, or refine it. Record the relationship type and rationale. For each model element, ask which requirement or business evidence justifies its existence.

### Step 5: Check Completeness and Consistency

Look for requirements lacking supporting model elements, elements lacking an origin, ambiguous relationships, and requirements with multiple interpretations. Check whether model elements can simultaneously satisfy linked requirements or introduce conflicts.

### Step 6: Link to DSL Design and Tests

Identify the corresponding syntax constructs, semantic rules, runtime components, and diagnostics. Convert acceptance criteria into tests. Every important requirement needs evidence showing it is checked at the proper layer: syntax checking, semantic checking, runtime enforcement, or integration testing.

### Step 7: Validate with Stakeholders

Hold reviews so domain experts confirm concepts and rules, users confirm expressiveness, technical teams confirm feasibility, and governance/audit teams confirm constraints. Record decisions, approvers, and the model version.

### Step 8: Maintain Links When Changes Occur

Whenever requirements, the model, or the DSL change, update affected links and assess impact. Do not treat the traceability matrix as a one-off document to create and forget.

## 10. Checking Coverage and Detecting Gaps

A traceability matrix helps uncover important gaps. Inspect it from both directions.

### From Requirements to the Model

For each requirement, verify:

- Does the requirement have an origin and a confirming owner?
- Do model elements support or constrain the requirement?
- If the requirement must be expressed in the DSL, have the corresponding constructs and semantics been defined?
- Are acceptance criteria and test cases present?
- Is there evidence that tests ran and passed?

A requirement with no model link may still be unanalyzed, out of scope, or unclear in how it will be realized. Record its status and decision explicitly rather than assuming it is complete.

### From the Model Back to Requirements

For each model element, verify:

- Did the element originate from a confirmed term, rule, or need?
- Does someone own its definition or rules?
- Does it duplicate the meaning of another element?
- If no requirement uses it anymore, can it be removed or merged?
- Which requirements, DSL constructs, and existing data would be affected if this element changes?

An element with no backward link may be over-engineering, or it may represent a technical constraint or implicit requirement not yet documented. Investigate before deleting.

### Using Coverage Metrics Carefully

Teams can compute supporting metrics:

- Percentage of in-scope requirements with at least one valid model link.
- Percentage of critical requirements with acceptance criteria and tests.
- Count of model elements without recorded origin or rationale.
- Count of requirements with open conflicts, assumptions, or pending decisions.
- Count of links impacted by a recent change.

For example, if 18 of 20 approved requirements link to the model, requirement-level link coverage is 90%. This figure reflects only the presence of links. It does not prove the model is right, the requirements were understood properly, or tests are thorough. Evaluate link quality and verification evidence as well.

Do not target 100% linkage mechanically. Some requirements may be confirmed out of scope, superseded, or blocked pending another decision. Mark those cases with clear statuses and reasons.

## 11. Verifying Links with Examples and Tests

Documented links carry value only when verified against realistic scenarios. The following techniques help:

**Walk through the model with domain experts.** Present a requirement and its corresponding model elements, and ask the expert to explain why the link holds. Use examples and counterexamples to sharpen definitions.

**Step through usage scenarios.** For each step in a scenario, identify participating concepts, actions, conditions, and states. If a step cannot be expressed using the current model, investigate what the model lacks or whether the step is out of scope.

**Test constraints.** Turn invariants and conditions into valid/invalid test cases. Example: quantity 0 must be rejected; a delivered order cannot be cancelled through the normal flow.

**Test state transitions.** Test every allowed and disallowed transition, including preconditions, triggering events, and outcomes.

**Test end-to-end DSL examples.** Write a small DSL program demonstrating a requirement, parse it, run semantic checks, and execute or simulate outcomes. Compare results against acceptance criteria.

**Test integration contracts.** When requirements involve external systems, verify data types, field semantics, error conditions, and handling when external systems are unavailable.

Example semantic test for REQ-03:

~~~text
Scenario: Do not confirm order when payment is not accepted
Given order.status = PENDING_PAYMENT
  And payment.status = PENDING
When evaluate transition PENDING_PAYMENT -> CONFIRMED
Then transition is rejected
  And order.status remains PENDING_PAYMENT
  And diagnostic identifies missing accepted payment
~~~

This test checks both the domain rule and how the DSL interprets the transition declaration. Checking only that syntax parses without verifying semantics still allows business requirements to be violated.

## 12. Linking to DSL Architecture

The domain model usually forms the basis for designing various layers of a DSL. Traceability helps identify where each requirement is handled.

| DSL Layer or Component | Role | Example Requirement Links |
|---|---|---|
| Domain vocabulary and model | Defines concepts, types, relationships, and business semantics. | `Order`, `Payment`, `Quantity`, `OrderStatus`. |
| Concrete syntax | Defines how users write DSL constructs. | `order_policy`, `require`, `transition` declarations. |
| Abstract syntax | Represents program structure after parsing. | AST nodes for policy declarations and condition expressions. |
| Semantic analysis | Checks references, types, permissions, and static rules. | Rejects nonexistent product references or invalid transitions. |
| Execution engine or code generator | Runs rules or generates configuration/code for the target platform. | Validates payment, reserves stock, and logs status history. |
| Diagnostics and developer tooling | Helps users understand errors and fix DSL programs. | Reports the declaration line violating quantity constraints. |
| Testing and observability | Provides behavioral evidence and execution state. | Verification example suite and requirement-tagged execution logs. |

Not every requirement belongs in a single layer. For example, a positive-integer quantity rule can be checked at compile time if values are statically known, while still requiring runtime checks if values come from external data. When a rule is checked in multiple places, ensure those checks share identical semantics.

## 13. Change Management and Impact Analysis

Requirements and domain models evolve as teams deepen their understanding of the business, policies, or integrated systems. Traceability reveals blast radius before edits are made.

For example, a new policy permits cancelling an order after delivery in approved exception cases. This change can impact:

- Requirement `REQ-05` and its acceptance criteria.
- `Order` state-transition rules.
- A `CancellationApproval` concept or approver role.
- Syntax and semantics of cancellation declarations in the DSL.
- Runtime permission and condition checks.
- Cancellation tests, status-history tests, and integration tests.
- User guides and existing DSL programs.

A change-handling workflow can include:

1. Record the change request, source, rationale, and requester.
2. Identify linked requirements, model elements, DSL constructs, tests, and implementation artifacts.
3. Assess impact, compatibility risks, and existing data.
4. Identify who holds approval authority and which parties must be consulted.
5. Update requirements and the model together under the same approved decision.
6. Update DSL constructs, tests, and related documentation.
7. Run affected tests and record evidence.
8. Update traceability statuses and version history.

Do not edit the model first and retroactively justify requirements later. If the team discovers the model cannot handle a scenario, return to clarify requirements and document the adjustment decision.

### Version Management

Requirement IDs should remain stable even when titles or contents are edited. If a requirement is split into child requirements, preserve `derived from` or `decomposes into` links. If a requirement is replaced, mark it `superseded` and link to its replacement rather than deleting the old trail.

Model elements also need stable identifiers or paths inside the model repository. When renaming or merging elements, update links and keep history so a DSL release can always be traced back to the model version it used.

## 14. Distinguishing Requirements, Design Decisions, and Model Elements

These three kinds of information are frequently conflated:

- **Requirement:** what the solution must satisfy—for example, "an order can be confirmed only when payment is valid."
- **Design decision:** the chosen way to satisfy it—for example, "use the `PaymentAccepted` event to trigger the state transition."
- **Model element:** the defined structure and semantics—for example, the `Payment` entity, `ACCEPTED` status, and `Order` transition.

One requirement can be satisfied by multiple design alternatives. The domain model is the chosen semantic representation, whereas design decisions explain why that option was chosen. Recording all three separately lets the team change a technical design without losing sight of the original need.

For example, the requirement "record status change history" could be realized via a dedicated history entity, an event log, or an infrastructure audit mechanism. The requirement does not mandate a specific storage layout. The team selects a suitable model and documents the decision so others understand the trade-offs.

## 15. Common Mistakes

**Linking solely by matching names.** Two items both containing the word "order" do not necessarily share a fulfillment relationship. Explain explicitly how the element supports, constrains, or validates the requirement.

**Tracing in only one direction.** Tracing only from requirements to the model may hide redundant elements. Tracing only from the model back to requirements may overlook unimplemented requirements. Check both directions.

**Modeling after storage structures.** Starting from existing tables or APIs easily locks the model into legacy technical designs instead of the business language the DSL needs to express.

**Overly vague requirements.** Statements like "fast," "secure," and "flexible" cannot drive element selection or testing. Clarify conditions, subjects, and acceptance criteria.

**Failing to distinguish rules from actions.** "User clicks confirm" is an interaction action; "confirm only when payment is accepted" is a rule. Mixing them makes rules harder to reuse and verify.

**Assigning one requirement to a single class.** Many rules involve multiple concepts and behaviors. Forcing a one-to-one mapping loses semantics or creates artificial models.

**Omitting rationale on links.** During reviews, others cannot tell why an element is claimed to satisfy a requirement. Record rationale or reference a supporting example.

**Treating existence of a link as completion.** A row in a matrix does not prove the model element is right or behavior was tested. Require verification evidence.

**Neglecting non-functional requirements.** Security, performance, observability, maintainability, and integration requirements also need implementation owners and measurement methods.

**Failing to update on change.** Stale matrices create a false sense of security. Every approved change must update affected links and assess impact.

## 16. Usable Traceability Record Template

A simple template can be maintained in a spreadsheet or project management tool:

| Requirement ID | Short Summary | Source | Model Element | Relationship Type | DSL / Component | Test | Owner | Status |
|---|---|---|---|---|---|---|---|---|
| REQ-XXX | Verifiable statement | UC / policy / stakeholder | MODEL-ID | realizes / constrains / refines | DSL-ID | TEST-ID | Role | Status |

Example of a detailed record:

~~~yaml
requirement:
  id: REQ-ORD-03
  title: Confirm order only after accepted payment
  statement: An order can enter CONFIRMED only when a valid payment is ACCEPTED.
  source: UC-ORDER-02
  owner: Order Domain Owner
  acceptance:
    - pending payment keeps order in PENDING_PAYMENT
    - accepted payment permits transition to CONFIRMED
  status: approved

trace:
  - target: MODEL-ORDER-STATUS
    relation: constrains
    rationale: Defines the allowed transition to CONFIRMED.
  - target: MODEL-PAYMENT
    relation: depends_on
    rationale: Transition requires an accepted payment for the same order.
  - target: DSL-ORDER-TRANSITION
    relation: realizes
    rationale: DSL syntax declares the transition condition.
  - target: TEST-ORDER-03
    relation: validated_by
    rationale: Tests accepted and pending payment cases.
~~~

This format is illustrative. JSON, YAML, tables, or links inside a modeling tool can be used per project convention. Agree on relationship names, ID schemes, and storage locations before rolling out broadly.

## 17. Stakeholder Roles in Validating Links

Linking the model to requirements is not solely the DSL designer's job. Different roles must participate at appropriate points:

| Role | Responsibility in Traceability |
|---|---|
| Domain expert | Confirms terminology, concepts, rules, and exception cases. |
| DSL user | Confirms language constructs express their work accurately and are usable. |
| Business analyst | Manages requirement sources, acceptance criteria, priorities, and open issues. |
| Domain modeler | Defines model elements, relationships, and invariants; maintains links to requirements. |
| DSL designer / implementer | Maps the model into syntax, semantics, checks, and execution. |
| QA / testing team | Translates requirements into examples, tests, and verification evidence. |
| Security, ops, and integration teams | Confirms non-functional constraints, permissions, and system contracts. |
| Product owner or authority | Approves scope, priority, business decisions, and major changes. |

For every critical requirement, know who holds authority to confirm business meaning and who is accountable for confirming implementation. Those two responsibilities may belong to different roles.

## 18. Expected Outputs After Linking

Upon completing a linking pass, the team should have:

1. **Identified requirements catalog:** including sources, statements, categories, priorities, owners, and acceptance criteria.
2. **Defined domain model:** including confirmed terms, concepts, relationships, rules, behaviors, and states.
3. **Traceability matrix or graph:** showing links among requirements, model elements, DSL constructs, and tests.
4. **Gap list:** unsupported requirements, ungrounded model elements, unclear links, and open issues.
5. **Verification evidence:** review notes, business examples, test results, or sign-offs from authorities.
6. **Change history:** tracking requirement versions, model versions, and impacted links.

These outputs help the team control scope and semantic quality of the DSL. They also make it easy to explain why a DSL construct was introduced, where a requirement is fulfilled, and what must be re-tested when changes occur.

## 19. Consolidated Practical Workflow

When starting a new domain area, follow this sequence:

1. Collect relevant goals, usage scenarios, policies, and constraints.
2. Assign stable IDs, categorize, and rewrite requirements into verifiable statements.
3. Establish terminology and build the domain model from business examples.
4. For each requirement, identify supporting or constrained model elements and record relationship types.
5. For each model element, trace back to requirements, origins, or business rationale.
6. Link model elements to DSL syntax constructs, semantics, and implementation components.
7. Convert acceptance criteria into tests and store verification evidence.
8. Review gaps, conflicts, unused elements, and unapproved decisions.
9. Confirm with domain experts, users, and technical teams.
10. Update traceability whenever requirements, the model, or the DSL change.

The quality of linkage shows in the ability to answer clearly: **where did this requirement originate, which model element represents it, which DSL construct lets users express it, and what evidence proves the requirement has been met?** At the same time, for every model element, the team can explain which need it serves and which requirements its changes affect. When both directions of traceability are maintained, the domain model becomes a trustworthy bridge between business needs and the DSL being designed.
