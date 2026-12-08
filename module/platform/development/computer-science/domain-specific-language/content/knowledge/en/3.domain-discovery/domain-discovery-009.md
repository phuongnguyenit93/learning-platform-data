# Maintaining a Glossary During Domain Discovery

## Learning Objectives

After this lesson, learners can:

- Explain the role of a glossary in domain discovery and Domain-Specific Language (DSL) design.
- Distinguish terms, concepts, names, synonyms, and cases where a single word has multiple meanings.
- Construct a glossary entry with definition, scope of application, examples, relationships, and required governance metadata.
- Organize a workflow to collect, verify, approve, publish, and update terms alongside stakeholders.
- Use the glossary to maintain consistency across business communication, the domain model, DSL syntax, and DSL semantics.

## 1. What Is a Glossary?

A **glossary** is an organized collection of important terms in a field, accompanied by definitions and information helping readers understand how to use them properly. In a software project, a glossary records the concepts stakeholders use when describing business operations, data, processes, and rules.

When discovering a domain to build a DSL, the development team works with many information sources: business expert interviews, process documents, forms, application screens, source code, databases, and meetings. The same concept may be called by several names; one name may carry multiple meanings; or different teams may use similar-sounding words to refer to distinct concepts. Without recording and aligning understanding, those discrepancies easily leak into the domain model and language.

A glossary establishes a shared reference point. When one team member mentions "order", others can look it up to learn which object it refers to, when it is created, which states it can hold, and how it differs from "cart".

A glossary is not just a list of words and dictionary meanings. A useful entry must show how a term is understood and used within the project's specific context. The definition must help readers distinguish that concept from neighboring concepts, understand how to apply it, and avoid common misuses.

## 2. Why Maintain a Glossary?

### 2.1. Creating Shared Understanding Among Stakeholders

Business experts, developers, testers, analysts, and end users often come from different viewpoints. A frequently used term is not necessarily understood the same way by everyone.

For example, sales staff might call a purchase request an "order" as soon as the customer clicks place order. The warehouse team might call it an order only after the system confirms payment. If the two teams do not clarify creation timing and state, business requirements become ambiguous.

Once terms are defined, discussions can focus on actual rules instead of continually debating naming. A glossary also helps new team members quickly learn the project's specialized vocabulary.

### 2.2. Uncovering Differences and Contradictions in the Domain

Collecting terms is itself a domain discovery technique. Comparing naming conventions helps the team uncover:

- Two different words referring to the same concept.
- One word used for two different concepts.
- A concept lacking a stable name.
- Teams holding different definitions for the same word.
- A workflow merging multiple states or objects that ought to be separated.

These differences are signals to investigate. Do not automatically erase differences by picking a single word. Teams may genuinely be working with distinct concepts or operating in separate contexts.

### 2.3. Keeping the Domain Model Consistent

A domain model describes key concepts and relationships between them. If documentation says "customer", source code says "buyer", and the database says "account" without a mapping convention, the team cannot easily tell whether they represent the same concept.

The glossary links names to agreed concepts. It supports naming classes, attributes, states, events, operations, and relationships in the domain model. When the model changes, the glossary helps the team check whether related definitions and usages need updating.

### 2.4. Serving as the Foundation for DSL Vocabulary

A DSL expresses work using domain concepts. Keywords, field names, type names, action names, and error messages must all reflect the agreed understanding.

For example, if the glossary clearly separates "cart" from "order", the DSL should use two distinct names for the two objects. If both are called `order` in the language, rule authors may misunderstand data lifecycles or apply actions to the wrong object.

A good glossary helps the team decide:

- Which terms should become keywords or type names in the DSL.
- Which terms are attributes of an object.
- Which terms describe states, events, or actions.
- Which names are accepted as aliases and which names to avoid.
- Which concepts make sense only within a specific context.

### 2.5. Supporting Documentation, Testing, and Maintenance

Clear definitions make writing requirements, acceptance criteria, test scenarios, and user guides consistent. When a term changes meaning or is replaced, the team can trace affected documents, DSL expressions, and software components.

For a DSL already in use, vocabulary changes can affect user-written code. Thus, the glossary is also part of change management and backward compatibility.

## 3. Distinguishing Related Concepts

### 3.1. Term and Concept

A **concept** is an idea of an object, event, attribute, relationship, or rule in the domain. A **term** is the name used to express that concept within a language or community.

One concept can have multiple terms—for example, "khách hàng", "người mua", and "buyer". Conversely, a single term like "account" can refer to different concepts in accounting, e-commerce, and user management. Therefore, manage both concepts and names rather than storing only a list of word strings.

### 3.2. Glossary and Dictionary

A general language dictionary explains word meanings in everyday language. A project glossary records the accepted meaning within a specific domain and scope.

For example, "cancel" in everyday language may mean ending an activity. In the order domain, "cancel order" must be defined precisely: who may cancel, prior to which state, whether a refund is required, and which event is recorded.

### 3.3. Glossary and Domain Model

A glossary focuses on names and definitions. A domain model additionally shows structure, attributes, behaviors, relationships, constraints, and rules among concepts.

For example, the glossary might define "Order" as a request to buy products submitted by a customer and accepted by the system. The domain model might specify that an Order consists of multiple Order Lines, belongs to one Customer, has an Order Status, and relates to one or more Payment Transactions.

The glossary helps name and align meaning; the domain model expresses how concepts compose the system. These two assets should link together.

### 3.4. Glossary and Ubiquitous Language

In Domain-Driven Design (DDD), **Ubiquitous Language** is the shared language used by the development team and domain experts throughout communication, modeling, and implementation. A glossary is a vital tool for recording, explaining, and maintaining that shared language.

A shared language does not live only in documentation. It must appear consistently in conversations, models, source code, DSL names, and operational docs. If the glossary says "Payment Transaction" while code and docs mix "Payment", "Receipt", and "Payment Slip" for the same concept, the ubiquitous language is not yet fully applied.

### 3.5. Glossary and the Vocabulary of a Bounded Context

In DDD, a **bounded context** is a boundary within which a model and terminology have consistent meaning. A term can have different meanings across two bounded contexts without necessarily being wrong.

For example, "Customer" in the sales context may be the person placing an order; in the support context, a customer profile may include contacts, ticket history, and the organization they represent. If two contexts have different models, the glossary should record scope explicitly instead of forcing two definitions into one.

Accordingly, a project-wide glossary can serve as an index, while each important definition should attach to its corresponding subdomain or bounded context.

## 4. Structure of a Glossary Entry

Not every project needs every data field. However, a glossary entry should carry enough information for readers to identify the concept, understand its scope, and know how to use it.

| Field | Meaning | Example |
|---|---|---|
| ID | Stable identifier for the entry | ORD-001 |
| Canonical term | Preferred name to use | Order |
| Definition | Exact meaning in the domain | Purchase request accepted by the system from a customer |
| Context | Subdomain or bounded context | Online sales |
| Concept type | Object, event, state, action, attribute, rule, etc. | Object |
| Synonyms | Other names referring to the same concept | Purchase order (in internal shorthand) |
| Discouraged names | Confusing or deprecated names | Purchase slip |
| Examples | Valid illustrative cases | Order ORD-2026-001 |
| Counterexamples | Easily confused cases outside the concept | Unsubmitted shopping cart |
| Relations | Related concepts | Contains Order Lines |
| Source | Confirming person or document | Sales business expert |
| Owner | Person accountable for the entry | Sales domain Product Owner |
| Status | Entry processing state | Approved |
| Version/updated date | Change trail | v1.2, 2026-11-15 |

### 4.1. Definitions Should Be Concise Yet Discriminating

A good definition typically:

- States the essence of the concept in clear language.
- Explains the scope or condition for something to qualify as the concept.
- Distinguishes it from near-meaning concepts.
- Avoids circularly using the term being defined to explain itself.
- Keeps unnecessary implementation steps or technical details out of the definition.

Poor example:

> An order is a purchase order created when a customer buys goods.

This definition merely swaps wording without explaining what makes a request an order.

Clearer example:

> An order is a record representing a request to purchase products submitted by a customer and accepted by the sales system. An order has an identifier, placing customer, order lines, total amount, and processing status. An unsubmitted cart is not yet an order.

The second definition states scope, key characteristics, and one case outside the concept.

### 4.2. Distinguishing Definitions from Business Rules

A definition answers "what is this concept?". A business rule answers "what is permitted, required, or happens under what circumstances?".

Examples:

- Definition: "Confirmed order" is an order that has passed validation and been recorded by the system for processing.
- Rule: "Only orders in `PendingConfirmation` status may be confirmed."

The two are related but should not be mixed together. A glossary entry can link to the rules that apply to that concept.

### 4.3. Recording Sources and Certainty

Definitions may originate from interviews, internal procedures, contracts, regulations, product documentation, or current software behavior. Record the source so readers know what evidence backs the definition and where to verify it.

If sources conflict, mark the entry as disputed or pending confirmation. Do not turn a development team assumption into a business-approved definition.

## 5. Identifying and Handling Term Relationships

### 5.1. Synonyms

Synonyms are different names referring to the same concept within a given scope. For example, one team may say "order ID" while another says "order number".

The team should choose one canonical term for communication and the DSL, then list remaining names as aliases or search terms. Aliases help readers find the entry, though not every name belongs in formal syntax.

Do not conclude two words are synonyms solely because they are used interchangeably in conversation. Ask whether they share the same lifecycle, attributes, rules, and business consequences.

### 5.2. Near-Synonyms Representing Different Concepts

Two terms may be close yet non-interchangeable. Example:

- Cart is the collection of items a customer is considering buying.
- Order is a purchase request already submitted and accepted.
- Payment transaction is an activity recording collection or refund of funds.

Merging all three into "purchase order" erases critical boundaries of timing, state, and behavior.

To handle this, describe differences using identification criteria and examples. A brief comparison table is often more helpful than a long definition.

### 5.3. One Term with Multiple Meanings

When one word is used for multiple concepts, determine whether it is true polysemy or imprecise speech.

For example, "account" may mean:

- A user's login profile.
- An accounting ledger account recording balances and entries.
- A financial payment account at a bank or institution.

These are distinct concepts with different attributes and rules. The glossary should create separate entries with context and sufficiently clear canonical names such as "User Account", "Ledger Account", and "Payment Account".

If meanings exist in different bounded contexts, preserve local usage when valuable to users in that context. At integration boundaries, define mappings to prevent misunderstandings.

### 5.4. Broader, Narrower, and Part-Whole Relationships

Terms can express taxonomic or compositional relationships:

- "Payment method" is a broader concept; "Bank card" and "Bank transfer" are specific subtypes.
- "Order" consists of one or more "Order lines".
- "Shipping address" is a type of address used for delivery purposes.

Record named, directional relationships such as "is a type of", "contains", "belongs to", "is created from", or "originates from". Avoid writing simply "relates to" when the specific relationship is known.

### 5.5. Distinguishing Objects, States, Events, and Actions

This is a frequent source of confusion in domain modeling:

- **Object:** something with identity or managed in the domain, e.g., Order.
- **State:** condition of an object at a point in time, e.g., In Progress or Delivered.
- **Event:** something that has happened with business significance, e.g., Order Confirmed.
- **Action:** an operation requested to be performed, e.g., Confirm Order or Cancel Order.

These expressions are related but not synonymous. "Cancel order" is an action; "Cancelled order" is a state or outcome description; "Cancellation request received" may be an event. Separating them helps design DSL statements and state transition rules accurately.

## 6. Process for Building and Maintaining a Glossary

The process below works for greenfield projects or projects with longstanding systems and documentation. The team can iterate steps as new concepts emerge or domain scope shifts.

### Step 1: Define Scope and Audience

Before collecting words, determine:

- Which domain or subdomain is being discovered?
- Whom does the glossary serve: business experts, developers, DSL authors, or operators?
- Will the document be used in conversations, design, implementation, or all stages?
- Which bounded contexts must be kept separate?

Do not start with the goal of collecting every word across the enterprise. Bound it to the problem space and user groups so the glossary can be verified and maintained.

### Step 2: Collect Terms from Multiple Sources

Commonly useful sources include:

| Source | What Can Be Found | Caution |
|---|---|---|
| Expert interviews | Actual wording, explanations, exceptions | One person may use terms idiosyncratically |
| Modeling workshops | Disagreements and negotiated naming | Record unresolved questions too |
| Procedures and policies | Official definitions, conditions, responsibilities | Documents may be outdated |
| Forms and screens | Field names, labels, statuses visible to users | UI labels may be abbreviated |
| Source code and APIs | Class, function, field, and enum names | Current technical names may not reflect business reality |
| Databases and reports | Data structures and historical names | Column names may exist for technical reasons |
| Contracts and regulations | Legally significant or binding terms | Identify authoritative sources and scope |
| Complaints and support | How users describe real problems | Wording may be localized or imprecise |

During collection, record exact phrasing and contextual sentences. Do not rush to standardize every word during the interview, as initial phrasing can hold valuable clues about how teams understand the work.

### Step 3: Build a Candidate Term List

Gather recurring words, phrases, and expressions. You can start from nouns for objects, verbs for actions, and names for states, events, attributes, roles, and rules.

Each candidate should carry its recording source and occurrence context. If the definition is unknown, mark it "unverified" instead of guessing.

### Step 4: Group and Spot Duplicates or Ambiguities

Compare candidates to identify:

- Names that appear to be synonyms.
- Words with multiple meanings.
- Concepts without names yet.
- Close names with different boundaries.
- Conflicting definitions across sources.

Hold workshops with experts to examine real cases. Ask "what cases count as X?" and "what cases are definitely not X?" rather than asking only "what does X mean?".

### Step 5: Write Definitions and Examples

Choose a canonical term, write the definition, and record aliases, context, examples, and counterexamples. If multiple valid meanings exist, create separate entries and state scope clearly.

Definitions should be tested against real situations. A definition may sound plausible yet fail to classify boundary cases or conflict with current processes.

### Step 6: Validate with Domain Authorities

Domain experts or business owners must confirm definitions and boundaries. The development team may propose clearer wording, yet should not decide business meaning based solely on variable names or database schemas.

If consensus is not yet reached, record the interpretations, proponents, evidence, and pending decision. A transparent "disputed" entry is more valuable than an entry marked approved without anyone confirming it.

### Step 7: Publish and Adopt

Place the glossary where team members can find and update it. Link glossary entries to the domain model, requirements, API docs, source code, or DSL specifications.

When naming new components, look up canonical terms first. If a new term is needed, submit an addition request rather than letting everyone invent names independently.

### Step 8: Track Changes and Review Periodically

The glossary must evolve as domain understanding evolves. Record the proposer, rationale, before-and-after content, effective date, approver, and affected assets.

Review when new workflows appear, policies change, systems integrate, the domain expands, ambiguous terms are discovered, or a new DSL release is prepared.

## 7. Term Lifecycle and Statuses

A simple status workflow might include:

~~~text
Candidate
   |
   v
Defining
   |
   v
Pending Confirmation -----> Needs Clarification
   |                              |
   v                              |
Approved <------------------------+
   |
   v
In Use
   |
   v
Deprecated / Obsolete
   |
   v
Retired
~~~

Meaning of statuses:

- **Candidate:** term recorded without a confirmed definition yet.
- **Defining:** team is clarifying concept, scope, and examples.
- **Pending confirmation:** definition drafted and awaiting authorized approval.
- **Needs clarification:** disagreements or missing evidence remain; more info required.
- **Approved:** definition accepted within the documented context.
- **In use:** term adopted in documentation, models, or the DSL.
- **Deprecated/Obsolete:** should not be used for new content, though still needed for understanding legacy docs.
- **Retired:** term no longer used in current scope; historical info kept for traceability.

Not every entry must pass through every status. One term may be approved immediately with strong evidence; another may be discarded if it was simply a misnomer. Status should reflect actual certainty and adoption state.

Do not delete obsolete entries if old docs, configurations, or DSL code may still reference them. Keep the ID and migration info to support lookup and transition.

## 8. Example Glossary for an Online Sales Domain

Suppose a team is discovering an online sales domain to design a DSL describing order processing rules. The table below illustrates part of an initial vocabulary:

| Canonical Term | Short Definition | Aliases / Names to Distinguish | Relations |
|---|---|---|---|
| Customer | Individual or organization conducting purchases in the system | Buyer | Can create Cart and Order |
| Cart | Collection of items a customer selects before submitting a purchase request | Shopping cart | Contains Cart Lines |
| Cart line | An item product and quantity inside a Cart | Cart item | References Product |
| Order | Purchase request submitted by customer and accepted by system | Purchase order; distinct from Cart | Contains Order Lines |
| Order line | A product item, quantity, and price recorded in an Order | Order item | Belongs to one Order |
| Payment transaction | Record of one collection, authorization, or refund processing attempt | Payment record | May relate to an Order |
| Order status | Value describing the current processing stage of an Order | Status | Changes via valid events or actions |
| Cancellation request | Proposal to terminate Order processing submitted by an authorized party | Cancel request | May be accepted or rejected |
| Cancel order | Action transitioning an Order to cancelled state under permitted conditions | Order cancellation | May emit Order Cancelled event |

### 8.1. Analyzing Key Boundaries

**Cart and Order:** A cart can usually be modified while the customer shops. An order is created once an acceptance condition occurs—for example, the customer submits the request and the system records it. Exact definitions must follow the organization's actual workflow.

**Order and Payment Transaction:** An order can have multiple payment attempts, a payment transaction can fail, and refunds can spawn separate transactions. Therefore, do not use "payment" as a single catch-all status covering all financial activity when the model needs to distinguish individual transactions.

**Cancellation Request and Cancel Order:** A cancellation request is a proposal needing review or processing. Cancelling an order is the action executed when conditions permit. These two concepts differ if the system supports approval, rejection, or automated cancellation handling.

### 8.2. Example Complete Glossary Entry

~~~yaml
id: ORD-001
term: Order
context: Online sales
conceptType: business-object
definition: >
  A request to purchase products submitted by a customer and accepted by
  the sales system. An order has an identifier, order lines, customer details,
  total amount, and processing status.
synonyms:
  - Purchase order
avoid:
  - Cart
examples:
  - Order ORD-2026-001 has been accepted.
counterExamples:
  - A cart a customer is still editing and has not submitted.
relations:
  - has-part: Order line
  - placed-by: Customer
status: approved
owner: Sales domain Product Owner
source: Order workflow discovery workshop
updatedAt: 2026-11-15
~~~

This is an illustrative data structure, not a mandatory YAML standard. A project may use Markdown, spreadsheets, a knowledge management system, or modeling tools, provided information is searchable, updatable, and traceable.

## 9. Using the Glossary During DSL Design

### 9.1. Translating Terms into Language Names

Once a concept is confirmed, the team can decide how to represent it in the DSL:

| Role in Domain | Possible DSL Representation |
|---|---|
| Object | Type or entity, e.g. `Order` |
| Attribute | Field, e.g. `order.total` |
| State | Enum value or condition, e.g. `order.status` |
| Event | Domain event, e.g. `OrderConfirmed` |
| Action | Command or operation, e.g. `cancel order` |
| Rule | Conditional expression and outcome, e.g. `when ... then ...` |

Specific names depend on language design, yet their meanings must match the glossary. A keyword should not carry a different meaning from what domain experts confirmed without clear justification and documentation.

### 9.2. Maintaining Consistency Between Syntax and Semantics

Suppose the glossary defines "Confirmed order" as an order that passed validation and was accepted for processing. The DSL might offer the condition:

~~~text
when order.status is CONFIRMED
then ...
~~~

The semantics of `CONFIRMED` must match that definition. If one team interprets `CONFIRMED` as "paid" while another interprets it as "accepted", the same condition can produce wrong behavior.

When a DSL uses English names while the glossary uses Vietnamese, maintain a bidirectional mapping. Translation should not rely solely on a dictionary; verify that both names represent the exact same concept in the right context.

### 9.3. Avoiding Name Overloading and Synonymous Keywords in Syntax

A glossary may store multiple aliases to assist lookup, yet a DSL should usually have one canonical name per concept within a context. Accepting every synonym as a keyword gives the language multiple ways to write the same meaning, increasing documentation and maintenance burden.

If legacy names must be supported, specify clearly whether a name is a compatibility alias, deprecated name, or scoped to one bounded context. Provide warnings or migration tools when users need to replace old names.

### 9.4. Producing Business-Meaningful Error Messages

A glossary helps error messages use concepts users understand. For example, instead of reporting "invalid object state", the tool can report "Cannot cancel a Delivered Order" if that matches the confirmed phrasing.

Messages should clearly state the concept, violated condition, and corrective direction. Names in messages must stay consistent with names in syntax and documentation.

### 9.5. Maintaining Links Between Terms and Specifications

Term IDs can be attached to DSL docs, type specs, tests, and source code. When a definition changes, the team can locate dependent components.

For instance, entry `ORD-001` can be referenced in:

- The `Order` type specification.
- Syntax docs for accessing order attributes.
- Rules for confirming and cancelling orders.
- Order state test suites.
- DSL rule-authoring guides for business specialists.

These links turn the glossary into part of the project's knowledge system rather than an isolated document.

## 10. Governance and Role Assignment

A glossary stays alive only when someone is accountable for it. Any member can propose a term, yet authority to confirm business meaning must belong to people with appropriate knowledge and mandate.

| Role | Responsibility |
|---|---|
| Domain expert | Explain concepts, provide examples, and confirm business meaning |
| Product Owner or business owner | Decide definitions and priorities when conflicts arise within their scope |
| Business Analyst | Collect terms, log sources, draft definitions, and coordinate confirmation |
| Architect or DSL designer | Ensure representations in models and language accurately reflect terms |
| Developer | Apply canonical names in code, types, APIs, and error messages |
| Tester | Use definitions and examples to construct test cases |
| Documentation maintainer | Maintain structure, change history, searchability, and publication |

In small teams, one person may hold multiple roles. What matters is separating the proposer, the content verifier, and the publication maintainer.

### 10.1. Minimal Governance Rules

A lightweight process should specify:

1. Who can propose new terms or edit definitions.
2. Which fields are mandatory.
3. Who confirms meaning per domain.
4. How disagreements and uncertain definitions are handled.
5. How versions, effective dates, and change history are recorded.
6. How users are notified when terms are renamed or retired.

Do not turn the process into heavy bureaucracy that stalls minor edits. Approval rigor should match the impact of the change.

## 11. Change Management, Versioning, and Compatibility

### 11.1. When Should an Entry Be Revised?

An entry should be reviewed when:

- Concept scope is clarified after a workshop or pilot deployment.
- Business workflows or policies change.
- A term is discovered to conflate two concepts.
- A name causes misunderstanding or is no longer accepted by users.
- A new bounded context uses the same word with a different meaning.
- The DSL needs new names, types, or states.

### 11.2. Classifying Change Severity

| Change Type | Example | Potential Impact |
|---|---|---|
| Wording refinement | Clarify phrasing without changing meaning | Low, mainly affects documentation |
| Adding examples | Add verified edge cases | Low to medium |
| Adding aliases | Record an alternative name | May affect search and input |
| Renaming canonical term | Replace existing name with new name | Affects DSL code, docs, and users |
| Changing definition | Adjust boundaries or essence of concept | May affect models, rules, and data |
| Splitting or merging concepts | Split one entry into two or merge two | Major impact on models and compatibility |
| Retiring | Term no longer used in current scope | Needs migration guidance and historical trace |

Renaming a canonical term does not necessarily mean the concept changed. Conversely, keeping the same name while changing the definition can be a major semantic change. Record these two separately.

### 11.3. Preserving History and Stable IDs

Every concept should have a stable ID for referencing. Names may change over time, yet IDs keep historical links and dependent documents intact.

When splitting one concept into two, keep the old entry in a superseded state linking to the new entries. When merging, note which entry the old entries merged into. Never reuse a retired ID for an unrelated concept.

### 11.4. Compatibility with Released DSLs

If a DSL already has users, renaming can break parsing of existing programs. The team should:

- Assess DSL expressions currently using the old name.
- Decide whether to retain a compatibility alias for a period of time.
- Mark the old name deprecated and provide replacement guidance.
- Emit warning diagnostics or provide migration tooling if appropriate.
- Specify the DSL version where the change takes effect.
- Update examples, documentation, parser, tests, and error messages.

For example, DSL version 1 accepted `buyer`, whereas version 2 standardized on `customer`. If both refer to the same concept in the same context, version 2 can temporarily accept `buyer` as a deprecated alias while warning users to switch to `customer`.

## 12. Choosing Storage and Tooling

No single tool fits every project. What matters is that the glossary is easy to find, tracks change history, has clear ownership, and links to other assets.

| Storage Approach | Best Suited When | Considerations |
|---|---|---|
| Markdown in Git | Technical teams manage via pull requests and want history | Needs structure conventions and searchability |
| Spreadsheets | Small teams need fast filtering, sorting, and co-editing | Hard to represent complex relations and definition history |
| Wiki or knowledge base | Multiple teams need lookup and doc linking | Needs ownership and update discipline |
| Modeling tools | Need to manage relationships between concepts and models | Can require setup and training effort |
| Dedicated terminology repos | Need multilingual management, approval workflows, and APIs | Evaluate integration, cost, and fit |

A small project can start with Markdown or spreadsheets. As term count and user groups grow, migrate to a knowledge repository supporting search, permissions, versioning, and linking.

### 12.1. Suggested Directory Structure

~~~text
domain-knowledge/
├── glossary/
│   ├── README.md
│   ├── sales.md
│   ├── payment.md
│   └── glossary-data.yml
├── domain-model/
│   ├── sales-context.md
│   └── payment-context.md
└── dsl/
    ├── language-reference.md
    └── migration-guide.md
~~~

This is only one way to organize. A project can place terminology alongside the domain model or manage it in a centralized documentation system. Avoid copying definitions across many places without a single source of truth, as copies gradually diverge.

## 13. Criteria for Evaluating Glossary Quality

A useful glossary can be evaluated against the following criteria:

| Criterion | Sign of Quality |
|---|---|
| Scoped | Readers know which domain or context the glossary applies to |
| Clear definitions | Cases inside and outside the concept can be determined |
| Consistent | Related terms do not contradict or overlap without explanation |
| Contextualized | Polysemous words are split or tied to bounded contexts |
| Sourced | Clear who or which document confirmed the definition |
| Owned | Someone is accountable for processing change proposals |
| Status-tracked | Distinguishes candidates, disputed entries, and approved entries |
| Versioned | Traceable who changed what and why |
| Searchable | Users can look up both canonical names and aliases |
| Adopted | Models, documents, and the DSL follow term conventions |

You can also track operational metrics such as count of unverified entries, pending change requests, duplicate terms found, and turnaround time per proposal. These metrics show whether the glossary is actively maintained or exists only on paper.

Do not measure quality solely by term count. A smaller glossary with accurate definitions used consistently is far more valuable than an exhaustive list nobody confirms.

## 14. Common Mistakes When Maintaining a Glossary

### 14.1. Collecting Words Without Verifying Meaning

A list of names does not resolve ambiguity. Each key term needs a definition, examples, and a confirmation source.

### 14.2. Forcing Every Team to Use One Word Across All Contexts

Bounded contexts may have distinct models and wordings. Align at integration boundaries while preserving local definitions when they accurately reflect a team's work.

### 14.3. Confusing Technical Names with Business Concepts

Column names, class names, or API names can reflect implementation history. Do not treat them as canonical definitions by default. Compare them with how experts describe the business and actual behavior.

### 14.4. Circular or Overly Broad Definitions

If a definition merely repeats the term being explained, readers learn nothing new. If a definition encompasses too many cases, it stops helping distinguish the concept.

### 14.5. Omitting Examples and Counterexamples

Near-synonyms are often separated clearly only through concrete scenarios. Examples and counterexamples help experts test definitions and help newcomers grasp boundaries.

### 14.6. Failing to Assign Owners

Without accountability, disputed entries linger forever and changes go unrecorded. Each domain needs someone with confirmation authority.

### 14.7. Not Retaining History and Deprecated Statuses

Deleting old names can prevent readers from understanding legacy docs, data, or DSL code. Keep historical entries and link to replacement names.

### 14.8. Disconnecting the Glossary from Daily Work

If team members do not consult or update the glossary when writing requirements, models, and code, it quickly goes stale. Integrate glossary lookup and term proposals into regular development workflows.

## 15. Example: Resolving a Terminology Disagreement

In a workshop, the sales team uses "buyer" to refer to the person creating an order. Customer support uses "customer" to refer to a profile with contact details and support history. Engineering has a single `users` table shared across buyers, staff, and administrators.

If the team immediately picks a single name "Customer", three distinct interpretations risk getting conflated. A systematic approach includes:

1. Record each usage along with its source and sample sentence.
2. Ask sales: is this object the person or organization named on the purchase order?
3. Ask support: do support profiles include contacts who have never placed an order?
4. Ask engineering: does `users` represent login identities or business objects?
5. Compare lifecycles, identifiers, attributes, and behaviors of each object.
6. Determine whether there is one shared concept or multiple linked concepts.
7. Create separate entries if boundaries differ, while describing relationships and mappings.

The outcome might be:

- **System User:** identity capable of logging in and using features.
- **Purchasing Customer:** individual or organization conducting purchasing activities in the sales domain.
- **Support Profile:** collection of information used by support to manage contacts and tickets.

These three concepts may link in certain situations, yet are not identical by default. When designing the DSL, the team must decide which rules apply to Purchasing Customer, which apply to System User, and how to represent one person holding multiple roles.

This example shows that a glossary does more than standardize spelling. It helps the team discover actual domain structure and uncover model boundaries.

## 16. Practical Checklist for an Update

When proposing a new term or revising an existing entry, the maintainer can use the following questions:

1. Which subdomain or bounded context does this term belong to?
2. What concept does the term express?
3. Is there already an existing term referring to the same concept?
4. Is there a similar-sounding word carrying a different meaning?
5. Does the definition indicate boundaries and excluded cases?
6. Are there real-world examples and counterexamples?
7. Which source confirms the content and who has approval authority?
8. Is this term an object, attribute, state, event, action, or rule?
9. Which models, docs, APIs, DSL expressions, and tests are affected?
10. Are aliases, replacement names, or a migration plan needed?
11. Have status, ID, effective date, and history been updated?
12. Can users locate and understand how to use the term after publication?

## 17. Self-Check Exercises

### Exercise 1: Write a Glossary Entry

Pick a concept in a course registration domain, such as "Student", "Class", "Session", or "Enrollment". Write a glossary entry including canonical name, definition, context, synonyms, examples, counterexamples, relationships, and confirmation source.

Then ask someone else to read the definition and classify three scenarios. If the two of you classify them differently, refine the definition to sharpen its boundaries.

### Exercise 2: Distinguish Synonyms and Polysemy

One team uses "account" to mean a login profile; another team uses "account" to mean an accounting ledger account. Determine whether this is synonymy, polysemy, or a single concept. Propose how to record two entries in the glossary and explain why.

### Exercise 3: Distinguish Actions, Events, and States

For the phrases "Confirm order", "Order confirmed", and "Order awaiting confirmation", classify which is an action, event, or state. You may need to separate the "confirmation action" from the "confirmed event" if the system records the occurrence.

### Exercise 4: Handling a Rename in a DSL

A DSL currently uses the name `buyer`, but the business team agrees on the new canonical term "Customer" and chooses the DSL identifier `customer`. Create a plan to update the glossary, documentation, parser, examples, tests, and users holding legacy expressions. Decide whether to keep `buyer` as a compatibility alias for one release.

### Exercise 5: Finding Boundaries Across Contexts

In a hypothetical hospital system, the word "patient" appears across intake, clinical examination, billing, and post-visit care. Examine whether each context needs the same definition or distinct concepts such as "visitor", "medical record", and "payer". State how the glossary records those boundaries and mappings.

## Conclusion

Maintaining a glossary is an ongoing activity in domain discovery. The glossary records concepts, canonical names, definitions, contexts, examples, relationships, sources, and statuses so stakeholders share a common understanding. Managing synonyms, polysemy, conceptual boundaries, and change history clarifies the domain model. During DSL design, the glossary becomes the basis for naming types, fields, states, events, actions, and error messages. A glossary delivers real value when verified by domain-knowledgeable people, assigned clear ownership, updated alongside changes, and actively used across documentation, models, source code, and the language itself.
