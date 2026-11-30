# Xây dựng NDJSON hợp lệ và đọc lỗi của từng phần tử

Khi một ứng dụng cần lập chỉ mục, cập nhật hoặc xóa hàng trăm đến hàng triệu document, gửi một HTTP request riêng cho từng document thường tạo ra nhiều overhead mạng và điều phối. Elasticsearch cung cấp **Bulk API** để gom nhiều thao tác vào một request. Phần thân của request dùng định dạng **NDJSON (Newline Delimited JSON)**: mỗi dòng là một đối tượng JSON, trong đó dòng mô tả thao tác được ghép với dòng dữ liệu tương ứng khi cần.

Bulk API có thể tăng thông lượng indexing, nhưng không phải một transaction nhiều document. Một batch có thể **thành công một phần**: document đầu tiên được ghi, document thứ hai lỗi mapping, document thứ ba vẫn tiếp tục được xử lý. Vì vậy, ứng dụng phải vừa xây dựng NDJSON đúng cú pháp, vừa đọc và xử lý **kết quả riêng của từng phần tử**.

Bài học thuộc chương **Thao tác hàng loạt** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối Bulk API với mapping, ingest pipeline, shard, translog, refresh, bảo mật và tích hợp Java/Spring Data Elasticsearch; đồng thời cung cấp quy trình retry và đối soát để tránh mất hoặc ghi trùng dữ liệu.

## 1. Bulk API giải quyết vấn đề gì?

Giả sử một dịch vụ đồng bộ 10.000 sản phẩm từ hệ thống giao dịch sang Elasticsearch. Nếu gọi `PUT /products/_doc/{id}` 10.000 lần, ứng dụng phải thực hiện nhiều vòng gửi/nhận HTTP, xử lý kết nối và điều phối request. Bulk API cho phép gửi nhiều thao tác trong một body:

~~~text
Một HTTP request /_bulk
  ├── index document A
  ├── create document B
  ├── update document C
  ├── delete document D
  └── ...

Một HTTP response
  ├── kết quả thao tác A
  ├── kết quả thao tác B
  ├── lỗi thao tác C (nếu có)
  ├── kết quả thao tác D
  └── ...
~~~

| Lợi ích | Điều cần đánh đổi hoặc kiểm soát |
| --- | --- |
| Giảm số HTTP round trip | Request lớn hơn, cần giới hạn dung lượng và timeout |
| Tăng throughput ghi | Có thể gây tải CPU, I/O, translog, merge và ingest pipeline |
| Gửi nhiều loại thao tác trong một batch | Mỗi loại có cấu trúc NDJSON khác nhau |
| Trả kết quả từng thao tác | Phải đọc từng phần tử, không chỉ nhìn HTTP status |
| Phân phối công việc tới nhiều shard | Không có transaction nguyên tử giữa các document/shard |

**Bulk không làm Elasticsearch ghi tất cả document trong một giao dịch ACID.** Mỗi thao tác được xử lý độc lập; lỗi của một thao tác không tự rollback những thao tác đã thành công trước hoặc sau nó.

## 2. NDJSON là gì và vì sao định dạng này nghiêm ngặt?

**NDJSON** là định dạng trong đó mỗi dòng chứa một JSON object hoàn chỉnh, kết thúc bằng ký tự xuống dòng. Với Bulk API, các dòng được ghép theo cấu trúc:

- **Dòng action/metadata:** chỉ ra loại thao tác và thông tin định tuyến như index, ID, routing.
- **Dòng source/body:** chứa document hoặc nội dung cập nhật đối với các thao tác cần dữ liệu.
- **Delete:** chỉ cần một dòng action, không có dòng source theo sau.

Ví dụ hai thao tác index:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe Bluetooth","price":1290000}
{"index":{"_index":"products-bulk-lab","_id":"p-2"}}
{"name":"Bàn phím không dây","price":890000}
~~~

**Mỗi dòng phải là một JSON object độc lập.** Đây không phải JSON array, cũng không phải một object lớn chứa danh sách document.

### 2.1. Các quy tắc bắt buộc

| Quy tắc | Đúng | Sai |
| --- | --- | --- |
| Mỗi dòng là JSON hoàn chỉnh | Một action object trên một dòng | Pretty-print một object thành nhiều dòng |
| Action và source ghép đúng cặp | `index` + một source line | Thiếu source line hoặc chen một action khác vào giữa |
| Không dùng dấu phẩy phân cách record | Dòng sau nối ngay sau newline | Thêm dấu phẩy cuối JSON object |
| Không bọc toàn bộ trong array | Nhiều record NDJSON | `[ {...}, {...} ]` |
| Kết thúc bằng newline | Dòng cuối cũng có ký tự xuống dòng | File kết thúc ngay sau dấu `}` mà không có newline |
| Dùng đúng content type | `application/x-ndjson` | Gửi NDJSON nhưng khai báo content type không phù hợp |
| Mã hóa văn bản | UTF-8, tránh BOM | Encoding không được hỗ trợ hoặc có BOM gây lỗi parser |

**Newline cuối body là bắt buộc.** Một lỗi thường gặp là tạo file có các dòng đúng nhưng không có ký tự newline ở cuối; request có thể bị từ chối hoặc thao tác cuối không được nhận như mong đợi. Khi sinh file NDJSON bằng chương trình, hãy chủ động ghi `\\n` sau record cuối.

Trong một giá trị JSON string, ký tự xuống dòng thuộc nội dung phải được **escape** thành `\\n`; không đặt newline thật giữa hai dấu ngoặc kép vì nó sẽ phá ranh giới record.

### 2.2. HTTP endpoint và Content-Type

Bulk API có hai dạng endpoint:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

...
~~~

Hoặc chỉ định index mặc định:

~~~http
POST /products-bulk-lab/_bulk
Content-Type: application/x-ndjson

...
~~~

Với `/_bulk`, mỗi action thường phải khai báo `_index` trong metadata. Với `/{index}/_bulk`, index trên URL được dùng làm mặc định; action vẫn có thể chỉ rõ đích theo khả năng của API. Nếu batch gồm nhiều index, dùng endpoint toàn cluster và khai báo `_index` rõ ràng cho từng thao tác.

Khi gửi từ terminal bằng curl, dùng `--data-binary` để giữ nguyên byte/newline của file:

~~~bash
curl --request POST \
  --header "Content-Type: application/x-ndjson" \
  --data-binary "@bulk.ndjson" \
  "https://localhost:9200/_bulk"
~~~

Ví dụ trên cần bổ sung xác thực và CA/TLS phù hợp môi trường. Trong PowerShell có thể gọi `curl.exe` tường minh nếu lệnh `curl` bị alias sang cmdlet khác. Khi dùng Kibana Dev Tools, giữ mỗi JSON object trên một dòng và không bọc toàn bộ body thành array.

## 3. Bốn loại thao tác trong Bulk API

Bulk API hỗ trợ các action chính sau:

| Action | Có source line tiếp theo? | Ý nghĩa |
| --- | --- | --- |
| `index` | Có | Tạo document mới hoặc thay thế document cùng ID |
| `create` | Có | Chỉ tạo nếu ID chưa tồn tại; nếu đã có sẽ xung đột |
| `update` | Có | Cập nhật một phần, chạy script hoặc upsert theo cấu hình |
| `delete` | Không | Xóa document theo ID |

### 3.1. Index: tạo mới hoặc thay thế

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe Bluetooth","price":1290000}
~~~

Nếu `p-1` chưa tồn tại, thao tác tạo document. Nếu ID đã tồn tại, `index` **thay thế nội dung document** bằng source được gửi. Trường cũ không có trong source mới có thể không còn trong document sau thay thế.

Chọn `index` khi ứng dụng sở hữu **toàn bộ biểu diễn document** và muốn ghi trạng thái đầy đủ.

### 3.2. Create: chỉ tạo nếu chưa tồn tại

~~~text
{"create":{"_index":"products-bulk-lab","_id":"p-2"}}
{"name":"Bàn phím không dây","price":890000}
~~~

Nếu ID đã tồn tại, thao tác trả lỗi xung đột, thường là **HTTP 409** với `version_conflict_engine_exception`. Đây là hành vi hữu ích khi muốn phát hiện dữ liệu trùng thay vì vô tình ghi đè.

### 3.3. Update: cập nhật một phần hoặc chạy script

~~~text
{"update":{"_index":"products-bulk-lab","_id":"p-1"}}
{"doc":{"price":1190000,"in_stock":true}}
~~~

Body của `update` không phải document source trực tiếp; nó là object mô tả cập nhật, ví dụ `doc`, `script`, `upsert` hoặc `doc_as_upsert`.

Upsert bằng partial document:

~~~text
{"update":{"_index":"products-bulk-lab","_id":"p-3"}}
{"doc":{"name":"Loa Bluetooth mini","price":590000},"doc_as_upsert":true}
~~~

Nếu document chưa tồn tại, Elasticsearch dùng nội dung `doc` để tạo; nếu đã tồn tại, nó cập nhật các trường được nêu. Có thể dùng script khi cần biến đổi theo giá trị hiện tại, nhưng phải đánh giá tính idempotent trước khi retry.

### 3.4. Delete: chỉ có action line

~~~text
{"delete":{"_index":"products-bulk-lab","_id":"p-old"}}
~~~

Không thêm dòng JSON source sau action delete. Nếu thêm một dòng, Bulk parser có thể hiểu dòng đó là metadata của thao tác tiếp theo và làm lệch toàn bộ cặp action/body.

## 4. Action metadata: index, ID và các điều kiện ghi

Một action metadata có thể chứa các thông tin để Elasticsearch xác định đích và điều kiện thực thi:

~~~json
{
  "index": {
    "_index": "products-bulk-lab",
    "_id": "p-1",
    "routing": "tenant-a"
  }
}
~~~

| Trường metadata | Mục đích |
| --- | --- |
| `_index` | Index đích của document |
| `_id` | ID do ứng dụng chỉ định |
| `routing` | Giá trị routing; phải khớp với cách document được ghi/định tuyến |
| `if_seq_no` và `if_primary_term` | Điều kiện optimistic concurrency control trên các thao tác hỗ trợ |
| `version`, `version_type` | Điều khiển version theo chế độ API hỗ trợ |
| `retry_on_conflict` | Số lần retry khi update gặp version conflict trong phạm vi thao tác update hỗ trợ |

Không phải metadata nào cũng hợp lệ cho mọi action. Ví dụ, `retry_on_conflict` thuộc ngữ nghĩa update; hãy đối chiếu API và phiên bản đang dùng trước khi đưa tùy chọn vào từng loại action.

### 4.1. Dùng alias thay cho index vật lý

Trong hệ thống dùng alias ghi như `products-write`, có thể gửi Bulk tới alias:

~~~http
POST /products-write/_bulk?require_alias=true
Content-Type: application/x-ndjson

{"index":{"_id":"p-2001"}}
{"name":"Tai nghe mới","price":1490000}
~~~

Tham số `require_alias=true` giúp từ chối trường hợp đích không phải alias ở những API hỗ trợ, tránh typo tạo/ghi nhầm index vật lý. Với endpoint `/_bulk` toàn cluster, cần chỉ rõ index hoặc alias trong metadata của từng action và dùng cơ chế bảo vệ tương ứng của API.

**Alias không đồng nghĩa write index tự rõ trong mọi tình huống.** Nếu alias trỏ nhiều index, phải có đúng một write index theo `is_write_index`; thao tác ghi qua alias phải định tuyến tới index được chỉ định. Alias filter và routing cũng cần được hiểu đúng trước khi dùng cho tenant.

### 4.2. Custom routing

Nếu document được index với `routing=tenant-a`, các thao tác update/delete/get tương ứng phải sử dụng cùng routing. Trong Bulk, routing nằm ở metadata từng action:

~~~text
{"update":{"_index":"tenant-products","_id":"p-1","routing":"tenant-a"}}
{"doc":{"status":"active"}}
{"delete":{"_index":"tenant-products","_id":"p-2","routing":"tenant-a"}}
~~~

Thiếu routing có thể khiến thao tác không tìm thấy document hoặc bị từ chối nếu mapping yêu cầu routing. **Routing không phải cơ chế phân quyền**; phải kiểm tra tenant ở tầng xác thực/ủy quyền độc lập.

## 5. Xây dựng một NDJSON batch hoàn chỉnh

Ta dùng index thử nghiệm `products-bulk-lab`. Tạo mapping trước để tránh dynamic mapping đoán kiểu ngoài ý muốn:

~~~http
PUT /products-bulk-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

Sau đó gửi một batch trộn nhiều loại thao tác:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe Bluetooth","category":"audio","price":1290000,"in_stock":true,"updated_at":"2026-11-29T10:00:00Z"}
{"create":{"_index":"products-bulk-lab","_id":"p-2"}}
{"name":"Bàn phím không dây","category":"accessory","price":890000,"in_stock":false,"updated_at":"2026-11-29T10:01:00Z"}
{"update":{"_index":"products-bulk-lab","_id":"p-1"}}
{"doc":{"price":1190000,"in_stock":true}}
{"delete":{"_index":"products-bulk-lab","_id":"p-obsolete"}}
~~~

Trong request thực tế, mỗi dòng ở trên phải kết thúc bằng newline, **bao gồm dòng cuối cùng**. Không thêm dấu phẩy giữa các record. Mỗi source line phải theo ngay sau action line tương ứng; delete không có source line.

Batch minh họa có:

1. `index p-1`: tạo hoặc thay thế document.
2. `create p-2`: tạo nếu chưa tồn tại.
3. `update p-1`: cập nhật giá và trạng thái, giữ các trường khác.
4. `delete p-obsolete`: xóa document theo ID; nếu không tồn tại, kết quả có thể báo `not_found`.

Lưu ý: ví dụ vừa `index p-1` rồi `update p-1` trong cùng batch nhằm minh họa cấu trúc. Trong production, nên thiết kế thứ tự và tính idempotent rõ ràng, đồng thời không dựa vào Bulk như một transaction nguyên tử.

### 5.1. Pretty-print JSON không phù hợp với NDJSON body

Đoạn sau là JSON object hợp lệ khi đứng riêng nhưng **không phải một action record NDJSON hợp lệ** nếu gửi nhiều dòng theo cách Bulk parser mong đợi:

~~~text
{
  "index": {
    "_index": "products-bulk-lab",
    "_id": "p-1"
  }
}
{"name":"Tai nghe"}
~~~

Hãy serialize từng object thành **một dòng compact**:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe"}
~~~

Một lỗi khác là tạo body bằng JSON array:

~~~json
[
  {"index":{"_index":"products-bulk-lab","_id":"p-1"}},
  {"name":"Tai nghe"}
]
~~~

Đây là JSON hợp lệ, nhưng **không phải định dạng body Bulk API**. Không gửi dấu ngoặc vuông và dấu phẩy array.

## 6. Đọc cấu trúc Bulk response

Bulk response thường có ba phần quan trọng:

- **`took`**: thời gian Elasticsearch xử lý request, tính bằng millisecond.
- **`errors`**: boolean cho biết có ít nhất một thao tác gặp lỗi hay không.
- **`items`**: mảng kết quả, mỗi phần tử tương ứng với một thao tác trong request, giữ **thứ tự thao tác ban đầu**.

Ví dụ phản hồi giản lược có một thành công và một lỗi create trùng ID:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-bulk-lab",
        "_id": "p-1",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products-bulk-lab",
        "_id": "p-2",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "[p-2]: document already exists"
        }
      }
    }
  ]
}
~~~

Response thực tế có thể kèm `_version`, `_seq_no`, `_primary_term`, `_shards`, `result`, `forced_refresh` và thông tin khác tùy action/phiên bản. Ví dụ trên chỉ giữ các trường cần để hiểu cách đọc.

### 6.1. errors=false không có nghĩa document nào cũng được tạo mới

Một thao tác `index` có thể trả `result: "created"` khi tạo mới hoặc `result: "updated"` khi thay thế document có cùng ID. Update có thể trả `result: "updated"` hoặc `"noop"` nếu không có thay đổi. Delete có thể trả `"deleted"` hoặc `"not_found"` tùy tình trạng document.

Vì vậy:

- `errors: false` nghĩa là không có item nào được báo lỗi theo response, không phải tất cả đều là thao tác tạo mới.
- `status` là mã HTTP **của từng item**, không chỉ mã HTTP của request tổng thể.
- `result` cho biết loại kết quả thao tác khi có.
- `found` không phải trường chung cho mọi action; đọc đúng schema của từng loại response.

### 6.2. Vì sao HTTP 200 vẫn có thể có lỗi?

Một Bulk request được nhận và xử lý có thể trả **HTTP 200** dù một hoặc nhiều item thất bại. Ví dụ một document sai kiểu `price` có thể trả lỗi mapping 400, trong khi các item khác vẫn thành công.

**Không được viết logic chỉ kiểm tra HTTP 2xx rồi đánh dấu cả batch thành công.** Luôn đọc `errors` và duyệt `items`.

### 6.3. Đọc từng phần tử theo thứ tự

Giả sử request gửi 4 thao tác:

| Vị trí request | Action | Phản hồi cần kiểm tra |
| ---: | --- | --- |
| 0 | `index p-1` | `items[0].index` |
| 1 | `create p-2` | `items[1].create` |
| 2 | `update p-3` | `items[2].update` |
| 3 | `delete p-4` | `items[3].delete` |

Mỗi `items[i]` có key là action tương ứng. Một cách xử lý tổng quát:

~~~text
for i from 0 to request_operations.length - 1:
    submitted = request_operations[i]
    item = response.items[i]
    action_result = item[submitted.action]

    if action_result.error exists:
        record failure(submitted, action_result.status, action_result.error)
    else:
        record success(submitted, action_result.result, action_result.status)
~~~

**Giữ quan hệ giữa request và response** bằng vị trí, ID, index và loại action. Không chỉ ghép bằng `_id`, vì một batch có thể có ID trùng ở nhiều index hoặc có nhiều thao tác trên cùng document.

## 7. Lỗi ở cấp request và lỗi ở cấp item

Đây là hai lớp lỗi cần xử lý riêng:

| Loại lỗi | Dấu hiệu | Có thể có `items[]`? | Cách xử lý |
| --- | --- | --- | --- |
| Request không được chấp nhận | HTTP 400/401/403/413/5xx, timeout hoặc lỗi kết nối | Có thể không có response item đáng tin cậy | Xử lý request, xác thực, định dạng, kích thước và retry có điều kiện |
| Item operation thất bại | `errors: true`, item có `error` và `status` riêng | Có | Phân loại và chỉ xử lý các item lỗi |
| Item không thay đổi hoặc không tìm thấy | `result: "noop"` hoặc `"not_found"` tùy action | Có | Đối chiếu nghiệp vụ; không tự coi mọi trường hợp là lỗi retry |

Lỗi cú pháp NDJSON, JSON malformed hoặc thiếu cặp action/source có thể làm **toàn bộ request bị parser từ chối** trước khi xử lý như một batch hợp lệ. Ngược lại, một document có kiểu field không hợp lệ trong một action hợp lệ thường tạo **lỗi ở item tương ứng**. Đừng nhầm hai tình huống này.

### 7.1. Các nhóm item error phổ biến

| HTTP status / error type | Nguyên nhân thường gặp | Hành động gợi ý |
| --- | --- | --- |
| 400 – `mapper_parsing_exception` | Giá trị không khớp mapping, ví dụ chuỗi ở field số | Sửa/chuẩn hóa dữ liệu hoặc mapping rồi gửi lại item |
| 400 – `document_parsing_exception` | JSON/source hoặc nội dung document không phù hợp | Kiểm tra payload và schema |
| 409 – `version_conflict_engine_exception` | `create` trùng ID, optimistic concurrency hoặc update xung đột | Đọc trạng thái hiện tại, hòa giải nghiệp vụ; không retry vô hạn |
| 404 – `document_missing_exception` | Update yêu cầu document phải tồn tại nhưng ID không có | Kiểm tra ID, `upsert` hoặc chính sách tạo mới |
| 429 – `es_rejected_execution_exception` | Thread pool/queue từ chối vì tải cao | Giảm tốc độ, chia batch, retry có backoff |
| 401/403 | Thiếu xác thực hoặc privilege | Sửa credential/role; không retry liên tục |
| 413 – Payload Too Large | Body vượt giới hạn request | Chia batch nhỏ hơn và kiểm tra giới hạn HTTP |

Tên exception và status cụ thể phụ thuộc nguyên nhân và phiên bản. Hãy đọc cả `error.type`, `error.reason`, `error.caused_by` khi có; không chỉ phân loại theo status.

### 7.2. Một ví dụ mapping error

Giả sử mapping khai báo `price` là `long`, nhưng batch gửi:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-invalid"}}
{"name":"Sản phẩm lỗi","price":"không phải số"}
~~~

Item tương ứng có thể trả dạng:

~~~json
{
  "index": {
    "_index": "products-bulk-lab",
    "_id": "p-invalid",
    "status": 400,
    "error": {
      "type": "mapper_parsing_exception",
      "reason": "failed to parse field [price] of type [long]"
    }
  }
}
~~~

Không nên chỉ bỏ qua item này nếu `price` là dữ liệu nghiệp vụ bắt buộc. Cần đưa vào dead-letter queue hoặc bảng lỗi với thông tin đủ để sửa và phát lại; tránh log nguyên payload có PII hoặc secret.

## 8. Retry an toàn: chỉ gửi lại những gì cần thiết

Khi một batch có 100 thao tác và 5 item bị lỗi, **không nên gửi lại cả 100 item theo phản xạ**. 95 thao tác có thể đã thành công; gửi lại toàn batch có thể ghi đè dữ liệu mới, gây conflict hoặc thực thi script hai lần.

Quy trình đề xuất:

1. Giữ lại danh sách thao tác gốc cùng index, ID, routing, action, version và dữ liệu cần thiết.
2. Đọc response theo đúng thứ tự và trích riêng những item thất bại.
3. Phân loại lỗi: permanent, conflict cần hòa giải, transient cần retry hoặc lỗi không rõ kết quả do mất kết nối.
4. Chỉ xây dựng batch mới từ các item được phép retry sau khi đã sửa nguyên nhân.
5. Dùng backoff và jitter để tránh nhiều worker retry đồng thời làm cluster quá tải.
6. Giới hạn số lần retry; item vẫn lỗi sau ngưỡng phải được ghi nhận để xử lý thủ công hoặc dead-letter.

### 8.1. Phân loại retry

| Tình huống | Retry ngay? | Lý do |
| --- | --- | --- |
| Mapping 400 | Không | Payload vẫn sai nếu không sửa |
| Thiếu quyền 401/403 | Không | Cần sửa xác thực/ủy quyền |
| Duplicate create 409 | Không mù quáng | Có thể document đã được tạo bởi lần trước hoặc nguồn khác |
| Version conflict 409 | Chỉ sau khi đọc và hòa giải | Cần quyết định ghi đè, merge hay bỏ |
| Rejected execution 429 | Có điều kiện | Giảm tốc độ và retry exponential backoff |
| Service unavailable 503 | Có điều kiện | Chỉ retry khi hệ thống phục hồi và thao tác an toàn |
| Timeout/mất kết nối sau khi gửi | Chưa biết kết quả | Có thể server đã thực hiện một phần hoặc toàn bộ batch |

Ví dụ backoff:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
wait(delay)
retry only eligible failed items
~~~

Đây là pseudocode, không phải một giá trị cấu hình chung. Chọn `base_delay`, `max_delay`, số lần thử và concurrency dựa trên tải thực tế, giới hạn deadline của ứng dụng và phản hồi cluster.

### 8.2. Mất kết nối: kết quả có thể không xác định

Nếu client gửi Bulk request rồi mất kết nối trước khi nhận response, không thể suy ra toàn bộ thao tác chưa chạy. Elasticsearch có thể đã xử lý một phần hoặc toàn bộ request. Đây là **ambiguous outcome**.

Ứng dụng cần thiết kế khả năng đối soát:

- Dùng `_id` ổn định từ hệ thống nguồn thay vì ID tự sinh nếu nghiệp vụ cho phép.
- Ghi nhận batch ID, operation ID và trạng thái xử lý ở tầng ứng dụng.
- Với cập nhật có thứ tự, dùng version hoặc optimistic concurrency control thích hợp.
- Sau timeout, đọc/đối soát trạng thái trước khi phát lại các thao tác không idempotent.

### 8.3. Idempotency của từng action

| Action | Khi gửi lại cùng payload | Rủi ro cần biết |
| --- | --- | --- |
| `index` với cùng ID | Thường đưa document về cùng source cuối nếu payload giống nhau | Có thể ghi đè một cập nhật mới hơn của hệ thống khác |
| `create` với cùng ID | Lần đầu có thể tạo, lần sau có thể 409 | Conflict không tự chứng minh lần đầu thuộc đúng batch này |
| `update` với `doc` cố định | Thường cập nhật về cùng các giá trị field được gửi | Có thể ghi đè dữ liệu mới hơn hoặc xung đột version |
| `update` với script tăng số | Mỗi lần chạy có thể tăng thêm lần nữa | Không idempotent nếu không có khóa sự kiện/điều kiện |
| `delete` | Document đã xóa thì lần sau có thể trả not found | Cần xác định not found là thành công theo nghiệp vụ hay cần báo |

Ví dụ script:

~~~text
{"update":{"_index":"products-bulk-lab","_id":"p-1"}}
{"script":{"source":"ctx._source.view_count += params.inc","params":{"inc":1}}}
~~~

Nếu retry cùng thao tác sau khi response bị mất, `view_count` có thể tăng hai lần. Với sự kiện tăng counter, cần idempotency key hoặc lưu trạng thái đã áp dụng sự kiện; không dựa vào Bulk tự chống trùng.

## 9. Kiểm soát cạnh tranh và thứ tự cập nhật

Khi nhiều worker ghi cùng một document, có thể xuất hiện lost update hoặc version conflict. Bulk metadata hỗ trợ điều kiện optimistic concurrency cho những action phù hợp:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1","if_seq_no":12,"if_primary_term":3}}
{"name":"Tai nghe bản cập nhật","price":1250000}
~~~

Thao tác chỉ được chấp nhận nếu sequence number và primary term hiện tại khớp điều kiện. Nếu document đã bị thay đổi, item có thể trả **409 conflict**. Ứng dụng cần đọc trạng thái mới, hợp nhất dữ liệu hoặc quyết định bỏ cập nhật theo quy tắc nghiệp vụ.

Một số lưu ý:

- **Không dùng version/sequence number cũ** sau khi một lần ghi khác đã thành công.
- Với `update`, `retry_on_conflict` có thể yêu cầu Elasticsearch thử lại khi có xung đột trong phạm vi API hỗ trợ, nhưng không thay thế logic hòa giải nghiệp vụ.
- Không giả định Bulk là transaction hoặc cung cấp snapshot nhất quán cho nhiều document.
- Nếu nhiều thao tác trong cùng batch cùng nhắm một ID, hãy thiết kế thứ tự rõ ràng và kiểm thử. Đừng dùng thứ tự response để suy ra transaction isolation.
- Nếu dữ liệu cần đồng bộ từ database nguồn, dùng outbox/CDC hoặc cơ chế phát lại có thứ tự phù hợp; Bulk chỉ là phương tiện vận chuyển thao tác sang Elasticsearch.

## 10. Kích thước batch và hiệu năng

Batch lớn giúp giảm overhead request nhưng không có nghĩa **càng lớn càng tốt**. Một batch quá lớn có thể:

- Chiếm nhiều bộ nhớ ở client, coordinating node và các node xử lý.
- Tạo request/response lớn, tăng timeout và chi phí serialize/deserialize.
- Dồn tải tới nhiều shard, làm thread pool queue tăng và phát sinh 429.
- Kéo dài thời gian xử lý một request, khiến việc retry/đối soát khó hơn.

### 10.1. Chọn batch size theo byte

Nên đo **kích thước NDJSON thực tế** thay vì chỉ đếm số document. 1.000 document có source vài trăm byte khác hoàn toàn 1.000 document chứa payload nhiều KB.

Quy trình khởi đầu:

1. Bắt đầu với batch ở mức **vài MB** để có baseline, nếu workload và giới hạn request cho phép.
2. Tăng dần kích thước và concurrency từng bước.
3. Quan sát throughput, p95/p99, CPU, heap, I/O, merge, queue/rejection và lỗi item.
4. Dừng tăng khi throughput không cải thiện hoặc độ trễ/rejection tăng rõ rệt.
5. Giữ kích thước dưới giới hạn request HTTP của cluster. Giới hạn mặc định và cách cấu hình có thể phụ thuộc phiên bản; kiểm tra `http.max_content_length` và hạ tầng proxy/load balancer.

Không có một con số batch tối ưu cho mọi cluster. **Kích thước theo byte, tốc độ gửi và số request đồng thời** cần được benchmark cùng nhau.

### 10.2. Giới hạn concurrency và xử lý 429

Gửi quá nhiều Bulk request đồng thời có thể làm write thread pool queue đầy. Khi node từ chối vì tải cao, response có thể chứa item 429 hoặc lỗi ở cấp request tùy điểm xảy ra. Ứng dụng nên:

- Giảm concurrency khi nhận 429/rejected execution.
- Retry các item đủ điều kiện với exponential backoff + jitter.
- Không retry ngay lập tức bằng một vòng lặp nóng.
- Theo dõi thread pool/write queue và áp lực heap/CPU trên data node.
- Tách workload bulk nặng khỏi tác vụ tương tác cần latency thấp nếu có thể.

### 10.3. Refresh và ingest pipeline

Bulk API hỗ trợ tham số `refresh`:

| Giá trị | Ý nghĩa |
| --- | --- |
| `refresh=false` hoặc bỏ qua | Không yêu cầu refresh đặc biệt cho request |
| `refresh=wait_for` | Chờ một refresh làm các thay đổi của request có thể tìm kiếm được |
| `refresh=true` | Yêu cầu refresh các shard liên quan ngay sau thao tác |

Với import lớn, thường không nên dùng `refresh=true` cho từng batch nếu không cần kết quả search tức thì. Có thể điều chỉnh refresh interval tạm thời theo kế hoạch và khôi phục sau khi nạp dữ liệu; luôn cân nhắc khả năng đọc và độ trễ người dùng.

Nếu toàn bộ request cần chạy qua một ingest pipeline, Bulk API có tham số `pipeline` phù hợp; pipeline có thể làm tăng CPU và thời gian xử lý. Theo dõi ingest processor, lỗi parse và các field được tạo. Không coi Bulk chỉ là I/O: **mỗi document vẫn phải đi qua mapping, analyzer và pipeline liên quan**.

### 10.4. Đo hiệu năng sau batch

Một số API quan sát:

~~~http
# Thống kê index và dung lượng
GET /_cat/indices/products-bulk-lab?v

# Thống kê indexing, refresh, merge và translog
GET /products-bulk-lab/_stats/indexing,refresh,merge,translog,store

# Trạng thái shard
GET /_cat/shards/products-bulk-lab?v

# Thống kê thread pool
GET /_cat/thread_pool/write?v
~~~

Tên thread pool và trường thống kê có thể khác theo phiên bản hoặc cách triển khai. Dùng API Nodes Stats/Thread Pool Stats khi cần dữ liệu JSON có cấu trúc để giám sát tự động.

## 11. Những điểm đặc biệt khi làm việc với Data Stream

Data stream phù hợp với dữ liệu append-oriented như log, metric hoặc event theo thời gian. Khi ghi vào data stream, thao tác tạo document thường phải dùng **`create`**, vì data stream quản lý backing index và không cho phép ghi tùy ý như index thông thường.

Ví dụ:

~~~text
{"create":{"_index":"logs-app-default"}}
{"@timestamp":"2026-11-29T10:30:00Z","message":"request completed","status":200}
~~~

Tên data stream là đích ở metadata; Elasticsearch xác định backing index ghi hiện tại. Không giả định có thể dùng `index` hoặc `update` trên data stream như một index CRUD thông thường. Nếu cần cập nhật document, cần hiểu rõ khả năng, ID, backing index và quy tắc của phiên bản/loại dữ liệu đang dùng.

Data stream thường kết hợp index template, lifecycle và rollover. Bulk chỉ giúp gửi nhiều thao tác tạo event; nó không thay thế chính sách retention, rollover hoặc snapshot.

## 12. Tích hợp Bulk API trong Java và Spring Data Elasticsearch

### 12.1. Java API Client

Với **Elasticsearch Java API Client**, ứng dụng tạo `BulkRequest` từ danh sách operation đã chuẩn hóa. Ví dụ khái niệm:

~~~java
BulkRequest.Builder bulk = new BulkRequest.Builder();

bulk.operations(op -> op.index(idx -> idx
    .index("products-bulk-lab")
    .id("p-1")
    .document(productDocument)
));

bulk.operations(op -> op.update(update -> update
    .index("products-bulk-lab")
    .id("p-2")
    .action(action -> action
        .doc(Map.of("price", 890000, "in_stock", true))
    )
));

BulkResponse response = client.bulk(bulk.build());

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            // Ghi nhận action, index, id, status và error.
        }
    }
}
~~~

Đây là ví dụ theo kiểu builder của Java API Client; kiểu DTO, import và chữ ký cụ thể phụ thuộc phiên bản client. Trong mã thực tế, cần giữ mapping giữa **operation đầu vào và response item cùng vị trí**, kể cả khi hai thao tác có cùng ID. Đừng chỉ lưu `BulkResponse.errors()` rồi bỏ qua chi tiết `items()`.

### 12.2. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp các abstraction như `ElasticsearchOperations` và các kiểu bulk operation để gửi nhiều document. API chính xác thay đổi theo phiên bản Spring Data/Elasticsearch client; có thể chọn:

- **Bulk index** cho thao tác tạo/thay thế document.
- **Bulk update** cho cập nhật từng phần.
- **Bulk delete** cho danh sách ID.
- Elasticsearch Java API Client trực tiếp khi cần điều khiển chi tiết action metadata hoặc phân loại response item.

Khi dùng repository, không mặc định gọi `saveAll` là tối ưu cho mọi workload hoặc tự đảm bảo xử lý retry item-level theo chính sách nghiệp vụ. Cần kiểm tra implementation và phản hồi của phiên bản đang dùng, đồng thời benchmark với dữ liệu thật.

### 12.3. Quy tắc ở tầng ứng dụng

Nên xây một lớp chịu trách nhiệm:

1. Chuyển đổi DTO thành action/source đúng cấu trúc.
2. Kiểm tra mapping/schema và xác thực dữ liệu trước khi gửi.
3. Chia batch theo byte và giới hạn concurrency.
4. Gắn ID ổn định, routing và điều kiện version nếu cần.
5. Đọc từng item response và phân loại lỗi.
6. Retry có kiểm soát hoặc đẩy item lỗi sang dead-letter queue.
7. Ghi metric về số operation thành công, lỗi, retry, throughput và latency.

## 13. Bảo mật và vận hành

Bulk request có thể ghi/xóa nhiều document chỉ trong một lần gọi. Vì vậy quyền truy cập cần được cấp tối thiểu:

- Chỉ cấp quyền index/update/delete lên các index hoặc alias ứng dụng thực sự sử dụng.
- Dùng alias ghi và `require_alias=true` ở nơi phù hợp để hạn chế ghi nhầm index vật lý.
- Xác thực TLS, bảo vệ API key/credential và không ghi secret vào log.
- Kiểm soát nguồn dữ liệu trước khi bulk: field lạ, payload quá lớn, nội dung độc hại hoặc dữ liệu nhạy cảm.
- Lưu error summary có giới hạn; không log toàn bộ `_source` nếu có PII, token, địa chỉ riêng tư hoặc dữ liệu nhạy cảm.
- Có dead-letter queue hoặc cơ chế lưu item lỗi để không mất dữ liệu khi batch thất bại một phần.
- Theo dõi snapshot/restore độc lập; Bulk thành công không có nghĩa dữ liệu đã được sao lưu.

Một batch có cả index và delete cần được kiểm soát cẩn thận. Sai index, sai routing hoặc nhầm action có thể tác động tới nhiều document trước khi người vận hành kịp nhận ra. Với các thao tác có phạm vi lớn, hãy kiểm thử trên index lab, giới hạn quyền và thiết kế quy trình xác nhận ở tầng nghiệp vụ.

## 14. Các lỗi thường gặp khi tạo NDJSON và xử lý response

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Thiếu newline cuối body | Parser có thể không nhận record cuối đúng cách | Luôn kết thúc file/body bằng newline |
| Pretty-print một action thành nhiều dòng | Lệch ranh giới record NDJSON | Serialize mỗi JSON object thành một dòng |
| Bọc body trong `[]` | Không đúng Bulk NDJSON | Gửi các record trực tiếp, không có array |
| Thêm dấu phẩy giữa record | JSON line/parser không hợp lệ | Mỗi dòng là JSON độc lập, không có dấu phẩy nối |
| Quên source line của `index`/`create`/`update` | Record tiếp theo bị hiểu sai action/body | Kiểm tra đúng số dòng theo loại action |
| Thêm source line sau `delete` | Parser hiểu nhầm record | Delete chỉ có một action line |
| Dùng `application/json` cho body NDJSON | Có thể bị từ chối hoặc xử lý sai content type | Dùng `application/x-ndjson` |
| Chỉ kiểm tra HTTP 200 | Bỏ qua item lỗi | Kiểm tra `errors` và mọi phần tử `items` |
| Retry toàn batch | Lặp thao tác đã thành công, ghi đè hoặc tăng counter hai lần | Chỉ retry item phù hợp |
| Retry 400 mapping | Lặp lại lỗi không thể tự hết | Sửa dữ liệu/mapping trước |
| Retry 429 liên tục không chờ | Làm queue và cluster quá tải hơn | Exponential backoff, jitter, giảm concurrency |
| MGET/Bulk ghép chỉ theo ID | Nhầm ID giữa index hoặc nhiều action | Ghép theo thứ tự + index + ID + action |
| Dùng routing không nhất quán | Không tìm được document hoặc thao tác sai shard | Lưu và gửi đúng routing |
| Batch quá lớn | Timeout, 413, heap và độ trễ tăng | Chia theo byte và benchmark |

## 15. Bài thực hành tổng hợp

Thực hiện trên **cluster thử nghiệm** với index `products-bulk-lab`:

1. Tạo index và mapping như phần 5.1.
2. Gửi batch gồm hai action `index`, một `create`, một `update` và một `delete`; kiểm tra từng item.
3. Gửi lại action `create` với ID đã tồn tại. Quan sát lỗi 409 và giải thích vì sao `errors` của toàn batch trở thành `true`.
4. Gửi một document có `price` là chuỗi không phải số. Xác định item nào lỗi mapping, các item còn lại có bị rollback hay không.
5. Tạo một batch có một action `delete` nhưng cố tình thêm source line sau đó. Quan sát parser và sửa lại NDJSON.
6. Tạo file NDJSON hợp lệ nhưng bỏ newline cuối cùng; kiểm tra lỗi. Sau đó thêm newline và thử lại.
7. Viết chương trình giả lập đọc response: ghép từng `items[i]` với operation đầu vào, tách lỗi 400, 409, 429 và success.
8. Chỉ retry item 429 với backoff. Không retry item mapping 400 cho đến khi sửa payload.
9. Mô phỏng timeout sau khi gửi request nhưng trước khi nhận response. Xây cách đối soát ID và trạng thái để tránh chạy lại script tăng counter hai lần.
10. Đo throughput với batch nhỏ và batch lớn hơn; ghi lại p95/p99, CPU, queue/rejection, dung lượng primary store và thời gian merge.

## 16. Tổng kết

**Bulk API nhận NDJSON, không nhận JSON array.** Mỗi action là một JSON object trên một dòng; `index`, `create`, `update` có source/body line theo sau, còn `delete` chỉ có action line. Body phải có newline cuối và dùng `Content-Type: application/x-ndjson`.

**Đọc Bulk response ở cấp item là bắt buộc.** HTTP 200 không bảo đảm mọi operation thành công; kiểm tra `errors`, duyệt `items[]` theo thứ tự request, phân loại `status` và `error`. Bulk không rollback các thao tác thành công khi item khác thất bại.

Để triển khai bền vững, chia batch theo byte, giới hạn concurrency, retry có backoff và chỉ gửi lại những item an toàn. Thiết kế ID ổn định, routing và optimistic concurrency phù hợp; theo dõi mapping, ingest, refresh, translog và shard. Khi các nguyên tắc đó được áp dụng, Bulk API trở thành nền tảng hiệu quả để đồng bộ dữ liệu từ ứng dụng Java/Spring Data Elasticsearch mà vẫn kiểm soát được lỗi và tính đúng đắn của dữ liệu.

### Tài liệu tham khảo

- [Elasticsearch – Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elasticsearch – Index documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/index-document)
- [Elasticsearch – Update documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document)
- [Elasticsearch – Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elasticsearch – Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elasticsearch Java API Client – Bulk](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/bulk)
