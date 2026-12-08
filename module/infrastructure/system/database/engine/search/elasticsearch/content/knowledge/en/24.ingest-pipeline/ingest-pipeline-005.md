# Enrich Processor and Merging Information from Reference Data

## 1. The problem of enriching information at ingest time

An ordering system might receive only an `email`, `product_id`, or IP address from an upstream data source. For search and analytics, however, the application needs customer names, segments, product details, regions, or the department managing an IP.

You could call another service to look up each record, but that increases ingestion complexity and introduces external service dependencies. Elasticsearch provides the **Enrich processor** to look up reference data prepared in an index and add the matching fields to documents passing through an ingest pipeline.

Examples:

- An order has an `email` → add the customer's name and segment.
- A log has an `ip` → add the network name or owning department.
- An event has coordinates → add a postal code or district.
- A transaction has an amount and effective date → add an applicable policy tier based on a value range.

This lesson belongs to the **Ingest pipeline** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document full-text indexing and search, mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. The enrich processor is an ingest-flow step for adding reference data before a document is stored in its target index.

After this lesson, you will be able to distinguish source indices from enrich indices, create and execute enrich policies, configure the processor, simulate pipelines, work with the three policy types (`match`, `range`, `geo_match`), and manage reference data updates.

## 2. How does the Enrich processor work?

The Enrich processor does not query the source index directly in the usual way every time a document arrives. First, you declare an **enrich policy** describing:

- Which source index holds the reference data.
- Which match type to use.
- Which field in the source index to match against.
- Which fields will be copied onto incoming documents.
- Whether reference documents should be filtered with a Query DSL query.

Next, you **execute the policy**. Elasticsearch reads matching data from the source index and builds an internal enrich index optimized for lookups. An ingest pipeline containing an enrich processor uses this enrich index to look up data as documents pass through the pipeline.

```mermaid
flowchart TD
    A["Source index: reference data"] --> B["Enrich policy"]
    B --> C["Execute policy"]
    C --> D["Internal enrich index"]
    E["Incoming document"] --> F["Ingest pipeline"]
    D --> F
    F --> G["Enrich processor"]
    G --> H["Enriched document"]
    H --> I["Target index"]
```

For example, the source index stores customer profiles:

```json
{
  "email": "mardy.brown@example.com",
  "first_name": "Mardy",
  "last_name": "Brown",
  "segment": "premium"
}
```

A new order document only has:

```json
{
  "order_id": "ORD-1001",
  "email": "mardy.brown@example.com",
  "amount": 1250000
}
```

After enrichment, the document can be augmented with:

```json
{
  "order_id": "ORD-1001",
  "email": "mardy.brown@example.com",
  "amount": 1250000,
  "customer": {
    "email": "mardy.brown@example.com",
    "first_name": "Mardy",
    "last_name": "Brown",
    "segment": "premium"
  }
}
```

Reference data is copied into the target document at ingest time. Already-stored documents do not automatically update when the customer profile changes in the source index.

## 3. Core components

| Component | Role | Editable directly? |
|---|---|---|
| Source index | Stores original reference data | Yes, via normal Index/Document APIs. |
| Enrich policy | Describes source index, match type, and fields to copy | Do not treat a created policy as freely editable in place; create a new policy when changing the definition. |
| Enrich index | Prepared dataset optimized for lookup | No; it is a system index managed by Elasticsearch. |
| Ingest pipeline | Sequence of processors transforming incoming documents | Yes, via the Ingest Pipeline API. |
| Enrich processor | Looks up by policy and adds data to `target_field` | Configured inside the pipeline. |
| Target index | Stores documents after ingest | Yes, per application mappings and privileges. |

Enrich indices are named starting with `.enrich-*`; they are read-only system indices force-merged for retrieval efficiency. They should only be used via the enrich processor or ES|QL `ENRICH`; do not use them as ordinary application indices.

## 4. Choosing an enrich policy type

Elasticsearch supports three policy types:

| Policy type | How it matches | Suitable use cases |
|---|---|---|
| `match` | Exact value via term query | Email, customer ID, product ID, country code. |
| `range` | Input value falls within a range field in source documents | IP within a network CIDR, date within an effective window, amount within a pricing tier. |
| `geo_match` | Spatial relation between geometry in source index and location/shape in input document | Coordinates inside a district polygon, postal code by region. |

Choose the policy type based on data type and business semantics. Do not use `match` as a substitute for range lookups, or `geo_match` for exact radius distance checks.

## 5. Preparing a source index for a match policy

Suppose the application wants to add customer profiles to orders based on email. Create the source index:

```http
PUT /users-reference
{
  "mappings": {
    "properties": {
      "email": {
        "type": "keyword"
      },
      "first_name": {
        "type": "keyword"
      },
      "last_name": {
        "type": "keyword"
      },
      "segment": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      }
    }
  }
}
```

The `email` field uses `keyword` for exact matching. If a `text` field tokenized by an analyzer were used, the lookup might no longer match the intact email address as intended.

Index reference data:

```http
PUT /users-reference/_doc/user-001?refresh=wait_for
{
  "email": "mardy.brown@example.com",
  "first_name": "Mardy",
  "last_name": "Brown",
  "segment": "premium",
  "active": true
}

PUT /users-reference/_doc/user-002?refresh=wait_for
{
  "email": "alex.nguyen@example.com",
  "first_name": "Alex",
  "last_name": "Nguyen",
  "segment": "standard",
  "active": true
}
```

Verify the data:

```http
GET /users-reference/_search
{
  "query": {
    "match_all": {}
  }
}
```

Before creating a policy, confirm the source index contains documents, the match field exists, and the fields to be enriched are indexed.

## 6. Creating a match enrich policy

Create a policy matching on `email` and extracting name and segment:

```http
PUT /_enrich/policy/users-by-email
{
  "match": {
    "indices": ["users-reference"],
    "match_field": "email",
    "enrich_fields": [
      "first_name",
      "last_name",
      "segment"
    ],
    "query": {
      "term": {
        "active": true
      }
    }
  }
}
```

Meaning:

- `indices`: one or more source indices.
- `match_field`: field used for matching in the source index.
- `enrich_fields`: fields to copy to the incoming document.
- `query`: optional filter selecting which reference documents enter the enrich index. Here only active profiles are included.

If `query` is omitted, the policy includes all matching documents in the source index. When a policy spans multiple source indices, they must share a compatible `match_field`.

A `match` policy relies on exact values. Normalize emails, codes, or IDs in both the source and incoming documents. Differences in casing, extra whitespace, or formatting can prevent lookups from matching.

## 7. Executing the policy to build the enrich index

Creating a policy is not enough to use it. You must execute the policy:

```http
PUT /_enrich/policy/users-by-email/_execute
```

By default, the request waits until the enrich index is ready before returning a response. For large source indices, you can run it asynchronously:

```http
PUT /_enrich/policy/users-by-email/_execute?wait_for_completion=false
```

The asynchronous response includes a task ID. Monitor the task via the Task Management API:

```http
GET /_tasks/<task_id>
```

Only reference the policy in a pipeline after execution completes successfully. If the task is `RUNNING`, `SCHEDULED`, or `FAILED`, do not treat the enrich index as ready.

Executing a policy builds an internal enrich index from the source index data at execution time. The enrich index is not an editable replica via regular document APIs.

## 8. Creating an ingest pipeline with an enrich processor

After the policy executes successfully, create the pipeline:

```http
PUT /_ingest/pipeline/enrich-order-customer
{
  "description": "Add customer profile fields to incoming orders",
  "processors": [
    {
      "enrich": {
        "tag": "lookup-customer-by-email",
        "description": "Enrich order with customer reference data",
        "policy_name": "users-by-email",
        "field": "email",
        "target_field": "customer",
        "max_matches": 1,
        "ignore_missing": true,
        "override": false
      }
    }
  ]
}
```

Key fields:

- `policy_name`: name of the executed enrich policy.
- `field`: field in the incoming document to match against the policy's `match_field`.
- `target_field`: destination field holding the added enrichment data.
- `max_matches`: maximum number of matching reference documents returned for an incoming document.
- `ignore_missing`: skip the processor if the input field is missing.
- `override`: whether to overwrite existing non-null values in `target_field`.
- `tag`: processor identifier for easier error tracking and statistics.

In this example, `override: false` preserves existing non-null values in `customer`. If you want new reference data to replace the old `target_field`, use `override: true`, which is also the default.

## 9. Understanding target_field and max_matches

The enrich processor adds both the match field and the fields listed in `enrich_fields` into `target_field`.

With `max_matches: 1`, `target_field` is a JSON object:

```json
{
  "customer": {
    "email": "mardy.brown@example.com",
    "first_name": "Mardy",
    "last_name": "Brown",
    "segment": "premium"
  }
}
```

When `max_matches` is greater than 1, `target_field` becomes a JSON array:

```json
{
  "network_matches": [
    {
      "range": "10.100.0.0/16",
      "name": "production"
    },
    {
      "range": "10.100.34.0/24",
      "name": "production-subnet"
    }
  ]
}
```

The maximum value of `max_matches` is 128 to prevent output documents from growing excessively large. Use higher values only when business logic genuinely requires multiple matches.

## 10. Simulating the pipeline before indexing

Use the Simulate Ingest API to test the pipeline without writing documents to the target index:

```http
POST /_ingest/pipeline/enrich-order-customer/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "ORD-1001",
        "email": "mardy.brown@example.com",
        "amount": 1250000
      }
    },
    {
      "_source": {
        "order_id": "ORD-1002",
        "email": "unknown@example.com",
        "amount": 800000
      }
    },
    {
      "_source": {
        "order_id": "ORD-1003",
        "amount": 450000
      }
    }
  ]
}
```

Expected results:

- `ORD-1001` gets a `customer` object containing name and segment.
- `ORD-1002` has no `customer` data because the email was not found in the enrich index.
- `ORD-1003` skips the enrich processor because `email` is missing and `ignore_missing: true`.

If the `email` field exists but has no matching record in the enrich index, the processor simply has no data to add to `customer`; this is a non-match case, distinct from a processor execution error.

The `verbose=true` parameter lets you view results after each processor. This is useful when pipelines combine normalization, `set`, `rename`, `enrich`, or `script` steps.

Simulate only tests how the pipeline transforms sample documents. Index a few documents into a test index and read them back with the Get API to verify mappings and actual stored results before deployment.

## 11. Indexing documents through a pipeline

Create the target index with explicit mappings:

```http
PUT /orders-enriched
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "email": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "customer": {
        "properties": {
          "email": {
            "type": "keyword"
          },
          "first_name": {
            "type": "keyword"
          },
          "last_name": {
            "type": "keyword"
          },
          "segment": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Send a document through the pipeline using the `pipeline` query parameter:

```http
PUT /orders-enriched/_doc/ORD-1001?pipeline=enrich-order-customer
{
  "order_id": "ORD-1001",
  "email": "mardy.brown@example.com",
  "amount": 1250000
}
```

Read back the document:

```http
GET /orders-enriched/_doc/ORD-1001
```

Confirm that `customer.first_name`, `customer.last_name`, and `customer.segment` were added properly. If the document was not enriched, check that the policy was executed, the email matches exactly, and the request invoked the correct pipeline.

## 12. Attaching a default pipeline to an index

If every document written to an index needs enrichment, you can configure `index.default_pipeline`:

```http
PUT /orders-with-default-enrich
{
  "settings": {
    "index.default_pipeline": "enrich-order-customer"
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "email": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      }
    }
  }
}
```

When indexing documents into this index, the default pipeline is applied if the request does not specify another pipeline. To explicitly choose a pipeline per request, use the `pipeline` query parameter.

A request can explicitly skip the default pipeline using `pipeline=_none`. This rule does not skip `index.final_pipeline`.

Elasticsearch also supports `index.final_pipeline`, which runs after the request/default pipeline and cannot be bypassed by sending `pipeline=_none`. Use a final pipeline for mandatory index-level normalization steps once you understand its execution order and impact.

Do not attach a default pipeline to a shared index if some write flows lack the required input fields. In those cases, configure `ignore_missing`, `if` conditions, or split pipelines by data flow.

## 13. Range policy: looking up by value range

A range enrich policy is used when an incoming document has a single value and the source index stores a range field. For instance, logs contain IP addresses and need to look up the corresponding network block.

Create the source index:

```http
PUT /network-reference
{
  "mappings": {
    "properties": {
      "ip_range": {
        "type": "ip_range"
      },
      "network_name": {
        "type": "keyword"
      },
      "department": {
        "type": "keyword"
      }
    }
  }
}
```

Index network blocks:

```http
PUT /network-reference/_doc/1?refresh=wait_for
{
  "ip_range": "10.100.0.0/16",
  "network_name": "production",
  "department": "OPS"
}

PUT /network-reference/_doc/2?refresh=wait_for
{
  "ip_range": "10.200.0.0/16",
  "network_name": "analytics",
  "department": "DATA"
}
```

Create the range policy:

```http
PUT /_enrich/policy/network-by-ip
{
  "range": {
    "indices": ["network-reference"],
    "match_field": "ip_range",
    "enrich_fields": [
      "network_name",
      "department"
    ]
  }
}
```

Execute the policy:

```http
PUT /_enrich/policy/network-by-ip/_execute
```

Create the pipeline:

```http
PUT /_ingest/pipeline/enrich-network
{
  "processors": [
    {
      "enrich": {
        "policy_name": "network-by-ip",
        "field": "client_ip",
        "target_field": "network",
        "max_matches": 10
      }
    }
  ]
}
```

Incoming document:

```http
POST /network-events/_doc?pipeline=enrich-network
{
  "event_id": "EVT-100",
  "client_ip": "10.100.34.1"
}
```

The address `10.100.34.1` falls within `10.100.0.0/16`, so the document is enriched with the network name and department. Range policies can also be used with numeric or date ranges, provided the input value type and range field are compatible.

**Important limitation:** a range enrich policy matches a single input value against a range in the enrich index. Matching an input range against another range is not supported.

## 14. Geo match policy: looking up by geographic area

A geo match policy fits when the source index stores polygons or geographic geometries and incoming documents contain coordinates or shapes to match against.

Create a source index with `geo_shape`:

```http
PUT /postal-area-reference
{
  "mappings": {
    "properties": {
      "boundary": {
        "type": "geo_shape"
      },
      "postal_code": {
        "type": "keyword"
      },
      "district": {
        "type": "keyword"
      }
    }
  }
}
```

Index a sample reference area:

```http
PUT /postal-area-reference/_doc/1?refresh=wait_for
{
  "boundary": {
    "type": "envelope",
    "coordinates": [
      [106.60, 10.90],
      [106.80, 10.70]
    ]
  },
  "postal_code": "700000",
  "district": "central"
}
```

Create the `geo_match` policy:

```http
PUT /_enrich/policy/postal-area
{
  "geo_match": {
    "indices": ["postal-area-reference"],
    "match_field": "boundary",
    "enrich_fields": [
      "postal_code",
      "district"
    ]
  }
}
```

Execute the policy:

```http
PUT /_enrich/policy/postal-area/_execute
```

Create the pipeline:

```http
PUT /_ingest/pipeline/enrich-postal-area
{
  "processors": [
    {
      "enrich": {
        "policy_name": "postal-area",
        "field": "location",
        "target_field": "geo_context",
        "shape_relation": "INTERSECTS"
      }
    }
  ]
}
```

Incoming document:

```http
POST /delivery-events/_doc?pipeline=enrich-postal-area
{
  "event_id": "DEL-001",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
```

The source index uses `geo_shape`; the input field can be `geo_point` or a compatible geometry. `shape_relation` controls the spatial relationship and defaults to `INTERSECTS`. Supported values include `INTERSECTS`, `DISJOINT`, `WITHIN`, and `CONTAINS`; verify the relation direction for your shape pair and test boundary-touching cases.

Geo match checks geometric relations, not radius queries. If business logic asks for "within 2 km of this location," use `geo_distance` in a search query or appropriate geospatial processing rather than interpreting `geo_match` as a distance measurement.

## 15. Filtering reference data directly in the policy

The `query` property in a policy allows only a subset of source documents to be included in the enrich index. For example, enrich only products currently approved for sale:

```http
PUT /_enrich/policy/active-products
{
  "match": {
    "indices": ["product-reference"],
    "match_field": "product_id",
    "enrich_fields": [
      "product_name",
      "brand",
      "category"
    ],
    "query": {
      "bool": {
        "filter": [
          {
            "term": {
              "active": true
            }
          },
          {
            "term": {
              "region": "VN"
            }
          }
        ]
      }
    }
  }
}
```

The policy's `query` runs against the source index when the policy is executed. If statuses or regions change, you must re-execute the policy so the enrich index reflects the updated reference set.

Include only truly needed fields in `enrich_fields`. Enriching documents with excessive metadata increases target document size, ingest cost, and index storage.

## 16. Multiple source indices in the same policy

A policy can span multiple source indices. The indices must share a compatible `match_field`.

For example, multiple data regions might be stored by month or region:

```http
PUT /_enrich/policy/users-all-regions
{
  "match": {
    "indices": [
      "users-reference-vn",
      "users-reference-sg"
    ],
    "match_field": "email",
    "enrich_fields": [
      "first_name",
      "last_name",
      "region"
    ]
  }
}
```

Before using multiple source indices, confirm:

- The match field exists in every index.
- Mapping types are compatible.
- Names and types of `enrich_fields` are consistent.
- There are no duplicate keys causing ambiguous results.
- The policy's filter query makes sense across all indices.

If the same email appears in multiple source indices with conflicting data, define canonical data rules upstream. Do not rely on arbitrary result ordering to pick the right profile.

## 17. Error configuration and conditional processor execution

The `enrich` processor supports standard ingest processor options:

- `if`: run only when the conditional expression evaluates to true.
- `ignore_failure`: ignore processor errors instead of failing the pipeline.
- `on_failure`: handle errors at the processor or pipeline level.
- `tag`: assign a label to identify the processor.
- `description`: describe its purpose.

Example enriching only when the document has an email:

```http
PUT /_ingest/pipeline/enrich-when-email-present
{
  "processors": [
    {
      "enrich": {
        "policy_name": "users-by-email",
        "field": "email",
        "target_field": "customer",
        "if": "ctx.email != null",
        "ignore_missing": true,
        "on_failure": [
          {
            "set": {
              "field": "enrich_error",
              "value": "customer_lookup_failed"
            }
          }
        ]
      }
    }
  ]
}
```

Do not apply `ignore_failure: true` carelessly. If enrichment is required for a document to be valid, ignoring errors can leave data missing metadata without the application noticing. Choose clearly between failing fast, flagging errors for later handling, or allowing the document to proceed.

Distinguish three scenarios:

| Scenario | Behavior to understand |
|---|---|
| Input field does not exist | `ignore_missing: true` allows the processor to skip. |
| Field exists but no matching record | No data added; this can be normal for reference lookups. |
| Processor encounters execution error | Handled via `on_failure`, `ignore_failure`, or by failing the pipeline as configured. |

## 18. Processor order in the pipeline

Processors execute in declared order. With `enrich`, normalize the match key before looking it up, and perform steps that depend on the enriched data afterward.

Example:

```http
PUT /_ingest/pipeline/normalize-and-enrich-user
{
  "processors": [
    {
      "trim": {
        "field": "email",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "field": "email",
        "ignore_missing": true
      }
    },
    {
      "enrich": {
        "policy_name": "users-by-email",
        "field": "email",
        "target_field": "customer",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "field": "customer_lookup_done",
        "value": true,
        "if": "ctx.customer != null"
      }
    }
  ]
}
```

The source index must also follow the same email normalization rules. If only incoming documents are normalized while the source index is not, lookups can still fail to match.

If a pipeline has multiple steps, use `_simulate?verbose=true` to inspect the document after each processor and pinpoint which step corrupts data.

## 19. Updating reference data and refreshing policies

An enrich index is a snapshot created when the policy is executed. When the source index changes, the existing enrich index does not update automatically.

Refresh workflow:

1. Update or index new documents in the source index.
2. Wait for source data to become searchable, or use appropriate refresh options during writes.
3. Re-execute the enrich policy.
4. Wait for the policy execution to complete successfully.
5. Continue ingesting new documents with the pipeline.

Example:

```http
PUT /users-reference/_doc/user-001?refresh=wait_for
{
  "email": "mardy.brown@example.com",
  "first_name": "Mardy",
  "last_name": "Brown",
  "segment": "enterprise",
  "active": true
}

PUT /_enrich/policy/users-by-email/_execute
```

After the new execution, subsequently ingested documents will use the new enrich index.

**Previously enriched documents do not automatically change.** If stored data needs to be updated, you must re-run the pipeline on older data—usually by reindexing into a new index with a destination pipeline, then verifying and switching aliases according to your deployment workflow.

Reindex outline example:

```http
POST /_reindex
{
  "source": {
    "index": "orders-enriched-v1"
  },
  "dest": {
    "index": "orders-enriched-v2",
    "pipeline": "enrich-order-customer"
  }
}
```

Reindex reads older documents, runs the destination pipeline, and writes the enriched documents to the new index. Verify mappings, document counts, errors, and sample results before switching aliases.

## 20. Safely changing policy definitions

An already-created enrich policy should not be treated as a configuration that can be edited arbitrarily in place. When you need to change source indices, the match field, enrich fields, or policy type, create a new policy and switch pipelines to the new policy.

Recommended workflow:

1. Create the source index or update reference data.
2. Create a new versioned policy, such as `users-by-email-v2`.
3. Execute the new policy and wait for completion.
4. Create a new pipeline version or update the pipeline to use the new policy.
5. Simulate and test indexing a few documents.
6. Switch the ingest flow to the new pipeline.
7. Monitor results before deleting the old policy once no pipelines use it.

Versioned naming makes rollback easier if the new policy returns incorrect results or increases ingest errors.

## 21. Performance and operational limits

The `enrich` processor performs lookup operations and can slow down ingest pipelines. It suits reference data that changes infrequently, and is unsuitable for attaching real-time data with continuous high-frequency updates.

Guidelines:

- Keep source indices holding reference data lean with clear mappings.
- Include only necessary fields in `enrich_fields`.
- Avoid large `max_matches` values unless needed.
- Execute policies outside peak hours when reference datasets are large.
- Benchmark the pipeline at near-production ingest rates.
- Monitor ingest latency, CPU, heap, queues, and HTTP 429 errors.
- For heavy workloads, evaluate co-locating or arranging `ingest` and `data` node roles appropriately to reduce remote search operations.
- Monitor enrich caches and coordinator settings if tuning is needed after measurement.

The enrich coordinator batches lookups from processors into multi-searches for efficiency. However, concurrent lookups and queues still have limits. During ingest bursts, queues can fill up and return 429 errors; increasing queue sizes consumes more memory, so adjust only after identifying the bottleneck.

Do not use the enrich processor as a general-purpose database join or a strongly real-time consistent data source. If data changes continuously, consider application-side lookups, synchronous upstream updates, or data modeling to avoid ingest-time enrichment.

## 22. Security and access privileges

To use an enrich policy, an account needs read privileges on the source indices and the built-in `enrich_user` role. Policy management operations require the `manage_enrich` cluster privilege. Creating pipelines and writing to target indices also require privileges matching the APIs called.

Principles:

- Separate policy management accounts from routine ingest accounts.
- Grant read privileges only on necessary source indices.
- Restrict enrich policy management privileges to the appropriate operations team.
- Grant write privileges on target indices scoped strictly to each application.
- Do not let clients arbitrarily choose policies or target fields if doing so could expose metadata.
- Avoid enriching sensitive fields unnecessary for search functionality.
- Audit who modifies policies, pipelines, and source reference data.

The enrich processor can copy personal data or internal metadata into many target indices. When access permissions change on the source, already-enriched documents retain their copied data until updated or reindexed.

## 23. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pipeline reports policy not found | Policy not created yet or wrong `policy_name` | Verify policy and name in processor. |
| Policy exists but processor does not enrich | Policy has not been executed successfully yet | Execute policy and wait for `COMPLETE` status. |
| No match even though keys look identical | Casing, whitespace, data type, or field path mismatch | Normalize both sides and inspect mappings. |
| Enrich target gets overwritten | `override` defaults to `true` | Set `override: false` to preserve existing non-null values. |
| Missing input field fails pipeline | `ignore_missing` defaults to `false` | Enable `ignore_missing` or `if` condition if missing field is valid. |
| Target field becomes array unexpectedly | `max_matches` is greater than 1 | Set `max_matches: 1` if only one match is needed. |
| Geo lookup does not match | Source is not `geo_shape` or input is not a compatible geometry | Check mappings and coordinate data. |
| Range lookup does not match | Range field and input value have incompatible types | Use proper range mappings such as `ip_range`, `date_range`, or numeric range. |
| Source updated but enrich still returns old data | Policy was not re-executed | Execute policy to build a new enrich index. |
| Old documents keep old metadata | Enrich runs only at ingest time; old documents do not auto-refresh | Reindex or reprocess data through the pipeline. |
| Slow ingest after adding enrich | Lookups add pipeline overhead or source index is large | Measure pipeline, reduce enrich fields/matches, and check coordinator/cache. |
| Ingest returns HTTP 429 | Enrich lookup queue overloaded | Check concurrency and queues; raise limits only after assessing memory. |
| Policy execute returns 403 | Missing `manage_enrich` cluster privilege | Grant the proper privilege to the operations account. |

## 24. Practice exercises

**Exercise 1 — Choosing a policy.** An order contains `product_id` and needs the product name looked up by exact code. Which policy is used?

*Answer:* `match`, with a match field of type `keyword` or an appropriate data type enabling term matching.

**Exercise 2 — Reference data.** Why must an enrich policy be executed before using it in a pipeline?

*Answer:* Executing the policy builds an internal enrich index optimized for lookups. A newly created policy does not yet have a ready enrich index.

**Exercise 3 — Range.** A log has IP `10.100.34.1`, and the source index stores `ip_range` as `10.100.0.0/16`. Which policy should be chosen?

*Answer:* `range`, because a single input IP value is matched against a range field in the source index.

**Exercise 4 — Geo.** The source index stores polygons using `geo_shape`, and incoming documents contain store coordinates. Which policy should be chosen?

*Answer:* `geo_match`, with a `geo_shape` match field on the source and a `geo_point` or compatible geometry on the input field.

**Exercise 5 — max_matches.** When `max_matches=5`, what structural type is the target field?

*Answer:* A JSON array, holding up to five matching results.

**Exercise 6 — override.** The target field already has non-null values and the processor sets `override: false`. What happens?

*Answer:* Existing non-null values will not be overwritten by the processor.

**Exercise 7 — New data.** The source index just updated customer segments. Documents ingested afterward still receive old segments. What needs checking?

*Answer:* Whether the policy was re-executed after the source index update and whether the execution task finished.

**Exercise 8 — Old documents.** Why do orders indexed last week not automatically receive new metadata after executing the policy?

*Answer:* The enrich processor runs inside the ingest pipeline. Executing the policy only updates the enrich index for subsequent lookups; old documents must be reindexed or reprocessed.

**Exercise 9 — Missing fields.** When `email` may be absent in some events, what should be configured?

*Answer:* Use `ignore_missing: true` or an appropriate `if` condition, then verify the pipeline still produces valid documents.

**Exercise 10 — Real-time.** A reference table changes continuously every second. Is the enrich processor ideal?

*Answer:* No. Enrich is suited for relatively stable reference data; for real-time data, consider application-level lookups or another synchronization architecture.

## 25. References

- [Elastic — Data enrichment](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/data-enrichment): source index architecture, enrich policy, enrich index, and data lifecycle.
- [Elastic — Set up an enrich processor](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/set-up-an-enrich-processor): preparation steps, policy execution, pipeline configuration, data updates, and privilege requirements.
- [Elastic — Enrich processor reference](https://www.elastic.co/docs/reference/ingest-processor/enrich-processor): `policy_name`, `field`, `target_field`, `max_matches`, `override`, `ignore_missing`, `shape_relation`, and error handling.
- [Elastic — Exact value enrich example](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/example-enrich-data-based-on-exact-values): match policy example by email.
- [Elastic — Range enrich example](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/example-enrich-data-by-matching-value-to-range): IP range example.
- [Elastic — Geolocation enrich example](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/example-enrich-data-based-on-geolocation): `geo_match` example using `geo_shape`.
- [Elastic — Execute enrich policy API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-enrich-execute-policy): running policies and tracking execution tasks.

**Remember:** The enrich processor looks up reference data in an enrich index built from an enrich policy. Choose `match` for exact values, `range` for a single value within a range, and `geo_match` for spatial relations. Always execute the policy before use, simulate the pipeline, and verify documents after ingestion. When source data changes, re-execute the policy; previously enriched documents must be reprocessed if their metadata needs updating.
