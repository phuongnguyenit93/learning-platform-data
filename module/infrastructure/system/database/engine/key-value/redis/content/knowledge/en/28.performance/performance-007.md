# SLOWLOG, LATENCY và chẩn đoán điểm nghẽn hiệu năng Redis

Một API Java bình thường trả kết quả trong 8 ms nhưng đôi khi tăng lên 500 ms. Người vận hành thấy Redis đang nhận nhiều request, song `SLOWLOG GET` không hiển thị lệnh nào chậm. Redis có lỗi không, hay phép đo đang quan sát nhầm chỗ? Ngược lại, một lần `HGETALL` trên Hash rất lớn xuất hiện trong SLOWLOG; có thể quy ngay mọi request chậm trong hệ thống cho lệnh đó không?

Để chẩn đoán chính xác, cần phân biệt **thời gian Redis thực thi command**, **độ trễ nội bộ của máy chủ**, **thời gian client chờ và truyền dữ liệu qua mạng**, cùng **latency cuối cùng mà nghiệp vụ quan sát**. Redis có các công cụ bổ sung cho nhau:

- **`SLOWLOG`:** ghi lại những command có thời gian thực thi phía server vượt ngưỡng, giúp tìm lệnh tốn CPU hoặc có độ phức tạp lớn.
- **`LATENCY`:** hỗ trợ theo dõi các đợt latency spike và sự kiện nội bộ; ở Redis 7 trở lên có thêm thống kê histogram latency theo command.
- **`INFO`, `CLIENT LIST`, `MEMORY STATS`, `SLOWLOG`, CLI và metric ứng dụng:** giúp đưa một mẫu latency vào đúng bối cảnh CPU, memory, persistence, network, replication, số client và mô hình tải.

Bài học thuộc chương **Hiệu năng** của mô-đun Redis. Nội dung liên hệ tới key design, String/Hash/Set/Sorted Set/Streams, TTL, eviction, pipeline, Lua/Functions, replication, Redis Cluster và Java Lettuce. Mục tiêu không phải học vài lệnh giám sát riêng lẻ, mà là **lập một quy trình điều tra có giả thuyết, bằng chứng, biện pháp và kiểm chứng sau tối ưu**.

> **Cảnh báo:** `CONFIG SET`, `SLOWLOG RESET`, `LATENCY RESET`, `MONITOR` và các lệnh benchmark chỉ nên chạy trong lab hoặc theo quy trình thay đổi được phê duyệt. Redis chạy production có thể chứa thông tin nhạy cảm trong đối số lệnh và log. Những số liệu và output trong bài là **minh họa**, không phải kết quả đo từ một instance thật.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt server command execution latency, internal event latency, network RTT, queueing, Java GC và end-to-end request latency.
2. Đọc `SLOWLOG GET`, `SLOWLOG LEN`, cấu hình `slowlog-log-slower-than` và `slowlog-max-len`; hiểu đơn vị **microsecond (µs)** và giới hạn dữ liệu.
3. Dùng `LATENCY LATEST`, `LATENCY HISTORY`, `LATENCY DOCTOR`, `LATENCY GRAPH` và biết tác dụng của `latency-monitor-threshold` tính bằng **millisecond (ms)**.
4. Hiểu `LATENCY HISTOGRAM` và `INFO latencystats` trên phiên bản hỗ trợ, phân biệt chúng với event monitor truyền thống.
5. Kết hợp `INFO commandstats` với số lần gọi và thời gian thực thi tích lũy để xác định nhóm command có chi phí cao.
6. Xác định các nguyên nhân thường gặp: big key, câu lệnh O(N), Lua kéo dài, pipeline quá lớn, server CPU saturation, persistence fork/fsync, eviction/expiration, client output buffer và network.
7. Phân biệt một **hot key**, **hot slot** hoặc node mất cân bằng trong Redis Cluster với tình trạng toàn Redis chậm.
8. Phân tích trường hợp Java nhận latency cao nhưng Redis SLOWLOG trống.
9. Thiết lập thử nghiệm lab có điều khiển để tạo SLOWLOG sample, xem latency histograms và so sánh end-to-end latency.
10. Viết một ví dụ Java Lettuce đo client-side RTT và lấy INFO, không nhầm RTT với thời gian server thực thi.
11. Lập dashboard và runbook có các metric p95/p99, command rate, rejected calls, CPU, memory, network, replica lag và error rate.
12. Chọn cách tối ưu theo kết quả chẩn đoán, rồi đo lại để xác minh không làm giảm tính đúng đắn của hệ thống.

## 2. Vẽ đường đi một request trước khi nhìn SLOWLOG

Một request từ ứng dụng thường đi qua nhiều tầng:

```mermaid
flowchart LR
    HTTP["HTTP/API request"] --> JVM["Java thread + queues"]
    JVM --> Pool["Redis connection / event loop"]
    Pool --> Net1["Network request"]
    Net1 --> Server["Redis command execution"]
    Server --> Net2["Network response"]
    Net2 --> Decode["Codec + Java callback"]
    Decode --> HTTP2["HTTP response"]
```

Một xấp xỉ hữu ích:

\[
T_{\mathrm{client\_observed}}
\approx
T_{\mathrm{client\_queue}}
+
T_{\mathrm{network\_request}}
+
T_{\mathrm{server\_wait}}
+
T_{\mathrm{server\_execute}}
+
T_{\mathrm{network\_response}}
+
T_{\mathrm{client\_decode}}
\]

Nếu đo ở HTTP endpoint, còn có thời gian business logic, cache, database, các service khác và HTTP response.

Vì thế:

- **SLOWLOG đo một phần `T_server_execute`**, không đo trọn response time từ góc nhìn Java.
- **LATENCY monitor** ghi nhận các loại spike server mà Redis instrument được, không bao phủ mọi độ trễ của hệ điều hành và network.
- **Client-side latency** bao gồm queueing, network và xử lý phản hồi; có thể cao trong khi command execution rất ngắn.
- **End-to-end latency** mới phản ánh SLA của người dùng.

### 2.1. Ví dụ hai sự cố có cùng biểu hiện

**Tình huống A:**

```text
HTTP p99:           450 ms
Java Redis GET p99: 420 ms
SLOWLOG:            HGETALL large-hash = 350 ms
Redis CPU:          cao
```

Khả năng cao có ít nhất một command server-side tốn kém đang góp phần gây tắc nghẽn.

**Tình huống B:**

```text
HTTP p99:           450 ms
Java Redis GET p99: 420 ms
SLOWLOG:            không có entry vượt 10 ms
Redis command GET:  thường nhanh
Java GC pauses:     250 ms
Network RTT:        có spike
```

Chỉ tăng ngưỡng `maxmemory` hoặc tối ưu câu lệnh `GET` có thể không giải quyết vấn đề. Cần điều tra hàng đợi client, GC, event loop, network và response size.

**Nguyên tắc:** trước khi sửa, luôn xác định **latency được đo ở đâu** và **mốc thời gian nào khớp giữa các metric**.

## 3. Tổng quan các công cụ và phạm vi quan sát

| Công cụ | Đơn vị/chủ thể | Trả lời câu hỏi | Không chứng minh |
| --- | --- | --- | --- |
| `SLOWLOG GET` | Command execution, µs | Lệnh nào chậm khi được Redis xử lý? | Tổng client RTT |
| `SLOWLOG LEN` | Số entry đang giữ | Có bao nhiêu mẫu trong buffer? | Tổng số lệnh chậm từng xảy ra |
| `LATENCY LATEST` | Event latency, ms | Gần đây Redis thấy spike nội bộ gì? | Mọi request đều chậm |
| `LATENCY HISTORY event` | Mẫu event theo thời điểm | Spike phân bố theo thời gian ra sao? | Lịch sử vô hạn |
| `LATENCY DOCTOR` | Chẩn đoán từ event monitor | Redis gợi ý hướng nào? | Root cause đã được xác minh |
| `LATENCY HISTOGRAM` | Phân bố thời gian command theo µs trên bản hỗ trợ | p95/p99 của một command loại này? | Network RTT/JVM latency |
| `INFO commandstats` | Calls, usec, usec/call | Nhóm command nào tiêu tốn server time? | Phân bố tail latency cho từng key |
| `INFO latencystats` | Percentiles command khi tracking | Thời gian server command p50/p99? | API p99 |
| `INFO memory/stats/clients` | Tổng quan server | RAM, eviction, clients, throughput ra sao? | Nguyên nhân chỉ từ một ảnh chụp |
| `SLOWLOG + latency tracking + JVM telemetry` | Kết hợp nhiều lớp | Điều gì xảy ra cùng lúc? | Exactly-once/eventual consistency |
| `redis-cli --latency` | RTT PING giữa CLI và Redis | Network/client path có spike không? | Workload thực hoặc server CPU của mọi command |
| App metrics / tracing | Request/operation end-to-end | Người dùng thực sự chịu latency nào? | Tự phân tích chính xác từng tầng |

Một sự cố phức tạp thường cần **ít nhất ba nguồn số liệu:** application/client, Redis server và hạ tầng/network.

## 4. SLOWLOG là gì và đo gì?

**Redis Slow Log** lưu thông tin những command có **thời gian thực thi trên Redis server** vượt một ngưỡng được cấu hình. Nó dùng một bộ nhớ log có giới hạn, không ghi toàn bộ request vào file disk như một audit log.

Điều nó hướng tới là **thời gian cần để thực thi command**, không tính công việc trao đổi với client trên network (đặc biệt giai đoạn đọc request và trả response qua socket).

### 4.1. Tại sao điều này quan trọng?

Ví dụ `GET` một String 40 MB có thể khiến client mất nhiều thời gian tải/giải mã response trong khi bản thân thao tác tra cứu key tương đối nhanh. Nếu đường chậm nằm chủ yếu ở **truyền dữ liệu**, `SLOWLOG` có thể không phản ánh đầy đủ thời gian Java chờ.

Ngược lại, `HGETALL` trên Hash có hàng trăm nghìn field có thể tiêu tốn nhiều thời gian đọc/dựng response, và một script Lua chạy vòng lặp lớn có thể giữ Redis bận đáng kể.

### 4.2. Không phải mọi command trong SLOWLOG đều “sai”

Một lần `HGETALL` hợp lý trong tác vụ quản trị hoặc một script migration được lên kế hoạch có thể xuất hiện trong log. Chỉ khi nó vi phạm SLA, chiếm tài nguyên bất hợp lý hoặc ảnh hưởng request khác mới cần xử lý.

Mục tiêu là **giảm ảnh hưởng đến workload đúng**, không phải ép SLOWLOG trống bằng cách tăng threshold tùy tiện.

## 5. Cấu hình SLOWLOG: đơn vị microsecond

Hai cấu hình quan trọng:

```bash
redis-cli CONFIG GET slowlog-log-slower-than
redis-cli CONFIG GET slowlog-max-len
```

| Cấu hình | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `slowlog-log-slower-than` | **µs** | Chỉ ghi những lệnh có thời gian thực thi vượt ngưỡng |
| `slowlog-max-len` | **Số entry** | Giới hạn số bản ghi được giữ trong Slow Log |

Ví dụ:

```text
slowlog-log-slower-than 10000
=> ngưỡng 10.000 µs = 10 ms

slowlog-log-slower-than 1000
=> ngưỡng 1.000 µs = 1 ms

slowlog-log-slower-than 0
=> ghi mọi command được công cụ giám sát áp dụng

slowlog-log-slower-than -1
=> tắt Slow Log
```

**Lỗi kinh điển:** đặt `slowlog-log-slower-than 100` với ý định “100 ms”. Thực tế số `100` ở đây là **100 microsecond = 0,1 ms**.

### 5.1. Cấu hình trên Redis lab

```bash
redis-cli CONFIG SET slowlog-log-slower-than 1000
redis-cli CONFIG SET slowlog-max-len 256

redis-cli CONFIG GET slowlog-log-slower-than
redis-cli CONFIG GET slowlog-max-len
```

Các giá trị chỉ là minh họa thí nghiệm. Trên production, việc hạ threshold quá thấp có thể làm log quay vòng nhanh, tăng overhead và có nguy cơ lưu thêm thông tin về đối số command. Muốn quan sát lệnh chậm 10 ms, thường bắt đầu bằng giá trị tương ứng 10000 µs rồi điều chỉnh theo SLA và traffic.

### 5.2. Tăng max-len không tăng chất lượng vô hạn

`slowlog-max-len` là **giới hạn lưu entry**, không phải thời gian retention theo giờ. Khi nhiều lệnh vượt threshold, entry cũ bị đẩy khỏi buffer.

- Log trống có thể do threshold chưa phù hợp hoặc chưa có command vượt ngưỡng.
- Log ngắn không chứng minh cả ngày chỉ có từng ấy command chậm.
- Tăng buffer tốn thêm bộ nhớ và không thay việc cần thu thập metric dài hạn.

Nếu cần phân tích qua nhiều giờ/ngày, có thể thu thập mẫu SLOWLOG định kỳ vào hệ thống quan sát an toàn, lọc thông tin nhạy cảm và nhận diện trùng theo ID.

## 6. Đọc SLOWLOG GET và hiểu từng trường

```bash
redis-cli SLOWLOG GET 10
redis-cli SLOWLOG LEN
```

Một entry có những thành phần chính:

```text
id:              ID tăng theo mẫu slowlog
timestamp:       Unix timestamp của thời điểm ghi mẫu
duration:        số microsecond Redis thực thi command
command/argv:    tên lệnh và các đối số được giữ trong log
client address:  địa chỉ client, nếu phiên bản hỗ trợ
client name:     tên client, nếu phiên bản hỗ trợ
```

Redis CLI thường trả entry ở dạng nested array. Đừng viết parser phụ thuộc đúng bố cục hiển thị cũ của một phiên bản; kiểm tra protocol/driver.

### 6.1. Ý nghĩa của duration

Giả sử output cho biết:

```text
duration = 28750
```

Đơn vị là **µs**, nên:

\[
28750\ \mu s = 28{,}75\ ms
\]

Không phải 28.750 ms và cũng không phải 28.750 giây.

### 6.2. ID không phải transaction ID

Slowlog ID định danh **một entry trong hệ thống ghi log**, không phản ánh order ID, distributed tracing ID hay thứ tự của mọi request client.

Muốn liên kết command với HTTP request, có thể dùng telemetry phía Java, mô hình key/operation ID phù hợp và client name (khi an toàn). Không dựa SLOWLOG một mình để tái tạo đầy đủ toàn bộ transaction nghiệp vụ.

### 6.3. Bảo mật và tính đầy đủ của argv

Đối số lệnh có thể bao gồm key name, value hoặc dữ liệu cần bảo vệ, dù Redis có thể cắt ngắn hoặc che một số thông tin tùy cách logging/command. **Không coi SLOWLOG tự động ẩn mọi secret**. Phân quyền lệnh đọc log, mask dữ liệu khi xuất sang observability và đặt retention phù hợp.

Một số đối số có thể bị rút gọn/cắt bớt nên không dùng SLOWLOG làm nguồn replay command hoặc audit log chính xác.

## 7. SLOWLOG LEN và RESET: quan sát khác với xóa dữ liệu

Các lệnh:

```bash
redis-cli SLOWLOG LEN
redis-cli SLOWLOG GET 128
redis-cli SLOWLOG RESET
```

- `LEN`: đếm entry **đang được giữ**, không phải tổng slow commands từng xảy ra.
- `GET count`: lấy một số entry gần nhất, không bắt buộc phải lấy toàn bộ.
- `RESET`: xóa nội dung slow log hiện tại, **không xóa key Redis**, nhưng cũng làm mất bằng chứng chẩn đoán chưa được thu thập.

**Không chạy `SLOWLOG RESET` trên production chỉ để “đo từ đầu”** khi không có kế hoạch thu thập, thay đổi được phê duyệt hoặc yêu cầu vận hành rõ. Nếu cần so sánh trước/sau, có thể ghi lại mốc ID, timestamp và số mẫu rồi lọc, tránh xóa lịch sử dùng chung.

## 8. LATENCY monitor: phát hiện các spike bên trong Redis

Redis có **latency monitoring framework** để ghi nhận những sự kiện latency vượt ngưỡng. Khác với SLOWLOG vốn tập trung vào **command**, latency monitor có thể theo dõi những hoạt động nội bộ như fork, AOF, expiration/eviction hoặc sự kiện command, tùy phiên bản và loại event.

Cấu hình quan trọng:

```bash
redis-cli CONFIG GET latency-monitor-threshold
```

Đơn vị: **millisecond (ms)**.

Ví dụ lab:

```bash
redis-cli CONFIG SET latency-monitor-threshold 5
```

Mức `5` nghĩa là công cụ có thể ghi nhận những event latency **từ ngưỡng 5 ms** theo cơ chế instrument. Giá trị `0` thường nghĩa là tắt latency monitor dạng event. Cần xem cấu hình đang chạy vì mặc định/khả năng có thể khác giữa phiên bản và managed Redis.

### 8.1. Bảng so sánh ngưỡng

| Thiết lập | Giá trị | Đơn vị | Cách hiểu |
| --- | ---: | --- | --- |
| `slowlog-log-slower-than` | 10000 | µs | Ghi command chậm trên 10 ms |
| `latency-monitor-threshold` | 10 | ms | Theo dõi event spike từ khoảng 10 ms |
| `slowlog-log-slower-than` | 1000 | µs | Ghi command chậm trên 1 ms |
| `latency-monitor-threshold` | 1 | ms | Theo dõi event từ khoảng 1 ms |

Cả hai không đồng nghĩa dù cùng ngưỡng thời gian. Một công cụ ghi **command entry**, công cụ còn lại ghi **event time series**.

### 8.2. Không đo toàn bộ event khi monitor tắt

Nếu `latency-monitor-threshold=0`, `LATENCY LATEST`/`HISTORY` có thể không có dữ liệu cần thiết. **Không** kết luận Redis chưa từng có spike chỉ vì LATENCY output trống mà chưa kiểm tra cấu hình.

## 9. LATENCY LATEST, HISTORY, GRAPH và DOCTOR

Các lệnh cốt lõi:

```bash
redis-cli LATENCY LATEST
redis-cli LATENCY HISTORY command
redis-cli LATENCY GRAPH command
redis-cli LATENCY DOCTOR
```

Lưu ý `command` trong `LATENCY HISTORY command` là **tên event latency monitor**, không phải tên command Redis cụ thể như `GET` hay `HGETALL`. Những event thực tế xuất hiện phụ thuộc version và sự kiện đã được instrument.

### 9.1. LATENCY LATEST đọc như thế nào?

Một event thường có:

- **Event name:** ví dụ `command`, `fork` hoặc một tên sự kiện nội bộ khác có thể xuất hiện.
- **Timestamp của mẫu gần nhất.**
- **Latency của mẫu gần nhất**, tính bằng ms.
- **Max latency** được lưu cho event theo dữ liệu monitor.

Không nhầm max latency event với p99 của tất cả command hoặc thời gian cao nhất người dùng thấy. Latency monitor giữ **mẫu sự kiện có giới hạn**, không ghi một dòng cho mỗi request.

### 9.2. LATENCY HISTORY

```bash
redis-cli LATENCY HISTORY fork
redis-cli LATENCY HISTORY command
```

Nếu event có lịch sử, bạn có thể ghép timestamp với thời điểm:

- Có background RDB snapshot hoặc AOF rewrite.
- Ứng dụng ghi nhận tăng p99.
- Số client/timeouts/evictions thay đổi.
- Deploy hoặc thay traffic pattern.

Với các event không xuất hiện, lệnh có thể trả rỗng; không mặc định event nào cũng có mặt trên mọi bản Redis.

### 9.3. LATENCY GRAPH

```bash
redis-cli LATENCY GRAPH command
```

Nó giúp quan sát lịch sử event trong terminal bằng biểu diễn ký tự. Đây là công cụ đọc nhanh tại chỗ; với so sánh dài hạn giữa nhiều node, nên xuất metric/histogram vào hệ thống monitoring.

### 9.4. LATENCY DOCTOR

```bash
redis-cli LATENCY DOCTOR
```

Redis phân tích event monitor đang có để đưa ra hướng chẩn đoán/gợi ý. **DOCTOR không phải proof của root cause**; gợi ý có thể không bao phủ network/JVM latency và sẽ kém hữu ích khi monitor bị tắt, threshold quá cao hoặc không có sự kiện đủ điều kiện.

### 9.5. LATENCY RESET

```bash
redis-cli LATENCY RESET
```

Lệnh này đặt lại lịch sử event monitor (có thể chọn event cụ thể theo giao diện lệnh), **không xóa keyspace**. Nhưng nó xóa dữ liệu chẩn đoán trong bộ nhớ, vì vậy chỉ dùng trong lab/đợt đo đã được thống nhất.

`LATENCY RESET` **không nên được hiểu là xóa mọi thống kê command trong `INFO commandstats` hoặc mọi histogram tracking**; chúng thuộc các cơ chế khác.

## 10. LATENCY HISTOGRAM và INFO latencystats

Redis 7.0 trở lên có cơ chế **command latency tracking** phục vụ histogram và percentiles. Các lệnh/chế độ:

```bash
redis-cli CONFIG GET latency-tracking
redis-cli CONFIG GET latency-tracking-info-percentiles
redis-cli LATENCY HISTOGRAM
redis-cli LATENCY HISTOGRAM GET
redis-cli INFO latencystats
```

**Khác biệt quan trọng:**

- `LATENCY HISTORY command`: xem các mẫu của **event monitor** có tên `command`, phụ thuộc `latency-monitor-threshold`.
- `LATENCY HISTOGRAM GET`: xem phân phối độ trễ thực thi **command GET** mà command-latency tracking tích lũy theo phiên bản.
- `INFO latencystats`: các percentile thời gian thực thi command khi tracking bật, theo cấu hình percentile.

Đừng thấy LATENCY HISTORY trống rồi cho rằng LATENCY HISTOGRAM cũng nhất thiết trống: hai cơ chế có cách cấu hình khác.

### 10.1. Xem và diễn giải histogram

Dữ liệu histogram phản ánh số mẫu latency command phân bố theo **các bucket** trong hệ thống tracking. Nó giúp nhận diện:

- Đa số GET nhanh nhưng có tail dài.
- HGETALL đắt hơn HMGET theo đặc điểm workload.
- EVAL/script đôi khi chạy dài.
- Một nhóm command bất thường theo phiên bản/deployment.

Histogram phía server **không bao gồm toàn bộ network RTT và Java GC**, nên không được đồng nhất với API p99.

### 10.2. INFO latencystats

```bash
redis-cli INFO latencystats
```

Trên bản hỗ trợ, output có thể có các trường kiểu:

```text
latency_percentiles_usec_get:p50=...,p99=...,p99.9=...
latency_percentiles_usec_hgetall:p50=...,p99=...
```

Các chuỗi là **mẫu định dạng**, không phải số đo thật. Đơn vị dùng trong tên field là **µs**. Nếu không thấy field, cần kiểm tra `latency-tracking`, version và việc loại command đó có phát sinh sample hay chưa.

### 10.3. Một percentile không kể toàn bộ câu chuyện

Nếu p99 của `GET` là 200 µs nhưng p99 Java client là 80 ms, phần chênh có thể đến từ queue/network/response/JVM. Nếu p99 của `HGETALL` cao nhưng command ít được gọi, phải xem nó có trùng thời điểm spike và tác động tới request quan trọng không.

**Luôn xem histogram cùng số lượt gọi, payload, concurrency và thời gian giám sát.**

## 11. INFO commandstats: lệnh nào tiêu tốn server time?

```bash
redis-cli INFO commandstats
```

Redis thống kê các nhóm command, với những field thường gặp như:

```text
cmdstat_get:calls=...,usec=...,usec_per_call=...
cmdstat_hgetall:calls=...,usec=...,usec_per_call=...
cmdstat_eval:calls=...,usec=...,usec_per_call=...
```

| Field | Ý nghĩa |
| --- | --- |
| `calls` | Số lần command được gọi trong khoảng thống kê |
| `usec` | Tổng số microsecond thực thi command |
| `usec_per_call` | Trung bình microsecond trên một lời gọi |
| Các trường lỗi/rejected nếu có | Giúp phân biệt command không hoàn tất đúng | 

Đơn vị `usec_per_call` là **µs/call**, không phải ms. Một lệnh có trung bình 50 µs nhưng được gọi 100 triệu lần vẫn có tổng CPU/time lớn. Ngược lại, một lệnh trung bình 5 ms nhưng chỉ gọi một lần có thể là spike cần xem trong đúng ngữ cảnh.

### 11.1. Từ số liệu tích lũy đến tốc độ theo cửa sổ

`INFO commandstats` là số liệu tích lũy. Để biết tình hình 5 phút gần đây, giám sát phải lấy chênh:

\[
\text{calls/s}
=\frac{\text{calls}(t_2)-\text{calls}(t_1)}{t_2-t_1}
\]

\[
\text{server-usec/s}
=\frac{\text{usec}(t_2)-\text{usec}(t_1)}{t_2-t_1}
\]

Điều kiện: `t_1` và `t_2` cùng một chu kỳ counter. Redis restart hoặc reset stats có thể làm counter trở về thấp hơn; hệ thống monitoring cần xử lý reset, không tính throughput âm.

### 11.2. Trung bình tốt không có nghĩa tail tốt

Giả sử 999 lệnh GET chạy 50 µs, một lệnh chạy 100 ms. Trung bình có thể vẫn tương đối thấp, trong khi **một request quan trọng** nhận spike 100 ms và có thể gây head-of-line blocking.

Vì vậy, kết hợp:

- `INFO commandstats` để tìm command gây **tổng chi phí**.
- `LATENCY HISTOGRAM` để xem **phân bố/tail**.
- `SLOWLOG` để tìm **lời gọi cụ thể**.
- Tracing client để biết **request nào chịu ảnh hưởng**.

## 12. INFO stats, memory, clients và persistence

Không phải mọi điểm nghẽn xuất hiện dưới dạng một command chậm rõ rệt.

### 12.1. INFO stats

```bash
redis-cli INFO stats
```

Các field đáng quan tâm theo phiên bản:

- `instantaneous_ops_per_sec`: số operation ước lượng gần đây.
- `total_commands_processed`: tổng command đã xử lý.
- `keyspace_hits`/`keyspace_misses`: đặc tính cache hit/miss phía Redis.
- `expired_keys`/`evicted_keys`: hoạt động expiration/eviction.
- `rejected_connections` và reply lỗi: có dấu hiệu overload hoặc giới hạn kết nối không.
- Byte network input/output theo thông tin `INFO`.

Số ops/s lớn **không tự** chứng minh Redis chậm. Cần đối chiếu CPU, command mix, độ lớn payload, queue và SLO.

### 12.2. INFO memory

```bash
redis-cli INFO memory
redis-cli MEMORY STATS
```

Các field thường hữu ích:

- `used_memory`, `used_memory_rss`, `maxmemory`.
- `mem_fragmentation_ratio` và thông tin allocator.
- `lazyfree_pending_objects`: công việc giải phóng object còn đang chờ.
- Overhead/buffers theo phiên bản.

Khi `evicted_keys` tăng, cache hit rate giảm và p99 tăng, nghi vấn có thể là **memory pressure + cache stampede** chứ không phải `GET` tự chậm vì tra cứu.

### 12.3. INFO clients và CLIENT LIST

```bash
redis-cli INFO clients
redis-cli CLIENT LIST
```

Kiểm tra tổng client, blocked clients, input/output buffer, trạng thái client/connection khi được expose. Một client đang nhận response rất chậm có thể khiến output buffer tăng; nhiều client kết nối mới mỗi request làm tốn tài nguyên.

`CLIENT LIST` có thể có IP/metadata nội bộ. Không đưa raw output vào ticket/public log nếu có thông tin cần bảo vệ.

### 12.4. INFO persistence

```bash
redis-cli INFO persistence
```

Tìm trạng thái RDB background save, AOF rewrite/fsync, lỗi I/O, tiến độ persistence. Một spike khi Redis `fork` child process hoặc AOF fsync chậm có thể hiển thị trong latency monitor, trong khi SLOWLOG không ghi command nào vượt ngưỡng.

**Không tắt persistence trong production chỉ để làm p99 đẹp hơn** mà chưa đánh giá rủi ro mất dữ liệu/RPO.

## 13. Nút thắt thứ nhất: lệnh O(N), big keys và trả quá nhiều dữ liệu

Redis có nhiều lệnh thường nhanh, nhưng không phải tất cả đều O(1), và **số phần tử được duyệt/trả về** có thể làm lệnh tốn công.

### 13.1. Những lệnh cần kiểm tra

| Pattern | Rủi ro | Phương án xem xét |
| --- | --- | --- |
| `KEYS *` trên keyspace lớn | Quét toàn bộ keyspace trong một lời gọi | `SCAN` theo cursor và batch |
| `HGETALL hugeHash` | Trả toàn bộ field/value | `HMGET` field cần thiết, `HSCAN` khi duyệt |
| `SMEMBERS hugeSet` | Trả toàn bộ Set | `SSCAN` hoặc thiết kế phân trang |
| `LRANGE list 0 -1` | Trả List rất dài | Giới hạn range và phân trang |
| `ZRANGE zset 0 -1` | Trả Sorted Set nhiều member | Phân trang/rank range nhỏ |
| `SORT` trên dữ liệu lớn | CPU/memory và thao tác tốn công | Xây Sorted Set/index phù hợp |
| `SUNION` / `SINTER` Set lớn | Tốn CPU/memory theo số phần tử | Giảm operand/batch, đổi mô hình truy vấn |
| `EVAL`/Function nhiều lệnh | Chạy logic dài trên Redis | Giới hạn công việc, đưa xử lý không cần atomic ra ngoài |
| `DEL` object lớn | Free object có thể tốn nhiều allocation | Đánh giá `UNLINK` và lazy freeing |

Danh sách là **gợi ý điều tra**, không có nghĩa mọi lời gọi các lệnh trên đều chậm. Cần kiểm tra kích thước data thực tế và số lần được gọi.

### 13.2. Trường hợp HGETALL

Ban đầu ứng dụng:

```bash
redis-cli HGETALL account:42:metadata
```

Nhưng Java chỉ cần hai field:

```bash
redis-cli HMGET account:42:metadata name tier
```

Nếu Hash có hàng trăm nghìn field, chuyển đúng workload sang `HMGET` có thể giảm công việc ở server, network payload và Java decode. Tuy nhiên, không thay thế một lệnh `HGETALL` có chủ đích dùng để xuất toàn bộ dữ liệu chỉ bằng `HMGET` tùy tiện làm thiếu thông tin nghiệp vụ.

### 13.3. SCAN không phải snapshot nguyên tử

`SCAN` cho phép chia nhỏ việc duyệt, nhưng có thể trả phần tử lặp và có quy tắc riêng khi key thay đổi trong lúc scan. Khi dùng để cleanup/diagnostic, phải quản lý cursor, batch và concurrency. Redis Cluster cần quét theo từng primary thích hợp.

## 14. Nút thắt thứ hai: Lua script, MULTI/EXEC và lệnh blocking

Lua script hoặc Redis Function chạy nhiều thao tác trong một execution context. Chúng hữu ích để bảo vệ điều kiện nguyên tử, nhưng **script chạy lâu có thể giữ Redis bận**.

### 14.1. Dấu hiệu

- `SLOWLOG` có `EVAL`, `EVALSHA` hoặc `FCALL` kéo dài.
- Các command khác tăng latency cùng thời điểm.
- Redis CPU cao hoặc event `command` trong LATENCY monitor.
- Tracing Java cho thấy nhiều request chờ Redis dù bản thân mỗi GET nhỏ.

### 14.2. Cách xử lý

1. Đếm số lệnh gọi trong script, số phần tử cần duyệt.
2. Tránh vòng lặp trên hàng trăm nghìn key trong một EVAL.
3. Giữ phần **đọc–kiểm tra–ghi nguyên tử** ngắn nhất có thể.
4. Chia công việc không cần atomic thành batch hoặc background task.
5. Dùng lệnh nhiều phần tử có sẵn khi ngữ nghĩa phù hợp.
6. Kiểm thử latency dưới concurrency thật và đo p99 của những client khác.

**Không** “tối ưu” bằng việc phá vỡ atomicity của logic tồn kho, quota hay thanh toán. Một script chậm cần được cải tiến **mà vẫn giữ đúng tính nhất quán**.

### 14.3. Blocking commands

`BLPOP`, `BRPOP` và `XREAD BLOCK` được thiết kế để **chờ dữ liệu** theo ngữ nghĩa của command. Một client chờ lâu ở `BLPOP` không nhất thiết là “Redis đang thực thi chậm và chặn mọi client” giống một Lua script dài.

Cần phân biệt:

- **Command blocking waiting for data** theo giao thức (đợi item/stream).
- **Server execution blocking** do một command CPU nặng.
- **Client timeout** trong lúc chờ theo cấu hình của ứng dụng.

Quan sát `blocked_clients`/client state cùng đặc tính lệnh, không coi mọi latency lớn của BLPOP là lỗi hiệu năng.

## 15. Nút thắt thứ ba: pipeline sâu, nhiều kết nối và output buffers

Pipelining giúp giảm round-trip khi có nhiều lệnh độc lập, nhưng gửi một batch quá lớn vẫn tạo áp lực.

### 15.1. Những tác động có thể thấy

- Nhiều command đang chờ xử lý trên một connection.
- Redis sinh nhiều response và cần output buffers.
- Java giữ hàng nghìn/hàng triệu futures chưa hoàn tất.
- Socket/network bị saturate, gây read/write backpressure.
- Một lệnh trả dữ liệu lớn làm các reply khác đến muộn.
- Throughput tăng nhưng p99 của request nhạy thời gian giảm chất lượng.

```text
Batch 16 commands  -> RTT overhead thấp hơn tuần tự
Batch 256 commands -> throughput có thể tăng
Batch 100k commands -> có thể gây queue/RAM spike
```

Đây là xu hướng minh họa, **không phải benchmark**. Batch tối ưu phụ thuộc RTT, response size, concurrency, client/server hardware và giới hạn SLA.

### 15.2. SLOWLOG có thể trống vì thời gian nằm ngoài server execution

Nếu từng `GET` chạy vài chục microsecond nhưng Java mất 200 ms chờ nhận 50.000 reply, SLOWLOG không nhất thiết có entry chậm. Phải xem queue depth, connection flush, byte network, output buffers và thời gian decode.

### 15.3. Giải pháp vận hành

- Giới hạn `maxCommandsPerBatch` và `maxInFlight`.
- Ước lượng **tổng bytes response**, không chỉ số command.
- Có backpressure khi Java queue/Redis output buffer tăng.
- Tách command nặng khỏi đường request latency-sensitive.
- Thử lệnh nhiều phần tử `MGET`/`HMGET` khi phù hợp.
- Không retry mù batch chứa `INCR`/`LPUSH` sau timeout không rõ kết quả.

## 16. Nút thắt thứ tư: memory, eviction, expiration và lazy freeing

Một hệ thống cache có `maxmemory` gần đầy sẽ có biểu hiện khác hệ thống chậm vì HGETALL:

- `evicted_keys` tăng, cache hit rate giảm.
- Request phải tải lại từ database, khiến latency end-to-end tăng.
- Memory fragmentation hoặc Redis RSS sát giới hạn OS.
- TTL nhiều key hết hạn cùng lúc gây cache stampede.
- Xóa object lớn bằng `DEL` hoặc expiration/eviction đồng bộ có thể ảnh hưởng latency.
- Lazyfree backlog lớn khiến memory vẫn cao dù key đã biến mất khỏi keyspace.

### 16.1. Đọc đúng từng metric

| Metric | Dấu hiệu | Không nên kết luận |
| --- | --- | --- |
| `used_memory` sát `maxmemory` | Redis sắp đụng memory limit | Tất cả lệnh chậm vì CPU |
| `evicted_keys` tăng nhanh | Cache pressure/eviction | Chỉ do một lệnh `GET` |
| `expired_keys` tăng mạnh | Nhiều key hết hạn | Redis có scheduler chính xác cho TTL |
| `lazyfree_pending_objects` cao | Nhiều object chờ giải phóng | Tổng RAM OS sẽ giảm ngay |
| `used_memory_rss` lớn hơn used_memory | Resident/allocator overhead | Chắc chắn memory leak |
| `keyspace_misses` tăng | Dữ liệu bị miss nhiều | Database phía sau không bị ảnh hưởng |

### 16.2. UNLINK không giải quyết mọi điểm nghẽn

Thay `DEL bigKey` bằng `UNLINK bigKey` có thể giảm thời gian main thread free object, nhưng RAM/CPU nền vẫn phải xử lý. Nếu vấn đề chính là **database thắt cổ chai vì hàng nghìn cache miss**, cần TTL jitter, single-flight, prewarming và capacity, không chỉ UNLINK.

## 17. Nút thắt thứ năm: fork, RDB, AOF và hạ tầng

Redis có thể phát sinh spike khi:

- `fork` để tạo background child xử lý RDB/AOF rewrite.
- Copy-on-write làm RSS tăng trong thời gian write mạnh.
- Disk fsync/I/O chậm với AOF.
- Swap/page faults hoặc memory pressure của OS.
- CPU host bị tranh chấp bởi process/container khác.
- Network packet loss, retransmission, TLS hoặc giới hạn băng thông.

### 17.1. Ghép LATENCY event với INFO persistence

```bash
redis-cli LATENCY LATEST
redis-cli LATENCY HISTORY fork
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO cpu
```

Nếu event `fork` có spike đúng lúc p99 tăng và RDB background save/AOF rewrite đang diễn ra, đó là **giả thuyết hợp lý** cần tiếp tục kiểm chứng bằng fork time, COW, disk/host metrics và thay đổi workload.

**Không** kết luận fork là root cause chỉ vì một event cùng ngày. Cần timestamp đồng bộ, thứ tự sự kiện và thử nghiệm/biện pháp có thể đo lại.

### 17.2. Intrinsic latency của host

Redis CLI cung cấp phép đo `--intrinsic-latency` để tìm các khoảng dừng do **scheduler/host** trên cùng máy nơi công cụ chạy:

```bash
redis-cli --intrinsic-latency 15
```

Con số `15` là khoảng thời gian chạy phép đo theo giao diện CLI. Công cụ này **không tạo yêu cầu qua network tới Redis** và có thể dùng CPU tích cực trong quá trình đo, do đó chỉ chạy trên host thử nghiệm hoặc theo quy trình chẩn đoán phù hợp. Không nhầm với `redis-cli --latency` đo PING round-trip tới Redis server.

### 17.3. Redis nhanh nhưng container vẫn chậm

Một container CPU-throttling hoặc bị cgroup giới hạn có thể khiến event loop không nhận được CPU đúng lúc. Dữ liệu SLOWLOG/LATENCY chỉ là một phần bằng chứng; kiểm tra thêm cgroup CPU throttling, host load, memory pressure và network của pod/container.

## 18. Nút thắt thứ sáu: Redis Cluster và replication

Trong Redis Cluster, một API có thể gửi lệnh tới nhiều primary, mỗi node có `SLOWLOG` và `LATENCY` **riêng**. Trung bình Cluster có vẻ khỏe nhưng một shard bị nóng.

### 18.1. Không chỉ đo một seed node

```text
Primary A: 80.000 ops/s, CPU cao, GET p99 cao
Primary B: 10.000 ops/s, ổn
Primary C: 12.000 ops/s, ổn

Nếu chỉ xem B, bạn có thể kết luận sai rằng Redis khỏe.
```

Cần:

- Thu thập `INFO`, SLOWLOG, LATENCY từ **tất cả primary liên quan**.
- Kiểm tra slot ownership và hot key/hash tag.
- Phân biệt client đang gặp `MOVED`/`ASK` do reshard/failover với server command slow.
- Theo dõi từng shard và replica, không chỉ tổng số operations.

### 18.2. Cross-slot và topology refresh

Lỗi `CROSSSLOT` là vấn đề **cách đặt key** cho một lệnh nhiều key, không phải request chậm cần giải bằng thêm CPU. `MOVED`/`ASK` là cơ chế redirect khi topology thay đổi; nhiều redirect và retry có thể làm Java latency tăng dù command trên Redis vẫn nhanh.

Lettuce Cluster cần topology refresh/redirect handling phù hợp; không dùng một `RedisClient` standalone gửi toàn bộ lệnh tới một IP rồi coi đó là đo Redis Cluster.

### 18.3. Replica lag và stale read

Nếu API đọc từ replica, request có thể nhận dữ liệu cũ khi replica chưa bắt kịp. Đây là vấn đề **consistency/replication lag**, không tự hiện lên trong SLOWLOG của primary.

Một đợt full synchronization có thể tiêu thụ network/CPU/RAM lớn và làm tăng latency; theo dõi `INFO replication`, offsets, RDB sync progress và network.

## 19. Thực hành Redis CLI: một bộ lệnh chẩn đoán tối thiểu

Khi nghi Redis chậm, trước tiên xác minh endpoint đúng và không chạy lệnh phá hủy:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO stats
redis-cli -h 127.0.0.1 -p 6379 INFO commandstats
redis-cli -h 127.0.0.1 -p 6379 INFO latencystats
redis-cli -h 127.0.0.1 -p 6379 INFO memory
redis-cli -h 127.0.0.1 -p 6379 INFO clients
redis-cli -h 127.0.0.1 -p 6379 INFO persistence

redis-cli -h 127.0.0.1 -p 6379 SLOWLOG GET 10
redis-cli -h 127.0.0.1 -p 6379 LATENCY LATEST
redis-cli -h 127.0.0.1 -p 6379 LATENCY DOCTOR
redis-cli -h 127.0.0.1 -p 6379 LATENCY HISTOGRAM
```

### 19.1. Ghi lại mốc đo

Mỗi lượt thu thập nên có:

```text
timestamp UTC / timezone
Redis node address + role
Redis version
command/latency configuration
p50/p95/p99 client request latency
ops/s, command mix, error rate
memory/RSS/maxmemory, CPU
replication/persistence/failover state
recent deploy/config changes
```

Nếu không lưu timestamp và node identity, một dòng SLOWLOG trên node A lúc 10:00 khó so với p99 API của node B lúc 10:20.

### 19.2. Lưu ý bảo mật

`SLOWLOG GET` và `CLIENT LIST` có thể lộ nội dung command hoặc địa chỉ client. Sử dụng ACL quyền đọc phù hợp, mask key/value có nhạy cảm và không copy raw output lên ticket công khai.

`CONFIG SET` có thể bị cấm ở managed Redis; không coi lỗi permission là lỗi hiệu năng.

## 20. Lab Docker: tạo SLOWLOG sample mà không phá dữ liệu thật

Lab chạy trên máy có Docker, không sử dụng Redis của ứng dụng. Image `redis:7.4` chỉ là phiên bản minh họa cố định; không phải tuyên bố bản Redis mới nhất.

### Bước 1. Khởi động container cô lập

```bash
docker run -d --name redis-perf-lab \
  -p 127.0.0.1:6392:6379 \
  redis:7.4 redis-server --save "" --appendonly no
```

Không mở cổng Redis ra Internet; lab không bật bảo mật/persistence đầy đủ nên **không dùng dữ liệu quan trọng**.

### Bước 2. Xác nhận phiên bản và ngưỡng

```bash
docker exec redis-perf-lab redis-cli INFO server
docker exec redis-perf-lab redis-cli CONFIG GET slowlog-log-slower-than
docker exec redis-perf-lab redis-cli CONFIG GET slowlog-max-len
docker exec redis-perf-lab redis-cli CONFIG GET latency-monitor-threshold
docker exec redis-perf-lab redis-cli CONFIG GET latency-tracking
```

### Bước 3. Chỉ trong lab, log mọi command để thấy cấu trúc entry

```bash
docker exec redis-perf-lab redis-cli CONFIG SET slowlog-log-slower-than 0
docker exec redis-perf-lab redis-cli CONFIG SET slowlog-max-len 256
docker exec redis-perf-lab redis-cli CONFIG SET latency-monitor-threshold 1
```

`slowlog-log-slower-than 0` là mức **rất chi tiết**; chỉ dùng trong lab có tải thấp. Không sao chép cấu hình này vào production.

### Bước 4. Tạo dữ liệu và chạy một số command

```bash
docker exec redis-perf-lab redis-cli SET demo:perf:greeting hello
docker exec redis-perf-lab redis-cli HSET demo:perf:profile:42 \
  name Linh tier gold points 100
docker exec redis-perf-lab redis-cli HMGET demo:perf:profile:42 name tier
docker exec redis-perf-lab redis-cli GET demo:perf:greeting
docker exec redis-perf-lab redis-cli PING
```

Để tạo một Hash vừa phải, thực hiện trên **Redis lab**:

```bash
docker exec redis-perf-lab redis-cli EVAL \
  "for i=1,2000 do redis.call('HSET',KEYS[1],'field:'..i,'value:'..i) end; return redis.call('HLEN',KEYS[1])" \
  1 demo:perf:large-hash

docker exec redis-perf-lab redis-cli HGETALL demo:perf:large-hash
```

`HGETALL` có thể in hàng nghìn dòng ra terminal; trong lab có thể bỏ qua output bằng redirect ở shell khi cần. Không mở rộng vòng EVAL thành hàng triệu phần tử trên Redis dùng chung. Script Lua chạy nhiều lệnh có thể chặn server trong thời gian thực thi.

### Bước 5. Đọc SLOWLOG

```bash
docker exec redis-perf-lab redis-cli SLOWLOG GET 20
docker exec redis-perf-lab redis-cli SLOWLOG LEN
```

Vì threshold = 0, các command đủ điều kiện được ghi, kể cả những command rất nhanh. Hãy xem ID, timestamp, duration tính µs và đối số. Không dự đoán một duration cố định vì máy lab và tải khác nhau.

### Bước 6. Đọc LATENCY và histogram

```bash
docker exec redis-perf-lab redis-cli LATENCY LATEST
docker exec redis-perf-lab redis-cli LATENCY DOCTOR
docker exec redis-perf-lab redis-cli LATENCY HISTOGRAM GET HGETALL EVAL
docker exec redis-perf-lab redis-cli INFO latencystats
docker exec redis-perf-lab redis-cli INFO commandstats
```

Nếu `LATENCY LATEST` trống dù command histogram có số liệu, điều đó không mâu thuẫn: có thể không có event nào vượt threshold ở những đoạn code được instrument trong thời gian thử.

### Bước 7. Quan sát network RTT qua redis-cli

Chạy từ **máy host** có redis-cli hoặc dùng CLI trong container:

```bash
redis-cli -h 127.0.0.1 -p 6392 --latency
```

Công cụ chạy liên tục cho tới khi dừng bằng `Ctrl+C`. Đây là phép đo RTT với PING của CLI, không phải p99 của HGETALL hoặc SLA của endpoint Java.

### Bước 8. Dọn lab

```bash
docker rm -f redis-perf-lab
```

Chỉ thực hiện khi container này thuộc lab của bạn và không có tác vụ khác đang dùng.

## 21. Benchmark: biến giả thuyết thành phép đo

Một tối ưu cần một phép đo **trước và sau** trên cùng điều kiện càng gần thực tế càng tốt.

### 21.1. Redis benchmark cơ bản

Chỉ dùng trên Redis lab:

```bash
redis-benchmark -h 127.0.0.1 -p 6392 \
  -n 100000 -c 50 -P 1 -t get,set -q

redis-benchmark -h 127.0.0.1 -p 6392 \
  -n 100000 -c 50 -P 16 -t get,set -q
```

- `-n`: tổng số request test mục tiêu.
- `-c`: số client/connections đồng thời của benchmark.
- `-P`: mức pipelining, giúp xem tác động của RTT.
- `-t`: nhóm command benchmark, không tự mô phỏng toàn bộ ứng dụng.
- `-q`: hiển thị kết quả gọn.

**Đừng chạy benchmark 100.000 requests trên Redis production hoặc instance chia sẻ.** Benchmark chủ động tạo tải và có thể gây SLA violation.

### 21.2. Cần giữ những biến nào?

- Cùng dataset, key size và kiểu dữ liệu.
- Cùng request concurrency, RTT, network region.
- Cùng Redis version, persistence/replication mode và CPU quota.
- Cùng cache hit rate nếu benchmark read-through.
- Cùng payload và đường serialization Java.
- Cùng thời gian warm-up và cách thu thập p95/p99.
- Không có hai đợt benchmark khác chạy đồng thời làm nhiễu.

### 21.3. Các phép đo quan trọng

| Metric | Ý nghĩa |
| --- | --- |
| Throughput ops/s | Năng lực hoàn thành command dưới tải |
| App requests/s | Năng lực API thật, không đồng nghĩa Redis ops/s |
| Client p50/p95/p99 | Trải nghiệm phía ứng dụng |
| Server command p50/p99 | Thời gian xử lý Redis theo histogram |
| Error/timeout/retry rate | Độ tin cậy của kết quả |
| Bytes in/out | Tác động network/serialization |
| CPU user/system | Mức bận của Redis và host |
| Memory/RSS/eviction | Headroom và pressure |
| Replication/persistence spikes | Tải nền ảnh hưởng latency |
| GC pause/event-loop lag | Tắc nghẽn phía Java |

Không chọn cấu hình “tốt nhất” chỉ vì throughput cao nhất nếu p99 hoặc error rate vượt SLA.

## 22. Java Lettuce: đo client RTT và xem INFO

Ví dụ Java 17/Lettuce dưới đây lấy vài section `INFO` và đo **100 lần `PING` round-trip từ Java**. Nó minh họa cách tách metric client khỏi server, không phải một benchmark đủ mạnh để đưa ra capacity planning.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class RedisLatencyProbe {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6392");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // Warm-up: tránh trộn lần kết nối/JIT đầu tiên với mẫu đo.
            for (int i = 0; i < 20; i++) {
                redis.ping();
            }

            List<Long> roundTripsMicros = new ArrayList<>(100);
            for (int i = 0; i < 100; i++) {
                long begin = System.nanoTime();
                redis.ping();
                long elapsedNanos = System.nanoTime() - begin;
                long elapsedMicros =
                        TimeUnit.NANOSECONDS.toMicros(elapsedNanos);
                roundTripsMicros.add(elapsedMicros);
            }

            Collections.sort(roundTripsMicros);
            System.out.println("PING client RTT p50 (us) = " +
                    percentile(roundTripsMicros, 0.50));
            System.out.println("PING client RTT p95 (us) = " +
                    percentile(roundTripsMicros, 0.95));
            System.out.println("PING client RTT p99 (us) = " +
                    percentile(roundTripsMicros, 0.99));

            // INFO là quan sát server-side, không tự đo HTTP latency.
            System.out.println(redis.info("commandstats"));
            System.out.println(redis.info("latencystats"));
            System.out.println(redis.info("memory"));
            System.out.println(redis.info("clients"));
        } finally {
            client.shutdown();
        }
    }

    private static long percentile(List<Long> sorted, double quantile) {
        int index = Math.max(
                0,
                (int) Math.ceil(quantile * sorted.size()) - 1
        );
        return sorted.get(Math.min(index, sorted.size() - 1));
    }
}
```

### 22.1. Đọc kết quả đúng

- `PING` RTT bao gồm đường Java → network → Redis → network → Java, không phải server GET latency.
- Mẫu `100` lần trên loopback **không** đủ đại diện production và percentile p99 sẽ rất nhạy một mẫu bất thường.
- `TimeUnit.NANOSECONDS.toMicros` làm tròn xuống microsecond; mẫu rất nhỏ có thể hiển thị 0 µs, không có nghĩa thật sự mất 0 thời gian.
- Đo trên chính host/region/service thực tế; container local khác topology production.
- Nếu muốn đo GET/HMGET, thay PING bằng command mang đúng key size, cache hit rate và codec; đừng lấy `PING p99` áp vào mọi operation.
- Lấy histogram Redis cùng lúc theo node, rồi so với RTT của Java để định vị khoảng chênh.

### 22.2. SLOWLOG trong Java và môi trường lớn

Lettuce có API cho nhiều lệnh quản trị, nhưng kiểu trả về và hỗ trợ thay đổi theo version/driver. Với hệ thống production, ưu tiên một **collector có quyền đọc giới hạn** và metric exporter, thay vì mỗi request HTTP gọi `SLOWLOG GET` rồi parse entry.

Không bật `MONITOR` hoặc SLOWLOG threshold 0 từ một ứng dụng server mỗi khi request chậm: đó là chẩn đoán xâm nhập và có thể làm hệ thống chậm thêm.

## 23. Case study A: HGETALL khiến p99 tăng

**Triệu chứng:**

- Endpoint Java `GET /user/42` đôi lúc mất 180 ms.
- `SLOWLOG GET` chứa `HGETALL user:42:full` chạy hàng chục ms.
- `INFO commandstats` cho thấy `hgetall` có tổng usec và mean cao hơn bình thường.
- Network outbound tăng do response chứa hàng chục nghìn field.

### 23.1. Giả thuyết

Ứng dụng đang yêu cầu toàn bộ Hash dù chỉ dùng vài field; thời gian xử lý server và payload tăng theo số phần tử.

### 23.2. Biện pháp

- Đổi sang `HMGET` nếu nghiệp vụ chỉ cần các field xác định.
- Thiết kế cache materialized view/projection riêng cho endpoint.
- Với thao tác quản trị cần duyệt tất cả field, dùng `HSCAN` theo cursor và batch.
- Đặt giới hạn kích thước/cảnh báo big Hash, không để một record tăng không kiểm soát.
- Đo lại p99 Redis command và Java endpoint.

### 23.3. Điều không nên làm

Chỉ nâng `slowlog-log-slower-than` từ 10 ms lên 100 ms để log không còn entry. Điều đó **chỉ thay khả năng quan sát**, không sửa thời gian thực thi.

## 24. Case study B: Redis command nhanh, Java Redis GET vẫn chậm

**Triệu chứng:**

```text
GET histogram Redis p99: 120 us
SLOWLOG: không có GET > 10 ms
Java GET p99: 70 ms
Java event loop lag: tăng
Network/response volume: tăng
```

### 24.1. Các giả thuyết ưu tiên

1. Java event loop hoặc callback bị block bởi logic đồng bộ nặng.
2. Connection pool/queue bị quá tải hoặc tạo connection liên tục.
3. Network/TLS/packet loss trong đường service tới Redis.
4. Client nhận response lớn và decode tốn CPU/GC.
5. Pipeline quá sâu khiến client chờ nhiều reply.
6. Một node Cluster cụ thể bị chậm nhưng dashboard đang xem node khác.

### 24.2. Quy trình kiểm tra

- Đo latency PING RTT từ **cùng mạng** với Java service.
- Xem Java GC pause, thread dumps, event-loop lag, Netty queues.
- Đọc Redis `INFO clients`, output buffer và `INFO stats`.
- So p99 Redis command theo **đúng node** với p99 Java theo **đúng command và thời gian**.
- Thử giới hạn concurrency/batch size và xem latency cải thiện không.
- Xác minh service không dùng client standalone với Redis Cluster.

### 24.3. Kết luận

**SLOWLOG không ghi gì không chứng minh Redis không liên quan**, nhưng nó giúp bác bỏ giả thuyết “một command GET tự tốn 70 ms CPU Redis” nếu histogram và các bằng chứng tương ứng cùng cho thấy server execution thấp.

## 25. Case study C: spike do fork/AOF, không phải HGETALL

**Triệu chứng:**

- Một số request có spike 200 ms theo chu kỳ.
- `LATENCY HISTORY fork` hoặc event liên quan persistence xuất hiện gần thời điểm spike.
- `INFO persistence` có `rdb_bgsave_in_progress`/`aof_rewrite_in_progress` tại những khoảng liên quan.
- SLOWLOG không có lệnh cụ thể kéo dài tương ứng.

### 25.1. Chẩn đoán

Xác minh:

- Lịch RDB/AOF rewrite và thời gian fork.
- RAM free/used/RSS/COW của Redis.
- CPU host, I/O disk, cgroup throttling.
- Tần suất ghi khi child process đang chạy.
- Network/disk của replica nếu full sync cũng xuất hiện.

### 25.2. Biện pháp có thể xem xét

- Bổ sung RAM headroom, giảm fragmentation/COW hoặc điều chỉnh lịch tác vụ nặng.
- Thử tuning persistence trong staging theo mục tiêu RPO.
- Giảm dữ liệu quá lớn, tách workload/shard khi cần.
- Tránh ép nhiều full sync/RDB rewrite đồng thời dưới peak traffic.
- Đo lại **app p99 và durability metrics**.

**Không tắt AOF/RDB production chỉ để xóa event latency** mà bỏ qua rủi ro mất dữ liệu.

## 26. Sơ đồ quyết định: điều tra theo lớp

```mermaid
flowchart TD
    Start["App báo Redis chậm"] --> Client["Đo p95/p99 phía Java<br/>theo command/node"]
    Client --> Slow{"SLOWLOG có command<br/>tốn nhiều ms trùng thời điểm?"}
    Slow -->|"Có"| Cmd["Kiểm tra data size, big key,<br/>O(N), Lua, blocking"]
    Slow -->|"Không hoặc không rõ"| Hist{"Histogram server command<br/>có tail cao?"}
    Hist -->|"Có"| Server["Kiểm tra CPU, queueing,<br/>persistence, memory, hot shard"]
    Hist -->|"Không"| Network["Kiểm tra network RTT,<br/>Java GC, event loop,<br/>pool/queue/output buffers"]
    Cmd --> Evidence["Thu thập INFO/LATENCY<br/>và trace đúng timestamp"]
    Server --> Evidence
    Network --> Evidence
    Evidence --> Fix["Thay một yếu tố có kiểm soát"]
    Fix --> Verify["So p99, throughput,<br/>error và correctness trước/sau"]
```

### 26.1. Những câu hỏi không được bỏ qua

1. Lệnh nào, key nào, node nào và thời điểm nào có latency?
2. Có thay đổi phiên bản Redis/driver, deploy Java hoặc traffic không?
3. Redis CPU cao hay CPU host bị throttling?
4. Có command O(N), big key hoặc script kéo dài không?
5. Có fork/RDB/AOF/repl full sync đúng thời điểm không?
6. Memory có chạm `maxmemory`, eviction/expired/miss tăng không?
7. Java có GC/event-loop lag hoặc pipeline queue dồn không?
8. Network giữa service và Redis có RTT/retransmit tăng không?
9. Cluster có hot shard/slot, MOVED/ASK/retry bất thường không?
10. Thay đổi được đề xuất có giữ nguyên correctness, TTL, transaction và durability không?

## 27. Dashboard và runbook đề xuất

### 27.1. Một bảng metric tối thiểu

| Nhóm | Metric/đơn vị | Đặt câu hỏi |
| --- | --- | --- |
| API | request p50/p95/p99 ms, error % | Người dùng đang chịu gì? |
| Java Redis client | per-command RTT ms, queue depth, timeouts | Mất thời gian trước/sau server không? |
| Redis command | SLOWLOG µs, histogram µs, INFO usec/call | Nhóm command nào chậm? |
| Redis workload | ops/s, calls/s từng command | Workload đổi thế nào? |
| Network | bytes/s, RTT, retransmits | Có bão hòa mạng hoặc payload lớn không? |
| CPU | Redis/host CPU, throttling | Event loop có đủ CPU không? |
| Memory | used_memory, RSS, maxmemory, eviction | Có áp lực RAM/cache miss không? |
| Persistence | fork/AOF/RDB events, COW/disk | Spike có khớp tác vụ nền không? |
| Replication | link, lag, full/partial sync | Read replica có stale hoặc tạo tải không? |
| Cluster | per-primary p99/CPU/slot/hot keys | Có shard bất cân bằng không? |
| JVM | GC pauses, event loop lag, connection pool | Tắc nghẽn trong client? |

Nên giữ **node labels, Redis role, environment, timestamp và phiên bản** để tránh trộn các mẫu không tương thích.

### 27.2. Khi cần gửi báo cáo sự cố

Báo cáo nên có:

```text
Impact:
  API nào? p99 từ bao nhiêu lên bao nhiêu? error rate?
Timeline:
  Từ khi nào? Có deploy/failover/reshard/persistence không?
Evidence:
  SLOWLOG IDs + duration, LATENCY events, INFO deltas
  Java RTT/GC, network, CPU, memory, command mix
Hypothesis:
  Vì sao bằng chứng ủng hộ nguyên nhân đó?
Mitigation:
  Thay đổi gì, điều kiện dừng/rollback là gì?
Validation:
  p95/p99/throughput/errors sau thay đổi
  Có giữ correctness/durability/TTL/consistency không?
```

Không dùng một ảnh chụp SLOWLOG rồi kết luận chắc chắn root cause mà không đối chiếu các lớp khác.

## 28. Lỗi chẩn đoán thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `SLOWLOG` trống nên Redis không có latency | Không đo network/queue, có threshold | Xem LATENCY, histogram, client/host metrics |
| Đặt slowlog threshold 100 nghĩa 100 ms | Đơn vị thực tế là µs | Quy đổi 100 ms = 100000 µs |
| Đặt latency monitor 1000 nghĩa 1000 µs | Đơn vị là ms | 1000 nghĩa 1 giây |
| Dùng `LATENCY HISTORY command` như `LATENCY HISTOGRAM GET` | Event khác command histogram | Kiểm tra tên event vs command |
| So p99 Java GET với histogram HGETALL | Khác workload/tầng đo | Cùng command, node, cửa sổ thời gian |
| Lấy INFO usec_per_call làm p99 | Đó là mean | Dùng histogram và SLOWLOG |
| Bật SLOWLOG 0 trên production nhiều giờ | Overhead, log vòng nhanh, rủi ro dữ liệu | Threshold theo SLA, kiểm soát thu thập |
| Chạy `MONITOR` trên production busy | Chi phí/volume lớn, rủi ro dữ liệu nhạy cảm | Dùng INFO/SLOWLOG/metrics |
| Chỉ xem seed node trong Cluster | Hot shard khác bị bỏ sót | Thu thập mọi primary/replica liên quan |
| Coi BLPOP chờ item như script CPU nặng | Blocking wait khác server execution | Xem command semantics và blocked_clients |
| Tối ưu p99 bằng cách tắt AOF | Có thể mất durability | Đo và quyết định theo RPO/RTO |
| Tăng maxmemory để chữa mọi request chậm | Nhiều nguyên nhân không liên quan memory | Kiểm tra eviction/RSS/CPU/network |
| Retry mọi Redis timeout | Side effect có thể đã chạy | Idempotency/reconciliation |
| Benchmark một String 10 byte rồi suy cho Hash 1 MB | Workload không đại diện | So đúng key size/type/codec |
| Dùng kết quả SLOWLOG làm audit log | Buffer hữu hạn, argv có thể rút gọn | Hệ thống audit bền vững riêng |
| Không đo sau tối ưu | Không biết regression | So SLO, throughput, errors, CPU và correctness |

## 29. Bài tập tự kiểm tra có đáp án

**Câu 1.** `slowlog-log-slower-than 2000` tương đương bao nhiêu mili giây?

**Đáp án:** 2000 µs = **2 ms**.

**Câu 2.** `latency-monitor-threshold 20` nghĩa là 20 microsecond?

**Đáp án:** Không. Đơn vị của latency monitor threshold là **20 ms**.

**Câu 3.** Client Java GET mất 120 ms nhưng SLOWLOG không có GET. Có thể kết luận Redis chưa bao giờ gây chậm không?

**Đáp án:** Không. SLOWLOG chỉ đo command execution vượt ngưỡng; network, queue, GC, output buffer và các event nội bộ có thể khiến RTT tăng.

**Câu 4.** `LATENCY HISTORY command` và `LATENCY HISTOGRAM GET` là cùng một phép đo?

**Đáp án:** Không. `HISTORY command` là event monitor, `HISTOGRAM GET` là phân phối thời gian thực thi command GET trong latency tracking.

**Câu 5.** `INFO commandstats` có usec_per_call HGETALL = 500. Đây là p99 500 ms?

**Đáp án:** Không. Đó là trung bình khoảng **500 µs** mỗi lần HGETALL theo khoảng thống kê.

**Câu 6.** SLOWLOG duration = 34000. Redis thực thi command trong bao lâu?

**Đáp án:** 34000 µs = **34 ms**.

**Câu 7.** Một Hash có 500.000 field, Java chỉ cần `name` và `tier`. Phương án nào đáng thử?

**Đáp án:** `HMGET hash name tier` thay `HGETALL`, nếu nghiệp vụ chỉ cần đúng hai field.

**Câu 8.** `SLOWLOG LEN` trả 128, có phải từ lúc server chạy chỉ có 128 lệnh chậm không?

**Đáp án:** Không. Nó đếm số entry đang giữ, bị giới hạn bởi `slowlog-max-len` và vòng log.

**Câu 9.** `LATENCY LATEST` trống khi `latency-monitor-threshold=0`. Redis chắc chắn chưa có spike?

**Đáp án:** Không. Event monitor có thể đang tắt.

**Câu 10.** Vì sao p99 Java GET có thể cao khi Redis GET histogram p99 thấp?

**Đáp án:** Thời gian nằm ngoài server execution: network RTT, Java queue/event loop/GC, decode payload hoặc load balancing sai node.

**Câu 11.** Redis Cluster có A/B/C, một primary A bị nóng. Xem INFO từ B có đủ không?

**Đáp án:** Không. Cần per-primary metrics và slot/hot-key mapping, cũng như client routing.

**Câu 12.** Thấy `fork` spike cùng thời điểm p99 tăng. Có nên tắt AOF/RDB ngay?

**Đáp án:** Không. Cần kiểm chứng liên hệ với persistence, OS/CPU/RSS/COW và đánh giá durability trước mọi thay đổi.

**Câu 13.** `BLPOP` chờ 5 giây rồi trả item; có nhất thiết Redis main thread bận 5 giây?

**Đáp án:** Không. Đây có thể là thời gian client bị block theo ngữ nghĩa chờ dữ liệu; khác script CPU nặng giữ server bận.

**Câu 14.** Bật `SLOWLOG` threshold 0 trong lab giúp điều gì?

**Đáp án:** Quan sát cấu trúc entry ngay cả với lệnh nhanh; không thích hợp làm default trong production bận vì overhead và lượng log.

**Câu 15.** Đo Redis GET p99 từ 180 µs xuống 80 µs, nhưng HTTP p99 không đổi. Đã tối ưu thành công chưa?

**Đáp án:** Có thể tối ưu riêng server GET nhưng chưa cải thiện SLO HTTP vì nút thắt nằm ở chỗ khác; cần phân tích request end-to-end.

**Câu 16.** Pipeline tăng throughput nhưng Java p99 cũng tăng; nên làm gì?

**Đáp án:** Giới hạn batch/in-flight, đo response bytes, queue, output buffer và error; chọn ngưỡng dựa trên SLO, không chỉ throughput.

**Câu 17.** `LATENCY RESET` có xóa tất cả commandstats và keyspace không?

**Đáp án:** Không. Nó liên quan lịch sử event latency monitor; không phải lệnh xóa key và không được coi là reset mọi hệ thống thống kê.

**Câu 18.** Một lệnh `INCR` timeout khi app gọi Redis; retry có chắc an toàn không?

**Đáp án:** Không. Lệnh có thể đã chạy nhưng response mất. Cần idempotency hoặc đối soát để tránh tăng trùng.

## 30. Checklist triển khai giám sát Redis hiệu năng

Trước khi tuyên bố đã có hệ thống chẩn đoán latency đủ dùng, xác nhận:

1. **Mục tiêu SLA/SLO:** đo p95/p99 ở endpoint Java và theo operation Redis quan trọng.
2. **Đơn vị:** mọi dashboard phân biệt µs, ms, giây và bytes.
3. **Redis server:** có `INFO server`/version/node/role trong mỗi tập số liệu.
4. **Slow Log:** cấu hình threshold phù hợp tải; ghi nhận max-len và chu kỳ đọc.
5. **Lat monitor:** kiểm tra `latency-monitor-threshold` và event phù hợp phiên bản.
6. **Histogram:** khi hỗ trợ, thu command percentiles trong `INFO latencystats`/`LATENCY HISTOGRAM`.
7. **Command stats:** thu call rate, total usec và mean theo cửa sổ, xử lý counter reset.
8. **Latency timeline:** có timestamp đồng bộ giữa Java, Redis, host và tracing.
9. **Network:** đo RTT từ chính service region, bytes throughput và retransmits.
10. **Clients:** theo dõi connection count, blocked clients và output buffers.
11. **Memory:** theo dõi used_memory/maxmemory/RSS/fragmentation/eviction/expired/misses.
12. **Persistence:** theo dõi RDB/AOF/fork/COW và ảnh hưởng tới p99.
13. **Replication:** theo dõi lag, full sync, failover và read-from-replica policy.
14. **Cluster:** mỗi primary/replica có metric riêng, không chỉ seed node hoặc tổng.
15. **Hot keys:** có kế hoạch khảo sát big/hot key an toàn, không dùng KEYS * tùy tiện.
16. **Lua:** đo `EVAL`/`FCALL`, giới hạn công việc trong một lần gọi và giữ atomicity.
17. **Pipeline:** có max batch size/in-flight và backpressure.
18. **Java:** biết GC pause, event loop lag, connection timeout, codec/serialization.
19. **Bảo mật:** Slow Log/CLIENT LIST và telemetry được phân quyền và mask dữ liệu nhạy cảm.
20. **Can thiệp:** `MONITOR`, benchmark, CONFIG SET/RESET có runbook và quyền rõ ràng.
21. **Hypothesis:** với mỗi sự cố, có giả thuyết và metric xác nhận/bác bỏ.
22. **Rollback:** biết cách quay lại sau đổi cấu hình hoặc code nếu p99/error xấu hơn.
23. **Verification:** so p99, throughput, error, CPU/memory **và correctness** trước/sau.
24. **Capacity:** đã kiểm thử cả giờ peak, persistence và failover chứ không chỉ idle loopback.
25. **Lưu trữ:** dữ liệu monitoring có retention phù hợp để điều tra vấn đề gián đoạn.

## 31. Ghi nhớ

- **`SLOWLOG` đo thời gian command thực thi trên Redis**, không đo trọn request RTT của Java. Đơn vị cấu hình và duration là **microsecond**.
- **`LATENCY monitor` theo dõi những event spike** với threshold **millisecond**; `LATENCY DOCTOR` chỉ đưa gợi ý dựa trên event đã ghi.
- **`LATENCY HISTOGRAM` và `INFO latencystats`** trên Redis hỗ trợ tracking phản ánh phân bố thời gian server command; khác với event history và khác với app p99.
- **`INFO commandstats`** giúp biết nhóm lệnh nào tốn tổng thời gian server, nhưng mean không thay thế histogram/tail.
- **Slow Log trống không có nghĩa hệ thống không chậm**: queue, network, Java GC, output buffer, replication và persistence vẫn có thể tạo latency.
- **Lệnh O(N), big keys và script dài** có thể giữ server bận; tối ưu bằng cách giảm dữ liệu trả, phân trang và dùng command đúng ngữ nghĩa.
- **Pipeline quá sâu** có thể tăng throughput nhưng làm p99 xấu đi do queue/buffer và response lớn.
- **Memory pressure/eviction/expiration** có thể tạo cache miss và workload phía sau, không tự giải quyết bằng UNLINK hoặc tăng maxmemory.
- **Redis Cluster cần metric theo từng primary và slot**; không được suy ra Cluster khỏe chỉ vì một seed node khỏe.
- **Tối ưu không được phá tính đúng đắn:** đặc biệt với TTL, transaction, Lua, replication, idempotency và persistence.
- **Chẩn đoán dựa trên bằng chứng:** cùng timestamp, cùng node, cùng command, cùng loại workload; thay một yếu tố và đo lại.

Thành thạo SLOWLOG, LATENCY và các metric xung quanh giúp chuyển câu hỏi mơ hồ “Redis chậm” thành câu hỏi có thể kiểm chứng: **chậm tại command nào, thời điểm nào, ở node nào, do server execution hay do network/client, và biện pháp nào cải thiện SLO thật sự**.

### Tài liệu Redis tham khảo

- [Redis Slow Log](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [SLOWLOG command](https://redis.io/docs/latest/commands/slowlog/)
- [LATENCY command](https://redis.io/docs/latest/commands/latency/)
- [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/)
- [INFO command](https://redis.io/docs/latest/commands/info/)
- [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis command reference](https://redis.io/commands/)

