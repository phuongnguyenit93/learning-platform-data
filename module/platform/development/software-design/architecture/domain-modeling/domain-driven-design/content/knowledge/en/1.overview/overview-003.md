# Roles of Domain Experts and the Development Team in Building a Model

In Domain-Driven Design (DDD), a domain model is neither a blueprint created by an architect and handed off to programmers, nor a replica of a database schema. It is a selective expression of the business: key concepts, relationships among them, rules governing behavior, and decisions the software must support.

A good model emerges from continuous collaboration between **domain experts** and the **development team**. Domain experts bring knowledge of goals, workflows, policies, and real-world exceptions. The development team helps turn that knowledge into a clear, consistent model that can be verified and implemented in software. Both sides ask questions, test assumptions, and adjust the model as understanding of the domain evolves.

This collaboration is the foundation of DDD. It helps the team find the right problem to solve, build a Ubiquitous Language, establish model boundaries at the strategic level, and then express business rules using tactical-level constructs such as entity, value object, aggregate, repository, and domain event.

## 1. The Domain Model Is the Outcome of Dialogue

A **domain** is the problem space in which an organization operates, such as retail, logistics, insurance, or hospital management. Within one domain, there are many activities, rules, roles, and viewpoints. Software usually only needs to model a part of the domain to serve a specific objective.

A **domain model** is an abstraction of the important aspects of that part of the domain. The model may describe:

- Business concepts, such as Order, Contract, Delivery Schedule, or Accounts Receivable.
- States and lifecycles of those concepts.
- Rules, conditions, and invariants that the business must satisfy.
- Relationships and how business units coordinate with each other.
- Meaningful events, such as Order Confirmed or Contract Expired.

The model does not attempt to capture every detail of the real world. It selects what is necessary to explain and solve the problem under consideration. Consequently, two teams working toward two different goals may need two different models for the same real-world entity.

For example, the word “order” may be used in the sales department to refer to a customer's purchase commitment. The warehouse department cares about picking and packing requests; accounting cares about vouchers and payment obligations. If the entire system forces every department to share a single `Order` class with one meaning, the model can become ambiguous and accumulate unrelated rules.

DDD addresses this by collaborating with domain experts to define the scope and language of each model. At the strategic level, the team identifies subdomains, bounded contexts, and relationships among contexts in a context map. At the tactical level, the team expresses the concepts and rules of each context with entities, value objects, aggregates, repositories, and domain events when those constructs genuinely fit.

## 2. Role of Domain Experts

Domain experts are people with deep knowledge of the work the software must support. They may be frontline operations staff, process managers, business specialists, policy owners, or people authorized to explain decisions in that field. Job titles matter less than the ability to provide reliable knowledge and explain the reasoning behind how the business operates.

### 2.1. Explaining Goals and Context

Experts help the team understand what the organization is trying to achieve, who participates in workflows, what counts as a successful outcome, and what problems are causing cost or risk. The same surface-level request may stem from very different underlying goals.

For example, the requirement “allow order cancellation” is insufficient to build a model. Experts need to explain when customers may cancel, who is authorized to cancel, and what happens if the warehouse has already packed the items, if the parcel has been handed to the carrier, or if payment has already settled. These answers clarify the business policies that the software must enforce.

### 2.2. Providing Terminology and Precise Meanings

In practice, the same word can carry multiple meanings, and the same concept can be called by several names. Experts help the team distinguish differences that carry business significance.

For example, “customer,” “buyer,” “recipient,” and “payer” are sometimes the same person, though not always. If the team merges them into a single concept merely because the current UI uses a single name field, the model may fail to represent cases like purchasing on someone's behalf or gift delivery.

Experts should explain:

- What a term means within a specific workflow.
- Which terms are synonyms and which terms must be distinguished.
- When a concept begins to exist, changes state, and ends.
- Which words are merely informal phrasing versus words tied to a specific rule or responsibility.

Agreed-upon terms become part of the **Ubiquitous Language**. This language must be used consistently across conversations, documentation, examples, class names, methods, events, and tests within the corresponding bounded context.

### 2.3. Clarifying Rules and Exceptions

Workflows describe what usually happens; business rules define what is allowed, required, or prohibited. Experts help the team move from general descriptions to concrete conditions.

Instead of merely stating “an order can be edited,” clarify:

- Who is allowed to edit an order?
- Which information can be edited?
- Is editing restricted by the current state?
- When are prices and promotions recalculated?
- If an item goes out of stock during editing, how is it handled?
- Are there exception cases approved by a manager?

Exception cases often reveal the essence of the model. They show which rules are core, which policies can change, and which operational actions appear only in specific situations.

### 2.4. Giving Real Examples and Counterexamples

A statement like “ship only when paid” may sound clear yet hide many cases: cash on delivery, partial payment, payment via credit limit, or free orders. Experts should provide concrete scenarios covering both normal cases and cases that deviate from the standard workflow.

Counterexamples are especially helpful. When the team proposes a model or rule, an expert might ask: “What if the customer returns part of the items?” or “What if a bank transfer arrives after the order was already canceled?”. The answers help the team catch flawed assumptions before they become source code.

### 2.5. Validating That the Model Accurately Reflects the Business

Experts review the terminology, examples, states, and rules proposed by the team. They confirm whether the model accurately expresses how the organization makes decisions and point out omissions or errors.

Validation does not mean experts must review every line of code. They need to participate at points involving significant business decisions, especially when the team changes how a concept, policy, or responsibility boundary is understood.

Domain experts do not need to design classes, database tables, or technical architecture themselves. Their greatest value lies in practical knowledge, explanatory clarity, and authority to confirm business meaning.

## 3. Role of the Development Team

The development team consists of everyone jointly responsible for getting the software into operation. Depending on the organization, the team may include programmers, architects, business analysts, testers, product owners, UX designers, and related roles. In DDD, everyone involved in modeling decisions needs to understand the business language and goals well enough to collaborate.

### 3.1. Asking Questions to Discover the Model

The development team does not merely record requirements. They must actively ask questions to clarify meaning, conditions, lifecycles, permissions, and exceptions. A good technical question can help an expert realize that two seemingly similar steps actually follow different rules.

For example: “When is the system considered to have confirmed an order: when the customer clicks place order, when payment is authorized, or when sales approves it?”. This question uncovers a critical decision about state transition timing and departmental responsibility.

If the answer is unclear or experts disagree, the team should record the unresolved point and find the right person with decision-making authority. A technical assumption should never be silently turned into a business policy.

### 3.2. Translating Knowledge into a Clear Model

The development team organizes discovered knowledge into concepts, behaviors, states, rules, and relationships. They use the agreed business language to name components in both design and code.

At the strategic level, the team collaborates with experts to:

- Identify subdomains and understand which parts create core advantage, which support, and which can use off-the-shelf solutions.
- Define bounded contexts where a model and language have consistent meaning.
- Clarify relationships between contexts, how they exchange information, and which dependencies must be managed in a context map.

At the tactical level, the team selects structures matching the discovered rules:

- **Entity** represents an object that must be tracked by identity throughout its lifecycle.
- **Value object** represents a value defined by its attributes, usually immutable, such as Money or Date Range.
- **Aggregate** groups objects around a consistency boundary and protects business invariants; external callers normally interact with an aggregate through its aggregate root.
- **Repository** provides a way to retrieve and save aggregates in the domain language, hiding storage details.
- **Domain event** represents a business occurrence that has happened and matters to other parts of the model or system.

These constructs are not a mandatory checklist for every module. The team uses them only when they help express and protect domain rules.

### 3.3. Detecting Contradictions and Model Limits

When turning verbal explanations into executable rules, the development team often uncovers inconsistencies: two conflicting policies, a state with no outgoing transition, a term used with two meanings, or a workflow relying on data with no authoritative source.

The team must bring those points back into discussion with experts. Technical skill helps the team see the consequences of each interpretation, yet business decisions must still be confirmed by people with the appropriate knowledge and authority.

The team must also point out the limits of the model. Not every workflow needs automation, not every distinction requires a separate entity, and not every event needs broadcasting across the entire system. The model must be accurate enough for the chosen goal while remaining understandable, testable, and changeable.

### 3.4. Turning the Model into Code and Tests

In DDD, the model should drive software design. Important rules belong where they can be enforced rather than scattered across controllers, SQL statements, or UI views.

The development team translates agreed business examples into tests. These tests help verify that the software correctly follows the model's language and rules. When policies change, the team updates the model, code, and tests accordingly.

Source code is also where model quality is tested. If a business concept cannot be named clearly, if an aggregate holds too many responsibilities, or if multiple contexts must understand each other's internals, the team should revisit the chosen model and boundaries.

### 3.5. Keeping the Model and System Aligned

Once the software is in production, the team continues collecting operational feedback, tracking exception cases, and assessing the impact of policy changes. The model must evolve alongside the business. If documentation says one thing, code does another, and users understand a third, the Ubiquitous Language has fractured.

## 4. Shared Responsibilities of Both Sides

Domain experts and the development team have different areas of expertise, yet they share responsibility for model quality. The table below outlines how both sides contribute across core activities.

| Activity | Domain expert contribution | Development team contribution | Co-created outcome |
| --- | --- | --- | --- |
| Problem framing | Goals, pain points, impact, and priorities | Software scope, technical capabilities, and exploratory questions | Clear modeling goal |
| Workflow discovery | Roles, tasks, policies, exceptions | Capturing flows, states, decisions, and related data | Discussable business picture |
| Terminology alignment | Meaning and practical usage | Spotting ambiguity, proposing consistent names in design and code | Ubiquitous Language |
| Boundary definition | Differences in responsibility, workflow, and decision-making | Analyzing subdomains, bounded contexts, and inter-context dependencies | Model boundaries and context map |
| Rule modeling | Confirming policies, conditions, and exceptions | Expressing behavior, invariants, and suitable structures | Verifiable domain model |
| Solution verification | Assessing correctness and usability | Testing, evaluating maintainability and integration | Software aligned with business |
| Model evolution | Communicating changes and explaining rationale | Assessing impact, updating model, code, and tests | Model continues to reflect reality |

Do not treat this table as a sequential handoff process. Both sides need to collaborate continuously, especially when a technical decision exposes a new business question.

## 5. How to Collaborate to Build a Model

A collaboration cycle can start from a concrete problem and repeat as the team learns more about the domain.

### Step 1: Choose Scope and Desired Outcome

Together with experts, the team selects a business capability, workflow, or problem to improve. The scope should be small enough to explore deeply yet important enough to deliver value. The team needs to know who uses the outcome, what decisions need support, and what criteria show the solution is helpful.

This is also the moment to avoid modeling the entire organization at once. A large product can contain many subdomains and bounded contexts with differing needs.

### Step 2: Explore Through Stories and Real Scenarios

Instead of only asking “what is the standard process?”, ask experts to walk through a recent real case from start to finish. The team asks follow-up questions about who performs each step, what information is used, what conditions alter the path, and what happens on errors.

Several helpful techniques:

- **Domain Storytelling:** narrating a workflow via actors, actions, and domain objects so the whole group sees how work unfolds.
- **EventStorming:** collaboratively exploring domain events, decisions, commands, and policies to surface business flow and discussion points.
- **Example Mapping:** breaking a rule into concrete examples and unanswered questions, helping establish clear acceptance criteria.
- **Interviews and job shadowing:** checking discrepancies between documented procedures and how staff actually handle situations.

These techniques support conversation; they do not replace expert knowledge and decision-making.

### Step 3: Align on Language and Rules

The team records key terms, definitions, examples, and confusing words. Each term should be understood within an explicit context. If two departments use the same word with different meanings, record the difference rather than forcing a single shared definition.

For each rule, the team should clarify conditions, actions, outcomes, and exception cases. Unanswered questions should be tracked as open items to verify, with an owner and a review date.

### Step 4: Identify Subdomains and Bounded Contexts

Experts help identify work areas and operational differences. The development team analyzes complexity, responsibilities, and integration needs together to propose model boundaries.

A subdomain is a way of partitioning the business domain into parts with distinct purposes and capabilities. A bounded context is a boundary within which a model and language have consistent meaning. The two concepts are related but not identical: a subdomain may be implemented by one or more bounded contexts depending on scope and system organization.

When contexts need to communicate, a context map describes their relationships and coordination patterns. The team must clarify which data is shared, which context owns which rules, and how changes on one side affect the other.

### Step 5: Express Rules with Tactical Modeling

Within each bounded context, the team identifies concepts with identity, values, consistency boundaries, and significant business events. For example, if an order has state transition rules and a cancellation policy, the team can consider placing behaviors that guard those rules in the `Order` aggregate.

Experts check whether the modeled behavior matches policy. The development team checks whether that structure protects invariants, is testable, and avoids creating unnecessary dependencies.

### Step 6: Validate with Examples and Counterexamples

For every key rule, walk through at least one valid case, one invalid case, and one edge case together. Turn the agreed scenarios into tests so the model can be verified repeatedly.

If an example cannot be explained using the current language, or two people interpret the same rule differently, return to clarifying terminology and policy before expanding implementation.

### Step 7: Bring the Language into Code and Keep Learning

Class names, methods, events, APIs, and tests should reflect the language agreed upon in the context. Glossary documentation should be updated as the model evolves. The team keeps engaging with experts throughout development and operations instead of treating initial discovery workshops as the sole source of truth.

## 6. Example: Modeling Order Cancellation

Suppose an online retail system needs to support customer order cancellation. Initially, the requirement is a single sentence: “Customers can cancel orders.” If the team immediately builds a Cancel button and a `cancel()` method, many critical rules may be missed.

During discussion, the domain expert explains the scenarios:

1. A newly created but unpaid order can be canceled immediately.
2. A paid order where the warehouse has not begun preparing items requires checking refund eligibility.
3. A packed order may require warehouse staff confirmation before cancellation.
4. An order handed over to the carrier can no longer be handled like an unshipped order; a return request may need to be created.
5. Customers can only self-cancel within a time window; afterward, staff handle it under a different policy.

The development team follows up: “Which status marks that the warehouse has started preparing?”, “Who is authorized to approve cancellation?”, “Is refunding part of the cancellation operation or a separate workflow?”, and “If a cancel request arrives simultaneously with a shipping confirmation, which rule takes precedence?”. These questions help the expert articulate policies and departmental responsibilities.

From the conversation, the team may arrive at several modeling decisions:

- Inside the sales bounded context, `Order` has its own identity and lifecycle; the `cancel` behavior succeeds only when sales policy conditions are met.
- Values like `Money` or shipping address can be represented as value objects if the model needs to enforce their rules and consistency.
- The `Order` aggregate can protect invariants concerning order status and order lines. Operations requiring coordination with warehouse or payment can be orchestrated through an appropriate process rather than cramming every responsibility into one aggregate.
- When an order is canceled successfully, the system can emit the `OrderCancelled` domain event. The payment or warehouse context consumes that information according to an agreed integration contract.
- Inside the warehouse context, the object supporting picking and shipping may have its own name, states, and rules. It does not have to be the exact same `Order` entity as in the sales context.

This is only an illustrative model. Final decisions must rest on the organization's actual policies, operational workflows, and confirmed responsibility boundaries. The value of the example lies in how both sides explore questions together, test edge cases, and align on the model.

## 7. Practices That Easily Cause Models to Fail

| Practice | Consequence | Improvement |
| --- | --- | --- |
| Experts only participate during requirements gathering | The team has to guess when facing exceptions or policy changes | Maintain collaboration with experts during design, implementation, and validation |
| Development team only takes notes without questioning | Ambiguous assumptions slip into design and code | Ask about conditions, rationale, states, permissions, and counterexamples |
| Experts dictate technical structures | The model becomes constrained by current implementation details | Let experts explain needs and rules; work together to find suitable technical structures |
| Team forces technical models onto the business | Terms and behaviors in code no longer reflect how the organization works | Start from domain language and rules, then choose implementation structures |
| Using one shared model for all departments | One term carries multiple meanings, mixing unrelated rules | Define bounded contexts and document how contexts exchange information |
| Modeling only the happy path | Failure, cancellation, refund, and exception cases go unprotected | Use counterexamples and edge cases to test the model |
| Docs, tests, and code use different terms | The model fractures, becoming hard to discuss and maintain | Use Ubiquitous Language consistently within each context |
| Treating the model as a one-time finished document | Software gradually drifts away from real business operations | Treat the model as a living tool updated as the organization learns or changes |

A notable warning sign is when the team frequently has to explain the same term in multiple ways. That may signal an unclear bounded context, an overloaded word, or an unresolved business decision.

## 8. Principles for Sustaining Collaboration

For the model to remain valuable, the team should uphold several principles in daily work:

- **Have accountable business explainers.** The team knows whom to talk to when questions arise and who has authority to confirm a policy.
- **Discuss via concrete scenarios.** Real examples expose differences in understanding faster than abstract statements.
- **Record decisions and open questions.** Document definitions, examples, decision rationale, and who needs to verify open items to avoid repeating debates.
- **Keep terminology consistent within each bounded context.** If a word means something else in another context, explicitly mark the boundary and translation between the two models.
- **Verify the model through behavior.** Key rules need corresponding examples and tests; diagrams are only valuable when they explain how the system must behave.
- **Update the model when the business changes.** When policies, roles, or workflows shift, the team assesses impact on language, context boundaries, code, and integration contracts.
- **Respect each other's expertise.** Experts own business meaning; the development team owns how the model is represented and operated in software. Intersecting decisions should be discussed together.

DDD does not require domain experts to become programmers, nor does it require programmers to know every industry detail on their own. DDD requires both sides to build deep enough shared understanding to make sound decisions. Experts keep the model grounded in reality; the development team turns the model into structured, adaptable software. When dialogue is sustained and Ubiquitous Language enters design, code, and tests, the model becomes an effective coordination bridge between business and engineering.

## 9. Self-Check Questions

1. Why should a domain model not be viewed merely as a class diagram or database table structure?
2. What kinds of information do domain experts need to provide so the development team understands a rule accurately?
3. Why should the development team ask about exceptions and counterexamples instead of only recording the standard workflow?
4. How does Ubiquitous Language improve communication and source code? Why must this language be understood within the scope of a bounded context?
5. Distinguish the roles of subdomain and bounded context when defining model scope.
6. Explain how entity, value object, aggregate, repository, and domain event can help express rules agreed upon by both sides.
7. When domain experts and the development team interpret a policy differently, what should the team do before implementing?
8. Pick a familiar workflow, state one main rule, and list three edge cases that domain experts and the development team should clarify to build the model.
