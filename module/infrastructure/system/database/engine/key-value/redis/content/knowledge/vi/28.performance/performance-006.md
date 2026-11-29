# Phát hiện big key, hot key và truy vấn quá rộng trong Redis

Redis thường phản hồi các lệnh đơn giản với độ trễ thấp, nhưng điều đó không có nghĩa mọi key và mọi truy vấn đều “nhẹ”. Một API học trực tuyến có thể chậm bất thường khi một Hash khóa học chứa hàng triệu field, một key metadata bị đọc hàng chục nghìn lần mỗi giây, hoặc một endpoint vô tình gọi `HGETALL` cho dữ liệu đáng lẽ chỉ cần hai field. Các triệu chứng giống nhau — CPU tăng, p99 cao, Redis timeout — nhưng **nguyên nhân và cách sửa khác nhau**.

Bài học thuộc chương **Hiệu năng** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mô-đun nghiên cứu Redis từ String, Hash, Set, Sorted Set, Streams và TTL đến cache, thiết kế key, replication, clustering, Java client và chẩn đoán hiệu năng. Trong phạm vi này, chúng ta tập trung vào ba vấn đề:

- **Big key:** một key có giá trị lớn về byte, số phần tử hoặc chi phí thao tác.
- **Hot key:** một key nhận tần suất truy cập hoặc lượng công việc bất thường.
- **Truy vấn quá rộng:** lệnh đọc/quét trả về hoặc xử lý quá nhiều dữ liệu, dù key không phải lớn nhất trong toàn hệ thống.

**Thông điệp chính:** *Big* không đồng nghĩa *hot*, *hot* không đồng nghĩa *slow command*, và một lệnh chạy nhanh trong Redis vẫn có thể làm ứng dụng Java chậm do mạng, kích thước phản hồi hoặc giải mã dữ liệu.

## 1. Ba loại rủi ro và một ví dụ thực tế

Giả sử nền tảng học trực tuyến có các key:

```text
edu:course:42:metadata              -> String JSON nhỏ, đọc 50.000 lần/s
edu:course:42:progress-by-student   -> Hash có 600.000 field
edu:course:42:leaderboard           -> ZSET có 200.000 member
edu:events:learning                 -> Stream chứa nhiều triệu entry
edu:course:42:summary               -> Hash 20 field, API luôn HGETALL
```

| Hiện tượng | Nguyên nhân chính | Biện pháp ưu tiên |
| --- | --- | --- |
| Metadata nhỏ nhưng bị GET liên tục | **Hot key đọc** | L1/HTTP cache, giảm QPS, single-flight |
| Hash hàng trăm nghìn field | **Big key theo cardinality/bộ nhớ** | Phân vùng theo entity, giới hạn tăng trưởng |
| Leaderboard trả toàn bộ 200.000 member | **Truy vấn quá rộng trên big key** | Giới hạn phạm vi, phân trang, cache top-N |
| Stream tăng không giới hạn | **Big key do retention** | Thiết kế trimming/consumer, đo PEL và RPO |
| Hash 20 field nhưng bị query hàng nghìn lần/s | **Tổng tải cao do hot access** | Đo tổng QPS/response và tối ưu cách gọi |

Một key có thể vừa *big* vừa *hot*. Ngược lại, một key lớn lưu làm archive nhưng hiếm được đọc có thể gây rủi ro RAM, RDB/AOF/replication, song **chưa chắc** là nguồn gây CPU hoặc latency hiện tại.

```mermaid
flowchart TD
    A["Redis p99/CPU/memory bất thường"] --> B{"Triệu chứng chính?"}
    B -->|"Một key rất lớn"| C["Đo bytes, cardinality và kiểu dữ liệu"]
    B -->|"Một key bị gọi quá nhiều"| D["Đo tần suất theo key/tenant/API"]
    B -->|"Một request kéo nhiều dữ liệu"| E["Xem command, số phần tử, reply bytes"]
    C --> F["Thay data model / chia nhóm / retention"]
    D --> G["Cache / rate limit / chia workload"]
    E --> H["Projection / giới hạn COUNT / phân trang"]
    F --> I["Benchmark và kiểm chứng tính đúng"]
    G --> I
    H --> I
```

## 2. Thế nào là big key? Không có một con số chung

**Big key** có thể được gọi là lớn theo nhiều chiều:

1. **Byte của value:** một String chứa ảnh base64 hoặc JSON hàng chục MiB.
2. **Cardinality:** một Hash có nhiều field, Set có nhiều member, ZSET có nhiều phần tử, List dài hoặc Stream nhiều entry.
3. **Chi phí truy cập:** một lệnh phải duyệt/copy/serialize rất nhiều phần tử.
4. **Chi phí cập nhật/quản lý:** key khổng lồ làm xóa, nhân bản, snapshot, AOF, migrate slot hoặc đọc qua mạng trở nên tốn kém.
5. **Tính không cân đối:** một key dùng lượng RAM hay QPS vượt xa phần lớn key khác trong **cùng workload**.

Ví dụ một String 4 MiB có thể là “big” trong dịch vụ API đặt mục tiêu phản hồi 5 ms, trong khi một Hash chứa 10.000 field ngắn có thể vẫn phù hợp cho một tác vụ batch ít khi chạy. **Ngưỡng quyết định phải xuất phát từ SLO, RAM, băng thông và kiểu lệnh thực**, không phải khẳng định mọi key trên 1 MiB đều sai.

### Chi phí dữ liệu lớn có nhiều mặt

```text
Big key
  ├── RAM và allocator overhead
  ├── Reply bytes khi GET / HGETALL / SMEMBERS ...
  ├── Network và thời gian deserialize ở Java
  ├── Tác động đến replication / AOF / RDB
  ├── Chậm khi migration / failover / backup
  └── Nguy cơ tạo spike khi xóa/expire/evict
```

Không suy rằng `GET` có độ phức tạp trung bình O(1) ở phần **tra cứu key** thì thời gian gửi String 10 MiB qua mạng và tạo Java object cũng O(1) theo số byte. Độ phức tạp lệnh Redis và **chi phí end-to-end** không phải một đại lượng.

## 3. Đo theo byte, số phần tử và kích thước phản hồi

Một tập lệnh **chỉ đọc** thường dùng để khám phá một key cụ thể:

```redis
TYPE edu:course:42:progress-by-student
MEMORY USAGE edu:course:42:progress-by-student
HLEN edu:course:42:progress-by-student
TTL edu:course:42:progress-by-student
```

Chọn lệnh đo số lượng phù hợp với type:

| Kiểu | Đo quy mô giá trị | Lệnh có nguy cơ trả toàn bộ |
| --- | --- | --- |
| String | `STRLEN key` (byte) | `GET key` |
| Hash | `HLEN key` | `HGETALL key`, `HKEYS key`, `HVALS key` |
| Set | `SCARD key` | `SMEMBERS key` |
| Sorted Set | `ZCARD key` | `ZRANGE key 0 -1 WITHSCORES` |
| List | `LLEN key` | `LRANGE key 0 -1` |
| Stream | `XLEN key` | `XRANGE key - +` |

Đừng dùng `HGETALL` chỉ để kiểm tra Hash có bao nhiêu field: `HLEN` rẻ hơn và không phải trả về toàn bộ dữ liệu. Tương tự, đừng gọi `SMEMBERS` để đếm Set: dùng `SCARD`.

### MEMORY USAGE tính gì?

`MEMORY USAGE key` trả **ước lượng byte RAM liên quan tới key và giá trị trong Redis**, bao gồm những overhead mà Redis tính cho cấu trúc dữ liệu đó. Với kiểu dữ liệu có nhiều phần tử lồng nhau, Redis có thể dùng lấy mẫu để ước lượng:

```redis
MEMORY USAGE edu:course:42:progress-by-student
MEMORY USAGE edu:course:42:progress-by-student SAMPLES 5
```

`SAMPLES 0` yêu cầu xét tất cả phần tử để tính chính xác hơn theo phương thức của lệnh, nhưng **có thể tốn thời gian với key lớn**; tránh dùng bừa bãi trên production. `MEMORY USAGE` cũng không phải số byte chính xác mà JVM sẽ nhận về trong phản hồi hay kích thước file AOF trên đĩa.

### Đo payload thực tế

Nếu đang điều tra endpoint Java, ngoài bộ nhớ của key còn cần đo **reply bytes, số field/member trả về, thời gian deserialize và kích thước object sau giải mã**. Một Hash nhỏ về byte nhưng API gọi lặp lại rất nhiều lần vẫn có thể tạo tổng bandwidth lớn.

## 4. redis-cli --bigkeys: tìm ứng viên big key mà không KEYS *

Redis CLI hỗ trợ một chế độ **khảo sát tuần tự qua SCAN** và báo những key nổi bật theo từng kiểu dữ liệu:

```bash
redis-cli -h 127.0.0.1 -p 6379 --bigkeys
```

Trên Docker lab:

```bash
docker exec redis-perf-lab redis-cli --bigkeys
```

**Điểm cần hiểu:**

- Công cụ sử dụng cơ chế duyệt kiểu `SCAN` thay vì yêu cầu Redis trả ngay tất cả key bằng `KEYS *`.
- Với String, báo cáo có thể dùng **độ dài byte**; với Hash/List/Set/ZSET/Stream thường dùng **số field/member/entry**, không phải tất cả đều là byte RAM.
- Kết quả là **khảo sát tại thời gian chạy**, không phải snapshot nhất quán khi key liên tục được tạo/xóa.
- SCAN toàn database vẫn có chi phí CPU, network và thời gian; với hàng chục triệu key, cần lập lịch và giảm tốc độ.
- “Largest Hash” theo `HLEN` **không chắc** cũng là Hash dùng nhiều RAM nhất vì độ dài field/value khác nhau.

Một số redis-cli cho phép dùng `-i` để chèn khoảng nghỉ trong chế độ quét:

```bash
redis-cli --bigkeys -i 0.05
```

Giá trị `0.05` biểu thị khoảng nghỉ 0,05 giây theo cách CLI áp dụng khi quét; **kiểm tra `redis-cli --help` trên bản đang dùng**. Đây không phải giới hạn CPU/QPS cứng; đừng coi việc thêm `-i` là đủ để bảo vệ production nếu lịch quét và dataset chưa được đánh giá.

### Cách diễn giải kết quả

```text
Một ví dụ giả định:
Largest hash: edu:course:42:progress-by-student (100000 fields)
Largest string: edu:catalog:snapshot (4194304 bytes)
```

Đây là **ví dụ kết quả**, không phải output thực đã chạy. Hash 100.000 field và String 4 MiB cần đánh giá theo **số byte thực, request pattern, TTL, lệnh đang dùng và mức SLO** trước khi quyết định phân mảnh.

## 5. redis-cli --memkeys: nhìn từ dung lượng RAM

Một số phiên bản redis-cli hiện đại có chế độ:

```bash
redis-cli --memkeys
```

Trên Redis lab:

```bash
docker exec redis-perf-lab redis-cli --memkeys
```

Ý tưởng của `--memkeys` là quét để tìm **key dùng nhiều bộ nhớ**, thường dựa vào đo đạc `MEMORY USAGE`. Điều này trả lời câu hỏi khác với `--bigkeys`: một Hash có ít field nhưng mỗi value rất dài có thể dùng RAM hơn Hash có nhiều field ngắn.

| Công cụ | Câu hỏi chính | Hạn chế |
| --- | --- | --- |
| `--bigkeys` | Key nào lớn theo byte String hoặc cardinality các collection? | Không đồng nhất với RAM |
| `--memkeys` | Key nào tiêu thụ nhiều RAM theo cách Redis ước lượng? | Có chi phí quét/ước lượng; phụ thuộc CLI hỗ trợ |
| `MEMORY USAGE key` | Một key cụ thể tốn khoảng bao nhiêu byte? | Với nested aggregate thường dùng sampling |
| `INFO memory` | Tổng RAM/overhead/RSS ở node là bao nhiêu? | Không chỉ trực tiếp hot key nào |

Nếu `--memkeys` không có trên CLI đang dùng, **không suy rằng Redis server không hỗ trợ `MEMORY USAGE`**. Kiểm tra phiên bản CLI/server và dùng phép đo từng key được chọn từ `SCAN` trong một chương trình có giới hạn.

**Không chạy tất cả các phép đo nặng trên mọi key liên tục**. Chọn chu kỳ, thời điểm, phạm vi và budget quan sát phù hợp.

## 6. Hot key là vấn đề tần suất và chi phí, không phải kích thước

Một key String chỉ dài 200 byte có thể nhận 50.000 `GET`/giây. Mỗi GET có thể nhanh, nhưng tổng:

```text
50.000 GET/s
  × lookup/key processing
  × TLS/network/serialization
  × client pooling + callbacks
= áp lực lớn dù String nhỏ.
```

**Hot read key**: được đọc quá nhiều. **Hot write key**: thường xuyên bị ghi, ví dụ `INCR global-counter` hoặc `XADD` tới một Stream duy nhất. **Hot expensive key**: mỗi lần truy cập đã tốn CPU/bytes lớn, dù số lượt thấp hơn.

| Key | Kích thước | Kiểu tải | Vấn đề |
| --- | --- | --- | --- |
| `edu:catalog:popular-course` | 300 B | GET 80k/s | Hot read |
| `edu:metrics:global:views` | Vài byte | INCR 40k/s | Hot write |
| `edu:rank:global` | 1 triệu member | ZRANGE 0 -1 thường xuyên | Big + broad query |
| `edu:archive:2024` | 40 MiB | Đọc 1 lần/tuần | Big nhưng không hot hằng ngày |

**Tìm big key không đồng nghĩa đã tìm hot key.** `--bigkeys` đo quy mô cấu trúc, không đo lịch sử truy cập theo giây.

## 7. LFU và redis-cli --hotkeys

Redis có thuật toán **LFU (Least Frequently Used)** để ước lượng tần suất truy cập. Khi instance đang dùng một chính sách eviction LFU phù hợp, có thể quan sát bộ đếm tần suất xấp xỉ:

```redis
CONFIG GET maxmemory-policy
OBJECT FREQ edu:catalog:popular-course
```

`OBJECT FREQ` **chỉ có ý nghĩa/khả dụng với chính sách LFU**. Nó là **bộ đếm xác suất có decay**, không phải số GET thực tế hay QPS chuẩn xác. Redis tăng tần suất theo thuật toán có tính lấy mẫu và giảm theo thời gian; hai key cùng mức QPS có thể có giá trị FREQ khác nhau.

Ở CLI hỗ trợ chế độ hot-key scan:

```bash
redis-cli --hotkeys
```

**Quan trọng:** `--hotkeys` dựa vào thông tin LFU; khi Redis không dùng chính sách eviction LFU, lệnh có thể báo không áp dụng được. **Không đổi `maxmemory-policy` của production sang `allkeys-lfu` chỉ để điều tra**, vì đó là thay đổi hành vi thu hồi key và có thể ảnh hưởng dữ liệu nghiệp vụ.

### LFU khác LRU khi đo

| Cơ chế | Phản ánh | Công cụ đọc |
| --- | --- | --- |
| LFU | Tần suất truy cập xấp xỉ, có decay | `OBJECT FREQ key`, `--hotkeys` khi hỗ trợ |
| LRU | Thời gian nhàn rỗi kể từ truy cập gần nhất | `OBJECT IDLETIME key` với policy phù hợp |
| App request metrics | Request thực theo key/API/tenant | Đếm ở client/middleware, sampling |
| Redis INFO stats | Tổng request/commands | Không chỉ ra key cụ thể |

Trong chế độ LFU, `OBJECT IDLETIME` có thể không khả dụng theo cùng cách như chế độ LRU. **Không dùng `OBJECT FREQ` như một số liệu độc lập với maxmemory-policy**.

## 8. Không có LFU: tìm hot key bằng quan sát có giới hạn

Nếu đang dùng `noeviction` hoặc chính sách LRU và không muốn đổi, hãy thu thập dấu hiệu từ **tầng ứng dụng và giám sát hiện có**:

1. Đếm request theo **loại API, tenant, course ID hoặc key pattern**, không nhất thiết lưu toàn bộ tên key.
2. Sampling các lệnh GET/HGET/ZRANGE và phân bố thời gian/response bytes.
3. Log có kiểm soát top-N key theo số lần truy cập trong cửa sổ 1 phút.
4. Trên Java, đo thời gian gọi Redis và số byte giải mã ở serializer.
5. Với Redis Cluster, tính slot của key nóng rồi liên hệ với primary đang sở hữu slot.
6. So sánh trước/sau thay đổi traffic, deploy, TTL expiry hoặc cache miss.

### Vì sao không dùng MONITOR mặc định?

`MONITOR` truyền ra luồng lệnh gần thời gian thực và có thể tạo overhead mạng/CPU đáng kể, đặc biệt ở Redis bận. Nó còn có nguy cơ để lộ key names hoặc dữ liệu nhạy cảm. Không bật `MONITOR` liên tục trên production chỉ để tìm hot key. Nếu cần điều tra, phải có phạm vi, giới hạn thời gian và quyền truy cập phù hợp, ưu tiên tracing/sampling ở ứng dụng.

### Tránh cardinality explosion trong hệ thống metric

Nếu bạn gán nhãn Prometheus `redis_key="user:123456"` cho hàng triệu user, chính hệ giám sát có thể quá tải. Ưu tiên nhóm theo **key template**, tenant hoặc hash/anonymized identifier có kiểm soát, rồi dùng sample tập trung khi cần tìm key cụ thể.

## 9. SLOWLOG đo lệnh chậm ở Redis, không phải mọi latency

`SLOWLOG` lưu các lệnh mất nhiều thời gian **thực thi trên server**, theo ngưỡng microsecond đã cấu hình. Chi phí mạng, chờ tại Java, serialization/deserialization và một số hoạt động ngoài thời gian thực thi lệnh **không được phản ánh đầy đủ** trong SLOWLOG.

Các lệnh đọc:

```redis
SLOWLOG LEN
SLOWLOG GET 10
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
```

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `slowlog-log-slower-than` | Ngưỡng microsecond để ghi lệnh vào slowlog; giá trị âm như -1 có thể tắt ghi |
| `slowlog-max-len` | Số entry tối đa giữ trong bộ nhớ |
| `SLOWLOG GET N` | Lấy N bản ghi gần nhất |
| `SLOWLOG LEN` | Số bản ghi đang lưu |

Ví dụ nếu ngưỡng là `10000` microsecond, các lệnh vượt ngưỡng khoảng **10 ms xử lý tại Redis** có thể xuất hiện. Các phần phụ trợ và phiên bản có thể ảnh hưởng diễn giải, nên đối chiếu tài liệu cùng phiên bản.

**Một hot key được GET nhanh hàng trăm nghìn lần/s có thể không xuất hiện trong SLOWLOG.** Ngược lại, `HGETALL` một Hash lớn có thể xuất hiện vì server cần duyệt nhiều field. Cần ghép **SLOWLOG + commandstats + app latency + bytes/response**.

### Không hạ ngưỡng xuống 0 trên production một cách mù quáng

`slowlog-log-slower-than 0` có thể ghi mọi lệnh vào slowlog và gây overhead/khối lượng log không mong muốn. Nếu cần đo chi tiết trong một cửa sổ ngắn, phải có kế hoạch, tác động đã đánh giá và khôi phục cấu hình sau thử nghiệm.

## 10. INFO commandstats, latency monitor và client latency

Một số lệnh giám sát bổ sung:

```redis
INFO stats
INFO commandstats
INFO memory
INFO clients
LATENCY LATEST
LATENCY DOCTOR
```

Các field như `cmdstat_get`, `cmdstat_hgetall` trong `INFO commandstats` thường có số lần gọi, tổng microsecond và chi phí trung bình mỗi lệnh, tùy version. **Lệnh GET trung bình thấp không chứng minh không có một key GET quá nhiều**.

| Nguồn | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| `INFO commandstats` | Loại command nào nhiều và mất CPU xử lý? | Tổng theo command, không theo key |
| `SLOWLOG` | Những lần thực thi lệnh nào vượt ngưỡng? | Không đo toàn bộ network/client wait |
| `LATENCY LATEST` / `DOCTOR` | Redis có ghi nhận các lớp sự kiện độ trễ được theo dõi? | Phụ thuộc cấu hình latency monitor, không chỉ riêng hot key |
| `INFO stats` | Throughput, hits/misses, input/output bytes? | Tổng trên node |
| Metrics Java | API nào chậm, response bytes, pool wait? | Cần instrument nhất quán |
| OS/container | CPU, network, disk, RSS có nghẽn? | Không tự chỉ ra key nào gây ra |

Một số sự kiện latency monitor yêu cầu cấu hình ngưỡng phù hợp, ví dụ `latency-monitor-threshold`. Nếu `LATENCY LATEST` trả rỗng, **không kết luận Redis hoàn toàn không có độ trễ**; tính năng có thể chưa được bật hoặc chưa có sự kiện vượt ngưỡng.

### Phân tích theo tầng

```text
API Java p99 = 150 ms
Redis SLOWLOG = không có lệnh > 5 ms

Cần xem thêm:
  - connection pool wait / thread scheduling
  - TLS/network/round-trip
  - serialization và JSON mapping
  - kích thước response / GC Java
  - pipeline, retries và timeout
```

Không quy mọi độ trễ API thành lỗi thực thi lệnh trên Redis nếu không có bằng chứng.

## 11. Truy vấn quá rộng: command xử lý hoặc trả quá nhiều

**Broad query** là truy vấn có phạm vi không tương xứng nhu cầu, ví dụ API chỉ cần 10 phần tử nhưng fetch toàn bộ 100.000 phần tử rồi cắt ở Java.

| Lệnh có thể quá rộng | Vấn đề | Hướng tốt hơn |
| --- | --- | --- |
| `KEYS *` trên database lớn | Quét toàn keyspace theo cách đồng bộ, làm nghẽn Redis | `SCAN` theo cursor; tốt hơn là index theo nghiệp vụ |
| `HGETALL hugehash` | Trả tất cả field/value | `HGET`/`HMGET` field cần; `HSCAN` khi phải duyệt |
| `SMEMBERS hugeset` | Trả toàn bộ member | `SISMEMBER`/`SMISMEMBER` nếu chỉ kiểm tra; `SSCAN` để duyệt |
| `LRANGE list 0 -1` | Trả cả List | `LRANGE` với khoảng ngắn, cursor nghiệp vụ/thiết kế khác |
| `ZRANGE rank 0 -1 WITHSCORES` | Trả cả leaderboard | `ZRANGE rank 0 49`, phân trang |
| `XRANGE stream - +` | Trả mọi entry | `XRANGE ... COUNT N` và tiếp tục theo ID |
| `XREVRANGE stream + -` | Trả mọi entry ngược thứ tự | `XREVRANGE ... COUNT N` |
| `JSON.GET key $` với JSON rất lớn | Có thể trả toàn bộ document/nhiều match | Projection/path hẹp, chia document nếu hợp lý |

**Không có một câu lệnh “đổi HGETALL sang HSCAN” là đủ cho mọi API.** `HSCAN` hỗ trợ duyệt từ từ, còn nếu request thật sự chỉ cần ba field, cách tốt hơn là `HMGET` ba field. Duyệt hết toàn Hash bằng HSCAN vẫn phải trả toàn bộ dữ liệu qua nhiều lượt.

### Complexity dễ gây ngộ nhận

- `HGETALL` và `SMEMBERS` phải đi qua/tạo kết quả theo số phần tử, tăng chi phí với collection lớn.
- `ZRANGE` tìm điểm bắt đầu có thể liên quan tới `log(N)`, còn trả `M` member phải tốn chi phí theo `M`.
- `XRANGE` có chi phí tìm phạm vi và trả số entry được chọn; thiếu `COUNT` có thể làm reply khổng lồ.
- `KEYS` có thể chặn xử lý các lệnh khác trong lúc duyệt keyspace rộng.

Ngay cả khi từng câu lệnh chỉ mất vài millisecond trên data nhỏ, khi dataset tăng hoặc đồng thời hàng trăm client gọi, độ trễ p99 có thể vọt lên.

## 12. SCAN thay KEYS: an toàn tương đối, không phải miễn phí

`SCAN` cho phép duyệt keyspace **từng phần** bằng cursor:

```redis
SCAN 0 MATCH edu:course:* COUNT 100
```

Redis trả **cursor mới** và một tập key. Gọi tiếp với cursor vừa nhận, lặp cho tới khi cursor trả về **0**:

```text
cursor = 0
do {
    (cursor, keys) = SCAN(cursor, MATCH pattern, COUNT hint)
    process(keys)
} while (cursor != 0)
```

Đây là pseudocode, không phải cú pháp Redis CLI. Các điểm bắt buộc:

1. `COUNT` chỉ là **gợi ý** lượng công việc/phần tử, không đảm bảo mỗi lần trả đúng N key.
2. Một lần `SCAN` có thể trả **0 key nhưng cursor chưa về 0**. Không được coi đó là kết thúc.
3. Trong quá trình duyệt, key có thể **xuất hiện nhiều lần**. Xử lý kết quả cần idempotent/dedup nếu nghiệp vụ yêu cầu.
4. Khi keyspace thay đổi, SCAN **không cung cấp snapshot nhất quán**; kết quả có thể thay đổi.
5. Một lượt duyệt đầy đủ vẫn có chi phí tổng đáng kể, kể cả từng lời gọi đều ngắn.
6. Trên Redis Cluster, phải xét **từng primary** khi muốn quét toàn cluster; một connection tới một node không mặc nhiên quét tất cả shard.

### Vì sao SCAN chỉ là phương án điều tra hoặc batch?

Nếu một API HTTP mỗi request phải quét hàng triệu key bằng `SCAN` để tìm khóa học theo tên, bản chất mô hình dữ liệu đang thiếu **index nghiệp vụ**. Nên thiết kế Set/ZSET/index phù hợp hoặc dùng công cụ Search khi thực sự có nhu cầu truy vấn, thay vì biến SCAN thành query engine trực tuyến.

### Giới hạn tốc độ và quyền

Chạy SCAN trong job có timeout, rate limit, quota và log tiến độ. Tránh chạy nhiều job SCAN toàn database cùng lúc. Với multi-tenant, chỉ xử lý key trong namespace được phép và không log danh sách key chứa dữ liệu nhạy cảm.

## 13. HSCAN, SSCAN, ZSCAN: duyệt collection lớn

Ngoài keyspace `SCAN`, Redis có những lệnh duyệt từng phần:

```redis
HSCAN edu:course:42:progress-by-student 0 COUNT 100
SSCAN edu:course:42:tags 0 COUNT 100
ZSCAN edu:course:42:leaderboard 0 COUNT 100
```

| Lệnh | Duyệt gì? | Lưu ý |
| --- | --- | --- |
| `HSCAN` | Field và value của Hash | Không phải snapshot, có thể lặp field trong điều kiện phù hợp |
| `SSCAN` | Member của Set | Không thay `SISMEMBER` nếu chỉ kiểm tra tồn tại |
| `ZSCAN` | Member và score của ZSET | Không đảm bảo thứ tự score/rank như `ZRANGE` |

Tương tự `SCAN`, cursor kết thúc khi quay về 0. Với collection nhỏ và encoding cụ thể, một lời gọi có thể trả nhiều phần tử hơn `COUNT` gợi ý; **không xem COUNT là giới hạn tuyệt đối của kích thước phản hồi**.

### Phân trang dựa trên rank, score hoặc cursor?

- Nếu UI cần **top 20 học viên**, dùng `ZRANGE`/`ZREVRANGE` với giới hạn.
- Nếu UI cần **duyệt mọi member bất kể thứ tự**, `ZSCAN` có thể phù hợp cho batch.
- Nếu cần phân trang ổn định qua dữ liệu liên tục thay đổi, offset pagination có thể bị **lặp/thiếu entry**; cần hợp đồng snapshot hoặc pagination theo cursor/ID/score với tie-breaker rõ ràng.

Không dùng `ZSCAN` để giả vờ nó trả danh sách xếp hạng đã được sắp theo điểm.

## 14. Phân trang đúng kiểu dữ liệu

### Hash: lấy field cần dùng

Thay vì:

```redis
HGETALL edu:course:42:metadata
```

nếu màn hình chỉ cần tiêu đề và trạng thái:

```redis
HMGET edu:course:42:metadata title status
```

Với Hash lớn cần export, dùng `HSCAN` có giới hạn batch, không gửi toàn bộ vào một DTO Java lớn.

### Sorted Set: top-N và phạm vi hữu hạn

```redis
ZREVRANGE edu:course:42:leaderboard 0 19 WITHSCORES
ZREVRANGE edu:course:42:leaderboard 20 39 WITHSCORES
```

Hai trang trên minh họa theo rank. Redis có giao diện `ZRANGE` hợp nhất nhiều chế độ ở những bản mới; kiểm tra version/sort direction khi thay lệnh. Với bảng xếp hạng thay đổi liên tục, rank của cùng member có thể dịch giữa các request.

### List: dùng phạm vi ngắn

```redis
LRANGE edu:course:42:announcements 0 19
LLEN edu:course:42:announcements
```

Không dùng `LRANGE 0 -1` chỉ để hiển thị 20 thông báo mới. Nếu dữ liệu dài và thường đọc từ giữa, cần đánh giá chi phí truy cập theo offset.

### Stream: COUNT và tiếp tục bằng ID

```redis
XRANGE edu:events:learning - + COUNT 20
```

Lấy ID của entry cuối, rồi tiếp tục từ **ID lớn hơn**. Trong các phiên bản Redis hỗ trợ cú pháp exclusive start, có thể dùng:

```text
XRANGE edu:events:learning (<last-id> + COUNT 20
```

`<last-id>` ở đây là placeholder. Khi thử thực tế, thay bằng ID dạng `1700000000000-0` và token đầu là `(1700000000000-0` (không có dấu cách giữa `(` và ID). Không tự cộng số vào ID nếu chưa xử lý đúng phần millisecond/sequence. Nếu Streams liên tục bị trim, ứng dụng phải xác định cách khôi phục khi entry giữa hai lần đọc đã bị xóa.

### Set: tập hợp có thứ tự hay không?

Set không có rank/sort ổn định. `SSCAN` hỗ trợ duyệt nhưng không cung cấp “trang 2 trong danh sách có thứ tự” theo nghĩa UI. Nếu cần phân trang theo thời gian hoặc độ ưu tiên, phải có **index ZSET/SQL** tương ứng.

## 15. Truy vấn quá rộng trong Redis Search/JSON

Redis Search/Query Engine và RedisJSON có thể mở rộng khả năng truy vấn nhưng cũng tạo rủi ro **trả quá nhiều kết quả** hoặc duyệt phạm vi rộng.

Ví dụ khi dùng Search index:

```text
FT.SEARCH idx:courses "*" LIMIT 0 10000
FT.AGGREGATE idx:learning "*" GROUPBY 0 REDUCE COUNT 0 AS total
```

Tùy index và version, những truy vấn có wildcard/limit lớn, sort/group hoặc load nhiều field có thể tốn CPU/RAM. Một truy vấn aggregation chỉ trả một dòng cũng có thể phải **xử lý nhiều document** phía server.

Các cách giảm phạm vi:

- Đẩy điều kiện lọc/selectivity vào query phù hợp với index, không fetch toàn bộ rồi lọc ở Java.
- Chỉ lấy field cần dùng thay vì load payload lớn.
- Giới hạn `LIMIT`, dùng cursor/pagination khi hợp lý và có giới hạn tổng số item.
- Tránh sort toàn dataset không có index/sự hỗ trợ thích hợp; kiểm tra execution profile nếu phiên bản cung cấp.
- Thiết kế query theo tenant, status, time window để giảm lượng dữ liệu xử lý.

Với RedisJSON, `JSON.GET key $` có thể trả document lớn hoặc nhiều match. Nếu ứng dụng chỉ cần thuộc tính nhỏ, chọn JSONPath hẹp hoặc cân nhắc lưu những field truy cập nóng dưới cấu trúc phù hợp. **Redis module không có nghĩa truy vấn rộng tự trở nên rẻ**.

## 16. Redis Cluster: phải đo từng primary và phân biệt hot slot

Redis Cluster phân 16.384 hash slot trên nhiều primary. Một slot được một primary sở hữu tại một thời điểm; nếu cả hệ thống ghi vào một key, **thêm primary không chia được một key ấy**.

```mermaid
flowchart TD
    J["Java Cluster client"] --> A["Primary A: slot 0..5460"]
    J --> B["Primary B: slot 5461..10922"]
    J --> C["Primary C: slot 10923..16383"]
    H["Hot key {course42}:views"] --> B
    B --> D["CPU/traffic B tăng"]
    A --> E["A còn dư tài nguyên"]
    C --> F["C còn dư tài nguyên"]
```

Hình chỉ minh họa; **không khẳng định key `{course42}` thật sự hash vào primary B**. Dùng `CLUSTER KEYSLOT` và topology hiện tại để xác định:

```redis
CLUSTER KEYSLOT edu:course:{course42}:views
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
```

### Hot key, hot slot, hot node khác nhau

| Loại | Đặc điểm | Cách xử lý thường phù hợp |
| --- | --- | --- |
| Hot key | Một key có QPS/cost vượt trội | Cache, redesign, stripe khi semantics cho phép |
| Hot slot | Nhiều key cùng hash tag hoặc một key lớn, dồn vào một slot | Đổi phạm vi tag, chia entity, hạn chế co-location |
| Hot primary | Nhiều slot độc lập cộng lại khiến node quá tải | Rebalance/reshard slot sang node còn headroom |

**Đừng chỉ chạy `--bigkeys` một lần trên một node entry rồi kết luận toàn Cluster không có big key.** Phải khảo sát các primary liên quan, theo node/shard, và tránh công cụ không cluster-aware quét nhầm chỉ một database ở một node.

### Hash tag có thể tạo hot slot

```text
edu:{tenant-huge}:course:1
edu:{tenant-huge}:course:2
edu:{tenant-huge}:course:3
...
```

Toàn bộ những key cùng tag `{tenant-huge}` có **cùng hash slot**. Nếu tenant quá lớn, cả RAM và QPS tập trung vào một primary. Đổi tag theo course/order khi atomicity cho phép; không tự di chuyển tên key mà thiếu kế hoạch migration và kiểm tra dữ liệu.

## 17. Khắc phục big key: giảm kích thước, chia cấu trúc, kiểm soát vòng đời

Một số hướng khắc phục tùy kiểu:

| Kiểu big key | Hướng thiết kế | Đánh đổi |
| --- | --- | --- |
| String JSON 15 MiB | Tách phần truy cập thường xuyên; projection hoặc cache output thích hợp | Nhiều key và consistency khi cập nhật |
| Hash chứa toàn bộ progress của hàng triệu học viên | Chia theo course/cohort/user hoặc bucket; chỉ đọc field cần | Thiết kế index/transaction mới |
| Set khổng lồ | Phân theo nhóm có ý nghĩa và cơ chế membership riêng | Cross-set query phức tạp hơn |
| Sorted Set toàn hệ thống | Chia theo thời gian/tenant/cohort hoặc materialized top-N | Global rank/top-k khó hơn |
| List quá dài | Giới hạn retention, thiết kế queue phù hợp | Không xóa dữ liệu chưa xử lý |
| Stream tăng không giới hạn | Xác định retention, `XTRIM` có điều kiện, bảo vệ consumer groups | Nguy cơ xóa event mà consumer còn cần |

### Với TTL và retention

Key không có TTL không nhất thiết sai, nhưng một cache được thiết kế để hết hạn mà `TTL` trả `-1` là dấu hiệu cần điều tra. `-2` nghĩa là key không tồn tại. Đặt TTL phải khớp hợp đồng nghiệp vụ; **không đặt TTL tùy tiện vào data source-of-truth** chỉ để giảm RAM.

### Xóa big key

`DEL bigkey` có thể tạo chi phí giải phóng bộ nhớ đáng kể. `UNLINK bigkey` thường cho phép tách key khỏi keyspace nhanh hơn và giải phóng bộ nhớ theo đường nền, nhưng RAM có thể không giảm lập tức:

```redis
UNLINK lab:perf:big:hash
```

**Chỉ xóa key lab hoặc key production đã có phê duyệt.** `UNLINK` không chữa nguyên nhân dữ liệu tiếp tục được tạo vô hạn và không phải biện pháp khôi phục khi Redis giữ dữ liệu quan trọng.

### Giải pháp nào không thích hợp?

Thêm primary Cluster rồi giữ nguyên một Hash/Stream lớn **không chia bản thân key đó**. Cần phân mảnh bên trong mô hình dữ liệu hoặc thay đổi cách truy cập nếu chính key là nút thắt.

## 18. Khắc phục hot read và hot write key

### Hot read key

Giải pháp ưu tiên:

1. Cache L1 trong Java với max-size, TTL và invalidation phù hợp.
2. Cân nhắc server-assisted client-side caching `CLIENT TRACKING` nếu driver và topology hỗ trợ.
3. HTTP cache/CDN cho catalog công khai có phiên bản.
4. Single-flight để 100 request cùng key chỉ cần một lần fetch khi cache miss.
5. Replica reads nếu **nghiệp vụ cho phép stale** và đã kiểm tra replication lag.
6. Tối ưu payload/field thay vì trả object lớn cho request nhỏ.

**Rủi ro:** Redis thay đổi mà Java không nhận invalidation do disconnect có thể làm L1 stale; reconnect phải vô hiệu hóa cache/phiên bản tracking cũ trước khi tiếp tục tin dữ liệu.

### Hot write key

Một counter toàn hệ thống nhận 100.000 `INCR`/s vẫn là **một key trên một primary**. Nếu nghiệp vụ cho phép tổng hợp không nguyên tử xuyên bucket, cân nhắc:

```text
edu:views:counter:bucket:00
edu:views:counter:bucket:01
...
edu:views:counter:bucket:15
```

Chọn bucket một cách phân tán và tổng hợp khi đọc. **Không đặt cùng hash tag cho mọi bucket** nếu mục tiêu là phân phối tải giữa primary Cluster.

**Không áp dụng stripe mù quáng** cho số dư, stock/seats còn đúng 1, rate-limit tuyệt đối hoặc trạng thái cần tính nguyên tử tuyến tính. Nếu nhiều bucket độc lập chấp nhận thao tác, chúng có thể cùng vượt một giới hạn. Muốn giữ contract cần coordinator hoặc mô hình khác.

### Cache và rate-limit không thể thay mọi giải pháp

Nếu hot key là do một producer gửi duplicate event vô hạn, thêm cache không giảm write load. Phải xem **nguồn sự kiện, idempotency, retry storm và giới hạn input**.

## 19. Java: tránh fetch toàn collection và đo đúng thứ cần

Ví dụ Jedis đọc **những field cần thiết**:

```java
import java.util.List;
import redis.clients.jedis.Jedis;

public class CourseMetadataReader {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // Trả hai field thay vì HGETALL toàn bộ Hash.
            List<String> fields = jedis.hmget(
                "lab:perf:course:42:meta", "title", "status");
            System.out.println(fields);
        }
    }
}
```

Cú pháp API, return type, pool/TLS/ACL tùy phiên bản Jedis. Đây là ví dụ tập trung vào hành vi truy cập, không phải project hoàn chỉnh.

### Duyệt Hash theo cursor: pseudocode

```java
// Pseudocode kiến trúc, không phải API biên dịch nguyên xi.
String cursor = "0";
do {
    ScanPage page = redis.hscan(
        "lab:perf:big:hash", cursor, countHint(100));
    for (Entry e : page.entries()) {
        processIdempotently(e.field(), e.value());
    }
    cursor = page.nextCursor();
    applyRateLimitIfNeeded();
} while (!cursor.equals("0"));
```

Lưu ý **SCAN có thể trả trùng**, dữ liệu có thể thay đổi trong lúc duyệt, và một số page có thể rỗng dù cursor chưa về 0. Nếu cần export nhất quán, phải chọn phương án snapshot/khóa phiên bản ở tầng dữ liệu phù hợp.

### Phân biệt đo tại Java với tại Redis

Một dashboard endpoint Java nên có:

- Thời gian chờ connection pool.
- Redis round-trip latency và số lần retry.
- Command/key template, số field/member request muốn lấy.
- Reply bytes và thời gian deserialize.
- L1 cache hit/miss, Redis key misses.
- p50/p95/p99 theo endpoint; peak concurrency.
- Retry side effect không rõ kết quả cho `INCR`/`XADD`.

Không đưa giá trị key nhạy cảm vào tracing công khai; với high cardinality, dùng sample và key pattern thay vì label từng user.

## 20. Quy trình chẩn đoán production có kiểm soát

Trước khi can thiệp data model, thu thập bằng chứng theo trình tự:

```mermaid
flowchart TD
    A["P99/CPU/memory bất thường"] --> B["Xác định node, thời điểm, workload"]
    B --> C["INFO commandstats / stats / memory"]
    C --> D["SLOWLOG, LATENCY, OS/client metrics"]
    D --> E{"Giả thuyết"}
    E -->|"Big"| F["SCAN sample / bigkeys / MEMORY USAGE"]
    E -->|"Hot"| G["Client tracing / LFU nếu đã bật"]
    E -->|"Broad"| H["Kiểm tra payload, COUNT, query plan"]
    F --> I["Thay đổi nhỏ, benchmark"]
    G --> I
    H --> I
    I --> J["Đối chiếu p99, CPU, bytes, correctness"]
```

**Thứ tự khuyến nghị:**

1. **Khoanh vùng:** thời gian, phiên bản Redis, primary/shard, API nào chậm, thay đổi deploy nào trùng thời điểm.
2. **Xem tài nguyên:** CPU, RSS, network, disk/fork/AOF, output buffers; tránh kết luận key gây lỗi khi nguyên nhân là disk hoặc network.
3. **Xem command mix:** `INFO commandstats`, `SLOWLOG` và latency monitor.
4. **Xem key mẫu:** `TYPE`, `MEMORY USAGE`, cardinality. Nếu cần khảo sát nhiều key thì `--bigkeys`/`--memkeys` có budget quét.
5. **Xác minh hot access:** tracing có sampling hoặc LFU hiện có; không đổi eviction policy production.
6. **Đối chiếu query:** có `KEYS`, `HGETALL`, `SMEMBERS`, `XRANGE` hoặc `ZRANGE` không giới hạn?
7. **Đưa giả thuyết thành một thay đổi:** ví dụ thay `HGETALL` thành `HMGET`.
8. **Nghiệm thu:** giảm p95/p99, CPU/bytes, không làm mất dữ liệu, không tăng lỗi/timeouts hoặc stale ngoài SLO.

### Không thực hiện các “mẹo chẩn đoán” phá tải

- Không gọi `KEYS *` trên production lớn chỉ để tìm big key.
- Không chạy `MONITOR` hàng giờ trên primary bận.
- Không dùng `MEMORY USAGE ... SAMPLES 0` trên hàng triệu collection lớn liên tiếp.
- Không thay maxmemory-policy sang LFU chỉ để chạy `--hotkeys`.
- Không chạy benchmark không giới hạn concurrency trên node đang có traffic.
- Không xóa/trim dữ liệu quan trọng khi chưa có retention/backup/đối soát.

## 21. Lab Docker: tạo big key, hot key và truy vấn quá rộng

Lab sử dụng Redis **7.4** trong **một container riêng**, không publish cổng ra host, có `maxmemory` thấp hơn giới hạn container để giảm nguy cơ ảnh hưởng máy. Các lệnh chỉ là hướng dẫn để người học **tự chạy** trong môi trường Docker có đủ RAM; nội dung không khẳng định đã thực thi Redis khi biên soạn.

### Bước A — Tạo Redis chỉ dành cho lab

```bash
docker pull redis:7.4
docker run --name redis-perf-lab --rm -d --memory 384m \
  redis:7.4 redis-server \
  --maxmemory 128mb --maxmemory-policy allkeys-lfu \
  --appendonly no --save ""

docker exec redis-perf-lab redis-cli PING
docker exec redis-perf-lab redis-cli CONFIG GET maxmemory-policy
```

`allkeys-lfu` **chỉ cho lab** để minh họa `OBJECT FREQ`/`--hotkeys`. `--appendonly no --save ""` tắt persistence **chỉ trong lab**, không được mang nguyên sang môi trường dữ liệu quan trọng. Container dùng `--rm`, không gắn volume và **không publish Redis port**.

### Bước B — Tạo key nhỏ, String 1 MiB và Hash 1.000 field

```bash
docker exec redis-perf-lab redis-cli SET lab:perf:hot:catalog "Redis course"
docker exec redis-perf-lab redis-cli SET lab:perf:course:42:meta "small"
docker exec redis-perf-lab redis-cli EVAL \
  "return redis.call('SET', KEYS[1], string.rep('x', 1024*1024))" \
  1 lab:perf:big:string

docker exec redis-perf-lab redis-cli EVAL \
  "for i=1,1000 do redis.call('HSET',KEYS[1],'f'..i,string.rep('v',256)) end return redis.call('HLEN',KEYS[1])" \
  1 lab:perf:big:hash
```

Các vòng lặp có **giới hạn rõ ràng**: String đúng 1 MiB payload, Hash có 1.000 field và value 256 ký tự; không tạo data vô hạn. Một `EVAL` chạy đồng bộ trên Redis có thể block các command khác trong lúc script thực thi; **không copy cách tạo data hàng loạt này sang production**.

Đo:

```bash
docker exec redis-perf-lab redis-cli STRLEN lab:perf:big:string
docker exec redis-perf-lab redis-cli HLEN lab:perf:big:hash
docker exec redis-perf-lab redis-cli MEMORY USAGE lab:perf:big:string
docker exec redis-perf-lab redis-cli MEMORY USAGE lab:perf:big:hash
docker exec redis-perf-lab redis-cli INFO memory
```

`STRLEN` dự kiến trả **1.048.576 byte**, `HLEN` trả **1.000** nếu mọi lệnh thành công. `MEMORY USAGE` không cần bằng kích thước payload tuyệt đối do overhead và cách ước lượng.

### Bước C — Tìm big key và mem key

```bash
docker exec redis-perf-lab redis-cli --bigkeys
docker exec redis-perf-lab redis-cli --memkeys
```

So sánh:

- `--bigkeys` có thể nêu String dài nhất và Hash có nhiều field nhất.
- `--memkeys` hướng tới RAM ước lượng.
- Trên dataset nhỏ và không tải, đây chủ yếu là kiểm tra công cụ, **không** minh họa độ trễ production.

Nếu một chế độ CLI không có trên phiên bản thực tế, đọc `redis-cli --help` và dùng `TYPE`/`MEMORY USAGE`/`SCAN` trên những key lab.

### Bước D — Tạo hot read key có giới hạn

Trong lab đang dùng `allkeys-lfu`:

```bash
docker exec redis-perf-lab redis-cli OBJECT FREQ lab:perf:hot:catalog
docker exec redis-perf-lab redis-cli EVAL \
  "for i=1,3000 do redis.call('GET',KEYS[1]) end return 3000" \
  1 lab:perf:hot:catalog
docker exec redis-perf-lab redis-cli OBJECT FREQ lab:perf:hot:catalog
docker exec redis-perf-lab redis-cli --hotkeys
```

Vòng lặp 3.000 lần là **workload minh họa ngắn trong một Lua script**, không phải benchmark QPS, và không đại diện đồng thời nhiều Java client. `OBJECT FREQ` tăng theo thuật toán LFU xác suất và có decay; **không kỳ vọng nó tăng đúng 3.000**. `--hotkeys` có thể báo top key dựa theo thông tin LFU đang có.

### Bước E — Quan sát truy vấn rộng và lựa chọn hẹp

Để minh họa **chỉ với Hash 1.000 field trên lab**, so sánh:

```bash
docker exec redis-perf-lab redis-cli HLEN lab:perf:big:hash
docker exec redis-perf-lab redis-cli HGET lab:perf:big:hash f1
docker exec redis-perf-lab redis-cli HMGET lab:perf:big:hash f1 f2 f3
docker exec redis-perf-lab redis-cli HSCAN lab:perf:big:hash 0 COUNT 20
```

Không in `HGETALL` 1.000 field ra terminal nếu không cần; nếu muốn kiểm chứng chính xác lượng trả về, chỉ chạy một lần trên lab, và chuyển output vào công cụ đếm cục bộ thay vì flooding console. **Trong API thực**, cách đúng là yêu cầu ba field cần thiết, không fetch hết để cắt ở Java.

### Bước F — Quan sát commandstats, slowlog và latency

```bash
docker exec redis-perf-lab redis-cli INFO commandstats
docker exec redis-perf-lab redis-cli SLOWLOG GET 10
docker exec redis-perf-lab redis-cli LATENCY LATEST
docker exec redis-perf-lab redis-cli INFO stats
docker stats --no-stream redis-perf-lab
```

`INFO commandstats` phản ánh workload tổng theo command, không trả tên hot key. `SLOWLOG` có thể rỗng nếu những lệnh trên chưa vượt ngưỡng, còn `LATENCY LATEST` có thể rỗng vì monitor chưa bật/không có event; đó không phải lỗi bài lab.

### Bước G — Scan, kiểm tra cursor và dọn chính xác key lab

```bash
docker exec redis-perf-lab redis-cli SCAN 0 MATCH 'lab:perf:*' COUNT 10
docker exec redis-perf-lab redis-cli --scan --pattern 'lab:perf:*'
docker exec redis-perf-lab redis-cli UNLINK \
  lab:perf:hot:catalog \
  lab:perf:course:42:meta \
  lab:perf:big:string \
  lab:perf:big:hash
docker stop redis-perf-lab
```

`SCAN` có thể trả cursor khác 0, cần lặp nếu muốn duyệt hết; `redis-cli --scan` tự hỗ trợ duyệt theo chế độ CLI. **Không chạy `FLUSHALL`/`FLUSHDB`** trên Redis dùng chung. Chỉ dừng container mang tên `redis-perf-lab` do chính bạn tạo và xác minh nguồn sở hữu.

## 22. Case study: ba sự cố có triệu chứng giống nhau

### Tình huống A — “Redis có big key nên chắc là nguyên nhân p99”

Một String archive 20 MiB được đọc một lần mỗi ngày. Trong lúc p99 tăng, `INFO commandstats` cho thấy chủ yếu `GET` và traffic tập trung ở một String 200 byte có 50.000 hits/giây.

**Phân tích:** archive là big key cần quản lý retention/RAM, nhưng **hot key nhỏ** mới là ứng viên gây tải liên tục. Đừng xóa dữ liệu archive vô cớ để chữa p99; giảm GET bằng cache và đo lại network/CPU.

### Tình huống B — “GET nhanh nhưng Java mất 400 ms”

Redis SLOWLOG không có lệnh chậm. Java gọi `HGETALL` cho một Hash chứa 150.000 field, tạo Map lớn, GC và JSON serialization tốn thời gian.

**Phân tích:** thời gian phía Redis có thể chưa vượt SLOWLOG threshold, nhưng response bytes, truyền mạng và Java deserialization làm chậm end-to-end. Chuyển sang `HMGET` các field cần thiết hoặc thiết kế pagination; đo Java heap, GC, network và p99 trước/sau.

### Tình huống C — “Cluster đủ 16.384 slot, sao chỉ một primary nóng?”

Mọi key sự kiện của tenant lớn dùng tag `{tenant42}`. Cả triệu key rơi vào **một slot** trên một primary; hai primary còn lại rảnh.

**Phân tích:** slot coverage khỏe không đồng nghĩa workload phân đều. Cần xem hash tag và ranh giới atomicity; rekey theo course/partition nếu cho phép. Chuyển một slot sang primary khác **không chia tải của chính slot đó**.

### Tình huống D — “Hạ SLOWLOG threshold xuống 0 rồi biết hết”

Đội vận hành thấy Redis chậm và bật logging mọi lệnh trên production bận. Slowlog đầy liên tục nhưng ứng dụng không giảm latency.

**Phân tích:** log mọi lệnh tạo thêm overhead, đồng thời không tự cho biết key nào dùng nhiều bandwidth hoặc Java pool wait. Dùng scope/threshold có kiểm soát, instrument client và đo payload.

### Tình huống E — “SCAN đã an toàn, nên gọi mỗi request”

API tìm khóa học gọi `SCAN MATCH edu:course:*` qua nhiều vòng rồi lọc trong Java; khi số key lên vài triệu, p99 tăng.

**Phân tích:** SCAN phân tán chi phí quét qua nhiều lời gọi, **không biến tìm kiếm toàn dataset thành O(1)**. Cần index theo tenant/status/title hoặc công cụ tìm kiếm phù hợp; cache kết quả và giới hạn truy vấn.

## 23. Troubleshooting: từ triệu chứng tới kiểm chứng

| Triệu chứng | Khả năng cần điều tra | Đo/khắc phục |
| --- | --- | --- |
| Memory tăng nhưng QPS bình thường | Big String/Hash/Stream không trim | `MEMORY USAGE`, `XLEN`, retention |
| `--bigkeys` chỉ ra Hash lớn nhất | Nhiều field, chưa chắc dùng RAM nhiều nhất | `HLEN` + `MEMORY USAGE` |
| CPU cao nhưng SLOWLOG rỗng | Nhiều lệnh nhỏ nhanh hoặc network/output overhead | `INFO commandstats`, QPS, bytes/s |
| p99 Java cao, Redis execution thấp | Pool wait, TLS, reply lớn, GC | Client tracing, reply size, heap |
| `OBJECT FREQ` không chạy | Chưa dùng LFU policy | Không đổi policy production; dùng sampling phía client |
| `--hotkeys` thiếu kết quả | CLI/policy không hỗ trợ, thống kê LFU chưa đủ | Kiểm tra policy, CLI version, dùng tracing |
| `SCAN` trả tập rỗng rồi cursor khác 0 | Hint và hash table scanning bình thường | Tiếp tục tới cursor 0 |
| Export SCAN có phần tử lặp | Không có snapshot/guarantee duy nhất | Dedup/idempotency ở job |
| Redis Cluster bigkeys scan “không thấy” key | Quét nhầm một node | Quét từng primary và gắn node/slot |
| `HGETALL` làm API OOM Java | DTO lớn, object allocation/GC | Projection, giới hạn, streaming/batch |
| `XRANGE - +` gây timeout | Trả quá nhiều Stream entry | `COUNT` và cursor ID |
| `ZSCAN` dùng cho leaderboard nhưng thứ tự sai | ZSCAN không sort theo score | `ZRANGE` hữu hạn theo rank/score |
| Một primary quá tải dù slot đều | Hot slot/key, tag quá rộng | Heatmap theo key/slot, cache/repartition |
| Eviction tăng, database phía sau chậm | Cache miss stampede | TTL jitter, single-flight, đủ RAM |
| `UNLINK` xong RSS chưa giảm | Lazy free/allocator fragmentation | Theo dõi `INFO memory`, OS/cgroup |

**Không kết luận “do big key” chỉ từ một công cụ.** Luôn ghép kiểu dữ liệu, memory bytes, command mix, tần suất truy cập, kích thước phản hồi và trạng thái CPU/network.

## 24. Checklist triển khai và kiểm thử hiệu năng

1. Thiết lập SLO **p50/p95/p99**, throughput, cache hit/miss, mức CPU/RAM/network có thể chấp nhận.
2. Định nghĩa ngưỡng big key **theo kiểu dữ liệu và workload**, không một con số áp cho tất cả.
3. Trên một key, dùng `TYPE`, `MEMORY USAGE` và `STRLEN`/`HLEN`/`SCARD`/`ZCARD`/`LLEN`/`XLEN` phù hợp.
4. Dùng `--bigkeys`/`--memkeys` với lịch quét có ngân sách, không dùng `KEYS *`.
5. Tìm hot key bằng sampling ở Java hoặc LFU nếu policy đã được chọn vì mục tiêu vận hành, không đổi eviction policy production chỉ để đo.
6. Đọc `INFO commandstats`, `SLOWLOG`, `INFO stats`, latency và client metrics theo thời gian.
7. Không dùng `HGETALL`/`SMEMBERS`/`LRANGE 0 -1`/`XRANGE - +`/`ZRANGE 0 -1` nếu API chỉ cần một phần.
8. Phân biệt **SCAN cursor** với pagination ổn định: SCAN không là snapshot và có thể trùng.
9. Với Sorted Set dùng top-N có giới hạn; với Stream dùng `COUNT` và next ID; với Hash lấy field cần.
10. Đo **reply bytes và Java deserialize**, không chỉ thời gian thực thi ở Redis.
11. Trên Cluster, kiểm tra từng primary, hash slot, hash tag và hot slot trước khi rebalancing.
12. Cân nhắc L1 cache, replica reads theo consistency, TTL và single-flight cho hot read.
13. Chỉ stripe hot write key nếu hợp đồng nghiệp vụ cho phép tổng hợp nhiều bucket.
14. Không đổi data model, xóa big key, thay eviction hoặc tăng tải production mà không có backup, phạm vi và điều kiện dừng.
15. Benchmark trước/sau trên workload sát thực, đo correctness, errors và tail latency.

## 25. Câu hỏi tự kiểm tra

1. Big key, hot key và truy vấn quá rộng khác nhau như thế nào? Một key có thể thuộc cả ba trường hợp không?
2. Vì sao `GET` một String 10 MiB có thể làm API Java chậm dù tra cứu key ở Redis nhanh?
3. Lệnh nào cho biết một Hash có bao nhiêu field mà không trả toàn bộ field/value?
4. `MEMORY USAGE` đo điều gì? Vì sao giá trị này khác độ dài payload của String?
5. `--bigkeys` và `--memkeys` trả lời những câu hỏi khác nhau thế nào?
6. Vì sao không nên xem “Hash có field nhiều nhất” đương nhiên là “Hash tốn RAM nhất”?
7. `redis-cli --hotkeys` phụ thuộc chính sách nào? Vì sao không nên đổi policy production chỉ để chạy nó?
8. `OBJECT FREQ` có phải số GET trong phút vừa qua không?
9. SLOWLOG đo phần nào của latency? Vì sao hot GET có thể không xuất hiện?
10. Khi API mất 150 ms nhưng Redis SLOWLOG trống, cần kiểm tra những thành phần Java/network nào?
11. `KEYS *` và `SCAN` khác nhau như thế nào về tác động lên keyspace lớn?
12. Tại sao `COUNT 100` không đảm bảo SCAN luôn trả đúng 100 key?
13. Vì sao batch job dùng SCAN phải xử lý trường hợp trùng key hoặc key biến động?
14. Với API chỉ hiển thị ba field, tại sao `HMGET` tốt hơn `HSCAN` toàn Hash?
15. `ZSCAN` có cho danh sách thành viên theo thứ tự score để làm trang leaderboard không?
16. Với Stream, dùng `XRANGE` thế nào để tránh trả toàn bộ entry?
17. Redis Cluster có bao nhiêu slot? Vì sao một hot key không được chia giữa nhiều primary?
18. Hash tag quá rộng gây hot slot như thế nào?
19. Vì sao cache L1 cho hot read cần cơ chế invalidation/reconnect?
20. Khi stripe counter thành nhiều key, vì sao tổng không là snapshot nguyên tử?
21. Có thể dùng `UNLINK` cho big key trong trường hợp nào, và vì sao RAM không giảm ngay?
22. Khi client bật MONITOR hoặc slowlog threshold 0 trên production bận, có những rủi ro gì?
23. Trường hợp dữ liệu được quét bằng SCAN mỗi request, vì sao nên thiết kế index nghiệp vụ?
24. Hãy đề xuất một dashboard đủ phân biệt big key, hot key, broad query và Redis memory pressure.
25. Khi một thay đổi làm throughput tăng nhưng p99, lỗi và dữ liệu stale cũng tăng, đã có thể kết luận tối ưu thành công chưa?

**Ghi nhớ:** **Big key** đo quy mô theo byte, cardinality và chi phí quản lý; **hot key** đo mức độ tập trung truy cập/CPU; **truy vấn quá rộng** là cách lấy nhiều dữ liệu hơn nhu cầu. `redis-cli --bigkeys`, `--memkeys`, `MEMORY USAGE` và các lệnh đo cardinality hỗ trợ tìm key lớn; `--hotkeys`/`OBJECT FREQ` phụ thuộc LFU và chỉ là ước lượng; `SLOWLOG` và `INFO commandstats` giúp nhìn command cost, không tự định danh mọi hot key. Tránh `KEYS *` trên dataset lớn, dùng `SCAN` có kiểm soát cho duyệt batch và **projection/COUNT/top-N** cho API trực tuyến. Trên Redis Cluster, kiểm tra từng primary và hash tag. Giải pháp tốt là **đo nguyên nhân → thay đổi nhỏ → xác minh p99, RAM, network và correctness**, không tối ưu theo một metric duy nhất.

### Tài liệu tham khảo chính thức

- [Redis latency optimization — điều tra các nguồn độ trễ](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).
- [Redis CLI — bigkeys, memkeys và hotkeys](https://redis.io/docs/latest/develop/tools/cli/).
- [MEMORY USAGE — đo bộ nhớ key](https://redis.io/docs/latest/commands/memory-usage/).
- [SCAN — cursor, COUNT, MATCH và bảo đảm kết quả](https://redis.io/docs/latest/commands/scan/).
- [SLOWLOG — theo dõi thời gian xử lý command](https://redis.io/docs/latest/commands/slowlog/).
- [INFO — commandstats, stats, memory](https://redis.io/docs/latest/commands/info/).
- [OBJECT FREQ — tần suất truy cập xấp xỉ LFU](https://redis.io/docs/latest/commands/object-freq/).
- [Redis Cluster specification — hash slots và hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
