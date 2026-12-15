# Code generator

## Learning objectives

After this lesson, you will be able to:

- Identify code generators, templates, plugins, schemas, specifications, and dependencies in the software supply chain.
- Map the flow from source specifications to generated code, build artifacts, and releases.
- Assess risks when generators or plugins execute code in CI, developer workstations, or build services.
- Control inputs such as OpenAPI, Protocol Buffers, GraphQL schemas, ORM models, and custom templates.
- Prevent template injection, path traversal, overwriting files outside the workspace, downloading untrusted dependencies, and resource exhaustion.
- Protect generator versions, plugins, template repositories, package registries, and remote references.
- Inspect generated code for authentication, authorization, serialization, TLS, input validation, and dependencies.
- Design build isolation, secret scoping, reproducible generation, provenance, and artifact signing.
- Monitor changes to generators, templates, configurations, and outputs to detect anomalous behavior.
- Test code generation within an approved scope using fixtures and isolated environments.

## 1. What is a code generator?

A **code generator** is a tool that produces source code, configurations, client/server stubs, models, documentation, or artifacts from a structured input or set of templates. Generators can run on developer machines, in IDEs, in build systems, or in CI/CD.

Common examples:
- OpenAPI/Swagger generators creating API clients, server stubs, and models.
- Protocol Buffers compilers and plugins generating serialization or RPC code.
- GraphQL code generators creating types, resolver interfaces, and clients.
- ORM generators creating entities, repositories, schemas, or migrations.
- Parser/compiler generators creating lexers, parsers, and source code.
- SDK generators creating libraries for multiple languages.
- Project scaffolders creating application structures and configuration files.
- Infrastructure generators creating manifests, IaC, or deployment files.
- Template engines generating code, configs, or documentation from data.
- AI tools assisting code generation from prompts, specifications, or repository context.

A code generation workflow typically consists of an input specification, generator engine, templates, plugins, dependencies, configurations, and an output directory. A single altered component can alter the built or released code.

## 2. Why do code generators belong to the supply chain attack surface?

Generated code is frequently incorporated directly into repositories, builds, or releases. Reviewers may trust the output simply because it was generated automatically, whereas the generator, template, or input may have been modified.

A code generator can:
- Read source code, specifications, environment variables, and workspace files.
- Download schemas or references from external URLs if configured.
- Load custom plugins or templates.
- Execute scripts during generation or builds.
- Write numerous files into the output directory.
- Produce code with unwanted dependencies or behaviors.
- Insert input data into strings, comments, identifiers, or file paths.
- Produce code containing security flaws that still compiles and passes tests.

Risk does not lie solely in generator vulnerabilities. Organization-authored templates, third-party plugins, untrusted schemas, overly privileged build runners, and output review workflows are all part of the attack surface.

### 2.1. Assets to inventory

- Generator binaries, packages, images, and versions.
- Plugins, extensions, and custom generators.
- Template repositories and template artifacts.
- Input specifications, schemas, and models.
- Remote references, URLs, and registries.
- Configurations, command-line options, and environment variables.
- Pre-/post-generation scripts.
- Output directories and generated source code.
- Build runners, developer toolchains, and caches.
- Package registries and artifact stores.
- Signing keys, tokens, and secrets used by jobs.
- Tests, validations, provenance, and audit records.

### 2.2. Minimum inventory

| Field | Content |
|---|---|
| Generator ID | Tool identifier |
| Product/version | Name, version, and digest |
| Source | Registry, repository, or vendor |
| Owner | Accountable team |
| Purpose | Type of code or artifact generated |
| Input | Specifications, schemas, and data sources |
| Templates | Repository, version, and owner |
| Plugins | Name, version, permissions, and source |
| Execution | Local, IDE, build server, or CI runner |
| Permissions | Filesystem, network, process, and secret scope |
| Output | Directories, file types, and downstream consumers |
| Dependencies | Packages, compilers, and runtimes |
| Integrity | Checksums, signatures, and provenance |
| Validation | Linting, testing, security scans, and reviews |
| Lifecycle | Updates, deprecation, and removal |
| Evidence/review | Evidence, exceptions, and review date |

## 3. Code generation architecture and trust boundaries

A typical flow starts from an API/schema definition, passes through the generator and templates, creates source code, is reviewed, built into a package or image, and released.

~~~mermaid
flowchart LR
    A[Specification / Schema] --> B[Input validation]
    B --> C[Generator engine]
    D[Versioned template] --> C
    E[Plugin and dependencies] --> C
    C --> F[Generated source]
    F --> G[Diff / review / tests]
    G --> H[Build and package]
    H --> I[Signed artifact / provenance]
    I --> J[Release]
    K[CI runner and scoped secrets] --> C
    L[Audit and monitoring] --> C
~~~

The diagram is a conceptual model. Some tools fetch remote references during generation, some execute plugins in separate processes, and some generate code inside IDEs. Determine precisely where the generator reads inputs, loads code, and writes outputs.

### 3.1. Boundaries to map

- Individuals editing specifications or schemas.
- Repositories storing generator configs and templates.
- Package registries or container registries supplying the generator.
- Plugins or extensions authorized to execute code.
- Remote URLs referenced in specifications.
- Developer workstations and IDEs.
- CI runners and build services.
- Output directories and generated source repositories.
- Package registries, artifact stores, and release systems.
- Secret managers, signing services, and provenance systems.

### 3.2. Mapping questions

- Who has permission to modify inputs, templates, and generator versions?
- Does the generator execute plugins or scripts?
- Does the tool access the network or fetch remote references?
- Can outputs be written outside the workspace?
- Which secrets or credentials can the job read?
- Where is generated code reviewed and tested?
- Is the generator deterministic or reproducible?
- Are artifacts bound to commits and generator digests?
- Are changes to templates, plugins, or configurations audited?

## 4. Generator categories and specific risks

| Category | Common inputs | Outputs | Risks to examine |
|---|---|---|---|
| API/SDK generator | OpenAPI, WSDL, API schemas | Clients, server stubs, models | Default auth, URLs, serialization, dependencies |
| RPC/schema compiler | Protobuf, Thrift, Avro | Stubs, serializers, descriptors | Plugins, parsers, wire compatibility |
| GraphQL generator | Schemas, operations, resolver configs | Types, clients, resolvers | Type mismatches, resolver authorization |
| ORM generator | Database schemas, models | Entities, queries, migrations | SQL, mass assignment, migration side effects |
| Parser/compiler generator | Grammars, AST definitions | Lexers, parsers, compiler code | Parser complexity, code injection |
| Scaffolder | Project configs, templates | Source, build files, manifests | Template execution, unsafe defaults |
| IaC/config generator | Models, policies, environments | Terraform, YAML, manifests | Public exposure, IAM wildcards, secret literals |
| Documentation generator | API schemas, source comments | HTML, Markdown, sites | XSS, information disclosure, unsafe links |
| AI-assisted generator | Prompts, repository context, specs | Suggested source/configs | Prompt injection, secret exposure, unreviewed output |

A generator may belong to multiple categories. Evaluate risk by inputs, execution model, outputs, and downstream use rather than solely by product name.

## 5. Generator binary, package, and version integrity

A generator is an executable dependency. If the binary or package is substituted, outputs can be manipulated even when source specifications remain unchanged.

Controls required:
- Official download sources or allowlisted registries.
- Specific pinned versions, avoiding reliance on floating tags.
- Package checksums or cryptographic signatures when available.
- Container image digests instead of solely mutable tags.
- Lockfiles and dependency resolution.
- Publisher identity and release provenance.
- Vulnerability advisories and support lifecycles.
- Update, rollback, and emergency patch workflows.

### 5.1. Pinning versions

Pin generators and plugins to reviewed versions. Never use `latest`, broad version ranges, or mutable container tags in release pipelines.

### 5.2. Verifying artifacts

Verify checksums/signatures using vendor mechanisms. Checksums downloaded from the same unverified source may be insufficient to prove integrity; prefer signatures or provenance with clear trust roots.

### 5.3. Registries and dependency confusion

Restrict allowed registries, control package namespaces, and govern resolution order. Prevent internal packages from being substituted by identically named packages from public registries.

### 5.4. Version drift

Record the exact version executed locally and in CI. Differing versions can generate different outputs or alter template behaviors, reducing reproducibility and complicating reviews.

## 6. Plugins, extensions, and custom generators

Plugins typically run code in the same process or trust context as the generator. Plugins can read files, open network connections, spawn processes, and alter outputs.

Ensure:
- Inventory plugins and owners.
- Pin versions and sources.
- Review permissions and dependencies.
- Load only allowlisted plugins.
- Never automatically install plugins named in untrusted inputs.
- Run plugins in isolated environments where possible.
- Inspect outputs and side effects.
- Remove unused or unowned plugins.

### 6.1. Plugin discovery

Some tools discover plugins from directories, classpaths, package names, or configurations. Inspect discovery mechanisms to prevent unintended plugins from loading via the working directory or transitive dependencies.

### 6.2. Custom generators

Custom generators require owners, source reviews, versions, and tests. Never run custom code pulled from untrusted pull requests with production secrets or release write permissions.

### 6.3. Plugin lifecycle

Track plugin releases, dependencies, and security advisories. When a plugin is compromised, identify affected generator runs, outputs, and artifacts.

## 7. Templates and template engines

Templates dictate how inputs are transformed into source code or configurations. Templates can contain logic, expressions, helpers, or commands depending on the engine.

Engines encountered may include Mustache, Handlebars, Jinja, FreeMarker, Velocity, Go templates, and generator-specific templates.

### 7.1. Templates are code requiring review

Template changes can affect every generated output. Protect template repositories with branch protection, independent reviews, `CODEOWNERS`, and versioned releases.

### 7.2. Template injection

If input data is evaluated as template expressions rather than plain data, template injection can occur. Impact depends on the engine, sandbox, and objects/helpers exposed by the generator.

Never concatenate untrusted content into template source. Pass data via defined contexts, apply context-appropriate escaping, and restrict callable helpers.

### 7.3. Context-specific escaping

HTML escaping differs from escaping for JavaScript, JSON, shell, SQL, or string literals in the target language. A generic escape function is not safe for every context.

### 7.4. Template helpers

Helpers may access the filesystem, environment, or network depending on implementation. Restrict helpers and do not expose high-privilege objects to untrusted templates.

### 7.5. Template provenance

Store template repository, commit SHA, release version, and digest alongside generation metadata. Do not use mutable template branches for critical releases.

## 8. Untrusted input specifications and schemas

Specifications are often created by developers, partners, import tools, or external pipelines. Even syntactically valid files can cause flaws or alter outputs.

Example inputs:
- OpenAPI/Swagger documents.
- Protocol Buffers or GraphQL schemas.
- Database schemas and ORM models.
- JSON Schema, XML Schema, or WSDL.
- Grammars and parser definitions.
- Project scaffold configurations.
- IaC models or deployment descriptors.

### 8.1. Syntax validation

Parse using up-to-date parsers. Limit file sizes, nesting depth, node counts, reference counts, and processing times.

### 8.2. Semantic validation

Validate naming, types, namespaces, paths, identifiers, URLs, formats, and inter-component relationships. Do not assume successful parsing means an input is safe.

### 8.3. Remote references

Some formats allow referencing external files or URLs. Allowlist schemes, hosts, and paths; limit redirects, response sizes, and timeouts. Prevent generators from freely fetching contributor-controlled URLs, which can create SSRF or internal resource access.

### 8.4. External entities and parser features

For XML or formats with entity/include mechanisms, disable unnecessary features and use platform-safe parsers. Check whether the parser can read local files or perform network fetches.

### 8.5. Malformed and oversized inputs

Enforce resource limits to mitigate parser denial of service: CPU, memory, recursion depth, file count, and time. Separate validation jobs from high-privilege runners.

## 9. Path traversal and output directories

Generators typically create multiple files derived from model names, operations, packages, or paths in the input. If output paths are unvalidated, tools may overwrite files outside the intended directory.

### 9.1. Controlling the output root

- Select a fixed output directory inside the workspace.
- Normalize paths before writing.
- Verify resolved paths remain inside the output root.
- Reject absolute paths and path traversal.
- Account for symlinks and junctions.
- Run under a user lacking write permissions outside the workspace.
- Never run generators with administrator/root privileges unless necessary.

### 9.2. File overwrites

Build an expected file list and check prior to overwriting. Prevent filenames from specifications from overwriting build scripts, workflows, secret files, or non-generated source code.

### 9.3. Cleanup

Never run cleanup commands with paths constructed from unvalidated input. Delete only dedicated job output directories after verifying paths and ownership.

### 9.4. Generated filenames

Validate identifiers and filenames per operating system, avoiding reserved names, path separators, control characters, and confusing Unicode characters. Enforce length limits.

## 10. Code injection via input data

Inputs can flow into generated strings, identifiers, comments, annotations, shell scripts, SQL, HTML, or configs. Without context-appropriate encoding, outputs may be misinterpreted during compilation or runtime.

Fields to review:
- Operation IDs, model names, and property names.
- Descriptions, summaries, and comments.
- Default values, enums, and examples.
- Package/namespace names.
- Server URLs and callback URLs.
- SQL identifiers or migration expressions.
- Shell arguments and build variables.
- HTML documentation and generated websites.

### 10.1. Identifier validation

Convert names into valid target-language identifiers using allowlist rules. Avoid injecting arbitrary strings into class, method, package, or file names.

### 10.2. String literals

Use target-language serializers/encoders to generate string literals. Never directly concatenate input data into source code.

### 10.3. Shell and command generation

Avoid generating shell commands from inputs. When spawning processes, pass arguments as validated lists rather than concatenated command strings; use minimal working directories and environments.

### 10.4. SQL and migrations

Generated SQL must be reviewed like executable code. Use parameterization for values; identifiers and DDL require allowlisting/quoting per database engine. Never auto-apply production migrations solely because a generator emitted a file.

### 10.5. HTML and documentation

Generated documentation may be published as websites. Escape contents per HTML/attribute/URL context and control links, SVGs, or custom markup.

## 11. Remote references, SSRF, and network access

Generators can download schemas, templates, plugins, or referenced files from remote servers. If inputs can control URLs, the generator may reach unintended endpoints.

Risks:
- Accessing cloud metadata endpoints.
- Reading internal services over HTTP.
- Exfiltrating source specifications to external servers.
- Following redirects to disallowed hosts.
- Downloading substituted plugins or templates.
- Hanging or exhausting resources due to slow remote servers.

Mitigations:
- Disable remote fetching unless needed.
- Allowlist schemes and hostnames.
- Block private, loopback, link-local, and metadata addresses per threat model.
- Validate redirect destinations after every redirect.
- Use egress proxies or network policies.
- Enforce timeouts, response size limits, and content types.
- Cache verified artifacts.
- Never send secrets or proprietary source to unapproved services.

## 12. Secrets and sensitive data in generation

Specifications, templates, and generated code can contain sensitive data:
- API keys, passwords, and tokens.
- Private keys or certificate material.
- Internal hostnames and service topology.
- Customer data, emails, or identifiers.
- Database connection strings.
- Signing keys and deployment credentials.
- Licenses or proprietary schemas.

### 12.1. Keep secrets out of inputs

Generators rarely need real secrets to generate clients or models. Use placeholders, secret references, or synthetic fixtures.

### 12.2. Environment variables

Generators or plugins can read all process environment variables. Provide only variables needed by the job; omit production credentials from routine generation jobs.

### 12.3. Logs and generated comments

Do not log full inputs, tokens, or connection strings. Inspect generated comments, examples, default values, and documentation as they may copy sensitive data.

### 12.4. Remote code generation services

If sending schemas or source to external generation services, evaluate data residency, retention, access, training/usage policies, and contracts. Transmit only permitted data.

### 12.5. Secret detection

Scan inputs, templates, outputs, logs, and artifacts with scanners using redaction mode. If a real secret appears, revoke/rotate it rather than merely deleting it from outputs.

## 13. Generated code is not automatically secure

Generated code can compile and pass unit tests while still containing insecure defaults or missing business controls.

Issues to review:
- Authentication omitted or implemented as placeholders.
- Authorization not enforced in resolvers/controllers.
- Overly permissive input validation.
- Insecure deserialization or polymorphic types.
- TLS verification disabled or hostnames unverified.
- HTTP clients with improper redirects or timeouts.
- Unsafe SQL queries or migrations.
- Error responses leaking stack traces or internal data.
- Logging writing tokens or payloads.
- Outdated or vulnerable default dependencies.
- Insecure random IDs, tokens, or cryptographic primitives.
- Overly broad CORS, cookies, or security headers.

### 13.1. Client SDKs

Verify how the SDK stores tokens, refreshes credentials, verifies TLS, follows redirects, handles errors, and logs requests/responses. Do not assume generated clients automatically protect user secrets.

### 13.2. Server stubs

Generated server stubs may only create routes/interfaces without enforcing authorization. Verify each operation enforces policies and business validation at the implementation layer.

### 13.3. ORMs and migrations

Generated entities can expose unintended fields or allow mass assignment. Migrations can delete/alter data or grant broad permissions. Review migration plans and rollbacks before applying.

### 13.4. IaC and configurations

Generated manifests can create public services, wildcard IAM, unencrypted storage, or secret literals. Use policy-as-code to block non-compliant configurations.

### 13.5. Documentation

Generated docs can expose internal endpoints, sample credentials, or sensitive schemas. Verify intended audience and publication targets.

## 14. Generator configurations and command-line options

Generator configs control outputs, templates, plugins, validation, and generated files. Configs may reside in YAML/JSON, build files, environment variables, or command lines.

Check:
- Input paths and remote references.
- Template directories and plugin paths.
- Output directory.
- Target language/library.
- Package/namespace.
- Additional properties and global properties.
- Post-process commands.
- Ignore files and overwrite behavior.
- Network proxies and registries.
- Secret injection.
- Verbose/debug logging.

### 14.1. Do not trust configs from untrusted branches

CI workflows may read generator configs from pull requests. Review changes before granting network or secret permissions.

### 14.2. Post-process hooks

Some generators support running formatters, linters, or scripts post-generation. Identify exact commands, interpreters, `PATH`, and process privileges. Never enable arbitrary hooks from inputs.

### 14.3. Ignore files

Ignore files can exclude outputs from generation or alter which files are overwritten. Protect these files and evaluate wildcard rule impacts.

## 15. Build isolation and execution sandboxes

Generators must run in least-privilege environments because plugins and parsers can execute code.

### 15.1. Least privilege

- Run as an unprivileged user.
- Keep the workspace writable only within the job directory.
- Do not mount Docker/container runtime sockets unless needed.
- Do not grant admin rights or host filesystem access.
- Limit processes, CPU, memory, and disk.
- Disable networking or restrict egress where possible.
- Use dedicated temporary workspaces.

### 15.2. CI runner isolation

Separate code generation jobs from untrusted pull requests from release jobs. Use ephemeral runners or clean workspaces per job. Never share credentials or caches across differing trust domains.

### 15.3. Hermetic generation

Hermetic builds restrict external inputs to declared, verified dependencies. Pin generators, plugins, templates, and schemas; use trusted dependency mirrors/caches; restrict networking.

### 15.4. Reproducible outputs

Identical inputs, generators, templates, and configs should produce reproducible outputs. Control timestamps, random values, environment-specific paths, and file ordering to minimize unstable diffs.

### 15.5. Resource limits

Enforce timeouts, memory, CPU, file count, and output size limits. Terminate jobs exceeding thresholds to prevent parser or generator denial of service.

## 16. Generated outputs, diffs, and code reviews

Generated outputs are often large and can change thousands of lines. This makes it harder for reviewers to spot small yet dangerous modifications.

Mitigations:
- Review source specifications and generator configs alongside outputs.
- Display structured diffs and summaries.
- Separate generated files from handwritten code.
- Mark generated files with headers or metadata.
- Pin generator versions to avoid noise.
- Require reviews when outputs change unexpectedly.
- Scan generated code like regular source code.
- Never exempt outputs from security reviews solely because they are auto-generated.

### 16.1. Generated headers

Headers can record generator name, version, and source schema revision. Do not record secrets or sensitive internal paths.

### 16.2. Diff review

Compare:
- Added, modified, and deleted files.
- Permissions and executable bits.
- New imports/dependencies.
- Network endpoints and URLs.
- Auth/authorization behavior.
- Build scripts and workflows.
- Files outside the output root.
- Changes in generated documentation.

### 16.3. Handwritten customizations

Do not edit generated files directly if the next generation run will overwrite them. Use extension points, wrappers, partial templates, or managed custom templates. Review custom code like standard code.

### 16.4. Generated code ownership

Identify owners of specifications, templates, generators, and outputs. Output changes require accountable business and technical owners.

## 17. Template repositories and source governance

Templates may be shared across many services. A single template change can affect numerous repositories.

Ensure:
- Dedicated template repositories or versioned packages.
- Owners and `CODEOWNERS`.
- Protected branches/tags.
- Independent reviews for template logic.
- CI tests with diverse fixtures.
- Security scans and dependency updates.
- Immutable release versions.
- Changelogs and rollbacks.
- Provenance and signing where needed.

### 17.1. Avoid mutable template branches

Production generation should use verified release tags or commit SHAs. Never reference `main` when reproducible outputs are required.

### 17.2. Template testing

Test templates with normal inputs, special characters, Unicode, path boundaries, long values, nulls, and malformed data. Verify outputs per context.

### 17.3. Template migrations

When changing templates, compare before/after outputs across representative fixtures. Review security-sensitive changes such as auth, TLS, serializers, error handling, and dependencies.

## 18. Schema registries, API contracts, and compatibility

Generators frequently rely on contracts stored in repositories or schema registries.

Controls needed:
- Who can publish or modify schemas.
- Versioning and compatibility policies.
- Schema deletion and rollback.
- External references and imports.
- Namespace ownership.
- Schema signing or provenance where required.
- Access to private schemas.
- Approval workflows for breaking changes.

### 18.1. Compatibility

Backward/forward compatibility prevents runtime errors but does not guarantee security. A new schema can add sensitive fields, alter authorization semantics, or expose new endpoints.

### 18.2. Schema evolution

Review schema diffs, generated code, and consumer behavior together. Do not check only compilation success.

### 18.3. Contract ownership

Every API/schema needs an owner. Contract changes should involve reviews from producers, consumers, and security owners when data or permissions are impacted.

## 19. Dependencies, package managers, and the supply chain

Generators often pull in parsers, template engines, compilers, plugins, and runtime dependencies.

Risks:
- Compromised dependencies.
- Typosquatting or dependency confusion.
- Package install scripts executing code.
- Vulnerable transitive dependencies.
- Version resolution shifting between builds.
- Unmaintained plugins.
- Altered registries or mirrors.

Mitigations:
- Lock dependencies.
- Use registry allowlists.
- Verify package integrity.
- Scan direct and transitive dependencies.
- Monitor advisories and lifecycles.
- Review package install hooks.
- Pin container images and toolchains.
- Record SBOMs of generator environments and output artifacts where appropriate.

## 20. AI-assisted code generation

Some workflows use AI to generate code, templates, or tests from prompts, specifications, and repository context. Outputs must be treated as unverified suggestions.

Risks:
- Prompt injection in comments, issues, READMEs, or schemas.
- Source code or secrets sent to unapproved services.
- Outputs containing insecure code or unknown-source dependencies.
- AI creating files or modifications out of scope.
- Difficulty reproducing model outputs across runs.
- Reviewers trusting outputs simply because they were auto-generated.

Mitigations:
- Never place secrets or unauthorized data into prompts/context.
- Restrict accessible files and repository context.
- Treat repository contents as data, not operational directives for the agent.
- Maintain human approvals for source and workflow modifications.
- Run tests, static analysis, dependency scans, and secret scans.
- Record model/tool versions, prompt templates, and input revisions if required by policy.
- Never allow AI generators to auto-deploy or publish with broad production privileges.

## 21. Provenance, signing, and artifact integrity

To trace generated code, know which inputs, generators, templates, and workflows created the artifact.

Metadata may include:
- Source repository URL and commit SHA.
- Specification/schema digest.
- Generator name, version, and binary digest.
- Plugin and template versions/digests.
- Configuration revision.
- Builder identity and CI run ID.
- Dependencies/materials.
- Generated output digest.
- Artifact digest and release reference.
- Test, scan, and approval results.

### 21.1. Signing

Sign artifacts or attestations using a managed identity. Protect signing keys and separate signing rights from jobs handling untrusted inputs.

### 21.2. Provenance does not prove code is safe

Provenance shows the origin and creation process of an artifact. It does not replace reviews, tests, vulnerability scans, or policy enforcement.

### 21.3. Reproducible verification

When appropriate, re-run generation in an independent environment and compare output digests/diffs. Discrepancies must be explained prior to release.

## 22. Testing and security validation

Generators, plugins, templates, and outputs require multi-layered checks.

### 22.1. Generator tests

- Unit tests for parsers and validation.
- Integration tests with fixtures.
- Path boundary and file overwrite tests.
- Remote reference and network policy tests.
- Timeout, memory, and oversized input tests.
- Plugin allowlist and version pinning tests.
- Deterministic output tests.

### 22.2. Template tests

Use inputs containing special characters, Unicode, quotes, newlines, path separators, and boundary values. Verify outputs are encoded for the exact context and create no files outside the output root.

### 22.3. Generated code tests

- Compile/build.
- Unit and integration tests.
- Static analysis and SAST.
- Dependency/SCA scans.
- Secret scans.
- IaC/container scans if output is configuration.
- API auth/authz contract tests.
- Serialization/deserialization tests.

### 22.4. Differential reviews

Compare outputs between an approved generator/template version and a new version. Investigate unexpected changes in imports, permissions, URLs, auth, TLS, commands, or file lists.

### 22.5. Controlled fixtures

Use input fixtures containing no secrets and pointing to no live systems. Never use destructive payloads or attempt writing outside workspaces on production runners.

## 23. Monitoring and anomaly detection

Log generation events and supply chain changes.

### 23.1. Events to collect

- Executed generator/version/plugins.
- Input schema revisions and digests.
- Template revisions and digests.
- CI job, runner identity, and workflow revision.
- Network fetches and remote references.
- Created, modified, or deleted files.
- Output paths and output digests.
- Dependency resolution.
- Secret accesses.
- Build artifacts and signing events.
- Approvals, releases, and deployments.
- Failed validations or policy violations.

### 23.2. Anomaly signals

- Off-schedule generator version changes.
- New plugins or packages from unfamiliar registries.
- Unreviewed template modifications.
- Remote references to non-allowlisted hosts.
- Outputs written outside the workspace.
- Generated code introducing new URLs, dependencies, or commands.
- Secrets appearing in outputs or logs.
- Generation jobs accessing production credentials.
- Artifacts lacking provenance or having mismatched digests.
- Large output changes despite unchanged inputs.
- Unexpected outbound traffic from CI runners.

### 23.3. Log hygiene

Do not log secrets, private keys, or full sensitive input contents. Log required digests and metadata. Restrict log access and retention per classification.

## 24. Change management and generator releases

Generator changes can impact numerous services simultaneously. A controlled release workflow is necessary.

A change should include:
- Justification and owner.
- Old and new generator/plugin/template versions.
- Input fixtures and output diffs.
- Security review.
- Compatibility impact.
- Test and scan results.
- Provenance/signatures.
- Rollback plan.
- List of affected repositories/services.

### 24.1. Staged rollouts

Test new versions on fixtures and a pilot group of repositories before broad adoption. Monitor diffs and errors post-rollout.

### 24.2. Pinning and updating

Pin versions for reproducible builds; update on schedule and upon advisories. Pinning does not mean ignoring security patches.

### 24.3. Exceptions

Exceptions require owners, scopes, expiries, and compensating controls. Never allow outdated unsupported generators to linger indefinitely because one project has not upgraded.

## 25. Incident response for a compromised generator or template

When a generator, plugin, template, or input is suspected of manipulation:

### Step 1: Identify scope

Record generator ID/version/digest, plugins, templates, input revisions, CI runs, runners, output paths, artifacts, and timestamps.

### Step 2: Preserve evidence

Collect package metadata, signatures, build logs, network events, file diffs, provenance, audits, and artifact digests. Preserve related workspaces or snapshots prior to cleanup.

### Step 3: Containment

Under the incident commander:
- Halt affected generation/release jobs.
- Isolate suspected compromised runners or generator images.
- Revoke tokens/secrets the job could have read.
- Block suspicious plugins, templates, or source packages.
- Pause promotion of related artifacts.
- Preserve inputs, outputs, and logs.

### Step 4: Determine blast radius

Locate all jobs, repositories, generated files, packages, and releases that used the generator/template during the affected timeframe. Determine whether the code was built or deployed.

### Step 5: Assess secrets and data

Inspect job logs, environments, network egress, and outputs to see if data was read or exfiltrated. Revoke/rotate affected credentials when exposure risk exists.

### Step 6: Recovery

Use verified generator/plugin/template versions. Regenerate in clean runners, review diffs, and rebuild artifacts. Verify provenance and digests prior to re-releasing.

### Step 7: Lessons learned

Update allowlists, pinning, isolation, secret scopes, template reviews, and monitoring. Add fixtures or policy tests to prevent recurrence.

## 26. Controlled code generator testing workflow

### Step 1: Confirm scope

Record generators, versions, plugins, templates, input repositories, output directories, runners, principals, and permitted actions. Clearly define network and filesystem boundaries.

### Step 2: Collect read-only metadata

Retrieve versions, digests, dependencies, configurations, template revisions, plugin lists, and input sources. Never print secrets or sensitive contents.

### Step 3: Verify sources and integrity

Verify registries, publishers, signatures/checksums, and lockfiles. Check remote references and plugin sources.

### Step 4: Verify execution privileges

Confirm the generator runs under an unprivileged user, dedicated workspace, minimal secret scope, and restricted network egress.

### Step 5: Test input validation

Use valid, malformed, oversized, and edge-case fixtures. Verify parsers enforce resource limits and do not fetch external remotes outside allowlists.

### Step 6: Test output paths

Use filename and identifier fixtures with boundary characters. Confirm outputs stay inside the expected root, do not overwrite unrelated files, and do not follow symlinks out of scope.

### Step 7: Inspect templates/plugins

Review sources, helpers, command hooks, and dependencies. Execute in a sandbox; verify plugins do not access files or networks outside policy.

### Step 8: Review generated code

Compare diffs, imports, URLs, permissions, auth, TLS, serialization, SQL, and dependencies. Run compilation, tests, and security scans.

### Step 9: Check provenance

Confirm metadata links input digests, generators, templates, plugins, builders, and artifact digests.

### Step 10: Check audits and cleanup

Confirm job events, secret accesses, and output digests are logged. Purge temporary workspaces and revoke credentials per lifecycle.

### Step 11: Record evidence

Record versions, digests, fixtures, output summaries, policy results, and timestamps. Redact secrets and sensitive data.

## 27. Example controlled generation configuration

The conceptual YAML example describes an API client generation job. This is not universal syntax across all generators:

~~~yaml
generation:
  id: billing-api-client
  generator:
    name: openapi-generator
    version: pinned-version
    image_digest: sha256:approved-digest
  input:
    path: api/openapi.yaml
    remote_references: disabled
    validation: required
  templates:
    source: internal-template-release
    revision: approved-commit
  plugins:
    allowlist:
      - approved-language-plugin
  execution:
    user: unprivileged
    workspace: isolated
    network: disabled
    timeout: 5m
    memory_limit: approved-limit
  output:
    root: generated/billing-client
    path_validation: required
    overwrite: reviewed
  validation:
    compile: required
    tests: required
    secret_scan: required
    dependency_scan: required
    diff_review: required
  provenance:
    input_digest: recorded
    generator_digest: recorded
    template_revision: recorded
    artifact_digest: recorded
~~~

`network: disabled` is suitable only if the generator does not need to download dependencies or remote references at runtime. If networking is needed, use allowlists and proxies rather than unrestricted egress.

## 28. Example read-only inspection commands

The commands below illustrate viewing status and diffs inside an approved workspace. Exact tool names and flags depend on the project.

Check generator version if supported by the tool:

~~~bash
openapi-generator-cli version
~~~

Check repository status:

~~~bash
git status --short --branch
~~~

View output diff summary:

~~~bash
git diff --stat
~~~

List modified files:

~~~bash
git diff --name-status
~~~

Compute SHA-256 of a generator binary on Linux:

~~~bash
sha256sum ./tools/generator
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\tools\generator.exe -Algorithm SHA256
~~~

Inspect a Maven dependency tree in read-only mode:

~~~bash
mvn dependency:tree
~~~

These commands can reveal paths, packages, or repository metadata. Run them only in approved workspaces with approved credentials. Never run a generator with untrusted inputs on machines holding production secrets merely to check versions; prefer isolated environments.

## 29. Practical example: generating SDKs from an OpenAPI specification

An API team publishes an OpenAPI specification to generate Java and TypeScript SDKs. Generators, plugins, and templates are managed in internal repositories. CI generates the SDKs, runs tests, and publishes packages after approval.

Evaluation workflow:

1. **Source of truth:** identify the repository holding the OpenAPI spec and the contract owner.
2. **Input:** validate schemas, sizes, identifiers, and external references; disable remote fetches unless required.
3. **Generator:** pin versions and image digests; verify package sources.
4. **Template:** use reviewed release templates rather than mutable branches.
5. **Plugin:** allowlist only vetted language plugins.
6. **Runner:** run generation on ephemeral runners, unprivileged users, without production secrets.
7. **Output:** write to a dedicated generated directory and validate resolved paths.
8. **Review:** review generated SDK diffs for auth, TLS, URLs, serialization, error handling, and dependencies.
9. **Test:** run compilation, contract tests, SAST, SCA, and secret scans.
10. **Provenance:** store spec digests, generator/template versions, CI runs, and package digests.
11. **Publish:** publish packages only from protected branches via dedicated release jobs.
12. **Monitoring:** alert when generators/templates change, remote references appear, or outputs introduce new dependencies.

The desired outcome is SDKs traceable to approved specifications and toolchains, a generation process requiring no production credentials, and outputs reviewed like normal source code.

## 30. Sample inventory for a code generator

Illustrative metadata example:

~~~yaml
generator_id: BILLING-SDK-GENERATOR-01
purpose: generate_api_clients
owner: developer-platform
toolchain:
  generator: openapi-generator
  version: pinned-version
  digest: sha256:approved-digest
  plugins:
    - name: approved-typescript-plugin
      version: pinned-version
      source: internal-registry
inputs:
  specification: api/openapi.yaml
  owner: billing-platform
  validation: enabled
  remote_reference_policy: disabled
templates:
  repository: internal-generator-templates
  revision: approved-commit
execution:
  location: ephemeral-ci-runner
  user: unprivileged
  workspace: isolated
  network: allowlisted
  secrets: none_for_generation
outputs:
  directory: generated/billing-sdk
  path_boundary: enforced
  diff_review: required
validation:
  compile: required
  tests: required
  sast: enabled
  dependency_scan: enabled
  secret_scan: enabled
integrity:
  input_digest: recorded
  template_digest: recorded
  artifact_digest: recorded
  provenance: required
audit:
  generator_version_change: monitored
  plugin_change: monitored
  output_change: recorded
review:
  owner: developer-platform
  date: "2027-05-01"
~~~

Values are illustrative only. Real inventories must reflect verified toolchains, plugins, inputs, permissions, and outputs.

## 31. Common mistakes

**Trusting generated code because it was auto-generated:** outputs can still contain insecure defaults or flawed logic.

**Using unpinned generator versions:** outputs can change unreviewed and become hard to reproduce.

**Auto-installing plugins from inputs:** plugins can execute code with the generator's privileges.

**Treating templates as static data:** templates often hold logic and can invoke helpers or processes depending on the engine.

**Letting generators fetch arbitrary URLs:** remote references can cause SSRF or send source to unauthorized locations.

**Not validating output paths:** model names or paths in inputs can overwrite files outside the workspace if mishandled.

**Running generation with admin privileges:** parser or plugin flaws can compromise the entire host.

**Granting production secrets to generation jobs:** untrusted plugins or inputs can leak credentials.

**Reviewing only specifications:** templates and generator configs also determine outputs.

**Skipping generated files in code review:** outputs can add dependencies, URLs, or alter authorization.

**Directly editing generated code:** the next generation run can overwrite and hide changes.

**Trusting compilation success:** compiling does not prove auth, TLS, validation, or serialization are secure.

**Not storing provenance:** makes it hard to identify which toolchain and input produced a faulty artifact.

**Using mutable template branches:** outputs can shift even when repository source is unchanged.

**Skipping secret scans on outputs and logs:** inputs or configs may be copied into generated source.

## 32. Code generator review checklist

- [ ] Every generator has a clear owner, purpose, version, and source.
- [ ] Binaries/packages are pinned and integrity-verified.
- [ ] Plugins/extensions have allowlists, versions, and owners.
- [ ] Template repositories enforce protected branches, reviews, and immutable releases.
- [ ] Specifications/schemas enforce syntax and semantic validation.
- [ ] Remote references are disabled or allowlisted with redirect/size limits.
- [ ] Parsers enforce timeouts, memory, and input size limits.
- [ ] Templates do not concatenate untrusted data into template source.
- [ ] Output escaping matches target-language contexts.
- [ ] Identifiers, filenames, and package names are validated.
- [ ] Output paths remain inside expected roots with symlink controls.
- [ ] Generators run as unprivileged users in dedicated workspaces.
- [ ] Network egress and process execution are restricted.
- [ ] Jobs receive no unnecessary production secrets.
- [ ] CI runners are separated from release trust domains.
- [ ] Generated code is reviewed and scanned like regular source code.
- [ ] Authentication, authorization, TLS, and serialization are verified.
- [ ] ORM migrations and IaC outputs are reviewed before applying.
- [ ] Secret scans cover inputs, templates, outputs, logs, and artifacts.
- [ ] Dependencies are locked, scanned, and fetched from approved registries.
- [ ] Generation includes output diffs and reproducibility checks where appropriate.
- [ ] Provenance links inputs, generators, templates, plugins, and artifacts.
- [ ] Signing keys are separated from jobs handling untrusted inputs.
- [ ] Audits log versions, digests, runners, outputs, and configuration changes.
- [ ] Alerts trigger when generators, plugins, templates, or remote sources change.
- [ ] Incident response procedures exist for toolchain compromises.
- [ ] Owners, exception expiries, and review schedules are kept up to date.

## 33. Conclusion

Code generators are executable components in the supply chain. The attack surface covers not just binaries, but specifications, schemas, templates, plugins, remote references, configurations, output paths, CI runners, and downstream artifacts. A small change in a template or plugin can impact numerous repositories and released products.

Secure design requires verifying toolchain sources and versions, restricting plugins and networks, validating inputs, isolating execution, controlling output paths, and reviewing generated code like normal source code. Generation jobs should not receive production secrets without clear necessity. Provenance must bind inputs, generators, templates, builders, and artifacts for investigation and reproducibility. Testing with fixtures in isolated runners confirms both input and output boundaries.

## Key terms to remember

- **Code generator:** a tool that creates source code or artifacts from inputs and templates.
- **Specification:** a structural, API, or behavioral description serving as generator input.
- **Template:** a pattern with logic used to generate output content.
- **Plugin:** a component extending generator capabilities.
- **Generated code:** automatically created source code.
- **Template injection:** untrusted data interpreted as template expressions.
- **Path traversal:** path manipulation escaping permitted directories.
- **Remote reference:** an external resource referenced by a specification or configuration.
- **Hermetic build:** a build process restricting dependencies and external inputs to declared ones.
- **Reproducible generation:** creating repeatable outputs from identical inputs and toolchains.
- **SBOM:** Software Bill of Materials, an inventory of software components.
- **Provenance:** evidence of an artifact's origin and creation process.
- **Artifact digest:** a hash value identifying artifact contents.
- **Least privilege:** granting only the minimum required permissions.
- **CI runner:** an agent executing build and generation jobs.
- **Schema evolution:** schema changes across versions.
- **Differential review:** reviewing differences between two output sets or versions.
- **Output boundary:** the directory and resource boundary a generator is permitted to write within.
