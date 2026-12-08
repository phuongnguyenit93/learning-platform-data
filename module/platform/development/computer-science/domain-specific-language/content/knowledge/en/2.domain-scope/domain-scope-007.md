# Domain Terminology

## What Is Domain Terminology?

A domain is the scope of knowledge and activities that a software system needs to support. A domain can be e-commerce, banking, logistics, hospital management, software construction, or a narrower technical field. Each domain has its own objects, activities, states, rules, and ways of naming things.

**Domain terms** are the words and phrases that practitioners in a domain use to name those concepts. In e-commerce, terms may include *customer*, *shopping cart*, *order*, *line item*, *payment*, *refund*, and *shipping*. In logistics, users may talk about *trip*, *pickup point*, *delivery point*, *payload*, *route*, and *handover receipt*.

Domain terms carry business meaning. For instance, the word "order" is not merely an object with an identifier in a program. It is also tied to rules regarding the buyer, items, quantities, pricing, status, payment, cancellation, and delivery. To model a domain accurately, designers must understand the meaning and relationships of terms rather than merely picking readable variable names.

In designing a Domain-Specific Language (DSL), domain terminology is the foundation for building the language's vocabulary. A good DSL allows users to express problems using words they already understand and use in their work. Therefore, collecting, defining, and aligning terminology is a vital part of the DSL design process.

## Distinguishing Domain Terms from DSL Keywords and Syntax

These three concepts are related but not identical:

| Concept | Meaning | Example in a hypothetical order DSL |
|---|---|---|
| Domain term | Word naming a business concept, activity, or rule | `customer`, `order`, `shipment`, `refund` |
| DSL keyword | Word reserved by the language to form structure or specify operations | `CREATE`, `WHEN`, `THEN`, `WHERE` |
| Syntax | Rules for combining keywords, domain names, operators, and values into valid expressions | `WHEN order.status IS "PAID" THEN shipment.create()` |

A domain term can be used as an identifier in a DSL, though it does not necessarily have to be a keyword. For example, `order` can be the name of a domain object type; `WHEN` is a control-structure keyword; the dot `.` and the `IS` operator help form the syntax. Separating these concepts helps designers distinguish which parts reflect business meaning and which parts serve only for writing, parsing, or executing programs.

Semantics must also be distinguished from syntax. Syntax determines which expressions are structurally well-formed; semantics determines what an expression means and whether it is valid in the domain. For example, `refund.create(order)` may be syntactically valid yet business-invalid if the order has not been paid or has already been fully refunded. The DSL's checker must understand this rule to catch errors early.

## Common Categories of Terms in a Domain

Domain terminology does not consist solely of nouns. When surveying a field, record multiple parts of speech because each represents a different aspect of the model.

### Objects and Concepts

Nouns typically name objects or concepts the system needs to manage, such as `Customer`, `Order`, `Product`, `Invoice`, or `Shipment`. Some concepts have their own lifecycle and identity; others only represent values or properties.

In object-oriented modeling or domain design, classifications such as the following appear:

- **Entity:** an object with a stable identity in the domain, such as a customer or an order. Its attributes may change over its lifecycle while remaining the same entity.
- **Value object:** a concept defined by its value, such as a delivery address, time interval, or monetary amount. Two objects with the same value according to domain rules can be considered equivalent.
- **Collection or group:** a set of objects considered together, such as line items in an order or the list of delivery stops on a trip.

These classifications are helpful when building a domain model, though not every DSL has to represent them with classes or data types bearing the same names. What matters is understanding what each term represents and which operations make sense on it.

### Activities and Actions

Verbs usually express actions performed by users or the system, such as `placeOrder`, `cancelOrder`, `capturePayment`, `dispatchShipment`, or `issueRefund`. Verbs must be defined precisely because near-synonyms may denote distinct actions.

For example, *placing an order* is the action of creating a purchase request; *confirming an order* may be the step of validating and accepting the request; *paying* is the process of settling a monetary obligation; *recording a payment* may simply mean storing the result from a payment gateway. If these words are used interchangeably, the DSL risks producing incorrect behavior.

### States and Lifecycles

Adjectives or phrases describing states typically indicate what stage an object is in, such as `DRAFT`, `PENDING_PAYMENT`, `PAID`, `CANCELLED`, or `SHIPPED`. States usually have transition relationships: an order in draft state can be submitted, whereas a delivered order may not be cancelable under the same rules.

When defining state terms, clarify:

- Conditions for an object to enter that state.
- Which actions are allowed or prohibited in that state.
- Which states can be transitioned to next.
- Which events or actors trigger state changes.

Do not merely list state names while omitting their meaning and state transition rules.

### Attributes, Units, and Limits

Some terms describe attributes of objects, such as `quantity`, `unitPrice`, `weight`, `currency`, `deliveryDate`, or `capacity`. Definitions must specify data type, unit of measurement, value range, and how invalid values are handled.

For example, `weight` could be interpreted as grams, kilograms, or pounds. `amount` could mean pre-tax amount, post-tax amount, or paid amount. Without specifying clearly, the same DSL expression could be interpreted differently across teams or systems.

### Roles and Actors

Terms such as `buyer`, `seller`, `approver`, `operator`, or `carrier` denote roles of people or systems participating in a workflow. One person may hold multiple roles in different contexts. Role definitions must clarify permissions, responsibilities, and related scopes of action.

### Business Rules and Conditions

Phrases such as *valid order*, *priority customer*, *free shipping*, or *credit limit* are often shorthand names for a set of rules. For example, "priority customer" could be based on membership tier, revenue over a time period, or a customer care decision. When using such phrases in a DSL, describe the determining criteria rather than leaving meaning to reader guesswork.

## Building a Domain Glossary

A glossary is where agreed-upon names and meanings of concepts are recorded. It can be a standalone document, part of the DSL specification, or structured data used inside development tools.

A glossary entry should contain information appropriate to the domain and project scale:

| Information field | Content to record |
|---|---|
| Standard term | Name agreed upon for use in documentation and the DSL |
| Definition | Exact meaning within the scope of the domain under consideration |
| Concept kind | Object, action, state, attribute, role, or rule |
| Related terms | Concepts directly related to this term |
| Synonyms or legacy names | Alternative names to recognize and rules for mapping to the standard name |
| Examples and counterexamples | Cases illustrating correct and incorrect usage of the term |
| Constraints | Conditions, units, value ranges, or related rules |
| Confirmation source | Business role or document confirming the definition |

Condensed example for the e-commerce domain:

| Standard term | Definition in the domain | Relationships or notes |
|---|---|---|
| Customer (`Customer`) | Entity that creates and manages purchase requests | Can own multiple orders |
| Order (`Order`) | Customer's request to purchase one or more products | Has status, line items, and payment details |
| Line item (`OrderLine`) | A product entry along with quantity in an order | Belongs to one order; quantity must satisfy domain rules |
| Payment (`Payment`) | Transaction used to settle an order obligation | Has amount, method, and processing status |
| Refund (`Refund`) | Transaction returning part or all of a collected amount | Must reference the related payment or order |
| Shipment (`Shipment`) | Information about delivering goods to the destination address | May relate to one or multiple line items depending on fulfillment model |

Definitions in the table are examples only. Each organization must confirm terms based on its actual workflows and policies. For instance, one business may call a purchase request a "purchase order" before acceptance, while another uses "order" only after confirmation. That difference directly affects the states and actions the DSL needs to support.

## Detecting and Resolving Terminology Ambiguity

A single word in natural language can carry multiple meanings. Conversely, a single concept can be called by several different words. This is a common source of confusion when turning business language into DSL vocabulary.

### One Word with Multiple Meanings

For example, the word "account" might mean a login account, a customer account, or a ledger account. If a DSL uses `account` without specifying context, expressions can become hard to understand or lead to accessing the wrong type of data.

This can be resolved by:

- Using more specific names such as `UserAccount`, `CustomerAccount`, and `LedgerAccount`.
- Placing terms in clear context, such as `customer.account` and `ledger.account`.
- Defining each meaning separately in the glossary and stating its scope of use.

### One Concept with Multiple Names

Teams may call the same concept "buyer," "purchaser," or "customer." Determine whether those words are truly synonymous in the domain or merely near-synonyms. If they are one concept, choose a standard name for the DSL and record the others to support documentation, data migration, or backward compatibility with legacy systems.

### Similar Words with Different Rules

"Cancel order" and "reject order" may produce similar results in a UI, yet the acting party and business consequences can differ. A buyer can cancel their own request; a seller can reject an unaccepted request. Merging both into `cancel` can cause the system to lose important information about responsibility and processing history.

### Context-Dependent Terms

A term can have different meanings across departments or business scopes. For example, "active customer" in sales might mean someone with a recent transaction, whereas in an authentication system it might mean an account that is not locked. Specify the applicable context, criteria, and owner responsible for confirming the definition.

## Terminology and Domain Boundaries

Not every term has a single definition across an entire organization. When multiple business groups use the same word with different meanings, forcing them to share one definition can make the model inaccurate.

In Domain-Driven Design (DDD), a **bounded context** is a boundary within which a model and terminology usage are consistent. For example, the word "product" in a merchandise catalog may emphasize name, description, and display attributes; in warehousing, the model may care about SKU, dimensions, and weight; in accounting, the focus may be valuation and tax treatment.

Contexts can exchange data with one another, yet one should not assume that identical names imply identical models. When a DSL serves a specific context, its vocabulary should faithfully reflect that context. If a DSL bridges multiple contexts, clearly define how terms are mapped and meanings translated between them.

Conceptual diagram:

```text
Sales Context                     Warehouse Context
------------------                -----------------
Product                           StockItem
  - display name                    - SKU
  - selling price                   - storage location
  - description                     - stock quantity
       |                                  |
       +------ product code / mapping ----+
```

In the example, `Product` and `StockItem` may refer to the same physical item yet serve different models and rules. The mapping between them must be explicitly defined rather than merely renaming the two objects to match.

## From Domain Terminology to Models and DSL Expressions

Collecting words is only the first step. To build a DSL that can be parsed and executed, establish the links among terms, data structures, actions, and rules.

An execution process can include:

1. **Collect real usage:** interview experts, observe workflows, and read forms, reports, contracts, and documents currently in use.
2. **Record definitions and contexts:** for each word, ask which object it denotes, who uses it, when it is used, and whether it ever carries another meaning.
3. **Group related terms:** identify objects, attributes, actions, states, roles, and rules; clarify relationships among them.
4. **Spot ambiguities:** record synonyms, homonyms, abbreviations, and differences across teams.
5. **Align on standard names:** together with domain experts, choose names that are understandable, sufficiently specific, and stable within the defined scope.
6. **Translate into a model:** define corresponding data types, relationships, operations, states, and validity conditions.
7. **Trial DSL expressions:** write representative expressions for normal tasks and edge cases, then ask domain users to read and confirm them.
8. **Maintain the glossary:** track owners, change history, deprecated terms, and the impact of every rename or semantic shift.

For example, after aligning on the terms "order," "payment," and "refund," a hypothetical DSL might express:

```text
WHEN order.status IS "CONFIRMED"
  AND payment.status IS "CAPTURED"
THEN refund.create(
  order = order,
  amount = 500000,
  reason = "DAMAGED_ITEM"
)
```

The snippet only illustrates using terminology. A real DSL must still specify what `CAPTURED` means, whether refund amount can exceed collected amount, where currency is defined, and who has permission to create refund requests. These details belong to domain semantics and rules.

## Principles for Naming Terms in a DSL

Names in a DSL should be close to domain users' language while remaining clear enough for tooling to process consistently. Useful principles include:

- **Prefer words already used in work:** familiar names help users read and verify expressions more easily. Avoid inventing technical jargon when the domain already has clear terms.
- **One standard name per concept within a context:** avoid letting the same concept appear under multiple names in the DSL. Aliases can be kept in a translation layer if compatibility is needed.
- **Names must distinguish closely related concepts:** if "user" and "customer" have different roles, do not name both `user`.
- **Reflect the right kind of meaning:** action names should be verbs; object names should be nouns; states should express a testable condition.
- **Avoid overly broad or implementation-tied names:** words like `data`, `item`, or `process` rarely carry enough information without specific context.
- **Establish consistent formatting conventions:** standardize capitalization, hyphens/underscores, singular/plural forms, and abbreviation conventions.
- **Consider language and localization:** if users work in Vietnamese while the source code uses English, clearly define display names, DSL names, and mapping rules; do not let the two sets of terms diverge.
- **Test readability as a sentence:** try reading expressions as business requirements. If domain users misread them, names or structure need adjustment.

Clear names still require exact definitions. A familiar-sounding term does not guarantee everyone understands it the same way; the glossary and usage examples serve as the shared reference.

## Maintaining Terminology as the Domain Changes

Business domains do not stand still. New products, new regulations, new processes, or system mergers can introduce new concepts and alter the meaning of old ones. Because a DSL rests on domain vocabulary, these changes must be managed deliberately.

When changing a term, determine whether it is:

- **Rename:** concept and rules remain unchanged, only the name changes. The old name may be supported temporarily alongside migration guidance.
- **Split concept:** an old term is divided into multiple more specific concepts. Define how legacy data and expressions map to the new concepts.
- **Merge concepts:** multiple terms are recognized as the same concept in a new context. Verify whether the old rules are truly equivalent.
- **Definition change:** the name remains unchanged while conditions or meaning change. This is usually a high-impact change because old expressions may remain syntactically valid while producing different results.
- **Deprecation/removal:** a concept is no longer used. Determine the end-of-support timeline and how legacy documents or configurations are handled.

Versioning the glossary, DSL specification, and execution engine helps the team know under which rule set an expression is interpreted. For changes affecting business outcomes, provide migration documentation and test existing use cases.

## Conclusion

Domain terminology is the vocabulary reflecting how a field names its objects, activities, states, attributes, roles, and rules. In a DSL, these terms form a language layer close to users' real work. They are effective only when clearly defined, placed within proper context boundaries, distinguished from keywords and syntax, and maintained as the business evolves.

A good glossary enables domain experts and developers to share a unified understanding of every concept. From that foundation, the team can construct the DSL model, syntax, and semantics so expressions are both readable to humans and precise enough for tools to validate and execute.
