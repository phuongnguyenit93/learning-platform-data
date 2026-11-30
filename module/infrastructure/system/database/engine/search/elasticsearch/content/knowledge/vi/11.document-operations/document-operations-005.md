# Xóa document và ý nghĩa phản hồi khi tài liệu không tồn tại trong Elasticsearch

## 1. Bài toán và mục tiêu

Trong chương **Thao tác document** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta tìm hiểu cách xóa một document theo ID và đọc chính xác phản hồi khi document đã bị xóa hoặc chưa từng tồn tại. Đây là thao tác cơ bản nhưng có nhiều tình huống dễ nhầm: index không tồn tại, document không tồn tại, sai routing, xung đột phiên bản, replica chưa sẵn sàng hoặc dữ liệu chưa được refresh để search nhìn thấy thay đổi.

Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Xóa document cũng cần được hiểu trong bức tranh đó: thao tác ghi được định tuyến đến primary shard, được sao chép sang replica và thay đổi khả năng tìm kiếm theo cơ chế near real-time.

Ví dụ một cửa hàng có document sản phẩm `p001` trong index `catalog-products`. Khi sản phẩm ngừng kinh doanh, ứng dụng gửi:

```http
DELETE /catalog-products/_doc/p001
```

Nếu document tồn tại, Elasticsearch trả kết quả `deleted`. Nếu index tồn tại nhưng ID không còn, API trả HTTP `404` với `result: not_found`. Hai trường hợp có cùng hình dạng response cơ bản nhưng mang ý nghĩa nghiệp vụ khác nhau. **HTTP status phải được đọc cùng body**, không chỉ nhìn thấy `404` rồi kết luận toàn bộ thao tác thất bại do lỗi hệ thống.

Sau bài học, bạn có thể:

1. Xóa một document bằng Document API và hiểu các trường metadata trong response.
2. Phân biệt document không tồn tại, index không tồn tại và request không tìm đúng shard.
3. Giải thích khác biệt giữa `DELETE`, `GET`, `HEAD`, `_delete_by_query` và thao tác xóa trong Bulk API.
4. Dùng `if_seq_no` và `if_primary_term` để tránh xóa nhầm phiên bản mới.
5. Hiểu `refresh`, tombstone/soft delete, routing và trạng thái shard.
6. Xử lý kết quả `not_found`, `version_conflict_engine_exception`, lỗi quyền và lỗi shard trong ứng dụng.

## 2. Delete API: xóa một document theo ID

Elasticsearch cung cấp endpoint:

```http
DELETE /<index>/_doc/<id>
```

Ví dụ:

```http
DELETE /catalog-products/_doc/p001
```

Trong đó:

- `catalog-products` là tên index hoặc đích ghi hợp lệ.
- `_doc` là endpoint Document API.
- `p001` là giá trị `_id` của document.

ID được định danh trong phạm vi index. Hai index khác nhau có thể có document cùng `_id`. Delete API định tuyến thao tác tới shard chứa ID, chuyển yêu cầu tới primary shard của nhóm shard đó và sao chép thay đổi tới replica nếu có.

### 2.1. Tạo dữ liệu lab

Các ví dụ trong bài sử dụng index riêng `lab-delete-doc-005`, chạy bằng **Kibana Dev Tools Console**. Cần cluster đang hoạt động và tài khoản có quyền tạo index, ghi, đọc và xóa document. Một primary shard, không replica chỉ giúp bài lab đơn giản trên cluster một data node; đây không phải cấu hình chịu lỗi khuyến nghị cho production.

```http
PUT /lab-delete-doc-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "active": { "type": "boolean" }
    }
  }
}
```

Nếu index này đã tồn tại, hãy kiểm tra tài nguyên hiện có hoặc chọn tên lab khác. Không xóa index chỉ để chạy lại ví dụ khi chưa xác minh dữ liệu.

Thêm hai document:

```http
PUT /lab-delete-doc-005/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "name": "Tai nghe Bluetooth",
  "category": "audio",
  "active": true
}

PUT /lab-delete-doc-005/_doc/p002?refresh=wait_for
{
  "product_id": "p002",
  "name": "Loa Bluetooth mini",
  "category": "audio",
  "active": true
}
```

`refresh=wait_for` ở đây chỉ để các ví dụ search trong lab nhìn thấy document đã ghi. Trong hệ thống ingest lớn, không nên thêm `refresh=true` hoặc `refresh=wait_for` cho mọi document nếu nghiệp vụ không yêu cầu.

Kiểm tra:

```http
GET /lab-delete-doc-005/_doc/p001
GET /lab-delete-doc-005/_count
```

Document `p001` tồn tại và `_count` hiện trả về 2.

## 3. Đọc response khi xóa thành công

Gửi:

```http
DELETE /lab-delete-doc-005/_doc/p001
```

Một response thành công có dạng minh họa:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "p001",
  "_version": 2,
  "result": "deleted",
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 4,
  "_primary_term": 1
}
```

Giá trị version, sequence number và primary term trong ví dụ là số minh họa; chúng phụ thuộc lịch sử ghi và trạng thái shard thực tế.

| Trường | Ý nghĩa |
|---|---|
| `_index` | Index mà thao tác được định tuyến tới. |
| `_id` | ID của document được yêu cầu xóa. |
| `result` | `deleted` nghĩa là document đã được tìm thấy và đánh dấu xóa; `not_found` nghĩa là không tìm thấy document tại đích được định tuyến. |
| `_version` | Phiên bản document sau thao tác ghi/xóa theo cơ chế versioning nội bộ. |
| `_seq_no` | Sequence number gắn với thao tác, dùng trong cơ chế thứ tự và optimistic concurrency control. |
| `_primary_term` | Primary term của primary shard xử lý thao tác. |
| `_shards.total` | Tổng số shard copies liên quan theo response. |
| `_shards.successful` | Số shard copies báo thành công. |
| `_shards.failed` | Số shard copies báo lỗi. |
| `_shards.failures` | Chi tiết lỗi shard nếu có. |
| `forced_refresh` | Có thể xuất hiện khi thao tác gây refresh ngoài dự kiến để bảo đảm tính nhìn thấy theo điều kiện API. |

HTTP status thường là `200` khi document được xóa. Tuy nhiên, **không chỉ kiểm tra status**: hãy đọc `result`, `_shards.failed` và `failures` để biết ý nghĩa và tình trạng xử lý.

Kiểm tra sau khi xóa:

```http
GET /lab-delete-doc-005/_count
GET /lab-delete-doc-005/_doc/p001
```

Số document nghiệp vụ còn sống dự kiến là 1; GET theo ID sẽ trả trạng thái không tìm thấy như phần tiếp theo.

## 4. Khi document không tồn tại: `result: not_found`

Đây là nội dung trọng tâm của bài. Nếu **index vẫn tồn tại nhưng ID không có trong shard được truy vấn**, Delete API trả HTTP `404` và body có cấu trúc gần giống response thành công:

```http
DELETE /lab-delete-doc-005/_doc/does-not-exist
```

Response minh họa:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "does-not-exist",
  "_version": 1,
  "result": "not_found",
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "status": 404,
  "_seq_no": 5,
  "_primary_term": 1
}
```

Các con số trong response chỉ minh họa. Tài liệu API mô tả rằng nếu index tồn tại nhưng document không tồn tại, response có cấu trúc như trường hợp thành công nhưng HTTP status là `404`; trường `result` có giá trị `not_found`.

**Ý nghĩa nghiệp vụ:** Elasticsearch đã xử lý yêu cầu xóa ở shard được chọn, nhưng không tìm thấy document có ID đó để xóa. Đây không phải bằng chứng rằng cluster hỏng hoặc request JSON sai.

### 4.1. Xóa cùng một ID lần thứ hai

Lần đầu:

```http
DELETE /lab-delete-doc-005/_doc/p002
```

Nếu `p002` tồn tại, response có `result: deleted`, thường HTTP `200`.

Gửi lại:

```http
DELETE /lab-delete-doc-005/_doc/p002
```

Lần thứ hai thường trả `result: not_found`, HTTP `404`.

Đây là hành vi phù hợp với ý nghĩa của thao tác DELETE: trạng thái cuối cùng “document không còn tồn tại” vẫn được giữ. Tuy nhiên, **response của lần đầu và lần sau khác nhau**, vì vậy không nên viết ứng dụng giả định mọi lần xóa lặp lại đều trả HTTP 200.

Nếu API nghiệp vụ muốn thao tác “đảm bảo không còn document” có tính lặp lại và trả cùng một kết quả thành công, tầng ứng dụng có thể xử lý `not_found` như trạng thái đã đạt mục tiêu. Chỉ làm vậy khi hợp đồng API xác định rõ rằng xóa một tài nguyên vốn không tồn tại được xem là thành công; vẫn nên ghi nhận thông tin nếu cần audit.

## 5. Phân biệt ba trường hợp HTTP 404

Không phải mọi `404` đều có cùng nguyên nhân. Cần đọc response body và endpoint đã gọi.

| Request/tình huống | Kết quả điển hình | Cách hiểu |
|---|---|---|
| `DELETE /lab-delete-doc-005/_doc/unknown-id`, index có tồn tại | HTTP `404`, `result: not_found` | Index hợp lệ, không có document tại ID/routing được yêu cầu. |
| `GET /lab-delete-doc-005/_doc/unknown-id`, index có tồn tại | HTTP `404`, `found: false` | Get API không tìm thấy document. |
| `HEAD /lab-delete-doc-005/_doc/unknown-id` | HTTP `404`, không có JSON body | Kiểm tra existence, chỉ dựa vào status. |
| `DELETE /missing-index/_doc/p001` | HTTP `404`, lỗi kiểu `index_not_found_exception` | Đích index không tồn tại. |
| `GET /missing-index/_doc/p001` | HTTP `404`, lỗi index không tồn tại | Không thể kiểm tra document vì index đích chưa có. |

### 5.1. GET theo ID: `found: false`

Gọi:

```http
GET /lab-delete-doc-005/_doc/p001
```

Khi document không còn tồn tại, Get API trả HTTP `404` với response có `found: false`:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "p001",
  "found": false
}
```

Đây là khác biệt quan trọng với lỗi index không tồn tại, vốn có `error.type` như `index_not_found_exception`.

Get API mặc định là **realtime**: nó không phụ thuộc refresh interval để nhìn thấy các thay đổi document theo ID. Điều này khác search API, vốn near real-time.

### 5.2. HEAD: kiểm tra tồn tại mà không cần body

Gọi:

```http
HEAD /lab-delete-doc-005/_doc/p001
```

- HTTP `200`: document tồn tại.
- HTTP `404`: document không tồn tại hoặc đích được truy vấn không tìm thấy tài nguyên.

HEAD không trả JSON body như GET. Đây là lựa chọn phù hợp khi ứng dụng chỉ cần biết có document hay không. Tuy nhiên, nếu sau đó mới xóa, trạng thái có thể thay đổi giữa hai request; **HEAD rồi DELETE không phải một giao dịch nguyên tử**.

### 5.3. Index không tồn tại

Thử:

```http
DELETE /lab-delete-index-missing-005/_doc/p001
```

Response có thể chứa:

```json
{
  "error": {
    "type": "index_not_found_exception",
    "reason": "no such index [lab-delete-index-missing-005]"
  },
  "status": 404
}
```

Không nhầm `index_not_found_exception` với `result: not_found`: trường hợp đầu không có index đích để xử lý; trường hợp sau index có nhưng document không tồn tại.

## 6. DELETE, GET, HEAD và search có thời điểm nhìn thấy khác nhau

Elasticsearch có đặc tính **near real-time search**. Khi Delete API đã xử lý thao tác, Get API theo ID có thể phản ánh thay đổi ngay vì mặc định Get là realtime. Nhưng một truy vấn `_search` có thể chưa thấy thay đổi cho đến đợt **refresh** tiếp theo.

Các lựa chọn của Delete API:

| Tham số `refresh` | Hành vi |
|---|---|
| `false` (mặc định) | Không chủ động refresh. Search nhìn thấy thay đổi theo refresh tự động tiếp theo. |
| `true` | Refresh shard bị ảnh hưởng sau thao tác, để thay đổi hiển thị cho search sớm hơn. |
| `wait_for` | Chờ một lần refresh thích hợp làm thay đổi có thể nhìn thấy trong search. |

Ví dụ:

```http
DELETE /lab-delete-doc-005/_doc/p002?refresh=wait_for
```

Sau khi request hoàn tất:

```http
GET /lab-delete-doc-005/_doc/p002

GET /lab-delete-doc-005/_search
{
  "query": {
    "term": {
      "product_id": "p002"
    }
  }
}
```

Get và search đều dự kiến không còn trả document. Nếu dùng mặc định `refresh=false`, search ngay sau delete có thể còn thấy kết quả cũ trong một khoảng thời gian ngắn, dù Get theo ID đã trả `found: false`.

**Không dùng refresh thủ công sau từng thao tác trong luồng tải cao** nếu không có yêu cầu hiển thị ngay. Refresh quá thường xuyên tạo nhiều segment nhỏ và tăng công việc merge. Khi cần đọc sau ghi trong ứng dụng, cân nhắc `refresh=wait_for` theo đúng nhu cầu nghiệp vụ.

## 7. Xóa document có custom routing

Elasticsearch mặc định dùng hash của `_id` để chọn shard. Nhưng nếu lúc index document ứng dụng đã truyền **custom routing**, các thao tác Get/Delete cần dùng cùng routing value để tới đúng shard.

Ví dụ lập chỉ mục:

```http
PUT /lab-delete-routed-005
{
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "message": { "type": "text" }
    }
  }
}

PUT /lab-delete-routed-005/_doc/order-001?routing=tenant-42
{
  "tenant_id": "tenant-42",
  "message": "Order created"
}
```

Đọc/xóa phải giữ routing:

```http
GET /lab-delete-routed-005/_doc/order-001?routing=tenant-42

DELETE /lab-delete-routed-005/_doc/order-001?routing=tenant-42
```

Nếu gửi:

```http
DELETE /lab-delete-routed-005/_doc/order-001?routing=tenant-99
```

Elasticsearch có thể tìm tới shard khác và trả `not_found`, dù document thật sự tồn tại trên shard được định tuyến bằng `tenant-42`. Nếu mapping đặt `_routing.required: true` mà request không truyền routing, API từ chối thao tác với lỗi `routing_missing_exception`.

Vì vậy khi thấy `not_found` bất ngờ, kiểm tra cả **index, ID và routing**. Sai routing không chứng minh document đã bị xóa.

## 8. Optimistic concurrency: tránh xóa phiên bản mới ngoài ý muốn

Giả sử nhân viên A đọc document sản phẩm ở version cũ. Trong lúc đó, nhân viên B cập nhật giá. Nếu A gửi DELETE mà không kiểm tra phiên bản, A có thể xóa cả document vừa được B cập nhật.

Elasticsearch cung cấp **optimistic concurrency control** qua `if_seq_no` và `if_primary_term`. Get API trả hai metadata này. Khi xóa, gửi lại cặp giá trị đã đọc:

```http
GET /lab-delete-doc-005/_doc/p001
```

Response ví dụ có:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "p001",
  "_seq_no": 12,
  "_primary_term": 3,
  "found": true
}
```

Chỉ xóa nếu document vẫn mang đúng metadata đó:

```http
DELETE /lab-delete-doc-005/_doc/p001?if_seq_no=12&if_primary_term=3
```

Nếu không có thao tác ghi mới giữa hai request, lệnh có thể thành công. Nếu document đã bị update/delete hoặc primary term thay đổi, Elasticsearch trả HTTP `409` với lỗi xung đột phiên bản, thường là `version_conflict_engine_exception`.

| Trạng thái | Ý nghĩa | Cách ứng dụng phản hồi |
|---|---|---|
| `200`, `result: deleted` | Đã xóa đúng phiên bản đọc trước đó. | Xác nhận thao tác. |
| `404`, `result: not_found` | Không có document tại đích/routing hiện tại. | Xử lý theo hợp đồng nghiệp vụ; không mặc định là lỗi hệ thống. |
| `409`, version conflict | Document đã thay đổi sau lần đọc. | Đọc lại, đánh giá quyết định và yêu cầu người dùng xác nhận nếu cần. |

### 8.1. Version và sequence number có gì khác?

`_version` là số phiên bản document phục vụ versioning; `_seq_no` và `_primary_term` là cặp metadata được khuyến nghị cho kiểm soát đồng thời theo thao tác. Trong ứng dụng mới, ưu tiên `if_seq_no` + `if_primary_term` để ràng buộc thao tác xóa với trạng thái đã đọc.

Không lấy một `_seq_no` của document khác hoặc ghép với `_primary_term` tùy ý. Cặp giá trị phải lấy từ **cùng response Get/Index/Update** cho document và index đích tương ứng.

## 9. Xóa theo điều kiện bằng Delete By Query

Khi cần xóa nhiều document thỏa điều kiện, dùng:

```http
POST /<index>/_delete_by_query
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

Khác Delete API theo ID:

- Delete API định danh **một document** qua `_id`.
- Delete By Query tìm tập document theo Query DSL rồi xóa theo từng batch.
- Delete By Query lấy một **snapshot** của dữ liệu khi bắt đầu và dùng internal versioning. Nếu document bị thay đổi giữa lúc lấy snapshot và lúc xóa, có thể xảy ra version conflict.
- Các batch đã xóa thành công **không được rollback** nếu batch sau gặp lỗi.

### 9.1. Kiểm tra tập dữ liệu trước khi xóa

Với lab, thêm một sản phẩm ngừng kinh doanh:

```http
PUT /lab-delete-doc-005/_doc/p003?refresh=wait_for
{
  "product_id": "p003",
  "name": "Loa cũ",
  "category": "audio",
  "active": false
}
```

Trước khi chạy delete by query, dùng cùng điều kiện để xem tập document:

```http
GET /lab-delete-doc-005/_search
{
  "query": {
    "term": {
      "active": false
    }
  }
}

GET /lab-delete-doc-005/_count
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

Sau khi xác nhận đúng tập mục tiêu, mới thực hiện:

```http
POST /lab-delete-doc-005/_delete_by_query?refresh=true
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

Với dữ liệu lab, response có thể chứa:

```json
{
  "took": 35,
  "timed_out": false,
  "total": 1,
  "deleted": 1,
  "batches": 1,
  "version_conflicts": 0,
  "noops": 0,
  "retries": {
    "bulk": 0,
    "search": 0
  },
  "failures": []
}
```

Đây là số liệu minh họa. Hãy đọc:

| Trường | Ý nghĩa |
|---|---|
| `total` | Số document được xử lý theo snapshot/query. |
| `deleted` | Số document xóa thành công. |
| `batches` | Số batch tìm kiếm/xóa đã xử lý. |
| `version_conflicts` | Số xung đột version. |
| `failures` | Lỗi không thể phục hồi được thu thập trong quá trình xử lý. |
| `timed_out` | Có request thành phần bị timeout hay không. |
| `retries` | Số lần retry đối với bulk/search request bị từ chối. |
| `took` | Thời gian toàn thao tác tính bằng mili giây. |

### 9.2. Không có document khớp query khác với lỗi document ID không tồn tại

Nếu query không tìm thấy document nào, Delete By Query có thể trả HTTP `200`, `total: 0`, `deleted: 0`, `failures: []`. Đây là một truy vấn xóa hợp lệ với tập kết quả rỗng, không phải response `404 result: not_found` của Delete API theo ID.

| Tình huống | Delete theo ID | Delete By Query |
|---|---|---|
| ID không tồn tại/index có tồn tại | HTTP `404`, `result: not_found`. | Không có khái niệm một ID cụ thể; query rỗng thường `200`, `deleted: 0`. |
| Index không tồn tại | HTTP `404`, `index_not_found_exception`. | Lỗi index/target tùy tham số và wildcard. |
| Nhiều document khớp | Cần gửi từng ID hoặc Bulk. | Xóa theo batch tất cả document khớp query. |
| Document thay đổi đồng thời | Có thể bảo vệ bằng `if_seq_no`/`if_primary_term`. | Có thể phát sinh version conflict dựa trên snapshot và internal versioning. |

### 9.3. Xử lý version conflict và tác vụ dài

Mặc định Delete By Query dừng khi gặp version conflict. Có thể chọn:

```http
POST /lab-delete-doc-005/_delete_by_query?conflicts=proceed&refresh=true
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

`conflicts=proceed` cho phép tiếp tục và đếm conflict; điều đó **không có nghĩa tất cả document đều đã bị xóa**. Cần xem `version_conflicts`, `deleted`, `failures` và chạy kiểm tra lại tập mục tiêu.

Với thao tác lớn, có thể giới hạn tốc độ qua `requests_per_second`, chia việc bằng `slices`, hoặc chạy bất đồng bộ:

```http
POST /lab-delete-doc-005/_delete_by_query?wait_for_completion=false&requests_per_second=200
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

Khi `wait_for_completion=false`, response trả task ID. Theo dõi bằng Tasks API:

```http
GET /_tasks/<task_id>
```

Delete By Query task có thể được hủy qua Tasks Cancel API. Nếu dùng `slices`, các subtask có thể xuất hiện riêng; kiểm tra trạng thái tổng và từng phần khi cần. Đừng chọn tốc độ hoặc số slice tùy tiện trên cluster đang chịu tải.

**Cảnh báo:** Không chạy `match_all` trên index sản xuất nếu chưa có kế hoạch retention và xác nhận phạm vi. `_delete_by_query` không phải thao tác giao dịch tất cả-hoặc-không; những batch đã xóa thành công vẫn giữ nguyên nếu request dừng giữa chừng.

## 10. Xóa trong Bulk API

Khi có danh sách ID cần xóa, Bulk API giúp gom nhiều thao tác trong một request:

```http
POST /_bulk
{ "delete": { "_index": "lab-delete-doc-005", "_id": "p001" } }
{ "delete": { "_index": "lab-delete-doc-005", "_id": "unknown-id" } }
```

Bulk dùng **NDJSON**: mỗi action là một dòng JSON; action `delete` **không có dòng source theo sau**. Body cần kết thúc bằng newline. Khi gọi curl, dùng `Content-Type: application/x-ndjson` hoặc `application/json`.

Response Bulk thường có HTTP `200` ở cấp request nhưng trường `errors` và từng item có status riêng:

```json
{
  "took": 12,
  "errors": false,
  "items": [
    {
      "delete": {
        "_index": "lab-delete-doc-005",
        "_id": "p001",
        "result": "deleted",
        "status": 200
      }
    },
    {
      "delete": {
        "_index": "lab-delete-doc-005",
        "_id": "unknown-id",
        "_version": 1,
        "result": "not_found",
        "status": 404
      }
    }
  ]
}
```

Đây là ví dụ rút gọn theo response Bulk API: **một delete item có `result: not_found` và status `404` vẫn có thể đi cùng `errors: false`**. Giá trị `errors` không nên được suy ra chỉ bằng cách kiểm tra mọi item có status lớn hơn hoặc bằng 300.

- HTTP `200` ở ngoài chỉ cho biết request Bulk đã được xử lý ở cấp request; vẫn phải đọc từng item.
- `result: not_found` là kết quả riêng của thao tác delete khi ID không có trong index/routing đích. Response Bulk chính thức minh họa trường hợp này với `errors: false`.
- Khi một operation có lỗi thực sự, chẳng hạn `update` một ID không tồn tại và nhận `document_missing_exception`, `errors` sẽ là `true` và item có trường `error`.
- Kiểm tra từng phần tử trong `items`, nhất là `status`, `result` và `error`; không dùng riêng `errors` để kết luận một ID có bị xóa hay không.
- Item delete không tìm thấy vẫn cần được phân biệt với item delete thành công, dù nó không nhất thiết làm `errors` chuyển thành `true`.

Bulk phù hợp khi xóa nhiều ID đã xác định. Nếu chỉ có điều kiện Query DSL, cân nhắc Delete By Query; hai API có semantics khác nhau.

## 11. Xóa document trong data stream

Data stream được thiết kế cho dữ liệu append-only theo thời gian và có các backing index được quản lý. **Không gửi Delete API theo ID trực tiếp tới tên data stream**. Muốn xóa một document cụ thể, phải nhắm tới backing index chứa document đó; hoặc nếu phù hợp với nghiệp vụ, dùng Delete By Query trên data stream.

Điều này khác regular index:

| Đích | Delete theo ID | Delete By Query |
|---|---|---|
| Regular index | Hỗ trợ trực tiếp. | Hỗ trợ. |
| Alias trỏ index hợp lệ | Hỗ trợ theo điều kiện write index/định tuyến. | Hỗ trợ theo target và quyền tương ứng. |
| Data stream | Không hỗ trợ trực tiếp bằng Delete API theo ID. | Có thể nhắm vào data stream. |
| Backing index của data stream | Có thể dùng khi xác định đúng backing index và ID/routing. | Có thể nhắm theo backing index nếu phù hợp. |

Với dữ liệu log/event, thường nên dùng retention policy hoặc lifecycle để xóa backing index đã hết hạn thay vì xóa từng document. Chỉ xóa một document trong backing index khi có yêu cầu nghiệp vụ và đã xác định chính xác index chứa dữ liệu.

## 12. Xóa document không có nghĩa file lập tức được giải phóng

Khi Delete API thành công, Elasticsearch làm document **không còn hợp lệ ở mức logic**. Ở tầng Lucene, segment là bất biến; document cũ được đánh dấu deleted/soft-deleted và dữ liệu vật lý có thể còn tồn tại cho tới khi quá trình merge phù hợp dọn đi.

```text
Trước khi xóa:
  Segment: [p001 live] [p002 live] [p003 live]

Sau DELETE p002:
  Segment: [p001 live] [p002 deleted] [p003 live]

Sau một lần merge phù hợp:
  Segment mới: [p001 live] [p003 live]
  File segment cũ được giải phóng khi không còn được tham chiếu
```

Vì vậy:

- Delete API trả `result: deleted` không có nghĩa disk usage giảm ngay.
- `_count` và search phản ánh document đang sống theo thời điểm refresh.
- `docs.deleted` của Lucene không nhất thiết bằng số thao tác Delete API; còn phụ thuộc update, thời điểm segment và các document nội bộ.
- Merge diễn ra nền và cần dung lượng tạm. Không force merge index đang ghi chỉ vì vừa xóa nhiều document.

Đây là khác biệt giữa **xóa về mặt logic** và **thu hồi dung lượng vật lý**. Khi cần giải phóng disk, hãy xem retention, index lifecycle, segment merge và disk watermark thay vì kỳ vọng một DELETE API trả disk ngay lập tức.

## 13. Bảo mật, quyền và lỗi thường gặp

Khi Elasticsearch Security được bật, Delete API theo ID cần index privilege `delete` (hoặc quyền cao hơn phù hợp). Delete By Query cần quyền đọc để tìm document và quyền xóa/ghi tương ứng. Bulk delete cũng cần quyền delete/write cho target.

| HTTP status / lỗi | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| `200`, `result: deleted` | Document đã được xóa. | Xác nhận theo hợp đồng nghiệp vụ. |
| `404`, `result: not_found` | Index có tồn tại nhưng không tìm thấy ID tại routing đích. | Kiểm tra ID, index và routing; xử lý idempotency nếu phù hợp. |
| `404`, `index_not_found_exception` | Index đích không tồn tại. | Kiểm tra tên index, alias và môi trường. |
| `404`, `found: false` từ GET | Get API không tìm thấy document. | Đây là kết quả truy vấn existence, không phải lỗi cluster. |
| `409`, `version_conflict_engine_exception` | Document đã thay đổi so với cặp sequence number/primary term hoặc version mong đợi. | Đọc lại và đưa ra quyết định mới; không tự retry mù quáng. |
| `400`, `routing_missing_exception` | Mapping yêu cầu routing nhưng request thiếu giá trị. | Gửi đúng routing đã dùng khi index document. |
| `403`, `security_exception` | Credential đã xác thực nhưng thiếu quyền. | Cấp quyền tối thiểu thích hợp hoặc dùng API key phù hợp. |
| `401` | Thiếu hoặc sai thông tin xác thực. | Kiểm tra credential/token. |
| `400`, lỗi request parsing | Endpoint hoặc tham số/body không hợp lệ. | Đọc `error.type`, `error.reason` và kiểm tra URL. |
| `429` hoặc lỗi quá tải | Node/shard tạm thời từ chối hoặc thiếu tài nguyên. | Xem tải, retry có backoff và giới hạn tốc độ. |
| `503` hoặc lỗi shard/primary unavailable | Shard cần thiết chưa sẵn sàng hoặc cluster đang có sự cố. | Kiểm tra shard allocation và cluster health. |

### 13.1. Checklist khi thấy `not_found` bất ngờ

1. Tên index có đúng cluster và environment không?
2. ID có đúng encoding/giá trị và có bị biến đổi ở tầng ứng dụng không?
3. Document đã bị xóa trước đó hay bị ghi vào ID khác?
4. Khi index document có custom routing, delete có dùng đúng routing không?
5. Đích là regular index, alias hay data stream?
6. Đang gọi Delete API, Get API, Bulk hay Delete By Query? Mỗi API có response khác nhau.
7. Nếu thao tác dựa trên dữ liệu đã đọc trước đó, sequence number và primary term có còn mới không?

Không tự động coi `not_found` là lỗi server. Ngược lại, cũng không bỏ qua mọi HTTP `404`: phải phân biệt `result: not_found` với `index_not_found_exception` và các lỗi định tuyến.

## 14. Ví dụ tích hợp Java và Spring Data Elasticsearch

### 14.1. Elasticsearch Java API Client

Với Java API Client, một thao tác xóa theo ID có thể được biểu diễn như sau:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.DeleteResponse;

public DeleteResponse deleteProduct(
        ElasticsearchClient client,
        String productId) throws Exception {

    return client.delete(d -> d
        .index("lab-delete-doc-005")
        .id(productId)
    );
}
```

Đoạn code minh họa API client; cách client xử lý HTTP `404` có thể phụ thuộc phiên bản client và cấu hình transport/error handling. Khi cần phân biệt chính xác `deleted` với `not_found`, hãy kiểm tra response/result hoặc exception được client trả về thay vì giả định mọi response đều là một object thành công.

Để dùng optimistic concurrency:

```java
DeleteResponse response = client.delete(d -> d
    .index("lab-delete-doc-005")
    .id("p001")
    .ifSeqNo(12L)
    .ifPrimaryTerm(3L)
);
```

Cặp `ifSeqNo`/`ifPrimaryTerm` phải lấy từ response Get/Index/Update của chính document đó. Nếu phiên bản đã thay đổi, xử lý conflict theo nghiệp vụ.

### 14.2. Spring Data Elasticsearch

Với repository:

```java
public interface ProductRepository
        extends ElasticsearchRepository<ProductDocument, String> {
}
```

Ứng dụng có thể gọi:

```java
productRepository.deleteById("p001");
boolean exists = productRepository.existsById("p001");
```

Các phương thức repository giúp thao tác thuận tiện, nhưng `deleteById` không phải lúc nào cũng đưa nguyên trạng HTTP status và `result` của Delete API ra hợp đồng service. Nếu logic cần phân biệt **đã xóa** và **không tồn tại**, cần dùng API client/operations phù hợp phiên bản để nhận response cụ thể và xử lý exception.

Ví dụ quy tắc ở tầng service:

```text
DELETE productId
  ├── result=deleted   -> trả trạng thái DELETED
  ├── result=not_found -> trả NOT_FOUND hoặc ALREADY_ABSENT theo hợp đồng
  ├── version conflict -> yêu cầu đọc lại / xử lý đồng thời
  └── lỗi quyền/shard/network -> trả lỗi kỹ thuật thích hợp
```

Không nuốt mọi exception thành “không tồn tại”: lỗi 403, 409, 429 hoặc 503 cần được giữ đúng ý nghĩa để ứng dụng có thể retry, yêu cầu xác nhận hoặc báo vận hành.

## 15. Bài tập thực hành

Thực hiện trên index lab `lab-delete-doc-005`:

**Bài 1 — Xóa thành công.** Gửi `DELETE /lab-delete-doc-005/_doc/p001`. Ghi lại HTTP status và `result`. Sau đó dùng GET kiểm tra.

*Đáp án mong đợi:* nếu document tồn tại, HTTP `200`, `result: deleted`; Get API sau đó trả `found: false`.

**Bài 2 — Xóa ID không tồn tại.** Gửi `DELETE /lab-delete-doc-005/_doc/unknown-id`. Giải thích vì sao đây là HTTP 404 nhưng không nhất thiết là lỗi cluster.

*Đáp án:* index vẫn tồn tại nhưng không có document ở ID/routing đích; response có `result: not_found`.

**Bài 3 — Phân biệt index không tồn tại.** Gửi Delete API vào `missing-index-005`. So sánh `error.type` với `result: not_found`.

*Đáp án:* index không tồn tại trả `index_not_found_exception`; document không tồn tại trong index có sẵn trả `result: not_found`.

**Bài 4 — GET và HEAD.** Kiểm tra một ID đã xóa bằng GET và HEAD. So sánh `found: false` với status 404 không body.

*Đáp án:* GET trả JSON metadata và `found: false`; HEAD chỉ trả status.

**Bài 5 — Refresh.** Ghi/xóa một document không truyền refresh, sau đó gọi Get và Search ngay. Quan sát khác biệt và lặp lại với `refresh=wait_for`.

*Đáp án:* Get theo ID là realtime; Search near real-time có thể chờ refresh tự động nếu không yêu cầu refresh.

**Bài 6 — Routing.** Tạo document với `routing=tenant-42`; thử xóa bằng routing khác. Vì sao response có thể `not_found` dù ID đúng?

*Đáp án:* routing khác chọn shard khác; thao tác không tìm thấy document trên shard được chọn.

**Bài 7 — Concurrent delete.** Đọc `_seq_no`/`_primary_term`, cập nhật document rồi gửi DELETE dùng cặp cũ. Phân tích HTTP 409.

*Đáp án:* thao tác xóa bị từ chối vì document đã thay đổi; cần đọc lại và quyết định mới.

**Bài 8 — Bulk.** Gửi hai delete action, một ID có thật và một ID không tồn tại. Vì sao HTTP request có thể là 200 nhưng `errors: true`?

*Đáp án:* status ngoài áp dụng cho request Bulk; từng item có status riêng. Item không tồn tại có `status: 404`, `result: not_found`.

**Bài 9 — Delete By Query.** Đếm document có `active=false`, xem mẫu, rồi xóa bằng cùng query. So sánh `total`, `deleted` và `version_conflicts`.

*Đáp án:* Delete By Query trả số lượng xử lý theo snapshot và batch; nếu không có document phù hợp, thường `total=0`, `deleted=0`, không có lỗi.

## 16. Tài liệu tham khảo

- [Elastic — Delete a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete): response `deleted`/`not_found`, HTTP status, routing, version và concurrency.
- [Elastic — Get a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-get): Get realtime, response `found` và routing.
- [Elastic — Check a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-exists): HEAD existence check và status 200/404.
- [Elastic — Delete documents by query](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query): snapshot, batches, conflicts, throttling, slicing và task.
- [Elastic — Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk): NDJSON, delete action và kiểm tra lỗi từng item.
- [Elastic — Segment API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-segments): `docs.deleted` và việc merge dọn document đã xóa.
- [Elastic — Force merge API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-forcemerge): merge segment và giải phóng không gian sau xóa.

**Ghi nhớ:** khi xóa một document, hãy đọc cả **HTTP status** và **body**. `result: deleted` xác nhận đã xóa; `result: not_found` cùng HTTP 404 cho biết index tồn tại nhưng ID/routing được yêu cầu không tìm thấy document; `index_not_found_exception` là đích index không tồn tại; còn `409` thường báo xung đột đồng thời. Hiểu đúng những trường hợp này giúp ứng dụng xử lý idempotency, đồng bộ dữ liệu và lỗi vận hành một cách chính xác.
