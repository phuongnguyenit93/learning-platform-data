# Abuse response escalation

A spike in recovery requests can stem from an application bug, user retries, a spam bot, or an account takeover campaign. These scenarios can generate similar signals yet require different responses.

**Abuse response escalation** is raising the response level when evidence, impact, or urgency changes: from observation and local throttling to manual investigation or incident response. The goal is to prevent damage at an appropriate scope, preserve a recovery path for legitimate users, and keep attackers from steering the system's reaction.

In account recovery, an overly aggressive reaction can cause direct harm. If an unauthenticated caller can get the system to lock logins or revoke all of a victim's sessions simply by sending many requests, the defense mechanism has become a denial-of-service tool.

## 1. Separate suspicion, impact, and proof of ownership

Do not apply a single "high risk" label to every decision. At least three questions must be distinguished:

1. How well-founded is the belief that the behavior is harmful?
2. How severe is the ongoing or potential damage?
3. What proof of account control has the person requesting recovery provided?

| Signal | Can support the inference | Does not prove by itself |
| --- | --- | --- |
| Many requests from one network | The source is generating abnormal load | The target account has been compromised |
| Many sources targeting one delivery channel | A flooding campaign or distributed probing is underway | All active sessions belong to an attacker |
| Multiple wrong code entries | Possible evidence guessing | The user no longer holds legitimate access |
| User lost cookies or switched devices | Unfamiliar context | Malicious behavior is occurring |
| Report of unauthorized MFA change via verified channel | Grounds to investigate takeover | Every detail in the report is already confirmed |
| Evidence of a stolen session | Grounds to isolate the affected session | Verification can be skipped in another recovery transaction |

An anti-bot score is not proof of ownership. Having many alerts also does not turn a support case into "verified" automatically.

Separating these questions helps select the right measure. Bulk emailing may require curbing dispatch-channel side effects; evidence of a compromised session may require access isolation workflows.

## 2. Identify the target before escalating

Every decision should state clearly what it is protecting:

- **User's delivery channel:** reduce unwanted emails, SMS messages, or calls.
- **Service resources:** keep queues, databases, verifiers, and providers within capacity.
- **Recovery evidence:** curb guessing, replay, or transferring evidence across transactions.
- **Account control:** block unauthorized password, MFA, or passkey changes.
- **Legitimate recovery capability:** avoid blocking the account owner alongside harmful traffic.

Not every objective requires changing account state. For instance, throttling SMS resends does not necessarily require revoking signed-in sessions.

OWASP recommends avoiding account modifications, such as account lockouts, before a valid token is presented in forgot-password flows. This is a key anchor when designing responses to public requests. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 3. An illustrative response-level model

The table below is a design model for this lesson, not a mandatory standard tiering scheme:

| Level | Appropriate situation | Applicable actions | What must be protected |
| --- | --- | --- | --- |
| Observe | Weak signals, no significant impact seen yet | Aggregate events, track trends, increase permitted diagnostics | Do not add friction solely from a single isolated signal |
| Local containment | Clear abuse on a source, transaction, or side effect | Limit resends, coalesce jobs, increase interaction checks, or halt one transaction per policy | Do not lock the entire account by default |
| Owned investigation | Multiple correlated signals, prolonged impact, or takeover triage needed | Assign case to owning team, inspect evidence, make authorized decisions | Preserve verification standards and bound staff privileges |
| Incident response | Broad impact or serious evidence requiring coordination | Isolate affected scope, coordinate capacity, handle credentials or sessions per policy | Perform sensitive changes only with proper grounds and authority |

The levels are not a strictly sequential ladder. Credible evidence of active credential exploitation may require jumping straight to incident response. Conversely, thousands of rejected requests with no impact do not automatically warrant revoking sessions across thousands of accounts.

Urgency also differs from confidence. A rapid SMS burn may force the system to cut sends immediately to protect budget while attribution of who is behind it remains unclear.

NIST SP 800-61 Rev. 3 places incident response within risk management activities, covering preparation, detection, response, and recovery. This article's tier model is a concrete instantiation for recovery flows, not a NIST-prescribed taxonomy. Reference [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final).

## 4. Choose the smallest scope sufficient to reduce harm

Before widening scope, determine which entity the signal attaches to:

~~~text
One transaction
    → one side effect or dispatch channel
    → a source group or a destination
    → a tenant or service partition
    → the entire service
~~~

These are scope options, not a mandatory sequence.

For example, if one source is guessing codes on a transaction, further attempts in that transaction can be stopped per policy. If many sources flood the same destination, total notifications to that destination must be controlled rather than blocking only individual IPs.

When an SMS provider suffers widespread slowdown, raising "account under attack" alerts for every user can be wrong. First distinguish operational incidents from abuse and limit amplifying retries.

Service-wide scope should be chosen only when impact or resource limits genuinely demand it. It must carry a decision owner, impact monitoring, and a plan to narrow scope when conditions permit.

## 5. Define escalation conditions with contextual data

An escalation condition should combine:

- Behavior type and observation time window.
- Freshness, reliability, and origin of signals.
- Scope of affected entities.
- Actual impact such as send counts, latency, or unauthorized changes.
- Outcomes of active mitigations.
- Data quality and known unknowns.

Counting raw alerts easily creates feedback loops: one request generates multiple events, and each event pushes severity higher. Deduplicate and correlate events by transaction or campaign while retaining visibility into independent sources.

Illustrative condition patterns:

| Combined observation | Potentially appropriate response |
| --- | --- |
| Unusual traffic, but send count and latency remain controlled | Continue observing; evaluate effectiveness of current limits |
| Multiple sources push actual dispatches past a channel budget | Curb side effects and assign investigation ownership |
| Legitimate users repeatedly blocked after a policy change | Investigate policy or operations; do not assume additional attacks |
| Verified report paired with traces of unintended authenticator change | Route to account takeover investigation workflow |
| Abuse pushes queues or providers near capacity exhaustion | Coordinate incident response scoped to affected resources |

Concrete numeric thresholds must be set by the product based on traffic and risk tolerance. Low data confidence should not be masked behind a deceptive-looking precise risk score.

## 6. Record decisions as trackable objects

Do not store merely "escalated to high." A decision needs enough information to show its rationale, scope, and validity.

Conceptual model:

~~~text
AbuseResponseDecision
  decisionId
  policyVersion
  scopeType
  scopeReference
  evidenceReferences
  reasonCode
  action
  authority
  owner
  createdAt
  reviewAt
  expiresAt
  expectedStateVersion
  applicationState
  resultReference
~~~

Meaning of key fields:

**Evidence references:** point to protected internal data rather than copying tokens or full verification responses into the record.

**Authority:** indicates whether the action comes from an approved automated policy or an authorized manual decision. A scoring engine does not implicitly hold authority to make arbitrary sensitive changes.

**Owner:** identifies who is responsible for intake, evaluation, and closing the measure. Dropping into an unowned queue does not mean it has been handled.

**Review and expiry:** specify when to review and the lifespan of temporary measures. Not every form of containment should auto-expire; confirmed compromised credentials require appropriate recovery conditions.

**Application state:** distinguishes proposed, in-progress, applied, and failed decisions. Pushing a command into a queue is not proof the mitigation took effect.

Response decision state should be kept separate from account-owner verification state. Escalating an investigation must not automatically transition a transaction to "authorized to change MFA."

## 7. Enforce decisions without duplicate or stale mutations

In multi-instance systems, the same campaign can generate multiple decisions nearly simultaneously. Beyond deduplicating alerts, execution actions must be protected.

Illustrative flow:

~~~mermaid
flowchart TD
    A["Aggregate signals"] --> B["Evaluate policy and impact"]
    B --> C["Create decision with scope, authority, and version"]
    C --> D["Check current state"]
    D --> E["Apply action with concurrency control"]
    E --> F["Record actual outcome"]
    F --> G["Monitor impact and review time"]
    G --> H["Hold, adjust scope, or end per conditions"]
~~~

Execution principles in this design:

- Use decision IDs or operation IDs to avoid repeating the same side effect on retries.
- Check state version before applying a change derived from stale data.
- Never let a late-arriving automated decision overwrite a newer manual decision.
- Record execution failures; do not report "isolated" if the command did not succeed.
- On expiration, remove only the restriction created by that decision, not all active restrictions.

For example, a timer trying to lift an old send throttle must verify that it still owns that restriction. If staff placed another measure based on newer evidence, the timer must not inadvertently wipe that measure too.

If actions traverse external systems, monitor outcomes and handle unknown states. Do not assume a timeout means the action did not happen and retry endlessly.

## 8. Manual investigation must not become a shortcut

Escalating to humans helps when automated signals cannot distinguish abuse, operational bugs, and genuine recovery needs. Yet support pressure is also an attack surface.

A useful handoff must state:

- Observed impact and affected scope.
- Available evidence, confidence, and unconfirmed points.
- Mitigations already applied and their results.
- Verification status of the requester.
- Next decision required from an authorized party.
- Review time and responsible owner.

Staff should not be asked to read OTPs, recovery tokens, or backup codes in chat just to "confirm quickly." Use the designed evidence-intake workflow with appropriate access controls.

A case with many urgent messages does not gain higher security priority. If flooding tickets allows skipping verification steps, escalation has become a way to downgrade assurance.

For sensitive actions like changing recovery channels or removing MFA, staff privileges must be bounded by role and policy. When a product requires an additional reviewer or approver, investigation workflows must preserve that requirement.

## 9. Protect legitimate users' recovery paths

Real users who just lost a device often lack cookies, browser history, and the ability to answer challenges on the old device. Those are also the exact signals that can make automated systems suspicious.

Response measures must distinguish between:

- Preventing additional side effects, such as bulk SMS sending.
- Preventing unlimited evidence guessing.
- Halting a problematic transaction.
- Changing account access permissions or state.

These four actions must never be treated as equivalent.

When throttling resends, someone holding valid evidence should still have a continuation path per policy if conditions allow. That path still requires guess protection, expiration checks, and proper evidence consumption; it is not a security-bypass exception.

Public guidance should state what next step can be taken. For example:

~~~text
Additional instructions cannot be sent at this time.
If you have already received instructions, please continue using them.
You can also use the official support process.
~~~

Messages must match the context the user is authorized to know. At unauthenticated entry points, avoid disclosing that a specific email is under investigation or that an account exists.

Alternative support channels also need capacity and abuse controls. Routing all blocked traffic into an unbounded manual queue merely creates a new bottleneck.

## 10. Notify purposefully and avoid amplification

Notifications can serve different purposes:

| Notification type | Purpose | Design requirement |
| --- | --- | --- |
| Guidance for person recovering | Clarify next steps | Do not leak thresholds or detection formulas |
| Security alert for account owner | Detect and respond to suspicious changes | Use established channels still consistent with trust level |
| Internal operational notice | Coordinate response | Include owner, scope, and evidence links |
| Service disruption notice | Explain widespread impact | Do not publish lists of targeted accounts |

Do not send an alert email for every blocked request. An abuse wave can turn alerting mechanisms into a second flooding tool. Similar events can be aggregated and rate-limited per policy.

However, do not aggregate blindly to the point of losing notification of an important security change that actually occurred. Failed attempt alerts and authentication-method change notifications carry different meanings.

If a recovery channel shows signs of compromise, do not assume that channel is safe for sending all sensitive instructions. Channel selection must rely on situational evidence and policy, never treating a new address supplied by the caller as trusted.

## 11. De-escalation and recovery are part of the decision

A temporary measure lacking exit conditions can keep users restricted long after abuse has stopped.

Before applying, define:

- Which signals allow lowering the level or narrowing scope.
- The stable observation period required by policy.
- Who has authority to terminate the measure.
- Which changes can be safely reversed.
- Which states must be re-verified before restoring operations.

Different thresholds can be used for escalating and de-escalating to avoid flapping around a single cutoff. This is the concept of hysteresis: brief fluctuations do not repeatedly flip system modes.

Expiration of a send throttle does not mean credentials confirmed stolen are safe again. Likewise, dropping traffic may signal an attacker pausing, not proof the account owner was verified.

When de-escalating, do not automatically restore revoked sessions, consumed tokens, or authentication methods removed due to compromise. Restoring service and restoring account control are related but distinct decisions.

Side-effect indicators must also be watched: legitimate user completion rates, support ticket counts, wait times, and actual notifications sent. Traffic dropping because everyone is blocked is not inherently a good outcome.

## 12. Example: from email flooding to MFA-change investigation

Linh loses her phone and starts recovery. Simultaneously, distributed traffic targets her email.

**Early stage:** the system sees sends climbing without evidence of account compromise. Appropriate measures are curbing dispatch-channel side effects, deduplicating jobs, and observing. Revoking all of Linh's sessions based solely on request count would hand outsiders disruption power.

**As impact persists:** the owning team receives a clearly scoped case, actual dispatch telemetry, and policy state. They determine whether limits are being bypassed via another endpoint or if a provider is retrying abnormally. This still does not prove who controls the account.

**When new evidence emerges:** Linh reports via a verified channel that MFA was changed without authorization, and system data shows the corresponding change. The incident shifts to takeover investigation. Authorized personnel isolate compromised grants or methods per policy while preserving a verification workflow to restore Linh's access.

**At closure:** the send throttle is reviewed against its exit conditions. Credentials confirmed compromised are not automatically re-enabled just because the email campaign stopped. The record documents actual actions taken, remaining uncertainties, and the owner of recovery work.

The turning point in the example is that evidence and impact changed, so response scope changed accordingly. Escalation protects the recovery flow when each step has an objective, authority, and exit condition, rather than merely ratcheting up severity based on alert counts.
