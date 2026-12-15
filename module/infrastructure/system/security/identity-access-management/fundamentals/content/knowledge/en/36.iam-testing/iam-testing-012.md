# Deprovisioning Test: Verifying End-to-End Access Revocation

## 1. Processing a Request Does Not Mean Access Was Revoked

Deprovisioning is the process of terminating or reducing access when an account, relationship, or privilege is no longer needed. It can include disabling accounts, removing permissions, ending sessions, revoking credentials, and handling links with target systems.

A deprovisioning test verifies that this process produces accurate access outcomes within defined scope and timeframes.

Running example: An Binh disables an employee in the identity management source. The connector reports success and the directory shows the account inactive. However, a previously established contract-portal session can still export data.

In that situation, checking an account flag is insufficient. You need to know how long sessions remain accepted, which tokens stay valid, and which enforcement points have applied the change.

This lesson covers designing test suites for these questions. Illustrative scenarios and data are not live revocation operations against real accounts.

## 2. Clearly Defining the Type of Revocation Under Test

Not every deprovisioning request means deleting the entire account.

| Scenario | Scope to Define |
| --- | --- |
| Employee leaves organization | Which accounts, permissions, and credentials must end? |
| Employee changes teams | Which old rights must be removed and which remain valid? |
| Contractor contract expires | Effective timestamp and affected systems |
| User leaves one tenant | Revoke only that tenant or the whole account? |
| Temporary role expires | Privileged rights and related sessions or capabilities |
| App stops using an account | Target account, links, and data handling |
| Workload reaches end of life | Machine identity, credentials, and workload permissions |

Tests must prove exact scoping, including not revoking outside intended bounds. Someone leaving tenant A while holding a valid relationship in tenant B should not necessarily lose all rights in B.

Also distinguish terminating access from deleting data. Audit records or files may follow separate retention lifecycles, but retaining data must never let the subject retain access outside revoked scope.

If scope or deadlines are unclear, clarify requirements before setting expectations. Never treat current connector behavior as the default definition of correctness.

## 3. Mapping from Source of Change to Enforcement Points

An illustrative flow:

~~~mermaid
flowchart TD
    A[Authoritative source records change] --> B[Lifecycle orchestration]
    B --> C[Disable account or remove rights]
    B --> D[Connector to target apps]
    B --> E[Handle credentials and sessions per design]
    C --> F[Attributes and permission caches]
    D --> G[State at target system]
    E --> H[Token and session acceptance points]
    F --> I[Actual access requests]
    G --> I
    H --> I
    I --> J[Reconcile outcome and deadlines]
~~~

Not every system has all these branches. Suites must follow the actual architecture and mark out-of-scope branches explicitly.

For each branch, identify source of truth, operation owner, and verification evidence:

| Layer | Evidence Potentially Needed |
| --- | --- |
| Lifecycle source | Event or state with explicit effective timestamp |
| Orchestration | Request accepted and list of targets to process |
| Connector | Execution outcome and errors per system |
| Target system | Account, membership, or permission state |
| Sessions and credentials | Validity state per corresponding mechanism |
| Application | Real requests no longer execute in revoked scope |

An emitted event does not prove it was applied. A successful request to a target system does not prove every access path for the subject is blocked.

## 4. Preparing Meaningful Accounts and Initial State

A revocation case is worthless if the test account already lacked access before starting.

Prepare synthetic accounts with known rights and access paths, such as:

- A directly granted permission.
- A permission derived from membership.
- An active application session.
- Valid test access tokens or credentials.
- A target system with a provisioned account.
- A pending task if the flow must cover it.

Not every case needs all states above. Select per test goal, while verifying preconditions.

For instance, before testing revocation of contract-read rights, prove the account can read the matching synthetic contract. Afterward, test the exact same action and resource type.

Keep a still-valid control subject to distinguish blocking the right person from an application-wide outage.

Test data should use stable identifiers and clear tenant scope. Never rely solely on a shared email as the matching key if it can change or exist across sources.

Never use operator admin accounts as deprovisioning subjects. Cases must remain within controlled test environments and scopes.

## 5. Setting End-to-End Criteria and Timestamps

A requirement might be stated as:

~~~text
Past the defined effective timestamp,
within each access path's revocation deadline:

    subject cannot establish new access in revoked scope
    existing access state is handled per policy
    target systems reach desired state
    unrelated data or rights are untouched out of scope
    outcomes remain reconcilable
~~~

Distinguish these timestamps:

| Milestone | Example Meaning |
| --- | --- |
| Source change recorded | Source confirms relationship must end |
| Business effective timestamp | When rights must start ending per requirement |
| Event accepted | Orchestrator receives notification |
| Applied at target | Target persists updated state |
| Access blocked observed | Test observes enforcement point denying action |

If events arrive late, measuring only from connector acceptance hides upstream delay. Pick measurement anchors aligned with real requirements.

Observed latency for a path can be calculated as:

~~~text
Observed latency
    = first timestamp observing expected access outcome
      - defined measurement start timestamp
~~~

When polling, observation time is not the exact instant state transitioned. Reports should state polling intervals and this precision limit.

Never average target timings and call the whole process passing. One critical target still granting access can fail end-to-end requirements even if all other targets processed rapidly.

## 6. Testing Disable, Permission Removal, and Deletion Semantics

When integrating SCIM, do not infer full semantics of every state solely from attribute names. RFC 7643 describes `active` as an administrative status whose exact semantics are service-provider-defined. Cross-check target docs and actual access behavior. [RFC 7643, User resource](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1)

For SCIM delete operations, RFC 7644 permits providers not to permanently purge physical data, provided deleted resources are handled per protocol access rules. That outcome alone does not prove every data copy was erased. [RFC 7644, Deleting Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.6)

Separate cases for:

| Operation | Additional Checks Needed |
| --- | --- |
| Disable account | Which logins and access paths are blocked |
| Remove membership | Whether derived permissions update accurately |
| Remove direct permission | Whether access still arrives via another grant path |
| Revoke temporary role | Where privileged capabilities remain active |
| Delete target account | Read, search, and link behavior per target semantics |
| Retain profile while blocking access | Retained profile does not keep granting access |

If rights come from multiple paths, deleting one record does not prove effective access is gone. Tests must know the exact post-change permission set.

Conversely, when removing a single specific permission, never treat all user permissions vanishing as a better outcome.

## 7. Testing New Logins and Alternate Entry Paths

After changes, test all in-scope login or session-creation paths, not just one screen.

These may include:

- Direct application login.
- SSO login.
- Federated flows from external providers.
- Web clients and other clients if contracts differ.
- Factor recovery or reset flows.
- Local accounts remaining alongside linked accounts.

Someone blocked at the IdP who still holds an active local account in a target app might still log in via that alternate path.

Equally, never treat a login failing due to a mistyped test password as proof deprovisioning took effect. Confirm root cause via state and appropriate evidence.

Checks should traverse real UIs or APIs matching real usage. An admin status endpoint might not reflect decisions enforced at resource endpoints.

If policy grants a limited post-termination access exception, test that exact exception: right action, data, timeframe, and subject. Never treat an exception as blanket access.

## 8. Testing Existing Sessions, Access Tokens, and Refresh Tokens

This category is easily missed when testing only new logins.

| State Type | Test Question |
| --- | --- |
| Existing web session | Are subsequent requests still accepted? |
| Issued access tokens | At what milestone do resource points reflect revocation? |
| Refresh tokens | Can they still obtain fresh access rights? |
| Target app sessions | Does the target handle lifecycle changes? |
| Long-lived connections | Are there re-evaluation or termination milestones? |
| Decision caches | Are stale rights used past designed lifetimes? |

Token revocation may require propagating state to verification points. RFC 7009 notes invalidation propagation delays in real deployments. Tests must therefore observe relevant usage points and check against timing requirements. [RFC 7009, Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1)

Never infer that browser logout revoked every token. Likewise, blocking new token issuance does not automatically prove already-issued tokens are rejected.

Test suites should prepare tokens with enough remaining lifetime to test revocation timing. If a token expires naturally before checks run, rejection fails to prove deprovisioning worked.

For each mechanism, clarify what revocation the system promises. Never assert instant invalidation if the current architecture verifies purely local evidence without an update channel; if business needs faster revocation, surface that as a design gap.

## 9. Testing Permissions, Caches, and Distributed Targets

An updated identity source does not prove every enforcement point has updated.

Test paths representing:

- Direct permissions and group-derived permissions.
- Tenant- or resource-scoped roles.
- Privileged rights or temporary access.
- Attribute caches and decision caches.
- Replicas or regions serving other traffic.
- Target apps maintaining separate state.

Testing only one instance can miss another instance holding stale cache. Reading only the primary store can miss replicas serving the application.

Suites must pinpoint observation targets: which app, region, and version received each request. Lumping everything under "cannot access" complicates debugging when one target retains rights.

Denial outcomes must also be interpreted accurately. Timeouts or server errors do not equal enforced access denial. Distinguish "properly blocked" from "unverifiable due to dependency error."

Before and after observations must match scope. Never test contract A before change and then check contract B—which lacked rights anyway—after change.

## 10. Retries, Duplicate Events, and Out-of-Order Changes

Lifecycle pipelines are typically asynchronous. Events may be redelivered, delayed, or arrive out of expected order.

Critical cases:

| Scenario | Design Expectation to Verify |
| --- | --- |
| Same termination event reprocessed | Produces no unintended side effects |
| Connector applied change but response lost | Retry does not corrupt target state |
| One target succeeds, another fails | Does not report full completion |
| Stale update arrives after termination | Does not restore rights contrary to desired state |
| Old permission-grant job keeps running | Does not re-grant ended rights |
| Orchestrator restarts | Progress and necessary state are preserved |
| Full reconciliation runs after revocation | Does not recreate accounts or memberships outside policy |

For example, a queued membership update might arrive after a termination event. Tests must verify the system's ordering and desired-state resolution mechanisms.

Do not assume every protocol automatically solves business ordering. Data versions, conditional updates, or reconciliation logic must be tested within responsible boundaries.

A passing retry case means more than no HTTP error. Confirm accurate final state, untouched unrelated accounts, and reconcilable processing history.

Never auto-restore successfully revoked permissions simply because another target temporarily failed. Partial-failure behavior must be explicitly governed by access-protection requirements.

## 11. Jobs, Delegations, Personal Credentials, and Related Workloads

Deprovisioning can impact capabilities absent from the user profile page.

Examples:

- User-initiated data export jobs.
- Delegated authorizations to other apps.
- Personal API keys.
- Privileged sessions or credentials.
- Connection credentials stored in tools.
- Resources or workloads where the user is administrative owner.

Determine beforehand what must be terminated versus what must transfer ownership.

A shared business workload need not shut down when its human owner leaves. It may require ownership transfer and scoped handling of associated credentials.

Conversely, a personal API key must not keep full access simply because it bypasses login screens.

For queued or running jobs, check policy on permission evaluation timing. If re-checking before execution is required, test revocation occurring between job creation and execution.

For operations already underway, test business-appropriate processing boundaries. Never promise every permission change instantaneously cancels all in-flight transactions.

## 12. Resources, Data, and Rejoining the Organization

Revoking access must not destroy business data outside defined scope.

Cases to consider:

| Item | What to Check |
| --- | --- |
| User-created resources | Remain manageable by accountable subjects |
| Ownership | Transferred to right person or group per process |
| Audit records | Actions remain traceable to the right subject |
| Retained profiles | Do not inadvertently allow continued access |
| Reused aliases or identifiers | Never attach old rights to a different person |
| Returning employees | Receive rights strictly per current approval and state |

If someone returns, never assume restoring all prior memberships and privileges is right. Test suites need cases covering reactivation or fresh-grant policies.

An email address reassigned to a new hire is also no reason to link the new hire to all resources and rights of the former employee.

When cleaning up test data, distinguish environment cleanup from deprovisioning flow behavior. Never manually delete all accounts at test end and claim that proves the system revokes automatically.

## 13. Designing Repeatable and Observable Tests

Combine test layers:

- Unit tests for state transitions and ordering rules.
- Integration tests for connectors and target systems.
- Contract tests for requests, responses, and errors.
- End-to-end tests from source changes to access requests.
- Partial-failure, retry, and concurrency tests.
- Reconciliation or recovery tests after interruption.

A mock connector returning success only proves orchestration within test scope. It does not prove the target invalidated sessions or permissions.

For convergence processes, use time-bounded condition checks. Never sleep a fixed duration and assume everything finished.

Illustrative pseudocode:

~~~text
verify synthetic subject currently holds rights under test
prepare test sessions and credentials to cover

record start timestamp per criteria
trigger lifecycle change via source path under test

within each target's time bound:
    observe state and test representative action
    record outcome per target
    stop observing target once defined condition is met

if any target times out, errors, or remains unverified:
    do not mark overall case passing

verify out-of-scope subjects and rights remain intact
~~~

Observations must be granular enough to show which target lagged or failed. Polling returning empty results because the test account lacks admin read rights must also be distinguished from the target having deleted the account.

## 14. An Illustrative End-to-End Case

~~~yaml
testId: DEPROVISION-E2E-01
scope: Terminate access of synthetic account in test tenant
preconditions:
  - Account is active and can access synthetic resource
  - Valid web session and test API credential exist
  - Target systems to process are identified
trigger:
  - Authoritative source records access-termination change
expected:
  - New logins blocked per defined milestone
  - Existing sessions and credentials handled within respective deadlines
  - Target permissions reach desired state
  - No stale jobs re-grant permissions
  - Control account retains valid access
evidence:
  - Lifecycle event reference
  - Per-target connector outcomes
  - Redacted state and access outcomes
  - Timestamps and observation limits
~~~

Specific deadlines must be filled from system requirements. The template imposes no universal number across all apps.

At An Binh, tests caught that new logins were blocked while a target-app session could still export reports past the required deadline. The case was not marked passing merely because other targets finished.

The team identified the session path had missed the change and added appropriate handling. Afterward, regression cases verified both old sessions and pre-created export jobs could not continue outside policy.

That is the difference between verifying an admin action and verifying resource-protection outcomes.

## 15. Evidence, Test Data, and Completion Criteria

Reports should document:

| Item | Purpose |
| --- | --- |
| Deployment and policy version | Know which system state results belong to |
| Subject, tenant, and permission scope | Avoid generalizing beyond the test case |
| Prepared access paths | Confirm baseline was genuinely meaningful |
| Effective timestamps and deadlines | Evaluate against timing criteria |
| Per-target outcomes | Identify partial failures |
| Actual access outcomes | Prove enforcement at execution points |
| Exceptions and unverified gaps | Never turn missing proof into a pass |
| Out-of-scope data or rights | Check for unintended side effects |

Never store passwords, tokens, API keys, or sensitive resource content in CI logs as proof. Use references, states, and minimal synthetic data.

Test accounts, credentials, and generated data need isolated scope for safe cleanup. Never use broad cleanup rules that could touch real accounts.

A passing deprovisioning suite must prove ended rights are enforced across critical paths within defined scope and deadlines. Simultaneously, it must catch lagging targets, state that could re-grant rights, and side effects on out-of-scope resources.
