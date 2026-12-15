# Attribute freshness

## 1. What is attribute freshness?

**Attribute freshness** is the degree to which an attribute value remains recent enough to be used for **a specific decision**. The question is not only "does this value have a valid signature?" but also:

> When did the authoritative source confirm this value, could it have changed since then, and how much lag does the current decision tolerate?

In IAM, attributes such as account state, tenant membership, roles, groups, device compliance, or special permissions can change while a login session still exists.

Example:

~~~text
09:00: Alice holds permission EXPORT_CUSTOMER_DATA.
09:05: Administrator revokes the permission.
09:06: Alice calls the data-export API with an unexpired credential.
~~~

If the API only verifies that the credential is unexpired and reads permissions from the 09:00 snapshot, the decision may rely on stale data.

Freshness is an input condition to authorization. A sufficiently fresh attribute can still result in `DENY`, such as when the latest account state is `DISABLED`. Conversely, a value whose content allows access yet is too stale must no longer be used to permit.

In an IAM platform, this topic connects directly to permission lifecycles, MFA, sessions, SSO, OAuth/OIDC, account provisioning, workload identity, and auditing. Learners must understand which layers permission data passes through and which point in time actually governs enforcement.

After this lesson, learners can:

- Distinguish attribute freshness, token age, and authentication time.
- Identify relevant timestamps, authoritative sources, and lag points.
- Design freshness contracts per attribute and action.
- Compute reuse deadlines without accidentally refreshing old evidence.
- Combine TTLs, versions, revocation events, and time-of-use checks.
- Test stale data, disconnections, and out-of-order updates.

## 2. Right source, integrity, and freshness are distinct requirements

| Requirement | Question | Error example |
| --- | --- | --- |
| Integrity | Was the value altered in transit or storage? | Client modifies `role` in JSON |
| Authoritative source | Does this source have authority to confirm the attribute? | Self-editable profile used to decide roles |
| Right scope | Does the value apply to the right subject, tenant, and resource? | Using tenant A role for tenant B |
| Freshness | Is evidence still within the accepted age limit? | Using a revoked membership |
| Business validity | Has the value started or already expired? | Using temporary permission after its end time |
| Consistency | Do combined attributes form a valid logical state? | Combining new role with stale account state |

A valid signature can preserve an old snapshot intact. Reading data over TLS confirms the server, yet that server may still be reading an unsynchronized replica.

Therefore, verify the right source and scope before data age becomes meaningful. Never use a very recent client-set timestamp to prove fresh permissions.

At the same time, "fresh" does not mean "accurate to the real world." If HR data has not been updated after an employee leaves, querying the database right now only confirms the state currently stored in that source.

## 3. Clocks that must not be equated

### 3.1. Common timestamps

The field names below are illustrative naming, not a universal schema of any standard:

| Timestamp | Meaning |
| --- | --- |
| `effectiveAt` | When a change takes business effect |
| `sourceUpdatedAt` | When the source recorded a value change |
| `authorityCheckedAt` | When the value was confirmed by a meaningful read/evaluation at the authoritative source |
| `fetchedAt` | When a component retrieved the representation |
| `cachedAt` | When the representation was placed into cache |
| `tokenIssuedAt` | When the token was issued |
| `authenticatedAt` | When the user authenticated under the corresponding mechanism |
| `decidedAt` | When policy made the decision |
| `enforcedAt` | When the action was enforced |
| `validUntil` | When the value or evidence expires per contract |

These timestamps may be close together, yet they must not substitute for one another.

### 3.2. Last updated is not last confirmed

An attribute `department = FINANCE` may stay unchanged for years. If the authoritative source was just checked and still confirms that value, the data can be fresh enough for a decision.

Conversely, a user profile whose display name was just updated does not prove roles and memberships inside that profile were just re-checked against their origin source.

Distinguish:

~~~text
lastChangedAt:
    When did the value last change?

lastAuthoritativelyCheckedAt:
    When was there last sufficient evidence that the value is accurate
    per the source contract?
~~~

Do not use age since `lastChangedAt` as the sole criterion to reject every infrequently changing attribute.

### 3.3. A fresh fetch from a stale cache does not make data fresh

~~~text
Origin source -> synced replica -> identity broker -> API -> permission cache
~~~

If the API just received data from the broker while the broker used a stale replica, `fetchedAt = now` describes only when the API received the payload.

Never do:

~~~text
Read stale cache entry.
Reset checkedAt = now.
Treat value as fresh for another cycle.
~~~

That extends evidence age without new confirmation. If every layer does that, data can stay alive far too long while each individual cache still looks "just updated."

## 4. Tokens, re-authentication, and attribute freshness

### 4.1. `iat` and `exp` describe the token

RFC 7519 defines `iat` as when a JWT was issued and `exp` as its expiration time for token processing. Those two claims do not define when every attribute inside was re-read from its origin source. [Source: RFC 7519, Sections 4.1.4 and 4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4).

A freshly issued token may contain:

~~~text
tokenIssuedAt = 09:10
role = ADMIN, taken from a snapshot at 08:40
~~~

Token age is one minute at 09:11, yet role evidence is already 31 minutes old if 08:40 was the meaningful confirmation timestamp.

Short-lived tokens can bound snapshot reuse in a suitable design. They do not automatically fix source lag, re-issuance flows reading stale data, or caches sitting behind token verification.

### 4.2. `auth_time` is not when all permissions were refreshed

In OpenID Connect, `max_age` bounds the time since the user was actively authenticated; when using this parameter, the returned ID token must include `auth_time`. This is a mechanism about authentication age. [Source: OpenID Connect Core, Section 3.1.2.1](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Re-authenticating or completing MFA provides evidence about who is present and the corresponding assurance level. It does not prove data-export permission was not revoked if policy still reads roles from an old snapshot.

If an action needs both recent authentication and fresh permissions, check both conditions separately:

~~~text
authentication_age is sufficiently small
AND authorization_attributes are sufficiently fresh
AND policy content permits the action
~~~

### 4.3. A refresh token is not a "refresh all attributes" command

Using a refresh token can produce a new access token per the authorization server's contract. Which permission sources the authorization server re-reads, which caches it uses, and which policies it applies are implementation properties you must know.

Never infer:

~~~text
new access token -> latest memberships across all systems
~~~

Similarly, calling UserInfo or a profile API right now supplies data only with the semantics and freshness that endpoint actually guarantees. Response receipt time does not prove all upstream sources are synchronized.

## 5. Defining freshness by attribute and action

### 5.1. No single TTL fits all data

Display names, account states, admin permissions, and device posture have different change rates and consequences.

A development team might design a table like:

| Attribute | Action | Requirement in example |
| --- | --- | --- |
| `displayName` | Show greeting | Accepts longer-lived snapshot |
| `membershipState` | Read tenant documents | Bounded age and revocation handling |
| `exportPermission` | Export customer data | Shorter age bound; check near result generation |
| `deviceCompliance` | Access sensitive data | Check per evidence from device evaluation source |
| `privilegedGrant` | Administrative action | Grant expiration bound and current-check rules |

This table only illustrates categorization. Specific durations must derive from business needs, source lag, and guarantees the system actually achieves.

Setting a tiny TTL on a replica that lags by hours does not produce near-real-time data.

### 5.2. Freshness contracts must answer all questions

For each attribute used to grant access, specify:

~~~text
Attribute name and semantics:
    membershipState in application tenant

Scope key:
    tenantId + subjectId + membership generation

Authoritative source:
    membership service

Confirmation operation:
    read status under chosen consistency contract

Maximum acceptable age:
    per evaluated action

Upstream source lag and timing uncertainty:
    known bounds, not arbitrary guesses

Business validity interval:
    validFrom, validUntil if any

Refresh:
    re-fetch evidence from appropriate source

When refresh fails:
    halt, ask to retry, or use defined exception

Revocation:
    events, versions, current checks, and effective latency

Audit:
    source, confirmation time, version, and usage deadline
~~~

A `fresh=true` flag is insufficient without scope, policy, and timestamps to interpret it.

### 5.3. Freshness can be an intermediate outcome

An attribute-fetching component can supply evidence to a policy decision point. Distinguish:

~~~text
FRESH:
    Meets timing conditions under active rule.

REFRESH_REQUIRED:
    Need fresh evidence before evaluating allow.

INVALID / UNTRUSTED:
    Cannot use this evidence per contract.

DENY:
    Policy content does not permit the action.
~~~

`FRESH` is not `ALLOW` yet. Changing `membershipState` from `ACTIVE` to `REVOKED` and re-reading produces fresh data that must cause the action to be denied.

## 6. Computing usage deadlines without resetting evidence age

### 6.1. An illustrative calculation model

Suppose the application has:

- `t_check`: meaningful confirmation timestamp carried with the evidence.
- `B`: maximum age budget for the attribute in the current action.
- `L`: upstream source lag bound not already reflected in `t_check`.
- `U`: clock uncertainty reserved conservatively by policy.
- `t_business_end`: business expiration timestamp of the evidence.

One can choose:

~~~text
freshness_deadline = t_check + B - L - U

usable_until = min(
    freshness_deadline,
    t_business_end
)
~~~

Under the example's contract, evidence may only be used when:

~~~text
now < usable_until
~~~

Other conditions such as right source, right subject/tenant, non-revocation, and having reached start validity still need checking.

`L` must be grounded in the real source model. Do not subtract the same lag twice if `t_check` already captures observation at the origin source. Conversely, never set `L = 0` simply because lag is unknown.

Without a reliable bound on upstream lag, you cannot use this formula to claim a hard freshness bound relative to the origin source or real world.

### 6.2. Numeric example

Suppose these values were established by the illustrative system:

~~~text
t_check        = 09:00:00
B              = 120 seconds
L              = 20 seconds
U              = 5 seconds
t_business_end = 09:10:00
~~~

Then:

~~~text
freshness_deadline = 09:01:35
usable_until       = 09:01:35
~~~

At 09:01:34, the timing condition still passes. At exactly 09:01:35, it fails under the chosen half-open rule.

If a temporary permission expires at 09:01:00, `usable_until` must be 09:01:00 even though the data has not exceeded its age budget.

These numbers serve only this illustrative exercise, not TTL recommendations for all IAM systems.

### 6.3. Do not add arbitrary "clock skew" to extend access

Clock skew must be handled per a timing contract. Avoid adding a tolerance margin at each layer and accidentally stretching lifetimes across multiple layers.

This lesson's example reserves `U` by tightening deadlines. It also rejects confirmation timestamps lying in the future relative to the checking clock. Other systems may have different rules, yet they must understand how those rules impact guarantees.

Timestamps varying across machines do not automatically establish a global event ordering. Versions or stream sequences also need their own semantics.

## 7. Multi-tier caches can accumulate lag

Suppose a role at the source is revoked at 09:00:00:

~~~text
Broker keeps stale role cache for nearly 60 seconds.
09:00:59: Broker issues a new token from the stale cache.
That token has a 5-minute lifetime.
API only uses the role inside the token until token expiration.
~~~

Without another blocking control, the stale permission snapshot can still be accepted nearly until 09:05:59. A five-minute token lifetime does not mean revocation applies within five minutes of the source change.

For a serial processing chain, lag bounds may need to account for:

~~~text
Source change detection lag
+ synchronization lag
+ snapshot reuse time at credential-issuance layer
+ reuse time at receiving layer
+ enforcement or invalidation lag
+ related clock/processing uncertainty
~~~

Not every architecture adds numbers identically. An independent blocking check can shorten the window; parallel branches may have different slow paths. Analyze the action's actual execution path rather than reading one layer's TTL.

A helpful principle is propagating the confirmation timestamp or evidence deadline rather than only the copy timestamp:

~~~text
Cache A confirms evidence usable until 09:01:35.
Cache B receives it at 09:01:20.
Cache B has at most 15 seconds left under that deadline;
it must not start a fresh 120-second TTL.
~~~

If a layer genuinely re-confirms with the source per contract, it can produce fresh evidence. Merely reloading the exact same snapshot does not meet that requirement.

## 8. Java example: evaluating freshness of an evidence record

### 8.1. Scope of the example

The Java 17 snippet below evaluates timing conditions for an attribute such as `membershipState`. It applies the budget model from the previous section.

Inputs must be constructed by a server adapter after source, transport channel, and evidence content have been verified. Comparing a `sourceId` string does not authenticate the source; it only checks whether an already-verified source matches the active rule.

`upstreamLagBound` is a bound the adapter has a basis to confirm. If that bound is unknown, there is insufficient evidence for the model; never fill in zero.

~~~java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

final class AttributeFreshness {
    enum Status {
        FRESH,
        INVALID_EVIDENCE,
        WRONG_SCOPE,
        UNTRUSTED_SOURCE,
        UPSTREAM_LAG_EXCEEDED,
        FUTURE_TIMESTAMP,
        NOT_YET_VALID,
        BUSINESS_EXPIRED,
        REFRESH_REQUIRED
    }

    record Scope(
        String subjectId,
        String tenantId,
        String attributeName
    ) {
        Scope {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(attributeName);
        }
    }

    record Evidence(
        Scope scope,
        String value,
        String sourceId,
        Instant checkedAt,
        Instant validFrom,
        Instant validUntil,
        Duration upstreamLagBound
    ) {
        Evidence {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(value);
            Objects.requireNonNull(sourceId);
            Objects.requireNonNull(checkedAt);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(validUntil);
            Objects.requireNonNull(upstreamLagBound);
        }
    }

    record Rule(
        String trustedSourceId,
        Duration maxAge,
        Duration maxUpstreamLag,
        Duration clockUncertainty
    ) {
        Rule {
            Objects.requireNonNull(trustedSourceId);
            Objects.requireNonNull(maxAge);
            Objects.requireNonNull(maxUpstreamLag);
            Objects.requireNonNull(clockUncertainty);

            if (maxAge.isZero() || maxAge.isNegative()
                    || maxUpstreamLag.isNegative()
                    || clockUncertainty.isNegative()) {
                throw new IllegalArgumentException(
                    "Invalid freshness rule"
                );
            }
        }
    }

    record Assessment(Status status, Instant usableUntil) {}

    private static Assessment reject(Status status) {
        return new Assessment(status, null);
    }

    static Assessment assess(
        Evidence evidence,
        Scope expectedScope,
        Rule rule,
        Instant now
    ) {
        if (evidence == null || expectedScope == null
                || rule == null || now == null) {
            return reject(Status.INVALID_EVIDENCE);
        }

        if (!expectedScope.equals(evidence.scope())) {
            return reject(Status.WRONG_SCOPE);
        }

        if (!rule.trustedSourceId().equals(evidence.sourceId())) {
            return reject(Status.UNTRUSTED_SOURCE);
        }

        if (evidence.upstreamLagBound().isNegative()
                || !evidence.validUntil()
                    .isAfter(evidence.validFrom())) {
            return reject(Status.INVALID_EVIDENCE);
        }

        if (evidence.upstreamLagBound()
                .compareTo(rule.maxUpstreamLag()) > 0) {
            return reject(Status.UPSTREAM_LAG_EXCEEDED);
        }

        if (evidence.checkedAt().isAfter(now)) {
            return reject(Status.FUTURE_TIMESTAMP);
        }

        if (now.isBefore(evidence.validFrom())) {
            return reject(Status.NOT_YET_VALID);
        }

        if (!now.isBefore(evidence.validUntil())) {
            return reject(Status.BUSINESS_EXPIRED);
        }

        try {
            Instant deadline = evidence.checkedAt()
                .plus(rule.maxAge())
                .minus(evidence.upstreamLagBound())
                .minus(rule.clockUncertainty());

            if (evidence.validUntil().isBefore(deadline)) {
                deadline = evidence.validUntil();
            }

            if (!now.isBefore(deadline)) {
                return reject(Status.REFRESH_REQUIRED);
            }

            return new Assessment(Status.FRESH, deadline);
        } catch (DateTimeException | ArithmeticException ex) {
            return reject(Status.INVALID_EVIDENCE);
        }
    }
}
~~~

### 8.2. How to use the outcome

An authorization flow might be:

~~~text
assessment = assess(evidence, expectedScope, rule, serverNow)

If assessment is not FRESH:
    refresh per contract or halt the action.

If assessment is FRESH:
    proceed to evaluate attribute content and policy.

Example:
    membershipState must be ACTIVE;
    permissions must include the action;
    tenant and resource must match.
~~~

`value = REVOKED` can have an assessment of `FRESH`. That is fresh evidence for a deny decision.

Never accept `now` from a client request. In real applications, time must come from a server clock injected into the evaluator; a `Clock` can be used to test boundaries without sleeping in real time.

Constructors enforce only minimal structural checks. Adapters still need to validate schemas, attribute semantics, identifiers, and data protections per real contracts.

### 8.3. Guarantees not included in the function

The function does not verify tokens, re-read sources, check current versions, or lock a membership against concurrent modification. It only evaluates evidence against rules and the supplied timestamp.

Even when `assess` just returned `FRESH`, membership can be revoked immediately afterward. Requirements to block in-flight operations must be addressed in enforcement mechanisms rather than inferred from timestamp math.

The example does not represent "zero lag allowed" via `maxAge = 0`. A strong-consistency requirement must specify checkpoints, read sources, and ordering relative to revocations; setting TTL to zero does not create that guarantee by itself.

## 9. Ways to fetch attributes and their limitations

### 9.1. Snapshots in credentials

The benefit is reducing source calls and enabling local verification. The tradeoff is that snapshots can outlive changes to origin data.

Suitability depends on accepted age, revocation mechanisms, and the action. If using snapshots, know the meaningful confirmation time or source guarantee when the snapshot was built; never substitute `iat`.

### 9.2. On-demand reads

APIs or attribute providers can read status from the source before deciding. This reduces reliance on long-lived snapshots, yet still depends on:

- Whether the read target is the authority or a replica.
- Consistency level and source lag.
- Caches in clients, brokers, or source services.
- Behavior when the source is unreachable.

Making a network call on every request does not mean every request reads the latest committed state at the origin source.

### 9.3. OAuth introspection

OAuth introspection lets resource servers ask the authorization server about `active` status and token metadata. RFC 7662 allows caching while noting freshness tradeoffs; responses with `exp` must not be cached past that point. [Source: RFC 7662, Sections 2.2 and 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

`active = true` does not imply all roles were just re-queried from HR. You must know how the server computes status and metadata. If it merely verifies the token and echoes original claims, calling the endpoint does not refresh those claims.

### 9.4. Syncing or receiving change events

Applications can maintain an attribute replica via periodic sync or events. This lowers latency without querying the authority on every request.

Yet you must know how current the sync is, whether events can drop, and whether replicas can diverge. Synchronization is a stateful data pipeline, not an automatic guarantee that every replica is always fresh.

You can combine bounded-age snapshots, fast invalidation events, and reconciliation to catch missed events.

## 10. SCIM metadata is not per-attribute fresh confirmation

SCIM defines `meta.lastModified` as the most recent time a resource's details were updated at the service provider. `meta.version` relates to entity-tags and resource versioning mechanisms. [Source: RFC 7643, Section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

That does not automatically make `meta.lastModified` the time HR just confirmed every attribute. A profile edit might be unrelated to the role or membership under evaluation.

Do not treat an arbitrary entity-tag as a monotonically increasing integer. If a design needs event ordering or authorization epochs, use a field with an appropriate contract; never compare two ETags lexicographically to guess which is newer.

Example of custom internal data defined by an application:

~~~text
value = ACTIVE
sourceResourceVersion = an opaque version identifier
authorityCheckedAt = confirmation time per adapter contract
localReceivedAt = when application received data
~~~

Additional fields must have clear provenance. Never set `authorityCheckedAt = localReceivedAt` if the adapter only received a replica of unknown lag.

## 11. Revocation events, versions, and update ordering

### 11.1. Events shrink windows, yet still need error handling

Suppose:

~~~text
membership(Alice, T-A), version 41: ACTIVE
membership(Alice, T-A), version 42: REVOKED
~~~

When the version 42 event arrives, the application can update its replica, invalidate caches, and stop accepting old snapshots per policy.

Versions need a defined scope and ordering. A monotonically increasing number per membership is not necessarily comparable with numbers for another membership or another source.

### 11.2. Out-of-order events must not restore old permissions

~~~text
Receive version 42: REVOKED.
Later receive version 41: ACTIVE.
~~~

If handled with "last response wins," old state can overwrite revocation.

A design with monotonically increasing versions can update conditionally:

~~~text
Apply event only if version is newer than
the version already accepted for that exact subject + tenant + generation.
~~~

If a version gap occurs or the source does not guarantee complete sequences, consumers need appropriate behavior such as fetching the current snapshot or reconciling. Never infer from a missing event that nothing changed.

### 11.3. Delete and recreate must avoid resurrecting old evidence

If a membership is deleted and recreated with version resetting to `1`, credentials from the prior membership can be misinterpreted.

Membership generation IDs, authorization epochs, or non-ambiguous identifier/version policies may be needed.

A revocation marker or watermark must live long enough to block old snapshots the system might still accept. Expiring revocation markers too early can let unexpired credentials work again if the default check path allows it.

### 11.4. "Having a version number" is not enough to know current state

A token with `membershipVersion = 41` helps detect staleness only if the receiver knows what the trustworthy current version is.

If the receiver caches version 41 while the authority is already at 42, the comparison still returns "match." Mechanisms supplying and refreshing watermarks/versions need their own freshness guarantees.

Verify the sequence of data writes, event emissions, consumers, and caches. If a change committed while the event failed to emit, TTL or reconciliation alone may not meet fast revocation requirements.

## 12. Freshness of multiple attributes and cached decisions

### 12.1. Decision deadlines depend on all required evidence

Suppose an export decision needs:

~~~text
membershipState usable until 09:01:35
exportPermission usable until 09:01:10
deviceCompliance usable until 09:00:50
credential usable until 09:05:00
~~~

Without fresh confirmation, the `ALLOW` decision must not be reused past 09:00:50.

This can be modeled as:

~~~text
decision_usable_until = min(
    deadlines of required attributes,
    credential deadline,
    business grant deadline,
    policy/decision reuse limit
)
~~~

This formula bounds only time. Cache keys and invalidation conditions must also reflect subject, tenant, action, resource, policy version, and data actually affecting the decision.

### 12.2. Individually fresh may not be consistent when combined

Suppose a business change just:

~~~text
Removed user from group A.
Revoked grant produced by group A.
~~~

If policy reads old membership with new grant or vice versa, it may combine parts that never belonged to the same logical state.

Depending on requirements, you may need joint snapshots, revision vectors, intra-source transactions, or re-reading related conditions. Never assume attributes with close timestamps are guaranteed consistent.

Nor can you use a hypothetical global version number when data comes from multiple sources without such coordination.

### 12.3. Caching denials also has impact

Caching `DENY` too long can keep a newly authorized user blocked. This is primarily an availability and correctness issue, whereas caching `ALLOW` after revocation can leak permissions.

Do not mechanically apply the exact same timing policy to every outcome. `DENY` caches also need proper scoping so they do not break permissions for other tenants or subjects.

## 13. When refresh fails: represent state accurately

The following situations must be distinguished:

| Attribute fetch outcome | Meaning |
| --- | --- |
| Source confirms membership `REVOKED` | Facts exist for a deny decision |
| No membership per source contract | No corresponding allow relationship |
| Timeout calling source | Current state unknown |
| Cache entry expired | Old snapshot exists but not fresh enough for this rule |
| Malformed schema or wrong-scope response | No valid evidence for request |
| Source provides unclear data age | Insufficient basis to assert freshness bound |

Never overwrite real state to `ACTIVE` or `REVOKED` just because a source request failed.

For actions needing fresh evidence, the flow can halt and return an appropriate retryable error. Actions must not succeed simply because the system lacks information.

Some products may define bounded stale-data usage for low-sensitivity functions. If choosing that, specify explicit scope, absolute time caps, and conditions; never allow exceptions for every action or extend indefinitely while the source keeps failing.

`Stale-while-revalidate` can fit display information. For authorization data, returning a stale snapshot first and re-checking later is valid only if policy genuinely accepts that lag. Refreshing afterward cannot undo a completed data read.

## 14. Checking near execution time and long-running tasks

### 14.1. Decisions at request start can expire before use

~~~text
09:00:00: Attributes checked, ALLOW.
09:00:20: User's permission is revoked.
09:03:00: A job begins reading data to export.
~~~

If business rules require the user to still hold permission at export time, checking at request intake is insufficient.

Specify whether permissions are evaluated at job creation, at job start, per batch, or before delivering results. System jobs need separate workload policies; never use service-account rights to bypass requirements of user-delegated jobs.

### 14.2. A flow with clear refresh and halt points

~~~mermaid
flowchart TD
    A[Receive request and scope] --> B[Fetch attribute evidence]
    B --> C[Evaluate source, validity, and freshness]
    C -->|Refresh required| D[Fetch fresh evidence per contract]
    D --> C
    C -->|Unverifiable| E[Halt per failure policy]
    C -->|Eligible| F[Evaluate policy content]
    F -->|DENY| E
    F -->|ALLOW| G[Execute within deadline and consistency mechanism]
    G --> H[Write audit and return result]
~~~

Refresh loops must have retry/time bounds. Never loop infinitely when a source consistently returns insufficiently fresh data.

### 14.3. Freshness does not solve TOCTOU by itself

The gap between check and use involves ordering relative to revocations. If you need a committed revocation to block an uncommitted operation, design an appropriate consistency mechanism.

This may require version checks at write time, transaction coordination, or a clearly ordered decision point. Putting timestamps very close to execution does not create atomicity on its own.

For external side effects such as sending emails, exporting files, or calling payment systems, rolling back internal data does not undo sent actions. Identify which steps are genuinely protected and which points cannot be retracted procedurally.

Freshness is a time-bounded guarantee; it does not prove linearizability or instant revocation across a distributed system.

## 15. Observability, metrics, and auditing

A decision can log minimal metadata:

~~~text
subjectId
tenantId
action
resourceReference
attributeNames
sourceIds
sourceVersions
checkedAt of relevant evidence
freshnessRuleVersion
decidedAt
decisionUsableUntil
decision
internalReason
requestId
~~~

You do not need to log full attribute values, tokens, or user profiles. Timing and source metadata usually suffice to explain why a snapshot was used; logs themselves still need access control.

Metrics that may be useful:

- Evidence age at decision time.
- Latency from source change to enforcement points stopping allowance.
- Count of failed refreshes or rejections due to stale data.
- Sync lag, event gaps, and reconciliation corrections.
- Rate of anomalous timestamps or out-of-order versions.
- Count of operations started before yet executed after revocation.

Good averages or percentiles do not prove hard bounds. If policy relies on a 20-second maximum lag, know how to detect and respond when the source exceeds that bound.

Define measurement start points: from business change, from source recording, or from event emission. Measurements with different starting points are not interchangeable.

## 16. Testing with a controllable clock

For the numeric example in Section 6, keep `now` under test control instead of sleeping. Use `Clock.fixed` or pass `Instant` directly into functions as in the Java example.

| Scenario | Expected timing/scope outcome |
| --- | --- |
| Right source, right scope, before deadline | `FRESH` |
| At exact `usableUntil` | No longer `FRESH` per half-open contract |
| Past deadline, within business validity | `REFRESH_REQUIRED` |
| Before `validFrom` | `NOT_YET_VALID` |
| At exact business `validUntil` | `BUSINESS_EXPIRED` |
| Confirmation timestamp in the future | `FUTURE_TIMESTAMP` per example |
| Evidence belongs to another tenant | `WRONG_SCOPE` |
| Evidence belongs to another subject | `WRONG_SCOPE` |
| Verified source not accepted by rule | `UNTRUSTED_SOURCE` |
| Source lag bound exceeds rule allowance | `UPSTREAM_LAG_EXCEEDED` |
| Unknown source lag | Never synthesize evidence with zero lag |
| Time addition/subtraction overflows range | `INVALID_EVIDENCE` |
| `REVOKED` value yet fresh | May be `FRESH`, yet policy must deny |
| Cache B receives stale snapshot from cache A | Does not reset deadline |
| Fresh token carries role from old snapshot | Attribute age does not become token age |
| Newer version event arrives before older version | Does not restore old state |
| Consumer misses revocation event | Detection/reconciliation and age bounds must act |
| Source times out when evidence expired | Action requiring fresh evidence not permitted |
| Cached decision past one attribute's deadline | Does not continue reusing `ALLOW` |
| Job runs after revocation | Complies with published evaluation timing |

Add integration tests proving that:

1. Adapters do not reset confirmation timestamps when merely reading stale caches.
2. Policies do not interpret `FRESH` as `ALLOW`.
3. Deadlines do not extend across layers.
4. Expired credentials are not rescued by unexpired decision caches.
5. Version mechanisms handle subject, tenant, and generation properly.
6. Denied operations produce no unauthorized side effects.
7. Concurrency guarantees are verified against real data stores.

This matrix is testing guidance, not a report claiming code snippets were run on a complete application.

## 17. Misconceptions and practice exercise

| Misconception | More accurate understanding |
| --- | --- |
| Valid JWT means attributes are current | Tokens can preserve stale snapshots intact |
| Fresh `iat` means roles are fresh | Must know confirmation time and source of roles |
| Fresh `auth_time` means memberships are fresh | Authentication age and attribute freshness are two conditions |
| Refresh tokens always re-read all rights | Depends on authorization server contract and caches |
| Re-fetching is refreshing | May merely re-fetch the same stale replica |
| Fresh `lastModified` proves all fields fresh | Only part of the resource may have changed |
| Introspection means no stale data | Must know how its metadata and caches work |
| Revocation events mean instant revocation | Must handle lag, dropped events, and ordering |
| Having a version means knowing current version | Version references also have freshness requirements |
| Zero TTL creates strong consistency | Requires suitable read sources and execution/revocation order |
| `FRESH` data means allow | Attribute content and policy can still deny |
| All data expires together | Decisions must obey the tightest required evidence deadline |

Exercise: an admin portal permits exporting customer lists when:

~~~text
accountState = ACTIVE
membershipState = ACTIVE
permissions include CUSTOMER_EXPORT
deviceCompliance = COMPLIANT
~~~

Design freshness contracts for each condition and answer:

- Which source is authoritative to confirm each attribute?
- Which timestamp is the meaningful confirmation time instead of copy time?
- What lag points exist from source to API?
- Where could a new credential be issued from a stale cache?
- How is the export decision's deadline computed?
- When permissions are revoked while a job is queued, which step must re-check?
- If sync drops events or a source times out, which actions may continue?
- From which milestone can revocation latency be measured and tested?

A clear design must show **where evidence comes from, when it was confirmed, until when it may be used, and what happens when it is no longer fresh enough**. Those answers must tie to exact actions and real execution paths.
