# Untrusted Input

In Domain-Specific Language (DSL) security, **untrusted input** is any data entering the parser, compiler, interpreter, build tool, or runtime that the system cannot implicitly assume to be safe. Data sources can include user-written DSL files, remotely loaded configurations, expressions in forms, API parameters, templates, plugins, package metadata, auto-generated data, or content forwarded from another system.

A DSL file that appears to contain only data declarations can still cause the parser to consume excessive memory, construct paths that write files outside the workspace, trigger unintended expressions, or cause the runtime to access unauthorized resources. Therefore, DSL security is not just syntax checking. The system must define trust boundaries, validate data in context, limit resources, control permissions, and ensure every processing step has safe semantics.

For example, a deployment DSL might accept an artifact name, output path, and configuration parameters from a user:

~~~text
deployment order_service {
    artifact = "order-api"
    output = "build/releases/order-api"
    replicas = 3
}
~~~

These fields must be checked against types and policies. The artifact name must belong to a valid namespace; the output path must reside within an allowed directory; replicas must fall within operational limits. If the DSL allows invoking commands or plugins, those permissions must be controlled separately. A syntactically valid string is not necessarily safe for use in a filesystem, shell, database, or deployment API.

## 1. What Is Untrusted Input?

An input is considered untrusted when its origin, integrity, or control cannot be relied upon without validation. It does not have to come from an attacker; data provided by legitimate users can also accidentally contain invalid, oversized, or contextually inappropriate values.

### 1.1. User-Entered Data

Module names, conditional expressions, configuration values, build parameters, and template contents entered by users must all be validated. Users can make mistakes, use a different syntax version, or intentionally provide malicious data.

### 1.2. Uploaded or Externally Imported Files

DSL files, archives, schemas, models, or project templates may contain unsafe paths, references, and metadata. Having the right file extension or parsing successfully does not prove the content is trustworthy.

### 1.3. Data from APIs and Integrated Systems

A DSL may receive requests from web services, message brokers, CI pipelines, or administrative tools. Data from an internal service still needs validation because that service could be misconfigured or compromised.

### 1.4. Dependency Metadata

Package information, plugin manifests, version descriptors, and artifact metadata may come from registries. The resolver must verify source, structure, and integrity rather than trusting all downloaded metadata.

### 1.5. Generated Input

Data produced by another generator can still be malformed or contain dangerous values. The fact that a component in the same toolchain generated the data does not eliminate the need for validation at the receiving boundary.

### 1.6. Partially Validated Data

A value verified to be an integer may still be invalid when used as a worker count, memory size, or network port. Validation is always tied to the intended use and the policy of the field.

## 2. Threat Model and Trust Boundaries

Before designing safeguards, identify the assets to protect, data sources, sender capabilities, and potential impacts.

### 2.1. Assets to Protect

In a DSL toolchain, assets may include:

- Source code, projects, and artifacts.
- Files on the filesystem and data in the workspace.
- Secrets, tokens, certificates, and credentials.
- Dependency registries and build caches.
- Machines running compilers, interpreters, or build workers.
- Cloud infrastructure, clusters, and production services.
- Integrity of build and deployment outputs.
- User data and operational information.

### 2.2. Trust Boundaries

A trust boundary is where data moves from one trust domain to another. For example: a browser sends DSL to an API; the API passes the file to a compiler worker; the compiler worker produces an artifact; the deployment service uses the artifact to modify infrastructure.

~~~mermaid
flowchart LR
    A[User or external system] -->|Untrusted DSL and parameters| B[API boundary]
    B --> C[Parser and validator]
    C --> D[Restricted execution environment]
    D --> E[Artifact store]
    E --> F[Deployment controller]
    F --> G[Target infrastructure]
~~~

Each boundary must define what data is allowed through, what identity is authenticated, and what permissions are granted.

### 2.3. Attacker Capabilities

The threat model must specify to what extent a sender can upload files, select templates, declare expressions, add dependencies, invoke plugins, control paths, or request resources. Do not assume senders will only use the interface as intended.

### 2.4. Threat Scenarios

Scenarios to consider:

- A DSL file containing deeply nested structures overflows the parser stack.
- An expression with loops or expensive computations exhausts CPU.
- An output path escapes the workspace and overwrites another file.
- A template injects content into a shell command without proper escaping.
- An untrusted plugin reads secrets from the environment.
- Dependency metadata points to a spoofed artifact.
- An error message accidentally logs credential contents.

### 2.5. Data-Flow Threat Modeling

Mapping data flows from source to sink helps locate where checks are needed. A sink is an operation that can produce an effect, such as writing a file, executing a command, opening a connection, downloading a package, querying a database, or deploying a resource.

### 2.6. Defense in Depth

Do not rely on a single check. The parser, semantic validator, permission checker, sandbox, runtime guards, and audit logs must complement one another. If one layer is bypassed or has a bug, other layers still limit the impact.

## 3. Principles of Safe Data Handling

A secure DSL should apply consistent principles throughout the data lifecycle.

### 3.1. Untrusted by Default

Only elevate trust once data has passed verification and its source is established. Do not treat syntactically valid content as safe to execute.

### 3.2. Context-Aware Validation

A string may be valid as a display label but invalid as a filename, SQL identifier, or command argument. Use dedicated validators for each context.

### 3.3. Allowlists Over Denylists

Prefer defining allowed sets of values, types, lengths, and structures. Blocking a few dangerous strings with a denylist often misses encoded variants or new syntax.

### 3.4. Least Privilege

The parser does not need file write permissions; the validator does not need cloud access; a build task only needs to read source and write declared outputs. Each component receives only minimal permissions.

### 3.5. Fail Closed

When it cannot be determined whether data is safe, reject operations with side effects. Never turn validation failures into broad access permissions or dangerous default configurations.

### 3.6. Explicit Semantics

Explicitly define how null, escaping, coercion, paths, encoding, timeouts, and errors are handled. Implicit behavior increases the chance that different layers interpret the same data differently.

### 3.7. Revalidate at Critical Boundaries

An object may be constructed from validated data, but if it is transformed or passes through an untrusted plugin, it must be revalidated before performing side effects.

### 3.8. Do Not Substitute Validation for Authorization

A valid resource name does not mean the sender is authorized to modify that resource. Validation checks data shape and domain; authorization checks identity and permissions.

## 4. Input Ingestion Layers in a DSL

Input may pass through multiple layers before becoming an action.

### 4.1. Transport Layer

The API or CLI receives bytes, files, request bodies, and metadata. This layer must enforce size limits, authenticate identity, check content types, and enforce receive timeouts.

### 4.2. Decoding Layer

Bytes are converted into text or structured data according to an encoding. Reject unsupported encodings, malformed data, and sequences invalid under the declared standard.

### 4.3. Lexical Layer

The lexer recognizes tokens. It must limit token sizes, handle comments/strings/escapes strictly per the grammar, and avoid inconsistent behavior across parsers.

### 4.4. Parsing Layer

The parser constructs an AST from tokens. Enforce limits on depth, node count, structure length, and parse time.

### 4.5. Semantic Layer

The semantic analyzer checks names, types, references, scopes, and domain constraints. A successfully parsed AST may still contain nonexistent references or invalid expressions.

### 4.6. Planning Layer

The build/deploy planner turns the model into a graph and operation plan. Verify dependencies, permissions, resource budgets, and destinations before execution.

### 4.7. Execution Layer

The interpreter, plugin, or task runner performs operations. This is where sandboxing, process isolation, permission checks, and runtime limits are needed.

### 4.8. Output Layer

Artifacts, logs, diagnostics, and reports may be consumed by other systems. Encode appropriately for the output context and avoid leaking sensitive data into outputs.

## 5. Input Size and Resource Limits

Inputs that are small in byte size can still produce resource-intensive structures. Limits must be enforced both before and after parsing.

### 5.1. Request Size

Set byte limits on request bodies and file uploads. Reject oversized payloads before reading them entirely into memory.

### 5.2. File Count

Project archives can contain hundreds of thousands of small files. Limit entry counts, total uncompressed size, and individual file sizes.

### 5.3. Tokens and Strings

Limit the length of identifiers, string literals, comments, and tokens. Huge strings can inflate copying, parsing, and storage costs.

### 5.4. Nesting Depth

Limit nesting depth for objects, arrays, expressions, blocks, and ASTs. Recursive parsers must protect against stack exhaustion.

### 5.5. Node and Edge Counts

A DSL build can construct a very large graph. Limit node counts, edge counts, dependency expansions, and reference counts to avoid memory exhaustion.

### 5.6. Processing Time

Set timeouts for decoding, parsing, validation, dependency resolution, expression evaluation, and plugin execution. Timeouts should propagate end-to-end rather than having each layer set unrelated intervals.

### 5.7. Memory and Concurrency Budgets

Limit memory per job and the number of concurrent jobs. An individually valid request can still exhaust resources when many requests run simultaneously.

### 5.8. Decompression Bombs

An archive may have a small compressed size yet decompress into massive data. Limit total decompressed size and expansion ratio.

### 5.9. Per-Tenant Budgets

In a multi-user service, apply per-tenant quotas so one user cannot exhaust CPU, memory, workers, or storage for other tenants.

## 6. Syntax Checking and Parser Safety

The parser is a critical boundary because it processes externally supplied structured data.

### 6.1. Deterministic Grammar

The grammar needs clear rules for tokens, precedence, associativity, strings, comments, and escapes. Avoid letting the same string be interpreted differently by the parser, formatter, and runtime.

### 6.2. Parsers Must Not Execute Code

Parsing should only turn text into data structures. Never execute functions, load plugins, or write files during parsing.

### 6.3. Avoid Parser Differentials

If the frontend and backend use two different parsers, a file might be deemed safe by the validator yet interpreted differently by the runtime. Share the same grammar/implementation or test for equivalence.

### 6.4. Ambiguous Grammars

Ambiguous grammars can consume excessive resources or yield inconsistent results. Design clear precedence and associativity, favoring parsers with predictable time complexity.

### 6.5. Deep Nesting

Deeply nested input can cause stack overflow. Use depth limits and iterative parsers where appropriate.

### 6.6. Error Recovery

An IDE parser may continue after errors to show multiple diagnostics. However, a recovered AST must not enter the execution path as a valid program without passing full validation.

### 6.7. Source Spans

The AST should preserve source locations so diagnostics point to lines, columns, and error spans. When displaying source snippets, encode appropriately for the output context and limit length.

### 6.8. Unicode

Define encoding, identifier normalization, and handling of invisible characters. Visually similar characters may have different code points, causing confusion in module or policy names.

### 6.9. Parser Differential Tests

Test the same input corpus across the parser, formatter, validator, and runtime to detect differences in interpretation.

## 7. Validation and Type Safety

After parsing, the DSL must validate the structure and meaning of the data.

### 7.1. Schema Validation

Check required fields, unsupported fields, data types, nested structures, and schema versions.

### 7.2. Type Checking

Verify that expressions and values have compatible types. Never implicitly treat a string as a command, path, or code just because a downstream API accepts strings.

### 7.3. Range Validation

Bound replica counts, timeouts, batch sizes, ports, and numeric values according to the business domain.

### 7.4. Enum Validation

Use enums or fixed sets of values for statuses, regions, operations, and modes. Values outside the set must be rejected rather than falling back arbitrarily.

### 7.5. Cross-Field Validation

One field may depend on another. For example, enabling TLS requires a certificate reference; selecting a cloud deployment target requires a valid region; enabling persistence requires storage configuration.

### 7.6. Unknown Fields

A field unrecognized by the schema could be a typo or an attempt to pass a dangerous option. Reject or warn per policy—do not silently ignore it if doing so alters intent.

### 7.7. Versioned Schemas

Attach versions to DSL schemas and define migrations. Never use a new parser to interpret an old file under different semantics without a version boundary.

### 7.8. Validation Results

Validation results should distinguish errors, warnings, and informational messages. Only a valid state should enter an execution path with side effects.

## 8. Injection and the Boundary Between Data and Commands

Injection occurs when input data is interpreted as part of control syntax in a target system.

### 8.1. Command Injection

If a DSL concatenates user strings into shell commands, special characters can alter command structure. Prefer invoking processes with an executable and argument array rather than building a shell string from data.

### 8.2. SQL Injection

If a DSL generates database queries, use parameterized queries and typed query builders. Never concatenate input directly into SQL statements.

### 8.3. Template Injection

Template engines can evaluate expressions or directives. Never render untrusted templates with access to arbitrary objects, filesystems, or functions.

### 8.4. Expression Injection

Never pass user-entered strings to an evaluator as code if the intent is purely data. Use literal nodes or parameter binding.

### 8.5. HTML and JavaScript Output

If a DSL generates web content, encode according to HTML text, attribute, URL, or JavaScript context. A single generic escaping function is not safe for every context.

### 8.6. Log Injection

Strings containing newlines or control characters can forge log lines. Use structured logging, encode control characters, and limit user-supplied fields.

### 8.7. Context-Specific Encoding

Encoding is the final step before passing data to a sink. It does not replace validation and should not be used as an arbitrary character-replacement hack.

## 9. Safety When Evaluating DSL Expressions

Some DSLs allow users to write expressions, predicates, function calls, or scripts. This is a major attack surface if the evaluator has overly broad privileges.

### 9.1. Restricted Expression Languages

Prefer declarative expression languages with a controlled set of operators and functions over embedding a general-purpose programming language.

### 9.2. Avoid Arbitrary `eval`

Never convert input into source code and invoke `eval` or a dynamic compiler with the main application's privileges.

### 9.3. Function Allowlists

Provide only necessary functions with pure semantics and clear documentation. Never automatically expose all methods of runtime objects.

### 9.4. Reflection and Dynamic Loading

Reflection, class loading, and dynamic imports can expand privileges beyond the DSL. If not strictly needed, omit them; if needed, restrict packages, classes, and capabilities.

### 9.5. Side Effects

Conditions should be pure expressions. Actions with side effects should be modeled as separate tasks with explicit permissions and dependencies.

### 9.6. Recursion and Loops

If the DSL supports recursion or loops, limit depth, iteration count, and total instructions. A syntactically valid program may still fail to terminate.

### 9.7. Evaluation Budgets

Set budgets for operations, function calls, allocations, and time. When the budget is exhausted, stop cleanly and return a diagnostic.

### 9.8. Determinism

For decisions requiring reproducibility, avoid letting expressions directly access the clock, randomness, environment, or network. Pass those values as versioned input snapshots.

## 10. Path Traversal and Filesystem Safety

DSL builds and deployments often take paths to source, outputs, templates, artifacts, or config files. User-supplied paths must be handled carefully.

### 10.1. Path Traversal

Path traversal occurs when a path contains navigation segments that escape the allowed root directory. Simply checking whether a string contains `..` is insufficient because paths can be encoded, normalized, or composed from multiple parts.

### 10.2. Canonicalization

Convert paths to canonical filesystem form before checking. Compare the resolved path against the allowed root and verify it remains inside that root.

### 10.3. Symlinks

A path inside the workspace may traverse a symlink pointing outside. Decide whether symlinks are allowed and check the actual target before reading or writing.

### 10.4. TOCTOU

Time-of-check to time-of-use occurs when a path is checked and then changed before the operation executes. When the environment can change concurrently, use safe filesystem APIs, open file handles, and directory-relative operations if supported by the platform.

### 10.5. Archive Extraction

When extracting projects, check every entry to ensure nothing is written outside the destination. Control symlinks, absolute paths, duplicate entries, unusual filenames, and decompressed size.

### 10.6. File Overwrites

Never silently overwrite user files or files outside managed output areas. Use staging directories, previews, and explicit conflict policies.

### 10.7. File Permissions

Never create output files with broader permissions than necessary. Secret/config files require read permissions restricted to the process identity.

### 10.8. Temporary Files

Create temporary files in controlled directories with unpredictable names and restricted permissions. Clean up temporary files upon completion or job cancellation.

## 11. Network, URLs, and Remote Resources

A DSL may reference URLs, registries, endpoints, or remote resources.

### 11.1. URL Validation

Validate scheme, hostname, port, and format. Allow only required schemes such as HTTPS or approved internal protocols.

### 11.2. Server-Side Request Forgery

If a service fetches a user-specified URL, the sender may attempt to access internal addresses or metadata endpoints. Enforce a host allowlist, block disallowed internal IP ranges, and re-verify after DNS resolution.

### 11.3. Redirects

A public URL can redirect to another address. Limit redirects, validate each destination, and do not forward credentials across redirects to untrusted hosts.

### 11.4. DNS Rebinding

A hostname may resolve to different IPs over time. For sensitive requests, verify the resolved address and ensure the actual connection does not violate policy.

### 11.5. Timeouts and Response Size

Limit connect timeouts, read timeouts, redirect counts, response bytes, and download rates. Never read unbounded responses into memory.

### 11.6. TLS Verification

Never disable certificate verification to "fix" connection errors. Use an appropriate trust store and verify hostnames.

### 11.7. Registry Trust

Package registries and plugin repositories must be configured by policy. Never allow DSL input to add arbitrary repositories and then download and execute content from them.

## 12. Safe Serialization and Deserialization

A DSL may exchange data via JSON, YAML, XML, binary formats, or AST serialization.

### 12.1. Use Appropriate Parsers Only

Use safely configured and actively maintained parsers. Avoid legacy parsers with known vulnerabilities or configurations that allow object construction from data.

### 12.2. YAML Tags and Object Construction

Some YAML loaders support tags or object construction capable of instantiating complex objects. For untrusted data, use safe loading mode and a restricted schema.

### 12.3. XML External Entities

XML parsers must disable external entities and external DTDs when not required. Otherwise, a file can cause the parser to read local resources or make network requests.

### 12.4. Polymorphic Deserialization

Do not allow external data to choose arbitrary classes to deserialize. Use a discriminator allowlist and concrete DTO types.

### 12.5. Depth and Size Limits

Limit total size, nesting depth, element count, key count, and string length during deserialization.

### 12.6. Schema Evolution

Check versions and run migrations before using objects. Do not assume old serialized objects are always compatible with a new runtime.

### 12.7. Integrity

If artifacts or serialized models are stored and loaded across systems, checksums or signatures may be needed to verify origin and integrity.

## 13. Template and Code Generation Safety

Templates and code generators can turn data into source code, configuration, or scripts.

### 13.1. Minimal Template Context

Pass only necessary objects and functions into the template context. Never expose the entire runtime, filesystem, or secret store to templates.

### 13.2. Auto-Escaping

If a template produces HTML or configuration with quoting rules, use output-format-aware auto-escaping. For source code, use an AST builder or serializer rather than manual string concatenation.

### 13.3. Template Trust Levels

Distinguish official templates, reviewed internal templates, and external templates. Template permissions must match their source and policy.

### 13.4. Code Generation via AST

When generating code, construct an AST or typed structure and use a printer for the target language. This reduces quoting bugs and injection compared to concatenating source strings.

### 13.5. Generated File Boundaries

Write files only to allowed output directories. Place generated files in a dedicated area and avoid overwriting user-managed source.

### 13.6. Post-Generation Hooks

Hooks running after code generation can execute commands. Use command allowlists, permission limits, timeouts, working directory restrictions, and network restrictions.

### 13.7. Reproducibility

Template output should be deterministic for the same context. Avoid injecting sensitive environment data or arbitrary timestamps into artifacts.

## 14. Untrusted Plugins and Extensions

Plugins can extend the parser, compiler, build system, or runtime. They typically hold higher privileges than ordinary configuration data.

### 14.1. Plugin Metadata

Declare ID, version, source, API compatibility, capabilities, dependencies, and required permissions. Never load a plugin solely based on a name provided in input.

### 14.2. Plugin Signatures

Verify plugin signatures or checksums before installation. Integrity does not replace code review, but it helps detect modified content.

### 14.3. Process Isolation

Running plugins in separate processes helps isolate crashes, memory, and access permissions. IPC must have a schema, authentication, and size limits.

### 14.4. Sandboxing

A sandbox can restrict filesystem, network, system calls, CPU, and memory. Verify that sandbox settings are actually enforced, rather than relying on a "sandboxed" label.

### 14.5. Capability-Based Access

Instead of granting a plugin system-wide access, pass specific capabilities such as reading a designated source folder or writing to an assigned output folder.

### 14.6. Plugin Lifecycle

Control installation, loading, updating, and unloading. A revoked or incompatible plugin must be blocked on subsequent runs.

### 14.7. Never Run Plugins in the Parser Process

The parser should run with low privileges and not execute arbitrary extensions. Plugin loading should happen in a separate phase after verification.

## 15. Secrets and Sensitive Data

DSL input may contain or reference passwords, tokens, private keys, and personal data.

### 15.1. Do Not Write Secrets Directly in Source

Prefer secret references or environment injection. DSL files and repositories are usually shared more broadly than credential stores.

### 15.2. Redaction

Mark sensitive fields in the schema and mask or redact values in logs, diagnostics, traces, reports, and UIs.

### 15.3. Do Not Log Request Bodies by Default

DSL requests may contain secrets or personal data. Log necessary metadata such as request ID, size, and status instead of full contents.

### 15.4. Secret Lifetime

Limit how long secrets remain in memory whenever possible. Avoid unnecessary copies and do not keep secrets in shared caches.

### 15.5. Secret Access

Grant secrets only to tasks that need them. Parsers and static analyzers do not need to read production passwords.

### 15.6. Error Handling

Exceptions must not contain entire inputs or secrets. Diagnostics can state field names and error types without disclosing values.

### 15.7. Data Minimization

Collect and retain only data needed for processing. Define retention and access permissions for input archives, AST snapshots, and audit records.

## 16. Sandboxing and Execution Isolation

If a DSL allows running user-defined expressions, plugins, or tasks, isolate the execution environment.

### 16.1. Process Boundaries

Running jobs in separate processes enables timeouts, process termination, and resource limits. Process isolation alone does not guarantee safety if the process still runs with broad host permissions.

### 16.2. Container Isolation

Containers can provide filesystem views, network policies, and resource limits. Configure unprivileged users, read-only filesystems where appropriate, dropped capabilities, and restricted mounts.

### 16.3. Operating System Sandboxes

Mechanisms like seccomp, namespaces, AppArmor, SELinux, or equivalents can restrict system calls and permissions. Exact configuration depends on the platform.

### 16.4. Network Isolation

Parse or compile jobs rarely need internet access. Deny network by default and open only approved endpoints for tasks that need to fetch dependencies.

### 16.5. Filesystem Isolation

Mount only input sources read-only and assigned output folders. Never mount credentials, admin sockets, or sensitive host directories into the sandbox unless required.

### 16.6. Resource Quotas

Limit CPU, memory, process count, file descriptors, disk, and time. Track quota hits to distinguish resource-limited jobs from logic errors.

### 16.7. Sandbox Escape Assumptions

Sandboxes can have vulnerabilities or misconfigurations. Keep kernels/runtimes patched, reduce host privileges, use ephemeral workers, and avoid placing high-value secrets in environments processing untrusted input.

### 16.8. Multi-Tenant Isolation

Do not share writable workspaces, caches, or credentials across tenants without namespace and permission isolation. Clean up temporary job data according to policy.

## 17. Build and Deployment Safety

Build/deploy DSLs can affect package registries, cloud accounts, and production infrastructure. The boundary between `plan` and `apply` must be controlled.

### 17.1. Plan Before Apply

Generate a deployment plan and allow inspection of resources to be created, modified, or deleted. Never mutate infrastructure during file parsing.

### 17.2. Per-Resource Authorization

Verify the caller has permission on the target project, environment, namespace, and resource. A valid deployment descriptor does not automatically grant permission.

### 17.3. Environment Separation

Separate development, staging, and production credentials and policies. Never allow jobs processing arbitrary inputs to hold production permissions by default.

### 17.4. Approval Gates

High-impact operations such as deleting databases, changing network policies, or deploying to production may require separate approvals.

### 17.5. Destructive Operations

Distinguish create/update/delete. Deleting resources requires confirming target, ownership, and dependent impact before applying.

### 17.6. Artifact Provenance

Deploy only artifacts built from verified sources and dependencies. Attach digests and build identities to deployment records.

### 17.7. Plan/Apply Consistency

If resources or configs change after a plan is generated, detect drift and generate a new plan before applying. Never apply a stale plan without verification.

### 17.8. Rollback

Prepare rollback or compensation strategies for operations that may fail midway. Do not assume all changes are reversible.

## 18. Access Control and Capabilities

Authorization must be enforced based on identity and explicit permissions.

### 18.1. Authentication

Authenticate who submits the DSL or build/deploy request. Never use a username written inside a DSL file as proof of identity.

### 18.2. Authorization

Verify whether the principal has permission to read projects, load plugins, access secrets, write artifacts, or deploy to environments.

### 18.3. Capabilities

A capability is a specific permission passed to a component, such as reading a directory, writing an output path, or calling a selected API.

### 18.4. Permission Manifests

Plugins or tasks can declare required permissions. Administrators can review and grant permissions according to policy.

### 18.5. Context Propagation

Preserve identity and tenant context across queues, workers, and plugin boundaries. Avoid privilege escalation when moving from the API to workers.

### 18.6. Revocation

Permissions can be revoked while a job is queued. The system must define when to re-check permissions and how to stop jobs if permissions are no longer valid.

## 19. Diagnostics and Safe Error Handling

Error messages should help fix data without introducing new risks.

### 19.1. Error Locations

Point out the relevant file, line, column, and field. This helps users fix the exact spot without logging the entire request.

### 19.2. Do Not Echo Full Inputs

Never place verbatim malicious content, tokens, or secrets into logs. If a source snippet must be shown, limit length and encode control characters.

### 19.3. Error Classification

Distinguish syntax errors, schema errors, authorization failures, resource limits, dependency failures, and execution errors. Stable error codes help clients handle failures properly.

### 19.4. Do Not Expose Internals

Never return stack traces, absolute host paths, environment variables, or sensitive infrastructure details to unauthorized callers.

### 19.5. Correlation IDs

Attach a request ID or job ID to locate protected internal logs without returning sensitive details to the client.

### 19.6. Safe Fallbacks

When validation fails, halt operations with side effects. Never fall back to broad-permission defaults or proceed with an incomplete AST.

### 19.7. Rate Limiting

Rate-limit parse, validation, and compile requests to reduce abuse risk. Rate limits should be tied to identity or tenant alongside system-wide limits.

## 20. Supply Chain and Input Provenance

A DSL project may depend on source, templates, plugins, and packages from many sources.

### 20.1. Source Provenance

Record file origin, repository, commit, uploader, and ingestion timestamp where appropriate. This supports investigation and reproduction.

### 20.2. Dependency Pinning

Lock dependency versions and source repositories. Avoid letting a package name resolve from multiple unspecified sources in unclear order.

### 20.3. Checksums and Signatures

Verify artifact checksums or signatures before use. Signature metadata must be validated against trust policy.

### 20.4. SBOM

Generate a Software Bill of Materials from the dependency graph to know which packages are included in an artifact.

### 20.5. Build Attestation

Record source revision, toolchain, dependency lock, and build outcome. Attestations help consumers assess how an artifact was produced.

### 20.6. Cache Trust

Build caches may contain artifacts from other jobs. Share caches only across compatible trust domains and verify keys, ownership, and integrity.

### 20.7. Artifact Quarantine

New artifacts from untrusted sources can be placed in quarantine for scanning and verification before release or deployment.

## 21. Observability, Auditing, and Anomaly Detection

Security requires recording sufficient events for investigation.

### 21.1. Security Events

Record validation failures, authorization denials, sandbox terminations, resource limit hits, plugin loads, and deployment approvals.

### 21.2. Structured Auditing

Audit records should include actor, action, target, timestamp, outcome, source revision, and correlation ID. Avoid storing secrets or full file contents unless required.

### 21.3. Anomaly Detection

Detect jobs that suddenly spike CPU, create many files, download many packages, or call out-of-policy endpoints.

### 21.4. Metrics

Track input size, parse duration, AST node count, timeouts, sandbox kills, and validation errors by category. Never use sensitive data as metric labels.

### 21.5. Retention

Define retention periods for inputs, artifacts, logs, and audits. Data no longer needed should be deleted per policy.

### 21.6. Alerting

Alert on spikes in limit-exceeded requests, access denials, or anomalous plugin behavior. Alerts should include investigation details without exposing secrets.

## 22. Input Security Testing

Testing must cover valid data, invalid data, and edge cases.

### 22.1. Negative Tests

Test grammar errors, nonexistent fields, type mismatches, invalid paths, disallowed URLs, and missing permissions.

### 22.2. Boundary Tests

Test maximum sizes, maximum depths, maximum node counts, boundary numeric values, and timeouts.

### 22.3. Fuzz Testing

Fuzzers generate mutated inputs to uncover crashes, hangs, parser disagreements, or memory errors. Parser fuzzing should run in resource-limited environments.

### 22.4. Property-Based Testing

Define invariants such as: the parser never crashes on any input within limits, canonical paths never escape the root, or validation never grants new permissions.

### 22.5. Differential Testing

Feed the same input through different parsers or serializers to uncover inconsistent interpretations.

### 22.6. Sandbox Tests

Verify jobs cannot read files outside mounts, access blocked networks, exceed quotas, or invoke ungranted capabilities.

### 22.7. Injection Regression Tests

Save fixtures for discovered injection bugs. Verify outputs are properly parameterized or encoded at every sink.

### 22.8. Secret Leakage Tests

Inject fake canary secrets in tests and verify they never appear in logs, diagnostics, crash reports, or artifacts.

### 22.9. Archive Tests

Test path traversal, symlinks, duplicate entries, huge files, high entry counts, and decompression bombs.

### 22.10. Dependency Security Tests

Test repository allowlists, checksum mismatches, disallowed package versions, and invalid plugin signatures.

### 22.11. Regression and Continuous Testing

Run security test suites alongside pipelines modifying the parser, evaluator, template engine, or deployment adapter. Performance optimizations must never accidentally bypass guards.

## 23. Safe Input Processing Pipeline

A DSL ingestion pipeline can be divided into the following stages:

~~~mermaid
flowchart TD
    A[Receive request] --> B[Authenticate and authorize]
    B --> C[Enforce byte and rate limits]
    C --> D[Decode with strict encoding]
    D --> E[Parse without side effects]
    E --> F[Validate schema and types]
    F --> G[Check paths, references and permissions]
    G --> H[Build restricted execution plan]
    H --> I[Run in isolated worker with quotas]
    I --> J[Validate outputs and provenance]
    J --> K[Store or deploy with approval policy]
~~~

### 23.1. Ingestion

Authenticate the caller, rate-limit requests, and attach a correlation ID. Never grant permissions based solely on metadata inside the file.

### 23.2. Decode and Parse

Read data using supported encodings, enforce size limits, and parse into an AST without side effects.

### 23.3. Validate

Check schema, types, ranges, references, paths, URLs, dependencies, and business constraints.

### 23.4. Authorize

Verify permissions on every resource, plugin, secret, and environment to be accessed.

### 23.5. Plan

Generate the execution plan and graph. Determine resources, timing, permissions, and side-effecting operations.

### 23.6. Execute

Run in an isolated worker with quotas and minimal capabilities.

### 23.7. Verify Output

Check output paths, artifact integrity, metadata, and ensure no files exist outside allowed scope.

### 23.8. Publish or Deploy

Advance artifacts to release or deployment only after required checks and approvals.

## 24. Example: Safely Processing a Deployment Descriptor

Suppose a user submits a descriptor to deploy a service:

~~~yaml
service:
  name: order-api
  image: registry.example/order-api:2.1.0
  replicas: 3
  outputDirectory: build/deploy/order-api
  resources:
    cpu: "500m"
    memory: "512Mi"
~~~

### 24.1. Schema Validation

Verify only supported fields are present; `name` is a valid identifier; `replicas` is an integer; `image` is a schema-compliant reference.

### 24.2. Domain Range Validation

Enforce limits on `replicas`, `cpu`, and `memory` according to tenant and environment policies. Do not allow one project to request unlimited workers or resources.

### 24.3. Image Source Validation

Accept only approved registries, valid versions or digests, and artifacts with required provenance.

### 24.4. Output Path Validation

Resolve `outputDirectory` inside the granted workspace. Reject absolute paths or symlinks that direct operations outside the root.

### 24.5. Permission Validation

Verify the caller has permission to deploy the service into the target namespace and environment. A valid service name does not prove deployment permission.

### 24.6. Plan Generation

Display resources to be created or updated, replica counts, image digests, and dependency readiness. Destructive operations require appropriate approval.

### 24.7. Isolated Execution

Run the deployment adapter in a worker with credentials scoped to the environment. Never pass production credentials to the parser or validator.

### 24.8. Audit

Store actor, descriptor revision, image digest, plan ID, approval, and outcome. Do not log secrets or entire environments in audit records.

## 25. Example: Untrusted Expressions in a DSL

Suppose a DSL allows users to define conditions to classify requests:

~~~text
decision access_level {
    input role: Role
    input resource: ResourceType

    when role == ADMIN and resource in allowedResources
        then result = ALLOW
    else
        result = DENY
}
~~~

### 25.1. Use a Restricted Grammar

Allow only identifiers, literals, Boolean operators, comparisons, and allowlisted functions. Do not allow expressions to instantiate classes, access files, or call arbitrary methods.

### 25.2. Type Checking

`Role` and `ResourceType` must have defined types. `allowedResources` must return a collection of the correct type.

### 25.3. Pure Evaluation

Conditions do not call administrative APIs or mutate permissions. Data is supplied through an immutable input context.

### 25.4. Budget

Limit expression node count, function call count, and evaluation time.

### 25.5. Authorization Outside the Expression

The `ALLOW` result of the decision DSL must still be checked at an authorization enforcement point. Never let a DSL file that a user is unauthorized to edit grant permissions to that user.

### 25.6. Tracing

Record the rule ID and reason code. If input contains sensitive information, the trace stores only necessary redacted fields.

## 26. Common Mistakes

### 26.1. Checking Syntax Only

A file that parses cleanly can still contain path traversal, resource-exhausting expressions, or unauthorized references. Semantic validation and authorization are required.

### 26.2. Using a Dangerous-String Blocklist

Blocking a few characters or keywords fails to cover all encodings and syntactic variants. Defining a grammar and context-specific allowlists is more effective.

### 26.3. Concatenating Input into Shell Commands

Concatenated strings can be interpreted by the shell as control syntax. Use an executable and argument array, or disallow shell execution in the DSL altogether.

### 26.4. Using a General-Purpose Language Evaluator

`eval` can expose filesystem, network, reflection, or process execution. Use a restricted expression language and sandbox.

### 26.5. Trusting Internal Files

Files from internal repositories can still be tampered with, misgenerated, or contain malicious content. Verify provenance and check at trust boundaries.

### 26.6. Checking Paths via String Operations

Checking prefixes or stripping a few characters does not handle symlinks, canonicalization, and TOCTOU. Use path APIs and verify actual targets.

### 26.7. Omitting Resource Limits

Small inputs can generate massive ASTs or graphs. Limit bytes, depth, node count, CPU, memory, disk, and concurrency.

### 26.8. Giving Plugins Host Privileges

Untrusted plugins can read secrets or modify workspaces. Use process isolation, sandboxes, and narrow capabilities.

### 26.9. Logging Entire Requests

Requests can contain secrets and personal data. Log metadata, error codes, and source locations; redact sensitive content.

### 26.10. Ignoring Dependency Provenance

A package with the right name does not guarantee the right source. Pin repositories, checksums, signatures, and lockfiles.

### 26.11. Treating a Sandbox as an Absolute Boundary

Sandboxes can be misconfigured or contain vulnerabilities. Combine sandboxing with ephemeral workers, least privilege, patching, and secret isolation.

### 26.12. Validate Once and Trust Forever

Data can be altered by plugins or intermediate steps. Revalidate before side-effecting sinks and verify output after execution.

## 27. Design Principles for DSLs Handling Untrusted Input

A secure DSL must clearly define what data is permitted to describe and what actions the system may take from that data.

### 27.1. Define Trust Boundaries

Document sources, data flows, sinks, and assets to protect. Evaluate threat scenarios before expanding features.

### 27.2. Separate Parsing from Execution

The parser only builds an AST. Never load plugins, run commands, write files, or access the network during parsing.

### 27.3. Strict Grammar and Schema

Restrict syntax, fields, types, ranges, nesting, and versions. Reject unsupported data.

### 27.4. Validate Per Sink

Check paths before filesystem operations, parameterize queries before database calls, encode before output, and allowlist before network requests.

### 27.5. Use a Restricted Expression Language

Do not expose a general-purpose runtime. Use function allowlists, pure expressions, and evaluation budgets.

### 27.6. Least Privilege and Capabilities

Parsers, compilers, plugins, build workers, and deploy workers have distinct permissions. Grant only the permissions needed for each task.

### 27.7. Limit Resources

Apply quotas to inputs, parsers, graphs, evaluators, archives, networks, processes, and tenants.

### 27.8. Isolate Execution

Run untrusted code or plugins inside process/container sandboxes with restricted filesystem and network access.

### 27.9. Protect Secrets

Keep secrets out of ASTs, logs, and artifacts. Supply secrets only to steps that actually need them and redact across all diagnostics.

### 27.10. Verify the Supply Chain

Verify sources, versions, checksums, signatures, licenses, and provenance of dependencies, plugins, and artifacts.

### 27.11. Plan and Approval

Separate parse/validate/plan from apply. High-impact operations require proper authorization and approval.

### 27.12. Continuous Testing

Fuzz parsers, test boundaries, and verify injection, sandboxing, paths, serialization, and secret leakage controls in the pipeline.

### 27.13. Safe Diagnostics

Return errors with locations and stable codes without exposing stack traces, host paths, secrets, or unnecessary request contents.

### 27.14. Monitoring and Updates

Audit actions, monitor anomalies, patch parsers/plugins/runtimes, and revoke untrusted artifacts or plugins.

## 28. Key Terms to Remember

| Term | Meaning |
|---|---|
| Untrusted Input | Data without sufficient basis to be assumed safe by default |
| Trust Boundary | Boundary between domains with different trust levels |
| Threat Model | Description of assets, actors, capabilities, and attack scenarios |
| Input Validation | Checking structure, types, and value domains of input |
| Allowlist | Explicitly permitted set of values or behaviors |
| Least Privilege | Granting only the minimum required permissions |
| Fail Closed | Rejecting operations when safe conditions cannot be established |
| Parser Safety | Protecting parsers against inputs causing crashes, ambiguity, or resource exhaustion |
| AST | Abstract syntax tree generated from source |
| Injection | Data interpreted as control syntax in a target system |
| Command Injection | Input altering the operating system command executed |
| SQL Injection | Input altering the structure of an SQL query |
| Path Traversal | A path escaping an allowed directory |
| Canonicalization | Converting data or paths to standard form before checking |
| TOCTOU | Bug caused by an object changing between check time and use time |
| SSRF | Server-side request forgery, causing a server to send requests to unauthorized destinations |
| Safe Deserialization | Converting data into objects without running arbitrary constructors or classes |
| Sandbox | Execution environment with restricted permissions and resources |
| Capability | Specific permission granted to a component |
| Resource Quota | Limits on CPU, memory, disk, processes, or time |
| Fuzz Testing | Generating mutated inputs to find parser and data-handling bugs |
| Redaction | Hiding or removing sensitive data in logs and diagnostics |
| Provenance | Origin information for files, dependencies, or artifacts |
| SBOM | Software bill of materials listing components in an artifact |
| Artifact Attestation | Evidence of the origin and build process of an artifact |

Untrusted input is a normal reality for any DSL with users, files, APIs, plugins, or integrated systems. Protecting the system requires multiple layers: bounding data on ingestion, parsing without side effects, validating schemas and types, checking resource permissions, preventing injection at every sink, and isolating any operation that can execute code or mutate the system. By combining least privilege, resource quotas, sandboxing, provenance, auditing, and continuous security testing, a DSL can process external data predictably while retaining extensibility and integration.
