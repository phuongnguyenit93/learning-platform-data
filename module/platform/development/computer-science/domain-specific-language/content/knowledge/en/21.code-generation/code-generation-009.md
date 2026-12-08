# Boundary Between Generated Code and Handwritten Code

In a system using a Domain-Specific Language (DSL), a compiler or generator typically creates source code, configurations, or artifacts from a declarative model. The automatically created parts are called **generated code**. Alongside them, developers still need to write custom logic, integrate services, handle edge cases, and extend behavior. Those parts are **handwritten code**.

Both kinds of code must coexist in a project without undoing each other's work. If developers directly edit files managed by the generator, the next code generation pass may overwrite their changes. If the generator tries to preserve every manual edit inside output files, it must resolve complex conflicts, merges, and region ownership.

Therefore, code generation design must define a clear boundary: what is the source of truth, which files the tool owns, where developers are permitted to extend, and how regeneration handles changes. A good boundary allows generated code to be recreated repeatedly while handwritten code stays stable, testable, and maintainable.

## 1. Generated Code and Handwritten Code

### 1.1. What Is Generated Code?

Generated code is the output of a tool derived from another descriptive source. That source can be:

- DSL files.
- Data schemas.
- UML or domain models.
- API definitions.
- Configuration files.
- Annotations or metadata.
- Templates and build parameters.

For example, from the model:

~~~text
entity Customer {
    id: CustomerId
    name: String
    email: Optional<String>
}
~~~

The generator can produce a Java class:

~~~java
public final class Customer {
    private final CustomerId id;
    private final String name;
    private final String email;

    public Customer(CustomerId id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public CustomerId getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
}
~~~

When the DSL model changes, the generator can recreate the Customer class. Thus, this Java class is an artifact managed by the generator.

### 1.2. What Is Handwritten Code?

Handwritten code is the portion maintained directly by developers. It typically contains:

- Specialized business rules not yet modeled in the DSL.
- Integrations with databases, APIs, or external systems.
- Error handling, logging, and telemetry.
- Security policies and access permissions.
- Adapters between generated models and existing systems.
- Application-specific extensions or customizations.
- Tests, fixtures, and supporting tools.

For example, the Customer class is auto-generated, while the email notification service is handwritten:

~~~java
public final class CustomerNotificationService {
    private final EmailGateway emailGateway;

    public CustomerNotificationService(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    public void sendWelcome(Customer customer) {
        emailGateway.send(customer.getEmail(), "Welcome");
    }
}
~~~

The service class uses Customer's API yet has its own lifecycle. When Customer is regenerated, the email-sending logic remains intact as long as the contract it relies on does not change.

### 1.3. Code Boundaries Are Ownership Boundaries

What matters is not only which files are auto-created. Ownership of each part must be defined:

| Component | Primary Owner | How Changes Are Made |
|---|---|---|
| DSL or source schema | Model designer | Edit the model and regenerate |
| Generated code files | Generator | Change managed sources or templates |
| Handwritten code files | Developers | Edit directly and review like application code |
| Extension APIs | Contract between generator and application | Versioned and compatible changes |
| Generator build & config | Project team | Manage parameters, versions, and regeneration workflow |

A file may contain both generated and handwritten sections, yet then the tool must enforce rules protecting handwritten regions. Without a clear mechanism, each file should belong to a single owner.

## 2. Why Separate Generated Code from Handwritten Code?

### 2.1. Regeneration Can Run Repeatedly

Generators are frequently re-run when:

- The DSL or schema changes.
- Templates are modified.
- The compiler is upgraded.
- A new target is added.
- Clean builds or CI need to recreate artifacts.

If handwritten code sits inside overwritten files, every regeneration can lose logic. This turns the generator into a project risk rather than a productivity tool.

### 2.2. Avoiding Drift Between Source and Output

Suppose a generator creates a Customer class from a schema. A developer adds a field directly into Customer.java without updating the schema. Subsequently:

- The schema is unaware of the new field.
- The generator does not recreate that field.
- The next generation pass may delete the edit.
- Other modules do not know whether to use schema fields or manually added fields.

The source of truth fractures across multiple places. When further changes are needed, the team no longer knows where to edit.

### 2.3. Aiding Review and Change Traceability

When generated files and handwritten files are separated, reviews can distinguish:

- Which changes come from the model.
- Which changes come from application logic.
- Which generator version created the output.
- Why an API or class changed.

This also helps diagnose large build diffs after a generator upgrade.

### 2.4. Supporting Multiple Applications Sharing a Model

One schema can generate shared classes for multiple applications. Each application has distinct logic and should not directly edit shared generated code just to serve one application.

Separating extensions allows one model to be consumed by many consumers with different behaviors.

### 2.5. Reducing Team Collaboration Conflicts

If a generator rewrites hundreds of files, manual edits inside them easily cause merge conflicts. Separating outputs and extension points reduces the number of files edited by multiple people simultaneously.

## 3. Source of Truth and Ownership Rules

### 3.1. Choose One Source of Truth per Kind of Information

A domain property should have one authoritative definition site. For example:

- Data types and fields live in the schema.
- Email-sending logic lives in the application service.
- Java templates live in the template directory managed by the generator team.
- Target configurations live in build configuration.

Never define the same property in both a schema and a handwritten class without clear synchronization rules.

### 3.2. Model-First vs. Code-First

There are two common approaches:

**Model-first:** the DSL model or schema is the primary source; code is generated from the model. To change structure, users edit the model and run the generator.

**Code-first:** handwritten source code is the primary source; tools read annotations or reflection to generate schemas, documentation, or adapters.

A system may combine both approaches, yet must specify transformation direction for each artifact. Generating code from models while simultaneously reverse-deriving models from code without precedence rules can create conflicting truths.

### 3.3. Do Not Edit Generator-Owned Artifacts Directly

A standard operational rule:

1. Identify files or directories owned by the generator.
2. Edit the corresponding DSL, schema, or template.
3. Re-run the generator.
4. Review the generated code diff.
5. Place custom logic in extension points or handwritten modules.

If a special change is needed solely for one application, add an adapter or extension class rather than modifying shared generated files.

### 3.4. Metadata Identifying Generated Files

Generators can add headers:

~~~java
// Generated by DslCompiler 2.4.
// Source: model/customer.dsl
// Do not edit this file directly.
~~~

Headers help developers and tools recognize file provenance. Metadata can include:

- Generator name.
- Generator version.
- Source file or model identifier.
- Generation timestamp if needed for auditing.
- Schema or IR version.
- Guidance on where to place extensions.

Do not rely solely on headers to determine ownership if the generator also manages a manifest or artifact list.

## 4. Organizing Output Directories

### 4.1. Separating Generated and Handwritten Directories

A simple structure:

~~~text
project/
  model/
    customer.dsl
    order.dsl
  src/
    main/
      java/
        app/
          CustomerService.java
          OrderWorkflow.java
  build/
    generated/
      sources/
        dsl/
          Customer.java
          Order.java
          CustomerRepository.java
~~~

The build/generated directory is recreated during builds. Handwritten code sits in src/main/java. The generator can wipe and recreate outputs without touching application logic.

### 4.2. Placing Generated Code in a Separate Source Set

Build tools can treat the generated directory as an independent source root. For instance, a Gradle configuration can add the generated directory to the source set:

~~~kotlin
sourceSets {
    main {
        java.srcDir(layout.buildDirectory.dir("generated/sources/dsl/main"))
    }
}
~~~

The code generation task must run before the compile task. Task outputs should be explicitly declared so Gradle understands dependencies and supports incremental builds.

### 4.3. Do Not Mix Generated Files into Handwritten Directories

If generated and handwritten files sit in the same directory without manifests or naming conventions, users struggle to tell which files are editable. Clean builds may also accidentally delete handwritten files.

### 4.4. When Should Generated Code Be Committed?

Generated source can be committed if:

- Consumers need to read generated code without running the generator.
- Target build environments lack the DSL compiler.
- Reviewing generated artifacts is part of the workflow.
- Outputs must be distributed as source packages.

It can be omitted from commits if:

- Builds can always recreate outputs reliably.
- Generated files are huge and create noisy diffs.
- Generators and dependencies are stably managed in builds.

This decision must be consistent. Whether committed or not, the source of truth must remain clear.

## 5. Patterns for Extending Generated Code

Editing generated code is rarely necessary to add behavior. Many design patterns let handwritten code extend auto-generated APIs.

### 5.1. Generator-Created Interface, User-Written Implementation

The generator can produce an interface:

~~~java
public interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
    void save(Customer customer);
}
~~~

The application writes the implementation:

~~~java
public final class JdbcCustomerRepository implements CustomerRepository {
    @Override
    public Optional<Customer> findById(CustomerId id) {
        // Query database
        return Optional.empty();
    }

    @Override
    public void save(Customer customer) {
        // Persist data
    }
}
~~~

The generator owns the contract; the application owns the implementation. When the contract changes, the compiler spots which implementations require updates.

### 5.2. Generated Base Class and Handwritten Subclass

The generator can create a base class:

~~~java
public abstract class GeneratedCustomerRules {
    protected boolean isPreferred(Customer customer) {
        return customer.getTier() == CustomerTier.GOLD;
    }
}
~~~

The application extends it:

~~~java
public final class CustomerRules extends GeneratedCustomerRules {
    public boolean canReceiveCampaign(Customer customer) {
        return isPreferred(customer) && customer.getEmail() != null;
    }
}
~~~

When the generator recreates GeneratedCustomerRules, CustomerRules persists.

The inheritance pattern fits when base classes are designed for extension and do not break subclasses across contract changes. If the generator alters constructors, final methods, or visibility, subclasses may need edits.

### 5.3. Composition and Delegation

A less inheritance-coupled approach wraps the generated object:

~~~java
public final class CustomerPolicy {
    private final GeneratedCustomerPolicy generated;

    public CustomerPolicy(GeneratedCustomerPolicy generated) {
        this.generated = generated;
    }

    public boolean canApply(Customer customer) {
        return generated.isEligible(customer)
                && customer.hasVerifiedEmail();
    }
}
~~~

Composition keeps handwritten logic in a dedicated class and invokes generated APIs via delegation. This eases swapping implementations and independent testing.

### 5.4. Partial Classes or Partial Types

Some languages, such as C#, support partial classes to split a single type across multiple files. The generator creates one part and developers write the rest:

~~~csharp
// Generated file
public partial class Customer
{
    public string Name { get; set; }
}
~~~

~~~csharp
// Handwritten file
public partial class Customer
{
    public string DisplayName => Name.Trim();
}
~~~

Both files are merged by the compiler into a single type. However, not all languages support partial types. Java lacks partial classes in this sense; Java typically uses interfaces, inheritance, composition, helpers, or delegation.

### 5.5. Callbacks and Hooks

The generator can expose callback hooks:

~~~java
public interface CustomerHooks {
    default void beforeSave(Customer customer) {}
    default void afterLoad(Customer customer) {}
}
~~~

The runtime or application passes an implementation:

~~~java
public final class AuditCustomerHooks implements CustomerHooks {
    @Override
    public void beforeSave(Customer customer) {
        // Record audit event
    }
}
~~~

Hooks need clear semantics: invocation timing, ordering, exception handling, thread context, and data access rights.

### 5.6. Strategy or Provider

If behavior varies per application, the generator can depend on a Strategy interface:

~~~java
public interface DiscountStrategy {
    Money calculate(Order order);
}
~~~

Handwritten code supplies the strategy:

~~~java
public final class LoyaltyDiscountStrategy implements DiscountStrategy {
    @Override
    public Money calculate(Order order) {
        // Loyalty program logic
        return Money.zero(order.currency());
    }
}
~~~

The generator emits calls to the abstraction; the application decides the implementation.

### 5.7. Annotations and Metadata

The generator can inspect annotations added by developers on source files or extension classes. Annotations suit declarative metadata like mapping names, validation, or serialization configs.

Do not use annotations to hide substantial logic. Business logic should live in testable, reviewable classes or functions.

### 5.8. Marked User Regions

Some generators permit user-managed regions inside generated files:

~~~java
// <user-code id="customer-custom-methods">
// Handwritten portion preserved during regeneration.
// </user-code>
~~~

The generator reads this region's content before writing the new file and reinserts it at the matching position.

This pattern helps when external tooling forces single-file output, yet incurs maintenance costs:

- Markers must be stable and unique.
- Regions must be parsed accurately.
- Missing or misnested markers must trigger errors.
- Renaming markers can sever links to old content.
- Merge conflicts can duplicate or corrupt regions.

If separating files or using interfaces is viable, those approaches are usually simpler than merging content co-owned by the generator and humans.

## 6. Templates and Generator Extension Points

### 6.1. What Is a Template?

A template describes how the generator builds artifacts from a model. Templates can be text files with placeholders, template engines, or code generators written in a programming language.

Simple template example:

~~~text
public class {{EntityName}} {
{{#each fields}}
    private final {{Type}} {{name}};
{{/each}}
}
~~~

Templates belong to the generator development team or the project owning the code generation pipeline. Application users may be allowed to customize templates if that is a supported extension point.

### 6.2. Distinguishing Templates from Generated Code

Templates are inputs to the generator; generated Java files are outputs. Editing a generated Java file is not equivalent to editing a template. If a change must apply to every entity, modify the template or generator.

### 6.3. Published Extension Points

A generator may expose:

- Template overrides.
- Pre-generation and post-generation hooks.
- Backend plugins.
- Naming strategies.
- Type mappings.
- Custom annotation processors.
- Interfaces or abstract classes to implement.

Extension points must be documented and versioned. Internal changes must not accidentally break extensions that users depend on.

### 6.4. Template Application Order

If a generator supports default and custom templates, specify the precedence order:

1. Generator default templates.
2. Project-level template overrides.
3. Permitted hooks or post-processors.
4. Output validation and file writing.

Do not let templates be selected arbitrarily by directory scan order or undocumented environment variables.

### 6.5. Template Overrides and Generator Upgrades

Custom templates may rely on internal generator structures. When upgrading the generator, legacy templates may miss placeholders or produce incompatible code.

Recommended practices:

- Record template API versions.
- Validate required placeholders.
- Provide minimal template examples.
- Emit clear messages when legacy templates are no longer supported.
- Test template overrides in the build.

## 7. Safe Regeneration Workflow

### 7.1. Regeneration Must Be Repeatable

Given the same model source, generator version, and configuration, the generator should emit identical output content. Determinism enables:

- Meaningful diff reviews.
- Reliable caching.
- Reproducible artifacts in CI.
- Detection of unexpected changes.

Do not let current timestamps, random file traversal order, or local machine paths cause unnecessary diffs.

### 7.2. Do Not Overwrite Outside Ownership

Before writing, the generator should know the list of files it manages. A manifest can be used:

~~~json
{
  "generator": "DslCompiler",
  "version": "2.4",
  "files": [
    "Customer.java",
    "Order.java",
    "CustomerRepository.java"
  ]
}
~~~

Manifests identify which files need updating or deletion when the model changes.

### 7.3. Removing Stale Generated Files

If an entity is removed from the DSL, its Java file may become stale. The generator must delete stale files only if certain of its ownership.

Never blindly wipe all files in an output directory if that directory might hold handwritten files or other tools' artifacts.

### 7.4. Atomic File Writes

A single generation run may emit many files. If the process stops mid-way, the output directory can contain half old artifacts and half new artifacts.

A safe implementation:

1. Generate all files into a temporary directory.
2. Validate outputs and filenames.
3. Only upon success, replace the directory or individual owned files.
4. Update the manifest after writes complete.

Replacements must be designed to avoid data loss if a write step fails.

### 7.5. Detecting Unintended Manual Edits

The generator can compare hashes or contents of current files against what was generated previously. If a file marked generated was manually edited, the tool can:

- Warn before overwriting.
- Require confirmation per build policy.
- Save a diff so users can migrate changes.
- Abort regeneration in safe mode.

In CI, behavior should be deterministic without user prompts. Builds can be configured to fail when manually edited generated files are detected.

### 7.6. Dry Run

Dry-run mode computes which files would be created, modified, or deleted without writing. It helps review the impact of large schema changes.

Dry-run output can include:

- List of new files.
- List of modified files.
- List of stale files.
- Projected diffs.
- Warnings about manually edited files.

## 8. User Regions and Merge Strategies

### 8.1. When Are User Regions Needed?

User regions fit when:

- An ecosystem or framework mandates a single file.
- Users must add methods directly into a generated type.
- Architecture cannot switch to composition or interfaces.
- The generator has a stable, testable marker parser.

### 8.2. Markers Need Stable Identifiers

Each region should carry a unique ID independent of line numbers:

~~~text
// <user-code id="customer-before-save">
// </user-code>
~~~

When templates change, the generator looks up by ID and reinserts old contents into the matching region.

### 8.3. Handling Missing Markers

If an old region held content while the new template omits its marker, the generator must not silently discard the content. It can:

- Error out and keep the old file intact.
- Export orphaned region content to a backup file.
- Produce a migration report for users to relocate logic.

### 8.4. Handling Duplicate or Nested Markers

Duplicate marker IDs leave the generator unsure which region is canonical. Nested or out-of-order closing markers confuse region boundary parsing.

Verify uniqueness, open/close ordering, and region structure before writing.

### 8.5. Merge Conflicts

If two branches modify the same user region, Git can produce conflicts just as with handwritten code. The generator should not attempt to resolve conflicts by picking an arbitrary version.

Users must resolve conflicts first, then re-run the generator and verify markers remain valid.

### 8.6. User Regions Are Not for All Logic

If an extension region grows large, it becomes a handwritten module embedded inside a generated file. Consider moving that logic into a dedicated class, using interfaces or composition for cleaner boundaries.

## 9. Java Patterns for Extending Generated Code

Java lacks C#-style partial classes. Therefore, choose structures matching the generated code contract.

### 9.1. Interfaces and Implementations

The generator creates an interface:

~~~java
public interface OrderValidator {
    ValidationResult validate(Order order);
}
~~~

The application implements it:

~~~java
public final class BusinessOrderValidator implements OrderValidator {
    @Override
    public ValidationResult validate(Order order) {
        if (order.getTotal().isNegative()) {
            return ValidationResult.invalid("Total must not be negative");
        }
        return ValidationResult.valid();
    }
}
~~~

Advantages:

- No edits to generated files.
- Implementations can be swapped in tests.
- Multiple applications can share the interface with custom logic.
- The Java compiler enforces the contract when the interface changes.

### 9.2. Extending a Generated Class

The generator creates an extensible class:

~~~java
public class GeneratedOrderFormatter {
    public String formatId(Order order) {
        return order.getId().toString();
    }
}
~~~

Handwritten code:

~~~java
public final class OrderFormatter extends GeneratedOrderFormatter {
    public String display(Order order) {
        return "Order #" + formatId(order);
    }
}
~~~

Consider constructors, visibility, final methods, and potential superclass changes during generator upgrades.

### 9.3. Composition

~~~java
public final class OrderService {
    private final GeneratedOrderMapper mapper;
    private final OrderRepository repository;

    public OrderService(
            GeneratedOrderMapper mapper,
            OrderRepository repository) {
        this.mapper = mapper;
        this.repository = repository;
    }

    public void save(OrderInput input) {
        Order order = mapper.toOrder(input);
        repository.save(order);
    }
}
~~~

Composition reduces coupling to the internal structure of generated classes. The service depends solely on public APIs.

### 9.4. Decorator

When adding behavior before or after an implementation:

~~~java
public final class AuditingOrderRepository implements OrderRepository {
    private final OrderRepository delegate;
    private final AuditLog auditLog;

    public AuditingOrderRepository(
            OrderRepository delegate,
            AuditLog auditLog) {
        this.delegate = delegate;
        this.auditLog = auditLog;
    }

    @Override
    public void save(Order order) {
        delegate.save(order);
        auditLog.record("order.saved", order.getId());
    }
}
~~~

Decorators add logging, caching, or checks without modifying the generated implementation.

### 9.5. Adapter

If generated code uses a different API from an existing system, adapters bridge the two contracts:

~~~java
public final class LegacyCustomerAdapter {
    private final GeneratedCustomer customer;

    public LegacyCustomerAdapter(GeneratedCustomer customer) {
        this.customer = customer;
    }

    public String legacyName() {
        return customer.getDisplayName();
    }
}
~~~

Adapters isolate generator changes from the rest of the application.

## 10. API Boundaries and Compatibility Across Generator Changes

### 10.1. Generated APIs Are Contracts

Handwritten code frequently depends on constructors, methods, fields, interfaces, and types produced by the generator. Those public elements form the generated code's API.

If the generator renames a method or alters a return type, handwritten modules may stop compiling.

### 10.2. Classifying API Changes

| Change | Potential Impact |
|---|---|
| Adding a new method | Usually non-breaking, except for interfaces with external implementations |
| Removing a method | Can break handwritten code compilation |
| Renaming a method | Breaks all callers using the old name |
| Changing parameter types | Can break call sites |
| Changing return types | Can break assignments and overrides |
| Changing constructors | Can break object instantiation code |
| Changing visibility | Can make APIs inaccessible |
| Changing semantics while preserving signature | Silently changes runtime behavior without compiler errors |

### 10.3. Semantic Compatibility

An API can keep its signature while changing meaning. For example, `getTotal` previously returned pre-tax totals, then the generator switches it to post-tax totals.

The Java compiler cannot catch this change. Documentation, contract tests, and versioning are needed to manage it.

### 10.4. Deprecation

When replacing an old method, the generator can retain the old method for a transition period marked deprecated:

~~~java
@Deprecated
public Money total() {
    return grandTotal();
}
~~~

Handwritten code gets time to migrate to the new API before the old method is removed in a major version.

### 10.5. Versioning Generated APIs

Generated artifacts should record:

- DSL or schema version.
- Generator version.
- Supported runtime API version.
- Template version if overridden.
- Output target or platform.

This metadata clarifies why two builds produced different code and lets older artifacts be reproduced when needed.

## 11. Build and Regeneration Workflow

### 11.1. Build Ordering

A typical pipeline:

~~~mermaid
flowchart TD
    A["DSL / source schema"] --> B["Run generator"]
    B --> C["Generated sources"]
    C --> D["Compile generated + handwritten"]
    E["Handwritten sources"] --> D
    D --> F["Unit and integration tests"]
    F --> G["Package artifact"]
~~~

The generator must finish before the target language compiler compiles the source set containing generated code.

### 11.2. Task Inputs and Outputs

The build tool must know:

- DSL and schema files as inputs.
- Generator binary or plugin as dependencies.
- Target configuration as inputs.
- Generated directory as outputs.

Accurate declarations ensure build caches and incremental builds behave properly.

### 11.3. Clean Builds

Clean builds delete managed outputs and regenerate from source. If handwritten code sits inside the output directory, cleaning can wipe it out accidentally. Thus, generated directories should stay separate from handwritten source roots.

### 11.4. Local Builds vs. CI

Local builds and CI must run the exact same generator version and configuration affecting outputs. If developers run a different generator version than CI, diffs appear even when DSL sources have not changed.

### 11.5. Checking That Generated Code Is Up to Date

If generated source is committed, CI can run the generator and verify whether the working tree changed. If it did, the repository holds outputs out of sync with sources.

If generated source is not committed, CI must regenerate before compiling and testing.

## 12. Version Control and Reviews

### 12.1. Committing Sources and Artifacts

When committing generated sources, always commit DSL sources and required metadata for regeneration. Never commit generated files alone while omitting the source of truth.

### 12.2. Reviewing Generated Code Diffs

Diffs can be large when templates or generator versions change. Reviews should check:

- Which changes stem from the source model.
- Which changes stem from templates.
- Which changes stem from generator upgrades.
- Whether stale files were properly removed.
- Whether handwritten files were impacted.

### 12.3. Do Not Hand-Edit to Clean Up Diffs

If generated code has awkward formatting, fix the formatter or template. Direct edits to output files will be lost on the next run.

### 12.4. Merging Branches

Two branches may alter the same schema or templates. After merging, re-run the generator from the merged source state to produce a unified artifact set.

Do not manually merge generated files when they can be cleanly regenerated from merged sources.

### 12.5. Reviewing Handwritten Code Independently

When handwritten code sits separately, reviews focus on application logic. Generated diffs can follow their own review workflow or be verified via regeneration.

## 13. Debugging Errors in Generated Code

### 13.1. Compilation Errors in Generated Files

The Java compiler may report an error on a line inside a generated file. Users need to trace back to:

- The DSL model producing that construct.
- The template that emitted the line.
- Handwritten code calling the generated API.

Headers and source mappings help identify origins.

### 13.2. Source Maps

The generator can store metadata mapping Java snippets back to DSL nodes:

~~~text
Generated range: Customer.java, lines 40-44
Source range: model/customer.dsl, lines 8-10
Node: FieldDeclaration(email)
~~~

When the compiler or runtime reports errors, tooling can display the DSL position instead of only the generated line.

### 13.3. Distinguishing Generator Bugs from Model Errors

If output is syntactically invalid for a valid model, it is likely a template or backend bug. If the model violates domain rules, the bug lies in the DSL source or semantic analyzer.

If generated code is valid yet handwritten code calls the wrong API, the bug lies in integration. Proper classification directs fixes to the right place.

### 13.4. Runtime Debugging

Generated code can be compiled with debug symbols or source map metadata. The runtime can report the rule name, DSL file, and corresponding action node.

### 13.5. Keeping Generated Code Readable

Meaningful variable names, stable formatting, and shallow nesting help developers read generated code when investigating issues. Generated code need not be optimized for manual editing, yet should be clear enough to debug.

## 14. Testing the Boundary Between Generated and Handwritten Code

### 14.1. Testing the Generator

Verify the generator produces expected files, signatures, and structures from an input model.

### 14.2. Testing Regeneration

Run the generator repeatedly on the same inputs and verify outputs remain stable. Verify handwritten files remain untouched.

### 14.3. Testing Extension Points

If the generator produces interfaces or hooks, test handwritten implementations and check compatibility across API changes.

### 14.4. Contract Testing

Handwritten consumers can be tested against generated APIs. Contract tests verify methods, types, and semantics that consumers rely upon.

### 14.5. Clean Build Testing

Delete generated outputs and run a build from source. The build must recreate all files and compile together with handwritten code.

### 14.6. Stale File Testing

Remove a declaration from the DSL and regenerate. Verify old generator-owned artifacts are deleted while handwritten files remain intact.

### 14.7. Generator Upgrade Testing

Run the new generator version on the same model and inspect API diffs. Tests should detect breaking changes and semantic shifts.

### 14.8. Source Mapping Testing

Trigger a traceable error from generated code back to the DSL and verify file, line, and column map accurately.

## 15. Common Boundary Scenarios

### 15.1. Users Edit Generated Files

If a manual edit needs to be kept, determine whether it is application logic or a model change. Application logic should move to an extension. Model changes belong in the DSL or schema.

### 15.2. Generator Needs a Custom Method

If the method can be defined via a hook or strategy, the generator should expose an extension point. If the method is specialized business logic, it belongs in a handwritten class.

### 15.3. Generated Class Lacks a Suitable Constructor

Write a handwritten factory or builder wrapping the generated constructor. If many applications need the same construction pattern, consider moving the factory contract into the generator or schema.

### 15.4. Generated API Changes

When methods or types change, update handwritten consumers, add deprecations if needed, and version artifacts. Never edit generated files to restore legacy APIs because regeneration will wipe those edits.

### 15.5. One Application Diverges from Others

Do not fork or edit shared generated code solely for one consumer when strategies, providers, adapters, or target configurations suffice.

### 15.6. Custom Templates Break After Upgrades

Template overrides must be checked against the new template API version. If incompatible, the generator should fail with an explicit diagnostic rather than emitting missing or broken files.

### 15.7. Generated Files Removed from Source Control

If generated sources are committed, deleting files can break builds unless the generator runs prior to compilation. Builds must explicitly model task dependencies and regeneration rules.

## 16. Security and Reliability

### 16.1. Generated Code Is Still Executable Code

Generated code can access data, files, networks, or APIs. Being auto-generated does not make it trustworthy by default.

### 16.2. Validating Generator Inputs

Type names, field names, and literals from DSLs must be validated and escaped per context. Inserting them directly into Java or SQL can break syntax or introduce injections.

### 16.3. Do Not Execute Arbitrary Templates

Template engines can evaluate expressions or call functions. Load templates only from trusted sources and restrict template capabilities if users can supply overrides.

### 16.4. Prevent Handwritten Code from Breaking Generated Invariants

Extension points should be designed so handwritten logic cannot arbitrarily mutate internal state relied upon by the generator or runtime. Using interfaces, immutable models, and validation restricts invalid mutations.

### 16.5. Dependency Control

Generator plugins and template packages must have controlled versions, origins, and permissions. Untrusted plugins can execute arbitrary code during builds.

### 16.6. Regenerating in Safe Environments

CI should execute generators with least-privilege permissions, resource limits, and without exposing unnecessary secrets to the code generation step.

## 17. Comprehensive Example: Generating a Model and Extending a Customer Service

Suppose the DSL defines:

~~~text
entity Customer {
    id: CustomerId
    name: String
    email: Optional<String>
    tier: CustomerTier
}
~~~

### 17.1. Generator-Owned Code

The generator creates:

~~~java
// Generated by DslCompiler.
// Source: model/customer.dsl.
// Do not edit this file directly.
public final class Customer {
    private final CustomerId id;
    private final String name;
    private final String email;
    private final CustomerTier tier;

    public Customer(
            CustomerId id,
            String name,
            String email,
            CustomerTier tier) {
        this.id = id;
        this.name = name;
        this.email = email;
        this.tier = tier;
    }

    public CustomerId getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
    public CustomerTier getTier() { return tier; }
}
~~~

This file is recreated when the model changes.

### 17.2. Handwritten Code Using Composition

~~~java
public final class CustomerProfileService {
    private final CustomerRepository repository;
    private final EmailGateway emailGateway;

    public CustomerProfileService(
            CustomerRepository repository,
            EmailGateway emailGateway) {
        this.repository = repository;
        this.emailGateway = emailGateway;
    }

    public void welcome(CustomerId id) {
        Customer customer = repository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));

        if (customer.getEmail() != null) {
            emailGateway.send(
                    customer.getEmail(),
                    "Welcome " + customer.getName());
        }
    }
}
~~~

The service depends on public APIs of Customer and the repository. It can evolve without touching generated files.

### 17.3. When the Model Adds a Field

If the DSL adds phoneNumber, the generator updates Customer and its constructor. The service may need no changes if it does not use the new field. If the constructor is called directly in many places, those call sites may need updating; a factory or builder reduces coupling to constructor signatures.

### 17.4. When Custom Logic Must Be Shared

If multiple services need email validation rules, place that rule in a handwritten EmailPolicy or model it as a shared contract. Never duplicate logic across generated files.

### 17.5. Regeneration and Review

Workflow:

1. Edit customer.dsl if domain structure changes.
2. Run the generator.
3. Review diffs of Customer.java and related artifacts.
4. Compile alongside handwritten code.
5. Run tests for models, repositories, and services.
6. Commit DSL sources, generator configuration, and artifacts per repository policy.

There is no need to edit Customer.java directly to retain email-sending logic; that belongs in CustomerProfileService.

## 18. Boundary Design Checklist

When designing a generator, the team can specify:

| Question | Decision Needed |
|---|---|
| Where does the source of truth live? | DSL, schema, code, or configuration |
| Which files does the generator own? | Output list or manifest |
| Where does handwritten code live? | Separate source root or extension module |
| How do users extend it? | Interfaces, composition, subclasses, hooks, or user regions |
| How does regeneration handle stale files? | Controlled deletion while protecting non-owned files |
| How are manual edits detected? | Headers, hashes, manifests, or diffs |
| Are generated APIs versioned? | Schema, generator, and contract versions |
| How are custom templates supported? | Template API and compatibility policy |
| How do generation errors trace to source? | Source spans or source maps |
| In what order does the build run? | Generator before compilation and testing |
| How does CI verify reproducibility? | Clean builds and diff checks |

## 19. Common Pitfalls

### 19.1. Editing Generated Files Directly

Changes can be lost on the next regeneration pass. Move logic to handwritten modules or move model changes back to the DSL source.

### 19.2. Placing Handwritten Files in Cleaned Directories

Clean builds can delete them accidentally. Generated outputs and handwritten sources need separate locations.

### 19.3. Not Publishing Extension Points

Users are forced to edit generated files because no official extension mechanism exists. Generators should offer extension APIs fitting anticipated needs.

### 19.4. Creating Too Many User Regions

A file packed with custom regions becomes hard to understand and merge. If custom logic has substantial structure, extract it into dedicated classes or modules.

### 19.5. Not Managing Stale Files

Files generated from deleted declarations linger and may still get compiled or packaged. Manifests help the generator delete only artifacts it owns.

### 19.6. Not Testing Repeatability

Generators producing differing diffs across runs undermine review and caching trust. Outputs must be deterministic for identical inputs and configuration.

### 19.7. Changing Generated APIs Without a Migration Path

A single signature change can break many handwritten modules. Deprecation, versioning, and consumer testing are required.

### 19.8. Treating Generated Code as Exempt from Review

Generated code can contain template bugs, type mapping errors, or injections. It still needs testing and quality control like any software artifact.

## 20. Workflow for Building and Operating a Generator

A practical workflow can include:

1. **Define sources of truth:** pick DSL, schema, or code as authoritative per kind of information.
2. **Define ownership:** list directories and files managed by the generator.
3. **Design generated APIs:** create stable interfaces, data types, and contracts.
4. **Design extension points:** select composition, delegation, subclasses, hooks, or template overrides.
5. **Organize source roots:** separate generated outputs from handwritten code.
6. **Attach metadata:** headers, manifests, and versions.
7. **Implement safe regeneration:** dry run, temporary staging, validation, and controlled replacement.
8. **Manage stale files:** delete only artifacts verified as generator-owned.
9. **Integrate with builds:** declare inputs/outputs and task dependencies.
10. **Test boundaries:** regeneration, clean builds, extension contracts, and source mappings.
11. **Version APIs:** deprecations and breaking-change migration paths.
12. **Monitor in CI:** ensure artifacts are reproducible and handwritten code is never overwritten.

## 21. Self-Assessment Questions

1. How do generated code and handwritten code differ in ownership and lifecycle?
2. Why does editing generated files directly risk losing changes?
3. What role does the source of truth play when DSL and source code coexist?
4. Why should generated outputs reside in dedicated directories?
5. How do interfaces, composition, and inheritance support extending generated code?
6. Does Java have partial classes? Which alternative patterns can be used?
7. What marker and merge rules do user regions require?
8. How do manifests help manage stale files?
9. Why does a generator need determinism and safe file writing?
10. When generated APIs change, how do deprecation and versioning help?
11. In what order must builds schedule code generation and compilation tasks?
12. How do you verify regeneration does not overwrite handwritten code?

## Conclusion

The boundary between generated code and handwritten code is a boundary of source of truth, ownership, and lifecycle. Generated code should be recreated from DSLs, schemas, or templates; handwritten code should reside in extensions with explicit contracts. Separating directories, using manifests and headers, designing interfaces or composition, managing templates, and controlling regeneration protect application logic across repeated updates.

A reliable generator must produce deterministic outputs, write files under control, detect out-of-ownership edits, manage stale artifacts, and retain links to sources. Generated APIs must also be versioned and tested alongside handwritten consumers. When these rules are designed from the start, teams can evolve models and regenerate code frequently without losing human-maintained logic.
