# Xác minh dữ liệu, truy vấn, bảo mật và hiệu năng sau nâng cấp

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học thuộc chương **Nâng cấp và di chuyển**, tập trung vào giai đoạn nghiệm thu sau khi nâng cấp Elasticsearch hoặc chuyển dữ liệu sang cluster mới: xác nhận cluster ổn định, dữ liệu còn đầy đủ, mapping và alias đúng, truy vấn giữ ngữ nghĩa, ứng dụng có đúng quyền truy cập và hiệu năng đáp ứng mục tiêu.

Một cluster khởi động thành công chưa có nghĩa là quá trình nâng cấp đã hoàn tất. Node có thể đã chạy phiên bản mới nhưng shard vẫn đang recovery; index có thể tồn tại nhưng mapping hoặc alias đã thay đổi; truy vấn vẫn trả HTTP 200 nhưng có shard thất bại hoặc timeout; người dùng quản trị truy cập được nhưng service account của ứng dụng lại thiếu quyền. Vì vậy, cần một bộ kiểm tra có thể lặp lại và có bằng chứng trước khi mở toàn bộ traffic.

## 1. Mục tiêu của xác minh sau nâng cấp

Xác minh sau nâng cấp trả lời sáu câu hỏi:

1. **Cluster:** mọi node đã chạy đúng phiên bản mục tiêu, cluster ổn định và shard đã phân bổ đầy đủ chưa?
2. **Data:** document, mapping, settings, template, alias, data stream và dữ liệu nghiệp vụ có còn đúng không?
3. **Search:** truy vấn cũ có còn chạy, trả đúng tập kết quả, thứ tự, aggregation và relevance không?
4. **Security:** ứng dụng, người dùng, API key, TLS và quyền index/cluster có hoạt động đúng không?
5. **Performance:** indexing throughput, search latency, error rate và tài nguyên có nằm trong ngưỡng chấp nhận không?
6. **Operations:** snapshot, ILM, SLM, ingest pipeline, transform, alert, dashboard và các tích hợp downstream có tiếp tục hoạt động không?

Kết quả nên được ghi thành một bộ acceptance evidence có timestamp, phiên bản, môi trường, lệnh kiểm tra, kết quả mong đợi và kết quả thực tế. Không đánh giá chỉ dựa trên một ảnh chụp cluster health.

## 2. Phân biệt nâng cấp và di chuyển dữ liệu

Hai loại thay đổi có điểm kiểm tra khác nhau:

| Trường hợp | Thay đổi chính | Trọng tâm xác minh |
|---|---|---|
| In-place/rolling upgrade | Phiên bản Elasticsearch thay đổi, dữ liệu index tiếp tục được sử dụng | Node version, shard recovery, archived/deprecated settings, API compatibility, query behavior |
| Reindex sang index mới | Mapping, analyzer, settings hoặc cấu trúc document có thể thay đổi | Document count, field conversion, missing values, alias cutover, replay/catch-up |
| Migration sang cluster mới | Endpoint, security, topology, repository, clients và dữ liệu đều có thể thay đổi | Data parity, access, TLS, routing, integrations, performance và cutover |
| Thay đổi data stream/index lifecycle | Backing index, template, retention và rollover có thể thay đổi | Template resolution, write index, ILM/retention, timestamp và search coverage |

Với migration, không giả định số document ở nguồn và đích luôn bằng nhau. Một projection có thể lọc hàng, gộp nhiều bảng hoặc chuyển đổi document. Hãy xác định trước quy tắc chuyển đổi và tiêu chí đối soát cho từng loại dữ liệu.

## 3. Xây dựng baseline trước khi nâng cấp

Để biết sau nâng cấp có regression hay không, cần lưu baseline từ cluster cũ hoặc môi trường staging tương đương:

- Phiên bản Elasticsearch, Kibana, plugin và ingest components.
- Cluster health, số node, node roles, số primary/replica shard và trạng thái recovery.
- Danh sách index/data stream/alias, document count, deleted docs và store size.
- Mapping, index settings, component/index templates, ingest pipelines và alias metadata.
- ILM/SLM policies, trạng thái index lifecycle, transform và machine learning jobs nếu dùng.
- Bộ truy vấn đại diện, top document IDs, aggregation values và thời gian phản hồi.
- Indexing throughput, search throughput, p50/p95/p99 latency, error rate.
- CPU, heap, GC, disk I/O, thread-pool queue/rejections, indexing pressure và circuit breaker.
- Các luồng đăng nhập, quyền service account, API key, TLS và tích hợp bên ngoài.

Lưu baseline ở định dạng có thể so sánh, ví dụ JSON API responses đã chuẩn hóa, CSV metrics và bộ golden query results. Loại bỏ các giá trị biến động như timestamp, node ID, UUID hoặc counter tích lũy khi so sánh cấu trúc; giữ chúng ở bộ telemetry riêng nếu cần điều tra.

### 3.1. Dùng cùng điều kiện khi so sánh

Một so sánh có ý nghĩa phải giữ các yếu tố càng giống nhau càng tốt:

- Cùng tập dữ liệu hoặc cùng snapshot/source watermark.
- Cùng workload và tỷ lệ đọc/ghi.
- Cùng số lượng shard, replica và cấu hình tài nguyên nếu đang đo tác động phiên bản.
- Cùng concurrency, thời gian warm-up và thời lượng đo.
- Cùng cache state khi so sánh cold-start hoặc warm-cache.
- Cùng vị trí client và mạng khi đo end-to-end latency.

Nếu vừa nâng cấp phiên bản, đổi mapping, tăng shard và thay đổi hardware cùng lúc, kết quả không chỉ ra được nguyên nhân regression. Tách các biến đổi thành từng giai đoạn nếu có thể.

## 4. Xác minh phiên bản và trạng thái node

Bắt đầu bằng endpoint root:

~~~http
GET /
~~~

Response cung cấp tên cluster, tên node, version và build information. Tiếp theo, xem toàn bộ node:

~~~http
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version,uptime
~~~

Kiểm tra:

- Tất cả node Elasticsearch đã chạy phiên bản mục tiêu.
- Không còn node cũ sau khi rolling upgrade kết thúc.
- Node có đúng role và thuộc đúng topology dự kiến.
- Master-eligible node có quorum và cluster có master ổn định.
- Không có node liên tục rời/join hoặc restart.
- Plugin trên từng node tương thích với phiên bản Elasticsearch đang chạy.

Cluster có thể tạm thời chạy mixed-version trong quá trình rolling upgrade. Sau khi hoàn tất, không để cluster ở trạng thái mixed-version kéo dài.

### 4.1. Kiểm tra plugin

~~~http
GET /_cat/plugins?v=true
~~~

Đối chiếu tên plugin, phiên bản plugin và node cài đặt với inventory trước nâng cấp. Plugin thiếu hoặc sai phiên bản có thể khiến node không khởi động, API không tồn tại hoặc ingest/search behavior thay đổi.

Không kết luận plugin hoạt động chỉ vì node đã join cluster. Gọi thử API hoặc pipeline thực tế có sử dụng plugin đó.

## 5. Xác minh cluster health và shard allocation

Cluster health có ba trạng thái:

| Trạng thái | Ý nghĩa | Đánh giá |
|---|---|---|
| green | Tất cả primary và replica shard được phân bổ | Trạng thái mục tiêu thông thường |
| yellow | Primary đã phân bổ, một hoặc nhiều replica chưa phân bổ | Dữ liệu primary vẫn hoạt động nhưng redundancy bị giảm |
| red | Một hoặc nhiều primary shard chưa phân bổ | Có nguy cơ không truy cập được một phần dữ liệu |

Kiểm tra cluster:

~~~http
GET /_cluster/health?wait_for_status=green&timeout=5m
~~~

Nếu topology một node không thể đặt replica cùng node với primary, cluster có thể giữ trạng thái yellow theo thiết kế. Trong trường hợp đó, tiêu chí nghiệm thu phải dựa trên topology và số replica mong muốn; không tự động coi mọi yellow là lỗi hoặc bỏ qua yellow mà không giải thích.

Kiểm tra shard chi tiết:

~~~http
GET /_cat/shards?v=true&h=index,shard,prirep,state,unassigned.reason,node
~~~

Các điểm cần xác nhận:

- Số primary/replica đúng với cấu hình.
- Không còn shard UNASSIGNED ngoài các trường hợp đã được chấp thuận.
- Không có shard INITIALIZING hoặc RELOCATING kéo dài bất thường.
- Không có primary shard mất dữ liệu.
- Allocation không bị chặn bởi disk watermark, awareness, tier preference hoặc filter ngoài dự kiến.

Nếu shard chưa phân bổ, yêu cầu Elasticsearch giải thích:

~~~http
POST /_cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
~~~

Không dùng reroute thủ công chỉ để làm health chuyển sang green. Đọc nguyên nhân allocation trước, sau đó sửa điều kiện tài nguyên/topology hoặc cấu hình đúng.

### 5.1. Kiểm tra recovery và pending tasks

~~~http
GET /_cat/recovery?v=true&expand_wildcards=all&active_only=true
~~~

~~~http
GET /_cluster/pending_tasks
~~~

Recovery có thể tạo tải I/O và CPU đáng kể. Trước khi tăng traffic, xác nhận recovery hoàn tất hoặc đã ở mức ổn định được chấp thuận. Nếu pending cluster tasks tăng liên tục, tìm nguyên nhân thay vì chỉ chờ.

CAT APIs được thiết kế chủ yếu để người vận hành đọc trên terminal hoặc Kibana Console. Với monitoring/application tự động, ưu tiên các Stats APIs có cấu trúc ổn định hơn.

## 6. Xác minh index, data stream và document count

Liệt kê index và backing index:

~~~http
GET /_cat/indices?v=true&expand_wildcards=all
~~~

CAT indices hiển thị số shard, document count, deleted document count và store size. Các số liệu document của CAT lấy từ Lucene và có thể bao gồm nested documents ẩn; để đếm document theo ngữ nghĩa Elasticsearch, dùng Count API.

Ví dụ:

~~~http
POST /orders-read/_count
{
  "query": {
    "match_all": {}
  }
}
~~~

Đối chiếu:

- Tên index/data stream có đủ và đúng pattern.
- Index cần phục vụ search đang open.
- Document count khớp với source projection sau khi CDC/reindex bắt kịp watermark.
- Deleted document count và store size không có biến động bất thường.
- Không có index ngoài dự kiến được tạo do auto-create hoặc template pattern quá rộng.
- Không thiếu backing index lịch sử của data stream.

### 6.1. Vì sao document count có thể không bằng số hàng nguồn?

Một document có thể đại diện cho nhiều hàng; một hàng có thể bị loại bởi filter; một entity có thể được lưu dưới dạng nested documents; hoặc index có thể chứa dữ liệu lịch sử và dữ liệu hiện tại cùng lúc.

Hãy xác định hàm ánh xạ:

~~~text
source rows
  -> filter / join / transform
  -> projection documents
  -> Elasticsearch index
~~~

So sánh nguồn và đích sau khi cùng đạt một checkpoint. Nếu nguồn vẫn đang ghi dữ liệu, cần dùng watermark/LSN/CDC offset để biết hai bên đang được so sánh ở cùng thời điểm logic.

### 6.2. Đối soát theo phân vùng nghiệp vụ

Không chỉ so tổng count. Chia dữ liệu theo tenant, ngày, trạng thái, loại entity hoặc partition nguồn:

| Nhóm | Source count | Target count | Chênh lệch | Kết quả |
|---|---:|---:|---:|---|
| Orders tháng hiện tại | 125,000 | 125,000 | 0 | PASS |
| Orders tháng trước | 980,000 | 979,998 | -2 | Điều tra |
| Cancelled orders | 31,200 | 31,200 | 0 | PASS |

Số liệu trên chỉ minh họa. Với nhóm có chênh lệch, kiểm tra document ID, điều kiện filter, dead-letter queue, mapping reject và event chưa được replay.

### 6.3. Kiểm tra mẫu document

Chọn mẫu ID có tính đại diện:

- Document mới, cũ và document vừa được cập nhật.
- Document có field null/missing.
- Document có array, nested object hoặc field đa ngôn ngữ.
- Document có timestamp ở biên timezone/ngày.
- Document có giá trị lớn, ký tự Unicode hoặc chuỗi đặc biệt.

Đọc trực tiếp:

~~~http
GET /orders-read/_doc/O-1001
~~~

So sánh các field quan trọng với nguồn sau khi áp dụng cùng quy tắc transform. Có thể chuẩn hóa JSON và tính hash ở tầng ứng dụng để so sánh nhiều document, nhưng phải bỏ các field được sinh riêng ở đích như ingest timestamp hoặc metadata không thuộc dữ liệu nghiệp vụ.

## 7. Xác minh mapping và index settings

Lấy mapping:

~~~http
GET /orders-read/_mapping
~~~

Lấy settings, bao gồm default nếu cần:

~~~http
GET /orders-read/_settings?include_defaults=true
~~~

Kiểm tra những field có ảnh hưởng đến query và sort:

- Kiểu keyword, text, numeric, date, boolean, object hoặc nested.
- Multi-fields như name và name.keyword.
- Analyzer, search analyzer và normalizer.
- Date format và timezone assumptions.
- index, doc_values, ignore_above, null_value.
- Dynamic mapping và dynamic templates.
- _source, routing và các giới hạn field.
- Number of primary shards, replica count và allocation preference.

Nếu migration có thay đổi mapping, so sánh theo hợp đồng dữ liệu thay vì so từng dòng JSON một cách máy móc. Một field mới có thể là thay đổi được chấp nhận; đổi text thành keyword hoặc object thành nested có thể làm thay đổi kết quả truy vấn.

### 7.1. Mapping không đúng không thể luôn sửa tại chỗ

Elasticsearch cho phép thêm field và cập nhật một số mapping parameter được hỗ trợ. Không thể tùy ý đổi kiểu field đã được lập chỉ mục, chẳng hạn text thành keyword hoặc long thành date.

Nếu kiểu field sai:

1. Tạo index mới với mapping đúng.
2. Reindex hoặc rebuild dữ liệu.
3. Đối soát count và sample documents.
4. Chạy golden queries.
5. Chuyển alias theo cutover plan.

Không cố sửa bằng cách cập nhật mapping trực tiếp nếu Elasticsearch không hỗ trợ thay đổi đó.

## 8. Xác minh index template, component template và alias

Nâng cấp hoặc migration có thể làm thay đổi cách template được hợp nhất, nhất là khi nhiều template cùng match một pattern.

~~~http
GET /_index_template
~~~

~~~http
GET /_component_template
~~~

~~~http
GET /_alias
~~~

Kiểm tra:

- Index pattern có match đúng tập index.
- Template priority không bị template khác ghi đè ngoài ý muốn.
- Component template merge đúng thứ tự.
- Mapping/settings/alias được kế thừa đúng.
- Alias read và write trỏ đúng index.
- is_write_index, filter, routing và hidden flag đúng.
- Data stream template có timestamp field và data stream declaration phù hợp.

### 8.1. Simulate template trước khi tạo index mới

Có thể mô phỏng cấu hình được áp dụng:

~~~http
POST /_index_template/_simulate
{
  "index_patterns": ["orders-v2-*"],
  "composed_of": ["orders-settings", "orders-mappings"],
  "priority": 300
}
~~~

Simulation trả về settings, mappings, aliases được hợp nhất và các template overlap. Đây là dry-run, không ghi template vào cluster.

### 8.2. Kiểm tra alias cutover

Nếu migration dùng index versioned như orders-v1 và orders-v2, alias đọc/ghi phải chuyển theo kế hoạch:

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-v1",
        "alias": "orders-read"
      }
    },
    {
      "add": {
        "index": "orders-v2",
        "alias": "orders-read"
      }
    },
    {
      "remove": {
        "index": "orders-v1",
        "alias": "orders-write"
      }
    },
    {
      "add": {
        "index": "orders-v2",
        "alias": "orders-write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Đây là ví dụ cutover khi hệ thống đã sẵn sàng chuyển toàn bộ traffic. Trong production, cần dừng hoặc đồng bộ write path, catch-up CDC và kiểm tra kết quả trước khi chuyển alias. Không chạy ví dụ này như một lệnh tùy tiện trên index thật.

## 9. Xác minh ingest pipeline và lifecycle

Pipeline có thể còn tồn tại nhưng processor, script hoặc field mapping đã thay đổi hành vi sau nâng cấp.

~~~http
GET /_ingest/pipeline
~~~

Kiểm tra pipeline quan trọng:

- Pipeline ID được tham chiếu trong index settings/template.
- Processor order và on_failure còn đúng.
- Script processor chạy được với runtime mới.
- Timestamp, timezone, rename/remove/set và grok pattern cho kết quả đúng.
- Final pipeline và default pipeline được áp dụng như dự kiến.

Có thể simulate document qua pipeline:

~~~http
POST /_ingest/pipeline/orders-normalize/_simulate
{
  "docs": [
    {
      "_source": {
        "order_id": "O-1001",
        "created_at": "2026-11-29T10:15:00Z",
        "status": "paid"
      }
    }
  ]
}
~~~

Đối chiếu output với golden input/output trước nâng cấp. Simulation xác minh logic processor trên dữ liệu mẫu; vẫn cần một lần indexing thực tế để kiểm tra pipeline gắn với index/template có được gọi đúng hay không.

### 9.1. Index Lifecycle Management

~~~http
GET /_ilm/status
~~~

~~~http
GET /orders-*/_ilm/explain
~~~

Kiểm tra index có ở đúng lifecycle phase, rollover alias/data stream đúng, policy không bị lỗi và action không bị treo. Chú ý index mới có thể tạo ra với policy sai nếu template overlap.

### 9.2. Snapshot Lifecycle Management

~~~http
GET /_slm/status
~~~

~~~http
GET /_slm/policy
~~~

Xác minh lịch snapshot được kích hoạt, lần chạy gần nhất thành công, repository sẵn sàng và retention không xóa snapshot cần giữ.

### 9.3. Transform và machine learning jobs

Nếu sử dụng transforms hoặc ML:

~~~http
GET /_transform/*/_stats
~~~

Kiểm tra transform không bị stopped/failed, checkpoint tiếp tục tiến lên và destination index có dữ liệu mới. Với ML jobs, kiểm tra trạng thái job/datafeed, model hoặc inference endpoint và các quy trình đã tạm dừng trong upgrade.

## 10. Kiểm tra deprecation và archived settings sau nâng cấp

Upgrade Assistant là công cụ chuẩn bị cho major upgrade; nó tổng hợp thông tin từ deprecation APIs/logs và các nguồn liên quan. Sau nâng cấp, tiếp tục xem các cảnh báo deprecation và cấu hình đã bị archive:

~~~http
GET /_migration/deprecations
~~~

~~~http
GET /_migration/deprecations/orders-*
~~~

Các cảnh báo có thể chỉ ra cluster/index settings, API hoặc hành vi cần thay thế trong phiên bản tương lai. Phân loại:

- Cảnh báo đã được xử lý trước upgrade.
- Cảnh báo mới xuất hiện do traffic thực tế sau upgrade.
- Cảnh báo không còn ảnh hưởng nhưng cần ghi nhận.
- Lỗi cấu hình/template có thể làm index hoặc rollover tiếp theo thất bại.

Không bỏ qua cảnh báo chỉ vì cluster đang green. Cluster health không kiểm tra việc ứng dụng có còn sử dụng API hoặc setting sắp bị loại bỏ hay không.

## 11. Xác minh query syntax và mapping semantics

Một query có thể parse thành công nhưng trả kết quả sai do mapping hoặc analyzer thay đổi.

Trước tiên, validate query:

~~~http
POST /orders-read/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
~~~

Validate Query API giúp kiểm tra query có hợp lệ trên index/shard và cung cấp explanation. Nó không chứng minh query trả đúng dữ liệu nghiệp vụ. Cần chạy search thật với fixture đã biết kết quả.

### 11.1. Golden query suite

Tạo danh sách query đại diện cho mọi loại truy vấn quan trọng:

| Nhóm | Ví dụ cần kiểm tra |
|---|---|
| Exact match | term trên keyword, ID, status |
| Full-text | match, analyzer, synonym và language fields |
| Range | Numeric/date range, biên inclusive/exclusive |
| Bool | must, filter, should, must_not |
| Nested | Nested object, inner hits và nested aggregation |
| Sort | Numeric/date/keyword sort, missing values và tie-break |
| Aggregation | Terms, date histogram, metric, cardinality |
| Pagination | from/size, search_after, PIT nếu sử dụng |
| Suggestion | Completion, phrase/prefix suggest nếu ứng dụng có |
| Vector/hybrid | kNN, filter, rerank và hybrid score nếu ứng dụng có |

Mỗi test nên ghi query, index/alias, user role, dữ liệu fixture, kết quả mong đợi và tiêu chí chấp nhận.

### 11.2. Kiểm tra search response

Ví dụ một search cần kết quả đầy đủ:

~~~http
GET /orders-read/_search?allow_partial_search_results=false
{
  "track_total_hits": true,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "order_id": "asc"
    }
  ],
  "size": 20
}
~~~

Trong ví dụ, order_id cần là field có thể sort, chẳng hạn keyword hoặc numeric có doc values. Không sort trực tiếp trên text field thông thường.

Đọc các trường:

- timed_out phải là false nếu test yêu cầu kết quả đầy đủ.
- _shards.failed phải bằng 0.
- hits.total.relation nên là eq khi yêu cầu count chính xác và track_total_hits được bật.
- hits.total.value khớp tiêu chí test.
- Top IDs và thứ tự khớp golden result.
- Aggregation buckets và metric khớp expected values.

HTTP 200 không tự chứng minh mọi shard đã trả kết quả. Search có thể trả partial results nếu timeout hoặc shard lỗi; kiểm tra metadata của response.

### 11.3. Kiểm tra relevance, không so sánh score tuyệt đối

Sau nâng cấp, điểm _score có thể thay đổi do segment, shard distribution, Lucene hoặc implementation thay đổi. Không yêu cầu mọi score phải bằng tuyệt đối nếu không có hợp đồng nghiệp vụ như vậy.

Nên đánh giá:

- Top-k document IDs có còn phù hợp?
- Thứ tự kết quả có làm thay đổi trải nghiệm tìm kiếm?
- Precision@k, Recall@k hoặc NDCG@k có giữ ngưỡng?
- Query có bỏ sót nhóm dữ liệu/ngôn ngữ quan trọng?
- Synonym, analyzer và boosting có còn hiệu lực?

Nếu ứng dụng có relevance benchmark, chạy cùng bộ query và relevance judgments trước/sau nâng cấp. Một thay đổi score nhỏ có thể chấp nhận nếu chất lượng thứ hạng không giảm; một thay đổi top results lớn cần điều tra.

## 12. Xác minh aggregation và total hits

Aggregation có thể thay đổi kết quả nếu mapping, field cardinality hoặc shard topology thay đổi.

Với mỗi aggregation quan trọng:

- So sánh bucket keys và bucket ordering.
- So sánh doc_count và metric values.
- Kiểm tra missing/null values.
- Kiểm tra terms aggregation có bucket bị loại do shard size hoặc sum_other_doc_count.
- Kiểm tra cardinality là approximate hay exact theo yêu cầu.
- Kiểm tra date histogram timezone, calendar interval và fixed interval.

Không coi hits.total và aggregation doc_count là cùng một đại lượng. Một aggregation có thể chạy trên tập document đã qua filter hoặc nested scope riêng.

## 13. Xác minh ứng dụng và client compatibility

Nâng cấp Elasticsearch có thể yêu cầu nâng Java API Client, Spring Data Elasticsearch, Logstash, Beats, Elastic Agent, APM, connector và plugin.

Kiểm tra inventory:

| Thành phần | Kiểm tra |
|---|---|
| Java API Client | Phiên bản hỗ trợ server target, request/response serialize đúng |
| Spring Data Elasticsearch | Release train tương thích với Spring Boot và server |
| Logstash/Beats/Elastic Agent | Output/input plugin tương thích, pipeline chạy được |
| Kafka connectors | Sink/source connector hỗ trợ version và security mode |
| Elasticsearch plugins | Plugin version khớp Elasticsearch node |
| Kibana | Version tương thích với Elasticsearch và saved objects |
| APM/ML/Transforms | Job, ingest và inference path hoạt động |
| Custom scripts/tools | Không gọi API đã bị loại hoặc đổi semantics |

Chạy smoke test từ chính runtime của ứng dụng. Một lệnh curl thành công từ máy quản trị không chứng minh container, pod hoặc service account production có thể kết nối.

### 13.1. Kiểm tra application smoke tests

Ít nhất cần thử:

1. Health check và cluster info.
2. Index một document test vào index riêng.
3. Get document theo ID.
4. Search document qua read alias.
5. Update document và kiểm tra kết quả.
6. Delete document test.
7. Bulk request có nhiều item.
8. Ingest pipeline và mapping conversion.
9. Retry khi gặp 429/timeout theo policy.
10. Đóng/mở connection pool và kiểm tra reconnect.

Không dùng dữ liệu production để thử create/update/delete nếu chưa có test fixture và index cách ly.

## 14. Xác minh authentication và security context

Gọi API authenticate bằng chính credential của ứng dụng:

~~~http
GET /_security/_authenticate
~~~

Kiểm tra username/service account/API key owner, realm và roles trả về đúng kỳ vọng. Không chỉ kiểm tra tài khoản superuser.

Kiểm tra quyền của user hiện tại:

~~~http
POST /_security/user/_has_privileges
{
  "cluster": [
    "monitor"
  ],
  "index": [
    {
      "names": ["orders-read"],
      "privileges": ["read", "view_index_metadata"]
    },
    {
      "names": ["orders-write"],
      "privileges": ["write", "create_doc"]
    }
  ]
}
~~~

Quyền cụ thể phụ thuộc API mà ứng dụng gọi. Một service chỉ search không nên được cấp manage hoặc all chỉ để vượt qua lỗi permission. Kiểm tra quyền theo từng persona: search service, ingestion service, operator, backup service và migration job.

### 14.1. Kiểm tra positive và negative authorization

Với mỗi role:

- Hành động được phép phải thành công.
- Hành động bị cấm phải trả 403.
- Credential không hợp lệ phải bị từ chối.
- Tenant không thuộc phạm vi phải không đọc được.
- Search alias và backing index không vô tình mở rộng phạm vi dữ liệu.

Test cả alias, wildcard, data stream và system indices nếu ứng dụng có quyền truy cập các đối tượng đó. Đặc biệt kiểm tra role mapping và API key sau khi chuyển cluster.

## 15. Xác minh TLS, certificate và kết nối

Elasticsearch có thể hoạt động nhưng một số client vẫn thất bại vì truststore, hostname, certificate chain hoặc mTLS.

Có thể xem certificate được Elasticsearch quản lý:

~~~http
GET /_ssl/certificates
~~~

Đối chiếu:

- Certificate còn hiệu lực, đúng hostname/SAN và có CA chain được client tin cậy.
- HTTP TLS và transport TLS đúng cấu hình.
- Client dùng truststore/CA mới nếu certificate đã rotate.
- Node-to-node transport không bị mất mutual TLS.
- Proxy/load balancer giữ đúng SNI và hostname.
- API key/basic auth được truyền qua TLS.

Không đặt ssl.verification_mode: none để làm cho smoke test vượt qua. Cấu hình đó vô hiệu hóa xác minh certificate và che giấu lỗi trust/hostname cần sửa.

/_ssl/certificates không hiển thị mọi certificate lấy từ default SSL context của JRE. Vì vậy, vẫn cần kiểm tra handshake từ đúng runtime của client.

## 16. Xác minh API key, user và role sau migration

API key và user có thể được lưu trong security index hoặc được cấp từ hệ thống quản lý danh tính khác. Khi chuyển cluster:

- Kiểm tra API key còn hiệu lực và được cấp lại nếu cần.
- Không giả định ID/secret API key cũ có thể dùng ở cluster mới.
- Kiểm tra expiration và rotation policy.
- Xác minh role descriptor, index privileges, application privileges và run-as.
- Xác minh service account token hoặc realm mapping.
- Thu hồi credential tạm dùng cho migration khi công việc hoàn tất.

Tách credential vận hành nâng cấp khỏi credential runtime. Sau cutover, ứng dụng chỉ giữ quyền cần thiết cho luồng công việc của nó.

## 17. Xác minh snapshot repository và khả năng restore

Một snapshot đã tạo thành công trước upgrade chưa chứng minh repository tiếp tục hoạt động sau upgrade. Kiểm tra repository:

~~~http
GET /_snapshot
~~~

~~~http
POST /_snapshot/my_backup/_verify
~~~

Repository analysis có thể được dùng để kiểm tra khả năng đọc/ghi và tính nhất quán của repository trong môi trường hỗ trợ:

~~~http
POST /_snapshot/my_backup/_analyze
~~~

Repository analysis ghi và đọc lại dữ liệu thử nghiệm với nhiều node. Chỉ chạy sau khi rolling upgrade đã hoàn tất và mọi node ở phiên bản mục tiêu. Nó có thể tiêu thụ đáng kể network bandwidth, storage và I/O; chỉ chạy trong cửa sổ được phê duyệt, bắt đầu bằng tham số mặc định và tăng tải có kiểm soát. Kết quả thành công không bảo đảm repository không bao giờ hỏng, và response format của API có thể thay đổi theo phiên bản.

### 17.1. Tạo snapshot kiểm chứng

~~~http
PUT /_snapshot/my_backup/post-upgrade-smoke-2026-11-29?wait_for_completion=true
{
  "indices": "orders-read,products-read",
  "include_global_state": false
}
~~~

Ví dụ trên chỉ snapshot index dữ liệu được nêu. Nếu cần khôi phục cấu hình Elastic Stack, phải lập kế hoạch backup feature state/system indices phù hợp; không mặc định snapshot data indices đã bao gồm mọi cấu hình hệ thống.

### 17.2. Thử restore trong môi trường cách ly

Restore thử một index vào tên tạm:

~~~http
POST /_snapshot/my_backup/post-upgrade-smoke-2026-11-29/_restore
{
  "indices": "orders-read",
  "rename_pattern": "orders-read",
  "rename_replacement": "restore-check-orders",
  "include_global_state": false
}
~~~

Sau restore:

- Kiểm tra shard allocation và recovery.
- Đếm document và so sánh mẫu.
- Chạy golden queries.
- Xóa index thử sau khi hoàn tất.

Snapshot có giới hạn tương thích phiên bản. Không thể dùng snapshot của phiên bản mới hơn để restore ngược vào cluster cũ hơn. Elasticsearch không hỗ trợ downgrade in-place; rollback thường cần dựng cluster ở phiên bản trước và restore snapshot tương thích trước upgrade.

## 18. Xác minh hiệu năng sau nâng cấp

Đo ít nhất hai nhóm workload:

**Indexing:** document/second, bulk size, ingest latency, refresh/merge time, rejected requests, write error rate.

**Search:** request/second, p50/p95/p99 latency, timeout, shard failures, cache behavior, query mix và top slow queries.

Ghi lại tài nguyên cùng thời điểm:

- CPU, load average và disk I/O.
- JVM heap, old-gen usage, GC pause và allocation rate.
- Search/write thread pool active, queue và rejected.
- Indexing pressure và circuit breaker trips.
- Segment count, merge time và refresh time.
- Disk free space và shard size distribution.

Lấy node stats:

~~~http
GET /_nodes/stats/jvm,fs,thread_pool,breaker,ingest,indices
~~~

Lấy index stats:

~~~http
GET /orders-read/_stats/indexing,search,store,segments,refresh,merge
~~~

So sánh các metric theo cùng khoảng thời gian và cùng workload. Một lần đo ngay sau restart có thể phản ánh cold cache, recovery hoặc merge backlog; cần warm-up và quan sát đủ lâu trước khi kết luận.

### 18.1. Phân biệt Elasticsearch took và end-to-end latency

took trong Search response đo thời gian Elasticsearch xử lý request từ khi coordinating node nhận query tới khi sẵn sàng gửi response. Nó bao gồm thời gian chờ search thread pool và thực thi phân tán, nhưng không bao gồm toàn bộ thời gian mạng từ client, serialize request/response và thời gian ứng dụng xử lý.

Vì vậy:

- Dùng took để theo dõi phần xử lý ở Elasticsearch.
- Dùng APM/client metrics để đo end-to-end latency.
- So sánh p50, p95, p99 thay vì chỉ so trung bình.
- Theo dõi timeout và shard failure song song với latency.

### 18.2. Dùng Profile API có kiểm soát

~~~http
GET /orders-read/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "mountain bike"
    }
  }
}
~~~

Profile API cho biết thời gian ở các thành phần query/collector trên shard. Nó tạo overhead đáng kể, không đo đầy đủ network latency, thời gian chờ queue và merge kết quả ở coordinating node. Chỉ dùng để debug query cụ thể, không bật cho benchmark tải tổng thể.

## 19. Benchmark bằng workload đại diện

Elasticsearch Rally là công cụ benchmark dùng track để mô tả dataset và workload. Có thể dùng Rally để chạy cùng track trên cluster trước/sau nâng cấp hoặc xây custom track gần với workload thực tế.

Một bài benchmark tốt cần:

1. Dataset và số document tương đương.
2. Index settings, shard count và replica count được ghi lại.
3. Warm-up riêng trước giai đoạn đo.
4. Cùng concurrency và throughput target.
5. Tách indexing-only, search-only và mixed workload.
6. Ghi latency distribution, throughput và error.
7. Lặp lại nhiều lần để nhận biết biến động.
8. Gắn kết quả với hardware, JVM, version và cấu hình.

Không dùng một benchmark public trên hardware khác để kết luận cluster của bạn nhanh hơn. Kết quả benchmark cần phản ánh chính dữ liệu, query và hạ tầng của hệ thống.

## 20. Kiểm tra regression và đặt acceptance gate

Trước khi nâng cấp, xác định ngưỡng pass/fail:

| Nhóm | Ví dụ tiêu chí chấp nhận |
|---|---|
| Version | 100% node chạy target version |
| Cluster | Không có primary unassigned; replica đúng mức redundancy |
| Recovery | Không còn recovery bất thường hoặc relocation kéo dài |
| Data | Count theo checkpoint và phân vùng nằm trong sai số cho phép |
| Mapping | Không có field/type/analyzer drift ngoài kế hoạch |
| Query | Golden tests pass; shard failures = 0; timeout = false |
| Relevance | NDCG@k/Recall@k không thấp hơn ngưỡng nghiệp vụ |
| Security | Service accounts đúng role; negative tests trả 403 |
| TLS | Certificate chain và hostname được xác minh |
| Snapshot | Repository verify/analysis và restore test pass |
| Performance | p95/p99 và throughput nằm trong SLO/regression budget |
| Operations | ILM/SLM, pipeline, transform, alert và integrations hoạt động |

Các con số cụ thể phải do đội sản phẩm/vận hành định nghĩa theo SLO. Không áp dụng một ngưỡng chung cho mọi cluster.

## 21. Canary traffic và mở rộng cutover

Khi nâng cấp cluster mới hoặc reindex sang index mới, có thể mở traffic theo từng bước:

1. Chạy smoke tests nội bộ.
2. Chuyển một nhóm request đọc có thể kiểm soát sang read alias mới.
3. So sánh kết quả old/new trong shadow mode nếu kiến trúc cho phép.
4. Theo dõi latency, error rate, shard failures và relevance.
5. Mở rộng tỷ lệ traffic theo các gate đã định nghĩa.
6. Chuyển write alias hoặc CDC sink sau khi target đã catch-up.
7. Theo dõi sau cutover và giữ khả năng quay lại theo kế hoạch.

Nếu dual-write, phải xác định thứ tự, retry, idempotency và cách xử lý partial failure giữa hai cluster. Hai lần ghi thành công ở hai nơi không phải một transaction nguyên tử.

## 22. Kế hoạch rollback và giới hạn downgrade

Elasticsearch không hỗ trợ downgrade một cluster đã nâng cấp về phiên bản cũ bằng cách thay binary. Sau khi upgrade bắt đầu, một số metadata hoặc index state có thể không tương thích với phiên bản trước.

Rollback plan nên chỉ rõ:

- Điều kiện dừng rollout.
- Ai có quyền quyết định rollback.
- Snapshot nào là recovery point trước upgrade.
- Cluster cũ được dựng lại ở phiên bản nào.
- Snapshot có tương thích để restore vào cluster đó không.
- Cách chuyển DNS/endpoint/alias/application config về cluster cũ.
- Cách xử lý write phát sinh sau snapshot và trước rollback.
- Cách bảo toàn audit log và dữ liệu phát sinh trong khoảng cutover.

Nếu đã cho phép ghi trên cluster mới, restore snapshot cũ có thể làm mất các write mới. Cần một cơ chế replay/dual-write/outbox hoặc quy trình đối soát để không âm thầm bỏ dữ liệu.

Không xóa cluster cũ hoặc snapshot trước khi hết rollback window và đã có xác nhận nghiệm thu.

## 23. Runbook khi phát hiện lỗi sau nâng cấp

### 23.1. Cluster red hoặc primary unassigned

1. Xác định index/shard bị ảnh hưởng.
2. Gọi allocation explain.
3. Kiểm tra node rời cluster, disk watermark, tier, awareness và version incompatibility.
4. Kiểm tra recovery và logs.
5. Không force allocate stale primary nếu chưa hiểu rủi ro mất dữ liệu.
6. Nếu không thể phục hồi an toàn, dùng snapshot/recovery plan đã kiểm chứng.

### 23.2. Count hoặc sample documents không khớp

1. Chốt source watermark và target checkpoint.
2. Kiểm tra CDC/reindex task và DLQ.
3. So sánh count theo tenant/date/status.
4. Tìm ID thiếu/thừa.
5. Kiểm tra mapping reject, ingest pipeline và filter.
6. Replay/reindex phần thiếu theo source version.
7. Chạy lại đối soát trước khi mở traffic.

### 23.3. Query trả kết quả khác

1. Lưu request và response metadata.
2. Kiểm tra mapping/analyzer/normalizer.
3. Validate query.
4. Chạy trên tập fixture nhỏ.
5. Kiểm tra alias/index target.
6. So sánh query rewrite/profile nếu cần.
7. Điều chỉnh query hoặc mapping qua index mới nếu mapping cũ không thể đổi tại chỗ.

### 23.4. 401/403 sau cutover

1. Gọi authenticate bằng credential của service.
2. Kiểm tra role và API key descriptor.
3. Dùng has privileges API với đúng index/cluster actions.
4. Kiểm tra alias, wildcard và tenant filter.
5. Kiểm tra certificate/trust nếu lỗi kết nối xảy ra trước authentication.
6. Cấp đúng quyền tối thiểu và chạy lại negative tests.

### 23.5. Performance regression

1. So sánh workload và phần trăm cache warm-up.
2. Kiểm tra recovery/relocation/merge backlog.
3. Xem node stats, thread pool, JVM và disk.
4. Tách indexing và search benchmark.
5. Profile một query chậm có đại diện.
6. Xác định thay đổi đến từ phiên bản, mapping, shard count hay cấu hình.
7. Giảm traffic hoặc rollback theo gate nếu SLO bị vi phạm.

## 24. Bài thực hành: nghiệm thu cluster sau nâng cấp

### Mục tiêu

Tạo bộ kiểm tra có thể chạy lại sau mỗi lần nâng cấp, ghi lại dữ liệu, query, security và performance evidence.

### Chuẩn bị

- Một cluster staging trước và sau nâng cấp, hoặc một cluster đích được migration.
- Index thử nghiệm orders với alias orders-read.
- Snapshot repository đã đăng ký.
- Credential riêng cho operator và application service.
- Một bộ fixture/golden queries.
- Baseline metrics của workload.

### Bước 1: xác minh version và health

~~~http
GET /
~~~

~~~http
GET /_cat/nodes?v=true&h=name,node.role,version,uptime
~~~

~~~http
GET /_cluster/health?wait_for_status=green&timeout=5m
~~~

Ghi lại node version, cluster status và unassigned shard count.

### Bước 2: đối soát dữ liệu

~~~http
POST /orders-read/_count
{
  "query": {
    "match_all": {}
  }
}
~~~

~~~http
GET /orders-read/_mapping
~~~

~~~http
GET /orders-read/_settings?include_defaults=true
~~~

So sánh count với source checkpoint, kiểm tra mapping và sample IDs.

### Bước 3: chạy golden query

~~~http
GET /orders-read/_search?allow_partial_search_results=false
{
  "track_total_hits": true,
  "query": {
    "term": {
      "status": "PAID"
    }
  },
  "size": 10
}
~~~

Ghi top IDs, total hits, aggregation values, took, timed_out và _shards.failed.

### Bước 4: kiểm tra security

~~~http
GET /_security/_authenticate
~~~

~~~http
POST /_security/user/_has_privileges
{
  "index": [
    {
      "names": ["orders-read"],
      "privileges": ["read"]
    }
  ]
}
~~~

Chạy cùng test bằng application credential và xác minh hành động bị cấm vẫn bị từ chối.

### Bước 5: kiểm tra snapshot

~~~http
POST /_snapshot/my_backup/_verify
~~~

Nếu môi trường lab cho phép, tạo snapshot và restore vào index tạm để kiểm tra khả năng phục hồi.

### Bước 6: đo performance

~~~http
GET /_nodes/stats/jvm,fs,thread_pool,breaker,ingest,indices
~~~

Chạy workload giống baseline, so sánh throughput, p95/p99 latency, errors, heap/GC và rejected requests.

### Kết quả mong đợi

- Node version đúng và cluster ổn định.
- Không mất primary shard hoặc dữ liệu quan trọng.
- Count và sample documents khớp source checkpoint.
- Mapping, templates, aliases và lifecycle đúng.
- Golden queries và relevance checks đạt ngưỡng.
- Application credential hoạt động đúng quyền.
- TLS được xác minh từ runtime thực tế.
- Snapshot repository có thể verify và restore.
- Performance nằm trong SLO hoặc regression budget.
- Có bằng chứng nghiệm thu và quyết định mở traffic.

## 25. Checklist nghiệm thu sau nâng cấp

- [ ] Tất cả Elasticsearch nodes chạy phiên bản mục tiêu.
- [ ] Plugin và ingest components tương thích.
- [ ] Cluster health đạt mức đã định nghĩa.
- [ ] Không còn primary shard unassigned.
- [ ] Replica và recovery đạt redundancy mục tiêu.
- [ ] Không có pending task hoặc recovery kéo dài chưa giải thích.
- [ ] Index/data stream/alias đầy đủ và đúng write target.
- [ ] Document count đối chiếu cùng source checkpoint.
- [ ] Sample documents và hash/field checks pass.
- [ ] Mapping/settings/template không drift ngoài kế hoạch.
- [ ] Ingest pipeline simulation và indexing thực tế pass.
- [ ] ILM/SLM/transform/ML jobs tiếp tục hoạt động.
- [ ] Deprecation và archived settings đã được phân loại.
- [ ] Golden queries không timeout, không shard failure.
- [ ] Aggregations, pagination và relevance đạt ngưỡng.
- [ ] Java/Spring Data/Logstash/Beats/Agent/Kibana clients tương thích.
- [ ] Application authentication và role privileges đúng.
- [ ] Negative authorization tests pass.
- [ ] TLS chain, hostname, certificate expiry và client trust pass.
- [ ] Snapshot repository verify/analysis và restore test pass.
- [ ] Indexing/search performance đạt SLO.
- [ ] Monitoring, dashboards, alerts và external integrations hoạt động.
- [ ] Rollback path và write reconciliation đã được diễn tập.
- [ ] Baseline, logs, API responses và kết quả test được lưu lại.

## 26. Tài liệu tham khảo

- [Plan your upgrade](https://www.elastic.co/docs/deploy-manage/upgrade/plan-upgrade) — component inventory, kiểm thử staging, cluster stability, indexing/search performance, snapshot và authentication.
- [Prepare to upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade) — breaking changes, archived settings, plugin compatibility, snapshot và deprecation logs.
- [Upgrade Assistant](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade/upgrade-assistant) — deprecation sources, compatibility issues và quyền cần thiết.
- [Upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster/elasticsearch) — rolling upgrade, node version, shard allocation và recovery.
- [Troubleshoot upgrades](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-upgrades) — mixed-version, quorum, startup và shard allocation issues.
- [Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health) — green/yellow/red và wait-for health.
- [Explain shard allocation API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-allocation-explain) — lý do shard không được phân bổ.
- [Get mapping API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-get-mapping) — mapping của index/data stream.
- [Simulate index template API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-simulate-template) — kiểm tra template merge và overlap.
- [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search) — query response, total hits, timeout và shard failures.
- [Validate query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-validate-query) — xác minh cú pháp/query explanation.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — phân tích query execution và giới hạn của Profile API.
- [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) — snapshot compatibility, restore và feature state.
- [Check user privileges API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-security-has-privileges) — xác minh quyền cluster/index/application.
- [Authenticate API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-security-authenticate) — xác minh user, roles và authentication realm.
- [Get SSL certificates API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ssl-certificates) — kiểm tra certificate được Elasticsearch sử dụng.
- [Get node statistics API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats) — JVM, filesystem, thread pool, breaker, ingest và index stats.
- [Get index statistics API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-stats) — primary/total index statistics.
- [Get a compact list of indices API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-indices) — index count, deleted documents, shard và store-size summary.
- [Get a compact list of nodes API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-nodes) — node version, roles và trạng thái tổng quan.
- [Analyze a snapshot repository API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze) — kiểm tra hành vi và hiệu năng đọc/ghi của snapshot repository.
- [Get deprecation information API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-migration-deprecations) — phát hiện cluster/node/index features đang dùng có thể bị thay đổi hoặc loại bỏ.
- [Get transform stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-transform-get-transform-stats) — trạng thái, health và checkpoint của transforms.
- [Explain the lifecycle state API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ilm-explain-lifecycle) — phase, action, step và lỗi của từng index do ILM quản lý.
- [Get SLM status API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-slm-get-status) — trạng thái vận hành Snapshot Lifecycle Management.
- [Get SLM policy API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-slm-get-lifecycle) — policy và kết quả snapshot gần nhất.
- [Elasticsearch Rally](https://esrally.readthedocs.io/) — benchmark workload bằng track và so sánh kết quả.

API, quyền và compatibility phụ thuộc phiên bản Elasticsearch và loại deployment. Trước khi áp dụng checklist cho production, hãy đối chiếu tài liệu đúng phiên bản, giữ baseline có thể tái lập và chỉ mở traffic khi các acceptance gate đã được xác nhận.
