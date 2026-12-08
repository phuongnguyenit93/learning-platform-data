# Monitoring, Explaining Errors, and Recovering Lifecycle Policies

## 1. Why monitor Index Lifecycle Management?

Index Lifecycle Management (ILM) automates index operations according to a policy—such as rollover, moving indices across data tiers, shrinking, force merging, creating searchable snapshots, and deleting expired indices. ILM manages data by age, size, and storage requirements without requiring operators to execute every step manually.

Automation does not guarantee every index always progresses on schedule. A policy may:

- Fail to attach to an index or data stream as expected.
- Wait on unmet rollover conditions or `min_age`.
- Stall at a step due to aliases, shard allocation, disk watermarks, or permissions.
- Execute an older policy version because phase definitions were cached.
- Complete ingest/lifecycle steps yet yield unexpected results due to misconfigured index templates or policies.

When an index appears stuck, do not start by editing the policy or calling retry immediately. Determine whether the index is managed by ILM, which phase/action/step it is in, whether the step is waiting on conditions or has entered `ERROR`, and which policy definition is actually running.

This lesson focuses on monitoring, reading state, explaining errors, recovering, and confirming ILM resumes progressing.

This lesson belongs to the **Index Lifecycle** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module teaches document indexing, full-text search, and analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard administration, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Check overall operational status of ILM.
2. Use the Explain API to identify an index's policy, phase, action, and step.
3. Distinguish a step waiting on conditions from an `ERROR` step.
4. Read `step_info`, `failed_step`, and `phase_execution`.
5. Identify rollover, allocation, disk, permission, and policy reference errors.
6. Understand why policy edits do not always affect running indices immediately.
7. Calculate `min_age` accurately after and before rollover.
8. Remediate root causes and safely retry lifecycle steps.
9. Monitor recovery progress and confirm indices return to healthy state.
10. Build monitoring, alerting, and runbooks for ILM.

## 2. How does ILM execute policies?

ILM runs asynchronously. The cluster periodically inspects managed indices, evaluates policy conditions, and executes actions sequentially within each phase.

Common phases:

| Phase | Typical role |
|---|---|
| `hot` | Index receives writes and is frequently queried; may roll over |
| `warm` | Data changes rarely; may migrate, become read-only, shrink, or force merge |
| `cold` | Data is queried less often; optimizes storage cost |
| `frozen` | Data is queried very rarely; may use searchable snapshots depending on setup |
| `delete` | Deletes the index once retention expires |

Not every policy enables every phase. Each phase can contain multiple actions, and each action executes through a sequence of internal steps.

```text
Policy
  |
  v
Phase hot
  |
  +--> rollover action
  |
  v
Phase warm
  |
  +--> migrate / readonly / shrink ...
  |
  v
Phase cold
  |
  +--> migrate / searchable snapshot ...
  |
  v
Phase delete
  |
  +--> delete
```

### 2.1. ILM does not execute all steps in a single poll

ILM polls periodically. Some steps wait on logical or time-based conditions, for example:

- `hot/rollover/check-rollover-ready` waits for rollover conditions to be met.
- `*/complete/complete` may wait for index age to reach the next phase's `min_age`.

Other steps trigger asynchronous operations and wait for completion, such as shard migration or force merge. Therefore, an index staying on the same step for a period does not necessarily indicate an error.

By default, ILM polls roughly every 10 minutes. An operation can take multiple poll cycles to traverse all steps. Do not diagnose an error solely because state did not change within a few seconds.

### 2.2. Steps execute sequentially

ILM does not skip prior actions merely because a later phase's `min_age` has passed. If an index stalls on migration, it may pass the expected delete phase timestamp without being deleted. Track both index age and current step.

## 3. Checking ILM health at the cluster level

Start with ILM plugin status:

```http
GET _ilm/status
```

The response includes `operation_mode`, typically:

| Value | Meaning |
|---|---|
| `RUNNING` | ILM is active |
| `STOPPING` | ILM is stopping |
| `STOPPED` | ILM has stopped |

If ILM is `STOPPED`, policies stop advancing. Investigate why ILM was stopped and who initiated it before deciding to restart it.

### 3.1. ILM health report

On versions supporting the Health API:

```http
GET _health_report/ilm
```

The health report flags stagnating indices—indices stuck in an action/step longer than configured thresholds. Related settings include:

- `health.ilm.max_retries_per_step`
- `health.ilm.max_time_on_action`
- `health.ilm.max_time_on_step`

Default thresholds depend on version and cluster configuration. The health report highlights areas needing attention; the Explain API remains the place to inspect per-index details.

### 3.2. Distinguishing ILM status from cluster health

A `green` cluster does not guarantee every index completed its lifecycle on schedule. A `yellow` cluster also does not automatically mean ILM stopped. Inspect:

- Cluster health and shard state.
- ILM operation mode.
- ILM health report.
- Explain lifecycle state for specific indices.

## 4. Using the Explain API to inspect index status

The primary API for investigating an index:

```http
GET orders-000042/_ilm/explain
```

Add `human` for human-readable timestamps and durations:

```http
GET orders-000042/_ilm/explain?human
```

To find failing indices cluster-wide, including hidden indices:

```http
GET _all/_ilm/explain?human=true&expand_wildcards=all&only_errors=true
```

To filter indices managed by ILM:

```http
GET _all/_ilm/explain?human=true&expand_wildcards=all&only_managed=true
```

`only_errors` filters managed indices currently in an error state or retrying a failed step. `only_managed` returns only indices with `managed: true`. Check parameter support for your running Elasticsearch version.

### 4.1. Key fields

| Field | Meaning |
|---|---|
| `managed` | Whether the index is managed by ILM |
| `unmanaged_reason` | Reason the index is unmanaged, when `managed` is false |
| `policy` | Name of the policy attached to the index |
| `lifecycle_date` | Timestamp anchor used to calculate lifecycle age |
| `age` | Current lifecycle age |
| `phase` | Active phase |
| `action` | Current action |
| `step` | Current step |
| `failed_step` | Most recent failing step when in error state |
| `step_info` | Additional details about the step or error |
| `is_auto_retryable_error` | Indicates whether the error is auto-retryable |
| `failed_step_retry_count` | Number of times the failing step was retried |
| `phase_execution` | Cached policy phase definition for this index |

### 4.2. Example of a healthy running index

Abbreviated response:

```json
{
  "indices": {
    "orders-000042": {
      "index": "orders-000042",
      "managed": true,
      "policy": "orders-retention",
      "age": "8.2d",
      "phase": "warm",
      "action": "migrate",
      "step": "check-migration",
      "phase_execution": {
        "policy": "orders-retention",
        "phase_definition": {
          "min_age": "7d",
          "actions": {
            "migrate": {},
            "readonly": {}
          }
        },
        "version": 4
      }
    }
  }
}
```

The index is in `warm/migrate/check-migration`. This step may be waiting for shards to relocate to the matching tier. Inspect allocation and wait duration before concluding it is an error.

### 4.3. Unmanaged indices

If `managed` is `false`, the response includes `unmanaged_reason`. A common cause is that the index lacks `index.lifecycle.name`.

Check settings:

```http
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
```

If the index should be managed by ILM, verify the policy name, the template applied at index creation, and whether lifecycle settings were actually written to the index.

## 5. Reading ERROR state and step_info

When ILM hits an error it cannot resolve in the current step, the Explain API may return:

```json
{
  "indices": {
    "orders-000042": {
      "index": "orders-000042",
      "managed": true,
      "policy": "orders-retention",
      "phase": "warm",
      "action": "shrink",
      "step": "ERROR",
      "failed_step": "shrink",
      "step_info": {
        "type": "illegal_argument_exception",
        "reason": "target shard count is incompatible with source shard count"
      },
      "is_auto_retryable_error": false,
      "failed_step_retry_count": 2,
      "phase_execution": {
        "policy": "orders-retention",
        "phase_definition": {
          "min_age": "7d",
          "actions": {
            "shrink": {
              "number_of_shards": 4
            }
          }
        },
        "version": 4
      }
    }
  }
}
```

Read the response in order:

1. `phase` and `action` show which operation group is executing.
2. `step: ERROR` confirms ILM recorded a failure.
3. `failed_step` identifies the step to investigate.
4. `step_info.type` and `step_info.reason` describe the latest cause.
5. `phase_execution.phase_definition` reveals the exact configuration the index is actually using.
6. `failed_step_retry_count` shows how many times the error was retried.

Do not read only the latest policy and assume that is what is running. Compare the current policy against `phase_execution` in the Explain API.

### 5.1. When is step_info absent?

`step_info` appears only when Elasticsearch has extra context to provide. For steps waiting on normal conditions, responses may omit error reasons. Check `phase/action/step` and `step_time` to distinguish normal waiting from failures.

### 5.2. Auto-retryable errors vs. errors needing intervention

Some errors are flagged `is_auto_retryable_error`, and ILM retries them automatically on each polling interval. Configuration errors or persistent unmet conditions keep failing until an operator fixes the root cause.

`failed_step_retry_count` may persist during retries and increment if the step fails again. Once the index recovers, transient error fields are removed from the response.

## 6. Procedure for investigating a stuck index

Follow these steps in order to avoid altering lifecycle state before understanding the cause.

### Step 1 — Confirm ILM is running

```http
GET _ilm/status
GET _health_report/ilm
```

If ILM is stopped, find out why and check change history. If ILM is running, inspect the specific index.

### Step 2 — Retrieve Explain state

```http
GET orders-000042/_ilm/explain?human
```

Note `policy`, `managed`, `age`, `phase`, `action`, `step`, `step_time`, and `phase_execution`. If the index is unmanaged, investigate settings or templates instead of retrying.

### Step 3 — Classify the state

| State | Interpretation | Action |
|---|---|---|
| `managed: false` | Index is not managed by ILM | Read `unmanaged_reason`, check policy settings/template |
| `step: ERROR` | Step failed | Read `failed_step` and `step_info` |
| `check-rollover-ready` | Likely waiting on rollover conditions | Check size/age/doc count and write alias |
| `complete/complete` | Likely waiting for next phase `min_age` | Check `age`, `lifecycle_date`, and policy |
| `check-migration` | Likely waiting on shard allocation/recovery | Check data tiers, allocation, and cluster capacity |
| Other step unchanged for long | Likely waiting on async task | Check tasks, shard recovery, logs, and execution time |

### Step 4 — Verify the policy actually executing

```http
GET _ilm/policy/orders-retention
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
GET orders-000042/_ilm/explain
```

Compare the current policy, index settings, and `phase_execution.phase_definition`. The current policy may have been edited while the index still holds a cached snapshot of its active phase.

### Step 5 — Find the underlying cause

Depending on the step, check:

- Rollover: alias, write index, index name, rollover conditions.
- Migrate: tier nodes, allocation rules, shard recovery, disk space.
- Shrink: primary shard count, shard allocation, read-only/closed state per action requirements.
- Force merge: running tasks, disk, and I/O.
- Delete: phase conditions, snapshot wait, and delete permissions.
- All actions: policy existence, policy editor permissions, cluster resources, and logs.

### Step 6 — Fix the root cause

Fix the policy, alias, template, node capacity, permissions, or cluster issue based on evidence. Do not call retry repeatedly while nothing has changed.

### Step 7 — Retry or wait for ILM auto-retry

After remediation, wait for the polling interval or call the Retry API for the index in `ERROR`. Then run the Explain API to verify the step clears the error.

## 7. Retrying a lifecycle step after fixing the error

The Retry API reruns the failed step for an index in `ERROR` state:

```http
POST /orders-000042/_ilm/retry
```

The API returns `acknowledged` when the retry request is accepted. That does not mean the entire lifecycle finished. Use the Explain API to monitor subsequent steps.

### 7.1. Automatic retries

ILM automatically retries indices in error state on each polling interval. On each retry:

- `step` resets to the active step description.
- `failed_step` is cleared while retrying.
- `is_auto_retryable_error` may still appear.
- `failed_step_retry_count` is retained and increments if the failure recurs.

Once the index recovers, transient error fields are removed.

### 7.2. When should you call the Retry API?

- The root cause has been resolved.
- Explain API confirms the index is at `step: ERROR`.
- Policy definitions and index state have been verified.
- Dependencies such as aliases, allocation, or permissions are ready.

Never call the Retry API to force an index past a step waiting normally on conditions. Retry is strictly for failed steps.

### 7.3. Verifying after retry

Run:

```http
GET orders-000042/_ilm/explain?human
```

Verify:

- `step` is no longer `ERROR`.
- `failed_step` disappears once recovery completes.
- `step_time` updates.
- The index advances to the next step/action or completes the phase.
- No new errors appear in `step_info`.

If the index immediately returns to `ERROR`, inspect the new `step_info`. The original cause may not be fully resolved or a subsequent failure occurred.

## 8. Policy updates and cached phase definitions

ILM caches phase definitions in index metadata upon entering a phase. This protects indices from policy edits that would prevent completing the current phase.

When a policy is updated:

- Policy version increments.
- Safe updates may propagate into cached phase definitions.
- Unsafe changes take effect when the index enters its next phase.
- Changes to `min_age` are not propagated backward into cached phase definitions of indices already in that phase.

For example, suppose a policy initially lets indices enter warm immediately upon rollover. Later you change `warm.min_age` to `7d`. Indices already in warm do not rewind to wait another 7 days; indices entering warm after the update adopt the new definition.

### 8.1. Updating a policy

Example changing rollover and retention conditions:

```http
PUT _ilm/policy/orders-retention
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "25gb",
            "max_age": "7d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "migrate": {},
          "readonly": {}
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

This API replaces the current policy definition and increments the version. Before running `PUT`, save the existing policy and assess impacts on all linked indices and templates.

### 8.2. Do not edit system policies arbitrarily

Elasticsearch may ship managed policies for logs/metrics integrations. Avoid editing managed policies such as `logs@lifecycle` or `metrics@lifecycle` directly. If custom behavior is needed, create a custom policy and attach it to the right templates/indices.

### 8.3. When to switch an index's policy?

If an index needs a different lifecycle, you can switch it to another policy. The index completes its active phase using the cached definition of the old policy, then uses the new policy when entering the next phase. Before switching, check the running phase/action and evaluate potential side effects.

Never delete a policy still referenced by indices before migrating those indices or confirming the policy stays present.

## 9. Understanding age and min_age properly

`min_age` is the waiting duration before an index becomes eligible for a given phase/action. The age anchor depends on how the index was created and rolled over.

| Scenario | Typical age anchor |
|---|---|
| Index not rolled over | Index creation time |
| Index rolled over by ILM | Rollover time |
| `index.lifecycle.origination_date` set | Configured origination date |
| `index.lifecycle.parse_origination_date` used | Date parsed from index name per configured format |

Example policy with warm `min_age: 7d`:

- If the index rolled over, warm becomes eligible 7 days after rollover time.
- If the index never rolled over, age may be counted from creation date.
- If an origination date is used, the age anchor can differ from both creation date and rollover time.

### 9.1. Reading lifecycle_date and age

The Explain API returns `lifecycle_date` and `age`. Use both fields to inspect the reference timestamp ILM is calculating from. Do not manually calculate from Kibana's index creation date and assume ILM is broken when the index rolled over or uses an origination date.

### 9.2. Indices sitting at complete/complete

`phase: complete`, `action: complete`, `step: complete` can be a waiting state for the next phase. If `age` has not yet reached the next phase's `min_age`, this is normal behavior.

### 9.3. Impact of rollover

Rollover creates a new backing index and resets the old index's lifecycle age anchor to rollover time. This shifts when warm/cold/delete become eligible. When investigating delayed retention, inspect rollover history and `lifecycle_date`, not just `index_creation_date`.

### 9.4. Attaching a policy to pre-existing indices

When applying a policy to an older unmanaged index, `min_age` values may be evaluated against the original creation date. A long-lived index may already satisfy `min_age` for multiple phases immediately upon attachment, causing multiple actions to trigger in rapid succession.

Before bulk-applying a policy to existing indices:

- Check creation dates and `lifecycle_date`.
- Use a dedicated policy without a rollover action for older indices if needed.
- Adjust `min_age` or `index.lifecycle.origination_date` to match retention rules.
- Avoid triggering many concurrent force merges or shrinks if cluster capacity is constrained.

## 10. Investigating rollover failures

Rollover is a common source of misconfiguration when using aliases. Check:

```http
GET _cat/aliases/orders-write?v
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
GET orders-000042/_ilm/explain
```

For alias-based rollover, the index needs `index.lifecycle.rollover_alias`, the alias must point to the right index, and there must be exactly one write index.

### 10.1. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Rollover alias does not exist | Wrong setting or alias not bootstrapped | Create alias and verify setting |
| Alias does not point to current index | Alias attached to wrong index | Check `_cat/aliases` and fix membership |
| Multiple write indices | More than one index has `is_write_index: true` | Designate exactly one write index |
| Duplicate alias declared in template | Alias configured both in settings and template aliases section | Declare bootstrap alias once properly |
| Index name lacks numeric suffix | Name does not match rollover pattern | Use names like `orders-000001` |
| Rollover conditions unmet | `max_age`, `max_primary_shard_size`, `max_docs`, or `min_docs` unmet | Verify conditions; wait or tune policy as needed |

### 10.2. Checking alias bootstrap

Example initial index:

```http
PUT orders-000001
{
  "aliases": {
    "orders-write": {
      "is_write_index": true
    }
  },
  "settings": {
    "index.lifecycle.name": "orders-retention",
    "index.lifecycle.rollover_alias": "orders-write"
  }
}
```

If aliases are already declared in the template, avoid inconsistently re-declaring the same alias across both the template aliases section and bootstrap. Ensure subsequent indices remain managed by the rollover action.

### 10.3. Data streams and aliases

Data streams automatically manage backing indices and the write target, avoiding several alias bootstrap errors. If your workload fits append-only time-series data, consider data streams. Calling the Explain API on a data stream returns status for its backing indices.

## 11. Investigating migrate and data tier allocation failures

When ILM transitions an index to warm/cold/frozen, Elasticsearch must allocate shards onto nodes matching the tier or allocation rules. The `check-migration` step can wait on allocation and recovery.

Check nodes and roles:

```http
GET _nodes?filter_path=nodes.*.name,nodes.*.roles,nodes.*.attributes
GET orders-000042/_ilm/explain
GET _cluster/health/orders-000042?level=shards
```

If shards cannot allocate, use the Allocation Explain API:

```http
POST _cluster/allocation/explain
{
  "index": "orders-000042",
  "shard": 0,
  "primary": true
}
```

This API explains why a shard was or was not allocated to specific nodes. Inspect `deciders`, tier preferences, disk thresholds, node roles, and cluster constraints.

### 11.1. Common causes

- Cluster lacks nodes in the tier required by the index.
- Tier nodes exist but lack disk or shard capacity.
- Allocation filters or awareness rules exclude eligible nodes.
- Shard recovery or relocation is already in progress.
- Heavy cluster load is prolonging recovery.

### 11.2. Recovery steps

1. Identify the tier requested by the index.
2. Inspect node roles and allocation decisions.
3. Add matching nodes/capacity or adjust allocation rules per intended architecture.
4. Resolve disk watermarks and shard recovery issues.
5. Monitor Explain API until the migration step finishes.

Never alter allocation settings just to push ILM forward if doing so places data on a tier violating performance, durability, or cost requirements.

## 12. Permission errors when ILM executes actions

An easily overlooked detail: ILM executes actions under the permissions of the user who last modified the policy. A user with read access to call Explain API is not necessarily the user whose privileges execute actions.

If a policy was updated by a user lacking privileges, ILM can report `security_exception` when running shrink, migrate, delete, or other privileged actions.

Check:

- Who created or last updated the policy?
- Does that user hold the index privileges required by every action in the policy?
- Was a policy edited by a temporary account or an account whose roles were revoked?
- Is the action targeting a system index or a business index?

Fix by updating the policy using an account holding privileges appropriate for all actions under the cluster's security model. Never grant overly broad `all` permissions just to silence errors; determine minimum necessary privileges.

## 13. Missing policy errors and unmanaged indices

An index may reference a deleted policy or have a typo in the policy name. The Explain API typically reports a missing policy reference or an unmanaged index.

Check the policy:

```http
GET _ilm/policy/orders-retention
```

Check index settings:

```http
GET orders-000042/_settings?filter_path=*.settings.index.lifecycle
```

Cases to distinguish:

| Case | Resolution |
|---|---|
| Index lacks `index.lifecycle.name` | Attach policy following procedure for existing indices |
| Setting points to misspelled policy name | Fix the reference or create the properly named policy |
| Policy was deleted while index still references it | Restore a compatible policy or switch the index to a tested policy |
| Template fails to attach policy to new indices | Fix index template and verify template priority order |
| Index already carries a different policy | Decide explicitly whether to switch policies or keep the current one |

Never delete and recreate an index solely to fix a policy reference when the index contains data to retain. Before switching policies, inspect the active phase and cached definition.

## 14. Disk watermarks, circuit breakers, and cluster resources

ILM actions can fail due to cluster resource exhaustion:

| Error | Meaning | Resolution |
|---|---|---|
| High disk watermark | Node nearly out of disk | Add storage, purge data by plan, or address rollover/tier capacity |
| Circuit breaker | Cluster rejects operations exceeding resource limits | Reduce heap/request pressure, investigate workload |
| Rejected execution | Thread pool or queue saturated | Lower concurrency, wait for backlog drain, inspect thread pools |
| Shard unavailable | Shard needed for action is not ready | Investigate cluster health, allocation, and recovery |
| Snapshot wait | Delete action waiting on snapshot policy completion | Check SLM policy, snapshot repository, and snapshot status |

ILM does not replace capacity management. Even a sound retention policy can fail to delete data on time if indices stall on earlier actions or deletes wait on snapshots.

### 14.1. Checking cluster and snapshots

```http
GET _cluster/health?pretty
GET _cat/allocation?v
GET _cat/shards/orders-000042?v
GET _slm/status
GET _slm/policy
```

Pick the API relevant to the failing action. You do not need to run every command if Explain API already pinpoints the cause.

## 15. Interventions requiring caution

### 15.1. Do not use the move API as a skip button

Elasticsearch offers an API to move an index to a different lifecycle step. This is an advanced API because it can bypass actions, break policy assumptions, or leave indices in unsafe states.

Consider it only after reading Explain API, the policy, and index metadata, understanding exact current/next steps, preparing a recovery plan, and evaluating side effects. In rare cases where a policy change causes an index to stagnate, follow official diagnostic procedures before using the move API.

### 15.2. Do not remove a policy just to clear ERROR state

The remove policy API strips ILM metadata from an index regardless of which phase/action the index is in. If an action temporarily closed the index for force merge or is mid-operation, removing the policy can strand the index in an unwanted state.

Remove a policy only when the actual goal is stopping ILM management on that index and you have verified its resulting state. Never use it as a substitute for retrying or fixing errors.

### 15.3. Do not stop/start ILM to fix step errors

Stopping ILM affects every managed index across the cluster. Restarting it does not fix misconfigured aliases, policies, allocations, or permissions. Use Explain API and fix the underlying cause first; stop/start ILM only for explicit, controlled operational reasons.

## 16. Distinguishing Index Lifecycle Management and Data Stream Lifecycle

Elasticsearch provides two distinct lifecycle mechanisms:

| Mechanism | Scope | Status explain API |
|---|---|---|
| Index Lifecycle Management (ILM) | Indices and ILM-managed data stream backing indices | `GET /<index>/_ilm/explain` |
| Data Stream Lifecycle (DLM) | Retention and lifecycle configured directly on data streams | `GET /<data-stream>/_lifecycle/explain` |

Do not call the wrong API. If a data stream uses Data Stream Lifecycle, `/_ilm/explain` is not the primary API to read its lifecycle policy. If the stream uses ILM, Explain API returns status for its backing indices.

Example:

```http
GET metrics-system.process-default/_ilm/explain
GET metrics-system.process-default/_lifecycle/explain
```

Pick the endpoint matching the actual configured lifecycle mechanism. Data Stream Lifecycle APIs are supported from Elasticsearch 8.11+; capabilities and response fields vary by version. With DLM, also check `include_defaults` when viewing default values.

## 17. Incident recovery runbook for ILM

When alerted that an index is not progressing, follow this runbook:

```text
1. Check _ilm/status.
2. Check _health_report/ilm.
3. Call <index>/_ilm/explain.
4. Identify managed, policy, age, phase/action/step.
5. If step is ERROR: read failed_step and step_info.
6. Read phase_execution to see the policy snapshot.
7. Check action-specific root causes:
   - rollover: alias and conditions
   - migrate: tier and allocation
   - shrink/forcemerge: shard state and resources
   - delete: min_age, snapshots, and permissions
8. Fix the root cause.
9. Wait for auto-retry or call <index>/_ilm/retry.
10. Re-call Explain API and verify step progression.
11. Monitor the index to its expected phase/action.
12. Document root cause, remediation, and recovery timestamp.
```

### 17.1. Information to record in incidents

- Index/data stream and policy name.
- Elasticsearch version.
- `phase`, `action`, `step`, `failed_step`.
- `step_info.type` and `step_info.reason`.
- `phase_execution.version` and phase definition.
- `failed_step_retry_count`.
- Cluster health, allocation, and disk state at failure time.
- Last user who updated the policy and related changes.
- Remediation steps, retry timestamp, and post-retry outcome.

Do not dump entire cluster states or sensitive payloads into incident logs unnecessarily. Record only fields needed to reproduce decisions.

## 18. Tracking lifecycle history and configuring alerts

Explain API provides a point-in-time snapshot. When you need to know which steps an index passed through, past errors, and when errors occurred, use the ILM history index.

### 18.1. ILM history index

ILM records action history into indices matching `ilm-history-*` when `indices.lifecycle.history_index_enabled` is enabled. This setting is enabled by default in supported configurations.

Check the setting:

```http
GET _cluster/settings?include_defaults=true&filter_path=*.indices.lifecycle.history_index_enabled,defaults.indices.lifecycle.history_index_enabled
```

In Kibana, create a data view matching `ilm-history-*`. On some versions you may see patterns like `ilm-history-7`. Useful fields for investigation:

- `index`
- `policy`
- `state.phase`
- `state.action`
- `state.step`
- `success`
- `error_details`

Exact history index names and mappings can vary by version. Do not hard-code history index suffixes in applications when a pattern works.

### 18.2. Using history to find self-recovered errors

An index may no longer report `ERROR` because ILM retried and succeeded. The live Explain API then omits transient error fields. The history index helps trace prior executions and determine:

- Which step failed.
- Whether the error recurred repeatedly.
- Whether action durations spiked abnormally.
- Whether indices frequently waited on migrations or snapshots.

The history index is valuable for post-incident reviews and audits. If longer history retention is needed, configure history data retention to match operational and compliance requirements.

### 18.3. Combining history and cluster logs

ILM history logs structured summaries. Elasticsearch cluster logs provide deeper operational detail. Filter logger `org.elasticsearch.xpack.ilm.IndexLifecycleRunner` to inspect periodic ILM activity.

Combine:

1. Health report to spot issues.
2. Explain API to view current state.
3. ILM history to inspect timelines.
4. Cluster logs to trace execution details and causes.

## 19. Production monitoring and alerting

Maintain dedicated dashboards or alerts for ILM rather than watching overall cluster health alone.

### 19.1. Metrics to track

| Metric | Meaning |
|---|---|
| Unexpected `managed: false` indices | Policy/template not applied |
| Indices with `step: ERROR` | Lifecycle error needing investigation |
| `failed_step_retry_count` | Recurring failures and retries |
| `stagnating_indices` | Indices stuck in a step beyond thresholds |
| Time spent per phase/action/step | Detect slow actions |
| Failed rollovers | Alias/condition/template errors |
| Long-waiting migrations | Tier/allocation/capacity issues |
| Oldest undeleted index age | Risk of missed retention schedule |
| Failed events in ILM history | Errors that occurred even if later recovered |

### 19.2. Recommended alerts

- A new index enters `ERROR`.
- `stagnating_indices` increases or exceeds threshold.
- ILM operation mode leaves `RUNNING` outside maintenance windows.
- Rollover fails to occur within expected timeframe.
- An index exceeds retention deadline without reaching delete phase.
- ILM history logs repeated errors for the same policy/action.
- Migration or snapshot wait lasts unusually long.

Alerts should link to actionable details: index, policy, phase/action/step, failed step, error reason, and dashboard/Explain API links.

### 19.3. Do not alert solely because a step is waiting

`check-rollover-ready` and `complete/complete` can be normal waiting states. Combine time in step, index age, policy conditions, and health reports before firing alerts. Overly sensitive alerts generate false positives and cause on-call fatigue.

## 20. Java API Client integration

The Java API Client provides methods corresponding to Explain Lifecycle and Retry APIs. The following example checks state first and issues a retry only when the index is at `ERROR` and the caller confirms the cause was resolved:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import java.io.IOException;

public class IlmRecoveryService {
    private final ElasticsearchClient client;

    public IlmRecoveryService(ElasticsearchClient client) {
        this.client = client;
    }

    public boolean retryAfterRemediation(
            String index,
            boolean remediationConfirmed) throws IOException {

        if (!remediationConfirmed) {
            throw new IllegalStateException(
                "Resolve the ILM failure before retrying"
            );
        }

        var explain = client.ilm().explainLifecycle(e -> e.index(index));
        var state = explain.indices().get(index);

        if (state == null || !"ERROR".equals(state.step())) {
            return false;
        }

        var retry = client.ilm().retry(r -> r.index(index));
        return retry.acknowledged();
    }
}
```

This is a typed client example; check method names, response models, and packages against your project's Elasticsearch Java API Client version. `acknowledged` confirms only that the retry request was accepted, not that lifecycle finished. Call the Explain API afterward to monitor progress.

### 20.1. API permissions

Application accounts require matching privileges:

- Explain lifecycle requires index metadata view and ILM management privileges per API/version.
- Retry lifecycle requires `manage_ilm` on the target index.
- Reading policies requires corresponding ILM read/manage privileges.

Do not grant retry permissions to read-only dashboards. Separate monitoring roles from operational recovery roles to prevent out-of-process retries.

## 21. Organizing Spring services

In Spring Boot, separate state monitoring, root-cause classification, and retry execution:

- `IlmStatusMonitor`: reads ILM status, health report, and Explain API.
- `IlmIncidentClassifier`: classifies transient steps, `ERROR`, and unmanaged indices.
- `IlmPolicyInspector`: reads policies along with `phase_execution`.
- `IlmRecoveryService`: calls retry only after confirming remediation.
- `IlmHistoryMonitor`: queries history and emits alerts.

Example scheduled service detecting failing indices:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import java.io.IOException;

@Service
public class IlmStatusMonitor {
    private final ElasticsearchClient client;

    public IlmStatusMonitor(ElasticsearchClient client) {
        this.client = client;
    }

    @Scheduled(fixedDelay = 60000)
    public void inspectFailedIndices() throws IOException {
        var response = client.ilm().explainLifecycle(e -> e
            .index("orders-*")
            .onlyErrors(true)
        );

        response.indices().forEach((index, state) -> {
            // Publish an alert with index, policy, phase, action,
            // step, failedStep, and stepInfo.
            // Do not retry automatically from this monitoring job.
        });
    }
}
```

Examples require configuring privileges, schedulers, and response models per your Java API Client version. In production, consider paginating or scoping index patterns if the cluster holds large numbers of indices.

Do not combine monitoring with auto-retry. Monitoring detects issues and gathers evidence; recovery services trigger retries only after causes are fixed and explicit operational decisions are made.

## 22. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Index missing from Explain result | Wildcard excludes hidden indices or wrong name | Use exact index name or `expand_wildcards=all` |
| `managed` is `false` | Missing policy or policy setting not applied | Read `unmanaged_reason`, inspect index settings/templates |
| `step` stays `check-rollover-ready` | Conditions unmet or wrong alias | Check rollover conditions, alias, and write index |
| `step` is `complete/complete` | Next phase `min_age` not yet met | Check `age`, `lifecycle_date`, and cached phase definition |
| `step` is `ERROR` | Action failed | Read `failed_step` and `step_info`, fix cause, then retry |
| `phase_execution` differs from new policy | Index uses cached phase definition | Determine which edits apply only on the next phase |
| `check-migration` drags on | Tier nodes missing or shards cannot allocate | Use Allocation Explain API and check capacity |
| Rollover reports invalid alias | Wrong alias, duplicates, or multiple write indices | Fix bootstrap/template and alias membership |
| `security_exception` | Policy editor lacked required privileges | Update policy using an account with proper privileges |
| `policy does not exist` | Index references deleted or misspelled policy | Restore policy or switch to a valid policy |
| Disk watermark/circuit breaker | Cluster short on resources | Resolve disk/heap/workload before retrying |
| Index not deleted despite age | Prior step incomplete or delete awaiting snapshot | Investigate sequential steps, SLM, and `min_age` |
| Retry acknowledged yet index fails again | Step failed again or new error appeared | Call Explain API and inspect new `step_info` |
| Missing older error history | History index disabled, deleted, or retention too short | Check `indices.lifecycle.history_index_enabled` and history retention |

## 23. ILM operations checklist

**Status and diagnostics**

- Is ILM operation mode `RUNNING`?
- Does the ILM health report show stagnating indices?
- Checked `managed`, `unmanaged_reason`, `policy`?
- Read phase/action/step and timestamps?
- Inspected `failed_step`, `step_info`, and retry count?
- Read `phase_execution` instead of checking only the latest policy?

**Policy and lifecycle age**

- Does the policy exist and attach to the right index/template?
- Do policy changes apply immediately or only at the next phase?
- Is `min_age` anchored to rollover, creation, or origination date?
- Are the rollover alias and write index accurate?
- Did actions in prior phases finish?

**Cluster and permissions**

- Do tier nodes and shard allocation meet requirements?
- Are disk watermarks, heap, and thread pools healthy?
- Are snapshot repositories/SLM healthy if delete awaits snapshots?
- Does the last policy editor hold privileges for every action?

**Recovery and monitoring**

- Was the root cause resolved before retrying?
- Is retry called only when the index is in `ERROR`?
- Verified step progression after retry?
- Are alerts configured for errors, stagnation, and retention delays?
- Are ILM history and cluster logs retained long enough for investigations?
- Are move/remove/stop APIs gated as advanced operations?

## 24. Hands-on exercises and self-check questions

### Exercise 1 — Reading the Explain API

1. Create a policy with hot rollover, warm migrate, and delete.
2. Attach the policy to a lab index.
3. Call the Explain API and record `managed`, `policy`, `phase`, `action`, `step`, and `age`.
4. Wait for the index to meet rollover conditions.
5. Explain why the step can stay at `check-rollover-ready` before conditions are met.

### Exercise 2 — Triggering and fixing an ILM error

Create a shrink policy with an invalid target shard count for a lab index. Observe `step: ERROR`, `failed_step`, `step_info`, and `phase_execution`. Fix the policy to a valid value, then wait for auto-retry or call the Retry API. Confirm the index leaves `ERROR`.

### Exercise 3 — Verifying policy caching

1. Let an index enter the warm phase.
2. Update warm `min_age`.
3. Read the policy and `phase_execution`.
4. Compare an index already in warm with a new index entering warm after the edit.
5. Explain which changes apply immediately and which apply later.

### Exercise 4 — Investigating rollover aliases

Create an index missing `index.lifecycle.rollover_alias` and observe the failure. Add the proper alias, ensure only one write index exists, and retry. Repeat with a data stream to compare bootstrap workflows.

### Exercise 5 — Investigating migrate

Create an allocation rule preventing shards from entering the target tier. Use the Allocation Explain API to find the blocking decider. Restore valid nodes/tiers or rules and observe ILM resume.

### Exercise 6 — History monitoring

Create an `ilm-history-*` data view displaying index, policy, phase, action, step, success, and error details. Create an alert on error events. Compare history against Explain API after the index recovers.

### Questions

1. Why is `check-rollover-ready` not necessarily an error?
2. What does the Explain API show that the Get Policy API does not?
3. Does `step_info` always appear?
4. How do `failed_step` and `step` differ when an index is in `ERROR`?
5. When does ILM auto-retry?
6. When should you call `POST /<index>/_ilm/retry`?
7. Why do policy updates not always apply to the current phase?
8. From what point is `min_age` calculated when an index has rolled over?
9. How do you distinguish ILM from Data Stream Lifecycle?
10. Why can ILM report a security exception even when the API caller has retry privileges?
11. Why should you avoid using move/remove policy as routine error fixes?
12. Which metrics should you monitor to detect delayed retention?

## 25. Official references

- [Index Lifecycle Management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management): ILM overview and policies.
- [Explain lifecycle API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/explain-lifecycle): reading lifecycle state and phase execution.
- [Retry lifecycle policy API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ilm-retry): retrying failed steps.
- [Fix ILM errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/index-lifecycle-management-errors): rollover, migrate, permission, disk, and policy errors.
- [Update or switch ILM policy](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/policy-updates): policy versioning and cached phase definitions.
- [ILM phases and actions](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/index-lifecycle): phase transitions and action sequences.
- [ILM settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/index-lifecycle-management-settings): poll interval and history index.
- [Data Stream Lifecycle explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-explain-data-lifecycle): Data Stream Lifecycle state.
- [Monitor ILM with the history index](https://www.elastic.co/blog/elasticsearch-index-lifecycle-management-history-index): step history and alerting.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): integrating ILM APIs in Java.

**Key takeaway:** When an index fails to progress, inspect the Explain API to see the policy, age, phase/action/step, and actual running phase definition. Distinguish condition-waiting steps from `ERROR`; read `step_info` and fix the root cause before retrying. Policy phases are cached, so changes to `min_age` or actions do not always apply retroactively to indices already in that phase. Monitor health reports and ILM history to catch failures, verify recovery, and ensure retention executes on schedule.
