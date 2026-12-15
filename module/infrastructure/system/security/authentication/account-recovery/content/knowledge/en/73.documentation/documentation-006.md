# Recovery threat documentation — Documenting threats in account recovery

## 1. What decisions does this documentation support?

A diagram showing "send code → verify code → reset password" does not explain how the system protects accounts when a mailbox is compromised, a support agent is deceived, or a grant is used concurrently across two processing regions. When such assumptions live only in designers' memories, implementation and operations teams easily disagree on what authority recovery may grant.

**Recovery threat documentation** is the dossier describing what can go wrong in account recovery flows, conditions enabling it, impacts, mitigations, and grounds to verify those mitigations. The dossier must help readers answer: "Which scenario is under examination, which boundary could be crossed, who is accountable, and what remains unknown?"

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, scope covers lost passwords, MFA, passkeys, or authentication devices; granting replacement authority and post-recovery session controls also belong in the analysis. Never stop modeling the moment a user reaches the new-password screen.

Threat documentation supports design and risk assessment. It does not replace incident runbooks, user guides, or test reports. A documented threat does not mean a real vulnerability was found; a listed control does not mean it has been implemented or verified.

Diagrams, IDs, policies, and scenarios in this lesson are educational examples. They are neither audit conclusions on the module nor proof a system was exploited.

## 2. Use precise terminology to avoid turning assumptions into facts

| Concept | Meaning in dossier | Recovery example |
| --- | --- | --- |
| Asset | What needs protection | Authority to bind a new authenticator to an account |
| Actor | Person or system able to act | Stranger, holder of stolen session, staff with limited rights |
| Threat | Scenario that could cause harm | Password-reset grant used to replace MFA |
| Vulnerability | Proven flaw in design or implementation | MFA backend actually accepts wrong-purpose grants |
| Risk | Assessment of likelihood and impact in context | Privileged account control could be transferred |
| Assumption | Statement provisionally treated as true for analysis | Provider evidence binds to the right transaction |
| Security invariant | Property that must hold across all in-scope paths | Resetting one factor never authorizes replacing another |
| Mitigation / Control | Way to prevent, reduce, or detect a scenario | Checking purpose and action rights at backend |
| Evidence | Data supporting conclusions about a control | Integration tests, deployment configs, redacted decision traces |
| Incident | Harmful or suspected harmful event being handled | Signs of recovery unrecognized by account owner |

Do not write "there is an account takeover vulnerability" merely from an unverified plausible scenario. State the exact status: hypothesis to test, design review finding, issue reproduced in an approved environment, or verified operational event.

Similarly, never treat `"provider is secure"` as an unconditional fact. State which properties rely on the provider, what the application must check, and what happens when that assumption fails.

## 3. Lock scope and sources before listing threats

### 3.1. Scope must capture entry points and final effects

The dossier should identify the product, account classes, tenants or tenant groups, architecture baseline, recovery types, support channels, and systems capable of producing final effects. If an IdP exists, clarify what the IdP owns versus what the application still decides.

An illustrative scope:

```text
Model: TM-RECOVERY-EXAMPLE
Service: SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY
Architecture baseline: architecture-example-v4
Flows: password reset, MFA loss, passkey/device loss, assisted recovery
Account classes: customer accounts in the example design
Interfaces: web, mobile API, helpdesk API and provider callbacks
End effects: credential binding, credential removal and session decisions
Not assessed: implementation outside the example architecture
Open questions: recorded separately; not treated as verified assumptions
```

If excluding a component, state why and what dependencies remain. `"Provider out of scope"` does not justify ignoring callbacks targeting wrong accounts, replayed results, or provider timeouts pushing the app onto weaker paths.

### 3.2. Reference sources and usage limits

OWASP describes threat modeling as a systematic process requiring modeling the system, identifying what can go wrong, choosing responses, and checking results. Diagrams must clarify data flows and trust boundaries. See [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html).

OWASP Forgot Password Cheat Sheet highlights avoiding account disclosure, protecting tokens, and not relying arbitrarily on Host headers to build reset URLs. Those points are inputs for questioning rather than replacements for modeling every MFA or passkey flow. See [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

OWASP also stresses that MFA reset flows must avoid becoming MFA bypasses; recovery methods must be evaluated in application context. See [OWASP — Multifactor Authentication Cheat Sheet, Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

NIST SP 800-63B-4 separates recovery from replacing an authenticator when another authentication factor remains available; concrete requirements relate to assurance models and applicable methods. Do not assume an email OTP suffices for every account class. See [NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

Sources were referenced as of 24/11/2026. Threat IDs and technical criteria below are proposed by this lesson to organize dossiers, not official requirement IDs from those standards.

## 4. Inventory assets and actor capabilities

### 4.1. Assets go beyond passwords

| Asset | Why protect it? | Impact if misused |
| --- | --- | --- |
| Authority deciding which account recovers | Determines target of the entire workflow | Transfers rights to another account or tenant |
| Tokens, codes, and recovery grants | Carry authority to perform a step | Unauthorized holder continues flow |
| Identity evidence and verification results | Basis for granting replacement rights | Binds evidence to wrong subject, reuses stale decisions |
| Authenticator list | Defines which means can authenticate | Binds adversary's factor or removes valid factors |
| Recovery and notification addresses | Channels proving access or detecting changes | Adversary receives codes or owner misses change notice |
| Sessions, refresh tokens, access tokens | Ongoing access privileges | Adversary stays active after user thinks account recovered |
| Support staff privileges | Ability to view data and approve exceptions | Abuse or policy bypass via internal tools |
| Decision traces and policy configs | Explainability, investigation, and enforcement | Unknown who granted access; policy altered unchecked |
| Legitimate user's recovery capability | Account availability | Harassment, exhausting limits, or locking owner out |

### 4.2. State concrete capabilities instead of calling everyone a "hacker"

Actor profiles vary widely: someone knowing only an email, someone controlling the mailbox, someone holding a recovery code, someone holding a stolen session, support staff with limited rights, or an actor able to send concurrent requests.

A scenario must state what the actor already holds and what they lack. For instance, `"adversary holds mailbox without MFA"` differs from `"adversary holds a session issued after full-factor sign-in."` Conflating the two leads teams to misjudge conditions for replacing authenticators.

Do not assume every attacker can edit databases or compromise the whole IdP. Stronger compromise scenarios can be analyzed, yet must be placed in separate capability tiers so every threat does not collapse into an omnipotent attacker.

## 5. Map data flows and privilege boundaries

The illustrative architecture diagram below omits many implementation details. Edge IDs `F*` and boundaries `TB*` serve as references inside threat records.

```mermaid
flowchart LR
    subgraph TB1["TB1: Client and requester channel"]
        U["Requester / browser"]
    end
    subgraph TB2["TB2: Recovery service"]
        R["Recovery API and policy"]
        T[("Transaction / grant state")]
        R -->|F2: check and transition state| T
    end
    subgraph TB3["TB3: Access management"]
        C["Credential service"]
        S["Session / token service"]
    end
    subgraph TB4["TB4: Support systems"]
        H["Helpdesk and approval"]
    end
    subgraph TB5["TB5: External providers"]
        P["Messaging / evidence verification"]
    end
    U -->|F1: requests and proofs| R
    R -->|F3: processing request| P
    P -->|F4: result / callback| R
    H -->|F5: scoped decision| R
    R -->|F6: credential change authority| C
    R -->|F7: session decision| S
```

Sitting inside one subgraph does not mean every call is trusted. Diagrams show zones with distinct responsibilities or authorities; authentication and authorization checks remain required at necessary points. An internal network does not replace account, tenant, purpose, and transaction bindings.

### 5.1. Edge tables make diagrams inspectable

| Edge | Data or decision crossing | Question to document |
| --- | --- | --- |
| F1 | Identifier, proof, request signals | Which fields does the requester control; which does backend resolve? |
| F2 | State and single-use authority | Who can transition state; are there concurrency races? |
| F3 | Contact address or evidence to process | What is the minimum data; which provider routes are permitted? |
| F4 | Delivery result, verification outcome, or callback | How are source, freshness, and context verified? |
| F5 | Approval or exception request | Which role does what; is separation of duties required? |
| F6 | Authority to change password or authenticator | Which privileges does target service check itself vs. trusting generic calls? |
| F7 | Revoke or restrict ongoing access | Where and when do actions take effect, and how are errors handled? |

Documentation should add logs, backups, background jobs, and IdPs if present in real architecture. Do not omit them simply to keep the initial diagram tidy; they may hold tokens, decisions, or protected data.

### 5.2. Link threats to boundaries

A bullet saying `"risk of spoofed callbacks"` needs to specify `F4`, callback origin, sender proof, transaction binding, and the consuming service. Listing only the risk name leaves implementers unsure where to block it.

Similarly, helpdesk privilege escalation must examine both `F5` and `F6`. UI-level approvals are insufficient if the credential service lets another internal call skip all conditions.

## 6. Document states and protective invariants

An illustrative state model for discussion:

```text
REQUESTED → EVIDENCE_PENDING → VERIFIED_FOR_PURPOSE
          → POLICY_CONDITIONS_MET → ACTION_COMMITTED → COMPLETED

Other terminal branches: DENIED / EXPIRED / CANCELLED / REVOKED
Technical waiting states must be described separately if they exist in practice.
```

This is an illustrative model, not a requirement that code use these exact enums. What matters is distinguishing `"has proof"`, `"proof verified"`, `"authorized for specific purpose"`, and `"action effective."`

An internal set of invariants might read:

- A grant permits only actions issued for the exact account, tenant, and transaction.
- Proof used for one transaction cannot be reused in another transaction.
- Client-declared state cannot transition the backend to verified.
- Single-use authority creates no extra effects under replay or concurrent requests.
- Password reset never automatically grants MFA replacement or passkey binding rights.
- Provider failures or timeouts never make verification conditions disappear.
- Changing code-delivery or notification addresses must obey separate action authority.
- Recovery completion must never be claimed more strongly than actual credential and session state achieved.

Each invariant must link to enforcement points and checks. Never write `"everything fails closed"` as a blanket guarantee: specify which errors halt, wait, retry, or escalate, and whether any authority was granted prior to the failure.

## 7. Checklist to avoid missing recovery paths

The table below lists questions for the illustrative architecture. Each row must be evaluated against real scope; do not automatically assume all are existing vulnerabilities. `T-REC-*` IDs are lesson-assigned.

| ID | Scenario to review | Relevant point or boundary | Impact to assess |
| --- | --- | --- | --- |
| T-REC-01 | Response or timing reveals whether identifier has an account | F1 and transaction creation flow | Identity disclosure aiding targeting |
| T-REC-02 | Token or reset link leaked via URL, logs, referrer, or wrong recipient | F1, F3, and telemetry flows | Unauthorized party gains ability to continue recovery |
| T-REC-03 | Proof or verification result bound to wrong account/transaction | F1, F2, F4 | Valid evidence applied to non-matching subject |
| T-REC-04 | Correctly signed grant used for wrong purpose | F2, F6 | Escalating password-reset rights to MFA/passkey change |
| T-REC-05 | Replay or concurrent requests produce multiple mutations | F2, F6, and background jobs | Single grant yields unintended multiple changes |
| T-REC-06 | Support staff deceived or exceeds authority scope | F5, F6 | Manual recovery bypasses policy |
| T-REC-07 | Spoofed, stale, or authentic-source yet mis-scoped callback | F4 | Backend falsely trusts delivery or verification outcome |
| T-REC-08 | Expired or revoked grant still accepted on one branch | F2, F6 | Stale authority remains effective |
| T-REC-09 | Tenant swap or tenant-unbound identifier | F1, F4, F5, F6 | Mutating accounts outside permitted tenant scope |
| T-REC-10 | Credential changed yet adversary access persists out of policy | F7 and token-checking services | Ongoing account takeover post-recovery |
| T-REC-11 | Recovery spam exhausts budgets, resources, or messaging capacity | F1, F3, support queues | Legitimate user struggles to recover or faces harassment |
| T-REC-12 | Provider timeout or failover shifts system onto weaker branch | F3, F4, and policy selector | Access granted despite missing evidence |
| T-REC-13 | Missing logs or logs containing recovery secrets | Decision-logging flows | Unauditable, or telemetry leaks capabilities |
| T-REC-14 | Changing recovery address first and immediately using it to recover | Address management and F3 | Turning contact edit into account takeover path |

STRIDE can serve as a supplementary prompt set: spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege. Categories aid structured review; category labels do not replace concrete recovery stories. STRIDE usage in threat modeling is introduced in [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#threat-identification).

There is no need to force one threat per category or hit a quota. One scenario may touch multiple categories; what must remain clear are actor, conditions, path, and consequence.

## 8. How to write a threat others can test

A useful sentence template:

> Given [initial condition], [actor with specific capability] can [action] via [entry point or flow], violating [security invariant] and resulting in [impact].

Poor example:

> MFA risks being bypassed.

Actionable example:

> When an adversary already controls the mailbox yet lacks the account's MFA, they can submit a password-reset flow grant at the MFA replacement function if the target backend fails to check purpose. Authority to reset one factor would then expand into authority to enroll the adversary's authenticator.

The second sentence remains a hypothesis until backend evidence exists. Documentation must preserve `"if the target backend fails to check"` and a verification plan rather than asserting the implementation is broken.

### 8.1. Preconditions and success conditions

Preconditions describe what the actor already possesses prior to the scenario. Success conditions describe the final effect considered a violation. Do not use a `200` response as the sole success criterion if the harmful effect is binding a new authenticator.

An idempotent call may return the same response on retry without creating extra mutations. Conversely, an error response may still appear after part of a mutation already committed. Documentation must identify states and privileges to observe after the test.

### 8.2. Multi-step chains and AND/OR relationships

A hypothetical goal tree:

```text
Goal: possess an adversary-controlled authenticator on victim account
|
+-- Branch A [AND]
|   +-- Mailbox compromised per assumed scenario
|   +-- Obtained password-reset authority
|   +-- Found path using that authority on MFA/passkey replacement
|
+-- Branch B [AND]
|   +-- Can reach support workflow
|   +-- Causes workflow to accept insufficient or wrong-subject evidence
|   +-- Approval path leads to authenticator-binding authority
|
+-- Branch C [AND]
    +-- Holds grant or decision issued in one context
    +-- Can swap account/tenant or replay into another context
    +-- Enforcement point fails to preserve matching bindings
```

Branches A, B, and C are alternative paths at the goal level; conditions inside each branch must combine. This tree does not assert the real system contains all these paths. It helps teams see which boundaries need checking and which conditions remain unknown.

Omitting AND/OR labels can mislead readers into thinking knowing an email suffices to take over an account. Threat docs must express conditional relationships without exaggerating actor capabilities.

## 9. Illustrative threat record

The YAML below is a standalone threat record template, not a lesson-info schema or active configuration. IDs, owners, and references are synthetic data; the record sits in an unverified state.

```yaml
threatId: T-REC-04-EXAMPLE
modelId: TM-RECOVERY-EXAMPLE
title: Password-reset grant authorizes MFA replacement
architectureVersion: architecture-example-v4
scenarioState: hypothesis

scope:
  service: SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY
  flows:
    - password-reset
    - mfa-replacement
    - passkey-enrollment
  boundaries:
    - TB2
    - TB3
  dataFlows:
    - F2
    - F6

actor:
  capability: controls-registered-mailbox-in-this-scenario
  lacks:
    - currently-bound-mfa
    - authority-to-replace-authenticators

preconditions:
  - password-reset-can-issue-a-scoped-grant
  - target-endpoint-can-be-reached-by-the-requester
  - purpose-enforcement-at-target-is-not-yet-verified

securityInvariant: >-
  A password-reset grant cannot authorize MFA replacement
  or passkey enrollment without the required separate authorization.

impact:
  asset: account-authenticator-binding-authority
  consequence: unauthorized-control-of-an-authenticator
  affectedPopulation: pending-scope-assessment

assumptions:
  - id: A-MAILBOX-EXAMPLE
    statement: mailbox-compromise-is-an-explicit-attacker-capability
    basis: scenario-selection-not-a-verified-incident
  - id: A-ENDPOINT-EXAMPLE
    statement: target-reachability-must-be-confirmed-in-approved-test-scope
    basis: open-question

controls:
  - controlId: C-PURPOSE-EXAMPLE
    state: proposed
    enforcementPoint: credential-service-authorization
    ownerRole: identity-platform-example
    action: validate-purpose-and-action-specific-authority

verification:
  state: planned
  cases:
    - reject-password-grant-for-mfa-replacement
    - reject-password-grant-for-passkey-enrollment
    - preserve-existing-authenticators-on-rejection
  implementationRef: null
  testReportRef: null
  deploymentRef: null

risk:
  initialAssessment: not-assessed
  residualAssessment: not-assessed
  uncertainty: target-enforcement-not-yet-verified

response:
  disposition: pending-decision
  acceptanceRef: null
  nextAction: inspect-and-test-target-authorization-in-approved-environment
```

`scenarioState: hypothesis` does not mean a vulnerability exists. `controls[].state: proposed` does not mean code exists. `verification.state: planned` does not mean tests ran. Keeping these layers distinct prevents readers from over-interpreting a neatly filled record.

In real records, each open question needs an assignee and an appropriate review condition or deadline. Never plug in fake report paths or nonexistent approver names just to avoid `null` values.

## 10. Detailed example: compromised mailbox and MFA boundary

### 10.1. Context and what must be protected

The hypothetical architecture allows someone controlling a registered channel to initiate a password reset, whereas replacing MFA requires a separate recovery plan. The threat model proactively considers the mailbox already under adversary control; it does not assume that channel is always safe.

The asset to protect is authenticator management authority. The goal is not stopping mailbox holders from reaching the reset page, but preventing one flow's authority from expanding into out-of-policy actions.

### 10.2. Decision points that must be documented

Documentation should state which bindings a grant contains or references, which service has authority to verify them, and which endpoints commit final effects. UI or API-gateway checks do not prove every internal path is restricted.

A proposed control may have the credential service independently verify purpose, account, tenant, state, expiration, and action-specific permissions. Calls from web, mobile, helpdesk, and background jobs must cross corresponding authorization boundaries or have equivalent documented mechanisms.

Do not treat `"signed token"` as sufficient proof of authorization. Signatures can verify integrity and issuer per design, yet authorization semantics still depend on context and permitted-action checks.

### 10.3. Test criteria capable of falsifying claims

| Planned check | Observable outcome required |
| --- | --- |
| Submit password-reset grant at MFA replacement operation | Backend rejects for missing matching authority; existing factors preserved |
| Submit that grant to enroll a passkey | No valid registration created without matching authority |
| Trigger same mutation via support tool | No privilege escalation simply because request came from internal UI |
| Attempt grant for different account or tenant | Neither reads nor mutates out-of-scope objects |
| Attempt past expiry or post-revocation | Authority no longer takes effect |
| Execute valid password reset | Produces only effects permitted by that flow's policy |

This is a test plan, not `PASS` evidence. Outcomes must bind to code version, policy, config, and tested scope. If a helpdesk path remains untested, the dossier must preserve that limitation.

### 10.4. Residual risk

Blocking wrong-purpose grants does not solve all mailbox-compromise risks. The adversary can still act within whatever privileges valid policy grants through that channel. The threat record must state residual risks rather than closing `"mailbox compromise"` after one rejection test.

If policy later permits stronger recovery via another evidence combination, re-evaluate the combination and evidence-independence assumptions. Never treat two checks over the same compromised channel as two independent protections.

## 11. Detailed example: single-use authority and distributed failures

### 11.1. Threat statement by impact

A testable description:

> When a valid grant can be consumed by multiple processes, concurrent requests or error retries can produce multiple authenticator changes if claiming authority and executing the mutation do not preserve the single-use invariant.

This threat does not require an actor capable of forging signatures. Even a valid grant can be exercised beyond its allowed count if the system mismanages state. Actor profiles and test intent must be recorded clearly; do not equate all user retries with attacks.

### 11.2. Documentation must name the authoritative consumption point

Specify where grants live, which step transitions them to consumed, whether credential effects share the same transaction or span another, and which states retries reach after each failure point.

If grants and credentials share one database, analyze the chosen transaction or conditional-update mechanism. If credentials reside in a separate service, a local transaction does not cover the remote call. Documentation must describe idempotency protocols, intermediate states, and failure recovery.

An outbox pattern aids consistency between local state and emitting intents/events per design; it does not magically make external provider or service side effects happen exactly once. Never substitute an architectural pattern name for boundary analysis.

### 11.3. Test and observation plan

| Failure or race point | What to verify |
| --- | --- |
| Two processes claim the same grant | Only the permitted effect takes hold; no unintended extra credentials |
| Crash after claiming authority before changing credential | Clear recovery state; neither permanently stuck nor minting unchecked privileges |
| Timeout after target service may have committed | Retries determine or reconcile outcome; no multiplied side effects |
| Duplicate callbacks or events | No extra privileges minted from an already-handled decision |
| Regional failover while state replica lags | Stale replica never re-permits a consumed grant |
| Error response despite committed mutation | System detects and reconciles true state rather than trusting HTTP codes alone |

Conclusions must rely on persisted mutations, active authenticators, and post-action privileges. Identical responses may be valid idempotency; an error response does not prove zero effect occurred.

## 12. Link threats to controls and evidence

A threat becomes useful when it drives owned decisions. Controls must separate into preventive, detective, or response-supporting measures, because they yield different effects.

Sending notifications helps account owners detect changes. It does not prevent unauthorized changes. Rate limits make code guessing harder; they do not fix wrong-purpose grants. Complete logs aid investigations; they do not revoke adversary sessions.

| Threat or objective | Example proposed control | Appropriate evidence needed | Limits of evidence |
| --- | --- | --- | --- |
| Wrong purpose | Action-level authorization check at mutating service | Cross-purpose grant tests across entry paths; enforcement review | Testing one endpoint does not cover all internal paths |
| Replay or race | State and idempotency mechanisms aligned to data boundaries | Concurrency, timeout, crash, and side-effect reconciliation tests | Single-threaded unit tests do not prove distributed behavior |
| Wrong tenant | Tenant bindings in decisions and target objects | Cross-tenant request/callback/approval tests | Payload having tenant ID does not prove enforcement |
| Helpdesk overreach | Action, case, and policy-scoped rights; dual approval if modeled | Permission matrices, under-privileged role tests, redacted decision samples | Training docs do not prove backend enforces limits |
| Mis-scoped callback | Source auth and bindings to request, account, transaction, purpose | Spoofed, stale, duplicate, and mis-bound callback tests | Source verification does not prove payload grants all rights |
| Out-of-policy lingering sessions | Scoped revocation or restriction process with clear timing | Old-token tests at every in-scope enforcement point | Deleting one session row does not prove gateways block it |
| Token exposure via telemetry | Allowlisted log schemas; pipeline controls | Log, trace, proxy, and queue checks with synthetic data | App log inspection misses providers or edge |
| Recovery harassment | Appropriate limits, resend handling, and owner recovery options | Load and abuse tests on test accounts | Single-IP throttling misses distributed sources |

An evidence record should specify code version, policy, config, environment, test scope, methodology, outcome, and limits. When missing evidence, record the gap and next action; never mark `PASS` simply for linking a pull request.

### 12.1. Every conclusion must carry scope

One can write: `"Verified web and mobile paths at stated baseline; helpdesk path awaiting testing."` This is far more useful than `"threat mitigated"` while an equally capable mutation path remains unevaluated.

Do not discard old evidence's value when a new gap appears. Keep evidence scoped to what it covered, note affected areas, and reopen unsupported conclusions.

### 12.2. Decision traces must support reconciliation

A decision event may record transaction reference, policy version, action type, outcome category, reason code, and executing role. These fields link operations to threats and tests without storing secrets.

If automated tooling parses support tickets or documents, requester-submitted content remains untrusted data. Text inside a ticket must never become instructions altering policy, skipping verification, or invoking privileged tools. Threat documentation must describe boundaries between support content and backend authority if such components exist.

## 13. Prioritize risks and record uncertainty

A threat record should capture consequence, feasibility in the chosen context, potentially affected population, and assessment confidence. Not every open question deserves equal priority, yet `"unknown"` must never default to `"low risk."`

An illustrative qualitative entry:

```text
Threat: T-REC-04-EXAMPLE
Impact: may transfer account authenticator management authority
Exposure: depends on actual endpoints and grant types; inventory incomplete
Likelihood basis: scenario explicitly assumes adversary controls mailbox
Confidence: low regarding target implementation; enforcement check needed
Priority rationale: high consequence and unverified privilege boundary
Next action: inventory mutating paths, review, and test in approved scope
```

Never call likelihood `"high"` simply because a scenario sounds scary. If due to public endpoints, common actor privileges, or evidence of similar flaws in the system, cite those reasons. If assumed to stress-test design, label it clearly as an assumption.

### 13.1. Scores do not manufacture precision

Organizations may choose qualitative scales or scoring methods. Define what levels mean, evidence bases, and prioritization rules. Multiplying two self-estimated numbers does not produce calibrated probabilities or loss figures.

For privileged account recovery, consequences can differ sharply from ordinary accounts. When one flaw carries vastly different impact by account class, preserve that breakdown rather than averaging away the critical group.

### 13.2. Responses and residual risk

A decision may eliminate unnecessary privilege paths, add controls, restrict scope, or formally accept residual risk under authority. Relying on a provider does not erase risk; identify what responsibility shifts versus what the team must still enforce.

If accepting risk, record the authorized person/role, rationale, scope, expiration or review trigger, and compensating measures. Never treat reviewer silence or a closed issue as risk acceptance.

Do not close a threat solely because detection was added. If the original goal was preventing unauthorized grants, post-grant alerts address only part of the problem; the remainder must be assessed and disclosed.

## 14. Organize dossiers to stay usable and secure

A threat dossier may include a summary, architecture diagrams, asset lists, assumptions, threat register, handling decisions, test links, and change history. Multiple files are unnecessary; structure simply needs clarity so accountable roles can locate facts.

### 14.1. Tier content by access need

| Content group | Who needs it | Protections to consider |
| --- | --- | --- |
| Principles and conceptual models | Relevant dev, ops, and support teams | Discoverable, versioned, and owned |
| Enforcement details and test scenarios | Authorized implementers and testers | Job-scoped access permissions |
| Evidence containing sensitive data | Authorized investigators or reviewers | Separate vault, read/export controls, proper retention |
| Incident runbooks | On-call teams and designated responders | Concrete action guides, change control |
| Public recovery guidance | Service users | Free of secrets, sensitive configs, or others' data |

Document access controls do not replace product technical controls. Their purpose is safeguarding data and operational details that need not be public while giving the right people enough access to review.

Never put live reset URLs, OTPs, recovery codes, session cookies, keys, or real ID scans in examples. Use synthetic data and role-restricted evidence links. An evidence link holds value only when accountable personnel can verify it under proper procedures.

### 14.2. Preserve traceability without copying secrets

Threat IDs should remain stable across edits to link decisions, tests, and issues. When splitting a threat into multiple scenarios, keep links to the old ID and explain what changed; never reuse old IDs for unrelated meanings.

Link evidence via IDs or paths to managed repositories. Summary documents can state results, scope, and limits without embedding full sensitive payloads.

Config snapshots or checksums aid confirming versions and detecting edits. They do not prove controls work or evidence reflects truth; provenance, test methods, and reviewers remain necessary.

## 15. Update the threat model alongside system changes

A threat model accurate for one baseline becomes incomplete when a new recovery path ships. Maintain a model owner, per-threat/control owners, architecture/policy versions, and mandatory review triggers.

| Change | Documentation sections to review |
| --- | --- |
| Adding mobile flow or partner API | Entry-point inventory and final-effect privileges |
| Granting helpdesk new operations | Internal actors, privilege boundaries, and approvals |
| Changing messaging or verification provider | Cross-boundary data, callbacks, failures, shared responsibility |
| Adding recovery codes or lost-all-devices path | Actor capabilities, methods, states, and invariants |
| Changing email/phone management flow | Pre-code channel-change paths and notifications |
| Changing grants or token checks | Purpose, designed audience/context, expiry, revocation, replay |
| Adding regions or changing state storage | Races, consistency, failover, backups, privilege resurrection |
| Changing session/IdP integration | Revocation effectiveness and ongoing access rights |
| New incident or test finding | Assumptions, likelihood, evidence, controls, residual risk |

Document updates must preserve decision history. A threat verified on an older version does not automatically remain `verified` if relevant enforcement points or policies changed.

### 15.1. Assumptions need owners and review conditions

For example, `"callbacks always bind to the right transaction"` must split into a verifiable contract or control. If it is unknown whether the provider supports that context, log an open question and assign someone to verify. Never use assumptions to sweep an undesigned security boundary under the rug.

An assumption modeling adversary capability, such as `"mailboxes can be compromised"`, differs from a system assumption, such as `"credential service checks purpose."` The first scopes the analysis scenario; the second may require evidence before concluding a control is effective.

### 15.2. Reviews are not rubber-stamp sign-offs

Reviewers need enough visibility to question missed paths, post-recovery privileges, and unsubstantiated assumptions. Backend, operations, support, and dependency owners each hold different pieces of the system.

Record decisions, open questions, and next actions. If critical questions remain unanswered, dossiers must not portray the entire model as confirmed merely because a meeting ended.

## 16. Documentation mistakes that destroy analytical value

| Flawed writing or organization | Problem | How to clarify |
| --- | --- | --- |
| Only listing keywords like phishing, replay, MFA bypass | Unclear where scenarios apply | State actor, conditions, flow, and consequence |
| Every actor assumed omnipotent | Fails to distinguish boundaries still needing protection | Tier capabilities and analyze per scenario |
| `"Uses HTTPS so tokens are safe"` | Ignores recipients, logs, clients, or usage rights | Trace token lifecycle across every hop |
| `"Signed token so allowed to replace MFA"` | Confuses integrity with action authority | Record purpose and check authority at mutation point |
| `"Helpdesk is trusted"` | Ignores social engineering, mistakes, and overreach | Detail specific permissions, data scope, backend enforcement |
| `"Has unit tests"` used to close race threat | Lacks concurrency and distributed-failure evidence | Design boundary-aligned tests observing side effects |
| Closed issue read as zero risk | Work status differs from security conclusion | Record evidence and residual risk separately |
| Diagram shows only web password reset | Misses mobile, support, callbacks, and sessions | Inventory every path producing the same effect |
| Files contain real tokens or evidence for illustration | Creates another secret exposure vector | Use synthetic data and restricted evidence vaults |
| Model lacks version bindings | Unclear which deployment conclusions cover | Pin baseline and review triggers |

Overly long documents lacking owners, decisions, or checks remain hard to use. Conversely, a concise threat record complete with conditions, enforcement points, and next actions helps teams resolve issues right away.

## 17. Self-check exercise

**Scenario:** An application has web recovery, a mobile API, and a support tool. The team wrote `"password reset does not bypass MFA"` because the web UI hides the MFA replacement button. The support tool can bind an authenticator after a ticket is marked processed. It is unclear which permissions the backend checks on that operation.

**Question 1: Can we conclude a vulnerability has been found?**

Not from this description alone. There is an unverified boundary and a threat needing evaluation. Backend permissions and execution conditions must be inspected in an approved environment before claiming the implementation is flawed.

**Question 2: What invariant should be recorded?**

Password-reset flow authority or ticket status does not grant authority to bind MFA/passkeys. That action must be authorized under matching policy for the exact account, tenant, and transaction.

**Question 3: Which paths must be inspected?**

Paths capable of producing the same mutation: web, mobile, support tool APIs, and background jobs if present. Do not assume unconfirmed paths definitely exist; inventory them and log open questions.

**Question 4: What evidence is stronger than a screenshot showing no button?**

Review of the mutating backend point, permission matrices, and tests using under-privileged grants or roles confirming existing authenticators remain untouched. Results must record baseline, scope, and untested areas.

**Question 5: If tests properly reject via web and mobile while helpdesk remains untested, how should status be recorded?**

Record what was verified across those two paths and leave the helpdesk gap explicit. Never promote the conclusion to system-wide coverage; assign an owner and next action for the remainder.

**Question 6: If post-action notifications are added, can the privilege-escalation threat be closed?**

Not solely by adding notifications. They support detection and response, yet do not fix authorization checks. Assess the actual risk reduction and remaining residual risk.

## 18. Criteria for handing over a usable threat document

Before using the dossier to guide implementation decisions, readers should find:

- Scope, architecture baseline, and recovery paths capable of creating effects.
- Assets, actors, initial capabilities, data flows, and privilege boundaries.
- Assumptions separated from verified facts and open questions.
- Threats with concrete conditions, paths, threatened invariants, and impacts.
- Controls with owners, implementation states, and clear enforcement points.
- Test plans, actual evidence if present, conclusion scope, and limits.
- Residual risks, handling decisions, and reopening triggers upon system changes.
- Document access controls and protections for evidentiary data.

A solid dossier lets teams trace from harmful stories to design decisions and matching checks, then trace back from deployment changes to threats needing re-evaluation. It keeps password, MFA, passkey, and session recovery authority grounded in verifiable boundaries rather than implicit trust across components.
