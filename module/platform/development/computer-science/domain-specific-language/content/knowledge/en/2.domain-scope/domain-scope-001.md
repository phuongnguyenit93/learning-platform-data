# Defining the Business Domain

## 1. What Is a Business Domain?

A business domain is the scope of knowledge, activities, goals, and rules that an organization or group of people needs to understand and operate in order to produce a specific business outcome. The business domain describes **the problem the organization is solving**, how the organization makes decisions, and the concepts that people in the field use to communicate with one another.

For example, in a retail business, one might identify domains such as sales, promotion management, inventory management, payments, shipping, and customer care. Each domain has its own goals, terminology, processes, and rules. Domains can coordinate with one another, but they do not necessarily share the entire understanding of data or state.

A business domain is not merely a list of software features. For instance, "add product to cart" is a feature; "online sales" is an activity or process; whereas "order management" can be a business domain with its own concepts, lifecycle, and rules. When defining a domain, it is necessary to understand the business reasons why features exist and the relationships among them.

A domain can be described using the following components:

- **Goals:** the outcomes or value that the domain needs to produce.
- **Actors:** people, groups, or systems that participate and hold responsibility.
- **Activities:** work performed to achieve the goals.
- **Concepts and terminology:** objects, states, events, and actions that carry meaning in the field.
- **Rules and constraints:** conditions that determine whether an activity is valid or not.
- **Events:** things that have happened and can change state or trigger subsequent work.
- **Boundaries:** the portion of responsibility belonging to the domain and the portion delegated to other domains.

These components help turn fragmented knowledge into a model that can be discussed, verified, and subsequently represented in software or a specialized language.

## 2. Why Define the Domain Before Designing a DSL?

A Domain-Specific Language (DSL) is designed to express a set of problems belonging to a defined domain. A DSL can provide syntax close to how domain experts think, while also enforcing rules so that descriptions are validated and executed consistently.

If the domain has not yet been defined, the development team easily starts from technical structures such as database tables, classes, APIs, or statements. The result may be a language with its own distinct form that does not accurately reflect how users work. Conversely, when the domain is understood, the team can determine:

1. **Who will write or read the DSL:** domain experts, operations specialists, analysts, or programmers.
2. **What problems need to be expressed:** rules, policies, processes, configurations, or descriptions of a type of resource.
3. **Which terms need to appear in the syntax:** words that have stable meaning to users.
4. **Which rules need to be checked:** validity conditions, limits, precedence order, and conflict cases.
5. **What effect a DSL description has:** generating configurations, evaluating conditions, producing a plan, or driving a process.

Defining the domain also helps keep the DSL sufficiently focused. A DSL that tries to express every activity of an entire enterprise often becomes difficult to learn, difficult to validate, and difficult to change. A DSL that is too narrow may only replace a few lines of configuration without delivering significant benefit.

Not every business domain needs a DSL. A DSL is more suitable when a group of people frequently has to describe recurring rules or structures, the concepts are relatively stable, and expressing them in a general-purpose language or plain configuration causes difficulties. If the work happens only once, rules change constantly, or users need arbitrary programming capabilities, a conventional tool may be more appropriate.

## 3. Distinguishing Related Concepts

The terms below are related to one another, but they are not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Business area / Industry | Broad scope of an organization's or industry's operations | Retail |
| Business domain | Group of knowledge and responsibilities centered around a business goal | Promotion management |
| Subdomain | A part with a distinct goal or specialty within a larger domain | Computing eligibility for applying offers |
| Bounded context | Boundary within which a model and terminology have a consistent meaning | Promotion management context |
| Business process | Sequence of activities to produce an outcome | Receiving, reviewing, and activating a campaign |
| Software module or service | Way of organizing a technical solution | Promotion service |
| DSL | Language used to describe problems or rules within a specific scope | Language for declaring promotion conditions and benefits |

A business domain can be implemented by multiple modules or services. Conversely, a technical module sometimes supports multiple domains. Therefore, one should not mechanically use package names, database tables, microservices, or organizational departments as domain boundaries.

In Domain-Driven Design (DDD) thinking, special attention should be paid to two concepts:

- **Subdomain:** a way of dividing a business area into smaller parts to understand the goal and importance of each part. DDD typically distinguishes core domains, supporting domains, and generic domains.
- **Bounded context:** a boundary within which a domain model, terminology, and rules have a unified meaning. The same word may carry different meanings in two contexts.

Classifying subdomains helps decide where to invest expertise and development capacity. Identifying bounded contexts helps prevent a term or model from being used with multiple incompatible meanings. These two perspectives support domain definition, but they do not replace understanding actual operations.

## 4. Process for Defining a Business Domain

### Step 1: Start from Goals and Problems

Write a short sentence describing the outcome the organization wants to achieve. The statement should speak about business value, not technology names or UI features.

Examples:

- Unclear: "Build a discount code entry screen."
- Clearer: "Enable the business to define and apply promotion policies to the right audience, within the right timeframe, and according to published conditions."

Next, identify current problems: which tasks are time-consuming, which decisions frequently cause confusion, and which rules are currently handled manually or have multiple interpretations. This helps distinguish real needs from a pre-proposed solution.

### Step 2: Identify Stakeholders and Knowledge Holders

List the people who participate, decision makers, outcome recipients, and systems that exchange data with the domain. This may include:

- People who directly perform the work.
- Policy owners or those responsible for approval.
- Support, control, or audit departments.
- Affected customers or partners.
- External systems that provide data or receive results.

One should not interview only managers or ask only the technical team. People performing the work often know exceptions and practical operations; managers understand goals, authority, and policies; the technical team understands integration constraints. These perspectives must be cross-checked.

### Step 3: Observe Work and Describe Scenarios

Select a number of typical scenarios, then describe them from when work begins until an outcome is produced. For each scenario, record:

1. What triggers the work?
2. Who or which system performs each action?
3. What information is used?
4. Under what conditions are decisions made?
5. What state or data changes?
6. Who receives the outcome?
7. What happens when data is missing, conditions are not met, or an exception occurs?

It is important to examine success cases as well as rejected, canceled, modified, and reprocessed cases. Exception cases often reveal responsibility boundaries more clearly than ideal scenarios.

A useful technique is Event Storming: bringing together people who understand the business and developers to jointly record events that have occurred, commands or requests leading to events, rules, actors, and related systems. This activity helps uncover differing interpretations and handoff points between groups.

### Step 4: Collect the Language of the Domain

Record the nouns, verbs, states, and phrases that people in the field actually use. Do not rush to replace them with class names or database column names.

For each term, clarify:

- A definition agreed upon by stakeholders.
- Concrete examples and cases that do not count as examples.
- Attributes or information that give the concept meaning.
- Valid states and transitions.
- Near-synonyms or easily confused terms.
- Contexts in which the term is used.

For example, "campaign", "promo code", "eligibility condition", and "benefit" may be distinct concepts. One should not use the word "promotion" for all of them if users need to distinguish them when creating or checking policies.

The output of this step is a business glossary. The glossary should be confirmed by domain experts and updated as the model changes.

### Step 5: Identify Rules, Invariants, and Decisions

Business rules describe conditions or policies governing operations. Turn general statements into verifiable assertions.

Examples:

- Vague: "Promotions are for loyal customers."
- Specific: "Only customers with Gold membership tier or higher are eligible."

For each rule, identify the owner, input data, timing of application, exceptions, and how to handle cases where multiple rules take effect simultaneously.

Distinguish between:

- **Business rule:** a policy established by the organization that can change according to business decisions.
- **Invariant:** a condition that must always hold true so the model does not enter an invalid state.
- **Technical constraint:** a limitation created by the platform, protocol, or implementation approach.

For example, "each promo code can only be redeemed once per order" can be a business rule. "Total amount after discount cannot be negative" can be a calculation invariant. "Code name is at most 64 characters" can be a system constraint. It is necessary to know the origin of each condition to determine who has the authority to change it.

### Step 6: Define In-Domain and Out-of-Domain Boundaries

Domain boundaries indicate how far the domain's responsibility extends. Create two lists:

- **In scope:** decisions, data, processes, and rules owned by the domain.
- **Out of scope:** activities belonging to other domains, even if they exchange data or affect the outcome.

The following questions can be used:

- What inputs does the domain receive and what outputs does it produce?
- Who bears final responsibility when the result is wrong?
- Which states does the domain have authority to decide?
- Which data serves as the authoritative source?
- When a rule changes, which team must approve it?
- Where are the handoff points with other domains?

A good boundary keeps related rules close together while clarifying dependencies on other domains. There is no need to split every function into a separate domain; splitting should only happen when there are significant differences in goals, terminology, rules, ownership, or pace of change.

### Step 7: Partition Subdomains and Identify Contexts

If the scope is too broad, divide it into subdomains based on capabilities or business goals. In DDD, one can consider:

- **Core domain:** capabilities that create competitive advantage or critical differentiating value for the organization.
- **Supporting domain:** capabilities necessary to operate, though not a primary competitive advantage.
- **Generic domain:** common problems that can be solved using standard solutions or off-the-shelf services.

Next, identify bounded contexts. Pay attention to where terms change meaning, rules differ, or data ownership shifts to another team. If two teams use the same word with different definitions and lifecycles, record both interpretations rather than forcing them into a single shared model.

Contexts can communicate through explicit contracts, such as events, APIs, or messages. Contracts must clearly specify the meaning of data and the responsibilities of sender and receiver.

### Step 8: Validate Boundaries with Real-World Scenarios

Bring the domain model back to people who understand the business for review. Select normal cases, exceptions, and policy changes. Ask whether the model expresses actual decisions, whether any term is misused, or whether any responsibility lacks an owner.

If a rule must be explained with many unrelated exceptions, the domain may be merging different contexts. If a simple scenario has to cross too many domains without a clear business reason, boundaries may be sliced too finely.

## 5. Example: Defining the Promotion Management Domain

Suppose a retail enterprise wants to standardize how promotions are created and applied. Initially, the request was described as "build a screen to create discount codes." After talking with marketing, sales, and operations, the development team realizes the problem is broader: policies are stored in multiple places, eligibility conditions are inconsistent, and staff find it difficult to explain why an order did or did not receive an offer.

### 5.1 Goals and Actors

**Goal:** enable the business to define, validate, and apply promotion policies according to explainable conditions.

Main actors:

- Marketing staff who create campaigns and define target audiences.
- Managers who approve policies.
- Sales systems that request condition evaluation for a cart or order.
- Support staff who look up why an offer was applied or rejected.

### 5.2 Initial Terminology

| Term | Interpretation in the domain |
|---|---|
| Campaign | Promotional activity with a defined goal and timeframe |
| Eligibility condition | Criteria that must be satisfied to receive an offer |
| Benefit | Promotional value that the customer receives |
| Promo code | Code provided by the customer to request application of a policy |
| Precedence order | Way of choosing when multiple policies match simultaneously |
| Offer stacking | Rule specifying whether an offer can be applied together with other offers |

These definitions are an initial draft. The team must confirm them with policy owners and add concrete examples before using them as the official vocabulary of the DSL.

### 5.3 Scope of Responsibilities

| Belongs to promotion management domain | Belongs to other collaborating domains |
|---|---|
| Defining campaigns and validity periods | Customer profile management |
| Declaring eligibility conditions | Product catalog management |
| Declaring benefits and offer limits | Order management |
| Determining precedence order and stackability | Payment and settlement |
| Evaluating policies and returning reasons | Inventory management and shipping |

The promotion domain may need membership tier, product, and cart value information, but that does not mean it owns the entire customer profile, product catalog, or order lifecycle. Collaborating domains supply data through agreed interfaces or contracts.

### 5.4 Rules Needing Clarification

Before designing syntax, the team needs to answer questions such as:

- In which time zone are start and end times calculated?
- Is the order value condition evaluated before or after applying offers?
- Can one customer use the same code multiple times?
- If two offers are both valid, in what order are they prioritized?
- Does a percentage discount have a maximum discount cap?
- If membership tier data is unavailable, does the system reject or request a retry lookup?
- Can users view the reason for ineligibility?

These questions determine the model and semantics of the DSL. If answers are not yet available, record them as pending business decisions rather than inventing rules in source code.

### 5.5 From Domain Model to an Illustrative DSL

Once terminology and rules have been confirmed, the team can try a declarative syntax:

~~~text
khuyen_mai "Thanh vien Vang"
  hieu_luc tu "2026-12-01" den "2026-12-31"
  ap_dung_khi:
    hang_thanh_vien >= "VANG"
    va gia_tri_gio_hang >= 2000000
  quyen_loi:
    giam_phan_tram 10
    toi_da 300000
  uu_tien 20
  khong_ket_hop_voi "Giam gia don hang"
~~~

This is only an example to illustrate using business vocabulary in a DSL, not a complete syntax. A real design must also define data types, currency units, how membership tiers are compared, time zones, boundary date handling, stacking rules, and error messages.

What matters is that every syntactic element has a clear business meaning:

- The promotion name identifies the declared policy.
- The validity period limits the timeframe during which it can apply.
- The conditions determine eligible customers or transactions.
- The benefit describes the outcome when conditions are satisfied.
- Precedence order and stacking rules resolve conflicts among multiple policies.

The example shows that defining the domain helps select the right concepts for the DSL. If the team has not agreed on how "cart value" is computed, putting that field name into the syntax merely hides an unresolved business decision.

## 6. Signs of Unreasonable Domain Boundaries

### Scope Too Broad

- One domain contains multiple loosely related goals.
- The same terms are explained differently by different groups.
- Changing one policy forces edits to many unrelated parts.
- A DSL needs too many keywords or exceptions to cover every task.

Remedy: split by goals, decision-making authority, lifecycle, or language model; then define contracts between parts.

### Scope Too Narrow

- A domain contains only a single operation without independent rules or responsibilities.
- Small domains must call one another constantly to complete a single business decision.
- Boundaries were created solely due to package structure or deployment teams.

Remedy: consider merging parts that share the same goal, the same language, and the same rule owner. Do not create boundaries just to hit a desired number of modules or services.

### Model Reflects Only the Current System

- Database field names are used as business terms even though users do not understand them.
- Processes are described in terms of screens or APIs instead of actual work.
- Rules sitting in source code are assumed to be the right policy without asking the owner.

Remedy: return to real scenarios, policy documents, and responsible people. The current system is one reference source, not the final definition of the domain.

## 7. When Is a Domain Suitable for Building a DSL?

After defining the domain and boundaries, evaluate the need for a DSL against these criteria:

| Criterion | Indicator of suitability |
|---|---|
| Repetitive work | Many rules or descriptions of the same form are created and updated frequently |
| Stable vocabulary | Experts can agree on concepts and naming |
| Clear users | It is clear who creates, reviews, approves, or operates the descriptions |
| Verifiable rules | Invalid structure, contradictory conditions, or invalid values can be detected |
| Benefit of declarative expression | Users describe what they want to achieve instead of writing the entire algorithm themselves |
| Deterministic execution | Each valid description can be interpreted or executed with clear semantics |

If these criteria are not yet met, continue clarifying the model and rules before investing in a parser or syntax. One can start with forms, rule tables, or a structured description to validate the need.

## 8. Expected Outputs After Defining the Domain

A useful domain-definition result should be clear enough for both business people and developers to use together. One can compile a domain profile with the following sections:

| Component | Content to record |
|---|---|
| Domain name | Short name reflecting the business goal |
| Goal | Value or outcome the domain is responsible for producing |
| In scope | Activities and decisions belonging to the domain |
| Out of scope | Responsibilities belonging to other domains or systems |
| Actors | Users, groups, systems, and policy owners |
| Main scenarios | Typical workflows and exception flows |
| Terminology | Vocabulary, definitions, examples, and usage |
| Rules | Conditions, invariants, limits, and exceptions |
| Events | Things that have happened and affect the domain |
| Context boundaries | Differing interpretations and handoff points |
| Data and contracts | Inputs, outputs, authoritative sources, and integration interfaces |
| DSL needs | DSL users, description types, benefits, and expressive scope |
| Open issues | Decisions awaiting confirmation from domain experts |

This profile is not a static document. When processes, policies, or organizational structure change, update the model and revisit boundaries. A well-defined domain is the foundation for building the vocabulary, syntax, semantics, validators, and execution mechanism of a DSL.

## 9. Self-Check Questions

1. Why is "a screen for creating discount codes" not sufficient to define a business domain?
2. Distinguish between a business domain, a subdomain, and a bounded context.
3. Why should microservice structure or organizational departments not automatically be used as domain boundaries?
4. List three types of information that should be collected when observing a business scenario.
5. Distinguish between business rules, invariants, and technical constraints.
6. For the promotion management domain, do customer and order data necessarily belong under this domain's ownership? Explain.
7. Give signs that indicate a domain's scope is too broad or too narrow.
8. What conditions make a domain a suitable candidate for building a DSL?

When answering, use examples and clearly indicate who owns the rules. If the owner, terminology, or exception handling cannot be identified, the domain model still needs clarification before moving to technical design.
