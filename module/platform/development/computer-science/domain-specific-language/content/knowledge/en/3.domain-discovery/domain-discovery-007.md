# Natural Language Analysis

When discovering a domain to build a Domain-Specific Language (DSL), the most important source of information is usually how people speak and write about their work. Domain experts rarely begin with syntax, data types, or program structures. They describe situations, goals, rules, exceptions, and difficulties in natural language: Vietnamese, English, or whichever language the organization uses.

**Natural language analysis** during domain discovery is the activity of collecting, reading, understanding, and structuring those statements to uncover domain concepts, objects, relationships, actions, rules, and intents. This work can be performed manually by an analyst, supported by Natural Language Processing (NLP) techniques, or a combination of both.

The ultimate goal is to produce a domain model and a vocabulary clear enough for the DSL design team to decide what users need to express, which constructs should exist in the language, and how the system must interpret those constructs. Natural language analysis is not simply finding nouns to name variables. It must also clarify contextual meaning, relationships among concepts, applicability conditions, and points the speaker left unspecified.

## 1. Role of Natural Language Analysis in Domain Discovery

Natural language is a flexible communication medium. Users can describe the same task in many ways, use abbreviations, omit details they consider obvious, or rely on implicit organizational knowledge. Those characteristics are useful in human communication but create challenges when translating requirements into a machine-parsable and executable language.

For example, an operations staff member might say:

> If an order is large, shipping is free, except for remote areas.

This statement suggests several domain concepts such as order, order value or size, shipping, area, and free-shipping policy. However, it is not yet precise enough to execute. Is "large" determined by monetary value, item count, or weight? From which warehouse is "remote" measured and in what units? Does the remote-area exception mean a fee is always charged or a different formula applies?

Natural language analysis turns initial statements into verifiable questions, defined concepts, and rules with explicit conditions. As a result, the development team avoids guessing semantics when designing the DSL.

### 1.1. Position in the DSL Design Process

The overall workflow can be visualized as follows:

```text
User discussions and documents
              |
              v
       Corpus collection
              |
              v
    Natural language analysis
              |
              v
  Domain concepts, terms, relations,
      actions, and rules
              |
              v
        Domain model
              |
              v
   DSL vocabulary and syntax design
              |
              v
     DSL semantics definition
              |
              v
       Validation with users
```

The steps are iterative. When testing the DSL, users may point out that a term does not match how they speak, a rule is missing an exception, or a concept was merged incorrectly. When that happens, the team revisits the corpus and domain model to adjust.

### 1.2. Natural Language Analysis Is More Than Automated Text Processing

In engineering contexts, NLP usually refers to computational methods enabling machines to process human language. In domain discovery, the scope is broader: the analyst must understand the workflow, ask clarifying questions of informants, compare phrasings, and confirm meaning with domain experts.

An NLP tool can detect phrases like "order", "remote area", and "free". Yet only a domain expert or authorized stakeholder can confirm what threshold defines a "large order" and how the exception policy truly works. Tools help spot signals; business understanding and human confirmation determine whether the model is right.

## 2. Collecting a Domain Corpus

A **corpus** is a curated collection of statements or documents selected for analysis. Corpus quality directly affects domain model quality. Collecting only a single formal manual may cause the team to miss how staff actually carry out the work. Interviewing only one individual may reflect only that person's personal interpretation.

Common corpus sources include:

- Interviews with domain experts, operators, and system users.
- Meeting notes, process documentation, and business manuals.
- Forms, contracts, policies, and regulations.
- Request tickets, incident reports, support inquiries, and user feedback.
- Process descriptions, use case scenarios, and user stories.
- Emails, chat transcripts, or internal communications authorized for use.
- Product documentation, term catalogs, and business code tables.

Not all sources carry the same reliability. Policy documents may describe official rules, while conversations reveal how rules are understood and applied in practice. Incident tickets often contain edge cases not yet mentioned in process manuals. Record the source, timestamp, and context of every statement so discrepancies can be cross-checked when contradictions arise.

### 2.1. Asking Questions to Elicit Domain Language

Effective interviews focus on concrete situations. Rather than asking only "how does this process work?", ask participants to recount a recent case, explain decisions they made, and point out data they needed to decide.

Useful prompting questions:

- What do you call this object in your day-to-day work?
- When you say a request is valid, what are the specific conditions?
- Who creates, edits, approves, or cancels this object?
- Which events cause its state to change?
- Are there cases where the normal rule does not apply?
- When data is missing or two rules conflict, how do you handle it?
- Do these two terms mean the same thing? If not, how do they differ?
- Are there examples where current phrasing is easily misunderstood?

Ask for examples and counterexamples. A definition that sounds clear can expose ambiguity when applied to a concrete case. For instance, if a participant says "an order eligible for delivery", ask which order, eligible by what criteria, and who confirms that condition.

### 2.2. Selecting a Representative Corpus

The corpus should cover both routine situations and rare but important cases. You can stratify by user role, workflow type, object state, region, transaction channel, or exception level.

For example, when discovering an order processing domain, reading only completed orders misses how the system handles cancelled orders, failed payments, stockouts, or split deliveries. Those cases often reveal concepts and rules needed for the DSL.

Do not treat a large document count as proof that the corpus is representative. Verify whether key user groups and scenarios have appeared, and note explicitly where data is still lacking.

### 2.3. Protecting Information in the Corpus

Conversations and business documents may contain customer names, addresses, phone numbers, financial details, or trade secrets. Collect only necessary data and verify that participants, the organization, and internal policies permit using that source. Whenever possible, anonymize or replace identifying details with synthetic data before feeding them into analysis tools.

A corpus used for concept discovery rarely needs to preserve real people's identities. For instance, "Customer Nguyen Van A" can be replaced with "Customer X" while keeping rule semantics intact. Control access permissions, retention periods, and sharing according to organizational policy.

## 3. Preparing and Organizing the Corpus

Before analysis, bring sources into a searchable, comparable format. Preparation must not strip context or alter original meaning.

Common operations include:

1. **Aggregation:** store statements and documents in a corpus repository with clear provenance.
2. **Segmentation:** split documents into meaningful paragraphs, sentences, or conversational turns.
3. **Source tagging:** record speaker role, document type, timestamp, workflow, and version if available.
4. **Controlled normalization:** fix formatting issues and standardize date or symbol representations when needed, while preserving the original copy.
5. **Anonymization:** remove or replace unnecessary identifying data.
6. **Annotation:** mark terms, entities, actions, conditions, relationships, or statement types for analysis.
7. **Traceability:** link analysis outputs back to source sentences or documents for verification.

### 3.1. Text Segmentation

A long document often spans multiple topics. Splitting text into smaller units aids meaning identification and evidence retrieval. However, do not isolate sentences from their paragraph before resolving referring expressions like "it", "this case", "the rule above", or "afterward". Those phrases may refer to objects or events introduced earlier.

In dialogues, a short reply like "only when already paid" may lack full meaning without preserving the preceding question. Therefore, store links between turns and related context.

### 3.2. Normalizing Without Erasing Variants

One concept may appear in multiple forms: "đơn hàng", "đơn", "order", or an internal code. You can build a normalization mapping for search and statistics, yet keep the original wording. Variants sometimes signal differences in role, workflow, or context.

For example, "customer", "buyer", and "recipient" may refer to the same person in a simple workflow, whereas in a gift order, the buyer and recipient are two distinct roles. Merging them merely because they look similar distorts the domain model.

## 4. Elements to Look For in Natural Language Statements

When reading the corpus, analyze statements along multiple dimensions. A single sentence can contain several kinds of information at once; a concept can also appear across multiple sentences in different roles.

### 4.1. Domain Terms and Concepts

A **domain term** is a word or phrase used to name a concept in the field. Noun phrases are often a good starting point for candidates, though not every noun belongs in the DSL.

Examples in the shipping domain:

- Order
- Package
- Delivery route
- Service area
- Base fee
- Surcharge
- Estimated delivery time

For each term, determine its definition, usage scope, examples, synonyms, easily confused terms, and confirmation source. Do not decide that a noun phrase is an entity based solely on its grammatical form.

### 4.2. Entities, Attributes, and Values

An **entity** is an object recognized and tracked by the domain. An **attribute** describes a characteristic of the object. A **value** is the specific content of an attribute.

Examples:

| Statement | Candidates to Identify |
|---|---|
| "Order has code DH102" | Entity `Order`; attribute `order code`; value `DH102` |
| "Package weighs 2 kg" | Entity `Package`; attribute `weight`; value `2 kg` |
| "Delivery route is active" | Entity `Delivery route`; attribute or state `active` |
| "Order was created at 9 AM" | Order creation event; timestamp `9 AM` |

Distinguish free-form attributes from attributes with a constrained value domain. For example, `order_status` may accept only defined values such as `created`, `confirmed`, `in_transit`, `delivered`, and `cancelled`.

### 4.3. Relationships Between Concepts

Relationships show how objects connect to one another. Phrases like "belongs to", "includes", "is sent to", "is processed by", and "depends on" commonly signal relationships.

Examples:

- An order **includes** one or more order lines.
- A package **belongs to** one order.
- A delivery route **serves** multiple areas.
- A delivery **is performed by** a courier.
- A surcharge **applies to** a set of conditions.

Do not record only the relationship name; determine direction, cardinality, and conditions if any. "An order includes multiple packages" differs from "a package can contain multiple orders". That difference affects the data model and DSL semantics.

### 4.4. Actions and Events

Verbs often suggest actions or events. Distinguish actions actively performed by a user or system from events describing what has already happened.

Examples:

- `confirm_order`: confirmation action.
- `order_confirmed`: event that confirmation occurred.
- `cancel_order`: cancellation action.
- `payment_failed`: event that payment failed.

An action typically has an actor, target object, preconditions, and outcome. An event typically has a timestamp, origin source, and associated payload. Separating these two categories helps model lifecycles and workflows more accurately.

### 4.5. States and State Transitions

Natural language statements may describe current states or transitions between states. Phrases like "pending", "approved", "moves to", and "no longer valid" are important signals.

For example, "the order moves from `confirmed` to `in_transit` when the courier picks up the package" describes source state, target state, and triggering event. Clarify which states may transition to which, who has permission to trigger them, and which conditions must hold.

### 4.6. Rules, Conditions, and Constraints

Words such as "if", "when", "only if", "unless", "must", "must not", "at least", and "at most" commonly express rules or constraints.

Example:

> An order may only be cancelled when it has not yet been handed over to the carrier.

This statement can be decomposed into:

- Action: cancel order.
- Necessary condition: order has not been handed over.
- Affected object: order.
- Rule: permit the action only when the condition holds.

The phrase "only when" (or "only if") must be preserved accurately. In logic, "A only if B" means B is a necessary condition for A to occur; it does not automatically mean B always leads to A. Confusing necessary and sufficient conditions can alter business policy.

### 4.7. Actors, Roles, and Permissions

Terms like "staff", "manager", "customer", "system", or "carrier" can denote actors performing actions or accountable parties.

For example, "manager approves refund requests" expresses actor `manager`, action `approve`, and target `refund_request`. However, this sentence does not state whether every manager has approval authority or only the manager of the relevant department. Ask specifically about role scope and authorization conditions.

### 4.8. User Goals and Intents

Not every statement describes an object or rule. Users also express goals: searching for orders, validating eligibility, comparing options, forecasting times, or generating reports.

For example, "I want to view orders delivered late this week" expresses a query intent, target object order, condition late delivery, and time range this week. Recurring intents can become statement groups or operations in the DSL.

## 5. Detecting Ambiguity and Missing Information

Natural language lets speakers rely on context and shared knowledge. A DSL requires stable semantics, so any ambiguity affecting outcomes must be clarified or given explicit, intentional defaults.

### 5.1. Lexical Ambiguity

One word can carry multiple meanings. "Account" may mean a login identity, a ledger account, or a payment account. "Close" may mean closing a window, closing a case file, or closing an accounting period.

Determine meaning from context, role, and involved objects. If the meanings genuinely differ, use distinct terms in the model and DSL.

### 5.2. Synonyms and Naming Variants

Multiple words can refer to the same concept: "order", "purchase order", "PO". Conversely, near-synonyms can represent distinct roles. Do not merge words just because they appear similar; confirm whether users can substitute them interchangeably in every situation.

### 5.3. Syntactic Ambiguity

Word order and modifier attachment can give a sentence multiple readings.

Example:

> Apply a discount for new customers with orders over 500,000 VND.

"New" could modify customers or orders. If the intent is new customers, rephrase as: "Apply a discount for new customers if the order value exceeds 500,000 VND."

### 5.4. Referential Ambiguity

Pronouns or phrases such as "it", "that order", or "this rule" can refer to multiple previously mentioned objects. Example: "If an order has multiple packages, combine them before calculating fees." Clarify whether "them" refers to packages or items.

### 5.5. Qualitative or Thresholdless Concepts

Words like "large", "fast", "near", "important", and "frequent" do not define a single value. To use them in a DSL, convert them into testable criteria or explicitly mark them as descriptive only.

For instance, "fast delivery" might be defined as delivery within at most 24 hours from confirmation time, provided domain experts confirm that is the actual rule.

### 5.6. Necessary Conditions, Sufficient Conditions, and Exceptions

Constructs like "if", "when", "only if", "unless", "except", and "applies only to" have distinct logical meanings. Record clearly:

- Which conditions must hold?
- Which conditions are sufficient to trigger the action?
- Are there exceptions that override the general rule?
- When multiple conditions hold simultaneously, which rule takes priority?
- If no condition holds, what is the default behavior?

### 5.7. Scope of Negation and Quantifiers

Negation may apply to the action, object, or part of a condition. "Unverified customers are not allowed to place installment orders" needs clarification on whether the system forbids all order types or only installment orders.

Quantifiers like "all", "some", "at least one", "none", and "exactly one" must also be expressed precisely. "Each order has at least one order line" differs from "each order has exactly one order line".

### 5.8. Temporal Ambiguity

Expressions such as "today", "this week", "previously", "within 24 hours", or "after approval" depend on time zones, reference timestamps, and interval calculation rules.

For example, "cancel within 24 hours" could count from order creation, payment, or confirmation. The DSL should specify start point, end point, time zone, and whether endpoints are inclusive whenever it affects outcomes.

### 5.9. Distinguishing Formal Rules from Actual Habits

Someone might say "usually the manager approves it" to describe a habit, not a mandatory rule. Distinguish modal expressions of obligation ("must", "required"), permission ("may"), recommendation ("should"), and frequency ("usually", "sometimes"). Never convert an informal practice into an enforced rule on your own.

## 6. Natural Language Processing Techniques

When a corpus is large or partial automation is needed, NLP techniques help search, classify, and extract information. A text-processing pipeline typically has multiple stages; not every DSL project needs all of them.

### 6.1. Sentence Segmentation and Tokenization

**Sentence segmentation** splits text into sentences or utterance units. **Tokenization** splits strings into units such as words, numbers, and punctuation.

In Vietnamese, word boundaries do not always align with whitespace. A phrase like "đơn hàng" consists of two syllables yet expresses one lexical unit. Vietnamese word segmenters should be chosen and tested against domain data, especially when business codes, product names, or abbreviations appear.

### 6.2. Text Normalization

Normalization may include case folding, whitespace cleanup, punctuation normalization, date formats, measurement units, and abbreviation variants. Normalization must preserve traceability back to the original text.

For example, "500k", "500.000đ", and "500,000 VND" can map to a canonical monetary value once context clarifies conventions. Do not overwrite original strings before verifying whether dots or commas serve as thousands or decimal separators.

### 6.3. Part-of-Speech Tagging

**Part-of-Speech (POS) Tagging** assigns grammatical categories such as noun, verb, adjective, adverb, or preposition. Results help locate candidate noun phrases for concepts and candidate verbs for actions.

For example, in "Manager approves refund request", the system may identify "manager" and "refund request" as noun phrases and "approves" as a verb. These are initial hints only; domain meaning must still be confirmed.

### 6.4. Named Entity Recognition

**Named Entity Recognition (NER)** locates entities such as people, organizations, locations, dates, monetary amounts, or identifiers. In a specific domain, an NER model can be extended to recognize order IDs, resource types, business statuses, or product codes.

For example, from "Order DH102 delivered to District 3 on 12/05", the system can extract order ID `DH102`, location `District 3`, and date `12/05`. Date format and time zone must be confirmed if the data is used in rules.

### 6.5. Syntactic and Dependency Parsing

**Parsing** analyzes sentence structure. Dependency parsing represents grammatical relations among words, such as subject, predicate, object, and modifiers.

This technique helps determine who performs which action on which object. However, long sentences, passive voice, elliptical clauses, or non-standard phrasing can cause errors. Always verify structures affecting critical rules.

### 6.6. Relation Extraction

**Relation Extraction** finds relationships between entities in sentences or documents. For example, from "A route serves the inner-city area", the system can extract the relation `Route --serves--> Area`.

Extracted relations should be normalized to a domain relation vocabulary. Phrases like "belongs to area" and "located within area" might map to the same relation if domain experts confirm equivalence.

### 6.7. Semantic Role Labeling and Event Analysis

**Semantic Role Labeling** identifies the roles of constituents in an event: agent, action, object, location, time, or instrument. For example, in "Courier transfers package DH102 to warehouse at 10 AM", the agent is courier, action is transfer, object is package DH102, destination is warehouse, and time is 10 AM.

Event analysis is useful when the DSL needs to describe processes, workflows, or state changes.

### 6.8. Coreference Resolution

**Coreference Resolution** determines which expressions refer to the same entity. Example: "Order DH102 has been confirmed. It will be delivered tomorrow." Here "It" refers to order DH102.

Incorrect resolution can attach actions or conditions to the wrong object. For critical rules, retain original participant quotes and surrounding context for human verification.

### 6.9. Intent and Topic Classification

**Intent Classification** identifies what kind of task the speaker wants to perform, such as searching, creating, updating, approving, or reporting. Topic classification groups statements by workflow or domain area.

For example, "Find undelivered orders" has a query intent; "Cancel order DH102" has a state-mutation intent; "Why is order DH102 on hold?" has an explanation or root-cause lookup intent. Recurring intent groups can suggest operation categories in the DSL.

### 6.10. Sentiment and Modality Analysis

In domain discovery, sentiment analysis does not replace rule analysis, but feedback like "this workflow is confusing" or "this step often causes mistakes" can point to user pain points. Words expressing certainty, possibility, or obligation also deserve close attention so assumptions are not turned into hard rules.

### 6.11. Large Language Models

Large Language Models (LLMs) can assist with summarizing interviews, suggesting terms, clustering similar phrasings, extracting conditions, and generating clarifying questions. However, outputs may contain inferences, miss exceptions, or hallucinate details absent from the source.

When using an LLM:

- Provide domain context and require citing source sentences supporting each claim.
- Separate verbatim excerpts from inferred or suggested content.
- Instruct it to list unclear points instead of choosing one interpretation.
- Verify terms and rules with domain experts.
- Do not submit sensitive data to services not authorized by the organization.
- Version the corpus, prompts, and outputs so the analysis remains reproducible.

An LLM is a discovery aid, not an authoritative source that decides business rules on its own.

## 7. From Natural Statements to a Domain Model

Analysis output should not stop at a keyword list. Linguistic evidence must be turned into domain structures with definitions, relationships, and confirmation statuses.

### 7.1. Building a Glossary

A glossary may include the following fields:

| Field | Purpose |
|---|---|
| Canonical term | Name selected for consistent use |
| Definition | Meaning in the domain and scope of application |
| Variants | Synonyms, abbreviations, or alternative names |
| Examples | Illustrative statements or scenarios |
| Easily confused terms | Near-meaning concepts that must be distinguished |
| Source | Document, quote, or confirming stakeholder |
| Status | Proposed, confirmed, or disputed |

Example:

| Canonical Term | Definition | Variants | Must Distinguish From |
|---|---|---|---|
| Order | Purchase request recorded by the system | PO, purchase order | Delivery slip |
| Package | Physical unit packed for shipping | Parcel | Order line |
| Service area | Geographic zone a route or unit can deliver to | Delivery zone | Specific street address |
| Shipping fee | Charge for transportation service | Freight charge | Additional surcharge |

### 7.2. Concept Mapping

From the glossary, identify entities, attributes, relationships, events, and rules. You can use domain class diagrams, relationship diagrams, or traceability tables. Each element should have a definition and link to linguistic evidence.

Simple example:

```mermaid
classDiagram
    class Order {
        orderId
        totalValue
        status
    }
    class Package {
        packageId
        weight
    }
    class Area {
        areaId
        areaName
    }
    class DeliveryRoute {
        routeId
        estimatedTime
    }
    Order "1" --> "1..*" Package : includes
    DeliveryRoute "*" --> "*" Area : serves
```

This diagram is only an illustrative model. Multiplicities, attributes, and meanings must be confirmed against the real domain.

### 7.3. Extracting Rules into Testable Structures

For each rule, record at least:

- Rule name or code.
- Triggering condition.
- Necessary and sufficient conditions.
- Action or outcome.
- Exceptions and priority level.
- Authorized roles.
- Effective time and scope.
- Source statement and verifier.

For example, the rule "an order can only be cancelled before handover to the carrier" can be represented as:

```text
Rule: CancelBeforeHandover
Action: cancel_order
Target: order
Condition: handover_status == NOT_HANDED_OVER
Outcome: allow_cancellation
Source: interview_statement_014
Verification_status: pending_confirmation
```

This is an intermediate analysis record, not final DSL syntax. The "pending_confirmation" status reminds the team not to treat an initial interpretation as an official rule.

### 7.4. Separating Facts, Rules, and Assumptions

A statement may be a fact describing state, a rule governing behavior, a user wish, or an analyst's assumption. Label them explicitly.

Examples:

- "Order DH102 has a value of 600,000 VND" is a fact about a specific case.
- "Orders from 500,000 VND upward get free shipping" is a rule statement needing confirmation.
- "Maybe large orders are free" is an assumption or uncertain remark.
- "I want to view large orders" is a query need, though "large order" must be defined.

Separating statement types prevents turning a single example into a general rule.

## 8. End-to-End Example: Analyzing a Shipping Policy

Suppose in an interview, an operations staff member says:

> Orders from five hundred thousand usually get free shipping. But suburban areas might still incur an extra fee. If a package is too heavy, it goes to a dedicated delivery team. Staff can only cancel an order before handing it over to the courier.

The statement contains several concepts and rules. Each part can be analyzed as follows.

### 8.1. Splitting Statements and Identifying Candidates

| Statement | Candidate Concept or Information |
|---|---|
| Orders from five hundred thousand | Order, order value, monetary threshold |
| Get free shipping | Free-shipping policy, shipping fee |
| Suburban areas | Area, area classification |
| Might still incur an extra fee | Surcharge, exception condition, permission level |
| Package is too heavy | Package, weight, weight threshold |
| Goes to a dedicated delivery team | Delivery team, routing or reassignment |
| Staff can only cancel an order before handover | Role, cancel action, handover state, permission condition |

### 8.2. Marking Unclear Points

The statement is not yet sufficient to create executable rules. Ask:

1. Is "from five hundred thousand" calculated on the subtotal before or after discounts, fees, and taxes?
2. Does the 500,000 VND threshold include an order of exactly 500,000 VND?
3. Is "usually free" a default rule or merely describing most cases?
4. Do suburban areas always incur a surcharge, or does it depend on distance, route, or timing?
5. By what formula is the surcharge calculated, and is there a cap?
6. At how many kilograms does "too heavy" start? Is weight measured per package or total across the order?
7. Is the dedicated delivery team selected automatically or assigned by staff?
8. Does "handover" mean creating a pickup request, the driver receiving the parcel, or system confirmation of the manifest?
9. Does the "staff" role include managers or customer support agents?

These questions must be answered by authorized individuals in the domain. Analysts should not fill in missing numbers or conditions themselves.

### 8.3. Converting into a Conditional Rule Model

After domain expert confirmation, suppose the organization agrees that item subtotal after discounts is used for the threshold, orders from 500,000 VND upward receive free base shipping, suburban areas apply a surcharge per the area surcharge table, packages weighing over 30 kg route to the dedicated delivery team, and staff can cancel orders only before the handover event. The model can be written as:

```text
ShippingPolicy:
  base_free_shipping_condition:
    item_total_after_discount >= 500000 VND

  area_surcharge:
    apply_per_area_surcharge_table

  dedicated_delivery_condition:
    exists_package_with_weight > 30 kg

  cancellation_condition:
    role == STAFF
    and handover_status == NOT_HANDED_OVER
```

The values and interpretations in this example are explicit assumptions illustrating the post-confirmation conversion step. They were not automatically inferred from the initial statement.

### 8.4. From Domain Model to DSL Draft

Once the model and rules are confirmed, the team can prototype a DSL draft:

```text
shipping_policy urban_and_suburban {
    free_base_shipping_when {
        item_total_after_discount >= 500000 VND
    }

    area_surcharge per area_surcharge_table

    route_delivery_when {
        exists_package(weight > 30 kg)
    } to dedicated_delivery_team

    allow_cancellation when {
        role == STAFF
        and handover_status == NOT_HANDED_OVER
    }
}
```

This snippet merely illustrates how analyzed concepts may appear in a DSL. Syntax, data types, evaluation order, and handling of multi-package orders must be defined in the language specification.

## 9. Validating Analysis Results with Domain Experts

A domain model built from natural language is an evidence-backed hypothesis that must be verified with people who understand the work. Validation should not simply ask "is this right?" because participants may agree generally without noticing misinterpretations.

### 9.1. Reading Back in User Language

Present definitions in familiar terms and ask participants to explain them back using examples. If they have to correct many terms, the model may not reflect domain understanding yet.

### 9.2. Using Examples and Counterexamples

For a rule, present cases just below, right at, and just above the threshold. For instance, if the free-shipping threshold is 500,000 VND, ask the outcome for 499,999, 500,000, and 500,001 VND. This clarifies `>`, `>=`, and rounding rules.

For state rules, test both valid and invalid transitions. For permissions, test authorized roles, unauthorized roles, and unmentioned roles.

### 9.3. Checking Equivalent Phrasings

Present two similar-looking sentences and ask whether they mean the same thing in business operations. For example, "may only cancel when not handed over" and "if not handed over, may cancel" may not be equivalent. The second may be read as a sufficient condition; the first typically states a necessary condition.

### 9.4. Cross-Checking Multiple Sources and Roles

If operations staff, managers, and official documentation offer different interpretations, record the difference rather than choosing the most convenient source. Official policy and actual practice may differ. Authorized stakeholders must decide which content serves as the standard for the DSL.

### 9.5. Maintaining Traceability

Every important concept or rule should link to its source sentence, document, verifier, and version. When processes change, the team can identify which parts of the model and DSL require review.

## 10. From Analysis Results to DSL Design

Natural language analysis supplies evidence and the domain model; it does not automatically dictate every syntactic detail. The design team uses those results to choose suitable language constructs.

### 10.1. Choosing Terms Appearing in the DSL

Prefer terms agreed upon with users. If multiple variants exist, pick one canonical name and define how legacy names are handled in documentation or compatibility versions. Avoid putting all synonyms into syntax unless they bring clear benefits.

### 10.2. Turning Actions into Language Constructs

Recurring intents such as creating policies, searching orders, applying conditions, computing fees, or transitioning states can become statements, expressions, or declarative blocks. Constructs must reflect domain meaning and make required data explicit.

### 10.3. Turning Conditions into Explicit Expressions

Qualitative or context-dependent words must be replaced with defined expressions. For instance, "large order" can become `item_total >= 500000 VND` after confirmation. Do not include the word "large" in the DSL without a rule defining it.

### 10.4. Specifying Defaults and Undefined Cases

If users omit an attribute, the DSL must define a default value, require explicit input, or report an error. Never invent default values for critical rules just to shorten statements.

### 10.5. Keeping a Boundary Between Natural Language and DSL

An interface may allow users to enter natural language sentences and translate them into the DSL. In that case, natural language is a convenient input; the structured DSL is the representation to inspect and confirm. The system should let users review the converted result, assumptions, and missing items before executing impactful actions.

Do not treat an arbitrary natural language sentence as a program with deterministic semantics. If a statement has multiple readings, the system must ask for clarification or prompt the user to choose an interpretation.

## 11. Evaluating Analysis Quality

Analysis quality is not measured solely by the number of extracted terms. Check whether the output accurately reflects the domain and can support language design.

Practical criteria include:

- **Coverage:** have key workflows, roles, objects, and exception cases been surveyed?
- **Accuracy:** are terms, relationships, and rules assigned the right meanings?
- **Consistency:** is the same concept named and defined consistently?
- **Distinguishability:** are closely related concepts properly separated?
- **Verifiability:** does every major claim have a source and verifier?
- **Executability:** are rules clear enough to determine conditions, actions, and outcomes?
- **Currency:** does the model reflect the active process version?
- **Linguistic breadth:** have phrasings, abbreviations, and variants from different user groups been considered?

If using NLP models, precision, recall, and F1 can be measured for entity or relation extraction on labeled datasets. However, strong technical metrics do not guarantee a correct domain model. A system might extract phrases accurately yet misunderstand business roles or miss high-impact exceptions.

## 12. Common Mistakes

### 12.1. Extracting Only Nouns

A list of nouns may suggest objects, yet often misses actions, states, conditions, roles, and goals. Analysis must include sentence structure and business meaning.

### 12.2. Equating Frequency with Importance

A frequently occurring term may simply be a common word, whereas a rare exception may carry major impact. Combine frequency with importance, risk, and consequences of rules.

### 12.3. Merging Near-Synonyms Too Early

"Buyer", "customer", and "recipient" can be distinct roles. Test with real scenarios before merging them.

### 12.4. Treating Every Document Sentence as Active Policy

Documents may be outdated, serve only as examples, or describe an exception. Check versions, sources, and authorized verifiers.

### 12.5. Ignoring Modality Words

"May", "usually", "should", and "must" express different degrees of obligation. Stripping these words during normalization can turn suggestions into mandatory rules.

### 12.6. Letting Tools Decide Missing Details

An NLP model or LLM may produce plausible-sounding answers lacking evidence. Unstated values, thresholds, exceptions, and relationships must be marked unknown and submitted for verification.

### 12.7. Ignoring Role-Based and Regional Language

Teams may use different terms for the same concept, or the same word for different concepts. Preserve speaker context and role to avoid imposing a single naming convention prematurely.

### 12.8. Translating Natural Sentences Directly into DSL Syntax

Replacing words in a sentence one-for-one with keywords often produces confusing languages lacking clear semantics. Build the domain model, define rules, and verify understanding first; then design syntax to express that model.

## 13. Deliverables of the Analysis Activity

Depending on project size, outputs can be stored in one or more documents. Typically useful deliverables include:

1. **Sourced corpus:** selected, segmented, and source-tagged statements and documents.
2. **Domain glossary:** canonical terms, definitions, variants, and easily confused concepts.
3. **Concept map:** entities, attributes, relationships, events, and states.
4. **Rule catalog:** conditions, actions, exceptions, scope, and verification status.
5. **Open questions list:** ambiguities or missing details needing expert answers.
6. **Examples and counterexamples:** scenarios for validating the model and semantics.
7. **Traceability matrix:** links across requirements, source statements, domain concepts, and proposed DSL constructs.
8. **Verification records:** verifiers, timestamps, versions, and decisions on disputed points.

These deliverables help the DSL design team explain why a term or construct was included in the language, while supporting maintenance as business rules evolve.

## 14. Key Terms to Remember

| Term | Meaning |
|---|---|
| Natural Language | Language humans use to communicate, such as Vietnamese or English |
| NLP | Computational techniques for analyzing and processing natural language |
| Corpus | Collection of texts or statements selected for analysis |
| Tokenization | Splitting text into units such as words, numbers, and punctuation |
| POS Tagging | Assigning part-of-speech tags to units in a sentence |
| NER | Recognizing named entities in text |
| Parsing | Analyzing the syntactic structure of a sentence |
| Relation Extraction | Extracting relationships between entities |
| Semantic Role Labeling | Identifying semantic roles such as agent, action, and object |
| Coreference Resolution | Identifying expressions that refer to the same object |
| Intent Classification | Classifying the intent or task a speaker wants to perform |
