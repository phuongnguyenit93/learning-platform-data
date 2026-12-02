# Thuật ngữ: instance, keyspace, client, shard và replica trong Redis

Khi mới học Redis, những câu như “client kết nối vào instance”, “key nằm trong keyspace”, “Cluster chia dữ liệu thành các shard” hay “replica đồng bộ với primary” dễ bị hiểu lẫn. Năm thuật ngữ này mô tả **năm khía cạnh khác nhau** của cùng một hệ thống: nơi Redis chạy, tập dữ liệu nó quản lý, bên sử dụng dữ liệu, cách phân chia dữ liệu và cách tạo bản sao.

Bài học thuộc phần **Tổng quan Redis**, đặt nền tảng cho việc học thiết kế khóa, cache, TTL, lưu bền, replication, clustering, Java client và chẩn đoán hiệu năng. Các mô tả về Cluster dưới đây chủ yếu dùng mô hình **Redis OSS Cluster**.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Giải thích chính xác `instance`, `keyspace`, `client`, `shard`, `replica` và chỉ ra chúng liên hệ với nhau thế nào.
- Phân biệt **instance với máy chủ vật lý**, **keyspace với kiểu dữ liệu**, **shard với replica**, **client với kết nối**.
- Mô tả đường đi của một yêu cầu đọc/ghi trong Redis standalone, replication và Redis Cluster.
- Hiểu quy tắc phân phối 16.384 hash slot trong Redis Cluster và vì sao một lệnh nhiều khóa có thể bị giới hạn.
- Sử dụng các lệnh `INFO`, `CLIENT LIST`, `DBSIZE`, `ROLE` và `CLUSTER` để kiểm tra những khái niệm này khi thực hành.

## 2. Bức tranh tổng thể

| Thuật ngữ | Câu hỏi mà nó trả lời | Diễn giải ngắn |
| --- | --- | --- |
| **Instance** | Redis đang chạy **ở đâu, dưới cấu hình nào**? | Một tiến trình Redis server đang chạy, quản lý bộ nhớ, các kết nối và tập dữ liệu của chính nó. |
| **Keyspace** | Có những **khóa nào** trong phạm vi dữ liệu đang xét? | Tập các khóa và giá trị trong một Redis database logic; khi nói ở cấp instance, cần lưu ý instance có thể chứa nhiều database logic. |
| **Client** | **Ai** đang gửi lệnh đến Redis? | Ứng dụng, thư viện hoặc công cụ sử dụng giao thức Redis; thường thông qua một hay nhiều kết nối mạng. |
| **Shard** | Dữ liệu được **chia ra đâu** để mở rộng dung lượng và tải ghi? | Một phần của tập khóa được phân cho một primary trong cơ chế sharding. |
| **Replica** | Dữ liệu có **bản sao** ở đâu? | Một Redis instance nhận dữ liệu sao chép từ primary, thường theo cơ chế bất đồng bộ. |

Một hình dung ngắn:

- **Instance** là một nơi thực thi Redis.
- **Keyspace** là các khóa được lưu và có thể truy cập theo database trong nơi thực thi đó.
- **Client** là bên gửi lệnh đọc/ghi.
- **Shard** là một phần dữ liệu của hệ thống khi các khóa được chia giữa nhiều primary.
- **Replica** là instance giữ bản sao dữ liệu của một primary.

Không phải ứng dụng Redis nào cũng có shard hoặc replica. Một triển khai standalone có thể chỉ có **một instance**, một ứng dụng client, và các khóa ở database mặc định.

## 3. Instance — một Redis server đang chạy

**Redis instance** thường chỉ **một tiến trình Redis server** được khởi động với cấu hình và trạng thái riêng. Nó có bộ nhớ, danh sách client connection, các khóa đang lưu, chế độ lưu bền và vai trò replication riêng.

Ví dụ:

```text
Ứng dụng Java
     |
     | TCP / RESP
     v
redis-server (instance A)
  - địa chỉ truy cập: redis-a.example:6379
  - cấu hình và tài nguyên bộ nhớ
  - database logic (ví dụ db0)
  - dữ liệu: session:abc, user:42, stats:visits...
```

Địa chỉ và cổng trên chỉ mang tính minh họa. Cùng một máy ảo hoặc máy vật lý **có thể chạy nhiều Redis instance** với cổng/cấu hình khác nhau; một instance cũng có thể chạy trong container. Vì thế:

- **Instance không đồng nghĩa với host vật lý** hoặc toàn bộ máy chủ hệ điều hành.
- **Instance không đồng nghĩa với Cluster**: Cluster gồm nhiều Redis instance có phối hợp với nhau.
- Trong tài liệu Redis Cluster, từ **node** thường được dùng cho một instance tham gia Cluster. Một node có thể giữ vai trò primary hoặc replica.

Các tham số như `maxmemory`, chính sách eviction, persistence và số lượng kết nối ảnh hưởng đến hành vi của instance. Chẳng hạn, khi instance hết bộ nhớ theo chính sách đã cấu hình, cả các khóa thuộc những tính năng khác nhau cùng chạy trên instance đó có thể bị tác động.

### 3.1. Khảo sát một instance

Các ví dụ giả định có một Redis standalone phục vụ ở cổng `6379` trên máy thực hành:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO memory
redis-cli -h 127.0.0.1 -p 6379 INFO replication
```

- `PING` kiểm tra khả năng giao tiếp; thường trả `PONG` nếu kết nối và quyền truy cập hợp lệ.
- `INFO server` cung cấp thông tin của Redis server, như phiên bản và đặc điểm tiến trình.
- `INFO memory` cung cấp các chỉ số bộ nhớ.
- `INFO replication` cho biết vai trò replication và các thông tin liên quan.

`INFO` mô tả **instance mà lệnh được gửi tới**. Nếu bạn kiểm tra một node khác trong Cluster, chỉ số và số khóa có thể khác.

## 4. Keyspace — không gian các khóa

Redis lưu dữ liệu theo cặp **key → value**. Giá trị có thể mang kiểu String, Hash, List, Set, Sorted Set, Stream... **Keyspace** là tập hợp các khóa có thể được quản lý/tra cứu trong phạm vi một Redis database logic. Keyspace không phải một kiểu dữ liệu bổ sung như Hash hoặc Stream.

Ví dụ trong database `0`:

```text
Keyspace (database 0)
├── session:abc           -> String
├── user:42               -> Hash
├── users:online          -> Set
├── leaderboard:weekly    -> Sorted Set
└── stream:orders         -> Stream
```

Mỗi tên khóa xác định **một giá trị có kiểu** trong database của nó. Dấu hai chấm `:` trong tên khóa là **quy ước của ứng dụng**, không tạo thư mục hoặc namespace được Redis cô lập riêng. Khóa `user:42` và `user:42:cart` là hai khóa độc lập.

### 4.1. Database logic và phạm vi keyspace

Trong Redis standalone, cấu hình có thể cho phép nhiều database logic, thường được đánh số `0`, `1`, `2`... Redis mặc định có 16 database logic trong cấu hình phổ biến, nhưng số lượng này có thể thay đổi.

- Kết nối mới trong trường hợp thông thường bắt đầu ở database `0`.
- Lệnh `SELECT 1` chuyển **database của kết nối hiện tại** sang database `1`, nếu database này tồn tại.
- Cùng một chuỗi tên khóa có thể tồn tại ở database `0` và `1` với hai giá trị khác nhau.
- Các database logic vẫn chia sẻ tài nguyên/cấu hình của **cùng instance**; đây không phải biện pháp phân lập tenant hoặc ranh giới bảo mật độc lập.

**Redis OSS Cluster chỉ hỗ trợ database `0` và không cho chuyển sang database khác bằng `SELECT`.** Vì vậy, trong Cluster, ứng dụng thường phân biệt nhóm khóa bằng quy ước tên như `app:users:42`.

### 4.2. Xem keyspace mà không cần liệt kê mọi khóa

```bash
redis-cli -p 6379 SET session:abc "user:42" EX 600
redis-cli -p 6379 HSET user:42 name "Linh" tier "gold"
redis-cli -p 6379 TYPE user:42

redis-cli -p 6379 INFO keyspace
redis-cli -p 6379 DBSIZE
redis-cli -p 6379 --scan --pattern 'user:*'
```

Ý nghĩa:

- `TYPE user:42` trả `hash` vì giá trị của khóa đó có kiểu Hash.
- `INFO keyspace` thường có các dòng `db0:keys=...,expires=...,avg_ttl=...` cho những database đang có khóa. Đây là thống kê ở **instance được hỏi**, không phải tự động tổng hợp mọi node.
- `DBSIZE` trả số khóa trong **database đang chọn của kết nối đến instance đó**.
- `redis-cli --scan --pattern 'user:*'` duyệt khóa từng đợt bằng cơ chế `SCAN`. Khi dữ liệu thay đổi trong lúc duyệt, không được xem kết quả là một ảnh chụp nhất quán; một khóa cũng có thể xuất hiện nhiều lần.

Trong Redis Cluster, một lệnh `SCAN` gửi vào một node chỉ duyệt các khóa hiện nằm trên **node đó**. Khi cần thống kê hoặc rà soát toàn Cluster, phải xét các primary/shard liên quan.

> **TTL và keyspace:** `SET ... EX 600` đặt thời gian sống cho khóa. Khóa có thể biến mất vì hết hạn hoặc bị xóa. Do đó, số lượng khóa và tập khóa trong keyspace thay đổi theo thời gian; “đã ghi một lần” không có nghĩa khóa tồn tại mãi.

### 4.3. Tránh nhầm “keyspace” với “keyspace notification”

Redis có tính năng **keyspace notifications** để phát thông báo Pub/Sub về một số sự kiện như thay đổi hoặc hết hạn khóa khi được cấu hình. Đây là **tính năng quan sát sự kiện**, khác với bản thân keyspace là tập khóa. Thông báo Pub/Sub không phải nhật ký sự kiện lưu bền để đọc lại khi client mất kết nối.

## 5. Client — bên gửi lệnh và các kết nối của nó

**Redis client** có thể là:

- Công cụ dòng lệnh `redis-cli`.
- Ứng dụng Java dùng một thư viện Redis client (ví dụ Lettuce hoặc Jedis).
- Một dịch vụ Node.js, Python, Go... kết nối tới Redis.

Client gửi lệnh bằng Redis protocol (RESP) qua kết nối được cấu hình; Redis server thực thi lệnh và trả kết quả.

```mermaid
sequenceDiagram
    participant App as Ứng dụng / client
    participant Redis as Redis instance
    App->>Redis: SET session:abc "user:42" EX 600
    Redis-->>App: OK
    App->>Redis: GET session:abc
    Redis-->>App: "user:42"
```

Cần phân biệt **ứng dụng client** và **client connection**:

- Một ứng dụng có thể mở **nhiều kết nối** (pool, kết nối dành cho Pub/Sub, kết nối blocking hoặc nhiều node).
- Mỗi kết nối có trạng thái riêng như database đang chọn ở standalone, chế độ giao thức hoặc các trạng thái kết nối khác.
- Trong Redis Cluster, một thư viện client hiểu Cluster có thể giữ kết nối tới **nhiều node**, định tuyến lệnh theo hash slot và xử lý phản hồi chuyển hướng.

Để quan sát các kết nối tới một instance:

```bash
redis-cli -p 6379 CLIENT LIST
redis-cli -p 6379 INFO clients
```

`CLIENT LIST` hiển thị các kết nối mà Redis instance đang biết (địa chỉ, thời gian kết nối, trạng thái...). `INFO clients` là thống kê tổng hợp về client. Trên môi trường có ACL, các lệnh kiểm tra cần được cấp quyền tương ứng.

### 5.1. Vì sao khái niệm client quan trọng?

Giả sử ứng dụng A vừa ghi `SET product:9:stock 12` lên primary, rồi ngay sau đó đọc từ replica. Nếu replica chưa nhận thay đổi, client có thể nhìn thấy giá trị cũ. Đây là **vấn đề chọn nơi đọc và tính nhất quán**, không phải lỗi kiểu dữ liệu hay khác keyspace.

Tương tự, một client dùng `SELECT 1` ở standalone nhưng một kết nối khác trong pool vẫn ở database `0` sẽ nhìn thấy tập khóa khác. Cấu hình database phải được quản lý nhất quán theo cách thư viện client hoạt động.

## 6. Shard — phần dữ liệu được phân chia để mở rộng theo chiều ngang

**Sharding** là chia tập khóa của một hệ thống thành các **phân vùng** được lưu bởi nhiều primary. Mỗi phần như vậy là một **shard**. Sharding chủ yếu phục vụ mở rộng dung lượng và phân phối tải; nó khác với replication là sao chép cùng dữ liệu.

Ví dụ minh họa:

```text
Tập khóa của ứng dụng
   |
   +-- shard A (primary A): một phần các khóa
   |
   +-- shard B (primary B): một phần khác các khóa
   |
   +-- shard C (primary C): phần khóa còn lại
```

### 6.1. Hash slot trong Redis OSS Cluster

Redis OSS Cluster tổ chức không gian phân chia thành **16.384 hash slot**, đánh số `0` đến `16383`. Mỗi khóa được ánh xạ vào một hash slot bằng hàm băm của khóa; về nguyên tắc:

```text
hash_slot = CRC16(key) mod 16384
```

Trong thực tế, quy tắc **hash tag** có thể khiến chỉ một phần tên khóa được đưa vào hàm băm. Các hash slot được phân cho các **primary** trong Cluster. Shard của một primary là phần dữ liệu gắn với các slot mà primary đó đang phụ trách.

Ví dụ phân bổ minh họa:

| Primary | Hash slot do primary phụ trách |
| --- | --- |
| A | `0–5460` |
| B | `5461–10922` |
| C | `10923–16383` |

Đây chỉ là một cách phân chia. Quá trình resharding có thể di chuyển slot và các khóa tương ứng từ primary này sang primary khác. **Slot là đơn vị phân vùng logic**, không phải một Redis process riêng biệt.

### 6.2. Hash tag giúp giữ các khóa liên quan trong cùng slot

Khi tên khóa chứa cặp dấu ngoặc nhọn hợp lệ có nội dung không rỗng, Redis Cluster dùng phần bên trong cặp ngoặc nhọn làm **hash tag** để tính slot. Ví dụ:

```text
cart:{user42}:items
cart:{user42}:total
profile:{user42}
```

Cả ba khóa cùng hash tag `user42` nên sẽ ánh xạ tới **cùng một hash slot**, dù tiền tố/hậu tố khác nhau. Điều này hữu ích khi thao tác cần nhiều khóa cùng slot.

Kiểm tra:

```bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{user42}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{user42}:total'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'profile:{user42}'
```

Nếu gửi tới Redis Cluster hợp lệ, ba lệnh trên sẽ trả cùng một số slot. Cổng `7000` chỉ là cổng minh họa cho node Cluster thực hành.

**Điểm cần nhớ:** lệnh nhiều khóa trong Redis Cluster thường yêu cầu các khóa nằm trong cùng hash slot, nếu không sẽ gặp lỗi như `CROSSSLOT`. Hai khóa “ở cùng primary” nhưng khác slot cũng chưa chắc đủ điều kiện cho một lệnh nhiều khóa. Hash tag giải quyết nhu cầu đặt nhóm khóa cụ thể vào cùng slot, nhưng sử dụng một tag cho quá nhiều khóa có thể gây phân bố tải không đều.

### 6.3. Client định tuyến tới đúng shard ra sao?

Một Cluster-aware client thường tìm hash slot của khóa, tra bảng slot → primary, rồi gửi yêu cầu đến node phù hợp. Trong khi Cluster thay đổi cấu hình hoặc di chuyển slot, node có thể trả chuyển hướng `MOVED` hoặc `ASK`. Client cần xử lý các phản hồi này; tùy trường hợp, `ASK` gắn với giai đoạn chuyển slot.

`redis-cli -c` là ví dụ một client có khả năng theo chuyển hướng Cluster. Khi ứng dụng dùng thư viện Java, cần bật/khởi tạo chế độ Redis Cluster theo tài liệu của thư viện thay vì xem Cluster như một endpoint standalone cố định.

## 7. Replica — bản sao của dữ liệu trên primary

Một **replica** là Redis instance nhận dữ liệu sao chép từ **primary**. Trong chế độ replication thông thường, primary xử lý ghi; replica tiếp nhận thay đổi từ primary và có thể phục vụ một số truy vấn đọc tùy cấu hình.

```mermaid
flowchart LR
    W["Client ghi"] --> P["Primary instance"]
    P -->|"Replication"| R1["Replica 1"]
    P -->|"Replication"| R2["Replica 2"]
    Q["Client đọc"] -->|"Đọc primary hoặc replica<br/>theo yêu cầu nhất quán"| P
    Q -.-> R1
```

Điểm quan trọng:

1. **Replica chứa bản sao dữ liệu của primary mà nó theo dõi**, không tự tạo một phân vùng dữ liệu mới.
2. Replication thông thường **bất đồng bộ**: primary có thể trả thành công một lệnh ghi trước khi replica nhận được thay đổi. Vì vậy, đọc từ replica có thể thấy dữ liệu cũ.
3. Khi primary gặp sự cố, một replica **có thể được thăng cấp** thành primary thông qua cơ chế điều phối phù hợp (ví dụ Sentinel trong triển khai không có Cluster, hoặc Redis Cluster failover). Chỉ có replica tự thân không có nghĩa hệ thống đã cấu hình tự động failover.
4. Replication **không thay thế persistence hoặc backup**. Dữ liệu bị xóa nhầm hoặc thay đổi sai ở primary cũng có thể được sao chép tới replica. Trong tình huống failover, một số ghi chưa lan truyền tới replica có thể mất.

### 7.1. Phân biệt shard và replica

| Khía cạnh | Shard | Replica |
| --- | --- | --- |
| Mục đích chính | **Chia** dữ liệu để tăng khả năng chứa và phân phối tải ghi | **Sao chép** dữ liệu để tăng sẵn sàng và có thể mở rộng đọc |
| Dữ liệu giữa các node | Các shard giữ **những phần khóa khác nhau** | Replica theo dõi **cùng tập dữ liệu logic** với primary của nó, có thể trễ |
| Tác động tới tổng số khóa duy nhất | Phân bổ khóa duy nhất giữa các shard | Không làm tăng số khóa logic duy nhất của hệ thống |
| Khi primary lỗi | Shard không còn primary hoạt động nếu chưa có failover | Replica phù hợp có thể được thăng cấp nếu có cơ chế failover |
| Cần lưu ý | Slot, định tuyến, phân bổ tải, lệnh nhiều khóa | Độ trễ đồng bộ, mất ghi chưa sao chép, độ nhất quán đọc |

Đọc trạng thái replication của **một node** bằng:

```bash
redis-cli -p 6379 ROLE
redis-cli -p 6379 INFO replication
```

Kết quả sẽ khác nhau tùy node đang làm primary hoặc replica. Ví dụ, `INFO replication` thường có thông tin về role và trạng thái kết nối với upstream/downstream. Không nên suy ra một instance là shard riêng chỉ vì nó có replica.

## 8. Ghép năm khái niệm thành một kiến trúc Redis Cluster

Sơ đồ sau minh họa một Redis Cluster gồm **ba shard**. Mỗi shard có một primary instance và một replica instance; client phải biết cách kết nối/định tuyến trong Cluster.

```mermaid
flowchart TB
    C["Ứng dụng Java<br/>Redis Cluster-aware client"]
    C --> P1
    C --> P2
    C --> P3
    subgraph A["Shard A · một nhóm hash slot"]
        P1["Primary A<br/>Redis instance"] -->|"replication"| R1["Replica A<br/>Redis instance"]
    end
    subgraph B["Shard B · một nhóm hash slot"]
        P2["Primary B<br/>Redis instance"] -->|"replication"| R2["Replica B<br/>Redis instance"]
    end
    subgraph D["Shard C · một nhóm hash slot"]
        P3["Primary C<br/>Redis instance"] -->|"replication"| R3["Replica C<br/>Redis instance"]
    end
```

Giải nghĩa sơ đồ:

- **6 instance:** 3 instance đóng vai trò primary và 3 instance làm replica.
- **3 shard:** 3 phần keyspace logic của toàn Cluster, mỗi phần do một primary phụ trách.
- **3 replica:** mỗi replica sao chép dữ liệu của primary tương ứng; không phải 3 shard bổ sung.
- **1 ứng dụng client:** ứng dụng có thể duy trì nhiều kết nối đến các instance.
- **Keyspace:** các khóa của ứng dụng nằm phân tán giữa 3 primary theo hash slot; tính theo khóa logic, bản sao trên replica không được xem là khóa mới của ứng dụng.

Trong Redis Cluster, nên phân biệt hai cách dùng từ “keyspace”:

- **Ở mức node/instance**, các lệnh thống kê keyspace cho biết phần khóa của node đang được hỏi.
- **Ở mức ứng dụng/Cluster**, ta thường nói đến tập hợp các khóa logic của toàn hệ thống, được phân phối qua nhiều primary.

Nếu client gửi `GET cart:{user42}:items`, kết quả được lấy từ node đang phục vụ slot tương ứng. Nếu primary đó gặp lỗi và việc failover diễn ra thành công, một replica phù hợp có thể đảm nhận vai trò primary; phân công slot và điểm định tuyến của client sau đó có thể thay đổi.

> Sơ đồ thể hiện **quan hệ logic**. Việc đặt các instance lên máy/zone riêng, số replica, chính sách failover và giới hạn bộ nhớ cần được quyết định theo yêu cầu triển khai thực tế.

### 8.1. Kiểm tra Redis Cluster

Trên một node của Redis Cluster được cấu hình cho thực hành:

```bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{user42}:items'
```

- `CLUSTER INFO` cho biết trạng thái tổng quan mà node biết về Cluster, bao gồm slot và node.
- `CLUSTER NODES` hiển thị các node, vai trò, thông tin kết nối và các slot được phân bổ.
- `CLUSTER SLOTS` trả ánh xạ các dải slot tới node phục vụ; tiện cho việc hình dung shard.
- `CLUSTER KEYSLOT` tính slot cho tên khóa; lệnh này giúp kiểm tra quy ước hash tag.

Các lệnh `CLUSTER` dành cho node hoạt động ở chế độ Redis Cluster; không áp dụng trực tiếp cho một Redis standalone không bật Cluster.

## 9. Tình huống thực tế: cửa hàng trực tuyến

Giả sử ứng dụng bán hàng có các khóa:

```text
session:tokenA                -> String, TTL 15 phút
user:42                      -> Hash, hồ sơ người dùng
cart:{42}:items              -> Hash, sản phẩm trong giỏ
cart:{42}:discount           -> String, mã hoặc mức giảm
inventory:product:9          -> String, số lượng tồn
leaderboard:weekly           -> Sorted Set, điểm tích lũy
stream:orders                -> Stream, sự kiện đơn hàng
```

Liên hệ từng khái niệm:

- **Client:** dịch vụ Java dùng thư viện Redis gửi `GET`, `HSET`, `INCR`, `XADD`...
- **Instance:** một Redis server riêng lẻ quản lý bộ nhớ, kết nối và dữ liệu nó phụ trách.
- **Keyspace:** các tên khóa như `session:tokenA`, `user:42`... đang tồn tại; khóa có TTL có thể hết hạn.
- **Shard:** ở Redis Cluster, các khóa này được phân bố theo hash slot tới các primary. Các khóa `cart:{42}:items` và `cart:{42}:discount` được cố ý đặt cùng slot vì cùng tag `42`.
- **Replica:** bản sao của mỗi primary có thể phục vụ đọc hoặc được thăng cấp khi failover, song có thể chưa nhận cập nhật mới nhất.

Từ đó có hai câu hỏi thiết kế quan trọng:

**1. “Muốn mở rộng dữ liệu hàng hóa lên nhiều node thì thêm gì?”** Nếu giới hạn hiện tại là dung lượng hoặc tải ghi của một primary, **sharding** giúp phân chia dữ liệu qua nhiều primary. Thêm replica của một primary không làm tăng dung lượng khóa duy nhất mà primary có thể sở hữu.

**2. “Muốn tăng khả năng chịu lỗi khi một primary dừng thì thêm gì?”** Thiết kế **replica kết hợp cơ chế failover**. Phải kiểm tra yêu cầu mất dữ liệu chấp nhận được vì replication bất đồng bộ và persistence có ngữ nghĩa riêng.

Ví dụ, một yêu cầu “đọc ngay sau ghi” với tồn kho hoặc trạng thái thanh toán có thể cần đọc từ primary và thiết kế quy trình nhất quán ở lớp ứng dụng; không thể mặc định replica luôn phản ánh ghi mới nhất.

## 10. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Một host vật lý là một instance Redis.” | Một host có thể chạy nhiều instance; trong container cũng vậy. |
| “Một instance luôn là một shard.” | Instance có thể đứng độc lập, là primary của một shard, hoặc là replica. |
| “Keyspace là một Hash chứa toàn bộ khóa.” | Keyspace chỉ tập các khóa trong phạm vi database/node được xét; mỗi khóa có kiểu giá trị riêng. |
| “Dấu `:` tạo namespace bảo mật.” | Đó là quy ước đặt tên; không tự cấp quyền hoặc cách ly dữ liệu. |
| “`SELECT 1` là cách chia dữ liệu trong Redis Cluster.” | Redis OSS Cluster chỉ dùng database `0`; Cluster phân chia bằng hash slot. |
| “Một client luôn tương ứng đúng một kết nối.” | Một ứng dụng hoặc client library có thể quản lý nhiều kết nối và nhiều node. |
| “Replica giữ một nửa dữ liệu để tiết kiệm RAM.” | Replica sao chép phần dữ liệu của primary nó theo dõi, không phải phân vùng khác. |
| “Có replica nghĩa là mọi ghi đã an toàn và đọc luôn mới nhất.” | Replication thường bất đồng bộ; khả năng lưu bền và độ mới của dữ liệu là những vấn đề riêng. |
| “`DBSIZE` trên một node Cluster đếm toàn Cluster.” | Nó phản ánh số khóa của database/node đang được hỏi, không phải tổng tự động qua mọi primary. |
| “Hai khóa cùng primary chắc chắn dùng được mọi lệnh nhiều khóa.” | Trong Redis Cluster, nhiều lệnh nhiều khóa yêu cầu chúng cùng **hash slot**, không chỉ cùng primary. |

## 11. Tự kiểm tra

**Câu 1.** Hai Redis instance cùng chạy trên một máy vật lý, lần lượt nghe cổng `6379` và `6380`. Đây là một hay hai instance?

**Trả lời:** Hai instance. Máy vật lý là tài nguyên lưu trú, không phải đơn vị định nghĩa instance.

**Câu 2.** Redis standalone có `user:42` ở database `0`. Một client chọn database `1` và `GET user:42` trả `nil`. Có chắc dữ liệu ở database `0` đã bị xóa?

**Trả lời:** Không. Database logic `1` có keyspace riêng. Thay đổi `SELECT` ở một kết nối không làm chuyển toàn bộ các kết nối khác.

**Câu 3.** Một Cluster có ba primary, mỗi primary có hai replica. Tổng cộng có mấy instance, bao nhiêu shard?

**Trả lời:** **9 instance** (3 primary + 6 replica), **3 shard**. Sáu replica là sáu bản sao trong ba shard chứ không tạo thêm sáu phần khóa duy nhất.

**Câu 4.** Ghi `SET x 5` thành công ở primary, rồi đọc `GET x` từ replica thấy `4`. Thuật ngữ nào giải thích hiện tượng?

**Trả lời:** **Replica lag** do replication bất đồng bộ; cần xét cách client chọn nơi đọc và yêu cầu nhất quán.

**Câu 5.** Hai khóa `order:{42}:last` và `cart:{42}:items` nằm cùng slot. Điều này cho biết chắc chắn điều gì?

**Trả lời:** Chúng được băm bằng cùng hash tag `42` nên cùng **hash slot**. Chúng có thể nằm trên cùng primary quản lý slot đó, kể cả khi slot được chuyển sang primary khác. Cùng slot chỉ đáp ứng một điều kiện về vị trí khóa, chưa đảm bảo mọi thao tác nghiệp vụ đều đúng hoặc nguyên tử.

## 12. Ghi nhớ để học các phần Redis tiếp theo

Khi đọc kiến trúc hoặc log Redis, hãy hỏi lần lượt:

1. **Instance nào** đang xử lý lệnh và nó có vai trò gì?
2. **Khóa nào** trong keyspace/database đang được thao tác, có kiểu và TTL gì?
3. **Client nào, qua kết nối nào** đang đọc hay ghi?
4. Nếu dùng Cluster, khóa thuộc **hash slot và shard nào**?
5. Nếu có replication, **replica nào** đang theo dõi primary, và độ trễ đồng bộ có ảnh hưởng kết quả đọc/khả năng khôi phục không?

Năm câu hỏi này giúp xác định vấn đề thuộc về thiết kế khóa và kiểu dữ liệu, kết nối client, phân phối tải hay sao chép dữ liệu. Chúng cũng là nền để học các cơ chế cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng Redis ở các bài tiếp theo.

