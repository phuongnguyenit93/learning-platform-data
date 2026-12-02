# Index API và Create API: tạo mới so với ghi đè theo `_id`

## 1. Bối cảnh và mục tiêu

Trong Elasticsearch, hai request trông gần giống nhau có thể mang **hợp đồng ghi dữ liệu rất khác**:

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "name": "Máy xay cà phê",
  "price_vnd": 850000
}
~~~

~~~http
PUT /products_ops_demo/_create/P-100
{
  "name": "Máy xay cà phê",
  "price_vnd": 850000
}
~~~

Cả hai đều có thể **tạo document** khi `_id=P-100` chưa tồn tại. Nhưng nếu ID đã tồn tại:

- **Index API** với thao tác mặc định `op_type=index` **thay thế toàn bộ document** có cùng `_id` bằng nội dung mới.
- **Create API** tương đương `op_type=create` **từ chối ghi đè** và trả lỗi xung đột, thường là HTTP `409 Conflict`.

Sự khác nhau này ảnh hưởng trực tiếp đến việc bảo vệ dữ liệu khi retry, nhập liệu trùng, đồng bộ từ cơ sở dữ liệu nguồn và cập nhật trạng thái sản phẩm. Một lập trình viên dùng Index API để “sửa mỗi giá” nhưng chỉ gửi field `price_vnd` có thể vô tình **làm mất `name` và các field khác trong `_source`**.

Bài thuộc chương **Thao tác document** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới việc lập chỉ mục, tìm kiếm toàn văn, phân tích document, làm việc với mapping, analyzer, Query DSL, relevance scoring, aggregation và vector search, đồng thời thực hành shard, hiệu năng, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Phần này tập trung vào ý nghĩa của thao tác **ghi một document có ID cụ thể**.

**Sau khi học, bạn cần:**

1. Phân biệt Index API, Create API, tự động sinh `_id` và Update API.
2. Dự đoán kết quả `created`, `updated` hoặc `version_conflict_engine_exception` khi gửi lại cùng `_id`.
3. Giải thích tại sao Index API là **replace/full document write**, không phải JSON merge/partial update.
4. Chọn API phù hợp cho sản phẩm, sự kiện, import, retry và nghiệp vụ **create-if-absent**.
5. Dùng `if_seq_no`/`if_primary_term` để tránh **lost update** giữa các writer.
6. Hiểu `refresh`, routing, alias, mapping và data stream khi thực hiện ghi.
7. Thực hành một chuỗi REST API có thể kiểm chứng kết quả bằng GET và search.

> **Phạm vi:** Ví dụ dùng Elasticsearch REST API kiểu **không có document type** (`_doc`), với một index thường. Dữ liệu và giá trị phản hồi là minh họa; `_seq_no`, `_primary_term`, thời gian và số shard thay đổi theo lần chạy. Không thử thao tác ghi đè/xóa lên dữ liệu production.

## 2. Bức tranh tổng thể: một document được định danh ra sao?

### 2.1. Bộ ba `index`, `_id` và `_source`

Một search document thường có cấu trúc phản hồi:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "_version": 1,
  "_source": {
    "product_id": "P-100",
    "name": "Máy xay cà phê",
    "price_vnd": 850000
  }
}
~~~

- `_index`: index vật lý chứa document.
- `_id`: định danh document ở tầng Elasticsearch; dùng trong URL GET/ghi/xóa theo ID.
- `_source`: nội dung JSON của document được lưu/biểu diễn theo cấu hình của index.
- `_version`: số phiên bản nội bộ trả về khi có hỗ trợ, giúp quan sát những lần ghi.

`product_id` trong `_source` **không tự động** là `_id`. Một ứng dụng có thể cố ý để cả hai cùng là `P-100`, nhưng Elasticsearch không tự tạo ràng buộc “field `product_id` phải bằng `_id`”.

Ở trường hợp thông thường, một ID xác định document **trong một index** với routing nhất quán. Cùng `_id` vẫn có thể xuất hiện ở **hai index khác nhau**. Khi dùng custom routing sai nhất quán, cùng `_id` thậm chí có thể bị phân phối tới các shard khác nhau; vì vậy không nên xem `_id` là khóa duy nhất toàn cluster hoặc toàn tenant.

### 2.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    REQ["Ghi JSON document"] --> ID{"Có _id do client chỉ định?"}
    ID -->|"Không"| AUTO["POST /index/_doc<br/>Elasticsearch sinh ID"]
    ID -->|"Có"| MODE{"Được phép thay thế<br/>ID đã tồn tại?"}
    MODE -->|"Có"| INDEX["PUT /index/_doc/id<br/>op_type=index"]
    MODE -->|"Không"| CREATE["PUT /index/_create/id<br/>op_type=create"]
    INDEX --> EXIST{"ID đã tồn tại?"}
    EXIST -->|"Không"| NEW["result=created"]
    EXIST -->|"Có"| REPLACE["Thay toàn bộ _source<br/>result=updated"]
    CREATE --> EXISTS{"ID đã tồn tại?"}
    EXISTS -->|"Không"| CREATED["result=created"]
    EXISTS -->|"Có"| CONFLICT["HTTP 409<br/>giữ document cũ"]
~~~

Sơ đồ mô tả ngữ nghĩa logic của các thao tác trên **index thường**, không thể hiện mapping validation, quyền, routing, optimistic concurrency và những lỗi hạ tầng có thể xảy ra trước hoặc trong lúc ghi.

### 2.3. Bốn dạng request cần phân biệt

| Cú pháp REST | Nguồn `_id` | Khi ID chưa tồn tại | Khi ID đã tồn tại |
|---|---|---|---|
| `PUT /products_ops_demo/_doc/P-100` | Client chọn `P-100` | Tạo document | **Thay thế document** |
| `POST /products_ops_demo/_doc` | Server tự sinh ID | Tạo với ID mới | Không dùng một ID cố định để nhận diện trùng nghiệp vụ |
| `PUT /products_ops_demo/_create/P-100` | Client chọn `P-100` | Tạo document | **409 Conflict** |
| `PUT /products_ops_demo/_doc/P-100?op_type=create` | Client chọn `P-100` | Tạo document | **409 Conflict** |

Create API cũng hỗ trợ `POST /{index}/_create/{id}`. Index API hỗ trợ một số dạng POST với ID theo phiên bản; đối với ví dụ tạo/thay theo ID trong bài này, dùng `PUT` giúp ý nghĩa dễ đọc hơn.

**Đừng hiểu nhầm:** `POST /index/_doc` không phải API “update tự động”. Khi không cung cấp ID, Elasticsearch tạo ID mới, rất dễ sinh **document trùng về nghiệp vụ** khi một request được retry mà không có khóa xác định.

## 3. Index API: tạo mới hoặc thay thế toàn bộ document

### 3.1. Cú pháp và hành vi mặc định

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "product_id": "P-100",
  "name": "Máy xay cà phê",
  "price_vnd": 850000,
  "status": "active"
}
~~~

Nếu ID chưa có trong index, response thành công thường có `result: created` và HTTP `201 Created`. Ví dụ response rút gọn:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 0,
  "_primary_term": 1
}
~~~

Các số là **minh họa**, không nên kiểm thử bằng cách assert `_seq_no` luôn là 0. Nếu ID đã tồn tại, thao tác mặc định `op_type=index` thay document, thường trả `result: updated` và HTTP `200 OK`.

### 3.2. Ghi đè nghĩa là **replace**, không phải merge

Giả sử document hiện tại:

~~~json
{
  "product_id": "P-100",
  "name": "Máy xay cà phê",
  "price_vnd": 850000,
  "status": "active"
}
~~~

Sau đó gửi một **Index API** chỉ có giá:

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "price_vnd": 790000
}
~~~

Kết quả nếu mapping cho phép:

~~~json
{
  "_source": {
    "price_vnd": 790000
  }
}
~~~

Các field `product_id`, `name` và `status` trong document cũ **không được bảo toàn tự động**. Index API không diễn giải JSON mới thành “patch để hợp nhất với document cũ”.

Lý do: toàn bộ body của Index API được coi là **nội dung document cần lập chỉ mục**. Dù dùng cùng `_id`, dữ liệu nguồn trước đó được thay bằng dữ liệu body mới; analyzer, mapping, các giá trị index và doc values cần được cập nhật tương ứng.

**Rủi ro thực tế:** client A đọc document ở thời điểm T0, client B sửa trạng thái ở T1, client A gửi lại bản sao cũ với giá mới ở T2. Nếu A dùng Index API không có điều kiện phiên bản, thay đổi của B có thể bị ghi đè.

### 3.3. Nếu body giống hệt lần trước thì sao?

Index API không phải cơ chế tối ưu cập nhật một phần theo phát hiện no-op như những trường hợp Update API hỗ trợ. Một request index lại cùng JSON có thể tiếp tục được xử lý như thao tác ghi và tăng phiên bản. Vì thế, không dùng `result: updated` để suy luận nội dung thật sự đã khác bản trước.

Đối với pipeline ghi thường xuyên, việc index lại các document không đổi làm tăng chi phí phân tích/lập chỉ mục, refresh và merge. Có thể cân nhắc chỉ phát sự kiện khi dữ liệu nguồn thực sự đổi hoặc dùng API phù hợp hơn, nhưng đừng hy sinh tính đúng khi phân tán chỉ để tiết kiệm ghi.

### 3.4. Khi nào Index API có ích?

- Đồng bộ **toàn bộ** search document từ database nguồn với khóa nghiệp vụ ổn định.
- Thay thế snapshot document đã được dựng hoàn chỉnh bởi worker.
- Khôi phục/replay một bản trạng thái đầy đủ có version và xử lý thứ tự chính xác.
- Chấp nhận create-or-replace theo quy tắc nghiệp vụ được xác định.
- Viết idempotent ở mức **trạng thái cuối** khi retry cùng payload, đồng thời phải kiểm soát version nếu có khả năng out-of-order.

Tính idempotent **theo trạng thái cuối** không có nghĩa mỗi lần retry không tạo thêm phiên bản, không có chi phí và không đụng concurrency. Trong một pipeline event, replay bản cũ sau bản mới vẫn có thể đưa dữ liệu về trạng thái cũ nếu thiếu cơ chế so thứ tự/version.

## 4. Create API: chỉ thêm document khi `_id` chưa có

### 4.1. Cú pháp

~~~http
PUT /products_ops_demo/_create/P-200
{
  "product_id": "P-200",
  "name": "Hạt cà phê rang",
  "price_vnd": 160000,
  "status": "active"
}
~~~

Nếu `P-200` chưa tồn tại, thao tác sẽ tạo document. Nếu gửi lại:

~~~http
PUT /products_ops_demo/_create/P-200
{
  "product_id": "P-200",
  "name": "Hạt cà phê rang",
  "price_vnd": 140000,
  "status": "inactive"
}
~~~

Elasticsearch từ chối do trùng ID, **không thay source cũ bằng body mới**. Response lỗi điển hình:

~~~json
{
  "error": {
    "type": "version_conflict_engine_exception",
    "reason": "version conflict, document already exists"
  },
  "status": 409
}
~~~

`reason` thực tế có thể dài và chứa thông tin index/shard/version khác. Điều cần kiểm tra chính là **HTTP status 409** và loại lỗi xung đột phù hợp, không khớp nguyên văn chuỗi giải thích.

### 4.2. `_create` tương đương `op_type=create`

Hai cách dưới đây có cùng ý nghĩa **create-if-absent**:

~~~http
PUT /products_ops_demo/_create/P-201
{
  "name": "Phin cà phê inox",
  "price_vnd": 89000
}
~~~

~~~http
PUT /products_ops_demo/_doc/P-202?op_type=create
{
  "name": "Bình giữ nhiệt",
  "price_vnd": 210000
}
~~~

Cả hai đều chỉ thành công khi ID tương ứng chưa tồn tại. Với ID đã có, cả hai sẽ xung đột thay vì tự chuyển sang overwrite.

Mặc định của `op_type` khi chỉ rõ ID trên Index API là `index`; khi dùng dạng `POST /index/_doc` để tự sinh ID, thao tác mang ngữ nghĩa tạo mới.

### 4.3. HTTP 409 có phải lúc nào cũng là lỗi ứng dụng không?

Tùy hợp đồng nghiệp vụ:

- **Tạo tài khoản/sản phẩm mới với ID không được phép trùng:** `409` là xung đột hợp lệ cần trả lại cho client; không ghi đè.
- **Retry sau timeout của request create:** `409` có thể xuất hiện vì lần đầu đã thành công; hãy **đọc lại và đối chiếu** nội dung/khóa nghiệp vụ thay vì mặc định xem như thành công.
- **Worker xử lý event lặp:** `409` có thể biểu thị bản ghi đã tồn tại, nhưng phải kiểm tra trạng thái/phiên bản nguồn trước khi bỏ qua.
- **Cùng ID nhưng payload khác:** không được bỏ qua xung đột nếu có nguy cơ ghi sai chủ sở hữu, tenant hoặc trạng thái.

Việc `_create` ngăn ghi đè **không tự cung cấp cơ chế exactly-once cho toàn hệ thống**. Nó chỉ kiểm tra sự tồn tại của ID tại đích ghi với routing/ngữ cảnh phù hợp.

### 4.4. Khi nào dùng Create API?

- Một sự kiện chỉ được thêm nếu chưa có khóa sự kiện cụ thể.
- Tạo document đầu tiên cho một thực thể mà **không được phép thay thế** bản đã có.
- Import dữ liệu với mục tiêu báo trùng ID để điều tra.
- Ghi document dạng append-only, đặc biệt với các luồng dữ liệu cần create operation.
- Bảo vệ một quy tắc “chỉ tạo mới” tại Elasticsearch khi người gọi có quyền phù hợp.

Create API không đảm bảo toàn bộ ràng buộc nghiệp vụ: unique email/phone, unique SKU **trên mọi index**, hay uniqueness theo field tùy ý cần được thực thi bằng thiết kế khóa/nguồn dữ liệu và kiểm soát cạnh tranh. Elasticsearch không cung cấp ràng buộc unique tổng quát trên mọi field giống unique constraint của một relational database.

## 5. So sánh Index, Create và Update API

| Thuộc tính | Index API `_doc/{id}` | Create API `_create/{id}` | Update API `_update/{id}` |
|---|---|---|---|
| Khi chưa có `_id` | Tạo mới | Tạo mới | Thường lỗi nếu không yêu cầu upsert |
| Khi `_id` đã có | **Thay toàn bộ document** | **409, không thay** | Cập nhật theo `doc`/script |
| Body thông thường | Document JSON đầy đủ | Document JSON đầy đủ | Object có `doc`, `script`, tùy chọn upsert |
| Dùng để sửa một field | Không nên gửi body chỉ gồm field đó | Không | Có |
| Có cơ chế `noop` cho trường hợp không đổi? | Không như Update API | Không áp dụng nếu trùng ID | Có tùy tính năng, mặc định phát hiện no-op với `doc` |
| Trường hợp sử dụng | Thay snapshot nguồn | Create-if-absent | Partial update, tăng số đếm, chỉnh một phần |

**Ví dụ Update API**, chỉ thay `price_vnd` nhưng giữ các trường khác:

~~~http
POST /products_ops_demo/_update/P-100
{
  "doc": {
    "price_vnd": 790000
  }
}
~~~

Khi document tồn tại và thao tác thành công, Update API đọc nội dung hiện có trong shard, hợp nhất một phần `doc` hoặc chạy script, rồi index lại kết quả. Đây không phải partial mutation in-place của segment Lucene: việc cập nhật vẫn có chi phí lập chỉ mục lại document.

Khi cần thao tác kiểu tăng counter, thay JSON object phức tạp, hoặc xử lý conflict, phải hiểu script, retry và optimistic concurrency của Update API. Không tự động thay mọi Index API bằng Update API; hai API phục vụ **hợp đồng ghi** khác nhau.

### 5.1. Vì sao `PUT` không đồng nghĩa với cập nhật một phần?

Trong REST API, `PUT /index/_doc/id` là request với document body đại diện cho **trạng thái đầy đủ** của resource. Một developer quen JSON PATCH/MERGE PATCH ở API khác có thể gửi:

~~~json
{
  "status": "inactive"
}
~~~

và tưởng các field khác được giữ nguyên. Elasticsearch không định nghĩa Index API theo semantics đó. Muốn sửa field, dùng Update API với `doc` hoặc dựng lại **toàn bộ** search document từ nguồn chuẩn rồi Index API có kiểm soát phiên bản.

### 5.2. Update API có thể upsert nhưng phải rõ ý nghĩa

Một số bài toán muốn cập nhật nếu đã có, tạo nếu chưa có. Update API có tùy chọn `upsert` hoặc `doc_as_upsert`:

~~~http
POST /products_ops_demo/_update/P-300
{
  "doc": {
    "status": "active"
  },
  "doc_as_upsert": true
}
~~~

Với `doc_as_upsert`, nếu chưa có document, dữ liệu trong `doc` được dùng để tạo. Nếu có, chỉ cập nhật phần field được gửi. Lưu ý ingest pipeline và các chế độ upsert có giới hạn theo API/version; kiểm tra tài liệu phiên bản đang dùng trước khi áp dụng.

**Không nhầm** ba nhu cầu: (1) chỉ tạo; (2) tạo hoặc thay toàn bộ; (3) sửa một phần hoặc tạo nếu chưa có.


## 6. Xung đột do cạnh tranh: `if_seq_no` và `if_primary_term`

### 6.1. Lost update xảy ra như thế nào?

Giả sử document `P-100` có `status=active` và `price_vnd=850000`. Hai worker cùng đọc trạng thái ở thời điểm ban đầu:

~~~text
T0: Worker A đọc document version X
T0: Worker B đọc document version X

T1: Worker B thay status=inactive, ghi thành công
T2: Worker A từ bản cũ thay price_vnd=790000, gửi Index API
T3: Document bị thay bằng bản của A => status=active quay trở lại
~~~

Nếu Index API không có cơ chế concurrency control, **request đến sau có thể ghi đè kết quả đến trước**. Chỉ dùng cùng `_id` không thể bảo vệ thay đổi của nhiều writer.

### 6.2. Đọc token phiên bản của document

~~~http
GET /products_ops_demo/_doc/P-100
~~~

Phản hồi ví dụ:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "_version": 3,
  "_seq_no": 12,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "product_id": "P-100",
    "name": "Máy xay cà phê",
    "price_vnd": 790000,
    "status": "active"
  }
}
~~~

`_seq_no` (sequence number) và `_primary_term` là token dùng cho **optimistic concurrency control** đối với trạng thái của document trong index/shard tương ứng.

### 6.3. Ghi có điều kiện

Nếu đã đọc được `_seq_no=12` và `_primary_term=1`, worker có thể Index API với cả hai điều kiện:

~~~http
PUT /products_ops_demo/_doc/P-100?if_seq_no=12&if_primary_term=1
{
  "product_id": "P-100",
  "name": "Máy xay cà phê",
  "price_vnd": 790000,
  "status": "inactive"
}
~~~

Nếu document chưa bị ai thay sau lần đọc tương ứng, thao tác được chấp nhận. Nếu writer khác đã thay đổi trước đó, điều kiện không khớp và Elasticsearch trả **HTTP 409**. Khi gặp 409, ứng dụng cần đọc lại, quyết định merge/thử lại hoặc báo xung đột tới người dùng, không tự động gửi lại bản cũ vô hạn.

Dùng đồng thời **`if_seq_no` và `if_primary_term`**, không chỉ đoán một giá trị từ `_version`. Các số trong ví dụ phải thay bằng giá trị vừa đọc thực tế.

### 6.4. Phân biệt hai kiểu 409

| Trường hợp | Lý do chính | Hành vi ứng dụng |
|---|---|---|
| Create API với `_id` đã tồn tại | Bản ghi đã có, không được phép overwrite | Đối chiếu nghiệp vụ, không retry mù |
| Index API với `if_seq_no`/`if_primary_term` đã cũ | Có sửa đổi cạnh tranh từ lần đọc | Đọc lại trạng thái, giải quyết conflict |

HTTP status giống nhau, nhưng **nguyên nhân và cách khắc phục khác nhau**. Log nên ghi operation type, index/alias, ID, routing, HTTP status và loại lỗi, nhưng không làm lộ token xác thực hay dữ liệu nhạy cảm trong request body.

### 6.5. External versioning cho luồng đồng bộ dữ liệu

Một hệ thống có database nguồn có `source_version` tăng đơn điệu đôi khi dùng cơ chế:

~~~http
PUT /products_ops_demo/_doc/P-100?version=105&version_type=external
{
  "product_id": "P-100",
  "name": "Máy xay cà phê",
  "price_vnd": 790000,
  "status": "active"
}
~~~

Với `version_type=external`, Elasticsearch chỉ chấp nhận thao tác khi version gửi vào **lớn hơn** version đang lưu; bản version cũ/đến sai thứ tự sẽ gây conflict. Điều này có thể giúp pipeline tránh ghi lùi trạng thái khi event được giao không đúng thứ tự.

Cần phân biệt:

- `_seq_no`/`_primary_term`: optimistic concurrency dựa trên token Elasticsearch cho một document ở shard.
- `version_type=external`: so sánh version do **nguồn bên ngoài** cung cấp, với hợp đồng version tăng đơn điệu.
- `version_type=external_gte`: cho phép version bằng nhau, có rủi ro nếu payload khác nhau; chỉ dùng khi hiểu và kiểm soát semantics của luồng dữ liệu.

Với event DELETE và retry muộn, chỉ có version số có thể **chưa đủ** để giải quyết mọi bài toán tombstone và khôi phục lâu dài. Đặc biệt khi vượt quá khoảng lưu dấu xóa, cần thiết kế riêng thứ tự sự kiện và dữ liệu nguồn.

## 7. Khi nào document được nhìn thấy trong tìm kiếm?

### 7.1. Ghi thành công không nhất thiết đã searchable ngay

Elasticsearch là **near real-time search engine**. Một Index/Create API thành công nghĩa là thao tác ghi đã được xử lý theo hợp đồng API, nhưng **search** có thể chưa thấy thay đổi cho đến khi shard được refresh.

Ví dụ:

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "name": "Máy xay cà phê",
  "price_vnd": 850000
}
~~~

Ngay sau đó:

~~~http
GET /products_ops_demo/_search
{
  "query": {
    "term": {
      "_id": "P-100"
    }
  }
}
~~~

Có thể chưa thấy document mới nếu chưa có refresh. Trong khi đó, **GET trực tiếp theo ID** mặc định hỗ trợ khả năng đọc real-time trong các tình huống thông thường:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

Đừng nhầm **write acknowledgment** với **search visibility**.

### 7.2. Ba giá trị `refresh` cần nhớ

| `refresh` | Hiệu quả | Khi dùng |
|---|---|---|
| `false` (mặc định) | Không kích hoạt/chờ refresh riêng do request | Ghi thông thường có throughput cao |
| `wait_for` | Chờ refresh kế tiếp để dữ liệu có thể tìm thấy bằng search | Workflow cần đọc lại bằng search sau ghi |
| `true` | Chủ động refresh shard liên quan để thay đổi sớm visible | Lab/debug hoặc trường hợp có yêu cầu đặc biệt |

Ví dụ:

~~~http
PUT /products_ops_demo/_create/P-500?refresh=wait_for
{
  "name": "Cà phê thử nghiệm",
  "price_vnd": 95000
}
~~~

Sau khi request `wait_for` hoàn tất thành công, search mới có thể nhìn thấy document theo trạng thái refresh đã chờ. Đây là lựa chọn thuận tiện trong lab; production phải cân nhắc latency chờ refresh, tốc độ ghi, lượng listener, chu kỳ refresh và hiệu năng.

Không gắn `refresh=true` vào mọi request ghi sản lượng cao vì refresh liên tục có chi phí CPU/I/O/segment. Cũng không nên ép `_refresh` thủ công trong vòng lặp ứng dụng khi chỉ cần NRT thông thường.

### 7.3. `wait_for_active_shards` không thay thế refresh

`wait_for_active_shards` quy định số bản shard phải active trước khi thao tác ghi được tiến hành theo yêu cầu. Nó không tự làm document searchable và cũng không thay mọi bảo đảm sao chép/durability trong tình huống hạ tầng lỗi.

Phản hồi `_shards` giúp theo dõi việc ghi được sao chép tới các bản shard; cấu hình thời gian chờ và xác nhận không có nghĩa tất cả replica sẽ luôn thành công bất kể lỗi xảy ra sau đó. Cần đọc phần `_shards.failed` và các chỉ báo liên quan khi vận hành.

## 8. ID tự sinh, duplicate và quy tắc idempotency

### 8.1. `POST /index/_doc` tạo ID mới

~~~http
POST /products_ops_demo/_doc
{
  "product_id": "P-600",
  "name": "Bình giữ nhiệt",
  "price_vnd": 220000
}
~~~

Elasticsearch tự sinh một `_id`. Đây là lựa chọn hợp lý cho sự kiện không cần ID nghiệp vụ có trước hoặc các document độc lập. Nhưng nếu client gửi lại cùng body sau timeout, request thứ hai thường tạo **ID khác**, dẫn tới hai document có `product_id=P-600`.

**Hệ quả:** Không dùng ID tự sinh cho dữ liệu cần chống duplicate theo một khóa nghiệp vụ, trừ khi pipeline có cơ chế deduplication độc lập.

### 8.2. Chọn ID có ý nghĩa nghiệp vụ

Một số chiến lược:

- **Product read model:** dùng ID sản phẩm làm `_id` để worker dễ ghi đè trạng thái đầy đủ.
- **Event log:** dùng event ID bất biến làm `_id`, Create API giúp phát hiện xử lý trùng.
- **Nhiều tenant:** có thể ghép tenant + business ID thành ID ổn định hoặc dùng partitioning/routing được thiết kế. Phải bảo vệ cả quyền truy cập và tính duy nhất theo tenant.
- **Dữ liệu có nhiều phiên bản:** nếu mỗi version là một document cần lưu, dùng ID gồm entity ID và version; nếu chỉ lưu trạng thái hiện tại, dùng entity ID ổn định và kiểm soát version.

Chọn ID nên xét độ dài, khả năng tái tạo từ sự kiện, không làm lộ thông tin nhạy cảm và giới hạn của API. **Không dùng document ID Lucene nội bộ** để làm khóa nghiệp vụ bền vững: nó không giống `_id` Elasticsearch và có thể thay khi segment merge.

### 8.3. Create-if-absent không thay unique constraint trên nguồn

Giả sử hai document có:

~~~text
_id=P-700, email=demo@example.invalid
_id=P-701, email=demo@example.invalid
~~~

Nếu `email` không phải ID được dùng trong Create API, cả hai vẫn có thể được tạo. Elasticsearch không tự bảo vệ uniqueness của mọi field. Với tài khoản, đơn hàng, thanh toán và dữ liệu giao dịch cần ràng buộc chính xác, **database giao dịch hoặc cơ chế khóa/kiểm tra nghiệp vụ tin cậy** vẫn cần đóng vai trò quyết định.

## 9. Các điều kiện bên ngoài một ID đơn giản

### 9.1. Mapping và dynamic field

Index/Create API vẫn đi qua mapping của đích. Body sai type, field không hợp lệ hoặc vi phạm `dynamic: strict` có thể khiến request thất bại.

Ví dụ mapping chủ động:

~~~http
PUT /products_ops_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "price_vnd": { "type": "long" },
      "status": { "type": "keyword" },
      "source_version": { "type": "long" }
    }
  }
}
~~~

Nếu Index API chỉ gửi `price_vnd` trên ID đã có, mapping trên **không tự buộc** các field còn lại phải hiện diện. `dynamic: strict` ngăn field không khai báo, nhưng không biến mọi field thành `required`. Kiểm tra dữ liệu đầy đủ là trách nhiệm của tầng dựng document/API.

Nếu không tạo index trước, một số cấu hình có thể cho phép **auto-create index** khi ghi. Trong production, nên chủ động quản lý index templates, mappings và auto-creation policy để tránh một lỗi gõ tên index tạo ra index mới ngoài ý muốn.

### 9.2. Alias và write target

Ứng dụng có thể ghi qua một **index alias**:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products_ops_demo",
        "alias": "products_ops_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Sau đó:

~~~http
PUT /products_ops_write/_create/P-800
{
  "product_id": "P-800",
  "name": "Túi cà phê",
  "price_vnd": 130000,
  "status": "active"
}
~~~

Đích vật lý do alias xác định, còn quy tắc create/replace vẫn phụ thuộc operation. Nếu alias trỏ nhiều index, cần cấu hình **một write index**. Có thể dùng `require_alias=true` trong những request thích hợp để tránh ghi trực tiếp vào tên index vật lý hoặc vô tình tạo index vì gõ sai tên alias.

**Quan trọng:** Cùng `_id` ở hai phiên bản index có thể cùng tồn tại. Khi chuyển alias, một Create API trỏ tới v2 có thể tạo ID đó ở v2 ngay cả khi ID đã có ở v1, vì tính duy nhất không xuyên qua hai index. Do đó, nếu nghiệp vụ cần duy nhất toàn bộ vòng đời migration, phải bảo vệ ở nguồn và pipeline.

### 9.3. Custom routing phải nhất quán

Nếu các document được ghi với `routing=tenant_a`:

~~~http
PUT /products_ops_demo/_doc/P-900?routing=tenant_a
{
  "product_id": "P-900",
  "name": "Sản phẩm của tenant A",
  "price_vnd": 350000,
  "status": "active"
}
~~~

Cần dùng routing phù hợp khi GET/update/delete theo ID hoặc thao tác ghi thêm trên cùng thực thể. Một `_id` với routing khác có thể được xử lý trên shard khác; vì thế **create-if-absent chỉ có ý nghĩa trong phạm vi định tuyến/đích thực tế được sử dụng**, không chứng minh uniqueness theo khóa nghiệp vụ trên mọi shard nếu ứng dụng dùng routing không nhất quán.

Không tự gắn `routing` vào request cho hệ thống vốn đã ghi dữ liệu trước đó bằng một quy tắc khác. Khi thay routing key, cần thiết kế reindex và chuyển read/write paths có kiểm chứng.

### 9.4. Data stream thiên về create-only

Dữ liệu time-series hoặc log thường được quản lý bằng **data stream**. Khi index document vào data stream, thao tác phải dùng ngữ nghĩa **`op_type=create`** và document thường cần có `@timestamp` theo template/data stream mapping phù hợp.

Ví dụ minh họa khi đã cấu hình data stream `app-events` đúng chuẩn:

~~~http
POST /app-events/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event_id": "evt-123",
  "message": "request completed"
}
~~~

Dạng POST không chỉ định ID sinh ID mới và dùng create. Với ID chỉ định rõ, cần dùng thao tác create phù hợp:

~~~http
PUT /app-events/_create/evt-124
{
  "@timestamp": "2026-11-29T10:01:00Z",
  "event_id": "evt-124",
  "message": "request completed"
}
~~~

Không dùng Index API mặc định để **overwrite một document đang tồn tại thông qua tên data stream**. Một số thao tác sửa/xóa theo ID có thể phải nhắm trực tiếp đúng backing index theo các API được hỗ trợ. Data stream không phải một index thường chỉ đổi tên; việc quản lý backing index, rollover và chính sách vòng đời cần được học riêng.

### 9.5. Security và nguồn dữ liệu

Một request ghi thành công phụ thuộc quyền trên index/alias/data stream và khả năng tự tạo đích khi chưa tồn tại. Quyền **create-only** không tự cho phép overwrite; quyền phù hợp để index/update phải được cấp có chủ đích.

Không đưa trực tiếp thông tin xác thực Elasticsearch quản trị vào frontend. Thực thi quyền tenant, ràng buộc trường `product_id`, `status` và quyền thay thế ở backend tin cậy. Alias filter không phải ranh giới bảo mật cho mọi document API; muốn kiểm soát truy cập dữ liệu cần chính sách phân quyền riêng.


## 10. Lab REST API: cùng ID, ba hành vi ghi khác nhau

Bài lab này dùng các request theo cú pháp **Kibana Dev Tools Console**. Môi trường cần tài khoản có quyền tạo index, tạo document, ghi đè, cập nhật và tìm kiếm. Nếu đã có index `products_ops_demo` hoặc alias `products_ops_write` trên môi trường của bạn, hãy chọn tên khác; **không xóa index có dữ liệu thật** để làm bài.

### Bước 1 — Tạo index với mapping có chủ đích

~~~http
PUT /products_ops_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "price_vnd": { "type": "long" },
      "status": { "type": "keyword" },
      "source_version": { "type": "long" }
    }
  }
}
~~~

Nếu index đã tồn tại, request tạo sẽ báo lỗi thay vì tự xóa/ghi lại. Mục đích của `dynamic: strict` là bắt lỗi field lạ, **không phải** bắt buộc mọi document phải có đủ năm field.

### Bước 2 — Index API tạo document mới

~~~http
PUT /products_ops_demo/_doc/P-100?refresh=wait_for
{
  "product_id": "P-100",
  "name": "Máy xay cà phê",
  "price_vnd": 850000,
  "status": "active",
  "source_version": 1
}
~~~

Kỳ vọng response có:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "result": "created",
  "_version": 1
}
~~~

Đây là response **rút gọn để minh họa**. Elasticsearch thực tế còn trả `_seq_no`, `_primary_term` và `_shards`. Nếu request tạo mới thành công, HTTP status thường là `201`.

Kiểm tra:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

Quan sát đủ năm field trong `_source`.

### Bước 3 — Gửi lại Index API với cùng ID nhưng JSON thiếu field

~~~http
PUT /products_ops_demo/_doc/P-100?refresh=wait_for
{
  "price_vnd": 790000
}
~~~

Kỳ vọng `result: updated`, HTTP `200` và source sau ghi **chỉ còn**:

~~~json
{
  "price_vnd": 790000
}
~~~

Kiểm chứng trực tiếp:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

Đây là bước quan trọng nhất của lab: Index API **không hợp nhất JSON theo field**. Vì `product_id`, `name`, `status` và `source_version` không được gửi trong lần ghi thứ hai, chúng không còn trong source mới.

### Bước 4 — Khôi phục document đầy đủ

~~~http
PUT /products_ops_demo/_doc/P-100?refresh=wait_for
{
  "product_id": "P-100",
  "name": "Máy xay cà phê",
  "price_vnd": 790000,
  "status": "active",
  "source_version": 2
}
~~~

Đọc lại và xác minh đủ field. Trong hệ thống thực tế, backend nên dựng bản **đầy đủ, chuẩn hóa và mới nhất** từ nguồn chuẩn thay vì tùy tiện gửi document cũ đã đọc trước đó.

### Bước 5 — Create API thử trên ID chưa có

~~~http
PUT /products_ops_demo/_create/P-200?refresh=wait_for
{
  "product_id": "P-200",
  "name": "Hạt cà phê rang",
  "price_vnd": 160000,
  "status": "active",
  "source_version": 1
}
~~~

Kỳ vọng `result: created`; GET xác nhận document tồn tại.

### Bước 6 — Gửi lại Create API cùng ID

~~~http
PUT /products_ops_demo/_create/P-200
{
  "product_id": "P-200",
  "name": "Hạt cà phê rang",
  "price_vnd": 130000,
  "status": "inactive",
  "source_version": 2
}
~~~

Kỳ vọng **HTTP 409** và loại lỗi `version_conflict_engine_exception`. Sau lỗi:

~~~http
GET /products_ops_demo/_doc/P-200
~~~

Nội dung cũ vẫn giữ `price_vnd=160000`, `status=active`, `source_version=1`. **Không dùng body của lần request lỗi** để suy diễn giá trị đã ghi vào index.

### Bước 7 — Dùng `op_type=create` trên Index API

~~~http
PUT /products_ops_demo/_doc/P-201?op_type=create&refresh=wait_for
{
  "product_id": "P-201",
  "name": "Phin inox",
  "price_vnd": 89000,
  "status": "active",
  "source_version": 1
}
~~~

Request đầu thành công. Gửi lại **y nguyên** request với ID `P-201` sẽ trả **409**, giống Create API ở bước trước.

### Bước 8 — Update API sửa một field mà giữ trường khác

~~~http
POST /products_ops_demo/_update/P-200?refresh=wait_for
{
  "doc": {
    "price_vnd": 150000
  }
}
~~~

Đọc lại:

~~~http
GET /products_ops_demo/_doc/P-200
~~~

Kỳ vọng `price_vnd` thành `150000` nhưng `product_id`, `name`, `status` và `source_version` vẫn có. Đây là hợp đồng khác với Index API ở bước 3.

### Bước 9 — Quan sát optimistic concurrency

1. Gọi `GET /products_ops_demo/_doc/P-200`.
2. Ghi lại **`_seq_no` và `_primary_term` từ response thực tế**, ví dụ là `12` và `1` (giá trị chỉ minh họa).
3. Trước khi ghi có điều kiện, cho một request khác sửa document:

~~~http
POST /products_ops_demo/_update/P-200?refresh=wait_for
{
  "doc": {
    "status": "inactive"
  }
}
~~~

4. Bây giờ Index API cố dùng token cũ; **thay số trong URL bằng token đã chụp ở bước 2**:

~~~http
PUT /products_ops_demo/_doc/P-200?if_seq_no=12&if_primary_term=1
{
  "product_id": "P-200",
  "name": "Hạt cà phê rang",
  "price_vnd": 150000,
  "status": "active",
  "source_version": 3
}
~~~

Kỳ vọng `409` nếu document thực sự đã được sửa sau lần GET và token cũ không còn khớp. Sau đó đọc lại để kiểm tra `status=inactive` chưa bị bản cũ ghi đè.

Nếu request không tạo xung đột như mong đợi, hãy kiểm tra lại token đã lấy, thứ tự thao tác và có thực sự thay đổi document trước khi gửi request có điều kiện hay không.

### Bước 10 — Auto-generated ID và nguy cơ trùng nghiệp vụ

~~~http
POST /products_ops_demo/_doc?refresh=wait_for
{
  "product_id": "P-300",
  "name": "Cốc giữ nhiệt",
  "price_vnd": 230000,
  "status": "active",
  "source_version": 1
}
~~~

Ghi lại `_id` được trả. Chạy lại cùng request, ghi lại `_id` thứ hai. Thông thường hai ID khác nhau, dù cùng `product_id=P-300` trong source.

Kiểm tra theo field keyword:

~~~http
GET /products_ops_demo/_search
{
  "query": {
    "term": {
      "product_id": "P-300"
    }
  }
}
~~~

Kỳ vọng thấy **hai document** riêng, vì `_id` được sinh độc lập. Đây là lý do các dữ liệu cần deduplicate theo nghiệp vụ nên chọn ID ổn định hoặc có cơ chế bảo vệ tại nguồn.

### Bước 11 — So sánh GET theo ID với search visibility

~~~http
PUT /products_ops_demo/_create/P-400
{
  "product_id": "P-400",
  "name": "Sổ tay cà phê",
  "price_vnd": 110000,
  "status": "active",
  "source_version": 1
}
~~~

Không thêm `refresh` ở request trên. Gọi ngay:

~~~http
GET /products_ops_demo/_doc/P-400
~~~

~~~http
GET /products_ops_demo/_search
{
  "query": {
    "term": {
      "product_id": "P-400"
    }
  }
}
~~~

GET theo ID có thể thấy thay đổi ngay, trong khi search phụ thuộc refresh; nếu shard đã kịp refresh thì search cũng có thể thấy ngay. Đây **không phải bài kiểm thử bảo đảm search sẽ luôn trả rỗng**, mà là quan sát sự khác biệt cơ chế.

Có thể chủ động refresh **trong lab** rồi kiểm tra lại:

~~~http
POST /products_ops_demo/_refresh
~~~

Không đưa `_refresh` vào từng request ứng dụng production.

### Bước 12 — Xác nhận kết quả cuối

~~~http
GET /products_ops_demo/_count
~~~

Count dự kiến (nếu chỉ chạy đúng các thao tác lab trong index mới) là `6` document: `P-100`, `P-200`, `P-201`, hai ID tự sinh có `product_id=P-300` và `P-400`. Các lần overwrite/update **không làm tăng số document sống**, còn hai lần auto-generated ID **có**.

Để kiểm tra theo ID:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

~~~http
GET /products_ops_demo/_doc/P-200
~~~

~~~http
GET /products_ops_demo/_doc/P-201
~~~

Không tự xóa index dùng chung sau lab. Nếu là cluster thực hành riêng và đã xác nhận đúng phạm vi dữ liệu, có thể dọn dữ liệu theo quy trình của môi trường đó.

## 11. Lỗi phổ biến và cách xử lý

### 11.1. Overwrite ngoài ý muốn làm mất field

**Triệu chứng:** sau một request cập nhật giá, `_source` mất `name` hoặc `status`.

**Nguyên nhân:** dùng Index API chỉ gửi một phần document.

**Khắc phục:** dùng Update API cho partial update hoặc dựng bản source đầy đủ nhất theo phiên bản nguồn rồi Index API có kiểm soát concurrency. Không dựa vào việc field “vẫn còn trong mapping” để suy ra nó vẫn có trong document.

### 11.2. `409` bị retry vô hạn

**Triệu chứng:** Create API cùng ID liên tục trả 409.

**Nguyên nhân:** contract là “chỉ tạo khi chưa tồn tại”, không thể biến document cũ thành mới bằng retry.

**Khắc phục:** đọc lại document theo ID/routing, kiểm tra idempotency key, so sánh payload/nguồn và trả conflict hợp lý. Nếu nghiệp vụ thật sự cần cập nhật, thay đổi **operation** một cách có chủ đích, không tự bỏ kiểm tra create-only.

### 11.3. Retry POST auto-ID gây nhiều document

**Triệu chứng:** có nhiều hit cùng business ID nhưng khác `_id`.

**Nguyên nhân:** mỗi request không chỉ định `_id` được Elasticsearch tạo ID mới.

**Khắc phục:** dùng khóa ổn định cho dedupe hoặc một event ID có thể tái tạo. Với dữ liệu đã trùng, có quy trình kiểm tra và dọn đúng source; không xóa ngẫu nhiên theo số thứ tự hit.

### 11.4. `_id` có nhưng GET trả not found

**Nguyên nhân khả dĩ:** client gọi sai index/alias, sai routing, document đã bị xóa hoặc đang đọc khác nơi lưu.

**Khắc phục:** kiểm tra `_index` từ write response, alias write target, routing được dùng khi index, quyền và lịch sử thay đổi. Đừng chỉ dùng search khi cần xác minh ID custom-routed; phải có đúng routing.

### 11.5. Ghi thành công nhưng search chưa thấy

**Nguyên nhân:** chưa refresh.

**Khắc phục:** chờ refresh phù hợp hoặc dùng `refresh=wait_for` nếu workflow cần đọc bằng search ngay sau ghi. Không ép `refresh=true` hàng loạt nếu không có yêu cầu chính đáng và benchmark.

### 11.6. Index bị tạo ngoài ý muốn

**Nguyên nhân:** sai tên đích khi auto-create index được bật hoặc dynamic mapping tạo field/type khác dự định.

**Khắc phục:** chủ động tạo index/template/mapping, dùng write alias được quản lý và cân nhắc `require_alias=true`; cấu hình auto-creation policy phù hợp, ghi log index thực tế từ response.

### 11.7. Mismatch giữa document ID và field nghiệp vụ

**Triệu chứng:** `_id=P-800` nhưng `_source.product_id=P-801`.

**Nguyên nhân:** Elasticsearch không buộc hai giá trị này bằng nhau.

**Khắc phục:** backend/pipeline dựng document từ một source ID tin cậy; validate URL ID và body trước khi ghi. Không coi mapping keyword là unique constraint.

### 11.8. Document trùng ID trong luồng đa index hoặc routing lệch

**Nguyên nhân:** ID chỉ độc lập theo từng index, và routing không nhất quán có thể phá kỳ vọng tìm/thay thế.

**Khắc phục:** xác định index alias và shard key ổn định; khi migration, cần kiểm chứng uniqueness theo nguồn nghiệp vụ và không chỉ dựa vào một Create API tại đích hiện tại.

### 11.9. Version conflict do concurrency bị xem là lỗi mạng

**Triệu chứng:** request có `if_seq_no`/`if_primary_term` trả 409.

**Nguyên nhân:** có writer khác đã thay document; không phải nhất thiết cluster lỗi.

**Khắc phục:** đọc lại và xử lý xung đột theo policy. Thao tác retry phải dựa trên **trạng thái mới nhất**, không gửi lại bản cũ khi chưa giải quyết logic ghi.

### 11.10. Bỏ qua lỗi từng item khi chuyển sang Bulk API

Khi xử lý nhiều document, Bulk API có hành động `index` và `create` với ngữ nghĩa tương ứng. Một bulk request có thể có **HTTP request thành công nhưng một số item thất bại** (ví dụ action `create` trùng ID trả 409).

Nếu chuyển lab sang `_bulk`, phải kiểm tra `errors` và `items[*].status`/`items[*].error`, ghi lại ID/action bị lỗi và retry có điều kiện. Không xem một HTTP 200 của Bulk API là bằng chứng tất cả document đã được tạo.

## 12. Thiết kế API cho ứng dụng Java/Spring Data Elasticsearch

### 12.1. Tách hợp đồng ghi ở service layer

Một API sản phẩm có thể chia hành vi:

| Nghiệp vụ | Hợp đồng | Elasticsearch operation |
|---|---|---|
| Tạo sản phẩm có ID duy nhất | Chỉ tạo; trùng ID là xung đột | Create API / `op_type=create` |
| Tái lập search document từ nguồn chuẩn | Ghi trạng thái đầy đủ mới nhất | Index API + version/ordering |
| Sửa giá từ giao diện nội bộ | Chỉ sửa field có quyền | Update API hoặc cập nhật nguồn chuẩn rồi phát event |
| Ghi sự kiện bất biến | Tạo mới, chống duplicate theo event ID | Create API với ID ổn định |
| Nạp log không cần ID do client tạo | Append document | `POST /_doc` auto ID |
| Đồng bộ hàng loạt | Ghi từng document theo policy | Bulk `index`/`create` và kiểm tra item errors |

Trong Java API Client, thao tác lập chỉ mục, tạo mới và cập nhật là các API riêng (tên phương thức và cách truyền option phụ thuộc phiên bản client). Với Spring Data Elasticsearch, hãy kiểm tra mapping của entity ID, repository save semantics và loại operation thực sự được phát sinh; **tên method `save` không tự bảo đảm create-only**. Nếu nghiệp vụ cần chắc chắn không overwrite, phải dùng đường API/option phù hợp và kiểm thử 409.

### 12.2. Không để client quyết định `_id` và quyền ghi tùy ý

Backend nên nhận identity/tenant tin cậy, xác minh quyền tạo/sửa, xây `_id` ổn định và thiết lập alias/routing đúng. Nếu frontend được quyền gửi toàn bộ `_source` trực tiếp vào Elasticsearch, client có thể thay status, tenant hoặc dữ liệu mà nó không sở hữu, bất kể dùng `_create` hay `_doc`.

Nên phân biệt rõ:

- **Validation:** field bắt buộc, type, business ID và quyền thay đổi.
- **Concurrency:** version nguồn hoặc `if_seq_no`/`if_primary_term`.
- **Search consistency:** refresh/lag và quy tắc đọc lại.
- **Durability:** nguồn chuẩn, event pipeline, snapshot/recovery.
- **Observability:** log lỗi theo action/ID, tỉ lệ conflict, lag, payload validation failure.

Một API Elasticsearch được gọi đúng cú pháp là cần thiết, nhưng chưa đủ bảo đảm tính đúng của nghiệp vụ.

## 13. Bài tập thực hành có đáp án

### Bài 1 — Index lần hai còn gì?

Ban đầu:

~~~json
{
  "name": "Máy pha cà phê",
  "price_vnd": 1200000,
  "status": "active"
}
~~~

Gửi:

~~~http
PUT /products_ops_demo/_doc/X-1
{
  "price_vnd": 1100000
}
~~~

**Câu hỏi:** `_source` sau request có còn `name` và `status` không?

**Đáp án:** Không, nếu thao tác index thành công thì source bị thay bằng body mới. Muốn sửa một field, dùng Update API với `doc` hoặc dựng full document mới.

### Bài 2 — Create trùng ID

`X-2` đã tồn tại. Client gửi `PUT /products_ops_demo/_create/X-2` với JSON khác.

**Câu hỏi:** Có ghi đè không? HTTP status nào cần kiểm tra?

**Đáp án:** Không ghi đè; thường HTTP 409. Ứng dụng cần xử lý conflict theo nghiệp vụ, không chuyển sang Index API mặc định chỉ để bỏ lỗi.

### Bài 3 — Retry sau timeout

Một client tạo đơn hàng với `_id=ORDER-100` bằng Create API, nhưng network timeout trước khi nhận response. Nó gửi lại cùng request và nhận 409.

**Câu hỏi:** Có chắc lần đầu đã ghi đúng đơn hàng không?

**Đáp án:** Chưa chắc chỉ từ 409. ID có thể tồn tại do request đầu hoặc một nguồn khác; cần GET với routing đúng, đối chiếu owner/payload/idempotency key và trạng thái nguồn chuẩn.

### Bài 4 — Hai writer cùng sửa một document

A và B đều đọc một document. B ghi mới xong, A dùng Index API với bản cũ.

**Câu hỏi:** Có rủi ro gì và cách tránh?

**Đáp án:** Lost update; dùng version/`if_seq_no` + `if_primary_term`, quy tắc merge theo nghiệp vụ hoặc thực thi ghi theo thứ tự từ nguồn chuẩn. Khi token không khớp cần xử lý 409, không retry mù.

### Bài 5 — ID tự sinh và deduplication

Hai lần `POST /products_ops_demo/_doc` với cùng `product_id=SKU-123`.

**Câu hỏi:** Có phải document thứ hai đã ghi đè document thứ nhất?

**Đáp án:** Thông thường không. Elasticsearch tạo ID mới cho từng request; hai document có thể cùng business ID. Muốn chống trùng cần khóa ổn định hoặc cơ chế dedup ở tầng tin cậy.

### Bài 6 — Search và GET khác nhau ngay sau ghi

Sau Index API thành công, GET theo ID trả document nhưng `_search` chưa có hit.

**Câu hỏi:** Có nhất thiết là thao tác ghi lỗi không?

**Đáp án:** Không. Search phụ thuộc refresh; dùng `refresh=wait_for` ở workflow cần tìm ngay hoặc chờ refresh định kỳ. Xem thêm quyền, index/alias và routing nếu tình trạng kéo dài.

### Bài 7 — Chọn API theo trường hợp

Phân loại mỗi nhu cầu:

1. Tạo event với event ID duy nhất, nếu đã có thì bỏ qua sau kiểm tra nội dung.
2. Worker đọc snapshot đầy đủ từ database và cần thay search document mới nhất.
3. Sửa trường `status` của document đang có, giữ các field khác.
4. Nạp log append-only vào data stream.
5. Nhập một đơn hàng mới mà không được ghi đè khi trùng order ID.

**Gợi ý đáp án:** (1) Create; (2) Index + version/ordering; (3) Update; (4) thao tác create phù hợp data stream; (5) Create kết hợp uniqueness ở nguồn nghiệp vụ.

## 14. Checklist quyết định nhanh

Trước khi gửi request ghi, hãy trả lời:

| Câu hỏi | Điều kiện mong muốn |
|---|---|
| `_id` do ai sinh? | ID tự sinh hay khóa nghiệp vụ ổn định được chọn có chủ đích |
| Nếu ID tồn tại thì sao? | Thay toàn bộ, từ chối, hay update một phần |
| Body có đủ field không? | Index API gửi full source, Update API dùng `doc` cho partial update |
| Có nhiều writer không? | Có concurrency control/version/ordering |
| Có retry không? | Idempotency key, xử lý conflict và kiểm tra kết quả |
| Đích thực sự là index nào? | Alias/write index đúng, không ghi nhầm index tự tạo |
| Có custom routing không? | Routing key nhất quán cho ghi và thao tác theo ID |
| Mapping đã định nghĩa? | Type/field hợp lệ, không vô tình tạo schema sai |
| Có cần tìm ngay sau ghi? | Refresh policy phù hợp, tránh ép refresh quá thường xuyên |
| Đang dùng data stream? | Create-only trên stream và `@timestamp` hợp lệ |
| Quyền ghi có đúng? | Backend kiểm tra tenant, chủ sở hữu và field được sửa |
| Khi thao tác lỗi phải làm gì? | Dựa vào HTTP status, loại lỗi và nội dung response; không retry mù |

## 15. Ghi nhớ trọng tâm

- **Index API** với ID và mặc định `op_type=index` là thao tác **create-or-replace**. Nếu document đã tồn tại, body mới thay thế **toàn bộ source**, không phải JSON merge.
- **Create API** hoặc `op_type=create` là **create-if-absent**. Với cùng ID đã tồn tại, thao tác **không overwrite** mà trả **409 Conflict**.
- **Update API** với `doc`/script phục vụ cập nhật một phần; có semantics khác và cũng phải xử lý concurrency.
- **`POST /index/_doc`** khi không chỉ định ID sẽ sinh ID mới; retry có thể sinh document trùng về nghiệp vụ.
- **`if_seq_no`/`if_primary_term`** giúp chặn lost update khi nhiều writer cùng thay document.
- **Refresh** quyết định khi nào một ghi được search thấy; không đồng nghĩa với GET theo ID hoặc durability.
- **Routing, alias, mapping, data stream và phân quyền** thay đổi phạm vi/điều kiện ghi, nên phải được thiết kế cùng hợp đồng API.

Khi hiểu đúng thao tác nào **tạo mới**, thao tác nào **thay thế** và thao tác nào **sửa một phần**, bạn có thể xây các luồng ghi document an toàn hơn, xử lý retry đúng và tránh mất dữ liệu âm thầm trong search index.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Create or update a document in an index (Index API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elasticsearch — Create a new document in an index (Create API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Elasticsearch — Update a document (Update API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Elasticsearch — Retrieve a document (Get API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-get)
- [Elasticsearch — Refresh parameter and near-real-time visibility](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elasticsearch — Bulk API: index/create actions](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Elasticsearch — Set up a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/set-up-data-stream)
