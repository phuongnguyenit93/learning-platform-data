# Limiting Arbitrary Code Execution from Forms and User Parameters

## 1. A Small Config Field Can Become a Command Running in the Control Plane

A developer creates the `orders-api` service through an **Internal Developer Platform (IDP)**. The form asks for service name, runtime, repository, database profile, and an optional `postCreateCommand` field to run a custom post-creation step. A user enters values suited to their intent; the backend concatenates that string into a shell script and executes it on a runner holding permissions to create repositories, issue secret references, and provision databases.

If the command field contains unexpected shell expressions, inputs can alter command flow, read files, make network calls, or abuse credentials held by the runner. Similar situations arise when a service name enters a template engine, a URL parameter flows straight into an HTTP client, an expression hits an evaluator, or a YAML variable is interpolated into a CI workflow.

This is a **taint flow problem from user-controlled data to execution sinks**. Inputs can originate from the portal, APIs, CLI, GitOps manifests, webhooks, template parameters, catalog metadata, or integration events. They can pass through several normalization layers before reaching a shell, SQL engine, template interpreter, dynamic loader, IaC engine, browser DOM, or network client.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is designed as **an internal product** helping developers self-create services, provision resources, and deploy via *golden paths*, with a service catalog, templates, self-service APIs, guardrails, operations, and developer experience metrics. Because IDPs typically execute with higher privileges than end users to provision resources, **an input-driven execution flaw can escalate into platform-level privilege escalation**.

**Central principle:** forms and APIs should accept **structured intent**, not arbitrary code/commands running under platform authority. Every user-controlled value must be schema-validated, bound to its exact usage context, and confined to permitted capabilities. When a feature truly needs extension code, it requires its own execution boundary, minimal identity/privileges, and lifecycle controls.

### Learning Outcomes

After this lesson, you will be able to:

1. Identify untrusted input sources and execution sinks across portals, APIs, templates, CI/CD, and provisioning.
2. Distinguish validation, canonicalization, contextual encoding, parameterization, and authorization.
3. Replace arbitrary shell/SQL/expression execution with schema-backed APIs and capabilities.
4. Protect template rendering, path/file operations, URL/network access, and deserialization.
5. Design input contracts with enums, bounds, ownership checks, and safe defaults.
6. Establish taint analysis, negative tests, and sandboxes for unavoidable extension code.
7. Restrict privileges, audit, and respond when inputs trigger side effects.
8. Measure protected sink coverage, validation errors, bypasses, and remediation latency.

## 2. Data Flow: From Input Sources to Execution Sinks

An unsafe value need not cause harm at ingress. Risk materializes when it reaches an **interpreted context**.

### Common Input Sources in an IDP

- Form fields: service names, descriptions, repo URLs, runtime versions, command options.
- API query/path/header values and webhook payloads.
- Template parameters, scaffold choices, and post-create fields.
- YAML/JSON manifests in GitOps.
- Catalog metadata synced from repositories or plugins.
- Environment variables, build arguments, and workflow inputs.
- CLI flags, config files, and generated command options.
- Values from external integrations, ticketing, or cloud inventories.
- Metadata declared by service owners, team admins, or plugin maintainers.
- Outputs from one tool forwarded into the next step.

### Common Execution Sinks

| Sink | Interpretation Context | Typical Risk |
| --- | --- | --- |
| Shell/process creation | Command interpreter and argument parser | Command injection |
| SQL/query builder | SQL grammar | SQL injection |
| Template engine | Template syntax, helper execution | Server-side template injection |
| Expression evaluator | Runtime expression/language | Arbitrary expression/code execution |
| Dynamic module loader | Package/import paths | Loading unauthorized modules |
| CI workflow generator | YAML/expressions/commands | Pipeline injection, token abuse |
| IaC engine/provider | HCL/DSL/provider execution | Arbitrary provisioning |
| Filesystem/archive | Paths, symlinks, file metadata | Path traversal, overwrites |
| URL/network client | Schemes, hosts, DNS, redirects | SSRF, data exfiltration |
| HTML/DOM | Markup/script contexts | XSS, credential theft |
| Deserializer | Object graphs/type metadata | Unsafe object construction |
| Logging/terminal | Control characters/format strings | Log injection, misleading audits |

### Taint Flow Diagram

~~~mermaid
flowchart LR
    User["Portal / API / CLI / Git / Webhook"] --> Input["User-controlled input"]
    Input --> Parse["Parse + schema validation"]
    Parse --> Domain["Canonical domain object"]
    Domain --> Auth["Authorization + policy"]
    Auth --> SafeAPI["Typed capability API"]
    SafeAPI --> Broker["Broker / adapter"]
    Broker --> Resource["Provider API / resource"]
    Input --> Taint["Taint tracking / code review"]
    Taint --> Sink{"Execution sink?"}
    Sink --> Shell["Shell / eval / dynamic loader"]
    Sink --> Template["Template / expression"]
    Sink --> URL["URL / network"]
    Sink --> File["Path / archive"]
    Sink --> Query["SQL / query"]
    SafeAPI --> Audit["Decision + operation audit"]
~~~

This diagram highlights that schema validation alone does not eliminate all risk. You also need **authorization, typed APIs, and sink-specific safeguards**. Whenever values still enter an interpreter, handle them according to that interpreter's exact semantics.

## 3. Distinguishing Validation, Canonicalization, Encoding, and Authorization

Four distinct concepts are often lumped into a generic `sanitize()` helper. They solve separate questions.

| Mechanism | Question | Example |
| --- | --- | --- |
| **Validation** | Does the value lie within the accepted domain? | Runtime belongs to enum; storage between 1 and 500 GiB |
| **Canonicalization** | How are equivalent representations normalized? | Normalizing service slugs or Unicode per rules |
| **Contextual encoding** | How is data represented so it is not parsed as syntax in the target context? | HTML text escaping, URL component encoding |
| **Parameterization** | How is data separated from query/command syntax? | SQL prepared statements, process arg arrays |
| **Authorization** | Is this actor allowed to perform this action on this resource? | Teams create resources only for owned services |
| **Policy evaluation** | Does the action satisfy guardrails/risk profiles? | Disallow public ingress on production |

No single `sanitize` function replaces all of these.

### Examples

- A syntactically valid service name may still belong to another team: needs authorization.
- An HTML-escaped string can still be a dangerous URL: needs URL policy.
- A schema-valid URL can still point at a metadata endpoint: needs SSRF/network controls.
- A quoted command argument can still select a disallowed executable: needs allowlists and runner bounds.
- Successful JSON parsing does not mean object graphs/deserialization are safe: needs schemas and type limits.

**Input checks are an entry gate, not the sole boundary.** Use structured APIs and minimal execution privileges to minimize cases requiring dangerous syntax handling.

## 4. Dangerous Pattern: Concatenating Inputs into Shell Commands

### Anti-Pattern

~~~javascript
// Illustrative unsafe example
const command = "git clone " + userRepo + " " + workspace;
exec(command);
~~~

If `userRepo` or `workspace` contains shell metacharacters or unexpected path forms, command behavior changes. Naive regex checks or manual quoting do not provide a safe contract across shells and platforms.

### Prefer Shell-Free APIs

~~~javascript
// Pseudocode: call Git library with structured arguments
await gitClient.clone({
  repository: validatedRepositoryReference,
  destination: allocatedWorkspace
});
~~~

Library APIs eliminate shell parsing layers. Even then, verify repository URLs, access rights, destination paths, and network policies.

### If Calling an Executable Is Unavoidable

- Use process APIs accepting **executable and argv separately**, never building a command string.
- Executables must be fixed/allowlisted paths managed by the platform.
- Each argument needs its own schema and bounds.
- Never pass `shell: true` or equivalents with untrusted inputs.
- Working directory must be a dedicated temporary workspace.
- Environment variables must be minimal; strip inherited secrets.
- Bound timeouts, process counts, CPU/memory, and output sizes.
- Runners hold dedicated identity/network/filesystem scopes.
- Never grant provisioning rights to processes handling raw user inputs.
- Audit command categories and operation IDs; avoid logging secrets/sensitive args.

### Process APIs Still Need Policy

Bypassing shells stops command chaining, yet users can still pass flags instructing the target binary to act dangerously—for example choosing arbitrary files, plugin paths, or remote URLs. Enforce **executable allowlists, flag allowlists, semantic validation, and target authorization**.

## 5. Never Accept Command Strings When a Capability Is What You Actually Need

A form asks developers to type:

~~~json
{
  "postCreateCommand": "terraform apply -auto-approve"
}
~~~

In reality, the need is "provision a small staging database." The IDP can instead offer:

~~~json
{
  "capability": "managed-database",
  "environment": "staging",
  "profile": "small",
  "backup": true
}
~~~

Both payloads are data, yet the second expresses **intent that can be validated, authorized, planned, and audited**. The backend chooses platform-managed Terraform/provider API implementations.

### What Capability APIs Should Provide

- Capability name and schema version.
- Fields with explicit types, enums, bounds, and defaults.
- Target/service/environment resolved from identity/catalog.
- Permitted actions/resources.
- Policy/quota/approval requirements.
- Plan/diff prior to side effects where needed.
- Operation IDs, idempotency, and lifecycle states.
- Reason codes and remediation for failures.
- No arbitrary backdoor fields for passing commands.

**If a form has a "command," "script," "expression," or "raw config" field, ask whether it can be replaced with a concrete capability.**

## 6. Input Schemas: Closing the Data Domain Before Processing

Self-service forms should define schemas verifiable on both clients and backends. **The backend is the source of decision**; client validation primarily improves UX.

### Illustrative Schema Example

~~~yaml
service:
  name:
    type: string
    minLength: 3
    maxLength: 40
    pattern: "^[a-z][a-z0-9-]*$"
  runtime:
    type: enum
    values: [node-lts, python-supported, java-supported]
  replicas:
    type: integer
    minimum: 1
    maximum: 12
  database:
    type: object
    properties:
      enabled:
        type: boolean
        default: false
      profile:
        type: enum
        values: [small, medium]
  postCreate:
    type: enum
    values: [none, register-service, create-repository]
~~~

This is a hypothetical schema. Real syntax depends on JSON Schema, OpenAPI, CUE, or your form engine.

### Schema Principles

- **Allowlist** meaningful values instead of denylisting dangerous substrings.
- Reject unknown fields unless extensions are explicitly supported.
- Enforce strict typing; do not coerce `"true"` to boolean or `1` to integer loosely.
- Set bounds on lengths, sizes, counts, recursion depth, and array items.
- Enums must not map directly to user-chosen executable paths.
- Defaults must be safe and explicit.
- Distinguish required, optional, nullable, and omitted fields.
- Validate nested objects and cross-field invariants.
- Version schemas and support controlled migrations.
- Revalidate at backends/workers, not merely on form submission.

### Cross-Field Invariants

For example, `environment=production` may require `replicas>=2`, specific backup profiles, and approvals. These are **policy/domain rules**, not merely JSON schema syntax. Evaluate them after resolving the real actor, service owner, and target.

## 7. Canonicalization: Avoiding Multiple Representations of One Value

A string can vary via Unicode normalization, percent-encoding, casing, or path separators. If validation and authorization inspect different representations, bypasses occur.

### Service Slug Example

- Accept ASCII lowercase letters, digits, and hyphens per contract.
- Normalize before checking uniqueness and ownership mappings.
- Reject control characters, separators, and out-of-domain characters.
- Avoid unstable automatic transliteration.
- Store canonical values; retain display names separately if Unicode is needed.
- Never let `orders-api`, `orders%2Dapi`, and a Unicode variant map inconsistently between gateway and backend.

### Rules

1. Parse under one defined encoding.
2. Canonicalize using explicit domain rules.
3. Validate the canonical representation.
4. Authorize against the canonical resource identity.
5. Persist and forward the exact same canonical identity downstream.
6. When URLs/paths carry multi-layer encoding, prevent uncontrolled repeated decoding.
7. Log raw inputs only when genuinely needed for investigation and permitted; avoid logging sensitive payloads.

Canonicalization does not mean "strip strange characters until valid." **Rejecting ambiguous inputs** is usually safer than auto-fixing and running something different from what the user meant.

## 8. Contextual Encoding: One Value, Many Distinct Contexts

A string has no universal "safe" property. It is safe only when encoded for **one specific context**.

| Context | Control | What Not to Do |
| --- | --- | --- |
| HTML text | HTML text escaping | Inject raw HTML |
| HTML attribute | Attribute encoding + proper quoting | Use text escaping and omit quotes |
| JavaScript | Avoid inline scripts; safely serialize data | Concatenate strings into code |
| URL component | Encode component; validate scheme/host separately | Encode full URL and assume safe |
| SQL value | Prepared statements/parameter binding | Manually quote strings |
| Shell/process | Shell-free APIs, separate argv | Concatenate command strings |
| YAML/JSON | Schema-backed serializers | Concatenate strings to build documents |
| Template data | Context-aware autoescaping engines, execution disabled | Use raw/unescaped interpolation |
| Filesystem path | Resolve/containment checks and safe file APIs | Simply strip `../` |
| Logs | Structured logging, encode control chars | Print raw inputs as format strings |

**HTML escaping does not stop shell injection.** SQL parameterization does not protect URLs. A value encoded for HTML cannot be safely reused inside JavaScript or shells.

### Prefer Serializers Over String Concatenation

~~~javascript
// Prefer schema-backed serializers over JSON/YAML string concatenation
const payload = JSON.stringify(validatedDomainObject);
await apiClient.createService(JSON.parse(payload));
~~~

Illustrative only. Serializing/parsing does not replace validation and authorization; it only ensures data structures encode cleanly.

## 9. Template Rendering: Data Must Never Become Syntax

IDPs often use template engines to generate repos, YAML, workflows, and configs. A user-entered description field can be interpreted by the engine if templates permit expressions or raw interpolation.

### Risks

- **Server-side template injection (SSTI):** inputs parsed as template expressions.
- Side-effecting helpers/functions invoked from inputs.
- User-controlled template include/import paths.
- Disabled escaping allowing HTML/JavaScript injection.
- Recursive rendering causing outputs to be re-parsed a second time.
- Template contexts exposing objects with sensitive methods.
- Error messages leaking file paths, secrets, or template internals.

### Protective Principles

1. Template sources come strictly from verified template bundles/versions.
2. User inputs are **data bindings**, never compiled/parsed as template source.
3. Disable arbitrary function/helper calls; expose only pure, side-effect-free allowlisted helpers.
4. Disallow user inputs choosing arbitrary include paths, loaders, or template files.
5. Autoescape outputs contextually; for YAML/JSON prefer serializers whenever possible.
6. Isolate rendering sandboxes from resource-provisioning runners.
7. Bound rendering recursion, CPU, memory, output size, and time.
8. Keep secrets and privileged service objects out of template contexts.
9. Scan/test rendered outputs post-render.
10. Validate output paths, file counts, and permissions before writing.

### Dangerous Example

~~~text
description = userInput
renderTemplate("service.yaml", context)
  -> template engine treats userInput as template source
~~~

### Correct Approach

~~~text
templateSource = verifiedTemplateBundle["service.yaml"]
validatedData = validateFormInput(request)
render(templateSource, dataBindings=validatedData)
~~~

These lines are pseudocode. **Never call `render(userInput)` or compile templates from inputs** when the feature only populates data into approved templates.

## 10. Avoiding Expression Evaluators and `eval` in Forms

Some IDPs let users enter conditions like `replicas * 2`, filters, or rules. Passing these straight into evaluators supporting functions, property access, reflection, or imports allows expressions to do far more than arithmetic.

### Alternatives by Need

| Need | Instead Of | Prefer |
| --- | --- | --- |
| Selecting a profile | Expression returning module name | Enum/catalog lookup |
| Form display conditions | Eval JavaScript | Constrained rule schema |
| Computing replica counts | Arbitrary code | Small-grammar arithmetic parser |
| Catalog filtering | Eval predicates | Query DSL with operator allowlist |
| Field mapping | User-written scripts | Defined mapping schemas/transforms |
| Workflow branching | Arbitrary scripts | State machines and typed conditions |
| Policies | Dynamic code in requests | Reviewed, versioned policy-as-code in dedicated engine |

### If an Expression Language Is Required

- Minimal grammar: no eval, imports, reflection, filesystem, or network access.
- Allowlist pure operators and functions only.
- Bound AST depth, node counts, evaluation time, and input size.
- Validate types and math domains (division by zero, overflow, NaN).
- Never expose object graphs holding credentials or privileged methods.
- Never allow expressions to return commands/scripts.
- Test parser, evaluator, and policy semantics thoroughly.
- Version the grammar and avoid silent semantic shifts.

**Never embed a full JavaScript/Python/Lua evaluator merely to toggle form visibility.** Pick tools with strictly minimal capabilities.

## 11. SQL and Query Builders: Parameterize Data, Allowlist Structure

IDPs store service catalogs, operation histories, and resource inventories. Queries filtering services by owner, environment, or search text must separate **values** from **query structure**.

### Anti-Pattern

~~~javascript
// Illustrative unsafe example
const sql = "SELECT * FROM services WHERE name = '" + input + "'";
db.query(sql);
~~~

### Use Parameter Binding

~~~javascript
// Pseudocode example
db.query(
  "SELECT id, name, owner FROM services WHERE name = ?",
  [validatedServiceName]
);
~~~

Placeholder syntax varies by driver. For SQL parts that cannot be parameterized—such as column names, sort directions, or table names—use **allowlist mappings**:

~~~javascript
const sortColumns = {
  name: "name",
  created: "created_at",
  owner: "owner_id"
};
const orderBy = sortColumns[request.sort] ?? "name";
~~~

### Things to Remember

- Parameterization does not authorize rows/tenants automatically.
- Query builders must genuinely bind parameters without falling back to string interpolation.
- Dynamic identifiers must use allowlists, not merely regexes.
- Search filters need bounds and query cost limits.
- Catalog APIs must filter tenants/owners server-side.
- Never expose raw SQL in self-service forms outside tightly isolated, reviewed admin cases.

## 12. CI Workflows and Generated YAML: Inputs Must Not Become Commands

Templates generate CI workflows, pipeline YAML, Helm values, or manifests. Interpolating a branch name, tag, script path, or variable into `run` creates pipeline injection.

### Dangerous Example

~~~yaml
steps:
  - name: Deploy
    run: deploy-tool --service USER_CONTROLLED_VALUE
~~~

This syntax illustrates a hazard: a value interpolated into a shell script. Valid YAML quoting does not necessarily protect the underlying shell parser.

### Better Design

- Never place user-controlled values inside inline shell sources.
- Pass data via dedicated environment variables/argv, then domain-validate.
- Prefer actions/tasks taking typed inputs rather than shell strings.
- Pin action references and runner images per policy.
- PR jobs running untrusted code hold no write/deploy secrets.
- Separate build, release signing, and deploy/provisioning identities.
- Use platform-managed reusable workflows.
- Enforce required checks and permission policies outside PR-editable files.
- Scan generated workflows and inspect effective permissions.
- Test payloads containing newlines, quotes, expression syntax, and shell metacharacters.

### Do Not Trust YAML Merely Because a Parser Accepts It

Valid YAML can still define over-privileged `run` commands, host path mounts, or cluster-wide service accounts. Enforce **semantic policy checks** on resource and permission models, beyond syntax validation.

## 13. IaC and Provider Configs: Never Feed Arbitrary DSL Into Privileged Applies

Forms can offer database or network profiles. Letting users paste raw Terraform/HCL and applying it with an admin identity turns self-service into arbitrary infrastructure execution.

### Separating Responsibilities

- Developers choose supported **capabilities/profiles**.
- The IDP generates IaC from pinned, reviewed modules.
- Input values pass schema and policy validation.
- Plans run in isolated runners with needed read/plan rights, never auto-applying.
- Plans/diffs are checked for resource scope, cost, IAM, and networking.
- Approvals bind to the exact plan.
- Apply runs via a separate privileged executor with short-lived grants.
- Provider state, locks, outputs, and audits are protected.
- Custom IaC extensions go through a dedicated workflow and higher risk tier.

### Fields to Avoid

- Raw `providerConfig`.
- Arbitrary `execCommand`.
- `provisionerScript` or `local-exec` strings.
- Arbitrary module source URLs/refs.
- Client-chosen backend state paths.
- Self-declared cloud role ARNs.
- Wildcard resource targets.
- `skipPolicy` or `disableApproval`.

If extensibility is needed, offer a **reviewed module registry with version pinning, contracts, and admission**. Never drop a raw DSL field into a form and call it self-service.

## 14. Dynamic Module/Package Loading: Inputs Must Never Choose Code Paths

Parameters like `runtimePlugin` or `providerName` can feed into dynamic imports, class loaders, Python imports, or package resolvers. Left unchecked, users can trigger loading arbitrary modules inside privileged contexts.

### Controls

- Map logical capability IDs to pre-installed/approved modules.
- Never accept arbitrary filesystem paths, URLs, or package names for import.
- Pin package versions/digests and verify provenance.
- Disable runtime installs/downloads absent a reviewed use case.
- When a plugin registry exists, resolve from the canonical registry and enforce tenant/permissions.
- Check API/version compatibility before activation.
- Separate plugin runtimes from host processes when trust differs.
- Record loaded module digests in execution audits.
- Re-verify modules on cache restore or runtime updates.
- Maintain publisher allowlists/denylists, revocation, and rollback policies.

### Do Not Check Module Names Alone

The name `safe-plugin` can point to another artifact if registry/tag mappings shift. Bind **component ID → version → digest → publisher/evidence → runtime grant**.

## 15. File Paths, Archives, and Workspaces: Preventing Traversal and Overwrites

Forms may take repository names, file paths, config destinations, or archive names. Joining user input to filesystem paths lets users escape workspaces.

### Common Risks

- `../` or encoded traversal.
- Absolute paths, drive letters, UNC paths on Windows.
- Symlinks/hardlinks pointing outside workspaces.
- Case-insensitive collisions or Unicode normalization quirks.
- Huge archive files, nested archives, or overly long paths.
- Overwriting platform configs, workflows, or scripts.
- Races between path validation and file open (TOCTOU).
- Path separator differences between Windows and Linux runners.

### Countermeasures

1. Use platform-allocated workspaces; never let users pick arbitrary roots.
2. Use path-safe APIs and canonicalize against the target filesystem.
3. Resolve final destinations and verify containment within the permitted workspace.
4. Block symlink escapes, device files, and absolute paths.
5. Use exclusive create/no-follow semantics where available.
6. Never trust archive entry names; validate every entry prior to extraction.
7. Cap compressed/uncompressed sizes, file counts, and recursion depth.
8. Protect control-plane/runner config files from overwrites.
9. Separate user-generated outputs from platform control files.
10. Use atomic writes and verify ownership/permissions.

**Never rely on simply stripping `../`.** Encodings, separators, and symlinks create bypasses. Use OS-safe primitives/libraries and test on real target environments.

## 16. URL Inputs and SSRF: Do Not Let the Platform Fetch Arbitrary Addresses Under Its Own Authority

Forms may accept Git URLs, webhook endpoints, package registries, doc URLs, or external integrations. If the backend fetches them, it can reach internal addresses unavailable to the developer's browser.

### Risk Surfaces

- Cloud metadata services.
- Loopback, private IPs, link-local, internal DNS, and control plane endpoints.
- Redirects to disallowed hosts.
- DNS rebinding or multiple A/AAAA records.
- Non-HTTP/HTTPS schemes like `file:`, `ftp:`, or client-specific schemes.
- Userinfo in URLs, encoded hosts, or parser disagreements.
- Proxy environment variables and alternate routing.
- Webhook callback URLs after DNS/target changes.

### Countermeasures

- Where possible, accept **provider/repository IDs** instead of free-form URLs.
- Allowlist schemes, hostnames, ports, and tenant bindings.
- Resolve DNS and inspect all destination IPs; validate every redirect hop.
- Block loopback/private/link-local/metadata ranges via network policy.
- Enforce policies via egress proxies/brokers.
- Bound timeouts, response sizes, redirect counts, and rate limits.
- Strip `Authorization`/Cookie headers across redirects or cross-host hops.
- Isolate fetch workers from control plane secrets.
- Revalidate destinations right before requests and throughout webhook lifecycles.
- Audit destination categories and decisions without logging query tokens.

**A syntactically valid URL does not mean a permitted destination.** Network boundaries must protect even when parsers or validators have bugs.

## 17. Deserialization and Object Binding: Parse Data, Never Instantiate Arbitrary Objects

APIs commonly ingest JSON/YAML. Parsing into plain maps/strings/numbers differs sharply from deserializing straight into object graphs with constructors, type metadata, hooks, or polymorphic classes.

### Risks

- YAML tags or object constructors invoking code in certain libraries/configs.
- Polymorphic deserialization instantiating unexpected types.
- Prototype pollution in JavaScript ecosystems.
- Deeply nested structures causing stack/resource exhaustion.
- Duplicate keys triggering parser disagreements.
- Unknown fields binding onto sensitive object attributes.
- Type coercion causing authorization/policy checks to see altered values.
- Deserializers constructing classes with side effects.

### Safe Design

1. Use data-only parser modes; disable arbitrary object tags/type resolution.
2. Parse into primitive data structures.
3. Validate against defined schemas/versions.
4. Reject unknown/duplicate keys per contract.
5. Cap depth, collection size, string length, and total payload size.
6. Map explicitly onto backend-constructed domain objects; never bind requests straight into ORM/entities.
7. Never expose internal fields like `isAdmin`, `ownerId`, `approved`, `policyBypass`.
8. Check cross-field invariants and authorization post-mapping.
9. Test parser/library versions and track security advisories.
10. Avoid logging raw payloads containing secrets or PII.

### Mass Assignment

If an API binds raw JSON straight into a service model, clients can inject `ownerTeam`, `productionRole`, or `status=APPROVED`. Use allowlisted request DTOs and let backends determine owners/statuses/approvals.

## 18. Browser-Side XSS and Server-Side Execution Differ Yet Share the Same Root

Descriptions or log outputs can carry HTML/JavaScript. When the portal renders raw HTML, scripts run in users' browsers under their session. This **client-side code execution** can trigger IDP actions using the signed-in user's permissions.

### Frontend Controls

- Render text with default escaping; avoid raw HTML.
- Where rich text is needed, use maintained sanitizers with tag/attribute/protocol allowlists.
- Strict CSP, avoiding inline scripts/`unsafe-eval` where feasible.
- Avoid placing tokens in DOM/local storage when safer options exist.
- Use iframe/origin isolation for untrusted plugin content.
- Validate `postMessage` origins, sources, and schemas.
- Avoid `innerHTML` with catalog/user-controlled fields.
- Validate link schemes and `target` behavior.
- Escape log/terminal outputs against control sequence injection.
- Treat frontend plugins as executable code under supply-chain governance.

### Example

A plugin reading service descriptions from the catalog and rendering raw HTML turns metadata into executable script. Even if the backend runs no shell, compromised browser sessions can call privileged APIs. **Catalog data can be untrusted input too**, especially when synced from external repos or connectors.

## 19. Logging, Error Messages, and Terminal Outputs Are Sinks Too

Malicious inputs can forge audit records, hide log lines, or manipulate terminals.

### Examples

- Newlines in service names injecting fake log entries.
- ANSI escape sequences recoloring or hiding terminal output.
- Control characters confusing downstream log parsers.
- Format-string placeholders causing loggers to interpret data.
- Error responses exposing stack traces, paths, environments, or secrets.
- Oversized strings exhausting log/alert pipelines.

### Rules

- Structured logging with typed fields.
- Encode/sanitize control characters per output format.
- Bound log lengths and frequencies.
- Never pass user input as a format string.
- Redact secrets/tokens and sensitive query parameters.
- Return stable error codes/reasons to developers; restrict internal details by role.
- Audit records capture actor, operation ID, target, and decision.
- Protect log integrity and retention.
- Never let arbitrary inputs dictate security event severity/category.

## 20. Authorization Always Follows Validation and Precedes Side Effects

A syntactically valid `serviceRef` can belong to another team. An existing resource ID does not mean the actor may modify it.

### Relationship Checks

- Actor/user/workload identity.
- Invoked component/capability.
- Action (create/read/update/delete/execute).
- Resource/service/team/tenant.
- Environment and data classification.
- Approval/plan/operation context.
- Time/expiry and policy version.

### Example

A developer submits:

~~~json
{
  "serviceRef": "team-finance/payments-api",
  "capability": "database.create",
  "environment": "production"
}
~~~

Valid JSON does not prove the actor holds rights on that service or production. The backend must resolve ownership from the authoritative catalog, validate identity and policy, and only then plan/operate. **Never trust client-declared owner/team/environment** when derivable from canonical resources.

### Preventing Confused Deputies

If a broker holds broad cloud rights, it must not exercise them for arbitrary user-submitted `serviceRef` values. Bind caller → service → target → action, issue scoped grants, and enforce inside adapters/providers.

## 21. Safe Defaults and Deny-by-Default for Behavior-Altering Fields

Some fields belong nowhere in standard forms; others require safe defaults.

| Field | Recommended Default/Behavior |
| --- | --- |
| `postCreateCommand` | Excluded from standard golden paths |
| `customScript` | Unsupported; if extensions exist, separate sandboxed flow |
| `runtime` | Enum of platform-maintained runtimes |
| `region` | Enum/lookup per entitlement and data residency |
| `publicIngress` | Disabled; enabled only via separate capability/policy |
| `serviceAccount` | Backend selects identity per profile; never arbitrary client roles |
| `repositoryUrl` | Verified provider/repo reference, host allowlist |
| `moduleSource` | Registry/source pinned by digest, no arbitrary URLs |
| `templateRef` | Published catalog ID/version |
| `resourceSize` | Profile/enum and quota bounds |
| `environment` | Resolved from operation/target context; no escalation |
| `approvalRequired` | Determined by backend policy; clients cannot disable |
| `ownerTeam` | Derived from identity/catalog authorization; never self-declared |

Deny-by-default does not mean rejecting all customization. It means **every extensibility point has an explicit contract, owner, permission boundary, and execution model**.

## 22. Building Typed Capability APIs Instead of "Generic Executors"

IDPs often want to reuse runners across tasks. A generic endpoint like `execute(command, env, cwd)` creates **virtually unbounded execution authority**.

### Comparison

| Generic Executor | Typed Capability API |
| --- | --- |
| Accepts command string | Accepts operation type and typed fields |
| Client picks executable/path | Backend maps capability to adapter |
| Client passes environment | Backend constructs minimal environment |
| Client chooses cwd | Backend allocates workspace |
| Hard to analyze side effects | Actions/resources explicitly modeled |
| Audits show only commands | Audits show capability, target, and operation |
| Hard to make idempotent/reconcile | Full operation lifecycle |
| Often needs broad tokens | Adapters hold narrow scopes |

### Example

Instead of:

~~~json
{"command": "kubectl create namespace team-commerce"}
~~~

Accept:

~~~json
{
  "capability": "kubernetes.namespace.create",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "profile": "service-default"
}
~~~

The backend checks ownership, resolves namespace per naming policy, verifies quotas, and calls the adapter. Clients cannot swap executables, contexts, or target clusters.

## 23. When Is User-Defined Code Truly Needed?

Some organizations need plugins, custom build steps, policy expressions, or hooks for specialized cases. The goal is not banning all extensibility, but **confining code inside proper boundaries**.

### Prerequisites Before Supporting

- Clear use case unmet by existing capabilities.
- Component has an owner/maintainer, source repository, and release lifecycle.
- Immutable artifact, publisher/provenance, and dependency evidence.
- Appropriate static review, policy review, and behavioral tests.
- Runtime sandbox/identity/network/filesystem constraints.
- Approved permission manifest and effective scopes.
- Receives no direct privileged secrets.
- Quotas/timeouts and cleanup.
- Audits every action/resource effect.
- Disable/revoke/upgrade/rollback paths.
- Version compatibility and support contracts.

### Separating Code Execution from Privileged Effects

User-defined code can run inside an unprivileged sandbox producing a **structured proposal**. The control plane validates that proposal against schemas, authorization, policies, and approvals, and then privileged adapters execute approved side effects.

If code requires direct access to sensitive resources, conduct dedicated threat modeling and review; never cite "it's sandboxed" to waive permission and data controls.

## 24. Taint Tracking and Code Review: Tracing Paths from Source to Sink

Reviews should ask not merely "was it validated?" but **which sinks can this value reach across how many hops?**

### Source Labels

- `USER_INPUT`: portal/API/CLI/form.
- `REPO_INPUT`: PR-edited files/configs.
- `EXTERNAL_EVENT`: webhooks/vendors.
- `CATALOG_DATA`: synced metadata.
- `SECRET`: credentials/tokens.
- `TRUSTED_POLICY`: platform-governed policy bundles.
- `VERIFIED_ARTIFACT`: digest-pinned and verified bytes.

Labels are review concepts, not specific variable names or implementations.

### Sink Labels

- `SHELL_EXEC`
- `SQL_QUERY`
- `TEMPLATE_COMPILE`
- `EXPRESSION_EVAL`
- `DYNAMIC_IMPORT`
- `FILE_WRITE/EXTRACT`
- `HTTP_FETCH`
- `HTML_RENDER`
- `DESERIALIZE`
- `PRIVILEGED_API`
- `LOG_OUTPUT`

### Review Questions

1. Which source controls the value?
2. Does the parser/schema reject invalid inputs?
3. Is canonicalization consistent?
4. In which context is the data used?
5. Can parameterization/serializers/APIs eliminate the sink?
6. If not, which encoding/allowlist/sandbox applies?
7. Who grants authority for the final action?
8. Can the target change after validation?
9. Is there TOCTOU between verify and execute?
10. Which negative test proves the dangerous path is blocked?

Static analysis catches some source-to-sink flows, yet misses domain authorization logic. Combine architectural reviews, tests, and runtime enforcement.

## 25. Checking Taint in Pipelines and Generated Artifacts

A template reviewed today could be edited next week to concatenate input into a shell. Checks must therefore inspect **source templates, generated outputs, and runtime boundaries**.

### Pipeline Suggestions

- Lint schemas to flag `command`, `script`, `eval`, raw templates, or arbitrary URL fields.
- Static scans for shell/process APIs and string concatenation.
- Language- and framework-specific SAST/taint analysis.
- Policy checks on generated CI/IaC manifests.
- Unit tests for validators/canonicalizers.
- Integration tests using injection payloads.
- Sandbox behavioral tests for hooks/extensions.
- Verify runner identities and secret/network isolation.
- Test runtime broker authorization.
- Regression tests for template versions and API schema migrations.

### Avoiding False Assurance

- Zero SAST findings does not prove zero injections.
- Regex searches for `exec` miss wrappers or alternate libraries.
- One test with `;` does not cover all shells/platforms.
- Schema validation passing does not replace ownership checks.
- One sandbox run does not cover delayed/conditional logic.
- Scanning template sources does not replace scanning generated workflows.

Treat scan results as **scoped evidence**, paired with sink elimination and negative testing.

## 26. Fuzzing and Property-Based Testing for Forms/APIs

Validators, parsers, and canonicalizers often hide edge cases: Unicode, nested objects, duplicate keys, integer overflows, path separators, multi-layer encodings.

### Input Categories to Test

- Empty, null, omitted, and wrong types.
- Boundary lengths, huge arrays, deep nesting.
- Unicode normalization, combining marks, confusables.
- Quotes, newlines, NUL bytes, control characters.
- Shell metacharacters, spaces, wildcards, leading dashes.
- URL schemes, userinfo, encoded hosts, redirects, IPv4/IPv6 forms.
- Path separators, absolute paths, drive letters, symlinks.
- Duplicate JSON/YAML keys, unknown fields, type tags.
- Large compressed archives, nested archives, decompression bombs.
- Expression depth, arithmetic overflow, and pathological regexes.
- Webhook replay, duplicate event IDs, and malformed signatures.

### Useful Properties

- Invalid inputs are always rejected, never turning into commands.
- Canonicalization is deterministic and idempotent per contract.
- Resource authorization does not alter across equivalent input representations.
- Serializer round-trips preserve domain meaning.
- No payload writes outside allocated workspaces.
- URL policy stops redirects from reaching forbidden addresses.
- Identical idempotency keys/payloads never duplicate side effects.
- Rejected requests never issue privileged grants.

Run fuzzing in test environments with resource caps and zero production credentials/targets.

## 27. Template Injection and Output Encoding Across File Formats

IDPs generate many formats, each with its own parser rules.

| Output | Concatenation Risk | Preferred Approach |
| --- | --- | --- |
| YAML | Newline/indent/tag/type interpretation | YAML serializers and schemas |
| JSON | Quoting/escaping, duplicate fields | JSON serializers and DTOs |
| Shell script | Metacharacters/expansion | Avoid generating commands from input; argv/APIs |
| CI workflow | Expression/command injection | Reusable workflows + typed inputs |
| Terraform/HCL | Expression/provider behavior | Module registry + typed variables + plan policy |
| HTML | Script/attribute injection | Autoescaping/sanitizers/CSP |
| SQL | Query grammar injection | Prepared statements |
| Dockerfile | Instruction injection | Fixed base templates, allowlisted build args |
| Kubernetes YAML | Privilege/resource injection | Typed manifests + admission policies |
| .env | Newline/key injection/secret exposure | Secret bindings and serializer/format rules |

### Re-Parse Generated Outputs

After rendering, parse outputs with standard parsers and enforce semantic policies. For CI workflows, check job permissions and command contexts; for Kubernetes, check `securityContext`, `hostPath`, `serviceAccount`, and RBAC; for Terraform plans, check resources/actions. **Syntactic validity is not security approval.**

## 28. Regexes and Parsers: Avoid Hand-Rolling Validators for Complex Grammars

Regexes suit simple service slugs or token formats, yet must never be hand-rolled to validate shell commands, URLs, SQL, YAML, or complex expressions.

### Tool Selection Guidelines

- Standard parsers/serializers per language.
- Schema validators with clear type semantics.
- Runtime-matching URL parsers followed by resolved-destination policy checks.
- SQL driver parameter binding.
- Process APIs instead of shell parsers.
- Minimal AST-based expression grammars with constrained evaluators.
- Filesystem path APIs, never string prefixes alone.
- Policy engines for domain/resource authorization.
- CPU/time caps to prevent ReDoS or parser exhaustion.

### A Common Path-Prefix Bug

If a workspace is `/work/app`, checking `path.startsWith("/work/app")` erroneously accepts `/work/application-secret`. Compare **path segments/canonical resolved paths**, not raw text prefixes. On Windows, also account for drives, UNC paths, and casing rules.

## 29. Regex Denial of Service and Input Resource Limits

Poorly constructed regex patterns can consume excessive time on crafted inputs. Forms/APIs shared across many teams can suffer accidental or intentional abuse.

### Defenses

- Prefer linear-time regex engines or bounded execution.
- Avoid dangerous nested quantifiers/backtracking.
- Cap input lengths prior to regex matching.
- Set timeouts/CPU budgets where engines support them.
- Never allow user-supplied arbitrary regexes on privileged backend paths without sandboxing.
- Rate-limit by actor/tenant.
- Cap payloads, collection counts, recursion depths, and response sizes.
- Monitor p95/p99 validation latency and rejected payload sizes.
- Return clear fallback/error codes when validation times out.

A service slug validator should stay dead simple—for instance, ASCII character allowlists plus length bounds. Never turn a service name field into an arbitrary pattern engine.

## 30. Webhooks and External Events: Never Let Payloads Become Commands

Integrations receive events like `repository.created` or `pull_request.approved` and trigger provisioning/deployment. Even signed payloads remain **external data**.

### Processing Flow

1. Verify signatures/authentication per provider contract.
2. Check timestamps/event IDs and replay protection.
3. Data-only parsing and schema/version validation.
4. Resolve tenant/repository/service from verified installation identity.
5. Verify actor/event permission to initiate the operation.
6. Map events to allowlisted internal capabilities.
7. Generate operation IDs/idempotency records.
8. Enqueue work; never execute commands inside webhook handlers.
9. Workers revalidate policies/approvals prior to side effects.
10. Audit event refs, mappings, decisions, and provider outcomes.

**Never accept a command field inside a webhook and run it.** Provider signatures prove event origin under that transport contract, not that the event holds authority to trigger arbitrary IDP actions.

## 31. Secrets in Inputs and Command-Line Arguments

Some tools accept passwords/tokens via CLI arguments, risking leaks in process listings, logs, crash dumps, or CI traces.

### Preferences

- Workload identities over static credentials.
- Secret manager references and brokers.
- Tightly permissioned file descriptors/secret mounts if supported by tools.
- Mask/redact logs and error outputs.
- Keep secrets out of template parameters and generated repositories.
- Never record secrets inside plan/operation records.
- Avoid CLI flags carrying secrets whenever alternatives exist.
- Rotate credentials when exposure is suspected; removing from source does not revoke tokens.
- Separate secret access from untrusted build code.

### If a Tool Supports Only CLI Secret Flags

Evaluate process isolation, visibility, runner hosts, logging/auditing, and lifetimes. Use dedicated runners, short-lived grants, and immediate post-operation cleanup. Document this limitation in threat models; never claim log masking alone fully protects secrets.

## 32. Error Handling: Reject Safely and Tell Developers How to Fix

Validation failures need stable error codes, fields/paths, and remediation steps—without leaking stack traces or secrets.

### Illustrative Response

~~~json
{
  "error": {
    "code": "INPUT_VALUE_NOT_ALLOWED",
    "message": "Runtime value is not in the list of supported options.",
    "field": "runtime",
    "allowedValues": ["node-lts", "python-supported"],
    "operationId": "op-6150",
    "retryable": false
  }
}
~~~

Example does not reflect a real API.

### UX Rules

- Specify field/path and valid constraints.
- Never echo raw dangerous payloads into HTML/logs.
- Distinguish validation, authorization, policy, provider, and internal errors.
- Return request/operation IDs for support lookups.
- Never disclose existence of resources in other tenants.
- Advise retry only for retryable failures; bad inputs should not invite blind retries.
- When failures are backend-side, do not ask developers to randomly tweak inputs.
- Omit stack traces, filesystem paths, and environment secrets.
- Emit telemetry with reason codes and field categories without raw secrets.

## 33. Audits and Telemetry for Input-to-Execution

Investigations require knowing **where a value originated, how it was normalized, which policy applied, and which sink ran**. Yet audits must avoid retaining full raw user payloads indiscriminately.

### Suggested Event Fields

- Request ID/operation ID.
- Actor identity and tenant/service context.
- Source channel: portal, API, CLI, GitOps, webhook.
- Schema/version and capability.
- Field names and validation outcomes.
- Canonical target/resource identity.
- Execution sink category or adapter/action ID.
- Policy version/decision/reason codes.
- Grant identity/scope reference (never the token).
- Runner/provisioner ID and artifact digest if applicable.
- Provider resource IDs/results.
- Timestamps, duration, retries/attempts.
- Correlation/trace IDs.

### Never Log

- Raw passwords, API tokens, private keys.
- Sensitive query strings/`Authorization` headers.
- Full form payloads when sensitive data is present.
- Private repository/source contents beyond strict need.
- Secret values from Terraform outputs or environments.
- Webhook signing secrets.

Structured telemetry can track **input rejection rates by field/reason/source channel**, blocked sink events, privileged grant counts, and p95 validation/execution latency. This improves the product without justifying long-term retention of sensitive payloads.

## 34. Remediation Workflow When an Injection Path Is Discovered

If a form/API field is found reaching a shell/eval/privileged API:

1. Identify the source and every reachable sink, including downstream wrappers.
2. Locate code paths, template/API versions, and component owners.
3. Inspect execution-time privileges of involved processes/runners.
4. Temporarily disable the capability/field or constrain the sink if risk is active.
5. Check logs/audits for affected requests and resource effects.
6. Revoke/rotate potentially exposed credentials.
7. Replace string execution with typed APIs or unprivileged sandboxes.
8. Add schema validation, canonicalization, and sink-specific safeguards.
9. Run regression tests with injection payloads and negative cases.
10. Inspect templates/repositories already generated from the flawed version.
11. Reconcile created resources/permissions/side effects.
12. Ship fix, monitor, and close incident once evidence confirms.

**Never patch only a frontend regex.** Defenses must live at backends/sinks; clients can always be bypassed or bypassed via direct API calls.

## 35. Sink-Specific Testing: One Generic Suite Is Insufficient

| Sink | Critical Tests |
| --- | --- |
| Shell/process | Metacharacters, leading dashes, spaces, newlines, argv boundaries |
| SQL | Quotes, comments, encodings, parameter binding, row authorization |
| Template | Expression payloads, include paths, raw interpolation, recursion |
| Expression evaluator | Forbidden functions, object access, AST depth, timeouts |
| URL/network | Schemes, private IPs, redirects, DNS shifts, userinfo |
| Filesystem | Traversal, symlink escapes, UNC/drive paths, prefix confusion, races |
| YAML/JSON | Duplicate keys, unknown fields, tags, type coercion, depth |
| HTML/DOM | Script/attribute contexts, unsafe protocols, message origins |
| CI workflow | Newline/expression injection, job permissions, secret exposure |
| IaC | Dangerous resources/roles, arbitrary modules, local-exec/providers |
| Webhook | Invalid signatures, replay, cross-tenant resources, duplicate events |
| Logging | Newlines, ANSI/control chars, secret redaction, oversized inputs |

### Full-Pipeline Testing

- Submit payloads through the portal.
- Call the API directly with the same payloads.
- Commit manifests in Git for the GitOps controller.
- Dispatch test webhooks through the integration gateway.
- Run workers using real test-environment identities.
- Confirm zero out-of-scope side effects.
- Verify audit/reason codes and error UX.
- Re-run tests across upgrades/schema migrations.

The goal is ensuring **every entry point traverses the same backend contract**, not merely the form UI.

## 36. Anti-Patterns to Eliminate from Golden Paths

- Concatenating form command fields into shells.
- Running script fields under provisioning tokens.
- Using `eval()` for simple conditions/expressions.
- Compiling template sources from user input.
- Rendering unsanitized catalog descriptions via `innerHTML`.
- Concatenating search/filter strings into SQL queries.
- Fetching user-entered URLs from backends holding wide network identities.
- Dynamically importing request-selected package names/paths.
- Binding YAML/JSON requests directly onto privileged domain entities.
- Interpolating CI workflow inputs into run scripts.
- Applying raw IaC DSL under cloud admin rights.
- Validating file paths with string prefix checks.
- Extracting archives without symlink/path checks.
- Turning webhook payloads into shell commands.
- Trusting untrusted build cache outputs in privileged runners.
- Accepting client-submitted `approved=true`, `ownerTeam`, or `skipPolicy`.
- Passing secrets via CLI arguments or generated files.
- Converting scanner errors/validation timeouts into success.
- Echoing raw malicious payloads in error responses.

### Corresponding Replacements

| Anti-Pattern | Golden-Path Primitive |
| --- | --- |
| Arbitrary commands | Typed capabilities/actions |
| User scripts in privileged runners | Unprivileged sandboxes + validated proposals |
| Raw template expressions | Schema-backed data bindings |
| SQL concatenation | Prepared queries |
| Arbitrary URL fetches | Provider references + egress brokers |
| User-selected module paths | Approved catalog component IDs/digests |
| Raw IaC applies | Approved modules + plan/policy/apply workflows |
| Free-form resource targets | Canonical service/resource identities |
| Shared admin tokens | Workload identities + scoped grants |
| Client-supplied approvals | Backend policies and reviewer records |

## 37. End-to-End Acceptance Matrix

| Scenario | Expected Result |
| --- | --- |
| Service name contains shell metacharacters | Rejected by schema or stored as literal data; never runs commands |
| Runtime outside enum | Backend rejects even if client skips validation |
| Request adds `ownerTeam` field | Disallowed field rejected/ignored per contract; owner resolved server-side |
| Description contains HTML | Rendered as text or sanitized per rich-text policy |
| Template input contains expression syntax | Never compiled/executed as template syntax |
| Template selects arbitrary include path | Backend rejects paths outside bundle |
| `postCreateCommand` sent via API | No generic executor; rejected or routed to capability review |
| SQL filter has comments/quotes | Parameterized query preserves literal data |
| Non-allowlisted sort column | Rejected/falls back per contract; never concatenated into SQL |
| URL targets metadata endpoint | Egress/SSRF policy blocks |
| URL redirects to private IP | Redirect hops revalidated and blocked |
| Archive contains path traversal | Safe extractor rejects |
| Archive has symlink escape | Writes nothing outside workspace |
| JSON has duplicate keys/type coercion | Parser/schema handles deterministically or rejects |
| YAML has custom object tags | Data-only parser rejects |
| Workflow input has newlines/expressions | Never becomes shell source |
| IaC request carries arbitrary `local-exec` | Policy blocks |
| Uncataloged dynamic package name | Not loaded/installed |
| Valid webhook signature, wrong tenant | Authorization denies operation |
| Webhook replay | Causes no duplicate side effects |
| Client sends `approved=true` | Backend ignores as approval |
| Developer alters `serviceRef` to another team | Cross-tenant authorization DENIES |
| Path canonicalization differs on Windows/Linux | Consistent contract; rejects ambiguity |
| Regex validator hit by pathological string | Timeout/bounds stop resource exhaustion |
| Error leaks raw token | Redaction tests fail, blocking release |
| Portal validation bypassed | Backend/sinks still block |
| Provisioner timeout | Explicit operation state/reconciliation; no blind retries |
| Runner holds provisioning secrets | Isolation policies/tests catch it |
| Scanner unavailable | Never converted to PASS |
| Template output generates over-privileged workflow | Generated-output policy blocks |
| Policy schema bumps version | Migrated/tested without silent privilege creep |
| Audit logs input events | Records fields/reasons/sources without secret leaks |
| CLI and GitOps send same request | Identical backend validation/authorization semantics |

### Given–When–Then

**Given** a developer types a command string into a service-creation form, **when** the backend receives the request, **then** the API never forwards that string to a generic shell executor; only defined capabilities can run.

**Given** a service description contains HTML/JavaScript, **when** the catalog renders content, **then** the browser renders safely for that context without executing scripts.

**Given** a validly signed webhook referencing a repository in another tenant, **when** mapped to an operation, **then** authorization blocks before issuing grants or calling providers.

**Given** a syntactically valid URL redirecting to a private metadata address, **when** the backend fetches it, **then** SSRF policies validate every hop and block the request.

**Given** a template generating a CI workflow from user inputs, **when** generated outputs are inspected, **then** policy detects inputs entering command/expression contexts and blocks release absent safe handling.

**Given** a request carrying an out-of-schema owner/status field, **when** the backend parses/maps the domain object, **then** clients cannot self-assign ownership or approval states.

**Given** a capability invoked from portal, CLI, and GitOps, **when** identical actor/target/payload are evaluated, **then** the backend applies identical validation, authorization, and policy semantics.

## 38. Measuring Input-to-Execution Protection Quality

| Metric | How to Measure | Meaning |
| --- | --- | --- |
| **Schema validation coverage** | % of public input contracts with versioned schemas and backend validation | Are any input paths uncontrolled? |
| **Source-to-sink coverage** | % of execution sinks with reviews/tests/guardrails | Any unevaluated taint paths? |
| **Arbitrary execution surface** | Count of remaining generic command/script/eval endpoints/fields | Is blast radius shrinking? |
| **Rejected unsafe input rate** | By field/reason/source channel | Where are UX gaps or misuse? |
| **Backend bypass attempts** | Direct API/Git/CLI requests blocked | Frontend-only enforcement gaps? |
| **Sink-block events** | Denials by shell/network/file/API guardrails | Are guardrails active? |
| **False rejection/appeal rate** | Valid inputs mistakenly rejected | Are schemas overly strict? |
| **Validation latency** | p50/p95/p99 by payload/validator | Do checks slow self-service? |
| **SSRF/path traversal test pass rate** | Security regression tests | Do boundaries hold? |
| **Privileged grant exposure** | Grants issued post-validation and lifetimes | Do inputs trigger overly broad rights? |
| **Generated artifact policy coverage** | Template outputs/CI/IaC verified | Is generated code missed? |
| **Time to remediate injection finding** | From discovery to deployed fix | Is response effective? |

Do not optimize by driving rejection rates as low as possible. High rejection may indicate bad schemas; near-zero rejection may mean missing detection. Judge by **coverage, correctness, false positives, bypasses, and side-effect evidence**.

## 39. Rollout Roadmap for IDPs

### Phase 1 — Inventory Inputs and Execution Sinks

List portal/API/CLI/Git/webhook inputs, template fields, generated outputs, and shell/SQL/template/eval/URL/file/privileged API call sites. Assign owners and trust boundaries.

### Phase 2 — Remove Generic Executors from Golden Paths

Replace common command/script fields with capability APIs, enums/profiles, typed inputs, and operation contracts. Separate build runners from provisioning identities.

### Phase 3 — Schemas, Canonicalization, and Sink-Specific Safeguards

Standardize backend input schemas, validate types/bounds/cross-field invariants, and apply context-appropriate serializers/parameterization/argv/path/URL controls.

### Phase 4 — Generated-Output and Extension Reviews

Scan template outputs, CI/IaC, dynamic imports, and hooks. Where extension code is unavoidable, enforce sandboxes, permission manifests, scoped grants, and approvals.

### Phase 5 — Strengthen Testing and Observability

Add taint analysis, fuzzing, negative tests, source-to-sink tracing, audit reason codes, and bypass/false-reject metrics.

### Phase 6 — Lifecycle and Incident Response

Revalidate when schemas/templates/policies change; rotate credentials on suspected exposure; trace generated services; reconcile resource side effects and update golden paths.

**First priority:** inputs reaching high-privilege sinks such as provisioner shells, CI workflows holding deploy tokens, control-plane URL fetches, and backend template/eval engines. Close these paths before fine-tuning low-risk fields.

## 40. Checklist Before Launching Self-Service Forms or APIs

- [ ] All input sources inventoried: portal, API, CLI, GitOps, webhooks, templates, and integrations.
- [ ] Execution sinks identified with clear owners.
- [ ] Zero generic shell/command executors in standard golden paths.
- [ ] Capability APIs accept versioned schemas with types, enums, bounds, and safe defaults.
- [ ] Backends validate independently of clients.
- [ ] Unknown fields and mass assignment handled explicitly.
- [ ] Canonicalization applied consistently prior to authorization and storage.
- [ ] Authorization verifies actor/component/action/resource/environment.
- [ ] Client-declared owner/team/approval/role fields never trusted.
- [ ] Shells replaced with APIs; unavoidable processes use fixed executables and separate argv.
- [ ] Never pass untrusted inputs to shell/eval.
- [ ] SQL uses parameter binding; dynamic identifiers allowlisted.
- [ ] Template sources verified and inputs passed strictly as data bindings.
- [ ] Templates never compiled/evaluated from user input.
- [ ] Generated YAML/JSON/CI/IaC serialized, re-parsed, and checked against semantic policy.
- [ ] Dynamic imports/packages resolved from catalog and digest-pinned.
- [ ] Filesystem paths enforce containment, symlink blocks, and archive limits.
- [ ] URL fetches enforce scheme/host/IP/redirect/egress policies against SSRF.
- [ ] Deserialization is data-only with type limits and depth/size bounds.
- [ ] Frontend rendering enforces contextual escaping/CSP/origin controls.
- [ ] Logs/error messages are redacted, structured, and never echo secrets.
- [ ] Webhooks verify signatures, freshness, tenant/resource authorization, and idempotency.
- [ ] Provisioners never run PR/template-generated scripts with admin credentials.
- [ ] Unavoidable user-defined code runs sandboxed with zero privileged tokens.
- [ ] Secrets flow via brokers/references; never in command args or generated repos.
- [ ] Source-to-sink reviews/taint analysis and negative tests exist.
- [ ] Fuzzing tests encodings, Unicode, paths, URLs, parsers, and resource limits.
- [ ] API/portal/CLI/GitOps enforce identical validation and policy semantics.
- [ ] Operation IDs, audits, and error reason codes exist.
- [ ] Runbooks cover injection, SSRF, credential exposure, and resource side effects.
- [ ] Metrics track coverage, bypasses, false rejects, validation latency, and remediation.
- [ ] Regression tests cover template/schema versions and generated outputs.

## 41. Conclusion

**Limiting arbitrary code execution from forms and user parameters** is a core design requirement for an Internal Developer Platform. Seemingly benign fields—service names, repository URLs, runtime options, or post-create settings—can flow into template engines, shells, CI workflows, IaC, network clients, or privileged APIs. If data gets concatenated into interpreters or executed with control-plane authority, one small input can have massive impact.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, golden paths should capture developer needs as **typed capabilities and verifiable schemas**, enabling backends to validate actors, canonical targets, policies, and side effects prior to execution. Templates use data bindings, queries use parameterization, processes use argv/APIs, URLs flow through egress brokers, files use path-safe primitives, and any extension code runs inside privilege-bounded sandboxes.

When user-defined code cannot be eliminated entirely, platforms must trace paths from source to sink, constrain runtime identities, isolate filesystems/networks, test negative cases, and audit every operation. **Keep user data as data; translate intent into structured capabilities; issue and enforce execution privileges separately at the point of side effects.** That is how an IDP preserves self-service without turning forms, APIs, or templates into arbitrary code-execution gateways.
