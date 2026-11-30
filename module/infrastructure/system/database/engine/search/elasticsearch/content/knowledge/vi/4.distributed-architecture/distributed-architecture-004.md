# Định tuyến document bằng _id, _routing và lựa chọn shard

## 1. Bài toán: Elasticsearch biết document nằm ở shard nào?

Trong Elasticsearch, một **index** được chia thành các **primary shard**; mỗi primary shard có thể có các **replica** để tăng khả năng chịu lỗi và phục vụ đọc. Khi ứng dụng gửi một document tới index, Elasticsearch phải xác định **primary shard nào sở hữu document ấy**. Nếu không có quy tắc định tuyến ổn định, những lần đọc, cập nhật và xóa theo ID có thể không tìm lại được document đã ghi.

Bài này thuộc chương **Kiến trúc phân tán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Kiến thức về định tuyến là cầu nối giữa REST API, cách lưu document và các chủ đề tiếp theo: mapping, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài này, người học có thể:

- Phân biệt **index**, **document `_id`**, **metadata `_routing`**, **primary shard**, **replica shard** và **node**.
- Mô tả cách Elasticsearch chọn primary shard từ routing key, bao gồm thay đổi công thức theo phiên bản.
- Thực hiện CRUD và search nhất quán khi sử dụng **custom routing**.
- Hiểu vì sao chọn routing key kém có thể tạo **hot shard** hoặc vô tình lưu nhiều document cùng `_id`.
- Dùng `_search_shards` để kiểm tra những shard tham gia truy vấn và lựa chọn giữa routing thường với partitioned routing.
- Biết ranh giới giữa **document routing**, **search shard routing**, **replica selection** và **shard allocation**.

> **Phạm vi:** Các ví dụ giả định một index thường trên Elasticsearch có hỗ trợ cấu hình shard/routing tương ứng. Trong Elastic Cloud Serverless hoặc một index mode đặc biệt, các setting và API quản trị có thể bị giới hạn; cần kiểm tra phiên bản và dịch vụ đang dùng.

## 2. Shard, replica và vai trò của coordinating node

Một cluster có nhiều node, nhưng **node không phải đơn vị định danh document**. Index xác định tập primary shard; mỗi primary shard chứa một phần document của index. Replica là bản sao của một primary shard, không phải một phần dữ liệu mới.

~~~mermaid
flowchart TD
    A["Ứng dụng gửi PUT /orders/_doc/1001"] --> B["Node nhận request: coordinating node"]
    B --> C["Tính shard đích từ _routing hoặc _id"]
    C --> D["Primary shard P2"]
    D --> E["Ghi và sao chép theo cơ chế replication"]
    E --> F["Replica của P2 (nếu cấu hình)"]
    B -. "Dựa vào metadata cluster" .-> G["Vị trí shard trên các node"]
~~~

Ví dụ index có **4 primary shard** và **1 replica cho mỗi primary**: các shard logic là P0, P1, P2, P3; có thêm 4 bản sao replica. **Số lựa chọn của hàm định tuyến vẫn là 4 primary shard**, không phải 8 bản primary + replica. Việc shard copy đang nằm ở node nào có thể thay đổi khi cân bằng tải, node lỗi hoặc cluster mở rộng; routing key vẫn được dùng để xác định **shard logic**.

| Khái niệm | Trả lời câu hỏi | Lưu ý |
|---|---|---|
| Index | Document thuộc tập dữ liệu nào? | Ví dụ `orders-v1` |
| `_id` | Document có ID nào trong index? | Có thể do ứng dụng cung cấp hoặc Elasticsearch sinh |
| `_routing` | Giá trị nào được băm để xác định shard? | Mặc định lấy từ `_id`; có thể tùy chỉnh |
| Primary shard | Phân vùng logic nào sở hữu document? | Quyết định từ routing key và cấu hình index |
| Replica shard | Bản sao dữ liệu của primary nào? | Tăng khả dụng và năng lực đọc |
| Node | Tiến trình/máy nào đang giữ shard copy? | Do cơ chế allocation của cluster quyết định |
| Coordinating node | Ai tiếp nhận request và điều phối đến shard? | Node nhận request có thể đảm nhiệm vai trò này |

**Chọn shard** ở đây nghĩa là chọn **primary shard logic** cho một document. Nó khác với chọn **node vật lý** hoặc chọn **replica copy** để chạy một truy vấn đọc.

## 3. Định tuyến mặc định bằng `_id`

Mỗi document có metadata `_id`. Khi lập chỉ mục mà **không gửi custom routing**, Elasticsearch dùng chính `_id` làm giá trị mặc định của `_routing`.

Ví dụ:

~~~http
PUT /orders/_doc/order-1001
Content-Type: application/json

{
  "customer_id": "customer-17",
  "total": 1250000,
  "status": "paid"
}
~~~

Document có ID `order-1001`, và routing value mặc định cũng là `order-1001`. Elasticsearch thực hiện hàm băm trên giá trị routing để chọn primary shard. Ứng dụng **không cần biết shard number** để gọi:

~~~http
GET /orders/_doc/order-1001
~~~

Điểm quan trọng:

1. Với **cùng index, cùng routing value và cùng quy tắc định tuyến**, kết quả luôn là cùng shard logic.
2. Hai ID khác nhau **có thể** vào cùng shard; hàm băm giúp phân bố, không đảm bảo mỗi ID một shard.
3. Hash không quyết định node vật lý: cluster có thể di chuyển shard giữa các node.
4. Nếu đổi routing key, kết quả có thể chuyển sang shard khác, mặc dù `_id` không đổi.
5. Nếu ứng dụng cần truy vấn nhiều document theo `customer_id`, mặc định dùng `_id` không bảo đảm các document của cùng khách hàng được gom vào cùng shard.

### 3.1. Công thức chọn shard: phân biệt phiên bản Elasticsearch

**Elasticsearch 9.4.0 trở lên — đối với index được tạo mới ở phiên bản này:**

~~~text
shard_num = hash(_routing) % num_primary_shards
~~~

Trong đó `num_primary_shards` đến từ `index.number_of_shards`; `hash` là hàm băm do Elasticsearch thực hiện. Với index **4 primary shard**, kết quả shard number thuộc tập `0, 1, 2, 3`.

**Index tạo trước Elasticsearch 9.4.0** giữ công thức routing cũ, kể cả khi cluster được nâng cấp:

~~~text
routing_factor = num_routing_shards / num_primary_shards
shard_num = (hash(_routing) % num_routing_shards) / routing_factor
~~~

Trong đó phép chia ở bước chọn shard là **chia nguyên**; `num_routing_shards` liên quan đến setting `index.number_of_routing_shards`. Giá trị này được dùng trong quy tắc phân bố trước 9.4 và hỗ trợ kế hoạch split index. Không nên thay công thức cũ bằng `hash(_routing) % num_primary_shards` khi phân tích một index legacy.

**Tại sao phải phân biệt?** Hai index có cùng tên field, cùng số primary shard, cùng document/routing key nhưng được **tạo ở các phiên bản khác nhau** có thể cho ra phân bố shard khác nhau. Nâng cấp cluster không tự đổi công thức của index hiện có; tuy nhiên **reindex sang index tạo mới** có thể đổi phân bố. Vì vậy, khi kiểm tra routing, cần biết **creation version của index**, không chỉ phiên bản node hiện chạy.

> Không nên tự cài đặt lại hàm băm trong code Java để quyết định “gửi đến node X”. Elasticsearch sở hữu quy tắc định tuyến, và cách tính có khác biệt theo phiên bản. Hãy gửi request tới endpoint của cluster và dùng `_search_shards` để quan sát shard liên quan.

### 3.2. Ví dụ tính toán minh họa

Giả sử một index mới theo quy tắc 9.4+ có 4 primary shard, và một routing key có giá trị băm **giả định** là 13:

~~~text
num_primary_shards = 4
hash(routing_key)    = 13  (giả định để minh họa)
shard_num            = 13 % 4 = 1
~~~

Document đi tới **primary shard 1**, sau đó dữ liệu được replication tới replica tương ứng nếu có. Số 13 ở đây không phải kết quả băm thật của chuỗi nào trong Elasticsearch. Với index legacy, phải áp dụng công thức và `num_routing_shards` tương ứng của chính index ấy.

## 4. Custom routing bằng `_routing`: mục đích và cơ chế

**Custom routing** là việc ứng dụng chủ động chọn routing key thay vì để Elasticsearch dùng `_id`. Trong REST API, routing key thường được truyền dưới dạng **query parameter `routing`**. Metadata gắn với document gọi là **`_routing`**.

Ví dụ hệ thống nhiều cửa hàng (*multi-tenant*) lưu đơn hàng:

~~~http
PUT /orders/_doc/shop17_order1001?routing=shop-17
Content-Type: application/json

{
  "tenant_id": "shop-17",
  "order_id": "order-1001",
  "total": 1250000
}
~~~

Phần `?routing=shop-17` bảo Elasticsearch định tuyến theo **shop-17**. Field `"tenant_id": "shop-17"` trong JSON là dữ liệu nghiệp vụ để lọc/tổng hợp; nó **không tự động** trở thành routing key. Nếu request không có tham số `routing`, document mặc định được route theo `_id`, dù JSON có `tenant_id`.

Với **routing không phân vùng** (mặc định, `routing_partition_size = 1`), mọi document trong cùng index có **cùng routing value** được tính vào **cùng primary shard**. Điều đó giúp một truy vấn chỉ quan tâm tới một tenant có thể giới hạn số shard bị truy vấn.

~~~mermaid
flowchart LR
    A["order A, routing=shop-17"] --> S["Hash(shop-17)"]
    B["order B, routing=shop-17"] --> S
    C["order C, routing=shop-28"] --> T["Hash(shop-28)"]
    S --> P["Một primary shard"]
    T --> Q["Một primary shard (có thể trùng P)"]
~~~

**Cùng routing ⇒ cùng shard. Khác routing ⇏ bắt buộc khác shard.** Hai tenant khác nhau có thể có hash rơi vào cùng primary shard, vì số primary shard hữu hạn.

### 4.1. Khi nào custom routing hữu ích?

- **Tìm kiếm theo tenant/khách hàng**: phần lớn truy vấn đều giới hạn đúng một tenant, và ứng dụng biết tenant ID ngay từ request.
- **Nhóm document có quan hệ cần ở cùng shard**: một số thiết kế parent/child dùng `join` yêu cầu cùng shard cho parent và child, routing theo ID tổ tiên phù hợp.
- **Giảm fan-out**: một tìm kiếm trên một tenant với `routing` có thể chạm ít shard hơn so với tìm toàn index.
- **Tăng tính dự đoán cho workload theo tenant**: dễ phân tích nhóm request nào cùng chia sẻ một primary shard.

Custom routing **không tự động** tăng throughput hay tiết kiệm tài nguyên trong mọi trường hợp. Nếu một tenant chiếm đa số lưu lượng, việc gom toàn bộ tenant vào một primary shard có thể gây nghẽn dù cluster còn các node nhàn rỗi.

### 4.2. Khi nào không nên chọn custom routing?

- Truy vấn thường xuyên cần tìm **toàn bộ index** hoặc liên tenant; routing giới hạn shard không có nhiều lợi ích.
- Có một vài tenant quá lớn, tăng trưởng không đều và thường xuyên gây **hot shard**.
- Ứng dụng không bảo đảm giữ, truyền và khôi phục được routing key trong mọi đường ghi/đọc/sửa/xóa.
- Cần thay đổi tenant ID sau khi document đã được ghi; thay routing không phải là cập nhật đơn giản một field.
- Yêu cầu bảo mật phân tách tenant: routing **không phải** cơ chế cấp quyền hay cách ly dữ liệu.

## 5. Phải dùng lại cùng routing key cho CRUD

Đối với document ghi bằng custom routing, các thao tác theo ID cần truyền **đúng routing value đã dùng lúc ghi**:

| Thao tác | Endpoint | Routing cần truyền? |
|---|---|---|
| Index document | `PUT /orders/_doc/{id}?routing=shop-17` | Có, để chọn shard ban đầu |
| Get theo ID | `GET /orders/_doc/{id}?routing=shop-17` | Có, để tra đúng shard |
| Update một phần | `POST /orders/_update/{id}?routing=shop-17` | Có, để cập nhật đúng document |
| Delete theo ID | `DELETE /orders/_doc/{id}?routing=shop-17` | Có, để xóa đúng document |
| Search trong tenant | `POST /orders/_search?routing=shop-17` | Nên có nếu chỉ tìm tenant đó |
| Search toàn index | `POST /orders/_search` | Bỏ routing để cho phép tìm trên mọi shard liên quan |

Nếu quên routing ở **GET**, Elasticsearch có thể tìm trên shard suy ra từ `_id`, rồi trả **404/not found** mặc dù document vẫn tồn tại ở shard được custom-route. Với **PUT cùng ID nhưng routing khác**, có thể xuất hiện **hai document có cùng `_id` trên hai shard**. Không nên xem `_id` là ràng buộc duy nhất toàn index khi đã sử dụng custom routing; ứng dụng phải tự bảo đảm tính duy nhất của định danh nghiệp vụ trong phạm vi index.

Một sơ đồ giúp hình dung:

~~~text
Index orders (4 primary shards)
  PUT id=1001, routing=shop-17  ---> shard được hash(shop-17) chọn
  GET id=1001, routing=shop-17  ---> cùng shard --> tìm được document
  GET id=1001, không routing   ---> hash(1001) chọn shard khác (có thể)
                                             --> có thể nhận not found
~~~

**Thận trọng:** nếu hash theo `_id` vô tình trùng shard với hash theo `shop-17`, lời gọi thiếu routing vẫn có thể tìm được document. Không dựa vào một thử nghiệm tình cờ thành công để cho rằng tham số routing là không cần thiết.

### 5.1. Bắt buộc routing ở mức mapping

Để tránh lỗi thiếu routing, nên tạo index dành riêng cho custom routing với:

~~~http
PUT /orders_by_tenant
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 4
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "order_id":  { "type": "keyword" },
      "total":     { "type": "long" }
    }
  }
}
~~~

Khi đó request CRUD bỏ routing có thể bị từ chối với **routing_missing_exception** thay vì âm thầm định tuyến theo `_id`. Cấu hình giúp phát hiện lỗi ở lớp tích hợp, nhưng **không xác minh rằng routing value có đúng tenant**; logic ứng dụng vẫn phải kiểm tra điều này.

### 5.2. Chọn `_id` thế nào khi có custom routing?

Một quy ước thực dụng là tạo ID từ **tenant ID + ID nghiệp vụ**:

~~~text
_routing = "shop-17"
_id      = "shop17_order1001"

_routing = "shop-28"
_id      = "shop28_order1001"
~~~

Hai tenant cùng có *order-1001* nhưng không vô tình dùng chung ID. Quy ước ID phải ổn định và được kiểm tra ở ứng dụng; không dựa vào tính duy nhất của ID trên một shard để bảo đảm tính duy nhất toàn hệ thống.

## 6. Search routing: giới hạn shard cần tìm kiếm

Khi không truyền `routing` vào Search API, Elasticsearch thường phải tìm trên **tập shard phù hợp với index/alias** và hợp nhất kết quả tại coordinating node (*scatter-gather*). Có custom routing, ứng dụng có thể giảm fan-out:

~~~http
POST /orders_by_tenant/_search?routing=shop-17
Content-Type: application/json

{
  "query": {
    "term": {
      "tenant_id": "shop-17"
    }
  }
}
~~~

Request này có **hai điều kiện khác nhau**:

- **`routing=shop-17` trên URL**: yêu cầu chỉ dùng shard liên quan tới routing key ấy (hoặc tập shard với partitioned routing).
- **`term tenant_id = shop-17` trong Query DSL**: lọc nội dung document khớp tenant.

**Routing không thay thế filter.** Khi nhiều tenant rơi vào cùng shard, request có routing *shop-17* nhưng không có filter vẫn có thể trả document của tenant khác cùng shard nếu tài khoản có quyền đọc. Nếu hệ thống cần cách ly tenant, phải có **xác thực, phân quyền và kiểm soát truy vấn ở tầng ứng dụng hoặc cơ chế bảo mật Elasticsearch phù hợp**.

Một truy vấn qua toàn index, chẳng hạn dashboard tổng hợp doanh số nhiều tenant, **không nên** đặt routing chỉ cho một tenant rồi kết luận tổng là toàn hệ thống. Kết quả sẽ chỉ đến từ các shard liên quan tới routing được chọn.

### 6.1. Routing nhiều giá trị

Search API có thể nhận nhiều routing key phân tách bằng dấu phẩy:

~~~http
POST /orders_by_tenant/_search?routing=shop-17,shop-28
Content-Type: application/json

{
  "query": {
    "terms": {
      "tenant_id": ["shop-17", "shop-28"]
    }
  }
}
~~~

Elasticsearch chọn **hợp các shard** liên quan; nếu hai key rơi vào một shard thì chỉ cần xử lý shard đó, không có thêm một bản shard logic. Việc gửi nhiều routing key không khiến truy vấn chắc chắn tốt hơn: khi số key lớn, lợi ích giảm fan-out có thể biến mất.

### 6.2. `routing` khác `preference` và shard allocation

Ba cơ chế dễ bị nhầm lẫn:

| Khái niệm | Quyết định | Ví dụ |
|---|---|---|
| Document routing / Search API `routing` | **Shard logic** nào có document hoặc shard nào được tìm kiếm | `?routing=shop-17` |
| Search API `preference` | Thứ tự/cách ưu tiên **shard copies hoặc node** phục vụ truy vấn trong tập có thể dùng | `?preference=session-42` |
| Cluster shard allocation | **Node** nào đang lưu primary/replica, theo cân bằng tải và ràng buộc cluster | Allocation awareness, data tiers |

Elasticsearch thường chọn bản sao thích hợp cho truy vấn tìm kiếm qua **adaptive replica selection**, dựa vào độ trễ và tải node. Một routing key không phải lệnh “đưa dữ liệu lên node X”. Nếu shard chuyển node, mapping routing → shard logic vẫn giữ theo quy tắc index, còn node thực thi có thể thay đổi.

## 7. Lab: quan sát routing bằng REST API

Lab dùng ba đơn hàng ở hai tenant và một index **4 primary shard, 0 replica** để minh họa. Số replica bằng 0 chỉ phù hợp môi trường thực hành chấp nhận mất dữ liệu khi node lỗi; production cần thiết kế độ bền và khả dụng riêng. Nếu dịch vụ cloud không cho tùy chỉnh số primary/replica theo ví dụ, hãy áp dụng lab trên môi trường hỗ trợ hoặc điều chỉnh setting theo tài liệu dịch vụ.

Chuẩn bị Bash và curl với một endpoint Elasticsearch có TLS, API key được cấp quyền tạo index, ghi dữ liệu và đọc metadata:

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
~~~

Các biến trên chỉ là placeholder. Không lưu API key thật trong source code, tài liệu hoặc log.

### Bước 1. Tạo index yêu cầu custom routing

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_routing_orders" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 4,
      "number_of_replicas": 0
    },
    "mappings": {
      "_routing": { "required": true },
      "properties": {
        "tenant_id": { "type": "keyword" },
        "order_id":  { "type": "keyword" },
        "total":     { "type": "long" },
        "note":      { "type": "text" }
      }
    }
  }'
~~~

Kiểm tra cấu hình được ghi:

~~~bash
curl --silent --show-error \
  "$ES_URL/lab_routing_orders/_settings?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --silent --show-error \
  "$ES_URL/lab_routing_orders/_mapping?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Mục tiêu: xác nhận `number_of_shards = 4` và `_routing.required = true`. Các quyền metadata và response cụ thể tùy tài khoản.

### Bước 2. Ghi hai đơn hàng cùng routing key

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_routing_orders/_doc/shop17_order1001?routing=shop-17&refresh=wait_for" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "tenant_id": "shop-17",
    "order_id": "order-1001",
    "total": 1250000,
    "note": "Tai nghe Bluetooth"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_routing_orders/_doc/shop17_order1002?routing=shop-17&refresh=wait_for" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "tenant_id": "shop-17",
    "order_id": "order-1002",
    "total": 890000,
    "note": "Loa di dong"
  }'
~~~

Cả hai có routing `shop-17` nên cùng được chọn vào **một primary shard logic**, bất kể ID khác nhau.

### Bước 3. Ghi document của tenant khác

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_routing_orders/_doc/shop28_order1001?routing=shop-28&refresh=wait_for" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "tenant_id": "shop-28",
    "order_id": "order-1001",
    "total": 450000,
    "note": "Phu kien"
  }'
~~~

`shop-28` có thể trùng hoặc khác primary shard với `shop-17`. Đừng suy luận shard từ tên tenant; hãy kiểm tra bằng API.

### Bước 4. Kiểm tra Get, Update và Delete cần cùng routing

~~~bash
# GET đúng routing: tìm được document
curl --silent --show-error \
  "$ES_URL/lab_routing_orders/_doc/shop17_order1001?routing=shop-17" \
  -H "Authorization: ApiKey $ES_API_KEY"

# Update đúng routing: thay trường total
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/lab_routing_orders/_update/shop17_order1001?routing=shop-17&refresh=wait_for" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"doc":{"total":1190000}}'

# Đọc lại để xác nhận
curl --silent --show-error \
  "$ES_URL/lab_routing_orders/_doc/shop17_order1001?routing=shop-17" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Thử **cố tình bỏ routing** khỏi một thao tác GET để quan sát lỗi từ mapping bắt buộc routing:

~~~bash
curl -i --silent --show-error \
  "$ES_URL/lab_routing_orders/_doc/shop17_order1001" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Dự kiến bị từ chối do thiếu routing, ví dụ `routing_missing_exception`; mã lỗi chi tiết phụ thuộc API/phiên bản. Không lặp thử nghiệm bỏ routing bằng một lệnh **PUT** trong index không đặt `_routing.required`: có thể vô tình tạo thêm bản document ở shard khác.

### Bước 5. So sánh tìm toàn index và tìm theo routing

Truy vấn không giới hạn routing:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/lab_routing_orders/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {"match_all": {}},
    "size": 10,
    "sort": [{"tenant_id": "asc"}, {"order_id": "asc"}]
  }'
~~~

Truy vấn chỉ quan tâm một tenant:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/lab_routing_orders/_search?routing=shop-17&pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {"tenant_id": "shop-17"}
    },
    "size": 10
  }'
~~~

Với dữ liệu lab, truy vấn có **term filter** cho `shop-17` trả hai đơn hàng tenant ấy. Nếu chỉ dùng `routing=shop-17` mà bỏ filter, kết quả có thể chứa document tenant khác **nếu routing của tenant đó cùng rơi vào shard được tìm**.

### Bước 6. Dùng `_search_shards` để thấy shard nào sẽ bị truy vấn

API `_search_shards` trả về những shard/shard copy mà một request tìm kiếm sẽ truy cập, hữu ích để kiểm tra định tuyến:

~~~bash
# Thông thường gồm nhiều shard của index
curl --fail-with-body --silent --show-error \
  "$ES_URL/lab_routing_orders/_search_shards?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

# Giới hạn theo routing của shop-17
curl --fail-with-body --silent --show-error \
  "$ES_URL/lab_routing_orders/_search_shards?routing=shop-17&pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

# Kiểm tra một routing key khác
curl --fail-with-body --silent --show-error \
  "$ES_URL/lab_routing_orders/_search_shards?routing=shop-28&pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Đọc các nhóm trong trường **shards** của response để so sánh. Với index thường và routing mặc định (không partition), search với **một routing value** dự kiến chỉ chạm **một primary shard logic** (có thể chọn một bản primary/replica khi triển khai có replica). Kết quả không bảo đảm hai tenant thuộc hai shard khác nhau. Truy cập `_search_shards` có thể cần quyền `view_index_metadata` hoặc `manage`.

Có thể xem phân bố shard và node khi quyền cho phép:

~~~bash
curl --silent --show-error \
  "$ES_URL/_cat/shards/lab_routing_orders?v=true&h=index,shard,prirep,state,docs,store,node" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`_cat/shards` cho biết số document và dung lượng theo shard, nhưng **không liệt kê từng document thuộc shard nào**. Muốn kiểm chứng routing key chọn shard nào, dùng `_search_shards`.

### Bước 7. Xóa thử một document, sau đó dọn index lab

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/lab_routing_orders/_doc/shop17_order1002?routing=shop-17&refresh=wait_for" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Khi xác nhận index này chỉ chứa dữ liệu thử nghiệm và không còn cần thiết:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/lab_routing_orders" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

**Chú ý:** xóa `/{index}` xóa **toàn bộ index**, khác xóa một document tại `/{index}/_doc/{id}`. Không dùng lệnh dọn lab trên index ứng dụng thật.

## 8. Partitioned routing: tránh gom một tenant quá lớn vào một shard

Khi có tenant quá lớn, custom routing thông thường có thể làm **một primary shard** nóng hơn các shard khác. Elasticsearch hỗ trợ **routing partition**: một routing key được gắn với **một tập nhỏ primary shard**; sau đó `_id` quyết định shard cụ thể trong tập.

Ví dụ khái niệm:

~~~text
routing=shop-17, partition_size=2

          +--> một primary shard trong tập cho shop-17
shop-17 --|
          +--> primary shard khác trong cùng tập

ID document quyết định vào shard nào trong tập.
~~~

Cấu hình khi tạo index:

~~~http
PUT /orders_partitioned
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 4,
    "routing_partition_size": 2
  },
  "mappings": {
    "_routing": { "required": true },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "order_id":  { "type": "keyword" }
    }
  }
}
~~~

`index.routing_partition_size` phải **lớn hơn 1 và nhỏ hơn số primary shard**. Với ví dụ trên, mỗi routing key có thể dẫn tới một tập **2 shard**, chứ không cố định một shard. Hệ quả:

- Phân tán tải của tenant lớn lên nhiều shard hơn.
- Search có routing của tenant đó phải tìm trên **tập shard trong partition**, nhiều hơn cấu hình routing thông thường.
- Update/Get/Delete vẫn cần **cả `_id` và routing key** để tìm đúng shard.
- Index partitioned bắt buộc `_routing.required = true`.
- Index partitioned **không hỗ trợ mapping có kiểu field `join`**; không dùng cách này khi kiến trúc yêu cầu parent-child join.

### 8.1. Công thức partitioned routing theo phiên bản

Với index **được tạo từ Elasticsearch 9.4.0**:

~~~text
routing_value = hash(_routing) + hash(_id) % routing_partition_size
shard_num = routing_value % num_primary_shards
~~~

Với index **tạo trước 9.4.0**:

~~~text
routing_factor = num_routing_shards / num_primary_shards
routing_value = hash(_routing) + hash(_id) % routing_partition_size
shard_num = (routing_value % num_routing_shards) / routing_factor
~~~

Đây là mô tả logic chọn shard, không phải yêu cầu ứng dụng tự tính và gửi shard number. Khi chọn partitioned routing cần đo sự cân bằng dung lượng/throughput **cùng với** độ trễ tìm kiếm trên nhiều shard.

## 9. Thiết kế routing key cho workload thực tế

### 9.1. Chọn khóa có tính ổn định và độ phân bố phù hợp

Một routing key tốt cần:

1. **Ổn định** trong toàn bộ vòng đời document: không đổi giữa create, get, update và delete.
2. **Có sẵn** trong các truy vấn phổ biến: ví dụ tenant ID được xác thực ở request.
3. **Phân bố đủ đều** trên các shard để tránh một nhóm key gánh phần lớn tải.
4. **Được kiểm soát**: key không phụ thuộc dữ liệu nhập tùy ý của người dùng bên ngoài.
5. **Có thể phục hồi** khi reindex, replay sự kiện hoặc di chuyển dữ liệu.

Ví dụ trong ứng dụng thương mại điện tử:

| Loại truy vấn / dữ liệu | Routing key gợi ý | Điều cần cân nhắc |
|---|---|---|
| Đơn hàng theo cửa hàng | `shop_id` | Một cửa hàng quá lớn có thể gây hot shard |
| Nhật ký theo `customer_id` | `customer_id` | Truy vấn phân tích toàn hệ thống vẫn fan-out |
| Sản phẩm tìm kiếm toàn sàn | Mặc định theo `_id` có thể phù hợp | Nếu luôn tìm toàn index, routing theo shop ít lợi ích |
| Parent/child document | Routing của tổ tiên chung | Parent và child phải cùng shard |
| Log/time-series rất lớn | Chính sách data stream/index lifecycle | Đừng tùy tiện áp dụng custom routing trước khi kiểm tra hỗ trợ |

**Tránh suy luận “nhiều routing key = dữ liệu đều”.** Nếu 1% key chiếm 70% lưu lượng ghi, hệ thống vẫn có thể quá tải cục bộ. Cần dự báo cả **số document, dung lượng, tốc độ ghi và QPS đọc theo key**.

### 9.2. Hot shard và phương án xử lý

**Hot shard** xuất hiện khi một vài shard chịu tải hoặc chiếm dung lượng vượt trội. Dấu hiệu thường gồm indexing latency cao, write/search rejection, tăng queue, CPU/heap bất cân xứng, thời gian refresh/merge tăng hoặc một shard có kích thước lớn.

Cách phân tích:

- Xem phân bố kích thước và document của shard qua metrics và `_cat/shards` (nếu được hỗ trợ).
- Đo throughput theo routing key ở **tầng ứng dụng** để tìm tenant/key quá nóng; Elasticsearch không tự hiển thị mọi thống kê nghiệp vụ theo key.
- Kiểm tra routing thường hay partitioned, số primary shard hiện tại và pattern truy vấn.
- Ước lượng lại số lượng shard, partition size hoặc thiết kế tách tenant/index nếu thực sự cần; thử với dữ liệu mẫu trước.
- Xem xét chuyển dữ liệu bằng reindex sang index mới nếu phải đổi quy tắc định tuyến, mapping hoặc số shard.

Tăng số **replica** có thể giúp năng lực đọc và khả dụng, nhưng không tự biến một primary shard ghi quá nhiều thành nhiều primary shard ghi độc lập. Cần xử lý nguyên nhân ở **routing key và số primary shard**.

### 9.3. Không nhầm routing key với shard allocation

Ví dụ một node bị lỗi, shard P2 được khôi phục trên node khác. Request tới document route vào P2 vẫn được định tuyến theo **shard logic P2**; cluster metadata giúp tìm shard copy hiện còn hợp lệ. Không có API thông thường nào cho phép ứng dụng chọn một node theo kiểu `?routing=node-A`; chuỗi `node-A` nếu dùng làm routing chỉ là **giá trị được băm**, không phải địa chỉ node.

## 10. Routing khi bulk, reindex và di chuyển dữ liệu

### 10.1. Bulk API phải truyền routing trên từng action khi cần

Với NDJSON Bulk API, routing có thể được chỉ định trong metadata của từng action:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"orders_by_tenant","_id":"shop17_order1001","routing":"shop-17"}}
{"tenant_id":"shop-17","order_id":"order-1001","total":1250000}
{"index":{"_index":"orders_by_tenant","_id":"shop28_order1001","routing":"shop-28"}}
{"tenant_id":"shop-28","order_id":"order-1001","total":450000}
~~~

Body Bulk là **NDJSON**, cần kết thúc bằng newline và nên gửi bằng `curl --data-binary` nếu dùng terminal. Nếu bỏ routing trong action khi mapping yêu cầu routing, item tương ứng có thể lỗi; HTTP 200 cho toàn Bulk request **không bảo đảm** mọi item thành công. Phải kiểm tra trường `errors` và từng `items[*].status/error`.

### 10.2. Di chuyển dữ liệu và thay đổi routing

Với một document đã được route theo `shop-17`, việc sửa field `tenant_id` trong `_source` thành `shop-28` **không tự chuyển document sang shard ứng với shop-28**. Nếu cần đổi routing key, cách an toàn là thiết kế quy trình **ghi document vào định danh/routing mới**, xác nhận nội dung mới rồi xóa document ở routing cũ, hoặc xây lại index bằng một quá trình reindex được kiểm soát.

Với `_reindex`, cần kiểm chứng cách routing được **giữ, ghi đè hoặc tính lại** theo cấu hình request và index đích. Reindex cũng có thể chuyển document giữa shard khi:

- Số primary shard thay đổi.
- Index đích được tạo bằng một phiên bản có công thức routing khác.
- `index.number_of_routing_shards` trong index legacy khác nhau.
- Quy ước ứng dụng về routing key hoặc ID thay đổi.

Một số cách thay đổi số primary shard như **split/shrink** có điều kiện riêng và không đồng nghĩa với việc tùy ý sửa `number_of_shards` của index hiện có. Vì vậy hãy đánh giá lộ trình migration, alias/cutover, kiểm kê document, truy vấn sau chuyển và kế hoạch phục hồi trước khi thực hiện.

### 10.3. Data stream và routing

Không mặc định data stream hỗ trợ custom routing. Theo tài liệu Elasticsearch, **data stream cần được tạo từ template cho phép `allow_custom_routing`** nếu muốn dùng custom routing trong cấu hình được hỗ trợ. Với mô hình logs/metrics, hãy kiểm tra index mode, data stream template và lifecycle trước khi áp dụng chiến lược routing của một index thường.

## 11. Tích hợp Java và Spring Data Elasticsearch

Với ứng dụng Java, hãy xem `routing` là một phần **hợp đồng định danh document**. Repository chỉ biết `_id` nhưng không biết routing của document có thể đọc nhầm hoặc cập nhật thất bại sau khi chuyển sang custom routing.

Một interface ở tầng nghiệp vụ có thể biểu đạt điều này:

~~~java
public interface OrderSearchStore {
    void index(String tenantId, String orderId, OrderDocument document);
    OrderDocument get(String tenantId, String orderId);
    void updateTotal(String tenantId, String orderId, long total);
    void delete(String tenantId, String orderId);
    SearchResult searchTenant(String tenantId, String text);
}
~~~

Trong lớp triển khai, **`tenantId` là routing key**. Đối với các client Elasticsearch hỗ trợ routing, đảm bảo truyền cùng `tenantId` vào các request *index, get, update, delete* và *search*. Khi dùng Spring Data Elasticsearch, kiểm tra cách cấu hình routing của entity hoặc operations ở **đúng phiên bản thư viện đang sử dụng**, chẳng hạn các API/annotation liên quan routing nếu có. Đừng giả định Spring tự suy routing từ một field tên `tenantId`.

Cần phân biệt:

- **`_id`** vẫn là định danh của document theo nghiệp vụ hoặc dữ liệu.
- **`routing`** là tham số truyền cho Elasticsearch, **không nhất thiết là field trong `_source`**.
- **`tenant_id`** có thể đồng thời là field để filter, nhưng ứng dụng phải đảm bảo nó nhất quán với routing key đã dùng.
- **Phân quyền tenant** phải dựa trên identity/authorization thực tế; không tin `routing` do client ngoài truyền lên.

Một luồng Spring Boot thường là: nhận request đã xác thực → lấy `tenantId` từ context đáng tin cậy → tạo document ID ổn định → gọi Elasticsearch client với cùng routing key → xử lý response/lỗi → log mã lỗi và thời gian, không ghi credential.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| GET bằng ID trả 404 nhưng search tìm thấy | GET thiếu routing hoặc sai routing | Lấy routing gốc từ metadata ứng dụng; GET lại với `?routing=...` |
| Mapping trả `routing_missing_exception` | Index đặt `_routing.required` và request không truyền routing | Kiểm tra URL/action Bulk/client |
| Hai document có cùng `_id` trong index | Cùng ID nhưng được index với các routing key khác nhau vào những shard khác nhau | Kiểm tra convention ID và routing của mọi writer |
| Search theo tenant không trả đủ kết quả | Sai routing hoặc dữ liệu trước đó được index với routing khác | Đối chiếu kết quả toàn index, xem quy trình ghi/migration |
| Search theo routing trả document tenant khác | Có nhiều tenant cùng shard, query thiếu filter | Thêm filter tenant và kiểm tra phân quyền |
| Một primary shard có tải ghi cao | Routing key lệch, một tenant rất lớn hoặc skew workload | Theo dõi throughput theo tenant và metrics shard |
| Sau reindex thấy shard phân bố khác | Số primary shard, routing setting hoặc creation version thay đổi | Kiểm tra settings/version của source và destination |
| Tăng replica nhưng vẫn nghẽn ingest | Ghi cho một routing key vẫn phải đi qua một primary shard | Đánh giá lại partitioned routing/thiết kế index |
| `_search_shards` trả 403 | Key thiếu quyền đọc metadata | Kiểm tra quyền `view_index_metadata`/manage theo API và dịch vụ |

### 12.1. Kiểm tra theo thứ tự

Khi gặp lỗi định tuyến:

1. Xác minh tên index, alias và trạng thái index trước.
2. Tìm `_id` và **routing key đã dùng tại thời điểm index document** trong log nghiệp vụ hoặc metadata an toàn.
3. Kiểm tra mapping `_routing.required`, số primary shard và creation version.
4. Gọi GET với routing đúng, sau đó so sánh search toàn index với search có routing.
5. Gọi `_search_shards` (nếu được cấp quyền) để xác minh tập shard, kiểm tra hot shard qua metrics khi có dấu hiệu quá tải.
6. Nếu lỗi xuất hiện sau migration, đối chiếu thuật toán định tuyến theo **creation version** và cấu hình index đích.

Đừng giải quyết lỗi thiếu routing bằng cách “tăng timeout” hoặc “thêm replica”: đó là lỗi định danh/định tuyến, không phải lỗi độ trễ hay độ sẵn sàng.

## 13. Câu hỏi thực hành và bài tập

1. Một index có 4 primary shard và 1 replica. Hàm định tuyến document chọn trong bao nhiêu primary shard? Việc thêm replica có thay đổi lựa chọn ấy không?
2. Vì sao `PUT /orders/_doc/1001?routing=shop-17` và `GET /orders/_doc/1001` có thể dẫn đến trạng thái “ghi thành công nhưng đọc không thấy”?
3. Hai document có cùng `_id` nhưng hai routing key khác nhau có thể cùng tồn tại trong một index không? Giải thích vì sao.
4. Nếu đã truyền `?routing=shop-17` vào Search API, có cần `term tenant_id=shop-17` trong Query DSL và phân quyền tenant không?
5. Nếu hai tenant có routing key khác nhau, có chắc chắn được phân vào hai primary shard khác nhau không?
6. So sánh `routing` với `preference` và `index.routing.allocation.*`: mỗi loại tác động đến khâu nào?
7. Đối với một index tạo trước Elasticsearch 9.4.0, vì sao không thể dùng trực tiếp công thức `hash(_routing) % num_primary_shards` để suy shard?
8. Một tenant chiếm 80% lưu lượng ghi. Vì sao routing thông thường theo `tenant_id` có thể gây hot shard, và partitioned routing đánh đổi điều gì?
9. Hãy tạo index 4 primary shard yêu cầu routing, ghi hai document cho một tenant và dùng `_search_shards` chứng minh search theo tenant chỉ tìm trên shard liên quan.
10. Trong chương trình Java/Spring Data, những thao tác nào phải nhận routing key từ tầng nghiệp vụ để không mất khả năng đọc/cập nhật/xóa document?

## 14. Checklist thiết kế trước khi dùng custom routing

- [ ] Có lý do cụ thể để route theo một field nghiệp vụ thay vì dùng `_id`.
- [ ] Các truy vấn quan trọng thường biết routing key và chỉ cần dữ liệu nhóm đó.
- [ ] `routing` được truyền nhất quán cho index, get, update, delete, search và bulk.
- [ ] Mapping có `_routing.required = true` khi triển khai custom routing bắt buộc.
- [ ] Quy ước `_id` bảo đảm tính duy nhất cần thiết trên toàn index, kể cả khi tenant khác nhau.
- [ ] Đã đo độ lệch dung lượng và QPS theo routing key; có phương án cho tenant lớn.
- [ ] Đã cân nhắc giữa routing một shard và partitioned routing, cùng giới hạn của `join`.
- [ ] Đã kiểm tra phiên bản tạo index và công thức routing khi nâng cấp hoặc reindex.
- [ ] Đã kiểm chứng data stream/index mode và tập API được môi trường hỗ trợ.
- [ ] Đã tách riêng kiểm soát phân quyền tenant khỏi tham số routing của Elasticsearch.

## 15. Tài liệu tham khảo chính thức

- [Elasticsearch — `_routing` field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-routing-field): công thức chọn shard theo phiên bản, custom routing, routing bắt buộc và partitioned routing.
- [Elasticsearch — Search shard routing](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-shard-routing): `routing`, `preference`, adaptive replica selection và giới hạn số shard.
- [Elasticsearch — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): `number_of_shards`, `number_of_routing_shards`, `routing_partition_size`.
- [Elasticsearch — Get the search shards](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search-shards): API quan sát shard được chọn cho search.
- [Elasticsearch — Join field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/parent-join): lưu ý routing của parent/child vào cùng shard.

**Ghi nhớ:** `_id` là định danh document; `_routing` là khóa quyết định **primary shard logic**, mặc định bằng `_id`. Custom routing có thể giảm fan-out và hỗ trợ truy vấn theo tenant nếu ứng dụng quản lý routing nhất quán. Routing không chỉ định node vật lý, không bảo đảm cách ly tenant và có thể tạo hot shard nếu khóa phân bố lệch. Khi phân tích routing, luôn kiểm tra **phiên bản tạo index**, đặc biệt ranh giới thay đổi thuật toán ở Elasticsearch 9.4.0.
