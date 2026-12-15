# Full Sync, Changed Users Sync, and Scheduling

When using LDAP or Active Directory as a user source, Keycloak needs to see directory changes within timeframes aligned with login and authorization requirements. New accounts must be recognized, emails can change, employees transfer departments, and departing accounts must be handled per policy.

Full sync and changed users sync are two tools for maintaining federation data. They have different scopes and limitations. Proper scheduling requires understanding what data is copied, which changes are detected, and what mechanisms remain necessary to revoke access.

This lesson focuses on syncing users from directories into Keycloak, organizing schedules, and operating in centralized identity management systems. The content applies independently of the language or framework of applications using Keycloak.

## 1. What Problem Does Synchronization Solve?

Suppose LDAP is the authoritative source for employee accounts. Keycloak uses that information to provide centralized login for multiple applications.

When user import is enabled, Keycloak can keep a local record linked to the federation provider along with attributes permitted by mappers. This record lets Keycloak manage identities in the realm, while creating a need to refresh data when the directory changes.

Data access can occur at three points in time:

- **On demand:** Keycloak searches or imports a user during an operation such as login or user lookup.
- **By admin command:** an operator triggers a manual sync run.
- **On schedule:** the provider executes periodic sync per configuration.

Periodic sync reduces dependence on users logging in themselves to appear or be updated in Keycloak. It also establishes an observable, auditable process instead of waiting passively for access events.

However, an imported record does not mean Keycloak holds a password copy to authenticate independently of the directory. In standard LDAP password authentication setups, the directory still participates in credential verification. Never use full sync as a strategy to guarantee offline login when LDAP goes down.

## 2. Components That Determine Sync Results

Results do not depend solely on choosing full vs. changed sync. Each run combines multiple components:

```mermaid
flowchart LR
    A[DN Scope and Filters] --> Q[LDAP Query]
    B[Bind Account Permissions] --> Q
    C[Full or Changed Condition] --> Q
    Q --> R[Matched LDAP Objects]
    R --> M[Mappers and Stable Identifier]
    M --> K[Linked Records in Keycloak]
    K --> V[Cache and Consumed Data]
```

To explain why an account is missing, answer:

1. Is the account within the base DN and search scope?
2. Does it match the user search filter?
3. Can the bind account locate the object and read required attributes?
4. Does it satisfy the timestamp condition of changed sync?
5. Is the identifier attribute mapped properly?
6. Are there username, email, or other constraint conflicts in the realm?
7. Do mappers skip, read-only, transform, or restrict attributes?
8. Is the UI or application viewing stale data from cache or tokens?

Full sync cannot fix bugs in these layers. If an account is excluded by a filter or hidden by ACLs, running full sync repeatedly still will not make it appear.

## 3. What Is Full Sync?

**Full sync** queries the set of users within the provider's configured scope rather than selecting only objects with recent modification timestamps.

Within that scope, the provider can import unimported users and update linked records according to its configured mechanism, mappers, and edit mode.

"Full" must be understood accurately:

- Full relative to the current base DN, search scope, and filter.
- Includes only objects the bind identity is permitted to see.
- Ingests or processes only data covered by the provider and mappers.
- Does not mean copying every attribute, password, admin right, or the entire directory tree.

### 3.1. When Should Full Sync Be Used?

Typical situations include:

- Initializing the user population before opening a realm to service.
- Periodic reconciliation to reduce the risk of missed updates.
- Restoring consistency after a prolonged outage.
- Re-evaluating data after mapper or config changes affecting older records.
- Recovering after changed sync fails or when timestamp mechanisms are suspected of missing changes.

Not every config change is solved by full sync alone. Changing the stable identifier attribute, replacing the federation provider, or shifting user boundaries may require dedicated migration plans to preserve links and local data.

### 3.2. Costs of Full Sync

Costs can stem from:

- Reading many objects and attributes from LDAP.
- Extra mapper queries, especially when processing groups.
- Creating or updating records in the Keycloak database.
- Cache churn, resource contention, and increased logging.
- Network latency across regions or data centers.

Large user populations are typically read across multiple pages and processed in batches. This is not an atomic snapshot of the entire directory at a single instant. While running, the directory may continue changing.

Nor should you assume an entire full sync sits inside one all-or-nothing rollback transaction. Some users may update successfully before other records hit errors. Final reports and post-run checks are mandatory parts of operations.

## 4. What Is Changed Users Sync?

**Changed users sync** uses info from previous runs to restrict queries to objects considered newly created or modified since a timestamp checkpoint.

With LDAP, detection typically relies on timestamp attributes used by the directory and provider, such as object creation or modification times. Attribute names and query syntax must match the directory type, configuration, and actual version.

This can be illustrated as:

```text
T0: Sync checkpoint recorded
T1: User A changes email
T2: User B is created
T3: Changed sync runs

Query targets objects with relevant timestamps after T0.
A and B are candidate records processed if still within query scope.
```

This is a conceptual model. Do not deduce exact comparison operators, checkpoint save timing, or checkpoint update behavior on errors without checking the corresponding implementation.

### 4.1. Changed Sync Is Not a Full Event Stream

Changed sync must not be viewed as a CDC system with a durable log of every directory event. A timestamp query typically returns the current state of matching objects, not their full prior history.

If an account changes email three times between two runs, Keycloak may receive only the latest value. That suits state synchronization goals, but cannot replace directory audit logs.

Changed sync is also not an instant push mechanism. Time to visibility depends on schedule cadence, run duration, directory availability, and downstream data storage layers.

### 4.2. Benefits and Conditions for Use

Changed sync usually scans far less data than full sync when only a small fraction of users change per cycle. That benefit relies on the directory processing timestamp queries efficiently.

To use it meaningfully, confirm:

- Timestamp attributes exist and are readable or usable in required filters.
- Important changes actually update the queried timestamp.
- Sync checkpoints and system clocks are not misinterpreted.
- Returned results are not unexpectedly capped or truncated.
- Failed runs are detected with plans to recover missed records.

Do not manually edit the last-sync timestamp in the database as a routine operational trick. Improperly altering checkpoints can skip data or trigger unexpectedly massive query loads.

## 5. Comparing Full Sync and Changed Sync

| Aspect | Full Sync | Changed Sync |
|---|---|---|
| User selection | All users within query scope | Users matching change conditions since checkpoint |
| Primary purpose | Initialization and broad reconciliation | Frequent updates over a smaller candidate set |
| Typical volume | Larger on large directories | Smaller when change rate is low |
| Timestamp dependency | Does not use timestamps to restrict the whole set like changed sync | Depends on change detection mechanism |
| Handling mapper changes | Can re-scan old records to apply updated handling | May skip records unchanged in LDAP |
| Guarantee detecting deleted accounts | Should not assume that guarantee | Usually cannot see vanished objects via timestamp queries alone |
| Replaces session or token revocation | No | No |

The two modes complement each other. Changed sync handles short-term updates; full sync can act as periodic reconciliation. No single schedule ratio fits every directory.

## 6. Changes Easily Misunderstood or Missed

### 6.1. Deleting Users from the Directory

If an object is deleted, querying currently existing users with recent modification times may return nothing for that object.

Thus, do not infer that running changed sync automatically deletes corresponding records in Keycloak. Nor assume full sync compares two sets and deletes every record no longer appearing.

Behavior when an LDAP user ceases to exist depends on imported-user validation mechanisms, provider config, access paths, and version. Build dedicated lifecycle workflows if records must be disabled or handled within a fixed deadline.

### 6.2. Moving Users Out of Query Scope

An employee might move to another OU or stop matching the filter. To the current query, that account becomes invisible even though it still exists in the directory.

This differs from a normal update on an object still matching the filter. Test OU moves, staff type changes, and user filter changes separately.

### 6.3. Group Changes

In many LDAP models, adding a member modifies the **group object**. The user object's timestamp is not necessarily updated in the way changed users sync checks.

Therefore, do not use "zero changed users" to conclude groups and access rights are in sync.

Reading groups, importing groups, and updating memberships depend on the group mapper and its mode. Some data is read on access; some may need separate mapper sync actions. User sync schedules and group sync mechanisms must be designed and tested per actual configuration.

### 6.4. Changing Mappers Without LDAP Changing

Suppose department codes were previously unmapped. Today an administrator adds a mapper for that attribute, while LDAP data is old and did not just change.

Changed sync may skip older users because their timestamps did not change. Full sync is a tool to re-scan the user set, though you must still verify mapper rules, local values, and update modes to confirm intended outcomes.

### 6.5. Renames and Identifiers

Usernames and DNs can change. Federation links must rely on appropriate stable identifier settings rather than assuming names or tree positions remain immutable.

When renaming or moving accounts, verify:

- Is the old record still recognized as the same user?
- Do duplicate records or collision errors occur?
- Is account-bound data in Keycloak properly preserved?

Full sync does not replace an identity migration plan when changing platforms or link attributes.

### 6.6. Partial Data Errors

A run can have both successful users and failed users. Looking only at the last run timestamp can hide failed records from operations.

Do not assume the next changed sync automatically retries all failed records accurately. That depends on how checkpoints and state are managed by the implementation. Log results, fix root causes, and choose controlled retries or full sync when needed.

## 7. Building Schedules from Latency Requirements

Sync schedules should derive from one question: after the source changes, which data must appear in Keycloak within what timeframe?

Example requirements:

| Change Type | Illustrative Requirement | Mechanisms to Evaluate |
|---|---|---|
| Create new user | Can log in within minutes | On-demand lookup and changed sync |
| Change email or display name | Updated within the day | Changed sync and cache |
| Revoke high-privilege group | Access restricted rapidly | Group sync, role mapping, cache, sessions, and tokens |
| Employee offboarding | Blocked from new logins and sessions handled per policy | Source disable, auth mechanisms, Keycloak and app workflows |
| Overall reconciliation | Detect drift periodically | Full sync and result checks |

If changed sync period is `P` and one run finishes in `D`, then under punctual scheduling, no queuing, and query-detectable changes, update latency can approach `P + D`.

This is a planning estimate, not a system SLA. Network, data, or database errors, or a slow run, will break that bound.

Latency for **applications to enforce new permissions** can also include caches and lifespans of credentials in use. Do not collapse all latency types into a single "LDAP interval" number.

### 7.1. Illustrative Schedule Example

An organization with 30,000 users where only a small fraction changes hourly might test:

- Changed sync every 10 minutes.
- Full sync during a low-traffic window weekly.
- Group reconciliation per chosen mapper mechanism.
- Dedicated workflow for emergency privilege revocation.

These values are only a starting point for testing. Measure real duration, LDAP load, database load, and business latency before locking schedules.

If one changed sync takes 14 minutes, a 10-minute period is a signal to re-evaluate. Check performance and overlap prevention rather than simply lowering the period hoping for fresher data.

### 7.2. Time Units and Time Zones

LDAP provider configs typically offer options for periodic full sync and periodic changed users sync with interval values. Read the exact unit required by the UI or API of your version; do not enter minutes into a seconds field.

A periodic interval is not necessarily a cron expression or a promise to "run at exact 02:00 daily." If the business requires specific time windows, determine whether the scheduler in use supports that style of scheduling.

With external schedulers, specify time zones explicitly and handle daylight saving shifts where relevant. Observability timestamps should carry time zones or standardize on UTC to correlate logs between Keycloak and directories.

## 8. Built-In Scheduler vs. External Scheduler

### 8.1. Using the Provider's Built-In Schedule

Built-in scheduling centralizes config at the provider and often suffices for simple intervals. Operators should verify:

- Both periodic sync types are intentionally enabled or disabled.
- Intervals are saved in the right units.
- Actual task start and completion times.
- Behavior after restarts, failovers, or config edits.
- Cluster coordination matching the deployment version and configuration.

Do not assume every node must run its own copy of sync, nor assume every deployment mode prevents all duplicate triggers. Confirm actual mechanics and observe results in a test environment.

### 8.2. Using an External Scheduler

External schedulers help when business windows, dependency ordering, or centralized alerting are needed. Triggering should rely on admin APIs supported by the version.

This design must also address:

- Least-privilege identity calling the API.
- Storage and rotation of administrative credentials.
- Task timeouts and API call timeouts.
- Deduplication, overlap prevention, and handling ambiguous outcomes.
- Distinguishing request acknowledgment from actual task completion.
- State tracking if the scheduler restarts.

Do not log admin tokens or put them in public configs. Scheduling sync does not require handing full realm-admin credentials to every operational system.

### 8.3. Designate One Primary Orchestrator

Enabling the built-in schedule, adding an external cron, and letting multiple operators trigger manual runs concurrently makes load and results hard to explain.

Designate a single primary orchestrator per task. When running manually during troubleshooting, note which task is active and how to avoid colliding with periodic schedules.

An API call timing out does not prove the task was canceled. Before re-triggering, inspect operational state and relevant logs to avoid starting duplicate work.

## 9. Planning Performance and Avoiding Login Impact

Sync is background work, yet it can share resources with live logins.

Metrics to measure include:

| Resource Group | Useful Metrics |
|---|---|
| LDAP or Active Directory | Query latency, connection count, result size limits, domain controller or server load |
| Keycloak | Sync duration, CPU, memory, connection pool, login failure rate |
| Database | Write latency, locks, connections, I/O load |
| Network | Latency, timeouts, TLS and connection errors |
| Data | Added, updated, failed counts, and variance from expectations |

Optimize by:

- Limiting scope and attributes to actual needs.
- Using pagination supported by provider and directory; test datasets larger than one page.
- Reviewing queries, indexes, and server limits with directory admins.
- Avoiding scheduling full sync alongside heavy backups or other sync jobs.
- Staggering schedules across providers or realms sharing one directory.
- Measuring group mapper and supplemental query costs before increasing frequency.

Do not broadly raise server limits or bind account rights just to make a job stop failing. Size limits, pagination, and permission errors are distinct causes needing separate fixes.

If the change rate is huge, changed sync can approach full sync in volume. The job name does not guarantee low cost.

## 10. Sync Schedule Rollout Workflow

### Step 1: Lock Data Scope

Record realm, provider, user branch, filters, mappers, import config, and stable identifier. Clarify whether the directory is authoritative for each attribute or Keycloak holds some local values.

This step avoids "data updates" accidentally overwriting values governed elsewhere.

### Step 2: Prepare a Representative Test Set

Create or select authorized test data, including:

- A new unimported user.
- An imported user with a recently modified attribute.
- An unchanged user.
- A recently added or removed group member.
- A disabled account.
- An account moved out of scope.
- A data collision scenario to verify error reporting.

Do not use real production accounts to test destructive lifecycle actions like deletion or identifier changes.

### Step 3: Run Controlled Syncs

Execute one full sync on the test scope. Inspect the report and actual records in Keycloak rather than just viewing a completion message.

Next, alter source data and run changed sync. Log change time, start time, end time, and expected outcomes.

### Step 4: Verify Groups and Permissions Separately

Alter group membership, then check group data, mapped roles, and new tokens. If changes do not appear, isolate the mapper and data-loading mechanism before concluding user sync is broken.

### Step 5: Run Bounded Failure Tests

In an appropriate environment, test when LDAP is unavailable or a record is invalid. Confirm you can distinguish:

- Task failed to start.
- Task failed completely.
- Task completed with partial user failures.
- Task completed without expected data appearing.

### Step 6: Enable Schedule and Observe

Choose an interval based on measured duration. Observe several cycles to confirm actual schedule execution, zero unintended overlaps, and login load staying within requirements.

### Step 7: Document the Operational Runbook

The runbook should specify who can run manual triggers, when full sync is required, how partial errors are handled, and how to coordinate with directory admins. Never store bind credentials or tokens in the runbook.

## 11. Reading Results and Setting Alerts

A sync run must be evaluated using observable data. Report fields depend on API and version, but operationally you should record:

```text
Realm: workforce
Provider: directory-employees
Run type: changed users sync
Started: 2026-11-30T01:00:00Z
Finished: 2026-11-30T01:00:24Z
Users added: 6
Users updated: 18
Users failed: 1
Operational conclusion: failed record needs attention; do not consider update complete
```

This is a conceptual record template, not a standard JSON payload to send to Keycloak.

Useful alerts include:

- No successful run within the permitted window.
- Failed user count exceeds acceptable threshold.
- Duration spikes sharply or nears the schedule interval.
- Full sync returns abnormally low counts compared to known scope.
- Consecutive changed syncs perform zero updates despite confirmed test changes.
- Login error rate or latency rises during sync runs.

Do not rely solely on "0 users changed" to signal an error or healthy status. That result can be completely valid, or stem from a bad checkpoint, bad filter, missing permissions, or source data not updating timestamps.

Testing with a controlled test-account update helps verify the whole path when needed. Frequency and execution must fit operational workflows, avoiding unnecessary edits on real accounts.

## 12. Troubleshooting by Symptom

| Symptom | Possibilities to Check | Appropriate Verification Step |
|---|---|---|
| Full sync imports too few users | DN, filter, permissions, pagination, server limits | Query with the same bind identity and scope |
| Changed sync misses email changes | Timestamp attribute, sync checkpoint, mapper, or record error | Compare LDAP object and full sync results on test subset |
| Group changed but permissions did not | Change lives on group object, mapper mode, cache, or token | Check groups and fresh tokens independently of user sync |
| Sync reports name collision errors | Local accounts, multiple providers, or non-unique name mapping | Identify owning source and links before fixing |
| Unexpected run occurs after restart | Scheduler initialization, external schedule, and built-in schedule | Inspect timeline of all orchestrators |
| API times out yet data still changes | Call timed out while job kept running | Check actual progress before re-triggering |
| Deleted user still has a record | Deletion detection limits and imported-user validation mechanism | Execute lifecycle workflow; do not assume full deletes |
| Sync finished yet token holds old roles | Already-issued token, app session, or cache | Test with new token and proper revocation mechanisms |

When resolving bugs, avoid bulk deleting and re-importing users as a reflex. Keycloak identities may be tied to sessions, local roles, account links, and application data. Deleting and recreating can alter IDs or break links even if usernames remain unchanged.

If a config change produces bad results, reverting config does not necessarily undo already-updated records. Recovery plans must address data, not merely toggle a schedule switch.

## 13. Sync and Access Revocation Are Two Parts of One Process

Suppose a user received an access token carrying an application admin role. Later, the corresponding group is removed in LDAP.

For the new permissions to take effect, multiple steps may be needed:

```text
Directory changes
  → group read or sync mechanism detects change
  → permission data and mappings in Keycloak update
  → new credentials reflect current permissions
  → application enforces new permission data
```

An already-issued access token can continue holding old claims until expiration. Applications may also retain separate sessions or their own permission caches. Thus, a successful sync does not prove permissions are revoked immediately across all applications.

For sensitive changes, designs must explicitly define handling of sessions, tokens, caches, and service authorization checks. Controls must fit the protocol, token type, and application capabilities.

Similarly, disabling a user in LDAP and deleting a record in Keycloak are two different operations. Security requirements should state desired behavior—such as blocking new logins within a deadline and how existing sessions are handled—before selecting implementation mechanisms.

## 14. Operational Scheduling Exercise

An enterprise has 80,000 accounts. Full sync currently takes 45 minutes; typical changed sync takes 2 minutes but can climb to 12 minutes on staff-transfer days. Emails must update within one hour. Revoking special privileges must take effect within minutes. Applications consume access tokens that remain valid after issuance.

Draft a proposal covering:

1. Changed sync and full sync schedules, with justification for each interval.
2. How to prevent multiple jobs from hitting the same directory across multiple realms.
3. Mechanisms to detect changed syncs exceeding duration limits or suffering partial errors.
4. A dedicated approach for detecting group changes.
5. How tokens and sessions are handled during special privilege revocation.
6. A test suite for email edits, adding users, OU moves, account deletions, and group removals.
7. A recovery procedure when a full sync corrupts data due to a misconfigured mapper.

A passing proposal explains the difference between synced data, fresh logins, and permissions actively used by an application session. Scheduling is only one component; correctness also depends on query scope, mappers, account lifecycles, and how downstream systems consume data after sync.