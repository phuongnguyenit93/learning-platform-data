# Bulk API với các thao tác index, create, update và delete

## 1. Vì sao cần Bulk API?

Trong chương **Thao tác hàng loạt** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta học cách ghi và thay đổi nhiều document hiệu quả. Elasticsearch phục vụ lập chỉ mục, tìm kiếm toàn văn, phân tích dữ liệu document, Query DSL, relevance scoring, aggregation và vector search. Các chức năng đó đều phụ thuộc vào dữ liệu được nạp đúng và đủ.

Hãy hình dung một cửa hàng trực tuyến vừa nhập 50.000 sản phẩm từ hệ thống ERP. Nếu gửi từng document bằng một HTTP request riêng, ứng dụng phải trả chi phí kết nối, serialization, xác thực và điều phối request lặp đi lặp lại. Bulk API cho phép gửi **nhiều thao tác ghi trong một HTTP request**, giúp giảm overhead và tăng throughput khi được chia lô hợp lý.

Bulk API hỗ trợ bốn thao tác chính:

- **`index`:** tạo document mới hoặc thay thế toàn bộ document nếu ID đã tồn tại.
- **`create`:** chỉ tạo document khi ID chưa tồn tại; nếu đã có thì báo xung đột.
- **`update`:** cập nhật một phần document hoặc chạy script update.
- **`delete`:** xóa document theo ID.

Bulk API không biến một lô thành transaction. Mỗi thao tác có kết quả riêng; một item lỗi không tự rollback các item đã thành công. Vì vậy, ứng dụng phải đọc phản hồi và xử lý từng item.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cấu trúc NDJSON của Bulk API và cách ghép action metadata với dòng dữ liệu.
2. Phân biệt chính xác hành vi của `index`, `create`, `update` và `delete`.
3. Gửi một lô document bằng REST API/cURL và kiểm tra phản hồi.
4. Cập nhật một phần document bằng `doc`, `doc_as_upsert` hoặc `script`.
5. Đọc lỗi theo từng item, xử lý partial failure và thiết kế retry an toàn.
6. Hiểu routing, optimistic concurrency, refresh và ảnh hưởng của kích thước batch.
7. Tích hợp Bulk API vào pipeline ingest hoặc ứng dụng Java/Spring Data Elasticsearch.

## 2. Bulk API hoạt động như thế nào?

Endpoint cơ bản:

```http
POST /_bulk
```

Nếu mọi thao tác cùng ghi vào một index, có thể chỉ định index trên URL:

```http
POST /products/_bulk
```

Một request Bulk dùng **NDJSON (Newline Delimited JSON)**. Mỗi dòng là một JSON object riêng; nội dung không được bọc trong JSON array.

Các action được biểu diễn theo quy tắc:

| Action | Dòng metadata | Dòng tiếp theo |
| --- | --- | --- |
| `index` | `{"index": {...}}` | Document source JSON |
| `create` | `{"create": {...}}` | Document source JSON |
| `update` | `{"update": {...}}` | Update body JSON |
| `delete` | `{"delete": {...}}` | Không có dòng dữ liệu |

Ví dụ một lô gồm bốn thao tác:

```ndjson
{"index":{"_index":"products","_id":"p-101"}}
{"name":"Tai nghe Bluetooth","price":1490000,"category":"audio"}
{"create":{"_index":"products","_id":"p-102"}}
{"name":"Bàn phím cơ","price":890000,"category":"accessories"}
{"update":{"_index":"products","_id":"p-101"}}
{"doc":{"price":1390000}}
{"delete":{"_index":"products","_id":"p-099"}}
```

Request trên có **bảy dòng nội dung** và bốn action. Action `delete` chỉ dùng một dòng metadata, vì vậy không thể mặc định mọi action đều có đúng hai dòng.

### 2.1. Quy tắc định dạng quan trọng

- Mỗi JSON object phải nằm trọn trên một dòng vật lý; không pretty-print một object thành nhiều dòng.
- Không bọc payload trong `[ ]` và không thêm dấu phẩy giữa các object.
- Dòng metadata phải đi ngay trước dòng source/update body của action cần dòng đó.
- Action `delete` không có dòng source.
- Dòng cuối của payload phải kết thúc bằng newline (`\n` hoặc kiểu xuống dòng tương thích như `\r\n`).
- Nên gửi UTF-8 không BOM và dùng `Content-Type: application/x-ndjson`.
- Khi truyền file qua cURL, dùng `--data-binary` để giữ nguyên byte và dấu xuống dòng.

NDJSON là định dạng của **request body**; phản hồi Bulk lại là JSON object thông thường có mảng `items`.

### 2.2. Chọn index ở URL hay trong metadata?

Nếu URL là `POST /products/_bulk`, index mặc định là `products`. Khi đó metadata của action có thể bỏ `_index`:

```ndjson
{"index":{"_id":"p-201"}}
{"name":"Loa Bluetooth","price":790000}
{"delete":{"_id":"p-099"}}
```

Nếu một request cần ghi vào nhiều index, dùng `POST /_bulk` và khai báo `_index` trong metadata của từng action:

```ndjson
{"index":{"_index":"products","_id":"p-301"}}
{"name":"Chuột không dây","price":350000}
{"index":{"_index":"inventory","_id":"stock-p-301"}}
{"sku":"p-301","warehouse":"HCM","quantity":25}
```

Hãy xác định rõ index đích. Nếu index chưa tồn tại, khả năng tự tạo index phụ thuộc cấu hình cluster, quyền và chính sách auto-create; với dữ liệu nghiệp vụ, nên chuẩn bị mapping/index template trước khi ingest.

## 3. Chuẩn bị index thực hành

Tạo index `products-bulk-lab` với mapping rõ ràng để tránh kiểu field bị suy luận từ document đầu tiên:

```http
PUT /products-bulk-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "available": {
        "type": "boolean"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

Các trường có ý nghĩa:

- `sku` và `category` là `keyword` để lọc chính xác, sort hoặc aggregation.
- `name` là `text` để tìm toàn văn; `name.keyword` dùng khi cần so khớp toàn chuỗi hoặc sort.
- `price` là `long`, `stock` là `integer` để truy vấn số.
- `available` là `boolean`.
- `updated_at` là `date`.
- `dynamic: "strict"` giúp lab phát hiện payload chứa field ngoài mapping.

Thêm document ban đầu nếu muốn quan sát sự khác nhau giữa tạo mới và cập nhật:

```http
PUT /products-bulk-lab/_doc/p-100?refresh=wait_for
{
  "sku": "HP-0100",
  "name": "Tai nghe có dây",
  "category": "audio",
  "price": 490000,
  "stock": 20,
  "available": true,
  "updated_at": "2026-11-01T09:00:00Z"
}
```

Nếu index đã tồn tại, kiểm tra mapping trước khi chạy lệnh tạo index. Không xóa index có dữ liệu chỉ để lặp lại lab.

## 4. Action index: tạo mới hoặc thay thế toàn bộ document

Cú pháp metadata:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-101"}}
```

Sau đó là một dòng source chứa **toàn bộ document**:

```ndjson
{"sku":"HP-0101","name":"Tai nghe Bluetooth chống ồn","category":"audio","price":1490000,"stock":12,"available":true,"updated_at":"2026-11-10T10:00:00Z"}
```

Ý nghĩa:

- Nếu `p-101` chưa tồn tại, Elasticsearch tạo document.
- Nếu `p-101` đã tồn tại, nội dung `_source` cũ được thay bằng document mới gửi.
- Các trường cũ không có trong source mới sẽ không còn trong document sau thao tác index.
- Nếu cần cập nhật vài field mà giữ các field khác, dùng action `update`.

Ví dụ Bulk có hai action index:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-101"}}
{"sku":"HP-0101","name":"Tai nghe Bluetooth chống ồn","category":"audio","price":1490000,"stock":12,"available":true,"updated_at":"2026-11-10T10:00:00Z"}
{"index":{"_index":"products-bulk-lab","_id":"p-102"}}
{"sku":"KB-0102","name":"Bàn phím cơ","category":"accessories","price":890000,"stock":5,"available":true,"updated_at":"2026-11-10T10:05:00Z"}
```

Action `index` thường phù hợp khi ứng dụng có **trạng thái document hoàn chỉnh** và muốn ghi đè theo ID xác định.

### 4.1. ID xác định giúp retry dễ dự đoán hơn

Nếu gửi lại action `index` với cùng `_id` và cùng source, document sẽ trở về cùng trạng thái dữ liệu mong muốn (dù metadata phiên bản nội bộ có thể thay đổi). Đây thường là thiết kế dễ retry hơn việc tạo ID ngẫu nhiên mới mỗi lần gửi.

Tuy nhiên, nếu mỗi lần retry sinh ID khác nhau, một document logic có thể bị tạo thành nhiều document trùng nghiệp vụ. Hãy thiết kế ID ổn định từ khóa nguồn hoặc ID nghiệp vụ.

## 5. Action create: chỉ tạo khi ID chưa tồn tại

Cú pháp:

```ndjson
{"create":{"_index":"products-bulk-lab","_id":"p-103"}}
{"sku":"MS-0103","name":"Chuột không dây","category":"accessories","price":350000,"stock":30,"available":true,"updated_at":"2026-11-11T08:00:00Z"}
```

`create` có nghĩa **create-only**:

- Nếu ID chưa tồn tại, document được tạo.
- Nếu ID đã tồn tại, action thất bại với xung đột phiên bản, thường là HTTP status item `409` và lỗi `version_conflict_engine_exception`.
- Source không ghi đè document hiện có.

Điều này hữu ích khi hệ thống yêu cầu phát hiện việc gửi trùng một sự kiện hoặc tạo mới trùng ID. Ví dụ: một event ID chỉ được ingest một lần theo hợp đồng ứng dụng.

### 5.1. Khi nào dùng index, khi nào dùng create?

| Yêu cầu | Chọn action | Lý do |
| --- | --- | --- |
| Đồng bộ trạng thái sản phẩm hiện tại theo ID | `index` | Có thể thay thế toàn bộ trạng thái |
| Tạo document mới và báo lỗi nếu ID đã tồn tại | `create` | Không ghi đè dữ liệu cũ |
| Nhập lại cùng một snapshot có ID ổn định | Thường là `index` | Có thể gửi lại để hội tụ về cùng source |
| Chỉ chấp nhận event một lần theo event ID | Có thể dùng `create` | ID trùng sẽ tạo conflict để ứng dụng xử lý |
| Thay đổi một vài trường, giữ phần còn lại | `update` | Partial update |

Không có action nào tự tạo **unique constraint trên một field tùy ý**. `create` chỉ kiểm tra xung đột theo document ID trong index đích, không ngăn hai document khác ID có cùng `sku`.

## 6. Action update: cập nhật một phần document

Action `update` gồm metadata line và một update body line. Body có thể chứa `doc`, `script`, `upsert` hoặc các tùy chọn update được hỗ trợ.

Ví dụ chỉ cập nhật giá và tồn kho:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-101"}}
{"doc":{"price":1390000,"stock":15,"updated_at":"2026-11-12T10:00:00Z"}}
```

Các field khác như `sku`, `name`, `category` và `available` được giữ lại. Với object lồng nhau, partial update có semantics cập nhật theo cấu trúc object; mảng được gửi trong `doc` thường thay thế giá trị mảng hiện tại chứ không tự nối phần tử. Hãy xác minh hành vi theo cấu trúc document thực tế.

### 6.1. `doc_as_upsert`: update hoặc insert

Nếu document có thể chưa tồn tại, dùng `doc_as_upsert`:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-104"}}
{"doc":{"sku":"HP-0104","name":"Tai nghe gaming","category":"audio","price":1290000,"stock":8,"available":true},"doc_as_upsert":true}
```

Nếu `p-104` tồn tại, phần `doc` được cập nhật; nếu chưa tồn tại, nội dung `doc` được dùng để tạo document mới. Cách này tiện cho đồng bộ trạng thái dạng upsert.

### 6.2. `doc` và `upsert` tách riêng

Khi dữ liệu tạo mới khác với dữ liệu cập nhật, dùng `upsert`:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-105"}}
{"doc":{"stock":18,"updated_at":"2026-11-12T11:00:00Z"},"upsert":{"sku":"HP-0105","name":"Tai nghe văn phòng","category":"audio","price":990000,"stock":18,"available":true}}
```

- Nếu document tồn tại, chỉ cập nhật `stock` và `updated_at`.
- Nếu document chưa tồn tại, tạo document bằng object `upsert`.

Không dùng upsert như cách che giấu dữ liệu đầu vào không hợp lệ; mapping và validation vẫn áp dụng.

### 6.3. Script update: thay đổi dựa trên giá trị hiện tại

Ví dụ tăng tồn kho theo số lượng nhận thêm:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-101","retry_on_conflict":3}}
{"script":{"source":"ctx._source.stock += params.delta","lang":"painless","params":{"delta":5}}}
```

Script chạy trên document hiện tại và tăng `stock` thêm 5. `retry_on_conflict` cho phép thử lại update khi xảy ra version conflict, với số lần retry được giới hạn.

**Cảnh báo:** script tăng số không idempotent. Nếu ứng dụng không biết request trước đã được thực hiện hay chưa và gửi lại toàn bộ action, tồn kho có thể tăng hai lần. Đối với sự kiện tăng/giảm, nên có event ID, cơ chế chống xử lý trùng hoặc lưu dấu đã áp dụng ở tầng nghiệp vụ.

### 6.4. Update có thể tốn hơn index

Update API không sửa vài byte trực tiếp trong segment Lucene. Elasticsearch thực hiện quy trình đọc trạng thái document, áp dụng thay đổi rồi lập chỉ mục phiên bản mới. Với document lớn hoặc update rất thường xuyên, chi phí có thể cao.

Nếu ứng dụng đã có **toàn bộ trạng thái mới**, action `index` có thể là lựa chọn đơn giản và hiệu quả hơn. Nếu chỉ có thay đổi nhỏ và cần giữ các field khác, `update` thuận tiện nhưng cần benchmark.

## 7. Action delete: xóa document theo ID

Cú pháp:

```ndjson
{"delete":{"_index":"products-bulk-lab","_id":"p-103"}}
```

Action `delete` chỉ có một dòng metadata. Không thêm source line sau nó.

Ví dụ kết hợp nhiều loại action:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-106"}}
{"sku":"KB-0106","name":"Bàn phím không dây","category":"accessories","price":790000,"stock":9,"available":true}
{"update":{"_index":"products-bulk-lab","_id":"p-101"}}
{"doc":{"available":false,"stock":0}}
{"delete":{"_index":"products-bulk-lab","_id":"p-102"}}
```

Kết quả của delete:

- Nếu document tồn tại, item thường trả `status: 200` và `result: "deleted"`.
- Nếu ID không tồn tại, item có thể trả `status: 404` và `result: "not_found"`.
- Delete lặp lại không giống một thao tác tạo trạng thái mới: lần sau có thể trả not found. Ứng dụng cần quyết định not-found là kết quả chấp nhận được hay lỗi nghiệp vụ.

Elasticsearch dùng cơ chế xóa trong Lucene và dọn dữ liệu vật lý theo vòng đời segment/merge; không nên kỳ vọng byte của document biến mất ngay khỏi mọi tệp trên đĩa.

### 7.1. Xóa cha-con không tự động cascade

Nếu index dùng join field parent-child, xóa parent không tự động xóa mọi child. Ứng dụng phải tìm và xử lý các child theo routing, rồi đối soát quan hệ. Bulk giúp gom nhiều thao tác nhưng không tạo transaction cascade cho cả nhóm.

## 8. Gửi Bulk request bằng file NDJSON

Tạo file `products-batch.ndjson`:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-201"}}
{"sku":"HP-0201","name":"Tai nghe Bluetooth","category":"audio","price":1490000,"stock":12,"available":true}
{"create":{"_index":"products-bulk-lab","_id":"p-202"}}
{"sku":"KB-0202","name":"Bàn phím cơ","category":"accessories","price":890000,"stock":5,"available":true}
{"update":{"_index":"products-bulk-lab","_id":"p-101"}}
{"doc":{"stock":25,"updated_at":"2026-11-15T09:00:00Z"}}
{"delete":{"_index":"products-bulk-lab","_id":"p-106"}}
```

File có bảy dòng, bốn action. Đảm bảo file kết thúc bằng newline.

Gửi từ Linux/macOS:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@products-batch.ndjson' \
  'http://localhost:9200/_bulk'
```

Gửi từ Windows PowerShell:

```powershell
curl.exe -sS -H "Content-Type: application/x-ndjson" --data-binary "@products-batch.ndjson" "http://localhost:9200/_bulk"
```

Nếu cluster bật security, dùng HTTPS và cơ chế xác thực được cấp. Không tắt bảo mật chỉ để chạy ví dụ và không ghi API key/password vào file NDJSON hoặc shell history.

### 8.1. Gửi trực tiếp tới một index

Nếu mọi action đều thuộc `products-bulk-lab`, có thể dùng:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@products-batch.ndjson' \
  'http://localhost:9200/products-bulk-lab/_bulk'
```

Khi URL đã xác định index mặc định, có thể bỏ `_index` khỏi metadata từng action. Nếu file có action hướng tới nhiều index, dùng `/_bulk` và khai báo đích riêng.

### 8.2. Vì sao dùng `--data-binary`?

`--data-binary @file` gửi nội dung tệp theo dạng binary, giữ nguyên các byte như newline cần cho NDJSON. Nếu cách gửi làm mất newline cuối hoặc thay đổi payload, server có thể báo lỗi parse hoặc lỗi định dạng Bulk.

Không dùng JSON array, không đặt toàn bộ file thành một JSON string có escape newline và không dùng form upload thay cho request body NDJSON.

## 9. Đọc phản hồi Bulk: kiểm tra từng item

Một response thành công có thể có dạng:

```json
{
  "took": 24,
  "errors": false,
  "items": [
    {
      "index": {
        "_index": "products-bulk-lab",
        "_id": "p-201",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products-bulk-lab",
        "_id": "p-202",
        "status": 201,
        "result": "created"
      }
    },
    {
      "update": {
        "_index": "products-bulk-lab",
        "_id": "p-101",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "delete": {
        "_index": "products-bulk-lab",
        "_id": "p-106",
        "status": 200,
        "result": "deleted"
      }
    }
  ]
}
```

Ý nghĩa:

- `took` là thời gian Elasticsearch xử lý request, tính bằng mili giây; không phải toàn bộ latency end-to-end ở phía client.
- `errors` cho biết có item nào thất bại hay không.
- `items` chứa một kết quả cho mỗi action, **theo đúng thứ tự action trong request**.
- Mỗi item có khóa tương ứng `index`, `create`, `update` hoặc `delete`.
- `status` và `result` cho biết kết quả riêng; khi lỗi, item thường có thêm `error`.

**Không được chỉ nhìn HTTP status của request bên ngoài.** Bulk thường có thể trả HTTP 200 dù một số action trong `items` thất bại. Luôn kiểm tra `errors` và duyệt từng item nếu cần biết document nào chưa được ghi.

### 9.1. Ví dụ partial failure

Giả sử một lô có hai thao tác thành công và một thao tác create trùng ID:

```json
{
  "took": 19,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "p-301",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_id": "p-302",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "document already exists"
        }
      }
    },
    {
      "delete": {
        "_id": "p-099",
        "status": 404,
        "result": "not_found"
      }
    }
  ]
}
```

Ví dụ này minh họa hai loại lỗi khác nhau:

- `409`: ID đã tồn tại khi dùng `create`.
- `404`: document đích của delete không tồn tại.

Các item `index` khác vẫn có thể thành công. Không có rollback toàn lô.

### 9.2. Phân loại lỗi trước khi retry

| Dạng lỗi | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `400` / lỗi parse | NDJSON sai, thiếu source line, JSON không hợp lệ | Sửa payload trước khi gửi lại |
| `400` / mapping exception | Sai kiểu dữ liệu hoặc field bị strict từ chối | Sửa dữ liệu/mapping; không retry nguyên trạng |
| `404` | Index/document không tồn tại, tùy action | Xác minh nghiệp vụ; không phải lỗi tạm thời mặc định |
| `409` | `create` trùng ID hoặc xung đột phiên bản | Kiểm tra trùng lặp/concurrency; chọn chiến lược phù hợp |
| `429` | Quá tải hoặc hàng đợi từ chối | Giảm concurrency, backoff có jitter, retry giới hạn |
| `5xx` hoặc timeout | Lỗi hạ tầng, node/shard hoặc request chưa rõ kết quả | Kiểm tra trạng thái, xác minh tính idempotent trước khi retry |
| Request body quá lớn | Lô vượt giới hạn hoặc tiêu thụ tài nguyên quá nhiều | Chia nhỏ batch theo byte và benchmark |

Một request có thể thất bại ở cấp **toàn request** trước khi có mảng `items`, ví dụ payload không parse được. Khi đó cần xử lý request error riêng, không áp logic retry item như thể đã biết item nào thành công.

## 10. Retry an toàn và tính idempotent

**Idempotent** là tính chất gửi lại cùng một yêu cầu không làm thay đổi kết quả nghiệp vụ ngoài ý muốn so với gửi một lần. Bulk có nhiều action với mức an toàn retry khác nhau.

| Action | Hành vi khi gửi lại | Điểm cần chú ý |
| --- | --- | --- |
| `index` cùng `_id` và cùng source | Thường hội tụ về cùng nội dung document | Nếu ID thay đổi mỗi lần, có thể tạo bản ghi trùng |
| `create` cùng `_id` | Lần đầu có thể thành công, lần sau thường `409` | Cần xem conflict là đã xử lý trước đó hay là lỗi |
| `update` đặt giá trị cố định bằng `doc` | Thường hội tụ về cùng giá trị field | Có thể xung đột với cập nhật đồng thời khác |
| `update` dùng script tăng/giảm | Chạy lại có thể áp dụng tác dụng phụ lần nữa | Không retry mù quáng; cần event ID/chống trùng |
| `delete` | Lần đầu xóa, lần sau có thể `404` | Xác định not-found có được coi là thành công theo nghiệp vụ không |

### 10.1. Chỉ retry item thực sự cần retry

Một quy trình retry tốt:

1. Lưu payload gốc cùng chỉ số action, ID nghiệp vụ và index đích.
2. Đọc phản hồi Bulk, tách item thành thành công, lỗi tạm thời và lỗi dữ liệu.
3. Chỉ xây request mới từ những item cần thử lại; giữ nguyên đúng cặp metadata/body.
4. Dùng exponential backoff có jitter, số lần retry tối đa và giới hạn tổng thời gian.
5. Giảm batch hoặc số request đồng thời khi gặp `429`.
6. Đưa lỗi kéo dài vào dead-letter queue/bảng lỗi để xử lý, không bỏ qua âm thầm.
7. Đối chiếu lại trạng thái document sau timeout không rõ kết quả.

Không gửi lại toàn bộ lô một cách mù quáng: các thao tác đã thành công có thể bị thực thi lần nữa; script cộng số có thể tạo tác dụng phụ lặp lại; create có thể sinh conflict mới.

### 10.2. Optimistic concurrency control

Khi nhiều worker cùng cập nhật một document, có thể dùng `if_seq_no` và `if_primary_term` để bảo vệ thao tác dựa trên phiên bản đã đọc:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-101","if_seq_no":12,"if_primary_term":3}}
{"doc":{"stock":18}}
```

Hai giá trị ở ví dụ chỉ là minh họa; ứng dụng phải lấy chúng từ phản hồi đọc document hoặc API phù hợp. Nếu document đã thay đổi sau khi đọc, thao tác có thể bị từ chối với conflict. Cách này giúp tránh ghi đè thay đổi mới hơn bằng một bản cập nhật dựa trên dữ liệu cũ.

Với action `update`, `retry_on_conflict` là một tùy chọn khác cho một số trường hợp. Nó không thay thế việc thiết kế tính idempotent hoặc xử lý xung đột nghiệp vụ.

## 11. Routing, pipeline và metadata theo từng action

Bulk API hỗ trợ nhiều metadata giống các API ghi đơn lẻ. Ví dụ:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-401","routing":"tenant-01"}}
{"sku":"HP-0401","name":"Tai nghe doanh nghiệp","category":"audio","price":1790000}
```

`routing` có ý nghĩa nếu index được thiết kế custom routing hoặc dùng join field parent-child. Khi ghi document con, routing phải tuân thủ quy tắc cùng shard với parent. Không truyền routing đúng có thể khiến truy vấn theo routing hoặc quan hệ không hoạt động như dự kiến.

Một số metadata khác có thể được dùng tùy action và phiên bản:

- `_index`: index đích.
- `_id`: document ID.
- `routing`: routing key.
- `if_seq_no` và `if_primary_term`: optimistic concurrency.
- `version`/`version_type`: versioning theo cơ chế được hỗ trợ.
- `retry_on_conflict`: tùy chọn dành cho update conflict.
- `pipeline`: ingest pipeline khi được cấu hình qua API/metadata phù hợp.

Không phải mọi metadata đều có cùng ý nghĩa hoặc được hỗ trợ cho mọi action. Hãy đối chiếu API reference đúng phiên bản Elasticsearch và thử với một index lab trước khi dùng trong pipeline production.

### 11.1. Ingest pipeline khi nạp hàng loạt

Bulk có thể kết hợp ingest pipeline để chuẩn hóa, bổ sung hoặc biến đổi dữ liệu trước khi lập chỉ mục. Ví dụ pipeline có thể chuyển dữ liệu nguồn thành cấu trúc mapping mong muốn.

Tuy nhiên, pipeline có chi phí CPU và có thể làm tăng thời gian ingest. Nếu mọi document trong batch dùng cùng pipeline, cấu hình request-level thường dễ quản lý; nếu mỗi action có yêu cầu riêng, phải xác minh cách chỉ định pipeline trong phiên bản/client đang dùng.

Pipeline không nên âm thầm thay đổi ID hoặc bỏ mất field quan trọng. Cần kiểm thử dữ liệu đầu vào, đầu ra và lỗi pipeline trước khi tăng batch size.

## 12. Refresh, replica và khả năng sẵn sàng khi Bulk

### 12.1. Refresh không phải điều kiện để ghi thành công

Bulk API có tham số `refresh`:

- `refresh=false` (mặc định thông thường): không yêu cầu refresh ngay vì request.
- `refresh=wait_for`: chờ một lần refresh làm thay đổi trở nên tìm kiếm được.
- `refresh=true`: yêu cầu refresh ngay, có thể tạo thêm segment và làm giảm hiệu năng khi dùng quá thường xuyên.

Ví dụ lab:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@products-batch.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

Dùng `refresh=wait_for` khi cần kiểm tra ngay kết quả trong bài thực hành. Trong pipeline ingest lớn, thường để refresh theo chu kỳ phù hợp thay vì ép refresh cho từng lô nhỏ.

Phải phân biệt **Bulk item ghi thành công** và **document đã nhìn thấy qua search**. Tìm kiếm Elasticsearch là near real-time; ngay sau ghi, Get API có thể đọc được trạng thái mới trong khi search chưa thấy cho tới refresh.

### 12.2. Replica và wait_for_active_shards

Tham số `wait_for_active_shards` có thể kiểm soát số shard copy cần hoạt động trước khi thao tác ghi tiếp tục. Mặc định thường yêu cầu primary shard hoạt động; lựa chọn cao hơn có thể làm request đợi replica.

Đây là quyết định về availability/latency và độ bền theo topology. Nó không thay thế việc kiểm tra kết quả item hoặc cơ chế snapshot. Nếu một node/replica chưa hoạt động, request có thể chờ đến timeout hoặc thất bại tùy điều kiện.

Không tăng yêu cầu active shard một cách máy móc nếu môi trường lab chỉ có một node và replica chưa thể được cấp phát.

## 13. Kích thước batch và concurrency

Bulk API giảm overhead HTTP nhưng **một request quá lớn** có thể gây áp lực lên heap, network, ingest pipeline, indexing buffer, merge và queue. Ngược lại, batch quá nhỏ khiến overhead request chiếm tỷ trọng lớn.

Không có một kích thước tối ưu cố định cho mọi cluster. Nên:

1. Bắt đầu bằng batch vừa phải, đo số document và số byte thực tế.
2. Tăng dần kích thước batch trong môi trường thử nghiệm cho đến khi throughput không cải thiện đáng kể hoặc latency/heap/queue bắt đầu xấu đi.
3. Giới hạn số Bulk request đồng thời; tăng concurrency từng bước và có backpressure.
4. Theo dõi tỷ lệ `429`, rejection, GC, disk I/O, merge và p95/p99 latency.
5. Chia lô theo **byte** chứ không chỉ số document, vì document có kích thước rất khác nhau.
6. Khi batch thất bại, retry có chọn lọc item; không nhân đôi concurrency trong lúc cluster đang quá tải.

### 13.1. Chọn batch theo kích thước byte

Ví dụ: 1.000 document metadata nhỏ có thể nhẹ hơn 100 document chứa mô tả dài, JSON lớn hoặc vector embedding. Số lượng document không phản ánh đầy đủ dung lượng request.

Một chiến lược client có thể flush theo một hoặc nhiều điều kiện:

- Đủ số action.
- Tổng số byte vượt ngưỡng.
- Đã hết thời gian chờ.
- Ứng dụng chuẩn bị dừng hoặc cần flush phần còn lại.

Các ngưỡng phải được đo và cấu hình theo workload. Đừng giữ một batch vô hạn trong RAM của ứng dụng hoặc để producer nhanh hơn cluster mà không có backpressure.

### 13.2. Bulk và số shard

Mỗi action có thể định tuyến tới shard khác nhau. Một lô nhắm tới rất nhiều shard có thể tạo fan-out và công việc điều phối lớn. Số primary shard, routing và phân bố document ảnh hưởng tới hiệu quả ghi.

Nếu dùng custom routing, tránh một routing key quá nóng khiến tất cả document tập trung một shard. Ngược lại, phân phối quá rộng cũng có chi phí. Thiết kế index/shard phải dựa trên tốc độ ingest và kích thước dữ liệu dự kiến.

## 14. Bulk API và Data Streams / Alias

### 14.1. Ghi qua alias

Ứng dụng có thể gửi Bulk tới alias thay vì index vật lý để đổi thế hệ index mà không sửa client. Tuy nhiên, nếu alias trỏ nhiều index, phải cấu hình write index rõ ràng cho thao tác ghi. Với hệ thống cần an toàn, có thể yêu cầu đích là alias bằng tùy chọn `require_alias` được API hỗ trợ, nhằm tránh vô tình tạo index trực tiếp ngoài ý muốn.

Ví dụ path:

```http
POST /products-write/_bulk
```

Ở đây `products-write` cần là alias được cấu hình write index hợp lệ. Bulk không tự chọn index ghi theo quy tắc nghiệp vụ nếu alias mơ hồ.

### 14.2. Data stream có quy tắc ghi riêng

Data stream được thiết kế cho dữ liệu dạng sự kiện append-only. Khi dùng Bulk với data stream, action ghi cần tuân thủ yêu cầu của data stream, thường là `create`. Các thao tác cập nhật/xóa trực tiếp có giới hạn khác với index thông thường; hãy kiểm tra tài liệu API đúng phiên bản trước khi thiết kế pipeline sửa hoặc xóa dữ liệu sự kiện.

Nếu cần thay đổi dữ liệu sự kiện đã ghi, có thể phải dùng API theo truy vấn hoặc thao tác trên backing index theo quy trình quản trị được hỗ trợ. Không coi data stream như một alias thông thường cho mọi action.

## 15. Lỗi thường gặp khi triển khai Bulk

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `The bulk request must be terminated by a newline` | Thiếu newline cuối | Bổ sung LF/CRLF cuối file |
| `Malformed action/metadata line` | Metadata sai JSON hoặc sai action | Kiểm tra từng dòng metadata |
| `Unexpected end of JSON input` | Thiếu source/update body của action | Ghép lại cặp metadata/body |
| `delete` bị parse lỗi sau đó | Có dòng source dư sau delete | Xóa dòng dư; action kế tiếp bắt đầu ngay sau delete |
| `mapper_parsing_exception` | Giá trị không phù hợp mapping | Chuẩn hóa dữ liệu hoặc sửa mapping đích |
| `strict_dynamic_mapping_exception` | Field mới không có trong strict mapping | Thêm field hợp lệ hoặc bỏ field ngoài hợp đồng |
| `version_conflict_engine_exception` | ID đã tồn tại với create hoặc concurrency conflict | Kiểm tra ID/version, retry theo chiến lược |
| `429 Too Many Requests` | Cluster quá tải hoặc queue bị đầy | Giảm batch/concurrency, backoff |
| HTTP thành công nhưng một số item lỗi | Bulk có partial failure | Đọc `errors` và từng `items` |
| Search chưa thấy document mới | Chưa refresh | Chờ refresh hoặc dùng `refresh=wait_for` trong lab |
| Index sai hoặc tự tạo ngoài ý muốn | URL/action metadata/auto-create không đúng | Xác định rõ index, alias, template và quyền |

### 15.1. Quy trình điều tra theo thứ tự

1. Kiểm tra request có đúng Content-Type, newline cuối và NDJSON syntax không.
2. Đếm action và đối chiếu số dòng metadata/source/update.
3. Đọc HTTP-level error; nếu có response Bulk thì kiểm tra `errors`.
4. Duyệt từng `items[i]` và ánh xạ về action nguồn theo thứ tự.
5. Phân loại mapping/data error, conflict, not-found và lỗi tạm thời.
6. Xem cluster health, shard allocation, indexing pressure, thread pool và disk I/O nếu có dấu hiệu quá tải.
7. Chỉ retry các item phù hợp sau khi đã đánh giá tính idempotent.

Không xóa index/volume hoặc tạo lại cluster chỉ để chữa một request Bulk sai định dạng; trước tiên hãy đọc lỗi cụ thể.

## 16. Theo dõi và đo hiệu năng Bulk

Một số API hữu ích:

```http
GET /_cluster/health?pretty
GET /_cat/indices/products-bulk-lab?v
GET /_cat/shards/products-bulk-lab?v
GET /_nodes/stats/indices/indexing,merges,refresh,flush,thread_pool,jvm,fs?pretty
GET /_nodes/stats/indexing_pressure,thread_pool?pretty
```

Các nhóm số liệu cần theo dõi:

| Nhóm | Chỉ số/ý nghĩa |
| --- | --- |
| Ingest throughput | Số document và byte được index mỗi giây |
| Bulk latency | p50/p95/p99 ở phía client và `took` từ server |
| Item errors | Tỷ lệ lỗi theo loại action/status |
| Rejections | Số request/action bị từ chối do quá tải |
| JVM/heap/GC | Áp lực bộ nhớ khi serialize, xử lý và lập chỉ mục |
| Indexing pressure | Bộ nhớ và công việc ghi đang chờ/xử lý |
| Merge | Segment merge, bytes đọc/ghi và thời gian |
| Refresh/flush | Tần suất và chi phí làm dữ liệu hiển thị/commit |
| Disk I/O | Throughput, IOPS, latency và dung lượng trống |
| Shard distribution | Tải ghi có lệch về một số shard/node không? |

Tên metric chi tiết và mức hỗ trợ phụ thuộc phiên bản Elasticsearch. CAT API phù hợp quan sát thủ công; node stats JSON thích hợp cho hệ thống giám sát và phân tích tự động.

### 16.1. Bulk không nên chạy hết công suất bất kể search

Nếu cluster vừa ingest vừa phục vụ truy vấn, tăng throughput ghi có thể làm search latency tăng do CPU, heap, disk I/O và merge cạnh tranh. Hãy đặt giới hạn cho producer, tách lịch ingest nếu cần, hoặc phân bổ tài nguyên/shard phù hợp. Mục tiêu là **throughput bền vững trong SLA**, không phải số document cao nhất trong một lần benchmark.

## 17. Tích hợp Bulk với Java và Spring Data Elasticsearch

Trong ứng dụng Java, có thể dùng Elasticsearch Java API Client hoặc Spring Data Elasticsearch để gom nhiều thao tác. API cụ thể phụ thuộc phiên bản thư viện/server, nhưng quy trình tổng quát vẫn giống REST:

1. Xây từng operation với loại index/create/update/delete, index, ID và routing cần thiết.
2. Serialize payload theo client để tránh tự ghép NDJSON sai định dạng.
3. Gửi batch với giới hạn số action/byte và concurrency.
4. Đọc response của từng operation; không chỉ kiểm tra request-level success.
5. Retry có chọn lọc và backpressure khi cluster trả lỗi tạm thời.
6. Ghi log có cấu trúc, không log toàn bộ document chứa PII hoặc bí mật.

Mã giả:

```java
// Pseudocode: API builder thực tế phụ thuộc phiên bản client.
BulkRequest.Builder bulk = new BulkRequest.Builder();

bulk.operations(op -> op
    .index(idx -> idx
        .index("products-bulk-lab")
        .id("p-501")
        .document(productDocument)
    )
);

bulk.operations(op -> op
    .update(up -> up
        .index("products-bulk-lab")
        .id("p-101")
        .action(action -> action
            .doc(Map.of("stock", 20))
        )
    )
);

// Gửi request bằng Elasticsearch Java API Client,
// sau đó kiểm tra từng item trong response.
```

Đoạn trên minh họa cấu trúc ý tưởng, không phải mã hoàn chỉnh đảm bảo biên dịch cho mọi phiên bản. Với client cụ thể, cần kiểm tra generic type của document, cách xây update action và cách đọc lỗi item theo API version.

Trong Spring Data Elasticsearch, có các API operations/repository và bulk operations tùy phiên bản. Nếu dùng repository để lưu từng entity tuần tự, có thể không tận dụng đầy đủ lợi ích batch. Với ingest lớn, cân nhắc API bulk chuyên dụng, nhưng phải giữ khả năng xem kết quả từng operation.

### 17.1. Kiểm soát ID và routing ở tầng service

Tầng service nên nhận dữ liệu đã chuẩn hóa và biết rõ:

- ID document có ổn định không?
- Dùng `index` hay `create`?
- Có custom routing hoặc quan hệ parent-child không?
- Update có idempotent không?
- Khi một item lỗi, có thể retry riêng item đó không?
- Dữ liệu có PII cần che khi log không?

Không để từng controller tự ghép chuỗi NDJSON bằng nối string. Dùng serializer/client builder đã được kiểm tra, và quản lý mapping/index template như một phần của triển khai.

## 18. Bài lab tổng hợp

Lab sử dụng index `products-bulk-lab` đã tạo ở mục 3. Nếu đã chạy một số ví dụ trước, kiểm tra trạng thái hiện tại để hiểu vì sao `create` có thể xung đột hoặc delete có thể trả not found.

### Bước 1 — Tạo một lô hỗn hợp

Tạo file `bulk-practice.ndjson`:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-601"}}
{"sku":"HP-0601","name":"Tai nghe du lịch","category":"audio","price":1190000,"stock":10,"available":true}
{"create":{"_index":"products-bulk-lab","_id":"p-602"}}
{"sku":"KB-0602","name":"Bàn phím văn phòng","category":"accessories","price":650000,"stock":15,"available":true}
{"update":{"_index":"products-bulk-lab","_id":"p-601"}}
{"doc":{"stock":12,"updated_at":"2026-11-20T10:00:00Z"}}
{"delete":{"_index":"products-bulk-lab","_id":"p-100"}}
```

### Bước 2 — Gửi và phân tích phản hồi

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-practice.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

Đối chiếu bốn phần tử trong `items`:

- `index p-601`: tạo mới hoặc thay thế toàn bộ source.
- `create p-602`: chỉ thành công nếu ID chưa tồn tại.
- `update p-601`: thay đổi stock và updated_at, giữ các field còn lại.
- `delete p-100`: kết quả phụ thuộc document p-100 còn tồn tại hay không.

### Bước 3 — Xác minh trạng thái document

```http
GET /products-bulk-lab/_doc/p-601
GET /products-bulk-lab/_doc/p-602
GET /products-bulk-lab/_count
```

Kiểm tra `p-601.stock` là 12, `p-601.name` vẫn còn và `p-602` tồn tại. Nếu `p-100` bị xóa thành công, Get API cho ID này sẽ trả not found.

### Bước 4 — Cố ý tạo partial failure

Gửi lại cùng action `create` cho `p-602`:

```ndjson
{"create":{"_index":"products-bulk-lab","_id":"p-602"}}
{"sku":"KB-0602","name":"Bàn phím khác","category":"accessories","price":700000,"stock":3,"available":true}
```

Kết quả dự kiến là item conflict `409` vì ID đã tồn tại. Kiểm tra document cũ vẫn còn với nội dung ban đầu. Đây là minh họa vì sao `create` khác `index`.

### Bước 5 — Thử lỗi mapping

Gửi một field không được khai báo:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-603"}}
{"sku":"HP-0603","name":"Tai nghe thử nghiệm","category":"audio","price":"không rõ","unexpected_field":"x"}
```

Do `price` là `long` và mapping strict không cho field lạ, action có thể thất bại. Đọc object `error` trong item để xác định nguyên nhân; không retry nguyên payload cho đến khi sửa dữ liệu/mapping.

### Bước 6 — Thử update upsert

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-604"}}
{"doc":{"sku":"HP-0604","name":"Tai nghe thể thao","category":"audio","price":1090000,"stock":7,"available":true},"doc_as_upsert":true}
```

Nếu `p-604` chưa tồn tại, document được tạo. Gửi lại cùng update với cùng giá trị `doc` sẽ giữ trạng thái field như mong muốn, khác với script tăng số.

### Bước 7 — Ghi kết quả thực nghiệm

| Thao tác | Kết quả item | HTTP status item | Điều đã quan sát |
| --- | --- | ---: | --- |
| Index p-601 | … | … | … |
| Create p-602 | … | … | … |
| Update p-601 | … | … | … |
| Delete p-100 | … | … | … |
| Create trùng p-602 | … | … | … |
| Index sai kiểu p-603 | … | … | … |
| Update upsert p-604 | … | … | … |

Không điền số liệu dự đoán vào báo cáo kết quả thực nghiệm; hãy ghi đúng phản hồi từ cluster đang chạy.

## 19. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — Chuyển thao tác đơn thành Bulk

Một pipeline cần:

1. Tạo sản phẩm `p-701`.
2. Chỉ tạo sản phẩm `p-702` nếu ID chưa tồn tại.
3. Cập nhật tồn kho `p-701`.
4. Xóa sản phẩm `p-699`.

Hãy viết NDJSON đầy đủ và đếm số dòng. Giải thích vì sao action delete không có dòng body.

### Bài tập B — Chọn action đúng

Chọn `index`, `create` hay `update` cho các tình huống:

- Đồng bộ snapshot sản phẩm hoàn chỉnh theo SKU.
- Nhập event chỉ được chấp nhận một lần theo event ID.
- Tăng bộ đếm mỗi khi nhận sự kiện.
- Sửa giá nhưng giữ nguyên tên, mô tả và tồn kho.
- Tạo document nếu chưa có, nếu có thì thay đổi một vài trường.

Với mỗi lựa chọn, mô tả rủi ro khi request timeout và được retry.

### Bài tập C — Partial failure

Một Bulk gồm 100 action, response có `errors: true`; 96 action thành công, 2 action `429`, 1 action sai mapping `400` và 1 action create trùng ID `409`.

Hãy thiết kế cách phân loại và retry. Vì sao không nên gửi lại cả 100 action?

### Bài tập D — Update concurrency

Hai worker cùng đọc document tồn kho 10. Worker A đặt thành 12; worker B đặt thành 8 dựa trên dữ liệu cũ. Hãy giải thích cách `if_seq_no`/`if_primary_term` giúp phát hiện ghi đè cạnh tranh và vì sao `retry_on_conflict` không thay thế quy tắc nghiệp vụ.

### Bài tập E — Batch tuning

Một hệ thống ingest liên tục, khi tăng số Bulk request đồng thời thì throughput ban đầu tăng nhưng sau đó xuất hiện `429` và search p95 tăng mạnh.

Hãy đề xuất cách đo và điều chỉnh batch size, byte/request, concurrency, backoff, refresh, merge và disk I/O. Chỉ ra vì sao mục tiêu không phải là gửi nhiều request nhất có thể.

### Câu hỏi ghi nhớ

1. Bulk API có dùng JSON array không? Vì sao?
2. `index` khác `create` thế nào khi ID đã tồn tại?
3. Vì sao `update` cần thêm một dòng body, còn `delete` thì không?
4. Bulk HTTP 200 có đảm bảo mọi item thành công không?
5. Khi `errors: true`, ứng dụng nên đọc trường nào và ánh xạ lỗi ra sao?
6. `doc_as_upsert` khác `upsert` riêng thế nào?
7. Vì sao script tăng tồn kho có thể không an toàn nếu retry mù quáng?
8. `refresh=wait_for` khác `refresh=true` ra sao?
9. Vì sao batch size phải cân nhắc byte thay vì chỉ số document?
10. Custom routing ảnh hưởng tới việc chọn shard như thế nào?
11. Bulk có transaction rollback toàn lô không?
12. Vì sao `create` conflict không phải lúc nào cũng là lỗi hệ thống?
13. Khi nào nên dùng `if_seq_no` và `if_primary_term`?
14. Vì sao cần kiểm tra mapping và index template trước khi chạy ingest lớn?

**Ghi nhớ:** Bulk API giúp gửi nhiều thao tác ghi trong một request, nhưng mỗi action vẫn có semantics và kết quả riêng. `index` thay thế toàn bộ source theo ID, `create` chỉ tạo mới, `update` thay đổi document hiện có hoặc upsert theo cấu hình, còn `delete` chỉ cần metadata line. Muốn Bulk vận hành tin cậy, hãy tạo NDJSON đúng định dạng, dùng ID/routing nhất quán, đọc lỗi từng item, retry có kiểm soát và điều tiết batch/concurrency theo sức khỏe cluster.
