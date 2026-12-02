# Alias đọc, alias ghi, is_write_index và chuyển alias nguyên tử

Trong Elasticsearch, **index** là nơi lưu document và những cấu trúc phục vụ tìm kiếm; **alias** là một tên logic trỏ tới một hoặc nhiều index (hoặc trong trường hợp tương ứng, data stream). Ứng dụng gọi alias để tìm kiếm và ghi dữ liệu, còn hệ thống có thể thay đổi index vật lý phía sau. Cơ chế này quan trọng khi đổi mapping/analyzer, tái lập chỉ mục, đưa phiên bản mới vào sử dụng, rollover dữ liệu theo thời gian hoặc thay đổi topology mà không muốn sửa endpoint của ứng dụng.

Bài thuộc chương **Index và alias** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Trọng tâm là phân biệt **alias đọc**, **alias ghi**, thiết lập **`is_write_index`**, và thực hiện **chuyển alias nguyên tử** an toàn. Các ví dụ dùng REST API; nguyên tắc áp dụng tương tự khi làm việc qua Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Đây cũng là nền tảng cho các chủ đề mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search và quản trị dữ liệu.

## 1. Index vật lý và alias logic

Giả sử ứng dụng bán hàng đang truy cập index `products-v1`. Một ngày cần đổi kiểu trường hoặc analyzer và tạo index `products-v2`. Nếu client dùng trực tiếp tên `products-v1`, việc chuyển sang index mới buộc ứng dụng thay cấu hình, deploy lại hoặc điều phối nhiều client.

Thay vì vậy, dùng hai alias ổn định:

- **`products-read`**: đích truy vấn `_search` của ứng dụng.
- **`products-write`**: đích ghi, cập nhật hoặc xóa document.

~~~mermaid
flowchart LR
    App["Ứng dụng / Java / Spring"] -->|"Search qua products-read"| RA["Alias đọc"]
    App -->|"Index qua products-write"| WA["Alias ghi"]
    RA --> V1["products-v1 (index vật lý)"]
    WA --> V1
    V2["products-v2 (index mới chuẩn bị)"]
    Switch["Chuyển alias trong một yêu cầu"] -.-> RA
    Switch -.-> WA
    RA -. "Sau cutover" .-> V2
    WA -. "Sau cutover" .-> V2
~~~

**Alias không sao chép document và không tự đồng bộ dữ liệu giữa các index.** Nó là metadata quản lý tên đích. Thay đổi alias rất nhanh so với việc di chuyển hàng triệu document, nhưng chính ứng dụng hoặc quy trình migration vẫn phải bảo đảm dữ liệu ở index mới là đầy đủ.

| Thuộc tính | Index vật lý | Alias |
| --- | --- | --- |
| Chứa shard, mapping, dữ liệu | Có | Không trực tiếp |
| Có thể dùng trong đường dẫn REST API | Có | Có, với API và cách dùng được hỗ trợ |
| Một tên có thể bao phủ nhiều index | Không | Có |
| Thích hợp cho định danh phiên bản | `products-v1`, `products-v2` | `products-read`, `products-write` |
| Tác dụng khi đổi tên đích | Phải điều chỉnh client nếu gọi trực tiếp | Client giữ alias, admin cập nhật metadata |

Để rõ ràng, bài dùng **index alias** (alias trỏ tới index thông thường). Data stream alias có quy tắc ghi riêng, được lưu ý ở phần sau.

## 2. Tạo index và hai alias ngay từ đầu

Ví dụ dưới đây giả định cluster Elasticsearch đã chạy và REST API được bảo vệ bằng cơ chế xác thực/TLS phù hợp. Gửi các request trong Kibana Dev Tools hoặc một HTTP client được cấp quyền.

### 2.1. Tạo index `products-v1`

~~~http
PUT /products-v1
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "products-read": {
      "is_write_index": false
    },
    "products-write": {
      "is_write_index": true
    }
  }
}
~~~

Trong cấu hình này:

1. **`products-v1`** là index có mapping và shard thực tế.
2. **`products-read`** được đặt `is_write_index: false` để tránh vô tình dùng nó làm đích ghi khi đang trỏ vào một index.
3. **`products-write`** được đặt `is_write_index: true` để xác định tường minh index đang nhận thao tác ghi.

Hai alias hiện cùng trỏ đến `products-v1`, nhưng có mục đích và quy tắc ghi khác nhau. Elasticsearch **không có hai loại đối tượng alias tách biệt tên là “read alias” và “write alias”**; đây là cách đặt tên, phân quyền và cấu hình nghiệp vụ. `is_write_index` là thuộc tính xác định đích ghi khi alias có khả năng tham chiếu nhiều index.

### 2.2. Ghi qua alias ghi

~~~http
PUT /products-write/_doc/p-1001?require_alias=true&refresh=wait_for
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1290000,
  "status": "active",
  "updated_at": "2026-11-29T08:00:00Z"
}
~~~

Elasticsearch nhận đích `products-write`, xác định **write index** là `products-v1` rồi gửi thao tác tới shard phù hợp. Document thực sự nằm trong `products-v1`; alias chỉ đóng vai trò tên đích.

Tham số **`require_alias=true`** yêu cầu đích ghi là alias thay vì cho phép dùng trực tiếp một tên index ở những API hỗ trợ tham số này. Nó giúp phát hiện trường hợp client nhập sai alias hoặc vô tình ghi vào index vật lý. Tham số **`refresh=wait_for`** được dùng cho bài lab để chờ dữ liệu xuất hiện trong search; trong tải ghi lớn, nên chọn chiến lược refresh theo yêu cầu hiệu năng và độ trễ.

### 2.3. Tìm qua alias đọc

~~~http
GET /products-read/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "price": { "lte": 1500000 } } }
      ]
    }
  }
}
~~~

Kết quả có thể chứa hit với trường `_index: "products-v1"`, vì Elasticsearch vẫn lưu document tại index vật lý. Client có thể tiếp tục dùng `products-read` ngay cả sau khi index nền đổi sang `products-v2`.

## 3. Alias đọc có thể trỏ tới nhiều index

**Index alias dùng cho search có thể trỏ tới một hoặc nhiều index.** Ví dụ, hệ thống log có các index thời gian `events-2026-10` và `events-2026-11`; một alias `events-read` bao phủ cả hai. Các index vật lý phải tồn tại trước khi thêm alias.

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "events-2026-10",
        "alias": "events-read"
      }
    },
    {
      "add": {
        "index": "events-2026-11",
        "alias": "events-read"
      }
    }
  ]
}
~~~

Sau đó:

~~~http
GET /events-read/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

Elasticsearch tìm kiếm trên những shard liên quan của **cả hai index** rồi phối hợp kết quả. Điểm cần kiểm tra khi alias bao phủ nhiều index:

- Mapping và analyzer của các trường được truy vấn có **tương thích** hay không; cùng tên field nhưng kiểu khác nhau có thể dẫn tới lỗi hoặc kết quả khó so sánh.
- Kết quả đến từ nhiều index, nên **`_id` có thể trùng nhau giữa các index**. Khi cần định danh duy nhất một hit, phải xét cả `_index` và `_id`.
- Truy vấn quá nhiều index/shard có thể tăng fan-out, CPU, bộ nhớ và độ trễ. Alias không loại bỏ chi phí tìm kiếm phân tán.
- Các API không phục vụ search hoặc ghi có thể có quy tắc riêng khi alias trỏ nhiều index; không mặc định mọi API đều chấp nhận tập đích nhiều index.

### 3.1. Alias có filter

Index alias có thể kèm **filter** để hạn chế document khi thực hiện các truy vấn thuộc Query DSL. Ví dụ chỉ hiển thị sản phẩm đang hoạt động:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-active",
        "filter": {
          "term": {
            "status": "active"
          }
        }
      }
    }
  ]
}
~~~

Lúc này `GET /products-active/_search` sẽ kết hợp filter của alias với truy vấn của người dùng. Nhưng **alias filter không phải cơ chế phân quyền**: filter alias được áp dụng cho Query DSL và **không được áp dụng như một lớp bảo vệ tương đương cho thao tác lấy document bằng ID**. Không dựa vào filtered alias để cô lập dữ liệu giữa khách hàng; cần thiết kế role/privilege, document-level security hoặc lớp ứng dụng có kiểm soát quyền phù hợp.

### 3.2. Alias routing

Alias còn hỗ trợ **`routing`**, **`search_routing`** và **`index_routing`** để hướng yêu cầu đến shard theo routing value phù hợp:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "tenant-orders-v1",
        "alias": "tenant-a-orders",
        "filter": {
          "term": { "tenant_id": "tenant-a" }
        },
        "search_routing": "tenant-a",
        "index_routing": "tenant-a"
      }
    }
  ]
}
~~~

Ví dụ giả định `tenant-orders-v1` đã tồn tại và các document của tenant này được ghi theo routing value tương ứng. **Routing chỉ chính xác khi toàn bộ cách lập chỉ mục và tra cứu thống nhất**, không chỉ vì thêm alias mới. Nó giúp hạn chế shard cần tìm, nhưng không thay thế kiểm soát quyền truy cập. Khi alias có nhiều routing value, cần hiểu cách Elasticsearch diễn giải chúng cho search/index ở phiên bản đang dùng.

## 4. Alias ghi và quy tắc is_write_index

Điểm cốt lõi: một alias có thể đọc từ **nhiều index**, nhưng thao tác ghi qua index alias phải xác định được **duy nhất một write index**.

| Tình trạng của alias index | `is_write_index` | Ghi qua alias? | Giải thích |
| --- | --- | --- | --- |
| Trỏ đúng **một index** | Không khai báo | **Có** | Elasticsearch có thể coi index duy nhất là write index |
| Trỏ đúng **một index** | `true` | **Có** | Đích ghi được chỉ định tường minh |
| Trỏ đúng **một index** | `false` | **Không** | Đã tắt khả năng ghi qua alias |
| Trỏ **nhiều index** | Không index nào là `true` | **Không** | Không có write index duy nhất để chọn |
| Trỏ **nhiều index** | Đúng một index là `true` | **Có** | Chỉ ghi vào index được chỉ định |
| Trỏ **nhiều index** | Cố khai báo nhiều write index | **Cấu hình không hợp lệ** | Không thể có hai write index cho cùng một alias |

Khuyến nghị cho ứng dụng: **đặt `is_write_index: true` tường minh cho alias ghi**, kể cả khi alias hiện chỉ trỏ một index. Cách này làm hành vi rõ ràng và tránh lỗi bất ngờ khi alias sau này được mở rộng.

### 4.1. Ví dụ nhiều index nhưng chỉ một nơi nhận ghi

Giả sử `logs-000001` và `logs-000002` đã tồn tại:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "logs-000001",
        "alias": "logs-write",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "logs-000002",
        "alias": "logs-write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Khi đó `PUT /logs-write/_doc/log-100` ghi vào `logs-000002`, còn search qua `logs-write` có thể bao gồm dữ liệu của **cả hai** index. Tên alias chứa chữ “write” **không có nghĩa chỉ đọc được index ghi hiện tại**.

Nếu muốn tập search khác tập index nhận ghi, dùng **hai alias**: `logs-read` cho các index cần tìm kiếm và `logs-write` cho write index. Sự tách biệt này giúp ứng dụng tránh phụ thuộc vào danh sách index vật lý.

### 4.2. Lưu ý với data stream alias

Data stream alias cũng có write target, nhưng **không tự suy ra write data stream chỉ vì alias trỏ một data stream**. Cần đặt `is_write_index` phù hợp. Ngoài ra, data stream yêu cầu mô hình append-oriented với các quy tắc ghi riêng, như dùng thao tác `create` khi thêm document vào data stream. Đừng áp dụng máy móc các lệnh cập nhật index alias của bài này cho data stream.

## 5. Chuyển alias nguyên tử là gì?

Để đổi `products-read` và `products-write` từ `products-v1` sang `products-v2`, Elasticsearch hỗ trợ **Update aliases API**:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-read", "is_write_index": false } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
~~~

Các thao tác alias hợp lệ được áp dụng trong **một cập nhật metadata nguyên tử** của cluster. Nghĩa là không tạo một bước trung gian có chủ đích kiểu “xóa alias bằng request thứ nhất, đợi, rồi thêm bằng request thứ hai” khiến client không biết alias trỏ đâu. Cần kiểm tra kết quả `acknowledged`/`errors` và trạng thái alias sau khi gọi; một số trường hợp lỗi trong danh sách actions có thể trả thông tin kết quả theo từng action, nên **không kết luận thành công chỉ vì HTTP status thuận lợi**.

**Nguyên tử của alias metadata không phải giao dịch dữ liệu.** Lệnh trên:

- Không copy document từ v1 sang v2.
- Không tự chờ công việc `_reindex` hoàn tất.
- Không khóa tất cả request đang thực thi hoặc đồng bộ mọi client tức thời theo đồng hồ chung.
- Không tự giải quyết document vừa được ghi vào v1 trong lúc chuyển.
- Không tự bảo đảm v2 có mapping, analyzer, dữ liệu hoặc replica đúng yêu cầu.

Vì vậy, “chuyển alias không dừng dịch vụ” cần cả **kế hoạch đồng bộ dữ liệu** chứ không chỉ một lệnh `POST /_aliases`.

## 6. Quy trình chuyển index v1 → v2 có kiểm soát

Giả sử cần đổi cấu trúc index sản phẩm để cải thiện tìm kiếm tiếng Việt. Một số thay đổi mapping/analyzer không thể áp dụng trực tiếp lên dữ liệu đã index; phương án phổ biến là tạo index mới, reindex rồi đổi alias.

~~~mermaid
flowchart TD
    A["products-v1 đang phục vụ qua alias"] --> B["Tạo products-v2 với mapping/analyzer mới"]
    B --> C["Reindex dữ liệu từ v1 sang v2"]
    C --> D["Đối soát số lượng và chất lượng dữ liệu"]
    D --> E["Tạm dừng ghi hoặc đồng bộ delta cuối"]
    E --> F["POST /_aliases: chuyển read + write nguyên tử"]
    F --> G["Kiểm tra read/write; khôi phục dòng ghi"]
    G --> H["Theo dõi, giữ v1 đủ lâu để dự phòng"]
~~~

### Bước 1. Index v1 đang phục vụ

Từ phần 2, hệ thống đã có `products-v1` với:

~~~text
products-read  -> products-v1 (is_write_index=false)
products-write -> products-v1 (is_write_index=true)
~~~

Ứng dụng dùng các tên logic này trong cấu hình. Nếu một bộ phận vẫn ghi trực tiếp vào `products-v1`, quy trình chuyển alias sẽ không kiểm soát được toàn bộ đường ghi; cần nhận diện và sửa trước khi cutover.

### Bước 2. Tạo index v2 với mapping mới

Ví dụ đổi trường `name` sang cấu hình có **multi-field**:

~~~http
PUT /products-v2
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

Ví dụ chỉ dùng multi-field để minh họa. Nếu đổi analyzer thật, cần thiết kế tokenizer, filter, normalizer và kiểm thử với bộ dữ liệu tiếng Việt phù hợp **trước khi** lập chỉ mục hàng loạt. Kiểm tra số primary shard/replica, refresh, lifecycle và bảo mật của index mới trước khi đưa vào sử dụng.

### Bước 3. Reindex document

~~~http
POST /_reindex
Content-Type: application/json

{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Lệnh `_reindex` sao chép document theo phép đọc nguồn và ghi đích; **không tự sao chép toàn bộ cấu hình, settings, mapping, alias hay index template**. Do đó bước tạo v2 phải được làm trước. Kết quả reindex cần được kiểm tra `created`, `updated`, `failures`, số document và những bất thường về dữ liệu.

Ở chế độ thực thi bất đồng bộ, đợi task hoàn tất và kiểm tra kết quả task trước khi thực hiện cutover. Không cho rằng request được chấp nhận đồng nghĩa toàn bộ dữ liệu đã chuyển xong.

### Bước 4. Xử lý các thay đổi phát sinh trong lúc reindex

Đây là bước quan trọng nhất về **tính đúng đắn của dữ liệu**. Trong lúc v1 đang nhận ghi, reindex có thể không mang theo các thay đổi đến sau thời điểm chụp trạng thái nguồn. Ví dụ:

~~~text
09:00  Bắt đầu reindex, đọc sản phẩm p-100 có giá 1.000.000
09:01  Ứng dụng cập nhật p-100 trong v1 thành 900.000
09:02  Reindex hoàn tất; v2 vẫn có thể chứa giá cũ
09:03  Chuyển alias nếu không đối soát -> ứng dụng thấy dữ liệu lỗi thời
~~~

Cần chọn một phương án nhất quán với nghiệp vụ:

1. **Cửa sổ tạm dừng ghi ngắn:** tạm ngừng các thao tác thay đổi dữ liệu, đồng bộ nốt phần thay đổi còn thiếu hoặc reindex lại phần cần thiết, kiểm tra rồi chuyển alias trước khi mở ghi trở lại.
2. **CDC/outbox/event replay:** lưu sự kiện thay đổi và phát lại tất cả thao tác create/update/delete sang v2 theo thứ tự được kiểm soát; đồng bộ đến một mốc nhất quán rồi cutover.
3. **Dual-write có kiểm soát:** ghi vào cả v1 và v2 trong giai đoạn chuyển tiếp, có retry, idempotency và đối soát; phải xử lý ghi một nơi thành công, một nơi thất bại hoặc sự kiện đến sai thứ tự.

Không chỉ so sánh **`_count`**: số lượng bằng nhau chưa chứng minh nội dung giống nhau, đặc biệt với document được cập nhật hoặc xóa trong quá trình chuyển. Nên đối soát theo ID/phiên bản/timestamp có tính đến semantics update và các phép xóa; kiểm tra vài truy vấn điển hình sau khi reindex.

### Bước 5. Chuyển hai alias trong một yêu cầu

Sau khi v2 đã đạt tính nhất quán mong muốn và luồng ghi được kiểm soát, thực hiện **đúng một request** `POST /_aliases` như ở phần 5. Đó là thời điểm tên logic chuyển từ v1 sang v2.

Nếu có hệ thống tìm kiếm và ghi tách rời, chuyển hai alias trong cùng request giúp tránh trạng thái được thiết kế sai như “read đã ở v2 nhưng write vẫn ghi v1” trong một khoảng chuyển đổi có chủ ý. Tuy nhiên các request **đang chạy** vẫn cần được tính đến trong phương án đồng bộ và đối soát.

### Bước 6. Kiểm tra sau chuyển và mở ghi

~~~http
# Xem đích của từng alias
GET /_alias/products-read
GET /_alias/products-write

# Thử truy vấn qua alias đọc
GET /products-read/_search
Content-Type: application/json

{
  "query": {
    "term": { "category": "audio" }
  }
}

# Thử ghi qua alias ghi
PUT /products-write/_doc/p-verify?require_alias=true&refresh=wait_for
Content-Type: application/json

{
  "name": "Sản phẩm kiểm tra",
  "category": "test",
  "price": 1000,
  "status": "active",
  "updated_at": "2026-11-29T09:00:00Z"
}

# Xác nhận kết quả ghi đã đến index mới
GET /products-read/_doc/p-verify
~~~

Ví dụ ghi document `p-verify` là thao tác **thay đổi dữ liệu** và chỉ thích hợp trong index thử nghiệm hoặc khi có quy trình tạo dữ liệu test đã được cho phép. Với production, thường kiểm tra bằng lệnh đọc, telemetry và request nghiệp vụ đã được lên kế hoạch.

Sau khi cutover, kiểm tra `_index` trong kết quả khi phù hợp và xác nhận nó là `products-v2`. Theo dõi lỗi ghi, lỗi tìm kiếm, độ trễ refresh, tài nguyên shard, query latency và các sự kiện đồng bộ. Chỉ xóa `products-v1` khi đã qua thời gian quan sát và có phương án khôi phục phù hợp.

## 7. Rollback: alias đảo ngược không có nghĩa dữ liệu tự quay lại

Về mặt metadata, có thể dùng một yêu cầu `POST /_aliases` để đổi từ v2 về v1. Nhưng nếu v2 đã nhận ghi mới sau cutover, **v1 không tự chứa những thay đổi đó**. Rollback alias ngay lập tức có thể làm mất khả năng nhìn thấy các thao tác mới hoặc khiến dữ liệu cũ xuất hiện trở lại.

Trước rollback cần:

- Xác định lý do, phạm vi và ảnh hưởng của lỗi.
- Đóng băng hoặc kiểm soát đường ghi theo kế hoạch.
- Đồng bộ/phát lại các thay đổi trên v2 về v1 nếu thực sự muốn phục vụ lại v1.
- Đối soát dữ liệu, schema và các yêu cầu tìm kiếm sau khôi phục.
- Chuyển alias trong một request và giám sát kết quả.

**Snapshot/restore** là cơ chế dự phòng khi dữ liệu bị xóa nhầm/hỏng hoặc cần phục hồi theo điểm thời gian, còn alias là công cụ điều phối tên đích. Replica và alias không thay thế snapshot.

## 8. Rollover alias: quan hệ với is_write_index

Ngoài migration phiên bản, `is_write_index` rất hữu ích cho dữ liệu tăng liên tục, chẳng hạn log hoặc sự kiện. Ví dụ khởi tạo index:

~~~http
PUT /events-000001
Content-Type: application/json

{
  "aliases": {
    "events-write": {
      "is_write_index": true
    }
  }
}
~~~

Sau đó có thể yêu cầu rollover trên alias:

~~~http
POST /events-write/_rollover
Content-Type: application/json

{
  "conditions": {
    "max_primary_shard_size": "50gb"
  }
}
~~~

Khi điều kiện được đáp ứng, Elasticsearch có thể tạo index mới theo tên tăng dần, chẳng hạn `events-000002`, và cập nhật **write index** của `events-write` sang index mới. Index cũ vẫn có thể tiếp tục nằm dưới alias để phục vụ tìm kiếm, nhưng không còn là đích ghi.

Lưu ý rằng rollover **không phải reindex**: nó mở một nơi ghi mới, không di chuyển các document cũ. Chính sách lifecycle có thể tự động hóa rollover trong những cách triển khai phù hợp. Nếu dùng **alias đọc riêng** như `events-read`, cần cấu hình index template/chính sách để các index mới cũng được gắn alias đọc theo thiết kế; không mặc định rollover một alias sẽ tự cập nhật mọi alias khác.

## 9. Kiểm tra và quan sát alias

Các API hữu ích:

~~~http
# Xem tất cả alias
GET /_cat/aliases?v

# Xem alias theo tên
GET /_alias/products-read
GET /_alias/products-write

# Xem các alias gắn với một index
GET /products-v2/_alias

# Xem thông tin index và số document của index vật lý
GET /products-v1/_count
GET /products-v2/_count

# Kiểm tra tình trạng shard của index mới
GET /_cat/shards/products-v2?v
GET /_cluster/health/products-v2
~~~

Trong kết quả `GET /_alias/products-write`, kiểm tra alias được gắn với index nào và giá trị `is_write_index`. **CAT API** tiện cho người vận hành đọc nhanh; chương trình tự động nên ưu tiên JSON API để có cấu trúc dữ liệu ổn định.

Kiểm tra thêm:

1. **Đích alias:** alias đọc và ghi có đúng index dự kiến không; alias ghi có đúng một write index không.
2. **Mapping:** các field được Query DSL, filter, aggregation và sort sử dụng có đúng kiểu dữ liệu không.
3. **Dữ liệu:** các document cần thiết đã chuyển đủ; cập nhật/xóa đồng thời đã được xử lý.
4. **Sức khỏe cluster:** shard, replica, phân bổ tài nguyên và độ trễ truy vấn có đáp ứng yêu cầu không.
5. **Quyền:** tài khoản ứng dụng có quyền tối thiểu để search qua alias đọc và ghi qua alias ghi; admin có quyền quản lý alias/index.

## 10. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng giải quyết |
| --- | --- | --- |
| Ghi qua alias bị lỗi vì không có write index | Alias trỏ nhiều index nhưng không index nào được đặt `is_write_index: true` | Chỉ định đúng một write index |
| Ghi qua alias đọc bị từ chối | Alias được cấu hình `is_write_index: false` | Dùng alias ghi được chỉ định |
| `_search` trả dữ liệu cũ sau cutover | v2 chưa được đồng bộ delta, client dùng index vật lý, cache hoặc request đang chạy | Kiểm tra target alias, luồng đồng bộ, request path và refresh |
| Alias trỏ index mới nhưng tìm kiếm lỗi | Mapping/analyzer giữa các phiên bản khác nhau, truy vấn chưa tương thích | Kiểm tra mapping v2 và chạy query regression trước cutover |
| Ghi vào index tên gần giống alias ngoài ý muốn | Typo và cơ chế tự tạo index | Dùng `require_alias=true`, kiểm soát auto-create và quyền ứng dụng |
| `_reindex` hoàn tất nhưng dữ liệu thiếu | Dữ liệu thay đổi trong lúc reindex hoặc task có failures | Đối soát, phát lại delta và kiểm tra log/task |
| Rollback làm mất cập nhật mới | V1 không nhận những ghi sau khi chuyển sang v2 | Đồng bộ dữ liệu ngược/khôi phục có kế hoạch trước khi đảo alias |
| Filter alias không ngăn lấy document theo ID | Alias filter không phải cơ chế bảo mật | Áp dụng phân quyền phù hợp, không dùng filter làm ranh giới tenant |
| Rollover không có document mới trên alias đọc riêng | Alias đọc chưa được gắn cho index vừa tạo | Kiểm tra index template và thao tác thêm alias |

**Tuyệt đối phân biệt** action `remove` trong API `/_aliases` (gỡ tên alias khỏi index) với action **`remove_index`** (xóa index). Trong kế hoạch cutover, dùng `remove` để giữ lại v1 cho việc đối soát hoặc rollback; chỉ xóa index khi đã có quyết định và phương án phục hồi phù hợp.

## 11. Ứng dụng Java và Spring Data Elasticsearch nên sử dụng alias thế nào?

Đối với ứng dụng Java/Spring, có thể giữ tên đích ở cấu hình:

~~~yaml
search:
  products:
    read-alias: products-read
    write-alias: products-write
~~~

Dịch vụ tìm kiếm thực hiện `GET /products-read/_search`, dịch vụ tạo/cập nhật document dùng `products-write`. Nhờ đó, thay đổi `products-v1` → `products-v2` được xử lý trong cluster mà không phải đổi index name ở nhiều service.

Ví dụ hướng dùng **Elasticsearch Java API Client** (minh họa với một class DTO `ProductDoc` đã được khai báo):

~~~java
// Ghi vào write alias; ProductDoc là DTO của ứng dụng
client.index(i -> i
    .index("products-write")
    .id("p-1001")
    .document(productDoc)
);

// Tìm qua read alias
var results = client.search(s -> s
    .index("products-read")
    .query(q -> q.match(m -> m
        .field("name")
        .query("tai nghe bluetooth")
    )),
    ProductDoc.class
);
~~~

Trong **Spring Data Elasticsearch**, có thể truyền `IndexCoordinates.of("products-read")` cho thao tác tìm kiếm và `IndexCoordinates.of("products-write")` cho thao tác lưu/ghi qua `ElasticsearchOperations`. Nếu dùng repository với tên index cố định, hãy cân nhắc cấu hình/thiết kế sao cho đường đọc và ghi dùng đúng alias; mặc định repository không tự biết hai alias có mục đích khác nhau.

Các client vẫn phải quản lý timeout, retry và nhận diện lỗi khi alias đang thay đổi hoặc cluster không khả dụng. Một retry ghi cùng `_id` có thể là thao tác thay thế document, còn ghi tạo ID tự động có thể phát sinh trùng bản ghi; cần thiết kế idempotency phù hợp với nghiệp vụ. Alias giúp ổn định tên đích, **không giải quyết ngữ nghĩa retry hay tính nhất quán giao dịch giữa hệ thống nguồn và index tìm kiếm**.

## 12. Bài thực hành tự kiểm tra

Thực hiện trên **index thử nghiệm**:

1. Tạo `products-v1` cùng `products-read` (`is_write_index: false`) và `products-write` (`is_write_index: true`). Ghi ba sản phẩm qua alias ghi, sau đó truy vấn qua alias đọc.
2. Thử ghi một document vào `products-read`. Giải thích vì sao yêu cầu bị từ chối khi read alias được đặt `is_write_index: false`.
3. Tạo `products-v2` với mapping mới, reindex từ v1 sang v2. So sánh số lượng, ID, nội dung và các truy vấn quan trọng.
4. Tạm dừng ghi trong lab và gửi **một** request `POST /_aliases` để chuyển cả hai alias. Dùng `GET /_alias/products-read` và `GET /_alias/products-write` kiểm tra kết quả.
5. Ghi `p-verify` qua `products-write`, rồi tìm qua `products-read`. Xác nhận trường `_index` của kết quả là `products-v2`.
6. Tạo alias `events-read` trỏ hai index hiện có. Quan sát search trả dữ liệu từ nhiều index; nêu rủi ro nếu hai index có mapping không tương thích.
7. Giải thích ba tình huống: alias có một index không khai báo `is_write_index`; alias có hai index không khai báo write index; alias có hai index nhưng một index đặt `is_write_index: true`.
8. Một hệ thống cập nhật sản phẩm trong lúc `_reindex` chạy. Chỉ ra vì sao số document v1 và v2 bằng nhau vẫn chưa đủ để kết luận có thể cutover; thiết kế phương án catch-up hoặc tạm dừng ghi.

## 13. Tổng kết

**Alias đọc** cho phép ứng dụng tìm trên một hoặc nhiều index mà không phụ thuộc tên index vật lý. **Alias ghi** xác định đường ghi ổn định; khi alias tham chiếu nhiều index, phải có **duy nhất một write index** bằng `is_write_index: true`. Trong cùng một request `POST /_aliases`, Elasticsearch có thể **thay đổi metadata alias nguyên tử**, giúp chuyển cả đường đọc và ghi sang phiên bản index mới.

Điều kiện quyết định một lần chuyển đổi có an toàn hay không nằm ở **tính đầy đủ của dữ liệu và kiểm soát đường ghi**: mapping v2 đã được thử nghiệm, reindex và delta đã hoàn tất, thao tác đồng thời được xử lý, alias được kiểm tra sau cutover, và có kế hoạch rollback/snapshot. Những nguyên tắc đó giúp triển khai thay đổi mapping/analyzer, tối ưu search và quản lý vòng đời index mà vẫn giữ một API ổn định cho hệ thống ứng dụng.
