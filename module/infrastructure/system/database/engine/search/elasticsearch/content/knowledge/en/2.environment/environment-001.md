# Choosing Between Self-Managed, Elastic Cloud, and Serverless Deployments

Elasticsearch can run on infrastructure managed by your own team, on **Elastic Cloud Hosted**, or as **Elastic Cloud Serverless**. All three serve workloads such as document indexing, full-text search, Query DSL, relevance scoring, aggregations, and supported vector search features. The biggest differences lie in **who manages the resources**, **the level of configuration control**, **how the system scales**, and **operational responsibilities**.

This lesson belongs to the **Environment** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Its goal is to help you choose an appropriate environment before diving into mappings, analyzers, Query DSL, shards, security, backups, and Java/Spring Data Elasticsearch integration.

## 1. What Are the Three Deployment Models?

### 1.1. Self-Managed Elasticsearch

Your team installs and operates Elasticsearch on bare-metal servers, VMs, containers, or Kubernetes. It can be deployed in a private data center or on a cloud infrastructure provider. Running on cloud VMs **does not mean** it is a managed Elasticsearch service: if your team still installs the distribution, provisions nodes, configures the cluster, and performs upgrades, it is still a self-managed model.

Key responsibilities:

- Cluster design: number of nodes, node roles, fault zones, shards, and replicas.
- Installation, configuration, version upgrades, OS/JVM management, and resource management.
- Setting up TLS, authentication, authorization, secrets, and network connection protection.
- Monitoring cluster health, search latency, indexing queues, and disk/heap usage.
- Designing snapshot repositories, backup schedules, restore procedures, and contingency plans.

**Best suited when:** there are on-premises infrastructure requirements, specific data residency constraints, a need for deep customization, or an existing team capable of operating distributed systems.

**Trade-off:** the team is also responsible when the cluster runs into failures, such as node outages, full disks, stuck shard allocation, or availability zone loss.

### 1.2. Elastic Cloud Hosted

**Elastic Cloud Hosted** is a managed Elasticsearch service in which Elastic provides the operating environment and deployment management capabilities. Users still retain choices over deployment configuration, resource capacity, deployment region, supported versions, and part of the resource structure.

The provider handles much of the underlying infrastructure work and supplies management tooling; the application team remains responsible for data, mappings, queries, access permissions, index correctness, and settings that the service exposes for adjustment.

**Best suited when:** you want to reduce operational overhead while retaining greater control over configuration choices, topology visibility, shard handling, data lifecycle configuration, or upgrade planning.

**Note:** not every plugin, JVM option, or OS-level access is available by default. These capabilities depend on the service and subscription tier.

### 1.3. Elastic Cloud Serverless

**Elastic Cloud Serverless** delivers Elasticsearch with a further level of infrastructure abstraction: the development team focuses on projects, documents, indices, APIs, and workloads, while the service handles most resource provisioning and scaling behind the scenes. In the context of this lesson, *Serverless* refers specifically to **Elastic Cloud Serverless**, not running Elasticsearch yourself inside a serverless function or another search product with a similar name.

Serverless is typically considered when demand fluctuates significantly or when a team wants to minimize node selection, cluster capacity sizing, and infrastructure-level operational details.

**Best suited when:** the application uses APIs/features supported by Serverless, prioritizes fast deployment, and favors automatic scaling with load.

**Note:** Serverless does not grant full control over nodes, shards, plugins, or cluster-level settings like the self-managed model. Its API surface, data lifecycle management approach, connectivity options, deployment regions, and pricing model may differ from Hosted. You must verify actual feature support before migrating an application built on Hosted or self-managed to Serverless.

## 2. Architectural Criteria Comparison

| Criterion | Self-Managed | Elastic Cloud Hosted | Elastic Cloud Serverless |
|---|---|---|---|
| Who operates infrastructure | The team owning the system | Elastic manages the platform and deployment; the team manages exposed configuration | Elastic manages most infrastructure and scaling |
| Node & topology selection | Broadest | Configurable within service boundaries | Largely abstracted away |
| Shards/replicas & tuning | Most control | Still provides many tools/metrics for tuning | Do not assume full shard/node administration operations |
| Upgrades | Planned and executed by your team | Managed via service mechanisms, versions, and support schedules | Service-side platform management; check API compatibility |
| Plugins / deep customization | Possible, depending on distribution/license and environment | Restricted by the service | More restricted; must be verified specifically |
| Elasticity | Designed and automated by your team | Includes scaling tools and autoscaling options depending on configuration | Service automatically adjusts resources based on workload and product mechanisms |
| Backup / restore | Implemented and restore-tested by your team | Snapshot/restore mechanisms provided by the service | Data protection and recovery mechanisms depend on published Serverless capabilities |
| Security | Built end-to-end by your team | Uses platform features and access control configuration | Uses access control, endpoints, and networking supported by Serverless |
| Cost | Servers, storage, network, operations, support | Deployment resources, storage, traffic, and related services | Resources/usage under Serverless billing, potentially with a baseline cost |
| Time to start | Depends on infrastructure readiness | Fast, via console/API | Fast, with minimal initial infrastructure decisions |

**Reading the table correctly:** "managed" does not mean zero responsibility. All three models require the application team to design mappings, analyzers, index strategies, queries, application account permissions, and business error-handling plans.

## 3. Key Selection Criteria

### 3.1. Infrastructure Control and Compliance Requirements

Clarify whether data must remain in your organization's data center, whether storage/processing regions are restricted, and whether the application needs private endpoints, private networking, or integration with existing security mechanisms.

- If on-premises installation is mandatory or server-level access is required, self-managed is usually the primary candidate.
- If cloud services are permitted while you still need active Elasticsearch configuration control, consider Hosted.
- If operating under a project model is acceptable and Serverless capabilities meet your data requirements, consider Serverless.

Do not assume a model is compliant simply because it is labeled "cloud" or "serverless." You must verify regions, data processing locations, retention periods, networking, logs, and terms against organizational policy.

### 3.2. Workload Type and Access Patterns

An Elasticsearch cluster can serve workloads with very different characteristics:

| Workload | Questions to Answer | Implications for Environment Selection |
|---|---|---|
| Product search | Queries per second, p95 latency, freshness of price/inventory updates? | Must verify latency, query scaling, refresh behavior, and relevance |
| Logs and events | Documents/second, data growth rate, retention period? | Storage, ingest pipelines, lifecycle, and long-term retention costs drive architecture |
| Analytics | Large aggregations, high query concurrency, multi-period data? | Measure memory/CPU, aggregation runtime, limits, and quotas |
| Vector/semantic search | Number of vectors, dimensions, kNN method, filtering requirements? | Verify dense vector support, vector indexing, hybrid queries, and cost |
| Low-load internal systems | Small user base, stable data volume? | Operational simplicity and minimal baseline cost may outweigh massive scalability |

Do not choose Serverless solely because load is "unpredictable." If the application relies on unsupported APIs or tuning that Serverless does not permit, automatic scaling benefits will not solve compatibility gaps.

### 3.3. Version and Feature Control

An existing system may depend on scripts, custom analyzers, plugins, specific ILM configurations, snapshot repositories, cross-cluster search, or administrative APIs. Before choosing an environment, list the **features currently in use** and verify support across each option.

Pay particular attention to checking:

1. Field types and mappings: `text`, `keyword`, `date`, `nested`, `dense_vector`.
2. Analyzers, tokenizers, token filters, synonyms, and language analysis plugins.
3. Index templates, data streams, ingest pipelines, and document update methods.
4. Query DSL, aggregations, full-text scoring, and hybrid/vector search.
5. Lifecycle management, snapshot/restore, reindex, and index/cluster administration APIs.
6. Authentication mechanisms, API keys, access permissions, networking, and compatible clients.
7. Java client / Spring Data Elasticsearch versions compatible with the service's API.

For example, if Vietnamese search requirements rely on an analyzer from a custom plugin your team installs, that is a significant constraint for Hosted/Serverless. If you only need built-in analyzers and filters supported by the environment, self-managed is not strictly necessary.

### 3.4. Total Cost of Ownership (TCO)

Compare costs on the same workload and the same service quality targets. One budgeting model is:

**TCO = compute resources + storage + snapshot/backup + network/egress + support + operational effort + incident risk.**

Questions to include in evaluation:

- What is the initial data volume and monthly growth rate?
- How long is data retained? Are multiple storage tiers or deletion policies needed?
- How many times higher is peak load compared to average load? Are there prolonged off-peak hours?
- What are the write-to-read ratio, document size, and volume of aggregation/vector queries?
- Do cross-region transfer fees, egress traffic, snapshots, logs, or minimum baseline resources have a major impact?
- Who is on call for incidents, upgrades, tuning, and recovery drills?

Serverless is **not automatically the cheapest**; self-managed is **not automatically the cheapest** even when servers already exist; Hosted is **not automatically more expensive** once operational time is factored in. Run a representative workload and use the provider's current pricing and policies to calculate TCO.

## 4. Decision Flow

~~~mermaid
flowchart TD
    A["Define features, SLOs, and data constraints"] --> B{"Mandatory on-premise or deep system customization?"}
    B -- "Yes" --> C["Prioritize self-managed"]
    B -- "No" --> D{"Need control over topology, shards, version, or deployment configuration?"}
    D -- "Yes" --> E["Evaluate Elastic Cloud Hosted"]
    D -- "No" --> F{"Are all required APIs and operations supported by Serverless?"}
    F -- "Yes" --> G["Trial Elastic Cloud Serverless"]
    F -- "No" --> E
    C --> H["PoC, measure SLOs, TCO, recovery testing"]
    E --> H
    G --> H
    H --> I["Select the model meeting requirements with acceptable cost and risk"]
~~~

This flow produces a **shortlist of candidates**, not a substitute for hands-on testing. For instance, both Hosted and Serverless can be reasonable for a product search system if it only uses common APIs. The final decision requires query and ingest measurements, cost limits, security requirements, and an operational plan.

## 5. Reference Architectures and Responsibility Boundaries

### 5.1. Self-Managed: Application Connects Directly to Your Operated Cluster

~~~text
Java/Spring Boot Application
          |
     HTTPS + API key
          |
     Load balancer / endpoint
          |
  Elasticsearch cluster
  [node A] [node B] [node C]
          |
    Persistent storage
          |
    Snapshot repository
~~~

For production, multiple nodes/fault zones, appropriate replicas, and durable storage are typically required. You must monitor heap, disk watermarks, shard allocation, indexing pressure, thread pool rejections, and latency charts. A *single-node Docker setup* is only suitable for learning or simple experiments, not for production availability.

### 5.2. Elastic Cloud Hosted: Application Connects to a Managed Endpoint

~~~text
Java/Spring Boot Application
          |
      HTTPS / private networking (if supported)
          |
   Elastic Cloud Hosted endpoint
          |
   Managed deployment
          |
  Index + shard + replica + data lifecycle
~~~

Your team still decides the index strategy, mappings, shard/replica counts within what the service API supports, appropriate scaling configurations, and performance alerts. Hosted reduces server management work but does not automatically fix slow queries or poorly designed mappings.

### 5.3. Elastic Cloud Serverless: Working via Projects and APIs

~~~text
Java/Spring Boot Application
          |
  HTTPS + API key / network policy
          |
   Elastic Cloud Serverless endpoint
          |
   Search / index / aggregation APIs
          |
  Service-managed underlying resources
~~~

Here, avoid designs that depend on SSH access, changing JVM options, manual node placement, or cluster administration APIs native to self-managed deployments. Optimization still matters: oversized documents, poor mappings, overly broad queries, or expensive aggregations still drive up latency and cost.

## 6. Hands-On Verification Across All Three Environments with the Same Workload

The goal of this lab is to compare **application behavior** via the Elasticsearch endpoint. Each environment needs an HTTPS endpoint, an API key with least-privilege permissions for the lab index, and a network policy allowing the test machine to connect. The examples use environment variables to avoid placing credentials in source code:

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
~~~

> Note: the address above is only a placeholder. Do not commit API keys, print keys into logs, or embed production keys in documentation. For self-managed environments, configure TLS and authentication properly before testing.

### 6.1. Create an Index with an Explicit Mapping

~~~bash
curl --silent --show-error --request PUT "$ES_URL/lab_products" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "name":      { "type": "text" },
        "brand":     { "type": "keyword" },
        "price":     { "type": "float" },
        "available": { "type": "boolean" }
      }
    }
  }'
~~~

An explicit mapping ensures consistent query and aggregation results across runs. The *brand* field of type `keyword` is suited for grouping by manufacturer; *name* of type `text` is suited for full-text queries. This example uses the default analyzer; real Vietnamese search workloads require measuring tokenization quality and considering an appropriate analyzer **supported by the environment**.

### 6.2. Write a Test Document

~~~bash
curl --silent --show-error --request PUT "$ES_URL/lab_products/_doc/1?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "Tai nghe Bluetooth chong on",
    "brand": "Acme",
    "price": 1250000,
    "available": true
  }'
~~~

The *refresh=wait_for* parameter is used in this lab to wait until the document becomes searchable; do not force a refresh on every write operation in high-throughput pipelines without evaluating throughput and latency impacts.

### 6.3. Run a Query DSL Request with Filter and Aggregation

~~~bash
curl --silent --show-error --request POST "$ES_URL/lab_products/_search" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "bool": {
        "must": [
          { "match": { "name": "Bluetooth" } }
        ],
        "filter": [
          { "term": { "available": true } }
        ]
      }
    },
    "aggs": {
      "by_brand": {
        "terms": { "field": "brand", "size": 10 }
      }
    }
  }'
~~~

Expected result: the document containing *Bluetooth* in the *name* field and *available=true* appears in *hits*; *aggregations.by_brand* counts documents per brand. This lab proves the application API works; it **does not prove** the environment meets production scale.

### 6.4. Moving from "It Works" to "Production-Ready"

Use a representative dataset and appropriate load-testing tools to take additional measurements:

| Metric | What to Record | Why It Matters |
|---|---|---|
| Indexing | documents/sec, errors, time until data becomes searchable | Reveals ingest capacity and freshness |
| Search | p50/p95/p99 latency, throughput, error rate | Benchmarks against API SLOs |
| Aggregation | Latency, memory/compute usage reported by the service | Identifies resource-intensive analytical queries |
| Vector search | Recall/quality, latency, index size, throughput | Evaluates embedding/kNN features if used |
| Scale | Time and behavior as load ramps up/down | Avoids deciding from a single measurement point |
| Availability | Behavior on endpoint errors, timeouts, 429s, failover | Prepares retry/backoff and circuit breakers |
| Cost | Invoice or usage for runtime + storage | Compares TCO under identical workloads |

Do not use a live production environment to generate test data that could impact users. With Elasticsearch, many performance outcomes also depend on shard size, real data distribution, caching, analyzers, and how Query DSL is written.

## 7. Three Decision Scenarios

### Scenario A: Data Must Stay on Internal Infrastructure

A business system must store documents in a private data center, use a closed network, and has an operations team responsible for monitoring Elasticsearch. **Self-managed** is the natural choice. The design should account for a multi-fault-zone cluster, isolated backups, TLS, role-based access control, and node replacement procedures. Operational staffing costs must be included in the plan.

### Scenario B: E-Commerce Search Requiring Tuning and Upgrade Control

A Java/Spring Boot application performs product search combining full-text, filters, relevance tuning, aggregations, and potentially vector search. The engineering team wants to manage mappings/analyzers, lifecycle policies, deployment settings, and proactively test new versions before upgrading. **Elastic Cloud Hosted** is a strong candidate because it balances control with managed operations. A PoC with Serverless is still worthwhile if the specific APIs are supported and automatic scaling brings clear benefits.

### Scenario C: New Application, Variable Load, Small Infrastructure Team

An application ingests documents and serves a search API with bursty traffic, without requiring custom plugins or manual node/shard intervention. **Elastic Cloud Serverless** is worth testing first, provided you verify actual analyzer, lifecycle, security, vector search, and API limits. Measure costs at both low and high load; if API constraints or costs do not fit, Hosted is the alternative to evaluate.

## 8. Operational Concerns You Cannot Overlook

### 8.1. Security and Connectivity

Regardless of the model used, applications should connect over HTTPS, use an API key or supported authentication method, apply least-privilege permissions, and manage secrets via a dedicated secrets system. Separate permissions for administrators, write pipelines, and search-only applications. Verify IP filtering, private networking, audit logs, and environment-specific access policies.

When integrating with **Elasticsearch Java Client** or **Spring Data Elasticsearch**, use a client/API version compatible with the endpoint, and configure timeouts, connection pooling, bounded retries, and logging that never leaks sensitive data. Do not assume all cluster administration APIs exist on Serverless just because search APIs look the same.

### 8.2. Backups and Recoverability

Durable storage alone does not replace a recovery plan after accidental deletion or data corruption. For self-managed, the team must design a snapshot repository, retention policies, access permissions, and restore drills. For Hosted or Serverless, explicitly verify backup/restore mechanisms, RPO, RTO, and provider responsibilities rather than assuming the same snapshot command exists across all three.

For data originating in another system such as PostgreSQL or object storage, decide whether Elasticsearch is the primary system of record or a rebuildable index. If Elasticsearch is strictly a search index, a reindex plan from the authoritative data source can be a key part of the recovery strategy.

### 8.3. Error and Performance Monitoring

HTTP *401/403* errors usually point to authentication or permissions; *400* may indicate mapping/query issues; *404* may indicate an incorrect path or missing index; *429* may signal resource or request rate limits. Read the actual response body and environment telemetry rather than blaming every failure on a "weak cluster."

For self-managed and Hosted, you may also need to monitor heap, disk, shard health, allocation, and queues/rejections. For Serverless, focus on the performance, usage, and quota metrics exposed by the service. From these metrics, configure alerts aligned with application SLOs: e.g., p95 search latency, indexing lag, and error rate.

### 8.4. Migrating Between Models

Do not assume you can migrate between any two models with an identical snapshot/restore step. Verify supported migration paths, which may include reindexing, data export/import, ingest pipelines, or snapshots where compatible. Plan for mappings/index templates, analyzers, access permissions, aliases, data streams, lifecycle policies, and switching application endpoints.

Run tests on sample data, validate document counts and search result quality, measure latency, and only then schedule cutover with an appropriate rollback mechanism.

## 9. Pre-Selection Checklist

- [ ] Defined targets: document count, growth rate, throughput, and p95/p99 latency.
- [ ] Listed mandatory APIs, mappings, analyzers, Query DSL, aggregations, and vector search features.
- [ ] Verified data residency, access permissions, endpoints, networking, and compliance requirements.
- [ ] Cross-checked **actually supported** features for the planned model/region/version.
- [ ] Tested ingest, search, heavy queries, and load ramp-up/down on representative data.
- [ ] Evaluated backup, restore, accidental deletion, migration, and recovery plans.
- [ ] Compared total cost of ownership, including baseline resources, storage, traffic, and operations.
- [ ] Verified Java/Spring Data Elasticsearch compatibility, secrets handling, TLS, and application error handling.

## 10. Knowledge Self-Check

1. Why can running Elasticsearch on AWS/Azure/GCP VMs still be *self-managed*?
2. An organization requiring custom plugins and server-level configuration access should evaluate which model first?
3. Why is the same Query DSL query running on both Hosted and Serverless insufficient to prove portability?
4. In a variable-load scenario, what must be measured before concluding Serverless is cost-effective?
5. For a Spring Boot product search system, who is responsible if mappings are wrong or relevance is poor on Hosted?
6. What is the difference between snapshot/restore and reindexing from the source of truth? When is each approach useful?

**Practical takeaway:** choose an environment based on application requirements, API capabilities, control needs, SLOs, and total cost. *Self-managed* maximizes control and responsibility; *Elastic Cloud Hosted* balances control with managed operations; *Elastic Cloud Serverless* reduces infrastructure decisions but requires verifying workload compatibility and cost. PoC results on real data are the strongest evidence for finalizing your choice.
