# Kiểm tra phiên bản, giấy phép và giới hạn của từng công cụ

Elasticsearch cung cấp nhiều công cụ để truy vấn và phân tích dữ liệu: Query DSL, SQL, EQL, ES|QL, aggregations, transforms, vector search, hybrid ranking và Machine Learning. Một API có thể tồn tại trong phiên bản đang chạy nhưng một phần tính năng vẫn chưa được hỗ trợ, đang ở trạng thái technical preview hoặc yêu cầu subscription cao hơn. Ngược lại, một tính năng có license phù hợp vẫn có thể không chạy vì node thiếu role, user thiếu privilege hoặc giới hạn tài nguyên đã bị chạm.

Trước khi thiết kế một truy vấn nâng cao, cần kiểm tra bốn lớp độc lập:

1. **Phiên bản:** API và đúng tính năng cần dùng đã có trong phiên bản Elasticsearch, Kibana và các node tham gia hay chưa?
2. **Giấy phép và deployment tier:** tính năng thuộc Basic, cần subscription trả phí, trial hay có chi phí sử dụng riêng?
3. **Quyền truy cập:** user/API key có đủ cluster privileges, index privileges và Kibana feature privileges không?
4. **Giới hạn vận hành:** giới hạn kết quả, số bucket, kích thước vector, số candidate, memory, CPU và thời gian xử lý có phù hợp không?

Không nên đánh đồng bốn lớp này. Ví dụ, EQL là một query language có trong Basic nhưng user vẫn cần quyền `read` trên index. Vector search cơ bản có thể dùng trên Basic, trong khi việc gọi managed inference model hoặc sử dụng một tính năng reranking nâng cao có thể cần subscription/usage entitlement riêng.

## 1. Xác định môi trường trước khi chọn công cụ

### 1.1. Kiểm tra phiên bản Elasticsearch

Gọi root endpoint để xem phiên bản của node đang nhận request:

```http
GET /
```

Kiểm tra toàn bộ node trong cluster, vì trong rolling upgrade các node có thể tạm thời chạy những phiên bản khác nhau:

```http
GET _nodes?filter_path=nodes.*.name,nodes.*.version,nodes.*.roles,nodes.*.attributes
```

Đừng chỉ kiểm tra phiên bản của node coordinator. Một truy vấn có thể được điều phối đến data node hoặc remote cluster chưa hỗ trợ tính năng mới. Với cross-cluster search, cần kiểm tra cả cluster nguồn và cluster từ xa.

Với self-managed Elastic Stack, Elastic khuyến nghị dùng cùng phiên bản cho các thành phần trong stack như Elasticsearch, Kibana, Beats, APM Server và Logstash. Với Java/Python/.NET clients, kiểm tra compatibility policy của client tương ứng; không suy ra rằng chỉ cần server mới là mọi client cũ đều hiểu request/response của capability mới.

Tại thời điểm biên soạn bài này, trang tải chính thức của Elastic hiển thị Elasticsearch 9.5.7, phát hành ngày 23/11/2026. Đây là mốc tham khảo tại thời điểm viết bài; môi trường thực tế có thể chạy một bản 8.x, 9.x hoặc bản vá khác. Luôn dùng release notes và API reference tương ứng với phiên bản đang cài đặt.

### 1.2. Kiểm tra license trên self-managed và Cloud Hosted

Với self-managed hoặc cluster Cloud Hosted có License API, kiểm tra:

```http
GET _license
```

Response cho biết loại license, trạng thái và thời hạn nếu có. License `basic` không có nghĩa mọi chức năng của sản phẩm đều miễn phí; một số nhóm như Machine Learning, LTR, advanced ranking, security hoặc cross-cluster features có yêu cầu subscription riêng.

Kibana cũng cần đúng phiên bản và quyền feature tương ứng. Với deployment managed, kiểm tra trang quản lý deployment/project và feature matrix của đúng loại dịch vụ. Elastic Cloud Serverless dùng project feature tier; không nên áp dụng máy móc bảng subscription self-managed hoặc giả định mọi project có cùng khả năng.

### 1.3. Kiểm tra quyền của user hoặc API key

License hợp lệ không tự cấp quyền cho người dùng. Có thể kiểm tra quyền hiệu lực bằng:

```http
GET _security/user/_privileges
```

Để kiểm tra một quyền cụ thể trước khi gọi API, dùng Has Privileges API:

```http
POST _security/user/_has_privileges
{
  "cluster": ["monitor", "manage_transform"],
  "index": [
    {
      "names": ["orders-*"],
      "privileges": ["read", "view_index_metadata"]
    }
  ]
}
```

Ví dụ trên chỉ minh họa cách kiểm tra. Không cấp `manage_transform` hoặc quyền quản trị nếu user chỉ cần chạy query đọc. Với API key, quyền hiệu lực còn chịu giới hạn bởi quyền của owner và role descriptors được khai báo khi tạo key.

### 1.4. Ma trận kiểm tra nhanh

| Lớp | Câu hỏi | Nơi kiểm tra |
| --- | --- | --- |
| Elasticsearch | Node nào đang chạy phiên bản nào? | `GET /`, `GET _nodes` |
| Kibana | Kibana có cùng nhánh tương thích với Elasticsearch không? | Kibana status và release notes |
| Plugin/model | Plugin hoặc model có hỗ trợ phiên bản này không? | Plugin list, model deployment và tài liệu tương ứng |
| License | License hoặc project tier có quyền dùng tính năng không? | `GET _license` hoặc Cloud project feature tier |
| Privilege | User/API key có quyền cluster, index và Kibana cần thiết không? | `_security/user/_privileges`, `_has_privileges`, Kibana roles |
| Limit | Request có vượt giới hạn kết quả, bucket, candidate hoặc memory không? | API reference, cluster settings và metrics |
| Preview/GA | Tính năng đã GA hay còn technical preview? | Tài liệu đúng phiên bản và release notes |

## 2. Phân biệt GA, technical preview và deprecated

Trạng thái phát hành ảnh hưởng trực tiếp đến khả năng vận hành:

- **Generally Available (GA):** tính năng đã được phát hành chính thức theo phạm vi được mô tả trong tài liệu.
- **Technical Preview:** giao diện hoặc hành vi có thể thay đổi, có thể có giới hạn và không nhất thiết được hưởng cùng mức hỗ trợ như tính năng GA.
- **Experimental/opt-in:** cần bật hoặc chấp nhận rõ ràng trạng thái thử nghiệm; phải đọc điều kiện riêng của feature.
- **Deprecated:** vẫn có thể hoạt động nhưng cần kế hoạch thay thế trước khi nâng cấp.
- **Removed:** không còn API hoặc setting trong phiên bản hiện tại.

Không suy ra trạng thái GA của cả một công cụ từ một API hoặc command. ES|QL xuất hiện dưới dạng technical preview từ 8.11 và GA từ 8.14, nhưng các command, function, data source và integration mới vẫn được bổ sung qua từng release. Tương tự, vector search cơ bản đã GA trong hệ sinh thái hiện hành, nhưng một kiểu vector index, model integration hoặc GPU indexing cụ thể có thể có trạng thái và điều kiện khác.

## 3. Ma trận phiên bản và license của các công cụ chính

Bảng dưới đây mô tả các mốc và điều kiện phổ biến. Mốc phiên bản là phiên bản giới thiệu hoặc GA của API/capability được nêu, không có nghĩa mọi command hay giới hạn trong công cụ đã hoàn thiện ở phiên bản đó.

| Công cụ | Mốc phiên bản đáng chú ý | License/deployment | Giới hạn cần kiểm tra |
| --- | --- | --- | --- |
| Query DSL / Search API | API cốt lõi của Elasticsearch | Basic | `from`/`size`, `max_result_window`, shard fan-out, timeout, circuit breakers |
| Aggregations | API cốt lõi của Elasticsearch | Aggregation cơ bản thuộc Basic | `search.max_buckets`, cardinality, terms size, composite cost, memory |
| Elasticsearch SQL | GA từ 6.3 | Basic; JDBC/ODBC kết nối tới server có license hợp lệ | Query length, fetch size, cursor timeout, array/nested limitations |
| EQL | GA từ 7.9 | Query API cốt lõi thuộc Basic | Timestamp/event category, sequence fetch size, async retention, partial results |
| ES|QL | Technical Preview từ 8.11; GA từ 8.14 | ES|QL cốt lõi thuộc Basic | Row truncation, field type support, shard availability, version của từng command |
| ES|QL full-text | `MATCH`/`QSTR` preview từ 8.17, GA từ 9.1; `KQL` preview từ 8.18, GA từ 9.1 | Thuộc ES|QL core; kiểm tra trạng thái của command | Vị trí full-text command trong pipeline, field mapping và analyzer |
| ES|QL relevance/semantic/hybrid | Các khả năng scoring, semantic và hybrid xuất hiện từ 8.18/9.0 | Phụ thuộc model/inference và capability cụ thể | Model compatibility, dimensions, ranking behavior, query limits |
| Cross-cluster ES|QL | Technical Preview từ 8.13; GA từ 8.19 và 9.1 | Subscription/tier phụ thuộc; các cluster liên quan cần cùng tier | Phiên bản mọi remote cluster, network, privileges và remote capabilities |
| Transforms | API được bổ sung từ 7.7; transform là Basic feature | Basic cho transform cốt lõi | Transform node, checkpoint, `max_page_search_size`, frequency, source/destination privileges |
| Dense vector / kNN | `dense_vector` GA từ 7.6; approximate kNN từ 8.0 (ban đầu technical preview) | Vector search cốt lõi có trong Basic | Dimensions, `num_candidates`, recall, page cache, indexing/merge cost |
| Search retrievers / RRF | Retriever abstraction và RRF từ 8.14 | Một số advanced retrievers/RRF bị giới hạn theo subscription tier; self-managed matrix hiện hành cần được kiểm tra trước khi triển khai | Candidate windows, fusion configuration, feature entitlement |
| Learning to Rank (LTR) | Giới thiệu từ 8.12 | Chỉ một số subscription level; self-managed feature matrix xếp LTR ở tier Enterprise | Model GBDT, model deployment, feature extraction và rerank window |
| Machine Learning anomaly detection / data frame analytics | Phụ thuộc phiên bản và loại job | Cần subscription phù hợp hoặc trial; không mặc định thuộc Basic | ML node, memory, job limits, CPU architecture và ML privileges |
| Managed inference / ELSER / E5 / Elastic Inference Service | Capability và model phụ thuộc release | Cần subscription phù hợp hoặc trial; một số dịch vụ có usage charge | Model availability, allocation, memory, inference throughput và chi phí |

Elastic cập nhật feature matrix theo deployment và subscription. Đặc biệt, các gói Platinum/Gold cũ có thể không còn được bán cho khách hàng mới; Cloud Hosted, Serverless và self-managed cũng có bảng quyền lợi khác nhau. Khi cần quyết định mua hoặc nâng tier, hãy đối chiếu trang subscription hiện hành thay vì sao chép một bảng license từ tài liệu cũ.

## 4. Query DSL và Search API

Query DSL là giao diện truy vấn cốt lõi, phù hợp cho ứng dụng cần kiểm soát chi tiết filter, scoring, sorting, pagination, highlighting và aggregations. Nó thuộc phần search cơ bản và không yêu cầu một query-language subscription riêng.

Ví dụ truy vấn kết hợp full-text, filter và aggregation:

```http
POST orders-*/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "wireless keyboard" } }
      ],
      "filter": [
        { "term": { "status": "paid" } },
        { "range": { "created_at": { "gte": "now-30d" } } }
      ]
    }
  },
  "aggs": {
    "by_status": {
      "terms": { "field": "status", "size": 10 }
    }
  }
}
```

### 4.1. Giới hạn pagination

Search API mặc định trả 10 hit nếu không chỉ định `size`. `index.max_result_window` mặc định là 10.000 cho phân trang `from`/`size`. Tăng giới hạn này có thể làm tăng bộ nhớ và công việc trên coordinator vì Elasticsearch phải giữ các hit trung gian từ các shard.

Với phân trang sâu, cân nhắc `search_after` và Point in Time (PIT) để giữ một view dữ liệu nhất quán trong lúc duyệt. Với workload cần xử lý lâu hoặc trả kết quả bất đồng bộ, xem Async Search thay vì tăng `max_result_window` không giới hạn.

### 4.2. Giới hạn truy vấn tốn tài nguyên

Các query có wildcard/prefix/regexp rộng, script scoring, fuzzy với độ rộng lớn hoặc truy vấn trên nhiều shard có thể tốn CPU và heap. `search.allow_expensive_queries` có thể chặn một số query đắt, nhưng không phải bộ giới hạn tổng quát cho mọi loại truy vấn.

Kiểm tra cả `size`, `track_total_hits`, số shard, số concurrency, query timeout, aggregation bucket và response size. Một request trả 10 hit vẫn có thể tốn nhiều tài nguyên nếu nó phải quét lượng document lớn hoặc tạo hàng nghìn bucket.

## 5. Elasticsearch SQL

Elasticsearch SQL cho phép viết truy vấn dạng `SELECT`, `WHERE`, `GROUP BY`, `ORDER BY` và một số hàm SQL trên index/data stream. SQL API GA từ 6.3 và có trong Basic subscription. Có thể dùng REST API, SQL CLI, JDBC hoặc ODBC; driver cần tương thích với server và license server phải hợp lệ.

Ví dụ:

```http
POST _sql?format=json
{
  "query": "SELECT status, COUNT(*) AS total FROM orders-* WHERE status = 'paid' GROUP BY status ORDER BY total DESC LIMIT 20"
}
```

### 5.1. Giới hạn SQL cần biết

- `xpack.sql.max_query_length` mặc định là 1.000.000 ký tự. Query vượt giới hạn bị từ chối trước bước parse vì parser có thể dùng nhiều memory.
- `fetch_size` mặc định là 1.000 hàng cho mỗi trang; cursor cần được giữ và xóa đúng cách.
- `page_timeout` mặc định là 45 giây cho cursor scroll; request tiếp theo kéo dài lifetime theo cấu hình.
- SQL không hỗ trợ mọi kiểu mapping theo cách giống Query DSL. Array/multi-valued fields, nested fields, normalized keyword và một số kiểu geo có giới hạn riêng.
- Với `GROUP BY`, SQL dùng composite aggregation để phân trang bucket. Sort theo aggregation có thể phải thực hiện client-side và bị giới hạn số hàng.
- Khi sort theo aggregation, SQL có giới hạn an toàn 65.535 hàng cho client-side sorting; nên dùng `LIMIT` để chỉ yêu cầu top N cần thiết.
- Một số sub-select không thể được flatten thành một truy vấn đơn sẽ không được hỗ trợ.

Nếu query SQL không biểu đạt được quan hệ nested hoặc kiểu dữ liệu cần thiết, kiểm tra SQL limitations trước khi kết luận rằng mapping sai. Có thể chuyển sang Query DSL hoặc ES|QL nếu công cụ đó hỗ trợ đúng kiểu field và phép biến đổi.

## 6. Event Query Language (EQL)

EQL phù hợp với dữ liệu event theo thời gian, đặc biệt khi cần tìm chuỗi sự kiện hoặc quan hệ giữa các event category. EQL search API GA từ 7.9 và quyền cơ bản là index privilege `read`.

Ví dụ tìm chuỗi tiến trình khởi chạy shell rồi chạy lệnh đáng ngờ:

```http
POST logs-endpoint.events.process-*/_eql/search
{
  "query": "sequence by process.entity_id with maxspan=5m [process where process.name == \"powershell.exe\"] [process where process.name == \"whoami.exe\"]",
  "size": 50,
  "timestamp_field": "@timestamp",
  "event_category_field": "event.category"
}
```

### 6.1. Điều kiện dữ liệu và giới hạn

- Query EQL thông thường cần trường timestamp; mặc định là `@timestamp`.
- EQL cần event category; mặc định là `event.category`. Dùng `any` nếu muốn tìm document không có category.
- ECS không bắt buộc nhưng là schema được khuyến nghị vì EQL mặc định hiểu các field ECS.
- Basic event search trả 10 event gần nhất theo mặc định; `size` điều khiển số hit.
- Sequence query dùng `fetch_size` mặc định 1.000 để tìm event theo batch.
- Async EQL search mặc định lưu kết quả 5 ngày; `keep_alive` có thể thay đổi retention.
- Với sequence, `allow_partial_sequence_results` mặc định là `false`; cần cân nhắc kỹ khi chấp nhận kết quả thiếu shard.

EQL rất phù hợp cho event correlation, nhưng không thay thế SQL hoặc ES|QL cho phân tích bảng tổng quát. Chất lượng query phụ thuộc timestamp, event category, join keys và độ đầy đủ của event stream.

## 7. ES|QL

ES|QL là ngôn ngữ truy vấn dạng pipeline, dùng dấu pipe để nối các bước lọc, tính toán, nhóm, join và sắp xếp. Query API xuất hiện dưới dạng technical preview từ 8.11 và GA từ 8.14. ES|QL core nằm trong Basic subscription; từng command mới được thêm qua các release và có thể có trạng thái Preview riêng.

Ví dụ:

```http
POST _query
{
  "query": "FROM orders-* | WHERE status == \"paid\" AND created_at >= NOW() - 30 days | STATS order_count = COUNT(*), revenue = SUM(total) BY customer_id | SORT revenue DESC | LIMIT 20"
}
```

### 7.1. Mốc version của một số capability

| Capability | Mốc Stack version |
| --- | --- |
| ES|QL Query API | Technical Preview 8.11; GA 8.14 |
| Full-text `MATCH` và `QSTR` | Preview 8.17; GA 9.1 |
| `KQL` function | Preview 8.18; GA 9.1 |
| `MATCH_PHRASE` và `FORK` | 8.19 / 9.1 |
| `FUSE`, `KNN` và `RERANK` commands | 9.2 |
| Relevance scoring, semantic search và hybrid search trong ES|QL | 8.18 / 9.0 |
| Cross-cluster ES|QL | GA từ 8.19 / 9.1; trước đó là technical preview |
| `time_zone` trong query API | 9.4 |
| Request-body `settings` và query approximation | 9.5 |

Đây là các mốc của những capability cụ thể. Khi sử dụng `LOOKUP JOIN`, subqueries, `FORK`, `RERANK`, `PROMQL`, data federation hoặc function mới, kiểm tra riêng release notes và trạng thái của command đó.

Một ví dụ về giới hạn theo patch/minor version: tài liệu hiện hành ghi `KNN` trên `dense_vector` expression không được hỗ trợ đồng nhất cho tới 9.6.0 và yêu cầu mọi node tham gia chạy phiên bản đó. Vì vậy, trên cluster 9.5.x hãy dùng vector field đã được index và kiểm tra compatibility trước khi dùng KNN trên expression trong rolling upgrade hoặc cross-cluster query.

### 7.2. Giới hạn kết quả và kiểu dữ liệu

- Query thông thường trả tối đa 1.000 hàng theo mặc định.
- `LIMIT` có thể tăng kết quả đến 10.000 hàng theo mặc định. Trần có thể thay đổi bằng `esql.query.result_truncation_max_size`.
- Time-series queries dùng `TS` hoặc `PROMQL` có nhóm truncation settings riêng và trần mặc định khác.
- Giới hạn số hàng đầu ra không đồng nghĩa query chỉ đọc từng đó document. Filter và aggregation có thể vẫn xử lý toàn bộ tập dữ liệu.
- Một số field types chưa được hỗ trợ, ví dụ `nested`, `binary`, `completion`, `rank_feature`, `rank_vectors` và một số range types.
- `_source` phải khả dụng cho các cấu hình được ES|QL hỗ trợ.
- Full-text functions như `MATCH`, `MATCH_PHRASE` và toán tử `:` trên indexed fields phải được đặt trong `WHERE` ngay sau `FROM` hoặc ở vị trí pipeline còn cho phép pushdown; đặt sau `STATS` có thể gây validation error.
- Khi query nhiều index, một field cùng tên nhưng khác mapping type phải được cast về cùng một type trước khi sử dụng.
- Query qua nhiều index/data stream cần shard hoạt động; một shard unassigned hoặc frozen index không sẵn sàng có thể làm query thất bại dù filter không nhắm tới dữ liệu của shard đó.

Không tăng row limit chỉ để xuất toàn bộ dữ liệu ra client. Hãy dùng `STATS` để tính toán ở server, `KEEP`/`DROP` để giới hạn cột, filter theo thời gian/tenant và cơ chế phân trang hoặc export phù hợp.

### 7.3. Cross-cluster ES|QL

Cross-cluster ES|QL GA từ 8.19 và 9.1. Tính năng này cần phiên bản phù hợp ở coordinator và remote clusters, quyền truy cập remote, network ổn định và subscription tier tương thích. Elastic quy định các cluster tham gia cross-cluster operations phải dùng cùng subscription tier.

Không chạy command mới trên cluster trong khi rolling upgrade còn node hoặc remote cluster chưa hỗ trợ command đó. Với capability mới, hãy đợi toàn bộ node tham gia được nâng cấp và kiểm thử trước khi bật traffic.

## 8. Aggregations và phân tích bucket

Aggregations là một phần của Search API và aggregation cơ bản có trong Basic. Có thể dùng metric aggregations, bucket aggregations, pipeline aggregations và composite aggregation để tổng hợp dữ liệu theo field, range, thời gian hoặc nhiều chiều.

Ví dụ:

```http
POST orders-*/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "now-30d"
      }
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region.keyword",
        "size": 20
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total"
          }
        }
      }
    }
  }
}
```

### 8.1. Giới hạn bucket

`search.max_buckets` mặc định là 65.536 bucket trong một response. Request vượt giới hạn sẽ trả lỗi. Giới hạn này bảo vệ node khỏi aggregation tạo quá nhiều bucket và có thể tiêu thụ nhiều heap.

`terms` aggregation mặc định trả 10 bucket hàng đầu. Thay đổi `size` không đảm bảo liệt kê đầy đủ mọi term; phân phối shard và `shard_size` có thể ảnh hưởng độ chính xác của top buckets. Khi cần duyệt tất cả bucket, cân nhắc composite aggregation.

Composite aggregation hỗ trợ phân trang bucket bằng `after_key`, nhưng bản thân nó là aggregation có chi phí cao và không tương thích với pipeline aggregations ở cấp kết quả tổng thể. Hãy load test với dữ liệu và cardinality gần production.

### 8.2. Cách kiểm soát chi phí

- Lọc dữ liệu bằng query trước khi aggregate.
- Chỉ tạo bucket trên field có mapping phù hợp, thường là `keyword`, numeric hoặc date.
- Hạn chế số tầng sub-aggregation và cardinality cao.
- Dùng `composite` với `after_key` thay vì đặt `terms.size` cực lớn.
- Dùng `search.max_buckets` như một guardrail; không tăng nó trước khi đo heap và thời gian xử lý.
- Với `scripted_metric`, kiểm tra setting allowlist nếu cluster đã bật `search.aggs.only_allowed_metric_scripts`.

## 9. Transforms

Transforms tạo một destination index được tổng hợp hoặc tổ chức lại từ source index. Hai kiểu phổ biến là `pivot` và `latest`. Transform là persistent task, lưu trạng thái trong cluster state và tiếp tục từ checkpoint; source index vẫn được giữ nguyên.

Transform cốt lõi là Basic feature. Cần ít nhất một transform node (node role `transform`), cùng quyền quản lý transform và quyền đọc source/ghi destination. Để quản lý transform bằng API, thường cần `transform_admin` hoặc `manage_transform`; source cần `read` và `view_index_metadata`; destination cần `create_index`, `index`, `manage` và `read`. Nếu dùng retention policy, destination còn cần `delete`.

Ví dụ tạo pivot transform:

```http
PUT _transform/orders-by-customer
{
  "source": {
    "index": "orders-*",
    "query": {
      "term": {
        "status": "paid"
      }
    }
  },
  "dest": {
    "index": "orders-by-customer"
  },
  "pivot": {
    "group_by": {
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "revenue": {
        "sum": {
          "field": "total"
        }
      },
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      }
    }
  },
  "frequency": "5m",
  "sync": {
    "time": {
      "field": "created_at",
      "delay": "60s"
    }
  }
}
```

### 9.1. Giới hạn transform

- `max_page_search_size` mặc định là 500 bucket cho mỗi page; giá trị tối thiểu là 10.
- Với continuous transform, `frequency` điều khiển khoảng cách giữa các lần kiểm tra thay đổi. Giá trị tối đa được tài liệu scale mô tả là một giờ.
- Transform có thể giảm page size tự động khi gặp áp lực memory; checkpoint vì thế có thể kéo dài hơn.
- Nếu page size đã giảm đến mức tối thiểu mà vẫn lỗi, transform có thể chuyển sang trạng thái `failed`.
- `index.max_terms_count` mặc định là 65.536; `max_page_search_size` lớn hơn giới hạn này có thể khiến transform thất bại trong những đường xử lý dùng terms query.
- Destination index mặc định có thể được tạo với một primary shard; sizing destination cần được cân nhắc theo workload đọc và dung lượng.

Transforms phù hợp cho entity-centric index và dữ liệu tổng hợp cần đọc lặp lại. Nếu chỉ cần phân tích ad hoc, SQL, ES|QL hoặc aggregations có thể đơn giản hơn. Nếu cần cập nhật gần realtime, đo checkpoint duration và chọn `frequency` theo freshness SLO.

## 10. Vector search, semantic search và hybrid search

### 10.1. Vector search cơ bản

`dense_vector` có thể lưu embedding và hỗ trợ exact hoặc approximate kNN. Field type `dense_vector` GA từ 7.6; approximate nearest neighbor search được giới thiệu ở 8.0 dưới dạng technical preview. API `_knn_search` cũ đã được thay bằng tùy chọn `knn` trong Search API.

Ví dụ mapping và truy vấn:

```http
PUT product-catalog
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}

POST product-catalog/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.12, 0.04, 0.91],
    "k": 10,
    "num_candidates": 100
  }
}
```

Ví dụ dùng vector 3 chiều để request ngắn và tự nhất quán. Trong production, đặt `dims` theo embedding model thực tế; query vector phải có đúng số chiều và được tạo bởi cùng model với vector trong index.

Vector search cơ bản có trong Basic subscription matrix. Tuy nhiên, managed inference, model packages, Elastic Inference Service, ELSER/E5 và các dịch vụ reranking có thể yêu cầu subscription phù hợp hoặc trial; một số dịch vụ có thêm usage charge. Việc lưu vector và việc gọi model tạo embedding là hai capability khác nhau.

Một số kiểu vector index có license riêng. Ví dụ, `bbq_disk` là Enterprise feature từ 9.3.0; bản 9.2.0 từng cho phép tạo index này do thiếu license enforcement, nhưng từ 9.3 trở lên index mới dùng `bbq_disk` cần Enterprise. Các capability như `rank_vectors`/MaxSim và GPU vector indexing cũng cần kiểm tra feature matrix tương ứng.

### 10.2. Giới hạn vector và kNN

- `dense_vector.dims` không được vượt quá 4.096.
- `dense_vector` là field đơn trị, không hỗ trợ aggregation hoặc sort thông thường.
- Query vector phải cùng dimensions và cùng model space với document vectors.
- `num_candidates` không được vượt quá 10.000 trên mỗi shard; tăng candidate thường cải thiện recall nhưng tăng latency.
- `k` phải nhỏ hơn hoặc bằng `num_candidates`.
- Approximate kNN đánh đổi độ chính xác/recall lấy latency và khả năng scale.
- Exact kNN hoặc `script_score` duyệt toàn bộ tập ứng viên, chỉ phù hợp tập nhỏ hoặc đã filter mạnh.
- HNSW cần vector data phù hợp trong page cache để đạt hiệu năng; indexing vector cũng tăng chi phí ingest, merge và storage.

Trước production, đo recall trên bộ query có nhãn, latency p95/p99, kích thước page cache, segment count và thời gian indexing. Không chọn `num_candidates` chỉ dựa trên một ví dụ nhỏ.

### 10.3. Semantic và hybrid search

Semantic search cần embedding model. Có thể tự tạo embedding bên ngoài rồi index vào `dense_vector`, dùng `semantic_text`, dùng Inference API hoặc deploy model trên ML node. Mỗi cách có yêu cầu phiên bản, license, network, model size và memory riêng.

Hybrid search kết hợp lexical retrieval và vector retrieval. Retriever abstraction và RRF được giới thiệu từ 8.14. RRF giúp hợp nhất thứ hạng từ nhiều nguồn retrieval; advanced retriever/RRF capability có subscription gating và self-managed feature matrix hiện hành xếp RRF ở tier Enterprise. Không suy ra rằng mọi kiểu hybrid query đều có cùng entitlement chỉ vì kNN cơ bản chạy được trên Basic.

## 11. Learning to Rank và Machine Learning

### 11.1. Learning to Rank

Learning to Rank (LTR) được giới thiệu từ 8.12 và chỉ có ở một số subscription level. LTR sử dụng mô hình GBDT đã huấn luyện để rerank kết quả ở giai đoạn hai. Quá trình huấn luyện thường thực hiện ngoài Elasticsearch, ví dụ bằng XGBoost; Elasticsearch lưu và thực thi model inference.

LTR phù hợp khi có dữ liệu click/judgment đủ tốt, feature extraction ổn định và nhu cầu tùy chỉnh relevance cao. Nếu chưa có training data hoặc baseline relevance đáng tin, hãy tối ưu BM25, analyzer, synonym, query structure và hybrid retrieval trước.

### 11.2. Anomaly detection và data frame analytics

Machine Learning features yêu cầu subscription phù hợp hoặc trial. Cluster cần bật ML (mặc định `xpack.ml.enabled: true`), có ít nhất một node mang role `ml`, và user có privileges tương ứng.

Để quản lý job qua API, full access thường cần `machine_learning_admin` cùng quyền đọc source index; data frame analytics còn cần quyền quản lý/ghi destination index. Read-only access có thể dùng `machine_learning_user` và quyền đọc. Những role ML có thể cho phép đọc kết quả anomaly job dù user không có quyền trực tiếp trên source index; hãy kiểm soát quyền này cẩn thận.

Trên x86_64, Machine Learning dùng SSE4.2; CPU không hỗ trợ SSE4.2 không thể chạy ML functionality. Ngoài license, cần sizing native process memory, CPU và ML node capacity. Không đặt nhiều job nặng trên node chỉ có tài nguyên vừa đủ cho search/indexing.

## 12. Phân biệt lỗi license, privilege, version và limit

Một request thất bại có thể có nhiều nguyên nhân khác nhau. Hãy phân loại trước khi thay đổi license hoặc cluster setting.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `403 security_exception` | Thiếu cluster/index privilege hoặc API key bị giới hạn | `_has_privileges`, role descriptor, index pattern và owner API key |
| License/feature not available | Subscription không bao gồm capability hoặc trial hết hạn | `_license`, Cloud project tier và feature matrix |
| Unknown field/function/command | Version chưa hỗ trợ hoặc syntax khác | API reference theo phiên bản, release notes và node versions |
| Unsupported operation / type | Field type hoặc query operator chưa được hỗ trợ | Mapping, SQL/ES|QL limitations và Field Capabilities API |
| Too many buckets | Vượt `search.max_buckets` | Kiểm tra số bucket, cardinality, `search.max_buckets` |
| Result truncated | Chạm row/result window limit | SQL `fetch_size`, ES|QL `LIMIT`, Search `max_result_window` |
| Circuit breaker exception | Query/aggregation/vector workload vượt memory budget | Nodes Stats, breaker stats, query size, concurrency và cardinality |
| Transform failed | Thiếu transform node/privilege, page size hoặc source/destination lỗi | Transform stats, task state, logs và source/destination privileges |
| kNN returns few or poor results | Dimension/model mismatch, filter quá chặt hoặc candidate set nhỏ | Vector mapping, embedding model, `k`, `num_candidates`, recall test |
| Cross-cluster request fails | Version/tier/network/API key không tương thích | Remote cluster status, version của mọi node, tier và remote privileges |

Không tăng giới hạn ngay khi thấy lỗi `too_many_buckets`, `circuit_breaking_exception` hoặc timeout. Trước hết kiểm tra query có thể thu hẹp phạm vi, giảm concurrency, dùng phân trang hoặc chuyển phép tính sang pipeline khác không.

## 13. Ví dụ kiểm tra trước khi triển khai một công cụ

Giả sử ứng dụng cần chạy ES|QL để tổng hợp đơn hàng trên hai cluster và dùng RRF kết hợp full-text với vector search. Checklist kiểm tra nên đi theo thứ tự:

1. Gọi `GET /` và `_nodes` để xác nhận mọi node đã ở phiên bản hỗ trợ ES|QL command đang dùng.
2. Gọi `_license` hoặc kiểm tra project feature tier. Xác nhận cross-cluster ES|QL và RRF/advanced retriever được cấp quyền trên đúng deployment.
3. Kiểm tra subscription tier của tất cả remote clusters; cross-cluster operations cần tier tương thích.
4. Kiểm tra role/API key có quyền đọc mọi index và remote target.
5. Kiểm tra mapping: field dùng `MATCH` có kiểu text phù hợp; field vector có đúng dimensions và model.
6. Kiểm tra row truncation, `search.max_buckets`, `num_candidates`, response size và memory budget.
7. Chạy test trên staging với query đại diện, dữ liệu tương đương và tải đồng thời.
8. Ghi lại version, license, role, settings, kết quả test và giới hạn đã xác nhận.

Ví dụ này cho thấy một use case có thể kết hợp nhiều entitlement. Việc ES|QL cơ bản và kNN cơ bản hoạt động trên Basic không tự chứng minh cross-cluster ES|QL hoặc mọi kiểu retriever nâng cao được phép.

## 14. Quy trình chọn công cụ theo nhu cầu

| Nhu cầu | Công cụ nên xem xét | Khi nào cần kiểm tra kỹ |
| --- | --- | --- |
| Search/filter/sort cho ứng dụng | Query DSL / Search API | Pagination sâu, query đắt, số shard và timeout |
| Truy vấn dạng bảng hoặc BI | SQL | JDBC/ODBC driver, nested/array và cursor |
| Tìm chuỗi event theo thời gian | EQL | Timestamp, event category, sequence và async retention |
| Lọc/biến đổi/tổng hợp theo pipeline | ES|QL | Version của command, row truncation, field type và CCS |
| Tổng hợp bucket/metric | Aggregations | `search.max_buckets`, cardinality và composite cost |
| Tạo index tổng hợp liên tục | Transforms | Checkpoint, transform node, page size và freshness |
| Tìm nội dung theo ý nghĩa | Vector/semantic search | Model entitlement, embedding consistency, dimensions và memory |
| Kết hợp keyword + vector | Hybrid/RRF | Retriever version, license tier, candidate window và relevance |
| Rerank theo dữ liệu huấn luyện | LTR | Subscription, model format, feature extraction và training data |
| Phát hiện bất thường | ML anomaly detection | Subscription, ML node, job limits và memory |

Chọn công cụ dựa trên cách ứng dụng sử dụng kết quả, khả năng hỗ trợ của phiên bản và chi phí vận hành. Một query language không tự động tốt hơn Query DSL cho mọi tình huống; cần đo latency, tính đúng, độ phức tạp triển khai và khả năng bảo trì.

## 15. Checklist trước production

- [ ] Đã ghi nhận version Elasticsearch, Kibana, plugin, client và mọi remote cluster.
- [ ] Đã kiểm tra API/command cụ thể có mặt trong version đang chạy, không chỉ kiểm tra tên công cụ.
- [ ] Đã phân biệt GA, technical preview, experimental, deprecated và removed.
- [ ] Đã kiểm tra license bằng `_license` hoặc feature tier đúng loại deployment.
- [ ] Đã đối chiếu feature matrix mới nhất cho self-managed, Cloud Hosted hoặc Serverless.
- [ ] Đã kiểm tra cluster/index/Kibana privileges và API key effective permissions.
- [ ] Đã kiểm tra row limit, result window, bucket limit, candidate limit và cursor/async retention.
- [ ] Đã kiểm tra mapping, field types, timestamp, event category, vector dimensions và model ID.
- [ ] Đã sizing CPU, heap, native memory, page cache, disk và network cho workload thực tế.
- [ ] Đã load test query/aggregation/transform/vector search bằng dữ liệu và concurrency gần production.
- [ ] Đã kiểm tra behavior khi partial results, shard failures, timeout và remote cluster mất kết nối.
- [ ] Đã có alert cho license expiry, task failure, truncation, breaker, transform checkpoint và model/inference errors.
- [ ] Đã ghi lại ngày kiểm tra, release notes, subscription tier, settings và owner phê duyệt.

## Tài liệu tham khảo

- [Elastic Downloads: Elasticsearch versions](https://www.elastic.co/downloads/elasticsearch)
- [Elasticsearch release notes](https://www.elastic.co/docs/release-notes/elasticsearch)
- [Elastic self-managed subscriptions and feature matrix](https://www.elastic.co/subscriptions/)
- [Elasticsearch SQL API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-sql-query)
- [Elasticsearch SQL limitations](https://www.elastic.co/docs/reference/query-languages/sql/sql-limitations)
- [EQL search API and reference](https://www.elastic.co/docs/reference/query-languages/eql)
- [ES|QL reference](https://www.elastic.co/docs/reference/query-languages/esql)
- [ES|QL search feature/version quick reference](https://www.elastic.co/docs/solutions/search/esql-for-search)
- [ES|QL limitations](https://www.elastic.co/docs/reference/query-languages/esql/limitations)
- [Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Transforms setup](https://www.elastic.co/docs/explore-analyze/transforms/transform-setup)
- [Transforms limitations](https://www.elastic.co/docs/explore-analyze/transforms/transform-limitations)
- [kNN search](https://www.elastic.co/docs/solutions/search/vector/knn)
- [Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Approximate kNN search](https://www.elastic.co/docs/solutions/search/vector/knn/approximate-knn)
- [Elasticsearch known issues and version-specific license notes](https://www.elastic.co/docs/release-notes/elasticsearch/known-issues)
- [Learning to Rank](https://www.elastic.co/docs/solutions/search/ranking/learning-to-rank-ltr)
- [Machine Learning setup requirements](https://www.elastic.co/docs/explore-analyze/machine-learning/setting-up-machine-learning)

Phiên bản, subscription và giới hạn là một phần của thiết kế truy vấn. Kiểm tra chúng trước khi chọn API sẽ giúp tránh triển khai một giải pháp phụ thuộc capability chưa có, thiếu quyền hoặc vượt ngưỡng tài nguyên. Hãy ghi lại kết quả kiểm tra theo từng môi trường và lặp lại sau mỗi lần nâng cấp hoặc thay đổi deployment tier.
