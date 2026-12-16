# Precedence, Override, or Merge Rules for Configuration

In a declarative system, configuration often comes from multiple sources: default values, common config files, environment-specific files, environment variables, command-line arguments, tenant configurations, and per-task options. Each source can describe part or all of the same specification. The system needs rules to determine the final values.

Three common behaviors appear:

- **Precedence:** when multiple sources supply a value, rules determine which source wins.
- **Override:** a new value replaces an old value at a location.
- **Merge:** combining multiple partial specifications to form a unified result.

These three concepts are related but not synonymous. Precedence answers which source has authority; override is one way to resolve a conflict; merge combines data according to a strategy. A system might use precedence to order configuration layers, then apply merge to objects and replace to scalars.

## 1. Why Is Specification Composition Needed?

Suppose a service has a default configuration:

~~~yaml
server:
  port: 8080
  timeoutSeconds: 10
features:
  reports: false
  audit: true
~~~

The production environment only wants to change the port and enable reports:

~~~yaml
server:
  port: 8443
features:
  reports: true
~~~

If the system merges objects by key, the resulting configuration can be:

~~~yaml
server:
  port: 8443
  timeoutSeconds: 10
features:
  reports: true
  audit: true
~~~

Production declares only what changes; remaining values are inherited from defaults. This is the benefit of composition: a complete specification is formed from smaller specifications, each with its own scope and purpose.

However, without defined merge semantics, the same two files can produce different results across different systems. One resolver might deep merge; another might replace the entire `server` object; another might read only the last file. Rules must be explicitly defined rather than left for users to guess.

## 2. Precedence Differs from Merge

Precedence is the authority order among sources. Merge is how values at the same path or structure are combined.

Example of two sources:

~~~yaml
# defaults
database:
  host: db.internal
  port: 5432
  pool:
    min: 2
    max: 10
~~~

~~~yaml
# production
database:
  host: db-prod.internal
  pool:
    max: 40
~~~

If `production` has higher precedence than `defaults` and objects are deep-merged, the result is:

~~~yaml
database:
  host: db-prod.internal
  port: 5432
  pool:
    min: 2
    max: 40
~~~

If the `database` object were replaced wholesale, the result would lose `port` and `pool.min`. If precedence applies per leaf path, `host` and `pool.max` come from `production`, while `port` and `pool.min` come from `defaults`.

Therefore, answer two independent questions:

1. Which source has higher precedence?
2. When combining two values, do we use replace, shallow merge, deep merge, or another strategy?

Simply saying "production overrides defaults" is not enough to determine the result.

## 3. A Layered Configuration Model

A system may define a layer order such as:

~~~text
Default values
      |
      v
Common application config
      |
      v
Environment config
      |
      v
Tenant config
      |
      v
Environment variables / deployment parameters
      |
      v
Command-line arguments / operational overrides
      |
      v
Resolved specification
~~~

This order is illustrative only. Every framework and product has its own rules; the actual order must follow the resolver's documentation. Some systems give command-line arguments highest priority, while others have dedicated policy or secret-injection layers. Do not infer order merely from source names.

A useful configuration model documents:

- Name and role of each source.
- Precedence order among sources.
- Scope of each source: application-wide, module, tenant, request, or task.
- Modification permissions of each source.
- Behavior when a source does not exist or a value is missing.
- Behavior when two sources at the same level supply conflicting values.

A config file should never accidentally take priority over environment variables or security policies due to unclear file loading order.

## 4. Replace: Replacing the Entire Value

Replace is the simplest strategy: the new value replaces the old value at the selected location.

Example:

~~~yaml
limits:
  request:
    maxBytes: 1048576
    maxDurationSeconds: 15
~~~

Production source:

~~~yaml
limits:
  request:
    maxBytes: 4194304
~~~

If the resolver applies replace to the `limits.request` object, the result retains only:

~~~yaml
limits:
  request:
    maxBytes: 4194304
~~~

`maxDurationSeconds` is lost. If the resolver applies replace only to the scalar leaf `maxBytes`, `maxDurationSeconds` is preserved.

Replace is suitable when:

- Values are scalars such as strings, numbers, or booleans.
- A list is treated as an indivisible unit.
- An object must be replaced intact per contract.
- The new source is a complete specification.

The advantage is predictability. The drawback is that a small override can accidentally wipe out unmentioned parts of the configuration if the replacement boundary is too broad.

## 5. Shallow Merge and Deep Merge

**Shallow merge** combines only at the top level. If the same key holds an object, the new object typically replaces the old object.

**Deep merge** recurses into nested objects and combines by child key.

Example:

~~~json
{
  "service": {
    "host": "localhost",
    "tls": {
      "enabled": false,
      "protocol": "TLSv1.3"
    }
  }
}
~~~

Override:

~~~json
{
  "service": {
    "tls": {
      "enabled": true
    }
  }
}
~~~

A shallow merge result might be:

~~~json
{
  "service": {
    "tls": {
      "enabled": true
    }
  }
}
~~~

A deep merge result might be:

~~~json
{
  "service": {
    "host": "localhost",
    "tls": {
      "enabled": true,
      "protocol": "TLSv1.3"
    }
  }
}
~~~

Deep merge is often convenient for hierarchical configs, though not always right. Some objects need atomic replacement, such as a credential bundle or an endpoint list managed as a unit. Hence, merge strategies can vary by data type or by path.

## 6. Merging by Data Type

Do not use a single merge rule for every value. Each data type has its own semantics:

| Type | Common Strategy | Questions to Settle |
|---|---|---|
| String/number/boolean | Replace | Which source wins when two values exist? |
| Object/map | Deep merge or replace | Should it merge recursively? |
| List/array | Replace, append, or merge by key | How are duplicate elements identified? |
| Set | Union or replace | Are duplicates removed? |
| Rule/policy | Priority, combine, or reject conflict | Which rule wins when allow and deny both match? |
| Secret/reference | Replace from trusted source | Which source is authorized to supply the value? |

Strategies must align with business meaning. For instance, an `allowedOrigins` list may merge via union, whereas an ordered `firewallRules` list may need order preservation or priority-based evaluation. Never arbitrarily append a list whose order carries meaning.

## 7. Lists and Arrays: Replace, Append, or Merge by Key?

Lists are a frequent source of confusion because there are at least three ways to merge them:

### Full Replace

The new value replaces the old list:

~~~yaml
plugins:
  - metrics
  - audit
~~~

Override:

~~~yaml
plugins:
  - tracing
~~~

Replace result:

~~~yaml
plugins:
  - tracing
~~~

This is usually the safest choice when a list represents a complete configuration.

### Append

The new list is appended to the end of the old list:

~~~yaml
plugins:
  - metrics
  - audit
  - tracing
~~~

Appending is useful when each layer contributes additional items. However, if the same plugin appears twice, the system must specify whether duplicates are allowed and whether order is preserved.

### Merge by Identifier

If each element has a stable key, elements can be merged by key:

~~~yaml
workers:
  - name: api
    replicas: 2
    image: api:v1
  - name: scheduler
    replicas: 1
    image: scheduler:v1
~~~

Override:

~~~yaml
workers:
  - name: api
    replicas: 4
~~~

Merge result by `name`:

~~~yaml
workers:
  - name: api
    replicas: 4
    image: api:v1
  - name: scheduler
    replicas: 1
    image: scheduler:v1
~~~

Key-based merging must define:

- Which key identifies an element?
- How are duplicate keys within the same source handled?
- Where are newly added elements positioned?
- How is an existing element deleted?
- Does list order carry meaning?

Without a stable key, merging by index position is error-prone because inserting an element shifts the meaning of subsequent indices.

## 8. Null, Missing, and Delete Are Not the Same

In layered configurations, distinguish:

- **Missing:** the current source does not supply that path; usually means keeping the value from the previous layer.
- **Null:** the source explicitly supplies `null`; meaning depends on the contract.
- **Delete/tombstone:** the source requests removing a value declared in an earlier layer.
- **Default:** fallback value used when no source supplies one.

Example:

~~~json
{
  "feature": {
    "banner": "Welcome"
  }
}
~~~

Override:

~~~json
{
  "feature": {
    "banner": null
  }
}
~~~

If `null` means "remove banner", the result has no banner. If `null` means "unknown value", the resolver might keep the old value or ignore the override. If `null` is a valid value, the result must keep `null`. There is no universal interpretation.

Some patch formats use `null` as a delete instruction. JSON Merge Patch (RFC 7396) uses `null` to signify deleting an object member; this means it is difficult to represent an explicit `null` as the final data value within that patch format. JSON Patch (RFC 6902) has a dedicated `remove` operation, so its semantics differ.

When you need to express all three states—"unchanged", "set to null", and "delete"—use an explicit operation type:

~~~json
{
  "op": "remove",
  "path": "/feature/banner"
}
~~~

Or define a dedicated patch structure with `SET`, `CLEAR`, and `UNCHANGED` states. Do not overload an ambiguous `null` for multiple meanings.

## 9. Source-Level Precedence and Per-Property Precedence

Two common models exist:

### Source-Wide Precedence

Higher-priority sources are applied after lower-priority ones. They replace or merge with the current result depending on strategy:

~~~text
result = defaults
result = merge(result, commonConfig)
result = merge(result, productionConfig)
result = merge(result, environmentVariables)
result = merge(result, commandLine)
~~~

### Per-Path Precedence

Each property can have its own rules:

~~~text
database.host:
    production > common > default

security.allowedOrigins:
    policy layer only

logging.level:
    command line > environment > file > default
~~~

Per-path precedence is useful when sensitive properties must not be overridden by every source. For example, command-line arguments may override log level but may not replace public keys or organization-managed security policies.

A system can combine both models: source-wide precedence by default, with allow-lists/deny-lists or dedicated policies for sensitive paths.

## 10. Example of a Layered Configuration Resolver

Suppose a system has these sources:

| Source | Role | Illustrative Priority |
|---|---|---:|
| Defaults | Fallback values | 10 |
| Common file | Shared configuration | 20 |
| Environment file | Environment configuration | 30 |
| Environment variables | Deployment overrides | 40 |
| Command line | Runtime overrides | 50 |

A resolver can sort sources in ascending priority order and apply them sequentially:

~~~java
record ConfigSource(
    int priority,
    String name,
    Map<String, Object> values
) {}

Map<String, Object> resolve(List<ConfigSource> sources) {
    Map<String, Object> result = new LinkedHashMap<>();

    sources.stream()
        .sorted(Comparator.comparingInt(ConfigSource::priority))
        .forEach(source -> deepMerge(result, source.values()));

    return result;
}
~~~

This is pseudo-code: `deepMerge` must clearly define behavior for objects, lists, nulls, deletions, and incompatible types. If two sources share the same priority and path, the resolver should not silently rely on unstable iteration order.

### Equal-Priority Conflict Rules

Choose one of the following:

- Reject the configuration and report a conflict.
- Require sources to declare an explicit secondary ordering.
- Use a documented, deterministic tie-breaker.
- Allow merging if the two values are semantically compatible.

For security policies, rejecting conflicts is usually safer than picking one value arbitrarily.

## 11. Deep Merge Must Handle Incompatible Types

Suppose the default layer declares:

~~~yaml
retry:
  maxAttempts: 3
  delay:
    initialMs: 100
    maxMs: 2000
~~~

Override layer:

~~~yaml
retry:
  delay: 500
~~~

At path `retry.delay`, one side is an object and the other is a number. The resolver must select a policy:

- Replace the object with the number.
- Reject due to incompatible types.
- Apply a well-defined coercion rule.

Never silently convert a number into an object or drop child fields without notice. For critical configurations, failing fast catches errors at startup.

A good merge algorithm distinguishes:

1. Two objects: merge keys recursively if the path allows.
2. Two scalars of the same type: replace by precedence.
3. Type mismatch: reject or replace per path policy.
4. Arrays: apply declared semantics.
5. Null/tombstone: apply delete or null-value rule.

## 12. Policy Composition: Allow and Deny

Policies often cannot be resolved by simple deep merging. Suppose one layer allows:

~~~yaml
permissions:
  - read
  - export
~~~

Another layer denies:

~~~yaml
permissions:
  - export
~~~

Merely appending the two lists leaves `export` both allowed and denied. Explicit policy rules are required:

- Deny-overrides: deny beats allow.
- Permit-overrides: allow beats deny.
- First-applicable: the first matching rule decides.
- Only-one-applicable: requires exactly one rule to apply; multiple applicable rules are a conflict.
- Ordered policy: evaluated in an intentional order.

Example of deny-overrides:

~~~text
if any applicable rule says DENY:
    result = DENY
else if any applicable rule says ALLOW:
    result = ALLOW
else:
    result = NOT_APPLICABLE / default policy
~~~

Distinguish `NOT_APPLICABLE` from `PERMIT`. If no rule matches, the system may deny by default (default deny). That differs from treating the absence of configuration as permission.

## 13. Precedence Example in the CSS Cascade

CSS is a familiar example of a specification composed from multiple sources. One element can match multiple rules:

~~~css
p {
  color: black;
}

.warning {
  color: orange;
}

#summary {
  color: red;
}
~~~

If a paragraph has both class `warning` and id `summary`, declarations setting `color` compete. The CSS cascade does not rely solely on appearance order; it considers origin/importance, cascade layers, specificity, scoping proximity where applicable, and source order per cascade rules.

This is precedence, not deep merge. Two `color` declarations are not blended together; one value wins via the cascade algorithm. Different CSS properties can still originate from different rules, so the final result is a set of declarations resolved per property.

Example:

~~~css
.card {
  color: #222;
  padding: 16px;
}

.warning {
  color: #a30;
}
~~~

An element with both classes can receive `color` from `.warning` while still receiving `padding` from `.card`. Composition happens per property.

Inheritance in CSS is a separate mechanism: some properties pass from parent to child when the child has no cascade-determined value. Do not conflate inheritance with precedence between rules.

## 14. Environment Config and Spring Boot Example

Applications often have shared configuration and per-environment configuration:

~~~text
application.yaml
application-development.yaml
application-production.yaml
~~~

Example:

~~~yaml
# application.yaml
app:
  timeout: 5s
  feature:
    audit: true
    reports: false
~~~

~~~yaml
# application-production.yaml
app:
  timeout: 2s
  feature:
    reports: true
~~~

When the `production` profile is active, profile-specific configuration supplements/overrides values according to the Config Data rules of the Spring Boot version in use. Environment variables and command-line properties can continue supplying higher-precedence values following Spring Boot's property source ordering.

Do not memorize a simplified order and apply it to every source type. Spring Boot has a specific property source list that varies by application type and version; when diagnosing, inspect `Environment` and the exact version's documentation.

One distinction to maintain: `@Profile` decides whether a configuration or bean is applied; property precedence decides the final value of loaded properties. They solve two different problems.

## 15. Desired-State Overlay Example

Desired-state systems often allow a base configuration and per-environment overlays:

~~~text
base/
  deployment.yaml
  service.yaml

overlays/
  staging/
    kustomization.yaml
    deployment-patch.yaml
  production/
    kustomization.yaml
    deployment-patch.yaml
~~~

The base describes shared state; the production overlay changes attributes such as replicas, image, or resource limits. The manifest-building tool composes the final configuration before sending it to the cluster.

~~~yaml
# base deployment
spec:
  replicas: 2
  template:
    spec:
      containers:
        - name: api
          image: example/api:v1
~~~

~~~yaml
# production patch (illustrative)
spec:
  replicas: 5
  template:
    spec:
      containers:
        - name: api
          image: example/api:v2
~~~

Not all tools merge lists the same way. Kustomize and Kubernetes support different patch types; Strategic Merge Patch can rely on merge keys and patch strategies defined by the API schema, whereas JSON Merge Patch has its own semantics and arrays are typically replaced as a single value. Identify the patch type in use before predicting results.

Composing manifests produces only the desired configuration. The cluster controller must still observe actual state and reconcile the system toward the desired state. Configuration merge/override and runtime reconciliation are two distinct stages.

## 16. Composition Order May Not Be Commutative

Two compositions A and B can produce different results when reordered:

\[
A \oplus B \ne B \oplus A
\]

Example:

~~~text
base:     timeout = 10
staging:  timeout = 20
hotfix:   timeout = 5
~~~

If `hotfix` is applied after `staging`, the result is 5. If `staging` is applied after `hotfix`, the result is 20. Order is part of semantics.

Some merge operations are commutative or associative under specific conditions, such as set union:

\[
A \cup B = B \cup A
\]

However, list append is not commutative:

\[
[a] + [b] \ne [b] + [a]
\]

If you want order-independent composition, choose an operation with matching properties or design dedicated conflict resolution. Do not assume deep merge is always commutative, associative, or idempotent.

### Properties to Consider

| Property | Meaning | Why It Matters |
|---|---|---|
| Deterministic | Same inputs and order produce the same result. | Builds and deployments are reproducible. |
| Associative | `(A ⊕ B) ⊕ C` equals `A ⊕ (B ⊕ C)`. | Merging can be grouped or staged. |
| Commutative | `A ⊕ B` equals `B ⊕ A`. | Sources can be reordered without changing results. |
| Idempotent | `A ⊕ A` equals `A`. | Reapplying the same layer introduces no new changes. |
| Monotonic | Result expands only in a defined direction. | Useful for permission sets, facts, or desired-state constraints. |

Precedence-based object merge is usually not commutative. Set union can be commutative, associative, and idempotent. Choose properties based on how the system needs to operate.

## 17. Conflicts and How to Resolve Them

A conflict occurs when two equal-level specifications impose requirements that cannot be satisfied simultaneously:

~~~yaml
# source A
server:
  port: 8080
~~~

~~~yaml
# source B
server:
  port: 9090
~~~

If the two sources have different precedence, the higher one wins per rules. If they have equal priority, an explicit policy is required:

- **Fail on conflict:** stop and report an error.
- **Explicit priority:** require unique priorities.
- **Deterministic tie-break:** use a documented stable order or ID.
- **Merge:** only when the two requirements can validly combine.

Never rely on "last file read wins" if file order can vary due to globs, filesystems, or environments. If source order is semantic, express it in configuration rather than relying on implicit ordering.

## 18. Provenance: Knowing Where Final Values Came From

Once configuration is composed, inspecting only the final value may be insufficient for diagnosis. You need to know:

- Which value won?
- Did it come from a file, environment variable, or command line?
- Which sources were overridden?
- Which merge rules ran?
- Which tombstone deleted a value?
- Were any conflicts resolved?

A resolver can store provenance metadata per path:

~~~text
database.host = db-prod.internal
  source: production.yaml
  priority: 30
  replaced: defaults.yaml

database.port = 5432
  source: defaults.yaml
  priority: 10
  no higher-priority value supplied
~~~

Provenance enables safe `explain-config` commands or diagnostics. Never display secrets or sensitive values in reports; show only source, path, and redacted status.

## 19. Security and Override Permissions

Not every source should be allowed to override every property. For example:

- Developers may change log level in local environments.
- Operators may change replica counts within policy limits.
- Tenants may customize themes without changing secrets or system permissions.
- Request clients may pick page size without setting `isAdmin`.

Permissions can be specified per path:

| Path | Sources Allowed to Override |
|---|---|
| `logging.level` | File, environment, command line |
| `deployment.replicas` | Deployment pipeline or operator |
| `security.trustedKeys` | Security policy source |
| `tenant.theme` | Tenant configuration |
| `user.isAdmin` | Never overridden from ordinary request payloads |

Precedence does not replace authorization. A higher-precedence source should win only if it is authorized to write that path. The resolver can check permissions before merging and reject unauthorized sources.

When configuration data comes from multiple tenants or plugins, isolate namespaces and prevent extensions from overwriting core paths.

## 20. Immutable Composition and Avoiding Source Mutation

A resolver should not mutate source objects in place during composition:

~~~java
Map<String, Object> resolved = deepMerge(defaults, production);
~~~

If `deepMerge` modifies `defaults` or `production` in place, the next resolve call may receive mutated inputs. This creates order-dependent bugs and makes testing hard.

Construct a new result or use immutable structures:

~~~java
Map<String, Object> resolved =
    deepMerge(copyOf(defaults), production);
~~~

This is still pseudo-code; copying must deep-copy nested structures if merging can mutate them. An implementation can use immutable maps, persistent data structures, or a dedicated builder.

Immutable composition ensures:

- Configuration sources can be reused.
- Same inputs produce same outputs.
- Before/after configuration diffs are easy.
- Results can be cached by fingerprint.
- Subtle side effects during resolution are avoided.

## 21. Testing Precedence and Merge Semantics

Do not test only a single config file. Test source combinations and merge boundaries:

### Testing Precedence

- Value present only in defaults.
- Value declared in both defaults and environment.
- Value overridden by environment variable.
- Value further overridden by command line.
- Two equal-priority sources supplying different values.
- High-priority source omitting that path.

### Testing Merge

- Two objects with disjoint keys.
- Two objects sharing a leaf path.
- Type conflict between object and scalar.
- Lists replaced, appended, or merged by key.
- List elements with duplicate keys.
- Null, missing, and delete.
- Nested objects with different open/closed policies.

### Testing Properties

- Determinism: running the resolver repeatedly yields the same output for the same inputs.
- Idempotence: applying the same overlay twice causes no further change?
- Associativity: grouping sources alters the result?
- Commutativity: swapping source order alters the result?
- Immutability: original sources remain unmodified?

Not every merge needs all of these properties. What matters is knowing which properties are expected and writing tests proving them.

### Snapshot and Explain Tests

Entire resolved configurations can be verified with snapshots or golden files. When a snapshot changes, reviewers need to see which paths changed, which source won, and why. In systems with provenance, `explain-config` tests verify that diagnostics accurately reflect composition.

## 22. Workflow for Designing Composition Rules

1. **Identify sources:** list defaults, files, profiles, environment, tenant, command line, and policies.
2. **Define precedence:** establish source ordering and equal-level handling.
3. **Define merge per type:** scalar, object, list, set, rule, and secret.
4. **Define sensitive paths:** which sources may override each path.
5. **Distinguish missing/null/delete:** choose explicit semantics.
6. **Handle type mismatches:** replace, reject, or controlled coercion.
7. **Handle conflicts:** fail, prioritize, or merge when possible.
8. **Keep deterministic:** avoid relying on iteration order or undeclared external state.
9. **Keep immutable and track provenance:** never mutate sources; record value origins.
10. **Test:** precedence, merge, conflicts, algebraic properties, and security boundaries.
11. **Observe:** provide ways to explain final values without exposing secrets.
12. **Document:** record semantics clearly so all consumers understand the same outcome.

## Key Takeaways

Precedence determines which source wins; override replaces a value within a scope; merge combines partial specifications according to rules. To keep outcomes predictable, define semantics separately for scalars, objects, lists, nulls, deletions, and conflicts. Source order can make composition non-commutative; applying the same layer twice may not be idempotent if it appends or triggers side effects. Keep resolvers deterministic, control override permissions per path, retain provenance, and test the properties your system expects. Then multiple configuration layers can compose into a clear effective specification for the engine to execute.
