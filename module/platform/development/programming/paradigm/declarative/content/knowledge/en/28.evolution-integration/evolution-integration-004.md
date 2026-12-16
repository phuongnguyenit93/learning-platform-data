# Versioning Schema, Syntax, and Semantics of a DSL

A DSL (Domain-Specific Language) often outlives the first version of the application that created it. Over time, teams need to add fields, rename operators, support new data types, revise default rules, or swap the execution engine. If every change is treated simply as "bumping the DSL version," the system cannot tell whether old documents can still be parsed, whether old statements still carry their old meaning, or whether a new engine can process documents authored for an older engine.

To evolve a DSL safely, distinguish at least four versioning layers:

1. **Document format version:** how the document is packaged, including metadata, encoding, and envelope.
2. **Schema version:** allowed data structures, fields, types, constraints, and relationships.
3. **Syntax version:** grammar and expression forms accepted by the parser.
4. **Semantic version:** the meaning of expressions during type-checking, planning, and execution.

In addition, systems often track versions of business data schemas, engines, plugins, or capabilities. These versions relate to one another but should not be collapsed into a single number. A document can keep the exact same syntax while changing semantics; conversely, new syntax can simply be shorthand for the exact same meaning.

## 1. Why Separate Schema, Syntax, and Semantics?

Suppose a DSL describes a free-shipping policy:

~~~text
policy free-shipping:
  when order.total >= 500000
  then shipping.cost = 0
~~~

In the first version, `order.total` implicitly means VND, comparison uses exact decimal values, and the condition applies only when `order.total` is present.

Later, the system needs to support multiple currencies, add regional conditions, and run on a new engine. Three distinct kinds of changes may arise:

- Schema adds `currency` and `region` fields.
- Syntax allows writing `amount at least 500000 VND`.
- Semantics specifies currency conversion, missing-value handling, and rounding rules.

If only a single `version: 2` is incremented, readers cannot tell which layer changed. A new parser may accept the statement while the engine still misinterprets currency; a schema validator may accept the new field while the runtime applies a different default.

### Four Different Questions

| Layer | Question | Example |
|---|---|---|
| Document format | How is the document packaged and identified? | JSON envelope, encoding, metadata |
| Schema | Which structures and data types are valid? | `amount: Money`, `region: String` |
| Syntax | Which grammar may users write expressions in? | `>=` vs. `at least` |
| Semantics | What does a valid expression mean at execution time? | Same-currency comparison, `NULL` as unknown vs. false |

Separating layers lets you change one concern without accidentally altering the others.

## 2. A DSL Document Should Declare Versions Explicitly

An envelope can carry version metadata:

~~~yaml
documentFormatVersion: 1

dsl:
  name: shipping-policy
  schemaVersion: 2
  syntaxVersion: 2
  semanticProfileVersion: 1

specification:
  id: free-shipping
  revision: 7
  rule:
    when: order.total >= 500000 VND
    then: shipping.cost = 0 VND
~~~

This is a design illustration, not the schema of a specific product.

- `documentFormatVersion` specifies how to read the envelope and metadata.
- `schemaVersion` defines the document's shape, fields, types, and constraints.
- `syntaxVersion` selects the grammar/parser.
- `semanticProfileVersion` selects type-checking and expression evaluation rules.
- `revision` identifies a specific release of the policy itself.

Not every project needs these exact five fields. What matters is defining clearly which version controls which layer and where each version is stored.

### Document Version Differs from Language Version

A policy's content may be edited many times while using the exact same schema, syntax, and semantics. For example, changing the free-shipping threshold from 500,000 to 600,000 VND is a new revision of the policy, not necessarily a new language version.

Conversely, adding a `within` operator to the grammar is a language syntax change, even before any production policy uses that operator.

## 3. Schema Version: Which Structures Are Accepted?

The schema describes the shape of the document and the data the DSL references. It can specify:

- Required and optional fields.
- Data types: string, integer, decimal, boolean, date, `Money`, `Duration`, enum.
- Collections, maps, and nested objects.
- Cardinality and uniqueness.
- Ranges, patterns, and constraints.
- References to other entities or schemas.
- Unknown-field handling rules.
- Structural defaults if explicitly defined.

Simple schema example:

~~~yaml
type: ShippingPolicy
required:
  - id
  - threshold
properties:
  id:
    type: string
  threshold:
    type: money
  region:
    type: string
    optional: true
~~~

A schema validator can verify that the document has an `id`, a properly typed `threshold`, and a string `region` if present. The validator does not yet prove that the business condition is right or that the policy can execute on the current engine.

### Adding Optional Fields

Adding an optional field is usually structurally non-breaking:

~~~yaml
properties:
  customerTier:
    type: enum
    values: [STANDARD, GOLD, PLATINUM]
    optional: true
~~~

However, optional does not automatically mean compatible. If the new engine defaults missing `customerTier` to `GOLD`, legacy policies may suddenly apply perks to more customers.

An optional field is safe only when:

- Its default is clearly defined.
- The default preserves legacy behavior or does not affect legacy results.
- Legacy consumers have an appropriate unknown-field policy.
- It does not alter the interpretation of other fields.

### Adding Required Fields

Adding a required field is usually a breaking change for legacy documents:

~~~yaml
required:
  - id
  - threshold
  - currency
~~~

Old documents without `currency` will fail new validation. Compatibility can be maintained via a migration that determines currency from trustworthy context, but never by guessing when legacy data may involve multiple currencies.

### Removing or Renaming Fields

Renaming `threshold` to `minimumAmount` causes the new parser/schema to reject old fields unless aliases or migrations exist:

~~~yaml
minimumAmount:
  type: money
~~~

During a transition period, the schema may accept both names while specifying clearly:

- If only the old field is present, how is it mapped to the new field?
- If only the new field is present, how is it handled?
- If both are present with conflicting values, reject or pick one?
- When re-serializing, use the old name or the new name?

Never silently prefer one field when both values conflict.

### Changing Data Types

Changing `threshold` from an integer to `Money` with an explicit currency changes both structure and potentially meaning:

~~~yaml
threshold: 500000
~~~

~~~yaml
threshold:
  amount: 500000
  currency: VND
~~~

You cannot simply parse the old integer into a new decimal while ignoring: which currency did the old number use, what scale, was it minor units, and what rounding rules apply?

## 4. DSL Schema Differs from Business Data Schema

A DSL may reference an `orders` table, a `Customer` object, or a `PaymentCaptured` event. The language structure and the source data structure are two separate contracts.

Example:

- The DSL schema states `order.total` is a field of type `Money`.
- The domain schema states `orders.total_amount` is decimal and `currency_code` is string.
- An adapter maps those two database columns into one `Money` value for the DSL.

If the domain schema renames a column or moves currency to another table, the DSL syntax does not necessarily need to change. An adapter or mapping layer can absorb that change.

### Recording the Source Schema Version

If a policy is compiled against a specific business schema, execution records should store the corresponding schema ID/version or contract revision. That makes it possible to know which shape the policy was type-checked against.

Do not store only the entity name `Order`, because `Order`'s structure can evolve over time.

## 5. Syntax Version: Grammar and Expression Forms

Syntax governs which character strings a parser can turn into expression structures.

Syntax version 1 example:

~~~text
order.total >= 500000
~~~

Syntax version 2 example:

~~~text
order.total at least 500000 VND
~~~

If both forms normalize to the same AST with identical semantics, this can be purely a syntactic change.

### Types of Syntax Changes

- Adding keywords or operators.
- Adding literal forms such as `Money`, `Duration`, or `Date`.
- Changing precedence or associativity.
- Adding block, lambda, or pattern-matching syntax.
- Changing delimiters or comment syntax.
- Allowing new characters in identifiers.
- Removing deprecated aliases or syntax.
- Changing string escaping rules.

A seemingly minor change can cause old statements to parse into a different tree.

### Precedence Is Part of the Syntax Contract

Suppose a DSL has `AND` and `OR`:

~~~text
isPaid AND isPriority OR total >= 500000
~~~

If precedence changes, the expression can be interpreted as:

~~~text
(isPaid AND isPriority) OR total >= 500000
~~~

or:

~~~text
isPaid AND (isPriority OR total >= 500000)
~~~

The two ASTs can produce different results. When adding operators or changing precedence, test the parser with AST golden tests and consider requiring explicit parentheses.

### Syntax Aliases for Transition

Both forms can be supported simultaneously:

~~~text
order.total >= 500000 VND
order.total at least 500000 VND
~~~

The parser normalizes both into one canonical AST. Aliases should have a lifecycle: introduced, preferred, deprecated, and removed. Without a removal plan, the grammar accumulates equivalent forms and becomes hard to maintain.

## 6. Semantic Version: What Does the Expression Mean?

Semantics is the most critical contract because it determines the result.

An expression can parse cleanly and pass schema validation yet yield a different result after upgrading the engine.

Rules belonging to semantics include:

- Type coercion and type promotion.
- `NULL`, missing, and unknown.
- Default values.
- Boolean logic.
- Evaluation order.
- Short-circuiting.
- Units and currencies.
- Precision and rounding.
- Timezones and calendars.
- Overflow and division by zero.
- Collection ordering and duplicates.
- Join/filter/grouping semantics.
- Error handling and fallbacks.
- Point in time when state is read.
- Transaction boundaries and side effects.

### Example: NULL and Missing

In one version, the expression:

~~~text
customer.age >= 18
~~~

may return `UNKNOWN` if `age` is `NULL`. Another version may default `NULL` to `0` and return `FALSE`. On the simple condition, the two outcomes look alike; however, when combined with `NOT` or `OR`, results diverge.

~~~text
NOT (customer.age >= 18)
~~~

If v1 returns `UNKNOWN`, `NOT UNKNOWN` remains `UNKNOWN` in three-valued logic. If v2 converts `NULL` to `0` before comparing, the result is `TRUE`.

Therefore, changing the null policy is a semantic change and requires a new semantic version or an intentional migration.

### Example: Default of an Optional Field

Suppose `region` is absent from a policy:

- v1: missing `region` means apply to all regions.
- v2: missing `region` means apply to no regions.

Schema is unchanged, syntax is unchanged, yet semantics changed completely. Old documents can yield different results when run on the new engine.

### Example: Units and Rounding

An expression:

~~~text
order.total >= 100
~~~

can mean 100 VND, 100 USD, or 100 minor units depending on context. If the new engine infers currency from the order instead of the policy, results can differ.

Similarly, rounding each line item before summing differs from summing first and then rounding. Changing where rounding occurs is a semantic change, not an internal optimization, whenever observable results differ.

## 7. Do Not Confuse Optimizations with Semantic Changes

An engine is allowed to change its execution plan as long as observable results still obey the same semantics.

Examples:

- Replacing a nested-loop join with a hash join.
- Reordering pure, deterministic predicates.
- Pushing filters down to the database.
- Using indexes or vectorized execution.
- Compiling ASTs into bytecode.

These optimizations typically do not require bumping the semantic version if results and published guarantees remain unchanged.

However, if expressions have side effects, depend on evaluation order, or read mutable state, reordering can alter behavior. In that case, the engine must clearly specify which expressions are pure, which have effects, and which transformations the optimizer may apply.

### Purity Keeps Semantics Stable

A pure expression:

- Does not mutate external state.
- Does not depend on an unpassed clock or random source.
- Does not call network services.
- Produces the same result for the same inputs and context version.

If a DSL allows `sendEmail()` or `reserveInventory()` directly inside expressions, semantics must cover retries, ordering, transactions, and idempotency. It is better to separate pure decision evaluation from effect execution.

## 8. Backward and Forward Compatibility

When schemas or DSLs have multiple versions, specify compatibility directions:

- **Backward compatibility:** newer consumers/engines can read older documents.
- **Forward compatibility:** older consumers/engines can read newer documents within a defined scope.
- **Source compatibility:** old DSL source still parses or can be migrated.
- **Semantic compatibility:** old source preserves the same meaning and results.
- **Wire compatibility:** serialized documents can still be transmitted/read according to protocol.

A new parser reading an old document does not prove backward semantic compatibility.

### Illustrative Compatibility Matrix

| Producer | Consumer | Expected Outcome | Questions to Verify |
|---|---|---|---|
| DSL v1 | Engine v1 | Supported | Standard baseline pair |
| DSL v1 | Engine v2 | Usually must be supported | Does the new engine preserve legacy semantics? |
| DSL v2 | Engine v1 | Usually not guaranteed | Does the old engine understand new fields/operators? |
| DSL v2 | Engine v2 | Supported | Do parser, schema, and semantics align? |
| DSL v2 | Engine v3 | Needs contract tests | Is there a migration or compatibility mode? |

Do not assume every new engine reads every old document. Publish the supported version matrix.

### Unknown Fields: Ignore, Reject, or Preserve?

When an old engine encounters a new field, three policies are common:

1. **Reject:** fail explicitly because the structure is unrecognized.
2. **Ignore:** skip the unknown field.
3. **Preserve:** retain the field when reading and re-serializing.

Ignoring can be dangerous if the new field alters security or business policy. For instance, an old engine ignores `requireVerifiedCustomer: true` and still grants a perk.

Rejecting is safer when new fields affect outcomes. Preserving is helpful for proxies or tools editing only part of a document, provided unknown data is retained without interpreting it.

Policies can vary by field category: non-execution metadata may be ignored; policy-controlling fields should be rejected if unrecognized.

## 9. Classifying Changes by Risk Level

There is no universal rule that "adding a field is always minor" or "changing a parser is always major" for all DSLs. You must assess the impact on producers, consumers, and semantics.

| Change | Typical Risk | Handling Approach |
|---|---|---|
| Add optional field without legacy impact | Low to medium | Verify defaults and unknown-field policy |
| Add required field | High for old documents | Migration or major schema revision |
| Add enum value | Old engine may not understand it | Capability/version negotiation |
| Rename field | Old parsers/consumers fail | Aliases and migration |
| Remove field | Old documents fail to read | Deprecation window |
| Change type | Parse/type-check or data interpretation changes | Verified migration |
| Add syntax alias with same AST | Usually low | Parser tests and canonicalization |
| Change precedence | High | New syntax version or require parentheses |
| Change NULL/default/rounding | Very high for outcomes | New semantic version and regression suite |
| Change query optimizer with identical results | Low for semantics | Plan/performance regression tests |

These risk levels are guidelines. A seemingly harmless field can still alter behavior if consumers use it differently.

## 10. Version Conventions: SemVer Does Not Replace a Compatibility Policy

Semantic Versioning can be useful for releasing parser or engine libraries:

- MAJOR: incompatible changes under the published contract.
- MINOR: backward-compatible additions under the contract.
- PATCH: backward-compatible bug fixes.

A DSL's `semanticProfileVersion` field is not a package's SemVer. It identifies the expression evaluation ruleset required by the document; the parser/engine package may release many SemVer versions while continuing to support the same semantic profile.

However, do not use a single SemVer for all layers:

- Parser library version may be `4.2.1`.
- DSL syntax version may be `2`.
- DSL semantic profile may be `1`.
- Business schema may be `orders@7`.
- Policy revision may be `19`.

Engine `4.2.1` might support syntax `1` and `2`, while only supporting semantic profile `1`. If an engine bug fix changes outputs, treat it as a bug fix or behavior change according to the contract; release notes must state this clearly.

### Versions Should Be Meaningful and Inspectable

Avoid ambiguous versions like `latest`. `latest` makes results depend on resolution timing and registry state. A production policy should pin a specific version or semantic profile unless a controlled update mechanism exists.

### Immutable Versions for Published Documents

Once a policy is published, its revision/version should be immutable. Changing content creates a new revision. Modifying in place destroys audit trails and result reproducibility.

## 11. Pipeline for Processing a Versioned DSL

A clean pipeline can separate into these steps:

~~~text
Serialized document
        |
        v
Read document envelope
        |
        v
Check document format version
        |
        v
Select schema and syntax version
        |
        v
Parse source into versioned AST
        |
        v
Validate schema and types
        |
        v
Migrate/normalize to canonical IR
        |
        v
Apply semantic profile
        |
        v
Check engine capabilities
        |
        v
Plan and execute
        |
        v
Result + execution metadata
~~~

Steps may be combined inside an engine, yet the conceptual boundaries remain useful for diagnosing errors.

### Every Error Should Identify Its Stage

| Stage | Example Error |
|---|---|
| Envelope | Unsupported document format version |
| Schema | Missing required field |
| Parser | Invalid token/operator |
| Type checker | Comparing `Money` with `Duration` |
| Semantic validation | Incompatible currency |
| Migration | Cannot infer currency for legacy data |
| Capability check | Engine does not support new operator |
| Planning | Failed to build execution plan |
| Runtime | Timeout or backend error |

Do not return a generic `invalid DSL` message. Reporting the stage, source location, and relevant versions helps authors fix the exact issue.

## 12. AST, Canonical IR, and Source Mapping

Parsers usually turn DSL source into an Abstract Syntax Tree (AST). The AST represents syntactic structure; canonical IR represents normalized meaning for the engine to process.

For example, two syntaxes:

~~~text
order.total >= 500000 VND
order.total at least 500000 VND
~~~

can produce the same node:

~~~text
GreaterThanOrEqual(
  left = Field("order.total"),
  right = Money(500000, "VND")
)
~~~

Canonical IR lets multiple syntax versions share optimizers and backends when semantics match.

### Never Erase Semantic Distinctions

If syntax version 1 treats missing as `UNKNOWN` while syntax version 2 treats it as `DEFAULT`, both cannot normalize to the exact same node without preserving the semantic profile.

IR can include:

- Language semantic profile version.
- Type information.
- Nullability.
- Unit/currency.
- Source span.
- Effect annotations.
- Evaluation mode.

### Source Mapping for Explaining Results

After compilation or optimization, IR nodes may no longer map one-to-one with original source lines. Source maps help the engine report errors or explain decisions at the exact expression the user wrote.

Example:

~~~text
IR node #42
  operator: GreaterThanOrEqual
  source: shipping.policy:12:9-12:36
  semanticProfileVersion: 1
  type: Boolean
~~~

Even if the optimizer merges or transforms nodes, keeping source metadata aids debugging and auditing.

## 13. Migrating from Old Versions to New Versions

Migration converts documents from an older schema/syntax/semantics to a newer form. It should be treated as a contract-governed transformation, not a simple field rename.

A safe migration should:

- Have explicit source and target versions.
- Have explicit applicability conditions.
- Be repeatable without altering results again (idempotent), or track migration completion.
- Preserve necessary metadata.
- Fail with errors when information needed for conversion is missing.
- Produce logs/audits for migrated documents.
- Be tested against legacy fixtures and boundary data.

### Field Change Example

Version 1:

~~~yaml
schemaVersion: 1
threshold: 500000
~~~

Version 2:

~~~yaml
schemaVersion: 2
minimumAmount:
  amount: 500000
  currency: VND
~~~

If the v1 contract already specified that `threshold` is always VND, migration can generate:

~~~yaml
minimumAmount:
  amount: 500000
  currency: VND
~~~

If v1 did not specify currency, migration must not arbitrarily assign VND. It must require trustworthy metadata, use an approved migration decision, or reject migrating the document.

### Keep Migration Separate from the Parser

The parser reads documents according to their grammar/schema version. Migration transforms ASTs or document models from the old version to the new version. Separating these responsibilities helps to:

- Keep the parser simple.
- Test migrations independently.
- Run dry-runs and report diffs.
- Retain old source for rollback.
- Distinguish syntax errors from conversion errors.

Do not parse old documents using the new grammar and auto-patch unrecognized tokens.

## 14. Semantic Migrations Require Business Decisions

Structural migrations can often be automated when sufficient information exists. Semantic migrations usually require business decisions.

v1 example:

~~~text
when customer.age >= 18
~~~

Suppose v1 treats `NULL` `age` as `UNKNOWN`. V2 wants `default age = 0`. Simply adding that default changes old policies when data is missing.

There are three options:

1. Keep semantic profile v1 for legacy documents.
2. Create an intentional migration requiring policy owner approval.
3. Refuse to run legacy documents until the policy is updated.

The choice depends on business impact. Never automatically upgrade semantics for all policies merely because a new engine was installed.

### Migration Report

A migration report might contain:

~~~text
documentId: free-shipping
from:
  schema: 1
  syntax: 1
  semantics: 1
to:
  schema: 2
  syntax: 2
  semantics: 1
changes:
  - renamed threshold -> minimumAmount
  - assigned currency VND from approved source metadata
warnings:
  - review policy scope before publish
result: MIGRATED
~~~

The report should distinguish mechanical transformations, decisions derived from metadata, and warnings requiring human review.

## 15. Expand-Contract: Rolling Out Changes Across Versions

In distributed systems, producers and consumers may deploy at different times. You cannot assume all engines upgrade simultaneously.

The expand-contract strategy enables phased transitions.

### Phase 1: Expand

- Release engines capable of reading both old and new versions.
- Add new schema fields or syntax in compatibility mode.
- Preserve old behavior when documents do not declare new features.
- Do not yet remove old fields or parsers.

### Phase 2: Migrate and Observe

- Producers begin writing the new version for a pilot set of documents.
- Run validators and migration dry-runs.
- Compare v1/v2 outcomes on identical inputs.
- Track parse errors, type-check errors, semantic mismatches, and fallbacks.
- Roll out by canary or tenant.

### Phase 3: Contract

- Only after all required consumers support the new version, stop producing old documents.
- Migrate remaining legacy documents.
- Wait for the retention/replay window of old documents to expire.
- Then remove old parsers, field aliases, or legacy semantic compatibility modes.

### Rollout Diagram

~~~text
Engine v1 fleet
      |
      v
Deploy engine v2 (read v1 + v2)
      |
      v
Validate/migrate sample documents
      |
      v
Canary producers emit v2
      |
      v
Compare outcomes and monitor
      |
      v
Expand v2 usage
      |
      v
Migrate remaining documents
      |
      v
Stop producing v1
      |
      v
Retire v1 after compatibility window
~~~

If engine v2 cannot read v1 or preserve v1 semantics, a migration service or dual execution path is required before rollout.

## 16. Version Negotiation and Capability Discovery

When multiple engines run concurrently, producers need to know which engine supports a document.

An engine can advertise:

~~~yaml
engine:
  id: rule-engine-a
  version: 4.2
  supportedSyntax: [1, 2]
  supportedSchema: [1, 2, 3]
  supportedSemantics: [1]
  capabilities:
    moneyTypes: true
    eventTimeWindows: true
    retractOutput: false
~~~

Producers or routers can match a document's requirements against the engine's capabilities.

### Version Support Is More Than Version Numbers

Two engines both supporting syntax 2 may differ in capabilities:

- Engine A supports `Money` but not `retract`.
- Engine B supports `retract` but not session windows.

Therefore, check both versions and feature capabilities.

### Selecting an Engine Before Execution

The flow can be:

1. Read versions from the document envelope.
2. Determine required schema/syntax/semantics.
3. Fetch capabilities of candidate engines.
4. Filter out engines that do not qualify.
5. Select an engine using a deterministic policy and tie-breaker.
6. Record the chosen engine/version/capabilities in execution metadata.

Do not dispatch a document to an engine only to discover mid-execution that a critical operator is unsupported, unless a fallback is explicitly designed and observed.

## 17. Running Two Versions in Parallel for Verification

Before switching a critical policy to new semantics, run shadow evaluation:

- The legacy engine remains the primary source of results.
- The new engine runs on the same input with side effects disabled.
- Compare outputs, decisions, errors, and plan metadata.
- Log mismatches for review.

Example:

~~~text
request input
   |
   +--> Engine v1 --> authoritative result
   |
   +--> Engine v2 --> shadow result
                     |
                     v
               compare + report
~~~

Shadow mode must ensure the secondary engine never sends emails, charges money, creates reservations, or mutates desired state. If the DSL has effects, use a dry-run/sandbox or separate decision evaluation from action execution.

### Classifying Mismatches

- Different results due to a bug.
- Different results due to intentional new semantic version.
- Different schema mapping.
- Missing engine capability.
- Different input snapshot or clock.
- Nondeterminism or triggered side effect.

Do not treat every mismatch as a bug in the new engine. Intentional semantic changes must be confirmed by the policy owner and documented in migration notes.

## 18. Versioning Desired-State Configurations and Active Policies

Desired-state systems typically store a desired configuration that a controller continuously reconciles. If the configuration's schema or semantics change, the controller may interpret the exact same document differently.

Example:

~~~yaml
apiVersion: platform.example/v1
kind: DeploymentPolicy
spec:
  replicas: 3
~~~

A new version may rename fields or add a rollout strategy:

~~~yaml
apiVersion: platform.example/v2
kind: DeploymentPolicy
spec:
  replicaTarget:
    minimum: 3
    maximum: 5
  rollout:
    strategy: gradual
~~~

The controller needs to know:

- API/schema version of the desired state.
- Conversion path between versions.
- Defaulting rules.
- Validation rules.
- Controller version/capabilities.
- Ownership and source of truth.
- Status version and convergence conditions.

Conversions must not accidentally generate dangerous actions. For instance, omitting `maximum` should not automatically be interpreted as 0 replicas if old semantics meant unlimited.

### Spec Version and Observed Status Version

Status should indicate which revision the controller has observed or processed:

~~~yaml
status:
  observedGeneration: 12
  conditions:
    - type: Ready
      status: "True"
      reason: Reconciled
~~~

`observedGeneration` is a common pattern. It tells operators whether status reflects the latest desired spec or is still processing an older revision.

## 19. How Versioning Affects SQL, Java Stream, Logic, and Constraints

A DSL may compile down to multiple execution targets. Every backend must preserve the semantics of the declared version.

### SQL

A DSL semantic version might specify:

- `NULL` comparisons yield `UNKNOWN`.
- `Money` compares only when currencies match.
- Timestamps use UTC instants.

The SQL generator must emit equivalent expressions. If the database uses different types or collations, the adapter must emulate DSL semantics or reject unsupported capabilities.

### Java Stream

The Java compiler or runtime must preserve:

- Predicate null semantics.
- Ordering guarantees.
- Duplicate behavior.
- Numeric precision.
- Evaluation laziness if part of the contract.

Do not silently replace `BigDecimal` with `double` merely because a new engine is faster if results could change.

### Logic/Constraints

The semantic version may specify:

- Closed-world or open-world assumption.
- Negation semantics.
- Uniqueness constraints.
- Integer domain bounds.
- Objective tie-breakers.

If a new solver returns a different solution that still satisfies all constraints and the objective, that can be valid when the contract does not require a unique solution. If deterministic output is required, define a tie-breaker.

### Desired State

Schema and semantic versions govern:

- Field defaults.
- Ownership.
- Merge/patch behavior.
- Deletion semantics.
- Drift detection.
- Reconcile retries.
- Convergence criteria.

A change in defaults or merge rules can cause the controller to create or delete resources even when the YAML source has not changed.

## 20. Testing Version Evolution

A versioning test suite needs multiple layers.

### Parser Compatibility Tests

- Old documents still parse with the new parser if compatibility is promised.
- New syntax parses into the right AST.
- Deprecated syntax emits warnings.
- Removed syntax fails with clear source locations.
- Precedence and associativity are verified with AST golden tests.

### Schema Compatibility Tests

- Required/optional fields.
- Unknown-field policy.
- New enum values.
- Rename aliases.
- Type conversions.
- Nested schemas/references.
- Null and missing values.

### Semantic Regression Tests

- Same inputs, old policy, and old semantic profile must yield published outputs.
- `NULL`/missing/defaults.
- Precision, rounding, units, and currencies.
- Timezones, event time, and boundaries.
- Ordering, duplicates, and collection semantics.
- Side effects, retries, and idempotency.

### Migration Tests

- Single-step version migrations.
- Direct and chained migrations.
- Idempotency.
- No loss of metadata.
- Old/new field mismatches.
- Missing uninferable information.
- Rollback or preservation of original source documents.

### Engine Compatibility Tests

- Engine advertises accurate capabilities.
- Engine rejects unsupported versions.
- Router picks a qualified engine.
- Fallbacks are recorded.
- Same semantic profile produces equivalent outcomes across backends.
- Shadow evaluation produces no side effects.

## 21. Golden Tests, Differential Tests, and Conformance Suites

A conformance suite is a standard set of examples every parser/engine version must execute accurately.

Example fixture:

~~~text
case: null-age-negation
syntaxVersion: 1
semanticProfileVersion: 1
input:
  customer.age: null
expression:
  NOT (customer.age >= 18)
expected:
  UNKNOWN
~~~

Every engine claiming to support semantic version 1 must return the outcome specified by this fixture.

### Golden Tests

Store:

- DSL source.
- Parsed AST or canonical IR.
- Schema/type-check results.
- Execution results.
- Diagnostic metadata if needed.

Golden tests catch unintended parser or compiler changes.

### Differential Tests

Run the same document and inputs across:

- Reference interpreter.
- SQL backend.
- Java backend.
- Old engine version.
- New engine version.

Compare according to declared semantics. If a backend produces a different output order when the contract does not mandate order, normalize appropriately; if order is part of the contract, preserve it in comparisons.

### Do Not Use Golden Files as the Sole Source of Truth

Golden outputs can also be generated from bugs. Combine hand-calculated tests, reference implementations, invariants, and business reviews to avoid locking in faulty behavior.

## 22. Deprecation and Construct Lifecycles

A syntax form or schema field should not be deleted immediately after introducing a replacement.

A lifecycle can consist of:

1. **Proposed:** designed and under discussion.
2. **Experimental:** trial use, no stability guarantees.
3. **Stable:** clear contract and version policy.
4. **Deprecated:** still supported, replacement recommended.
5. **Removed:** rejected by new parsers/schemas.

When deprecating, publish:

- Which construct is deprecated.
- Version when warnings start.
- Recommended replacement.
- Whether automatic migration exists.
- Planned removal timeline.
- Which engines still support it.

### Warnings Must Show How to Fix

~~~text
WARNING DSL-SYN-014
order.total >= 500000 uses an implicit currency.
Use order.total >= 500000 VND.
The old form remains supported in syntax v1.
~~~

A generic "syntax deprecated" message does not help policy authors fix the issue properly.

## 23. Release Notes and Provenance

Each DSL/engine release should document:

- Supported document/schema/syntax/semantic versions.
- New constructs.
- Deprecated/removed constructs.
- Changes to defaults or type rules.
- Changes to `NULL`, time, numeric, or ordering semantics.
- Bug fixes that may alter outputs.
- Migration tools and limitations.
- New or removed capabilities.
- Engine compatibility matrix.

Execution records should store provenance:

~~~text
documentId
documentRevision
documentFormatVersion
schemaVersion
syntaxVersion
semanticProfileVersion
sourceSchemaVersion
engineName
engineVersion
backend
planId
configurationVersion
executedAt
~~~

For auditable data, provenance makes it possible to reproduce results: which document, source schema, semantic profile, and engine processed it.

## 24. Process for Designing a DSL Change

1. Classify whether the change belongs to document format, schema, syntax, or semantics.
2. Document the rationale and current behavior.
3. Write before/after examples with expected results.
4. Evaluate backward, forward, source, semantic, and wire compatibility.
5. Determine how old consumers/engines handle the new field or syntax.
6. Decide version bumps and the compatibility window.
7. Write parser/schema/type/semantic tests.
8. Write migrations with explicit source/target versions and dry-run support.
9. Run conformance and differential tests.
10. Publish capabilities and the support matrix.
11. Roll out via expand-contract or canary.
12. Monitor mismatches, error rates, fallbacks, and migration progress.
13. Remove old constructs only after the compatibility window closes and consumers are confirmed.
14. Record provenance and release notes.

## 25. Versioning Review Checklist

- Are document format, schema, syntax, and semantics separated?
- Is the source data schema version recorded?
- Are policy revisions independent of language versions?
- Are rules for defaults, `NULL`, missing, and unknown fields explicit?
- Are units, currencies, precision, rounding, and timezones covered in the contract?
- Are precedence changes treated as syntax breaking changes?
- Does the optimizer preserve observable semantics?
- Do engines advertise supported versions and capabilities?
- Does a producer/consumer/engine version matrix exist?
- Do migrations have source/target versions, dry-runs, audits, and idempotency?
- Do migrations fail when uninferable information is missing?
- Does rollout include expand, migrate/observe, and contract?
- Does shadow mode prevent side effects?
- Does the conformance suite include golden, reference, and differential tests?
- Do deprecation warnings specify replacements and removal schedules?
- Is execution provenance sufficient to reproduce results?

## Conclusion

Safe DSL evolution requires separating versions for document format, schema, syntax, and semantics. Schema defines accepted structures; syntax defines how expressions are written and parsed; semantics determines what expressions actually mean when the engine executes. Field or grammar changes may preserve results, whereas changes to defaults, `NULL`, units, rounding, time, or ordering can alter legacy policy behavior even without source edits. Therefore, explicit versions, compatibility matrices, canonical IR, controlled migrations, capability negotiation, expand-contract rollouts, and conformance tests are essential. When execution records capture full document revisions, schemas, syntax, semantic profiles, and engine versions, teams can upgrade engines while still explaining and reproducing outcomes for published specifications.
