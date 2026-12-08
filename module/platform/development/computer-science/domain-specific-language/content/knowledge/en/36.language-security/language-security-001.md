# Threat Model

## 1. What Is a Threat Model?

Threat modeling is a structured process for identifying assets to protect, determining actors who may cause harm, analyzing how a system can be attacked, and selecting risk mitigation measures. In a DSL (Domain-Specific Language) ecosystem, threat modeling helps the development team understand what can happen when untrusted source, plugins, dependencies, queries, workflows, or input data pass through the compiler, workbench, and runtime.

A DSL is rarely just a parser. A DSL system may include:

- Grammar, lexer, parser, and semantic analyzer.
- Compiler, interpreter, virtual machine, and runtime.
- IDE plugin, language server, formatter, and debugger.
- Build tool, code generator, and documentation generator.
- Query engine, workflow engine, and connectors to external services.
- Schema registry, package registry, and dependency manager.
- Artifact repository, CI/CD pipeline, and deployment environment.
- Source files, configuration, secrets, business data, and logs.

Each component has its own assets, trust boundaries, and attack surface. A parser bug can cause a crash or resource exhaustion; a plugin can execute code with the IDE's permissions; a workflow can call the wrong service or repeat side effects; a query can read data outside the user's scope.

A threat model is not a list of proven vulnerabilities, nor does it guarantee an absolutely secure system. It is a way to document assumptions, attack scenarios, impacts, and protection decisions so the team can prioritize security work based on risk.

## 2. Why Does a DSL Need a Threat Model?

A DSL often turns text or configuration into executable behavior. That creates an important boundary: content that looks like data can become commands, queries, workflows, or code running in the system.

For example:

~~~text
workflow refundOrder {
    step loadOrder {
        call orderService.get(orderId)
    }

    step refund {
        call paymentService.refund(orderId)
    }
}
~~~

If a user does not have permission to issue a refund but can edit the workflow and cause the runtime to call `paymentService.refund`, the issue lies in authorization and execution policy, not in syntax.

Threat modeling helps:

1. Identify critical data and behaviors that need protection.
2. Discover trust boundaries between untrusted source and the compiler/runtime.
3. Identify overly broad permissions on plugins, workers, or connectors.
4. Examine injection, deserialization, dependency, and supply-chain risks.
5. Analyze the impact of failures on confidentiality, integrity, and availability.
6. Choose appropriate controls instead of merely adding piecemeal validation.
7. Produce testable security requirements.
8. Support architecture reviews and feature changes.
9. Document residual risks and risk owners.
10. Re-evaluate when the grammar, runtime, API, or deployment model changes.

Threat modeling is most valuable when performed early in design and updated as the architecture evolves, rather than done only once before release.

## 3. Modeling Scope

Before analyzing, determine which systems and flows are in scope.

A scope may include:

| Component | Questions to consider |
|---|---|
| DSL source | Who creates, edits, reviews, and submits source? |
| Parser/compiler | What input is parsed and what are the process permissions? |
| Plugin/workbench | Which files, network calls, or processes is a plugin allowed to access or run? |
| Build pipeline | Which dependencies and scripts are executed? |
| Artifact | Who can create, read, replace, or deploy artifacts? |
| Runtime | What data can the DSL read or what functions can it call? |
| Query engine | Where are data permissions, quotas, and query limits enforced? |
| Workflow engine | How are side effects, retries, events, and credentials managed? |
| External service | What data crosses the connector and which trust boundaries? |
| Operations | Who views logs, changes policies, deploys, and handles incidents? |

The scope should clearly state which parts the development team controls, which parts are operated by the platform or external providers, and which parts are assumed to be trusted.

Do not model a system so broadly that everything becomes an asset and everyone becomes an attacker. Pick a specific use case—such as "a user submits a DSL workflow to run in their tenant"—and then expand gradually across related flows.

## 4. Identifying Assets to Protect

An asset is data, functionality, or a system property that has value and can be affected by a threat.

In a DSL, assets may include:

### 4.1. Data Assets

- Source code and proprietary business rules.
- Schemas, metadata, and data structures.
- Customer data or personal data.
- Secrets, API keys, certificates, and credentials.
- Query results, event histories, and workflow state.
- Build artifacts, packages, and generated code.
- Logs, traces, and audit records.

### 4.2. Execution Assets

- Integrity of the compiler and runtime.
- Permission to invoke functions or connectors.
- Database read/write permissions.
- Ability to start workflows or jobs.
- Correctness of policies and authorization.
- Availability of the editor, build service, and runtime.

### 4.3. Supply-Chain Assets

- Approved compilers, plugins, and dependencies.
- Build scripts and CI credentials.
- Package signing keys.
- Artifact registries.
- Provenance, checksums, and release manifests.

### 4.4. Operational Assets

- Workflow recoverability.
- Integrity/accuracy of the audit trail.
- Worker quotas and capacity.
- Security configurations and policy versions.
- Reproducibility of builds and deployments.

Each asset should have an owner, sensitivity level, integrity/availability requirements, and locations where it is stored or processed. This helps determine the impact if the asset is read, modified, deleted, or disrupted.

## 5. Identifying Actors and Trust Levels

A threat actor is a person or process capable of causing a harmful action, intentionally or unintentionally.

Actors that may be relevant to a DSL include:

- Developers or authors with permission to create DSL.
- End users submitting queries or workflows.
- Internal users with broader permissions than necessary.
- Another tenant attempting to access out-of-scope data.
- External attackers exploiting endpoints or packages.
- Compromised plugins or dependencies.
- Service accounts with leaked credentials.
- Hijacked build workers or runners.
- Operators misconfiguring policies.
- External services returning invalid or malicious data.

Not every actor is malicious. Misconfigurations, compromised dependencies, or anomalous data can also create threat scenarios.

### 5.1. Trust Level

Input sources can be classified as follows:

| Source | Default trust level |
|---|---|
| User-submitted DSL source | Untrusted |
| Query parameters | Untrusted |
| Externally imported files | Untrusted |
| Third-party plugins | Untrusted until verified and sandboxed |
| Pinned and verified dependencies | Conditionally trusted |
| Identity from an authentication provider | Trusted after verification |
| Policies managed by authorized owners | Conditionally trusted and require auditing |
| Database results | Must verify schema and permissions |
| External API responses | Untrusted until validated |
| Verified compiler/runtime artifacts | Trusted based on provenance and release process |

Trust is not an absolute property. Internal source can still contain bugs or unauthorized modifications; a package with a valid checksum can still be malicious if the publishing source is compromised.

## 6. Trust Boundaries

A trust boundary is a boundary where data or authority crosses from one trust domain to another. When crossing a boundary, the system needs to authenticate, validate, restrict, or transform data appropriately.

General example:

~~~mermaid
flowchart LR
    U["User / IDE"] -->|"DSL source"| G["API Gateway"]
    G -->|"authenticated request"| C["Compiler Service"]
    C -->|"validated artifact"| R["Artifact Registry"]
    R -->|"verified package"| W["Workflow Runtime"]
    W -->|"authorized call"| S["External Services"]
    W --> D["Database"]
~~~

Important boundaries:

- User workstation to API gateway.
- Editor/plugin to language server.
- Source file to parser/compiler.
- Build worker to package registry.
- Compiler to artifact repository.
- Artifact repository to runtime.
- Runtime to database or external service.
- Tenant boundary in shared infrastructure.
- Admin console to policy store.

### 6.1. Why Boundaries Matter

A system may validate source in the editor, yet a user can still send a request directly to the compiler API. If the compiler service trusts that all source has already been checked by the editor, this boundary can be bypassed.

Every critical control must be enforced at an authoritative point. Client validation improves user experience; server-side validation and authorization protect the system.

### 6.2. Data Flow Across Boundaries

For each flow, record:

- What data passes through?
- Who produces the data?
- Can the data be modified in transit?
- Are authentication and encryption used?
- What does the receiver validate?
- Is the data stored after receipt?
- Are contents or secrets logged?

## 7. Attack Surface of the DSL Ecosystem

The attack surface is the set of points where an actor can submit input, invoke functionality, or influence the system.

### 7.1. Parser and Compiler

- Oversized source files or deeply nested structures.
- Tokens or literals causing pathological parser behavior.
- Integer overflow in source ranges or constant evaluation.
- Parser recovery distorting structure.
- Compiler plugins or macros executing untrusted code.
- Import paths accessing files outside the workspace.

### 7.2. IDE and Language Server

- Plugins with permission to read the workspace or clipboard.
- Language server processing malicious files.
- Completion or hover exposing sensitive metadata.
- File watchers monitoring out-of-scope paths.
- Debug adapters opening ports or spawning processes.

### 7.3. Build and Package

- Dependency confusion or typosquatting.
- Package content tampering.
- Build scripts executing arbitrary commands.
- Credentials leaked in logs.
- Artifacts replaced after build.
- CI runners reusing unsafe state.

### 7.4. Runtime and Workflow

- DSL calling disallowed functions.
- Expressions causing CPU/memory exhaustion.
- Workflows producing unauthorized side effects.
- Retries causing duplicate transactions.
- Deserialization of untrusted data.
- Forged or replayed events.

### 7.5. Query Engine and Data Connectors

- SQL/command injection.
- Accessing fields or rows outside authorized permissions.
- Tenant isolation bypassed in joins/subqueries/caches.
- Expensive queries causing denial of service.
- Connectors using overly broad credentials.
- External responses containing malformed data.

### 7.6. API and Operations

- Missing authentication or authorization.
- Admin endpoints exposed externally.
- Policy updates not audited.
- Logs containing tokens or personal data.
- Backups and artifact storage with overly broad access permissions.

## 8. STRIDE

STRIDE is a method for classifying threats into six categories. It is useful for reviewing each component and data flow.

| Category | Meaning | Example in a DSL |
|---|---|---|
| Spoofing | Impersonating an identity | A workflow spoofs a service identity or tenant |
| Tampering | Unauthorized modification | Replacing a DSL artifact after signing |
| Repudiation | Denying an action | No audit trail identifying who ran a rule |
| Information Disclosure | Exposing information | A query reads sensitive fields or logs leak tokens |
| Denial of Service | Denying service availability | A parser or query causes CPU exhaustion |
| Elevation of Privilege | Gaining higher privileges | A plugin or DSL calls an admin function |

STRIDE is not a complete guarantee checklist. It is a way to prompt questions for each boundary and component.

### 8.1. Spoofing

An attacker impersonates a user, service, package publisher, or workflow event.

Controls may include:

- Authentication via an identity provider.
- Tokens with explicit audience, expiry, and scope.
- Mutual TLS for service-to-service communication where appropriate.
- Artifact signature verification.
- Never trusting client-asserted principals or tenants.
- Correlation IDs and event signatures for sensitive messages.

### 8.2. Tampering

An attacker modifies source, policies, dependencies, artifacts, or workflow data.

Controls:

- Version control and reviews.
- Artifact checksums and signatures.
- Immutable registries or retention policies.
- Integrity checks for lockfiles and manifests.
- Authorization for policy updates.
- Auditing changes and source provenance.

### 8.3. Repudiation

A user or service denies performing an action.

Controls:

- Audit logs containing principal and request ID.
- Timestamps from a trusted time source.
- Recording policy version and artifact digest.
- Protecting logs from unauthorized modification or deletion.
- Correlating traces and event histories.

### 8.4. Information Disclosure

Data or metadata is read by an unauthorized party.

Controls:

- Least privilege.
- Row/column-level security.
- Tenant isolation.
- Secret manager.
- Encryption in transit and at rest.
- Masking and data minimization.
- Controlling completion, hover, and diagnostics.

### 8.5. Denial of Service

An attacker exhausts CPU, memory, threads, connections, queues, or storage.

Controls:

- Input size and nesting limits.
- Parser/regex complexity limits.
- Query timeouts and cost budgets.
- Worker concurrency limits.
- Rate limiting and queue quotas.
- Cancellation and backpressure.
- Circuit breakers and bulkheads.

### 8.6. Elevation of Privilege

A low-privilege principal gains higher privileges through plugins, functions, workflows, policies, or connectors.

Controls:

- Server/runtime authorization.
- Capability allowlists.
- Sandboxing and process isolation.
- Never running DSL with admin privileges by default.
- Enforcing permissions across subqueries and workflows.
- Separating policy management permissions from execution permissions.

## 9. Threat Scenarios and Attack Paths

A threat scenario concretely describes how an actor can exploit a weakness to affect an asset.

A scenario should record:

- Actor.
- Target asset.
- Entry point.
- Preconditions.
- Attack steps.
- Trust boundaries crossed.
- Impact.
- Existing controls.
- Additional mitigations.
- Verification method.

Example:

~~~text
Scenario: Cross-tenant data access

Actor:
  authenticated user from tenant A

Entry point:
  query API

Attack path:
  1. Submit query against Orders.
  2. Add a predicate selecting tenant B.
  3. Exploit missing server-side tenant filter.
  4. Read records belonging to tenant B.

Impact:
  confidentiality breach across tenants

Mitigation:
  inject tenant policy from authenticated context;
  enforce row-level security at the data source;
  test joins, views, cache and exports.
~~~

### 9.1. Attack Tree

An attack tree breaks down an attack goal into ways to achieve it:

~~~mermaid
flowchart TD
    A["Read another tenant's data"] --> B["Spoof tenant context"]
    A --> C["Bypass row policy"]
    A --> D["Retrieve results from wrong-scope cache"]
    B --> E["Trust client-supplied tenant ID"]
    C --> F["Policy not applied in subquery"]
    D --> G["Cache key missing tenant/policy version"]
~~~

Attack trees help the team find multiple attack paths for the same goal rather than fixing only the first weakness discovered.

## 10. Risk Assessment

Not every threat has the same priority. Risk assessment estimates likelihood and impact to choose remediation order.

A simple model:

~~~text
risk = likelihood × impact
~~~

Each factor can be scored from 1 to 5:

| Score | Likelihood | Impact |
|---|---|---|
| 1 | Rare, requires difficult conditions | Minor impact, easy to recover |
| 2 | Unlikely | Limited impact |
| 3 | Possible | Significant impact |
| 4 | Likely under realistic conditions | Major impact or many users affected |
| 5 | Very easy to exploit or already observed | Severe, widespread impact |

For example, a risk score of `4 × 5 = 20` can be prioritized higher than `1 × 2 = 2`. This is only a prioritization tool; the team must document assumptions and not treat the numbers as exact measurements.

### 10.1. Evaluation Factors

- Ease of exploitation.
- Initial privileges required.
- Complexity of the attack path.
- Number of tenants or users affected.
- Data sensitivity.
- Ability to modify or delete data.
- Time to detect.
- Recoverability.
- Legal or operational risk.

### 10.2. Residual Risk

After applying controls, risk may still remain. Residual risk must be documented along with acceptance rationale, owner, monitoring measures, and review date.

Never mark a threat as "resolved" solely because a control exists on paper. Verify whether the control is implemented, enabled in production environments, and tested.

## 11. STRIDE by DSL Component

STRIDE can be applied layer by layer:

| Component | Notable threats |
|---|---|
| Parser/compiler | DoS, tampering, path traversal, parser confusion |
| Plugin/workbench | Extension spoofing, privilege escalation, data disclosure |
| Build pipeline | Dependency tampering, credential theft, malicious build script |
| Artifact registry | Package replacement, unauthorized download, repudiation |
| Runtime | Arbitrary code execution, privilege escalation, resource exhaustion |
| Query engine | Injection, data disclosure, tenant bypass, expensive queries |
| Workflow engine | Forged events, duplicate side effects, unauthorized actions |
| Admin/policy service | Unauthorized policy change, audit tampering |
| Observability | Secret leakage, log tampering, excessive data retention |

A threat can appear across multiple layers. For example, spoofing can occur at the API gateway, message broker, or connector; you must identify where identity is established and where it is verified.

## 12. Protecting the Parser and Compiler

The parser receives input that may be controlled by users. Even if the parser does not execute source, input-handling bugs can still cause crashes, hangs, or malformed ASTs.

Threats:

- Extremely large files or extremely long tokens.
- Deeply nested expressions causing stack overflow.
- Regexes with catastrophic backtracking.
- Integer literals or constant expressions causing overflow.
- Unicode normalization creating lookalike names.
- Parser recovery losing syntactic boundaries.
- Import paths reading files outside the workspace.
- Macros or compile-time functions executing code.

Controls:

1. Limit file size, token length, and nesting depth.
2. Use parsers with well-understood complexity.
3. Avoid unbounded regex backtracking.
4. Check for overflows and allocation sizes.
5. Normalize and handle Unicode identifiers according to policy.
6. Keep parser error recovery safe.
7. Restrict import roots and verify canonical paths.
8. Run compile-time plugins in a sandbox if they can execute code.
9. Enforce timeouts and cancellation for parse/compile requests.
10. Fuzz the parser and serializer with malformed and abnormal inputs.

### 12.1. Path Traversal via Import

A DSL might allow:

~~~text
import "./shared/types.dsl";
~~~

If the import path is concatenated directly with the workspace root without checking the canonical path, an attacker could try paths such as `../../secrets/config`. The engine must resolve symlinks, normalize the path, and verify that the final file resides within an allowlisted root.

### 12.2. Compile-Time Execution

Macros or annotation processors can run during build time. If they have access to CI files, network, and environment variables, a malicious dependency could steal credentials.

Compile-time capabilities should be separated, run in a sandbox, and granted only necessary permissions. Builds from untrusted pull requests should not receive release secrets.

## 13. Protecting the Interpreter and Runtime

The runtime executes logic from the DSL, so permissions and resources must be explicitly controlled.

Threat scenarios:

- DSL calling disallowed functions.
- Expressions looping infinitely or recursing deeply.
- Large object graphs exhausting memory.
- Reflection or dynamic loading accessing internal classes.
- File/network access escaping the sandbox.
- Deserialization triggering dangerous gadgets or objects.
- Error messages leaking paths, secrets, or internal state.

Controls:

- Capability-based function registry.
- Operator and built-in allowlist.
- Execution timeout and cancellation.
- CPU, memory, and recursion limits.
- Collection, string, and object size limits.
- Disabling reflection/dynamic loading when unnecessary.
- Schema validation before deserialization.
- Never deserializing native object graphs from untrusted sources without safe mechanisms.
- Masking sensitive information in errors and logs.

### 13.1. Sandbox

A sandbox can restrict:

- Filesystem access.
- Network access.
- Process creation.
- Environment variables.
- Runtime reflection.
- Memory and CPU.
- Function and connector capabilities.

The sandbox must be enforced externally; do not rely solely on a promise in the DSL source that the program will not access resources.

### 13.2. Defense in Depth

If the runtime allowlists a function, the target service still needs authorization. If the sandbox restricts network access, network policy should also restrict egress. Multiple control layers reduce impact when one layer is misconfigured.

## 14. Protecting Query DSLs and Data

A query DSL can translate expressions into queries against databases, search engines, or services.

Threats:

- Injection caused by string concatenation.
- Reading rows or fields outside authorized permissions.
- Bypassing tenant isolation.
- Overly large query scans.
- Joins or recursion causing resource exhaustion.
- Side channels via count, sort, or aggregation.
- Caches returning another principal's data.
- Schema discovery exposing metadata.

Controls:

1. Parameter binding instead of string concatenation.
2. Authorization on source, action, and field.
3. Row-level and column-level policies.
4. Tenant context derived from the identity provider.
5. Query cost budgets, timeouts, and result limits.
6. Cache keys including security scope and policy version.
7. Restricting functions and backend capabilities.
8. Auditing sensitive queries.
9. Controlling exports and result sharing.
10. Testing joins, subqueries, views, and aggregates.

Do not rely on client-supplied filters for data isolation. Policies must be enforced on the server or a trusted backend.

## 15. Protecting Workflow DSLs and Side Effects

A workflow DSL can call APIs, create transactions, send messages, or mutate external state.

Threats:

- Workflows spoofing events or correlation IDs.
- Callers invoking unauthorized activities.
- Retries creating duplicate side effects.
- Replayed events triggering actions again.
- Secrets written into workflow state or logs.
- Workflows modified after approval.
- Timeout/cancellation mistaken for rollback.
- Workers picking up another tenant's tasks.

Controls:

- Authentication for events and service calls.
- Per-activity/capability authorization.
- Idempotency keys for side effects.
- Event schema validation and signatures where needed.
- Versioning and integrity verification of workflow artifacts.
- Propagating tenant context end-to-end.
- Secret references instead of secret literals.
- Auditing state transitions and activity executions.
- Explicit deadlines, retry budgets, and compensation.
- Partitioned worker queues or tenant verification.

Workflow definitions should be treated as executable policy. Permission to modify and deploy workflows can directly affect money, data, or operational processes, so reviews and release controls are required.

## 16. Protecting Plugins, Extensions, and Language Servers

Plugins may run inside the IDE or workbench process with broad access permissions. Language servers may read source, workspace files, schemas, and metadata.

Threats:

- Malicious plugins reading files or credentials.
- Extensions automatically downloading unverified executables.
- Language servers watching paths outside the workspace.
- Completion/hover exposing private symbols or schemas.
- Debug adapters opening unprotected ports.
- Plugins using compromised dependencies.
- Protocol messages triggering parser bugs or resource exhaustion.

Controls:

- Install extensions only from approved sources.
- Verify publisher, signature, and version.
- Declare plugin permissions and limit capabilities.
- Isolate processes when needed.
- Restrict file watchers and workspace roots.
- Authenticate debug endpoints.
- Do not send secrets to the language server unnecessarily.
- Check metadata permissions before completion.
- Lock dependencies and control update channels.

Plugins should be treated as executable code in the developer environment, not merely UI decoration.

## 17. Protecting the Build Pipeline and Supply Chain

Build pipelines typically have access to source, package registries, signing keys, and deployment credentials. A compromised dependency or build script can affect an entire release.

Threats:

- Dependency confusion or typosquatting.
- Package content tampering.
- Build plugins executing malicious commands.
- CI secrets read from logs or environment.
- Artifacts replaced after build.
- Cache poisoning.
- Untrusted pull requests running on runners with secrets.
- Signing key compromise.

Controls:

1. Pin versions and checksums.
2. Use trusted registries and explicit namespaces.
3. Verify signatures/provenance where available.
4. Separate runners for untrusted pull requests.
5. Never provide release secrets to unapproved builds.
6. Restrict build process permissions and network access.
7. Protect signing keys with a secret manager or signing service.
8. Generate SBOMs and provenance.
9. Use an artifact registry with access controls.
10. Verify cache keys and output integrity.

## 18. Protecting Serialization and Artifact Formats

A DSL may serialize ASTs, IR, workflow state, or compiled bundles for storage and exchange.

Threats:

- Oversized inputs causing memory exhaustion.
- Length fields or nesting depth causing abnormal allocations.
- Schema confusion or type confusion.
- Native deserialization triggering dangerous constructors or gadgets.
- Artifacts tampered with to alter code or policies.
- Version downgrades or replay of old artifacts.

Controls:

- Use formats with schemas and actively maintained parsers.
- Limit size, depth, and element counts.
- Validate version, types, and invariants.
- Avoid native object deserialization from untrusted sources.
- Sign or hash artifacts according to the trust model.
- Verify signature and version before loading.
- Do not trust metadata solely because it is inside an artifact.
- Separate data serialization from executable artifacts whenever possible.

## 19. Protecting Secrets and Credentials

A DSL may require credentials to call databases or services. Secrets should not be written directly in source:

~~~text
connector payment {
    endpoint: "https://payments.example"
    credential: secretRef("payment-api-key")
}
~~~

The runtime retrieves the secret from a secret manager based on the workload's identity. Source holds only the reference and contains no secret value.

Principles:

- Least privilege for credentials.
- Secret rotation and expiry.
- Never print secrets in errors or debug output.
- Do not serialize secrets into workflow history unnecessarily.
- Mask parameters in tracing.
- Separate secrets by environment and tenant.
- Restrict who can read secret references or change bindings.
- Do not pass credentials via command lines where they can be exposed in process lists.

## 20. Logging, Tracing, and Auditing

Observability can become a data leakage surface. DSL source, query parameters, workflow payloads, and stack traces may contain sensitive information.

Logs should prioritize:

- Request ID and correlation ID.
- Verified principal or service identity.
- Artifact/workflow version.
- Policy decision.
- Error code and source location.
- Duration and resource usage.
- Dependency identity.

Avoid logging:

- Tokens, passwords, and API keys.
- Sensitive full query results.
- Unnecessary personal data.
- Secrets in environment variables.
- Full payloads when only a hash or metadata is needed.

Audit logs require dedicated retention and access policies. Someone authorized to read business data is not necessarily authorized to modify audit records.

## 21. Security Requirements and Control Mapping

After identifying threats, translate them into implementable and testable requirements.

| Threat | Protection requirement | Verification method |
|---|---|---|
| Tenant spoofing | Tenant derived from authenticated context | Attempt to modify tenant in a query |
| Query injection | Parameter binding | Fuzz parameters with special syntax |
| Parser DoS | Input/depth/time limits | Stress and fuzz testing |
| Plugin privilege escalation | Capability allowlist/sandbox | Verify process and filesystem permissions |
| Artifact tampering | Signature/digest verification | Modify artifact and confirm rejection |
| Secret disclosure | Secret manager and log masking | Scan logs/output with a test secret |
| Workflow replay | Idempotency and event validation | Send duplicate events |
| Dependency compromise | Lockfile/checksum/provenance | Alter package content and confirm failure |

Each requirement should have:

- A unique ID.
- Related threat or risk.
- Owner.
- Applicable component.
- Implementation status.
- Verification test or evidence.
- Residual risk.

## 22. Secure-by-Design and Defense in Depth

Threat modeling should drive architectural decisions, not merely produce a list of risks.

Design principles:

### 22.1. Least Privilege

Each process, plugin, worker, and service has only the permissions it needs. The compiler does not need production database credentials; the formatter does not need network access; a query worker does not need permission to edit policies.

### 22.2. Secure Defaults

Without an explicit policy or capability, default behavior should deny sensitive operations. Secure configuration should be the default rather than requiring users to remember to enable each control.

### 22.3. Validate at Trust Boundaries

Validate input at the server and data source, not only in the editor. Validate schema, size, type, encoding, identity, and authorization.

### 22.4. Fail Safely

If the authorization service, signature verification, or policy store is unavailable, define clear fallback behavior. Never automatically grant permissions just because a security component fails.

### 22.5. Minimize Attack Surface

Do not export unnecessary functions, endpoints, plugin APIs, or built-ins. Disable dynamic loading and network capabilities if the use case does not require them.

### 22.6. Defense in Depth

Combine controls at the gateway, compiler, runtime, database, operating system, and deployment layers. No single layer should be assumed sufficient.

## 23. Fuzzing and Security Testing

A threat model should be turned into repeatable tests.

### 23.1. Parser Fuzzing

Generate random or mutated inputs from valid DSLs to find crashes, hangs, stack overflows, assertion failures, and parser state corruption.

### 23.2. Property-Based Testing

Verify properties such as:

- Parse/format/parse preserves semantics.
- Serializer round-trip does not lose valid data.
- Input limits are always respected.
- Policy filters cannot be bypassed via rewrites.
- Query plans after optimization preserve contract results.

### 23.3. Authorization Negative Tests

Create principals lacking permissions and verify every access path is denied: direct source, joins, subqueries, views, exports, caches, and background tasks.

### 23.4. Sandbox Escape Tests

Attempt to access files outside the workspace, open network connections, spawn processes, or read environment variables outside the allowlist.

### 23.5. Supply-Chain Tests

Verify package signatures, checksums, provenance, and lockfiles. Test packages with incorrect digests or disallowed sources.

### 23.6. Abuse/Load Tests

Test large files, expensive queries, recursion, high concurrency, message floods, and retry storms. Verify timeouts, quotas, and cancellation work.

Tests should run in an isolated environment using synthetic data. Do not run destructive fuzzing or load tests against production.

## 24. Threat Modeling Process

A practical process may consist of:

1. **Select use case and scope.** Identify the specific DSL flow to analyze.
2. **Draw architecture and data flows.** Document processes, storage, external services, and trust boundaries.
3. **List assets.** Classify data, capabilities, credentials, and security requirements.
4. **Identify actors.** Include users, services, dependencies, and operational errors.
5. **Find entry points.** APIs, file imports, plugins, packages, events, queries, and admin endpoints.
6. **Apply STRIDE.** Review each component and flow.
7. **Write threat scenarios.** Describe specific attack paths and impacts.
8. **Estimate risk.** Assess likelihood, impact, and assumptions.
9. **Select mitigations.** Map controls to threats and enforcement points.
10. **Create security requirements.** Define owners and test evidence.
11. **Document residual risk.** State unhandled portions and acceptance rationale.
12. **Update the model.** Review when architecture, dependencies, or use cases change.

### 24.1. Participants

Threat modeling is typically effective with:

- An architect or someone who understands the architecture.
- Compiler/runtime developers.
- Data/security owners.
- DevOps or platform engineers.
- Product/domain owners.
- Workflow or query operators.

Not every role needs to attend every session. Sufficient understanding of data flows, permissions, and business behavior within the reviewed scope is required.

### 24.2. Output Artifacts

A threat model may store:

- Architecture/data-flow diagrams.
- Asset inventory.
- Actors and trust assumptions.
- Threat register.
- Risk rankings.
- Mitigation/control mappings.
- Security requirements.
- Test evidence.
- Residual risks and owners.

## 25. Example Threat Register

A simple threat register table:

| ID | Threat scenario | Impact | Mitigation | Verification |
|---|---|---|---|---|
| T-01 | Query accesses another tenant | Data disclosure | Server-side tenant policy | Cross-tenant test |
| T-02 | Parser input causes hang | Availability | Size/depth/time limits | Fuzz and stress test |
| T-03 | Plugin reads local secrets | Credential theft | Process isolation, least privilege | Sandbox test |
| T-04 | Artifact modified after build | Integrity compromise | Signature and digest | Tampered artifact test |
| T-05 | Workflow retry charges twice | Financial impact | Idempotency key | Duplicate request test |
| T-06 | Malicious dependency enters CI | Supply-chain compromise | Lockfile, provenance, isolated runner | Dependency verification |

Risk score and status can be added according to organizational processes. Do not use this table as a substitute for attack path descriptions; each critical threat needs details on preconditions and trust boundaries.

## 26. End-to-End Example: Threat Model for a Workflow DSL

Suppose an application allows customers to create order-processing workflows. A workflow is submitted via API, compiled into a bundle, stored in a registry, and run on workers. Workers can call the inventory service and payment service.

### 26.1. Data Flow

~~~mermaid
flowchart LR
    A["Tenant user"] --> B["Workflow API"]
    B --> C["Compiler service"]
    C --> D["Artifact registry"]
    D --> E["Workflow worker"]
    E --> F["Inventory service"]
    E --> G["Payment service"]
    E --> H["Order database"]
    I["Identity and policy service"] --> B
    I --> E
~~~

Trust boundaries lie between the tenant user and API, compiler and registry, registry and worker, worker and each service, and data boundaries between tenants.

### 26.2. Assets

- Workflow source and artifacts.
- Tenant order data.
- Payment credentials.
- Inventory state.
- Workflow execution history.
- Policies and service identities.

### 26.3. Threat Scenarios

**T-01: Tenant modifies workflow to invoke unauthorized payment actions.**

An attacker adds a refund or charge activity to the source. If the compiler only checks syntax and the runtime allows every function, the workflow can perform unauthorized financial operations.

Mitigation: function registry, capability policy, per-tenant authorization, and approvals for workflows with side effects.

**T-02: Workflow artifact modified after review.**

An attacker replaces the bundle in the registry before the worker loads it.

Mitigation: artifact digest, signature, immutable versions, and worker verification before loading.

**T-03: Duplicate event causes double charge.**

A message is replayed after a timeout and the workflow executes the payment activity again.

Mitigation: event authentication, idempotency keys, deduplication, and auditing state transitions.

**T-04: Worker uses overly broad credentials.**

A workflow in tenant A exploits worker credentials to read tenant B's data.

Mitigation: short-lived credentials, tenant-scoped capabilities, row-level policies, and network isolation.

**T-05: Workflow exhausts workers.**

A workflow creates an unbounded loop or concurrent tasks.

Mitigation: execution budgets, concurrency limits, timeouts, cancellation, and per-tenant quotas.

### 26.4. Security Requirements

- Every workflow is compiled and authorized before deployment.
- Workers only load artifacts with valid digests/signatures.
- Every activity with side effects requires a capability.
- Tenant context is derived from verified identity.
- Payment operations carry an idempotency key.
- Workflows have timeouts and resource budgets.
- Audit logs record actor, artifact version, activity, and policy decision.

### 26.5. Verification

- Attempt to submit a workflow calling an activity outside the allowlist.
- Attempt to modify an artifact after signing.
- Send duplicate payment events.
- Attempt to access another tenant's orders.
- Run an infinite-loop workflow and measure resource limits.
- Inspect audit records and secret masking.

This example shows how threat modeling connects architecture, business behavior, permissions, and testing. A mitigation must be tied to a concrete enforcement point, not just exist in documentation.

## 27. Maintaining the Threat Model Across the Lifecycle

A threat model becomes stale if the system changes without updating the model.

Review it when:

- Adding syntax or features that can execute code.
- Adding connectors, plugins, or dependencies.
- Changing authentication or authorization.
- Changing how artifacts or workflow state are stored.
- Expanding multi-tenancy.
- Adding backends or external services.
- Changing deployment architecture.
- Experiencing a new incident or vulnerability.
- Changing data classification or compliance requirements.

Threat model reviews can be attached to architecture reviews, security reviews, or pull requests that alter trust boundaries. You do not need to rewrite the entire model for every minor change; update the affected sections and document the rationale.

## 28. Common Threat Modeling Mistakes

### Listing Only Technical Vulnerabilities

Teams focus on parser bugs while ignoring workflow permissions, tenant isolation, and the supply chain. Start from assets, actors, data flows, and trust boundaries to cover the whole system.

### Failing to Define Scope

Discussions become too broad and yield no actionable decisions. Choose clear use cases and boundaries.

### Trusting All Internal Components

Internal plugins, build workers, or service accounts can still be compromised. Base trust on controls and evidence.

### Protecting Only on the Client

Editor validation can be bypassed by calling APIs directly. Enforce controls on the server and at data sources.

### Relying on a Single Layer of Protection

A filter or sandbox can be misconfigured. Use defense in depth proportional to risk.

### Not Linking Threats to Tests

Mitigations exist on paper without verification. Every critical requirement needs tests or operational evidence.

### Scoring Risk Without Assumptions

Likelihood/impact numbers cannot be justified without context. Document conditions, data, and the owner of the assessment.

### Not Recording Residual Risk

Unhandled threats disappear from visibility. Record the owner, acceptance rationale, and review schedule.

### Not Updating After Architectural Changes

New trust boundaries and attack surfaces go unanalyzed. Embed threat modeling into the development lifecycle.

## 29. Workshop Question Checklist

The following questions help the team start analyzing a DSL component:

**Assets**

- Which source files, artifacts, data, and credentials are valuable?
- Which assets require confidentiality, integrity, or availability?
- Who owns and classifies the assets?

**Actors**

- Who can submit source, queries, events, or packages?
- Are there service accounts or plugins running on behalf of users?
- Which dependencies and external services could be compromised?

**Trust Boundaries**

- Which processes or networks does data cross?
- Where is identity created and verified?
- Are there flows that trust client data without re-validation?

**Threats**

- Can identity or events be spoofed?
- Can source, policies, or artifacts be tampered with?
- Can out-of-scope data be read?
- Can resources be exhausted?
- Can higher-privilege functions be invoked?
- Can actions be repudiated due to missing audits?

**Controls**

- Where do validation and authorization live?
- Are least privilege and sandboxing in place?
- Are timeouts, quotas, and cancellation enforced?
- Are integrity verification and provenance implemented?
- Are safe logging and auditing configured?

**Verification**

- Which critical threats have tests?
- Are there negative and abuse-case tests?
- What residual risks are accepted and by whom?

## 30. Conclusion

Threat modeling helps a DSL development team understand assets to protect, actors who can cause harm, trust boundaries, and attack paths across the entire lifecycle—from editor, compiler, and build pipeline to runtime, query engine, and workflow service. STRIDE provides a way to categorize threats; attack scenarios and risk assessment help determine impact and priority; security requirements along with test evidence turn analysis into concrete action.

An effective threat model does not focus only on the parser or source code. It must examine identity, plugins, dependencies, artifacts, secrets, data access, side effects, resource exhaustion, auditing, and deployment. Measures such as least privilege, server-side authorization, sandboxing, input limits, parameter binding, artifact verification, idempotency, and observability should be anchored to the appropriate trust boundaries.

Threat modeling is a continuous activity. As a DSL adds new syntax, connectors, plugins, backends, or deployment models, its attack surface and trust assumptions change as well. Maintaining the model alongside security requirements, owners, and tests helps the system evolve under control and reduces risks before they become incidents.
