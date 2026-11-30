# Thay thế toàn bộ tài liệu và xử lý trường bị loại bỏ trong Elasticsearch

## 1. Mục tiêu bài học và phạm vi

Bài thuộc chương **Thao tác document** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Trong hệ thống tìm kiếm sản phẩm, log, tài liệu hoặc dữ liệu phân tích, ứng dụng Java/Spring Boot thường đồng bộ các bản ghi từ nguồn dữ liệu có thẩm quyền vào Elasticsearch để hỗ trợ mapping, analyzer, Query DSL, relevance scoring, aggregation và vector search. Khi schema hoặc nội dung nguồn thay đổi, yêu cầu phổ biến là **xóa một trường khỏi document**, chẳng hạn không còn lưu `legacy_price`, `old_category` hoặc thuộc tính cá nhân không cần thiết.

Điểm dễ mắc lỗi: **không gửi một trường trong request chưa đủ để kết luận trường đó sẽ bị xóa**. Kết quả phụ thuộc bạn gọi **Index API** để thay thế document hay **Update API** để hợp nhất một phần, và còn phụ thuộc chính sách refresh, mapping, script, nguồn dữ liệu và xử lý đồng thời.

Sau bài học, bạn có thể:

- Phân biệt rõ **whole-document replacement** với **partial update**, scripted update và delete document.
- Dự đoán trạng thái `_source`, trường được lập chỉ mục và khả năng tìm kiếm khi **bỏ**, **đặt `null`**, hoặc **xóa** field.
- Sử dụng `PUT /{index}/_doc/{id}` để thay thế toàn bộ nội dung document theo ID.
- Sử dụng `POST /{index}/_update/{id}` với `doc` hoặc Painless `script`, biết khi nào trường cũ vẫn tồn tại.
- Phân tích ảnh hưởng tới object lồng nhau, `nested`, mảng, mapping, search, aggregation và vector field.
- Dùng optimistic concurrency control (`_seq_no`, `_primary_term`) để tránh **lost update** khi nhiều nguồn ghi cùng một document.
- Thiết kế đồng bộ từ PostgreSQL hoặc nguồn sự kiện sang Elasticsearch, thực hiện thay đổi schema và kiểm chứng kết quả bằng REST API.
- Tích hợp với Elasticsearch Java API Client/Spring Data Elasticsearch và kiểm thử tình huống thiếu trường, race condition, retry, Bulk API.

> **Quy tắc cốt lõi:** Index API với cùng `_id` lập chỉ mục **toàn bộ nội dung mới**, thay thế phiên bản document trước. Update API với `doc` là **hợp nhất một phần**; trường cũ bị thiếu trong `doc` **thường được giữ nguyên**. Muốn loại bỏ field bằng Update API, phải có thao tác xóa rõ ràng, thường là Painless script.

Trong bài, **document** là một thực thể logic trong Elasticsearch có `_id` và nội dung `_source` (nếu được bật/lưu). **Field** là thuộc tính trong document. “Trường bị loại bỏ” ở đây trước hết có nghĩa là **field không còn nằm trong nội dung logic của document mới**, không đồng nghĩa xóa định nghĩa field khỏi mapping hoặc xóa ngay mọi byte vật lý trong phân đoạn Lucene.

## 2. Bốn thao tác dễ bị nhầm lẫn

| Nhu cầu | REST API thường dùng | Tác động lên field không gửi | Ghi chú |
|---|---|---|---|
| Tạo hoặc thay thế toàn bộ document theo ID | `PUT /products-v1/_doc/P001` | **Bị loại khỏi document mới** | Body là toàn bộ document mong muốn |
| Cập nhật một số trường | `POST /products-v1/_update/P001` với `doc` | **Được giữ lại** nếu không bị sửa bởi logic update | Có thể hợp nhất object; mảng cần kiểm tra riêng |
| Xóa một hoặc nhiều field | `POST /products-v1/_update/P001` với `script` | Field đích bị xóa theo script | Cần bảo vệ field không tồn tại, quyền và xử lý đồng thời |
| Xóa toàn bộ document | `DELETE /products-v1/_doc/P001` | Document logic bị xóa | Khác với việc chỉ xóa một field |

Một trường hợp khác là `_update_by_query`: thao tác cập nhật nhiều document được chọn bởi Query DSL, thường dùng script. Nó không tương đương gửi một body toàn phần để thay thế hàng loạt, và cần kiểm soát số lượng document, xung đột, tài nguyên, retry và tốc độ xử lý.

### 2.1. Mô hình hóa trạng thái trước và sau

Giả sử document ban đầu:

```json
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "đen",
    "warranty_months": 12
  }
}
```

Ứng dụng muốn trạng thái mới:

```json
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth Pro",
  "price_minor": 1690000,
  "stock": 10,
  "details": {
    "warranty_months": 24
  }
}
```

Tức là cập nhật tên, giá, bảo hành, đồng thời **loại bỏ hẳn** `legacy_label` và `details.color`. Có hai hướng kỹ thuật:

1. **Thay thế toàn bộ** document bằng body đích, bảo đảm tất cả field cần giữ có mặt.
2. **Update có script** để đổi các field và xóa field không còn hợp lệ.

Nếu chỉ gửi `{"doc":{"name":"Tai nghe Bluetooth Pro","details":{"warranty_months":24}}}` thì **không thể mặc định kết quả giống body đích**: các field bị bỏ khỏi partial `doc` vẫn có thể còn trong document; đặc biệt `legacy_label` và `details.color` sẽ không tự biến mất.

## 3. Chuẩn bị index và dữ liệu thực hành

Các ví dụ trong bài sử dụng cú pháp của **Kibana Dev Tools Console**. Với cURL hoặc Java HTTP client, cần dùng JSON body, header phù hợp và URL thực tế. Chỉ chạy request tạo/xóa/chỉnh sửa trong cluster học tập hoặc index thử nghiệm, không dùng trực tiếp trên dữ liệu sản xuất.

### 3.1. Tạo index với mapping tường minh

```http
PUT /products-replacement-lab-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "price_minor": { "type": "long" },
      "stock": { "type": "integer" },
      "legacy_label": { "type": "keyword" },
      "details": {
        "properties": {
          "color": { "type": "keyword" },
          "warranty_months": { "type": "integer" }
        }
      },
      "updated_at": { "type": "date" }
    }
  }
}
```

Chọn `number_of_replicas=0` để ví dụ chạy được trên một data node, không phải khuyến nghị production. Với production, replica, refresh, index lifecycle, bảo mật và snapshot phải được thiết kế theo yêu cầu chịu lỗi và tài nguyên. Mapping `dynamic: "strict"` sẽ phát hiện field ngoài schema; **nó không bắt buộc mọi field được khai báo đều phải tồn tại trong mọi document**.

### 3.2. Nạp document ban đầu

```http
PUT /products-replacement-lab-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "đen",
    "warranty_months": 12
  },
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Kiểm tra:

```http
GET /products-replacement-lab-v1/_doc/P001
```

Response minh họa rút gọn:

```json
{
  "_index": "products-replacement-lab-v1",
  "_id": "P001",
  "_version": 1,
  "found": true,
  "_source": {
    "product_id": "P001",
    "name": "Tai nghe Bluetooth",
    "price_minor": 1590000,
    "stock": 10,
    "legacy_label": "old",
    "details": {
      "color": "đen",
      "warranty_months": 12
    },
    "updated_at": "2026-11-29T09:00:00Z"
  }
}
```

`_version`, `_seq_no` và `_primary_term` thật phụ thuộc trạng thái index. Mã `201 Created` thường xuất hiện khi document mới được tạo; ghi lại cùng ID có thể nhận `200 OK` cùng `result: "updated"`.

## 4. Thay thế **toàn bộ** bằng Index API

### 4.1. Index API với ID đã có là replace

Gửi nội dung toàn phần mong muốn, cố ý **không có** `legacy_label` và `details.color`:

```http
PUT /products-replacement-lab-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth Pro",
  "price_minor": 1690000,
  "stock": 10,
  "details": {
    "warranty_months": 24
  },
  "updated_at": "2026-11-29T10:00:00Z"
}
```

Đây là một lần **lập chỉ mục lại nội dung hoàn chỉnh theo cùng ID**. Elasticsearch tạo một phiên bản logic mới của document theo request, còn nội dung cũ được thay thế. Những field không xuất hiện trong body mới sẽ **không còn trong `_source` mới**, miễn là không có pipeline hoặc cơ chế biến đổi khác chủ động bổ sung chúng.

Đọc lại:

```http
GET /products-replacement-lab-v1/_doc/P001
```

Kết quả dự kiến trong `_source`:

```json
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth Pro",
  "price_minor": 1690000,
  "stock": 10,
  "details": {
    "warranty_months": 24
  },
  "updated_at": "2026-11-29T10:00:00Z"
}
```

**Đảm bảo quan trọng:** tất cả field cần giữ, như `stock`, `product_id` và `price_minor`, phải được đưa vào body mới. Nếu ứng dụng chỉ gửi hai field, Index API **không bảo tồn phần còn lại cho bạn**.

### 4.2. Vì sao cách này có thể làm mất dữ liệu?

Giả sử ứng dụng quản lý thông tin mô tả sản phẩm nhưng không sở hữu tồn kho. Một request sai:

```http
PUT /products-replacement-lab-v1/_doc/P001
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth Pro"
}
```

Nếu không có bổ sung dữ liệu từ pipeline, document mới chỉ gồm `product_id` và `name`. Các trường `stock`, `price_minor`, `details` và `updated_at` bị loại bỏ khỏi nội dung logic. Đây có thể là mất dữ liệu ngoài ý muốn từ góc độ read model.

**Bài học:** Chỉ dùng whole-document replacement khi caller có **ảnh chụp đầy đủ, có thẩm quyền** của document và biết rõ field nào phải tồn tại. Với dữ liệu ghép từ nhiều nguồn, hãy xác định chủ sở hữu field, dùng projection tập trung hoặc chiến lược update phù hợp thay vì cho từng service thay thế toàn bộ.

### 4.3. Index API có phải update từng field không?

Không. Một lệnh `PUT /{index}/_doc/{id}` không thực hiện “partial merge” trên các field chỉ vì ID đã tồn tại. Kể cả nếu document có nhiều field text, nested, keyword hoặc vector, **nội dung mới là nguồn để xây dựng lại indexed representation** của document.

Vì vậy, khi gửi lại một document mới:

- Token trong inverted index của `name` được tạo theo analyzer và nội dung mới.
- Giá trị số mới được dùng cho `range`, `sort` và aggregation sau khi refresh phù hợp.
- Những field biến mất khỏi nội dung mới không còn indexed values cho phiên bản document mới.
- Vector field bị bỏ khỏi payload không còn embedding ở document mới; những truy vấn vector cần field đó có thể bỏ qua hoặc xử lý document khác.
- Dữ liệu `nested` và mảng được xây dựng lại từ body mới, không được “giữ hộ” từ phiên bản trước.

Đây là **ngữ nghĩa thay thế document**, không phải thao tác sửa trực tiếp một vị trí trên phân đoạn Lucene. Elasticsearch/Lucene có thể đánh dấu các phiên bản cũ là deleted và dọn byte vật lý về sau qua merge. Sự tồn tại tạm thời của segment cũ **không có nghĩa document cũ vẫn còn hợp lệ trong kết quả search sau khi refresh**.

## 5. Update API với `doc`: **hợp nhất một phần, không xóa field bị bỏ qua**

Giả sử khôi phục trạng thái ban đầu bằng Index API:

```http
PUT /products-replacement-lab-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "đen",
    "warranty_months": 12
  },
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Thực hiện partial update:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "doc": {
    "name": "Tai nghe Bluetooth Pro",
    "details": {
      "warranty_months": 24
    },
    "updated_at": "2026-11-29T10:00:00Z"
  }
}
```

Update API đọc nội dung document hiện tại, hợp nhất phần `doc` rồi lập chỉ mục phiên bản được cập nhật. **Những field không được nhắc đến không tự bị xóa**.

Kết quả logic dự kiến:

```json
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth Pro",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "đen",
    "warranty_months": 24
  },
  "updated_at": "2026-11-29T10:00:00Z"
}
```

Ở ví dụ này, `details` là **object JSON thông thường**; việc hợp nhất một phần vào object có thể giữ các key cũ không được thay đổi. Nhưng **đừng suy từ đây rằng mọi cấu trúc mảng hoặc nested array đều được merge từng phần tử**.

### 5.1. So sánh kết quả thật rõ

| Trường | Document ban đầu | Replace chỉ gửi field mới | Update `doc` bỏ qua field |
|---|---|---|---|
| `name` | “Tai nghe Bluetooth” | Giá trị mới nếu gửi | Giá trị mới nếu gửi |
| `price_minor` | 1.590.000 | **Mất** nếu không gửi | Giữ nguyên nếu không gửi |
| `stock` | 10 | **Mất** nếu không gửi | Giữ nguyên nếu không gửi |
| `legacy_label` | “old” | **Mất** nếu không gửi | **Còn “old”** |
| `details.color` | “đen” | Mất nếu không gửi trong object mới | **Thường còn** khi chỉ merge key khác |
| `details.warranty_months` | 12 | Giá trị mới nếu gửi | Giá trị mới nếu gửi |

Nếu hệ thống đã chuyển sang schema không còn `legacy_label`, một partial update có thể khiến trường cũ vẫn tồn tại qua nhiều lần cập nhật. Điều này ảnh hưởng bảo mật dữ liệu, query/aggregation và chi phí index theo thời gian.

### 5.2. `doc_as_upsert` không thay đổi ý nghĩa delete-field

Khi sử dụng:

```http
POST /products-replacement-lab-v1/_update/P002
{
  "doc": {
    "product_id": "P002",
    "name": "Chuột không dây",
    "price_minor": 490000,
    "stock": 20
  },
  "doc_as_upsert": true
}
```

Nếu `P002` **chưa tồn tại**, phần `doc` có thể được dùng tạo document mới. Nếu đã tồn tại, phần `doc` được dùng cho cập nhật một phần. **`doc_as_upsert` không biến partial update thành replace** đối với document hiện có.

Cần kiểm tra trường bắt buộc khi tạo mới: một partial `doc` thiếu `price_minor` có thể tạo document thiếu giá khi dùng upsert, trừ khi có logic validation ở upstream.

### 5.3. `detect_noop`

Update API có thể nhận diện một số trường hợp partial document không tạo thay đổi nội dung rồi trả `result: "noop"` thay vì lập chỉ mục lại. Điều này giúp tránh công việc không cần thiết, nhưng không giải quyết yêu cầu xóa field: **field không xuất hiện trong `doc` không được xem như lệnh xóa**.

## 6. Ba trạng thái khác nhau: không gửi, `null` và loại bỏ hẳn

Trong JSON, một field có thể:

1. **Vắng mặt**: không có key trong object.
2. **Hiện diện với `null`**: có key nhưng giá trị là JSON `null`.
3. **Hiện diện với giá trị**: ví dụ `0`, `""`, `[]` hoặc `false`.

Những trường hợp này có thể có ngữ nghĩa rất khác nhau đối với cập nhật document.

### 6.1. Trong Index API (full replace)

```http
PUT /products-replacement-lab-v1/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Bàn phím cơ",
  "price_minor": 1290000,
  "stock": 0,
  "legacy_label": null
}
```

Trong document mới:

- `legacy_label` **có key trong `_source`** và giá trị là `null`.
- Với mapping keyword thông thường và không cấu hình `null_value`, trường null thường **không tạo indexed value** để `term`/`exists` khớp.
- `stock: 0` là một số nguyên thực sự; không tương đương null hay field thiếu.
- Những field không gửi, ví dụ `details`, **không có key trong `_source` mới**.

### 6.2. Trong Update API (partial merge)

```http
POST /products-replacement-lab-v1/_update/P003?refresh=wait_for
{
  "doc": {
    "legacy_label": null
  }
}
```

Request này đặt key `legacy_label` thành `null` trong nội dung source theo ngữ nghĩa merge, **không phải thao tác xóa key**. Nếu điều kiện nghiệp vụ yêu cầu payload hoặc `_source` tuyệt đối không chứa field này, chỉ gửi null là không đủ.

### 6.3. `exists` query kiểm tra indexed value, không kiểm tra JSON key đơn thuần

Thực hành:

```http
GET /products-replacement-lab-v1/_search
{
  "query": {
    "exists": {
      "field": "legacy_label"
    }
  }
}
```

Kết quả `exists` có thể khác việc thấy key trong `_source`. Elasticsearch coi giá trị null hoặc mảng rỗng là **không có indexed value** trong nhiều mapping thông thường; chuỗi rỗng `""` có thể vẫn được lập chỉ mục như một giá trị. Một số setting như `null_value`, `ignore_above`, `ignore_malformed`, `index` và `doc_values` còn tác động tới hành vi.

Bởi vậy, muốn xác minh **field đã thực sự bị loại khỏi nội dung JSON**, phải đọc `_source` của document theo ID. Muốn xác minh **không còn tham gia filter/aggregation**, phải đọc truy vấn và những indexed values tương ứng sau refresh.

### 6.4. Khuyến nghị hợp đồng API

Nếu ứng dụng muốn phân biệt “không thay đổi”, “đặt null” và “xóa field”, hãy thiết kế **ba hành động rõ** thay vì cho phép một DTO chung tự suy đoán.

Ví dụ một request nghiệp vụ:

```json
{
  "set": {
    "name": "Tai nghe Bluetooth Pro"
  },
  "remove": [
    "legacy_label",
    "details.color"
  ]
}
```

Đây là **hợp đồng API tự thiết kế ở tầng ứng dụng**, không phải body chuẩn mà Elasticsearch Update API tự hiểu. Backend cần xác thực tên field được phép sửa/xóa, chuyển thành thao tác phù hợp và ngăn người gọi xóa field bắt buộc hay nhạy cảm.

## 7. Xóa field chính xác bằng Painless script

Khi cần giữ phần lớn document cũ nhưng **loại bỏ rõ ràng** một hoặc vài field, dùng Update API với `script`. Elasticsearch chạy script trong ngữ cảnh cập nhật document và lập chỉ mục lại nội dung sau thay đổi.

### 7.1. Xóa field ở top-level

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove(params.field)",
    "params": {
      "field": "legacy_label"
    }
  }
}
```

Điều kiện: `P001` tồn tại, `_source` khả dụng và script được phép thực thi theo cấu hình cluster. Field `legacy_label` bị loại khỏi nội dung logic sau cập nhật. Nếu field không tồn tại, `remove` không làm xuất hiện field mới; có thể tối ưu tránh lập chỉ mục lại không cần thiết.

### 7.2. Bảo vệ khi field không tồn tại

Ví dụ sau dùng `containsKey` để tránh cập nhật lại document không cần thiết khi field không tồn tại. Chuỗi script được viết trên một dòng để request là JSON hợp lệ và có thể đưa trực tiếp vào Dev Tools:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.containsKey(params.field)) { ctx._source.remove(params.field); } else { ctx.op = 'noop'; }",
    "params": { "field": "legacy_label" }
  }
}
```

Ví dụ thứ nhất minh họa dễ đọc, ví dụ thứ hai là JSON chuẩn nên ưu tiên khi sao chép sang Dev Tools.

### 7.3. Xóa key trong object lồng nhau

Giả sử `details` là object JSON thường:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.containsKey('details') && ctx._source.details != null) { ctx._source.details.remove('color'); } else { ctx.op = 'noop'; }"
  }
}
```

Nếu cần xóa cả `details`:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('details')"
  }
}
```

**Lưu ý:** Đây là thay đổi `_source`, không phải xóa trường `details.color` khỏi **mapping index**. Mapping vẫn mô tả field đã từng tồn tại; việc không còn document sử dụng field này là vấn đề khác.

### 7.4. Không cho client gửi script tùy ý

Trong API sản xuất, không để người dùng cuối cung cấp trực tiếp nội dung Painless tùy ý. Backend nên:

- Xác định **danh sách field được phép sửa/xóa** (*allowlist*).
- Lấy quyền người dùng/tenant từ thông tin xác thực, không từ route key tùy ý.
- Đóng gói script thành thao tác có cấu trúc, truyền giá trị qua `params`.
- Có test với field vắng mặt, object null, dữ liệu sai kiểu và tài liệu đã bị xóa.
- Ghi log tối thiểu cần thiết; không log toàn bộ `_source` có dữ liệu nhạy cảm.

## 8. Xử lý mảng và `nested`: không suy ra xóa theo key con

Mảng là nguồn tạo lỗi thường xuyên vì ứng dụng có xu hướng coi một mảng object như tập các bản ghi con có thể merge tự động. Trong Elasticsearch, một document `_source` vẫn là JSON; Update API với `doc` không thực hiện quy tắc nghiệp vụ “đối chiếu phần tử theo `id` rồi merge từng phần tử” nếu bạn chưa tự xây dựng logic đó.

Ví dụ document:

```json
{
  "product_id": "P010",
  "name": "Điện thoại",
  "tags": ["new", "sale"],
  "variants": [
    { "sku": "A", "stock": 5 },
    { "sku": "B", "stock": 9 }
  ]
}
```

Gửi partial update:

```http
POST /products-variants-lab/_update/P010
{
  "doc": {
    "tags": ["new"],
    "variants": [
      { "sku": "A", "stock": 6 }
    ]
  }
}
```

**Giả định:** index `products-variants-lab` đã tồn tại và có document `P010` cùng mapping phù hợp. Request minh họa cho thấy việc gửi một **mảng mới** thường thay thế nội dung mảng ở field đó, chứ không tự giữ phần tử `sku=B`. Đây là hành vi khác với việc merge object theo key.

### 8.1. `nested` không phải một table quan hệ tự động

Nếu mapping khai báo `variants` có kiểu `nested`, mỗi phần tử có thể được lập chỉ mục thành một Lucene document nội bộ liên quan tới document cha để bảo toàn quan hệ trường trong phần tử. **Điều đó không tạo update-by-element-ID mặc định**. Khi document gốc được index/update, các cấu trúc tìm kiếm liên quan có thể được xây dựng lại.

Thay thế toàn bộ document mà bỏ một variant khỏi mảng sẽ làm variant đó không còn trong phiên bản mới. Với partial update chứa một mảng chỉ gồm variant A, nội dung còn lại của variant B không được bảo tồn chỉ vì B trước đây đã tồn tại.

### 8.2. Nếu chỉ muốn xóa một phần tử theo SKU

Có hai hướng phổ biến:

1. **Đọc đầy đủ document**, xử lý mảng ở ứng dụng, rồi thay thế document bằng whole-document Index API có kiểm soát concurrency.
2. Dùng **Painless script** trên `ctx._source.variants`, tìm phần tử theo `sku` rồi xóa/cập nhật với kiểm tra tồn tại, sau đó xác minh kết quả.

Pseudo-code nghiệp vụ:

```text
read current variants
validate caller owns product
filter variants where sku != "B"
write updated full document with optimistic concurrency
```

Nếu hệ thống thường xuyên thay đổi từng variant với tần suất cao và nhiều người ghi đồng thời, cân nhắc **model tách variant thành document riêng**, song phải đánh giá truy vấn, aggregation, tính nhất quán giữa product/variant và chi phí phân tán shard.

## 9. Lược đồ ánh xạ khác với dữ liệu document hiện tại

Một hiểu lầm phổ biến: “Đã xóa field khỏi mọi document thì `GET /_mapping` cũng không còn field đó”.

**Không đúng.** Mapping mô tả cách các field được lập chỉ mục khi tồn tại. Khi whole-document replacement xóa `legacy_label` khỏi document `P001`:

- `GET /products-replacement-lab-v1/_doc/P001` có thể không còn key `legacy_label`.
- `exists` query trên document mới không còn thấy indexed value tương ứng sau refresh phù hợp.
- `GET /products-replacement-lab-v1/_mapping` **vẫn có thể chứa** định nghĩa `legacy_label` kiểu `keyword`.
- Những document khác chưa được cập nhật có thể vẫn chứa `legacy_label` và tiếp tục được tìm kiếm theo field đó.
- Cluster không tự loại một field ra khỏi mapping chỉ vì đã không còn document mới sử dụng field đó.

Nếu muốn **loại bỏ định nghĩa field khỏi mapping của index**, cách thường dùng là **tạo index mới với mapping mới**, rồi reindex/nạp lại document đã loại bỏ field. Không thể tùy ý xóa field hiện có khỏi mapping của index đang hoạt động bằng thao tác delete-field.

### 9.1. Kiểm tra trên ba lớp

| Lớp cần kiểm tra | Cách quan sát | Điều nó chứng minh |
|---|---|---|
| `_source` document | `GET /{index}/_doc/{id}` | Nội dung logic của document hiện tại |
| Indexed value | Query `exists`, `term`/`range`, sort, aggregation, `fields` | Có còn tham gia chức năng tìm kiếm/thống kê không |
| Mapping | `GET /{index}/_mapping` | Schema của index còn khai báo field hay không |

Không dùng một kiểm tra đơn lẻ để suy ra cả ba. Ngoài ra, `_source` **source filtering** tại GET/search có thể ẩn field trong response mà **không hề xóa field khỏi document**. Ví dụ `_source_excludes=legacy_label` chỉ giới hạn dữ liệu trả về, không phải thao tác mutate.

### 9.2. Khi trường bị loại bỏ là dữ liệu nhạy cảm

Whole-document replacement hoặc script remove làm field không còn trong document logic mới, nhưng không bảo đảm **xóa ngay mọi bản sao vật lý** hoặc mọi nơi dữ liệu từng xuất hiện. Dữ liệu có thể còn ở segment chưa merge, replica trong quá trình xử lý, snapshot cũ, backup, log, cache, nguồn đồng bộ hoặc hệ thống downstream.

Với yêu cầu pháp lý/riêng tư về xóa dữ liệu, cần một **quy trình data deletion** bao quát các hệ thống liên quan, retention, snapshot, log và các bảo đảm thực tế của hạ tầng. Không khẳng định thao tác `ctx._source.remove` tương đương xóa vật lý có thể kiểm chứng ngay lập tức ở mọi nơi.

## 10. Tính hiển thị trong tìm kiếm: refresh và consistency

Elasticsearch là hệ thống tìm kiếm **near real-time**. Sau khi Index/Update API ghi thành công, một lệnh GET theo ID (mặc định realtime trong những tình huống thông thường) có thể thấy phiên bản mới, trong khi `_search` chưa phản ánh thay đổi cho tới refresh.

Ví dụ xóa `legacy_label` bằng replacement hoặc script, rồi query ngay:

```http
GET /products-replacement-lab-v1/_search
{
  "query": {
    "term": {
      "legacy_label": "old"
    }
  }
}
```

Nếu refresh chưa diễn ra, kết quả search có thể tạm thời phản ánh **phiên bản cũ** của document. Khi hoàn tất một refresh phù hợp, phiên bản mới mới trở nên thấy được theo hành vi search.

Các tham số thường dùng trên API ghi có hỗ trợ:

| Tham số | Ý nghĩa | Chi phí |
|---|---|---|
| Mặc định | Trả về sau khi thao tác ghi theo hợp đồng endpoint | Không bắt search reader mới phải mở ngay |
| `refresh=true` | Yêu cầu refresh ngay trên shard liên quan | Có thể tăng số segment nhỏ, overhead và latency |
| `refresh=wait_for` | Chờ refresh để thay đổi được nhìn thấy bởi search | Có thể tăng thời gian chờ; phụ thuộc lịch refresh |
| `POST /{index}/_refresh` | Chủ động yêu cầu refresh index | Không nên gọi sau mỗi document trong luồng ingest lớn |

Với môi trường thực, ưu tiên thiết kế **SLO độ tươi tìm kiếm** thay vì thêm `refresh=true` vào mọi request. `refresh=wait_for` hữu ích trong test hoặc thao tác “lưu rồi tìm” có yêu cầu rõ, nhưng **không tạo transaction giữa Elasticsearch và PostgreSQL**.

### 10.1. Xóa field và Search API khác với Delete API

Nếu document còn tồn tại nhưng không còn `legacy_label`, lệnh:

```http
GET /products-replacement-lab-v1/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "product_id": "P001" } },
        { "exists": { "field": "legacy_label" } }
      ]
    }
  }
}
```

có thể không có hit cho `P001` sau refresh. Điều đó **không có nghĩa document P001 đã bị xóa**. GET theo ID vẫn có thể trả `found: true`. Xóa toàn bộ document bằng `DELETE /_doc/P001` mới là thao tác có mục tiêu khác.

## 11. Optimistic concurrency control: tránh lost update

### 11.1. Kịch bản ghi đè do hai ứng dụng cùng sửa

Giả sử hai service cùng đọc phiên bản document:

```text
T0: Search Service đọc P001 (stock=10, name="Tai nghe")
T1: Inventory Service đổi stock=9
T2: Search Service gửi toàn bộ body đã đọc lúc T0 với name mới và stock=10
T3: Document kết quả có thể stock=10 -> mất cập nhật tồn kho
```

Lỗi này gọi là **lost update**. Whole-document replacement dễ tạo lỗi nếu caller không sở hữu toàn bộ field hoặc dùng snapshot cũ.

### 11.2. Dùng `_seq_no` và `_primary_term`

Đọc document cùng metadata:

```http
GET /products-replacement-lab-v1/_doc/P001
```

Response có thể chứa:

```json
{
  "_index": "products-replacement-lab-v1",
  "_id": "P001",
  "_seq_no": 8,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "product_id": "P001",
    "name": "Tai nghe Bluetooth",
    "price_minor": 1590000,
    "stock": 10
  }
}
```

Các số `8` và `1` chỉ minh họa. Khi thực hiện replace có điều kiện, dùng **giá trị thực đọc được**:

```http
PUT /products-replacement-lab-v1/_doc/P001?if_seq_no=8&if_primary_term=1
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth Pro",
  "price_minor": 1690000,
  "stock": 10
}
```

Nếu document đã bị cập nhật sau lần đọc, Elasticsearch có thể trả **HTTP 409 Conflict**, thường với `version_conflict_engine_exception`. Caller phải đọc lại trạng thái mới và hòa giải thay đổi trước khi ghi tiếp, thay vì lặp mù quáng cùng một body cũ.

**Không copy các giá trị `8`/`1` trong ví dụ vào production**. `_seq_no` và `_primary_term` thuộc trạng thái thật của document và primary shard tại thời điểm đọc.

### 11.3. Partial Update API có tránh mọi xung đột không?

Update API thường thực hiện chuỗi **get → script/merge → index** ở phía Elasticsearch, với cơ chế phát hiện xung đột. Điều này giảm nhu cầu cho client tự GET rồi PUT cho các thao tác nhỏ, nhưng **không tạo transaction ACID xuyên nhiều document** và không giải quyết mọi nghiệp vụ cạnh tranh.

- Nếu thay field `stock` bằng giá trị tính từ snapshot cũ, dù dùng Update API, giá trị đó vẫn có thể không đúng.
- Với phép tăng/giảm theo logic, có thể dùng script thao tác trên trạng thái hiện tại và kiểm tra điều kiện nghiệp vụ.
- `retry_on_conflict` có thể hữu ích cho một số dạng Update API, nhưng không nên bật bừa khi script có tác dụng phụ hoặc thứ tự sự kiện mang ý nghĩa.
- Khi nhận `409`, cần quyết định retry, bù trừ hoặc báo lỗi theo tính chất nghiệp vụ.

Ví dụ điều chỉnh tồn kho dựa trên giá trị hiện tại (trong lab đã khai báo `stock: integer`):

```http
POST /products-replacement-lab-v1/_update/P001?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.stock += params.delta",
    "params": {
      "delta": -1
    }
  }
}
```

**Đây chỉ là ví dụ cú pháp** trên field `stock` đã có. Hệ thống bán hàng thực tế phải kiểm tra tồn kho không âm, quyền cập nhật, thứ tự sự kiện và nghiệp vụ chống bán quá số lượng trước khi thay đổi. Ngoài ra, retry sau **network timeout không rõ kết quả** có thể trừ tồn kho hai lần; thao tác tăng/giảm không tự idempotent.

### 11.4. Dùng ID ổn định và thứ tự sự kiện khi đồng bộ

Trong pipeline từ PostgreSQL tới Elasticsearch:

```mermaid
flowchart LR
    API["Ứng dụng Spring Boot"] --> DB[("PostgreSQL: source of truth")]
    DB --> OUT["Transactional outbox / CDC"]
    OUT --> WORK["Indexer: projection + version"]
    WORK --> ES[("Elasticsearch search index")]
    API -->|Query DSL| ES
```

Hãy chuẩn hóa:

1. `_id` ổn định theo khóa nghiệp vụ.
2. Event có phiên bản hoặc sequence phù hợp để xử lý **out-of-order delivery**.
3. Cập nhật được thiết kế **idempotent** khi retry.
4. Tên field và schema version được quản lý từ một nơi.
5. Khi nguồn loại field khỏi dữ liệu, indexer có quy tắc **xóa field khỏi search document**, không chỉ bỏ field trong partial update.

Với entity cập nhật thường xuyên, việc gửi **toàn bộ projection mới nhất** có thể đơn giản và an toàn hơn việc chắp vá hàng chục partial update, miễn là có cơ chế chống ghi đè bởi bản cũ và đủ dữ liệu có thẩm quyền.

## 12. Bulk API: `index` khác `update`

Bulk API xử lý nhiều action trong một request NDJSON. Những action có ngữ nghĩa khác nhau:

| Bulk action | Tác động |
|---|---|
| `index` | Index document mới hoặc thay thế toàn bộ nội dung của document cùng ID |
| `create` | Chỉ tạo nếu document với định danh tương ứng chưa tồn tại |
| `update` | Partial update hoặc script/upsert tùy body |
| `delete` | Xóa toàn bộ document |

Ví dụ batch gồm replace và partial update:

```http
POST /_bulk
{ "index": { "_index": "products-replacement-lab-v1", "_id": "P004" } }
{ "product_id": "P004", "name": "Loa Bluetooth", "price_minor": 590000, "stock": 2 }
{ "update": { "_index": "products-replacement-lab-v1", "_id": "P001" } }
{ "doc": { "stock": 7 } }
```

- Action `index` sẽ thay thế nội dung cũ của `P004` nếu nó đã tồn tại; field cũ không gửi sẽ bị loại.
- Action `update` cho `P001` chỉ thay đổi `stock` theo partial merge, giữ những field khác.
- Bulk có thể trả **HTTP 200 nhưng `errors:true`** nếu một số item bị lỗi mapping, version conflict hoặc tải cluster; phải kiểm tra từng `items[].status`/`error`.
- Payload thật phải là **NDJSON** với newline cuối cùng. Không coi Bulk là một transaction nguyên tử cho tất cả item.

Ví dụ dùng script xóa field trong Bulk:

```http
POST /_bulk
{ "update": { "_index": "products-replacement-lab-v1", "_id": "P001" } }
{ "script": { "source": "ctx._source.remove('legacy_label')" } }
```

Các action cần kiểm tra `_id`, routing nếu dùng custom routing và schema thực tế. Nếu ID có thể trùng giữa các routing key khác nhau, bỏ routing trong Bulk có thể tác động sai vị trí hoặc tạo dữ liệu lệch.

## 13. Xóa field ở nhiều document bằng `_update_by_query`

Giả sử index có hàng triệu document chứa `legacy_label` và doanh nghiệp quyết định ngừng dùng field này. Có thể cân nhắc Update By Query API với script xóa field:

```http
POST /products-replacement-lab-v1/_update_by_query?conflicts=proceed&refresh=true
{
  "query": {
    "exists": {
      "field": "legacy_label"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('legacy_label')"
  }
}
```

**Đây là thao tác có phạm vi rộng; không chạy trên production khi chưa có phê duyệt và kế hoạch phù hợp.**

Các điểm phải hiểu:

- `_update_by_query` dùng snapshot của index tại thời điểm bắt đầu và cập nhật các document phù hợp; có thể gặp **version conflicts** khi document bị sửa trong quá trình chạy.
- `conflicts=proceed` cho phép tiếp tục khi gặp conflict, nhưng **không tự sửa những document bị conflict**. Cần đọc số `version_conflicts` và có kế hoạch xử lý phần còn lại.
- Request trên có `refresh=true`, có thể làm tăng chi phí refresh; với lượng dữ liệu lớn cân nhắc chiến lược refresh khác và chạy trong giai đoạn tải thấp.
- API có thể dùng `slices`, `requests_per_second` và chế độ bất đồng bộ theo khả năng hỗ trợ của phiên bản để kiểm soát tốc độ; cần đọc task result thật.
- Nếu trong lúc chạy có document mới vẫn chứa `legacy_label`, một lượt update-by-query không bảo đảm xử lý được mọi document mới phát sinh.
- Việc bỏ field khỏi document **không xóa mapping** của index.

### 13.1. Cách làm ít rủi ro hơn cho một đợt migration

1. Dừng việc **phát sinh field cũ** từ tất cả nguồn ghi bằng cách sửa indexer/application.
2. Kiểm thử script trên môi trường staging và một tập nhỏ document đại diện.
3. Snapshot hoặc chuẩn bị khả năng dựng lại index trước thay đổi.
4. Chạy update-by-query có kiểm soát throughput, concurrency và lịch thực thi.
5. Đọc task/status, lỗi từng phần, số conflict và giám sát cluster.
6. Dùng truy vấn `exists`, lấy mẫu `_source`, log và metrics để kiểm tra dữ liệu còn sót.
7. Nếu muốn loại field khỏi mapping, lên kế hoạch tạo index phiên bản mới, reindex và chuyển alias.

Với hệ thống có yêu cầu retention hoặc xóa dữ liệu nghiêm ngặt, phải xác định rõ những gì còn tồn tại trong snapshot/log, không chỉ kiểm tra Search API.

## 14. Kiến trúc Java và Spring Data Elasticsearch

### 14.1. Full replacement qua Elasticsearch Java API Client

Ví dụ Java mô tả document mới bằng `Map`. Bỏ `legacy_label` khỏi map có nghĩa nó **không được gửi trong whole-document Index API**:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

public class ProductIndexGateway {
    private final ElasticsearchClient client;

    public ProductIndexGateway(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse replaceProduct() throws IOException {
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("product_id", "P001");
        source.put("name", "Tai nghe Bluetooth Pro");
        source.put("price_minor", 1690000L);
        source.put("stock", 10);
        source.put("details", Map.of("warranty_months", 24));
        source.put("updated_at", "2026-11-29T10:00:00Z");

        // Không đưa legacy_label vào source.
        // Nếu P001 tồn tại, Index API thay thế toàn bộ document logic.
        return client.index(i -> i
            .index("products-replacement-lab-v1")
            .id("P001")
            .document(source)
        );
    }
}
```

Đây là minh họa bằng **Elasticsearch Java API Client** với các method có thể thay đổi theo phiên bản client. Dữ liệu ở đây nằm trong `Map` nên không phát sinh nhầm lẫn Jackson camelCase/snake_case. Trong ứng dụng thật, nên xác thực projection/schema trước khi gửi và dùng alias thích hợp thay cho hardcode tên index vật lý.

### 14.2. Partial update không mặc định xóa field

Khi dùng Update API trong Java client hoặc Spring Data Elasticsearch, nếu API cụ thể gửi `doc` chỉ gồm `{"name":"..."}` thì **không thể hiểu rằng các field khác sẽ được xóa**. Cần kiểm tra client đang gọi **Index API**, **Update API** hay **script**. Những tên gọi như `save` hoặc `update` trong repository tùy thư viện không đủ để kết luận chính xác về thao tác REST nếu chưa kiểm tra implementation/phiên bản.

Thiết kế service nên tách rõ các phương thức nghiệp vụ:

```java
public interface ProductSearchGateway {
    void replaceCompleteProjection(String productId, Map<String, Object> source);

    void patchAllowedFields(String productId, Map<String, Object> changes);

    void removeLegacyFields(String productId);

    void deleteDocument(String productId);
}
```

**Ý nghĩa:** caller phải chọn chủ đích một thao tác, không có một method `updateProduct` mơ hồ vừa nhận partial DTO, vừa kỳ vọng xóa field không có mặt.

### 14.3. Java và DTO có trường `null`

Với Jackson hoặc serializer khác, annotation/cấu hình kiểu **bỏ qua field null** khi serialize có thể làm request gửi thiếu key. Điều này có hai tác động hoàn toàn khác nhau:

- Khi gọi **Index API**, field bị omit khỏi toàn body mới → field không có trong document mới.
- Khi gọi **Update API** với `doc`, field bị omit → Elasticsearch **không được yêu cầu thay đổi field đó**.

Vì vậy một cấu hình JSON serialization có thể làm endpoint “xóa giá trị” không chạy đúng ý nếu backend không phân biệt PATCH và PUT. Xem xét dùng các DTO biểu diễn rõ **field absent / present with null / remove operation** thay vì áp dụng một quy tắc serialize cho mọi use case.

### 14.4. Hợp đồng đồng bộ với PostgreSQL

Nếu PostgreSQL có bảng products, read model trong Elasticsearch thường là projection ghép từ bảng products, inventory, category hoặc dữ liệu đánh giá. Khi một cột/trường bị bỏ khỏi schema nguồn:

- Không tự cho rằng sự kiện update sau đó sẽ xóa field tương ứng trong Elasticsearch.
- Cần quyết định **trường nào thuộc projection**; nếu field bị ngừng dùng, phải loại khỏi **toàn bộ document mới** hoặc có script migration.
- Dùng outbox/CDC có version/ordering và cơ chế phát hiện stale event.
- Kiểm tra số lượng document lỗi, schema compatibility, retry/backoff, dead-letter queue và cách đối chiếu từng ID.
- Khi cần thay mapping, dùng **index mới + reindex + alias cutover** cùng cơ chế catch-up sự kiện phát sinh trong lúc chuyển.

Thay đổi field nhạy cảm cần phối hợp giữa nguồn dữ liệu, Elasticsearch, snapshot, log, downstream và chính sách retention; chỉ sửa một worker chưa bảo đảm dữ liệu cũ được xử lý hết.

## 15. Kiểm thử đúng đắn và xử lý lỗi

### 15.1. Kiểm tra sau khi replace hoặc remove

Một checklist có thể thực hiện tự động:

1. **Readback:** GET theo ID, kiểm tra `found:true` và danh sách key của `_source`.
2. **Tìm kiếm:** gọi query `exists`/`term` với refresh phù hợp để bảo đảm field cũ không còn tham gia kết quả.
3. **Giữ trường khác:** xác nhận những field cần giữ như `stock`, `price_minor`, `details.warranty_months` không mất ngoài dự kiến.
4. **Mapping:** ghi nhận việc field cũ vẫn còn trong `_mapping`; nếu cần xóa mapping, đưa vào task reindex khác.
5. **Concurrency:** thử hai writer cập nhật cùng ID với version/seq_no khác nhau; ít nhất một request phải được xử lý conflict theo chính sách đặt ra.
6. **Null/empty/missing:** test đủ ba trạng thái, không dùng `exists` để thay thế xác minh key trong `_source`.
7. **Bulk/async:** kiểm tra `errors`, `items`, task `failures` và số conflict; không coi HTTP 200 là thành công tuyệt đối.
8. **Nguồn đồng bộ:** chắc chắn một sự kiện cũ không khôi phục lại field vừa loại bỏ sau migration.

### 15.2. Bảng lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Bỏ field khỏi `doc` nhưng vẫn thấy trong GET | Partial update hợp nhất, không xóa | Script `remove` hoặc full replacement có thẩm quyền |
| GET không còn field, search vẫn tìm thấy trong khoảnh khắc đầu | Refresh chưa xảy ra | Đợi refresh, dùng `refresh=wait_for` khi thật cần |
| `exists` không có hit nhưng `_source` vẫn chứa null | Null không được lập chỉ mục như giá trị thông thường | Xác minh `_source`, dùng script remove nếu phải xóa key |
| `GET /_mapping` vẫn có field cũ | Mapping không tự xóa sau khi document thay đổi | Tạo index mới nếu cần loại khỏi schema |
| Replace làm mất tồn kho | Caller gửi projection không đầy đủ hoặc snapshot cũ | Chỉ full replace từ nguồn có thẩm quyền, dùng concurrency control |
| Script remove lỗi runtime | Object lồng nhau null/không đúng kiểu hoặc path sai | Kiểm tra tồn tại, loại dữ liệu và viết test cho script |
| `409 version_conflict_engine_exception` | Writer khác vừa cập nhật hoặc seq_no/primary_term cũ | Đọc lại, hòa giải, retry có kiểm soát |
| Update By Query chỉ sửa một phần document | Conflict, timeout, lỗi từng phần hoặc dữ liệu mới phát sinh | Kiểm tra response/task, xử lý phần còn lại |
| Bulk HTTP 200 nhưng một số document vẫn cũ | `errors:true` hoặc item lỗi | Đọc từng item, retry đúng loại và bảo đảm idempotency |
| Trường đã xóa lại xuất hiện sau một giờ | Worker/event cũ hoặc projection cũ ghi lại field | Sửa toàn bộ đường ghi và version/catch-up |
| `term` trên field text không tìm thấy như kỳ vọng | Analyzer/Query DSL khác với raw text | Chọn `match` hoặc subfield `keyword` đúng loại |
| Truy vấn vector không thấy document sau replace | Payload mới đã bỏ field vector hoặc mapping khác | Bảo đảm projection/vector pipeline và kiểm thử embedding |
| Thao tác xóa field có vẻ thành công nhưng dữ liệu còn ở snapshot | Snapshot/log giữ phiên bản cũ | Áp dụng quy trình retention và deletion trên mọi bản sao |

## 16. Bài tập thực hành

### Bài 1 — Phân biệt replace và patch

Document có:

```json
{
  "product_id": "A01",
  "name": "Sạc điện thoại",
  "price_minor": 300000,
  "stock": 8,
  "legacy_label": "sale-old"
}
```

Hãy dự đoán `_source` sau hai request độc lập:

1. `PUT /_doc/A01` với body chỉ gồm `product_id`, `name` và `price_minor`.
2. `POST /_update/A01` với `doc` chỉ gồm `name` và `price_minor`.

Giải thích điều gì xảy ra với `stock` và `legacy_label` ở mỗi trường hợp.

### Bài 2 — Xóa field nhưng vẫn thấy `null`

Một partial update gửi `{"doc":{"legacy_label":null}}`. GET sau đó trả `"legacy_label":null`, nhưng `exists` query không tìm thấy document.

1. Kết quả nào là đúng theo ngữ nghĩa `_source`?
2. Vì sao `exists` không chứng minh key đã bị xóa?
3. Viết Update API với Painless script để xóa hẳn key và kiểm tra lại.

### Bài 3 — Bảo toàn object lồng nhau

Document có `details.color` và `details.warranty_months`. Cần xóa `color`, tăng bảo hành từ 12 lên 24 tháng và giữ nguyên tồn kho/giá.

Thiết kế hai cách:

- Full replacement với snapshot đầy đủ và `if_seq_no`/`if_primary_term`.
- Script update xóa field lồng nhau và sửa giá trị, xử lý trường hợp `details` vắng mặt.

Nêu ưu/nhược của từng cách.

### Bài 4 — Mảng variant

Document chứa mảng `variants` với SKU A, B, C. Một partial update gửi mảng chỉ có SKU A và C.

1. SKU B có tự được giữ lại không?
2. Cần làm gì nếu thực tế chỉ muốn đổi stock của A nhưng bảo toàn B và C?
3. Khi nào nên xem xét mô hình tách variant thành document riêng?

### Bài 5 — Lost update

Hai service đọc cùng `_seq_no=10`, `_primary_term=2`. Service A đổi `stock` từ 10 thành 9 và ghi thành công. Service B giữ snapshot cũ, thay tên rồi gửi full replacement kèm `if_seq_no=10&if_primary_term=2`.

Dự đoán phản hồi của service B, giải thích vì sao conflict là tín hiệu an toàn và nêu cách hòa giải để giữ cả tên mới lẫn tồn kho mới.

### Bài 6 — Migration field cũ

Có 2 triệu document chứa `old_category`. Ứng dụng mới chỉ dùng `category` và đã ngừng phát `old_category`.

Lập kế hoạch với `_update_by_query` hoặc index mới + reindex: kiểm tra backup, số version conflict, data consistency, ảnh hưởng tới search/aggregation, tài nguyên node, việc event cũ ghi lại field và quy trình rollback.

### Bài 7 — Bulk hỗn hợp

Viết một Bulk NDJSON gồm:
- `index` để thay thế document A hoàn chỉnh.
- `update` để đổi stock của document B.
- `update` với script để xóa `legacy_label` của document C.
- `delete` toàn document D.

Giải thích vì sao không được kết luận thành công toàn batch chỉ từ HTTP 200, và chỉ ra nơi đọc kết quả từng action.

### Bài 8 — Thiết kế gateway Java/Spring Boot

Thiết kế `SearchDocumentGateway` gồm các use case: `replaceCompleteProjection`, `patchAllowedFields`, `removeFields`, `deleteDocument`. Đề xuất kiểu DTO và validation để phân biệt absent/null/remove, chiến lược optimistic concurrency và cách kiểm thử tự động khi triển khai mapping mới.

### Bài 9 — Bảo mật và quyền riêng tư

Một field `customer_phone` phải được loại khỏi các document phục vụ tìm kiếm. Vì sao xóa field bằng script ở index hiện tại chưa đủ để khẳng định thông tin đã bị xóa khỏi toàn hệ thống? Liệt kê các vị trí phải đánh giá: nguồn dữ liệu, index/replica, segment cũ, snapshot/backup, log, cache, search response và hệ thống downstream.

## 17. Ghi nhớ và quy tắc ra quyết định

```mermaid
flowchart TD
    START["Cần thay đổi document"] --> Q{"Có full projection mới nhất, có thẩm quyền?"}
    Q -->|Có| FULL["Index API: thay thế toàn bộ, OCC nếu cạnh tranh"]
    Q -->|Không| P{"Chỉ cập nhật field hiện có?"}
    P -->|Có| PATCH["Update API + doc, kiểm tra merge"]
    P -->|Cần xóa field| REM["Update API + Painless remove"]
    P -->|Xóa cả document| DEL["Delete API"]
    FULL --> VERIFY["GET _source + kiểm tra search sau refresh"]
    PATCH --> VERIFY
    REM --> VERIFY
    DEL --> VERIFY
    VERIFY --> M{"Cần loại field khỏi mapping hoặc mọi bản snapshot?"}
    M -->|Mapping| REINDEX["Index mới + reindex + alias migration"]
    M -->|Dữ liệu nhạy cảm| ERASE["Quy trình retention/deletion xuyên hệ thống"]
    M -->|Không| END["Theo dõi, test concurrency và đồng bộ"]
```

Tóm tắt những điều **không thể suy ra chỉ từ tên API**:

- **Index API theo ID:** nội dung mới là document hoàn chỉnh; trường không gửi sẽ không còn trong document mới.
- **Update API với `doc`:** thao tác hợp nhất một phần; trường không gửi thường được bảo toàn.
- **Update API với script:** có thể xóa field bằng `ctx._source.remove(...)` hoặc xóa key trong object lồng nhau.
- **`null` khác vắng mặt:** key tồn tại trong `_source` không đồng nghĩa có indexed value.
- **Field trong mapping khác field trong document:** remove field khỏi một document không xóa định nghĩa mapping.
- **GET khác Search ngay sau ghi:** refresh và NRT semantics có thể làm hai cách đọc tạm thời khác nhau.
- **Ghi đồng thời cần kiểm soát:** `_seq_no`/`_primary_term`, phiên bản sự kiện và idempotency giúp hạn chế lost update.
- **Bulk và Update By Query có lỗi từng phần:** phải đọc từng kết quả, conflict và task status.
- **Loại bỏ dữ liệu nhạy cảm cần quy trình hệ thống:** không khẳng định thao tác cập nhật index đã xóa được mọi bản sao trong snapshot, log và nguồn khác.

Đối với Elasticsearch dùng làm read model trong ứng dụng Java/Spring Data Elasticsearch, lựa chọn giữa **replace, patch và remove** phải phản ánh đúng **quyền sở hữu dữ liệu, ngữ nghĩa nghiệp vụ và yêu cầu nhất quán**, thay vì chỉ chọn API nào viết ít mã hơn.
