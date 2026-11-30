# String, Hash, List, Set và Sorted Set theo loại thao tác cần thực hiện

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Lựa chọn **Redis String, Hash, List, Set hoặc Sorted Set** dựa trên mẫu đọc/ghi, thứ tự, tính duy nhất và phạm vi cập nhật thay vì chỉ nhìn hình dạng JSON.
- Sử dụng các lệnh Redis quan trọng, hiểu kết quả trả về, độ phức tạp tương đối và những giới hạn khi dữ liệu lớn.
- Phân biệt **lấy một key**, **lấy một field**, **kiểm tra membership**, **lấy theo vị trí List**, **lấy theo score/rank** và **tìm kiếm theo thuộc tính bất kỳ**.
- Thiết kế key namespace an toàn cho nhiều tenant, TTL, chiến lược invalidation và cập nhật đồng thời nhiều cấu trúc.
- Viết Java bằng **Lettuce** hoặc **Spring Data Redis** để làm việc với năm kiểu dữ liệu; kiểm soát lỗi kết nối, timeout và lệnh không idempotent.
- Đánh giá lựa chọn khi dùng Redis làm cache, bộ đếm, bảng chỉ mục đọc, hàng đợi hoặc nguồn lưu trữ, đồng thời nhận biết giới hạn persistence và replication.
- Xây dựng bài kiểm thử về thứ tự, trùng lặp, expiration, retry, concurrency và dữ liệu lệch giữa các cấu trúc.

## 1. Chọn cấu trúc dữ liệu từ thao tác nghiệp vụ

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** nghiên cứu cách ứng dụng Java truy cập dữ liệu NoSQL: document với MongoDB, key-value với Redis, wide-column với Cassandra và graph với Neo4j. Trong chương **Redis lưu trữ**, câu hỏi quan trọng là:

> Ứng dụng muốn **làm gì với dữ liệu**, và Redis có thao tác trực tiếp nào hỗ trợ nhu cầu đó?

Ví dụ hệ thống theo dõi thiết bị trong một nhà máy:

- Đếm tổng số lần thiết bị gửi heartbeat.
- Lưu cấu hình hiện tại của thiết bị và chỉ sửa field `status`.
- Xử lý tuần tự một danh sách tác vụ cần thực hiện.
- Biết thiết bị nào thuộc nhóm `critical`, không có ID trùng.
- Liệt kê 20 thiết bị gửi heartbeat gần đây nhất.

Không nên lưu tất cả thành một chuỗi JSON lớn rồi dùng `GET` toàn bộ, sửa trong Java và `SET` lại cho mọi thao tác. Làm vậy vừa tăng dữ liệu truyền qua mạng, vừa dễ mất cập nhật khi nhiều request cùng đọc một phiên bản cũ.

### 1.1. Ma trận chọn nhanh

| Loại Redis | Mẫu thao tác nổi bật | Lệnh tiêu biểu | Điểm không phù hợp |
| --- | --- | --- | --- |
| **String** | Lấy/ghi cả giá trị, cache payload, bộ đếm nguyên tử, claim một key | `GET`, `SET`, `INCRBY`, `MGET` | Sửa một field bên trong JSON string không trực tiếp |
| **Hash** | Đọc/sửa nhiều field được đặt tên trong một object | `HGET`, `HSET`, `HMGET`, `HINCRBY`, `HDEL` | Tự tìm tất cả object có `status=ACTIVE` |
| **List** | Thêm/lấy theo hai đầu, FIFO/LIFO, buffer giữ thứ tự | `LPUSH`, `RPUSH`, `LPOP`, `BRPOP`, `LRANGE` | Membership duy nhất, tìm phần tử bất kỳ, hàng đợi cần ACK bền vững |
| **Set** | Tập phần tử không trùng, kiểm tra thuộc tập, giao/hợp/hiệu | `SADD`, `SISMEMBER`, `SREM`, `SINTER` | Thứ tự ổn định, xếp hạng, lấy mới nhất |
| **Sorted Set (ZSet)** | Xếp hạng, top N, sắp theo thời gian/score, lấy theo khoảng điểm | `ZADD`, `ZRANGE`, `ZREVRANGE`, `ZSCORE`, `ZREM` | Tìm tùy ý theo nhiều thuộc tính; score có giới hạn số thực |

~~~text
Cần một giá trị hoặc bộ đếm?                  -> String
Cần sửa từng field của một thực thể?          -> Hash
Cần thêm/lấy ở đầu hoặc cuối theo thứ tự?     -> List
Cần tập ID không trùng và phép toán tập hợp?  -> Set
Cần tập ID có thứ tự bởi score/time?          -> Sorted Set
Cần truy vấn tự do trên nhiều field?          -> Cân nhắc Search/query engine
Cần message queue có consumer group/ACK?     -> Cân nhắc Redis Streams
~~~

**Lưu ý:** hai dòng cuối nhắc đến lựa chọn khác khi yêu cầu vượt quá năm kiểu cơ bản, không nói Search hay Streams là một trong năm kiểu của bài.

### 1.2. Redis là kho key → value có kiểu

Mỗi key Redis có một kiểu giá trị tại thời điểm hiện tại. Một key đang chứa Hash không thể được đọc bằng `GET` như String:

~~~redis
HSET device:factory-a:pump-07 status ACTIVE
GET device:factory-a:pump-07
~~~

Lệnh thứ hai sẽ bị từ chối với lỗi kiểu dữ liệu như `WRONGTYPE`. Để biết kiểu tại nơi đọc:

~~~redis
TYPE device:factory-a:pump-07
~~~

**Key namespace là một phần của schema.** Một convention rõ ràng như `device:<tenant>:<id>` hay `device-status:<tenant>:<id>` giảm nhầm lẫn giữa key chứa Hash và String. Không đổi một key đang dùng từ String sang Hash mà chưa có kế hoạch migration và phối hợp client.

### 1.3. Không nên nhầm Redis core với query database

Redis hỗ trợ thao tác trực tiếp theo **key**, field trong Hash, thành viên Set và score của Sorted Set. Redis core **không tự tạo secondary index trên mọi thuộc tính** bên trong String JSON hoặc Hash.

Ví dụ, lưu một triệu hash `device:*` không làm truy vấn “mọi thiết bị `ACTIVE` ở site-2, sort theo heartbeat” tự xuất hiện. Cần:

1. Duy trì **Set/Sorted Set phụ** theo mẫu đọc đó.
2. Dùng tính năng Redis Search/Query Engine phù hợp, nếu triển khai có hỗ trợ.
3. Hoặc đọc từ database nguồn/read model khác với chỉ mục thích hợp.

Tuyệt đối không dùng `KEYS device:*` như một cách triển khai endpoint phải hoạt động ổn định trên dữ liệu lớn.

## 2. String: một giá trị, payload nguyên khối và bộ đếm

### 2.1. Lưu và đọc một giá trị đơn

~~~redis
SET device:factory-a:pump-07:last-status ACTIVE
GET device:factory-a:pump-07:last-status
~~~

String hỗ trợ giá trị nhị phân, không bắt buộc là văn bản UTF-8. Client Java thường cấu hình codec/serializer để đọc thành `String`, bytes, JSON hoặc kiểu khác.

Một cache payload:

~~~redis
SET order:shop-a:o-117:summary "{\"status\":\"PAID\",\"version\":8}" EX 300
GET order:shop-a:o-117:summary
TTL order:shop-a:o-117:summary
~~~

`EX 300` đặt TTL 300 giây tính từ lúc `SET`. Sau thời hạn, `GET` có thể trả nil. Nhưng **nil của cache không chứng minh nguồn MongoDB/Cassandra/Neo4j không có thực thể đó**.

### 2.2. `SET` thường thay cả giá trị và có thể làm mất TTL cũ

~~~redis
SET session:shop-a:s-17 "payload-v1" EX 600
SET session:shop-a:s-17 "payload-v2"
TTL session:shop-a:s-17
~~~

Theo semantics `SET` thông thường, lệnh thứ hai **xóa thời gian hết hạn cũ** nếu không gắn tùy chọn TTL hoặc `KEEPTTL` được hỗ trợ. Điều này có thể biến một session 10 phút thành key tồn tại vô thời hạn.

Nếu muốn giữ TTL của key hiện tại:

~~~redis
SET session:shop-a:s-17 "payload-v3" KEEPTTL
~~~

Nếu muốn gia hạn TTL theo mỗi lần ghi, đặt `EX`/`PX` tường minh. **Chọn một chính sách duy nhất**: TTL cố định tính từ lúc tạo hay TTL trượt theo truy cập/cập nhật, và test chính sách đó.

### 2.3. Lệnh nguyên tử cho bộ đếm

Phản ví dụ read–modify–write:

~~~text
A: GET heartbeat-count = 100
B: GET heartbeat-count = 100
A: SET heartbeat-count = 101
B: SET heartbeat-count = 101

Kỳ vọng 102, thực tế 101.
~~~

Thay bằng:

~~~redis
SET heartbeat:factory-a:pump-07:count 100
INCR heartbeat:factory-a:pump-07:count
INCRBY heartbeat:factory-a:pump-07:count 10
DECRBY heartbeat:factory-a:pump-07:count 2
~~~

`INCR`, `INCRBY`, `DECRBY` thực hiện cập nhật nguyên tử ở phía Redis trên giá trị hiện tại, tránh mất cập nhật kiểu hai client cùng tính từ 100. Giá trị phải là số nguyên biểu diễn hợp lệ trong phạm vi Redis hỗ trợ.

**Giới hạn:** nếu kết quả `INCRBY` đã được Redis áp dụng nhưng phản hồi tới Java bị mất, retry cùng một operation có thể cộng **lần hai**. Atomicity của một lệnh không đồng nghĩa idempotency của yêu cầu.

### 2.4. Ghi có điều kiện theo sự tồn tại của key

~~~redis
SET lock:factory-a:pump-07 worker-17 NX PX 30000
~~~

- `NX`: chỉ đặt giá trị nếu key **chưa tồn tại**.
- `PX 30000`: TTL 30.000 mili giây.
- Kết quả thành công hay không đặt được key phải được phân biệt với lỗi kết nối.

Mẫu này có thể hỗ trợ claim/lease ngắn hạn, nhưng **không phải khóa phân tán tuyệt đối an toàn trong mọi failover**. Worker có thể bị treo quá thời hạn, khóa hết hạn rồi worker cũ chạy tiếp. Với thao tác trên hệ ngoài, cần xem token sở hữu, xóa khóa có so sánh token nguyên tử và có thể cần **fencing token** ở hệ được bảo vệ.

Không dùng riêng Redis lease với TTL ngắn làm lớp bảo vệ duy nhất cho chuyển tiền hay tồn kho chính xác.

### 2.5. `GET` và `MGET`

~~~redis
MGET device:factory-a:pump-01:last-status device:factory-a:pump-02:last-status
~~~

`MGET` hữu ích khi đã biết chính xác danh sách key. Kết quả giữ thứ tự tương ứng với các key được hỏi; key vắng mặt trả nil ở vị trí đó.

Trong **Redis Cluster**, lệnh nhiều key có quy tắc hash slot; nếu các key không cùng slot, một số lệnh như `MGET` có thể bị từ chối với `CROSSSLOT`. Không tự giả định mọi key cùng tenant được lưu trên một node, hoặc gom key toàn tenant vào một hash tag mà không xem rủi ro hot slot.

### 2.6. Khi nào không nên dùng String?

- Khi chỉ cập nhật `status` trong JSON payload rất lớn và nhiều người ghi đồng thời: `GET` → deserialize → `SET` lại toàn payload tốn công và có nguy cơ lost update. Cân nhắc Hash hoặc CAS/script có kiểm soát.
- Khi cần tìm tất cả thiết bị có field `siteId=site-2`: `GET` theo key không giải quyết câu hỏi đảo ngược này.
- Khi cần lấy top 20 theo timestamp: String không có thứ tự tập hợp; dùng Sorted Set.
- Khi phải bảo đảm một sự kiện được xử lý chính xác một lần: một bộ đếm hoặc String flag đơn giản chưa đủ.

## 3. Hash: sửa từng thuộc tính của một thực thể

### 3.1. Tạo và đọc Hash

Một key Hash:

~~~redis
HSET device:factory-a:pump-07 siteId site-2 status ACTIVE firmware 2.4.1 version 7
HGET device:factory-a:pump-07 status
HMGET device:factory-a:pump-07 status firmware version
HGETALL device:factory-a:pump-07
~~~

Hash là ánh xạ **field → value** bên trong một key. Với client string codec, mọi field và value đều được đọc như chuỗi; ứng dụng cần tự parse số nguyên, enum, thời gian và kiểm tra schema.

`HGET` một field không có trả nil. **Nil có thể vì field thiếu hoặc cả key thiếu**; nếu cần phân biệt chính xác, dùng `EXISTS`/`HEXISTS` theo hợp đồng và chú ý race giữa các lệnh rời rạc.

### 3.2. Cập nhật một field không thay cả object

~~~redis
HSET device:factory-a:pump-07 status MAINTENANCE
HSET device:factory-a:pump-07 firmware 2.4.2
HDEL device:factory-a:pump-07 firmware
~~~

`HSET` chỉ sửa field được chỉ định, không ghi lại toàn Hash. `HDEL` xóa một field; nó **không** xóa toàn thiết bị trừ khi key không còn field nào.

Tình huống hai request độc lập đổi `firmware` và `siteId` có thể tránh mất field của nhau so với việc cùng ghi đè một String JSON. Nhưng nếu hai request cùng đổi `status`, `HSET` đơn lẻ vẫn là “ghi sau thắng” và có thể phá state machine.

### 3.3. Field kiểu số và toán tử nguyên tử

~~~redis
HSET device:factory-a:pump-07 heartbeatCount 100
HINCRBY device:factory-a:pump-07 heartbeatCount 1
HINCRBY device:factory-a:pump-07 heartbeatCount 5
~~~

`HINCRBY` cập nhật một field số nguyên trong Hash theo thao tác nguyên tử. Nếu field chưa có, Redis có thể bắt đầu từ 0 theo semantics lệnh. Nếu field đang chứa chữ không thể parse thành số nguyên hợp lệ, lệnh trả lỗi; **đừng bắt lỗi rồi tự gán 0** vì sẽ làm mất dữ liệu bất thường.

`HINCRBYFLOAT` có thể phục vụ một số phép đo, nhưng tính toán tiền/vốn có yêu cầu chính xác nên dùng integer minor units hoặc mô hình dữ liệu số phù hợp, không coi số thực nhị phân là kế toán chính xác tuyệt đối.

### 3.4. Hash không tự tạo secondary index theo field

Tạo một triệu key:

~~~text
device:factory-a:pump-001 -> Hash(status=ACTIVE,...)
device:factory-a:pump-002 -> Hash(status=MAINTENANCE,...)
...
~~~

không cho phép Redis core tự thực hiện một truy vấn như:

~~~sql
SELECT * FROM devices WHERE status = 'ACTIVE';
~~~

Một phương án là duy trì **Set phụ**:

~~~redis
SADD devices:factory-a:status:ACTIVE pump-001
SADD devices:factory-a:status:MAINTENANCE pump-002
~~~

Khi đổi trạng thái, phải **cập nhật cả Hash nguồn lẫn index Set** theo một chính sách nhất quán. Phần sau sẽ trình bày cách dùng transaction/script và xử lý dữ liệu lệch.

### 3.5. Hash và TTL

`EXPIRE` áp dụng cho **toàn key Hash**, không tự tạo TTL độc lập cho từng field trong thiết kế truyền thống:

~~~redis
EXPIRE device:factory-a:pump-07 3600
TTL device:factory-a:pump-07
~~~

Các phiên bản Redis mới có các lệnh expiration ở mức field Hash; **khả năng hỗ trợ và semantics tùy phiên bản**. Không mặc định tính năng field TTL có trên mọi Redis deployment. Khi muốn mỗi field hết hạn ở thời điểm khác nhau mà hệ chưa hỗ trợ field TTL, có thể dùng key riêng, metadata expiry hoặc job cleanup có kiểm soát.

`HSET` trên một key đang tồn tại thường **không reset TTL của key**. Nhưng khi key vừa được tạo bằng `HSET`, nó không tự có TTL; nếu ứng dụng gọi `HSET` rồi `EXPIRE` rời rạc và tiến trình dừng giữa chừng, key có thể tồn tại ngoài ý muốn. Với invariant TTL bắt buộc, nên dùng transaction/script trong phạm vi được hỗ trợ và kiểm thử lỗi giữa các bước.

### 3.6. Chi phí của `HGETALL`

`HGETALL` trả **toàn bộ field** trong Hash. Với Hash rất lớn hoặc hàng nghìn thuộc tính, network payload và thời gian chuyển đổi tăng theo số field.

Nếu chỉ cần `status` và `version`, dùng `HMGET` hoặc hai `HGET` theo nhu cầu. Với Hash chứa nhiều field cần duyệt dần, `HSCAN` hỗ trợ truy cập theo cursor, nhưng không tạo snapshot cố định và có thể trả trùng khi dữ liệu thay đổi.

Hash thường phù hợp **thực thể có số lượng field hữu hạn, rõ schema**; không nên biến một Hash thành collection nhiều triệu field mà không đánh giá big-key và hot-key.

## 4. List: thêm/lấy ở hai đầu và thứ tự xử lý

### 4.1. List giữ thứ tự, cho phép phần tử trùng

Redis List là một chuỗi có thứ tự. Phần tử có thể trùng nhau:

~~~redis
RPUSH device:factory-a:pump-07:events STARTED HEARTBEAT HEARTBEAT STOPPED
LRANGE device:factory-a:pump-07:events 0 -1
LLEN device:factory-a:pump-07:events
~~~

`RPUSH` thêm vào **bên phải**; `LPUSH` thêm vào **bên trái**. `LRANGE key 0 -1` đọc toàn bộ List (chỉ phù hợp khi kích thước có giới hạn).

Không dùng List chỉ để “lưu nhiều ID” nếu yêu cầu chính là membership duy nhất hoặc giao hai tập ID; Set thường thích hợp hơn.

### 4.2. FIFO có hai cách dùng đối xứng

Nếu producer thêm bên trái, consumer lấy bên phải:

~~~redis
LPUSH jobs:factory-a job-001
LPUSH jobs:factory-a job-002
RPOP jobs:factory-a
RPOP jobs:factory-a
~~~

Thứ tự lấy là `job-001`, rồi `job-002` (**FIFO**), nếu không có can thiệp khác.

Cách đối xứng:

~~~redis
RPUSH jobs:factory-a job-003 job-004
LPOP jobs:factory-a
~~~

`RPUSH` + `LPOP` cũng là FIFO. Nếu producer và consumer dùng nhầm cùng đầu (`LPUSH` + `LPOP`), hành vi chuyển thành **LIFO/stack**.

### 4.3. Chờ công việc bằng lệnh blocking

~~~redis
BLPOP jobs:factory-a 5
~~~

Redis có thể chờ tối đa 5 giây để có phần tử ở đầu trái; nếu không có phần tử, kết quả timeout theo semantics của lệnh. Giá trị timeout là **giây**, và `0` có nghĩa chờ vô thời hạn ở nhiều lệnh blocking truyền thống.

Lệnh blocking cần connection và timeout riêng trong ứng dụng. Không để một thread Java chờ vô hạn trên connection chia sẻ với các lệnh khác; phân biệt **queue timeout (không có job)** với **lỗi kết nối Redis**.

### 4.4. `LPOP`/`RPOP` không có cơ chế ACK sau xử lý

Một lần `LPOP` lấy phần tử ra khỏi List. Nếu worker bị crash **sau khi pop nhưng trước khi xử lý job**, job có thể bị mất khỏi queue:

~~~text
Queue chứa job-007
Worker LPOP -> nhận job-007, job bị loại khỏi List
Worker crash
Không còn dấu vết job-007 trong queue
~~~

Nếu yêu cầu chỉ là một buffer có thể chấp nhận mất một số thông báo, List đơn giản có thể đủ. Nếu cần **at-least-once delivery, ACK, retry, consumer groups và pending entries**, Redis **Streams** thường là lựa chọn phù hợp hơn List thô.

### 4.5. Processing List với `BLMOVE`: cải thiện nhưng chưa thành message broker đầy đủ

Một mô hình nâng cao dùng lệnh chuyển phần tử **nguyên tử** từ List chờ sang List đang xử lý:

~~~redis
BLMOVE jobs:{factory-a}:ready jobs:{factory-a}:processing LEFT RIGHT 5
~~~

Ý nghĩa: khi có phần tử, Redis lấy từ đầu trái List `ready` và thêm vào cuối List `processing` trong một thao tác. Sau khi xử lý thành công, ứng dụng có thể xóa job ID khỏi processing List:

~~~redis
LREM jobs:{factory-a}:processing 1 job-007
~~~

Nhưng thiết kế này còn thiếu nhiều thứ phải tự làm: lease, timeout job, worker ownership, retry, dead-letter, xử lý payload trùng, thu hồi job đã claim và idempotency của side effect. `LREM` theo giá trị cũng có thể xóa nhầm nếu không bảo đảm mỗi job ID là duy nhất.

Trong Redis Cluster, hai key của `BLMOVE` phải đáp ứng quy tắc hash slot; hash tag `{factory-a}` trong ví dụ giúp chúng có cùng slot, nhưng có nguy cơ tập trung toàn tenant vào một slot nóng.

### 4.6. List làm lịch sử giới hạn

~~~redis
RPUSH device:factory-a:pump-07:recent-events e101 e102 e103
LTRIM device:factory-a:pump-07:recent-events -100 -1
LRANGE device:factory-a:pump-07:recent-events -10 -1
~~~

`LTRIM -100 -1` giữ 100 phần tử **cuối List** ở thời điểm thực thi; phù hợp buffer lịch sử gần đây nếu doanh nghiệp chấp nhận giới hạn và mất dữ liệu cũ.

Khi cần giữ chính xác đồng thời hai thao tác `RPUSH` + `LTRIM` trước những client khác, cân nhắc `MULTI/EXEC` hoặc Lua phù hợp. **List không phải event log bền vững thay thế Kafka hoặc database nguồn** chỉ vì nó có thể lưu chuỗi sự kiện.

## 5. Set: membership không trùng và phép toán tập hợp

### 5.1. Duy trì tập ID duy nhất

~~~redis
SADD devices:factory-a:critical pump-07 pump-11 pump-07
SISMEMBER devices:factory-a:critical pump-07
SCARD devices:factory-a:critical
SREM devices:factory-a:critical pump-11
~~~

Set không chứa các **member trùng nhau trong cùng một key**. `SADD` trả số member **mới thực sự được thêm**, không phải tổng số argument. `SISMEMBER` dùng để kiểm tra một member đang thuộc tập hay không.

Không nên làm:

~~~text
SMEMBERS -> tải cả Set về Java -> contains(id)
~~~

chỉ để kiểm tra một ID. Hãy dùng `SISMEMBER` trực tiếp để tránh truyền toàn bộ tập qua mạng.

### 5.2. Tập hợp hỗ trợ đường đọc giao, hợp và hiệu

~~~redis
SADD devices:factory-a:critical pump-07 pump-11 pump-15
SADD devices:factory-a:site-2 pump-02 pump-07 pump-15

SINTER devices:factory-a:critical devices:factory-a:site-2
SUNION devices:factory-a:critical devices:factory-a:site-2
SDIFF devices:factory-a:critical devices:factory-a:site-2
~~~

- **Giao (`SINTER`)**: thiết bị vừa critical vừa thuộc site-2.
- **Hợp (`SUNION`)**: thiết bị thuộc ít nhất một trong hai tập.
- **Hiệu (`SDIFF`)**: thiết bị critical nhưng không thuộc site-2.

Các phép toán tập hợp có chi phí phụ thuộc kích thước Set và số member được xử lý. Nếu các tập rất lớn, không được giả định `SINTER` nhiều Set miễn phí. Khi chỉ cần **số lượng** trong một số mẫu truy vấn, xem có thể dùng lệnh đếm phù hợp hoặc read model được cập nhật riêng hay không.

### 5.3. Set không bảo đảm thứ tự

~~~redis
SMEMBERS devices:factory-a:critical
~~~

Thứ tự member trả về **không phải một thứ tự nghiệp vụ ổn định**. Không lấy phần tử đầu tiên của `SMEMBERS` làm “thiết bị quan trọng nhất” hoặc “mới nhất”.

Nếu ứng dụng cần “critical devices sorted by lastSeen”, Set chỉ phù hợp **lọc membership**; cần thêm Sorted Set, hoặc mô hình truy vấn chuyên biệt.

### 5.4. `SSCAN` thay cho lấy toàn bộ Set lớn

~~~redis
SSCAN devices:factory-a:critical 0 COUNT 100
~~~

`SSCAN` trả **cursor mới** và một nhóm member; ứng dụng tiếp tục cho tới khi cursor trở về `0`. Tham số `COUNT` chỉ là **gợi ý khối lượng** chứ không phải giới hạn chắc chắn số member của mỗi lượt.

Các lệnh `SCAN`-family không cung cấp snapshot ổn định khi tập đang thay đổi; một phần tử có thể được trả lặp hoặc bị ảnh hưởng bởi thêm/xóa trong quá trình duyệt. Nếu cần một lần xuất báo cáo exactly-once trên tập bất biến, phải có chiến lược snapshot/đánh dấu phiên bản hoặc nguồn dữ liệu khác.

### 5.5. Membership không phải uniqueness toàn nghiệp vụ

`SADD users:email:registered normalized@example.com` chỉ bảo đảm một member không trùng **trong Set đó**. Nó không tự bảo vệ bất biến “mỗi email chỉ có một user document” nếu còn bước ghi MongoDB và hai request cạnh tranh, hoặc nếu Set bị evict.

Với business key cần duy nhất bền vững, nên dùng **unique constraint/index tại nguồn có thẩm quyền**; Redis Set có thể là projection tăng tốc, không phải lớp bảo vệ duy nhất.

## 6. Sorted Set: score, thứ hạng và cửa sổ thời gian

### 6.1. Mỗi member có một score

Sorted Set chứa member **duy nhất trong một key** và một score số thực cho mỗi member. Thứ tự chủ yếu theo score:

~~~redis
ZADD devices:factory-a:last-seen 1795939200000 pump-07
ZADD devices:factory-a:last-seen 1795939260000 pump-11
ZADD devices:factory-a:last-seen 1795939320000 pump-15

ZREVRANGE devices:factory-a:last-seen 0 1 WITHSCORES
ZSCORE devices:factory-a:last-seen pump-07
ZCARD devices:factory-a:last-seen
~~~

Trong ví dụ score biểu diễn **Unix epoch milliseconds** và số chỉ có tính minh họa. `ZREVRANGE 0 1` lấy hai member có score cao nhất trước.

Nếu đưa lại cùng member với score mới:

~~~redis
ZADD devices:factory-a:last-seen 1795939500000 pump-07
~~~

thì **score được cập nhật**, không sinh hai member `pump-07`. Điều này phù hợp với “last seen” hoặc bảng xếp hạng điểm hiện tại.

### 6.2. Score không nhất thiết là timestamp

Các ứng dụng khác:

| Cần gì? | Member | Score |
| --- | --- | --- |
| Xếp hạng điểm game | `playerId` | Tổng điểm |
| Thiết bị vừa heartbeat | `deviceId` | Thời điểm heartbeat |
| Các job tới hạn xử lý | `jobId` | `dueAt` |
| Top sản phẩm bán chạy | `productId` | Điểm xếp hạng/tổng số bán |
| Ưu tiên cảnh báo | `alertId` | Điểm ưu tiên có quy tắc rõ |

Chọn score dựa trên **thứ tự truy vấn**, không chỉ chọn đại một số có sẵn. Nếu thứ tự thực sự phụ thuộc ba tiêu chí khác nhau, một score duy nhất có thể không mô tả đầy đủ; cần thiết kế tie-breaker hoặc mô hình khác.

### 6.3. Lấy theo rank và theo khoảng score

Theo rank giảm dần:

~~~redis
ZREVRANGE devices:factory-a:last-seen 0 19 WITHSCORES
~~~

Theo score/time range, với cú pháp Redis phù hợp:

~~~redis
ZRANGE devices:factory-a:last-seen 1795939200000 1795939800000 BYSCORE WITHSCORES
~~~

Theo score giảm dần và giới hạn 20 phần tử, ở các phiên bản hỗ trợ cú pháp này:

~~~redis
ZRANGE devices:factory-a:last-seen +inf -inf BYSCORE REV LIMIT 0 20 WITHSCORES
~~~

`ZRANGE ... BYSCORE` khác `ZRANGE key start stop` theo rank. Với score range cần kiểm tra inclusive/exclusive bounds và cú pháp phiên bản. Redis mới cung cấp cú pháp `ZRANGE` linh hoạt; các lệnh cũ như `ZRANGEBYSCORE`/`ZREVRANGEBYSCORE` vẫn thường gặp trong code legacy.

### 6.4. Increment score và thao tác xóa

~~~redis
ZINCRBY leaderboard:shop-a:orders 5 salesperson-17
ZRANK leaderboard:shop-a:orders salesperson-17
ZREVRANK leaderboard:shop-a:orders salesperson-17
ZREM leaderboard:shop-a:orders salesperson-17
~~~

`ZINCRBY` tăng score trong một lệnh Redis. **Không tự idempotent khi retry**: nếu lần tăng trước đã được áp dụng nhưng response bị mất, gửi lại có thể tăng thêm lần nữa.

`ZRANK` xếp theo score tăng, `ZREVRANK` xếp giảm; rank là chỉ số **zero-based**. Kết quả rank có thể thay đổi khi thành viên khác đổi score hoặc khi tập được thêm/xóa.

### 6.5. Bẫy score trùng và độ chính xác số thực

Sorted Set score dùng số thực dấu phẩy động **double precision**. Các số nguyên có thể biểu diễn chính xác trong một khoảng hữu hạn (thông dụng là tới độ lớn \(2^{53}\)); Unix milliseconds hiện nay còn nằm trong khoảng này, nhưng nanoseconds có thể vượt phạm vi số nguyên chính xác.

Khi nhiều member có cùng score, Redis dùng **thứ tự từ điển của member** để phân định theo semantics ZSet. Với chiều đảo ngược, thứ tự tie-break cũng đảo theo.

Vì thế:

- `ZREVRANGE` không tự sắp các event cùng timestamp theo `id ASC` như một API MongoDB có thể yêu cầu.
- Nếu API hứa thứ tự cố định theo `(time DESC, id ASC)`, phải thiết kế tiêu chí thứ tự tương thích hoặc lưu index khác.
- Không dùng rank offset `ZREVRANGE 20000 20019` như một **keyset snapshot**: rank của member có thể dịch khi có cập nhật.
- Không ghép nhiều số lớn vào một score double mà chưa tính giới hạn độ chính xác và va chạm.

Keyset pagination trên Sorted Set khi có **score trùng** cần thiết kế chi tiết cách giữ `(score, member)` và xử lý hai chiều; không chỉ thêm điều kiện `score < lastScore` vì sẽ bỏ những member còn lại có cùng score.

### 6.6. Sorted Set làm hàng đợi tới hạn?

Một ZSet có thể chứa `dueAt` theo score; worker tìm các job đến hạn:

~~~redis
ZRANGE jobs:factory-a:due -inf 1795939800000 BYSCORE LIMIT 0 20
~~~

Nhưng `ZRANGE` chỉ **đọc**, không claim job. Hai worker có thể cùng đọc một job và xử lý hai lần. Muốn claim an toàn phải dùng lệnh hoặc script kết hợp kiểm tra due time, loại/di chuyển member atomically; thêm lease, idempotency và retry. Các lệnh pop như `ZPOPMIN` là nguyên tử, nhưng nếu pop trước rồi worker chết, vẫn có nguy cơ mất job.

Nếu bài toán là message delivery đáng tin cậy, nên đánh giá **Redis Streams hoặc message broker** thay vì biến ZSet đơn lẻ thành một hệ ACK phức tạp.

## 7. Độ phức tạp thao tác và big-key

| Thao tác | Độ phức tạp tham khảo | Điều dễ tốn kém trên thực tế |
| --- | --- | --- |
| String `GET`/`SET` | Thường O(1) theo số key; xử lý payload phụ thuộc độ dài | Giá trị lớn gây network/serialization/memory cost |
| String `INCRBY` | O(1) | Hot key có tần suất cập nhật rất cao |
| Hash `HGET`/`HSET` một field | Trung bình O(1) | Hash quá nhiều field, kích thước value |
| Hash `HGETALL` | O(N) theo số field | Tải toàn bộ Hash rất lớn |
| List `LPUSH`/`RPUSH`/`LPOP`/`RPOP` | Thường O(1) mỗi phần tử | Lệnh xử lý nhiều phần tử; list dài |
| List `LRANGE` | O(S+M) với điểm bắt đầu và số phần tử được trả | Đọc/sao chép phần lớn List |
| List `LINDEX` | O(N) tùy khoảng cách đến đầu/cuối | Truy cập ngẫu nhiên sâu |
| Set `SADD`/`SISMEMBER`/`SREM` | Trung bình O(1) mỗi member | Nhiều member, hash rehash và memory |
| Set `SMEMBERS` | O(N) | Full-set response gây tải đột biến |
| Set `SINTER` | Phụ thuộc số member/Set | Nhiều tập lớn và output lớn |
| ZSet `ZADD`, `ZREM` | Thường O(log N) mỗi member | Update score liên tục và big ZSet |
| ZSet `ZRANGE` | Thường O(log N + M) cho một khoảng | Trả nhiều member hoặc rank rất sâu |

`N` là kích thước cấu trúc tương ứng, `M` là số phần tử trả/được xử lý, `S` là chi phí tìm vùng bắt đầu trong một số thao tác List. Các ký hiệu là **mô hình tư duy**, không thay thế tài liệu lệnh ở phiên bản Redis đang triển khai hoặc phép đo dưới tải.

### 7.1. Một key lớn nguy hiểm hơn vẻ ngoài

Một Hash 10 triệu field, Set 5 triệu member hoặc List vô hạn đều có thể khiến một lệnh `HGETALL`, `SMEMBERS`, `LRANGE 0 -1` trở nên rất nặng. Dù thao tác đơn lẻ khác có O(1), một **hot key** cũng có thể tập trung tải vào một Redis shard.

Theo dõi kích thước và chi phí:

~~~redis
TYPE devices:factory-a:critical
SCARD devices:factory-a:critical
MEMORY USAGE devices:factory-a:critical
SLOWLOG GET 10
~~~

`MEMORY USAGE` là công cụ chẩn đoán; không nên gọi cho mọi request API. `SLOWLOG` đo thời gian thực thi lệnh tại Redis theo cơ chế của nó, **không bao gồm toàn bộ chi phí mạng tới client**.

### 7.2. `SCAN` không phải query engine

~~~redis
SCAN 0 MATCH device:factory-a:* COUNT 100
~~~

`SCAN` thích hợp cho một số tác vụ vận hành/batch có kiểm soát, không phải index cho câu hỏi “mọi thiết bị ACTIVE”. Nó không bảo đảm snapshot khi key thay đổi; có thể trả trùng và `COUNT` không phải hard limit. Tránh `KEYS device:*` trên Redis nhiều dữ liệu vì có thể gây ảnh hưởng tới độ trễ của cả server.

## 8. Chọn nhiều cấu trúc cho một use case

### 8.1. Một thực thể có nhiều đường truy cập

Hãy xét thiết bị `pump-07`:

| Nhu cầu | Cấu trúc đề xuất | Key minh họa |
| --- | --- | --- |
| Đọc/sửa cấu hình theo ID | **Hash** | `device:factory-a:pump-07` |
| Đếm heartbeat trong phiên | **String** hoặc field Hash | `heartbeat:factory-a:pump-07:count` |
| Các command chưa xử lý | **List** | `jobs:factory-a` |
| Thiết bị thuộc nhóm critical | **Set** | `devices:factory-a:critical` |
| Thiết bị theo heartbeat gần nhất | **Sorted Set** | `devices:factory-a:last-seen` |

Đây **không phải năm bản sao độc lập có cùng trách nhiệm**. Hash có thể là cache profile, Sorted Set là index phụ, Set là membership, List là hàng đợi ngắn và bộ đếm là telemetry. Cần quyết định nơi nào là **nguồn có thẩm quyền**, nơi nào có thể tái tạo.

### 8.2. Index phụ phải được duy trì khi dữ liệu đổi

Ví dụ thiết bị đổi `status` từ `ACTIVE` thành `MAINTENANCE`:

~~~redis
HSET device:factory-a:pump-07 status MAINTENANCE
SREM devices:factory-a:status:ACTIVE pump-07
SADD devices:factory-a:status:MAINTENANCE pump-07
~~~

Nếu ba lệnh chạy riêng và process dừng sau `HSET`, Hash và các Set có thể **lệch nhau**. Query theo Set trả kết quả sai dù Hash đã đúng.

Nếu tất cả key ở trong **cùng Redis instance/slot**, một Lua script hoặc transaction phù hợp có thể thực hiện cập nhật nhiều key mà không bị lệnh khác xen vào giữa:

~~~redis
MULTI
HSET device:{factory-a}:pump-07 status MAINTENANCE
SREM devices:{factory-a}:status:ACTIVE pump-07
SADD devices:{factory-a}:status:MAINTENANCE pump-07
EXEC
~~~

Các key trong ví dụ dùng hash tag `{factory-a}` để cùng slot trong Redis Cluster. Đây **không** phải transaction đa database hay đa slot. `MULTI/EXEC` **không có rollback đầy đủ cho lỗi runtime của lệnh Redis**, nên phải kiểm tra key type/schema, kết quả và khả năng sửa sai.

Đặc biệt, `MULTI` trên ba lệnh trên **không tự kiểm tra status cũ**. Nếu hai request đồng thời cập nhật cùng thiết bị, cả hai transaction có thể thực hiện tuần tự và làm tập index không khớp với Hash. Muốn update có điều kiện theo trạng thái/version, hãy dùng `WATCH` + retry có kiểm soát hoặc Lua CAS.

### 8.3. Lua cập nhật trạng thái có điều kiện và index phụ

Một script dùng **một version** để chặn request dùng snapshot cũ, rồi cập nhật Hash và Set tương ứng:

~~~lua
-- KEYS[1]: Hash của thiết bị.
-- KEYS[2]: Set membership theo trạng thái cũ.
-- KEYS[3]: Set membership theo trạng thái mới.
-- ARGV[1]: expectedVersion (chuỗi số nguyên).
-- ARGV[2]: expectedStatus.
-- ARGV[3]: nextStatus.
-- ARGV[4]: deviceId.

local version = redis.call('HGET', KEYS[1], 'version')
local status = redis.call('HGET', KEYS[1], 'status')

if version == false or status == false then
    return -1  -- Thiếu dữ liệu nguồn.
end

if version ~= ARGV[1] or status ~= ARGV[2] then
    return 0   -- Phiên bản hoặc trạng thái đã thay đổi.
end

-- Yêu cầu schema phải hợp lệ trước khi chạy script.
local nextVersion = redis.call('HINCRBY', KEYS[1], 'version', 1)
redis.call('HSET', KEYS[1], 'status', ARGV[3])
redis.call('SREM', KEYS[2], ARGV[4])
redis.call('SADD', KEYS[3], ARGV[4])
return nextVersion
~~~

Chạy với **ba key cùng slot** và truyền expected version/status để tránh một lần ghi dựa trên snapshot cũ. Đây là **mẫu minh họa**, chưa đủ cho một hệ hoàn chỉnh:

- Redis script chạy tuần tự theo cơ chế server, nhưng **không có rollback đầy đủ** nếu một lệnh bên trong gặp lỗi runtime. Phải bảo đảm kiểu key, version số hợp lệ và giá trị đầu vào trước khi sửa.
- Nếu trạng thái cũ và mới giống nhau, cần quy định có tăng version hay không.
- Không dùng client retry mù quáng khi mất response. Script có version condition có thể trả conflict khi retry; phải đối soát xem chính operation trước đã thành công hay chưa.
- Trong Redis Cluster, keys phải cùng hash slot; hash tag gom quá nhiều key của một tenant có thể gây **hot slot**.
- Script chỉ đảm bảo trong Redis được gọi, không đồng bộ tự động với MongoDB/Cassandra/Neo4j.

Khi Redis chỉ là read model phụ, một kiến trúc đơn giản hơn là **ghi nguồn trước**, rồi đồng bộ Hash/Set/ZSet bằng event có version và reconciliation, chấp nhận lag được công bố.

### 8.4. Dùng loại nào cho một thao tác cụ thể?

~~~mermaid
flowchart TD
    Need[Cần thao tác gì?] --> T{Một giá trị hoặc bộ đếm?}
    T -->|Có| Str[String: GET, SET, INCRBY]
    T -->|Không| F{Field riêng của một object?}
    F -->|Có| Hash[Hash: HGET, HSET, HINCRBY]
    F -->|Không| Q{Thêm/lấy theo hai đầu?}
    Q -->|Có| List[List: LPUSH, RPOP, BLPOP]
    Q -->|Không| M{Membership duy nhất?}
    M -->|Có, không cần thứ tự| Set[Set: SISMEMBER, SINTER]
    M -->|Có, cần thứ tự score| Z[Sorted Set: ZADD, ZRANGE]
    M -->|Không| Other[Xem Search, Stream hoặc kho khác]
~~~

## 9. Java Lettuce: dùng đúng lệnh cho đúng kiểu

### 9.1. Kết nối và codec

Ví dụ dùng **Lettuce** với Redis đơn hoặc endpoint Redis được quản lý, client command dạng synchronous:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;
import java.util.List;
import java.util.Map;

public final class RedisTypeDemo {
    public static void main(String[] args) {
        String redisUri = System.getenv("REDIS_URI");
        if (redisUri == null || redisUri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }
        RedisClient client = RedisClient.create(redisUri);
        try (StatefulRedisConnection<String, String> conn =
                client.connect()) {
            RedisCommands<String, String> redis = conn.sync();

            // String: đếm nguyên tử.
            long count = redis.incrby(
                    "heartbeat:factory-a:pump-07:count", 1);

            // Hash: sửa field riêng trong một object.
            String deviceKey = "device:factory-a:pump-07";
            redis.hset(deviceKey, Map.of(
                    "siteId", "site-2",
                    "status", "ACTIVE",
                    "version", "7"));
            String status = redis.hget(deviceKey, "status");

            // List: thêm job theo thứ tự hàng đợi.
            redis.rpush("jobs:factory-a", "job-001");

            // Set: membership không trùng.
            redis.sadd("devices:factory-a:critical", "pump-07");
            boolean critical = redis.sismember(
                    "devices:factory-a:critical", "pump-07");

            // Sorted Set: thời điểm heartbeat ở dạng epoch ms.
            double score = Instant.now().toEpochMilli();
            redis.zadd("devices:factory-a:last-seen",
                    score, "pump-07");
            List<ScoredValue<String>> newest =
                    redis.zrevrangeWithScores(
                        "devices:factory-a:last-seen", 0, 19);

            System.out.println(
                    "count=" + count
                    + ", status=" + status
                    + ", critical=" + critical
                    + ", newest=" + newest.size());
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ dành cho Lettuce với **String codec**. Nó giả định Redis đang chạy, tài khoản có quyền gọi các lệnh và các key có đúng type mong đợi; nếu key đã tồn tại với type khác, lệnh có thể trả `WRONGTYPE`.

**Đừng tạo `RedisClient` mới cho từng HTTP request**. Trong ứng dụng thật, quản lý Redis client/connection bằng lifecycle của dependency injection, cấu hình pooling khi thực sự cần, timeout và TLS/ACL theo topology. Lệnh blocking như `BLPOP` cần connection dành riêng để không giữ một connection dùng chung của những thao tác cần phản hồi nhanh.

### 9.2. Một interface theo nhu cầu thay vì một “RedisDAO” khổng lồ

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.Set;

record DeviceId(String value) {}
record DeviceStatus(String value) {}

interface DeviceRuntimeCache {
    Optional<DeviceStatus> getStatus(
            String tenantId, DeviceId id);
    void putStatus(
            String tenantId, DeviceId id,
            DeviceStatus status, long ttlSeconds);
}

interface DeviceMembershipIndex {
    boolean isCritical(String tenantId, DeviceId id);
    void addCritical(String tenantId, DeviceId id);
    void removeCritical(String tenantId, DeviceId id);
}

interface DeviceActivityIndex {
    void recordHeartbeat(
            String tenantId, DeviceId id,
            Instant observedAt);
    List<DeviceId> latest(String tenantId, int limit);
}
~~~

Các interface mô tả **đường truy cập nghiệp vụ**. Adapter có thể dùng String cho cache status, Set cho membership và Sorted Set cho latest activity. Application service không cần biết tên lệnh Redis trong use case.

Không để API nhận trực tiếp một Redis key tùy ý từ người dùng. Adapter phải dựng namespace từ tenant đã xác thực và ID được kiểm tra, tránh key collision, dữ liệu tenant khác hoặc thao tác ngoài phạm vi.

### 9.3. Redis client trả kết quả khác nhau theo lệnh

| Lệnh | Kết quả nên diễn giải |
| --- | --- |
| `GET` | Giá trị String hoặc null/nil khi key vắng |
| `HGET` | Giá trị field hoặc nil; chưa phân biệt key vắng và field vắng |
| `SADD` | Số member được thêm mới |
| `SISMEMBER` | Member thuộc Set hay không |
| `ZADD` | Thường trả số member mới thêm; update score không tăng số member mới |
| `ZRANGE` | Danh sách có thứ tự của member trong khoảng |
| `BLPOP` | Cặp key/value khi lấy được, hoặc timeout của lệnh blocking |
| `EXEC` khi WATCH | Transaction có thể bị hủy do watched key thay đổi |

Không map tất cả kết quả `0`, `false` hoặc `nil` thành “Redis unavailable”. Chúng có thể là **kết quả hợp lệ của thao tác**. Ngược lại, timeout/connection exception không được biến thành cache miss một cách âm thầm nếu không có chính sách fallback.

## 10. Spring Data Redis: ánh xạ năm cấu trúc sang API Java

Nếu ứng dụng sử dụng Spring, `StringRedisTemplate` cung cấp operations tương ứng:

~~~java
import java.time.Duration;
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisOperationsAdapter {
    private final StringRedisTemplate redis;

    RedisOperationsAdapter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void cacheStatus(String key, String status) {
        redis.opsForValue().set(key, status, Duration.ofMinutes(5));
    }

    void patchHashStatus(String key, String status) {
        redis.opsForHash().put(key, "status", status);
    }

    void enqueueJob(String queueKey, String jobId) {
        redis.opsForList().rightPush(queueKey, jobId);
    }

    void addTagMember(String setKey, String deviceId) {
        redis.opsForSet().add(setKey, deviceId);
    }

    void updateLastSeen(
            String sortedSetKey,
            String deviceId,
            long epochMillis) {
        redis.opsForZSet().add(
                sortedSetKey, deviceId, (double) epochMillis);
    }

    boolean isTagged(String setKey, String deviceId) {
        Boolean present = redis.opsForSet()
                .isMember(setKey, deviceId);
        return Boolean.TRUE.equals(present);
    }
}
~~~

`StringRedisTemplate` dùng serializer cho String key/value; với `RedisTemplate<K,V>` tổng quát, **serializer là một phần của schema**. Cùng một key nhưng một client ghi JSON string và client khác mong Java object serialization có thể gây lỗi hoặc dữ liệu không đọc được.

Một số Spring Data Redis operations có thể trả `null` trong ngữ cảnh pipeline/transaction; đừng tự kết luận `null` có cùng nghĩa với key vắng. Luôn kiểm tra API và mode thực thi.

### 10.1. Không tự trộn String Redis và Hash Redis cho cùng key

~~~text
opsForValue().set("device:factory-a:pump-07", json)
opsForHash().put("device:factory-a:pump-07", "status", "ACTIVE")
~~~

Đây là một xung đột **type**: key là String rồi lại bị dùng như Hash. Thiết kế key namespace nhất quán và quy định một chủ sở hữu schema cho mỗi prefix.

### 10.2. Callback transaction và pipeline không có cùng nghĩa

**Pipelining** gom nhiều lệnh để giảm round-trip; nó **không tự tạo atomicity** cho một nhóm lệnh. `MULTI/EXEC` cho phép Redis thực thi các lệnh được queue trong transaction theo semantics của nó, nhưng **không rollback toàn bộ nhóm khi một lệnh phát sinh runtime error**.

Spring Data có API transaction/pipeline riêng. Hãy kiểm tra cách bind connection và result mapping, không coi việc gọi `executePipelined` là “giao dịch”.

## 11. TTL, eviction, persistence và replication

### 11.1. TTL áp dụng theo vòng đời key

~~~redis
EXPIRE cache:shop-a:o-117 300
TTL cache:shop-a:o-117
PTTL cache:shop-a:o-117
PERSIST cache:shop-a:o-117
~~~

- `EXPIRE` gắn thời hạn còn sống cho **key**.
- `TTL` đo số giây còn lại; `PTTL` đo mili giây.
- `TTL = -2` nghĩa key không tồn tại theo lần quan sát.
- `TTL = -1` nghĩa key tồn tại nhưng không có expiration.
- `PERSIST` loại bỏ expiration, khiến key tiếp tục tồn tại cho tới khi bị xóa/evict hoặc điều kiện khác.

**TTL không phải mốc xóa vật lý chính xác từng mili giây**. Khi token bảo mật quá hạn, ứng dụng cần kiểm tra thời hạn nghiệp vụ, không chỉ dựa vào worker dọn key.

### 11.2. Eviction khác expiration

Redis có thể **evict key vì áp lực bộ nhớ** nếu cấu hình `maxmemory` và chính sách eviction cho phép. Khi key bị evict, `GET` có thể trả nil dù thời gian TTL trước đó chưa hết.

Nếu Redis làm cache, eviction là tình huống cần dự kiến. Nếu Redis là nguồn duy nhất của một nghiệp vụ quan trọng, phải xem chính sách bộ nhớ/persistence phù hợp và không cấu hình eviction gây mất dữ liệu mà hệ không chấp nhận.

Không suy ra **cache miss = entity not found**. Nguồn MongoDB hay kho authoritative khác có thể vẫn có dữ liệu.

### 11.3. AOF, RDB và replication có phạm vi khác nhau

| Cơ chế | Phục vụ | Không tự đảm bảo |
| --- | --- | --- |
| **RDB snapshots** | Khôi phục trạng thái tại những lần chụp | Mọi write sau snapshot còn nguyên sau crash |
| **AOF** | Ghi log thao tác theo chính sách persistence | Mọi replica đã đồng bộ hoặc không bao giờ mất write |
| **Replication** | Có bản sao để phục vụ đọc/failover | ACK primary đồng nghĩa mọi replica đã bắt kịp |
| **`WAIT`** | Đợi một số replica xác nhận tiến độ replication của các lệnh trước đó trên connection | Fsync bền vững trên mọi node hoặc failover tuyệt đối an toàn |
| **Backup ngoài cluster** | Khôi phục sau thảm họa theo RPO/RTO | Khôi phục tức thời không mất một record |

Ví dụ:

~~~redis
SET cache:shop-a:o-117 "PAID"
WAIT 1 1000
~~~

`WAIT 1 1000` yêu cầu chờ một replica báo đã xử lý đến offset replication liên quan, tối đa khoảng 1000 ms. Kết quả có thể thấp hơn một replica khi hết thời gian. Nó **không biến Redis thành transaction đồng thuận mạnh** và không đảm bảo các projection khác (MongoDB/Cassandra/Neo4j) đã cập nhật.

## 12. Redis Cluster, key namespace và quyền truy cập

### 12.1. Thiết kế key có chủ ý

Một convention:

~~~text
<domain>:<tenant>:<entity-id>:<purpose>

device:factory-a:pump-07:profile
heartbeat:factory-a:pump-07:count
devices:factory-a:critical
devices:factory-a:last-seen
jobs:factory-a:ready
~~~

Điều cần quyết định:

- Ký tự phân cách và escaping ID đến từ user (không để ID tạo ra key collision).
- Định danh tenant lấy từ security context, không tin giá trị user tự khai.
- Prefix giúp phân biệt **type** và **mục đích**, tránh cùng key được dùng làm Hash lẫn String.
- Có cần version schema trong key khi migration không.
- TTL và chủ sở hữu của từng prefix.
- Kích thước key, giới hạn cardinality, quyền Redis ACL.

### 12.2. Hash tag trong Redis Cluster

Một nhóm key:

~~~text
device:{factory-a}:pump-07:profile
devices:{factory-a}:critical
devices:{factory-a}:last-seen
~~~

sẽ được hash theo phần trong `{factory-a}` ở Redis Cluster, nên có thể nằm cùng slot để phục vụ một số thao tác multi-key/Lua. Nhưng mọi key của tenant lớn vào cùng slot có thể tạo nút cổ chai.

Không coi hash tag là **authorization boundary**. Redis Cluster vẫn cần TLS, ACL, cô lập role, tenant scoping ở application và vận hành phù hợp.

Đối với workload lớn, có thể cần chia theo bucket hoặc key hash tag cụ thể hơn để phân phối tải; đổi lại các thao tác atomic xuyên bucket không còn đơn giản. Đây là **đánh đổi giữa locality và khả năng mở rộng**.

### 12.3. Không dùng một key nóng làm điểm tuần tự hóa toàn hệ

Một Set `all-devices` chứa hàng triệu member và phải cập nhật từ mọi khu vực là một **hot key**. Một Sorted Set global leaderboard cũng có thể là nút cổ chai.

Hãy đo:

- Tần suất lệnh trên từng nhóm key.
- Độ trễ p95/p99 và tỉ lệ timeout.
- Memory usage và big-key distribution.
- Tải mỗi Redis shard/slot.
- Chi phí scan/range và số member trả về.
- Replication lag và độ trễ cập nhật projection.

Chỉ sau đó mới quyết định nên shard index, tách theo tenant/time bucket, hoặc chuyển sang một kho dữ liệu khác phù hợp hơn.

## 13. Xử lý lỗi, retry và nhất quán của Java

### 13.1. Phân biệt kết quả bình thường với lỗi

| Tình huống | Ngữ nghĩa |
| --- | --- |
| `GET` nil | Key vắng ở nơi đọc; với cache là cache miss |
| `HGET` nil | Hash field vắng hoặc key vắng |
| `SADD` trả 0 | Member đã tồn tại, không phải lỗi server |
| `SISMEMBER` trả 0 | Member không nằm trong Set |
| `ZADD` trả 0 | Không thêm member mới; có thể đã cập nhật score |
| `BLPOP` timeout theo lệnh | Chưa có phần tử được lấy trong khoảng chờ |
| `WRONGTYPE` | Schema/key usage sai hoặc dữ liệu bị ghi nhầm kiểu |
| Redis connection timeout | Không biết có lấy/ghi được hay không, tùy phase |
| `INCRBY` timeout sau khi gửi | Kết quả ghi có thể chưa rõ, không retry mù quáng |

Lưu ý: số `0` trong `ZADD` không phải bằng chứng score không đổi; `ZADD` có các option `CH`, `NX`, `XX`, `GT`, `LT` thay đổi cách cập nhật và số lượng trả về. Phải đọc đúng semantics của lệnh được gọi.

### 13.2. Timeout của write không chứng minh lệnh chưa chạy

~~~mermaid
sequenceDiagram
    participant Java as Java service
    participant Redis as Redis
    Java->>Redis: INCRBY counter 1
    Redis->>Redis: Counter đã tăng
    Redis--xJava: Response thất lạc
    Note over Java: Timeout, outcome chưa rõ
    Java->>Redis: Retry INCRBY 1
    Redis->>Redis: Counter có thể tăng lần nữa
~~~

Nếu nghiệp vụ yêu cầu **mỗi operation chỉ tính một lần**, hãy thiết kế operation ID/idempotency tại nguồn hoặc một script/transaction có khả năng kiểm tra operation đã xử lý. TTL của dedup key phải dài đủ theo cửa sổ retry và yêu cầu giữ lịch sử. `INCRBY` nguyên tử **không tự giải quyết** vấn đề này.

### 13.3. Dữ liệu từ nhiều cấu trúc có thể lệch

Một API liệt kê thiết bị critical có thể:

1. Lấy ID từ Set `devices:factory-a:critical`.
2. Với mỗi ID, đọc Hash `device:...`.
3. Trả những thiết bị còn tồn tại, thuộc tenant và đúng trạng thái.

Nếu Hash hết hạn/evicted nhưng Set chưa được dọn, ID có thể trở thành **dangling reference**. Nếu Set chưa nhận cập nhật, kết quả thiếu ID mới. Ứng dụng cần chính sách:

- Bounded batch reads để tránh N+1 round-trip quá lớn.
- Kiểm tra dữ liệu trả về và không cho ID stale vượt qua authorization.
- Sửa index phụ có kiểm soát hoặc phát event reconciliation.
- Có TTL/invalidation tương ứng nếu đây là cache/projection.
- Với quyết định bảo mật, thanh toán hoặc cấp phát, đọc nguồn có thẩm quyền.

Khi nguồn phát `DeviceDeleted(version=12)` nhưng event `DeviceUpdated(version=11)` đến muộn, một consumer thiếu kiểm tra version có thể **đưa ID đã xóa trở lại Set/ZSet**. Read model có thể cần giữ một **logical tombstone** tối thiểu gồm entity ID, generation và version xóa, rồi chỉ áp các event hợp lệ mới hơn bằng thao tác có điều kiện. Đừng xóa dấu vết này trước cửa sổ replay cần bảo vệ; đồng thời tuân thủ retention và quyền riêng tư vì Redis cache không phải nơi lưu audit vô thời hạn.

### 13.4. Một adapter nên truyền lỗi có cấu trúc

Ví dụ phân loại ở application:

~~~java
sealed interface CacheLookup<T>
        permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(T value) implements CacheLookup<T> {}
record CacheMiss<T>() implements CacheLookup<T> {}
record CacheUnavailable<T>(String reason)
        implements CacheLookup<T> {}
~~~

`CacheMiss` chỉ là **vắng tại cache**, không phải entity not found. `CacheUnavailable` cho phép service fallback sang MongoDB nếu vai trò Redis chỉ là cache; nếu Redis là nguồn duy nhất của claim/queue thì có thể phải fail closed.

Trong adapter, không được làm:

~~~java
// Phản ví dụ: exception bị đánh tráo thành cache miss.
try {
    return java.util.Optional.ofNullable(redis.get(key));
} catch (Exception ignored) {
    return java.util.Optional.empty();
}
~~~

Timeout và lỗi mapping cần có metric/log và được xử lý theo hợp đồng, không bị giấu dưới kết quả rỗng.

## 14. Kiểm thử năm loại dữ liệu

### 14.1. Ma trận test tối thiểu

| Tình huống | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Bộ đếm từ 100, hai client cùng +1 | `INCRBY` | Kết quả cuối 102 |
| Hai lần gửi lại **cùng một operation** cộng 1 | `INCRBY` không có dedup | Có thể tăng hai lần; xác nhận rủi ro và thiết kế dedup |
| JSON cache `SET` mới không có TTL option | `SET` | TTL cũ có thể bị xóa |
| Hash có 3 field, chỉ sửa status | `HSET` | Field khác không bị ghi đè |
| Hash thiếu field | `HGET` | Nil nhưng không kết luận toàn entity vắng |
| `HINCRBY` trên field chứa chữ | `HINCRBY` | Lỗi kiểu/giá trị, không tự reset |
| List với `LPUSH` + `RPOP` | List FIFO | Phần tử cũ lấy trước |
| Worker crash sau `LPOP` | List queue | Job có thể mất; cần chính sách ACK/recovery |
| Set thêm member trùng | `SADD` | Không sinh phần tử trùng |
| Set giao hai nhóm | `SINTER` | Đúng member thuộc cả hai tập |
| `SMEMBERS` trên tập rất lớn | Set | Nhận diện rủi ro unbounded response |
| ZSet cập nhật score cùng member | `ZADD` | Score mới, không có duplicate member |
| ZSet hai member cùng timestamp | `ZREVRANGE` | Tie order theo member, không theo quy tắc tự nghĩ ra |
| Key type bị đổi sai | `GET` trên Hash | Lỗi `WRONGTYPE` |
| Hash và Set cập nhật riêng rồi lỗi giữa chừng | Multi-structure | Index có thể lệch; đối soát được |
| Redis cache hết hạn | `GET` nil | Fallback nguồn khi cần |
| Redis Cluster multi-key khác slot | Lua/MULTI multi-key | Cần kiểm tra slot, không lách lỗi |
| Redis timeout sau write | Increment/update | Không retry mù quáng |
| Nguồn MongoDB đổi status, Redis projection trễ | Read model | Không dùng stale cache để quyết định bất biến |

### 14.2. Integration test thay vì chỉ mock

Một mock có thể trả `1` cho `SADD`, nhưng không chứng minh Redis thật xử lý duplicate member, TTL, `WRONGTYPE`, thứ tự List hay tie-breaker của Sorted Set.

Với test integration, nên:

1. Dùng Redis instance test độc lập hoặc Testcontainers và **prefix key riêng cho từng test**.
2. Khởi tạo dữ liệu xác định, chạy lệnh thật qua Lettuce hoặc Spring Data Redis.
3. Kiểm tra kết quả và cấu trúc sau thao tác.
4. Kiểm tra TTL với deadline/buffer phù hợp, không phụ thuộc một `sleep` cực ngắn.
5. Dùng nhiều connection/thread để kiểm tra atomicity của `INCRBY`.
6. Mô phỏng worker crash/timeout có kiểm soát để xác nhận quy trình recovery.
7. Nếu hệ dùng Redis Cluster, có test về **same-slot** và cross-slot.
8. Test consumer nhận event lặp/sai thứ tự khi Redis là projection.

Không chạy test `FLUSHALL`/`FLUSHDB` trên môi trường dùng chung hoặc production. Dọn đúng những key thuộc namespace test đã tạo.

### 14.3. Ví dụ JUnit kiểm tra cấu trúc

Đây là một **contract test** cần được hiện thực bằng fixture Redis test thật:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

interface RedisStructureFixture {
    long addToSet(String key, String member);
    boolean contains(String key, String member);
    long increment(String key);
    void clearOwnKeys();
}

abstract class RedisStructureContractTest {
    protected abstract RedisStructureFixture fixture();

    @Test
    void setDoesNotDuplicateMembers() {
        var f = fixture();
        String key = "test:redis-structure:critical";
        try {
            assertEquals(1L, f.addToSet(key, "pump-07"));
            assertEquals(0L, f.addToSet(key, "pump-07"));
            assertTrue(f.contains(key, "pump-07"));
        } finally {
            f.clearOwnKeys();
        }
    }

    @Test
    void incrementHasExpectedSequentialResult() {
        var f = fixture();
        String key = "test:redis-structure:counter";
        try {
            assertEquals(1L, f.increment(key));
            assertEquals(2L, f.increment(key));
        } finally {
            f.clearOwnKeys();
        }
    }
}
~~~

Test trên là **abstract contract test**: cần subclass cung cấp fixture Redis thực và khởi tạo key mới cho từng lần chạy. Nó kiểm tra semantics đơn giản, chưa chứng minh concurrency hay timeout. Với test nhiều worker, dùng barrier để cho các client tăng counter đồng thời và khẳng định kết quả cuối đúng số operation **khác nhau**.

## 15. Bài tập tình huống: hệ thống giám sát thiết bị

Một đội phát triển Java cần làm dịch vụ theo dõi 100.000 thiết bị của nhiều nhà máy. MongoDB là nguồn hồ sơ thiết bị, Redis phục vụ các đường đọc gần thời gian thực. Mỗi heartbeat có `tenantId`, `deviceId`, `observedAt`, `siteId`, `temperature`.

Yêu cầu:

1. Lưu thông số gần nhất của một thiết bị và chỉ sửa `temperature` mà không ghi lại toàn profile.
2. Đếm số heartbeat đã nhận theo từng thiết bị trong 15 phút.
3. Duy trì tối đa 100 event gần nhất trong một buffer cho giao diện debug.
4. Tìm nhanh thiết bị thuộc nhóm `critical` của một nhà máy, không có ID trùng.
5. Hiển thị 20 thiết bị heartbeat gần đây nhất.
6. Nhận danh sách job cần xử lý theo FIFO; mỗi job phải không bị mất chỉ vì worker crash.
7. Mỗi lần chuyển `status` phải cập nhật index phụ cho các danh sách trạng thái.
8. Một Redis replica hoặc cache bị trễ; các lệnh điều khiển an toàn phải không sử dụng quyền đã bị thu hồi.

### 15.1. Bài làm đề xuất

| Yêu cầu | Lựa chọn | Giải thích |
| --- | --- | --- |
| (1) Sửa một field | **Hash** | `HSET`/`HMGET`, schema typed ở Java |
| (2) Bộ đếm | **String + INCRBY** hoặc field Hash `HINCRBY` | Atomic increment; xác định TTL/window và dedup |
| (3) Buffer có thứ tự | **List + RPUSH/LTRIM** | Giới hạn 100 phần tử, không dùng làm log bền |
| (4) Nhóm không trùng | **Set** | `SADD`/`SISMEMBER`; key scoped theo tenant |
| (5) Theo thời điểm | **Sorted Set** | `ZADD score=epochMillis`, top N giảm dần |
| (6) Job có ACK/recovery | **Đánh giá Redis Streams**, không dùng `LPOP` thô | List không có built-in pending/ACK/consumer group |
| (7) Status + index | **CAS/script hoặc projection có version** | Ngăn Hash/Set lệch khi ghi cạnh tranh |
| (8) Quyền quan trọng | **Đường xác thực đủ mới** | Redis cache lag không được cho phép quyền đã thu hồi |

**Lưu ý yêu cầu (2):** nếu muốn đếm riêng cửa sổ 15 phút, một counter vĩnh viễn không đủ. Có thể tạo key theo time bucket với TTL, hoặc dùng window/aggregation phù hợp, đồng thời xác định rõ ý nghĩa “15 phút gần nhất” so với “bucket 15 phút” — hai yêu cầu không giống nhau.

### 15.2. Gợi ý key

~~~text
device:<tenant>:<deviceId>:last-reading       -> Hash
heartbeat:<tenant>:<deviceId>:bucket:<time>   -> String
device:<tenant>:<deviceId>:recent-events      -> List
devices:<tenant>:critical                     -> Set
devices:<tenant>:last-seen                    -> Sorted Set
jobs:<tenant>:stream                          -> Stream, nếu cần ACK/recovery
~~~

Các key có thể cần chia nhỏ theo tenant/bucket để tránh hot key, và phải có quy tắc TTL/retention cụ thể. Không dùng cùng key cho các loại giá trị khác nhau.

### 15.3. Câu hỏi tự kiểm tra

1. Tại sao `GET` toàn JSON rồi `SET` lại dễ mất cập nhật hơn `HSET` từng field?
2. Hai lần `INCRBY` khác operation và hai lần retry của **một** operation khác nhau thế nào?
3. Vì sao `SMEMBERS` không phải cách kiểm tra một ID có thuộc tập hay không?
4. Vì sao `SADD` không thể trả “20 thiết bị mới nhất” dù Set chứa đúng tất cả device ID?
5. Điều gì xảy ra với thứ tự ZSet khi hai thiết bị có cùng score?
6. Tại sao `LPOP` không đủ cho một queue cần xác nhận xử lý?
7. Tại sao `HSET`, `SREM`, `SADD` chạy riêng có thể tạo dữ liệu lệch?
8. Khi Redis là cache, `GET nil` có chứng minh hồ sơ đã bị xóa từ MongoDB không?
9. Có thể đặt toàn bộ key của nhà máy vào `{factory-a}` để dùng Lua multi-key không? Đánh đổi gì?
10. Vì sao `WAIT` không đồng nghĩa dữ liệu được lưu bền trên mọi replica?

### 15.4. Đáp án gợi ý

- **Câu 1:** cập nhật cả JSON dựa trên snapshot cũ có thể ghi đè field người khác vừa sửa; `HSET` chỉ sửa field mục tiêu.
- **Câu 2:** hai operation độc lập cần cộng đủ hai lần; retry một operation sau timeout có thể gây cộng kép nếu không dedup.
- **Câu 3:** `SISMEMBER` kiểm tra trực tiếp, không tải toàn bộ Set về ứng dụng.
- **Câu 4:** Set không có thứ tự; Sorted Set lưu score để xếp hạng.
- **Câu 5:** thứ tự tie phụ thuộc member theo semantics Redis, không mặc nhiên theo ID ascending trong mọi chế độ.
- **Câu 6:** job đã pop bị xóa khỏi List trước khi worker hoàn thành; worker crash có thể làm mất job.
- **Câu 7:** lỗi giữa các lệnh hoặc concurrency làm Hash và index Set không cùng trạng thái; cần atomic CAS hoặc projection/reconciliation.
- **Câu 8:** không; key có thể chưa warm, TTL/eviction hoặc replica lag.
- **Câu 9:** có thể cùng slot, nhưng sẽ dồn tải tenant lớn và hạn chế phân tán; cần đo hot slot/khả năng mở rộng.
- **Câu 10:** `WAIT` liên quan ACK tiến độ replication, không chứng minh fsync/backup hoặc mọi phép đọc tới đúng replica đã bắt kịp.

## 16. Checklist khi thiết kế lưu trữ Redis

1. **Bắt đầu từ operation pattern**, không từ lựa chọn “lưu JSON cho tiện”.
2. **String** nếu đọc/ghi toàn giá trị, cache payload hoặc tăng bộ đếm bằng `INCRBY`.
3. **Hash** nếu cần cập nhật field độc lập, đọc một số field hoặc dùng `HINCRBY`.
4. **List** khi thêm/lấy ở hai đầu và thứ tự xử lý phù hợp; không ngụ ý ACK bền vững.
5. **Set** khi cần membership không trùng và phép toán tập hợp, không yêu cầu thứ tự.
6. **Sorted Set** khi cần score/rank/time range; kiểm tra tie-break và precision.
7. **Đặt namespace và type ổn định cho key**, có tenant scope, TTL và schema owner rõ.
8. **Không dùng `KEYS`/`SMEMBERS`/`HGETALL` bừa bãi** trên cấu trúc rất lớn.
9. **Phân biệt kết quả nil/0 hợp lệ với lỗi driver**, không biến timeout thành not found.
10. **Dùng atomic command** khi có thể; nếu nhiều key cần invariant, xét Lua/CAS/MULTI đúng phạm vi.
11. **Chú ý Redis Cluster hash slot** và hot-key/hot-slot khi nhóm key.
12. **Đặt TTL, eviction và persistence đúng vai trò** Redis là cache hay nguồn.
13. **Không retry mù quáng lệnh tăng/pop** sau timeout có kết quả chưa rõ.
14. **Đồng bộ index phụ có version/reconciliation** khi dữ liệu nguồn đổi.
15. **Tách quyền truy cập khỏi cache stale** cho nghiệp vụ bảo mật quan trọng.
16. **Đo memory, latency, replication lag, lỗi và số member** trước khi mở rộng.
17. **Kiểm thử trên Redis thật** cả duplicate, concurrency, expiration, queue crash và ZSet tie order.

## Kết luận

Redis cung cấp nhiều kiểu dữ liệu không phải để chọn theo cảm tính, mà để **đưa thao tác cần thiết tới server bằng lệnh phù hợp**. **String** thích hợp với một giá trị và bộ đếm nguyên tử; **Hash** hỗ trợ sửa từng field; **List** giữ thứ tự ở hai đầu; **Set** tối ưu membership không trùng; **Sorted Set** bổ sung score để xếp hạng và truy vấn theo thời gian. Khi dùng Java, hãy gắn từng cấu trúc với một **query/command port**, định nghĩa key và TTL, hiểu kết quả của từng lệnh, kiểm soát concurrency và retry. Nếu yêu cầu đã vượt khỏi khả năng của năm cấu trúc — như search nhiều field, queue có ACK, transaction xuyên kho hoặc đảm bảo tính đúng đắn bất biến nghiệp vụ — cần chọn Redis Streams/Search hoặc một nguồn dữ liệu khác phù hợp, thay vì ghép nhiều lệnh thiếu bảo đảm rồi ngầm coi chúng là một giao dịch.
