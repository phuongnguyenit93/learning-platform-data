# Alias có bộ lọc và routing: phạm vi sử dụng và giới hạn

## 1. Mục tiêu bài học

Trong Elasticsearch, **alias** là tên logic có thể trỏ tới một hoặc nhiều index vật lý. Ứng dụng gọi tên alias để tìm kiếm hoặc ghi dữ liệu; người vận hành có thể thay đổi index phía sau mà không sửa mọi request của ứng dụng. Ngoài việc ánh xạ tên, **index alias** còn hỗ trợ hai khả năng quan trọng:

- **Filtered alias:** gắn một bộ lọc Query DSL vào alias để giới hạn document được thấy khi tìm kiếm qua alias.
- **Routed alias:** gắn routing value cho thao tác ghi, tìm kiếm hoặc cả hai để điều hướng tới shard phù hợp.

Bài thuộc chương **Index và alias** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module tập trung vào lập chỉ mục, tìm kiếm toàn văn, mapping/analyzer, Query DSL và relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Ở đây, người học sẽ nối các khái niệm **index**, **shard** và **Query DSL** để thiết kế một đường truy cập dữ liệu gọn, nhất quán và có giới hạn rõ ràng.

Sau bài này, bạn có thể:

1. Tạo và kiểm tra index alias bằng REST API.
2. Dùng `filter` để giới hạn tập document tìm kiếm qua alias.
3. Phân biệt `routing`, `search_routing` và `index_routing`; giải thích vai trò của custom routing ở mức shard.
4. Thiết kế read alias và write alias, dùng `is_write_index` khi alias tham chiếu nhiều index.
5. Nhận diện các trường hợp alias filter **không có tác dụng** và vì sao alias **không phải ranh giới bảo mật**.
6. Thực hành chuyển alias, quan sát tình huống lệch dữ liệu và đưa ra nguyên tắc vận hành an toàn.

> **Giới hạn của ví dụ:** Dùng **index alias** trên các index thông thường, với REST API JSON của Elasticsearch. Data stream alias có các quy tắc ghi và vòng đời khác; không suy mọi khả năng write alias của index sang data stream alias. Những ví dụ trong bài dùng tên index và dữ liệu giả định để học trong cluster thử nghiệm.

## 2. Từ index vật lý đến tên logic

### 2.1. Alias là gì?

Giả sử hệ thống tìm kiếm sản phẩm có một index:

~~~http
GET /catalog_products_v1/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
~~~

Nếu ứng dụng gọi trực tiếp `catalog_products_v1` ở hàng chục nơi, chuyển sang index `catalog_products_v2` khi đổi mapping/analyzer sẽ phải sửa hoặc cấu hình lại nhiều client.

Tạo alias `catalog_products_read` trỏ tới index hiện tại:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "catalog_products_v1",
        "alias": "catalog_products_read"
      }
    }
  ]
}
~~~

Ứng dụng gọi:

~~~http
GET /catalog_products_read/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
~~~

Khi chuẩn bị xong index mới, người quản trị có thể **thay ánh xạ alias** bằng một request `_aliases` gồm thao tác remove và add. Việc cập nhật danh sách alias trong cùng request được áp dụng atomically ở cấp cập nhật metadata liên quan; tuy vậy thao tác đó **không khiến quá trình copy dữ liệu hoặc chuyển worker ghi được thực hiện theo một transaction phân tán**.

### 2.2. Alias khác index, data stream và truy vấn filter

| Khái niệm | Vai trò | Điểm cần nhớ |
|---|---|---|
| **Index vật lý** | Chứa shard, mapping và document được lập chỉ mục | Có dữ liệu và tài nguyên lưu trữ |
| **Index alias** | Tên logic trỏ tới một hoặc nhiều index | Có thể có `filter`, `routing`, `is_write_index` |
| **Data stream** | Quản lý chuỗi backing index cho dữ liệu thời gian/sự kiện | Có quy tắc write index/rollover riêng |
| **Data stream alias** | Tên logic trỏ tới data stream | Khác index alias ở một số quy tắc ghi |
| **Query DSL filter** | Điều kiện lọc trong một yêu cầu tìm kiếm | Client hoặc backend định nghĩa cho từng request |
| **Alias filter** | Điều kiện Query DSL được gắn vào cấu hình alias | Tự tham gia những truy vấn hỗ trợ khi truy cập qua alias |

Có thể xem alias là một lớp định tuyến tên và cấu hình truy cập tìm kiếm. Nó **không tạo một bản sao document**; các document vẫn tồn tại trong index thực.

### 2.3. Sơ đồ tổng quan

~~~mermaid
flowchart LR
    APP["Ứng dụng"] --> RA["Alias đọc<br/>orders_tenant_a"]
    APP --> WA["Alias ghi<br/>orders_write_a"]
    RA -->|"filter theo tenant<br/>+ search routing"| IDX[("Index orders_v1")]
    WA -->|"index routing<br/>+ write target"| IDX
    IDX --> S0["Primary shard 0"]
    IDX --> S1["Primary shard 1"]
    IDX --> S2["Primary shard 2"]
~~~

Sơ đồ chỉ thể hiện ý tưởng; routing value được băm và ánh xạ theo quy tắc shard của index, vì thế **một tenant không mặc nhiên có một shard riêng** và nhiều tenant có thể chia sẻ một shard.

## 3. Filtered alias: giới hạn tập document tìm kiếm

### 3.1. Cú pháp gắn bộ lọc

Giả sử index `orders_v1` có field `tenant_id` kiểu `keyword` và field `status` kiểu `keyword`.

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_active_a",
        "filter": {
          "bool": {
            "filter": [
              { "term": { "tenant_id": "tenant_a" } },
              { "term": { "status": "active" } }
            ]
          }
        }
      }
    }
  ]
}
~~~

`filter` chứa **Query DSL**, giống một điều kiện dùng trong `query.bool.filter`. Phía ứng dụng có thể viết:

~~~http
GET /orders_active_a/_search
{
  "query": {
    "match_all": {}
  }
}
~~~

Kết quả tìm kiếm qua alias chỉ gồm document thỏa điều kiện lọc được gắn, trong phạm vi API hỗ trợ alias filtering. Nếu client gửi truy vấn bổ sung:

~~~http
GET /orders_active_a/_search
{
  "query": {
    "term": {
      "customer_level": "gold"
    }
  }
}
~~~

Về mặt ý nghĩa, kết quả phải thỏa **cả** lọc alias và điều kiện truy vấn của client. Không phải client gọi `match_all` là bỏ qua được lọc alias.

### 3.2. Vì sao field `keyword` thường phù hợp?

Bộ lọc mẫu dùng `term` để so sánh chính xác:

~~~json
{
  "term": {
    "tenant_id": "tenant_a"
  }
}
~~~

Nếu `tenant_id` được map thành `text` và phân tích bằng analyzer, chuỗi gốc có thể không được lưu nguyên dạng term mong đợi. Những field dùng cho tenant ID, trạng thái, mã vùng, mã quyền hoặc nhãn chính xác thường nên được map thành `keyword` hoặc kiểu chuyên dụng tương ứng.

**Không dùng `match` trên field văn bản phân tích nếu mong muốn ranh giới chính xác theo mã tenant.** Việc mapping sai có thể khiến lọc bị bỏ sót hoặc cho kết quả khó đoán khi dữ liệu có dấu câu, viết hoa/thường và biến thể chuỗi.

### 3.3. Lọc alias và lọc ở truy vấn ứng dụng

Hai cách thiết kế tương tự trong một trường hợp thông thường:

**Cách A — Alias mang điều kiện tenant:**

~~~http
GET /orders_tenant_a/_search
{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

**Cách B — Client tự thêm điều kiện tenant trên index gốc:**

~~~http
GET /orders_v1/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant_a" } },
        { "term": { "status": "active" } }
      ]
    }
  }
}
~~~

Cách A giúp gom điều kiện chung tại nơi cấu hình alias. Cách B minh bạch điều kiện ngay trong từng request, nhưng nếu nhiều client tự xây Query DSL sẽ dễ có chỗ quên điều kiện.

Tuy nhiên, **cả hai đều cần phân quyền và kiểm tra ngữ cảnh người dùng ở lớp tin cậy**. Việc client được phép tùy ý gọi index trực tiếp, tự chọn alias của tenant khác hoặc sửa tenant ID đều có thể phá vỡ yêu cầu cô lập dữ liệu.

### 3.4. Filter có ảnh hưởng aggregation và scoring không?

Trong một truy vấn search thông thường, tập document tham gia phần kết quả và aggregation bị giới hạn bởi alias filter cùng với các điều kiện tìm kiếm phù hợp. Ví dụ thống kê số đơn hàng `active` qua `orders_active_a` sẽ tập trung vào document thỏa alias filter, nếu cấu trúc query/aggregation hỗ trợ và không có lựa chọn chuyên biệt mở rộng phạm vi ngoài query.

Ví dụ:

~~~http
GET /orders_active_a/_search
{
  "size": 0,
  "aggs": {
    "by_payment_method": {
      "terms": {
        "field": "payment_method",
        "size": 10
      }
    }
  }
}
~~~

Nếu một document bị loại bởi alias filter, không nên kỳ vọng nó tự quay lại trong `hits` chỉ vì client dùng `match_all`. Nhưng không nên coi một alias filter đơn giản là một hợp đồng chính xác cho **mọi endpoint thống kê, metadata, truy vấn đặc biệt hoặc hành vi theo phiên bản**. Hãy kiểm tra API cụ thể và thiết kế quyền ở tầng độc lập.

Về relevance scoring, các điều kiện trong **filter context** không được chấm điểm như các điều kiện full-text; phần query liên quan vẫn có thể được chấm điểm bình thường theo similarity và logic Query DSL. Alias filtering không tự động thay ranking algorithm hoặc boost.

### 3.5. Giới hạn quan trọng: GET theo ID không áp dụng alias filter

Tài liệu Elasticsearch nêu rõ: **alias filter được áp dụng khi dùng Query DSL; không áp dụng khi lấy một document theo ID**. Vì vậy, nếu alias lọc `status:active`, lời gọi:

~~~http
GET /orders_active_a/_doc/order-123
~~~

**không được xem là phép kiểm tra** rằng `order-123` đang active. Khi document có tồn tại và được định tuyến tới shard phù hợp, API GET theo ID có thể trả document dù nó không thỏa điều kiện filter của alias.

Điều cần phân biệt:

- `GET /alias/_search`: dùng search/query, nên alias filter được xét.
- `GET /alias/_doc/{id}`: đọc theo ID, không áp dụng alias filter theo cùng cách.
- `_mget` và các API thao tác theo ID cũng cần được kiểm tra theo hợp đồng cụ thể; tuyệt đối không lấy alias filter làm quy tắc bảo vệ dữ liệu cho những endpoint này.
- Filter alias **không kiểm tra giá trị trong document được ghi**. Nó không đóng vai trò constraint như một ràng buộc database hoặc cơ chế xác thực tenant.

Hệ quả: một người chỉ được xem đơn hàng active **không nên được trao quyền truy cập tùy ý trực tiếp vào Elasticsearch rồi kỳ vọng alias filter ngăn họ đọc ID khác**.

### 3.6. Alias filter không phải cơ chế bảo mật

Một số tình huống không được alias filter tự giải quyết:

1. **Client biết tên index gốc** và có quyền truy cập: họ có thể bỏ alias trong request.
2. **Client gọi alias của tenant khác** nếu quyền truy cập cho phép.
3. **Client gọi GET theo ID**: điều kiện alias không phải kiểm tra quyền.
4. **Client ghi document qua alias**: alias không bắt buộc trường `tenant_id` trong JSON phải đúng với filter.
5. **Dữ liệu nhạy cảm nằm trong metadata/nguồn khác**: alias search không xử lý hết mọi đường rò rỉ.

Với bài toán đa tenant, cần kết hợp phân quyền phù hợp của Elasticsearch, ví dụ các khả năng bảo mật ở mức document/field khi có hỗ trợ và cấu hình phù hợp; quyền của API/backend; kiểm tra tenant từ danh tính xác thực; kiểm soát truy cập cluster và kiểm thử các API theo ID. Cần hiểu rõ phạm vi quyền được gán cho **index/alias** theo mô hình security của phiên bản triển khai.

## 4. Routing: chọn shard để ghi hoặc tìm kiếm

### 4.1. Custom routing hoạt động ra sao?

Elasticsearch phân phối document tới primary shard dựa trên routing value theo quy tắc của index. Nếu không cung cấp custom routing, hệ thống thường dùng document ID làm giá trị để tính shard đích; nếu dùng custom routing, giá trị đó phải được cung cấp **nhất quán** khi thao tác cần xác định shard.

Ví dụ:

~~~http
PUT /orders_v1/_doc/A-1001?routing=tenant_a
{
  "tenant_id": "tenant_a",
  "status": "active"
}
~~~

Với index đã thiết kế custom routing, khi GET theo ID hoặc update/delete tương ứng, cần sử dụng routing phù hợp:

~~~http
GET /orders_v1/_doc/A-1001?routing=tenant_a
~~~

Nếu dùng sai routing, request có thể tìm nhầm shard và trả kết quả `not_found` dù document vẫn tồn tại ở shard khác. Với update/delete, sai routing còn có thể dẫn đến lỗi hoặc những tác động không mong muốn tùy đường thao tác và thiết kế định danh. Không nên coi `_id` đủ để tìm một document custom-routed nếu không biết routing.

Số shard đích được tính dựa trên hash và thông số phân phối shard; **routing không phải tên shard**, không đảm bảo tenant A nằm riêng biệt hay luôn thuộc shard số 0. Khi topology hoặc cấu trúc index thay đổi, không nên đoán vị trí vật lý từ một routing string.

### 4.2. Ba thuộc tính alias liên quan routing

| Thuộc tính | Ảnh hưởng chính | Khi dùng |
|---|---|---|
| `routing` | Giá trị routing mặc định cho cả việc index và tìm kiếm qua alias | Khi hai phía dùng cùng một routing key |
| `index_routing` | Routing cho thao tác ghi qua alias | Khi đường ghi cần shard key riêng |
| `search_routing` | Routing áp dụng cho truy vấn tìm kiếm qua alias | Khi muốn giới hạn shard cần search |

Ví dụ alias với cùng một routing value cho đọc/ghi:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_tenant_a",
        "routing": "tenant_a"
      }
    }
  ]
}
~~~

Ví dụ khai báo tách bạch:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_read_a",
        "search_routing": "tenant_a"
      }
    },
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_write_a",
        "index_routing": "tenant_a",
        "is_write_index": true
      }
    }
  ]
}
~~~

Khi cấu hình cả thuộc tính chung và riêng, các thuộc tính chuyên biệt cho index/search được ưu tiên cho thao tác tương ứng. Để tránh nhầm lẫn, hãy dùng một kiểu khai báo nhất quán, ghi rõ các quy tắc trong tài liệu API và kiểm thử request có routing được truyền tường minh.

**Lưu ý:** routing của alias và routing do request gửi có quy tắc kết hợp hoặc kiểm tra tùy đường truy vấn/thao tác. Không dựa vào giả định rằng một request client tự ý cung cấp routing sẽ luôn mở rộng được phạm vi shard ngoài alias, hoặc rằng việc khai báo alias có thể thay mọi kiểm soát quyền. Hãy xác nhận thực tế trên phiên bản đang dùng.

### 4.3. Tại sao search routing có thể có lợi?

Nếu mỗi document của tenant A đều được index bằng `routing=tenant_a`, tìm kiếm của tenant A có thể được điều hướng tới số shard cần thiết thay vì phân tán truy vấn qua mọi shard trong index.

Ví dụ:

~~~text
Tenant A -> routing "tenant_a"
Tenant B -> routing "tenant_b"

Ghi A-1001 với routing tenant_a
Ghi B-2001 với routing tenant_b

Search trên alias routing tenant_a:
  chỉ đánh vào shard đích liên quan tới routing này
~~~

Với nhiều index/shard, việc giảm fan-out có thể giảm lượng shard phải tham gia, overhead trên cluster và độ trễ một số truy vấn. Nhưng lợi ích thực tế phụ thuộc số shard, phân bố dữ liệu, tải, kiểu query, cache, CPU và thiết kế routing.

**Routing tự nó không phải một bộ lọc theo field**. Một shard có thể chứa document của nhiều tenant do hash collision; tìm kiếm chỉ nhắm shard vẫn có thể nhìn thấy document của tenant khác nếu không có điều kiện lọc và quyền phù hợp.

### 4.4. Routing phải khớp giữa ghi và đọc

Xét tình huống:

~~~text
Document A-1001 lúc ghi:
  _id       = A-1001
  routing   = tenant_a
  tenant_id = tenant_a

Lúc tìm:
  alias search_routing = tenant_b
~~~

Truy vấn nhắm shard theo routing B có thể **không thấy** A-1001 dù query và alias filter được viết đúng. Đó là lỗi phạm vi shard, không phải lỗi analyzer hay Query DSL.

Điều kiện thiết kế quan trọng:

- Chọn routing key ổn định, có thể tái tạo từ ngữ cảnh nghiệp vụ.
- Dùng cùng quy tắc routing khi index, GET, update, delete và search cần định tuyến.
- Đặt tên alias và cơ chế tạo alias nhất quán với định danh routing.
- Không gán search routing cho dữ liệu đã index không theo routing đó mà chưa xây dựng lại index phù hợp.
- Xem xét **tenant lớn (hot tenant)**: nhiều document/query tập trung vào một routing key có thể tạo shard nóng, dù cụm có nhiều shard.

Khi routing key có độ phân bố kém hoặc một khách hàng lớn chiếm hầu hết lưu lượng, lợi ích giảm fan-out có thể đổi lấy mất cân bằng tải. Một số mô hình dùng partitioned routing hoặc tách tenant lớn sang index riêng; lựa chọn này cần thiết kế và benchmark độc lập.

### 4.5. Search routing không giống index routing

Nếu chỉ gắn `search_routing` trên read alias, các request search có thể được giới hạn shard nhưng nó **không tự thay thế routing cần cho các thao tác ghi vào index gốc**.

Nếu chỉ gắn `index_routing` vào write alias, nó giúp xác định shard lúc index, nhưng không nên suy ra mọi search qua alias tự có cùng giới hạn shard.

Vì vậy, nếu hệ thống có cả read và write, hãy kiểm tra rõ hai đường:

~~~mermaid
flowchart LR
    U["HTTP API"] --> W["Ghi qua write alias"]
    U --> R["Đọc qua read alias"]
    W --> IR["index_routing: tenant_a"]
    R --> SR["search_routing: tenant_a"]
    SR --> AF["filter: tenant_id=tenant_a"]
    IR --> IDX[("orders_v1")]
    AF --> IDX
~~~

## 5. Kết hợp filter và routing

### 5.1. Hai cơ chế bổ sung nhau

Cấu hình alias kết hợp:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_tenant_a",
        "filter": {
          "term": {
            "tenant_id": "tenant_a"
          }
        },
        "search_routing": "tenant_a"
      }
    }
  ]
}
~~~

Ý nghĩa của hai thuộc tính:

- **`filter`**: khi search qua alias, chỉ document có `tenant_id=tenant_a` phù hợp mới thuộc tập kết quả.
- **`search_routing`**: chỉ định shard liên quan tới routing value `tenant_a` cần tham gia tìm kiếm.

Cả hai cùng giúp phục vụ read model theo tenant, nhưng **không đồng nghĩa**. Nếu dữ liệu tenant A vô tình được index với routing B, alias này có thể bỏ sót document đó dù field `tenant_id` đúng. Nếu dữ liệu tenant B cùng nằm trên shard do A nhắm tới, routing đơn thuần không chặn nó; điều kiện filter mới phân biệt được document trong truy vấn.

### 5.2. Một nguyên tắc thiết kế đa tenant

Giả sử backend nhận token người dùng, suy ra `tenant_id` và xây request. Một luồng hợp lý:

1. Xác thực người dùng và lấy tenant từ ngữ cảnh được tin cậy phía server.
2. Chọn read alias / write alias tương ứng theo cấu hình được quản lý.
3. Khi ghi, xác minh `tenant_id` trong nội dung ghi khớp tenant của người dùng; không tin giá trị client tự khai.
4. Ghi document với custom routing đã thống nhất; cần bảo đảm thao tác cập nhật và xóa cũng dùng routing chính xác.
5. Khi search, dùng read alias có filter và search routing; đồng thời thực thi ranh giới quyền truy cập ở API và/hoặc lớp bảo mật Elasticsearch phù hợp.
6. Theo dõi dữ liệu sai routing, backlog indexing và sự khác nhau giữa nguồn nghiệp vụ và index tìm kiếm.

Ví dụ **không đủ an toàn**: lập alias `tenant_a` có filter, rồi cấp cho mọi người dùng một tài khoản Elasticsearch cho phép gọi trực tiếp tất cả index. Một người có thể bỏ alias khỏi URL hoặc dùng GET by ID. Alias chỉ là tiện ích truy vấn, không tự trở thành cơ chế cách ly tenant.

### 5.3. Tên alias cho từng tenant có thể gây chi phí quản trị

Mô hình tạo một alias có filter cho **mỗi tenant** rất dễ hình dung, nhưng nếu có hàng chục nghìn hoặc hàng triệu tenant, số lượng alias và metadata cluster có thể trở thành vấn đề.

Hãy xem xét:

- Số tenant và tốc độ tăng.
- Tần suất thay đổi filter hoặc mapping.
- Kích thước cluster state và áp lực lên các tác vụ cập nhật metadata.
- Số quyền/role cần quản lý cho alias.
- Khả năng dùng một read alias chung với điều kiện tenant bắt buộc ở backend hoặc mô hình index riêng theo nhóm tenant.

Không có thiết kế duy nhất đúng cho mọi multi-tenant Elasticsearch. Alias theo tenant nên được đánh giá như **một lựa chọn kiến trúc**, không mặc định là cách duy nhất.

## 6. Read alias, write alias và `is_write_index`

### 6.1. Khi alias trỏ tới một index

Một index alias trỏ tới một index, trong trường hợp thông thường, có thể làm đích ghi ngay cả khi chưa đặt `is_write_index`. Tuy nhiên, nếu đặt tường minh `is_write_index: false`, alias đó không nên dùng để ghi. Vì vậy, tách read/write alias và khai báo mục đích rõ ràng giúp người bảo trì ít nhầm hơn.

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_read",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Đặt `is_write_index` là cấu hình chọn index ghi qua alias, **không thay quyền bảo mật**. Một client có quyền ghi trực tiếp index gốc vẫn có thể ghi vào index đó nếu các chính sách khác cho phép.

### 6.2. Khi alias trỏ tới nhiều index

Giả sử:

~~~text
orders_write --> orders_v1
             --> orders_v2
~~~

Nếu alias tham chiếu nhiều index, một request ghi cần có đích cụ thể. Dùng `is_write_index: true` để xác định index nào nhận ghi, và đảm bảo **tối đa một** index được chỉ định là write index cho một alias.

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_all"
      }
    },
    {
      "add": {
        "index": "orders_v2",
        "alias": "orders_all",
        "is_write_index": true
      }
    }
  ]
}
~~~

Ở đây:

- Tìm kiếm qua `orders_all` có thể đọc cả `orders_v1` và `orders_v2`.
- Thao tác ghi qua `orders_all` được chuyển tới `orders_v2` theo write index được cấu hình.
- Nếu alias trỏ nhiều index nhưng không có write index, thao tác ghi qua alias thông thường sẽ bị từ chối.
- Việc có write index không hợp nhất dữ liệu hai index, không xóa bản trùng và không tự đồng bộ mapping.

Khi index có filtered alias/routing, các thuộc tính alias được gắn theo từng association giữa alias và index. Nếu cùng một alias tham chiếu nhiều index, cần bảo đảm filter và routing phù hợp trên **tất cả** index thành viên. Đừng giả định cấu hình ở một index tự lan sang index khác.

### 6.3. Filter alias không kiểm tra document ghi

Ví dụ alias `orders_write_a` có `index_routing=tenant_a`. Một ứng dụng lỗi gửi:

~~~json
{
  "tenant_id": "tenant_b",
  "status": "active"
}
~~~

Routing theo alias vẫn có thể đưa document đó tới shard cho `tenant_a`. Elasticsearch **không tự xác minh rằng field tenant_id trong source phải bằng routing value hoặc filter của alias**. Vì vậy, đường ghi cần kiểm tra tenant context, ràng buộc dữ liệu, source và version.

Một hệ thống có thể dùng ingest pipeline để bổ sung hoặc kiểm tra một số thuộc tính, nhưng điều đó cũng cần được thiết kế theo quyền và luồng nhập liệu; không nên xem nó là hệ quả tự động của alias.

## 7. Thay đổi alias khi tạo index phiên bản mới

### 7.1. Lợi ích của chuyển alias

Đổi analyzer, thay mapping field hoặc xây index mới có thể cần reindex toàn bộ dữ liệu. Với alias, ứng dụng vẫn dùng tên như `catalog_products_read` dù index bên dưới đổi từ `catalog_products_v1` sang `catalog_products_v2`.

~~~mermaid
flowchart LR
    C["Search API"] --> A["catalog_products_read"]
    A -->|"trước cutover"| V1[("catalog_products_v1")]
    A -.->|"sau cutover"| V2[("catalog_products_v2")]
    S[("Nguồn dữ liệu chuẩn")] --> B["Backfill + đồng bộ thay đổi"]
    B --> V2
~~~

### 7.2. Một request cập nhật alias

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog_products_v1",
        "alias": "catalog_products_read"
      }
    },
    {
      "add": {
        "index": "catalog_products_v2",
        "alias": "catalog_products_read",
        "filter": {
          "term": {
            "is_public": true
          }
        }
      }
    }
  ]
}
~~~

**Lưu ý đặc biệt:** trong ví dụ, alias mới có filter `is_public=true`. Nếu phiên bản cũ chưa có filter hoặc dùng filter khác, bạn đã thay đổi **ngữ nghĩa kết quả tìm kiếm**, không đơn thuần chuyển chỗ lưu trữ. Khi cutover, cần giữ nguyên hợp đồng đọc hoặc chủ động kiểm thử/chấp nhận sự thay đổi.

Nếu cần filter và routing trên alias mới, phải khai báo chúng ở thao tác `add` tương ứng; không giả định mọi thuộc tính trên index cũ tự được sao chép.

### 7.3. Atomicity của cập nhật alias có giới hạn

Một request `POST /_aliases` gom remove/add giúp không tạo khoảng trống alias giữa hai tác vụ được cập nhật thành công. Nhưng điều đó **không đảm bảo**:

- Dữ liệu ở index v2 đã đầy đủ và không bị trễ.
- Mọi sự kiện đang chạy trong hệ thống hàng đợi đã vào v2.
- Writer ngoài ứng dụng đã chuyển đích ghi tương ứng.
- Các query đang xử lý dở đều dùng cùng một snapshot dữ liệu.
- Hai index có mapping, analyzer, nguồn dữ liệu và quyền giống hệt nhau.

Trước cutover, cần backfill, đồng bộ incremental/CDC/outbox, đối soát count và kết quả theo tập ID, kiểm thử filtered alias, kiểm tra routing, giám sát lag và chuẩn bị rollback. Nếu ứng dụng vẫn ghi vào index v1 trong khi read alias đã chuyển sang v2, người dùng có thể thấy dữ liệu cũ dù thao tác alias update thành công.

### 7.4. Đổi tên logic không xóa được index cũ

Sau cutover, index vật lý cũ có thể vẫn tồn tại. Cần quyết định thời điểm dừng ghi, snapshot/backup theo chính sách, giữ rollback và xóa index cũ khi đủ điều kiện. **Không xóa thủ công** để “dọn alias” trước khi xác minh dữ liệu.

Khi cần nhiều index cùng phục vụ tìm kiếm lịch sử, một read alias có thể tham chiếu nhiều index; nhưng write alias nên có chiến lược riêng và mục tiêu `is_write_index` rõ ràng. Với dữ liệu time-series, có thể cân nhắc data stream/ILM và cơ chế rollover phù hợp thay vì tự chế toàn bộ vòng đời bằng alias.

## 8. Lab REST API: tạo filtered alias kết hợp routing

### 8.1. Bối cảnh bài lab

Mô phỏng hai tenant cùng lưu đơn hàng trong index `shop_orders_v1`:

- Tenant A có đơn `A-1001`, `A-1002`.
- Tenant B có đơn `B-2001`.
- Trường `tenant_id` là `keyword`.
- Mỗi document có custom routing bằng ID của tenant.
- Alias `shop_orders_a` dùng filter và routing để chỉ tìm các đơn của A.
- Alias `shop_orders_write_a` dùng để ghi cho A, với write target chỉ định.

Chạy các lệnh trong **Kibana Dev Tools Console** hoặc HTTP client có quyền quản lý index và alias. Đừng chạy trong cluster production hoặc dùng tên index đã chứa dữ liệu cần giữ.

### 8.2. Bước 1 — Tạo index có mapping rõ ràng

~~~http
PUT /shop_orders_v1
{
  "settings": {
    "number_of_shards": 3
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "amount_cents": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

Đặt `_routing.required=true` buộc những thao tác liên quan phải có routing phù hợp ở nơi cần thiết, giúp tránh vô tình index document bằng ID khi quy ước hệ thống yêu cầu routing theo tenant. Tuy nhiên, tùy thao tác, một alias có thể cung cấp routing thay cho tham số tường minh; thiết lập này không xác minh nội dung `tenant_id`.

Số shard là 3 để dễ học về shard targeting; không suy ra đây là cấu hình phù hợp cho production.

### 8.3. Bước 2 — Index dữ liệu theo custom routing

~~~http
PUT /shop_orders_v1/_doc/A-1001?routing=tenant_a&refresh=wait_for
{
  "tenant_id": "tenant_a",
  "order_id": "A-1001",
  "status": "active",
  "amount_cents": 150000,
  "created_at": "2026-01-05T08:00:00Z"
}
~~~

~~~http
PUT /shop_orders_v1/_doc/A-1002?routing=tenant_a&refresh=wait_for
{
  "tenant_id": "tenant_a",
  "order_id": "A-1002",
  "status": "cancelled",
  "amount_cents": 50000,
  "created_at": "2026-01-05T09:00:00Z"
}
~~~

~~~http
PUT /shop_orders_v1/_doc/B-2001?routing=tenant_b&refresh=wait_for
{
  "tenant_id": "tenant_b",
  "order_id": "B-2001",
  "status": "active",
  "amount_cents": 75000,
  "created_at": "2026-01-05T10:00:00Z"
}
~~~

`refresh=wait_for` được dùng để request chờ đến khi dữ liệu trở nên có thể tìm kiếm theo chu kỳ refresh phù hợp. Trong hệ thống sản lượng cao, cần đánh giá throughput và refresh policy thay vì gắn lựa chọn này cho mọi thao tác.

### 8.4. Bước 3 — Tạo read alias và write alias

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "shop_orders_v1",
        "alias": "shop_orders_a",
        "filter": {
          "term": {
            "tenant_id": "tenant_a"
          }
        },
        "routing": "tenant_a",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "shop_orders_v1",
        "alias": "shop_orders_write_a",
        "index_routing": "tenant_a",
        "is_write_index": true
      }
    }
  ]
}
~~~

Vì `routing` trên `shop_orders_a` áp dụng cho đọc và ghi về mặt cấu hình routing, chúng ta đặt thêm `is_write_index=false` để tránh sử dụng nhầm read alias làm write target. Điều này **không phải một thay thế cho phân quyền**. `shop_orders_write_a` dùng riêng `index_routing` vì vai trò chính của nó là ghi.

### 8.5. Bước 4 — Kiểm tra alias đã được tạo

~~~http
GET /_alias/shop_orders_a
~~~

~~~http
GET /_alias/shop_orders_write_a
~~~

Trong metadata, tìm các thuộc tính:

- `filter.term.tenant_id` có giá trị `tenant_a`.
- `routing` của read alias là `tenant_a`.
- `is_write_index` ở read alias là `false`.
- `index_routing` của write alias là `tenant_a`.
- `is_write_index` ở write alias là `true`.

Nếu một thuộc tính vắng mặt, đừng tự suy ra giá trị của nó; kiểm tra lại request và quy tắc mặc định của phiên bản đang dùng.

### 8.6. Bước 5 — Search qua alias

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    { "order_id": "asc" }
  ],
  "_source": ["tenant_id", "order_id", "status", "amount_cents"]
}
~~~

Kỳ vọng nhận `A-1001` và `A-1002`, không nhận `B-2001`. Trong số liệu trả về, số `_shards.total` hoặc thời gian tìm kiếm tùy cấu hình và đường search; bạn có thể so sánh nó với truy vấn trực tiếp vào index gốc để hiểu tác động của search routing.

Để kết hợp thêm điều kiện Query DSL:

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "term": {
      "status": "active"
    }
  },
  "_source": ["tenant_id", "order_id", "status"]
}
~~~

Kỳ vọng chỉ có `A-1001`. Filter từ alias đã loại tenant B; điều kiện `status=active` loại `A-1002`.

**Đừng bỏ qua phân biệt:** kết quả không có B là tổng hợp hành vi filter và routing trong ví dụ. Điều này chưa chứng minh dữ liệu đã được cách ly bảo mật.

### 8.7. Bước 6 — Ghi qua write alias

~~~http
PUT /shop_orders_write_a/_doc/A-1003?refresh=wait_for
{
  "tenant_id": "tenant_a",
  "order_id": "A-1003",
  "status": "active",
  "amount_cents": 250000,
  "created_at": "2026-01-05T11:00:00Z"
}
~~~

Vì write alias có `index_routing=tenant_a`, document được ghi theo shard key dự kiến. Sau đó:

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "term": {
      "order_id": "A-1003"
    }
  }
}
~~~

Kỳ vọng thấy `A-1003` trong search qua read alias.

Nếu thử ghi qua `shop_orders_a`, `is_write_index=false` đã khai báo để ứng dụng không dùng alias đọc làm đích ghi. Tuy nhiên, kiểm soát quyền ở ứng dụng và Elasticsearch vẫn phải độc lập với cấu hình alias.

### 8.8. Bước 7 — Quan sát giới hạn của filter trong GET-by-ID

Để thấy vì sao alias filter không đủ làm bảo mật, trong **môi trường lab**, thêm một document có routing theo A nhưng giá trị `tenant_id` không thuộc A:

~~~http
PUT /shop_orders_v1/_doc/MISMATCH-1?routing=tenant_a&refresh=wait_for
{
  "tenant_id": "tenant_b",
  "order_id": "MISMATCH-1",
  "status": "active",
  "amount_cents": 1,
  "created_at": "2026-01-05T12:00:00Z"
}
~~~

Đây là **dữ liệu sai quy ước** được tạo có chủ đích để minh họa tình huống backend ghi nhầm tenant ID. Trên thực tế, ứng dụng phải từ chối thao tác như vậy từ đầu.

Tìm kiếm:

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "term": {
      "order_id": "MISMATCH-1"
    }
  }
}
~~~

Kỳ vọng **không có hit**, vì alias filter yêu cầu `tenant_id=tenant_a`.

Nhưng nếu biết document ID và routing phù hợp:

~~~http
GET /shop_orders_a/_doc/MISMATCH-1?routing=tenant_a
~~~

API GET theo ID **không áp dụng alias filter như search**, nên có thể trả document `tenant_b` này. Đây là một phản ví dụ rõ ràng cho nhận định sai rằng “filtered alias bảo vệ tài liệu khỏi mọi cách đọc”.

**Sau lab:** hãy xóa dữ liệu cố tình sai bằng đường dẫn có routing phù hợp, rồi xác nhận kết quả:

~~~http
DELETE /shop_orders_v1/_doc/MISMATCH-1?routing=tenant_a&refresh=wait_for
~~~

Nếu tài khoản lab không có quyền GET/DELETE hoặc có policy chặn truy cập theo ID, xử lý theo chính sách của môi trường; không nới quyền production chỉ để chạy demo.

### 8.9. Bước 8 — Quan sát hiệu ứng routing với cùng một filter

Tạo alias chỉ có filter, không có routing:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "shop_orders_v1",
        "alias": "shop_orders_a_no_routing",
        "filter": {
          "term": {
            "tenant_id": "tenant_a"
          }
        },
        "is_write_index": false
      }
    }
  ]
}
~~~

So sánh:

~~~http
GET /shop_orders_a_no_routing/_search
{
  "query": {
    "match_all": {}
  }
}
~~~

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "match_all": {}
  }
}
~~~

Với dữ liệu đã ghi đúng routing theo tenant, tập hit hợp lệ của hai request nên giống nhau. Số shard được truy vấn và latency có thể khác. Muốn quan sát tốt, nên dùng index có đủ shard và dữ liệu, chạy nhiều lần dưới workload tương tự và không suy luận từ một lần request.

### 8.10. Bước 9 — Kiểm tra mapping, routing và alias metadata

~~~http
GET /shop_orders_v1/_mapping
~~~

~~~http
GET /_alias/shop_orders_a
~~~

~~~http
GET /_alias/shop_orders_a_no_routing
~~~

Dùng các response này để lập bảng:

| Thành phần | Cần xác minh |
|---|---|
| Mapping `tenant_id` | Kiểu `keyword` |
| Mapping routing | `_routing.required=true` |
| Read alias A | Có `filter.term.tenant_id=tenant_a` |
| Routing của read alias | `tenant_a` |
| Write alias A | Có `index_routing=tenant_a` và `is_write_index=true` |
| Alias không routing | Có filter, không có thuộc tính routing |
| Dữ liệu đã ghi | A/B dùng đúng routing khi index |

Điều quan trọng là kiểm chứng *cả* dữ liệu lẫn metadata, không chỉ thấy truy vấn trả về document là kết luận cấu hình đúng.

## 9. Lỗi thường gặp và cách chẩn đoán

### 9.1. Alias filter dùng trên field `text` không phù hợp

**Triệu chứng:** truy vấn có document đúng nghiệp vụ nhưng filter trả không có hit.  
**Nguyên nhân khả dĩ:** field tenant/status được phân tích thành token, trong khi `term` yêu cầu đúng giá trị term.

**Cách xác minh:** xem mapping bằng `GET /index/_mapping`, chạy thử filter với giá trị term thực tế và thiết kế field `keyword`/multi-field phù hợp. Khi đổi mapping cho dữ liệu hiện có, cân nhắc tạo index mới và reindex.

### 9.2. Index trước không có custom routing nhưng alias lại giới hạn search routing

**Triệu chứng:** document có field tenant đúng nhưng biến mất khi search qua alias có `search_routing`.

**Nguyên nhân:** shard được chọn lúc ghi không trùng shard alias nhắm tới lúc search.

**Khắc phục:** thống nhất quy ước routing từ nguồn ghi, tái lập index nếu cần. Không sửa routing trên alias rồi kỳ vọng toàn bộ document cũ được di chuyển sang shard phù hợp.

### 9.3. Chỉ có routing mà không có filter theo tenant

**Triệu chứng:** tìm thấy document của tenant khác trong cùng shard.

**Nguyên nhân:** hash routing có thể đưa nhiều tenant vào cùng shard. Routing là cơ chế chọn shard, không kiểm tra giá trị tenant của từng document.

**Khắc phục:** thêm điều kiện lọc thích hợp vào truy vấn hoặc alias, đồng thời thực hiện phân quyền ở lớp tin cậy. Không xem filter là ranh giới bảo mật.

### 9.4. Ghi nhầm routing khi update/delete

**Triệu chứng:** GET theo ID không tìm thấy document; update/delete báo lỗi hoặc xử lý không đúng đối tượng dự kiến.

**Nguyên nhân:** request sử dụng routing khác với lúc ghi. Với document custom-routed, ID nghiệp vụ không tự đủ xác định shard.

**Khắc phục:** lưu hoặc suy ra routing key ổn định, truyền nhất quán ở đường ghi/đọc theo ID và kiểm tra kết quả ở môi trường thử nghiệm.

### 9.5. Alias trỏ nhiều index nhưng không xác định write index

**Triệu chứng:** ghi qua alias báo lỗi không xác định được đích ghi.

**Nguyên nhân:** alias có nhiều target index, thiếu `is_write_index=true` ở target duy nhất.

**Khắc phục:** khai báo một write index chính xác; xem lại vì sao alias cần nhiều index và có nguy cơ document trùng ID hay không.

### 9.6. Chuyển alias mà quên filter/routing ở index mới

**Triệu chứng:** sau cutover, kết quả rộng hơn, thiếu dữ liệu hoặc sai số lượng shard được truy vấn.

**Nguyên nhân:** cấu hình alias ở target mới không tương đương target cũ; mapping, routing hoặc nguồn dữ liệu v2 khác.

**Khắc phục:** kiểm tra alias metadata trước/sau, tái tạo filter/search_routing/index_routing phù hợp, chạy query regression và đối soát dữ liệu. Cân nhắc dùng một request `_aliases` cho cutover và theo dõi mọi writer liên quan.

### 9.7. Dùng tên alias của tenant như cơ chế cấp quyền

**Triệu chứng:** user có thể đọc dữ liệu tenant khác qua index gốc hoặc GET theo ID dù search qua alias đã lọc đúng.

**Nguyên nhân:** alias filter giới hạn search, không phải bảo mật document-level.

**Khắc phục:** xác thực tenant phía server, phân quyền theo API và cấu hình bảo mật Elasticsearch phù hợp, ngăn truy cập trực tiếp ngoài phạm vi cho phép và kiểm thử các endpoint theo ID.

### 9.8. Thêm quá nhiều alias, filter quá phức tạp

**Triệu chứng:** metadata phình to, việc đổi alias trở nên chậm/khó quản trị, số rule tenant khó kiểm toán.

**Nguyên nhân:** một alias cho mỗi tenant × mỗi trạng thái × mỗi phiên bản index có thể tạo nhiều association và cập nhật cluster state.

**Khắc phục:** giảm số alias chỉ còn những hợp đồng truy cập ổn định, chuyển filter biến thiên theo request tới backend khi cần, hoặc xem xét kiến trúc index/tenant khác.

### 9.9. Nhầm giữa atomic alias update và zero-downtime migration hoàn chỉnh

**Triệu chứng:** alias chuyển thành công nhưng dữ liệu mới không thấy, một số document chưa index hoặc writer vẫn ghi vào index cũ.

**Nguyên nhân:** alias update không tự làm backfill, đồng bộ sự kiện, kiểm thử mapping hoặc điều phối worker.

**Khắc phục:** có quy trình reindex + catch-up + validate + cutover + rollback và metric đo độ trễ dữ liệu.

## 10. Checklist thiết kế cho hệ thống thực tế

Khi cân nhắc filtered/routed alias trong ứng dụng Elasticsearch, trả lời các câu hỏi sau:

| Câu hỏi | Dấu hiệu thiết kế đúng |
|---|---|
| Alias dùng cho mục đích gì? | Read, write, multi-index search hoặc cutover được định nghĩa riêng |
| Filter theo field nào? | Field có mapping chính xác, điều kiện Query DSL được kiểm thử |
| Ai chọn alias? | Backend tin cậy; user không thể tự mở phạm vi dữ liệu ngoài quyền |
| Dùng custom routing từ khi nào? | Từ thời điểm index; routing key thống nhất cho vòng đời document |
| Có bao nhiêu shard được tìm kiếm? | Được đo và tối ưu theo workload, không phỏng đoán |
| Tenant lớn có làm nóng một shard không? | Có số liệu phân bố, phương án nếu skew cao |
| API nào bỏ qua filter? | Có kiểm thử GET theo ID, update/delete và đường đọc không phải search |
| Alias trỏ mấy index? | Write index được xác định bằng `is_write_index` khi cần |
| Đổi index thì sao? | Có cách dựng lại filter/routing, kiểm thử và quy trình cutover |
| Ai được gọi index gốc? | Quyền giới hạn rõ; không dựa vào tên alias để bảo vệ |
| Có theo dõi thiếu dữ liệu không? | Đo lag và consistency với nguồn chuẩn |
| Có phương án rollback không? | Có snapshot/backup và thời điểm giữ index cũ rõ ràng |

### Cách đánh giá hiệu năng

Filtered alias có thể giúp ứng dụng tái sử dụng điều kiện filter và có thể tận dụng các tối ưu của search engine tùy query. Routed alias có thể giảm số shard tham gia. Nhưng hai kỹ thuật này không đảm bảo mọi truy vấn nhanh hơn.

Một phép đánh giá có ích nên đo:

1. `p50/p95/p99` latency đầu cuối qua search API.
2. `took` của Elasticsearch cùng điều kiện truy vấn.
3. Số shard được truy vấn và tốc độ thực thi khi có/không search routing.
4. Tính chính xác của số hit và aggregation theo tenant.
5. Phân bố lượng document và QPS theo routing key.
6. CPU, heap, I/O, shard/segment và ảnh hưởng của cập nhật dữ liệu.

Với tập dữ liệu quá nhỏ, sự khác biệt có thể không có ý nghĩa; cần sử dụng workload gần sản xuất và test liên tục sau khi thay mapping/shard/routing.

## 11. Bài tập tư duy và đáp án tham khảo

### Bài 1 — Alias có filter nhưng không routing

Một index lưu 100 tenant. Alias `invoices_a` có:

~~~json
{
  "filter": {
    "term": {
      "tenant_id": "tenant_a"
    }
  }
}
~~~

Câu hỏi:

1. Search qua alias có giới hạn tài liệu theo tenant không?
2. Có tự động chỉ truy vấn một shard không?
3. Alias này có ngăn người có quyền truy cập index gốc xem tenant khác không?

**Đáp án:** (1) Trong các truy vấn hỗ trợ alias filter, có; (2) không, vì chưa có search routing và việc tối ưu shard phụ thuộc query/index; (3) không, cần phân quyền độc lập.

### Bài 2 — Alias có routing nhưng không filter

Alias `invoices_b` có `search_routing=tenant_b`, không có `filter`. Trong index có document của tenant B và C vô tình cùng shard.

**Câu hỏi:** Có chắc chỉ nhận document B khi `match_all` không?

**Đáp án:** Không. Routing xác định những shard được truy vấn; dữ liệu trên shard có thể thuộc nhiều tenant. Muốn lọc phải có điều kiện chính xác trên tenant, và yêu cầu bảo mật phải được thực thi tại lớp tin cậy.

### Bài 3 — Phát hiện khác biệt GET và SEARCH

Một document có `_id=doc-7`, `tenant_id=tenant_b`, nhưng được ghi với routing `tenant_a`. Alias A có filter `tenant_id=tenant_a`, routing `tenant_a`.

- Search qua alias với `match_all` có thấy document không?
- GET theo ID qua alias với routing A có thể thấy document không?

**Đáp án:** Search không đưa document vào tập hit vì filter không khớp. GET theo ID có thể trả document vì alias filter không áp dụng cho cách đọc theo ID. Bài học là kiểm tra tenant phải độc lập với alias filter.

### Bài 4 — Multi-index write alias

Alias `orders_all` trỏ cả `orders_v1` lẫn `orders_v2` nhưng không có `is_write_index=true`. Ứng dụng muốn ghi order mới.

**Đáp án:** Cần xác định một target làm write index và khai báo `is_write_index=true`; tránh ghi khi hệ thống chưa biết rõ đích. Phải thiết kế vấn đề đọc dữ liệu cũ, trùng lặp và cutover riêng.

### Bài 5 — Đề xuất một phương án cutover

Bối cảnh: `products_read` đang trỏ `products_v1`. Bạn cần thay analyzer tiếng Việt và reindex lên `products_v2`. Hãy sắp xếp các bước:

- Tạo v2 với mapping/analyzer được kiểm thử.
- Backfill từ nguồn chuẩn và theo kịp thay đổi phát sinh.
- So sánh tập ID, truy vấn mẫu, kết quả relevance, filter/routing và quyền.
- Dùng một request `_aliases` để thay read alias.
- Giữ v1 đủ thời gian để rollback rồi mới dọn dẹp.

**Gợi ý:** thứ tự trên là khung hợp lý; nhưng nếu vẫn có writer, phải điều phối write alias và pipeline để không mất cập nhật. Một alias update atomically không bảo đảm tự động hoàn tất các bước khác.

## 12. Tổng kết

**Filtered alias** là cách đưa một điều kiện Query DSL ổn định vào tên truy cập tìm kiếm; **routed alias** giúp chọn shard dựa trên routing value; **write alias** hỗ trợ tách tên logic khỏi index vật lý đang nhận ghi. Ba ý tưởng kết hợp tốt khi cần tìm kiếm theo tenant, rút gọn điều kiện lặp và vận hành index theo phiên bản.

Điểm cần ghi nhớ là mỗi cơ chế có **phạm vi riêng**: filter alias không phải ràng buộc ghi và không bảo vệ GET theo ID; routing không tự lọc document theo field và không cô lập vật lý tenant; `is_write_index` chỉ xác định đích ghi. Cần thêm xác thực/phân quyền, quy tắc routing nhất quán, kiểm thử API theo ID và quy trình di chuyển index nếu hệ thống đòi dữ liệu đúng và an toàn.

## Tài liệu đọc thêm

- [Elastic — Aliases (index aliases, filtered aliases, routing, write index)](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic — Index aliases API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-update-aliases)
- [Elastic — Mapping `_routing` field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-routing-field)
- [Elastic — Document-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level)
