# Credential status

## 1. What question does credential status answer?

Credential status is information describing the management state and acceptability of a credential at evaluation time. It helps a system answer: has this authentication material been activated yet, is it suspended or revoked, is it within its validity window, and are the status facts fresh enough to use?

In an IAM system, a user may have a password, two passkeys, and an OTP-generating device; a workload may have API keys or certificates used for authentication. Each mechanism has its own lifecycle. Do not compress them all into a single `credentialActive` field on the account.

For example, Lan loses a security key. The system must disable that lost key's binding without assuming all of Lan's other authentication methods are lost. If there are signs of account takeover, handling scope may be broader: blocking the account, revoking sessions or tokens, and reviewing newly added authenticators. That scope must be decided explicitly.

In this lesson, the term credential is used in a broad operational sense, referring to a managed object or binding supporting authentication. For specific protocols, keep terminology precise: authenticators, keys, certificates, access tokens, and refresh tokens are not identical objects. The token comparisons below point out status relationships rather than treating every OAuth token as a user authenticator.

After this lesson, learners should be able to:

- Distinguish credential status from account status, session status, and resource permissions.
- Separate lifecycle state from time validity and status-fact quality.
- Design status records with identifiers, sources, versions, and change reasons.
- Explain revocation, suspension, expiration, and replacement of credentials.
- Understand limitations of status checks via caches, token introspection, or certificate revocation data.
- Read a Java example evaluating usability by status without mistaking it for the entire authentication process.

Schemas, status names, durations, and application scenarios in this lesson are illustrative designs, except where specific protocol sources are cited.

## 2. Distinguishing statuses commonly lumped together

| Object | Example status | Primary meaning | Does not prove by itself |
| --- | --- | --- | --- |
| Account or principal | Active, suspended | May the identity participate in the system per policy? | All of the identity's credentials are safe |
| Credential or authenticator binding | Pending activation, active, revoked | Is this mechanism still accepted in managed scope? | The caller controls the corresponding secret |
| Login session | Valid, terminated | May this existing login context still be used? | The original credential was never changed |
| Access token | Valid per applicable verification mechanism | Is the token still accepted by resource servers per contract? | The user may perform every action on every resource |
| Refresh token or grant | Can continue issuing tokens, revoked | Are subsequent token-issuance flows permitted? | Issued access tokens are instantly invalidated everywhere |
| Authorization assignment | Role or permission still effective | What permissions does the subject have in what scope? | The authentication method used to log in is still valid |

An `ACTIVE` account with a revoked API key must not authenticate with that API key. Conversely, an existing unrevoked credential for a suspended account must not bypass principal-blocking policies either.

Changing a password can prevent the old password from working for new logins. Whether previously created sessions terminate is a different policy and mechanism. Verify actual implementation rather than assuming from a single changed status field.

## 3. A multi-dimensional model is clearer than a boolean `active`

### 3.1. Managed lifecycle state

An internal model may use:

| State | Meaning in the example | Usability for new authentication |
| --- | --- | --- |
| `PENDING` | Record created but binding or activation not yet complete | Not usable yet |
| `ACTIVE` | Enabled in registry | Still needs validity-interval, principal, and protocol checks |
| `SUSPENDED` | Temporarily paused while handling a condition or incident | Not usable while suspended |
| `REVOKED` | Revoked per system policy | Not usable |
| `RETIRED` | Intentionally decommissioned, e.g., after replacement | Not usable |

This is not a universal state set across all products. A platform might call it `DISABLED`, `INVALIDATED`, or have a different binding model. Adapters must map by agreed semantics, not just similar names.

`COMPROMISED` may be a state in one product or a revocation reason in another. This lesson's example chooses to store `lifecycle = REVOKED` and `reason = COMPROMISE_CONFIRMED` when secret exposure is confirmed. Never set `ACTIVE` alongside a compromise label and hope every service resolves the contradiction properly.

### 3.2. Time validity

An enabled credential may not yet have reached its start time or may have expired. Therefore separate:

```text
Management state: ACTIVE.
Validity interval: from validFrom to validUntil per contract.
Outcome at current time: can be NOT_YET_VALID or EXPIRED.
```

You do not need a job running every second to flip every record to `EXPIRED`. Verifiers can compute directly from the validity interval. Relying only on an `ACTIVE` label in the database while ignoring timestamps lets credentials be used past expiration if the update job has not run.

Boundary timing rules must follow credential type and protocol. This lesson's Java model uses the internal half-open interval `[validFrom, validUntil)`, without imposing that rule on every certificate or token profile.

### 3.3. Freshness and determinacy of facts

A status response must be understood together with when an authoritative source confirmed the fact. An `ACTIVE` value from a stale cache does not carry the same guarantee as facts freshly checked per contract.

Outcomes can be distinguished as:

- **Usable by status:** checked status conditions are met.
- **Not usable:** clear condition prevents the credential from being used.
- **Indeterminate:** insufficient trustworthy or fresh facts to conclude.

`Indeterminate` must never turn into `ACTIVE`. Nor does it necessarily mean the credential was revoked at the source. Keeping this distinction both blocks operations requiring status proof and helps investigate the actual infrastructure cause.

## 4. Credential identifiers and metadata

### 4.1. Each credential needs its own identifier

When a person has multiple passkeys, each binding must be managed individually. A workload undergoing rotation may temporarily have two API keys, each with a different ID and status. Revoking by username or display name risks hitting the wrong target.

A hypothetical metadata record:

```json
{
  "credentialId": "cred-example-042",
  "subject": {
    "issuer": "https://identity.example.test",
    "subjectId": "workload-billing-export"
  },
  "kind": "API_KEY",
  "purpose": "billing-export-api",
  "lifecycle": "ACTIVE",
  "validFrom": "2026-11-26T02:00:00Z",
  "validUntil": "2026-11-26T10:00:00Z",
  "statusVersion": 7,
  "statusAuthority": "workload-credential-registry",
  "observedAt": "2026-11-26T03:00:00Z",
  "rotationFamilyId": "rotation-example-09"
}
```

This is internal metadata containing no real API key and is not a standard schema of any provider. Timestamps use UTC. The source identifier in JSON does not prove the source is trustworthy; ingestion channels and update permissions must be authenticated separately.

For external credentials, identifiers may need the namespace of the issuer or managing system. The same string `credentialId` across two systems does not necessarily denote the same credential. Similarly, `kid` in a token header helps select a key per contract, yet is not a conclusion that the credential remains permitted for use.

### 4.2. Metadata serves different purposes

| Fact | Purpose | Note |
| --- | --- | --- |
| Owning subject or workload | Bind credential to the right identity | Verify namespace and principal kind |
| Kind, purpose, audience, or managed scope | Use credential for the right purpose | Do not infer resource permissions from purpose alone |
| Lifecycle and reason code | Lifecycle management, investigation | Avoid contradictory states and reasons |
| Validity interval | Check time validity | Evaluate even when registry has not flipped expiration labels |
| Status version | Detect updates and prevent overwriting newer facts | Must have actual comparison and sync mechanisms |
| Observed time | Evaluate freshness | Never reset to current time for stale source data |
| Last used time | Operational tracking | May be lagging telemetry, not proof of non-revocation |
| Revoked time and actor | Revocation audit | Distinguish source recording time from enforcement across all verifiers |

Never return authentication material in status-listing APIs: passwords, private keys, OTP secrets, recovery codes, or access tokens do not belong alongside credential status responses. Credential IDs and usage histories also need access restrictions, even though IDs themselves are not necessarily authentication secrets.

## 5. From status to authentication decision

A credential with an acceptable status still requires protocol-compliant proof. Knowing a passkey's ID does not mean someone can forge a valid assertion; an enabled API key does not mean any string carrying that ID authenticates successfully.

```mermaid
flowchart TD
    A[Authentication request and untrusted data] --> B[Locate credential in right namespace and binding]
    B --> C[Check principal and sufficiently fresh status]
    C --> D[Check time validity and purpose]
    D --> E[Verify proof per protocol]
    E --> F[Check factor, assurance, and context requirements]
    F --> G[Create or update authentication context]
    G --> H[Authorization for action and resource]
```

Detailed ordering may vary to fit protocol traits, performance, and anti-enumeration requirements. The diagram shows the conditions to distinguish, rather than requiring every verifier to execute the exact same call sequence.

The relationship in the example can be expressed as:

```text
accepted authentication
    = credential status meets requirements
      AND principal is permitted to authenticate
      AND proof is valid
      AND protocol and authentication policy conditions are met

accepted business operation
    = appropriate authentication context
      AND policy for action, resource, and permitted scope
```

Status does not replace verifying secrets, signatures, challenges, replay resistance, or MFA requirements. Authorization also should not skip principal status simply because a session or token was once validly issued.

## 6. Status transitions require permissions and transition rules

### 6.1. Illustrative lifecycle flow

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: Complete binding and activate
    PENDING --> REVOKED: Cancel or detect risk
    ACTIVE --> SUSPENDED: Suspend per policy
    SUSPENDED --> ACTIVE: Approve recovery and meet conditions
    ACTIVE --> REVOKED: Revoke
    SUSPENDED --> REVOKED: Confirm incident or revocation request
    ACTIVE --> RETIRED: Planned replacement completion
    REVOKED --> [*]
    RETIRED --> [*]
```

In this model, `REVOKED` and `RETIRED` are terminal states for a credential record. If authentication capability must be reissued, the system creates a new credential or binding via an appropriate workflow rather than resetting the exposed secret back to `ACTIVE`.

This is an internal choice of the example. Some protocols have hold or recovery mechanisms with specific semantics; adapters must respect those protocols. Do not infer from this diagram that every occurrence of the word "revoked" across all systems shares these exact transitions.

### 6.2. Suspension is not a way to dodge revocation

Suspension fits cases where policy permits pausing usage while investigating. Restoration requires proper evidence and authority, not merely a request from whoever holds the suspected credential.

NIST SP 800-63B-4 distinguishes suspension, expiration, and invalidation of authenticators; invalidation involves removing the binding to an account. The publication requires invalidation when an authenticator is compromised and describes conditions for suspension if supported. [Source: NIST SP 800-63B-4, Authenticator Lifecycle](https://pages.nist.gov/800-63-4/sp800-63b.html).

In the example, if private key copying is confirmed, finding the original hardware device does not erase someone else's copy. Handling requires replacing the affected credential rather than simply clearing a suspension label.

### 6.3. Updating status is a sensitive permission

Actions such as activation, restoration, and revocation require authorization. Users may manage their own authenticators via authenticated flows; tenant admins may only handle credentials of members in their tenant; workloads must not automatically re-enable their own revoked credentials.

Profile self-editing APIs must not allow arbitrary binding of fields like `lifecycle`, `revokedAt`, or `statusAuthority`. Separate DTOs and state-control flows from self-declared data.

Even revocation requests need authority checks to prevent one person from disabling another person's credentials. Lost-device reporting flows may prioritize reducing unauthorized usage risk, yet verification and recovery policies must be chosen deliberately.

## 7. Expiration, rotation, and credential-change requirements

### 7.1. Expiration is a separate condition

A certificate with a validity period, an API key with an expiration date, and a single-use recovery code have different termination mechanisms. Do not force them all into one "rotate passwords monthly" job.

For passwords, NIST SP 800-63B-4 states not to require arbitrary periodic rotation and to force changes when there is evidence of compromise. Thus credential status does not mean every credential type needs the same expiration cycle. [Source: NIST SP 800-63B-4, Password Requirements](https://pages.nist.gov/800-63-4/sp800-63b.html).

If a `mustChangePassword` field exists, define which flow's obligation it represents. For instance, a temporary password may only grant entry into a credential-setup flow without permitting normal business access beforehand. Do not turn that obligation into full access rights.

### 7.2. Planned rotation can have an overlap window

A workload needs to rotate its API key without service downtime. Designs can let two credentials exist during a transition window:

```text
Step 1: Create new key K2 in PENDING state.
Step 2: Finish provisioning and activate K2.
Step 3: Switch workload to K2 and observe outcomes.
Step 4: End transition window and stop accepting K1.
Step 5: Verify K1 is no longer accepted on protected call paths.
```

K1 and K2 must have independent IDs and statuses. Reusing one ID and swapping the underlying secret makes usage history and revocation hard to explain.

Bounded overlap is a choice for planned rotation. If K1 was compromised, continuing to accept K1 merely for operational convenience extends the exploitation window. Incident response needs its own policy.

### 7.3. Do not confuse rotating a certificate with rotating a key

A new certificate may relate to an old key or a new key depending on workflow. When a private key is compromised, simply issuing a new certificate using the same key does not eliminate an attacker's possession of that key. Management systems must track exact affected objects: keys, certificates, bindings, and dependent credentials.

## 8. Status-checking mechanisms have different semantics

### 8.1. Internal credential registry

API keys or authenticator bindings can be managed in a registry. Verifiers locate the matching-ID record, verify proof, and check status per contract. A registry is an authoritative source if its write rights and read channels are protected.

A table with only an `enabled` column that every service edits freely does not constitute a trustworthy source. You must know who owns state transitions, how versions change, and where caches pull facts from.

### 8.2. OAuth token introspection

RFC 7662 defines the `active` field in introspection responses. Semantics depend on the authorization server and typically include that the token was issued by that server, has not expired, has not been revoked, and is valid for the asking resource. `active: false` can be returned for many reasons without giving full internal causes. [Source: RFC 7662, Sections 2 and 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2).

Example inactive response:

```json
{
  "active": false
}
```

Do not infer from this response that a specific passkey was revoked or that the entire account is locked. It is the result of checking that token at the queried endpoint and context.

Resource servers still need to verify scope, audience, and resource policies per contract. An introspection call failing due to timeout differs from receiving a valid `active: false` response. Operations must distinguish the two situations even though neither suffices to permit an action requiring an active token.

### 8.3. OAuth token revocation

RFC 7009 describes the token revocation endpoint. Scope of effect on related tokens depends on authorization server policy and capabilities. HTTP 200 may be returned both when a token is successfully revoked and when the submitted token is invalid; it must not be treated as proof that the token ever existed. The specification also notes possible state-propagation lag. [Source: RFC 7009, Sections 2.1 and 2.2](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.2).

In application design, specify explicitly whether revoking a refresh token invalidates already-issued access tokens at resource servers, and how. Never equate "no new tokens issued" with "all old tokens blocked."

### 8.4. Certificates and revocation info

For X.509, certificate validity also involves certification path construction and validation, validity times, key usage, and profile constraints. RFC 5280 describes CRLs and reason codes, including specific semantics for certificate hold. Therefore an `ACTIVE` label in an inventory does not replace validating certificates per applicable profile. [Source: RFC 5280](https://www.rfc-editor.org/rfc/rfc5280.html).

When using CRLs or certificate status services, verify response source, freshness, and policy when info is unavailable. Not every mechanism provides the same guarantees. Insufficiently fresh revocation data must be recognized rather than labeled "not revoked."

## 9. Freshness, caching, and revocation scope

### 9.1. Status at source vs. status at verifier

Suppose credential K1 is revoked in the registry at 09:00:00. An API node still holds an `ACTIVE` result confirmed at 08:59:55. If the node is allowed to use that cache for 30 seconds, it may not see the update yet at 09:00:01.

Three milestones must be separated:

```text
T0: Revocation request is received and verified.
T1: Authoritative source has written the new state.
T2: Enforcement points within required scope have applied the new state.
```

A commitment of "revoked within 30 seconds" must specify from which milestone to which milestone it is measured. Also account for replica lag, sync intervals, event delivery, caches, and disconnected verifiers.

Caching introspection responses can make facts less current; RFC 7662 requires weighing performance vs. freshness tradeoffs. [Source: RFC 7662, Sections 2.2 and 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

### 9.2. Cache keys must reflect the exact object

A status cache key may require:

```text
registry or issuer namespace
    + credential ID
    + purpose/resource context if result depends on context
```

Caching by user ID alone mixes multiple credentials of the same person. Caching token introspection by subject alone can also reuse one token's result for another token.

Versions prevent an old `ACTIVE` event from overwriting a newer `REVOKED` if consumers compare and process properly. The `statusVersion` field does not by itself authenticate the event, nor does it help if consumers ignore versions.

Reading an old cache entry and replacing `observedAt` with current time destroys freshness information. The timestamp must reflect a meaningful check at the source, not just when the cache was read.

### 9.3. Revoking a credential does not automatically terminate all derived access

A credential may have created sessions, tokens, or task grants. During incident response, determine the desired impact:

| Handling scope | Example | Mechanism to examine |
| --- | --- | --- |
| Single credential | Lan reports security key X lost | Disable X's binding |
| Multiple related credentials | A workload leaks a group of secrets | Revoke identified credentials within incident scope |
| Principal | Full account takeover suspected | Policy blocking principal and appropriate access paths |
| Sessions | Force logout of affected sessions | Session store or session status check mechanism |
| Tokens and grants | Prevent further API calls or new token issuance | Revocation, introspection, or resource-server mechanisms |
| Running jobs | Prevent data export after losing access | Re-check at defined execution checkpoints |

Not every incident requires the same scope, yet someone or a policy must decide that scope. Flipping one field in a registry and claiming "all devices logged out" lacks evidence if sessions are managed separately.

## 10. Java example: evaluating usability by status

### 10.1. Scope of the snippet

This Java 17+ example evaluates an internal status snapshot. The `USABLE_BY_STATUS` result means only that the status conditions in the example passed, not that authentication succeeded.

Assumptions:

- Snapshot comes from a verified registry or adapter, not bound directly from requests.
- Credential has its own UUID, tied to a subject consisting of issuer and subject ID.
- Credential is usable only for the recorded purpose.
- Principal must be permitted to authenticate.
- Snapshot must be fresh within the example's 15-second limit.
- Internal validity is `[validFrom, validUntil)`; `null` for `validUntil` means no expiration date is set in this schema.

### 10.2. Data and outcomes

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum CredentialLifecycle {
    PENDING,
    ACTIVE,
    SUSPENDED,
    REVOKED,
    RETIRED
}

enum StatusDecision {
    USABLE_BY_STATUS,
    CONTEXT_MISMATCH,
    SUBJECT_DISABLED,
    INDETERMINATE,
    PENDING,
    SUSPENDED,
    REVOKED,
    RETIRED,
    NOT_YET_VALID,
    EXPIRED
}

record SubjectKey(String issuer, String subjectId) {
    SubjectKey {
        Objects.requireNonNull(issuer);
        Objects.requireNonNull(subjectId);
        if (issuer.isBlank() || subjectId.isBlank()) {
            throw new IllegalArgumentException("Missing subject identity");
        }
    }
}

record CredentialSnapshot(
        UUID credentialId,
        SubjectKey subject,
        String purpose,
        CredentialLifecycle lifecycle,
        Instant validFrom,
        Instant validUntil,
        Instant observedAt,
        long statusVersion) {
    CredentialSnapshot {
        Objects.requireNonNull(credentialId);
        Objects.requireNonNull(subject);
        Objects.requireNonNull(purpose);
        Objects.requireNonNull(lifecycle);
        Objects.requireNonNull(validFrom);
        Objects.requireNonNull(observedAt);
        if (purpose.isBlank() || statusVersion < 0) {
            throw new IllegalArgumentException("Invalid status metadata");
        }
        if (validUntil != null && !validUntil.isAfter(validFrom)) {
            throw new IllegalArgumentException("Invalid validity interval");
        }
    }
}
```

The data types contain no secrets. Constructors validate data shape, not source authenticity. A successfully constructed Java object can still contain forged data if the ingestion layer fails to protect sources and write rights.

### 10.3. Evaluator that does not turn missing or stale status into allow

```java
final class CredentialStatusEvaluator {
    private static final Duration MAX_STATUS_AGE = Duration.ofSeconds(15);

    StatusDecision evaluate(
            UUID expectedCredentialId,
            SubjectKey expectedSubject,
            String requiredPurpose,
            boolean subjectEnabled,
            CredentialSnapshot snapshot,
            Instant now) {
        Objects.requireNonNull(expectedCredentialId);
        Objects.requireNonNull(expectedSubject);
        Objects.requireNonNull(requiredPurpose);
        Objects.requireNonNull(now);

        if (snapshot == null) {
            return StatusDecision.INDETERMINATE;
        }
        if (!expectedCredentialId.equals(snapshot.credentialId())
                || !expectedSubject.equals(snapshot.subject())
                || !requiredPurpose.equals(snapshot.purpose())) {
            return StatusDecision.CONTEXT_MISMATCH;
        }
        if (!subjectEnabled) {
            return StatusDecision.SUBJECT_DISABLED;
        }

        Instant observedAt = snapshot.observedAt();
        if (observedAt.isAfter(now)
                || !now.isBefore(observedAt.plus(MAX_STATUS_AGE))) {
            return StatusDecision.INDETERMINATE;
        }

        if (snapshot.lifecycle() != CredentialLifecycle.ACTIVE) {
            return switch (snapshot.lifecycle()) {
                case PENDING -> StatusDecision.PENDING;
                case SUSPENDED -> StatusDecision.SUSPENDED;
                case REVOKED -> StatusDecision.REVOKED;
                case RETIRED -> StatusDecision.RETIRED;
                case ACTIVE -> throw new IllegalStateException("Unexpected branch");
            };
        }

        if (now.isBefore(snapshot.validFrom())) {
            return StatusDecision.NOT_YET_VALID;
        }
        if (snapshot.validUntil() != null
                && !now.isBefore(snapshot.validUntil())) {
            return StatusDecision.EXPIRED;
        }
        return StatusDecision.USABLE_BY_STATUS;
    }
}
```

Every result other than `USABLE_BY_STATUS` is insufficient to proceed with a flow requiring an accepted credential. `INDETERMINATE` is kept distinct to separate inability to fetch status evidence from cases where the credential is known to be revoked or expired.

`subjectEnabled` must be loaded from a managed principal-status source meeting freshness requirements. It is not a user-submitted boolean. `requiredPurpose` must be derived from the executing endpoint or flow per server config, never letting the caller pick an easier-to-satisfy purpose.

The code does not yet use `statusVersion` to check against a known minimum version. If the architecture has a revocation event stream or security epoch, the integration layer must compare versions per design. Merely storing that field in the record provides no protection against replaying stale snapshots.

The example chooses to reject observation times in the future. Real distributed systems need to manage clocks and skew under explicit contracts; never widen skew allowances indefinitely just to hide a time-sync failure.

### 10.4. Combining with protocol-specific verifiers

Callers of the evaluator still need corresponding logic:

```text
statusDecision = evaluateStatus(...)

if statusDecision is not USABLE_BY_STATUS:
    do not accept authentication with this credential

verify proof per credential type
check challenge, replay protection, and protocol binding
check factor requirements and authentication policy
only then produce a successful authentication result
```

Never write `return authenticatedUser` right after seeing `ACTIVE`. When integrating with authentication frameworks or libraries, ensure status is checked on actual execution paths, including alternate login paths or internal calls.

## 11. Concurrent updates and status events

### 11.1. Do not let stale snapshots re-enable revoked credentials

A race-condition scenario:

```text
T0: Rotation task reads K1 at version 7, ACTIVE state.
T1: Operations team revokes K1, writing version 8.
T2: Rotation task writes back the version 7 object with ACTIVE state.
```

If overwriting the entire object without version checks, the operation at T2 can wipe out the revocation. A conditional update for the internal model:

```sql
UPDATE credential_registry
SET lifecycle = 'REVOKED',
    status_version = status_version + 1,
    revoked_at = :revoked_at,
    revocation_reason = :reason
WHERE credential_id = :credential_id
  AND status_version = :expected_version
  AND lifecycle IN ('PENDING', 'ACTIVE', 'SUSPENDED');
```

This is illustrative SQL using bound parameters, not a complete migration. If no row is updated, the caller must distinguish non-existent credential, changed version, or terminal state via an authorized re-read. Never drop the version condition and retry writing.

Activation or restoration paths must also obey state-transition checks. Protecting only the revocation statement while another API allows arbitrary `UPDATE lifecycle='ACTIVE'` leaves final state unassured.

### 11.2. Source writes and event emission need appropriate consistency

If registry updates succeed while emitting cache-invalidation events fails, verifiers may keep using stale snapshots. One design records an outbox event in the same transaction as the status update and forwards it via a worker, combined with periodic checks or cache bounds per requirements.

An outbox avoids losing events between two writes, yet does not guarantee every consumer receives them immediately. Monitor lag, retries, idempotency, and out-of-order arrivals. Consumers must not let a lower version overwrite a higher applied version.

### 11.3. Time-of-check to time-of-use still leaves a window

A credential can be revoked after a verifier reads status yet before it completes authentication or performs an action. Architecture must define desired guarantees: status snapshot at check time, maximum revocation latency, or stronger synchronization for sensitive operations.

A local transaction does not create atomicity across registries, session stores, and multiple resource servers. Do not promise "instant revocation everywhere" solely because registry updates are atomic.

## 12. Behavior when facts are missing or status services fail

| Situation | Interpretation | Behavior in designs requiring sufficiently fresh status |
| --- | --- | --- |
| Registry confirms `REVOKED` | Known credential is no longer accepted | Block new authentication using that credential |
| Credential not found | No matching binding to check | Do not synthesize a default valid credential |
| Registry timeout | Status cannot be confirmed | Never assign `ACTIVE`; handle service error appropriately |
| Snapshot too old | Fails freshness requirement | Refresh or refuse snapshot for this flow |
| Unknown status | Adapter does not understand contract | Error or isolate; never map to a usable state |
| Principal suspended | Identity blocked per policy | Do not bypass using another enabled credential |
| Bad proof with valid status | Control of credential not proven | Authentication fails |

If a system has a degraded mode when the status source is disrupted, it must be designed upfront with explicit action scope, data lifetime limits, and termination conditions. For example, some flows might use a snapshot within approved limits; that differs from allowing stale facts indefinitely.

Public responses should avoid leaking credential lists, account statuses, or investigation reasons to unauthorized parties. Once a user authenticates via an appropriate channel, credential-management UIs can surface enough info to handle expiration or report loss. Detail level must match context rather than being identical on every endpoint.

## 13. Auditing and status explainability

An illustrative revocation event:

```json
{
  "event": "credential_status_changed",
  "credentialId": "cred-example-042",
  "subjectId": "workload-billing-export",
  "previousLifecycle": "ACTIVE",
  "newLifecycle": "REVOKED",
  "reasonCode": "COMPROMISE_CONFIRMED",
  "actorId": "security-operator-example-3",
  "statusVersion": 8,
  "sourceRecordedAt": "2026-11-26T03:05:00Z",
  "correlationId": "incident-example-27"
}
```

IDs are mock data. Audits must restrict read access and avoid secrets. Records should show who changed what, under what authority, why, and what the new version is.

To prove revocation was enforced, add verifier-side evidence: applied version, when acceptance stopped, or verification results on protected paths. A "revocation requested" event does not mean every downstream system has acted on it.

Useful operational signals can include:

- Credentials nearing expiration without a replacement ready.
- Verifiers continuing to receive credentials already revoked at the source.
- Status-processing consumers lagging or repeatedly failing.
- Unusual spikes in indeterminate status outcomes.
- Attempts to reactivate credentials in terminal states.
- Long-unused credentials suddenly appearing in unusual contexts.

These signals aid investigation; never infer from an un-updated `lastUsedAt` that a credential was not used, as telemetry can lag or drop.

## 14. Verifying credential status usage

| Test case | Outcome to observe |
| --- | --- |
| Active credential, fresh, right purpose, valid proof | Succeeds only if remaining auth conditions also pass |
| Active credential with wrong proof | Authentication does not succeed |
| `PENDING` credential | Cannot be used for business login prior to activation |
| Credential before `validFrom` | Cannot be used before allowed start time |
| Evaluation time equals `validUntil` in Java model | Outcome is `EXPIRED` |
| One of Lan's two passkeys revoked | That passkey is blocked; other credentials follow separate policy |
| Principal suspended while API key stays `ACTIVE` | Does not bypass principal-blocking policy |
| Snapshot past freshness limit | Not accepted as freshly confirmed facts |
| Registry error | No default branch turning errors into allow |
| Old-version `ACTIVE` event arrives after newer `REVOKED` | Does not re-enable credential |
| Profile self-edit request contains `lifecycle: ACTIVE` | Does not modify managed credential status |
| Revoking credential that created an earlier session | Session state follows defined handling policy |
| End of overlapping rotation | Old key truly stops being accepted across required scope |

Do not check only UI labels. Submit real test requests using appropriate mock credentials in a test environment and observe verifiers, session/token creation, and related side effects.

For distributed revocation, measure from source recording to the last enforcement point within defined scope. Test with warm caches, lagging replicas, and newly restarted consumers. Those conditions can alter results compared to a single request reading the primary database directly.

For time boundaries, use a controllable clock in verification: before start time, exactly at start time, before expiration, and at expiration. Never depend on tests running fast enough between two wall-clock reads.

## 15. Practice exercises

### Scenario 1: One key lost, account still active

Lan has two security keys and reports key X lost. An admin sets `accountStatus=ACTIVE` and assumes all of Lan's mechanisms remain usable. What is missing in the model?

**Hint:** individual binding identifiers and statuses are needed. Account status does not represent a specific credential being lost or revoked. Also decide whether the incident requires handling sessions and other mechanisms.

### Scenario 2: Expiration job runs slowly

An API key is past `validUntil`, yet the registry still reads `ACTIVE` because the job runs hourly. The API checks only the enum. Which condition was missed?

**Hint:** time validity must be evaluated at the verifier per contract. Management labels do not replace time intervals, and systems should not depend solely on label-flipping jobs.

### Scenario 3: Password changed so assumed logged out everywhere

The system successfully replaces the password verifier, yet an independent session store still holds old sessions. Is there enough basis to claim "all devices logged out"?

**Hint:** evidence on session and related token status is needed. Preventing an old credential from working for new logins is a different guarantee from blocking already-issued access contexts.

### Scenario 4: Stale cache stamped with current time

A service reads a two-minute-old `ACTIVE` cache entry, sets `observedAt=now`, and passes it to an evaluator with a 15-second limit. Why does the freshness check become meaningless?

**Hint:** the evaluator trusts a timestamp that does not reflect the source confirmation. Preserve data lineage and observation timestamps rather than transport or cache-read timestamps.

### Scenario 5: Rotation overwrites revocation

An automated job saves an old snapshot of K1 after operations revoked K1. Identify layers needing protection so K1 does not become active again.

**Hint:** state-transition rules, optimistic concurrency at the source, versions at consumers, and permissions of the rotation job all matter. Fixing only a display table is not enough.

### Scenario 6: Valid status yet authentication fails

A passkey remains enabled, yet the submitted assertion does not match the current login session's challenge. Should it pass because status is `ACTIVE`?

**Hint:** status is only one condition. Verifiers must still check proof and protocol bindings; a management attribute never substitutes for proving credential control.

## 16. Questions to answer when designing credential status

1. Which exact secret, key, certificate, binding, or token is being managed?
2. Which identifier and namespace ensure revoking the exact right object?
3. What state is stored, what time conditions are computed, and what outcomes are verifier-observed states?
4. Who has authority to activate, suspend, restore, and revoke?
5. How stale may facts be for each authentication flow or action type?
6. When the source or sync channel fails, does the system keep accepting credentials, and under what contract?
7. How does revoking a credential affect the principal, sessions, tokens, and spawned jobs?
8. What evidence confirms enforcement points have applied the new state?

Credential status is useful when bound to the right object, backed by an authoritative source, and preserving its meaning all the way to the verifier. A standalone `ACTIVE` label does not prove the credential is safe, the caller controls it, or the business action is allowed. IAM design must keep each of those conditions distinct to handle both normal access and incident/revocation workflows properly.
