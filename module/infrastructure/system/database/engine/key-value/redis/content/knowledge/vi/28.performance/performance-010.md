# Giới hạn kết nối, bộ đệm đầu ra và máy khách tiêu thụ chậm trong Redis

Redis thường có thời gian xử lý command rất ngắn, nhưng điều đó **không bảo đảm mọi client đều nhận phản hồi nhanh**. Một service Java có thể mở quá nhiều kết nối, một subscriber Pub/Sub có thể đọc chậm hơn tốc độ message được phát, một replica có thể không theo kịp replication stream, hoặc một API có thể gửi lệnh trả về hàng trăm MiB mà không tiêu thụ reply kịp. Những trường hợp ấy tạo áp lực lên **file descriptors, socket, input/query buffers và output buffers** ngay cả khi CPU xử lý command trên Redis còn thấp.

Redis cung cấp giới hạn **maxclients** và **client-output-buffer-limit** để ngăn một số tình huống tiêu thụ tài nguyên vô hạn. Trên các phiên bản hỗ trợ còn có **maxmemory-clients** nhằm khống chế tổng memory của clients. Khi giới hạn bị vượt, một kết nối có thể bị từ chối hoặc đóng. Điều này có thể ảnh hưởng trực tiếp đến Pub/Sub, replication, cache invalidation, response time và kết quả các write không rõ đã được server xử lý hay chưa.

Bài thuộc chương **Hiệu năng** trong module Redis. Mục tiêu là hiểu đúng cơ chế Redis làm việc qua TCP, phân biệt **lệnh chậm** với **máy khách tiêu thụ chậm**, đo qua **INFO clients/stats/memory, CLIENT LIST, SLOWLOG và LATENCY**, rồi thiết kế connection lifecycle, pipelining và tiêu thụ thông điệp an toàn trong Java/Lettuce/Spring Data Redis. Tất cả ví dụ thay đổi cấu hình hoặc cố tình tạo áp lực tài nguyên chỉ dành cho **Redis local/staging độc lập**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **số client connections**, **file descriptors** và **connection pool** trong Java.
2. Giải thích Redis dùng **maxclients** để giới hạn điều gì, và vì sao giới hạn OS có thể thấp hơn cấu hình.
3. Phân biệt TCP listen backlog, connection establishment, query buffer và output buffer.
4. Mô tả khi nào Redis tạo phản hồi nhanh nhưng client vẫn nhận rất chậm.
5. Đọc ba lớp cấu hình output buffer: **normal**, **replica** và **pubsub**.
6. Giải thích **hard limit** và **soft limit + thời gian vượt liên tục**.
7. Nhận diện sự khác biệt giữa **client-output-buffer-limit** và **maxmemory-clients**.
8. Dùng **CLIENT LIST**, **CLIENT INFO** và **INFO clients/stats/memory** để chẩn đoán.
9. Hiểu vì sao Pub/Sub subscriber chậm có thể bị ngắt và **mất thông điệp**.
10. Hiểu replica chậm tạo backpressure, disconnect và vòng **partial/full resynchronization**.
11. Thiết kế Java client không tạo kết nối theo request và không tích lũy replies vô hạn.
12. Lựa chọn pipeline/batch size, bounded concurrency, timeout và streaming phù hợp.
13. Phân biệt SLOWLOG/LATENCY với thời gian chờ mạng và phía ứng dụng.
14. Dự toán tài nguyên khi tăng số clients, băng thông và kích thước replies.
15. Xây runbook và lab chứng minh nguyên nhân mà không gây hỏng Redis production.

## 2. Đường đi của command và reply

~~~mermaid
flowchart LR
    A["Java Redis client"] -->|"TCP request bytes"| B["Kernel receive buffer"]
    B --> C["Redis query/input buffer"]
    C --> D["Redis xử lý command"]
    D --> E["Redis output/reply buffers"]
    E -->|"TCP send buffer / network"| F["Client đọc reply"]
    F --> G["Ứng dụng xử lý dữ liệu"]
~~~

Quá trình này có nhiều giai đoạn độc lập:

- **Kết nối:** Client mở TCP connection và dùng một file descriptor của server.
- **Nhận yêu cầu:** Redis phải đọc và parse request bytes; những lệnh/payload lớn có thể làm query buffer tăng.
- **Thực thi:** Redis xử lý logic command trên dữ liệu.
- **Chuẩn bị phản hồi:** Redis có thể phải lưu reply đang chờ gửi vào output buffers.
- **Gửi qua mạng:** TCP có flow control, khả năng gửi phụ thuộc cửa sổ nhận, bandwidth và trạng thái kernel/network.
- **Tiêu thụ ở client:** Java driver/app phải đọc socket và xử lý replies đủ nhanh.

**Thời gian Redis thực thi command** chỉ là một phần của **end-to-end latency**. Nếu Redis xử lý HGETALL trong vài mili giây nhưng response 50 MiB gặp đường truyền yếu hoặc Java không đọc kịp, client vẫn có thể timeout.

### 2.1. Một client chậm không đồng nghĩa command chậm

Client có thể gửi một GET nhỏ, Redis xử lý nhanh, nhưng nó không đọc được reply vì thread xử lý event loop bị chặn, network congested hoặc response quá lớn. Redis phải chịu phần dữ liệu reply đang chờ truyền.

Ngược lại, một command dùng nhiều CPU như phép toán trên Sorted Set rất lớn có thể block Redis dù client đọc reply rất nhanh.

### 2.2. Bộ đệm RAM khác TCP socket buffer

Một số bytes pending nằm trong **Redis-managed output buffers**, một số nằm trong **kernel TCP send buffer**. Những metric như **omem** trong CLIENT LIST đo theo cách Redis quản lý, **không phải tổng mọi byte đang nằm trên đường truyền và kernel**.

Không lấy một giá trị omem=0 rồi kết luận client nhận reply với latency bằng 0.

### 2.3. Pipeline có thể làm cả hai hướng phình ra

Nếu Java gửi nhiều command trước khi nhận hết replies, Redis phải nhận/parse nhiều request và tạo nhiều replies. Nếu app giữ hàng trăm nghìn futures chưa đọc/hoàn tất, phía Java cũng có memory pressure.

Giảm RTT bằng pipelining vẫn cần **giới hạn in-flight commands và tổng byte trả về**.

## 3. maxclients: giới hạn số kết nối Redis

Đọc cấu hình và trạng thái:

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
~~~

Trong cấu hình:

~~~conf
maxclients 10000
~~~

Con số trên là **ví dụ cấu hình thường gặp**, không mặc định mọi deployment có đúng 10.000 connections khả dụng.

### 3.1. Một client connection là gì?

Một TCP connection đến Redis thường chiếm một file descriptor của tiến trình server, cộng với metadata, buffers và trạng thái theo connection.

Các loại kết nối có thể gồm:

- Java service connections cho lệnh thông thường.
- Pub/Sub subscriber connections.
- Redis replicas và các liên kết replication theo vai trò.
- Connections quản trị/monitoring.
- Blocking operations như BLPOP hoặc XREAD BLOCK nếu client dùng connection riêng.
- Connections do proxy, health checker hoặc service mesh tạo ra.

**maxclients không phải giới hạn số người dùng HTTP đang online.** Một Java service có thể phục vụ hàng chục nghìn HTTP users qua một số lượng Redis connections nhỏ hơn nhiều nếu dùng client/connection pool đúng cách.

### 3.2. Khi chạm maxclients

Redis có thể từ chối hoặc đóng một connection mới. Phía ứng dụng có thể thấy lỗi kết nối, lỗi Redis trả về như số client tối đa đã đạt hoặc kết nối bị reset tùy timing và client.

Không phân loại mọi **connection refused**, **reset by peer** hoặc **timeout** thành lỗi maxclients mà chưa kiểm tra Redis và OS.

### 3.3. maxclients và giới hạn file descriptor của OS

Dù yêu cầu maxclients lớn, Redis vẫn cần file descriptors cho persistence, sockets nội bộ và chức năng khác. Hệ điều hành có **RLIMIT_NOFILE**; trên nhiều bản Redis, server cần giữ một lượng descriptors dự phòng cho mục đích nội bộ.

Có thể ước lượng:

\[
C_{\mathrm{effective}}\lesssim
\min(C_{\mathrm{configured}},FD_{\mathrm{limit}}-FD_{\mathrm{reserved}})
\]

Đây là mô hình, **không phải công thức chính xác mọi Redis phiên bản**. Hãy đọc startup logs và giá trị cấu hình thực sau khởi động.

Ví dụ: nếu service chỉ được cấp vài nghìn file descriptors nhưng đặt maxclients 50.000, server có thể hạ ngưỡng khả dụng hoặc không đáp ứng cấu hình như mong muốn.

### 3.4. Tăng maxclients chưa chắc cải thiện throughput

Thêm 10.000 connections không tăng số core xử lý Redis commands theo tỷ lệ đó. Ngược lại, memory cho mỗi connection, socket management, TLS, network stack và overhead monitoring có thể tăng.

Trước khi tăng, kiểm tra client leak, connection pool sizing, connection reuse và p99 latency.

## 4. Kết nối được tạo quá nhiều: bài toán Java và hạ tầng

Giả sử hệ thống có:

~~~text
40 JVM instances
Mỗi JVM tạo tối đa 250 Redis connections
Tổng tiềm năng: 10.000 connections
~~~

Thêm replicas, health checks, admin tools hoặc spike deploy có thể vượt giới hạn Redis đã cấu hình.

### 4.1. Tính tổng connections theo deployment

Một ước lượng:

\[
C_{\mathrm{peak}}\approx
N_{\mathrm{instances}}\times C_{\mathrm{perInstance}}
+C_{\mathrm{replication}}
+C_{\mathrm{admin}}
+C_{\mathrm{headroom}}
\]

Nếu autoscaling làm số JVM tăng gấp đôi, tổng connections có thể tăng gần gấp đôi dù traffic mỗi instance không đổi.

**Không tính mỗi JVM chỉ có một connection** nếu Spring, Pub/Sub listeners, blocking consumers và operator clients dùng các connections riêng.

### 4.2. Connection leak

Dấu hiệu:

- **connected_clients** tăng nhưng QPS không tăng.
- Nhiều clients có age lớn, idle rất lâu.
- Mỗi lần deploy/reconnect tăng thêm connections.
- JVM không đóng StatefulRedisConnection/RedisClient hoặc pools không được shutdown.
- Có nhiều health checker tự tạo RedisClient mỗi lần gọi.

### 4.3. Reuse connections

Lettuce hỗ trợ dùng connection cho nhiều lệnh theo mô hình thread-safe phù hợp API; nhiều workload không cần tạo một connection mới cho mỗi request.

Tuy vậy, các thao tác **blocking**, **Pub/Sub**, một số transaction hoặc command cần ngữ cảnh connection riêng phải được tách để tránh lẫn trạng thái và giữ connection quá lâu.

### 4.4. Connection pool không phải càng lớn càng tốt

Một pool 500 connections có thể che giấu vấn đề ứng dụng đẩy quá nhiều lệnh đồng thời, làm Redis quá tải và tăng p99. Giới hạn pool cần cân bằng workload, connection multiplexing, command behavior và khả năng server.

## 5. TCP backlog, timeout và TCP keepalive

Những cấu hình liên quan connection setup/lifecycle có thể gồm:

~~~bash
redis-cli CONFIG GET tcp-backlog
redis-cli CONFIG GET tcp-keepalive
redis-cli CONFIG GET timeout
redis-cli INFO clients
~~~

### 5.1. tcp-backlog không phải maxclients

**tcp-backlog** ảnh hưởng hàng đợi các kết nối đang chờ được accept theo semantics TCP/hệ điều hành. **maxclients** giới hạn số clients mà Redis cho phép giữ kết nối hoạt động.

Khi hàng nghìn JVM cùng reconnect sau một sự cố mạng:

- Listen backlog/kernel queues có thể bị quá tải.
- Connection establishment có thể chậm/lỗi.
- Dù connected_clients chưa chạm maxclients, connect latency vẫn cao.

Trên Linux, effective listen backlog còn chịu giới hạn như **net.core.somaxconn**. Không tăng tcp-backlog rồi kỳ vọng loại bỏ memory pressure do clients đã kết nối.

### 5.2. tcp-keepalive

Keepalive giúp phát hiện một số connections đã chết ở tầng TCP sau khoảng thời gian phù hợp, nhưng không thay thế command timeout, application heartbeat hay khả năng xử lý reconnect.

Giá trị tối ưu phụ thuộc load balancer, NAT, firewall và topology; thay đổi phải cân nhắc connection churn.

### 5.3. timeout

Một số Redis versions hỗ trợ cấu hình **timeout** để đóng clients idle theo thời gian. Nhưng nó không nên được coi là phương pháp dọn mọi loại connection, nhất là Pub/Sub, blocking commands hoặc connection đang hoạt động nhưng tiêu thụ chậm.

Không bật idle timeout ngắn chỉ để giải quyết pool leak; có thể tạo nhiều reconnect và áp lực lên Redis hơn.

### 5.4. Connect timeout khác command timeout

Phân biệt:

- **Connection timeout**: không thiết lập TCP/TLS/Redis handshake kịp.
- **Command timeout**: đã kết nối nhưng reply không đến trong giới hạn.
- **Pool acquisition timeout**: không lấy được connection từ pool.
- **Read idle timeout**: một khoảng không có dữ liệu khi chờ một hoạt động cụ thể.

Không quy mọi timeout thành Redis đang chạy command chậm. Cần log có ngữ cảnh và đối chiếu metrics.

## 6. Bộ đệm truy vấn (query buffer) và đầu ra (output buffer)

Redis phải nhận và parse requests và giữ replies trước khi gửi.

~~~text
Java client
  | request  -> Redis query/input memory
  |            Redis command execution
  | reply    <- Redis output memory
  |
Ứng dụng Java đọc/phân tích reply
~~~

### 6.1. Query buffer phình khi nào?

- Client gửi command chứa payload rất lớn.
- Client pipelining nhanh hơn Redis đọc/parse.
- Gửi các bulk strings bất thường hoặc request bị lỗi framing.
- Client chưa hoàn thành command, khiến Redis phải chờ đủ bytes.

Query buffer có các giới hạn/kỹ thuật quản lý tùy Redis version. Không lấy **client-output-buffer-limit** để giải quyết trực tiếp input/request quá lớn.

### 6.2. Output buffer phình khi nào?

- Client không đọc replies.
- Client đọc replies chậm hơn Redis sản xuất.
- MGET/HGETALL/LRANGE/SMEMBERS trả tập dữ liệu quá lớn.
- Pipelining nhiều lệnh tạo nhiều responses chưa gửi.
- Pub/Sub subscriber nhận quá nhiều message.
- Replica chậm tiêu thụ replication stream.

### 6.3. Backpressure là gì?

Nếu tốc độ sinh reply \(P\) cao hơn tốc độ client nhận \(R\), dữ liệu pending có xu hướng tăng:

\[
\Delta Q\approx\max(0,P-R)
\]

Một bộ đệm hữu hạn không thể cứu hệ thống khi \(P>R\) **kéo dài**. Buffer giúp hấp thụ các burst ngắn, còn giải pháp bền vững phải điều chỉnh tốc độ sinh dữ liệu, tăng tốc xử lý/đường truyền hoặc thay kiến trúc.

## 7. client-output-buffer-limit: ba nhóm client chính

Redis có các giới hạn output buffer cho những class clients. Quan sát:

~~~bash
redis-cli CONFIG GET client-output-buffer-limit
~~~

Ví dụ thường gặp trong redis.conf:

~~~conf
client-output-buffer-limit normal 0 0 0
client-output-buffer-limit replica 256mb 64mb 60
client-output-buffer-limit pubsub 32mb 8mb 60
~~~

Đây là **giá trị minh họa**, không khẳng định đó là các giá trị hiệu lực trên mọi Redis server. Các phiên bản cũ có thể hiển thị tên class **slave** thay vì **replica**.

| Class | Tình huống | Điều cần lưu ý |
| --- | --- | --- |
| **normal** | GET, SET, MGET, pipelining, application reads | Reply quá lớn hoặc không đọc kịp |
| **replica** | Redis replica tiêu thụ replication stream | Buffer tăng có thể làm replica disconnect và resync |
| **pubsub** | Subscriber Pub/Sub nhận push messages | Subscriber chậm có thể mất messages khi bị ngắt |

### 7.1. normal 0 0 0 không có nghĩa an toàn vô hạn

Hai giới hạn bằng 0 thường thể hiện **không đặt hard/soft output-buffer limit cho class này** theo cấu hình tương ứng. Điều đó **không có nghĩa** memory của normal clients không thể làm server OOM.

Redis có những giới hạn khác, host RAM/cgroup limit và một số phiên bản hỗ trợ **maxmemory-clients** tổng thể. Một client normal không đọc reply có thể tích lũy lượng memory nguy hiểm nếu để mặc định không giới hạn.

### 7.2. Replica và Pub/Sub cần cân nhắc chính sách riêng

Replica phải nhận stream để giữ dữ liệu đồng bộ, còn Pub/Sub có mô hình push liên tục. Nếu chúng bị chậm kéo dài, Redis cần có cách ngăn một kết nối sử dụng quá nhiều RAM.

Giới hạn quá nhỏ gây disconnect nhiều, còn giới hạn quá lớn làm memory pressure nguy hiểm. Phải đo message rate, reply size, bandwidth và khả năng xử lý.

## 8. Hard limit và soft limit

Một dòng cấu hình:

~~~conf
client-output-buffer-limit pubsub 32mb 8mb 60
~~~

được diễn giải theo thứ tự:

1. **pubsub**: loại client.
2. **32mb**: **hard limit**; vượt ngưỡng có thể khiến Redis đóng client.
3. **8mb**: **soft limit**.
4. **60**: thời gian tính bằng giây mà output buffer phải ở trên soft limit **liên tục** trước khi client bị đóng.

### 8.1. Hard limit

Khi client tích lũy output vượt hard limit, Redis không chờ đủ soft-limit duration mới có thể đóng connection.

Ví dụ subscriber không đọc reply và buffer nhanh chóng vượt 32 MiB có thể bị disconnect dù chưa qua 60 giây.

### 8.2. Soft limit

Nếu buffer vượt 8 MiB trong 5 giây rồi giảm xuống dưới 8 MiB, khoảng vượt ngưỡng có thể được reset theo thuật toán Redis. Nếu nó ở trên 8 MiB **liên tục** đủ 60 giây, Redis có thể đóng connection ngay cả khi chưa chạm 32 MiB.

### 8.3. Giá trị 0

Trong cấu hình class buffer, giá trị 0 cho limit tương ứng thường dùng để **tắt limit đó**. Soft-limit duration không có ý nghĩa độc lập nếu soft threshold đã tắt.

Không nhầm các giá trị này với timeout của socket hoặc giới hạn số connection.

### 8.4. Một client có thể bị ngắt vì lý do khác

Ngay khi output buffer chưa vượt limit, connection vẫn có thể đóng do lỗi mạng, failover, TLS, keepalive hoặc server restart. Đừng gắn nhãn mọi disconnection là “slow consumer eviction” nếu không có log và số liệu liên quan.

## 9. CLIENT LIST: xác định client nào giữ output buffer

Một lệnh quan trọng:

~~~bash
redis-cli CLIENT LIST
~~~

Nếu muốn giảm dữ liệu và chỉ xem một nhóm (trên phiên bản hỗ trợ):

~~~bash
redis-cli CLIENT LIST TYPE NORMAL
redis-cli CLIENT LIST TYPE PUBSUB
redis-cli CLIENT LIST TYPE REPLICA
~~~

Một dòng mô phỏng:

~~~text
id=42 addr=10.0.1.25:49152 name=orders-api
age=1800 idle=2 flags=N db=0
sub=0 psub=0 ssub=0
qbuf=0 qbuf-free=0 obl=0 oll=12 omem=10485760
tot-mem=10550000 cmd=mget
~~~

**Đây là ví dụ**, không phải output của server đang chạy. Những field có thể thay đổi theo Redis version và class connection.

| Field | Ý nghĩa |
| --- | --- |
| **id** | ID connection trên Redis |
| **addr / laddr** | Remote/local address khi có |
| **name** | Tên client đã đặt, giúp nhận diện service |
| **age** | Connection tồn tại bao lâu |
| **idle** | Thời gian idle theo cơ chế Redis |
| **flags** | Trạng thái/loại connection, chẳng hạn normal, Pub/Sub, blocked hoặc replica |
| **qbuf** | Dung lượng query buffer đang dùng |
| **qbuf-free** | Dung lượng query buffer còn cấp phát nhưng chưa dùng |
| **obl** | Dung lượng output buffer thông thường theo cách Redis báo |
| **oll** | Số phần tử trong output reply list |
| **omem** | Bộ nhớ output buffer được hạch toán cho client |
| **tot-mem** | Tổng memory client theo cách Redis báo nếu field hỗ trợ |
| **sub / psub / ssub** | Số subscription theo loại (ssub áp dụng bản có sharded Pub/Sub) |
| **cmd** | Command gần nhất hoặc command đang thực hiện |
| **events** | Những sự kiện connection đang chờ theo event loop |
| **lib-name / lib-ver** | Thông tin client library nếu có |

### 9.1. qbuf khác omem

- **qbuf cao**: Server đang giữ dữ liệu request/input.
- **omem hoặc oll cao**: Server đang giữ replies chờ truyền.
- **tot-mem cao**: Connection tiêu thụ nhiều memory tổng thể, cần phân rã nguyên nhân.

Đừng tăng client-output-buffer-limit khi thủ phạm là **query buffer** do một client gửi bulk payload khổng lồ.

### 9.2. Đo xu hướng, không kết luận từ một dòng

Một snapshot omem=10 MiB có thể là burst bình thường. Nếu cùng connection tăng từ 10 → 30 → 80 MiB qua vài giây, trong khi tốc độ đọc client không tăng, đó là dấu hiệu thiếu thông lượng nhận.

Hãy quan sát nhiều lần, ghép theo **id + node + thời điểm**. Nếu connection reconnect, ID mới có thể thay đổi.

### 9.3. CLIENT INFO

~~~bash
redis-cli CLIENT INFO
~~~

CLIENT INFO thường mô tả connection đang gửi command, phù hợp khi muốn kiểm tra bản thân phiên quản trị. Để điều tra các clients khác, dùng CLIENT LIST và lọc theo ID/loại theo cú pháp phiên bản.

### 9.4. CLIENT SETNAME giúp điều tra nhanh

Ở môi trường test:

~~~bash
redis-cli CLIENT SETNAME perf-lab
redis-cli CLIENT GETNAME
~~~

Trong ứng dụng, tên client có thể thể hiện service/role/instance **không nhạy cảm**, giúp phân biệt listener, worker và API. Không đặt token, email, secret hoặc dữ liệu người dùng vào client name.

### 9.5. Đừng dump danh sách client đầy đủ liên tục

Khi server có hàng chục nghìn connections, CLIENT LIST có thể trả về một reply lớn và tốn CPU/memory để xây dựng. Dùng sampling có kiểm soát, các field tổng hợp trong INFO và cơ chế monitoring thích hợp.

## 10. INFO clients, stats và memory: quan sát ba góc nhìn

~~~bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO memory
~~~

Các field thường gặp:

| Nhóm | Field | Dùng để |
| --- | --- | --- |
| Clients | **connected_clients** | Số client đang kết nối |
| Clients | **maxclients** | Ngưỡng kết nối cấu hình/effective |
| Clients | **blocked_clients** | Số client đang chờ blocking operations |
| Clients | **client_recent_max_input_buffer** | Dấu hiệu những query buffers từng lớn gần đây |
| Clients | **client_recent_max_output_buffer** | Dấu hiệu output buffers từng lớn gần đây |
| Stats | **rejected_connections** | Số connection từng bị từ chối |
| Stats | **total_connections_received** | Số lần kết nối được nhận |
| Stats | **total_net_output_bytes** | Tổng bytes gửi ra |
| Stats | **instantaneous_output_kbps** | Mức output network gần hiện tại |
| Stats | **evicted_clients** | Client bị Redis giải phóng theo cơ chế client-memory limit khi phiên bản hỗ trợ |
| Memory | **mem_clients_normal** | Memory normal clients |
| Memory | **mem_clients_slaves** | Memory replica clients trên một số phiên bản |
| Memory | **mem_total_replication_buffers** | Buffer liên quan replication ở những phiên bản hỗ trợ |
| Memory | **used_memory_rss** | Resident memory |
| Memory | **mem_not_counted_for_evict** | Những buffers không hạch toán vào key eviction |
| Memory | **maxmemory** | Ngưỡng dữ liệu/memory theo Redis |

**Không mặc định mọi field luôn hiện diện**. Redis version và managed services có thể bổ sung, đổi tên hoặc bỏ các field.

### 10.1. connected_clients tăng ≠ chắc chắn bị leak

Số connections tăng có thể vì autoscaling, tăng lượng Pub/Sub listeners hoặc deploy mới. Kết luận leak cần xem ổn định theo thời gian, source service, client ages, reconnect rate và số JVM thực tế.

### 10.2. rejected_connections tăng ở thời điểm nào?

**rejected_connections** là counter tích lũy, nên cần đo delta trong một cửa sổ và ghi nhận Redis restart/reset. Nếu tăng cùng với connected_clients sát maxclients, đó là bằng chứng tốt để điều tra giới hạn client.

Nếu connected_clients còn thấp, phải xét spikes ngắn, OS/file descriptor, networking, restart hoặc các kiểu lỗi khác.

### 10.3. total_net_output_bytes là tổng traffic, không chỉ một client

Một server có output bytes tăng mạnh có thể vì Pub/Sub fanout, replication full sync hoặc MGET lớn. Cần đối chiếu **CLIENT LIST, INFO replication, INFO commandstats** và traffic từ ứng dụng để biết class nào gây tải.

### 10.4. blocked_clients không phải số slow consumers

Một BLPOP hoặc XREADGROUP BLOCK đang chờ dữ liệu có thể được tính là blocked client nhưng chưa hề nhận message nào cần gửi. Nó khác một subscriber Pub/Sub có output buffer tăng vì không đọc push messages.

Không lấy **blocked_clients=100** làm bằng chứng 100 client đọc socket chậm.

## 11. maxmemory-clients: giới hạn tổng bộ nhớ của clients

Một số phiên bản Redis hiện đại hỗ trợ:

~~~bash
redis-cli CONFIG GET maxmemory-clients
~~~

Khái niệm: Redis có thể giới hạn tổng memory dùng cho clients và thực hiện cơ chế đóng/evict clients để giảm áp lực khi vượt ngưỡng đó.

### 11.1. Khác client-output-buffer-limit

| Cơ chế | Phạm vi | Tình huống |
| --- | --- | --- |
| **client-output-buffer-limit** | Output memory **của từng connection** theo class | Một subscriber chậm tích lũy replies |
| **maxmemory-clients** | **Tổng** memory clients thuộc phạm vi cơ chế | Rất nhiều connections mỗi cái giữ ít memory |
| **maxclients** | **Số lượng** connections | Quá nhiều sockets |
| **maxmemory** | Ngân sách Redis tính cho dữ liệu và memory theo cấu hình | Dataset vượt ngưỡng, cần key eviction/OOM |
| **OS cgroup/RLIMIT_NOFILE** | Giới hạn RAM/FD ở tầng hệ điều hành | Process có thể lỗi dù Redis config còn dư |

### 11.2. Tổng memory cao dù mỗi client chưa chạm limit

Ví dụ:

~~~text
1.000 normal clients
Mỗi client giữ trung bình 2 MiB query/output/metadata
Tổng = khoảng 2.000 MiB
~~~

Nếu normal client-output-buffer-limit để 0 0 0, không client nào vượt output hard/soft limit, nhưng toàn bộ clients vẫn có thể chiếm nhiều RAM.

Cơ chế aggregate limit có thể giúp giới hạn rủi ro ở những phiên bản hỗ trợ, tuy nhiên **không phải tất cả loại connection đều chịu cùng quy tắc**; cần xem tài liệu/config thực tế.

### 11.3. Không giải quyết mọi vấn đề bằng maxmemory-clients

Nếu Redis phải đóng clients vì memory pressure, phía Java có thể thấy connection reset, các lệnh đang chờ nhận kết quả không xác định, Pub/Sub mất thông điệp và reconnect storm. Đây là **cơ chế bảo vệ**, không phải thay thế thiết kế application backpressure.

### 11.4. Kiểm tra khả năng hỗ trợ

Nếu CONFIG GET không trả tham số này ở Redis version cụ thể, không tự giả định nó tồn tại. Có thể cần policy/output limit, connection pooling và capacity planning bằng cơ chế phù hợp phiên bản.

## 12. Pub/Sub: kiểu slow consumer nhạy cảm nhất

Pub/Sub truyền message theo cơ chế **push**. Publisher không chờ từng subscriber xác nhận đã xử lý xong. Một subscriber chậm có thể khiến output buffer ở Redis tăng cho đến khi connection bị ngắt.

~~~mermaid
flowchart LR
    P["Publisher 1000 msg/s"] --> R["Redis Pub/Sub"]
    R --> A["Subscriber A đọc đủ nhanh"]
    R --> B["Subscriber B đọc chậm"]
    B --> Q["Output buffer B tăng"]
    Q --> X["Vượt limit → disconnect"]
~~~

### 12.1. Ước lượng tải fanout

Giả sử:

~~~text
Message size trung bình:   8 KiB
Publish rate:              2.000 msg/s
Số subscriber:             5
~~~

Tổng payload cần gửi ở mức sơ bộ:

\[
8\text{ KiB}\times2000\times5
=80000\text{ KiB/s}\approx78.1\text{ MiB/s}
\]

Chưa tính protocol framing, networking overhead, subscriptions khác và Redis internals.

**Fanout rất quan trọng**: một publisher gửi 16 MiB/s message payload nhưng 5 subscribers có thể tạo tổng outbound gần 80 MiB/s.

### 12.2. Subscriber chậm sẽ bị ngắt

Nếu một subscriber chỉ nhận/xử lý được 2 MiB/s còn Redis phát về nó 16 MiB/s:

\[
\text{backlog tăng gần đúng}\approx16-2=14\text{ MiB/s}
\]

Với hard limit 32 MiB, một backlog như vậy có thể đạt mức nguy hiểm nhanh, mặc dù không thể dự đoán chính xác thời điểm ngắt vì kernel buffers, scheduling và cách Redis tính output memory.

### 12.3. Pub/Sub mất message khi subscriber ngắt

Redis Pub/Sub thông thường có semantics **at-most-once**: subscriber mất kết nối không có replay tự động những message đã phát trong khoảng ngắt. Không xây quy trình thanh toán, xử lý đơn hàng hoặc lịch sử audit chỉ dựa trên Pub/Sub nếu không chấp nhận mất.

Nếu cần consumer groups, pending entries, ACK và khả năng xử lý lại, cân nhắc **Redis Streams** hoặc message broker phù hợp.

### 12.4. Sharded Pub/Sub vẫn phải quản lý chậm tiêu thụ

Trong Redis Cluster, **sharded Pub/Sub** phân phối channel theo hash slot để giảm chi phí fanout toàn cụm trong một số workload. Nhưng một subscriber chậm vẫn có thể tích lũy output và bị ngắt. Sharded Pub/Sub không tự cung cấp durable replay.

### 12.5. Không đổi output limit để bù một event loop bị block

Nếu callback Java mất vài giây để xử lý mỗi message, tăng Redis pubsub hard limit chỉ trì hoãn disconnect và tăng RAM. Cần tách đọc socket khỏi xử lý nặng, dùng queue có giới hạn và có chiến lược overflow phù hợp.

## 13. Replica tiêu thụ chậm và vòng resynchronization

Kết nối replica nhận replication stream do primary sinh ra. Nếu replica hoặc đường truyền nhận chậm, Redis primary có thể phải giữ dữ liệu chưa gửi trong replication buffers.

### 13.1. Dấu hiệu replica chậm

Trên primary:

~~~bash
redis-cli INFO replication
redis-cli CLIENT LIST TYPE REPLICA
redis-cli INFO memory
~~~

Trên replica:

~~~bash
redis-cli INFO replication
redis-cli INFO stats
~~~

Cần xem:

- Replica link up/down và offset gap.
- Trạng thái full/partial synchronization.
- Output buffer của replica connection.
- Network egress primary/ingress replica.
- Disk/CPU ở replica khi load RDB.
- Replication backlog coverage trên primary.

### 13.2. Backlog khác output buffer

**Replication backlog** giữ một đoạn lịch sử replication stream giúp replica reconnect qua **partial resynchronization (PSYNC)**.

**Replica output buffer** phản ánh dữ liệu đang chờ gửi tới một connection replica đang nhận chậm.

Tăng backlog giúp trong một số tình huống **rớt kết nối ngắn**; tăng output buffer giúp chịu **burst output ngắn**. Không cách nào thay thế băng thông thiếu hụt kéo dài.

### 13.3. Chu kỳ tự khuếch đại

~~~text
Replica đọc chậm
  -> output memory tăng
  -> Redis đóng connection do limit
  -> replica reconnect
  -> phần lịch sử thiếu không còn trong backlog
  -> full sync RDB lớn
  -> network/disk/RAM tiếp tục bận
  -> replica lại theo không kịp
~~~

Không chỉ tăng hard limit khi đã thấy chu kỳ này. Cần sửa nguyên nhân: network capacity, replica CPU/load, write rate, backlog, full-sync scheduling và topology.

### 13.4. Output memory trên Redis mới có thể dùng sharing

Redis phiên bản mới có thể chia sẻ bộ nhớ cho replication backlog và phần replication buffers, vì vậy **mem_clients_slaves** có thể rất thấp trong khi replication vẫn giữ nhiều memory.

Cần nhìn **mem_total_replication_buffers** và version semantics; không cộng các metrics có khả năng overlap một cách máy móc.

## 14. Normal client chậm: replies lớn và không đọc kịp

Không chỉ Pub/Sub hay replica mới gặp vấn đề. Một API có thể gửi **HGETALL** trên Hash hàng trăm nghìn fields, hoặc **LRANGE 0 -1** trên List rất dài, rồi buộc Redis chuẩn bị reply lớn.

### 14.1. Những kiểu truy vấn dễ làm reply lớn

~~~redis
HGETALL large:hash
SMEMBERS large:set
LRANGE long:list 0 -1
ZRANGE huge:zset 0 -1 WITHSCORES
MGET key1 key2 key3
XRANGE long:stream - +
~~~

Các lệnh này **không nên chạy trên key lớn trong production chỉ để thử**. Vấn đề đến từ kích thước trả về, không chỉ tên command. MGET vài String nhỏ có thể bình thường, nhưng MGET hàng nghìn giá trị lớn thì khác.

### 14.2. Thay bằng truy vấn có giới hạn

Các hướng thường hữu ích:

- **HSCAN/SSCAN/ZSCAN** với cursor, tiêu thụ có giới hạn.
- **LRANGE** theo khoảng nhỏ có pagination semantics phù hợp.
- **ZRANGE** theo range/score và giới hạn dữ liệu được trả.
- **XRANGE/XREVRANGE COUNT** cho Stream.
- **HMGET** chỉ những fields cần thiết thay vì HGETALL.
- Giảm payload bằng projections/serialization hợp lý.
- Giới hạn kết quả qua API, không dump toàn bộ dataset vào một HTTP response.

**SCAN không tạo snapshot nhất quán tuyệt đối**: key có thể thay đổi trong lúc scan; phải dùng cursor đúng, chấp nhận duplicates và theo yêu cầu nghiệp vụ.

### 14.3. Normal output limit có thể được cấu hình

Với một Redis dành riêng cho staging, operator có thể đặt nonzero normal client-output-buffer-limit để bảo vệ RAM. Nhưng một limit quá thấp có thể ngắt clients hợp lệ đang nhận một reply lớn.

Phải benchmark các reply sizes hợp lệ, xác định failure semantics và có kế hoạch rollout/rollback.

## 15. Pipeline, async commands và dữ liệu chưa tiêu thụ

Pipelining giảm round trips, nhưng cũng khiến nhiều replies có thể tồn tại đồng thời.

Giả sử Java gửi 20.000 GET commands, mỗi reply 10 KiB:

\[
20{,}000\times10\text{ KiB}\approx195.3\text{ MiB}
\]

Đây là **khối lượng reply payload có thể phát sinh**, chưa kể framing, overhead và việc các replies có thể được gửi xen kẽ. Nếu client xử lý chậm, buffer pressure ở Redis và heap pressure ở Java có thể lớn.

### 15.1. Batch nhỏ, đo p99, giới hạn in-flight

Không có batch size đúng cho mọi workload. Điểm bắt đầu an toàn là chia command thành các batch nhỏ, đo throughput và p95/p99, rồi tăng dần khi đã kiểm soát output bytes.

Dùng các giới hạn:

- Số commands đồng thời.
- Tổng bytes trả về dự kiến.
- Thời gian chờ.
- Queue length trong JVM.
- Tỷ lệ retries.
- Khả năng source DB refill sau cache misses.

### 15.2. Async không tự tạo backpressure

Một API trả về CompletionStage/RedisFuture không đảm bảo Redis/Lettuce không bị quá tải khi gọi hàng trăm nghìn lần trong một vòng lặp.

Cần semaphore, bounded executor hoặc reactive backpressure thực sự; không chỉ đổi từ sync sang async rồi hy vọng memory sẽ được kiểm soát.

### 15.3. Timeout sau write có thể để lại kết quả không xác định

Nếu Java gửi INCRBY/LPUSH/XADD rồi connection timeout, không thể kết luận lệnh chưa chạy. Retry mù có thể lặp tác dụng phụ.

Cần operation ID, idempotency hoặc reconciliation. Việc Redis ngắt client vì output limit cũng có thể khiến client mất reply của lệnh đã được thực thi.

## 16. Blocking command, Streams và Pub/Sub có cùng bản chất không?

Không. Cả ba có thể dùng những connections chờ dữ liệu, nhưng hành vi buffer và reliability khác nhau.

| Mô hình | Redis làm gì khi không có dữ liệu? | Khi consumer chậm | Khả năng khôi phục |
| --- | --- | --- | --- |
| **BLPOP/BRPOP** | Có thể block connection chờ phần tử List | Việc xử lý sau POP phụ thuộc ứng dụng; item đã bị lấy ra | Cần reliable queue pattern riêng |
| **XREAD BLOCK** | Có thể block chờ Stream entries | Consumer phải chủ động đọc tiếp | Entries còn trong Stream nếu chưa trim/delete |
| **XREADGROUP BLOCK** | Chờ entries mới cho group | Pending Entries List theo dõi messages đã giao chưa ACK | Có thể xử lý lại/claim khi thiết kế đúng |
| **Pub/Sub SUBSCRIBE** | Client nhận push message bất cứ khi nào publisher gửi | Output buffer có thể tăng liên tục | Không có durable replay |
| **Normal GET** | Client gửi rồi nhận một reply | Reply lớn/cấu trúc chậm tiêu thụ | Phụ thuộc dữ liệu và retry |

### 16.1. blocked_clients không đồng nghĩa output buffer cao

Một XREAD BLOCK đang chờ có thể không nhận bất cứ message nào; socket không có hàng megabyte pending reply chỉ vì nó được tính là blocked client.

### 16.2. Streams có PEL nhưng cũng có giới hạn

Với consumer group, việc chưa XACK tạo pending entries; nếu consumer đọc quá nhiều mà không xử lý, **PEL, độ trễ và backlog nghiệp vụ** có thể tăng dù output buffers Redis bình thường.

Streams không tự giải quyết mọi rủi ro: retention (XTRIM), pending recovery (XAUTOCLAIM/XCLAIM), idempotency và capacity vẫn phải thiết kế.

### 16.3. Chọn theo yêu cầu mất dữ liệu

Nếu một message không được phép biến mất chỉ vì subscriber disconnect, Pub/Sub không đủ. Một message broker hoặc Streams có retention/ACK phù hợp hơn.

Nếu mục tiêu chỉ là invalidation hint có thể tự đọc lại cache khi reconnect, Pub/Sub có thể phù hợp, với điều kiện thiết kế fallback khi mất thông báo.

## 17. Capacity planning: tính số connections và memory pending

Cần dự toán đồng thời **số connection**, **bộ nhớ**, **băng thông** và **khả năng tiêu thụ dữ liệu**. Một service có đủ maxclients vẫn có thể làm Redis OOM vì mỗi connection giữ rất nhiều output; một hệ thống có đủ RAM vẫn có thể bị ngắt subscriber vì đường truyền quá chậm.

### 17.1. Dự toán connection count

Giả sử:

~~~text
Application instances:                    60
Redis normal connections mỗi instance:     8
Pub/Sub connection mỗi instance:           2
Consumer blocking connection mỗi instance: 2
Admin/metrics connections:                30
Replicas và internal connections:         10
~~~

Mức kết nối khoảng:

\[
60\times(8+2+2)+30+10=760
\]

760 chưa tính burst lúc deploy, các connections đang reconnect song song, client cũ chưa đóng hoặc topology biến động.

Phải dự trù **peak overlap** khi rolling deployment. Nếu JVM cũ và JVM mới cùng tồn tại trong vài phút, tổng connection có thể cao hơn trạng thái ổn định.

### 17.2. Ước lượng memory do clients

Giả sử 500 connections đang giữ trung bình 2 MiB pending memory:

\[
500\times2\text{ MiB}=1000\text{ MiB}
\]

Đây mới chỉ là một thành phần; Redis còn dataset, allocator, replication buffers, AOF, RDB COW, kernel socket memory, TLS và fragmentation.

Với 2.000 connections, mỗi connection chỉ cần trung bình 1 MiB cũng có thể chiếm gần **2 GiB**.

### 17.3. Ước lượng backlog khi client chậm

Giả sử Redis phát reply cho một subscriber với 20 MiB/s nhưng client đọc được 12 MiB/s:

\[
Q(t)\approx(20-12)\times t=8t\text{ MiB}
\]

Sau 10 giây, khối lượng tồn đọng logic khoảng 80 MiB. **Không có nghĩa omem chắc chắn là 80 MiB**, vì các buffer/kernel/network layer khác nhau có thể chứa và xử lý bytes tại các thời điểm khác nhau.

### 17.4. Dự toán thời gian để bù tồn đọng

Nếu sau burst tồn đọng 100 MiB, tốc độ sinh reply mới giảm còn 2 MiB/s, client có thể đọc 12 MiB/s:

\[
T_{\mathrm{drain}}\approx
\frac{100}{12-2}=10\text{ giây}
\]

Điều kiện là thông lượng nhận thực sự đạt 12 MiB/s, có đủ bandwidth và application processing không tạo nút thắt khác.

### 17.5. Số connection không phải số CPU threads

Một event-driven client có thể multiplex nhiều commands qua ít TCP connections; ngược lại, blocking commands, Pub/Sub và transaction isolation có thể cần connections riêng.

**Không đặt pool size bằng số HTTP request threads** mà không hiểu cách driver thực hiện I/O và yêu cầu ngữ nghĩa của từng command.

## 18. Java/Lettuce: quản lý RedisClient và connection lifecycle

Lettuce cho phép tổ chức một RedisClient dùng chung, thay vì tạo client/socket mới trong mỗi request.

Ví dụ Java dạng service đơn giản cho Redis standalone:

~~~java
import java.time.Duration;
import java.util.Objects;

import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConnectionService implements AutoCloseable {

    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    public RedisConnectionService(RedisURI uri) {
        Objects.requireNonNull(uri, "uri");

        this.client = RedisClient.create(uri);
        this.connection = client.connect();
    }

    public String get(String key) {
        RedisCommands<String, String> commands = connection.sync();
        return commands.get(key);
    }

    public void set(String key, String value, Duration ttl) {
        connection.sync().setex(key, ttl.toSeconds(), value);
    }

    @Override
    public void close() {
        try {
            connection.close();
        } finally {
            client.shutdown();
        }
    }
}
~~~

Mã chỉ nhằm minh họa vòng đời resource. Production còn cần kiểm tra TTL dương, rounding Duration, error handling, TLS, ACL, timeout, startup readiness và Cluster/Sentinel topology.

### 18.1. Một RedisClient trên mỗi request là anti-pattern

Sai ý tưởng:

~~~java
public String getPerRequest(String key) {
    RedisClient client =
        RedisClient.create("redis://localhost:6379");

    try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
        return connection.sync().get(key);
    } finally {
        client.shutdown();
    }
}
~~~

Code này có thể đúng về đóng resource trong trường hợp đơn lẻ, nhưng nếu gọi theo mọi request HTTP thì tạo nhiều connection handshakes, sockets và thread/event loop lifecycle không cần thiết.

### 18.2. Chia connection theo cách dùng

- **Commands nhanh và độc lập**: có thể chia sẻ connection/thread-safe model của Lettuce nếu phù hợp.
- **Pub/Sub**: dùng StatefulRedisPubSubConnection riêng cho subscriber lifecycle.
- **Blocking List/Streams commands**: cân nhắc connection chuyên dụng để không block traffic khác.
- **Transactions**: cần giữ context trên một connection, tránh xen command từ nhiều workflow.
- **Redis Cluster**: dùng RedisClusterClient hoặc Spring Data Redis Cluster connection factory để route theo slot.

Không tạo pool nhiều trăm connections chỉ vì muốn có “mỗi thread một connection” mà không đo bottleneck thật.

### 18.3. Kết nối chia sẻ không cho phép bỏ giới hạn in-flight

Dù connection được share an toàn ở tầng driver, việc một triệu HTTP requests cùng tạo Redis futures vẫn có thể làm queue, heap và Redis output buffer tăng. Cần giới hạn concurrency ở application.

### 18.4. Shutdown và deploy

Khi rolling deploy, client nên dừng nhận request mới, hoàn tất một lượng in-flight có giới hạn, đóng subscriptions/consumers và release connections. Nếu JVM bị kill không graceful, server có thể mất một khoảng thời gian mới thấy socket chết tùy TCP/network.

## 19. Java Pub/Sub: không chặn event loop và phải có chiến lược overflow

Một subscriber Java nhận invalidation messages có thể tạo callback cho mỗi message. Nếu callback làm việc nặng hoặc block hàng trăm mili giây, throughput tiêu thụ có thể tụt.

Ví dụ **bounded queue** minh họa với Lettuce:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.AtomicBoolean;

import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

public final class BoundedInvalidationSubscriber
        implements AutoCloseable {

    private final RedisClient client;
    private final StatefulRedisPubSubConnection<String, String> connection;

    private final BlockingQueue<String> pending =
        new ArrayBlockingQueue<>(1000);

    private final AtomicBoolean resyncRequired =
        new AtomicBoolean(false);

    public BoundedInvalidationSubscriber(String uri) {
        this.client = RedisClient.create(uri);
        this.connection = client.connectPubSub();

        connection.addListener(new RedisPubSubAdapter<String, String>() {
            @Override
            public void message(String channel, String message) {
                // Không block callback chờ queue trống.
                if (!pending.offer(message)) {
                    // Mất invalidation -> phải coi local cache không còn tin cậy.
                    resyncRequired.set(true);
                }
            }
        });

        connection.sync().subscribe("cache:invalidations");
    }

    public String pollForProcessing() {
        return pending.poll();
    }

    public boolean needsFullCacheRefresh() {
        return resyncRequired.get();
    }

    public void markRefreshCompleted() {
        resyncRequired.set(false);
    }

    @Override
    public void close() {
        try {
            connection.close();
        } finally {
            client.shutdown();
        }
    }
}
~~~

### 19.1. Tại sao dùng offer thay put?

**offer** không chặn callback nếu queue đã đầy. Nếu dùng **put** chờ vô hạn, thread nhận messages có thể bị chặn, khiến Redis client ngừng đọc socket và dần tạo output backlog phía server.

Mã trên cho phép **bỏ invalidation message khi queue đầy** nhưng không âm thầm xem cache vẫn đúng: nó bật cờ bắt buộc refresh.

### 19.2. Cờ resync chưa đủ là một implementation hoàn chỉnh

Ứng dụng thật cần:

- Worker tiêu thụ queue với throughput đủ cao.
- Kiểm tra race giữa refresh, message mới và lúc reset cờ.
- Reconnect handling: **mất connection cũng có thể bỏ lỡ messages**.
- Quyết định clear toàn local cache hoặc reload từ nguồn sự thật.
- Đồng bộ phiên bản/generation để không đánh dấu healthy khi còn gap.
- Metrics queue depth, overflow count và resubscribe count.
- Lọc/parse message payload an toàn.

Không dùng ví dụ này làm giao thức exactly-once cho nghiệp vụ; Pub/Sub không cung cấp durable replay.

### 19.3. Blocking callback không phải cách giảm tải publisher

Nếu publisher vẫn gửi 5.000 messages/giây mà callback chỉ xử lý 100/giây, chặn callback không tạo một cơ chế backpressure nghiệp vụ đáng tin. Redis có thể ngắt subscriber vì buffer, còn messages đã phát không quay lại.

Giải pháp là giảm rate/fanout, xử lý nhanh hơn, coalesce invalidations, hoặc chọn Stream/broker có backlog bền vững khi cần.

## 20. Client-side caching và invalidation push

Redis có cơ chế client-side caching/tracking trên các phiên bản hỗ trợ. Redis có thể gửi invalidation notifications để client biết local cache không còn đúng.

### 20.1. Invalidation cũng là dữ liệu cần được tiêu thụ

Nếu Java nhận invalidation push mà callback bị nghẽn hoặc connection bị ngắt, local cache có thể trở nên stale. Vì vậy quản lý output buffers và reconnect semantics cũng quan trọng với client-side caching.

### 20.2. Không coi Pub/Sub hoặc tracking hint như durable change log

Những notifications không nên được xem là lịch sử sự kiện đầy đủ có replay. Nếu connection bị mất hoặc client overflow, cần **đưa local cache về trạng thái an toàn**, như invalidating một nhóm key hoặc flush cache theo generation.

### 20.3. RESP2/RESP3 và driver behavior

Redis versions và RESP modes có cách truyền push messages khác nhau. Client phải có driver hỗ trợ đúng protocol và không nên tự viết parser RESP sơ sài cho production.

Các loại push/invalidation có thể tác động memory/queue; cần kiểm tra tài liệu Redis và Lettuce/Spring phiên bản thực tế để xác định cơ chế vận hành.

## 21. SLOWLOG, LATENCY và network latency: tránh chẩn đoán nhầm

Các công cụ thường dùng:

~~~bash
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli CLIENT LIST
~~~

### 21.1. SLOWLOG đo phần nào?

SLOWLOG chủ yếu ghi **thời gian server thực thi command** theo chính sách threshold, không tính đầy đủ thời gian gửi/nhận dữ liệu và xử lý tại Java.

Một request Java timeout 5 giây nhưng SLOWLOG không có command tương ứng có thể do:

- Client chờ lấy connection.
- Network connect/TLS chậm.
- Reply lớn chưa truyền xong.
- Client event loop bị block.
- Timeout phía proxy.
- Redis đang bận những công việc không tạo slow command tương ứng.
- Request chưa tới Redis.

**Không dùng SLOWLOG trống để chứng minh Redis và network đều khỏe.**

### 21.2. LATENCY phản ánh server events

LATENCY LATEST/DOCTOR cung cấp quan sát về một số latency events nội bộ Redis nếu latency monitoring được bật và phiên bản hỗ trợ.

~~~bash
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
~~~

Không thể lấy duy nhất LATENCY LATEST để suy ra RTT, packet loss hay thời gian Java parse response.

### 21.3. INFO commandstats

INFO commandstats giúp biết số lệnh và chi phí xử lý tương đối theo command; có thể định hướng điều tra HGETALL/SMEMBERS/LRANGE nặng.

Nó vẫn **không đo chính xác kích thước reply per-client**; cần kết hợp workload telemetry và network metrics.

### 21.4. Phân rã thời gian end-to-end

~~~text
Total Redis call latency =
  connection/pool wait
  + queue trong client
  + network request
  + wait/execute trên server
  + network response
  + decode/processing phía client
~~~

Đây là phân rã logic, một số giai đoạn có thể chồng lấn trong pipelining/async execution. Khi tối ưu, nên đo từng phần hoặc dùng tracing phù hợp thay vì chỉ tăng command timeout.

## 22. Redis Cluster/Sentinel: kết nối theo node và phản ứng khi failover

Trong Redis Cluster, application có thể kết nối tới nhiều nodes để định tuyến theo hash slots. Số connections phải được dự toán theo **số JVM, số nodes, vai trò primary/replica, pool và background monitoring**.

### 22.1. maxclients là giới hạn của từng Redis process

Mỗi node Redis có connections và maxclients riêng. Một primary có thể hết connections trong khi node khác còn dư.

Một dashboard chỉ lấy giá trị **connected_clients trung bình toàn Cluster** có thể che giấu nút thắt trên một node.

### 22.2. Resharding và failover tạo connection churn

Khi topology thay đổi, client Cluster-aware có thể refresh topology và reconnect. Nếu hàng trăm JVM đồng loạt làm vậy, peak connection setup/backlog có thể tăng.

Cần jittered reconnection, bounded retries và đủ headroom, không chỉ tăng tcp-backlog.

### 22.3. Sentinel cũng có connections quản trị

Trong mô hình Redis Sentinel, ứng dụng có thể duy trì connections tới Sentinels để khám phá primary và tới Redis để thực thi commands. Khi failover, cần đóng/chuyển connections đúng cách, tránh pool cũ bị giữ mãi.

### 22.4. Replica đọc chậm ảnh hưởng primary memory

Một replica trên node khác tiêu thụ chậm có thể tăng replication buffers trên primary. Nhìn cả node primary và replica, chứ không chỉ client Java nào phát request tại thời điểm Redis RAM tăng.

### 22.5. Managed Redis

Dịch vụ managed Redis có thể ẩn CONFIG SET, CLIENT KILL hoặc một số memory metrics và đặt connection limits ở proxy/tầng dịch vụ khác. Phải ưu tiên quota, dashboards và quy trình provider hỗ trợ; không suy đoán maxclients chỉ từ Redis version.

## 23. Bảo mật và hành vi vận hành nguy hiểm

Không để Redis port mở công khai. Connections độc hại có thể chiếm descriptors, tạo request buffers lớn hoặc giữ output replies chưa đọc, gây DoS ngay cả trước khi thực thi commands có tác dụng phụ.

### 23.1. ACL, TLS và network isolation

- Giới hạn mạng được kết nối tới Redis.
- Dùng Redis ACL và TLS theo threat model.
- Phân quyền commands nguy hiểm như CONFIG và CLIENT KILL.
- Không log credentials hoặc client addresses nhạy cảm ngoài phạm vi cho phép.
- Theo dõi connection floods, authentication failures và bandwidth anomalies.

### 23.2. CLIENT KILL có thể cắt ngang operation

Redis có command quản trị:

~~~redis
CLIENT KILL ID 42
~~~

**Không chạy trên production để thử**. Một connection có thể chứa các writes đã được xử lý nhưng reply chưa tới client. Đóng connection khiến Java nhận lỗi/timeout và có thể không biết tác vụ non-idempotent đã xảy ra chưa.

### 23.3. CLIENT PAUSE không phải phép kiểm tra vô hại

CLIENT PAUSE có thể ảnh hưởng processing/traffic của nhiều clients, thường không phù hợp để thử sự cố trên production. Fault injection chỉ nên làm trên Redis test chuyên dụng.

### 23.4. Tăng buffer không giải quyết tấn công

Nếu một client cố ý gửi lệnh có reply rất lớn rồi không đọc, tăng hard limit làm tăng cơ hội client đó giữ RAM. Cần authentication, limits, workload isolation, monitoring và chính sách đóng/giới hạn đúng.

## 24. Runbook: quá nhiều kết nối hoặc bộ đệm đầu ra tăng

Khi ứng dụng báo Redis timeout/connection reset, hãy ưu tiên **thu thập bằng chứng, phân loại đúng nguyên nhân rồi mới thay đổi cấu hình**. Một sự cố có thể đồng thời có nhiều nguyên nhân; ví dụ failover tạo reconnect storm, server gần maxclients và replica cũng đang full resync.

### Bước 1 — Xác định node, phiên bản và phạm vi ảnh hưởng

~~~bash
redis-cli INFO server
redis-cli INFO replication
redis-cli INFO clients
~~~

Ghi nhận:

- Redis standalone, Sentinel hay Cluster.
- Primary/replica role và địa chỉ node.
- Redis version và uptime.
- Thời điểm xảy ra lỗi so với deploy/failover/network incident.
- Lỗi xuất hiện trên mọi Java instances hay chỉ một AZ/service.

Không áp dụng cấu hình một node giả định cho cả Cluster khi sự cố chỉ có trên một shard.

### Bước 2 — Có phải chạm giới hạn connections?

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
redis-cli INFO stats
~~~

Quan sát **connected_clients** và delta(**rejected_connections**). Trên host, kết hợp số file descriptors đang mở, ulimit/OS service limits, TCP listen queue overflow và connect errors.

Nếu connected_clients chạm ngưỡng, điều tra số JVM và connections mỗi JVM; không vội tăng maxclients khi có connection leak.

### Bước 3 — Có phải output buffer của client đang tăng?

~~~bash
redis-cli CLIENT LIST TYPE NORMAL
redis-cli CLIENT LIST TYPE PUBSUB
redis-cli CLIENT LIST TYPE REPLICA
redis-cli INFO memory
~~~

Tìm **omem, oll, obl, tot-mem** tăng theo thời gian và nhóm client bị ảnh hưởng.

Cần phân biệt:

- NORMAL: reply lớn, pipeline dồn, ứng dụng không đọc.
- PUBSUB: fanout rate vượt khả năng xử lý subscriber.
- REPLICA: network/replica I/O chậm, khả năng rơi vào vòng resync.

Không xem CLIENT LIST omem=0 ở một thời điểm là chứng minh không từng có buffer spike.

### Bước 4 — Có phải query/input buffer quá lớn?

Nếu **qbuf/qbuf-free** cao, xem command payload size, request framing, pipeline command count và giới hạn input buffer theo Redis version.

Một client gửi chuỗi payload khổng lồ có thể gây memory spike dù không có output pending. Thay đổi output limit không tác động trực tiếp vào nguyên nhân ấy.

### Bước 5 — Có phải Redis chạy command chậm?

~~~bash
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
~~~

So sánh server-side execution với end-to-end call latency. Nếu SLOWLOG không có gì nhưng Java timeout và omem tăng, điều tra mạng/client processing trước khi tối ưu thuật toán Redis.

### Bước 6 — Có phải network hoặc application event loop chậm?

Thu thêm:

- Network egress Redis, ingress Java/replica.
- RTT, packet loss, TCP retransmissions.
- Java event loop latency/thread dumps.
- Callback xử lý lâu, GC pauses và queue depth.
- Size của từng response/message.
- Pipelining in-flight commands và connection pool waits.

Nếu Java decoder hoặc Pub/Sub callback block, Redis server chưa chắc có slow command.

### Bước 7 — Kiểm tra memory headroom và limit

~~~bash
redis-cli CONFIG GET client-output-buffer-limit
redis-cli CONFIG GET maxmemory-clients
redis-cli INFO memory
~~~

Nếu phiên bản không hỗ trợ maxmemory-clients, ghi nhận tính năng thiếu thay vì giả định giá trị 0. Dự toán worst-case tổng clients × pending bytes, RSS và margin cho AOF/replication.

### Bước 8 — Ưu tiên sửa nguyên nhân gốc

| Chẩn đoán | Hướng xử lý ưu tiên |
| --- | --- |
| Nhiều connections do leak | Reuse, close đúng lifecycle, giảm churn |
| Autoscaling tạo connection burst | Giảm peak per JVM, jitter reconnect, nâng headroom có kiểm soát |
| Pub/Sub callback chậm | Bounded queue, nonblocking callback, xử lý/coalesce nhanh, mất notification có fallback |
| Normal reply quá lớn | Pagination, chọn fields, giới hạn payload |
| Pipeline không giới hạn | Batch size, semaphore/in-flight limit, backpressure |
| Replica chậm | Mạng, CPU/disk replica, backlog và full-sync planning |
| TCP accept backlog overflow | Kiểm tra listen backlog/kernel network và tốc độ accept |
| Redis command thật sự chậm | Tối ưu command/data structure, đo SLOWLOG/LATENCY |
| Tổng client memory lớn | Giảm connections/queues, cân nhắc maxmemory-clients khi hỗ trợ |
| Redis memory sát cgroup limit | Capacity planning, tách workload, không chỉ nâng buffer |

### Bước 9 — Rollout thay đổi có kiểm chứng

Nếu cần thay limit, đánh giá trên **staging/canary**:

1. Chọn SLO: lỗi kết nối, p99, max client memory, message loss chấp nhận được.
2. Đo baseline kết nối, omem, network và API latency.
3. Thay đổi một biến quan trọng mỗi lần.
4. Thử tải đại diện, bao gồm slow consumer và reconnect burst.
5. Xác minh không xuất hiện OOM-kill, reconnect storm hoặc mất dữ liệu nghiệp vụ.
6. Chuẩn bị rollback và trạng thái quan sát được sau rollback.

### Bước 10 — Kết luận bằng số liệu

Một thay đổi nên được đánh giá qua:

- Delta rejected_connections.
- Connected_clients peak và per-node distribution.
- Output buffer growth/drain rate.
- Client disconnection count và nguyên nhân từ logs.
- Pub/Sub overflow / consumer lag.
- Replica full/partial sync frequency.
- Heap/RSS của Java và Redis.
- Redis p95/p99 và HTTP API p95/p99.
- Database refill/load và business correctness.

## 25. Case study: Pub/Sub subscriber chậm gây disconnect hàng loạt

Một hệ thống e-commerce sử dụng Redis Pub/Sub để gửi thông báo vô hiệu hóa cache trong các Java services.

~~~text
Redis Pub/Sub message size:        4 KiB trung bình
Publish rate:                   5.000 messages/s
Số Java subscriber instances:      20
Pub/Sub hard output limit:       32 MiB (minh họa)
Pub/Sub soft limit:               8 MiB / 60 giây
Một nhóm JVM có callback xử lý:   300 ms/message
~~~

### 25.1. Fanout tạo output lớn

Mỗi subscriber nhận payload logic gần:

\[
4\text{ KiB}\times5000\approx19.5\text{ MiB/s}
\]

Toàn bộ 20 subscribers có tổng payload gần:

\[
20\times19.5\approx390.6\text{ MiB/s}
\]

Đây là số **payload lý thuyết**, chưa cộng protocol/network overhead và những tối ưu/kết cấu triển khai.

### 25.2. Callback xử lý 300 ms/message là quá chậm

Nếu subscriber xử lý tuần tự một message trong 300 ms, tốc độ xử lý chỉ khoảng:

\[
1/0.3\approx3.3\text{ messages/s}
\]

Chênh lệch rất lớn so với 5.000 messages/s được gửi đến subscriber. Nếu Java không tách socket reading và workload nặng phù hợp, connection có thể mất khả năng nhận/tiêu thụ.

### 25.3. Chỉ tăng hard limit từ 32 MiB lên 512 MiB có cứu được không?

Không giải quyết gốc. Nếu subscriber không thể nhận/xử lý đủ nhanh, backlog vẫn tăng theo thời gian. Limit lớn làm Redis giữ thêm memory trước khi đóng; với 20 subscribers cùng chậm, risk OOM cao hơn.

### 25.4. Khắc phục theo thứ tự ưu tiên

1. Xác định có thật **callback thread** đang chặn event loop không bằng tracing/thread dumps.
2. Tách socket I/O khỏi xử lý cache invalidation; callback chỉ enqueue không blocking.
3. Giới hạn queue; nếu mất một invalidation, đánh dấu local cache không còn tin cậy và refresh theo quy trình.
4. Coalesce messages trùng key hoặc phát event ở cấp generation/bucket khi đúng semantics.
5. Giảm message size, tránh payload thừa.
6. Phân phối Pub/Sub topology phù hợp (sharded Pub/Sub khi Cluster thích hợp).
7. Nếu cần replay/ACK, chuyển sang Redis Streams/broker phù hợp.
8. Đo lại p99, overflow count, Redis omem và reconnect frequency.

### 25.5. Khắc phục không được làm cache sai âm thầm

Nếu Pub/Sub là cơ chế duy nhất thông báo dữ liệu đã thay đổi, một disconnect có thể khiến local caches **stale vô thời hạn** nếu không có TTL/fallback hoặc resynchronization logic. Thay đổi giải pháp phải bảo vệ correctness, không chỉ giữ connected_clients đẹp.

## 26. Cảnh báo, dashboard và chính sách năng lực vận hành

Một dashboard phù hợp nên có các nhóm:

| Nhóm | Tín hiệu cần đo | Câu hỏi |
| --- | --- | --- |
| Connection count | connected_clients/maxclients per node | Node nào gần limit? |
| Connection churn | total_connections_received và rejected_connections delta | Có reconnect storm/leak? |
| Client buffers | max/percentile omem, oll, qbuf, tot-mem theo class | Loại client nào đang giữ RAM? |
| Client aggregate memory | mem_clients_normal và maxmemory-clients nếu hỗ trợ | Nhiều clients cùng chiếm quá nhiều memory? |
| Redis memory | used_memory_rss, mem_not_counted_for_evict | Có risk OOM ở host/container? |
| Network | Outbound/inbound throughput, loss, RTT, retransmits | Client chậm vì đường truyền? |
| Pub/Sub | Message rate, subscription count, queue depth, overflow | Subscriber có theo kịp? |
| Replication | Offset gap, buffers, sync_full/partial | Replica có vòng full resync? |
| Command | SLOWLOG, INFO commandstats, LATENCY | Command thật sự chậm? |
| Java | Pool waits, in-flight, event loop delay, heap/GC | Ứng dụng đọc kịp? |
| Availability | Connection errors, API error rate, p99 | Người dùng bị ảnh hưởng thế nào? |

### 26.1. Đo theo peak chứ không chỉ trung bình

Một kết nối Pub/Sub giữ 500 MiB và 999 connections giữ 0 MiB tạo trung bình chỉ 0,5 MiB/connection, dễ che giấu một slow consumer. Cần xem **max/percentiles và top offenders** theo thời gian, với sampling có kiểm soát.

### 26.2. Sự kiện cần gắn nhãn thời điểm

- Deploy/restart Java.
- Redis restart/failover.
- Cluster reshard hoặc node autoscale.
- AOF rewrite/BGSAVE/replication full sync.
- Batch job/marketing campaign.
- Thay đổi TLS/proxy/firewall.
- Thay connection/buffer limits.

Một sự kiện trùng thời điểm không tự chứng minh nguyên nhân nhưng giúp khoanh vùng điều tra.

### 26.3. Chọn cảnh báo hành động được

- connected_clients sát effective maxclients và đang tăng.
- rejected_connections tăng liên tục.
- Một class output buffer duy trì mức cao và tăng.
- Client aggregate memory/RSS sắp vượt ngân sách.
- Pub/Sub overflow hoặc resubscribe tăng.
- Replica link disconnect và sync_full lặp lại.
- Java pool acquisition timeout hoặc event loop blocked.
- API p99 vượt SLO.

Không chỉ cảnh báo “Redis has 1000 clients” nếu hệ thống bình thường có 5000 clients với đủ headroom.

## 27. Bài thực hành trên Redis local/staging

Chỉ thực hiện trên **Redis test độc lập, dữ liệu giả lập**, không làm trên production. Các ví dụ dùng localhost:6379 nhưng có thể điều chỉnh theo lab. Không mở hàng chục nghìn connections hay tạo replies hàng GiB chỉ để chứng minh một limit; dùng tải nhỏ rồi suy ra bằng công thức.

### Bài 1 — Kiểm tra giới hạn client

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
redis-cli INFO stats
~~~

Ghi lại maxclients, connected_clients và rejected_connections. Vì sao Redis maxclients vẫn có thể bị hạn chế bởi OS file descriptors?

### Bài 2 — Tên client và thông tin connection

Trên redis-cli kết nối Redis test:

~~~bash
redis-cli CLIENT SETNAME perf-010-lab
redis-cli CLIENT GETNAME
redis-cli CLIENT INFO
~~~

Xác định id, age, idle, addr, qbuf, omem, oll và tot-mem nếu phiên bản có hỗ trợ. Những field nào có thể thay đổi khi client gửi command?

### Bài 3 — Phân nhóm connections

~~~bash
redis-cli CLIENT LIST TYPE NORMAL
redis-cli CLIENT LIST TYPE PUBSUB
redis-cli CLIENT LIST TYPE REPLICA
~~~

Nếu lab không có replica/subscriber, danh sách tương ứng có thể rỗng. Không tạo replica production chỉ để kiểm tra.

### Bài 4 — Diễn giải hard và soft limits

Cho:

~~~conf
client-output-buffer-limit pubsub 32mb 8mb 60
~~~

Phân tích: (a) buffer 6 MiB trong hai phút; (b) 10 MiB trong 5 giây rồi xuống 1 MiB; (c) 10 MiB liên tục 65 giây; (d) 36 MiB trong một giây. Khi nào Redis có thể ngắt connection và giới hạn nào được kích hoạt?

### Bài 5 — Tính Pub/Sub fanout

Một publisher phát 1.000 messages/s, mỗi message 16 KiB, có 12 subscribers:

\[
1000\times16\times12=192000\text{ KiB/s}
\]

Đổi sang MiB/s. Vì sao network có thể bão hòa dù message rate của một publisher không quá lớn?

### Bài 6 — Phân biệt query buffer và output buffer

Hai dòng mô phỏng:

~~~text
id=91 qbuf=8388608 obl=0 oll=0 omem=0
id=92 qbuf=0 obl=0 oll=100 omem=52428800
~~~

Connection nào có nhiều input/request bytes, connection nào đang giữ replies? Vì sao tăng client-output-buffer-limit không chữa trường hợp đầu?

### Bài 7 — Đọc delta rejected_connections

Gọi:

~~~bash
redis-cli INFO stats
~~~

Nếu counter tăng từ 20 lên 35 sau năm phút, có bao nhiêu rejected connections trong cửa sổ đó? Nếu Redis restart giữa hai lần, tại sao không được trừ counter như bình thường?

### Bài 8 — Điều tra connection leak

20 JVM services lẽ ra mỗi cái giữ năm connections nhưng connected_clients tăng từ 120 lên 900 sau nhiều giờ trong khi QPS ổn định. Xây phương án tìm leak bằng client names, age/idle, lifecycle RedisClient, deployment và TCP connection telemetry.

### Bài 9 — SLOWLOG so với Java timeout

~~~bash
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
~~~

Nếu Java timeout sau hai giây nhưng Redis chỉ tốn hai mili giây thực thi command, hãy nêu ít nhất năm nguyên nhân khác và metrics cần thu thập.

### Bài 10 — Giảm kích thước reply

Trên Redis test:

~~~bash
redis-cli HSET lab:perf:profile:1 name Alice city Hanoi version 3
redis-cli HGETALL lab:perf:profile:1
redis-cli HMGET lab:perf:profile:1 name version
~~~

So sánh HGETALL với chỉ lấy những fields cần. Với List, Sorted Set và Streams lớn, đề xuất pagination/cursor hoặc COUNT phù hợp.

### Bài 11 — Dự toán pipeline replies

Một Java batch gửi 10.000 GET; reply trung bình 12 KiB. Ước lượng payload gần **117 MiB**. Đề xuất batch size nhỏ hơn và chiến lược giới hạn in-flight bytes, đồng thời theo dõi memory của cả JVM lẫn Redis.

### Bài 12 — Dự toán connections khi autoscaling

Cho:

~~~text
JVM instances:                    80
Connections API/JVM:               6
Pub/Sub connection/JVM:            2
Blocking consumer connection/JVM:  1
Admin/replication reserve:        100
~~~

Tính connections ổn định: \(80\times(6+2+1)+100=820\). Nếu rolling deployment tạm có 1,5 lần số JVM, cần dự trù bao nhiêu connections? Vì sao vẫn cần xem OS FD limits?

### Bài 13 — Bounded Pub/Sub queue trong Java

Dùng class **BoundedInvalidationSubscriber** ở mục 19 trên test. Tạo nhiều invalidation messages hơn capacity queue 1.000, kiểm tra cờ resyncRequired bật và thiết kế quy trình refresh cache khi reconnect/overflow.

### Bài 14 — Pub/Sub so với Streams

Một hệ thống phát 5.000 notifications/s nhưng consumer phải ACK và có replay sau downtime. Giải thích vì sao Pub/Sub không đáp ứng, và phác họa thiết kế Redis Streams: XADD, XREADGROUP, XACK, pending recovery và retention.

### Bài 15 — Replica chậm

Primary phát 18 MiB/s, replica nhận được 6 MiB/s, backlog 256 MiB. Tính tồn đọng logic tăng 12 MiB/s; giải thích vì sao replication backlog hỗ trợ **reconnect**, còn output buffers liên quan **kết nối đang nhận chậm**.

### Bài 16 — maxmemory-clients

Giả sử 1.500 clients mỗi client dùng trung bình 1 MiB; tổng memory xấp xỉ 1,5 GiB dù chưa client nào vượt output hard limit. Nêu vai trò aggregate limit trên Redis version hỗ trợ, và tại sao đóng clients có thể gây lỗi hoặc mất Pub/Sub messages.

### Bài 17 — Thiết kế production capacity

Một Redis Cluster có bốn primary, 80 Java instances, Pub/Sub cache invalidation và sáu read replicas. Lập kế hoạch:

- Connection budget và OS file descriptors cho từng node.
- Normal/replica/pubsub output limits và client memory budget.
- Metrics qbuf, omem, tot-mem, RSS, network, pool waits.
- Fall back khi Pub/Sub reconnect làm mất invalidation.
- Bounded pipeline, queues và concurrency.
- Idempotency khi non-idempotent write mất reply.
- Canary rollout, rollback và SLO kiểm chứng.

## 28. Câu hỏi tự đánh giá

1. Redis thực thi command nhanh có bảo đảm Java nhận reply nhanh không?
2. maxclients giới hạn điều gì?
3. maxclients có bằng số người dùng HTTP online không?
4. Vì sao OS file descriptor limit có thể thấp hơn maxclients mong muốn?
5. Tăng maxclients có tự tăng Redis throughput không?
6. tcp-backlog khác maxclients như thế nào?
7. tcp-keepalive có thay thế command timeout không?
8. Connection timeout khác pool acquisition timeout ở đâu?
9. Query buffer giữ dữ liệu nào?
10. Output buffer giữ dữ liệu nào?
11. qbuf và omem trong CLIENT LIST khác nhau ra sao?
12. Omem có đo đầy đủ kernel TCP send buffer không?
13. Hard limit và soft limit khác nhau thế nào?
14. Cấu hình pubsub 32mb 8mb 60 nghĩa là gì?
15. Normal 0 0 0 có đảm bảo client không thể gây OOM không?
16. Vì sao replica và Pub/Sub có class output buffer riêng?
17. maxmemory-clients khác client-output-buffer-limit ở phạm vi nào?
18. maxmemory có phải trần RSS tuyệt đối không?
19. connected_clients tăng có đủ chứng minh connection leak không?
20. rejected_connections cần đo theo cửa sổ như thế nào?
21. CLIENT LIST TYPE PUBSUB giúp điều tra gì?
22. Vì sao omem=10 MiB một lần chưa chứng minh slow consumer?
23. blocked_clients có phải số Pub/Sub subscribers đọc chậm không?
24. Tại sao HGETALL có thể tạo reply quá lớn?
25. SCAN có tạo snapshot nhất quán không?
26. Pipeline hàng trăm nghìn GET có thể gây vấn đề gì?
27. Async client có tự bảo đảm giới hạn in-flight không?
28. Pub/Sub có replay message bị lỡ khi subscriber disconnect không?
29. Callback nặng làm subscriber chậm đọc socket như thế nào?
30. Bounded queue overflow cần chiến lược gì để cache không sai âm thầm?
31. Streams consumer group khác Pub/Sub ở cơ chế recovery nào?
32. Replication backlog khác replica output buffer thế nào?
33. Tại sao replica có thể lặp lại disconnect và full sync?
34. mem_clients_slaves=0 có chứng minh replication không dùng RAM không?
35. SLOWLOG có tính thời gian mạng và Java decoding không?
36. LATENCY LATEST có đo TCP RTT không?
37. Vì sao CLIENT KILL có thể tạo kết quả bất định cho write?
38. Redis Cluster có một maxclients chung cho toàn cụm không?
39. Rolling deployment/failover tạo connection storm như thế nào?
40. Khi nào tăng output buffer hợp lý, khi nào phải giảm payload hoặc tăng tiêu thụ?
41. Đặt tên client theo service có lợi gì và cần tránh dữ liệu gì?
42. Nếu subscriber nhận 20 MiB/s nhưng chỉ xử lý 2 MiB/s, rủi ro nào xuất hiện?
43. Vì sao cần kiểm tra p99 API và Redis memory song song?
44. Nếu connection ngắt sau INCRBY, vì sao không retry mù?
45. Dashboard cần những chỉ số nào để phân biệt connection limit, slow consumer và slow command?

## 29. Tổng kết và checklist vận hành

Để Redis phục vụ nhiều clients mà vẫn có hiệu năng ổn định, hãy kiểm tra:

1. **Số connections:** đo connected_clients/maxclients trên từng node, OS file descriptors và headroom khi deploy/reconnect.
2. **Vị trí tích lũy bytes:** qbuf cao liên quan requests; omem/oll cao liên quan replies chờ truyền; kernel socket bytes là lớp khác.
3. **Policy theo client class:** normal, replica, pubsub có risk khác nhau; hard và soft limits phải khớp workload và memory budget.
4. **Nguyên nhân slow consumer:** khi sinh bytes nhanh hơn tốc độ đọc trong thời gian dài, chỉ tăng buffer sẽ trì hoãn disconnect.
5. **Java lifecycle:** reuse RedisClient, tách Pub/Sub/blocking connections phù hợp, giới hạn pipeline/batch/queue và có fallback khi mất invalidation.
6. **Đọc đúng metrics:** kết hợp INFO clients/stats/memory, CLIENT LIST, SLOWLOG, LATENCY và host/network/client telemetry.
7. **Giữ tính đúng:** Pub/Sub thiếu durable replay; replica có thể cần resync; timeout hoặc ngắt connection sau write có thể tạo kết quả bất định.

**Điểm cần nhớ:** **maxclients** giới hạn **số kết nối**, **client-output-buffer-limit** giới hạn **bộ nhớ reply của từng connection theo loại**, còn **maxmemory-clients** (khi được Redis version hỗ trợ) giới hạn **tổng memory clients trong phạm vi cơ chế**. Slow consumer có thể làm output buffer tăng dù Redis thực thi command rất nhanh. Vì thế hãy giảm payload/fanout, tăng khả năng nhận, dùng bounded backpressure và quan sát theo thời gian; không chỉ tăng giới hạn rồi chấp nhận RAM tăng mãi.

Tài liệu tham khảo chính thức: [Redis client handling](https://redis.io/docs/latest/develop/reference/clients/), [Redis configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/), [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/), [INFO](https://redis.io/docs/latest/commands/info/), [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/) và [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/).
