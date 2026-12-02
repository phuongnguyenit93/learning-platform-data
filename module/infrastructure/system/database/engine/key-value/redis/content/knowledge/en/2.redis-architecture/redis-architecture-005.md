# Lệnh chậm, lệnh chặn và ảnh hưởng tới các kết nối khác trong Redis

## 1. Vấn đề cần hiểu

Redis thường xử lý lệnh rất nhanh vì dữ liệu chủ yếu nằm trong bộ nhớ và đường thực thi lệnh được tối ưu. Tuy nhiên, **một lệnh chạy lâu có thể khiến nhiều kết nối khác tăng độ trễ**, kể cả những kết nối chỉ gửi `GET` hoặc `PING`. Ngược lại, một kết nối đang chờ bằng `BLPOP` hoặc `XREAD BLOCK` không có nghĩa toàn bộ Redis ngừng phục vụ yêu cầu.

Trong kiến trúc Redis, cần tách ba khái niệm:

1. **Lệnh xử lý chậm (slow command):** Redis đang thực thi một thao tác tốn CPU, duyệt nhiều phần tử hoặc xử lý dữ liệu lớn. Trong thời gian đó, các lệnh khác phải đợi đến lượt thực thi.
2. **Lệnh chờ có chủ đích (blocking command):** Redis ghi nhận một client đang đợi dữ liệu, xác nhận hoặc timeout rồi tiếp tục xử lý các client khác. Kết nối chờ chưa nhận được phản hồi, nhưng vòng lặp xử lý lệnh không bị giữ lại chỉ vì việc chờ đó.
3. **Chờ ở phía ứng dụng:** Yêu cầu chưa lấy được kết nối từ pool, mạng chậm, hoặc thread ứng dụng bị giữ bởi lời gọi đồng bộ. Trường hợp này có thể xảy ra dù Redis không có lệnh chậm.

**Kết quả học tập:** sau bài này, bạn có thể giải thích hiện tượng *head-of-line blocking* trên Redis, phân biệt chậm toàn máy chủ với chặn riêng kết nối, đọc số liệu chẩn đoán và thiết kế cách khắc phục an toàn trong ứng dụng Java.

## 2. Vì sao một lệnh có thể ảnh hưởng đến nhiều kết nối?

### 2.1. Đường thực thi lệnh và hàng đợi

Ở cấu hình Redis thông thường, phần thực thi các lệnh trên cấu trúc dữ liệu chủ yếu diễn ra tuần tự trên luồng chính. Redis sử dụng event loop để theo dõi socket và điều phối công việc. Một số phiên bản hỗ trợ các luồng I/O cho việc đọc/ghi mạng và nhiều công việc nền như lưu bền hoặc giải phóng bộ nhớ; điều đó **không biến các thao tác lệnh thông thường thành các phép xử lý song song trên nhiều lõi**.

```mermaid
flowchart TD
    A[Client A: lệnh tốn 120 ms] --> Q[Event loop / luồng thực thi lệnh]
    B[Client B: GET] --> Q
    C[Client C: PING] --> Q
    D[Client D: SET] --> Q
    Q --> E[Thực thi lần lượt]
    E --> F[Trả kết quả cho từng client]
```

Giả sử client A bắt đầu một lệnh tốn **120 ms**. Nếu yêu cầu `GET` của B tới ngay sau khi A bắt đầu, B có thể phải đợi gần 120 ms trước khi được thực thi, dù bản thân `GET` chỉ cần một khoảng thời gian rất ngắn. Nếu nhiều kết nối gửi lệnh trong thời gian A đang chạy, độ trễ tăng đồng loạt. Đây là **head-of-line blocking** tại luồng thực thi lệnh.

Lưu ý: 120 ms là số liệu minh họa, không phải ngưỡng cố định. Độ trễ thực tế còn phụ thuộc lịch đến của yêu cầu, tải CPU, số lệnh đang chờ và đường truyền mạng.

### 2.2. Thời gian thực thi khác thời gian phản hồi

Độ trễ mà ứng dụng quan sát có thể gồm:

```text
Thời gian phía ứng dụng
  = chờ lấy connection từ pool
  + gửi dữ liệu qua mạng
  + chờ lệnh trước đó hoàn thành trên Redis
  + thời gian thực thi lệnh
  + truyền kết quả qua mạng
  + xử lý kết quả tại client
```

Vì vậy, một yêu cầu mất 300 ms không chứng minh Redis đã **thực thi chính lệnh đó** trong 300 ms. Nó có thể đã chờ lệnh của client khác, chờ connection hoặc nhận một phản hồi lớn. Phân biệt các thành phần này là nền tảng để đọc `SLOWLOG` đúng cách.

## 3. Nhận diện lệnh thực thi chậm

### 3.1. Độ phức tạp và kích thước dữ liệu

Redis có các lệnh O(1) hoặc O(log N), nhưng cũng có nhiều lệnh cần duyệt toàn bộ keyspace hay toàn bộ phần tử của một key. Khi dữ liệu tăng, thời gian xử lý có thể tăng đáng kể.

| Lệnh hoặc cách dùng | Nguyên nhân có thể chậm | Cách tiếp cận thường tốt hơn |
|---|---|---|
| `KEYS pattern` | Duyệt toàn bộ keyspace, O(N) theo số key | `SCAN` theo từng đợt nếu cần liệt kê |
| `HGETALL big-hash` | Duyệt và trả toàn bộ field/value | `HGET` các field cần thiết hoặc `HSCAN` |
| `SMEMBERS big-set` | Trả toàn bộ thành viên của set | `SISMEMBER` khi kiểm tra thành viên; `SSCAN` khi duyệt |
| `LRANGE list 0 -1` | Tạo và trả toàn bộ phần tử của list | Chia thành các khoảng `LRANGE start stop` nhỏ |
| `ZRANGE big-zset 0 -1` | Trả toàn bộ phần tử được chọn | Chia trang với giới hạn cụ thể; thiết kế phạm vi truy vấn |
| `SUNION`, `SINTER` trên tập lớn | Duyệt nhiều thành viên và tính toán tập hợp | Xem lại kích thước dữ liệu, mô hình truy vấn hoặc xử lý từng đợt |
| `SORT` trên dữ liệu lớn | Sắp xếp nhiều phần tử, có thể phát sinh bộ nhớ trung gian | Xem xét sorted set hoặc lưu thứ tự phù hợp ngay từ lúc ghi |
| `DEL` một key rất lớn | Có thể mất thời gian giải phóng nhiều đối tượng con | Xem xét `UNLINK` để chuyển phần giải phóng phù hợp sang nền |
| `EVAL`, `EVALSHA`, Redis Functions | Logic lặp hoặc truy cập quá nhiều phần tử trong một lần chạy | Rút ngắn logic, chia đợt khi không cần tính nguyên tử xuyên suốt |

Độ phức tạp thuật toán là **dấu hiệu cần xem xét, không phải kết luận về độ trễ**. Một `HGETALL` trên hash vài field có thể rất nhanh; cùng lệnh trên hash hàng trăm nghìn field có thể gây vấn đề. Cần đánh giá theo kích thước dữ liệu, số lượng lệnh mỗi giây và ngưỡng độ trễ của hệ thống.

### 3.2. Big key và phản hồi lớn

*Big key* không nhất thiết là key có tên dài: đó có thể là string rất lớn, hash có quá nhiều field, list dài, set có rất nhiều thành viên hoặc sorted set có kích thước lớn. Big key làm tăng chi phí đọc, ghi, xóa, truyền mạng và lưu bền.

Một phản hồi có kích thước lớn có thể làm phía client chậm ngay cả khi thời gian thực thi lệnh mà `SLOWLOG` ghi nhận không quá cao; `SLOWLOG` không tính thời gian mạng I/O để gửi phản hồi. Việc tạo dữ liệu phản hồi vẫn có thể tiêu tốn CPU trên Redis.

Một số câu lệnh để kiểm tra **key đã biết** trong môi trường được phép quan sát:

```redis
TYPE order:items
HLEN order:items
MEMORY USAGE order:items

TYPE job:queue
LLEN job:queue
```

Các lệnh đọc cũng có chi phí, đặc biệt trên dữ liệu lớn hoặc khi đo bộ nhớ; nên dùng có chọn lọc thay vì quét liên tục mọi key trên hệ thống đang chịu tải.

### 3.3. Tác động của transaction, script và các tác vụ hệ thống

- Một khối lệnh trong `MULTI`/`EXEC` được thực hiện liên tiếp theo tính chất nguyên tử của transaction. Nếu khối xử lý dài, các client khác phải đợi phần thực thi đó.
- Lua script (`EVAL`, `EVALSHA`) và Redis Functions được thực thi nguyên tử đối với các lệnh khác. Vòng lặp lớn hoặc thao tác quá nhiều phần tử trong script có thể làm toàn server tăng độ trễ. Không dựa vào timeout phía client để coi script đã dừng: client timeout không đồng nghĩa lệnh phía Redis đã bị hủy.
- `SAVE` là thao tác lưu snapshot đồng bộ và có thể giữ server trong quá trình thực hiện; trong thực tế vận hành thường ưu tiên cơ chế nền như `BGSAVE` khi phù hợp.
- Dù thực thi lưu bền ở nền, các sự kiện như `fork`, áp lực bộ nhớ, page fault, AOF/fsync, xóa/expire nhiều dữ liệu hoặc contention CPU vẫn có thể khiến độ trễ tăng. Các nguyên nhân này cần quan sát bằng chỉ số hệ thống và latency monitoring, vì chúng có thể không xuất hiện dưới dạng một lệnh chậm trong `SLOWLOG`.

## 4. “Blocking command” không đồng nghĩa khóa cả Redis

### 4.1. Redis xử lý kết nối đang chờ như thế nào?

Một số lệnh được thiết kế để đợi khi chưa có dữ liệu. Ví dụ:

```redis
BLPOP queue:email 5
XREAD BLOCK 5000 STREAMS stream:events $
```

- `BLPOP queue:email 5` đợi tối đa **5 giây** để lấy phần tử bên trái của list; nếu hết thời gian mà không có dữ liệu, kết quả là nil.
- `XREAD BLOCK 5000 ...` đợi tối đa **5.000 mili giây** để có entry mới; nếu hết thời gian không có entry phù hợp, trả về nil. Ký hiệu `$` chỉ nên dùng có chủ ý khi bắt đầu đọc các entry mới, vì có thể bỏ qua dữ liệu đã tồn tại.

Nếu chưa thỏa điều kiện, Redis đánh dấu **client đó** đang bị chặn, đưa nó vào cơ chế chờ và tiếp tục xử lý lệnh của client khác. Khi dữ liệu xuất hiện, Redis đánh thức client phù hợp để hoàn thành thao tác. Không có một lệnh `BLPOP` nào bận quay CPU suốt 5 giây để chờ dữ liệu.

```mermaid
sequenceDiagram
    participant W as Client A (worker)
    participant R as Redis
    participant B as Client B (API)
    W->>R: BLPOP queue:email 5
    Note over R,W: A chờ dữ liệu; Redis vẫn phục vụ client khác
    B->>R: PING
    R-->>B: PONG
    B->>R: LPUSH queue:email job-42
    R-->>B: Số phần tử hiện có
    R-->>W: queue:email, job-42
```

Một số lệnh có kiểu chờ tương tự gồm `BRPOP`, `BLMOVE`, `BZPOPMIN`, `BZPOPMAX`, `BLMPOP`, `BZMPOP`, `XREAD BLOCK`, `XREADGROUP BLOCK`. `WAIT` và `WAITAOF` (khi phiên bản Redis hỗ trợ) cũng có thể khiến **kết nối gọi lệnh** phải đợi xác nhận hoặc hết thời hạn, trong khi Redis vẫn phục vụ các kết nối khác. Cơ chế và tính năng cụ thể phụ thuộc phiên bản Redis.

**Phân biệt timeout:** thời gian chờ của `BLPOP` dùng đơn vị **giây**, còn tham số `BLOCK` của `XREAD`/`XREADGROUP` dùng **mili giây**. Giá trị `0` trong các lệnh chờ này thường biểu thị đợi vô hạn; cần chủ động xác định cách worker dừng khi triển khai.

### 4.2. Bảng đối chiếu hai loại “chặn”

| Tình huống | Luồng thực thi lệnh có bị giữ? | Ảnh hưởng chính |
|---|---|---|
| `EVAL` duyệt rất nhiều dữ liệu trong 400 ms | Có, trong khoảng script thực thi | Các client khác chờ đến lượt; tail latency tăng |
| `KEYS *` quét keyspace lớn | Có, trong quá trình duyệt | Các thao tác khác bị trì hoãn |
| `BLPOP queue:email 5` khi queue rỗng | Không, Redis đưa client vào trạng thái chờ | Kết nối gọi `BLPOP` chưa trả về |
| `XREADGROUP ... BLOCK 5000` khi chưa có entry | Không, client đang đợi entry thích hợp | Giữ một yêu cầu đọc trên kết nối của consumer |
| Lời gọi Java chờ lấy connection từ pool | Không nhất thiết | Thread/request ứng dụng đợi pool, có thể timeout |

### 4.3. Khi lệnh chờ làm ứng dụng chậm dù Redis vẫn khỏe

Giả sử Java API và background worker dùng chung pool chỉ có 8 kết nối. Tám worker gọi `BLPOP` với thời gian chờ rất dài và chiếm cả tám connection. API muốn `GET session:123` không lấy được connection trống; request có thể timeout mặc dù Redis vẫn phản hồi ngay cho những client **có kết nối riêng**.

Đây là **cạn connection pool ở phía ứng dụng**, không phải Redis bị chặn toàn cục.

Cách tổ chức thường dùng:

- Dành connection hoặc pool riêng cho các worker sử dụng lệnh chờ; dành pool khác cho đường xử lý API thông thường.
- Giới hạn số consumer và kích thước pool tương ứng, theo dõi số connection đang được mượn và thời gian chờ lấy connection.
- Dùng timeout hữu hạn và quy trình dừng worker rõ ràng; chú ý luồng retry và xử lý lỗi mạng.
- Với luồng công việc cần lưu trạng thái xử lý và xác nhận hoàn thành, cân nhắc Redis Streams với consumer group (`XREADGROUP`, `XACK`) thay vì giả định pop khỏi list đồng nghĩa xử lý thành công.

Ví dụ Java dùng Jedis với một pool **dành riêng cho worker** (giả sử `blockingPool` đã được cấu hình trước):

```java
// Chạy trong worker, không chiếm connection phục vụ HTTP request.
try (Jedis jedis = blockingPool.getResource()) {
    // Jedis nhận timeout theo giây; trả null nếu hết thời gian chờ.
    List<String> item = jedis.blpop(5, "queue:email");
    if (item != null) {
        String queueName = item.get(0);
        String payload = item.get(1);
        processJob(queueName, payload);
    }
}
```

Đây là đoạn minh họa cách dùng pool, cần bổ sung xử lý lỗi và cơ chế xác nhận công việc cho hệ thống thực tế. Với list pop thông thường, phần tử đã rời queue trước khi `processJob` hoàn thành; nếu worker chết, công việc có thể thất lạc. Tùy yêu cầu có thể dùng thiết kế queue tin cậy hoặc Streams với ack.

## 5. Chẩn đoán lệnh chậm và độ trễ

### 5.1. Đọc `SLOWLOG` theo đúng ý nghĩa

`SLOWLOG` ghi lại lệnh có **thời gian thực thi phía Redis** vượt ngưỡng cấu hình. Đơn vị ngưỡng và thời lượng trong slow log là **micro giây (µs)**; slow log không tính thời gian chờ socket hay truyền phản hồi qua mạng.

```redis
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
SLOWLOG LEN
SLOWLOG GET 10
```

Ví dụ, ngưỡng `10000` tương ứng **10 ms**, không phải 10.000 ms. `SLOWLOG GET` trả bản ghi gồm mã, timestamp, thời lượng thực thi, lệnh và (tùy phiên bản) thông tin client. Nội dung đối số trong log có thể bị cắt ngắn để giới hạn kích thước.

Chỉ thay đổi `slowlog-log-slower-than` hoặc `slowlog-max-len` khi có quyền vận hành và đã đánh giá tải cũng như chính sách cấu hình. Giá trị `0` ghi nhận tất cả lệnh, có thể gây thêm chi phí quan sát; giá trị `-1` vô hiệu việc ghi slow log. `SLOWLOG RESET` xóa lịch sử hiện có nên không dùng khi đang điều tra nếu chưa lưu bằng chứng cần thiết.

**Giới hạn quan trọng:** Nếu ứng dụng mất 200 ms nhưng `SLOWLOG` chỉ thấy lệnh 1 ms, không thể kết luận Redis vô can. Request có thể chờ **trước khi lệnh được thực thi**, hoặc mất thời gian ở mạng, pool, I/O, truyền phản hồi và hệ điều hành.

### 5.2. Kết hợp chỉ số server và client

```redis
INFO clients
INFO commandstats
INFO stats
INFO persistence
CLIENT LIST
```

Quan sát theo cửa sổ thời gian tương ứng với lúc độ trễ tăng:

| Nguồn | Chỉ số / dấu hiệu | Câu hỏi cần trả lời |
|---|---|---|
| `INFO commandstats` | `calls`, `usec`, `usec_per_call` của từng `cmdstat_*` | Nhóm lệnh nào đang tiêu tốn thời gian thực thi? |
| `INFO clients` | `connected_clients`, `blocked_clients` | Có bao nhiêu kết nối; bao nhiêu client chủ động đợi lệnh blocking? |
| `CLIENT LIST` | `cmd`, `flags`, tuổi kết nối, bộ đệm | Những client nào đang đợi; có client nhận phản hồi chậm không? |
| `INFO stats` | throughput, `evicted_keys`, `expired_keys` | Có tải tăng đột ngột, eviction hoặc nhiều key hết hạn? |
| `INFO persistence` | trạng thái RDB/AOF | Độ trễ có trùng thời điểm thao tác lưu bền không? |
| Hệ điều hành / nền tảng | CPU, memory pressure, I/O, network | Có nghẽn hạ tầng bên dưới Redis không? |
| Ứng dụng Java | thời gian chờ pool, timeout, p95/p99, số connection đang bận | Vấn đề nằm trước lệnh, khi gọi lệnh hay sau phản hồi? |

Chú ý: `blocked_clients` cao **không tự nó là báo động**. Một hệ thống có nhiều consumer đang chờ `XREADGROUP BLOCK` có thể hoạt động bình thường. Cần đối chiếu với mục đích kết nối, độ trễ lệnh khác, giới hạn client và tình trạng pool. `CLIENT LIST` có thể trả dữ liệu dài và cần quyền truy cập phù hợp; tránh gọi với tần suất cao khi số kết nối rất lớn.

### 5.3. Quan sát latency spike

Redis cung cấp các công cụ quan sát độ trễ, ví dụ:

```redis
CONFIG GET latency-monitor-threshold
LATENCY LATEST
LATENCY DOCTOR
```

Latency monitor truyền thống chỉ thu thập các sự kiện khi ngưỡng `latency-monitor-threshold` được bật (đơn vị **mili giây**); cấu hình mặc định có thể để `0` tức tắt. `LATENCY DOCTOR` hữu ích khi đã có dữ liệu sự kiện. Ngoài ra có thể dùng `redis-cli --latency` để đo vòng khứ hồi từ một vị trí client, rồi so sánh với số liệu từ ứng dụng. Vòng khứ hồi này bao gồm mạng và xếp hàng, nên không tương đương thời gian thực thi lệnh.

Không dùng `MONITOR` như công cụ theo dõi liên tục trên production: nó có thể tạo thêm tải đáng kể và có khả năng hiển thị dữ liệu lệnh nhạy cảm. Nếu phải dùng để điều tra, chỉ bật trong phạm vi, thời gian và môi trường được kiểm soát.

## 6. Hướng xử lý theo nguyên nhân

### 6.1. Thay thao tác toàn bộ bằng thao tác chia đợt

Thay vì quét toàn bộ keyspace trong một lệnh:

```redis
# Tránh trên keyspace lớn đang phục vụ production:
KEYS cache:product:*

# Trả về một cursor và một nhóm key để tiếp tục duyệt:
SCAN 0 MATCH cache:product:* COUNT 100
```

Lặp lại `SCAN` với cursor được trả về cho tới khi cursor là `0`. `COUNT 100` chỉ là **gợi ý khối lượng công việc**, không bảo đảm trả đúng 100 key hay giới hạn cứng thời gian chạy. Các lệnh `SCAN`/`HSCAN`/`SSCAN`/`ZSCAN` có thể trả kết quả lặp; dữ liệu đang thay đổi trong lúc quét không tạo ra một ảnh chụp nhất quán. Bên dùng phải xử lý trùng lặp và chấp nhận tính chất duyệt dần.

Đối với phản hồi lớn, chỉ lấy trường/phạm vi cần thiết, giới hạn kích thước mỗi trang và đặt giới hạn dữ liệu hợp lý ngay từ thiết kế. Tổng công việc vẫn có thể là O(N), nhưng chia đợt giúp Redis có cơ hội phục vụ các kết nối khác giữa các lệnh nhỏ.

### 6.2. Tránh giải phóng đối tượng lớn đồng bộ khi có thể

```redis
# DEL có thể làm phát sinh chi phí giải phóng bộ nhớ trên đường thực thi lệnh:
DEL cache:large-object

# UNLINK tách key ra khỏi keyspace và giải phóng bộ nhớ phù hợp ở nền:
UNLINK cache:large-object
```

`UNLINK` thường giúp giảm thời gian chặn do giải phóng giá trị lớn, nhưng không có nghĩa mọi phần công việc đều diễn ra tức thời hoặc chi phí bộ nhớ/CPU biến mất. Nếu xóa nhiều key, vẫn nên chia lô và điều tiết tốc độ; không chạy hai lệnh ví dụ trên cùng key để đo hiệu năng vì sau lệnh thứ nhất key đã không còn.

### 6.3. Rút ngắn công việc nguyên tử

Nếu một Lua script xử lý hàng trăm nghìn phần tử, kiểm tra phần nào thực sự cần nguyên tử. Có thể thiết kế lại dữ liệu, di chuyển xử lý nặng sang ứng dụng, hoặc chia công việc thành nhiều lần gọi ngắn **khi chấp nhận được thay đổi về tính nguyên tử và cạnh tranh dữ liệu**. Tương tự, tránh transaction chứa quá nhiều lệnh; pipeline giúp giảm round trip nhưng pipeline quá lớn cũng có thể tạo tải và bộ đệm đáng kể.

### 6.4. Quản lý tải và ranh giới giữa các kết nối

- Tách pool dành cho thao tác blocking khỏi pool yêu cầu thông thường; đo thời gian chờ lấy connection.
- Giới hạn kích thước dữ liệu và số lượng phần tử trên mỗi key bằng chính sách lưu trữ/TTL và mô hình key phù hợp.
- Tránh đồng loạt hết hạn một lượng key rất lớn tại cùng một thời điểm nếu có thể phân tán TTL hợp lý; quan sát eviction và expiration.
- Theo dõi cả **latency p95/p99** lẫn thông lượng; tốc độ trung bình tốt vẫn có thể che giấu các đợt nghẽn kéo dài.
- Kiểm tra các tác vụ nền, tài nguyên máy chủ và phân bố tải trước khi vội kết luận nguyên nhân chỉ do một lệnh.

## 7. Hai tình huống thực hành

### Tình huống A: `BLPOP` đang chờ nhưng `PING` vẫn chạy

Thực hiện trong một Redis **dùng để học tập**, với hai cửa sổ `redis-cli` và queue riêng `lesson:arch005:queue`.

**Cửa sổ A:**

```redis
BLPOP lesson:arch005:queue 10
```

Khi queue rỗng, A sẽ đợi tối đa 10 giây. Trong lúc A còn đợi, chạy ở **cửa sổ B**:

```redis
PING
LPUSH lesson:arch005:queue job-42
```

Quan sát kỳ vọng:

1. `PING` ở B trả `PONG` ngay khi Redis có thể phục vụ lệnh đó, dù A chưa nhận kết quả.
2. `LPUSH` đánh thức A; A nhận tên list và phần tử `job-42`.
3. Nếu A hết timeout trước khi B `LPUSH`, A nhận nil. Khi đó phần tử mới được đẩy vào sẽ ở lại list cho lần đọc tiếp theo.

Nếu muốn xem trạng thái trong lúc A đang chờ, ở B chạy `INFO clients` để quan sát `blocked_clients`. Giá trị này cũng bao gồm các client blocking khác nếu môi trường có nhiều người sử dụng.

### Tình huống B: request `GET` chậm khi có một lệnh đắt tiền

Giả sử hệ thống có hai biểu đồ đồng thời: `SLOWLOG` xuất hiện các lệnh `HGETALL` trên một hash rất lớn, còn API báo p99 của các yêu cầu `GET` đơn giản tăng mạnh đúng thời điểm đó. Có thể kiểm tra theo trình tự:

1. Đối chiếu thời điểm, thời lượng trong `SLOWLOG`, `INFO commandstats` và phân bố latency của API. Chỉ có tương quan thời gian chưa đủ kết luận nhân quả.
2. Dùng `HLEN` và kích thước phản hồi để đánh giá hash có quá lớn so với nhu cầu truy vấn hay không; xác minh có client nào đang yêu cầu toàn bộ dữ liệu.
3. Thử lấy đúng field bằng `HGET`, hoặc chia dữ liệu và dùng `HSCAN` khi cần duyệt, trên môi trường thử nghiệm có tập dữ liệu tương đương.
4. Đo lại p95/p99 và khối lượng dữ liệu truyền qua mạng. Kỳ vọng: các khoảng chờ do `HGETALL` giảm, đồng thời tránh tạo phản hồi quá lớn.

Nếu `SLOWLOG` không có lệnh chậm nhưng các request vẫn cao, chuyển hướng điều tra sang pool kết nối, network, event latency, hoạt động lưu bền hoặc hạ tầng. Đừng mặc định mọi độ trễ đều cần giải bằng `SCAN`.

## 8. Quy trình kiểm tra nhanh khi gặp sự cố

```mermaid
flowchart TD
    A[API hoặc Redis p99 tăng] --> B{SLOWLOG có lệnh thực thi lâu?}
    B -- Có --> C[Xác định loại lệnh, kích thước key và tần suất]
    C --> D[Giảm chi phí từng lệnh, giới hạn dữ liệu, chia đợt]
    B -- Không rõ / Không --> E{Client đang chờ pool hay lệnh blocking?}
    E -- Có --> F[Đối chiếu INFO clients và metric pool; tách pool, chỉnh timeout]
    E -- Không --> G[Kiểm tra latency events, network, I/O, CPU, persistence]
    D --> H[Đo lại p95/p99 và throughput]
    F --> H
    G --> H
```

Một chẩn đoán hữu ích phải chỉ ra **điểm chờ nằm ở đâu**, **client nào bị ảnh hưởng** và **thay đổi nào làm độ trễ giảm sau khi đo lại**. `KEYS`, script dài hoặc xóa big key có thể tạo hiện tượng các kết nối cùng chậm; `BLPOP` và `XREAD BLOCK` chủ yếu giữ kết nối gọi lệnh trong trạng thái chờ. Hiểu chính xác ranh giới này giúp thiết kế Redis và pool kết nối Java ổn định khi số client tăng.

## 9. Tự kiểm tra hiểu biết

1. Một API báo `GET` mất 250 ms nhưng `SLOWLOG` không ghi `GET` chậm. Hãy nêu ít nhất ba thành phần khác có thể làm tăng thời gian phản hồi.
2. Tại sao 100 worker chờ `XREADGROUP BLOCK` không đủ chứng minh Redis đã bị nghẽn? Những số liệu nào giúp xác minh?
3. Khi thay `KEYS` bằng `SCAN`, điều gì được cải thiện và những giới hạn nào về trùng lặp, độ nhất quán và tổng công việc vẫn còn?
4. Vì sao không nên chia một transaction hoặc Lua script thành nhiều đợt nếu nghiệp vụ yêu cầu tất cả thay đổi phải nguyên tử?
5. Nếu tám worker `BLPOP` cùng chờ và pool Redis có đúng tám connection, vì sao API `GET` có thể timeout dù server vẫn khỏe? Đề xuất cách cô lập pool kết nối.

**Ghi nhớ:** chậm trên **luồng thực thi lệnh Redis**, chờ **dữ liệu trên một kết nối**, và chờ **connection ở ứng dụng** là ba vấn đề khác nhau. Phép đo và cách khắc phục phải tương ứng với đúng vị trí phát sinh độ trễ.
