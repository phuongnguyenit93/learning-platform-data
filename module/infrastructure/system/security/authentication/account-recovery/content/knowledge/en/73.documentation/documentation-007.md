# Recovery change log — Account recovery flow change history

## 1. What does a recovery change log record?

A **Recovery change log** is a structured history of changes affecting how the system recovers accounts. A good change entry states old behavior, new behavior, rationale, applicable scope, effective timing, handling of in-flight requests, and deployment verification evidence.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, tracked items include recovery for lost passwords, MFA, passkeys, or authentication devices. Changes may originate from source code, policies, configurations, feature flags, verification providers, or support workflows. Therefore, an application commit list alone cannot explain real behavior.

For example, a team reduces password-reset link lifetime from 15 minutes to 10 minutes. A note saying `"improve recovery security"` fails to answer:

- Do links issued prior to the change remain usable under the old lifetime?
- Does the new config apply across all regions or only a test cohort?
- If a user finished verification yet has not changed their password, must they start over?
- If the application rolls back, do consumed or revoked links become active again?
- Which version does support rely on when explaining a specific case?

The recovery change log answers these questions with verifiable facts. It documents **changes to protective mechanisms**, not a vault holding authentication secrets or individual user verification dossiers.

After this lesson, learners will be able to design an informative change log entry, link changes to policy versions, describe compatibility for in-flight requests, and use change history during incident investigations.

All identifiers, timestamps, metrics, versions, and config values in the examples below are hypothetical data for learning purposes. Illustrative durations and thresholds are not standard values for every system.

## 2. Distinguish change logs from related documents

Many systems already have release notes and audit logs yet still fail to reconstruct recovery changes. Usually this happens because each document answers a different question.

| Document or data source | Primary question | Recovery example | Limitations |
| --- | --- | --- | --- |
| Git history | Which source code changed? | Edited token expiration check function | Does not reflect active config in production |
| ADR or design decision | Why was this option chosen? | Why lost-MFA flow separated from password reset | Does not prove the option took effect |
| Recovery change log | How did recovery behavior change and in which scope? | New revision changes TTL and transition rules | Requires cross-checking with deployment evidence |
| Deployment/configuration event | Which component actually activated and when? | Config revision enabled in region A | Does not replace decision and impact explanations |
| Recovery audit event | Which decision governed one specific request? | Request rejected because recovery epoch was revoked | Does not replace system-wide change history |
| Runbook | What must operators do? | Halt token issuance during provider outage | Describes current ops, does not retain every past version |
| User release notes | What do users need to know or do? | Sign in again after successful recovery | Must omit internal details unhelpful to users |

A useful traceability chain is:

```text
Change ID
  -> design decision
  -> code artifacts + config artifacts
  -> test results
  -> scoped activation events
  -> policy version in recovery audit events
```

These links support traversing in both directions. From a change, operations can find affected requests. From an anomalous request, investigators can identify the governing policy and changes that influenced it.

A document stating `"deployed"` does not prove production enforces that policy. Deployment events, observable configurations, or equivalent evidence from execution systems are required. Conversely, deploying a binary does not prove a feature flag inside that binary was enabled.

## 3. Which changes must be recorded?

A practical criterion is: **could the change alter recovery eligibility, risk level, user experience, or decision explainability?** If yes, create a change log entry or link it to a managed change.

### 3.1. Token and recovery code changes

This group includes lifetimes, issuance mechanisms, verification storage, single-use conditions, account and tenant bindings, revocation conditions, re-issuance rules, formats, and parser versions.

Changing from token format A to B must specify which components issue B, which still accept A, and when acceptance of A ends. One cannot simply write `"support new tokens"` while ignoring old links sitting in user inboxes.

Foundational principles such as sufficiently unpredictable tokens, appropriate lifetimes, and invalidation upon use appear in [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). A product's change log must specify which concrete change affected how those principles are enforced.

### 3.2. Evidence and verification-level changes

Examples include changing evidence required for lost MFA, triggers routing to manual verification, rules for using registered devices, or authenticator re-enrollment flows.

For passkeys, state accurately that the system changes how account ownership is proven and a new authenticator is enrolled. Never describe account recovery as retrieving a passkey private key from the server. Credential sync or recovery at a passkey provider is a separate mechanism that must be distinguished from the service's workflow.

If a change permits a weaker method when a stronger provider fails, that alters the verification path. It must be reviewed as a security change even if the original goal was purely reducing operational errors.

### 3.3. Anti-abuse control changes

Review changes to request limits, resends, failed-attempt caps, anti-automation, risk signals, and behavior when control services fail to respond.

Internal records need enough detail for operations and testing. Public notices usually only state user impact, how to proceed upon hitting limits, and support channels. Never default to publishing all detection thresholds or signals merely because they appear in internal change logs.

### 3.4. Post-recovery consequence changes

Password resets, MFA changes, or enrolling new authenticators can impact sessions, refresh tokens, trusted devices, and pending recovery requests. The change log must clearly list which states are revoked, preserved, or require extra verification.

`"Sign out everywhere"` is overly broad if the real implementation only revokes refresh tokens while access tokens stay valid until expiry. Documentation must accurately describe the implemented session model and revocation effectiveness limits.

### 3.5. Experience and support changes

Changes to notifications, copy, waiting screens, lifetime displays, accessibility, or support scripts can also alter recovery completion ability.

For example, a UI showing `"link expires in 15 minutes"` while backend already enforces 10 minutes is a discrepancy that must be logged and fixed. Changes solely inside email templates can also break links or mislead users about verification requirements.

## 4. Structure of an auditable change log entry

Organizations need not use identical schemas. However, entries should cover the following categories.

| Category | Expected content | Common mistakes |
| --- | --- | --- |
| Identity | Stable Change ID, record version, owner | Using non-unique release names |
| Rationale | Problem, objective, risk being reduced | `"Harden security"` without concrete behavior |
| Behavior | Before/after, affected recovery methods | Listing only source file paths |
| Scope | Environment, regions, cohorts, tenant policies | Writing `"production"` when only partially enabled |
| Timing | Planned time, actual activation time | Using doc edit date as effective date |
| Compatibility | New requests, old tokens, in-flight requests, old clients | Implicitly assuming all objects follow new policy |
| Versions | App, config, policy, templates, or provider mappings | Using one version number for every component |
| Verification | Test runs, deployment events, post-deploy observations | Listing only approver names |
| Rollback | Trigger conditions, allowed actions, limits | Assuming rollback restores revoked states |
| Communications | Runbooks, support, user notices | Backend changes while guides stay outdated |
| Data protection | Access classification, redacted fields | Attaching real tokens or identity scans |

Owners should be accountable roles or teams maintaining the change. Approver identities may live inside an access-controlled change-management system rather than copying names and contact info across every doc.

### Example approved change record

The example below shows an approved record, without asserting it has already activated. Fields and conventions are illustrative lesson designs.

```yaml
schema_version: 1
change_id: REC-CHANGE-0042
record_revision: 1
record_kind: APPROVED_CHANGE
title: Reduce TTL for new password reset links
owner_team: identity-platform
service: SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY
decision_ref: ADR-REC-0042

scope:
  environment: production
  regions:
    - region-a
  cohort_definition_ref: COHORT-RESET-0042
  recovery_methods:
    - PASSWORD_RESET_EMAIL

reason:
  problem: Link validity window exceeds risk target
  goal: Shorten usable window for new links

versions:
  policy_before: recovery-policy-r17
  policy_after: recovery-policy-r18
  config_before: recovery-config-r51
  config_after: recovery-config-r52
  application_release: identity-service-7.4.0
  artifact_manifest_ref: ARTIFACT-REC-0042

behavior:
  token_ttl_before_seconds: 900
  token_ttl_after_seconds: 600
  effective_boundary: SERVER_SELECTED_POLICY_AT_ISSUANCE
  existing_tokens: KEEP_PERSISTED_EXPIRY_UNLESS_REVOKED
  existing_requests: KEEP_PINNED_POLICY_WITH_CURRENT_REVOCATION_CHECKS
  single_use_enforcement: UNCHANGED_ATOMIC_CONSUMPTION

activation_plan:
  not_before: '2030-04-09T14:00:00Z'
  deployment_plan_ref: DEPLOY-PLAN-0042
  activation_evidence_required: true

verification:
  test_run_ref: TEST-RUN-0042
  required_cases:
    - TOKEN_ISSUED_BEFORE_BOUNDARY
    - TOKEN_ISSUED_AFTER_BOUNDARY
    - CONCURRENT_REDEMPTION
    - REVOKED_TOKEN_AFTER_APPLICATION_ROLLBACK

rollback:
  procedure_ref: RUNBOOK-ROLLBACK-0042
  target_config: recovery-config-r51
  restore_consumed_tokens: false
  restore_revoked_tokens: false
  extend_existing_token_expiry: false

communications:
  support_runbook_revision: support-recovery-r12
  email_template_revision: reset-email-r08
  public_notice_ref: NOTICE-REC-0042

approval_ref: APPROVAL-REC-0042
approved_at: '2030-04-09T12:30:00Z'
```

IDs such as `ADR-REC-0042` and `TEST-RUN-0042` are hypothetical references, not claims of real existing evidence. In real systems, references must resolve to appropriately access-controlled, versioned artifacts with explicit retention policies.

`not_before` indicates the earliest planned activation time. Actual effective timestamps must come from per-scope activation events. If deployment is delayed, never back-edit `not_before` to make plans and reality appear identical.

## 5. Separate application, policy, and configuration versions

One binary can serve multiple policy revisions simultaneously. One config edit can enable behavior sitting dormant in a binary for weeks. Hence, never rely solely on `application_release` to deduce recovery rules.

Distinguish these identifiers:

- **Application release:** executing source-code version.
- **Policy revision:** business and security semantics of recovery decisions.
- **Configuration revision:** concrete config value set and config source.
- **Token format version:** token structure and decoding rules, if any.
- **Message/template revision:** version of user-facing communications.
- **Rollout revision:** cohort definitions and policy distribution states.

For example, `identity-service-7.4.0` supports both `recovery-policy-r17` and `r18`, yet only region A issues new tokens under `r18`. A ticket in region B cannot be explained by the new rules merely because developers shipped binary 7.4.0.

Do not infer `"more secure"` by comparing revision numbers. Revision `r19` might swap providers or adjust copy without raising verification strength. Two policies may also differ across dimensions: shorter token lifetimes paired with lighter evidence requirements. Neither `max(version)` nor `"pick latest policy"` suffices to determine which policy governed an older request.

If an organization uses Semantic Versioning for APIs, that does not define how recovery policies are versioned. Separately define what counts as compatible changes, changes needing re-verification, and changes requiring old requests to terminate.

## 6. Effective timing and in-flight requests

This is the most critical section when change logs are used to explain real cases. Recovery spans multiple steps and can traverse multiple devices, regions, or services.

### 6.1. Distinct timestamps

Never collapse these milestones into a single `date` field:

| Milestone | Meaning |
| --- | --- |
| `authored_at` | Record created |
| `approved_at` | Change scope approved |
| `scheduled_at` | Planned execution time |
| `activated_at` | Executing system activated within specific scope |
| `observed_at` | Observing system received evidence |
| `superseded_at` | Another change replaced this behavior |
| `rolled_back_at` | Rollback behavior applied within specific scope |

Timestamps should carry explicit timezones, such as UTC with a `Z` suffix; UIs can convert to local time for display. Across distributed systems, clocks may skew and events may arrive late. Beyond timestamps, record event IDs, applied revisions, and causal or authoritative sequence numbers where relevant.

Never use the time a client rendered a page to pick a policy. Backend state and enforcement-point policy selection govern behavior.

### 6.2. TTL boundary example

Assume region A activates `recovery-policy-r18` at `14:00:00Z`:

| Token | Issued at | Stored policy | Stored expiry | Example behavior |
| --- | --- | --- | --- | --- |
| A | `13:55:00Z` | r17 | `14:10:00Z` | Keeps stored expiry; still checks usage and revocation |
| B | `14:01:00Z` | r18 | `14:11:00Z` | Uses new 10-minute TTL |

Do not recalculate token A's expiry to `14:05:00Z` merely because active config is 10 minutes, unless the change explicitly approved doing so. If risk requires shortening old tokens' validity, document the extra invalidation/restriction mechanism, scope, and corresponding notice.

Likewise, never extend token B's expiry to `14:16:00Z` upon rolling config back to 15 minutes. Expiry granted to a specific token needs stable semantics per design rather than fluctuating unpredictably with live config at every check.

### 6.3. Bounded policy pinning

One approach persists `policyRevision` on the recovery request along with issuance-time values such as `expiresAt`. In-flight requests can thus proceed under committed rules.

However, `"policy pinning"` never means ignoring current security state. Checks such as locked accounts, consumed tokens, revoked recovery epochs, compromised authenticators, or emergency halts must still execute as designed.

Completion-time decisions can be framed as:

```text
Completion decision
  = request conditions under pinned policy
  + current token/request state
  + current authoritative security state
  + active emergency constraints
```

The plus signs represent conjunctions of required checks, not arithmetic risk scores. The system must clearly define which conditions override older requests rather than arbitrarily blending fields from two policies into an unapproved hybrid policy.

When a new constraint cannot safely apply to older requests, options include requiring supplemental verification, routing to manual handling, or starting over. The change log must record the chosen rule and resulting user experience.

## 7. Describe impacts per recovery method

A change log entry should not write generically `"recovery changed"` if only one method is affected. Clear categorization avoids misapplying password-reset rules to lost-MFA or passkey flows.

| Method or scenario | Details change must clarify |
| --- | --- |
| Forgot password while holding MFA | Whether password reset preserves MFA prompt at sign-in; which sessions are affected |
| Lost MFA while holding password | Supplementary evidence, waiting periods, support permissions, new MFA enrollment rules |
| Lost passkey or passkey device | How account is proven, new credential enrollment, handling of old credentials |
| Using recovery codes | Single-use rules, code-set rotation, invalidation of old code sets |
| Lost all authentication methods | Manual review conditions, post-recovery privilege limits, escalation paths |
| Suspected account compromise | Blocking scope, invalidation of suspected evidence, handling pending sessions and recoveries |

For instance, tightening verification for `"lost MFA"` does not mean everyone forgetting a password must go through support. Documentation must state routing conditions and which policy enforces them.

For sessions, enumerate by type: web app sessions, refresh tokens, identity-provider sessions, remembered devices, and admin sessions. If the product controls only a subset, that limitation must appear in impact descriptions and support guides.

## 8. Change lifecycle and deployment evidence

A simple workflow can follow these steps. State names are illustrative conventions, not mandatory platform states.

```mermaid
flowchart TD
    A[Draft change and impact] --> B[Design and compatibility review]
    B --> C[Test and prepare evidence]
    C --> D[Approve specific record]
    D --> E[Activate per scope]
    E --> F[Observe and reconcile reality]
    F --> G[Complete or expand scope]
    F --> H[Rollback or mitigating controls]
    H --> I[Record follow-up events and handle impact]
```

### 8.1. Before activation

Drafts must specify before/after behavior and preserved invariants. Approvals should bind to exact code artifacts, configs, rollout plans, and test results. If artifacts change post-approval, re-evaluate affected parts; never use an old artifact's approval to validate a new artifact.

A minor wording tweak might need only content and product owners. Changes to identity evidence, fallback paths, or support overrides require review commensurate with impact. Organizations define approval tiers rather than forcing every change through identical ceremony.

### 8.2. During activation

Each scope needs separate events or a structure representing per-scope state. If one region succeeds while another fails, never apply a global `"deployed"` label and ignore the divergence.

Example activation event:

```json
{
  "eventId": "ACTIVATION-0042-A",
  "eventType": "RECOVERY_POLICY_ACTIVATED",
  "changeId": "REC-CHANGE-0042",
  "approvedRecordRevision": 1,
  "environment": "production",
  "scopeRef": "COHORT-RESET-0042-REGION-A",
  "policyRevision": "recovery-policy-r18",
  "configRevision": "recovery-config-r52",
  "activatedAt": "2030-04-09T14:00:00Z",
  "observedAt": "2030-04-09T14:00:03Z",
  "deploymentEvidenceRef": "DEPLOY-EVENT-0042-A"
}
```

This event is also illustrative data. In operations, event emitters must hold authority to confirm activation. A self-declared webhook claiming `eventType` above is untrustworthy without source authentication and config-application verification.

### 8.3. After activation

Monitor both security and legitimate owner recoverability. Examples: completion rates, expiration rates, support escalation rates, notification delivery latency, token-consumption errors, regional behavior skew, and policy resolution failures.

Do not treat higher completion rates as proof a change is safer. It could stem from weakened controls or shifted user cohorts. Nor treat fewer tickets as proof of zero impact: users may simply abandon before contacting support.

During percentage rollouts, track how cohorts are assigned and whether assignments stay sticky across a single request. Re-bucketing at each step can cause users to receive an email under the old policy yet finalize unexpectedly under the new policy.

## 9. Recovery rollbacks do not rewind all data

Application or config rollbacks only alter execution starting from rollback time within defined scope. They do not automatically undo recovery consequences that already occurred.

Examples of already-occurred states requiring separate handling:

- Consumed or revoked tokens.
- Used recovery codes.
- Changed passwords.
- Removed old authenticators or enrolled new authenticators.
- Revoked sessions or refresh tokens.
- Dispatched notifications or data sent to providers.

Never restore consumed tokens from backups merely to `"match the prior version."` Doing so can resurrect terminated recovery authority. Likewise, never automatically restore authenticators determined compromised.

A good rollback entry answers three separate questions:

1. Post-rollback, which behavior do new requests use?
2. How are in-flight requests and already-issued evidence handled?
3. Which mutated security states require remediation, and who holds authority to execute it?

In the TTL example, a rollback might let new tokens return to 15 minutes after risk review. Tokens issued under 10 minutes keep their stored expiry, while consumed tokens remain rejected. If the original TTL reduction responded to an active threat, returning to 15 minutes might be prohibited; mitigation must instead restrict scope or pause issuance per approved runbook.

The change log must reflect the **executed rollback**, including scope, timing, and limits. Never delete the original change entry and replace it with `"no change"`, because production genuinely operated under the new behavior for a period.

## 10. Link change logs to recovery audit events

Change logs explain mechanisms; audit events show which mechanisms participated in a specific decision. Link the two via stable identifiers rather than copying entire documents into every log entry.

A hypothetical audit event:

```json
{
  "eventId": "RECOVERY-EVENT-0088",
  "eventType": "RECOVERY_COMPLETION_DENIED",
  "requestRef": "RECOVERY-REQUEST-0088",
  "scopeRef": "RECOVERY-SCOPE-A",
  "policyRevision": "recovery-policy-r18",
  "configRevision": "recovery-config-r52",
  "decisionChangeId": "REC-CHANGE-0042",
  "reasonCode": "TOKEN_EXPIRED",
  "occurredAt": "2030-04-09T14:12:00Z"
}
```

`requestRef` is a correlation ID, not a recovery token. It grants neither completion authority nor authorization overrides when looking up cases. Correlation IDs can still link to personal data and must follow system data classifications.

One decision may reflect multiple changes: request policy, emergency control revision, provider config, or tenant rules. Record the revisions actually involved and matching references; avoid flattening everything into a single `changeId` and losing root causes.

In distributed systems, events may be redelivered. Stable `eventId` values and deduplication prevent double-counting activations or decisions. Receipt order does not always equal occurrence order; when reconstructing timelines, rely on causal links and defined time sources.

### Investigating a specific case

Suppose a user reports a link expired prematurely. Appropriately authorized investigators perform:

1. Locate the request via a verified support reference without asking the user to paste the token-bearing link into a ticket.
2. Inspect `issuedAt`, `expiresAt`, pinned policy, and actual check results.
3. Determine region, cohort, and config active at issuance time.
4. Correlate activation events with the matching change log entry.
5. Check email templates and instructions delivered for that request.
6. Conclude whether this was intended policy behavior, deployment drift, messaging mismatch, or email delivery delay.

Without evidence of live versions, conclusions must mark uncertain portions. Never guess policy from the timestamp a user recalls or from a release badge on today's dashboard.

## 11. Sensitive data and history integrity

Recovery change logs are typically read by more teams than account verification dossiers. Content must therefore be designed so it never becomes a data leak path.

OWASP recommends excluding or protecting sensitive data like passwords, access tokens, session IDs, and personal data when logging. This lesson applies that minimization principle to change logs and attachments: retain only facts needed to explain changes, keeping sensitive evidence inside appropriately access-controlled systems. See [OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

### 11.1. Content excluded from change logs

Exclude real tokens, OTPs, recovery codes, passwords, session cookies, secret keys, token-bearing URLs, ID scans, or full verification transcripts from change entries. Illustrative examples should use synthetic data clearly marked hypothetical.

Hashing data does not automatically make it safe to publish. Hashes over small-domain values can be brute-forced; hashed identifiers can still correlate across sources. To verify artifact integrity, hash approved-to-store artifacts and protect those artifacts with appropriate access control.

Screenshots must be checked for URL bars, email content, QR codes, autofill values, and metadata. Blurring one line on screen does not guarantee original files or prior document revisions are scrubbed of sensitive data.

### 11.2. Append-only and corrections

Free editing may be allowed while an entry stays a draft. Once a revision is approved or cited as evidence, preserve that revision and record corrections via a new referenced revision or event.

Example:

```text
REC-CHANGE-0042 / approved revision 1
  -> ACTIVATION-0042-A
  -> CORRECTION-0042-01: corrected scope description, did not alter execution timestamp
  -> ROLLBACK-0042-A
```

Current views may aggregate event chains into readable state. However, source records must persist and clearly mark what was corrected. Never rewrite historical timestamps to erase discrepancies between plans and reality.

API-level `append-only` is insufficient if an admin account can directly mutate records and scrub all traces. Write restrictions, access audits, policy-driven immutable storage, and integrity checks strengthen trust. A self-managed hash chain likewise does not prove immutability if an editor can rewrite both chain and anchor.

### 11.3. Retention and access control

Retention periods must align with investigative needs, policy compatibility windows, organizational obligations, and data classifications. Never apply one blanket number across public docs, approval records, and personal verification evidence.

Specify who may read technical entries, who may approve, who may append events, and who may export reports. Exporting change logs or evidence bundles into external tools must preserve matching access classifications.

## 12. Java example: checking record structural quality

Automation helps detect missing fields, missing old-token plans, or missing test references. It cannot conclude a recovery policy is secure merely because YAML passes schema validation.

The Java 17 example below illustrates minimum checks before admitting an approved record. The program handles change-log metadata only; it neither issues tokens nor performs recovery.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class RecoveryChangeValidator {
    public enum ExistingRequestTreatment {
        KEEP_PINNED_POLICY_WITH_REVOCATION_CHECKS,
        REQUIRE_ADDITIONAL_VERIFICATION,
        CANCEL_AND_RESTART
    }

    public record RecoveryChange(
            String changeId,
            String ownerTeam,
            String policyBefore,
            String policyAfter,
            String scopeRef,
            Instant approvedAt,
            Instant notBefore,
            ExistingRequestTreatment existingRequestTreatment,
            String testEvidenceRef,
            String rollbackProcedureRef,
            boolean restoreConsumedTokens,
            boolean restoreRevokedTokens) {
    }

    public static List<String> validate(RecoveryChange change) {
        Objects.requireNonNull(change, "change");
        List<String> errors = new ArrayList<>();

        requireText(change.changeId(), "changeId", errors);
        requireText(change.ownerTeam(), "ownerTeam", errors);
        requireText(change.policyBefore(), "policyBefore", errors);
        requireText(change.policyAfter(), "policyAfter", errors);
        requireText(change.scopeRef(), "scopeRef", errors);
        requireText(change.testEvidenceRef(), "testEvidenceRef", errors);
        requireText(change.rollbackProcedureRef(), "rollbackProcedureRef", errors);

        if (change.approvedAt() == null) {
            errors.add("APPROVAL_TIME_REQUIRED");
        }
        if (change.notBefore() == null) {
            errors.add("ACTIVATION_PLAN_TIME_REQUIRED");
        }
        if (change.approvedAt() != null && change.notBefore() != null
                && change.approvedAt().isAfter(change.notBefore())) {
            errors.add("PLANNED_ACTIVATION_PRECEDES_APPROVAL");
        }
        if (change.existingRequestTreatment() == null) {
            errors.add("EXISTING_REQUEST_TREATMENT_REQUIRED");
        }
        if (change.restoreConsumedTokens()) {
            errors.add("CONSUMED_TOKENS_MUST_NOT_BE_RESTORED");
        }
        if (change.restoreRevokedTokens()) {
            errors.add("REVOKED_TOKENS_MUST_NOT_BE_RESTORED");
        }

        return List.copyOf(errors);
    }

    private static void requireText(
            String value, String field, List<String> errors) {
        if (value == null || value.isBlank()) {
            errors.add("MISSING_FIELD:" + field);
        }
    }

    public static void main(String[] args) {
        RecoveryChange change = new RecoveryChange(
                "REC-CHANGE-0042",
                "identity-platform",
                "recovery-policy-r17",
                "recovery-policy-r18",
                "COHORT-RESET-0042-REGION-A",
                Instant.parse("2030-04-09T12:30:00Z"),
                Instant.parse("2030-04-09T14:00:00Z"),
                ExistingRequestTreatment.KEEP_PINNED_POLICY_WITH_REVOCATION_CHECKS,
                "TEST-RUN-0042",
                "RUNBOOK-ROLLBACK-0042",
                false,
                false);

        System.out.println(validate(change)); // []
    }
}
```

This validator has intentional limitations:

- Non-empty reference strings do not prove evidence exists or tests passed.
- A populated `scopeRef` does not prove production cohort selectors use the exact scope.
- Rollback flags merely express contract intent; execution paths must be checked to ensure tokens are never resurrected.
- Valid timestamps do not prove activation occurred.
- The program does not check secrets, approval permissions, or artifact signatures.

If integrated into a real pipeline, add reference resolution, artifact verification, permission checks, and deployment event correlation. Never call `validate()` and slap on a `"security approved"` label.

Emergency flows may use distinct approval and evidence mechanisms. Those require dedicated record types and clear rules rather than backdating `approvedAt` to slip past normal-flow validators.

## 13. Verify changes with meaningful scenarios

Verification suites must target the behavior actually changing. In the TTL example, checking that config reads `600` is insufficient; observe outcomes across time boundaries and token states.

| Scenario | What must be proven |
| --- | --- |
| Token issued pre-activation | Uses stored expiry and pinned policy per transition contract |
| Token issued post-activation | Uses new policy and TTL within exact scope |
| Two requests consume same token | Only one succeeds per the system's atomic mechanism |
| Token revoked pre-rollback | Remains rejected post-rollback |
| Token consumed pre-rollback | Cannot be reused |
| New token outside rollout scope | Not accidentally governed by trial policy |
| Request starts in region A and continues in region B | Authoritative policy and state resolve consistently |
| Delayed email delivery | Instructions accurate; no silent lifetime extension |
| Audit pipeline receives duplicate or late events | No corrupt activation states or false metrics |
| Config revision missing or unreadable | Follows designed failure mode; never silently weakens verification |

A critical issue is cross-node consistency. If a token is consumed on node A yet node B still accepts stale state replicas, writing an accurate change log cannot fix that bug. Test artifacts must prove enforcement satisfies invariants, while change logs record outcomes and known limits.

For session changes, test both session types claimed revoked and actual propagation latency. For MFA or passkey changes, test verification requirements and proper authenticator enrollment rather than checking only whether a new screen appears.

## 14. Write notices tailored to each audience

One change may require multiple presentations. Retain the Change ID or internal mapping for linkage while tailoring information to each audience.

### 14.1. Internal technical summary

Example:

> REC-CHANGE-0042 reduces new password-reset token TTL from 900 to 600 seconds for the designated cohort in region A. Existing tokens keep stored `expiresAt` and remain subject to revocation checks. Actual activation time is recorded in ACTIVATION-0042-A. Single-use enforcement and session policy are unchanged. Rollbacks do not restore consumed/revoked tokens or extend existing token lifetimes.

Internal versions link to rollout plans, test runs, artifacts, and runbooks. If abuse-detection conditions require restricted access, keep those details inside appropriately access-controlled evidence sources.

### 14.2. Support guidance

Example:

> Some new password-reset links now have shorter lifetimes. When handling reports, use the request reference to check issuance time and system-stored expiry. If a link expired, guide the user to create a new request per procedure. Never ask users to send tokens or full links in tickets. Never promise to extend old links.

Guidance must specify escalation paths if system records conflict with the email a user received. Support staff should not waive new policy merely because an old guide still mentions a longer lifetime.

### 14.3. User notice

Example, provided the notice matches actually activated scope:

> We have adjusted the validity window for new password-reset links. Please use your link within the timeframe stated in your email. If your link expires, you can submit a new request. Support does not need your password or recovery codes to assist with your inquiry.

If a rollout affects only one cohort, wording must not imply all users have switched. If a change requires signing in again, introduces waiting periods, or demands extra steps, explicitly state what users must do.

Avoid absolute promises like `"your account cannot be compromised"` or `"all sessions end immediately"` when the system does not guarantee them. Accurate, helpful guidance matters more than generic security slogans.

## 15. Emergency changes, corrections, and documentation drift

During an incident, operations may need to halt a recovery channel, revoke a token generation, or block a support flow. Emergency workflows should be designed beforehand with appropriate authority and minimum audit trails rather than relying on unrecorded actions.

An emergency record should include Change ID, Incident ID, authorized actor/role, real execution time, scope, active revision, invalidated objects, and observed evidence. Full assessments can be appended later per procedure, yet approval dates must never be backdated or activation history rewritten.

For example, at 16:20 operations halts reset email issuance in one region due to a domain misconfiguration. A record finalized at 16:45 must keep those two timestamps distinct. The system might still dispatch emails already queued; the change entry must state how queues and already-issued tokens were handled rather than assuming stopping the API halted all delivery paths.

If a change log is found stating `"revoked all recovery tokens"` while implementation only revoked one tenant:

1. Preserve evidence of the record and actual state at discovery time.
2. Issue a linked correction clarifying scope.
3. Assess impact for the window when documentation diverged.
4. Fix the controlling system or documentation per authorized decision.
5. Update support guides and notices if the discrepancy affected users.

Never blindly broaden production impact merely to make the system match a miswritten sentence. Documentation does not grant authority to revoke or mutate accounts.

## 16. Maintain the change log as part of the recovery system

Change logs deliver long-term value when searchable, verifiable, and reconcilable against actual behavior. A verbose entry missing identifiers, scope, and evidence remains hard to use during incidents.

A maintenance workflow may include:

- When proposing a change: create the entry, define before/after behavior and existing-object handling.
- When testing: attach results by artifact and real transition scenarios.
- When approving: lock the approved revision and permitted activation scope.
- When deploying: append per-scope activation events and active revisions.
- When observing: record outcomes, discrepancies, rollbacks, or rollout expansion decisions.
- When superseding: link the next change, preserve history, and apply retention policy.

Periodic checks can catch drift signals: policy live in production without a change record; change record claiming active without evidence; outdated runbooks and templates; inaccessible evidence links; or inability to reconstruct the governing policy for a recovery request within investigative windows.

When prioritizing, start from three directly actionable questions: **which behavior changed, which users/requests are affected, and which evidence confirms effective timing?** Then add compatibility, rollback, and communication details proportional to change impact. That forms the foundation enabling change history to support secure, explainable account recovery.
