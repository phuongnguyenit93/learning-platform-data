# Hai pha query và fetch trong tìm kiếm phân tán

## 1. Vì sao một truy vấn Elasticsearch phải làm việc với nhiều shard?

Trong ứng dụng thương mại điện tử, người dùng nhập **“tai nghe không dây”** và mong nhận 10 sản phẩm phù hợp nhất. Nhưng dữ liệu sản phẩm có thể được chia thành nhiều *primary shard*, mỗi shard lại có một hoặc nhiều *replica*. Elasticsearch không thể giả định tất cả document nằm trong một Lucene index duy nhất.

Elasticsearch giải bài toán tìm kiếm phân tán bằng cách để một **coordinating node** điều phối nhiều shard, thu nhận kết quả cục bộ và trả về một danh sách chung. Với kiểu tìm kiếm thông dụng, hoạt động được mô tả bằng **hai pha logic: query phase và fetch phase**.

- **Query phase:** tìm những document khớp điều kiện, tính điểm hoặc khóa sắp xếp, chọn các hit tốt nhất trên từng shard và hợp nhất thứ tự toàn cục.
- **Fetch phase:** dựa vào danh sách hit đã chọn, lấy nội dung của các document cần trả về, xử lý các thành phần như `_source`, stored fields và highlight rồi dựng phản hồi.

Hai pha này giúp hệ thống chỉ cần chuyển **thông tin xếp hạng gọn nhẹ** từ nhiều shard ở bước đầu; phần nội dung document thường chỉ được lấy cho những hit cuối cùng. Đây là một nền tảng cho việc mở rộng full-text search, Query DSL, relevance scoring và cả truy vấn tìm kiếm hỗn hợp trên hệ thống phân tán.

Bài thuộc chương **Kiến trúc phân tán** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Kiến thức được dùng trực tiếp khi thiết kế truy vấn, đọc kết quả từ REST API hoặc Java/Spring Data Elasticsearch, tối ưu shard và phân trang, chẩn đoán truy vấn chậm. Những cơ chế bảo mật, snapshot/restore và vector search chỉ được nhắc đến tại điểm liên quan đến quy trình tìm kiếm.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đường đi của một yêu cầu `_search` qua coordinating node và các shard.
2. Phân biệt metadata hit trong query phase với nội dung document trong fetch phase.
3. Giải thích cách Elasticsearch chọn Top-K trên từng shard và hợp nhất thành kết quả toàn cục.
4. Nhận biết tác động của shard-local scoring, `dfs_query_then_fetch`, aggregation, phân trang và partial shard failures.
5. Đo và tối ưu chi phí query/fetch theo triệu chứng thực tế.

## 2. Các thành phần tham gia một yêu cầu tìm kiếm

Một **index** được phân thành các **primary shard**. Mỗi shard là một Lucene index có inverted index, segment và dữ liệu phục vụ tìm kiếm. Một **replica shard** là bản sao của primary shard, có thể phục vụ yêu cầu đọc và tăng tính sẵn sàng. Các bản sao cùng một shard tạo thành một *shard group*.

Khi client gọi `GET /products/_search`, node nhận request đóng vai trò **coordinating node** cho chính request đó. Nó xác định tập shard cần tìm, gửi tác vụ đến các shard liên quan, kết hợp kết quả và trả JSON về client. Coordinating node có thể là node được cấu hình chuyên cho điều phối hoặc là node khác có khả năng tiếp nhận yêu cầu.

Ví dụ một index có 3 primary shard và mỗi shard có một replica:

```text
                     HTTP /_search
                          |
                          v
                    [Client node]
                   Coordinating node
                          |
            +-------------+-------------+
            |             |             |
            v             v             v
      Shard group 0   Shard group 1   Shard group 2
      P0      R0      P1      R1      P2      R2
       \      /        \      /        \      /
        chọn 1          chọn 1          chọn 1
         bản sao         bản sao         bản sao
            |             |             |
            +------+------+-------------+
                   Query results
                          |
               Merge / chọn global Top-K
                          |
                 Fetch từ shard chứa hit
                          |
                    JSON response
```

**Một request search thông thường chọn một bản sao khả dụng của mỗi shard cần truy vấn**, có thể là primary hoặc replica; không gửi đồng thời đến cả primary và mọi replica để rồi cộng kết quả trùng nhau. Việc chọn bản sao chịu ảnh hưởng của cơ chế phân phối truy vấn, độ sẵn sàng, adaptive replica selection và tham số như `preference`. Nó không có nghĩa primary luôn dành cho ghi còn replica chỉ dành cho đọc.

Nếu search nhiều index hoặc qua alias, tập shard cần truy vấn là hợp của các shard liên quan. Cơ chế routing, lọc shard trước truy vấn và các tối ưu nội bộ có thể giảm số shard thực sự phải chạy phần tìm kiếm.

### Phân biệt hai loại “ID”

Trong query phase, Lucene dùng **doc ID nội bộ** của từng shard/segment để định vị hit. Doc ID này không phải `_id` ứng dụng gửi khi lập chỉ mục. Kết quả phối hợp phải giữ được **shard nguồn cùng tham chiếu document nội bộ**, để fetch phase lấy đúng document. Sau fetch, phản hồi REST thường hiển thị `_index`, `_id`, `_score` và `_source`.

Không nên lưu Lucene doc ID để tìm document về sau: nó là chi tiết nội bộ, có thể thay đổi khi segment merge hoặc searcher thay đổi. Client nghiệp vụ nên dựa vào `_index`, `_id` và khóa nghiệp vụ ổn định.

## 3. Toàn cảnh hai pha query và fetch

Giả sử truy vấn tìm 5 sản phẩm phù hợp nhất trên 4 shard:

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Coordinating node
    participant S0 as Shard 0
    participant S1 as Shard 1
    participant S2 as Shard 2
    participant S3 as Shard 3
    C->>N: _search (query, size=5)
    par Query phase
        N->>S0: Chạy query, lấy local Top-K
        N->>S1: Chạy query, lấy local Top-K
        N->>S2: Chạy query, lấy local Top-K
        N->>S3: Chạy query, lấy local Top-K
    end
    S0-->>N: Hit refs, scores, sort values
    S1-->>N: Hit refs, scores, sort values
    S2-->>N: Hit refs, scores, sort values
    S3-->>N: Hit refs, scores, sort values
    Note over N: Merge và chọn global Top-5
    par Fetch phase (shard có hit được chọn)
        N->>S0: Fetch hit được chọn
        N->>S2: Fetch hit được chọn
    end
    S0-->>N: Source/fields/highlight
    S2-->>N: Source/fields/highlight
    N-->>C: Hits theo thứ tự toàn cục
```

Sơ đồ cho thấy một tình huống mà global Top-5 chỉ nằm trên shard 0 và shard 2, nên fetch không nhất thiết diễn ra ở tất cả shard. Trong thực tế, dữ liệu phân bố trên shard nào thì fetch sẽ được gửi đến shard chứa các hit cuối cùng.

Tên **query then fetch** mô tả chiến lược mặc định của API search. Elasticsearch có những bước tối ưu bổ sung như kiểm tra shard có khả năng khớp (*can-match/pre-filter*), giảm kết quả từng đợt, rescoring, hoặc các pha bổ sung cho kiểu search đặc biệt. Do đó **hai pha là mô hình logic chính**, không phải cam kết rằng mọi request nội bộ chỉ có đúng hai lần trao đổi mạng.

## 4. Query phase: từ điều kiện tìm kiếm đến Top-K toàn cục

### 4.1. Coordinating node chọn các shard và phát yêu cầu

Client gửi Query DSL, ví dụ:

```http
GET /shop-products/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "match": {
      "name": "tai nghe không dây"
    }
  }
}
```

Coordinating node giải quyết tên `shop-products` thành index/alias đích, xác định shard cần truy vấn rồi chọn bản sao khả dụng cho mỗi shard. Nếu có điều kiện routing, tập shard có thể được thu hẹp.

### 4.2. Mỗi shard chạy truy vấn trên Lucene index cục bộ

Shard thực hiện các công việc phù hợp với Query DSL:

- Xác định document khớp với từ khóa, bộ lọc và các điều kiện Boolean.
- Dùng inverted index hoặc các cấu trúc tìm kiếm phù hợp để truy xuất candidate; lọc/sort có thể dùng doc values.
- Tính `_score` nếu cần relevance scoring; hoặc tính khóa sort nếu sắp xếp theo giá, ngày tạo, độ ưu tiên...
- Tạo **danh sách hit tốt nhất cục bộ**, kèm tham chiếu doc nội bộ, điểm và sort values.
- Thu thập các kết quả tổng hợp cho aggregation nếu request có `aggs`; phần này sẽ được giảm/hợp nhất sau đó.

Mỗi shard chỉ nhìn thấy dữ liệu đã khả kiến với searcher của nó. Nếu document mới được ghi nhưng chưa refresh, query phase thường chưa tìm thấy document ấy dù Get API theo `_id` đã có thể đọc được.

### 4.3. Mỗi shard trả bao nhiêu candidate?

Với cách phân trang `from` và `size`, coordinator cần xác định đủ hit để bỏ qua `from` kết quả đầu và trả `size` hit tiếp theo. Vì vậy mỗi shard thường phải chuẩn bị **tối đa khoảng `from + size` hit tốt nhất cục bộ**. Đây là lý do deep pagination tốn CPU và bộ nhớ trên nhiều shard.

Ví dụ `from=2000`, `size=20` trên 5 shard có thể khiến mỗi shard cần giữ tới 2020 candidate trước khi coordinator chọn 20 hit cuối. Tài nguyên thực tế còn phụ thuộc tối ưu nội bộ, trường sort, cách query và dữ liệu; không nên diễn giải thành công thức tính bộ nhớ chính xác.

### 4.4. Coordinating node merge kết quả toàn cục

Khi nhận danh sách Top-K cục bộ, coordinating node hợp nhất theo tiêu chí sort. Mặc định tìm kiếm có tính điểm sẽ ưu tiên `_score` cao hơn; nếu request có `sort` thì áp dụng thứ tự trường tương ứng.

Ở bước này, coordinator đã biết **hit nào nằm trong trang kết quả cần trả**, nhưng phần nội dung đầy đủ của document có thể chưa được nạp.

Nếu không chỉ định sort ổn định và có nhiều hit đồng điểm, thứ tự giữa các shard hoặc bản sao có thể không ổn định. Khi cần phân trang nhất quán, dùng một khóa sort tường minh có tie-breaker duy nhất, tốt nhất kết hợp Point in Time (PIT) với `search_after`.

## 5. Ví dụ số: ba shard cùng tranh vị trí Top-3

Giả sử `size=3`, `from=0` và các shard đã tính được điểm tương đồng như bảng sau. **Các điểm là số minh họa**, không phải kết quả BM25 tính từ một index thật.

| Shard | Candidate | Điểm `_score` | Thứ hạng cục bộ |
|---|---|---:|---:|
| Shard 0 | Sản phẩm A | 8.0 | 1 |
| Shard 0 | Sản phẩm B | 5.0 | 2 |
| Shard 1 | Sản phẩm C | 9.2 | 1 |
| Shard 1 | Sản phẩm D | 7.6 | 2 |
| Shard 2 | Sản phẩm E | 8.8 | 1 |
| Shard 2 | Sản phẩm F | 4.0 | 2 |

Query phase diễn ra như sau:

1. Mỗi shard chạy cùng điều kiện tìm kiếm, lập thứ tự candidate của shard đó.
2. Shard 0 trả A/B, shard 1 trả C/D, shard 2 trả E/F cùng score và tham chiếu hit.
3. Coordinator merge thành **C (9.2), E (8.8), A (8.0), D (7.6), B (5.0), F (4.0)**.
4. Với `size=3`, chỉ **C, E, A** được chọn làm global Top-3.
5. Fetch phase chỉ cần tải nội dung của C từ shard 1, E từ shard 2 và A từ shard 0.

Sơ đồ:

```text
Shard 0: [A:8.0] [B:5.0] ---\
Shard 1: [C:9.2] [D:7.6] ----+--> COORDINATOR
Shard 2: [E:8.8] [F:4.0] ---/      Merge & giữ Top-3
                                        |
                                        v
                                 C:9.2 E:8.8 A:8.0
                                        |
                         +--------------+--------------+
                         |              |              |
                      Fetch C        Fetch E        Fetch A
                         |              |              |
                         +--------------+--------------+
                                        |
                                  Trả 3 hits
```

**Điểm mấu chốt:** coordinator **không cần tải `_source` của cả sáu candidate** chỉ để so sánh score. Nhưng nó vẫn phải thu nhận đủ metadata xếp hạng từ các shard để quyết định ba hit cuối.

Nếu chọn `sort: [{"price":"asc"}]` thay vì sort theo `_score`, coordinator merge dựa trên giá và các sort value, không dựa vào bảng score trên.

## 6. Fetch phase: lấy nội dung của các hit đã được chọn

Fetch phase bắt đầu sau khi coordinator đã có danh sách hit thắng cuộc. Nó nhóm các tham chiếu hit theo shard và gửi yêu cầu lấy dữ liệu cần thiết tới những shard ấy. Shard trả nội dung cho đúng các hit được chỉ định, sau đó coordinator khôi phục thứ tự toàn cục đã chọn và dựng `hits.hits` trong phản hồi.

Tùy request, fetch có thể bao gồm:

| Thành phần | Ví dụ | Tác động |
|---|---|---|
| `_source` | JSON gốc của sản phẩm | Trả trường nghiệp vụ phục vụ UI/API; có thể tốn I/O và băng thông nếu document lớn. |
| `stored_fields` | Trường được cấu hình store riêng | Chỉ dùng được như mong muốn nếu mapping có stored fields phù hợp. |
| `docvalue_fields` | Giá hoặc thời gian cần lấy theo doc values | Có thể tránh lấy toàn bộ `_source` cho một số use case đọc field. |
| Highlight | Đánh dấu từ “tai nghe” trong tên/mô tả | Có thể cần phân tích nội dung và tốn CPU đáng kể. |
| `script_fields` / runtime fields | Giá trị tính từ dữ liệu | Có thể tăng chi phí trên mỗi hit được lấy. |
| `inner_hits` | Các phần tử nested hoặc parent/child liên quan | Có thể làm fetch phức tạp và tốn thêm tài nguyên. |

Kết quả một hit thường có cấu trúc:

```json
{
  "_index": "shop-products-v1",
  "_id": "sku-1001",
  "_score": 8.0,
  "_source": {
    "sku": "sku-1001",
    "name": "Tai nghe không dây",
    "price": 1290000
  }
}
```

Ở ví dụ trên, `_score=8.0` chỉ mang tính minh họa. Khi chạy thật, điểm phụ thuộc nội dung index, analyzer, thống kê term và cấu hình scoring.

### Nếu không cần nội dung document thì sao?

Request có thể dùng `"_source": false` khi chỉ cần metadata hit, hoặc chọn các trường với `_source` filtering. Việc lọc field giúp giảm kích thước phản hồi; tuy nhiên **source filtering không nhất thiết loại bỏ thao tác đọc/phân giải toàn bộ `_source` từ lưu trữ**. Nếu ứng dụng cần tối ưu I/O nghiêm ngặt, hãy đánh giá mapping, doc values, stored fields và profile thực tế.

Nếu đặt `"size": 0`, request không trả hit document trong `hits.hits`, nên không cần fetch `_source` của các hit. Đây là mẫu thường gặp cho dashboard chỉ cần aggregation.

## 7. Thực hành REST API: quan sát query, fetch và thứ tự kết quả

Ví dụ dùng Kibana Dev Tools hoặc REST client trên cluster thử nghiệm. Để có nhiều shard ngay trên máy học tập, tạo index với 3 primary shard và 0 replica. Trong production, số shard và replica phải chọn dựa trên khối lượng dữ liệu, hiệu năng và yêu cầu sẵn sàng; đừng sao chép cấu hình lab này vào production.

### Bước 1 — Tạo index ba shard

```http
PUT /shop-products-query-fetch-lab
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" }
    }
  }
}
```

### Bước 2 — Nạp document với Bulk

```http
POST /shop-products-query-fetch-lab/_bulk?refresh=wait_for
{"index":{"_id":"sku-1001"}}
{"sku":"sku-1001","name":"Tai nghe không dây chống ồn","category":"headphone","price":1290000}
{"index":{"_id":"sku-1002"}}
{"sku":"sku-1002","name":"Tai nghe Bluetooth thể thao","category":"headphone","price":590000}
{"index":{"_id":"sku-1003"}}
{"sku":"sku-1003","name":"Tai nghe có dây cho máy tính","category":"headphone","price":190000}
{"index":{"_id":"sku-1004"}}
{"sku":"sku-1004","name":"Loa Bluetooth không dây","category":"speaker","price":850000}
{"index":{"_id":"sku-1005"}}
{"sku":"sku-1005","name":"Hộp đựng tai nghe","category":"accessory","price":120000}
```

Bulk API nhận **NDJSON**: mỗi dòng action và dòng document là một đối tượng JSON độc lập, không đặt trong JSON array. Nội dung truyền thực tế phải kết thúc bằng ký tự newline. Kiểm tra `errors` và các `items` trong phản hồi để chắc tất cả thao tác thành công.

### Bước 3 — Xem shard được phân bổ trên node nào

```http
GET /_cat/shards/shop-products-query-fetch-lab?v

GET /shop-products-query-fetch-lab/_search_shards
```

`_cat/shards` giúp đọc cấu hình phân bổ; `_search_shards` cho thấy shard mà search có thể nhắm tới. Trên cluster một node, cả ba primary shard có thể cùng nằm ở node ấy; chúng vẫn là ba Lucene index độc lập, nhưng ví dụ không tạo ra chi phí mạng giữa các node như production nhiều node.

### Bước 4 — Chạy truy vấn Top-3

```http
GET /shop-products-query-fetch-lab/_search?search_type=query_then_fetch
{
  "from": 0,
  "size": 3,
  "track_total_hits": true,
  "_source": ["sku", "name", "price"],
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "sku": "asc" }
  ],
  "highlight": {
    "fields": {
      "name": {}
    }
  }
}
```

Quan sát `hits.hits` và ghi lại:

1. `_index`, `_id`, `_score`, `sort` của từng hit.
2. `_source` và `highlight` được trả cho các hit thuộc trang kết quả.
3. `hits.total.value` thể hiện tổng số document khớp nếu `track_total_hits=true`, còn số phần tử trong `hits.hits` bị giới hạn bởi `size=3`.
4. `_shards.total`, `_shards.successful`, `_shards.failed` để biết yêu cầu có hoàn tất trên các shard mục tiêu hay không.

Không nên dự đoán cứng thứ tự hoặc điểm cụ thể của ví dụ: dữ liệu được phân bố theo routing và điểm BM25 phụ thuộc thống kê term, analyzer, cách sắp xếp.

### Bước 5 — Truy vấn không lấy document

```http
GET /shop-products-query-fetch-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Request vẫn tìm trên các shard và tính aggregation, nhưng `hits.hits` không chứa document vì `size=0`. Nó giúp phân biệt **query/reduce** với việc fetch nội dung của hit.

## 8. Scoring cục bộ và biến thể DFS query then fetch

### 8.1. Vì sao cùng truy vấn có thể được chấm điểm khác nhau giữa các shard?

Kiểu scoring thông dụng của Elasticsearch là BM25. Một phần thông tin liên quan đến term/document frequency được tính từ dữ liệu tìm kiếm. Trong chiến lược **`query_then_fetch`** mặc định, thống kê dùng để chấm điểm chủ yếu nằm trong phạm vi shard. Nếu dữ liệu giữa các shard phân bố lệch mạnh, IDF cục bộ có thể khác nhau, khiến điểm so sánh giữa shard không hoàn toàn tương đương với phép tính trên một chỉ mục hợp nhất.

Ví dụ: shard A có rất ít document chứa “elasticsearch”, shard B gần như document nào cũng chứa từ này. Cùng một lần xuất hiện từ, đóng góp điểm có thể khác nhau do tần suất từ trên từng shard. Tác động thường rõ hơn với tập dữ liệu rất nhỏ hoặc bị phân bố không cân đối.

### 8.2. `dfs_query_then_fetch` làm gì?

Elasticsearch hỗ trợ `search_type=dfs_query_then_fetch` để thực hiện bước **distributed frequency search (DFS)** thu thập thống kê term/document liên quan trên các shard trước khi query phase xếp hạng. Điều này giúp việc tính score dựa trên thống kê mang tính toàn cục hơn.

```http
GET /shop-products-query-fetch-lab/_search?search_type=dfs_query_then_fetch
{
  "size": 3,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
```

| Đặc điểm | `query_then_fetch` | `dfs_query_then_fetch` |
|---|---|---|
| Trạng thái | Mặc định cho tìm kiếm phổ biến | Chỉ dùng khi yêu cầu rõ |
| Thống kê phục vụ tính điểm | Chủ yếu lấy từ từng shard | Thu thập thông tin DFS qua các shard tham gia |
| Chi phí mạng/độ trễ | Thường thấp hơn | Thêm công việc/round trip trước khi truy vấn chính |
| Khi cân nhắc | Đa số truy vấn ứng dụng | Tập dữ liệu nhỏ, shard lệch phân bố và độ chính xác scoring liên shard quan trọng |

DFS không bảo đảm tài liệu “luôn đúng thứ hạng” theo nghĩa nghiệp vụ. Nó không giải quyết analyzer sai, mapping không đúng, tín hiệu ranking không hợp lý, shard failure hay sự thiếu nhất quán của ghi đang chờ refresh. Thông thường nên bắt đầu bằng `query_then_fetch` và chỉ đo thử DFS khi có bằng chứng lệch score liên shard.

### 8.3. Query theo trường sort không nhất thiết cần score

Nếu request sắp xếp theo `created_at`, `price` hoặc một trường `keyword`, Elasticsearch có thể tối ưu đường thực thi khác với truy vấn xếp theo `_score`. Không nên bật `track_scores` vô điều kiện khi không cần trả score: tính score có thể có thêm chi phí.

Điều này cũng giải thích vì sao phân trang ổn định cần trường sort rõ ràng, nhất là khi nhiều document đồng điểm.

## 9. Aggregation chạy ở đâu trong mô hình phân tán?

Không phải mọi dữ liệu sinh trong query phase đều là Top-K document. Khi request có `aggs`, mỗi shard còn thu thập các giá trị, bucket hoặc thống kê cục bộ và trả cấu trúc tổng hợp trung gian. Coordinating node kết hợp chúng để tạo aggregation toàn cục.

Ví dụ yêu cầu:

```http
GET /shop-products-query-fetch-lab/_search
{
  "size": 0,
  "aggs": {
    "count_by_category": {
      "terms": {
        "field": "category",
        "size": 5
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

Về mặt khái niệm:

```text
Shard 0 -> bucket counts, sum/count cho avg ---\
Shard 1 -> bucket counts, sum/count cho avg ----> Coordinator
Shard 2 -> bucket counts, sum/count cho avg ---/       |
                                                       v
                                                  Reduce aggs
                                                       |
                                           buckets + average_price
```

**Aggregation không phụ thuộc vào việc fetch `_source` cho từng hit**. Do đó `size=0` thường thích hợp cho dashboard. Tuy vậy, một số aggregation như `terms` có thể cần chọn top bucket cục bộ trước khi reduce; kết quả theo mặc định có thể mang tính xấp xỉ trong các tình huống có nhiều bucket phân tán. `cardinality` cũng dùng thuật toán xấp xỉ. Không nên nghĩ rằng có merge nghĩa là mọi phép tổng hợp đều chính xác tuyệt đối.

Nếu request vừa có hit vừa có aggregation, hai loại dữ liệu được xử lý chung trong một search request nhưng có các phần công việc khác nhau: **top hits có fetch**, còn aggregation chủ yếu thu thập và reduce ở các shard/coordinator.

## 10. Deep pagination làm query phase đắt như thế nào?

### 10.1. `from + size` càng lớn, mỗi shard giữ càng nhiều candidate

Ví dụ:

```http
GET /shop-products-query-fetch-lab/_search
{
  "from": 9000,
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Request hợp lệ khi cửa sổ kết quả nằm trong giới hạn của index, nhưng với ba shard, mỗi shard có thể phải giữ tới 9020 hit cục bộ để coordinator chỉ trả 20 hit cuối cùng. Đó là nguyên nhân phần **query/merge** có thể tốn nhiều tài nguyên trong khi **fetch** cuối chỉ lấy 20 document.

Mặc định, Elasticsearch đặt `index.max_result_window=10000`. Vì vậy `from=10000`, `size=20` thường bị từ chối nếu chưa đổi setting. Tăng giới hạn này không giải quyết nguyên nhân tốn tài nguyên.

### 10.2. `search_after` và Point in Time (PIT)

Để duyệt nhiều trang lớn, dùng `search_after` theo các giá trị sort của hit cuối trang trước. Kết hợp **PIT** để cố định một góc nhìn tìm kiếm trong thời gian phân trang, tránh việc refresh làm thay đổi dữ liệu giữa các trang.

Ví dụ mở PIT:

```http
POST /shop-products-query-fetch-lab/_pit?keep_alive=1m
```

Giả sử API trả về `id` của PIT. Dùng ID đó để tìm trang đầu:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID_TU_PHAN_HOI>",
    "keep_alive": "1m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Với PIT, Elasticsearch cung cấp thêm tie-breaker `_shard_doc` để duyệt ổn định. Trên trang kế tiếp, thêm `"search_after": [...]` bằng **nguyên mảng `sort` của hit cuối trang trước** và tiếp tục dùng PIT ID mới nhất nếu response có thay đổi. Không tự đoán giá trị `_shard_doc` hoặc dùng `_id` trực tiếp làm trường sort khi chưa có mapping hỗ trợ.

PIT giữ một search view ổn định nhưng có chi phí lưu giữ segment/tài nguyên; nên chọn `keep_alive` vừa đủ, quản lý vòng đời và đóng PIT khi hoàn tất. PIT không có nghĩa là kết quả sẽ tự bao gồm những document mới ghi sau lúc mở PIT.

### 10.3. Khi nào không nên phân trang hàng chục nghìn hit?

Đối với giao diện tìm kiếm người dùng cuối, thường chỉ cần vài trang đầu. Nếu bài toán là xuất toàn bộ dữ liệu, hãy dùng cách duyệt phù hợp với workload, có kiểm soát `size`, PIT và `search_after`, hoặc quy trình batch riêng. Tránh đồng nhất “xuất toàn bộ document” với “xếp hạng relevance sâu hàng triệu kết quả”.

## 11. Trạng thái NRT, lỗi shard và tính nhất quán của phản hồi

### 11.1. Hai pha không biến nhiều shard thành một transaction

Mỗi shard có searcher và chu kỳ refresh của riêng nó. Khi coordinator phát query đến các shard, chúng có thể đang nhìn thấy các thời điểm khả kiến khác nhau. Query then fetch nhằm tìm và hợp nhất kết quả, **không tạo snapshot giao dịch toàn index** hoặc đảm bảo tất cả thay đổi trên các shard xuất hiện cùng lúc.

Ví dụ đơn hàng mới nằm trên shard 0, lịch sử thanh toán cập nhật trên shard 2. Nếu một thay đổi đã refresh còn thay đổi kia chưa, search có thể phản ánh trạng thái pha trộn giữa các shard. PIT giúp ổn định góc nhìn đọc cho chuỗi request, nhưng không phải giao dịch ACID của hệ nguồn.

### 11.2. Phải đọc `_shards` và `timed_out`

Phản hồi search thường có dạng:

```json
{
  "took": 17,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 5,
      "relation": "eq"
    },
    "hits": []
  }
}
```

Đây là JSON rút gọn minh họa một request `size=0` với 5 document khớp, không phải kết quả cố định của lab.

- `_shards.total`: số shard thuộc phạm vi xử lý của request.
- `_shards.successful`, `failed`, `skipped`: trạng thái xử lý ở mức shard.
- `timed_out`: request có vượt giới hạn thời gian được xét hay không.
- `took`: thời gian Elasticsearch báo cho việc xử lý search; khác với thời gian end-to-end đo ở client qua network.
- `hits.total.relation`: có thể là `eq` hoặc `gte` tùy cách thu thập tổng hit, đặc biệt khi vượt ngưỡng đếm chính xác mặc định.

Tùy cấu hình và tùy request, Elasticsearch có thể trả kết quả **một phần** khi một số shard lỗi. Đối với tác vụ cần đủ mọi shard, cân nhắc tham số `allow_partial_search_results=false` và xử lý lỗi thay vì chấp nhận dữ liệu thiếu.

```http
GET /shop-products-query-fetch-lab/_search?allow_partial_search_results=false
{
  "size": 10,
  "query": {
    "match_all": {}
  }
}
```

Ngay cả khi mọi shard thành công, kết quả vẫn tuân theo NRT visibility và có thể thay đổi theo refresh; không nên xem `failed=0` là bảo đảm dữ liệu “mới nhất” theo transaction của hệ thống khác.

## 12. Các yếu tố làm query phase và fetch phase chậm

| Triệu chứng | Pha thường liên quan | Nguyên nhân nên kiểm tra |
|---|---|---|
| Query lọc nhiều điều kiện hoặc full-text phức tạp mất nhiều thời gian | Query | Analyzer/query DSL, số document khớp, tổ hợp Boolean, script, shard quá tải. |
| `from` rất lớn, `size` nhỏ nhưng truy vấn vẫn chậm | Query + merge | Mỗi shard giữ `from+size` candidate; coordinator phải merge nhiều kết quả. |
| Aggregation nhiều bucket chậm dù `size=0` | Query + reduce | Cardinality cao, bucket lớn, số shard, giới hạn memory/circuit breaker. |
| Query chỉ trả ID nhanh nhưng lấy cả document chậm | Fetch | `_source` lớn, storage I/O, giải nén, số hit, chuyển dữ liệu qua network. |
| Bật highlight làm latency tăng mạnh | Fetch | Phân tích/đánh dấu văn bản dài, nhiều field hoặc nested hits. |
| Search trên nhiều index/shard nhỏ chậm | Điều phối + query | Fan-out lớn, overhead từng shard, quá nhiều small shards. |
| CPU và heap coordinating node cao | Merge/reduce + fetch assembly | Deep pagination, aggregation lớn, lượng hit/response lớn, nhiều search đồng thời. |
| Cùng query latency dao động khi replica khác nhau | Shard execution | Tải node, cache, segment, lựa chọn replica, mạng, GC. |

Để có chẩn đoán đúng, bắt đầu bằng so sánh một số request:

1. `size=0` với cùng query để ước lượng chi phí matching/aggregation không cần trả hit.
2. `size=10, "_source":false` để tách phần băng thông/nội dung trả về ở mức tương đối.
3. `size=10` với `_source` và highlight thực tế để xem chi phí fetch tăng thêm.
4. `from=0` so với `from` lớn để nhận diện vấn đề deep pagination.

**Đây chỉ là phép phân lập nguyên nhân theo hành vi**, vì Elasticsearch có thể tối ưu khác nhau khi thay đổi `size`, field và cache. Không thể suy từ chênh lệch thời gian giữa hai request rằng toàn bộ phần còn lại chính xác bằng “thời gian fetch”.

### Search Profile API

Thêm `"profile": true` vào request để xem breakdown hoạt động thực thi truy vấn tại shard:

```http
GET /shop-products-query-fetch-lab/_search
{
  "profile": true,
  "size": 3,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
```

Profile API rất hữu ích để nhận ra thành phần query/aggregation đắt tiền, nhưng **không phải công cụ đo đầy đủ mọi độ trễ từ client, queue, network, coordination và fetch**. Kết hợp với search slow logs, node stats, chỉ số heap/CPU/I/O, dashboard và đo latency từ ứng dụng. Profile có overhead nên chỉ bật có kiểm soát khi chẩn đoán.

### Tối ưu thường có lợi hơn việc tăng cấu hình mù quáng

- **Giảm fan-out:** truy vấn đúng index/alias, tận dụng routing nếu dữ liệu được thiết kế cho routing, tránh wildcard quét toàn cluster.
- **Giảm chi phí query:** dùng `filter` cho điều kiện không cần tính điểm, chọn mapping `keyword`/`date`/numeric phù hợp, giới hạn số bucket aggregation và tránh script đắt tiền nếu có cấu trúc index tốt hơn.
- **Giảm chi phí sort/merge:** bỏ deep pagination bằng PIT + `search_after`; đặt `size` vừa đủ; dùng trường sort có doc values và tie-breaker ổn định.
- **Giảm chi phí fetch:** không trả toàn bộ trường không dùng, tránh highlight lớn trên nhiều hit, kiểm tra kích thước `_source`, giới hạn số inner hits.
- **Quản lý shard:** cân đối kích thước và số lượng shard; quá nhiều shard nhỏ làm tăng overhead điều phối, còn shard quá lớn có thể gây tắc nghẽn công việc tại shard.
- **Đo tải thực tế:** theo dõi p95/p99, số shard được quét, trường sort, kích thước response và thời gian từ phía client, thay vì chỉ nhìn một giá trị `took`.

## 13. Tích hợp REST và Java: nhận diện điều gì diễn ra ở server

Trong Java API Client, người viết code chỉ gửi một request `search`; việc chia và hợp nhất query/fetch được Elasticsearch thực hiện phía server:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

// client là ElasticsearchClient đã cấu hình.
// Product là class/record nghiệp vụ ánh xạ với _source.
SearchResponse<Product> response = client.search(s -> s
        .index("shop-products-query-fetch-lab")
        .size(10)
        .query(q -> q.match(m -> m
                .field("name")
                .query("tai nghe"))),
    Product.class
);

for (Hit<Product> hit : response.hits().hits()) {
    System.out.println(
        hit.index() + "/" + hit.id() + " score=" + hit.score()
    );
    Product product = hit.source();
    // Hiển thị product cho người dùng, nếu _source được trả.
}
```

Khác biệt giữa `_id` và `_source` vẫn hiện diện ở client: `hit.id()` là metadata, còn `hit.source()` là đối tượng nghiệp vụ được deserialize từ nội dung fetch. Java API Client không yêu cầu ứng dụng tự gửi query/fetch tới từng shard.

Với Spring Data Elasticsearch, repository hoặc `ElasticsearchOperations` cũng xây dựng request tìm kiếm đến cluster. Mapping và query DSL quyết định nội dung query; Elasticsearch vẫn điều phối hai pha phía server. Khi điều tra truy vấn chậm, cần xem cả request DSL mà thư viện phát sinh và chỉ số cluster.

### Một số trường hợp không khớp mô hình “hai pha đơn giản”

- **`dfs_query_then_fetch`:** thêm bước thu thập thống kê term trước query.
- **Aggregation và `size=0`:** có bước collect/reduce nhưng hầu như không fetch hit.
- **kNN/vector search:** retrieval có thể gồm candidate selection, rescore và xử lý riêng cho approximate/exact search; cách thực hiện chi tiết thay đổi theo API/phiên bản, nhưng ý tưởng lấy dữ liệu cho các hit cuối vẫn hữu ích.
- **Cross-cluster search:** việc phối hợp còn có thể diễn ra giữa nhiều cluster, làm tăng ý nghĩa của mạng và chiến lược minimize round trips.
- **PIT, async search, rescore, collapse/inner hits:** bổ sung trạng thái hoặc công đoạn ngoài sơ đồ khái quát.

Do đó hãy dùng mô hình query/fetch để **hiểu đường đi của dữ liệu và điểm phát sinh chi phí**, đồng thời kiểm tra API/phiên bản cụ thể khi phân tích trường hợp đặc biệt.

## 14. Bài tập tình huống

Một dịch vụ tìm kiếm sản phẩm có 8 primary shard và 1 replica mỗi shard. Nhóm phát triển gặp các vấn đề sau:

1. **Query trang 1 nhanh, trang 500 chậm:** với `from=9980`, `size=20`, giải thích vì sao query phase rất đắt dù fetch chỉ lấy 20 sản phẩm. Đề xuất PIT + `search_after`.
2. **Bật highlight thì latency tăng:** mô tả tác vụ phát sinh trong fetch phase. Thử giảm field highlight và giới hạn số hit.
3. **Lúc tìm “tai nghe”, score giữa shard có vẻ khác nhau:** giải thích BM25 với thống kê cục bộ và khi nào nên đo thử `dfs_query_then_fetch`.
4. **Dashboard aggregation chậm dù `size=0`:** chỉ ra vì sao bỏ fetch document không làm query/reduce aggregation biến mất.
5. **Search trả dữ liệu thiếu nhưng không có HTTP error:** chỉ ra cách đọc `_shards.failed`, `timed_out`, cách xử lý partial search và phân biệt với dữ liệu chưa refresh.
6. **Có hai replica nhưng kết quả trả gấp đôi:** nhận định có đúng không? Giải thích vì sao search chọn một bản sao từ mỗi shard group thay vì cộng hit của primary và replica.

### Câu hỏi tự kiểm tra

1. Query phase trả về thông tin nào để coordinator hợp nhất global Top-K? Tại sao chưa cần chuyển toàn bộ `_source`?
2. Khi `size=10` và có 50 shard, có phải fetch 500 document không? Phân biệt số candidate được xét và số hit cuối.
3. Vì sao kết quả của `_search` có thể chưa thấy document vừa ghi dù Get API đã thấy?
4. `_score` giữa hai shard luôn dùng thống kê toàn index hay không? DFS thay đổi điều gì và đánh đổi gì?
5. Sự khác nhau giữa `hits.total.value` và số phần tử trong `hits.hits`?
6. Khi nào nên dùng `allow_partial_search_results=false`? Cài đặt này có đảm bảo snapshot xuyên shard không?
7. Vì sao deep pagination làm coordinating node và các shard chịu tải, ngay cả khi kết quả cuối có ít document?
8. Khi `size=0` và có aggregation, hệ thống còn phải làm những bước nào?

## 15. Những ý chính cần ghi nhớ

| Phần | Câu hỏi cốt lõi | Sản phẩm chủ yếu |
|---|---|---|
| Shard selection | Search cần chạy trên shard nào, bản sao nào? | Danh sách shard/copy mục tiêu. |
| Query phase | Document nào khớp, score/sort ra sao? | Candidate và metadata xếp hạng cục bộ. |
| Coordinator merge | Hit nào thực sự thuộc trang kết quả toàn cục? | Tham chiếu hit thắng cuộc theo thứ tự chung. |
| Fetch phase | Cần trả về những nội dung gì cho các hit đó? | `_source`, fields, highlight và metadata hit. |
| Reduce aggregation | Các thống kê/bucket cục bộ kết hợp ra sao? | Aggregation toàn cục với đặc tính độ chính xác của từng loại. |

**Kết luận:** Elasticsearch mở rộng tìm kiếm bằng cách chạy phần truy vấn gần dữ liệu trên từng shard, **hợp nhất kết quả xếp hạng ở coordinating node**, rồi **fetch nội dung cho các hit được chọn**. Hiểu hai pha giúp giải thích vì sao nhiều shard, deep pagination, scoring, aggregation, highlight, source loading và shard failure ảnh hưởng đến latency và chất lượng phản hồi khác nhau. Đây là nền tảng để sử dụng Query DSL, tối ưu tìm kiếm và tích hợp Elasticsearch hiệu quả trong Java/Spring Boot.
