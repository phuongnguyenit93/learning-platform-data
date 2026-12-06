# Keeping Experiment Groups Stable and Preventing Users from Switching Versions

> **Chapter:** A/B Testing  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observability, data compatibility, and rollback on Kubernetes or in the cloud.

In an A/B test, a user must remain in the same group long enough for measurements to be meaningful. If the same person sees version A on the first request, version B on the next request, and switches back to A after refreshing, behavioral data becomes mixed. Users may also encounter a constantly changing UI, lose state, or execute the same flow under two different sets of rules.

To prevent this, the system must clearly define the **randomization unit**, create **stable grouping**, persist or deterministically reproduce assignments across requests, and preserve the decision throughout the experiment lifecycle. Changing traffic ratios, deploying a new version, scaling Pods, or restarting services must never accidentally regroup participating users.

After this lesson, learners can:

- Choose an appropriate grouping unit: user, account, device, or session.
- Create stable assignments using deterministic bucketing or an assignment store.
- Preserve groups when increasing/decreasing traffic and when experiment configuration changes.
- Handle login, multiple devices, anonymous users, and identity merges.
- Synchronize decisions across gateways, frontends, and backend services.
- Distinguish assignment, exposure, and sticky session/load-balancer affinity.
- Detect user crossover, sample ratio mismatch, and caching bugs.
- Design fallbacks, experiment stopping, and rollbacks without shuffling groups.

## 1. Why Must Assignments Be Kept Stable?

Suppose an online store tests two layouts for its checkout page:

- Group A uses the current checkout flow.
- Group B uses the new checkout flow.

If a user is assigned to A on the cart page but assigned to B on the checkout page, they may lose entered data, see different buttons or messages, or submit a single transaction under two conflicting rules. During analysis, the system can no longer determine whether the outcome belongs to A or B.

Stable assignment guarantees that an experiment unit receives the same variant on every evaluation during the experiment window. This decision must be independent of which Pod handles the request, geographic location, request timestamp, and refresh count.

### 1.1. Common Forms of Instability

| Cause | Symptom | Consequence |
|---|---|---|
| Choosing a random variant on every request | Refreshing can switch A to B | Crossover and inconsistent experience |
| Using session ID for a long-running experiment | User gets a new group after session expires | One person appears in multiple groups |
| Using per-Pod in-memory state | Requests hitting a different Pod get a different assignment | Variant flips with load balancing or autoscaling |
| Changing salt/hash algorithm | Same user ID maps to a new bucket | Existing groups get shuffled after deploy |
| Changing traffic split and recomputing all buckets | Users in A can switch to B | Before/after results no longer share the same population |
| Caching responses without distinguishing variants | Users in group A may receive content from B | Cross-group contamination |
| Identity changes upon login | Anonymous user and account have different assignments | Variant may flip mid-session |

### 1.2. Stable Assignment vs. Sticky Sessions

Sticky sessions, or session affinity, attempt to route a client's requests to the same backend or connection session. They do not determine whether a user belongs to variant A or B.

A system without sticky sessions can still keep assignments stable by computing the variant from a user ID or reading it from an assignment store. Conversely, sticky sessions can keep a client on the same Pod while the variant still flips if the application re-randomizes on each request.

| Mechanism | What does it keep stable? | Is it sufficient for A/B assignment? |
|---|---|---|
| Load balancer affinity | Selected backend or connection | No |
| Session cookie | Browser session identifier | Only if session is the chosen experiment unit |
| Deterministic bucketing | Variant of a unit ID within the same experiment | Yes, if inputs and algorithm remain unchanged |
| Assignment store | Recorded variant for a unit ID | Yes, if read/write operations are atomic and keyed properly |

## 2. Choosing the Randomization Unit Before Running an Experiment

The randomization unit is the entity assigned to a variant. Choosing the wrong unit can cause users to switch groups or render observations non-independent.

### 2.1. User ID

Assigning by user ID is appropriate when:

- Users log in before encountering the experiment.
- The measurement goal is individual behavior.
- One person may use multiple devices and must see the same variant.

The advantage is that assignments persist across sessions and devices if all clients share the same identity. The limitation is that anonymous users lack a user ID and may create multiple accounts.

### 2.2. Account or Organization ID

Assigning by account suits B2B products, workspaces, or systems where multiple people collaborate on a single account.

For example, all members of a workspace need to see the same report-generation workflow. If randomized per user, one person might create a report under variant A and another open the same report under variant B, causing data or operational inconsistencies.

When choosing account as the unit, statistical results must also be analyzed at the account level or with methods accounting for dependence among members of the same account. Do not treat each user in an account as an independent observation when the variant is assigned at the account level.

### 2.3. Device ID or Anonymous ID

For unauthenticated users, a random first-party ID can be generated and stored in a cookie or application storage. This ID preserves the variant across visits on the same browser/device.

Limitations:

- Clearing cookies or storage creates a new ID and a new assignment.
- Private browsing or another device becomes a separate unit.
- When a user logs in, the anonymous ID must be linked to the authenticated identity under a pre-defined policy.
- Do not use invasive fingerprinting to identify users after they delete their identifiers.

### 2.4. Session ID

Session is appropriate when the experiment question concerns only a short interaction, such as comparing search-result sorting within a single search visit. Session is unsuitable if users must see the same variant across return visits or if metrics are measured over the long term per user.

If a session expires and a new session starts, the variant may change. That is expected behavior when session is genuinely the experiment unit; if the goal is a user-level experiment, it is a design flaw.

### 2.5. Unit Selection Table

| Experiment goal | Unit to consider | Rationale |
|---|---|---|
| UI change for logged-in users | User ID | Preserves experience across requests and devices |
| Shared workflow change in a workspace | Account/organization ID | Prevents workspace members from seeing two workflows |
| Optimizing public pages for unauthenticated visitors | Anonymous device/browser ID | Preserves variant across refreshes and new sessions |
| Experiment strictly within a single search session | Session ID | Measurement scope ends with the session |
| Tenant- or org-level algorithm change | Tenant ID | Reduces cross-contamination among tenant members |

Pick one primary unit before starting. Do not switch from user to session or account mid-experiment just to inflate sample size; changing the unit changes the population and how results are interpreted.

## 3. Creating Stable Assignments with Deterministic Bucketing

Deterministic bucketing computes the variant from stable inputs. The same experiment ID, unit ID, salt, and algorithm always yield the same bucket.

### 3.1. Basic Formula

A keyed hash function (HMAC-SHA256) can produce pseudorandom yet reproducible values:

$$
H = HMAC_{SHA256}(salt, serialize\_v1(experiment\_id, unit\_id))
$$

Take a leading slice of the digest to compute a bucket in the range 0–9999:

$$
bucket = integer(H[0:8]) \bmod 10000
$$

Then map fixed bucket ranges to variants. For example:

| Bucket range | Variant | Share |
|---|---|---:|
| 0–4999 | control | 50% |
| 5000–9999 | treatment | 50% |

With the same `experiment_id`, `unit_id`, and `salt`, a user always receives the same variant. For multiple variants, divide the range into non-overlapping intervals summing to 10,000.

### 3.2. Implementation Example

```python
import hashlib
import hmac

BUCKET_COUNT = 10_000

def stable_bucket(experiment_id: str, unit_id: str, secret_salt: bytes) -> int:
    experiment_bytes = experiment_id.encode("utf-8")
    unit_bytes = unit_id.encode("utf-8")
    message = (
        b"assignment-v1"
        + len(experiment_bytes).to_bytes(4, "big")
        + experiment_bytes
        + len(unit_bytes).to_bytes(4, "big")
        + unit_bytes
    )
    digest = hmac.new(secret_salt, message, hashlib.sha256).digest()
    value = int.from_bytes(digest[:8], byteorder="big", signed=False)
    return value % BUCKET_COUNT

def assign_variant(experiment_id: str, unit_id: str, secret_salt: bytes) -> str:
    bucket = stable_bucket(experiment_id, unit_id, secret_salt)
    if bucket < 5_000:
        return "control"
    return "treatment"
```

This is an illustrative example. In production, manage salts securely, version the algorithm, and standardize unit ID encoding across languages. Never log salts or reuse a single secret across all experiments when assignment domains need isolation.

### 3.3. Inputs That Must Remain Unchanged

To keep results consistent across deployments:

- `experiment_id` must remain stable throughout the experiment.
- `unit_id` must be the canonical identifier for the chosen randomization unit.
- Salt/secret and algorithm version must be pinned.
- String normalization, encoding, field separation, and byte-to-integer conversion must be identical across services; use unambiguous serialization such as length-prefixing or a versioned canonical format.
- The bucket-to-variant mapping table must be versioned and not mutated arbitrarily.

Never use a runtime's default `hash()` if the algorithm can change across processes, language versions, or restarts. Never use timestamps, random request IDs, or Pod names as inputs for long-term assignments.

### 3.4. Do Not Change the Bucket Map for Existing Participants

If the system alters control/treatment bucket ranges mid-experiment, the same user may receive a different variant even though the hash stays unchanged.

Initial example:

- 0–4999: control.
- 5000–9999: treatment.

If later changed to 0–7999 control and 8000–9999 treatment, some treatment users will move to control. This causes cross-contamination and alters the cohort under measurement.

When scaling up participant count, separate **enrollment** from **variant assignment**:

1. Compute a stable enrollment bucket for each unit.
2. If the bucket falls within the allowed threshold, the unit enters the experiment.
3. Compute the variant using a separate bucket/key with a fixed variant mapping.
4. When increasing the enrollment rate, widen the threshold for unenrolled units while keeping existing assignments intact.

For example, initial enrollment is 10%, then increased to 20%. Users enrolled in the initial 10% keep their old variant; newly added users are split under the same control/treatment rules. Never recompute variants for active participants.

If the control/treatment ratio must change, keep existing assignments for already-assigned units and apply the new policy only to unenrolled units, or close the old experiment and create a new one with clear definitions. Never silently change variants for current participants.

## 4. Storing Assignments and Handling Concurrent Requests

Deterministic bucketing makes decisions reproducible, but it does not completely replace an assignment store. A store is valuable for auditing, handling identity merges, recording entry timestamps, and ensuring decisions remain fixed across config updates.

### 4.1. Suggested Data Model

An assignment table might include:

| Field | Meaning |
|---|---|
| `experiment_id` | Experiment identifier |
| `unit_type` | user, account, device, or session |
| `unit_key` | Normalized ID or pseudonymous value |
| `variant` | control, treatment, or arm name |
| `bucket` | Bucket computed during grouping |
| `assignment_version` | Algorithm/config version used at assignment |
| `assigned_at` | Timestamp when assignment was created |
| `identity_version` | Version of identity/merge rules |
| `first_exposed_at` | Timestamp when unit first actually saw or used the variant |

The unique constraint should be `(experiment_id, unit_type, unit_key)`. When two initial requests arrive concurrently, assignment creation must be atomic so only one variant is persisted.

Conceptual SQL example:

```sql
CREATE TABLE experiment_assignments (
    experiment_id       VARCHAR(100) NOT NULL,
    unit_type           VARCHAR(32)  NOT NULL,
    unit_key            VARCHAR(128) NOT NULL,
    variant             VARCHAR(64)  NOT NULL,
    bucket              INTEGER      NOT NULL,
    assignment_version  INTEGER      NOT NULL,
    assigned_at         TIMESTAMP    NOT NULL,
    first_exposed_at    TIMESTAMP NULL,
    PRIMARY KEY (experiment_id, unit_type, unit_key)
);
```

A production schema also needs indexes, retention, encryption or pseudonymization for unit keys, access controls, and appropriate data deletion policies.

### 4.2. Read-or-Create Assignment Flow

1. Identify the active experiment and canonical unit ID.
2. Look up an existing assignment by the unique key.
3. If found, return the stored variant; do not recompute against new traffic configs.
4. If not found and the unit is eligible, compute bucket/variant using the stable algorithm.
5. Persist the assignment via insert-if-absent or conditional upsert.
6. If another request created it first, read back the winning record and use that variant.
7. Emit the assignment event idempotently.

Pseudo-code:

```text
get_or_create_assignment(experiment, unit):
    existing = store.get(experiment.id, unit.type, unit.key)
    if existing:
        return existing.variant

    if not is_eligible(experiment, unit):
        return experiment.default_variant

    candidate = deterministic_variant(experiment, unit)
    inserted = store.insert_if_absent(experiment, unit, candidate)

    if inserted:
        emit_assignment_event_once(experiment, unit, candidate)
        return candidate

    return store.get(experiment.id, unit.type, unit.key).variant
```

Do not use an unguarded `read → randomize → write` sequence without a unique constraint. Two concurrent requests could generate two different variants and return conflicting results to the same user.

If assignment events are sent via a message broker, write the assignment row and an outbox event in the same database transaction. A separate publisher sends the outbox event with retry/idempotency. This avoids committing an assignment while crashing before emitting the event, which would leave analytics unaware that the unit was assigned.

### 4.3. Assignment TTL and Retention

Never set an assignment TTL shorter than the experiment duration plus the measurement window. If an assignment expires while the experiment is still active, the user could be regrouped.

Retention should cover:

- The duration over which users may return and resume a flow.
- The attribution/conversion window.
- The rollback window and post-release investigation period.
- Organizational data retention/deletion requirements.

After the experiment ends, assignments can be archived or purged per retention policy. If historical results must be reproducible, retain pseudonymous analysis data and required version metadata under approved policies.

## 5. Keeping Groups Stable Across Deployments and Scaling

### 5.1. Never Store Assignments in Pod Memory

If Pod A randomizes a user to control and caches it in memory, the next request hitting Pod B may re-randomize them to treatment. Autoscaling, rolling updates, node replacements, or restarts will wipe local state.

Appropriate approaches:

- Compute variants deterministically from unit ID and fixed config.
- Persist assignments in a shared database or distributed store.
- Pods may cache assignments locally, provided the cache is strictly a refreshable copy of the source of truth.

Never use local memory as the source of truth for multi-replica experiments.

### 5.2. Propagating Assignment Context Across Services

If a frontend/gateway assigns a variant and calls downstream backends, all services must receive the same context. You can pass `experiment_id`, `variant`, `assignment_version`, and a pseudonymous subject key in internal request context.

Principles:

- Only trusted gateways or the assignment service may mint context.
- Strip client-supplied headers with the same names at the system ingress boundary.
- Sign or authenticate internal context if requests traverse untrusted networks.
- Downstream services read the existing assignment; they never re-randomize.
- If context is missing, use a defined fallback or query the assignment service; never randomize independently per service.

If the assignment store or assignment service is temporarily unreachable, do not re-randomize per request. For unassigned units, temporarily fall back to a stable default or hold new enrollment until the service recovers. Only fall back to deterministic bucketing when experiment config, salt, identity, and assignment rules are verified immutable; for stored assignments or merged identities, the persisted assignment record remains the source of truth.

Example internal headers:

```text
X-Experiment-Id: checkout-flow-v2
X-Experiment-Variant: treatment
X-Assignment-Version: 3
X-Assignment-Token: <signed-internal-context>
```

These headers are illustrative, not a mandatory standard. Never place raw user IDs, emails, or personal information in headers merely for routing convenience. When using signed tokens, verify signature, audience, expiry, and issuer authority.

### 5.3. Caches Must Distinguish Variants

A cache serving responses by URL without accounting for variant can serve treatment content to control users or vice versa.

For application-level caches, keys may need to include:

```text
cache_key = resource + experiment_id + variant + relevant_config_version
```

For CDNs/shared HTTP caches, do not cache personalized responses as shared responses unless the cache key includes the proper distinguishing dimensions. Use `Cache-Control: private` or `no-store` where appropriate; if caching by variant is needed, configure cache keys and `Vary` headers as supported by the CDN while ensuring no personal data is leaked.

Do not arbitrarily put raw user IDs in cache keys due to cardinality and privacy concerns. Include only the dimensions needed to prevent cross-variant contamination.

### 5.4. Versioning Experiment Configurations

Every change to rules, salts, variant maps, or eligibility must have a clear version. However, incrementing a config version does not authorize reassigning active participants.

Record the assignment version to track which policy assigned each user. If a change is only metadata or a bug fix that does not alter assignment, preserve buckets and variants. If a change alters the population or variant semantics, create a new experiment or follow a clear migration plan.

## 6. Identity Resolution: Login, Multiple Devices, and Anonymous Users

Identity transitions are a common source of group switching when someone visits before logging in and continues after authenticating.

### 6.1. Choosing When to Assign

If the experiment affects account data or post-login workflows, the simplest approach is to assign only after authentication using the canonical user/account ID.

If testing public pre-login pages, use a stable first-party anonymous ID. When the user logs in, apply a policy linking the anonymous assignment to the authenticated identity.

### 6.2. Identity Merge Policies

Three common patterns exist:

| Policy | Approach | When appropriate |
|---|---|---|
| Assign after login | Assign only once a user/account ID exists | Experiment requires stable identity and does not need pre-login measurement |
| Anonymous assignment then link | Assign by anonymous ID; on login, link assignment to account per defined rules | Need seamless continuity from public pages through post-login |
| Account-level precedence | On login, account assignment is authoritative; resolve conflicts with anonymous assignment per policy | Experiment is randomized at account level and a controlled pre-exposure switch is acceptable |

If an anonymous user has already seen treatment and then logs into an account assigned to control, switching immediately to control causes crossover. For experiments requiring seamless continuity, choose the right unit from the outset or preserve the exposed assignment for the active flow and log an identity conflict to be handled per approved rules.

Never silently overwrite an assignment simply because a new identity appears. Decide upfront:

- Which assignment takes precedence if two identities already hold different variants?
- When are merges allowed: pre-exposure, post-exposure, or only in the next session?
- How are conflicts logged and double-counting avoided in analysis?
- Can users hold multiple accounts or use multiple devices?

### 6.3. Cookies and Storage for Anonymous IDs

When using a first-party cookie for anonymous IDs:

- Use a random ID without embedded PII.
- Set `Secure`, `HttpOnly` if JavaScript does not need direct read access, and `SameSite` compatible with login flows.
- Set an expiration matching the experiment and consent/retention policies.
- Never use the cookie as proof of authentication; it is solely a pseudonymous experiment identifier.
- Define behavior when cookies are cleared, expired, or blocked.

If the frontend needs the ID, consider an authenticated/server API returning the assignment rather than exposing sensitive cookies to scripts. Comply with applicable consent and privacy policies.

## 7. Assignment, Exposure, and Analytics Data

Being assigned to a variant does not mean a user has seen or used that variant. Both events must be distinguished.

### 7.1. Assignment Event

An assignment event records which variant a unit was assigned to, when, and under which experiment/config version. It forms the basis for checking sample distribution and running intention-to-treat analysis (analyzing by assigned group).

### 7.2. Exposure Event

An exposure event is recorded only when the user actually encounters the change as defined by the experiment—for example, when the treatment component renders successfully or the treatment workflow begins.

Do not record exposure just because the backend computed a variant if the content was never displayed. Conversely, if a variant affects backend behavior with no UI change, exposure can be defined at the moment that logic actually executes.

### 7.3. Idempotent Event Logging

To avoid counting one person multiple times:

- Assignment events use an idempotency key per experiment and unit.
- Exposure events can be logged once per unit/experiment or per exposure if frequency analysis is needed; pick one clear definition.
- Events must include experiment ID, pseudonymous unit type/key, variant, config version, timestamp, and source.
- Attach a correlation ID to trace requests to events.
- Never send raw PII or secrets in analytics events.

Example event schema:

```json
{
  "event": "experiment_exposure",
  "experiment_id": "checkout-flow-v2",
  "unit_type": "user",
  "unit_key": "pseudonymous-unit-key",
  "variant": "treatment",
  "assignment_version": 3,
  "exposure_point": "checkout_form_rendered",
  "event_id": "stable-idempotency-key",
  "occurred_at": "2026-11-30T10:15:00Z"
}
```

This is illustrative data. `unit_key` must be pseudonymized per policy; `event_id` must be generated so retries do not create duplicate exposure records.

### 7.4. Detecting Crossover and Sample Ratio Mismatch

Monitor these signals:

- One unit has more than one variant in the same experiment.
- Actual control/treatment ratio deviates noticeably from the expected ratio.
- Assignment events exist without exposure events at an abnormal rate.
- Exposures report a variant that mismatches the assignment store.
- Variant distribution shifts abruptly after a deploy, cache invalidation, or config update.

Sample Ratio Mismatch (SRM) indicates observed group counts do not match the expected allocation ratio. Causes may include eligibility bugs, assignment bugs, logging drops, filtering discrepancies, identity merges, or lost data. Never rush to interpret A/B results before investigating SRM.

Count using the proper randomization unit. If randomized by account, do not check ratios by counting individual user members as independent observations.

## 8. Changing Ratios, Stopping Experiments, and Rollbacks

### 8.1. Increasing Enrollment Without Changing Old Groups

Suppose an experiment initially enrolls 10% of users, split 50/50 between control and treatment. A day later, the team wants to expand enrollment to 30%.

Procedure:

1. Keep the experiment ID, salt, variant map, and stored assignments unchanged.
2. Raise the enrollment threshold only for unenrolled units.
3. Users with existing assignments continue receiving their original variant.
4. Verify newly enrolled unit counts and variant ratios in the new cohort.
5. Record the config version and change timestamp so analysis can separate cohorts by phase if needed.

Do not recompute all users against a new variant threshold. Expanding the population and changing the split ratio between arms are two distinct changes.

### 8.2. Stopping Enrollment While Preserving Assignments for Measurement

When halting new participant enrollment:

- Disable eligibility/enrollment for new units.
- Keep existing assignments for enrolled users for the duration needed to complete their flows.
- Continue recording exposure and outcome events as defined.
- Do not delete assignments immediately when disabling the flag.

### 8.3. Rolling Back a Feature Without Re-Randomizing

If treatment causes errors:

1. Stop enrollment and disable or switch routing/feature flags to a safe behavior.
2. If needed, force the stable code path for all requests to protect users.
3. Preserve historical assignments to analyze according to initial groups.
4. Record the exact rollback timestamp and last exposure.
5. Reconcile data or side effects generated under treatment.
6. Create a new experiment ID only when starting a separate experiment.

Forcing all requests onto stable during an emergency is an operational fallback; it does not mean overwriting original assignments. Preserving assignment history enables analyzing exposure scope and treatment impact prior to rollback.

### 8.4. Changing Algorithms or Salts

Never change the salt or hash algorithm mid-experiment. If a secret must rotate for security reasons, use a versioned process that preserves the ability to read old assignments; do not let rotation automatically assign new variants.

If the algorithm must change:

- Keep the assignment store as the source of truth for units with existing records.
- Apply the new algorithm only to new experiments or unenrolled units under a controlled migration plan.
- Record `assignment_version` and test consistency across services.
- Do not delete old records until the experiment and attribution window conclude.

## 9. Configuration and Processing Flow Examples

### 9.1. Versioned Experiment Configuration

```yaml
experiment:
  id: checkout-flow-v2
  status: active
  randomization_unit: user
  assignment_algorithm: hmac-sha256-v1
  salt_ref: secret/experiments/checkout-flow-v2
  bucket_count: 10000
  enrollment:
    threshold: 1000
    version: 2
  variants:
    - name: control
      start: 0
      end: 4999
    - name: treatment
      start: 5000
      end: 9999
  assignment_ttl_days: 90
```

This example enrolls 10% via a separate enrollment bucket and splits enrolled users 50/50. Use distinct salts/keys for enrollment and variant, or message domain separation so the two hashes do not collide in purpose. Values must be versioned; do not modify `variants` while an experiment is running if doing so changes assigned groups.

`assignment_ttl_days: 90` is purely illustrative. Actual TTL must cover the active experiment period, conversion/attribution window, rollback window, and retention requirements; never let assignments expire while users are still participating.

### 9.2. Domain Separation for Enrollment and Variant

To avoid reusing the same hash input for two different decisions, add a namespace to the message:

```text
HMAC(salt, "checkout-flow-v2:enrollment:" + unit_id)
HMAC(salt, "checkout-flow-v2:variant:" + unit_id)
```

Enrollment determines whether the unit participates. Variant determines which arm an enrolled unit belongs to. Raising the enrollment threshold leaves existing participants' variant assignments unchanged.

### 9.3. Request Variant Evaluation Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / App
    participant I as Identity resolver
    participant A as Assignment service
    participant S as Assignment store
    participant B as Backend services
    C->>G: Request
    G->>I: Resolve canonical experiment unit
    I-->>G: unit_type + pseudonymous unit_key
    G->>A: Get assignment(experiment, unit)
    A->>S: Read existing assignment
    alt Assignment exists
        S-->>A: Stored variant
    else New eligible unit
        A->>A: Deterministic bucket and variant
        A->>S: Atomic insert-if-absent
        S-->>A: Winning assignment
    end
    A-->>G: Stable variant + assignment version
    G->>B: Forward trusted experiment context
    B-->>G: Result for assigned variant
    G-->>C: Response
```

This flow ensures all downstream services use the same assignment. If the application evaluates variants at multiple layers, standardize the unit key and experiment config; do not let each service select variants independently.

## 10. Practice: Keeping Groups Stable Across Requests and Deployments

Perform this on staging with two mock variants. Do not alter production user experience or data.

1. **Choose unit.** Pick user, account, or anonymous ID; explain why it fits the measurement goal.
2. **Create experiment.** Define experiment ID, salt reference, algorithm, bucket map, enrollment threshold, and variants.
3. **Initial assignment.** Send multiple requests from the same unit; verify every request returns the same variant.
4. **Multi-Pod check.** Send requests across multiple replicas, restart Pods, and scale the Deployment; verify assignment stays unchanged.
5. **Concurrency check.** Send multiple simultaneous initial requests for an unassigned unit; verify the store persists only one variant.
6. **Increase enrollment.** Widen threshold from 10% to 20%; verify already-assigned units keep their variants and the new cohort follows the rules.
7. **Identity check.** Test anonymous user login, multiple devices, and accounts with pre-existing assignments; verify merge policy and conflict logging.
8. **Cache check.** Send requests for both variants at the same URL; verify cache never serves cross-group content.
9. **Analytics check.** Compare assignment events, exposure events, crossover count, and actual variant ratio.
10. **Rollback.** Disable treatment per runbook, preserve assignment history, and verify all requests use the stable fallback.

Tracking table:

| Metric | Result |
|---|---|
| Randomization unit | … |
| Experiment ID / assignment version | … |
| Variant map and enrollment threshold | … |
| Assigned units per variant | … |
| Exposed units per variant | … |
| Units with multiple variants (crossover) | … |
| SRM check and result | … |
| Assignment consistency across Pods/restarts | … |
| Race test result on concurrent assignment | … |
| Identity merge conflicts | … |
| Cache contamination test | … |
| Time from rollback until treatment stops serving | … |
| Historical assignments intact after rollback | … |

**Completion criteria:** learners demonstrate that a unit receives the same variant across multiple requests, Pods, and deployments; handle concurrent requests without creating duplicate assignments; expand enrollment without altering existing groups; detect crossover/SRM; and roll back the feature while preserving assignment data for analysis.

## 11. Pre-Launch A/B Experiment Checklist

- [ ] Defined the randomization unit and rationale.
- [ ] Versioned experiment ID, salt, algorithm, and bucket map.
- [ ] Assignments persisted durably or deterministically reproduced from stable inputs.
- [ ] Assignment store enforces a unique key and atomic insert-if-absent/upsert.
- [ ] No re-randomization per request or Pod-local memory as source of truth.
- [ ] Enrollment and variant assignment are separate decisions.
- [ ] Ratio changes do not alter variants of existing participants.
- [ ] Policies defined for anonymous IDs, login, multiple devices, and identity merges.
- [ ] Frontend/gateway/backend share the same trusted assignment context.
- [ ] Caches distinguish variants and prevent content cross-contamination.
- [ ] Assignment and exposure events have clear definitions, idempotency keys, and pseudonymous data.
- [ ] Monitoring in place for crossover and Sample Ratio Mismatch.
- [ ] Rollback can force stable without deleting historical assignments.
- [ ] TTL/retention covers experiment duration, conversion window, and rollback window.
- [ ] Owner, runbook, and consistency test evidence across deploys/scaling are in place.

**Operational principle:** pick the right grouping unit before the experiment; assign once and persist via an assignment store or deterministic bucketing; never alter the bucket map for existing participants; propagate the same context across all services; and separate assignment from exposure so experiment data accurately reflects real user experience.
