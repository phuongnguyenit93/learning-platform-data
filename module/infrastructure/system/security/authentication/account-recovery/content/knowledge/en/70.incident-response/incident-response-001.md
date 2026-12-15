# Recovery compromise detection — Detecting misuse of the account recovery flow

## 1. What to detect before deciding how to respond?

The account recovery flow creates an alternative path for users to regain access when they lose a password, MFA, passkey, or authentication device. That same path can also be abused to replace credentials, add someone else's factor, or retain access after the account owner believes they are safe.

Recovery compromise detection is the capability to recognize evidence indicating that the recovery process, recovery evidence, or privileges granted through recovery may have been compromised. In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, detection must monitor from request initiation through credential change and post-recovery session usage.

Three situations must be distinguished:

| Situation | Example | Appropriate initial conclusion |
|---|---|---|
| Endpoint abuse without account takeover | Sending many reset requests for one email | Abuse present; no evidence that recovery succeeded |
| Suspected compromise of an account | Recovery succeeded, factor replaced, then sensitive actions performed from an unfamiliar context | Event chain and verification evidence must be investigated |
| Control violation in the recovery mechanism | A cancelled grant still created a new credential according to confirmed commit order | Invariant violation evidenced; impact scope must be determined |

A new IP or a single forgotten password is not enough to conclude that the account owner is under attack. Conversely, low traffic does not prove recovery is safe: someone with access to a compromised email can complete just a single transaction.

This lesson focuses on detection data design, correlation rules, confidence assessment, and handing off evidence for incident response. Event names, time windows, and code examples are illustrative designs, not deployment configurations or standard thresholds for every system.

After this lesson, learners should be able to:

- Identify observation points across the recovery lifecycle.
- Distinguish anomalous signals, invariant violations, and verified incidents.
- Correctly correlate account, tenant, transaction, grant, factor, and session.
- Write explainable rules, even when data is missing or arrives late.
- Verify detection quality using synthetic data and legitimate control baselines.
- Produce alert dossiers that help responders understand what happened and what remains unknown.

## 2. Threat model of recovery compromise

### 2.1. Assets that must be protected

Critical assets are not just passwords. Account control paths may reside in:

- Email addresses or phone numbers used for recovery.
- Recovery codes and previously issued evidence.
- Single-use grants for credential change operations.
- Permission to enroll a passkey or alternative factor.
- Support staff approval permissions.
- Sessions, refresh tokens, and privileges persisting after recovery.

For example, someone who compromises an email can reset the password and then enroll their own factor. If the system only detects password resets without tracking factors and sessions, operations teams may miss how access persistence is maintained.

[OWASP Forgot Password Cheat Sheet — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise) notes that simply resetting a password may not restore full control when sessions, recovery information, or MFA have been modified. Therefore, the detection model must cover those changes rather than treating a successful password reset as the end of observation.

### 2.2. Compromise paths to recognize

| Threat path | Observable facts | Limitations of the facts |
|---|---|---|
| Guessing or brute-forcing recovery evidence | Multiple failed verifications, multiple sources, or multiple targeted accounts | May mix with user typos, buggy apps, or legitimate automation |
| Using exposed evidence | Recovery succeeds in a context different from initiation | Does not prove evidence was exposed if the user changed devices |
| Compromising the recovery channel | Changing recovery address and then using that address to take over the account | Could be a user legitimately changing email |
| Bypassing support procedures | Approval outside permissions, across tenants, or missing mandatory steps | Must cross-check against policy and actual state |
| Replay or race | One single-use privilege creates multiple credential changes | Must distinguish two impacts from two copies of the same event |
| Retaining privileges after recovery | Old refresh or session still accesses beyond revocation deadline | Must know revocation contract and enforcement points |
| System or configuration bug | Multiple accounts violate the same invariant after a deployment | Do not automatically attribute every anomaly to a malicious actor |

A recovery incident may originate from a code bug, configuration error, provider issue, or support action; an attacker is not necessarily involved. A detector should record the violation condition before assigning a cause.

## 3. Placing the detector in the recovery lifecycle

~~~mermaid
flowchart LR
    A[Initiate recovery] --> B[Issue evidence or challenge]
    B --> C[Verify and evaluate policy]
    C --> D[Issue credential change privilege]
    D --> E[Commit change]
    E --> F[Sign in and use session]
    A --> G[Source-verified events]
    B --> G
    C --> G
    D --> G
    E --> G
    F --> G
    G --> H[Correlate and reconcile state]
    H --> I[Evidence-backed alert]
~~~

At each stage, the detection questions differ:

1. At initiation: is one account being harassed or are multiple accounts being probed?
2. At verification: are attempt counts, purpose, and scope appropriate?
3. At grant issuance: which evidence and which policy version authorized it?
4. At commit: does the actual change match the grant, account, and permitted state?
5. Post-recovery: is the new credential or session being used suspiciously?
6. Post-revocation: can old privileges still perform operations that policy requires blocking?

Not every decision waits for the monitoring system. Mandatory checks such as verifying token purpose, expiration, and unused state must be enforced on the authorization path. The detector is an auxiliary observation layer to recognize behaviors, violations, and impact scope; it does not replace authorization or atomic grant consumption.

### 3.1. Separating three outputs

An operationally manageable architecture separates:

- Event: a fact that occurred, such as a committed credential mutation.
- Finding: a rule's assessment, accompanied by evidence and confidence level.
- Action: a response decision, such as requiring additional verification or revoking privileges.

If only a `suspicious=true` log is stored, investigators struggle to know what facts the assessment was based on. If a detector automatically changes credentials whenever an unfamiliar IP appears, others can turn the detector into a tool for locking out legitimate account owners.

Choosing actions belongs to the system's response policy. This lesson only describes the information a detector must provide so that decisions have an evidentiary basis.

## 4. Designing events sufficient to reconstruct the sequence

### 4.1. Distinguishing requests, decisions, and committed effects

An HTTP 200 line does not prove a password changed. It could be a generic response from an initiation API, a replayed idempotency result, or an acknowledgment of request receipt.

Events with different meanings need clear names and outcomes:

| Illustrative event | Meaning |
|---|---|
| RECOVERY_REQUEST_ACCEPTED | Public API accepted the request |
| RECOVERY_EVIDENCE_REJECTED | Evidence check was rejected |
| RECOVERY_EVIDENCE_ACCEPTED | Evidence met defined conditions |
| RECOVERY_GRANT_ISSUED | Scope-limited privilege was issued |
| RECOVERY_CANCELLED_COMMITTED | Cancellation decision took effect at a defined boundary |
| CREDENTIAL_MUTATION_COMMITTED | Credential change was durably persisted |
| FACTOR_REPLACEMENT_COMMITTED | Factor change was durably persisted |
| SESSION_REVOCATION_REQUESTED | Session revocation was requested |
| SESSION_REVOCATION_EFFECTIVE | Revocation mechanism confirmed the effective point per contract |
| PROTECTED_ACTION_AUTHORIZED | A resource authorized a protected operation |
| RECOVERY_DISPUTED | Someone reported they did not perform the transaction |

Do not use a "revocation requested" event as proof that all resources have blocked the session. Do not use "provider accepted email send request" as proof that the user read the email.

### 4.2. Illustrative schema

~~~json
{
  "schemaVersion": 1,
  "eventId": "event-7d3",
  "eventType": "CREDENTIAL_MUTATION_COMMITTED",
  "occurredAt": "2030-01-01T10:03:00Z",
  "ingestedAt": "2030-01-01T10:03:02Z",
  "sourceService": "credential-service",
  "tenantRef": "tenant-a",
  "subjectAccountRef": "account-a",
  "actorRef": "recovery-principal-a",
  "recoveryTransactionRef": "recovery-a",
  "grantRef": "grant-a",
  "businessMutationRef": "mutation-a",
  "purpose": "PASSWORD_RESET",
  "outcome": "COMMITTED",
  "policyVersion": "recovery-policy-v3",
  "evidenceVersion": 12,
  "requestCorrelationRef": "correlation-a"
}
~~~

This is an example schema for event data, not fields to be added to the lesson's YAML metadata.

References must be managed according to the organization's data access and retention requirements. An internal ID can still be linkable to an individual; do not assume such data is already anonymized.

Useful context such as before/after factor types, verified authentication level, or network risk category can live in a separate enrichment table. There is no need to duplicate all user details into every event.

### 4.3. Fields easily misunderstood

- `subjectAccountRef` is the affected account; `actorRef` is the person or service performing the action. These two fields can differ in support flows.
- `eventId` identifies the event record; `businessMutationRef` identifies the business state change. One mutation may emit multiple events or be redelivered.
- `occurredAt` is the event timestamp according to the source; `ingestedAt` is when the collector received it. Do not use these two fields interchangeably.
- `requestCorrelationRef` links steps of a single request; `recoveryTransactionRef` links multiple requests belonging to the same case.
- `purpose` and `policyVersion` must reflect the server's decision, not be copied verbatim from the client body and treated as truth.

At pre-authentication steps, only a target claim may be known without a verified subject. This must be represented in the schema. Do not assign a verified `accountRef` to every email entered by a caller.

### 4.4. Emission source and consistency

Credential change events should be tied to the commit boundary or an emission mechanism consistent with commit, such as an outbox within the same transaction if architecturally appropriate.

If an event is written before commit and the transaction rolls back, the detector may report a change that never occurred. If commit succeeds but the process dies before emitting the event without a recovery mechanism, the detector may miss the change.

An outbox helps preserve the relationship between data and events, but does not by itself eliminate redelivery. The detector must still understand event identifiers and business mutation identifiers to deduplicate properly.

## 5. Detection data must be trustworthy without leaking secrets

[OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) emphasizes the value of application logs, event context, and avoiding direct logging of secrets. For recovery, select references and verification outcomes needed for correlation instead of storing raw credentials.

Do not write to routine monitoring logs:

- New or old passwords.
- Raw recovery tokens and full URLs containing tokens.
- Recovery codes, TOTP seeds, or private keys.
- Cookies or directly usable access/refresh tokens.
- Photos, identity documents, and full contents of identity verification dossiers.

To identify the same grant, use a server-issued `grantRef` whenever possible. If a fingerprint is needed, design its generation and usage scope according to the data model; do not arbitrarily hash an email and consider it anonymous, since the email space can be guessed.

### 5.1. Device and network context are signals, not identity

IPs can change due to mobile networks, VPNs, or proxies. Many users can share an IP behind NAT. User-Agents and certain device IDs can be self-reported by clients or copied.

The detector should record the source and reliability of facts—for instance, "device continuity confirmed by an enrolled credential" differs from "browser recognition cookie is absent."

Do not link two accounts merely because they share an IP and treat them as belonging to one person. IP can be used as an aggregation dimension against abuse, but concluding compromise requires other evidence.

### 5.2. Protecting the pipeline

Restrict event write and read permissions, validate schemas, authenticate emission sources, and sanitize untrusted data before displaying it in investigation tools. User-supplied content can contain control characters or strings that distort log interfaces.

Also monitor collector stalls, schema rejections, and increasing event delivery latency. Having no alerts when the data source is down is not evidence that the system is safe.

If an incident could allow an actor to alter both account data and application logs, an appropriate independent reconciliation source is needed, such as credential-layer audit logs or access control infrastructure. Do not treat two log streams emitted by the same component as two independent pieces of evidence.

## 6. Signal catalog by stage

| Signal | What is notable | What needs further checking |
|---|---|---|
| One source initiates for many accounts | Could be probing or recovery spraying | NAT, support tools, legitimate campaign traffic |
| One account receives many requests from many sources | Could be harassment or targeted attack | Client retries, delivery failures, account owner feedback |
| Many failed verifications then one success | Could be guessing or exposed evidence | Per-attempt identifiers, same transaction or different dossiers |
| Evidence used in a context different from issuance | Could be token transfer or channel compromise | User changed devices, email scanner, trusted context source |
| New recovery address used immediately for recovery | Could be self-created takeover path | Prior verification conditions and independent evidence |
| Factor replaced then old factor deleted | Could be persistence and locking out the owner | Legitimate device replacement flow and deleted factor type |
| Post-recovery creation of API key or sensitive action | Could be use of a newly taken-over account | Initial privileges, step-up authentication, and business context |
| Account owner disputes the transaction | Could be unauthorized recovery | Verify the disputer through a still-trusted channel |
| Grant with wrong purpose still creates credential | Potential authorization violation | Purpose contract and actual commit data |
| Ended grant still produces new effects | Potential replay, race, or skipped state check | Commit order, idempotency, and clock |
| Support staff approves anomalously | Potential privilege abuse or compromised support session | Granted permissions, shift schedule, tenant, support campaign |
| Revoked session still usable after deadline | Potential remaining persistence path | Resource enforcement mechanism and revocation effective point |

A signal may raise investigation priority without being sufficient to conclude compromise. For example, replacing a factor and deleting the old one is also normal when a user switches phones. One must examine the evidence authorizing the change, the actor, related history, and subsequent actions.

Do not set thresholds purely from intuition like "three failures is an attack." Choose thresholds based on activity distribution, policy attempt budgets, miss costs, and disruption costs. Different account tiers or tenants may need different calibration.

## 7. Distinguishing invariant rules from behavioral rules

### 7.1. Invariant rules

Invariant rules check what the system must never allow under a specific contract. For example:

- A grant authorizing only one mutation creates two independent mutations.
- A token belonging to tenant T1 modifies a credential in tenant T2.
- `PASSWORD_RESET` is accepted for an action only granted by `FACTOR_REBIND`.
- A cancellation decision took effect before the commit point, yet the effect was still accepted afterward.
- A session continues accessing resources beyond the committed revocation deadline.

When the data source and contract are verified, this is strong evidence of a control failure. However, an impact caused by an attack must still be distinguished from an implementation bug or faulty monitoring data.

A client-reported "purpose mismatch" event is not the same evidence as an event from the authorization component that verified the purpose and grant. Source trustworthiness is part of the rule condition.

### 7.2. Behavioral rules

Behavioral rules look for sequences with higher risk probability than baseline, for example:

~~~text
Change recovery address
  -> Complete recovery shortly after
  -> Enroll new factor
  -> Delete previous factor
  -> Perform sensitive action from linked session
~~~

A legitimate user can perform a similar sequence. Therefore, the rule should output the evidence, time intervals, missing conditions, and reason for prioritization, rather than definitively labeling "attacker."

Network, device, or behavioral context should supplement the business sequence. Relying solely on IP may alert on a user switching networks while missing someone using a stolen session over the same proxy.

### 7.3. Do not sum dependent signals as if independent

"New IP," "new ASN," and "new country" may all originate from a single VPN connection. Adding three high independent scores can inflate confidence.

A simple design can group signals by category:

| Group | Example | Role |
|---|---|---|
| Privilege correctness | Wrong scope, wrong purpose, ended grant | Invariant reconciliation |
| Control changes | Recovery address, factor, session | Impact determination |
| Access context | Device, network, continuity | Suspicion level supplement |
| Independent corroboration | Verified dispute, investigative evidence | Increase or decrease confidence |
| Data quality | Missing source, clock skew, late events | Constrain conclusions |

Grouping methods must be explainable and data-calibrated. An arbitrary risk score is not a compromise probability and should not be presented as "90% account compromised" without proper calibration.

## 8. Correlating account, transaction, and time accurately

### 8.1. Choosing keys by question

- By `tenant + account` to trace the timeline of control changes.
- By `recoveryTransactionRef` to link evidence, grant, and outcome.
- By `grantRef` to verify scope and permitted mutation count.
- By session reference to link recovery with post-login actions.
- By support actor to detect anomalous approval behavior.
- By access source to detect campaigns targeting multiple accounts.

Do not use `transactionRef` as a sole key if IDs are only unique per tenant. Do not merge all events from the same IP into one user profile. When no reliable session link exists, explicitly state that post-recovery actions are only correlated by account and time, without proving the same actor.

### 8.2. Event time and ingestion time

An event committed at 10:03 may reach the collector at 10:07, after a login event at 10:05. Sorting by `ingestedAt` will distort the business sequence.

For distributed data:

- Use controlled source time to define event windows.
- Retain ingestion time to measure latency and identify late data.
- Use authority-issued sequences or versions when commit ordering must be determined.
- Allow updating a finding when evidence arrives later.
- State explicitly when clocks are not reliable enough to conclude ordering.

A valid analysis is "two mutations used the same grant" without needing to know which mutation came first. Conversely, concluding "committed after cancellation took effect" usually requires stronger ordering data than two timestamps from two machines.

### 8.3. Late data must not erase assessment history

Suppose a rule initially reports "no approval seen before factor change." Later, an approval event arrives late and the authority confirms it took effect before the change.

The finding should be amended or have its status adjusted with the reason and new evidence. Do not silently overwrite old reports so responders cannot tell what changed.

A label like `DATA_INCOMPLETE` is more useful than "no approval" when the collector is lagging. A missing event in an unclosed window does not mean that step never occurred.

### 8.4. Deduplicating at the right layer

There are three distinct concepts:

1. Same `eventId` redelivered: transport duplicate.
2. Two different `eventId` values describing the same `businessMutationRef`: duplicate representation or multiple sources for the same effect.
3. Two independent `businessMutationRef` values using the same single-use grant: candidate invariant violation.

Simply running `COUNT(*)` on the event stream can cause false alerts in cases 1 and 2. Simply deduplicating by account and time can merge away case 3.

## 9. Example detection rule: one grant creates multiple mutations

Suppose policy specifies that a particular grant may create only one credential mutation. The rule must count independent committed effects, not responses or the number of times a broker delivered an event.

An illustrative query on a normalized observation view:

~~~sql
SELECT
    e.tenant_ref,
    e.grant_ref,
    COUNT(DISTINCT e.business_mutation_ref) AS mutation_count
FROM credential_commit_events e
JOIN grant_policy_snapshot p
  ON p.tenant_ref = e.tenant_ref
 AND p.grant_ref = e.grant_ref
WHERE e.outcome = 'COMMITTED'
  AND p.max_credential_mutations = 1
  AND e.business_mutation_ref IS NOT NULL
  AND e.occurred_at >= :window_start
  AND e.occurred_at < :window_end
GROUP BY e.tenant_ref, e.grant_ref
HAVING COUNT(DISTINCT e.business_mutation_ref) > 1;
~~~

View and table names are hypothetical. `grant_policy_snapshot` must be unique per `tenant + grant` and reflect the grant's contract, rather than taking a hardcoded value from detector guesswork.

The query window must cover mutations that could belong to the same grant lifecycle, accounting for late data. Running disjoint windows without retaining state can miss cases where the first mutation falls at the end of the prior window and the second at the start of the next window.

A result must be reconciled with the credential authority: are the two `businessMutationRef` values truly two effects, or just an ID-generation bug during event replay? Once confirmed, the finding can pinpoint the exact grant, affected account, and two mutations.

### 9.1. Java example for aggregating independent effects

The snippet uses Java 17 or higher and the standard library. The input is a finite set of events whose sources have been verified, commits confirmed, and enriched with the fact that the grant allows only one mutation. This is illustrative batch processing, not a complete stream processor.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class DuplicateRecoveryMutationDetector {

    public record GrantKey(String tenantRef, String grantRef) {
        public GrantKey {
            requireText(tenantRef, "tenantRef");
            requireText(grantRef, "grantRef");
        }
    }

    public record CommittedMutation(
            GrantKey grant,
            String businessMutationRef) {
        public CommittedMutation {
            if (grant == null) {
                throw new IllegalArgumentException("grant is required");
            }
            requireText(businessMutationRef, "businessMutationRef");
        }
    }

    public record Finding(
            GrantKey grant,
            Set<String> mutationRefs) {
    }

    public static List<Finding> detect(
            List<CommittedMutation> committedMutations) {

        Map<GrantKey, Set<String>> mutationsByGrant = new HashMap<>();

        for (CommittedMutation mutation : committedMutations) {
            if (mutation == null) {
                throw new IllegalArgumentException(
                        "null mutation must be quarantined");
            }

            mutationsByGrant
                    .computeIfAbsent(
                            mutation.grant(), ignored -> new HashSet<>())
                    .add(mutation.businessMutationRef());
        }

        return mutationsByGrant.entrySet().stream()
                .filter(entry -> entry.getValue().size() > 1)
                .map(entry -> new Finding(
                        entry.getKey(),
                        Set.copyOf(entry.getValue())))
                .toList();
    }

    private static void requireText(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " is required");
        }
    }
}
~~~

With data:

~~~text
tenant-a, grant-a, mutation-1
tenant-a, grant-a, mutation-1
tenant-a, grant-a, mutation-2
tenant-b, grant-a, mutation-3
~~~

The detector produces one finding for `tenant-a/grant-a` with `mutation-1` and `mutation-2`. The duplicate `mutation-1` is not counted as a second effect; `tenant-b/grant-a` is a separate scope in this ID model.

In a real system, lifecycle conditions, policy, account binding, state management, late data, memory bounds, and finding deduplication must be added. If grant cardinality is unknown, do not feed events into a single-use rule and automatically conclude a violation.

This snippet does not verify tokens, detect all forms of account takeover, or perform containment. It only illustrates an explainable counting operation.

## 10. Example behavioral rule: changing recovery path then replacing factor

A behavioral rule may watch for the following sequence on the same `tenant + account`:

~~~text
A: RECOVERY_CHANNEL_CHANGED_COMMITTED
B: RECOVERY_COMPLETED_COMMITTED
C: FACTOR_REPLACEMENT_COMMITTED
D: SENSITIVE_ACTION_AUTHORIZED

Illustrative conditions:
  A occurs before B within a policy-configured window.
  B involves the address or evidence just changed in A.
  C has a reliable transaction or session link to B.
  D has a session link to the outcome of B/C, if data permits.
~~~

If the product does not yet emit `RECOVERY_COMPLETED_COMMITTED`, the outcome can be inferred from mutations and authority state, but the inference method must be clearly documented. Do not fabricate a "completed" event solely from an HTTP status.

Cases where C occurs in another linked transaction must also be retained. Requiring all events to share the same `transactionRef` could cause the detector to miss someone changing an email in one request and opening recovery in another.

### 10.1. When is priority higher?

Priority increases if one or more independent facts are present:

- The new channel was changed by a session that is suspected or confirmed compromised.
- A support actor lacked appropriate permissions yet produced an effective decision.
- The deleted factor was the account owner's last secure method according to verified data.
- There is a dispute from the account owner verified via a still-trusted independent channel.
- Post-recovery sensitive actions occur that are inconsistent with permissions or step-up conditions.
- A scope, purpose, or lifecycle invariant was violated within that same sequence.

Do not claim independence merely because data comes from two tables. Two tables might be populated from the same unverified client request.

### 10.2. When is there a legitimate explanation?

A user changing email after switching jobs, losing a phone, recovering, and enrolling a new device can produce a similar sequence. Support staff might also be executing an approved migration campaign.

Such explanations require evidence and scope, not just an indefinite allowlist. A legitimate campaign may help adjust priority, but must not mask a clear violation such as wrong-tenant usage or a cancelled grant still taking effect.

### 10.3. Findings must state their limitations

An appropriate description:

~~~text
Detected:
  Account A in tenant T1 changed recovery channel,
  completed recovery, and replaced a factor within the same observed sequence.

Evidence:
  Three committed mutations, linked grant and transaction.
  Post-recovery session lacks reliable continuity.

Unknown:
  Whether the actor is the account owner.
  Whether the old email channel remains safe to contact.

Suggested triage:
  Cross-check evidence authorizing channel change and factor replacement,
  inspect linked sessions, and verify account owner feedback.
~~~

This description is more useful than an unqualified "high risk" label because responders know what facts are established and what the next check will resolve.

## 11. End-to-end scenario: a suspected takeover sequence

The timestamps below are synthetic data in UTC, not a real incident:

| Time | Observed facts | Assessment at that time |
|---|---|---|
| 10:00 | Recovery address of A is changed by an existing session | Control change requiring monitoring |
| 10:04 | Evidence from the newly added channel is accepted for a new case | Check whether policy permits the new channel for this branch |
| 10:06 | Password mutation committed | Recovery had a real effect; actor legitimacy unknown |
| 10:08 | New factor enrolled and an old factor deleted | Impact increases; potential control path replacement |
| 10:09 | Post-recovery session creates an API key | Review permissions and session linkage |
| 10:12 | Dispute verified using a still-trusted independent credential | Increases confidence of unauthorized recovery; open investigation per policy |

At 10:09, the detector can emit a behavioral finding with appropriate priority. It does not need to wait for a series of failures or high traffic to detect this.

At 10:12, the verified dispute provides new evidence. Investigators still need to determine which session changed the channel, which evidence authorized the factor replacement, whether the API key belongs to the same actor, and what privileges remain.

If the 10:00 event reaches the collector at 10:11, the finding can be updated when that event arrives. The system must preserve the distinction between "no prior channel change observed" and "verified no channel change occurred."

### 11.1. What must not be inferred?

Do not infer that the old recovery address is definitely still safe. It might have been changed because it was compromised or access was lost. Do not infer that every new credential is malicious without inspecting the authorization process.

Do not infer that the API key was used to exfiltrate data merely because it was created. Assessing that impact requires key usage events and accessed resources.

Do not infer that resetting the password once more suffices to eliminate remaining privileges. Sessions, factors, recovery grants, and related credentials must be inspected according to the investigation scope.

## 12. Triage: from finding to testable hypotheses

### 12.1. The first five questions

1. Did any change actually commit, or were there only requests?
2. Which evidence and policy authorized that change?
3. Do actor, account, tenant, transaction, and grant match?
4. Where were new privileges used, and do old privileges still work?
5. Which data is missing or insufficiently reliable to conclude?

Triage should start from a trustworthy mutation or authorization decision, then trace backward to evidence and forward to sessions. Starting solely from an IP can lead to conflating multiple people and missing source-switching chains.

### 12.2. Separating impact, confidence, and scope

These three dimensions are not synonymous:

- Impact: password change, factor change, long-lived credential creation, or sensitive privilege usage.
- Confidence: data source, confirmed invariants, independent evidence, verified feedback.
- Scope: one transaction, one account, one tenant, or many accounts sharing a faulty component.

An event can have high impact yet low confidence. A confirmed invariant violation might not yet show any account being abused, but still needs priority because it indicates a broken control path.

If many findings point to the same newly deployed service version, provider, or policy, check for a systemic incident rather than creating thousands of unlinked individual tickets. Preserve both incident-level aggregation and per-account evidence.

### 12.3. Minimum handoff dossier

~~~yaml
findingId: recovery-finding-example
rule:
  id: RECOVERY_CONTROL_CHANGE_CHAIN
  version: 3
scope:
  tenantRef: synthetic-tenant-a
  accountRef: synthetic-account-a
classification:
  suspectedCause: UNKNOWN
  confidence: NEEDS_CORROBORATION
  impact: CREDENTIAL_AND_FACTOR_CONTROL_CHANGED
evidence:
  - channel-change-mutation-reference
  - password-mutation-reference
  - factor-mutation-reference
  - linked-session-reference
unknowns:
  - whether-original-session-was-compromised
  - whether-established-contact-channel-remains-safe
dataQuality:
  sourceCoverage: PARTIAL
  lateEventsPossible: true
nextChecks:
  - verify-policy-and-evidence-binding
  - inspect-linked-session-and-api-key-activity
  - validate-user-dispute-through-independent-evidence
~~~

This is a sample detection dossier. In a real system, classification values should belong to a taxonomy agreed upon by operations. Do not use the same `severity` field to represent both harm level and certainty.

### 12.4. Handing off for containment without losing evidence

The detector should identify relevant grants, credentials, and sessions along with the confidence of each link. Response policy determines which actions are automated and which require human handling.

Actions that may be considered in an approved playbook include restricting only the suspected transaction, requiring additional evidence, revoking relevant privileges, or re-verifying the account owner. Do not lock an entire account simply because an outsider sent many reset requests; that easily generated signal can be weaponized to cause denial of service.

Before and after an action, preserve references to durable data and appropriate execution outcomes. For example, "revoke requested" differs from "resource blocked the linked session." Response actions should also emit events so detection can track effectiveness and remaining privileges.

[NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) situates incident response within cybersecurity risk management, aiming to improve detection, response, and recovery. The finding templates and triage steps in this lesson are design proposals for recovery, not mandatory forms from the NIST publication.

## 13. Measuring detection quality

### 13.1. Measuring time at the right points

Intervals can be separated:

~~~text
Source latency:
  ingestedAt - occurredAt

Processing latency:
  findingCreatedAt - time all required evidence was received

Response latency:
  triageStartedAt - findingCreatedAt

Time to take effect:
  containmentEffectiveAt - containmentRequestedAt
~~~

Subtractions involving clocks from different sources are only meaningful when clock skew and synchronization quality are known. If the actual start time of a compromise is unknown, do not label a figure measured merely from the first event seen by the detector as "time to detect from compromise."

Use distributions by incident group rather than averages alone. A few very late events may be the most dangerous part yet be hidden by an average.

### 13.2. Precision and recall need appropriate ground truth

Precision on triaged findings can be described as:

~~~text
Number of findings confirmed true in the evaluated set
------------------------------------------------------
Total number of evaluated findings in that set
~~~

"True" must be defined as abuse, invariant violation, or confirmed compromise. A true finding of a policy violation is not necessarily an account takeover.

Samples consisting only of findings investigators chose to inspect can be biased. Inconclusive findings must be reported separately; do not treat them as true or false just to make ratios look better.

Recall requires knowing which situations should have been detected. In real systems, many incidents may remain unknown, so global recall usually cannot be measured directly. It can be measured on labeled synthetic scenario sets and confirmed incidents, while stating the limitations of those sets.

### 13.3. Coverage and data quality

Other useful metrics:

| Metric | Helps answer |
|---|---|
| Ratio of mutations with corresponding events per authority | Are committed effects being missed? |
| Ratio of events missing required tenant/account/transaction | Can rules correlate to the right scope? |
| Collector lag and schema-rejected event count | Are there blind spots or schema changes? |
| Duplicate finding count on the same mutation or incident | Are responders being flooded with alerts? |
| Ratio of cases with sufficient evidence to conclude | Are events useful for investigation? |
| Number of responses disrupting legitimate recovery | Is detector usage causing loss of access? |
| Ratio of labeled scenarios detected | What is the coverage of modeled threat paths? |

A sharp drop in alert volume might reflect better rules, or it might mean the event source stopped. Always review detection metrics alongside data quality and coverage.

## 14. Verifying the detector with controlled scenarios

### 14.1. Synthetic data matrix

| Scenario | Key input | Expected outcome |
|---|---|---|
| User legitimately changes phone | Independent evidence meets policy, factor replaced in right scope | Do not conclude compromise; appropriate events and assessments may still exist |
| Many requests sent without mutation | High request rate, evidence rejected | Classify as abuse; do not report recovery succeeded |
| Broker delivers same event multiple times | Same `mutationRef` | Do not increase independent effect count |
| Two different `eventId` values for same mutation | Valid events with same `businessMutationRef` | Do not report two mutations |
| One single-use grant creates two mutations | Two independent committed `mutationRef` values | Violation finding after cardinality reconciliation |
| Mutations at end and start of consecutive windows | Same grant, boundary-adjacent data | Not missed due to window splitting |
| Approval arrives late at collector | Authority order proves valid approval before commit | Do not conclude skipped step purely from ingestion order |
| Wrong-tenant grant still produces mutation | Authority binding mismatches target | Scope mismatch finding with clear evidence |
| Channel-change–recovery–factor sequence | Linked changes, no owner confirmation yet | Suspicion finding; do not auto-label as verified |
| Independently verified dispute | Dispute linked to suspicious transaction | Update confidence level and triage dossier |
| One event source disconnected | Telemetry gap evidenced by monitor | Coverage alert; do not report "no incidents" |
| Accounts with same ID in two tenants | Events belonging to two different scopes | Do not merge into one account or grant |

For rules with automated responses, test policy decisions and action effectiveness separately. The detector producing a finding does not prove the session was revoked or the suspected credential was invalidated.

### 14.2. Shadow mode and historical replay

Before using a new rule to trigger responses, it can be run in finding-only mode on authorized data. Compare against investigation records, synthetic scenarios, and legitimate recovery behavior.

Replaying historical data must preserve the policy information effective at that time. Judging all old grants using current policy can cause the detector to emit false violations.

Also distinguish event-time replay from receiving old events again in production. A recomputed finding must not accidentally re-trigger containment actions for an already closed incident.

### 14.3. Testing parsers, deduplication, and display paths

Beyond rule logic, create test cases for:

- Events missing required fields or with unsupported schema versions.
- Null references, invalid tenants, and unverified sources.
- Very late events, out-of-range timestamps, or skewed clocks.
- Client-supplied content containing control characters.
- Recomputing the same finding after a worker restart.
- A support actor or "trusted" service performing out-of-authority operations.

Malformed data needs a clear quarantine path or quality status; do not silently drop it and report the detector as fully operational. This mechanism also needs resource limits so malformed data cannot paralyze the pipeline.

### 14.4. Mutation testing for rules

One way to check sensitivity is to deliberately alter synthetic data:

- Remove `tenant` from the grouping key to see if tests catch improper merging.
- Change `COUNT DISTINCT` mutations to `COUNT` events to see if duplicates cause false alerts.
- Remove policy cardinality to see if legitimate multi-effect grants are misreported.
- Inspect only the current window to see if boundary cases are missed.
- Remove missing-data labels to see if the system over-concludes.

These modifications are strictly for testing in controlled environments. They help prove the suite protects the detector's key assumptions.

## 15. Design mistakes to avoid

### 15.1. Detecting only failures

Someone holding exposed evidence can succeed on the first try. Monitor mutations, factors, recovery channels, and post-success sessions rather than counting only wrong codes.

### 15.2. Equating HTTP success with business success

An initiation API may return the same public response whether an account exists or not. Only authority events or durable state reveal whether an actual grant or mutation occurred.

### 15.3. Treating unfamiliar context as conclusive

Users who lost their device often use a new device, a new network, and may be in a different location. These are precisely the users recovery must serve. Unfamiliar context is only one part of the argument.

### 15.4. Treating absent logs as absent actions

Missing logs can result from pipeline issues, sampling, schema errors, or uninstrumented sources. Concluding that a mandatory step was skipped requires complete data sources and conditions.

For critical security events, sampling strategies must match detection goals. If mutations are only partially sampled, received event counts cannot be used as a definitive total impact.

### 15.5. Letting exceptions mask every violation

An allowlist for corporate IPs or support accounts should not bypass scope, purpose, and cardinality checks. Internal sessions can also be compromised or misused.

### 15.6. Using alerts to automatically trigger more recoveries

Do not send bulk new reset links merely because an easily triggered signal fires. That can harass users, increase outstanding privileges, or complicate investigation. Responses must fit policy and rely on evidence strong enough for the chosen action.

## 16. Practice exercises

### Exercise 1: Two events or two changes?

The collector receives three different `eventId` values with the same tenant, grant, and `businessMutationRef`. The current rule alerts that the grant was used three times.

Identify the missing information and fix the oracle.

Answer hint: different `eventId` values do not prove three effects. Cross-check `businessMutationRef` against the authority, verify the grant's cardinality, and count independent mutations. Transport retries or multiple representations of the same mutation must not be counted as new consumptions.

### Exercise 2: Late approval

A factor change event arrives at 11:00, and an approval event arrives at 11:03. Authority timestamps and versions prove the approval took effect before the factor change.

What should the rule "no approval seen when factor change event received" conclude?

Answer hint: while data is missing, emit a qualified assessment or wait per late-data policy; when evidence arrives, update the finding with the reason. Do not use ingestion order to assert that the approval step was bypassed.

### Exercise 3: New network after losing a phone

A user loses their phone, uses a new laptop to recover with previously issued independent evidence, and enrolls a new factor. No invariant is broken.

Explain why the rule "new device + recovery = compromise" is low quality.

Answer hint: new context matches the exact recovery use case. One must examine evidence conditions, transaction links, subsequent effects, and independent facts. Context-only rules can disrupt legitimate users while still missing actors using a familiar session or device.

### Exercise 4: No alerts for one hour

The dashboard shows zero findings. Meanwhile, the credential service reports mutations, but the collector is receiving no events from that service.

Describe the appropriate conclusion.

Answer hint: there is a telemetry blind spot; insufficient data to conclude there is no recovery compromise. Address data quality, reconcile against the authority source, and consider replaying the missing segment per procedure.

### Exercise 5: Single-use grant, two windows

The first mutation falls one second before a window boundary; the second mutation falls one second after the boundary. Both mutations use the same single-use grant, yet two disjoint queries each see only one mutation.

Propose how to avoid missing this.

Answer hint: retain per-grant state for the full lifecycle and allowed latency, or use overlapping queries with finding deduplication and authority data reconciliation. Do not merely enlarge the window arbitrarily if segments remain completely disjoint.

## 17. Conditions for an alert to have investigative value

A good finding states what committed, which evidence is involved, which rule and policy applied, which scope was affected, and which data is missing. It lets responders verify the conclusion rather than just trusting a risk score.

Recovery compromise detection is strongest when the system both enforces invariants on the authorization path and observes sequences before and after recovery. Definite violations must be distinguished from suspicious sequences; both require properly scoped data, accurate deduplication and timing, and a triage path that does not unexpectedly lock out legitimate users.

## References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): application log design, event context, data to avoid logging, and pipeline protection.
- [OWASP Forgot Password Cheat Sheet — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise): reviewing sessions, factors, and recovery information when account compromise is suspected.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): risk management context for incident detection, response, and recovery.
