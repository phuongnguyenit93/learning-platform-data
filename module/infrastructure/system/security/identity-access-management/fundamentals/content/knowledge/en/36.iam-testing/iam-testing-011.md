# Provisioning Test

## 1. What Does Provisioning Testing Need to Prove?

**Provisioning** is the process of creating and maintaining accounts, attributes, groups, or permissions in target systems based on an authoritative source and policy. A **provisioning test** verifies that intended source changes translate into accurate target state within defined scope and timeframes.

For example, a new employee needs an account created in a work app with baseline groups. When they transfer departments, old permissions must be handled properly and new permissions granted per policy. When the source account is disabled, the target system must update access state per the lifecycle contract.

A success response from a connector is insufficient to prove provisioning completed. The request might only have been queued; the account might exist without groups; or admin state might have changed while access paths still honor old privileges.

Outcomes must therefore be checked at three levels:

```text
Desired state from source
  → actual state in target system
  → affected access behavior per contract
```

## 2. Distinguishing Provisioning from Login and Authorization

Provisioning, authentication, and permission evaluation are related but distinct.

| Function | Primary Verification Focus |
| --- | --- |
| Provisioning | Accounts, attributes, and permissions created or updated accurately at targets |
| Authentication | User or workload proves identity via applicable mechanism |
| Authorization | Which actions a subject may perform on specific resources |
| Session and token management | Existing access state continues or terminates per policy |

A user might authenticate via SSO successfully yet be denied by the app because their account has not been provisioned. Conversely, an existing target account does not mean the user should receive all business permissions.

When testing deprovisioning, never assume disabling an account immediately terminates all sessions or tokens in every app. Identify which state layers must change, by what mechanism, and within what deadline.

## 3. Identifying Authoritative Sources and Data Ownership

Before writing tests, clarify which source governs each field and what the provisioning system is allowed to modify.

| Component | Questions to Answer |
| --- | --- |
| Identity source | Which system determines user existence and active status? |
| Linking key | By which stable value are source and target accounts linked? |
| Attribute mapping | Which fields are transferred, transformed, cleared, or preserved? |
| Permissions and groups | Which permissions are provisioning-managed vs. owned elsewhere? |
| Tenant and target | Into which organization, namespace, and app must the account land? |
| Revocation | When are disable, permission removal, deletion, or other actions applied? |
| Latency | When must state appear and when must access behavior change? |

Emails or usernames can change, so never assume they are immutable linking keys. If an email is changed or reassigned, synchronization must never merge two different people into one account merely because display values match.

Linking keys need proper namespacing, such as identity source and tenant. Two sources sharing a local ID do not automatically represent the same subject.

A target attribute may be managed independently by the user or target app. Tests must confirm provisioning does not overwrite fields outside its ownership when the contract requires preserving them.

## 4. Preparing Fixtures and Test Target Systems

Use synthetic accounts, tenants, groups, and data within an authorized test scope. Connectors can cause real side effects, so fixtures need unique identifiers and cleanup mechanisms to avoid confusion with active data.

A fixture set might include:

| Fixture | Purpose |
| --- | --- |
| New subject without target account | Test creation |
| Subject with valid existing link | Test updates and re-runs |
| Two subjects with identical display names | Test collision prevention |
| Two tenants with matching local codes if schema permits | Test namespacing and routing |
| Subject with provisioning-managed permissions | Test adding and removing permissions |
| Account with fields outside connector ownership | Test data preservation |
| Previously disabled or provisioned account | Test lifecycle and reactivation per policy |

The connector's service account needs the exact permissions expected in operations. Always running tests with a global admin account can miss permission shortfalls or mask tenant isolation bugs.

Distinguish mocked mapping tests from integration tests against real targets. A mock returning success only proves code handles an assumed response, not that the target API creates the right account or supports the right fields.

## 5. Testing Account Creation and Attribute Mapping

A create scenario should verify from source event to target object:

1. Source holds the subject and defined desired state.
2. Policy selects the right target system and tenant.
3. Connector creates or resolves the matching account.
4. Initial attributes and permissions match approved mappings.
5. Source–target link is persisted for future updates.
6. Re-running the same request creates no unintended duplicate accounts.

Separate these mapping edge cases:

| Data | What to Confirm |
| --- | --- |
| Unicode and Vietnamese diacritics | Characters are not lost or mangled contrary to contract |
| Changed email or username | Updates the right already-linked account |
| Empty string, missing field, or `null` | Distinguishes preserve, clear value, and error per contract |
| Multi-valued groups or permissions | Resulting set has no missing, extra, or semantically duplicate entries |
| Unsupported target field | Clear error or bound handling, not false full-sync success |
| Invalid data | Never creates a half-valid account lacking reconciliation state |

Do not compare only JSON request vs. JSON response. Target systems may normalize or process asynchronously. Read back state via an authoritative target API or verification mechanism, then compare against defined semantics.

## 6. Testing Permission Updates and Job Role Changes

A department transfer can simultaneously add new permissions and remove old ones. Checking only that the new group appeared misses accumulated privilege creep.

For example, a subject moves from business group A to B. Policy dictates provisioning-managed rights must become `desiredManagedEntitlements`.

If `managedScope` is the set of permissions the connector is authorized to manage, compare:

```text
actualEntitlements ∩ managedScope
    = desiredManagedEntitlements
```

This comparison detects both missing and excess permissions within managed scope. Permissions outside `managedScope` must be preserved or handled per a separate contract; never wipe all unrelated permissions just to force target state to match source.

Also test:

- Removing a user from one group while keeping unrelated groups intact.
- Direct permissions vs. group-inherited permissions handled per model.
- Identical group names in two tenants never causing wrong-group assignment.
- A misconfigured mapping never granting privileged rights outside allowlists.
- Revoking a permission at source takes effect at target within committed deadlines.

When the target system has a policy layer or permission cache, test actual affected access behavior rather than only inspecting group lists in the admin UI.

## 7. Testing Disable, Revocation, and Deletion

Deprovisioning can span multiple actions with distinct semantics:

| Action | Semantics to Verify |
| --- | --- |
| Disable account | Access paths restricted per application policy |
| Remove group or entitlement | Specific permission no longer granted per model |
| Revoke related sessions or tokens | Existing access state changes per contract |
| Delete account | Object handled per lifecycle and defined constraints |
| Unlink source–target | Subsequent syncs do not mislink accounts |

Do not equate "removed from one group" with "has no remaining access." The account might hold direct grants or membership in another group.

Scenarios should capture prior state, lifecycle-ending event, and per-target results. Check new logins, protected actions, and renewal or reuse of old sessions if policy mandates it.

Deletion must be tested with appropriate synthetic data within scope. Never delete an active operational account just to prove the connector works. Records required to be retained by system lifecycle rules must also have explicit expected outcomes rather than assuming all traces vanish.

If a subject is reactivated or rejoins the organization, test account re-linking and fresh permission calculation. Never assume restoring all old permissions is correct; rights must reflect current state and policy.

## 8. Idempotency, Retries, and Lost Responses

A connector might send a create request, the target creates the account, yet the response is lost. If a retry creates a second account, final state is corrupt even though each individual request was validly processed.

Scenarios to verify:

| Scenario | Result to Confirm |
| --- | --- |
| Same event redelivered | Creates no unintended duplicate accounts or rights |
| Target succeeded but response lost | Reconciles and locates the exact created object |
| Connector crashes after target write, before saving link | Restarting neither mislinks nor duplicates |
| Two workers process the same subject | Links and target objects preserve uniqueness invariants |
| Retry after transient error | Retries only within designed scope and attempt limits |

Idempotency is a property of the whole stateful workflow, not merely resending the same body. Identify stable reconciliation keys or mechanisms and the duplicate-prevention limits supported by the target.

Do not assume every error is retryable. Invalid data, missing connector permissions, and nonexistent targets must be classified differently from transient network errors. Infinite retry loops mask config bugs and cause overload.

For rate limits or dependency failures, test backoff intervals, attempt caps, and resumption after target recovery. While waiting, job state must never be marked successfully applied.

## 9. Out-of-Order Events and Versioned Lifecycles

An asynchronous pipeline can deliver older updates after newer ones. For instance, a department-transfer event arrives after the account was disabled. Treating it as latest state could restore privileges that are no longer valid.

A sequential ordering test might cover:

```text
Source creates subject at version v1
Source updates permissions at version v2
Source disables subject at version v3

System processes v1, v3, then receives v2 again

Expectation: final state still reflects v3,
not reactivated or re-granted old rights by v2.
```

Version labels are illustrative. Implementations need authoritative ordering or state-reconciliation mechanisms per object and namespace. Never trust an arbitrary client-declared message timestamp alone to decide the latest event.

Also test deleting and recreating an account with the same name. Object IDs or generations must prevent stale events from affecting the new account.

If the system retains tombstone state for terminated objects, retention must align with data policies. The technical goal is preventing replay from resurrecting privileges, not storing every deleted profile forever.

## 10. Multi-Target, Partial Failures, and Reconciliation

A subject may need provisioning across multiple apps. Success at target A does not prove target B finished.

```mermaid
flowchart LR
    S[Identity source] --> P[Desired state policy]
    P --> A[App A connector]
    P --> B[App B connector]
    A --> TA[Actual state A]
    B --> TB[Actual state B]
    TA --> R[Per-target reconciliation]
    TB --> R
```

Partial-failure testing must verify per-target state, targeted retries on failed targets, and aggregate reporting. If compensation or rollback exists, test its exact triggers; never assume every provisioning workflow has atomic distributed transactions across apps.

**Reconciliation** compares actual state against desired state within managed scope. Tests should inject controlled drift—such as a missing connector-managed group—and confirm the system detects and handles it per policy.

Distinguish valid out-of-band changes from drift requiring correction. If a target admin owns a specific field, reconciliation must not overwrite it simply because the source lacks it.

Reconciliation must catch excess permissions, not only missing accounts or permissions. Paginated list queries, tenant filtering, and unlinked target accounts must also be included in test scope.

## 11. Testing Convergence Time with Clear Milestones

Provisioning rarely finishes instantaneously upon source changes. Define deadlines for each outcome level:

| Milestone | Meaning |
| --- | --- |
| `t_source` | Source change takes effect per contract |
| `t_accepted` | Pipeline accepted the work |
| `t_target` | Target state confirmed applied |
| `t_access` | Access behavior reflects the change when verification is required |

If measuring source-to-target convergence, measure `t_target - t_source`, not merely connector HTTP latency. If access revocation carries a separate SLA, verify `t_access` against the policy-defined deadline.

Tests should poll meaningful conditions up to a bounded deadline rather than sleeping a fixed interval and assuming completion. Upon timeout, report clearly whether work is queued, connector failed, or target has not reflected data.

Never inflate test timeouts merely to hide SLA misses. Conversely, timeouts shorter than contract SLAs cause false failures and reduce suite value.

## 12. Layering Tests and Recording Safe Evidence

Layer by responsibility:

| Layer | Appropriate Focus |
| --- | --- |
| Unit | Mapping, target selection, desired-permission calculation, error classification |
| Connector contract or integration | Request/response, service account permissions, target API limits |
| Stateful integration | Source–target linking, retries, event ordering, and reconciliation |
| End-to-end | Lifecycle from source to access behavior at target application |

Reports should record subject fixture, source, tenant, target, change type, policy version, desired state, actual state, and relevant timestamps. Correlation IDs connect events without logging full account records.

Never log temporary passwords, connector keys, API tokens, workload secrets, or complete profiles in test artifacts. When workload provisioning issues credentials, verify secret distribution and handling via separate controlled checks rather than printing secrets to prove creation.

After running in test environments, clean up synthetic resources using scoped, verified cleanup mechanisms. A suite leaving active accounts or unintended privileges creates drift that must be managed.

## 13. Misleading Conclusions

| Conclusion | Why It Is Insufficient |
| --- | --- |
| Connector returned success so account is ready | Request may only be queued or state incomplete |
| Account exists so mapping is right | Attributes, tenant, linking, or permissions may be wrong |
| New group appeared so transfer is complete | Old permissions might still remain |
| Re-run threw no error so it is idempotent | Duplicate objects or wrong links may have formed |
| Disabling account ends all sessions instantly | Actual revocation mechanisms and scope must be checked |
| Account creation sync works so deprovisioning does too | Revocation, deletion, and out-of-order events carry distinct risks |
| Mock target succeeded so integration is proven | Real target behavior has not been tested |

A provisioning test is valuable when it reconciles desired state with actual state per subject, tenant, and target, then verifies corresponding access effects. Retries, partial failures, and lifecycle termination must be tested alongside account creation happy paths.
