# Recovery actor recording

## 1. Recording the actor to accurately answer "who did it?"

In account recovery, the account being modified is not necessarily the identity of the person submitting the request. Someone entering Lan's email could be Lan, someone mistyping an address, or an attacker attempting to take over the account. If the log immediately records the sender as Lan, the system has turned a claim into an identity conclusion.

Recovery actor recording is the practice of recording the subject participating in each recovery action, the source that identified that subject, and the limits of that conclusion. The goal is to reconstruct the sequence of events without causing readers to over-interpret the evidence the system actually holds.

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-attributes) guides recording sufficient information about when, where, who, and what happened for an event. In a recovery flow, the "who" must cover cases where the requester's identity is not yet known.

Incorrect example:

```json
{
  "eventType": "RecoveryRequested",
  "actorUserId": "account_lan"
}
```

If the value is inferred solely from the email entered by the caller, this record does not prove Lan requested recovery.

A more careful description is: "an unauthenticated requester submitted a request related to this account". The ability to associate a request with an account and the ability to identify the sender are two separate things.

## 2. Distinguishing actor, subject, and executing party

An event may involve multiple identities. Do not force all of them into a single `userId` field.

| Role in record | Meaning | Example |
| --- | --- | --- |
| Actor | The subject directly initiating the action being recorded | Requester, support agent, or automated job |
| Subject or target | The account or object being acted upon | The account having its MFA replaced |
| Approver | The subject approving per workflow policy | Second staff member approving an exception operation |
| Executed by | Technical identity executing the change | Recovery service processing the command |
| Recorded by | Component generating or ingesting the record | Application or audit collector |

A user may self-initiate a change on their own account. In that case, actor and subject may point to the same account identity, but that equivalence requires appropriate authentication backing.

In a support operation, the actor may be the support agent and the subject the customer account. If the service records the customer ID as the actor simply because it is acting "on behalf of the customer", agent accountability disappears from the log.

Similarly, when a service executes an approved command, the service identity should not obscure the initiator. Conversely, a user must not be recorded as though they directly executed automated steps without naming the processing component.

Specific field names may vary. What matters is that the schema clearly expresses the roles and is used consistently.

## 3. Do not assign identity beyond what is known

The requester's state changes step by step. Logs must reflect authoritative information at the time the event occurred.

| Situation | What can be recorded | What may not be inferred |
| --- | --- | --- |
| Caller enters an email | A recovery request interaction occurred with claimed data | The caller is the email owner or account owner |
| Caller presents an unchecked token | A proof presentation occurred | The token is valid or the caller is authorized to change credentials |
| A one-time code is accepted | A workflow condition was met within the defined scope | All recovery requirements are complete |
| Recovery policy accepts sufficient evidence | The requester is authorized for specific recovery actions | The person has all privileges of a regular sign-in session |
| A principal is authenticated | The system verified the corresponding credential or auth context | Definitive proof of the physical person holding the device |
| Support agent is authenticated | Action is tied to the agent's principal | The agent is allowed to perform every operation on every account |

A dedicated `recoveryActorRef` can be issued for the recovery interaction to correlate events before a logged-in principal exists. This is a server-managed reference identifier, not an authorization token.

Do not assume the same IP, cookie, or browser means the same physical person. Those signals can aid correlation but are insufficient to conclude identity.

If the requester is verified in a later step, preserve the meaning of earlier records. New linking or evaluation events can be added, explicitly stating from when and on what basis the relationship was accepted. Do not rewrite history retroactively so that all initial actions bear an "authenticated" label.

## 4. Obtaining actor information from authoritative sources

Information in a caller-submitted payload may be claimed data, not actor evidence.

Values such as `actorId`, `role=admin`, `approvedBy`, or `onBehalfOf` must not be trusted merely because they appear in JSON, query parameters, or headers. The server must obtain identity from a verified security context and check authorization where the action is processed.

Usable sources depend on the architecture:

- User principal verified by the application's authentication layer.
- Server-managed recovery session context, along with the granted action scope.
- Staff principal from an access-controlled support system.
- Workload identity authenticated by the target service.
- Verified approval and delegation records still valid for the operation.

Identity-forwarding headers are only valid within an established and controlled trust boundary. Do not assume every header with an internal-sounding name was generated by a trusted gateway.

Authenticating the connection between two services identifies the technical caller; it does not automatically prove every user identity attached by the caller. If initiating identity must be propagated, there must be a contract verifying the source, integrity, purpose, and usage scope of that context.

Per the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request), permissions must be validated on every request. An authenticated actor record does not replace the authorization decision for a specific action on a specific account.

Do not infer authentication assurance level solely from a method name or a UI flag. If an assurance level is recorded, it must come from a defined, verifiable evaluation mechanism.

## 5. What information helps interpret the actor?

The schema below is an illustrative design for this lesson, not a mandatory standard format.

| Data group | Illustrative field | Purpose |
| --- | --- | --- |
| Subject classification | `actor.kind` | Distinguish requester, authenticated user, staff, and machine |
| Identifier | `actor.principalRef`, `actor.recoveryActorRef` | Reference a known identity or an unattached interaction |
| Identity namespace | `actor.issuerRef`, `actor.tenantRef` | Avoid ID collisions across issuers or tenants |
| Identification source | `actor.identitySource` | Indicate the authoritative source of actor information |
| Authentication context | `actor.authenticationState`, `authContextRef` | Interpret what conditions the actor met at that time |
| Action authorization | `authorization.decisionRef`, `policyVersion` | Cross-check the allow or deny decision |
| Affected object | `subject.accountRef`, `subject.tenantRef` | Separate target account from acting party |
| Business correlation | `recoveryRequestRef`, `interactionRef` | Link events within the same process |
| Technical accountability | `executedBy`, `recordedBy` | Separate initiator from executing service and recorder |

IDs need clear scoping. The string `1234` might be a customer in one tenant and an employee in another system. Use stable references and do not reuse them in ways that attach history to a new person.

Display names, emails, and current roles can change. When it is necessary to know the actor's permissions at the time of action, store a decision reference or controlled summary snapshot from that moment, rather than always looking up current roles and treating them as historical fact.

There is no need to copy the full profile, permission list, or credentials into logs. Select enough information for investigation and keep protected details in an appropriate store.

If the principal is not yet known, intentionally leave the value absent and record the unauthenticated state. Do not populate the target account ID just to avoid a null field.

## 6. Example of a requester with limited recovery authorization

Suppose a requester lost MFA and met the necessary conditions to replace that method. The system grants limited authority for that specific request without creating a full-privilege session.

```json
{
  "eventId": "evt_example_801",
  "eventType": "RecoveryFactorReplacementCommitted",
  "occurredAt": "2026-11-24T09:10:00Z",
  "recordedAt": "2026-11-24T09:10:01Z",
  "actor": {
    "kind": "RECOVERY_CLAIMANT",
    "recoveryActorRef": "ra_example_17",
    "principalRef": null,
    "authenticationState": "RECOVERY_AUTHORIZED",
    "identitySource": "RECOVERY_WORKFLOW",
    "authContextRef": "rac_example_31"
  },
  "subject": {
    "tenantRef": "tenant_example_2",
    "accountRef": "acct_example_44"
  },
  "authorization": {
    "decisionRef": "decision_example_98",
    "policyVersion": "mfa-recovery-v3",
    "allowedAction": "REPLACE_MFA"
  },
  "recoveryRequestRef": "rr_example_61",
  "executedBy": {
    "kind": "SERVICE",
    "principalRef": "svc_recovery"
  },
  "outcome": "COMMITTED"
}
```

The values are illustrative only. `RECOVERY_AUTHORIZED` expresses workflow-scoped limited authorization in the example, not a standardized authentication assurance level.

The record states that an interaction authorized to replace MFA produced a change on the target account. It does not assert from this evidence alone that an individual's legal identity was verified or that the person is permitted to do everything else.

`authContextRef` and `decisionRef` must point to data generated by an authoritative component. Do not accept client-supplied strings and treat them as evidence.

If the operation is denied, record the denial outcome and appropriate basis. Do not use an event type containing `Committed` for a failed attempt.

## 7. Manual support, approval, and acting on behalf

A support workflow may involve three people or systems:

```text
Agent A proposes replacing MFA for account C
  -> Agent B approves per policy
  -> Recovery service executes while conditions remain valid
```

The proposal action, approval action, and execution action must be recorded separately, along with linking references. A support ticket explains the business purpose, but does not by itself prove that B actually approved it.

In the proposal event, the actor is A and the subject is C. In the approval event, the actor is B. In the automated execution event, the service can be recorded as the direct actor while retaining `initiatedBy`, `approvalRef`, or causal links to trace back to A and B.

Any representation must preserve the chain of accountability. Do not change the actor to C across all three events simply because staff are "acting on behalf of the customer".

If an impersonation mode exists, store both the actual staff principal and the account context being represented. Do not keep only the effective user and lose the staff identity.

With shared or emergency accounts, individual attribution is usually weaker. Explicitly record the principal type and usage procedure reference; do not fabricate an individual when available data only proves a shared account was used.

An automated engine accepting evidence is not a manual human approver. Record the accurate decision source, policy version, and corresponding technical principal.

## 8. Preserving actor across asynchronous processing

A recovery request may be sent to a queue before execution. If relying solely on the context variables of the initial HTTP request, the worker may lose the initiating identity or mistakenly record the principal from a previous job.

A controlled actor context must be created when accepting the command and stored or passed along with protected references. When processing:

1. Authenticate the command source and validate the context structure.
2. Reconcile the request, account, tenant, and action scope.
3. Verify that authorization conditions still hold at execution time.
4. Record the executing service identity separately from the initiator details.
5. Link events via command, request, and causal identifiers.

A historical actor context does not mean the granted permission remains valid forever. If staff permissions are revoked, the request expires, or the account changes state, execution policy must re-decide per the operation contract.

A retry should preserve its relationship to the same command, though it may have a separate technical execution attempt. Do not record multiple successful MFA replacements if only one change actually committed.

If a callback arrives from an identity verification provider, the technical actor of the callback is the verified integration party. The verification outcome is data to reconcile against the intended transaction, not authority for the provider to arbitrarily alter credentials.

## 9. Recording the right actor without creating a new secret store

Actor data aids investigation but can contain personal information. The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude) warns against directly logging passwords, access tokens, session identifier values, and sensitive data. The design below favors internal references over copying credentials.

Do not log:

- Presented OTPs or recovery codes, even when rejected.
- Recovery tokens, bearer tokens, cookies, or URLs containing secrets.
- TOTP seeds, private keys, or factor setup QR codes.
- Document images or full identity verification results inside actor fields.
- Full requests or security contexts solely for debugging convenience.

If correlation with a session is needed, use an unauthenticatable audit reference or a purpose-built identifier mechanism. Do not create a "reference" by storing the session token itself.

Do not assume hashing a short code is safe enough to log. Small value spaces can be guessed; usually only a reference to the challenge record and verification result are needed, without storing the code or a transformation of the code.

Claimed contact identifiers, IPs, and user agents all have trust limitations. Store them only with a clear purpose, length limits, and protected access. Do not use a caller-entered email as an authenticated actor label.

String fields must be structured-serialized and sanitized for control characters so callers cannot inject forged records. If an extra attribute is invalid, keep the safe part of the event and flag the attribute error; do not replace a trusted principal with a client-supplied string.

## 10. Protecting record meaning and integrity

Actor, action, subject, and outcome must be bound to the same business event. Audit events or emission intents can be stored in the same transaction as the sensitive change when they share the same storage boundary.

When a change rolls back, do not leave behind a conclusion stating "factor replaced successfully". An attempt record may still need to exist, but it must state that it was an attempt or failure, not a committed outcome.

Distinguishing `occurredAt` and `recordedAt` helps readers understand collection latency. Collector arrival order does not by itself prove business order; appropriate request, version, or causal references are needed.

Protective measures can include:

- Separating application write permissions from permissions to modify or delete history.
- Restricting query and export permissions for actor data.
- Auditing sensitive audit reads or exports.
- Monitoring collection failures, broken links, and duplicate events.
- Setting retention periods and managing correlation data by purpose.
- Providing a way to append sourced corrections rather than silently editing actors in old events.

Do not call logs non-repudiable proof merely because a user ID was recorded. A principal may be compromised, the logging service may have bugs, and source data may be incomplete. Investigative conclusions must account for those limits.

If the audit component fails, there must be a per-action policy, durable buffering, or appropriate alerting. Do not silently drop control requirements for sensitive operations, nor turn every log-ingestion hiccup into locking out the entire service without deliberate design.

## 11. Illustrative scenarios

### Someone enters another person's email

The system records an unauthenticated requester, the interaction, and the internally allowed target metadata. It does not record the account owner as the actor. The public response must still avoid disclosing internal information that enables account enumeration.

### User still has a passkey but lost their password

If a principal is authenticated via a still-usable method, record the authoritative authentication context and specific permission for the password reset operation. Do not infer authorization solely because the account ID in the request matches the username.

### Staff agent handles an MFA recovery ticket

The actor for the support action is the staff principal. The subject is the customer account; the ticket, permission decision, and approval are separate relationships. Readers can trace who proposed, who approved, and which service executed.

### Investigation reveals the principal was compromised

Preserve the historical event that the principal was accepted by the system at the time of the action, then append sourced and timestamped investigation findings. Do not rewrite history into an individual conclusion that the system never proved.

Recovery actor recording is valuable when each record clearly states what the system knew about the actor, how it knew it, and the scope of their authority. Separating claims, principals, target accounts, and executing services allows reconstructing the recovery flow without distorting accountability.