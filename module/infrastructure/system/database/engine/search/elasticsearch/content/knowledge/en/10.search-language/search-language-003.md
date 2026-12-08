# Choosing a Vietnamese Analyzer or Plugin by Version and License

**Chapter:** Search Language  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Objective:** Select an appropriate Vietnamese text analysis solution for Elasticsearch based on word segmentation quality, Elasticsearch/Lucene/JDK versions, deployment model, operability, and software licensing. From there, design mappings, Query DSL, relevance evaluation, index/alias management, and safe integration via Java or Spring Data Elasticsearch.

## 1. The Problem: A Single Vietnamese Sentence Can Be Analyzed in Multiple Ways

Suppose a technical documentation search system stores the following titles:

- "Tối ưu cơ sở dữ liệu Elasticsearch"
- "Học máy và xử lý ngôn ngữ tự nhiên"
- "Bảo mật thông tin khách hàng"
- "Hướng dẫn lập trình Spring Boot"

Users may search with "co so du lieu", "cơ sở dữ liệu", "xu ly ngon ngu", or abbreviated phrases. Full-text search must solve **multiple distinct problems**:

1. **Character normalization:** casing, Unicode forms, tone marks, diacritics, the letter "đ", punctuation, and whitespace.
2. **Vietnamese word segmentation:** a single word may consist of multiple space-separated syllables, such as "cơ sở", "dữ liệu", "ngôn ngữ", "lập trình".
3. **Accented/unaccented search:** results must have sufficient recall without conflating words with completely different meanings.
4. **Synonyms and domain terms:** "ES" ↔ "Elasticsearch", "CSDL" ↔ "cơ sở dữ liệu"; controlling precision instead of over-expanding.
5. **Ranking quality:** BM25, phrase queries, and boosts depend on tokens, positions, and term statistics.
6. **Deployability:** an analyzer is only useful when every node requiring it can run the same version and is legally licensed to use the software.

Therefore, the question **"use an analyzer or a Vietnamese plugin?"** is actually a **linguistic, technical, operational, and legal** decision. No single plugin name or analyzer configuration is universally right for every system.

### What Will You Learn?

After this lesson, you will be able to:

- Distinguish character normalization from semantic Vietnamese word segmentation.
- Use built-in analyzers to establish a plugin-free baseline.
- Compare custom built-in analyzers, ICU, community plugins, and external word segmentation outside Elasticsearch.
- Build a **compatibility matrix** across version, distribution, hosting model, OS/JDK, and dependencies.
- Audit **Elasticsearch licensing, hosting tier entitlements, and the full license chain of plugins, libraries, and dictionaries**.
- Design staging experiments before rolling a plugin out to production.
- Define upgrade, reindex, alias cutover, and rollback procedures when analyzers change.

## 2. How Does an Elasticsearch Analyzer Process Vietnamese?

An analyzer typically has three layers:

~~~mermaid
flowchart LR
    A["Text: Học cơ sở dữ liệu"] --> B["Character filters"]
    B --> C["Tokenizer"]
    C --> D["Token filters"]
    D --> E["Terms for index / search"]
~~~

| Layer | Examples | Purpose | What is not guaranteed |
|---|---|---|---|
| Character filter | `mapping`, `html_strip` | Normalizes characters before tokenization | Does not automatically know "cơ sở" is one word |
| Tokenizer | `standard`, `whitespace`, plugin tokenizer | Determines token boundaries | Standard tokenizer does not include a Vietnamese word-segmentation dictionary by default |
| Token filter | `lowercase`, `asciifolding`, `synonym_graph` | Normalizes, expands, or drops tokens | Cannot automatically fix every mis-segmentation made by the tokenizer |

Illustration of two different possible segmentation outputs:

~~~text
Input: "tìm kiếm cơ sở dữ liệu"

Syllable-level splitting:
["tìm", "kiếm", "cơ", "sở", "dữ", "liệu"]

Compound-word splitting (illustrative):
["tìm kiếm", "cơ sở", "dữ liệu"]
~~~

This illustrates **two strategies**, not output guaranteed by any specific plugin. Tokenizers may group words differently depending on dictionaries, models, versions, and context. These two strategies impact phrase search, recall, precision, and scoring differently.

### Word Segmentation Differs from Diacritic Folding

For "Đà Nẵng", we have two separate decisions:

- Do we want "Đà Nẵng" treated as a single place-name unit?
- Do we want the query "Da Nang" to find "Đà Nẵng"?

The `asciifolding` token filter helps convert many accented Latin characters to near-ASCII forms, but it **is not a Vietnamese word segmenter** and does not guarantee every character conversion your application expects. Specifically, test `đ`/`Đ` and Unicode combining sequences rather than guessing the output.

Aggressive folding also has downsides: "má"/"ma", "bàn"/"ban", or distinct proper nouns can collapse onto the same search signal. For datasets requiring high precision, consider keeping **both an original field and a normalized field** to score them differently.

## 3. Is There a Built-in "Vietnamese Analyzer"?

The list of standard **language analyzers** in Elasticsearch documentation covers many languages (e.g., English, French, Thai, Hindi) but **does not list a built-in analyzer named `vietnamese`** in the verified reference list. Therefore, do not write:

~~~http
PUT /vi-wrong-assumption
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vietnamese"
      }
    }
  }
}
~~~

**This is an intentionally invalid example on a cluster without a `vietnamese` analyzer.** Do not run it expecting a successful deployment step. Even when a plugin provides an analyzer, its name is not necessarily `vietnamese`; many community plugins name it `vi_analyzer`, depending on the project and release.

Without installing plugins, you can still build custom analyzers from standard components such as `standard`, `lowercase`, `asciifolding`, `mapping`, `stop`, and `synonym_graph`. This provides a transparent, easily deployable baseline, though it typically **does not fully resolve Vietnamese compound word segmentation**.

Official sources to verify for your specific version:

- [Elasticsearch language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer)
- [Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins)

## 4. Four Main Architectural Options

| Option | Requires installing plugin code on nodes? | Vietnamese compound segmentation | Suitable deployment models | Key costs / risks |
|---|---|---|---|---|
| **A. Built-in custom analyzer** (`standard`, `lowercase`, `asciifolding`) | No | Not specialized | Self-managed, managed/Serverless where corresponding analysis settings are supported | Segmentation quality, semantic collisions from folding |
| **B. Official ICU Analysis** | Plugin required if not pre-bundled | Better Unicode support, **not a Vietnamese compound segmenter by default** | Where the ICU plugin is supported by the provider | Availability by environment, configuration and testing effort |
| **C. Third-party Vietnamese plugin** | Usually yes | Can provide a dedicated Vietnamese tokenizer | Self-managed or managed tiers permitting compatible custom plugins | Version compatibility, security, maintenance, licensing, native libraries |
| **D. Segmentation in the application / external service** | No Elasticsearch plugin needed | Yes, if using a tested segmenter | When plugins cannot be installed but ingest/query pipelines are controlled | Segmenter version sync, latency, service operations, and consistency |

Do not treat Option B or C as "better" by default. For example, in a system that mainly filters by `sku`/`category` or matches exact `keyword` values, a Vietnamese word segmenter may not provide commensurate value.

### Decision Tree

~~~mermaid
flowchart TD
    S["Vietnamese search requirement"] --> Q{"Does baseline quality meet targets?"}
    Q -- Yes --> A["Use built-in analyzer; measure periodically"]
    Q -- No --> H{"Does environment allow installing plugins?"}
    H -- No --> X["Segment outside Elasticsearch or redesign fields/queries"]
    H -- Yes --> L{"Does plugin meet version + license + security?"}
    L -- No --> X
    L -- Yes --> P["Test plugin in staging; compare relevance and cost"]
    P --> W{"Beats baseline on test suite?"}
    W -- Yes --> R["Deploy with rollback and reindex plan"]
    W -- No --> A
~~~

Every branch requires relevance testing on representative data. Never choose a plugin merely because its name mentions Vietnamese.

## 5. Option A — Plugin-Free Baseline

This approach uses built-in tokenizers and token filters in Elasticsearch to build an initial baseline that runs anywhere custom analyzers are supported.

### 5.1. Two-Branch Design: Preserving and Folding Diacritics

We will create:

- `vi_basic`: `standard` + `lowercase`, preserving diacritic distinctions at the token level.
- `vi_folded`: includes an illustrative character filter handling `đ`/`Đ`, followed by `standard`, `lowercase`, and `asciifolding`.
- `title`: `text` field using `vi_basic`.
- `title.folded`: `text` multi-field using `vi_folded`, improving unaccented searchability.
- `title.raw`: `keyword`, for exact full-string matching or sorting when required.

~~~http
PUT /vi-analysis-baseline-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "char_filter": {
        "vi_d_mapping": {
          "type": "mapping",
          "mappings": ["đ => d", "Đ => D"]
        }
      },
      "analyzer": {
        "vi_basic": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "char_filter": ["vi_d_mapping"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vi_basic",
        "search_analyzer": "vi_basic",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded",
            "search_analyzer": "vi_folded"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_basic"
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
~~~

**Notes:**

- The `đ → d` character mapping is used only in the **folded branch**, not on the primary `title` field. This is a search normalization choice, **not** a universal rule for all Vietnamese use cases.
- The `standard` tokenizer splits "cơ sở dữ liệu" into single tokens without full compound-word knowledge of "cơ sở" or "dữ liệu". Hence this design is a **baseline**, not a high-precision Vietnamese word segmenter.
- Single-shard/zero-replica mode is only for labs. Production requires shard/replica settings matched to load and availability.
- Changing an `index-time analyzer` on an already-indexed field generally requires reindexing into a new index to regenerate tokens.

### 5.2. Inspecting Tokens with `_analyze`

~~~http
POST /vi-analysis-baseline-lab/_analyze
{
  "analyzer": "vi_basic",
  "text": "Đà Nẵng - Cơ sở dữ liệu"
}

POST /vi-analysis-baseline-lab/_analyze
{
  "analyzer": "vi_folded",
  "text": "Đà Nẵng - Cơ sở dữ liệu"
}
~~~

Record **token text, position, start_offset, and end_offset** from the actual response. Conceptually, `vi_basic` keeps accented characters while `vi_folded` normalizes diacritics/characters further. Always verify actual tokens because Unicode, tokenizer rules, and filter order determine the result.

Do not test only one sentence. Include at minimum these categories:

| Data type | Test pair | What to evaluate |
|---|---|---|
| Compound words | "cơ sở dữ liệu" / "co so du lieu" | Matchability and phrase prioritization |
| Place names | "Đà Nẵng" / "Da Nang" | Diacritic normalization, `đ`, and proper nouns |
| Domain terms | "lập trình" / "lap trinh" | Unaccented recall without excessive confusion |
| Text with HTML | `"<p>Bảo mật</p>"` / "bao mat" | Is a separate `html_strip` filter needed? |
| Technical terms | "Spring Boot" / "springboot" | Spacing and tech-name variants |
| Product codes | "AB-123" / "ab123" | Avoid breaking codes requiring exact match |
| Unicode | Precomposed vs. combining character sequences | Do both Unicode encodings produce consistent tokens? |
| Meaning-changing diacritics | "má" / "ma" | False positives when folding diacritics |

### 5.3. Indexing Data and Running Both Search Branches

~~~http
PUT /vi-analysis-baseline-lab/_doc/a1
{
  "title": "Học cơ sở dữ liệu Elasticsearch",
  "body": "Hướng dẫn tối ưu tìm kiếm toàn văn",
  "category": "search",
  "published_at": "2026-10-10T00:00:00Z"
}

PUT /vi-analysis-baseline-lab/_doc/a2
{
  "title": "Du lịch Đà Nẵng",
  "body": "Khám phá địa danh và văn hóa",
  "category": "travel",
  "published_at": "2026-10-11T00:00:00Z"
}

PUT /vi-analysis-baseline-lab/_doc/a3
{
  "title": "Lập trình Java cơ bản",
  "body": "Hướng dẫn cho người mới bắt đầu",
  "category": "programming",
  "published_at": "2026-10-12T00:00:00Z"
}

POST /vi-analysis-baseline-lab/_refresh
~~~

Run a query across both fields:

~~~http
GET /vi-analysis-baseline-lab/_search
{
  "query": {
    "multi_match": {
      "query": "co so du lieu",
      "type": "best_fields",
      "fields": ["title^3", "title.folded"]
    }
  }
}
~~~

`title` is boosted higher to prioritize diacritic-preserving signals when queries match it. `title.folded` adds unaccented query coverage. This is a **starting point for experimentation**, not an optimal default ranking setup.

Next test:

~~~http
GET /vi-analysis-baseline-lab/_search
{
  "query": {
    "multi_match": {
      "query": "da nang",
      "fields": ["title^3", "title.folded"]
    }
  }
}
~~~

To determine whether results make sense, examine hit contents, `_score`, tokens generated by `_analyze`, and the list of documents that **should have appeared** but did not. Never conclude quality simply because a query returned at least one hit.

### 5.4. When Is No Plugin Needed?

Keep the baseline when:

- The application's evaluation query set already meets Precision@k/Recall@k/NDCG@k targets.
- Many fields are queried with `keyword`, `term`, `range`, or filters rather than relying on compound word segmentation.
- The deployment environment does not support custom plugins.
- Operations cannot yet guarantee plugin maintenance, upgrades, and security governance.
- Plugin costs outweigh relevance gains measured on real workloads.

However, distinguish **"no plugin needed yet"** from **"Elasticsearch already includes a dedicated Vietnamese tokenizer"**; those two statements are not equivalent.

## 6. Option B — ICU Analysis Plugin: Unicode Support, Not a Vietnamese Tokenizer Replacement

Elasticsearch offers the official **`analysis-icu`** plugin with ICU-based components: Unicode normalization, folding, collation, transliteration, and related features.

ICU can be helpful for:

- Normalizing Unicode across multiple diacritic/combining forms.
- Analyzing mixed scripts and reconciling spelling variations.
- Scenarios requiring locale-based collation/comparison rules.

However, **ICU is not a dictionary-based Vietnamese compound word segmentation plugin**. Do not assume installing `analysis-icu` automatically turns "cơ sở dữ liệu" into expected semantic units.

### Checking Availability

- **Self-managed:** if supported by your distribution, operators can install `analysis-icu` following the official plugin procedure.
- **Elastic Cloud Hosted:** enable the official plugin provided by the deployment, if available for the version/deployment.
- **Serverless:** you generally cannot install arbitrary plugins via CLI or ZIP upload; check the service's built-in feature list.

Example command **specifically for self-managed Elasticsearch servers**:

~~~bash
bin/elasticsearch-plugin install analysis-icu
~~~

Do not run this command on a Java application server expecting the cluster to pick up the plugin. Installation must happen on Elasticsearch nodes per your deployment method, and nodes require restarts to load the plugin when documented.

References:

- [Analysis ICU plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu)
- [Elasticsearch plugin CLI](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/elasticsearch-plugin)

## 7. Option C — Community Vietnamese Plugins

Elastic documentation mentions the **Vietnamese Analysis Plugin** among community-contributed plugins. Several public projects provide `vi_analyzer`, `vi_tokenizer`, or auxiliary token filters.

Examples for **research**, not current compatibility guarantees:

- [duydo/elasticsearch-analysis-vietnamese](https://github.com/duydo/elasticsearch-analysis-vietnamese): a community-developed Vietnamese analysis plugin project.
- [sun-asterisk-research/elasticsearch-analysis-vi](https://github.com/sun-asterisk-research/elasticsearch-analysis-vi): another implementation providing `vi_analyzer`, `vi_tokenizer`, and `vi_stop`; project docs note it uses the Cốc Cốc tokenizer.

**Important warning:** a README or version table in an older repository does not confirm that the latest binary is compatible with an Elasticsearch version running in 2026. Projects may list branches for older Elasticsearch lines or describe broad support without releasing/testing every minor/patch release. You must verify the **specific release artifact**, build descriptor, dependencies, environment, and test startup on staging.

### 7.1. What Must a Plugin Provide?

A plugin worth considering should address:

| Criterion | Mandatory questions |
|---|---|
| Functionality | Does it actually segment Vietnamese words, or only lowercase/stop words? |
| Input | How does it handle accented/unaccented Vietnamese, compound words, combining chars, URLs, and technical codes? |
| Output | Do tokens have valid positions/offsets for phrase queries and highlighting? |
| Configuration | What are the analyzer/tokenizer/filter names? Does it need external dictionaries or native libraries? |
| Performance | What are indexing throughput, search p95, and CPU/heap/native memory usage? |
| Operations | Are there reproducible releases, tests, changelogs, rebuild instructions, and active maintainers? |
| Versioning | Does it use the classic plugin API or stable analysis plugin API; which exact Elasticsearch versions are supported? |
| Security | Where is the artifact sourced? Are checksums/signatures/SBOM and dependencies verifiable? |
| Licensing | What are the licenses of the plugin, tokenizer, dictionary, JNI/native libraries, and bundled data? |

The name `vi_analyzer` **works only when a specific plugin registers that name on the node**. Do not declare `"analyzer": "vi_analyzer"` expecting Elasticsearch to download a plugin automatically.

### 7.2. Illustrative Verification After Installing a Plugin

Once plugin compatibility is confirmed, installed on all required nodes, and configured without extra parameters:

~~~http
GET /_nodes/plugins
GET /_cat/plugins?v

POST /_analyze
{
  "analyzer": "vi_analyzer",
  "text": "Hệ quản trị cơ sở dữ liệu và lập trình Java"
}
~~~

**The `_analyze` request above is a conditional illustration:** valid only when the plugin registers `vi_analyzer`. If your chosen plugin uses another name, substitute its actual name. On a cluster without the matching plugin, the API returns an unknown-analyzer error.

Compare output against `vi_basic` and `vi_folded` on the same sentence. A Vietnamese tokenizer may combine some multi-syllable words into single tokens; inspect actual `tokens[].token` and `position` values instead of forcing a predetermined "right" answer.

### 7.3. Example Mapping Using a Plugin Only After Verification

~~~http
PUT /vi-plugin-staging-lab
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vi_analyzer"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

Run this only when `vi_analyzer` is exposed by the installed plugin and supported across all required nodes. The example intentionally avoids fixing a plugin name, version number, or ZIP path because those details **vary by release package**.

Note: if a shard replica is relocated to a node missing the required plugin, indexing or opening the index may fail. Plugins must be part of **node bootstrap and upgrade automation**, not merely installed manually on one test node.

## 8. Compatibility Matrix: More Than Just the Elasticsearch Version Number

The decision to install a plugin requires checking at least these dimensions:

| Check dimension | How to gather | Acceptance criterion |
|---|---|---|
| **Elasticsearch version** | `GET /`, node info | Artifact matches exact plugin/API type and target version |
| **Plugin API type** | Plugin descriptor/build, developer docs | Classic plugin vs. stable analysis plugin; understand upgrade contract |
| **Lucene API** | Plugin and Elasticsearch dependencies/bundles | No binary/API conflicts |
| **Java/JDK** | Elasticsearch runtime, build metadata, plugin requirements | Bytecode and libraries compatible with supported runtime |
| **OS and CPU** | Node Linux/Windows/architecture, container arch | Native/JNI tokenizer includes compatible binaries if used |
| **Elasticsearch distribution** | Official Elastic, self-built, third-party product | Do not assume Elasticsearch plugins work on OpenSearch |
| **Deployment model** | Self-managed, Elastic Cloud Hosted, Serverless, other vendor | Valid installation method and deployment permission |
| **Service tier / subscription** | Actual subscription/contract | Permits using or uploading custom plugins per features and contract |
| **Plugin license / dependencies** | LICENSE, NOTICE, manifest, SBOM | Complies with usage, modification, and distribution terms |
| **Maintenance status** | Releases, CI tests, security issues, changelog | Reliable upgrade/rollback path from trusted artifact sources |

### 8.1. Classic Plugin API vs. Stable Analysis Plugin API

According to current Elastic documentation:

- **Classic plugins** are tied to a specific Elasticsearch version; most must match the node's **exact version**, even across patch releases, and usually require rebuilding/updating the plugin when upgrading.
- **Text analysis plugins built on the stable plugin API** have a more stable compatibility model within the **same major version**, subject to the API and platform version conditions. This is an **exception for plugins actually using the stable API**, not a blanket guarantee for every plugin offering an analyzer.

Do not apply the "same major works" rule to an older classic plugin merely because it also provides a tokenizer.

Verification examples:

| Scenario | How to handle |
|---|---|
| Elasticsearch 8.x with a classic artifact built for a different 8.y.z | **Do not assume compatibility**; obtain the exact build or rebuild/test |
| Elasticsearch within the same major with a properly built stable-API plugin | Verify stable API compatibility rules, minimum version, and dependencies |
| Upgrading to a new Elasticsearch major version | Treat as a fresh compatibility validation even if the plugin worked before |
| Nodes with mixed runtimes/CPUs | Test every target, especially native tokenizer libraries |
| Repository states "supports 7.4+" | Do not treat this as a verified compatibility matrix for 8.x/9.x |

Sources: [Elasticsearch plugin CLI — version compatibility](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/elasticsearch-plugin) and [Stable plugin API for text analysis](https://www.elastic.co/docs/extend/elasticsearch/creating-stable-plugins).

### 8.2. Commands to Check Version and Plugins

~~~http
GET /

GET /_nodes/plugins

GET /_cat/plugins?v
~~~

`GET /` reports the cluster version served by the endpoint; `_nodes/plugins` checks plugins per node, while `_cat/plugins` gives a tabular view convenient for manual inspection. In real environments, appropriate API permissions are required.

Do not check only one node:

1. Identify all Elasticsearch nodes involved in indexing, searching, and shard allocation.
2. Verify the plugin exists on every needed node with the same version and configuration.
3. Create an index and run `_analyze` on staging.
4. Test node restarts, shard recovery, and rollback before production rollout.

During rolling upgrades, sequence plugin and Elasticsearch deployments so nodes never boot with incompatible artifacts.

## 9. Distinguishing Three Types of Licenses or Entitlements

The word "license" in this context has **at least three meanings**:

### 9.1. Elasticsearch Distribution / License

Elasticsearch software, specific source components, and distributions have license terms depending on version and release channel. Avoid oversimplifications such as "Elasticsearch is always Apache 2.0" or "all versions share the same license".

Identify the **exact artifact being deployed**, not just the name "Elastic":

- Which distribution and version?
- Self-managed product or cloud service operated by which vendor?
- What requirements govern usage, redistribution, or offering it as a service?

Elasticsearch's own licensing terms **do not automatically determine** your rights to reuse a community plugin's code or libraries.

### 9.2. Provider Service Tier / Subscription

Your subscription can determine **your right to enable or upload custom plugins**, separate from reading source code or license files.

According to reviewed Elastic Cloud Hosted documentation, **uploading custom plugins** as extensions requires **Gold, Platinum, or Enterprise** tiers; configuration bundles have separate rules. Because commercial terms can change, confirm your active tier and applicable documentation **at deployment time**.

With **Elastic Cloud Serverless**, there is no arbitrary node-level plugin installation mechanism like self-managed; if a plugin capability is unavailable, choose a solution without custom plugins or switch hosting models.

With **self-managed**, having sysadmin privileges does not automatically mean any plugin can be used under any license. You must still review organizational policy, Elasticsearch terms, and plugin terms.

Sources: [Licenses and subscriptions](https://www.elastic.co/docs/deploy-manage/license), [Elastic Cloud Hosted plugins/extensions](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/elastic-cloud/add-plugins-extensions), [Plugins and configuration files](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files).

### 9.3. Plugin, Tokenizer, Library, and Dictionary Licenses

A plugin may consist of multiple components:

~~~mermaid
flowchart TD
    A["Elasticsearch Plugin"] --> B["Java plugin code"]
    A --> C["Native / JNI tokenizer"]
    A --> D["Dictionaries, models, linguistic data"]
    A --> E["Dependent libraries"]
    B --> F["LICENSE / NOTICE"]
    C --> F
    D --> F
    E --> F
    F --> G["Legal review and SBOM"]
~~~

For example, one public Vietnamese analysis repository includes an **LGPL-3.0** license file, while another may publish its wrapper code under **Apache-2.0**. Do not extrapolate one project's license to another project, or from wrapper code to bundled libraries, tokenizers, or dictionaries.

Before bringing an artifact into production, verify:

- The license of the **exact tag/release/commit**, not just the README homepage.
- Terms of direct and transitive dependencies, native libraries, and data/dictionaries.
- Obligations regarding copyright/NOTICE retention, source/object distribution, modifications, dynamic/static linking, and service delivery if applicable.
- Commercial usage and artifact/container-image distribution rights per organizational policy.
- Artifact integrity: checksums, download provenance, build reproducibility if needed, and vulnerability scan results.

This is a technical due-diligence checklist and **does not replace legal counsel**. When LGPL/GPL or other conditional licenses are involved, have legal and security teams review according to your actual distribution model.

## 10. Deployment Model Determines Feasibility

| Environment | Built-in analyzer | ICU plugin | Third-party Vietnamese plugin | Notes |
|---|---|---|---|---|
| **Self-managed** | Yes if analysis features supported | Installable for compatible releases | Installable when version, OS, permission, and license requirements are met | Responsible for updating all nodes, backups, and restarts |
| **Elastic Cloud Hosted** | Per cluster capabilities | Can select official plugin if offered | May require uploading custom extension and eligible subscription | Verify supported policies and versions |
| **Elastic Cloud Serverless** | Per service feature set | Do not assume custom plugin installation is available | No arbitrary self-managed-style plugin upload path | Prefer built-in analyzers or external segmentation |
| **Third-party Elasticsearch service** | Product-dependent | Dependent on allowlist and configuration | Provider-dependent | Do not extrapolate from Elastic Cloud Hosted docs |
| **OpenSearch** | Has its own analysis system | Check OpenSearch docs | **Do not assume Elasticsearch plugins are compatible** | Different distribution/API; requires matching build/plugin |

### 10.1. Self-Managed

A sound workflow:

1. Lock down Elasticsearch version, OS/CPU, Java, and plugin type.
2. Audit licenses, dependencies, and artifact provenance.
3. Spin up a staging environment mirroring production.
4. Install the plugin on **every Elasticsearch node that needs it** using the supported tool for your installation type. For newer official Docker images, refer to declarative plugin configuration rather than mutating containers manually.
5. Restart nodes per plan; verify `_nodes/plugins`, index creation, and `_analyze`.
6. Measure ingest throughput, search p95/p99, resources, and shard recovery.
7. Automate installing the exact same plugin version on new nodes during autoscaling/replacement.

Conceptual example with a **vetted** community plugin ZIP:

~~~bash
# Illustrative command on a self-managed Elasticsearch server.
# The ZIP must be a compatible artifact with verified license/checksum.
bin/elasticsearch-plugin install file:///opt/artifacts/vietnamese-analysis-plugin.zip

# List installed plugins; restart the node per deployment guide.
bin/elasticsearch-plugin list
~~~

Do not treat `/opt/artifacts/vietnamese-analysis-plugin.zip` as an existing file. It is a placeholder, **not** a verified plugin download URL.

### 10.2. Elastic Cloud Hosted

In Elastic Cloud Hosted, supported official plugins can be enabled through the deployment management UI; community plugins may require uploading a **custom extension** when permitted by subscription and policy. You cannot run `bin/elasticsearch-plugin` from your local laptop to modify Elastic-managed nodes.

Before selecting this approach, verify:

- Does the deployment permit the type of custom plugin needed?
- Which subscription/tier is the account on, and is the feature enabled?
- Does the ZIP include the right descriptor, artifact, and architecture for the cluster version?
- Does the deployment upgrade workflow preserve or update the custom extension to the matching version?
- Can you roll back the deployment/index/alias if the plugin fails?

Documentation: [Add plugins and bundles in Elastic Cloud Hosted](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/elastic-cloud/add-plugins-extensions).

### 10.3. Serverless or Environments Disallowing Custom Code

If policy prohibits custom plugins, do not try to "pack a tokenizer into a REST request" hoping the server will execute arbitrary code. Remaining options:

- Use a configurable analyzer built from available built-in components.
- Normalize/segment Vietnamese text **in the application** before sending documents and queries.
- Use another search service supporting specialized analyzers if relevance truly requires it and budget/policy allow.

In every case, external word segmentation must still align with consistent mappings, queries, and reindexing procedures.

## 11. Option D — Segmenting Vietnamese in the Application Instead of a Plugin

A Java service can run a standalone Vietnamese tokenizer before indexing, populate a dedicated `title_segmented` field, and pass queries through the same pipeline before sending them to Elasticsearch.

Illustrative data example:

~~~json
{
  "title": "Học cơ sở dữ liệu",
  "title_segmented": "Học cơ_sở dữ_liệu",
  "category": "search"
}
~~~

`title_segmented` is a **string explicitly generated by the application**, not an Elasticsearch-native format. Underscores here represent syllables joined by the external tokenizer solely to illustrate one representation convention.

### Illustrative Mapping

~~~http
PUT /vi-presegmented-lab
{
  "settings": {
    "analysis": {
      "analyzer": {
        "presegmented_vi": {
          "type": "custom",
          "tokenizer": "whitespace",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "title_segmented": {
        "type": "text",
        "analyzer": "presegmented_vi",
        "search_analyzer": "presegmented_vi"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

The `whitespace` tokenizer keeps underscore-joined sequences as a single token when no space is present, letting the application enforce a pre-segmented convention. However, **the application itself must ensure** source data and queries undergo equivalent processing.

~~~http
PUT /vi-presegmented-lab/_doc/article-01?refresh=wait_for
{
  "title": "Học cơ sở dữ liệu",
  "title_segmented": "Học cơ_sở dữ_liệu",
  "category": "search"
}

GET /vi-presegmented-lab/_search
{
  "query": {
    "match": {
      "title_segmented": "cơ_sở dữ_liệu"
    }
  }
}
~~~

**Important:** The search command above assumes the query already passed through the same external tokenizer and became `"cơ_sở dữ_liệu"`. Sending `"cơ sở dữ liệu"` directly to `title_segmented` causes the whitespace tokenizer to generate different terms and can miss matches.

### Trade-offs of External Segmentation

| Benefits | Costs |
|---|---|
| No need to install custom code in Elasticsearch | Must operate the tokenizer in both ingest and query services |
| Can choose an NLP library independent of Elasticsearch version | Must manage tokenizer versions, dictionaries, and output quality |
| Can create multiple fields for different ranking strategies | Increases index size and mapping complexity |
| Fits environments restricting plugins | Adds query latency if calling a remote tokenizer service |
| Full control over the Vietnamese pipeline | Tokenizer drift between index time and query time hurts recall |

**Safety rule:** Pin the tokenizer version in pipeline configuration and test suites. When upgrading the segmenter or dictionary, evaluate reindexing `title_segmented` and deploy the query service in lockstep; never upgrade one side while leaving the other on an old version indefinitely.

## 12. Quality Evaluation: Is a Plugin Actually Better Than the Baseline?

A plugin with a Vietnamese name that mis-segments domain terminology can perform worse than a simple baseline. Evaluate using the **exact same data, target mapping, query set, and scoring methodology**.

### 12.1. Minimum Query Suite

Build a test suite spanning multiple categories:

| Category | Example query | Labeled expectation |
|---|---|---|
| Compound words | "cơ sở dữ liệu", "xử lý ngôn ngữ" | Documents matching the exact concept rank at the top |
| Unaccented | "co so du lieu", "lap trinh java" | Finds accented documents while limiting false positives |
| Abbreviations | "CSDL", "ES", "JVM" | Expand only controlled synonyms |
| Proper nouns | "Đà Nẵng", "Hồ Chí Minh" | Correct place names, avoid erroneous merging |
| Technical terms | "Spring Boot", "PostgreSQL", "REST API" | Preserve product/technology names |
| Typos | "elastisearch", "datasbase" | Evaluate fuzzy/autocomplete separately, don't blame the analyzer for everything |
| Short queries | "má", "ma", "an" | Avoid overly broad merging when stripping diacritics |
| Business codes | "SKU-A12", "AB-123" | Do not corrupt exact-match IDs |
| Long text | A complete question | Stable segmentation and scoring |
| Noisy input | HTML, emoji, combining Unicode | No abnormal tokens or processing errors |

Each query should have a **labeled set of relevant documents**, including graded relevance if available. Hit count alone is an insufficient quality metric.

### 12.2. Metrics to Measure

| Category | Metric / check | Meaning |
|---|---|---|
| Retrieval | Recall@k, Precision@k | Are relevant documents found without too much noise? |
| Ranking | MRR, NDCG@k | Do the best results appear near the top of the list? |
| Text analysis | Token set, position, offset, token graph length | Why does the plugin make a difference? |
| Indexing | Documents/s, Bulk throughput, CPU, heap/native memory | Ingestion cost |
| Search | p50/p95/p99, timeout/error ratio | Query cost under real load |
| Storage | Index size, number of terms/segments, merge load | Cost of maintaining the index |
| Operations | Restart, recovery, rolling upgrade, behavior on node loss | Does the plugin increase availability risk? |

Note that Elasticsearch `_score` cannot be compared directly across two indices with different tokenizations. Grade **ranking on the same labeled query set**.

### 12.3. Proper A/B Testing

~~~mermaid
flowchart LR
    D["Fixed document set"] --> I1["Index A: baseline analyzer"]
    D --> I2["Index B: Vietnamese plugin / presegment"]
    Q["Labeled query set"] --> S1["Search index A"]
    Q --> S2["Search index B"]
    I1 --> S1
    I2 --> S2
    S1 --> C["Compare relevance, latency, resources"]
    S2 --> C
    C --> R["Evidence-based decision"]
~~~

Hold non-experimental variables constant: document set, filters, shard configuration where possible, Elasticsearch version, allocated resources, and latency measurement method. Verify `_analyze` first, then use Query DSL and `_explain`/`_profile` when diagnosing.

In multi-shard systems, shard statistics and routing can affect BM25; design tests carefully so scoring differences are not falsely attributed solely to the tokenizer.

## 13. Deployment Workflow with Rollback

### Phase 1 — Lock Technical Selection

1. Record the **exact** Elasticsearch version and hosting model.
2. Confirm whether custom plugins are permitted.
3. Finalize baseline, plugin, or external segmenter based on tests and the license checklist.
4. Record artifact name, hash/checksum, source repository/tag, dependencies, and owner.
5. Prepare an incident plan if the plugin fails to load or breaks compatibility on upgrade.

### Phase 2 — Create a Versioned New Index

Never modify the index-time analyzer of a live production field expecting existing data to reanalyze automatically. Instead:

- Create `kb-vi-v2` or a new versioned index with the chosen mapping/analyzer.
- Use component/index templates to apply configuration consistently across multiple indices.
- Reindex from a trusted source or use `_reindex` when appropriate, handling concurrent writes during migration.
- Verify document counts, per-item Bulk API errors, permissions, and the quality query suite.
- Switch read/write aliases as designed and monitor post-cutover.

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "kb-vi-v1",
        "alias": "kb-search"
      }
    },
    {
      "add": {
        "index": "kb-vi-v2",
        "alias": "kb-search"
      }
    }
  ]
}
~~~

**This is a conditional cutover operation.** Run it only when both indices and the alias exist, v2 data is complete, and the application is verified. Switching an alias in one request does not sync data or automatically create a rollback copy.

### Phase 3 — Observe and Roll Back

Monitor:

- Search errors, query latency, p95/p99, and timeouts.
- CPU, heap, native memory, indexing rate, merges, and shard health.
- Error rates on Vietnamese queries, especially accented vs. unaccented.
- Node/plugin startup failures after infrastructure changes.
- Ability to still query the intact old index if rollback is needed.

If rollback is required, switch the alias back to v1 following the tested plan. **Do not uninstall the plugin while index v2 still depends on it**, unless you ensure no active node/index relies on it and all related settings are handled. Uninstalling plugins out of order can prevent nodes from starting or leave indices/shards unusable.

## 14. Guided Lab: Making a Decision for a Concrete System

A Java/Spring Data Elasticsearch project needs Vietnamese document search and runs in one of three environments: self-managed, Elastic Cloud Hosted, or Serverless.

### Step 1 — Gather Environmental Facts

~~~http
GET /
GET /_nodes/plugins
GET /_license
~~~

`GET /_license` helps inspect cluster licensing where supported, **but is not sufficient to conclude** whether an Elastic Cloud Hosted subscription legally permits custom extensions or community plugins. Review the cloud console, contract, and service policies.

Fill out the table before deciding:

| Attribute | Value recorded in lab |
|---|---|
| Distribution and Elasticsearch version | ... |
| Deployment model | ... |
| Service tier / custom plugin entitlement | ... |
| JVM/OS/architecture | ... |
| Existing plugins/analyzers per node | ... |
| Ability to modify cluster/config | ... |
| Tokenizer/plugin/dependency licenses | ... |
| Relevance requirement (e.g., NDCG@10) | ... |

### Step 2 — Build the Baseline

Run the `vi-analysis-baseline-lab` index configuration from Section 5, index the three sample documents, and test `_analyze` and `multi_match`. Record tokens and top-k lists.

### Step 3 — Evaluate Plugin Feasibility

Do not rush installation. For a specific candidate:

1. Identify the exact repo/tag/release and selected artifact.
2. Prove the artifact matches the Elasticsearch version, plugin API type, JDK, and OS.
3. Inspect LICENSE/NOTICE/dependencies/dictionaries.
4. Check whether hosting permits installation; if not, document the external segmenter option.
5. Install **on staging**, run `_nodes/plugins` and `_analyze` on a representative corpus.

### Step 4 — Compare the Two Solutions

| Query | Baseline top 3 | Plugin/external top 3 | Ground-truth label | Explanation of difference |
|---|---|---|---|---|
| "co so du lieu" | Record actual | Record actual | ... | Diacritic folding / segmentation difference |
| "xử lý ngôn ngữ" | Record actual | Record actual | ... | Compound words / phrase |
| "lap trinh java" | Record actual | Record actual | ... | Technical terms and Vietnamese |
| "da nang" | Record actual | Record actual | ... | Letter đ and place name |
| "má" | Record actual | Record actual | ... | Avoiding semantic collision |

For each approach, measure p95 search latency and indexing throughput over a sustained period under representative conditions, rather than running a single manual query.

### Step 5 — Clean Up Lab Indices

~~~http
DELETE /vi-analysis-baseline-lab
DELETE /vi-presegmented-lab
~~~

Delete only **lab indices you created** in a test environment. If `vi-plugin-staging-lab` was created, clean it up separately once certain it holds no needed data or active config dependencies.

## 15. Common Pitfalls When Choosing a Vietnamese Analyzer or Plugin

| Misconception | Why it is wrong | How to fix |
|---|---|---|
| "Elasticsearch always has a `vietnamese` analyzer" | Not listed in the verified built-in language analyzers | Check docs and `_analyze` on your actual cluster |
| "ICU = Vietnamese word segmenter" | Unicode normalization differs from linguistic compound segmentation | Test the actual tokenizer on compound words |
| "Plugin says supports 7.4+ so it definitely runs on 9.x" | Broad README notes do not replace a specific build/release | Verify descriptor, API, tests, and exact version |
| "Same major version means every plugin works" | The stable API exception does not apply to classic plugins | Identify plugin API type before upgrading |
| "Open-source plugin means no license obligations" | Plugin, tokenizer, dictionary, and dependencies may carry different licenses | Perform an inventory and legal review |
| "Installing the plugin only on ingest nodes is enough" | Shards/search/index recovery may need the analyzer on other nodes | Install per docs on all relevant nodes |
| "Serverless has a REST API so plugins can be uploaded" | API access does not grant permission to run code on nodes | Check service policy; use baseline or external segmentation |
| "Stripping diacritics always improves quality" | Increases recall but can lower precision | Keep both original and folded branches, measure ranking |
| "Editing the analyzer automatically updates old index terms" | Already-written inverted indices are not rewritten automatically | Create index v2, reindex, and switch alias |
| "One query returning hits proves the plugin is good" | Does not reflect ranking, false positives, or performance | Evaluate a labeled query set under realistic load |
| "Search-time tokenizer can differ arbitrarily from index-time" | Non-matching terms can destroy recall | Test both `_analyze` pipelines and align versions |
| "A plugin running in dev will run on Cloud Hosted" | Differs in install permissions, runtime, security policy, and packaging | Check deployment target upfront |

## 16. Self-Check Questions

1. Why are `standard` + `asciifolding` not equivalent to Vietnamese word segmentation?
2. How can splitting "cơ sở dữ liệu" into six syllables versus three compound words affect phrase search?
3. When are multi-fields `title` and `title.folded` more useful than combining everything into one analyzer?
4. What class of problems does `analysis-icu` solve, and what does it not guarantee for Vietnamese?
5. Do two plugins both providing `vi_analyzer` necessarily share the same tokenization output and license?
6. Distinguish a classic plugin from a stable-API text analysis plugin during Elasticsearch patch/minor upgrades.
7. Besides Elasticsearch version, what factors can prevent a plugin from starting on a node?
8. Why is checking the wrapper plugin's license insufficient for evaluating native tokenizers and dictionary data?
9. How do Elastic Cloud Hosted and Serverless differ from self-managed regarding plugin installation?
10. If plugins are disallowed, what does the `title_segmented` pattern require from both ingest and query services?
11. Why measure NDCG@k/Recall@k instead of comparing raw `_score` values across two indices?
12. Why should you never uninstall a plugin before retiring indices that depend on its analyzer?
13. When upgrading a cluster from one major version to the next, which compatibility layers must be re-verified?
14. What could prevent `"da nang"` from matching `"Đà Nẵng"` even when `asciifolding` is configured?

### Case Study Exercise

You are responsible for company document search across roughly 2 million Vietnamese documents. The cluster runs Elasticsearch on a managed service; it is not yet certain whether your account has custom plugin installation rights. The product team wants better unaccented and compound-word search, while security requires an SBOM and license review for any external component.

Prepare a **technical decision record** covering:

1. Verified version/distribution/hosting/subscription evidence.
2. Two baseline custom analyzers and `_analyze` token comparisons.
3. One candidate Vietnamese plugin with specific release, compatibility matrix, artifact provenance, license/dependency check, and support risks.
4. An external segmentation fallback plan if plugin upload is unavailable.
5. Labeled query set, relevance metrics, latency, indexing throughput, and index size targets.
6. Index v2, reindexing, alias cutover, rolling upgrade, and rollback plans.
7. Final decision along with conditions requiring re-validation upon Elasticsearch upgrades.

## 17. References and Verification Sources

**Official Elastic documentation:**

- [Language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer): list of standard language analyzers.
- [Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins): official and community analysis plugins.
- [Elasticsearch plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins): plugin categories and management methods.
- [Manage plugins — self-managed](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/self-managed/manage-plugins): installation and node restarts.
- [Elasticsearch plugin command](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/elasticsearch-plugin): version compatibility, installing and removing plugins.
- [Stable plugin API for text analysis](https://www.elastic.co/docs/extend/elasticsearch/creating-stable-plugins): stable API compatibility scope.
- [ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter): character normalization and `preserve_original`.
- [Plugins on Elastic Cloud Hosted](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/elastic-cloud/add-plugins-extensions): official plugins, custom extensions, and subscriptions.
- [Licenses and subscriptions](https://www.elastic.co/docs/deploy-manage/license): licensing by deployment model.

**Community repositories to evaluate (not endorsements for a specific version):**

- [Duy Do — Elasticsearch Vietnamese Analysis](https://github.com/duydo/elasticsearch-analysis-vietnamese).
- [Sun Asterisk Research — Elasticsearch Analysis VI](https://github.com/sun-asterisk-research/elasticsearch-analysis-vi).

Compatibility conditions, cloud services, and subscriptions may change across releases. **Always verify current releases and contracts before deploying; do not rely on historical license/version tables as a support commitment.**

**Lesson completion criterion:** You can justify selecting a Vietnamese analyzer or plugin using tokenization tests, quality metrics, and a technical-licensing matrix; clearly explain why the solution matches the target version and hosting model; and design a test index alongside safe upgrade, reindex, alias switch, and rollback plans. Never approve a plugin for production solely because it produced Vietnamese tokens in a single `_analyze` call.
