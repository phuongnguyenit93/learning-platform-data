# Quy ước đặt tên index, document ID và đường dẫn tài nguyên

## 1. Vì sao cách đặt tên ảnh hưởng trực tiếp đến REST API?

Trong Elasticsearch, một yêu cầu REST thường chứa **tên tài nguyên** ngay trong đường dẫn URL. Chỉ một ký tự sai ở tên index, nhầm giữa index vật lý và alias, hoặc thiếu một phần của document ID cũng có thể khiến ứng dụng ghi vào sai nơi, tìm không thấy dữ liệu hoặc vô tình tạo index mới.

Ví dụ, ứng dụng quản lý sản phẩm có thể gửi:

```http
PUT /shop-products-v1/_doc/sku-1001
{
  "sku": "sku-1001",
  "name": "Bàn phím cơ",
  "price": 1290000
}
```

Trong đó:

- `shop-products-v1` là tên index đích.
- `_doc` là đoạn đường dẫn cố định của API document.
- `sku-1001` là document ID (`_id`).
- JSON là nội dung document (`_source`) được Elasticsearch lưu và lập chỉ mục tùy mapping.

Tên tài nguyên là một phần của **hợp đồng giữa client và Elasticsearch**. Khi hệ thống phát triển thêm index theo phiên bản, nhiều môi trường, nhiều tenant, alias, data stream hoặc ứng dụng Java/Spring, một quy ước rõ ràng giúp giữ API ổn định và giảm lỗi vận hành.

Bài học thuộc phần **REST API** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Phạm vi tập trung vào cách định danh index và document khi lập chỉ mục, tìm kiếm toàn văn, dùng Query DSL, aggregation và vector search; các chủ đề mapping, shard, bảo mật và Java/Spring được đưa vào khi có liên hệ trực tiếp với cách đặt tên và xây dựng URL.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Áp dụng các ràng buộc tên index mà Elasticsearch kiểm tra và phân biệt chúng với quy ước nội bộ của dự án.
2. Thiết kế tên index, alias, data stream và document ID dễ mở rộng, dễ vận hành.
3. Đọc và tạo đúng đường dẫn REST cho index, document, search, alias và các API quản trị phổ biến.
4. Chọn document ID do ứng dụng quản lý hoặc ID tự sinh theo ngữ nghĩa cập nhật và chống ghi trùng.
5. Tránh nhầm lẫn giữa tên index logic, tên index vật lý, `_id`, trường nghiệp vụ và custom routing.

## 2. Các tài nguyên có tên trong Elasticsearch

Trước khi đặt tên, cần xác định **thực thể nào đang được đặt tên**.

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Concrete index (index vật lý) | `shop-products-v1` | Chứa document, mapping, settings và các shard thực tế. |
| Index alias | `shop-products-read` | Tên logic trỏ đến một hay nhiều index; có thể chuyển đích mà client không đổi URL. |
| Data stream | `logs-shop-api-prod` | Tên logic cho chuỗi dữ liệu theo thời gian, có các backing index do hệ thống quản lý. |
| Backing index | Tên nội bộ được Elasticsearch sinh cho data stream | Chứa dữ liệu vật lý của data stream; ứng dụng thường giao tiếp qua tên data stream. |
| Document ID (`_id`) | `sku-1001` | Định danh một document trong phạm vi index. |
| Field nghiệp vụ | `sku`, `tenant_id` | Thuộc tính trong `_source`; có mapping và được dùng trong Query DSL. |
| Index template | `shop-products-template` | Mô tả quy tắc áp dụng settings, mappings, aliases cho những index khớp mẫu. |

Một document thường được xác định bằng cặp **(concrete index, `_id`)**. Đừng hiểu `_id` là khóa duy nhất toàn cluster: hai index khác nhau có thể chứa document cùng ID. Nếu dùng custom routing, việc định tuyến còn ảnh hưởng nơi cần tìm document.

### Sơ đồ đường đi của tên logic

```text
Ứng dụng Java / Spring / REST client
                |
                | GET /shop-products-read/_search
                v
       Alias: shop-products-read
                |
                v
     Index vật lý: shop-products-v1
                |
                +-- Shard 0: (_id=sku-1001, _source={...})
                +-- Shard 1: (_id=sku-1002, _source={...})

Ghi: PUT /shop-products-write/_doc/sku-1001
                |
       Alias: shop-products-write
                |
                v
     Index vật lý đang nhận ghi
```

Alias **không tự tạo bản sao dữ liệu**. Nó điều hướng các thao tác đến tài nguyên đích. Khi alias trỏ nhiều index, thao tác search có thể tìm trên toàn bộ các index đó; thao tác ghi cần xác định được **một write index**.

## 3. Quy tắc hợp lệ của tên index

Elasticsearch tự kiểm tra các ràng buộc khi tạo index. Với các phiên bản Elasticsearch hiện đại, tên index phải tuân theo những quy tắc sau:

| Ràng buộc kỹ thuật | Ví dụ |
|---|---|
| Chỉ dùng chữ thường; tên chứa chữ hoa bị từ chối. | `Shop-Products` sai; `shop-products` đúng. |
| Không chứa các ký tự `\`, `/`, `*`, `?`, `"`, `<`, `>`, `|`, khoảng trắng, dấu phẩy (`,`), dấu thăng (`#`) hoặc dấu hai chấm (`:`). | `shop/products`, `shop products`, `shop:products` sai. |
| Không bắt đầu bằng `-`, `_` hoặc `+`. | `_products`, `-products` sai. |
| Không được là đúng `.` hoặc `..`. | `.` sai. |
| Không vượt quá **255 byte UTF-8**; giới hạn tính theo byte, không phải số ký tự. | Tên rất dài có dấu Unicode có thể chạm giới hạn sớm. |
| Tên bắt đầu bằng dấu chấm có mục đích đặc biệt, bị hạn chế/không khuyến nghị cho index ứng dụng thông thường. | Tránh tự tạo `.shop-products`. |

**Quy ước dự án nên chặt hơn mức Elasticsearch cho phép:** dùng chữ thường ASCII `a-z`, số `0-9` và dấu gạch ngang `-`; đặt chữ cái ở đầu, giới hạn độ dài hợp lý, giữ tên mô tả rõ đối tượng. Cách làm này giúp URL, log, mã cấu hình, công cụ CI/CD và quy tắc quyền truy cập đơn giản hơn.

Ví dụ:

| Tên | Đánh giá | Giải thích |
|---|---|---|
| `shop-products-v1` | Nên dùng | Ngắn, có domain và phiên bản mapping. |
| `shop-orders-000001` | Nên dùng khi quản lý theo generation | Có hậu tố số phù hợp với quy ước rollover. |
| `logs-shop-api-prod` | Nên dùng cho nhóm sự kiện | Cho biết loại dữ liệu, nguồn và môi trường. |
| `products_v1` | Hợp lệ về ký tự, tùy quy ước | Dấu gạch dưới ở giữa thường dùng được, nhưng nhóm nên chọn một kiểu thống nhất. |
| `PRODUCTS` | Không hợp lệ | Chứa chữ hoa. |
| `products 2026` | Không hợp lệ | Chứa khoảng trắng. |
| `_products` | Không hợp lệ | Bắt đầu bằng dấu gạch dưới. |
| `products*` | Không hợp lệ để tạo index | `*` chỉ có ý nghĩa làm wildcard ở một số API đọc/chọn mục tiêu. |

**Phân biệt quan trọng:** một wildcard như `shop-products-*` có thể là biểu thức tìm **nhiều index đã tồn tại** trong `_search`, nhưng không phải tên index vật lý được tạo bởi `PUT /<index>`.

## 4. Xây dựng quy ước tên cho dự án thực tế

Không có một mẫu tên duy nhất bắt buộc cho mọi ứng dụng. Nhóm phát triển cần xác định các phần của tên và ghi thành quy ước chung.

Một mẫu dễ hiểu cho index nghiệp vụ là:

```text
<domain>-<entity>-v<schema-version>

shop-products-v1
shop-orders-v2
crm-customers-v1
```

Nếu quản lý nhiều generation cho cùng một schema:

```text
<domain>-<entity>-v<schema-version>-<generation>

shop-products-v1-000001
shop-products-v1-000002
```

Trong mẫu trên, `v1` là **phiên bản cấu trúc dữ liệu do đội dự án quy định**, còn `000001` là số thứ tự index vật lý. Elasticsearch không tự hiểu ý nghĩa `v1`; hậu tố generation tăng theo rollover khi cấu hình phù hợp.

### Có nên đưa môi trường, tenant và ngày tháng vào tên?

- **Môi trường:** chỉ thêm `dev`, `staging`, `prod` khi nhiều môi trường thực sự dùng chung cluster hoặc khi quy tắc quản trị cần phân tách bằng tên. Nếu các môi trường có cluster riêng, tên ổn định giữa chúng thường dễ triển khai hơn.
- **Tenant:** có thể dùng `tenant-a-products` khi có yêu cầu cô lập theo index. Với nhiều tenant nhỏ, tạo index cho từng tenant dễ gây quá nhiều shard, metadata và chi phí vận hành; cân nhắc chia sẻ index với `tenant_id` và cơ chế phân quyền thích hợp.
- **Thời gian:** tên như `logs-app-2026.11.29` có thể hữu ích ở hệ cũ chia index theo ngày. Với log và metric hiện đại, thường nên xem xét **data stream** và lifecycle thay vì tự lập tên index mỗi ngày.
- **Phiên bản schema:** chỉ thay đổi khi cần quản lý các thế hệ mapping hoặc quy trình reindex; tránh tăng version chỉ vì một thay đổi nhỏ không ảnh hưởng cấu trúc.

Không đưa mật khẩu, token, email, thông tin cá nhân hoặc dữ liệu nhạy cảm vào tên index/alias. Tên tài nguyên dễ xuất hiện trong log truy cập, URL, chỉ số giám sát và thông báo lỗi.

### Tên alias nên diễn đạt ý định sử dụng

`shop-products-read` và `shop-products-write` là hai tên logic rõ nhiệm vụ:

- `shop-products-read` phục vụ search; có thể trỏ nhiều index trong giai đoạn chuyển đổi.
- `shop-products-write` trỏ đến index nhận ghi; client không cần biết tên concrete index hiện tại.

Với ứng dụng CRUD đơn giản, có thể dùng một alias `shop-products` khi alias chỉ trỏ một index. Khi mở rộng sang nhiều index, cần quy định lại đường ghi và chỉ định `is_write_index`.

**Lưu ý:** một index alias trỏ nhiều index mà không có write index phù hợp sẽ không nhận yêu cầu ghi. Nếu alias chỉ trỏ **một** index, Elasticsearch có thể tự coi index ấy là write index; vẫn nên khai báo rõ `is_write_index` cho hệ thống dự kiến mở rộng.

## 5. Document ID: khóa nào dùng để định danh document?

Elasticsearch có trường metadata `_id` cho mỗi document. `_id` được dùng bởi các API lấy, cập nhật, xóa theo ID và truy vấn `ids`. Nó có thể do client chỉ định hoặc do Elasticsearch tự sinh.

### 5.1. ID do ứng dụng tự chọn

Ví dụ sản phẩm có SKU bất biến `sku-1001`:

```http
PUT /shop-products-v1/_doc/sku-1001
{
  "sku": "sku-1001",
  "name": "Bàn phím cơ",
  "price": 1290000
}
```

Trong trường hợp này, index và ID xác định document đích. Gửi lại `PUT` với cùng index và ID thường **ghi đè/chỉ mục lại** nội dung document theo ngữ nghĩa Index API; vì thế phù hợp khi muốn ánh xạ một thực thể nghiệp vụ với một document tìm kiếm.

Nên chọn ID do ứng dụng kiểm soát khi:

1. Document tương ứng một thực thể trong PostgreSQL/MySQL hoặc dịch vụ nguồn.
2. Pipeline đồng bộ có thể gửi lại cùng event do retry và cần dễ xử lý trùng lặp.
3. Ứng dụng thường xuyên GET/UPDATE/DELETE một thực thể theo ID đã biết.
4. Cần đối soát dữ liệu giữa hệ nguồn và Elasticsearch.

Tuy nhiên, dùng `PUT` cùng ID **không tự động** bảo vệ khỏi event cũ đến muộn hoặc lost update. Khi có nhiều writer, kết hợp versioning hoặc optimistic concurrency control; khi dữ liệu xuất phát từ database, xem xét thứ tự sự kiện và version từ nguồn.

### 5.2. ID do Elasticsearch sinh tự động

Nếu không có khóa ổn định hoặc chỉ cần chèn bản ghi mới, Elasticsearch có thể sinh ID khi gửi:

```http
POST /shop-events-v1/_doc
{
  "@timestamp": "2026-11-29T12:00:00Z",
  "event_type": "product_viewed",
  "product_id": "sku-1001"
}
```

Phản hồi có trường `_id` do Elasticsearch tạo. Cần lưu ID này ở nơi thích hợp nếu sau đó muốn thao tác lại theo ID. Nếu client retry lệnh `POST` do mất phản hồi mà không có cơ chế chống trùng, hệ thống có thể tạo thêm document mới. Vì vậy ID tự sinh phù hợp với nhiều luồng append-only, nhưng không mặc nhiên bảo đảm idempotency.

### 5.3. Tạo mới mà không cho ghi đè

Khi ID đã có và yêu cầu nghiệp vụ là “tạo lần đầu, trùng thì báo lỗi”, dùng Create API:

```http
PUT /shop-products-v1/_create/sku-1001
{
  "sku": "sku-1001",
  "name": "Bàn phím cơ",
  "price": 1290000
}
```

Hoặc dùng Index API với `op_type=create`. Nếu document cùng ID đã tồn tại trong index đích, Elasticsearch trả `409 conflict` thay vì ghi đè.

### 5.4. Độ dài, ký tự và an toàn URL

Giới hạn kỹ thuật của `_id` là **512 byte**. Đây là byte, không phải số ký tự; một chuỗi Unicode dài có thể vượt giới hạn sớm. Dù nhiều ký tự có thể dùng làm ID, **quy ước nên chọn ID ngắn, ổn định và an toàn khi đi vào URL**.

Khuyến nghị:

- Ưu tiên UUID/ULID hoặc khóa nghiệp vụ dạng ASCII không chứa ký tự phân tách URL, ví dụ `order-01J4K8TP9R`.
- Tránh dùng URL nguyên vẹn, chuỗi chứa `/`, `?`, `#`, khoảng trắng hoặc dữ liệu nhạy cảm làm ID trực tiếp.
- Nếu ID bắt buộc chứa ký tự đặc biệt, cần **percent-encode đúng từng path segment**, không ghép URL bằng nối chuỗi thô. Proxy, gateway và web framework có thể xử lý dấu gạch chéo đã mã hóa khác nhau; ID an toàn URL thường ít lỗi hơn.
- Nếu cần sort hoặc aggregation theo mã nghiệp vụ, lưu thêm field `keyword` riêng. `_id` không được hỗ trợ như một trường thông thường để sort/aggregation/script.

Ví dụ:

| Khóa nguồn | Đề xuất `_id` | Nhận xét |
|---|---|---|
| SKU `SKU-1001` | `sku-1001` | Chuẩn hóa nhất quán chữ hoa/chữ thường ở phía ứng dụng. |
| UUID `5d3f1e...` | Giữ nguyên UUID canonical | Dễ liên kết với nguồn dữ liệu. |
| Event chỉ thêm mới | Auto-generated ID hoặc event UUID | Chọn theo nhu cầu chống trùng khi retry. |
| Đơn hàng tenant A mã 1001, tenant B mã 1001 | `tenant-a:1001` và `tenant-b:1001` hoặc ID toàn cục | Tránh va chạm ID nếu cùng index; không nhúng bí mật trong ID. |

**Phạm vi duy nhất:** `_id=sku-1001` trong `shop-products-v1` và `_id=sku-1001` trong `shop-products-v2` là hai document của hai index khác nhau. Khi search qua alias trỏ nhiều index, dựa vào cả `_index` và `_id` để hiểu chính xác hit.

## 6. Phân biệt `_id`, `id`, `_index` và `_source`

Các trường bắt đầu bằng dấu gạch dưới trong phản hồi REST có thể là **metadata** của Elasticsearch, khác với dữ liệu JSON do ứng dụng gửi.

```http
GET /shop-products-v1/_doc/sku-1001
```

Ví dụ phản hồi minh họa (giá trị `_version`, `_seq_no` và `_primary_term` phụ thuộc trạng thái thực tế):

```json
{
  "_index": "shop-products-v1",
  "_id": "sku-1001",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "sku": "sku-1001",
    "name": "Bàn phím cơ",
    "price": 1290000
  }
}
```

| Trường | Ý nghĩa |
|---|---|
| `_index` | Index vật lý chứa hit/document; khi đọc qua alias, tên này có thể khác alias đã dùng. |
| `_id` | Metadata ID của document do Elasticsearch quản lý. |
| `_source` | Nội dung JSON gốc của document (nếu lưu `_source`), ví dụ `sku`, `name`, `price`. |
| `id` | Chỉ là field nghiệp vụ nếu ứng dụng tự đưa vào `_source`; không tự đồng bộ với `_id`. |
| `_seq_no` và `_primary_term` | Metadata hỗ trợ kiểm soát ghi đồng thời có điều kiện. |

Ví dụ nguồn có `"id": "123"` không có nghĩa API tự lấy `123` làm `_id`. Ngược lại, gửi `PUT /.../_doc/123` không tự thêm `"id": "123"` vào `_source`. Nếu nghiệp vụ cần cả hai, ứng dụng phải chủ động thiết kế.

## 7. Cách đọc đường dẫn REST API

Elasticsearch dùng HTTP method, path, query string, header và JSON body. Các mẫu thường gặp:

```text
https://<host>:<port>/<target>/_doc/<id>?<query-parameters>
       |                     |       |   |
    Endpoint               Target  API  ID

Target thường là index, alias hoặc data stream (tùy API).
```

Trong các ví dụ Dev Tools bên dưới, ký hiệu `<index>`, `<id>`, `<target>` là **placeholder để giải thích**; khi chạy phải thay bằng tên thật và bỏ dấu ngoặc nhọn. Dev Tools cho phép viết trực tiếp dòng `GET /...` hoặc `PUT /...`; khi gọi HTTP thực tế từ Java/curl cần URL của cluster và xác thực phù hợp.

### 7.1. API cấp index

| Method và đường dẫn | Chức năng |
|---|---|
| `PUT /<index>` | Tạo concrete index, có thể kèm settings/mappings/aliases. |
| `HEAD /<index>` | Kiểm tra index/target tồn tại theo ngữ nghĩa API. |
| `GET /<index>` | Xem cấu hình/tổng quan index. |
| `GET /<index>/_mapping` | Xem mapping. |
| `GET /<index>/_settings` | Xem settings. |
| `DELETE /<index>` | Xóa index; thao tác phá hủy dữ liệu, phải xác nhận đúng đích. |
| `GET /_cat/indices?v` | Liệt kê index theo dạng dễ đọc; hữu ích khi vận hành. |

### 7.2. API document

| Method và đường dẫn | Chức năng |
|---|---|
| `PUT /<index>/_doc/<id>` | Index document với ID cụ thể; có thể tạo hoặc thay thế. |
| `POST /<index>/_doc` | Index document và để Elasticsearch sinh ID. |
| `PUT /<index>/_create/<id>` | Chỉ tạo nếu ID chưa tồn tại; trùng thì conflict. |
| `GET /<index>/_doc/<id>` | Lấy document theo ID. |
| `HEAD /<index>/_doc/<id>` | Kiểm tra sự tồn tại của document theo ID. |
| `POST /<index>/_update/<id>` | Cập nhật một phần document hoặc chạy script update. |
| `DELETE /<index>/_doc/<id>` | Xóa document theo ID. |

**Không nhầm `_doc` với document type.** Các API hiện đại đã bỏ mapping type tùy chọn như `product`, `order`; `_doc` là đoạn endpoint cố định. Mẫu cũ `/my-index/my-type/123` không phải cấu trúc nên dùng cho Elasticsearch 8/9.

### 7.3. API truy vấn, aggregation và tìm kiếm

| Method và đường dẫn | Chức năng |
|---|---|
| `GET /<target>/_search` hoặc `POST /<target>/_search` | Tìm kiếm bằng Query DSL; có thể kèm aggregation/sort. |
| `GET /<target>/_count` | Đếm số document khớp truy vấn. |
| `POST /<target>/_bulk` | Nhiều thao tác document trong một yêu cầu; body là NDJSON. |
| `POST /_msearch` | Nhiều yêu cầu search trong một body NDJSON. |
| `GET /_alias/<alias>` | Xem alias và các index mà alias trỏ tới. |
| `POST /_aliases` | Thêm, gỡ hoặc chuyển alias theo danh sách action. |
| `GET /_data_stream/<name>` | Xem data stream và metadata liên quan. |

Phạm vi của tham số `<target>` phụ thuộc API. Nhiều API search hỗ trợ danh sách cách nhau bằng dấu phẩy hoặc wildcard, ví dụ:

```http
GET /shop-products-*,shop-orders-*/_search
{
  "query": {
    "match_all": {}
  }
}
```

Ngược lại, **Get document API** cần một đích xác định; không thể dùng wildcard để truy xuất chính xác một `_id`. Một alias trỏ nhiều index có thể dùng cho search, nhưng không nên dùng như đích GET document theo ID khi alias không giải được về một index cụ thể.

### 7.4. Method, query string và body có ý nghĩa khác nhau

Ví dụ:

```http
PUT /shop-products-v1/_doc/sku-1001?refresh=wait_for&routing=tenant-a
Content-Type: application/json

{
  "sku": "sku-1001",
  "name": "Bàn phím cơ",
  "tenant_id": "tenant-a"
}
```

- `PUT`: phương thức yêu cầu.
- `shop-products-v1`: tên tài nguyên đích.
- `_doc/sku-1001`: API document và ID trong path.
- `refresh=wait_for`, `routing=tenant-a`: **query parameters** điều khiển hành vi.
- `Content-Type: application/json`: kiểu nội dung khi gọi bằng HTTP client.
- JSON body: dữ liệu được index; không chứa các tham số `refresh` hay `routing` trừ khi ứng dụng thực sự muốn lưu chúng làm field nghiệp vụ.

Trong Dev Tools, thường không cần viết dòng `Content-Type` riêng; công cụ tự gửi request đúng cách. Khi dùng curl hoặc HTTP client, hãy thiết lập header. Đối với Bulk API, body là NDJSON với newline phân tách hành động và dữ liệu; không gửi một JSON array thông thường.

## 8. Thực hành: tạo index, alias và document bằng REST

Ví dụ sau mô phỏng hệ thống sản phẩm. Có thể chạy từng lệnh trong Kibana Dev Tools trên cluster thử nghiệm. Chỉ sử dụng các tên mới nếu muốn giữ dữ liệu hiện có.

**Bước 1 — Tạo index vật lý với mapping và hai alias:**

```http
PUT /shop-products-v1
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "price": {
        "type": "long"
      },
      "tenant_id": {
        "type": "keyword"
      }
    }
  },
  "aliases": {
    "shop-products-read": {},
    "shop-products-write": {
      "is_write_index": true
    }
  }
}
```

**Bước 2 — Ghi qua alias dành cho ghi với ID ổn định:**

```http
PUT /shop-products-write/_doc/sku-1001?refresh=wait_for
{
  "sku": "sku-1001",
  "name": "Bàn phím cơ không dây",
  "price": 1290000,
  "tenant_id": "tenant-a"
}
```

`refresh=wait_for` được dùng để bài thực hành có thể tìm thấy document khi request ghi trả về, thay vì phụ thuộc vào thời điểm refresh định kỳ.

**Bước 3 — Lấy theo ID qua alias đọc và chạy Query DSL:**

```http
GET /shop-products-read/_doc/sku-1001

GET /shop-products-read/_search
{
  "query": {
    "match": {
      "name": "bàn phím"
    }
  }
}
```

Kết quả `_search` có các hit, mỗi hit chỉ rõ `_index` (ở ví dụ này là `shop-products-v1`) và `_id` (`sku-1001`). Kết quả relevance scoring của `match` phụ thuộc analyzer và mapping, không chỉ vào tên tài nguyên.

**Bước 4 — Cập nhật một phần qua đúng đường dẫn:**

```http
POST /shop-products-write/_update/sku-1001?refresh=wait_for
{
  "doc": {
    "price": 1190000
  }
}
```

**Bước 5 — Kiểm tra alias, mapping và index vật lý:**

```http
GET /_alias/shop-products-read

GET /_alias/shop-products-write

GET /shop-products-v1/_mapping

GET /_cat/indices/shop-products-v1?v
```

Trong ứng dụng thật, tài khoản ghi cần quyền trên tài nguyên tương ứng. Alias không thay thế cơ chế phân quyền Elasticsearch. Khi dùng alias lọc, cần nhớ filter của alias áp dụng cho các truy vấn Query DSL, **không tự động áp dụng như quy tắc bảo vệ cho GET theo ID**; bảo vệ dữ liệu tenant phải được thiết kế bằng cơ chế quyền và routing phù hợp.

## 9. Khi đổi mapping hoặc triển khai index phiên bản mới

Một lý do quan trọng để tách tên index vật lý và tên alias là ứng dụng có thể tiếp tục gọi `shop-products-read`/`shop-products-write` khi chuyển từ `shop-products-v1` sang `shop-products-v2`.

Quy trình vận hành ở mức khái niệm:

1. Tạo `shop-products-v2` với mapping mới.
2. Nạp hoặc reindex dữ liệu từ nguồn chính/phiên bản cũ; nếu ứng dụng vẫn ghi, phải xử lý những thay đổi phát sinh trong thời gian copy.
3. Đối soát document count, dữ liệu mẫu và truy vấn cần thiết.
4. Khi v2 đã sẵn sàng, chuyển alias bằng một yêu cầu `POST /_aliases`.
5. Theo dõi ứng dụng trước khi quyết định xóa index cũ.

Ví dụ thao tác chuyển alias **sau khi** v2 đã tạo, nạp đủ và sẵn sàng:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "shop-products-v1",
        "alias": "shop-products-read"
      }
    },
    {
      "add": {
        "index": "shop-products-v2",
        "alias": "shop-products-read"
      }
    },
    {
      "remove": {
        "index": "shop-products-v1",
        "alias": "shop-products-write"
      }
    },
    {
      "add": {
        "index": "shop-products-v2",
        "alias": "shop-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Các cập nhật alias trong một API được áp dụng như một thao tác cập nhật metadata thống nhất; cần kiểm tra phản hồi lỗi của từng action và trạng thái cuối cùng. **Đổi alias không tự đồng bộ dữ liệu** từ v1 sang v2. Nếu còn thay đổi nghiệp vụ trong lúc reindex, phải có phương án chặn/catch-up/dual-write đúng nghiệp vụ để tránh mất cập nhật.

### Khi nào dùng generation và rollover?

Với index cần rollover theo kích thước, tuổi hoặc số document, đặt index vật lý dạng `shop-orders-000001`, `shop-orders-000002` có thể thuận tiện. Alias write sẽ trỏ generation hiện tại. Nếu alias read và alias write là hai tên khác nhau, cần bảo đảm alias read được cập nhật để tìm cả dữ liệu ở generation mới, hoặc dùng chính sách data stream thích hợp.

Đừng tự giả định rằng rollover trên write alias sẽ tự động cập nhật mọi alias đọc khác.

## 10. Data stream: tên logic cho chuỗi sự kiện

Với log, metric và các sự kiện chỉ thêm mới theo thời gian, Elasticsearch cung cấp **data stream**. Client chủ yếu thao tác bằng tên data stream, chẳng hạn `logs-shop-api-prod`, còn các backing index được Elasticsearch quản lý.

Ví dụ:

```http
GET /_data_stream/logs-shop-api-prod

GET /logs-shop-api-prod/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "now-1h"
      }
    }
  }
}
```

Hai lệnh trên giả định data stream đã được tạo bằng index template phù hợp. Data stream yêu cầu document có `@timestamp` theo mapping phù hợp; việc tạo data stream cần template khai báo `data_stream`. Đừng cố thao tác trực tiếp vào backing index bằng tên suy đoán từ generation: định dạng tên backing index là chi tiết triển khai.

Khác với index CRUD thông thường, data stream được thiết kế chủ yếu cho dữ liệu **append-only**. Việc cập nhật/xóa document cụ thể thường phải xác định backing index hoặc dùng những API update/delete by query phù hợp. Nếu hệ thống thường xuyên ghi đè cùng `_id`, index alias có write index thường dễ phù hợp hơn.

## 11. Routing và định danh trong hệ thống nhiều tenant

Theo mặc định, Elasticsearch sử dụng giá trị định danh để quyết định shard đích theo thuật toán routing nội bộ. Ứng dụng cũng có thể truyền custom `routing` cho một số kiểu index và API.

```http
PUT /shop-products-v1/_doc/tenant-a-sku-1001?routing=tenant-a
{
  "sku": "sku-1001",
  "tenant_id": "tenant-a",
  "name": "Bàn phím cơ"
}

GET /shop-products-v1/_doc/tenant-a-sku-1001?routing=tenant-a
```

Khi đã ghi với custom routing, các thao tác GET/UPDATE/DELETE theo ID về sau phải dùng đúng routing để tìm đến shard chứa document. Dùng routing khác có thể dẫn tới document not found hoặc tình trạng trùng `_id` ở các shard khác nhau. Vì vậy không nên ngầm coi `_id` cộng tên index là đủ cho mọi thiết kế có custom routing.

Trong ứng dụng nhiều tenant, cách đặt tên index, khóa tenant, routing và phân quyền phải được xem xét cùng nhau. **Chỉ đưa `tenant_id` vào ID hoặc routing không tạo cơ chế bảo mật**; client không tin cậy vẫn có thể gửi ID/routing khác nếu quyền không được kiểm soát.

## 12. Sử dụng tên tài nguyên an toàn trong Java/Spring

Khi dùng Java API Client, nên truyền tên index và ID dưới dạng tham số typed API, để thư viện xử lý cấu trúc request và mã hóa đúng thay vì tự nối chuỗi URL.

Ví dụ minh họa với Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;

// client: ElasticsearchClient đã được cấu hình.
// product: Java object có các field phù hợp mapping của index.
String indexAlias = "shop-products-write";
String documentId = "sku-1001";

var writeResult = client.index(r -> r
    .index(indexAlias)
    .id(documentId)
    .document(product)
    .refresh(Refresh.WaitFor)
);

var getResult = client.get(r -> r
    .index("shop-products-read")
    .id(documentId),
    Product.class
);

if (getResult.found()) {
    Product loaded = getResult.source();
    System.out.println(loaded);
}
```

`Product` là class/record nghiệp vụ do ứng dụng định nghĩa. Mã minh họa giả định client, serializer và model đã được cấu hình. Trong Spring Data Elasticsearch, cùng các ý tưởng được thể hiện qua `@Document(indexName = "...")`, repository hoặc `ElasticsearchOperations`; cần kiểm tra cách phiên bản Spring Data hiện tại xử lý alias, index creation, refresh policy và routing.

Khuyến nghị lưu tên alias vào cấu hình ứng dụng:

```yaml
search:
  elasticsearch:
    products:
      read-index: shop-products-read
      write-index: shop-products-write
```

Các tên trên là ví dụ cấu hình của **ứng dụng**, không phải thiết lập mặc định có sẵn trong Elasticsearch hoặc Spring Boot. Với pipeline sự kiện/đồng bộ, chọn document ID theo khóa nguồn và duy trì cách chuẩn hóa giống nhau ở cả producer, consumer và job reindex.

## 13. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng thường gặp | Hướng kiểm tra |
|---|---|---|
| `invalid_index_name_exception` | Tên index chứa chữ hoa, ký tự cấm hoặc bắt đầu bằng ký tự không hợp lệ | Kiểm tra ràng buộc ở mục 3, byte UTF-8 và giá trị cấu hình thực tế. |
| `index_not_found_exception` | Sai index, alias chưa tạo hoặc ứng dụng trỏ nhầm môi trường | Xem `GET /_alias/<alias>`, `GET /_cat/indices?v`, kiểm tra template và namespace. |
| GET document trả `found:false` | Sai ID/index, sai routing hoặc document không tồn tại | Đối chiếu `_index` và `_id` từ phản hồi ghi; dùng routing giống lần ghi. |
| API ghi qua alias báo không xác định được write index | Alias trỏ nhiều index nhưng không có `is_write_index` đúng | Kiểm tra `GET /_alias/<alias>` và danh sách đích. |
| Create API trả `409` | Đã có document trùng ID trong đích | Quyết định tạo ID mới, bỏ qua trùng hoặc chuyển sang update/index tùy nghiệp vụ. |
| Search thấy bản ghi trùng sau khi đổi index | Alias read cùng lúc trỏ các index có bản sao cùng document | Xem `_index`, `_id`, hoàn tất chuyển đổi và xử lý dữ liệu trùng. |
| Ghi thành công nhưng chưa search thấy | Chưa refresh hoặc pipeline đồng bộ chưa xử lý xong | Phân biệt ghi, refresh và đồng bộ; đừng vội sửa tên ID. |
| `403 security_exception` | Tài khoản thiếu quyền trên index/alias/target | Kiểm tra role và quyền theo tên tài nguyên cụ thể. |

### Checklist trước khi đưa API vào production

1. Tên index chỉ dùng tập ký tự nhóm đã chuẩn hóa, tránh wildcard và ký tự URL đặc biệt.
2. Có quy ước rõ cho concrete index, alias đọc, alias ghi và data stream.
3. Quy tắc chọn document ID ổn định, xử lý trùng khi retry và version của dữ liệu nguồn đã được xác định.
4. URL có method, path, query parameter và Content-Type đúng yêu cầu; ID được mã hóa an toàn.
5. Ứng dụng không tự động ghi vào index sai do typo hoặc cơ chế auto-create chưa được kiểm soát.
6. Quyền theo index/alias được kiểm tra; không coi alias hoặc prefix tenant là lớp bảo mật.
7. Nếu dùng custom routing, mọi thao tác theo ID đều có cách tái tạo đúng routing.
8. Khi đổi mapping hoặc rollover, đã xác định quy trình chuyển alias, đồng bộ và kiểm tra kết quả.

## 14. Câu hỏi tự luyện

1. Tên nào hợp lệ với Elasticsearch hiện đại: `Products`, `products_v2`, `-products`, `products-2026`? Tên nào dù hợp lệ vẫn chưa chắc là quy ước tốt?
2. Tại sao `_id=123` không bảo đảm document chỉ tồn tại một lần trên toàn cluster?
3. Khác biệt giữa `PUT /products/_doc/123`, `PUT /products/_create/123` và `POST /products/_doc` là gì?
4. Nếu alias `shop-products-read` trỏ cả v1 và v2, vì sao một tìm kiếm có thể trả hai hit cùng `_id`?
5. Vì sao không nên dùng `*` trong tên concrete index nhưng có thể dùng trong một số đường dẫn search?
6. Tại sao dùng document ID chứa `/` và `?` dễ gây lỗi khi tự nối URL?
7. Khi ứng dụng ghi bằng `routing=tenant-a`, thao tác nào cần truyền lại routing tương ứng?
8. Vì sao tách alias đọc và alias ghi giúp quá trình chuyển index an toàn hơn, và bước đồng bộ dữ liệu nào vẫn phải xử lý ngoài alias?

## 15. Tài liệu tham khảo chính thức

- [Create an index — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-create): ràng buộc tên index và API tạo index.
- [Elasticsearch API conventions](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/api-conventions): định dạng URL, wildcard, multi-target, Content-Type và truy cập hệ thống.
- [`_id` field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-id-field): ID, giới hạn 512 byte và hạn chế truy vấn/sắp xếp.
- [Index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index): cách tạo hoặc lập chỉ mục document bằng ID cụ thể hoặc tự sinh.
- [Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases): alias đọc/ghi, `is_write_index` và cập nhật alias.
- [Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams): tên data stream, backing index và ngữ nghĩa append-only.

**Ghi nhớ:** tên index xác định nơi lưu trữ và quản trị; alias/data stream cung cấp tên logic ổn định; `_id` xác định document trong phạm vi index; còn URL REST xác định **thao tác** lên tài nguyên đó. Thiết kế nhất quán cả bốn lớp giúp ứng dụng tìm kiếm Elasticsearch bền vững hơn khi mở rộng schema, shard, nguồn dữ liệu và tích hợp Java/Spring.
