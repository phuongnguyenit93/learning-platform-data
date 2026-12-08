# Extensible Rules

## 1. What are extensible rules?

In a Domain-Specific Language (DSL), semantic analysis determines whether a program is valid according to the language's meaning. Beyond fixed checks—such as undeclared names, incompatible types, or cyclic references—many DSLs need to allow adding custom rules per business domain, project, or plugin.

An **extensible semantic rule** is a unit of checking registered into the semantic analysis system through a defined interface or extension mechanism. Each rule receives information about the program, evaluates a condition, and returns results or diagnostics.

For example, a DSL used to describe pricing policies might have built-in default rules:

- Discount levels must lie within an allowed range.
- Currencies of two operands must be compatible.
- Every attribute name must be declared.

An organization might need to add its own rules:

- Every program must have an owner identifier.
- Discount policies above 30% must specify an approver.
- Rules touching personal data must state a data-usage justification.

If the compiler had to be modified every time a new policy was introduced, the system would be hard to scale and maintain. A rule extension mechanism enables engineering teams to add checks without changing the core parser or type checker for every request.

Extensible rules require a clear contract: which phase they run in, what data they may read, whether they may mutate the tree, how they report errors, their execution order, and which versions are compatible with the runtime.

## 2. Distinguishing core rules and extensible rules

Not every check should become a plugin.

| Rule kind | Example | Typical implementation layer |
|---|---|---|
| Syntax rules | Missing closing brace | Lexer/parser |
| Core semantic rules | Undeclared name, incompatible types | Name resolver/type checker |
| Shared domain rules | End date must follow start date | Semantic validation framework |
| Organization-specific rules | Every policy must have an owner | Extension or plugin |
| Style rules | Variable naming conventions | Linter |
| Runtime environment rules | Actual data fails a runtime condition | Runtime validation |

Core rules usually guarantee the fundamental correctness of the language. Extensible rules add domain-specific policies or scoped constraints.

A style rule may emit only a warning, whereas a type error blocks compilation. The system must allow distinguishing severity and blocking behavior.

## 3. Why is an extension mechanism needed?

A single DSL is often used across multiple organizations or business domains. Validation requirements can vary by:

- Project type.
- Deployment environment.
- Internal governance policies.
- Schema version.
- User permissions.
- Kind of data or resources described.
- Compliance and audit policies.

A sound extension framework delivers:

**Separation of concerns:** the language core keeps general-purpose rules; extension modules hold specialized policies.

**Reusability:** a single rule can apply across many projects or DSL files.

**Configurability:** organizations can enable, disable, or adjust rule severity per profile.

**Testability:** individual rules can be tested independently of the compiler.

**Extensibility/integration:** external tools can supply checks via SPI, plugin APIs, or configuration.

**Evolution:** rules can be versioned and updated without altering the grammar.

However, every extension introduces an additional contract to govern. A system allowing arbitrary plugins can become unpredictable unless permissions, ordering, versioning, and side effects are controlled.

## 4. Overall architecture of a semantic rule engine

A semantic checking pipeline can be structured as follows:

~~~text
DSL source
    |
    v
Lexer / Parser
    |
    v
AST / Semantic model
    |
    v
Core semantic analysis
    |
    v
Rule registry
    |
    v
Rule scheduler
    |
    +--> Rule A
    +--> Rule B
    +--> Rule C
    |
    v
Diagnostic collector
    |
    v
Result / IDE / CLI
~~~

Main components:

- **Rule API:** the contract every rule must implement.
- **Rule registry:** stores registered rules and their metadata.
- **Rule provider:** discovers and loads rules from core, modules, or plugins.
- **Rule context:** data and services a rule is allowed to access.
- **Scheduler:** determines execution order, dependencies, and parallelism.
- **Diagnostic collector:** gathers and normalizes findings.
- **Configuration:** toggles, severities, scopes, and rule parameters.

Not every system needs all of these components. A small DSL can use a fixed list of rules. As the number of rules, plugins, and profiles grows, dedicated registries and schedulers make management clearer.

## 5. Designing a rule contract

A rule should have a stable identifier, description, scope of applicability, and evaluation method.

Java example:

~~~java
interface SemanticRule {
    RuleDescriptor descriptor();

    void evaluate(
        SemanticModel model,
        RuleContext context,
        DiagnosticSink diagnostics
    );
}
~~~

Where:

- `SemanticModel` supplies the AST or normalized semantic model.
- `RuleContext` provides configuration and authorized services.
- `DiagnosticSink` receives check results.
- `RuleDescriptor` describes metadata and execution requirements.

A descriptor can be modeled as:

~~~java
record RuleDescriptor(
    String id,
    String name,
    String description,
    String version,
    RuleCategory category,
    Severity defaultSeverity
) {}
~~~

This model is illustrative. Real APIs might return a list of `RuleFinding` objects instead of accepting a `DiagnosticSink`, or parameterize generically by the node type the rule handles.

### 5.1 Rule identifiers

Rule IDs should be stable and unique within a namespace:

~~~text
core.type-mismatch
core.undefined-symbol
company.policy-owner-required
finance.discount-limit
~~~

Never use a display name as the ID, because display text can be translated or rephrased. Namespacing prevents collisions between core rules and organization plugins.

### 5.2 Rule metadata

Useful metadata can include:

- ID and name.
- Description and documentation.
- Rule version.
- Provider or namespace.
- Default severity.
- Rule category: correctness, security, style, or domain.
- Execution phase.
- Node kinds or scopes of interest.
- Dependencies on other rules.
- Whether parallel execution is safe.
- Whether quick fixes are supported.

Metadata lets tooling display, configure, and schedule rules without inspecting implementation details.

## 6. Example of an extensible rule

Suppose a DSL defines policy declarations:

~~~text
policy "Seasonal discount"
  owner "pricing-team"
  when order.total >= 1000000 VND
  then discount 15 percent
~~~

An organization requires every policy to have an `owner`. A rule can be written as:

~~~java
final class PolicyOwnerRequiredRule implements SemanticRule {
    @Override
    public RuleDescriptor descriptor() {
        return new RuleDescriptor(
            "company.policy-owner-required",
            "Policy owner required",
            "Every policy must declare an owner.",
            "1.0.0",
            RuleCategory.GOVERNANCE,
            Severity.ERROR
        );
    }

    @Override
    public void evaluate(
        SemanticModel model,
        RuleContext context,
        DiagnosticSink diagnostics
    ) {
        for (PolicyDeclaration policy : model.policies()) {
            if (policy.owner().isEmpty()) {
                diagnostics.report(new Diagnostic(
                    descriptor().id(),
                    Severity.ERROR,
                    "Policy must declare an owner.",
                    policy.nameRange()
                ));
            }
        }
    }
}
~~~

The rule iterates over policies in the semantic model and emits a diagnostic for any policy lacking an owner. It does not need to know how the parser works once the semantic model exposes the needed structure.

If `owner` is optional in some projects, the rule can be toggled per profile or read validated configuration. Never hardcode organization-specific conditions into the compiler core.

## 7. Rule registry and extension registration

The registry is responsible for storing all rules known to the system.

A minimal registry:

~~~java
final class RuleRegistry {
    private final Map<String, SemanticRule> rules =
        new LinkedHashMap<>();

    void register(SemanticRule rule) {
        String id = rule.descriptor().id();
        if (rules.putIfAbsent(id, rule) != null) {
            throw new IllegalArgumentException(
                "Duplicate rule id: " + id
            );
        }
    }

    Optional<SemanticRule> find(String id) {
        return Optional.ofNullable(rules.get(id));
    }

    Collection<SemanticRule> all() {
        return List.copyOf(rules.values());
    }
}
~~~

The registry should reject duplicate IDs rather than silently overwriting them. If a plugin intends to replace a default rule, overriding must be an explicit feature with defined permissions and precedence.

### 7.1 Explicit registration

An application can register rules directly:

~~~java
RuleRegistry registry = new RuleRegistry();
registry.register(new PolicyOwnerRequiredRule());
registry.register(new DiscountLimitRule());
~~~

This approach is simple, predictable, and fits applications with a fixed extension set.

### 7.2 Service Provider Interface

Java can use `ServiceLoader` to discover providers:

~~~java
interface SemanticRuleProvider {
    Collection<SemanticRule> rules();
}
~~~

Provider:

~~~java
public final class CompanyRuleProvider
        implements SemanticRuleProvider {

    @Override
    public Collection<SemanticRule> rules() {
        return List.of(
            new PolicyOwnerRequiredRule(),
            new DiscountLimitRule()
        );
    }
}
~~~

Loading providers in the application:

~~~java
ServiceLoader.load(SemanticRuleProvider.class)
    .stream()
    .map(ServiceLoader.Provider::get)
    .flatMap(provider -> provider.rules().stream())
    .forEach(registry::register);
~~~

For `ServiceLoader` to discover providers conventionally, the module or JAR must declare the provider according to Java conventions. Classpath/module path and API versioning must be managed cleanly.

### 7.3 Enabling and disabling rules via configuration

Loaded rules should not all be forced to run unconditionally. A profile can enable specific rules:

~~~yaml
rules:
  core.undefined-symbol:
    enabled: true
  company.policy-owner-required:
    enabled: true
  finance.discount-limit:
    enabled: false
~~~

This configuration format is illustrative. The system must validate that rule IDs exist, check value types, enforce configuration permissions, and handle unconfigured or missing rules.

## 8. Rule context and data boundaries

Rules need data to evaluate, yet should not be granted unrestricted access.

A context may contain:

- The semantic model or relevant model slice.
- The resolved symbol table.
- Type information.
- Project profile.
- Schema version.
- Source map.
- Diagnostic configuration.
- Cancellation token.
- Authorized metadata-reading services.

Example:

~~~java
interface RuleContext {
    ProjectConfiguration configuration();
    SymbolIndex symbols();
    TypeSystem types();
    SourceRepository sources();
    CancellationToken cancellation();
}
~~~

### 8.1 Provide only needed data

An owner-checking rule needs neither transactional database access nor arbitrary filesystem access. Overexposing services increases risk and makes rules harder to test.

Narrow capability design helps:

- Minimize plugin privileges.
- Simplify mocking in tests.
- Clarify dependencies.
- Support stable caches or snapshots.
- Prevent rules from accidentally mutating application state.

### 8.2 Semantic snapshots

Rules running within the same analysis pass should normally read the same immutable semantic model snapshot. If one rule mutates the model while another reads it, outcomes can depend on execution order.

A safe choice is treating the model as immutable during validation. If tree transformations are needed, place them in a dedicated transformation phase producing a new model before subsequent rules run.

## 9. Pure rules vs. side-effecting rules

An ideal validation rule:

- Reads the semantic model.
- Reads configuration.
- Emits diagnostics.
- Does not mutate the AST.
- Does not write files or call external services.

This is a pure rule in the sense that its effects on the analyzed program are bounded. Identical inputs and configuration should yield identical outputs.

Some systems permit rules to call external services or read runtime data, though doing so reduces determinism and raises complexity.

### 9.1 Separate validation from action

Instead of letting a rule update external data itself:

~~~text
rule detects missing approval
        |
        v
diagnostic / proposed action
        |
        v
application or user decides
        |
        v
perform external action
~~~

The rule engine should report issues and proposals. Executing side-effecting actions belongs to a separate orchestration layer with dedicated permissions.

### 9.2 Avoid hidden time or randomness

If a rule relies on the current date, pass a clock or evaluation timestamp in the context. If a rule uses external data, supply a data snapshot or version. This ensures results are reproducible.

## 10. Rule execution phases

Not every rule can run immediately after parsing. A pipeline typically splits into phases:

| Phase | Available information | Example rule |
|---|---|---|
| AST validation | Tree structure and source ranges | Forbid empty blocks |
| Name resolution | Symbols and scopes | Forbid duplicate declared names |
| Type checking | Expression types and signatures | Require matching currency on `Money` |
| Domain validation | Linked domain model | Enforce discount limits |
| Cross-reference validation | Relationships across declarations | Every workflow transition must have a target |
| Policy/lint phase | Whole model and profile | Require owner, naming conventions |

Each rule should declare the phase it requires. If a rule needs type information yet runs before type checking, it will produce wrong or incomplete results.

### 10.1 Phase dependencies

Dependencies can be declared as:

~~~text
parse
  -> resolve-names
  -> type-check
  -> domain-validation
  -> policy-rules
~~~

A rule in `domain-validation` depends on `type-check` results. The scheduler must ensure preceding phases complete—or expose error states cleanly for rules to handle.

### 10.2 Can a rule run on an incomplete model?

In an IDE, users are often mid-edit. The model may contain error nodes or unresolved symbols. Rules must declare how they handle incomplete models.

Options include:

- Skipping nodes lacking sufficient info.
- Emitting tentative low-confidence diagnostics.
- Running only once prerequisite phases succeed.
- Running on valid subtrees while skipping syntax-error regions.

Avoid generating noisy secondary errors when the root cause is simply that the parser could not understand a broken construct.

## 11. Ordering and dependencies between rules

If rules are independent and only emit diagnostics, execution order normally does not change outcomes. However, some rules require another rule's output or must run after a specific phase.

Example:

~~~text
Rule A: resolve policy references
Rule B: validate policy ownership
Rule C: check cross-policy conflicts
~~~

If B needs resolved symbols, it must run after A or after the name resolution phase. C may require normalized results from both A and B.

### 11.1 Declaring dependencies

Metadata can specify:

~~~text
requires:
  - core.name-resolution
  - core.type-check
~~~

The scheduler uses dependencies to plan execution order. Missing dependencies or unsupported cycles should raise configuration errors.

### 11.2 Never treat registration order as an implicit contract

If rule A must run before rule B, declare that dependency explicitly rather than relying on plugin load order. Load order can shift across classpaths, operating systems, or configurations.

### 11.3 Topological scheduling

Rules with DAG dependencies can be ordered via topological sort. Independent rules can execute in the same batch or concurrently when thread-safety conditions hold.

If the dependency graph contains a cycle, the scheduler must reject it, group it into a specialized phase, or apply defined iterative semantics. Never loop rules infinitely simply because they depend on each other.

## 12. Parallel execution and determinism

Independent rules can run in parallel to reduce analysis latency, provided:

- Rules do not mutate shared models.
- Rules do not write to shared mutable state.
- Context is thread-safe or immutable.
- The diagnostic collector supports concurrent reporting.
- Dependencies have already been satisfied.
- Result display ordering is normalized.

### 12.1 Diagnostic ordering

When rules execute concurrently, reporting order can vary between runs. For deterministic output, the collector can sort diagnostics by:

1. URI or file.
2. Source start offset.
3. Severity.
4. Rule ID.
5. Diagnostic code.

Display sorting is a presentation policy and should not erase meaningful execution ordering where relevant.

### 12.2 Cancellation

An IDE may cancel an in-flight analysis pass when the user keeps typing. The rule API should provide a cancellation token or equivalent mechanism. Long-running rules should check cancellation periodically and exit promptly.

### 12.3 Timeouts and resource limits

Plugins may run slowly or enter infinite loops. The runtime can enforce:

- Per-rule timeouts.
- Maximum visited node counts.
- Maximum diagnostic counts.
- Memory or data-size caps.
- Aborting the entire analysis pass if thresholds are exceeded.

Limits must be designed so a buggy rule cannot hang the entire IDE or compiler.

## 13. Severity, configuration, and profiles

A rule can have a default severity that projects override.

Example:

~~~yaml
rules:
  company.policy-owner-required:
    enabled: true
    severity: warning
  finance.discount-limit:
    enabled: true
    severity: error
~~~

### 13.1 Severity differs from validity

A style rule may emit a warning without blocking compilation. A correctness rule may emit an error. However, display severity does not necessarily directly dictate build failure.

Maintain a separate policy such as `failOnSeverity` or blocking rule categories.

### 13.2 Profiles

Profiles can be defined:

- `development`: enables broad warnings and hints.
- `production`: enforces mandatory rules.
- `regulated`: enables audit and governance checks.
- `legacy`: lowers severity on older rules during migration windows.

Profiles should be versioned or recorded alongside analysis results so anyone can trace which rule set checked a program.

### 13.3 Suppression

Sometimes a rule is valid in general yet unsuitable for a specific snippet. A DSL can support suppression:

~~~text
@suppress("company.naming")
let legacyCode = ...
~~~

Suppression should:

- Target only specific rule IDs.
- Have an explicit scope.
- Optionally require a justification reason.
- Optionally support expiration or bounds.
- Be logged for audit when required.

Never allow a blanket comment to silence all security or correctness rules without appropriate authorization.

## 14. Diagnostics from extensible rules

Extensible rules should share the exact same diagnostic model as the core compiler so IDEs, CLIs, and CI pipelines process them uniformly.

A diagnostic typically contains:

- Rule ID and diagnostic code.
- Severity.
- Message.
- Primary source range.
- Related information.
- Tags or metadata.
- Data for code actions if supported.

Example:

~~~text
company.policy-owner-required:
  severity: error
  message: Policy must declare an owner.
  range: policy declaration
~~~

### 14.1 Source ranges

Rules must point to real nodes or tokens. If a diagnostic reports a policy missing an owner, highlight the policy name or full declaration. Pick ranges that help users pinpoint where to edit.

### 14.2 Related information

For duplicate-checking rules, `relatedInformation` can point to the conflicting declaration. For cross-reference rules, it can point to both ends of the link.

### 14.3 Diagnostic data

Internal metadata may be attached, such as:

- `SymbolId`.
- Rule configuration key.
- Expected type.
- Candidate names.
- Node identity.

Avoid embedding huge objects or sensitive data into diagnostics sent to clients. Keep metadata small, serializable, and controlled.

## 15. Rules that provide fix suggestions

Some rules can offer code actions when a safe fix is known.

For example, a naming rule catches a non-conforming variable:

~~~text
let CustomerName = "..."
~~~

If conventions mandate `lowerCamelCase`, it can suggest:

~~~text
let customerName = "..."
~~~

However, renaming must update all resolved references. Never run a file-wide string replacement that might corrupt comments or string literals.

### 15.1 Separate detection from action generation

A rule can emit a diagnostic carrying necessary metadata. A separate action provider receives the diagnostic and context to construct text edits.

This separation helps:

- Keep rules pure and easy to test.
- Compute actions lazily only when requested by the user.
- Reuse across diverse clients.
- Validate edits against current document versions.

### 15.2 Not every rule has a quick fix

An approval-policy rule might only report an error. Tooling cannot pick an approver on the user's behalf. Inserting an empty `owner` field might not solve the real issue either.

Offer quick fixes only when tooling has sufficient information and edits will not distort business intent.

## 16. Versioning and API compatibility

Rule plugins depend on the semantic engine's API. If the compiler alters the AST, context, or diagnostic model, older plugins may break.

### 16.1 API versions

Distinguish between:

- DSL language version.
- Semantic model version.
- Extension API version.
- Individual rule version.
- Rule configuration schema version.

Do not collapse all of them into one version number if their lifecycles differ.

### 16.2 Semantic versioning

When using semantic versioning:

- `MAJOR`: incompatible breaking changes.
- `MINOR`: backward-compatible API additions.
- `PATCH`: bug fixes preserving public contracts.

The compiler should reject plugins declaring incompatible API versions up front rather than attempting to run them and crashing obscurely.

### 16.3 Capability negotiation

A plugin can declare required capabilities:

~~~text
requires:
  semantic-model >= 2
  source-map
  type-information
~~~

The host checks capabilities before activation. If a capability is missing, it can skip the rule with a configuration notice or refuse startup depending on criticality.

### 16.4 Deprecation

When deprecating an API:

- Mark it deprecated.
- Provide a replacement API.
- State the planned removal version.
- Maintain a transition period.
- Warn plugins still using the old API.

## 17. Plugin isolation and security

Rule plugins are code executing inside a process or environment managed by the compiler. Untrusted plugins could read files, access networks, exhaust CPU, or mutate application state.

Principles:

- Load plugins only from trusted sources.
- Verify artifact identity or signatures if policy mandates.
- Restrict file and network permissions.
- Pass contexts following the principle of least privilege.
- Enforce timeouts and resource limits.
- Isolate failing plugins so they do not crash the entire analysis session.
- Log provider identity, version, and initialization errors.

### 17.1 Plugins in the same JVM

Separate `ClassLoader`s help isolate dependencies and namespaces, but do not provide a complete security sandbox. Java code within the same process can often access resources permitted to the process.

If third-party untrusted plugins are supported, consider process isolation, containers, or a constrained RPC protocol.

### 17.2 Never let rules mutate the semantic model

One plugin could corrupt another plugin's results if allowed to mutate the AST or symbol table. Immutable models and diagnostic-only outputs mitigate this risk.

If transformations are needed, provide a dedicated API with explicit phases, contracts, and validation.

### 17.3 Sensitive data

Rules may inspect customer names, settings, or internal metadata. Expose only required data, avoid logging sensitive contents, and strictly control what gets sent to external services.

## 18. Configuration-driven and user-defined rules

Not every extension must be written in Java. Some DSLs let users declare extra rules in the DSL itself or in configuration files.

Example:

~~~text
semantic_rule "discount-limit"
  applies_to Policy
  require policy.discount <= 30 percent
  message "Discount must not exceed 30 percent"
  severity error
~~~

This rule compiles into a check expression evaluated against the semantic model.

### 18.1 Benefits

- Business users can author policies without writing Java plugins.
- Rules can live alongside the project.
- Configuration is easy to review and version-control.
- One rule engine can evaluate many declarative rules.

### 18.2 Limitations

User-authored rules need a constrained expression set. Never allow arbitrary method calls or unrestricted code execution.

### 18.3 Typing rule expressions

If a condition requires a `Boolean`, the compiler should type-check the expression accordingly. If a rule returns a nullable `Boolean`, semantics must define how `unknown` is handled.

### 18.4 Meta-rules

Some systems require rules that validate other rules, for example:

- Rules must not use deprecated APIs.
- Rules must define a message.
- Rules must declare an owner.
- Rules must not depend on non-existent rules.

This is validation of rule definitions themselves, distinct from applying rules to user programs.

## 19. Rule composition and rule groups

A policy can aggregate multiple rules:

~~~text
Profile "regulated"
  include core.correctness
  include security.baseline
  include company.governance
  override finance.discount-limit severity = error
~~~

Composition must define:

- Can a rule group include other groups?
- Are duplicate includes deduplicated?
- If two settings both configure severity, which wins?
- Can a rule disabled in a child group be re-enabled in a parent group?
- Do configuration conflicts produce errors or follow precedence?

### 19.1 Avoid unpredictable configuration

A sample precedence order:

1. Rule default.
2. Profile configuration.
3. Project configuration.
4. Permitted local overrides.

This is just one example. Actual precedence must be documented and inspectable so users see where an effective severity originated.

### 19.2 Rule groups and tags

Tags organize rules by topic such as `security`, `performance`, `style`, `governance`, or `correctness`. Users can enable an entire category without listing every rule ID.

Tags do not replace stable IDs. A single rule may carry multiple tags.

## 20. Performance and incremental analysis

In large projects, running every rule over the entire AST on every keystroke can be slow.

### 20.1 Scope of applicability

Rules can declare their scope:

- Single node.
- Single declaration.
- Single file.
- Single module.
- Whole project.

For instance, a rule banning short variable names can run per declaration. A rule checking conflicts between policies needs whole-project visibility.

### 20.2 Data dependencies of rules

For incremental analysis, the engine must know which data slices a rule depends on. When one policy changes, only rules touching that policy or impacted policy group need re-evaluation.

A rule reading the entire project configuration may invalidate when profiles change. A rule reading only one declaration can be recomputed solely when that node changes.

### 20.3 Caching

Result caching is safe only if the cache key includes every influencing factor:

- Semantic node content or version.
- Rule ID and version.
- Rule configuration.
- Profile.
- Schema version.
- Dependent data.

Omitting any factor can cause the engine to serve stale results after semantics changed.

### 20.4 Cancellation and limits

Rules running in an IDE should support cancellation. Rules running on large projects need node-count, time, and diagnostic caps to protect responsiveness.

## 21. Testing extensible rules

Every rule should have unit tests independent of the semantic engine plus integration tests with the registry and scheduler.

### 21.1 Unit tests

For `PolicyOwnerRequiredRule`:

- Policy with owner: no diagnostic.
- Policy missing owner: one diagnostic.
- Multiple policies: only policies lacking owners are flagged.
- Source range points to the exact declaration.
- Rule emits the right severity and ID.

Example:

~~~java
@Test
void reportsPolicyWithoutOwner() {
    SemanticModel model = modelWithPolicyWithoutOwner();
    DiagnosticCollector diagnostics = new DiagnosticCollector();

    rule.evaluate(model, testContext(), diagnostics);

    assertEquals(1, diagnostics.all().size());
    assertEquals(
        "company.policy-owner-required",
        diagnostics.all().getFirst().ruleId()
    );
}
~~~

Factory names and collector types are illustrative. Real tests should use the project's semantic model fixtures.

### 21.2 Registry tests

- Unique rule IDs register cleanly.
- Duplicate IDs are rejected.
- Providers return expected rules.
- Incompatible plugin API versions are rejected.
- Disabled rules are not invoked by the scheduler.

### 21.3 Scheduler tests

- Dependencies execute in proper order.
- Missing dependencies raise configuration errors.
- Rule dependency cycles are detected.
- Independent rules can run concurrently when permitted.
- Cancellation halts running rules.
- Diagnostic order is deterministic.

### 21.4 Integration tests

Run the full pipeline on DSL source:

1. Parse.
2. Resolve names and types.
3. Load profile.
4. Execute extensible rules.
5. Collect diagnostics.
6. Verify codes, severities, and source ranges.

Integration tests verify that extensions receive the exact semantic model produced by the compiler.

### 21.5 Compatibility tests

When bumping the compiler or extension API version, run tests against previously released plugins to catch contract breaks. Maintain a small suite of sample plugins as a compatibility check.

## 22. Common mistakes

### Putting every check into plugins

Core guarantees like name resolution or type safety might get skipped if treated as optional extensions.

**Remedy:** keep language invariants in the core; reserve extensions for configurable policies.

### Lacking stable rule IDs

Using display names as IDs breaks configurations and suppressions whenever wording changes.

**Remedy:** assign namespaced IDs and manage their lifecycle.

### Letting plugins mutate the AST freely

Execution order can alter outcomes and cause other rules to inspect inconsistent models.

**Remedy:** use immutable models during validation; put transformations in a dedicated phase.

### Relying on plugin load order

Classpath ordering is not a dependency contract.

**Remedy:** declare explicit dependencies and use a scheduler.

### Granting rules excessive permissions

Plugins may access unintended files, networks, or data.

**Remedy:** enforce least privilege, narrow capabilities, and isolate untrusted code.

### Failing to bound execution time

A looping rule or whole-project scan can hang the compiler.

**Remedy:** enforce cancellation, timeouts, and resource limits.

### Confusing rule failures with DSL program errors

A plugin might crash or be misconfigured. Never report plugin failures as if the DSL author wrote invalid code.

**Remedy:** separate infrastructure/plugin failures from semantic diagnostics.

### Unclear override configuration

Multiple profiles may configure conflicting severities for the same rule.

**Remedy:** define explicit precedence, surface the final value, and show configuration provenance.

### Skipping compatibility tests

AST or context changes can break older plugins.

**Remedy:** version APIs, negotiate capabilities, and maintain compatibility tests.

## 23. Process for designing an extensible rule system

When building a semantic rule framework for a DSL, follow these steps:

1. **Classify checks:** separate core invariants from extensible policies.
2. **Select the data model:** decide whether rules read the AST, semantic model, or a specialized IR.
3. **Design the API:** specify inputs, outputs, context, source ranges, and cancellation.
4. **Assign rule identifiers:** establish namespaces, stable IDs, metadata, and versions.
5. **Design registration:** choose explicit registration, `ServiceLoader`, or plugin manifests.
6. **Design phases:** specify whether rules run after parsing, name resolution, type checking, or domain analysis.
7. **Declare dependencies:** establish deterministic ordering and detect dependency cycles.
8. **Manage configuration:** support toggles, severities, profiles, groups, and suppressions.
9. **Restrict permissions:** expose only necessary data and services; cap resources.
10. **Standardize diagnostics:** share the same diagnostic model across compiler and IDE.
11. **Support incremental analysis:** identify data dependencies and cache keys.
12. **Test thoroughly:** unit, registry, scheduler, integration, and compatibility tests.

Start with a small API. Add dependency graphs, plugin isolation, or incremental scheduling only when actual scale and requirements demand them.

## 24. Comprehensive example: rule set for a pricing policy DSL

An organization defines a profile:

~~~yaml
profile: pricing-production

rules:
  core.undefined-symbol:
    enabled: true
    severity: error

  finance.discount-limit:
    enabled: true
    severity: error
    options:
      maximumPercent: 30

  company.policy-owner-required:
    enabled: true
    severity: warning

  company.audit-reason-required:
    enabled: true
    severity: error
~~~

The rules:

**`core.undefined-symbol`**

A core rule provided by the compiler. It runs after name resolution and cannot be disabled if the language requires every identifier to resolve.

**`finance.discount-limit`**

A domain rule verifying discounts do not exceed `maximumPercent`. It runs after type checking so literals and units are already normalized.

**`company.policy-owner-required`**

A governance rule checking that every policy declares an owner. It runs over the semantic model of policies.

**`company.audit-reason-required`**

A rule checking that sensitive actions include an audit reason. It can depend on action classification results from an earlier phase.

The scheduler produces this ordering:

~~~text
parse
  -> name resolution
  -> type checking
  -> action classification
  -> finance.discount-limit
  -> company.policy-owner-required
  -> company.audit-reason-required
  -> diagnostic aggregation
~~~

Independent rules in the same phase can run concurrently if the context is immutable. Diagnostics are sorted by source range and rule ID for deterministic output.

## 25. Self-check questions

1. How do core semantic rules differ from extensible rules?
2. What contract and metadata does a semantic rule require?
3. Why should rule IDs be stable and namespaced?
4. What is the responsibility of a rule registry?
5. How can `ServiceLoader` be used to register Java extensions?
6. Why should rules read an immutable semantic model?
7. How do rule phases and dependencies affect execution order?
8. When is it safe to run multiple rules in parallel?
9. How should severity, profiles, and suppressions be configured?
10. Why do plugins require permission and resource limits?
11. Distinguish a plugin failure from a DSL program diagnostic.
12. Under what circumstances can a rule provide a quick fix?
13. How do versioning and capability negotiation support compatibility?
14. Which rule dependencies must incremental analysis track?
15. What test groups are needed to ensure an extension framework works reliably?

Extensible rules allow a DSL to adapt to diverse domains and policies without bloating the language core. When APIs, phases, dependencies, permissions, diagnostics, and versioning are cleanly defined, additional rules operate consistently, remain easy to test, and stay manageable across projects.
