# Boundaries Between Dynamic Configuration and Feature Flag Systems

Spring Cloud Config enables multiple Spring Boot applications to receive centralized configuration by application, profile, and label. When a value such as a timeout, endpoint, or connection limit needs to change, teams can update the repository and ask clients to refresh. However, not every decision to alter application behavior should be modeled as a property in Config Server.

**Dynamic configuration** describes the parameters an application operates with. A **feature flag** decides whether a product capability is enabled for a specific user, user group, or traffic percentage. Both mechanisms can rely on configuration data, yet they differ in purpose, rate of change, evaluation semantics, and lifecycle.

## 1. Distinguishing operational configuration from feature flags

Operational configuration typically controls how an instance or service behaves:

```yaml
acme:
  billing:
    connect-timeout: 3s
    max-connections: 40
    retry:
      max-attempts: 3
```

These values are usually managed by environment, application, and release. They change relatively infrequently, are reviewed like infrastructure changes, and are typically loaded at startup or refreshed through a controlled procedure.

Feature flags control a product or behavioral decision that can be toggled independently of code deployment:

```text
new-invoice-layout = enabled for internal users
express-checkout = enabled for 10% of eligible traffic
new-pricing-engine = disabled
```

A feature flag system typically supports request- or user-context evaluation, attribute-based targeting, percentage rollouts, kill switches, change history, and auditing. These capabilities do not appear automatically simply by storing a boolean in Config Server.

| Criterion | Dynamic configuration | Feature flag |
| --- | --- | --- |
| Question | Which parameters should the service run with? | Which feature is enabled for whom? |
| Scope | Usually per application, profile, environment, or instance | Can target per user, tenant, group, request, segment, or traffic percentage |
| Cadence | Usually follows configuration release workflows | Can change independently of code releases and more frequently |
| Evaluation | Bound into `Environment`/beans or read as configuration | Evaluated against an evaluation context at the call site |
| Rollout | Usually updated by environment/service | Supports gradual rollout, targeting, experiments, and kill switches |
| Governance | Git review, labels, profiles, refresh | Owner, state, targeting, history, expiry, and cleanup |

## 2. When to use Spring Cloud Config?

Spring Cloud Config fits operational configuration that requires centralized management:

- Environment-dependent service URLs.
- Timeouts, retry limits, pool sizes, and operational thresholds.
- Logging levels or controlled diagnostic modes.
- Integration settings for external systems.
- Shared defaults and application/profile-specific overrides.
- Startup configuration requiring versioning, review, and traceability via Git labels.

For example, changing a database connection timeout from `2s` to `3s` is an operational parameter change. The team can update the file in Git, review, merge, verify the Config Server response, and refresh or roll out clients according to policy.

Config Server can also store a boolean such as `features.new-invoice-layout=true`. This works well when the flag is simple, the toggle scope is an entire application or environment, and no user targeting, percentage rollout, experimentation, or specialized auditing is needed. Once requirements expand into feature lifecycle management, use a dedicated feature flag system or an evaluation platform with a clear contract.

## 3. When is a feature flag system needed?

Feature flags fit when teams need to decouple code deployment from behavior activation. Examples:

- Deploy new code while keeping the feature off until testing completes.
- Enable a feature only for internal staff or pilot tenants.
- Enable for 5%, 10%, then 50% of traffic while monitoring errors and business metrics.
- Rapidly disable a misbehaving capability without rebuilding the application.
- Run experiments with variants and analyze outcomes.
- Toggle a feature by region or customer segment.

A feature flag system typically includes a control plane for flag administration, an SDK or client for evaluation, an evaluation context, local caching/state, audit logs, and sometimes analytics/experiment assignment. SDKs may receive updates via polling or streaming and evaluate flags locally to avoid a network call per request.

Not every feature flag product supports all of these capabilities. When choosing a tool, evaluate targeting, consistency, Java SDK quality, Spring Boot support, offline behavior, auditing, access controls, and export/backup support for flag definitions.

## 4. Types of feature toggles and their lifecycles

Not all flags serve the same purpose. Classification helps determine appropriate lifetimes and removal workflows.

| Flag type | Purpose | Typical lifecycle |
| --- | --- | --- |
| Release toggle | Deploy code first, enable feature later | Temporary; remove once rollout finishes |
| Experiment toggle | Distribute variants to measure outcomes | Temporary; remove once experiment concludes and results are finalized |
| Operational toggle | Disable functionality to shed load or mitigate incidents | Longer-lived, but requires an owner and periodic review |
| Permission/entitlement toggle | Control capabilities per user/tenant | Usually entitlement data with separate governance; should not act as primary authorization |

Release toggles accumulate technical debt if left without expiration dates. Operational kill switches may remain long-lived, but require an owner, runbook, and testing. Experiment toggles should document hypothesis, control group, duration, and exit criteria.

## 5. Recommended architectural boundary

An architecture can use Spring Cloud Config for operational parameters alongside a feature flag provider for context-aware decisions:

```mermaid
flowchart LR
    G[Git config repository] --> CS[Spring Cloud Config Server]
    CS --> APP[Spring Boot service]
    FF[Feature flag control plane] --> SDK[Feature flag SDK/cache]
    SDK --> APP
    APP --> ENV[Spring Environment / @ConfigurationProperties]
    APP --> DEC[Feature evaluation]
```

In this model:

- Config Server supplies URIs, timeouts, connection pools, and environment-specific integration settings.
- The feature flag control plane manages states, targeting, rollouts, and auditing.
- The SDK/cache provides flag data so the application evaluates at the point of use.
- Business code calls an internal abstraction instead of depending directly on vendor SDKs everywhere.

If an organization only needs to toggle entire features per environment, Config Server may suffice. Once user/tenant targeting, percentage rollouts, experiments, or rapid kill switches are needed, separate feature evaluation semantics from operational configuration.

## 6. Example separating operational config from flags

Config Server can provide the feature provider's endpoint and connection timeout:

```yaml
acme:
  feature-service:
    endpoint: https://flags.internal.example
    connect-timeout: 500ms
    refresh-interval: 30s
```

Credentials for accessing the feature provider should come from a secret manager or platform workload identity, never plaintext in Git.

The feature flag service can manage:

```text
new-invoice-layout:
  enabled: true
  targeting:
    segment: internal-users

express-checkout:
  enabled: true
  rollout: 10%
```

The structure above only illustrates business intent; actual schemas depend on the feature flag platform. Do not assume Config Server understands `targeting` or `rollout` or splits traffic percentages on its own. If building this capability in-house, the team owns deterministic assignment, context validation, caching, auditing, concurrency, and analytics.

## 7. Evaluating flags at the call site in Spring Boot

Business code should depend on a small abstraction so providers can be swapped or tests written without initializing the entire SDK in every test.

```java
public interface FeatureDecisions {
    boolean enabled(String flagKey, EvaluationContext context,
                    boolean defaultValue);
}
```

The evaluation context can carry non-sensitive attributes needed for targeting:

```java
public record EvaluationContext(
        String userId,
        String tenantId,
        String region,
        Set<String> groups) {
}
```

Example usage inside a service:

```java
@Service
public class InvoiceService {
    private final FeatureDecisions features;
    private final InvoiceRenderer legacyRenderer;
    private final InvoiceRenderer newRenderer;

    public InvoiceService(FeatureDecisions features,
                          InvoiceRenderer legacyRenderer,
                          InvoiceRenderer newRenderer) {
        this.features = features;
        this.legacyRenderer = legacyRenderer;
        this.newRenderer = newRenderer;
    }

    public InvoiceView render(Invoice invoice, UserContext user) {
        var context = new EvaluationContext(
                user.id(), user.tenantId(), user.region(), user.groups());

        boolean useNewLayout = features.enabled(
                "new-invoice-layout", context, false);

        return useNewLayout
                ? newRenderer.render(invoice)
                : legacyRenderer.render(invoice);
    }
}
```

`FeatureDecisions` is an application-defined adapter; its implementation can delegate to a feature provider SDK or an internal service. The example sets the default to `false` to keep the legacy renderer if the provider cannot decide. Default values must be chosen per feature risk profile—never use one blanket default for every flag.

If a flag targets by tenant or user, the context must come from server-verified identity. Never trust arbitrary client-supplied `userId`/`tenantId` values without verification.

## 8. Gradual rollout and targeting

Gradual rollouts increase the share of users receiving a feature in stages. A typical workflow:

1. Enable for developers and internal users.
2. Enable for a group of pilot tenants.
3. Enable for 1–5% of eligible users.
4. Monitor error rates, latency, conversions, and support tickets.
5. Increase to 10%, 25%, 50%, and 100% as criteria pass.
6. Halt or disable the flag if metrics breach thresholds.
7. Once rollout stabilizes, delete the legacy code branch and temporary flag.

To prevent users from flipping between variants across requests, providers generally require sticky assignment—such as hashing a stable identifier together with the flag key. Do not hand-roll random percentage checks per request, as the same user may see the new version on one request and the old version on the next.

Targeting must respect privacy controls. Pass only strictly necessary attributes in the evaluation context; avoid sending emails, phone numbers, tokens, or sensitive personal data without proper justification and safeguards. Pseudonymized identifiers can be used when the provider only needs consistent bucketing.

## 9. Kill switches and safe fallback when the provider fails

A kill switch is a flag allowing rapid deactivation of a capability during an incident. For instance, if a new payment flow raises error rates, operators can disable `new-payment-flow` to return to the legacy path.

A sound kill switch needs:

- An owner and authorized operators.
- A safe default if flag state cannot be fetched.
- A tested fallback code path.
- Audit logs and alerts when the flag changes.
- Fast local evaluation without synchronous network calls per request.
- A runbook detailing impact, dependencies, and recovery steps.

When the provider is unavailable, the SDK can use cached last-known-good state or a default fallback. Choose this behavior per flag:

| Decision type | Potentially appropriate fallback on provider failure |
| --- | --- |
| Unstable new feature | Disable; use old implementation |
| Load-shedding kill switch | Use valid cached state or a defined load-reducing fallback |
| Non-essential UI experiment | Use stable default variant |
| Access-control decision | Deny per authorization service; never rely on flag cache to grant access |

No single fail-open/fail-closed policy fits every flag. Security or safety decisions must rely on dedicated authorization and policy systems. Feature flags are not authorization grants.

## 10. Consistency, caching, and propagation delay

Feature flags typically require faster updates than operational configuration, yet "instantaneous" is not an inherent guarantee of every SDK. Polling intervals, streaming connections, caches, network partitions, and instance counts all affect propagation time.

Define clearly:

- Maximum acceptable latency from operator change to instances observing the new state.
- SDK behavior on connection loss or malformed payloads.
- How long last-known-good state is retained and how staleness is detected.
- How assignment stays consistent when multiple instances serve the same user.
- How to observe the revision/version of flag definitions.
- How to roll back when the provider publishes a bad configuration.

If a simultaneous switch across all in-flight requests is required, feature flags likewise do not provide a distributed transaction. During propagation windows, instances may temporarily evaluate differently. Business workflows should tolerate transition periods or use a dedicated coordinated activation mechanism.

## 11. Never use feature flags in place of authorization

A common design mistake is hiding a UI button or endpoint when a flag is off and treating that as access control. UI flags govern only user experience. Users can still call APIs directly if the backend omits authorization checks.

Unsafe example:

```java
if (features.enabled("admin-screen", context, false)) {
    return adminData;
}
```

If this returns administrative data, the service must still enforce role/scope/tenant permissions on the backend. Feature flags can add an activation condition, but authorization must remain independent:

```java
authorization.requirePermission(user, "billing.admin.read");
if (!features.enabled("admin-screen", context, false)) {
    throw new FeatureUnavailableException();
}
return adminService.readData();
```

Check ordering may depend on security requirements and whether existence of the feature must remain hidden. The core principle is that flags must never replace server-side authorization checks.

## 12. Lifecycle governance and avoiding toggle debt

Every flag requires minimal metadata:

| Metadata | Purpose |
| --- | --- |
| Key and description | Clarify which behavior the flag controls |
| Owner/team | Accountable maintainer |
| Flag type | Release, experiment, operational, or entitlement |
| Creation and review/expiry dates | Prompt cleanup of temporary flags |
| Default/fallback | Behavior when provider is unavailable |
| Targeting and environments | Intended user/environment scope |
| Audit/history | Who changed it, when, and why |
| Runbook/metrics | How to observe and respond during incidents |

Release flags should carry expiration dates. Once a feature is at 100% rollout and flag-based fast rollback is no longer needed, remove the flag along with the old code branch. Experiment flags should be retired after analysis completes. Operational flags may persist longer but require periodic reviews and kill-path testing.

Too many flags multiply code branches, test combinations, and dead states. Enforcing quotas or review gates for new flags prevents toggle debt.

## 13. Testing feature flags

Do not test only the enabled state. Test all scenarios:

| Scenario | What to verify |
| --- | --- |
| Flag off | Old code path works with no unintended side effects |
| Flag on | New code path works properly |
| Target match | Intended user/tenant/segment receives the flag |
| Target mismatch | Not accidentally enabled |
| Provider timeout/offline | Fallback behaves appropriately for the flag type |
| Stale cache | Warning emitted and defined behavior followed |
| Flag toggled mid-rollout | Old/new instances remain compatible during transition |
| Kill switch | Disables feature and restores service per runbook |
| Authorization | Unauthorized users are still denied even when flag is on |

Maintain unit tests using a fake `FeatureDecisions`, contract tests for the SDK adapter, and integration tests verifying targeting/caching in staging. Do not call a live feature provider in every unit test, as that slows tests and introduces network dependencies.

## 14. Observability and auditing

Operationally, teams need visibility into which flags are evaluated, at which version, and with what impact. Depending on privacy policy, record metrics by flag key, variant, environment, and service instance. Avoid logging raw user identifiers or sensitive evaluation contexts.

Useful metrics:

- Flag propagation latency from control plane to instances.
- Cache-hit evaluation rate and stale-cache rate.
- Provider connection/synchronization errors.
- Evaluation counts by variant, not necessarily per user.
- Error rate/latency of the new code path compared to baseline.
- Count of expired or ownerless flags.

Audit records should capture actor, timestamp, flag key, before/after state, environment, targeting, and reason. Permissions to create flags, edit targeting, and toggle production should be separated.

## 15. Migration path from Config Server booleans to a feature flag platform

If you currently store `features.new-checkout=true` in Config Server and now need per-tenant targeting and percentage rollouts, migrate step by step:

1. Document the flag's current semantics, owner, default, and all code references reading the property.
2. Create the corresponding flag on the new provider in an off state or restricted to internal users.
3. Build the `FeatureDecisions` adapter and unit-test both on/off code paths.
4. Run shadow/observation mode in staging to compare decision results—never let two sources ambiguously drive production simultaneously.
5. Switch a canary cohort to the new provider and monitor errors/latency.
6. Cut over full traffic, record revision/flag history, and keep a rollback plan ready.
7. Delete the legacy property from Config Server and clean up unused code/metadata.

Do not keep two authoritative sources for the same flag long term. If temporary dual-reads are necessary, define the winning source, mismatch detection, and a hard end date.

## 16. Mechanism selection decision table

| Requirement | Appropriate mechanism |
| --- | --- |
| Per-environment timeouts, retries, endpoints | Spring Cloud Config |
| Startup configuration versioned by Git labels | Spring Cloud Config |
| Toggle a feature for an entire application/prod | Config Server can suffice if no specialized feature semantics are needed |
| Target by user, tenant, or segment | Feature flag system |
| Gradual rollout by traffic percentage | Feature flag system with deterministic assignment |
| Experiments with variants and analytics | Feature experimentation platform |
| Kill switch needing audit and rapid toggling | Feature flag/operational control plane with suitable SLA |
| Granting data read or API access | Authorization service/policy; never use feature flags |
| Secrets and credentials | Secret manager/Vault; never use flags or plain properties as secret stores |

## 17. Pre-creation checklist for a flag

- [ ] Determined whether this is an operational parameter or a feature toggle decision.
- [ ] Determined whether targeting, percentage rollout, experimentation, or kill-switch behavior is needed.
- [ ] Assigned owner, flag type, default, and review/expiry date.
- [ ] Defined evaluation context using only necessary attributes.
- [ ] Selected appropriate caching, polling/streaming, and staleness limits.
- [ ] Defined fallback behavior when the provider is offline or returns invalid data.
- [ ] Tested all on/off code paths and transitional states.
- [ ] Confirmed the flag is not replacing authorization or secret management.
- [ ] Enabled auditing, metrics, alerts, and environment-scoped change permissions.
- [ ] Planned cleanup after rollout or experiment completion.

## 18. References

- [Spring Cloud Config Reference](https://docs.spring.io/spring-cloud-config/reference/): centralized configuration management, application/profile/label resolution, and refresh.
- [OpenFeature Specification](https://openfeature.dev/specification/): vendor-neutral API model for feature flag evaluation.
- [Martin Fowler — Feature Toggles](https://martinfowler.com/articles/feature-toggles.html): toggle classification, trade-offs, and lifecycle management.

Spring Cloud Config is the right choice for managing operational parameters and environment-specific configuration. Feature flag systems solve a different problem: deciding which capabilities are enabled for whom, when, at what percentage, and with what audit and fallback guarantees. Keeping this boundary clear prevents turning Config Server into a homegrown feature management platform lacking targeting, consistency, observability, and lifecycle governance.
