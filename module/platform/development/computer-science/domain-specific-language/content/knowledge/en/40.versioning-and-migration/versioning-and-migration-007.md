# Feature Flags

A **feature flag** is a mechanism that enables or disables part of an application's behavior via configuration or runtime evaluation. Instead of creating a new build whenever active behavior needs to change, the system checks the flag state and branches accordingly.

Within the **Versioning and Migration** chapter for DSLs, feature flags enable phased rollouts, testing new behaviors, gradual transitions between two implementations, and rapid recovery during incidents. A DSL can declare flags, defaults, targeting rules, owners, expirations, and fallback behavior when a flag cannot be resolved.

Example:

~~~text
feature "new-checkout" {
    default = false
    owner = "commerce-team"
    expires = "2027-03-31"
}

workflow Checkout {
    if featureEnabled("new-checkout") {
        run NewCheckoutFlow
    } else {
        run LegacyCheckoutFlow
    }
}
~~~

This syntax is illustrative. A real system may fetch flag states from config files, databases, a control plane, or a dedicated flag service. What matters is that flag decisions have clear semantics, governance, and observability.

## 1. What Is a Feature Flag?

A feature flag is a named configuration condition controlling whether a feature or behavioral branch executes.

~~~text
if featureEnabled("new-search") {
    useNewSearchEngine()
} else {
    useLegacySearchEngine()
}
~~~

Depending on deployment architecture, flags can toggle without modifying source code. Simple flags are booleans; advanced flags support targeting rules, percentage rollouts, or segments.

### 1.1. Flags vs. Configuration

General configuration describes operational parameters such as timeouts, endpoints, or worker counts. Feature flags focus on selecting features or behavioral versions.

A feature flag is a form of configuration, yet carries dedicated lifecycle and governance requirements.

### 1.2. Flags vs. Releases

A release is a packaged, published software version. Feature flags let new code ship in a release while remaining enabled only for selected users or environments.

This decouples code deployment from feature release.

### 1.3. Flags vs. Permissions

Feature flags govern whether a feature is offered under a rollout policy. Permissions or authorization govern whether a principal is allowed to perform an action.

Never substitute feature flags for access control checks. An enabled feature must still authenticate and authorize requests.

### 1.4. Flags vs. Experiments

Experiments split users into variants to measure impact. Feature flags can supply the bucketing mechanism, though experiments additionally need assignment stability, metrics, hypotheses, and statistical analysis.

## 2. Why Use Feature Flags?

Feature flags lower software change risk and support flexible release workflows.

Common goals include:

- Deploying code before exposing the feature to users.
- Rolling out by environment or user cohort.
- Gradually ramping traffic percentages.
- Testing two or more variants.
- Quickly disabling misbehaving features.
- Transitioning from a legacy implementation to a new one.
- Supporting schema or backend migrations.
- Enabling internal preview features for test groups.
- Managing conditional features per tenant or region.

### 2.1. Decoupling Deploy and Release

Deployment pushes code to an environment. Release exposes the feature to users. Flags allow those two events to happen independently.

### 2.2. Controlled Rollouts

Rather than enabling for everyone at once, start with internal users, expand to a small percentage, and ramp up as metrics stay healthy.

### 2.3. Fast Rollback Behavior

If the new branch misbehaves, toggling the flag off reverts to the legacy branch without rebuilding or redeploying—provided the old branch remains present and data-compatible.

### 2.4. Migration Safety

During migrations, flags govern reads or writes against the new implementation, allowing step-by-step transitions and observation.

## 3. Types of Feature Flags

Not all flags share the same purpose or lifespan.

| Type | Purpose | Typical lifespan |
|---|---|---|
| Release flag | Hide unreleased features | Short-lived |
| Experiment flag | Split traffic across variants | Duration of experiment |
| Operational flag | Tune operational behavior | Potentially long-lived |
| Kill switch | Rapidly disable a feature or dependency | Always ready |
| Permission flag | Enable capabilities by plan or entitlement | Long-lived; needs separate authz check |
| Migration flag | Control data or implementation cutovers | Bounded end state |

### 3.1. Release Flags

Release flags keep unfinished or unannounced code disabled until the launch team is ready.

### 3.2. Experiment Flags

Experiment flags assign users to control and treatment groups. Assignment must stay sticky so a user does not flip variants across requests.

### 3.3. Operational Flags

Operational flags let operators tune runtime behavior, such as reducing worker concurrency or disabling an unhealthy integration.

### 3.4. Kill Switches

Kill switches prioritize rapid shutoff. They need highly reliable evaluation paths and safe defaults if the control plane is unreachable.

### 3.5. Migration Flags

Migration flags direct reads/writes between old and new systems or shift traffic between backend versions.

### 3.6. Permissions and Entitlements

An entitlement flag may represent which service tier includes a feature. However, authorization must still be enforced on the backend; UI visibility is never a security boundary.

## 4. Boolean Flags and Multi-Variant Flags

Boolean flags have two states: enabled and disabled. Multi-variant flags return one of several variants.

### 4.1. Boolean Flags

~~~text
feature "new-invoice" {
    default = false
}
~~~

Booleans fit straightforward choices between new and legacy behavior.

### 4.2. Multi-Variant Flags

~~~text
feature "search-layout" {
    default = "control"
    variants = ["control", "compact", "expanded"]
}
~~~

Multi-variant flags support experiments or staged migrations. Define the default variant and behavior when an unknown variant is received.

### 4.3. Typed Flags

A flag can return numbers, strings, or typed configuration values. Example:

~~~text
feature "search-limit" {
    type = Integer
    default = 20
}
~~~

Typed flags require schemas, ranges, and validation to prevent incompatible runtime values.

### 4.4. Do Not Turn Every Config into a Flag

If a value changes continuously and does not represent a feature toggle, regular configuration is more appropriate. Flag proliferation multiplies code branches and governance overhead.

## 5. Declaring Flags in a DSL

A DSL can provide declaration blocks defining flags and metadata.

~~~text
feature "new-checkout" {
    type = Boolean
    default = false
    owner = "commerce-team"
    description = "Enable the updated checkout flow"
    category = "release"
    expires = "2027-03-31"
}
~~~

### 5.1. Flag Keys

Flag keys must be unique within a namespace or project. Use descriptive names tied to the feature or intent, avoiding generic names like `flag1`.

### 5.2. Description

Descriptions explain which behavior the flag controls and its blast radius.

### 5.3. Owner

The owner is the team or individual responsible for toggling, incident response, and cleanup once rollout completes.

### 5.4. Category

Categories distinguish release, experiment, operational, and migration flags.

### 5.5. Expiration

Expiration or review dates remind owners to evaluate flags. Expirations should not auto-delete flags if deletion could unexpectedly alter live behavior.

### 5.6. Default Value

Defaults must be declared explicitly. If the flag provider is unreachable, the runtime needs a deterministic fallback policy.

### 5.7. Scope

Flags may be scoped globally or per environment, tenant, user, or request. Scopes determine targeting eligibility and precedence.

## 6. Evaluating Flag State

Runtimes expose an API or expression to query flag states.

Example:

~~~text
if featureEnabled("new-checkout") {
    processNewCheckout()
}
~~~

### 6.1. Boolean Evaluation

Evaluation returns `true` or `false` per configuration and targeting rules.

### 6.2. Typed Evaluation

For multi-variant flags, the runtime returns the selected variant or typed value. Callers must handle defaults and unknown variants.

### 6.3. Evaluation Context

An evaluation context may contain:

- Environment.
- Tenant ID.
- User ID.
- Region.
- Account plan.
- Application version.
- Approved request attributes.

Include only necessary fields. Never inject PII or secrets into targeting contexts without justification and safeguards.

### 6.4. Stable Identity

Percentage rollouts require a stable key such as user ID or tenant ID. Generating fresh random values per request causes the same user to bounce between variants.

### 6.5. Evaluation Consistency

Within a single request or transaction, repeated reads of the same flag may need identical results. Runtimes should define snapshot or per-request evaluation consistency.

### 6.6. Evaluation Result Metadata

Alongside the value, the engine can return reasons or metadata such as matched rule, selected variant, and config revision. Metadata aids diagnostics but requires redaction.

## 7. Targeting Rules

Targeting rules specify which subjects receive the flag.

Example:

~~~text
feature "new-checkout" {
    default = false

    targeting {
        environment in ["development", "staging"] -> true
        tenant in ["tenant-alpha", "tenant-beta"] -> true
    }
}
~~~

### 7.1. Environment Targeting

Enable flags in development and staging before enabling in production.

### 7.2. User Targeting

Target internal users or testers using backend-authenticated identities.

### 7.3. Tenant Targeting

Enabling features for specific tenants supports customer-by-customer or organization-level rollouts.

### 7.4. Region Targeting

Features may roll out regionally when dependencies or regulatory rules differ.

### 7.5. Attribute Targeting

Rules may evaluate account plans, client versions, or business attributes. Validate attribute sources and never trust spoofable client-supplied claims.

### 7.6. Rule Precedence

When multiple rules match, the DSL must define priority order, first-match, or combination rules. Otherwise, identical contexts yield nondeterministic results.

### 7.7. Default Rule

A fallback outcome must exist when no targeting rule matches, usually taken from the flag declaration or a default policy.

## 8. Percentage Rollouts

Percentage rollouts activate a flag for a slice of subjects.

Example:

~~~text
feature "new-search" {
    default = false
    rollout {
        percentage = 10
        stickiness = "userId"
    }
}
~~~

### 8.1. Deterministic Bucketing

The runtime hashes the flag key together with a stable identity to assign a bucket. Identical identity and rollout config yield consistent buckets.

### 8.2. Gradual Ramp-Up

A rollout may step through 1%, 5%, 10%, 25%, 50%, and 100%, with observation windows and stop conditions at each step.

### 8.3. Stickiness

Stickiness defines the bucketing unit: user, tenant, session, or device. Pick a key matching the scope where consistency matters.

### 8.4. Bucket Stability

Changing hash algorithms, salts, or bucketing keys shifts users across buckets. Version bucketing algorithms whenever assignments must stay stable across releases.

### 8.5. Percentage Is Not Sample Size

10% traffic does not guarantee statistical power. Experiments must compute sample sizes and runtime durations independently.

### 8.6. Rollout and Capacity

Shifting traffic to a new backend can overload it even at low percentages. Monitor capacity and downstream load throughout ramp-up.

## 9. Experiments and Variant Assignment

Experiments use flags to route subjects into distinct variants.

### 9.1. Control and Treatment

Control is the baseline experience; treatment is the candidate variant under evaluation.

~~~text
experiment "checkout-button" {
    variants = {
        control = 50
        green = 25
        compact = 25
    }
    assignmentKey = "userId"
}
~~~

### 9.2. Mutually Exclusive Experiments

When users entering multiple concurrent experiments could confound results, use namespaces or layers to isolate assignments.

### 9.3. Assignment Persistence

Persist assignments or use deterministic bucketing so users remain in one variant throughout the experiment.

### 9.4. Exposure Events

Record exposure only when a user actually encounters or uses the treatment, not merely whenever the runtime evaluates the flag.

### 9.5. Metrics

Define primary metrics, guardrail metrics, target populations, and observation windows before starting an experiment.

### 9.6. Avoid Arbitrary Mid-Flight Variant Edits

Altering ratios or variant mappings mid-experiment shifts assignments and invalidates results. Record configuration revisions.

## 10. Flag Evaluation and Caching

Flag providers may run in-process or remotely. Caching cuts network overhead at the cost of propagation delay.

### 10.1. Local Evaluation

The runtime holds a config snapshot in memory and evaluates locally, reducing latency and eliminating per-request network calls.

### 10.2. Remote Evaluation

The runtime sends context to a flag service and receives decisions. This centralizes policy but adds latency and network coupling.

### 10.3. Polling

SDKs fetch updated configurations periodically. Polling is simple, though updates lag until the next interval.

### 10.4. Streaming Updates

Providers push updates over streams or event channels. Implement reconnection, ordering, and snapshot recovery.

### 10.5. Cache TTL

TTL governs how long snapshots remain valid. Short TTLs speed up updates while increasing provider load.

### 10.6. Stale Configurations

When the provider is unreachable, runtimes may retain last-known-good snapshots or fall back. Choose policies according to each flag's risk profile.

### 10.7. Cache Invalidation

Configuration revisions or version numbers let runtimes detect newer snapshots and discard out-of-order stale events.

## 11. Failure Modes and Default Behavior

Feature flags are application dependencies. Runtimes must handle unreachable providers and malformed configurations gracefully.

### 11.1. Provider Unavailable

Failure scenarios include network timeouts, DNS failures, authentication failures, service outages, or startup before initial snapshot load.

### 11.2. Fail Open vs. Fail Closed

Fail open keeps the feature active or permits requests to proceed on evaluation errors. Fail closed selects the safer state—typically disabled or denying the action.

No single default fits every flag:

- A new UI can fall back to the legacy UI.
- A new data-writing path may need to fail closed.
- A kill switch for a critical dependency needs a reliable shutoff path.

### 11.3. Last-Known-Good

Runtimes may keep the last valid snapshot in memory or on disk. Track snapshot age and alert when stale beyond limits.

### 11.4. Unknown Flags

When code queries an undeclared flag, define whether the runtime returns a default, logs a warning, or fails. Warnings in development catch typos early.

### 11.5. Type Mismatches

If the provider supplies a string for a flag declared `Boolean`, reject or fall back per policy. Never silently coerce types if doing so causes surprising behavior.

### 11.6. Deterministic Fallbacks

Fallbacks must be deterministic and codified in declarations or policies—never chosen ad hoc differently by each service.

## 12. Kill Switches and Operational Control

Kill switches are flags engineered to shut off risky behaviors or failing dependencies rapidly.

### 12.1. Emergency Disable

Kill switches can disable integrations, endpoints, workflows, or resource-intensive branches.

### 12.2. Fast Propagation

Define propagation SLA from operator action to every running instance. Slow polling loops may be unacceptable during fast-moving incidents.

### 12.3. Local Emergency Overrides

Runtimes can support local overrides when the control plane is unreachable. Restrict override permissions, audit usage, and enforce automatic expiration.

### 12.4. Fail-Safe Defaults

Choose kill-switch defaults by risk. If a flag guards a hazardous operation, uncertain states should halt execution.

### 12.5. Testing Kill Switches

Exercise kill switches periodically. An untested shutoff path often fails precisely when an incident hits.

## 13. Feature Flags in Migrations

Migrations often require shifting gradually from legacy implementations or data models to new ones. Flags orchestrate each phase.

### 13.1. Branch Migration

~~~text
if featureEnabled("new-pricing-engine") {
    result = newPricingEngine.calculate(order)
} else {
    result = legacyPricingEngine.calculate(order)
}
~~~

### 13.2. Shadow Reads

Execute reads via the new implementation while serving requests with the legacy result, logging discrepancies for evaluation.

### 13.3. Dual Writes

Some migrations write to both old and new systems. Define write ordering, partial-failure handling, idempotency, and reconciliation.

### 13.4. Read Switch

Once new data is synchronized and verified, flip the flag to route reads to the new datastore.

### 13.5. Write Switch

Shift the write path once rollback plans are ready and compatibility is confirmed.

### 13.6. Removing Legacy Paths

When migration finishes and stabilizes, delete both the flag and the old implementation. Never leave dual code paths lingering indefinitely without need.

## 14. Backward Compatibility and Data Compatibility

Disabling a flag will not restore system health if data has already been written in a new schema.

### 14.1. Expand-and-Contract

Safe migrations generally follow four stages:

1. Expand: add new fields or schemas while keeping legacy schema support.
2. Migrate: backfill data and update consumers.
3. Switch: route traffic to the new implementation.
4. Contract: delete old fields or code once zero consumers remain.

### 14.2. Read Compatibility

New code can read both old and new schemas during transitions. References and migration plans must specify mappings.

### 14.3. Write Compatibility

If old and new code write concurrently, formats and invariants must stay compatible. Dual writes alone do not guarantee consistency.

### 14.4. Rollback Compatibility

Before enabling a flag, verify whether disabling it remains safe. If new code writes records unreadable by old code, flag-based rollback is unsafe.

### 14.5. Irreversible Migrations

If a migration cannot be reversed, secure backups, recovery plans, and approvals before shifting traffic.

## 15. Flag Dependencies and Composition

A feature may depend on other flags or capabilities.

### 15.1. Flag Dependencies

~~~text
feature "new-checkout" {
    requires = ["new-payment-api"]
}
~~~

If `new-payment-api` is off, `new-checkout` must not activate.

### 15.2. Dependency Graphs

~~~text
new-checkout
    |
    v
new-payment-api
    |
    v
payment-token-v2
~~~

### 15.3. Cycle Detection

Flag dependencies must stay acyclic. Compilers or config validators should detect and reject cycles.

### 15.4. Composite Flags

Composite conditions combine multiple flags and context checks:

~~~text
checkoutAvailable =
    featureEnabled("new-checkout")
    and featureEnabled("payment-v2")
    and environment != "maintenance"
~~~

### 15.5. Evaluation Order

If dependencies invoke provider calls or side effects, specify evaluation order. Better yet, keep evaluations pure against snapshot configurations.

### 15.6. Avoiding Flag Explosion

Deeply interdependent flags make behavior hard to predict. Consolidate related conditions into clearly named capabilities or policies.

## 16. Flag Governance and Lifecycle

Flags require owners and retirement plans. Long-lived temporary flags multiply code paths and test complexity.

### 16.1. Flag Inventory

A registry may track:

- Key.
- Description.
- Owner.
- Category.
- Creation date.
- Expiration or review date.
- Default.
- Current state.
- Environment scope.
- Related release or migration.

### 16.2. Lifecycle States

A common lifecycle:

~~~text
Proposed
   |
   v
Active / Rolling out
   |
   v
Fully enabled
   |
   v
Cleanup scheduled
   |
   v
Removed
~~~

Experiments may enter completed or archived states. Operational flags live longer yet still need owners and periodic reviews.

### 16.3. Expiration

Expiration dates prompt review or cleanup. Systems can notify owners when deadlines arrive.

### 16.4. Stale Flags

Stale flags are obsolete flags lingering in code or registries. They bloat test matrices and leave unmonitored branches behind.

### 16.5. Ownership Transfer

When team or service ownership shifts, transfer flag ownership so flags are not orphaned.

### 16.6. Change Approvals

Flags affecting billing, security, or critical data may require peer approval before toggling in production.

## 17. Audits and Change History

Toggling flags changes application behavior without code deploys, making change history vital.

### 17.1. Audit Events

An audit event should record:

- Flag key.
- Previous and new values.
- Environment or scope.
- Actor or service identity.
- Timestamp.
- Reason or change ticket.
- Configuration revision.

### 17.2. Who Changed What

Audits answer who toggled a flag, when, in which environment, and from which state to which state.

### 17.3. Configuration Rollback

Reverting to an earlier config revision requires verifying that active code still supports the schema and flag keys in that revision.

### 17.4. Separation of Duties

Flag authors may differ from approvers or production operators. Enforce role-based permissions.

### 17.5. Audit Retention

Retain flag history to meet operational and compliance needs. Current state alone is insufficient for incident investigations.

## 18. Security and Privacy

Targeting and flag evaluation often use user or tenant attributes. Protect data and prevent flags from becoming authorization bypasses.

### 18.1. Trusted Evaluation Contexts

User IDs, tenant IDs, and roles must originate from authenticated identity contexts. Never trust raw client-supplied targeting claims.

### 18.2. Server-Side Evaluation

Security and entitlement checks must evaluate server-side. Client-side flags should control only UI presentation and user experience.

### 18.3. No Secrets in Flag Values

Never store tokens, passwords, or private keys in flag values. Flag providers are not secret managers.

### 18.4. PII Minimization

Pass only attributes required for targeting. Avoid writing raw user attributes into evaluation logs unnecessarily.

### 18.5. Access Control

Restrict who can create, modify, toggle, and view targeting rules. Read permissions may differ from write permissions.

### 18.6. Configuration Tampering

Deliver configs over trusted channels with integrity checks or signatures where appropriate. Clients must reject configs from unverified sources.

## 19. Observability and Metrics

Flags must be observable to confirm they evaluate, activate, and perform as intended.

### 19.1. Evaluation Metrics

Track evaluation counts, enabled/disabled ratios, variant distributions, evaluation errors, and provider latency.

### 19.2. Exposure Metrics

Exposure events record when users genuinely see or exercise a feature—distinct from raw evaluation counts.

### 19.3. Business Metrics

Monitor conversions, error rates, latency, revenue, or domain metrics tied to the rollout.

### 19.4. Guardrail Metrics

Guardrails such as crash rates, failed transactions, or tail latency catch regressions during ramp-up.

### 19.5. Correlation

Tag metrics and traces with flag keys, variants, and config revisions to correlate incidents with rollout changes.

### 19.6. Cardinality

Never use unbounded user IDs or tenant IDs as high-cardinality metric labels. Use aggregates or bounded trace attributes.

## 20. Testing Feature Flags

Flags introduce branching behavior, requiring tests across critical states.

### 20.1. Testing Enabled and Disabled

For boolean flags, test both the enabled and disabled branches.

### 20.2. Testing Defaults

Test behavior when flags are undeclared, providers have not loaded, or configurations are missing.

### 20.3. Testing Targeting

Test matching and non-matching contexts, including precedence when multiple rules fire.

### 20.4. Testing Variants

Test every valid variant plus handling of unknown variants.

### 20.5. Testing Provider Failures

Simulate timeouts, stale snapshots, invalid payloads, and authentication failures.

### 20.6. Testing Deterministic Assignment

Verify that identical identities land in the same bucket under the same config revision.

### 20.7. Testing Migration Rollbacks

Test toggling a flag off after new data has been written. Confirm old code still reads the data or a recovery path exists.

### 20.8. Test Matrices

Avoid testing every permutation of dozens of flags unnecessarily. Test high-risk combinations, coupled dependencies, and core invariants.

## 21. Flags in DSL Compilers and Runtimes

Compilers and runtimes divide flag responsibilities cleanly.

### 21.1. Compile-Time Declarations

Compilers validate flag keys, types, duplicate declarations, defaults, and dependency cycles.

### 21.2. Runtime Evaluation

Runtimes resolve states using environment, identity, and targeting contexts.

### 21.3. Static Reference Checking

Compilers detect references to undeclared flags as well as declared-but-unused flags.

### 21.4. Type-Safe Accessors

DSLs can generate typed accessors:

~~~text
flags.newCheckout.enabled(context)
flags.searchLimit.value(context)
~~~

Typed accessors eliminate typos and type mismatches.

### 21.5. Snapshot Semantics

An execution can pin one configuration snapshot so mid-flight flag toggles do not send one workflow down inconsistent branches.

### 21.6. Dynamic Refresh

Runtimes can receive updated config revisions. Define explicitly when new revisions apply to in-flight versus new requests.

## 22. Performance and Reliability

Flag evaluation often sits on the hot request path. Poor design adds latency or fragile dependencies.

### 22.1. Local Caches

Local evaluation from snapshots keeps latency low and avoids per-request network hops.

### 22.2. Batch Evaluation

When workflows read many flags, resolve one shared context or snapshot rather than calling the provider individually per flag.

### 22.3. Avoid Repeated Evaluation

When a single request checks the same flag multiple times, cache the decision in request context for consistency.

### 22.4. Bounded Refreshes

Polling and streaming need backoff, jitter, and reconnect bounds to avoid thundering herds when providers recover.

### 22.5. Startup Readiness

If an application requires a valid flag snapshot before serving traffic, fail readiness checks until loaded. Document explicitly if fallback defaults are permitted instead.

### 22.6. Provider Redundancy

Flag services may require redundancy, replication, and disaster recovery, yet runtimes must still behave deterministically when disconnected.

## 23. Rollout Plans

Design rollouts as gated steps with clear stop criteria.

Example:

~~~text
Internal users
      |
      v
1% production traffic
      |
      v
5% and observe
      |
      v
25% and observe
      |
      v
50% and observe
      |
      v
100% rollout
      |
      v
Remove temporary flag
~~~

### 23.1. Pre-Rollout

Verify code deployment, safe defaults, dashboards, rollback paths, and on-call owners.

### 23.2. Small Cohorts

Start with a small group to validate functional behavior and load impact.

### 23.3. Guardrail Gates

Increase traffic percentages only when error rates, latency, and business metrics remain within thresholds.

### 23.4. Pause and Rollback

If metrics degrade, halt rollout or disable the flag, recording the config revision and reason.

### 23.5. Completion

Once fully enabled and stable, schedule removal of the flag and legacy code branch.

## 24. Flag Debt and Cleanup

Feature flags add conditional branches. Uncleaned flags complicate every subsequent change.

### 24.1. Flag Debt

Flag debt is the maintenance drag from stale temporary flags, missing owners, or obsolete targeting rules.

### 24.2. Cleanup Criteria

A flag is ready for removal when:

- Rollout is at 100% complete.
- Flag-based rollback is no longer needed.
- Data migrations have finished.
- Metrics are stable.
- Owners confirm the old path is obsolete.

### 24.3. Removing Declarations and Branches

Delete flag declarations, accessors, targeting rules, tests, and docs together.

### 24.4. Choosing Permanent Behavior

When deleting a flag, promote the winning branch as permanent default and verify side effects and cleanup rather than blindly stripping conditionals.

### 24.5. Registry Cleanup

Mark flags archived or removed in registries to preserve history and prevent accidental key reuse.

## 25. Versioning Flag Configurations

Flag configurations evolve independently of code releases and need their own versions or revisions.

### 25.1. Configuration Revisions

Every edit can generate a monotonic revision or immutable revision ID.

### 25.2. Compatibility with Code Versions

New code may reference new flags. When configs have not published yet, runtimes must handle unknown flags safely.

### 25.3. Rolling Back Revisions

Previous revisions can be restored after verifying current code still supports the schemas and keys in that revision.

### 25.4. Schema Evolution

When flag providers change payload schemas, SDKs and control planes require versioning to prevent parsing failures.

### 25.5. Audit Relations

Deployment records and flag revisions should link together to reconstruct live behavior at any historical timestamp.

## 26. DSL Example: Managing Rollouts and Migrations

Example of a service migrating from an old pricing engine to a new one:

~~~text
feature "pricing-v2" {
    type = Boolean
    default = false
    owner = "pricing-platform"
    category = "migration"
    expires = "2027-02-28"

    targeting {
        environment == "staging" -> true
        tenant in ["pilot-a", "pilot-b"] -> true
    }

    rollout {
        percentage = 10
        stickiness = "tenantId"
    }
}

service Pricing {
    calculate(order) {
        if featureEnabled("pricing-v2", context) {
            return pricingV2.calculate(order)
        }

        return pricingV1.calculate(order)
    }
}
~~~

A real rollout may proceed as:

1. Deploy code containing both `pricingV1` and `pricingV2`.
2. Keep the default disabled in production.
3. Enable in staging and run integration tests.
4. Enable for pilot tenants.
5. Ramp percentage against guardrails.
6. Monitor price differences, latency, and error rates.
7. Cut over to 100% once outcomes stabilize.
8. Delete `pricingV1` and the flag after the rollback window ends.

### 26.1. Shadow Comparison

Initially, compute both results while returning only the legacy result:

~~~text
oldResult = pricingV1.calculate(order)
newResult = pricingV2.calculate(order)

recordDifference(oldResult, newResult)
return oldResult
~~~

Shadow execution must suppress duplicate side effects. If the pricing engine writes logs, emits events, or calls external services, use read-only or simulation mode.

### 26.2. Cutover

Once verified, toggle the flag to return the new result, logging the config revision and cutover timestamp.

### 26.3. Rollback

If `pricingV2` misbehaves, disable the flag to revert to `pricingV1`—safe only as long as data and contracts stay compatible.

## 27. Troubleshooting Feature Flags

When a feature does not activate as expected, diagnose step by step.

### 27.1. Unknown Flag

Check flag key, namespace, declaration, and published configuration.

### 27.2. Wrong Environment

Inspect the actual runtime environment context against targeting rules.

### 27.3. User Not Targeted

Check user identity, tenant, attributes, and rule precedence. Never rely on unauthenticated client attributes.

### 27.4. Percentage Mismatch

Verify stable key, hash algorithm, salt, bucket bounds, and active revision.

### 27.5. Stale Configuration

Inspect snapshot age, polling intervals, stream connections, and config revisions.

### 27.6. Type Mismatch

Compare the declared type against provider payloads and SDK versions.

### 27.7. Cache Inconsistency

Check whether instances hold different revisions by comparing metadata and update timestamps.

### 27.8. Flag Enabled Yet Feature Fails

Flags only pick code branches. Still inspect dependencies, permissions, data compatibility, and runtime errors inside the new branch.

## 28. Common Mistakes

**Using feature flags instead of authorization.** Flags do not establish user permissions.

**Omitting defaults.** When providers fail or flags are unpublished, behavior diverges across instances.

**Making remote flag calls on every request.** Adds latency and creates hard runtime coupling to the control plane.

**Missing stable identities for rollouts.** Users bounce unpredictably between variants across requests.

**Ramping percentages without watching capacity.** New backends saturate under rising traffic.

**Ignoring data compatibility.** Toggling a flag off after writing a new schema leaves old code unable to read data.

**Dual-writing without reconciliation.** Two datastores silently drift when partial writes fail.

**Leaving temporary flags too long.** Accumulated branches inflate maintenance and testing overhead.

**Lacking owners or expiration dates.** Nobody takes responsibility for retiring obsolete flags.

**Skipping audit logs.** Incident responders cannot tell who changed flag state beforehand.

**Letting clients supply targeting contexts.** Users spoof tenants, roles, or account plans.

**Altering experiment assignments arbitrarily.** Measurement validity collapses mid-flight.

## 29. Key Takeaways

- Feature flags control runtime branches and decouple deployment from release.
- Flags differ from permissions; enforce authorization separately.
- Release, experiment, operational, kill switch, entitlement, and migration flags have distinct roles and lifecycles.
- Flags can be boolean, multi-variant, or typed values.
- Declarations should specify key, type, default, owner, category, scope, and expiration/review date.
- Evaluation contexts need trusted identities and minimal necessary attributes.
- Targeting rules require explicit precedence and default behavior.
- Percentage rollouts rely on deterministic bucketing and stable identities.
- Experiments require sticky assignments, exposure events, metrics, and guardrails.
- Local evaluation and caching cut latency while requiring freshness and invalidation controls.
- Provider failures need risk-aligned fallback policies.
- Migration flags coordinate shadow reads, dual writes, cutovers, rollbacks, and cleanup.
- Data compatibility governs whether toggling a flag off remains safe after writing new data.
- Flag configurations require versioning, auditing, access control, and observability.
- Temporary flags must be retired after rollout to curb flag debt.

## 30. Self-Check Questions

1. What is a feature flag, and how does it decouple deploy from release?
2. How does a feature flag differ from permissions or authorization?
3. Distinguish release flags, experiment flags, operational flags, kill switches, and migration flags.
4. How do boolean flags, multi-variant flags, and typed flags differ?
5. What metadata should a flag declaration contain?
6. Which attributes belong in an evaluation context, and why must identities be trusted?
7. How do targeting rules and rule precedence work?
8. How do deterministic bucketing and stickiness keep rollouts consistent?
9. How does an exposure event differ from an evaluation event?
10. What are the trade-offs among local evaluation, remote evaluation, polling, and streaming?
11. How do fail-open, fail-closed, and last-known-good policies differ?
12. What properties make a kill switch dependable during incidents?
13. How do shadow reads and dual writes support migrations?
14. Why can flag-based rollback become unsafe after schema migrations?
15. How do you manage flag dependencies and detect dependency cycles?
16. What details should audit history capture when a flag changes?
17. Which metrics should be monitored during a rollout?
18. Why do temporary flags need expirations, owners, and cleanup?
19. Design a rollout plan taking a new implementation from staging to 100% production.
20. Describe how to test and roll back a feature-flag-controlled migration.
