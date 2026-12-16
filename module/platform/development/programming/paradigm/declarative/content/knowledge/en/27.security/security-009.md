# Controlling Schemas, Configuration Sources, and Loaded Extensions

A declarative system typically receives specifications from multiple sources: schemas defining data structures, configuration files describing desired state, environment variables supplying deployment values, and extensions/plugins adding DSL functions or operators. Together, these determine which data the engine may understand, which configurations it may read, and which capabilities it may execute.

If a system blindly trusts every schema, configuration, or plugin it receives, an untrusted source can alter semantics, escalate access rights, load unsafe code, or cause instances to run divergent rule versions. Security must therefore start before compilation and execution: establish trusted sources, verify integrity, restrict capabilities, manage versions, and record provenance.

This lesson focuses on three boundaries: schemas govern which data contracts are accepted; configuration sources govern who determines runtime values; extension loading governs which code or functions may enter the engine. These three boundaries relate closely without substituting for one another. A valid schema does not prove caller authorization; a successfully parsed configuration does not prove its source is trusted; a validly signed plugin does not automatically guarantee safe behavior.

## 1. Define Trust Boundaries Before Designing

A DSL service may ingest inputs from:

- API clients or end users.
- Tenant-specific configurations.
- Repositories or artifact registries.
- Environment variables and command-line arguments.
- Secret managers.
- Database schema registries.
- Plugin catalogs or package repositories.
- Build pipelines and deployment controllers.

Each source has distinct trust levels and rights. For example, users may submit filter expressions over a set of public fields without being allowed to alter system schemas, enable new extensions, or modify tenant policies.

Map out the boundaries explicitly:

~~~text
Untrusted request
      |
      v
Input validation / DSL parser
      |
      v
Tenant policy + approved schema
      |
      v
Configuration snapshot
      |
      v
Approved extension registry
      |
      v
Compiler / planner / executor
~~~

Every arrow is a verification point. Never let requests arbitrarily select schema paths, class names, plugin URLs, or execution privileges.

## 2. Schemas Are Data Contracts, Not Authorization Mechanisms

Schemas describe data structure and types:

- Which fields exist.
- Each field's type.
- Whether fields are nullable.
- Element types inside collections.
- Constraints such as min/max, format, or cardinality.
- Versions and compatibility rules.

For example, an `Order` schema might expose `status`, `total`, and `createdAt`. Omitting `internalRiskScore` from the DSL schema prevents expressions from accessing it through normal channels.

However, schema validation does not replace authorization. A field may be exposed in the schema while only certain principals may read it. Access rights must be verified server-side by identity, tenant, resource, and action.

Separate:

1. Schema validation: does data conform to structure and types?
2. Name resolution: does the symbol exist in the schema context?
3. Authorization: is the caller permitted to use that symbol or operation?
4. Runtime validation: do permissions and data conditions still hold at execution time?

Never infer permission solely because a field exists.

## 3. Use Schema Allowlists Instead of Open Reflection

Exposing an application's entire object graph to a DSL via reflection is dangerous. Expression authors could accidentally or intentionally access:

- Internal fields or secret data.
- Lazy relations triggering unexpected queries.
- Getters with side effects or service calls.
- Class metadata, methods, or objects never meant for the DSL.
- Cyclic relationships causing deep resolution or serialization loops.

Instead, define public schemas via an explicit allowlist:

~~~yaml
schemaId: commerce.order-filter
version: 3
fields:
  id:
    type: String
    readable: true
  status:
    type: OrderStatus
    readable: true
  total:
    type: Money<VND>
    readable: true
  internalRiskScore:
    exposed: false
~~~

This is an illustrative schema. Public schemas should expose only fields and operations actually needed by the DSL. Never auto-expose newly added domain-object fields.

## 4. Schemas Need Versions and Compatibility Policies

Schemas evolve over time:

- Adding optional fields.
- Removing fields.
- Changing types.
- Changing nullability.
- Changing enum values.
- Changing meaning or units.

Not every change is compatible. Adding an optional field may remain compatible with older readers; changing `Money` to `Decimal` or altering nullability often breaks saved expressions.

Each compiled specification or saved expression should reference a schema version. At execution time, the engine checks whether the current schema is compatible with the compile-time version. If not, recompile via an explicit migration or reject with diagnostics.

Never silently reinterpret old expressions under a new schema when semantics may have shifted.

## 5. Distinguish Schema Version from Schema Content Hash

A version is a change-management label; a content hash verifies exact contents. Two schemas might accidentally share a version number due to a release error while differing in contents. Conversely, a schema might be serialized with reordered fields without changing semantics.

Compiled artifacts can record:

- Schema ID.
- Schema version.
- Canonical schema hash.
- Language version.
- Extension registry fingerprint.
- Compiler version.

Canonicalization must be deterministic: key order, whitespace, and formatting should not change hashes if semantics stay identical. Yet canonicalization must never erase meaningful differences such as required flags, nullability, enum sets, or field visibility.

## 6. Validate Schemas Before Use

Schema registries or loaders should verify:

- The schema parses cleanly.
- The schema conforms to a trusted meta-schema or schema definition.
- IDs and versions do not conflict.
- References point only to permitted schemas.
- Reference cycles outside policy are absent.
- Size, depth, and field counts stay within budgets.
- Types, formats, and constraints fall within supported sets.
- Canonical hashes match published metadata.
- Signatures/provenance are valid if schemas arrive as external artifacts.

Invalid schemas must be rejected before compiling queries. Never silently ignore unrecognized constraints, as that can weaken validation.

## 7. External Schema References and Unintended Access Risks

Schemas may reference other schemas. If a loader fetches arbitrary URLs from schema inputs, it can introduce SSRF or unauthorized file/network access.

Controls:

- Resolve references only from allowlisted registries or namespaces.
- Disallow arbitrary request-supplied URLs/paths.
- Disable remote reference resolution by default.
- Cap reference counts, depth, and total graph size.
- Detect cycles.
- Cache by immutable version/hash.
- Record provenance for every dependency.

Where remote registries are required, use preconfigured endpoints, verify TLS and registry identity, and enforce timeouts, response size limits, and network policies.

## 8. Schema Validation Does Not Replace Per-Boundary Input Sanitization

A schema can verify `total` is a `Decimal` and `status` is an enum, yet you still must control:

- String length and character policies.
- Numeric ranges and overflow.
- Collection sizes.
- Nested object depth.
- Encoding and Unicode normalization.
- Format parser resource costs.
- Unknown fields.

Do not rely on schemas solely for type checking while permitting huge payloads or unbounded nesting. Validation itself needs resource budgets to prevent memory/CPU exhaustion.

For JSON payloads, explicitly decide whether unknown properties are rejected, ignored, or retained. For security configurations, rejecting unknown fields is generally safer because typos like `requireSignature` could silently weaken policy enforcement.

## 9. Configuration Sources Are Also a Trust Boundary

Applications typically merge configuration from multiple sources:

~~~text
Built-in defaults
      |
      v
Configuration file
      |
      v
Environment variables
      |
      v
Command-line arguments
      |
      v
Runtime configuration service
      |
      v
Effective configuration
~~~

This illustrates one precedence order, not a universal rule for all systems. What matters is declaring which sources may override which, who can edit them, and when changes take effect.

Lower-trust sources must never override security policies managed by higher-trust sources.

## 10. Precedence Does Not Mean Trust

Precedence answers only which value wins when multiple sources define the same key. It does not prove the winning source is authorized to set that key.

Examples:

- Environment variables may override log levels.
- Tenant configs may pick locales or page sizes within bounds.
- Tenant configs must not override system-wide authorization policies.
- User requests must not enable unapproved extensions.
- Secrets must come exclusively from secret managers or explicitly governed sources.

Partition configuration keys by ownership and sensitivity:

| Category | Examples | Authoritative Source |
|---|---|---|
| Presentation | Locale, display format | User/tenant within bounds |
| Workload | Page size, feature preferences | Tenant policy |
| Operations | Log level, timeouts | Operator/deployment |
| Security policy | Allowed fields, extension allowlists | Security/platform owner |
| Secrets | API keys, private credentials | Secret manager |
| Immutable identity | Service ID, environment ID | Deployment/platform |

Never use one blanket precedence chain for every key category.

## 11. Attach Provenance to Configuration Values

Effective configuration shows only final values. For investigations, you need to know where values originated:

~~~text
effective:
  query.timeout = 2s
  source = deployment environment
  config_version = cfg-104
  changed_by = release pipeline
  loaded_at = timestamp
~~~

Provenance can capture:

- Source name/type.
- Source version or revision.
- Actor or deployment identity.
- Load timestamp.
- Override chain.
- Validation result.
- Signature/hash.

Never place secret values in provenance. Record only secret references/versions or safe fingerprints per policy.

Provenance explains why a service uses a given timeout, schema, or plugin setting, and clarifies whether a change came from deployment, tenant configuration, or runtime config services.

## 12. Merging Configuration Requires Explicit Semantics

Different merge strategies produce vastly different outcomes:

- Scalars: usually replace the entire value.
- Maps/objects: recursively merge or replace whole objects.
- Lists: append, replace, or merge by key.
- Sets: union or replace.
- Nulls: delete key, assign null, or ignore.

Example:

~~~yaml
base:
  extensions:
    - core.equals
    - core.contains

tenant:
  extensions:
    - tenant.shipping-status
~~~

If lists append, the tenant receives both core and tenant extensions. If lists replace, the tenant may inadvertently drop core extensions. For security allowlists, merge semantics must be chosen explicitly and tested rather than relying on config-library defaults.

Certain keys should allow only narrowing permissions. For example, a tenant policy may remove fields from the allowed set without adding sensitive fields beyond the system-wide maximum policy.

## 13. Fail Closed on Security Configuration

When configuration contains invalid keys or unparseable policies, systems need deterministic behavior:

- Refuse startup or reload if core policies are invalid.
- Retain the last valid snapshot if operational policy permits and surface clear alerts.
- Never fall back to permissive defaults.
- Never ignore signature failures.
- Never silently ignore unknown security settings.

Failing closed does not require crashing the whole service on every config error. Keeping a valid last-known-good snapshot is acceptable, provided stale state is flagged, alerted, and bounded by a maximum staleness window.

## 14. Secrets Are Not Ordinary Configuration

Secrets such as API keys, passwords, private keys, and database credentials require dedicated lifecycles:

- Store in secret managers or governed vaults.
- Grant access by workload identity and least privilege.
- Never commit into source control or public config files.
- Never write into logs, traces, error messages, or metrics.
- Limit lifetimes and support rotation.
- Keep secrets out of cache keys and compiled ASTs.
- Never serialize secrets into debug dumps.

Configuration files should hold secret references rather than raw values wherever possible. When resolved, secrets should reside in memory only within required scopes and be guarded against accidental logging.

## 15. Secret Rotation and Reloading

When rotating a secret:

1. Secret manager issues a new version.
2. Authorized workloads fetch the new version.
3. Clients build or refresh credentials per lifecycle hooks.
4. Health checks confirm the new credential succeeds.
5. Old credentials are revoked per policy.

Never log secrets to prove rotation worked. Log secret versions/references and safe verification outcomes.

If transactions or connection pools hold older credentials, define how connections refresh. Rotation does not automatically take effect on open connections.

## 16. Signed Configurations and Artifact Integrity

When schema/config/plugin artifacts ship through pipelines, digital signatures or attestations help verify artifacts originate from accepted publishers and remain unmodified.

Conceptual workflow:

~~~text
Trusted build/release pipeline
          |
          v
Canonical artifact + metadata
          |
          v
Sign / attest
          |
          v
Artifact registry
          |
          v
Runtime verifies publisher + digest + policy
          |
          v
Load approved artifact
~~~

Signature verification must check trust roots, algorithm policies, key statuses, artifact digests, and bound metadata. Checking a signature without verifying publisher identity and artifact identity is insufficient.

A valid signature proves the artifact was signed by a trusted key under policy; it does not prove the contents are safe or bug-free. Reviews, testing, and least privilege remain necessary.

## 17. Controlling Configuration Sources in Deployment

Deployments need clear sources of truth:

- Reviewed infrastructure/deployment configurations.
- Authenticated and authorized runtime config services.
- Tenant configs scoped strictly to each tenant.
- Feature flags with owners, expirations, and audits.
- Security policies managed by authorized teams.
- Secrets referenced from secret managers.

Never allow applications to load files from request-supplied paths. Prevent tenants from altering global configs. Never allow feature flags to disable validation or authorization outside tightly controlled procedures.

## 18. Immutable Configuration Snapshots per Execution

If configuration changes between compilation and execution, a query might compile under schema/extension version A yet execute against registry B.

Capture an immutable configuration snapshot:

~~~text
Request accepted
      |
      v
Capture config snapshot C42
      |
      +--> schema version 8
      +--> extension registry hash H9
      +--> policy version 17
      +--> backend capability version 4
      |
      v
Compile and execute against C42
~~~

All stages of one logical operation should use the same snapshot or verify compatibility across stage transitions. If a snapshot expires or a dependency is urgently revoked, engines need cancellation/revalidation policies.

Snapshots support reproducibility and auditing; they do not replace re-checking authorization when privileges may have been revoked.

## 19. Extensions/Plugins Expand the Attack Surface

Extensions can add:

- DSL functions or operators.
- AST nodes and visitors.
- SQL renderers.
- Data source connectors.
- Custom serializers.
- Rule actions or controller hooks.

In-process extensions can hold privileges equal to the host application unless constrained. Untrusted plugins can read data, access networks/filesystems, exhaust CPU/memory, or tamper with the classpath.

Load only needed extensions, from approved sources, with explicit versions and capabilities. Never let DSL users supply arbitrary class names or URLs for runtime plugin loading.

## 20. Plugin Allowlists and Registries

Extension registries should be curated inventories:

~~~yaml
extensions:
  - id: core.equals
    version: 1.2.0
    artifact: registry.example/core-equals
    digest: sha256:...
    capabilities:
      - expression.operator
  - id: commerce.interval-overlap
    version: 2.0.1
    artifact: registry.example/commerce-interval
    digest: sha256:...
    capabilities:
      - expression.operator
      - sql.postgresql
~~~

This is an illustrative format, not a mandatory standard. Registries need:

- Stable extension IDs and namespaces.
- Exact versions or policy-approved version ranges.
- Artifact digests.
- Publisher identities.
- Capability lists.
- Dependency lists.
- Compatibility metadata.
- Approval and revocation statuses.

Reject extensions absent from the allowlist. Never resolve dependencies to `latest` at runtime, as identical deployments could load different versions over time.

## 21. Supply-Chain Security for Extensions

Before loading a plugin, verify:

- The artifact comes from an authorized registry.
- Its digest matches the approved artifact.
- Signatures/attestations are valid.
- Publisher keys remain trusted and unrevoked.
- Dependency graphs contain no banned packages.
- Versions comply with policy.
- Vulnerability/license policies pass.
- The artifact passed appropriate builds, tests, and reviews.

Lockfiles or immutable manifests make plugin sets reproducible. Never treat package names alone as identity, since artifacts under the same name can change contents.

If registries or networks are unreachable, never fall back to arbitrary replacements. Use cached artifacts only when digests/signatures remain valid and policy allows; otherwise, refuse to load.

## 22. Signatures Do Not Replace Sandboxes

Signatures verify origin and integrity. They do not constrain a plugin's runtime behavior.

A validly signed plugin can still:

- Contain security vulnerabilities.
- Make unexpected network calls.
- Read overly broad data.
- Spawn unbounded threads.
- Leak memory or file handles.
- Perform side effects outside its contract.

Combine publisher trust with capability limits, process isolation, resource quotas, reviews, and monitoring.

## 23. Java ClassLoaders Are Not Security Sandboxes

ClassLoaders manage namespaces and class versions; they do not form strong enough isolation boundaries for untrusted code. Plugins sharing the same JVM can generally access APIs and resources granted to the host process.

Appropriate measures:

- Load only trusted code inside the same process.
- Run untrusted extensions in separate processes/containers.
- Constrain filesystems, networks, identities, and syscalls at OS/container levels.
- Communicate over narrow data protocols between host and plugin processes.
- Enforce CPU/memory/time budgets.
- Maintain health checks, restarts, and termination policies.

Never treat hidden classes or package-private visibility as plugin security.

## 24. Capability-Based Extension APIs

Instead of handing plugins the entire application context, pass explicit capabilities:

~~~java
interface ExtensionContext {
    Clock clock();
    ApprovedDataReader dataReader();
    StructuredLogger logger();
}
~~~

This is an illustrative interface. Plugins receive only capabilities needed for their functions. Pure computation extensions receive no network clients, filesystems, or database connections.

Capabilities should:

- Carry explicit tenant/request scopes where required.
- Enforce host-side authorization.
- Apply timeouts and resource budgets.
- Prevent plugins from escalating privileges.
- Audit sensitive accesses.
- Maintain versioned contracts.

When plugins require data access, hosts should expose filtered, controlled APIs rather than generic repository objects.

## 25. Function Metadata and Effect Classification

Extension functions should declare metadata:

| Property | Meaning |
|---|---|
| ID/version | Stable identifier |
| Signature | Parameter and return types |
| Pure | Produces no side effects |
| Deterministic | Identical input/context yields identical output |
| Context-dependent | Depends on clock, principal, or environment |
| Capabilities | Required permissions |
| Backend support | Supported evaluators/renderers |
| Resource cost | Budget or complexity estimate |
| Null policy | Handling of null/missing values |

Optimizers can reorder, cache, or eliminate pure/deterministic functions per semantics. Functions reading clocks or calling networks must never be marked pure merely for optimization.

When a function has side effects, extract it into an explicit action command executed at an effect boundary with retry/idempotency policies.

## 26. Never Let DSL Input Control Class Loading

Expressions should reference only functions/operators registered in schemas/registries:

~~~text
commerce.overlaps(slot, requestedRange)
~~~

Disallow syntax like:

~~~text
invoke("some.package.Class", "methodName", arguments)
~~~

or accepting class names, file paths, or URLs from users to load at runtime. Doing so turns the DSL into arbitrary code execution and breaks allowlist/capability boundaries.

Extension names must resolve via the immutable registry of the configuration snapshot, never through open per-request reflection.

## 27. Plugin Dependency Graphs and Compatibility

Plugins may depend on other extensions or host APIs:

~~~text
commerce.shipping-rule
      |
      +--> core.expression-api >= 2
      |
      +--> commerce.address-types = 3.1
~~~

Loaders must verify:

- Dependencies exist.
- Version ranges are satisfied.
- Dependency graphs lack disallowed cycles.
- API contracts match.
- Plugin sets contain no ID collisions.
- Deterministic initialization ordering when dependencies exist.

Never allow plugins to override core operators with matching IDs. Collisions must fail registry loading or require approved namespacing/precedence.

## 28. Atomic Loading and Immutable Registries

Never partially mutate a registry while active requests read from it. A safe pattern:

1. Fetch manifests and artifacts into staging.
2. Verify signatures, digests, and dependencies.
3. Validate API compatibility and capabilities.
4. Initialize extensions inside controlled environments.
5. Run conformance/smoke tests.
6. Build a new registry snapshot.
7. Atomically switch traffic to the new snapshot.
8. Retain old snapshots for in-flight requests or rollback per policy.

If any required step fails, never publish a partial registry. Requests should run against a single consistent snapshot across their lifecycles.

## 29. Revocation and Handling Revoked Extensions

An extension may be revoked due to vulnerabilities or compromised publisher keys. Establish policies to:

- Reject new compilation requests using that extension.
- Invalidate compiled artifacts depending on it.
- Cancel or drain in-flight requests based on severity.
- Block loading cached artifacts whose digests are revoked.
- Deploy approved replacement versions.
- Audit operations executed under affected extensions.

Do not merely remove packages from registries and assume processes stop running already-loaded classes. Many runtimes cannot safely unload classes or plugins; process/container restarts may be needed to purge loaded code.

## 30. Resource Isolation for Plugins

Plugins can exhaust resources even without touching sensitive data. Enforce:

- CPU time or execution deadlines.
- Memory limits.
- Thread/task counts.
- Network call counts and byte limits.
- File descriptor and storage quotas.
- AST node or output size limits.
- Queue/concurrency limits.
- Cancellation and forced termination.

Limits must be enforced by a layer able to impose them. Self-reported counters inside plugins are useless if plugins bypass them. For untrusted code, process/container boundaries allow OS-level quotas.

## 31. Feature Flags and Extension Rollout Configuration

Feature flags can toggle extensions by tenant or environment. Require:

- Clear owners.
- Safe defaults.
- Explicit scopes and targeting rules.
- Expiration/cleanup dates.
- Audits of who changed flags.
- Rollout percentages where appropriate.
- Rollback procedures.
- Compatibility tracking with saved expressions.

Never use feature flags to bypass authorization or signature checks. If flags change semantics of saved expressions, versions or snapshots must record which flag states applied at compile/execution time.

## 32. Auditing and Provenance for Schemas, Configs, and Extensions

For every load or modification, record:

- Artifact ID and version.
- Digest/hash.
- Publisher/source identity.
- Signature verification outcome.
- Actor/deployment identity.
- Approval/change reference.
- Load timestamp and active snapshot ID.
- Dependency versions.
- Validation outcome.
- Rollback/revocation events.

Audits need not contain raw secrets or full plugin binaries. Capture metadata sufficient to reproduce artifacts and trace origins.

## 33. Java Example: Registering Only Approved Extensions

Pseudocode:

~~~java
ExtensionManifest manifest = manifestStore.load(extensionId);

approvalPolicy.requireApproved(manifest.id(), manifest.version());
signatureVerifier.verify(manifest.artifact(), manifest.signature());
digestVerifier.requireMatch(manifest.artifact(), manifest.sha256());
compatibilityChecker.requireCompatible(manifest, hostApiVersion);
capabilityPolicy.requireAllowed(manifest.capabilities());

Extension extension = trustedExtensionLoader.load(manifest.artifact());
extensionRegistryBuilder.register(manifest.id(), manifest.version(), extension);
~~~

This pseudocode illustrates verification order, not specific library APIs. In production, verification must cover the exact bytes loaded; avoid checking a file once and then loading a swapped file later. Publish registries only after all staging steps succeed.

## 34. Example Policy Configuration with Provenance and Versioning

~~~yaml
configuration:
  id: declarative-runtime
  version: 42
  schema:
    id: commerce.order-filter
    version: 3
    digest: sha256:...
  extensions:
    allowlist:
      - core.equals@1.2.0
      - commerce.interval-overlap@2.0.1
  security:
    rejectUnknownFields: true
    allowDynamicClassLoading: false
    requireSignedExtensions: true
  provenance:
    source: deployment-release
    revision: release-2026-12-09
~~~

This is an illustrative example. Security policies should be governed by authorized sources, validated against trusted schemas, and protected against tenant overrides on keys like `allowDynamicClassLoading` or `requireSignedExtensions`.

## 35. Testing Schema and Configuration Security

Tests should cover:

- Valid and invalid schemas.
- Fields outside the allowlist.
- Unknown properties and nullability.
- Out-of-registry references and reference cycles.
- Schema version/hash mismatches.
- Breaking schema migrations.
- Configuration precedence across key classes.
- Tenant configs attempting to override global security policies.
- List/object merging and null semantics.
- Invalid security keys failing closed.
- Secrets absent from logs, traces, and errors.
- Provenance preserved across reloads.
- Snapshots remaining immutable within logical operations.

Fuzz parsers/schema validators and verify resource limits with deep/large inputs. Integration tests should prove runtime actually enforces approved schema/config snapshots.

## 36. Testing Extension Loading and Supply Chain

Test cases to verify:

- Allowlisted extensions with valid signatures.
- Artifact digest mismatches.
- Invalid signatures or revoked keys.
- Untrusted publishers.
- Missing dependencies or version conflicts.
- Extension ID collisions.
- Incompatible host APIs.
- Capabilities exceeding policy.
- Plugin initialization failures.
- Plugins breaching CPU/memory/deadlines.
- Staging failures leaving the active registry intact.
- Rollbacks to valid snapshots.
- Revocations blocking new loads and invalidating matching compiled artifacts.

Tests must verify the checked bytes are the exact loaded bytes. Also test unavailable registries/networks to confirm the system never substitutes unapproved packages.

## 37. Common Design Mistakes

- Using reflection to expose entire domain objects to DSLs.
- Treating a valid schema as permission to read fields.
- Failing to version schemas and extension registries.
- Resolving schema references from arbitrary URLs/paths.
- Using one precedence chain for all configuration keys.
- Letting tenants override system-wide security policies.
- Merging allowlist lists with undefined semantics.
- Falling back to permissive defaults when security configs fail to parse.
- Storing secrets in config files, logs, or compiled artifacts.
- Checking signatures without verifying publishers and digests.
- Treating signed plugins as safe code.
- Treating Java ClassLoaders as sandboxes.
- Accepting class names or plugin URLs from requests.
- Resolving dependencies to `latest` at runtime.
- Publishing updated registries piecemeal.
- Lacking extension revocation/rollback mechanisms.
- Leaving plugin resource usage unbounded.
- Caching compiled plans without schema/policy/registry versions.

## 38. Checklist for Controlling Schemas, Configs, and Extensions

Before shipping an engine to production, confirm:

1. Do public schemas explicitly allowlist fields and types?
2. Are schema validation, name resolution, and authorization separated?
3. Do schemas have IDs, versions, canonical hashes, and compatibility policies?
4. Do external references resolve only from permitted registries/namespaces?
5. Are inputs bounded by size, depth, cardinality, and parsing cost?
6. Do config keys have separate owners, sensitivities, and source precedence?
7. Are tenant/user configs prevented from altering global security policies?
8. Are merge semantics defined for scalars, maps, lists, and nulls?
9. Are secrets stored in secret managers and redacted?
10. Does provenance track source, revision, actor, and active snapshots?
11. Are config snapshots immutable across single logical operations?
12. Do extensions have allowlists, namespaces, exact versions, and digests?
13. Are signatures, publishers, and dependency compatibility verified?
14. Are plugin capabilities restricted under least privilege?
15. Is untrusted code isolated via process/OS boundaries?
16. Is dynamic class loading from DSL inputs forbidden?
17. Is registry loading atomic with rollback and revocation support?
18. Are plugin CPU/memory/network/output budgets enforced?
19. Do schemas/configs/extensions have audits and conformance tests?
20. Do compiled artifacts bind schema, policy, and registry fingerprints?

Controlling schemas, configuration sources, and extension loading forms the security foundation of a declarative engine. Schema allowlists constrain exposed structures and symbols; authorization decides which principals may use them; configuration provenance tracks where values originated; immutable snapshots keep semantics consistent; and extension registries govern which code may participate. Combining versioning, signature/digest verification, capability limits, isolation, auditing, and rollback allows engines to extend DSLs without turning configuration or plugins into trust-boundary bypasses.
