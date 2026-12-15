# Account Recovery Configuration Management

In the **Deployment Operations** chapter, “Recovery configuration management” is how you manage the operational decisions that govern the account recovery flow: who is allowed to initiate it, what evidence is accepted, how long tokens live, when waiting is required, who may modify policies, and how nodes apply those changes.

For the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` system, a configuration change can alter the path to account control. Increasing the number of code attempts, enabling a new channel, or skipping a session revocation step can produce a different level of protection even when the source code does not change. Therefore, recovery configuration must be managed as part of the authentication boundary.

This lesson focuses on configuration management for scenarios where users lose their password, MFA, passkey, or authentication device. The goal is to deploy and adjust policies in a controlled manner, preserving operational capability without turning a configuration incident into a shortcut for account takeover.

## 1. What does recovery configuration determine?

A simple flow can be represented as follows:

```text
Receive request
    → assess risk
    → select allowed recovery method
    → issue challenge
    → verify evidence
    → wait or approve if required by policy
    → replace credentials
    → invalidate old access according to policy
    → notify and record event
```

Configuration can affect every arrow. For example, two environments may run the same application build, yet one environment checks only email while the other requires additional independent evidence before removing MFA. Those two environments no longer provide the same recovery assurance level.

To identify the blast radius, classify configuration by function:

| Group | Examples | Risk if mismanaged |
|---|---|---|
| Eligibility | Account types allowed to recover, permitted methods | Opening weak methods for privileged accounts |
| Challenge lifecycle | TTL, attempt budget, resend cooldown | Widening the theft or code-guessing window |
| Risk evaluation | Conditions for routing to review, cooldown | Bypassing checks when attack indicators are present |
| Credential changes | Whether password reset, MFA removal, or new passkey registration is allowed | A weak piece of evidence grants permission to alter multiple factors |
| Post-recovery | Session revocation, refresh tokens, re-authentication requirement | Attacker holding an old session retains access |
| Infrastructure | Delivery provider, timeout, retry, endpoint | Duplicate sends, lost notifications, accessing untrusted destinations |
| Secrets and keys | MAC key reference, provider credentials | Exposing the ability to forge or verify evidence |
| Operations | Pausing challenge issuance, closing a channel, routing to review | Emergency switch accidentally becomes a verification-bypass mode |

Values such as attempt counts and TTL are policy parameters; they do not by themselves determine the security level. With the same ten-minute TTL, a long random token and a short numeric code have different attack models. You must evaluate evidence strength, total request limits, completion conditions, and post-recovery effects.

## 2. Separating four types of data that are often mixed

### 2.1. Auditable policy

Policy describes permitted behavior: recovery channels, lifetimes, review requirements, and session constraints. It should have a schema, version, approver, and change audit trail.

### 2.2. Secrets and cryptographic keys

Keys used to protect tokens, provider passwords, and service credentials are not public policy. A policy may contain a **reference** to a secret, while the secret value itself is retrieved through a separate access-controlled mechanism.

For example, `activeKeyRef: recovery/token-mac/current` is a reference identifier. It is not an actual key and should not be interpreted as automatic syntax for a specific framework.

### 2.3. Per-recovery-attempt state

`challengeId`, `issuedAt`, `expiresAt`, attempts used, consumption state, verified evidence, and session revocation requests are business state data. They must be stored in an appropriate state store, not stuffed into configuration files or replaced by feature flags.

### 2.4. Risk evaluation results

A request's risk score is the result of processing data at decision time. Thresholds and interpretation rules belong to policy, whereas an individual user's score is not static configuration. Record the factors needed to explain the decision while minimizing identifying and device data.

This separation lets you accurately distinguish: “Who changed the policy?” from “Who used the challenge?” and from “Who accessed the key?”.

## 3. Choosing canonical configuration sources and clear precedence

An application typically receives configuration from code defaults, packaged files, environment variables, a centralized configuration system, and per-tenant overrides. Without a defined order, the same key can carry different meanings across nodes.

One applicable model is:

```text
System-enforced safety bounds
    + approved environment policy
    + permitted per-tenant overrides
    + emergency response state
    → compiled into an immutable effective policy
```

The `+` sign here represents a validated composition operation, not an unrestricted overwrite. Each key must have explicit combination rules:

- Allowed channels may be the intersection of the base channel set and the tenant-requested channel set.
- A tenant's attempt count must not exceed the system ceiling.
- Additional approval requirements may be added, but cannot be removed if required by the base policy.
- Emergency configuration may halt challenge issuance or route to review; it must never synthesize a successful verification result.

There is no single “pick the stricter value” operator that works correctly for every key. A shorter TTL can increase the risk of users failing to complete recovery; a longer cooldown can increase denial-of-service risk; reducing accepted evidence types can eliminate legitimate recovery paths. Related keys must be evaluated as a complete policy.

### 3.1. Do not let environment variables accidentally override signed/approved policy

If the system allows environment variables to override every key, a leftover variable from a debugging session can neutralize an official change. For sensitive keys, choose a single canonical source and strictly restrict which sources may supply that key. When two sources illegally declare the same key, reject the configuration or raise an error per the contract; do not silently pick a winner.

### 3.2. Isolating environments through access control

A filename like `production.yml` is not enough to protect production. Secret read permissions, configuration namespaces, service accounts, and provider addresses must match the corresponding environment. Test environments must not read production keys or send real recovery notifications to out-of-scope users.

Test environments may use controllable clocks or mock providers. Those mechanisms must be gated by deployment configuration and separate permissions, not merely by an HTTP request parameter.

## 4. Designing schemas and intentional defaults

The example below illustrates an **application-specific schema**, not a file that can be dropped directly into any framework. The numbers are for illustration only and must be evaluated against your actual threat model and operational needs.

```yaml
recovery:
  schemaVersion: 1
  revision: 184
  securityEpoch: 12
  environment: production
  enabled: true

  scope:
    tenantPolicyMode: bounded-overrides

  methods:
    passwordReset:
      enabled: true
      allowedChannels:
        - verified-email
      requireAdditionalReviewForHighRisk: true
    mfaRecovery:
      enabled: true
      requireIndependentEvidence: true
      requireManualReviewWhenEvidenceInsufficient: true
    passkeyRecovery:
      enabled: true
      requireSeparateEnrollmentAuthorization: true

  challengeProfiles:
    emailLink:
      ttl: PT10M
      maxVerificationAttempts: 5
      resendCooldown: PT1M

  limits:
    accountIssueLimit:
      maxRequests: 3
      window: PT15M
    accountVerifyLimit:
      maxRequests: 10
      window: PT15M

  completion:
    requireFreshAuthorization: true
    invalidateOtherRecoveryChallenges: true
    sessionRevocationRequired: true
    autoLoginAfterRecovery: false

  routing:
    publicRecoveryBaseUrl: https://accounts.example.invalid/recovery
    allowedHosts:
      - accounts.example.invalid
    allowArbitraryReturnUrl: false

  crypto:
    activeKeyRef: recovery/token-mac/current
    verificationKeySetRef: recovery/token-mac/accepted

  operations:
    issueNewChallenges: true
    allowExistingChallengeVerification: true
    providerTimeout: PT3S
    providerMaxAttempts: 2
```

Meanings must be clearly defined:

- `schemaVersion` is the data structure version understood by the application.
- `revision` is the policy release number, incremented whenever a new release is published, including releases that restore previous values.
- `securityEpoch` is a watermark managed by a trusted control plane to retire policies or evidence from generations that are no longer accepted.
- `enabled` controls feature availability per contract; it does not mean any branch is allowed to skip checks.
- `requireFreshAuthorization` requires verifying completion authorization at commit time, with concrete definitions for evidence, lifetime, and authorized action.
- `sessionRevocationRequired` describes a post-recovery security condition, not a command to “best-effort emit an event and consider it revoked”.

`allowExistingChallengeVerification: true` only permits entering the verification step for an existing challenge. It must not override expiration, single-use rules, revoked epochs, or current evidence requirements.

### 4.1. Do not use one profile for every artifact type

Short-lived email links, device-delivered codes, backup recovery codes, and support requests pending review have different lifecycles. Avoid using a single shared `tokenTtl` key for all of them.

Backup recovery codes may be long-lived and are designed differently from on-demand challenges. Even with different lifetimes, each type still needs a contract covering entropy, storage, single-use semantics, revocation, and reissuance. Changing a profile must explicitly state which artifacts are affected.

### 4.2. Missing values and empty values are not the same

An empty channel list may mean disabling the feature; a missing list may be a schema error. Neither should default to “allow all channels”. Similarly, a missing TTL must not become “never expires”, and zero attempts must not implicitly mean unlimited attempts.

For mandatory security keys, a missing value must result in a configuration error or a properly scoped closed state. For purely presentational keys such as notification template names, controlled safe defaults may be appropriate.

### 4.3. Defining units and bounds

Use unambiguous time representations and a consistent parser. When choosing duration strings such as `PT10M`, define whether the application accepts fractional or negative values. When using integers, key names should reflect the unit and check for overflow during conversion.

Technical limits and policy bounds should be kept distinct: a parser may be able to read a very large duration, but policy does not necessarily permit that TTL. Bounds must be documented and go through the same review cycle as policy.

## 5. Validation must also check relationships between keys

A file that parses cleanly can still be unusable. There should be at least four layers of validation:

| Layer | Question to answer | Example failure |
|---|---|---|
| Structural | Does the application understand the schema accurately? | Misspelled key name, duplicate keys, wrong data type |
| Value | Are values within permitted bounds? | Negative TTL, unbounded retries |
| Relational | Do the fields compose into a valid policy? | Requiring review with no available review routing path |
| Executability | Does the system have the permissions and resources to execute it? | Cannot access required key, session revocation backend unreachable |

Unknown or misspelled keys should be rejected rather than silently ignored. If multiple versions must be supported, supported keys and downgrade behavior must be explicitly defined; older applications must not treat new security requirements as optional.

Invariants worth checking include:

1. Enabled channels must belong to the set of system-supported channels and have corresponding proof-of-possession mechanisms.
2. TTL, attempt limits, and cooldowns for each profile must fall within approved bounds.
3. Actions such as removing MFA or registering a new credential must have separate authorization conditions, not inferred solely from password-reset eligibility.
4. Recovery URLs must belong to configured origins; never construct URLs from the request `Host` header or an arbitrary callback URL.
5. If policy requires session invalidation, an enforcement mechanism and failure state must be defined before completion.
6. Delivery retries must not generate a new challenge on each provider attempt.
7. The active key reference and accepted verification key set must be consistent with the lifecycles of still-valid artifacts.
8. Tenant overrides must not produce combinations outside the permissions granted to the tenant.

Network-dependent checks should have timeouts and error classification. “Provider unreachable for three seconds” differs from “policy requires a provider that has not been configured”. A transient failure must never be interpreted as permission to bypass verification.

## 6. Creating immutable snapshots per operation

A request must not read individual keys directly from a map being mutated concurrently. If `ttl` comes from revision 184 while `allowedChannels` and review requirements come from revision 185, the system is enforcing a policy that was never approved.

The appropriate model is:

```text
Read candidate
    → parse
    → validate completely
    → resolve permitted overrides
    → construct immutable EffectiveRecoveryPolicy
    → swap active pointer via an atomic operation
```

The following Java snippet illustrates holding a snapshot for an **email challenge profile**; it does not implement the entire recovery flow or configuration distribution mechanism:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class RecoveryPolicyRegistry {
    public record EmailChallengePolicy(
            long revision,
            long securityEpoch,
            Duration ttl,
            int maxVerificationAttempts,
            Duration resendCooldown,
            boolean issueNewChallenges,
            boolean verifyExistingChallenges) {

        public EmailChallengePolicy {
            Objects.requireNonNull(ttl, "ttl");
            Objects.requireNonNull(resendCooldown, "resendCooldown");
            if (revision < 1 || securityEpoch < 1) {
                throw new IllegalArgumentException("Invalid policy identity");
            }
            // These bounds only illustrate the profile contract in this example.
            if (ttl.compareTo(Duration.ofMinutes(1)) < 0
                    || ttl.compareTo(Duration.ofMinutes(20)) > 0) {
                throw new IllegalArgumentException("TTL outside profile bounds");
            }
            if (maxVerificationAttempts < 1 || maxVerificationAttempts > 5) {
                throw new IllegalArgumentException("Invalid attempt budget");
            }
            if (resendCooldown.isNegative()
                    || resendCooldown.isZero()
                    || resendCooldown.compareTo(ttl) >= 0) {
                throw new IllegalArgumentException("Invalid resend cooldown");
            }
        }
    }

    private final AtomicReference<EmailChallengePolicy> active;

    public RecoveryPolicyRegistry(EmailChallengePolicy initial) {
        this.active = new AtomicReference<>(Objects.requireNonNull(initial));
    }

    public EmailChallengePolicy snapshot() {
        return active.get();
    }

    public synchronized void activate(EmailChallengePolicy candidate) {
        Objects.requireNonNull(candidate);
        EmailChallengePolicy current = active.get();
        if (candidate.revision() <= current.revision()) {
            throw new IllegalArgumentException("Revision must advance");
        }
        if (candidate.securityEpoch() < current.securityEpoch()) {
            throw new IllegalArgumentException("Security epoch cannot regress");
        }
        active.set(candidate);
    }
}
```

When starting a challenge-issuance operation:

```java
var policy = registry.snapshot();
if (!policy.issueNewChallenges()) {
    throw new RecoveryTemporarilyUnavailableException();
}
// Use the same policy for the entire challenge-issuance decision.
// expiresAt is computed from the server-determined issuance time.
// Persist revision, epoch, and necessary constraints alongside the challenge.
```

`RecoveryTemporarilyUnavailableException` is an illustrative business error name. The registry above only prevents field tearing within a single process and blocks regressive activation relative to in-memory state. It does not yet verify signatures, publisher authority, tenant scoping, cross-node synchronization, or durable epoch watermarks across restarts. Those responsibilities belong in the trusted distribution and persistence layers.

A snapshot at issuance time does not replace re-checking at completion time. Between those two points, the evidence or method may have been revoked due to a security incident.

## 7. Handling existing challenges when policy changes

This is the most error-prone part of hot reload. A challenge is a bounded commitment made at issuance time, not an immutable entitlement that overrides all future policies.

Store enough information alongside the challenge to reproduce and govern the decision:

```text
challengeId
subjectId or internal principal reference
tenantId
purpose / authorized action
profileId
issuedAt / expiresAt
policyRevisionAtIssue
securityEpochAtIssue
attemptBudgetAtIssue
evidenceState / requiredReviewState
keyId if the artifact depends on a key
consumedAt / revokedAt / processing state
```

Do not put raw tokens, OTP codes, recovery codes, or secrets into logs solely for policy traceability.

### 7.1. Do not automatically extend the lifetime of old artifacts

Suppose a link is issued at 10:00 with `expiresAt = 10:10`. At 10:04, a new policy permits a twenty-minute TTL. The old link must still expire at 10:10. Recomputing expiration from the current TTL alters the persisted commitment and widens the window to exploit a stolen artifact.

If a new policy shortens the TTL, the system needs an explicit migration rule: keep the old expiration if it remains within approved risk bounds, shorten it under defined rules, or revoke the challenge group. Do not let nodes silently behave differently.

### 7.2. Do not restore attempt budgets on revision change

If a challenge has already had four failed attempts out of a budget of five, changing the revision must not reset the counter. Lowering the budget may prevent further attempts on that challenge; raising the budget must not grant extra attempts to an old challenge unless an explicitly approved migration policy says so.

Per-challenge limits must be paired with aggregate per-account or appropriately scoped limits. If continually creating new challenges grants a fresh full budget each time, a single-challenge limit cannot control total guessing attempts.

### 7.3. Completion authorization must satisfy both stored constraints and current conditions

At completion, verify the challenge state, the constraints bound to the challenge, current authorization for the specific action, and any revocation decisions. Never ask only “was the revision valid at issuance time?”.

For example, an email link issued for password reset does not automatically grant permission to remove MFA or register a new passkey. Similarly, a new policy requiring review for a risk signal must not be bypassed by asking the backend to use an old snapshot.

### 7.4. Use security epochs with a defined scope

An incident may require invalidating all challenges belonging to an affected key generation or channel. The system may scope epochs by module, tenant, method, or another boundary, but must document how comparisons work and where the trusted watermark is stored.

Do not merely store `securityEpoch: 12` inside the configuration file itself and consider rollback protection solved. If an attacker or deployment tool can restore both the file and the comparison baseline, nodes can still accept the old policy. The minimum watermark must be protected and fetched from a trusted source, and it must remain enforced across restarts.

Epoch-based revocation must also account for in-flight operations. Conditions must be checked right at the commit boundary or an authorization boundary with consistency guarantees, so requests started before an incident cannot complete under newly revoked authority.

## 8. Distributing configuration across multiple nodes and regions

Updating a configuration record does not mean every node has applied it. There may be disconnected nodes, stale caches, application versions that do not understand the new schema, or background workers that have not reloaded.

A controlled rollout cycle may consist of:

1. Creating a candidate with a new revision and a checksum over normalized content.
2. Validating schema, semantics, scope, and publisher authority.
3. Delivering the candidate to target nodes or node groups for staging.
4. Collecting loaded, validated, and executability statuses from each group.
5. Activating according to the approved rollout plan.
6. Verifying the actual active revision at ingress, APIs, consumers, and relevant regions.
7. Draining traffic or restricting operations on nodes that no longer meet the minimum policy level.

Distinguish `downloaded`, `validated`, and `active`. A metric reporting only “event received” does not prove a node is enforcing the new policy.

### 8.1. Canarying is only appropriate when policy skew is handled

Canarying a UI change rarely affects security consistency. Canarying an authentication policy requires stricter design. A challenge may be issued on node A and verified on node B; a request may traverse another region after failover.

Without a contract for handling revision skew, an attacker can probe for nodes still running a weaker policy. Sticky sessions can reduce some UX errors but do not establish a security boundary, especially when retries, failovers, or direct API calls change routing.

Decide in advance:

- Which application versions can understand and enforce the candidate?
- May challenges from the new revision be processed by old nodes?
- Which operations must an old node reject when it does not understand a new requirement?
- Where is the minimum policy or epoch watermark checked for completion?
- How will old nodes be stopped from participating after the cutover deadline?

### 8.2. Emergency changes must not rely solely on eventual convergence

For changes such as revoking a compromised channel, you cannot simply wait for “all caches to eventually refresh”. Choose guarantees suited to the architecture: checking revocation state against a backend with required consistency, verifying a valid configuration lease, or removing slow-to-update nodes from the authorization path.

If leases are used, define who issues them, maximum duration, clock-skew handling, and which operations are blocked upon expiration. A lease only bounds the staleness window under the assumed model; it does not magically give the system instant revocation.

### 8.3. Apply configuration changes to background tasks as well

Notification consumers, review completion jobs, and session revocation services also rely on configuration. An API that has blocked a channel while a consumer still sends links from old events can cause confusion or regenerate disallowed artifacts.

Events should carry identifiers and context sufficient for consumers to verify execution eligibility, process idempotently, and avoid minting new authority. Retrying notification delivery must never turn into issuing a new challenge outside current policy.

## 9. Managing recovery-related secrets, keys, and URLs

### 9.1. Secret read permissions on a need-to-know basis

An email-sending service does not necessarily need read access to token-signing/MAC keys; a token-verification service does not necessarily need provider administration privileges. Separating permissions prevents a single compromised operational credential from opening the entire recovery flow.

Sensitive information must not appear in repositories, widely readable configuration artifacts, startup logs, or diagnostic endpoints. When displaying effective configuration to operators, use an allowlist of displayable fields and mask sensitive values. Disabling full-object config logging is often insufficient if another library still logs bound properties.

### 9.2. Rotating keys along the artifact lifecycle

In designs that use MACs or signatures, you may need an active issuance key and an accepted verification key set for still-valid artifacts. `keyId` must only select a key from a server-managed trusted set; never let clients specify an arbitrary secret path or key-loading URL.

A normal key rotation procedure might be:

```text
Prepare new key
    → ensure verifiers know the new key
    → switch issuer to the new key
    → retain old key for still-valid artifacts
    → remove old key once verification need ends
```

When a key is compromised, retaining the old key on a normal schedule may no longer be acceptable. You must revoke it and require users to restart via a safe method. Do not prolong acceptance of an exposed key just to avoid recovery error reports.

Not every recovery token requires a signature. Random opaque tokens backed by server-side state follow a different model. Configuration must reflect the actual design in use rather than adding formal cryptography while neglecting single-use state tracking.

### 9.3. Locking URLs and delivery targets to trusted environments

URLs in recovery emails must be built from a trusted environment or verified tenant origin. Never pull them arbitrarily from request headers or a `returnUrl` parameter. Host validation must rely on a parsed URI and explicit comparison rules; substring checks like containing `example.com` can accept an entirely different destination.

If tenant custom domains are supported, verify domain ownership, tenant mapping, and domain-change workflows. Constrain scheme, host, port, and path by design, avoiding user-info in URIs, unintended fragments, and open-redirect behavior.

Provider endpoints must also be managed by trusted configuration. Do not turn a tenant configuration field into an ability to make the backend connect to arbitrary internal addresses.

## 10. Configuration rollback and handling dependency failures

### 10.1. Distinguishing reverting behavior from regressing policy identity

A new configuration may increase verification errors, prompting operators to return to previously working parameters. Publish a **new revision** containing the still-permitted old values rather than decrementing the revision or epoch.

For example:

```text
revision 184, epoch 12: working configuration
revision 185, epoch 12: changed provider timeout, error observed
revision 186, epoch 12: restored previous timeout
```

If the epoch was raised to 13 due to a security incident, the next revision must not revert to epoch 12. The rollback must preserve the new revocation conditions and restore only the safe parts, such as provider settings.

### 10.2. Last-known-good must still be permissible

Keeping the most recent valid snapshot helps when a new candidate has syntax errors or the configuration service is temporarily unreachable. However, a snapshot that was valid yesterday may no longer be allowed after today's revocation command.

Use last-known-good only under an explicit contract covering trust source, minimum epoch watermark, snapshot age or lease, and permitted operation scope. If minimum conditions cannot be proven valid, restrict sensitive authorization actions by design; do not default recovery open to “preserve availability”.

### 10.3. Dependency failures require stage-specific behavior

| Scenario | Designable behavior | Condition to preserve |
|---|---|---|
| Invalid candidate | Do not activate candidate; keep currently permitted snapshot | Report revision and reason, do not tear/mix fields |
| Control plane disconnected | Use still-eligible snapshot or restrict operations | Respect configuration age, lease, and revocation watermark |
| Delivery provider error | Bounded retry or failover to an already-allowed channel | Never drop verification or issue unbounded challenges |
| Attempt-limit backend error | Block or defer the operation requiring that check | Never treat backend failure as unlimited attempts |
| Session revocation backend error | Hold completion state or block grant per design | Never report revoked when only a request was sent |
| Verifier does not understand schema | Do not participate in enforcing that policy | Never ignore an unrecognized condition |

External user-facing messages should be helpful without disclosing account existence, factor status, or sensitive policy internals. Technical details belong in appropriately access-controlled operational channels.

## 11. Change control and administrative privileges

A policy change should have a readable diff and describe its impact on each recovery action. “Update email config” is overly vague if it simultaneously changes the link host and removes a review step.

A change workflow may include proposal, automated checks, authorized approval, publication, and post-deployment verification. Approval rigor should match the ability to alter authentication authority; changing copy in a template differs from opening an MFA-removal channel.

Separate duties where appropriate:

- Proposers can create candidates but cannot unilaterally publish sensitive policies.
- Approvers inspect the diff, scope, and validation evidence.
- Deployment identities may only activate approved artifacts.
- Incident responders hold authority to restrict or revoke within their granted scope.

Break-glass privileges need scope, time limits, and usage logging. If a response tool can set `skipVerification=true`, it is granting massive authentication-bypass power; it cannot be treated as an ordinary operational feature flag.

### 11.1. Audit enough to explain, without collecting secrets

An activation event may contain:

```json
{
  "eventType": "RECOVERY_POLICY_ACTIVATED",
  "environment": "production",
  "scope": "default-policy",
  "revision": 186,
  "securityEpoch": 12,
  "previousRevision": 185,
  "actorRef": "deployment-identity",
  "changeRef": "change-4821",
  "artifactDigest": "sha256:<digest-of-non-secret-policy-artifact>",
  "result": "activated"
}
```

The digest serves only for identification and discrepancy detection under the chosen trust model; it does not by itself prove who was authorized to publish. Do not compute a public checksum over data containing weak secrets and treat it as secret masking. Keep policy artifacts free of secrets and record references instead.

Business logs can correlate a recovery attempt with a revision and outcome code. Do not log tokens, OTPs, full URLs containing tokens, identity-evidence payloads, or raw contact addresses solely for debugging.

## 12. Observing what configuration is actually enforced

Observe both distribution state and business impact.

At the configuration layer, track successful or failed activations, nodes below the minimum revision, stale snapshots, expired leases, and secret access errors. At the recovery layer, track challenge issuance rates, verification successes, expirations, rate-limiting events, review escalations, and completion failures.

Avoid attaching unbounded numbers of tenant IDs, user IDs, or every revision to metric labels. Use aggregated metrics across bounded dimensions, combined with access-controlled logs or traces to look up specific revisions and tenants.

An operational dashboard should answer:

1. Which policy is expected for this environment and scope?
2. Which nodes have activated it, which have not, and why?
3. Are any nodes processing requests with a snapshot that is no longer allowed?
4. Which revision or rollout batch coincided with an increase in errors?
5. How many recoveries are currently in a state requiring post-change handling?

Exposing the entire effective configuration is unnecessary for this observability. Providing a projection containing policy identity, status, and viewable values is generally safer than dumping the full configuration object.

## 13. Testing changes before deployment

Configuration testing should focus on behavior that can alter authority, not just whether a file is valid YAML.

### 13.1. Static and compatibility checks

- Unknown keys, duplicate keys, missing required fields, malformed durations, and out-of-bounds values must yield deterministic errors.
- Older application versions must handle newer schemas per contract without silently dropping security conditions.
- Every tenant override must stay within granted bounds and yield a valid effective policy.
- Policy artifacts must not contain real secrets or production addresses appearing in the wrong environment.

### 13.2. State transition tests

| Scenario | Result to prove |
|---|---|
| Issue link then increase TTL | Old link does not automatically live longer |
| Nearly exhaust attempt budget then change revision | Extra attempts are not granted outside migration rules |
| Disable new issuance while keeping old verification | No new challenges issued; old challenges still pass all checks |
| Revoke an epoch while under review | Cannot complete using evidence from the revoked epoch |
| Reset password then request MFA removal | Reset authorization is not reused for another action |
| One node lags behind on updates | No weaker completion path is created via that node |
| Retries or duplicate events | No extra privilege minted and no double-consumption of challenge |
| Session revocation fails | State accurately reflects that the postcondition is not yet guaranteed |
| Restart after incident | Anti-rollback watermark and revocation decisions remain in effect |

### 13.3. Concurrency tests at the completion point

Two concurrent verification requests must not both consume the same challenge. Single-use semantics, attempt budgets, and commit conditions must be enforced by appropriate storage or transaction mechanisms. Immutable configuration snapshots do not solve this state-concurrency problem.

You must also test the race between policy revocation and recovery commit. The design must clearly define the decisive authorization point and how version or epoch is checked there. An early check at ingress alone is insufficient if the completion transaction occurs after a revocation command.

## 14. Operational example: adjusting a provider while requests are pending

Suppose revision 184 uses the current email delivery provider. Operations wants to adjust the timeout and switch provider endpoints while many users have already received recovery links.

A controlled rollout approach:

**Step 1 — Define scope.** Change only provider connection and routing parameters; keep accepted evidence, password-reset permissions, MFA conditions, stored lifetimes, and session postconditions unchanged. If the new endpoint requires changing how links are constructed, expand the scope review rather than treating it as pure infrastructure change.

**Step 2 — Create candidate 185.** Verify the provider host, secret permissions, timeout, and retry budget. Ensure retries do not create new challenges and that delivery requests carry an idempotency identifier as supported by the integration.

**Step 3 — Test delivery and verification paths independently.** Already-issued links are still verified against server-side state and current constraints. Switching the delivery provider must not break verification of valid artifacts or accidentally accept invalid ones.

**Step 4 — Roll out and verify.** Monitor revisions across APIs and consumers, delivery success rates, latency, and errors. Verify that lagging nodes do not continue using a banned endpoint if the switch is an emergency security measure.

**Step 5 — Recover on failure.** If the candidate causes connection errors, publish revision 186 restoring the still-valid provider values. Preserve all existing epochs or revocation decisions. If the old provider was compromised, do not switch back merely because the new provider is failing; use restriction or another approved channel.

This example shows that rollback is a decision about which values are permitted to return, not blindly copying an old file regardless of context.

## 15. Common design mistakes

### “Config is just data, so anyone deploying can change it”

If data dictates what evidence is accepted, permission to edit it can be equivalent to permission to alter the authentication mechanism. Appropriate authorization and auditing are required.

### “If config cannot be read, fall back to the easiest default”

Defaulting to opening all channels or skipping checks keeps requests flowing but breaks the recovery boundary. Define intentional per-operation failure states alongside permitted snapshots if the architecture supports them.

### “Turning on a feature flag is enough synchronization”

A feature flag does not guarantee every node sees it simultaneously, that challenge state is properly migrated, or that completion is atomic. Explicit contracts and real distribution evidence are required.

### “Keeping the policy at issuance time is always enough”

An issuance-time snapshot aids traceability and preserves constraints, but must not override active revocation decisions. Completion eligibility must be re-checked at the appropriate boundary.

### “Rollback means decrementing the version to the previous build”

Decrementing versions obscures release progression and can re-accept revoked policies. Use a new revision while keeping security watermarks non-regressive.

### “Closing a weak channel automatically makes recovery safe”

If the system falls back to an unevaluated path or support skips verification to clear queues, protection can still drop. Fallbacks need their own policies covering evidence, permissions, and audit.

## 16. Self-check questions

1. When the same key appears in an environment variable and the control plane, which source is authoritative? Does the system detect conflicts?
2. If TTL increases after a link is issued, how does `expiresAt` on the old link change and why?
3. After changing a revision, what prevents challenge or account attempt budgets from resetting?
4. Which operations is a node allowed to perform if it loses connectivity while a recovery channel is being revoked?
5. What protects the epoch watermark across process restarts or when deployment tools restore old files?
6. Can previous provider settings be restored while preserving new revocation decisions?
7. When session invalidation has not yet completed, what state do the user and the system observe?
8. Is there any case where logs or diagnostic pages leak tokens, secrets, or identity evidence?

A sound recovery configuration management system must be able to explain which policy authorized an action, prove that policy remained permitted at completion time, and adjust operational behavior without eroding established authentication constraints.
