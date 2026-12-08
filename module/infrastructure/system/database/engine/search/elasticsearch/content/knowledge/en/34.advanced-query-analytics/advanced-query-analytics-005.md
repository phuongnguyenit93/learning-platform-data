# EQL for Event Sequences and Suitable Use Conditions

Elasticsearch Query DSL excels at finding documents matching conditions, filtering data, ranking, and aggregating. However, many security and operations problems do not merely ask "which events match this condition?"—they ask "which events occurred in a specific order within the same process, user, or host?". **Event Query Language (EQL)** is designed for event-based queries and ordered event sequences.

For example, a monitoring system may need to detect an account failing to log in multiple times and then succeeding, or a process launching PowerShell and then opening an outbound network connection. EQL expresses these patterns directly via event categories, conditions, and sequences. To use EQL effectively, you must standardize timestamps, event categories, and join keys; constrain time windows; and understand when EQL is a better fit than Query DSL, ES|QL, or aggregations.

## 1. What Problems Does EQL Solve?

EQL is an event-oriented query language. It supports two primary forms:

- **Event query:** finds events belonging to a category and satisfying conditions.
- **Sequence query:** finds a chain of events occurring in order, typically within the same entity correlated by key fields and within a maximum time span.

Query DSL can filter events by fields, but expressing multi-step ordered conditions with shared correlation keys and time bounds quickly becomes complex. EQL represents those steps directly as individual event expressions inside a sequence.

| Need | Commonly Suitable Tool | Reason |
|---|---|---|
| Filter documents by field, range, bool, or nested conditions | Query DSL | Expresses flexible document conditions |
| Find single events by category and condition | EQL event query or Query DSL | EQL is convenient when data consists of events with clear categories |
| Find multiple events occurring in order with shared join keys | EQL sequence | Has direct syntax for sequences, join keys, and `maxspan` |
| Count, group, sum, compute percentiles, or analyze distributions | Aggregations or ES&#124;QL | Focused on aggregations and data analytics |
| Transform data via pipelines, compute columns, and present tables | ES|QL | Suited for processing flows and tabular analytics |
| Search relevant text and rank results | Query DSL / full-text search | Provides scoring, analyzers, and specialized queries |

EQL is especially useful for telemetry, endpoint, authentication, network, process, file, and audit events. It is not a replacement for all Elasticsearch queries.

## 2. Data Model to Prepare

EQL works best when events are indexed under a consistent schema. Key fields include:

| Field | Suggested Mapping | Role |
|---|---|---|
| `@timestamp` | `date` or `date_nanos` | Determines chronological order of events |
| `event.category` | `keyword` | Identifies event category such as `process`, `network`, `authentication` |
| `event.type` | `keyword` | Distinguishes actions such as `start`, `end`, `connection`, `creation` |
| `host.id` | `keyword` | Correlates events belonging to the same host |
| `user.id` | `keyword` | Correlates events belonging to the same identity |
| `process.entity_id` | `keyword` | Correlates activity of the same process |
| `process.name` | `keyword` | Process name used in conditions |
| `network.direction` | `keyword` | Network connection direction |
| `destination.port` | `integer` or `long` | Destination port used in numeric conditions |

EQL defaults to `@timestamp` as the timestamp field and `event.category` as the event category field. You can specify other fields in the request if your data does not follow default names. The timestamp field must have a suitable date type; event category and comparison/join fields need efficiently queryable mappings, usually `keyword` or appropriate numeric types.

Minimal example mapping for process and network events:

```http
PUT endpoint-events
{
  "mappings": {
    "properties": {
      "@timestamp": { "type": "date" },
      "event": {
        "properties": {
          "category": { "type": "keyword" },
          "type": { "type": "keyword" },
          "outcome": { "type": "keyword" }
        }
      },
      "host": {
        "properties": {
          "id": { "type": "keyword" }
        }
      },
      "user": {
        "properties": {
          "id": { "type": "keyword" }
        }
      },
      "process": {
        "properties": {
          "entity_id": { "type": "keyword" },
          "name": { "type": "keyword" },
          "command_line": { "type": "wildcard" }
        }
      },
      "network": {
        "properties": {
          "direction": { "type": "keyword" }
        }
      },
      "destination": {
        "properties": {
          "port": { "type": "integer" },
          "ip": { "type": "ip" }
        }
      }
    }
  }
}
```

The mapping above is illustrative only. Select fields according to your actual event schema and define mappings before ingesting large data volumes. Do not leave fields used as join keys or categories mapped as plain `text` if exact comparison is required.

### Example Event Documents

A process start event might look like:

```json
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event": {
    "category": "process",
    "type": "start"
  },
  "host": { "id": "host-01" },
  "user": { "id": "user-42" },
  "process": {
    "entity_id": "proc-9001",
    "name": "powershell.exe",
    "command_line": "powershell.exe -NoProfile"
  }
}
```

A network event related to the same process must carry the same `host.id` and `process.entity_id`:

```json
{
  "@timestamp": "2026-11-29T10:02:15Z",
  "event": {
    "category": "network",
    "type": "connection"
  },
  "host": { "id": "host-01" },
  "user": { "id": "user-42" },
  "process": { "entity_id": "proc-9001" },
  "network": { "direction": "outgoing" },
  "destination": {
    "ip": "203.0.113.25",
    "port": 443
  }
}
```

The `process.entity_id` value serves as the process join key in this example. If producers do not emit the same key on both event types, a sequence cannot correlate accurately using that field alone. Design event enrichment to populate join keys at ingest time.

## 3. EQL Syntax Structure

An event query has the form:

```text
<event_category> where <condition>
```

Example:

```text
process where process.name == "powershell.exe"
```

`process` is the event category; `where` introduces the condition. Conditions can combine comparisons, boolean logic, value sets, and patterns supported by EQL.

A sequence query has the general form:

```text
sequence by <join_field_1>, <join_field_2> with maxspan=<duration>
  [<event_category_1> where <condition_1>]
  [<event_category_2> where <condition_2>]
```

Each bracketed expression describes one step in the sequence. The order of expressions is the order of events sought. `by` declares the join keys linking events; `with maxspan` caps the elapsed time from the first step to the last step.

### Common Operators

| Group | Examples | Meaning |
|---|---|---|
| Comparison | `==`, `!=`, `>`, `>=`, `<`, `<=` | Compare field values |
| Logic | `and`, `or`, `not` | Combine or negate conditions |
| Value sets | `in (...)`, `not in (...)` | Check whether a value belongs to a set |
| Wildcard | `:` | Match patterns with wildcards |
| Condition grouping | `(condition_a or condition_b)` | Control logical precedence |

Examples:

```text
process where process.name in ("powershell.exe", "cmd.exe")
```

```text
process where process.name : "power*" and process.command_line : "*EncodedCommand*"
```

Use wildcards selectively because broad patterns can increase the amount of data inspected. Field data types must also match the operator; do not compare strings like numbers or use fields without compatible mappings.

## 4. Calling the EQL Search API

EQL is executed through the EQL Search API, typically at an endpoint like:

```http
POST endpoint-events/_eql/search
{
  "query": "process where process.name == \"powershell.exe\""
}
```

Requests can limit time and data scope using a Query DSL `filter`:

```http
POST endpoint-events/_eql/search
{
  "query": "process where process.name == \"powershell.exe\"",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-1h",
        "lte": "now"
      }
    }
  },
  "size": 100
}
```

`filter` narrows the candidate event set before EQL conditions are evaluated. This is useful for reducing scanned data, especially when indices span long retention periods.

Key parameters:

| Parameter | Role | Notes |
|---|---|---|
| `query` | Required EQL expression | Contains an event query or sequence query |
| `filter` | Additional Query DSL filter applied | Use range, term, or conditions to bound index/time |
| `timestamp_field` | Time field used to order events | Typically defaults to `@timestamp` |
| `event_category_field` | Field identifying event category | Typically defaults to `event.category` |
| `tiebreaker_field` | Secondary field to break ties on equal timestamps | Choose a field with stable ordering suited to your data |
| `size` | Maximum number of events/sequences returned | Choose based on investigation needs and response size |
| `fetch_size` | Number of events fetched per internal batch | Can affect processing cost of long sequences |

Verify exact parameter names and behavior against your running Elasticsearch version. When events share identical timestamps, provide a stable tiebreaker field if ordering among simultaneous events carries business meaning.

## 5. Event Query: Finding a Single Event Type

Event queries suit detecting individual events, such as suspicious processes or failed logins:

```http
POST endpoint-events/_eql/search
{
  "query": "process where process.name == \"powershell.exe\" and process.command_line : \"*EncodedCommand*\"",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-24h"
      }
    }
  },
  "size": 100
}
```

The query above finds PowerShell process events whose command line contains `EncodedCommand` over the past 24 hours. When only simple document filtering is needed, Query DSL can express the same thing; EQL provides an advantage when event categories and detection rules will evolve into sequences.

Another event query example:

```http
POST auth-events/_eql/search
{
  "query": "authentication where event.outcome == \"failure\" and user.name == \"admin\"",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-30m"
      }
    }
  }
}
```

This query finds failed authentication events for user `admin`. It does not yet detect a chain of failures followed by a success; that problem belongs to a sequence query.

## 6. Sequence Query: Finding Ordered Events

A sequence query describes multiple events that must appear in order. For example, a PowerShell process starts and then opens an outbound network connection to port 443 within five minutes:

```http
POST endpoint-events/_eql/search
{
  "query": "sequence by host.id, process.entity_id with maxspan=5m [process where event.type == \"start\" and process.name == \"powershell.exe\"] [network where event.type == \"connection\" and network.direction == \"outgoing\" and destination.port == 443]",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-1h"
      }
    }
  },
  "size": 100
}
```

Reading the query part by part:

1. `sequence` requests finding an event chain rather than a single event.
2. `by host.id, process.entity_id` correlates events sharing the same host and process.
3. `with maxspan=5m` caps elapsed time between the first and last events at five minutes.
4. The first step finds a process start named `powershell.exe`.
5. The next step finds an outbound network connection from the same process to port 443.

The order of steps in the query is the required event order. If the network event occurred before the process start, it does not form this sequence. If the second event occurs more than five minutes later, it falls outside the sequence with `maxspan=5m`.

### Example: Failed Login Followed by Success

An authentication system may need to detect the same user failing first and then succeeding within ten minutes:

```http
POST auth-events/_eql/search
{
  "query": "sequence by user.id with maxspan=10m [authentication where event.outcome == \"failure\"] [authentication where event.outcome == \"success\"]",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-1h"
      }
    }
  },
  "size": 100
}
```

This sequence correlates only events sharing `user.id`. If data spans multiple realms or identity providers, you may need extra keys such as tenant or authentication provider to avoid joining events from two distinct identities.

### Join Keys Determine Correlation Quality

Choosing too broad a key like only `host.name` can mix different processes on the same machine. Choosing too narrow or unstable a key can drop valid sequences. Recommendations:

- Process sequences: prefer `process.entity_id` combined with `host.id`.
- User activity: use `user.id`, optionally combined with `host.id`, `tenant.id`, or `source.ip` depending on the problem.
- Network events: use process identity or session/connection IDs if emitted by the producer.
- Distributed traces: use `trace.id` or a consistent correlation ID across events.

Every field listed in `by` must be present and share identical semantics across the event categories participating in the sequence. If one event type lacks that key, the sequence cannot correlate as intended.

## 7. Reading EQL Results

EQL results differ from standard `_search` response structures. For event queries, the response contains matching events; for sequence queries, the response groups events into sequences and can include join keys.

Abbreviated sequence response example:

```json
{
  "took": 18,
  "timed_out": false,
  "hits": {
    "total": {
      "value": 1,
      "relation": "eq"
    },
    "sequences": [
      {
        "join_keys": ["host-01", "proc-9001"],
        "events": [
          {
            "_index": "endpoint-events-2026.11.29",
            "_id": "event-1",
            "_source": {
              "event": { "category": "process", "type": "start" }
            }
          },
          {
            "_index": "endpoint-events-2026.11.29",
            "_id": "event-2",
            "_source": {
              "event": { "category": "network", "type": "connection" }
            }
          }
        ]
      }
    ]
  }
}
```

This is an illustrative response showing structure; exact fields and metadata may vary by version. When handling responses in an application, check `timed_out`, total hits, and actual event payloads. Do not infer severity solely from sequence counts; inspect the full events and surrounding context.

## 8. Time Windows and Event Ordering

EQL relies on timestamps to determine ordering. If producers emit events late or clocks drift out of sync, sequences may not be detected as expected.

Issues to address:

- Synchronize clocks across hosts/agents/services using NTP or an equivalent mechanism.
- Standardize time zones and store timestamps in a uniform format.
- Distinguish event occurrence time from Elasticsearch ingestion time.
- Account for late-arriving events when scheduling detections.
- Use `tiebreaker_field` if multiple events share identical timestamps and their relative order matters.
- Choose `maxspan` wide enough to cover real behavior without being overly broad.

`maxspan` governs the duration of a single sequence; `filter` governs the overall data range examined. These two controls serve different purposes and should be used together in production queries.

If a system must handle late-arriving events, configure detection windows and recurring schedules with appropriate overlap. Querying only `now-5m` every five minutes when events can arrive ten minutes late will miss sequences unless there is a lookback/catch-up mechanism.

## 9. Optimizing EQL Performance

Sequence queries are typically more expensive than event queries because Elasticsearch must locate and correlate multiple events over time. You can reduce cost by:

1. **Narrowing index patterns:** query only data streams/indices containing the required event types.
2. **Applying time filters:** bound the time window with a `filter` range.
3. **Choosing sound join keys:** keys must have clear semantics, stability, and efficient mappings.
4. **Reducing broad conditions:** avoid overly general wildcards or unnecessary patterns.
5. **Bounding `maxspan`:** do not widen the time span beyond detection requirements.
6. **Choosing an appropriate `size`:** do not fetch thousands of sequences if a dashboard only needs a handful.
7. **Monitoring query latency:** check CPU, search thread pools, shard fan-out, and local/remote processing times across multi-index queries.
8. **Standardizing mappings:** prevent field conflicts across backing indices or index patterns.

Example query bounded by time, category, and host:

```http
POST endpoint-events-*/_eql/search
{
  "query": "sequence by host.id, process.entity_id with maxspan=3m [process where process.name == \"powershell.exe\"] [network where network.direction == \"outgoing\" and destination.port in (80, 443)]",
  "filter": {
    "bool": {
      "filter": [
        { "range": { "@timestamp": { "gte": "now-30m" } } },
        { "term": { "host.id": "host-01" } }
      ]
    }
  },
  "size": 50
}
```

In practice, filtering to one host suits investigating a specific host; fleet-wide detections should use appropriate index/time scopes rather than hardcoding a single host.

## 10. EQL and Other Analytics Tools

| Criterion | EQL | Query DSL | ES&#124;QL | Aggregations |
|---|---|---|---|---|
| Unit of thought | Events and sequences | Documents and conditions | Tabular data flow | Document groups and metrics |
| Chronological order | Has ordered sequences and `maxspan` | No dedicated sequence syntax | Has tabular operations; different expressiveness | Not specialized for event chains |
| Document filtering | Yes | Very flexible | Yes via pipeline | Usually combined with query/filter |
| Numeric aggregation | Not primary focus | Uses aggregation API with query | Has aggregations in pipeline | Primary focus |
| Multi-step behavior patterns | Well-suited | Can become complex when manually combining conditions | Can handle some flows with a different model | Less suitable than EQL |

Choose EQL when the business question describes an ordered sequence of events tied by correlation keys. Choose Query DSL when complex document conditions or scoring are needed. Choose ES|QL or aggregations when transforming, grouping, and computing statistics across a dataset.

## 11. Limitations and Suitable Use Conditions

EQL fits well when data is structured as events with reliable timestamps, clear event categories, and consistent correlation keys. It is especially valuable in detection rules, threat hunting, audit trails, and multi-step behavioral analysis.

EQL may not be the best choice in the following scenarios:

- Data lacks reliable timestamps or standardized event categories.
- You need sums, averages, percentiles, cardinality, or large groupings; use aggregations or ES|QL.
- You need text ranked by relevance; use full-text Query DSL.
- You only need simple single-document filtering; Query DSL may be more concise and familiar.
- Sequences must correlate through unstable fields or fields missing on some events; improve schema/enrichment first.
- Very wide time windows, overly broad patterns, or index patterns spanning excessive data; redesign detections to avoid heavy load.

EQL also does not automatically determine which events are "malicious." It finds patterns matching declared conditions. Detection rules must be validated against real data, evaluated for false positives/false negatives, and enriched with context before triggering automated alerts.

## 12. Workflow for Building an EQL Detection

A practical workflow may include:

1. **Describe the behavior:** write the rule in business terms, e.g., "same user fails login then succeeds within 10 minutes."
2. **Identify event categories:** choose required events and verify producers emit complete categories/types.
3. **Select join keys:** identify `user.id`, `host.id`, `process.entity_id`, or correlation IDs present across related events.
4. **Determine order and timing:** decide which event must happen first and how long `maxspan` should be.
5. **Write event conditions:** test each step individually with event queries before assembling a sequence.
6. **Constrain scope:** set index patterns and time filters.
7. **Test and inspect events:** verify join keys, timestamps, ordering, and actual results.
8. **Assess quality:** measure false positives/false negatives, check late-arriving data, and test missing-field cases.
9. **Integrate alerting:** create alerts only after detections are verified with clear remediation steps.
10. **Monitor performance:** track latency, search thread pools, CPU, and scanned event counts.

## 13. Common Errors When Writing EQL

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No sequence found even though individual events exist | Join keys differ across event categories | Fetch each event and compare `host.id`, `user.id`, `process.entity_id` |
| Single event not returned | `event.category` does not match the category in query | Check mapping and actual category values |
| Sequence missed | Wrong timestamp, late event, or `maxspan` too short | Compare event timestamp against ingestion time |
| Events from multiple entities mixed together | Join key too broad, e.g., only `host.id` | Add specific keys such as process/session/trace ID |
| Slow query | Broad index pattern/time range, heavy wildcards, or complex sequence | Narrow scope and measure query latency |
| Mapping or field type error | Field is `text`, inconsistent numeric types, or missing field | Check mappings across the entire index pattern |
| Non-deterministic results on equal timestamps | No stable secondary order | Consider an appropriate `tiebreaker_field` |

## 14. Pre-Production Checklist for EQL

- [ ] Event schema includes `@timestamp` or equivalent timestamp field with proper date mapping.
- [ ] Event category field has `keyword` mapping and consistent values.
- [ ] Join keys exist across participating event categories with identical semantics.
- [ ] Individual event conditions were tested separately before combining into a sequence.
- [ ] `maxspan` and time filters match the target behavior.
- [ ] Index pattern covers only necessary data.
- [ ] No mapping conflicts across indices/backing indices.
- [ ] Results verified against real events, including late arrivals and missing fields.
- [ ] Evaluated false positives, false negatives, and alert handling procedures.
- [ ] Measured latency, CPU, and search thread pool under realistic load.

EQL directly expresses behavioral patterns made of multiple ordered events, linked by keys and bounded within a time window. Result quality depends primarily on the event schema, timestamps, and join keys. When those elements are standardized, EQL is well suited for behavioral sequence detection and event investigation; meanwhile, general document queries, tabular analytics, and statistical aggregations should continue using Query DSL, ES|QL, or aggregations according to the goal.
