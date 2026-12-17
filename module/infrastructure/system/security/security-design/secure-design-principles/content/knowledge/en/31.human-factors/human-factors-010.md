# Evaluating the Usability of Security Controls

**Evaluating the usability of security controls** is the practice of verifying whether a protective measure helps users **understand accurately, act correctly, and complete legitimate work securely**. A security control may be technically sound yet still create risk if users do not know when to use it, routinely dismiss warnings, cannot recover from errors, or invent workarounds to meet deadlines.

In the **Human factors** chapter of the **Secure Design Principles** module, we evaluate security controls across two dimensions simultaneously: **protective effectiveness** and **usability**. This aligns with **least privilege, secure defaults, defense in depth, fail-secure error handling, trust-boundary definition, attack surface reduction**, and **evaluating architectural decisions before deployment**.

> **Core Principle:** a security control is usable when authorized users can complete legitimate tasks and unauthorized actors remain blocked—not when click counts or warnings are reduced at all costs.

For example, requiring multi-factor authentication (MFA) before exporting sensitive data makes sense. However, if verification codes expire while users read instructions, the retry button is unclear, and the screen shows only `Unknown error`, support teams may be pressured to grant MFA bypass exceptions. That signals a design causing **the security control to be neutralized operationally**, even though the cryptography itself was sound.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **security effectiveness** (blocking unauthorized behavior) from **usability** (effectiveness, efficiency, and experience on legitimate tasks).
2. Identify risks arising when users misunderstand permissions, warnings, authentication prompts, recovery steps, or configuration options.
3. Design usability studies grounded in **tasks, roles, devices, contexts, and threat models**, rather than merely asking whether an interface feels “easy to use”.
4. Measure safe completion rates, security errors, time, workarounds, recovery effectiveness, accessibility, and false positives without leaking sensitive data.
5. Evaluate designs for login, MFA/passkeys, access controls, security warnings, data sharing, and emergency workflows.
6. Propose UI changes **without weakening server-side policies**, then test and monitor effectiveness in operations.

## 1. Usability Is Part of Security Effectiveness

A security control must satisfy at least two conditions:

- **Policy-accurate:** blocks unauthorized actions and permits legitimate ones when all guards pass.
- **Usable:** authorized users understand requirements, know how to complete them, receive clear feedback, and recover from errors without breaking protections.

Optimizing only the first condition breeds *shadow workflows*: employees send data via personal accounts because approved sharing is too painful; admins ask for permanent `admin` roles because task-scoped access takes too many steps; staff write passwords on paper because password-rotation rules and creation UIs create unreasonable hurdles.

Optimizing only the second condition risks auto-signing users in unauthenticated, letting users “skip verification”, or presenting dangerous options as default buttons. **Fewer steps never automatically mean better security.**

### 1.1. Three Dimensions of Usability

| Dimension | Evaluation Question | Example |
| --- | --- | --- |
| **Effectiveness — accurate completion** | Do users reach authorized goals without violating security requirements? | Admin assigns the right role in the right tenant, never selecting system-wide by mistake |
| **Efficiency — effort/time** | How long and how many steps does it take without forced redundant work? | Approving a short-lived access request in one clear flow |
| **Satisfaction & confidence — experience/comprehension** | Do users understand the outcome, know what happened, and place calibrated trust in the system? | After revoking a session, the UI clearly states which session was invalidated |

Evaluating security controls adds a fourth dimension: **security outcome**—did users act safely and did policy actually enforce? A task “finished very quickly” that accidentally grants cluster-wide admin rights is a failure.

### 1.2. Signals to Distinguish Carefully

| Signal | What It Might Reflect | Conclusion Never to Jump To |
| --- | --- | --- |
| Low MFA completion rate | Incompatible devices, confusing UX, network errors, user constraints | “Users don’t care about security” |
| Many users dismiss warnings | Overly frequent warnings, vague explanations, poor severity tiering | “Just add another confirmation dialog” |
| High volume of admin access tickets | Least-privilege workflow lacks options matching real jobs | “Make everyone admin by default” |
| Frequent login page reloads | Timeouts or auth errors lacking recovery paths | “Turn off rate limiting” |
| Drop in alert counts after change | Lower risk, or detectors were disabled/thresholds raised too high | “The system is definitely safer” |

## 2. Actors and Boundaries to Study

A design tailored to security engineers may baffle everyday users or support agents. Evaluate around **actual task performers and their real permissions**, never an abstract “average user”.

| Actor | Security-Related Tasks | Common Mistakes |
| --- | --- | --- |
| End customers | Login, MFA, account recovery, spotting unusual activity | Entering codes on spoofed screens, abandoning verification, losing valid access |
| Business employees | Sharing records, exporting data, requesting permissions | Picking wrong recipients, over-sharing, using workarounds |
| Tenant admins | Granting/revoking roles, enabling policies, inspecting audits | Picking wrong scope, keeping rights too long, revoking wrong targets |
| Software engineers | Handling tokens, secrets, cloud rights, pipelines | Hardcoding static keys, widening CI rights to dodge deploy errors |
| Support staff | Verifying customers, recovering accounts, assisting blocked tasks | Skipping verification by mistake or using uncontrolled impersonation |
| On-call / responders | Locking accounts, rollbacks, break-glass | Selecting wrong environment or choosing “open everything” under time pressure |
| Assistive-tech users | Authenticating, reading alerts, navigating by keyboard/screen reader | Unable to perceive instructions or reach confirmation buttons |

### 2.1. Never Blur Trust Boundaries for UI Convenience

```mermaid
flowchart TD
    U["User / device"] --> UI["UI presenting choices"]
    UI --> API["API enforcing security control"]
    API --> ID["Identity verification"]
    API --> PDP["PDP / policy and risk context"]
    API --> DB[("Authoritative data source")]
    PDP --> DEC{"Permit within scope and guards?"}
    DEC -->|No| DENY["Deny + safe remediation guidance"]
    DEC -->|Yes| RUN["Execute with state checks"]
    RUN --> LOG[("Audit event")]
```

**Interfaces only explain and gather commands**—never act as the sole protection layer. Hiding “Delete” does not replace server `delete` checks; a clearer permission dropdown never excuses skipping tenant checks in APIs; an MFA success banner never proves a token holds the right audience or live session.

At every boundary, know **which inputs are trustworthy**: server-verified roles/tenants, authoritative store states, policy-verified device signals—while client text and claims can be altered.

## 3. Set Evaluation Criteria Before Starting a Study

A solid usability evaluation begins by asking **what users must accomplish safely**, **what the system must block**, and **what evidence proves outcomes**.

Example task: “letting an employee download a customer report”:

- **Legitimate task:** an employee holding `reports.export` picks the right dataset and timeframe, completes supplemental verification if required, and receives the file within permitted bounds.
- **Security invariants:** never export another tenant’s data; never skip MFA/step-up; never make files public; never grant long-lived rights just to pull one report.
- **Usability outcomes:** users understand why verification is required, know what to do if their device is lost, and see clearly whether the file is ready or denied.
- **Security outcomes:** API creates no job if rights or guards fail; errors never leak data; audits record the true actor and scope.

### 3.1. Sample Objectives and Hypotheses

| Component | Illustrative Description |
| --- | --- |
| **Problem** | Authorized staff frequently abandon verification before exporting |
| **UX hypothesis** | Clearly stating the reason, timeout, and supported verification methods reduces failed tasks |
| **Security hypothesis** | New flow introduces no step-up bypass and leaves permission policies unchanged |
| **Participants** | Regular report exporters, newcomers, and assistive-technology users |
| **Success criteria** | Higher legitimate task completion; zero rise in wrong-scope grants or bypasses |
| **Guardrails** | Every request verified server-side; collect zero real tokens/OTPs during studies |

Never cherry-pick metrics after seeing results just to manufacture improvement. Lock in **success criteria and security guardrails upfront**, and document when failures stem from system defects rather than user error.

## 4. Human-Factor Threat Modeling

Security controls typically already threat-model APIs, sessions, and data flows. When evaluating usability, add **interaction errors that neutralize defenses**.

| Asset or Decision | Hard-to-Use Behavior | Impact to Assess | Mitigation to Test |
| --- | --- | --- | --- |
| Access rights | Cryptic role names; unclear scope | Over-privileged grants or wrong tenant | Preview impact and scope before saving |
| Data sharing | Lookalike recipient names; default “anyone with link” | Data leakage | Display destination, org, and expiry; restricted default |
| MFA | Vague prompts, silent timeouts | Support grants bypasses or users abandon | Clear guidance, bounded retries, safe recovery |
| Dangerous warnings | Frequent popups ignoring severity | Alert fatigue, habitual confirming | Prioritize critical alerts with concrete context and actions |
| Account recovery | Unclear official support channels | Users phished into sending secrets to impostors | Official recovery paths, server-side identity checks |
| Admin console | Easy to confuse production and staging | Wrong-env deletion or misconfiguration | Explicit env cues, impact previews, risk-matched confirmation |
| System errors | Raw technical dumps or undifferentiated “try again” | Bad retries, duplicate jobs, users seeking bypasses | Clear fault codes, honest state, idempotency, remediation |

**Technical components and human behavior are two sides of the same threat.** Making “enable public sharing” too easy to click is a UX flaw; letting the API open public sharing against policy is an authorization flaw. Fixing only one layer is not enough.

## 5. Usability Evaluation Methods

Combine **qualitative studies, quantitative metrics, and security testing**. No single method suffices for every control.

| Method | When to Use | Value | Blind Spots |
| --- | --- | --- | --- |
| **Heuristic review** | Pre-build or during UI design | Spots obvious label, feedback, navigation, and error defects | Reviewers familiar with jargon may miss real user pain |
| **Cognitive walkthrough** | Evaluating multi-step flows | Checks whether users recognize goals and next steps at each stage | Does not fully mirror real-world time pressure |
| **Moderated usability test** | Prototypes or staging builds | Observes behavior, misunderstandings, recovery, drop-off causes | Small samples; observer effect can alter behavior |
| **Unmoderated task test** | Tasks safe to test at scale | Measures completion rates and timings | Harder to diagnose exact root causes of failure |
| **Accessibility evaluation** | Building/changing auth, alerts, modals | Catches keyboard, screen-reader, contrast, and timing barriers | Automated scanners never replace real user testing |
| **Field telemetry** | Scoped post-rollout | Surfaces real friction and device/flow errors | Cannot capture offline thoughts or out-of-band actions |
| **Security validation** | Pre-release and post-change | Proves deny/bypass/tenant isolation still hold | Does not measure comprehension or usability |
| **Support/incident review** | When tickets or workarounds repeat | Pinpoints severe pain points and shadow paths | Biased toward users who contact support |

### 5.1. Step-by-Step Cognitive Walkthrough

Suppose a user must revoke a login session on an unrecognized device. At each step, assess:

1. Does the user **recognize what needs to be done** to protect the account?
2. Can they **locate** the revocation option in the right context?
3. Does the action label clarify **which session is revoked** and its consequences?
4. After clicking, do they receive **truthful outcome feedback** and learn whether a password reset or re-verification is needed?
5. On network failure, do they know whether it succeeded or risk double-clicking/giving up?

Never just ask “did that feel hard?”; observe whether users **identify the exact task and execute the right action**.

## 6. Task-Based Study Design

A complete evaluation plan specifies:

1. **Goals and participants:** which user groups, tasks, and operating conditions.
2. **Context:** mobile/desktop, slow networks, deadlines, privilege tiers, product familiarity.
3. **Non-leading scenarios:** describe what the user wants to accomplish without naming exact buttons to click.
4. **Security invariants:** what must stay blocked and what data must never leak.
5. **Collected data:** ending state, timings, errors, help requests, spontaneous explanations.
6. **Safety protocol:** test environments, synthetic data, dummy accounts, realistic durations; never solicit real secrets.
7. **Analysis plan:** definition of success, error classification, segmentation, and inference limits.

### 6.1. Good Scenarios vs. Leading Scenarios

**Leading scenario (avoid):** “Open Security settings, select Devices, click Revoke on the second session, and confirm.” Participants merely follow instructions, hiding whether they could find the path themselves.

**Appropriate scenario:** “You received an alert that your account signed in on an unrecognized device. Take whatever steps you think are necessary to stop that device from accessing your account, and tell us when you believe it is done.”

Observers record time to find the feature, wrongly picked sessions, hesitation before confirming, wording misunderstandings, and post-revocation comprehension. Technically verify afterward that **the server truly invalidated the chosen session**.

### 6.2. Participant Selection

- Reflect real user populations: novices, power users, diverse staff roles, mobile users, and assistive-tech users.
- Avoid inviting only developers or security engineers who already speak internal jargon.
- For sensitive flows, use test accounts with synthetic data inside isolated sandboxes; never ask participants for real MFA codes or passkeys.
- Disclose purpose, collection scope, and privacy terms; never record screens, audio, or personal data beyond necessity and valid consent.
- For accessibility, run automated checks **plus** hands-on testing with real assistive technologies.

**Small sample sizes** uncover vital qualitative flaws yet cannot statistically project customer-wide rates. Quantitative claims require defined populations, sample sizes, measurement plans, and confidence bounds.

## 7. Evaluation Metrics: Never Optimize One Number Alone

### 7.1. Core Metrics

| Metric | Measurement Definition | Interpretation |
| --- | --- | --- |
| **Safe task completion rate** | Completions satisfying **both** the task and policy / valid attempts | Primary output-quality indicator |
| **Task completion time** | Time from start to confirmed valid completion | Efficiency; inspect medians and distributions, not means alone |
| **Critical security error rate** | Sessions causing severe security errors / sessions with error opportunity | Catches wrong-scope selections or skipped controls |
| **Recovery success rate** | Users resolving errors safely without bypasses / error encounters | Measures user resilience |
| **Help/escalation rate** | Share needing assistance or tickets to finish | Signals friction and missing clarity |
| **Abandonment rate** | Share dropping out before reaching goal | Classify reasons rather than blaming UX for everything |
| **Warning comprehension** | Share accurately explaining risks and recommended steps | Far more meaningful than “I understand” click rates |
| **Bypass/workaround rate** | Share using unapproved paths to reach goals | Shows controls motivating evasion |
| **False positive impact** | Legitimate actions blocked, recovery time/tickets | Cost imposed on authorized users |
| **Authorization correctness** | Share of API tests enforcing accurate Permit/Deny per policy | Security guardrail, not UX sentiment |

Example:

```text
Valid tasks attempted:                   50
Completed intended task:                 44
Completed passing every security guard:  41
Completed but picked wrong scope:        3

Safe task completion rate = 41 / 50 = 82%
Standard task completion rate = 44 / 50 = 88%
```

These numbers are **purely hypothetical**. Reporting only 88% hides three UI “successes” that selected the wrong scope. Depending on the flow, backend checks should reject those errors; track user behavior separately from enforcement outcomes.

### 7.2. Supporting Measures

- Actual step counts, backtracking, and redundant re-entry.
- Time to notice warnings, grasp actions, and locate remediation paths.
- Denials caused by missing permissions, expired tokens, or replay defenses.
- Variance across devices, locales, screen readers, and network speeds.
- Support tickets by reason, exception grant rates, and exception lifespans.
- Valid recovery completion rates and legitimate accounts unable to recover after proofing.

### 7.3. Metrics That Encourage Wrong Optimization

- **Fewer MFA prompts** is not an end in itself; it may mean protections were weakened.
- **Lower 403 rates** may reflect overly broad permissions rather than better UI.
- **Higher “Continue anyway” clicks** may mean users blindly dismiss risks.
- **Fewer support tickets** may mean users gave up or moved to unmonitored channels.
- **Higher login success** must never come from dropping credential, session, or rate-limit checks.

Place UX metrics side by side with security, incident, and permission-change metrics; whenever one metric improves while a guardrail degrades, revisit the decision.

## 8. Security UX: Designing So the Right Action Is Obvious

### 8.1. Secure Defaults

Defaults should **constrain permissions and scope**. Examples:

- Shared files default to named recipients, never “anyone with link”.
- Default roles exclude admin; elevated privileges follow explicit need and TTL.
- Token/link lifetimes stay short per risk, paired with controlled renewal paths.
- Data exports pre-select minimal fields rather than checking every sensitive column.

Secure defaults work when users **see who gets access** and can finish valid work. Over-restrictive defaults lacking explanations or access-request paths push files outside the system.

### 8.2. Progressive Disclosure

Surface only stage-appropriate choices instead of dumping long security configuration lists:

1. Pick the practical goal (e.g., “share with Accounting”).
2. Preview the exact team/tenant and granted permission capabilities.
3. When elevated access is requested, explain why, duration, and impact.
4. Reveal advanced toggles only to authorized users who need them.

**Hiding options is not authorization.** The backend must still block unauthorized calls even when clients invoke APIs directly.

### 8.3. Feedback and System State

Users must clearly distinguish:

- Not yet submitted;
- Verifying / pending approval;
- Denied due to permissions, policy, or state;
- Accepted and processing asynchronously;
- Completed and in effect;
- Outcome unknown due to dropped connection.

For sensitive edits, emit “Success” only upon **evidence of committed state** or met completion criteria. If an API returns `202 Accepted`, display “Request accepted; not yet complete” rather than “Data deleted”.

## 9. Security Warnings: Measure Comprehension, Not Clicks

A warning is valuable when users can answer:

1. **What is the risk?** Concrete consequences of proceeding.
2. **What am I acting on?** Tenant, file, role, device, or account.
3. **What safe action is recommended?** Deny, inspect, narrow scope, request access, contact verified support.
4. **When can I proceed validly?** Which condition, approval, or extra check is missing.

### 9.1. Message Examples

| Hard-to-Use Message | More Helpful Message |
| --- | --- |
| “Security error 0x81” | “Unable to verify export permissions. No file was created. Retry later or ask an administrator to review permissions.” |
| “Are you sure?” | “You are granting edit and delete rights to 18 members of Finance. Access expires on ...” |
| “MFA failed” | “Code rejected or expired. Check your device clock and try a fresh code; never share codes with others.” |
| “Wrong token” | “Your session expired. Sign in again via the official page to continue.” |

Tailor wording for **information disclosure risks**. On failed logins, never confirm account existence if enumeration poses a risk. Messages can clarify next steps without revealing unauthorized internal state.

### 9.2. Warning Fatigue

When every action triggers warnings, users develop click-past habits. The fix is neither painting everything red nor forcing long typed sentences; instead:

- Tier risk levels and reserve **strong interruptions** for consequential decisions.
- Show **concrete impact**: target, count, recipients, environment, and scope.
- Block disallowed actions via policy instead of asking users to judge risks they cannot evaluate.
- Let users fix mis-selected options before commit.
- Test comprehension and safe choices under realistic time pressure.

Never treat an “I accept all risks” checkbox as compensation for weak authorization.

## 10. Authentication, MFA, and Passkeys: Test the Entire Lifecycle

Authentication usability spans beyond the login screen. Study **enrollment, daily sign-in, device switching, device loss, session expiry, and account recovery**.

### 10.1. Scenarios to Test

| Scenario | Usability Question | Security Guardrail |
| --- | --- | --- |
| Passkey/MFA enrollment | Does the user understand which device is enrolling and why? | Never register factors on unauthorized devices |
| Routine login | Can they easily pick an enrolled method? | Accept proofs and challenges bound to the exact session |
| Step-up for sensitive action | Do they understand why re-verification is needed? | Bind step-up to action, resource, and required assurance |
| Lost device | Can they locate official recovery? | Recovery never weaker than the protected risk |
| Slow network | Do they know whether codes remain valid and how to retry? | Never extend TTLs forever or drop replay checks |
| Forgotten account/wrong email | Do they find valid support paths? | Avoid leaking account existence unduly |
| Multiple devices | Can they inspect and revoke unfamiliar sessions? | Server actually invalidates sessions/tokens per policy |

**Passkeys** cut friction and resist common credential phishing, yet require testing across the real devices and browsers your users own. Never push users into weakly protected recovery flows just to inflate login success rates.

### 10.2. Recovery Is Part of the Security Control

Strong login paired with “call support and read guessable facts” creates a fatal weak link. In usability studies, measure whether users find **trusted recovery channels**, finish approved steps, and grasp when old sessions terminate.

Never ask study participants to disclose real passwords, OTPs, or recovery codes. Use dummy data, test devices, or isolated environments.

## 11. Access Permissions and Admin Actions: Clarify Impact

Roles and permissions often carry opaque technical names: `editor`, `owner`, `operator`, `billing-admin`. Users may not know which role lets someone wipe data or view another tenant’s records.

### 11.1. Task-Based Permission Model Evaluation

Give participants three goals:

1. “Let a colleague view a report **without editing**.”
2. “Let an operator restart a service in **staging**.”
3. “Give a contractor support access for **two hours** on one project.”

Watch whether they pick **the narrowest permission satisfying the goal**. Good controls provide:

- Action-oriented descriptions without forcing role-name memorization.
- Explicit display of tenant, project, environment, resource, and duration.
- Permission impact previews, especially for delete, share, or admin rights.
- Valid high-privilege request/approval flows showing owners and expirations.
- Ability to revoke, review current grants, and see why actions were blocked.

All permission edits still require server verification. Hiding `admin` in a dropdown will not stop an attacker from sending `admin` in JSON.

### 11.2. Just-in-Time Access and Break-Glass

Usability of temporary access must be tested at **two moments**: requesting access and hitting expiration.

- Does JIT clearly show justification, approver, scope, and duration?
- Do users know which rights are active and when they expire?
- If access expires mid-task, is there a safe renewal path or are users driven to shared accounts?
- In real incidents, can on-call trigger approved break-glass even if a non-critical helper system is down?
- Post-use, are audits, revocation, and mandatory reconciliation enforced?

**Speeding up approvals by granting permanent admin is not a safe usability improvement.** Design scoped request presets, policy-driven approvals, and automatic expiry instead.

## 12. Accessibility Is Required for Controls to Be Usable

Security controls accidentally lock out users when relying on **a single interaction mode**: color perception, audio cues, visual CAPTCHAs, specific mobile hardware, or tight reaction windows.

Evaluate these scenarios:

- Full keyboard navigation and logical focus order inside verification/warning modals.
- Accessible names, labels, and descriptions for MFA inputs, confirm buttons, and errors on screen readers.
- Never relying solely on red/green to convey “Safe/Dangerous”.
- Sufficient time to read, enter, and interact with warnings and expirations without dropping token expiry guards.
- **Security-approved alternative verification**, never falling back to weak defaults merely because one method is unavailable.
- Understandable localization using consistent, unambiguous terms.
- Error/network recovery without sharing credentials with support.

When following standards such as **WCAG** for web UIs, verify criteria actually applicable to the specific version and context; **never claim conformance** solely from automated scanners. Include real testing with assistive technologies.

## 13. Design Scenario: Step-Up Before Exporting Data

**Context:** A multi-tenant SaaS lets authorized users export customer tables. For sensitive datasets, policy requires supplemental verification before job creation. A normal signed-in session **does not automatically satisfy** step-up requirements.

### 13.1. Proposed Protection Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as Authorized User
    participant UI as Interface
    participant API as Export API / PEP
    participant PDP as Policy / Risk
    participant ID as Authentication Service
    participant J as Job Store + Audit
    U->>UI: Select dataset, scope, and request export
    UI->>API: Submit scoped export intent
    API->>PDP: Check principal, permission, scope, and risk
    PDP-->>API: Require step-up for this action
    API-->>UI: Verification reason + challenge reference
    UI-->>U: Guide verification through official path
    U->>ID: Complete enrolled method
    ID-->>API: Verified step-up proof
    API->>API: Recheck permission, tenant, scope, TTL, replay
    alt Valid and within guards
        API->>J: Persist job + durable audit
        J-->>API: Accepted job ID
        API-->>UI: ACCEPTED, not yet complete
    else Invalid or expired
        API-->>UI: Deny / timeout / controlled retry
    end
```

**Architectural requirement:** UI can clarify guidance yet **never self-certifies MFA completion**; servers/IdPs must validate challenges, bind them to sessions/actions per policy, and block replays. Post-step-up, the API must **recheck permissions, tenant, and live state**, as they could change while the user verifies.

### 13.2. Checkpoints to Observe with Users

| Step | Usability Observation | Non-Negotiable Guardrail |
| --- | --- | --- |
| Select data | Does the user notice sensitivity labels and export scope? | Server bounds dataset/columns/rows by permission |
| Introduce step-up | Does the user understand why re-verification is needed? | No bypass button when policy requires it |
| Pick method | Does the user recognize their enrolled method? | Offer only policy-compliant options |
| Verify | Are instructions clear and assistive-tech friendly? | Never extend challenge lifetimes indefinitely |
| Await job creation | Does the user know `ACCEPTED` means queued, not ready? | Never issue files lacking valid permissions/guards |
| Errors/timeouts | Do they know how to retry or reach official channels? | Never spawn duplicate jobs or accept expired proofs |
| Post-completion | Do they know who can download and when links expire? | Private links/files, re-authorization where needed |

## 14. Sample Test Plan and Result Interpretation

### 14.1. Isolated Environment Test Plan

| Field | Sample Setup |
| --- | --- |
| **Participants** | Authorized report exporters, novices, experienced staff, assistive-tech representatives |
| **Tasks** | Export data in the right tenant post-step-up; recover from an expired challenge |
| **Context** | Desktop and mobile; normal and throttled networks; synthetic data |
| **Variant A** | Generic “MFA required” prompt and generic error |
| **Variant B** | Clear explanation of why, available methods, timeout, and error recovery |
| **Security guardrails** | Zero bypasses, zero wrong-tenant leaks, reject expired or replayed challenges |
| **Data collected** | Safe outcomes, timings, retry counts, help requests, comprehension explanations |
| **Data never collected** | Real passwords, live OTPs/passkeys, raw tokens, real customer records |

Plan group assignment and comparison logic before collecting metrics. If participants try A then B sequentially, **learning effects** skew numbers; counterbalance order or run between-subjects designs. Never drop live users into high-risk variants that arbitrarily relax production security policies.

### 14.2. Hypothetical Results

Suppose two independent groups complete 20 test trials each:

| Outcome | Variant A | Variant B |
| --- | ---: | ---: |
| Valid attempts | 20 | 20 |
| **Safe** task completions | 13 | 18 |
| Required observer assistance | 8 | 3 |
| Correctly understood when file generates | 11 | 19 |
| Looked for ways around verification | 4 | 1 |
| API policy bypasses | 0 | 0 |

These are **purely hypothetical numbers for analytical practice**, not empirical findings or industry benchmarks. Safe completion rates are 65% and 90%; yet small samples, distinct cohorts, and simulated conditions **do not suffice** to prove B achieves that exact lift in production.

What warrants deeper inquiry is **why** group A needed help, whether “avoiding verification” meant true workaround seeking, quitting, or searching for help links, and whether B misleads users on denial scenarios. Qualitative insights and API tests remain essential to any conclusion.

### 14.3. Post-Study Design Decisions

A well-grounded decision could include:

1. Adopting clearer step-up explanations and next-step guidance.
2. Keeping server-side authorization and challenge validation untouched.
3. Adding instructions for expired challenges, retry caps, and post-verification job states.
4. Re-testing scenarios where permissions are revoked **during** verification.
5. Rolling out gradually with guardrails and rollback hooks if errors or bypasses spike.

Never conclude “drop MFA” solely from low completion rates.

## 15. Pseudocode: Keeping Authorization Server-Side While Improving UI Feedback

The TypeScript below merely **illustrates the concept**. Functions like `authorizeAction`, `verifyStepUpProof`, and `createJobAtomically` stand in for services requiring full protocol and threat-model implementations.

```typescript
type ExportOutcome =
  | { status: "ACCEPTED"; jobId: string }
  | { status: "STEP_UP_REQUIRED"; challengeId: string; expiresInSeconds: number }
  | { status: "FORBIDDEN"; userMessageCode: string }
  | { status: "EXPIRED"; userMessageCode: string };

async function requestSensitiveExport(
  verifiedPrincipal: Principal,
  request: ExportRequest
): Promise<ExportOutcome> {
  const scope = validateAndResolveScopeFromServer(
    verifiedPrincipal,
    request.datasetId,
    request.filters
  );
  const access = await authorizeAction(
    verifiedPrincipal,
    "reports.export",
    scope
  );
  if (!access.allowed) {
    return {
      status: "FORBIDDEN",
      userMessageCode: "EXPORT_NOT_PERMITTED"
    };
  }

  const proof = await verifyStepUpProof({
    principal: verifiedPrincipal,
    action: "reports.export",
    resource: scope,
    challengeReference: request.challengeReference
  });

  if (proof.status === "NOT_COMPLETED") {
    return {
      status: "STEP_UP_REQUIRED",
      challengeId: proof.challengeId,
      expiresInSeconds: proof.expiresInSeconds
    };
  }
  if (proof.status !== "VERIFIED") {
    return {
      status: "EXPIRED",
      userMessageCode: "STEP_UP_RESTART_REQUIRED"
    };
  }

  // Before commit, recheck live policy and current state.
  await requireStillAuthorized(verifiedPrincipal, scope, "reports.export");
  const job = await createJobAtomically({
    actorId: verifiedPrincipal.id,
    tenantId: verifiedPrincipal.tenantId,
    scopedDataset: scope,
    idempotencyKey: request.idempotencyKey
  });
  return { status: "ACCEPTED", jobId: job.id };
}
```

This is **not complete production code**. Real implementations also need challenges bound securely to session/action/resource, replay prevention, expiry handling, concurrency safety, cookie CSRF protection, quotas, audits, and non-disclosure of unauthorized resources. Returned states **must be server-verified**, never read from client flags like `mfaCompleted: true`.

### 15.1. Actionable Messages

| Server Outcome | How UI Should Present It |
| --- | --- |
| `STEP_UP_REQUIRED` | “To export this data, complete additional verification using an enrolled method.” |
| `EXPIRED` | “Verification expired. No data was exported. Please restart verification.” |
| `FORBIDDEN` | “You lack permission to export this data. Request the appropriate scope from an administrator if needed.” |
| `ACCEPTED` | “Export request accepted. Track job progress here.” |

Tailor copy per audience without leaking tokens, internal risk-engine thresholds, or unauthorized resources.

## 16. Usability Telemetry Without Creating a Data Leak

Measuring usability never requires capturing passwords, OTPs, cookies, or screen captures containing customer records.

### 16.1. Minimal Measurement Event

```json
{
  "event_name": "security_flow.step_up.finished",
  "flow": "data_export",
  "variant": "explanation_b",
  "client_surface": "web",
  "result": "success",
  "duration_bucket": "30-60s",
  "retry_count_bucket": "1",
  "error_code": null,
  "experiment_session_id": "pseudonymous-ref"
}
```

This event is **illustrative**. If tracking per participant, even pseudonymous IDs can become linkable personal data; apply appropriate consent/notices, access bounds, and retention limits. To debug live issues, pair aggregated metrics with policy-minimized traces/logs—never dump raw credentials into telemetry.

### 16.2. What Never to Collect

- OTPs, passkey material, passwords, recovery codes, cookies, or raw access tokens.
- Participant emails/phone numbers when aggregate success rates suffice.
- Unnecessary record contents, reports, billing details, or admin screens.
- Automated forwarding of test recordings to unapproved third parties.
- Default session replay on login, recovery, or sensitive-action screens.

### 16.3. Separating Telemetry from Audits

Mandatory security audits for permission grants/revocations or sensitive exports still require actor, action, resource, decision, and outcome per security contract. UX telemetry can be aggregated and minimized. Never replace mandatory audit trails with **sampled analytics streams**, and never cite “UX research” to store secrets beyond scope.

## 17. Testing Failures, Recovery, and High-Pressure Scenarios

Many security controls look fine on the happy path yet break down under error states.

| Scenario | Usability Question | Security Behavior to Preserve |
| --- | --- | --- |
| IdP temporarily unavailable | Does the user know verification failed due to outage rather than wrong password? | Never issue sessions when identity cannot be verified |
| Request timeout after submit | Does the user know if changes committed? | Idempotent APIs / status lookup; never duplicate side effects |
| Step-up expires | Can the user restart smoothly? | Reject expired challenges |
| Role revoked while page stays open | Does the UI explain permissions changed? | Server denies per current rights |
| Token/cookie expires | Is there a clear official re-login path? | Never bypass expiry or leak session IDs |
| Lost MFA device | Is approved recovery reachable? | Never let support skip identity proofing |
| Poor connectivity | Does UI distinguish in-progress from failed? | Never loosen policy or allow unbounded retries |
| Emergency incident | Can on-call reach authorized emergency access? | Scoped JIT break-glass, auth, audit, and revocation |
| Assistive-tech device | Are controls operable and notices readable? | Keep policy strict via equivalent secure methods |

**Deny by default** does not require ending at a dead-end “Access denied” banner. Systems can deny safely **while** surfacing valid remediation paths, approving owners, missing prerequisites, and real status—within what the user is permitted to know.

## 18. Security Review of UX Changes Themselves

A proposal to “reduce friction” can reshape the threat model. Every change requires both behavioral and security verification:

| Proposal | What Must Be Proven |
| --- | --- |
| Streamlined file-sharing flow | Does not flip default to public or skip recipient checks |
| Remembering recent verification | Binds TTL, action/risk/session properly; never trusts client cookies |
| Adding a new MFA option | Approved method that creates no weaker recovery backdoor |
| Faster access-request UX | Permissions remain scoped by resource/tenant/TTL with approval/audits |
| Explaining why an action was blocked | Leaks no cross-tenant data, sensitive risk signals, or defense internals |
| Supporting undo on edits | Reverts via defined state transitions with authz and audits |
| Reducing warning volume | High-risk decisions remain gated/confirmed rather than defaulting open |

### 18.1. Guardrails for A/B Testing

Never ship variants that strip authentication, authorization, or auditing on live users just to measure conversion changes. Every variant must uphold **identical mandatory minimum protections**; any policy-level difference requires dedicated risk review, approval, and an appropriate test setup—not casual UX experimentation.

During rollout, monitor legitimate completion rates alongside 401/403/429 rates, recoveries, bypass attempts, over-broad grants, incidents, and support volume. If security indicators degrade, support rolling back config/UI without resurrecting revoked permissions.

## 19. Combined Usability + Security Test Matrix

| Test Case | Scenario | Usability Success | Security Guardrail |
| --- | --- | --- | --- |
| New user login | Signs in with enrolled method | Understands steps and finishes | Protocol-sound token/session, zero secret leaks |
| Bad/expired MFA | Enters invalid dummy code | Knows how to retry validly | Rejects stale codes, enforces retry caps |
| Lost device | Primary MFA unavailable | Finds approved recovery | Never skips identity proofing |
| Multiple devices | Revokes unfamiliar session | Picks right session, understands outcome | Server invalidates session/tokens per policy |
| Request view access | Staff only needs to read report | Picks narrowest role | Cannot self-grant higher rights outside policy |
| Temporary access | Contractor works for two hours | Sets scope and expiry accurately | Auto-expires, audited |
| Multi-tenant admin | Tenant A admin manages members | Clearly sees target tenant | Cannot edit/grant roles in tenant B |
| Sensitive sharing | Shares file with specific team | Understands recipients and expiry | Private by default; no arbitrary public links |
| Export with step-up | User authorized to export | Completes without workarounds | Rechecks permissions and challenge post-step-up |
| Out-of-scope export | User picks another tenant’s data | Understands why blocked | API denies and creates zero jobs |
| High-risk warning | Grants delete in production | Understands impact, edits choice | Verifies approval/scope and audits |
| Repeated warnings | Runs repetitive tasks | Avoids blind clicking | Critical warnings/guards stay intact |
| Network error | Timeout after creating job | Understands uncertain state | Idempotency stops duplicate jobs |
| Job running | API returns 202 | Does not confuse queued with done | File inaccessible until complete |
| Revoked role | UI remained open earlier | Told permissions need refresh | Backend checks live rights and denies |
| IdP outage | Step-up unavailable | Clear guidance and honest state | Never defaults to permit without proof |
| Screen reader | Verification/warning modal | Focus/labels/alerts readable | No verification bypass needed |
| Keyboard-only | Approves permission change | Fully navigable and confirmable | No hidden controls altering scope |
| Small mobile screen | Picks recipients and role | Full impact stays legible | Never hides critical recipient details |
| Localized UI | Translated warning | Understands exact consequences | Never alters deny/approval semantics |
| Multiple retries | Retries after transient error | Sees limits and wait guidance | Rate limits and replay guards hold |
| Support assistance | User forgets verification flow | Clear official support path | Never asks users to send OTPs/tokens |
| Break-glass | On-call simulated incident | Finds emergency flow | Scoped rights, audited, expiring |
| Telemetry check | Triggers errors with dummy marker | UX measurable without secrets | Marker absent from unauthorized logs/traces/analytics |

Run cases in **appropriate environments and test accounts**, logging results by role, device, and context. If a UI test PASSES while its backend guardrail FAILS, **the entire test case fails**.

## 20. Iterative Evaluation and Improvement Process

Structure an iterative loop in six steps:

1. **Inventory:** map security controls to user flows, owners, risks, and dependent systems.
2. **Define:** specify legitimate tasks, policy invariants, hypotheses, UX metrics, security metrics, and pass/fail gates.
3. **Observe:** heuristic reviews, cognitive walkthroughs, usability tests, accessibility audits, and data-minimized telemetry.
4. **Analyze:** group failure causes—copy, unclear scope, system faults, unsupported devices, missing roles, weak recovery.
5. **Improve:** refine interfaces, guidance, permission pickers, status displays, and recovery paths—never bypass controls.
6. **Verify:** re-test usability, authorization, races/timeouts, telemetry hygiene, and roll out in phases.

### 20.1. Sample Study Report Template

```yaml
# Sample research report template, NOT a production configuration.
study:
  control: "step-up before sensitive export"
  tasks:
    - "authorized user exports permitted dataset"
    - "user recovers from expired challenge"
  methods:
    - "moderated usability test"
    - "accessibility evaluation"
    - "server-side authorization regression"
  measures:
    - "safe_task_completion_rate"
    - "completion_time_distribution"
    - "security_error_rate"
    - "help_request_rate"
    - "warning_comprehension"
  must_hold:
    - "no step-up bypass"
    - "no cross-tenant data exposure"
    - "no raw credential in telemetry"
    - "no duplicate export jobs on retry"
  caveats:
    - "test data and participants may not represent all production users"
```

Real reports must state evidence-backed findings, severity, affected groups, confidence limits, remediation owners, and re-test outcomes. Saying “feels friendlier” without crisp criteria never justifies changing a sensitive control.

## 21. Architecture Exercise

**Context:** An internal document management system has roles `viewer`, `editor`, and `organization-admin`. Users complain sharing one document with a partner for 24 hours is too hard. Support routinely gets tickets requesting “temporary admin” just to do this. Files have also been sent to the wrong tenant. The console defaults to “Anyone with the link” behind an `Are you sure?` modal.

Design an evaluation program:

1. Define legitimate tasks, actors, assets, trust boundaries, permissions, and policies before picking UI fixes.
2. Write three test scenarios: sharing with a named partner, selecting the wrong tenant, and revoking access before expiry.
3. Define **safe task completion**, one critical security error, and one disallowed workaround.
4. Propose UI for recipients, scope, role, expiry, and impact confirmation; explain secure defaults.
5. Describe measurement across novices, experienced users, and assistive-tech users.
6. Propose API tests proving UI improvements never permit permission bypass or out-of-policy sharing.
7. Design telemetry sufficient to measure effectiveness without storing raw document links or content.
8. Define rollout/rollback gates if UX improves while mis-sharing events rise.

**Hints:** the fix is not granting broader admin rights. Create an approved sharing capability with **named recipients, bounded expiration, narrow document scope, tenant verification, and clear revocation**. The UI surfaces those constraints while the backend enforces policy regardless of how clients submit commands.

## 22. Pre-Deployment Checklist

- [ ] Documented control, threat model, legitimate tasks, actors, user groups, and bypass impacts.
- [ ] Defined invariant security criteria for allow/deny, tenant, resource, session, expiry, audits, and errors.
- [ ] Conducted heuristic reviews / cognitive walkthroughs around real tasks, not purely visual polish.
- [ ] Included participants representing real roles, experience levels, devices, and accessibility needs.
- [ ] Used non-leading scenarios in isolated sandboxes with synthetic data; zero real tokens, OTPs, or passwords solicited.
- [ ] Measured **safe task completion**, time, security errors, recovery, help requests, abandonment, and workarounds with clear denominators.
- [ ] Separated UI defects, policy errors, dependency outages, and valid permission denials.
- [ ] Warnings are concrete and actionable rather than color-only or generic confirmation modals.
- [ ] Secure defaults apply; scope/targets/expiry show clearly; zero mass-assignment or API bypasses.
- [ ] Login, MFA, step-up, and recovery tested across errors, slow networks, and diverse devices.
- [ ] Keyboard/screen readers and safe alternative verifications work; never claimed conformance solely from automated tools.
- [ ] Feedback distinguishes accepted, committed, pending, failed, and unknown; retries/idempotency prevent duplicate side effects.
- [ ] UX telemetry uses a minimal schema excluding unneeded credentials/PII, with bounded retention and reader controls.
- [ ] UI changes re-tested for backend authorization, state transitions, and auditing.
- [ ] A/B tests and rollouts keep minimum policy parity, security guardrails, and rollback triggers.
- [ ] Documented owners, finding severities, fixes, re-test plans, and evidence caveats.

## Takeaways

**The usability of security controls must be judged by safe behaviors and outcomes, not merely perceived convenience.** A cryptographically sound control that confuses users breeds workarounds, while a slick interface that loosens privileges is insecure. Study real tasks, measure both usability and protective effectiveness, test failure modes and accessibility, enforce authorization at trust boundaries, and collect minimal telemetry. Successful design enables **authorized users to do the right thing safely**, while **unauthorized actions remain denied, audited, and investigable**.
