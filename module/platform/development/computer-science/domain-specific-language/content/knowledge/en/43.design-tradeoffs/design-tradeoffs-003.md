# Safety

In designing a system built around a Domain-Specific Language (DSL), safety is the ability to prevent programs, data, users, or integrated components from causing unintended impacts beyond acceptable limits. A DSL may read files, query databases, execute rules, invoke APIs, generate code, or provision resources. Consequently, flaws in language design, runtime, or configuration can expose data, corrupt state, exhaust resources, disrupt services, or trigger unintended actions.

**Safety** in design trade-offs goes beyond defending against attacks. It encompasses correctness, data protection, privilege boundaries, side-effect control, recoverability, error handling, and preventing the system from entering hazardous states. **Security** focuses on preventing unauthorized access, modification, or tampering. The two concepts overlap without being identical: a system can suffer no external attack yet still cause damage due to logic bugs; conversely, a system can be functionally accurate yet vulnerable to exploitation.

Safety always carries costs and trade-offs. More checks can increase latency; strict sandboxing can restrict extensibility; immutable data can increase memory usage; confirming sensitive actions can slow workflows. The design goal is to identify risks, select proportionate controls, and make clear which guarantees hold and which boundaries remain.

## 1. Safety in the DSL Context

DSLs commonly provide abstractions so users can describe behavior at the domain level. However, abstraction does not eliminate the power of the underlying runtime. A short expression can trigger a massive query, write to a database, call external services, or generate thousands of artifacts.

Risk scenarios include:
- A rule accidentally deletes too many records.
- A query omits a filter, causing a full data scan.
- Generated SQL concatenates input strings, enabling injection.
- A plugin accesses files outside the workspace.
- A workflow retry creates duplicate transactions.
- Recursive expressions without bounds exhaust the stack.
- Regular expressions cause CPU exhaustion.
- A migration modifies data without a backup.
- The runtime uses a default timezone different from the business environment.
- A partial failure leaves inconsistent state behind.

Safety must be considered across every layer: language syntax, type system, compiler, generator, runtime, API, storage, plugin manager, build system, deployment, and operations.

## 2. Safety, Security, Reliability, and Correctness

These related concepts target distinct objectives:

| Concept | Objective | Example |
|---|---|---|
| Safety | Prevent harmful impacts or hazardous states | Do not delete data when a migration fails |
| Security | Prevent unauthorized access and actions | Users cannot read another tenant's data |
| Reliability | Maintain service availability and recover from faults | Runtime restarts cleanly after a crash |
| Correctness | Produce results matching semantics | Fee calculation rule uses the right formula |
| Privacy | Protect personal information | Diagnostic bundles redact tokens and PII |
| Resilience | Continue operating or recover when dependencies fail | Queues retry with bounded limits |

A safe design coordinates these properties. For example, retries improve reliability, yet retrying a non-idempotent payment action can harm safety by double-charging.

## 3. Identifying Assets and Impact

Before choosing safeguards, identify what the system is protecting.

Assets may include:
- DSL source files and models.
- Generated code/artifacts.
- Business data.
- Credentials and secrets.
- Plugin packages.
- Runtime configuration.
- Database schemas and transaction state.
- User identities and authorization policies.
- Audit trails.
- Availability and compute resources.

For each asset, determine:
- Confidentiality requirements.
- Integrity requirements.
- Availability requirements.
- Who is permitted to read/write/execute.
- Consequences if data is corrupted or lost.
- Recoverability and acceptable recovery time.

For instance, losing a cache file might merely slow down a build. Losing an audit record of a financial decision can create compliance exposure. Both kinds of data warrant different levels of protection.

## 4. Threat Modeling and Risk Assessment

Threat modeling identifies how the system could be misused or attacked. Risk assessment evaluates likelihood and impact.

A straightforward workflow:
1. Map data flows and trust boundaries.
2. Identify actors and their privileges.
3. Enumerate assets and entry points.
4. Identify threats and failure modes.
5. Assess likelihood and impact.
6. Select controls.
7. Identify residual risk.
8. Verify controls through testing and monitoring.

Example data flow:

~~~mermaid
flowchart TD
    A[User or CI] --> B[DSL source]
    B --> C[Parser and compiler]
    C --> D[Generated artifact]
    D --> E[Runtime]
    E --> F[Database]
    E --> G[External API]
    H[Plugin] --> C
    H --> E
~~~

Trust boundaries may lie between user source and the compiler, between plugins and the host, between the runtime and the database, or between the application and external APIs. Each boundary requires appropriate validation, authentication, authorization, and error handling.

Threat modeling should not be a one-time exercise. Whenever a plugin API, new function, or deployment capability is added, the attack surface changes and should be reviewed again.

## 5. Secure by Default and Least Privilege

Secure by default means the default configuration is safe. Least privilege means each component holds only the permissions needed to perform its task.

Examples:
- A query DSL defaults to read-only; writing requires declaring a capability.
- A generator plugin may only write to its assigned output directory.
- A compile build task has no permission to deploy to production.
- Runtime functions do not automatically access the filesystem or network.
- Users do not receive admin privileges unless explicitly granted.
- Secrets are supplied via credential handles rather than embedded in source files.

A capability model may be expressed as:

~~~text
task "generateClient" {
    capabilities {
        workspace.read
        generatedOutput.write
    }
    action {
        generateClient()
    }
}
~~~

Capability declarations only matter if the runtime enforces them. If every plugin still runs with full host process privileges, permission manifests are merely descriptive.

## 6. Safety in Language Design

Language design can reduce risk by restricting dangerous constructs.

Options include:
- Disallowing arbitrary code execution inside expressions.
- Separating pure expressions from commands with side effects.
- Requiring explicit capabilities for file/network/database access.
- Bounding recursion or providing bounded iteration constructs.
- Controlling dynamic evaluation.
- Using typed identifiers and paths instead of raw strings.
- Defining evaluation order explicitly.
- Distinguishing `null`, `missing`, and `error`.
- Disallowing ambiguous implicit conversions.
- Restricting reflection or runtime class loading from untrusted sources.

For example, a DSL can distinguish:

~~~text
expression {
    total = quantity * unitPrice
}

command {
    reserveInventory(orderId)
}
~~~

Expressions can be evaluated safely and deterministically. Commands have side effects requiring permissions, auditing, and transaction policies.

Not every DSL needs a sandbox. An internal DSL authored solely by trusted developers has a different threat model from a DSL allowing customers to upload source files. Design according to actual trust levels.

## 7. Type Safety and Domain Types

The type system can catch certain errors before runtime.

Examples:
- Preventing mixing `CustomerId` with `OrderId`.
- Preventing adding `Money` to `Duration`.
- Preventing passing raw strings as SQL identifiers.
- Preventing using nullable values as non-null.
- Preventing calling functions with wrong argument types.
- Preventing unvalidated artifacts from serving as production inputs.

Domain types:

~~~text
type CustomerId = UUID
type OrderId = UUID
type Money<VND> = Decimal
type Percentage = Decimal
~~~

Even though `CustomerId` and `OrderId` share `UUID` as their representation, the type system can prevent accidental mix-ups. Unit-aware types also help prevent currency or duration conversion mistakes.

Type safety does not replace runtime validation. External inputs still require verification, and improper type assertions can still cause failures.

## 8. Input Validation and Trust Boundaries

Data arriving from users, files, networks, plugins, or external services must be treated as untrusted until validated.

Validation layers:
- Transport size and content type.
- Syntax/schema.
- Types and nullability.
- Range/length/cardinality.
- Cross-field constraints.
- Domain invariants.
- Authorization and ownership.
- Resource quotas.

Example:

~~~text
input QueryRequest {
    pageSize: Integer min 1 max 100
    sortBy: SortField
    filter: FilterExpression maxDepth 8
}
~~~

Bounding `pageSize` and filter depth prevents oversized queries. `SortField` should be an enum/allowlist rather than an arbitrary string concatenated into SQL.

Validation should run early before causing side effects. However, domain invariants that depend on current state must be re-checked inside a transaction to avoid race conditions.

## 9. Preventing Injection and Unsafe Interpretation

Injection occurs when data is unintentionally interpreted as code or commands.

Common surfaces:
- SQL injection.
- Shell command injection.
- Template injection.
- Expression injection.
- Path traversal.
- LDAP/query injection.
- HTML/JavaScript injection.
- Unsafe deserialization.

Safeguards:
- Use parameterized queries.
- Use typed APIs instead of shell string concatenation.
- Allowlist identifiers and operators.
- Escape outputs according to context.
- Never evaluate source code assembled from untrusted input.
- Constrain file paths within the workspace.
- Use parsers/schemas rather than regex for complex structures.
- Verify the type and origin of deserialized objects.

For example, a query DSL should express:

~~~text
query orders {
    where customerId == input.customerId
}
~~~

The compiler generates parameter bindings instead of concatenating `customerId` into SQL text. If sorting columns are selectable, the compiler resolves `SortField` against an allowlisted identifier.

## 10. Safe Evaluation and Resource Limits

An expression can be syntactically valid yet consume unbounded resources—such as recursion, regex matching, nested queries, or collection operations over large datasets.

The runtime can enforce:
- Maximum evaluation steps.
- Execution timeouts.
- Maximum recursion depth.
- Maximum collection size.
- Maximum query rows.
- Regex timeouts or a safe regex engine.
- Memory budgets.
- Network request budgets.
- Maximum generated artifact size.
- Cancellation tokens.

Example:

~~~text
runtimePolicy {
    maxSteps = 100000
    maxDepth = 64
    timeout = 2s
    maxCollectionItems = 10000
}
~~~

Exceeded limits must emit clear diagnostics. Never allow a single expression to consume unbounded CPU or exhaust the host heap.

Resource limits can impact legitimate workloads. Support explicit tenant/task-level quotas with metrics, and prevent users from elevating their own quotas beyond permitted bounds.

## 11. Sandboxing and Isolation

Sandboxes restrict what code or plugins can do. Isolation levels include:

- Language-level sandbox: permits only a restricted set of expressions/functions.
- Capability sandbox: grants permissions per operation.
- Filesystem sandbox: restricts accessible paths.
- Process/container isolation: bounds CPU, memory, network, and filesystem access.
- VM/process isolation: isolates crashes and runtimes.
- Network policy: permits only approved endpoints.

In-process plugins execute quickly and share objects easily, yet they can access host process privileges. Separate classloaders reduce dependency conflicts without providing a complete security sandbox.

Out-of-process plugins provide stronger boundaries at the cost of protocols, serialization, timeouts, retries, and process management. Choose based on trust levels and potential damage if a plugin fails or turns malicious.

## 12. Safety of Plugins and Extensions

Plugins are executable code loaded into the host or a helper process. Controls must cover:
- Publisher identity.
- Package checksums/signatures.
- Host API compatibility.
- Dependency provenance.
- Permissions.
- Resource usage.
- Lifecycle.
- Extension registration.
- Upgrade/rollback.
- Unload/cleanup.

A plugin manifest may declare:

~~~yaml
plugin:
  id: com.example.dsl.report
  version: 2.0.0
permissions:
  - workspace.read
  - generatedOutput.write
  - network.connect: reports.example.com
~~~

The host must enforce permissions and verify packages. Never automatically install plugins from untrusted sources or upgrade production to `latest` without review.

Plugin failures should be isolated according to policy. A faulty formatter plugin need not crash the entire workbench; however, if a plugin is mandatory for a production decision, the host must fail closed rather than silently skipping it.

## 13. Authentication and Authorization

Authentication determines who is calling. Authorization determines what the caller is permitted to do on which resources.

A DSL API must specify:
- Where identity comes from.
- Roles and permissions.
- Tenant scope.
- Resource ownership.
- Which functions/actions require capabilities.
- Whether delegated access is permitted.
- Whether permissions are checked at the gateway, service, or both.
- When policy updates take effect.

Never trust a role or tenant ID supplied by the client in a request body. Security context must be constructed from verified identity and propagated across layers.

Authorization must apply equally to queries, exports, diagnostics, and support bundles. A model-reading endpoint can accidentally leak another project's source code if it only checks authentication.

## 14. Data Safety and Integrity

Data safety includes:
- Not writing corrupted or wrong data.
- Not losing data on failure.
- Not creating duplicate side effects.
- Defining transaction boundaries.
- Providing backup and restore.
- Maintaining migration plans.
- Recording audit trails.
- Tracking checksums/provenance for artifacts.
- Enforcing retention and deletion policies.

Database constraints serve as the final line of defense:
- `NOT NULL`.
- `CHECK`.
- `UNIQUE`.
- `FOREIGN KEY`.
- Transaction isolation.
- Optimistic/pessimistic locking.

API validation catches errors early without replacing database constraints. Two concurrent requests can both pass validation before inserting; unique constraints must enforce final integrity.

## 15. Transactions, Rollback, and Compensation

A workflow DSL may execute multiple steps. If a later step fails, you must determine whether prior state can be rolled back or requires compensation.

Example:

~~~text
workflow "purchase" {
    reserveInventory()
    chargePayment()
    createShipment()
}
~~~

If `chargePayment` succeeds while `createShipment` fails, a simple database transaction cannot undo a payment in an external system. Compensation actions such as a refund or cancelling the reservation are required.

A safe design requires:
- Defining transaction boundaries.
- Distinguishing local transactions from distributed workflows.
- Using idempotency keys.
- Persisting step states.
- Defining retry policies.
- Providing compensation actions.
- Supporting timeouts/cancellation.
- Providing manual recovery paths.

Never assume every side effect can be rolled back automatically.

## 16. Idempotency and Retry Safety

An idempotent operation can be repeated without producing additional unintended effects.

For instance, `PUT` of a configuration to the same value can be idempotent. `POST` creating a payment is typically not idempotent without an idempotency key.

When retrying:
- Distinguish transient errors from permanent errors.
- Use bounded attempts.
- Apply backoff and jitter.
- Store operation IDs.
- Deduplicate events/commands.
- Check state before retrying side effects.
- Record audit logs.
- Provide dead-letter queues or manual recovery.

A workflow DSL should declare whether an operation is retryable and under what conditions. Retrying every failure by default can cause duplicate charges, duplicate emails, or repeated writes.

## 17. Failure Modes and Fail-Safe Behavior

Fail-safe behavior defines how the system reacts when it cannot continue safely.

Examples:
- Authorization service unavailable: deny sensitive operations instead of allowing them.
- Policy engine error: do not auto-approve if approval is mandatory.
- Database transaction failure: roll back.
- Cache error: fall back to the source of truth if safe.
- Mandatory plugin fails to load: fail the build explicitly.
- Optional formatter error: continue with a warning if the contract allows.

Distinguish fail-open and fail-closed:
- Fail-open prioritizes availability, yet may permit actions without verification.
- Fail-closed prioritizes safety, yet may interrupt service availability.

The choice depends on consequences. A documentation page can fail-open; an authorization or payment decision typically requires fail-closed.

## 18. Error Handling and Safe Information Disclosure

Errors must provide enough information for diagnosis without exposing sensitive details.

An error model may include:
- Stable error code.
- Safe message.
- Source location.
- Correlation ID.
- Retryability.
- Expected input shape.
- Redacted context.

Never return:
- Internal stack traces.
- SQL queries containing secrets.
- Sensitive file paths.
- Access tokens.
- Connection strings.
- Unrelated user data.

Internal logs can hold richer detail while still requiring redaction and access control. External error responses and support bundles should have separate policies.

## 19. Concurrency and Race Conditions

Two tasks or requests may read or write the same resource concurrently. Race conditions can cause:
- Lost updates.
- Duplicate records.
- Inconsistent caches.
- Overwritten output files.
- Plugin registries mutating during lookups.
- Workflows executing side effects twice.

Safeguards:
- Transaction isolation.
- Optimistic locking/version fields.
- Pessimistic locking when necessary.
- Atomic file replacement.
- Unique constraints.
- Idempotency.
- Immutable snapshots.
- Thread-safe registries.
- Resource locks.
- Deterministic task graphs.

Avoid global locks across all operations if they severely degrade throughput. Locks should have narrow scopes, timeouts, and contention diagnostics.

## 20. Safe File and Artifact Handling

DSL compilers and build systems commonly read source files and write generated artifacts.

Requirements:
- Constrain paths to the workspace root.
- Prevent path traversal.
- Do not follow symbolic links outside permitted directories if prohibited by policy.
- Verify output ownership.
- Write to a staging area and perform atomic moves.
- Do not overwrite user-authored files without ownership checks.
- Verify checksums.
- Limit archive expansion.
- Avoid symlinks in packages.
- Keep secrets out of generated artifacts.

For example, safe path handling must resolve the canonical path and verify that it remains inside the output root. Simple string prefix checks fail when paths contain parent traversals or symlinks.

## 21. Supply Chain and Dependency Safety

A build DSL may download plugins, libraries, generators, or compiler extensions. Risks include:
- Substituted dependencies.
- Unpinned versions.
- Forged packages.
- Typosquatting.
- Vulnerable transitive dependencies.
- Build scripts downloading and executing unintended code.

Safeguards:
- Pin versions or use lockfiles.
- Verify checksums/signatures.
- Use trusted repositories.
- Review plugin permissions.
- Scan for vulnerabilities.
- Track provenance.
- Use reproducible builds where appropriate.
- Restrict network access during builds.
- Maintain a dependency inventory/SBOM.

Do not trust package names or TLS alone. Integrity and publisher identity must be verified according to policy.

## 22. Privacy and Data Minimization

A DSL platform may process personal or sensitive business data. Safety requires examining:
- Which data is collected.
- What purpose the data serves.
- Who has access rights.
- Whether logs capture payloads.
- Whether caches store sensitive data.
- Whether data exports are restricted.
- Retention and deletion schedules.
- Backup and encryption controls.
- Data residency requirements, if any.

Diagnostic bundles should redact tokens, passwords, keys, and PII. Support should not request production dumps when a synthetic fixture suffices to reproduce the issue.

Data minimization reduces both the impact of breaches and the cost of protection.

## 23. Observability and Auditing

Safety requires observability to detect anomalous behavior and reconstruct incidents.

Signals include:
- Structured logs.
- Metrics.
- Distributed traces.
- Audit events.
- Build/task reports.
- Plugin lifecycle events.
- Decision traces.
- Data migration reports.
- Access denial events.

Audit records must capture actor, action, target, timestamp, outcome, and correlation ID. Avoid logging secrets or full sensitive payloads.

A decision record may store the ruleset version, runtime version, input reference/hash, and outcome to explain a decision. Read access to audit records must be controlled because provenance can contain sensitive metadata.

## 24. Safe Defaults and Usability Trade-Offs

Safety controls that are too cumbersome push users to bypass them. Therefore, usability is part of safety.

Examples:
- Safe read-only defaults with a clear escalation path.
- Confirmation prompts for destructive actions, without prompting on every minor edit.
- Diagnostics explaining how to fix issues rather than merely blocking.
- Quotas with clear notices and a process to request higher limits.
- Migration tools offering previews and backups.
- Permission requests asking only for necessary capabilities.
- Sandboxes offering workload-appropriate profiles.

Avoid alert fatigue. If every action raises a warning, users will ignore critical alerts. Warnings should reflect actual risk and offer concrete remediation.

## 25. Performance and Safety Trade-Offs

Controls incur costs:
- Deep validation increases CPU usage.
- Encryption adds latency.
- Audit logging increases I/O.
- Sandboxing adds overhead.
- Long transactions increase lock contention.
- Immutable snapshots increase memory if retained too long.
- Signature verification lengthens plugin installation.

Costs can be optimized while preserving guarantees:
- Validate early and reuse results keyed by fingerprint.
- Use streaming instead of materializing huge payloads.
- Batch audit writes without sacrificing required durability.
- Limit transaction scope.
- Cache public metadata, never expired permissions.
- Separate low-risk and high-risk operations.
- Use incremental verification when the contract allows.

Never strip out core controls solely to boost benchmark scores. Quantify control overhead, document risk acceptance, and record trade-offs.

## 26. Functional Safety and Critical Workflows

Some DSLs control processes with physical, financial, or critical operational consequences. These cases require hazard analysis and safety requirements.

Examples:
- Equipment control workflows.
- Industrial control systems.
- Financial allocation decisions.
- Healthcare systems.
- Workflows processing irreplaceable data.

Controls may include:
- Explicit state machines.
- Invariants and preconditions.
- Range checking.
- Interlocks.
- Approval gates.
- Pre-execution simulation.
- Fail-safe states.
- Independent verification.
- Auditing and tracing.
- Controlled manual overrides.

Do not treat ordinary unit/integration tests as sufficient proof of functional safety in critical systems. Apply domain-appropriate standards, hazard analyses, and expert reviews.

## 27. Testing for Safety Properties

Safety must be verified through testing and analysis:

- Input fuzzing.
- Property-based testing.
- Static analysis.
- Dependency/security scanning.
- Permission tests.
- Sandbox escape tests.
- Resource exhaustion tests.
- Concurrency tests.
- Failure injection.
- Transaction rollback tests.
- Backup/restore drills.
- Migration dry-runs.
- Plugin tampering tests.
- Authorization/tenant isolation tests.

Example safety properties:
- A user cannot read resources belonging to another tenant.
- A rejected command produces no side effects.
- Retrying with the same idempotency key creates no duplicates.
- A failed migration leaves the schema intact rather than half-applied.
- A task cannot write outside the output root.
- An evaluation exceeding its budget terminates with a controlled error.

Tests should run in CI or appropriate security pipelines with clear ownership for investigating failures.

## 28. Safe Rollout and Rollback

High-risk changes should roll out incrementally:
1. Validate and test in staging.
2. Create appropriate backups or snapshots.
3. Run a dry-run/plan.
4. Canary across a small scope.
5. Monitor errors, latency, and side effects.
6. Expand rollout.
7. Verify invariants.
8. Roll back or compensate if issues arise.

Rolling back code does not automatically undo written data. If a new version changed schemas or caused side effects, separate reverse migrations or compensating actions are required.

A safe deployment plan must define:
- Rollback triggers.
- Who is authorized to trigger rollback.
- Which state must be preserved.
- Post-rollback verification steps.
- Handling of in-flight requests.
- Preventing replay of side effects.

## 29. Example: Safety Assessment of a DSL Action

Suppose a DSL allows purging old data:

~~~text
action "purgeArchivedOrders" {
    input olderThan: LocalDate required
    capability database.orders.delete
    requireApproval
    dryRunSupported

    execute {
        delete orders
        where status == ARCHIVED
          and archivedAt < olderThan
    }
}
~~~

A safe design may require:
- Validating the input date and ensuring it complies with retention policies.
- Granting the capability only to authorized roles.
- Having dry-run display the expected affected record count.
- Tying approval to the exact execution plan.
- Executing in a transaction or batched deletes with checkpoints.
- Auditing the actor and affected record count.
- Enforcing timeouts and cancellation.
- Ensuring backup/restore or retention policies exist.
- Disallowing deletion queries that omit the `status` filter.

If the action could delete millions of records, batch sizing and rate limiting are needed. If dry-run and execution use different queries, the preview may misrepresent real impact; both should derive from the same execution plan or snapshot.

## 30. Java Example: Capability Check

A runtime API can check capabilities before invoking an action:

~~~java
record Capability(String name) {}

interface ExecutionContext {
    boolean hasCapability(Capability capability);
    AuditSink audit();
}

void executeDelete(
        ExecutionContext context,
        DeletePlan plan) {

    Capability required =
        new Capability("database.orders.delete");

    if (!context.hasCapability(required)) {
        context.audit().denied(
            "purgeArchivedOrders",
            "MISSING_CAPABILITY"
        );
        throw new SecurityException("Permission denied");
    }

    context.audit().started(
        "purgeArchivedOrders",
        plan.id()
    );

    performDelete(plan);
}
~~~

This example illustrates only one check layer. Production systems must ensure capabilities derive from a verified identity rather than being taken directly from a request body. Authorization may also need to check tenant, resource scope, and an approval token beyond the capability name alone.

## 31. Safety Cases and Evidence

For high-risk systems, build a safety case: a structured argument and supporting evidence demonstrating that the system meets its safety requirements.

A simple structure:
- **Claim:** destructive actions cannot run without authorization and approval.
- **Argument:** every execution passes through a policy enforcement point with no public bypass.
- **Evidence:** authorization tests, architecture reviews, audit records, penetration tests, and deployment controls.

A safety case must state its assumptions and limitations. For example, the claim holds only if plugins cannot execute code outside the sandbox. If that assumption is not enforced, the claim fails.

Never rely on a generic checklist to claim a system is “100% safe”. Safety is always bound to a threat model, environment, and residual risk.

## 32. Safety Design Process for a DSL

You can apply the following steps:

1. **Identify use cases and impacts:** data, assets, users, and consequences.
2. **Map trust boundaries:** users, compiler, plugins, runtime, databases, and external services.
3. **Threat/risk modeling:** abuse cases, failure modes, likelihood, and impact.
4. **Define safety properties:** invariants, permissions, resource budgets, and recovery behavior.
5. **Design language constraints:** type safety, pure/impure separation, and explicit capabilities.
6. **Design runtime enforcement:** sandboxes, quotas, timeouts, and cancellation.
7. **Protect data:** transactions, validation, encryption, auditing, and backups.
8. **Control plugins/dependencies:** provenance, signatures, compatibility, and isolation.
9. **Design failure behavior:** fail-open/closed, retries, compensation, and rollback.
10. **Write safety tests:** authorization, fuzzing, concurrency, failure injection, and resource limits.
11. **Roll out in stages:** staging, dry-run, canary, and monitoring.
12. **Review residual risk:** document remaining limits and sign-off owners.
13. **Monitor operations:** logs, metrics, audits, and incident reviews.
14. **Update as things change:** every new extension, capability, or integration triggers a threat-model review.

## 33. Common Design Mistakes

- Treating safety as nothing more than preventing SQL injection.
- Trusting input simply because it parsed into objects.
- Treating classloader isolation as a security sandbox.
- Granting plugins broad permissions by default.
- Letting DSL code access network/filesystem without capabilities.
- Leaving recursion, regexes, or query costs unbounded.
- Retrying side effects without idempotency.
- Using fail-open for sensitive decisions.
- Returning stack traces or secrets in error responses.
- Validating only at the API layer without database constraints.
- Omitting tenant/resource ownership checks.
- Writing directly to final output paths before generation finishes.
- Allowing shadow evaluations to trigger side effects.
- Rolling back code while ignoring mutated data.
- Generating so many warnings that users ignore critical alerts.
- Lacking backup/restore drills.
- Failing to revisit the threat model when adding plugins or extension points.

## 34. Design Principles

- **Define safety by impact:** know what can break, leak, or change.
- **Distinguish safety and security:** correctness, reliability, and privacy also contribute to safety.
- **Secure by default:** dangerous permissions and capabilities must be opted into intentionally.
- **Least privilege:** each task, plugin, and user receives only required permissions.
- **Validate at trust boundaries:** check shape, types, ranges, ownership, and authorization.
- **Use typed APIs:** avoid concatenating input strings into queries or commands.
- **Separate pure computation from side effects:** simplifies testing, replay, and action control.
- **Bound resources:** timeouts, step budgets, memory, query sizes, and concurrency.
- **Choose isolation by threat model:** in-process, sandbox, or separate processes carry distinct trade-offs.
- **Protect integrity:** transactions, constraints, idempotency, checksums, and backups.
- **Fail-safe by consequence:** choose fail-open or fail-closed deliberately.
- **Never retry blindly:** side effects need idempotency and compensation.
- **Prevent errors from leaking data:** structured codes, redaction, and access control.
- **Design rollback alongside migration:** code rollback does not undo data mutations.
- **Evaluate usability:** safe controls need clear messages and valid workflows.
- **Measure control overhead:** optimize implementations without dropping core guarantees.
- **Verify with evidence:** tests, audits, reviews, and failure drills.
- **Keep the risk model current:** changing plugins, runtimes, or capabilities alters the attack surface.

Safety is a cross-cutting property of a DSL, spanning how the language expresses behavior to how the runtime executes it and how the system is operated. When risks are identified, permissions are bounded, inputs are validated, resources have budgets, side effects use transactions and idempotency, plugins are appropriately isolated, and failures have recovery paths, a system can balance performance, extensibility, and user experience while preserving verifiable safety boundaries.
