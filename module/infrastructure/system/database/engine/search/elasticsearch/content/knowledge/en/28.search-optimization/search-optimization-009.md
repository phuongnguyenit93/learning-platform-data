# Optimizing Responses, HTTP Compression, and Data Transfer Time

An Elasticsearch query can execute quickly on the server side while users still wait a long time if the response carries too much data or travels over a high-latency link. Conversely, enabling HTTP compression can shrink JSON download time without speeding up query execution or fetching. Improving end-to-end response time requires measuring Elasticsearch processing time, payload size, compression cost, and network transfer time separately.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—along with shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Within the **Search Optimization** chapter, this lesson focuses on how Elasticsearch constructs REST responses, how to shrink returned payloads, how to enable HTTP compression, and how to pinpoint where latency arises.

## 1. Understanding Components of Response Time

User-observed time is the sum of several intervals:

1. The client prepares the request, acquires a connection, and performs DNS or TLS handshakes if needed.
2. The request traverses the network, proxies, or load balancers to an Elasticsearch node.
3. Elasticsearch coordinates the request across shards, executes the query, and collects results.
4. Elasticsearch runs the fetch phase, constructs document content, and serializes the JSON response.
5. The node may compress the response and transmit it over the network.
6. The client receives the bytes, decompresses, parses JSON, and hands results to the application.

This can be approximated as:

\[
T_{\text{end-to-end}} =
T_{\text{client/setup}} +
T_{\text{network/request}} +
T_{\text{server}} +
T_{\text{compression}} +
T_{\text{network/response}} +
T_{\text{client/parse}}
\]

Components can overlap in certain architectures, so this formula serves to classify causes rather than act as an exact additive equation for every system.

Elasticsearch returns the **`took`** field in search responses. This value represents request processing time on the Elasticsearch side in milliseconds. It does not capture the full time observed by the application: DNS lookup, connection setup, network transfer, and client JSON parsing are excluded from this metric.

For instance, if `took` is 35 ms while the application waits 420 ms to render results, investigate payload size, networking, proxies, connection reuse, and client processing. If `took` itself is 380 ms, first examine the query, shards, fetch phase, and cluster load. Both issues can also occur together.

When measuring performance, capture at least:

- `took` from the Elasticsearch response.
- Time from when the application sends the request to the first byte received (time to first byte, TTFB).
- Total client-side request duration.
- Transferred response size and uncompressed size if your measurement tool reports both.
- Returned document count, aggregation bucket count, and returned field count.
- p50, p95, and p99 percentiles under realistic load rather than relying solely on averages.

## 2. Reducing the Amount of Data Elasticsearch Returns

Shrinking payloads is often the first step because it simultaneously cuts fetch, serialization, compression, network transfer, and client parsing work. Tailor responses to the exact data the screen or task requires.

### Limiting Returned Hits

The **`size`** parameter sets the maximum number of hits returned. If a UI displays a page of 20 products, do not fetch thousands of documents only to slice the list in application code.

~~~json
GET products/_search
{
  "size": 20,
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
~~~

Choosing an appropriate `size` reduces documents processed in the fetch phase and shrinks JSON size. Pick page sizes based on user experience and cluster resource limits.

### Fetching Only Needed Fields From `_source`

By default, a search response returns the full `_source` of each hit. For documents with large fields—such as long descriptions, HTML content, change histories, or embedded payloads—returning all of `_source` inflates payload size dramatically.

Use an `includes` list to return only fields the application needs:

~~~json
GET products/_search
{
  "size": 20,
  "_source": [
    "name",
    "price",
    "thumbnailUrl"
  ],
  "query": {
    "term": {
      "status": "ACTIVE"
    }
  }
}
~~~

You can use an object configuration to combine `includes` and `excludes`:

~~~json
GET articles/_search
{
  "_source": {
    "includes": [
      "title",
      "author.name",
      "publishedAt"
    ],
    "excludes": [
      "body",
      "internalNotes"
    ]
  },
  "query": {
    "match": {
      "title": "distributed systems"
    }
  }
}
~~~

`_source` filtering shrinks the returned payload. It does not mean Elasticsearch avoids all document-reading work: the fetch phase must still read and extract the required fields. Measure on real mappings and workloads, especially when `_source` is large.

### Using `fields` or `docvalue_fields` for Appropriately Typed Data

When you only need a few scalar fields with suitable mappings, consider **`fields`** or **`docvalue_fields`**. Doc values are columnar data structures used by Elasticsearch for operations like sorting and aggregations; many types such as `keyword`, numeric types, and `date` enable doc values by default.

Example:

~~~json
GET orders/_search
{
  "size": 50,
  "_source": false,
  "docvalue_fields": [
    "orderDate",
    "totalAmount"
  ],
  "query": {
    "term": {
      "customerId": "C-1042"
    }
  }
}
~~~

Use this only when the fields support doc values and the returned value format fits the application. For complex objects or fields needing their original JSON structure, `_source` may be a better fit. Do not switch every query to `docvalue_fields` based solely on its name; compare fetch times and payload sizes on real data.

### Avoiding Exact Total Hit Counts When Unnecessary

By default, Elasticsearch can count matching hits up to a threshold. On queries with huge match sets, computing exact totals increases cost. If the UI only needs to know whether more results exist to paginate forward, consider:

~~~json
GET products/_search
{
  "size": 20,
  "track_total_hits": false,
  "query": {
    "match": {
      "name": "monitor"
    }
  }
}
~~~

If a total count is needed up to a cap, set `track_total_hits` to an integer threshold. When disabling or capping exact counting, the application must handle the fact that `total` may not reflect the exact count across the entire dataset.

### Trimming Auxiliary Hit and Aggregation Data

Features such as `highlight`, `inner_hits`, `explain`, and `script_fields` enlarge responses and add result-building work. Enable them only on screens that truly require them.

For aggregation-only queries, set **`size: 0`** to omit hit lists:

~~~json
GET sales/_search
{
  "size": 0,
  "query": {
    "range": {
      "createdAt": {
        "gte": "2026-01-01",
        "lt": "2027-01-01"
      }
    }
  },
  "aggs": {
    "sales_by_region": {
      "terms": {
        "field": "region.keyword",
        "size": 10
      }
    }
  }
}
~~~

Bound bucket counts to match requirements. Aggregations with many buckets, deep nesting, or many values can produce huge responses even when zero hits are returned.

## 3. Filtering Response Structure With `filter_path`

The **`filter_path`** parameter retains only selected branches of the JSON response. For example, an internal client needing only `took`, total hits, and a couple of hit fields:

~~~http
POST /products/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._source.name,hits.hits._source.price
Content-Type: application/json

{
  "size": 20,
  "_source": ["name", "price"],
  "track_total_hits": false,
  "query": {
    "term": {
      "status": "ACTIVE"
    }
  }
}
~~~

`filter_path` helps when the API returns response metadata that the client ignores. However, it primarily filters the serialized output JSON; it should not be viewed as a substitute for optimizing queries or limiting fetches. If Elasticsearch already searched and materialized large volumes of data before filtering output, the main processing cost remains. Pair `filter_path` with `size`, `_source` filtering, and bounded aggregations.

## 4. Enabling HTTP Compression for the REST API

JSON commonly contains repeating field names, braces, and string values. GZIP compresses this kind of payload effectively, cutting bytes sent over the wire. In return, Elasticsearch spends CPU compressing and the client spends CPU decompressing.

In Elasticsearch node configuration, HTTP compression can be configured as:

~~~yaml
http.compression: true
http.compression_level: 3
~~~

**`http.compression`** enables HTTP compression. **`http.compression_level`** tunes the compression level; higher levels typically shrink payloads further while consuming more CPU. Default values and valid ranges may depend on Elasticsearch version, so check documentation for your deployed version before changing them. This is an HTTP-layer node setting; apply changes using your environment's node configuration and restart workflow.

Clients must advertise support for compressed responses via the **`Accept-Encoding`** header. When negotiated successfully, responses include **`Content-Encoding: gzip`**. Common HTTP clients automatically decompress responses when compression support is enabled.

Example using `curl` to request compressed content and automatically decompress when reading the response:

~~~bash
curl --compressed -sS -D - \
  -H 'Content-Type: application/json' \
  -X POST 'https://es.example.com:9200/products/_search' \
  -d '{
    "size": 20,
    "_source": ["name", "price"],
    "track_total_hits": false,
    "query": {
      "term": {
        "status": "ACTIVE"
      }
    }
  }' \
  -w '\nTTFB=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n'
~~~

`--compressed` tells `curl` to send an appropriate `Accept-Encoding` header and decompress the body; `-D -` prints headers so you can inspect `Content-Encoding`. When benchmarking, run the identical request with and without `--compressed` under matching conditions. Do not treat `size_download` alone as wire bytes when the client auto-decompresses; cross-check network or proxy metrics to confirm actual bytes transferred. Also record elapsed times and node CPU utilization.

HTTP compression helps most when responses are large and contain repetitive text. For tiny responses, already-compressed payloads, or CPU-saturated workloads, compression CPU overhead can outweigh bandwidth savings. Therefore, measure p95/p99 and CPU under load rather than comparing the compression ratio of a single response.

HTTP compression applies to REST traffic over HTTP. It is neither index storage compression nor transport-layer compression between Elasticsearch nodes.

## 5. Reducing Data Transfer Latency on the Client and Network

Even with small payloads, requests can take a long time if they repeatedly establish new connections or traverse high-latency links.

**Reuse HTTP connections.** Use HTTP keep-alive and your Elasticsearch client's connection pool to reuse connections. Opening fresh TCP and TLS connections per query adds handshake latency and socket churn. Size the pool to match application concurrency and configure sensible timeouts.

**Place the application close to the cluster.** If the application runs in a different geographic region from Elasticsearch, network RTT can dominate response time. Prefer private networking or stable network paths supported by your deployment architecture. Measure hops to load balancers and nodes separately to catch slow proxies or gateways.

**Limit chains of small sequential requests.** If an application issues multiple independent queries, round trips accumulate latency. Where appropriate, the multi-search API can batch multiple queries into one HTTP call. Batching cuts network round trips without eliminating total search work; cap batch sizes to avoid huge payloads or sudden load spikes.

**Paginate with discipline.** Do not fetch massive hit counts in one response merely for scrolling through many pages. For deep pagination, use `search_after` with Point in Time (PIT) when a consistent snapshot view is needed. This avoids large `from` offsets and eliminates giant transfers while keeping individual pages moderately sized.

**Inspect proxies and load balancers.** Intermediaries may enforce response size caps, alter headers, terminate TLS, or add buffering delays. Compare measurements hitting an authorized direct endpoint against measurements along the application's live path. Only alter network paths in accordance with system architecture and security policy.

## 6. Measuring and Diagnosing Layer by Layer

Use the exact same query and dataset conditions when comparing before and after optimizations. Avoid changing the query, page size, compression config, and client location simultaneously, as you will not know which change produced the improvement.

Start by capturing `took` alongside client timings:

~~~bash
curl -sS -D - \
  -H 'Content-Type: application/json' \
  -X POST 'https://es.example.com:9200/products/_search?filter_path=took,hits.total,hits.hits._id' \
  -d '{"size":20,"track_total_hits":false,"query":{"term":{"status":"ACTIVE"}}}' \
  -w '\nTTFB=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n'
~~~

Then repeat with `--compressed` using the identical request. Record response headers, especially `Content-Encoding`. Application instrumentation should also break down connection acquisition, TLS handshake, body download, decompression, and JSON parsing if deeper analysis is needed.

The following table helps isolate causes:

| Observed Signal | Possible Cause | Where to Check |
|---|---|---|
| High `took`, small payload | Slow query, shard, aggregation, or fetch | Profile query if needed; inspect shards and workload |
| Low `took`, high total client time | Network, TLS, proxy, body download, or JSON parsing | Measure TTFB, download time, connections, and client parsing |
| Low `took`, large payload | Overly broad `size`, `_source`, `fields`, `highlight`, or aggregations | Reduce returned fields, hits, and buckets |
| Enabling gzip cuts bytes yet raises p95 | Compression/decompression cost or saturated CPU | Compare node and client CPU; test a lower compression level |
| First request slow, subsequent ones fast | DNS, TCP/TLS handshake, or cache initialization | Check connection pooling and keep-alive |
| Slow only through gateway | Buffering, TLS termination, or intermediary limits | Measure each hop along the request path |

When using the Profile API to analyze queries, remember profiling adds overhead and does not reflect normal latency accurately. Enable it only for targeted investigations, then re-measure using normal requests.

## 7. Practical Optimization Workflow

Apply this workflow to a slow search endpoint:

1. **Establish a baseline:** record the query, response size, `took`, TTFB, total duration, and p95/p99 under representative load.
2. **Inspect the payload:** determine which hits, `_source` fields, highlights, `inner_hits`, or aggregations occupy the bulk of the data.
3. **Trim the response:** tune `size`, select `_source` fields, disable exact total hit counting when unneeded, and cap buckets.
4. **Review pagination:** replace large-hit fetches with small pages; use `search_after` and PIT for deep pagination.
5. **Enable and measure HTTP compression:** confirm `Accept-Encoding` and `Content-Encoding`, and compare transferred bytes, latency, and CPU.
6. **Check the network path:** verify connection reuse, client placement, TLS, proxies, and load balancers.
7. **Re-benchmark:** hold data and load constant, comparing p50/p95/p99, `took`, transferred bytes, and CPU. Keep changes only when they meaningfully improve end-to-end behavior without degrading other metrics.

A change is beneficial only if it improves end-to-end user experience under realistic load. For example, gzip may shrink wire bytes substantially, yet worsen p99 if node CPU is already near saturation. Likewise, shrinking `size` reduces per-response payload but may force the UI to make more page calls. Evaluate both application behavior and cluster load together.

## 8. Common Mistakes

- **Judging API speed solely by `took`:** `took` excludes network transfer and client-side processing.
- **Setting the highest compression level right away:** better compression ratios often trade off higher CPU and latency.
- **Returning full `_source` for every screen:** many endpoints only need a handful of short fields.
- **Using `filter_path` instead of optimizing queries:** trimming output JSON does not eliminate search and fetch work already executed.
- **Disabling `track_total_hits` while still showing exact totals:** UI displays and API contracts must accurately reflect total count precision.
- **Opening a new connection per request:** repeated handshakes increase latency and system overhead.
- **Benchmarking with a single isolated request:** one run fails to capture caches, concurrency, or operational p95/p99.
- **Leaving profiling enabled continuously:** profiling is useful for diagnosis, but adds continuous overhead.

## 9. Pre-Production Checklist

- [ ] Responses return only required hits, fields, and buckets.
- [ ] Aggregation-only endpoints use `size: 0`.
- [ ] `track_total_hits` matches UI precision requirements.
- [ ] Deep pagination uses appropriate strategies such as `search_after` and PIT.
- [ ] Clients reuse HTTP connections and enforce explicit timeouts.
- [ ] HTTP compression is verified via the `Content-Encoding` header.
- [ ] Compression levels are evaluated alongside CPU, transferred bytes, and p95/p99.
- [ ] `took`, TTFB, and total client time are measured separately.
- [ ] Benchmarks use identical requests, datasets, and representative load levels.
- [ ] Logs and metrics do not leak document contents or sensitive data.

Combining lean responses, measured HTTP compression, and reused network connections can significantly cut user-perceived wait times. Final gains depend on payload size, query characteristics, node CPU headroom, network quality, and how clients consume responses; validate every adjustment with metrics on both Elasticsearch and the application side.