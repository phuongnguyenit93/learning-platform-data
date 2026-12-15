# Conditional Auto-Approval

## 1. What Problem Does Auto-Approval Solve in PAM?

Conditional auto-approval is the system automatically approving a privileged access request when it satisfies a policy pre-authorized by accountable parties. The system evaluates each request against identity, resources, privileges, purpose, time, and relevant conditions.

In Privileged Access Management (PAM), this fits recurring work with clear scope verifiable via trustworthy data. It reduces human approval wait times for standardized requests while saving human reviewers' attention for risky or exception requests.

After this lesson, learners can:

- Choose appropriate candidates for auto-approval and identify cases needing extra review.
- Write conditions grounded in sourced data, time limits, and clear accountability.
- Distinguish the approval decision from provisioning and privilege use.
- Design handling for missing conditions, integration failures, policy conflicts, and post-decision changes.
- Test scope, time bounds, revocation, and evidence for auto-approval flows.

Examples below illustrate design concepts, not configuration loadable directly into a PAM product. Figures like 15 minutes or two resources must be adjusted to organizational work and risk.

## 2. Scenario: Standardized Work Waiting for Human Approval

The operations team routinely needs to read filtered diagnostic data on two instances in staging. The on-call engineer is already assigned via the work system, uses a managed device, and needs read access for roughly 15 minutes.

Waiting every time for a human approver to inspect the same conditions can build queues without adding much value. This case can be auto-approved if conditions are verified and actual privileges are sufficiently narrow.

However, reading full production logs, opening an admin shell, or retrieving a shared credential are different scopes. Never infer those are auto-approvable merely because the requester belongs to the same team or wrote "diagnostics" as the reason.

The core principle is: **an auto-approval policy must describe controllable work and scope, not merely a trusted group of people**.

## 3. Distinguishing Four Points in the Access Lifecycle

| Point | What must be decided | Example |
|---|---|---|
| Determine eligibility | Is the subject allowed to request this privilege type? | An is on the verified on-call roster |
| Evaluate request | Does this specific request meet auto-approval criteria? | Valid ticket, two staging instances, 15 minutes |
| Grant or activate privilege | Can the exact approved scope be provisioned right now? | Create lease for diagnostic-read capability |
| Use and terminate | Does active access remain valid and expire properly? | Monitor session, revoke lease, store evidence |

An `AUTO_APPROVED` outcome belongs to the request-evaluation step. By itself, it does not prove access was provisioned, scoped accurately, or terminated on time.

In concrete products, approval, authentication, and duration requirements can be separate settings. For example, Microsoft Entra PIM configures activation approval requirements, MFA or authentication context, and duration limits. When designing, check which conditions the platform natively supports and where extra integration is needed; skipping manual approval does not mean remaining controls enforce themselves automatically. [Microsoft documentation on PIM role settings](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-how-to-change-default-settings).

## 4. Select Auto-Approval Scope Before Writing Rules

Do not start by asking "how do we auto-approve more?". Identify a work category with clear boundaries and outcomes, then examine whether conditions can be verified automatically.

| Illustrative case | Potentially suitable handling | What must be proven |
|---|---|---|
| Read filtered staging diagnostics | Candidate for auto-approval | Narrow read rights, clear data classification, managed assets |
| Restart a service per runbook | Evaluate by impact level | Bounded task, execution criteria, and outcome checks |
| Broad write access in production | Route under risk policy | Scope, impact, and corresponding approval authority |
| Retrieve shared account password | Requires credential-lifecycle review | Usage scope, copy risk, rotation, and traceability |
| Edit PAM policies or manage secrets vault | Typically needs dedicated controls | Prevent subjects from widening their own auto-grant rules |
| Emergency access during integration failure | Follow designed emergency workflow | Never turn verification failures into default auto-approval |

No "read-only" label suffices to confirm low risk. Reading credentials, customer data, or logs containing secrets can still cause severe impact. Classification must rely on effective permissions and accessible data.

If you do not yet know what actions a capability includes, cannot govern resource membership, or cannot enforce expirations, resolve those gaps before enabling auto-approval.

## 5. Condition Groups to Evaluate

### 5.1. Identity and Assignment

The subject must be authenticated and eligible to use the capability. Beyond group membership, it may be necessary to verify assignment to the relevant service, ticket, or on-call shift.

Group data needs a managed source and freshness window. If requesters can add themselves to a group used in an auto-approval condition, the rule relies on an untrustworthy attribute.

For workloads, corresponding conditions may include pipeline identity, repository, runtime environment, artifact version, and permitted tasks. Do not copy human user rules verbatim onto service accounts.

### 5.2. Resources and Capability

Use normalized resource IDs, environments, and managed capabilities. Restrictions must evaluate the entire requested resource set, not just verify that at least one resource is valid.

Capabilities need explicit permission definitions and version management. A role retaining its name while gaining write permissions must not keep receiving auto-approval meant for read access without proper review.

### 5.3. Work Basis and Business Justification

Tickets or work orders should relate to the performer, resources, and purpose. Free-text justifications explain need; keywords in prose do not replace verified basis.

Never auto-approve simply because the reason contains "incident", "urgent", or a manager's name. Strings typed by requesters are not independent proof of assignment.

### 5.4. Time Bounds and Aggregate Scope

Cap per-request duration, allowed activation windows, and concurrent active grants. Limiting only individual requests lets users accidentally or intentionally split work into many small requests to obtain broader aggregate access.

Concurrency caps, resource counts, or total time within a rolling window may be needed. Specific limits must address identified risks rather than adding arbitrary complexity.

### 5.5. Security Context and Enforceability

Device posture, authentication strength, security state, and usage evidence must meet task criteria. Never treat "no alerts returned" as "verified safe" if the signal source is failing or stale.

If policy requires using access only from compliant devices, identify enforcement at usage time. Checking the device at submission while allowing credentials to be used from anywhere is a gap that must be closed.

## 6. Trustworthiness and Freshness of Condition Data

Every decision-affecting attribute needs a clear source, semantics, and validity period.

| Attribute | Suitable design source | What must not be trusted directly |
|---|---|---|
| Requester identity | Server-verified authentication context | Client-supplied username |
| On-call assignment | On-call schedule or work management service | Form flag `on_call: true` |
| Resource environment | Asset catalog or governed tags | Requester-added `staging` tag |
| Ticket status | Integrated ticketing system | Regex checking ticket ID format only |
| Device posture | Trusted device management source | Browser-sent string `"compliant"` |
| Permissions in capability | Controlled privilege catalog | Role name containing `"read"` |
| Active lease count | Concurrency-controlled grant store | Unsynchronized local node counter |

Designs should log observation time at the source, evaluation time, and record versions or IDs. Decision timestamps must be server-controlled; never rely solely on user device clocks.

Data requires three distinct states: true, false, and undetermined. When a mandatory fact is undetermined, never coerce it to true via defaults, unbounded caches, or permissive error branches.

Caching may be needed for performance and availability, but requires TTLs and expiration rules. For instance, an expired shift record stops proving on-call status even if no newer record has arrived yet.

## 7. Example Auto-Approval Policy Contract

Suppose an organization allows auto-approving filtered diagnostic reads for the payment service in staging. A policy spec might look like:

```json
{
  "policy_id": "auto-payment-staging-diagnostics",
  "policy_version": 3,
  "request_type": "diagnostics-read",
  "subject_requirement": "verified-payment-on-call",
  "capability_id": "payment-diagnostics-read",
  "capability_version": 4,
  "resource_environment": "staging",
  "maximum_resource_count": 2,
  "maximum_duration_minutes": 15,
  "maximum_active_leases_per_subject": 1,
  "ticket_requirement": "active-and-assigned-and-resource-related",
  "authentication_requirement": "organization-approved-strong-auth",
  "device_requirement": "managed-and-compliant",
  "evidence_requirement": "durable-audit-before-grant",
  "unknown_required_fact": "pending-verification",
  "unmatched_request": "manual-review-if-eligible"
}
```

This is an illustrative contract for policy discussion, not syntax for a specific policy engine. Values like `verified-payment-on-call` must map to concrete checks backed by data sources; naming them in JSON performs no checks by itself.

The resource set must also belong to the permitted payment service scope. "At most two staging resources" is insufficient if the organization has thousands of staging hosts across unrelated services.

This policy also must not silently shrink the user's requested duration and assume they consented. If offering a narrower scope is supported, clearly display the approved scope and ensure the user knows what will activate.

## 8. Designing Unambiguous Decision Outputs

A model might use the following outcomes:

| Outcome | Meaning | Provision immediately? |
|---|---|---|
| `DENY` | Prohibited condition or invalid request | No |
| `PENDING_VERIFICATION` | Mandatory data could not be verified | No |
| `REQUIRE_STEP_UP` | Additional authentication requirement must be completed | No; re-evaluate after completion |
| `REQUIRE_REVIEW` | Eligible for routing to authorized human reviewers | No |
| `AUTO_APPROVED` | Matches all criteria of an active policy | Proceed only to checked provisioning step |

These names are design conventions. What matters is not using one vague "not auto-approved" state to conflate prohibited, missing data, and human review needed; each requires different handling.

Failing an auto-approval rule does not mean rejecting every case. Eligible requests can route to human review if policy permits. Conversely, a mandatory prohibition must not turn into a routine request that reviewers bypass without exception authority.

Policy precedence must be defined. In this article's model, mandatory prohibitions take precedence over auto-approval rules. This is a design choice that must be tested in the real engine. One documented precedence example is AWS IAM: explicit deny overrides allow in evaluated cases; never assume every PAM system shares identical semantics. [AWS documentation on policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html).

## 9. Condition Evaluation Pseudocode

The example below describes decision flow, not a complete program, and calls no provisioning APIs:

```text
function evaluate(request, verifiedContext, policy):
    require request.revision == currentStoredRevision(request.id)
    require request.state == SUBMITTED

    if malformedOrUnauthorizedRequest(request, verifiedContext):
        return DENY("invalid-request")

    if matchesMandatoryProhibition(request, verifiedContext):
        return DENY("prohibited-scope")

    if requiredFactsMissingStaleOrUnavailable(verifiedContext, policy):
        return PENDING_VERIFICATION("required-fact-unverified")

    if authenticationRequiresStepUp(verifiedContext, policy):
        return REQUIRE_STEP_UP("authentication-requirement")

    if not eligibleForRequestedCapability(request, verifiedContext):
        return DENY("not-eligible")

    if not everyRequestedResourceIsAllowed(request, verifiedContext, policy):
        return REQUIRE_REVIEW("outside-auto-approval-scope")

    if not capabilityAndDurationMatch(request, policy):
        return REQUIRE_REVIEW("capability-or-duration-needs-review")

    if not verifiedWorkAssignmentMatches(request, verifiedContext):
        return REQUIRE_REVIEW("work-assignment-mismatch")

    if cannotEnforceRequiredControls(request, verifiedContext, policy):
        return PENDING_VERIFICATION("enforcement-unavailable")

    return AUTO_APPROVED(
        requestRevision = request.revision,
        exactScope = resolvedScope(request),
        policyVersion = policy.version,
        validUntil = shortDecisionExpiry()
    )
```

`verifiedContext` is constructed by trusted components, not a renamed client object. `everyRequestedResourceIsAllowed` checks the entire normalized resource set, including tenant, environment, and service association.

This pseudocode does not yet solve lease-limit concurrency. That limit must be checked and reserved consistently at provisioning time. Two concurrent requests observing count zero must not both obtain leases if policy allows only one.

Review branches in this example are valid only when the request is eligible for human review. Implementations need separate routing rules when a request is ineligible for any flow.

## 10. From Decision to Grant: Preventing Mid-Flight Scope Drift

Between auto-approval and grant issuance, the requester might edit resources, the role might change, or the ticket might close. Bind decisions to the exact evaluated data.

A decision record may contain:

```text
decision_id
request_id + request_revision
subject_id
resolved_resource_ids
capability_id + capability_version
approved_actions_or_scope_reference
policy_id + policy_version
fact_snapshot_references
approved_duration
activation_deadline
reason_codes
```

At provisioning, verify revision, scope, capability version, and decision validity. Never let a decision for two hosts provision access to an entire host group just because a target API accepts a broader group name.

Distinguish two lifetimes: decision activation deadline and post-activation grant duration. A design might require activation within a short window, followed by up to 15 minutes of use. Calculation rules must be explicit so decisions cannot sit around indefinitely and activate under different future context.

If a request is edited in ways affecting privileges, re-evaluate the new revision. For volatile conditions like account status or security posture, specify what must be re-checked right before provisioning.

Do not pretend a snapshot freezes reality. Snapshots explain decisions; revocation events and usage-time checks may still be needed afterward.

## 11. Concurrency, Retries, and Business-Level Exactly-Once Provisioning

Automated flows frequently receive retries from clients, queues, or interrupted API connections. Designs must prevent issuing extra grants simply because the same event was processed again.

Decision IDs and idempotency keys bound to request, revision, and grant type can be used. Persist enough state so retries reconcile existing results rather than spawning uncontrolled leases.

Concurrency limits require consistent enforcement, such as transactions or atomic reservations. If external provisioning fails, handle reservation release and error states via clear recovery procedures.

If a target API times out, never assume nothing was provisioned. Reconcile via correlation IDs or read back target state before retrying. Otherwise, the system could create multiple credentials or grants while tracking only one record.

These details directly govern "one request, one privilege scope". Accurate rule conditions paired with inconsistent provisioning can still breach approved limits.

## 12. Enforcing Least Privilege, JIT, and Credential Lifecycle

Issued grants must stay within policy-approved scope. For JIT, define start time, expiration, revocation mechanism, and outcome verification. For JEA, verify only needed tasks are exposed where supported.

If using a PAM proxy, check session type, target account, access path, and timeout enforcement. If using a vault, an auto-approval decision must permit retrieving only the scoped credential object or lease—never broad vault access for a single request.

Credentials handed directly to users can be copied. Marking a request "expired" in PAM does not invalidate copies. Designs must rely on real credential mechanics: lifetimes, revocation, disabling, or appropriate rotation.

Likewise, expiring permission to open new sessions does not guarantee active sessions or background tasks halt immediately. If policy promises a usage time cap, test every supported access path. Never auto-approve under conditions the enforcement layer cannot uphold.

## 13. Integration Failures and Degraded Modes

When a mandatory source is unavailable, the primary rule is never granting based on unverified conclusions. That does not mean every failure must use the same state or wait forever.

You can define retry windows, notify the requester, escalate to human review if reviewers have valid verification means, or direct to an emergency workflow. Each branch needs explicit criteria and must never silently skip mandatory constraints.

For evidence, policy may require durable logging before provisioning. A central log store outage need not halt everything if architecture includes protected local logs or durable queues permitted by policy. Never drop failed log writes and pretend evidence was saved.

User notifications should explain next steps, such as completing step-up auth or awaiting ticket verification. Details about sensitive rules and risk detection sources should stay restricted to operational personnel.

## 14. Evidence and Decision Explainability

Each evaluation needs an identifier linking request, condition facts, decision, grant, usage session, and revocation result.

```mermaid
flowchart LR
    R[Versioned request] --> F[Verified condition facts]
    F --> P[Versioned policy]
    P --> D[Decision and reason codes]
    D --> G[Bounded scope and duration grant]
    G --> S[Session or use]
    S --> X[Expiration, revocation, and reconciliation]
```

Evidence should show which rules matched, which failed or were unverified, and which system granted access. Never log just `approved=true` without scope or basis.

Store references or minimal data needed for explanation instead of copying sensitive details into logs. Never log passwords, tokens, private keys, or vault-returned credential values. For shared accounts, retain attribution to the requesting human or workload.

Also log denials and verification holds to catch broken rules, slow data sources, or scope-probing behavior. Traceability must cover both success and failure branches.

## 15. Governing Auto-Approval Policy Changes

Anyone editing rules can alter access eligibility for many subjects, so rule-editing and input-attribute permissions must be treated as privileged. Never let someone expand their own resource list and receive auto-approval without proper change controls.

Each policy needs an owner, purpose, scope, version, review date, and disable switch. Changes to capabilities, input feeds, or resource mappings can shift policy effect even when the rule file itself is unchanged.

Rollout can proceed in stages:

1. **Simulation:** evaluate prepared test cases without granting access.
2. **Shadow:** log expected decisions alongside the live workflow without triggering grants.
3. **Pilot:** enable for a small set of resources and capabilities; monitor both provisioning and revocation.
4. **Reviewed expansion:** broaden scope once evidence shows conditions and enforcement meet requirements.

Shadow mode only compares decisions; it does not prove real-world provisioning and revocation work properly. Test those steps within authorized scope.

When disabling a policy, clarify impact on unactivated decisions, active leases, and open sessions. An auto-approval kill switch usually blocks only new decisions unless supplemental revocation runs.

## 16. Acceptance Test Suite

| Scenario | Expected result in article model |
|---|---|
| Valid on-call user, valid ticket, two staging assets, 15 mins | Auto-approved, then bounded capability granted |
| One of two resources belongs to another service | Do not auto-approve entire request |
| Role name unchanged but write rights added | Detect version or scope change before granting |
| Client sends compliant-device flag | Ignore flag as unverified data |
| Ticket times out or data is stale | Pending verification or defined branch; do not grant |
| Reason contains "emergency" without valid basis | Do not auto-approve based on prose alone |
| User edits host list after approval | Old decision does not grant new revision |
| Two concurrent requests with one-lease cap | Only one acquires reservation and lease per limit |
| Retry same decision after provisioning timeout | Reconcile state; create no unintended extra grants |
| Ticket cancelled prior to activation | Re-check conditions and handle per policy |
| Central log store unavailable | Proceed only if defined durable evidence requirement holds |
| Time expires while session still open | Committed enforcement behavior runs with test evidence |
| Allow rule and prohibition both match | Prohibition wins under article precedence semantics |
| Policy disabled while leases active | Handle new decisions and active rights distinctly |

Beyond single-condition tests, test combinations and boundaries: durations just below, equal to, and above limits; empty or duplicate resource lists; nonexistent IDs; source data mutating mid-flight; and concurrent multi-node provisioning.

Do not inspect evaluation outcomes alone. Read back target permission state, check expirations, and reconcile logs with decisions. Acceptance is met when users receive only the approved capability, for the exact timeframe, with evidence explaining why.

## 17. Practice: Designing an Auto-Approval Flow

Choose an organizationally permitted task in a lab, such as reading filtered diagnostics for a staging service. Identify actual capability, resource set, eligible subjects, and work reference.

Write an auto-approval rule specifying data sources per condition, data freshness limits, and behavior when unverified. Separately describe provisioning path, concurrency limits, decision expiry, usage expiry, and revocation steps.

Then prepare at least one eligible request, one out-of-scope request, one data-source failure case, and one concurrent pair of requests. For each, specify expected decision, expected target privileges, and evidence to capture.

The finished design must demonstrate why the system can replace per-request manual approval with a governed rule while preserving privilege boundaries, accountability, and revocation. A rule returning "allow" on a happy path is only part of an auto-approval flow in PAM.
