# Chọn lệnh theo độ phức tạp và kích thước dữ liệu

Redis nổi tiếng về tốc độ vì phần lớn dữ liệu được xử lý trong bộ nhớ và nhiều thao tác có độ phức tạp thấp. Tuy nhiên, một lệnh Redis có thể chạy rất chậm nếu **kích thước dữ liệu đầu vào hoặc đầu ra tăng quá lớn**, kể cả khi tên lệnh trông quen thuộc như `GET`, `HGETALL`, `SMEMBERS`, `LRANGE` hay `ZRANGE`. Không ít sự cố latency xuất phát từ việc chọn lệnh đúng chức năng nhưng **sai quy mô dữ liệu**: tải toàn bộ một Hash chỉ để đọc một field, trả hàng triệu Set members cho một API, hoặc chạy `KEYS *` trên một keyspace lớn.

Trong hệ thống backend Java, tối ưu Redis đòi hỏi đồng thời trả lời ba câu hỏi: **(1) lệnh phải xử lý bao nhiêu phần tử, (2) bao nhiêu byte phải truyền/giải mã, (3) thao tác đó có chiếm thời gian xử lý chung của Redis hay không?** Bài học thuộc chương **Hiệu năng** của mô-đun Redis, kết nối các kiến thức Redis String, Hash, List, Set, Sorted Set, Streams, TTL, clustering, Java client và đo latency thực tế.

**Thông điệp cốt lõi:** chọn lệnh dựa trên độ phức tạp *và* quy mô dữ liệu thực; giới hạn số phần tử/byte trên mỗi lượt; dùng phân trang, cursor và cấu trúc dữ liệu phù hợp; cuối cùng đo bằng dữ liệu và workload đại diện thay vì chỉ tin vào Big-O.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc ký hiệu `O(1)`, `O(log N)`, `O(N)`, `O(N+M)` và phân biệt worst-case, amortized, trung bình.
2. Xác định đúng **N là gì** trong mỗi tài liệu lệnh: số key, field, phần tử, byte hay số đối tượng phải duyệt.
3. Phân tích cùng một lệnh ở ba lớp: Redis CPU, network payload và deserialization/client memory.
4. Chọn `HGET`/`HMGET` thay `HGETALL` khi chỉ cần vài field trong Hash lớn.
5. Dùng `SSCAN`, `HSCAN`, `ZSCAN`, `SCAN` có giới hạn thay thao tác xuất toàn bộ dữ liệu ở luồng online.
6. Thiết kế `LRANGE`, `ZRANGE`, `XRANGE`, `XREAD` với giới hạn lượng kết quả và tránh offset sâu không cần thiết.
7. Nhận diện hot key, big key, thao tác tập hợp nhiều phần tử, xóa key lớn và script chạy vòng lặp dài.
8. Hiểu pipelining giảm **network round-trip** nhưng không tự giảm độ phức tạp server.
9. Hiểu `MULTI/EXEC`, Lua/Redis Functions không biến lệnh tốn thời gian thành không gây block.
10. Phân biệt slow command execution với total request latency khi dùng `SLOWLOG`, `INFO commandstats` và latency monitoring.
11. Viết Java/Jedis API chỉ lấy thông tin cần thiết, có giới hạn page size và kiểm soát memory.
12. Tổ chức phép đo benchmark, xác định nguyên nhân và đưa ra quyết định về tính đúng đắn trước khi tối ưu.

## 2. Big-O trong Redis: xác định đúng biến

Big-O mô tả chi phí tăng thế nào khi kích thước đầu vào tăng, **không** nói một lệnh sẽ chạy chính xác bao nhiêu microsecond trong mọi hệ thống.

| Ký hiệu | Ví dụ trực quan | Chi phí khi dữ liệu tăng |
| --- | --- | --- |
| `O(1)` | Tra một field Hash bằng `HGET` | Trung bình không tăng theo số field |
| `O(log N)` | Tìm thứ hạng trong Sorted Set | Tăng chậm khi N tăng |
| `O(M)` | Trả M phần tử | Phụ thuộc số phần tử thực sự xử lý/trả |
| `O(N)` | `HGETALL` trên Hash N field | Tăng theo toàn bộ collection |
| `O(N+M)` | Vừa tìm vị trí vừa trả M giá trị | Phụ thuộc cả vị trí và số kết quả |
| `O(N×M)` | Một số phép giao nhiều Set | Có thể rất tốn khi cả hai biến lớn |

### 2.1. N không phải lúc nào cũng là tổng key trong Redis

Cùng chữ `N` nhưng:

- Với `KEYS`: N thường là số key trong database đang quét.
- Với `HGETALL user:42`: N là số field trong **Hash đó**, không phải số Hash trên server.
- Với `SMEMBERS tags:popular`: N là số member của **Set đó**.
- Với `GET huge:json`: tài liệu có thể mô tả lookup là `O(1)`, nhưng bytes truyền về còn phụ thuộc **độ dài chuỗi**.
- Với `MGET k1 ... kN`: N là số key được yêu cầu, bên cạnh kích thước tất cả values trả về.
- Với `ZRANGE`: N là số phần tử Sorted Set, M là số kết quả yêu cầu.

Do đó, không đọc ký hiệu `O(N)` mà bỏ qua phần định nghĩa N trong tài liệu từng command.

### 2.2. Quy mô số minh họa

Giả sử một operation làm việc tỷ lệ thuận số phần tử:

| Kích thước collection | Khối lượng công việc tương đối |
| ---: | ---: |
| 100 | 1× mốc so sánh |
| 10.000 | 100× mốc |
| 1.000.000 | 10.000× mốc |

Đây là **tỷ lệ theo mô hình tuyến tính**, không phải benchmark Redis; CPU cache, kiểu encoding, network, allocator và độ lớn phần tử có thể khiến thời gian thực tế khác xa.

Với thuật toán `O(log₂ N)`:

```text
log2(1,024) ≈ 10
log2(1,048,576) ≈ 20
```

N tăng khoảng 1.024 lần nhưng phần log chỉ tăng gấp đôi. Dù vậy, nếu yêu cầu trả về M=500.000 member, phần **O(M)** của việc tạo/đẩy output vẫn rất đáng kể.

### 2.3. Worst-case, average-case và amortized

Redis command docs có thể dùng `O(1)` để mô tả chi phí trung bình của dictionary/hash lookup, trong khi:

- Hash table có trường hợp xấu do collision/rehashing.
- Dynamic memory allocation đôi khi tạo spike.
- Redis encoding compact có thể có đặc tính khác trên collection rất nhỏ.
- Một thao tác ghi có thể kích hoạt rehash, expire hoặc fragmentation cleanup.
- “O(1) amortized” nghĩa là chi phí **trung bình trên một chuỗi thao tác**, không phải mọi lần gọi đều đúng một hằng số microsecond.

Trong thiết kế, dùng Big-O để tránh lựa chọn nguy hiểm **trước**; sau đó đo P95/P99 latency và throughput **sau**.

## 3. Một lệnh có ba lớp chi phí

Không nên mô hình hóa:

```text
Latency = độ phức tạp Big-O của command
```

Một mô hình thực dụng hơn:

\[
T_{\text{request}}\approx
T_{\text{queue}}+
T_{\text{network,send}}+
T_{\text{server}}+
T_{\text{network,receive}}+
T_{\text{deserialize}}+
T_{\text{application}}
\]

Các thành phần có thể chồng lấn tùy mô hình pipelining và cách đo; đây là **mô hình tư duy**, không phải công thức đồng hồ đồng bộ tuyệt đối.

### 3.1. Chi phí server

Redis thực hiện phần lớn command/data-structure operations theo mô hình **serialized execution** trên main execution thread. Một command chạy lâu có thể làm các command khác phải đợi. Redis có I/O threads và các công việc nền tùy phiên bản, nên câu “Redis hoàn toàn chỉ có một thread” là không chính xác; điều quan trọng là **không coi CPU-heavy data commands đã được tự động phân tán lên mọi core**.

### 3.2. Chi phí network

Redis có thể tra dictionary rất nhanh nhưng phải gửi 5 MiB JSON cho client. Network truyền 5 MiB không thể được xem là “O(1) thời gian mạng” chỉ vì lookup gần `O(1)`. Những đại lượng quan trọng:

- Tổng byte request/response.
- Bandwidth và network RTT.
- Số lần round-trip.
- TLS encryption/decryption.
- Client output buffers và tình trạng client đọc chậm.

### 3.3. Chi phí Java client

Một `HGETALL` trả 200.000 field sẽ tạo lượng lớn object/String/Map và có thể gây GC trong JVM. Ngay cả khi Redis xử lý đủ nhanh, endpoint Java vẫn có thể timeout vì deserialization hoặc biến dữ liệu thành HTTP JSON.

### 3.4. Luôn đo đúng thứ cần tối ưu

| Triệu chứng | Cần đo |
| --- | --- |
| `SLOWLOG` tăng | Thời gian Redis thực thi command |
| API P99 tăng, SLOWLOG ít | RTT, pool wait, TLS, payload, JVM GC, application |
| Redis CPU một core cao | Loại command, call rate, Lua/Functions, big key |
| Client memory tăng vọt | Kích thước trả về, số object, buffering/pipeline |
| Redis output buffer tăng | Client đọc chậm hoặc reply quá lớn |
| Replica lag | Command/write throughput, network, background tasks |

## 4. Phân loại lệnh theo nguy cơ

Một bảng rà soát sơ bộ:

| Nhóm | Ví dụ | Nguy cơ chủ yếu |
| --- | --- | --- |
| Lookup đơn | `HGET`, `HEXISTS`, `SISMEMBER`, `ZSCORE` | Thường thấp nếu payload có giới hạn |
| Lookup trả string lớn | `GET` | Response B bytes, Java GC/network |
| Multi-key/multi-field | `MGET`, `HMGET` | Chi phí tăng theo số item và tổng payload |
| Lấy toàn bộ collection | `HGETALL`, `SMEMBERS`, `LRANGE 0 -1`, `ZRANGE 0 -1` | O(N), response lớn, chặn request |
| Lấy một trang | `LRANGE 0 99`, `ZRANGE 0 99`, `XRANGE ... COUNT 100` | Thường dễ kiểm soát hơn |
| Cursor iteration | `SCAN`, `HSCAN`, `SSCAN`, `ZSCAN` | Chi phí chia nhỏ theo lượt; toàn vòng vẫn O(N) |
| Set algebra | `SINTER`, `SUNION`, `SDIFF` | Phụ thuộc cardinality và số tập |
| Sort/group/aggregate | `SORT`, Lua loop, Functions | Có thể xử lý toàn dữ liệu trước khi trả |
| Xóa dữ liệu lớn | `DEL giant:key`, `*REM*` trên range lớn | Free/traversal nhiều phần tử |
| Lệnh blocking | `BLPOP`, `XREAD BLOCK` | Block client chờ dữ liệu, không đồng nghĩa main thread bị block |

**Tên lệnh không đủ**: `ZRANGE key 0 9` và `ZRANGE key 0 -1` cùng là `ZRANGE` nhưng có lượng output rất khác. Cần nhìn đầy đủ tham số và kích thước thực tế.

## 5. Redis String: lookup nhanh nhưng value lớn vẫn đắt

### 5.1. GET/SET

```redis
SET demo:perf:profile "{\"id\":42,\"name\":\"An\"}"
GET demo:perf:profile
STRLEN demo:perf:profile
```

Lookup `GET` trên một key thường được mô tả là `O(1)` ở mức command, nhưng kết quả chứa **mọi byte của String value**. Một value 10 MiB vẫn cần được đọc/ghi vào buffers, truyền qua network, giải mã và có thể chuyển thành Java object.

**Không đánh đồng O(1) của tra key với O(1) cho mọi phần đọc/ghi bytes.** Trên workload có value không giới hạn, total request latency/cost tăng theo B (bytes).

### 5.2. Tránh “lưu cả danh sách vô hạn trong một JSON String”

Anti-pattern:

```redis
SET demo:perf:user:42:all-events "[...hang tram nghin event...]"
GET demo:perf:user:42:all-events
```

Mỗi lần cập nhật có thể phải tạo lại value rất lớn; mỗi lần đọc dù chỉ cần event mới nhất cũng nhận tất cả JSON. Thay vào đó:

- Dùng Hash cho các field độc lập.
- Dùng List/Sorted Set/Stream cho nhiều phần tử có thể đọc theo phạm vi.
- Chia key thành object hợp lý hoặc lưu payload nặng ở storage ngoài Redis và chỉ cache metadata/ID.
- Có retention và giới hạn kích thước.

### 5.3. MGET và batching

```redis
MGET demo:perf:a demo:perf:b demo:perf:c
```

`MGET` có độ phức tạp `O(N)` theo số key, và kích thước reply còn phụ thuộc bytes của từng value. Nó tiết kiệm số round-trip so với ba `GET` đơn lẻ, **nhưng không giảm dữ liệu được trả**.

Với Redis Cluster, multi-key command thường phải thỏa điều kiện **cùng hash slot** hoặc theo chức năng định tuyến của client. Không thiết kế `MGET` trên những key thuộc shard khác rồi giả định Redis sẽ tự ghép trả mọi kết quả.

### 5.4. Partial String read không tự giải quyết data modeling

`GETRANGE key start end` cho phép lấy một phạm vi bytes của String; có thể hữu ích với binary/byte-oriented data, nhưng:

- Offset là byte, không phải UTF-8 Unicode code point.
- JSON có cấu trúc không nên được cắt bytes tùy ý rồi parse.
- Muốn truy xuất field bên trong JSON hiệu quả, cân nhắc mô hình dữ liệu khác hoặc module phù hợp.

Đừng dùng `GETRANGE` như biện pháp phân trang mặc định cho JSON array.

## 6. Hash: HGET/HMGET thay vì HGETALL

Giả sử Redis Hash `user:42` chứa 100.000 field. API chỉ muốn `name`, `email` và `status`.

Anti-pattern:

```redis
HGETALL user:42
```

Lệnh này là **O(N)** theo số field và trả tên + value của **toàn bộ Hash**. Với 100.000 field, Redis có thể tạo reply khổng lồ dù Java endpoint chỉ dùng ba field.

Lựa chọn phù hợp:

```redis
HMGET user:42 name email status
```

Hoặc:

```redis
HGET user:42 email
HEXISTS user:42 status
HLEN user:42
```

### 6.1. Bảng chi phí thường gặp

| Lệnh | Độ phức tạp tham khảo | Nên dùng khi |
| --- | --- | --- |
| `HGET key field` | `O(1)` trung bình | Đọc một field |
| `HEXISTS key field` | `O(1)` trung bình | Kiểm tra có field |
| `HLEN key` | `O(1)` | Lấy số lượng field |
| `HMGET key field...` | `O(M)` theo số field yêu cầu | Đọc một tập nhỏ field |
| `HSET key f v ...` | `O(M)` cho M cặp field/value | Ghi một/một nhóm field |
| `HGETALL key` | `O(N)` với N tổng field | Chỉ khi Hash nhỏ hoặc thực sự cần toàn bộ |
| `HKEYS key` / `HVALS key` | `O(N)` | Tránh trong request nếu Hash lớn |
| `HSCAN key cursor ...` | Lượt nhỏ, cả vòng `O(N)` | Duyệt có kiểm soát |

### 6.2. HSCAN không là “HGETALL nhanh vô hạn”

```redis
HSCAN user:42 0 COUNT 100
```

`HSCAN` chia iteration thành nhiều lần, thường hiệu quả hơn cho tác vụ duyệt toàn Hash không yêu cầu snapshot. Tuy nhiên:

- Tổng số bước để duyệt hết vẫn **O(N)**.
- `COUNT 100` chỉ là gợi ý, không bảo đảm trả đúng 100 field.
- Collection có encoding compact có thể khiến một lượt trả nhiều field.
- Field đang thay đổi có thể xuất hiện trùng hoặc bị bỏ qua theo bảo đảm iteration.
- Không dùng HSCAN để giả lập transaction snapshot nhất quán.

Với Redis hỗ trợ `HSCAN NOVALUES` (Redis 7.4+), có thể tránh gửi values khi chỉ cần tên field; cần xác minh phiên bản server và thư viện client.

### 6.3. Một Hash khổng lồ vẫn có rủi ro hot key

Ngay cả khi mỗi `HGET` chỉ tốn chi phí nhỏ, một key được hàng nghìn request/s truy cập vẫn gây hotspot trên shard chứa nó. Tối ưu toàn Hash không thể chỉ nhìn Big-O của từng field; cần đo throughput theo key, sharding và giới hạn kích thước value.

## 7. List: thao tác hai đầu và giá phải trả khi đi sâu

Redis List phù hợp khi cần thêm/bớt gần hai đầu:

```redis
LPUSH demo:perf:queue task-3 task-2 task-1
LLEN demo:perf:queue
LPOP demo:perf:queue
```

### 7.1. Bảng chọn lệnh

| Lệnh | Độ phức tạp tham khảo | Phạm vi/khuyến nghị |
| --- | --- | --- |
| `LPUSH`/`RPUSH` | `O(1)` mỗi element | Thêm vào đầu/cuối, M phần tử thành `O(M)` |
| `LPOP`/`RPOP` | `O(1)` cho một element | Bỏ một phần tử ở đầu/cuối |
| `LPOP key count` | `O(M)` với M phần tử trả | Giới hạn count |
| `LLEN` | `O(1)` | Lấy số lượng |
| `LRANGE key start stop` | `O(S+M)` với S số phần tử phải đi tới vị trí start gần nhất, M số trả | Lấy trang nhỏ, tránh phạm vi toàn List |
| `LINDEX key index` | `O(N)` ở vị trí sâu, nhanh hơn ở hai đầu | Không dùng làm random access lớn |
| `LREM key count element` | `O(N+M)` theo cách tham chiếu docs | Có thể scan List |
| `LTRIM` | Phụ thuộc số element bị xóa | Đánh giá khi trim một List lớn |

Redis List có encoding kiểu quicklist/listpacks nên chi phí thực tế phụ thuộc phân bố node; bảng diễn đạt ý nghĩa thuật toán để chọn API, không hứa con số microsecond cụ thể.

### 7.2. LRANGE 0 -1 trên List lớn

Anti-pattern:

```redis
LRANGE demo:perf:queue 0 -1
```

Nếu List có 500.000 jobs, response chứa tất cả; request thread Java phải deserialize hàng trăm nghìn chuỗi. Ngay cả khi Redis List được lưu trong RAM, network/JVM vẫn phải gánh toàn bộ dữ liệu.

Thay bằng:

```redis
LRANGE demo:perf:queue 0 49
```

Hoặc nếu đây là queue công việc, dùng `BLPOP`/`BRPOP` hay Redis Streams consumer groups theo yêu cầu ACK/retry, thay vì cứ polling toàn bộ List.

### 7.3. Offset sâu cũng có chi phí

`LRANGE key 400000 400049` không đồng nghĩa nhanh bằng `LRANGE key 0 49`, vì có thể phải đi tới vùng sâu trong List. Nếu UI cần phân trang rất sâu, cân nhắc cấu trúc có chỉ mục/seek phù hợp hơn.

### 7.4. List trim và delete lớn

Một command `LTRIM` để loại hàng trăm nghìn phần tử có thể tốn đáng kể chi phí giải phóng. Thực hành tốt:

- Đặt retention ngay từ thiết kế.
- Đo số element bị loại theo từng lần.
- Không chạy mass-trim đồng thời trên hàng nghìn hot lists trong peak traffic.
- Xem `UNLINK` nếu muốn gỡ cả key lớn và tránh đồng bộ free khối dữ liệu lớn.

## 8. Set: membership O(1), lấy toàn bộ O(N)

Redis Set hữu ích để lưu các phần tử duy nhất và kiểm tra membership:

```redis
SADD demo:perf:feature-users u1 u2 u3
SISMEMBER demo:perf:feature-users u2
SCARD demo:perf:feature-users
```

### 8.1. Các lệnh và độ phức tạp

| Lệnh | Độ phức tạp tham khảo | Tác động |
| --- | --- | --- |
| `SISMEMBER key member` | `O(1)` trung bình | Kiểm tra một member |
| `SMISMEMBER key member...` | `O(M)` theo số member hỏi | Kiểm tra nhiều member |
| `SCARD key` | `O(1)` | Đếm member |
| `SADD key m...` | `O(M)` cho M member | Thêm nhiều phần tử |
| `SMEMBERS key` | `O(N)` toàn Set | Trả tất cả member |
| `SSCAN key cursor ...` | Lượt nhỏ, full scan `O(N)` | Batch iteration |
| `SPOP key count` | Phụ thuộc count/encoding, có thể lớn | Giới hạn số phần tử lấy |
| `SINTER`/`SUNION`/`SDIFF` | Theo cardinality và số tập | Cần đo trước khi dùng online |

### 8.2. Thay SMEMBERS bằng SSCAN khi phù hợp

Không dùng:

```redis
SMEMBERS demo:perf:feature-users
```

chỉ để xây một trang hiển thị 20 người nếu Set có một triệu member. `SSCAN` trả từng phần để batch processing, nhưng **không cung cấp thứ tự ổn định hoặc phân trang UI nhất quán**. Nếu UI yêu cầu sort/rank/cursor bền vững, dùng Sorted Set hoặc lưu chỉ mục phù hợp.

### 8.3. Phép giao tập không miễn phí

```redis
SINTER feature:premium feature:active feature:region:vn
```

Nguy cơ:

- Các tập có thể rất lớn.
- Redis phải kiểm tra membership của nhiều phần tử.
- Kết quả giao vẫn có thể chứa hàng trăm nghìn member.

Nếu chỉ cần **số lượng**, xem `SINTERCARD` (Redis 7.0+) với `LIMIT` phù hợp thay vì lấy toàn bộ danh sách rồi `size()` trong Java:

```redis
SINTERCARD 3 feature:premium feature:active feature:region:vn LIMIT 100
```

**Ý nghĩa LIMIT 100:** Redis có thể ngừng đếm khi đạt ngưỡng, do đó kết quả `100` trong trường hợp này **không nhất thiết là cardinality chính xác nếu giao thực tế lớn hơn 100**. Đây là giới hạn đếm, không phải “trả 100 user đầu tiên”. Cần API/thuật toán khác nếu phải hiển thị danh sách member.

### 8.4. Lưu kết quả trung gian không làm truy vấn miễn phí

`SINTERSTORE dst a b` có thể tránh gửi toàn bộ kết quả tới client khi cần lưu kết quả trong Redis, nhưng Redis vẫn phải tính giao và cấp memory cho key mới. Không coi suffix `STORE` là phép tối ưu CPU tự động; đánh giá thêm TTL và cleanup key kết quả.

## 9. Sorted Set: tìm nhanh, trả nhiều vẫn chậm

Sorted Set quản lý các member có score và hỗ trợ truy vấn theo rank/score. Nhiều tác vụ chủ yếu có giá `O(log N)`, nhưng những lệnh range mang thêm chi phí `O(M)` để trả **M member**.

```redis
ZADD demo:perf:leaderboard 100 u1 95 u2 150 u3
ZSCORE demo:perf:leaderboard u1
ZRANK demo:perf:leaderboard u1
ZREVRANGE demo:perf:leaderboard 0 1 WITHSCORES
```

### 9.1. Bảng so sánh

| Lệnh | Độ phức tạp tham khảo | Diễn giải |
| --- | --- | --- |
| `ZADD key score member` | `O(log N)` cho một member | Cập nhật/insert trong ordered index |
| `ZSCORE key member` | `O(1)` trung bình | Lấy score của một member |
| `ZRANK` / `ZREVRANK` | `O(log N)` | Lấy thứ hạng |
| `ZCARD` | `O(1)` | Đếm số member |
| `ZCOUNT key min max` | `O(log N)` | Đếm theo score range |
| `ZRANGE key start stop` | `O(log N + M)` | M là số member trả |
| `ZRANGE ... BYSCORE LIMIT offset count` | Có thể tốn thêm chi phí bỏ qua offset lớn | Deep offset pagination cần cẩn trọng |
| `ZREM key member...` | `O(M log N)` | M số member xóa |
| `ZREMRANGEBYRANK key start stop` | `O(log N + M)` | M số member bị xóa |
| `ZSCAN` | Lượt nhỏ, toàn vòng `O(N)` | Không cho thứ tự rank ổn định |

### 9.2. Leaderboard: trả top 20

Nên:

```redis
ZRANGE demo:perf:leaderboard 0 19 REV WITHSCORES
```

Thay vì:

```redis
ZRANGE demo:perf:leaderboard 0 -1 REV WITHSCORES
```

Lệnh thứ hai có thể trả toàn bộ bảng xếp hạng hàng triệu member. `REV` chỉ đảo thứ tự đọc, không giới hạn số phần tử.

### 9.3. Offset pagination và score cursor

Khi dùng:

```redis
ZRANGE demo:perf:leaderboard -inf +inf BYSCORE LIMIT 100000 20
```

Redis có thể phải duyệt nhiều phần tử trước khi trả 20 kết quả. Tài liệu Redis cảnh báo **offset lớn làm truy vấn chậm** dù count nhỏ; chi phí có thể tiến gần quét tuyến tính.

Một hướng thay thế là **seek pagination** theo score/member (không phải offset) khi nghiệp vụ cho phép:

```redis
ZRANGE demo:perf:leaderboard (100 +inf BYSCORE LIMIT 0 20
```

Lệnh này lấy member có score **lớn hơn 100** theo hướng tăng dần. Nếu cần dùng phân trang đa lượt với nhiều member **cùng score**, chỉ nhớ score của phần tử cuối **không đủ** để không bỏ sót/trùng; cần kết hợp member làm tie-breaker và có thiết kế index/cursor thích hợp. Đặc biệt với leaderboard thay đổi liên tục, không có bảo đảm snapshot nhất quán chỉ bằng một cursor tự chế.

### 9.4. Top-K phải định nghĩa rõ

Giả sử request “top 100” phải loại member đã bị khóa. Có hai cách:

1. Redis trả `ZRANGE ... 0 99 REV`, Java lọc → có thể còn ít hơn 100 kết quả.
2. Redis trả thêm vài batch, Java lọc tới đủ 100, có giới hạn số lượt/truy vấn.

Cách thứ hai tăng network và CPU; nếu filter rất phổ biến, cân nhắc duy trì một ZSet index **đã lọc** hoặc mô hình dữ liệu truy vấn phù hợp. Không tạo vòng lặp không giới hạn “lấy tiếp cho đến đủ” nếu điều kiện lọc gần như loại toàn bộ member.

## 10. Streams: độ phức tạp đọc và rủi ro trả vô hạn

Redis Streams phù hợp để lưu sự kiện theo ID, hỗ trợ đọc theo range và consumer groups.

```redis
XADD demo:perf:events * type order.created id 101
XADD demo:perf:events * type order.paid id 101
XLEN demo:perf:events
XRANGE demo:perf:events - + COUNT 20
```

### 10.1. Tính toán theo số entry trả về

| Lệnh | Chi phí thường mô tả | Thực hành |
| --- | --- | --- |
| `XADD` | `O(1)` khi thêm entry thông thường; trimming có thêm chi phí | Dùng retention có kiểm soát |
| `XLEN` | `O(1)` | Lấy số entry hiện có |
| `XRANGE key start end COUNT M` | `O(M)` theo số entry trả theo docs | Luôn giới hạn COUNT ở API |
| `XREVRANGE key end start COUNT M` | `O(M)` theo số entry trả | Lấy sự kiện mới nhất |
| `XREAD COUNT M STREAMS ...` | Thường tỷ lệ số entry trả | Cursor ID, không tải hết lịch sử |
| `XREADGROUP` | Theo nhóm/entry trả, thêm chi phí consumer group/PENDING | Dùng ACK và giới hạn batch |
| `XTRIM` | Tùy số entry thực bị trim/strategy | Xem impact retention |

### 10.2. COUNT biến một truy vấn thành batch hữu hạn

Không nên:

```redis
XRANGE demo:perf:events - +
```

trong API nếu stream có thể chứa hàng triệu entry. Thay bằng:

```redis
XRANGE demo:perf:events - + COUNT 100
```

Để lấy lượt tiếp theo, dùng **ID cuối đã nhận** làm ranh dưới *exclusive*:

```redis
XRANGE demo:perf:events (1700000000000-0 + COUNT 100
```

Số `1700000000000-0` chỉ minh họa một ID hợp lệ; chương trình phải sử dụng **ID thật từ response**, không được hardcode. Cú pháp `(ID` bỏ qua entry đã được trả ở trang trước.

### 10.3. XREAD theo cursor ID

```redis
XREAD COUNT 50 STREAMS demo:perf:events 0-0
```

Ứng dụng lưu ID entry lớn nhất đã xử lý và đọc các ID sau đó. Trong hệ thống nhiều consumer cần phân chia việc, `XREADGROUP`/`XACK` có semantics riêng, không thể thay thế bằng cách chỉ tăng COUNT.

### 10.4. Blocking command không nhất thiết khóa main event loop

```redis
XREAD BLOCK 5000 COUNT 50 STREAMS demo:perf:events $
```

Lệnh có thể chờ tối đa 5.000 ms trên **client connection** nếu chưa có sự kiện mới. Điều này **không** có nghĩa Redis main thread bận xử lý command đó trong suốt 5 giây. Redis duy trì trạng thái blocked clients và phục vụ yêu cầu khác.

Tuy nhiên nhiều client đang block cũng tiêu thụ kết nối/memory. Tài liệu Redis còn lưu ý khi có nhiều client blocked trên cùng Stream, một `XADD` có thể phải làm thêm việc để phục vụ **N client đang đợi**. Phải xem fan-out/consumer topology, không coi `XADD` luôn hằng số trong mọi workload.

### 10.5. Retention và data-loss semantics

`XADD ... MAXLEN ~ 100000` có thể trim gần đúng nhằm giảm chi phí lưu giữ; không phải bảo đảm Stream luôn có **chính xác tối đa 100.000 entry sau mỗi write** vì `~` cho phép approximate trimming.

```redis
XADD demo:perf:bounded MAXLEN ~ 100000 * type event id 1
```

Nếu ứng dụng cần audit bền vững hoặc pending consumer group chưa xử lý, thiết kế retention phải xét nguy cơ trim entry còn cần thiết. Tối ưu performance bằng cách giảm retention có thể làm mất dữ liệu mà nghiệp vụ cần.

## 11. Bitmap, Bitfield, HyperLogLog và các bài toán data-size

Không phải mọi lệnh bit-oriented đều giống `GET`.

### 11.1. Đếm bit trên một String lớn

```redis
BITCOUNT demo:perf:bitmap
```

`BITCOUNT` phải xét các byte của bitmap trong phạm vi được yêu cầu, nên **chi phí phụ thuộc số byte cần quét**; có thể đắt nếu bitmap lưu nhiều triệu byte.

Giới hạn phạm vi khi phù hợp:

```redis
BITCOUNT demo:perf:bitmap 0 1023 BYTE
```

Trong các Redis phiên bản hỗ trợ, `BYTE` xác định range theo byte. Nếu chọn `BIT`, semantics phạm vi khác; cần xác minh version và không hoán đổi offset byte/bit. Số lượng byte được đếm nhỏ hơn có thể giảm chi phí, nhưng chỉ đúng nếu business muốn phạm vi đó.

### 11.2. SETBIT có thể làm tăng RAM đột ngột

```redis
SETBIT demo:perf:bitmap 8000000 1
```

Giá trị offset 8.000.000 bit tương đương cần ít nhất khoảng một triệu byte để chứa bit xa đó. Redis có thể phải cấp phát/zero-fill các byte trung gian, khiến bộ nhớ tăng dù lệnh chỉ sửa một bit.

Không gọi `SETBIT` với offset xuất phát từ input người dùng chưa kiểm soát. Trong production, đặt upper bound và kiểm tra memory budget.

### 11.3. BITFIELD với nhiều subcommands

`BITFIELD` có thể xử lý nhiều field trong **một Redis command**. Điều này giảm round-trip nhưng tổng công việc vẫn tăng theo số subcommands và các byte/bit cần thao tác. Không nhét hàng chục nghìn subcommands để “chắc chắn nguyên tử và nhanh”, nhất là khi có các field offset lớn.

### 11.4. HyperLogLog

HyperLogLog hữu ích cho **ước lượng cardinality** với footprint tương đối nhỏ, nhưng đánh đổi bằng **sai số ước lượng**. `PFCOUNT` không đồng nghĩa `SCARD` trên cùng dữ liệu: cái trước là xấp xỉ, cái sau là cardinality chính xác của Set.

Nếu nghiệp vụ cần thống kê unique users gần đúng trên hàng triệu ID, HyperLogLog có thể có lợi về memory; nếu cần membership chính xác hoặc liệt kê user, nó **không** thay Set được.

## 12. KEYS và SCAN: toàn bộ keyspace là đầu vào lớn

### 12.1. KEYS là O(N)

```redis
KEYS demo:perf:session:*
```

`KEYS` duyệt keyspace trong database. Với nhiều triệu key, lệnh có thể chạy rất lâu trên execution thread và trả lượng lớn dữ liệu; đây là anti-pattern khi dùng trong request/cron thường xuyên trên production.

`MATCH demo:perf:session:*` không biến `KEYS` thành một truy vấn có index theo prefix. Redis vẫn có thể cần kiểm tra số lượng key rất lớn để tìm những key phù hợp.

### 12.2. SCAN chia nhỏ công việc

```redis
SCAN 0 MATCH demo:perf:session:* COUNT 100
```

Redis trả cursor kế tiếp và các key của lượt này. Client lặp với cursor được trả tới khi `cursor=0`.

Độ phức tạp tài liệu Redis:

- Một lệnh `SCAN` thường được mô tả `O(1)`.
- **Một vòng duyệt hoàn chỉnh là `O(N)`** theo tổng collection.
- `COUNT` là gợi ý, không phải giới hạn cứng số key.
- Một số encoding compact có thể trả **toàn bộ collection nhỏ** trong một lượt.

### 12.3. Các giới hạn của SCAN

- `SCAN` không phải snapshot nhất quán.
- Một key có thể xuất hiện nhiều lần.
- Key thêm/xóa giữa hai lượt có thể được thấy hoặc bỏ qua.
- Có thể có lượt trả **0 key dù cursor chưa bằng 0**.
- Một scan trên Redis Cluster **không tự đại diện toàn bộ cluster**; dùng client cluster-aware hay chạy trên các primary phù hợp.
- MATCH kiểm tra glob theo tên; nó không tạo một secondary index cho truy vấn prefix nhanh.

Do đó, SCAN nên dùng cho background maintenance, inventory, diagnostics hoặc batch job có idempotency; không nên biến thành cơ chế **pagination ổn định cho danh sách nghiệp vụ**.

### 12.4. Biến SCAN thành vấn đề khi COUNT quá lớn

```redis
SCAN 0 COUNT 1000000
```

Không phải “phiên bản an toàn” của `KEYS *` chỉ vì cú pháp là SCAN. Khi COUNT lớn, mỗi lượt có thể tốn CPU và trả payload lớn. Đặt budget thực tế:

- `COUNT` vừa phải, ví dụ 100–500 để bắt đầu benchmark.
- Rate limit số lượt/giây.
- Giới hạn thời gian chạy/number of keys.
- Xử lý duplicate và key expired.
- Hạn chế gửi key names nhạy cảm vào logs.

### 12.5. Đừng dùng SCAN nếu đã biết key

Nếu đã biết `user:42` thì dùng `GET user:42`, không dùng `SCAN MATCH user:42` rồi lấy key từ result. `SCAN` còn có công việc duyệt keyspace, không phải phương pháp tra cứu key chính xác.

## 13. Số lượng phần tử khác số byte: giới hạn cả hai

Một page 100 record có thể nhỏ hoặc lớn tùy mỗi record:

```text
100 users × 100 bytes   = 10 KB
100 users × 500 KB      = 50 MB
```

Trong ví dụ thứ hai, page size=100 **không đủ** để ngăn response quá lớn. Cần ngân sách **byte** bổ sung bên cạnh số phần tử.

### 13.1. Response size policy

Một chính sách API thực tế có thể định nghĩa:

- `maxItemsPerPage=100`.
- `maxEstimatedBytesPerPage=1 MiB`.
- Timeout cho Redis read và HTTP serialization.
- Trả continuation cursor hoặc lỗi payload quá lớn khi cần.
- Giới hạn tối đa kích thước từng value và TTL/retention phù hợp.

Các ngưỡng này là **minh họa cho ứng dụng**, không phải giới hạn mặc định Redis. Nếu mỗi phần tử có thể vượt 1 MiB, chỉ dùng COUNT không đủ; cần validate từ đường write hoặc lưu object lớn ngoài Redis.

### 13.2. SLOWLOG không thấy mọi chi phí response

Tài liệu Redis xác nhận SLOWLOG đo thời gian **Redis thực thi command**, không gồm các công đoạn I/O nói chuyện với client. Vì vậy một API nhận response 100 MiB có thể cực chậm trong thực tế dù slowlog entry không phản ánh toàn bộ thời gian network và deserialize.

Phải đo đồng thời:

- Server execution latency.
- Bytes outbound per request/connection.
- Client RTT/connection pool wait.
- JVM allocations và GC.
- HTTP response size.

### 13.3. Output buffer và client chậm

Nếu client đọc chậm hơn Redis gửi data, output buffers có thể tăng; Redis áp dụng giới hạn output buffer theo loại client và có thể disconnect client vượt ngưỡng. Điều này không chỉ làm client đó lỗi mà còn tiêu thụ memory của Redis.

Không “khắc phục” bằng cách tăng vô hạn `client-output-buffer-limit`. Ưu tiên giảm response, tăng tốc đọc/streaming phía client và điều chỉnh limit có đo thực tế.

## 14. Batching và pipelining: giảm RTT, không đổi O(N)

Giả sử cần đọc 100 key:

**Cách A — 100 round-trip tuần tự:**

```text
GET key:1  -> network RTT
GET key:2  -> network RTT
...
GET key:100 -> network RTT
```

**Cách B — MGET hoặc pipeline:**

```redis
MGET key:1 key:2 key:3
```

Hoặc gửi nhiều `GET` trong pipeline mà không đợi từng response trước khi gửi command tiếp.

### 14.1. Mô hình thời gian đơn giản

Với 100 lệnh, mỗi lượt mạng mất 1 ms, và chi phí server tổng cho các lệnh tương đối thấp:

```text
100 GET tuần tự: khoảng 100 RTT ≈ 100 ms chỉ vì mạng
Pipeline 100 GET:   có thể giảm mạnh số lượt chờ
```

Đây là **ước lượng để hiểu cơ chế**, không phải benchmark chính thức. Thực tế còn CPU, network throughput, TLS, queueing và kích thước response.

### 14.2. Pipelining không giải quyết việc chọn lệnh sai

Nếu pipeline chứa 10.000 lần `HGETALL giant:hash`, Redis vẫn xử lý từng `HGETALL` và gửi mọi field/value tương ứng. Việc đẩy lệnh một lượt có thể còn tạo áp lực output buffers và memory lớn hơn.

Giới hạn pipeline theo:

- Số command/batch.
- Ước lượng response bytes.
- Thời gian Redis/client timeout.
- Tổng memory buffer ở client.
- Số client cùng pipeline.

### 14.3. Batch có giới hạn vs giant batch

```text
Khuyến khích: 100-500 thao tác nhỏ / batch (benchmark để chọn)
Rủi ro:      100.000 thao tác / batch không có byte budget
```

Con số là **gợi ý benchmark ban đầu**, không phải giới hạn bắt buộc Redis. Với payload lớn, 10 thao tác cũng có thể là batch quá nặng; với integer counters nhỏ, có thể thử batch lớn hơn nếu CPU/memory cho phép.

### 14.4. Pipeline không có tính nguyên tử

Pipeline đơn thuần **không** biến một chuỗi lệnh thành transaction. Nếu yêu cầu update nhiều key atomically trong phạm vi Redis, xem `MULTI/EXEC`, Lua hoặc Functions với sự hiểu biết về atomicity và chi phí command. Không dùng pipeline thay transaction để bảo đảm invariant nghiệp vụ.

## 15. MULTI/EXEC, Lua và Redis Functions: atomicity không xóa chi phí

Khi cần một thao tác có nhiều bước, Redis có:

- `MULTI`/`EXEC` để thực thi nhóm command theo transaction.
- `EVAL`/`EVALSHA` cho Lua scripts.
- `FCALL`/`FCALL_RO` cho Redis Functions.

Chúng hữu ích để tránh race condition và giảm round-trip, nhưng **không tự biến một thuật toán `O(N²)` thành `O(1)`**.

### 15.1. MULTI/EXEC

```redis
MULTI
HSET demo:perf:user:42 status active
INCR demo:perf:stats:active
EXEC
```

`EXEC` thực thi các command được xếp hàng theo thứ tự như một đơn vị không bị command của client khác xen vào giữa. Nếu bên trong có `HGETALL giant:hash`, phần xử lý của lệnh đó vẫn tốn CPU và có thể tạo reply lớn.

**Redis transaction không có rollback tự động cho các write đã thực hiện trước một lỗi runtime của command khác trong cùng `EXEC`.** Cần kiểm tra từng response trong danh sách kết quả.

### 15.2. Lua loop trên quá nhiều phần tử

Ví dụ **anti-pattern minh họa, không triển khai**:

```lua
-- Gia su KEYS[1] tro toi Set co hang trieu member.
local members = redis.call('SMEMBERS', KEYS[1])
local total = 0
for _, member in ipairs(members) do
    total = total + #member
end
return total
```

Lệnh `SMEMBERS` vẫn là toàn Set; Lua loop tiếp tục `O(N)`. Vì script thực thi nguyên tử trên Redis server, các client khác có thể bị chặn trong suốt thời gian script chạy.

**Không chạy script này trên production** để lấy số liệu độ dài chuỗi; đưa việc quét/aggregate nặng sang worker, tổ chức dữ liệu tổng hợp cập nhật gia tăng hoặc thiết kế chỉ mục phù hợp.

### 15.3. Functions cũng chịu cùng bài toán

`FCALL libraryFunction ...` cho phép quản lý code server-side tốt hơn nhiều tình huống, nhưng nếu function thực thi vòng lặp trên một triệu phần tử, Redis vẫn phải thực thi công việc ấy.

Không gắn nhãn một code path là “nhanh” chỉ vì chạy gần dữ liệu. Hãy xem:

- Số Redis commands gọi bên trong.
- Kích thước keys/collections mà script truy cập.
- Số vòng lặp.
- Khối lượng dữ liệu trả về.
- Mức độ chia sẻ Redis với client khác.

### 15.4. Chia batch có thể mâu thuẫn yêu cầu nguyên tử

Nếu yêu cầu nghiệp vụ phải cập nhật **đúng 100.000 bản ghi nguyên tử**, không thể tự ý tách thành 100 batch rồi tuyên bố vẫn có semantics ban đầu. Đây là trade-off **tính đúng đắn vs thời gian chặn**; đôi khi cần thiết kế lại invariant hoặc chuyển sang data store phù hợp hơn.

## 16. Blocking commands và lệnh “tốn CPU” khác nhau

Tên `BLPOP`, `BRPOP`, `XREAD BLOCK` chứa chữ “block”, nhưng cơ chế Redis là **chặn connection client để chờ dữ liệu**, không phải main thread chạy busy loop trong thời gian đó.

Ví dụ:

```redis
BLPOP demo:perf:jobs 5
```

Client có thể chờ tối đa 5 giây, trong thời gian đó Redis vẫn xử lý các command khác. **Đừng nhầm** kết quả latency của `BLPOP` 5 giây với Redis main thread bị giữ 5 giây.

### 16.1. Nguy cơ khi quá nhiều blocked clients

100.000 client `BLPOP` hoặc `XREAD BLOCK` đang chờ vẫn cần:

- Connections và metadata per-client.
- Network sockets/file descriptors.
- Client buffers.
- Work để đánh thức và phục vụ khi dữ liệu xuất hiện.

Vì vậy nên dùng connection pooling/worker count phù hợp và xác định số consumer theo nhu cầu throughput, không để mỗi HTTP request tạo một connection block lâu dài.

### 16.2. Vì sao busy polling cũng không tốt?

Anti-pattern:

```text
while (true):
    LPOP demo:perf:jobs
    if null: retry immediately
```

Polling liên tục tạo QPS vô ích khi queue rỗng. Một blocking list command phù hợp hoặc Streams consumer group có thể tiết kiệm network/CPU và giảm chậm trễ polling. Tuy nhiên, cần chọn semantics **retry/ACK, durability và consumer group** đúng nghiệp vụ.

## 17. DEL, UNLINK, EXPIRE và chi phí giải phóng

Xóa key trông như thao tác “đơn giản”, nhưng giá thành phụ thuộc **kiểu value và số allocations bên trong**.

### 17.1. DEL trên aggregate lớn

```redis
DEL demo:perf:giant-hash
```

Tài liệu Redis mô tả:

- `DEL` có chi phí phụ thuộc số key được chỉ định.
- Với một key chứa String, chi phí xóa có thể xem là `O(1)` ở mức command.
- Với List/Set/Sorted Set/Hash lớn, **giải phóng từng phần tử** có thể phát sinh công việc tỷ lệ số element.

Một `DEL giant:hash` có thể gây spike latency. Đo key size và số allocations, không chỉ đếm “một key”.

### 17.2. UNLINK: gỡ key nhanh, free nền

```redis
UNLINK demo:perf:giant-hash
```

`UNLINK` gỡ key khỏi keyspace đồng bộ; phần giải phóng allocations có thể diễn ra trên thread nền. Tài liệu Redis mô tả phần gỡ là `O(1)` mỗi key, còn reclaim memory là công việc phụ thuộc số allocations ở thread khác.

Lợi ích: giảm nguy cơ main event loop bị giữ lâu để free dữ liệu lớn. Đánh đổi:

- Memory được giải phóng **không nhất thiết giảm ngay** ở `used_memory`/RSS.
- Background free vẫn dùng CPU và có thể gây áp lực khi quá nhiều key lớn bị unlink cùng lúc.
- Lệnh không thay thế retention/eviction đúng thiết kế.

### 17.3. EXPIRE và keyspace notifications

`EXPIRE key seconds` thường có chi phí nhỏ để đặt TTL, nhưng việc **thực sự xóa** một key lớn sau khi hết hạn có thể tốn công việc giải phóng. Redis hỗ trợ các cấu hình lazyfree cho một số trường hợp, nên cần kiểm tra cách expiry thực hiện trên phiên bản/setting.

Giám sát:

```redis
INFO stats
INFO memory
```

Xem `expired_keys`, `evicted_keys`, `lazyfree_pending_objects` và latency spikes. Không xem TTL là cách làm cho free một value khổng lồ hoàn toàn miễn phí.

### 17.4. Hạn chế batch delete “một lần cho xong”

Anti-pattern:

```text
KEYS cache:*  -> DEL tất cả 2 triệu keys trong một request
```

Hãy thiết kế invalidation theo namespace/versioned key, TTL hoặc công việc background được giới hạn tốc độ. Với key lớn, `UNLINK` có thể phù hợp; với nhiều key, duyệt bằng `SCAN` theo batch. Nhưng phải cân nhắc tính nhất quán và tác động tới cache miss/database nguồn sau khi xóa.

## 18. Redis Cluster: mỗi shard có quy mô và bottleneck riêng

Redis Cluster phân phối keys theo hash slots. Độ phức tạp command thường xét trên **data structure ở node thực thi**, không tự trở thành O(N/numShards) cho mọi command.

Ví dụ:

```text
Primary P1: 20 triệu key, có hot Hash lớn
Primary P2:  5 triệu key, phân bố đều
Primary P3:  5 triệu key, nhiều Set nhỏ
```

P1 vẫn có thể chậm dù tổng cluster CPU bình thường.

### 18.1. Hot key không tự được chia cho nhiều primary

Một single key Hash/Set/Sorted Set thuộc một hash slot và được đặt trên primary sở hữu slot đó. Nếu `leaderboard:global` nhận 100.000 requests/s, Redis Cluster **không tự chia các member của một key sang nhiều primary**.

Cách xử lý có thể gồm:

- Cache response top-K với TTL ngắn nếu chấp nhận staleness.
- Thiết kế shard application-level theo region/tenant hoặc nhiều leaderboard.
- Replica reads khi đáp ứng yêu cầu consistency và client hỗ trợ.
- Giảm số lần query bằng coalescing, batching hoặc event-driven updates.
- Xem xét khác biệt giữa **hot key** (QPS cao) và **big key** (size lớn): một key có thể thuộc cả hai hoặc chỉ một.

### 18.2. Multi-key commands và CROSSSLOT

`MGET`, `SUNION`, `SINTER`, Lua/Functions nhiều key có thể yêu cầu các key nằm **cùng hash slot** tùy command và deployment. Nếu không, Redis Cluster có thể trả `CROSSSLOT`.

Hash tag cho phép đặt các key liên quan vào một slot:

```text
cart:{user42}:items
cart:{user42}:metadata
```

Nhưng quá nhiều key cố tình đặt cùng hash tag có thể tạo **hot slot**, phá cân bằng Cluster. Chỉ dùng khi cần multi-key atomic operations hoặc locality đã được thiết kế, và giám sát tải per-slot/per-primary.

### 18.3. SCAN theo từng node

Một `SCAN` tới P1 không duyệt key trên P2/P3. Muốn inventory toàn cluster, cần một orchestrator/cluster-aware scanner quét primary tương ứng và phân biệt read replicas để tránh đếm trùng.

Không gọi `KEYS *` lặp lại trên mọi node production để “dễ hơn”; hành động đó nhân rộng tác động latency.

### 18.4. Replication và persistence ảnh hưởng tail latency

Trong Redis có replication/RDB/AOF, việc fork, copy-on-write, AOF fsync, replication backlog và resync có thể ảnh hưởng latency, ngay cả khi độ phức tạp từng command không đổi.

Đo:

```redis
INFO persistence
INFO replication
INFO memory
INFO stats
```

Không kết luận một lệnh O(log N) bỗng có lỗi thuật toán chỉ vì P99 tăng vào thời điểm background snapshot chạy.

## 19. Thiết kế Redis key và data structure là quyết định hiệu năng

### 19.1. “Một JSON String” hay “nhiều Hash fields”?

Một entity User có 40 field:

| Mô hình | Ưu điểm | Nguy cơ |
| --- | --- | --- |
| `SET user:42 <JSON>` | Một GET, schema linh hoạt | Đọc/ghi toàn payload khi chỉ đổi một field |
| `HSET user:42 name ...` | `HGET` field đơn, `HMGET` tập field | Key/Hash encoding, TTL ở cấp key, overhead khác |
| 40 String keys | Field có TTL/key riêng | Nhiều tên key, metadata, nhiều round-trip nếu không batch |

Không có mô hình “Hash luôn nhanh hơn JSON” cho mọi workload. Quyết định phụ thuộc **tần suất partial updates, payload size, encoding, TTL, network, Java parsing và atomicity**.

### 19.2. Secondary index đúng truy vấn

Nếu ứng dụng cần “tìm 20 đơn hàng mới nhất của user”, quét mọi Redis key `orders:*` rồi lọc là anti-pattern.

Một mô hình:

```text
order:{id}                  -> Hash metadata
user:{userId}:order-ids     -> Sorted Set (score: timestamp, member: orderId)
```

Query:

```redis
ZRANGE user:42:order-ids 0 19 REV
```

Sau đó dùng pipeline/`HMGET` để lấy metadata cho danh sách nhỏ (với Cluster, cần chú ý slot và client routing).

**Chi phí thêm:** mỗi write đơn hàng phải cập nhật index, xử lý idempotency và eventual inconsistency khi một phần update lỗi. Nếu yêu cầu transaction cross-system, cần design riêng; không chỉ vì read nhanh mà bỏ qua chi phí ghi.

### 19.3. Có thể cần đẩy truy vấn phức tạp sang hệ khác

Truy vấn kiểu filter + sort + join trên hàng triệu entities có thể không phù hợp để tự code bằng `SCAN`/Lua trên Redis. Xem Redis Search phù hợp với module/capabilities đang dùng hoặc database có query planner/index phù hợp. Quyết định dựa trên latency, memory, consistency và vận hành, không chỉ Big-O của một lệnh.

## 20. Java Jedis: API đọc đúng trường và giới hạn số kết quả

Ví dụ Java 17 và Jedis đồng bộ với các command phổ biến. Nó minh họa cách **tránh HGETALL, SMEMBERS và ZRANGE toàn bộ** khi endpoint chỉ cần dữ liệu nhỏ.

```java
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;

public final class RedisReadModelExample {

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // 1. Chi doc mot so field, khong HGETALL hash lon.
            List<String> fields = jedis.hmget(
                "demo:perf:user:42", "name", "email", "status");

            // 2. Chi doc top 20, khong zrange(..., 0, -1).
            var top20 = jedis.zrevrange(
                "demo:perf:leaderboard", 0, 19);

            // 3. Check membership, khong lay toan Set.
            boolean active = jedis.sismember(
                "demo:perf:active-users", "user42");

            // 4. Lay score don le.
            Double score = jedis.zscore(
                "demo:perf:leaderboard", "user42");

            System.out.println("fields size=" + fields.size());
            System.out.println("top size=" + top20.size());
            System.out.println("active=" + active);
            System.out.println("score=" + score);
        }
    }
}
```

### 20.1. Các phép đọc có chi phí hữu hạn

- `HMGET`: chỉ ba field; giá trị có thể null nếu field không tồn tại.
- `ZREVRANGE ... 0 19`: giới hạn 20 member, nhưng phải bảo đảm mỗi member string không quá lớn.
- `SISMEMBER`: kiểm tra membership, không tạo Set khổng lồ trong JVM.
- `ZSCORE`: chỉ trả score của một member, không đọc cả Sorted Set.

Trong production cần TLS/auth, connection pooling, timeout, circuit breaker phù hợp và quan sát P99. Câu lệnh trên giả định Redis test local không có mật khẩu để tập trung vào lựa chọn lệnh.

### 20.2. Đọc theo page trong service

Một hàm lấy page nên **giới hạn** kích thước người dùng yêu cầu:

```java
import java.util.List;
import redis.clients.jedis.Jedis;

public final class RankedPageService {

    public List<String> readPage(
            Jedis jedis, String key, long page, int requestedSize) {
        if (page < 0 || requestedSize < 1) {
            throw new IllegalArgumentException("Invalid page");
        }

        int pageSize = Math.min(requestedSize, 100);
        if (page > Long.MAX_VALUE / pageSize) {
            throw new IllegalArgumentException("Offset overflow");
        }
        long start = page * pageSize;
        if (start > Long.MAX_VALUE - (pageSize - 1)) {
            throw new IllegalArgumentException("Range overflow");
        }
        long end = start + pageSize - 1;

        // Sorted Set rank range. Data thay doi giua cac page
        // co the dan toi trung/lost items theo nghia pagination.
        return jedis.zrevrange(key, start, end);
    }
}
```

Đây là ví dụ *bounded response by count*, **chưa giới hạn bytes** và chưa bảo đảm snapshot pagination khi ranking thay đổi. Với page rất sâu, cần benchmark; không cho user nhập page value vô hạn rồi chạy query mỗi request.

### 20.3. Không xếp mọi kết quả thành Map/list vô hạn trong JVM

```java
// Anti-pattern:
// Map<String,String> everything = jedis.hgetAll("huge:hash");
// return objectMapper.writeValueAsString(everything);
```

Ngay cả khi Redis ít lỗi, JVM có thể tạo nhiều đối tượng trung gian và gây Full GC/OOM. Giới hạn kết quả từ **Redis command**, không chỉ lấy mọi thứ rồi gọi `stream().limit(100)` bên Java.

## 21. Java Jedis: duyệt SCAN theo budget, không tự quét vô hạn

Khi thực sự cần inventory keys, ứng dụng Java có thể dùng cursor `SCAN`. Điều quan trọng là **giới hạn công việc ở cả client lẫn server**, xử lý cursor đúng, cho phép key biến mất và dừng đợt lấy mẫu trước khi trở thành một tác vụ khổng lồ.

Ví dụ dùng Jedis API thông dụng, chỉ nên chạy với namespace **test**:

```java
import java.util.ArrayList;
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.ScanParams;
import redis.clients.jedis.resps.ScanResult;

public final class BoundedKeySampler {

    public record KeySample(String key, long estimatedBytes) {}

    public static List<KeySample> sample(Jedis jedis, int maxKeys) {
        if (maxKeys < 1 || maxKeys > 1000) {
            throw new IllegalArgumentException(
                "maxKeys must be in [1, 1000]");
        }

        List<KeySample> samples = new ArrayList<>();
        ScanParams params = new ScanParams()
                .match("demo:perf:*")
                .count(100);

        String cursor = "0";
        int calls = 0;
        final int maxScanCalls = 100;

        do {
            ScanResult<String> page = jedis.scan(cursor, params);
            cursor = page.getCursor();
            calls++;

            // Cac key dang duoc xoa co the khong con ton tai.
            for (String key : page.getResult()) {
                Long bytes = jedis.memoryUsage(key);
                if (bytes != null) {
                    samples.add(new KeySample(key, bytes));
                }
                if (samples.size() >= maxKeys) {
                    return samples;
                }
            }
        } while (!"0".equals(cursor) && calls < maxScanCalls);

        return samples;
    }
}
```

### 21.1. Vì sao ví dụ có hai giới hạn?

- `maxKeys`: giới hạn số mẫu giữ trong JVM.
- `maxScanCalls`: giới hạn số lần gọi SCAN, vì khi `MATCH` chỉ khớp rất ít key trên keyspace lớn, một đợt quét có thể tốn nhiều lượt dù lấy được rất ít key.

`COUNT 100` chỉ là hint nên **một lần trả có thể nhiều hơn 100 key**. Trong ví dụ, vòng `for` được giới hạn số mẫu, nhưng Redis vẫn có thể trả một page lớn, do đó chưa thay thế latency/byte limits và monitoring thực tế.

### 21.2. Lưu ý duplicate

`SCAN` có thể trả cùng key nhiều lần, nên đoạn code trên là **lấy mẫu**, không được dùng kết quả để thống kê **số key unique chính xác**. Khi cần đếm unique theo một vòng quét, phải deduplicate theo key và xử lý chi phí memory của cấu trúc deduplication.

### 21.3. Không dùng sampler trong request người dùng

Tác vụ inventory/diagnostics nên chạy có lịch hoặc theo quyền quản trị, giới hạn QPS và có khả năng dừng. Trong Redis Cluster, cần phối hợp từng node; code ví dụ chỉ quét **một Redis connection**, không phải toàn cụm.

## 22. SLOWLOG, INFO commandstats và latency monitoring

Độ phức tạp chỉ là đầu vào thiết kế. Khi hệ thống thực gặp P99 latency cao, hãy đo bằng công cụ Redis và ứng dụng.

### 22.1. SLOWLOG GET

```redis
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
SLOWLOG LEN
SLOWLOG GET 10
```

`SLOWLOG` ghi những command vượt ngưỡng execution time do `slowlog-log-slower-than` cấu hình, đơn vị **microsecond**.

Ví dụ:

```text
slowlog-log-slower-than = 10000
```

nghĩa là **10.000 microsecond = 10 ms**, không phải 10 giây. `slowlog-max-len` giới hạn số entries Redis giữ.

**Quan trọng:** SLOWLOG chỉ tính thời gian Redis thực thi command, **không bao gồm I/O giao tiếp với client**. Vì vậy một request chậm 500 ms do network/JVM parsing có thể không xuất hiện trong SLOWLOG nếu phần Redis execution chỉ mất vài ms.

### 22.2. Đọc kết quả an toàn

`SLOWLOG GET 10` có thể chứa:

- ID entry.
- Timestamp.
- Duration (microseconds).
- Command với tham số được Redis ghi nhận (có thể bị rút gọn).
- Client address/name tùy phiên bản.

Không chia sẻ nguyên slowlog cho người không có quyền: **tên key và tham số command có thể chứa dữ liệu nhạy cảm**. Đừng chạy `SLOWLOG RESET` trên production chỉ để bảng điều khiển “sạch”; nó làm mất thông tin phục vụ điều tra.

### 22.3. INFO commandstats

```redis
INFO commandstats
```

Ví dụ một dòng **minh họa**:

```text
cmdstat_hgetall:calls=2000,usec=800000,usec_per_call=400.00,rejected_calls=0,failed_calls=0
```

Các trường phổ biến:

| Trường | Ý nghĩa |
| --- | --- |
| `calls` | Số lần command được đưa tới execution |
| `usec` | Tổng microseconds Redis ghi nhận cho command |
| `usec_per_call` | Trung bình chi phí mỗi lần gọi |
| `rejected_calls` | Các lần bị từ chối trước execution |
| `failed_calls` | Các lần thực thi lỗi theo định nghĩa Redis |

Một số phiên bản Redis mới bổ sung các field slowlog-related. Vì vậy parser **không được hardcode số field cố định**; hãy bỏ qua trường không biết và kiểm tra phiên bản.

### 22.4. Average không che được P99

Giả sử 999 lần `HGETALL` chạy 0,2 ms, một lần chạy 200 ms. Trung bình gần 0,4 ms; nhưng một client khác vẫn có thể gặp spike đáng kể khi command 200 ms chạy.

Vì vậy phối hợp:

- `usec_per_call` và QPS theo command.
- `SLOWLOG GET` để thấy slow outliers.
- `INFO latencystats` nếu phiên bản/cấu hình hỗ trợ.
- App histogram P50/P95/P99 và byte size.
- Node CPU/core saturation.

### 22.5. LATENCY DOCTOR và Redis CLI

Redis có subsystem latency monitoring:

```redis
LATENCY LATEST
LATENCY DOCTOR
```

Kết quả chỉ có ý nghĩa khi các sự kiện cần thiết đang được đo theo cấu hình Redis. Không coi một báo cáo rỗng là bằng chứng không có latency. Với hệ thống live, kiểm tra `latency-monitor-threshold` và chính sách monitor trước khi đổi.

`redis-cli` cũng có các chế độ quan sát:

```bash
redis-cli --latency
redis-cli --latency-history
redis-cli --bigkeys
redis-cli --memkeys
```

Các chế độ này hỗ trợ điều tra nhưng có thể tạo tải và cần đúng auth/TLS/network. `--bigkeys`/`--memkeys` có thể quét dữ liệu; nên chạy trên Redis test hoặc theo runbook vận hành với giới hạn tốc độ. Không chạy không kiểm soát trên primary production.

## 23. Mẫu dashboard hiệu năng có ý nghĩa

Một dashboard tốt cần kết hợp **công việc, kết quả và tài nguyên**:

| Nhóm | Metric nên có | Câu hỏi trả lời |
| --- | --- | --- |
| API | P50/P95/P99, error, timeout | Người dùng có bị chậm không? |
| Redis command | Calls/s, usec/call, SLOWLOG | Command nào sử dụng nhiều CPU? |
| Payload | Request/response bytes, page size | Có đang trả quá nhiều data không? |
| Keyspace | Key count, largest keys, hot keys | Quy mô đầu vào tăng ở đâu? |
| Redis server | CPU usage, connected clients, blocked clients | Node có đang nghẽn không? |
| Memory | `used_memory`, RSS, buffers, eviction | Big keys/GC/network có tạo memory pressure không? |
| Persistence | Fork time, AOF fsync, RDB child | Spike có trùng tác vụ background không? |
| Replication | Offset/lag, full resync, buffers | Replica có theo kịp không? |
| Cluster | CPU/latency từng primary, hot slots | Một shard có quá tải không? |

### 23.1. Metrics cardinality

Không gắn label bằng **mỗi Redis key name** trong Prometheus. Nếu hệ thống có 20 triệu key, điều này tạo cardinality explosion ở hệ thống giám sát.

Thay vào đó, phân nhóm theo namespace, data type, command, node/role, environment, shard và cohort. Chỉ lưu chi tiết top-N key trong report kiểm soát quyền truy cập.

### 23.2. Kết hợp độ lớn input với latency

Một biểu đồ hữu ích:

```text
X = HLEN hash
Y = HGETALL execution time / response bytes
group by Redis node and version
```

Nếu latency tăng mạnh với HLEN, mô hình O(N) phù hợp với giả thuyết. Nhưng cần loại biến nhiễu như network bandwidth, Redis CPU, data encoding, JVM GC và kích thước từng field.

### 23.3. Đừng chỉ theo dõi P50

Một API có P50=1 ms nhưng P99=300 ms có thể ảnh hưởng đáng kể người dùng dưới tải. Sự cố Redis thường xuất hiện ở **tail latency**, khi có big command, fork, AOF I/O, hot key hoặc client output buffer pressure.

## 24. Thiết kế benchmark: không biến đo đạc thành suy đoán

Một phép so sánh lệnh cần đảm bảo dữ liệu và workload giống nhau.

### 24.1. Xác định mục tiêu đo

Ví dụ: “API đọc ba field trên Hash có 100.000 field; `HMGET` có giảm P99 và network bytes so với `HGETALL` không?”

Không biến bài test thành “Redis phiên bản A nhanh hơn B” nếu chưa kiểm soát dataset, CPU, allocator, kết nối và client configuration.

### 24.2. Đặc tả input

Ghi rõ:

- Redis version/build, OS, CPU, network và host/container RAM limit.
- Data structure và encoding (`OBJECT ENCODING`).
- N = số field/element/key.
- B = kích thước bytes mỗi phần tử và response.
- Dữ liệu đồng đều hay có outliers.
- Tỷ lệ read/write và distribution keys (uniform, Zipf/hot key).
- Concurrency, connection count, pipeline batch size.
- TLS, replica/persistence, Cluster topology.

### 24.3. Warm-up, đo nhiều lượt và không trộn test

Quy trình:

1. Khởi tạo dataset trên Redis **test**.
2. Warm-up client/JVM/network và Redis allocator ở mức hợp lý.
3. Chạy workload A và lưu throughput/P50/P95/P99/errors.
4. Reset hoặc cân bằng trạng thái trước workload B nếu B làm biến đổi dữ liệu.
5. Chạy workload B với cùng giới hạn/concurrency.
6. Lặp nhiều lượt, không dựa vào một kết quả “nhanh nhất”.
7. Kiểm tra tính đúng đắn của dữ liệu trả về trước khi kết luận tối ưu.

### 24.4. Không ép kết quả dựa trên Big-O

Với Hash chỉ có 3 field, `HGETALL` có thể nhanh và đơn giản hơn gọi `HMGET` trong một số bối cảnh. Với Hash 1 triệu field, `HGETALL` có khả năng gây vấn đề nghiêm trọng. **Ngưỡng chuyển đổi** phụ thuộc workload và môi trường; dùng benchmark để xác định thay vì áp một quy tắc cứng.

### 24.5. redis-benchmark và giới hạn

`redis-benchmark` hữu ích để tạo workload tổng hợp:

```bash
redis-benchmark --help
```

Trước khi chạy, xác minh lựa chọn command, keyspace và an toàn môi trường. Một benchmark mặc định chạy `GET`/`SET` giá trị nhỏ không phản ánh trường hợp `HGETALL` 200.000 field hoặc mạng cross-region.

Tránh lấy throughput tối đa (requests/s) rồi bỏ qua P99, error rate, memory growth hoặc durability requirements.

## 25. Các tình huống lựa chọn lệnh từ thực tế

### 25.1. API hồ sơ người dùng

**Yêu cầu:** trả tên và email; Hash có 60 field.

| Phương án | Đánh giá |
| --- | --- |
| `HGETALL user:42` | Trả cả 60 field, có thể dư bytes |
| Hai `HGET` riêng lẻ | Lookup nhỏ nhưng hai lượt RTT nếu không pipeline |
| `HMGET user:42 name email` | Một lệnh, đúng hai field; thường phù hợp |

Chọn `HMGET` nếu đúng semantics field cần đọc và muốn tiết kiệm output. Kiểm tra `null` cho field thiếu.

### 25.2. Dashboard thành viên online

**Yêu cầu:** kiểm tra user 42 có online không, Set có 500.000 member.

```redis
SISMEMBER online:users user42
```

Không dùng `SMEMBERS online:users` rồi `contains("user42")` trong Java.

### 25.3. Leaderboard

**Yêu cầu:** top 20 trên 2 triệu member:

```redis
ZRANGE game:leaderboard 0 19 REV WITHSCORES
```

Không dùng `ZRANGE ... 0 -1` rồi `subList(0,20)` bên Java.

### 25.4. Lịch sử sự kiện

**Yêu cầu:** đọc 100 sự kiện sau một Stream ID:

```redis
XRANGE game:events (1700000000000-0 + COUNT 100
```

ID đầu là ví dụ; cần dùng ID thật của trang trước. Không dùng `XRANGE game:events - +` cho stream không giới hạn.

### 25.5. Tìm keys thuộc một namespace

**Yêu cầu:** nhân viên SRE kiểm tra keys `cache:product:*`.

```redis
SCAN 0 MATCH cache:product:* COUNT 200
```

Chạy theo cursor, giới hạn tốc độ, xử lý trùng. Không chuyển thành `KEYS cache:product:*` trên primary đang có hàng chục triệu key.

### 25.6. Xóa một Hash lớn

**Yêu cầu:** loại khỏi keyspace một Hash có hàng triệu field.

```redis
UNLINK cache:giant-hash
```

Thường đáng cân nhắc hơn `DEL` nếu muốn tránh free đồng bộ kéo dài; vẫn phải theo dõi background freeing và xem tính đúng đắn khi client khác đang truy cập.

### 25.7. Đếm giao của các Set

**Yêu cầu:** có ít nhất 100 người thuộc cả ba nhóm không?

```redis
SINTERCARD 3 members:active members:paid members:region:vn LIMIT 100
```

Nếu trả `100`, biết cardinality **ít nhất 100**, không nhất thiết bằng đúng 100. Đây là cách giới hạn việc đếm, không tạo danh sách user.

### 25.8. Key quá lớn nhưng lệnh đơn giản

**Yêu cầu:** `GET` một JSON 25 MiB cho mỗi API request.

Ngay cả khi `GET` lookup gần `O(1)`, 25 MiB/response là nguy cơ bandwidth/GC. Nên xem lưu object ngoài Redis, chia metadata, giới hạn payload hoặc cache một bản tóm tắt.

## 26. Runbook khi Redis chậm: từ bằng chứng tới thay đổi

### Bước 1 — Xác minh phạm vi

Xác định:

- Chỉ một API hay toàn bộ dịch vụ?
- Chỉ một Redis node hay toàn cluster?
- P50 tăng hay chỉ P99?
- Chỉ read hoặc write?
- Bắt đầu trùng deploy, traffic spike, AOF rewrite, RDB save hay failover?

### Bước 2 — Thu thập Redis metrics

```redis
INFO commandstats
INFO stats
INFO memory
INFO clients
INFO persistence
INFO replication
SLOWLOG GET 20
LATENCY LATEST
```

Chạy bằng account quan sát được cấp quyền, tránh log chứa dữ liệu nhạy cảm.

### Bước 3 — Gắn command với N, M và bytes

Nếu `cmdstat_hgetall` tăng:

- Hash keys nào được gọi?
- `HLEN` lớn bao nhiêu?
- Bao nhiêu bytes response?
- Có thể thay bằng `HGET`/`HMGET` hoặc `HSCAN` không?

Nếu `cmdstat_zrange` tăng:

- Page size/offset là bao nhiêu?
- Có `0 -1` hoặc `LIMIT offset` quá sâu không?
- Có lặp cùng top-K mà không cache không?

Nếu nhiều `SCAN`:

- Có worker inventory chạy quá thường xuyên không?
- `COUNT`, số lượt và QPS là bao nhiêu?
- Có đang quét toàn cluster một lúc không?

### Bước 4 — Loại nguyên nhân không thuộc command complexity

Kiểm tra:

- Redis CPU/core saturation và host noisy neighbor.
- Network RTT/packet loss/TLS.
- Client connection pool waiting và JVM GC.
- Fork latency, AOF fsync, persistence child.
- Replica lag, Cluster reshard/failover.
- Container CPU throttling/cgroup memory pressure.

Không refactor data structure chỉ vì P99 tăng nếu nguyên nhân thực là Redis primary bị CPU throttling hoặc network cross-zone.

### Bước 5 — Thử thay đổi tối thiểu

Một vài phương án:

| Nguyên nhân | Thay đổi khả thi | Rủi ro cần kiểm |
| --- | --- | --- |
| `HGETALL` lớn | `HMGET` đúng field | API có cần field khác không? |
| `SMEMBERS` lớn | `SISMEMBER` hoặc `SSCAN` | Phân trang có yêu cầu thứ tự? |
| `LRANGE 0 -1` | Giới hạn range | Có đang bỏ dữ liệu client thực sự cần? |
| `ZRANGE` không giới hạn | Top-K/page nhỏ, seek cursor | Tie score, data concurrent updates |
| `KEYS` thường xuyên | `SCAN` theo budget | Trùng/missing khi scan |
| `DEL` key lớn | `UNLINK` | Async freeing và memory pressure |
| Nhiều GET RTT cao | Pipeline/MGET có giới hạn | Memory buffers và Cluster slots |
| Lua scan toàn Set | Chỉ mục/aggregate incrementally | Atomicity và invariant |
| Hot key | Cache, replica read, sharding ứng dụng | Staleness/correctness |

### Bước 6 — Kiểm chứng bằng SLO

Sau thay đổi, cần so:

- P50/P95/P99.
- QPS và error/timeout rate.
- Redis `usec_per_call`, slowlog count.
- Response bytes và JVM GC.
- Memory/eviction và replica lag.
- Kết quả nghiệp vụ (không mất/trùng/thiếu data).

**Tối ưu hiệu năng mà làm sai kết quả không phải là tối ưu thành công**.

## 27. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| “Redis ở RAM nên mọi lệnh O(1)” | Nhiều command duyệt collection, xử lý range hoặc trả nhiều bytes |
| “O(1) nghĩa latency luôn cố định” | Network, value bytes, allocator và contention vẫn thay đổi |
| “N trong Big-O luôn là tổng key Redis” | N phụ thuộc từng command/data structure |
| “HGETALL nhanh như HGET” | HGETALL O(N) theo số field |
| “SMEMBERS miễn phí vì Set lookup O(1)” | Membership O(1) khác trả toàn Set O(N) |
| “LRANGE 0 -1 và 0 19 gần như bằng nhau” | Số phần tử trả có thể khác rất lớn |
| “ZRANGE luôn nhanh vì Sorted Set O(log N)” | Trả M member tốn O(M); offset sâu có chi phí |
| “XRANGE không COUNT sẽ tự chia batch” | Có thể trả mọi entry trong phạm vi |
| “SCAN 0 COUNT 100 luôn trả 100 key” | COUNT chỉ là hint |
| “SCAN làm tổng công việc thành O(1)” | Một full iteration vẫn O(N) |
| “SCAN cho pagination ổn định” | Không có snapshot, có thể trùng/missing |
| “Pipeline làm CPU Redis giảm tỷ lệ thuận số lệnh” | Chủ yếu giảm RTT, total work vẫn tồn tại |
| “MULTI/EXEC không thể làm Redis chậm” | Command trong EXEC vẫn dùng CPU và tạo reply |
| “Lua chạy trên server nên mọi loop đều nhanh” | Một script dài có thể block các client khác |
| “BLPOP block 5 giây nghĩa main thread bận 5 giây” | Client chờ; Redis event loop vẫn xử lý lệnh khác |
| “DEL một key luôn O(1)” | Free aggregate lớn có thể tốn theo số nested elements |
| “UNLINK làm OS memory giảm ngay” | Free nền và allocator retention có thể trì hoãn |
| “Một hash slot hot sẽ tự chạy trên nhiều primary” | Mỗi slot thuộc primary cụ thể tại một thời điểm |
| “SLOWLOG đo toàn bộ network RTT” | Chủ yếu đo execution time, không gồm I/O tới client |
| “usec_per_call là P99” | Là số trung bình; cần percentile/slowlog |
| “Chỉ cần count nhỏ, response chắc chắn nhỏ” | Một phần tử có thể có payload rất lớn |
| “Benchmark 100-byte GET đại diện mọi workload” | Phải đo input/output sizes và hot-key distribution thật |

## 28. Bài tập tự kiểm tra

### Bài 1 — HGETALL

Hash có 200.000 field, API chỉ cần `name` và `phone`. Lệnh nào phù hợp?

**Đáp án:** `HMGET key name phone`; không dùng `HGETALL`.

### Bài 2 — Set membership

Set có một triệu members. Muốn biết `u123` có trong Set không?

**Đáp án:** `SISMEMBER key u123`, không cần `SMEMBERS`.

### Bài 3 — Độ lớn response

Hai request cùng `GET`, một value 1 KiB và một 10 MiB. Big-O lookup tương tự nhưng latency có luôn bằng nhau?

**Đáp án:** Không. Response bytes, network và client allocation khác nhau rất lớn.

### Bài 4 — SCAN

`SCAN 0 COUNT 100` trả 0 key và cursor 51. Có dừng không?

**Đáp án:** Không; tiếp tục `SCAN 51 ...` đến cursor 0 hoặc dừng vì job budget.

### Bài 5 — Full iteration

Redis có 10 triệu keys. Full SCAN theo cursor là O(1) hay O(N)?

**Đáp án:** Tổng quét hết là `O(N)` dù từng lượt nhỏ.

### Bài 6 — ZRANGE

Sorted Set có 1 triệu member. `ZRANGE key 0 19` và `ZRANGE key 0 -1` có cùng output cost?

**Đáp án:** Không. Lệnh đầu trả tối đa 20, lệnh sau có thể trả cả triệu.

### Bài 7 — Offset sâu

Vì sao `ZRANGE key -inf +inf BYSCORE LIMIT 800000 20` có thể chậm?

**Đáp án:** Có thể phải duyệt/bỏ qua rất nhiều phần tử trước khi tới 20 member trả về.

### Bài 8 — Score cursor

Seek pagination chỉ nhớ score cuối, khi nhiều member cùng score có thể gặp gì?

**Đáp án:** Có thể bỏ sót hoặc lặp; cần tie-breaker/member và hợp đồng phân trang phù hợp.

### Bài 9 — Stream

`XRANGE events - +` trên Stream khổng lồ có rủi ro gì?

**Đáp án:** Trả rất nhiều entries/bytes. Dùng `COUNT` và cursor ID exclusive.

### Bài 10 — SINTERCARD

`SINTERCARD 2 a b LIMIT 100` trả 100, giao thực tế có nhất thiết đúng 100?

**Đáp án:** Không. Có thể lớn hơn; phép đếm ngừng khi đạt giới hạn.

### Bài 11 — Pipeline

1000 `HGETALL` trên Hash lớn được pipeline lại có biến thành 1 lần HGETALL không?

**Đáp án:** Không. Redis vẫn xử lý 1000 lệnh và có thể tạo output lớn.

### Bài 12 — Lua

Lua script gọi `SMEMBERS` trên Set 1 triệu member rồi lặp qua tất cả. Có rủi ro gì?

**Đáp án:** CPU/memory trên Redis cao, script giữ execution atomic và có thể chặn client khác.

### Bài 13 — BLPOP

`BLPOP jobs 5` chờ đủ 5 giây có chứng minh Redis main thread block 5 giây?

**Đáp án:** Không. Client connection bị chặn chờ; Redis vẫn phục vụ các lệnh khác.

### Bài 14 — UNLINK

`UNLINK giant:hash` có làm memory của host giảm ngay lập tức không?

**Đáp án:** Không nhất thiết. Redis free phần allocations ở thread nền, allocator cũng có thể giữ pages.

### Bài 15 — Cluster

Hot key ở P1 có tự được P2 và P3 chia xử lý chỉ vì Redis Cluster có ba primary?

**Đáp án:** Không. Cần thiết kế sharding/cache/replica reads phù hợp.

### Bài 16 — Slowlog

`SLOWLOG GET` không có lệnh chậm nhưng API Java 300 ms. Có thể nguyên nhân là gì?

**Đáp án:** Network RTT, connection pool, response payload, JVM GC, application code; slowlog không gồm I/O tới client.

### Bài 17 — Đơn vị SLOWLOG

Ngưỡng `slowlog-log-slower-than=10000` là 10 ms hay 10 s?

**Đáp án:** 10 ms vì giá trị tính bằng microseconds.

### Bài 18 — commandstats

`INFO commandstats` có `usec_per_call=300`. Có nghĩa P99 là 300 microseconds không?

**Đáp án:** Không. Đây là average execution time theo command.

### Bài 19 — Big key vs hot key

Một key String 1 KiB nhưng nhận 50.000 GET/s. Là big key hay hot key?

**Đáp án:** Chủ yếu là **hot key**; kích thước nhỏ nhưng QPS cao.

### Bài 20 — Big key không hot

Một Set 5 triệu members, chỉ có một `SMEMBERS` mỗi ngày. Có thể gây spike không?

**Đáp án:** Có. Một lần gọi đã phải xử lý/trả toàn Set; tần suất thấp không loại bỏ tail-latency spike.

### Bài 21 — Page count và byte budget

Một page chỉ trả 30 items, mỗi item 2 MiB. Response tối thiểu gần bao nhiêu?

**Đáp án:** Khoảng 60 MiB payload, chưa gồm protocol/metadata; cần giới hạn bytes chứ không chỉ count.

### Bài 22 — Hash encoding

Hash có 5 fields, `HGETALL` thường có thể chấp nhận được không?

**Đáp án:** Có thể, nếu kích thước value nhỏ và mục tiêu cần tất cả field. Hãy đo, không cấm tuyệt đối.

### Bài 23 — Keyspace inventory

Tại sao `SCAN` không phù hợp phân trang danh sách user như SQL `ORDER BY createdAt LIMIT ...`?

**Đáp án:** SCAN không có thứ tự ổn định/snapshot; dùng chỉ mục theo thời gian/rank để phân trang.

### Bài 24 — Tính đúng đắn

Một tối ưu chia transaction nguyên tử thành 100 batches nhưng gây cập nhật nửa chừng khi lỗi. Có đạt mục tiêu không?

**Đáp án:** Không nếu invariant ban đầu yêu cầu atomicity. Cần thiết kế lại hoặc giữ semantics đúng.

## 29. Checklist chọn lệnh Redis trước khi lên production

- [ ] Đã định nghĩa **N, M, B** cho từng command trên luồng ứng dụng.
- [ ] Đã phân biệt độ phức tạp lookup, số phần tử duyệt và bytes response.
- [ ] Đã xác định max cardinality/bytes thực tế của từng key/collection.
- [ ] Không dùng `HGETALL` nếu API chỉ cần vài field trong Hash lớn.
- [ ] Không dùng `SMEMBERS` để kiểm tra một phần tử; ưu tiên `SISMEMBER`.
- [ ] Không dùng `LRANGE 0 -1` hoặc `ZRANGE 0 -1` trên collection không giới hạn.
- [ ] Dùng range/count đúng nghiệp vụ và đặt cả item limit lẫn byte budget.
- [ ] Đã thử tác động offset sâu của `LRANGE`/`ZRANGE BYSCORE LIMIT` nếu API cho phép.
- [ ] Có thiết kế cursor/seek pagination và chính sách xử lý dữ liệu thay đổi.
- [ ] Dùng `XRANGE/XREAD COUNT` và retention phù hợp, không quét toàn Stream.
- [ ] Không dùng `KEYS *` trên production; SCAN có rate limit và xử lý duplicate.
- [ ] Hiểu `SCAN` full iteration vẫn O(N), COUNT chỉ là hint.
- [ ] Không nhồi kết quả tập hợp/hàng triệu phần tử vào một response HTTP.
- [ ] Đã cân nhắc `SINTERCARD LIMIT` nếu chỉ cần biết cardinality đạt ngưỡng.
- [ ] Có đánh giá chi phí Lua/Functions theo tổng subcommands, loops và payload.
- [ ] Không biến pipeline thành giant batch gây output buffer pressure.
- [ ] Hiểu pipeline không phải transaction, và transaction không tự tối ưu CPU.
- [ ] Phân biệt blocking-client commands với command giữ execution thread.
- [ ] Khi xóa key lớn, đánh giá `UNLINK` và lazyfree thay vì chỉ `DEL`.
- [ ] Có giới hạn SETBIT offset/bitmap size và các thao tác BITCOUNT trên bitmap lớn.
- [ ] Đã xác minh cùng-slot constraint cho multi-key commands khi dùng Cluster.
- [ ] Đã đo hot key/hot slot và memory/CPU theo từng primary, không chỉ toàn cluster.
- [ ] Có số đo `SLOWLOG`, `INFO commandstats`, Redis latency và app P99.
- [ ] Đã đo cả network bytes, client pool wait và JVM GC khi phản hồi lớn.
- [ ] Benchmark có workload đại diện, warm-up, percentile, error rate và version pinning.
- [ ] Sử dụng ACL/TLS và kiểm soát nội dung nhạy cảm trong slowlog/metrics.
- [ ] Đã kiểm thử correctness, idempotency, concurrent updates và failover sau tối ưu.
- [ ] Có runbook xử lý khi data size/key count tăng hơn dự báo.

**Ghi nhớ:** Một lệnh Redis không “nhanh” chỉ vì có Big-O thấp. Hãy xác định rõ **số key/field/member phải xử lý**, **số byte phải truyền** và **thời gian command có thể chiếm Redis execution thread**. Với dữ liệu lớn, ưu tiên lookup hẹp (`HGET`, `SISMEMBER`, `ZSCORE`), truy vấn range có giới hạn (`LRANGE`, `ZRANGE`, `XRANGE`), duyệt nền bằng `SCAN` theo budget, và tránh các thao tác xuất toàn bộ collections. Cuối cùng, phải đo P99 và tính đúng đắn trên workload thật: **Big-O định hướng lựa chọn, số đo vận hành xác nhận lựa chọn**.

## Tài liệu tham khảo

- [Redis — Command reference: độ phức tạp và cú pháp theo từng lệnh](https://redis.io/docs/latest/commands/)
- [Redis — HGETALL: O(N) theo số field trong Hash](https://redis.io/docs/latest/commands/hgetall/)
- [Redis — HSCAN: O(1) mỗi lượt, O(N) toàn iteration](https://redis.io/docs/latest/commands/hscan/)
- [Redis — SCAN: cursor, COUNT, MATCH và iteration guarantees](https://redis.io/docs/latest/commands/scan/)
- [Redis — LRANGE: chi phí O(S+N)](https://redis.io/docs/latest/commands/lrange/)
- [Redis — Sorted Set: hiệu năng O(log N + M) cho range](https://redis.io/docs/latest/develop/data-types/sorted-sets/)
- [Redis — ZRANGE: range, BYSCORE, REV và LIMIT](https://redis.io/docs/latest/commands/zrange/)
- [Redis — ZRANGEBYSCORE: offset LIMIT lớn tăng chi phí duyệt](https://redis.io/docs/latest/commands/zrangebyscore/)
- [Redis — SINTERCARD: LIMIT dừng ở ngưỡng đếm](https://redis.io/docs/latest/commands/sintercard/)
- [Redis — XADD: thêm entry và trimming](https://redis.io/docs/latest/commands/xadd/)
- [Redis — XRANGE: COUNT và đọc theo Stream ID](https://redis.io/docs/latest/commands/xrange/)
- [Redis — XREAD: COUNT, BLOCK và chi phí đánh thức clients](https://redis.io/docs/latest/commands/xread/)
- [Redis — DEL: giá xóa aggregate phụ thuộc số nested items](https://redis.io/docs/latest/commands/del/)
- [Redis — UNLINK: free memory ở thread nền](https://redis.io/docs/latest/commands/unlink/)
- [Redis — SLOWLOG: chỉ đo execution time, không gồm I/O tới client](https://redis.io/docs/latest/commands/slowlog/)
- [Redis — INFO commandstats và latency fields](https://redis.io/docs/latest/commands/info/)
- [Redis — LATENCY DOCTOR: phát hiện latency events](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis — Pipelining: giảm RTT và các rủi ro memory](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis — Lua scripting: tính nguyên tử và blocking semantics](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Redis Cluster specification và multi-key operations](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
