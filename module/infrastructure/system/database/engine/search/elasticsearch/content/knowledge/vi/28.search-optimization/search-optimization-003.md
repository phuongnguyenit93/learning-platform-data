# Profile API và đọc chi phí các thành phần truy vấn

## 1. Vì sao cần Profile API?

Một truy vấn Elasticsearch có thể chậm vì nhiều nguyên nhân: query phải duyệt quá nhiều document, một nhánh bool query tốn công tính điểm, aggregation tạo nhiều bucket, fetch phải tải nhiều _source, hoặc một shard xử lý nặng hơn các shard còn lại.

Chỉ nhìn trường `took` trong search response không cho biết thành phần nào tiêu tốn thời gian. **Profile API** cung cấp thông tin thời gian ở mức thấp hơn cho từng thành phần trong quá trình thực thi Search API. Nó giúp xác định query tree, rewrite, collector, aggregation, rescore, fetch và một số bước DFS/kNN đang tiêu tốn công sức ở đâu.

Profile API là công cụ chẩn đoán. Nó thêm overhead đáng kể vào truy vấn và không đo toàn bộ thời gian end-to-end. Vì vậy, hãy dùng nó để hiểu tương quan chi phí giữa các thành phần, sau đó xác minh cải thiện bằng request bình thường và số liệu latency thực tế.

Bài học thuộc chương **Tối ưu tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Profile API giúp kết nối thiết kế query với cách Elasticsearch thực thi truy vấn trên Lucene.

Sau bài học, bạn có thể bật profiling cho một search request, đọc cấu trúc profile theo shard, phân biệt query time với collector và fetch, phân tích aggregation/rescore/DFS, nhận biết các giới hạn đo và xây quy trình tối ưu có thể kiểm chứng.

## 2. Bật profiling cho Search API

Bất kỳ request `_search` nào cũng có thể bật profiling bằng thuộc tính top-level `profile: true`:

```http
GET /orders/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "wireless noise cancelling headphones"
    }
  }
}
```

Elasticsearch trả về kết quả tìm kiếm bình thường cùng một trường `profile` chứa thông tin chẩn đoán. Profile không thay đổi ý nghĩa query hoặc thứ hạng kết quả; nó thêm instrumentation để ghi nhận các bước thực thi.

Có thể chỉ định index, alias hoặc data stream ở URL giống như Search API thông thường:

```http
POST /logs-app-prod/_search
{
  "profile": true,
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "service.name": "checkout"
          }
        }
      ],
      "must": [
        {
          "match": {
            "message": "payment declined"
          }
        }
      ]
    }
  }
}
```

Nếu request tìm kiếm qua nhiều index hoặc nhiều shard, response có profile cho từng shard tham gia truy vấn. Đây là lý do response có thể rất lớn.

### 2.1. Lọc bớt response khi điều tra

Có thể dùng URL parameter `filter_path` để lấy phần profile cần đọc:

```http
GET /orders/_search?filter_path=took,timed_out,_shards,profile.shards.id,profile.shards.searches.query,profile.shards.searches.rewrite_time,profile.shards.searches.collector,profile.shards.fetch
{
  "profile": true,
  "query": {
    "term": {
      "status": "pending"
    }
  }
}
```

Khi mới bắt đầu, nên lưu response đầy đủ để không bỏ mất phần có ích. Sau đó dùng `filter_path` để tập trung vào query, aggregation, rescore hoặc fetch.

Profile response có nhiều trường nội bộ. Không nên viết logic production phụ thuộc vào mọi tên class Lucene hoặc mọi trường trong `debug`, vì chi tiết này có thể thay đổi giữa các phiên bản.

Phần này áp dụng cho Search API dùng Query DSL. ES|QL có cơ chế profiling riêng; không gửi request ES|QL với giả định rằng `profile: true` của Search API sẽ cung cấp cùng cấu trúc profile.

## 3. Cấu trúc tổng thể của profile response

Phần quan trọng nằm trong `profile.shards`. Một cấu trúc rút gọn:

```json
{
  "took": 18,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 125,
      "relation": "eq"
    },
    "hits": []
  },
  "profile": {
    "shards": [
      {
        "id": "[node-id][orders][0]",
        "node_id": "node-id",
        "shard_id": 0,
        "index": "orders",
        "cluster": "(local)",
        "searches": [
          {
            "query": [],
            "rewrite_time": 12000,
            "collector": []
          }
        ],
        "aggregations": [],
        "fetch": {}
      }
    ]
  }
}
```

Các trường ở cấp response và profile trả lời những câu hỏi khác nhau:

| Trường | Câu hỏi |
|---|---|
| `took` | Elasticsearch báo thời gian xử lý search request ở mức request là bao nhiêu? |
| `timed_out` | Search có bị timeout không? |
| `_shards` | Bao nhiêu shard thành công, thất bại hoặc bị bỏ qua? |
| `hits` | Kết quả tìm kiếm là gì? |
| `profile.shards` | Từng shard thực thi query như thế nào? |

Profile không phải một con số tổng duy nhất. Nó là cây thông tin theo shard và theo thành phần. Cần đọc cấu trúc trước khi so sánh thời gian.

## 4. Mỗi shard có một profile riêng

Mỗi phần tử trong `profile.shards` đại diện cho một shard đã tham gia response. Các trường định danh thường gặp:

- `id`: định danh kết hợp node, index/cluster và shard.
- `node_id`: node thực thi shard.
- `shard_id`: số shard.
- `index`: index chứa shard.
- `cluster`: cluster thực thi; với local cluster có thể hiển thị `(local)`.

Với cross-cluster search, profile có thể cho biết shard thuộc remote cluster nào. Điều này hữu ích khi một truy vấn liên quan nhiều cluster.

Không gộp tất cả shard thành một dòng duy nhất ngay từ đầu. Hãy xem shard nào có query time, aggregation time hoặc fetch time nổi bật. Một shard chậm bất thường có thể là dấu hiệu dữ liệu phân bố lệch, shard quá lớn, node có tài nguyên khác biệt hoặc segment/cache khác nhau.

Một search request có thể tạo nhiều phần tử `searches` trên một shard. Ví dụ, global aggregation có thể cần một search bổ sung trên toàn bộ query scope. Vì vậy, không giả định mỗi shard luôn chỉ có một search object.

## 5. Các phần bên trong một shard profile

Một shard profile có thể chứa các thành phần sau:

| Thành phần | Nội dung |
|---|---|
| `searches[].query` | Cây query Lucene và thời gian thực thi từng node trong cây. |
| `searches[].rewrite_time` | Tổng thời gian rewrite query trên shard. |
| `searches[].collector` | Các collector điều phối scoring, top hits, count và aggregation. |
| `aggregations` | Cây profiling cho aggregation trên shard. |
| `rescore` | Thời gian và breakdown của rescorer nếu request dùng rescore. |
| `fetch` | Thời gian tải field/source cho các hit được trả về. |
| `dfs` | Thông tin giai đoạn DFS khi request sử dụng DFS hoặc kNN. |

Không phải request nào cũng có tất cả các phần này. Ví dụ, request `size: 0` thường không có fetch phase vì không cần tải document hits; request không có aggregation sẽ không có aggregation profile.

## 6. Đọc query tree: type, description và children

Một query profile thường có các trường:

- `type`: tên lớp query nội bộ của Lucene, ví dụ `BooleanQuery`, `TermQuery`, `PhraseQuery`.
- `description`: biểu diễn query theo cách Lucene giải thích, giúp nhận ra field và term.
- `time_in_nanos`: thời gian thực thi node query, bao gồm các node con.
- `breakdown`: thời gian của các thao tác cấp thấp và số lần gọi.
- `children`: các query con nếu có.

Ví dụ minh họa:

```json
{
  "type": "BooleanQuery",
  "description": "+status:pending +description:wireless",
  "time_in_nanos": 2400000,
  "breakdown": {
    "create_weight": 150000,
    "create_weight_count": 1,
    "build_scorer": 700000,
    "build_scorer_count": 2,
    "next_doc": 800000,
    "next_doc_count": 1200,
    "score": 250000,
    "score_count": 300
  },
  "children": [
    {
      "type": "TermQuery",
      "description": "status:pending",
      "time_in_nanos": 250000,
      "breakdown": {}
    },
    {
      "type": "TermQuery",
      "description": "description:wireless",
      "time_in_nanos": 900000,
      "breakdown": {}
    }
  ]
}
```

Các con số ở ví dụ chỉ minh họa cách đọc response, không phải benchmark hoặc ngưỡng hiệu năng.

Query tree giúp thấy một query DSL phức tạp được Lucene chuyển thành cấu trúc nào. Ví dụ `match` trên văn bản có thể được phân tích thành nhiều term và trở thành BooleanQuery chứa các TermQuery. Vì vậy, số node trong profile không nhất thiết bằng số object trong JSON request ban đầu.

## 7. Hiểu time_in_nanos và thời gian inclusive

`time_in_nanos` thường là thời gian của node query **bao gồm cả các node con**. Nếu một BooleanQuery có hai TermQuery children, thời gian của BooleanQuery đã bao gồm thời gian thực thi hai children.

Ví dụ:

| Node | time_in_nanos |
|---|---:|
| BooleanQuery | 2.400.000 |
| ├─ TermQuery status | 250.000 |
| └─ TermQuery description | 900.000 |

Không cộng ba giá trị này thành 3.550.000 ns. Làm như vậy sẽ đếm lặp thời gian của children vì nó đã nằm trong thời gian parent.

Search Profiler hiển thị các khái niệm tương tự dưới dạng:

- **Self time**: thời gian riêng của thành phần.
- **Total time**: thời gian của thành phần và tất cả children.

Nếu Total time cao nhưng Self time thấp, phần lớn chi phí nằm trong các thành phần con. Nếu Self time cao, bản thân query node đó có thể là nơi cần điều tra.

Các timing được đo theo nanosecond và có thể chịu ảnh hưởng của instrumentation. Hãy dùng để so sánh tương đối trong cùng một profile, không diễn giải thành thời gian chính xác của một request production.

## 8. Đọc breakdown của query

`breakdown` phân rã thời gian thành các thao tác nội bộ. Các trường thường gặp:

| Trường | Ý nghĩa khái quát |
|---|---|
| `create_weight` | Tạo Weight cho query trong Lucene. |
| `build_scorer` | Xây dựng scorer để duyệt và chấm điểm document. |
| `next_doc` | Tiến đến document khớp tiếp theo. |
| `advance` | Nhảy đến document có ID ít nhất bằng mục tiêu. |
| `score` | Tính điểm cho document. |
| `match` | Kiểm tra điều kiện match trong các query có hỗ trợ. |
| `shallow_advance` | Tiến scorer theo cách tối ưu mà chưa cần tính điểm đầy đủ. |
| `compute_max_score` | Tính giới hạn điểm tối đa phục vụ tối ưu top hits. |
| `count_weight` | Tạo cấu trúc hỗ trợ đếm match khi query dùng đường thực thi count. |

Tên trường cụ thể phụ thuộc query type và phiên bản. Một số trường có thể bằng 0 vì thao tác đó không được dùng trong đường thực thi hiện tại.

Không kết luận `next_doc` cao đồng nghĩa query luôn sai thiết kế. Nó có thể phản ánh số document cần duyệt; cần đối chiếu với số match, query selectivity, shard size và workload thực tế.

## 9. Các trường *_count nói lên điều gì?

Nhiều breakdown field có cặp `_count`, ví dụ:

```json
{
  "next_doc": 800000,
  "next_doc_count": 1200,
  "score": 250000,
  "score_count": 300
}
```

- `next_doc`: tổng thời gian đo cho thao tác tương ứng.
- `next_doc_count`: số lần thao tác được gọi.
- `score`: tổng thời gian tính điểm.
- `score_count`: số lần tính điểm.

Có thể dùng tỷ lệ thời gian trên số lần gọi như một gợi ý để so sánh hai query tương tự, nhưng không nên xem đó là latency độc lập của một document. Chi phí phụ thuộc cache, CPU, segment, số candidate và cách Lucene thực thi.

Một query có nhiều lần `next_doc` có thể đang duyệt nhiều document. Nếu `score_count` cao, hãy xem query có cần tính relevance cho mọi document hay có thể dùng filter context cho điều kiện chỉ cần đúng/sai.

## 10. Rewrite time

Lucene thực hiện quá trình **rewrite** để biến đổi query sang dạng thực thi phù hợp hơn. Query có thể được rewrite nhiều lần cho đến khi không còn thay đổi.

Rewrite có thể thực hiện các tối ưu như:

- Loại bỏ clause dư thừa.
- Rút gọn cấu trúc Boolean không cần thiết.
- Chuyển query đa term sang đường thực thi khác.
- Mở rộng hoặc chuẩn hóa query dựa trên metadata của index.

Profile ghi tổng thời gian rewrite trong `searches[].rewrite_time`. Đây là thời gian cộng dồn cho các query được rewrite trên shard.

Nếu rewrite time lớn, hãy xem query có wildcard, prefix, fuzzy, range hoặc nhiều term cần mở rộng hay không. Nhưng cần kiểm tra query type cụ thể và dữ liệu; không phải mọi query có rewrite đều là vấn đề hiệu năng.

Với kNN, phần lớn công việc tìm kiếm vector có thể được phản ánh trong DFS/rewrite profile. Không áp dụng cách diễn giải rewrite time của match query thông thường một cách máy móc cho kNN.

## 11. Collectors: điều phối kết quả và top hits

Collector là thành phần Lucene điều phối việc duyệt, scoring và thu thập document phù hợp. Profile hiển thị cây collector riêng với query tree.

Một số collector thường gặp:

| Collector / reason | Vai trò |
|---|---|
| `SimpleTopScoreDocCollector` / `search_top_hits` | Thu thập và sắp xếp các hit theo score; thường gặp trong search đơn giản. |
| `search_count` | Đếm document khớp mà không cần fetch source; thường gặp khi `size: 0`. |
| `QueryPhaseCollector` / `search_query_phase` | Kết hợp top hits, aggregation, post_filter, min_score hoặc terminate_after. |
| `aggregation` | Thu thập document cho các aggregation trong query scope. |
| `global_aggregation` | Chạy aggregation trên global scope thay vì query scope. |
| `search_timeout` | Collector có thể dừng thực thi khi request có timeout. |

Thời gian collector được tính và chuẩn hóa độc lập với query tree. Không cộng collector time với query time để tạo một con số tổng tự chế.

Nếu collector có thời gian lớn, xem request có nhiều top hits, sort, aggregation, post_filter hoặc global aggregation hay không. Với `size: 0`, collector có thể chỉ đếm kết quả và không fetch source.

## 12. Profiling aggregations

Nếu request có aggregation, mỗi shard có thể chứa cây `aggregations` với các trường:

- `type`: loại aggregator nội bộ.
- `description`: tên aggregation trong request hoặc mô tả nội bộ.
- `time_in_nanos`: thời gian tổng của aggregation node.
- `breakdown`: thời gian và số lần gọi các bước như initialize, collect, build leaf collector, build aggregation.
- `debug`: một số thông tin chuyên sâu về chiến lược thực thi và bucket.

Ví dụ response rút gọn:

```json
{
  "type": "StringTermsAggregator",
  "description": "by_brand",
  "time_in_nanos": 1800000,
  "breakdown": {
    "initialize": 12000,
    "initialize_count": 1,
    "build_leaf_collector": 200000,
    "build_leaf_collector_count": 2,
    "collect": 900000,
    "collect_count": 5000,
    "build_aggregation": 500000,
    "build_aggregation_count": 1
  },
  "debug": {
    "total_buckets": 45,
    "built_buckets": 45
  }
}
```

Các giá trị chỉ để minh họa. Thời gian aggregation node bao gồm children, nên cũng không cộng parent với child.

Các breakdown giúp xác định chi phí ở giai đoạn thu thập document hay xây kết quả aggregation. Tuy nhiên, Profile API hiện không cung cấp timing cho reduce phase của aggregation ở coordinating node. Nếu aggregation response chậm, profile từng shard có thể không giải thích toàn bộ chi phí cuối cùng.

Trường `debug` là thông tin chuyên sâu, có thể thay đổi giữa phiên bản và loại aggregation. Không xây dashboard hoặc alert ổn định dựa trên một debug key cụ thể nếu chưa kiểm tra tương thích phiên bản.

## 13. Rescore profile

Nếu request dùng rescorer, shard profile có thể có phần `rescore`. Mỗi phần tử mô tả một rescorer:

- `type`: loại rescorer.
- `description`: query hoặc model được dùng để rescore.
- `time_in_nanos`: thời gian rescore.
- `breakdown`: các bước chi tiết nếu loại rescorer hỗ trợ.
- `debug`: thông tin như `window_size` hoặc trạng thái timeout.

Ví dụ rescore bằng query:

```http
GET /products/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "wireless headphones"
    }
  },
  "rescore": {
    "window_size": 100,
    "query": {
      "rescore_query": {
        "match": {
          "brand_description": "studio audio"
        }
      }
    }
  }
}
```

Rescore chỉ áp dụng trên một cửa sổ top document của mỗi shard. Nếu rescore time cao, kiểm tra `window_size`, độ phức tạp của rescore query và số document phải tính lại.

Các query được rescorer chạy cũng xuất hiện trong phần query profile sau query chính. Thời gian query con này đã được tính trong `rescore.time_in_nanos`; không cộng lại cả hai nếu muốn tính tổng.

## 14. Fetch phase: chi phí tải document

Query phase tìm các document phù hợp và xác định top hits. Fetch phase tải dữ liệu cần trả về cho các hits đó.

Profile fetch có thể hiển thị:

- `load_stored_fields`: thời gian tải stored fields.
- `load_source`: thời gian tải `_source`.
- `next_reader`: chuyển reader/segment.
- Các child như `FetchSourcePhase`, `StoredFieldsPhase`, `FetchFieldsPhase`.

Ví dụ:

```json
{
  "type": "fetch",
  "time_in_nanos": 750000,
  "breakdown": {
    "load_stored_fields": 280000,
    "load_stored_fields_count": 20,
    "load_source": 350000,
    "load_source_count": 20
  },
  "debug": {
    "stored_fields": ["_id", "_routing", "_source"]
  }
}
```

Nếu fetch chiếm tỷ lệ đáng kể:

- Giảm `size` nếu giao diện không cần nhiều hit.
- Chỉ trả các field ứng dụng thực sự sử dụng.
- Cân nhắc `_source` filtering khi document có source lớn.
- Tránh trả nested object hoặc payload lớn không cần thiết.
- Kiểm tra stored fields và mapping trước khi thay đổi cách lưu.

Không mặc định tắt `_source`. Nhiều tính năng như update, reindex và ứng dụng cần source document. Hãy đo kích thước dữ liệu thực tế và đánh giá tác động trước khi đổi mapping.

## 15. DFS và profiling kNN

Profile response có thể có phần `dfs` khi request sử dụng:

1. `search_type=dfs_query_then_fetch` trên index có nhiều shard.
2. Request chứa phần `knn`.

Với `dfs_query_then_fetch`, DFS thu thập term statistics để tính relevance với thông tin toàn cục hơn giữa các shard. Profile có thể cho thấy chi phí thu thập term và collection statistics.

Ví dụ:

```http
GET /products/_search?search_type=dfs_query_then_fetch
{
  "profile": true,
  "query": {
    "match": {
      "description": "wireless headphones"
    }
  }
}
```

Với kNN, profile đặt phần tìm kiếm vector trong DFS và rewrite. Có thể thấy `vector_operations_count` để biết số phép toán vector được thực hiện. Đối với kNN, rewrite time có thể đại diện phần lớn chi phí tìm kiếm vector; hãy đọc đúng nhánh `dfs.knn` thay vì chỉ nhìn query tree thông thường.

Không bật `dfs_query_then_fetch` chỉ vì thấy DFS trong profile. Đây là một search type có trade-off về chi phí và relevance, cần đánh giá trên dữ liệu nhiều shard.

## 16. So sánh thời gian giữa các shard

Một index nhiều shard có thể trả về profile cho từng shard. Khi so sánh:

- Xác định shard có query time cao nhất.
- Xác định shard có aggregation hoặc fetch time bất thường.
- So sánh cùng loại query node giữa các shard.
- Kiểm tra số document và segment của shard nếu profile cho thấy một shard khác biệt.
- Xem shard có nằm trên node bận hoặc storage chậm hay không.

Không cộng tổng thời gian shard rồi coi đó là wall-clock latency của request. Các shard có thể thực thi song song trên nhiều node. Tổng cumulative shard time có thể lớn hơn nhiều so với thời gian người dùng chờ.

Trong Kibana Search Profiler, trường cumulative time là tổng thời gian các shard riêng lẻ; nó không nhất thiết bằng thời gian thực tế để query trả về. Nếu shard nằm trên cùng node và thực thi tuần tự, wall-clock có thể gần cumulative time hơn.

Một shard có thời gian cao hơn các shard khác là manh mối để kiểm tra data skew, shard size, node load hoặc placement. Nó chưa tự chứng minh nguyên nhân gốc.

## 17. Profile time không phải request latency

Profile API không đo mọi thành phần của search request. Những chi phí có thể không được phản ánh đầy đủ gồm:

- Network latency giữa client, coordinating node và data nodes.
- Thời gian request chờ trong search thread pool queue.
- Thời gian merge kết quả shard trên coordinating node.
- Một số công việc như xây dựng global ordinals.
- Reduce phase của aggregations.
- Suggestions profiling hiện chưa được cung cấp.

Ngoài ra, instrumentation có thể làm thay đổi đường thực thi và vô hiệu hóa một số tối ưu Lucene không phù hợp để profile.

Vì vậy:

- Không so sánh `took` của request profile với latency của request không profile như hai phép đo tương đương.
- Không dùng profile làm SLI/SLO latency production.
- Không kết luận query nhanh chỉ vì tổng `time_in_nanos` thấp.
- Không kết luận query chậm chỉ vì profile có nhiều node.

Hãy dùng APM, client-side latency, slow logs, node stats và thread pool metrics để hiểu thời gian end-to-end.

## 18. Search Profiler trong Kibana

Search Profiler biến profile JSON thành giao diện trực quan:

1. Mở Kibana.
2. Vào Developer Tools.
3. Chọn Search Profiler.
4. Chọn index hoặc data stream cần tìm kiếm.
5. Dán query JSON vào editor.
6. Nhấn Profile.
7. Xem cây query, shard, thời gian self/total và aggregation profile.
8. Mở View details để xem breakdown cấp thấp.

Search Profiler giúp đọc query tree và aggregation dễ hơn so với xem JSON thô. Nó không thay đổi giới hạn đo của Profile API.

Search Profiler cũng có thể hiển thị JSON profile đã lưu trước đó. Điều này hữu ích khi cần điều tra một query chỉ chậm vào giờ cao điểm: ứng dụng có thể lưu response profile từ một lần chẩn đoán được kiểm soát, rồi mở lại trong Kibana mà không chạy lại query.

Cumulative time trong giao diện là tổng thời gian các shard; không coi nó là wall-clock latency nếu shard chạy song song.

## 19. Quy trình profiling có thể lặp lại

Một quy trình tối ưu nên có baseline, giả thuyết, thay đổi và phép đo xác minh.

1. **Tìm query chậm**: dùng APM, application logs hoặc search slow log để xác định request có vấn đề.
2. **Lưu query gốc**: giữ nguyên URL, body, routing, preference, size, sort và filter.
3. **Đo baseline không profile**: chạy nhiều lần với workload đại diện, ghi p50/p95/p99 và error rate.
4. **Profile một request đại diện**: bật `profile: true` trong môi trường phù hợp, không tạo tải profile lớn trên production.
5. **Đọc theo shard**: xem query, rewrite, collector, aggregation, rescore và fetch.
6. **Đặt giả thuyết**: ví dụ nhiều document phải score, aggregation nhiều bucket hoặc fetch source lớn.
7. **Thay đổi một yếu tố**: mapping, query structure, filter, aggregation, size hoặc shard strategy.
8. **Đo lại không profile**: dùng cùng workload và điều kiện gần giống baseline.
9. **So sánh relevance**: kiểm tra số hit, thứ hạng, aggregation và nghiệp vụ có thay đổi không.
10. **Ghi lại kết quả**: lưu query, profile response, phiên bản, dữ liệu và số đo trước/sau.

Không tối ưu chỉ để giảm một con số trong profile nếu latency thực tế hoặc chất lượng tìm kiếm không cải thiện.

## 20. Đọc chi phí của một bool query

Ví dụ request:

```http
GET /orders/_search
{
  "profile": true,
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-42"
          }
        },
        {
          "term": {
            "status": "paid"
          }
        }
      ],
      "must": [
        {
          "match": {
            "description": "wireless accessory"
          }
        }
      ],
      "should": [
        {
          "term": {
            "priority": "high"
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Khi đọc profile:

- Xem BooleanQuery có bao nhiêu children.
- Xác định query nào tạo nhiều scorer hoặc tốn nhiều `next_doc`.
- Kiểm tra query văn bản được rewrite thành bao nhiêu term.
- Phân biệt filter clause và scoring clause trong query tree.
- Xem collector có phải thu thập top hits và score không.

Filter context không tính relevance score cho điều kiện đó, nhưng điều này không bảo đảm filter luôn miễn phí. Chi phí còn phụ thuộc số document, mapping, cache và cách Lucene thực thi.

Nếu điều kiện chỉ cần đúng/sai, đặt trong filter context có thể tránh tính score không cần thiết. Nếu thứ hạng cần tín hiệu relevance, giữ query trong scoring context và đánh giá kết quả.

## 21. Đọc chi phí aggregation và fetch trong cùng request

Ví dụ:

```http
GET /orders/_search
{
  "profile": true,
  "size": 10,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Có ba vùng cần đọc:

1. **Query**: chi phí tìm document có status paid.
2. **Aggregations**: chi phí thu thập document và xây bucket theo region, tính sum.
3. **Fetch**: chi phí tải 10 document trả về.

Nếu aggregation time cao, kiểm tra số document được thu thập, cardinality của field, số bucket, sub-aggregations và mapping. Nếu fetch time cao, kiểm tra kích thước source, số hits và fields cần trả về.

Với request chỉ cần aggregation, thử `size: 0` để tránh fetch top hits không cần thiết. Đừng làm vậy nếu giao diện cũng cần document hits.

## 22. Dùng Profile cùng slow log và node statistics

Profile trả lời câu hỏi “bên trong shard, thành phần nào tiêu tốn thời gian?”. Các công cụ khác trả lời phần còn thiếu:

| Công cụ | Mục đích |
|---|---|
| Query logging | Trên Stack Preview 9.4+, ghi thời gian end-to-end do Elasticsearch đo cho request tìm kiếm, cùng query, index, outcome và shard counts. Hiện không khả dụng trên Serverless. |
| Search slow log | Ghi nhận query/fetch chậm ở cấp shard theo ngưỡng cấu hình; vẫn là lựa chọn khi query logging chưa khả dụng và cho slow log của indexing. |
| APM hoặc client metrics | Đo latency mà ứng dụng thực sự quan sát, bao gồm network và retry. |
| Nodes Stats API | Quan sát search thread pool, search contexts, cache, indexing và tài nguyên node. |
| Index Stats API | Quan sát search count/time, query cache, request cache và shard-level statistics. |
| Cluster Health / CAT APIs | Kiểm tra shard placement, trạng thái cluster và mất cân bằng. |
| Kibana Search Profiler | Trực quan hóa profile JSON theo query tree và shard. |

Query logging là tính năng Stack Preview từ 9.4 theo tài liệu hiện hành; kiểm tra release/deployment trước khi dùng. Query logging ghi ở coordinating node và đo thời gian request do Elasticsearch quan sát, nên không bao gồm toàn bộ network latency phía client. Search slow log vẫn hữu ích để phân biệt query phase với fetch phase ở từng shard.

Ví dụ lấy node search statistics:

```http
GET /_nodes/stats/indices,thread_pool/search
```

Lấy index statistics:

```http
GET /orders/_stats/search,query_cache,request_cache
```

Các số liệu stats thường là counter hoặc tổng tích lũy từ lúc node/index khởi động. Cần lấy hai snapshot theo thời gian và tính delta phù hợp; không đọc một counter tổng như latency của một request.

## 23. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| Tổng query node times là thời gian search | Parent time đã gồm children; không cộng các cấp của query tree. |
| Collector time có thể cộng thẳng với query time | Collector và query được tính độc lập, không thể ghép thành một tổng chính xác. |
| Tổng thời gian các shard bằng latency người dùng | Shard có thể chạy song song; cumulative time không phải wall-clock. |
| Profile bao gồm network và queue | Profile không đo network overhead hoặc thời gian chờ queue. |
| Profile đo hết aggregation | Reduce phase của aggregation hiện không có profiling timing. |
| Profile không làm thay đổi hiệu năng | Instrumentation tạo overhead đáng kể và có thể vô hiệu một số tối ưu. |
| Profile JSON là schema ổn định | Các trường nội bộ, đặc biệt `debug`, có thể thay đổi theo phiên bản. |
| Query node có time cao là nguyên nhân gốc | Cần đối chiếu mapping, data distribution, shard, workload và số đo ngoài profile. |
| `size: 0` luôn làm query nhanh | Nó bỏ fetch hits nhưng aggregation/count vẫn có thể tốn chi phí lớn. |
| kNN chỉ cần xem query tree | Phần lớn chi phí kNN có thể xuất hiện trong DFS/rewrite profile. |

## 24. Bài tập thực hành

**Bài 1 — Bật Profile.** Thuộc tính nào cần thêm vào body của Search API?

*Đáp án:* `"profile": true` ở cấp cao nhất của search request.

**Bài 2 — Shard profile.** Vì sao response có nhiều phần tử trong `profile.shards`?

*Đáp án:* Mỗi phần tử đại diện cho một shard tham gia truy vấn.

**Bài 3 — Inclusive time.** Parent BooleanQuery có 2.4 ms và hai children có 0.25 ms, 0.9 ms. Có cộng cả ba thành 3.55 ms không?

*Đáp án:* Không. Parent time đã bao gồm children.

**Bài 4 — Rewrite.** `rewrite_time` đo điều gì?

*Đáp án:* Tổng thời gian Lucene rewrite các query trên shard trước/để chuẩn bị đường thực thi.

**Bài 5 — Collector.** Collector `search_count` thường xuất hiện trong trường hợp nào?

*Đáp án:* Khi request chỉ cần đếm số document khớp, thường là `size: 0`, không fetch source hits.

**Bài 6 — Aggregation.** Vì sao Profile không giải thích toàn bộ latency của một aggregation request?

*Đáp án:* Profile có timing aggregation trên shard nhưng không cung cấp timing reduce phase ở coordinating node; còn có thể có chi phí ngoài phạm vi profiling.

**Bài 7 — Fetch.** Nếu fetch profile cao, cần xem xét những gì?

*Đáp án:* Số hits, kích thước `_source`, stored fields và số field ứng dụng thực sự cần.

**Bài 8 — Rescore.** Vì sao không cộng rescore time với query time của các query con do rescorer chạy?

*Đáp án:* Các query con cũng được liệt kê trong query profile và thời gian của chúng đã nằm trong rescore time.

**Bài 9 — Cumulative time.** Tổng thời gian shard trong Search Profiler có luôn bằng thời gian người dùng chờ không?

*Đáp án:* Không. Shard có thể chạy song song; cumulative time là tổng shard time, không phải wall-clock.

**Bài 10 — Overhead.** Có nên bật Profile API cho mọi request production không?

*Đáp án:* Không. Profile tạo overhead đáng kể và là công cụ chẩn đoán; dùng có kiểm soát trên request đại diện.

**Bài 11 — kNN.** Vì sao cần xem `dfs.knn` và `rewrite_time` khi profile vector search?

*Đáp án:* kNN chạy trong DFS phase và phần lớn công việc có thể xuất hiện ở rewrite; profile còn có thể cung cấp `vector_operations_count`.

**Bài 12 — Kết hợp công cụ.** Profile không cho biết network latency. Nên dùng thêm nguồn nào?

*Đáp án:* APM/client-side latency, slow logs, node statistics và thread pool metrics.

## 25. Tài liệu tham khảo

- [Elastic — Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): cấu trúc profile, query, collector, rewrite, aggregation, rescore, fetch, DFS/kNN, overhead và giới hạn.
- [Elastic — Search Profiler](https://www.elastic.co/docs/explore-analyze/query-filter/tools/search-profiler): giao diện Kibana để trực quan hóa profile response, shard và query tree.
- [Elastic — Tune Elasticsearch for search speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed): hướng dẫn tối ưu search request, query, shard, cache và Search Profiler.
- [Elastic — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): request parameters, query body, profile và response.
- [Elastic — Query logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs): ghi thời gian request tìm kiếm, query text, outcome và shard counts; lưu ý trạng thái Preview/availability.
- [Elastic — Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs): ghi nhận query/fetch chậm ở cấp shard và indexing operations.
- [Elastic — Slow log settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log): ngưỡng query/fetch và cấu hình slow log theo index.
- [Elastic — Nodes stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): quan sát node-level search, thread pool và tài nguyên.
- [Elastic — Index stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): thống kê hoạt động search, cache và index.

**Ghi nhớ:** Profile API cho thấy chi phí thực thi bên trong từng shard, nhưng không đo toàn bộ latency end-to-end. Đọc query tree theo nguyên tắc parent time đã gồm children, collector độc lập với query, aggregation reduce không được đo và shard cumulative time không phải wall-clock. Dùng Profile để tìm giả thuyết, sau đó xác minh bằng request không profile, APM/slow log và workload thực tế.

