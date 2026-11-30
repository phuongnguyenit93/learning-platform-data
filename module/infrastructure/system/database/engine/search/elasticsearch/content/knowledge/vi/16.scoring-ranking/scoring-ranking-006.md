# Rescore một tập ứng viên và đánh đổi độ trễ trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Điểm và xếp hạng** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Elasticsearch lập chỉ mục document và tìm kiếm bằng Query DSL, analyzer, relevance scoring, aggregation và vector search. Khi hệ thống có hàng triệu document, việc chạy một phép xếp hạng phức tạp trên mọi document phù hợp có thể tốn CPU và làm tăng độ trễ. Một chiến lược thường dùng là **two-phase retrieval**: truy vấn đầu tiên tìm một tập ứng viên đủ rộng, sau đó một bước **rescore** tính lại điểm và sắp xếp kỹ hơn trên một phần nhỏ các ứng viên đầu bảng.

Bài học tập trung vào **Rescore API** và cách điều chỉnh `window_size` để cân bằng chất lượng xếp hạng với latency. Bạn sẽ học cách:

1. Phân biệt retrieval ở query phase với rescoring ở giai đoạn tiếp theo.
2. Hiểu `window_size` là số document đầu bảng được rescore **trên từng shard**.
3. Dùng query rescorer với `match_phrase`, `slop`, `query_weight`, `rescore_query_weight` và `score_mode`.
4. Thiết kế query đầu tiên có recall cao, sau đó dùng truy vấn chính xác hơn để cải thiện precision.
5. Nhận biết giới hạn: rescore không tìm thêm document nằm ngoài tập ứng viên đã được query phase chọn.
6. Đánh giá ảnh hưởng của số shard, pagination, sort và nhiều bước rescore.
7. Đo candidate recall, Precision@k, MRR/nDCG và latency P50/P95/P99.
8. Tích hợp rescore trong Java/Spring Boot và vận hành an toàn.

> **Nguyên tắc cốt lõi:** Query phase quyết định document nào trở thành ứng viên. Rescore chỉ điều chỉnh điểm/thứ tự của một cửa sổ ứng viên đầu bảng trên mỗi shard. Cửa sổ quá nhỏ có thể bỏ lỡ tài liệu liên quan; cửa sổ quá lớn làm tăng công việc rescoring và độ trễ.

## 2. Vì sao cần rescoring?

Một hệ thống tìm kiếm sản phẩm có thể dùng `multi_match` trên tên và mô tả, kết hợp filter theo danh mục, tồn kho và tenant. Query phase cần nhanh và đủ rộng để tìm được phần lớn tài liệu liên quan.

Sau đó, một query đắt hơn có thể đánh giá chính xác hơn:

- Cụm từ trong tên sản phẩm có đúng thứ tự không?
- Những từ quan trọng có nằm gần nhau không?
- Tên sản phẩm có khớp tốt hơn mô tả không?
- Một cụm từ chính xác có đáng được ưu tiên hơn các term rời rạc không?

Ví dụ người dùng tìm:

~~~text
tai nghe bluetooth chống ồn
~~~

Query phase dùng OR để tìm các document có một số term phù hợp. Rescore phase dùng `match_phrase` trên `name` để ưu tiên document có cụm từ gần với câu tìm kiếm.

### 2.1. Hai giai đoạn truy hồi

~~~mermaid
flowchart TD
    Q["Query người dùng"] --> FIRST["Query phase: truy vấn rộng, nhanh"]
    FIRST --> CAND["Top candidates trên từng shard"]
    CAND --> WINDOW["Giới hạn window_size"]
    WINDOW --> SECOND["Rescore phase: query chính xác hơn"]
    SECOND --> MERGE["Coordinator tổng hợp kết quả"]
    MERGE --> RANK["Danh sách xếp hạng cuối"]
    RANK --> OUT["Search response"]
~~~

- **Query phase:** chạy truy vấn chính, áp dụng analyzer, filter và tính score ban đầu.
- **Candidate window:** mỗi shard giữ một số document đầu bảng theo score ban đầu.
- **Rescore phase:** chạy truy vấn bổ sung trên những candidate đó, kết hợp điểm mới với điểm cũ.
- **Final ranking:** kết quả đã được rescore được đưa vào bước tổng hợp và trả về client.

Rescore phù hợp khi query bổ sung đắt hơn query đầu tiên, nhưng có giá trị rõ ràng khi áp dụng lên một tập nhỏ.

### 2.2. So sánh với các cách tính điểm khác

| Cơ chế | Phạm vi áp dụng | Mục tiêu |
|---|---|---|
| Query phase thông thường | Tất cả document phù hợp với query | Retrieval và scoring cơ sở |
| `rescore` | Top `window_size` document trên từng shard | Tinh chỉnh ranking sau retrieval |
| `function_score` | Các document khớp query con | Kết hợp score với function/feature |
| `script_score` | Các document khớp query con | Tính score bằng script, có thể tốn tài nguyên |
| `rank_feature` | Document có feature được lập chỉ mục | Tăng/giảm score theo tín hiệu xếp hạng |
| `constant_score` | Document khớp filter | Gán điểm cố định |
| Sort theo field | Tập document đã khớp | Xếp theo giá, thời gian, popularity hoặc field khác |

`rescore` không thay thế query phase. Nó là bước xếp hạng lại candidate sau khi retrieval đã tạo tập ứng viên.

## 3. Candidate generation: query phase phải có recall đủ cao

Rescore chỉ có thể cải thiện thứ hạng của những document đã nằm trong candidate window. Nếu query đầu tiên quá chặt và không đưa một tài liệu liên quan vào tập ứng viên, rescore không thể tự tìm tài liệu đó từ toàn index.

Vì vậy, query phase nên ưu tiên **candidate recall**:

- Dùng `match`/`multi_match` với operator và `minimum_should_match` hợp lý.
- Đưa điều kiện nghiệp vụ bắt buộc vào `bool.filter`.
- Tránh yêu cầu phrase chính xác ở giai đoạn đầu nếu mục tiêu là thu thập candidate rộng.
- Đảm bảo analyzer tạo term phù hợp với cách người dùng nhập.
- Kiểm tra query không loại nhầm document do filter, tenant, trạng thái hoặc khoảng thời gian.

Ví dụ query phase:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth chống ồn",
            "fields": ["name^3", "description"],
            "type": "best_fields",
            "operator": "or",
            "minimum_should_match": "2<-25% 9<-3"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 3000000 } } }
      ]
    }
  },
  "size": 10
}
~~~

Query trên có thể trả nhiều document liên quan một phần. Đó là chủ đích của candidate generation. Phrase query chính xác sẽ được dùng ở bước rescore để nâng những document có tên phù hợp hơn.

### 3.1. Filter phải nằm trong giai đoạn đầu

Nếu `category`, `available`, `tenant_id` hoặc quyền truy cập là điều kiện bắt buộc, đặt chúng trong `bool.filter` của query phase. Rescore không nên được dùng để thay thế authorization hoặc điều kiện nghiệp vụ.

Rescore query chỉ đánh giá candidate; nó không làm cho một document bị loại khỏi query phase trở nên hợp lệ. Backend phải tự xây dựng filter tenant/owner từ security context đã xác thực.

### 3.2. Candidate recall và final ranking là hai phép đo khác nhau

- **Candidate Recall@W:** tỷ lệ tài liệu liên quan có mặt trong candidate window trước rescoring.
- **Precision@k / Recall@k cuối:** chất lượng danh sách sau khi rescore.
- **MRR/nDCG:** chất lượng thứ tự của kết quả cuối.

Nếu candidate recall thấp, tăng độ phức tạp của rescore thường không giải quyết được nguyên nhân. Hãy sửa query phase hoặc tăng candidate window trước.

## 4. Rescore API và `window_size`

Rescore được khai báo ở cấp cao nhất của Search API, cùng cấp với `query`, `sort`, `aggs` và các thành phần search request khác.

Cấu trúc tổng quát:

~~~json
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth"
    }
  },
  "rescore": {
    "window_size": 100,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": "tai nghe bluetooth"
        }
      }
    }
  }
}
~~~

### 4.1. `window_size` là cửa sổ theo từng shard

`window_size` xác định số document đầu bảng trên **mỗi shard** được đưa vào rescoring. Đây không phải tổng số document của toàn cluster và cũng không phải `size` của response.

Ví dụ cluster có 4 shard và `window_size: 100`:

- Mỗi shard có thể đưa tối đa 100 candidate vào rescore nếu có đủ hit.
- Toàn cluster có thể có tới khoảng 400 candidate được rescoring.
- Sau đó coordinator tổng hợp và trả về số hit theo `from`/`size`.

Số thực tế phụ thuộc số document khớp ở mỗi shard. Đây là lý do không thể nhìn `window_size: 100` rồi kết luận toàn cluster chỉ xử lý 100 document ở bước này.

### 4.2. `size` và `window_size` khác nhau

| Tham số | Ý nghĩa |
|---|---|
| `size` | Số hit client yêu cầu nhận trong response |
| `from` | Vị trí bắt đầu của trang kết quả |
| `window_size` | Số candidate đầu bảng mỗi shard được rescore |

Ví dụ `size: 10`, `window_size: 100` có nghĩa client lấy 10 kết quả cuối, còn mỗi shard có thể rescore 100 candidate trước khi coordinator chọn kết quả.

Nếu đặt `window_size` bằng 10, query rescore có thể chỉ xem một cửa sổ rất nhỏ trên mỗi shard. Những document có score ban đầu thấp hơn sẽ không được nâng hạng bởi rescore dù phrase query có thể rất phù hợp.

### 4.3. Chọn window quá nhỏ hoặc quá lớn

| Cấu hình | Lợi ích | Rủi ro |
|---|---|---|
| Window rất nhỏ | Ít document phải rescore, chi phí thấp | Candidate liên quan có thể nằm ngoài cửa sổ |
| Window vừa phải | Cân bằng chất lượng và độ trễ | Cần benchmark theo dữ liệu |
| Window lớn | Tăng cơ hội đưa candidate phù hợp vào rescoring | Tăng CPU, memory/work và latency |
| Window quá lớn | Ít lợi ích bổ sung khi candidate recall đã bão hòa | Query bổ sung gần như chạy trên quá nhiều document |

Hãy chỉ định `window_size` tường minh trong production để tránh phụ thuộc vào default của phiên bản hoặc vô tình thay đổi hành vi khi nâng cấp.

## 5. Query rescorer: dùng `match_phrase` để tinh chỉnh ranking

Query rescorer là dạng rescore phổ biến. Nó nhận một query phụ trong `rescore_query`, cùng các tham số để kết hợp score.

Ví dụ:

~~~http
GET /catalog-products/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth chống ồn",
      "fields": ["name^3", "description"],
      "type": "best_fields",
      "operator": "or"
    }
  },
  "rescore": {
    "window_size": 100,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": {
            "query": "tai nghe bluetooth chống ồn",
            "slop": 1
          }
        }
      },
      "query_weight": 0.7,
      "rescore_query_weight": 1.5,
      "score_mode": "total"
    }
  },
  "size": 10
}
~~~

Giải thích:

- Query đầu tiên tìm ứng viên trên `name` và `description`.
- `window_size: 100` cho phép rescore tối đa 100 candidate trên mỗi shard.
- `match_phrase` đánh giá cụm từ trong `name`.
- `slop: 1` cho phép một mức dịch chuyển vị trí token theo semantics của phrase query.
- `query_weight: 0.7` điều chỉnh trọng số score gốc.
- `rescore_query_weight: 1.5` điều chỉnh trọng số score của query rescore.
- `score_mode: total` kết hợp các score có trọng số theo phép cộng.

Tài liệu có cụm từ gần với query trong tên sản phẩm có thể được nâng hạng so với tài liệu chỉ chứa các term rời rạc trong mô tả.

### 5.1. Phrase query không đồng nghĩa exact string

`match_phrase` phân tích query và xét vị trí token. Nó không so sánh nguyên văn cả chuỗi JSON. Hành vi phụ thuộc analyzer, stopword, synonym, position increment và `slop`.

Nếu cần exact match trên mã hoặc chuỗi định danh, dùng field `keyword` và query phù hợp; không dùng rescore phrase để thay thế kiểm tra exact value.

### 5.2. Chọn rescore query đủ chính xác

Rescore query nên bổ sung tín hiệu mà query phase chưa đánh giá tốt. Ví dụ:

- `match_phrase` trên `name` để ưu tiên cụm từ chính xác.
- `match_phrase` trên `title` với `slop` nhỏ để tăng ưu tiên cụm gần nhau.
- `multi_match` trên một field quan trọng hơn.
- `bool` kết hợp phrase, term và các tín hiệu phù hợp.

Không nên lặp lại y hệt query phase mà không có lý do; nếu hai giai đoạn đánh giá cùng tín hiệu, rescore có thể chỉ thay đổi scale score mà không cải thiện thứ hạng.

## 6. Trọng số và `score_mode`

Query rescorer có hai trọng số quan trọng:

- `query_weight`: trọng số của score từ query phase.
- `rescore_query_weight`: trọng số của score từ rescore query.

`score_mode` xác định cách kết hợp hai score sau khi tính trọng số.

| `score_mode` | Ý nghĩa khái quát | Khi cân nhắc |
|---|---|---|
| `total` | Cộng các score có trọng số | Muốn giữ tín hiệu gốc và cộng tín hiệu phrase |
| `multiply` | Nhân các score | Muốn hai tín hiệu cùng ảnh hưởng mạnh tới kết quả |
| `avg` | Lấy giá trị trung bình theo cách kết hợp của API | Muốn cân bằng hai score |
| `max` | Chọn score lớn hơn | Muốn giữ tín hiệu mạnh nhất |
| `min` | Chọn score nhỏ hơn | Muốn kết quả chịu ràng buộc bởi tín hiệu thấp hơn |

Ví dụ `total`:

~~~json
{
  "query_weight": 0.7,
  "rescore_query_weight": 1.5,
  "score_mode": "total"
}
~~~

Nếu query gốc có score cao, nó vẫn đóng góp vào kết quả cuối. Nếu rescore query có score cao và trọng số lớn hơn, nó có thể làm thay đổi thứ tự đáng kể.

### 6.1. Không so sánh trọng số mà bỏ qua scale score

`query_weight: 0.7` và `rescore_query_weight: 1.5` không có nghĩa rescore query luôn quan trọng gấp đôi query gốc. Score thô của hai query có thể có phân phối khác nhau. Một `match_phrase` có thể tạo score lớn/nhỏ tùy độ dài field, tần suất term, analyzer và similarity.

Do đó:

1. Thu thập score gốc và score sau rescore trên gold set.
2. Kiểm tra top-k và các trường hợp phrase match/không match.
3. Thử một số trọng số có kiểm soát.
4. Đo NDCG/MRR và latency.
5. Chọn cấu hình theo chất lượng kết quả, không theo tỷ lệ trọng số đơn thuần.

### 6.2. Khi nào dùng từng score mode?

- **`total`:** thường là điểm bắt đầu dễ hiểu khi muốn giữ BM25 và cộng thêm tín hiệu phrase.
- **`multiply`:** cần kiểm tra cẩn thận vì một score rất nhỏ hoặc bằng 0 có thể làm thay đổi mạnh score kết hợp.
- **`avg`:** hữu ích khi muốn kết hợp hai tín hiệu theo một phép trung bình; phải xem score scale.
- **`max`:** một trong hai tín hiệu mạnh có thể quyết định kết quả.
- **`min`:** tín hiệu yếu có thể giới hạn điểm cuối, thường chỉ dùng khi có chủ đích rõ.

Hãy kiểm tra enum/giá trị được hỗ trợ trong phiên bản Elasticsearch đang chạy. Không giả định mọi loại rescorer hoặc plugin đều có cùng tập `score_mode`.

## 7. Lab: so sánh trước và sau rescore

### 7.1. Tạo index thực hành

~~~http
PUT /catalog-rescore-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "available": { "type": "boolean" },
      "price_minor": { "type": "long" }
    }
  }
}
~~~

`number_of_replicas: 0` để lab chạy trên cluster một data node. Hai primary shard giúp minh họa `window_size` được áp dụng theo từng shard; production phải thiết kế shard và replica theo dung lượng, availability và workload.

### 7.2. Nạp document mẫu

~~~http
PUT /catalog-rescore-lab/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động, pin lâu và kết nối ổn định",
  "category": "audio",
  "brand": "Acme",
  "available": true,
  "price_minor": 1590000
}
~~~

~~~http
PUT /catalog-rescore-lab/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe Bluetooth thể thao",
  "description": "Tai nghe chống nước dành cho chạy bộ, kết nối ổn định",
  "category": "audio",
  "brand": "RunSound",
  "available": true,
  "price_minor": 1190000
}
~~~

~~~http
PUT /catalog-rescore-lab/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Loa Bluetooth mini",
  "description": "Loa di động kết nối Bluetooth và pin sạc",
  "category": "speaker",
  "brand": "Acme",
  "available": true,
  "price_minor": 790000
}
~~~

~~~http
PUT /catalog-rescore-lab/_doc/P004?refresh=wait_for
{
  "product_id": "P004",
  "name": "Tai nghe có dây",
  "description": "Tai nghe chụp tai dùng jack âm thanh",
  "category": "audio",
  "brand": "SoundPro",
  "available": false,
  "price_minor": 490000
}
~~~

Tập dữ liệu nhỏ chỉ minh họa query. Để kiểm tra `window_size`, hãy bổ sung nhiều document và bảo đảm có các trường hợp: phrase match mạnh, term match rời rạc, chỉ khớp description, và document không liên quan.

### 7.3. Chạy query phase không rescore

~~~http
GET /catalog-rescore-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth chống ồn",
            "fields": ["name^3", "description"],
            "type": "best_fields",
            "operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  },
  "size": 10
}
~~~

Ghi lại ID, `_score` và thứ tự top-10. Đây là baseline để so sánh.

### 7.4. Chạy lại với rescore

~~~http
GET /catalog-rescore-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth chống ồn",
            "fields": ["name^3", "description"],
            "type": "best_fields",
            "operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  },
  "rescore": {
    "window_size": 50,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": {
            "query": "tai nghe bluetooth chống ồn",
            "slop": 1
          }
        }
      },
      "query_weight": 0.7,
      "rescore_query_weight": 1.5,
      "score_mode": "total"
    }
  },
  "size": 10
}
~~~

So sánh với baseline:

- Document nào được nâng hạng?
- Phrase query có khớp tên sản phẩm như kỳ vọng không?
- Document chỉ khớp mô tả có bị tụt quá sâu không?
- Có document nào liên quan bị loại ngay từ query phase không?
- Score có thay đổi quá mạnh do rescore weight không?

Với lab ít document, tất cả hit có thể nằm trong window; muốn thấy khác biệt giữa window 10 và 50, hãy tạo dataset đủ lớn và phân bố trên nhiều shard.

### 7.5. Thử nghiệm nhiều `window_size`

Chạy cùng một truy vấn với các cửa sổ:

~~~text
window_size = 10
window_size = 25
window_size = 50
window_size = 100
window_size = 200
~~~

Với mỗi cấu hình, ghi lại:

| Cấu hình | Candidate Recall@W | NDCG@10 | P95 latency | CPU/query |
|---|---:|---:|---:|---:|
| 10 | Đo | Đo | Đo | Đo |
| 25 | Đo | Đo | Đo | Đo |
| 50 | Đo | Đo | Đo | Đo |
| 100 | Đo | Đo | Đo | Đo |
| 200 | Đo | Đo | Đo | Đo |

Không điền số liệu ước lượng vào bảng; đo trên cluster và dataset đại diện. Tìm điểm mà chất lượng bắt đầu bão hòa trong khi latency vẫn nằm trong SLO.

## 8. Rescore theo từng shard và ảnh hưởng số shard

### 8.1. Vì sao window được tính theo shard?

Query phase được thực thi trên shard. Mỗi shard tạo tập document ứng viên đầu bảng của riêng nó. Rescore áp dụng trên cửa sổ này trước khi kết quả được coordinator tổng hợp.

Nếu index có 5 shard và `window_size: 100`, mỗi shard có thể rescoring tối đa 100 document. Tổng lượng candidate được xử lý có thể lên đến khoảng 500 document nếu mỗi shard có đủ hit.

Vì vậy:

- Tăng số shard có thể làm tổng candidate được rescore tăng khi giữ nguyên window.
- Một shard có ít hit có thể không sử dụng hết cửa sổ.
- Phân bố dữ liệu lệch có thể làm một shard xử lý nhiều candidate hơn các shard khác.
- Thay đổi shard count có thể làm thay đổi candidate set và thứ tự kết quả.

### 8.2. Shard skew

Nếu một tenant hoặc category tập trung quá nhiều document ở một shard, cửa sổ rescore của shard đó có thể chứa nhiều document cạnh tranh hơn. Cần theo dõi phân bố document, shard size, routing và query workload. Đừng chỉ điều chỉnh window toàn cục khi nguyên nhân nằm ở shard skew.

### 8.3. Score statistics giữa shard

BM25 dùng thống kê term và field. Với dữ liệu phân mảnh, thống kê có thể khác giữa shard; query phase và rescore đều chịu ảnh hưởng bởi cấu hình search và phân bố dữ liệu. Nếu relevance có vấn đề giữa shard, kiểm tra routing, shard distribution và cân nhắc search type phù hợp như `dfs_query_then_fetch` trong các trường hợp đã đo được lợi ích. DFS có thêm chi phí round trip và không thay thế việc thiết kế shard hợp lý.

## 9. Pagination, sort và giới hạn sử dụng

### 9.1. Pagination cần window đủ lớn

Rescore chỉ áp dụng cho candidate đầu bảng trên mỗi shard. Khi dùng `from` và `size`, nếu muốn các document ở trang sau cũng được rescore, window cần đủ lớn để bao phủ phạm vi trang cần trả về.

Ví dụ:

~~~http
GET /catalog-rescore-lab/_search
{
  "from": 20,
  "size": 10,
  "query": {
    "match": {
      "description": "tai nghe bluetooth"
    }
  },
  "rescore": {
    "window_size": 50,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": "tai nghe bluetooth"
        }
      }
    }
  }
}
~~~

Với `from: 20` và `size: 10`, window 50 là mức minh họa đủ lớn để bao phủ phạm vi trang trên mỗi shard. Khi phân trang, giữ `window_size` nhất quán giữa các request của cùng một luồng truy vấn và kiểm tra hướng dẫn của phiên bản Elasticsearch đang dùng.

Deep pagination với `from` lớn có thể đòi hỏi window rất lớn, làm chi phí rescoring tăng mạnh. Hạn chế độ sâu phân trang hoặc thiết kế UX/search-after phù hợp; không kết hợp rescore với `search_after` hay scroll nếu chưa xác nhận hỗ trợ và semantics của đúng phiên bản đang triển khai.

### 9.2. Rescore và sort theo field

Rescore được thiết kế để tinh chỉnh thứ tự dựa trên `_score`. Nếu request sort hoàn toàn theo field như `price_minor` hoặc `created_at`, thay đổi score không thể quyết định thứ tự chính theo field đó. Hãy dùng rescore khi ranking theo score là mục tiêu; nếu sort theo field, cân nhắc một chiến lược khác hoặc đưa `_score` vào sort theo thứ tự ưu tiên rõ ràng nếu API/version hỗ trợ đúng nhu cầu.

### 9.3. `size` nhỏ không đồng nghĩa rescore rẻ

Một response `size: 10` vẫn có thể yêu cầu rescore 100 candidate trên mỗi shard. Chi phí phụ thuộc `window_size`, số shard, độ phức tạp rescore query, số field, analyzer và dữ liệu. Đừng dùng `size` của response làm đại diện cho số document được rescore.

## 10. Nhiều bước rescore

Elasticsearch hỗ trợ cấu hình nhiều bước rescore theo thứ tự trong các phiên bản có hỗ trợ dạng danh sách. Mỗi bước có thể tinh chỉnh kết quả của bước trước.

Ví dụ khái niệm:

~~~json
{
  "rescore": [
    {
      "window_size": 100,
      "query": {
        "rescore_query": {
          "match_phrase": {
            "name": "tai nghe bluetooth"
          }
        },
        "score_mode": "total"
      }
    },
    {
      "window_size": 20,
      "query": {
        "rescore_query": {
          "term": {
            "brand": "Acme"
          }
        },
        "score_mode": "total"
      }
    }
  ]
}
~~~

Bước đầu dùng phrase trên tên sản phẩm trong một cửa sổ rộng hơn. Bước tiếp theo áp dụng tín hiệu thương hiệu lên cửa sổ nhỏ hơn. Ví dụ này minh họa cấu trúc; cần xác nhận query/field phù hợp và cú pháp được phiên bản triển khai hỗ trợ.

Nhiều bước có thể làm latency tăng theo từng giai đoạn. Chỉ thêm bước mới nếu có bằng chứng cải thiện relevance đủ lớn so với chi phí.

## 11. Rescore không thể cứu một candidate đã bị loại

Đây là giới hạn quan trọng nhất khi thiết kế two-phase retrieval.

~~~mermaid
flowchart TD
    ALL["Toàn bộ document trong index"] --> QUERY["Query phase + filters"]
    QUERY --> MATCH["Document khớp query phase"]
    MATCH --> TOP["Top window_size trên mỗi shard"]
    TOP --> RESCORE["Rescore query"]
    RESCORE --> FINAL["Xếp hạng cuối"]
    OUTSIDE["Document ngoài query result/window"] -. "Không được rescore" .-> FINAL
~~~

Có hai lý do một document không được rescoring:

1. Document không khớp query phase hoặc bị filter loại.
2. Document khớp query phase nhưng nằm ngoài cửa sổ đầu bảng của shard.

Trong cả hai trường hợp, rescore query không thể tự tìm document đó. Nếu một tài liệu liên quan bị bỏ sót, cần xem lại:

- Analyzer/indexed terms.
- Operator và `minimum_should_match`.
- Query fields/boost.
- Filter hoặc quyền truy cập.
- Candidate window và phân bố shard.
- Data skew hoặc query phase score.

### 11.1. Đo candidate recall trước khi tinh chỉnh rescore

Với gold set, lấy top candidate theo query phase trước rescore. Đánh dấu những document liên quan có xuất hiện trong candidate window theo từng shard. Tính Candidate Recall@W. Sau đó mới đánh giá NDCG@k sau rescore.

Nếu candidate recall ở window 50 đã cao và NDCG@10 tăng ổn định, window 100/200 có thể không đem lại lợi ích tương xứng. Nếu candidate recall thấp, có thể cần query phase rộng hơn hoặc window lớn hơn.

## 12. Đánh đổi độ trễ và cách benchmark

### 12.1. Những yếu tố làm rescore chậm

- `window_size` lớn.
- Số shard nhiều.
- Rescore query có nhiều clause hoặc phrase/slop phức tạp.
- Field dài, nhiều token hoặc analyzer đắt.
- Tải đồng thời cao, CPU/heap/disk contention.
- Query phase đã tốn thời gian trước khi rescore bắt đầu.
- Nhiều bước rescore nối tiếp.

Rescore có thể giảm chi phí so với việc chạy query đắt trên toàn bộ tập phù hợp, nhưng nó vẫn thêm một pha xử lý và không bảo đảm latency luôn thấp hơn một query đơn giản.

### 12.2. Benchmark phải giữ điều kiện tương đương

Khi so sánh không rescore với rescore:

1. Dùng cùng dataset và mapping.
2. Giữ nguyên query phase, filter, `from`, `size` và sort.
3. Thay đổi một biến tại một thời điểm: window, query weight, rescore query hoặc score mode.
4. Chạy đủ warm-up và nhiều vòng đo.
5. Dùng tải đồng thời gần với production.
6. Ghi nhận P50/P95/P99, throughput, CPU, heap, rejected requests và shard failures.
7. Đánh giá relevance bằng gold labels, không chỉ thời gian request.

### 12.3. Bảng kết quả benchmark

| Thử nghiệm | Window/shard | Candidate Recall@W | NDCG@10 | MRR@10 | P95 | P99 |
|---|---:|---:|---:|---:|---:|---:|
| Baseline, không rescore | — | — | — | — | — | — |
| Rescore A | 20 | — | — | — | — | — |
| Rescore B | 50 | — | — | — | — | — |
| Rescore C | 100 | — | — | — | — | — |
| Rescore D | 200 | — | — | — | — | — |

Điền số liệu đo thật. Chọn window nhỏ nhất đạt mục tiêu relevance và đáp ứng latency SLO, không chọn window lớn nhất chỉ vì NDCG có tăng nhẹ.

### 12.4. Profile và slow log

`profile: true` giúp điều tra các pha thực thi query trên shard nhưng có overhead. Dùng profile trong lab hoặc khi điều tra có kiểm soát; so sánh latency end-to-end trong benchmark riêng.

Ví dụ:

~~~http
GET /catalog-rescore-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "tai nghe bluetooth chống ồn"
    }
  },
  "rescore": {
    "window_size": 50,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": "tai nghe bluetooth chống ồn"
        }
      }
    }
  }
}
~~~

Theo dõi thêm slow logs, node stats, search thread pool và metrics của ứng dụng. Không kết luận chỉ từ `took` của một request.

## 13. Rescore và các chiến lược ranking khác

### 13.1. Rescore vs `function_score`

`function_score` kết hợp score với một hoặc nhiều function cho các document khớp query. Nó phù hợp khi cần tính tín hiệu như popularity, freshness decay, distance hoặc business boost trên tập kết quả theo logic đã thiết kế.

`rescore` phù hợp khi muốn chạy một query phụ đắt hơn trên một cửa sổ candidate đầu bảng. Hai cơ chế có thể phục vụ các tầng khác nhau của pipeline; không nhất thiết loại trừ nhau, nhưng cần tránh nhân đôi cùng một tín hiệu.

### 13.2. Rescore vs `script_score`

`script_score` có thể tính score theo script cho document khớp query. Nếu script chạy trên tập candidate lớn, chi phí có thể cao. Rescore có thể giới hạn một bước xếp hạng đắt vào window; tuy nhiên phải kiểm tra loại rescorer và khả năng tích hợp được hỗ trợ ở phiên bản cụ thể.

### 13.3. Rescore vs `rank_feature`

`rank_feature` phù hợp với feature có thể lập chỉ mục như popularity hoặc quality score, hỗ trợ tính điểm hiệu quả theo mapping/query chuyên dụng. Nếu tín hiệu đã có dạng field numeric/rank feature, không nên mặc định cần một phrase rescore hoặc script.

### 13.4. Rescore vs sort

Sort theo giá hoặc thời gian tạo ra thứ tự theo field. Rescore tinh chỉnh thứ tự theo score. Nếu nghiệp vụ muốn “relevance trước, mới đến giá”, dùng `_score` làm sort chính và field làm tie-breaker; nếu muốn “giá thấp nhất trước bất kể relevance”, sort theo giá và không kỳ vọng rescore thay đổi thứ tự chính.

## 14. Java và Spring Boot

### 14.1. Gửi Search API với Java HttpClient

Để tránh phụ thuộc vào builder API khác nhau giữa các phiên bản client, ví dụ dưới đây dùng Java 17 `HttpClient` gửi trực tiếp JSON Search API. Trong ứng dụng thật, cấu hình endpoint, TLS, API key và timeout từ secret/configuration management.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CatalogRescoreClient {
    private final HttpClient httpClient;
    private final String baseUrl;
    private final String apiKey;

    public CatalogRescoreClient(String baseUrl, String apiKey) {
        this.baseUrl = baseUrl;
        this.apiKey = apiKey;
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    }

    public String search(String userQuery) throws Exception {
        if (userQuery == null || userQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        String escapedQuery = userQuery
            .replace("\\", "\\\\")
            .replace("\"", "\\\"");

        String body = """
            {
              "query": {
                "multi_match": {
                  "query": "%s",
                  "fields": ["name^3", "description"],
                  "type": "best_fields",
                  "operator": "or"
                }
              },
              "rescore": {
                "window_size": 100,
                "query": {
                  "rescore_query": {
                    "match_phrase": {
                      "name": {
                        "query": "%s",
                        "slop": 1
                      }
                    }
                  },
                  "query_weight": 0.7,
                  "rescore_query_weight": 1.5,
                  "score_mode": "total"
                }
              },
              "size": 10
            }
            """.formatted(escapedQuery, escapedQuery);

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + "/catalog-products-read/_search"))
            .timeout(Duration.ofSeconds(5))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Elasticsearch search failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

Đoạn minh họa escape dấu gạch chéo và dấu nháy kép để dễ đọc, nhưng production nên dùng JSON serializer như Jackson để encode query an toàn, không tự nối chuỗi. Ví dụ cũng cần xử lý response `timed_out`, `_shards.failed`, giới hạn query length, logging và timeout theo SLO.

### 14.2. Dùng Elasticsearch Java API Client

Elasticsearch Java API Client có builder cho Search API và rescore trong các phiên bản tương ứng. Tên overload/class có thể thay đổi theo version; kiểm tra dependency trước khi dùng. Về cấu trúc, request cần có:

- `query`: candidate generation query.
- `rescore`: `window_size` và query rescorer.
- `rescore_query`: ví dụ `match_phrase`.
- `query_weight`, `rescore_query_weight`, `score_mode`.
- `size` và các tham số phân trang phù hợp.

Không chuyển rescore thành một query `bool.should` thông thường nếu mục tiêu là giới hạn query đắt vào candidate window; `bool.should` thuộc query phase và có thể được đánh giá trên tập document rộng hơn.

### 14.3. Spring Boot: tách Search Gateway khỏi business service

Một thiết kế hợp lý:

~~~java
public interface CatalogSearchGateway {
    SearchPage search(String query, CatalogFilters filters);
}

public record CatalogFilters(
    String category,
    Boolean available,
    Long maxPriceMinor
) {}

public record SearchPage(
    List<ProductHit> items,
    long totalHits,
    boolean timedOut
) {}
~~~

Business service chuẩn hóa query và xác thực filter; gateway tạo Search API request có rescore; tầng adapter parse hits và metrics. `window_size` nên đến từ cấu hình được benchmark, không cho client tùy ý truyền giá trị lớn.

### 14.4. Quản lý cấu hình theo workload

Ví dụ các cấu hình có thể tách theo loại truy vấn:

~~~yaml
search:
  catalog:
    rescore:
      enabled: true
      window-size: 100
      query-weight: 0.7
      rescore-query-weight: 1.5
      score-mode: total
      phrase-slop: 1
~~~

Đây là ví dụ cấu hình ứng dụng. Cần validate `window-size`, giới hạn trên, giá trị weight và quyền bật/tắt rescore. Có thể tắt rescore theo feature flag nếu latency tăng hoặc chất lượng suy giảm.

## 15. Vận hành và quan sát

### 15.1. Metrics nên theo dõi

- Search latency P50/P95/P99 cho query có và không có rescore.
- Throughput và concurrency.
- CPU/heap trên data node.
- Search thread pool queue/rejections.
- Số shard tham gia query và shard failures.
- Candidate window và số hit thực tế trên từng loại query.
- Tỷ lệ timeout và zero-result.
- Candidate Recall@W, NDCG@10, MRR@10 theo gold set định kỳ.
- Tỷ lệ query được rescore và tỷ lệ query dùng fallback không rescore.

### 15.2. Feature flag và fallback

Nếu rescore làm latency vượt SLO, ứng dụng có thể có feature flag để tạm dùng query phase đơn giản. Khi thiết kế fallback:

1. Cùng một bộ filter và authorization phải được giữ nguyên.
2. Ghi nhận query nào chạy fallback.
3. Không dùng fallback để bỏ qua tenant/owner filter.
4. Có cảnh báo khi tỷ lệ fallback tăng.
5. Sau khi điều tra, chỉ bật lại khi benchmark chứng minh an toàn.

### 15.3. Không thay đổi window liên tục giữa các trang

Nếu mỗi trang của cùng một phiên tìm kiếm dùng `window_size` khác nhau, thứ tự có thể thay đổi và người dùng có thể thấy kết quả lặp hoặc nhảy trang. Giữ cấu hình nhất quán trong một phiên truy vấn; nếu cấu hình ranking thay đổi, coi đó là một truy vấn mới và reset pagination theo chính sách sản phẩm.

## 16. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đặt `window_size` quá nhỏ | Candidate phù hợp nằm ngoài cửa sổ không được nâng hạng | Đo Candidate Recall@W, tăng window có kiểm soát |
| Đặt window quá lớn | CPU và latency tăng | Tìm điểm chất lượng bão hòa |
| Nhầm window là tổng candidate toàn cluster | Ước lượng chi phí thấp hơn thực tế | Nhớ window áp dụng trên từng shard |
| Query phase quá chặt | Tài liệu liên quan không vào candidate set | Cải thiện recall ở query phase |
| Dùng phrase query làm query phase duy nhất | Bỏ sót document diễn đạt khác | Dùng query rộng trước, phrase rescore sau |
| Nghĩ rescore thêm document mới | Kỳ vọng sai về recall | Rescore chỉ rerank candidate đã có |
| Chọn weight chỉ bằng cảm tính | Ranking bị lệch mạnh | Benchmark score distribution và gold set |
| Dùng `score_mode: multiply` mà không kiểm tra score 0 | Điểm kết hợp có thể giảm mạnh | Kiểm tra semantics và score của từng query |
| Chạy rescore nhưng sort theo field | Thay score không đổi thứ tự field sort như kỳ vọng | Thiết kế sort theo `_score` nếu cần reranking |
| Dùng `from` lớn nhưng window nhỏ | Trang sau không được rescore đầy đủ | Window phải bao phủ phạm vi trang cần đánh giá |
| Tăng shard count mà giữ window và bỏ qua tổng candidate | Tải rescoring tăng | Benchmark theo số shard thực tế |
| Không giữ window ổn định giữa pagination | Thứ tự giữa các trang thiếu nhất quán | Giữ cấu hình ranking cố định cho phiên search |
| Dùng `_explain` đơn lẻ để suy ra toàn bộ rescore | Không tái hiện đầy đủ candidate window và thứ tự cuối | Chạy Search API đầy đủ, so sánh response/profile |
| Đo latency một lần | Kết luận thiếu tin cậy | Warm-up, tải đồng thời và phân phối P95/P99 |
| Bỏ qua shard failure/timeout | Đánh giá ranking trên kết quả thiếu | Kiểm tra `timed_out` và `_shards.failed` |

## 17. Bài tập thực hành

### Bài 1 — Thiết kế two-phase retrieval

Tạo catalog có ít nhất 1.000 document. Viết query phase dùng `multi_match` với OR và filter category/availability. Sau đó dùng `match_phrase` trên name làm rescore query. Giải thích vì sao query đầu tiên cần recall cao.

### Bài 2 — Đo ảnh hưởng `window_size`

Chạy cùng query với window 10, 25, 50, 100 và 200. Đo Candidate Recall@W, NDCG@10, P95 và P99. Chọn window nhỏ nhất đáp ứng tiêu chí chất lượng và latency.

### Bài 3 — Điều chỉnh score weights

So sánh `query_weight` và `rescore_query_weight` theo các cặp cấu hình: 1/1, 0.7/1.5, 1/2 và 1.5/0.5. Quan sát score distribution, top-k và MRR. Giải thích vì sao trọng số không trực tiếp biểu thị phần trăm ảnh hưởng.

### Bài 4 — So sánh score_mode

Chạy `total`, `multiply`, `avg`, `max`, `min` trên cùng dataset. Tìm ví dụ document có base score cao nhưng phrase score thấp, và ngược lại. Giải thích mode nào phù hợp với chính sách ranking đã chọn.

### Bài 5 — Phân tích shard

Tạo index 1 shard, 2 shard và 5 shard với dữ liệu tương đương. Giữ `window_size` cố định và so sánh số candidate được rescoring, kết quả top-k và latency. Thử phân bố dữ liệu lệch theo tenant.

### Bài 6 — Pagination

Dùng `from`/`size` cho nhiều trang. Thử window nhỏ hơn và lớn hơn `from + size`, quan sát thứ tự. Đề xuất giới hạn độ sâu phân trang và cách giữ ranking configuration ổn định.

### Bài 7 — Candidate recall

Tạo gold set có tài liệu liên quan chỉ chứa từ trong description, tài liệu phrase match trong name và tài liệu liên quan có score ban đầu thấp. Đo Candidate Recall@W trước rescore và NDCG@10 sau rescore. Xác định trường hợp nào cần sửa query phase thay vì tăng weight.

### Bài 8 — Java/Spring Boot

Xây dựng `CatalogSearchGateway` gửi query có rescore. Đọc `window-size` từ configuration, validate giới hạn, đo latency, xử lý timeout/shard failures và triển khai feature flag fallback. Viết integration test với query có dấu, không dấu, phrase và query dài.

### Bài 9 — Rollout và quan sát

Triển khai rescore cho một phần traffic canary. So sánh nhóm có/không rescore theo P95/P99, NDCG, zero-result và tỷ lệ timeout. Xác định ngưỡng tự động tắt feature flag khi SLO bị vi phạm.

## 18. Kiến thức cần ghi nhớ

- **Rescore** là bước xếp hạng lại một cửa sổ candidate sau query phase.
- **Query phase phải có recall đủ cao**; rescore không thể tìm document không có trong candidate set.
- `window_size` là số document đầu bảng được rescore **trên mỗi shard**, không phải tổng số document của cluster hay response `size`.
- Query rescorer có thể dùng `match_phrase` để ưu tiên cụm từ chính xác hơn sau khi query phase tìm rộng.
- `query_weight`, `rescore_query_weight` và `score_mode` điều khiển cách kết hợp score; phải hiệu chỉnh bằng dữ liệu relevance.
- Số shard, routing, shard skew và pagination đều ảnh hưởng số candidate và thứ tự cuối.
- Window quá nhỏ có thể bỏ lỡ document liên quan; window quá lớn tăng CPU và latency.
- Candidate Recall@W và NDCG@k đo hai giai đoạn khác nhau; cần theo dõi cả hai.
- Benchmark phải đo P50/P95/P99, throughput, tài nguyên và chất lượng top-k dưới tải đại diện.
- Giữ `window_size` và ranking config ổn định giữa các trang; kiểm tra khả năng hỗ trợ của phiên bản khi kết hợp rescore với pagination nâng cao.
- Java/Spring Boot nên quản lý rescore qua gateway/configuration, có giới hạn window, metrics và fallback.

Trong module Elasticsearch, rescore là một kỹ thuật quan trọng để cân bằng **độ chính xác xếp hạng** với **chi phí truy vấn**. Hãy thiết kế candidate generation đủ rộng, chọn cửa sổ vừa đủ, đo chất lượng bằng gold set và kiểm soát latency trước khi rollout.
