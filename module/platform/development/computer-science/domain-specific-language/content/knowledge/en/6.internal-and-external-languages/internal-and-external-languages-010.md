# Migration Roadmap

Over the evolution of a Domain-Specific Language (DSL), usage needs and user groups can change. A DSL initially intended solely for programmers may need to be offered to business specialists, operations staff, or external systems. Conversely, an external DSL designed for independent user configuration may become overly complex, leading the development team to move part of the description back to an API or internal DSL inside the host programming language.

Therefore, choosing between an **internal DSL** and an **external DSL** does not have to be a permanent decision across the entire product lifecycle. You can migrate gradually as requirements evolve. A good roadmap preserves business meaning, controls risk, supports users during the transition phase, and establishes clear criteria to conclude the migration.

This lesson presents how to plan a migration between the two DSL forms—especially evolving from an internal DSL to an external DSL—while also examining the reverse direction and the hybrid model.

## 1. Reviewing Differences Between Internal and External DSLs

An internal DSL is built using the syntax and capabilities of a host programming language. Users write domain descriptions as part of source code in that language. An external DSL has its own syntax, typically parsed by a parser and converted into an intermediate structure for execution.

For example, an internal DSL written in Kotlin can declare an order-processing workflow:

~~~kotlin
workflow("processOrder") {
    step("validate") {
        action = "validateOrder"
    }
    step("reserveStock") {
        action = "reserveInventory"
    }
    step("chargePayment") {
        action = "chargePayment"
    }
}
~~~

An external DSL can express the same intent in YAML:

~~~yaml
workflow: processOrder
steps:
  - id: validate
    action: validateOrder
  - id: reserveStock
    action: reserveInventory
  - id: chargePayment
    action: chargePayment
~~~

Both examples describe the same workflow conceptually. Syntax and processing differ:

| Aspect | Internal DSL | External DSL |
| --- | --- | --- |
| Syntax | Based on host language, e.g., Kotlin or Groovy | Has its own syntax, e.g., YAML, JSON, or custom grammar |
| Parsing | Usually handled by the host language's compiler or runtime | Needs a parser, validator, and syntax model |
| Tooling | Can leverage the host language's IDE, data types, refactoring, and debugger | Must build or integrate an appropriate editor, validator, formatter, and error reporting |
| Suitable users | Usually programmers familiar with the host language | Can serve users who do not write code in the host language |
| Code integration | Calls functions, libraries, and data types directly | Usually integrates via APIs, plugins, or an execution engine |
| Configuration distribution | Can be tied to code and build cycles | Can be stored, exchanged, and edited as standalone documents |
| Semantic control | Relies heavily on host language structures and rules | Can independently control DSL syntax, types, and semantics |

Neither form is always better. Migration is justified only when the benefits to users, processes, or architecture outweigh the cost of building and maintaining the new form.

## 2. When Is Migration Needed?

An internal DSL often fits well in early stages because the team can leverage the host language, libraries, and existing tools. As usage expands, several signs indicate that an external DSL should be considered.

### 2.1. Signs to Migrate from Internal to External

- Users need to write configurations but do not know or are not permitted to use the host programming language.
- Configurations must be generated, edited, or validated by another system.
- There is a desire to separate configuration data from source code and compilation cycles.
- Configurations need to be stored, exchanged, signed off, or versioned independently.
- Execution capabilities must be restricted so users only declare permitted operations.
- Internal syntax depends too heavily on host-language details, making upgrades or multi-language support difficult.

For example, a development team originally writes deployment workflows in a Kotlin DSL. Later, the operations department needs to adjust deployment parameters without modifying application code or running a build process. An external configuration file may be more suitable.

### 2.2. Signs to Migrate from External to Internal

Migration in the reverse direction can also happen:

- The external DSL is only used by a small group of programmers and every configuration still requires code changes.
- Custom syntax, parser, and supporting tools create high maintenance overhead.
- Users need the rich expressive power of the host language, such as data types, functions, and libraries.
- The external DSL has accumulated too many extension mechanisms, making semantics hard to understand.
- Independent configuration exchange matters less than code integration and refactoring.

For example, an external query DSL was originally designed for multiple business groups, yet in practice is only used inside backend code by programmers. The team may consider migrating to a typed API or an internal DSL in Kotlin.

### 2.3. Do Not Migrate Just for Novel Syntax

YAML or JSON syntax does not automatically make a language easy for business use. Users still need to understand concepts, properties, rules, and errors. Likewise, an internal DSL is not necessarily hard to approach if the host language provides expressive syntax and users are already familiar with it.

Before migrating, identify the real problem: which user group is struggling, which task is blocked, and how the new form solves that problem.

## 3. Key Principle: Separate Semantics from Syntax

A migration roadmap is easier to control when the DSL's meaning is not tightly coupled to a single syntactic form.

Suppose a DSL describes a workflow:

1. Validate the order.
2. Reserve inventory.
3. Collect payment.
4. Send notification.

The business meaning of the workflow is the core part. Kotlin DSL, YAML, or a custom textual language are merely different ways to express that meaning.

Architecture can be organized along this flow:

~~~text
Internal DSL -------+
                    |
                    v
           Intermediate Model
                    |
                    v
           Semantic Checking
                    |
                    v
            Execution Engine
                    ^
                    |
External DSL -> Parser
~~~

An intermediate representation (IR) holds the meaningful structure understood by the executor. For example, the IR can be a list of steps, each consisting of an identifier, action, parameters, and dependencies.

When both internal and external DSLs translate into the same IR, the team can change syntax without rewriting all execution logic. This provides a solid foundation for incremental migration and running both forms in parallel.

### 3.1. Building a Stable Domain Model

Before designing new syntax, determine:

- Domain concepts and properties.
- Permitted statement types or operations.
- Relationships and constraints among concepts.
- Data types, default values, and conversion rules.
- Execution order, conditions, loops, and side effects.
- Error handling rules and execution permission limits.

For example, a workflow step can be represented by syntax-independent data types:

~~~kotlin
data class WorkflowStep(
    val id: String,
    val action: String,
    val parameters: Map<String, String> = emptyMap(),
    val dependsOn: List<String> = emptyList()
)

data class WorkflowDefinition(
    val name: String,
    val steps: List<WorkflowStep>
)
~~~

This is a simple illustrative model. In a real system, use domain-appropriate parameter types rather than treating every value as a string, and specify how conditions, references, and error types are represented.

### 3.2. Define Semantics Once

Clarify how the same description behaves regardless of which syntax was used to write it.

For example, if one step depends on another, specify:

- Should the dependent step run only after the predecessor succeeds, or after it finishes in any status?
- What happens when a step fails?
- Can multiple steps depend on the same step?
- Are dependency cycles valid?
- Can any steps run in parallel?

If the internal DSL and external DSL interpret statements differently, users will receive inconsistent results. Therefore, the parser and builder should produce the same semantic model and share the same validator, planner, and executor.

## 4. Roadmap for Migrating from an Internal DSL to an External DSL

The process can be divided into small phases. You do not need to convert all configurations at once; start with a part that has clear demand and low risk.

### Phase 1: Audit the Existing Internal DSL

Collect existing DSL usages and classify them:

- Which syntax constructs are used frequently?
- Which features are public and relied upon by users?
- Which parts are merely internal utilities?
- Do any code snippets directly execute arbitrary logic?
- Which configurations need editing by non-programmers?
- What environment-dependent variations or behaviors exist?

Do not read only the builder or API definitions. Inspect real usage examples, running configurations, and related tests. Legacy cases may contain semantics not yet recorded in documentation.

The output of this phase is a feature catalog and a representative scenario set, along with priority and complexity levels.

### Phase 2: Define the Scope of the External DSL

Select the capabilities truly needed for the new user group. For example, if operations staff only need to select actions, parameters, and dependencies, the external DSL does not need to let them write arbitrary code.

Decide on:

- Whether to use a structured format like YAML/JSON or design a custom grammar.
- Whether configurations need expressions, variables, functions, or conditions.
- How resources and secrets are referenced.
- Naming and scoping rules.
- Format versioning.
- How errors are reported and error locations indicated.

Structured formats are usually a sensible choice for simple configurations. A custom grammar can fit when expressive syntax is needed, though it brings costs for building a parser, documentation, and editing tools.

### Phase 3: Design the Parser and Intermediate Model

The parser converts external text into data structures. Then, the semantic checker verifies whether that structure is valid in the domain.

Typical processing flow:

~~~text
DSL File
   |
   v
Read and parse syntax
   |
   v
Syntax tree / data structure
   |
   v
Type and semantic checking
   |
   v
Intermediate Representation (IR)
   |
   v
Planning and execution
~~~

Do not let the parser directly call business services or cause side effects while reading a file. The parser should focus on translating text into structure; checking and execution should be organized in separate layers.

With a YAML DSL, a YAML library can read it into data structures and then map them to domain types. Even though the library checks YAML syntax, the application still must check required fields, types, allowed values, references, and business constraints.

### Phase 4: Build an Adapter from the Internal DSL to the IR

If the current internal DSL is built using builders, add a mechanism to convert builder output into the same IR.

Example:

~~~kotlin
fun buildWorkflow(): WorkflowDefinition =
    WorkflowDefinition(
        name = "processOrder",
        steps = listOf(
            WorkflowStep(
                id = "validate",
                action = "validateOrder"
            ),
            WorkflowStep(
                id = "reserveStock",
                action = "reserveInventory",
                dependsOn = listOf("validate")
            )
        )
    )
~~~

This adapter preserves existing behavior and provides baseline data to compare against external parser output.

If the current internal DSL directly invokes APIs and creates side effects inside configuration blocks, separate description from execution first. That may be the largest part of the migration work.

### Phase 5: Run in Parallel and Compare

During the pilot phase, some workflows can be described in both forms:

- Internal configuration produces the first IR.
- External file produces the second IR.
- The system compares meaningful fields and expected behavior.
- The test suite verifies the two descriptions are equivalent across supported cases.

For example, the two IRs can be normalized for step order, default values, and parameter representation before comparison. Do not compare raw text because syntax and field order can differ while meaning is identical.

In production environments, do not execute both descriptions solely for comparison if they cause side effects such as charging money, sending notifications, or updating data. Compare in dry-run mode, use test data, or compare only the generated plans.

### Phase 6: Gradually Migrate Users and Configurations

Start with one user group, one workflow type, or a staging environment. Provide:

- Syntax migration documentation.
- Before-and-after equivalence examples.
- A validator run before applying configurations.
- Understandable error messages.
- Rollback instructions to the old form during the transition period.
- A channel to capture cases the new DSL cannot yet express.

Once usage data and verified behavior are obtained, expand to additional groups or configurations.

### Phase 7: Retire the Legacy DSL on Schedule

Retire the old internal DSL only when necessary use cases have been converted, users have moved to the new form, and no critical dependencies remain.

Retirement requires:

- Publishing a deprecation version or cutoff milestone.
- Sufficiently clear migration deadlines.
- Warnings when legacy configurations are detected.
- Replacement documentation and migration tooling if needed.
- A plan to remove transition code once no users remain.

Do not delete the old builder as soon as the new parser starts working. Ensure there is evidence that critical cases have been migrated and can be rolled back if issues arise.

## 5. Example of Migrating a Concrete Workflow

Suppose the original internal DSL is written in Kotlin:

~~~kotlin
workflow("approveRefund") {
    step("loadOrder") {
        action = "loadOrder"
    }

    step("checkPolicy") {
        action = "checkRefundPolicy"
        dependsOn("loadOrder")
    }

    step("issueRefund") {
        action = "issueRefund"
        dependsOn("checkPolicy")
        parameter("currency", "VND")
    }
}
~~~

The team wants to let operations staff declare workflows using YAML files. The external configuration might look like:

~~~yaml
version: 1
workflow: approveRefund
steps:
  - id: loadOrder
    action: loadOrder

  - id: checkPolicy
    action: checkRefundPolicy
    dependsOn:
      - loadOrder

  - id: issueRefund
    action: issueRefund
    dependsOn:
      - checkPolicy
    parameters:
      currency: VND
~~~

Both representations must translate into the same model:

~~~text
WorkflowDefinition
  name: approveRefund
  steps:
    - id: loadOrder
      action: loadOrder
      dependsOn: []
    - id: checkPolicy
      action: checkRefundPolicy
      dependsOn: [loadOrder]
    - id: issueRefund
      action: issueRefund
      dependsOn: [checkPolicy]
      parameters:
        currency: VND
~~~

The semantic checker must verify:

- The workflow name is non-empty and valid.
- Each step ID is unique.
- Each action is in the allowlist of permitted actions.
- References in `dependsOn` point to existing steps.
- The dependency graph contains no cycles if cycles are disallowed by the model.
- The `currency` parameter has a valid type and value.
- The current user is authorized to request a refund action.

After validation, the executor processes the IR under the same rules regardless of whether the input source was a Kotlin builder or YAML. Thus, the team changes how users write descriptions without creating two separate execution systems.

## 6. Migrating from an External DSL to an Internal DSL

Reverse migration is usually appropriate when an external DSL no longer serves the right user group or when deep integration with source code becomes more important.

The roadmap can include:

1. Collect configuration files and identify the syntax subset actually in use.
2. Define the corresponding IR or domain model structure.
3. Create typed builders or APIs in the host language.
4. Write a converter from external configurations to the builder/IR.
5. Migrate configurations one by one and verify behavior.
6. Retire the external parser once no users require an independent format.

For example, a YAML file:

~~~yaml
report:
  source: orders
  filter:
    status: PAID
  groupBy: customerId
  metric:
    name: revenue
    operation: sum
    field: total
~~~

Can be migrated to a Kotlin DSL:

~~~kotlin
report("paidRevenue") {
    source("orders")
    filter {
        equal("status", "PAID")
    }
    groupBy("customerId")
    metric("revenue") {
        sum("total")
    }
}
~~~

The internal form can leverage data types, functions, the IDE, and refactoring. However, if business users still need to edit reports without changing code, migrating completely to an internal form can reduce self-service capability. In that case, keeping the external format or supporting both may fit better.

## 7. Migration Strategies

Not every system needs the same migration approach. One of the following strategies can be chosen.

| Strategy | How It Works | Suitable When | Key Risk |
| --- | --- | --- | --- |
| Big bang | Replace the entire old DSL with the new DSL at one milestone | Small scope, few users, easily converted data | Hard to roll back if widespread issues arise |
| Incremental | Migrate by feature group, user group, or configuration | Large system, many use cases | Must maintain compatibility for a long period |
| Coexistence | Support both syntaxes and translate to the same IR | Transition time needed or multiple user groups | Increases testing and documentation costs |
| Adapter | Convert legacy configuration to the new model at the system boundary | Want to keep legacy system running while building new platform | Can prolong maintenance of the legacy format |
| Versioning | Maintain multiple syntax versions with upgrade rules | Configurations stored long-term or exchanged across systems | Increases parser and support complexity |

Strategies can be combined. For example, use an adapter to convert legacy configurations to the new IR, then gradually migrate user groups to the new syntax.

## 8. Compatibility and Version Management

When an external DSL is stored as standalone files, configurations can outlive the application version that created them. Therefore, clear version management is needed.

Example:

~~~yaml
version: 2
workflow: processOrder
steps:
  - id: validate
    action: validateOrder
~~~

The `version` field indicates which semantic version or schema the configuration follows. You must define:

- Which versions are supported.
- Which changes are backward-compatible.
- What default values new fields have.
- How removed legacy fields are handled.
- Automatic conversion paths or manual migration guides.
- How errors are reported when an unsupported version is encountered.

Do not assume a new parser can read every old configuration with the exact same meaning. Even a small change such as a default value, evaluation order, or error handling can alter behavior.

### 8.1. Compatible and Incompatible Changes

| Change Type | Example | Common Handling |
| --- | --- | --- |
| Adding an optional option | Adding a `description` field | Can be compatible if defaults are clearly defined |
| Adding a new action | Adding `generateReport` action | Update registry and permission checks |
| Renaming a field | `currency` to `currencyCode` | Provide alias or conversion tool |
| Changing a field type | `timeout` from number to string with unit | Needs migration and clear error messages |
| Changing default values | Default retries from 0 to 3 | Can alter behavior; requires versioning or explicit configuration |
| Removing syntax | Dropping a legacy action | Deprecation warning, retirement deadline, and replacement guide |

Classification must be based on actual semantics. An optional new field can still alter behavior if it affects planning or execution order.

## 9. Testing During Migration

Testing is the basis for proving that both DSL forms exhibit equivalent behavior within the supported scope.

### 9.1. Equivalence Testing

Select representative examples, write them in both old and new DSLs, and convert them to IR. Compare the normalized structures:

- Names and identifiers.
- Steps and order or dependency relationships.
- Parameters after applying default values.
- Conditions and expressions.
- Error and retry policies.

If the two IRs differ, determine whether it is a harmless syntactic difference or a semantic difference.

### 9.2. Parser and Error Message Testing

Include both valid and invalid cases:

- Missing required fields.
- Wrong data types.
- Values outside allowed sets.
- References to non-existent concepts.
- Duplicate identifiers.
- Dependencies forming cycles.
- Configurations using unsupported versions.
- Files with syntax errors or invalid nesting.

Error messages should clearly indicate the file, location or field path, cause, and fix suggestion when possible.

### 9.3. Execution Behavior Testing

Matching IRs provide strong evidence of equivalence at the model layer, yet are insufficient if the two paths use different execution logic. Verify that the same planner, executor, and policies are used for both input sources.

For operations with side effects, use a test environment, mock data, or dry-run mode. Do not repeatedly run real-world operations such as payments, sending emails, or deleting data solely for comparison.

### 9.4. Regression Testing

Keep important legacy configurations as a regression sample suite. With every change to the parser, schema, or IR, re-run these examples to catch unintended behavioral shifts.

## 10. Risk Management and Operations

Migrating a DSL can affect deployment configurations, data, permissions, and business processes. Plan for failure scenarios.

### 10.1. Parsing and Validation Errors

A new configuration might fail to parse or violate constraints. The system should validate before applying and never let a configuration error leave live state half-updated.

A pipeline can be used:

~~~text
Receive configuration
    |
    v
Check version
    |
    v
Parse
    |
    v
Validate schema and semantics
    |
    v
Generate plan
    |
    v
Review / approve
    |
    v
Apply
    |
    v
Monitor outcome
~~~

For sensitive configurations, separate creation, validation, approval, and execution permissions according to organizational policy.

### 10.2. Execution Permissions and Security

An external DSL may be edited by non-programmers. This makes restricting execution capabilities critical.

Do not allow configuration files to arbitrarily run OS commands, access files, or execute dynamic code if the goal is merely declaring business workflows. Instead, define an allowlist of actions, parameter types, required permissions, and resource scopes.

Secrets such as passwords, tokens, or API keys should be referenced through a secret store or secure provisioning mechanism. Never write them directly into DSL files or error logs.

### 10.3. Observability and Rollback Capability

During the transition phase, monitor:

- Rate of configurations parsed and validated successfully.
- Error counts by version and user group.
- Legacy features lacking equivalents yet.
- IR differences or test discrepancies.
- Execution errors after migration.
- Usage frequency of the legacy DSL versus the new DSL.

Maintain a way to revert to a known-valid configuration version or restore the old executor when incidents occur. For workflows that already produced side effects, rollback is not simply deleting changes; compensating actions or business recovery workflows may be needed.

## 11. Hybrid Model During the Transition Phase

In many systems, keeping both internal and external DSLs is a long-term choice rather than just a temporary phase.

For example:

- Programmers define actions and parameter types in Kotlin code.
- Operations staff configure action order in YAML.
- Both produce an IR.
- The executor only understands the IR and does not depend on the input source.

~~~text
Kotlin DSL -----> Builder ----+
                              |
                              v
                         Workflow IR
                              |
YAML DSL --------> Parser ----+
                              |
                              v
                       Validator / Planner
                              |
                              v
                         Runtime
~~~

This hybrid approach enables separation of responsibilities:

- Developers control which capabilities the system is allowed to perform.
- Operations staff configure the exposed options.
- The executor maintains unified semantics.
- The team can add other input formats without rewriting the runtime.

In return, documentation must be maintained for each form, adapters must be tested, and it must be clearly specified which features are configurable externally. Do not allow an external DSL to invoke every internal function unchecked.

## 12. Migration Completion Criteria

Before declaring migration complete, the team should have evidence for the following:

- In-scope use cases have been migrated or have an explicit decision to remain.
- New syntax and semantics are documented.
- Validators catch syntax, type, reference, and domain-constraint errors.
- Representative configurations have passed equivalence tests.
- Target users can author, validate, and operate configurations.
- Approval workflows, permissions, secret protection, and monitoring are established.
- Versioning and compatibility policies are published.
- Dependencies on the legacy DSL are identified with an action plan.
- A recovery path exists if a new configuration causes errors.
- Retirement of the legacy form has a clear deadline and communication.

If a few configurations can still only run in the internal DSL, the entire migration does not necessarily fail. They can remain within internal scope as long as the boundary is documented and does not confuse users.

## 13. Conclusion

Migrating between an internal DSL and an external DSL means changing how users express a problem domain. This process must start from real needs, define semantics and a domain model, and only then design appropriate syntax and tooling.

A safe roadmap typically separates semantics from syntax via an intermediate model, builds parsers or builders to bring DSL forms into the same structure, tests equivalence, and migrates users in stages. Version management, security, error reporting, rollback capability, and retirement plans must be designed right into the migration process.

Choose a DSL form based on users, tasks, and execution environment. If both the integrability of an internal DSL and the independence of an external DSL are needed, two inputs can be maintained sharing a single semantic model and a single executor. The goal of the roadmap is for users to keep describing domain work accurately while the system evolves without losing the meaning of existing configurations.
