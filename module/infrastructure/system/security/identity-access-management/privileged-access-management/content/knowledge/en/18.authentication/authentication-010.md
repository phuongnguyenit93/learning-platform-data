# Locking an identity on anomaly in PAM

## 1. Objective of identity locking

In a Privileged Access Management system, **locking an identity on anomaly** means applying a restricted state to an identity when risk signals require containment or investigation. Scope may include blocking new PAM sessions, blocking activation of special permissions, or disabling authentication capability at the identity source.

Locking is an access control measure. It does not by itself prove compromise occurred, nor does it automatically revoke all ability to use already-existing permissions.

For example, An's administrative account shows a session from an unrecognized environment accompanied by requests to targets outside planned work. The organization can block issuing new sessions to bound risk while verifying. Yet already-open sessions, issued tokens, SSH keys, and tasks on targets still require separate inspection.

An effective design must answer:

- Which signals suffice to trigger which actions?
- Which identity is actually affected?
- At which layer and within what scope is the lock applied?
- Which permissions, credentials, and sessions remain usable?
- Who holds authority to remediate and unlock?
- Which evidence confirms outcomes, and what remains unknown?

The goal is to reduce unauthorized privilege usage, preserve necessary operations within designed bounds, and maintain investigative capability.

## 2. Distinguishing types of locks and revocations

The phrase "account lockout" is often used for different actions. Explicitly record the enforcement layer.

| Action | Expected direct result | What is not automatically proven |
|---|---|---|
| Login rate limiting | Reduces processed requests | That someone holding a valid session lost permissions |
| Failed-login lockout | Prevents certain new auth attempts per config | That the account was genuinely compromised |
| Restriction in PAM | Stops issuing certain new PAM permissions or sessions | That SSH, API, or console paths outside PAM are blocked |
| Disable at IdP or directory | Stops new auth or issuance per source capability | That all applications revoked old sessions |
| Revoke entitlement or grant | Removes corresponding authorization conditions | That issued tokens or sessions immediately expire |
| Invalidate tokens or cookies | Reduces usability of that artifact per system semantics | That all other tokens, cookies, and apps finished processing |
| Terminate gateway session | Stops interaction through that session per capability | That background tasks on the target stopped |
| Revoke credential | Prevents credential use per enforcement mechanism and timing | That sessions already authenticated with it self-close |
| Lock account on target | Restricts target account per platform | That shared consumers are unaffected or no other path exists |

An API accepting a command is not proof that the desired state has been enforced across every related point.

In reports, state "blocked new issuance in PAM" or "confirmed gateway session terminated," rather than a blanket "locked all access" without sufficient evidence.

## 3. Identifying the right identity and scope

### 3.1. Use stable identifiers

Display names and emails can change or collide. Decisions must attach to identifiers per system mechanisms, including the appropriate issuing source or administrative domain.

One person may have:

- A daily work account.
- A separate administrative account.
- Guest or vendor accounts.
- Sessions and grants across multiple applications.
- Keys or certificates issued for privileged work.

A target account may also be used by multiple PAM sessions. Do not assume every object sharing a name or email is the same identity to lock.

### 3.2. Mapping human users to technical accounts

Suppose An logs into PAM with a personal identity, while the gateway uses a technical `diagnostics` account to enter servers. When risk attaches to An, the system must know which sessions and grants belong to An.

Locking the `diagnostics` account on targets can impact other users or automation if shared. That measure may be necessary in a specific situation, yet must be chosen with understood scope and impact.

Being able to link human identity, requests, grants, accounts, and sessions lets the organization apply restrictions far more precisely.

### 3.3. Separating humans and workloads

Workloads may have tokens, certificates, service accounts, or platform identities with lifecycles distinct from human accounts.

An alert on a workload must consider dependencies and potential service impact. Do not mechanically apply a "call the user to verify and reset MFA" procedure to an automated process.

Conversely, do not cite having consumers as an excuse to exempt an account from all controls. Have restriction and recovery options suited to that identity type.

## 4. Anomaly signals to evaluate

### 4.1. Authentication signals

May include:

- Multiple failed logins following unusual patterns.
- Repeated MFA prompts unrecognized by the user.
- Authentications from environments or devices failing policy.
- Authenticator changes or account recovery outside expected procedures.
- Use of fallback methods not meeting session requirements.
- Signs a token or session artifact is used outside permitted context.

These signals carry varying levels of certainty. Not every authentication failure proves account compromise.

### 4.2. Privilege signals

Other examples include:

- Requesting or using permissions on targets unrelated to work.
- Elevating privileges or adding credentials outside approved changes.
- Exporting secrets beyond granted scope.
- Opening unusually many sessions relative to usage profile.
- Unauthorized edits to PAM policy, key sources, or evidence stores.
- Retaining access after assignment, contract, or window ends.
- Target activity inconsistent with granted role and task.

Cross-check against maintenance windows, incidents, failovers, automation, and legitimate work. A rare operation may have a legitimate reason, yet that reason must be verified.

### 4.3. Network and location signals

IP addresses, inferred locations, or travel times can aid evaluation. However, VPNs, NAT, mobile networks, proxies, egress changes, and inaccurate geolocation data can yield misleading signals.

Do not use a new address as sole proof of account takeover. Nor treat a familiar address as a safety guarantee if the host or session there is compromised.

### 4.4. Signal quality and freshness

Each signal needs a source, timestamp, and confidence scope. Distinguish:

- When the event occurred.
- When the system received it.
- When evaluation and action occurred.
- Missing or unverified data segments.

A late-arriving event should not be treated as brand-new behavior without checking context. When log sources experience gaps, "no new alerts" does not automatically equal "risk is gone."

## 5. Selecting actions by certainty and impact

Not every anomaly requires disabling the entire account. A policy can apply graded responses:

| Illustrative situation | Designable action | Considerations |
|---|---|---|
| Weak signal, insufficient data | Increase monitoring or request additional verification | Do not label as confirmed compromise |
| Authentication evidence insufficient for task | Require step-up or deny that task | Step-up does not replace entitlement |
| Frequency abuse from one source | Throttle by source or appropriate flow | Avoid making it too easy to lock out others |
| Risk tied to one specific session | Stop or isolate session within authority | Track status on targets |
| Risk against a privileged identity | Block new issuance and handle related grants, tokens, sessions | Scope may span beyond one application |
| Suspected credential exposure | Revoke or rotate credential per response plan | Inspect all accepted sources and consumers |
| Identity source compromised | Re-evaluate accepting evidence from that source | Do not merely reset one user password |

This table describes design options, not a universal response scale for every organization.

Weigh simultaneously:

1. Certainty of the signal.
2. Impact if access continues.
3. Impact of mistaken or overly broad locking.
4. Observability and recovery capability.
5. Authority delegated to systems or responders.

For high-confidence, high-impact behavior, procedures may permit immediate restriction within delegated authority. Subsequent review must not become an excuse to automatically prolong dangerous permissions once response measures are clear.

## 6. Avoiding turning account lockout into denial of service

Lockout mechanisms based solely on failed login counts can be abused to disrupt account owners. Privileged and shared accounts especially require assessing impact.

Platform-dependent options may include:

- Rate limiting by source, device, or flow before widening scope.
- Distinguishing password mistakes, integration bugs, and session-hijack signals.
- Applying delays or appropriate challenges.
- Using multiple signals before triggering broad locks.
- Providing reporting and recovery paths for legitimate users.
- Monitoring patterns that repeatedly trigger locks.

Do not remove all automatic locks out of fear of false lockouts. The aim is explainable conditions and scope, verifiable data, and clear accountability.

A configuration error causing a workload to continuously authenticate with stale credentials can also generate mass failures. Locate that consumer rather than merely unlocking and letting failures repeat.

## 7. Lifecycle of a restriction decision

An illustrative logical model:

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> RESTRICTED: Signal requires restriction
    RESTRICTED --> LOCKED: Review requires broader lock
    RESTRICTED --> RECOVERY_PENDING: Initial verification completed
    LOCKED --> RECOVERY_PENDING: Eligible for recovery review
    RECOVERY_PENDING --> MONITORED: Scoped restoration
    MONITORED --> NORMAL: Closure criteria met
    RECOVERY_PENDING --> LOCKED: Conditions unmet
    MONITORED --> LOCKED: New risk
~~~

These are decision-management states, not a requirement for every product to use these exact labels.

Distinguish desired state from actual state across components. An identity may sit in case state LOCKED while:

- PAM has blocked new issuance.
- IdP has received the disable request.
- An application still holds a session.
- The gateway closed the channel.
- The target has an unconfirmed outcome.

Do not collapse those outcomes into a single success flag.

Decisions should include an ID, reason, owner, scope, timestamp, re-evaluation conditions, and related actions. If an automatic re-evaluation timer exists, timer expiration does not automatically prove the identity is safe to unlock.

## 8. Flow from alert to enforcement

### 8.1. Intake and normalization

Verify alerts originate from appropriate sources with enough data to identify the target object. Do not let an unverified field in an alert arbitrarily decide which identity or target gets disabled.

Preserve references to source events and record how the system derived scope. If identity is ambiguous, never lock an account solely on matching display names.

### 8.2. Evaluate and record the decision

Check policy, certainty, existing permissions, and projected impact. Determine whether automated action is authorized or requires an authorized human decision.

Record the decision before or alongside appropriate enforcement so reconciliation is possible. Do not create states where a system locked an object without knowing which alert or person is accountable.

### 8.3. Layered execution

A logical sequence for risk involving a privileged user might be:

~~~text
1. Block issuing new permissions and opening new sessions in PAM scope.
2. Invalidate unused launch permissions and related grants.
3. Handle identity source, tokens, and cookies per each system's capability.
4. Handle gateway sessions belonging to the subject.
5. Verify or handle sessions, accounts, and tasks on targets.
6. Assess credentials, keys, or certificates potentially usable out-of-band.
7. Collect results, perform bounded retries, and hand off incomplete items.
~~~

This is not a mandatory order for all incidents. Certain actions may need different coordination or prioritization to meet goals and limit impact.

The key point is never stopping at step 1 and claiming all layers have been revoked.

### 8.4. Post-action verification

Check results per component semantics:

- Has new-issuance state changed?
- Which grants were removed?
- Which tokens were handled and which systems still use caches?
- Which sessions stopped versus merely disconnected?
- Which credentials can still perform new authentications?
- Are there SSH, API, or console paths outside PAM?

If confirmation is not received, record PENDING or UNKNOWN per the operational model. A timeout is neither guaranteed success nor guaranteed failure.

## 9. Handling retries, duplicate events, and concurrent changes

### 9.1. Avoid unintended duplicate actions

An alert may be resent; an execution command may finish while the response is lost. Use identifiers and reconciliation so retries do not create out-of-scope side effects.

For instance, retrying a stop-new-issuance action differs from repeatedly triggering credential rotation waves. Each action type needs its own semantics.

Do not count the same event propagated through multiple sources as multiple independent pieces of evidence if they share the exact same origin.

### 9.2. Prevent unlocks from overwriting newer restrictions

Suppose a recovery workflow is unlocking an identity while a new alert demands continued locking. Applying "last write wins" can yield outcomes violating policy.

Use appropriate mechanisms such as decision versions, conditional updates, or checking open cases. An unlock request must confirm no active blocking conditions remain within the evaluated scope.

If multiple sources create restrictions, know who holds authority to lift which restrictions. Closing one case does not automatically delete a hold placed by another case.

### 9.3. Preserve the difference between expiration and safety

An automatic restriction may have a TTL to force re-evaluation, yet should not erase a manual hold or unresolved incident merely because a timer ran out.

Similarly, failed retries must not automatically return an identity to normal state. An owner and mechanism for handling unconfirmed items are needed.

## 10. Illustrative policy

~~~yaml
# Pseudocode describing intent, not a configuration to deploy directly.
decision:
  case_id: PAM-IDENTITY-EXAMPLE-018
  subject_ref: trusted-source-and-stable-subject-id
  scope: privileged_access_for_this_subject
  reason: correlated_session_and_privilege_anomalies
  policy_version: identity-containment-example-v2

containment:
  block_new_pam_grants: true
  invalidate_unused_launch_permissions: true
  review_active_sessions: true
  apply_session_actions_within_authority: true
  assess_identity_provider_actions: true
  assess_credentials_and_direct_paths: true

evidence:
  link_source_events: true
  record_action_results_separately: true
  preserve_unknown_states: true
  do_not_log_raw_secrets: true

recovery:
  require_verified_subject: true
  require_remediation_evidence: true
  require_authorized_release: true
  check_other_active_holds: true
  restore_only_approved_entitlements: true
  review_after_restore: true
~~~

These fields do not prove a system possesses all capabilities. Implementations must map each action to components, authority, and outcome confirmation.

For example, a connector authorized only to block PAM grants cannot disable accounts at the IdP. If additional actions are needed, implement proper execution flows rather than logging success for unsupported operations.

## 11. Credentials, tokens, and sessions have separate lifecycles

### 11.1. Tokens and cookies

A token or cookie may continue working until expiration or until the verifier actually processes revocation, depending on architecture.

Understand how each application handles account state, caching, introspection, or supported revocation mechanisms. Do not assume disabling at the IdP is immediately recognized by every application.

Short-lived artifacts bound certain risks, yet do not automatically resolve long-lived sessions or other issued tokens.

### 11.2. SSH keys and certificates

Locking a user in PAM does not automatically remove public keys installed directly on targets. Know key acceptance sources and distribution scope.

Expired or revoked certificates can prevent new authentications per server checks. Running SSH sessions require separate handling if the goal demands stopping access immediately.

### 11.3. Passwords and shared secrets

If a secret is exposed, rotation may be necessary while assessing consumers and usage sites. Accounts or credentials shared with services increase the difficulty of per-user isolation.

Do not record "handled An's credentials" merely because one password was rotated when An also had access to uninventoried keys, tokens, or other secrets.

### 11.4. Tasks on targets

An already-launched command may continue after the gateway disconnects. A completed configuration change is not reversed by locking an identity.

Response scope may need to assess background tasks, created changes, newly created accounts, and persistence mechanisms. Those actions require appropriate authority, evidence, and owners.

## 12. End-to-end example: anomaly on an administrative identity

### 12.1. Context

An has a daily work account and a separate administrative identity for PAM. When on duty, the gateway uses a technical account to open server sessions.

The system receives multiple signals tied to the administrative identity: a new session from an unverified environment, requests to targets outside assigned duties, and a privileged action mismatching approved requests.

Signals are correlated by identifier and timestamp. They establish grounds for a restriction workflow, without yet determining who acted or root cause.

### 12.2. Initial containment

Under delegated authority, the system:

- Blocks issuing new sessions for that administrative identity in PAM.
- Invalidates unused session launch permissions.
- Identifies associated grants and sessions.
- Creates an incident case with source evidence.
- Routes actions requiring human handling to the right owners.

Do not automatically lock every same-named account or the daily work account without confirming scope and corresponding policy.

### 12.3. Handling sessions and target accounts

One gateway session is successfully terminated; another session still awaits confirmation on the target.

The technical account on the target may be used by other flows. The response team evaluates stopping An's session, locking the account, or handling credentials based on actual impact. Do not assume every consumer of the account is malicious.

The team also checks whether any SSH keys or direct administrative paths outside the gateway fall within remediation scope.

### 12.4. Verifying with the user

An is contacted through an appropriate verification channel and process. Do not merely send a notification into the very session or device suspected compromised and treat the reply as sufficient.

If the endpoint shows signs of compromise, changing passwords from that endpoint may not resolve the root cause. Coordinate device assessment and related evidence.

### 12.5. Per-layer outcome

Records might state:

~~~text
PAM new issuance: BLOCKED, confirmed.
Unused launch permissions: INVALIDATED, reconciled.
Temporary grants: REVOKED within inventoried scope.
Gateway session A: TERMINATED, confirmed.
Target session B: PENDING_CONFIRMATION.
Identity source: action per owner decision, separate result.
Credentials and direct paths: scope under assessment.
Identity recovery: NOT_AUTHORIZED_YET.
~~~

This is a more honest report than a "fully locked identity" flag while portions remain unconfirmed.

## 13. Conditions for unlocking an identity

### 13.1. Verify the subject

Properly identify the right person or workload via approved procedures. Never ask users to provide OTPs, recovery codes, or private keys to handlers.

For vendors, coordinate with sponsors and identity management teams. For workloads, identify service owners, execution sources, and credential configurations.

### 13.2. Understand root cause and remediate affected parts

Depending on the situation, it may be necessary to:

- Remediate affected endpoints or execution sources.
- Rotate or revoke related credentials.
- Review newly added authenticators.
- Inspect old tokens, cookies, and sessions.
- Verify permission changes or created accounts.
- Fix consumers causing repeated failed authentications.
- Reconcile direct access paths and key sources.
- Document inconclusive portions and residual risk levels.

Not every case requires all actions. Criteria should rest on cause, evidence, and policy, rather than a mechanical checklist.

### 13.3. Hold authority to unlock

Technical handlers do not automatically hold authority to accept all residual risks. Unlock decisions require the proper role and scope.

Before executing, inspect remaining active restrictions and other open cases. An account owner requesting unlock does not replace required approvals.

### 13.4. Restore least privilege

Restoring authentication capability does not mean restoring all pre-incident entitlements, keys, and exceptions verbatim.

It may be necessary to:

1. Restore the appropriate identity or authentication method.
2. Re-grant only still-needed, approved entitlements.
3. Require fresh authentication per policy.
4. Use JIT for subsequent work.
5. Verify a representative flow within safe bounds.
6. Monitor post-recovery conditions before closing the case.

Do not reinstate a key revoked due to compromise just to make logins faster.

## 14. Critical identities and emergency access

An account may be a needed administrative path during an incident. Therefore, designs require recovery and break-glass plans before incidents happen.

Emergency paths must define:

- Who is authorized to use them.
- From which environments.
- To which targets and tasks.
- How credentials are protected and retrieved.
- Time limits, evidence, and post-use review.
- How temporary permissions are closed and handled post-use.

If a routine identity is suspected affected, do not move everyone onto a shared emergency account lacking accountability.

For critical workloads, mechanisms to isolate consumers, rotate credentials, or fail over operations to another execution source may be needed by design. This is a service-architecture and response concern, not just an account-lock button.

Exceptions must be recorded accurately with owners and deadlines. Do not mark a response action complete if an unresolved limitation actually had to be accepted.

## 15. Evidence and notifications

### 15.1. What records must preserve

A reconcilable record should include:

~~~text
Case ID and applied policy.
Stable identity and affected scope.
Source signals with relevant timestamps.
Grounds, human or mechanism making the decision.
Actions requested at each component.
Outcomes, confirmation timestamps, and evidence sources.
Pending, failed, or unknown parts.
Related credential, permission, and session changes.
Recovery decision, authorized approver, and conditions.
Post-recovery verification results.
~~~

Do not log passwords, OTPs, private keys, or full tokens as evidence. Event identifiers and controlled object references can link sources together.

Evidence must be protected against unauthorized alteration or deletion under organizational retention models. Locking an identity is no reason to erase that person's history.

### 15.2. Notifying the right parties

Users need to know how to report and recover within appropriate scope. System owners need to know impacts on sessions or consumers. Response teams need sufficient details to act.

Do not include sensitive investigation details in every notification. Also do not rely solely on a channel that may be compromised to confirm identity and unlock.

Notification timing and contents must fit the situation. They must be defined in procedures rather than guessed individually by each connector.

## 16. Verifying the process

| Scenario | Outcome to observe |
|---|---|
| Multiple auth failures from a misconfigured consumer | Ability to identify the consumer and avoid futile unlock loops |
| One source intentionally causing errors for others | False-lockout risk and response scope assessed |
| Alert with colliding display names | Does not lock wrong identity solely from name |
| Block new issuance in PAM | No new grants or sessions through that flow |
| Old sessions still active | Separate actions and results rather than inferring from account state |
| Revoke tokens in one app | Does not automatically mark other apps finished |
| Keys installed directly on targets | Identified within credential-handling scope |
| API action times out | State reconciliation, retries, and owners exist for unclear items |
| Same alert resent | Does not trigger unintended duplicate impacts |
| Unlock concurrent with new alert | Does not overwrite active restrictions against policy |
| Restriction with TTL expires | Does not clear other holds or assume incident handled |
| Credentials shared with services | Impact assessed and outcomes distinguished per consumer |
| Impostor requests unlock | Cannot bypass verification workflow and authority |
| Recovery succeeds | Only valid permissions restored and verified |
| Unconfirmed outcome remains on target | Reports UNKNOWN or PENDING; not merged into PASS |

Verification must use identities and resources within permitted scope, prioritizing observable scenarios that avoid unnecessary disruption. Do not disable a shared production account merely to complete a test matrix.

Trackable metrics include time from signal to decision, to blocking new issuance, and to terminating sessions; count of unconfirmed items; false locks; improper unlocks; and access paths outside enforcement scope.

Do not measure locking speed alone. A system that locks very quickly yet locks the wrong identity or fails to revoke related sessions still misses the objective.

## 17. Applied exercise

An organization automatically locks a PAM account after multiple failed logins. The user still retains an administrative web session, an SSH session, and a key installed directly on a server. Operations checks only the disabled flag in PAM, then reports all privileges revoked. After a waiting period, the system automatically unlocks without reviewing the case or credentials.

Analyze:

1. Which layers were restricted and which lack evidence?
2. Are failed logins alone enough to conclude the identity was compromised?
3. What legitimate causes or false-lockout behaviors could exist?
4. Which identifiers and mappings are needed to locate exact sessions, keys, and target accounts?
5. Which actions could impact other consumers or users?
6. What conditions must be met before unlocking?
7. How can an old recovery action be prevented from overwriting a newer alert?
8. How should the outcome report be phrased when a target session remains unconfirmed?

A sound solution must specify decision grounds, restriction scope, enforcement layers, and evidence. Locking an identity is the starting point of a controlled response chain; outcomes must be verified against every actual access capability.
