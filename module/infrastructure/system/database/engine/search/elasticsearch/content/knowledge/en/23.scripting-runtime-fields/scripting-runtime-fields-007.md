# Script Compilation Cache, Execution Limits, and Security

## 1. Why Must Scripts Be Managed?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch supports full-text search, Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. Scripts add flexible calculation capabilities when business expressions cannot be cleanly described using built-in queries or aggregations.

Examples:

- Computing discounted prices from two fields.
- Building a ranking score based on price, stock, and priority.
- Normalizing data during ingest.
- Creating a runtime field to test a formula before deciding whether to index that field.
- Conditionally updating documents.

Elasticsearch generally uses **Painless**, a Java-like scripting language purpose-built for the Elastic Stack. Scripts are compiled to JVM bytecode and executed within a specific context. Compilation carries a cost; execution also incurs its own cost per document or invocation.

An application can generate heavy load if it produces thousands of distinct script sources, causing continuous cache evictions and script recompilations. Scripts can also consume heavy CPU if evaluated across too many documents, scanning large structures, or using complex regular expressions. Therefore, four areas must be managed together:

1. **Compilation cache** — reusing compilation results.
2. **Compilation rate limit** — bounding the rate of new script compilations.
3. **Execution cost** — limiting document scope and logic complexity.
4. **Security** — restricting script types, contexts, APIs, and who is permitted to submit scripts.

After this lesson, learners will be able to:

- Distinguish compile-time cost from runtime cost.
- Explain the script cache, cache evictions, and the compilation circuit breaker.
- Use `params` to keep script sources stable.
- Choose between inline scripts and stored scripts.
- Monitor script compilations using the Node Stats API.
- Identify limits on script size, compilation rate, and regex complexity.
- Understand Painless contexts, the sandbox, and allowlists.
- Restrict script types/contexts and scripted metric aggregations.
- Choose among script queries, runtime fields, and fields precomputed at ingest.

## 2. Lifecycle of a Painless Script

### 2.1. Compilation and execution are separate stages

When Elasticsearch receives a script source not yet present in the cache:

1. Identifies the language, source, options, and context.
2. Validates syntax, data types, and permitted APIs.
3. Compiles the source into a JVM-executable form.
4. Stores the compiled script in the script cache.
5. Executes the script when the request needs computation.

Subsequent requests can retrieve the compiled script from the cache and skip compilation, provided they reference a compatible script and the entry has not been evicted or expired.

Diagram:

```mermaid
flowchart TD
    A["Request containing script"] --> B{"Compiled script in cache?"}
    B -->|"Yes"| E["Retrieve compiled script"]
    B -->|"No"| C["Validate source, context, and allowlist"]
    C --> D["Compile"]
    D --> F["Store in cache"]
    F --> E
    E --> G["Execute in context"]
    G --> H["Return result"]
```

**Compilation rate limits are not execution timeouts.** Rate limits control how many new scripts are compiled within a time window. They do not directly cap how many documents a script runs on, loop iterations, or total CPU consumed by a query.

### 2.2. How does the script cache work?

Elasticsearch caches compiled scripts by default. The cache spares requests from paying repeated compilation costs. Each node may need to compile a script the first time that node runs it; never assume one node compiling means all other nodes already hold the compiled entry.

Two key settings:

| Setting | Role |
| --- | --- |
| **`script.cache.max_size`** | Maximum number of compiled scripts retained in the cache. |
| **`script.cache.expire`** | Duration an entry is kept before expiring. By default, there is no time-based expiration. |

If the cache fills up, older entries may be evicted to make room for new scripts. If a workload constantly changes sources, the cache can churn: recently evicted scripts are requested again and must be recompiled.

Do not immediately increase cache size upon seeing high compilations. First check whether sources vary because dynamic values are concatenated into strings. Only if sources are already stable yet evictions remain high should you evaluate increasing **`script.cache.max_size`**.

Example configuration in `elasticsearch.yml`:

```yaml
script.cache.max_size: 300
script.cache.expire: 30m
```

These values merely illustrate configuration syntax. Choose cache size and expiration based on the number of concurrently active scripts, memory, access frequency, and actual context count. Too short an expiration can force frequently used scripts to recompile.

### 2.3. Stable script sources are essential

The following two requests share the same goal yet generate two distinct sources:

```json
{
  "script": {
    "source": "doc['price'].value * 0.9"
  }
}

{
  "script": {
    "source": "doc['price'].value * 0.8"
  }
}
```

Changing a literal number inside the source causes Elasticsearch to treat them as different scripts and compile both.

Move frequently changing values to `params`:

```json
{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 0.9
    }
  }
}

{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 0.8
    }
  }
}
```

The source is identical; only the parameter differs. Elasticsearch can reuse the compiled script. This is the single most important optimization when an application sends many requests with varying business values.

### 2.4. Never concatenate user input into source

Do not construct scripts by concatenating request data into strings:

```text
source = "doc['price'].value > " + userSuppliedThreshold
```

This creates numerous distinct sources and opens a path for script injection if input is unchecked. Use a fixed source and pass data through `params`:

```json
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].value > params.threshold",
    "params": {
      "threshold": 250
    }
  }
}
```

Parameterization does not automatically make every value safe for business logic. The application still must validate types, ranges, and access permissions on input data.

## 3. Inline Scripts and Stored Scripts

### 3.1. Inline scripts

An inline script sends the source inside each request:

```http
GET /products/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
        "params": {
          "min_price": 250
        }
      }
    }
  }
}
```

Advantages:

- Easy to test and develop.
- No need to create a stored script beforehand.
- Source can be versioned alongside the application.

Disadvantages:

- Source is sent in every request.
- Clients can produce many differing sources if unstandardized.
- Requires proper management of inline script permissions and limits.

### 3.2. Stored scripts

A stored script saves the source in cluster state and is referenced by ID:

```http
PUT _scripts/price-floor-check-007
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price"
  }
}
```

Invoking the stored script:

```http
GET /products/_search
{
  "query": {
    "script": {
      "script": {
        "id": "price-floor-check-007",
        "params": {
          "min_price": 250
        }
      }
    }
  }
}
```

Retrieving and deleting stored scripts:

```http
GET _scripts/price-floor-check-007

DELETE _scripts/price-floor-check-007
```

Stored scripts are helpful when multiple applications share logic or when centralized source control is desired. They also reduce request size. However, stored scripts **still require compilation when a node needs to run them without a cached compiled entry**; they do not eliminate runtime cost.

### 3.3. Stored scripts do not replace parameterization

Stored scripts should still receive varying values via `params`. Never create a separate stored script for each price threshold or tenant if a single parameterized source can serve them.

When updating a stored script under the same ID, the new source will need to be compiled when used. Best practices:

- Use versioned IDs or a clear rollout workflow.
- Review source changes like application code changes.
- Test before updating a script shared by multiple services.
- Document the owner and purpose of each stored script.
- Delete old scripts only after confirming zero remaining consumers.

## 4. Compilation Rate Limits and Circuit Breakers

### 4.1. Limiting new script compilations

Elasticsearch includes a script compilation circuit breaker to restrict how many new dynamic scripts can compile within a given interval.

Per current documentation, the general setting is:

| Setting | Default Value | Meaning |
| --- | --- | --- |
| **`script.max_compilations_rate`** | **`150/5m`** | Up to 150 dynamic script compilations within 5 minutes. |

This setting is dynamic and can be updated via the Cluster Update Settings API. Certain script contexts may have separate rate settings; the ingest context is not rate-limited in the same way as search contexts by default. Always check settings and documentation for your running version.

Example raising the limit:

```http
PUT /_cluster/settings
{
  "persistent": {
    "script.max_compilations_rate": "200/5m"
  }
}
```

Do not raise the rate limit to mask source churn. If clients generate a new source on every request, raising the limit may simply cause nodes to spend more CPU compiling and trigger spikes.

### 4.2. Compilation limit errors

When exceeding the limit, Elasticsearch may return an error such as:

```json
{
  "error": {
    "type": "circuit_breaking_exception",
    "reason": "Too many dynamic script compilations within the configured interval"
  },
  "status": 429
}
```

Actual messages vary by version and context. Troubleshooting steps:

1. Identify script sources that change based on request values.
2. Move varying values into `params`.
3. Use stored scripts for shared logic where appropriate.
4. Check cache evictions and compilation history.
5. Increase cache size if the cache is genuinely too small.
6. Adjust the compilation rate only after measuring and addressing the root cause.

### 4.3. Monitoring compilations and cache evictions

Use the Nodes Stats API:

```http
GET /_nodes/stats/script
```

Metrics to watch:

| Metric | Meaning |
| --- | --- |
| **`script.compilations`** | Total inline script compilations on the node. |
| **`script.compilations_history`** | Compilations across recent intervals such as `5m`, `15m`, `24h`. |
| **`script.cache_evictions`** | Total entries evicted from the script cache. |
| **`script.cache_evictions_history`** | Cache evictions across recent intervals. |
| **`script.compilation_limit_triggered`** | Number of times the compilation limit was triggered. |
| **`script.contexts`** | Compilation, eviction, and limit statistics broken down by context. |

Read trends over time rather than a single cumulative total:

- Rapidly rising compilations with low evictions: workload may be generating many new scripts, or cache is large enough while sources change constantly.
- Both evictions and compilations rising: cache may be too small for the active set of concurrent scripts.
- `compilation_limit_triggered` increasing: requests are hitting the compilation rate limit.
- One context showing abnormal metrics: locate the workload in that context rather than immediately raising cluster-wide limits.

### 4.4. Source size limits

Current documentation specifies a default script size limit of 65,535 bytes. The soft limit can be raised via **`script.max_size_in_bytes`**, though overly large scripts are hard to test, review, and maintain.

Before raising the limit:

- Split logic into smaller pieces if possible.
- Eliminate duplicate code.
- Move configuration data to `params`.
- Consider precomputing data or using a native script engine for specialized cases.

Do not confuse **`script.max_size_in_bytes`** with **`script.cache.max_size`**: one caps source size, while the other controls how many compiled entries the cache retains.

## 5. Limiting Execution Cost

### 5.1. Compilation cache does not make scripts free to run

The cache only eliminates most repeated compilation costs. Each time a script executes, Elasticsearch must still run the logic over request data.

Example script query checking a condition on each candidate document:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "electronics"
          }
        },
        {
          "script": {
            "script": {
              "lang": "painless",
              "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
              "params": {
                "min_price": 250
              }
            }
          }
        }
      ]
    }
  }
}
```

The `category` filter narrows the document set before evaluating the script. A script query remains an expensive query because custom logic must evaluate candidate documents.

### 5.2. search.allow_expensive_queries

If **`search.allow_expensive_queries`** is set to `false`, script queries will not execute. This helps administrators prevent expensive query types on a cluster, though it may impact applications relying on script queries.

Before modifying this setting:

- Inventory queries and dashboards using scripts.
- Check runtime fields, script sorts, script scores, and other expensive queries.
- Test in a staging environment.
- Provide alternatives using indexed fields or structured queries where needed.

This setting is not a per-script CPU quota. It is a policy toggle allowing or blocking specific expensive query types.

### 5.3. Use doc values instead of reading _source when appropriate

In search, aggregation, and sort contexts, `doc` normally reads fields via doc values. This is an efficient access path for properly mapped fields:

```text
doc['price'].value
```

Some contexts allow accessing `_source`, but reading the entire JSON source can be costlier than fetching one field from doc values. Pick the data API matching the context and read only necessary fields.

Verify a field has a value before accessing it:

```text
if (doc['price'].size() == 0) {
  return false;
}
return doc['price'].value >= params.min_price;
```

In the runtime field context, `emit(...)` must be used to emit values; do not use `return` as in a script query.

### 5.4. Runtime fields vs. materialized fields

A runtime field computes values when a query needs that field. It is helpful for testing schemas, adding temporary logic, or avoiding reindexing during exploration.

However, if a formula is used frequently in filters, sorting, or aggregations over large datasets, precomputing the value at ingest and indexing it as a real field can be faster. In return, ingest consumes extra CPU and storage.

| Approach | Primary Cost | When Appropriate |
| --- | --- | --- |
| Runtime field | Recomputed when query needs the field | Experimentation, changing logic, low query frequency |
| Script query | Runs logic on candidate documents | Special conditions, small candidate sets |
| Ingest script + indexed field | Computed on write, persists result | Stable formula queried frequently |

For example, computing `total_score` from two fields at ingest lets search sort directly on the indexed field instead of running a script sort on every query. If source data changes, derived values must be updated to prevent stale data.

### 5.5. Regular expressions in Painless

Regular expressions can consume heavy CPU and stack depth, especially with complex patterns or long inputs. Elasticsearch includes a dedicated regex circuit breaker.

Setting **`script.painless.regex.enabled`**:

| Value | Behavior |
| --- | --- |
| **`limited`** (default) | Permits regexes while bounding complexity via **`script.painless.regex.limit-factor`**. |
| **`true`** | Permits unbounded regex complexity; disables the regex circuit breaker. |
| **`false`** | Disables regexes in Painless. |

**`script.painless.regex.limit-factor`** bounds how many characters a regex may inspect based on input length multiplied by the configured factor. It takes effect only when the regex setting is `limited`.

Example safe configuration:

```yaml
script.painless.regex.enabled: limited
```

Do not set `true` just to let one complex pattern pass. Prefer simpler patterns, cap input lengths, and use standard string operations when regexes are not truly required.

## 6. Painless Contexts and Sandbox

### 6.1. Context determines what a script can do

Painless does not expose the same set of variables and APIs everywhere. Each context defines:

- Input variables such as `doc`, `ctx`, `_source`, `params`.
- Permitted classes and methods.
- The data type the script must return or emit.
- Read or write permissions on documents.

Common contexts:

| Context | Purpose | Common Variables / Output |
| --- | --- | --- |
| Score | Compute search scores | `doc`, `params`, returns numeric score |
| Filter | Custom match condition | `doc`, `params`, returns boolean |
| Sort | Dynamic sort key | `doc`, `params`, returns matching sort value |
| Field / runtime field | Produce field values at query time | `doc`, `params`, calls `emit(...)` |
| Ingest | Transform document before indexing | `ctx`, `params`, mutates `ctx` |
| Update | Update documents | `ctx`, `params`, mutates `ctx` |
| Reindex | Transform documents during reindex | `ctx`, `params` |
| Aggregation | Calculations inside aggregations | Variables depend on aggregation context |

Never copy an ingest script into a runtime field and merely rename fields. Ingest typically operates on `ctx`; search contexts typically read doc values; runtime fields require `emit`.

### 6.2. Painless sandbox and allowlist

Painless is designed to run in a sandbox with fine-grained allowlists. Only approved classes, methods, and operations may be used. Scripts cannot arbitrarily access the filesystem, network, or OS resources to run external commands.

This is a runtime protection layer, not a substitute for Elasticsearch authorization. Users must still be restricted on who can create stored scripts, submit inline scripts, query indices, and use specific contexts.

### 6.3. Restricting script types

Elasticsearch supports two script types:

- **`inline`**: source sent directly in the request.
- **`stored`**: source stored on the cluster and invoked by ID.

The **`script.allowed_types`** setting restricts allowed types:

| Value | Meaning |
| --- | --- |
| **`inline`** | Allows only inline scripts. |
| **`stored`** | Allows only stored scripts. |
| **`none`** | Disallows all script types. |

By default, Elasticsearch allows both inline and stored scripts. Some Kibana features require inline scripts; do not set `stored` or `none` without verifying impacts on Kibana and existing applications.

Example configuration allowing only stored scripts:

```yaml
script.allowed_types: stored
```

This is a sample policy for deployments that have standardized all scripts into stored scripts. Confirm all required clients before applying.

### 6.4. Restricting contexts

**`script.allowed_contexts`** specifies which contexts are permitted to run. By default, all contexts are allowed. For example, allowing only `score` and `update`:

```yaml
script.allowed_contexts: score, update
```

Setting `none` blocks all contexts, which disables script-dependent features. Verify valid context lists and names against your running Elasticsearch version.

### 6.5. Restricting scripted metric aggregations

Scripted metric aggregations can execute heavy logic and manage large intermediate states. Elasticsearch supports a dedicated allowlist:

```yaml
search.aggs.only_allowed_metric_scripts: true
search.aggs.allowed_inline_metric_scripts: []
search.aggs.allowed_stored_metric_scripts:
  - approved-metric-v1
  - approved-metric-v2
```

This example permits only two approved stored scripts in scripted metric aggregations and blocks inline metric scripts. This is a cluster configuration policy, not a REST API body. Verify script names and allowlists prior to deployment.

## 7. Script Security in Applications

### 7.1. Principle of least privilege

- Grant create/update/delete permissions on stored scripts only to required service accounts or admin groups.
- Restrict users/API keys running scripts to required indices and contexts.
- Do not grant script-write permissions to accounts that only need search.
- Control who can update script IDs actively used in production.
- Track script changes like source code changes: review, version, audit, and rollback.

### 7.2. Never pass user data into source

Script sources must be controlled logic. Request-varying data must reside in `params`.

Never concatenate user input strings into Painless expressions. Doing so creates new sources, increases compilations, and introduces injection risks. Parameterization also cleanly separates application logic from data.

### 7.3. Validate parameters

Even with a safe source, parameters can still make a query overly broad or resource-intensive:

- Bound thresholds, multipliers, and input collection sizes.
- Validate numeric types, rejecting `NaN`/`Infinity` and out-of-range values.
- Cap input string lengths if scripts use regexes or text processing.
- Do not let clients arbitrarily choose field names, contexts, or stored script IDs without authorization checks.
- Do not allow clients to supply script sources in public APIs.

### 7.4. Never treat stored scripts as unconditionally trusted code

Stored scripts centralize source management, yet their contents remain code executing on the cluster. Only authorized roles should update them. Review sources, test performance, verify contexts, and track versions.

The Painless sandbox restricts which operations a script can perform; it does not stop a valid yet poorly written script from consuming heavy CPU across millions of documents.

## 8. REST API Hands-On: Cache, Parameters, Stored Scripts, and Runtime Fields

This lab uses a dedicated index **`lab_scripting_runtime_007`**. Run the `HEAD` request first; create the index only if that name does not exist yet. If already taken, pick another name and substitute it consistently across all requests. Create/delete operations are solely for learning environments.

### Step 1 — Check cluster and index

```http
GET /
GET /_nodes/stats/script
HEAD /lab_scripting_runtime_007
```

Record the Elasticsearch version, compilation counts, cache evictions, and compilation limits before running the lab. If the index already exists, do not overwrite it; pick a new lab name.

### Step 2 — Create index and sample data

If the index does not exist yet:

```http
PUT /lab_scripting_runtime_007
{
  "mappings": {
    "properties": {
      "name": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "discount_rate": {
        "type": "double"
      },
      "active": {
        "type": "boolean"
      },
      "description": {
        "type": "text"
      }
    }
  }
}
```

Index three products:

```http
PUT /lab_scripting_runtime_007/_doc/p-001?refresh=wait_for
{
  "name": "Keyboard",
  "category": "accessories",
  "price": 120,
  "discount_rate": 0.10,
  "active": true,
  "description": "Mechanical keyboard with compact layout."
}

PUT /lab_scripting_runtime_007/_doc/p-002?refresh=wait_for
{
  "name": "Monitor",
  "category": "display",
  "price": 320,
  "discount_rate": 0.15,
  "active": true,
  "description": "High resolution display for office work."
}

PUT /lab_scripting_runtime_007/_doc/p-003?refresh=wait_for
{
  "name": "Mouse",
  "category": "accessories",
  "price": 60,
  "discount_rate": 0.05,
  "active": false,
  "description": "Wireless mouse with ergonomic design."
}
```

### Step 3 — Run the same source with different params

First request:

```http
GET /lab_scripting_runtime_007/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
        "params": {
          "min_price": 100
        }
      }
    }
  }
}
```

The second request keeps the source unchanged and alters only the parameter:

```http
GET /lab_scripting_runtime_007/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price",
        "params": {
          "min_price": 300
        }
      }
    }
  }
}
```

Both requests share the same source and can reuse the compiled script. Results differ because thresholds differ. Contrast this with embedding `min_price` directly into `source` to see why source churn increases compilations.

### Step 4 — Create a stored script

```http
PUT _scripts/lab-price-floor-007
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].size() != 0 && doc['price'].value >= params.min_price"
  }
}
```

Use the stored script:

```http
GET /lab_scripting_runtime_007/_search
{
  "query": {
    "script": {
      "script": {
        "id": "lab-price-floor-007",
        "params": {
          "min_price": 200
        }
      }
    }
  }
}
```

Try changing the parameter again without updating the stored script. The source stays stable while the logic can be reused by multiple clients.

### Step 5 — Create a runtime field

Compute discounted price without altering mappings or index data:

```http
GET /lab_scripting_runtime_007/_search
{
  "runtime_mappings": {
    "effective_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['discount_rate'].size() != 0) { emit(doc['price'].value * (1.0 - doc['discount_rate'].value)); }"
      }
    }
  },
  "fields": [
    "effective_price"
  ],
  "query": {
    "range": {
      "effective_price": {
        "lte": 300
      }
    }
  }
}
```

The runtime field is evaluated when the query needs it. Use this approach to test logic and inspect results. If the formula becomes a frequent filter/sort condition on a large index, consider precomputing `effective_price` in an ingest pipeline and indexing it as a real field.

### Step 6 — Test a script processor with params

Create a pipeline computing discounted price:

```http
PUT _ingest/pipeline/lab-effective-price-007
{
  "description": "Calculate effective price during ingest",
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": "if (ctx.containsKey('price') && ctx.containsKey('discount_rate')) { ctx.effective_price = ctx.price * (1.0 - ctx.discount_rate); }",
        "params": {}
      }
    }
  ]
}
```

Simulate the pipeline:

```http
POST _ingest/pipeline/lab-effective-price-007/_simulate
{
  "docs": [
    {
      "_source": {
        "name": "Headset",
        "price": 200,
        "discount_rate": 0.20
      }
    }
  ]
}
```

Expected output has `effective_price` equal to `160`. The script processor executes in the ingest context and uses `ctx` to read/modify the document.

### Step 7 — Monitor cache after running

```http
GET /_nodes/stats/script
```

Compare `compilations`, `cache_evictions`, `compilation_limit_triggered`, and per-context metrics with Step 1's baseline. A small lab may not generate enough load to show dramatic changes; the goal is knowing where the metrics live and how to interpret them.

### Step 8 — Verify security policies

Check node configurations or deployment settings to confirm:

- `script.allowed_types`
- `script.allowed_contexts`
- `script.painless.regex.enabled`
- `search.aggs.only_allowed_metric_scripts`

Never alter production settings during a lab. When testing policies, use a test cluster and evaluate effects on Kibana, ingest pipelines, and applications.

### Step 9 — Clean up the lab

Delete only after confirming these are the exact practice resources:

```http
DELETE /lab_scripting_runtime_007
DELETE _ingest/pipeline/lab-effective-price-007
DELETE _scripts/lab-price-floor-007
```

Never delete stored scripts, pipelines, or indices shared by other applications; never use wildcards and never delete data directories or Docker volumes.

## 9. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Too many dynamic script compilations | Many distinct sources compiled in a short window | Parameterize, standardize sources, and check cache evictions before raising rates. |
| Compilations rising continuously | Source contains dynamic values or many script variants | Move values to `params`; consolidate shared logic. |
| High cache evictions | Cache too small for concurrently used scripts, or source churn | Measure active script count, raise `script.cache.max_size` thoughtfully. |
| Scripts recompile frequently | `script.cache.expire` too short or node evictions | Check expiration, cache size, and Nodes Stats. |
| Stored script still triggers compilation | Node lacked cached compiled entry or source was updated | Stored scripts do not skip compilation; monitor cache per node. |
| Slow script query | Script runs on many candidate documents | Add index-backed filters, narrow query, consider precomputed fields. |
| Script query rejected | `search.allow_expensive_queries` is `false` | Confirm policy; replace with indexed fields or suitable queries. |
| Cannot access `doc`/`ctx` | Wrong Painless context used | Verify variables and return types provided by the context. |
| Runtime field returns no results | Forgot `emit` or field has no value | Check `doc[field].size()` and call `emit` in runtime field context. |
| Dynamic method/field or allowlist error | Used class/method disallowed by Painless | Choose allowlisted APIs and supported context variables. |
| Regex hits circuit breaker | Pattern or input exceeds complexity limit | Simplify regex, cap input, keep setting at `limited`. |
| Script source too large | Source exceeds soft size limit | Refactor, split logic, or consider native script engine. |
| Kibana breaks after restricting script types | Inline scripts blocked | Check Kibana features; restrict script types only after testing. |
| Scripted metric rejected | Script not in metric allowlist | Update allowlist after review or use built-in aggregations. |

## 10. Operational Checklist

### Cache and compilation

1. Is the source stable across requests?
2. Are varying values moved into `params`?
3. Can stored scripts share logic?
4. Is `script.cache.max_size` sized appropriately for the active script set?
5. Is `script.cache.expire` expiring entries too early?
6. Is the compilation rate being hit frequently?
7. Are cache evictions and compilation history monitored per node and per context?

### Runtime cost

1. Does the script run on the smallest possible document set?
2. Can doc values be used instead of reading the entire `_source`?
3. Can the logic be precomputed at ingest and indexed as a field?
4. Are runtime fields used in high-frequency query workloads?
5. Are there nested loops, complex regexes, or heavy string operations?
6. Are queries blocked by `search.allow_expensive_queries`?

### Security

1. Who is permitted to create, update, and delete stored scripts?
2. Who is permitted to submit inline scripts?
3. Does `script.allowed_types` fit Kibana and applications?
4. Is `script.allowed_contexts` restricted to actual needs?
5. Are scripted metric aggregations allowlisted when needed?
6. Are inputs passed via `params` and validated?
7. Are regexes kept at `limited`?
8. Do script changes undergo review, versioning, and rollback planning?

## 11. Reinforcement Exercises

1. **Cache:** run multiple requests with sources containing different thresholds, then move the threshold into `params`. Compare compilation counts.
2. **Stored script:** create a parameterized stored script, invoke it from two different queries, and explain why the source is reused.
3. **Eviction:** design a workload with many distinct script sources. Observe cache evictions and compilation history; recommend an appropriate cache size.
4. **Compilation limit:** explain the difference between `script.max_compilations_rate` and script execution cost.
5. **Context:** write the same logic in a `filter` context and a `runtime field` context. Explain why one uses `return` and the other uses `emit`.
6. **Runtime vs. indexed field:** compute `effective_price` using a runtime field, then convert it to an ingest field. Compare search cost and ingest cost.
7. **Regex:** construct a simple pattern and a pattern capable of heavy backtracking. Keep regex at `limited` and explain the impact of `limit-factor`.
8. **Security:** configure an allowlist permitting only stored scripts and two necessary contexts. Check which applications are affected.
9. **Scripted metric:** create an allowlist for approved stored metric scripts only, and explain how versions are managed.
10. **Incident review:** when a cluster reports `Too many dynamic script compilations`, outline an investigation workflow from Nodes Stats to source code and configuration adjustments.

**Completion Criteria:** learners can explain the cache lifecycle, keep sources stable with `params`, address compilation limits using metrics, distinguish compile cost from runtime cost, select proper Painless contexts, and design allowlist/security policies without breaking required applications.

## 12. Official References

- [Elastic — Scripts, caching, and search speed](https://www.elastic.co/docs/explore-analyze/scripting/scripts-search-speed)
- [Elastic — Use parameters in your script](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-use-parameters)
- [Elastic — Scripting and security in Painless](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-security)
- [Elastic — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts)
- [Elastic — Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [Elastic — Nodes Stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
- [Elastic — Script processor](https://www.elastic.co/docs/reference/ingest-processor/script-processor)
- [Elastic — Store and retrieve scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-store-and-retrieve)
- [Elastic — Regular expressions in Painless](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-walkthrough-regular-expressions)
- [Elastic — Script query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-query)

Settings, defaults, and context names may vary by Elasticsearch version. Verify documentation for your exact version, monitor metrics per node, benchmark realistic workloads, and review script policies before deploying to production.
