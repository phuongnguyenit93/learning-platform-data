# MONITOR, chi phí quan sát và hạn chế dữ liệu nhạy cảm trong Redis

> **Chương:** Quan sát vận hành  
> **Chủ đề:** Redis `MONITOR`, khả năng quan sát lệnh trong thời gian thực, overhead hiệu năng, dữ liệu nhạy cảm trong key/arguments, ACL/TLS, chiến lược thu thập có kiểm soát và các phương án thay thế như `INFO commandstats`, `SLOWLOG`, `LATENCY`.  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS` — tìm hiểu Redis như hệ thống khóa–giá trị có String, Hash, Set, Sorted Set, Streams, TTL và persistence; thiết kế cache, replication, clustering, Java client, vận hành và chẩn đoán hiệu năng.

Khi dịch vụ Java có lúc tăng latency hoặc gửi lệnh không như mong đợi, một người vận hành muốn nhìn ngay “Redis đang nhận lệnh gì?”. Redis cung cấp `MONITOR` để stream các lệnh được server xử lý theo thời gian thực. Đây là công cụ chẩn đoán rất mạnh, nhưng cũng là một trong những công cụ **dễ gây ra sự cố mới** nếu sử dụng sai.

Hãy xét key `auth:session:eyJ...`, lệnh `SET payment:token:... ...` hoặc một `EVAL` có script/arguments chứa dữ liệu riêng tư. Nếu MONITOR phát ra tên key hoặc giá trị và người vận hành chuyển output vào terminal recording, shell pipe, dashboard, ticket hay nền tảng log tập trung, dữ liệu đó có thể đi xa hơn Redis và tồn tại lâu hơn TTL vốn có. Đồng thời, Redis phải xử lý và truyền một luồng văn bản theo traffic lệnh; trên node tải lớn, chính việc quan sát cũng có thể làm tăng CPU, network traffic và độ trễ.

**Nguyên tắc của bài:** sử dụng `MONITOR` như **debugger ngắn hạn có phê duyệt**, không phải hệ thống metrics/audit log mặc định. Nếu câu hỏi có thể được trả lời bằng thống kê tổng hợp hoặc tracing phía ứng dụng, hãy ưu tiên phương án ít lộ dữ liệu và ít overhead hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `MONITOR` làm gì và luồng kết quả có ý nghĩa gì.
2. Phân biệt **command stream**, **log chậm**, **latency event**, **metrics tổng hợp** và **distributed tracing**.
3. Đọc đúng timestamp, database index, địa chỉ client, command và các arguments của một dòng MONITOR.
4. Biết MONITOR không phản ánh response/result, không đo trực tiếp thời gian thực thi và không phải lịch sử bền vững.
5. Phân tích chi phí CPU, output buffers, network, terminal và client khi MONITOR hoạt động.
6. Giải thích vì sao `grep`/lọc đầu ra phía client **không giảm công việc MONITOR trên Redis**.
7. Nhận diện dữ liệu nhạy cảm trong key names, values, script arguments và thông tin client.
8. Hiểu giới hạn của redaction và không cho rằng mọi thông tin bí mật đều bị Redis tự động che.
9. Áp dụng ACL least privilege, TLS, kiểm soát truy cập và quy trình xử lý dữ liệu thu được.
10. Dùng `INFO commandstats`, `INFO stats`, `SLOWLOG`, `LATENCY` và `CLIENT LIST` theo đúng mục đích.
11. Xây dựng quy trình quan sát an toàn trên môi trường Redis đơn, replica và Redis Cluster.
12. Đo overhead MONITOR bằng benchmark cô lập và đọc kết quả đúng.
13. Tổ chức Java Jedis instrumentation mà không ghi key/value nhạy cảm.
14. Lập runbook khi MONITOR bị quên, có dấu hiệu rò rỉ hoặc khiến p99 tăng.

## 2. MONITOR là gì và không phải gì?

`MONITOR` là Redis command cho phép một connection nhận **luồng sự kiện văn bản về các lệnh đang được server xử lý**. Công cụ này thường được dùng khi cần hiểu đường đi của request, tên lệnh, key pattern và tần suất tương đối trong một giai đoạn ngắn.

```text
               Client Java A -----+
                                   |
               Client Java B -----+--> Redis server --> MONITOR connection
                                   |                  (luồng lệnh quan sát)
               Worker process ----+
```

Nó đặc biệt hữu ích để điều tra:
- Ứng dụng có lặp `GET` hoặc `HGETALL` ngoài dự kiến không?
- Có lệnh `KEYS`/`HGETALL` trên object lớn hoặc một chuỗi `SCAN` thiếu giới hạn không?
- Một request nghiệp vụ có gửi thêm `EXPIRE`/`SET` bất ngờ?
- Một batch có thật sự đi tới đúng Redis node?
- Một client dùng đúng database index (trên standalone Redis), đúng namespace hoặc pattern key chưa?
- Có retry storm làm Redis nhận một lệnh rất nhiều lần?

**MONITOR không phải:**
- Profiler xác định lệnh nào mất chính xác N microseconds.
- Distributed trace có đủ span, HTTP request ID và kết quả từng command.
- Durable audit log bảo đảm không bỏ sót hoặc replay.
- Công cụ xác thực một write đã commit bền trên đĩa/replica.
- Phương thức quan sát không tốn tài nguyên.
- Cách an toàn mặc định để thu toàn bộ dữ liệu giao dịch thật.

Theo tài liệu Redis, vì overhead có thể rất lớn, `MONITOR` nên chỉ được dùng như **debugging tool**.

## 3. Cú pháp và cách chạy

Cú pháp:

```redis
MONITOR
```

Ví dụ trên **Redis lab cô lập**:

```bash
redis-cli -h 127.0.0.1 -p 6379 MONITOR
```

Connection này tiếp tục nhận luồng output cho tới khi người dùng ngắt hoặc connection đóng. Trong một terminal khác, gửi vài lệnh thử bằng **chính key lab**:

```bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:obs:009:greeting hello
redis-cli -h 127.0.0.1 -p 6379 GET lab:obs:009:greeting
redis-cli -h 127.0.0.1 -p 6379 EXPIRE lab:obs:009:greeting 120
```

Một đầu ra minh họa:

```text
OK
1795903201.123456 [0 127.0.0.1:52144] "SET" "lab:obs:009:greeting" "hello"
1795903201.156789 [0 127.0.0.1:52150] "GET" "lab:obs:009:greeting"
1795903201.188901 [0 127.0.0.1:52158] "EXPIRE" "lab:obs:009:greeting" "120"
```

Các timestamp, port và địa chỉ trong ví dụ là **giả định**, không phải output thực tế được ghi từ hệ thống người đọc. Nhấn **Ctrl+C** để đóng phiên MONITOR; bảo đảm kiểm tra connection đã kết thúc.

### 3.1. MONITOR là phiên chạy lâu dài

Không dùng `MONITOR` trong cùng connection với luồng request nghiệp vụ rồi mong tiếp tục đọc/ghi thông thường như `GET`. Connection đã chuyển sang chế độ stream dành cho quan sát. Sử dụng một kết nối **riêng biệt**, với timeout và vòng đời quản lý riêng khi thực hiện trên lab.

### 3.2. Không nhầm MONITOR với lệnh shell trên host

`redis-cli MONITOR` gọi Redis command trên server. Chạy lệnh này từ một máy ở xa vẫn tạo **công việc quan sát trên Redis server** và network traffic từ Redis tới client. Không có chuyện “chạy trên máy cá nhân thì server không tốn CPU”.

## 4. Giải thích một dòng MONITOR

Ví dụ:

```text
1795903201.123456 [0 10.10.1.23:50122] "HSET" "lab:obs:009:profile" "theme" "dark"
```

| Thành phần | Diễn giải | Giới hạn |
| --- | --- | --- |
| `1795903201.123456` | Timestamp thời điểm server quan sát lệnh, giây Unix và phần thập phân | Không phải command duration |
| `[0 ...]` | Redis logical database index | Redis Cluster chỉ dùng DB 0 |
| `10.10.1.23:50122` | Địa chỉ/cổng kết nối client theo cách server nhìn thấy | Có thể là proxy/NAT, không phải end user |
| `HSET` | Command Redis | Không cho biết lệnh thành công hay thất bại |
| `lab:obs:009:profile` | Key argument | Key thực tế có thể chứa PII/token |
| `theme`, `dark` | Field/value arguments | Có thể chứa bí mật hoặc dữ liệu cá nhân |

### 4.1. Timestamp không phải latency

Nếu hai dòng xuất hiện cách nhau 20 milliseconds, **không thể suy ra** lệnh trước chạy 20 milliseconds. Khoảng cách có thể do client gửi không đều, network, scheduling, queue, server contention hoặc thời gian giữa hai yêu cầu.

Muốn đo command latency, dùng `SLOWLOG` hoặc `LATENCY HISTOGRAM` khi hỗ trợ, và đo client RTT. Đừng tạo histogram latency bằng cách trừ timestamp của hai dòng MONITOR liên tiếp.

### 4.2. MONITOR không chứa command reply

MONITOR có thể thấy:

```text
"GET" "lab:obs:009:greeting"
```

nhưng **không tự hiển thị** giá trị trả về của `GET`. Do đó không dùng MONITOR làm nguồn xác minh nghiệp vụ “Redis trả v1 hay v2” hay audit log đầy đủ request–response.

### 4.3. IP client không phải danh tính người dùng cuối

Trong ứng dụng Java có pool, Redis thấy IP/port của service, sidecar hoặc proxy. Nhiều HTTP users có thể dùng một Redis connection, và một HTTP request có thể dùng nhiều connections. Không suy kết luận định danh người dùng chỉ từ địa chỉ client của MONITOR.

## 5. MONITOR không nhất thiết nhìn thấy mọi thứ

Tài liệu Redis nêu rằng **một số lệnh/đối số có thể bị lược bỏ hoặc che** vì lý do bảo mật và triển khai. Format/visibility có thể thay đổi theo Redis version và managed provider.

Không giả định:
- Mọi lệnh nội bộ replication, Lua/Function, module hoặc hoạt động server-side đều hiện ra thành một chuỗi có thể replay.
- Tất cả credentials đều được in hoặc đều bị che một cách hoàn hảo.
- MONITOR là lịch sử đầy đủ kể cả khi connection mất mạng.
- Một node Redis Cluster có thể thấy lệnh trên tất cả sharded nodes khác.
- Mọi RESP type, binary payload và client protocol field đều giữ nguyên có thể parse dễ dàng từ text output.

**Quy tắc an toàn:** chỉ cần biết một số đường lệnh **có thể** lộ values là đủ để coi toàn bộ output MONITOR có thể chứa dữ liệu nhạy cảm.

## 6. Vì sao MONITOR gây overhead?

Khi có một connection MONITOR, Redis phải hỗ trợ **ghi nhận/định dạng/phát nội dung lệnh** tới luồng quan sát cùng lúc xử lý traffic thông thường.

```mermaid
flowchart LR
    A["N requests/s"] --> B["Redis command processing"]
    B --> C["MONITOR command formatting"]
    C --> D["Monitor output buffer"]
    D --> E["Network egress"]
    E --> F["Terminal / Collector"]
    B --> G["Normal client replies"]
```

Các nguồn chi phí:
1. **CPU:** biểu diễn command/arguments thành text; nhiều lệnh nhỏ/throughput lớn làm tổng overhead tăng.
2. **Allocation và memory:** buffers cho client đang xem MONITOR; client nhận chậm có thể tăng pending output.
3. **Network:** truyền thêm một bản thông tin lệnh tới mỗi monitor client.
4. **Scheduling/event loop:** ghi/flush thêm output có thể cạnh tranh với command processing và I/O.
5. **Client/collector:** parse, lưu, nén và vận chuyển log tiêu tài nguyên ngoài Redis.
6. **Operational risk:** console/log capture vô tình chứa thông tin bảo mật.

Độ lớn overhead không có một tỷ lệ cố định. Nó phụ thuộc `commands/s`, kích thước args, số monitor connections, băng thông mạng, Redis version và khả năng tiêu thụ luồng của người nhận. **Không dùng con số tăng CPU hay giảm throughput từ blog làm SLO chung cho mọi deployment.**

### 6.1. Hai monitor clients không miễn phí hơn một

Nếu hai người vận hành cùng bật MONITOR, Redis phải duy trì output tới cả hai connections. Khi traffic cao và arguments lớn, overhead mạng/memory có thể tăng đáng kể. Tránh mở nhiều phiên quan sát trùng mục tiêu.

### 6.2. Một lệnh lớn tạo output lớn

`SET big:key` với value rất dài hoặc command mang nhiều arguments có thể tạo output giám sát lớn hơn nhiều so với một `INCR`. Không chỉ nhìn `ops_per_sec` rồi dự đoán đủ network budget cho MONITOR.

### 6.3. Client nhận chậm là rủi ro riêng

Nếu MONITOR client bị nghẽn do terminal chậm, pipe xử lý chậm hoặc collector không nhận kịp, output có thể bị buffer hoặc connection bị đóng theo giới hạn server/version. Không dùng “client vẫn còn kết nối” làm bằng chứng không có memory pressure.

## 7. Đo overhead đúng cách trên Redis lab

Một thí nghiệm công bằng có thể chia ba giai đoạn **trên instance riêng**:

| Giai đoạn | Thay đổi | Chỉ số cần so sánh |
| --- | --- | --- |
| A — Baseline | Không có MONITOR | p50/p95/p99/p999, QPS, CPU, network |
| B — Một MONITOR | Một connection quan sát, collector tiêu thụ đều | Các chỉ số trên + monitor egress |
| C — MONITOR với args lớn | Workload có giá trị lớn nhưng dataset đã kiểm soát | CPU, bandwidth, buffer, latency |

Giữ nguyên Redis version, hardware, dataset, read/write ratio, pipeline, network path, AOF/RDB policy, số clients và thời gian đo. Nếu B chỉ chạy vào giờ ít tải còn A lúc peak, kết luận “MONITOR không ảnh hưởng” không có giá trị.

### 7.1. Điểm đo

- Redis `INFO stats`: `instantaneous_ops_per_sec`, `total_commands_processed`, `total_net_output_bytes`.
- `INFO cpu`: CPU user/system delta.
- `INFO clients`: số connected clients/blocked clients.
- `CLIENT LIST`: client output-buffer metrics, khi có quyền.
- Latency histogram/metrics trên client, đo Redis command RTT theo percentile.
- Host/network exporter: throughput, packet loss, CPU và memory.
- Java pool wait, exceptions và retry rates.

### 7.2. Không đặt MONITOR vào benchmark production

Muốn biết overhead trên production, ưu tiên mô phỏng traffic đại diện trong staging/canary cô lập. Chỉ dùng MONITOR trên production nếu incident thực sự cần nội dung command và đã có approval, giới hạn duration, quyền, dữ liệu và dừng khẩn cấp.

## 8. Lọc MONITOR phía client không làm Redis nhẹ hơn

Một ý tưởng thường gặp:

```bash
# Chỉ minh họa một anti-pattern; không dùng trên production.
redis-cli MONITOR | grep '"HGET"'
```

`grep` chỉ lọc **sau khi Redis đã tạo và gửi toàn bộ luồng MONITOR** tới client. Vì vậy:

- CPU formatting trên server vẫn phát sinh.
- Network traffic server→collector vẫn có thể chứa toàn bộ keys/arguments.
- Tất cả dữ liệu nhạy cảm đã đi tới client/pipe trước khi grep xử lý.
- Collector vẫn phải đọc, phân tích và bỏ phần lớn dữ liệu.
- Nếu pipe/collector gặp lỗi, dữ liệu có thể bị ghi xuống buffer/temp/log khác.

**Đây không phải server-side sampling/filtering.** Redis `MONITOR` không có tham số chính thức kiểu `MONITOR MATCH prefix SAMPLE 1%` để giới hạn overhead trên server. Không viết tài liệu vận hành giả định tính năng không tồn tại.

### 8.1. Cắt 100 dòng cũng không bảo đảm an toàn dữ liệu

Kỹ thuật `head -n 100` cắt output ở phía client; trong 100 dòng đó vẫn có thể có token hoặc dữ liệu riêng tư. Việc ghi vào file rồi xóa sau cũng không thể chắc chắn đã loại khỏi log aggregation, shell history hoặc backup. **Không lấy việc thu ít dòng làm lý do bỏ kiểm soát dữ liệu.**

## 9. Bề mặt dữ liệu nhạy cảm trong command stream

Không chỉ value mới chứa dữ liệu nhạy cảm. **Key name, field name, command arguments, script source, địa chỉ client** cũng có thể tiết lộ thông tin.

| Nguồn | Ví dụ kiểu dữ liệu có rủi ro | Vì sao nguy hiểm |
| --- | --- | --- |
| Key name | `user:email:alice@example.test` | Email xuất hiện trực tiếp trong trace |
| Session key | `session:<bearer-token>` | Token trong tên key có thể cấp quyền |
| String value | `SET profile:1 {"phone":"..."}` | Payload có PII |
| Hash field/value | `HSET user:1 phone ...` | Lộ thông tin liên hệ |
| Streams | `XADD orders * customerId ...` | Dữ liệu nghiệp vụ trong fields |
| Search/Vector | `FT.SEARCH` với truy vấn hoặc `PARAMS` | Query text, embedding payload |
| Scripts | `EVAL` kèm code/ARGV | Script source/arguments có thể chứa dữ liệu |
| Pub/Sub | `PUBLISH channel message` | Message đôi khi chứa nội dung riêng |
| Connection metadata | IP/port, client name | Hạ tầng, định danh service |
| Command names/frequency | `AUTH`, `ACL`, các lệnh quản trị | Tiết lộ hình thái vận hành; cách redaction tùy version |

Các ví dụ là **mẫu dữ liệu giả định**; không dùng token hoặc PII thật trong lab.

### 9.1. Không tin rằng “AUTH đã redacted nên an toàn”

Các phiên bản Redis có cơ chế hạn chế/che một số lệnh và arguments nhạy cảm. Nhưng chúng **không hiểu toàn bộ dữ liệu riêng tư do ứng dụng tự định nghĩa**. Redis không thể biết `SET cart:42 "user-email..."` có phải PII hay không.

Do đó phải coi kết quả MONITOR là **sensitive by default**, ngay cả khi command có tiếng tăm được che trong một version.

### 9.2. Hash key không đương nhiên xóa nguy cơ

Dùng hash của ID trong key có thể giảm lộ trực tiếp, nhưng còn khả năng liên kết, dictionary attacks hoặc log correlation. Đừng dựa vào “key không chứa tên thật” để quyết định MONITOR được xuất tự do.

### 9.3. Binary arguments gây vấn đề riêng

Dữ liệu binary/serialized có thể được escape hoặc hiển thị không dễ đọc. Không cho rằng dữ liệu không đọc bằng mắt là an toàn: base64/hex/dump có thể khôi phục, và parser tự viết có thể xử lý sai escaping.

## 10. Phân loại dữ liệu trước khi bật MONITOR

Đặt một policy tối thiểu:

- **Không được thu:** passwords, bearer tokens, session IDs mang quyền, private keys, thẻ thanh toán, dữ liệu sức khỏe, nội dung khách hàng nhạy cảm, bí mật trong Java config.
- **Có kiểm soát:** internal service IPs, key patterns, account IDs được băm, metadata vận hành cần truy vết.
- **Được phép trên lab:** keys/values sinh tổng hợp, prefix `lab:obs:009:` và không liên quan người dùng thật.

Trên production, không thể biết trước MONITOR sẽ chỉ thấy những command “an toàn” nếu instance phục vụ nhiều applications/tenants. Chính vì vậy **việc đặt whitelist output tại collector không làm việc bật MONITOR trở nên an toàn ngay từ nguồn**.

### 10.1. Data minimization

Thay vì lưu mỗi command:
- Dùng **counter** tổng hợp theo tên lệnh.
- Dùng latency histogram từ server/client.
- Dùng trace phía ứng dụng ghi **operation name + duration + safe request ID**, không ghi key/value.
- Chỉ thu key namespace đã sanitize **trên môi trường test** khi thật sự cần.
- Áp retention ngắn, encryption, auditing và access control cho mọi bản ghi chẩn đoán được phê duyệt.

## 11. MONITOR và quyền Redis ACL

`MONITOR` là lệnh debug/quan sát có khả năng hiển thị dữ liệu của nhiều applications. Không nên cấp quyền gọi lệnh này cho account ứng dụng, account dashboard thông thường hoặc người dùng chỉ cần xem metrics tổng hợp.

Nguyên tắc:
1. **Least privilege:** service Java bình thường không có quyền `MONITOR`.
2. **Break-glass:** nếu buộc dùng production, quyền tạm thời theo ticket, có expiry và audit.
3. **Separation of duties:** tài khoản metrics chỉ có những command đọc cần thiết; tài khoản debug sâu tách riêng.
4. **Network isolation:** chỉ cho admin endpoint qua network private.
5. **TLS:** bảo vệ traffic Redis và MONITOR khi truyền qua mạng không tin cậy.
6. **Credential handling:** không gắn password trực tiếp vào command line/shell history.
7. **User lifecycle:** thu hồi quyền/credential sau ca chẩn đoán.

### 11.1. Chặn MONITOR với ứng dụng

Một ACL policy nên **không cấp** `MONITOR` (hoặc deny tường minh theo chính sách), ngay cả khi account có quyền đọc một số key. Kiểm tra ACL categories/command permissions với **Redis version triển khai**; không mở `+@all` hay `+monitor` cho account chỉ cần `INFO`.

Ví dụ nguyên tắc, **không phải lệnh production để áp thẳng**:

```text
app-user:
  chỉ command/key patterns ứng dụng cần
  MONITOR: DENIED
  ACL administration: DENIED

metrics-user:
  INFO, metric commands cần thiết theo ACL và provider
  MONITOR: DENIED
  không có quyền đọc toàn bộ key/value

temporary-debug-user:
  MONITOR chỉ khi có phê duyệt
  network/TLS/retention/timebox
  quyền thu hồi sau incident
```

### 11.2. TLS không thay authorization

TLS ngăn kẻ thứ ba đọc đường truyền, nhưng **người có quyền xem MONITOR vẫn có thể nhìn arguments chứa bí mật**. Quyền truy cập output/terminal, quy trình chia sẻ logs và dữ liệu lưu lại vẫn cần bảo vệ.

## 12. MONITOR trên Redis Cluster và replica

Redis Cluster gồm nhiều primary/replica; `MONITOR` chạy trên một **node cụ thể** chỉ cho biết góc nhìn lệnh được xử lý tại **node ấy**, không có nghĩa tự quan sát toàn bộ 16.384 hash slots.

```mermaid
flowchart TB
    J["Cluster-aware Jedis"] --> P1["Primary P1: slots A"]
    J --> P2["Primary P2: slots B"]
    P1 --> R1["Replica R1"]
    P2 --> R2["Replica R2"]
    M["MONITOR trên P1"] -. observe .-> P1
    N["MONITOR trên P2"] -. observe .-> P2
```

### 12.1. Không diễn giải “không có lệnh” là client không gọi

Nếu client cluster-aware định tuyến key sang P2, MONITOR trên P1 sẽ không thấy lệnh ấy. Nếu client đọc replica qua `READONLY`, một số reads diễn ra trên R1/R2 thay vì primary; cần biết topology và route khi suy luận.

### 12.2. Sau failover, vai trò thay đổi

Một IP/node từng là primary có thể trở thành replica sau failover. MONITOR bám một địa chỉ cố định có thể đang nhìn node **không còn xử lý write của slot**. Kiểm tra `CLUSTER SHARDS`/`ROLE`/`INFO replication` trước khi kết luận thiếu traffic.

### 12.3. Không mở MONITOR trên tất cả nodes để “phủ đủ cụm”

Một cluster có 6 hoặc 12 Redis nodes sẽ phải trả overhead đáng kể nếu bật MONITOR trên tất cả. Chọn node/scope sau khi điều tra sơ bộ bằng metrics, topology và trace; không mặc định bật fan-out cho mọi shard.

## 13. Replication, Lua, Redis Functions và MONITOR

Đối với Redis replication, dữ liệu được gửi dưới dạng replication stream; việc command hoặc thao tác nội bộ xuất hiện trong MONITOR phụ thuộc Redis version/implementation và những ngoại lệ đã tài liệu hóa.

Các công việc như Lua `EVAL`, Redis Functions, background expire, eviction, RDB/AOF operations và replication internals **không nên được tái dựng chỉ từ chuỗi MONITOR lines**.

### 13.1. Không dùng MONITOR để audit giao dịch nguyên tử

Ví dụ một Lua script cập nhật nhiều key trong một lần gọi. MONITOR không cung cấp transactional outcome, error/result và trạng thái sau failover. Nếu cần audit, ứng dụng phải ghi sự kiện nghiệp vụ bền vững (outbox/database/Stream thiết kế riêng) với transaction/idempotency contract phù hợp.

### 13.2. MONITOR không thay replication diagnostics

Để kiểm tra replica lag, dùng:

```redis
INFO replication
INFO stats
```

Quan sát role, offsets, link status, `sync_full`, `sync_partial_ok` và `sync_partial_err`. MONITOR không tự đo offset durability hoặc cho biết replica đã nhận write cụ thể.

## 14. INFO commandstats: lựa chọn tổng hợp ít xâm lấn hơn

```redis
INFO commandstats
```

Ví dụ minh họa format Redis:

```text
cmdstat_get:calls=120000,usec=90000,usec_per_call=0.75,rejected_calls=0,failed_calls=0
cmdstat_set:calls=8000,usec=16000,usec_per_call=2.00,rejected_calls=0,failed_calls=0
cmdstat_hgetall:calls=500,usec=25000,usec_per_call=50.00,rejected_calls=0,failed_calls=0
```

Ý nghĩa chính:
- `calls`: số lần command được ghi nhận trong lifetime thống kê.
- `usec`: tổng microseconds thực thi được ghi nhận.
- `usec_per_call`: thời gian trung bình một lần theo thống kê server.
- `rejected_calls`, `failed_calls`: counter có thể xuất hiện tùy Redis version.

**Ưu điểm:** không hiển thị arguments của mỗi `GET`/`SET`, dễ thu theo chu kỳ và tính rate. **Giới hạn:** average không phải p99; trường thống kê có thể khác giữa Redis versions.

### 14.1. Tính rate từ counter

Nếu `calls(get)` tăng từ 200.000 lên 230.000 trong 60 giây:

```text
GET rate = (230000 - 200000) / 60 = 500 calls/s
```

Nếu Redis restart/reset counters, phép trừ có thể âm; phải nhận biết restart và bỏ mẫu không hợp lệ. Không gửi toàn bộ output commandstats đi kèm secrets (vì nó không chứa args thông thường) nhưng vẫn quản lý quyền thông tin hạ tầng.

### 14.2. Vì sao commandstats tốt cho “ai đang gọi nhiều GET?”

Nó xác nhận **loại lệnh** có tăng, nhưng không biết service nào hay key nào. Hãy kết hợp metrics per-service ở Java/OTel để xác định nguồn mà không cần dump toàn bộ key/value trên Redis.

## 15. INFO stats: nhìn tải, cache và network

```redis
INFO stats
INFO clients
INFO memory
INFO cpu
```

Các trường hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `total_commands_processed` | Counter tổng lệnh đã xử lý |
| `instantaneous_ops_per_sec` | Tốc độ gần thời điểm lấy mẫu |
| `total_net_input_bytes` | Tổng bytes từ clients/network theo cách Redis đo |
| `total_net_output_bytes` | Tổng bytes gửi ra |
| `keyspace_hits` / `keyspace_misses` | Cache lookup hit/miss |
| `expired_keys` / `evicted_keys` | Hết hạn/eviction |
| `connected_clients` | Client connections |
| `blocked_clients` | Clients đang blocking trong commands hỗ trợ |
| `used_memory_rss` | Process resident memory |
| `used_cpu_user` / `used_cpu_sys` | CPU tích lũy |

Khi thêm MONITOR, `total_net_output_bytes` có thể tăng do traffic giám sát. Không tự suy tỷ lệ overhead từ một counter duy nhất; cần so baseline và đo network egress độc lập.

### 15.1. Dùng metric theo node

Một node Redis Cluster có `instantaneous_ops_per_sec` thấp không chứng minh toàn cluster ít tải. Thu theo primary/replica và node ID/slot range rồi tổng hợp nếu mục đích là dashboard toàn hệ thống.

## 16. SLOWLOG khác MONITOR ở đâu?

`SLOWLOG` ghi lại những command **vượt ngưỡng thời gian xử lý**, không phải mọi command như MONITOR.

```redis
SLOWLOG LEN
SLOWLOG GET 10
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
```

| Thuộc tính | MONITOR | SLOWLOG |
| --- | --- | --- |
| Thu thập | Luồng command theo thời gian thực | Những command đủ ngưỡng chậm |
| Độ dài lưu | Connection stream, không phải log bền | Ring buffer trong Redis, giới hạn length |
| Tính năng chính | Debug traffic/arguments và thứ tự | Phát hiện command server execution chậm |
| Có args/key? | Có thể chứa đầy đủ/được escape, tùy security filters | Có thể chứa args, thường có truncation/redaction |
| Đo duration? | **Không** | **Có** theo thời gian thực thi trong server |
| Tính cả network RTT? | Không | Không; chủ yếu execution time trong server |
| Nguy cơ bảo mật | Rất lớn vì nhiều command | Vẫn có args/key nhạy cảm |
| Overhead | Có thể cao khi traffic lớn | Thường phù hợp hơn cho theo dõi chọn lọc |

**Không** coi SLOWLOG mặc nhiên an toàn để xuất tới hệ thống logs công khai. `SLOWLOG GET` có thể chứa command arguments, keys và thông tin client; cần bảo vệ tương tự dữ liệu vận hành có độ nhạy.

### 16.1. Đơn vị SLOWLOG

Redis `slowlog-log-slower-than` dùng **microseconds**, không phải milliseconds. Ví dụ:

```text
slowlog-log-slower-than = 10000  -> 10 milliseconds
```

Không cấu hình `10000` với ý định “10 giây”. Ngưỡng 0 có thể ghi mọi command tùy cấu hình, tạo overhead và lưu nhiều arguments; không tự bật production.

### 16.2. Khi SLOWLOG trống nhưng API vẫn chậm

Có thể do network RTT, pool wait, fork pause, fsync, scheduler hoặc threshold chưa phù hợp. Kết hợp `LATENCY` và Java tracing. `SLOWLOG GET 0` là truy vấn, không phải cơ chế thay toàn bộ MONITOR.

## 17. LATENCY và histogram: đo độ trễ không cần dump arguments

Redis cung cấp các khả năng quan sát độ trễ:

```redis
LATENCY LATEST
LATENCY DOCTOR
LATENCY HISTORY command
LATENCY HISTOGRAM
INFO latencystats
```

Tùy Redis version:
- `LATENCY LATEST/HISTORY/DOCTOR` dựa trên **latency monitor events** và `latency-monitor-threshold`.
- `LATENCY HISTOGRAM` (Redis 7.0+) cho phân bố thời gian thực thi theo command khi latency tracking được hỗ trợ/bật.
- `INFO latencystats` có thể cung cấp percentile theo command (tùy version/config).
- `INFO commandstats` là aggregate calls/total usec, không thay histogram.

### 17.1. Khi không có dữ liệu

```redis
CONFIG GET latency-monitor-threshold
CONFIG GET latency-tracking
```

Nếu monitor đang tắt hoặc phiên bản không hỗ trợ histogram, một output rỗng/unknown command **không chứng minh latency bằng 0**. Dùng client histograms/host metrics và đọc compatibility docs của version.

### 17.2. Chỉ khi được phép mới đổi cấu hình

```redis
# Redis LAB và đã được phép chỉnh:
CONFIG SET latency-monitor-threshold 5
```

Ngưỡng 5 là **5 milliseconds**. Lệnh `CONFIG SET` thay runtime state, không nằm trong bước quan sát read-only trên production.

## 18. CLIENT LIST: xác định kết nối nào đang hoạt động

```redis
CLIENT LIST
INFO clients
```

`CLIENT LIST` trả thông tin connection: địa chỉ, `name`, `user` (tùy version), trạng thái, input/output buffers, last command và những chỉ số khác.

Lệnh này giúp:
- Tìm client gửi quá nhiều data hoặc bị block.
- Phát hiện connection pool quá lớn.
- Theo dõi monitor client tồn tại quá lâu.
- Kiểm tra output buffer pressure.
- Xác định connections có `cmd=monitor` hoặc flag liên quan (tùy Redis version/output).

### 18.1. CLIENT LIST cũng cần bảo vệ

IP/port, user name, library name hay client name có thể chứa thông tin nội bộ. Không đăng nguyên `CLIENT LIST` công khai lên issue tracker. Nếu service đặt `CLIENT SETNAME` thành email/user token, chính metadata cũng đã lộ thiết kế key/identity.

### 18.2. Đừng dựa vào một field cứng

Format/field set của `CLIENT LIST` thay đổi theo Redis version; parser nên parse tên field và chịu được field thiếu, không parse theo vị trí cố định.

## 19. Tracing ở Java: chọn nơi biết context nghiệp vụ

Redis server không biết HTTP route, trace ID hoặc tên use case Java. Ứng dụng biết các thông tin đó, nên **instrumentation phía Java thường trả lời “ai gọi lệnh nào, mất bao lâu” tốt hơn MONITOR**.

Một span/metric nên bao gồm:

```text
span name: redis.get
service: catalog-api
operation: GET
redis_role: primary
db_system: redis
duration_ms: 2.4
outcome: OK
trace_id: random non-secret ID
```

Không bao gồm:
- Raw key có email/session token.
- Raw value JSON của khách hàng.
- Password/ACL credential.
- Toàn bộ EVAL script/ARGV.
- Redis connection string chứa password.
- Unbounded command arguments.

### 19.1. Tách high-cardinality khỏi metrics

Không dùng `key` hoặc `trace_id` làm label của Prometheus counter vì sinh cardinality không giới hạn. Dùng `operation=GET`, `service=catalog-api`, `redis_node_role=replica` và bucket latency; trace ID có thể nằm trong hệ tracing được bảo vệ riêng.

### 19.2. Redis Cluster

Java client cluster-aware có thể route khác node do `MOVED`/`ASK` hoặc failover. Ghi node/slot một cách hạn chế nếu cần, không ép toàn bộ keys vào metric labels; theo dõi redirect counts và connection acquisition thời điểm retry.

## 20. Java Jedis: probe nhẹ thay vì MONITOR trong ứng dụng

Một service Java có thể đọc thống kê tổng hợp với `JedisPool`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisObservationProbe {
    private final JedisPool pool;

    public RedisObservationProbe(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Sample sample() {
        long borrowStarted = System.nanoTime();
        try (Jedis jedis = pool.getResource()) {
            long borrowed = System.nanoTime();

            String stats = jedis.info("stats");
            String commandstats = jedis.info("commandstats");
            long finished = System.nanoTime();

            return new Sample(
                (borrowed - borrowStarted) / 1_000_000.0,
                (finished - borrowed) / 1_000_000.0,
                parseInfo(stats), parseInfo(commandstats)
            );
        }
    }

    public static Map<String, String> parseInfo(String input) {
        Map<String, String> fields = new HashMap<>();
        if (input == null) return fields;

        for (String line : input.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int colon = line.indexOf(':');
            if (colon <= 0) continue;
            fields.put(line.substring(0, colon).trim(),
                       line.substring(colon + 1).trim());
        }
        return fields;
    }

    public record Sample(
        double borrowMillis, double infoMillis,
        Map<String, String> stats, Map<String, String> commandstats) {
        public Sample {
            Objects.requireNonNull(stats);
            Objects.requireNonNull(commandstats);
        }
    }
}
```

**Chú ý API:** `record` yêu cầu Java 16+, nếu dùng Java 8/11 hãy thay bằng class. Tên constructor/method có thể khác theo Jedis version. Đây là mẫu đọc **INFO**, không đo p99 của requests nghiệp vụ, không tự chạy định kỳ.

### 20.1. Cần poll có giới hạn

Nếu `INFO` được gọi mỗi HTTP request, bạn vừa biến observability thành workload lớn. Dùng exporter/metrics collector lấy mẫu, chẳng hạn mỗi vài chục giây tùy quy mô, và rate limit người xem dashboard. Không log raw `INFO` lặp lại trên mỗi request.

### 20.2. Đo Redis call latency trong Java

```java
String result;
long began = System.nanoTime();
try (Jedis jedis = pool.getResource()) {
    long borrowed = System.nanoTime();
    result = jedis.get("lab:obs:009:greeting");
    long completed = System.nanoTime();

    // Ghi metrics theo operation/duration, không ghi result hoặc raw key.
    recordTiming("redis.get", (completed - borrowed) / 1_000_000.0);
}
```

`recordTiming` là **hàm giả định** của hệ metrics ứng dụng, không thuộc API Jedis; triển khai bằng Micrometer/OpenTelemetry theo stack thực tế. Ví dụ đo phần trong `getResource()` chưa bao gồm pool wait; phải đo riêng nếu cần end-to-end latency. Không đưa code này vào ứng dụng nguyên trạng khi chưa bổ sung metrics implementation.

## 21. Tại sao không stream MONITOR vào Kafka/ELK như audit log?

Một thiết kế tưởng tiện:

```text
Redis MONITOR -> Collector -> Kafka -> Log storage -> Dashboard
```

Các vấn đề:
- MONITOR stream có thể chứa key/value nhạy cảm.
- Không có server-side filter theo namespace/tenant.
- Collector mất kết nối có thể bỏ qua khoảng sự kiện.
- Lưu lượng lệnh cao tạo áp lực Redis, network và storage.
- Không có giao kèo event schema bền theo version.
- Chỉ thấy command request, không đầy đủ outcome/result.
- Kafka/ELK retention/backups khiến dữ liệu sống lâu hơn TTL Redis.
- Nhiều người có quyền đọc logs hơn quyền đọc Redis production.

**Không dùng MONITOR làm hệ thống audit giao dịch.** Muốn audit nghiệp vụ, ghi sự kiện có schema, loại bỏ dữ liệu bí mật, idempotency key, retention và khả năng replay theo yêu cầu bảo mật/tính đúng đắn.

### 21.1. Khi cần query-by-key

Dùng audit event bên ứng dụng chứa **mã nghiệp vụ an toàn** hoặc một hash/token được policy chấp nhận, không dump value; xác minh correlation ID từ trace thay vì tìm chuỗi key qua toàn bộ MONITOR.

## 22. Redis Slowlog, MONITOR và OpenTelemetry khác nhau thế nào?

| Câu hỏi | Công cụ phù hợp | Lưu ý |
| --- | --- | --- |
| “GET có tăng 3 lần trong 5 phút?” | `INFO commandstats` + delta | Không cần biết key |
| “Một số commands bị chậm ở server?” | `SLOWLOG`/`LATENCY HISTOGRAM` | SLOWLOG có thể chứa args |
| “Redis fork/fsync gây pause?” | `LATENCY LATEST` + `INFO persistence` | MONITOR không đo duration |
| “HTTP request nào gây 20 Redis calls?” | Java trace/OTel | Không log raw values |
| “Client nào có output buffer lớn?” | `CLIENT LIST`/`INFO clients` | Bảo vệ địa chỉ và tên |
| “Replica có đang lag?” | `INFO replication` | MONITOR không là replica ACK |
| “Cluster redirect tăng?” | Jedis/client metrics + `CLUSTER SHARDS` | Đo `MOVED`/`ASK` |
| “Một command có được gửi tới đúng node trong lab?” | `MONITOR` giới hạn tại node đó | Chỉ lab/test synthetic data |
| “Lệnh nào thường được dùng?” | `INFO commandstats` | Tốt hơn MONITOR dài hạn |
| “Có lỗi permission/auth liên tục?” | Redis error/ACL logs, auth metrics | `ACL LOG` cũng nhạy cảm |

### 22.1. INFO không trả business outcome

`cmdstat_set.calls` tăng không có nghĩa request business đã commit bền trên AOF hoặc replica. Dùng application-level idempotent receipts/transactions/metrics cho correctness.

## 23. Runbook khi nghi Redis nhận lệnh bất thường

**Ví dụ:** API chậm; nghi Java code vô tình gọi `HGETALL` trên Hash lớn.

1. Ghi thời điểm UTC, Redis service/node, API route và SLO đang vi phạm.
2. Đọc `INFO commandstats` để xác nhận `hgetall` rate tăng.
3. Đọc `SLOWLOG GET 10` **qua đường bảo mật**, giới hạn số dòng; không paste nguyên args vào ticket công khai.
4. Dùng Java tracing tìm code path gọi `HGETALL` và request grouping.
5. Kiểm tra `MEMORY USAGE`/cardinality của **key lab hoặc key đã được phê duyệt**, không chạy `KEYS *` trên production.
6. Nếu vẫn không rõ và phải xem command sequence, tái hiện trên **staging với dữ liệu tổng hợp** rồi bật MONITOR ngắn hạn.
7. Với incident thật cần MONITOR production, xin phê duyệt, đánh giá privacy/scope, thiết lập duration và người chịu trách nhiệm.
8. Khi xong, đóng connection MONITOR và xóa/retire dữ liệu thu theo policy.
9. Sửa query pattern (ví dụ `HSCAN`/phân trang), benchmark p99.
10. Đo lại INFO/SLOWLOG/Java metrics để xác nhận không tái diễn.

**Không** kết luận “HGETALL chậm” chỉ bằng việc thấy lệnh xuất hiện nhiều lần trong MONITOR; cần latency metrics và kích thước object.

## 24. Runbook khi MONITOR gây tăng tải

Dấu hiệu có thể là p99 tăng ngay sau khi một debugging session bắt đầu, CPU/network egress hoặc output buffers cao hơn bình thường.

1. Xem biến động `INFO stats`, `INFO clients` và CPU/network metrics.
2. Xác định connection MONITOR qua `CLIENT LIST` và thông tin vận hành.
3. **Yêu cầu người sử dụng dừng MONITOR** trên terminal/collector được kiểm soát.
4. Nếu connection mồ côi gây sự cố nghiêm trọng, SRE có thể áp dụng `CLIENT KILL` theo procedure được phê duyệt, xác minh đúng client ID/addr để không giết nhầm traffic nghiệp vụ.
5. Kiểm tra p99 và network trở lại baseline không.
6. Rà soát quyền ACL: vì sao tài khoản này gọi được MONITOR? Có vi phạm least privilege không?
7. Kiểm tra terminal/file/log capture có lưu arguments nhạy cảm không; kích hoạt quy trình bảo mật nếu cần.
8. Viết postmortem, bổ sung giới hạn giám sát và đào tạo.

`CLIENT KILL` là lệnh thay đổi trạng thái connection, không có trong lab chỉ đọc và **không tự thực thi trên production nếu chưa được phép**.

### 24.1. Vì sao dừng collector chưa chắc lập tức giảm RAM?

Nếu server còn output buffers chưa giải phóng, memory metrics có thể mất một khoảng thời gian để trở lại mức cũ; allocator còn có thể giữ trang cho lần cấp phát sau. Theo dõi xu hướng, không kết luận command kill không hiệu quả chỉ vì RSS chưa giảm tức thì.

## 25. Runbook khi nghi dữ liệu nhạy cảm bị lộ từ MONITOR

1. **Dừng nguồn thu thập** ngay bằng cách đóng phiên MONITOR/collector được phép.
2. Xác định scope: Redis node, thời gian, tài khoản, loại lệnh/keys, đích logging/observability, người truy cập.
3. **Không sao chép payload nhạy cảm** vào ticket/chat để hỏi giúp đỡ. Dùng metadata đã redact và secure incident channel.
4. Xác định MONITOR output đã vào shell transcript, terminal logs, Kafka/ELK, alert attachments, screenshots, backup hoặc analytics chưa.
5. Hợp tác với security/privacy để phân loại dữ liệu và thực hiện containment.
6. Nếu credentials/tokens có thể lộ, áp dụng **rotation/revocation** theo đánh giá rủi ro; không tự rotate bừa gây downtime.
7. Hạn chế quyền đọc/xuất, áp retention/secure deletion theo chính sách lưu trữ và hệ thống phụ trợ.
8. Xem xét quyền ACL đã cấp, thời hạn sử dụng và audit history.
9. Thay thiết kế thu thập: aggregated metrics/tracing không ghi arguments nhạy cảm.
10. Document timeline, lessons learned và quy trình ngăn tái diễn.

**Lưu ý:** ngay cả khi Redis keys đã hết TTL, bản ghi MONITOR ở kho khác **không tự hết hạn theo TTL Redis**. Phải kiểm soát retention riêng.

## 26. Lab 1 — Quan sát command stream với dữ liệu tổng hợp

**Điều kiện bắt buộc:** một Redis instance **cô lập do bạn sở hữu hoặc được cấp phép**, không phải shared dev/prod có user data. Dùng key `lab:obs:009:...`. Không đăng output thật.

### 26.1. Terminal A: bắt đầu MONITOR

```bash
redis-cli -h 127.0.0.1 -p 6379 MONITOR
```

Để terminal A mở trong khoảng rất ngắn. Không thêm `> commands.log` hoặc pipe ra bên thứ ba; quan sát trực tiếp trong terminal test.

### 26.2. Terminal B: gửi lệnh demo

```bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:obs:009:item notebook
redis-cli -h 127.0.0.1 -p 6379 GET lab:obs:009:item
redis-cli -h 127.0.0.1 -p 6379 HSET lab:obs:009:profile name demo tier free
redis-cli -h 127.0.0.1 -p 6379 HGET lab:obs:009:profile tier
redis-cli -h 127.0.0.1 -p 6379 EXPIRE lab:obs:009:item 120
```

Quan sát:
- Tên lệnh có đúng không?
- Mỗi lần redis-cli gọi tạo một connection với port khác nhau không?
- MONITOR có in **key và argument value** không?
- MONITOR có cho biết giá trị `GET` trả về hoặc duration không? (**Không**.)

### 26.3. Dừng MONITOR

Quay lại terminal A và nhấn **Ctrl+C**, xác minh chương trình kết thúc. Không quên terminal chạy MONITOR khi đã xong phần thí nghiệm.

### 26.4. Dọn đúng key lab

```bash
redis-cli -h 127.0.0.1 -p 6379 UNLINK lab:obs:009:item
redis-cli -h 127.0.0.1 -p 6379 UNLINK lab:obs:009:profile
```

Không sử dụng `FLUSHDB`/`FLUSHALL` hoặc xóa các key khác.

## 27. Lab 2 — Trả lời câu hỏi tương tự mà không bật MONITOR

Trên Redis lab:

```redis
INFO commandstats
INFO stats
INFO clients
LATENCY LATEST
SLOWLOG LEN
SLOWLOG GET 5
```

Ghi lại:
1. `calls` của `GET`, `SET`, `HGET` có tăng sau lab 1 không?
2. `total_commands_processed` thay đổi thế nào?
3. `SLOWLOG GET 5` có command demo không? (Có thể không, nếu lệnh quá nhanh so với threshold.)
4. `LATENCY LATEST` có event không? (Có thể trống nếu monitor chưa bật.)
5. Lấy delta counter trên hai mẫu cách nhau vài giây có ích hơn dump raw values ở điểm nào?

### 27.1. Bài học từ hai lab

- MONITOR cho thấy **command + arguments** với overhead và rủi ro dữ liệu.
- INFO commandstats cho thấy **phân bố loại lệnh** và rate, không thấy value.
- SLOWLOG cho thấy một số **lệnh chậm**, có thể chứa arguments nên vẫn phải bảo vệ.
- LATENCY cho biết **server events/latency distribution**, hữu ích cho SLO.
- Java tracing gắn request context nhưng phải được thiết kế không log secrets.

## 28. Lab 3 — Phân tích số liệu giả lập về overhead

Giả sử hai phase trên **Redis lab riêng**, cùng workload:

| Metric | A: không MONITOR | B: một MONITOR |
| --- | ---: | ---: |
| Workload offered | 20.000 ops/s | 20.000 ops/s |
| Redis throughput xử lý | 19.800 ops/s | 18.600 ops/s |
| CPU user | 62% | 79% |
| Network output | 12 MiB/s | 31 MiB/s |
| p99 latency | 3,0 ms | 7,2 ms |
| Timeouts/giây | 1 | 14 |

**Các số liệu hoàn toàn giả định.** Từ bảng này có thể nói trong điều kiện test, MONITOR **tương quan** với CPU/network/p99 tăng và throughput giảm. Muốn kết luận nguyên nhân phải kiểm soát workload, warm-up, phase order và các tác vụ nền.

### 28.1. Phân tích relative change

```text
Throughput change = (18600 - 19800) / 19800 ≈ -6.1%
p99 change        = (7.2 - 3.0) / 3.0 = +140%
Network change    = 31 / 12 ≈ 2.58 lần
```

Đừng lấy -6,1% hay +140% làm “hiệu năng MONITOR chính thức”. Đây chỉ là bài tính với số giả định và không tính confidence interval, outlier hay workload differences.

### 28.2. Nếu MONITOR không thấy overhead đáng kể?

Có thể instance còn nhiều tài nguyên trống, traffic ít hoặc chuỗi arguments nhỏ. Không kết luận công cụ an toàn ở 10 lần tải hoặc trong giờ peak. Kết quả phải được đánh giá cùng safety policy, bởi **rủi ro dữ liệu nhạy cảm không biến mất khi CPU vẫn thấp**.

## 29. Kiểm tra trước khi sử dụng MONITOR (decision gate)

Dùng checklist này để quyết định có thực sự cần MONITOR hay không:

| Câu hỏi | Nếu không đạt |
| --- | --- |
| Vấn đề có cần xem từng command/argument thay vì aggregate? | Dùng INFO/LATENCY/SLOWLOG/tracing |
| Có thể tái hiện bằng synthetic data trên staging không? | Ưu tiên staging |
| Đã xác nhận không thu dữ liệu khách hàng hay secrets? | Không bật trên production |
| Có approval từ SRE/security/privacy theo policy? | Không bật |
| Có tài khoản least privilege tạm thời và TLS? | Không bật |
| Có node/slot/service scope rõ? | Điều tra topology trước |
| Có timebox và người chịu trách nhiệm dừng phiên? | Không bật |
| Có baseline CPU/network/p99, ngưỡng stop? | Thiết lập trước |
| Output có đích lưu trữ/retention được phê duyệt? | Không redirect sang logging |
| Có phương án thay thế hoặc rollback? | Chuẩn bị trước |

Một debug session hợp lệ là **ngắn, có lý do, có chủ sở hữu và có điểm dừng**, không phải collector chạy vô thời hạn.

## 30. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng MONITOR làm dashboard 24/7 | CPU/network overhead và rò rỉ dữ liệu | INFO + exporter + tracing |
| Nghĩ MONITOR là profiler microsecond | Kết luận command duration sai | SLOWLOG/LATENCY HISTOGRAM |
| Trừ timestamp hai dòng MONITOR để lấy latency | Đo khoảng giữa commands thay vì execution | Client histograms, SLOWLOG |
| MONITOR xuất GET result | Dùng sai dữ liệu để debug correctness | Application/DB tests |
| Mọi command đều hiện và không bị lược bỏ | Audit thiếu/không đầy đủ | Audit event có schema |
| AUTH redaction đủ bảo vệ mọi secrets | Lộ token trong SET/keys/scripts | Treat output as sensitive |
| `grep` sau MONITOR giảm CPU Redis | Server vẫn tạo toàn stream | Dùng aggregate/server metrics |
| Một Cluster node thấy mọi commands | Bỏ sót các shards | Topology + per-node metrics |
| MONITOR trên replica là tất cả write primary | Phân tích sai role | Kiểm tra ROLE/CLUSTER SHARDS |
| Nhiều monitor clients không ảnh hưởng thêm | Tăng output buffers/egress | Giới hạn số phiên |
| Ghi MONITOR ra file rồi xóa là vô hại | Backup/forwarding còn dữ liệu | Không lưu raw output |
| Đăng screenshot MONITOR vào ticket công khai | Lộ key/value/client IP | Redact, secure channel |
| Không có SLOWLOG nghĩa không có latency | Bỏ network/fork/fsync | LATENCY + host metrics |
| SLOWLOG luôn an toàn vì chỉ chậm | Vẫn có command arguments | Kiểm soát quyền/retention |
| INFO commandstats average là p99 | Bỏ tail latency | Histogram/tracing |
| Gọi INFO mỗi HTTP request | Self-induced load | Sampling theo chu kỳ |
| Đưa raw key vào Prometheus label | High cardinality và lộ PII | Low-cardinality labels |
| Cấp `+@all` cho metrics-user | Quyền vượt nhu cầu | Least privilege ACL |
| Chạy MONITOR từ máy xa thì Redis không tốn CPU | Hiểu sai nơi format output | Benchmark server overhead |
| Quên Ctrl+C sau khi debug | MONITOR chạy kéo dài | Timebox, kiểm tra CLIENT LIST |
| `CLIENT KILL` không kiểm tra ID | Ngắt nhầm ứng dụng | Runbook/approval |
| Dùng MONITOR như audit write commit | Thiếu outcome, durability, replay | Business audit/outbox |
| MONITOR thay AOF/RDB backup | Không phục hồi trạng thái | Persistence và restore drill |

## 31. Câu hỏi tự kiểm tra

**Câu 1.** MONITOR trả dữ liệu dưới dạng gì? Nó có phải lịch sử bền vững không?

**Câu 2.** Một dòng MONITOR ghi timestamp cách dòng trước 15 ms. Có thể kết luận lệnh trước chạy 15 ms không?

**Câu 3.** Vì sao MONITOR không tự hiển thị giá trị trả về của `GET`?

**Câu 4.** Có thể có những lý do nào khiến một command không xuất hiện trong MONITOR?

**Câu 5.** Tại sao bật MONITOR trên node P1 của Redis Cluster không đủ để quan sát mọi key?

**Câu 6.** Bật MONITOR trên một replica có cho biết toàn bộ client reads từ các replica khác không?

**Câu 7.** Liệt kê ít nhất bốn nguồn overhead của MONITOR.

**Câu 8.** Đọc MONITOR với `grep SET` có giảm lượng formatting/network trên Redis không?

**Câu 9.** Vì sao key name có thể nhạy cảm ngay cả khi value đã bị che?

**Câu 10.** REDACT ở một vài command auth có bảo đảm mọi token trong `SET`/`HSET` đều được ẩn không?

**Câu 11.** `INFO commandstats` trả những thông tin gì và thiếu điều gì so với MONITOR?

**Câu 12.** `cmdstat_get.usec_per_call` có phải Redis p99 không?

**Câu 13.** SLOWLOG khác MONITOR ở loại dữ liệu và thời gian đo?

**Câu 14.** SLOWLOG có tự động an toàn để xuất raw lên public dashboard không?

**Câu 15.** LATENCY HISTOGRAM khác LATENCY LATEST/HISTORY ở trọng tâm nào?

**Câu 16.** Nếu LATENCY monitor tắt mà output trống, nên kết luận thế nào?

**Câu 17.** CLIENT LIST có thể làm lộ thông tin gì?

**Câu 18.** Lấy log key/value Redis vào Prometheus labels gây hai vấn đề gì?

**Câu 19.** Khi nào nên instrument Java request spans thay vì bật MONITOR?

**Câu 20.** MONITOR có thể thay durable business audit trail không? Vì sao?

**Câu 21.** Nếu MONITOR đã bị bật trên production và p99 tăng, bước xử lý đầu tiên nên là gì?

**Câu 22.** Khi nghi rò rỉ token qua MONITOR, có nên đưa raw output vào ticket để hỏi giúp không?

**Câu 23.** MONITOR có thay `INFO replication` để kiểm tra replica ACK lag không?

**Câu 24.** Trong lab, sau khi quan sát xong, cần làm gì với terminal MONITOR và key demo?

### Gợi ý đáp án

1. Luồng command text trên một connection; không có replay/durable guarantee.
2. Không, đó là khoảng cách giữa các sự kiện quan sát.
3. MONITOR phản ánh command input/arguments, không phải response body.
4. Node khác/route khác, lệnh nội bộ, security omission, disconnect, phiên bản/proxy.
5. Các slots thuộc các primary khác và reads có thể được gửi replica.
6. Không, mỗi node chỉ quan sát góc nhìn riêng.
7. CPU format, output buffers, network, collector/terminal, event loop contention.
8. Không; lọc sau khi server đã phát luồng.
9. Key có email, token, account ID hoặc thông tin tenant.
10. Không; Redis không hiểu hết dữ liệu bí mật do ứng dụng tạo.
11. Calls/total usec/average theo command; không có sequence/key/value.
12. Không, là trung bình server execution time.
13. SLOWLOG chọn commands đủ chậm và đo duration, MONITOR stream nhiều lệnh không đo duration.
14. Không, SLOWLOG có thể chứa key và arguments.
15. Histogram cho phân bố per-command latency; monitor events cho các loại sự kiện.
16. Thiếu dữ liệu do cấu hình, không phải độ trễ bằng 0.
17. IP/port, client names/users và thông tin hạ tầng.
18. Cardinality tăng mạnh và lộ dữ liệu nhạy cảm.
19. Khi cần request context, client RTT, cache policy hoặc service attribution.
20. Không, không có kết quả, durable replay, bảo đảm thứ tự/commit nghiệp vụ.
21. Xác định phiên MONITOR, yêu cầu đóng, theo dõi tài nguyên và kiểm tra quyền/dữ liệu.
22. Không, dùng kênh security và metadata đã redact.
23. Không, phải xem replication offsets/link/counters.
24. Ctrl+C đóng MONITOR, xác nhận không còn session và `UNLINK` đúng key lab.

## 32. Checklist production: quan sát đủ nhưng không xâm lấn

| Hạng mục | Quyết định cần có | Bằng chứng |
| --- | --- | --- |
| Mục tiêu | Câu hỏi cần trả lời có phải command sequence? | Incident ticket |
| Scope | Một Redis node/shard hay toàn cluster? | Node ID/CLUSTER SHARDS |
| Metrics mặc định | INFO commandstats/stats/cpu/memory | Dashboard |
| Latency | SLOWLOG, LATENCY events/histograms, client p99 | Time series |
| Java | Spans/metrics không ghi raw keys/values | Instrumentation review |
| ACL | App/metrics accounts không có MONITOR | Permissions review |
| TLS/Network | Redis endpoints được bảo vệ | TLS/network policies |
| Secrets | Không nằm trong keys/traces | Data classification |
| PII | Cấm dump raw command stream ra logs | Privacy review |
| Timebox | Debug chỉ diễn ra giới hạn | Session tracking |
| Collector | Không pipe raw output ra third-party logs | Logging controls |
| Performance | Có baseline CPU/network/p99 và stop threshold | Benchmark |
| Cluster | Đúng primary/replica per slot | Topology checks |
| Audit | Business events bền vững tách khỏi MONITOR | Audit architecture |
| Retention | Debug records có chính sách lưu/xóa | Security policy |
| Stop condition | Có người chịu trách nhiệm đóng MONITOR | Runbook |
| Incident | Quy trình rò rỉ dữ liệu và token rotation | Security response |
| Validation | Sau debug, p99/CPU trở lại baseline | Before-after metrics |

## Tài liệu tham khảo

- [Redis MONITOR — command streaming, performance warning và security notes](https://redis.io/docs/latest/commands/monitor/)
- [Redis INFO — commandstats, stats, clients, memory, replication](https://redis.io/docs/latest/commands/info/)
- [Redis SLOWLOG — slow commands và thời gian thực thi](https://redis.io/docs/latest/commands/slowlog/)
- [Redis LATENCY LATEST — latency events](https://redis.io/docs/latest/commands/latency-latest/)
- [Redis LATENCY HISTORY — lịch sử theo event](https://redis.io/docs/latest/commands/latency-history/)
- [Redis LATENCY DOCTOR — gợi ý chẩn đoán](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis LATENCY HISTOGRAM — phân bố thời gian theo command](https://redis.io/docs/latest/commands/latency-histogram/)
- [Redis CLIENT LIST — trạng thái các client connections](https://redis.io/docs/latest/commands/client-list/)
- [Redis ACL — thiết kế quyền theo user/command/key patterns](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis security — network, authentication, TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/)
- [Redis diagnosing latency — network, fork, disk và latency monitor](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis Cluster specification — routing, hash slots, primary/replica](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis replication — offsets, lag và full/partial sync](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Jedis — Java client và connection management](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Pub/Sub — event delivery limitations](https://redis.io/docs/latest/develop/pubsub/)

**Ghi nhớ:** `MONITOR` giúp thấy **lệnh Redis và arguments** theo thời gian thực tại một node, rất hữu ích để gỡ lỗi ngắn hạn nhưng **không phải profiler độ trễ, không có command results và không là audit log bền vững**. Việc định dạng/gửi toàn bộ command stream có thể gây **CPU, memory, network và p99 overhead**; lọc bằng `grep` sau MONITOR không giảm chi phí server. Tên key, values, script arguments và client metadata có thể chứa **PII/tokens/secrets**, kể cả khi Redis che một số commands nhạy cảm. **Mặc định hãy dùng `INFO commandstats`, `LATENCY`, `SLOWLOG` có kiểm soát và Java tracing không ghi raw payload; chỉ bật MONITOR trên lab hoặc trong incident được phê duyệt, giới hạn thời gian, bảo vệ ACL/TLS/retention và đóng phiên ngay sau chẩn đoán.**
