# Syntax and Model Synchronization

A Domain-Specific Language (DSL) typically has two representations of the same content: the **syntax** written by users and the **abstract model** used by tools to understand, validate, transform, or execute that content. Syntax and model synchronization is the process of keeping these two representations consistent when users read, edit, save, generate, or transform DSL programs.

Syntax helps humans express intent with familiar text, keywords, and structure. The abstract model captures domain concepts as objects, attributes, relationships, and constraints more independently of textual notation. If a user edits syntax without the model updating, tools may execute stale data. If the model changes without the text updating, the displayed document may fail to reflect real contents. Thus, a DSL system must clearly define conversion paths, synchronization timing, and handling when both sides change concurrently.

## 1. Syntax and Abstract Models

### 1.1. Concrete Syntax

Concrete syntax is the form users see and write directly. It comprises keywords, identifiers, delimiters, expressions, comments, whitespace, and layout.

For example, a workflow DSL might allow writing:

```text
workflow "release" {
    task "compile" {}
    task "test" {
        depends_on = ["compile"]
    }
}
```

The author sees the `workflow` and `task` keywords, task names, braces, and dependency list. Concrete syntax can be designed to be readable, editor-friendly, and close to domain vocabulary.

### 1.2. Abstract Syntax

Abstract syntax describes the meaningful structure of a program without keeping every presentation detail. It is commonly represented as an Abstract Syntax Tree (AST).

From the example above, the AST can be pictured as:

```text
Workflow
  name: "release"
  tasks:
    - Task
        name: "compile"
        dependencies: []
    - Task
        name: "test"
        dependencies: ["compile"]
```

The AST does not need to store whether the author used four spaces or two spaces, whether there was a blank line between two tasks, or whether a trailing comma appeared at the end of the list. Those details do not alter the logical structure of the workflow.

### 1.3. Domain Model

The domain model expresses business concepts and their relationships. It may resemble the AST, yet is typically designed for semantic validation, domain operations, and execution.

For example, a domain model might include:

- `Workflow` with a name and a collection of `Task`s.
- Each `Task` has an identifier, name, and dependency list.
- A dependency references another task via a resolved identifier.
- Domain rules require unique task names and no dependency cycles.

In the AST, a dependency may simply be the string `"compile"`. In the resolved domain model, it may be a direct reference to the `Task` object named `compile`. Name resolution makes checking relationships and executing the model more convenient for tools.

### 1.4. Distinguishing Three Representation Layers

| Representation | Purpose | Information typically kept |
|---|---|---|
| Concrete syntax / source text | Communicating with authors | Keywords, punctuation, comments, whitespace, line/column locations |
| AST / abstract syntax | Expressing program structure | Nodes, attributes, expressions, and meaningful syntactic relationships |
| Domain model | Expressing domain meaning | Domain objects, types, resolved references, invariants, and business rules |

Not every system needs three completely separate structures. A small DSL can use the AST as its domain model if requirements are simple. However, as the language grows, separating them prevents mixing presentation details with business logic.

## 2. Why Is Synchronization Needed?

Synchronization ensures tools observe a consistent logical state. This matters in many situations:

- A user edits a DSL file and expects the model inside the IDE to update immediately.
- A tool edits the model via forms or diagrams and then must update the DSL file.
- A code generator modifies the model and needs to regenerate source configuration.
- The system loads a legacy project, migrates the model version, and saves updated syntax.
- A formatter adjusts layout while having to preserve meaning.
- A team uses multiple different interfaces to edit the same document.

When synchronization is inaccurate, subtle bugs appear: the UI displays stale values, the runtime executes a configuration different from what is open, references break, or saving strips out user comments.

## 3. Syntax-to-Model Transformation Flow

A common flow starts from source text and produces a model ready for validation or execution.

```mermaid
flowchart TD
    A[DSL source text] --> B[Lexer and Parser]
    B --> C[Concrete Syntax Tree or AST]
    C --> D[Name Resolution]
    D --> E[Semantic Validation]
    E --> F[Abstract Domain Model]
    F --> G[Execution or Code Generation]
    B --> H[Syntax Diagnostics]
    D --> I[Reference Diagnostics]
    E --> J[Domain Diagnostics]
```

Main steps:

1. **Read text:** the lexer turns a character stream into tokens.
2. **Parse syntax:** the parser determines structure and builds a CST or AST.
3. **Resolve names:** link identifiers and references to their corresponding declarations.
4. **Validate semantics:** verify types, scopes, relationships, and domain invariants.
5. **Construct model:** build an abstract model suitable for manipulation or execution.
6. **Report diagnostics:** attach errors to exact source locations and link them to relevant model nodes when possible.

Each step can produce its own diagnostics. A syntax error means the text violates the grammar; a name-resolution error means a reference could not locate its target object; a semantic error means the structure is valid yet violates domain rules.

## 4. Model-to-Syntax Transformation Flow

When the model is edited via a visual UI, API, or generator, the system must regenerate DSL text. This flow typically includes:

1. Verify the model has all required data and satisfies invariants.
2. Convert domain objects into an AST or intermediate syntax structure.
3. Choose how to represent values, references, and options per the grammar.
4. Use a serializer or pretty printer to emit text.
5. Write the file or update the text range in the editor.
6. If needed, re-parse the text to confirm the generated model remains equivalent to the original model.

For example, a workflow model with two tasks and a dependency relationship can be serialized into:

```text
workflow "release" {
    task "compile" {}
    task "test" {
        depends_on = ["compile"]
    }
}
```

The pretty printer may choose four-space indentation, place each task on its own block, and sort attributes in canonical order. These are presentation choices, provided the generated syntax preserves the model's meaning.

## 5. Identifying the Source of Truth

A key design question is determining which representation acts as the source of truth in each stage.

### 5.1. Source Text as Source of Truth

In a code editor, users edit text directly. In that case, source text is typically the source of truth; AST and domain models are representations derived from the text.

Advantages:

- Easily preserves the author's layout intent, comments, and chosen structure.
- Supports file-based workflows and version control systems.
- Does not require immediately translating every internal model change back to syntax.

A limitation is that visual tools must translate their actions into text edits or produce corresponding syntax patches.

### 5.2. Model as Source of Truth

In a visual design tool, users may drag and drop elements, change properties, and wire relationships. In that case, the domain model can be the source of truth; DSL text is generated for storage or inspection.

Advantages include clear model structure, easy constraint enforcement, and support for multiple views. A limitation is that faithfully reproducing original formatting is harder, especially when users have written comments, custom property orderings, or shorthand syntax.

### 5.3. Both Sides Editable

A collaborative system may let users edit both text and the model via forms. Neither side can simply be assumed newer. The system must track versions, changed regions, origin of edits, and conflict-resolution rules.

In practice, systems often pick one source of truth per operation or working mode. For instance, while typing in the text editor, text is the source of truth; while editing on the canvas, the model is the source of truth for that action. Once each edit is accepted, the system synchronizes the other representation.

## 6. Unidirectional and Bidirectional Synchronization

### 6.1. Unidirectional Synchronization

Unidirectional synchronization allows updates in only one direction, for example:

```text
Source text -> Parser -> Domain model
```

This is simple and fits scenarios where the model is only used for validation or execution. When the model changes internally, source text does not need regeneration.

The opposite direction is:

```text
Domain model -> Serializer -> DSL source
```

This suits configuration generators driven by forms or visual models. Users do not edit generated files directly, or those files are treated as regenerable outputs.

### 6.2. Bidirectional Synchronization

Bidirectional synchronization allows edits on either side to propagate to the other side:

```mermaid
flowchart LR
    A[Concrete syntax] -->|Parse and resolve| B[Abstract model]
    B -->|Serialize or pretty print| A
    A -->|Text edit| C[Change detection]
    B -->|Model edit| C
    C --> D[Reconcile and validate]
```

Bidirectional synchronization is more complex because the two representations do not necessarily hold identical information. Text can contain comments and formatting absent from the model; the model can contain internal identifiers or resolved references absent from the text.

Therefore, "bidirectional" does not necessarily mean the two transforms are exact inverses. The system must specify which information is preserved, which is normalized, and what happens when conversion is not possible.

## 7. Round-Trip Properties

Round-tripping means converting from one representation to another and back again to check consistency.

### 7.1. Model to Syntax and Back

Let `serialize` produce text from a model and `parse` produce a model from text. A desirable property is:

\[
parse(serialize(M)) \equiv M
\]

Equivalence here typically means semantic equivalence, not necessarily byte-for-byte or object-identity equality. For instance, the serializer may alter indentation or attribute order while preserving the exact same domain model.

### 7.2. Syntax to Model and Back

Another property is:

\[
parse(serialize(parse(S))) \equiv parse(S)
\]

That is, parsing text `S`, regenerating canonical text, and parsing again yields a model equivalent to the initial model.

If exact text preservation is required, a stronger condition is:

\[
serialize(parse(S)) = S
\]

This is generally unachievable if the parser keeps only an AST, because ASTs normally discard whitespace, comments, and certain layout choices. Preserving exact text requires keeping a CST, original tokens, or trivia.

### 7.3. Semantic Equivalence vs. Textual Equivalence

| Goal | What must be preserved | Common techniques |
|---|---|---|
| Semantic equivalence | Same objects, attributes, relationships, and behavior | AST/domain model and round-trip testing |
| Syntactic equivalence | Same meaningful syntactic structure | CST or AST with source information |
| Text preservation | Comments, whitespace, punctuation, and original spelling | CST, original tokens, and trivia |
| Canonical formatting | Uniform formatting style per convention | Pretty printer/formatter |

Before designing synchronization, determine which level of preservation the system requires. A build tool may only need semantic equivalence; an IDE usually needs to preserve comments and local edits; a format converter may need greater preservation of source structure.

## 8. Preserving Comments and Source Formatting

ASTs typically discard information that does not affect semantics, such as:

```text
# Build the production package
workflow "release" {
    task "compile" {}
}
```

If the AST stores only `Workflow(name="release", tasks=[...])`, the comment `# Build the production package` may be lost upon regenerating text.

Handling techniques include:

- **Concrete Syntax Tree (CST):** retains both tokens and punctuation, braces, and keywords.
- **Trivia:** stores whitespace, newlines, and comments attached to tokens or nodes.
- **Source maps:** link AST/model nodes to character spans in the source file.
- **Localized patching:** modify only the relevant text range instead of re-serializing the entire document.
- **Auxiliary documentation:** store comments or metadata in the model if they carry meaning to preserve.

Not all comments are merely decorative. A DSL may define special annotations like `@deprecated`, `@generated`, or directives affecting tooling. Such content should be represented in the AST or model rather than discarded as ordinary trivia.

## 9. Mapping Syntax to Model

Mapping defines which syntactic construct corresponds to which object or attribute in the model.

For example, the syntax:

```text
task "test" {
    depends_on = ["compile"]
}
```

can map to:

```text
Task
  id: generated-or-resolved-id
  name: "test"
  dependencies:
    - reference to Task("compile")
```

Mapping must address:

- **Identifiers:** is the display name a unique identifier, or is an internal ID needed?
- **Default values:** does an omitted attribute receive a default value in the model?
- **Lists:** is element order preserved?
- **References:** how are name strings converted into object references?
- **Data types:** which domain types do literals convert into?
- **Provenance:** which text span does a model node link to for error reporting or patching?

If defaults are added implicitly to the model, the serializer must decide whether to write those defaults out to syntax. For example, if `retries` defaults to `3`, the source file may omit the field; on regeneration, the system may keep it omitted or explicitly emit `retries = 3`. Both may be semantically equivalent while differing textually.

## 10. Mapping Model to Syntax

The reverse direction must define how every domain object is represented as valid syntax under the grammar.

A serializer needs to handle:

- Choosing keywords and declaration forms matching the object type.
- Formatting domain values into properly formatted literals.
- Turning object references into resolvable names or identifiers.
- Skipping internal attributes not belonging to public syntax.
- Writing default values according to the chosen policy.
- Ensuring declaration and list order obeys DSL rules.
- Emitting balanced braces and delimiters.

If the model contains a state that cannot be represented in current DSL syntax, the serializer must report an error or use a defined extension. Never silently drop fields, as data would be lost without the user knowing.

## 11. Incremental Synchronization While Editing

In an IDE, re-parsing the entire file on every keystroke can be costly and generate transient diagnostics. Incremental synchronization updates only affected portions when possible.

A typical workflow:

1. The editor detects the modified text range.
2. The parser identifies affected syntax nodes or regions.
3. The AST/CST is updated locally or re-parsed over an appropriate region.
4. Reference resolution and semantic checks update related nodes.
5. The new model is published to dependent tools.
6. Old diagnostics within the modified region are replaced by new diagnostics.

Incremental synchronization requires document version tracking. An asynchronous analysis pass might finish after the user has typed more text. Applying stale results would roll the model backward. Therefore, tag each analysis run with the text revision or version and accept results only if they match the current version.

When a document is incomplete, the parser can build a partial AST containing error nodes or placeholders. Tools can still provide autocompletion, syntax highlighting, and outline views without treating the transient document as a valid executable program.

## 12. Synchronization Under Concurrent Edits

In systems combining a text editor and a model UI, nearly simultaneous edits can occur:

- A user renames a task in text.
- A canvas operation renames a task in the model.

If both edits are based on the same stale revision, applying them sequentially naively can overwrite one edit. The system must detect conflicts.

### 12.1. Revision Tracking

Each representation can carry a version number or revision ID. When starting an edit, the operation records its base revision. On save, the system compares the current revision against the edit's base revision. If they differ, merge or ask the user to resolve.

### 12.2. Merging Changes

If two edits touch independent attributes, they can be merged automatically. For example, one side edits `retries` while the other edits `timeout`; both can be kept.

If both edit the same attribute, a clear policy is required:

- Prefer the side most recently edited by the user.
- Surface the conflict and prompt the user to choose a value.
- Apply a domain rule if a unique valid value exists.
- Create a copy or edit branch to avoid losing data.

Do not rely solely on wall-clock timestamps as authoritative ordering when multiple devices or services have unsynchronized clocks. Monotonic revisions or system synchronization mechanisms are more reliable.

### 12.3. Synchronized Transactions

A logical change may require updating text, model, and metadata together. Updating only part and then failing leaves the system inconsistent. Use transactions or a commit pipeline consisting of:

1. Create a staging change.
2. Parse and validate the resulting model.
3. Generate corresponding text.
4. Verify round-trip consistency.
5. Commit representations and revision together.

If any step fails, retain the previously committed state and show errors instead of publishing a partial result.

## 13. Example Synchronization Design for a Workflow DSL

Suppose a user writes:

```text
workflow "release" {
    task "compile" {
        retries = 2
    }
    task "test" {
        depends_on = ["compile"]
    }
}
```

The corresponding domain model can be represented in simplified form:

```java
record Workflow(String name, List<Task> tasks) {}

record Task(
    String name,
    int retries,
    List<String> dependencyNames
) {}
```

During parsing:

- `workflow "release"` creates a `Workflow` named `release`.
- Each `task` block creates a `Task`.
- `retries = 2` becomes integer value `2`.
- `depends_on` becomes a list of reference names.

After name resolution, `dependencyNames` can be converted into direct references to the `compile` task. Semantic checking confirms task `compile` exists, no dependency cycles exist, and `retries` is non-negative.

If the user edits in a form and changes `retries` to `4`, the serializer can update that exact property in the file. If the system uses a CST or source map, it can replace `2` with `4` while keeping comments, whitespace, and layout elsewhere intact.

If the user concurrently renames `compile` to `build` in text while the form still holds the old reference, the system must update references by stable ID or report a conflict. Relying solely on display names as keys causes renaming to break links. Hence, domain models usually need stable identifiers separate from display names.

## 14. Bidirectional Mappings and Lenses

In data-transformation theory, some systems use *bidirectional transformations* or *lenses* to describe the relationship between source and view. A lens typically defines two abstract operations:

- `get(source)`: extracts a representation or view from the source.
- `put(source, updatedView)`: updates the source based on a modified view while preserving unrelated parts of the source where possible.

For a DSL, source text can be viewed as `source` and the model as `view`, or vice versa depending on architecture. The key idea is that when updating one side, the system preserves unchanged information on the other side.

Commonly desired laws include:

- **Get-Put:** extracting the model from text and writing it back leaves the text's meaning unchanged.
- **Put-Get:** updating the model and re-reading the model from the new syntax yields the updated model.
- **Put-Put:** consecutive model updates result in a final state reflecting the latest update while preserving unrelated parts.

These laws must be interpreted appropriately for DSLs. If the serializer normalizes whitespace, Get-Put may guarantee semantic equivalence rather than identical character strings.

## 15. Handling Defaults, Derived Values, and One-Sided Data

Not all information appears in both syntax and model.

### 15.1. Default Values

An attribute may be omitted in text yet assigned a default value in the model. Decide whether the serializer emits default values or keeps them omitted.

### 15.2. Derived Values

A value may be computed from other data, such as total workflow duration or dependency status. If this value is not user input, it generally should not be written out as a source attribute unless the DSL supports explicit declarations for it.

### 15.3. Internal Metadata

The model may hold internal IDs, caches, indexes, or analysis state. These generally do not belong in syntax and should not be emitted into text unless required for persistence.

### 15.4. Comments and Formatting

Conversely, text can contain comments and formatting absent from the domain model. If preservation is required, store them in a CST, trivia, or source-attached metadata.

The mapping specification must classify every field: syntax field, domain field, default field, derived field, metadata, or presentation data. Otherwise, the serializer may accidentally drop or fabricate unwanted data.

## 16. Synchronizing Errors and Invalid States

While typing, text is often temporarily invalid. Example:

```text
workflow "release" {
    task "compile" {
        retries =
    }
}
```

The parser cannot produce a complete model for the `retries` property. The system can retain the last known valid model, produce a partial AST for parseable sections, and mark the error region. Distinguish:

- **Last valid model:** validated and executable.
- **Transient model:** partially reflects ongoing edits, potentially containing placeholders or errors.
- **Diagnostics:** error info tied to specific locations and revisions.

Do not execute a transient model while mandatory constraints remain unverified. Once the user finishes fixing the error, parsing and semantic analysis produce a new model; if valid, the system publishes and replaces the prior model.

When the model is edited via UI, an edit might produce invalid or unrepresentable syntax. The UI must validate before committing or clearly surface serializer errors. Never silently drop an edit or alter values without notice.

## 17. Versioning Syntax and Models

DSL syntax and domain models can evolve independently. For instance, a new DSL version adds a `timeout` attribute while old models lack the corresponding field. Or a new model replaces a list of reference names with a typed relationship carrying metadata.

Specify:

- Grammar version and model schema version.
- Transformation rules from old syntax to the new model.
- Default values when new fields are missing in legacy documents.
- How to serialize new models into syntax compatible with older runtimes if needed.
- How unsupported fields are handled.
- When and how migrations are recorded.

A document-loading flow may include: reading version, parsing with the matching grammar, converting the old AST to the current internal model, validating, and generating syntax for the selected target version on save. Avoid parsing legacy documents with a new grammar if syntactic changes alter how constructs are interpreted.

## 18. Testing Syntax and Model Synchronization

Testing must verify not only the parser in isolation, but the full transformation cycle.

### 18.1. Parse-to-Model Tests

For each sample file, verify the AST or domain model contains the expected names, values, relationships, types, and default values.

### 18.2. Model-to-Syntax Tests

Construct sample models and verify the serializer produces valid text matching structural and formatting conventions.

### 18.3. Round-Trip Tests

- Parse text into a model.
- Serialize the model into new text.
- Re-parse the new text.
- Compare the before and after models under the defined equivalence criteria.

### 18.4. Source Preservation Tests

For DSLs requiring comment and formatting preservation, verify that editing one attribute does not drop comments, blank lines, or unrelated content.

### 18.5. Conflict and Incremental Synchronization Tests

Test concurrent edits in text and model, late-completing stale analysis runs, renamed references, and temporarily invalid documents.

### 18.6. Migration Tests

Keep legacy-version documents as fixtures; confirm they can be loaded, transformed, saved, and reloaded without losing supported meaning.

## 19. Process for Designing a Synchronization Mechanism

A process can be implemented in the following steps:

1. **Identify representations:** distinguish source text, CST/AST, and domain model.
2. **Choose source of truth:** decide which representation is authoritative in each editing mode.
3. **Define mapping:** describe how tokens, syntax nodes, attributes, and references map to the model.
4. **Define serializer:** specify how models translate to valid syntax and how formatting is normalized.
5. **Decide preservation level:** choose between preserving meaning, syntactic structure, or exact text.
6. **Track versions:** attach revisions to documents and models to prevent stale analysis results from applying.
7. **Handle errors and conflicts:** specify retaining the last valid model, building partial models, and merging edits.
8. **Define round-tripping:** select equivalence properties and comparison rules.
9. **Test the full cycle:** cover text edits, model edits, save, load, and migration.

A good synchronization mechanism not only converts data, but also helps users see which edits applied, what was normalized, and why an edit was rejected.

## 20. Design Principles

- **Separate syntax from domain meaning:** do not let whitespace or brace details dictate business logic.
- **Preserve provenance:** link model nodes to source locations to support diagnostics, navigation, and localized updates.
- **Stable identifiers:** do not rely solely on display names so relationships survive renames.
- **Publish default rules:** specify which values are inferred and whether they are written out.
- **Preserve essential information:** use CST/trivia when comments and formatting matter to users.
- **Validate before committing:** publish new models or text only when conversion and validation succeed.
- **Track revisions:** prevent stale results from overwriting newer state.
- **Resolve conflicts explicitly:** never silently discard one of two edits.
- **Test round-tripping:** ensure back-and-forth conversion preserves promised semantics.
- **Manage versions:** evolve grammar and models under predictable compatibility rules.

Syntax and model synchronization bridges how humans write a DSL and how tools understand, validate, edit, or execute it. When a system clearly separates concrete syntax, AST, and domain model; identifies the source of truth; builds bidirectional mappings; preserves essential source information; and tests round-tripping, representations can evolve together while keeping consistent meaning.
