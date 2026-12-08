# Round-trip

In language transformation, one representation is often converted into another representation for analysis, editing, storage, code generation, or data exchange. With a Domain-Specific Language (DSL), source text can be parsed into an AST or domain model; that model can be serialized to DSL, JSON, YAML, or another target language. **Round-trip** is the process of converting through one or more representations and returning back, to verify that the information or meaning requiring preservation remains intact.

For example, a user writes a DSL configuration, the parser builds a model, the serializer emits the DSL again, and then the parser reads the new text. If the model after the second parse is equivalent to the original model, the cycle preserved meaning according to the chosen criterion. If comments, whitespace, and original ordering must also be retained, the requirement is stricter: keeping only an AST is usually insufficient because an AST may discard layout details.

Round-trip is a key technique for verifying the correctness of parsers, serializers, formatters, schema converters, and compilers. It also clarifies a transformation's contract: which information must be preserved, which information is normalized, which may be lost, and how the system handles cases that cannot be inverted.

## 1. What Is a Round-Trip?

A round-trip consists of at least two transformations in opposite directions. An initial representation is converted to another representation, and the result is converted back to the original domain or an equivalent representation.

Simple example:

```mermaid
flowchart LR
    A[DSL source] -->|parse| B[Domain model]
    B -->|serialize| C[New DSL source]
    C -->|re-parse| D[New domain model]
    D --> E[Compare with original model]
```

Let:

- `parse` be the function converting DSL text into a model.
- `serialize` be the function converting a model into DSL text.
- `S` be the source text.
- `M` be the domain model.

A common cycle is:

\[
S \xrightarrow{parse} M \xrightarrow{serialize} S' \xrightarrow{parse} M'
\]

We generally want `M'` to be equivalent to `M` under a defined equivalence relation. `S'` need not match `S` character-for-character, because the serializer may normalize whitespace or property ordering.

## 2. Why Does Round-Trip Matter?

Round-trip verifies whether transformation components work together properly. In a DSL, the same meaning may pass through many representations:

- User-written DSL text.
- Concrete Syntax Tree (CST) retaining tokens, delimiters, and trivia.
- Abstract Syntax Tree (AST) representing meaningful structure.
- Domain model with resolved names and types.
- Intermediate Representation (IR) used for optimization or code generation.
- JSON/YAML used for persistence or exchange.
- Generated Java, JavaScript, or platform configuration code.

Round-trip can be used to:

- Confirm the serializer does not drop model properties.
- Confirm the parser can re-read output produced by the serializer.
- Verify the formatter does not change program meaning.
- Verify migrations across schema versions.
- Verify converters between two DSLs.
- Detect bugs in handling defaults, enums, decimals, dates/times, and references.
- Ensure visual editors and text editors observe a single consistent model.

Round-trip is not just a parser test. It tests the contract across coupled transformations.

## 3. Common Forms of Round-Trip

### 3.1. Parse Then Serialize

Source text is parsed into an AST or model, then serialized back to text:

```text
DSL text -> AST/model -> DSL text
```

This form is commonly used to test formatters or serializers. The output can be normalized to a uniform formatting style.

### 3.2. Serialize Then Parse

A model is constructed via an API, visual UI, or another program, then serialized and parsed back:

```text
Domain model -> DSL text -> AST/model
```

This form verifies that every valid model state can be expressed in the chosen DSL syntax.

### 3.3. Translating Between Two Languages

A DSL can be translated to another DSL and back:

```text
DSL A -> Intermediate model -> DSL B
      <-                  <-
```

If DSL B cannot express certain features of DSL A, the round-trip may not preserve all information. Then one must define the supported subset, extension metadata, or rejection policy.

### 3.4. Round-Trip Through Storage Formats

A model can be saved as JSON or YAML and reloaded:

```text
Model -> JSON/YAML -> New model
```

This checks serialization, persistence, and schema compatibility. It is especially vital when data is stored long-term or exchanged across application versions.

### 3.5. Round-Trip in a Compiler

A compiler can convert a DSL to IR, optimize the IR, and convert back to a readable representation such as normalized DSL or target source code. One must define what meaning must be preserved across optimization. An optimization pass may alter structure while preserving observable behavior under language semantics.

## 4. Distinguishing Textual, Syntactic, and Semantic Preservation

No single round-trip criterion fits every system. Define the desired level of preservation.

| Preservation level | What must be kept | Example |
|---|---|---|
| Textual preservation | Every character, whitespace, comment, and ordering | Output identical byte-for-byte to original source |
| Concrete syntax preservation | Tokens and significant layout structure | Retaining comments and their relative positions |
| Abstract structure preservation | Equivalent AST or syntactic model | Redundant parentheses may be stripped |
| Semantic preservation | Domain meaning or behavior | `1 + 2` may normalize to `3` if semantics permit |
| Behavioral preservation | Observable runtime results | Two programs share specified outputs and effects |

For example, these two DSL snippets can produce the same model:

```text
service "catalog" { replicas = 3 }
```

```text
service "catalog" {
    replicas = 3
}
```

They differ in whitespace and line breaks yet are equivalent in domain structure. Using only an AST, the serializer might always output the second form. That is a semantic round-trip, not a textual round-trip.

## 5. Fundamental Round-Trip Laws

In bidirectional transformation design, several laws express consistency.

Suppose:

- `get(S)` converts source `S` into a view or model `V`.
- `put(S, V')` updates source `S` according to an edited view `V'`.

This notation is common in bidirectional transformations and lenses.

### 5.1. Get-Put

Extracting a model from a source and writing that exact model back should not alter the source under the committed preservation criterion:

\[
put(S, get(S)) \approx S
\]

If exact text preservation is required, `\approx` may mean character-for-character equality. If the serializer normalizes layout, it may mean semantic or syntactic equivalence.

### 5.2. Put-Get

Updating a model and reading back from the updated source must return the new model:

\[
get(put(S, V')) \equiv V'
\]

This law ensures changes made through the model interface are genuinely reflected in the source and can be re-parsed.

### 5.3. Put-Put

Applying two consecutive updates should yield a final result reflecting the latest update while retaining unrelated parts per the merge policy:

\[
put(put(S, V_1), V_2) \approx put(S, V_2)
\]

This law helps editors with multiple sequential edits. However, if updates depend on each other or conflict, the system must define merge rules clearly.

### 5.4. Adapting Laws to the Domain

Not every system satisfies these laws under strict equality. A serializer may normalize property order; a schema migration may populate defaults; a compiler may strip syntax that does not affect behavior.

Therefore, define the equivalence relation (`≈` or `≡`) for each transformation. Otherwise, a round-trip test may fail over harmless formatting tweaks or miss serious semantic regressions.

## 6. Round-Trip for Parsers and Pretty Printers

A parser turns text into an AST; a pretty printer turns an AST into formatted text. An important property is that re-parsing the pretty-printed output yields an equivalent AST:

\[
parse(print(AST)) \equiv AST
\]

For example, an AST representing addition might print as:

```text
price + tax * rate
```

If the grammar gives multiplication higher precedence than addition, the parser must reconstruct the exact original AST. If the pretty printer drops necessary parentheses, the round-trip alters structure.

Conversely, for source text `S`, one may want:

\[
print(parse(S)) = canonicalize(S)
\]

where `canonicalize` is a formatting normalization function. The result need not equal `S`, but must be canonical notation preserving semantics.

### 6.1. Parentheses and Precedence

A pretty printer must insert parentheses whenever a subexpression has lower precedence than its enclosing context.

Example AST:

```text
Multiply
  left: Add(a, b)
  right: c
```

Safe printing:

```text
(a + b) * c
```

If printed as `a + b * c`, the parser builds `Add(a, Multiply(b, c))`, differing from the original AST. Round-trip tests catch this bug.

### 6.2. Associativity

For a left-associative operator, the AST `Subtract(Subtract(a, b), c)` can print as `a - b - c`. However, `Subtract(a, Subtract(b, c))` must print as `a - (b - c)` to preserve structure.

Thus, a pretty printer must know both precedence and associativity, rather than inserting parentheses based on precedence alone.

## 7. Textual Round-Trip Requires CST or Trivia

ASTs typically discard details that do not affect semantics:

- Spaces and tabs.
- Blank lines.
- Regular comments.
- Redundant parentheses.
- Equivalent literal notations.
- Property ordering when the model treats properties as unordered.

If exact text preservation or localized edits without disturbing surrounding text are required, preserve a Concrete Syntax Tree (CST), original tokens, or trivia.

For example:

```text
# Run after release verification
workflow "release" {
    task "compile" {}  # produce artifact
}
```

If the parser builds only an AST of workflow and task, both comments may be discarded. The serializer cannot recover comment text from the AST because the info was lost.

A CST or trivia structure can keep comments attached to corresponding tokens or nodes. When the model changes, the formatter updates the affected region while keeping untouched comments intact.

### 7.1. Attaching Trivia to Tokens or Nodes

Trivia typically consists of whitespace, newlines, and comments. It can be attached before/after tokens or linked to the nearest AST node under explicit rules.

Decide whether comments belong to the preceding declaration, following declaration, or stand independently. If rules are ambiguous, the formatter might relocate comments when serializing.

### 7.2. Local Patching

An editor can use source spans to replace only a property's range instead of re-serializing the entire document. For instance, changing `replicas = 3` to `replicas = 4` while preserving comments, indentation, and the order of other fields.

Local patching reduces noisy diffs, though source spans and revisions must update after each edit. If an edit alters nested structure, the patch region may need to expand to the enclosing block.

## 8. Round-Trip Between Domain Model and DSL

A DSL system typically has its own domain model. The parser converts DSL to model; the serializer converts model to DSL. Both directions must agree on:

- Data types and literals.
- Default values.
- Optional properties.
- Lists and element ordering.
- Identifiers and references.
- Enums and extension values.
- Null, missing, and unknown states.
- Internal fields not appearing in syntax.

For example:

```text
service "catalog" {
    replicas = 3
    enabled = true
}
```

The model might be:

```java
record Service(
    String name,
    int replicas,
    boolean enabled
) {}
```

If the serializer regenerates DSL from `Service`, the parser must recover the same name, replica count, and enabled flag. If `enabled` defaults to `true` and the serializer omits fields equal to defaults, the parsed model remains equivalent even though the text differs from the original.

## 9. Default Values and Omitted State

Default values are a common source of round-trip discrepancies.

Suppose a DSL allows:

```text
service "catalog" {
    replicas = 3
}
```

The model has field `enabled` defaulting to `true`. When serializing, there are two choices:

1. Explicitly write `enabled = true`.
2. Omit the field because the parser applies the same default when reading back.

Both preserve meaning if the default is stable. However, if the default changes in a future version, text that omitted the field may be interpreted differently.

Distinguish:

- Field omitted to use default.
- Field explicitly set to `null`.
- Field unsupported in the current version.
- Field unknown because external input did not supply it.
- Field not applicable to that object kind.

If all five collapse into a single representation, the serializer cannot know what to write back to source. Use dedicated state wrappers or track presence metadata recording whether the user declared the field.

## 10. Preserving Numbers, Dates/Times, and Data Types

Data types can lose information under improper conversions.

### 10.1. Decimals

Never convert an exact decimal to binary floating point and serialize it back without accounting for precision error. For example, `0.1` cannot be represented exactly in `double`.

If the DSL uses currency or exact decimals, store them with `BigDecimal` and serialize using well-defined decimal formatting rules.

### 10.2. Dates/Times and Timezones

`2026-11-15T10:00:00+07:00` and `2026-11-15T03:00:00Z` represent the same instant while differing textually. If the model stores only an instant, the original offset is lost. If original offsets or named zones like `Asia/Ho_Chi_Minh` must be preserved, store them separately.

### 10.3. Enums and Unknown Values

If a new version adds enum value `SUSPENDED`, older versions may not recognize it. When forward compatibility is needed, retain unrecognized values as unknown enum entries rather than dropping them or falling back to a default.

### 10.4. Units of Measure

`5 km` and `5000 m` are equivalent in length yet differ textually. If users expect their written unit to stay intact, the model must keep the original unit; if only normalized values matter, the serializer can pick a canonical unit.

## 11. Round-Trip for Identifiers and References

Domain models often contain internal identifiers and cross-object references. DSL text may write only display names:

```text
workflow "release" {
    task "test" {
        depends_on = ["compile"]
    }
    task "compile" {}
}
```

After name resolution, the reference `compile` becomes an object reference to the corresponding task. When serializing, the system must convert that reference back into a resolvable name or ID.

If only display names are stored, renaming a task can break links. If internal IDs are stored, the serializer must decide whether to emit the ID directly or look up the target object's current name.

A valid round-trip must ensure:

- Every reference resolves back to the right logical object after re-parsing.
- No orphan references are produced.
- Distinctions between same-named objects in different namespaces are preserved.
- Stable identifiers are retained if required by the contract.
- Declaration order can change without breaking links if the DSL permits forward references.

## 12. Round-Trip and Irreversible Transformations

Not every transformation is fully invertible. A transformation is lossy when multiple distinct inputs yield the same output or when output lacks enough data to reconstruct the source.

Examples:

- AST strips comments and whitespace.
- Two different units normalize to the same base unit.
- Optional fields are omitted when matching defaults.
- A source DSL has features absent in a target DSL.
- A compiler inlines functions and erases original structure.
- A serializer rounds numbers or normalizes letter casing.

When a transformation is lossy, a round-trip cannot be expected to recover the original text. Three options apply:

1. **Accept information loss:** define the round-trip to preserve only semantics or a subset of data.
2. **Store auxiliary metadata:** retain comments, layout, raw values, or unrepresentable data alongside the main model.
3. **Reject unrepresentable cases:** fail with an error when conversion would drop critical data.

Crucially, never silently report a round-trip as successful if meaningful information was discarded.

## 13. Bidirectional Transformations and Lenses

Bidirectional transformation studies how to maintain consistency between two related representations. A lens is a common model expressing how a view is derived from a source and how the source is updated from an edited view.

A simple lens has two operations:

```text
get(source) -> view
put(source, updatedView) -> updatedSource
```

For example, `get` extracts a task list from a workflow; `put` receives the modified task list and updates the source workflow, keeping other properties intact where possible.

A lens is not merely two independent `parse` and `serialize` functions. `put` requires the original source to retain information absent from the view—such as comments, metadata, or unrelated fields. With only `serialize(view)`, the system would not know what to preserve from the source.

### 13.1. View Does Not Contain the Whole Source

Suppose a form displays only `name` and `replicas`, while the DSL also has `image`, `labels`, and comments. When a user updates `replicas`, `put` updates that field in the source while leaving everything else intact.

### 13.2. Update Conflicts

If the source changes concurrently with the view, the system must detect differing revisions and merge or prompt for resolution. Lenses do not automatically resolve every conflict; they model the relationship between two representations.

### 13.3. Partial Lenses

Some views are valid only for a subset of sources. When source data is missing or unrepresentable, `get` or `put` may fail. APIs should surface explicit errors rather than assuming every conversion succeeds.

## 14. Round-Trip Across Schema Versions

Models may be saved under an old schema version and read by a newer version. This is a form of round-trip tied to migration.

Example version 1:

```json
{
  "name": "catalog",
  "replicas": 3
}
```

Version 2 adds `scaling`:

```json
{
  "name": "catalog",
  "replicas": 3,
  "scaling": {
    "min": 3,
    "max": 10
  }
}
```

When v2 reads v1, the system may populate defaults for `scaling`. When writing back, the output uses the v2 structure. If that file goes back to a v1 application, `scaling` may be dropped or unrecognized.

Define explicit policies:

- One-way or two-way migration?
- Retain unknown fields?
- Store schema version in documents?
- Support downgrades?
- How are new fields derived?
- Do unrepresentable fields cause conversion failure?

Migrations are often irreversible. If v2 adds information v1 cannot hold, converting v2 back to v1 loses data. Cross-version round-trips must test strictly within the committed compatibility window.

## 15. Round-Trip Between Two DSLs

Two DSLs may describe the same domain with different syntax and capabilities. An intermediate model helps bridge conversions:

```mermaid
flowchart LR
    A[DSL A] --> B[Parser A]
    B --> C[Canonical domain model]
    C --> D[Serializer B]
    D --> E[DSL B]
    E --> F[Parser B]
    F --> G[Domain model B]
    G --> H[Compare semantic equivalence]
```

Suppose DSL A expresses timeouts in seconds:

```text
timeout = 30s
```

DSL B expresses them in milliseconds:

```text
timeoutMillis: 30000
```

The intermediate model can normalize using `Duration`. Converting back to DSL A chooses seconds; converting to DSL B chooses milliseconds.

If DSL B lacks a feature supported by DSL A, the converter must report it clearly. For instance, DSL A might support dynamic conditions while DSL B supports only constants. Never replace a dynamic condition with a fixed value without warning, as behavior will change.

## 16. Round-Trip in Compilers and Optimizers

Compilers routinely transform programs across multiple IRs. Each step may change structure while preserving semantics per transformation goals.

Example constant folding:

```text
result = 2 + 3 * 4
```

can be optimized to:

```text
result = 14
```

AST structure changed, yet if operations are pure and side-effect-free, observable outcomes remain equivalent.

For optimizing transformations, textual round-trip is not always the right criterion. Verify semantic preservation instead:

\[
semantics(program) = semantics(transform(program))
\]

In practice, `semantics` may be evaluation results, effect traces, or a language-defined equivalence relation. For DSLs with concurrency, timing, I/O, or external effects, proving equivalence is harder than comparing pure expression results.

If a compiler supports decompiling or reconstructing DSL from IR, the result is typically a normalized representation rather than the exact original source. Distinguish decompilation from exact source recovery.

## 17. Error Handling and Unconvertible Data

Round-trip can fail at multiple stages:

- Parser fails to recognize syntax.
- Model violates invariants.
- Serializer has no representation for a type or property.
- Source input contains unknown fields.
- Schema version is incompatible.
- References cannot be resolved.
- Transformation loses data beyond allowed policy.

APIs should return structured results, for example:

```java
sealed interface ConversionResult<T>
    permits ConversionSuccess, ConversionFailure {}

record ConversionSuccess<T>(T value)
    implements ConversionResult<T> {}

record ConversionFailure<T>(List<Diagnostic> diagnostics)
    implements ConversionResult<T> {}
```

This example illustrates result typing only. A serializer may return an `UnsupportedFeature` error if a model contains a feature lacking corresponding syntax. A migration may return a list of dropped fields for user decision.

Never return an empty string or a default model upon conversion failure. Doing so hides failures from callers and masks data loss.

## 18. Testing Round-Trips

Round-trip is a natural fit for property-based testing. Rather than writing only a few fixed examples, generate many valid models, serialize and re-parse them, and compare under equivalence.

### 18.1. Model-to-Text-to-Model Testing

```text
for each valid model M:
    text = serialize(M)
    M2 = parse(text)
    assert equivalent(M, M2)
```

This test catches serializers that omit fields, misformat literals, emit invalid syntax, or drop references.

### 18.2. Text-to-Model-to-Canonical Testing

```text
for each valid source S:
    M = parse(S)
    canonical = serialize(M)
    M2 = parse(canonical)
    assert equivalent(M, M2)
```

This verifies that parser and serializer cooperate properly, while allowing the serializer to normalize whitespace or property ordering.

### 18.3. Testing Formatter Idempotence

A normalizing formatter should be idempotent:

\[
format(format(S)) = format(S)
\]

After the first pass, formatting again should produce no further changes. If output keeps changing on every run, the formatter likely has unstable property ordering, line wrapping, or parenthesization.

### 18.4. Multi-Pass Round-Trip Testing

Check:

```text
S1 = serialize(parse(S0))
S2 = serialize(parse(S1))
assert S2 == S1
```

This checks the fixed point of serializer and parser. Once text is normalized once, subsequent cycles should stop changing it.

### 18.5. Testing Errors and Edge Cases

Test invalid data, large payloads, Unicode, decimals, comments, unknown fields, empty lists, nested references, and differing schema versions. On unconvertible inputs, expect clear errors rather than a false round-trip success.

## 19. Comparing Models: Do Not Rely Solely on Default Equals

A round-trip test must define how two models are compared. Default `equals()` may be unsuitable if models hold caches, temporary IDs, source positions, or session-only metadata.

Define a semantic comparison function:

```java
boolean semanticallyEquivalent(Model left, Model right) {
    return left.name().equals(right.name())
        && left.services().equals(right.services())
        && left.policies().equals(right.policies());
}
```

This is a simplified example. A comparison function may need to:

- Ignore source spans and layout metadata.
- Normalize collection ordering when order is non-semantic.
- Preserve ordering when the DSL treats lists as ordered.
- Compare decimals at specified precision or scale.
- Compare references by stable identifiers rather than in-memory object identity.
- Handle default values per contract.

Avoid ignoring too many fields in semantic equality. If `timeout` or `enabled` is ignored, tests will miss serializers dropping critical settings.

## 20. Round-Trip and Unknown Data

When an older parser reads a document containing newer fields or syntax, it may encounter unrecognized content. If the system discards those fields and serializes back, data is lost.

For example:

```yaml
service:
  name: catalog
  replicas: 3
  futureOption: enabled
```

The legacy app understands only `name` and `replicas`. To preserve the document across an intermediate tool, unknown fields can be retained in an extension bag and written back on serialization.

Strategies:

- **Strict mode:** reject unknown fields to prevent misinterpretation.
- **Preserve unknown:** retain unknown fields as opaque data.
- **Drop unknown:** drop fields under an explicit policy, usually appropriate only when users accept data loss.
- **Extension namespace:** let plugins or modules add fields under dedicated namespaces.

Preserving unknown fields aids cross-version round-trips, yet tools must avoid interpreting or executing unvalidated content.

## 21. Round-Trip in Editors and Model UIs

A DSL tool may let users edit the same document via a text editor and a visual interface. The user updates `replicas` in a form; the system updates the text. Then the user renames the service in the editor; the UI model updates accordingly.

A synchronization flow might be:

1. Record the current revision of source and model.
2. Convert the edit operation into a model change or source patch.
3. Verify the change is valid and representable.
4. Serialize or patch the text.
5. Re-parse or update the corresponding AST.
6. Compare the new model against the edited state.
7. Commit both representations under the same revision if consistent.

If text and model change concurrently on different revisions, detect conflicts. Never let a round-trip silently overwrite newer edits.

## 22. Round-Trip and Serializer Determinism

A deterministic serializer should produce identical output for the same model and configuration. Determinism enables:

- Low-noise diffs in version control.
- Reproducible builds.
- Correct caching.
- Stable snapshot tests.
- Predictable save results for users.

Specify property order, import order, literal formatting, string escaping, indentation rules, and newlines. With unordered maps, sort keys or use order-preserving structures if declaration order matters in the DSL.

Formatter idempotence and serializer determinism are related but distinct. Idempotence means re-formatting an output does not alter it; determinism means identical inputs yield identical outputs across runs and supported environments.

## 23. End-to-End Example: Workflow Round-Trip

Consider the model:

```text
Workflow(name = "release")
Tasks:
  compile(retries = 1)
  test(dependsOn = [compile])
  publish(dependsOn = [test], retries = 3)
```

The serializer emits DSL:

```text
workflow "release" {
    task "compile" {
        retries = 1
    }
    task "test" {
        depends_on = ["compile"]
    }
    task "publish" {
        depends_on = ["test"]
        retries = 3
    }
}
```

The parser re-reads the text and creates a new model. Semantic comparison must verify:

- Workflow still has name `release`.
- Exactly three tasks exist.
- Each task keeps its retry count.
- `test` still depends on `compile`.
- `publish` still depends on `test`.
- References resolve to the actual target objects, not merely raw name strings.

If the serializer sorts tasks alphabetically rather than keeping original order, clarify whether declaration order is meaningful in the DSL. If the workflow runs by dependency graph and declaration order has no semantic effect, reordering is acceptable. If the DSL uses declaration order as a tie-breaker or default order, the transformation must preserve it.

## 24. Process for Designing and Implementing Round-Trips

A practical process may include:

1. **Identify the two representations:** e.g., DSL and domain model, AST and pretty-printed source, or old and new schemas.
2. **Define what must be preserved:** text, syntax, semantics, behavior, or metadata.
3. **Choose the equivalence relation:** specify how post-trip results are compared.
4. **Design both transformations:** specify inputs, outputs, errors, and unsupported inputs.
5. **Retain needed auxiliary info:** CST, trivia, source spans, unknown fields, original units, or metadata.
6. **Specify defaults and normalization:** avoid shifting meaning when fields are omitted or normalized.
7. **Handle lossy data:** accept, store metadata, warn, or reject.
8. **Define round-trip laws:** `Get-Put`, `Put-Get`, `Put-Put`, or domain-appropriate laws.
9. **Write example and property-based tests:** cover diverse models and texts.
10. **Verify stability:** deterministic serializer, idempotent formatter, and explicit migration policies.
11. **Track versions:** attach source revisions, schemas, and transformation configs to results.
12. **Integrate diagnostics:** report conversion errors and actionable source locations.

## 25. Design Principles

- **Define preservation criteria upfront:** know whether round-trip preserves text, structure, or semantics.
- **Do not assume two directions are exact inverses:** many transformations lose information.
- **Use an appropriate equivalence relation:** ignore layout metadata without ignoring key domain attributes.
- **Keep CST or trivia when preserving source:** ASTs usually cannot reconstruct comments and whitespace.
- **Handle defaults explicitly:** distinguish omitted fields from `null`, `unknown`, and not applicable.
- **Preserve types and precision:** especially decimals, dates/times, timezones, and units.
- **Keep references stable:** prevent broken links on renames or declaration reordering.
- **Reject unexpected data loss:** never silently drop unsupported features.
- **Test idempotence and determinism:** formatters and serializers must produce stable output.
- **Use property-based testing:** test wide ranges of models and edge cases instead of a handful of manual examples.
- **Attach revisions and versions:** prevent stale results or incompatible schemas.

Round-trip tests whether a chain of transformations retains the committed information or meaning. In DSLs, this may mean parsing then serializing, model to text, translating between two languages, or saving and loading across schema versions. By clearly defining preservation levels, bidirectional laws, auxiliary metadata to retain, and equivalence relations—and testing round-trips, idempotence, and lossy cases—a system can transform representations reliably without unintended shifts in meaning.
