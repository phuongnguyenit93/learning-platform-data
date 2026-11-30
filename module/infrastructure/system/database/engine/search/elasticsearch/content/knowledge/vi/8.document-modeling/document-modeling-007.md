# Mapping explosion, giới hạn field và dynamic template

Trong Elasticsearch, một **document** thường là JSON, còn **mapping** xác định tên trường, kiểu dữ liệu và cách lập chỉ mục. Một document có thêm vài thuộc tính mới trông có vẻ vô hại, nhưng nếu hàng triệu document liên tục tạo ra **tên field khác nhau**, số lượng field trong mapping có thể tăng nhanh và trở thành vấn đề của toàn cluster. Hiện tượng này được gọi là **mapping explosion**.

Bài học thuộc chương **Mô hình tài liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Kiến thức này giúp thiết kế dữ liệu ổn định trước khi tối ưu analyzer, Query DSL, relevance scoring, aggregation và vector search; đồng thời giảm sự cố khi quản trị shard, sao lưu và tích hợp ứng dụng bằng Java hoặc Spring Data Elasticsearch.

Mục tiêu là hiểu **vì sao mapping explosion xảy ra**, cách dùng **giới hạn field** để kiểm soát, cách chọn chế độ **dynamic mapping** và cách định nghĩa **dynamic template** để đưa các field mới vào đúng kiểu dữ liệu. Các ví dụ REST API có thể thực hiện trong Kibana Dev Tools hoặc một HTTP client được cấp quyền trên cluster thử nghiệm.

## 1. Mapping explosion là gì?

**Mapping explosion** xảy ra khi số field được định nghĩa trong mapping của một index tăng quá lớn, thường vì ứng dụng liên tục gửi các object có **tên key không ổn định** và Elasticsearch tự tạo mapping cho các key mới.

Ví dụ một hệ thống thu thập log gửi:

~~~json
{
  "event_id": "e-1001",
  "service": "gateway",
  "labels": {
    "request_83f1": "blocked",
    "trace_7ab2": "sampled"
  }
}
~~~

Một sự kiện khác lại có:

~~~json
{
  "event_id": "e-1002",
  "service": "gateway",
  "labels": {
    "request_17cc": "allowed",
    "trace_991d": "sampled"
  }
}
~~~

Nếu `labels` là object với **dynamic mapping** thông thường, Elasticsearch có thể tạo các field `labels.request_83f1`, `labels.trace_7ab2`, `labels.request_17cc` và `labels.trace_991d`. Qua hàng triệu request, mỗi key mới có thể mở rộng mapping, dù giá trị thực tế chỉ là `blocked` hoặc `allowed`.

Điểm quan trọng là:

- **Nhiều document** không tự gây mapping explosion nếu dùng cùng một tập tên field.
- **Một field có nhiều giá trị khác nhau** (high cardinality) không đồng nghĩa số field mapping tăng. Chẳng hạn, một `request_id` kiểu `keyword` có hàng triệu giá trị vẫn là một field mapping.
- **Nhiều key khác nhau trong object** có thể làm tăng số field; một field có nhiều **multi-field** cũng góp vào tổng số lượng mapping.
- Nested object, runtime field và field alias có đặc điểm riêng; cần xem chúng tác động thế nào tới giới hạn và chi phí mapping.

Vì vậy, vấn đề đầu tiên cần kiểm tra là **tên key của dữ liệu có được kiểm soát không**, sau đó mới quyết định cách lưu chúng.

## 2. Vì sao mapping quá lớn ảnh hưởng toàn hệ thống?

Mapping không chỉ nằm trong một document. Đây là **metadata của index**, được quản lý trong **cluster state** và cần được các node liên quan nhận, hiểu, cập nhật.

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu có nhiều key động"] --> B["Dynamic mapping tạo field mới"]
    B --> C["Mapping của index tăng nhanh"]
    C --> D["Cluster state và metadata nặng hơn"]
    C --> E["Mỗi node cần thêm tài nguyên quản lý field"]
    D --> F["Cập nhật mapping / node / dashboard khó hơn"]
    E --> G["Heap, CPU, khởi động và truy vấn chịu áp lực"]
    G --> H["Độ trễ cao hoặc lỗi khi chạm giới hạn"]
~~~

Các hệ quả thường gặp:

| Triệu chứng | Nguyên nhân có thể | Ảnh hưởng thực tế |
| --- | --- | --- |
| Indexing trả lỗi `Limit of total fields ... has been exceeded` | Field mới làm tổng field vượt `index.mapping.total_fields.limit` | Một số document không được lập chỉ mục |
| Mapping, cluster state lớn | Rất nhiều tên field và object được khai báo | Tiêu thụ heap, tải cập nhật metadata và khôi phục trạng thái |
| Truy vấn qua quá nhiều field | Query DSL mở rộng field wildcard hoặc dùng nhiều điều kiện | CPU, heap và thời gian lập kế hoạch/truy vấn tăng |
| Giao diện khám phá field phản hồi chậm | Danh sách field quá dài | Khó quản trị, khám phá dữ liệu và tạo dashboard |
| Tạo field sai kiểu | Document đầu tiên khiến dynamic mapping đoán kiểu không phù hợp | Các document sau lỗi hoặc truy vấn/aggregation không đúng |
| Cập nhật mapping liên tục | Nguồn gửi key mới theo từng request | Tăng công việc trên cluster và gây biến động hiệu năng |

Giới hạn field là **hàng rào bảo vệ**, không phải phương pháp tự sửa dữ liệu. Nếu thay đổi giới hạn từ 1.000 thành 20.000 mà không xử lý nguồn sinh key, mapping có thể tiếp tục tăng và lặp lại vấn đề.

## 3. Phân biệt số field, số giá trị và độ sâu object

Ví dụ:

~~~json
{
  "user_id": "u-1",
  "tags": ["hot", "sale", "new"],
  "specifications": {
    "color": "black",
    "weight_grams": 220
  }
}
~~~

Nếu mapping phù hợp, `tags` vẫn là **một field** dù có ba giá trị. Object `specifications` có thể dẫn đến các field con `specifications.color` và `specifications.weight_grams`; bản thân object cũng có thể được tính vào giới hạn mapping.

| Đại lượng | Ý nghĩa | Cách xử lý nếu quá lớn |
| --- | --- | --- |
| **Số document** | Bao nhiêu bản ghi trong index | Quản trị shard, retention, data tier, indexing throughput |
| **Field count** | Bao nhiêu field/object/định nghĩa liên quan trong mapping | Kiểm soát schema, dynamic, template, `flattened`, giới hạn |
| **Cardinality** | Bao nhiêu giá trị phân biệt trong một field | Thiết kế aggregation, bộ nhớ, phân tích workload |
| **Độ sâu object** | Bao nhiêu cấp field/object lồng nhau | Thiết kế JSON và giới hạn depth |
| **Nested object count** | Bao nhiêu nested object trong một document | Xem xét nested model, giới hạn và chi phí truy vấn |

Các chỉ số này liên quan nhưng **không thay thế nhau**. Ví dụ, chuyển một map có 100.000 key sang `flattened` có thể giảm field count, song không làm dữ liệu biến mất; kích thước `_source` và chi phí truy vấn vẫn cần được đo.

## 4. Dynamic mapping hoạt động như thế nào?

Khi Elasticsearch nhận một document chứa tên field chưa có trong mapping, **dynamic mapping** xác định có thêm field mới hay không. Mặc định, object và các field phù hợp thường cho phép tạo mapping động, và Elasticsearch suy luận kiểu từ giá trị JSON hoặc một số chuỗi có thể nhận dạng.

Ví dụ:

~~~http
PUT /events-dynamic-lab
Content-Type: application/json

{
  "mappings": {
    "dynamic": true,
    "properties": {
      "event_id": { "type": "keyword" }
    }
  }
}
~~~

Lập chỉ mục:

~~~http
PUT /events-dynamic-lab/_doc/1?refresh=wait_for
Content-Type: application/json

{
  "event_id": "e-1",
  "labels": {
    "request_abc": "ok",
    "request_xyz": "blocked"
  }
}
~~~

Kiểm tra:

~~~http
GET /events-dynamic-lab/_mapping
~~~

Nếu các key được chấp nhận, mapping sẽ có định nghĩa cho object `labels` và các field con. Gửi thêm document có key mới sẽ làm mapping tiếp tục lớn lên.

### 4.1. Bốn chế độ dynamic cần biết

| Giá trị `dynamic` | Khi xuất hiện field chưa được khai báo | Tác dụng điển hình |
| --- | --- | --- |
| `true` | Tạo mapped field mới theo quy tắc suy luận hoặc template | Tiện cho thử nghiệm, cần kiểm soát key |
| `false` | Không tạo mapping cho field mới, nhưng dữ liệu có thể còn trong `_source` | Giữ metadata linh hoạt không cần search |
| `strict` | Từ chối document chứa field không được cho phép ở phạm vi đó | Bắt buộc hợp đồng schema rõ ràng |
| `runtime` | Có thể tạo runtime field động thay vì field được index theo cách thông thường | Hữu ích khi chấp nhận đánh đổi chi phí truy vấn |

`dynamic` có thể đặt ở **root mapping** hoặc trên một **object field**. Object có thể dùng cấu hình riêng thay vì bắt buộc theo root; nếu không khai báo, hành vi kế thừa theo quy tắc của parent mapping.

**Không hiểu sai `dynamic: false`:** dữ liệu field lạ có thể vẫn được giữ trong `_source`, nhưng thường không có mapping để tìm kiếm trực tiếp. Nó không đồng nghĩa với việc dữ liệu bị xóa trước khi lưu. Ngược lại, `dynamic: strict` có thể khiến cả thao tác ghi thất bại, nên cần chuẩn bị schema migration trước khi phát hành field mới.

### 4.2. Minh họa false và strict

~~~http
PUT /events-controlled-lab
Content-Type: application/json

{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "event_id": { "type": "keyword" },
      "diagnostics": {
        "type": "object",
        "dynamic": false
      }
    }
  }
}
~~~

Document sau **hợp lệ** vì `diagnostics` là object cho phép nhận nội dung chưa khai báo nhưng không tạo mapping cho key con:

~~~http
PUT /events-controlled-lab/_doc/1
Content-Type: application/json

{
  "event_id": "e-1",
  "diagnostics": {
    "debug_step_8a": "parsed",
    "unknown_flag": true
  }
}
~~~

Trong khi document sau bị **từ chối** vì field `unknown_top_level` nằm ở root mapping `strict`:

~~~http
PUT /events-controlled-lab/_doc/2
Content-Type: application/json

{
  "event_id": "e-2",
  "unknown_top_level": "unexpected"
}
~~~

Hãy thử `GET /events-controlled-lab/_doc/1` và `GET /events-controlled-lab/_mapping` để đối chiếu: dữ liệu `diagnostics.debug_step_8a` có thể xuất hiện trong `_source` nhưng không thành field mapping riêng.

### 4.3. Dynamic runtime không xóa được mọi chi phí

`dynamic: "runtime"` chuyển các field phát hiện động thành **runtime fields** ở những trường hợp được hỗ trợ. Truy vấn runtime field có thể tính giá trị khi đọc thay vì sử dụng inverted index/doc values giống field được index sẵn; hiệu năng phụ thuộc loại truy vấn và dữ liệu.

Nó **không phải một giải pháp mặc định cho mapping explosion**: nhiều tên runtime field vẫn có thể làm metadata tăng và chịu giới hạn field. Chỉ dùng khi cần linh hoạt field và đã đo chi phí truy vấn.

## 5. index.mapping.total_fields.limit: giới hạn bảo vệ index

Setting quan trọng nhất:

~~~json
{
  "index.mapping.total_fields.limit": 1000
}
~~~

Ở nhiều phiên bản Elasticsearch truyền thống, giới hạn mặc định là **1.000 field cho mỗi index**. Giá trị cụ thể và hành vi có thể thay đổi theo phiên bản/hình thức triển khai; cần xác nhận cấu hình hiện tại của cluster.

Giới hạn này tính đến những định nghĩa mapping liên quan như **field thông thường, object mapping, multi-fields, field aliases và runtime fields** theo quy tắc của phiên bản. Nó tính ở phạm vi **mỗi index**, không phải cộng số field của toàn cluster rồi so với một giới hạn chung.

Ví dụ tạo index thử nghiệm với mức giới hạn 200:

~~~http
PUT /events-limited-lab
Content-Type: application/json

{
  "settings": {
    "index.mapping.total_fields.limit": 200
  },
  "mappings": {
    "dynamic": true,
    "properties": {
      "event_id": { "type": "keyword" },
      "event_time": { "type": "date" }
    }
  }
}
~~~

Khi cần chỉnh mức giới hạn trên index đã tồn tại, dùng API index settings trong trường hợp phiên bản hỗ trợ:

~~~http
PUT /events-limited-lab/_settings
Content-Type: application/json

{
  "index.mapping.total_fields.limit": 300
}
~~~

**Tăng limit không thu nhỏ mapping hiện có**, không sửa được key sinh ngẫu nhiên và không tự cải thiện hiệu năng. Khi cần tăng tạm thời để xử lý dữ liệu, hãy có mốc kiểm soát, đo heap/cluster state và kế hoạch sửa schema.

### 5.1. Khi vượt giới hạn

Nếu document tạo một field mới và làm mapping vượt limit, thao tác ghi có thể thất bại với lỗi dạng:

~~~text
Limit of total fields [N] has been exceeded
~~~

Lỗi xuất hiện khi thêm định nghĩa mới; document **chỉ dùng những field đã có mapping** vẫn có thể được xử lý bình thường nếu không vướng lỗi khác.

Hãy tìm field gây tăng mapping thay vì chỉ nâng N. Một pattern phổ biến là key từ `request_id`, `session_id`, `user_id`, tên thiết bị hoặc ngày giờ bị dùng làm **tên field** thay vì **giá trị của một field cố định**.

Ví dụ nên đổi:

~~~json
{
  "requests": {
    "req-9812": "ok",
    "req-7721": "failed"
  }
}
~~~

thành cấu trúc có schema ổn định, chẳng hạn:

~~~json
{
  "request_results": [
    { "request_id": "req-9812", "status": "ok" },
    { "request_id": "req-7721", "status": "failed" }
  ]
}
~~~

Trường hợp này cần chọn **`nested`** nếu muốn truy vấn bảo đảm `request_id` và `status` thuộc **cùng phần tử**; hoặc cân nhắc một index sự kiện riêng có mỗi request là một document. Dùng mảng object thông thường mà không xét cross-object matches có thể gây lỗi nghiệp vụ.

### 5.2. ignore_dynamic_beyond_limit: bỏ qua field mới thay vì lỗi

Một số phiên bản Elasticsearch hỗ trợ:

~~~http
PUT /events-limited-lab/_settings
Content-Type: application/json

{
  "index.mapping.total_fields.ignore_dynamic_beyond_limit": true
}
~~~

Khi bật, những **dynamic field mới** vượt giới hạn có thể không được thêm vào mapping mà document vẫn được chấp nhận; field bỏ qua thường được phản ánh trong metadata **`_ignored`** để phục vụ kiểm tra. Giá trị có thể vẫn xuất hiện trong `_source`, nhưng **không được lập chỉ mục để tìm kiếm như field đã map**.

Đây là lựa chọn đánh đổi giữa **tính sẵn sàng của ingest** và **độ đầy đủ khả năng tìm kiếm**. Không được hiểu rằng hệ thống đã sửa mapping explosion. Một pipeline chấp nhận mọi dữ liệu nhưng âm thầm bỏ qua các field truy vấn quan trọng có thể gây lỗi dữ liệu khó phát hiện hơn việc từ chối document.

Nếu sử dụng, cần có chỉ số/kiểm tra các field bị bỏ qua, cơ chế cảnh báo và định nghĩa rõ field nghiệp vụ bắt buộc phải được lập chỉ mục.

### 5.3. Các giới hạn liên quan

Ngoài tổng số field, có những giới hạn khác phục vụ bảo vệ mapping và cấu trúc document:

| Setting | Vấn đề được hạn chế | Ghi chú |
| --- | --- | --- |
| `index.mapping.total_fields.limit` | Tổng định nghĩa mapping quá lớn | Hàng rào cho số field/index |
| `index.mapping.total_fields.ignore_dynamic_beyond_limit` | Hành vi khi field động vượt giới hạn | Có thể chấp nhận document nhưng bỏ qua field mới |
| `index.mapping.depth.limit` | Object lồng nhau quá sâu | Không thay thế field-count limit |
| `index.mapping.nested_fields.limit` | Quá nhiều kiểu `nested` khác nhau trong mapping | Khác với tổng số phần tử nested trong document |
| `index.mapping.nested_objects.limit` | Quá nhiều nested object trong một document | Ảnh hưởng kích thước document và chi phí xử lý |

Mỗi giới hạn có giá trị mặc định và phạm vi áp dụng phụ thuộc phiên bản. Không nên tăng đồng loạt khi chưa xác định loại cấu trúc gây lỗi. Với truy vấn chứa nhiều mệnh đề được sinh tự động, còn phải đánh giá giới hạn và chi phí Boolean query của phiên bản hiện tại.

## 6. Dynamic template là gì?

**Dynamic template** là tập quy tắc **chọn mapping cho field mới** dựa trên tên field, đường dẫn field hoặc kiểu giá trị được Elasticsearch phát hiện. Khi một dynamic field xuất hiện, Elasticsearch kiểm tra các template phù hợp và dùng định nghĩa mapping của template để tạo field.

Ví dụ, một log gửi `labels.region: "vn"`. Nếu để mặc định, chuỗi có thể được mapping thành `text` kèm `keyword` multi-field; nhưng ta chỉ cần **lọc chính xác**. Dynamic template có thể ép mọi chuỗi dưới `labels.*` thành `keyword`, giảm các field phụ và tránh analyzer không cần thiết.

### 6.1. Cú pháp cơ bản

~~~json
{
  "dynamic_templates": [
    {
      "labels_as_keyword": {
        "path_match": "labels.*",
        "match_mapping_type": "string",
        "mapping": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  ]
}
~~~

- **`dynamic_templates`**: danh sách có thứ tự các quy tắc.
- **Tên template** như `labels_as_keyword`: giúp quản lý và nhận diện quy tắc.
- **`match`**: so tên field, ví dụ `*_id`.
- **`path_match`**: so toàn bộ đường dẫn field, ví dụ `labels.region`.
- **`unmatch`**, **`path_unmatch`**: loại các field/đường dẫn không muốn áp dụng.
- **`match_mapping_type`**: so kiểu Elasticsearch suy ra từ JSON, như `string`, `long`, `double`, `boolean`, `date`, `object`.
- **`mapping`**: định nghĩa mapping dùng khi template khớp. Tùy nhu cầu, một số template có thể dùng `runtime` thay vì `mapping`.

**Thứ tự rất quan trọng:** khi nhiều template cùng khớp, **template khớp đầu tiên** được sử dụng. Hãy đặt quy tắc cụ thể trước quy tắc tổng quát, và kiểm thử với mẫu JSON thực tế.

### 6.2. Dynamic template không giới hạn số key

Dynamic template giải quyết **kiểu field được tạo**, không tự giới hạn **có bao nhiêu tên field mới**. Nếu `labels` vẫn nhận một triệu key khác nhau, mỗi key có thể được mapping thành một field `keyword` mới; chỉ có số multi-field và chi phí analyzer được giảm, mapping explosion vẫn có thể xảy ra.

Vì vậy, template cần đi cùng **hợp đồng dữ liệu**, giới hạn field và lựa chọn `flattened` hoặc `dynamic: false` cho những object thực sự chứa key tự do.

## 7. Lab: phối hợp strict mapping, dynamic template và flattened

Ta thiết kế index cho trang tìm kiếm sản phẩm. Dữ liệu lõi như ID, tên và thời gian phải có schema rõ ràng; label và metric có danh sách tên được ứng dụng kiểm soát; thuộc tính tự do được đưa vào một field `flattened`.

~~~mermaid
flowchart LR
    A["Product document JSON"] --> B{"Tên field?"}
    B -->|"product_id, title, created_at"| C["Mapping tường minh"]
    B -->|"labels.*, metrics.*"| D["Dynamic templates: keyword / numeric"]
    B -->|"attrs: key tự do"| E["flattened: một mapping field"]
    B -->|"raw_debug.*"| F["dynamic:false, giữ trong _source"]
    B -->|"Field root không khai báo"| G["dynamic:strict, từ chối"]
~~~

### Bước 1. Tạo index và mapping

~~~http
PUT /products-modeling-lab
Content-Type: application/json

{
  "settings": {
    "index.mapping.total_fields.limit": 200
  },
  "mappings": {
    "dynamic": "strict",
    "date_detection": false,
    "dynamic_templates": [
      {
        "label_keywords": {
          "path_match": "labels.*",
          "match_mapping_type": "string",
          "mapping": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      {
        "metric_integers": {
          "path_match": "metrics.*",
          "match_mapping_type": "long",
          "mapping": {
            "type": "long"
          }
        }
      },
      {
        "metric_decimals": {
          "path_match": "metrics.*",
          "match_mapping_type": "double",
          "mapping": {
            "type": "double"
          }
        }
      }
    ],
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "created_at": { "type": "date" },
      "attrs": { "type": "flattened" },
      "raw_debug": {
        "type": "object",
        "dynamic": false
      },
      "labels": {
        "type": "object",
        "dynamic": true
      },
      "metrics": {
        "type": "object",
        "dynamic": true
      }
    }
  }
}
~~~

Thiết kế này chủ ý phân vai:

1. **Root `dynamic: strict`** ngăn field top-level không mong đợi.
2. **`attrs` là `flattened`** cho màu sắc, tùy chọn, thông số bổ sung có tên key biến động mà chỉ cần lọc keyword.
3. **`raw_debug.dynamic: false`** giữ thông tin debug trong `_source` nhưng không lập chỉ mục các key con.
4. **`labels.dynamic: true`** cho phép tạo field mới dưới `labels` bằng template kiểu `keyword`.
5. **`metrics.dynamic: true`** tạo field số `long` hoặc `double` dựa trên kiểu JSON đã nhận.
6. **Field limit 200** chặn sự tăng trưởng quá mức. Vẫn phải whitelist hoặc giới hạn số tên `labels`/`metrics` ở tầng ingest.

Đây là ví dụ dạy cơ chế, **không phải một schema production sẵn dùng**. Nếu labels/metrics cũng hoàn toàn không kiểm soát key, nên dùng mô hình khác thay vì để dynamic template tạo field vô hạn.

### Bước 2. Lập chỉ mục document mẫu

~~~http
PUT /products-modeling-lab/_doc/p-1001?refresh=wait_for
Content-Type: application/json

{
  "product_id": "p-1001",
  "title": "Tai nghe Bluetooth",
  "created_at": "2026-11-29T09:00:00Z",
  "attrs": {
    "color": "black",
    "features": {
      "wireless": "yes",
      "noise_cancelling": "yes"
    }
  },
  "raw_debug": {
    "request_9f1": "sample-a",
    "collector": "ingest-node"
  },
  "labels": {
    "region": "vn",
    "tier": "standard"
  },
  "metrics": {
    "views": 120,
    "click_rate": 0.25
  }
}
~~~

Sau khi index, những field `labels.region`, `labels.tier`, `metrics.views` và `metrics.click_rate` được mapping theo template. Các key con của `attrs` và `raw_debug` **không tăng số mapped field riêng** theo cách của object dynamic thông thường.

Kiểm tra:

~~~http
GET /products-modeling-lab/_mapping
GET /products-modeling-lab/_doc/p-1001
GET /products-modeling-lab/_field_caps?fields=labels.*,metrics.*,attrs
~~~

Ở mapping, cần xác nhận `labels.region` có kiểu `keyword`, `metrics.views` là `long` và `metrics.click_rate` là `double`. `raw_debug.request_9f1` có thể xuất hiện trong `_source` nhưng không phải field riêng được lập chỉ mục.

### Bước 3. Truy vấn kết hợp field có kiểu rõ và flattened

~~~http
GET /products-modeling-lab/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "tai nghe" } }
      ],
      "filter": [
        { "term": { "labels.region": "vn" } },
        { "term": { "attrs.color": "black" } },
        { "range": { "metrics.views": { "gte": 100 } } }
      ]
    }
  }
}
~~~

Với document mẫu, điều kiện `labels.region`, `attrs.color` và `metrics.views` đều phù hợp. Lưu ý: **`flattened` xử lý leaf value như keyword** cho nhiều kiểu truy vấn, kể cả khi nguồn có giá trị số. Nếu cần `range` số, `sum` hoặc `avg`, nên lập field numeric riêng thay vì dùng `attrs.price` hoặc `attrs.views` rồi kỳ vọng ngữ nghĩa số.

### Bước 4. Thử trường root lạ và kiểm tra lỗi

Request sau **dự kiến bị từ chối** vì `unexpected_flag` chưa khai báo ở root:

~~~http
PUT /products-modeling-lab/_doc/p-invalid
Content-Type: application/json

{
  "product_id": "p-invalid",
  "title": "Sản phẩm không hợp lệ",
  "unexpected_flag": true
}
~~~

Lỗi thường thuộc nhóm `strict_dynamic_mapping_exception`. Nếu muốn thêm một field nghiệp vụ mới, hãy cập nhật mapping có kiểm soát hoặc chuẩn bị index version mới, cập nhật producer/consumer và kiểm thử trước khi triển khai.

### Bước 5. Thử key linh hoạt và xem field count

Thêm một key `attrs.serial_2026_001` không buộc Elasticsearch tạo một mapped field mới riêng dưới object `attrs`, vì đây là `flattened`. Ngược lại, nếu liên tục thêm các key mới trong `labels` thì dynamic template sẽ tạo mapped field mới cho mỗi key phù hợp; cuối cùng vẫn có thể chạm limit.

Có thể dùng:

~~~http
GET /products-modeling-lab/_mapping
GET /products-modeling-lab/_settings?filter_path=*.settings.index.mapping.total_fields
~~~

Đừng ước lượng số field bằng cách chỉ đếm `properties` ở root: object con, multi-field, runtime field và các định nghĩa khác cũng có thể được tính.

## 8. Kỹ thuật thiết kế tránh mapping explosion

Không có một kỹ thuật tối ưu cho mọi workload. Chọn theo tính chất key và nhu cầu truy vấn:

| Chiến lược | Nên dùng khi | Lợi ích | Giới hạn |
| --- | --- | --- | --- |
| **Explicit mapping + `dynamic: strict`** | Dữ liệu nghiệp vụ có schema ổn định | Phát hiện field lạ, bảo vệ hợp đồng | Producer cần đồng bộ khi đổi schema |
| **`dynamic: false`** trên object | Cần giữ debug payload nhưng không tìm theo từng key | Tránh tạo mapped field mới | Field mới không có khả năng search |
| **`flattened`** | Map JSON có key tự do, chủ yếu lọc bằng keyword | Giảm bùng nổ mapped field | Hạn chế truy vấn typed/range theo số |
| **Dynamic template** | Có nhóm field mới nhưng quy luật tên/kiểu rõ ràng và số key có giới hạn | Chuẩn hóa kiểu, giảm multi-field thừa | Không tự giới hạn lượng tên field |
| **Chuẩn hóa schema trong ingest** | Nguồn dữ liệu không đáng tin hoặc nhiều version | Loại/đổi tên key rác trước khi index | Thêm chi phí xử lý và quy trình quản lý |
| **Tách index/document theo domain** | Một document có quá nhiều nhánh dữ liệu không liên quan | Giảm coupling, phù hợp truy vấn riêng | Tốn công đồng bộ và truy vấn đa index |
| **Index template / component template** | Nhiều index cùng loại, rollover hoặc data stream | Đồng bộ mapping và giới hạn lúc tạo index | Phải quản lý thứ tự/ưu tiên template |

### 8.1. Chuyển key động thành giá trị

**Không dùng những giá trị duy nhất làm tên key**. Ví dụ:

~~~json
{
  "sessions": {
    "session-100": 12,
    "session-101": 23
  }
}
~~~

Nếu bài toán chỉ cần tra cứu từng session, có thể mô hình hóa thành:

~~~json
{
  "session_id": "session-100",
  "event_count": 12
}
~~~

và lưu mỗi session thành document riêng. Nếu cần giữ một map nhưng chỉ tìm `session-100` theo giá trị chính xác, cân nhắc `flattened` cùng kiểm soát dung lượng document.

### 8.2. Ưu tiên kiểu rõ ràng cho field được dùng thường xuyên

Một field được dùng để range/aggregation/sort theo số hoặc ngày tháng nên có mapping `long`, `double`, `date` đúng ngữ nghĩa. Không phải mọi metadata đều đưa vào `flattened` chỉ vì tiện. Với giá trị tiền, chọn kiểu và độ chính xác phù hợp; với IP cần lọc mạng, dùng `ip`; với full-text search, dùng `text` và analyzer phù hợp.

Các field cần ranking quan trọng, vector embedding hoặc geo-search thường cần mapping chuyên dụng; dùng object key động để chứa hàng nghìn thành phần vector không phải cách thay thế phù hợp cho `dense_vector`.

### 8.3. Kiểm soát dynamic template bằng path và thứ tự

Ví dụ cần mọi field kết thúc bằng `_id` là `keyword`:

~~~json
{
  "dynamic_templates": [
    {
      "ids": {
        "match": "*_id",
        "match_mapping_type": "string",
        "mapping": { "type": "keyword" }
      }
    }
  ]
}
~~~

Nếu cũng có rule tổng quát cho mọi chuỗi, đặt **rule `ids` trước** để nó được ưu tiên. Tránh pattern quá rộng như `path_match: "*"` nếu có thể bắt nhầm object/nested field hoặc gây mapping sai kiểu. Có thể dùng `path_unmatch` để loại một nhánh và `match_pattern: "regex"` khi cần biểu thức chính quy; nên kiểm tra chính xác trên phiên bản Elasticsearch đang chạy.

### 8.4. Template là chính sách schema, không phải biện pháp cứu chữa sau khi field đã tạo

Dynamic template áp dụng khi **field mới được phát hiện và cần thêm vào mapping**. Nó không tự thay đổi kiểu của field đã có, không xóa mapping cũ và không tự chuyển dữ liệu đã được index.

Nếu field `labels.region` trước đây đã là `text`, thêm template `keyword` về sau không tự biến nó thành `keyword`. Cần lập kế hoạch mapping version mới và reindex khi phải thay đổi kiểu dữ liệu đã tồn tại.

## 9. Quy trình xử lý index đã bị mapping explosion

Giả sử index log production đã có hàng chục nghìn mapped field vì một collector gửi ID ngẫu nhiên làm key.

1. **Khoanh vùng nguồn sinh key:** xem index mapping, mẫu document, ingest pipeline và phiên bản producer. Phân biệt field thực sự cần truy vấn với metadata phụ.
2. **Ngăn phát sinh thêm field mới:** sửa collector để chuẩn hóa tên, dùng giới hạn field hiện hữu và cân nhắc `dynamic: false` hoặc `strict` ở schema mới. Không đổi bừa bãi khi có producer phụ thuộc field cũ.
3. **Thiết kế index mới:** khai báo schema tường minh, chọn `flattened` cho map tự do, template cho nhóm field có số key được kiểm soát và giới hạn tổng field.
4. **Chuyển dữ liệu:** dùng `_reindex` với xử lý/chuẩn hóa dữ liệu thích hợp; lưu ý reindex không tự sao chép toàn bộ settings, mapping hoặc alias nguồn sang đích.
5. **Bảo đảm cập nhật đồng thời:** xử lý delta từ CDC/outbox, dual-write có kiểm soát hoặc tạm dừng ghi ngắn tùy tính nhất quán mong muốn.
6. **Kiểm tra và cutover:** đối soát số document, ID, update/delete, kết quả Query DSL, aggregation, tốc độ index/search; chuyển alias nguyên tử khi dữ liệu đã sẵn sàng.
7. **Theo dõi sau triển khai:** xem field count, mapping growth, lỗi index, `_ignored`, heap và độ trễ cluster-state.

~~~mermaid
flowchart LR
    Old["Index v1: key động gây mapping explosion"] --> Diagnose["Xác định key, schema và nguồn"]
    Diagnose --> New["Tạo index v2: explicit + flattened + template"]
    Old --> Reindex["Reindex và chuẩn hóa"]
    New --> Reindex
    Reindex --> Delta["Đồng bộ thay đổi cuối"]
    Delta --> Check["Đối soát dữ liệu và truy vấn"]
    Check --> Switch["Chuyển alias đọc/ghi"]
    Switch --> Monitor["Giám sát field count, index/search"]
~~~

**Không thể mặc định xóa một mapped field cũ khỏi index đang có và lấy lại toàn bộ tài nguyên ngay lập tức.** Trong nhiều tình huống cần tạo index mới/reindex để loại bỏ những mapping không còn cần thiết. Alias giúp giữ tên API ổn định cho ứng dụng nhưng không tự sửa dữ liệu hoặc schema.

## 10. Giám sát và chẩn đoán

Một số API read-only:

~~~http
# Xem mapping thực tế
GET /products-modeling-lab/_mapping

# Xem cài đặt giới hạn field
GET /products-modeling-lab/_settings?include_defaults=true&filter_path=*.settings.index.mapping.total_fields,*.defaults.index.mapping.total_fields

# Xem khả năng field cho search/aggregation
GET /products-modeling-lab/_field_caps?fields=*

# Xem tình trạng index và cluster ở mức cơ bản
GET /_cat/indices/products-modeling-lab?v
GET /_cluster/health
~~~

Với index có mapping rất lớn, yêu cầu `_mapping` hoặc `_field_caps?fields=*` có thể trả payload lớn. Hãy giới hạn index, field pattern hoặc sử dụng công cụ phân tích thích hợp, thay vì gọi liên tục trên mọi index production.

Các nhóm chỉ số nên giám sát:

- Số mapped field và tốc độ tăng theo ngày/tuần; field nào mới xuất hiện bất thường.
- Lỗi `Limit of total fields` và số document bị từ chối do mapping.
- Số document/field bị bỏ qua nếu dùng `ignore_dynamic_beyond_limit` hoặc `ignore_malformed`.
- JVM heap của node, CPU, độ trễ lập chỉ mục, độ trễ truy vấn, số pending tasks và thời gian cập nhật cluster state.
- Thời gian phản hồi các API metadata/query được ứng dụng hoặc Kibana sử dụng.

Nếu lỗi ghi bắt đầu khi một phiên bản ứng dụng triển khai, hãy kiểm tra thay đổi **định dạng JSON đầu vào**, đặc biệt các nhánh map có key từ request ID, trường HTTP headers tùy ý, tag từ client hoặc dữ liệu chưa chuẩn hóa.

## 11. Các lỗi thiết kế thường gặp

| Nhầm lẫn | Vì sao không đúng | Cách khắc phục |
| --- | --- | --- |
| “Tăng `total_fields.limit` là xử lý xong mapping explosion” | Chỉ trì hoãn lúc chạm trần; metadata và tài nguyên tiếp tục tăng | Chuẩn hóa key, thay mô hình, đo đạc |
| “`dynamic_templates` bảo đảm không sinh quá nhiều field” | Template kiểm soát **kiểu**, vẫn có thể tạo vô số **tên** | Giới hạn tên key và dùng `flattened` khi phù hợp |
| “`dynamic: false` xóa field lạ khỏi document” | Trường vẫn có thể tồn tại trong `_source` | Hiểu rõ khác biệt source và index |
| “`dynamic: runtime` không ảnh hưởng cluster state” | Runtime mappings vẫn có định nghĩa field và chi phí | Đo field count và truy vấn thực tế |
| “Một array có 10.000 giá trị tức là 10.000 field” | Nhiều giá trị cùng tên field không phải nhiều mapped field | Phân biệt cardinality, số document, field count |
| “`flattened` tự hiểu số và ngày như field typed” | Leaf value thường có ngữ nghĩa keyword | Tách field typed nếu cần range/aggregation numeric |
| “Field dùng được trong `_source` nghĩa là searchable” | `_source` lưu dữ liệu; search phụ thuộc mapping/index hoặc runtime | Kiểm tra `_mapping`, field caps và query |
| “Template mới sẽ đổi mapping cũ ngay” | Chỉ áp dụng khi dynamic field mới xuất hiện | Reindex theo schema/version mới |
| “Tăng limit đủ cao là không còn lỗi” | Có thể chạm các giới hạn khác hoặc gây quá tải | Giữ limit hợp lý, phân tách workload |

## 12. Tự kiểm tra và bài tập

1. Một dịch vụ thu thập 1 triệu document với các field `event_id`, `user_id`, `status` cố định. Một dịch vụ khác thu 10.000 document nhưng mỗi document tạo 20 key `header_<random>`. Hệ thống nào có nguy cơ mapping explosion cao hơn, và vì sao?
2. Khi nào `dynamic: strict` nên đặt tại root, còn `dynamic: false` nên đặt trên object? Cho ví dụ về hậu quả nếu đảo ngược hai lựa chọn đó.
3. Index được cấu hình `index.mapping.total_fields.limit: 200` rồi chạm trần. Vì sao tiếp tục nâng lên 20.000 có thể làm tình hình tệ hơn? Đề xuất ba phép đo trước khi đổi giới hạn.
4. Một map chứa 500.000 key khác nhau nhưng chỉ cần tìm chính xác theo vài key. Bạn chọn `object`, `nested`, `flattened` hay tách thành index khác? Nêu cả lợi ích và hạn chế.
5. Dynamic template `path_match: "labels.*"` ép chuỗi về `keyword`. Nếu mỗi request tạo một key mới trong `labels`, liệu còn mapping explosion không?
6. Có hai dynamic template cùng khớp tên `order_id`: rule chung cho mọi `string` và rule riêng cho `*_id`. Thứ tự hai template ảnh hưởng như thế nào?
7. Trong lab, vì sao `metrics.views` có thể dùng numeric range, còn `attrs.features.wireless` dùng kiểu so khớp keyword? Vì sao cần tách `attrs.price` thành trường số riêng khi cần `sum`?
8. Thử gửi `unexpected_flag` ở root của `products-modeling-lab`. Dự đoán loại lỗi và giải thích vì sao `raw_debug.any_random_key` lại được chấp nhận mà không tạo mapped field mới.
9. Nếu bật `ignore_dynamic_beyond_limit`, điều gì thay đổi với sự thành công của thao tác ghi, tính đầy đủ kết quả tìm kiếm và việc theo dõi `_ignored`?
10. Thiết kế kế hoạch migration từ index có 15.000 field dư thừa sang index mới chỉ chứa field cần truy vấn. Trình bày cách xử lý dữ liệu phát sinh khi reindex, kiểm tra chất lượng và chuyển alias.

## 13. Ghi nhớ

**Mapping explosion chủ yếu là vấn đề số lượng tên field và metadata mapping**, không đơn thuần là có nhiều document hoặc một field có nhiều giá trị. Giới hạn **`index.mapping.total_fields.limit`** chặn sự tăng trưởng, nhưng phải xử lý nguồn sinh key mới giải quyết tận gốc.

Với dữ liệu lõi có schema rõ, ưu tiên **explicit mapping** và `dynamic: strict`; với object chỉ giữ để chẩn đoán, cân nhắc `dynamic: false`; với map có key tự do cần lọc keyword, cân nhắc **`flattened`**; với các field mới có quy luật tên và **số lượng được kiểm soát**, dùng **dynamic template** để gán đúng kiểu. Luôn kiểm tra mapping thực tế, độ trễ indexing/search và dữ liệu bị bỏ qua trước khi đưa thiết kế vào production.

### Tài liệu tham khảo

- [Elastic Docs – Mapping explosion](https://www.elastic.co/docs/troubleshoot/elasticsearch/mapping-explosion)
- [Elastic Docs – Mapping limit settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit)
- [Elastic Docs – Dynamic field mapping](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-field-mapping)
- [Elastic Docs – Dynamic mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dynamic)
- [Elastic Docs – Dynamic templates](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-templates)
- [Elastic Docs – Flattened field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened)
- [Elastic Docs – Reindex documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices)
