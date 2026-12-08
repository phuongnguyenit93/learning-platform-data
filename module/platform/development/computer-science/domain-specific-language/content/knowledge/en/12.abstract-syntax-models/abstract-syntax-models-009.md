# Schema Evolution in Abstract Models

A Domain-Specific Language (DSL) typically represents programs or rules using a structured model. After parsing, DSL text can be transformed into an Abstract Syntax Tree (AST), domain model, intermediate representation (IR), or a document that can be persisted and exchanged between components. A schema describes the structure of those models: what kinds of elements exist, what attributes each element has, what their data types are, how relationships among elements are organized, and what constraints must be satisfied.

Over time, the DSL and problem domain evolve. A new node kind may be added to the AST; an attribute may be renamed; a previously optional field may become required; a data type may be replaced by a richer structure. These changes are collectively known as **schema evolution**.

Schema evolution enables the abstract model to meet new requirements while still managing programs, configurations, and data created under earlier versions. This work must consider structure, semantics, compatibility, data conversion, and deployment rollout. A new schema can be structurally valid yet alter the meaning of old rules, so it is not enough to check only whether a document parses.

## 1. What Is a Schema in an Abstract Model?

### 1.1. A Schema Describes Model Structure

A schema is a set of rules describing the shape and constraints of structured data. In a DSL, a schema can define:

- Permitted node kinds or entity types.
- Fields and data types for each kind.
- Required fields, optional fields, and default values.
- Parent-child relationships, references, and element lists.
- Valid enum values or choice sets.
- Domain constraints and consistency rules.
- The structural version to which a document conforms.

For example, a simple rule schema might describe a `Rule` node containing name, condition, and actions:

~~~text
Rule
  name: String
  condition: Expression
  actions: List<Action>
~~~

A document conforming to this schema can be stored as JSON, YAML, Java objects, or an in-memory AST. Storage format and schema are related, but not the same concept: JSON is a data representation format, whereas the schema specifies which JSON data is accepted and what it means.

### 1.2. Schemas of the AST and Domain Model

In a DSL architecture, multiple schemas can exist across different layers:

| Model layer | What the schema describes | Example |
|---|---|---|
| Abstract syntax (AST) | Nodes and relationships reflecting program structure | `BinaryExpression`, `FunctionCall`, `RuleDeclaration` |
| Domain model | Business entities and concepts | `Order`, `Customer`, `DiscountPolicy` |
| Intermediate representation (IR) | Normalized structure for analysis, optimization, or execution | `Compare`, `And`, `InvokeFunction` |
| Interchange or persistence document | Data layout written to files, databases, or APIs | JSON document with `schemaVersion` |

A change in the AST schema does not necessarily force a change in the storage schema. A parser can normalize multiple syntactic forms into the same canonical AST. Likewise, an IR schema can evolve to support optimizations without forcing users to rewrite DSL code.

What matters is identifying clearly which schema is evolving and which components depend on it.

### 1.3. Distinguishing Schema, Data, and Semantics

These three layers should be examined separately:

- **Schema** defines structure and constraints: a `Rule` node has a `condition` field of type `Expression`.
- **Data** is a concrete instance: the `WeekendDiscount` rule with a condition checking whether the customer belongs to tier `GOLD`.
- **Semantics** defines meaning and behavior: how the condition is evaluated and when the action applies.

For example, changing `discountRate` from integer to decimal is a structural change. Changing how `10` is interpreted from "10 percent" to "a factor of 10" is a semantic change. Both can occur together, but they must be managed explicitly.

## 2. Why Must Schemas Evolve?

### 2.1. The Domain Model Changes

As domain understanding deepens, the initial model may miss concepts or conflate distinct ones. For example, a promotion rule initially had a single `discount` field. Later, the business needs to distinguish percentage discounts, fixed-amount discounts, and free shipping.

The schema must be extended to describe distinct benefit types with appropriate fields and validation rules.

### 2.2. The DSL Gains New Capabilities

A DSL may add new constructs such as condition groups, loops, domain-type references, or audit metadata. The AST and IR need corresponding nodes to represent those capabilities.

### 2.3. Integration with Other Systems

An initial model may only serve a single application. Once it must be exchanged over APIs, stored in repositories, or read by multiple services, the schema needs well-defined data types, identifiers, versions, and compatibility rules.

### 2.4. Fixing Model Flaws

Some fields may have unclear names, overly generic data types, or fail to express domain constraints. Schema evolution corrects those limitations, though it requires a migration path so legacy data continues to be processed accurately.

### 2.5. Supporting Long Document Lifecycles

DSL rules can remain stored for years while parsers, runtimes, and applications upgrade many times. The schema needs a way to identify versions and transform legacy documents into the current model.

## 3. Common Types of Schema Changes

### 3.1. Adding an Optional Field

Suppose the old schema is:

~~~json
{
  "type": "Rule",
  "name": "WeekendDiscount",
  "condition": { "type": "Equals", "left": "day", "right": "Saturday" }
}
~~~

The new version adds an optional `description` field:

~~~json
{
  "type": "Rule",
  "name": "WeekendDiscount",
  "description": "Weekend promotion",
  "condition": { "type": "Equals", "left": "day", "right": "Saturday" }
}
~~~

If older readers ignore unknown fields, newer documents can still be read. If older readers reject unknown fields, this change can break backward compatibility.

Adding an optional field is usually lower risk than adding a required field, yet you still must specify how old and new readers handle it.

### 3.2. Adding a Required Field

If the new version requires `priority`, old documents lacking this field become invalid under the new schema.

Choose a transition approach:

- Assign a business-meaningful default value.
- Derive the value from existing data.
- Place the document into a state requiring user completion.
- Keep supporting the old schema during a transition period.

Do not invent a default value arbitrarily if it affects execution order or business outcomes without domain approval.

### 3.3. Renaming a Field

Renaming `discount` to `discountPolicy` can cause new parsers or readers not to recognize old documents.

During a transition phase, readers can accept both the old and new names while writers only emit the new name. If both appear simultaneously, the schema must specify how to handle it: reject as ambiguous, or accept if both values are equivalent.

Only after data has been migrated and clients upgraded can the old field be removed.

### 3.4. Changing a Data Type

Suppose `discountRate` was previously an integer:

~~~json
{ "discountRate": 10 }
~~~

The new version uses a decimal:

~~~json
{ "discountRate": 0.10 }
~~~

Changing the type may require value conversion. However, you must be certain of the old meaning: did `10` mean `10%`, `0.10`, or another unit? Only when the old semantics are confirmed can migration compute the right value.

### 3.5. Changing Cardinality

A single field can become a list:

~~~text
// Old schema
Rule.action: Action

// New schema
Rule.actions: List<Action>
~~~

Migration can wrap the old action into a single-element list. However, if the new schema permits multiple actions, define execution order, error handling between actions, and the meaning of an empty list.

### 3.6. Changing Enum Values

A `status` field might add a `SUSPENDED` value. Older readers might not recognize the new value and be unable to decide behavior.

Adding an enum value is generally easier than removing or redefining an existing value. If the system uses enums across multiple languages, databases, or APIs, verify how each handles unknown values.

### 3.7. Splitting or Merging Structures

An `address` field might be split into `shippingAddress` and `billingAddress`. Conversely, multiple fields might be combined into a `Money` or `DateRange` structure.

Such changes typically require logic-driven migration because legacy data may lack enough information to construct the new structure unambiguously.

### 3.8. Changing Relationships and Identifiers

A model might shift from embedded objects to ID references, or vice versa. Define identifier uniqueness, scope, referenced object lifecycle, and handling of missing references.

Changing how a node is identified can affect cross-document references, version history, caches, and diff tools.

## 4. Schema Compatibility

### 4.1. Backward Compatibility

A newer software version can read or process data created under an older schema.

For example, a version 3 parser can read a schema version 2 document and transform it into the version 3 internal model.

Backward compatibility is very useful when upgrading applications while persisted data has not yet been migrated all at once.

### 4.2. Forward Compatibility

An older reader can accept data created under a newer schema to some degree, typically by ignoring unknown fields or constructs.

This capability is safe only if the new data contains nothing essential to understanding old behavior correctly. If a new field alters execution semantics, an older reader must not ignore it and proceed as if nothing changed.

### 4.3. Bidirectional Compatibility and Practical Limits

A schema cannot automatically guarantee both old readers reading new writers and new readers reading old writers. Every change should be evaluated by compatibility direction.

Examples:

| Change | New reader reads old data | Old reader reads new data |
|---|---|---|
| Add optional field with default | Usually possible | Possible if unknown fields are ignored |
| Add required field | Needs migration or default | Typically unaffected if new writers always emit the field |
| Rename field | Needs old-name support or migration | Fails if old reader expects only old name |
| Change data type | Needs conversion | May fail upon encountering new type |
| Add enum value | New reader usually reads old values | Old reader may not recognize new value |
| Remove field | New reader must handle old documents | Old reader may require the removed field |

These are general tendencies, not absolute guarantees. Actual outcomes depend on format, parser, unknown-field policy, and the semantics of each field.

### 4.4. Structural Compatibility vs. Semantic Compatibility

Two documents can both pass schema validation yet behave differently. For instance, a numeric value still has type `Number`, but its unit or rounding rule has changed.

Therefore, distinguish:

- **Structural compatibility:** does the data match the shape and types accepted by the reader?
- **Semantic compatibility:** does the data preserve the meaning and behavior under the domain contract?

For executable rule DSLs, semantic compatibility is often more critical than merely parsing successfully.

## 5. Schema Versioning

### 5.1. Why Separate Schema Versions?

Application versions and schema versions do not have to be identical. An application release may update UI without touching the schema; conversely, the schema may evolve independently of the runtime.

Manage schema versions as a dedicated contract, especially when documents are persisted or exchanged among multiple components.

### 5.2. Attaching Versions to Documents

A document can explicitly record its version:

~~~json
{
  "schemaVersion": 2,
  "type": "Rule",
  "name": "WeekendDiscount",
  "condition": {
    "type": "Equals",
    "left": "order.day",
    "right": "Saturday"
  }
}
~~~

`schemaVersion` tells the reader which rules to apply. You can use a document-level version field, external metadata, or a version in a message envelope.

If a schema contains multiple independent modules, a single global version may be insufficient. In that case, version each namespace or sub-schema independently.

### 5.3. Version Numbering Rules

You can use monotonically increasing integers, or a major/minor convention:

- **Major:** incompatible changes requiring migration or a newer reader.
- **Minor:** additions compatible under the defined contract.
- **Patch:** description, constraint, or implementation fixes without changing public structure/semantics.

This is a management convention, not a mandatory law. What matters is clearly defining which changes bump which version component and never reusing the same version number for schemas with different contents.

### 5.4. Semantic Versioning for Execution

In some DSLs, syntax and schema may remain unchanged while expression evaluation changes—for example, changing null-handling rules or operator precedence.

In those cases, `schemaVersion` alone may not suffice. A `languageVersion` or `semanticVersion` may be needed so the runtime knows under which contract to interpret the program.

Do not merge all versions into one field if their lifecycles evolve independently and require separate governance.

## 6. Schema Evolution Strategies

### 6.1. Prefer Controlled Additive Changes

When possible, adding an optional field or new node kind disrupts legacy data less than changing the type or meaning of an existing field.

A new field should have:

- A stable name and clear meaning.
- A concrete data type.
- Default rules if allowed.
- Defined behavior when old readers do not recognize it.
- Validation rules and documentation.

### 6.2. Deprecation Before Removal

If a field or node is no longer recommended, mark it deprecated before removing it.

A typical process includes:

1. Announce the replacement element.
2. Continue reading the old element.
3. Optionally stop emitting the old element in new writers.
4. Emit warnings when old data is encountered.
5. Provide migrations.
6. Remove after the announced transition period.

Deprecation gives users time to upgrade and lowers the risk of breaking live data.

### 6.3. Expand–Migrate–Contract

For live systems, a useful rollout pattern splits changes into three phases:

1. **Expand:** extend the schema and readers to accept both old and new forms.
2. **Migrate:** convert legacy data to the new form in batches or on read.
3. **Contract:** once confirmed no old data or clients remain, remove support for the old form.

For example, when renaming `discount` to `discountPolicy`, initial readers understand both fields. New writers emit `discountPolicy`. A migration job converts legacy documents. Once complete, a later release can stop reading `discount`.

Do not drop old readers before writers and data have transitioned, as multiple application versions may run concurrently for a period.

### 6.4. Dual Read and Dual Write

During a transition period, a system may read both schema shapes. Writing both old and new fields simultaneously is sometimes used to support legacy clients, though it creates a risk of the two values drifting out of sync.

If using dual write, designate one authoritative source of truth, validate consistency between the two values, and set a clear sunset plan. Never keep dual write indefinitely as a default solution.

### 6.5. Migration on Read vs. Batch Migration

Two common approaches:

- **Batch migration:** transform all legacy data before or during a deployment window.
- **Migration on read:** when an old document is opened, convert it to the current model and optionally save the new form back.

Batch migration makes progress easy to measure, but requires resources and time. Migration on read spreads cost over time, yet allows multiple schema versions to linger longer.

Both can be combined: batch migration for active data and migration on read as a fallback.

## 7. Designing Migrations

### 7.1. Migration Is a Rule-Governed Transformation

A migration transforms a document or model conforming to an old schema into a model conforming to a new schema.

For example, the old schema has a single action:

~~~json
{
  "type": "Rule",
  "name": "WeekendDiscount",
  "action": {
    "type": "ApplyDiscount",
    "percent": 10
  }
}
~~~

The new schema supports a list of actions:

~~~json
{
  "type": "Rule",
  "name": "WeekendDiscount",
  "actions": [
    {
      "type": "ApplyDiscount",
      "percent": 10
    }
  ]
}
~~~

The migration can wrap the old `action` inside the new `actions` list. This transformation is deterministic when the old schema permitted only one action.

### 7.2. Migrations Can Be Lossy

Not every change converts cleanly. If an old schema combined `shippingAddress` and `billingAddress` into a single `address` field, two separate addresses cannot be reconstructed if old data did not store them.

In that situation, migration must:

- Set a value following a domain-confirmed business rule.
- Flag the data as needing completion.
- Preserve the original data in metadata or history.
- Refuse automatic conversion when information is insufficient.

Never fabricate fake data just to make a migration succeed technically.

### 7.3. Migrations Should Be Deterministic and Controlled

Given the same input and migration version, output should be consistent. If a migration depends on current time, external data, or environment configuration, pass and record those inputs explicitly.

Migrations should minimize side effects. If external queries are required, specify error handling, timeouts, and retries.

### 7.4. Idempotency

An idempotent migration can be rerun without altering data further beyond the desired target state.

For example, when converting `action` to `actions`, the migration should check whether `actions` already exists. If the document has already been converted, rerunning must not wrap the list a second time.

Idempotency is valuable when a job stops midway, is rerun, or must reprocess a batch after an incident.

### 7.5. Recording Migration History

The system can record:

- Source schema version.
- Target schema version.
- ID or version of the executed migration.
- Timestamp and actor.
- Outcome, errors, and count of converted documents.
- Link to backup or version history if available.

This information aids auditing, troubleshooting, and identifying which documents need reprocessing.

## 8. Schema Reading and Transformation Pipeline

An architecture can separate reading data, detecting version, migration, validation, and constructing the internal model:

~~~mermaid
flowchart TD
    A["Stored document"] --> B["Read version metadata"]
    B --> C{"Schema version"}
    C -->|"Current"| E["Parse and build model"]
    C -->|"Older"| D["Migration chain"]
    C -->|"Newer than runtime"| X["Reject or read-only mode"]
    D --> E
    E --> F["Structural validation"]
    F --> G["Semantic validation"]
    G --> H["Current internal model"]
~~~

This pipeline allows downstream components to work with a single unified internal model. Parsers and runtimes avoid scattering conditionals for every schema version throughout the codebase.

If a document carries a version newer than the running runtime, do not silently downgrade it by dropping unknown fields. The system should reject it, open in read-only mode, or use a purpose-built compatible reader.

### 8.1. Migration Chains

Small incremental transformation steps can be defined:

~~~text
Schema 1 -> Migration 1to2 -> Schema 2
Schema 2 -> Migration 2to3 -> Schema 3
Schema 3 -> Migration 3to4 -> Schema 4
~~~

When reading a version 1 document, the system runs migrations sequentially up to version 4. This is easy to test step by step, though very long chains can increase read latency and maintenance burden.

### 8.2. Direct Migrations

A system can provide direct migrations from several older versions straight to the current version. This reduces steps when many versions exist, at the cost of more conversion paths and potential duplicate logic.

A hybrid approach works well:

- Keep sequential migrations as the canonical path.
- Provide direct migrations for heavily used legacy versions.
- Test that direct paths produce results equivalent to running the canonical chain.

## 9. Schema Registries and Contract Governance

### 9.1. Schema Registry

In systems with many services or document kinds, a schema registry stores and publishes schema definitions along with versions.

A registry can support:

- Registering new schemas.
- Identifying schemas and versions.
- Checking compatibility before release.
- Looking up the right schema when reading documents.
- Storing metadata and support status.

Not every DSL needs a separate registry service. For small projects, schemas can live alongside source code and ship as a library. A registry becomes valuable when many producers and consumers coordinate independently.

### 9.2. Compatibility Checks in the Development Workflow

Before releasing a new schema, compare it against active versions and run automated checks:

- Can older consumers still read new data?
- Can new consumers read legacy data?
- Are there new required fields missing from old documents?
- Are there new enum values not yet handled?
- Has expression semantics changed?

Automated checks catch contract-breaking changes before deployment.

### 9.3. Producer–Consumer Contracts

Producers emit documents under a schema; consumers read and process those documents. In a distributed system, the two sides may upgrade at different times.

Hence, the schema must specify:

- Which versions producers are allowed to emit.
- Which versions consumers support.
- How unknown fields are handled.
- When consumers may reject a document.
- Support timelines for older versions.

A schema change is safe only when the entire producer–consumer path has a compatibility plan.

## 10. Schema Evolution for AST and IR

### 10.1. Adding an AST Node Kind

Suppose the initial AST only had:

~~~text
Expression
  Literal
  Reference
  BinaryExpression
~~~

Later, the DSL needs function calls:

~~~text
Expression
  Literal
  Reference
  BinaryExpression
  FunctionCall
~~~

AST-processing components must be updated:

- Parser constructs `FunctionCall` nodes.
- Semantic analyzer checks function name and argument types.
- Visitors or transformers handle the new node.
- Formatter or pretty printer renders the node.
- Interpreter or backend executes the call.
- Serializer writes the new node to documents.

If an existing visitor does not recognize the new node, decide whether it may skip, reject, or delegate to a generic handler. For nodes affecting behavior, skipping is usually unsafe.

### 10.2. Changing a Node's Fields

A `BinaryExpression` might store its operator as a string:

~~~text
BinaryExpression
  operator: String
  left: Expression
  right: Expression
~~~

Later, the schema may replace `operator` with an enum or dedicated node kind:

~~~text
BinaryExpression
  operator: BinaryOperator
  left: Expression
  right: Expression
~~~

Conversion must verify whether old string values map one-to-one to the new enum. If unrecognized legacy values exist, migration must report an error or map them to an `UnknownOperator` form with an explicit policy.

### 10.3. Internal AST vs. Persisted AST

You do not have to persist the internal AST directly. You can define a more stable interchange format and convert it to the current AST upon reading.

Separating the persistence schema from the internal schema lets the team refactor AST structures without immediately forcing every legacy document to change. In exchange, adapters and migrations between the two layers must be maintained.

### 10.4. IR Can Evolve Independently

IR typically serves optimization and execution. It may change more frequently than DSL syntax or persistence models.

If the IR lives only in memory and is regenerated from DSL source each time, supporting old IR versions may be unnecessary. If the IR is cached or persisted long-term, versioning and invalidation or migration rules are required.

## 11. Schema Evolution of Domain Models

### 11.1. Splitting Conflated Concepts

For example, an older model used:

~~~text
Customer.address: Address
~~~

Later, the domain needs to separate shipping and billing addresses:

~~~text
Customer.shippingAddress: Address
Customer.billingAddress: Address
~~~

Migration can copy the old address into both fields if business rules confirm they were previously identical. If legacy data does not guarantee that, prompt for completion or mark as unspecified.

### 11.2. Merging Fields into a Value Object

An older model stored:

~~~text
amount: Decimal
currencyCode: String
~~~

The new model can use:

~~~text
amount: Money
~~~

A `Money` value object binds the amount to its unit and valid operations. Migration must verify currency codes, precision, and rounding rules.

### 11.3. Changing Reference Relationships

A model may move from embedding whole objects to storing reference IDs. Consider:

- Within what scope are IDs unique?
- Can the referenced object be deleted?
- How is a document handled when the referenced target no longer exists?
- Is a snapshot needed to preserve historical meaning?

For rules needing to reproduce past behavior, storing only an ID may be insufficient if the referenced object mutates over time.

## 12. Rolling Out Schema Changes in Running Systems

### 12.1. Determining Upgrade Order

When multiple services read and write models, deployment order affects compatibility. Know which producers deploy first, which consumers still run older versions, and what data is produced during the transition window.

### 12.2. Deploying Compatible Readers First

A safe practice is deploying readers capable of understanding both old and new formats before writers begin emitting the new format. Only afterward switch writers and run migrations.

### 12.3. Tracking Data Progress

While migrations run, track metrics:

- Total documents by version.
- Number of migrated documents.
- Number of failed documents and causes.
- Documents requiring manual intervention.
- Percentage of consumers still on the old schema.

Do not remove legacy support merely because a migration job finished. Verify remaining data, caches, backups, and active clients.

### 12.4. Rollback and Recovery

Before a major migration, establish recovery plans:

- Are backups or snapshots available?
- Is reverse migration possible?
- Does the migration lose information?
- Can original data be retained during the transition period?
- If the job stops partway, can it safely resume?

Reverse migration is not always feasible. If the new schema adds information that the old schema cannot represent, downgrading may drop data. In such cases, application rollback and data rollback must be designed separately.

## 13. Testing Schema Evolution

### 13.1. Fixtures for Every Version

Keep representative sample documents for each released schema version. When introducing a new version, run them against parsers, readers, and migrations.

Fixtures should cover:

- Minimal valid documents.
- Documents with all optional fields populated.
- Nested structures.
- Important enum values and domain types.
- Boundary cases and invalid inputs.

### 13.2. Migration Testing

For each migration, verify:

- Input conforming to source schema.
- Output conforming to target schema.
- Values and semantics preserved.
- Missing or invalid data cases.
- Idempotent re-execution safety.
- Errors identify the relevant document and field.

### 13.3. Reader–Writer Compatibility Testing

Simulate version combinations:

| Writer | Reader | Test objective |
|---|---|---|
| Old | New | New reader handles legacy data |
| New | New | Standard current-version path |
| New | Old | Verify support level or safe rejection |
| Migrated old | New | Verify migrated data reads properly |

Not every combination has to be supported, yet clear decisions and tests are required for every supported combination.

### 13.4. Semantic Testing

After migration, execute the same suite of examples or business rules on the old and new models when the two versions are expected to be equivalent.

Compare execution results, emitted events, or rule-engine decisions. Successful parsing only proves structural acceptance, not behavioral preservation.

### 13.5. Serializer and Round-Trip Testing

If the system has a serializer, verify:

1. Construct internal model.
2. Serialize under current schema.
3. Re-parse document.
4. Compare model and semantics.

If the serializer supports multiple versions, test each output format and document information loss limits when writing back to older schemas.

## 14. Common Mistakes

### 14.1. Changing the Schema Without Versioning

If a document does not declare which schema produced it, readers have to guess from present fields or structure. Guessing fails easily when versions share similar structures.

### 14.2. Assuming Every Additive Change Is Compatible

Adding a new field can cause older readers to skip important information. If that field alters execution outcomes, ignoring it causes business errors even though the parser still runs.

### 14.3. Changing Field Meaning While Keeping the Same Name

This is a subtle, hard-to-detect change. Documents stay schema-valid yet values carry a different meaning. Introduce a new field or version with an explicit migration.

### 14.4. Choosing Arbitrary Default Values

Default values can make old documents valid while silently changing behavior. Defaults must reflect domain rules and be documented.

### 14.5. Non-Idempotent Migrations

A job interrupted partway and rerun may wrap lists twice, duplicate items, or overwrite updated values. Design for idempotency and track processing state.

### 14.6. Dropping Legacy Readers Too Early

Old data may still reside in backups, caches, staging environments, or un-upgraded clients. Rely on telemetry and clear deprecation milestones before removal.

### 14.7. Validating Structure Only

Schema validation does not catch semantic changes. Test behavior and key business rules.

### 14.8. Tying Schema Version to Application Version

These two lifecycles can evolve independently. Locking them together complicates supporting multiple producers and consumers.

## 15. Process for Managing a Schema Change

A schema change can be carried out through these steps:

1. **Describe domain need:** what problem requires changing the model?
2. **Identify schema scope:** AST, domain model, IR, or persistence format?
3. **Define the new schema:** fields, types, cardinality, relationships, and constraints.
4. **Classify compatibility:** additive, structurally breaking, or semantically changing?
5. **Design readers and writers:** which versions are read and written?
6. **Design migration:** conversion rules, missing data, and non-automatable cases.
7. **Update tooling:** parsers, serializers, validators, formatters, visitors, and relevant backends.
8. **Test fixtures and behavior:** legacy data, new data, and critical paths.
9. **Roll out in phases:** compatible readers, new writers, migration, and legacy removal.
10. **Monitor and document:** record versions, progress, errors, and support policies.

## 16. Comprehensive Example: Schema Evolution of a Promotion Rule

Suppose the first version had the schema:

~~~json
{
  "schemaVersion": 1,
  "type": "DiscountRule",
  "name": "MemberOffer",
  "discount": 10
}
~~~

In version 1, `discount` meant a percentage discount. Later, the domain needs to support multiple benefit kinds.

Schema version 2:

~~~json
{
  "schemaVersion": 2,
  "type": "DiscountRule",
  "name": "MemberOffer",
  "benefit": {
    "kind": "PercentageDiscount",
    "value": 10
  },
  "conditions": []
}
~~~

### 16.1. Analyzing the Change

- `discount` is replaced by a `benefit` object.
- `benefit.kind` identifies the benefit type.
- `benefit.value` holds the value according to the kind's semantics.
- `conditions` allows adding applicability conditions.
- `schemaVersion` identifies the document format.

### 16.2. Migration from Version 1 to Version 2

Because legacy `discount` was always a percentage under version 1's contract, migration can produce:

~~~json
{
  "schemaVersion": 2,
  "type": "DiscountRule",
  "name": "MemberOffer",
  "benefit": {
    "kind": "PercentageDiscount",
    "value": 10
  },
  "conditions": []
}
~~~

If legacy data omitted units or admitted multiple interpretations, migration should halt or request confirmation rather than guessing.

### 16.3. Compatible Reader

During the transition phase, the reader can:

- Read `schemaVersion: 1` and convert to the internal version 2 model.
- Read `schemaVersion: 2` directly.
- Reject higher versions not yet supported by the runtime.
- Report an error if a document lacks a version and its shape cannot be determined reliably.

### 16.4. Behavior Must Be Preserved

For every valid version 1 document, after migration, percentage discount rules must yield the exact same results as before. Test boundary values, rounding rules, currencies, and interaction with other promotions.

Once data is migrated and legacy clients are no longer supported, the system can stop writing and eventually stop reading the legacy `discount` field.

## 17. Self-Assessment Questions

1. What components does a schema in an abstract model describe?
2. Distinguish schema, data, and semantics.
3. Why is adding an optional field generally lower risk than adding a required field?
4. How do backward compatibility and forward compatibility differ?
5. Why does structural compatibility not guarantee semantic compatibility?
6. When should schema versioning be separated from application versioning?
7. How does the expand–migrate–contract strategy work?
8. Why should migrations be idempotent and maintain execution history?
9. Which components are affected when adding a new AST node?
10. Why is behavioral testing needed after migration rather than schema validation alone?

## Conclusion

Schema evolution is the process of adapting model structures to keep pace with a DSL and its problem domain. Changes can involve fields, data types, cardinality, enums, relationships, AST nodes, or persistence layouts. Every change must be evaluated for both structural compatibility and semantic compatibility.

A sustainable strategy explicitly versions schemas, maintains compatible readers during transitions, designs controlled migrations, tests legacy and new data, and rolls out changes in phases. For a DSL's abstract model, clarify which schema is evolving so changes to the AST, IR, or storage format do not unnecessarily force every component and document to change at once.
