# Kiểm tra kết quả trước khi chuyển alias hoặc xóa dữ liệu cũ trong Elasticsearch

Một đợt bulk indexing hoặc reindex có thể trả về HTTP 200 nhưng dữ liệu ở index mới vẫn chưa đủ để thay thế index cũ. Một số item có thể lỗi mapping, một số request bị từ chối do quá tải, hoặc các document được cập nhật trong lúc reindex chưa được chuyển sang đích. Nếu chuyển alias quá sớm, ứng dụng có thể đọc thiếu dữ liệu; nếu xóa index cũ ngay sau cutover, đường rollback có thể biến mất.

Bài học thuộc chương **Thao tác hàng loạt** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục và tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Bài này tập trung vào **kiểm chứng kết quả bulk/reindex trước khi chuyển alias hoặc xóa dữ liệu cũ**, từ kiểm tra từng item đến đối soát dữ liệu, xử lý thay đổi đồng thời, cutover và rollback.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao HTTP 200 của Bulk API không chứng minh tất cả item thành công.
2. Đọc kết quả Bulk API và Reindex API, nhận diện lỗi có thể retry và lỗi cần sửa dữ liệu/cấu hình.
3. Kiểm tra trạng thái reindex đồng bộ hoặc tác vụ chạy nền trước khi đánh giá dữ liệu đích.
4. Đối soát mapping, settings, số document, phân bố dữ liệu và document đại diện giữa index cũ và mới.
5. Xử lý document được tạo, cập nhật hoặc xóa trong lúc reindex đang chạy.
6. Thiết kế bộ query nghiệp vụ để kiểm tra index mới trước khi đổi alias.
7. Thực hiện alias cutover nguyên tử và xác minh cả đường đọc lẫn đường ghi.
8. Giữ rollback window và xác định điều kiện đủ an toàn trước khi xóa concrete index cũ.

## 2. Bốn lớp bằng chứng trước migration

Khi chuyển từ `products-v1` sang `products-v2`, cần trả lời bốn câu hỏi độc lập:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Bulk/reindex đã xử lý xong chưa? | Item result, task completion, failures, timeout và retry |
| Dữ liệu đích có đủ và đúng không? | Count, tập ID, so sánh nội dung, phân bố và quy tắc nghiệp vụ |
| Ứng dụng mới có chạy đúng không? | Mapping/query regression, aggregation, quyền, routing và smoke test |
| Có thể chuyển và quay lại an toàn không? | Alias resolution, write target, đồng bộ thay đổi, snapshot và rollback plan |

Một tác vụ có thể kết thúc về mặt kỹ thuật nhưng vẫn có item lỗi hoặc version conflict. Hai index có số document bằng nhau vẫn có thể thiếu document này nhưng thừa document khác. Một alias đổi thành công vẫn có thể trỏ tới index chưa được kiểm tra đủ. Vì vậy cần xem **kết quả xử lý, nội dung dữ liệu và hành vi ứng dụng** là các lớp kiểm tra riêng.

### 2.1. Luồng migration tổng quát

```mermaid
flowchart TD
    A["Xác định nguồn, đích và alias"] --> B["Tạo index đích với mapping/settings"]
    B --> C["Bulk load hoặc reindex"]
    C --> D["Kiểm tra từng item / task failures"]
    D --> E{"Tác vụ hoàn tất sạch?"}
    E -- "Không" --> F["Phân loại lỗi, sửa và chạy lại phần phù hợp"]
    F --> C
    E -- "Có" --> G["Đối soát dữ liệu và query"]
    G --> H{"Dữ liệu và ứng dụng đạt?"}
    H -- "Không" --> F
    H -- "Có" --> I["Catch up thay đổi mới, chốt writer"]
    I --> J["Đổi alias nguyên tử"]
    J --> K["Smoke test, giám sát và giữ index cũ"]
    K --> L{"Hết rollback window và đã backup?"}
    L -- "Chưa" --> K
    L -- "Rồi" --> M["Xóa concrete index cũ theo runbook"]
```

Trong hệ thống đang ghi liên tục, bước **catch up thay đổi mới** phải được thiết kế trước. Reindex đơn thuần không tự đồng bộ mọi cập nhật phát sinh sau khi quá trình quét nguồn bắt đầu.

## 3. Bulk API: HTTP 200 vẫn có thể là thành công một phần

Bulk API nhận nhiều action trong một request. Response cấp ngoài thường chứa `took`, `errors` và mảng `items`. **Mỗi phần tử trong `items` đại diện cho kết quả của một action**, theo đúng thứ tự action được gửi.

Ví dụ:

```http
POST /products-v2/_bulk
{"index":{"_id":"p-101"}}
{"title":"Điện thoại Galaxy S24","category":"dien-thoai","price_vnd":15900000}
{"index":{"_id":"p-102"}}
{"title":"Tai nghe không dây","category":"phu-kien","price_vnd":790000}
{"index":{"_id":"p-103"}}
{"title":"Máy ảnh du lịch","category":"may-anh","price_vnd":"khong-phai-so"}
```

Nếu mapping của `price_vnd` là `long`, item thứ ba có thể bị từ chối vì giá trị không hợp lệ. Elasticsearch vẫn có thể trả HTTP 200 cho toàn bộ Bulk API vì request đã được tiếp nhận và xử lý ở cấp bulk; response item mới cho biết thao tác nào thực sự thành công.

### 3.1. Các trường cần kiểm tra

Response minh họa:

```json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-v2",
        "_id": "p-101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products-v2",
        "_id": "p-102",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products-v2",
        "_id": "p-103",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price_vnd] of type [long]"
        }
      }
    }
  ]
}
```

| Trường | Cách đọc |
|---|---|
| `took` | Thời gian Elasticsearch xử lý request bulk, đơn vị millisecond; không phải toàn bộ thời gian ứng dụng chuẩn bị batch |
| `errors` | `true` nếu có ít nhất một item lỗi được báo; `false` nếu không có item lỗi |
| `items` | Kết quả từng action, theo thứ tự tương ứng với request |
| `status` | HTTP status của từng item, ví dụ 201 tạo mới, 200 cập nhật hoặc kết quả khác tùy action |
| `result` | Kết quả như `created`, `updated`, `deleted` hoặc `noop` khi có |
| `error.type` / `error.reason` | Phân loại và mô tả lỗi item; cần lưu thông tin đủ để sửa và truy vết |

**Không bỏ qua `errors` chỉ vì HTTP status của request là 200.** Ngược lại, `errors=false` cũng mới chứng minh các item trong response không báo lỗi; nó không xác minh dữ liệu đúng nghiệp vụ, mapping đích phù hợp hoặc query production trả đúng kết quả.

### 3.2. Ghép response với action

Ứng dụng cần ghép mỗi phần tử response với action tương ứng theo thứ tự đã gửi. Không giả định response là một map có thể tra theo `_id`, vì bulk có thể chứa nhiều action cùng document hoặc action không có ID rõ ràng trong một số kiểu thao tác.

Khi tạo batch, nên giữ metadata phía client (ID, loại action, nguồn sự kiện, version nghiệp vụ) để khi nhận lỗi có thể biết item nào cần xử lý. Không ghi log nguyên văn document nhạy cảm nếu không có chính sách bảo vệ dữ liệu.

## 4. Phân loại lỗi và chỉ retry phần phù hợp

Retry toàn bộ batch sau một lỗi item có thể ghi lặp, ghi đè hoặc tạo xung đột. Hãy phân loại trước:

| Nhóm lỗi | Ví dụ | Hành động khuyến nghị |
|---|---|---|
| Dữ liệu/mapping không hợp lệ | HTTP 400, `mapper_parsing_exception`, field sai kiểu | Sửa dữ liệu hoặc mapping; không retry nguyên payload không đổi |
| Xác thực/phân quyền | HTTP 401/403 | Sửa credential/role; không retry liên tục |
| Quá tải/từ chối tạm thời | HTTP 429, một số lỗi 503/transport tạm thời | Retry item/batch phù hợp với exponential backoff và jitter |
| Xung đột phiên bản | HTTP 409, version conflict | Đọc trạng thái/version; giải quyết logic cạnh tranh, không retry mù |
| Tài nguyên không tồn tại | HTTP 404, index/alias sai hoặc đã bị xóa | Xác minh đích và cấu hình trước khi gửi lại |
| Lỗi mạng/timeout | Client không nhận được response | Kết quả có thể chưa rõ; đối soát theo ID/idempotency trước khi retry |
| Lỗi ingest pipeline | Processor lỗi hoặc dữ liệu không đạt điều kiện | Kiểm tra pipeline và item failure; chạy lại sau khi sửa |

### 4.1. Exponential backoff cho lỗi 429

Khi Elasticsearch từ chối do áp lực tài nguyên, gửi lại ngay lập tức thường làm tình trạng quá tải nặng hơn. Một chiến lược cơ bản:

```text
delay = min(max_delay, base_delay * 2^attempt)
sleep(random(0, delay))       # full jitter
retry only the rejected items
stop after max_attempts or deadline
```

Ví dụ cấu hình khởi điểm để benchmark: `base_delay = 100 ms`, `max_delay = 5 s`, giới hạn số lần thử và tổng thời gian. Đây chỉ là tham số minh họa; cần đo tải, throughput, timeout và SLA thực tế.

### 4.2. Tính idempotent trước khi retry

- Dùng `_id` ổn định để cùng một thực thể không vô tình tạo nhiều document khác ID.
- `index` với ID ổn định có thể ghi đè trạng thái trước đó; phù hợp khi payload là **snapshot đầy đủ** mới nhất, nhưng nguy hiểm nếu event cũ đến muộn.
- `create` hoặc `op_type=create` phù hợp khi muốn phát hiện ID đã tồn tại; retry sau khi request đầu thành công có thể nhận 409.
- `update`/script có thể không idempotent nếu thực hiện phép cộng, trừ hoặc tăng bộ đếm. Gửi lại có thể áp dụng tác động lần thứ hai.
- Với cập nhật cạnh tranh, cân nhắc `if_seq_no` và `if_primary_term` hoặc version do hệ thống nguồn quản lý.

Timeout không chứng minh server chưa ghi. Nếu response bị mất, hãy kiểm tra trạng thái theo ID/version trước khi gửi lại lệnh có tác dụng phụ.

### 4.3. Không biến lỗi thành công bằng cách bỏ qua

Một pipeline có thể được cấu hình để tiếp tục khi gặp lỗi, nhưng **tiếp tục xử lý không có nghĩa dữ liệu lỗi đã được chấp nhận**. Nếu business rule yêu cầu mọi sản phẩm phải có giá hợp lệ, chỉ cần một nhóm item lỗi mapping cũng có thể làm index đích không đủ điều kiện cutover. Hãy ghi nhận số item lỗi, loại lỗi, nguồn dữ liệu và quyết định xử lý từng nhóm.

## 5. Reindex API: kiểm tra kết quả cấp tác vụ

Bulk thường do ứng dụng chuẩn bị danh sách action; `_reindex` yêu cầu Elasticsearch đọc document từ index nguồn rồi lập chỉ mục vào đích. API có thể chạy đồng bộ hoặc bất đồng bộ.

Tạo index đích và mapping **trước** khi reindex:

```http
PUT /products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}

POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

`_reindex` **không tự sao chép toàn bộ mapping, settings và alias** của nguồn sang đích. Cần tạo index đích với mapping, analyzer, shard/replica, lifecycle và setting mong muốn trước khi chạy. Reindex đọc `_source`; document không có `_source` đầy đủ hoặc có cấu trúc khác yêu cầu cần chiến lược chuyển đổi riêng.

### 5.1. Đọc response Reindex

| Trường | Ý nghĩa cần kiểm tra |
|---|---|
| `took` | Thời gian xử lý |
| `timed_out` | Có hết thời gian theo điều kiện tác vụ hay không |
| `total` | Số document được xử lý/đếm trong phạm vi reindex |
| `created` | Số document tạo mới ở đích |
| `updated` | Số document được cập nhật ở đích |
| `deleted` | Số document xóa trong các trường hợp áp dụng |
| `noops` | Số thao tác được bỏ qua |
| `version_conflicts` | Số xung đột phiên bản |
| `retries.bulk` / `retries.search` | Thông tin retry trong quá trình reindex |
| `throttled_millis` | Thời gian bị throttling |
| `failures` | Các lỗi cụ thể cần xem xét |

Không chỉ nhìn `created`. Nếu đích đã có dữ liệu, một số document có thể được tính là `updated`. Nếu cấu hình cho phép bỏ qua hoặc tiếp tục khi conflict, phải hiểu ý nghĩa của `noops` và `version_conflicts` theo request. Với migration cần dữ liệu chính xác, **không chấp nhận conflict hoặc failure chưa được giải thích**.

Response minh họa cần điều tra:

```json
{
  "took": 12450,
  "timed_out": false,
  "total": 100000,
  "created": 99880,
  "updated": 0,
  "deleted": 0,
  "batches": 100,
  "version_conflicts": 120,
  "noops": 0,
  "failures": []
}
```

`failures` rỗng **không xóa đi ý nghĩa của 120 version conflicts**. Nếu 120 document đó không được chuyển theo logic mong muốn, index đích chưa đạt điều kiện cutover. Cần xác định vì sao có conflict, trạng thái nào mới hơn và cách hòa giải.

### 5.2. Reindex chạy nền

Với tập dữ liệu lớn:

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Elasticsearch trả về `task` ID. Dùng ID thực tế trong response để theo dõi:

```http
GET /_tasks/<TASK_ID>
```

Khi task chưa hoàn tất, response có trạng thái đang chạy và thông tin tiến độ. Khi hoàn tất, kiểm tra `completed`, `response.timed_out`, `response.failures`, `response.version_conflicts` cùng các bộ đếm khác. Không được coi việc nhận task ID là reindex thành công.

Nếu cần dừng task:

```http
POST /_tasks/<TASK_ID>/_cancel
```

Hủy task không tự khôi phục dữ liệu đã ghi vào index đích. Sau khi cancel, cần đánh giá trạng thái đích và quyết định tiếp tục, làm sạch index đích trong môi trường đã xác minh, hay tạo một index đích mới. Không xóa index nguồn để “dọn task”.

### 5.3. Ý nghĩa của `conflicts=proceed`

Một số quy trình reindex có thể dùng `conflicts=proceed` để bỏ qua version conflict và tiếp tục xử lý document còn lại:

```http
POST /_reindex?conflicts=proceed&wait_for_completion=true
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Tùy chọn này chỉ thay đổi cách tác vụ xử lý conflict; nó **không tự giải quyết** conflict hoặc bảo đảm bản mới nhất đã có ở đích. Nếu dùng, cần báo cáo số lượng, xác định document bị bỏ qua và có bước hòa giải riêng trước cutover.

## 6. Tạo index đích đúng trước khi nhập dữ liệu

Một đích nhận đủ document nhưng mapping sai vẫn là một index không đạt yêu cầu. Trước bulk/reindex, hãy kiểm tra:

| Hạng mục | Câu hỏi |
|---|---|
| Mapping | Kiểu field, nested/object, analyzer, multi-fields và dynamic mapping có đúng không? |
| Settings | Số primary shard, replica, refresh interval, routing và index block có phù hợp không? |
| Alias | Đích đã có alias khác trỏ vào chưa? Có write index không? |
| Pipeline | Ingest pipeline có biến đổi hoặc loại bỏ field không? |
| Security | Tài khoản bulk/reindex có đúng quyền nguồn và đích không? |
| Version | Kiểu field/tính năng có tương thích phiên bản cluster và client không? |
| Capacity | Đĩa, heap, CPU, I/O và dung lượng dự phòng có đủ cho migration không? |

API kiểm tra:

```http
GET /products-v1/_mapping
GET /products-v2/_mapping

GET /products-v1/_settings
GET /products-v2/_settings

GET /products-v2/_field_caps?fields=product_id,title,category,price_vnd,updated_at
```

`_field_caps` giúp kiểm tra kiểu field và khả năng search/aggregation trên các index được hỏi. Nếu field cùng tên nhưng kiểu khác nhau giữa index, alias đa index có thể phát sinh lỗi hoặc hành vi không nhất quán.

### 6.1. Không dựa vào dynamic mapping cho migration schema quan trọng

Nếu document đầu tiên chứa `price_vnd` dưới dạng chuỗi, dynamic mapping có thể suy luận kiểu không như mong đợi. Khi document sau gửi số, mapping conflict có thể xảy ra hoặc dữ liệu bị diễn giải không đúng. Định nghĩa mapping đích tường minh trước bulk/reindex, đặc biệt với:

- Tiền, số lượng và ngày giờ.
- `keyword` so với `text`.
- `object` so với `nested`.
- Analyzer, normalizer và multi-fields.
- Geo/vector field có ràng buộc riêng.

### 6.2. Kiểm tra nội dung đã chuyển đổi

Nếu reindex dùng script hoặc ingest pipeline để đổi tên field, chuẩn hóa giá, đổi timezone hoặc bỏ dữ liệu không hợp lệ, cần có test cho từng quy tắc. Hãy so sánh một số document đại diện trước/sau và định nghĩa rõ trường nào được phép khác. Không dùng phép so sánh JSON byte-for-byte nếu thứ tự key, metadata hoặc field dẫn xuất được phép thay đổi.

## 7. Đối soát dữ liệu: count là bước đầu, không phải bằng chứng cuối

Sau khi writer đã được chốt tại cùng một mốc dữ liệu, tác vụ hoàn tất và lỗi đã được xử lý, hãy refresh cả source lẫn destination trước khi chạy các phép kiểm tra dựa trên search. Điều này giúp các phép đối soát nhìn thấy những thay đổi đã được xác nhận ghi nhưng chưa qua refresh:

```http
POST /products-v1/_refresh
POST /products-v2/_refresh
```

Nếu source cũng đang được ghi và cần so sánh chính xác, source và dest phải được chụp tại **cùng một mốc dữ liệu logic** hoặc đã được đóng băng/đồng bộ theo quy trình. So sánh hai index ở hai thời điểm khác nhau có thể cho count lệch dù migration không sai, hoặc count bằng nhau dù document khác nhau.

### 7.1. Đếm document

```http
GET /products-v1/_count
{
  "query": {
    "match_all": {}
  }
}

GET /products-v2/_count
{
  "query": {
    "match_all": {}
  }
}
```

Đối chiếu hai số count:

- Nếu bằng nhau, điều đó chỉ chứng minh **số lượng** ở hai thời điểm kiểm tra bằng nhau.
- Nếu khác nhau, phải tìm nguyên nhân: source thay đổi, lỗi item, filter, document bị xóa, routing, pipeline hoặc reindex chưa đủ.
- Nếu index dùng alias filter hoặc query giới hạn tenant, hãy so sánh cùng phạm vi logic; đếm trực tiếp concrete index và đếm qua alias có thể khác nhau.

`_cat/indices` hiển thị `docs.count` hữu ích cho quan sát nhanh nhưng không nên là bằng chứng duy nhất cho nghiệm thu. Dùng API `_count` với phạm vi và mốc dữ liệu đã xác định.

### 7.2. Đối chiếu phân bố theo thuộc tính

Ví dụ kiểm tra số sản phẩm theo category:

```http
GET /products-v1/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 100
      }
    }
  }
}

GET /products-v2/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 100
      }
    }
  }
}
```

So sánh bucket, `doc_count` và các nhóm nghiệp vụ quan trọng. Với cardinality lớn hơn giới hạn `terms.size`, dùng composite aggregation để duyệt tất cả bucket theo trang; không kết luận hai index giống nhau chỉ từ top 100 bucket. Aggregation `cardinality` là ước lượng, không phải phép đếm ID chính xác tuyệt đối.

Có thể so sánh thêm số document active/inactive, min/max/avg của trường số, phân bố ngày tạo theo tháng, số document thiếu trường bắt buộc và số lượng theo tenant/loại sự kiện. Các phép kiểm tra phải dùng cùng query và cùng định nghĩa nghiệp vụ ở source/dest.

### 7.3. Kiểm tra document theo ID

Với một tập ID đại diện đã chọn:

```http
GET /products-v1/_mget
{
  "ids": ["p-101", "p-102", "p-103"]
}

GET /products-v2/_mget
{
  "ids": ["p-101", "p-102", "p-103"]
}
```

So sánh các field quan trọng: ID nghiệp vụ, title, category, giá, trạng thái, thời điểm cập nhật và field được chuyển đổi. Không chỉ kiểm tra vài document đầu tiên theo thứ tự ngẫu nhiên; hãy chọn mẫu theo các nhóm dữ liệu, edge case và document lớn.

### 7.4. Kiểm tra toàn bộ tập ID khi yêu cầu nghiêm ngặt

Count bằng nhau không phát hiện được trường hợp source thiếu `p-101` nhưng dest lại thừa `p-999`. Với migration yêu cầu đối soát toàn bộ:

1. Dùng field định danh nghiệp vụ ổn định kiểu `keyword` (ví dụ `product_id`) có doc values.
2. Quét ID theo thứ tự ổn định bằng PIT + `search_after` hoặc công cụ export phù hợp.
3. So sánh tập ID ở phía ứng dụng, phát hiện ID thiếu/thừa.
4. Với ID trùng, so sánh hash của các field nghiệp vụ sau khi chuẩn hóa JSON theo cùng quy tắc.
5. Lưu báo cáo số lượng, nhóm mismatch và cách xử lý.

Không mặc định có thể terms aggregation trực tiếp trên trường hệ thống `_id`; trường này không được thiết kế như keyword field thông thường cho mọi aggregation. Nếu cần kiểm tra toàn bộ tập ID, nên có field business key tường minh hoặc duyệt hits bằng cách phù hợp.

### 7.5. So sánh hash có kiểm soát

Một chiến lược có thể tạo hash ở tầng ứng dụng từ các field có ý nghĩa nghiệp vụ:

```text
canonical = normalize({
  product_id,
  title,
  category,
  price_vnd,
  status,
  updated_at
})
digest = SHA-256(canonical)

compare source_digest(product_id)
    with destination_digest(product_id)
```

Quy tắc canonicalization phải thống nhất: xử lý null, timezone, số thập phân, Unicode, thứ tự mảng và field dẫn xuất. Không hash toàn bộ `_source` một cách máy móc nếu index mới chủ ý thêm/bỏ field, thay analyzer hoặc đổi cấu trúc. Hash giúp phát hiện khác biệt, không tự giải thích khác biệt đó đúng hay sai.

## 8. Kiểm tra query nghiệp vụ trên index mới

Count và hash không chứng minh truy vấn ứng dụng hoạt động đúng. Index mới có thể thay đổi mapping, analyzer, nested path, field type, normalizer hoặc routing; vì vậy cần chạy lại **bộ query đại diện**.

| Nhóm | Kiểm tra |
|---|---|
| Full-text | `match`, `multi_match`, analyzer và từ đồng nghĩa |
| Exact/filter | `term` trên keyword, filter theo trạng thái/tenant |
| Range | Giá, ngày, điểm số và ranh giới `gte/lt` |
| Nested | Điều kiện trên cùng phần tử, inner hits và nested aggregation |
| Sort | Giá trị số, ngày, keyword và geo distance |
| Aggregation | Bucket, metric, cardinality và composite pagination |
| Highlight | Đoạn trích, offset và văn bản gốc |
| Routing | Truy vấn có/không có custom routing theo thiết kế |
| Security | Quyền đọc theo role/API key và document scope |
| Pagination | Search_after/PIT, thứ tự ổn định và giới hạn sâu |

Ví dụ smoke test:

```http
GET /products-v2/_search
{
  "size": 5,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "galaxy"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "dien-thoai"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 20000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

So sánh không chỉ HTTP status mà cả số hits, ID, field trả về, thứ tự, aggregation và độ trễ. `_score` có thể khác giữa hai index do số lượng document, term statistics, analyzer hoặc shard distribution thay đổi; cần đánh giá relevance theo tập query và kỳ vọng nghiệp vụ thay vì đòi điểm số tuyệt đối bằng nhau.

## 9. Reindex trong lúc nguồn vẫn có ghi: khoảng trống dữ liệu nguy hiểm

`_reindex` đọc dữ liệu nguồn qua cơ chế tìm kiếm/scroll và ghi sang đích. Nó không phải một giao dịch khóa toàn bộ source trong suốt quá trình. Nếu ứng dụng tiếp tục tạo, sửa hoặc xóa document trong lúc reindex:

- Document được tạo sau khi search context của quá trình reindex được thiết lập có thể không nằm trong tập dữ liệu mà lần quét đó nhìn thấy.
- Document được cập nhật sau khi snapshot tìm kiếm của reindex được thiết lập có thể vẫn được chuyển với trạng thái cũ.
- Document bị xóa ở nguồn sau khi đã được copy có thể vẫn còn ở đích.
- Thứ tự giữa backfill và event mới có thể khiến bản cũ ghi đè bản mới nếu không có versioning/ordering.

Vì vậy **reindex hoàn tất không tự chứng minh source và dest đồng nhất tại thời điểm cutover**.

### 9.1. Chiến lược A — Tạm dừng ghi trong suốt migration

Đây là chiến lược đơn giản về tính đúng đắn, đổi lại có thời gian ngừng ghi:

1. Đặt hệ thống vào maintenance hoặc tạm dừng mọi writer liên quan.
2. Chờ request đang xử lý và hàng đợi ingest được drain.
3. Xác minh source đã ổn định, tạo snapshot nếu quy trình yêu cầu.
4. Chạy bulk/reindex đầy đủ sang đích.
5. Refresh đích, kiểm tra failures, count, ID, nội dung và query.
6. Chuyển alias nguyên tử, xác minh write target mới.
7. Mở lại writer và giám sát.

Phải bao gồm mọi nguồn ghi: API, batch job, CDC consumer, ingest pipeline, scheduled task, integration và tài khoản quản trị. Chỉ dừng web application nhưng quên worker nền vẫn có thể tạo dữ liệu lệch.

### 9.2. Chiến lược B — Backfill online kết hợp CDC/outbox

Với hệ thống cần duy trì ghi liên tục, cần một luồng thay đổi có thứ tự:

```text
T0: bắt đầu capture change events (có watermark/offset)
 |
 +--> Reindex backfill dữ liệu hiện có sang products-v2
 |
 +--> Giữ event phát sinh từ T0 trong stream/queue
 |
 v
Backfill hoàn tất
 |
 v
Replay event từ T0 theo thứ tự/version vào products-v2
 |
 v
Tạm chặn writer hoặc chuyển sang chế độ cutover ngắn
 |
 v
Drain đến watermark cuối, gồm cả create/update/delete
 |
 v
Đối soát lại, chuyển alias, chuyển writer
 |
 v
Resume writer và theo dõi consumer lag
```

Để tránh backfill ghi đè event mới hơn, cần đảm bảo:

- Bắt đầu capture event **trước hoặc đồng thời có kiểm soát** với thời điểm bắt đầu backfill.
- Có sequence/version từ nguồn để nhận biết event mới/cũ.
- Replay event theo thứ tự cho mỗi entity hoặc dùng external version/logic chống ghi cũ.
- Event delete phải được phát và xử lý; chỉ replay create/update không thể làm sạch document đã xóa khỏi nguồn.
- Có thể phát lại event sau lỗi và xác định watermark cuối một cách đáng tin cậy.
- Khi dừng writer ngắn hạn, drain queue đến offset/watermark đã chốt trước khi đổi alias.

Đây là mô hình khái niệm. Nếu không có CDC/outbox đáng tin, hãy cân nhắc cửa sổ tạm dừng ghi hoặc một quy trình đồng bộ chênh lệch có thể kiểm chứng. **Không giả định hai lần reindex liên tiếp tự giải quyết được delete hoặc mọi race condition.**

### 9.3. Hai pha reindex và rủi ro xóa

Chạy lại `_reindex` từ source sang dest với ID ổn định có thể ghi đè document đã tồn tại, nhưng nó **không tự xóa document dư ở dest** nếu document tương ứng đã bị xóa ở source. Nếu chọn chiến lược làm lại toàn bộ sau khi source đã freeze, cần dùng index đích sạch/phiên bản mới hoặc có bước reconciliation delete được kiểm soát.

## 10. Kiểm tra alias trước cutover

Alias là tên logic mà ứng dụng có thể dùng thay cho concrete index. Trước khi chuyển, phải biết chính xác alias hiện trỏ tới đâu và có phải write alias hay không.

```http
GET /_resolve/index/products-current

GET /_alias/products-current

GET /_cat/indices/products-v1,products-v2?v=true&h=health,status,index,docs.count,store.size
```

Kiểm tra:

- `products-current` đang là alias, concrete index hay tên tài nguyên khác.
- Alias đang trỏ tới một hay nhiều index.
- Có `is_write_index` hay không; nếu alias nhiều index, write target phải được xác định rõ.
- Có filter, search routing hoặc index routing trên alias không; cần giữ nguyên nếu nghiệp vụ vẫn cần.
- Có ứng dụng/job nào truy cập trực tiếp `products-v1` thay vì alias không.
- Có data stream hoặc backing index liên quan không; không nhầm alias thường với data stream.

### 10.1. Kiểm tra index đích độc lập

Trước cutover, đích cần được kiểm tra bằng **concrete index name**. Một query qua alias cũ không kiểm chứng được mapping của index mới nếu alias chưa trỏ tới đó. Chạy smoke test trực tiếp trên `products-v2` trước, sau đó mới test lại qua alias sau cutover.

### 10.2. Chuẩn bị write path

Nếu ứng dụng ghi qua alias, cần đặt write index tường minh khi alias trỏ tới nhiều index. Ví dụ:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v2",
        "alias": "products-current",
        "is_write_index": true
      }
    }
  ]
}
```

Đây chỉ là ví dụ thêm alias vào index mới; trong cutover thật cần kết hợp remove/add nguyên tử như phần sau, đồng thời giữ các thuộc tính alias cần thiết. Có thể cân nhắc tham số `require_alias=true` ở API ghi được phiên bản hỗ trợ để tránh ứng dụng vô tình tạo/ghi trực tiếp vào concrete index ngoài ý muốn.

## 11. Chuyển alias nguyên tử

Khi index mới đã đạt kiểm chứng và thay đổi nguồn đã được đồng bộ tới watermark chốt, có thể chuyển alias bằng **một request Aliases API**:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-current"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-current",
        "is_write_index": true
      }
    }
  ]
}
```

Aliases API xử lý các action trong một thao tác cập nhật cluster state, giúp tránh khoảng thời gian alias bị tháo khỏi index cũ nhưng chưa được gắn vào index mới như khi gọi hai request riêng. Response có thể có `acknowledged`; sau đó vẫn phải đọc lại alias để xác minh.

```http
GET /_alias/products-current
GET /_resolve/index/products-current
```

Kết quả mong đợi: alias trỏ tới `products-v2` và có write index như thiết kế. Nếu response không được xác nhận hoặc kết quả đọc lại không đúng, dừng cutover và điều tra cluster state; không tiếp tục xóa index cũ.

### 11.1. Giữ nguyên thuộc tính alias

Nếu alias cũ có filter hoặc routing, hãy tái tạo các thuộc tính cần thiết trong action `add`. Ví dụ:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-current"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-current",
        "is_write_index": true,
        "filter": {
          "term": {
            "is_deleted": false
          }
        }
      }
    }
  ]
}
```

Filter ở đây chỉ là ví dụ minh họa. Không sao chép mù quáng thuộc tính cũ nếu mapping đích đã thay đổi; phải xác minh điều kiện filter vẫn hợp lệ và giữ đúng semantics.

## 12. Smoke test sau cutover

Ngay sau khi đổi alias:

1. Đọc lại `_alias` và `_resolve/index` để xác nhận target.
2. Chạy query đại diện qua **alias**, không chỉ concrete index.
3. Kiểm tra aggregation, filter, sort, highlight và phân quyền.
4. Gửi một thao tác ghi kiểm soát qua alias nếu quy trình cho phép; xác minh document đi vào đúng write index.
5. Kiểm tra writer, bulk consumer, dashboard và API logs.
6. Theo dõi error rate, latency, rejected writes, shard health, refresh và consumer lag.

Ví dụ smoke test đọc qua alias:

```http
GET /products-current/_search
{
  "size": 3,
  "query": {
    "match": {
      "title": "galaxy"
    }
  }
}
```

Nếu được phép tạo một document kiểm tra có ID riêng:

```http
PUT /products-current/_doc/cutover-smoke-001?require_alias=true&refresh=wait_for
{
  "product_id": "cutover-smoke-001",
  "title": "Cutover smoke test",
  "category": "internal-test",
  "price_vnd": 1
}
```

Sau đó xác minh document nằm trong `products-v2`, không nằm trong index cũ. Chỉ dùng thao tác này nếu schema cho phép, đã thống nhất cleanup và có quyền; không đưa dữ liệu thử vào index nghiệp vụ thật mà không có quy trình dọn. Tham số `require_alias` cần được xác minh theo phiên bản/API đang sử dụng.

## 13. Rollback: giữ index cũ không tự giữ dữ liệu mới

Sau cutover, `products-v1` có thể vẫn tồn tại để hỗ trợ rollback. Nhưng nếu writer đã chuyển sang `products-v2`, những thay đổi mới chỉ xuất hiện ở v2. Chỉ đổi alias quay về v1 có thể làm ứng dụng **mất khả năng nhìn thấy dữ liệu phát sinh sau cutover**.

| Chiến lược | Điều kiện | Rủi ro/công việc |
|---|---|---|
| Rollback nhanh trước khi mở writer mới | Chưa có ghi mới vào v2 | Đơn giản hơn; cần cửa sổ kiểm soát rõ |
| Replay thay đổi ngược về v1 | Có CDC/outbox/version và mapping tương thích | Cần xử lý schema ngược, delete và thứ tự |
| Rebuild index cũ từ nguồn chuẩn | Có thể tạo lại v1 hoặc index tương thích từ nguồn | Tốn thời gian; không phù hợp rollback tức thì |
| Dual-write tạm thời | Có cơ chế chống sai lệch và xử lý partial failure | Hai lần ghi không phải giao dịch nguyên tử; cần reconciliation |

Nếu phát hiện lỗi sau cutover:

1. Xác định lỗi ảnh hưởng dữ liệu, query, security hay latency.
2. Nếu cần dừng ghi, gate writer và chốt watermark cuối.
3. Đảm bảo mọi thay đổi phát sinh ở v2 được lưu/replay sang đích rollback hoặc nguồn chuẩn.
4. Xác minh dữ liệu đích rollback đã bắt kịp.
5. Đổi alias nguyên tử về index phù hợp.
6. Chạy smoke test, mở lại writer và ghi nhận sự cố.

**Không xóa index cũ trong rollback window.** Nhưng cũng không giả định giữ index cũ nghĩa là rollback luôn an toàn; dữ liệu mới cần được đồng bộ hoặc tái tạo.

## 14. Điều kiện đủ an toàn trước khi xóa index cũ

Xóa index cũ là bước cuối, không phải phần tự động đi kèm alias cutover. Chỉ xem xét khi:

- Tác vụ bulk/reindex hoàn tất; mọi lỗi, conflict và timeout đã được giải thích/khắc phục.
- Đối soát dữ liệu đạt yêu cầu tại một watermark hoặc mốc dữ liệu xác định.
- Mapping/settings, query regression và smoke test đã đạt.
- Alias và write target đã xác minh; không còn ứng dụng hoặc job phụ thuộc trực tiếp index cũ.
- Writer mới hoạt động ổn định qua rollback window đã quy định.
- Snapshot hoàn tất, có chứa index cần bảo vệ và quy trình restore đã được kiểm thử theo mức độ quan trọng.
- Chủ sở hữu dữ liệu/chính sách retention xác nhận index cũ được phép xóa.
- Tên concrete index đã được xác minh, không phải alias hoặc write backing index của data stream.

### 14.1. Snapshot trước khi xóa

Giả sử repository `ops_repo` đã được đăng ký và kiểm tra quyền truy cập:

```http
PUT /_snapshot/ops_repo/predelete-products-v1-20261129?wait_for_completion=true
{
  "indices": "products-v1",
  "include_global_state": false
}
```

Kiểm tra snapshot:

```http
GET /_snapshot/ops_repo/predelete-products-v1-20261129
```

Chỉ tiếp tục khi snapshot hoàn tất thành công và có đúng index mong muốn. Với hệ thống quan trọng, thử restore sang tên khác và kiểm tra document count, mapping cùng query mẫu. Snapshot không thay thế việc xử lý dữ liệu mới phát sinh sau thời điểm snapshot.

### 14.2. Xóa đúng concrete index

Trước khi xóa, xác minh:

```http
GET /_resolve/index/products-v1
GET /_alias
HEAD /products-v1
```

Sau khi xác định rõ `products-v1` là concrete index cũ được phép xóa, mới thực hiện:

```http
DELETE /products-v1
```

Không dùng wildcard hoặc `_all` trong runbook xóa dữ liệu. Giữ setting bảo vệ thao tác destructive yêu cầu tên tường minh; automation phải dùng allowlist và xác minh đích. Không truyền alias thay cho concrete index để mong Elasticsearch tự chọn tài nguyên.

### 14.3. Trường hợp data stream

Nếu dữ liệu nằm trong data stream, kiểm tra backing indices và write index trước. Không xóa write backing index hiện hành; dùng rollover và lifecycle/retention theo cơ chế phù hợp. Quy trình xóa concrete index cũ của một chuỗi index + alias không thể áp dụng nguyên xi cho data stream.

## 15. Runbook mẫu từ bulk/reindex đến delete

| Gate | Điều kiện pass | Nếu fail |
|---|---|---|
| G0 — Scope | Đúng cluster, source, dest, alias và owner | Dừng; xác minh phạm vi |
| G1 — Destination | Mapping/settings, capacity, security đã kiểm tra | Sửa index đích trước ingest |
| G2 — Load | Bulk item errors = 0 hoặc đã xử lý hết; reindex timeout/failures/conflicts được giải thích | Retry phần phù hợp, sửa dữ liệu |
| G3 — Data parity | Count, ID set, hash/sample và phân bố đạt | Reconcile và chạy lại kiểm tra |
| G4 — Query parity | Query/aggregation/security regression đạt | Sửa mapping/query hoặc rebuild |
| G5 — Catch-up | Writer/CDC đã tới watermark cuối; create/update/delete không còn lag chưa xử lý | Tiếp tục drain, chưa cutover |
| G6 — Cutover | Alias đổi nguyên tử, resolution/write index đúng | Dừng traffic mới, điều tra |
| G7 — Stabilization | Smoke test và metrics ổn định trong rollback window | Rollback có đồng bộ dữ liệu |
| G8 — Retirement | Snapshot/restore, retention, owner approval và concrete index đúng | Giữ index cũ |

### 15.1. Bằng chứng nên lưu trong báo cáo migration

- Cluster/namespace, source index, destination index, alias và thời điểm bắt đầu/kết thúc.
- Request/task ID, số batch, số item thành công/lỗi, loại lỗi và số retry.
- Reindex `total/created/updated/deleted/noops/version_conflicts/failures/timed_out`.
- Count và watermark/offset của source và destination.
- Báo cáo ID thiếu/thừa, hash mismatch và nhóm dữ liệu ngoại lệ.
- Mapping/settings diff, query regression và smoke test result.
- Alias state trước/sau, write index và thời điểm writer chuyển đích.
- Snapshot ID/repository, restore test, người/job thực hiện và retention deadline.

Không đưa password, API key hoặc nội dung document nhạy cảm vào báo cáo. Chỉ lưu dữ liệu cần thiết để audit và tái lập quyết định.

## 16. Lab: mô phỏng kiểm tra trước cutover

Lab dùng cluster **dev/test** và các tên riêng `migration-lab-v1`, `migration-lab-v2`, alias `migration-lab-current`. Nếu một tên đã tồn tại, hãy chọn tên mới thay vì ghi đè hoặc xóa tài nguyên chưa xác minh.

### 16.1. Tạo nguồn và đích

```http
PUT /migration-lab-v1
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}

PUT /migration-lab-v2
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "updated_at": { "type": "date" },
      "migration_version": { "type": "keyword" }
    }
  }
}
```

Mapping đích có thêm field `migration_version` để minh họa schema mới; trường này không bắt buộc trong mọi migration.

### 16.2. Nhập dữ liệu nguồn

```http
POST /migration-lab-v1/_bulk?refresh=wait_for
{"index":{"_id":"p-1"}}
{"product_id":"p-1","title":"Cà phê sữa đá","category":"do-uong","price_vnd":79000,"updated_at":"2026-11-29T08:00:00Z"}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","title":"Điện thoại Galaxy","category":"dien-thoai","price_vnd":15900000,"updated_at":"2026-11-29T08:01:00Z"}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","title":"Tai nghe không dây","category":"phu-kien","price_vnd":790000,"updated_at":"2026-11-29T08:02:00Z"}
```

Kiểm tra `errors` và từng item; sau đó:

```http
GET /migration-lab-v1/_count
```

Kết quả mong đợi là 3 document. Nếu có item lỗi, dừng lab và xử lý trước khi reindex.

### 16.3. Reindex sang đích

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "migration-lab-v1"
  },
  "dest": {
    "index": "migration-lab-v2"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.migration_version = 'v2'"
  }
}
```

Kiểm tra `timed_out=false`, `failures=[]`, `version_conflicts=0` và bộ đếm phù hợp. Sau đó refresh đích:

```http
POST /migration-lab-v2/_refresh

GET /migration-lab-v2/_count
```

### 16.4. Đối soát count và nội dung

```http
GET /migration-lab-v1/_count
GET /migration-lab-v2/_count

GET /migration-lab-v1/_mget
{
  "ids": ["p-1", "p-2", "p-3"]
}

GET /migration-lab-v2/_mget
{
  "ids": ["p-1", "p-2", "p-3"]
}
```

So sánh ID, title, category, price và timestamp. Xác minh trường mới `migration_version` có giá trị đúng ở đích. Chạy query tìm `galaxy` và aggregation theo category trên cả hai index; giải thích khác biệt nếu mapping hoặc nội dung đã thay đổi.

### 16.5. Tạo alias và cutover

Trước tiên gắn alias vào index cũ:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "migration-lab-v1",
        "alias": "migration-lab-current",
        "is_write_index": true
      }
    }
  ]
}
```

Chuyển alias:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "migration-lab-v1",
        "alias": "migration-lab-current"
      }
    },
    {
      "add": {
        "index": "migration-lab-v2",
        "alias": "migration-lab-current",
        "is_write_index": true
      }
    }
  ]
}

GET /_alias/migration-lab-current
GET /migration-lab-current/_search
```

Kết quả mong đợi: alias trỏ tới v2; truy vấn qua alias trả dữ liệu đã đối soát.

### 16.6. Thử rollback trước khi xóa nguồn

Trong lab, khi chưa có dữ liệu mới ghi vào v2, có thể đổi alias trở lại v1 bằng một request remove/add tương tự và xác minh. Sau khi đã ghi thêm vào v2, hãy dừng lại và phân tích vì sao đổi alias đơn thuần có thể làm mất khả năng nhìn thấy document mới. Không dùng lab này để xóa index nghiệp vụ.

## 17. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
HTTP 200 nhưng `errors=true` | Có item lỗi trong bulk | Duyệt toàn bộ `items` và xử lý lỗi |
Reindex hoàn tất nhưng count thấp | Lỗi, filter, thiếu nguồn hoặc conflict | Xem `total/failures/version_conflicts` và ID parity |
Count bằng nhưng kết quả khác | ID thiếu/thừa bù trừ hoặc nội dung khác | So sánh tập ID và hash các field nghiệp vụ |
Mapping mới không có tác dụng | Đích chưa tạo đúng mapping trước reindex | Kiểm tra mapping/settings, tạo đích đúng và chạy lại |
Bulk retry tạo dữ liệu sai | Retry thao tác không idempotent hoặc event cũ | Dùng ID/version và phân loại action |
Alias cutover xong ứng dụng lỗi | Alias filter/routing/write index sai hoặc client dùng concrete index | Đọc alias state và kiểm tra mọi consumer |
Rollback thấy dữ liệu cũ | Write sau cutover chỉ vào v2 | Replay/rebuild thay đổi trước khi quay về v1 |
Delete nhầm index | Dùng wildcard hoặc không xác minh concrete name | Giữ safeguard, allowlist, snapshot/restore |
Snapshot được tạo nhưng restore lỗi | Chưa kiểm tra repository/compatibility/quyền | Thử restore vào tên mới trước khi retirement |
Data stream không xóa được backing index | Đang nhắm write backing index | Kiểm tra data stream và lifecycle/rollover |
Search test sai sau migration | Analyzer, nested, routing hoặc query semantics đổi | Chạy regression queries và đối chiếu mapping |

## 18. Bài tập thực hành

### Bài 1 — Phát hiện bulk partial failure

Tạo index test có `price_vnd: long`. Gửi bulk gồm hai item đúng và một item sai kiểu. Ghi lại HTTP status, `errors`, status từng item và số document thực tế.

**Kết quả mong đợi:** chứng minh HTTP 200 không có nghĩa mọi item thành công; xác định item cần sửa.

### Bài 2 — Phân loại và retry

Tạo tình huống dữ liệu sai mapping, version conflict và lỗi 429 trong môi trường phù hợp hoặc dùng response mẫu. Xây quy tắc retry có backoff, idempotency và giới hạn số lần.

**Kết quả mong đợi:** không retry vô hạn hoặc gửi lại toàn batch một cách mù quáng.

### Bài 3 — Đọc Reindex response

Chạy reindex đồng bộ trên dữ liệu lab, ghi `total`, `created`, `updated`, `noops`, `version_conflicts`, `failures` và `timed_out`. Lặp lại vào đích đã có dữ liệu và giải thích vì sao số `created` thay đổi.

**Kết quả mong đợi:** phân biệt số document xử lý với số document tạo mới và nhận diện conflict.

### Bài 4 — Đối soát count chưa đủ

Tạo hai index có cùng số document nhưng thay một ID ở đích. So sánh count và sau đó đối chiếu toàn bộ ID hoặc một quy trình hash.

**Kết quả mong đợi:** hiểu count bằng nhau không chứng minh tập dữ liệu giống nhau.

### Bài 5 — Kiểm thử thay đổi trong lúc reindex

Trong lab, cập nhật và xóa một document nguồn sau khi backfill bắt đầu. Mô tả vì sao đích có thể giữ trạng thái cũ và đề xuất freeze-writes hoặc CDC catch-up.

**Kết quả mong đợi:** giải thích được race condition và yêu cầu watermark/version.

### Bài 6 — Cutover và rollback

Tạo alias trỏ tới v1, xác minh v2, đổi alias nguyên tử, chạy smoke test rồi mô phỏng rollback. Sau đó ghi thêm document ở v2 và giải thích vì sao rollback cần đồng bộ thay đổi.

**Kết quả mong đợi:** phân biệt thao tác alias với đồng bộ dữ liệu.

### Bài 7 — Quyết định xóa index cũ

Viết checklist chứng minh v1 có thể retire: không còn consumer, snapshot thành công, restore test, hết rollback window, alias đúng và tên concrete index được xác minh.

**Kết quả mong đợi:** không xóa dữ liệu chỉ vì alias đã đổi thành công.

## 19. Câu hỏi tự kiểm tra

1. Vì sao Bulk API có thể trả HTTP 200 nhưng có item thất bại?
2. `errors` và `items` cung cấp hai lớp thông tin gì?
3. Lỗi 429 khác lỗi mapper parsing 400 như thế nào về chiến lược retry?
4. Tại sao retry một thao tác cộng bộ đếm có thể gây sai dữ liệu?
5. Những trường nào trong Reindex response phải kiểm tra trước cutover?
6. `conflicts=proceed` có bảo đảm tất cả document mới nhất đã được chuyển không?
7. Vì sao `_reindex` không tự sao chép mapping/settings/alias?
8. Count bằng nhau có chứng minh ID set và nội dung giống nhau không?
9. Vì sao cần so sánh query/aggregation chứ không chỉ document count?
10. Reindex trong lúc source tiếp tục ghi có thể bỏ sót loại thay đổi nào?
11. CDC/outbox cần watermark và thứ tự/version để giải quyết vấn đề gì?
12. Vì sao delete event phải được đồng bộ sang index đích?
13. Aliases API nguyên tử giúp tránh khoảng trống nào?
14. Nếu alias trỏ nhiều index, cần xác định thuộc tính nào cho write path?
15. Vì sao giữ index cũ không tự đảm bảo rollback không mất dữ liệu mới?
16. Điều kiện nào cần đạt trước khi xóa concrete index cũ?
17. Snapshot hoàn tất khác gì với restore đã được kiểm chứng?
18. Tại sao không dùng wildcard trong lệnh xóa của runbook?
19. Khi xử lý data stream, vì sao cần kiểm tra write backing index?
20. Bằng chứng nào nên lưu lại để audit một lần migration?

## 20. Ghi nhớ

Trước khi chuyển alias hoặc xóa index cũ, phải kiểm tra **từng item bulk**, **toàn bộ kết quả reindex**, **tính đầy đủ và đúng của dữ liệu**, **query nghiệp vụ**, và **các thay đổi phát sinh trong lúc di chuyển**. HTTP 200, task hoàn tất hay count bằng nhau chỉ là một phần bằng chứng; không điều nào đứng riêng đủ để chứng minh migration an toàn.

Alias cutover nên được thực hiện nguyên tử sau khi destination đã được xác minh và đã bắt kịp writer. Sau cutover, giữ index cũ trong rollback window, nhưng phải có kế hoạch đồng bộ dữ liệu mới nếu cần quay lại. Chỉ xóa concrete index cũ sau khi snapshot/restore, ownership, retention, alias references và điều kiện vận hành đều được xác nhận. Quy trình này áp dụng cho bulk ingestion, reindex do đổi mapping/analyzer và migration read model trong ứng dụng Java/Spring Data Elasticsearch.
