# Distinguishing Elasticsearch ILM from OpenSearch Policy Tools

## Objectives

Jaeger stores traces in indices that can grow continuously with traffic and time. Without index lifecycle management, clusters accumulate stale data, waste disk space, and inflate snapshot, recovery, and query costs. Both Elasticsearch and OpenSearch offer mechanisms to manage indices automatically by age, size, or document count, yet they use two different policy systems:

- **Index Lifecycle Management (ILM)** is Elasticsearch's built-in lifecycle system, using standard phases such as `hot`, `warm`, `cold`, `frozen`, and `delete`.
- **Index State Management (ISM)** is OpenSearch's index lifecycle plugin, using operator-defined states, actions, and transitions.

In Jaeger v2, both Elasticsearch and OpenSearch are supported storage backends. However, lifecycle integration must not be treated as a single configuration copyable verbatim between the two products. Jaeger documents rollover integration with Elasticsearch ILM; OpenSearch ISM is a separate mechanism on the OpenSearch side and must be configured according to actual index patterns, aliases, and OpenSearch versions.

After this lesson, you will be able to:

- Distinguish ILM and ISM in terms of model, APIs, state transitions, and configuration.
- Understand rollover, retention, read-only, snapshot, and delete at the index level.
- Configure an example ILM policy for Elasticsearch and an ISM policy for OpenSearch.
- Identify whether Jaeger creates daily indices or uses read/write aliases.
- Apply policies to the appropriate span, service, and dependency indices.
- Prevent Jaeger index cleaner, cron rollover, and lifecycle policies from concurrently managing the same index.
- Inspect policy execution, aliases, and retention failures without unexpectedly losing traces.

## Why Does Jaeger Need Index Lifecycle Management?

Jaeger writes spans to the storage backend to serve queries by Trace ID, service, operation, time, and tags. With Elasticsearch/OpenSearch, data is organized into indices. Under continuous ingestion, document counts and index sizes grow steadily.

Lifecycle policies usually address three needs:

1. **Rollover:** shift writes to a new index when the current index reaches age, size, or document-count thresholds.
2. **Optimizing older indices:** transition to lower write activity, set read-only, reduce replicas, or force merge when appropriate.
3. **Retention:** delete indices once their retention window expires.

Lifecycle policies operate at the index level. When a delete action runs, all data in that index is deleted. If an index holds one day of spans, the policy does not delete individual spans by timestamp; it deletes the entire index when index conditions are satisfied.

Jaeger often manages multiple index groups such as span, service, and dependency indices. Prefixes, date layouts, rollover strategies, and aliases depend on storage configuration. Therefore, check actual index names before creating patterns. Do not assume every deployment uses the same prefix or index strategy.

## Two Different Policy Models

### Elasticsearch ILM: Fixed Phases

ILM manages indices through standard phases:

| Phase | Typical purpose |
|---|---|
| `hot` | Index is actively written and frequently queried; eligible for rollover |
| `warm` | Index receives fewer writes yet remains queried; can set read-only, shrink shards, or force merge |
| `cold` | Rarely queried data, optionally moved to cheaper hardware |
| `frozen` | Very rarely queried data, optionally using searchable snapshots depending on deployment capabilities |
| `delete` | Deletes the index once retention expires |

An ILM policy declares the phases to use, `min_age`, and actions within each phase. Elasticsearch orchestrates execution order via the lifecycle engine. Operators do not invent arbitrary state names as in ISM.

ILM fits when a lifecycle follows standard data progression: hot writes, reduced access, cold storage, and deletion. Phases and actions are defined by Elastic and subject to cluster version compatibility limits.

### OpenSearch ISM: Custom State Machine

ISM uses an operator-defined state machine. A policy consists of:

- **States:** the current state of an index, e.g., `hot`, `warm`, `delete`.
- **Actions:** operations executed when an index enters a state, such as rollover, read-only, snapshot, force merge, or delete.
- **Transitions:** conditions for moving to the next state, such as index age or document count.
- **ISM template:** pattern and priority rules to auto-attach the policy to new indices.

An index occupies one state at a time. Actions within a state execute in declared order; once complete, ISM evaluates transitions to advance to the next state. Operators can name states and transitions to match custom workflows.

ISM runs via a periodic job. According to current OpenSearch documentation, the job runs every 5 minutes by default; if cluster health is `red`, ISM pauses job execution. Consequently, an index hitting a threshold does not necessarily roll over or get deleted instantaneously.

## Comparing ILM and ISM

| Criterion | Elasticsearch ILM | OpenSearch ISM |
|---|---|---|
| Product | Elasticsearch | OpenSearch |
| Mechanism | Built-in lifecycle engine | Index State Management plugin |
| Model | Standard phases: hot, warm, cold, frozen, delete | Custom policy-defined states |
| Stage progression | `min_age` and phase/action order | Transition conditions like age, size, or doc count |
| Policy API | `/_ilm/policy/...` | `/_plugins/_ism/policies/...` |
| Attaching to new indices | Index template with lifecycle settings or data streams | `ism_template` inside the policy |
| Rollover alias | `index.lifecycle.rollover_alias` when using aliases | `plugins.index_state_management.rollover_alias` |
| Inspecting progress | `/_ilm/explain/{index}` | `/_plugins/_ism/explain/{index}` |
| Customization level | Bound to ILM-supported phases and actions | More flexible custom states/actions/transitions |

Both mechanisms solve similar operational needs, yet their policy JSON, setting names, APIs, and semantics are not directly compatible. Do not simply change `/_ilm` to `/_plugins/_ism` and keep the same policy body.

## Rollover and Aliases Are Essential Prerequisites

Rollover creates a new index so Jaeger can keep writing without growing a single index forever. With alias-based setups, two aliases are commonly configured:

- **Write alias:** points to the index receiving new data.
- **Read alias:** points to the indices that must be queried.

Illustrative Jaeger names are `jaeger-span-write` and `jaeger-span-read`. Actual names depend on the index initializer or prefix configuration.

When rollover succeeds:

1. The old index becomes a rolled-over index.
2. The write alias shifts to the new index.
3. The read alias continues covering older indices and updates to include the new index.
4. Queries keep reading historical data via the read alias; ingest writes via the write alias.

Alias-based rollover generally requires indices with incrementing numeric suffixes, e.g., `jaeger-span-000001`, and the alias must properly identify the write index. Date-named indices like `jaeger-span-2026-12-08` do not automatically conform to `-000001` alias rollover conventions.

If Jaeger uses daily/hourly indices, lifecycle policies can manage retention by pattern, but do not arbitrarily add a rollover action if Jaeger's index strategy does not use compatible aliases. To use rollover, switch Jaeger to the alias-based index strategy and initialize aliases/templates per version-specific instructions.

## Configuring Elasticsearch ILM for Jaeger

Jaeger v2.23 documents ILM integration for Elasticsearch. The workflow consists of creating a policy named `jaeger-ilm-policy`, initializing indices/aliases/templates with the Jaeger rollover initializer in ILM mode, and configuring Jaeger to use aliases and ILM.

### Creating the ILM Policy

The example policy below rolls over the active write index once it reaches a max age of 1 day, then deletes rolled-over indices after 30 days of retention:

```json
PUT _ilm/policy/jaeger-ilm-policy
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "rollover": {
            "max_age": "1d",
            "max_primary_shard_size": "30gb"
          },
          "set_priority": {
            "priority": 100
          }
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

`max_age` and `max_primary_shard_size` illustrate rollover conditions; tune them for your ingest rate, shard count, and index size. For policies with rollover, `min_age` in subsequent phases is measured from rollover time per ILM rules, not necessarily from original index creation. Thus `delete.min_age: 30d` in the example reflects time after rollover per ILM semantics.

### Initializing Indices and Aliases per Jaeger

Jaeger documentation instructs running the initializer with `ES_USE_ILM=true` after `jaeger-ilm-policy` exists:

```bash
docker run --rm --net=host \
  -e ES_USE_ILM=true \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  init http://elasticsearch:9200
```

The initializer creates index templates and initial indices for Jaeger data groups, sets up read/write aliases, attaches `index.lifecycle.name` and `index.lifecycle.rollover_alias`, and flags the appropriate write index for rollover. If archive storage is used, initialize it following archive-specific instructions.

After initialization, configure Jaeger's Elasticsearch storage with:

```yaml
elasticsearch:
  use_aliases: true
  use_ilm: true
  create_mappings: false
```

This is part of the storage backend configuration; exact nesting depends on the Jaeger v2 component configuration structure in use. `create_mappings: false` is crucial in this mode because the initializer already created the templates and mappings. Do not let Jaeger startup overwrite managed lifecycle templates.

When ILM manages rollover and retention, do not simultaneously run cron rollover, lookback, and index-cleaner against the same indices. Jaeger documentation states that ILM replaces the manual rollover/lookback/index-cleaner workflow.

## Configuring OpenSearch ISM for Jaeger Indices

OpenSearch ISM is an independent policy plugin. Jaeger v2 supports the OpenSearch storage backend, yet Jaeger v2.23 documentation explicitly details `use_ilm` for Elasticsearch; the OpenSearch page does not publish an equivalent Jaeger `use_ism` switch. Therefore, with OpenSearch, treat ISM as a lifecycle policy configured on the OpenSearch side and verify compatibility with the index/alias strategy Jaeger uses.

### Creating an ISM Policy

Example policy with `hot`, `warm`, and `delete` states:

```json
PUT _plugins/_ism/policies/jaeger-span-retention
{
  "policy": {
    "description": "Rollover and retain Jaeger span indices",
    "default_state": "hot",
    "states": [
      {
        "name": "hot",
        "actions": [
          {
            "rollover": {
              "min_size": "30gb",
              "min_index_age": "1d"
            }
          }
        ],
        "transitions": [
          {
            "state_name": "warm",
            "conditions": {
              "min_index_age": "7d"
            }
          }
        ]
      },
      {
        "name": "warm",
        "actions": [
          {
            "read_only": {}
          }
        ],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "30d"
            }
          }
        ]
      },
      {
        "name": "delete",
        "actions": [
          {
            "delete": {}
          }
        ],
        "transitions": []
      }
    ],
    "ism_template": {
      "index_patterns": ["jaeger-span-*"],
      "priority": 100
    }
  }
}
```

This is a sample policy; durations and sizes must align with retention, ingest rate, and capacity. `ism_template` auto-attaches the policy to new indices matching the pattern. It does not auto-attach the policy to indices created before the template existed.

### Configuring the Rollover Alias

If an ISM policy includes a rollover action, indices need a valid rollover alias and numbered naming such as `jaeger-span-000001`. OpenSearch uses `plugins.index_state_management.rollover_alias` to identify the alias to roll over.

Example index template adding the setting and read alias:

```json
PUT _index_template/jaeger-span-lifecycle
{
  "index_patterns": ["jaeger-span-*"] ,
  "template": {
    "settings": {
      "plugins.index_state_management.rollover_alias": "jaeger-span-write"
    },
    "aliases": {
      "jaeger-span-read": {}
    }
  }
}
```

The bootstrap index needs the write alias marked `is_write_index: true`:

```json
PUT jaeger-span-000001
{
  "aliases": {
    "jaeger-span-write": {
      "is_write_index": true
    },
    "jaeger-span-read": {}
  }
}
```

In an actual Jaeger deployment, aliases and index templates must match the prefix/alias names Jaeger uses for both writing and querying. Do not create duplicate templates that conflict with Jaeger-provided mappings. If Jaeger uses an initializer to create aliases/templates, inspect and extend them in a supported way rather than creating competing configurations.

### Attaching Policies to Existing Indices

`ism_template` applies only to new indices. To manage older indices, use the add-policy API or the Index Management UI:

```json
POST _plugins/_ism/add/jaeger-span-000001
{
  "policy_id": "jaeger-span-retention"
}
```

Verify the attached policy and index state before applying in bulk. Old indices might lack required aliases or rollover settings; if a policy transitions to a state with a rollover action, that action can fail.

## Special Considerations When Using Jaeger with OpenSearch

### Do Not Confuse API Compatibility with Lifecycle Compatibility

Jaeger shares a similar storage implementation between Elasticsearch and OpenSearch, and OpenSearch maintains API compatibility primarily aligned with Elasticsearch 7.10.2. This allows Jaeger to use compatible mappings and REST APIs, yet does not turn ILM into ISM. `_ilm/policy` is an Elasticsearch API; OpenSearch uses `_plugins/_ism`.

Do not assume setting Jaeger's `use_ilm: true` will automatically drive OpenSearch ISM. ISM requires policies, index templates, and aliases in OpenSearch syntax. Check documentation for your exact Jaeger/OpenSearch release and test in staging before deploying.

### Daily Indices vs. Alias Rollover

Jaeger can create daily/hourly indices such as `jaeger-span-2026-12-08`, or numbered indices rolled over via aliases such as `jaeger-span-000001`. Each strategy is managed differently:

| Strategy | Example index name | Appropriate management |
|---|---|---|
| Time-based | `jaeger-span-2026-12-08` | ISM/ILM manages retention by pattern; do not add rollover alias if Jaeger does not write via alias |
| Alias-based rollover | `jaeger-span-000001` | Rollover policy uses write alias and read alias |

If existing indices are daily, an ISM policy can set them read-only or delete them by age without necessarily using rollover. To let ISM perform rollover automatically, switch to alias-based naming and ensure Jaeger Query/ingester use the right aliases.

### Applying Policies to Each Index Group

Jaeger storage can create multiple index groups, such as:

- Span indices: contain detailed span data and typically grow fastest.
- Service indices: serve service/operation lists.
- Dependency indices or dependency data generated by a separate job, depending on architecture.
- Archive indices if archive storage is configured.

Do not attach a policy only to `jaeger-span-*` and assume all storage has retention. Identify the exact actual prefix of each group and decide retention independently. Service/dependency data may need a different lifecycle from spans; deleting them too early can leave certain views or queries without corresponding data.

## Choosing Retention and Rollover Thresholds

Rollover thresholds should be based on primary shard size, ingest rate, query patterns, and shard count. Do not choose a threshold merely because a doc example uses 30 GB. For traces, factor in span counts, attribute/event sizes, service counts, and shard overhead.

Retention should be grounded in:

- Incident investigation SLOs: how far back do operations teams need trace access?
- Organizational security and data retention regulations.
- Storage, snapshot, and replica costs.
- Query latency when indices grow too large or many tiny shards exist.
- Option to save critical traces to archive storage if needed beyond primary retention.

A policy can use `hot` for ingest, `warm` for read-only/force merge, and `delete` upon expiration. Snapshots are a separate backup mechanism; an ILM/ISM delete action does not automatically ensure backups exist. If data must be kept for audit or long-term investigations, configure a snapshot repository and run independent restore tests.

With Jaeger, effective retention granularity also depends on rollover frequency. Creating one index daily gives roughly daily retention granularity. Rolling over by size yields varying index ages; policies delete based on index age rather than purging individual spans by timestamp.

## Inspecting and Operating Policies

### Checking Elasticsearch ILM

```bash
curl -s http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy
curl -s 'http://elasticsearch:9200/_ilm/explain/jaeger-span-000001?human'
curl -s 'http://elasticsearch:9200/_cat/aliases/jaeger-span-*?v'
curl -s 'http://elasticsearch:9200/_cat/indices/jaeger-span-*?v'
```

`_ilm/explain` shows which policy manages an index, its current phase/step, and any errors. Inspect aliases to verify the write alias points to exactly one write index and the read alias includes all queryable indices.

### Checking OpenSearch ISM

```bash
curl -s http://opensearch:9200/_plugins/_ism/policies/jaeger-span-retention
curl -s 'http://opensearch:9200/_plugins/_ism/explain/jaeger-span-000001?show_policy=true'
curl -s 'http://opensearch:9200/_cat/aliases/jaeger-span-*?v'
curl -s 'http://opensearch:9200/_cat/indices/jaeger-span-*?v'
```

ISM explain indicates whether an index is managed, its policy, current state, active action, and latest error. If a policy stops executing, check cluster health; the ISM scheduler skips jobs when the cluster is `red`. Also verify policy template priority and index creation timestamps.

### Monitoring Impact on Jaeger

After enabling lifecycle policies, check both ingest and query paths:

1. Send a test trace over OTLP.
2. Confirm spans are written to the active write index.
3. Search for the trace in Jaeger Query via the read alias.
4. Trigger a rollover in staging and confirm Jaeger continues writing to the new index.
5. Confirm older traces remain queryable via the read alias.
6. Test the delete policy with test data and verify indices are deleted per retention.
7. Check service/operation search and dependency views if the backend uses separate indices.

Never test a delete policy against production indices just to observe the outcome. Use test indices and a snapshot/restore plan before enabling real retention.

## Common Troubleshooting Scenarios

| Symptom | Possible cause | What to check |
|---|---|---|
| Elasticsearch reports ILM policy not found | `jaeger-ilm-policy` not created or misspelled | Run `GET _ilm/policy/jaeger-ilm-policy` |
| ILM rollover does not occur | Missing write alias, alias lacks write index, or non-conforming index name | Check `index.lifecycle.rollover_alias` and `_cat/aliases` |
| Jaeger writes daily indices while policy expects alias | Jaeger still uses time-based index strategy | Check `use_aliases`, index naming, and storage config |
| OpenSearch ISM ignores new indices | `ism_template` pattern mismatch or policy created after index | Check policy template and create a new test index |
| ISM rollover reports missing alias | Missing `plugins.index_state_management.rollover_alias` or wrong write alias | Check index settings and alias write index |
| ISM policy does not run | Cluster `red`, scheduler/job error, or failed action | Check cluster health, ISM explain, and job history |
| Jaeger Query misses traces after rollover | Read alias omits new index or Query does not read alias | Check read alias and storage configuration |
| Indices deleted prematurely | Wrong `min_age`, rollover timestamp, or retention policy | Check policy, phase/state age, and index creation/rollover times |
| Old indices are not deleted | Policy not attached, transition unmet, or delete action error | Check explain and action errors |
| Jaeger mappings lost after custom template | Lifecycle template overrides or conflicts with Jaeger mappings | Compare template priorities, mappings, and initializer config |
| Some data groups outlive spans | Policy applied only to span indices | Check service/dependency/archive prefixes and separate policies |
| Traces vanish after delete | Lifecycle action deleted the entire index | Check retention, snapshots, and audit logs before changing policy |

Isolation workflow:

1. List actual indices, prefixes, aliases, and ages of each index.
2. Identify whether Jaeger uses time-based or alias-based index management.
3. Verify the policy is properly attached to both new and older indices.
4. Inspect the write alias, read alias, and index templates.
5. Use ILM explain or ISM explain to see active or failing phases/states/actions.
6. Check cluster health, schedulers, permissions, and snapshot repositories.
7. Confirm Jaeger continues ingesting and querying traces after rollover.

## Deployment Checklist

- [ ] Verified whether storage is Elasticsearch or OpenSearch and its exact version.
- [ ] Selected ILM for Elasticsearch or ISM for OpenSearch.
- [ ] Did not copy policy bodies/APIs across the two systems.
- [ ] Identified actual index prefixes for spans, services, dependencies, and archive.
- [ ] Identified whether Jaeger uses daily/hourly indices or alias-based rollover.
- [ ] If using rollover, index names and write alias meet backend requirements.
- [ ] Read alias continues covering all queryable indices within retention.
- [ ] Lifecycle index templates do not overwrite Jaeger mappings.
- [ ] Policies attached to both new and existing indices as planned.
- [ ] Retention calculated according to rollover/index age semantics.
- [ ] Multiple rollover/delete tools are not running concurrently on the same indices.
- [ ] Snapshots/backups and restores verified if long-term retention is required.
- [ ] Verified ILM explain or ISM explain after applying.
- [ ] Verified Jaeger ingest, Search, Trace ID lookup, and dependency data after rollover.

## Key Takeaways

Elasticsearch ILM uses standard phases to automate rollover, optimization, and index deletion; OpenSearch ISM uses operator-defined states, actions, and transitions. Each has its own APIs, settings, and policy schema. With Jaeger, check your index strategy first: daily indices suit pattern-based retention, while rollover policies require compatible aliases and naming. Jaeger v2 documents ILM integration for Elasticsearch; OpenSearch ISM must be configured and verified on the OpenSearch side without assuming an equivalent `use_ism` switch. Always protect mappings, read/write aliases, retention, and backups before enabling delete policies.

## References

- [Jaeger v2 Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) — index management strategies, alias rollover, and ILM integration.
- [Jaeger v2 OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/) — OpenSearch compatibility and storage backend configuration.
- [Elasticsearch Index Lifecycle Management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management) — ILM phases, actions, data streams, and policy management.
- [Elasticsearch ILM Policy Configuration](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/configure-lifecycle-policy) — creating policies, rollover, and attaching via index templates.
- [OpenSearch Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/) — ISM state machine, scheduler, and `ism_template`.
- [OpenSearch ISM Policies](https://docs.opensearch.org/latest/im-plugin/ism/policies/) — policy structure, states, actions, and transitions.
- [OpenSearch ISM Rollover Examples](https://docs.opensearch.org/latest/im-plugin/ism/policies/policies-examples/) — rollover aliases, index templates, and sample policies.
