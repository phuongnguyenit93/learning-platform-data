# Doc values, fielddata và nguyên nhân tốn heap

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Tối ưu tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Một truy vấn có thể chạy nhanh khi chỉ tìm document bằng inverted index nhưng lại tiêu tốn nhiều bộ nhớ khi cần sắp xếp, tổng hợp hoặc đọc giá trị field từ nhiều document. Để hiểu hiện tượng này, cần phân biệt ba cơ chế: **inverted index**, **doc values** và **fielddata**.

Elasticsearch dùng inverted index để tìm term và xác định document chứa term đó. Với các thao tác đi theo chiều ngược lại — từ document lấy giá trị của field — Elasticsearch thường dùng doc values, một cấu trúc cột được tạo lúc index và lưu trên disk. Riêng các field kiểu text được phân tích thành token không bật doc values mặc định; nếu cần aggregation, sort hoặc script access trên token đã phân tích, Elasticsearch có thể nạp fielddata vào JVM heap.

Bài học giải thích vì sao fielddata và global ordinals có thể làm heap tăng cao, cách thiết kế mapping để tránh tải không cần thiết và cách quan sát bộ nhớ trước khi thay đổi cấu hình.

Sau bài học, bạn có thể:

1. Phân biệt inverted index với doc values theo hướng truy cập dữ liệu.
2. Giải thích doc values là cấu trúc columnar trên disk và vai trò của nó trong sort, aggregation, script.
3. Hiểu vì sao text field không bật fielddata mặc định.
4. Phân biệt fielddata với doc values và global ordinals.
5. Thiết kế multi-fields để vừa full-text search vừa sort/aggregate theo giá trị nguyên bản.
6. Nhận diện high cardinality, segment count và aggregation là các nguồn áp lực bộ nhớ.
7. Đọc fielddata cache, global ordinals và circuit breaker metrics.
8. Sử dụng fielddata_frequency_filter đúng phạm vi.
9. Đánh giá eager_global_ordinals và trade-off giữa refresh với search latency.
10. Tối ưu mapping, query và aggregation để giảm heap pressure.
11. Tích hợp mapping/query phù hợp trong Java và Spring Data Elasticsearch.

> **Nguyên tắc:** Với nội dung cần full-text search, dùng text; với giá trị cần sort, terms aggregation hoặc truy cập từ doc trong script, dùng keyword/numeric/date có doc values. Chỉ bật fielddata khi thực sự cần aggregation trên token đã phân tích và đã đo được chi phí heap.

## 2. Hai hướng truy cập dữ liệu: inverted index và doc values

Inverted index và doc values phục vụ hai hướng truy cập khác nhau.

- **Inverted index:** từ một term tìm ra những document chứa term đó. Đây là cấu trúc chính cho full-text và term-level search.
- **Doc values:** từ một document lấy giá trị của một field. Cấu trúc này phục vụ sorting, aggregation và truy cập field trong script.

Ví dụ có index sản phẩm:

~~~json
{
  "product_id": "P-100",
  "name": "Wireless Headphone",
  "brand": "Acme Audio",
  "category": "audio",
  "price": 1250000
}
~~~

Khi tìm các sản phẩm có category là audio, Elasticsearch có thể dùng inverted index để tìm document phù hợp. Khi sort các document đó theo price hoặc đếm số sản phẩm theo brand, Elasticsearch cần truy cập giá trị của field trên từng document; doc values là cấu trúc phù hợp cho công việc này.

~~~mermaid
flowchart LR
    TERM["Term: audio"] --> INV["Inverted index"]
    INV --> DOCS["Document IDs: 1, 4, 9"]
    DOCS --> DV["Doc values"]
    DV --> SORT["Sort by price"]
    DV --> AGG["Terms / metric aggregation"]
    DV --> SCRIPT["Script reads doc[field]"]
~~~

Hai cấu trúc có thể cùng tồn tại cho một field. Ví dụ keyword field thường có cả inverted index và doc values theo mặc định. Nếu tắt index, doc values vẫn có thể còn; nếu tắt doc values, field vẫn có thể được tìm kiếm bằng inverted index nhưng không còn khả năng sort/aggregate theo doc values.

## 3. Doc values là gì?

Doc values là cấu trúc dữ liệu dạng cột được tạo trong quá trình index và lưu trên disk. Nó lưu giá trị field theo cách thuận tiện để đọc cùng một field từ nhiều document, thay vì phải tải toàn bộ document.

Các đặc điểm chính:

- Được xây dựng khi document được index.
- Tối ưu cho sorting, aggregations và truy cập field trong script.
- Hầu hết field types hỗ trợ doc values đều bật mặc định.
- Không cần nạp toàn bộ giá trị của field vào JVM heap như fielddata trên text.
- Được OS filesystem cache hỗ trợ khi các trang disk được truy cập thường xuyên; filesystem cache khác JVM heap.
- Không lưu cấu trúc JSON object tùy ý như một object map để script truy cập trực tiếp.

Các field thường có doc values mặc định gồm keyword, numeric, date, boolean, ip và geo_point. Field text và match_only_text không bật doc values mặc định. Một số field type có quy tắc riêng; hãy kiểm tra mapping reference của đúng version.

### 3.1. Doc values không phải _source

_Source lưu document theo cấu trúc JSON để trả lại nội dung gốc. Doc values lưu từng field theo cấu trúc cột để đọc hiệu quả trên nhiều document.

| Tiêu chí | _source | Doc values |
|---|---|---|
| Cấu trúc | Document JSON | Cột theo field |
| Mục tiêu | Trả document gốc, đọc nhiều field/object | Đọc giá trị field cụ thể trên nhiều document |
| Phù hợp | Hiển thị document, truy cập object lồng nhau | Sort, aggregation, script doc access |
| Truy cập | Có thể phải load/parse source | Đọc cột cần thiết |
| JVM heap | Không cần dựng toàn bộ fielddata chỉ để giữ source | Không cần nạp toàn bộ column vào fielddata heap |

Nếu script cần đọc một field keyword hoặc numeric trên rất nhiều document, doc values thường là lựa chọn hiệu quả hơn việc đọc _source. Nếu chỉ tạo một giá trị hiển thị cho vài top hits và cần cấu trúc JSON, _source có thể phù hợp hơn.

### 3.2. Doc-value-only field

Một số field có thể được query bằng doc values dù không có inverted index. Ví dụ:

~~~http
PUT metrics-lab
{
  "mappings": {
    "properties": {
      "metric_name": {
        "type": "keyword"
      },
      "host_id": {
        "type": "keyword",
        "index": false
      },
      "value": {
        "type": "double"
      }
    }
  }
}
~~~

host_id vẫn có doc values mặc định, nhưng không có inverted index. Elasticsearch có thể query field này bằng cơ chế doc-value-only. Cách này có thể tiết kiệm disk cho inverted index nếu field hiếm khi dùng để filter, nhưng query sẽ chậm hơn so với truy vấn trên index structure.

Không dùng doc-value-only cho field thường xuyên làm điều kiện lọc/selective query nếu latency là yêu cầu quan trọng.

### 3.3. Khi nào tắt doc values?

Có thể đặt doc_values=false cho field hỗ trợ nếu chắc chắn không cần sort, aggregation hoặc đọc giá trị bằng doc trong script:

~~~json
{
  "session_id": {
    "type": "keyword",
    "doc_values": false
  }
}
~~~

Field vẫn có thể được tìm kiếm nếu inverted index được bật, nhưng các thao tác cần doc values sẽ không dùng được. Không tắt doc values theo kiểu tối ưu chung cho mọi field; hãy dựa vào workload và mapping contract.

Một số index mode dạng columnar luôn bật doc values và có thể bỏ qua cấu hình doc_values thủ công. Kiểm tra tài liệu đúng phiên bản trước khi áp dụng mapping parameter này.

## 4. Fielddata là gì?

Fielddata là cấu trúc dữ liệu trong JVM heap được Elasticsearch dùng để truy cập các giá trị đã phân tích của text field trong aggregation, sort hoặc script.

Text field đi qua analyzer. Ví dụ:

~~~text
"Wireless Headphone"
        |
        v
standard analyzer
        |
        +-- wireless
        +-- headphone
~~~

Nếu aggregation trên text field, câu hỏi là ta đang tổng hợp theo token sau phân tích hay theo nguyên văn toàn bộ chuỗi? Fielddata cung cấp các token đã phân tích, không tự khôi phục chuỗi nguyên bản thành một giá trị keyword.

Fielddata bị tắt mặc định trên text vì việc tính toán và giữ cấu trúc này có thể tiêu tốn nhiều heap và CPU. Nếu bật trên field có nhiều token hoặc nhiều giá trị duy nhất, lần tải đầu tiên có thể tạo latency spike và gây áp lực lên heap.

### 4.1. Bật fielddata

Có thể bật fielddata bằng mapping:

~~~http
PUT articles-lab
{
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "fielddata": true
      }
    }
  }
}
~~~

Hoặc cập nhật mapping của field text hiện có:

~~~http
PUT articles-lab/_mapping
{
  "properties": {
    "body": {
      "type": "text",
      "fielddata": true
    }
  }
}
~~~

Thao tác này cho phép Elasticsearch nạp fielddata khi cần; nó không có nghĩa toàn bộ dữ liệu được nạp ngay lúc cập nhật mapping. Khi query đầu tiên yêu cầu fielddata, việc build/load có thể làm request chậm hơn.

Chỉ bật khi use case cần chính token đã phân tích, ví dụ phân tích từ khóa trong nội dung. Nếu cần group theo tên, email, mã sản phẩm hoặc category nguyên bản, thường nên dùng keyword multi-field.

### 4.2. Fielddata trả token, không phải câu gốc

Với text value "New York City", analyzer có thể tạo token "new", "york", "city". Aggregation trên fielddata có thể tạo bucket theo các token đó. Nếu mục tiêu là bucket "New York City" như một giá trị duy nhất, dùng keyword field.

Đây là lý do bật fielddata chỉ để sửa lỗi "fielddata is disabled on text fields" thường là quyết định sai. Hãy xác định semantics mong muốn trước.

## 5. Multi-fields: cách thiết kế thường dùng thay cho fielddata

Một field có thể được index theo nhiều cách bằng multi-fields. Dùng text cho full-text search và keyword sub-field cho exact match, sorting và aggregation.

~~~http
PUT products-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Dùng name cho full-text:

~~~http
GET products-lab/_search
{
  "query": {
    "match": {
      "name": "wireless headphone"
    }
  }
}
~~~

Dùng name.keyword cho sort hoặc aggregation theo nguyên văn:

~~~http
GET products-lab/_search
{
  "size": 0,
  "aggs": {
    "names": {
      "terms": {
        "field": "name.keyword",
        "size": 20
      }
    }
  }
}
~~~

Dùng brand và category cho exact filtering, terms aggregation; dùng price cho range, sort và metric aggregation.

### 5.1. ignore_above và giá trị dài

ignore_above giới hạn độ dài chuỗi được index vào keyword sub-field. Giá trị vượt giới hạn vẫn có thể tồn tại trong _source và trong text field, nhưng không có mặt trong keyword sub-field. Vì vậy nó không xuất hiện trong sort/aggregation theo sub-field.

Chọn giới hạn theo độ dài dữ liệu thực tế và kiểm tra những giá trị bị bỏ qua. Đừng đặt giới hạn quá thấp rồi kết luận dữ liệu đã mất khỏi document.

### 5.2. Thêm multi-field cho index đã có dữ liệu

Có thể thêm sub-field vào mapping hiện tại, nhưng document đã index trước đó không tự động có giá trị của sub-field mới. Cần backfill bằng update_by_query hoặc reindex theo kế hoạch, rồi xác minh số document và aggregation.

Ví dụ thêm keyword sub-field:

~~~http
PUT products-lab/_mapping
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
~~~

Sau khi mapping được cập nhật, có thể chạy update by query để reprocess các document cũ theo mapping mới nếu phù hợp. Với thay đổi schema lớn, tạo index mới và reindex thường dễ kiểm soát hơn.

## 6. So sánh doc values, fielddata và global ordinals

| Cơ chế | Dữ liệu chính | Nơi lưu/hoạt động | Mục tiêu |
|---|---|---|---|
| Inverted index | Term → document IDs | Index structures trên disk | Search |
| Doc values | Document → field values | Columnar structures trên disk | Sort, aggregation, script |
| Fielddata | Token đã phân tích của text | JVM heap, field data cache | Aggregation/sort/script trên text |
| Segment ordinals | Term → ordinal trong một segment | Tạo từ doc values/segment | Gom bucket hiệu quả |
| Global ordinals | Ordinal thống nhất trên toàn shard | JVM heap, field data cache | Aggregation và join operations |

Điểm dễ nhầm là global ordinals không phải fielddata của text. Global ordinals là cấu trúc ánh xạ ordinal cục bộ của từng segment thành ordinal thống nhất trên shard. Chúng có thể được tạo cho keyword, ip, flattened, text dùng fielddata và join field.

Field data cache chứa cả fielddata và global ordinals. Vì vậy, một node có thể dùng heap đáng kể cho field data cache dù mapping không bật fielddata trên bất kỳ text field nào.

## 7. Global ordinals và terms aggregation

Keyword field dùng doc values theo dạng ordinal mapping. Mỗi segment có bảng ordinal riêng. Khi aggregation cần gom kết quả trên toàn shard, Elasticsearch có thể xây global ordinals để ánh xạ ordinal giữa các segment.

~~~mermaid
flowchart TD
    SEG1["Segment 1: local ordinals"] --> GLOBAL["Global ordinals for shard"]
    SEG2["Segment 2: local ordinals"] --> GLOBAL
    SEG3["Segment 3: local ordinals"] --> GLOBAL
    GLOBAL --> TERMS["Terms aggregation"]
    TERMS --> BUCKETS["Buckets by keyword value"]
~~~

Global ordinals giúp terms aggregation gom document theo ordinal hiệu quả. Tuy nhiên, cấu trúc này dùng JVM heap. Field có cardinality cao — rất nhiều giá trị duy nhất — có thể cần nhiều bộ nhớ hơn.

### 7.1. Lazy loading

Mặc định, global ordinals thường được tạo khi search đầu tiên cần dùng chúng. Cách này chuyển chi phí sang query. Nếu index vừa refresh và có nhiều segment mới, request aggregation đầu tiên có thể bị chậm do phải build ordinals.

Lazy loading phù hợp khi tối ưu tốc độ indexing/refresh hoặc field ít khi được aggregate.

### 7.2. Eager global ordinals

Có thể yêu cầu build global ordinals lúc refresh bằng mapping parameter eager_global_ordinals:

~~~http
PUT products-lab/_mapping
{
  "properties": {
    "brand": {
      "type": "keyword",
      "eager_global_ordinals": true
    }
  }
}
~~~

Cách này chuyển chi phí build từ search request sang refresh. Nó có thể giảm latency spike của query đầu tiên nhưng làm refresh lâu hơn và tăng áp lực heap. Elasticsearch cũng phải build ordinals khi tạo shard copy mới hoặc relocate shard.

Chỉ bật trên field được dùng thường xuyên trong bucket aggregations và sau khi đo heap/refresh time. Không bật cho mọi keyword field theo mặc định.

### 7.3. Khi nào xem xét execution_hint map?

Một số bucket aggregations như terms hỗ trợ execution_hint. Chế độ map dùng term values trực tiếp thay vì global ordinals. Nó có thể phù hợp khi query chỉ match rất ít document, nhưng thường kém hiệu quả hơn ordinal-based execution khi tập document lớn.

~~~http
GET products-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "rare-category"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "execution_hint": "map",
        "size": 20
      }
    }
  }
}
~~~

Không ép execution_hint=map cho mọi aggregation. Benchmark trên số document match, cardinality và concurrency thực tế.

## 8. Vì sao fielddata làm heap tăng?

Fielddata được tính từ các token của text field và giữ trong JVM heap. Mức sử dụng phụ thuộc nhiều yếu tố:

- **Cardinality:** số lượng token/term duy nhất càng lớn, cấu trúc cần giữ càng lớn.
- **Số document có field:** càng nhiều document chứa field, càng nhiều quan hệ document-term cần phục vụ.
- **Số segment:** mỗi segment có cấu trúc term riêng; fielddata được xây dựng theo segment.
- **Độ dài và độ đa dạng token:** nội dung tự do, URL, UUID hoặc chuỗi log có thể tạo nhiều token duy nhất.
- **Số shard copies trên node:** mỗi shard copy có thể cần cấu trúc dữ liệu của riêng nó trên node giữ shard.
- **Concurrency:** nhiều request đồng thời có thể làm tăng bộ nhớ tạm cho aggregation và query ngoài fielddata cache.

Một text field như message, description, url hoặc user_agent có thể chứa rất nhiều token duy nhất. Bật fielddata trên các field này có thể làm heap tăng mạnh, đặc biệt khi aggregation chạy trên nhiều document.

### 8.1. Cardinality quan trọng hơn số field

Một field keyword chứa vài trăm giá trị lặp lại có đặc tính bộ nhớ khác một field chứa hàng triệu UUID duy nhất. Không chỉ đếm số field hoặc dung lượng _source; cần đánh giá cardinality và phạm vi document được query.

### 8.2. Aggregation bucket memory khác fielddata memory

Fielddata/global ordinals nằm trong field data cache. Các bucket và cấu trúc tạm do một aggregation request tạo ra thuộc nhóm bộ nhớ theo request. Một query có thể gây áp lực từ cả hai phía.

Nếu circuit breaker báo request breaker, nguyên nhân có thể là quá nhiều buckets hoặc aggregation quá lớn, không nhất thiết fielddata cache. Đọc đúng breaker để chọn cách xử lý.

## 9. Lỗi thường gặp khi aggregation trên text

Ví dụ mapping:

~~~json
{
  "properties": {
    "brand": {
      "type": "text"
    }
  }
}
~~~

Aggregation sau có thể bị từ chối vì fielddata mặc định bị tắt:

~~~http
GET products-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
~~~

Thông báo thường gặp có nội dung fielddata is disabled on text fields. Cách sửa đúng thường là dùng keyword sub-field:

~~~http
GET products-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand.keyword"
      }
    }
  }
}
~~~

Nếu field không có keyword sub-field, hãy đánh giá việc thêm multi-field và backfill document cũ. Chỉ bật fielddata=true khi thực sự muốn aggregate theo token sau analyzer.

## 10. Fielddata frequency filter

Mapping parameter fielddata_frequency_filter cho phép giới hạn term được nạp vào fielddata dựa trên document frequency. Bộ lọc có thể có:

- **min:** tần suất tối thiểu của term.
- **max:** tần suất tối đa của term.
- **min_segment_size:** bỏ qua segment quá nhỏ.

min và max có thể là số tuyệt đối hoặc tỷ lệ. Tỷ lệ được tính trên số document có giá trị của field trong segment; frequency được tính theo segment, không phải toàn index.

Ví dụ minh họa:

~~~http
PUT articles-lab
{
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "fielddata": true,
        "fielddata_frequency_filter": {
          "min": 0.001,
          "max": 0.1,
          "min_segment_size": 500
        }
      }
    }
  }
}
~~~

Cấu hình này chỉ nạp các term nằm trong khoảng frequency đã chọn và bỏ qua segment nhỏ hơn ngưỡng. Đây là expert setting, không phải thiết lập mặc định an toàn cho mọi nội dung.

### 10.1. Frequency filter thay đổi dữ liệu có thể tổng hợp

Nếu loại term quá phổ biến hoặc quá hiếm, aggregation/script có thể không còn nhìn thấy các term đó trong fielddata. Điều này làm thay đổi kết quả nghiệp vụ. Không dùng filter chỉ để giảm heap nếu báo cáo cần đầy đủ mọi token.

### 10.2. Khi nào có thể dùng?

Có thể cân nhắc nếu use case chỉ quan tâm nhóm term trong một khoảng tần suất đã xác định, chẳng hạn phân tích một tập từ khóa trung bình phổ biến. Cần so sánh kết quả trước/sau filter, xác nhận term bị loại và đo memory/latency.

Nếu mục tiêu là group theo nguyên văn chuỗi, multi-field keyword thường phù hợp hơn.

## 11. Quản lý field data cache

Field data cache giữ fielddata và global ordinals đã build. Việc build các cấu trúc này tốn chi phí nên mặc định Elasticsearch giữ chúng trong cache. Mặc định cache size không giới hạn riêng; cache có thể tăng tới giới hạn của fielddata circuit breaker.

Nếu cấu hình cache size, Elasticsearch có thể loại bỏ các entry ít được cập nhật gần đây khi đạt giới hạn. Các request sau đó có thể phải build lại cache, làm tăng latency.

### 11.1. Field data cache size

Setting **indices.fielddata.cache.size** là static, mặc định không giới hạn. Nếu đặt, giới hạn phải thấp hơn fielddata circuit breaker limit. Ví dụ dưới đây chỉ minh họa cú pháp trong elasticsearch.yml, không phải khuyến nghị dung lượng chung:

~~~yaml
indices.fielddata.cache.size: 30%
~~~

Thay đổi static setting cần quy trình cấu hình/restart node phù hợp. Không đặt cache quá thấp vì eviction liên tục khiến global ordinals/fielddata phải build lại và gây latency spike. Cũng không tăng cache limit để che một mapping có fielddata quá lớn.

### 11.2. Fielddata circuit breaker

Fielddata breaker ước tính heap cần thiết để nạp field vào cache. Nếu thao tác có thể vượt giới hạn, Elasticsearch từ chối thay vì tiếp tục làm heap tăng không kiểm soát.

Trong tài liệu hiện hành, default của **indices.breaker.fielddata.limit** là 40% JVM heap và overhead mặc định là 1.03. Đây là giới hạn breaker, không phải dung lượng heap nên dành riêng cho fielddata.

Không tăng breaker limit chỉ để bỏ lỗi. Breaker không theo dõi hoàn hảo mọi loại bộ nhớ và không bảo đảm node không thể gặp OutOfMemoryError.

## 12. Request breaker và parent breaker

Không phải mọi lỗi circuit breaker đều là fielddata breaker.

| Breaker | Phạm vi điển hình | Hướng điều tra |
|---|---|---|
| Fielddata breaker | Nạp fielddata/global ordinals | Mapping, fielddata, cardinality, ordinals |
| Request breaker | Cấu trúc tạm của request như aggregation buckets | Giảm buckets, phạm vi query, concurrency |
| In-flight requests breaker | Request đang truyền/được xử lý | Kích thước request, concurrency |
| Parent breaker | Tổng bộ nhớ được theo dõi | Heap pressure toàn node và các breaker con |

Default hiện hành của **indices.breaker.request.limit** là 60% JVM heap. Parent breaker mặc định phụ thuộc cấu hình real-memory accounting; với **indices.breaker.total.use_real_memory=true**, limit mặc định là 95% heap. Các con số này là default tham khảo theo version, không phải mục tiêu heap utilization cần đạt.

Khi nhận lỗi breaker, đọc tên breaker và estimated bytes trong error response. Không tăng mọi breaker cùng lúc.

## 13. Theo dõi heap và fielddata

Dùng CAT API để quan sát nhanh trên terminal hoặc Kibana Console:

~~~http
GET _cat/fielddata?v&bytes=mb
~~~

Chỉ xem một số field:

~~~http
GET _cat/fielddata/body,description,brand?v&bytes=mb
~~~

CAT API dành cho con người đọc. Ứng dụng monitoring nên dùng Nodes Stats API.

### 13.1. Nodes Stats API

~~~http
GET _nodes/stats/indices/fielddata,breaker?human
~~~

Có thể lọc field cụ thể trong response bằng query parameter fields khi API hỗ trợ:

~~~http
GET _nodes/stats/indices/fielddata?human&fields=brand.keyword
~~~

### 13.2. Index stats

~~~http
GET products-lab/_stats/fielddata?human&fields=brand.keyword
~~~

### 13.3. Heap theo node

~~~http
GET _cat/nodes?v=true&h=name,heap.percent,ram.percent,cpu,load_1m
~~~

Khi heap tăng, xem đồng thời:
- JVM heap percent và garbage collection.
- Fielddata memory và evictions.
- Breaker tripped count.
- Request breaker và aggregation latency.
- Shard distribution trên từng node.
- Số lượng document, cardinality và segment count.
- Query concurrency và refresh rate.

Một node có heap cao chưa đủ để kết luận fielddata là nguyên nhân. Hãy đối chiếu số liệu fielddata, breaker, query và heap theo thời gian.

## 14. Xóa fielddata cache khi cần

Có thể xóa fielddata cache bằng clear cache API:

~~~http
POST products-lab/_cache/clear?fielddata=true
~~~

Hoặc giới hạn field:

~~~http
POST articles-lab/_cache/clear?fielddata=true&fields=body
~~~

Thao tác này có thể giải phóng bộ nhớ cache hiện tại, nhưng request tiếp theo cần fielddata/global ordinals có thể phải build lại. Điều đó gây latency spike và ảnh hưởng các search đang chạy. Đây không phải giải pháp lâu dài cho mapping/query gây tiêu tốn heap.

Chỉ clear cache khi có lý do vận hành rõ ràng, hiểu tác động và có kế hoạch theo dõi sau thao tác.

## 15. Tối ưu aggregation để giảm heap pressure

Một số cách thực tế:

1. Dùng keyword/numeric/date có doc values thay cho text fielddata khi cần bucket theo giá trị nguyên bản.
2. Filter tập document bằng indexed fields trước aggregation.
3. Giới hạn số bucket trả về bằng size phù hợp.
4. Tránh aggregation trên field high-cardinality nếu không cần thiết.
5. Không chạy nhiều aggregation lớn đồng thời trên cùng node.
6. Dùng composite aggregation khi cần duyệt nhiều bucket theo trang thay vì yêu cầu một terms aggregation với size cực lớn.
7. Đo tác động của global ordinals và eager loading.
8. Dùng Search Profile để xác định phần query/aggregation tốn thời gian; profile không thay thế việc đo heap và breaker.
9. Đánh giá số shard và shard size vì mỗi shard copy có cấu trúc ordinals riêng.
10. Tách workload analytics nặng khỏi workload search tương tác khi kiến trúc cho phép.

Không giả định tăng size/shard_size luôn tăng heap theo một công thức cố định. Hãy benchmark theo cardinality, số document match, shard count và concurrency.

## 16. Tối ưu mapping ngay từ đầu

Mapping quyết định dữ liệu nào được index và cấu trúc nào được tạo. Một mapping sản phẩm thực tế:

~~~http
PUT catalog-v1
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "created_at": {
        "type": "date"
      },
      "description": {
        "type": "text"
      }
    }
  }
}
~~~

Mapping này cho phép:
- Search tên và mô tả bằng match query.
- Sort/aggregate tên qua name.keyword.
- Filter/aggregate brand, category và tags bằng keyword.
- Sort/aggregate price và created_at bằng doc values.
- Không bật fielddata trên description.

### 16.1. Tránh dynamic mapping ngoài ý muốn

Dữ liệu log, metadata hoặc user-generated fields có thể tạo nhiều field động và mapping phình to. Dùng dynamic templates, explicit mappings hoặc flattened cho object map phù hợp để kiểm soát schema. Flattened có semantics và khả năng query khác keyword/text; cần xác nhận phù hợp với use case.

### 16.2. Chọn keyword hay text

- Keyword: mã định danh, trạng thái, category, email, tag, brand, hostname và giá trị cần giữ nguyên.
- Text: tiêu đề, mô tả, nội dung email, message và dữ liệu cần analyzer.
- Multi-field: cùng giá trị cần full-text search và sort/aggregation.
- Numeric/date: số liệu và thời điểm cần range, sort, metric aggregation.

Không dùng text chỉ vì đầu vào là chuỗi. Kiểu dữ liệu cần phản ánh cách ứng dụng truy vấn và phân tích field.

## 17. Truy cập doc values trong script

Trong Painless search script, cú pháp doc['field'] truy cập doc values khi field hỗ trợ. Đây thường là cách hiệu quả để đọc một field trên nhiều document.

Ví dụ script_fields tính margin:

~~~http
GET products-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) { return doc['price'].value - doc['cost'].value; } return null;"
      }
    }
  }
}
~~~

Trước khi đọc value, kiểm tra field có trong mapping và document có giá trị. Với alias nhiều index có schema không đồng nhất, có thể dùng doc.containsKey('field') để kiểm tra field có trong mapping context rồi mới truy cập.

Với field multi-valued, không giả định value là một giá trị duy nhất. Kiểm tra size và lặp qua các phần tử theo semantics cần thiết.

### 17.1. Text field trong script

doc['description'] không hoạt động theo doc values mặc định vì text field không bật doc values. Bật fielddata sẽ cho phép đọc các token đã phân tích nhưng có thể tốn heap lớn. Nếu chỉ cần giá trị chuỗi nguyên bản cho top hits, cân nhắc _source; nếu cần truy cập thường xuyên hoặc aggregation, thiết kế keyword sub-field.

## 18. Trả doc values trong search response

Có thể dùng docvalue_fields để lấy một số field từ doc values mà không cần trả toàn bộ _source:

~~~http
GET products-lab/_search
{
  "_source": false,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "docvalue_fields": [
    "brand",
    "price",
    "created_at"
  ],
  "size": 10
}
~~~

Các giá trị được trả trong phần fields của từng hit. Field phải hỗ trợ doc values; text field thông thường không phù hợp cho docvalue_fields.

Nếu cần một vài field JSON hoặc object lồng nhau, source filtering có thể phù hợp hơn. Hãy chọn cách lấy dữ liệu theo kiểu field và payload thực tế.

## 19. Global ordinals: cân bằng refresh và search

Khi dùng eager_global_ordinals=true, Elasticsearch build global ordinals trong refresh trước khi đưa thay đổi mới ra search. Điều này có thể giảm thời gian query đầu tiên nhưng tăng thời gian refresh và công việc trên write path.

| Workload | Hướng cân nhắc |
|---|---|
| Indexing nhiều, aggregation hiếm | Lazy loading thường phù hợp hơn |
| Search aggregation thường xuyên, refresh vừa phải | Đo eager loading trên field được dùng nhiều |
| Field cardinality rất cao | Theo dõi heap và thời gian build; có thể cần đổi mô hình aggregation |
| Nhiều segment nhỏ do refresh dày | Xem lại refresh interval và ingest pattern |
| Join field hoặc parent-child | Theo dõi global ordinals và chi phí rebuild |

Đừng bật eager global ordinals để chữa một query aggregation không phù hợp. Trước tiên kiểm tra mapping, cardinality, shard size và tần suất refresh.

## 20. Quy trình điều tra heap tăng

Khi node có heap pressure hoặc fielddata breaker, đi theo quy trình:

1. **Xác định node:** node nào có heap cao, node đó đang giữ shard nào?
2. **Đọc breaker:** lỗi đến từ fielddata, request hay parent breaker?
3. **Xem fielddata cache:** field nào dùng nhiều memory nhất?
4. **Kiểm tra mapping:** field đó là text, keyword, join hay loại khác?
5. **Kiểm tra cardinality:** field có số giá trị duy nhất lớn không?
6. **Tìm query gây tải:** terms aggregation, sort, script hoặc join nào đang dùng field?
7. **Kiểm tra concurrency:** nhiều dashboard/query có chạy cùng lúc không?
8. **Chọn sửa đổi nhỏ:** chuyển sang keyword multi-field, giới hạn query, thay execution strategy hoặc điều chỉnh eager loading.
9. **Đo lại:** heap, breaker, latency, refresh và kết quả aggregation.
10. **Kiểm thử sau thay đổi:** đảm bảo kết quả nghiệp vụ không mất token/giá trị cần thiết.

Không tăng JVM heap hoặc breaker limit trước khi xác định cấu trúc nào đang tiêu tốn bộ nhớ. Heap lớn hơn có thể trì hoãn vấn đề nhưng cũng làm garbage collection dài hơn nếu dữ liệu heap tiếp tục tăng.

## 21. Ví dụ điều tra hoàn chỉnh

Giả sử dashboard aggregation theo message bị lỗi fielddata disabled. Một kỹ sư bật fielddata=true để query chạy, sau đó heap tăng và fielddata breaker bị kích hoạt.

Điều tra:

- message là text field chứa log tự do.
- Analyzer tạo nhiều token và nhiều giá trị duy nhất.
- Aggregation cần nhóm theo nguyên văn message, nhưng fielddata trả token chứ không trả câu message nguyên bản.
- Việc bật fielddata làm tăng heap và không đáp ứng semantics cần thiết.

Cách sửa:

1. Xác định dashboard thực sự muốn nhóm theo message nguyên bản, message template hay token.
2. Nếu cần message template, tạo field keyword đã chuẩn hóa ở ingest time.
3. Nếu cần toàn văn, giữ message là text để search.
4. Dùng keyword multi-field hoặc field dẫn xuất có cardinality được kiểm soát.
5. Backfill document cũ nếu thêm field.
6. Chuyển aggregation sang field mới.
7. Tắt fielddata trên message sau khi xác nhận không còn query phụ thuộc.
8. Theo dõi cache và heap sau khi cache cũ được giải phóng tự nhiên hoặc được clear theo kế hoạch.

Không aggregate theo raw message nếu mỗi dòng log gần như duy nhất; hãy tạo template key như "GET /orders/{id}" hoặc loại event phù hợp với mục tiêu thống kê.

## 22. Java API Client và Spring Data Elasticsearch

### 22.1. Giữ mapping rõ ràng

Trong ứng dụng Java, định nghĩa schema bằng index template hoặc mapping được quản lý phiên bản. Với cùng một thuộc tính cần search và aggregate, mapping nên tạo text cùng keyword sub-field. Không để dynamic mapping tự suy ra text cho mọi chuỗi nghiệp vụ.

Ví dụ mapping REST được quản lý cùng migration:

~~~http
PUT catalog-v1/_mapping
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
~~~

### 22.2. Query bằng Java API Client

Ví dụ terms aggregation trên keyword field:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class CatalogSearchService {
    private final ElasticsearchClient client;

    public CatalogSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> aggregateByBrand()
            throws Exception {
        return client.search(s -> s
                .index("catalog-v1")
                .size(0)
                .aggregations("brands", a -> a
                    .terms(t -> t
                        .field("brand")
                        .size(20)
                    )
                ),
            ProductDocument.class
        );
    }
}
~~~

Trong ví dụ, brand là keyword nên terms aggregation có thể dùng doc values và global ordinals. Nếu field là text, hãy trỏ sang brand.keyword thay vì bật fielddata một cách máy móc.

Builder cụ thể có thể thay đổi theo phiên bản elasticsearch-java; kiểm tra dependency version của dự án.

### 22.3. Spring Data Elasticsearch

Với Spring Data Elasticsearch:
- Dùng @Field(type = FieldType.Text) cho nội dung full-text.
- Dùng keyword sub-field hoặc field keyword riêng cho sorting/aggregation.
- Dùng explicit mapping/index template cho các field có semantics quan trọng.
- Tạo query/aggregation trên field keyword hoặc numeric có doc values.
- Tránh bật fielddata=true trong annotation/mapping nếu chưa có use case token aggregation rõ ràng.
- Quản lý thay đổi mapping và backfill document cũ bằng migration có kiểm soát.

Repository abstraction không làm thay đổi memory model của Elasticsearch. Một aggregation chạy qua Spring Data vẫn tiêu tốn fielddata/global ordinals và request memory như khi gửi Query DSL trực tiếp.

## 23. Những lỗi tối ưu thường gặp

| Lựa chọn sai | Hậu quả | Hướng sửa |
|---|---|---|
| Bật fielddata cho mọi text field | Heap tăng mạnh | Dùng keyword multi-field |
| Aggregate raw log message | Cardinality cao và bucket nhiều | Tạo normalized/template field |
| Dùng text khi cần exact value | Aggregation theo token | Dùng keyword |
| Tắt doc values không kiểm tra workload | Sort/script/aggs lỗi hoặc không khả dụng | Giữ doc values cho field cần đọc theo document |
| Bật eager ordinals mọi nơi | Refresh chậm và heap tăng | Chỉ bật field thường xuyên được bucket |
| Để lazy ordinals trong workload nhạy P99 mà không warm-up | Query đầu tiên có latency spike | Đánh giá eager loading |
| Đặt fielddata cache quá thấp | Eviction và rebuild liên tục | Sửa mapping/query trước, sau đó mới cân nhắc cache limit |
| Tăng breaker limit để hết lỗi | Tăng nguy cơ OOM | Giảm memory demand và concurrency |
| Clear cache lặp lại | Query tiếp theo phải build lại | Xử lý nguyên nhân cache phình |
| Đọc _source cho hàng triệu document trong script | CPU/IO và latency tăng | Ưu tiên doc values |
| Dùng doc-value-only cho filter nóng | Query chậm hơn inverted index | Bật index cho field cần filter thường xuyên |
| Thêm multi-field nhưng quên backfill | Document cũ thiếu sub-field | update_by_query hoặc reindex |
| Chỉ nhìn heap.percent | Không biết thành phần nào dùng heap | Đọc fielddata, breaker và query metrics |

## 24. Checklist trước khi bật fielddata hoặc thay đổi cache

Trước khi bật fielddata, trả lời các câu hỏi:

- Tôi cần token đã phân tích hay chuỗi nguyên bản?
- Có thể dùng keyword sub-field không?
- Field có cardinality và số document khoảng bao nhiêu?
- Aggregation chạy trên toàn index hay tập đã filter?
- Fielddata sẽ được dùng trên bao nhiêu shard copies?
- Heap còn bao nhiêu sau khi tính các workload khác?
- Có thể tạo field chuẩn hóa ở ingest time không?
- Kết quả aggregation có chấp nhận bỏ term theo frequency filter không?
- Có test latency spike lần load đầu và breaker behavior chưa?
- Có phương án rollback mapping/query không?

Trước khi đặt fielddata cache size hoặc breaker limit:

- Xác định cache memory và breaker hiện tại.
- Kiểm tra eviction/rebuild.
- Kiểm tra nhiều request đồng thời.
- Xem cache limit là cơ chế kiểm soát, không phải thay thế mapping đúng.
- Thay đổi trong staging và theo dõi sau restart nếu setting là static.

## 25. Bài tập thực hành

### Bài 1 — So sánh inverted index và doc values

Tạo index có keyword, text, numeric và date. Chạy term query, sort và aggregation; mô tả cấu trúc nào phục vụ từng thao tác.

### Bài 2 — Multi-field

Tạo name kiểu text với keyword sub-field. Dùng match trên name và terms aggregation trên name.keyword. So sánh kết quả.

### Bài 3 — Fielddata trên text

Trong môi trường lab, bật fielddata cho body. Chạy terms aggregation và quan sát các token được tạo bởi analyzer. Tắt fielddata sau khi hoàn thành.

### Bài 4 — Đo cardinality

Tạo hai field: category có ít giá trị duy nhất và request_id có nhiều giá trị duy nhất. So sánh fielddata/global ordinals memory khi aggregate.

### Bài 5 — Eager global ordinals

Chạy workload aggregation với lazy và eager_global_ordinals. Đo first-query latency, refresh time và heap.

### Bài 6 — Frequency filter

Thử fielddata_frequency_filter với min/max khác nhau. Ghi lại term bị loại và xác định liệu kết quả phân tích có còn đúng yêu cầu không.

### Bài 7 — Circuit breaker

Trong lab, chạy aggregation có cardinality lớn và quan sát _nodes/stats/breaker. Phân biệt fielddata breaker với request breaker.

### Bài 8 — Backfill multi-field

Thêm keyword sub-field cho index đã có dữ liệu. Kiểm tra document cũ trước/sau update_by_query hoặc reindex.

### Bài 9 — Docvalue_fields

Dùng docvalue_fields để lấy brand, price và created_at với _source=false. So sánh payload với source filtering.

### Bài 10 — Điều tra heap

Mô phỏng heap tăng do text fielddata hoặc global ordinals. Viết báo cáo gồm metric, mapping, query nguyên nhân, cách sửa và kết quả benchmark.

## 26. Kiến thức cần ghi nhớ

- Inverted index trả document theo term; doc values trả giá trị field theo document.
- Doc values là cấu trúc columnar trên disk, tối ưu cho sort, aggregation và script access.
- Hầu hết field types hỗ trợ doc values đều bật mặc định; text và match_only_text không bật mặc định.
- Doc-value-only field tiết kiệm inverted index nhưng query chậm hơn index structure.
- Fielddata chứa token đã phân tích của text field và được giữ trong JVM heap.
- Bật fielddata trên text có thể gây heap pressure và latency spike; thường nên dùng keyword multi-field.
- Global ordinals thống nhất ordinal giữa các segment trong shard và cũng dùng heap trong field data cache.
- Cardinality cao, nhiều segment, nhiều shard copies và aggregation concurrency có thể làm memory tăng.
- eager_global_ordinals chuyển chi phí build sang refresh, giảm khả năng query đầu tiên bị spike nhưng tăng refresh time/heap.
- fielddata_frequency_filter lọc term theo document frequency từng segment; nó có thể làm thay đổi kết quả aggregation.
- Field data cache mặc định không có giới hạn riêng và tăng tới fielddata breaker; cache size setting là static.
- Fielddata breaker khác request breaker; đọc đúng tên breaker trước khi xử lý.
- Dùng CAT fielddata, Nodes Stats, index stats và breaker stats để xác định field/node gây áp lực.
- Clear cache chỉ giải phóng tạm thời; lần query sau có thể phải build lại.
- Multi-field thêm sau không tự backfill document cũ; cần update_by_query hoặc reindex.
- Mapping, cardinality và query scope cần được thiết kế cùng nhau.

Doc values giúp Elasticsearch đọc giá trị field hiệu quả cho các thao tác đi từ document tới field. Fielddata và global ordinals giải quyết những nhu cầu đặc thù nhưng dùng JVM heap, nên có thể ảnh hưởng toàn bộ node khi dữ liệu hoặc aggregation tăng. Thiết kế mapping đúng và quan sát cache/breaker trước khi thay đổi cấu hình là nền tảng để tối ưu tìm kiếm ổn định.

## 27. Tài liệu tham khảo

- [Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Text field type and fielddata](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text)
- [Field data cache settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/field-data-cache-settings)
- [Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [Eager global ordinals](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/eager-global-ordinals)
- [Accessing document fields in scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-fields)
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Get field data cache information](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-fielddata)
- [Clear cache API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-clear-cache)
- [Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors)
