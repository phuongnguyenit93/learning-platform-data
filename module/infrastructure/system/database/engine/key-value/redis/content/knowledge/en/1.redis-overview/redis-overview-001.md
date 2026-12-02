# Redis là gì và giải quyết những bài toán nào?

Redis là một hệ thống lưu trữ dữ liệu theo mô hình **khóa–giá trị (key–value)**, nổi bật ở khả năng xử lý dữ liệu với độ trễ thấp. Thay vì giới hạn giá trị vào một chuỗi ký tự đơn giản, Redis cung cấp nhiều **cấu trúc dữ liệu** như String, Hash, List, Set, Sorted Set và Streams. Ứng dụng tương tác với Redis qua các lệnh như `GET`, `SET`, `INCR`, `HSET`, `ZADD` hoặc `XADD`.

Redis thường được dùng làm cache, kho lưu phiên đăng nhập, bộ đếm, bảng xếp hạng, cơ chế giới hạn tần suất yêu cầu và nền tảng xử lý sự kiện. Redis cũng có thể giữ dữ liệu nghiệp vụ chính khi bài toán, mô hình dữ liệu và yêu cầu lưu bền phù hợp. Để dùng Redis hiệu quả, cần hiểu cả **bài toán nó giải quyết** lẫn **giới hạn khi dữ liệu được lưu chủ yếu trong bộ nhớ**.

## 1. Redis nằm ở đâu trong một hệ thống?

Một ứng dụng truyền thống có thể truy vấn cơ sở dữ liệu quan hệ cho mọi yêu cầu đọc. Khi một số dữ liệu được đọc lặp lại với tần suất cao, hệ thống phải thực hiện nhiều truy vấn tương tự dù dữ liệu ít thay đổi. Redis cho phép ứng dụng giữ một bản dữ liệu đã tính toán hoặc đã truy vấn ở gần tầng xử lý, từ đó giảm số lượt truy cập vào hệ thống phía sau.

```mermaid
flowchart LR
    C[Client] --> A[Ứng dụng Java / API]
    A -->|Đọc hoặc ghi khóa| R[(Redis)]
    A -->|Truy vấn khi cần| D[(Cơ sở dữ liệu chính)]
    D -->|Kết quả| A
```

Đây là một **cách dùng phổ biến**, không phải kiến trúc bắt buộc: Redis có thể đóng vai trò cache bên cạnh PostgreSQL/MySQL, một kho trạng thái dùng chung giữa nhiều phiên bản ứng dụng hoặc một kho dữ liệu độc lập cho một số loại nghiệp vụ.

Redis vận hành theo mô hình client–server. Ứng dụng gửi lệnh qua kết nối mạng và Redis xử lý trên những khóa tương ứng. Dữ liệu làm việc được giữ chủ yếu trong RAM, vì vậy nhiều thao tác có độ trễ thấp. Tuy nhiên, độ trễ thực tế còn phụ thuộc mạng, tải máy chủ, kích thước dữ liệu và độ phức tạp của lệnh. Không phải mọi lệnh Redis đều có chi phí hằng số; một số lệnh duyệt toàn bộ tập dữ liệu có thể tốn thời gian đáng kể.

**Phân biệt ba khái niệm:**

- **Key–value** mô tả cách định vị dữ liệu bằng một khóa duy nhất, ví dụ `product:42`.
- **In-memory** mô tả nơi Redis chủ yếu xử lý dữ liệu; điều này giúp truy cập nhanh nhưng khiến chi phí RAM và chính sách quản lý bộ nhớ trở nên quan trọng.
- **Persistence (lưu bền)** là cơ chế ghi trạng thái ra đĩa để có thể phục hồi sau khi khởi động lại. Redis hỗ trợ lưu bền nhưng mức bảo đảm phụ thuộc cấu hình; việc dùng Redis không tự động đồng nghĩa với không mất dữ liệu.

## 2. Redis lưu những loại dữ liệu nào?

Một khóa Redis có **kiểu dữ liệu** và tập lệnh phù hợp. Chọn đúng kiểu thường giúp thao tác trực tiếp trong Redis mà không cần đọc, sửa rồi ghi lại toàn bộ đối tượng tại ứng dụng.

| Cấu trúc | Ý nghĩa | Ví dụ ứng dụng | Lệnh tiêu biểu |
| --- | --- | --- | --- |
| **String** | Giá trị dạng chuỗi/byte; có thể dùng như số nguyên để tăng giảm | Cache một JSON, bộ đếm lượt xem, mã trạng thái | `SET`, `GET`, `INCR` |
| **Hash** | Tập các cặp field–value dưới một khóa | Thông tin phiên, thuộc tính sản phẩm nhỏ | `HSET`, `HGET`, `HGETALL` |
| **List** | Danh sách có thứ tự, thêm/bớt ở hai đầu | Hàng đợi đơn giản, danh sách hoạt động gần đây | `LPUSH`, `RPOP`, `LRANGE` |
| **Set** | Tập phần tử duy nhất, không duy trì thứ tự | Tập người đã thích bài viết, kiểm tra thành viên | `SADD`, `SISMEMBER`, `SMEMBERS` |
| **Sorted Set** | Tập phần tử duy nhất, mỗi phần tử có điểm số để sắp xếp | Bảng xếp hạng, ưu tiên tác vụ theo điểm | `ZADD`, `ZRANGE`, `ZREVRANGE` |
| **Stream** | Nhật ký các bản ghi có ID theo thứ tự, hỗ trợ consumer group | Sự kiện đơn hàng, xử lý thông điệp theo nhóm | `XADD`, `XREADGROUP`, `XACK` |

Redis còn có các khả năng khác như Bitmap, HyperLogLog và chỉ mục địa lý (geospatial). **Pub/Sub** là cơ chế phát và nhận thông báo giữa các client, không phải một kiểu lưu trữ thông điệp có thể đọc lại như Stream: subscriber ngắt kết nối thường không nhận lại thông báo đã phát trong thời gian vắng mặt.

Ví dụ, để lưu số lượt xem bài viết, dùng `INCR article:42:views` giúp Redis thực hiện phép tăng trên máy chủ. Nếu chỉ lưu số đếm trong biến Java của một tiến trình, các phiên bản ứng dụng khác nhau sẽ không chia sẻ được cùng trạng thái.

## 3. Những bài toán Redis giải quyết tốt

### 3.1. Giảm độ trễ đọc và tải cho cơ sở dữ liệu bằng cache

Giả sử một trang bán hàng có thông tin sản phẩm `42` được yêu cầu hàng nghìn lần, trong khi thông tin chỉ thay đổi vài lần mỗi ngày. Ứng dụng có thể tra Redis trước, và chỉ hỏi cơ sở dữ liệu khi chưa có bản cache. Mẫu này gọi là **cache-aside**:

```text
readProduct(42):
    key = "cache:product:42"
    value = redis.GET(key)
    if value exists:
        return deserialize(value)        # cache hit

    product = database.findProduct(42)    # cache miss
    if product exists:
        redis.SET(key, serialize(product), EX=60)
    return product

updateProduct(42, changedData):
    database.updateProduct(42, changedData)
    redis.DEL("cache:product:42")        # xóa bản cache cũ
```

Đây là mã giả mô tả luồng xử lý, không phải API Java chạy trực tiếp. `EX=60` đặt **TTL (time to live)** là 60 giây. Sau thời hạn đó, Redis coi khóa đã hết hạn và lần đọc tiếp theo cần nạp lại dữ liệu. Khi dữ liệu gốc thay đổi, xóa cache giúp giảm thời gian trả về giá trị cũ; tuy nhiên, những yêu cầu đọc/ghi đồng thời vẫn có thể tạo ra tình huống cập nhật cache sai thứ tự.

Cache giúp giảm tải cho database, nhưng cần thiết kế cho **cache miss**, dữ liệu lỗi thời, nhiều request cùng nạp một khóa vừa hết hạn (*cache stampede*) và trường hợp Redis tạm thời không sẵn sàng. Không nên để đường đi nghiệp vụ quan trọng phụ thuộc vào việc cache luôn có dữ liệu nếu nguồn dữ liệu chính vẫn còn hoạt động.

### 3.2. Quản lý phiên và dữ liệu có thời hạn

Trong hệ thống có nhiều instance Java, lưu session trong RAM riêng của từng instance có thể khiến người dùng bị mất phiên khi request chuyển sang instance khác. Redis cho phép các instance truy cập chung trạng thái phiên. TTL phù hợp với những dữ liệu có vòng đời ngắn như session, mã xác thực dùng một lần hoặc cờ chống yêu cầu trùng lặp.

Ví dụ, khóa `session:8f3a...` có thể trỏ đến thông tin phiên tối thiểu và tự hết hạn sau thời gian xác định. Thời hạn cần được thiết kế theo chính sách đăng nhập; không nên hiểu TTL của Redis là cơ chế bảo mật duy nhất. Dữ liệu nhạy cảm cần được hạn chế, phân quyền truy cập và bảo vệ trên đường truyền.

### 3.3. Bộ đếm, giới hạn tần suất và chống lạm dụng

`INCR` tăng giá trị nguyên của một khóa một cách nguyên tử đối với thao tác đó. Kết hợp bộ đếm với thời gian hết hạn, ứng dụng có thể thực hiện một kiểu rate limiting đơn giản, chẳng hạn giới hạn số yêu cầu trong mỗi cửa sổ 60 giây.

Điểm cần chú ý: `INCR` và `EXPIRE` là **hai lệnh riêng**. Nếu muốn bảo đảm việc tạo bộ đếm và gắn TTL không bị gián đoạn hoặc chạy sai khi có cạnh tranh, cần thiết kế thao tác phối hợp bằng Lua script, Redis Function hoặc cơ chế nguyên tử thích hợp. Redis giúp chia sẻ bộ đếm giữa nhiều instance nhưng thuật toán giới hạn và cách xử lý thời gian vẫn do hệ thống thiết kế.

### 3.4. Bảng xếp hạng và tập hợp

Giả sử hệ thống học tập cần bảng xếp hạng theo điểm. Sorted Set lưu mã người học làm member và điểm làm score; Redis có thể sắp xếp và lấy nhóm đứng đầu mà ứng dụng không phải tải toàn bộ bảng điểm lên để tự sắp xếp.

Set phù hợp khi cần hỏi “người học này đã tham gia khóa nào?” hoặc “ai thuộc cả hai nhóm?”. Hash phù hợp khi cần cập nhật từng trường của một thực thể nhỏ. Những cấu trúc này giảm thao tác xử lý phía ứng dụng nếu mô hình dữ liệu hợp lý.

### 3.5. Xử lý thông điệp và sự kiện

Streams lưu các bản ghi có ID, cho phép consumer group chia công việc giữa nhiều consumer, theo dõi thông điệp đang chờ xác nhận và xác nhận bằng `XACK`. Đây là lựa chọn hữu ích cho một số pipeline sự kiện hoặc hàng đợi công việc nội bộ.

Tuy nhiên, **consumer nhận được thông điệp không đồng nghĩa công việc chỉ được thực thi đúng một lần**. Nếu xử lý thành công nhưng chưa kịp xác nhận, thông điệp có thể được giao lại; consumer cần xử lý idempotent (lặp lại mà không gây tác dụng phụ không mong muốn). Ngoài ra, phải có chính sách giới hạn độ dài stream, xử lý pending messages, dự phòng Redis và lưu bền phù hợp yêu cầu dữ liệu.

## 4. Thực hành ngắn với Redis CLI

Khi đã có Redis server và `redis-cli`, có thể dùng các lệnh sau để nhìn thấy sự khác biệt giữa các kiểu dữ liệu. Các dòng bắt đầu bằng `#` là chú thích cho người học, không phải lệnh cần nhập.

```redis
PING
# PONG

# String: lưu một kết quả cache trong 60 giây
SET cache:product:42 '{"id":42,"name":"Keyboard"}' EX 60
GET cache:product:42
TTL cache:product:42

# Bộ đếm dùng chung
INCR metric:product:42:views
INCR metric:product:42:views
GET metric:product:42:views

# Hash: cập nhật từng thuộc tính
HSET user:7 name "Lan" level "beginner"
HGETALL user:7

# Set: không chứa phần tử trùng nhau
SADD course:redis:participants user:7 user:8 user:7
SMEMBERS course:redis:participants

# Sorted Set: xếp hạng theo điểm
ZADD leaderboard:redis 120 user:7 95 user:8
ZREVRANGE leaderboard:redis 0 -1 WITHSCORES

# Stream: thêm và đọc lại sự kiện
XADD events:orders * type created orderId 42
XRANGE events:orders - + COUNT 5
```

`TTL` trả về số giây còn lại (giá trị giảm dần). `TTL = -1` nghĩa là khóa đang tồn tại nhưng không có thời hạn hết hạn; `TTL = -2` nghĩa là khóa không tồn tại hoặc đã hết hạn. Lệnh `KEYS *` có thể tiện khi thử nghiệm ít dữ liệu nhưng không nên dùng để quét toàn bộ khóa trên hệ thống lớn; Redis có `SCAN` để duyệt theo từng lượt.

Để quan sát kiểu dữ liệu, có thể gọi `TYPE cache:product:42`, `TYPE user:7` và `TYPE events:orders`. Mỗi khóa chỉ có một kiểu tại một thời điểm; dùng lệnh dành cho kiểu khác có thể gây lỗi `WRONGTYPE`. Quy tắc đặt tên có cấu trúc như `cache:product:42`, `session:<id>`, `leaderboard:redis` giúp phân biệt mục đích, nhưng dấu `:` chỉ là **quy ước đặt tên**, không tạo hệ phân cấp thư mục bên trong Redis.

## 5. Redis giải quyết vấn đề gì và phải đánh đổi điều gì?

| Nhu cầu | Redis hỗ trợ | Điều cần tính đến |
| --- | --- | --- |
| Đọc cùng dữ liệu nhiều lần | Cache String/Hash, TTL | Làm mới cache, hết hạn, dữ liệu cũ |
| Chia sẻ trạng thái giữa nhiều instance | Kho key–value dùng chung | Mất kết nối, bảo vệ truy cập, tính sẵn sàng |
| Tăng bộ đếm với nhiều request đồng thời | `INCR`, `INCRBY` | Phân vùng khóa nóng, giới hạn thời gian, bảo toàn thao tác phối hợp |
| Xếp hạng theo điểm | Sorted Set | Bộ nhớ, cập nhật điểm và phạm vi truy vấn |
| Tra cứu thành viên trong nhóm | Set | Kích thước tập lớn và chi phí thao tác giao/tập hợp |
| Gửi sự kiện cho nhiều consumer xử lý | Streams và consumer group | Retry, xác nhận, idempotency, retention |
| Giảm phụ thuộc vào một Redis node | Replication, Sentinel hoặc Redis Cluster | Cấu hình failover, phân vùng, tính nhất quán và phục hồi |

**Giới hạn quan trọng:**

1. **Redis không thay thế trực tiếp cơ sở dữ liệu quan hệ.** Redis không có mô hình bảng và phép join SQL tổng quát như PostgreSQL/MySQL. Giao dịch `MULTI`/`EXEC` và các thao tác nguyên tử của Redis không mang ý nghĩa giống hệt giao dịch quan hệ có ràng buộc và truy vấn phức tạp.
2. **RAM là tài nguyên hữu hạn.** Cần tính kích thước dữ liệu, overhead của khóa/cấu trúc, cấu hình `maxmemory` và eviction policy. Khi đạt ngưỡng, Redis có thể loại bỏ khóa hoặc trả lỗi cho thao tác ghi tùy chính sách; không thể mặc nhiên coi mọi khóa sẽ được giữ mãi.
3. **Persistence không bảo đảm bằng nhau ở mọi cấu hình.** RDB ghi snapshot theo thời điểm, AOF ghi lại các thao tác thay đổi dữ liệu; có thể dùng riêng, kết hợp hoặc tắt tùy triển khai. Rủi ro mất dữ liệu khi sự cố phụ thuộc tần suất ghi đĩa, cấu hình và quy trình phục hồi.
4. **Replication thường bất đồng bộ.** Một replica có thể chưa nhận kịp các ghi mới khi primary gặp sự cố. Sentinel hỗ trợ giám sát/chuyển vai trò trong mô hình replication, còn Cluster giúp chia dữ liệu thành nhiều shard; cả hai cần được vận hành và kiểm thử theo yêu cầu hệ thống.
5. **Lệnh nhanh không có nghĩa mọi thao tác đều nhẹ.** Lệnh xử lý tập dữ liệu lớn, giá trị rất lớn, quét toàn bộ khóa hoặc script chạy lâu có thể gây chậm các request khác. Cần đo latency thực tế, theo dõi mức dùng bộ nhớ, số kết nối và khóa nóng (*hot key*).

## 6. Chọn Redis hay giải pháp khác?

Redis phù hợp khi dữ liệu được truy cập theo khóa rõ ràng, cần phản hồi nhanh, có thể biểu diễn bằng những cấu trúc Redis cung cấp, và hệ thống có chiến lược rõ ràng về TTL, bộ nhớ, phục hồi và tính nhất quán.

Nếu bài toán chủ yếu là báo cáo quan hệ nhiều bảng, truy vấn SQL đa dạng hoặc giao dịch nghiệp vụ yêu cầu ràng buộc mạnh giữa nhiều thực thể, một cơ sở dữ liệu quan hệ thường phù hợp hơn để làm nguồn dữ liệu chính; Redis có thể bổ trợ bằng cache hoặc bộ đếm. Nếu bài toán yêu cầu nhật ký sự kiện quy mô lớn với lưu trữ dài hạn, cần đánh giá yêu cầu retention, replay, throughput, vận hành và độ bền trước khi chọn Redis Streams thay cho hệ thống log/message broker chuyên dụng.

Với ứng dụng Java, các thư viện như **Lettuce**, **Jedis** hoặc **Spring Data Redis** giúp gửi lệnh tới Redis. Dù chọn client nào, ứng dụng vẫn phải xác định cách tuần tự hóa dữ liệu, tên khóa, TTL, timeout, kết nối và hành vi khi Redis không khả dụng. Việc “thêm Redis” chỉ đem lại lợi ích khi đường đi đọc/ghi và các tình huống lỗi được thiết kế phù hợp.

**Điểm cần nhớ:** Redis là một hệ thống key–value có nhiều cấu trúc dữ liệu và thao tác hiệu quả trên bộ nhớ. Nó rất hữu ích cho cache, trạng thái ngắn hạn, bộ đếm, xếp hạng và luồng sự kiện; nhưng hiệu năng, lưu bền, tính nhất quán và bộ nhớ đều là các quyết định kiến trúc cần được đo lường và kiểm chứng trong môi trường thực tế.
