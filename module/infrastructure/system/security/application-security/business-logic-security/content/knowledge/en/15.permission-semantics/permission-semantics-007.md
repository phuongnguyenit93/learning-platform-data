# Permission decision trace: tracing the basis of authorization decisions

## 1. Lesson objectives

In the **Permission Semantics** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), a **permission decision trace** is a structured record explaining how an authorization decision was formed.

A useful trace must answer:

> Who requested what action, on which data, under which policy and permission sources; which conditions were evaluated, and why was the final outcome allow, deny, or indeterminate?

This is especially important when someone holds multiple grants, overlapping scopes, amount limits, delegations, or conditions such as no self-approval. A line saying "user has role FINANCE" usually cannot explain why that specific action was allowed.

After this lesson, you will be able to:

- Distinguish decision traces from business audits, debug logs, and distributed tracing.
- Design traces bound to the exact actor, action, object, revision, and authoritative data sources.
- Represent matching, non-matching, unevaluated, and errored rules without drawing false conclusions.
- Link authorization decisions with execution, rollback, retries, caching, and asynchronous jobs.
- Protect sensitive data inside traces and write tests that verify explanations.

## 2. Why trace authorization decisions?

Consider a reviewer granted:

~~~text
READ all refunds of tenant-1.
APPROVE refunds of branch-a in tenant-1, max 20 million VND.
~~~

The reviewer requests to approve a 50 million refund in `branch-a`.

The following messages are all incomplete or misleading:

~~~text
Permission denied.
Found role REVIEWER.
Policy evaluated.
~~~

A good internal trace must show:

~~~text
Identity and tenant valid.
Target object is refund R, revision 7.
Amount source is server snapshot: 50 million VND.
READ grant does not apply to APPROVE action.
APPROVE grant matches tenant and branch.
Amount exceeds that same grant's 20 million limit.
No complete permitting grant found.
Outcome: DENY.
~~~

This information helps catch implementation flaws, such as pairing the broad scope of `READ` with `APPROVE`, or checking a client-declared amount while approving a different amount.

Traces also help answer during investigations: which policy allowed it, which permission source remained active, which data was stale, and whether the action actually committed.

## 3. Distinguishing types of evidence

| Evidence type | Question answered | What it does NOT prove |
|---|---|---|
| Permission decision trace | Why did the evaluator produce this authorization decision? | That the command committed or external effects occurred |
| Business audit | Who performed what change, with what outcome? | Every internal detail of permission evaluation |
| Security event | Were there blocked attempts, anomalies, or control failures? | That full business content was executed |
| Distributed tracing | Which services did the request traverse, how long did it take, where did it error? | That authorization rules were enforced properly |
| Debug log | Runtime diagnostic details | Durable, structured evidence sufficient to prove a decision |

You can link these record types by IDs, yet you should not treat them as a single type of evidence.

### 3.1. Permit does not mean executed

A command may be permitted yet subsequently fail due to a version conflict, exhausted business limit, or transaction rollback.

~~~text
Decision: PERMIT
Command: ROLLED_BACK
Payment: not created
~~~

Conversely, a client timeout after commit does not mean the action never occurred.

Traces must explain the authorization decision at evaluation time; execution audits must record the action outcome. If proof of disbursement is needed, evidence from the appropriate payment boundary is also required.

### 3.2. A trace is not a capability

Knowing a `decisionId` or `traceId`, or seeing a `PERMIT` trace, does not grant permission.

Never let clients send the ID of an old decision to bypass current checks. That decision may belong to a different actor, action, object, or revision.

If the system uses a protocol to pass decisions between services, it must bind and verify full content, issuer, validity, and purpose. A lookup ID or client-submitted JSON does not constitute such a protocol.

## 4. The chain of basis that must be explained

A decision is typically constructed across layers:

~~~text
Authentication context
    → normalize authorization request
    → select applicable policy
    → fetch authoritative facts
    → check mandatory boundaries and restrictions
    → evaluate relevant grants/rules
    → combine results
    → return decision and accompanying enforcement obligations
~~~

### 4.1. Normalizing the authorization request

The trace should bind to these components:

~~~text
subject: authenticated identity
action: actual business action to be executed
resource: target object or scope
parameters: parameters affecting authorization
context: tenant, timestamp, permission source, and relevant context
~~~

`action` must be mapped by the server to the real handler. Do not log `action=READ` merely because the client declared it while the handler actually approves.

Resources and parameters must correspond to the data that will be acted upon. When checking an amount, the trace should distinguish the server-confirmed value from any client-proposed value.

### 4.2. Facts need both required content and provenance

A fact might look like:

~~~text
refund.branchId = branch-a
source: refund snapshot revision 7

reviewer.limit = 20000000 VND
source: grant G2, entitlement version 203

actor is not creator
source: person identity + case history
~~~

Not every fact needs its raw value written into general-purpose traces. You can store a safe derived result alongside a reference to protected evidence.

However, logging only "limit checked" without knowing which grant supplied the limit or which revision supplied the amount destroys explainability.

### 4.3. Policy version alone cannot substitute for all data versions

The same policy can yield different outcomes when:

- The actor changes groups or loses permissions.
- A delegation expires.
- The resource changes branch, owner, or amount.
- The organizational hierarchy changes.
- A prior approval decision is invalidated by policy.

Traces must record versions or timestamps of relevant data sources, not just the policy file version.

### 4.4. Completeness must be represented

If the evaluator short-circuits after a mandatory denial condition, subsequent rules were not evaluated.

Never record them as `PASS` merely because no failure was observed. Record something like:

~~~text
tenant-boundary: FAIL
grant-evaluation: NOT_EVALUATED
reason: short-circuited after mandatory boundary failure
~~~

If only a partial trace is saved due to size limits, mark the omitted portion explicitly. An incomplete record must never be presented as if the entire basis had been checked.

## 5. Representing outcomes without conflating cases

This lesson uses an illustrative internal outcome model. Status names and combining rules must be specified per the actual system; do not assume every policy engine shares the same semantics.

### 5.1. Final outcomes

| Outcome | Meaning | At enforcement point |
|---|---|---|
| `PERMIT` | Sufficient basis to allow under applicable policy | Proceed to mandatory execution conditions |
| `DENY` | Ground for denial or no matching allow grant | Produce no effects of the blocked command |
| `INDETERMINATE` | Unable to conclude due to missing facts or evaluation error | Never default to allow |

If the actor could not be authenticated, the system may block at the authentication layer before any authorization decision exists. Security events should reflect that accurately rather than inventing a policy evaluation with an undetermined subject.

### 5.2. Per-rule or per-grant outcomes

| Status | Interpretation in illustrative model |
|---|---|
| `MATCH_PERMIT` | An allow grant/rule matched completely |
| `MATCH_DENY` | An explicit prohibition matched |
| `NOT_APPLICABLE` | Rule/grant does not grant permission for this case |
| `INDETERMINATE` | Insufficient data or unable to evaluate |
| `NOT_EVALUATED` | Not run due to short-circuit or documented reason |

A failing condition on an allow grant is not necessarily an explicit deny.

For example, a `READ` grant does not apply to `APPROVE`. The trace should show an action mismatch, rather than claiming the `READ` grant globally forbade `APPROVE`.

Similarly, a 20 million grant does not allow a 50 million item; another grant with matching scope and limit may still allow if combining policy permits it.

### 5.3. Recording the exact combining rule

The example policy evaluates in this order:

~~~text
1. Check all relevant mandatory boundaries/restrictions.
2. If a mandatory prohibition is violated: DENY.
3. If a mandatory condition cannot be determined: INDETERMINATE.
4. If an allow grant matches completely: PERMIT.
5. If no allow grant matches: DENY.
~~~

Traces should record the combining policy or corresponding execution version. If rule priority, explicit deny, or another mechanism is used, the explanation must accurately reflect that mechanism.

Never record "no deny found" to imply `Permit` when policy requires at least one matching allow grant.

### 5.4. Primary reason and secondary conditions

A decision may have multiple failing conditions. The system can pick a deterministic `primaryReason` for handling while retaining the results actually evaluated.

Do not pick an arbitrary reason based on hash-map iteration order. Reordering data should not cause business messages and operational metrics to fluctuate meaninglessly.

When short-circuiting, report only known reasons. Never claim the remaining conditions were valid.

## 6. A structured internal trace

The example below illustrates approving 50 million at `branch-a`. IDs are illustrative data; full records belong in a protected internal scope.

~~~json
{
  "schemaVersion": 1,
  "decisionId": "dec-701",
  "requestId": "req-501",
  "evaluatedAt": "2026-11-22T03:00:00Z",
  "subject": {
    "accountId": "account-17",
    "personId": "person-17",
    "activeTenantId": "tenant-1"
  },
  "action": "REFUND_APPROVE",
  "resource": {
    "type": "REFUND",
    "id": "refund-88",
    "version": 18,
    "revision": 7
  },
  "policy": {
    "id": "refund-approval",
    "version": 12,
    "combiningRule": "MANDATORY_THEN_ANY_COMPLETE_PERMIT"
  },
  "facts": {
    "resourceSnapshotRef": "refund-88/revision-7",
    "entitlementVersion": 203,
    "branchId": "branch-a",
    "amount": 50000000,
    "currency": "VND"
  },
  "mandatoryChecks": [
    {
      "ruleId": "tenant-boundary",
      "result": "PASS"
    },
    {
      "ruleId": "independent-reviewer",
      "result": "PASS"
    }
  ],
  "grantEvaluations": [
    {
      "grantId": "grant-read-tenant",
      "result": "NOT_APPLICABLE",
      "checks": [
        {
          "name": "action",
          "result": "FAIL",
          "reasonCode": "ACTION_MISMATCH"
        },
        {
          "name": "remaining-conditions",
          "result": "NOT_EVALUATED"
        }
      ]
    },
    {
      "grantId": "grant-approve-branch-a",
      "result": "NOT_APPLICABLE",
      "checks": [
        {
          "name": "scope",
          "result": "PASS"
        },
        {
          "name": "amount-limit",
          "result": "FAIL",
          "reasonCode": "AMOUNT_EXCEEDS_GRANT_LIMIT",
          "limit": 20000000,
          "currency": "VND"
        }
      ]
    }
  ],
  "coverage": {
    "requiredChecks": "COMPLETE",
    "candidateGrantEvaluation": "COMPLETE"
  },
  "outcome": "DENY",
  "primaryReason": "NO_MATCHING_GRANT"
}
~~~

This trace proves the bases recorded by the evaluator at the represented level of detail. It does not by itself prove source data could not be forged; fact sources and record-protection mechanisms must still be trustworthy.

### 6.1. Not every implementation needs to store the full example

A system can separate:

- Mandatory decision summaries linked to business records.
- Detailed investigation traces with stricter access controls.
- Separately managed snapshot or fact-source references.

If keeping only derived outcomes, state the limitation clearly: it may explain which rule failed yet may not deterministically reproduce the entire old evaluation.

### 6.2. Version schemas alongside usage contracts

Reason codes, action types, rule statuses, and field meanings require stable contracts.

Reporting tools should never have to parse prose strings like "reviewer appears to lack permission." Use defined reason codes, while user-facing explanations are built per language and viewing permissions.

Schema or semantic changes must be managed so historical traces remain readable accurately.

## 7. Generating traces from the exact decision-making evaluation

### 7.1. Avoid running a second evaluation solely to explain

The following pattern can produce false explanations:

~~~text
Pass 1: evaluate → PERMIT.
Permission or object data changes.
Pass 2: explain → DENY.
Store Pass 2's trace beside the command that used Pass 1's decision.
~~~

Traces must be generated from the exact facts and execution branches of the decision that was actually used.

A simulation endpoint may re-evaluate current policy, yet it must label that as a new simulation/explanation with its own ID and timestamp.

### 7.2. Java illustration

The code below uses hypothetical types and an allow-grant set. Mandatory restrictions are checked first per the example policy.

`TraceRecorder` collects in memory rather than calling an external logging service on every predicate. `Facts` is a normalized snapshot; checks produce no business side effects.

~~~java
Evaluation evaluate(AuthzRequest request, PolicyFacts facts) {
    var trace = TraceRecorder.start(
            decisionIds.next(), request.safeSummary(),
            facts.safeEvidenceRefs());

    try {
        facts.requireTrustedAndSufficient();

        if (!trace.check("tenant-boundary",
                boundaries.allow(request, facts))) {
            trace.skipGrantEvaluation("MANDATORY_BOUNDARY_FAILED");
            return trace.finish(DENY, "OUTSIDE_TENANT");
        }

        if (!trace.check("independent-reviewer",
                duties.isIndependent(request, facts))) {
            trace.skipGrantEvaluation("MANDATORY_RESTRICTION_FAILED");
            return trace.finish(DENY, "DUTY_CONFLICT");
        }

        for (var grant : facts.permitGrants()) {
            trace.startGrant(grant.id());

            if (!trace.check("action",
                    grant.actions().contains(request.action()))) {
                trace.notApplicableAndSkipRest("ACTION_MISMATCH");
                continue;
            }

            if (!trace.check("scope",
                    scopes.matches(grant, request, facts))) {
                trace.notApplicableAndSkipRest("OUTSIDE_GRANT_SCOPE");
                continue;
            }

            if (!trace.check("conditions",
                    conditions.matches(grant, request, facts))) {
                trace.notApplicableAndSkipRest("GRANT_CONDITION_FAILED");
                continue;
            }

            trace.matchedPermit(grant.id());
            trace.skipRemainingGrants("COMPLETE_PERMIT_FOUND");
            return trace.finish(PERMIT, "MATCHING_GRANT");
        }

        return trace.finish(DENY, "NO_MATCHING_GRANT");
    } catch (RequiredFactUnavailable ex) {
        trace.recordFactFailure(ex.safeCode());
        return trace.finish(INDETERMINATE, "REQUIRED_FACT_UNAVAILABLE");
    }
}
~~~

In this example, `scopes.matches` must check both resource type and the grant's complete scope. `conditions.matches` includes validity, limits, currency, and applicable constraints. Helpers must have clear contracts; tracing cannot fix a buggy predicate.

Each check records the exact boolean already computed. Never invoke a predicate a second time merely to capture log details.

### 7.3. Limitations of the illustrative code

- This policy stops once one complete allow grant is found after mandatory checks. Remaining grants are recorded as not evaluated.
- If explicit denies exist elsewhere in the system, this exact ordering must not be used if it could miss a deny.
- Errors outside known categories must be handled safely by the enforcement layer, never defaulting to `Permit`.
- Contents of `safeSummary` and `safeEvidenceRefs` must be governed by field allowlists.
- `Evaluation` is a structured internal result; it has not committed any command or issued any disbursement.

A verbose trace that fails to mirror the real decision branches still has no explanatory value.

## 8. Binding decisions to enforcement points

### 8.1. Enforcement points must check the exact outcome

The following conditional pattern can let `INDETERMINATE` slip through:

~~~text
If decision != DENY:
    execute command
~~~

The enforcement point must require a valid `Permit` outcome per contract, while checking associated bindings and obligations.

The decision must bind to the exact:

~~~text
actor and authority source
actual action
tenant and resource
relevant revision/version
material parameters
applicable policy/facts and validity
~~~

Never evaluate refund R1 and execute R2. Never approve an amount from revision 7 using a decision based on revision 6.

### 8.2. Decisions and business checks need the same consistency boundary

A flow may be structured as:

~~~text
Begin transaction
    → lock/load protected data
    → gather authoritative facts
    → evaluate and generate trace
    → require Permit, check bindings and obligations
    → check version/state/business invariants
    → persist changes
    → write minimal decision evidence and audit
    → write required outbox
Commit
    → publish success outcome
~~~

Locking/versioning must protect attributes used in making the decision. If those live in an external service, an appropriate freshness and revocation protocol is required; a local transaction does not automatically lock external sources.

A trace can record observed data versions, yet recording alone does not prevent races. Both evidence and enforcement mechanisms are required.

### 8.3. Obligations attached to Permit must be fulfilled

Some systems return decisions paired with requirements such as:

- Return only an allowed set of fields.
- Return only rows within a defined scope.
- Require step-up authentication before the action.
- Record mandatory evidence.
- Enforce validity or parameter limits.

If the enforcement point ignores those requirements, a `PERMIT` trace can look valid while returned data still exceeds authority.

Record clearly whether requirements were fulfilled or the enforcement point blocked execution for lack of support. Never rewrite a policy trace to "denied" to hide that policy conditionally permitted something enforcement failed to satisfy.

### 8.4. Mandatory evidence and diagnostic traces can have different contracts

For sensitive actions, the system may require a minimal record:

~~~text
decisionId
actor, action, resource, and revision
outcome = PERMIT
necessary policy/fact versions
command/transition reference
~~~

This record together with the audit can commit alongside business changes. If mandatory evidence cannot be persisted, the transaction must not report success.

Detailed diagnostic traces may be exported asynchronously. If purely optional, export failures need not halt all business operations. The contract must state which parts are mandatory, which may be omitted, and how data loss is detected.

Never call a remote logging service on every predicate and treat it as atomic with the business database.

### 8.5. Denial traces must not be lost to unintended rollbacks

A denied request has no business mutation to commit. If security events are written inside a transaction that later rolls back, those records may vanish too.

Design an appropriate denial-logging path, such as writing after the handler concludes or via a separate protected event-recording mechanism. Trace-writing failures must never turn `Deny` into `Permit`.

Similarly, a `Permit` followed by rollback may produce an attempt event recording:

~~~text
decision = PERMIT
enforcement = BUSINESS_CONFLICT
command = ROLLED_BACK
~~~

Never allow an attempt record to be mistaken for a successful commit audit.

## 9. Timestamps and decision chains across services

### 9.1. Decisions are events in a temporal context

Traces should distinguish relevant milestones:

~~~text
factsObservedAt
evaluatedAt
commandCommittedAt
externalEffectConfirmedAt
~~~

Not every trace has all four. If not yet committed or external outcome is unknown, never fill in a fake timestamp just to make the record look complete.

Yesterday's `Permit` trace does not prove the actor still has permission today. Conversely, losing permission today does not prove yesterday's decision was wrong.

### 9.2. A correlationId does not replace decisionId

A request may cross multiple checkpoints:

~~~text
Gateway: checks API access capability
Application: checks object-level APPROVE
Worker: checks EXECUTE for assigned operation
~~~

Distinct decisions should have distinct IDs, linkable via `requestId`, `operationId`, or `parentDecisionId` where appropriate.

`CorrelationId` helps trace an event chain. It does not prove the caller was authorized at every step and must never be used to skip checks.

Externally supplied correlation values must be treated as untrusted data, never as identity or authority.

### 9.3. Recording the right actor at each step

A job may be initiated by Lan while `worker-service` is the executing principal at a later step.

Traces should distinguish:

- Currently authenticated principal at the checkpoint.
- Business initiator.
- Real identity and effective identity when acting on behalf of another.
- Delegation source or delegated scope.
- Operation and snapshot the job is allowed to process.

Never log the worker as Lan if the worker uses a separate service authority. Nor lose the initiator merely because data passed through a queue.

These attributes must come from trusted context, not from an arbitrary `actorId` field in a message.

### 9.4. Job admission and job execution are two decisions

A `Permit` to create a job does not automatically permit the job to perform every subsequent action.

If policy requires re-evaluation when the worker runs, the new evaluation's trace must capture facts and permissions applying at that time. If a fixed delegated authority was bound to the job, document that authority's scope and validity.

When a worker receives evidence that a payment already happened, recording that fact differs from requesting permission to issue a new payment. Traces must name the exact action to avoid confusing reconciliation with generating new side effects.

## 10. Caching and idempotency must preserve decision provenance

### 10.1. A cache hit is not a fresh run of every rule

A cached record may store the outcome and a reference to the original trace. When used, verify it applies to the right actor, action, tenant, resource, parameters, and relevant versions/validity.

One way to represent this:

~~~text
decisionId = ID of current decision served
evaluationMode = CACHE_HIT
originDecisionId = decision that populated the cache
sourceEvaluatedAt = original evaluation timestamp
servedAt = current usage timestamp
bindingValidation = cache applicability check outcome
~~~

Never copy old `PASS` rule results and update timestamps to create the illusion they were just re-evaluated.

If only the cache key was checked without verifying required dependencies, the trace must not claim permissions were freshly confirmed.

### 10.2. Command replay does not mean executing again

On the first attempt:

~~~text
D1: APPROVE → PERMIT
Command C1: COMMITTED
Response: lost
~~~

On retry with the same key and same payload:

~~~text
D2: check current permission to read outcome/receipt
Response: returns C1's result
New approval effect: none
~~~

Traces should link the replay to the original command and decision while separating the authorization decision to read current results.

Knowing an idempotency key is not proof of permission to view receipts. If an incomplete job actually resumes execution, it must still obey job execution policy, not just receipt-retrieval rules.

### 10.3. Do not collapse all attempts into one decision

A command may be submitted multiple times, denied once, and later permitted after permissions change.

Keep attempts and decisions distinct, linked via appropriate identifiers. Never overwrite an old `Deny` trace with a new `Permit`, nor count retries as multiple successful actions.

## 11. Reproducing decisions for investigations

Investigations may require re-running the evaluator over historical policy and facts to verify outcomes. Faithful reproduction requires knowing:

- Policy version and combining semantics.
- Evaluator version and outcome-affecting helpers.
- Necessary facts, provenance, data types, and timestamps.
- Representation of monetary amounts, currency, time, and identity relations.
- Which parts of traces/facts were redacted or are no longer retained.

A trace storing only a reason code is insufficient to promise exact reproduction of every decision.

Investigative replay must run in a side-effect-free environment or evaluation mode. It carries its own `replayRunId` and references `originalDecisionId`; it must never trigger payouts, create assignments, or write fake audits as if it were a new user action.

If outcomes differ, determine whether the cause was policy, facts, engine version, or missing evidence rather than immediately concluding the original run was buggy.

Hashes help verify content integrity against a trusted reference; merely storing a hash beside data proves neither provenance nor resistance against someone who can modify both.

## 12. Traces are data that must be protected

### 12.1. Explanation details can leak policies and sensitive data

A trace can reveal:

- Which groups an actor belongs to and which grants they hold.
- Approval limits of an individual or unit.
- Management lines, delegations, or creator identities.
- Existence of tenants, branches, and resources.
- Monetary amounts, risk tiers, or beneficiary details.
- Rule structures and operational exception branches.

Never return the full trace to every denied caller.

Visibility tiers can be separated:

| Viewer | Information appropriate per policy |
|---|---|
| Regular caller | Safe message and support reference code |
| In-scope support agent | Outcome and necessary reason categories |
| Authorized investigator | Detailed trace, facts, and permitted evidence |
| Policy administrator | Policy-verification details within corresponding scope |

Viewing traces requires its own action and scope. Knowing a `decisionId` or holding current read access to a resource does not implicitly grant access to other people's full permission histories.

### 12.2. Protecting explain and simulation endpoints

An endpoint letting clients freely pick `actorId`, `resourceId`, and policy and returning full explanations can become an oracle for enumerating identities, objects, and internal rules.

Check the requester's permission to explain, constrain target data, and ensure simulations produce no business effects.

If simulating another subject is permitted for policy administration, records must distinguish the operator running the simulation from the simulated subject. Never treat a simulation result as a real decision for a command by that subject.

### 12.3. Using structured schemas and field allowlists

Never blindly dump:

~~~text
entire tokens
Authorization headers
full requests/responses
raw exceptions containing secret data
full entities or HR records
~~~

Select necessary fields, normalize types, and encode safely for the log format. User input containing newlines or log-like payloads must never forge separate log entries.

Replacing identifiers with pseudonyms or hashes can help reduce exposure, yet does not automatically anonymize data. Small-domain values or easily joinable relations can still be inferred.

### 12.4. Protecting integrity and lifecycle

Control who can write, read, export, edit, or delete traces. Audited subjects should not be able to alter evidence to conceal their actions.

Append-only storage, segregated access controls, or integrity-verification mechanisms can be used as needed. Those mechanisms still require managing write sources and associated keys/privileges.

Retention periods must fit investigative purposes and data policies. Once historical facts or policies expire from retention, investigative tools should indicate that full reproduction data is no longer available.

### 12.5. Size limits must not truncate authorization enforcement

An actor with many grants or sending repeated blocked requests can generate large trace volume.

Limit record size, number of exported facts, and explain-query rates. Yet distinguish clearly:

~~~text
Trace-recording limits:
    may truncate details and mark omission

Policy-evaluation limits:
    must never skip mandatory checks and default to Permit
~~~

If budget is exhausted before evaluating required conditions, the result must reflect indeterminate/error per contract and create no unauthorized effects.

Sampling may be used for optional diagnostic details. Never use sampling while claiming complete minimal evidence for every sensitive action if only a fraction is actually stored.

Operational counters can aggregate by action/reason code; avoid turning every `resourceId` or `decisionId` into an unbounded metric label.

## 13. Testing both decisions and explanations

### 13.1. Scenario matrix

| Scenario | What must be verified |
|---|---|
| One allow grant matches completely | `Permit` and trace pinpoint exact grant, action, resource, and facts |
| Broad `READ` with narrow `APPROVE` | Does not merge `READ` scope into `APPROVE`; trace keeps grants separate |
| Scope matches but exceeds limit | Trace records exact failing condition and authoritative amount |
| Grant action mismatch | `NOT_APPLICABLE`; unevaluated conditions are not logged as `PASS` |
| Tenant boundary failure | `Deny`; skipped steps marked `NOT_EVALUATED` |
| Permission source unresponsive | Appropriate `Indeterminate`/error; command cannot execute |
| Policy has mandatory checks before grants | Does not stop at an early permit and skip mandatory restrictions |
| Short-circuit after valid permit | Trace explicitly marks remaining grants unevaluated |
| Resource changed after stale observation | Rejects stale binding; trace binds to data actually used |
| `Permit` followed by domain conflict | No fake commit audit; attempt and rollback distinguished |
| Unable to store mandatory minimal evidence | Command does not commit per contract |
| Optional diagnostic trace export fails | Handled per policy; neither loses mandatory evidence nor grants access |
| `Deny` followed by transaction rollback | Security-event write path does not accidentally drop required evidence |
| Cache hit | References origin decision; does not pretend rules just re-ran |
| Retry of committed command | Links original outcome; adds no effects or fake extra approvals |
| Caller guesses/knows `decisionId` | Cannot read out-of-scope traces |
| Investigative simulation/replay run | Produces no business mutations |
| Trace exceeds size limit | Marks omitted details; still evaluates all mandatory conditions |
| Payload contains secrets or control characters | Trace obeys allowlist; no secret dump or log injection |
| Worker executes on behalf of initiator | Current principal, initiator, and authority source distinguished |

### 13.2. Do not merely snapshot raw JSON

Timestamps, IDs, and non-semantic item orderings may legitimately vary. Tests should assert key invariants:

~~~text
audit decisionId references the exact evaluation used
actor/action/resource match the command
resource revision matches approved content
grantId matches the true permission source
facts and reason codes accurately explain the outcome
no skipped condition is marked PASS
no effects from blocked commands
~~~

Validate schemas and required fields separately. Do not couple tests to arbitrary presentation order unless required by contract.

### 13.3. Testing single-evaluation fact sourcing

A test can configure the data source to return two different versions if queried twice:

~~~text
First read: amount = 50 million, revision 7.
Second read: amount = 10 million, revision 8.
~~~

A properly designed flow must use the selected, protected snapshot for the decision; never compute a decision from one version and explain it with another.

When testing execution, use transactions/versions to confirm modified content fails binding checks. Counting mock calls alone does not prove concurrency safety, yet helps uncover unintended re-reads on explain paths.

### 13.4. Testing missing facts

Remove a required fact, such as limit source or tenant membership, then request approval.

Verify:

- Trace names the missing fact or source failure with a safe code.
- Never mislabels it "no grant" if the grant set could not actually be read.
- Enforcement does not treat `Indeterminate` as `Permit`.
- No business decision, reservation, or outbox from the blocked approval.
- Response does not leak internal permission-source details to out-of-scope callers.

## 14. Investigation case: what does the trace say when the amount changed?

Hung has a 20 million VND approval limit at `branch-a`. Refund R is at revision 7 with amount 50 million. The client sends an extra `amount=1000` in the approve body.

A buggy implementation might check 1000 while the handler approves the stored 50 million.

During investigation, connect the evidence:

~~~text
Command:
  who sent it, which action, which object, which expected version

Decision trace:
  which amount was used for evaluation
  whether amount source was client or server snapshot
  which grant and limit were used
  which revision/facts were recorded

Execution audit:
  which revision was approved
  which amount and state committed
  which decisionId was referenced
~~~

If the trace used 1000 from the client while the audit approved revision 7 for 50 million, the flaw lies in binding between decision and executed data. Changing error messages or adding role logs will not fix the bug.

The right design evaluates on the authoritative amount from the exact snapshot, protects that snapshot on write, and allows execution only under that binding. In the example, the outcome must be no matching approve grant.

Traces are helpful only when fact provenance is recorded truthfully. A "DATABASE" label hardcoded arbitrarily proves nothing about whether data genuinely came from the database; verify and test protected sources.

If a trace shows `Deny` while a successful approval exists, first check whether they share the same attempt/command and same binding. Only after confirming they belong to the same execution can you conclude enforcement ignored the decision; avoid confusing a later `Deny` with an earlier valid `Permit`.

## 15. Decision trace specification template

You can use this template during design:

~~~text
Action and evaluation checkpoints:
Decision/attempt identifiers and command linkage:
Actor, action, resource, revision, and material parameters:
Fact sources and versions to retain:
Policy and combining semantics:

Per-rule/per-grant statuses:
Short-circuiting and marking unevaluated steps:
Outcome, primary reason, and coverage:
Accompanying obligations and enforcement outcome:

Mandatory minimal evidence:
Optional detailed trace:
Recording behavior on Deny, rollback, cache, replay, and async:
Trace read permissions and explanation tiers per audience:
Redaction, integrity, retention, and size limits:
Test cases linking traces to committed data:
~~~

## 16. Self-check questions

1. Why does a `Permit` trace not prove an action committed?
2. How does an inapplicable grant differ from an explicit deny?
3. Why must unevaluated rules never be logged as `PASS`?
4. Besides policy version, which fact versions affect your decisions?
5. If `explain` runs after `evaluate` against new data, how can the explanation be wrong?
6. How must cache hits and idempotent replays link to the original decision?
7. Does knowing a support reference code mean the caller is allowed to view the trace?
8. If trace logging fails, which minimal evidence must exist before announcing an action succeeded?

A trustworthy decision trace must connect **the basis used, the decision returned, and the corresponding execution**. It must be clear enough to investigate an authorization bug without opening new data-read paths or replacing the very access controls it explains.
