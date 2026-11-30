# Phân biệt trường không tồn tại, giá trị null, mảng rỗng và chuỗi rỗng

**Chương:** Mapping cơ bản  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Biểu diễn và truy vấn dữ liệu thiếu hoặc rỗng trong Elasticsearch; phân biệt nội dung JSON gốc với giá trị thực sự được lập chỉ mục; dùng `exists`, `null_value`, `term` và cách chuẩn hóa dữ liệu trước khi ingest. Kiến thức này là nền tảng cho mapping, Query DSL, aggregation và tích hợp Java/Spring Data Elasticsearch.

## 1. Tại sao bốn trường hợp trông giống nhau lại quan trọng?

Trong một hệ thống tìm kiếm bài viết, dữ liệu có thể đến từ biểu mẫu web, Java API, cơ sở dữ liệu SQL hoặc một luồng đồng bộ. Giả sử trường `tags` dùng để lưu thẻ chủ đề:

~~~json
{ "id": "A", "title": "Elasticsearch", "tags": ["search", "database"] }
~~~

Những document sau lại mang ý nghĩa khác nhau:

~~~json
{ "id": "B", "title": "Chưa gửi trường tags" }
{ "id": "C", "title": "Đã gửi null", "tags": null }
{ "id": "D", "title": "Danh sách có 0 phần tử", "tags": [] }
{ "id": "E", "title": "Một chuỗi có 0 ký tự", "tags": "" }
~~~

Ở lớp ứng dụng, B có thể nghĩa là “client không gửi trường”; C là “đã gửi nhưng chưa biết”; D là “người dùng chủ động chọn không có thẻ”; E là “người dùng nhập chuỗi rỗng”. Khi lập chỉ mục với mapping `keyword` thông thường, Elasticsearch lại **không tạo giá trị tìm kiếm cho B, C và D**, còn **E có giá trị được lập chỉ mục là chuỗi rỗng**.

Nếu nhầm các trạng thái này, những lỗi sau rất dễ xảy ra:

- Filter “có thẻ” trả cả document có `tags: ""` trong khi giao diện hiển thị ô trống.
- Query “thiếu thẻ” gom lẫn trường chưa gửi, `null` và mảng rỗng.
- Aggregation theo `tags` có bucket khóa `""`, còn các document không có indexed value bị bỏ qua theo mặc định.
- Một batch import thay `null` thành chuỗi `"null"`, làm lệch tính toán và chất lượng tìm kiếm.
- Java/Jackson bỏ trường `null` khỏi JSON khi serialize, khiến việc “chưa gửi” và “đã gửi null” trở nên khó phân biệt ở tầng dữ liệu tìm kiếm.

Mục tiêu của bài là làm rõ **ba tầng khác nhau**: *document JSON nguồn*, *cấu hình mapping* và *giá trị được Elasticsearch lập chỉ mục để truy vấn*.

## 2. Bảng phân biệt cốt lõi

Giả sử field `tags` được khai báo là `keyword`, bật lập chỉ mục/doc values theo mặc định, **không** đặt `null_value`, `ignore_above` hoặc xử lý ingest tùy biến:

| JSON gửi vào | Ý nghĩa ở `_source` thông thường | Có indexed value? | `exists` trên `tags` | Ghi chú |
|---|---|---|---|---|
| Không có key `tags` | Key không tồn tại | Không | Không khớp | Không thể biết là “quên gửi” hay “cố tình bỏ qua” bằng `exists` |
| `"tags": null` | Có key, giá trị JSON null | Không | Không khớp | `null` không phải term `"null"` |
| `"tags": []` | Có key, mảng rỗng | Không | Không khớp | Không có phần tử nào để lập chỉ mục |
| `"tags": [null]` | Có key, chỉ gồm null | Không | Không khớp | Khi chưa có `null_value`, phần tử null bị bỏ qua |
| `"tags": ""` | Có key, chuỗi dài 0 | **Có** | **Khớp** | Chuỗi rỗng là giá trị keyword hợp lệ |
| `"tags": " "` | Có key, một dấu cách | **Có** | **Khớp** | Khác `""`, nếu không có normalizer tùy biến |
| `"tags": [""]` | Có key, mảng chứa chuỗi rỗng | **Có** | **Khớp** | Mảng khác rỗng; có một phần tử `""` |
| `"tags": [null, "java"]` | Có key, một null và một chuỗi | **Có** | **Khớp** | Null bị bỏ qua; `"java"` vẫn được lập chỉ mục |
| `"tags": "java"` | Có key, một chuỗi | **Có** | **Khớp** | Một giá trị keyword thông thường |

**Quy tắc cần nhớ:** Query `exists` hỏi *“field có ít nhất một giá trị đã được lập chỉ mục không?”*, không hỏi *“trong JSON `_source` có key này không?”*. Vì vậy `must_not exists` thường khớp cả trường vắng mặt, `null`, `[]` và `[null]` khi chưa thiết lập thay thế null.

~~~mermaid
flowchart TD
    A["Nhận JSON document"] --> B{"Trong _source có key tags?"}
    B -- Không --> C["Không có indexed value cho tags"]
    B -- Có --> D{"Giá trị tags là gì?"}
    D -- "null / [] / [null]" --> C
    D -- "Chuỗi rỗng, dấu cách hoặc mảng chứa chuỗi" --> E["Có giá trị keyword"]
    D -- "Có ít nhất một chuỗi không null" --> E
    C --> F["exists(tags) = false"]
    E --> G["exists(tags) = true"]
~~~

Đây là sơ đồ cho mapping `keyword` cơ bản, không có `null_value` và không có giá trị bị bỏ qua do giới hạn mapping. Thay đổi mapping có thể thay đổi kết quả.

## 3. `_source` khác với dữ liệu có thể tìm kiếm

Elasticsearch thường giữ document JSON ban đầu trong `_source` để trả về khi `GET /{index}/_doc/{id}` hoặc khi search trả hits. Đồng thời, Elasticsearch tạo cấu trúc chỉ mục và `doc_values` theo mapping để phục vụ search, sort và aggregation.

Ví dụ:

~~~json
{
  "_id": "C",
  "_source": {
    "title": "Đã gửi null",
    "tags": null
  }
}
~~~

Tài liệu này có thể tồn tại và được lấy theo ID, nhưng `exists` cho `tags` không khớp vì không có indexed value tương ứng. Ngược lại:

~~~json
{
  "_id": "E",
  "_source": {
    "title": "Một chuỗi rỗng",
    "tags": ""
  }
}
~~~

Ở mapping `keyword` bình thường, `exists(tags)` khớp E, dù giao diện người dùng có thể coi giá trị `""` là “chưa nhập”.

Hãy phân biệt:

1. **Trường có trong JSON:** xác định bằng key/value ở nguồn, ví dụ map Java hoặc `_source`.
2. **Trường được khai báo trong mapping:** xác định cấu trúc Elasticsearch có thể dùng để xử lý dữ liệu của field; việc có mapping không có nghĩa mọi document đều có giá trị.
3. **Document có indexed value cho field:** xác định bằng `exists` theo cấu trúc đã lập chỉ mục, chịu tác động của null, mapping và giới hạn bỏ qua giá trị.

**Ngoại lệ đáng chú ý:** Nếu index bật cơ chế *synthetic `_source`*, dữ liệu nguồn có thể được tái dựng từ các cấu trúc lưu trữ và không nhất thiết giữ nguyên hình dạng mảng, thứ tự hay một số giá trị như JSON ban đầu. Khi tính chính xác của sự phân biệt `null`/`[]`/`""` là yêu cầu nghiệp vụ, cần kiểm tra rõ chế độ lưu `_source` trên phiên bản Elasticsearch đang dùng.

## 4. Lab 1 — Tạo index có mapping rõ ràng

Trong ví dụ, dùng index riêng `mapping-empty-lab`; các lệnh tương ứng cú pháp Kibana Dev Tools. Thực hiện ở môi trường phát triển có quyền tạo/xóa index. Cấu hình một shard và không replica chỉ để chạy lab trên một node.

~~~http
PUT /mapping-empty-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "title": { "type": "text" },
      "tags": { "type": "keyword" },
      "status_optional": {
        "type": "keyword",
        "null_value": "__NULL__"
      }
    }
  }
}
~~~

Chúng ta chủ động dùng hai field có cách xử lý khác nhau:

- `tags` là `keyword` **không có `null_value`** để phân biệt bốn trạng thái cơ bản.
- `status_optional` cũng là `keyword`, nhưng có `null_value: "__NULL__"` để quan sát việc thay thế một giá trị JSON `null` được gửi tường minh.

`dynamic: "strict"` giúp phát hiện lỗi gõ sai tên field trong lab. Mapping này không tạo bất kỳ document nào; nó chỉ xác định cách document sẽ được xử lý lúc ingest.

### 4.1. Nạp dữ liệu thử

Các document cố ý chứa những trạng thái khác nhau. Dùng `_bulk` theo định dạng NDJSON: mỗi dòng action có đúng một dòng dữ liệu theo sau, và payload thực tế phải kết thúc bằng ký tự xuống dòng.

~~~http
POST /mapping-empty-lab/_bulk
{"index":{"_id":"A"}}
{"title":"Thiếu key tags"}
{"index":{"_id":"B"}}
{"title":"Giá trị null","tags":null,"status_optional":null}
{"index":{"_id":"C"}}
{"title":"Mảng rỗng","tags":[],"status_optional":[]}
{"index":{"_id":"D"}}
{"title":"Chuỗi rỗng","tags":"","status_optional":""}
{"index":{"_id":"E"}}
{"title":"Mảng chỉ có null","tags":[null]}
{"index":{"_id":"F"}}
{"title":"Mảng có null và java","tags":[null,"java"],"status_optional":"active"}
{"index":{"_id":"G"}}
{"title":"Chuỗi thông thường","tags":"java"}
{"index":{"_id":"H"}}
{"title":"Chỉ có dấu cách","tags":" "}
{"index":{"_id":"I"}}
{"title":"Mảng chứa chuỗi rỗng","tags":[""]}
~~~

Kiểm tra kết quả Bulk API: một HTTP response thành công chưa đủ, phải xem `errors` và `items` để xác nhận cả chín document đã ghi. Trong HTTP client không phải Dev Tools, Content-Type của bulk payload cần là `application/x-ndjson`.

Để phép thử search thấy được các bản ghi vừa nạp:

~~~http
POST /mapping-empty-lab/_refresh
GET /mapping-empty-lab/_count
GET /mapping-empty-lab/_mapping
~~~

Kỳ vọng `_count` bằng **9** nếu toàn bộ item thành công. Refresh thủ công chỉ để lab có thể tái tạo; trong production không nên refresh mỗi lần ghi vì ảnh hưởng thông lượng.

### 4.2. Xem lại JSON được lưu

~~~http
GET /mapping-empty-lab/_doc/A
GET /mapping-empty-lab/_doc/B
GET /mapping-empty-lab/_doc/C
GET /mapping-empty-lab/_doc/D
~~~

Quan sát `_source`:

| ID | Phần `_source` quan trọng | Điều cần xác minh |
|---|---|---|
| A | Không có key `tags` | Key vắng mặt |
| B | `"tags": null` | Key tồn tại với JSON null |
| C | `"tags": []` | Key tồn tại với mảng rỗng |
| D | `"tags": ""` | Key tồn tại với chuỗi rỗng |

Ở chế độ lưu `_source` thông thường, việc index một giá trị `null` hay `[]` không tự đổi JSON nguồn thành `""`, và cấu hình `null_value` cũng không tự sửa trực tiếp phần `_source` gốc.

## 5. Lab 2 — `exists` trả document nào?

### 5.1. Truy vấn field có giá trị được lập chỉ mục

~~~http
GET /mapping-empty-lab/_search
{
  "size": 20,
  "_source": ["title", "tags"],
  "query": {
    "exists": {
      "field": "tags"
    }
  }
}
~~~

**Kết quả tập ID kỳ vọng:** D, F, G, H, I. Truy vấn không chỉ định `sort`, vì vậy hãy đối chiếu **tập `_id`** thay vì dựa vào thứ tự các hit.

| ID | `tags` trong `_source` | `exists(tags)` | Giải thích |
|---|---|---|---|
| A | Vắng mặt | False | Không có giá trị |
| B | `null` | False | Null không tạo indexed value |
| C | `[]` | False | Mảng không có phần tử |
| D | `""` | **True** | Chuỗi rỗng vẫn là keyword hợp lệ |
| E | `[null]` | False | Không có phần tử khác null |
| F | `[null, "java"]` | **True** | Có ít nhất một giá trị `"java"` |
| G | `"java"` | **True** | Có giá trị thường |
| H | `" "` | **True** | Dấu cách không đồng nhất với chuỗi rỗng |
| I | `[""]` | **True** | Mảng chứa một chuỗi rỗng |

Tại sao `exists` trên chuỗi rỗng khác với hành vi nhiều thư viện ứng dụng? Vì Elasticsearch không tự coi chuỗi `""` là NULL SQL hay giá trị thiếu. Quy tắc chuẩn hóa đầu vào phải được quyết định ở tầng dữ liệu hoặc ingest nếu nghiệp vụ muốn xem `""` là thiếu.

### 5.2. Tìm document **không có indexed value**

~~~http
GET /mapping-empty-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "tags"
          }
        }
      ]
    }
  }
}
~~~

Kỳ vọng: **A, B, C, E**. Đây là câu trả lời cho câu hỏi “không có giá trị `tags` được lập chỉ mục”, **không** phải câu trả lời chính xác cho “key `tags` không tồn tại trong JSON”. Nếu cần tách riêng A, B, C, E để thống kê hoặc ra quyết định, chỉ `must_not exists` là không đủ.

### 5.3. Tìm riêng chuỗi rỗng ở field `keyword`

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "term": {
      "tags": {
        "value": ""
      }
    }
  }
}
~~~

Kỳ vọng: **D, I**. `term` trên `keyword` so khớp giá trị nguyên chuỗi, không tự trim khoảng trắng, vì vậy H (`" "`) không giống `""`. Đối với `text`, term query không phải cách phù hợp để tìm chuỗi rỗng hay tìm toàn văn; phải xét analyzer và mục tiêu truy vấn.

### 5.4. Phân biệt `[null, "java"]` với `[null]`

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "term": {
      "tags": {
        "value": "java"
      }
    }
  }
}
~~~

Kỳ vọng: **F, G**. Elasticsearch không có kiểu `array` riêng cho field thông thường; cùng một mapping `keyword` có thể nhận một giá trị hoặc nhiều giá trị. Null trong mảng không làm mất những phần tử hợp lệ khác.

## 6. `null_value`: thay giá trị null lúc lập chỉ mục

### 6.1. `null_value` giải quyết việc gì?

Mặc định, `null` không tạo giá trị tìm kiếm. Với field hỗ trợ tham số `null_value`, Elasticsearch có thể dùng một **giá trị thay thế** để lập chỉ mục khi document gửi một `null` tường minh.

Trong index của lab:

~~~json
{
  "status_optional": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

Hãy xem ba document:

~~~json
{ "status_optional": null }
{ "status_optional": [] }
{ "status_optional": "" }
~~~

| Input | Indexed value của `status_optional` | `exists` | `term "__NULL__"` |
|---|---|---|---|
| `null` | `"__NULL__"` | True | Khớp |
| `[]` | Không có | False | Không khớp |
| `""` | `""` | True | Không khớp |
| Không gửi field | Không có | False | Không khớp |

`null_value` **không thay thế mảng rỗng**: mảng `[]` không chứa giá trị null cụ thể để thay thế. Với mảng có phần tử null, Elasticsearch xử lý theo quy tắc field và `null_value` hiện hành; cần kiểm tra trường hợp đó khi thiết kế dữ liệu đa giá trị. Bảng này cố ý chỉ xét các input xác định ở ví dụ.

### 6.2. Truy vấn kiểm tra sentinel

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "term": {
      "status_optional": {
        "value": "__NULL__"
      }
    }
  }
}
~~~

Kỳ vọng: **B**, vì B gửi `"status_optional": null`. C gửi `[]` nên không khớp; D có `""`; F có `"active"`.

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "exists": {
      "field": "status_optional"
    }
  }
}
~~~

Kỳ vọng: **B, D, F**. Trên field này, B được xem là “có giá trị được lập chỉ mục” bởi giá trị thay thế `__NULL__`, dù `_source.status_optional` vẫn là JSON null theo chế độ `_source` thông thường.

### 6.3. Giới hạn và rủi ro của `null_value`

- **Chỉ dùng ở kiểu field hỗ trợ:** `keyword`, một số kiểu số, ngày hoặc boolean có khả năng cấu hình `null_value`; không giả định mọi kiểu `text`, `object`, `nested`, `dense_vector` đều hỗ trợ.
- **Giá trị thay thế phải tương thích kiểu:** field `long` không thể dùng một chuỗi `"__NULL__"` như giá trị số.
- **Có nguy cơ đụng giá trị thật:** nếu người dùng được phép nhập `"__NULL__"`, query theo sentinel không còn phân biệt “null được thay thế” và “chuỗi thật”. Nên dành riêng sentinel và kiểm soát dữ liệu nguồn.
- **Không làm thay đổi `_source` gốc:** thao tác tìm kiếm/aggregation có thể nhìn thấy sentinel, còn ứng dụng đọc `_source` thông thường vẫn thấy `null`.
- **Không khôi phục được sự khác nhau giữa mọi dạng thiếu:** `null_value` không làm key vắng mặt và `[]` tự trở thành những sentinel riêng.
- **Thay đổi cách index thường cần tái lập dữ liệu:** nếu thêm `null_value` sau khi có document cũ, các document đó không tự có indexed value tương ứng; cần đánh giá update mapping và reindex theo phiên bản.

Chỉ sử dụng `null_value` khi muốn **tìm kiếm hoặc phân tích null tường minh như một giá trị được quy ước**. Nếu cần tách chi tiết tất cả trạng thái JSON, trường phân loại riêng có thể phù hợp hơn.

## 7. Khi nào `exists` cho kết quả khác dù `_source` có dữ liệu?

Các bảng trên giả định mapping `keyword` cơ bản. Nhưng `exists` thực tế xét **indexed value**, vì vậy những trường hợp sau cũng có thể khiến field không khớp:

| Nguyên nhân | Ví dụ | Ảnh hưởng |
|---|---|---|
| Field không được lập chỉ mục và không có doc values | Mapping có cả `"index": false` và `"doc_values": false` trên kiểu hỗ trợ | `_source` có dữ liệu nhưng `exists` không khớp |
| Giá trị quá dài, bị bỏ qua | Field `keyword` có `ignore_above` nhỏ; giá trị vượt ngưỡng | Giá trị vẫn có thể còn trong `_source` nhưng không được index |
| Giá trị sai định dạng và được bỏ qua | Kiểu số/ngày có cấu hình `ignore_malformed` phù hợp | Document có thể ghi được nhưng field bị bỏ qua |
| Mapping/ingest có chuyển đổi | Pipeline chuyển `""` thành `null`, xóa field hoặc thay sentinel | Cần xem dữ liệu **sau** ingest và mapping hiệu lực |
| Field không tồn tại trong mapping/index được truy vấn | Truy vấn nhầm index hoặc alias | Kết quả `exists` có thể rỗng dù index khác có field |

### Ví dụ `ignore_above`

Tạo index thử phụ để quan sát (không thay đổi index của lab trước):

~~~http
PUT /mapping-ignore-lab
{
  "mappings": {
    "properties": {
      "code": {
        "type": "keyword",
        "ignore_above": 4
      }
    }
  }
}

PUT /mapping-ignore-lab/_doc/1?refresh=true
{
  "code": "ABCDE"
}

GET /mapping-ignore-lab/_doc/1

GET /mapping-ignore-lab/_search
{
  "query": {
    "exists": {
      "field": "code"
    }
  }
}
~~~

`code` dài năm ký tự, vượt `ignore_above: 4`, nên trong mapping minh họa nó có thể bị bỏ qua khi lập chỉ mục dù `_source.code` vẫn là `"ABCDE"`. Vì vậy sự hiện diện ở `_source` không bảo đảm `exists` khớp.

Trong một số trường hợp giá trị bị bỏ qua được ghi nhận ở metadata như `_ignored`; hãy kiểm tra response và phiên bản Elasticsearch trước khi xây logic dựa vào metadata đó.

## 8. Chuỗi rỗng ở `keyword` và `text` không có cùng ý nghĩa truy vấn

Hai field đều có thể nhận giá trị JSON `""`, nhưng mapping quyết định cách truy vấn:

| Đặc điểm | `keyword` | `text` |
|---|---|---|
| Mục đích điển hình | So khớp chính xác, filter, sort, aggregation | Tìm kiếm toàn văn qua analyzer |
| `""` ở input | Một giá trị keyword rỗng có thể index | Analyzer có thể không tạo token tìm kiếm nào |
| `term` với `""` | Có thể dùng để tìm literal empty keyword | Không phải cách tìm full-text và không nên suy luận kết quả tương tự |
| `exists` | Giá trị chuỗi rỗng được coi là có indexed value theo quy tắc thông thường | Theo ngữ nghĩa indexed value của field và các tùy chọn mapping |
| Tính hữu ích khi search | Hữu ích khi thực sự muốn lưu literal empty | Không có từ khóa có nghĩa để matching nếu analyzer phát ra 0 token |

Ví dụ, một analyzer có thể loại bỏ dấu câu, stop words hoặc chuỗi chỉ gồm khoảng trắng. Khi đó `match` có thể không tìm thấy token phù hợp, **không đồng nghĩa field bị bỏ khỏi JSON**. `exists` và `match` trả lời những câu hỏi khác nhau.

Nếu cần vừa tìm toàn văn vừa quản lý trạng thái trống một cách rõ ràng, hãy cân nhắc **multi-field** hoặc một field `keyword`/cờ trạng thái riêng thay vì cố bắt `text` thể hiện mọi ngữ nghĩa.

Ví dụ mapping multi-field:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
~~~

Với mapping này, truy vấn `match` thường hướng đến `title`, còn thao tác so khớp literal dùng `title.raw` nếu giá trị không vượt giới hạn `ignore_above`. Cấu hình analyzer tiếng Việt phải được đo bằng `_analyze` trên dữ liệu thực tế; không giả định việc biến `""` thành `null` giúp cải thiện relevance scoring.

## 9. Aggregation và dữ liệu rỗng

Trên field `tags` kiểu keyword của lab, có thể thống kê:

~~~http
GET /mapping-empty-lab/_search
{
  "size": 0,
  "aggs": {
    "by_tag": {
      "terms": {
        "field": "tags",
        "size": 20
      }
    }
  }
}
~~~

Trên bộ dữ liệu trên, các bucket có thể bao gồm:

| Bucket key | Document đóng góp |
|---|---|
| `""` | D, I |
| `" "` | H |
| `"java"` | F, G |

Document A, B, C, E không có indexed value cho `tags` nên không đóng góp bucket theo field này. Trong `terms` aggregation, field đa giá trị có thể đóng góp vào nhiều bucket khác nhau; đây là cách đếm document theo term, **không** phải đếm số phần tử của mọi mảng trong `_source`.

### Dùng `missing` trong aggregation

~~~http
GET /mapping-empty-lab/_search
{
  "size": 0,
  "aggs": {
    "by_tag": {
      "terms": {
        "field": "tags",
        "size": 20,
        "missing": "__MISSING__"
      }
    }
  }
}
~~~

Khi dùng `missing`, document không có giá trị cho field được xử lý như thể có giá trị được chỉ định **trong phép aggregation đó**. Với dữ liệu minh họa, nhóm thiếu có thể gồm A, B, C, E. `missing` của aggregation **không viết lại index**, không phải `null_value` của mapping và không chứng minh cả bốn document thiếu vì cùng một nguyên nhân.

Nếu muốn đếm đúng từng loại *vắng key/null/[]/""*, dùng trường trạng thái được chuẩn hóa lúc ingest hoặc phân tích dữ liệu `_source` bên ngoài Elasticsearch thay vì gán một nhãn “missing” chung.

## 10. Thiết kế hợp đồng dữ liệu khi tích hợp Java/Spring Data Elasticsearch

Lớp API nên quyết định từ sớm bốn trạng thái này có **khác ý nghĩa nghiệp vụ** hay không:

| Trạng thái | Có thể có ý nghĩa nghiệp vụ | Chiến lược |
|---|---|---|
| Không gửi key | Client chưa cung cấp/không cập nhật field | Giữ khác null ở DTO cập nhật từng phần |
| `null` | Chủ động xóa giá trị hoặc “chưa biết” | Quy ước rõ tác động cho create và patch |
| `[]` | Danh sách đã được gửi và xác nhận không có phần tử | Cho phép lưu `[]` ở nguồn; nếu cần filter, thêm field `tag_count=0` |
| `""` | Chuỗi rỗng do biểu mẫu hoặc giá trị được chấp nhận | Tùy nghiệp vụ: trim rồi chuẩn hóa thành null/loại bỏ, hoặc giữ nguyên |

Đặc biệt với HTTP PATCH/partial update: **vắng field** thường có thể mang nghĩa “không thay đổi”, còn **field `null`** có thể mang nghĩa “xóa giá trị”. Không để bước serialize tự động gộp hai trạng thái này nếu hợp đồng API yêu cầu phân biệt.

### 10.1. Phân biệt trong Java bằng Jackson

Ví dụ code khái niệm dùng Jackson `JsonNode`, phù hợp cho dữ liệu đầu vào JSON cần phân loại trước khi gửi Elasticsearch:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

enum TagState {
    ABSENT, EXPLICIT_NULL, EMPTY_ARRAY, EMPTY_STRING, PRESENT
}

static TagState classifyTags(JsonNode root) {
    // has() trả false nếu key vắng; true khi key có và value là JSON null.
    if (!root.has("tags")) {
        return TagState.ABSENT;
    }

    JsonNode value = root.get("tags");
    if (value.isNull()) {
        return TagState.EXPLICIT_NULL;
    }
    if (value.isArray() && value.isEmpty()) {
        return TagState.EMPTY_ARRAY;
    }
    if (value.isTextual() && value.textValue().isEmpty()) {
        return TagState.EMPTY_STRING;
    }
    return TagState.PRESENT;
}
~~~

Code cố ý phân loại `[null]` vào `PRESENT` ở nghĩa **JSON có phần tử**. Nếu mục tiêu là “có phần tử tạo indexed value” thì cần một bước kiểm tra sâu hơn hoặc chuẩn hóa phần tử null trước khi lưu. Việc hai định nghĩa “present” khác nhau là nguyên nhân của rất nhiều bug.

Lưu ý `JsonNode.hasNonNull("tags")` **không** thể dùng thay cho `has("tags")` nếu muốn phát hiện `null` tường minh, vì `hasNonNull` trả false cho cả key vắng mặt lẫn key có giá trị null.

### 10.2. Đừng để serializer làm mất trạng thái không chủ ý

Ở ứng dụng Spring Boot/Jackson:

- Các cấu hình như `@JsonInclude(Include.NON_NULL)` có thể loại những field null khỏi JSON đầu ra.
- `Include.NON_EMPTY` còn có thể loại một số chuỗi/mảng/collection rỗng.
- `Map.get("tags") == null` không phân biệt map không có key với map có key gắn null; dùng `containsKey` khi cần.
- DTO create và DTO patch có thể cần hợp đồng riêng để tránh đánh đồng “không gửi field” với “gửi null”.
- Spring Data Elasticsearch entity mapping chỉ chi phối cách ứng dụng ánh xạ document; quy tắc indexed value, `exists` và `null_value` vẫn do Elasticsearch quyết định.

Nếu sản phẩm cần phân tích bốn trạng thái bằng Query DSL/aggregation, có thể tạo field trạng thái riêng khi ingest:

~~~json
{
  "title": "Tài liệu chưa được gán thẻ",
  "tags": [],
  "tags_state": "EMPTY_ARRAY",
  "tags_count": 0
}
~~~

Mapping dự kiến cho `tags_state` là `keyword`, cho `tags_count` là kiểu số nguyên. Query:

~~~http
GET /articles-with-state/_search
{
  "query": {
    "term": {
      "tags_state": "EMPTY_ARRAY"
    }
  }
}
~~~

Yêu cầu trên chỉ chạy khi **đã tạo index `articles-with-state` với mapping và dữ liệu chứa `tags_state`**; đó là ví dụ thiết kế của ứng dụng, không phải một index được tạo ở lab trước. Trạng thái như `ABSENT`, `EXPLICIT_NULL`, `EMPTY_ARRAY`, `EMPTY_STRING` là do ứng dụng tự định nghĩa và phải được cập nhật nhất quán khi document thay đổi.

### 10.3. Ingest pipeline có thể chuẩn hóa nhưng phải có hợp đồng

Nếu sản phẩm xem `""`, `" "` và `null` là cùng một dạng “chưa nhập”, pipeline có thể trim/đổi chúng về một trạng thái chung trước khi index. Nếu sản phẩm cần phân biệt “chưa có” với “đã xóa”, không được gộp chúng vô điều kiện.

Để giữ tính đúng đắn, tài liệu thiết kế nên quy định:

1. Trạng thái nào API nhận và trạng thái nào bị từ chối bằng validation.
2. Khi create/update/patch, mỗi trạng thái làm thay đổi dữ liệu nguồn như thế nào.
3. Khi sync Elasticsearch, có lưu `_source` nguyên bản, chuẩn hóa trước, hay bổ sung các field trạng thái?
4. Query nào dùng `exists`, query nào dùng `term`, query nào cần trường `tags_state` riêng?
5. Thay mapping/normalization sau này có cần reindex và kiểm thử hồi quy không?

## 11. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế | Cách làm đúng |
|---|---|---|
| “`exists` kiểm tra key trong `_source`” | `exists` kiểm tra indexed value | Đọc cả mapping và input; dùng trường trạng thái nếu cần |
| “`null` giống chuỗi `"null"`” | Một bên là JSON null, một bên là chuỗi thật | Không tự thay null thành text `"null"` |
| “`[]` giống `[""]`” | Một bên không có phần tử; một bên có chuỗi rỗng | Kiểm tra cả cấu trúc mảng lẫn dữ liệu phần tử |
| “`""` sẽ không khớp `exists`” | Ở `keyword` thường khớp `exists` | Chuẩn hóa khi ingest nếu nghiệp vụ muốn coi là thiếu |
| “Có `null_value` thì key vắng mặt và `[]` cũng được thay” | `null_value` chỉ xử lý giá trị null theo quy tắc field | Xây quy ước nguồn hoặc field trạng thái riêng |
| “Sửa mapping là dữ liệu cũ tự được index lại” | Dữ liệu cũ không tự tái lập chỉ mục | Lập kế hoạch index mới/reindex khi cần |
| “`_source` có giá trị thì search chắc chắn tìm được” | Có thể bị `ignore_above`, `index:false` hoặc ingest/mapping khác | Kiểm tra `_mapping`, `_ignored` và query thật |
| “`match` trên text và `term` trên keyword giống nhau với chuỗi rỗng” | Analyzer và cách index khác nhau | Thiết kế field theo loại truy vấn |
| “`missing` aggregation xác định chính xác mọi kiểu dữ liệu thiếu” | Gộp các document không có indexed value thành một giá trị tính toán | Định nghĩa field trạng thái theo nghiệp vụ |
| “Jackson luôn giữ null và mảng rỗng khi serialize” | Tùy cấu hình `JsonInclude` | Kiểm thử JSON thực sự gửi đến Elasticsearch |

## 12. Bài tập tự kiểm tra

1. Với mapping `keyword` mặc định, `exists(tags)` khớp những document nào trong bộ A–I? Vì sao không khớp B và C?
2. Sự khác nhau giữa “field tồn tại trong `_source`” và “field có indexed value” là gì?
3. `tags: [null, "java"]` và `tags: [null]` khác nhau như thế nào khi chưa cấu hình `null_value`?
4. Với `status_optional` có `null_value: "__NULL__"`, vì sao B khớp `exists` dù `_source` chứa `null`?
5. Vì sao `tags: []` không được `null_value` tự thay bằng sentinel?
6. Truy vấn `term` với `tags: ""` khác `must_not exists(tags)` thế nào?
7. Dựa trên lab, bucket `""` trong `terms` aggregation xuất hiện từ những document nào?
8. Khi API nhận PATCH không có key `tags`, nó khác JSON `{"tags": null}` ra sao?
9. Nếu một field có giá trị `"ABCDE"` trong `_source` nhưng `ignore_above: 4`, vì sao `exists` có thể trả false?
10. Tại sao dùng `Map.get` hoặc `JsonNode.hasNonNull` là chưa đủ để phân biệt “không có key” với “null tường minh”?
11. Hãy thiết kế `tags_state` và `tags_count` cho document `{"tags": []}`. Nếu document cập nhật thành `{"tags": ["java"]}`, những field nào cần thay đổi?
12. Một hệ thống tìm kiếm tiếng Việt có field `title` là `text`. Vì sao việc `match` không có kết quả không đủ để kết luận `title` vắng mặt?

### Bài tập tình huống

Ứng dụng tuyển dụng có field `skills` với dữ liệu từ ba nguồn: API Java, CSV và biểu mẫu web. CSV thường gửi `""`, biểu mẫu gửi `[]` khi không chọn kỹ năng, còn API Java có thể bỏ hẳn field. Nhóm phân tích cần biết riêng số hồ sơ **chưa được cung cấp kỹ năng**, **đã xác nhận không có kỹ năng** và **có kỹ năng**.

Hãy đề xuất hợp đồng dữ liệu, quy tắc chuẩn hóa, mapping và tối thiểu ba Query DSL để báo cáo từng nhóm đúng nghĩa. Giải thích vì sao chỉ dùng `exists(skills)` là không đủ, và đưa ra phương án kiểm thử với document thiếu key, null, mảng rỗng, chuỗi rỗng, một chuỗi và mảng đa giá trị.

### Dọn tài nguyên lab

~~~http
DELETE /mapping-empty-lab
DELETE /mapping-ignore-lab
~~~

Chỉ xóa index thử nghiệm đã tạo trong môi trường phát triển. Xác nhận tên index và không có dữ liệu cần giữ trước khi thực hiện.

## 13. Tài liệu tham khảo chính thức

- [Elastic: Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query) — ngữ nghĩa indexed value, trường hợp null/[]/chuỗi rỗng và `must_not exists`.
- [Elastic: Null value](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/null-value) — `null_value`, giới hạn kiểu dữ liệu và khác biệt với `_source`.
- [Elastic: Arrays](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/array) — không có kiểu array riêng, cách xử lý null và mảng rỗng.
- [Elastic: Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword) — `keyword`, `ignore_above`, `null_value` và các tham số mapping.

**Tiêu chí hoàn thành:** Người học tự giải thích được bốn trạng thái JSON, dự đoán đúng kết quả `exists`/`term`/`terms aggregation` trong lab, chỉ ra tác động của `null_value` và `ignore_above`, đồng thời thiết kế được cách bảo toàn ngữ nghĩa khi ingest từ Java/Spring Data Elasticsearch. Bài thực hành cần được xác minh trên phiên bản Elasticsearch cụ thể trước khi dùng trong production.
