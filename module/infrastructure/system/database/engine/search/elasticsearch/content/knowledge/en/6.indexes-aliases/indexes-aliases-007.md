# Verifying Template Configuration with the Simulation API

## 1. Why Simulate an Index Template Before Creating an Index?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, learners use Elasticsearch to index documents, perform full-text search using mappings and analyzers, build Query DSL, evaluate relevance scoring, run aggregations and vector search, and connect from Java or Spring Data Elasticsearch. All of these operations depend on index configuration: primary shard and replica counts, field data types, analyzers, lifecycle, and aliases.

A template configuration mistake may only surface when the application starts creating a new index. For instance, an `amount` field gets mapped as `text` instead of `scaled_float`, an index gets more shards than intended, or a read alias is never created. Once data has been written, many mapping changes cannot be fixed in place and require creating a new index and reindexing.

The **Index Template Simulation API** lets you preview the configuration Elasticsearch will assemble from component templates and index templates **without creating a real index**. It is a valuable validation step before rollouts, before rollovers, and whenever modifying templates shared across multiple development teams.

After this lesson, you will be able to:

1. Distinguish **component templates**, **composable index templates**, **index aliases**, and physical indices.
2. Explain precedence rules when components and index templates declare overlapping settings or mappings.
3. Use `POST /_index_template/_simulate` to test a draft definition and `POST /_index_template/_simulate/{name}` to inspect a saved template.
4. Use `POST /_index_template/_simulate_index/{name}` to determine the effective configuration applied to a **specific index name**.
5. Detect `index_patterns`/`priority` collisions and inspect final `settings`, `mappings`, and `aliases` values.
6. Compare simulation output against a real created index, then clean up lab resources properly.

> Lesson scope: modern Elasticsearch **composable index templates**. Request syntax uses Kibana Dev Tools Console. Examples create resources exclusively under namespace `lab-simtpl-007-*`; never apply directly to `logs-*`, `metrics-*`, or production application templates.

## 2. Concepts and Merging Rules

### 2.1. Templates Are Applied When Creating a New Index

A **component template** is a reusable configuration block holding `settings`, `mappings`, and `aliases`. By itself, a component template **does not automatically apply** to any index. A **composable index template** references components via `composed_of`, uses `index_patterns` to match index names, uses `priority` to resolve cases where multiple index templates match, and can define its own `template` block.

```mermaid
flowchart TD
    C1["Component template: lab_simtpl_007_base"] --> M["Composable index template: lab_simtpl_007"]
    C2["Component template: lab_simtpl_007_fields"] --> M
    M --> P{"Index name matches index_patterns?"}
    P -->|"Yes; template wins by priority"| I["New index: lab-simtpl-007-000001"]
    P -->|"No"| X["Index uses another template or default config"]
    M --> S["API _simulate / _simulate_index<br/>preview result"]
    I --> A["Alias lab-simtpl-007-read"]
```

An existing index **does not automatically change its mappings/settings/aliases just because a template is edited**. Templates generally affect indices or backing indices created **after** the change. Changes to existing indices require the appropriate APIs and must obey the limits of each setting/mapping type.

### 2.2. Precedence Order on Overlapping Declarations

| Case | Rule |
| --- | --- |
| Multiple **index templates** have `index_patterns` matching the same index name | Picks **one** composable index template with the highest `priority`; does not merge all matching index templates. |
| Two index templates have overlapping patterns and equal `priority` | Elasticsearch rejects the conflicting configuration when creating/updating the template; change the pattern or priority. |
| Multiple components in `composed_of` | Merged in **listed order**; later components can override colliding settings from earlier ones. |
| Index template also declares `template.settings`, `template.mappings`, `template.aliases` | Configuration directly on the index template is merged **after** components, taking higher precedence on collisions. |
| `PUT /{index}` request declares its own settings/mappings/aliases | Valid settings explicitly specified at index creation are merged last, overriding template values. |
| Both composable and legacy index templates match | Composable index templates take precedence; legacy templates are considered only when no composable template matches. |

Mapping merges follow Elasticsearch's rules rather than blindly replacing an entire JSON tree in all cases. For example, two components declaring different fields under `properties` both appear; if both define **the same field**, the higher-precedence layer can override the earlier definition during template composition. Incompatible field combinations can still trigger errors when the template or index is validated/created.

**Easy-to-miss trap:** an index matches template `lab-general-*` (priority 10) and `lab-general-prod-*` (priority 20). When creating `lab-general-prod-001`, the priority 20 template wins. Fields defined only in the priority 10 template are **not automatically inherited**; to reuse them, place them in a referenced component template.

## 3. Simulation APIs and How to Choose

| API | Question Answered | Accepts a Draft Body? |
| --- | --- | --- |
| `POST /_index_template/_simulate/{template_name}` | When composing **this named index template**, what are the resulting settings, mappings, and aliases? | Supported depending on version specs, though basic usage uses an already-saved template. |
| `POST /_index_template/_simulate` | If testing a **new/edited draft index template definition**, what is the result? | **Yes.** Body includes `index_patterns`, `composed_of`, `priority`, `template`, etc. |
| `POST /_index_template/_simulate_index/{index_name}` | For a **specific index name**, which template wins and what is the final template output? | Accepts an optional draft template body depending on version for dry-run, though the core usage checks existing templates. |

Simulation APIs require the `manage_index_templates` cluster privilege. An account with only document-write privileges on an index typically **does not** have this permission. Simulation creates no indices and does not save any index template sent in the body. However, **`PUT /_component_template` and `PUT /_index_template` in the hands-on steps do persist configuration to the cluster**; they are used to set up the lab environment.

A typical response contains:

```json
{
  "template": {
    "settings": {},
    "mappings": {},
    "aliases": {}
  },
  "overlapping": []
}
```

Meaning:

- `template.settings`: computed index settings after template composition; extra default settings or nested representations may appear.
- `template.mappings`: inherited field mappings, analyzers, and mapping definitions.
- `template.aliases`: aliases expected to be attached when the index is created.
- `overlapping`: information on templates with matching patterns that were overridden in the simulation scenario; used to spot collisions, **not** a list of merged templates.

Do not assume every response matches the minimal sample structure above; inspect the actual JSON returned by **your Elasticsearch version**, especially with `include_defaults` options and data stream templates.

## 4. Preparing the Lab Namespace

This lab requires an Elasticsearch node with REST API access, Kibana Dev Tools or an equivalent REST client, and an account with template/index management privileges in a **test environment**.

Fixed names for this lesson:

| Type | Name | Role |
| --- | --- | --- |
| Component 1 | `lab_simtpl_007_base` | Shared shards, replicas, and base mappings |
| Component 2 | `lab_simtpl_007_fields` | Additional mappings and an overriding setting for illustration |
| Index template | `lab_simtpl_007` | Composes both components and adds its own settings, mapping, and alias |
| Pattern | `lab-simtpl-007-*` | Matches only this lesson's test indices |
| Test index | `lab-simtpl-007-000001` | Used to verify simulation results |
| Read alias | `lab-simtpl-007-read` | Logical name to query the index |

Using a dedicated prefix prevents collisions with built-in/Fleet templates typically tied to `logs-*`, `metrics-*`, and system patterns. Never use overly broad patterns like `*`, `logs-*`, or very high priorities on templates serving real data.

Before starting, check whether these resources already exist:

```http
GET /_component_template/lab_simtpl_007_base
GET /_component_template/lab_simtpl_007_fields
GET /_index_template/lab_simtpl_007
HEAD /lab-simtpl-007-000001
```

`404 Not Found` here is normal if the lab has not been created before. **If these names already exist and hold someone else's data/configuration, do not overwrite them; choose your own lab namespace and update all examples consistently.**

## 5. Creating Two Sample Component Templates

### 5.1. Base Component

In Dev Tools Console:

```http
PUT /_component_template/lab_simtpl_007_base
{
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 1
    },
    "mappings": {
      "properties": {
        "@timestamp": { "type": "date" },
        "message": { "type": "text" }
      }
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

Here replicas are set to 1 so we can observe precedence changes shortly. `message` uses `text` for full-text search; `@timestamp` uses `date` for time filtering.

### 5.2. Extension Component

```http
PUT /_component_template/lab_simtpl_007_fields
{
  "template": {
    "settings": {
      "number_of_replicas": 2
    },
    "mappings": {
      "properties": {
        "service": { "type": "keyword" },
        "latency_ms": { "type": "long" }
      }
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

Neither component applies independently to an index merely by existing in the cluster. They must be referenced by an **index template**. The second component overrides `number_of_replicas` to 2 when composed **after** the base component.

You can inspect each saved component:

```http
GET /_component_template/lab_simtpl_007_base
GET /_component_template/lab_simtpl_007_fields
```

## 6. Simulating an Unsaved Index Template

This is the centerpiece step of the lesson. Send the proposed definition directly to `_simulate`; this request **neither creates nor modifies** index template `lab_simtpl_007`.

```http
POST /_index_template/_simulate
{
  "index_patterns": ["lab-simtpl-007-*"],
  "composed_of": [
    "lab_simtpl_007_base",
    "lab_simtpl_007_fields"
  ],
  "priority": 220,
  "template": {
    "settings": {
      "number_of_replicas": 0,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

**Expected result after merging:**

- `number_of_shards = 1` from `lab_simtpl_007_base`.
- `number_of_replicas = 0` from the index template's own `template.settings`: it overrides the value 2 from the second component, which had overridden 1 from the first component.
- `refresh_interval = 5s` from the index template.
- Mapping contains **five fields**: `@timestamp` (date), `message` (text), `service` (keyword), `latency_ms` (long), `event_id` (keyword).
- Alias `lab-simtpl-007-read` is present in `template.aliases`.

Actual responses may return settings in nested form:

```json
{
  "template": {
    "settings": {
      "index": {
        "number_of_shards": "1",
        "number_of_replicas": "0",
        "refresh_interval": "5s"
      }
    },
    "mappings": {
      "properties": {
        "@timestamp": { "type": "date" },
        "message": { "type": "text" },
        "service": { "type": "keyword" },
        "latency_ms": { "type": "long" },
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  },
  "overlapping": []
}
```

This is a **condensed example** highlighting the values to verify. Responses may include additional default settings or metadata; field order in JSON is insignificant. If the cluster has another template with an overlapping pattern, `overlapping` may be non-empty and expected values may differ.

### Why Might Simulation Return Unexpected Results?

If an existing template has higher priority than your draft (220) and an overlapping pattern, that template can win under template selection rules. In that case, inspect `overlapping` and existing templates rather than blaming component merging solely from the replica count.

If a component has not been created yet, a name in `composed_of` is misspelled, or mappings contain invalid configuration, the request can return an error. Simulation catches issues before creating indices filled with data; it **does not** replace load testing and actual analyzer verification.

## 7. Saving the Index Template and Simulating by Index Name

### 7.1. Save the Verified Configuration

Once the simulation matches expectations, create the index template:

```http
PUT /_index_template/lab_simtpl_007
{
  "index_patterns": ["lab-simtpl-007-*"],
  "composed_of": [
    "lab_simtpl_007_base",
    "lab_simtpl_007_fields"
  ],
  "priority": 220,
  "template": {
    "settings": {
      "number_of_replicas": 0,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  },
  "version": 1,
  "_meta": {
    "owner": "elasticsearch-learning",
    "lesson": "indexes-aliases-007"
  }
}
```

A successful response typically confirms `acknowledged: true`. This **persists cluster configuration**, unlike simulation.

### 7.2. Verify the Saved Template

```http
GET /_index_template/lab_simtpl_007

POST /_index_template/_simulate/lab_simtpl_007

POST /_index_template/_simulate_index/lab-simtpl-007-000001
```

The last two simulation APIs answer two distinct questions:

1. `_simulate/lab_simtpl_007`: what is the composed configuration of **this specific template**?
2. `_simulate_index/lab-simtpl-007-000001`: for **the index name to be created**, which template actually takes effect and what is its output?

If you simply want to know what mappings/aliases a future `lab-simtpl-007-000001` index will get, **`_simulate_index` is the most direct check**. It evaluates templates by index name, exposing priority conflicts.

Inspect `template.settings`, `template.mappings.properties`, `template.aliases`, and `overlapping`. Do not rely only on `acknowledged` from PUT: PUT confirms the template was stored, not that the target index name will select it.

### 7.3. Machine-Readable Assertions with curl and jq

For a local lab using HTTP and basic auth, you can run the following in Bash; `curl -u elastic` prompts for the password rather than exposing it on the command line:

```bash
curl --silent --show-error --fail-with-body \
  -u elastic \
  -X POST "http://127.0.0.1:9200/_index_template/_simulate_index/lab-simtpl-007-000001" |
  jq -e '
    (.template.settings.index.number_of_shards | tostring) == "1" and
    (.template.settings.index.number_of_replicas | tostring) == "0" and
    .template.settings.index.refresh_interval == "5s" and
    .template.mappings.properties["@timestamp"].type == "date" and
    .template.mappings.properties.message.type == "text" and
    .template.mappings.properties.service.type == "keyword" and
    .template.mappings.properties.latency_ms.type == "long" and
    .template.mappings.properties.event_id.type == "keyword" and
    (.template.aliases | has("lab-simtpl-007-read"))
  '
```

`jq -e` exits with code 0 when all conditions hold and non-zero if any fails. With `set -o pipefail` in a test script, `curl` failures also fail the pipeline. If the node uses TLS (common in default Elasticsearch setups), use `https://`, an appropriate CA, and configured authentication; never pass `-k` to skip certificate verification in shared environments.

To check further for competing templates:

```http
GET /_index_template
```

Inspect `index_patterns` and `priority` of relevant templates. On large clusters, filter and examine relevant templates rather than treating the entire response as a set of templates that will be merged.

## 8. Simulating Priority Changes Without Modifying Real Templates

Suppose the team plans to change replicas from 0 to 1 for new indices. Before editing the saved template, test a **draft with priority 230** on the same pattern:

```http
POST /_index_template/_simulate
{
  "index_patterns": ["lab-simtpl-007-*"],
  "composed_of": [
    "lab_simtpl_007_base",
    "lab_simtpl_007_fields"
  ],
  "priority": 230,
  "template": {
    "settings": {
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" }
      }
    },
    "aliases": {
      "lab-simtpl-007-read": {}
    }
  }
}
```

Since `230 > 220` on the same pattern, in this **simulated scenario** the draft template takes precedence. Expect `template.settings.index.number_of_replicas` to be `1`, and `overlapping` may list `lab_simtpl_007` as overridden by the draft.

**Verify non-persistence:**

```http
POST /_index_template/_simulate_index/lab-simtpl-007-000002
```

This **by-index** simulation request carries no draft body; it evaluates only configurations saved in the cluster. The replica value must still be `0`, because the `_simulate` call above **did not update** `lab_simtpl_007`. If the value differs, check other templates, concurrent changes, or target cluster/permissions before drawing conclusions.

Note: do not create **two real templates** with identical patterns and equal priorities just to test conflicts; Elasticsearch rejects overlapping templates at the same priority level. Changing priorities must be deliberate, especially around Fleet or data stream templates.

## 9. Comparing Against an Actually Created Index

Simulation tests **projected configuration from templates**. For final acceptance, in the lab cluster you can create an empty index matching the simulated name:

```http
PUT /lab-simtpl-007-000001

GET /lab-simtpl-007-000001/_settings?flat_settings=true

GET /lab-simtpl-007-000001/_mapping

GET /lab-simtpl-007-000001/_alias/lab-simtpl-007-read
```

Expect the index to have one primary shard, zero replicas, a `5s` refresh interval, mappings containing five fields, and alias `lab-simtpl-007-read` pointing to that index. In `_settings?flat_settings=true`, many settings appear as `index.number_of_shards`/`index.number_of_replicas` with string values.

**Do not put extra settings/mappings inside the create-index body during this verification.** If you write:

```http
PUT /lab-simtpl-007-000003
{
  "settings": {
    "number_of_replicas": 1
  }
}
```

then `1` replica declared explicitly in the create request can **override** the template's `0` replicas. The outcome is then no longer a pure template test. Index `000003` is only a supplementary example; if you create it, remember to clean it up separately.

An index created before a template change does not automatically adopt new mappings/settings just because a later simulation looks different. Inspect new indices, and use mapping/settings/alias update APIs or a reindex plan when changes are needed for existing data.

## 10. Common Pitfalls When Testing Templates

| Symptom | Explanation / Resolution |
| --- | --- |
| `_simulate_index` returns unexpected fields or settings | Another template with higher `priority` may be winning; inspect `index_patterns`, `priority`, and `overlapping`. |
| Simulating by template looks right, simulating by index differs | The two APIs test different scopes: a named template vs. whichever template takes effect for a concrete index name. |
| Component template created successfully, yet index lacks its mappings | The component is not listed in `composed_of` on the winning index template. |
| Final replica count is 0 instead of 2 | `template.settings` on the index template overrode the trailing component. |
| `404` when simulating a named template | Template name does not exist yet, wrong cluster, or wrong endpoint; use `_simulate` with a body to test a draft. |
| `400` when creating an index template | Invalid JSON, missing required component, invalid mapping/setting, or another template overlaps pattern and priority. Read `error.reason` and `root_cause`. |
| `403` on simulation APIs | Account lacks cluster privilege `manage_index_templates`; do not grant broad admin rights to application accounts. |
| Real index created, yet alias is missing | Index may not match the pattern, another template won, or the alias was absent from the winning template. |
| Template updated, yet old indices remain unchanged | Templates apply at **creation time of new indices/backing indices**, not as a bulk update to existing indices. |
| Simulation succeeds, yet index creation or ingest fails | Simulation does not validate runtime behavior: ingest pipelines, analyzers, write permissions, lifecycle policies, resource constraints, or incompatible data can still fail subsequent steps. |

### Data Stream and Built-In Template Scenarios

If a template includes `data_stream`, its index pattern can apply when creating a **data stream/backing index**; aliases inside the template may behave as **data stream aliases**, with different rules from index aliases. Do not apply regular index alias examples from this lesson directly to data stream rollover or routing. With Fleet/Elastic Agent, built-in and integration-managed templates have their own patterns and priorities. Using an isolated lab namespace to avoid overlaps is safer than pushing priorities to extremes.

## 11. Cleaning Up Lab Resources

Pure `_simulate` requests **create no indices and add no templates**, so simulating a draft requires no cleanup. However, the `PUT` requests in this lesson created **component templates**, an **index template**, and potentially **test indices**.

Run these delete requests only after confirming they are resources **created by this lab** and not used by any other application. Execute **in order**:

```http
# Only if index 000001 was created in step 9:
DELETE /lab-simtpl-007-000001

# Only if example index 000003 was created:
DELETE /lab-simtpl-007-000003

# Remove template references before deleting components:
DELETE /_index_template/lab_simtpl_007

DELETE /_component_template/lab_simtpl_007_fields

DELETE /_component_template/lab_simtpl_007_base
```

In **Kibana Dev Tools Console**, lines starting with `#` are comments. If you did not create `000003`, skip deleting it; a 404 on an uncreated resource does not mean other resources were lost.

This order avoids deleting component templates while still referenced by an index template. Alias `lab-simtpl-007-read` attached to the index disappears when the sole index carrying it is deleted. Never delete an alias or template sharing a name with someone else's shared resource.

Confirm cleanup:

```http
GET /_index_template/lab_simtpl_007
GET /_component_template/lab_simtpl_007_fields
GET /_component_template/lab_simtpl_007_base
HEAD /lab-simtpl-007-000001
```

These requests are expected to return `404` for deleted resources unless another job recreates them. Deleting indices is a **potentially data-destroying operation**; never use wide wildcards or run `DELETE` on a production cluster to "verify simulation results."

## 12. Reinforcement Exercises

1. **Trace composition order:** change `number_of_replicas` in the second component from 2 to 3 and re-run `_simulate/lab_simtpl_007`. Why is the final value still 0?
2. **Swap component order:** in a **draft** sent to `_simulate`, reverse the two names in `composed_of` while removing `number_of_replicas` from the index template. Predict whether replicas will be 1 or 2 and compare with the response.
3. **Verify mapping:** add field `host.ip` of type `ip` to the draft. Use simulation to inspect `template.mappings.properties` and explain why dynamic mapping should not infer IP addresses as text.
4. **Test index names:** simulate `lab-simtpl-007-000002` and `other-simtpl-007-000001`. Explain the difference when the second index misses this lesson's `index_patterns`.
5. **Rollout scenario:** an application needs to change a field mapping on an index that already holds data. Outline how to simulate the new template, create a new index, reindex, and switch read/write aliases cleanly without corrupting live data.
6. **Automated testing:** using `curl`/`jq`, write an intentionally failing assertion (e.g., expecting 2 replicas) and then fix it; identify which exit code CI should use to halt rollout.

**Completion criteria:** learners can distinguish template simulation from index-name simulation, accurately determine post-merge shard/replica counts and mappings, interpret `overlapping`, verify that sending a draft body to `_simulate` does not persist a template, and cleanly remove all lab resources they created.

## 13. Official References

- [Elastic — Index templates](https://www.elastic.co/docs/manage-data/data-store/templates)
- [Elastic — Simulate multi-component templates](https://www.elastic.co/docs/manage-data/data-store/templates/simulate-multi-component-templates)
- [Elasticsearch API — Simulate an index template](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-simulate-template)
- [Elasticsearch API — Simulate an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-simulate-index-template)
- [Elasticsearch API — Create or update an index template](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-put-index-template)
- [Elasticsearch API — Create or update a component template](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-put-component-template)

When applying in real systems, cross-check the API documentation for **your running Elasticsearch version** and inspect existing cluster templates before altering `priority` or `index_patterns`.
