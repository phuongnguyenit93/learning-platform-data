# Trade-offs Between Authorization and Usability

## Learning objectives

After this lesson, you can:

1. Explain why **separation of duties** (*SoD*) and **least privilege** reduce mistakes, privilege abuse, and fraud, yet can increase user steps or waiting time.
2. Distinguish role-based privilege limits from the constraint **never self-approve an action you proposed yourself**; identify conflicting permission combinations.
3. Select control levels commensurate with risk, asset value, and operability instead of enforcing every approval requirement on every action.
4. Design two-person approval flows, scoped permissions, *just-in-time* (*JIT*) privileges, and controlled emergency access to reduce usage friction while preserving security invariants.
5. Measure experience impact and control effectiveness, build test suites, and document trade-offs in architectural decisions prior to deployment.

## 1. Why can security and usability conflict?

Suppose an enterprise must disburse reimbursements to vendors. If one employee can **create a vendor, change the bank account, issue a transfer order, and self-approve**, work moves fast, yet a compromised account or malicious insider can inflict heavy damage.

The enterprise therefore divides steps: a proposer creates the request, an independent approver reviews and accepts it, and the payment system executes only eligible requests. This design prevents one principal from completing an entire risky action chain alone, yet introduces operational questions:

- How is a request handled when the approver is offline?
- Must every small payment wait for two people?
- Will forcing users to re-authenticate or enter extra codes repeatedly drive them to work outside the system?
- Does a small team have enough staff to separate roles?
- When a service must be restored urgently, who may act and who checks afterward?

This is the **trade-off between protection and practical usability**: step counts, completion time, clarity, resilience when approvers are absent, and the risk of users seeking workarounds around the process.

The design goal is not maximizing the number of approval gates. The goal is **stopping the right dangerous action chains** with only the necessary steps, clear rationale, and verifiable controls.

## 2. Distinguishing core concepts

| Concept | Core question | Example | Impact on usability |
|---|---|---|---|
| **Least privilege** | What does the principal strictly need to do? | Support agent views payment status without editing bank accounts. | Reduces visible buttons/features; occasionally requires requesting extra access. |
| **Separation of duties (SoD)** | Which steps cannot be completed by the same principal? | Request creator cannot self-approve that request. | Adds people, steps, and coordination latency. |
| **Strong authentication** | Is there enough proof of who is acting? | MFA or step-up auth before approving sensitive transactions. | Adds interaction; can be triggered dynamically by risk. |
| **Independent approval** | Does the second person perform a substantive check? | Approver inspects target, amount, and exact diff to approve. | Adds reading/review time; reduces blind approvals. |
| **Just-in-time (JIT) access** | Must privileges exist continuously? | Production config-edit access granted for a time-bound maintenance window. | Adds an access-request step while avoiding standing broad rights. |
| **Audit** | Can we verify who did what, when, and on what basis? | Log proposer, approver, request version, and outcome. | Needs reliable recording; minimize duplicate manual entry. |

**SoD differs from pure RBAC.** A system with `requester` and `approver` roles does not enforce SoD if one person holds both roles and can self-approve. Conversely, one person can hold both roles across different contexts safely if the system enforces constraints per individual transaction.

### Static SoD vs. dynamic SoD

**Static Separation of Duties (SSoD)** places constraints at **role assignment** time. For example, an account cannot simultaneously hold `payment_creator` and `payment_approver`. This is straightforward to check and audit, yet inflexible for small teams or cross-functional staff.

**Dynamic Separation of Duties (DSoD)** lets one person hold multiple roles while restricting **combining roles/actions within the same session or transaction**. For instance, someone can create request A and approve a colleague's request B, yet never approve a request they created themselves. Dynamic controls are more flexible, though they require the backend to store author identity, resource context, and state, and check consistently across all paths.

| Criterion | Static SoD | Dynamic SoD |
|---|---|---|
| Enforcement unit | Role combinations assigned to an identity | Specific action, transaction, session, or resource |
| Strength | Simple rules; prevents conflicting permission sets at assignment time | Fits multi-hat teams; fewer distinct roles and avoids blocking valid work |
| Limitation | Easily causes lack of backups; role and account proliferation | Requires tracking context and blocking bypasses, races, and fake delegations |
| Example | Never assign vendor-create and payment-approve together | Request creator cannot approve that same request |

There is no single default answer for every feature. Start from **action chains capable of causing harm**, not merely job titles.

## 3. Identifying dangerous permission combinations (*toxic combinations*)

Individual permissions may appear reasonable, yet combining them creates an abuse path.

| Workflow | Concerning combination | Potential impact | Where to separate |
|---|---|---|---|
| Vendor management | Create vendor + edit payout bank account + approve payment | Divert funds to a fraudulent account | Separate bank-detail editing from payment approval; add verification on account changes |
| Software deployment | Edit code + self-approve PR + deploy to production + disable alerts | Push harmful changes with no independent review | Peer review; risk-based deploy approval; protect alert-editing permissions |
| Identity management | Grant admin rights + self-approve + delete audits | Create elevated rights then cover tracks | Independent approval, protected audits, and scoped policy-change rights |
| Key management | Create/export keys + self-grant usage + clear logs | Undetected key exposure or misuse | Separate key controls, bound operations, and monitor |
| Customer data | Bulk data export + alter sharing policy + issue public URLs | Large-scale data leakage | Scoped export rights, content review, separate sharing policies |

These rows are risk-analysis scenarios, not a mandate that two people are always required. Some functions should be disallowed outright, some need multi-level approval, while low-risk actions can be automated under pre-approved policies.

### Evaluating permission chains from an attacker's perspective

Suppose an `operator` account is compromised. Ask: "Given **all current permissions**, what path from start to harmful consequence can that account take without passing an independent check?" This must cover APIs, admin consoles, CI/CD pipelines, secret stores, databases, queues, data replicas, and policy-modification mechanisms.

**Trust boundaries** can lie between proposer and approver, workflow service and execution system, or operations and audit-protection infrastructure. Never treat an approval UI screen as an independent layer if the proposer can edit the database to mark `approved` or modify pipeline code to skip checks.

## 4. Risk-tier analysis to choose proportional friction

Operations do not carry equal risk. To avoid cumbersome processes, classify by **impact**, **recoverability**, **data scope**, **abuse likelihood**, and **required response time**.

| Scenario | Characteristics | Control pattern to consider |
|---|---|---|
| View routine dashboard | Read-only granted data; bounded impact | Self-service after authn and authz; no second person needed |
| Edit draft order description | Reversible; narrow scope | Object-level permissions, confirmation, logging; approval often unnecessary |
| Change payout account details | Can cause financial loss; must verify destination | Additional verification, change notifications, independent approval if risk demands |
| Bulk export personal data | Hard to recall once downloaded; wide scope | Scope limits, risk-based approval, URL expiration, mandatory audit |
| Grant system-wide admin rights | Broad privileges affecting many components | JIT, strong auth, dual control when needed, TTL, and monitoring |
| Emergency incident recovery | Delay causes outages, yet emergency rights are risky | Scoped break-glass path, immediate logging, independent post-hoc review |

Criteria should align with an **organizational risk model**, rather than arbitrary monetary thresholds or approval counts. Approval tiers must reflect sanctioned policy and be tested against thresholds.

### Design decision matrix

| Expected risk level | Control points | Ways to reduce friction |
|---|---|---|
| Low, easily reversible | Role/resource authorization, logging, sensible confirmation | Enable self-service, clear UI, avoid repetitive approvals |
| Medium, bounded impact | Step-up auth or conditional approval, scoped resources and time | Show exact diff, route to right approver, contextual notifications |
| High, hard to reverse | Independent propose–approve, immutable evidence, scoped execution, audit | Automate routine checks, surface only exceptions needing human review |
| Emergency | Situational temporary access, strong auth, alerts, post-hoc review | Short flow, time-bound, avoid permanent all-powerful accounts |

**Effective approvals must reduce concrete risk.** If approvers lack sufficient data, fail to understand impact, or blindly click "Approve", adding more approvals merely increases wait times.

## 5. Comparing three designs for one workflow

Business example: an employee proposes changing a vendor's payout bank account.

| Design | Experience | Security benefit | Risks / limitations |
|---|---|---|---|
| **A. One person does everything** | Fast completion, zero wait | Minimal extra controls | Compromised account or malicious insider can execute the whole chain |
| **B. Two approvers on all actions** | Many steps, wait times even for minor edits | Separates decision from creator; easy to explain | Bottlenecks when staff absent; rubber-stamping, users seek workarounds |
| **C. Risk- and transaction-based SoD** | Routine safe paths automated; sensitive edits require independent approval | Binds to exact transaction, eases bottlenecks with good policy and data | Higher logic and test complexity; must protect threshold/policy modification rights |

Option C is often preferable when risks can be classified reliably, yet **must not lower controls by trusting client-sent risk fields**. Thresholds, policies, and risk attributes must be evaluated/verified server-side, versioned, and protected against unauthorized updates.

## 6. Low-friction maker–checker flow that preserves independence

An approval workflow often uses **maker–checker**: one person drafts the proposal, another inspects and accepts. For sensitive changes:

```mermaid
flowchart TD
    A["Maker creates request"] --> B["Server authenticates, checks permissions and scope"]
    B --> C["Freeze payload/version, assess risk"]
    C --> D{"Independent approval required?"}
    D -- "No, policy permits" --> E["Executor re-verifies conditions"]
    D -- "Yes" --> F["Checker receives change summary"]
    F --> G{"Checker valid, differs from maker, permissions active?"}
    G -- "No" --> X["Reject / require eligible approver"]
    G -- "Yes" --> H["Record approval bound to payload and version"]
    H --> E
    E --> I{"Version and permissions still valid?"}
    I -- "No" --> X
    I -- "Yes" --> J["Execute atomically or via secure workflow"]
    J --> K["Audit outcome, notify"]
```

Good UX choices include:

- **A single proposal form**, capturing complete information upfront; pre-fill non-sensitive fields and validate errors before submission.
- **Before/after diff view** for the checker: which resource, exact changes, scope, impact, and evidence.
- **Contextual notifications**, taking approvers straight to the exact request and action rather than hunting across screens.
- **Smart routing to conflict-free authorized approvers** based on role, scope, availability, and delegation policies.
- **Reject with reason or request edits**, ensuring payload edits invalidate prior approvals.
- **Transparent status**: proposers see who/which group is pending, missing steps, deadlines, and rejection reasons.

These choices improve usability while preserving security boundaries. They never replace server-side rules deciding **who can do what on which request**.

### Workflow invariants

For a change request `request_id`:

1. **Maker cannot be checker:** `approver_principal_id != creator_principal_id` by trusted identity; watch out for one human using multiple accounts.
2. **Checker holds scoped permissions:** approval authority must cover the action type, org/tenant, and applicable limits.
3. **Approval binds to exact content:** only the payload and version the checker approved may execute; material edits require re-approval.
4. **Permissions remain valid at execution time:** handle revoked rights, expired approvals, and state changes per policy.
5. **No state skipping:** only requests meeting conditions transition to `APPROVED` and execute.
6. **Trusted audit:** log principal identities, actions, versions, timestamps, and outcomes, without logging unnecessary secrets or sensitive data.

**Never use a client-submitted `approved: true` field as proof of approval.** Decisions must be verified and stored by a trusted backend or workflow engine.

## 7. Illustrative backend authorization check

The Python snippet below illustrates **approval-eligibility checking**. Production systems must obtain `Principal` from an authenticated session and query `ChangeRequest` from a controlled data store, never accepting raw client objects.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Principal:
    principal_id: str
    tenant_id: str
    permissions: frozenset[str]
    authenticated: bool


@dataclass(frozen=True)
class ChangeRequest:
    request_id: str
    tenant_id: str
    creator_id: str
    status: str
    expires_at: datetime
    payload_version: int


def may_approve(
    actor: Principal,
    request: ChangeRequest,
    now: datetime,
) -> bool:
    if not actor.authenticated:
        return False
    if not actor.principal_id or actor.principal_id == request.creator_id:
        return False
    if actor.tenant_id != request.tenant_id:
        return False
    if "vendor:bank-change:approve" not in actor.permissions:
        return False
    if request.status != "PENDING" or now >= request.expires_at:
        return False
    return True
```

This snippet is only a **predicate** checking basic conditions; it does not update state or apply changes. It does not replace real-identity checks, HR-relationship checks, value/risk limits, step-up authentication, or concurrency controls.

Baseline test cases:

```python
from datetime import timedelta


def test_maker_cannot_approve_own_request():
    now = datetime.now(timezone.utc)
    maker = Principal(
        "alice", "tenant-a", frozenset({"vendor:bank-change:approve"}), True
    )
    request = ChangeRequest(
        "req-1", "tenant-a", "alice",
        "PENDING", now + timedelta(hours=1), 3
    )
    assert may_approve(maker, request, now) is False


def test_checker_must_match_tenant_and_permission():
    now = datetime.now(timezone.utc)
    request = ChangeRequest(
        "req-1", "tenant-a", "alice",
        "PENDING", now + timedelta(hours=1), 3
    )
    wrong_tenant = Principal(
        "bob", "tenant-b", frozenset({"vendor:bank-change:approve"}), True
    )
    no_permission = Principal("bob", "tenant-a", frozenset(), True)
    assert may_approve(wrong_tenant, request, now) is False
    assert may_approve(no_permission, request, now) is False


def test_valid_independent_checker():
    now = datetime.now(timezone.utc)
    checker = Principal(
        "bob", "tenant-a", frozenset({"vendor:bank-change:approve"}), True
    )
    request = ChangeRequest(
        "req-1", "tenant-a", "alice",
        "PENDING", now + timedelta(hours=1), 3
    )
    assert may_approve(checker, request, now) is True
```

### Critical parts that must be enforced at the transaction layer

In real systems, two checkers might click simultaneously or the maker might edit content right as the checker approves. Hence a standalone predicate function **is not enough**:

- When persisting approval, the backend must re-verify permissions, state, `payload_version`, and proposer from trusted data inside an **atomic transaction / conditional update**.
- Use locks or conditions like `WHERE status = 'PENDING' AND version = ...` to prevent concurrent requests from corrupting transitions.
- Approval must bind to exact content (version or digest); editing bank details, amounts, or scope post-approval must invalidate old approvals.
- Execution services must never trust queue messages containing `approved=true`; verify workflow-approved state/scope and handle retries and idempotency.
- When policy sources or approval stores are unavailable, **perform no sensitive side effects** per fail-secure principles.

### "Different account" does not always mean "different human"

If the same human holds both an employee account and an admin account, comparing two raw `principal_id` values may fail. Systems need an identity model identifying **independent individuals or principals** per policy, including delegated accounts. Separation of duties concerns **independence of decision authority**, not merely differing login strings.

## 8. Reducing friction via scoped privileges, JIT, and automation

### 8.1. Scoped authorization

Instead of a broad `admin` permission, split rights into actions like `vendor:view`, `vendor:edit-bank`, and `vendor:approve-bank-change`, bound to tenant and resource scope. Users see only actions they can actually perform, avoiding trial-and-error `403` errors.

However, splitting permissions too finely can trigger **role explosion**: too many groups and exceptions confuse both admins and users. Use understandable business roles as a foundation, combined with contextual attributes (ABAC) and centralized policies for fine-grained decisions.

### 8.2. Just-in-time (JIT) and short-lived permissions

An engineer occasionally needs to run rare production operations. Granting permanent admin rights removes friction yet raises risk if accounts are compromised. JIT grants scoped, time-bound access once approval conditions are satisfied.

A useful JIT design includes:

- Requester identity, justification, resource, needed permission, and duration.
- SoD conflict checks at **request, approval, and usage** stages.
- Automatic revocation or expiration; invalidate active tokens/sessions within platform capabilities.
- Auditing of permission grants and critical actions during that window.
- Self-service for low-risk requests, independent approval for high-impact requests.

JIT reduces standing privileges, yet **increases dependency on approval and provisioning systems**. Design failure behavior upfront: never fall back to granting broad permissions.

### 8.3. Automating routine condition checks

Systems can automatically validate schemas, data sources, permissions, impact tier, policies, and duplicates so checkers focus solely on critical judgment calls. Automation helps when:

- Rules are clear, tested, and owned.
- Automated decisions record policy versions and audit trails.
- Risk attributes come from trusted server-side sources.
- Exceptions are never silently approved when evaluation sources fail.

Auto-approving everything merely to cut wait times defeats SoD. If an operation requires **meaningful independent judgment**, a rule engine does not inherently replace that accountability.

### 8.4. Reducing repetitive authentication prompts

SSO, session-appropriate strong authentication, and **step-up authentication** triggered only for risky actions reduce constant re-logins. Still, define which events force fresh verification, validity windows, session bindings, and revocation. Cutting password prompts must not degrade into unprotected long-lived token reuse.

## 9. When staff is short, approvers are absent, or emergencies hit

SoD is hard when a team has two or three people, during off-hours on-call, or when services need immediate recovery. Design these scenarios upfront.

### 9.1. Approval delegation

Designate substitute approvers or on-call rotations with these rules:

- Delegates must hold approval rights for that transaction type and **never be the request creator**.
- Delegations are scoped and time-bound; they must not let a proposer self-approve via another account.
- Audit delegator, delegate, authority source, and timestamps.
- When a delegate's rights are revoked or delegation expires, pending requests reroute appropriately.

A single approver for an entire team can become a bottleneck or risky shared account. Prefer individual identities and an explicit pool of eligible approvers.

### 9.2. Separating duties by time or entity

If a team is too small for static role separation, consider **dynamic SoD**, periodic independent batch review for low-risk actions, or extra controls on sensitive changes. For example, an employee may create and approve requests for **others**, yet never approve their own; policy must still guard against collusion and circular delegation.

For irreversible damage, post-hoc review alone can be insufficient. When no independent approver can be found, define clear rules to **halt, escalate, or use emergency paths** rather than silently dropping controls.

### 9.3. Break-glass: controlled emergency access

A *break-glass* flow applies strictly during defined incidents where delay causes severe harm. Design requirements:

1. Strong authentication and recorded reason/incident ID; grant exact needed rights for a short duration.
2. Immediate alerts to authorized teams, with audits protected from improper edits/deletions.
3. Restrict actions and data exports; never use default admin passwords or untraceable shared accounts.
4. Auto-revoke upon expiration with **independent post-incident review**.
5. Test failure cases where provisioning or audit breaks; specify which operations must halt.

Post-hoc review supports accountability and abuse detection, yet does not undo damage already done. Break-glass is a **risk-managed exception**, not a routine way to turn every hard task into an approval-skipping path.

## 10. Focusing on usability: what to measure?

A solution may block unauthorized access yet leave staff waiting days or sharing accounts to "get things done fast". Measure both **security effectiveness** and **user impact**.

| Metric group | Example measures | Interpretation |
|---|---|---|
| **Speed** | Proposal-to-approval time, p50/p95, approver wait time | Unusual delays may reflect poor routing rather than necessary steps |
| **Task completion** | Completion, rejection, expiration, cancellation rates; resubmission counts | Pinpoints confusing workflows or overly broad policies |
| **Authentication friction** | Step-up frequency, auth errors, mid-flow session drops | Distinguish UX bugs from legitimate policy rejections |
| **Process compliance** | Blocked self-approvals, scope mismatches, expired JIT rights, exceptions | Measures whether controls work and whether workarounds occur |
| **Approval quality** | Rate checkers return requests for missing info; reverted changes | Reflects clarity and informed decision-making |
| **Incident readiness** | Emergency access grant time, revocation latency, on-time review rate | Shows whether controls fit operational reality |
| **Residual risk** | Detected toxic combinations, unnecessary long-lived rights, investigated abuse | Never infer "absolute safety" just because no incident was spotted |

**Set target thresholds based on organizational data and obligations**, rather than forcing one approval SLA across every workflow. Compare before/after changes and segment by risk tier: a sensitive request naturally warrants more time than routine tasks.

### Avoiding optimizing the wrong metric

Shrinking approval latency by adding an "Approve all" button boosts speed KPIs while destroying independent verification. Higher rejection rates do not automatically mean better security either; permissions might be misassigned or UIs confusing. Evaluate **quality, post-conditions, and audit trails** alongside speed.

When interviewing users, ask what feels hard, which step lacks context, and what drives them to use email, spreadsheets, or shared accounts outside the system. Those workarounds signal misaligned design.

## 11. Testing authorization design and user experience

### SoD test matrix

| ID | Scenario | Security expectation |
|---|---|---|
| S01 | Maker submits request and self-approves with same account | Rejected; change not executed |
| S02 | Maker signs into second account belonging to same individual to approve | Blocked when policy requires two distinct individuals; check identity mapping |
| S03 | Checker is a different person yet lacks rights or wrong tenant | Rejected; no valid approval recorded |
| S04 | Authorized checker accepts exact payload/version | Recorded with audit; executes strictly approved content |
| S05 | Maker edits beneficiary bank account after approval | Prior approval invalidated; new content must be re-approved |
| S06 | Two checkers click approve concurrently or client retries | No invalid state or double execution; atomic/idempotent updates |
| S07 | Checker's permissions are revoked before approval | Cannot use stale rights or cache to approve |
| S08 | Authorization check service / approval store times out | No auto-approve; observable error handling and controlled retries |
| S09 | Approver absent, request delegated to substitute | Substitute must match scope and differ from maker; delegation audited |
| S10 | JIT rights expire before operation completes | Stop using expired rights per policy; safe state handling |
| S11 | Break-glass triggered outside permitted incident conditions | Rejected; no self-elevated rights; anomaly detected |
| S12 | Execution system receives `approved=true` message without valid approval | Performs no side effect; verify backend source and state |

Do not check only HTTP `403` or exceptions. In the cases above, verify **zero unauthorized changes in databases, queues, resources, permissions, and audits**, especially for asynchronous or retried requests.

### Usability testing

Combine behavioral tests with representative users: a requester, a checker, an on-call operator, and a permission administrator. Check:

- Does the creator understand why approval is required and which step is pending?
- Does the approver get clear before/after context and blast radius to spot errors?
- Upon rejection, does the UI guide fixing and resubmitting without wiping valid fields?
- Do unauthorized users see how to request proper access instead of a cryptic error?
- If a session expires mid-flow, is draft data preserved safely without auto-granting rights?
- Can operators handle an absent approver while preserving independence constraints?

This evaluation catches UX flaws missed by permission unit tests, yet **smooth user flows do not prove backend authorization is correct**. Both types of evidence complement each other.

## 12. Practical scenario: production deployment

A small team builds an order service. Initially, every engineer could merge code, edit production configs, deploy, and disable alerts. When bugs hit, whoever was on call fixed them fast. However, if an engineer's account is compromised or a malicious commit is pushed, a single principal can ship code to production and impair detection.

The team wants SoD without stalling urgent hotfixes. Evaluate options:

| Option | Protection | Usability | Issues to address |
|---|---|---|---|
| A. Every engineer keeps standing admin rights | Weak against single-account abuse and broad privilege chains | Fast yet low accountability | Narrow permissions; strip audit/monitoring-disable rights from deployers |
| B. Every PR and deploy needs two approvers, no exceptions | Independent checkpoints exist | Bottlenecks even on low-risk changes | Classify risk; support checker backups and emergency process |
| C. Independent review for sensitive changes; scoped pipeline deploys; JIT for direct prod ops | Reduces risk along action chains | Routine tasks automated, controlled exceptions | Test bypass paths, protect policy/pipeline, audit and revoke access |

### Reference design for option C

1. **Code changes:** main branch enforces appropriate review; authors cannot self-approve changes requiring a checker.
2. **Pipeline:** deploy identity holds rights only for target environment/service; artifacts bind to commits and test checks.
3. **Sensitive config changes:** separate proposer and approver; checker sees config diff, impact, and rollback plan.
4. **Routine deploys:** automated via controlled workflow once risk criteria pass; do not hand standing admin rights to everyone releasing.
5. **Emergency incidents:** time-bound JIT or break-glass, strong auth, trails, alerts, and independent post-hoc review.
6. **Resilience:** validly assigned substitute approvers; if approval systems fail, high-risk actions do not auto-bypass.

### Analysis questions

- Can the person merging code also edit mandatory review policies or turn off audits? If so, duty separation may exist only on paper.
- Does the pipeline genuinely verify approved artifact provenance, or just accept an `approved=true` parameter?
- Does the checker see the real change, or just a title reading "release hotfix"?
- Who can enable break-glass, for how long, and who performs post-hoc review and revocation?
- Are wait times and friction points measured for normal deployments?

These questions pinpoint **sources of trust and decision authority** across users, CI/CD, and infrastructure, rather than treating each approval screen as an isolated security layer.

## 13. Capturing trade-offs in an Architecture Decision Record

Example concise decision record:

> **ADR-SEC-SoD-09 — Risk-Based Approval for Production Privilege Changes**
>
> **Context:** Configuration and deployment privileges are broadly granted; requiring two approvers for every task delays on-call response.
>
> **Security goal:** No single principal can propose, self-approve, and execute high-risk production privilege changes. Approvals must bind to content, scope, and version.
>
> **Options:** (A) Standing admin rights; (B) Two approvers on all operations; (C) Risk-tiered flows, JIT, and separated approval/execution rights.
>
> **Decision:** Select C; high-risk operations require an independent checker, while routine cases automate once conditions pass. All execution and provisioning paths enforce trusted backend policies.
>
> **Rationale:** Cuts dangerous privilege chains while keeping delivery velocity for low-risk edits.
>
> **Trade-offs:** Higher policy complexity, identity/expiration/audit management, and race-condition testing; classification-policy modification rights must be protected.
>
> **Residual risks:** Two-person collusion, identity spoofing, misclassified risk, and newly added execution paths. Requires detection, review, and policy updates.
>
> **Evidence:** Tests blocking self-approval, post-approval payload tampering, pipeline/worker permission checks, JIT revocation, timeout behavior, and p95 completion times per risk tier.
>
> **Owners/review:** Platform and security teams; review when adding roles, deploy flows, or new emergency needs.

A useful ADR states **which usability trade-offs were accepted for which risks** and **what evidence proves controls still work**. Later, if someone proposes removing an approval step, the team has objective grounds rather than guessing "the workflow feels slow".

## 14. Common design mistakes

| Mistake | Why is it dangerous or frustrating? | Fix |
|---|---|---|
| Grant two roles while allowing self-approval | Nominal SoD; lacks per-transaction constraints | Check creator and approver via trusted identities when saving approvals |
| Require two approvers on every action | Adds latency to low-risk tasks; drives workarounds | Classify risk and automate clearly verified low-risk conditions |
| Overly granular permissions without business model | Role explosion; users don't know what to request | Business roles, resource attributes, and unified policies |
| Delegate to shared accounts | Breaks individual traceability, can turn maker into checker | Individual identities, scoped delegation, and independence checks |
| Approve yet allow editing payload afterward | Checker did not review executed content | Bind approval to version/digest; edits force re-approval |
| Enforce permissions only in UI | APIs, workers, or pipelines can be called directly | Enforce policies in the backend and at side-effect points |
| Cache permissions without revocation | Revoked checker can still approve | Explicit TTL and invalidation rules; fail closed if unprovable |
| Unlimited emergency bypasses | Exceptions become permanent admin privileges | Time- and scope-bound break-glass, alerts, and post-hoc review |
| Measure only approval count | Misses pending bottlenecks, false blocks, or workarounds | Measure latency, failures, review quality, and invariant violations |

## 15. Pre-release review checklist

- [ ] Identified assets, dangerous action chains, and conflicting permission combinations.
- [ ] Clear distinction of which operations need static SoD, dynamic SoD, or resource-scoped least privilege.
- [ ] Proposers cannot self-approve risky transactions via the same or alternate accounts belonging to the same principal when independence is required.
- [ ] Checkers verified by identity, tenant, action, resource, and authority scope from trusted sources.
- [ ] Approvals bind to payload and version; post-approval content edits invalidate prior approvals.
- [ ] State storage and execution guarantee atomicity/idempotency, including under retries and concurrent requests.
- [ ] All paths across APIs, workers, pipelines, and admin consoles enforce equivalent controls.
- [ ] Risk-scoring policies, thresholds, and policy-edit rights protected; clients cannot self-label risk as low.
- [ ] Delegation, substitute checker, and break-glass flows are scoped, audited, and independently reviewed.
- [ ] JIT privileges have clear expirations, scopes, owners, and revocation mechanisms.
- [ ] When policy or approval systems are unavailable, sensitive actions do not self-authorize.
- [ ] UI displays meaningful diffs, pending steps, rejection reasons, and valid paths forward.
- [ ] Metrics cover p50/p95 approval latency, stalled requests, workarounds, and control effectiveness.
- [ ] Tests cover self-approval, scope errors, revoked rights, payload edits, concurrency, timeouts, and emergencies.
- [ ] Approved ADR or decision doc captures trade-offs, residual risks, metrics, and review dates.

**Key takeaway:** Separation of duties is strong when it **prevents one principal from completing a dangerous action chain** at exact trust boundaries. Usability is high when users understand their permissions and complete legitimate work without being stalled by gates adding no real protection. Good design blends least privilege, risk-proportional independent approval, temporary access, default deny when valid decisions are absent, and testing bypass paths before launch.
