# Privileged account count

## 1. Why does PAM need to measure the number of privileged accounts?

A Privileged Access Management (PAM) program must answer the question: **Within the managed scope, how many accounts hold special privileges, and how many of those accounts can exercise those privileges at the time of reporting?**

These are two different questions. A disabled account may still remain in an administrative group. An account eligible to activate privileges via Just-in-Time (JIT) does not necessarily have an active privileged session. A domain administrator account appearing across multiple discovery sources is still a single account, even if it holds permissions across many systems.

If you simply sum exported rows from directories, operating systems, databases, and vaults, the result can both double-count accounts and miss accounts outside PAM. In that case, a drop in numbers does not necessarily prove that risk has decreased; it could also mean a collection source just failed.

In the Metrics chapter, this lesson establishes how to measure the privileged account count from definitions, data models, formulas, and examples to operating the report. The metric names and illustrative thresholds are internal conventions for practice, not a mandatory standard for every organization.

After this lesson, learners should be able to:

- Choose the counting unit and account management boundary.
- Distinguish between accounts, human users, privilege grants, secrets, and access sessions.
- Separate accounts with standing privileges, eligible-to-activate privileges, and active JIT privileges.
- Deduplicate data across multiple sources while preserving source evidence.
- Explain changes in account counts using inventory data and actual changes.

## 2. What is a privileged account in measurement?

### 2.1. Classification by action capability

In this lesson, an account is classified as privileged when it is associated with at least one administrative capability in the organization's approved catalog of special privileges.

Examples of capabilities to consider:

| Capability group | Examples within PAM scope |
| --- | --- |
| Identity administration | Creating administrative accounts, resetting credentials of other accounts, assigning privileged roles |
| System administration | Configuring the operating system, running tasks with administrative privileges, modifying access control mechanisms |
| Data administration | Managing database accounts, altering permissions, accessing sensitive data outside normal functions |
| Platform administration | Managing cloud resources, container clusters, or network configurations within assigned scope |
| Protection mechanism control | Modifying vault policies, session recording settings, audit settings, or controlling security tools |

Do not rely solely on account names such as `admin`, `root`, or the `-adm` suffix. An account with an ordinary name can still be granted administrative rights through nested groups or inherited roles. Conversely, a name containing `admin` does not by itself prove that the account still holds privileges.

The catalog must specify which privileges are counted, on which resources, and in which environments. If the scope includes special read access to sensitive data, this must be stated explicitly; do not implicitly assume that only write permissions or system-wide administrative rights are privileged.

### 2.2. Classification by identity type

PAM does not manage only human accounts. Measurement must cover the identity types relevant to the organization's scope:

- Personal administrative accounts, separate from standard working accounts.
- Shared administrative accounts or accounts accessed via checkout mechanisms.
- Service accounts, application accounts, and automation accounts.
- Workload identities or service principals capable of performing privileged actions.
- Emergency accounts, also called break-glass accounts.
- Vendor or third-party accounts.

These groups can overlap. An emergency account can simultaneously be a shared account. An automation identity can belong to a vendor system. Therefore, there should be one primary classification dimension, such as `HUMAN` or `NON_HUMAN`, along with independent attributes like `is_shared`, `is_break_glass`, and `is_vendor`.

If overlapping attributes are used to break down a chart, do not sum the bars and call that the total number of unique accounts.

### 2.3. Distinguishing accounts from related objects

| Object | Question answered | Is it the unit of the account count metric? |
| --- | --- | --- |
| Account or principal | Which identity is recognized by the system? | Yes, according to the chosen canonical key |
| User | Who can use or request the account? | No |
| Entitlement / grant relationship | What permissions does the account have on which resources? | No |
| Role or group | Through what structure are permissions grouped and granted? | Not automatically; only count if the authentication model actually treats it as an in-scope principal |
| Secret, key, or certificate | What credential does the account authenticate with? | No |
| Session or activation | During what time window were permissions used? | No |

One shared account used by ten engineers is still one account, though it raises separate user-attribution issues. One service account with three secret versions due to rotation is still one account. Two accounts sharing the same password do not thereby become one account.

For platforms that support assumable roles or federated identities, the principal modeling approach must be published. Do not add a user, an assumable role, and each temporary session into the same total without distinguishing units.

## 3. Counting key: same name does not necessarily mean same account

### 3.1. Choosing the identity issuance boundary

A canonical account key should combine:

```text
account_key =
    identity_authority_key
    + principal_identifier
    + lifecycle_discriminator_if_needed
```

Where:

- `identity_authority_key` identifies where the identity is issued: the directory, tenant, local system, or corresponding management domain.
- `principal_identifier` prefers the stable identifier assigned by the source.
- `lifecycle_discriminator_if_needed` helps distinguish an account that was deleted and recreated if the source reuses names or IDs.

This is a logical model. The specific technical format must suit each source; there is no single composite key that works identically across all platforms.

Examples:

| Scenario | Counting rule |
| --- | --- |
| One directory principal appears in both directory and vault | Map to the same key, count as one |
| Same directory principal has permissions on 200 machines | One account, multiple permission and resource relationships |
| Local `root` account on two independent machines | Two accounts belonging to two local management boundaries |
| Two principals with the same display name in two tenants | Two accounts |
| One account is renamed while keeping its source identifier | Still one account |
| Account is deleted, then recreated with the same name | Two entities across two lifecycles; point-in-time reporting counts only the entity currently present |

For local accounts, using only the machine name can fail when a machine is rebuilt or renamed. Using only the UID or login name can also fail if values are reused. Combine asset identification, management authority, and lifecycle information according to the source's capabilities.

### 3.2. Separating source keys from canonical keys

The collection system should maintain both layers:

```text
source_record_id -> canonical_account_key
```

One account can have multiple `source_record_id` values because it is discovered via directory, endpoint, and PAM. Source records must still be retained for traceability; deduplication does not mean deleting evidence.

If there is insufficient data to match safely, send the record to a reconciliation queue. Do not merge solely based on similar names, shared email, or shared owner. Incorrect merging can artificially lower the total privileged account count.

Records whose keys cannot be resolved must be published in data-quality metrics. Do not silently drop them and present the remaining total as the complete count for the entire organization.

## 4. Defining a measurement contract

Before writing queries, a measurement contract must be agreed upon. This contract enables two independent teams to recompute the exact same metric from the same dataset.

| Component | Content to specify |
| --- | --- |
| Metric name | Example: confirmed privileged accounts in production |
| Unit | Unique account/principal by `account_key` |
| Scope | Tenants, systems, environments, and asset types included |
| Timestamp | Snapshot at what point in time, in which time zone |
| Privilege criteria | Privilege catalog version, how inheritance and nested groups are handled |
| Account state | How enabled, disabled, and unknown are handled |
| Privilege mode | Standing, eligible, and active JIT |
| Evidence sources | Directory, endpoint, cloud, database, vault, and relevant sources |
| Data freshness | Most recent observation time and acceptable staleness limit per source |
| Limitations | Missing sources, unresolved permissions, unmatched account keys |
| Owner | Who maintains the definition and who certifies the report |

Example of a sufficiently clear description:

> At the reporting timestamp 00:00 UTC of the selected day, count confirmed existing principals that have at least one standing, eligible-to-activate, or active JIT privilege relationship in production. Deduplicate by authority and principal identifier. Publish enabled, disabled, and unknown states separately. Unresolved relationships must not be mixed into the confirmed total.

If a source is overdue for collection, the report must display a staleness warning. Values from an old snapshot may still be useful as last known information, but must not be described as the verified current state.

## 5. One total metric and the subsets that must accompany it

### 5.1. Privileged accounts in inventory

Let:

- `t` be the reporting snapshot timestamp.
- `S` be the selected scope.
- `A(t, S)` be the set of confirmed accounts currently present in scope.
- `P(a, t, S)` be the set of valid privileged relationships of account `a`, resolved according to reporting rules.

Define confirmed privileged accounts in inventory:

```text
I(t, S) = { a in A(t, S) | P(a, t, S) is non-empty }

N_inventory(t, S) = number of elements in I(t, S)
```

Under this lesson's convention, `P` includes standing, eligible, and active JIT privileges. A disabled account can still belong to `I` if valid privilege relationships remain in inventory. The reason is that disabling login does not automatically mean all privilege relationships have been cleaned up.

This is the count of confirmed accounts, not a claim that every privileged account in reality has already been discovered.

### 5.2. Accounts capable of using privileges at the snapshot

Separate the following sets among accounts confirmed as enabled:

```text
S_standing = enabled accounts with at least one standing privilege
J_active   = enabled accounts with at least one active JIT privilege
E_eligible = enabled accounts with at least one eligible-to-activate privilege

C_current  = S_standing union J_active
```

Then:

```text
N_current =
    N_standing + N_jit_active - N_standing_and_jit_active
```

Do not add `N_eligible` into `N_current`: unactivated eligible privileges are not active privileges. An account may belong to all three sets simultaneously; for example, standing administrative read access, an active JIT deployment privilege, and another administrative role still in eligible state.

The name `N_current` here represents the result according to the resolved data model. It does not prove that every account can definitely log in successfully, nor does it prove that accounts outside the set cannot use still-valid tokens or sessions not yet reflected by the data sources.

If the enabled state is undetermined, do not automatically treat it as disabled. Publish the unknown group so readers see the uncertain portion.

### 5.3. Do not confuse privilege state with usage time

Distinguish between:

- Accounts with privilege: determined from entitlement relationships.
- Accounts used: determined from authentication events or actions within a time window.
- Accounts not used recently: may still hold special privileges.
- Accounts whose JIT activation expired: may still be eligible to request privileges again.

A break-glass account unused for months cannot automatically be considered non-privileged. Retaining or revoking it is a control and recovery decision, not a consequence of login counts.

### 5.4. Supporting metrics

| Metric | Purpose |
| --- | --- |
| `N_inventory` | Know the size of the confirmed privileged account set |
| `N_current` | Track enabled accounts with active modeled privileges |
| `N_standing` | Track persistently existing privileges |
| `N_eligible` | Know the set of accounts able to request or activate privileges |
| `N_jit_active` | Know the set of accounts currently holding active JIT privileges |
| `N_disabled_privileged` | Track disabled accounts that still retain privilege relationships |
| `N_unknown_state` | Publish the portion with undetermined account state |
| `N_without_owner` | Identify accounts lacking a valid owner |
| `N_candidate_unresolved` | Track privileged candidates lacking sufficient classification evidence |

Do not sum the rows of this table into a grand total. They are different perspectives, some overlapping. For unresolved candidates, specify whether you are counting source records or keyed principals; do not apply the same unit label when their nature differs.

## 6. Counting example on a small snapshot

Suppose an organization has normalized the following nine accounts within the reporting scope:

| Short key | Account type | Status | Privilege relationship |
| --- | --- | --- | --- |
| `dir:lan-adm` | Personal | Enabled | Standing across three resource groups |
| `host-a:root` | Local | Enabled | Standing |
| `host-b:root` | Local | Enabled | Standing |
| `dir:svc-deploy` | Service | Enabled | Standing |
| `tenant:vendor-ops` | Vendor | Enabled | Eligible and active JIT |
| `tenant:emergency` | Break-glass | Enabled | Standing |
| `dir:old-admin` | Personal | Disabled | Standing relationship still present |
| `tenant:cloud-operator` | Personal | Enabled | Eligible only |
| `db:legacy-operator` | Service | Unknown | Confirmed standing relationship |

The record `dir:lan-adm` is discovered by both directory and vault. Because the two sources reconcile to the same principal, do not count it twice.

Results:

```text
N_inventory               = 9
N_enabled_inventory       = 7
N_disabled_privileged     = 1
N_unknown_state           = 1

N_standing                = 5
N_jit_active              = 1
N_standing_and_jit_active = 0
N_current                 = 5 + 1 - 0 = 6
N_eligible                = 2
```

The seven enabled accounts consist of six accounts with active privileges and one eligible-only account. The two eligible accounts are `vendor-ops` and `cloud-operator`; `vendor-ops` is already included in `N_current`.

Some incorrect conclusions to avoid:

- "There are eight accounts currently holding privileges because six current plus two eligible." Incorrect because unactivated eligible differs from current and overlaps with it.
- "The two root accounts have the same name so count as one." Incorrect because they belong to two independent local systems.
- "Lan's account administers three resource groups so count as three." Incorrect because we are measuring accounts, not privilege relationships.
- "The old account is disabled so remove it from all reports." Incorrect under the active inventory definition; it must remain visible in the disabled-with-privileges group.
- "Unknown is equivalent to inaccessible." Insufficient evidence.

Accurate counting must preserve the counting unit from source data through to the final chart.

## 7. Data collection and normalization

### 7.1. Start from privilege sources, not only from the vault

A vault shows which accounts or secrets have been onboarded into a specific management mechanism. It does not by itself prove that all privileged accounts in the organization have been discovered.

An inventory process must combine sources appropriate to the scope:

1. Identity sources provide principals and lifecycle states.
2. Authorization sources provide roles, groups, direct permissions, inherited permissions, and activation conditions.
3. Asset sources provide system and environment boundaries.
4. PAM or vault provides management, rotation, and access relationships.
5. Audit or session sources support activity reconciliation.

A report drawing only from accounts inside the vault should be titled "privileged accounts currently managed by the vault," not "all privileged accounts."

### 7.2. Normalize privilege relationships before counting

The path from principal to privilege can involve multiple hops:

```text
principal
    -> direct group
    -> nested group or inherited role
    -> administrative privilege
    -> resource scope
```

Scanning only one layer of membership can miss indirect privileges. Conversely, a single account having multiple paths to the same privilege must not multiply the account count.

For conditional permissions, denies, context constraints, or platform-specific mechanisms, a resolution step following source semantics is required. If effective capability cannot be determined, mark it as unresolved rather than naively inferring that a role assignment row means full privileges.

This lesson uses a normalized relationship table to illustrate counting. Aggregation queries do not replace per-system privilege resolvers.

### 7.3. Handling disappeared accounts and stale data

A scan failing to see an account may be due to:

- The account was deleted.
- The collection source lacked read permissions.
- A pagination page was not fetched.
- Connection to a region or tenant failed.
- The account moved to a different scope.
- Source filters changed.

Only confirm deletion when supported by appropriate evidence, such as lifecycle events or a complete inventory scan per policy. Do not turn collection errors into account-reduction events.

Each source needs an observation timestamp, completion status, and freshness information. You may report "last known count" when a source is missing, but keep it separate from "fully verified snapshot."

### 7.4. Counting short-lived accounts

Ephemeral identities can be created and destroyed between two scans. In that case, an end-of-day snapshot may be zero even though many privileged accounts existed during the day.

Distinguish between:

```text
Snapshot count:
    Number of accounts present at a single point in time.

Period distinct count:
    Number of distinct account_key values present at any point during the period.

Peak concurrent count:
    Maximum number of accounts simultaneously present during the period.
```

Do not use these three metrics interchangeably. For ephemeral principals, also distinguish genuinely provisioned temporary accounts from multiple sessions of the same principal; only count sessions as accounts if the measurement contract defines a different object type and names it explicitly.

## 8. Data model and illustrative queries

### 8.1. Three input datasets

Suppose the data warehouse has three snapshot tables:

```text
account_snapshot
    report_id
    account_key
    account_type
    enabled_state        -- ENABLED, DISABLED, UNKNOWN
    existence_state      -- PRESENT, DELETED, UNKNOWN
    owner_id

privilege_path_snapshot
    report_id
    path_id
    account_key
    scope_key
    grant_mode           -- STANDING, ELIGIBLE, JIT_ACTIVE
    valid_in_snapshot
    resolution_state     -- RESOLVED, UNRESOLVED

report_scope_snapshot
    report_id
    scope_key
    in_scope
```

Input invariants:

- `account_snapshot` has exactly one row per `report_id, account_key` pair.
- `report_scope_snapshot` has exactly one row per `report_id, scope_key` pair.
- Each snapshot uses a single version of scope and privilege classification rules.
- `privilege_path_snapshot` may have multiple rows for the same account due to multiple privilege paths.
- A `JIT_ACTIVE` row is valid only if the activation is still in effect at the snapshot timestamp.
- An `ELIGIBLE` row describes a valid activation condition, not automatically an active privilege.
- Input data has been checked for freshness and collection status; source errors are not resolved by defaulting to zero accounts.

Raw observation data and source timestamps must be retained separately for traceability. The columns above are only the minimal subset used in the example.

### 8.2. Counting by account rather than by joined row

The following query is illustrative SQL; `:report_id` is a parameter supplied by the query engine.

```sql
WITH per_account AS (
    SELECT
        a.report_id,
        a.account_key,
        a.account_type,
        a.enabled_state,
        a.owner_id,
        MAX(CASE
            WHEN p.grant_mode = 'STANDING' THEN 1 ELSE 0
        END) AS has_standing,
        MAX(CASE
            WHEN p.grant_mode = 'ELIGIBLE' THEN 1 ELSE 0
        END) AS has_eligible,
        MAX(CASE
            WHEN p.grant_mode = 'JIT_ACTIVE' THEN 1 ELSE 0
        END) AS has_jit_active
    FROM account_snapshot a
    JOIN privilege_path_snapshot p
      ON p.report_id = a.report_id
     AND p.account_key = a.account_key
    JOIN report_scope_snapshot s
      ON s.report_id = p.report_id
     AND s.scope_key = p.scope_key
    WHERE a.report_id = :report_id
      AND a.existence_state = 'PRESENT'
      AND p.valid_in_snapshot = TRUE
      AND p.resolution_state = 'RESOLVED'
      AND p.grant_mode IN ('STANDING', 'ELIGIBLE', 'JIT_ACTIVE')
      AND s.in_scope = TRUE
    GROUP BY
        a.report_id,
        a.account_key,
        a.account_type,
        a.enabled_state,
        a.owner_id
)
SELECT
    COUNT(*) AS inventory_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'ENABLED' THEN 1 ELSE 0
    END), 0) AS enabled_inventory_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'ENABLED'
         AND has_standing = 1 THEN 1 ELSE 0
    END), 0) AS standing_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'ENABLED'
         AND has_eligible = 1 THEN 1 ELSE 0
    END), 0) AS eligible_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'ENABLED'
         AND has_jit_active = 1 THEN 1 ELSE 0
    END), 0) AS jit_active_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'ENABLED'
         AND has_standing = 1
         AND has_jit_active = 1 THEN 1 ELSE 0
    END), 0) AS standing_and_jit_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'ENABLED'
         AND (has_standing = 1 OR has_jit_active = 1)
        THEN 1 ELSE 0
    END), 0) AS current_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'DISABLED' THEN 1 ELSE 0
    END), 0) AS disabled_privileged_accounts,
    COALESCE(SUM(CASE
        WHEN enabled_state = 'UNKNOWN' THEN 1 ELSE 0
    END), 0) AS unknown_state_accounts,
    COALESCE(SUM(CASE
        WHEN owner_id IS NULL THEN 1 ELSE 0
    END), 0) AS accounts_without_owner
FROM per_account;
```

The `per_account` step reduces the data to exactly one row per account. Thus an account with ten privilege paths still contributes one unit to the inventory total.

`COALESCE` ensures totals equal zero when the cohort is valid but contains no rows. This is meaningful only after verifying that the snapshot collected successfully; do not use zero to hide a source that did not run.

In the example, `owner_id IS NULL` only identifies missing owner data. Evaluating whether an owner is still valid or has left the organization requires reconciling against a separate lifecycle source and defining a clearer metric.

Accounts with only unresolved privilege paths do not enter `per_account`. There must be a separate report for them, along with cases of undetermined existence state, so the confirmed total does not conceal missing evidence.

### 8.3. Common query mistakes

```sql
-- Not a count of unique accounts:
SELECT COUNT(*)
FROM account_snapshot a
JOIN privilege_path_snapshot p
  ON p.account_key = a.account_key;
```

The query above has two issues: one account is multiplied by its number of privilege paths, and different snapshots may be cross-joined because `report_id` is missing.

Another mistake is using `COUNT(DISTINCT username)`. That easily merges local accounts across different machines or principals sharing a name across different tenants. Always use the canonical account key.

Even `COUNT(DISTINCT account_key)` is insufficient if scope, timestamp, and privilege relationship states are not filtered according to the measurement contract.

## 9. Breaking down figures to govern PAM

### 9.1. Useful analytical dimensions

Module or organization-wide totals should allow slicing by:

- Environment: production, staging, development.
- Identity type: human, non-human, unknown.
- Privilege mode: standing, eligible, JIT active.
- Resource sensitivity level or administrative tier.
- Responsible business unit.
- Defined PAM management status.
- Ownership status and review cycle.

Not every dimension needs to appear in a single chart. Choose dimensions that help operators identify actionable cohorts, such as standing service accounts in production without an owner.

### 9.2. Group totals can exceed the unique total

An account may hold privileges in both production and staging. When viewed per environment, that account can appear in both groups; the sum of the two groups then exceeds the unique account count across the organization.

There are two valid ways to present this:

1. Count by privilege scope, accepting overlap and explicitly stating that the groups are not additive.
2. Assign each account to a single primary group according to a pre-published rule, used when an additive chart is required.

The second approach is only a reporting classification; it does not remove privilege relationships in secondary groups. If assigning by highest sensitivity tier, preserve the evidence explaining why the account was placed in that tier.

### 9.3. Being in the vault does not mean fully controlled

If tracking the percentage of accounts managed by PAM, define what "managed" means:

- Is the account merely registered?
- Are credentials controlled according to policy?
- Is rotation functioning as required?
- Does access go through the appropriate mechanism?
- Are exceptions approved and unexpired?

Do not infer from a vault record that all PAM controls have been satisfied. For identities using short-lived credentials or other authentication mechanisms, management criteria may differ from password-based accounts.

The privileged account count metric provides the baseline target population. Metrics for vault coverage, rotation, JIT, or session recording must be defined separately on top of that population.

## 10. Reading trends without misinterpretation

### 10.1. Explaining deltas via change categories

A practical reconciliation formula:

```text
Ending count =
    Starting count
    + newly created privileged accounts
    + existing accounts newly discovered
    + accounts granted privileges for the first time
    + accounts moved into scope
    - deleted accounts
    - accounts whose last privilege relationship was revoked
    - accounts moved out of scope
    + identity or definition adjustments
```

Categories must be designed so each change is counted only once. For example, an account created and discovered in the same period must be placed into one chosen reconciliation category, not added as both "newly created" and "newly discovered."

Disabling an account does not reduce `N_inventory` under this lesson's definition if the account still exists and retains privilege relationships. It can reduce `N_current` when status and entitlement data are updated accordingly.

### 10.2. Example where count rises due to better visibility

Suppose at the start of the month there are 180 confirmed privileged accounts. During the month:

- Adding a discovery source uncovers 60 pre-existing accounts.
- 8 new privileged accounts are created.
- 24 accounts are deleted or have their last privilege relationship revoked.
- There are no scope changes and change categories do not overlap.

Then:

```text
End-of-month N_inventory = 180 + 60 + 8 - 24 = 224
```

Do not conclude that the PAM team increased risk simply because the total rose from 180 to 224. The report should separate the increase from new discovery and the decrease from actual remediation.

Conversely, if the total drops sharply because a directory connector failed to collect, that is a degradation in data reliability, not a least-privilege achievement.

### 10.3. Account count does not measure total risk

Reducing the number of accounts does not automatically make a system safer. Consolidating multiple individual accounts into one shared account can lower the count while weakening individual accountability and increasing blast radius.

One account with very broad administrative rights can be more dangerous than multiple accounts with constrained permissions. Evaluation must combine count with privilege scope, sensitivity, privilege duration, ownership, and usage evidence.

Operational targets should tie to concrete actions: removing unneeded accounts, reducing unnecessary standing privileges, resolving ownerless accounts, and expanding inventory coverage. Do not set a goal that "total accounts must drop every month" while ignoring changes in system scale.

## 11. Dashboards and alerting

### 11.1. Information that should appear together

A basic dashboard can display:

```text
Snapshot: reporting timestamp and definition version
Scope: selected scope list or code

Confirmed privileged accounts in inventory: 9
Of which enabled: 7 | disabled: 1 | unknown: 1

Enabled with modeled active privileges: 6
Standing: 5 | JIT active: 1 | intersection: 0
Eligible: 2, may overlap with the sets above

Collection sources: completion status and freshness per source
Data exceptions: unkeyed principals, unresolved privileges
```

This example does not fabricate an arbitrary unresolved-candidate number. A real dashboard must populate it from source data, including zero after verifying source completeness.

Viewers need to know which values are account counts, which values are error record counts, and which totals can be summed.

### 11.2. Account count at snapshot is a gauge

Account counts can rise or fall, so they represent state at the measurement timestamp. If exported to a metrics system, a gauge type can be used.

Illustrative metric names and labels:

```text
# TYPE pam_privileged_accounts gauge
pam_privileged_accounts{scope="production",view="inventory"} 9
pam_privileged_accounts{scope="production",view="current"} 6
pam_privileged_accounts{scope="production",view="standing_enabled"} 5
pam_privileged_accounts{scope="production",view="eligible_enabled"} 2
pam_privileged_accounts{scope="production",view="jit_active_enabled"} 1
pam_privileged_accounts{scope="production",view="state_unknown"} 1
```

The `view` values overlap, so do not sum all series to get a total. If the monitoring system or operations teams are prone to summing them by mistake, separate them into clearly named metrics or publish accompanying query rules.

Do not place usernames, emails, secrets, tokens, or individual `account_key` values into labels. Per-account details belong in the inventory store or access-controlled reports; aggregated metrics only need bounded labels for operational management.

Collection timestamps and source freshness require separate metrics. An aggregated value still being emitted by an exporter does not prove the underlying data was freshly updated.

### 11.3. Alerts must examine both data and business context

Alerts can be built for:

- Unusual total increases within a sensitive scope.
- New standing accounts appearing in critical administrative tiers.
- Privileged accounts without an owner.
- Sudden drops in account count coinciding with a collection source failure.
- Increases in the unknown group or unresolved privileges.
- Source data stale beyond operational requirements.

Thresholds must reflect the organization's scale and rate of change. For instance, a 10% increase is merely an investigation signal if chosen by the organization; it does not by itself define an incident.

A count alert should link to the account diff list with appropriate view permissions and source evidence. Sending only a summary number without identifying what changed makes remediation difficult for operators.

## 12. Evidence and operational accountability

For metrics to support audits or incident response, a traceability chain must be maintained:

```text
Value on report
    -> report_id and definition version
    -> set of account_key values contributing to the value
    -> privilege relationships and scope
    -> source record, observation timestamp, collection status
```

An evidence package may include:

- Reporting timestamp and privilege catalog version.
- Resolver, query, or configuration version used for calculation.
- List of successfully collected sources and missing sources.
- Deduplication mappings along with unresolved cases.
- List of accounts contributing to each metric, subject to report access controls.
- List of changes compared to the previous period and reconciliation reasons.
- Source owner and remediation action assignee.

Do not include credentials or secrets in evidence to prove an account was counted. Using identifiers and relationship metadata is sufficient for verification while applying appropriate access controls to identity data.

Responsibilities should be clearly assigned: platform owners explain actual entitlements; identity management teams confirm lifecycle status; PAM teams track controls; data teams maintain calculation logic and freshness. A number without an operational owner rarely drives sustained remediation.

## 13. Practice exercise

### 13.1. Problem statement

In a production scope, the following facts are collected:

1. Directory account `mai-adm` appears in two sources with the same principal identifier. It holds standing privileges on four systems.
2. Two independent machines each have a local `root` account, enabled and standing.
3. One enabled service account has two secrets during rotation, with standing privilege.
4. One enabled vendor account has eligible privilege, not yet activated.
5. One enabled break-glass account has standing privilege, with no login events during the period.
6. One disabled administrative account still retains privileged membership.
7. One enabled account has both standing privilege and active JIT privilege.

Calculate `N_inventory`, `N_current`, `N_standing`, `N_eligible`, `N_jit_active`, and the count of disabled accounts still retaining privilege relationships. Assume all principals have canonical keys, sources are complete, there are no unknown states, and no other accounts exist.

### 13.2. Solution and explanation

Inventory total:

```text
mai-adm                  1
root on two machines     2
service account          1
eligible vendor          1
break-glass              1
disabled admin           1
standing and JIT         1
--------------------------
N_inventory              8
```

Remaining sets:

```text
N_standing                = 6
N_eligible                = 1
N_jit_active              = 1
N_standing_and_jit_active = 1
N_current                 = 6 + 1 - 1 = 6
N_disabled_privileged     = 1
```

The six enabled standing accounts are `mai-adm`, the two `root` accounts, the service account, break-glass, and the account with both standing and JIT. The JIT account is already in the standing set, so it does not increase the current account count.

Two secrets do not create two accounts. Lack of break-glass logins does not remove its privilege. The eligible-only vendor account is counted in inventory but does not enter current.

### 13.3. Extension questions

- If a source loses connectivity, why can we not immediately conclude that accounts from that source were deleted?
- If an account holds privileges in two environments, how do you explain why the sum of environment columns exceeds the unique total?
- When migrating from standing to JIT, which metric can decrease while inventory remains unchanged?
- If reducing account count by consolidating into shared accounts, what additional factors must be evaluated?

Answers must tie back to the counting unit, timestamp, privilege scope, and data reliability. A useful PAM report does not only answer "how many," but also enables tracing which accounts were counted, why they were counted, and which changes require an accountable owner to act.
