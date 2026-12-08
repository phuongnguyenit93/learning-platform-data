# Filesystem Cache, JVM Memory, and Disk Access Costs

## 1. The Problem: Why Can Elasticsearch Be Slow Even When CPU Is Not Saturated?

In the **Lucene and Storage** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we need to understand the relationship between Lucene data on disk, the **operating system's filesystem cache**, **JVM heap**, and other forms of memory. This is an essential foundation for running Elasticsearch reliably when indexing documents, performing full-text search with Query DSL, computing relevance scoring, running aggregations, or executing vector search.

Consider a product search system with millions of documents. In the morning, initial queries take considerable time. After some traffic, the same kinds of queries become much faster. When a heavy data-import job starts running, search latency spikes again even though CPU utilization barely changes. One likely reason is that data previously held in the **page cache** was evicted, forcing Lucene to read more from storage or contend for I/O with writes and merges.

A common misconception is: “Giving Elasticsearch a larger JVM heap always makes it faster”. In reality, allocating too much RAM to heap leaves less memory for the filesystem cache; queries needing to read Lucene index files may hit disk far more often. Conversely, too small a heap triggers frequent GC pauses and starves query data structures and buffers.

This lesson answers four questions:

1. **Where does data live?** In Lucene segment files, OS page cache, JVM heap, and native memory.
2. **What must a query read?** The term dictionary, postings, doc values, stored fields, points/vectors, and other index structures.
3. **What drives I/O cost?** Cache misses, random lookups, translog writes, refresh, flush, merge, resource contention, and shard/segment counts.
4. **How do we verify bottlenecks?** Measure heap, GC, caches, page faults, disk I/O, search latency, merges, and test under realistic load.

After this lesson, you should be able to distinguish symptoms of **heap exhaustion**, **insufficient filesystem cache**, and **disk saturation**, while avoiding configuration changes based on a single isolated metric.

## 2. Memory Map of an Elasticsearch Node

An Elasticsearch node runs inside a JVM, yet not all RAM used by the node belongs to the **Java heap**. With Lucene, most durable index data lives in files on the filesystem. As the process reads them, the OS keeps file pages in RAM for reuse.

```mermaid
flowchart TB
    Q["Application: _search / _bulk"] --> E["Elasticsearch JVM"]
    subgraph JVM["Inside the Elasticsearch process"]
      H["JVM heap: objects, query/request cache, indexing buffer, fielddata..."]
      N["Native/off-heap: thread stacks, direct buffers, code cache, mmap mappings..."]
    end
    E --> H
    E --> N
    E --> R["Read/write Lucene files and translog"]
    subgraph OS["OS RAM and filesystem"]
      PC["Filesystem page cache: file pages resident in RAM"]
      DISK[("SSD/HDD: segments, translog, metadata")]
    end
    R --> PC
    PC <-->|"Cache miss / writeback"| DISK
```

This diagram is intentionally simplified. Memory-mapped (**mmap**) file pages can appear inside process memory metrics while simultaneously being managed by the OS page cache. **Do not add RSS, cached, and mapped numbers together as completely disjoint RAM pools**, because accounting can overlap.

### 2.1. Four Resource Groups to Distinguish

| Component | Managed By | Example Contents | Impact When Scarce |
| --- | --- | --- | --- |
| **JVM heap** | JVM/GC, capped by heap settings | Objects, query data structures, indexing buffer, certain Elasticsearch caches, fielddata | GC pressure, circuit breakers, `OutOfMemoryError`, or node instability |
| **Native/off-heap** | JVM native, Lucene, OS, and libraries | Direct buffers, thread stacks, JIT code cache, file-mapping metadata | Process can run out of memory even if heap is not full |
| **Filesystem page cache** | Kernel | Pages read from segments and other files | Higher cache misses, more operations waiting on storage devices |
| **Storage device** | Filesystem/block device | Segments, translog, cluster/node data on disk | I/O latency, queue depth, throughput, or free space becomes the bottleneck |

When measuring RAM, check whether the machine hosts **one node or multiple nodes**, whether Kibana, monitoring agents, Java apps, or other processes share the host, and what memory limits containers/VMs enforce. Elasticsearch does not exclusively own all host RAM if other processes share it.

## 3. How Does the Filesystem Cache Work?

The **filesystem cache**, commonly called the **OS page cache**, is RAM used by the kernel to hold pages of recently accessed or likely-to-be-reused files. When Lucene reads part of a segment:

1. If the corresponding page is already in the page cache, the read is served from RAM.
2. If not, the kernel must fetch the data from storage before the process can use it.
3. The kernel may load extra pages via *readahead* depending on access patterns.
4. Under RAM pressure, cached pages can be reclaimed to satisfy other memory demands.

The page cache is **OS-managed caching**. Elasticsearch does not need to load the entire inverted index into JVM heap to read index files fast.

### 3.1. Cache Hit and Cache Miss Model

```text
Query needs to read postings for token "bluetooth"
           |
           v
      Is the file page already in page cache?
         /                       \
       Yes                        No
        |                          |
   Read from RAM             Read from SSD/HDD
        |                          |
        +------------+-------------+
                     |
            Lucene processes results
```

Running the same Query DSL does not guarantee identical I/O behavior across two runs. Accessed data, cache state, newly indexed data, shard/segment counts, and background tasks can change between measurements.

Similarly, **you cannot conclude every second query is always faster than the first**: Elasticsearch's query/request caches have eligibility rules, the system might be low on RAM, or the query might touch different file regions.

### 3.2. Reading via `mmap` and the Kernel's Role

Lucene can access many index files using **memory-mapped I/O**. A file is mapped into the process's **virtual address space**; when reading a page not yet in RAM, the OS brings the file data into memory.

Key points:

- **Mapped virtual address space does not equal physical RAM consumed.** A node can map many large files without loading all of their contents into RAM.
- Both the page cache and `mmap` file-backed pages are managed by the kernel; they can be reclaimed when the system needs RAM.
- `mmap` does not eliminate I/O cost. Accessing a page not resident in memory can trigger a **major page fault** and wait on storage reads.
- Not all Lucene files and access patterns use the exact same I/O mechanism; Elasticsearch can combine multiple read approaches based on file type and storage configuration.

Elasticsearch/Lucene provides store access options; default store settings in standard deployments generally combine multiple strategies. There is no need to tweak `index.store.type` just to “enable caching”. Measure on your actual version and environment before altering I/O mechanisms.

### 3.3. “Used” RAM Can Be a Good Sign

On Linux, a large fraction of RAM often shows as **used** because the kernel puts idle RAM to work for file caching. This cache can normally be reclaimed when applications need memory. Therefore:

- Low `free` alongside high `MemAvailable` is **not sufficient to conclude RAM exhaustion**.
- High `ram.percent` in Elasticsearch CAT APIs **does not mean the JVM heap is full**.
- Combine `MemAvailable`, swap activity, page faults, I/O, and JVM metrics when diagnosing.
- Inside containers, cache memory may be charged against a **memory cgroup**, so check the container's limit rather than only host physical RAM.

The kernel manages the page cache system-wide or within the relevant cgroup limits; Elasticsearch's cache competes with files accessed by other processes sharing the filesystem.

## 4. What Is JVM Heap Actually Used For?

The **JVM heap** holds Java objects managed by the garbage collector (GC). Elasticsearch uses heap for many structures supporting indexing, querying, and coordination.

| Activity | Why Heap Is Needed | Pressure Example |
| --- | --- | --- |
| Indexing | Buffering data/documents before writing segments, pipeline objects | Large bulks, many concurrently writing shards |
| Search | Objects, collectors, priority queues for top hits, request handling | Complex queries, deep `from/size`, many shards |
| Aggregations | Datasets/buckets and intermediate structures | High-cardinality `terms`, many buckets |
| Query cache | Caching eligible segment-level query/filter results | Large working set of filters |
| Request cache | Caching eligible shard-level search responses | Repeated analytics queries |
| Fielddata/global ordinals | Structures for reading field values or ordering categories for aggregations | Many `keyword` values, fielddata enabled on `text` |
| Metadata, cluster state | Index/shard management structures and cluster tasks | Too many indices, shards, or mapped fields |

JVM heap **does not replace** the page cache: Lucene structures like postings, doc values, and stored fields live in files and are cached by the OS outside the heap.

### 4.1. Garbage Collection Is a Signal to Watch

If heap regularly approaches its limit, the JVM spends more effort collecting garbage. Depending on the situation, this reduces throughput, spikes latency, or triggers out-of-memory failures.

However, a single snapshot showing high `heap_used_percent` **does not automatically indicate an error**: GC may simply not have run at that instant. What matters more is the **post-GC trend**, GC frequency and total pause time, whether heap climbs steadily without recovering, triggered circuit breakers, and request failure rates.

Signals worth investigating together:

- Heap grows and **fails to drop sufficiently** across multiple GC cycles.
- Long GC pauses correlate with spikes in search/indexing latency.
- `circuit_breaking_exception`, memory rejections, or `OutOfMemoryError` occur.
- New queries/aggregations allocate many buckets, fielddata, or large heap objects.

Increasing heap is only a conditional remedy. If the root cause is an aggregation creating excessive buckets, poor mapping design, or shard sprawl, fixing the query or data model may be far more effective.

### 4.2. Fielddata and Doc Values Are Not the Same

Two concepts often confused in sorting/aggregation scenarios:

- **Doc values:** column-oriented data structures stored on disk, enabled by default for eligible field types (such as `keyword`, numbers, dates). When accessed, data benefits from the page cache.
- **Fielddata:** an in-heap structure typically loaded to operate on `text` fields. Enabling `fielddata=true` unnecessarily on `text` fields can consume large amounts of heap.
- **Global ordinals:** term mappings used by certain aggregations/joins, especially on `keyword`; building and holding them can consume substantial heap even when a field uses doc values.

Example product mapping:

```http
PUT /products-memory-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

`name` serves full-text search; `name.keyword` and `category` are far better suited for whole-value operations (within designed mapping limits). Do not enable fielddata on `name` just to aggregate when a `keyword` field meets the requirement.

## 5. Native Memory, Off-Heap, and True Process Limits

Beyond heap, Elasticsearch also uses memory for:

- **Thread stacks** for JVM threads.
- **JIT-compiled code, class metadata/metaspace**, and native JVM components.
- **Direct byte buffers** and certain I/O operations.
- **Memory mappings** of Lucene files and other native structures depending on version/configuration.
- OS and container components outside the `-Xmx` bound.

Therefore, configuring `-Xmx8g` **does not mean the node only needs 8 GiB of RAM**. You must leave enough memory for the rest of the process, the operating system, and cached file pages.

Also do not compare a node's `virtual memory size` directly against physical RAM. Virtual address space can be huge because files are memory-mapped; to understand real pressure, examine resident memory, reclaim activity, swap, page faults, memory cgroups, and latency impact.

When running multiple nodes on the same host, each node has its own heap and native memory, yet all nodes compete for that machine's RAM, cache, and I/O. Splitting one machine into multiple containers **does not create extra physical resources**.

## 6. Which Structures Does Lucene Store Data In?

Elasticsearch builds on Apache Lucene. Each Elasticsearch shard corresponds to one Lucene index containing one or more **segments**. Segments are largely treated as **immutable**: writes create new segments, deletions/updates use metadata markers, and merges consolidate segments later.

| Structure | Purpose | Typical Access Pattern |
| --- | --- | --- |
| **Term dictionary** | Locate indexed terms | Look up query terms |
| **Inverted index / postings** | Map tokens to documents; may hold positions/frequencies | Full-text `match`, phrase queries, BM25 scoring |
| **Doc values** | Column-oriented per-document value reads | Sorting, aggregations, scripts reading eligible fields |
| **Stored fields / `_source`** | Return document data to clients | Fetch top hits, inspect document details |
| **Point/BKD structures** | Query ranges of numbers, dates, coordinates by field type | `range`, geo/range queries |
| **Vector structures** | Approximate nearest-neighbor search over embeddings, e.g., HNSW when configured | kNN/vector search; can read across multiple data regions |
| **Segment metadata/live docs** | Track segment layout and deleted documents | Open readers, filter live documents |
| **Translog** | Support durability for changes not yet fully committed in Lucene | Writes, fsync, crash recovery |

Do not reduce every part of a query to a single disk-read pattern. For example:

- A `term`/`match` query reads the term dictionary, postings, and scoring data.
- `range` on numbers accesses point/BKD structures.
- `terms` aggregations read field values, typically via doc values and appropriate ordinals structures.
- Returning many `_source` fields can inflate **fetch phase** cost even when the query phase is fast.
- Vector kNN queries can read graphs, vector data, and auxiliary structures; I/O and memory behavior depend on mapping, engine/version, quantization, and retrieval settings.

### 6.1. A Query Usually Has Two Distinct Phases of Work

```mermaid
flowchart LR
    Q["GET /products/_search"] --> QUERY["Query phase"]
    QUERY --> T["Term dictionary / postings / BKD / vector"]
    T --> SCORE["Score and collect top document IDs"]
    SCORE --> FETCH["Fetch phase"]
    FETCH --> SRC["_source / stored fields"]
    SRC --> RESP["Return hits and aggregations"]
```

This models I/O conceptually, not a rigid I/O sequence for every query type. If a response only needs statistics with `size: 0`, fetching `_source` for hits does not happen the way it does when returning document lists.

### 6.2. When Does an Index “Fit in RAM”?

Frequently accessed file pages can stay in the page cache while rarely touched parts remain on disk. There is no absolute rule that “the entire index must fit in RAM”. Even when an index exceeds RAM, an application can still perform well if its **working set** (the pages repeatedly accessed) fits in available memory and storage performs adequately.

Conversely, a small index can still suffer high latency if queries are expensive, mappings are flawed, caches churn, GC pauses are long, or the cluster is heavily merging data.

## 7. The Read Path: Cold Cache, Warm Cache, and Disk Access Costs

Consider a query searching products by name and filtering by price:

```http
GET /products-memory-lab/_search
{
  "size": 10,
  "_source": ["name", "category", "price"],
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
```

A simple view of execution time:

```text
Total request time
 ≈ network + queue + scheduling
   + CPU query processing
   + Lucene data read time (RAM or disk)
   + fetch + result merge + serialization
```

This breakdown **guides measurement**, not an exact additive formula for every system; portions of work run in parallel.

### 7.1. Cold Cache

When data pages are not yet in the page cache, the kernel must read from storage. Latency can climb especially with many small, scattered reads (random I/O) or data spread across many segments or shards.

A newly created index or a newly joined node may see heavy disk reads. Note that **restarting the Elasticsearch process does not necessarily wipe the page cache** because the cache belongs to the OS, though node restarts affect many other factors as well.

### 7.2. Warm Cache

Once hot pages reside in RAM, Lucene reads faster; query/request caches and warmed-up structures can also reduce work. Timings measured across repeated runs often reflect **overall system warmup**, not the filesystem cache alone.

To prove page cache effects, inspect **disk reads, major faults, cache/reclaim metrics, and system activity** as well. Seeing a single `took` number drop does not prove the cause.

### 7.3. Random I/O vs. Sequential I/O Costs

Search reads often touch scattered data regions. Segment writes and merges tend to produce larger, more sequential read/write streams, though behavior depends on data and filesystem. SSD/NVMe handles random I/O far better than HDD; yet SSDs still have bandwidth, IOPS, queue depth, and latency limits—especially when indexing, merging, and searching run concurrently.

Metrics to watch include:

- **IOPS**: read/write operations per second.
- **Throughput**: bytes read/written per second.
- **Latency**: duration of an individual I/O operation.
- **Queue depth / I/O pressure**: queued or stalled I/O work.
- **Read/write mix**: ratio of reads to writes.
- **Working set and cache hits**: file data reused from RAM.

A drive boasting high sequential throughput specs does not guarantee low latency under heavy concurrent random reads.

## 8. The Write Path: Indexing Buffer, Translog, Refresh, Flush, and Merge

Do not look solely at search when analyzing disk costs. Elasticsearch simultaneously serves reads while ingesting new documents, updating, deleting, and periodically merging segments.

### 8.1. When a Document Is Written

At a high level, writing a document involves these mechanisms:

1. The request reaches the responsible shard; content is processed into Lucene structures inside the indexing buffer.
2. The operation is written to the **translog** to support recovering changes not yet fully committed to Lucene.
3. Per the durability policy, the translog is synced to storage (**fsync**) at the appropriate time; default behavior favors per-request durability, though actual settings must be checked.
4. A **refresh** opens new segments so searchers see the new document—this is **near real-time search**.
5. **Flush/Lucene commit** and translog lifecycle rotation establish durable recovery points; **merge** later consolidates segments to optimize reads/writes and reclaim deleted data.

```mermaid
flowchart TB
    W["Index/Bulk request"] --> IB["Indexing buffer in JVM"]
    W --> TL["Translog on filesystem"]
    IB --> RF["Refresh: create/open searchable segments"]
    RF --> SG[("Lucene segments")]
    SG --> MR["Background merge"]
    MR --> NS[("Merged segments")]
    TL --> FS["Fsync per durability policy"]
    SG --> FL["Flush / Lucene commit"]
```

This diagram is simplified to separate roles. Actual ordering, concurrency, and write details are more intricate, involving replication and multiple shards; **refresh is not fsync** and **flush is not merge**.

### 8.2. Distinguishing Three Easily Confused Activities

| Activity | Primary Goal | Affects I/O? | Common Misconception |
| --- | --- | --- | --- |
| **Refresh** | Make indexed changes visible to search | Can write/open segments and add system cost | “Refresh guarantees durable writes” |
| **Flush** | Commit Lucene state and manage translog lifecycle | Writes data and syncs on storage | “Flush just makes search results fresher” |
| **Merge** | Consolidate segments, clean up deleted/updated data | Reads old segments, writes new segments; can consume heavy I/O | “Merge is lightweight and should be called manually often” |

**Merging** can cause **write amplification**: beyond raw bytes of newly ingested data, the system reads and rewrites segments repeatedly during merges. Under heavy ingestion, merges can contend for storage bandwidth with running queries.

### 8.3. Why Should You Avoid Forcing Refresh Continuously?

For example, in labs we often write:

```http
PUT /products-memory-lab/_doc/101?refresh=wait_for
{
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1490000,
  "created_at": "2026-11-01"
}
```

`refresh=wait_for` waits until a relevant refresh makes the write visible to search. It fits **tests needing immediate read-after-write**. In high-volume ingestion pipelines, triggering refreshes too frequently generates many small segments, increases merge work, and degrades performance.

Keep these distinct:

- **Write acknowledged:** API confirms the operation per the configured durability mechanism.
- **Visible to search:** governed by refresh.
- **Commit/flush:** part of maintaining Lucene recovery points.
- **Replica:** improves availability and recovery if a shard/node fails.
- **Snapshot:** independent backup, not replaced by replicas or the translog.

## 9. Three Distinct Cache Layers in Elasticsearch

When optimizing queries, at least three caching mechanisms are commonly confused:

| Mechanism | Primary Location | Cached Unit | When Helpful |
| --- | --- | --- | --- |
| **OS filesystem cache** | Kernel-managed RAM | Pages of Lucene files | When many queries re-read the same index regions |
| **Node query cache** | JVM heap, bounded by config | Segment-level matching results for eligible query clauses | Repeated filters on infrequently changing data |
| **Shard request cache** | JVM heap, bounded by config | Shard-level results for eligible searches, typically `size: 0` analytics | Repeated dashboards/aggregations on stable data |

Fielddata and global ordinals also carry separate memory costs. Not every cache is directly controlled by the application.

### 9.1. What Makes Caches Ineffective?

- Query/cache keys constantly changing due to dynamic timestamps, pagination, or varying parameters.
- Queries not qualifying for query/request caches.
- Refreshes and segment lifecycles invalidating or requiring rebuilds of cached entries.
- Working sets exceeding cache capacity, causing **evictions**.
- Too many shards, overly broad fan-out queries, or heavy heap/OS memory pressure.
- Data updating continuously so query results are rarely reused.

**Increasing heap does not raise the filesystem cache hit rate.** A larger query cache might benefit one workload while shrinking the RAM left for the page cache.

### 9.2. Cache Considerations for Aggregations

A dashboard repeatedly running aggregations over infrequently updated data can benefit from the shard request cache when searches qualify. Conversely, queries using `now`, rapidly mutating data, heavy aggregations, or frequent refreshes may not cache as expected.

Inspect cache hits/misses, evictions, processing time, and refresh rates before changing settings. If a high-cardinality aggregation causes heap pressure, simply “enabling cache” will not fix the root cause.

## 10. Allocating RAM Between Heap and Filesystem Cache

Elasticsearch can automatically size the heap in many modern environments and versions. Whenever possible, **start from supported automatic heap sizing**, then measure under load. Where manual sizing is required, a common rule of thumb is **do not allocate all RAM to the JVM heap** so room remains for the filesystem cache.

### 10.1. An Illustrative Example

Suppose a host has **32 GiB of RAM**, running a single Elasticsearch data node and minimal other processes. You might allocate roughly **16 GiB** to the JVM heap as an initial reference point, leaving the rest for native memory, the OS, and the page cache.

This is **not a guaranteed optimal formula** for every cluster:

- Node roles and settings alter heap requirements.
- Read/write ratios, working set size, and shard count affect page cache needs.
- JVM/Elasticsearch have constraints around compressed ordinary object pointers (compressed oops); the effective threshold depends on the JVM and settings—do not treat one fixed “maximum number” as universal across all versions.
- RAM for the OS, native overhead, and other apps must be subtracted before estimating cache capacity.
- Containers may enforce lower RAM limits than the physical host: calculate against the **memory limit the node actually sees**.

One way to picture the memory budget:

```text
Physical RAM / container limit
  ≈ JVM heap
    + native/direct/stack/JVM overhead
    + available filesystem cache
    + OS and other processes
```

This is a **budgeting model**, not an exact sum across every monitoring tool; file-backed pages can overlap in accounting.

### 10.2. What Happens If Heap Is Raised from 16 GiB to 28 GiB?

It may reduce GC pauses or circuit breakers if the workload truly lacked heap. However, RAM remaining for the page cache, native/OS, and other processes shrinks. For search workloads on large indices, cache misses and disk reads can rise, potentially making the whole node **slower**.

Therefore, decisions must consider all of:

- Post-GC heap, GC pause times, and circuit breakers.
- Disk read latency, major faults, and page reclaim.
- Application-level throughput and latency.
- Index sizes/layouts, shard count, and hot working set size.
- Nodes per host and VM/container memory limits.

### 10.3. When Should You Add RAM or Data Nodes?

If heap is healthy and CPU is not saturated yet queries are I/O-bound, adding RAM available to the page cache or spreading data across data nodes with smaller per-node working sets **can** improve performance.

However, adding nodes will not help on its own if:

- Shard counts or routing prevent balanced load distribution.
- Shared underlying storage remains the bottleneck.
- Queries trigger excessive unnecessary reads or fetches.
- The cluster suffers extra metadata and network overhead.
- A single query is bottlenecked by sequential processing or latency from one data source.

Measure before and after on the exact same workload, avoiding conclusions from a single data point.

## 11. Observing Issues with Elasticsearch APIs

### 11.1. Check Per-Node Heap and RAM

```http
GET /_cat/nodes?v&h=name,ip,heap.percent,ram.percent,cpu,load_1m
```

In CAT output, `heap.percent` reflects heap usage at sampling time, while `ram.percent` relates to OS RAM visible to the node; it can be high due to OS cache.

For automated analysis, prefer JSON APIs over parsing CAT tables:

```http
GET /_nodes/stats/jvm,fs,indices,breaker?pretty
```

Key sections to inspect:

| Section in Node Stats | Signals to Inspect | Initial Interpretation |
| --- | --- | --- |
| `jvm.mem` | Heap used/max and JVM memory pools | Persistently high heap, low headroom |
| `jvm.gc.collectors` | GC counts and durations | Do GC spikes correlate with latency? |
| `indices.segments` | Segment structure memory, segment counts | Are segments/metadata growing excessively? |
| `indices.fielddata` | Fielddata memory and evictions | Are aggregations/sorts burdening heap? |
| `indices.query_cache` | Hits, misses, evictions, memory | Are filters being reused effectively? |
| `indices.request_cache` | Hits, misses, evictions, memory | Are eligible searches/aggregations cached? |
| `indices.search` | Search counts, times, and active searches | Where are searches slowing or queuing? |
| `indices.indexing` | Indexing counts and time | Is heavy indexing active? |
| `indices.merges` | Current/total merges, time, and bytes | Are merges saturating I/O? |
| `indices.refresh` / `indices.flush` | Operation counts and durations | Is refresh/flush frequency abnormal? |
| `fs` | Disk capacity and I/O stats where supported | Low disk or heavy read/write activity? |
| `breaker` | Memory circuit breaker status | Are queries exceeding estimated memory limits? |

Subfield names and returned stats vary by version, OS, and node type; not every environment exposes identical I/O metrics.

You can narrow stats output:

```http
GET /_nodes/stats/indices/search,segments,query_cache,request_cache,fielddata,merges,refresh,flush?pretty
```

For a test index:

```http
GET /products-memory-lab/_stats/search,segments,merges,refresh,flush,translog?pretty
GET /_cat/segments/products-memory-lab?v
```

Use `_cat/segments` to inspect segment counts, sizes, and per-shard state. **Do not** assume “fewer segments is always better” and force-merge an actively written index: manual merging can consume heavy disk and increase future write amplification.

### 11.2. Inspecting Query Cache and Request Cache

```http
GET /_nodes/stats/indices/query_cache,request_cache?pretty
```

Many metrics are **cumulative counters** since node startup; to understand current load, measure **deltas over time**. For instance, 10,000 total cache hits does not tell you whether the cache remained effective over the last 5 minutes.

A high hit rate also does not guarantee low application latency: requests can still spend time on fetch, uncached aggregations, network, or queuing.

### 11.3. Using Search Profile Appropriately

```http
GET /products-memory-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
```

The **Search Profile API** breaks down execution time across query components on shards. Profiling adds overhead and does not reflect full end-to-end request time—for instance, it cannot on its own determine network latency or individual storage cache misses.

Combine profiling with node stats, OS I/O metrics, and client-side latency measurements. To inspect JVM bottlenecks, you can also check hot threads when appropriate:

```http
GET /_nodes/hot_threads?threads=3
```

Hot threads are useful for spotting CPU, GC, or thread-synchronization hotspots, but do not replace profilers or I/O metrics.

## 12. Observing from the OS and Container Layer

The tools below apply to Linux machines running Elasticsearch. On Docker Desktop/WSL2 or Kubernetes, inspect the **actual Linux VM/container and cgroup** where the node executes rather than looking only at Windows Task Manager.

```bash
# Memory overview: check available, not just free
free -h

# Memory, swap, CPU, and sampled I/O activity
vmstat 1 5

# Disk utilization, await/latency, and queue depth; usually requires sysstat
iostat -xz 1 5

# Inspect detailed fields such as Cached and MemAvailable
grep -E 'MemTotal|MemAvailable|Cached|SwapTotal|SwapFree' /proc/meminfo
```

These are **read-only observation commands** and do not modify Elasticsearch data. Device names, fields, and availability depend on the OS and tools installed.

| OS Signal | How to Interpret |
| --- | --- |
| Sustained deep drop in `MemAvailable` | Kernel has little headroom for new allocations without heavy reclaim |
| Frequent swap-in/swap-out | Memory access may slow severely; review RAM and swap settings |
| Rising major page faults | File-backed pages may be loading from storage; correlate with disk reads and processes |
| Disk read bytes/IOPS rising alongside search latency | Indicates queries are incurring disk read costs |
| Rising disk write bytes and merge time | Ingestion/merges may be competing for I/O with search |
| Sustained high I/O await and queue depth | Storage device/infrastructure may be bottlenecked |
| Container memory near limit, OOM kills | Container-level memory issue, even if heap never reached `-Xmx` |

**Never try to “clear the page cache” by dropping caches on a shared host** just for an experiment. Doing so disrupts other processes and skews conclusions by drastically altering system state. To measure cold vs. warm behavior scientifically, use an isolated test environment, repeatable methodology, and controlled background tasks.

## 13. Controlled Practice: Measuring Before and After Data Access

This lab focuses on **observing behavior**, not claiming a fixed response time. Assume you have the `products-memory-lab` index from Section 4 and a test cluster with sufficient resources.

### Step 1 — Add Sample Data

```http
PUT /products-memory-lab/_doc/102?refresh=wait_for
{
  "name": "Bàn phím cơ không dây",
  "category": "accessories",
  "price": 890000,
  "created_at": "2026-11-02"
}

PUT /products-memory-lab/_doc/103?refresh=wait_for
{
  "name": "Tai nghe chụp tai có micro",
  "category": "audio",
  "price": 990000,
  "created_at": "2026-11-03"
}
```

You can ingest more valid data via the Bulk API if you need enough volume to observe real I/O. Do not extrapolate production performance from three documents: tiny datasets almost never represent a real working set.

### Step 2 — Record a Baseline

```http
GET /_nodes/stats/jvm,fs,indices?pretty
GET /products-memory-lab/_stats/search,segments,merges,refresh?pretty
GET /_cat/segments/products-memory-lab?v
```

Record timestamps and system load. If you have Linux host access, run `iostat`/`vmstat` in parallel. Note the time, shard/segment counts, index state, and any background requests.

### Step 3 — Run the Same Query Repeatedly

```http
GET /products-memory-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
```

Run over an appropriate window/repetition count for the lab, recording `took` and **client-side latency**. Check query/request cache counters and disk reads before and after.

Do not assume faster subsequent runs prove **only** the filesystem cache helped; JIT warmup, search caches, scheduling, and shifting load also play a part.

### Step 4 — Compare with an Aggregation Query

```http
GET /products-memory-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": { "field": "category", "size": 10 }
    },
    "avg_price": {
      "avg": { "field": "price" }
    }
  }
}
```

A `size: 0` query does not fetch document hits like a normal result list. When run repeatedly over unchanged, eligible data, the request cache can take effect. Watch cache hits/misses, heap, GC, and latency.

### Step 5 — Introduce Concurrent Writes for I/O Contention

In your dedicated lab, send a moderate Bulk batch while running queries concurrently. Observe `indices.merges`, `refresh`, write throughput, disk writes, queue/await, and query latency.

**Do not force-merge, delete volumes, stop nodes, or drop host-wide caches** to simulate effects outside an isolated test environment. Those actions can consume heavy resources or cause data loss if run accidentally on an active system.

### Step 6 — Record Experimental Results

| Measurement Point | Client Search Latency | `took` | Heap/GC | Disk Reads | Disk Writes/Merge | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | … | … | … | … | … | … |
| Repeated query | … | … | … | … | … | … |
| Repeated aggregation | … | … | … | … | … | … |
| Query + Bulk | … | … | … | … | … | … |

Compare using **distributions across multiple samples** (such as median and p95) rather than picking a single fastest or slowest run. If the dataset is too small to show noticeable differences, explicitly document the lab's limitation rather than inventing numbers.

## 14. Diagnosing Three Real-World Scenarios

### Case A: High Heap, Increasing GC, Slow Search

**Symptoms:** persistently high `heap.percent` that barely drops after GC; circuit breakers or GC pauses occurring; high-cardinality aggregations running.

**Investigation steps:**

1. Inspect `jvm.gc`, `fielddata`, `segments`, cache memory, and circuit breakers.
2. Check mappings: is fielddata enabled on `text`? Are `terms` aggregations using huge bucket sizes?
3. Check shard/index counts and queries allocating large numbers of objects.
4. Reduce heap consumption in queries/mappings first, then assess whether heap sizing or load distribution needs adjustment.

**Why not just raise heap?** A larger heap shrinks the page cache while the underlying heap-consumption bug remains.

### Case B: Healthy Heap, High Disk Reads, Rising p95

**Symptoms:** heap/GC look normal; disk I/O await rises, major faults are high, query latency climbs while searching large indices.

**Possibilities:**

- Lucene's working set exceeds RAM available for the page cache.
- Other nodes or applications on the host trigger memory reclaim.
- Queries target too many shards/indices, fetch huge `_source` payloads, or scan uncached regions.
- Storage suffers high random-read latency or background contention.

**Resolution path:** measure OS cache and disk I/O; narrow query scope, optimize fetch/sort/aggregations, consider SSDs, add RAM, or distribute across data nodes if testing proves beneficial.

### Case C: Slow Search During Heavy Ingestion

**Symptoms:** write throughput is high, merge time/size grows, disk writes and queues climb; search latency degrades even though heap is not full.

**Possibilities:**

- Indexing and merges compete for bandwidth/IOPS with search.
- Overly frequent refreshes generate many small segments.
- Unsuitable shard count or ingest pipeline.
- Storage lacks sufficient speed for combined read/write load.

**Resolution path:** measure `indices.indexing`, `merges`, `refresh`, and disk I/O; tune Bulk batch sizes and concurrency, choose a sensible refresh strategy, and balance shards/hosts and storage capacity. Do not force manual merges as a default firefighting measure.

## 15. Optimization Principles Before Changing Memory Settings

| Solution Area | When to Consider | What to Evaluate |
| --- | --- | --- |
| **Keep heap balanced** | GC or circuit breakers show proven heap shortage | Headroom for native/OS/page cache, automatic sizing |
| **Add physical RAM or raise memory limit** | Hot working set gets evicted from RAM, memory pressure observed | Reduction in disk reads and latency |
| **Use storage with strong random I/O** | High cache misses; SSD/HDD is the bottleneck | IOPS, latency, throughput, and background load |
| **Eliminate unnecessary shards/segments** | Many tiny indices, coordination overhead, heavy merges | Index/shard plan, integrity, and migration cost |
| **Optimize Query DSL and search scope** | Broad scans, heavy fetch/sort/aggregations | `profile`, shard count, latency, and relevance |
| **Design mappings carefully** | High fielddata, poorly used doc values | Field types, analyzers, reindex feasibility |
| **Throttle ingestion** | Merges competing for I/O with search | Bulk batching, concurrency, refresh, ingest scheduling |
| **Scale out to new data nodes** | Node saturated, shards distributable, independent storage | Network, rebalancing, cluster overhead, and HA |
| **Monitor caches conditionally** | Repeated dashboards/filters | Cache hit/miss/eviction rates, refresh frequency |

### 15.1. Practices That Commonly Make Things Worse

- Assigning **almost all RAM** to `-Xmx` assuming the node does not need a filesystem cache.
- Setting heap too low for workloads with complex aggregations or heavy indexing.
- Enabling fielddata across `text` fields to silence aggregation errors without checking memory cost.
- Increasing shard counts indefinitely expecting searches to always parallelize faster.
- Running `_forcemerge` repeatedly on actively written indices to “clean up” segments; over-merging spikes I/O and creates huge, hard-to-manage segments.
- Disabling memory safeguards, forcing swap off, or tweaking sysctl knobs without evaluating OS/container effects.
- Seeing `ram.percent=95` and concluding RAM is exhausted without checking `MemAvailable`, swap, and disk pressure.
- Promising production SLAs from a single warm-cache query run.

### 15.2. Why Replicas Do Not Replace the Page Cache

Replica shards maintain **separate Lucene files** on different nodes. Depending on query routing, a search may hit either the primary or a replica. Replicas distribute read capacity and improve availability, yet each node needs its own memory and I/O resources; warm cache on node A does not automatically “transfer” to node B.

When a node fails, queries failing over to a replica may hit uncached pages on the replacement node. Hence, failover can trigger latency fluctuations even while the cluster continues serving requests.

More importantly, **replicas are not backups**: document modifications or deletions replicate to replicas as well; independent recovery points require properly configured and tested **snapshots**.

## 16. Connections to Other Elasticsearch Module Topics

- **Mappings and analyzers:** determine how text is analyzed, postings/term dictionary structure, and what data must be read; poor mappings inflate I/O or heap.
- **Query DSL and relevance scoring:** dictate which posting lists, BKD points, doc values, or `_source` fields are accessed; BM25 relies on lexical index statistics.
- **Aggregations:** usually use doc values and intermediate heap structures; high cardinality creates memory pressure.
- **Vector search:** vector data and approximate nearest-neighbor structures exhibit different memory/disk access patterns from full-text; benchmark with your exact embedding model, index configuration, and version.
- **Shard management:** each shard is an independent Lucene index; too many shards consume heap, segment metadata, file handles, and coordination resources.
- **Performance:** speed depends simultaneously on CPU, heap, filesystem cache, storage, network, and query design.
- **Security/backups:** the filesystem cache does not replace access control, encryption, or snapshots; files still reside on disk and must be properly protected.
- **Java / Spring Data Elasticsearch:** clients control batch sizes, concurrency, and Query DSL shape, though they do not directly manage the server's kernel page cache.

Understanding these connections helps you spot “apparent Elasticsearch slowness” that actually stems from **how data is indexed**, **concurrent workload patterns**, or **memory configuration on the host running Elasticsearch**.

## 17. Self-Check Questions and Thought Exercises

### Question 1 — Distinguishing Heap from Page Cache

A node reports `heap.percent=55`, `ram.percent=96`, yet `MemAvailable` remains healthy and there is no swap activity. Is that enough evidence to conclude the node is out of RAM or needs more heap?

**Hint:** `ram.percent` includes RAM used for caching; inspect trends and OS metrics rather than one snapshot.

### Question 2 — Can Raising Heap Slow Down Search?

A 32 GiB data node has its heap raised from 12 GiB to 28 GiB. GC drops, yet disk reads and p95 search latency rise. Explain one plausible cause and suggest metrics to confirm it.

**Hint:** the RAM balance across heap, native memory, OS, and filesystem cache changed.

### Question 3 — Why Can `size: 0` Help?

A dashboard only needs product counts by category and average price. Why is `size: 0` usually preferable to returning 10,000 hits and grouping on the client? Which data might Elasticsearch still need to read?

**Hint:** separate fetching `_source` from query/aggregation execution; consider doc values and the request cache.

### Question 4 — Refresh, Flush, and Merge

An application sets `refresh=true` on every document during a large ingest stream. What happens to segment counts and merge cost? Why does refresh not mean data is snapshotted?

### Question 5 — Evidence-Based Root Cause Analysis

You observe rising search latency while CPU stays normal. Name at least **three independent measurements** to distinguish among:

1. Heap/GC exhaustion.
2. Frequent page cache eviction.
3. Disk contention from merges or other I/O.

### Practice Exercise — Diagnostic Matrix

Fill in your predictions and verify them with metrics in a test environment:

| Scenario | Heap/GC | Page Cache or Disk Reads | Merge/Write I/O | Hypothesis |
| --- | --- | --- | --- | --- |
| First query after touching lots of data for the first time | … | … | … | … |
| Repeated query on an unchanged index | … | … | … | … |
| High-cardinality aggregation | … | … | … | … |
| Large bulk ingest running alongside search | … | … | … | … |
| A newly promoted/routed replica starts receiving reads | … | … | … | … |

Note: each row can have **multiple plausible causes**. Conclusions must rest on observed measurements and your Elasticsearch version rather than applying one rigid answer to every machine.

**Key takeaway:** Elasticsearch requires a **balance** between JVM heap for query/indexing processing and RAM for the **filesystem cache** so Lucene reads segments efficiently. Cache misses turn data access into disk I/O, while ingestion, refreshes, and merges compete for storage resources. To optimize effectively, measure **heap + GC + cache/reclaim + I/O + application latency** together, then adjust data, queries, memory, or storage according to the confirmed bottleneck.
