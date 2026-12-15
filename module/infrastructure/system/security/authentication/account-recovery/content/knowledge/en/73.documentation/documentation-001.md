# Recovery flow documentation — Documenting the account recovery flow

## 1. Documentation must clarify how access is re-granted

A diagram showing "enter email → receive code → change password" describes a familiar user experience, yet leaves critical decisions unanswered:

- Under what conditions and to which address is the code sent?
- Is that evidence sufficient for changing a password, or also for replacing MFA?
- Who has authority to approve when a user loses all devices?
- If a token is used concurrently, how does the system handle it?
- After replacing a credential, do old sessions remain active?
- What is support staff allowed to do when the verification provider fails?

Recovery flow documentation is a structured set of descriptions that helps stakeholders understand how a recovery request moves from its entry point, through verification and scoped authorization, to credential mutation and its associated postconditions.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, documentation must accurately cover the paths the product supports when a password, MFA, passkey, or authentication device is lost. The goal is to make re-granting access decisions implementable, testable, and consistently operable.

Good documentation does not merely state which buttons a user clicks. It specifies who decides, what facts the decision relies on, what limits the grant carries, and where those limits are actually enforced.

After this lesson, learners will be able to:

- Define the scope and target audience of the documentation set.
- Distinguish between recovery, sign-in, factor replacement, and manual support.
- Represent actors, trust boundaries, states, and state transitions.
- Write contracts for tokens, APIs, retries, cancellations, and failure scenarios.
- Accurately describe sessions, notifications, and completion outcomes.
- Link requirements, design, evidence, and deployment versions.
- Maintain documentation when the recovery flow changes.

The state names, endpoints, control IDs, and forms in this lesson are self-designed examples. They must be adapted to the product rather than treated as a standard recovery protocol used verbatim for every system.

## 2. Identify readers and authoritative sources of information

### 2.1. One flow, multiple views

| Reader | Needs to know | Appropriate presentation |
|---|---|---|
| End users | Starting conditions, required actions, support paths, and notifications | Clear instructions without unnecessary internal details |
| Product and UX | Branches, user-visible states, and stuck scenarios | Journeys, notification copy, and experience decisions |
| Implementation engineers | Preconditions, authorization, data, APIs, and invariants | State model, sequences, and contracts |
| Testing team | Expected outcomes, race conditions, and rejection cases | State transition tables and test scenarios |
| Support and operations | Permitted actions, lookup procedures, escalation, and error handling | Runbooks with action boundaries |
| Security and reviewers | Policy basis, trust boundaries, bypass paths, and evidence | Decision matrices and traceability |

There is no need to write a full duplicate of the policy for every group. There should be a managed source of rules from which views tailored to each audience are derived.

For example, user documentation might say "the link has expired, please start over." Technical documentation must explain where the expiration window starts from, which system checks it, and how starting over affects previously issued links.

### 2.2. Distinguish policy, design, implementation, and runbook

A documentation set typically contains four layers:

~~~text
Policy:
  What conditions must be satisfied to permit an action?

Design:
  By what mechanisms does the system enforce those conditions?

Implementation:
  Which version is running, in which scope, and with what configuration?

Runbook:
  With what authority do operators handle specific situations?
~~~

If policy requires independent approval but current tooling does not yet support it, record this as a gap. Do not describe a desired diagram as if the capability already exists.

A note in a runbook must likewise never invent authority to bypass policy. If an exception exists, it requires a decision source, scope, and compensating controls for that exception.

### 2.3. Cite sources without turning references into compliance claims

[NIST SP 800-63B-4, Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/) distinguishes account recovery from binding a new authenticator when the subject can still authenticate via another means. That document also requires documenting a risk analysis for alternative recovery methods within its applicable scope.

This suggests two practical measures: explicitly state the type of action being described and record the rationale for choosing each method. Do not label every password-change operation as the same recovery level.

When referencing a standard, record the version, relevant section, and the scope determined by the organization as applicable. A link to NIST or OWASP does not by itself prove that a design or implementation satisfies all requirements.

## 3. Lock scope and vocabulary before drawing diagrams

### 3.1. Scope needs a clear start and end

A flow descriptor card may record:

~~~yaml
flowDocument:
  flowId: account-recovery-password-example
  revision: 3
  lifecycle: proposed
  audience:
    - engineering
    - security
    - support
  scope:
    entry: public-recovery-request
    credentialAction: replace-password
    accountClass: standard-user
    tenantBoundary: server-resolved-tenant
  startsWhen: request-is-admitted-and-recorded
  credentialMilestone: password-mutation-committed
  relatedEffects:
    - session-policy-actions
    - recovery-notification
  policyRef: recovery-policy-example-v7
  implementationRef: not-yet-linked
  ownerRole: recovery-platform
~~~

This is a documentation content template, not a module metadata schema.

A `proposed` lifecycle and an unlinked `implementationRef` tell readers this is a proposed design. Once implemented, a confirmation source for the corresponding version and scope is required; do not merely change one word in the document and treat the rollout as complete.

### 3.2. Terms that must be defined

| Term | Agreed-upon meaning |
|---|---|
| Recovery request | Incoming request; does not prove the account exists or that the sender is authorized |
| Recovery transaction | Multi-step business processing record |
| Evidence | Data used to evaluate verification conditions |
| Verification result | Outcome of checking a piece of evidence within a specific context |
| Authorization decision | Decision permitting a specific action and scope |
| Recovery grant | Scoped authority to perform a permitted step or mutation |
| Credential mutation | Change committed by the credential authority |
| Recovery session | Limited context serving the recovery flow |
| Application session | Access rights to application resources under the sign-in mechanism |
| Notification | Notice of an event; does not by default prove the recipient read it |

In particular, a recovery session is not automatically synonymous with an application session. Authority sufficient to enter a new password does not by default suffice to read business data or add a payment method.

If a system uses a single token for multiple roles, the documentation must state each capability and how it is restricted. Do not let everything be called an "authentication token."

### 3.3. What is out of scope must also be clear

For example, documentation for a password recovery branch might not fully describe the email recovery process at an email provider. However, it must indicate how losing access to email affects this branch's conditions and where the user is routed instead.

Similarly, recovering account access with a new passkey differs from a passkey sync provider restoring credentials onto a device. If the server does not hold the private key, documentation must not promise that support will retrieve that private key.

## 4. Describe actors and trust boundaries

### 4.1. Map where decisions are made and where they are enforced

~~~mermaid
flowchart LR
    U["Requester / client"] --> R["Recovery service"]
    H["Support agent"] --> C["Support tool"]
    C --> R
    R --> V["Evidence verification service"]
    R --> A["Credential authority"]
    A --> S["Session and resource"]
    R --> N["Notification service"]
~~~

A diagram is only a component map. Each arrow still needs a contract covering caller authentication, authorization, exchanged data, timeout handling, and authoritative sources.

For example:

- The client supplies input data; it does not decide on its own that the account is verified.
- The support tool sends requests under a traceable staff identity.
- The evidence verification service returns a context-bound result; it does not by default grant all recovery capabilities.
- The credential authority is the source of truth for whether a mutation has committed.
- The session service and resources are where revocation effectiveness must be reconciled according to the architecture.

A database with a `status` column does not automatically become the authority for every other component. It must be clear which component is permitted to modify that column and who trusts it.

### 4.2. Specify which context fields can be spoofed

For each piece of data such as `tenant`, `accountRef`, `actorRef`, `evidenceRef`, or `action`, state who creates it, who verifies it, and where it could be tampered with.

A tenant taken from a client request body is not by default a tenant that a support agent is authorized to act upon. A client-declared actor ID is likewise insufficient to attribute an action to a staff member.

If provider callbacks are used, documentation must cover source authentication, replay protection, transaction binding, and handling of late-arriving results. A context-free `"verified"` response is insufficient for a sensitive decision.

### 4.3. Catalog write paths and privileged paths

Beyond the primary endpoint, document all paths capable of mutating credentials:

- Legacy mobile branches or older APIs.
- Tenant administration tools.
- Post-approval batch jobs or workers.
- Break-glass privileges, if the product has them.
- Direct operational actions permitted in production.

The purpose is to know which paths enforce the invariants. Sensitive access details do not belong in a broadly shared document; link instead to a role-restricted inventory.

## 5. Build a matrix of recovery branches

### 5.1. Do not use a single happy path for all loss scenarios

| Scenario | Distinction to make | What documentation must clarify |
|---|---|---|
| Forgot password while holding a valid authenticator | Authenticated credential replacement may differ from recovery when all means are lost | Re-authentication requirements and granted scope |
| Lost MFA while still knowing password | Existing password is not automatically sufficient for all factor-replacement actions | Alternative methods and evaluation conditions |
| Lost passkey on one device | Another passkey or another authentication path may still exist | Branch using remaining factors versus true recovery branch |
| Lost all authentication devices | No normal authentication path remains | Evidence requirements, support methods, and limits |
| Has pre-generated recovery codes | Codes carry authority governed by a separate policy and lifecycle | Scope, single-use consumption, and code-set rotation if applicable |
| Suspected compromise of recovery channel | The channel receiving codes itself may be untrusted | Alternative verification paths and cases where continuation is blocked |
| Manual support requested | Staff influences a high-privilege decision | Actor permissions, approvals, evidence, and audit |

A product does not necessarily support every branch. A state of "insufficient evidence to recover" may be a realistic outcome that needs explanation, rather than promising support can always resolve it.

### 5.2. Specify branch-selection conditions with concrete facts

Avoid phrasing like "if risk is low, send code." Specify which input signals are used, which component evaluates them, which policy version applies, and which outcome permits advancing to the next step.

If thresholds or models are unsuitable for broad publication, internal documentation must still reference the managed configuration. Do not use a vague label to mask the absence of a rule.

[OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) emphasizes selecting MFA reset methods based on application context to avoid creating an MFA bypass path. The factor-change guidance also warns against trusting only an active session.

Therefore, documentation must clearly separate "user can still authenticate and wants to change a factor" from "user no longer holds the required factor." Never mandate an unachievable re-authentication step and leave support to invent a bypass.

### 5.3. Every branch must have postconditions

Permitting a new password does not automatically mean MFA was changed. Enrolling a new passkey does not automatically delete all old credentials. Deleting a factor does not automatically revoke refresh tokens.

The branch matrix must list each permitted action and the affected assets. Non-applicable conditions should carry a stated rationale so a blank cell is not misread as having been handled elsewhere.

## 6. Describe states by business meaning

### 6.1. States need conditions, not just names

The example below uses a password recovery transaction. The names are illustrative suggestions:

| State | Meaning | What must not be inferred |
|---|---|---|
| RECEIVED | Request has been recorded | Account exists or sender is the account owner |
| VERIFYING | System is collecting and checking branch conditions | Sufficient authority exists to replace credentials |
| AUTHORIZED | A policy-governed decision permits a scoped action | Full application session has been granted |
| CREDENTIAL_UPDATED | Authority confirms password mutation has committed | All old sessions lost access or notification was read |
| DENIED | Internal decision blocks continuation on this branch | Detailed reason can be disclosed to public callers |
| EXPIRED | Window to continue the transaction has elapsed per rules | Previously committed mutations are reversed |
| CANCELLED | Cancellation has taken effect within its defined scope | Effects committed prior to cancellation are automatically undone |

Do not use a `COMPLETED` state without defining what has completed. In this example, `CREDENTIAL_UPDATED` is only the credential milestone; postconditions are tracked separately.

If the product needs a "control fully restored" state, define the additional gates required and their confirmation sources. Do not rename a password commit into a broader security conclusion.

### 6.2. State transition table

| From | Action | Conditions to verify | To |
|---|---|---|---|
| RECEIVED | Select processing branch | Request admission, scope, and policy | VERIFYING or appropriate internal terminal outcome |
| VERIFYING | Evaluate evidence | Result binds to the right transaction, account, action type, and revision | AUTHORIZED if conditions are met |
| VERIFYING | Reject | Conditions fail under policy | DENIED |
| AUTHORIZED | Complete password replacement | Grant is valid at authority's decision point and mutation is permitted | CREDENTIAL_UPDATED |
| Active state | Timeout | Expiration rule at enforcement point takes effect | EXPIRED |
| Active state | Effective cancellation | Authority confirms continuation rights in cancellation scope are blocked | CANCELLED |
| AUTHORIZED | Evidence or decision invalidated | Defined invalidation rules apply | Re-evaluate or terminate per policy |

"Active state" must be explicitly enumerated in a real specification; never use it to accidentally allow cancelling and reversing an already-committed mutation.

The table must also specify which actor may invoke each action. Being in an eligible state does not suffice for authorization: an agent outside the tenant must still not be able to complete another tenant's transaction.

### 6.3. Transaction lifecycle differs from grant lifecycle

A transaction may span multiple steps. A grant has its own scope and states such as `available`, `consumed`, `revoked`, or `expired`.

Documentation must explain:

- At which step the grant is issued.
- Whether a grant permits one action or a specific atomic group of actions.
- Which states change upon successful use.
- Whether retrying the same operation returns the prior result.
- Which grants are invalidated by cancelling the transaction.
- Whether starting a new transaction affects prior transactions or grants.

"One-time" must be tied to a concrete business unit. One MFA replacement may involve multiple data updates; what must be bounded is the permitted action, not merely a SQL statement count.

### 6.4. Deadlines need a start anchor and a check point

Avoid writing "token lives 10 minutes" without knowing which token type it applies to, from which event it is measured, and where it is checked.

Practical documentation should state the configuration source, issuance timestamp, absolute or relative expiration, clock source, and the point where authorization validity is decided.

For a request arriving before the deadline but queued past the deadline, the outcome depends on designed rules. Document this explicitly rather than letting each service choose on its own.

Never use UI time as an authority. Countdown timers help UX, but the server must enforce the documented rules.

## 7. Write an implementable state transition card

### 7.1. Card for the password replacement step

~~~yaml
transition:
  id: complete-password-recovery-example
  appliesTo: account-recovery-password-example
  fromState: AUTHORIZED
  targetMilestone: CREDENTIAL_UPDATED
  caller:
    capability: password-replacement-for-this-transaction
    applicationAccessGranted: false
  bindings:
    - tenant
    - account
    - transaction
    - credential-action
    - authorization-decision
    - evidence-revision
  preconditions:
    - grant-is-valid-under-the-current-enforcement-rule
    - decision-has-not-been-invalidated
    - requested-mutation-matches-grant-scope
  atomicBusinessEffect:
    - replace-password-credential
    - consume-the-one-action-grant
    - record-result-for-the-completion-operation
  followUp:
    - apply-session-policy
    - dispatch-recovery-notification
  retryRule: same-operation-does-not-create-another-mutation
  failureRule: preserve-a-queryable-authoritative-outcome
~~~

This card specifies step requirements. It does not by itself prove that a distributed architecture atomically executes all three effects.

If the authority manages grants and credentials in the same database, documentation can specify transaction boundaries. If they reside in two independent services, document the coordination protocol, intermediate states, reconciliation, and practical limitations.

### 7.2. Bind decisions to the exact evidence

A `"verified"` result can become stale if the evidence, target account, or action type changes before completion.

The transition card should specify revision binding and invalidation conditions. For example, does changing the recovery address after approval invalidate the decision? If so, what mechanism blocks an outdated completion?

Never let the client simply submit an arbitrary `evidenceRef` and have the authority trust that the evidence was accepted. The reference must be verified against its source, transaction, and policy.

### 7.3. Write invariants as verifiable conditions

Illustrative invariants:

~~~text
INV-01:
  A grant only performs mutations belonging to the issued tenant, account, and action.

INV-02:
  The same single-use authority does not create additional business mutations outside the contract.

INV-03:
  An invalidated decision cannot be used to complete a new step.

INV-04:
  A lookup reference does not by itself grant authority to mutate credentials.

INV-05:
  A credential-changed milestone must not be reported as a milestone that all sessions are blocked.
~~~

Each invariant must identify its enforcement point and covered call paths. Writing `INV-01` in documentation does not replace server-side authorization checks.

## 8. Use sequence diagrams to specify when effects take hold

### 8.1. Example password recovery completion branch

In this diagram, the credential authority is assumed to own both the completion grant record and the data needed to replace the password within the same transaction boundary. This is an architectural assumption that must be verified if applied in practice.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery service
    participant V as Evidence verification
    participant A as Credential authority
    participant S as Session service
    participant N as Notification service

    U->>R: Submit data for recovery branch
    R->>V: Verify evidence within context
    V-->>R: Result bound to transaction and revision
    R->>R: Decide according to policy
    R->>A: Register scoped completion grant
    A-->>R: Confirm limited authority is ready
    R-->>U: Allow continuation via designed limited mechanism
    U->>A: Request password replacement using limited authority
    A->>A: Validate grant, consume, and commit mutation
    A-->>U: Credential updated result
    A-->>S: Session policy enforcement task
    A-->>N: Recovery notification dispatch task
    S-->>A: Processing result per observability capabilities
    N-->>A: Delivery status per protocol
~~~

The diagram omits packaging and transport details for delivering the capability to the client. Protocol documentation must add protections against token leakage, caller authentication, and out-of-scope operations.

Follow-up arrows do not mean "emitting an event once guarantees arrival." Documentation must describe delivery mechanisms, retries, deduplication, errors, and where task effectiveness is observed.

### 8.2. Annotate boundaries a diagram cannot express on its own

Annotations should answer:

- How long is the decision valid and which changes invalidate it?
- What conditions does the authority re-check when completion occurs?
- If registering the grant times out, where does the recovery service look up the outcome?
- If the client misses the response after commit, how does it retry?
- Does the session policy take effect synchronously or asynchronously?
- Under what conditions is the user permitted to sign in again?
- Which component is authoritative for declaring each milestone complete?

A diagram lacking these answers is usually just a message flow. It is not yet a sufficient contract for incident handling.

## 9. Describe API contracts and public interfaces

### 9.1. Operation table before payload details

| Illustrative operation | Caller | Required authority | Outcome to define |
|---|---|---|---|
| Submit request | Unauthenticated caller | Admission and input controls | Request received; does not prove account exists |
| Submit evidence | Caller in matching recovery context | Authority for current step | Accepted for processing or public outcome per design |
| Complete credential action | Caller holding completion capability | Matching scope, state, and current conditions | Mutation committed or meaningful failure outcome |
| Cancel transaction | Authorized subject per protocol | Cancellation authority within scope | Distinguish cancellation requested vs. cancellation effective |
| Support approval | Authenticated staff | Role, tenant, action type, and approval conditions | Traceable decision |
| Operational lookup | Authorized internal actor | Scoped read permission | Appropriately classified data |

Knowing a transaction ID does not imply permission to invoke every operation. Documentation must state whether an ID is an identifier, a capability, or a combination of components.

### 9.2. Request admission response example

~~~http
POST /recovery/requests
Content-Type: application/json

{
  "identifier": "person@example.invalid",
  "requestedAction": "password-replace"
}
~~~

An illustrative response for an accepted request:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "message": "If the request meets the conditions, next instructions will be sent via the appropriate channel."
}
~~~

The address in the example is synthetic data. The endpoint and status code are illustrative designs, not mandatory rules for every API.

A `202` response must not be explained as "email sent" if the system has only accepted the request for processing. Nor does it prove the request will be approved.

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends avoiding account disclosure through responses and timing, while specifying security properties for reset tokens. When writing a public contract, describe both messaging and observable behavior, rather than merely taking a screenshot of one screen.

### 9.3. Distinguish public errors from internal reasons

A syntactically invalid request may have a distinct response under the contract. However, differences based on whether an account exists must be evaluated under the anti-enumeration model.

An error table should have two separate columns:

~~~text
Internal reason:
  For operations and audit, with scoped access control.

Public outcome:
  Data the caller is permitted to know at the current step.
~~~

Do not copy raw internal error codes to the UI just because frontend needs to debug. Nor lump every internal error into `"unknown"` such that investigation becomes impossible.

If a status lookup API exists, documentation must specify authorization, returned data limits, and differences between the public view and internal state. An email-based lookup must never become an account-confirmation tool.

### 9.4. Retry and idempotency contract

Documentation for each operation must specify:

- The unit of operation protected by idempotency.
- Scope and retention period of the result.
- Handling of the same key with a different payload.
- Handling of concurrent requests.
- Which responses are retryable and under what conditions.
- How to retrieve the outcome when a response is lost.
- Storage or versioning limits affecting outcome replay.

Idempotency does not replace a single-use token. A key only ensures receiving the same operation result; authority to mutate credentials still requires proper scope and lifecycle.

If keys can be caller-generated, do not place raw values into sensitive log examples by default. Documentation must specify what data is logged and how exposure is minimized.

## 10. Document failure and race paths explicitly

### 10.1. Minimum scenario matrix

| Scenario | What documentation must answer |
|---|---|
| Client times out before knowing whether request was recorded | Does a retry create a new transaction? |
| Provider unresponsive | Pending, error, or branch switch; who decides? |
| Provider callback arrives after transaction expires | Is the result ignored or handled by specific rules? |
| Evidence changes after approval | Does the prior decision remain valid? |
| Two completions use the same grant | Which action commits, and what result does the other receive? |
| Mutation commits but response is lost | How is the prior outcome retrieved without mutating the credential again? |
| Cancellation races with completion | Where is the effective ordering point? |
| Code resend | Does the old code remain valid, and how are send limits counted? |
| New transaction started | Are old transactions and grants kept, replaced, or invalidated? |
| Session service fails after mutation | Which states remain pending and who handles them? |
| Notification provider fails | What are retry and escalation paths, and what is the user told? |

Not every error needs to create a new state. However, every error must have a clear outcome and handling responsibility.

### 10.2. Distinguish confirmed failure from unknown outcome

A timeout when calling the authority may occur after commit. Never document "timeout = password replacement failed" and allow retrying as an independent mutation.

Documentation should specify the operation reference, outcome lookup source, and reconciliation policy. When the system does not know the outcome, state truthfully that it is unknown and restrict subsequent actions.

This must also appear in the UI and runbooks. A "try again" message is only safe when the protocol defines how retries affect state.

### 10.3. Cancellation does not automatically reverse prior effects

If completion commits before the effective cancellation point, cancelling the transaction does not automatically restore the old password.

Documentation must specify which actions can be blocked pre-commit and which remediation requires a separate post-commit workflow. If the API has only received a cancellation request, do not report `CANCELLED` as if every authority has finished executing it.

For grants checked by multiple services, state how invalidation is propagated and where effectiveness is confirmed. A cancel flag in the recovery service may not stop an authority holding stale data.

## 11. Define completion outcomes and postconditions

### 11.1. Track distinct milestones separately

| Milestone | Appropriate confirmation source | Limits to state |
|---|---|---|
| Evidence accepted | Evaluation system and decision record | May only suffice for one action, subject to expiry or revision |
| Credential updated | Credential authority | Does not prove old access everywhere has lost validity |
| Grant consumed | Grant lifecycle enforcement point | Must bind to the exact mutation and retry rules |
| Session revocation requested | Task issuer | Not yet confirmation that resources have rejected access |
| Session policy effective | Relevant enforcement points | Client scope, resources, and token types must be clear |
| Notification sent | Pipeline/provider result | Does not prove the account owner read it |
| Legitimate subject signs in again | Authentication flow and matching policy | Does not replace full investigation if compromise is suspected |

Documentation must specify which milestone drives the credential step response and which drives broader recovery status reporting.

When asynchronous work exists, users and support must know what the system is waiting on. Never promise "all devices have been signed out" when the architecture has only enqueued a revoke task.

### 11.2. Affected-assets matrix by branch

An appendix may include:

~~~text
Password:
  Which credential is replaced, and is any old password state retained?

MFA:
  Which factors are removed, which are added, and is verification of new usage required?

Passkey:
  Under what authority is the new credential registered,
  and under what conditions are old credentials kept or invalidated?

Recovery code:
  How are the just-used code and remaining code set handled?

Sessions and refresh:
  Which groups require revocation, which source knows effectiveness, and what are the limits?

Recovery channel:
  Is a new address trusted immediately,
  and how is a suspected compromised address handled?
~~~

It is not always necessary to delete every asset after every recovery. Documentation must reference the rule applied to the branch and its corresponding risk.

For passkeys, distinguish registering a new credential from recovering credentials through a sync ecosystem. Never instruct users to send private keys to support.

### 11.3. Does recovery automatically sign the user in?

This is a decision that must be stated explicitly, not a UI detail left to discretion.

If the product requires returning to normal sign-in, documentation must state the conditions and impact on remaining recovery contexts. If a post-recovery session is issued, define its privilege level, lifetime, elevation conditions, and associated restrictions.

Never use a capability designed solely for password replacement as a bearer token to access application APIs.

## 12. User documentation and support documentation must share one truth

### 12.1. Guide users with actionable steps

Good guidance should answer:

1. Which situation the user is in and which branch they should choose.
2. Which means or evidence they need to prepare under the process.
3. On which official channel data must be entered.
4. What to expect at each step, and when alternative action is needed.
5. How to recognize a request they did not initiate.
6. How to report errors or reach support when no required means remain.

Avoid writing "use another method" if the product does not show which methods are available or how to locate them.

Estimated timelines should reflect operational capacity and branch conditions. Never promise a fixed duration if the process may require additional verification without a matching commitment.

### 12.2. Message examples aligned with technical milestones

~~~text
When request is initially received:
  If the request meets the conditions, next instructions will be sent
  via the appropriate channel.

After the authority has committed the password:
  Your password has been updated. Please continue according to sign-in instructions.

When a verification step is no longer valid:
  This step can no longer be used. Please start over as instructed.

When support is needed:
  Contact us through the official support channel.
  Do not send passwords, recovery codes, or verification codes in chat.
~~~

These are sample phrasings. The product must adapt them to actual states and what the caller is permitted to know.

Do not add "all old sessions have been terminated" to the second message without evidence covering the entire scope needing protection.

### 12.3. Support runbooks state permissions and stop conditions

A runbook card should include:

| Component | Content to record |
|---|---|
| Starting conditions | Which branch, who may intake, minimum lookup data |
| Read permissions | Which records may be viewed per tenant and responsibility |
| Action permissions | Permitted to record, request more evidence, approve, or complete? |
| Verification conditions | Reference to policy and permitted verification sources |
| Stop conditions | Insufficient evidence, cross-tenant mismatch, suspected compromise, or unclear scope |
| Escalation | Responsible role and information to hand off |
| Evidence | Actor, transaction, decision, and outcomes to retain |
| Exceptions | Who has decision authority, duration, and compensating controls |

A support script must never say "if the customer seems trustworthy, skip MFA." It must specify a substantiated alternative process, or state clearly that conditions to proceed are not currently met.

Support does not need to ask for one-time tokens to "try helping" the user. When status inspection is needed, use non-privileged references and authorized tooling.

### 12.4. Public and internal content have separate access controls

Users need to know how to protect themselves and complete valid steps. Authorized staff may need more detailed reasons, yet still do not necessarily get to see secrets or full identity dossiers.

Do not rely on hiding endpoint names to guarantee security. Controls must be enforced inside the system. Document access controls protect data and operational details that need not be public; they do not replace security mechanisms.

## 13. Connect documentation to requirements, tests, and operations

### 13.1. A small but useful traceability matrix

| Illustrative requirement | Documentation section | Enforcement point to specify | Test scenario needed | Operational data |
|---|---|---|---|---|
| Scoped grant | Completion card | Credential authority | Using grant on wrong account or tenant is rejected | Decision and mutation reference |
| Single-use authority | Grant lifecycle, retry | Commit boundary | Two concurrent completions do not create mutations outside contract | Consumption and operation result |
| Revision-bound decision | Preconditions | Evaluator and authority | Evidence changed after approval | Evidence revision and invalidation |
| Clear cancellation semantics | Race matrix | Effective ordering point | Cancellation racing with completion | Requested/effective outcome |
| No account disclosure | Public contract | Endpoints and status views | Compare responses across relevant cases | Role-restricted internal telemetry |
| Scoped completion | Postconditions | Session/resource and messaging | Credential updated while follow-up remains pending | Distinct milestones |

The table states what needs verification; it is not a report claiming tests have been run or passed.

Each real reference must point to retrievable documentation, implementation, or evidence. A cell saying "has tests" without identifying which tests gives little help to maintainers.

### 13.2. Describe observable data without copying secrets

Record event names, meanings, emitters, linked references, and access permissions. Distinguish request events from commit or effective events.

Example:

~~~text
credential.change.committed:
  Source: credential authority.
  Meaning: identified mutation has committed.
  Links: transactionRef, decisionRef, mutationRef.
  Excludes: new password, grant bearer value, verification token.

session.revocation.requested:
  Source: task issuer.
  Meaning: revocation request recorded for processing.
  Does not by itself prove: all resources have rejected old access.
~~~

Documentation must also describe how to look up status when events arrive late or data is missing. Absence of an event does not prove an operation never occurred if the pipeline has blind spots.

### 13.3. Link to runbooks instead of stuffing every action into diagrams

When notifications fail, a sequence diagram can point to the delivery-failure runbook. The runbook needs information on retry scope, idempotency, and escalation.

Do not duplicate the same retry rules across multiple independent documents without an owner. They easily drift apart when providers or policies change.

## 14. Maintain documentation across the change lifecycle

### 14.1. A document needs a status and an owner

Useful attributes:

- Content owner and required reviewers.
- Revision, change timestamp, and reason.
- Status such as `proposed`, `implemented`, or `deprecated`.
- Policy version and implementation scope described.
- Assumptions, limitations, and open questions.
- References to design decisions when major choices exist.

There is no need to write a "next review date" without an accountable mechanism to perform it. What matters is that flow changes trigger appropriate documentation updates.

### 14.2. Changes requiring documentation review

| Change | Area prone to becoming stale |
|---|---|
| Adding a recovery channel | Branch selection, evidence, notifications, and sensitive data |
| Changing verification provider | Trust boundaries, callbacks, and failure cases |
| Changing grant scope or lifecycle | Preconditions, replay, completion, and cancellation |
| Changing session architecture | Postconditions and sign-out promises |
| Adding a support branch | Actor permissions, approvals, and audit |
| Changing passkey registration | Binding authority, verification, and old credential handling |
| Changing APIs or legacy clients | Compatibility and remaining call paths |
| Changing policy mid-rollout | Which version applies to already-open transactions |

A new policy might not apply uniformly to transactions created earlier. Documentation must state whether transactions pin a version or must be re-evaluated, along with any exception rules.

### 14.3. Record architectural decisions and consequences

A short decision record may include:

~~~text
Context:
  Credential authority sits outside the recovery service.

Choice:
  The authority validates the completion grant and retains the operation result.

Rationale:
  Mutation limits must be placed where credentials are actually committed.

Consequences:
  The recovery service must handle timeouts by looking up authoritative outcomes.
  Failure cannot be inferred solely from network errors.
  Contracts between the two sides require version management.
~~~

This is a rationale template, not an assertion that any specific architecture has been implemented.

Recording consequences helps someone modifying one step understand why other steps depend on it. Saving only a new diagram loses the rationale behind critical constraints.

### 14.4. Keep historical documents, but mark them clearly

Old versions may be needed for investigations, supporting legacy clients, or explaining past transactions. Historical documents must be distinguished from current guidance.

Links from runbooks must point to the appropriate version. Prevent staff from finding a deprecated document without a warning and applying it to a current flow.

Screenshots, payload examples, and commands in documentation must also be reviewed before sharing. Never allow secrets or real user data into the documentation set's version history.

## 15. From a vague sentence to a usable specification

### 15.1. Initial description

~~~text
After verifying email, the system resets the account and logs out old devices.
~~~

This sentence does not state what "verifying email" proves, which assets "reset the account" covers, or where "logs out" takes effect.

### 15.2. Rewrite by individual decision

~~~text
Scope:
  Password replacement branch for account classes designated by policy.

Evidence:
  Accepted verification result for the matching transaction and revision.
  Full conditions reference the effective policy version.

Granted authority:
  Completion capability only permits replacing the password of the bound account and tenant.
  Does not grant authority to change MFA or access application APIs.

Mutation:
  Credential authority verifies the capability and commits the password change.
  Consumes the grant alongside the operation result per the described consistency mechanism.

Postconditions:
  Session actions execute per policy and are tracked separately.
  Credential commit must not be used as proof that all resources have blocked prior access.

Notification:
  Recovery events trigger tasks per the designed addressing and delivery rules.

Failures:
  Timeouts after completion are queried via the operation reference.
  If session actions are not yet effective, remaining state must be displayed accurately.
~~~

The rewrite still needs references to real policies and implementations, yet clarifies what must be decided. Readers can point out open questions rather than inventing their own interpretation of "reset the account."

### 15.3. How to self-review a new document

Pick a transaction and trace:

1. Who may request and who may decide?
2. Which evidence suffices for which action?
3. How is authority bound and where is it blocked?
4. From which source is it known that a mutation occurred?
5. If a step times out, retries, or is cancelled, what outcomes remain possible?
6. What has completed and what is not yet effective?

If any cannot be answered, add the information in the right contract section. Never just add words like "secure" or "verified" to a diagram.

## 16. Practice exercises

### Exercise 1: One token for many jobs

Documentation calls every reference, email verification code, and completion capability a "recovery token."

Propose a fix.

Hint: establish a role-based vocabulary; specify which values are lookup-only, which carry authority, their scope, and where they are checked. Never let an identifier accidentally become authorization.

### Exercise 2: Cancellation accepted but not yet effective

The API returns `"cancelled"` as soon as a cancellation task is enqueued, while the authority can still accept an old completion grant.

Identify which parts of the documentation and contract need clarification.

Hint: distinguish cancellation requested from cancellation effective; describe race ordering, where invalidation is confirmed, and corresponding public messages. If promising cancelled, an enforcement mechanism meeting that promise is required.

### Exercise 3: Staff forced to invent a fallback

The lost-all-factors branch only says "contact support." The support runbook has no verification conditions or stop gates.

Add the missing items.

Hint: intake conditions, actor permissions, policy source, evidence types, decision mechanism, escalation, audit, and unrecoverable cases. Never treat manual operations as a way to bypass undesigned conditions.

### Exercise 4: Password changed while sessions remain active

The UI reports all devices are logged out immediately after the password commit. One resource has not yet enforced revocation.

Fix the outcome description.

Hint: separate the credential milestone, revocation request, and enforcement at resources. Only use messaging covering all devices when there is a basis for that scope; record pending work and handling mechanisms.

### Exercise 5: New documentation, old rollout

A document states grants must check evidence revision. Only a subset of instances have deployed this check.

Describe how to reflect this state.

Hint: record the deployment scope and version, missing parts, and active risks or mitigations. Never call a `proposed` state or partial rollout `implemented` system-wide.

### Exercise 6: Lost passkey

A support guide promises to resend the private key to a user who lost their device, even though the system only stores the public key.

Rewrite the correct scope.

Hint: documentation must describe the verification path permitting registration of a new credential or using remaining means as designed. Distinguish that from recovery via a sync provider; never promise the service will retrieve secrets it does not hold.

## 17. Key takeaways

Useful recovery documentation allows readers to trace verification conditions, authorization decisions, mutations, and postconditions without filling in critical assumptions on their own.

Documentation must also express limits: which branches are unsupported, which outcomes are unknown, which versions are effective, and who is responsible when a step does not complete. When those facts are clear, teams share a common foundation to implement, test, and help users regain access.

## References

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): account recovery scope, binding, and rationale for documenting alternative methods.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): public behavior and security properties of password reset flows.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): considerations for resetting and replacing MFA factors.
