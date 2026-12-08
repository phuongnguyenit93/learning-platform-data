# Comparison and Diff in DSLs

During persistence and exchange of models in a Domain-Specific Language (DSL), a system often needs to know where two versions differ. Models may be stored as DSL text, JSON, YAML, XML, serialized ASTs, or an intermediate format. When users modify a rule, upgrade a schema, import a new configuration, or synchronize data between services, comparison helps pinpoint exactly what changed.

**Comparison** is the process of determining the degree of similarity and difference between two documents or models. A **diff** is a representation of those differences in a form that can be read, stored, applied, or exchanged. A diff may indicate added and removed text lines, or describe structural changes such as adding a field, changing an attribute type, editing a rule condition, or deleting a workflow step.

For DSLs, text comparison alone is often insufficient. Two files may differ in whitespace yet carry the exact same meaning; conversely, a small change in an expression can alter business behavior significantly. Therefore, a system must choose the right level of comparison: text, structure, data types, or domain semantics. Understanding this distinction is essential for reviewing, synchronizing, merging, and versioning models safely.

## 1. What are comparison and diff?

### 1.1. Comparing two versions

Suppose a rule is stored in two versions:

~~~text
rule MemberDiscount {
    when customer.tier == GOLD
    then applyDiscount(order, 0.10)
}
~~~

Later version:

~~~text
rule MemberDiscount {
    when customer.tier == GOLD
         and order.total >= 1000000 VND
    then applyDiscount(order, 0.15)
}
~~~

A comparison can tell us:

- A new condition was added.
- The discount rate changed from `0.10` to `0.15`.
- The rule name and action remained unchanged.

This information is far more useful than merely knowing two files have different hashes.

### 1.2. Diff as the output of comparison

Diffs typically represent changes using operations:

- Add: insert an element or content fragment.
- Remove: delete an element or content fragment.
- Replace: swap one value for another.
- Move: relocate an element if the format and algorithm support tracking it.
- Rename: change the name of an identifier or resource.
- Change: modify an attribute or metadata.

In text diffs, operations are usually expressed as added and deleted lines. In structural diffs, they can be expressed via paths to nodes or properties.

### 1.3. Equality has more than one meaning

Two documents can be considered equal under multiple criteria:

| Comparison level | Question | Example |
|---|---|---|
| Byte | Are the byte contents identical? | Different line endings cause bytes to differ |
| Text | Are character strings identical? | Differing whitespace or comments |
| Structural | Do syntax or data trees share the same structure? | JSON with different key order yet identical object |
| Type | Are types, fields, and signatures identical? | Changing `Integer` to `Decimal` |
| Semantic | Do programs behave equivalently under the model considered? | Two syntactically different expressions yielding the same result |
| Business domain | Do business rules have the same impact? | Increasing a discount rate changes entitlements |

No single comparison suits every purpose. Tools must clarify which level they are comparing at.

## 2. Why are diffs needed for DSLs?

### 2.1. Reviewing model changes

When a team modifies a DSL, reviewers need to understand which rules, schemas, workflows, or queries are affected. Diffs focus attention on changed regions and reduce the need to re-read entire documents.

### 2.2. Tracking history

Diff history helps answer:

- Who changed the rule?
- When did the change happen?
- What were the old and new values?
- Which changes were approved?
- Which version is currently deployed?

### 2.3. Synchronizing across environments

A model may be developed locally, tested in staging, and deployed to production. Diffs compare configurations across environments to detect drift.

### 2.4. Detecting unintended changes

Regenerating code or upgrading a generator can produce massive diffs. Structural comparison separates actual model changes from changes caused by formatters, serializers, or tool versions.

### 2.5. Supporting migrations

When a schema changes, the system must know which fields were added, deleted, retyped, or renamed. Structural diffs can supply input for a migration planner.

### 2.6. Controlling compatibility

API or schema diffs help spot changes that might break consumers, such as removing a required field, changing a return type, or altering an enum's meaning.

### 2.7. Supporting merges and collaboration

Multiple people can edit the same DSL document. Diff and merge identify independent change regions and places requiring conflict resolution.

## 3. Types of diffs

### 3.1. Text diff

Text diff compares text content line by line or character by character. It works well for:

- Reviewing DSL files in Git.
- Checking template changes.
- Comparing logs or documentation.
- Inspecting formatting and comment differences.

Example:

~~~diff
 rule MemberDiscount {
     when customer.tier == GOLD
-    then applyDiscount(order, 0.10)
+    then applyDiscount(order, 0.15)
 }
~~~

Text diff does not need to understand the DSL grammar. However, it can generate substantial noise if formatting changes or elements are reordered.

### 3.2. Line diff

Line diff treats each line as a unit. It is readable and standard in version control systems. Its weakness is that a long line containing multiple expressions can report an overly broad change.

### 3.3. Word or token diff

Token diff splits lines into words, tokens, or symbols. It can highlight small changes within a line:

~~~text
applyDiscount(order, [-0.10-]{+0.15+})
~~~

Token diff is helpful when the DSL has stable syntax and clearly recognizable names and literals.

### 3.4. AST diff

AST diff compares two abstract syntax trees. It can identify:

- Adding or deleting declarations.
- Changing literals.
- Adding conditions.
- Changing operators.
- Modifying function calls.
- Moving nodes within the structure.

AST diff ignores non-structural differences such as whitespace or comments if the parser omits them from the AST.

### 3.5. Model diff

Model diff compares resolved domain objects, such as entities, fields, rules, actions, workflow states, or API operations.

Example:

~~~text
Entity: Customer
  Field added:
    loyaltyLevel: LoyaltyLevel
  Field changed:
    email: String -> Optional<String>
~~~

Model diff can be easier for domain experts to understand than AST diff because it uses domain concept names.

### 3.6. Semantic diff

Semantic diff attempts to describe changes in meaning or behavior. For example:

- Rule eligibility condition became stricter.
- Discount rate increased.
- Workflow permits an additional state transition path.
- An API no longer accepts a class of inputs.

Semantic diff requires knowledge of the language and domain. It cannot always prove two programs equivalent in all cases.

### 3.7. Binary diff

Binary diff compares binary artifacts such as bytecode, compressed archives, or compiled packages. It is useful for artifact distribution yet usually hard to explain changes at the DSL level.

A system can use binary diff for bandwidth-efficient transmission while providing model diff so reviewers understand the content.

## 4. Choosing the right comparison level

### 4.1. Purpose determines diff type

| Purpose | Appropriate diff type |
|---|---|
| Inspect character changes | Byte or text diff |
| Review DSL in pull requests | Text diff combined with token diff |
| Identify schema changes | Structural or model diff |
| Generate migrations | Schema-aware diff |
| Assess business impact | Semantic diff |
| Verify release artifacts | Binary hash or binary diff |
| Merge concurrent edits | Three-way structural diff where possible |

### 4.2. Do not discard text diff

Structural diff does not completely replace text diff. Comments, inline documentation, formatting, or annotations may matter to authors even if omitted from the semantic model.

A good review tool can present multiple layers: structural changes in one panel and textual changes in another.

### 4.3. Diffs must disclose limitations

If a semantic diff only detects certain classes of changes, the interface must make that clear. Never present a limited analysis result as proof that two programs are completely equivalent.

## 5. Normalization before comparison

### 5.1. Why normalize?

Two documents may differ in form yet share identical structure:

~~~text
{"name":"Customer","active":true}
~~~

~~~text
{
  "active": true,
  "name": "Customer"
}
~~~

If the format is a JSON object, key order carries no meaning. Text diff reports multiple changes, while structural diff can conclude both objects are identical.

### 5.2. Canonicalization

Canonicalization converts documents into a standard form before comparison. Steps may include:

- Normalizing encoding.
- Normalizing line endings.
- Normalizing insignificant whitespace.
- Sorting map keys if order does not matter.
- Standardizing numeric or date representations per rules.
- Normalizing names or Unicode per policy.
- Normalizing order of elements lacking semantic ordering.

Canonicalization must follow the specification. Never sort a list if element order is meaningful.

### 5.3. Formatters and canonical serializers

Formatters present content for humans. Canonical serializers produce stable representations for comparison, hashing, or exchange. Both tools may share rules, yet their goals are not identical.

Formatters may prioritize readability; canonical serializers prioritize determinism and unambiguity.

### 5.4. Normalizing comments

Comments may:

- Have no semantic effect.
- Contain metadata such as owner, issue, or deprecation.
- Be part of reviewable documentation.
- Be used by tools to steer generators.

Do not strip comments before diffing if comments carry metadata or process significance.

### 5.5. Normalizing numbers and units

Representations `1.0` and `1.00` may share the same numeric value yet differ in declared precision. `1000 ms` and `1 s` may represent equal quantities yet preserve different original units. Normalization must know whether the DSL treats scale and units as metadata.

### 5.6. Unicode and names

Two name strings may have different Unicode representations yet look identical. Canonicalization can normalize to a chosen Unicode form, yet must preserve name-distinction policies and avoid conflating identifiers that the DSL treats as distinct.

## 6. Comparing AST structures

### 6.1. ASTs are trees

An AST represents a program using nodes with parent-child relationships. Example:

~~~text
Rule
  name: MemberDiscount
  condition:
    And
      Equals
        MemberAccess(customer, tier)
        EnumValue(GOLD)
      GreaterOrEqual
        MemberAccess(order, total)
        MoneyLiteral(1000000, VND)
  action:
    Call(applyDiscount)
      Argument(order)
      Argument(DecimalLiteral(0.15))
~~~

AST diff compares node types, attributes, and child nodes. It can point out a newly added condition rather than merely showing changed lines.

### 6.2. Node identity

To track a node across two versions, the system must determine which node corresponds to which. Relying on tree position can be unstable when a node is inserted earlier.

Strategies may include:

- Stable IDs stored in the model.
- Identifier names and namespaces.
- Node kind plus key attributes.
- Structural paths.
- Content and context matching.

No single strategy always works. For entities with unique names, the name can serve as a good key. For anonymous expressions, combine structure and position.

### 6.3. Structural matching

Matching algorithms locate corresponding nodes based on:

- Node kind.
- Name and attributes.
- Type.
- Parent-child relationships.
- Neighboring nodes.
- Expression content.

A good algorithm avoids misclassifying a moved node as deleted and re-added.

### 6.4. Additions, deletions, and modifications

Example model diff:

~~~text
Rule MemberDiscount
  + condition: order.total >= 1000000 VND
  ~ action.rate: 0.10 -> 0.15
~~~

The `+` symbol denotes addition; `~` denotes modification. Exact formatting depends on the tool.

### 6.5. Moving nodes

If a field is moved from one position to another while keeping the same ID, the diff can recognize it as a move. Without an ID, the algorithm may not distinguish a move from a remove and add.

### 6.6. Renaming

Renaming an entity or field can be interpreted as:

- Deleting the old name and adding a new name.
- Renaming a node with stable identity.

Recognizing renames is vital because migrations need to know whether legacy data requires name mapping.

## 7. Identity and stable keys in models

### 7.1. Why names are not always enough

Names can change, collide across namespaces, or be reused after deletion. If a name is the sole identifier, a single rename can cause the system to view the old object as vanished and a brand-new object as created.

### 7.2. Stable IDs

A model can store an ID independently of the name:

~~~yaml
id: customer-field-42
name: loyaltyLevel
type: LoyaltyLevel
~~~

When renamed:

~~~yaml
id: customer-field-42
name: membershipLevel
type: LoyaltyLevel
~~~

The diff can recognize the same field being renamed.

### 7.3. IDs in interchange models

Stable IDs must:

- Be unique within the defined scope.
- Remain unchanged across renames if referring to the same object.
- Not be reused arbitrarily after deletion.
- Have a generation rule when importing documents lacking IDs.
- Have handling when two branches generate the same ID independently.

### 7.4. Auto-generated IDs

UUIDs or random IDs ensure uniqueness yet make diffs hard to read if regenerated on every parse. IDs should be persisted in the source or generated by a deterministic rule where appropriate.

### 7.5. Composite keys

Some models use a combination of module, object kind, and name as a key. This is readable, yet renaming changes the key. If identity must be tracked across renames, a dedicated ID should be used.

## 8. Comparing schemas and typed data

### 8.1. Schema diff

Schema diff focuses on data structure:

- Adding or deleting entities.
- Adding or deleting fields.
- Changing types.
- Changing nullable or required status.
- Changing defaults.
- Changing constraints.
- Changing primary keys or relationships.

Example:

~~~text
Customer
  + loyaltyLevel: LoyaltyLevel
  ~ email: String -> Optional<String>
  - legacyCode: String
~~~

### 8.2. Compatible and breaking changes

Not all schema changes have the same impact:

| Change | Typical compatibility |
|---|---|
| Add optional field with default | Usually compatible with old readers if format supports |
| Add required field without default | Can break old producers |
| Remove field | Can break consumers reading the field |
| Rename field | Usually breaking without aliases |
| Widen field type | Possibly compatible depending on type system and serializer |
| Change nullable to required | Can break old data |
| Replace enum with different value set | Can break consumers handling exhaustively |

Compatibility must consider producers, consumers, stored data, and runtime versions.

### 8.3. Schema evolution

Schema evolution is the process of changing schemas over time while managing existing data and consumers. Diffs serve as input to determine needed migrations.

For example, changing `email` from required `String` to `Optional<String>` may require:

- Updating generated models.
- Updating validation.
- Updating consumers.
- Defining how legacy data is read.
- Updating API documentation.

### 8.4. Default values

Adding a default can let old data be read under a new schema. However, defaults must have stable semantics. A default depending on current time or current user is not always safe to apply when re-reading historical data.

### 8.5. Enum diffs

Adding an enum value can expose old consumers to unknown values. Deleting an enum value can render stored data invalid. Diffs should list each added, deleted, or renamed value.

## 9. Semantic comparison

### 9.1. Different syntax, potentially identical meaning

Two expressions:

~~~text
amount >= 100
~~~

~~~text
not (amount < 100)
~~~

can be equivalent if the type system and comparison semantics follow standard two-valued logic without `null` or `unknown`. If the DSL has three-valued logic, they may not be equivalent in all cases.

### 9.2. Normalizing expressions

A semantic diff can normalize expressions into an IR or intermediate logical form before comparison—for example, stripping redundant parentheses or normalizing literals.

However, expression transformations must be proven semantics-preserving within the DSL's type system.

### 9.3. Semantic equivalence is hard to prove

Determining whether any two arbitrary programs behave identically across all inputs can be very hard, or even undecidable in sufficiently expressive languages.

Thus, practical semantic diffs typically rely on local rules and heuristics:

- Comparing ASTs after normalization.
- Comparing IRs.
- Detecting operator or literal changes.
- Analyzing conditions and control flow.
- Evaluating against a test suite or sample datasets.

Results should be presented as detected categories or degrees of change rather than absolute claims of equivalence.

### 9.4. Changes in business behavior

Example:

~~~text
when order.total >= 1000000 VND
then freeShipping()
~~~

changed to:

~~~text
when order.total >= 500000 VND
then freeShipping()
~~~

Structural diff reports that the literal threshold changed. Semantic diff can interpret that the range of orders eligible for free shipping broadened.

### 9.5. Context sensitivity

A rule can have identical text yet yield different outcomes when:

- The schema changes.
- Built-in functions change.
- Default currency or timezone changes.
- Permissions or runtime context change.
- The engine version changes.

Therefore, semantic comparison should record relevant dependency versions and context.

## 10. Operation-based diffs and patches

### 10.1. Diffs and patches differ

A diff describes differences. A patch is a set of operations applicable to a document or model to transform the old version into the new version.

A patch may contain:

~~~text
ADD    /rules/MemberDiscount/condition/and
REPLACE /rules/MemberDiscount/action/rate 0.10 -> 0.15
~~~

Paths must be defined according to the data format or model.

### 10.2. JSON Patch

JSON Patch is a standard format representing operations on JSON documents, typically including `add`, `remove`, `replace`, `move`, `copy`, and `test`.

Illustrative example:

~~~json
[
  {
    "op": "replace",
    "path": "/rules/MemberDiscount/rate",
    "value": 0.15
  },
  {
    "op": "add",
    "path": "/rules/MemberDiscount/conditions/1",
    "value": {
      "field": "order.total",
      "operator": ">=",
      "value": 1000000
    }
  }
]
~~~

JSON Patch operates on JSON structure. If a DSL has custom semantics, the system still needs to validate the patch after applying it.

### 10.3. JSON Merge Patch

JSON Merge Patch is a way to express JSON updates via object structures. It can be simple for property updates, yet its handling of `null` deletions and array limitations must be understood per the specification.

Do not choose Merge Patch if precise manipulation of individual array elements or `move` operations are needed.

### 10.4. Conditional patches

A patch can require the old value to match expectations before replacing:

~~~text
TEST /rules/MemberDiscount/rate == 0.10
REPLACE /rules/MemberDiscount/rate = 0.15
~~~

This prevents a patch from accidentally applying to an already modified version.

### 10.5. Atomic patches

If a patch has multiple operations, the system must decide whether to apply all or none. For models with interdependencies, partial updates can leave an invalid state.

### 10.6. Idempotent patches

A patch is idempotent when repeated application yields the same final state. Not every `add` operation is idempotent. If network retries are needed, include version checks or operation IDs to avoid inserting elements twice.

## 11. Merging and three-way diff

### 11.1. Two-way diff

Two-way diff compares two versions A and B. It identifies differences, yet cannot necessarily tell who changed what or which original version the edits started from.

### 11.2. Three-way merge

Three-way merge uses:

- Base: the common original version.
- Ours: the version edited on the current branch.
- Theirs: the version edited on another branch.

The goal is to combine independent changes and detect conflicts where both sides modified the same part in ways that cannot merge automatically.

~~~mermaid
flowchart TD
    A["Base"] --> B["Ours"]
    A --> C["Theirs"]
    B --> D["Three-way merge"]
    C --> D
    D --> E["Merged result"]
    D --> F["Conflict report"]
~~~

### 11.3. Independent changes

Base has two fields `name` and `email`. Ours changes `name`; Theirs changes `email`. Since these two changes are independent, the merge can keep both.

### 11.4. Same-property conflicts

If Ours changes `rate` from `0.10` to `0.15` and Theirs changes `0.10` to `0.20`, the system cannot pick a result automatically without a business policy. This is a conflict requiring human resolution.

### 11.5. Structural conflicts

One branch deletes a field while the other branch changes that field's type. This is a delete-modify conflict. Structural merge must recognize node identity and present full context.

### 11.6. Rename conflicts

Two branches may rename the same entity to two different names. With stable IDs, the system knows it is the same entity and reports a rename conflict. Relying only on names, the system might mistake it for deletions and additions.

### 11.7. Do not auto-merge when semantics are unclear

If two separate changes produce a model violating invariants when combined, the merge must run semantic validation on the outcome. A structurally successful merge does not guarantee a valid model.

## 12. Path-based diffs and interchange formats

### 12.1. Path-based diff

Structural diffs typically pinpoint paths to changed parts:

~~~text
/entities/Customer/fields/email/type
/rules/MemberDiscount/action/rate
/workflows/Order/states/PAID/transitions
~~~

Paths help tools navigate to nodes and apply patches.

### 12.2. JSON Pointer

If models are serialized as JSON, JSON Pointer can indicate positions within the structure. Paths must escape special characters properly per the standard.

### 12.3. XML and XPath

For XML, tools can use XPath or element IDs to identify nodes. XML namespaces must be handled accurately during comparison.

### 12.4. YAML

YAML has its own syntax and data types. A parser can convert YAML into an object model before structural comparison. Pay attention to anchors, aliases, scalar typing, and how serializers represent values.

### 12.5. Textual DSLs

For DSLs with custom grammars, parse into an AST or model before generating structural diffs. Avoid trying to handle all changes via regex, as nested structures and literals make text rules brittle.

### 12.6. Diff formats must be versioned

If diffs are saved or sent via an API, the diff schema needs a version. Consumers must know the meaning of corresponding operations, paths, IDs, and metadata.

## 13. Human-readable diff formatting

### 13.1. Grouping in display

A report can group changes:

~~~text
Model: Customer
  Added
    loyaltyLevel: LoyaltyLevel
  Modified
    email: String -> Optional<String>
  Removed
    legacyCode: String

Rule: MemberDiscount
  Modified
    condition: added order.total >= 1000000 VND
    action.rate: 0.10 -> 0.15
~~~

### 13.2. Impact levels

Diffs can classify changes by impact:

- Informational: comment or formatting changes.
- Compatible: changes not breaking consumers under chosen rules.
- Potentially breaking: requires inspecting consumers or legacy data.
- Breaking: changes guaranteed to break compatibility per the contract.

Impact level depends on producer/consumer versions and system policy. Do not label breaking solely based on operation name without considering context.

### 13.3. Summary and detail

An interface can display counts of added, deleted, and modified nodes at the top of the report, then allow expanding each change. Summaries should not replace detailed lists or obscure critical changes.

### 13.4. Displaying sensitive values

If a model contains secrets or personal data, diffs must mask values or show only changed status. Never expose old and new secrets in logs or broadly accessible reports.

## 14. Text diff algorithms

### 14.1. Longest Common Subsequence

A classic algorithm for comparing two line sequences is finding the Longest Common Subsequence (LCS). Lines inside the LCS are considered unchanged; remaining lines are classified as additions or deletions.

### 14.2. Myers diff

Myers' algorithm finds a short edit script in terms of insertions and deletions between two sequences. It is widely used in text diff tools.

### 14.3. Token-based diff

For long lines, tools can tokenize into words or symbols and run comparison on token sequences. This highlights modified regions more accurately.

### 14.4. Heuristics

Some tools apply heuristics to balance quality and speed, such as prioritizing structurally similar lines or nearby regions.

Heuristics can produce varying outputs in ambiguous cases. The displayed diff is not necessarily a single provably optimal transformation.

### 14.5. Computational cost

For very large documents, full comparison can consume significant time and memory. One can:

- Partition documents by module or section.
- Use hashes to skip identical parts.
- Use stable IDs to match corresponding nodes.
- Diff only changed regions.
- Limit displayed detail count.

## 15. Structural diff algorithms

### 15.1. Comparing nodes by kind and attributes

For each matched node, the algorithm compares:

- Node kind.
- ID or key.
- Name.
- Type.
- Scalar attributes.
- List of child nodes.

If node kinds differ, it can be treated as a replace. If same kind but differing attributes, generate change operations for those attributes.

### 15.2. Comparing lists

Lists may be:

- Order-significant, such as workflow step order.
- Unordered, such as a set of permissions.
- Keyed, such as a list of fields keyed by ID.

The algorithm must know collection semantics to decide whether to compare by index, key, or content.

### 15.3. Sequence alignment

For ordered lists, sequence alignment pairs old and new elements. Inserting an element at the beginning should not cause all subsequent elements to be reported as replaced if they still correspond.

### 15.4. Tree edit distance

Tree edit distance is a family of algorithms computing the transformation cost between two trees via inserting, deleting, and editing nodes. It can be useful for AST diff, though cost depends on tree size and chosen algorithm.

### 15.5. Node hashing

One can hash the normalized content of a node and its children. If hashes match, the subtree can be skipped quickly. Hashing is an effective filter, yet should not replace exact comparison when collision-free guarantees are required.

### 15.6. Combining IDs and structure

Stable IDs identify objects; structure confirms content. Combining both is typically more resilient than relying solely on position or name.

## 16. Comparison and diff in Git

### 16.1. Git diff at the text level

Git stores file snapshots and displays line-based text diffs. It works very well for reviewing text-based DSLs.

### 16.2. Auto-generated files

If a DSL or schema generates many artifacts, a repository may store:

- DSL source only.
- DSL source and generated source.
- Source alongside compiled artifacts.

Each choice has trade-offs. Committing generated code can yield large diffs, yet reviewers see exact outputs. Not committing requires builds to reproduce artifacts deterministically at the right version.

### 16.3. Custom diff drivers

Git allows configuring custom diff tools for specific file types. A DSL can use a formatter or structural diff tool to display syntactic differences.

### 16.4. Merge drivers

A format can use a specialized merge driver to merge structures. The driver must handle conflicts and never arbitrarily pick data when two changes conflict semantically.

### 16.5. Reviewing semantic changes

Pull requests can present text diffs alongside model diff reports. Reviewers can inspect both writing style and structural impact.

## 17. Version comparison and history management

### 17.1. Snapshots

A snapshot stores the complete state of a model at a point in time. Comparing two snapshots reveals differences, yet requires metadata to identify sources and versions.

### 17.2. Change logs

A change log records events or operations that occurred:

~~~text
2026-11-01: Added Customer.loyaltyLevel
2026-11-03: Changed MemberDiscount.rate to 0.15
2026-11-05: Removed legacyCode
~~~

Change logs are readable yet not necessarily sufficient to reconstruct state if exact operations or ordering are missing.

### 17.3. Event sourcing and model snapshots

A system can store events modifying a model and periodically take snapshots. Upon recovery, it loads a snapshot and applies subsequent events.

Events need versions, ordering, identifiers, and replay policies. Snapshot diffs remain useful for verifying post-replay results.

### 17.4. Provenance

Diffs should be able to record:

- Source version.
- Author or actor.
- Timestamp.
- Diff-generating tool.
- Schema version.
- Commit or revision ID.
- Relevant environment and context.

Metadata aids investigation when a change is auto-generated or synced across multiple systems.

### 17.5. Storing diffs or snapshots?

Snapshots allow reading current state directly. Diffs save space for small changes yet require an exact base to apply. Many systems combine both.

## 18. Synchronization and conflict detection

### 18.1. Optimistic concurrency

When a client reads a model at version 12 and submits a patch, the server can require the current version to still be 12. If the model has reached version 13, the server rejects the patch or asks the client to re-merge.

### 18.2. ETags or revisions

A document can carry an ETag, hash, or revision number. Clients submit conditional updates based on the read revision to avoid overwriting newer changes.

### 18.3. Bidirectional synchronization

When both local and remote have changes, a common base is needed to distinguish:

- Local-only changes.
- Remote-only changes.
- Identical changes on both sides.
- Conflicting changes.

### 18.4. Last-write-wins

A policy taking the newest record can be simple, yet easily drops valid changes when two people edit independently. It is only suitable when the domain accepts those semantics or data can be regenerated.

### 18.5. Conflict resolution

Conflicts can be resolved by:

- Choosing one side.
- Combining manually.
- Applying domain rules.
- Running a merge tool.
- Requiring authorized approval.

For rule or access-permission changes, automatically picking one side can have severe consequences; policies and audit trails are needed.

## 19. Diffs and migrations

### 19.1. From schema diff to migration plan

A schema diff can be translated into a migration plan:

~~~text
ADD COLUMN customers.loyalty_level
RENAME COLUMN customers.legacy_code TO customers.external_code
ALTER COLUMN customers.email DROP NOT NULL
~~~

These statements are illustrative only. Actual migrations must follow the specific DBMS and data policies.

### 19.2. Changes requiring data migration

Renaming a field may require moving data. Changing types may require value conversion. Deleting a field may require verifying data is no longer in use.

### 19.3. Automatic and manual migrations

Some changes can generate automatic migrations, such as adding a nullable field. Others require manual logic, such as splitting `fullName` into `firstName` and `lastName`.

Diff tools should classify automation levels and never auto-generate destructive migrations without an explicit policy.

### 19.4. Dry-run migrations

A dry run can report:

- Number of affected records.
- Unconvertible values.
- Data that will be deleted or transformed.
- Operations requiring downtime.
- Whether rollback is feasible.

### 19.5. Rollback

Not all migrations are reversible. If a field is dropped or values are rounded, original data may be lost. Migration plans must state rollback capability and backup requirements.

## 20. Security when generating and applying diffs

### 20.1. Diffs can expose data

A diff report may show old and new secrets, tokens, personal info, or internal configuration. Apply masking based on field type and viewer permissions.

### 20.2. Checking access permissions

Not everyone who can read a document has permission to view every field. Structural diffs must enforce permissions at both node and value levels to avoid leaks via change reports.

### 20.3. Untrusted patches

Patches received from clients or external systems must be validated:

- Are paths within permitted scopes?
- Are operations valid?
- Do value types match?
- Can protected fields be modified?
- Does the patch introduce cycles or invalid states?

### 20.4. Preventing replay and misapplied versions

Patches should bind to a base revision or hash. If applied to a different base, the system must reject or require re-merging.

### 20.5. Resource limits

Documents may be huge or intentionally crafted to make diffing slow. Limit size, depth, node count, and processing time.

### 20.6. Auditing

Patch application should record actor, timestamp, base revision, outcome, and operations. Audit logs must be protected against unauthorized tampering.

## 21. Performance and scalability

### 21.1. Skipping unchanged content via hashes

Hashes of normalized content can quickly identify unchanged sections. When hashes match, deep structural comparison can be skipped under the assumption of trustworthy hashes and proper collision handling.

### 21.2. Splitting by module or subtree

Large models can be split into modules, entities, or rules. Partial diffing bounds computation regions and simplifies display.

### 21.3. Incremental diff

If the system already knows which region changed, it can compute diffs only for the affected subtree. This is useful in IDEs and frequent synchronization systems.

### 21.4. Lazy rendering

A report with thousands of changes does not need to render all details immediately. Display summaries and load details as the user expands groups.

### 21.5. Bounding heuristics

Complex structural matching can be CPU-intensive. Set thresholds to fall back to simpler diffs and inform the user that matching accuracy may be lower.

### 21.6. Measurement

Measure:

- Parse time for both versions.
- Canonicalization time.
- Matching time.
- Number of nodes compared.
- Number of operations generated.
- Memory consumed.
- Serialization and rendering time.

These metrics pinpoint bottlenecks rather than blindly optimizing the whole algorithm.

## 22. Testing comparison and diff tools

### 22.1. Equality tests

Identical documents, differently formatted documents with the same structure, and documents with different comments must return results per the chosen comparison level.

### 22.2. Add, remove, and modify tests

Create fixtures containing:

- Adding a field.
- Deleting a rule.
- Changing a type.
- Editing a literal.
- Adding a child node.
- Moving an element.
- Renaming with a stable ID.

### 22.3. Collection order tests

Verify ordered collections diff by position, while sets or maps compare by key when semantics specify.

### 22.4. Patch round-trip tests

Given documents A and B:

1. Generate a diff or patch from A to B.
2. Apply the patch to a copy of A.
3. Normalize the result.
4. Compare with B.

The result must be equivalent per the chosen criteria.

### 22.5. Three-way merge tests

Verify independent changes combine, same-field changes report conflicts, delete-modify is detected, and merged outputs pass semantic validation.

### 22.6. Compatibility tests

Different schema versions must be compared per compatibility rules. Test both old producers with new consumers and new producers with old consumers if required by the system.

### 22.7. Sensitive data tests

Confirm secrets and protected fields do not appear in diffs for unauthorized viewers.

### 22.8. Large document and malformed input tests

Test size limits, depth limits, invalid nodes, Unicode, encoding, and truncated files.

## 23. Comprehensive example: comparing two versions of an order model

Old version:

~~~yaml
entity: Order
fields:
  - name: id
    type: OrderId
    required: true
  - name: total
    type: Money
    required: true
  - name: note
    type: String
    required: false
rules:
  - id: free-shipping
    condition: total >= 1000000 VND
    action: freeShipping
~~~

New version:

~~~yaml
entity: Order
fields:
  - name: id
    type: OrderId
    required: true
  - name: total
    type: Money
    required: true
  - name: note
    type: Optional<String>
    required: false
  - name: channel
    type: SalesChannel
    required: true
rules:
  - id: free-shipping
    condition: total >= 750000 VND and channel == ONLINE
    action: freeShipping
~~~

### 23.1. Text diff

Text diff shows the `type` line of `note` changing, a `channel` field added, and the rule condition modified. If the serializer reorders keys, the text diff may look larger than the actual changes.

### 23.2. Structural diff

~~~text
Entity Order
  Modified field:
    note:
      type: String -> Optional<String>
  Added field:
    channel: SalesChannel
  Modified rule:
    free-shipping.condition:
      added predicate: channel == ONLINE
      threshold: 1000000 VND -> 750000 VND
~~~

### 23.3. Compatibility assessment

Changing `note` from `String` to `Optional<String>` may require consumer updates. Adding required `channel` can break old data without a default or migration. Lowering the free-shipping threshold alters business outcomes.

### 23.4. Migration plan

A plan might:

1. Add the `channel` column.
2. Assign values to existing records or allow an undetermined state during transition.
3. Update consumers to read `note` as `Optional`.
4. Deploy the new rule.
5. Verify results on test data.

### 23.5. Merging two independent changes

Suppose one branch adds the `channel` field while another modifies the threshold. Structural three-way merge can combine both changes if they do not conflict, then run semantic validation on the resulting model.

## 24. Common pitfalls

### 24.1. Using text diff for everything

Text diff can report noisy surface differences while missing structural meaning. For schemas or domain models, supplement with structural diff.

### 24.2. Over-normalizing

Reordering lists or stripping meaningful comments can lose information. Only normalize what the specification marks as insignificant.

### 24.3. Relying solely on names for matching

Renames can be misread as deletions and additions. Stable IDs or structural matching preserve identity.

### 24.4. Treating every type widening as compatible

An arithmetically wider type is not necessarily compatible with consumers, serializers, or storage systems. Evaluate the full contract.

### 24.5. Treating structural diff as semantic proof

Identical ASTs do not guarantee identical behavior if schemas, built-ins, or runtimes differ in version. Conversely, different ASTs do not always mean behavior differs.

### 24.6. Applying patches without checking base

Patches built from an old revision can overwrite newer changes. Require version checks, hashes, or preconditions.

### 24.7. Successful merge yielding an invalid model

A structurally merged result can still violate types, references, or invariants. Always validate the model after merging.

### 24.8. Exposing secrets in diffs

Diffs can inadvertently leak sensitive values into logs, pull requests, or emails. Apply masking and access control.

### 24.9. Not versioning diff formats

If operation or path semantics change, old consumers may misapply patches. Interchange diff formats need versions.

## 25. Process for building comparison and diff capabilities

An implementation workflow can include:

1. **Define purpose:** text review, structural comparison, compatibility assessment, or migration generation.
2. **Choose input representations:** text, AST, model, schema, or artifact.
3. **Define equality:** byte, text, structural, type, or semantic.
4. **Define canonicalization:** encoding, ordering, literals, Unicode, and comments.
5. **Design identity:** stable IDs, keys, or matching heuristics.
6. **Implement matching:** nodes, lists, maps, and renames.
7. **Generate operations:** add, remove, replace, move, and metadata.
8. **Design patches:** paths, preconditions, versions, and atomicity.
9. **Handle merging:** base, two branches, conflicts, and post-merge validation.
10. **Assess compatibility:** producers, consumers, data, and runtime.
11. **Design presentation:** summary, detail, severity, and masking.
12. **Test:** round-trips, conflicts, large documents, and security.
13. **Monitor performance:** parsing, matching, diffing, and rendering.
14. **Version:** schema diffs, patch formats, and source metadata.

## 26. Self-assessment questions

1. Distinguish comparison from diff.
2. How does text diff differ from structural diff and semantic diff?
3. Why is canonicalization necessary before comparing certain formats?
4. How do stable IDs help recognize renames?
5. Why must list ordering and map key ordering be handled differently?
6. How can structural diffs generate migration plans?
7. How do JSON Patch and JSON Merge Patch differ in purpose and expressiveness?
8. Which versions are needed for a three-way merge?
9. Why does a merged result still require semantic validation?
10. How does optimistic concurrency prevent overwriting changes?
11. What sensitive information can be leaked through diffs?
12. How do you test a patch round-trip?

## Conclusion

Comparison and diff help track changes across DSL documents, schemas, and models during storage, review, synchronization, and deployment. Text diff suits textual changes; AST and model diffs describe structural changes; semantic diff attempts to explain behavioral impact. Each level has its own purpose and limitations.

A reliable diff system must define equality criteria, normalize insignificant differences appropriately, identify nodes via stable identity, produce path-explicit operations, and validate patches against the right base revision. Three-way merges must detect conflicts and validate results after merging. When combining diffs with versioning, migrations, access controls, and source metadata, development teams can understand and govern DSL changes far more accurately.
