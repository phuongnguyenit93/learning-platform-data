# Traceability

## 1. What Is Traceability in a Configuration DSL?

In a system using a DSL (*Domain-Specific Language*) to declare configurations, a value rarely comes from a single place. It may be defaulted in code, declared in a configuration file, overridden per environment, supplied via environment variables, passed on the command line, fetched from a remote configuration service, or read from a secret manager.

While the system operates, operators need to answer questions such as:

- What is the current effective value of `database.poolSize`?
- Which file and line declared that value?
- Did it originate from a default, configuration file, environment variable, or remote override?
- Did any source override an earlier value?
- Which keys does a derived value depend on?
- Which components are consuming that key?
- Which configuration version applied to a given request or instance?
- Who changed the configuration, when, and through which channel?
- Can the exact configuration of a past run be reproduced?

**Traceability** is the ability to track the links among original declarations, transformations and overrides, final effective configuration values, the components consuming those values, and changes occurring throughout the configuration lifecycle.

A key part of traceability is **provenance**: information about a value's origin and derivation history. For example, if `request.timeout` ends up as `8s`, provenance can show that the built-in default was `3s`, the staging environment file set it to `5s`, and an environment variable overrode it to `8s`.

Traceability makes configuration explainable, auditable, reproducible, and debuggable. It is especially valuable when the same DSL spans multiple environments, tenants, services, or deployment versions.

## 2. How Traceability Differs from Logging and Configuration History

These concepts are related yet answer different questions.

| Concept | Primary Question | Example |
|---|---|---|
| Traceability | Where did this value come from and where is it used? | `poolSize` was overridden by an env var and used by the connection pool |
| Logging | What events happened at runtime? | Runtime successfully loaded configuration version `42` |
| Configuration history | How has configuration changed across versions? | Version `41` changed timeout from `3s` to `5s` |
| Audit trail | Who made changes and under what permissions? | Operator A approved the override for production |
| Runtime observability | How did configuration affect system behavior? | Pool saturation increased after lowering pool size |

A log line may state that the runtime loaded configuration successfully without explaining why a key holds a particular value. A version history shows that a value changed without necessarily pointing to the source line producing it or the component consuming it.

A good traceability system links these details via key identity, source location, configuration version, provenance records, and runtime consumers.

## 3. Objects That Need Traceability

### 3.1. Configuration Keys

A configuration key is the identifier of a configuration entry, such as:

~~~text
database.poolSize
http.requestTimeout
feature.checkoutV2.enabled
logging.level
service.payment.endpoint
~~~

Keys should have stable identities. Display names may change through migrations, while the system maintains mappings connecting legacy and new keys.

### 3.2. Declared Values

A declared value is a value specified in a particular source. One key can have multiple declared values across multiple sources.

For example:

~~~yaml
# defaults.yml
database:
  poolSize: 10
~~~

~~~yaml
# production.yml
database:
  poolSize: 30
~~~

Both declarations target `database.poolSize` while having different source locations and source identities.

### 3.3. Effective Values

The effective value is what the runtime actually uses after applying precedence, merging, interpolation, conversion, and validation.

Do not treat effective values solely as scalars. For traceability, store both the resolved value and the path that produced it.

### 3.4. Sources

A source supplies a declaration or override. Common sources:
- Built-in defaults.
- Base configuration files.
- Environment-specific files.
- Environment variables.
- Command-line arguments.
- Remote configuration services.
- Databases or configuration registries.
- Secret managers.
- Programmatic overrides from a host application.
- Runtime-generated values.

Every source needs an identifier and enough metadata to distinguish it from other sources.

### 3.5. Consumers

A consumer is a component reading or using a configuration key:
- HTTP server.
- Database pool.
- Message broker client.
- Feature flag evaluator.
- Logging subsystem.
- Workflow engine.
- A module or service within the application.

Traceability should connect keys to consumers, especially when changing a key can impact multiple components.

## 4. Configuration Pipeline and Provenance Capture Points

A configuration DSL typically passes through a pipeline:

~~~text
Built-in defaults
       |
       v
Configuration files
       |
       v
Environment overlays
       |
       v
Environment variables / CLI
       |
       v
Remote sources / Secret references
       |
       v
Merge and precedence resolution
       |
       v
Interpolation and expression evaluation
       |
       v
Type conversion and validation
       |
       v
Effective configuration snapshot
       |
       v
Runtime consumers
~~~

Each stage can alter a value or how it is interpreted. Capturing provenance only at the end cannot explain where an override originated. Capturing only the raw source misses downstream transformations.

Therefore, provenance must be tracked throughout every step.

### 4.1. Loading Sources

When reading a source, the parser or loader should attach metadata:
- Source ID.
- Source type.
- URI, file path, or resource name.
- Version, revision, or ETag if available.
- Environment or tenant scope.
- Read timestamp.
- Actor or service identity if available.
- Source range for each declaration.

### 4.2. Merging and Precedence

When multiple sources declare the same key, the resolver selects the effective value under defined policy. Provenance should record both the winner and all overridden candidates.

### 4.3. Interpolation

A value may reference other keys:

~~~text
database.url = "jdbc:postgresql://${database.host}:${database.port}/app"
~~~

Provenance of `database.url` must link to `database.host` and `database.port`, because changing either alters the resulting URL.

### 4.4. Conversion and Validation

Values from files or environment variables may start as text before converting to integers, durations, URIs, or domain types. Store the text origin, conversion operation, and validated result.

### 4.5. Snapshots

Once resolved and validated, build an immutable configuration snapshot. Snapshots serve as the anchor tying runtime execution to the exact configuration used.

## 5. Precedence and Override Traces

### 5.1. Why Precedence Must Be Explicit

A key can be declared multiple times. If precedence is ambiguous, two environments can pick different values due to file load order, iteration order, or library behavior.

An illustrative policy:

| Priority | Source |
|---:|---|
| 1 - highest | Command-line override |
| 2 | Environment variable |
| 3 | Remote environment configuration |
| 4 | Environment-specific file |
| 5 | Base configuration |
| 6 - lowest | Built-in default |

This is only an example. Systems must publish their real precedence rather than forcing users to guess.

### 5.2. Override Chains

Suppose `database.poolSize` has declarations:

~~~yaml
# defaults.yml
database:
  poolSize: 10
~~~

~~~yaml
# staging.yml
database:
  poolSize: 20
~~~

~~~text
APP_DATABASE_POOLSIZE=40
~~~

The override chain can be displayed as:

~~~text
database.poolSize

default       10  defaults.yml:2
staging       20  staging.yml:2
environment   40  APP_DATABASE_POOLSIZE

effective     40  <- selected
~~~

Operators can inspect every candidate and understand why the environment variable won.

### 5.3. Winners and Shadowed Values

A provenance record should distinguish:
- Selected source: winning source per precedence.
- Shadowed source: overridden source.
- Rejected source: source unused due to wrong type, invalidity, or out-of-scope status.
- Fallback source: source used when higher-priority sources lack a value, if allowed by policy.

Do not lump all non-winning sources into one bucket, as their reasons for losing differ.

### 5.4. Null, Absent, and Empty

Three distinct states:
- Absent: key is not declared.
- Null: key is declared with `null`.
- Empty: key holds an empty value like an empty string or empty collection.

Some resolvers allow `null` to override lower layers; others treat `null` as no value. Define semantics clearly so traces explain outcomes accurately.

### 5.5. Merge Semantics

Not every structure uses last-write-wins. For maps, lists, or objects, systems may:
- Replace completely.
- Merge by key.
- Append lists.
- Deep merge by field.
- Delete keys via tombstones.
- Reject conflicts.

Traceability must record the merge operation and contributing sources per field. Keeping only a single source for an entire object loses per-attribute lineage.

## 6. Provenance Records

A provenance record describes how a value was constructed. Conceptual schema example:

~~~json
{
  "configKey": "database.poolSize",
  "effectiveValue": 40,
  "valueType": "Integer",
  "selectedSource": {
    "sourceId": "env:production",
    "kind": "ENVIRONMENT_VARIABLE",
    "name": "APP_DATABASE_POOLSIZE"
  },
  "overrides": [
    {
      "sourceId": "file:defaults",
      "location": "defaults.yml:2",
      "value": 10,
      "selected": false
    },
    {
      "sourceId": "file:production",
      "location": "production.yml:2",
      "value": 30,
      "selected": false
    }
  ],
  "resolutionPolicy": "ENVIRONMENT_OVERRIDES_FILE",
  "snapshotId": "config-snapshot-42"
}
~~~

Actual schemas vary, though they should capture the following metadata groups.

### 6.1. Key Identity

- Stable key ID.
- Canonical key path.
- Display name.
- Namespace/module.
- Data type.
- Schema version.

### 6.2. Source Metadata

- Source ID.
- Source type.
- Source URI or resource name.
- Source revision.
- Environment/tenant.
- Actor or service identity.
- Source location.
- Load timestamp.

### 6.3. Resolution Metadata

- Precedence rank.
- Merge operation.
- Selected/rejected/shadowed state.
- Conversion function.
- Defaulting rule.
- Validation result.
- Resolver version.

### 6.4. Lineage Metadata

- Parent configuration keys.
- Expression or interpolation nodes.
- Dependency edges.
- Transformation steps.
- Snapshot ID.
- Runtime consumer references.

### 6.5. Value Representation

Values can be stored directly when non-sensitive. For secrets or restricted data, provenance should store references, fingerprints, or status instead of raw values.

## 7. Source Locations and Tracing Back to Declarations

Traceability shines when users can jump from an effective key straight to its declaration.

A source location may carry:
- URI or path.
- Start line and column.
- End line and column.
- Document version.
- Module or package.
- Source kind.
- Generated/source mapping if applicable.

For example:

~~~text
database.poolSize
  effective value: 40
  source: APP_DATABASE_POOLSIZE
  overridden:
    defaults.yml:2
    production.yml:2
~~~

For DSL config files, editors can open the exact file and highlight the key or value range.

### 7.1. Includes and Imports

One file can include others:

~~~text
include "common.dsl"
include "environment/production.dsl"
~~~

When a value comes from an included file, traces should preserve:
- Include site in the parent file.
- Declaration location in the child file.
- Full include chain path.
- Version or revision of the child file.

This explains why a file contributes to effective configuration even if operators never opened it directly.

### 7.2. Generated Configuration

Tools may generate configuration files from templates or models. In that case, pointing only to the generated file is insufficient. Maintain source maps linking generated ranges back to templates, model elements, or generator inputs.

### 7.3. Remote Sources

Remote configuration may lack line/column positions. Use:
- Resource keys.
- Document IDs.
- Revisions or ETags.
- JSON pointers or field paths.
- API endpoint/service identities.

Traceability must never assume every source is a local file on a filesystem.

## 8. Tracing Derived Values and Interpolation

### 8.1. Derived Values

A value can be computed from multiple keys:

~~~text
service.url = "https://" + service.host + ":" + service.port
~~~

If `service.url` is wrong, operators need to know:
- Which expression produced it.
- Where `service.host` and `service.port` came from.
- Which conversions or normalizations ran.
- Which part of the expression caused the error.

### 8.2. Dependency Graphs

Relationships can be modeled as a graph:

~~~text
service.host --------+
                    |
                    +----> service.url
                    |
service.port --------+

tls.enabled --------> service.scheme
service.scheme ------> service.url
~~~

The graph enables:
- Backward tracing from output to inputs.
- Forward tracing from changed keys to affected keys.
- Dependency cycle detection.
- Incremental recomputation of affected config portions.
- Explaining the impact of an override.

### 8.3. Dependency Edges

An edge can carry:
- Source key ID.
- Target key ID.
- Expression node or source range.
- Dependency type.
- Transformation step.
- Evaluation order.
- Whether the dependency is conditional.

Conditional dependencies must be modeled when only one expression branch evaluates in a given context.

### 8.4. Cycle Detection

For example:

~~~text
service.a = service.b + 1
service.b = service.c + 1
service.c = service.a + 1
~~~

This forms a dependency cycle unless the DSL defines special loop semantics. The resolver should emit a diagnostic displaying the cycle path:

~~~text
service.a -> service.b -> service.c -> service.a
~~~

Diagnostics should point to the source ranges forming the edges rather than merely reporting a generic circular reference.

### 8.5. Evaluation Traces

For complex expressions, step traces can be stored:
1. Resolve `service.host`.
2. Resolve `service.port`.
3. Convert port to integer.
4. Evaluate concatenation.
5. Validate URL.
6. Assign `service.url`.

This trace separates data-source errors from expression or conversion errors.

## 9. Explaining Effective Configuration

A key capability is querying why a key holds its current value.

Example output:

~~~text
Key: http.requestTimeout
Effective value: 8s
Type: Duration
Snapshot: config-42

Resolution:
  1. Built-in default: 3s
  2. base.dsl: 5s
  3. production.dsl: 6s
  4. APP_HTTP_TIMEOUT: 8s  [selected]

Reason:
  Environment variables have higher precedence than files.

Consumers:
  - HttpClient
  - ApiGateway
~~~

### 9.1. Explain by Key

An API or CLI can take a key path and return:
- Effective value or redacted status.
- Selected source.
- Previous overridden candidates.
- Merge/precedence policy.
- Dependency parents.
- Consumer list.
- Snapshot version.
- Validation status.

### 9.2. Explain by Source

Users can also point to a source line and ask:
- Is this value actually being used?
- Which source overrode it?
- Which keys depend on it?
- Which runtimes loaded it?

This provides the reverse perspective of traceability.

### 9.3. Explain by Consumer

When a service is misconfigured, operators can inspect every key read by that consumer and the sources behind each value, avoiding manual searches across multiple files.

### 9.4. Outputs Must Indicate Completeness

If a source was not indexed or a remote revision was unreachable, the Explain API must mark provenance `incomplete`. Never present partial data as a complete trace.

## 10. Runtime Lineage: From Configuration to Behavior

Traceability does not stop at parse or resolution time. Effective values must link to the runtime components that received them.

For example:

~~~text
production.dsl
      |
      v
Configuration snapshot 42
      |
      +---- database.poolSize = 40
      |          |
      |          v
      |      DatabasePool instance A
      |
      +---- http.requestTimeout = 8s
      |          |
      |          v
      |      HttpClient instance B
      |
      +---- feature.checkoutV2 = true
                 |
                 v
             Checkout service
~~~

Runtime lineage can record:
- Snapshot ID.
- Service/instance ID.
- Consumer ID.
- Key ID.
- Apply timestamp.
- Apply result.
- Component version.
- Reload generation.
- Request or execution correlation ID if needed.

### 10.1. Config Snapshot IDs

Every resolved and published configuration should receive a stable snapshot ID or revision. Runtime components record the snapshot they adopted.

During an incident, operators can verify which snapshot each live instance runs rather than checking only the latest commit in a repository.

### 10.2. Consumer Registries

A consumer registry declares which components consume which keys. It can be declared statically in schemas or recorded dynamically when components bind configuration.

For example:

~~~text
HttpClient
  reads:
    http.requestTimeout
    http.maxConnections

DatabasePool
  reads:
    database.poolSize
    database.connectionTimeout
~~~

Registries help estimate blast radius before changing a key.

### 10.3. Actual Usage

A loaded key is not necessarily read at runtime. Distinguish:
- Declared: present in source.
- Resolved: has an effective value.
- Delivered: sent to a consumer.
- Read: actually accessed by the consumer.
- Applied: successfully applied by the component.
- Observed: behavioral evidence confirms effect.

These states are not interchangeable. For example, a feature flag may be loaded yet never hit if no request exercises that code path.

## 11. Change History and Audit Trails

### 11.1. Change Events

Significant configuration changes can be emitted as structured events:

~~~json
{
  "event": "configuration.changed",
  "key": "http.requestTimeout",
  "oldValue": "5s",
  "newValue": "8s",
  "actor": "deployment-service",
  "source": "production.dsl",
  "revision": "rev-42",
  "timestamp": "2026-11-15T10:30:00Z"
}
~~~

For secrets, never log raw `oldValue` or `newValue`. Store fingerprints or log only that the reference/version changed.

### 11.2. Actors and Approvals

Audit records can include:
- Actor ID or service identity.
- Roles/permissions at the time of change.
- Change request or ticket reference.
- Reviewer/approver.
- Rationale for change.
- Source channel.
- Timestamp.
- Previous and new revisions.

### 11.3. Append-Only History

For trustworthy auditing, store history with tamper resistance—such as append-only storage or integrity checks. A log table editable by any admin does not automatically qualify as an audit trail.

### 11.4. Change Correlation

One change can span multiple keys or services. Use a change ID to link:
- Commit or configuration revision.
- New snapshot.
- Rollout operation.
- Instance acknowledgements.
- Alerts or incidents arising after the change.

### 11.5. Who Changed It vs. Which Source Won?

Auditing answers who changed data. Provenance answers which source yielded the effective value. Keep them linked without conflating them—an environment variable may override a file at runtime without anyone editing the file; the deployer actor and file author may be different people.

## 12. Tracing Secrets and Sensitive Data

Configurations routinely reference passwords, API tokens, certificates, private keys, or connection strings. Traceability must never turn into a secret leak vector.

### 12.1. Secret References

Instead of storing secrets directly:

~~~text
database.password = secret("vault/prod/database-password")
~~~

Provenance can record:
- Secret provider.
- Secret path or resource ID.
- Version ID if supported by provider.
- Resolution timestamp.
- Consuming component.
- Fetch/rotation outcome.
- Non-reversible fingerprint if change tracking is needed.

Never write raw secrets into provenance, logs, diagnostics, or Explain API responses.

### 12.2. Redaction

The Explain API can return:

~~~text
database.password
  effective value: [REDACTED]
  source: secret://vault/prod/database-password
  version: 17
  resolved: true
  consumer: DatabasePool
~~~

Users authorized to view provenance do not automatically hold permission to read secret values.

### 12.3. Fingerprints

To check whether a secret changed, use a security-approved cryptographic fingerprint or provider version ID. Avoid weak unsalted hashes of short secrets vulnerable to dictionary attacks.

### 12.4. Access Control

Authorize per action:
- View key names.
- View source paths.
- View secret metadata.
- Resolve secrets.
- View raw values (only under exceptional controlled workflows).
- Modify references or rotation policies.

Audit every privileged access separately.

## 13. Reproducibility and Configuration Snapshots

Reproducing a past run requires knowing the exact configuration used.

A snapshot can contain:
- Snapshot ID.
- Effective configuration schema.
- Non-secret effective values.
- Secret references and version IDs.
- Source revisions.
- Resolver/merge policy version.
- DSL grammar/schema version.
- Application build/version.
- Environment identity.
- Timestamp.
- Provenance graph or graph digest.

### 13.1. Immutable Snapshots

Once published, snapshots should be immutable. When configuration changes, create a new snapshot instead of mutating an existing one.

This ties requests or runtime instances to exact configurations at execution time.

### 13.2. Snapshot Digests

Compute a digest from a canonical snapshot representation to:
- Check whether two instances run identical configurations.
- Detect drift.
- Verify artifact integrity in transit.
- Link configurations to deployment manifests.

Never feed raw secrets directly into publicly readable digests. Use version references or a secret-safe fingerprinting mechanism.

### 13.3. Reproducibility and External Dependencies

Identical snapshots do not guarantee identical behavior if execution depends on:
- Remote service responses.
- Current clock time.
- External feature flags.
- Rotated secrets without pinned versions.
- Runtime version.
- Unrecorded environment variables.
- External schemas or database state.

Record appropriate dependency versions or references to clarify the degree of reproducibility.

### 13.4. Snapshot Completeness

Snapshots should mark completeness status. If a remote source omitted revisions or a secret provider lacks version pinning, reproducibility is partial and must be flagged clearly.

## 14. Drift Detection Across Environments

Traceability makes comparing configurations across `development`, `staging`, and `production` straightforward.

For example:

| Key | Development | Staging | Production |
|---|---:|---:|---:|
| database.poolSize | 5 | 20 | 40 |
| http.requestTimeout | 3s | 5s | 8s |
| feature.checkoutV2 | false | true | true |

Some differences are intentional. Drift detection must distinguish:
- Expected environment overrides.
- Unreviewed manual edits.
- Missing keys.
- Unexpected sources.
- Schema version mismatches.
- Secret reference/version mismatches.
- Effective value mismatches.

### 14.1. Comparing Sources vs. Effective Values

Comparing raw config files alone is insufficient because environment variables or remote sources can override files. Compare:
- Source declarations.
- Effective values.
- Provenance chains.
- Snapshot versions.
- Consumer application states.

### 14.2. Policy-Based Drift

Policies can enforce rules such as:
- Keys required to match between staging and production.
- Keys allowed to vary by environment.
- Keys forbidden from being supplied via command line in production.
- Secret references restricted to matching vault paths.
- Security settings meeting minimum bounds.

Policy violations should emit diagnostics citing the key, source, and environment.

## 15. Dependency Impact and Change Analysis

When a key changes, the system must identify affected derived values and consumers.

For example:

~~~text
database.host
      |
      v
database.url
      |
      v
DatabasePool

database.poolSize
      |
      v
DatabasePool
~~~

Changing `database.host` affects `database.url` and `DatabasePool`. Changing `database.poolSize` affects `DatabasePool` without necessarily affecting `database.url`.

### 15.1. Forward Impact Queries

Traverse downstream from a modified key:
- Derived keys.
- Validation rules.
- Consumers.
- Services or instances.
- Feature branches or workflow components.

### 15.2. Reverse Dependency Queries

Traverse upstream from a consumer:
- Which keys does the consumer use?
- From which upstream keys are those values derived?
- Which sources contributed?
- Which secret references are involved?

### 15.3. Impact Confidence

Dependency graphs can be incomplete if code accesses keys dynamically via strings or reflection. Tag edges as statically declared, runtime-observed, or inferred rather than claiming 100% precision.

## 16. Dynamic Configuration and Reload Traces

Some applications update configuration without restarting.

Reload workflow:

~~~text
New source revision
       |
       v
Parse and resolve
       |
       v
Validate candidate snapshot
       |
       v
Compare with active snapshot
       |
       v
Publish new snapshot
       |
       v
Notify consumers
       |
       v
Collect apply acknowledgements
       |
       v
Mark rollout state
~~~

### 16.1. Candidate vs. Active Snapshots

The candidate snapshot is currently under validation. The active snapshot is currently serving runtime traffic. Never promote a candidate to active before validation and publication succeed.

### 16.2. Consumer Acknowledgements

Consumers can report:
- Applied: successfully adopted.
- Rejected: failed to apply.
- Pending: not yet acknowledged.
- Restart required: process restart needed.
- Partially applied: only subset applied.

Traceability must record status per consumer, not merely that the config service published.

### 16.3. Mixed-Version Windows

During rollout, some instances may run the new snapshot while others still run the old one. Track instance ID alongside snapshot ID to diagnose inconsistent behavior.

### 16.4. Atomic Reloads

When multiple keys depend on each other, updating keys individually can produce invalid intermediate states. Publish whole snapshots atomically or use config generations so consumers observe complete consistent versions.

## 17. Rollbacks and Recovery

Rollback transitions the runtime back to a known-good snapshot. Traceability helps identify:
- Which previous snapshot was active.
- Which change caused the incident.
- Which keys differed.
- Which consumers adopted the broken version.
- Which instances completed rollback.

A rollback workflow:

1. Select a verified prior snapshot.
2. Check compatibility with the running application version.
3. Publish a new rollback revision pointing to the old snapshot.
4. Notify consumers.
5. Collect acknowledgements.
6. Confirm instances run the target snapshot.
7. Record audit events and incident/change correlations.

Never delete the faulty snapshot's history during rollback—keep it for post-incident investigation.

## 18. Provenance Diagnostics and Warnings

A configuration may hold valid types yet violate policy via its provenance.

Examples:
- Production key overridden by an unauthorized command-line argument.
- Secret loaded from an environment-mismatched vault path.
- Critical key relying solely on a built-in default.
- Two equal-precedence sources conflicting.
- Derived value depending on an unresolved key.
- Remote source lacking a reproducible revision.
- Included file escaping the permitted workspace.

Diagnostics should report:
- Key ID and path.
- Source or source chain.
- Source location.
- Environment/tenant.
- Violated policy.
- Severity.
- Fix suggestion.
- Relevant snapshot or revision.

Never emit vague `"invalid provenance"` errors without stating which source and which policy caused the failure.

## 19. Traceability Service Architecture

Conceptual architecture:

~~~text
Configuration Sources
        |
        v
Source Loaders / Parsers
        |
        v
Provenance-aware Resolver
        |
        +------> Dependency Graph
        |
        +------> Source Map
        |
        v
Validated Configuration Snapshot
        |
        +------> Provenance Store
        |
        +------> Audit / History Store
        |
        v
Runtime Distribution
        |
        +------> Consumer Registry
        |
        +------> Apply Acknowledgements
        |
        v
Traceability API / CLI / UI
~~~

Components:

- **Source loader:** reads files, environment, remote configs, and secret references.
- **Parser:** converts DSL into a configuration model.
- **Resolver:** applies precedence, merging, and interpolation.
- **Provenance collector:** records origins and transformation steps.
- **Dependency graph:** stores relationships between keys.
- **Validator:** enforces schemas and policies.
- **Snapshot manager:** builds, versions, and publishes snapshots.
- **Provenance store:** persists lineage for queries.
- **Audit store:** records changes and actors.
- **Consumer registry:** links keys to runtime components.
- **Traceability API:** exposes explain, impact, history, and compare queries.

Components may live inside one process or run as services. Crucially, capture provenance directly inside the resolver rather than trying to reconstruct it after values are flattened.

## 20. Traceability API and Queries

Conceptual API:

~~~java
interface ConfigurationTraceability {
    Provenance explainKey(
        ConfigSnapshotId snapshot,
        ConfigKey key
    );

    List<ConfigKey> findDependencies(
        ConfigSnapshotId snapshot,
        ConfigKey key
    );

    ImpactReport analyzeChange(
        ConfigSnapshotId snapshot,
        ConfigKey changedKey
    );

    List<ConfigChange> history(
        ConfigKey key,
        TimeRange range
    );

    ConsumerUsage findConsumers(
        ConfigSnapshotId snapshot,
        ConfigKey key
    );
}
~~~

Common useful operations:

| Operation | Output |
|---|---|
| Explain key | Origin and derivation steps of effective value |
| Find overrides | Overriding and shadowed sources |
| Find dependencies | Upstream/downstream keys |
| Find consumers | Components using the key |
| Compare snapshots | Differences across two versions |
| Change history | Modification log and actors |
| Analyze impact | Blast radius of a change |
| Verify runtime | Active snapshot per instance |

APIs should support pagination, access control, version consistency, and `incomplete` state indicators.

## 21. Security and Privacy

Traceability can reveal infrastructure topology, service names, file paths, deployment setups, and secret references. Enforce access control at the key, source, and consumer levels.

Principles:
- Expose only metadata needed for the caller's role.
- Never store raw secrets in provenance.
- Never log tokens or credentials.
- Separate permission to view provenance from permission to resolve secrets.
- Enforce tenant boundaries on every query.
- Restrict arbitrary enumeration of keys and sources.
- Audit sensitive queries when required by policy.
- Protect provenance and audit stores against tampering.
- Encrypt sensitive metadata at rest and in transit.
- Enforce purpose-bound retention.

Source paths themselves can be sensitive. An API showing only effective values while exposing internal filesystem paths or secret names can still create risk.

## 22. Testing Traceability

### 22.1. Precedence Tests

Declare the same key across multiple sources and verify:
- Winning source matches policy.
- Overridden sources are recorded.
- Precedence explanations are accurate.
- Load order does not affect results when policy is order-independent.

### 22.2. Merge Tests

Test objects, maps, lists, `null`, `absent`, and tombstones under defined semantics. Provenance must capture contributing sources for every merged field.

### 22.3. Interpolation Tests

For derived keys, verify:
- Dependency edges are accurate.
- Changing upstream keys recomputes downstream values.
- Cycles are detected.
- Expression source ranges are retained.
- Conversion errors point to the right dependency.

### 22.4. Source Mapping Tests

Verify file paths, line/column numbers, include chains, JSON pointers, and generated source maps. With Unicode files, confirm ranges match the chosen encoding.

### 22.5. Snapshot Tests

Confirm snapshots are immutable, digests remain stable across canonical representations, and every runtime consumer logs the right snapshot ID.

### 22.6. Dynamic Reload Tests

Verify:
- Failed candidate validation leaves the active snapshot untouched.
- Consumer acknowledgements are recorded properly.
- Partial rollouts are represented accurately.
- Rollbacks create new events while keeping old history.
- No consumer observes a half-updated snapshot.

### 22.7. Secret Tests

Verify raw secrets never appear in:
- Provenance APIs.
- Logs.
- Diagnostics.
- Snapshot exports.
- Diff outputs.
- Error messages.

### 22.8. Access Control Tests

Confirm unauthorized users cannot view out-of-scope sources, consumers, or provenance—even via key paths, search, diffing, or impact analysis.

## 23. Common Mistakes

1. **Storing only effective values:** impossible to trace where values came from.
2. **Storing only the winning source:** loses visibility into shadowed overrides.
3. **Leaving precedence undefined:** outcomes depend on load order or implementation quirks.
4. **Flattening objects too early:** loses field-level provenance.
5. **Not tracing interpolation:** cannot explain derived values.
6. **Using line numbers as source identity:** edits break lineage stability.
7. **Omitting snapshot IDs:** impossible to know which config version a runtime instance used.
8. **Conflating published with applied:** publishing does not guarantee consumers adopted the config.
9. **Not tracking consumers:** impossible to estimate blast radius.
10. **Logging raw secrets:** turns traceability into a credential leak vector.
11. **Omitting source revisions:** impossible to replay historical files or remote configs.
12. **Assuming the dependency graph is complete:** dynamic key lookups via strings or reflection escape static analysis.
13. **Deleting snapshots on rollback:** destroys forensic evidence.
14. **Returning partial results as complete:** misleads operators about provenance.
15. **Skipping actor and approval audits:** obscures accountability for changes.

## 24. Process for Implementing Traceability

Implementation can follow these steps:

1. **Define target questions:** focus on origin, overrides, dependencies, consumers, and history.
2. **Define configuration key identity:** stable IDs, canonical paths, namespaces, and types.
3. **Standardize source metadata:** file/resource IDs, revisions, environments, actors, and source ranges.
4. **Define precedence and merge semantics:** clarify `absent`, `null`, `empty`, and `delete`.
5. **Integrate provenance into the resolver:** record selected, shadowed, rejected, and fallback sources.
6. **Trace interpolation:** build dependency graphs and evaluation traces.
7. **Preserve source mappings:** connect effective keys to declarations and include chains.
8. **Build immutable snapshots:** attach revisions, digests, resolver versions, and provenance graphs.
9. **Register runtime consumers:** record which keys components receive and apply.
10. **Build an Explain API:** support explain by key, source, consumer, and dependency.
11. **Design auditing:** actors, approvals, change IDs, and append-only history where needed.
12. **Protect secrets:** references/versions/fingerprints, redaction, and access controls.
13. **Support compare and impact analysis:** diff snapshots and identify downstream consumers.
14. **Track reloads and rollbacks:** candidate vs. active snapshots, acknowledgements, and rollout state.
15. **Test:** precedence, merges, interpolation, source maps, snapshots, secrets, and access controls.
16. **Monitor operations:** storage growth, query latency, index freshness, and provenance completeness.

You can start with per-key provenance after resolution, then expand to dependency graphs and runtime consumer lineage. However, design source identities and snapshot versions from day one to avoid reconstructing history from flattened data later.

## 25. Conclusion

Traceability in a configuration DSL reveals which sources formed an effective value, through which overrides and transformations it passed, which snapshot carried it, and which components currently consume it. Provenance links declarations to effective values; dependency graphs explain derived values; runtime lineage connects configuration to consumers; audit trails record actors and change history.

A trustworthy traceability system needs stable key identities, rich source metadata, explicit precedence and merge semantics, source locations, immutable snapshots, dependency tracking, consumer registries, and an explain API. Secrets must remain protected, incomplete traces must be flagged, and every reload or rollback must carry explicit versions and application statuses. When these layers work together, engineering teams can diagnose misconfigurations, assess change impact, and reproduce environments with high confidence.
