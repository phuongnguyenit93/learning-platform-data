# Cập nhật từng phần, doc_as_upsert và scripted upsert

## 1. Vì sao cần nhiều cách cập nhật document?

Một ứng dụng bán hàng dùng Elasticsearch để tìm đơn hàng theo trạng thái, thống kê doanh thu và hiển thị kết quả qua Java/Spring Boot. Sau khi tạo đơn, hệ thống lần lượt nhận các sự kiện:

- Khách hàng đổi thành phố giao hàng.
- Bộ phận thanh toán cập nhật trạng thái đơn thành `paid`.
- Hệ thống xử lý sự kiện tăng số lần đồng bộ.
- Một event có thể đến trước khi document đơn hàng xuất hiện trong Elasticsearch.
- Nhiều consumer có thể cố cập nhật cùng một document gần như đồng thời.

Nếu mỗi lần chỉ đổi một trường mà ứng dụng luôn đọc toàn bộ document, sửa JSON rồi ghi lại bằng `PUT /_doc/{id}`, nguy cơ ghi đè dữ liệu của worker khác sẽ tăng. Elasticsearch cung cấp **Update API**, cho phép gửi trường cần thay đổi hoặc một script xử lý ngay tại shard chứa document.

Ba khái niệm cần phân biệt:

1. **Partial update (`doc`):** cập nhật một số trường của **document đã tồn tại**.
2. **`doc_as_upsert`:** dùng chính nội dung `doc` để **tạo document nếu chưa có**, hoặc cập nhật một phần khi đã có.
3. **`scripted_upsert`:** cho chạy script **cả lúc document chưa tồn tại lẫn lúc đã tồn tại**, với khả năng phân biệt nhánh tạo mới và cập nhật.

Đây là bài thuộc chương **Thao tác document** trong module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Hiểu Update API giúp xây pipeline lập chỉ mục, phục vụ Query DSL và aggregation trên dữ liệu mới, tránh lỗi ghi trùng khi đồng bộ, lựa chọn cách thao tác phù hợp trong Java API Client hoặc Spring Data Elasticsearch.

### Sau bài này, bạn sẽ làm được gì?

- Gọi đúng `POST /<index>/_update/<id>` và hiểu cơ chế read–modify–reindex.
- Phân biệt `doc`, `upsert`, `doc_as_upsert`, `script` và `scripted_upsert` theo từng tình huống.
- Viết Painless script tăng bộ đếm, chỉnh danh sách, loại bỏ field và xử lý nhánh tạo mới.
- Nhận biết `noop`, `404`, `409`, lỗi mapping/script và giới hạn near-real-time.
- Kiểm soát đồng thời bằng `retry_on_conflict` hoặc `if_seq_no`/`if_primary_term` mà không hiểu sai thành bảo đảm exactly-once.
- Thực hành REST, Bulk Update và ví dụ Java/Spring Boot.

## 2. Update API hoạt động ra sao?

### 2.1. Cú pháp

```http
POST /<index-or-write-alias>/_update/<document-id>
{
  "doc": {
    "status": "paid"
  }
}
```

Trong ví dụ này:

- `POST` là phương thức của Update API.
- `<index-or-write-alias>` là index hoặc alias định tuyến đến **một index nhận ghi**.
- `_update` là endpoint cập nhật document.
- `<document-id>` là metadata `_id`; không phải field tên `id` trong `_source`.
- `doc` là đối tượng chứa phần dữ liệu muốn trộn vào `_source` hiện có.

Đừng nhầm đường dẫn `POST /index/_update/id` với `PUT /index/_doc/id`: chúng có ngữ nghĩa khác nhau.

### 2.2. “Partial update” không phải sửa tại chỗ trong Lucene

Elasticsearch thực hiện các bước logic sau ngay tại shard có document:

```text
                 Update request
                       |
                       v
             Xác định shard theo ID/routing
                       |
                       v
              Đọc _source hiện có
                       |
                 +-----+------+
                 |            |
               doc          script
                 |            |
               merge      chạy Painless
                 |            |
                 +-----+------+
                       |
                 Phát hiện noop?
                       |
              Index phiên bản mới
                       |
            Replication / response
                       |
              Refresh khi phù hợp
                       |
               Search thấy dữ liệu
```

**Update không chỉnh vài byte của Lucene document tại chỗ**. Về cơ bản Elasticsearch phải lập chỉ mục phiên bản mới của document sau khi hợp nhất hoặc chạy script. API thực hiện phần read–modify–index gần dữ liệu, giảm một vòng GET/PUT từ ứng dụng và giảm một số cơ hội đụng độ, nhưng không biến thao tác thành transaction của toàn hệ thống.

Update API cần `_source` khả dụng theo cách triển khai hỗ trợ; nếu index vô hiệu hóa `_source` theo cấu hình không tương thích, các thao tác cập nhật thông thường sẽ không hoạt động như mong muốn.

### 2.3. Bảng so sánh với Index API

| Yêu cầu | Ví dụ | Khi document đã có | Khi document chưa có |
|---|---|---|---|
| Index API với ID | `PUT /orders/_doc/1` | Thay thế nội dung document bằng body mới | Tạo document |
| Partial Update | `POST /orders/_update/1` + `doc` | Trộn các trường được gửi | Thường trả `404 document_missing_exception` |
| Update + `doc_as_upsert` | `doc` và `doc_as_upsert: true` | Trộn `doc` | Tạo từ chính `doc` |
| Update + `doc` và `upsert` | Hai object riêng | Trộn `doc` | Tạo từ `upsert` |
| Update + script | `script` | Chạy script trên `_source` hiện có | Thường lỗi nếu không có upsert phù hợp |
| Update + `script` và `upsert` | Script và document khởi tạo | Chạy script | Mặc định tạo từ `upsert`, không chạy script cho nhánh tạo |
| `scripted_upsert: true` | `script` + `upsert` | Chạy script | **Cũng chạy script** với ngữ cảnh tạo mới |

Chú ý: gửi cả `doc` và `script` trong cùng request không phải “cộng dồn cả hai” — Elasticsearch **bỏ qua `doc`** khi có script.

## 3. Chuẩn bị một index thực hành

Các lệnh dưới đây dành cho Kibana Dev Tools hoặc REST client trên **môi trường thử nghiệm**. Tạo index `orders-update-lab` mới để không ảnh hưởng dữ liệu có sẵn.

### Bước 1 — Tạo mapping tường minh

```http
PUT /orders-update-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "quantity": {
        "type": "integer"
      },
      "event_count": {
        "type": "integer"
      },
      "total_vnd": {
        "type": "long"
      },
      "tags": {
        "type": "keyword"
      },
      "shipping": {
        "type": "object",
        "properties": {
          "city": {
            "type": "keyword"
          },
          "priority": {
            "type": "boolean"
          }
        }
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

Ở lab một node, đặt replica bằng 0 để các primary shard có thể đạt trạng thái green. Production cần chọn shard/replica theo yêu cầu chịu lỗi. `dynamic: strict` giúp nhận diện field lạ, nhưng **không bắt buộc mọi field được khai báo phải xuất hiện trong từng document**.

### Bước 2 — Tạo document gốc

```http
PUT /orders-update-lab/_doc/order-1001?refresh=wait_for
{
  "order_id": "order-1001",
  "customer_id": "customer-42",
  "status": "new",
  "quantity": 2,
  "event_count": 0,
  "total_vnd": 1490000,
  "tags": ["online", "first-time"],
  "shipping": {
    "city": "Ha Noi",
    "priority": false
  },
  "updated_at": "2026-11-29T08:00:00Z"
}
```

`refresh=wait_for` đợi cho đến khi thao tác trở nên khả kiến với search ở chu kỳ refresh phù hợp. Bài lab dùng cách này để dễ kiểm chứng; khi ingest số lượng lớn, không nên buộc mọi request phải chờ refresh nếu nghiệp vụ không yêu cầu.

Kiểm tra trạng thái ban đầu:

```http
GET /orders-update-lab/_doc/order-1001
```

Trong phản hồi, `_id` là `order-1001`, `_source` giữ nội dung nghiệp vụ; những metadata như `_seq_no` và `_primary_term` được Elasticsearch gán và sẽ dùng ở phần kiểm soát đồng thời.

## 4. Partial update bằng `doc`

### 4.1. Chỉ gửi trường thay đổi

```http
POST /orders-update-lab/_update/order-1001?refresh=wait_for
{
  "doc": {
    "status": "paid",
    "updated_at": "2026-11-29T08:30:00Z"
  }
}
```

Sau lệnh này, `status` đổi thành `paid`, `updated_at` được cập nhật, còn `quantity`, `total_vnd`, `tags` và `shipping` vẫn giữ giá trị trước đó. Đây là sự khác biệt cốt lõi so với gửi một document thiếu field qua Index API.

### 4.2. Object được hợp nhất, array thường được thay thế

Giả sử `shipping` đang là:

```json
{
  "city": "Ha Noi",
  "priority": false
}
```

Gửi:

```http
POST /orders-update-lab/_update/order-1001?refresh=wait_for
{
  "doc": {
    "shipping": {
      "city": "Da Nang"
    },
    "tags": ["priority"]
  }
}
```

Kết quả logic của các trường liên quan:

```json
{
  "shipping": {
    "city": "Da Nang",
    "priority": false
  },
  "tags": ["priority"]
}
```

Trong partial update, object thông thường được hợp nhất theo key một cách đệ quy; nhưng **mảng không được trộn theo từng phần tử** như một cấu trúc quan hệ — mảng `tags` ở ví dụ này được thay mới. Đừng mặc định rằng gửi `["priority"]` sẽ tự thêm vào mảng cũ và giữ `online`, `first-time`.

Với các mảng object hoặc field kiểu `nested`, cần thiết kế rõ liệu thao tác là **thay cả mảng** hay **chỉnh một phần tử**. Thêm/xóa phần tử có điều kiện thường thích hợp hơn với script đã kiểm thử.

### 4.3. Update không đồng nghĩa PATCH HTTP

Elasticsearch dùng `POST /_update`, chứ không phải endpoint HTTP `PATCH` theo JSON Patch RFC 6902 hoặc JSON Merge Patch RFC 7396. Không gửi các phép toán `add`/`replace`/`remove` theo cú pháp JSON Patch và mong Update API tự hiểu.

`doc` là **partial source document** mà Elasticsearch trộn theo cơ chế của Update API. Nếu cần xóa key khỏi document, nên dùng script như mục 8; gán `null` không nhất thiết tương đương việc xóa key khỏi `_source`.

### 4.4. Nếu document chưa tồn tại

```http
POST /orders-update-lab/_update/order-does-not-exist
{
  "doc": {
    "status": "paid"
  }
}
```

Không có document đích và không có upsert, Elasticsearch thường trả HTTP `404` với lỗi kiểu `document_missing_exception`. Đây là hành vi có ích khi nghiệp vụ không cho phép một sự kiện “đơn đã thanh toán” tự tạo ra đơn hàng không hợp lệ.

## 5. Phát hiện thao tác không thay đổi: `noop`

Update API với `doc` thường bật `detect_noop` mặc định. Nếu gửi patch không làm thay đổi dữ liệu đã lưu, Elasticsearch có thể không lập chỉ mục lại document và trả `result: "noop"`.

Sau khi `status` đã là `paid`, thử:

```http
POST /orders-update-lab/_update/order-1001
{
  "doc": {
    "status": "paid"
  }
}
```

Phản hồi minh họa:

```json
{
  "_index": "orders-update-lab",
  "_id": "order-1001",
  "result": "noop"
}
```

Đây là phản hồi **rút gọn**: API thực tế còn metadata phiên bản, sequence number, primary term và thông tin shard. Không nên dự đoán những con số này nếu chưa chạy request.

Có thể tắt cơ chế phát hiện noop:

```http
POST /orders-update-lab/_update/order-1001
{
  "doc": {
    "status": "paid"
  },
  "detect_noop": false
}
```

Thông thường nên giữ `detect_noop: true` để tránh những lần lập chỉ mục lại không cần thiết. Khi dùng script, đừng mặc định mọi phép gán cùng giá trị đều có cùng hành vi noop như partial `doc`; nếu cần bỏ qua cập nhật, thiết kế logic script có chủ đích theo ngữ cảnh API/phiên bản.

**Noop không phải bằng chứng về idempotency end-to-end.** Nếu request đã gây hiệu ứng phụ ở hệ khác, hoặc event tăng bộ đếm được gửi hai lần, kết quả nghiệp vụ vẫn có thể bị lặp.

## 6. Upsert: cập nhật nếu có, tạo mới nếu chưa có

*Upsert* là kết hợp *update* và *insert*. Có hai cách phổ biến với `doc`:

1. Dùng `doc` và `upsert` là **hai đối tượng khác nhau**.
2. Dùng `doc_as_upsert: true` để lấy chính `doc` làm dữ liệu khởi tạo.

### 6.1. `doc` + `upsert`: hai nhánh khác dữ liệu

Ví dụ:

```http
POST /orders-update-lab/_update/order-1003?refresh=wait_for
{
  "doc": {
    "status": "paid",
    "updated_at": "2026-11-29T09:00:00Z"
  },
  "upsert": {
    "order_id": "order-1003",
    "customer_id": "customer-42",
    "status": "new",
    "quantity": 1,
    "event_count": 0,
    "total_vnd": 250000,
    "tags": ["recovered"],
    "updated_at": "2026-11-29T09:00:00Z"
  }
}
```

- **Nếu `order-1003` đã tồn tại:** Elasticsearch trộn `doc`, do đó `status` chuyển thành `paid`.
- **Nếu `order-1003` chưa tồn tại:** Elasticsearch tạo từ `upsert`; trong ví dụ này trạng thái khởi tạo là `new`, **không phải `paid`**.

Điểm này rất dễ gây nhầm lẫn. Kết quả lần đầu có thể là `created`, còn lần gửi tiếp theo thay đổi document theo nhánh update. Khi dùng một lệnh chung cho tạo mới và cập nhật, sự khác nhau giữa hai nhánh phải xuất phát từ yêu cầu nghiệp vụ thật sự.

### 6.2. Khi nào cần `upsert` riêng?

- Khi document mới phải có đủ field khởi tạo, còn patch cho document cũ chỉ chứa một vài trường.
- Khi giá trị mặc định khi tạo mới khác giá trị muốn cập nhật nếu đã tồn tại.
- Khi một sự kiện đến trước bản ghi và ứng dụng **cho phép** tạo placeholder có trạng thái ban đầu riêng.

Nếu thiếu dữ liệu bắt buộc để tạo document hợp lệ, tốt hơn nên trả lỗi hoặc xử lý sự kiện ở hàng đợi/chờ đồng bộ thay vì tạo placeholder không đầy đủ.

## 7. `doc_as_upsert`: dùng cùng một `doc` cho cả hai nhánh

### 7.1. Ví dụ

```http
POST /orders-update-lab/_update/order-1002?refresh=wait_for
{
  "doc": {
    "order_id": "order-1002",
    "customer_id": "customer-88",
    "status": "new",
    "quantity": 1,
    "event_count": 0,
    "total_vnd": 790000,
    "tags": ["online"],
    "updated_at": "2026-11-29T09:10:00Z"
  },
  "doc_as_upsert": true
}
```

Nếu chưa có document `order-1002`, Elasticsearch tạo nó bằng toàn bộ `doc`. Nếu đã có, Elasticsearch trộn những trường trong `doc` vào document hiện tại.

Về ý nghĩa, request gần với:

```json
{
  "doc": {
    "status": "new"
  },
  "upsert": {
    "status": "new"
  }
}
```

Đoạn JSON trên **chỉ minh họa hai nhánh cùng nhận giá trị từ `doc`**, không tương đương hoàn toàn về field với request `order-1002` đầy đủ ở trên.

### 7.2. Tại sao đơn giản nhưng không phải lúc nào cũng an toàn?

Giả sử một consumer gửi lại request này sau khi đơn đã chuyển sang `paid`. Nếu `doc` vẫn chứa `"status": "new"`, thao tác lặp có thể **ghi đè trạng thái mới bằng trạng thái cũ**. `doc_as_upsert` không tự phát hiện event đến trễ, không so sánh business version và không bảo đảm thứ tự cập nhật.

Với hệ thống dựa trên event:

- Tạo `_id` ổn định để tránh tạo nhiều document cho cùng một thực thể.
- Chọn `doc` thực sự đại diện trạng thái hiện hành, hoặc kiểm tra phiên bản nguồn.
- Nếu event có thể đến sai thứ tự, dùng cơ chế chống stale update, ví dụ version nguồn, optimistic concurrency hoặc script kiểm tra `event_version`.
- Không dùng `doc_as_upsert` cho mọi event một cách máy móc.

### 7.3. Giới hạn quan trọng: ingest pipeline

Tài liệu Update API nêu rõ: **dùng ingest pipeline với `doc_as_upsert` không được hỗ trợ**. Nếu ứng dụng phụ thuộc ingest pipeline để chuẩn hóa, bổ sung trường hoặc sinh enrichment cho document mới, cần thiết kế đường tạo/index riêng phù hợp, hoặc lựa chọn phương án upsert được phiên bản triển khai hỗ trợ sau khi kiểm thử.

Không nên giả định rằng việc cấu hình `default_pipeline` cho index khiến `doc_as_upsert` tự chạy qua pipeline như một Index API bình thường. Đây là một điểm cần đánh dấu trong checklist trước production.

## 8. Scripted update bằng Painless

`script` là lựa chọn khi thay đổi mới phụ thuộc vào **giá trị đang có** của document, không chỉ là phép gán trường.

### 8.1. Tăng bộ đếm ở phía shard

```http
POST /orders-update-lab/_update/order-1001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
```

Trong script:

- `ctx` là context được cung cấp khi Elasticsearch thực thi Update API.
- `ctx._source` là map các field của document đang được sửa.
- `params.increment` nhận tham số từ request thay vì ghép giá trị vào source code.
- Script chạy ở phạm vi cập nhật **một document** trên shard tương ứng.

Nếu `event_count` chưa tồn tại hoặc mang kiểu không phù hợp, phép cộng có thể lỗi. Trong dữ liệu thực, nên khởi tạo field rõ ràng khi tạo document hoặc bảo vệ bằng điều kiện null.

Ví dụ xử lý an toàn hơn khi field có thể chưa có:

```http
POST /orders-update-lab/_update/order-1001
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.event_count == null) { ctx._source.event_count = 0; } ctx._source.event_count += params.increment;",
    "params": {
      "increment": 2
    }
  }
}
```

Hạn chế nhận code Painless tự do từ client. Service nên sở hữu script nguồn hoặc dùng stored script được kiểm soát, chỉ cho caller truyền tham số đã validate.

### 8.2. Thêm phần tử vào mảng, tránh trùng lặp

Giả sử `tags` là mảng keyword. Để thêm nhãn chỉ một lần:

```http
POST /orders-update-lab/_update/order-1001
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.tags == null) { ctx._source.tags = new ArrayList(); } if (!ctx._source.tags.contains(params.tag)) { ctx._source.tags.add(params.tag); }",
    "params": {
      "tag": "audit-checked"
    }
  }
}
```

Việc kiểm tra `contains` giúp hạn chế trùng nhãn, nhưng nếu document có mảng cực lớn, thao tác này vẫn cần quét danh sách. Nếu dữ liệu yêu cầu unique set quy mô lớn hoặc truy cập theo khóa, nên cân nhắc thiết kế document khác thay vì dùng mảng không giới hạn.

### 8.3. Xóa trường khỏi `_source`

```http
POST /orders-update-lab/_update/order-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.shipping.remove('priority')"
  }
}
```

Script này xóa key `priority` bên trong object `shipping` của document, nếu object tồn tại. Mapping của `shipping.priority` **không bị xóa** khỏi index chỉ vì một document không còn field ấy. Nếu field `shipping` có thể null/vắng, script production nên kiểm tra trước khi gọi `remove`.

Painless Update Context còn cho phép điều khiển thao tác như bỏ qua hoặc xóa document qua `ctx.op` khi phù hợp. Đây là quyền mạnh: chỉ sử dụng với điều kiện được kiểm thử, quyền truy cập tối thiểu và xử lý hậu quả nghiệp vụ.

### 8.4. `doc` và `script` không được xử lý lần lượt

Tránh gửi request như:

```http
POST /orders-update-lab/_update/order-1001
{
  "doc": {
    "status": "shipped"
  },
  "script": {
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
```

Khi có `script`, **`doc` bị bỏ qua**. Nếu muốn vừa đổi `status` vừa tăng counter, hãy thực hiện cả hai thay đổi trong cùng script, hoặc chia thành các thao tác được điều phối có chủ đích.

## 9. Script thường + `upsert`: script không chạy khi tạo mới

Ví dụ muốn tăng counter nếu document tồn tại, nhưng khởi tạo nếu chưa tồn tại:

```http
POST /orders-update-lab/_update/order-2000?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 3
    }
  },
  "upsert": {
    "order_id": "order-2000",
    "status": "new",
    "event_count": 0
  }
}
```

Trong request này:

- **Không tồn tại:** dùng `upsert` và tạo document với `event_count: 0`, script **không được chạy** theo hành vi mặc định.
- **Đã tồn tại:** chạy script và tăng `event_count` thêm 3.

Đây là một nguồn bug phổ biến: developer tưởng `upsert` chỉ cung cấp document ban đầu, còn script luôn tăng counter, nên mong document mới có `event_count: 3`. Thực tế mặc định của nhánh tạo mới khác.

Nếu business rule yêu cầu **cả lần tạo mới cũng phải cộng sự kiện đầu tiên**, dùng `scripted_upsert: true`.

## 10. Scripted upsert: script chạy cả khi document chưa tồn tại

### 10.1. Cấu trúc

```http
POST /<index>/_update/<id>
{
  "scripted_upsert": true,
  "script": {
    "lang": "painless",
    "source": "..."
  },
  "upsert": {}
}
```

`scripted_upsert` chỉ có ý nghĩa khi kết hợp **script**. `upsert` cung cấp nguồn khởi tạo cho trường hợp chưa có document; có thể là object rỗng để script điền toàn bộ dữ liệu. Trong ngữ cảnh này, script có thể nhận biết thao tác tạo mới thông qua `ctx.op == 'create'`.

### 10.2. Ví dụ đầy đủ: ghi nhận event đầu tiên và các event tiếp theo

```http
POST /orders-update-lab/_update/order-2001?refresh=wait_for
{
  "scripted_upsert": true,
  "script": {
    "lang": "painless",
    "source": """
      if (ctx.op == 'create') {
        ctx._source.order_id = params.order_id;
        ctx._source.status = 'new';
        ctx._source.event_count = params.increment;
      } else {
        ctx._source.event_count += params.increment;
      }
    """,
    "params": {
      "order_id": "order-2001",
      "increment": 3
    }
  },
  "upsert": {}
}
```

Trong Kibana Dev Tools, cú pháp chuỗi nhiều dòng với ba dấu nháy kép như trên được hỗ trợ trong ví dụ console. Khi gọi HTTP JSON thuần qua Java/curl, **phải gửi một chuỗi JSON hợp lệ**, nghĩa là escape newline hoặc dùng một dòng source; không coi `"""` là cú pháp JSON chuẩn.

Lần đầu, `order-2001` chưa có nên `ctx.op == 'create'`. Script đặt `event_count: 3` ngay khi tạo. Lần gọi thứ hai với cùng request, document đã tồn tại và script chạy nhánh `else`, tăng tổng lên 6.

```http
GET /orders-update-lab/_doc/order-2001
```

Kỳ vọng sau hai lần gửi thành công:

```json
{
  "order_id": "order-2001",
  "status": "new",
  "event_count": 6
}
```

JSON trên là phần `_source` minh họa, không phải toàn bộ phản hồi REST.

**Cảnh báo quan trọng:** đây là logic cộng dồn, nên gửi lại cùng event lần thứ ba sẽ tiếp tục tăng thành 9. `scripted_upsert` không tự cung cấp idempotency hoặc exactly-once cho event.

### 10.3. So sánh hai nhánh bằng bảng

| Request | Nếu thiếu document | Nếu document có `event_count = 5` |
|---|---|---|
| `doc: {event_count: 3}` | Lỗi thiếu document | Gán counter = 3 |
| `doc` + `doc_as_upsert: true` | Tạo counter = 3 | Gán counter = 3 |
| `script` tăng 3 + `upsert: {event_count: 0}` | Tạo counter = 0; script không chạy | Script tăng thành 8 |
| `scripted_upsert: true` + script tạo 3/tăng 3 + `upsert: {}` | Tạo counter = 3 | Script tăng thành 8 |

Đây là sự khác nhau cần ghi nhớ khi quyết định thiết kế consumer đồng bộ sự kiện.

## 11. Đối phó ghi đồng thời: optimistic concurrency

### 11.1. Vì sao có version conflict?

Giả sử hai worker đọc cùng document có `event_count = 5`:

```text
Thời điểm       Worker A                   Worker B
------------------------------------------------------------
T0              đọc counter=5             đọc counter=5
T1              muốn +1                    muốn +1
T2              ghi phiên bản mới           phát hiện phiên bản cũ
T3              thành công                  409 hoặc retry
```

Update API tránh một vòng GET/PUT từ client, nhưng bản thân nó vẫn có thể gặp tranh chấp phiên bản khi nhiều thao tác cập nhật cùng một document.

### 11.2. `retry_on_conflict`

Ví dụ:

```http
POST /orders-update-lab/_update/order-1001?retry_on_conflict=3
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
```

`retry_on_conflict=3` cho phép Elasticsearch thử lại khi xung đột phiên bản, trong giới hạn số lần được chỉ định. Phù hợp với một số cập nhật gia tăng độc lập, nhưng:

- Không bảo đảm mọi request cuối cùng đều thành công; có thể vẫn trả `409` sau khi hết lượt retry.
- Không ngăn **HTTP client gửi lại cùng business event** khi response bị mất.
- Có thể không phù hợp với business rule đòi hỏi kiểm tra trạng thái hoặc thứ tự phiên bản nguồn.

### 11.3. `if_seq_no` và `if_primary_term`

Elasticsearch trả `_seq_no` và `_primary_term` trong metadata document. Client có thể dùng chúng để chỉ cho phép cập nhật khi document **chưa bị thay đổi** kể từ khi đọc.

```http
GET /orders-update-lab/_doc/order-1001
```

Giả sử phản hồi thực tế có `_seq_no = 12` và `_primary_term = 1`. Client có thể gửi:

```http
POST /orders-update-lab/_update/order-1001?if_seq_no=12&if_primary_term=1
{
  "doc": {
    "status": "shipped"
  }
}
```

**Chỉ số 12 và 1 là giả định minh họa**, không phải giá trị cố định cho bài lab. Phải lấy cả hai từ metadata của đúng document/version đang muốn cập nhật.

Nếu một writer khác đã thay đổi document trước đó, Elasticsearch từ chối thay vì ghi đè một cách mù quáng. Đây là optimistic concurrency control (OCC). Ứng dụng cần quyết định đọc lại, merge nghiệp vụ, báo conflict cho người dùng hoặc đưa event vào luồng xử lý khác; không tự động retry vô hạn.

### 11.4. OCC khác idempotency

| Thuộc tính | Câu hỏi nó giải quyết |
|---|---|
| OCC (`if_seq_no`/`if_primary_term`) | Document có thay đổi kể từ phiên bản mình biết không? |
| `retry_on_conflict` | Có thể thử lại một update khi tranh chấp nội bộ xảy ra không? |
| `_id` ổn định | Nhiều lần tạo/index cùng thực thể có nhắm tới một document không? |
| Idempotency key hoặc event ID | Cùng một **sự kiện nghiệp vụ** đã được áp dụng trước đây chưa? |
| Source sequence/version | Sự kiện mới hay cũ so với trạng thái nguồn hiện tại? |

Với counter, một script cộng 1 là **đúng mỗi lần thực thi thành công**, nhưng không có nghĩa event được áp dụng đúng một lần trên toàn pipeline. Nếu yêu cầu exactly-once theo sự kiện, phải thiết kế lưu dấu event ID/sequence hoặc cơ chế transactional outbox và xử lý trùng ở tầng thích hợp.

## 12. Bulk Update cho nhiều document

Khi phải đồng bộ nhiều document, nên cân nhắc `_bulk` thay vì gửi từng request HTTP. Bulk hỗ trợ hành động `update` với `doc`, `doc_as_upsert` và script.

Ví dụ:

```http
POST /orders-update-lab/_bulk?refresh=wait_for
{"update":{"_id":"order-1001","retry_on_conflict":2}}
{"doc":{"status":"packed"}}
{"update":{"_id":"order-1005"}}
{"doc":{"order_id":"order-1005","status":"new","event_count":0},"doc_as_upsert":true}
{"update":{"_id":"order-2001"}}
{"script":{"source":"ctx._source.event_count += params.delta","params":{"delta":1}}}
```

Bulk body dùng **NDJSON**:

- Mỗi action metadata nằm trên một dòng.
- Action `update` có thêm dòng body chứa `doc`/`script` và các option.
- Dòng cuối request phải kết thúc bằng newline theo yêu cầu định dạng.
- `Content-Type` của HTTP client nên là `application/x-ndjson`.

Mỗi item có thể thành công hoặc thất bại độc lập. **Bulk không phải transaction tất cả-hoặc-không**. Phải kiểm tra cờ `errors` và từng `items[].update.status/error`, không chỉ HTTP status của cả batch.

Đối với `409` trong Bulk, chiến lược retry phải cân nhắc tính idempotent của từng action. Với script tăng counter, retry lại *một item đã thành công nhưng phản hồi bị mất* có thể tăng lần thứ hai.

## 13. Routing, alias, refresh và các giới hạn vận hành

### 13.1. Custom routing phải nhất quán

Nếu document ban đầu được ghi bằng `routing=tenant-a`, Update API theo ID phải dùng đúng routing:

```http
POST /orders-update-lab/_update/order-1001?routing=tenant-a
{
  "doc": {
    "status": "paid"
  }
}
```

Đây là **ví dụ cú pháp**, không nên chạy nối tiếp lab hiện tại vì document `order-1001` được tạo **không có custom routing**. Gửi routing khác có thể tìm sai shard, dẫn đến không tìm thấy document hoặc hành vi không mong muốn. Trong mô hình nhiều tenant, routing là cơ chế chọn shard, **không phải** cơ chế xác thực hoặc phân quyền.

### 13.2. Alias dành cho ghi

Ở production, ứng dụng nên ưu tiên tên alias logic trỏ đến index đang nhận ghi. Khi alias trỏ nhiều index, phải xác định được write index thích hợp. Với hệ thống yêu cầu client **chỉ ghi qua alias**, tham số `require_alias=true` có thể dùng để từ chối request trỏ thẳng vào concrete index.

```http
POST /orders-write/_update/order-1001?require_alias=true
{
  "doc": {
    "status": "paid"
  }
}
```

Lệnh giả định alias `orders-write` **đã được cấu hình**, không phải đối tượng có sẵn của lab. Alias đổi đích không tự đồng bộ data khi reindex/migrate.

### 13.3. Refresh không phải tính bền vững hay giao dịch

Update API có tham số `refresh`:

| Giá trị | Ý nghĩa |
|---|---|
| `false` | Không yêu cầu refresh đặc biệt; dựa vào lịch refresh của index. |
| `wait_for` | Đợi refresh phù hợp để search có thể thấy cập nhật khi request hoàn tất. |
| `true` | Yêu cầu refresh shard liên quan ngay, có thể tăng chi phí nếu dùng liên tục. |

`GET /index/_doc/id` có thể phản ánh dữ liệu mới trước khi `_search` thấy nó. Trạng thái `created`/`updated` trong response không có nghĩa ngay lập tức mọi truy vấn search ở tất cả hệ liên quan đều nhìn thấy thay đổi.

### 13.4. Yêu cầu quyền và kiểm soát dữ liệu

Update API đòi hỏi quyền ghi phù hợp trên index/alias. Nhưng quyền ở Elasticsearch không tự kiểm tra trạng thái nghiệp vụ, ví dụ:

- Người dùng có được phép chuyển đơn từ `cancelled` về `paid`?
- Tenant A có được phép sửa ID thuộc tenant B?
- Consumer có được phép đặt `total_vnd` âm?
- Một sự kiện cũ có được phép ghi đè trạng thái mới?

Các quy tắc này phải được kiểm tra trong service hoặc script có kiểm soát, kết hợp authorization và quyền Elasticsearch tối thiểu. Không cho người dùng cuối truyền Painless source bất kỳ vào cluster.

## 14. Tích hợp trong Java API Client

Ứng dụng Java nên dùng API typed thay vì ghép HTTP URL và JSON thủ công. Ví dụ sau minh họa partial update và `doc_as_upsert` với Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import java.io.IOException;
import java.util.Map;

public class OrderSearchIndexWriter {
    private final ElasticsearchClient client;
    private static final String INDEX = "orders-update-lab";

    public OrderSearchIndexWriter(ElasticsearchClient client) {
        this.client = client;
    }

    public void markPaid(String orderId) throws IOException {
        Map<String, Object> patch = Map.of("status", "paid");
        UpdateResponse<Map> result = client.update(u -> u
                .index(INDEX)
                .id(orderId)
                .doc(patch)
                .refresh(Refresh.WaitFor),
            Map.class);
        System.out.println(result.result());
    }

    public void createOrMerge(String orderId) throws IOException {
        Map<String, Object> doc = Map.of(
            "order_id", orderId,
            "status", "new",
            "event_count", 0
        );
        client.update(u -> u
                .index(INDEX)
                .id(orderId)
                .doc(doc)
                .docAsUpsert(true),
            Map.class);
    }
}
```

Ví dụ sử dụng `Map` để đơn giản hóa phần partial source; với code production nên có DTO xác định schema, validate trạng thái, version nguồn và các field bắt buộc. Đừng để `createOrMerge` từ một event cũ đưa trạng thái `new` đè lên một đơn đã thanh toán.

Để chạy scripted upsert bằng Java API Client, có thể xây `Script` với `source` và `params` rồi đặt `scriptedUpsert(true)` cùng `upsert` theo API của phiên bản client đang dùng. Đối với logic phức tạp, lưu script hoặc cấu trúc request trong một service có unit/integration tests; không xây chuỗi script từ input người dùng.

### Với Spring Data Elasticsearch

Spring Data Elasticsearch có repository và `ElasticsearchOperations` phục vụ đọc/ghi. Nếu nghiệp vụ chỉ cập nhật một số field theo ID, cần bảo đảm API sử dụng **partial update**, không vô tình gọi `save(entity)` với entity chỉ được điền vài field rồi thay toàn bộ source.

Một hướng thiết kế:

1. API service kiểm tra người gọi, tenant và chuyển trạng thái hợp lệ.
2. Repository tìm dữ liệu nguồn khi cần nghiệp vụ hoặc nhận event đã có version.
3. Writer gửi Update API bằng Elasticsearch Java API Client, hoặc API update tương ứng của phiên bản Spring Data.
4. Xử lý `404`, `409`, `noop` và kết quả update.
5. Log/metric trường hợp retry, stale event và độ trễ đồng bộ.

Không có một annotation JPA `@Transactional` nào tự biến cập nhật database quan hệ và Elasticsearch thành **một transaction phân tán**. Nếu Elasticsearch là search projection từ database, cân nhắc transactional outbox, event version và cơ chế đối soát để duy trì tính nhất quán cuối cùng.

## 15. Khi nào nên chọn cách nào?

| Tình huống | Lựa chọn ưu tiên | Lý do |
|---|---|---|
| Đổi trạng thái của document chắc chắn tồn tại | `doc` | Đơn giản; thiếu document trả lỗi thay vì tự tạo. |
| Muốn tạo hoặc cập nhật với **cùng dữ liệu** | `doc_as_upsert` | Gọn, nhưng cẩn thận với payload chưa đủ và event cũ. |
| Nhánh tạo và nhánh cập nhật có giá trị **khác nhau** | `doc` + `upsert` | Diễn đạt hai bộ dữ liệu rõ ràng. |
| Tăng bộ đếm, thêm tag, tính toán từ giá trị hiện tại | `script` | Biểu diễn read–modify–write trong shard. |
| Script phải xử lý **cả lần tạo đầu tiên** | `scripted_upsert` | Có nhánh `ctx.op == 'create'` và nhánh update. |
| Thay toàn bộ document từ bản ghi nguồn chuẩn | Index API `PUT /_doc/id` | Thay source đúng ý định, không phải merge. |
| Cập nhật hàng nghìn document theo ID | Bulk Update | Giảm HTTP overhead; vẫn phải xử lý lỗi từng item. |
| Sửa tập document theo điều kiện truy vấn | `_update_by_query` | Không thay cho một update theo ID; có cơ chế xử lý xung đột và tải riêng. |

Trước khi chọn, hãy hỏi: **Document có chắc đã tồn tại? Việc tạo placeholder có hợp lệ không? Update là gán giá trị hay tăng tương đối? Sự kiện có thể lặp/đến trễ không? Có ingest pipeline hoặc routing không?**

## 16. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `404 document_missing_exception` | Chỉ gửi `doc` hoặc `script` nhưng document chưa tồn tại | Kiểm tra ID/routing; chỉ bật upsert khi nghiệp vụ cho phép tạo. |
| `409 version_conflict_engine_exception` | Nhiều writer ghi cùng document hoặc OCC token đã cũ | Đọc lại và hòa giải nghiệp vụ, thử retry có giới hạn khi phù hợp. |
| Script `NullPointerException` hoặc lỗi kiểu | Field không có, null hoặc kiểu không phù hợp | Khởi tạo field, validate mapping và dùng điều kiện null. |
| Patch không đổi trạng thái | Có `script` nên `doc` bị bỏ qua | Chuyển mọi thay đổi vào script hoặc tách operation. |
| Counter tăng gấp đôi sau retry | Client/event xử lý lặp, script tăng không idempotent | Dùng event ID/version và chống trùng ở tầng thích hợp. |
| `doc_as_upsert` không chạy pipeline | Đây là giới hạn đã được tài liệu API nêu | Tách đường tạo/index và kiểm thử ingest workflow khác. |
| Field ngoài mapping bị từ chối | `dynamic: strict` hoặc field type không hợp lệ | Sửa payload hoặc cập nhật mapping có chủ đích. |
| Update thành công nhưng search chưa thấy | Chưa refresh, hoặc index khác/alias khác | Kiểm tra `GET`, `_search`, refresh policy và alias. |
| GET theo ID không thấy khi search thấy | Custom routing không nhất quán | Dùng đúng routing từ lần ghi. |
| Đặt `doc_as_upsert:true` nhưng đã có document dữ liệu mới hơn | Event gửi đến trễ ghi đè giá trị mới | Bảo vệ bằng version nguồn/OCC/điều kiện script. |
| Update rất chậm trên document lớn | Mỗi lần update cần xử lý/lập chỉ mục lại document | Xem lại kích thước source, tần suất update và mô hình dữ liệu. |

### Checklist triển khai

1. Có bản phân biệt rõ **Index API** và **Update API** cho từng luồng dữ liệu.
2. Trường nào được phép cập nhật đã được whitelist và validate.
3. Chính sách khi document chưa tồn tại được ghi rõ: lỗi, tạo mặc định, tạo từ `doc` hay chạy script.
4. Có xử lý event đến trễ, retry HTTP và dữ liệu trùng; không dựa vào `_id` hoặc `retry_on_conflict` làm bảo đảm exactly-once.
5. Script Painless dùng `params` và được kiểm soát phiên bản, kiểm tra null/type.
6. Index mapping, `_source`, alias và routing phù hợp với thao tác.
7. `doc_as_upsert` không phụ thuộc ingest pipeline không được hỗ trợ.
8. Ghi log `result`, phân biệt `created`/`updated`/`noop`; theo dõi `404`/`409` và Bulk item failures.
9. Có đánh giá hiệu năng với document lớn và tần suất update cao.
10. Quyền Elasticsearch đủ dùng, không cấp client tự do sửa script hoặc index ngoài phạm vi.

## 17. Bài tập thực hành

### Bài 1 — Dự đoán `_source`

Document ban đầu:

```json
{
  "status": "new",
  "tags": ["web", "campaign"],
  "shipping": {
    "city": "Ha Noi",
    "priority": false
  }
}
```

Chạy `doc` chỉ chứa `status:"paid"`, `tags:["vip"]`, `shipping:{"city":"Da Nang"}`. Dự đoán trường nào được giữ, trường nào bị thay và vì sao array khác object.

### Bài 2 — Chọn cơ chế upsert

Một event `order_paid` tới trước `order_created`:

1. Nếu gửi `doc: {"status":"paid"}`, chuyện gì xảy ra?
2. Nếu dùng `doc_as_upsert:true`, document mới có đủ dữ liệu nghiệp vụ không?
3. Nếu dùng `doc` + `upsert` với `status=new` ở nhánh khởi tạo, request đầu tiên có thực sự ghi nhận sự kiện paid không?
4. Nên lưu event đợi, tải lại trạng thái nguồn hay thiết kế scripted upsert có version thế nào để bảo toàn nghiệp vụ?

### Bài 3 — Counter và xử lý trùng

Gửi hai lần cùng một scripted upsert với `increment=3`. Tại sao tổng có thể thành 6? Đề xuất một cách gắn event ID/source sequence để phát hiện event đã được áp dụng mà không phải lưu một mảng event ID tăng vô hạn trong document.

### Bài 4 — Tranh chấp hai writer

Hai worker cùng cập nhật `status` từ `paid` sang hai trạng thái khác nhau. Hãy so sánh hệ quả khi dùng `retry_on_conflict` với khi dùng cặp `if_seq_no`/`if_primary_term` và một state machine nghiệp vụ.

### Câu hỏi tự kiểm tra

1. Vì sao partial update vẫn dẫn đến reindex document trong Lucene?
2. `doc_as_upsert` khác `doc` + `upsert` ở điểm nào?
3. Vì sao `scripted_upsert:true` cần phân biệt `ctx.op == 'create'`?
4. Vì sao có cả `doc` và `script` thì chỉ một nhánh được áp dụng?
5. `detect_noop` có bảo đảm event chỉ xử lý đúng một lần không?
6. Khi nào nên dùng `retry_on_conflict` và khi nào cần OCC từ `_seq_no`/`_primary_term`?
7. Vì sao update với array không giống việc thêm một phần tử vào collection?
8. Tại sao `refresh=wait_for` không phải transaction hoặc commit của database nguồn?
9. Vì sao nên đọc từng item response của Bulk Update dù HTTP status báo thành công?
10. Điều gì cần kiểm tra trước khi bật `doc_as_upsert` trong hệ thống dùng ingest pipeline?

## 18. Tài liệu tham khảo chính thức

- [Update a document — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document): ví dụ partial update, `doc_as_upsert`, scripted upsert, `noop` và scripts.
- [Update API — Elasticsearch REST API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update): tham số `retry_on_conflict`, `if_seq_no`/`if_primary_term`, `refresh`, `routing` và giới hạn ingest pipeline.
- [Painless update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): biến `ctx` và các thao tác cập nhật document.
- [Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk): Bulk Update, NDJSON và kết quả từng item.
- [Update by query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query): cập nhật theo tập document thỏa query, khác cập nhật theo ID.
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): bảo vệ cập nhật bằng sequence number và primary term.

**Ghi nhớ:** `doc` phù hợp để sửa một phần document có sẵn; `doc_as_upsert` dùng cùng payload để tạo mới hoặc merge; `scripted_upsert` chạy logic Painless trong **cả nhánh tạo và nhánh cập nhật**. Hãy chọn theo ngữ nghĩa nghiệp vụ, không chỉ vì cú pháp ngắn. Dù dùng cách nào, Elasticsearch vẫn phải lập chỉ mục phiên bản document mới; tính nhất quán cuối cùng, thứ tự event, retry, phân quyền và các ranh giới giao dịch với cơ sở dữ liệu nguồn vẫn do hệ thống ứng dụng thiết kế.
