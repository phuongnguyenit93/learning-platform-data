# Đường đi của yêu cầu ghi từ coordinating node đến primary và replica trong Elasticsearch

Khi ứng dụng gửi lệnh tạo hoặc cập nhật một document, Elasticsearch không đơn giản ghi JSON vào một máy chủ. Cluster phải xác định shard sở hữu document, chuyển yêu cầu đến **primary shard** hiện hành, nhân bản thao tác sang các **replica shard**, rồi trả kết quả cho client. Hiểu luồng này giúp giải thích tại sao một request có thể chậm, vì sao một replica gặp lỗi vẫn có thể cho kết quả ghi thành công, và tại sao document vừa ghi chưa chắc tìm thấy ngay bằng `_search`.

Bài học nằm trong chương **Kiến trúc phân tán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Phạm vi chung của module là lập chỉ mục và tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Bài này tập trung vào **một yêu cầu ghi document** trong kiến trúc phân tán; các khái niệm khác được nhắc đến khi cần để hiểu luồng ghi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt coordinating node, primary shard, replica shard và vai trò của cluster-manager/master-eligible node.
2. Mô tả các bước từ client request, shard routing, xử lý ở primary, replication đến response.
3. Giải thích `_routing`, `_seq_no`, `_primary_term`, `_shards` và `wait_for_active_shards`.
4. Phân biệt **write acknowledgement**, **durability** và **search visibility**.
5. Phân tích hành vi khi replica chậm, không khả dụng hoặc khi cluster bầu primary mới.
6. Kiểm tra luồng ghi bằng REST API và nhận biết các lỗi thường gặp khi gọi từ Java/Spring Data Elasticsearch.

## 2. Vai trò của node và shard trong một request ghi

Một **index** được chia thành một số **primary shard**. Mỗi primary shard có thể có các bản sao **replica shard**. Shard là đơn vị lưu trữ và phân phối dữ liệu; một shard vật lý là một Lucene index độc lập. Trong trạng thái cluster bình thường, mỗi shard group có một primary hiện hành và số replica được cấu hình.

| Thành phần | Vai trò trong luồng ghi |
|---|---|
| **Client** | Gửi yêu cầu `index`, `create`, `update`, `delete` hoặc `bulk` qua HTTP/SDK. |
| **Coordinating node** | Node nhận yêu cầu, xác định shard đích theo routing/cluster state, chuyển tới primary, thu kết quả và trả response. Mọi node nhận request đều có khả năng phối hợp; có thể cấu hình node chỉ chuyên điều phối. |
| **Primary shard** | Bản sao có thẩm quyền tiếp nhận thao tác ghi của shard group, thực hiện ghi cục bộ và điều phối sao chép tới replica đang thuộc tập đồng bộ. |
| **Replica shard** | Bản sao của primary, nhận và áp dụng thao tác ghi được chuyển từ primary; ngoài dự phòng dữ liệu còn có thể phục vụ truy vấn đọc. |
| **Cluster-manager / master-eligible node** | Quản lý cluster state, phân bổ shard và điều phối thay đổi primary khi cần; không bắt buộc nằm trên đường xử lý dữ liệu của mỗi request ghi. |

**Primary shard không đồng nghĩa với coordinating node** và cũng không đồng nghĩa node quản lý cluster. Một node dữ liệu có thể chứa primary của shard này nhưng chứa replica của shard khác. Vai trò “primary” là vai trò của **bản sao shard**, có thể chuyển sang bản sao khác sau failover.

Ví dụ index `orders_write_demo` có 2 primary shard và mỗi primary có 1 replica, trên cluster 3 data node:

```text
                      Index: orders_write_demo
                 number_of_shards:   2
                 number_of_replicas: 1

          NODE A                 NODE B                 NODE C
    +----------------+    +----------------+    +----------------+
    | shard 0 (P)    |    | shard 0 (R)    |    | shard 1 (P)    |
    |                |    |                |    | shard 1 (R)    |
    +----------------+    +----------------+    +----------------+

             Shard group 0: primary 0 + replica 0
             Shard group 1: primary 1 + replica 1
```

Sơ đồ chỉ là một phương án phân bổ có thể xảy ra, không phải Elasticsearch luôn đặt shard như vậy. Các replica của cùng một shard group không được đặt trên cùng node với primary của nó; tùy số node, chính sách allocation và trạng thái cluster, một số replica có thể chưa được gán.

## 3. Toàn bộ đường đi của một yêu cầu ghi

Giả sử ứng dụng gửi:

```http
PUT /orders_write_demo/_doc/order-1001
{
  "customer_id": "customer-18",
  "status": "new",
  "total_vnd": 2450000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

Yêu cầu có `_id = order-1001`. Từ góc nhìn logic, quá trình như sau:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant N as Coordinating node
    participant P as Primary shard
    participant R as Replica shard
    participant M as Cluster manager
    C->>N: PUT /index/_doc/id (JSON)
    Note over N: Xác định index, routing và shard đích
    N->>P: Chuyển thao tác ghi tới primary hiện hành
    Note over P: Kiểm tra + gán seq_no/primary_term<br/>Áp dụng ghi cục bộ, ghi translog
    P->>R: Chuyển thao tác tới bản sao đồng bộ
    Note over R: Áp dụng thao tác, ghi translog
    R-->>P: Hoàn tất / báo lỗi
    opt Replica lỗi hoặc primary thay đổi
        P->>M: Báo lỗi bản sao, cập nhật tập đồng bộ
    end
    P-->>N: Kết quả ghi và thống kê các shard copy
    N-->>C: HTTP response
```

**Lưu ý:** sơ đồ rút gọn minh họa một primary và một replica. Thực tế có thể có nhiều replica, thông điệp được gửi song song, nhiều bước xác minh cluster state và các nhánh lỗi/khôi phục. Không nên hiểu trình tự mạng trong sơ đồ là một giao thức bất biến ở mọi phiên bản Elasticsearch.

### Bước 1 — Coordinating node tiếp nhận yêu cầu

Node nhận HTTP request kiểm tra đầu vào ở mức phù hợp (index, ID, routing, quyền, dạng yêu cầu), dựa vào **cluster state** đang biết để xác định shard group cần ghi. Nếu node này không chứa primary đích, nó chuyển request nội bộ tới node đang giữ primary.

Coordinating node không phải “ổ ghi trung tâm” giữ mọi document: dữ liệu sẽ được xử lý ở shard được chọn. Yêu cầu ghi cho nhiều document (như `_bulk`) có thể được chia thành các nhóm theo shard rồi gửi đến các primary tương ứng.

### Bước 2 — Primary kiểm tra và áp dụng thao tác cục bộ

Primary hiện hành là điểm có thẩm quyền cho thao tác ghi trên shard group. Với index/create/update/delete, primary kiểm tra các điều kiện thao tác, phiên bản, quyền/metadata cần thiết và xử lý xung đột nếu có. Cụ thể:

- Elasticsearch gán **sequence number** (`_seq_no`) cho thao tác thay đổi document và gắn **primary term** (`_primary_term`) của kỷ nguyên primary hiện tại.
- Primary áp dụng thay đổi vào engine/index cục bộ và ghi thông tin vào **transaction log** (*translog*) theo chính sách durability.
- Primary gửi thao tác đã được xác định tới các bản sao thuộc tập **in-sync replicas** để chúng áp dụng cùng thay đổi.

`_seq_no` là thứ tự logic của các thao tác được primary gán, hữu ích cho khôi phục và kiểm soát cạnh tranh. `_primary_term` tăng khi có primary mới được phân công và giúp phân biệt thao tác từ primary hiện tại với primary cũ. Không nên xem `_seq_no` là “số thứ tự document trong index” hoặc dựa vào nó để sắp xếp kết quả tìm kiếm nghiệp vụ.

### Bước 3 — Replica áp dụng thao tác từ primary

Mỗi replica nhận thông tin thao tác (gồm thông tin thứ tự/primary term liên quan), áp dụng thay đổi trên engine cục bộ và ghi translog theo cấu hình. Replica **không tự quyết định nội dung ghi mới** theo một HTTP request độc lập; primary là nơi điều phối phiên bản của thao tác ghi đó.

Nếu mọi bản sao liên quan hoạt động bình thường, chúng phản hồi kết quả xử lý cho primary. Nếu replica chậm hoặc gặp lỗi, primary/cluster sẽ thực hiện cơ chế xử lý lỗi, có thể loại bản sao lỗi khỏi tập **in-sync** theo quy trình cập nhật cluster state trước khi coi nó không còn là bản sao cần được đồng bộ cho thao tác đó.

Điểm quan trọng: một replica đang được gán (*assigned*) không có nghĩa luôn theo kịp mọi thời điểm, và “cấu hình có 1 replica” không có nghĩa bản sao đó đang hoạt động hay đã xác nhận mọi ghi.

### Bước 4 — Primary phản hồi, coordinating node trả kết quả

Trong luồng ghi thành công thông thường, primary chờ các bản sao **in-sync** xử lý xong hoặc được xử lý lỗi theo cơ chế replication, rồi gửi kết quả về coordinating node. Coordinating node trả HTTP response cho client, bao gồm thông tin như `_id`, `result`, `_seq_no`, `_primary_term` và thống kê `_shards`.

Nếu không có replica đang hoạt động mà điều kiện bắt đầu ghi vẫn được thỏa mãn, request vẫn **có thể được xác nhận thành công bởi primary**. Không thể suy ra “đã có hai bản sao bền vững” chỉ từ mã HTTP 201/200; phải xem trạng thái cluster, mục tiêu replication và thống kê kết quả.

## 4. Shard routing: document được gửi tới primary nào?

Với index có nhiều primary shard, Elasticsearch phải chọn **một shard group nhất quán** cho cùng một document. Mặc định, routing sử dụng giá trị `_id`; nếu cung cấp custom `_routing`, routing sử dụng giá trị đó. Elasticsearch ánh xạ routing value qua hàm băm và cấu hình shard của index để chọn shard.

Để học trực quan, có thể tưởng tượng quá trình:

```text
PUT /orders_write_demo/_doc/order-1001
                |
                v
          routing value
         (mặc định: _id)
                |
                v
       hash + shard mapping
                |
                v
      target primary shard: 0 hoặc 1
```

**Không nên tự tính shard bằng công thức đơn giản `hash(_id) % number_of_shards` cho mọi cấu hình.** Elasticsearch có cơ chế routing nội bộ, có thể gồm `number_of_routing_shards` và routing partition. Cách hiểu quan trọng ở bước này là: cùng routing value và cùng cấu hình index sẽ được điều hướng nhất quán đến shard group tương ứng.

Ví dụ custom routing để đặt dữ liệu cùng khách hàng trong một shard group:

```http
PUT /orders_write_demo/_doc/order-1002?routing=customer-18
{
  "customer_id": "customer-18",
  "status": "new",
  "total_vnd": 3200000,
  "created_at": "2026-11-29T09:01:00Z"
}
```

Sau khi index bằng custom routing, các thao tác đọc theo ID, update hoặc delete trên document đó cũng cần gửi **cùng routing value**. Nếu thiếu routing, client có thể tìm sai shard và tưởng document không tồn tại; trong một số tình huống còn có thể tạo bản document cùng `_id` trên shard khác. Do đó, custom routing là quyết định thiết kế cần giữ nhất quán từ lúc tạo document đến khi xóa.

> Routing không tự tạo cơ chế cô lập dữ liệu giữa tenant. Việc phân quyền phải được thực thi bằng thiết kế chỉ mục, quyền và lớp ứng dụng đáng tin cậy, chứ không dựa vào routing value do client tùy ý cung cấp.

## 5. Thực hành: xem phân bổ shard và gửi yêu cầu ghi

Các lệnh trong phần này dùng REST API của Elasticsearch (ví dụ chạy trong Kibana Dev Tools). Dùng **cluster thử nghiệm** có ít nhất hai data node để dễ quan sát primary và replica đang hoạt động. Nếu cluster chỉ có một data node, replica của cùng shard group không thể đặt cùng primary trên node ấy.

### 5.1. Tạo index với 2 primary và 1 replica

```http
PUT /orders_write_demo
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "customer_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total_vnd": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

`number_of_shards: 2` tạo hai shard group, mỗi nhóm có một primary; `number_of_replicas: 1` yêu cầu thêm một replica cho mỗi nhóm. Vì vậy, khi tất cả bản sao đã được phân bổ, có **2 primary + 2 replica = 4 shard copy** cho index. Số bản sao không phải số document; mỗi document chỉ thuộc một shard group nhưng được lưu trên các copy của nhóm đó.

Kiểm tra cluster và vị trí shard:

```http
GET /_cluster/health/orders_write_demo?pretty

GET /_cat/shards/orders_write_demo?v=true&h=index,shard,prirep,state,node
```

Một cách diễn giải kết quả `_cat/shards` có thể là:

```text
index              shard prirep state   node
orders_write_demo  0     p      STARTED node-a
orders_write_demo  0     r      STARTED node-b
orders_write_demo  1     p      STARTED node-c
orders_write_demo  1     r      STARTED node-b
```

Ký hiệu `p` là primary, `r` là replica. **Vị trí và số shard STARTED thực tế có thể khác** do cách cluster phân bổ. Nếu health là `yellow`, thường có primary hoạt động nhưng ít nhất một replica chưa được phân bổ; chưa được coi là có đủ replica dự phòng.

### 5.2. Ghi document vào index

```http
PUT /orders_write_demo/_doc/order-1001?refresh=false
{
  "customer_id": "customer-18",
  "status": "new",
  "total_vnd": 2450000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

Một response **minh họa** trên cluster khỏe, có primary và một replica đang đồng bộ:

```json
{
  "_index": "orders_write_demo",
  "_id": "order-1001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  },
  "_seq_no": 0,
  "_primary_term": 1
}
```

Các số `_seq_no`, `_primary_term`, `_version` và `_shards` phụ thuộc trạng thái thực tế. Không mặc định response lúc nào cũng giống ví dụ.

| Thuộc tính | Ý nghĩa |
|---|---|
| `result` | `created`, `updated`, `deleted` hoặc loại kết quả tương ứng. |
| `_shards.total` | Số shard copy mà thao tác ghi được dự kiến thực hiện, trong phạm vi response này. |
| `_shards.successful` | Số shard copy được ghi thành công. |
| `_shards.failed` | Số shard copy được ghi nhận thất bại; xem thêm chi tiết failures nếu có. |
| `_seq_no` | Sequence number của thao tác trên primary shard. |
| `_primary_term` | Primary term gắn với thao tác ở kỷ nguyên primary hiện hành. |

**Lưu ý về HTTP status:** HTTP `201` thường ứng với thao tác tạo document mới. Một response với `_shards.successful: 1` vẫn có thể là ghi thành công nếu primary hoạt động và cơ chế xử lý replication đáp ứng điều kiện hiện tại. Vì vậy, ứng dụng cần xác định yêu cầu độ bền/dự phòng thay vì suy từ một trường đơn lẻ.

### 5.3. Theo dõi document vừa ghi

```http
GET /orders_write_demo/_doc/order-1001

GET /orders_write_demo/_search
{
  "query": {
    "term": {
      "status": "new"
    }
  }
}
```

`GET /_doc/id` mặc định là **realtime GET**, có thể thấy document vừa ghi mà không cần refresh. Ngược lại, `_search` theo cơ chế **near real-time search**, chỉ thấy những thay đổi đã được refresh để lộ ra cho bộ tìm kiếm. Vì request ghi trên dùng `refresh=false`, có thể xảy ra tình huống GET theo ID thấy document nhưng SEARCH chưa thấy. Điều này **không chứng minh replica đã mất dữ liệu**.

## 6. Có một primary, vậy replica xác nhận ghi như thế nào?

Một sai lầm phổ biến là nghĩ “đã cấu hình một replica thì mọi lần ghi bắt buộc hai bản sao phải đang hoạt động trước khi xử lý”. Thực tế cần phân biệt:

1. **Điều kiện bắt đầu ghi:** có đủ **active shard copies** ở thời điểm kiểm tra trước thao tác hay không.
2. **Cơ chế replication:** primary thực hiện và gửi thao tác đến các replica thuộc tập đồng bộ, xử lý các bản sao lỗi khi cần.
3. **Kết quả quan sát được:** response `_shards` và trạng thái cluster sau thao tác.

Tham số `wait_for_active_shards` quy định **điều kiện tối thiểu trước khi bắt đầu ghi**:

| Giá trị | Ý nghĩa thực hành |
|---|---|
| `1` | Mặc định phổ biến: cần primary đang hoạt động, không bắt buộc replica đã active trước khi bắt đầu. |
| `2` | Chờ ít nhất 2 shard copy active (thường primary + một replica với index ví dụ). |
| `all` | Chờ tất cả shard copy đã cấu hình active trước khi bắt đầu thao tác. |

Ví dụ chỉ chấp nhận bắt đầu ghi khi primary và replica đều active:

```http
PUT /orders_write_demo/_doc/order-1003?wait_for_active_shards=all&timeout=30s
{
  "customer_id": "customer-20",
  "status": "new",
  "total_vnd": 870000,
  "created_at": "2026-11-29T09:02:00Z"
}
```

Nếu replica vẫn chưa active khi hết thời gian chờ, thao tác có thể thất bại do chưa đủ active shard copies. Trong index có hai bản sao cho mỗi shard group (primary + một replica), `all` tương ứng chờ cả hai bản sao của **shard đích**.

**Giới hạn quan trọng:** `wait_for_active_shards=all` **không bảo đảm** tất cả replica sẽ ghi thành công đến cuối thao tác hoặc dữ liệu đã được sao lưu dài hạn. Đây là **kiểm tra trước khi xử lý**; một replica vẫn có thể lỗi sau kiểm tra. Với yêu cầu độ bền cao, cần hiểu cả replication, translog, chính sách vận hành cluster và snapshot.

### 6.1. Nếu replica gặp lỗi trong lúc ghi

Luồng xử lý có thể bao gồm:

1. Primary đã áp dụng thao tác cục bộ.
2. Khi chuyển tới replica, thao tác trên replica gặp lỗi hoặc bản sao không còn đủ điều kiện đồng bộ.
3. Primary yêu cầu xử lý replica lỗi theo cơ chế cluster-state/in-sync allocation; bản sao không còn được tính là thành viên đồng bộ nếu việc sao chép không thể xác nhận.
4. Client có thể nhận phản hồi thành công **nếu điều kiện xác nhận ghi vẫn thỏa**, dù mức dự phòng của cluster đã giảm.
5. Cluster sẽ khôi phục/cấp lại replica khi có tài nguyên và điều kiện phân bổ phù hợp.

Vì thế, hãy kiểm tra `_shards`, cluster health, shard allocation và các cảnh báo vận hành. `green` nghĩa là tất cả primary/replica được phân bổ; `yellow` thường là primary đủ nhưng thiếu ít nhất một replica; `red` nghĩa là có primary không hoạt động. Trạng thái phản ánh phân bổ hiện tại, không tự chứng minh dữ liệu đã được backup.

## 7. Xác nhận ghi, độ bền và khả năng tìm kiếm: ba khái niệm khác nhau

Đây là phần dễ gây nhầm nhất khi ứng dụng vừa ghi xong đã gọi tìm kiếm.

| Khái niệm | Câu hỏi trả lời | Yếu tố liên quan |
|---|---|---|
| **Write acknowledgement** | Elasticsearch đã phản hồi thành công cho request chưa? | Primary/replica processing, response, `_shards` |
| **Durability** | Dữ liệu có thể được phục hồi sau sự cố theo mức cam kết nào? | Translog, `index.translog.durability`, bản sao đồng bộ, failure model |
| **Search visibility** | `_search` đã nhìn thấy thay đổi chưa? | Refresh và searcher trên từng shard copy |

### 7.1. Translog và durability

Các thao tác ghi được Elasticsearch ghi vào **translog** để hỗ trợ khôi phục sau sự cố trước khi mọi thay đổi được commit xuống Lucene segment. Chính sách thường dùng là `index.translog.durability: request`: Elasticsearch đồng bộ translog phù hợp trước khi xác nhận thao tác theo cơ chế của engine. Cấu hình `async` có thể giảm chi phí fsync ở một số khối lượng công việc nhưng tăng cửa sổ có thể mất các thao tác vừa được chấp nhận nếu xảy ra sự cố.

Replication giúp dự phòng khi node/shard gặp lỗi, nhưng không thay thế snapshot, backup có thể kiểm tra phục hồi hay kế hoạch khôi phục thảm họa. Không nên xem nhiều replica là một bản backup bất biến: xóa nhầm hoặc cập nhật sai cũng có thể được sao chép tới replica.

### 7.2. Refresh và tìm kiếm gần thời gian thực

Sau khi index thành công:

- **Realtime GET theo ID** thường có thể trả document mới trước refresh.
- **Search** dựa trên searcher được refresh; vì vậy có thể chưa thấy cập nhật ngay lập tức.
- **Refresh** mở những thay đổi gần đây cho hoạt động tìm kiếm, nhưng không đồng nghĩa fsync translog hay snapshot.
- **Flush** liên quan đến Lucene commit/translog lifecycle, không phải cách bắt buộc mọi truy vấn nhìn thấy dữ liệu vừa ghi.

Ví dụ, để đợi thay đổi có thể được tìm kiếm khi dùng trong test hoặc quy trình ít ghi:

```http
PUT /orders_write_demo/_doc/order-1004?refresh=wait_for
{
  "customer_id": "customer-21",
  "status": "new",
  "total_vnd": 1270000,
  "created_at": "2026-11-29T09:03:00Z"
}
```

`refresh=wait_for` chờ một refresh phù hợp làm thay đổi có thể tìm kiếm được rồi mới trả response. `refresh=true` yêu cầu refresh ngay cho các shard liên quan nhưng có thể đắt nếu dùng cho mọi write; `refresh=false` không chủ động refresh. Độ trễ còn tùy `index.refresh_interval` và tải hệ thống. Trong luồng ghi lớn, nên dùng chiến lược refresh thích hợp thay vì buộc refresh từng document.

### 7.3. Vì sao không nên nhầm các tầng?

Nếu `PUT /_doc/id` trả 201 nhưng `_search` ngay sau đó không thấy, hãy kiểm tra refresh/visibility trước khi kết luận mất dữ liệu. Nếu replica không active, việc search vừa thấy document cũng **không chứng minh** cluster có đủ bản sao dự phòng. Nếu cluster đang `green`, điều đó không thay thế việc kiểm tra snapshot và khả năng restore.

## 8. Primary thay đổi và cơ chế ngăn primary cũ ghi sai

Trong cluster phân tán, primary có thể mất kết nối, node chết hoặc bị thay thế. Elasticsearch cần bảo đảm chỉ primary hợp lệ được phép điều phối ghi mới, tránh việc hai node cùng tự nhận mình là primary.

Các khái niệm nền tảng:

- **In-sync allocation IDs:** tập bản sao được cluster công nhận đã cập nhật đủ để được xem là ứng viên hợp lệ trong quá trình phục hồi/primary promotion. Bản sao không theo kịp sẽ cần recovery trước khi trở lại trạng thái phù hợp.
- **Primary term:** thay đổi khi primary mới được phân công. Nó hỗ trợ phát hiện thao tác cũ từ primary trước đó và cơ chế fencing.
- **Sequence number:** xác định thứ tự thao tác trong lịch sử shard, hỗ trợ nhận diện thay đổi đã xử lý và phục hồi.
- **Local/global checkpoint:** dùng để theo dõi các thao tác liên tục đã được xử lý theo quy tắc của từng shard copy và trên các bản sao liên quan, phục vụ recovery/retention.

Tình huống đơn giản:

```text
Trước sự cố:
  Shard 0: node A = Primary (term 3)
           node B = Replica

Node A không còn khả dụng
  Cluster cập nhật phân công primary
  Node B trở thành Primary (term 4)

Sau failover:
  Request mới -> node B (Primary, term 4)
  Các thao tác thuộc primary cũ phải được phát hiện/kiểm soát
  Replica thay thế có thể cần đồng bộ lại từ primary mới
```

Đây là mô hình khái niệm. Thực tế, client/coordinating node có thể gặp thay đổi cluster state, chuyển tiếp hoặc retry tùy điều kiện. Không suy rằng mọi lỗi giữa quá trình luôn được Elasticsearch trả thành công; một lần timeout ở client có thể xảy ra **sau khi thao tác đã được áp dụng**, nên client không thể luôn kết luận request đã thất bại hay chưa được thực hiện.

### 8.1. Thiết kế retry và idempotency

Với mạng không ổn định, client có thể không nhận được response dù primary đã xử lý thao tác. Một retry thiếu kiểm soát có thể làm phát sinh tác dụng phụ hoặc ghi đè dữ liệu mới hơn.

Các lựa chọn thường gặp:

1. **Dùng `_id` ổn định:** ghi lại cùng ID với cùng dữ liệu có thể tránh tạo nhiều document khác ID, nhưng vẫn có ngữ nghĩa ghi đè; không tự biến mọi workflow thành idempotent.
2. **Dùng `op_type=create` hoặc `_create` khi cần tạo duy nhất:** retry sau khi đã tạo sẽ nhận xung đột 409 thay vì ghi đè document đã có.
3. **Dùng optimistic concurrency control (OCC):** `if_seq_no` và `if_primary_term` giúp từ chối thao tác dựa trên bản document cũ.
4. **Phân biệt retry có thể thực hiện lại và lỗi nghiệp vụ:** không retry vô hạn đối với xung đột 409, lỗi mapping 400 hoặc thiếu quyền 403.

Ví dụ lấy version thực tế của document:

```http
GET /orders_write_demo/_doc/order-1001
```

Từ response GET, ứng dụng lấy `_seq_no` và `_primary_term` hiện tại. Sau đó chỉ cập nhật nếu chúng chưa đổi:

```http
PUT /orders_write_demo/_doc/order-1001?if_seq_no=<SEQ_NO>&if_primary_term=<PRIMARY_TERM>
{
  "customer_id": "customer-18",
  "status": "paid",
  "total_vnd": 2450000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

Hai giá trị trong dấu ngoặc nhọn là **placeholder cần thay bằng số trả về từ GET**. Nếu document bị client khác thay đổi giữa hai bước, Elasticsearch có thể trả `409 version_conflict_engine_exception`. Khi đó ứng dụng cần đọc lại dữ liệu và quyết định có nên áp dụng lại thay đổi.

## 9. Update, delete và Bulk cũng đi qua primary

### 9.1. Update document

```http
POST /orders_write_demo/_update/order-1001
{
  "doc": {
    "status": "paid"
  }
}
```

Update theo ID được định tuyến tới primary của document. Ở đó, Elasticsearch thực hiện luồng đọc phiên bản hiện tại, áp dụng thay đổi rồi lập chỉ mục lại document theo cơ chế update; thao tác thay đổi tiếp tục được sao chép đến replica. Nếu có ghi đồng thời, update có thể gặp version conflict; tham số `retry_on_conflict` được dùng cho một số trường hợp khi chủ đích cho phép thử lại, nhưng không nên dùng để che lỗi logic nghiệp vụ.

### 9.2. Delete document

```http
DELETE /orders_write_demo/_doc/order-1001
```

Delete cũng được định tuyến đến shard group và xử lý ở primary rồi chuyển tới replica. Dữ liệu xóa được phản ánh trong lịch sử thao tác và các cơ chế đồng bộ; cách Lucene thu hồi dung lượng vật lý không đồng nghĩa dữ liệu biến mất khỏi disk ngay khi HTTP response thành công.

### 9.3. Bulk indexing

`_bulk` tăng hiệu quả khi gửi nhiều thao tác; coordinating node tổ chức các item theo shard đích, nên một bulk request có thể tác động đến **nhiều primary**.

```http
POST /_bulk
{"index":{"_index":"orders_write_demo","_id":"order-2001"}}
{"customer_id":"customer-30","status":"new","total_vnd":1500000,"created_at":"2026-11-29T10:00:00Z"}
{"index":{"_index":"orders_write_demo","_id":"order-2002"}}
{"customer_id":"customer-31","status":"new","total_vnd":2100000,"created_at":"2026-11-29T10:01:00Z"}
```

Bulk dùng **NDJSON**: một dòng action/metadata, một dòng source cho các action cần source; request gửi qua HTTP phải có dòng kết thúc thích hợp và Content-Type `application/x-ndjson`. Trong Kibana Dev Tools, ví dụ trên thể hiện nội dung logic; với curl hay SDK, phải thiết lập body/headers đúng chuẩn NDJSON.

**Một bulk response HTTP 200 không đảm bảo mọi item thành công.** Hãy kiểm tra `errors` ở cấp response và status/error của từng item. Khi retry, ưu tiên gửi lại những item lỗi có thể retry, kết hợp _id và điều kiện cạnh tranh phù hợp để tránh tác dụng phụ ngoài ý muốn.

## 10. Quan sát sự cố và độ trễ của đường ghi

Trong môi trường có tải, độ trễ ghi có thể đến từ nhiều điểm: queue/write thread pool, điều phối request, routing, chờ active shard, xử lý mapping/analyzer, áp dụng thao tác ở primary, I/O translog, replica chậm, mạng nội bộ hoặc refresh khi được yêu cầu.

| Triệu chứng | Khả năng liên quan | Hướng kiểm tra |
|---|---|---|
`unavailable_shards_exception` | Primary chưa active hoặc điều kiện `wait_for_active_shards` không thỏa | Cluster health, allocation, số replica và timeout |
`429 Too Many Requests` / rejection | Hệ thống quá tải hoặc cơ chế admission/queue | Write thread pool, indexing pressure, tốc độ bulk, backoff |
`409 version_conflict_engine_exception` | Document thay đổi giữa đọc và ghi, hoặc create trùng ID | OCC, `op_type=create`, chiến lược retry |
`400 mapper_parsing_exception` | Dữ liệu không phù hợp mapping | Kiểm tra field/type và payload |
`401/403` | Xác thực hoặc phân quyền | Credential, role/index privileges |
`503` hoặc timeout | Cluster/shard chưa sẵn sàng, quá tải hoặc sự cố mạng | Shard states, node logs, thread pools, phân bổ |
Ghi thành công nhưng `_search` chưa thấy | Chưa refresh | So sánh realtime GET và search, kiểm tra refresh interval |
`_shards.successful` thấp hơn dự kiến | Replica chưa hoạt động hoặc bản sao lỗi | Xem `_shards`, cluster health, allocation/recovery |

Các API hỗ trợ quan sát:

```http
GET /_cluster/health/orders_write_demo?pretty

GET /_cat/shards/orders_write_demo?v=true&h=index,shard,prirep,state,node

GET /_cat/thread_pool/write?v=true&h=node_name,name,active,queue,rejected

GET /orders_write_demo/_stats/indexing,translog,refresh?pretty
```

*CAT API* phục vụ quan sát thủ công; với hệ thống giám sát tự động nên cân nhắc API JSON tương ứng và dashboard/telemetry để thu thập số liệu ổn định theo thời gian.

### 10.1. Các nút thắt thường gặp

- **Hot shard:** nhiều document có cùng routing tập trung vào một primary; tải không cân bằng dù cluster có nhiều node.
- **Replica ở node chậm:** replication và I/O chậm có thể kéo dài thời gian xử lý write.
- **Bulk quá lớn:** tăng peak memory, queue, rejection hoặc thời gian giữ request; cần chọn batch size và concurrency qua đo đạc.
- **Bắt refresh mỗi request:** tạo chi phí segment/searcher khi throughput cao; nên chọn chính sách visibility theo yêu cầu nghiệp vụ.
- **Tăng số replica thiếu tài nguyên:** replication dùng CPU, mạng và lưu trữ; không đơn thuần là thêm một copy miễn phí.

Đừng mặc định thêm node sẽ giải quyết mọi nút thắt: nếu toàn bộ ghi dồn vào **một shard group**, primary của shard đó vẫn là điểm xử lý có thẩm quyền. Cần đánh giá chiến lược routing, số primary và phân bổ tải từ khi thiết kế index.

## 11. Mối liên hệ với Java và Spring Data Elasticsearch

Ứng dụng Java/Spring Data thường chỉ thấy API như `index` hoặc `save`, nhưng mỗi lời gọi vẫn tuân thủ luồng **coordinating node → primary shard → replica** của Elasticsearch. SDK xử lý giao thức, serialization và transport; nó không thay thế các quy tắc routing, acknowledgment, refresh hay concurrency.

Ví dụ Java API Client ở dạng minh họa (sau khi đã cấu hình một `ElasticsearchClient client` hợp lệ):

```java
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.util.Map;

Map<String, Object> order = Map.of(
    "customer_id", "customer-40",
    "status", "new",
    "total_vnd", 1750000,
    "created_at", "2026-11-29T10:02:00Z"
);

IndexResponse response = client.index(i -> i
    .index("orders_write_demo")
    .id("order-3001")
    .document(order)
);

System.out.println(response.result());
System.out.println(response.id());
```

Nếu sử dụng custom routing thì phải đặt routing tương ứng ở request ghi và các request truy cập theo ID về sau. Với yêu cầu “ghi xong phải tìm được ngay”, ứng dụng phải thiết kế rõ refresh policy (ví dụ chỉ chờ refresh ở các luồng cần thiết), không coi response từ `index` là bằng chứng `_search` đã thấy dữ liệu.

Khi client timeout hoặc mất kết nối, cần quyết định retry trên cơ sở khả năng request đã hoàn thành ở server, mức idempotency của thao tác và các điều kiện OCC. Đối với bulk, kiểm tra kết quả **từng item**.

## 12. Bài tập thực hành có kiểm chứng

### Bài 1 — Xác định đường đi của một document

Tạo `orders_write_demo` như ví dụ, gọi `_cat/shards` và vẽ shard group 0/1 trên các node thực tế. Gửi một PUT có `_id` cố định. Giải thích vì sao chỉ một primary shard xử lý document dù index có hai primary.

**Kết quả mong đợi:** phân biệt được “số primary của index” với “số primary nhận một thao tác ghi document”.

### Bài 2 — Phân tích response khi replica thiếu

Trong **cluster test có kiểm soát**, so sánh trường hợp replica `STARTED` với trường hợp replica không được phân bổ. Ghi document với thiết lập mặc định và với `wait_for_active_shards=all&timeout=30s`. Ghi lại HTTP status, `_shards` và cluster health.

**Kết quả mong đợi:** giải thích được mặc định một primary active có thể đủ để bắt đầu ghi, còn `all` là điều kiện kiểm tra trước thao tác. Không mô phỏng sự cố trên cluster production hoặc xóa dữ liệu thật để tạo bài test.

### Bài 3 — So sánh realtime GET và near real-time search

Ghi document bằng `refresh=false`; gọi `GET /_doc/id` rồi `_search`. Tiếp theo thử `refresh=wait_for` với document khác và kiểm tra search sau khi response hoàn tất.

**Kết quả mong đợi:** nhận biết khoảng trễ visibility, đồng thời nêu được lý do refresh không đồng nghĩa replication hay backup.

### Bài 4 — Xung đột cập nhật có chủ ý

Đọc document để lấy `_seq_no` và `_primary_term`. Thực hiện một update làm document thay đổi; sau đó thử ghi bằng cặp seq_no/term **cũ**.

**Kết quả mong đợi:** request thứ hai nhận 409; giải thích vì sao OCC ngăn ghi đè dựa trên trạng thái cũ.

### Bài 5 — Bulk và phân tích item

Gửi bulk gồm hai document hợp lệ và một document cố ý sai kiểu `total_vnd` trong môi trường thử nghiệm. Kiểm tra `errors`, status từng item và số document được lưu thành công.

**Kết quả mong đợi:** hiểu bulk có thể thành công một phần dù HTTP status tổng thể là 200, và chỉ retry các item có lỗi phù hợp.

## 13. Câu hỏi ôn tập

1. Vì sao coordinating node không nhất thiết lưu primary của document nó nhận request ghi?
2. Với index 2 primary và 1 replica, một document được ghi lên bao nhiêu shard group? Trong trạng thái khỏe có bao nhiêu copy của group đó?
3. `_routing` tác động tới shard nào? Sai routing khi đọc theo ID gây hậu quả gì?
4. Tại sao `wait_for_active_shards=all` không tương đương “mọi replica chắc chắn đã ghi bền vững”?
5. `_seq_no` và `_primary_term` có vai trò gì trong OCC và failover?
6. Vì sao `GET /_doc/id` thấy document nhưng `_search` có thể chưa thấy?
7. Khi replica đang lỗi, một write response vẫn có thể thành công trong điều kiện nào?
8. Vì sao bulk HTTP 200 vẫn phải kiểm tra `errors` và từng item?
9. Trường hợp nào nên dùng `op_type=create`, khi nào cần OCC, và khi nào retry có thể gây ghi đè?
10. Vì sao replica không thay thế được snapshot/backup?

## 14. Tóm lược kiến thức

Đối với một thao tác ghi document, **coordinating node** nhận request và định tuyến tới **primary shard** của shard group thích hợp. **Primary** xử lý thay đổi, gán thông tin thứ tự, ghi cục bộ và chuyển thao tác đến các **replica in-sync**. Sau quá trình xử lý và giải quyết lỗi replication phù hợp, kết quả đi ngược về coordinating node rồi tới client.

Khi phân tích một yêu cầu ghi, hãy đặt ba câu hỏi riêng: **request đã được xác nhận chưa**, **thay đổi được bảo vệ trước sự cố ở mức nào**, và **truy vấn tìm kiếm đã nhìn thấy thay đổi chưa**. Từ đây có thể học tiếp recovery, shard allocation, translog, refresh, replication, concurrency control và tối ưu indexing throughput. Những khái niệm đó cũng áp dụng khi dùng Java hoặc Spring Data Elasticsearch: API gọi ghi có thể đơn giản, nhưng độ tin cậy phụ thuộc cách cluster vận hành và cách ứng dụng xử lý kết quả.
