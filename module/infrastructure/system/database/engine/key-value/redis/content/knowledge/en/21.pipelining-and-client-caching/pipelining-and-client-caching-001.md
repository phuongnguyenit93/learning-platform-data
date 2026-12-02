# Độ trễ mạng và lý do sử dụng pipeline trong Redis

Redis thường thực thi những lệnh nhỏ như GET, SET, HGET hoặc INCR rất nhanh. Tuy nhiên, một dịch vụ Java gửi hàng nghìn lệnh Redis theo cách **gửi một lệnh, đợi phản hồi, rồi mới gửi lệnh tiếp theo** vẫn có thể chậm. Nguyên nhân không nhất thiết là CPU Redis mà thường là **round-trip time (RTT)** và thời gian chờ giữa client với server.

**Redis pipelining** cho phép gửi nhiều command qua một connection **trước khi chờ nhận reply của từng command**. Server vẫn xử lý các lệnh, trả các kết quả tương ứng, còn client phải đọc và kiểm tra các reply. Pipeline thường cải thiện **throughput**, nhất là khi có nhiều thao tác nhỏ và RTT đáng kể, nhưng không tự tạo tính nguyên tử, không làm lệnh nặng chạy nhanh hơn và không loại bỏ nhu cầu kiểm soát lỗi.

Bài thuộc chương **Pipeline và cache máy khách** của module Redis, liên hệ với thiết kế key, cache, giao dịch, Redis Cluster, client Java, chẩn đoán hiệu năng và độ tin cậy của thao tác ghi.

## 1. Những khái niệm cần phân biệt

| Thuật ngữ | Ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| **RTT** | Thời gian một lượt yêu cầu/đáp ứng đi qua đường mạng | Bao gồm phần đi và về, không chỉ thời gian server chạy lệnh |
| **Network latency** | Độ trễ trên đường truyền | Có thể biến động do proxy, TLS, congestion, mạng giữa vùng |
| **Bandwidth** | Lượng dữ liệu có thể truyền mỗi giây | Bandwidth cao không xóa RTT |
| **Server execution time** | Thời gian Redis thực thi lệnh | Khác thời gian mà Java nhìn thấy |
| **End-to-end latency** | Thời gian xử lý request quan sát tại ứng dụng | Bao gồm xếp hàng, mạng, Redis, parse và business logic |
| **Throughput** | Số thao tác hoàn tất trong một đơn vị thời gian | Thường đo operations/second |
| **Concurrency** | Số công việc cùng đang chờ hoặc xử lý | Không đồng nhất với số Redis command chạy CPU song song |
| **Pipeline depth** | Số command có thể đang chờ reply | Cần giới hạn để tránh quá tải |
| **Batch size** | Số command được gom thành một nhóm flush/await | Không nhất thiết đúng bằng số TCP packet |

**Pipeline là tối ưu cách sử dụng mạng và I/O**, không phải thuật toán tăng tốc bản thân một command.

## 2. Một request Redis đi qua những thành phần nào?

~~~mermaid
flowchart LR
    A["Service Java"] --> B["Serialize RESP, gửi TCP"]
    B --> C["Network, proxy, TLS"]
    C --> D["Redis đọc và parse"]
    D --> E["Redis thực thi command"]
    E --> F["Encode response"]
    F --> G["Network trả reply"]
    G --> H["Java decode và xử lý"]
~~~

Có thể mô hình hóa thời gian một request đơn giản:

\[
T_{\mathrm{request}}\approx T_{\mathrm{clientQueue}}+RTT+T_{\mathrm{server}}+T_{\mathrm{serialization}}
\]

Mô hình này để hình dung nguyên nhân, không phải công thức chính xác cho mọi driver và hệ điều hành. Thực tế còn có kernel buffers, packet loss, congestion control, scheduler, GC, socket pool và nhiều thao tác chồng lấn.

Giả sử số liệu **chỉ để minh họa**:

| Thành phần | Thời gian |
| --- | ---: |
| RTT giữa pod Java và Redis | 2 ms |
| Một GET nhỏ được server xử lý | 0,04 ms |
| Chi phí khác | Tạm bỏ qua |
| Tổng mỗi lần gọi đồng bộ | Khoảng 2,04 ms |

Redis thực thi GET chỉ mất một phần rất nhỏ của tổng thời gian. Vì vậy tối ưu thêm vài microsecond trong command có thể kém hiệu quả hơn việc giảm số lần **Java phải đợi một RTT hoàn chỉnh**.

### 2.1. RTT và bandwidth không giống nhau

Mạng 10 Gbit/s vẫn có thể có RTT vài mili giây khi đi qua nhiều lớp hạ tầng. Nếu client chỉ gửi **một command đang chờ**, kết nối có thể không tận dụng hết bandwidth.

Ngược lại, pipeline có thể đã loại bỏ hầu hết thời gian chờ nhưng vẫn không nhanh hơn nếu reply rất lớn và network bandwidth đã bão hòa.

### 2.2. Thời gian Redis server và thời gian Java không giống nhau

Redis SLOWLOG và latency metric phía server không đo toàn bộ thời gian mạng và queueing ở client. Nếu SLOWLOG ít lệnh chậm nhưng API mất nhiều mili giây, hãy kiểm tra **số round trip, kết nối và phía Java** trước khi kết luận Redis cần thêm CPU.

## 3. Vòng lặp đồng bộ và chi phí RTT lặp lại

Ví dụ Java muốn đọc 1.000 key:

~~~java
for (String key : keys) {
    String value = redis.opsForValue().get(key);
    handle(key, value);
}
~~~

Với API đồng bộ kiểu này, Java thường **chờ reply GET key1** trước khi gọi GET key2.

~~~text
Client                           Redis
GET key1 ------------------------>
        <------------------------ value1
GET key2 ------------------------>
        <------------------------ value2
GET key3 ------------------------>
        <------------------------ value3
...
GET key1000 --------------------->
        <------------------------ value1000
~~~

Với N command, RTT gần như cố định và thời gian server xử lý mỗi command là S:

\[
T_{\mathrm{seq}}\approx N(RTT+S)
\]

Với **N = 1.000**, **RTT = 2 ms**, **S = 0,04 ms**:

\[
T_{\mathrm{seq}}\approx1000(2+0.04)=2040\text{ ms}
\]

Nghĩa là mất khoảng **2,04 giây** trong mô hình, dù server chỉ dành **40 ms** để thực thi các command.

Đây không phải dự đoán cố định cho Redis thật: client có thể mở nhiều connection, có caching, response khác nhau, tải thay đổi hoặc bước xử lý business logic riêng.

## 4. Pipeline thay đổi luồng giao tiếp thế nào?

Pipeline cho phép client **gửi nhiều command trước khi đợi reply**:

~~~text
Client                           Redis
GET key1 ------------------------>
GET key2 ------------------------>
GET key3 ------------------------>
GET key4 ------------------------>
...
GET key100 ---------------------->
        <------------------------ value1
        <------------------------ value2
        <------------------------ value3
...
        <------------------------ value100
~~~

Hình trên minh họa ý tưởng, không có nghĩa Redis phải đợi nhận đủ 100 command mới bắt đầu xử lý. Reply có thể đến trong khi client vẫn gửi thêm command.

Các đặc điểm:

1. Client có thể có nhiều **in-flight commands** trên một connection.
2. Redis vẫn xử lý command theo giao thức của connection và tạo reply tương ứng.
3. Client phải đọc đúng reply và gắn chúng với command đã gửi.
4. Pipeline giảm những lần **chờ một RTT trước khi gửi command kế tiếp**.
5. Tổng số command server cần xử lý về cơ bản **không giảm** chỉ nhờ pipeline.

### 4.1. Pipeline không bảo đảm một TCP packet

TCP là byte stream; lệnh có thể bị chia vào nhiều packet hoặc gộp nhiều lệnh vào một packet. Pipelining là quyết định **không block ứng dụng sau mỗi command**, không phải quy tắc một batch luôn nằm trong một packet.

Việc giảm số syscall hoặc số packet trong một số client là lợi ích có thể xuất hiện, nhưng không phải một cam kết giao thức.

### 4.2. Một GET vẫn có một reply

Pipeline 100 GET thường tạo **100 phản hồi**. Điều này khác **MGET**, vốn là một command đa key trả về danh sách kết quả trong một phản hồi.

## 5. Ước lượng lợi ích theo độ sâu batch

Nếu N command được chia thành các batch B command và ứng dụng đợi nhận kết quả mỗi batch trước khi gửi batch kế tiếp:

\[
T_{\mathrm{pipe}}\approx
\left\lceil\frac{N}{B}\right\rceil RTT+
N S+
T_{\mathrm{transfer}}+
T_{\mathrm{client}}
\]

Trong đó:

- \(B\): số command mỗi batch.
- \(S\): thời gian server thực thi mỗi command.
- \(T_{\mathrm{transfer}}\): thời gian truyền bytes thực tế.
- \(T_{\mathrm{client}}\): serialize, decode, queueing và ghép kết quả.

Công thức chỉ cho thấy **phần chờ RTT bị giảm**; Redis có thể xử lý và network có thể truyền song song một phần nên không xem nó là phép đo chính xác.

Giả sử:

~~~text
N = 1000
B = 100
RTT = 2 ms
S = 0.04 ms
~~~

Ước lượng bỏ qua overhead:

\[
T_{\mathrm{pipe}}\approx10\times2+1000\times0.04=60\text{ ms}
\]

So với 2.040 ms tuần tự, sự khác biệt chủ yếu đến từ việc không chờ **1.000 round trip**.

**Không kết luận mọi pipeline nhanh hơn 34 lần.** Khi Redis CPU, bandwidth, client parsing hoặc output buffering trở thành giới hạn mới, tốc độ có thể thấp hơn đáng kể.

## 6. Throughput không đồng nghĩa latency từng request

Một batch lớn có thể giúp hoàn thành nhiều operation mỗi giây, nhưng một lệnh vào đầu batch có thể đợi lâu **trước khi client quyết định flush**.

Ví dụ hệ thống chỉ có 20 command/giây nhưng code đợi gom đủ 500 command. Nếu không có timeout flush, request đầu có thể phải chờ rất lâu dù Redis rảnh.

Một cơ chế batch cần có **hai điều kiện flush**:

- Đạt số command tối đa, ví dụ 64.
- Hoặc đạt thời gian đợi tối đa, ví dụ 2 ms.

Các giá trị là **chỉ số minh họa**, cần điều chỉnh theo SLA và workload.

### 6.1. Nhìn cả latency p99

| Metric | Mục đích |
| --- | --- |
| Operations/second | Throughput của Redis commands |
| End-to-end p50/p95/p99 | Trải nghiệm thực của API |
| Queue delay trước flush | Thời gian request nằm trong batch queue |
| In-flight commands | Tải đang chờ phản hồi |
| Batch size / bytes | Kích thước workload mỗi flush |
| Redis CPU/memory | Khả năng tiếp nhận tải |
| Connection pool wait | Thời gian chờ connection |

Nếu throughput tăng 3 lần nhưng p99 vượt deadline, cấu hình pipeline có thể **không đạt mục tiêu sản phẩm**.

## 7. Pipeline không phải MULTI/EXEC

| Đặc tính | **Pipeline** | **MULTI/EXEC** |
| --- | --- | --- |
| Mục tiêu | Tránh RTT lặp, tăng throughput | Thực thi transaction gồm các command được QUEUED |
| Atomicity | Không có chỉ vì pipeline | EXEC thực thi các command liên tiếp theo semantics Redis |
| Client khác có thể xen lệnh? | Có thể, giữa các command | Không xen vào chuỗi lệnh thực thi bởi EXEC |
| Lỗi một lệnh | Lệnh khác vẫn có thể chạy | Runtime error cũng không rollback các lệnh thành công |
| Cần cùng connection | Để giữ mapping replies và trạng thái client | Để giữ trạng thái transaction |
| Retry sau mất reply | Có thể có nhiều command bất định | Có thể không biết EXEC đã thực thi |

Ví dụ gửi trong pipeline:

~~~redis
SET lab:p:counter 0
INCR lab:p:counter
GET lab:p:counter
~~~

Redis nhận và xử lý theo thứ tự trên connection đó, nhưng **client khác có thể ghi vào lab:p:counter giữa các command**. Pipeline không tạo một snapshot nguyên tử.

Nếu cần logic optimistic locking, dùng **WATCH/MULTI/EXEC**, một script hoặc data model phù hợp. Không chọn pipeline làm biện pháp chống lost update.

### 7.1. Pipeline có thể kết hợp với transaction

Có thể gửi MULTI, những lệnh QUEUED và EXEC mà không đợi từng reply riêng. Khi ấy:

- **MULTI/EXEC** tạo ngữ nghĩa transaction.
- **Pipeline** giảm overhead mạng khi gửi chuỗi command.

Kết hợp không làm mất các rủi ro của EXEC: nếu connection rớt sau khi cố gửi EXEC và client không nhận reply, trạng thái thực thi có thể **không xác định**.

## 8. Pipeline khác MGET, MSET và lệnh batch chuyên dụng

Nếu Redis đã có command multi-key/multi-field phù hợp, hãy cân nhắc nó trước khi tạo một pipeline gồm hàng trăm command riêng.

### 8.1. MGET so với pipeline nhiều GET

~~~redis
MGET profile:1:name profile:2:name profile:3:name
~~~

So sánh:

~~~text
Pipeline:
  GET profile:1:name
  GET profile:2:name
  GET profile:3:name

Một command:
  MGET profile:1:name profile:2:name profile:3:name
~~~

MGET chỉ có một command dispatch và một kết quả tổng hợp, giảm chi phí protocol so với nhiều GET. Nhưng MGET phù hợp với **String keys**, không truy cập một field tùy ý của nhiều Hash khác nhau.

Trên Redis Cluster, **multi-key command** thường có ràng buộc cùng hash slot. Pipeline các GET single-key có thể xử lý nhiều slot nếu **cluster-aware client** định tuyến đến node đúng.

### 8.2. MSET khác pipeline các SET

~~~redis
MSET cache:user:1 Alice cache:user:2 Bob
~~~

MSET có semantics ghi nhiều key của một command Redis. Pipeline nhiều SET **không mặc nhiên mang cùng atomicity** với MSET.

Nếu mỗi SET cần TTL riêng, điều kiện NX/XX riêng hoặc keys phân tán, pipeline có thể linh hoạt hơn; cần cân nhắc đúng key design và tính nhất quán.

### 8.3. HMGET qua nhiều Hash

Nếu mỗi user là một Hash, ứng dụng có thể pipeline:

~~~redis
HMGET user:1 name plan status
HMGET user:2 name plan status
HMGET user:3 name plan status
~~~

Đây là **ba command** được gửi liên tiếp mà không chờ từng reply. Một HMGET áp dụng cho **một Hash**, nên phù hợp khi mỗi record thuộc một key khác nhau.

Không chọn HGETALL nếu chỉ cần 3 trong 40 fields và payload thừa làm tăng network bytes.

## 9. RESP, thứ tự replies và lỗi từng command

Redis dùng **RESP (Redis Serialization Protocol)**. Trên một connection bình thường, các command được nhận theo thứ tự và replies được tương ứng với các command theo thứ tự đó.

~~~text
Command 1: SET lab:p:counter 0
Command 2: INCR lab:p:counter
Command 3: GET lab:p:counter

Reply 1: OK
Reply 2: 1
Reply 3: "1"
~~~

Mô tả này giả định không có thao tác đồng thời của client khác trên key. Với pipeline, thứ tự command trên một connection vẫn được bảo toàn, nhưng không ngăn client khác xen lệnh.

### 9.1. WRONGTYPE không rollback pipeline

Giả sử:

~~~bash
redis-cli SET lab:p:counter 0
redis-cli LPUSH lab:p:list item
~~~

Một pipeline gửi:

~~~text
INCR lab:p:counter    -> 1
INCR lab:p:list       -> WRONGTYPE
GET lab:p:counter     -> "1"
~~~

Dù INCR trên List lỗi, INCR counter trước đó đã thực thi và GET sau đó vẫn có thể trả kết quả.

**Không chỉ kiểm tra số command đã enqueue.** Ứng dụng cần xét **reply hoặc Future của từng command**, bao gồm lỗi Redis và timeout.

### 9.2. RESP3 push notifications

Một số khả năng như client-side caching/tracking hoặc subscription có thể tạo **push messages**. Driver hỗ trợ RESP3 cần tách những push messages khỏi replies của command thông thường.

Không tự viết parser cho connection có tracking rồi giả định mọi message đến luôn là reply của command kế tiếp.

## 10. Head-of-line blocking

Pipeline có thể chứa một command rất chậm:

~~~text
GET fast:1
EVAL script-costly ...
GET fast:2
GET fast:3
~~~

Những command đứng sau có thể phải chờ trong thứ tự xử lý/nhận replies trên connection; vì vậy p99 của GET có thể xấu dù GET rất nhẹ.

### 10.1. Tránh đưa blocking command vào pipeline nhanh

Những command như:

~~~redis
BLPOP queue:jobs 0
XREAD BLOCK 5000 STREAMS stream:events $
~~~

có thể giữ connection ở trạng thái block/chờ. **Không trộn chúng với pipeline GET/SET có deadline thấp** trên cùng connection.

Dùng connection hoặc pool riêng cho blocking workers, tránh để một consumer giữ socket phục vụ HTTP API.

### 10.2. Nhiều connection không tạo thêm CPU vô hạn

Concurrency và pipelining có thể giúp che RTT, nhưng Redis vẫn chịu giới hạn CPU, memory bandwidth, event loop, shard và network. Tăng hàng nghìn connection không phải cách thay thế thiết kế batch hợp lý.

## 11. Batch size, client buffer và backpressure

Client có thể gửi rất nhiều command trước khi đọc reply. Redis có thể phải giữ dữ liệu trong **output buffer**, còn Java giữ futures và kết quả. Nếu enqueue không giới hạn, RAM có thể tăng và network bị nghẽn.

Dấu hiệu:

- Redis memory hoặc output buffer tăng.
- Java heap/GC tăng.
- Tail latency xấu dần dù throughput cao.
- Socket timeout hoặc disconnect nhiều hơn.
- Một lần lỗi làm hàng nghìn write có trạng thái UNKNOWN.

### 11.1. Giới hạn nhiều chiều

| Ngưỡng | Ví dụ thử nghiệm |
| --- | --- |
| Command tối đa/batch | 64–256 |
| Bytes tối đa/batch | Do payload và RAM quyết định |
| Thời gian gom batch | Vài mili giây theo SLA |
| In-flight commands | Một mức trần có backpressure |
| Concurrent batch workers | Căn theo Redis CPU/connections |
| Timeout | Bao gồm network, server và xử lý reply |

Đây là **ví dụ chính sách**, không phải giới hạn được Redis khuyến nghị cho mọi hệ thống.

### 11.2. Luồng bounded pipeline

~~~text
repeat for each chunk (size <= maxBatch):
    acquire in-flight budget
    send commands without awaiting individually
    flush pending commands
    await and validate each reply
    release in-flight budget
~~~

Khi producer đẩy công việc nhanh hơn Redis xử lý, phải **áp backpressure hoặc rate limit**, không để queue tăng vô hạn.

### 11.3. Batch lớn không phải luôn tốt

Batch nhỏ hơn có thể giảm tail latency, memory và khả năng một lần reconnect ảnh hưởng đến quá nhiều commands. Nên benchmark nhiều batch depth thay vì dùng một con số cố định từ ví dụ.

## 12. Khi nào nên sử dụng pipeline?

| Workload | Pipeline phù hợp? | Lý do |
| --- | --- | --- |
| Ghi hàng trăm cache keys độc lập | Thường phù hợp | Giảm số lần chờ RTT |
| Đọc nhiều Hash bằng HMGET | Thường phù hợp | Mỗi Hash cần command riêng |
| Đọc vài String keys cùng slot | Cân nhắc MGET trước | Một command có thể rẻ hơn |
| Một request chỉ GET một key | Ít lợi ích | Không có chuỗi chờ RTT để giảm |
| Cập nhật nhiều số dư phụ thuộc nhau | Không dùng pipeline để đảm bảo đúng | Cần transaction/idempotency |
| Một Lua script nặng | Không giải quyết bottleneck | Server execution vẫn tốn CPU |
| XREADGROUP BLOCK liên tục | Kết nối riêng | Lệnh có thể block |
| Nhiều key qua Redis Cluster | Có điều kiện | Cần driver route theo hash slot |
| Dữ liệu nóng có thể cache tại client | Xem xét client-side caching | Cache hit có thể bỏ request Redis |

**Tình huống tốt nhất** là nhiều lệnh nhỏ, độc lập hoặc có thể kiểm soát từng reply, trên đường mạng có RTT đáng kể.

## 13. Benchmark với redis-benchmark -P

Redis có công cụ **redis-benchmark** cho phép thử pipeline depth.

Trên môi trường local/staging:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 \
  -n 100000 -c 1 -P 1 -t set,get -q

redis-benchmark -h 127.0.0.1 -p 6379 \
  -n 100000 -c 1 -P 16 -t set,get -q

redis-benchmark -h 127.0.0.1 -p 6379 \
  -n 100000 -c 1 -P 64 -t set,get -q
~~~

Giải thích:

- **-n 100000**: lượng request benchmark theo semantics công cụ.
- **-c 1**: một client đồng thời, giúp nhìn ảnh hưởng pipeline depth.
- **-P 1**: gần hành vi request/reply tuần tự.
- **-P 16**, **-P 64**: thử pipeline sâu hơn.
- **-t set,get**: chỉ chạy các benchmark SET và GET.
- **-q**: tóm tắt output.

Cú pháp/metric có thể thay đổi giữa phiên bản redis-benchmark; dùng **redis-benchmark --help** nếu bản cài đặt khác.

**Không chạy benchmark tải lớn trên production**. Các test có thể tạo/ghi key và tiêu thụ tài nguyên của Redis.

### 13.1. Đo từ đúng đường mạng

Trên máy ứng dụng hoặc một host có network path giống production:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 --latency
~~~

Các lệnh minh họa local Redis. Với triển khai thực tế, cần thay host/port và dùng phương thức xác thực/TLS phù hợp. **--latency** đo một số đặc tính phản hồi, không thay thế metric end-to-end của Java. Dừng phép đo lặp bằng Ctrl+C.

### 13.2. So sánh công bằng

Giữ ổn định:

1. Redis server, dataset và độ lớn value.
2. Số client -c.
3. Tổng số requests -n.
4. Đường mạng và tình trạng tải nền.
5. Kích thước command/reply.
6. Thời điểm warmup.
7. Ngân sách timeout và số lần lặp.

Đo throughput cùng p95/p99 nếu công cụ cung cấp. Nếu throughput đạt trần nhưng p99 tăng, đừng tiếp tục tăng pipeline depth.

### 13.3. Bảng minh họa, không phải phép đo thật

| Pipeline depth | RTT giả định | Throughput giả định | Nhận xét |
| ---: | ---: | ---: | --- |
| 1 | 2 ms | 450 ops/s | RTT chi phối |
| 16 | 2 ms | 4.800 ops/s | Ít chờ RTT hơn |
| 64 | 2 ms | 11.500 ops/s | CPU/network bắt đầu quan trọng |
| 512 | 2 ms | 12.000 ops/s | Thêm RAM/latency nhưng ít throughput |

Số liệu chỉ để tập phân tích xu hướng. Các phép đo thật phải được ghi từ môi trường thực tế, không sao chép bảng làm benchmark production.

## 14. Spring Data Redis: executePipelined

**StringRedisTemplate** có thể thực thi nhiều command trong một callback pipeline. Ví dụ đọc nhiều String keys:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class BatchProfileReader {
    private final StringRedisTemplate redis;

    public BatchProfileReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<String> getNames(List<String> keys) {
        if (keys == null || keys.isEmpty()) {
            return List.of();
        }
        if (keys.size() > 100) {
            throw new IllegalArgumentException("Batch too large");
        }

        List<Object> replies = redis.executePipelined(
            (RedisCallback<Object>) connection -> {
                for (String key : keys) {
                    byte[] encoded =
                        redis.getStringSerializer().serialize(key);
                    connection.stringCommands().get(encoded);
                }
                return null;
            }
        );

        if (replies.size() != keys.size()) {
            throw new IllegalStateException("Unexpected result count");
        }

        List<String> values = new ArrayList<>(replies.size());
        for (Object value : replies) {
            values.add(value == null ? null : (String) value);
        }
        return values;
    }
}
~~~

**Ý nghĩa đoạn code:**

- Callback gửi các GET mà không chờ một kết quả đồng bộ thông thường sau từng lệnh.
- **executePipelined** thu replies sau khi chạy callback, theo cơ chế của Spring Data Redis.
- Callback phải trả **null**; kết quả của pipeline nằm trong danh sách được trả về.
- StringRedisTemplate dùng serializer String phù hợp. Với RedisTemplate cấu hình khác, kiểu phản hồi cần được kiểm tra.
- GET key không tồn tại có thể trả null; cần map theo **vị trí key đầu vào**.
- Ngưỡng 100 là giới hạn minh họa của ứng dụng, không phải giới hạn Redis.

### 14.1. Không viết logic phụ thuộc GET ngay trong callback

Không giả định code dạng:

~~~text
pipeline:
    value = GET key
    if value == "ready":
        SET key next
~~~

có giá trị GET đồng bộ khả dụng ngay. Khi cần tính lệnh tiếp theo từ reply của lệnh trước, hãy tách thành pha đọc rồi quyết định, hoặc dùng một script/transaction phù hợp.

### 14.2. Batching nhiều HMGET

Có thể gửi nhiều HMGET trong callback pipeline để đọc những field đã chọn của nhiều Hash. Mỗi reply tương ứng với command đã gửi và chứa các field theo thứ tự yêu cầu; khi có lỗi/null, không tự dịch vị trí của các reply còn lại.

## 15. Lettuce async API và flushCommands

Lettuce hỗ trợ async Redis commands. **Gửi nhiều async commands trước khi await các Future** đã có thể tạo hiệu ứng pipelining theo cách driver xử lý I/O; không nhất thiết phải tắt auto-flush mới được gọi là pipeline.

Để minh họa một batch có kiểm soát:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

public final class LettuceBatchReader {

    public List<String> read(List<String> keys) throws Exception {
        if (keys == null || keys.isEmpty()) {
            return List.of();
        }
        if (keys.size() > 100) {
            throw new IllegalArgumentException("Batch too large");
        }

        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisAsyncCommands<String, String> cmd = connection.async();
            List<RedisFuture<String>> futures = new ArrayList<>();

            // Dedicated connection, không chia sẻ cho workflow khác.
            connection.setAutoFlushCommands(false);
            try {
                for (String key : keys) {
                    futures.add(cmd.get(key));
                }

                connection.flushCommands();

                List<String> values = new ArrayList<>();
                for (RedisFuture<String> future : futures) {
                    values.add(future.get(3, TimeUnit.SECONDS));
                }
                return values;
            } finally {
                connection.setAutoFlushCommands(true);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### 15.1. Những ràng buộc quan trọng

- Khi **auto-flush = false**, những command có thể được giữ lại cho tới **flushCommands()**.
- Nếu quên flush, Future có thể timeout dù Redis khỏe.
- **Không chia sẻ connection đang tắt auto-flush giữa các thread**; command của tác vụ khác có thể bị giữ ngoài ý muốn.
- Nếu batch timeout hoặc connection lỗi, không trả về pool một connection có trạng thái chưa được làm sạch.
- Mã ví dụ đóng connection sau batch để dễ hiểu; production nên quản lý vòng đời **RedisClient** và connection hiệu quả, không tạo RedisClient mới cho mỗi HTTP request.
- Không xem Future của command trước hoàn thành là bằng chứng mọi command sau đã chạy.

### 15.2. Vì sao synchronous loop không giống async pipeline?

~~~java
for (String key : keys) {
    String value = connection.sync().get(key);
}
~~~

Cách gọi đồng bộ trong loop thường chờ reply từng command. Với async, nếu enqueue tất cả lệnh rồi mới await, nhiều command có thể cùng đang chờ xử lý/response.

## 16. Pipeline write: lỗi mạng và retry

Pipeline ghi dữ liệu có rủi ro khác pipeline chỉ đọc.

~~~text
SET cache:1 value1
INCRBY metrics:orders 1
LPUSH queue:events event42
SET cache:2 value2
~~~

Nếu connection bị ngắt giữa batch:

- Một số command có thể đã thực thi.
- Một số command có thể chưa được Redis nhận.
- Một số reply có thể đã về tới client, phần còn lại bị mất.
- Pipeline không rollback các lệnh trước đó.
- Một command chưa nhận reply **không mặc nhiên thất bại**.

### 16.1. Phân loại reply từng command

~~~text
CONFIRMED_SUCCESS
CONFIRMED_ERROR
UNKNOWN
~~~

**UNKNOWN** nghĩa là không có đủ bằng chứng để khẳng định command đã chạy hay chưa.

| Command | Hệ quả nếu gửi lại |
| --- | --- |
| GET | Không tạo write, nhưng dữ liệu có thể đã thay đổi |
| SET cùng key và value | Trạng thái cuối thường giống; TTL và workflow cần kiểm tra |
| SADD cùng member | Tập không có member trùng |
| INCRBY | Có thể tăng thêm lần nữa |
| LPUSH/RPUSH | Có thể chèn phần tử trùng |
| XADD key * | Có thể tạo entry mới |
| ZINCRBY | Có thể cộng score thêm lần nữa |

### 16.2. Idempotency theo operation ID

Nếu batch chứa những thao tác non-idempotent, ứng dụng nên mang theo **operation ID** và có điểm xử lý dedup/idempotent hoặc nguồn sự thật giúp đối soát. Không chỉ đọc một marker riêng rồi retry các lệnh rời rạc vì có thể xảy ra race và lỗi giữa marker với hiệu ứng.

Nếu một request HTTP bị timeout nhưng Redis vẫn đang thực thi, retry ở gateway, service và driver có thể khiến thao tác bị gửi nhiều lần. Retry phải dựa trên **ngữ nghĩa của nghiệp vụ**, không chỉ exception.

## 17. Redis Cluster và pipeline nhiều hash slots

Trong Redis Cluster, mỗi key nằm trong một **hash slot**. Pipeline có nhiều lệnh single-key nhắm tới những slot khác nhau:

~~~redis
GET user:1:name
GET user:2:name
GET user:3:name
~~~

Những lệnh này có thể cần gửi đến các primary khác nhau. Một connection tới một node không tự thực thi toàn bộ lệnh ở các slot khác.

### 17.1. Client cluster-aware phải làm gì?

1. Xác định hash slot của từng key.
2. Gắn command vào connection đúng node.
3. Gửi pipeline theo từng connection/node.
4. Xử lý MOVED/ASK, topology refresh và reconnect.
5. Ghép kết quả về danh sách logic mà application mong đợi.
6. Chịu được tình huống một node lỗi trong khi node khác đã thực thi lệnh.

Khả năng cụ thể phụ thuộc Lettuce/Spring Data Redis hoặc driver Cluster đang dùng. Không tự coi mọi driver đều tái định tuyến pipeline thành công qua failover.

### 17.2. Multi-key commands khác single-key pipeline

MGET/MSET nhiều key và transaction đa key trên Cluster thường chịu ràng buộc **cùng hash slot**. Pipeline nhiều GET từng key có thể phân tán qua nodes nếu client được thiết kế phù hợp, nhưng **không thành một transaction cross-slot**.

Ví dụ hash tag:

~~~text
user:{tenant42}:1
user:{tenant42}:2
~~~

Cùng tag giúp hai key cùng slot, nhưng có thể gây hot shard. Không ép toàn bộ dữ liệu vào một slot chỉ để thuận tiện pipeline.

## 18. Client-side caching khác pipelining

Trong cùng chương, **pipeline** và **client-side caching** giải quyết hai vấn đề khác nhau.

| Cơ chế | Mục tiêu | Redis có nhận command không? |
| --- | --- | --- |
| Pipelining | Tránh chờ từng RTT | **Có**, mỗi command vẫn được gửi |
| MGET/MSET | Giảm số command, gom dữ liệu | Có, nhưng ít command hơn |
| Client-side caching | Trả lời ngay từ cache gần Java | **Không** nếu cache hit được dùng |
| Connection pooling | Tránh tạo connection lặp lại | Command vẫn được gửi |

Redis có **CLIENT TRACKING** trong những phiên bản phù hợp để hỗ trợ thông báo invalidation cho client-side caching. Cache tại client phải xử lý invalidation, thời gian sống, reconnect và consistency contract.

Một pipeline 100 GET vẫn gửi 100 GET tới Redis. Một client cache có 100% cache hit có thể tránh hoàn toàn các GET ấy, nhưng có nguy cơ dữ liệu stale nếu invalidation bị bỏ sót hoặc thiết kế không đúng.

### 18.1. Có thể kết hợp cả hai

Một API có thể:

1. Lookup cache cục bộ.
2. Thu thập các cache miss.
3. Gộp miss theo MGET hoặc pipeline GET.
4. Nhận reply, cập nhật cache cục bộ.
5. Xử lý invalidation/tracking để dữ liệu không bị stale ngoài ngưỡng cho phép.

Đừng dùng cache máy khách cho dữ liệu bảo mật hoặc số dư cực nhạy cảm chỉ vì benchmark cho thấy ít RTT hơn. Phải xác định yêu cầu **read-your-writes** và độ mới dữ liệu trước.

## 19. Runbook khi pipeline không nhanh như kỳ vọng

### 19.1. Đo từ phía ứng dụng

- Redis có cùng zone/region với Java không?
- RTT thật từ đúng pod/VM là bao nhiêu?
- Có TLS proxy, packet loss, NAT hoặc network congestion?
- Code có chờ từng sync GET/SET trong loop không?
- Đã dùng lệnh bulk phù hợp chưa?
- Batch queue delay và flush timeout có quá cao không?

### 19.2. Đo Redis

~~~bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
~~~

**SLOWLOG không đo toàn bộ network latency**, nên ít lệnh trong SLOWLOG chưa chứng minh ứng dụng không chậm do round trip hoặc connection pool.

### 19.3. Quan sát output buffers và memory

Nếu pipeline sâu, cần xem số connection, pending requests, memory phía Java, output buffer và network replies. Server có thể cần giữ rất nhiều reply trong khi client chưa đọc; không xem RAM tăng là vô hại chỉ vì Redis đang xử lý lệnh nhanh.

### 19.4. Không tăng batch một cách mù quáng

Nếu tăng depth 64 → 256 → 1024 mà throughput chỉ tăng ít nhưng p99, heap, timeout tăng mạnh, chọn depth nhỏ hơn. Cần benchmark trên workload tương tự production chứ không chỉ SET/GET key rất nhỏ trong localhost.

## 20. Case study: đọc 1.000 user profiles

Một API cần trả name, plan, status cho 1.000 user IDs. Mỗi user được lưu thành một Redis Hash.

### 20.1. Cách gọi tuần tự

~~~text
for each user:
    HMGET user:<id> name plan status
    wait response
~~~

Nếu RTT 2 ms, 1.000 lượt chờ mạng có thể chi phối tổng thời gian.

### 20.2. Thiết kế pipeline theo chunk

~~~text
validate 1000 user IDs
split into chunks of at most 100

for each chunk:
    enqueue HMGET for each user
    flush commands
    await and check all replies
    map replies by original user ID

return DTO list
~~~

Những trường hợp cần xử lý:

- Key không tồn tại: trường null theo contract.
- Hash thiếu plan/status: trả null/default có chủ đích.
- Một command lỗi: không đánh tráo reply của user khác.
- Một batch GET timeout: có thể retry read nếu chấp nhận dữ liệu biến đổi.
- Redis Cluster nhiều slot: cluster-aware routing.
- Deadline HTTP: giới hạn tổng độ trễ và số command in-flight.
- User ID không hợp lệ: validate namespace để không đọc key ngoài quyền.

### 20.3. Tối ưu theo dữ liệu thực

Nếu chỉ cần một String field trên nhiều key cùng slot, **MGET** có thể hiệu quả hơn. Nếu hầu hết user profiles được đọc nhiều lần và ít thay đổi, có thể thử client-side caching. Nếu thông tin cực nhạy cảm và liên tục thay đổi, cache local có thể không phù hợp.

Một giải pháp tốt phải cân bằng **throughput, latency, correctness, memory và security**.

## 21. Bài thực hành

Dùng Redis local/staging với prefix **lab:p:**. Không chạy redis-benchmark tải lớn hoặc fault injection trên production.

### Bài 1 — Tính thời gian RTT

Giả sử 500 GET, RTT 3 ms, mỗi GET mất 0,05 ms trên Redis:

\[
T_{\mathrm{seq}}\approx500(3+0.05)=1525\text{ ms}
\]

Nếu chia batch 50:

\[
T_{\mathrm{pipe}}\approx10(3)+500(0.05)=55\text{ ms}
\]

Nêu những chi phí bị bỏ qua trong phép tính thứ hai.

### Bài 2 — Benchmark -P

~~~bash
redis-benchmark -n 100000 -c 1 -P 1 -t set,get -q
redis-benchmark -n 100000 -c 1 -P 16 -t set,get -q
redis-benchmark -n 100000 -c 1 -P 64 -t set,get -q
~~~

Ghi lại throughput và, nếu công cụ hỗ trợ, latency distribution. Chạy lặp trên cùng môi trường, tránh đem số liệu giả định từ bài làm kết quả thực.

### Bài 3 — executePipelined

Tạo 100 String keys lab:p:name:1 đến lab:p:name:100, dùng Spring Data Redis executePipelined. Xóa thử một key rồi kiểm tra vị trí null trong danh sách kết quả.

### Bài 4 — Một lỗi giữa batch

~~~bash
redis-cli SET lab:p:counter 0
redis-cli LPUSH lab:p:list value
~~~

Trong pipeline thử INCR counter, INCR list, GET counter. Quan sát lỗi WRONGTYPE và kiểm tra counter đã tăng.

### Bài 5 — So MGET với pipeline GET

Tạo 100 String keys cùng slot trên Redis Cluster hoặc trên Redis standalone. So synchronous GET, pipelined GET và MGET về throughput, latency, reply size và memory.

### Bài 6 — Thử nhiều batch depth

Thay depth 1, 16, 64, 256. Đo p50/p95/p99, Java heap, Redis CPU/output buffers. Tìm điểm tăng depth không còn tăng throughput đáng kể.

### Bài 7 — Lettuce auto-flush

Dùng ví dụ Java ở mục 15 trong môi trường test. Thử không gọi flushCommands và để Future timeout, sau đó sửa. Giải thích vì sao connection đang tắt auto-flush không được dùng chung.

### Bài 8 — Pipeline write và timeout

Giả lập mất reply sau một batch gồm INCRBY và LPUSH. Giải thích vì sao retry toàn bộ batch là nguy hiểm và đề xuất operation ID/idempotency.

### Bài 9 — Redis Cluster

Dùng 100 key trên nhiều slot, gửi GET qua cluster-aware client. Xem cách kết quả được ghép lại; mô tả hành vi mong muốn nếu một node báo MOVED/ASK hoặc failover.

### Bài 10 — Thiết kế dịch vụ cache

Giả sử 50 Java pods, mỗi pod có 2.000 GET/giây, RTT trung bình 2 ms và API yêu cầu p99 dưới 30 ms. Đề xuất kích thước batch, flush deadline, max in-flight, kết nối theo node, client cache cho key nóng, monitoring và retry policy. Trình bày cách kiểm chứng trước khi rollout.

### Câu hỏi tự đánh giá

1. RTT khác bandwidth như thế nào?
2. Vì sao Redis xử lý một GET nhanh vẫn có thể khiến Java request chậm?
3. Vòng lặp đồng bộ 1.000 GET thường phải chờ bao nhiêu lần reply?
4. Pipeline giảm số lệnh server xử lý hay giảm số lần chờ?
5. Pipeline có bắt buộc gom toàn bộ commands vào một TCP packet không?
6. Redis có gửi một reply cho từng GET được pipeline không?
7. Vì sao pipeline không phải transaction?
8. Lỗi WRONGTYPE ở một command có rollback các command trước trong pipeline không?
9. MGET khác pipeline các GET ở điểm gì?
10. Vì sao batch quá lớn có thể làm p99 xấu đi?
11. Điều kiện flush theo size và deadline giải quyết vấn đề gì?
12. Khi nào cần backpressure?
13. Vì sao không nên dùng chung connection cho BLPOP và pipeline GET?
14. Spring executePipelined trả replies ở đâu?
15. Lettuce async có thể pipeline mà không tắt auto-flush không?
16. Khi tắt auto-flush, tại sao cần flushCommands?
17. Mất kết nối sau gửi INCRBY có thể tạo trạng thái nào?
18. Vì sao retry pipeline write khác retry GET?
19. Redis Cluster ảnh hưởng việc route pipeline như thế nào?
20. Client-side caching khác pipeline ở điều gì?
21. Có thể dựa vào ops/sec để kết luận p99 tốt không?
22. Những metric nào giúp phân biệt RTT cao và Redis CPU bão hòa?
23. Khi nào nên chọn HMGET + pipeline thay vì HGETALL tuần tự?
24. Vì sao pipeline không phù hợp để tự đảm bảo tính đúng khi chuyển số dư?
25. Nếu MGET trả payload rất lớn, pipeline nhỏ hơn có thể có lợi ở điểm nào?

**Điểm cần nhớ:** **Redis pipelining** giảm thời gian chờ **RTT lặp lại** bằng cách cho phép nhiều command được gửi trước khi client chờ reply. Nó **không tự giảm số command, không tự cung cấp tính nguyên tử và không tự làm lệnh nặng nhanh hơn**. Để áp dụng tốt, hãy chọn workload phù hợp, benchmark batch depth, giới hạn pending commands, kiểm tra từng reply, thiết kế retry an toàn và phân biệt pipelining với MGET, MULTI/EXEC và client-side caching. Trên Java/Redis Cluster, tối ưu mạng chỉ có giá trị khi vẫn bảo đảm correctness, giới hạn RAM và latency p99 của ứng dụng.
