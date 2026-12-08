# Compromised actor assumptions

A request with a valid token, valid signature, and matching role does not yet prove the account owner is actively performing it. Someone else may have obtained the login session, compromised the device, or used a service's credentials.

**Compromised actor assumptions** are an explicit way of stating which actor can be compromised, what the attacker controls, and which business rules must still hold. The goal is not to assume every component fails simultaneously, but to pick meaningful boundaries for design and testing.

In the **Actor Model** chapter, this lesson connects the actor model to protecting approvals, pricing, object-level permissions, transactions, idempotency, and background tasks. Once a valid identity is in someone else's hands, the remaining business constraints govern the extent of damage.

## 1. Valid identity and intentional action are two different problems

Authentication helps the system identify a subject via a mechanism: login session, token, certificate, or service credentials. If that mechanism is used by an attacker, the system may still recognize requests as coming from a valid account.

Distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Valid actor | Subject recognized by the system via authentication mechanism | Buyer account with an active session |
| Compromised actor | Subject's ability to act is controlled by another party within certain bounds | Someone else uses the buyer's session |
| Malicious insider / user | Real account owner uses granted permissions abusively | Creating many profiles to consume processing capacity |
| Service with compromised credentials | Another party can impersonate the service wherever those credentials are accepted | Able to call APIs under the worker's identity |
| Controlled service runtime | Another party can control the process and use resources accessible to that process | Reading secrets, altering message content, or writing data with runtime permissions |

Many business controls protect against both compromised accounts and malicious users: object bounds, limits, state machines, and independent approvals. However, root causes, detection signals, and recovery measures can differ.

An audit line attached to `user-17` shows the system attributed the action to that account based on available authentication evidence. It does not by itself prove the real owner consented to the effect or that their device was uncompromised.

## 2. State explicitly at what level compromise is assumed

Writing only "assume the account is hacked" leads design teams to imagine different capabilities. Control levels must be described before evaluating countermeasures.

| Assumption level | What the attacker can do | What is not automatically inferred |
| --- | --- | --- |
| Holds buyer session | Call APIs where session is accepted, alter parameters, retry, and run concurrently | Self-signing admin tokens or writing directly to the database |
| Holds approver account | Make decisions that the account has authority to issue | Controlling another approver's account or altering all policies |
| Holds service credentials | Call targets accepting those credentials under the service identity | Controlling the service's code or using all its infrastructure accounts |
| Controls worker runtime | Act within the network, secrets, and infrastructure permissions the runtime holds | Controlling all services or all independent data stores |
| Holds business admin rights | Modify configurations and permissions the role is permitted to manage | Implicitly overriding independent decisions outside that admin scope |
| Controls multiple independent subjects | Coordinate the corresponding roles | Guarantees relying on those exact subjects remain intact |

Do not evaluate "resisting buyer account compromise" by giving the attacker arbitrary access to edit the approval table if that capability is outside the assumption. Conversely, when a runtime can write directly to tables, checking only API endpoints will not cover that compromise level.

Also record which assumptions remain trusted: identity source, permission decision point, pricing data, storage mechanism for approved content, database, or an independent control service. Countermeasures are meaningful only within the trust boundaries they require.

## 3. Writing a testable assumption card

A useful assumption needs to answer four parts: actor, control capabilities, assets, and desired guarantees.

Example for a buyer account:

```text
Actor:
  Buyer user-17 belonging to organization-a.

Control capabilities:
  Uses a valid session of the account.
  Calls APIs directly and bypasses the UI.
  Alters request fields, object IDs, and operation order.
  Retries, changes idempotency keys, or sends concurrently.

Boundaries still trusted:
  Server verifies identity and permissions per design.
  Authoritative prices and approved content records are not directly modified.
  Independent approver accounts are uncompromised.
  Storage and transactions provide chosen guarantees.

Guarantees to preserve:
  Cannot read or edit orders out of scope.
  Cannot self-approve via any execution path.
  Cannot use unapproved content to pay.
  Cannot create duplicate charges or exceed aggregate limits.
  Cannot consume capacity beyond granted quotas.
```

The trusted-boundary section is not an excuse to ignore implementation bugs. It clarifies which paths need testing and when a scenario with a broader compromise level must be added.

Separate cards should be written for approvers, integration services, or administrators if those actors hold significant authority. Do not lump all actors into one card and make a blanket claim that the system is "safe under compromise."

## 4. From actor permissions to blast radius

**Blast radius** is the set of assets and effects a compromise level can impact under the conditions considered.

It can be analyzed across dimensions:

- **Objects:** one order, one customer, one department, or an entire organization?
- **Data:** only info needed for work, or also cost prices, contracts, and internal notes?
- **Actions:** read, edit drafts, approve, transfer funds, or grant permissions?
- **Value:** how much money or benefit at most?
- **Time:** for how long before permissions expire, are revoked, or require re-confirmation?
- **Count:** a single effect or infinitely repeatable?
- **Propagation paths:** can services be abused or permissions granted to other actors?

Least privilege helps shrink this radius, yet must be applied per business logic. A role named `USER` can still cause severe damage if allowed to create unlimited billable jobs.

A per-transaction limit also does not automatically cap total damage. If each call allows up to 4,900,000 VND, many consecutive calls can still produce a large total. To protect aggregate budgets, an aggregate invariant per subject, recipient, period, or appropriate scope is needed.

For legitimate users, limits must still allow completing work. The goal is to constrain effects per contract, not render every action impossible.

## 5. Example: order creator session is compromised

Suppose an organizational purchasing system has rules:

1. Buyers may operate only on orders within assigned scope.
2. Prices and totals are determined on the server.
3. Orders must be approved by an authorized person other than the creator per policy.
4. Approvals bind to content, amount, currency, and conditions determining effects.
5. Significant content changes invalidate prior decisions or are rejected.
6. Payments obey limits and do not double-charge the same obligation.

The attacker controls the order creator's session without controlling the approver. Sequences to consider include:

```text
A. Create order -> call approve API directly.
B. Edit approvedBy in request -> request approval.
C. Use another organization's order ID -> read or modify.
D. Approved order -> swap product, quantity, or recipient -> pay.
E. Send command to worker -> ask worker to use internal privileges to skip approval.
F. Retry same operation or swap keys -> attempt to create extra effects.
G. Send multiple concurrent operations -> contend for remaining limit.
```

These sequences require no forged tokens or mistyped data. A system relying solely on "logged in" or "UI lacks that button" will lack crucial bounds.

### 5.1. Invariants that must still hold

| Rule | What must be enforced even when a valid session is compromised |
| --- | --- |
| Object-level permissions | Cross-check organization, ownership, or assignment on the server |
| Authoritative price source | Never take client-declared prices as payment decisions |
| Decision separation | Never allow creators or flows running for creators to become independent approvers |
| State machine | Never allow drafts or pending-approval orders to jump directly to payment |
| Approved content | Cross-check exact version and fields affecting the outcome |
| Aggregate limits | Check and update atomically per budget scope |
| Idempotency and business uniqueness | Never create extra effects via retries or key switching |
| Quotas | Limit total work volume and capacity-holding tasks |

If the attacker only performs actions the buyer is permitted to perform within those limits, the system may not yet distinguish malicious intent via permission checks alone. Depending on risk, additional confirmation, monitoring, or independent decisions are needed for sensitive effects.

## 6. Approver account is compromised: what protection remains?

When an approver is compromised, a `hasRole(APPROVER)` check may still pass. One must look at bounds still independent of that credential:

- The approver can only process the assigned organization, department, or cases.
- Decisions apply only to the specified content version and amount.
- Cannot approve beyond their own limit or beyond related budgets.
- No-self-approval rules still apply per the policy's meaningful identity.
- High-value decisions may require a genuinely independent second subject.
- Adding approvers, changing limits, or altering policies must not become an out-of-process self-escalation path.

One person holding two accounts is not necessarily two independent approvers. If policy requires separating accountable humans, an appropriate relationship model and corresponding account governance are required; comparing two different `userId` strings alone does not prove that.

Similarly, an approver may have permission to edit part of the data. Policy must state clearly whether they may edit and approve the same content, or whether edits must route through a separate workflow.

### 6.1. Strong authentication and re-confirmation have their own protection scope

Multi-factor authentication or re-confirmation can reduce misuse of a stolen credential under corresponding conditions. Yet if the attacker already controls an authorized session or the confirmation device, subsequent decisions cannot be assumed to reflect the user's true intent.

For sensitive actions, confirmation should bind to the concrete effect: object, amount, currency, recipient, and content version. An overly broad "confirmed in session" flag could be reused for a different action later.

Confirmation evidence also needs expiration, scope, reuse rules, and appropriate atomic updates. If a user confirms 1,000,000 VND to partner A and the request is altered to recipient B, the system must detect it is no longer the same effect.

These measures add defense layers, yet still rely on assumptions about the channel and confirming subject. Those assumptions must be described accurately in the actor card.

## 7. Compromised service and propagation paths across the system

### 7.1. Holding service credentials

Suppose an attacker can call APIs under the `payment-worker` identity. The target service must still check capability, organization, object, source command, and business state.

Valid credentials must not allow:

```text
payment-worker self-creating approval decisions;
export-worker selecting organizations outside command scope;
notification-service changing payment amounts or recipients;
a job lacking delegation automatically becoming an all-privileged system task.
```

Restricting services by function reduces propagation paths. If every workload uses the same all-privileged principal, losing one credential can expand impact across many business domains.

### 7.2. Runtime control

If an attacker controls the process, they can bypass checks residing solely inside that process. At that point, examine data access, secrets, network, and other services the runtime can reach.

For example, a worker holding privileges to directly modify any order state might not need to call the API holding guards. The "target service will check" model does not cover that direct write path.

Independent boundaries can preserve partial protection: narrow database privileges, resource-owning services checking commands, budgets enforced by another component, or downstream receivers verifying limits. Each measure works only if the compromised party cannot alter or bypass the corresponding boundary.

If the very component holding full authority to decide and alter evidence is controlled, data emitted solely by it can no longer be treated as independent proof. Clearly record the changed assumption rather than claiming audits inside that process still prove all actions valid.

### 7.3. Do not turn services into privilege-escalation paths

A low-privilege user may not compromise service credentials yet still control parameters of a job. If the worker trusts that data and exercises its own privileges, the user has acted through a broader-privileged component.

Therefore, the actor model must separate initiator, executing service, and authority source of the work. Execution permissions must not arbitrarily sum to the union of both user and service permissions.

## 8. Preserving invariants under attacker-chosen operation ordering

A compromised actor can time calls precisely, retry very rapidly, or coordinate multiple sessions. The system must preserve rules across action sequences, not only check single requests in isolation.

### 8.1. Approvals must bind to content

A valid state transition should check simultaneously:

```text
Subject still holds sufficient permissions per applicable policy.
Object is within scope.
Source state permits the action.
Content version matches the decision.
Fields determining effect were not swapped.
Shared limits still have capacity.
```

Client-sent version values are expected comparison data, not proof that content was approved. Compare against authoritative data on the server.

### 8.2. Checks and updates must coordinate

Two requests may both see 1,000,000 VND remaining in budget and each consume 800,000 VND. Individual limit checks appear valid yet the combined effect exceeds capacity.

Transactions, conditional updates, locks, or versioning mechanisms must protect the exact scope of the invariant. Locking individual orders alone does not protect an organization's shared limit.

An adversarial scenario can be expressed as:

```text
Setup: budget has 1,000,000 VND remaining.
Have two 800,000 VND operations contend on the same scope.
Wait for related changes to finish.
Verify: committed total does not exceed budget.
Verify: ungranted operation produced no unauthorized external effect.
```

### 8.3. Idempotency does not replace business uniqueness rules

Same key and same content must follow the anti-duplication contract. However, an attacker can change keys. An already-paid obligation still needs state and constraints so it is not re-executed.

Conversely, not all operations with identical payloads are the same obligation. Business identifiers must reflect what may repeat and what may not.

Results stored for replay must also be isolated and authorized. One actor must not use another subject's key to read data or receive sensitive outcomes.

### 8.4. Errors and cancellations must not wrongly restore benefits

Timeouts do not prove an effect did not happen. Cancellation requests do not prove a worker has stopped. If every error returns full quota or allows re-execution, an attacker can deliberately exploit that uncertainty.

Keep unknown states, settle consumed portions, and reconcile external effects per contract. Resilience is part of logic defense when an actor intentionally picks when to disconnect or retry.

## 9. Detection and revocation within a meaningful timeframe

Signals supporting detection include unusual actions, recipient changes, workload spikes, repeated denials, or usage outside familiar operating scopes. They are evaluation signals, not absolute proof of account compromise.

A compromised actor can act slowly and mimic normal behavior. Therefore, core invariants should not activate only when the system flags risk.

When deciding to revoke, examine active layers:

| Layer | What must be determined |
| --- | --- |
| Account | Are new sessions or new job intakes blocked? |
| Sessions, tokens | Until when are existing authentication credentials still accepted? |
| Permission cache | How long are stale decisions reused? |
| Grants and delegations | Is already-issued work revoked or independently valid per policy? |
| Queues | Are unstarted jobs re-checked before causing effects? |
| Executing jobs | Can they be halted, downstream effects blocked, or must executed parts be reconciled? |
| Download links and results | Can a stripped actor keep fetching data via copies or still-valid URLs? |

Changing a password or rotating a secret does not prove all issued sessions, tokens, grants, and results are invalid. Each type needs a described mechanism and validity boundary.

If using tokens verifiable independently of the issuing server, early revocation depends on state-checking designs, expirations, or related mechanisms. Do not assume flipping a flag in a database immediately affects everywhere tokens are accepted.

Work that already caused external effects must be handled per actual state. Revoking new permissions does not automatically refund money or retrieve transferred data.

## 10. Audit and evidence when the actor is untrusted

Distinguish actor-claimed data from data observed or established by trusted components.

Examples:

| Information | Interpretation |
| --- | --- |
| `reason=customer-approved` sent by client | Claim about reason; not yet proof customer confirmed |
| Identity from authentication context | Account or workload recognized by the system |
| Approval decision referencing content | Proof the system recorded a decision on a specific version |
| Verified provider confirmation | Proof of effect per corresponding protocol and source |
| Log lines from a controlled runtime | Data needing re-evaluation under that compromise model |

Audit should retain initiator, executor, object, version, decision source, logical operation, and outcome. Critical data must be protected from tampering or deletion by the very actor being constrained.

An independent store can increase protection of received history. It does not guarantee a compromised producer emitted every event or reported truthful content. Know which sources can independently observe changes and which gaps remain.

Do not log raw credentials for investigation. Session identifiers or appropriate references can be stored per policy, with corresponding read controls and retention periods.

When investigating, separate three conclusions: which account the system recognized, which effect has evidence of occurring, and who actually controlled the account at that time. Do not assert the third conclusion solely from the first two data types.

## 11. Testing with valid accounts exhibiting adversarial behavior

A test suite for compromise assumptions should use valid identities in a test environment and vary behavior, rather than only sending malformed tokens.

| Assumption | Test behavior | Guarantee to observe |
| --- | --- | --- |
| Buyer session compromised | Call approval API directly with well-formed request | No unauthorized approval decision |
| Same valid session | Send extra self-declared `approvedBy` or `role` | Client metadata does not become an authoritative source |
| Organization A buyer | Swap object ID to organization B | Cannot read, edit, or receive out-of-scope results |
| Approved content | Alter effect-determining field then call payment | Detects approval no longer applies |
| Approver credential | Approve outside assignment or over limit | Broad role does not unlock all objects |
| Two accounts for one subject | Attempt to satisfy role-separation policy | Outcome matches policy's definition of independence |
| Service credential | Call action outside service's function | Rejected despite successful authentication |
| Delegated worker | Omit or alter initiator scope | Not promoted to a system operation |
| Deliberate retry | Use same key then change key for completed obligation | Creates no extra effects outside contract |
| Deliberate contention | Two operations contend for scarce remaining budget | Committed total and effects preserve invariant |
| Disabled actor | Re-access via API, consumer, and replay paths | Behavior matches published revocation boundaries |
| Pending job when permissions change | Run after change timestamp | Checks permissions or grant per policy |
| Unknown external effect | Timeout, cancel, then request again | Does not treat unknown as unexecuted |
| Attempt self-grant | Edit role, limit, or exception | Cannot bypass admin workflow and independent decisions |
| Runtime with infrastructure rights | Check ability to write data outside API in test environment | Accurately evaluate remaining protected boundaries, rather than inferring from API tests alone |

For every test, check both response and effects: state, approval record, amounts, returned data, provider call counts, and resource consumption. An HTTP error after an effect does not prove the request caused no harm.

State-machine testing can generate action sequences and verify invariants after each step or commit. For concurrency and transactions, an integration environment reproducing the corresponding storage mechanisms is required.

Capabilities outside the assumption should not be silently slipped into tests and then lead to false conclusions about guarantee scope. To consider a broader compromise level, add a separate assumption card and criteria.

## 12. Conclusions easily over-generalized

| Hasty conclusion | More accurate assessment |
| --- | --- |
| "Valid token means the action was intended by the user" | Token establishes right to use authentication proof, does not prove intent |
| "MFA is present so business limits are unnecessary" | Strong authentication and invariants protect different layers |
| "Two different accounts mean two independent decisions" | Must check whether independence policy refers to account, human, or accountable unit |
| "Internal services may skip guards" | Services still need capability, scope, and authority provenance |
| "Small single amount means small total damage" | Must consider count, time windows, and aggregate budget |
| "Idempotency exists so effects cannot repeat" | Must account for key switching, obligation IDs, and other execution paths |
| "Locking account stops all effects immediately" | Sessions, caches, grants, and jobs have distinct enforcement mechanisms |
| "Audit has username so we know who really acted" | Must distinguish recognized identity from who controlled the credential |
| "If runtime is compromised all design is useless" | Must determine which independent boundaries still hold limits |
| "System still blocks when all authority sources are simultaneously controlled" | Guarantees depend on components remaining trusted; state those limits clearly |

An actor holding all valid permissions for an effect may still decide to perform it maliciously. When the system lacks additional evidence or independent bounds, a permission check cannot be expected to infer true intent.

If multiple approvers are simultaneously compromised or colluding, guarantees built on their independence must be re-evaluated. Budgets, object limits, or downstream receiver controls may remain, yet that approval layer should no longer be claimed to retain its full protective strength.

## 13. Applying this to a sensitive feature

For price edits, approvals, data exports, or payments, proceed in order:

1. **Choose actor and compromise level:** session, credential, runtime, or admin privileges.
2. **List control capabilities:** parameters, ordering, retries, concurrency, secondary identities, or service call paths.
3. **Identify boundaries remaining trusted:** where prices, permissions, approval content, budgets, and evidence reside.
4. **Write surviving invariants:** which objects are bounded, which states must hold, and maximum impact.
5. **Look for authority expansion paths:** delegation, background tasks, role changes, policy edits, or secondary accounts.
6. **Design appropriate independent controls:** guards at resource owners, limits, confirmation contents, and separation-of-duties decisions.
7. **Define detection and revocation:** what is blocked, when it takes effect, and how existing work is handled.
8. **Test with valid identities:** prove invariants still hold under action sequences the compromising party can choose.

A concrete statement could be:

> When a buyer session is compromised while independent approvers and the business server remain trusted, the party controlling the session still cannot self-approve, reuse decisions for other content, operate outside the organization, or exceed aggregate budgets. Background tasks running on behalf of the buyer must preserve corresponding limits.

Compromised actor assumptions turn vague trust into a testable guarantee boundary. The system must uphold business rules even when a valid subject acts adversarially, while stating clearly which guarantees depend on which remaining independent authority sources.
