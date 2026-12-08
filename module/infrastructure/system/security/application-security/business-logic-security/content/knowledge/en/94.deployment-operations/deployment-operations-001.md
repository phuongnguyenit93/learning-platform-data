# Business rule configuration

In the **Deployment Operations** chapter, business rule configuration is part of privileged behavior: changing a limit, approval threshold, effective time window, or scope can cause the system to accept operations that were previously rejected.

Therefore, changing a configuration value can have a security impact equivalent to changing code. The goal is not only to parse YAML, but also to ensure that **the right rule, right scope, right version, and right timing are applied to a business change**.

This lesson uses a refund request configuration example. The limits and durations below are illustrative numbers chosen by a hypothetical system, not mandatory standards for a real-world product.

## 1. Distinguishing invariants from configurable parameters

A common mistake is putting every condition into feature flags for "operational flexibility":

```yaml
security:
  check-owner: false
  enforce-tenant: false
  validate-workflow: false
```

If these fields are used to bypass the corresponding checks, anyone with permission to modify configuration can disable business boundaries without modifying code.

You must decide what is a foundational invariant and what is a policy parameter:

| Rule | Appropriate management approach |
|---|---|
| Do not operate on objects outside the allowed tenant | Mandatory invariant/authorization, with no ordinary bypass flag |
| Do not self-assert identity or role from the request | Mandatory authentication boundary |
| Do not refund more than the captured amount after subtracting already-refunded and reserved amounts | Data invariant and concurrency mechanism |
| Do not transition directly from an ineligible state to completed | Mandatory state machine |
| Limit for a single request within an approved range | Bounded configuration parameter |
| Amount threshold at which additional approval is required | Policy parameter with clear boundary semantics |
| Whether to temporarily pause accepting new requests | Role-restricted and audited operational control |
| Which tenants belong to a policy rollout wave | Scoped rollout configuration |

A valid configuration value does not replace object-level authorization. A requester submitting below the limit must still have permission to act on the specific payment.

OWASP recommends denying by default and verifying authorization on every request. Configuration changes must not become a way to bypass these checks. [Source: Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 2. Threat model of business rule configuration

A configuration flaw does not necessarily come from an external attacker. An operator might enter the wrong unit, a pipeline might deploy to the wrong environment, or an instance holding a stale cache might continue allowing an action.

| Scenario | Business consequence |
|---|---|
| Limit increased due to an extra trailing zero | A request exceeding the approved scope is still accepted |
| Approval threshold set higher than every allowed amount | All valid requests bypass the approval step in that model |
| Missing configuration read and interpreted as "unlimited" | A configuration outage opens up permissions |
| Tenant A uses a cache key that omits the tenant | Tenant A receives Tenant B's rules |
| One command reads individual fields at different times | Uses a rule combination that was never approved |
| Draft editor self-activates the change | Breaks separation between proposer and approver |
| Old pod ignores a new field | The new rule is enforced on only part of the system |
| Rollback overwrites the content of an old revision | Impossible to determine what was actually applied historically |
| Retry is evaluated as a new request | Causes duplicate effects or alters an already-accepted contract |

Assets to protect include the configuration data, modification permissions, release process, runtime-loaded version, and evidence of decisions made.

## 3. Defining a contract for each parameter

Do not just write "max amount". The contract must specify data type, unit, range, boundary values, and behavior when missing.

Example for `RefundRequest`:

| Field | Meaning |
|---|---|
| `currency` | Policy currency; this example supports only `VND` |
| `max-per-request-minor` | Maximum amount for a new request, in the agreed integer unit |
| `approval-required-from-minor` | Amount from this threshold upward that must enter the approval flow |
| `accepting-new-requests` | Whether new requests are accepted |
| `revision` | Immutable identifier of the rule content |
| `max-snapshot-age` | Maximum elapsed time since the latest confirmation of the active version |

In the example, VND amounts are stored in whole-dong units. The name `minor` does not mean always multiplying by 100; expanding to another currency requires its own unit convention, without changing `currency` while keeping the numeric meaning unchanged.

You must explicitly establish:

- `amount > max` is rejected; `amount == max` is still evaluated against other conditions.
- `amount >= approvalThreshold` requires approval.
- Missing, null, or negative values must not be interpreted as infinite.
- The payment's currency must match the policy's currency.
- Turning off acceptance of new requests does not mean skipping reconciliation for already-created tasks.
- Time-based policies rely on the server clock or a defined time source, not a client-supplied timestamp.

If there are daily windows or effective timestamps, specify the timezone and how transactions near boundaries are handled. Storing absolute timestamps with an offset/UTC avoids confusing display time with execution time.

## 4. Typed configuration in Spring Boot

Example of static configuration read at application startup:

```yaml
business:
  refund:
    revision: "refund-v12"
    currency: "VND"
    max-per-request-minor: 5000000
    approval-required-from-minor: 1000000
    accepting-new-requests: true
    max-snapshot-age: 30s
```

This is an example of application configuration content, not a request to modify any configuration file in a running environment.

Use a typed group of properties instead of scattering `@Value` strings without a shared contract. Spring Boot supports binding externalized configuration into `@ConfigurationProperties`; records can use constructor binding. [Source: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

### Validating individual fields and cross-field relationships

Example for Java 17+, Spring Boot with Jakarta Validation. Each public type is placed in its corresponding file when implemented.

```java
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Positive;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(
        prefix = "business.refund",
        ignoreUnknownFields = false)
@Validated
public record RefundRuleProperties(
        @NotBlank String revision,
        @NotBlank @Pattern(regexp = "VND") String currency,
        @NotNull @Positive Long maxPerRequestMinor,
        @NotNull @Positive Long approvalRequiredFromMinor,
        @NotNull Boolean acceptingNewRequests,
        @NotNull Duration maxSnapshotAge) {

    private static final long HARD_MAX_PER_REQUEST = 50_000_000L;
    private static final Duration HARD_MAX_SNAPSHOT_AGE =
            Duration.ofSeconds(60);

    @AssertTrue(message = "Refund thresholds are outside the allowed envelope")
    public boolean isThresholdEnvelopeValid() {
        return maxPerRequestMinor != null
                && approvalRequiredFromMinor != null
                && maxPerRequestMinor > 0
                && approvalRequiredFromMinor > 0
                && approvalRequiredFromMinor <= maxPerRequestMinor
                && maxPerRequestMinor <= HARD_MAX_PER_REQUEST;
    }

    @AssertTrue(message = "Snapshot age must be positive and at most 60 seconds")
    public boolean isSnapshotAgeValid() {
        return maxSnapshotAge != null
                && !maxSnapshotAge.isNegative()
                && !maxSnapshotAge.isZero()
                && maxSnapshotAge.compareTo(HARD_MAX_SNAPSHOT_AGE) <= 0;
    }
}
```

The limits of 50,000,000 and 60 seconds are "guardrails" chosen for this example. They are managed under the code/foundational policy change process, not freely expanded from the same configuration they govern.

The condition `approvalThreshold <= maxPerRequest` is a decision of this model to detect accidentally making approval never trigger. Products with different models must define appropriate conditions, rather than copying an inequality without understanding its business meaning.

Registering the configuration type:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(RefundRuleProperties.class)
public class RefundRuleConfiguration {
}
```

A Jakarta Validation implementation must be on the classpath. Spring Boot performs validation for configuration properties annotated with `@Validated`; configuring validation is a deployment requirement, not an annotation containing a validator by itself. [Source: Spring Boot — ConfigurationProperties Validation](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.validation).

`ignoreUnknownFields = false` helps detect unfamiliar field names within the binding scope rather than silently ignoring them. It does not validate every key in every section of a YAML file. [Source: ConfigurationProperties API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/context/properties/ConfigurationProperties.html).

**Note on the validation boundary:** calling `new RefundRuleProperties(...)` manually in Java does not automatically run Bean Validation. Dynamically loaded configuration must invoke a validator or go through an equivalent process before being used. Do not equate "parsed into a record" with "valid".

### Static configuration does not automatically become dynamic configuration

Having an external YAML file outside the JAR does not guarantee a running application will automatically reload it when the file changes. If runtime changes are required, there must be an explicit loading, verification, validation, and activation mechanism.

With configuration read only at startup, a multi-instance rollout can create a window where old and new revisions run side by side. You must explicitly accept that model or use a stronger synchronization mechanism for sensitive rules.

## 5. Separating rule evaluation from business writes

A pure evaluator can return a routing decision:

```java
public record RefundRuleDecision(
        Route route,
        String reason,
        String revision) {

    public enum Route {
        DENY,
        REQUIRE_APPROVAL,
        ACCEPT
    }
}
```

```java
public class RefundRuleEvaluator {

    public RefundRuleDecision evaluateNewRequest(
            RefundRuleProperties rules,
            String paymentCurrency,
            long amountMinor) {

        if (!Boolean.TRUE.equals(rules.acceptingNewRequests())) {
            return new RefundRuleDecision(
                    RefundRuleDecision.Route.DENY,
                    "NEW_REQUESTS_PAUSED", rules.revision());
        }
        if (!rules.currency().equals(paymentCurrency)) {
            return new RefundRuleDecision(
                    RefundRuleDecision.Route.DENY,
                    "CURRENCY_MISMATCH", rules.revision());
        }
        if (amountMinor <= 0 || amountMinor > rules.maxPerRequestMinor()) {
            return new RefundRuleDecision(
                    RefundRuleDecision.Route.DENY,
                    "AMOUNT_OUTSIDE_POLICY", rules.revision());
        }
        if (amountMinor >= rules.approvalRequiredFromMinor()) {
            return new RefundRuleDecision(
                    RefundRuleDecision.Route.REQUIRE_APPROVAL,
                    "APPROVAL_REQUIRED", rules.revision());
        }
        return new RefundRuleDecision(
                RefundRuleDecision.Route.ACCEPT,
                "WITHIN_POLICY", rules.revision());
    }
}
```

The evaluator assumes `rules` has passed validation. It only answers the new-request admission policy; it does not authenticate the actor, load the payment, or check the aggregate limit already consumed by other requests.

The handler must turn `REQUIRE_APPROVAL` into a genuine pending-approval state. If it only returns an extra `requiresApproval: true` field while still calling the refund provider, the configuration does not protect the business step.

Conceptual ordering example:

```text
1. Authenticate actor; check action permission.
2. Load object within the right tenant; check object-level authorization.
3. Look up existing idempotency result and handle replay per contract.
4. For new execution: select a valid rule snapshot.
5. Protect limit data with a transaction/lock or equivalent mechanism.
6. Evaluate policy and invariants against current authoritative data.
7. Write valid state, revision/epoch, audit, and outbox.
8. Commit before announcing successful acceptance.
```

The exact locking order must be designed consistently across write paths. This sequence does not replace a concrete transaction design.

## 6. Controlling configuration sources and overrides

A value can appear in packaged files, external files, profiles, environment variables, or application startup arguments. If you only review files in Git, you have not necessarily reviewed the final value used at runtime.

Spring Boot has a property source precedence order; a higher-precedence source can override earlier ones. Check which sources are actually enabled in the deployment environment. [Source: Externalized Configuration — PropertySource order](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Practical measures:

- Designate an authoritative source for the business rules group.
- Restrict who can modify environment variables, startup arguments, and deployment configuration.
- Verify environment, tenant scope, and revision before activation.
- Expose source metadata and the effective configuration—with secrets filtered out—to authorized operators.
- Detect drift between approved configuration and runtime configuration in use.

Do not allow clients to select a broader "config profile" via headers, query parameters, or cookies without server-side policy enforcement.

### Tenant overrides are not always arbitrary overwrites

If tenants are only allowed to tighten policy, you can define merge operations:

| Parameter | Example merge operation so tenants can only tighten |
|---|---|
| Maximum limit | Take the smaller value between platform and tenant |
| Threshold requiring approval | A lower threshold requires approval for more requests |
| Accept new requests | Both platform and tenant must allow it |
| Allowed object set | Intersection of allowed sets |
| Currency | Must match; do not change amount semantics via override |

There is no "always take the minimum" rule for every parameter. For example, a higher minimum number of verification steps can be stricter; forbidden sets usually require a union operation.

After merging, validate the effective configuration. Two individually valid fragments can still produce an invalid combination, such as a merged cap lower than the approval threshold.

Do not add a fallback like "if no tenant config exists, use the nearest other tenant". There must be an approved default policy or an explicit scoped rejection.

## 7. Managing revision, schema, and epoch separately

Many systems use a single `version` field for everything and then no longer know what it represents.

| Identifier | Purpose |
|---|---|
| `schemaVersion` | Field structure and semantics understood by the application |
| `ruleRevision` | Immutable approved rule content |
| `activationEpoch` | Sequence number of activations for a scope |
| Application build | Code version implementing the evaluator/handler |
| Data version | Business data version for concurrency control |

Two activations can use the same content while having different epochs, such as rolling back to previously used content.

Management principles:

- A released revision must not have its content modified in place.
- A new activation increments the epoch; never reuse an old epoch for a new state.
- Store a canonicalized checksum of the content to detect tampering or drift.
- A checksum does not prove the publisher was authorized; trusted sources, write permissions, and appropriate integrity verification are still required.
- Record revision, epoch, and evaluator version in decision evidence when reproducibility is needed.
- Retain sufficient history to explain committed business actions.

If a new schema adds a mandatory field such as `requireSecondApprover`, an instance that does not understand that field must be prevented from processing the corresponding scope. Ignoring unknown fields in a mixed-version deployment can cause the new rule to be enforced in only part of the system.

## 8. Configuration change lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> VALIDATED: schema and semantic validation
    VALIDATED --> APPROVED: content and scope approval
    APPROVED --> ACTIVE: planned activation
    ACTIVE --> SUPERSEDED: another revision activated
    DRAFT --> REJECTED
    VALIDATED --> REJECTED
```

A draft edited after approval must be re-evaluated through the workflow; never retain approval for different content.

Separate permissions such as:

- `business-rule:read`: view configuration within granted scope.
- `business-rule:propose`: create proposals.
- `business-rule:approve`: approve changes.
- `business-rule:activate`: deploy an approved version.
- `business-rule:pause`: pause new behavior within an allowed scope.

These permission names are examples. The system must choose an appropriate model and must not infer that "can edit data" means "can escalate one's own business privileges".

For sensitive changes, you can require that the proposer differs from the approver. The activated version must be bound to the approved content, environment, tenant scope, and rollout conditions.

The activation command is itself a business command: check object-level permission, expected epoch to prevent lost updates, idempotency to prevent duplicates, and before/after auditing aligned with defined commit boundaries.

## 9. Immutable snapshot for a single processing run

If a handler reads `maxAmount` from revision 12 and then reads `approvalThreshold` from revision 13, it can make a decision that matches no released policy.

The right approach is to acquire an immutable snapshot and use it throughout a single evaluation:

```text
Command
   → select snapshot (scope, revision, epoch, content)
   → authorization + current data + evaluation
   → persist decision with revision/epoch
```

At a minimum, the cache key must reflect the dimensions distinguishing policies, such as tenant, operation type, currency, and rollout cohort if any. Never use only a shared name like `refund-rules` across all tenants.

### In-JVM cache example

The following code illustrates a cache for a single tenant in the lesson's VND model. It does not yet provide multi-instance synchronization or system-wide policy cutover guarantees.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record RefundRuleSnapshot(
        UUID tenantId,
        long activationEpoch,
        RefundRuleProperties rules,
        Instant verifiedAt) {

    public RefundRuleSnapshot {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(rules, "rules");
        Objects.requireNonNull(verifiedAt, "verifiedAt");
        if (activationEpoch <= 0) {
            throw new IllegalArgumentException("Invalid activation epoch");
        }
    }
}
```

```java
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;
import java.time.Clock;
import java.time.Duration;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

public class LocalRefundRuleCache {

    private final UUID tenantId;
    private final Validator validator;
    private final Clock clock;
    private final AtomicReference<RefundRuleSnapshot> current =
            new AtomicReference<>();

    public LocalRefundRuleCache(
            UUID tenantId, Validator validator, Clock clock) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.validator = Objects.requireNonNull(validator);
        this.clock = Objects.requireNonNull(clock);
    }

    public void installVerified(RefundRuleSnapshot candidate) {
        if (!tenantId.equals(candidate.tenantId())) {
            throw new IllegalArgumentException("Wrong tenant");
        }

        var violations = validator.validate(candidate.rules());
        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        current.updateAndGet(existing -> {
            if (existing == null) {
                return candidate;
            }
            if (candidate.activationEpoch() < existing.activationEpoch()) {
                return existing;
            }
            if (candidate.activationEpoch() == existing.activationEpoch()) {
                if (!candidate.rules().equals(existing.rules())) {
                    throw new IllegalStateException(
                            "Different content for the same activation epoch");
                }
                if (candidate.verifiedAt().isBefore(existing.verifiedAt())) {
                    return existing;
                }
            }
            return candidate;
        });
    }

    public RefundRuleSnapshot requireCurrent(UUID authenticatedTenantId) {
        if (!tenantId.equals(authenticatedTenantId)) {
            throw new IllegalArgumentException("Wrong tenant");
        }

        RefundRuleSnapshot snapshot = current.get();
        if (snapshot == null) {
            throw new IllegalStateException("Rules are unavailable");
        }

        Duration age = Duration.between(
                snapshot.verifiedAt(), clock.instant());

        if (age.isNegative()
                || age.compareTo(snapshot.rules().maxSnapshotAge()) > 0) {
            throw new IllegalStateException("Rules are stale");
        }

        return snapshot;
    }
}
```

`AtomicReference` supports atomic reference replacement. In this example, readers receive a complete snapshot rather than observing multiple fields mid-update; it does not turn this cache into a distributed consensus mechanism. [Source: Java — AtomicReference](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html).

Important contracts of `installVerified`:

- Only a trusted adapter may call it after verifying the source, scope, active version, and corresponding content.
- `verifiedAt` is the time the system confirmed the snapshot is still the active version, not a self-declared timestamp inside the payload.
- Re-reading the same stale cache must not automatically extend `verifiedAt`.
- Future timestamps, clock errors, or expired snapshots must not silently become permission to proceed.
- Epoch comparison is meaningful only within the same scope and authoritative source.

Re-reading a timestamp from another cache does not prove the authoritative source has not activated a new epoch. When stricter control than a time-bounded cache is required, use the mechanism in the next section.

## 10. Consistent snapshot vs. strict policy cutover

Two contracts are commonly confused:

| Contract | Guarantee |
|---|---|
| Consistency within a single command | A command uses the same snapshot from start to finish |
| Cutover synchronized with writes | After a defined activation boundary, no new writes use an old epoch under the protocol |

A command may capture snapshot 12, then revision 13 is activated, and the command still commits under 12. Mixing fields is prevented, but stopping use of 12 is not yet guaranteed.

### When bounded propagation delay is acceptable

For some rules, the business may accept instances using an old version for an approved window. In that case, define:

- Maximum delay and how it is measured.
- Which change types are allowed under this model.
- How expired or unknown-state snapshots are handled.
- What happens to in-flight commands.
- Audit data showing which revision was actually used.

A 30-second TTL does not meet immediate-revocation requirements. It only establishes an expected bound when clocks, verification mechanisms, and write paths all obey the contract.

### When synchronization with write transactions is required

One approach using a shared database is an active binding record per scope:

```sql
SELECT activation_epoch, rule_revision
FROM active_business_rule
WHERE tenant_id = :tenant_id
  AND operation = 'REFUND_REQUEST'
  AND currency = 'VND'
FOR SHARE;
```

The handler runs the query inside the write transaction, holds the lock until transaction end, loads immutable content for the exact revision, and then evaluates and persists the decision.

The activation command updates the same record and requires a conflicting lock, for example:

```sql
UPDATE active_business_rule
SET activation_epoch = activation_epoch + 1,
    rule_revision = :new_revision
WHERE tenant_id = :tenant_id
  AND operation = 'REFUND_REQUEST'
  AND currency = 'VND'
  AND activation_epoch = :expected_epoch;
```

You must check the updated row count. A result of 0 may mean the expected epoch is no longer current; never report a false activation success.

In PostgreSQL, `FOR SHARE` holds a row lock that conflicts with the corresponding update, forming the basis of this synchronization protocol. Do not swap in a weaker lock and assume the guarantee stays unchanged. [Source: PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).

Cutover semantics are defined by the protocol's transaction ordering: activation must wait for commands holding the old lock; new executions after that boundary must read the new binding or handle conflicts per isolation rules. Do not use UI button-click time as the sole proof.

The mechanism is only sound when:

- All relevant write paths follow the same protocol.
- The active binding row already exists and the revision points to valid, immutable content.
- Lock ordering between policy and business data is consistent to reduce deadlocks.
- No epoch check is separated from the commit, reopening a race window.
- Timeouts, deadlocks, and isolation are handled at appropriate transaction boundaries.

Isolation levels behave differently; on conflict, it may be necessary to retry the entire transaction rather than continuing with previously read data. [Source: PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

This is one design option, not a requirement that every application lock policy rows on every request. If you choose fencing tokens or conditional writes instead of locks, you must prove the token/epoch is checked atomically alongside the write effect.

## 11. Configuration source loss and last known good

"Fail closed" must be specified per action. It does not mean shutting down the entire application when the configuration service has an incident.

| State | Possible behavior for sensitive new requests |
|---|---|
| Startup with no valid policy ever loaded | Not ready to accept that action, or controlled rejection |
| Candidate fails schema/semantic validation | Do not activate; keep the active version if still allowed |
| Source temporarily unavailable, verified snapshot within allowed window | Use last known good per approved contract |
| Snapshot expired or scope unverifiable | Pause accepting new requests; never fall back to skipping checks |
| Received old epoch or different content for same epoch | Do not replace valid version with that data; report error/drift |
| Currency/tenant has no valid policy | Reject within scope or use a clearly specified default |

Last known good must have passed validation, match the scope, and have proper provenance. A file that once parsed successfully is not automatically eligible.

Do not extend a snapshot indefinitely just because the service has not yet re-fetched configuration. Conversely, a revision created long ago is not necessarily expired if the system still confirms it is active; distinguish content age from verification age.

If accepting new refund requests is paused, reconciliation, provider-result recording, and protection of existing reservations still need to run under their own policy. Stopping those tasks improperly can leave data stranded.

## 12. Rule changes while business workflows are in flight

There is no single universal answer that every transaction must use the "latest version".

For example: a request was accepted under revision 12, reserved limit capacity, and is awaiting approval; revision 13 lowers the cap.

Options:

| Policy | What must be defined |
|---|---|
| Preserve accepted terms | Store revision and evidence at intake; still check current permissions at later steps |
| Re-evaluate before sensitive step | May route back for re-review or reject under an explicit workflow |
| Apply emergency change | Have a protocol to stop/revoke unexecuted tasks and handle already-occurred effects |

Never silently promote a pending request to approved just because a new approval threshold increased. Nor should you delete a reservation just because a new cap is lower than an already-accepted amount.

Distinguish clearly:

- **Locked-in terms:** amount, currency, content requiring approval, and applicable revision.
- **Re-checked conditions:** current authorization, object state, provider outcome, or emergency rules per contract.
- **Committed effects:** do not automatically undo themselves when configuration changes.

### Idempotency when policy changes

The same key and payload of an already-completed command must not silently become a new transaction just because policy changed. Still check permission to access the current result, then return the original receipt per the replay contract.

The original receipt should contain or reference the revision used. To inspect current status, use a query with its own contract.

If the previous attempt committed no effects, a new execution may use the current policy. How failures/rejections are stored and key retention must also be specified to determine this.

Do not automatically embed the new revision into the dedup key such that retrying the same intent turns into an operation allowed to execute again.

## 13. Controlled configuration rollout

A pipeline may follow this sequence:

1. Validate schema, data types, unknown fields, and required fields.
2. Validate cross-field conditions and security guardrails.
3. Run boundary tests along with abuse scenarios.
4. Check compatibility with currently serving application builds.
5. Approve content, scope, timing, and rollback plan.
6. Activate according to the chosen strategy.
7. Observe actual decisions and verify rollout status.
8. Declare success only when the target scope meets criteria.

### Shadow evaluation

You can run the candidate policy on representative data and compare it against the active policy:

```text
Active policy    → effective decision
Candidate policy → log differences only; no business writes / no provider calls
```

Shadow helps identify requests shifting from requiring approval to being accepted directly, or newly rejected groups. It does not prove race conditions, rollback, or activation permissions are correct.

Replay/shadow data must be protected and minimized. The candidate must never emit external side effects even when the evaluator is invoked from the same request.

### Canary and rollout scope

For changes suitable for canary, assign stable cohorts intentionally by tenant or business key. Do not pick policies randomly per request such that retries through a load balancer can hit a more permissive version.

Record both the cohort and revision used. When applying by tenant, remember that a small canary by tenant count may still include a high-volume tenant.

Changes intended to close a vulnerability or urgently revoke permissions may not be suitable for keeping a permissive policy on the non-canary group. Choose the cutover contract based on the security objective, rather than defaulting to one strategy for every change type.

Platforms such as AWS AppConfig support validation, staged configuration deployment, and monitoring/rollback. Even when using such services, you still must define invariants and application-level enforcement decisions. [Source: AWS — What is AWS AppConfig?](https://docs.aws.amazon.com/appconfig/latest/userguide/what-is-appconfig.html).

## 14. Rollback is not erasing history or undoing business actions

If revision 13 causes incorrect behavior, you can reactivate revision 12's content under a new epoch:

```text
epoch 41 → revision 12
epoch 42 → revision 13
epoch 43 → revision 12
```

Do not decrement the epoch back to 41 or overwrite revision 13's content with revision 12. Increasing epochs distinguish a valid rollback from replayed stale configuration.

Before rolling back, check:

- Does current code still understand the target revision's schema?
- Does the target revision reintroduce a vulnerability that was just fixed?
- How do requests committed under the faulty revision need to be reconciled or compensated?
- Under what contract are in-flight commands, idempotency, and reservations handled?
- Have the active source and instances converged per rollout guarantees?

Configuration rollback only changes future decisions along defined boundaries. It does not recover funds already refunded by a provider or automatically repair improperly written state.

With configuration management services, rollback mechanisms also have their own operational conditions. Do not treat the existence of a rollback button as proof the application stopped using the faulty version; verify runtime revision/epoch and decision data. AWS AppConfig distinguishes between rollback during deployment and reverting an already-deployed configuration; follow service documentation when using it. [Source: AWS — Reverting a configuration](https://docs.aws.amazon.com/appconfig/latest/userguide/appconfig-deploying-reverting.html).

## 15. Testing configuration as a privileged input

### Example test for invalid approval threshold

Illustrative test using JUnit Jupiter and a Jakarta Validation implementation on the classpath:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;

import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class RefundRulePropertiesTest {

    @Test
    void rejectsApprovalThresholdAboveMaximumRequestAmount() {
        RefundRuleProperties candidate = new RefundRuleProperties(
                "refund-invalid",
                "VND",
                5_000_000L,
                6_000_000L,
                true,
                Duration.ofSeconds(30));

        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {
            assertFalse(
                    factory.getValidator().validate(candidate).isEmpty());
        }
    }
}
```

This test proves the semantic constraint is enforced when calling the validator; it does not prove binding, activation APIs, or distributed rollout.

### Deployment test matrix

| Scenario | Expectation |
|---|---|
| Missing cap, currency, or acceptance flag | Do not put incomplete configuration into service |
| Wrong type, negative number, zero duration | Rejected by validation |
| Cap exceeds platform guardrail | Rejected even if submitter has proposal permission |
| Threshold equals cap | Accepted if model allows; at cap must require approval |
| Amount below, equal to, and above threshold | Decision matches published boundary behavior |
| Wrong currency or tenant | Never use another scope's policy |
| Candidate contains unsupported field | Do not silently ignore new security condition |
| Draft edited after approval | Old approval does not validate new content |
| Two operators activate with the same expected epoch | Only valid change wins; the other receives a conflict |
| Old epoch received again | Do not replace newer version with older one |
| Same epoch, different content | Integrity/protocol violation detected |
| Configuration changes mid-handler | Do not mix fields; handle per cutover contract |
| Command races with activation | Commit/fencing ordering behaves as designed |
| Configuration source disconnected | Use old version only within allowed window |
| Cache read multiple times | Do not self-refresh active source verification time |
| Restart with no valid version | Do not accept new requests via permissive fallback |
| Policy changes after first commit | Replay creates no new side effect |
| Rollback to old content | Epoch increments and history is preserved |
| Old pod does not understand new schema | Do not continue serving scope requiring new rule |

Integration tests must invoke real startup/binding and activation APIs with real authorization settings, not just manually instantiate a record and claim Spring validated it.

Cutover tests require independent transactions to create activation/write contention. Afterward, read committed data and epoch audits to confirm the protocol rather than only checking dashboard config values.

## 16. Operational observability and incident response

Decision evidence should be sufficient to correlate:

```text
tenant / operation / currency
command or request ID
rule revision / activation epoch / evaluator build
decision / reason
snapshot verification time and source
commit result or processing state
```

Do not put all of these IDs into metric labels. Rapidly changing tenant, request ID, or revision values can explode time-series cardinality; details belong in access-controlled audit/logs, while metrics use bounded dimensions by design.

Signals worth monitoring:

- Count of candidates failing validation and activation conflicts.
- Accept, deny, and require-approval decision rates by reason.
- Count of instances/scopes not yet on the target epoch.
- Expired, wrong-scope, or unverifiable snapshots.
- Shadow discrepancies between active and candidate versions.
- Anomalous business behavior after changes, such as approval-bypass rates.
- Requests pending or needing reconciliation after a pause/rollback.

Do not log all environment variables or every configuration value to hunt down override sources. Secrets and credentials must be managed separately; expose only filtered details to authorized personnel.

### Runbook when configuration is suspected of opening an abuse path

1. Identify affected scope: tenant, action, currency, epoch, and time window.
2. Pause accepting new actions in the needed scope via an authorized mechanism; if strict effect is needed, follow the cutover/fencing protocol.
3. Keep necessary reconciliation tasks running so external side effects are not lost.
4. Activate a compatibility-checked safe policy, recording a new audit epoch.
5. Verify runtime state and committed decision data; identify improperly accepted cases.
6. Execute business compensation/reconciliation, preserve history, and add tests for the root cause.

A pause config residing in the same stale cache also has propagation delay. Never assert the whole system has stopped merely because the control plane reported update success.

## 17. Pre-operation checklist for business rule configuration

- Separate mandatory invariants from configurable parameters.
- Define types, units, scope, boundary values, and behavior when missing.
- Validate both input data and effective configuration after overrides.
- Enforce propose, approve, and activate permissions proportional to impact.
- Manage immutable revisions, activation epochs, and schema compatibility.
- Each evaluation uses a consistent snapshot with source and freshness evidence.
- Explicitly choose bounded-delay or write-synchronized cutover semantics.
- Define behavior for in-flight requests, replays, and already-accepted tasks.
- Have rollout, rollback, runtime observability, and abuse-scenario tests.
- Never use a configuration outage as a reason to bypass authorization or invariants.

Business rule configuration is only safe when changes are controlled from proposal through committed decision. A syntactically valid file is the starting point; enforcement contracts and execution evidence are what protect business logic in operations.
