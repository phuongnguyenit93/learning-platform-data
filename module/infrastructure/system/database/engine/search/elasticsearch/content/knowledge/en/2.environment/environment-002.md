# Comparing Elasticsearch Versions, Licenses, and Feature Scope

Elasticsearch is a distributed engine for storing, indexing, searching, and analyzing document data. Before learning mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, or Java/Spring Data Elasticsearch integration, you must identify the **exact version**, **exact license**, and **exact deployment environment**. An API syntax described in documentation may not yet be available on an actual cluster due to version differences, subscription tier, or deployment model.

In the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, this lesson helps you:

1. Distinguish product version, source code license, distribution license, and feature tier.
2. Choose an appropriate Elasticsearch branch for learning, application design, and upgrades.
3. Know which feature groups are typically usable under the Basic tier and which require checking usage entitlements.
4. Independently inspect cluster status via APIs before writing code or applying documentation examples.

> **Reference date: November 29, 2026.** The latest self-managed Elasticsearch version published by Elastic at this point is **9.5.7**, released on **November 23, 2026**. License tables and feature matrices are subject to change; any production decision must be verified against official documentation at deployment time.

## 1. Comparing Four Independent Axes

| Axis to Verify | Question to Answer | Example |
|---|---|---|
| **Product version** | Which Elasticsearch version is running? Which APIs and index formats are supported? | `8.19.x`, `9.5.7` |
| **Source/distribution license** | Under which terms are rights to use, modify, and distribute the software granted? | AGPLv3, SSPL, ELv2; default release distribution under the Elastic License |
| **Feature tier (subscription/license tier)** | Is the cluster entitled to use advanced features? | Basic, trial, Platinum, Enterprise |
| **Deployment model** | Who manages nodes, shards, upgrades, backups, and billing? | Self-managed, Elastic Cloud Hosted, Serverless |

Do not extrapolate from one axis to another. For example, having part of the source code available under AGPLv3 **does not** mean the distribution downloaded from Elastic carries AGPLv3 across the whole package; having Basic entitlements **does not** mean all machine learning capabilities are free; running Elasticsearch 9.x **does not** mean Serverless allows shard administration the same way self-managed does.

## 2. Elasticsearch Versions and Compatibility

### 2.1. Understanding Version Numbers

Version numbers are typically written in `MAJOR.MINOR.PATCH` format:

- **Major** (`8` → `9`): may introduce breaking changes and removed APIs or settings; always read the upgrade guide.
- **Minor** (`9.4` → `9.5`): typically adds features and improvements; still review release notes, deprecations, and compatibility.
- **Patch** (`9.5.6` → `9.5.7`): mainly bug fixes or security patches; prefer the latest supported patch of the target branch.

This is a practical interpretation for version management, **not a guarantee that every change strictly follows SemVer**. Some releases across different branches may be published out of numerical order; upgrade paths must follow Elastic's official guidance.

| Branch | Role in This Lesson | Usage Notes |
|---|---|---|
| `7.17.x` | Recognizing legacy systems, migration scenarios | Do not use 7.x APIs/configs as defaults for 9.x projects. Upgrading to 9.x must pass through a supported 8.x branch. |
| `8.19.x` | Final 8.x branch, stepping stone to 9.1+ | Review deprecated APIs, legacy index data, and run Upgrade Assistant. |
| `9.0.x` | Initial major 9 release | Has a specific exception allowing upgrades from `8.18.x` to `9.0.x` per its upgrade guide. |
| `9.5.7` | Latest self-managed release as of Nov 29, 2026 | Suitable reference baseline for new labs if the environment, plugins, and clients meet requirements. |

### 2.2. Key Upgrade Rules to Remember

When upgrading from Elasticsearch 8.x to **9.1.0 or higher**, the cluster must be on **8.19.x** before the major upgrade. Separately, the path to **9.0.x** supports starting from **8.18.x** under published conditions. Going from 7.17 to 9.x requires a two-hop upgrade through 8.19.x. Downgrading a cluster that has already been upgraded to a higher version back to a lower version is not supported.

```text
7.17 system  →  8.19.x  →  9.5.x
8.18 system  →  8.19.x  →  9.5.x
8.18 system  →  9.0.x   (specific exception for 9.0)
```

Before upgrading:

1. Verify source version, target version, and the **official upgrade path**, including release chronology.
2. Read breaking changes and deprecation logs; run Kibana's **Upgrade Assistant** when applicable.
3. Check indices created on very old versions, reindex requirements, plugins, settings, and snapshot/restore plans.
4. Test in staging with real queries, comparing mappings, analyzers, search results, Java applications, and a prepared restore/migration rollback procedure. Never treat a downgrade as a rollback plan.

### 2.3. Elastic Stack and Java Application Compatibility

For Elastic Stack components installed together (Elasticsearch, Kibana, Logstash, Beats, etc.), Elastic's installation documentation requires matching **the same version**; mixed versions are only valid where documented compatibility exceptions apply. Nodes in a cluster and components undergoing a rolling upgrade must also follow specific rules.

The Elasticsearch server ships with a **bundled JVM**; use this JVM when self-managing. Do not assume you must install JDK 27 for your Java application just because a server patch uses JDK 27. They are two separate processes with two separate compatibility matrices.

For applications:

- **Elasticsearch Java API Client**: prefer a client on the same **`9.x` major** for a `9.x` server, and check the minor version when adopting newer APIs. Client documentation requires Java **17 or higher**. Do not choose the legacy `RestHighLevelClient` library as the default for new projects.
- **8.x client calling a 9.x server**: REST API compatibility mechanisms support phased upgrades; this primarily preserves request/response formats for supported cases and **does not guarantee coverage for behavioral differences or new features**.
- **Spring Data Elasticsearch**: consult the compatibility matrix for Spring Data release train, Elasticsearch, and Spring Framework along with the Spring Boot BOM. For instance, Spring Data documentation at the reference date lists the `6.2.x` line (`2026.1` release train) aligned with Elasticsearch `9.5.x`; do not arbitrarily pair any Spring Data version with a 9.x server.

## 3. Source Code Licenses Differ from Feature Entitlements

### 3.1. Licensing History You Should Know

| Period / Product Line | Meaning |
|---|---|
| Before the `7.11` change | Portions of Elasticsearch source code and distributions were released under Apache License 2.0. |
| From `7.11` (2021) | Elastic stopped releasing official Apache 2.0 Elasticsearch builds; corresponding source code was made available under SSPL and Elastic License 2.0 (ELv2). |
| From the 2024 announcement | Elastic added **AGPLv3** — an OSI-approved open source license — as an option for **applicable free source code**, alongside SSPL and ELv2. |
| Current default Elasticsearch distribution released by Elastic | Elastic states that the downloadable release is governed by the **Elastic License**; having an AGPLv3 option on source code does not automatically change the license of the distributed binary. |

Three easily confused terms:

- **AGPLv3**: an open source license option applying to the scope of source code published by Elastic.
- **SSPL**: a source-available license with specific obligations; not an OSI-approved open source license.
- **ELv2 (Elastic License 2.0)**: terms attached to the default distribution; permits broad free usage while placing specific restrictions (for instance, on providing Elasticsearch as a managed service to third parties). When redistributing or building commercial offerings, read the full text of the applicable terms.

**Software licensing** answers questions about rights to use, modify, distribute, and offer as a service. **Subscription** answers which features a cluster may enable and what level of support applies. Both must be evaluated separately. Free tiers still carry license compliance obligations; paid subscriptions do not automatically alter all legal obligations governing the software.

### 3.2. Feature Entitlement Tiers in Self-Managed

| Tier | Proper Scope | Notes |
|---|---|---|
| **Basic** (Free and Open) | Free, default **non-expiring** license on new self-managed installs; includes core search, analytics, operations, and foundational security features. | Does not mean every Elastic feature is included. |
| **Trial** | Enables trial features for **30 days**, typically activated once per major version. | Once a trial or paid license expires, the cluster reverts to Basic entitlements; features outside Basic stop working. |
| **Platinum** | Commercial tier covering many advanced capabilities. | Per the 2026 self-managed matrix, reserved for **existing customers**; verify against contracts. |
| **Enterprise** | Commercial tier for advanced and large-scale needs. | Does not automatically include external services/AI models or infrastructure in the license price. |
| **Gold** | Historical tier. | Discontinued for new self-managed customers; do not design new labs assuming Gold can be purchased. |

On Elastic Cloud Hosted and Elastic Cloud Serverless, subscription policies, billing, and feature provisioning may differ from self-managed. In particular, Serverless uses **project-level feature tiers/add-ons**, so do not directly apply the self-managed Basic/Platinum/Enterprise table to a Serverless project.

### 3.3. Separating License-Free from Cost-Free Operations

Even when running Basic, learners still pay for servers, disks, RAM, network traffic, backups, operations, and third-party services (if used). For semantic search, embeddings generated by your application via an external model can incur **model provider API fees**, independent of the Elasticsearch license. Conversely, a built-in inference feature may require a **separate subscription entitlement**, even if its mapping can be created under Basic.

## 4. Feature Matrix to Cross-Check

The table below provides **learning guidance** for self-managed deployments and does not replace the official entitlement matrix for your exact version and contract. The Basic examples describe baseline capabilities; a specialized option within the same feature group may still require a higher license tier.

| Feature Group | Available to Learn/Practice on Basic | Requires Further Verification for Advanced Cases |
|---|---|---|
| **Indexing and mapping** | Create indices, `text`/`keyword`/`date`/`numeric` mappings, bulk indexing, aliases, data streams, ingest pipelines | Processors/integrations depending on commercial services or features |
| **Full-text search** | Analyzers/tokenizers, Query DSL (`match`, `term`, `bool`), BM25/relevance scoring, highlighting, suggestions | AI-assisted search tools or dedicated search offerings with separate usage terms |
| **Aggregations and analytics** | `terms`, `date_histogram`, `avg`, `sum`, `cardinality`; basic aggregation/ES\|QL queries | Machine learning analytics, inference capabilities, and advanced cross-cluster querying |
| **Vector search** | Storing `dense_vector`, kNN over precomputed vectors, combining filters/text queries at supported levels | Inference endpoints, managed models, specialized algorithms/optimizations (e.g., `bbq_disk` requires **Enterprise**) |
| **Data management** | Shards/replicas, cluster health, snapshot/restore, basic index lifecycle | Searchable snapshots, remote-cluster features, and advanced management policies depending on license |
| **Foundational security** | TLS, native/file authentication, role-based access control (RBAC), API keys | Document-/field-level security, audit/SSO/LDAP/AD, or enterprise policies: check exact entitlements |
| **Managed operations** | Self-built Docker/VM, resource and backup management | Cloud Hosted/Serverless, ECK/ECE have distinct cost models, responsibilities, and configurability |

Two examples to prevent false conclusions:

**Example A — vector search is not automatically paid.** An index storing `dense_vector` and running kNN queries with application-supplied vectors can belong in a Basic lab track. However, documentation for the `bbq_disk` optimization explicitly states it requires **Enterprise**; therefore you cannot claim every vector storage/optimization mode is free.

**Example B — creating a mapping does not guarantee ingest will work.** The `semantic_text` field type may be declared across different license states. Yet it typically invokes the **Inference API** to generate embeddings; if the endpoint requires an appropriate license that the cluster lacks, indexing/reindexing operations can fail. When testing AI features, verify **mapping, endpoint, license, resources, and model costs** together.

For unfamiliar features, the right workflow is: identify the **API/feature name**, inspect the **Subscriptions** section and license notes on that API's documentation page, check `GET /_license`, and test in a staging environment. Avoid inferring entitlement merely because a Kibana UI menu is visible or an API returns HTTP 200 for a different operation.

## 5. Which Deployment Provides Which Feature Scope?

| Model | Who Manages It? | Impact on Elasticsearch Exercises |
|---|---|---|
| **Self-managed** (laptop, VM, Docker, private servers) | Operators manage nodes, versions, storage, shards, snapshots, security, and upgrades | Best suited for deep learning of cluster configuration, shards, index lifecycle, and troubleshooting. |
| **Elastic Cloud Hosted** | Elastic provides managed infrastructure; users choose deployment configuration and upgrade timing | Convenient for learning APIs and real systems; retains control over many settings, subject to Cloud tier. |
| **Elastic Cloud Serverless** | Elastic automatically manages nodes, shard allocation, upgrades, backups, and autoscaling | Focuses on APIs and applications; some REST APIs/cluster admin features are unavailable, and manual shard allocation cannot be practiced as in self-managed. |
| **ECK/ECE** | Uses Elastic orchestration on Kubernetes or enterprise infrastructure | Introduces its own management layer and entitlements; verify operator/stack compatibility and license entitlements. |

For example, an exercise on **adding replicas and allocating shards across nodes** should use self-managed. An exercise on **sending full-text queries from Java** can run on self-managed, Cloud Hosted, or Serverless if those APIs are supported. Do not use self-managed node/shard operations as an evaluation criterion on Serverless, where Elastic owns that operational layer.

## 6. Hands-On: Checking Actual Version and License

The commands below can be run in **Kibana Dev Tools > Console** on a running cluster while signed in with sufficient privileges. They will not run if you do not yet have Elasticsearch; sample responses only illustrate structure.

### 6.1. Check Cluster Version

```http
GET /
```

The response will look similar to:

```json
{
  "cluster_name": "my-es-lab",
  "version": {
    "number": "9.5.7",
    "build_flavor": "default"
  },
  "tagline": "You Know, for Search"
}
```

Read `version.number` to verify which server version is running. `build_flavor` describes the build packaging; **do not** use it to infer whether Enterprise was purchased or a trial is active.

To inspect a multi-node cluster:

```http
GET /_nodes?filter_path=nodes.*.name,nodes.*.version
```

During a rolling upgrade, evaluate nodes against compatibility guidelines rather than looking solely at the version returned by a single HTTP endpoint.

### 6.2. Check the Active License

```http
GET /_license
```

Abbreviated sample response:

```json
{
  "license": {
    "type": "basic",
    "status": "active"
  }
}
```

Key fields to read are `license.type`, `license.status`, and `license.expiry_date` if present. Checking the license requires appropriate cluster privileges (API documentation specifies the `monitor` privilege); managing licenses in Kibana's License Management page requires corresponding admin privileges. Do not write application logic that depends on a specific expiry date for Basic.

If using the command line against a **TLS-enabled** cluster (Elasticsearch 8+ typically configures security automatically on fresh installs), use HTTPS and the CA certificate instead of disabling certificate verification:

```bash
# Example when ELASTIC_PASSWORD and http_ca.crt are available
curl --cacert ./http_ca.crt -u "elastic:$ELASTIC_PASSWORD" \
  https://localhost:9200
curl --cacert ./http_ca.crt -u "elastic:$ELASTIC_PASSWORD" \
  https://localhost:9200/_license
```

Do not hard-code passwords, API keys, or tokens into repositories. Certificate paths and credential retrieval methods depend on your installation setup.

### 6.3. Test Basic Search Capabilities

Example creating an index, setting a mapping, and running a full-text search (run in Dev Tools):

```http
PUT version_license_lab
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}

PUT version_license_lab/_doc/1?refresh=true
{
  "title": "Elasticsearch hỗ trợ tìm kiếm toàn văn",
  "category": "search",
  "created_at": "2026-11-29"
}

GET version_license_lab/_search
{
  "query": {
    "match": { "title": "tìm kiếm toàn văn" }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    }
  }
}
```

Expected result: the document with `_id = 1` is matched; the `by_category` aggregation has a `search` bucket with `doc_count = 1`. The `_score` and extracted tokens depend on the analyzer; the Vietnamese example here merely demonstrates full-text capability and **does not** prove a dedicated Vietnamese analyzer has been configured.

To test pure vector search without depending on an embedding generation service:

```http
PUT vector_license_lab
{
  "mappings": {
    "properties": {
      "title": { "type": "keyword" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}

PUT vector_license_lab/_doc/1?refresh=true
{
  "title": "tài liệu A",
  "embedding": [0.2, 0.5, 0.1]
}

PUT vector_license_lab/_doc/2?refresh=true
{
  "title": "tài liệu B",
  "embedding": [0.1, 0.2, 0.8]
}

GET vector_license_lab/_search
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.2, 0.5, 0.1],
    "k": 2,
    "num_candidates": 10
  }
}
```

Three-dimensional vectors are solely for explaining the API; real semantic search applications need meaningful embeddings from an appropriate model matching the mapped dimensions. The kNN query returns both documents, with document A closest to the query vector. Ordering also depends on proximity and scoring calculations. Do not use this example to benchmark production performance, recall, or cost.

After practicing, you can delete both indices **only in a lab environment** to free storage:

```http
DELETE /version_license_lab
DELETE /vector_license_lab
```

### 6.4. When an API Is Rejected, Check in Order

| Symptom | Possible Cause to Verify | Action |
|---|---|---|
| `404` because endpoint does not exist | API is unavailable in the current version/deployment type | Read the **exact version** docs and Serverless API support if relevant. |
| `401` or `403` | Missing credentials, role permissions, or policy | Check API key/user/role; never disable security to bypass the error. |
| `license` or `non-compliant` message | Feature restricted by current tier or expired trial | Run `GET /_license`, check the feature's entitlement page; switch to a Basic-compatible approach or appropriate license. |
| Mapping/query error even though API exists | Field type, JSON structure, index state, or version behavior differences | Inspect error message, validate mapping, and read breaking changes. |
| Cluster admin API unavailable on Serverless | API is outside user-managed operations | Use Hosted/self-managed for cluster administration exercises. |

## 7. Choosing a Configuration for Learning or Project Goals

| Goal | Reasonable Starting Choice | What to Confirm First |
|---|---|---|
| Learning indexing, mapping, analyzers, Query DSL, scoring, aggregations | **Self-managed Elasticsearch 9.5.x + Basic**, matching Kibana version | Sufficient machine resources; security/TLS and sample data working. |
| Practicing snapshots, shards, replicas, performance tuning | **Self-managed** for node and cluster control | Snapshot path, disk, test data copy, appropriate node count. |
| Building Java/Spring Data Elasticsearch apps | Client/BOM compatible with **major 9** server; select release train per Spring Data matrix | Java version requirements, API changes between 8 and 9, dependency management. |
| Implementing vector search with self-generated embeddings | Start with `dense_vector` + kNN per documentation, test on Basic | Embedding model, vector dimensions, external inference cost, and licensed vector optimization options. |
| Using enterprise SSO, field/document-level security, advanced ML | Check **Platinum/Enterprise** matrix and deployment options | Actual license, contract, version, API limits, and operational permissions. |
| Prioritizing APIs, minimizing cloud ops effort | Consider **Elastic Cloud Serverless** | Supported API set, project feature tier, no manual shard/node tuning, and pricing model. |

### Decision-Making Example

**Scenario:** a development team wants to build lesson search in Spring Boot, initially using text search and aggregations to filter by topic, then later adding semantic search.

1. Stand up a **9.5.x self-managed Basic** cluster and matching Kibana version; verify `GET /` and `GET /_license`.
2. Create mappings with `text` for content, `keyword` for categories, Query DSL, and aggregations; save sample queries to compare results across version upgrades.
3. Choose a Java API Client/Spring Data version matching the project's BOM; do not match dependencies solely by Elasticsearch major number.
4. When expanding to vectors, start with `dense_vector` and application-generated embeddings; track model costs, latency limits, and index size separately.
5. If automatic inference, document-level security, specialized vector techniques, or Cloud Serverless become necessary, **check the license terms and API scope of each feature before finalizing the architecture**.

This path lets learning for mappings, search, aggregations, and Java proceed early, while commercial and advanced operational decisions remain grounded in real requirements.

## 8. Self-Check Checklist Before Starting a Lab

- [ ] Recorded Elasticsearch version, Kibana version, and deployment type (self-managed/Hosted/Serverless).
- [ ] Checked `GET /_license`: license type, status, and expiration date if present.
- [ ] Verified the **version-matched** documentation page for the API/feature, including license notes and Serverless limits.
- [ ] Distinguished software license tier from infrastructure, AI/inference service, and commercial support costs.
- [ ] Cross-checked Java Client/Spring Data compatibility with server version and application JDK.
- [ ] If upgrading, verified a supported upgrade path, valid snapshot, Upgrade Assistant, and staging test suite.
- [ ] Enabled and verified TLS, authentication, and authorization; kept secrets out of code and logs.

## 9. Common Misconceptions

1. **"Elasticsearch 9.x is completely under AGPLv3."** False, because AGPLv3 is an option for a scope of source code; the default binary distributed by Elastic is released under the Elastic License.
2. **"Basic is free, meaning there are no limits or costs."** False, because Basic does not include all features and users still pay for infrastructure operations or external AI models if used.
3. **"Vector search requires Enterprise."** False as a blanket claim: `dense_vector`/kNN and specific optimizations must be evaluated individually. For instance, `bbq_disk` requires Enterprise.
4. **"APIs working on Hosted will work identically on Serverless."** False; Serverless restricts certain cluster, shard, and operational APIs.
5. **"Using an 8.x Java client against a 9.x server carries no risk."** False; REST API compatibility is a transition aid, does not guarantee full behavioral/feature parity, and requires verifying official client support.
6. **"After upgrading 8.x → 9.x, you can roll back by simply reinstalling the old version."** False; Elasticsearch does not support direct downgrades—you need a tested data restore or migration plan.

## Official Reference Documentation

The links below are for verifying current versions and policies; in particular, review the Subscription matrix before production use:

1. [Elasticsearch downloads — versions and release dates](https://www.elastic.co/downloads/elasticsearch).
2. [Elasticsearch release notes](https://www.elastic.co/docs/release-notes/elasticsearch) and [breaking changes](https://www.elastic.co/docs/release-notes/elasticsearch/breaking-changes).
3. [Elastic Stack upgrade paths](https://www.elastic.co/docs/deploy-manage/upgrade) and [preparing to upgrade](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade).
4. [Elastic Stack/JVM installation and compatibility requirements](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/installing-elasticsearch).
5. [Elastic licensing FAQ — AGPLv3, SSPL, ELv2](https://www.elastic.co/pricing/faq/licensing).
6. [Elastic self-managed subscriptions matrix](https://www.elastic.co/subscriptions) and [managing licenses in a self-managed cluster](https://www.elastic.co/docs/deploy-manage/license/manage-your-license-in-self-managed-cluster).
7. [Get license API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-license-get).
8. [Dense vector](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector), [semantic_text](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text), [BBQ / Enterprise requirement](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/bbq).
9. [Comparing Elastic Cloud Hosted and Serverless](https://www.elastic.co/docs/deploy-manage/deploy/elastic-cloud/differences-from-other-elasticsearch-offerings).
10. [Elasticsearch Java API Client compatibility](https://www.elastic.co/docs/reference/elasticsearch/clients/java) and [Spring Data Elasticsearch versions](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html).
