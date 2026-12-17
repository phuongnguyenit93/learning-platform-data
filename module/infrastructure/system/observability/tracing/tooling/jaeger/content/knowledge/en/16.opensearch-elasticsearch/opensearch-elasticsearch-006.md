# Managing Retention Using Jaeger Tools or Backend Lifecycle Mechanisms

Jaeger stores traces so operators can search and investigate requests after they finish. Keeping every trace indefinitely causes index size, storage cost, recovery time, and query cost to grow over time. Deleting them too early can mean traces needed for incident investigation or post-incident analysis have already vanished.

**Retention** is the policy defining how long trace data is kept before being discarded. For Jaeger v2 using Elasticsearch or OpenSearch, retention is typically enforced at the index level via Jaeger index management tools or the backend's lifecycle manager:

- **Jaeger index cleaner** deletes old indices by age.
- **Jaeger rollover tools** create new indices, shift aliases, and can remove old indices from search scope.
- **Elasticsearch ILM (Index Lifecycle Management)** automatically rolls over, transitions phases, and deletes indices per policy.
- **OpenSearch ISM (Index State Management)** manages indices via states, transitions, and actions such as rollover, snapshot, read-only, or delete.

Jaeger v2 does not enforce a single universal TTL across all storage backends. Retention depends on backend type, how indices are created, Jaeger configuration, and policies executed by the backend. Distinguish when an index is created, when it rolls over, when it is removed from the search alias, and when data is physically deleted.

## Where Does Retention Fit in the Jaeger Architecture?

Jaeger receives spans over OTLP, writes them to storage, and serves queries via the Query Extension. With Elasticsearch or OpenSearch, data is typically partitioned into time-based or rollover indices.

~~~mermaid
flowchart TD
    A["Application / OpenTelemetry SDK"] --> B["Jaeger v2 Collector pipeline"]
    B --> C["Jaeger storage exporter"]
    C --> D[("Elasticsearch / OpenSearch indices")]
    D --> E["Jaeger Query Extension"]
    E --> F["Jaeger UI / Query API"]
    G["Jaeger rollover / index-cleaner"] --> D
    H["Elasticsearch ILM or OpenSearch ISM"] --> D
~~~

Different components hold distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| Jaeger Collector pipeline | Receives, processes, and forwards spans to storage |
| Jaeger storage exporter | Writes traces to the configured backend |
| Elasticsearch/OpenSearch | Stores documents and indices, and exposes index management APIs |
| Jaeger Query Extension | Reads traces from the backend to serve searches |
| Index cleaner | Deletes old indices beyond a specified age threshold |
| Rollover tool | Creates the next index and updates read/write aliases |
| Elasticsearch ILM | Automates rollover and retention via phases/actions |
| OpenSearch ISM | Automates state transitions and actions on conditions |

Jaeger Query does not delete data simply because a trace is old. While indices remain in the backend and policies have not removed them, traces can still exist. Conversely, once an index is deleted, Jaeger can no longer query the spans that lived in that index.

## Distinguishing Rollover, Lookback, and Deletion

Three operations frequently appear in retention workflows:

- **Rollover** creates a new index to accept subsequent writes. Old indices remain and can still be searched.
- **Lookback** removes old indices from the read alias, making them no longer searchable by Jaeger through that alias. Physical data may still remain in the cluster.
- **Deletion** removes the index from the backend, reclaiming disk space and permanently removing query access to that index's data.

Example index sequence:

~~~text
jaeger-span-000001  -> old index
jaeger-span-000002  -> active write index
jaeger-span-000003  -> new index after rollover

jaeger-span-read    -> read alias spanning indices still within lookback
jaeger-span-write   -> write alias pointing to current index
~~~

After rollover, index `000001` does not vanish automatically. If lookback removes it from the read alias, Jaeger no longer searches it through the read alias. Only when the cleaner or lifecycle policy deletes the index is the data actually removed from the backend.

| Operation | Creates a new index? | Makes old traces unsearchable? | Deletes physical data? |
| --- | --- | --- | --- |
| Rollover | Yes | Not necessarily | No |
| Lookback | No | Yes, if removed from read alias | No |
| Index cleaner | No | Yes | Yes |
| ILM/ISM delete action | No | Yes | Yes |
| Snapshot/archive | No | Not necessarily; depends on storage and alias | Does not delete source unless paired with a delete policy |

Do not equate rollover with retention. A system can roll over frequently while still retaining every old index if no deletion step exists.

## Index Strategies in Jaeger v2

Jaeger v2 documentation for Elasticsearch describes three index management strategies:

| Strategy | Index creation | Rollover | Old data deletion |
| --- | --- | --- | --- |
| Time-based indices (default) | Jaeger creates indices daily or hourly | Upon entering a new time interval | `jaeger-es-index-cleaner` runs periodically |
| Manual rollover | Numbered index and aliases initialized | Scheduled job runs `jaeger-es-rollover rollover` | Optional lookback and index cleaner |
| Rollover with ILM | Index/aliases initialized once | Automated by Elasticsearch ILM | Automated by Elasticsearch ILM |

Default index names typically follow `jaeger-span-YYYY-MM-DD`, though prefixes and date layouts can be configured. Rollover mode usually uses numbered indices like `jaeger-span-000001` with read/write aliases.

The Jaeger v2 OpenSearch backend shares much of the Elasticsearch storage implementation for core functionality. However, Elasticsearch ILM and OpenSearch ISM are separate mechanisms with different APIs and policy schemas. Do not treat an ILM config as an ISM policy.

## Option 1: Using Jaeger Index Cleaner for Time-Based Indices

With the default strategy, Jaeger creates daily or hourly indices. A periodic job can run `jaeger-es-index-cleaner` to delete indices older than the retention threshold.

For example, to retain roughly 14 days of data:

~~~bash
docker run --rm \
  --network host \
  jaegertracing/jaeger-es-index-cleaner:<jaeger-version> \
  14 http://elasticsearch:9200
~~~

Replace `<jaeger-version>` with a tool version compatible with your deployed Jaeger release. The endpoint in the example must be reachable from the container. If the backend enables TLS or authentication, pass credentials and CA configuration as supported by that tool version; never disable TLS verification just to make a job run.

In Kubernetes, run the cleaner as a CronJob or equivalent scheduled mechanism. Ensure:

- The job runs a Jaeger tool version compatible with the backend.
- The endpoint points to the intended cluster and environment.
- Credentials only have permission to list and delete the target Jaeger indices.
- Schedules do not overlap with another cleanup job.
- Logs and deletion outcomes are captured for auditability.

The `es` prefix in the tool name comes from its Elasticsearch integration history. The OpenSearch backend shares much of the storage implementation with Elasticsearch, yet you must verify tool/version compatibility against your OpenSearch cluster before putting deletion schedules into production.

### When to Use Index Cleaner?

Index cleaner works well when:

- Using default daily/hourly indices.
- Simple age-based retention is sufficient.
- Size- or document-count-based rollover is not yet required.
- You can operate a scheduled job and monitor its results.

The cleaner deletes indices by index age, not individual spans based on their timestamps. If an index holds data spanning multiple timestamps or late-arriving spans, all documents in that index are deleted together.

## Option 2: Manual Rollover with Jaeger Tools

Manual rollover helps when daily indices do not match traffic patterns. One service might fill a huge index in hours while another produces a tiny index over an entire day. Rolling over by age, document count, or size provides better control over index sizing.

The workflow has three stages:

1. Run `jaeger-es-rollover init` to create the initial index, index templates, and read/write aliases.
2. Periodically run `jaeger-es-rollover rollover` to create a new index when thresholds are met.
3. Optionally run `lookback` to drop old indices from the read alias, followed by `jaeger-es-index-cleaner` to delete expired indices.

Initialization example:

~~~bash
docker run --rm --network host \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  init http://elasticsearch:9200
~~~

Rollover by index age:

~~~bash
docker run --rm --network host \
  -e CONDITIONS='{"max_age":"2d"}' \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  rollover http://elasticsearch:9200
~~~

Rollover conditions can be based on:

- `max_age`: maximum index age, such as `2d` or `12h`.
- `max_docs`: maximum document count.
- `max_size`: estimated primary shard size.

After rollover, search scope can be bounded using lookback. Example keeping recent indices in the read alias:

~~~bash
docker run --rm --network host \
  -e UNIT=days \
  -e UNIT_COUNT=7 \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  lookback http://elasticsearch:9200
~~~

This lookback command removes indices older than the threshold from the read alias. Data stays physically present until the cleaner deletes it. Example index cleanup in rollover mode:

~~~bash
docker run --rm --network host \
  -e ROLLOVER=true \
  jaegertracing/jaeger-es-index-cleaner:<jaeger-version> \
  14 http://elasticsearch:9200
~~~

These are illustrative examples based on Jaeger documentation; adjust endpoints, image tags, authentication, and schedules for your environment. Never run cleanup commands against production clusters before verifying index patterns and deletion scope.

### Configuring Jaeger to Use Aliases

After initializing indices and aliases, the storage backend must enable alias mode. For Elasticsearch, the relevant property includes:

~~~yaml
elasticsearch:
  use_aliases: true
~~~

This snippet illustrates only the Elasticsearch storage backend property; place it inside the corresponding backend block under `jaeger_storage` matching your Jaeger v2 configuration schema. With `use_aliases` enabled, Jaeger writes via the write alias and queries via the read alias created by the rollover tool.

Manual rollover relies on scheduled jobs and operator monitoring. If the rollover job stops, the active write index can grow larger than planned. If lookback or the cleaner stops running, old data keeps consuming disk.

## Option 3: Elasticsearch ILM

Elasticsearch ILM automates index lifecycle management using phases and actions. A policy can:

- Keep indices in the `hot` phase while data is actively written and queried.
- Roll over when an index hits a configured age or size.
- Move indices to `warm`/`cold` or change replicas as needed.
- Delete indices once retention expires.

ILM is recommended by Jaeger documentation for automated rollover on Elasticsearch. When using ILM, there is no need to run the manual workflow's rollover, lookback, and index cleaner jobs.

### ILM Policy Example

The following policy rolls over an index at 7 days old, then retains it for 30 days after rollover before deleting:

~~~json
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "rollover": {
            "max_age": "7d"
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
~~~

Create the policy under the name expected by the Jaeger initializer:

~~~bash
curl -X PUT \
  "http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy" \
  -H "Content-Type: application/json" \
  --data-binary @jaeger-ilm-policy.json
~~~

The name `jaeger-ilm-policy` must match the convention used by the Jaeger rollover initializer. The example above is illustrative; 7 and 30 days are not mandatory defaults. Replace them with approved retention requirements.

### Initializing Jaeger with ILM

Before enabling ILM:

1. Create the policy in Elasticsearch.
2. Run the Jaeger initializer in ILM mode.
3. Verify the initializer created index templates, seed indices, and aliases.
4. Configure Jaeger's storage backend to use aliases and ILM.
5. Verify new indices have the policy attached.

Initializer example:

~~~bash
docker run --rm --network host \
  -e ES_USE_ILM=true \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  init http://elasticsearch:9200
~~~

Key Jaeger properties to note:

| Property | Meaning |
| --- | --- |
| `use_aliases: true` | Use read/write aliases and enable rollover mode |
| `use_ilm: true` | Delegate rollover and retention to Elasticsearch ILM |
| `create_mappings: false` | Prevent Jaeger from creating mappings since the initializer already provisioned ILM templates |

Place these properties in the Elasticsearch backend config under `jaeger_storage.backends` in Jaeger v2. When using ILM, `create_mappings` must be `false` per the documented Jaeger procedure. Never run manual rollover, lookback, or index cleaner concurrently on the same indices managed by ILM, as two controllers will conflict.

### Verifying ILM Is Managing Indices

Check policy and index status via Elasticsearch APIs:

~~~bash
curl "http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy"
curl "http://elasticsearch:9200/jaeger-span-*/_ilm/explain"
curl "http://elasticsearch:9200/_cat/aliases/jaeger-span-*?v"
~~~

Check:

- The policy exists with the expected rollover/delete intervals.
- Indices carry `index.lifecycle.name`.
- The write alias points to the intended active write index.
- Older indices advance through phases over time.
- No actions have failed or stalled.

If the policy exists yet indices are unmanaged, check templates, aliases, `create_mappings`, and the initializer step. A policy does not automatically manage older indices unless they are attached to it.

## Option 4: OpenSearch ISM

OpenSearch uses **Index State Management (ISM)** instead of Elasticsearch ILM. ISM models an index lifecycle using:

- **States:** states such as `hot`, `warm`, `read_only`, or `delete`.
- **Actions:** operations executed upon entering a state, such as rollover, snapshot, or delete.
- **Transitions:** conditions for moving from one state to another, usually based on age, document count, or size.
- **ISM template:** rules automatically attaching the policy to newly created indices matching a pattern.

For Jaeger using daily indices, an ISM policy can delete old span indices after a set duration. The example below retains span indices for roughly 14 days:

~~~json
{
  "policy": {
    "description": "Retention for Jaeger span indices",
    "default_state": "active",
    "states": [
      {
        "name": "active",
        "actions": [],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "14d"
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
      "index_patterns": [
        "jaeger-span-*"
      ],
      "priority": 100
    }
  }
}
~~~

Create the policy via the ISM API:

~~~http
PUT _plugins/_ism/policies/jaeger-span-retention
Content-Type: application/json

{
  "policy": {
    "description": "Retention for Jaeger span indices",
    "default_state": "active",
    "states": [
      {
        "name": "active",
        "actions": [],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "14d"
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
~~~

This is an illustrative policy for daily span indices. If Jaeger uses another prefix, index aliases, or rollover naming, adjust `index_patterns` and templates accordingly. Policy templates only auto-attach to new indices; existing indices must be attached via the ISM API or OpenSearch Dashboards.

### Extending Policies to Other Jaeger Index Types

Besides span indices, Jaeger can create service and dependency indices depending on configuration and version. To manage them with ISM:

1. List the exact actual index patterns in the cluster.
2. Decide which data needs the same retention as spans and which requires a different lifecycle.
3. Add specific patterns for service/dependency indices to the template or create separate policies.
4. Verify policies attached to both new and existing indices.
5. Ensure policies do not match system indices or other applications' data.

Never use broad patterns like `*` or `jaeger-*` if the cluster holds multiple index types with different lifecycles. A misapplied delete policy can wipe non-Jaeger data or indices meant to be retained.

### ISM and Rollover

ISM can combine rollover and deletion. With rollover aliases, indices need numbered names, a write alias, and appropriate rollover alias settings. A policy can roll over when reaching `min_index_age`, `min_size`, or `min_doc_count`, then transition old indices to `warm` or `delete` on expiration.

Conceptual example:

~~~text
hot
  rollover when index reaches 7 days or 50 GB
      |
      v
warm
  retain for querying as long as needed
      |
      v
delete
  delete when index reaches 30 days
~~~

This is a state model, not a complete policy. Before deploying, verify rollover conditions, aliases, write indices, the ISM execution interval, and Jaeger storage behavior. Do not apply ISM rollover to time-based indices lacking matching aliases and naming.

## Choosing Retention for Traces and Archive Storage

Not all traces need the same retention period. A common organization pattern is:

- **Primary storage** holds all sampled traces for a short period, e.g., 7–14 days, for routine operational debugging.
- **Archive storage** holds manually selected traces longer, such as traces linked to incidents or performance investigations.

Jaeger supports two storage roles: primary and archive. Archive does not automatically copy all traces; archiving is triggered explicitly by a user from the Jaeger UI. The archive backend can carry a longer retention window than primary.

Reference example with two backends:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch-primary:9200
      archive_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch-archive:9200

  jaeger_query:
    storage:
      traces: primary_store
      traces_archive: archive_store
~~~

This is an abbreviated example illustrating two backends. Add security, index, shard/replica, and lifecycle settings per your environment. Primary and archive can use different backend types. Archiving must be triggered actively; simply configuring `traces_archive` does not automatically move old traces to archive.

## Determining an Appropriate Retention Period

Retention must reflect operational needs and resource limits rather than picking a convenient arbitrary number.

| Factor | Questions to answer |
| --- | --- |
| Incident investigation window | How many days back do operations teams typically need to query traces? |
| Sampling | How do the stored trace rate and error/slow-tail policies affect volume? |
| Ingest rate | How many spans are written per day? |
| Trace size | What are the average attributes, events, and spans per trace? |
| Index overhead | How many shards, replicas, and index types exist? |
| Compliance | Are there regulatory or internal mandates on minimum/maximum retention? |
| Archive | Do incident-related traces need longer retention than primary storage? |
| Snapshot/backup | Is recovery required after cluster failure or accidental deletion? |

Rough capacity estimate:

\[
\text{Primary capacity} \approx
\text{Daily GB ingested} \times
\text{retention days} \times
\text{replica/overhead factor}
\]

This is only an initial capacity estimate. Actual storage depends on compression, mappings, shard overhead, replicas, index metadata, and growth. Measure actual index sizes over a representative period before finalizing retention.

For instance, if span data occupies 20 GB/day and the target retention is 14 days, baseline primary capacity is roughly 280 GB before replicas and overhead. With one replica, cluster storage consumption grows proportionally to the number of copies; verify how your backend and infrastructure account for storage.

### Index-Age Retention Is Not Per-Span TTL

Index lifecycles evaluate the age of an index rather than inspecting individual span timestamps to delete documents one by one. Consequently:

- A daily index holds spans from different times across that day.
- Late-arriving spans may be written to the current index despite older event timestamps.
- Deleting an index removes every document in it.
- Effective data retention may drift slightly from the target window due to day boundaries, rollover timing, and policy evaluation intervals.

If exact per-span timestamp deletion or per-tenant deletion is required, verify whether your backend and index model support it. Do not assume ILM/ISM provides per-span TTL.

## Impact of Retention on Queries and Investigations

Too-short retention can make traces disappear before users report issues or operators begin investigating. Too-long retention raises storage, shard, index management, snapshot, and recovery costs.

When an index is dropped from the read alias yet not deleted, Jaeger cannot find traces through that alias even though data remains in the cluster. Once an index is deleted, widening the time range or searching by trace ID cannot bring the data back.

Document clearly for operations teams:

- Direct search window in primary storage.
- Retention period for traces in archive storage.
- When indices are removed from the read alias.
- When indices are physically deleted.
- Snapshot retention and the restore workflow.

Do not treat snapshots as searchable retention. Snapshots are recovery copies; traces inside snapshots do not appear in the Jaeger UI until restored into a queryable backend.

## Operating Policies Safely

Index deletion is irreversible without snapshots or other copies. Before enabling automated policies:

1. List existing indices and verify naming patterns.
2. Confirm new indices are created with the expected prefix/date layout/aliases.
3. Test the policy against short-lived test indices or in staging.
4. Confirm the policy is attached to the target indices; do not just check that the policy exists.
5. Check execution status and action failures.
6. Verify deletion timing matches retention goals.
7. Ensure snapshots/backups meet recovery requirements if needed.
8. Use a dedicated administrative account for lifecycle jobs and restrict deletion privileges.

### Elasticsearch: What to Monitor

- Whether the ILM policy exists and is attached to the template.
- Whether the write alias points to the current active index.
- Whether indices are in the expected phase.
- Whether any action failed or policy execution stalled.
- Whether old indices are deleted on schedule.

### OpenSearch: What to Monitor

- Whether the ISM policy is attached to both new and existing indices.
- Whether `ism_template` matches the exact index pattern.
- Which state and action the Index Explain API shows as active.
- Whether any action failed, retried, or emitted error notifications.
- Whether the delete action targets the right indices and avoids the active write index.

ISM runs on a management schedule, not as a second-accurate timer. Once an index passes an age threshold, the transition or action happens on the next policy evaluation cycle.

## Troubleshooting When Retention Fails

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Old indices are not deleted | Cleaner not running or ILM/ISM policy not attached | Check job schedule, policy attachment, and logs |
| Traces vanish earlier than expected | Lookback dropped index from read alias or retention too short | Check read alias, ILM/ISM state, and index age |
| Disk usage stays flat after lookback | Index was only removed from alias, not deleted | Check `_cat/indices` and cleaner job |
| Indices grow endlessly despite ILM enabled | `use_ilm`, alias, or initializer misconfigured | Check index templates, lifecycle settings, and ILM explain |
| OpenSearch indices unmanaged | ISM template mismatch or policy only attached to new indices | Check index pattern and attach policy to existing indices |
| Rollover fails to create new index | Missing write alias, condition unmet, or action error | Check aliases, index settings, and policy status |
| New traces missing after rollover | Query alias excludes new index or read alias update failed | Check read/write aliases and index template |
| Archive shows no traces | Manual archive action was never triggered from UI | Check `traces_archive` config and user actions |
| Wrong index deleted | Wildcard too broad or policy attached to wrong index | Stop policy, check audit logs, and restore snapshot if available |

Commonly used APIs:

~~~bash
# Elasticsearch: inspect indices and aliases
curl "http://elasticsearch:9200/_cat/indices?v"
curl "http://elasticsearch:9200/_cat/aliases?v"

# Elasticsearch: inspect ILM
curl "http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy"
curl "http://elasticsearch:9200/jaeger-span-*/_ilm/explain"

# OpenSearch: inspect policy and management state
curl "http://opensearch:9200/_plugins/_ism/policies/jaeger-span-retention"
curl "http://opensearch:9200/_plugins/_ism/explain/jaeger-span-*"
~~~

Include authentication, TLS, and CA options matching your cluster. APIs and required permissions vary across Elasticsearch/OpenSearch versions; never expose credentials directly in shell history or documentation.

## Example Retention Design for a Production System

Suppose an e-commerce platform requires:

- Routine trace searches for 14 days.
- Retaining selected incident-related traces for 90 days.
- Rolling over indices upon reaching age or size thresholds.
- Ability to restore data if a policy deletes indices accidentally.

A suitable design could be:

1. Jaeger primary storage writes to Elasticsearch/OpenSearch using daily or alias-rollover indices.
2. ILM on Elasticsearch or ISM on OpenSearch manages rollover and deletes primary indices after 14 days.
3. Operators select traces needing long-term investigation and manually save them to archive storage.
4. The archive backend carries its own retention policy, e.g., 90 days.
5. Backend snapshots run on a schedule matching recovery objectives.
6. Metrics alert on abnormal index growth, failed policy actions, low disk headroom, and missed cleanup jobs.

Do not archive every trace automatically if archive storage is meant strictly for incidents. Doing so loses the benefits of tiering and turns archive into a full mirror of primary.

## Best Practices

- Clearly define target retention for primary, archive, and snapshots.
- Distinguish rollover, lookback, and deletion; they are not interchangeable.
- With time-based indices, schedule the index cleaner and monitor its output.
- With manual rollover, operate the full init, rollover, lookback, and cleanup chain.
- With Elasticsearch, prefer ILM when delegating rollover and retention to the backend.
- With OpenSearch, configure ISM policies properly; never apply Elasticsearch ILM syntax or `use_ilm` as if it were ISM.
- Use specific index patterns and verify policy attachment before enabling delete actions.
- Never apply a delete policy to a cluster-wide wildcard.
- Size storage based on ingest rate, retention, trace size, shards, and replicas.
- Account for index age and policy execution cadence; index-level retention is not per-span TTL.
- Maintain snapshots/backups if post-deletion recovery is needed.
- Use archive storage for manually selected traces requiring longer retention than primary.
- Monitor policy failures, index growth, aliases, snapshots, and backend capacity.
- Separate read, write, and delete privileges; scope permissions for cleaner or lifecycle automation.

## References

- [Jaeger v2 – Elasticsearch storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2 – OpenSearch storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2 – Storage backends and archive storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [Elasticsearch – Index Lifecycle Management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
- [OpenSearch – Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/)
- [OpenSearch – ISM policies](https://docs.opensearch.org/latest/im-plugin/ism/policies/)
- [OpenSearch – ISM API](https://docs.opensearch.org/latest/im-plugin/ism/api/)
