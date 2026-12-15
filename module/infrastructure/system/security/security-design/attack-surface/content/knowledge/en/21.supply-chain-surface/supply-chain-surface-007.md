# Generated code: inventorying and securing the automatically generated code attack surface

**Generated code** is source code or an artifact created automatically from an input, rule, template, schema, model, or tool. Code generation sources can include OpenAPI/Swagger, Protocol Buffers, GraphQL schemas, ORM models, parser generators, compilers, transpilers, scaffolding tools, IaC generators, low-code platforms, or AI coding assistants. Generated code may be committed into a repository, produced during a build, downloaded from a package, or generated directly in a deployment environment.

In supply chain attack surface management, the **generated code surface** encompasses input sources, generators, templates, plugins, dependencies, AI models or services, generation configurations, outputs, review workflows, build runners, artifacts, and runtimes consuming the output. A change to a schema or template can generate hundreds of files; a compromised generator can inject malicious code into many repositories without editing individual files. AI-generated code can also contain vulnerabilities, inappropriate dependencies, or behaviors absent from the original requirements.

Automatically generated code must not be assumed trustworthy simply because it was produced by a compiler, popular generator, or AI assistant. Tools merely execute the logic of their specific version, template, model, and input; outputs still require review and testing just like human-written code. It must be traceable who requested generation, which source was used, which generator/model version and configuration ran, which outputs were accepted, and which artifacts were released.

## 1. Generated code in the supply chain attack surface

Generated code reduces repetitive work, synchronizes contracts across components, and accelerates development. However, it introduces an intermediate layer between design intent and executable code. Insecure flaws or modifications in a generator, template, schema, or prompt can be replicated across numerous services.

Common sources of generated code:

- **API/client generation:** generating server stubs, client SDKs, serializers, and models from OpenAPI, AsyncAPI, or GraphQL schemas.
- **RPC/message generation:** generating code from Protocol Buffers, Avro, Thrift, or event schemas.
- **ORM/database generation:** generating entities, queries, migrations, or repositories from database schemas/models.
- **Parser/compiler/transpiler:** generating parsers, lexers, bytecode, or target code from a source language.
- **Scaffolding/templates:** generating projects, controllers, routes, authentication boilerplate, workflows, and directory structures.
- **Infrastructure generation:** generating Terraform, Kubernetes manifests, Helm charts, policies, or cloud templates.
- **Low-code/no-code export:** exporting code or workflows from platform-configured models.
- **AI-assisted generation:** generating or modifying code using LLMs, coding agents, IDE assistants, or automated services.

Generated code can affect authentication, authorization, serialization, input validation, database access, network routing, secret handling, and logging. For instance, an OpenAPI generator may create endpoint stubs without implementing object-level authorization; an ORM generator may create convenient queries without enforcing tenant filters; AI may suggest non-existent packages or APIs.

### 1.1. Distinguishing generators, inputs, and outputs

| Component | Examples | Risks to control |
|---|---|---|
| Source specification | OpenAPI, schemas, models, IDL, database metadata | Flawed inputs, missing constraints, or unauthorized edits |
| Generator | Compilers, SDK generators, ORM tools, AI services | Compromised tools, version drift, non-deterministic behavior |
| Template/plugin | Mustache, Jinja, custom generator plugins | Template injection, insecure code, malicious dependencies |
| Configuration | Flags, options, mappings, prompts, context | Enabling dangerous modes or expanding output unexpectedly |
| Generated source | Clients, server stubs, models, manifests, scripts | Replicated vulnerabilities or difficult reviews |
| Build dependencies | Runtime libraries, generator runtimes, packages | Dependency confusion, CVEs, typosquatting |
| Consumer | Applications, pipelines, infrastructure controllers | Over-trusted outputs or misuse in wrong contexts |
| Provenance | Tool version, input digest, output digest, actor | Inability to trace origin and creation process |

### 1.2. Generated code is not equivalent to verified code

A generator can guarantee that outputs conform to a given structure or schema, yet that does not prove the structure is secure. A valid schema may omit authorization rules; compilable output can still have SQL injection; AI-generated code can pass unit tests while mishandling boundary conditions. Business correctness, security invariants, and provenance must all be verified.

## 2. Architecture and trust boundaries of the code generation process

A reference workflow begins from a reviewed requirement or specification, executes the generator in a controlled environment, produces output, inspects diffs, runs security checks, and integrates the code into a repository or build artifact. When using AI, prompts, context, model/tool versions, and permissions granted to the coding agent are also inputs that must be recorded.

```mermaid
flowchart LR
    A[Requirement / schema / model] --> B[Review and version input]
    B --> C[Generator / template / AI tool]
    C --> D[Isolated generation environment]
    D --> E[Generated source and metadata]
    E --> F[Diff and human review]
    F --> G[Tests and security checks]
    G --> H[Approved source revision]
    H --> I[Build and artifact provenance]
    I --> J[Release and runtime]
    C --> K[Tool / model / dependency inventory]
    D --> L[Logs and generation evidence]
    E --> L
```

Critical trust boundaries:

- From external requirements/specifications to approved input sources.
- From repositories/templates to executing generators and plugins.
- From prompts/contexts/retrieval data to AI models or coding agents.
- From the generation environment to repositories or artifact registries.
- From unreviewed outputs to merged code.
- From generated source to build artifacts and runtime.
- From third-party AI/generator services to internal data transmitted externally.

Never give generators arbitrary write permissions to production repositories, access to all secrets, or direct deployment rights. Separate permissions to read inputs, generate outputs, commit, approve, and release. If an AI tool has terminal, browser, or multi-file edit capabilities, restrict workspace and tool permissions to the task.

## 3. Inventorying the generated code surface

The inventory must cover tools used manually in IDEs as well as generators running automatically in CI/CD. A single generator may be used by multiple teams; an output file may be regenerated from multiple sources. Document source-to-output relationships so impact scope can be determined during generator advisories or changes.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Identity | Generation ID, project, service, repository | Which code generation process is used? |
| Owner | Team, code owner, approver, contact | Who is accountable for outputs? |
| Input | Schema/model/prompt/template paths and revisions | From which sources is code generated? |
| Generator | Name, version, digest, source, publisher | Which tool performs generation? |
| Plugin/template | ID, version, digest, maintainer | Which extensions are loaded? |
| AI metadata | Provider/model/version, mode, prompt/context reference | Is AI used and what data is sent? |
| Configuration | Options, flags, environment, locale | How is the generator configured? |
| Output | Paths, language, generated marker, digest | Which files are created or modified? |
| Dependencies | Runtime, SDKs, transitive packages | Which components does the output depend on? |
| Permissions | Filesystem, network, secrets, API/tool access | What can the generator access? |
| Review | Reviewer, policy, diff, exceptions | How are outputs inspected? |
| Tests | Unit, integration, SAST, SCA, IaC checks | Which checks apply to outputs? |
| Provenance | Input/tool/output digests, build ID, actor | Can it be reproduced and traced? |
| Lifecycle | Active, deprecated, upgrade, expiry | Are the generator/outputs still supported? |

### 3.1. Discovery sources

Combine repository searches, generated-file headers, build scripts, package manifests, lockfiles, IDE extension inventories, CI workflows, template repositories, API/schema registries, AI tool policies, artifact metadata, and software bills of materials. Reconcile generators declared in documentation with actual commands in scripts, pipelines, and developer workstations.

Do not look only for directories named `generated`. Outputs may be written directly into `src`, `client`, `sdk`, `models`, `migrations`, `infra`, or build packages. Also discover temporary code generated in build containers, code created during package installation, and code loaded dynamically at runtime.

## 4. Securing input sources: schemas, models, and specifications

Inputs dictate the structure and much of the behavior generated by the tool. A schema may be syntactically valid yet lack security constraints or describe overly broad permissions. Version inputs, review changes, and define who may update sources.

Controls:

- Store specifications/schemas/models in access-controlled repositories or registries.
- Protect branches, tags, versions, and approvals for inputs used to generate production code.
- Verify sources and revisions of schemas supplied by partners or external systems.
- Define required fields, types, lengths, enums, ranges, and compatibility.
- Clearly describe authentication, authorization, tenant boundaries, and data classifications in contracts where appropriate.
- Never take arbitrary schema URLs from requests for generators to fetch automatically.
- Pin schema registry versions or digests; avoid mutable aliases without recording revisions.
- Document migrations and breaking changes.
- Review input diffs alongside output diffs; a minor change can affect numerous files.

### 4.1. OpenAPI, GraphQL, and RPC schemas

API specifications can describe endpoints, requests/responses, and security schemes, yet do not prove the implementation enforces full policies. Verify that sensitive operations have appropriate security requirements, and object ownership and tenant scope are enforced on the backend. Generated clients must not be treated as authorization layers; generated server stubs must connect to actual middleware/policies.

### 4.2. Database models and ORM schemas

Models generating entities may contain sensitive fields, relationships, and defaults. Review which fields are bound from requests, which are server-managed only, unique constraints, tenant keys, indexes, and migrations. Never map all inputs onto sensitive entities or allow generated CRUD endpoints to access every record.

### 4.3. IaC and deployment models

Models generating Terraform/Kubernetes/cloud templates can expose public endpoints, create IAM wildcards, or disable encryption if defaults are insecure. Use policy-as-code, secure baselines, and review diffs on actual generated resources; do not check only whether templates compile.

## 5. Securing generators, templates, and plugins

Generators are part of the toolchain capable of executing code or loading plugins. If a binary, package, template, or extension is compromised, outputs can be tampered with at scale.

Required controls:

- Obtain generators from official sources or controlled internal registries.
- Pin versions and digests; verify signatures/provenance when available.
- Lock generator and plugin dependencies.
- Review templates, custom extensions, and post-processing scripts like executable code.
- Restrict publish and edit permissions for packages/templates.
- Never fetch templates or plugins from mutable URLs in production pipelines.
- Scan dependencies, licenses, and advisories.
- Run generators inside isolated runners/containers without default admin privileges.
- Restrict filesystem writes to the output directory and limit network egress.
- Log generator versions, digests, and parameters.

### 5.1. Template injection and code execution

Template engines may support expressions, includes, or helper functions. If a template or data passed into the engine can evaluate expressions, untrusted input can cause file reads, process execution, or environment variable access depending on the engine. Use sandbox modes, disable unnecessary helpers, prohibit templates from running arbitrary shells, and validate input variables. Externally provided templates must be reviewed before execution.

### 5.2. Generator plugins and post-processing

Plugins can modify outputs after the primary generator runs. Inventory plugin hooks, formatters, linter autofixes, code transformers, and post-processing scripts. Diffs must cover the final end state, not solely the direct output of the generator. Prevent post-processing scripts from reading secrets or writing outside the workspace unless necessary.

## 6. AI-assisted generated code

AI coding tools can generate functions, tests, migrations, API clients, IaC, documentation, or edit multiple files. Output code may look plausible yet misuse APIs, omit permission checks, handle errors inadequately, or add non-existent dependencies. Models can generate outdated examples, hallucinate packages/APIs, or copy patterns unsuitable for current framework versions.

AI-generated code must be treated like contributions from an unverified external source. Necessary steps:

- Identify providers, models/versions, IDE extensions or coding agents, and usage policies.
- Record prompts/context appropriately while avoiding storing unnecessary secrets or personal data.
- Inspect context sources: repositories, issues, documentation, package metadata, and retrieved content.
- Review every created/modified file, including tests, configs, workflows, and dependency manifests.
- Verify APIs, packages, versions, and commands against trusted documentation/registries.
- Verify authentication, authorization, validation, error handling, and secret handling.
- Run tests and security checks in an isolated environment.
- Never allow outputs to auto-merge or auto-deploy simply because a model reports high confidence.
- Record the human accountable for final approval and commits.

### 6.1. Prompts and context as manipulable inputs

Coding agents can read READMEs, issues, code comments, test fixtures, documentation, or dependency files. Contents in those sources may contain instructions misleading the agent or requesting data disclosure. Treat repository content and external documentation as data to analyze, not policy authorized to override organizational directives. Restrict tool permissions, network, filesystem, and secret access; require human reviewers to check shell commands, modified files, and used data sources.

### 6.2. Do not arbitrarily send sensitive data to AI services

Before using external AI services, determine what data is transmitted, retention/training policies, processing regions, subprocessors, and access controls. Never place credentials, private keys, customer data, or restricted source code into prompts unless permitted by the organization. Redaction or synthetic fixtures reduce exposed data; do not treat renaming variables as complete anonymization.

### 6.3. Verifying AI-suggested dependencies

Models can suggest non-existent packages or packages named similarly to popular libraries. Before adding dependencies, verify exact names, publishers, registries, versions, repositories, licenses, release histories, and advisories. Prefer organization-approved libraries; never run package installation commands solely because an AI response suggested them.

## 7. Privileges of the generation environment

A generator only needs to read inputs and write outputs into its assigned workspace. Privileges exceeding this scope increase impact if the tool or template is compromised.

Principles:

- Use a dedicated identity for generation jobs.
- Mount only the required repository/workspace and output directory.
- Do not grant production secrets or cloud admin credentials to generators.
- Block network egress by default; open necessary destinations via allowlists.
- Prevent generators from writing to protected branches or publishing production artifacts directly.
- Enforce CPU, RAM, disk, process, timeout, and output size limits.
- Purge temporary files, credential caches, and workspaces after jobs per policy.
- Separate runners executing untrusted templates from runners signing/publishing artifacts.
- Log actor, request ID, tool version, and granted permissions.

For AI agents with terminal or file-edit capabilities, restrict workspaces and command allowlists where supported by the platform. All changes must be reviewed by diff; never allow agents to expand their own privileges or grant themselves secrets.

## 8. Output review and generated-file governance

Generated files are often marked with headers such as "Code generated; DO NOT EDIT". Headers aid identification but are not proof of provenance. Identify generation sources, regeneration commands, and how changes are reviewed.

Recommended practices:

- Mark generated files and record generator/version or spec source where appropriate.
- Store standard generation commands or scripts in the repository.
- Review output diffs alongside input/template diffs.
- Never skip reviewing all generated code simply because it was automatically generated.
- For large outputs, use summary/diff tooling while still inspecting security-sensitive changes.
- Verify generated code contains no secrets, debug endpoints, insecure defaults, or broad permissions.
- Check newly added files, deleted files, permissions, executable bits, and unusual paths.
- Ensure regenerated outputs are comparable against committed versions.
- Separate generated code from handwritten code to reduce the risk of overwriting human-maintained logic.

### 8.1. Do not edit outputs directly if they will be overwritten

If generated files need changes, prefer updating source schemas, templates, generator options, or upstream generators and regenerating. If custom patches must be maintained, document patches, owners, and automated application methods; verify patches remain valid after each generator upgrade. Avoid directly editing outputs without updating sources, as the next generation run may erase security controls.

### 8.2. Checking differences between generation runs

Run the generator twice with identical inputs/toolchains under deterministic conditions to detect unstable outputs. If outputs vary due to timestamps, random IDs, or environments, identify which fields are permitted to vary and normalize the remainder. Unexpected diffs must be reviewed before merging.

## 9. Common vulnerabilities in generated code

Generated code can replicate flaws from templates or schemas across numerous endpoints/services. A flaw in a generator carries broader impact than a flaw in a single manual file.

| Flaw category | Manifestation in output | Controls |
|---|---|---|
| Missing authorization | Routes/stubs lack role, tenant, or ownership checks | Backend policies, object-level authorization, and negative tests |
| Insecure deserialization | Parsers trust types/classes from inputs | Safe parsers, type allowlists, and schema validation |
| Injection | Queries/commands/paths concatenated from inputs | Parameterized queries, structured APIs, and path validation |
| Unsafe defaults | TLS verification disabled, debug enabled, broad CORS | Secure baselines and policy checks |
| Secret exposure | Tokens/passwords in generated configs/samples | Secret scanning and secret references |
| Over-permission | Wildcard IAM/RBAC or admin rights | Least privilege and IaC policy-as-code |
| Weak randomness/crypto | Inappropriate PRNGs or legacy algorithms | Standard crypto libraries and security-sensitive code reviews |
| Error leakage | Stack traces or sensitive data in responses/logs | Standardized error handling and redaction |
| Resource exhaustion | Missing payload/depth/recursion limits | Size, timeout, rate, and complexity limits |
| Tenant confusion | Queries missing tenant predicates | Server-side tenant context and database policies |
| Dependency risk | Unneeded or insecure packages added | SCA, allowlists, and lockfiles |
| Unsafe file/path handling | Filenames/paths controlled by input | Server-generated IDs, normalization, and containment |

## 10. Controlling generated API/client/server code

Generated API clients typically handle serialization, retries, authentication headers, and endpoints. Generated server stubs typically provide route/controller skeletons while leaving business logic and authorization empty.

When reviewing:

- Verify clients do not transmit tokens to endpoints outside allowlists.
- Do not log `Authorization` headers, cookies, or sensitive request bodies.
- Verify TLS certificate/hostname validation is enabled.
- Verify redirect handling does not forward credentials to different hosts.
- Configure timeouts, retries, backoff, and response size limits.
- Inspect serializers/deserializers, enums, unknown fields, and polymorphic types.
- Verify server routes enforce authentication middleware and real authorization policies.
- Do not rely on annotations/schemas instead of runtime enforcement.
- Check CORS, content types, request sizes, and rate limits.
- Ensure errors do not return stack traces or internal topology.

### 10.1. Generated CRUD endpoints

CRUD generators can rapidly scaffold list/get/create/update/delete operations but frequently omit object-level permission checks. Verify callers act only on permitted records, sensitive fields cannot be mass-assigned, tenant predicates apply to both lists and lookups, and deletes/updates are audited. Prevent auto-generated routes from becoming public merely because the schema declares an operation.

### 10.2. Generated client credential handling

Never embed fixed API keys into generated SDK code. Clients should receive tokens from the calling application via appropriate mechanisms. Generated samples should use safe placeholders and instructions to fetch secrets from secret managers/safe environments; never put real credentials into examples or test fixtures.

## 11. Controlling generated ORM, database, and migration code

ORM generators can create models, query helpers, repositories, and migrations. Outputs must be reviewed because they act directly on data.

Checkpoints:

- Queries use parameter binding; never concatenate inputs into SQL.
- Tenant filters and ownership checks are enforced at server/database layers.
- Updatable fields are allowlisted; prevent mass assignment.
- Models do not expose password hashes, tokens, or internal fields during serialization.
- Migrations have backup/recovery, timeouts, lock assessments, and compatibility plans.
- Indexes/constraints protect uniqueness and business integrity.
- Migration database credentials are separated from runtime accounts.
- Generated queries do not grant broad rights or query across all tenants unintentionally.
- Test boundary data, nulls, duplicates, concurrent updates, and rollbacks.

Generated migrations must not automatically execute in production merely because the generator succeeded. Review plans, assess data impact, and approve through change management.

## 12. Generated infrastructure and deployment manifests

Code generators can produce Terraform, CloudFormation, Kubernetes manifests, Helm charts, policies, or pipeline YAML. An insecure default can be propagated across multiple environments.

Review attributes:

- Public exposure, ingress/egress, and network segmentation.
- IAM roles, Kubernetes RBAC, service accounts, and workload identities.
- Encryption at rest/in transit and key references.
- Storage bucket/container ACLs, public access, and retention.
- Container security contexts, privileged mode, `hostPath`, and capabilities.
- Resource requests/limits, autoscaling, and quotas.
- Auditing/logging, monitoring, and alerts.
- Secret references instead of plaintext values.
- Image/package pinning by digest or immutable version.
- Policy-as-code and drift between generated templates and runtime.

Do not merely check whether YAML files are valid. Render Helm/templates, generate plans or diffs of intended resources, run policy checks, and review actual resource changes before applying. For generated IAM policies, evaluate actions/resources/conditions rather than accepting generator defaults with wildcards.

## 13. Dependencies and licenses of generated code

Generators can add runtime dependencies or copy code/template snippets into outputs. Some generated SDKs pull in HTTP, serialization, crypto, or annotation libraries. Inspect direct and transitive dependencies, package sources, and licenses.

Controls:

- Record generator-added dependencies in manifests/lockfiles.
- Verify package names, publishers, versions, registries, and repositories.
- Run SCA scans and monitor CVEs/advisories post-merge.
- Use lockfiles and approved registry sources.
- Evaluate unmaintained packages or unusual releases.
- Check licenses of templates, snippets, model outputs, and generated runtime libraries.
- Store SBOMs of final artifacts, including generated/packaged dependencies.
- Maintain processes to upgrade and remove unused dependencies.

AI-generated snippets may resemble code or templates carrying specific licenses. Do not assume AI outputs carry no license obligations; apply organizational policies for reviewing sources, licenses, and attribution. For distributed products, identify who is legally and technically accountable for accepted code.

## 14. Reproducibility, provenance, and attestations

Provenance records the origin and creation process of outputs. For generated code, useful evidence includes input revision/digest, generator/tool version/digest, template/plugin revision, options, environment, actor, output digest, and timestamp. With AI, it may also require provider/model/version, prompt/context references, or generation session IDs per privacy policy.

A generation record should answer:

- Who requested generation and which repository/project was used?
- Which input schema/model/template revision was read?
- Which generator and dependency versions ran?
- Did the tool have network or secret access?
- Which output files were created, modified, or deleted?
- What is the output digest and diff compared to the prior version?
- Who reviewed/approved and which tests ran?
- Which final artifacts include the output?

### 14.1. Deterministic generation

Deterministic generation produces identical outputs when inputs, toolchains, and configs match under defined conditions. This aids review and detects unexpected changes. If a generator is non-deterministic, document causes and required metadata; do not assume reproducibility solely because the command was saved.

### 14.2. Signing and verifying generation artifacts

Manifests or attestations containing digests of inputs/tools/outputs can be signed. Signatures are meaningful only when signing identities are protected and verifiers enforce proper trust policies. Never let generators directly access exportable production signing keys; use a signing service/KMS with separate policies after review steps.

## 15. Testing and security gates for generated code

Generated code must be tested like normal code, plus checks for consistency between inputs and outputs. Never simply run a generator and merge all results.

A validation pipeline can include:

1. Validate schema/specification and compatibility.
2. Verify generator, template, and dependency versions.
3. Generate code in an isolated runner with least privilege.
4. Inspect generated diffs, file paths, and manifest/permission changes.
5. Run formatters, compilers, type checkers, and unit tests.
6. Run integration/contract tests between clients and servers.
7. Run SAST, SCA, secret scanning, and IaC/container scanning depending on output type.
8. Verify authorization, tenant isolation, input validation, and error handling.
9. Check licenses/provenance and generate SBOMs/attestations.
10. Manually review security-sensitive changes.
11. Bind results to commit/output digests and require approvals per policy.

### 15.1. Testing templates and generators

Testing a sample output is insufficient if the generator supports multiple options. Test templates/generators with normal fixtures, boundary cases, missing fields, special characters, old/new schema versions, and security-sensitive configurations. Verify outputs do not include dangerous code paths when options are disabled.

### 15.2. Golden tests and snapshot diffs

Golden tests store expected outputs for fixed inputs. When upgrading generators, diffs reveal behavioral changes. Snapshot tests must be updated with review; never automatically accept new snapshots merely to make tests pass. Focus on changes in authentication, serialization, queries, permissions, networking, and secret handling.

### 15.3. Property-based and fuzz testing

For parsers, serializers, schema validators, or generated protocol code, property-based/fuzz tests can uncover inputs causing crashes, parse differentials, or resource exhaustion. Run in environments with CPU/RAM/time limits using appropriate corpora; never place broadly privileged fuzz jobs on production deployment runners.

## 16. Reviews and exception management

Reviewing generated code requires reviewers who understand domain and security impacts. Reviewers need not read every identical boilerplate line, yet must inspect actual changes, generator behavior, security invariants, and sensitive areas.

Reviews must confirm:

- Inputs and generator revisions match approved sources.
- Outputs contain no unexpected files, secrets, debug endpoints, or unintended dependencies.
- Authentication/authorization and tenant boundaries are enforced.
- Serialization, queries, paths, and commands handle inputs safely.
- TLS, timeouts, retries, rate limits, and resource bounds are sound.
- IaC/manifests do not open permissions or public exposure beyond requirements.
- Tests and scans apply to the exact output digest.
- Generated markers and regeneration commands are accurate.
- Custom patches have owners and re-application procedures post-upgrade.

When full output cannot be reviewed line-by-line due to scale, use diff summaries, rule-based checks, and strategic sampling, while ensuring security-sensitive files are fully verified. Exceptions must specify files/fields, reasons, owners, risks, compensating controls, and expirations; never grant permanent exceptions for unowned outputs.

## 17. Logging, monitoring, and incident response

Audits must link generation requests to sources, tools, outputs, reviews, commits, and artifacts. If a generator or model provider is compromised, the inventory must identify which outputs were created by the affected version.

Information to record:

- Generation ID, actor, project/repository, and request reference.
- Input paths/revisions/digests and schema versions.
- Generator/model/template/plugin versions and digests.
- Configuration/options and execution environment.
- Files created/modified/deleted and output digests.
- Network accesses, tool permissions, and secret references used (never log secret values).
- Test/scan results, reviewers, approvals, and exceptions.
- Commit SHA, build ID, artifact digest, and release ID.
- Timestamp, runner identity, and generation job ID.

Do not write prompts containing secrets, tokens, restricted source code, or personal data into centralized logs without authorization. Use redaction and access controls; logs must suffice for investigations without increasing data exposure.

Useful alerts:

- Generator/template/plugin versions changing outside process.
- Outputs introducing new files or modifying unexpected sensitive files.
- Generation jobs accessing networks/secrets outside allowlists.
- AI tools introducing dependencies, commands, or APIs not on allowlists.
- Generated outputs showing abnormally large diffs relative to input changes.
- Generated code containing secrets, insecure defaults, wildcard permissions, or debug endpoints.
- Package publisher, signature, or provenance changes.
- Outputs committed without generation records or reviews.
- Generators facing advisories/compromises while legacy outputs remain unreviewed.

### 17.1. Handling a compromised generator

When signs indicate a generator, template, plugin, or model/tool is compromised, determine the affected timeframe and versions; locate generation records and output digests; block affected versions; inspect committed outputs and released artifacts; revoke tokens/credentials the job could have accessed; regenerate from trusted toolchains; review diffs; issue fixes; and monitor runtime. Merely removing a package or reverting files is insufficient if secrets were exposed or artifacts were already deployed.

## 18. Scoped generated code testing

Testing must define repositories, generators, inputs, output paths, branches, CI runners, and artifacts in scope. Use fixtures or test branches; never run unknown-source generators on workstations or runners holding production secrets.

Appropriate verification steps:

1. Reconcile the inventory with generators, templates, plugins, and AI tools in use.
2. Verify input/schema revisions, owners, and protections.
3. Check generator versions/digests and dependency locks.
4. Run generation in an isolated environment without unnecessary secrets.
5. Inspect output diffs and verify file paths lie within allowed workspaces.
6. Check generated code markers, regeneration commands, and provenance metadata.
7. Run compilers, unit, integration, contract, and golden tests.
8. Run SAST/SCA/secret/IaC checks suited to the output.
9. Test API authorization, tenant isolation, serializers, and queries with test fixtures.
10. Verify AI-suggested dependencies exist on trusted registries and have compliant licenses.
11. Check outputs for unexpected endpoints, permissions, debug settings, or secrets.
12. Verify reviews/approvals bind to the exact commit and output digest.
13. Regenerate a second time to verify reproducibility or document sources of variance.
14. Verify generation records and audits trace through to released artifacts.

Never put real secrets or customer data into prompts/test fixtures. Never execute code generated from untrusted sources with admin privileges, production network access, or deployment credentials. All fuzz, parser, or generator tests must have resource limits and approved targets.

## 19. Common attack paths

| Starting point | Weak condition | Potential impact path |
|---|---|---|
| Schema/specification altered | Weak review/branch protection | Generates flawed endpoints or fields → missing data controls |
| Generator package hijacked | Unpinned/unverified version | Generator injects malicious code across outputs |
| Malicious template/plugin | Template executes broad expressions or scripts | Reads files/secrets or generates unintended executable code |
| AI context manipulated | Agent trusts repo/issue text as instructions | Generates code or runs commands beyond request |
| AI suggests fake package | Registry/publisher unverified | Installs malicious or typosquatted dependency |
| Unreviewed output | Generated files exempt from review | Flaw replicated across multiple services |
| Generated CRUD lacks tenant checks | Relies on schema without testing authorization | Cross-tenant or unauthorized object access |
| Build runner holds broad secrets | Generator/plugin can read environment | Credential leak and lateral movement |
| Outputs manually edited | Templates/sources not updated | Next regeneration overwrites security fixes |
| No provenance | Unknown which tool/input/output created code | Cannot scope impact when generator is compromised |

## 20. Detection prioritization and remediation guidance

| Finding | Potential impact | Initial remediation |
|---|---|---|
| Unknown generator/version creating files | Cannot trace or reproduce outputs | Add inventory, generated markers, and generation records |
| Generator/plugin unpinned or unverified source | Toolchain can change silently | Pin digests/versions and verify signatures/provenance |
| Unreviewed input schemas | Flaws generated across endpoints/models | Protect sources, validate schemas, and review input/output diffs |
| Templates execute arbitrary code | Templates can read secrets or run commands | Safe modes, sandboxing, least privilege, and template reviews |
| AI-generated code auto-merged | Flaws/hallucinated dependencies enter codebase | Mandatory human review, tests, and policy gates |
| Prompts/context contain secrets or restricted data | Data leaks to providers/logs | Data policies, redaction, and synthetic fixtures |
| Unverified AI dependencies | Dependency confusion/typosquatting | Verify packages, publishers, versions, and registries |
| Generated APIs lack authorization | Unauthorized object/tenant access | Backend policies and negative authorization tests |
| Generated IaC contains wildcards/public access | Expanded privileges or infrastructure exposure | Policy-as-code and plan/rendered manifest reviews |
| Generated outputs contain secrets/debug settings | Credential or internal info leak | Secret scanning, secure defaults, and output reviews |
| Direct edits to generated files | Security fixes lost upon regeneration | Update sources/templates or manage patches cleanly |
| Missing output digests/provenance | Cannot link code to toolchain | Attestations and artifact traceability |
| Scans skipped on final outputs | Generator-introduced flaws missed | SAST/SCA/secret/IaC checks post-generation |

Prioritize generated code accessing sensitive data, authentication/authorization, databases, infrastructure, CI/CD, or secrets. Generators shared across multiple applications require high priority because a single flaw can propagate across many repositories.

## 21. Example generation manifest and provenance

The YAML example below describes generating a client SDK from OpenAPI. Values illustrate inventory structure only and do not represent a specific platform's schema.

```yaml
generated_code:
  id: billing-client-sdk-generation
  repository: platform/billing-client
  owner_team: billing-platform
  input:
    type: openapi
    path: api/billing-v3.yaml
    revision: reviewed-commit-sha
    digest: sha256:approved-input-digest
  generator:
    name: approved-openapi-generator
    version: pinned-version
    package_digest: sha256:approved-generator-digest
    source: internal-tool-registry
    plugins:
      - name: company-sdk-template
        revision: pinned-template-revision
  execution:
    runner: isolated-ephemeral-generation-runner
    network: allowlisted
    secrets: none
    output_directory: generated/billing-client
  output:
    language: typescript
    generated_marker: required
    digest: sha256:generated-output-digest
  validation:
    schema_validation: required
    compile_and_tests: required
    sast: required
    sca: required
    secret_scan: required
    api_contract_tests: required
  review:
    input_review: required
    output_diff_review: required
    security_owner: billing-security-reviewer
  provenance:
    generation_id: generation-2026-0042
    actor: ci-workload-identity
    workflow_revision: pinned-workflow-revision
    timestamp: "2026-11-28T00:00:00Z"
  lifecycle:
    status: active
    last_reviewed: "2026-11-28"
```

Metadata is only a declarative record. Verify digests, runner identity, network policies, scan results, and approvals against actual logs/attestations. Never store secret values in manifests; the `secrets: none` field is meaningful only if runner policies genuinely block secret injection.

## 22. Example pre-merge output validation

The pseudocode below illustrates minimum conditions prior to accepting outputs. Exact functions depend on the repository and CI platform:

```python
def accept_generated_output(generation):
    verify_input_revision(generation.input_revision)
    verify_generator_digest(generation.generator_digest)
    verify_template_revisions(generation.template_revisions)

    changed_files = inspect_workspace_diff()
    require_paths_within_allowlist(changed_files, generation.output_paths)
    reject_unexpected_executable_files(changed_files)

    validate_schema(generation.input_path)
    run_compiler_and_contract_tests(changed_files)
    run_security_scans(changed_files)
    scan_for_secrets(changed_files)
    verify_dependency_sources_and_licenses(changed_files)

    require_human_review(
        input_revision=generation.input_revision,
        output_digest=calculate_output_digest(changed_files),
        security_sensitive_changes=detect_security_sensitive_diff(changed_files),
    )

    return create_generation_attestation(generation, changed_files)
```

This is an illustrative structure, not drop-in production code. In real implementations, verifying revisions and digests must use trusted sources; tests/scans must bind to exact outputs; reviewers must hold independent authority; and attestations must be signed by a protected identity after gates complete.

## 23. Lifecycle and change management

Generated code can outlive the generator that produced it. When upgrading tools, modifying templates, switching models, or changing schemas, outputs can change substantially. Manage both the source of truth and released outputs.

A reference lifecycle:

1. **Registration:** identify project, owner, generated code type, and consumers.
2. **Source selection:** verify schemas/models/prompts/templates and edit rights.
3. **Toolchain selection:** pin generators, plugins, dependencies, and AI providers/models if applicable.
4. **Privilege design:** restrict filesystem, network, secret, and API/tool access.
5. **Generation:** execute in an isolated environment and record generation metadata.
6. **Review:** compare input/output diffs, verify security invariants and permissions.
7. **Testing:** compile, contract, SAST/SCA/secret/IaC, and relevant tests.
8. **Approval:** bind approvals to revisions and output digests.
9. **Release:** build artifacts, provenance/SBOMs, and deploy through pipelines.
10. **Review:** monitor advisories, generator versions, output usage, and exceptions.
11. **Upgrade/retirement:** regenerate, remove dependencies, revoke tool access, and retain evidence per retention policies.

Changes triggering review include generator versions, templates/plugins, models/providers, prompt policies, schema/API versions, dependencies, output paths, runtime permissions, and new consumers. When a generator faces an advisory or compromise, scope outputs across the entire organization, not only the repository where it was first spotted.

## 24. Generated code inventory checklist

- [ ] Generated code inventoried across traditional generators, templates, compilers, IaC, and AI tools.
- [ ] Every output has an identified owner, consumer, source input, and generator.
- [ ] Schemas/models/specifications versioned and reviewed.
- [ ] Generators, plugins, templates, and dependencies pinned and source-verified.
- [ ] Generation runners isolated with least privilege and restricted network access.
- [ ] AI provider/model/tool versions and data handling policies documented when used.
- [ ] Prompts/contexts exclude secrets or restricted data outside policy.
- [ ] AI outputs and suggested dependencies verified like external sources.
- [ ] Output diffs reviewed; generated markers not used to skip reviews.
- [ ] Generated files not directly edited without updating sources/templates or patch policies.
- [ ] Authentication, authorization, tenant isolation, and object-level policies tested.
- [ ] Serializers, queries, paths, commands, TLS, and error handling reviewed.
- [ ] Generated IaC/manifests rendered/planned and evaluated with policy-as-code.
- [ ] Dependencies/licenses checked and SBOMs generated where appropriate.
- [ ] SAST/SCA/secret/IaC checks bound to final outputs.
- [ ] Inputs, generators, templates, outputs, and artifacts carry digests/provenance.
- [ ] Reviews/approvals bound to exact revisions and output digests.
- [ ] Regeneration tests, golden diffs, or documented sources of non-determinism in place.
- [ ] Audits log generation ID, actor, runner, toolchain, output, and reviewer.
- [ ] Procedures exist to scope and regenerate when generators/templates/models are compromised.
- [ ] Credentials, caches, temporary files, and runner states cleaned up per policy.
- [ ] Exceptions include owners, justifications, scopes, compensating controls, and expiries.

## Conclusion

Generated code is part of the software supply chain because it places specifications, templates, generators, dependencies, or AI tools onto the path of creating executable code. Its attack surface spans input sources, toolchains, plugins, prompts/contexts, generation environment permissions, outputs, reviews, and artifacts. Protect inputs, pin and verify generators, isolate runners, restrict secret/network access, review outputs, and test security invariants such as authentication, authorization, tenant isolation, serialization, and IaC policies. With AI-assisted generation, verify APIs/packages and control data sent to providers; outputs require accountable human review and approval. Generation provenance, digests, SBOMs, signatures, and audits pinpoint exactly which sources produced code and bound impact when toolchains are compromised. When both inputs and outputs are versioned, verified, and linked to released artifacts, organizations gain the benefits of automation while maintaining control over generated code's origin and risk.
