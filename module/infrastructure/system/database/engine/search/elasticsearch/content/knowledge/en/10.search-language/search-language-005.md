# Tách trường theo ngôn ngữ và lựa chọn analyzer tương ứng

## 1. Bài toán tìm kiếm đa ngôn ngữ

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch phục vụ lập chỉ mục document, tìm kiếm toàn văn, Query DSL, đánh giá relevance scoring, aggregation, vector search và kết nối từ Java hoặc Spring Data Elasticsearch. Khi hệ thống phục vụ nhiều ngôn ngữ, cùng một sản phẩm hoặc bài viết có thể có bản tiếng Việt, tiếng Anh và các bản dịch khác. Mỗi ngôn ngữ có cách tách từ, từ dừng, biến đổi hình thái và cách viết khác nhau. Một analyzer duy nhất thường không thể đáp ứng tốt mọi nội dung.

Ví dụ sản phẩm có hai bản tiêu đề:

| Ngôn ngữ | Tiêu đề |
| --- | --- |
| Tiếng Việt (`vi`) | `Giày chạy bộ nhẹ` |
| Tiếng Anh (`en`) | `Lightweight running shoes` |

Người dùng gõ `running`, `run` hoặc `giày chạy`. Với tiếng Anh, analyzer `english` có cơ chế stemming để kết nối một số biến thể từ như `running` và `run`. Với tiếng Việt, Elasticsearch không có analyzer dựng sẵn tên `vietnamese` trong bộ language analyzer chuẩn; `standard` là điểm xuất phát để thử nghiệm, nhưng thường chỉ tách theo ranh giới Unicode mà chưa hiểu đầy đủ các từ nhiều âm tiết như `chạy bộ`.

**Mục tiêu bài học:** tổ chức dữ liệu thành **field riêng theo ngôn ngữ** để mỗi field có analyzer thích hợp; chọn field truy vấn theo ngôn ngữ của người dùng; thiết kế fallback, kiểm tra relevancy và bảo trì mapping khi bổ sung ngôn ngữ.

Sau bài này, người học có thể:

1. Phân biệt ngôn ngữ gốc của document, ngôn ngữ bản dịch và ngôn ngữ câu truy vấn.
2. Thiết kế mapping có `title.vi`, `title.en`, `description.vi`, `description.en` với analyzer tương ứng.
3. Phân biệt **field chứa bản dịch khác nhau** với **multi-field dùng nhiều analyzer cho cùng một giá trị**.
4. Dùng `_analyze`, `match`, `multi_match` và `bool` để kiểm chứng truy vấn theo locale.
5. Quyết định khi nào dùng tìm kiếm trong một ngôn ngữ, truy vấn fallback, lọc theo ngôn ngữ nguồn hoặc cần dịch truy vấn.
6. Biết giới hạn của `standard` trên tiếng Việt và khi nào cần custom analyzer, pipeline tách từ hoặc index mới.

## 2. Tách ba khái niệm “ngôn ngữ”

Trong một hệ thống đa ngôn ngữ, ba thông tin sau không nhất thiết giống nhau:

| Khái niệm | Ví dụ | Được dùng để làm gì? |
| --- | --- | --- |
| **Ngôn ngữ nguồn** (`source_language`) | Tác giả viết nội dung gốc bằng `vi` | Lưu metadata, lọc theo nguồn xuất bản hoặc áp dụng chính sách nội dung. |
| **Ngôn ngữ bản dịch** | Một document có cả `title.vi` và `title.en` | Chọn analyzer và lựa chọn bản hiển thị phù hợp người đọc. |
| **Ngôn ngữ truy vấn** | Người dùng chọn giao diện `en` và gõ `running shoes` | Chọn nhóm field cần tìm và cách xử lý câu truy vấn. |

Một document có `source_language: "vi"` vẫn có thể có bản dịch `title.en` hợp lệ. Vì vậy, **lọc `source_language=vi` không tương đương tìm trong các field tiếng Việt**. Nếu ứng dụng muốn cho người dùng tìm mọi nội dung đã dịch sang tiếng Việt, chỉ định `title.vi`/`description.vi` có thể là đủ; filter theo `source_language` chỉ cần khi nghiệp vụ muốn ưu tiên hoặc giới hạn văn bản gốc.

Mã ngôn ngữ nên được chuẩn hóa từ phía ứng dụng (ví dụ `vi`, `en`, `fr`; nếu cần phân biệt vùng có thể dùng mã theo chuẩn BCP 47 như `pt-BR` ở metadata). Tên field trong ví dụ dùng một tập mã cố định để dễ kiểm soát mapping. **Không nối trực tiếp chuỗi locale không được kiểm tra từ người dùng vào đường dẫn field**: hãy đối chiếu với whitelist ngôn ngữ mà ứng dụng hỗ trợ.

## 3. Hai cách thường bị nhầm: field theo ngôn ngữ và multi-field

### 3.1. Field khác nhau giữ các bản dịch khác nhau

Document:

```json
{
  "product_id": "p-101",
  "source_language": "vi",
  "title": {
    "vi": "Giày chạy bộ nhẹ",
    "en": "Lightweight running shoes"
  }
}
```

Mapping được thiết kế:

- `title.vi` là `text`, phân tích bằng analyzer lựa chọn cho tiếng Việt.
- `title.en` là `text`, phân tích bằng `english`.

Giá trị của hai field **không giống nhau**; đây là hai bản dịch. Khi ứng dụng tìm tiếng Anh, nó chọn `title.en`. Khi tìm tiếng Việt, nó chọn `title.vi`. Có thể có document chỉ có một bản dịch; field còn lại được xem là thiếu cho tới khi quá trình dịch bổ sung.

### 3.2. Multi-field tạo nhiều cách phân tích **cùng một** giá trị

Ví dụ khác:

```json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "english": {
            "type": "text",
            "analyzer": "english"
          },
          "raw": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Ở đây cả `title`, `title.english` và `title.raw` đều được tạo từ **cùng một giá trị `_source.title`**, chứ không phải các bản dịch. Cách này có ích khi muốn thử hai chiến lược analyzer hoặc thêm keyword để sort/aggregation. Nó **không** tự dịch `"Giày chạy bộ"` thành `"Running shoes"`. Nếu đem analyzer `english` áp lên văn bản tiếng Việt, kết quả cũng không trở thành tiếng Anh.

| Yêu cầu | Cấu trúc phù hợp |
| --- | --- |
| Có bản dịch tiếng Việt và bản dịch tiếng Anh | Hai field độc lập `title.vi` và `title.en`. |
| Cùng nội dung tiếng Anh cần tìm theo stem và so khớp nguyên văn | Multi-field `title.en` (`text` + `english`) và `title.en.raw` (`keyword`). |
| Nhiều bản dịch, mỗi bản dịch vẫn cần cả full-text và exact sort | Dùng field theo ngôn ngữ, rồi thêm keyword subfield cho từng field cần sort/group. |
| Muốn tự động dịch truy vấn hoặc nội dung | Cần pipeline dịch hoặc cơ chế tìm kiếm đa ngôn ngữ riêng; multi-field/analyzer không tự thực hiện dịch. |

### 3.3. Mô hình có field theo ngôn ngữ

```mermaid
flowchart TD
    D["Document sản phẩm"] --> V["title.vi<br/>standard / analyzer tiếng Việt"]
    D --> E["title.en<br/>english"]
    D --> VD["description.vi<br/>standard"]
    D --> ED["description.en<br/>english"]
    Q["Query + locale"] --> R{"Locale hỗ trợ?"}
    R -->|"vi"| V
    R -->|"en"| E
    R -->|"khác"| F["Fallback có kiểm soát"]
    V --> S["_search và tính điểm theo field"]
    E --> S
    VD --> S
    ED --> S
```

Sơ đồ chỉ thể hiện việc **định tuyến field**. Bản thân Elasticsearch không tự nhận diện ngôn ngữ, dịch nội dung hoặc chuyển câu truy vấn tiếng Việt sang tiếng Anh chỉ vì mapping chứa nhiều field.

## 4. Chọn analyzer cho từng ngôn ngữ

Analyzer quyết định term tạo ra từ văn bản. Analyzer ở thời điểm index và analyzer ở thời điểm search cần tương thích để truy vấn tìm được các term đã lập chỉ mục.

| Ngôn ngữ/loại dữ liệu | Lựa chọn ban đầu | Vì sao và giới hạn |
| --- | --- | --- |
| Tiếng Anh tự nhiên | `english` | Có stop words/stemming tiếng Anh; giúp tìm biến thể của từ nhưng có thể gom những từ nghiệp vụ cần giữ riêng. |
| Tiếng Pháp | `french` | Các thành phần phân tích phù hợp tiếng Pháp; cần thử dữ liệu thật và tên riêng. |
| Tiếng Đức | `german` | Hỗ trợ biến thể hình thái tiếng Đức; nên kiểm tra từ ghép, thuật ngữ kỹ thuật và tên thương hiệu. |
| Tiếng Việt | `standard` làm baseline | Giữ dấu và tách token theo Unicode, nhưng có thể tách một từ ghép nhiều âm tiết thành nhiều token. Cần đánh giá tokenizer tiếng Việt chuyên biệt nếu yêu cầu cao. |
| Mã sản phẩm, quốc gia, category code, `source_language` | **Mapping `keyword`** | Giữ giá trị để lọc chính xác, sorting và aggregation; không cần stemming. |
| Bản dịch mà người dùng vừa muốn full-text vừa muốn sort | `text` với analyzer của ngôn ngữ, thêm subfield `keyword` | Phân tách nhu cầu tìm theo từ và nhu cầu dùng nguyên chuỗi. |

**Lưu ý cho tiếng Việt:** `"học máy"`, `"máy học"`, `"điện thoại"` là các ví dụ cho thấy không thể suy luận mọi ranh giới từ bằng dấu cách. ASCII folding còn có thể khiến các từ khác dấu bị nhập làm một. Không nên mặc định bỏ dấu, dịch thuật tự động hoặc áp dụng stemming tiếng Anh cho toàn bộ nội dung tiếng Việt. Nếu dùng plugin tokenizer hoặc dịch vụ xử lý ngôn ngữ bên ngoài, phải quản lý phiên bản, chất lượng, chi phí và khả năng tái lập khi index lại.

### 4.1. Dùng `_analyze` để thử mà chưa tạo index

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Giày chạy bộ nhẹ"
}

POST /_analyze
{
  "analyzer": "english",
  "text": "Lightweight running shoes"
}

POST /_analyze
{
  "analyzer": "standard",
  "text": "Introduction to machine learning"
}

POST /_analyze
{
  "analyzer": "english",
  "text": "Introduction to machine learning"
}
```

Quan sát mảng `tokens` của response, đặc biệt `token` và `position`. Ví dụ với `english`, `running` thường được stem về `run`; với `standard`, `running` vẫn là `running`. Các token cụ thể phải được kiểm tra trên phiên bản Elasticsearch đang chạy; không thay việc chạy thử bằng kết luận chỉ dựa trên tên analyzer.

## 5. Xây dựng mapping có bản dịch tiếng Việt và tiếng Anh

Tạo index `lab_search_lang_005` trong môi trường học tập. Trước khi chạy `PUT`, kiểm tra index có đang tồn tại hay không; nếu cùng tên được người khác sử dụng, chọn tên lab khác và thay nhất quán các request bên dưới.

```http
HEAD /lab_search_lang_005
```

Nếu chưa tồn tại, tạo index với mapping tường minh:

```http
PUT /lab_search_lang_005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "source_language": { "type": "keyword" },
      "title": {
        "type": "object",
        "dynamic": "strict",
        "properties": {
          "vi": {
            "type": "text",
            "analyzer": "standard",
            "fields": {
              "raw": { "type": "keyword", "ignore_above": 256 }
            }
          },
          "en": {
            "type": "text",
            "analyzer": "english",
            "fields": {
              "raw": { "type": "keyword", "ignore_above": 256 }
            }
          }
        }
      },
      "description": {
        "type": "object",
        "dynamic": "strict",
        "properties": {
          "vi": { "type": "text", "analyzer": "standard" },
          "en": { "type": "text", "analyzer": "english" }
        }
      }
    }
  }
}
```

Giải thích những quyết định quan trọng:

- `title` và `description` là object chứa bản dịch; mỗi field con có **một analyzer index-time rõ ràng**. Các giá trị được đưa vào Lucene theo đúng mapping field mà chúng thuộc về.
- `title.vi.raw` và `title.en.raw` chứa nguyên chuỗi cho sắp xếp/tổng hợp chính xác, không tự mang thứ tự từ điển theo locale; sắp xếp ngôn ngữ học có thể cần normalizer/ICU collation chuyên biệt.
- `product_id`, `category`, `source_language` là `keyword` để dùng trong `term` filter hoặc aggregation.
- `dynamic: strict` giúp phát hiện lỗi chính tả như `title.vn` hoặc mã ngôn ngữ chưa được khai báo, giảm nguy cơ vô tình tạo hàng trăm field không kiểm soát.
- `number_of_replicas: 0` chỉ phù hợp ví dụ một node. Production cần thiết kế replica/availability theo nhu cầu.

Khi thêm ngôn ngữ, ví dụ `fr`, có thể thêm field mới dưới `title.properties` và `description.properties` bằng Update Mapping API, nếu không xung đột với field cũ. Nhưng dữ liệu đã lập chỉ mục **không tự có bản dịch**; cần nguồn bản dịch thực tế và backfill/upsert. Đổi analyzer của field đã index dữ liệu thường đòi hỏi index mới và reindex.

## 6. Ghi dữ liệu mẫu với nhiều bản dịch

Ba document dưới đây có hai bản dịch tiêu đề/mô tả nhưng khác nhau ở `source_language`, giúp kiểm chứng tính độc lập của ngôn ngữ nguồn và bản dịch:

```http
PUT /lab_search_lang_005/_doc/p-101?refresh=wait_for
{
  "product_id": "p-101",
  "category": "shoes",
  "source_language": "vi",
  "title": {
    "vi": "Giày chạy bộ nhẹ",
    "en": "Lightweight running shoes"
  },
  "description": {
    "vi": "Giày dành cho người tập chạy mỗi sáng",
    "en": "Comfortable shoes for everyday runners"
  }
}

PUT /lab_search_lang_005/_doc/p-102?refresh=wait_for
{
  "product_id": "p-102",
  "category": "shoes",
  "source_language": "en",
  "title": {
    "vi": "Giày đi bộ nữ",
    "en": "Walking shoes for women"
  },
  "description": {
    "vi": "Thiết kế êm cho đi bộ",
    "en": "Comfortable walking sneakers"
  }
}

PUT /lab_search_lang_005/_doc/c-201?refresh=wait_for
{
  "product_id": "c-201",
  "category": "course",
  "source_language": "vi",
  "title": {
    "vi": "Hướng dẫn học máy",
    "en": "Introduction to machine learning"
  },
  "description": {
    "vi": "Khóa học phân tích dữ liệu",
    "en": "An introductory course on machine learning"
  }
}
```

Các ID cố định giúp chạy lại mà không tạo document trùng. Tham số `refresh=wait_for` chờ refresh để truy vấn tìm kiếm nhận được dữ liệu mới, phù hợp kiểm thử nhỏ; không nên buộc chờ trên mọi request trong workload ingest lớn nếu nghiệp vụ không yêu cầu.

Kiểm tra:

```http
GET /lab_search_lang_005/_count

GET /lab_search_lang_005/_mapping
```

Kỳ vọng `_count.count = 3` trên index lab mới tạo. Nếu index đã có dữ liệu từ trước thì không nên áp dụng assertion này, cũng không được xóa index nếu chưa xác minh quyền sở hữu.

## 7. Kiểm chứng analyzer gắn với từng field

Sau khi tạo mapping, gọi `POST /{index}/_analyze` với tên field cụ thể:

```http
POST /lab_search_lang_005/_analyze
{
  "field": "title.vi",
  "text": "Giày chạy bộ nhẹ"
}

POST /lab_search_lang_005/_analyze
{
  "field": "title.en",
  "text": "Lightweight running shoes"
}

POST /lab_search_lang_005/_analyze
{
  "field": "description.en",
  "text": "Comfortable shoes for everyday runners"
}
```

Đọc token của từng field, đặc biệt dấu tiếng Việt còn được giữ hay đã biến đổi và tiếng Anh có stop word/stemming như mong đợi hay không. Nếu dùng `title.vi.raw`, đây là subfield `keyword` cho chuỗi nguyên vẹn; đừng mặc định kết quả phân tích phải giống `title.vi`.

**Quy tắc thực hành:** phải xác minh **hai phía**: term được tạo lúc index và term được tạo lúc search. Nếu đổi `search_analyzer` nhưng không thay index-time analyzer, có thể tạo ra term không tồn tại trong index, dẫn đến false negative. Đổi `analyzer` để “sửa” field đã lưu dữ liệu thường cần index mới/reindex, vì những term Lucene cũ không tự được phân tích lại.

## 8. Chọn field tìm kiếm theo ngôn ngữ truy vấn

### 8.1. Người dùng tìm bằng tiếng Anh

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "match": {
      "title.en": {
        "query": "run"
      }
    }
  }
}
```

Kỳ vọng document `p-101` được tìm thấy: từ `running` trong tiêu đề tiếng Anh thường được `english` analyzer đưa về stem tương thích với `run`. Document `p-102` nói về `walking` nên không khớp riêng từ `run`. Hãy xem `_id` và `_score` thay vì so nguyên văn toàn bộ JSON.

### 8.2. Người dùng tìm bằng tiếng Việt

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "match": {
      "title.vi": {
        "query": "giày chạy",
        "operator": "and"
      }
    }
  }
}
```

Với dữ liệu mẫu, `p-101` chứa cả các term `giày` và `chạy`. `p-102` có `giày` nhưng không có `chạy` nên không khớp với `operator: "and"`. Đây là một cách giảm kết quả nhiễu trong bài lab, **không phải cách thay thế xử lý từ ghép tiếng Việt**; nếu corpus lớn, cần đo tỷ lệ truy vấn không kết quả khi chọn `and`.

### 8.3. Tìm trong nhiều field của **cùng một ngôn ngữ**

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "multi_match": {
      "query": "walking",
      "fields": [
        "title.en^3",
        "description.en"
      ],
      "type": "best_fields"
    }
  }
}
```

`title.en^3` ưu tiên kết quả khớp trong tiêu đề tiếng Anh; `description.en` có trọng số thấp hơn. `best_fields` dùng cơ chế tính điểm phù hợp khi query có thể khớp ở một trong nhiều field. Với dữ liệu mẫu, `p-102` là ứng viên phù hợp cho `walking`.

Các hệ số boost như `^3` phải được đo bằng tập truy vấn có nhãn. Không suy ra “gấp ba độ liên quan” theo nghĩa tuyến tính tuyệt đối, vì BM25 và các yếu tố khác vẫn tham gia tính score.

### 8.4. Chỉ tìm document có **ngôn ngữ nguồn** phù hợp

Nếu nghiệp vụ yêu cầu **chỉ nội dung có bản gốc tiếng Việt**, ta thêm filter metadata:

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title.vi": "giày"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "source_language": "vi"
          }
        }
      ]
    }
  }
}
```

Trong lab, `p-101` được trả về; `p-102` tuy có bản dịch `title.vi` nhưng có nguồn `en` nên bị loại. Đây là lựa chọn đúng **chỉ khi** muốn lọc ngôn ngữ nguồn. Nếu mục tiêu là tìm tất cả sản phẩm có bản hiển thị tiếng Việt, **không thêm** filter này.

## 9. Khi người dùng chọn locale khác: fallback và truy vấn đa ngôn ngữ

Ứng dụng thường biết locale từ giao diện hoặc hồ sơ. Một luồng xử lý hợp lý:

```mermaid
flowchart TD
    A["Nhận query và locale"] --> B["Chuẩn hóa/kiểm tra locale qua whitelist"]
    B --> C{"Locale có field được hỗ trợ?"}
    C -->|"Có"| D["Query title.{lang}, description.{lang}"]
    C -->|"Không"| E["Chọn locale fallback được cấu hình"]
    D --> F["Xem số hit, độ liên quan, nhu cầu fallback"]
    E --> F
    F --> G{"Cần mở rộng qua ngôn ngữ khác?"}
    G -->|"Có"| H["Query fallback có boost thấp / dịch query / semantic search"]
    G -->|"Không"| I["Trả kết quả theo locale chính"]
    H --> I
```

Một ví dụ mở rộng **cùng một câu query** qua tiếng Việt và tiếng Anh:

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "multi_match": {
      "query": "giày chạy",
      "fields": [
        "title.vi^4",
        "description.vi^2",
        "title.en",
        "description.en"
      ],
      "type": "best_fields"
    }
  }
}
```

Với một truy vấn tiếng Việt, các field tiếng Anh vẫn nhận **chính chuỗi tiếng Việt đó**, rồi phân tích bằng analyzer tiếng Anh; việc này **không phải dịch truy vấn**. Phương án trên có thể có ích nếu corpus lẫn ngôn ngữ hoặc từ khóa giống nhau, nhưng không bảo đảm tìm được document **chỉ có** bản tiếng Anh. Đối với fallback xuyên ngôn ngữ thực sự, cần thêm một trong các chiến lược:

- Tạo bản dịch của query (ví dụ `"giày chạy"` → `"running shoes"`) rồi tìm trong field `en`, ghi rõ đây là kết quả dịch và kiểm soát sai số.
- Lập chỉ mục bản dịch đầy đủ của nội dung trước khi tìm kiếm bằng ngôn ngữ đó.
- Dùng phương pháp semantic/vector search đa ngôn ngữ phù hợp và đánh giá chất lượng theo từng ngôn ngữ, sau đó kết hợp với lexical search nếu cần.

**Fallback hiển thị** cũng khác fallback tìm kiếm. Một document tìm được qua `title.en` nhưng không có `title.vi` thì UI có thể hiển thị tiếng Anh, kèm nhãn ngôn ngữ, hoặc yêu cầu dịch; Elasticsearch không tự sinh `title.vi`.

### 9.1. Nên dùng `best_fields` hay `cross_fields`?

`multi_match` có nhiều kiểu. `best_fields` thường dễ hiểu khi mỗi field là một đơn vị nội dung cần tìm riêng, có boost khác nhau. `cross_fields` xem nhiều field như một nhóm để tìm term trải trên các field, nhưng cách nhóm/truy vấn phụ thuộc analyzer. Các field có analyzer khác nhau như `title.vi` và `title.en` không được xem đơn giản là **một field duy nhất có cùng cách phân tích**. Khi muốn `cross_fields` hoặc `combined_fields`, hãy đối chiếu ràng buộc analyzer/phiên bản và thử trên dữ liệu thật; không mặc định dùng chúng để giải bài toán đa ngôn ngữ.

Tương tự, `most_fields` có thể hữu ích khi **cùng văn bản** được index vào nhiều field với analyzer khác nhau, nhưng việc cộng điểm của các bản dịch có thể khiến document được ưu tiên chỉ vì chứa nhiều ngôn ngữ, thay vì vì nội dung phù hợp hơn.

### 9.2. Khi nào cần filter `exists`?

Nếu ứng dụng chỉ muốn tài liệu đã có bản dịch sang tiếng Việt, có thể thêm filter `exists` cho `title.vi`:

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title.vi": "giày" } }
      ],
      "filter": [
        { "exists": { "field": "title.vi" } }
      ]
    }
  }
}
```

`exists` kiểm tra field có giá trị được index theo cách Elasticsearch hiểu; với `text` bình thường ví dụ này dễ quan sát. Nó **không thay thế** một chính sách kiểm tra “đã có bản dịch được duyệt” ở tầng dữ liệu. Nếu cần trạng thái kiểm duyệt bản dịch, hãy lưu metadata riêng như `translation_status.vi` thay vì suy đoán từ việc field tồn tại.

## 10. Một số phương án tổ chức index khác

| Mô hình | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| **Một index, field tách theo ngôn ngữ** như bài lab | Mỗi document có nhiều bản dịch; muốn lọc/tổng hợp tài liệu chung và query field theo locale | Mapping tăng theo số ngôn ngữ và loại field; cần quy ước/whitelist. |
| **Một index cho mỗi ngôn ngữ**: `catalog_vi`, `catalog_en` | Pipeline ingest, retention, quyền, analyzer hoặc lịch cập nhật độc lập theo locale | Dữ liệu có thể trùng giữa index, khó tổng hợp toàn cục; cần alias/routing và đồng bộ phiên bản bản dịch. |
| **Một document cho mỗi bản dịch** với `lang` và `content` | Mỗi bản dịch có vòng đời độc lập, cần thêm/xóa bản dịch riêng | Cần liên kết `canonical_id`, gom kết quả để tránh trả nhiều bản của một nội dung và đảm bảo analyzer phù hợp. |
| **Nested translations** (mảng `{lang, title}`) | Cần giữ quan hệ cặp `lang/title` trong một mảng nhiều bản dịch | Nested giữ tính đúng của cặp trường, **không tự chuyển analyzer theo giá trị `lang`** của cùng field `title`. |

Ví dụ có hai bản dịch trong mảng object:

```json
{
  "translations": [
    { "lang": "vi", "title": "Giày chạy bộ nhẹ" },
    { "lang": "en", "title": "Lightweight running shoes" }
  ]
}
```

Nếu mapping `translations` là `object` và query cùng điều kiện `lang=vi`, `title=running`, Elasticsearch có thể ghép điều kiện từ hai phần tử mảng khác nhau do object array được flatten khi lập chỉ mục. Dùng kiểu `nested` và `nested query` nếu phải bảo toàn việc cả hai điều kiện thuộc **cùng một** bản dịch. Tuy nhiên `translations.title` sẽ có một analyzer duy nhất cho mọi giá trị nếu không bố trí thêm field/cơ chế xử lý; chỉ thêm nested không giải quyết việc chọn analyzer theo ngôn ngữ.

Với hệ thống hỗ trợ ít ngôn ngữ ổn định, một index với `title.vi`/`title.en` thường dễ quản lý. Khi có rất nhiều ngôn ngữ hoặc mỗi locale có pipeline khác hẳn nhau, cân nhắc index theo ngôn ngữ; tránh thiết kế mapping sinh field tùy ý khi người dùng gửi locale mới vì có thể gây **mapping explosion**.

## 11. Quản lý thay đổi analyzer và thêm ngôn ngữ

Khi nhóm sản phẩm thêm tiếng Pháp `fr`:

1. Xác định có **bản dịch tiếng Pháp thật** hoặc nguồn sinh bản dịch tin cậy hay không.
2. Bổ sung `title.fr` và `description.fr` kiểu `text`, analyzer `french` trong mapping hoặc trong template áp dụng cho index mới.
3. Backfill bản dịch vào các document có dữ liệu; đo chất lượng `_analyze` và truy vấn trước khi bật locale cho người dùng.
4. Cập nhật whitelist định tuyến query và UI fallback trong ứng dụng Java/Spring Data Elasticsearch.
5. Theo dõi query zero-hit, độ trễ, dung lượng index và độ lệch relevance theo từng ngôn ngữ.

Nếu chỉ thêm **field mới**, mapping hiện hữu có thể được cập nhật bằng `PUT /{index}/_mapping`, với điều kiện không xung đột. Ví dụ trên index lab:

```http
PUT /lab_search_lang_005/_mapping
{
  "properties": {
    "title": {
      "properties": {
        "fr": { "type": "text", "analyzer": "french" }
      }
    },
    "description": {
      "properties": {
        "fr": { "type": "text", "analyzer": "french" }
      }
    }
  }
}
```

Request trên thêm mapping field tiếng Pháp **nhưng chưa tạo bản dịch `fr` trong `_source`** của document cũ. Việc dịch/backfill phải chạy riêng. Nếu thay analyzer index-time của `title.vi` từ `standard` sang một bộ tách từ tiếng Việt mới, không thể giả định việc cập nhật mapping sẽ viết lại các term đã lập chỉ mục: thường cần tạo index mới, reindex/ingest lại dữ liệu và chuyển alias ứng dụng sau kiểm chứng.

Khi thực hiện migration trên hệ thống có ghi đồng thời, cần giải quyết những cập nhật mới và delete xuất hiện trong khi copy dữ liệu, chọn chính sách dual-write/delta-sync hoặc thời gian tạm ngưng ghi thích hợp. Alias cutover không tự sao chép dữ liệu và không tự loại bỏ race condition.

### 11.1. Một thay đổi ở Java/Spring Data Elasticsearch cần những gì?

Khi thêm field `title.fr`, không chỉ sửa DTO:

- Cập nhật schema document và mapping/template có kiểm soát (hoặc migration index).
- Xác nhận serializer ghi đúng cấu trúc JSON theo ngôn ngữ.
- Cập nhật lớp xây dựng truy vấn: whitelist locale → tên field cụ thể, đặt boost và fallback chính sách.
- Cập nhật UI/response mapping để lấy đúng tiêu đề theo locale, xử lý bản dịch thiếu.
- Thêm integration test với document hai hoặc ba ngôn ngữ; kiểm tra analyzer, trường tìm kiếm, lọc nguồn, ID, _score và phân trang.

Ví dụ pseudocode của tầng ứng dụng:

```java
String language = supportedLanguages.contains(requestedLanguage)
    ? requestedLanguage
    : "vi";

String titleField = "title." + language;
String descriptionField = "description." + language;

// Dùng client Java/Spring Data Elasticsearch để tạo multi_match
// trên titleField và descriptionField, không đưa locale tùy ý
// trực tiếp vào chuỗi field của Query DSL.
```

Đây là pseudocode minh họa **quyết định chọn field**, không ràng buộc vào phiên bản API của Elasticsearch Java Client hay Spring Data Elasticsearch. Khi triển khai, dùng builder có type-safe API và phiên bản client tương thích với cluster.

## 12. Đánh giá chất lượng tìm kiếm đa ngôn ngữ

Định tuyến đúng field là bước kỹ thuật; đánh giá kết quả mới quyết định hệ thống có hoạt động tốt hay không.

| Tiêu chí | Cần hỏi gì? | Cách kiểm tra |
| --- | --- | --- |
| **Precision theo locale** | Kết quả tiếng Việt/Anh có thực sự phù hợp không? | Gán nhãn top-k kết quả cho từng ngôn ngữ và chủ đề. |
| **Recall** | Các biến thể từ và từ ghép có được tìm thấy? | Query `run/running`, `học máy`, `chạy bộ` và biến thể có/không dấu. |
| **Zero-hit rate** | Có quá nhiều truy vấn không trả kết quả vì thiếu bản dịch? | Đếm zero-hit theo locale và tình trạng dịch. |
| **Cross-language behavior** | Khi tìm tiếng Việt nhưng chỉ có tiếng Anh, hệ thống làm gì? | Kiểm tra fallback UI và quy trình dịch/semantic được thiết kế. |
| **Score calibration** | Document nhiều bản dịch có bị ưu tiên bất công? | So sánh rank giữa query một field và nhiều field có boost. |
| **Phrase/proximity** | Cụm từ tiếng Việt nhiều âm tiết có tạo false positive? | Dùng tập phrase query với những cặp từ dễ nhầm. |
| **Performance** | Nhiều field/analyzer gây chi phí thế nào? | Theo dõi kích thước index, độ trễ P95 và throughput ingest. |

Một đánh giá thực tế nên tách tập test `vi`, `en` và các ngôn ngữ khác. Thử cả truy vấn ngắn, tên riêng, thuật ngữ chuyên ngành, lỗi chính tả và câu dài. Có thể đo precision@k, nDCG hoặc MRR khi có nhãn; với từ ghép tiếng Việt, so baseline `standard` với tokenizer chuyên biệt bằng cùng corpus trước khi quyết định.

## 13. Lỗi thiết kế thường gặp

**“Có field `title.en` thì Elasticsearch tự dịch `title.vi` sang tiếng Anh.”** Không đúng. Mapping chỉ mô tả cách lập chỉ mục giá trị đã được gửi. Dịch phải xảy ra ở tầng dữ liệu hoặc dịch vụ riêng.

**“Multi-field `title.english` chính là bản dịch tiếng Anh.”** Không đúng. Multi-field nhận cùng một giá trị nguồn và phân tích theo nhiều cách; nó không sinh bản dịch.

**“Ngôn ngữ gốc là `vi` nên chỉ được tìm trong các document có `source_language=vi`.”** Chỉ đúng nếu nghiệp vụ giới hạn nguồn; một document gốc tiếng Anh vẫn có thể có bản dịch tiếng Việt và được tìm bằng `title.vi`.

**“Chỉ cần dùng analyzer `english` cho tất cả field.”** Không đúng. Stemming và stopword tiếng Anh không thay thế phân tích tiếng Việt hoặc tiếng Pháp, thậm chí có thể làm sai tên riêng.

**“Chọn `multi_match` nhiều field đồng nghĩa có tìm kiếm xuyên ngôn ngữ.”** Không đúng. Mỗi field phân tích chuỗi query riêng, nhưng không tự dịch những từ khác ngôn ngữ thành nhau.

**“Analyzer `standard` hiểu mọi từ ghép tiếng Việt.”** Không đúng. Cần kiểm thử với phrase, từ ghép và corpus thật; có thể cần tokenizer chuyên biệt.

**“Đổi analyzer sau khi đã index sẽ lập chỉ mục lại dữ liệu cũ.”** Không đúng. Các term Lucene cũ cần được lập chỉ mục lại khi thay đổi cách phân tích index-time.

**“Nested giúp tự chọn analyzer theo từng phần tử `lang`.”** Không đúng. Nested giữ quan hệ của các field trong cùng phần tử; analyzer vẫn được cấu hình theo field trong mapping.

## 14. Dọn môi trường và bài tập

Sau khi hoàn thành bài, trước tiên kiểm tra index tên `lab_search_lang_005` là do chính mình tạo và **không** chứa dữ liệu của người khác:

```http
GET /lab_search_lang_005/_count
GET /lab_search_lang_005/_mapping
```

Nếu đã xác nhận đúng index thử nghiệm và không còn cần lưu dữ liệu:

```http
DELETE /lab_search_lang_005
```

Lệnh trên xóa **toàn bộ** document, settings và mapping trong index. Không dùng wildcard, không xóa index chung và không xóa Docker volume để dọn một bài lab. Khi chạy lại, bắt đầu từ bước tạo index.

**Bài tập:**

1. **Phân biệt field:** với một document có `title.vi` và `title.en`, giải thích vì sao hai giá trị có thể khác nhau; so với ví dụ multi-field `title`/`title.english` dùng chung `_source.title`.
2. **Kiểm chứng analyzer:** chạy `_analyze` cho `"Lightweight running shoes"` với `english` và `standard`; ghi lại term nào khác và dự đoán query `run` sẽ khớp field nào.
3. **Định tuyến locale:** thêm nhánh `fr` vào logic chọn field (chỉ trong bài lab), bổ sung mapping, ghi một document có bản dịch tiếng Pháp và truy vấn qua `title.fr`.
4. **Filter hay field?** Giải thích vì sao filter `source_language=vi` loại `p-102` ngay cả khi document này có bản dịch `title.vi`.
5. **Fallback:** thêm một document **chỉ có** `title.en`, viết chính sách hiển thị và tìm kiếm khi người dùng gõ tiếng Việt. Nêu rõ trường hợp cần dịch truy vấn hoặc semantic search.
6. **Chọn mô hình:** với năm ngôn ngữ cố định và cùng vòng đời dữ liệu, chọn mapping field tách theo locale; với 70 ngôn ngữ có pipeline độc lập, so sánh với index riêng theo ngôn ngữ hoặc document riêng từng bản dịch.
7. **Đánh giá relevance:** tạo 10 query tiếng Việt và 10 query tiếng Anh với document gán nhãn. So `match` riêng field và `multi_match` có boost; giải thích trường hợp chất lượng giảm.

**Tiêu chí hoàn thành:** người học thiết kế được mapping theo ngôn ngữ, biết chọn analyzer index-time/search-time thích hợp, phân biệt bản dịch với multi-field, truy vấn theo locale mà không nhầm với filter nguồn, mô tả được giới hạn fallback xuyên ngôn ngữ và kế hoạch reindex khi cần thay đổi analyzer.

## 15. Tài liệu chính thức

- [Elastic — Text analysis overview](https://www.elastic.co/docs/manage-data/data-store/text-analysis)
- [Elastic — Built-in analyzer reference](https://www.elastic.co/docs/reference/text-analysis/analyzer-reference)
- [Elastic — Language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer)
- [Elastic — Standard analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer)
- [Elastic — Specify an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/specify-an-analyzer)
- [Elastic — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields)
- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query)
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested)
- [Elastic — Update mapping API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-put-mapping)

Các analyzer dựng sẵn, tham số mapping và hành vi truy vấn cần được kiểm tra trên **phiên bản Elasticsearch đang chạy**. Tài liệu này cung cấp một thiết kế lab có thể lặp lại; lựa chọn production phải dựa trên corpus, tập truy vấn có nhãn, quy tắc bản dịch và yêu cầu vận hành của ứng dụng.
