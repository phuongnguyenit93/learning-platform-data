# Tối ưu số lượt mạng bằng lệnh gộp và pipeline

## 1. Vì sao một lệnh Redis nhanh nhưng một API vẫn chậm?

Redis xử lý nhiều lệnh trên dữ liệu trong RAM với chi phí rất thấp, nhưng ứng dụng Java không chạy bên trong tiến trình Redis. Mỗi lần truy cập từ Java tới Redis phải đi qua client, hệ điều hành, kết nối TCP/TLS, đường mạng, Redis server và đường trả kết quả. Khi ứng dụng gửi hàng trăm lệnh **tuần tự, đợi từng phản hồi** trước khi gửi lệnh tiếp theo, tổng thời gian thường bị chi phối bởi **round-trip time (RTT)** chứ không chỉ thời gian thực thi lệnh tại Redis.

Ví dụ một endpoint cần đọc 100 trường hồ sơ:

~~~text
Java                         Redis
  | -- HGET user:1 name --->   |
  | <------- "An" ----------  |
  | -- HGET user:1 city --->   |
  | <------- "Hue" ---------  |
  | -- HGET user:1 role --->   |
  | <------- "viewer" ------  |
  ... lặp lại 100 lần
~~~

Nếu RTT khoảng 8 ms và tất cả lệnh chờ phản hồi tuần tự, riêng 100 lượt khứ hồi có thể tiêu tốn cỡ **800 ms**, chưa kể serialization, tải server, GC và logic nghiệp vụ. Hợp lý hơn là:

- **Lệnh gộp**: hỏi nhiều field/key bằng một lệnh khi có semantics phù hợp.
- **Pipelining**: gửi nhiều lệnh qua cùng connection mà không chờ từng reply; sau đó nhận kết quả theo thứ tự.
- **Thiết kế dữ liệu và API**: giảm số lệnh cần gửi ngay từ đầu, không chỉ tối ưu cách truyền lệnh.

Bài học thuộc chương **Hiệu năng** của module Redis, tập trung vào việc tối ưu lượt mạng cho String, Hash, Set, Sorted Set, Streams, TTL và các thao tác Java client. Mục tiêu không phải chạy nhiều command bằng mọi giá, mà là giảm latency và tăng throughput **trong giới hạn RAM, network, tính đúng đắn và khả năng vận hành**.

### Mục tiêu học tập

Sau bài này bạn có thể:

1. Phân biệt số **lệnh Redis**, số **lượt khứ hồi** và số **byte truyền**.
2. Dùng đúng `MGET`, `MSET`, `HMGET`, `HSET`, `SADD`, `ZADD`, `DEL`, `UNLINK` và các lệnh hỗ trợ nhiều phần tử.
3. Giải thích pipelining, giới hạn của nó và sự khác biệt với `MULTI/EXEC`, Lua/Functions.
4. Ước lượng lợi ích khi RTT lớn và xác định khi nào băng thông/CPU thay vì RTT là nút thắt.
5. Thiết kế pipeline theo **số lệnh, số byte request/reply và bộ nhớ in-flight**.
6. Xử lý reply/error theo đúng thứ tự, timeout, retry và idempotency.
7. Dùng Java Lettuce/Jedis theo cơ chế pipelining thích hợp mà không tạo queue vô hạn.
8. Benchmark và giám sát cải thiện end-to-end, đặc biệt trong Redis Cluster.

## 2. Ba đại lượng cần đo: command count, RTT và bytes

Với một request nghiệp vụ:

| Đại lượng | Đơn vị | Tại sao quan trọng? |
|---|---|---|
| Số command | Lệnh Redis | Tác động CPU server và số reply |
| Số vòng request-response có chờ | RTT | Quyết định độ trễ khi client thao tác tuần tự |
| Số byte request | Byte | Chi phí serialize, TLS, upload và Redis parse |
| Số byte response | Byte | Chi phí network download, output buffer, decode |
| Số connection | TCP/TLS sessions | Ảnh hưởng handshake, pooling và server/client memory |
| Số command đang chờ | In-flight | Ảnh hưởng queue, futures, timeouts và backpressure |

Lệnh gộp có thể giảm **cả số command lẫn số round trip**. Pipeline chủ yếu giảm **sự chờ RTT giữa nhiều command**; số command logic và số reply vẫn tồn tại. Bởi vậy pipeline không mặc nhiên tiết kiệm CPU server nhiều như một lệnh gộp có semantics tương đương.

## 3. Mô hình latency khi gửi lệnh tuần tự

Đặt:

- `N`: số command.
- `R`: RTT trung bình của một trao đổi.
- `S_i`: thời gian Redis xử lý command thứ `i`.
- `C`: overhead encode/decode và công việc ứng dụng.

Mô hình gần đúng khi client gửi tuần tự và đợi reply:

\[
T_{\mathrm{sequential}}
\approx N R+\sum_{i=1}^{N}S_i+C.
\]

Nếu `N=200`, `R=4\,ms` và thời gian xử lý Redis từng command rất nhỏ, phần chờ mạng riêng đã khoảng:

\[
200\times4\text{ ms}=800\text{ ms}.
\]

Đây là **ước lượng thiết kế**, không phải công thức chính xác cho mọi ứng dụng: TCP coalescing, bandwidth, scheduling, TLS, connection pool, topology và tải server đều ảnh hưởng. Quan trọng là **RTT nhân với số lần ứng dụng thực sự chờ kết quả trước khi gửi tiếp**.

## 4. Mô hình pipeline: gửi một nhóm mà không chờ từng reply

Khi command độc lập, ứng dụng có thể gửi liên tiếp:

~~~text
Java                                       Redis
 | -- GET key:1 -------------------------> |
 | -- GET key:2 -------------------------> |
 | -- GET key:3 -------------------------> |
 | -- GET key:4 -------------------------> |
 | <---------------------------- reply 1  |
 | <---------------------------- reply 2  |
 | <---------------------------- reply 3  |
 | <---------------------------- reply 4  |
~~~

Mô hình đơn giản cho một batch nhỏ, trên **cùng connection** và trong điều kiện không bị giới hạn bởi băng thông:

\[
T_{\mathrm{pipeline\ batch}}
\approx R+\sum_{i=1}^{N}S_i+T_{\mathrm{transfer}}+C.
\]

Pipeline không làm Redis xử lý bốn command thành **một command**. Nó tránh yêu cầu client đợi đủ bốn RTT nối tiếp. Khi `N` lớn, các yếu tố `T_transfer`, số lần flush socket, CPU parse, GC, kích thước reply và queue lại trở nên đáng kể.

### Batch không phải một gói TCP duy nhất

Một pipeline có thể tạo **nhiều TCP packets** do MTU, TCP buffers, TLS records và cách client flush. Cụm từ “một lượt mạng” trong tài liệu này nói về **giảm các lượt chờ response ở tầng ứng dụng**, không phải đảm bảo 100 command sẽ nằm trong một packet.

## 5. Minh họa so sánh theo RTT

Giả sử `N=100` lệnh GET độc lập, thời gian Redis xử lý mỗi GET là 0,05 ms và bỏ qua encode/transfer để làm rõ nguyên tắc:

| RTT | Tuần tự: `N×RTT + N×0,05ms` | Pipeline lý tưởng: `RTT + N×0,05ms` |
|---:|---:|---:|
| 0,2 ms | 25 ms | 5,2 ms |
| 2 ms | 205 ms | 7 ms |
| 10 ms | 1.005 ms | 15 ms |
| 40 ms | 4.005 ms | 45 ms |

Những kết quả là **mô hình lý tưởng**, không phải số benchmark của Redis hoặc Lettuce. Với payload lớn, network bandwidth và client decode có thể chiếm ưu thế. Ở cùng host RTT rất thấp, lợi ích tuyệt đối của pipeline có thể không đáng kể bằng cách sửa data model.

### Điểm cần đo

Đừng chỉ báo “pipeline nhanh gấp 100 lần”. Hãy đo **p50/p95/p99 latency của API**, số lệnh/giây, network bytes, Redis CPU, Java heap và error rate. Một batch rất lớn có thể tăng throughput tổng nhưng khiến request đơn lẻ đợi lâu và gây tail latency xấu.

## 6. Lệnh gộp và pipelining khác nhau ra sao?

| Cách làm | Command Redis thực thi | RTT chờ | Đặc điểm |
|---|---:|---:|---|
| 100 `GET` tuần tự | 100 | Gần 100 | Đơn giản nhưng nhạy RTT |
| 1 `MGET` 100 key | 1 | Gần 1 | Gộp key cùng loại, trả 100 phần tử |
| Pipeline 100 `GET` | 100 | Ít lượt chờ hơn | Giữ sự độc lập từng command và reply |
| Pipeline 10 `MGET` mỗi lệnh 10 key | 10 | Ít lượt chờ hơn | Kết hợp gộp và pipeline nếu phù hợp |

Không có thứ tự “luôn tốt hơn” bất biến. `MGET` có semantics riêng (nhận nhiều String key, giá trị thiếu trả nil); pipeline `GET` có thể linh hoạt hơn về cách xử lý từng command. Trong Redis Cluster, lệnh đa-key có giới hạn hash slot, còn client cluster-aware có thể tự **scatter/gather** một số thao tác; thao tác đó không còn là một lệnh nguyên tử server-side.

## 7. Lệnh MGET để đọc nhiều String key

Thay vì:

~~~redis
GET cache:product:1
GET cache:product:2
GET cache:product:3
~~~

có thể dùng:

~~~redis
MGET cache:product:1 cache:product:2 cache:product:3
~~~

Kết quả là mảng theo **thứ tự key được truyền vào**. Key không tồn tại hoặc key không có kiểu String được phản ánh theo semantics `MGET` (nil cho phần tương ứng), nên ứng dụng phải map index với key input, không tự giả định tất cả đều có giá trị.

### Khi nào MGET không phù hợp?

- Muốn đọc field của Hash: dùng `HMGET` hoặc các lệnh Hash.
- Muốn lấy một phần Sorted Set/List: dùng lệnh theo data type.
- Tổng số key/payload làm response rất lớn, dễ gây burst memory.
- Redis Cluster có nhiều key **khác hash slot** mà server không thể thực thi một MGET duy nhất.
- Cần nhiều logic phụ thuộc trên từng kết quả, không thể gói trong cùng semantics.

**Giới hạn batch theo byte** ngay cả khi `MGET` giúp giảm RTT.

## 8. MSET: gộp nhiều thao tác ghi String

Thay vì ba lệnh:

~~~redis
SET lab:pipeline:profile:42 "active"
SET lab:pipeline:profile:43 "active"
SET lab:pipeline:profile:44 "inactive"
~~~

dùng:

~~~redis
MSET lab:pipeline:profile:42 active lab:pipeline:profile:43 active lab:pipeline:profile:44 inactive
~~~

Trong một Redis server không Cluster, `MSET` là một command gộp và có semantics **nguyên tử đối với các key của lệnh**, giảm ba lượt gửi lệnh thành một. Tuy nhiên:

- `MSET` có thể **thay TTL của các key hiện có** theo semantics ghi đè String tương ứng; đừng mong giữ deadline cũ nếu contract không nói vậy.
- Không có tùy chọn TTL độc lập trên từng cặp key như nhiều `SET ... EX`.
- Trong Redis Cluster, các key phải được server xử lý phù hợp với ràng buộc **cùng hash slot**.
- Nếu mỗi key cần điều kiện `NX`, expiry khác nhau hoặc version check, có thể phải giữ lệnh riêng hoặc dùng logic nguyên tử phù hợp.

### MSETNX

`MSETNX` gộp nhiều cặp key-value và chỉ đặt khi không key nào trong nhóm đã tồn tại theo semantics của lệnh. Đây **không phải** “MSET nhưng mỗi key có NX riêng biệt”; khi một key đã tồn tại, toàn bộ lệnh thất bại. Kiểm tra Redis Cluster slot và nghiệp vụ trước khi dùng.

## 9. Hash: HGETALL, HMGET và HSET nhiều field

Nếu hồ sơ được lưu trong một Hash:

~~~redis
HSET user:{42}:profile name "An" city "Hue" role "viewer"
~~~

Ứng dụng cần hai field:

~~~redis
HMGET user:{42}:profile name city
~~~

Thay cho:

~~~redis
HGET user:{42}:profile name
HGET user:{42}:profile city
~~~

`HMGET` giảm số command và lượt chờ, chỉ trả những field yêu cầu. `HGETALL` cũng là một command:

~~~redis
HGETALL user:{42}:profile
~~~

nhưng nó trả **toàn bộ fields và values**, nên nếu Hash có 100.000 field mà API chỉ cần 2, `HGETALL` có thể **tăng** network bytes và client memory rất nhiều. Một lệnh không đồng nghĩa một response nhỏ.

### Gộp ghi trong Hash

~~~redis
HSET user:{42}:profile name "Binh" city "Da Nang" role "editor"
~~~

Một `HSET` có thể đặt nhiều field-value, thay vì nhiều `HSET` hoặc `HSETNX` riêng biệt. Semantics điều kiện, TTL ở cấp key và concurrency phải được xem xét nếu dữ liệu nhiều client cùng sửa.

## 10. Set và Sorted Set có lệnh nhận nhiều phần tử

Với Set:

~~~redis
SADD lab:tag:article:42 redis java performance pipelining
SREM lab:tag:article:42 old-tag unused-tag
~~~

Thay vì một lệnh cho từng member. Với Sorted Set:

~~~redis
ZADD lab:ranking:scores 100 user:42 120 user:43 85 user:44
ZREM lab:ranking:scores user:old1 user:old2
~~~

Các lệnh gộp này giúp giảm command count và RTT, nhưng vẫn phải xét:

- Dữ liệu nằm trong **cùng một key** hoặc cùng phạm vi mà command hỗ trợ.
- Tập phần tử lớn khiến request/reply hoặc thời gian chạy một command tăng.
- Khi nhiều client sửa cùng key, tính nguyên tử chỉ áp dụng theo **hợp đồng của command**, không mở rộng sang các lệnh khác.
- ZADD với `NX`/`XX`/`GT`/`LT` có logic điều kiện cần xác minh khi thao tác nhiều member.

Không ghép vài trăm nghìn member vào một command chỉ để giảm RTT nếu nó tạo command nặng, chiếm event loop lâu hoặc gây network burst.

## 11. DEL, UNLINK và EXISTS với nhiều key

Redis hỗ trợ nhiều key trong một số command:

~~~redis
EXISTS lab:cart:{42}:meta lab:cart:{42}:items
DEL lab:cart:{42}:tmp1 lab:cart:{42}:tmp2
UNLINK lab:cart:{42}:cache1 lab:cart:{42}:cache2
~~~

`EXISTS` trả số lượng key được tìm thấy theo semantics của lệnh; nếu cùng một key xuất hiện lặp trong danh sách, nó có thể được đếm nhiều lần. `DEL` xóa key đồng bộ, có thể gây chậm nếu các value/cấu trúc quá lớn; `UNLINK` tách việc giải phóng memory của object khỏi luồng xử lý theo cơ chế hỗ trợ, thường hữu ích khi xóa key lớn.

**Đừng nhầm UNLINK với async job có ack của ứng dụng**: key bị tháo khỏi keyspace theo thao tác lệnh, còn việc giải phóng memory được xử lý nền; không phải đảm bảo hoàn tất business side effect.

Trong Redis Cluster, các thao tác nhiều key do một node thực thi có thể yêu cầu **cùng hash slot**. Nếu cleanup nhiều slot, dùng cluster-aware client và phân nhóm theo slot, đừng gửi một `DEL` đa-slot rồi retry `CROSSSLOT` vô hạn.

## 12. Không có lệnh gộp phù hợp cho mọi loại dữ liệu

Redis Streams:

~~~redis
XADD lab:events * type order-paid id 42
XADD lab:events * type order-shipped id 43
~~~

Mỗi `XADD` tạo một **entry** vào Stream; không có phép biến hai event độc lập thành một entry mà vẫn giữ cùng semantics event-per-entry chỉ vì muốn giảm mạng. Pipeline nhiều `XADD` có thể hợp lý hơn, nhưng response ID từng entry và idempotency phải được quản lý.

Với Redis List, `RPUSH` nhận nhiều values cùng key:

~~~redis
RPUSH lab:queue:notifications msg1 msg2 msg3
~~~

Nhưng nếu cần một giao dịch cập nhật nhiều queue, phải xem ràng buộc Cluster, atomicity và event processing, không coi lệnh gộp là distributed transaction.

## 13. Pipeline có tính nguyên tử không?

**Không.** Pipeline là kỹ thuật gửi nhiều command không chờ từng reply. Redis vẫn xử lý **từng command** theo semantics của nó. Giữa các command của một pipeline, Redis có thể thực hiện command từ client khác, tùy scheduling và luồng xử lý.

~~~text
Client A pipeline:
  GET counter
  INCR counter

Client B:
  SET counter 100
~~~

Pipeline **không cam kết** rằng các command A được thực hiện như một transaction cô lập đối với B. Nếu cần nguyên tử cho logic read-modify-write, hãy dùng **lệnh nguyên tử** (`INCR`, `HINCRBY`), `MULTI/EXEC`, Lua/Function hoặc một mô hình kiểm soát cạnh tranh thích hợp.

### Pipeline không có rollback

Nếu command thứ ba trong batch trả lỗi `WRONGTYPE`, các command trước đó đã thành công **không tự bị undo**. App phải đọc/kiểm tra reply từng command và thiết kế quá trình phục hồi phù hợp.

## 14. Pipeline và MULTI/EXEC giải quyết vấn đề khác nhau

| Tiêu chí | Pipeline | `MULTI/EXEC` |
|---|---|---|
| Mục tiêu | Giảm chờ network RTT giữa các lệnh | Gom lệnh vào transaction queue và thực thi theo semantics Redis |
| Giảm số command logic | Không | Không nhất thiết |
| Tính nguyên tử nhóm lệnh | **Không** | Các lệnh trong EXEC được thực thi liên tiếp, không bị command khác xen giữa |
| Rollback lệnh đã chạy khi một command lỗi runtime | Không | **Không có rollback kiểu SQL** |
| Có thể kết hợp pipeline? | Có | Có thể gửi MULTI, các command, EXEC mà không chờ từng reply |
| Redis Cluster | Các command độc lập có thể vào các slot khác nhau qua client-aware | Transaction đa-key phải theo ràng buộc slot/node |

Ví dụ:

~~~redis
MULTI
INCR lab:order:{42}:count
EXPIRE lab:order:{42}:count 300
EXEC
~~~

Lệnh trên là transaction với hai command; gửi qua pipeline không làm transaction “nguyên tử hơn”. Ngược lại, gửi `MULTI`, `INCR`, `EXPIRE`, `EXEC` trên các **connection khác nhau** sẽ phá semantics, nên client phải giữ connection và thứ tự phù hợp.

## 15. Lua/Functions: gộp logic phía server, nhưng không lạm dụng

Khi một nghiệp vụ cần đọc rồi sửa nhiều key trong một slot, Lua script có thể giảm round trip và giữ thao tác logic nguyên tử trên Redis server.

Ví dụ một phép tăng có TTL nếu key vừa được tạo:

~~~lua
local count = redis.call("INCR", KEYS[1])
if count == 1 then
  redis.call("EXPIRE", KEYS[1], tonumber(ARGV[1]))
end
return count
~~~

Gọi script phù hợp trên một key:

~~~text
EVAL <script> 1 lab:rate:{user42}:count 60
~~~

Ở đây `<script>` là placeholder cho phần Lua hoàn chỉnh. Trong Redis Cluster, mọi key script truy cập phải được khai báo/định tuyến đúng theo ràng buộc slot. Không tạo tên key phát sinh bí mật từ `ARGV` để né key routing.

### Đánh đổi khi đẩy logic lên Redis

- Script chạy lâu có thể làm tăng latency của những client khác.
- Không phù hợp cho network I/O bên ngoài hoặc nghiệp vụ phức tạp kéo dài.
- Có rủi ro timeout/unknown outcome và script retry không idempotent.
- Cần quản lý version script, chức năng Redis Functions hoặc cache SHA/EVALSHA theo môi trường.
- Giảm RTT có thể không bù lại chi phí CPU server nếu script xử lý nhiều phần tử rất lớn.

**Quy tắc:** ưu tiên một lệnh Redis nguyên tử đã có trước khi viết Lua; chỉ chuyển logic lên server khi đúng semantics và đã benchmark.

## 16. Dùng cùng connection và đảm bảo thứ tự reply

Redis protocol gửi reply theo thứ tự các command nhận trên một connection. Khi gửi pipeline:

~~~text
Command 1 -> reply 1
Command 2 -> reply 2
Command 3 -> reply 3
~~~

Ứng dụng phải map đúng kết quả, nhất là khi nhiều lệnh có kiểu reply khác nhau:

~~~redis
SET lab:a 10
INCR lab:a
GET lab:a
~~~

Reply tương ứng có thể là `OK`, số nguyên `11`, String `"11"`. Khi command 2 lỗi, reply 3 vẫn cần được đọc/đối chiếu nếu đã gửi. Thư viện Lettuce/Jedis thường quản lý mapping response, nhưng code vẫn phải kiểm tra **từng future/Response**.

### Nhiều connection làm phức tạp ordering

Nếu tách command sang nhiều connection hoặc nhiều node Redis Cluster, không có một thứ tự toàn cục cố định giữa các command. Trên một connection, gửi lệnh phụ thuộc nhau mà không đợi response có thể hợp lý nếu server xử lý theo thứ tự; nhưng khi **kết quả lệnh trước quyết định tham số lệnh sau**, phải có logic await hoặc đưa vào script/transaction phù hợp.

## 17. Không pipeline vô hạn: nguy cơ buffer và reply burst

Nếu client gửi 100.000 `GET` mà không nhận reply kịp, Redis có thể giữ một lượng output buffer lớn. Java có thể giữ futures và kết quả chưa tiêu thụ; với value lớn, JVM và server đều có nguy cơ OOM.

Một pipeline cần **giới hạn hữu hạn** theo ít nhất ba trục:

~~~text
MAX_COMMANDS_PER_BATCH
MAX_REQUEST_BYTES_PER_BATCH
MAX_EXPECTED_REPLY_BYTES_PER_BATCH
~~~

Đồng thời có:

~~~text
MAX_INFLIGHT_BATCHES
MAX_BATCH_AGE
~~~

Không có một giá trị tối ưu chung cho mọi deployment. Cần thử nghiệm theo RTT, payload size, memory headroom, mức p99 latency được chấp nhận, Redis client output buffer limits và quy mô tập dữ liệu.

## 18. Dự toán memory cho pipeline

Một mô hình sơ bộ:

\[
M_{\mathrm{inflight}}\approx
M_{\mathrm{request\ buffers}}
+M_{\mathrm{reply\ buffers}}
+M_{\mathrm{futures\ and\ objects}}
+M_{\mathrm{TLS/Netty}}.
\]

Giả sử 2.000 `GET` với reply trung bình 32 KiB:

\[
2\,000\times 32\ \mathrm{KiB}
=62.5\ \mathrm{MiB}.
\]

Đó mới là **payload reply**, chưa có Redis output buffer metadata, JVM object overhead, decode thành String, GC, network buffers hay nhiều batch đồng thời. Đặt hai batch tương tự in-flight có thể làm tổng memory tăng rất nhanh.

### Budget mẫu

~~~text
MAX_COMMANDS      = 200
MAX_REQUEST_BYTES = 1 MiB
MAX_REPLY_BYTES   = 4 MiB
MAX_INFLIGHT      = 2 batches / connection
MAX_BATCH_AGE     = 10 ms
~~~

Các thông số là **ví dụ khởi điểm để benchmark**, không phải thông số Redis mặc định. Với một `GET` trả 8 MiB, giới hạn reply 4 MiB sẽ bị phá ngay bởi **một command**; nên kết hợp giới hạn kích thước object/data schema và reject/split workload trước khi gửi.

## 19. Chính sách flush theo ngưỡng số lệnh, byte và thời gian

Một batcher hợp lý có thể flush khi gặp **điều kiện nào đến trước**:

1. Đủ `MAX_COMMANDS`.
2. Tổng byte request dự kiến đạt `MAX_REQUEST_BYTES`.
3. Tổng byte reply dự kiến đạt `MAX_REPLY_BYTES`.
4. Lệnh đầu tiên đã đợi quá `MAX_BATCH_AGE`.
5. API/transaction boundary cần kết quả ngay.

Pseudocode:

~~~text
for each command:
    estimate request and expected reply sizes

    if adding it would exceed any budget:
        flush current non-empty batch
        wait for bounded in-flight capacity

    enqueue(command)

    if batch hits a threshold:
        flush batch

    if batch is old and non-empty:
        flush batch
~~~

Không trì hoãn flush vô thời hạn khi traffic thấp: nếu đợi đủ 500 command trong lúc chỉ có 1 command mỗi giây, request đơn lẻ sẽ có latency rất tệ.

### Chọn thời gian chờ như thế nào?

Với API nhạy p99, `MAX_BATCH_AGE` thường phải nằm trong latency budget của **toàn bộ request**, không chỉ của Redis. Batch flush sớm có thể mang lại tail latency tốt hơn dù throughput thấp hơn một chút.

## 20. Backpressure: giới hạn tốc độ producer trước khi Redis/Java OOM

Nếu phía HTTP producer sinh 100.000 Redis commands/s nhưng phía Redis và network chỉ xử lý ổn định 40.000 commands/s, một queue vô hạn sẽ tăng dần:

\[
Q(t)\approx(100000-40000)t.
\]

Sau 60 giây, backlog xấp xỉ 3.600.000 command theo mô hình đơn giản. Không pipeline/batching nào làm một server vô hạn năng lực xử lý.

Các cơ chế cần có:

- **Bounded queue** với ngưỡng rõ ràng.
- **Semaphore/in-flight limit** theo connection hoặc worker.
- Rate limit hoặc concurrency limit đầu vào API.
- Timeout tổng và deadline propagation.
- Circuit breaker khi Redis quá tải, không retry storm.
- Chiến lược overload: trả 429/503, fallback cache, hoặc đặt công việc vào hàng đợi bền vững nếu nghiệp vụ cho phép.

**Đừng đợi Redis output buffer limit đóng connection mới bắt đầu backpressure.** Khi kết nối bị cắt, nhiều reply có thể chưa được ứng dụng nhận và thao tác ghi đã gửi có thể có kết quả không rõ.

## 21. Băng thông là nút thắt mới khi loại bỏ RTT tuần tự

Pipeline giảm thời gian chờ giữa command, nhưng không giảm số byte value phải truyền. Nếu cần tải 500 MiB qua đường truyền có thông lượng thực 100 MiB/s, **riêng transfer lý tưởng đã khoảng 5 giây**, dù đã pipeline.

\[
T_{\mathrm{transfer}}\gtrsim
\frac{\mathrm{BytesTransferred}}{\mathrm{EffectiveBandwidth}}.
\]

Tăng batch từ 500 lên 50.000 command sẽ không làm 500 MiB trở thành 5 MiB. Giải pháp có thể là:

- Chỉ lấy fields cần thiết thay vì `HGETALL`.
- Dùng pagination/range query hoặc giới hạn số kết quả.
- Thiết kế value nhỏ hơn, chọn encoding thích hợp.
- Nén dữ liệu ở tầng ứng dụng khi **tổng chi phí CPU + bytes** thực sự có lợi.
- Dùng cache local/client-side caching khi đúng consistency contract.
- Di chuyển tính toán gần dữ liệu nếu Redis server có command/Lua phù hợp.

Lợi ích phải được đo bằng end-to-end time và bytes, không chỉ số RTT giảm.

## 22. Lệnh gộp quá lớn có thể làm tăng server blocking

Redis xử lý nhiều command theo mô hình event loop; dù có cải tiến I/O threads và nhiều tiến trình/Cluster, **một command xử lý khối dữ liệu lớn** vẫn có thể chiếm đáng kể CPU/server time.

Ví dụ:

~~~redis
HGETALL lab:giant:hash
SMEMBERS lab:giant:set
LRANGE lab:giant:list 0 -1
ZRANGE lab:giant:zset 0 -1
~~~

Nếu key lớn, các lệnh có thể tạo response hàng chục/ hàng trăm MiB hoặc đòi hỏi công việc tỷ lệ số phần tử. Khi đó:

- Một lệnh gộp có thể tăng p99 latency của client khác.
- Output buffer tăng và giải mã ở Java tốn RAM.
- Network/TLS serialization có thể trở thành nút thắt.
- Batching không giúp nếu server đang bị khóa bởi một command nặng.

**Đừng cố giảm số command xuống một bằng mọi giá.** Giới hạn phạm vi trả về và chia việc thành batch đủ nhỏ có thể tối ưu tổng thể hơn.

## 23. Các lệnh theo khoảng và phân trang để tránh reply vô hạn

Với Sorted Set:

~~~redis
ZRANGE lab:ranking 0 49 WITHSCORES
ZRANGE lab:ranking 50 99 WITHSCORES
~~~

thay vì:

~~~redis
ZRANGE lab:ranking 0 -1 WITHSCORES
~~~

trên Sorted Set rất lớn.

Với Hash lớn, có thể cân nhắc `HSCAN` cho mục đích duyệt không yêu cầu snapshot nguyên tử. Với keyspace, dùng `SCAN` thay `KEYS *` trong tác vụ quản trị phù hợp.

### SCAN không phải snapshot ổn định

`SCAN`/`HSCAN` trả cursor và có thể gặp phần tử lặp hoặc bỏ qua thay đổi trong khi tập dữ liệu bị sửa; ứng dụng phải có idempotency/dedup và hiểu semantics. Có thể pipeline một số thao tác đọc batch được tạo từ các cursor trước đó, **nhưng phải chờ reply chứa cursor để biết vòng duyệt tiếp**.

## 24. Thứ tự và điều kiện phụ thuộc giữa các lệnh

Các lệnh độc lập thường thích hợp để pipeline:

~~~redis
GET lab:product:1
GET lab:product:2
GET lab:product:3
~~~

Với thao tác phụ thuộc, cần phân biệt:

**Phụ thuộc vào thứ tự thực hiện nhưng không cần phản hồi để tạo lệnh sau:**

~~~redis
SET lab:pipeline:tmp "hello"
EXPIRE lab:pipeline:tmp 30
~~~

Gửi hai command theo thứ tự trên **cùng connection** có thể được Redis xử lý theo thứ tự đó. Tuy nhiên, nếu connection đứt hoặc một command lỗi, TTL có thể không được đặt như kỳ vọng. Dùng một lệnh:

~~~redis
SET lab:pipeline:tmp "hello" EX 30
~~~

thường đơn giản và an toàn hơn.

**Phụ thuộc vào giá trị trả về:**

~~~text
GET balance
if balance >= amount:
    DECRBY balance amount
~~~

Không thể pipeline nhánh `DECRBY` đúng một cách an toàn nếu chưa biết kết quả và không có bảo vệ cạnh tranh. Cần logic nguyên tử như Lua/Function hoặc một mô hình transaction của nguồn dữ liệu có thẩm quyền.

## 25. TTL khi gộp lệnh: tránh thay đổi nghĩa nghiệp vụ

Một số thay đổi làm giảm lượt mạng nhưng cũng thay ngữ nghĩa:

| Trước tối ưu | “Tối ưu” sai | Rủi ro |
|---|---|---|
| `SET key value EX 60` | `MSET key value ...` | Mất TTL trên các key |
| `SET key value NX EX 300` | `MSET key value ...` | Bỏ điều kiện NX |
| `HSETNX key field value` | `HSET key field value` | Ghi đè khi field tồn tại |
| `INCR key` | `GET + SET` pipeline | Mất tính nguyên tử, race condition |
| `XADD stream * fields` | Gộp nhiều event thành một entry | Thay đổi event cardinality |
| `ZADD ... GT` | `ZADD` thông thường | Không còn điều kiện chỉ tăng score |

Đây là lỗi hiệu năng rất nguy hiểm: số command giảm nhưng logic correctness hỏng. Hãy ghi lại **contract của lệnh hiện tại** trước khi quyết định lệnh gộp thay thế.

## 26. Pipeline gặp lỗi lệnh: đọc đủ response và xác định phần đã thành công

Ví dụ batch:

~~~redis
SET lab:pipe:ok 1
LPUSH lab:pipe:ok x
INCR lab:pipe:ok
GET lab:pipe:ok
~~~

`LPUSH` vào một String có thể trả `WRONGTYPE`; những command khác vẫn có thể được thực thi theo thứ tự và trả reply riêng. Không suy rằng nếu một future lỗi thì cả pipeline đã bị rollback.

Ứng dụng cần:

- Biết **command nào** đã thành công, command nào lỗi.
- Xử lý kết quả từng future/response.
- Không trả “batch thành công” chỉ vì `flush`/`sync` hoàn tất.
- Có cơ chế reconciliation khi connection rớt trước khi nhận đủ reply.
- Giữ operation ID cho write quan trọng.

### Nếu server hoặc connection chết giữa batch

Không thể chắc chắn từ góc nhìn client command thứ `k` đã thực thi hay chưa nếu response bị mất. Retry cả batch có thể lặp `INCR`, `LPUSH` hoặc `XADD *`. Với write không idempotent, cần dedup hoặc nguồn state nghiệp vụ để xác định outcome.

## 27. Redis Cluster làm pipelining phức tạp hơn

Trong Redis Cluster, mỗi key ánh xạ tới một trong **16.384 hash slots**:

\[
\operatorname{slot}(key)=\operatorname{CRC16}(key)\bmod16384
\]

trừ khi key có hash tag hợp lệ `{...}`, khi đó Redis hash nội dung tag. Mỗi slot thuộc một primary.

### Ví dụ

~~~text
cache:product:1 -> slot S1 -> Primary A
cache:product:2 -> slot S2 -> Primary B
cache:product:3 -> slot S3 -> Primary C
~~~

Một pipeline gồm ba `GET` cần được **cluster-aware client** phân phối tới các node thích hợp. Không thể giả định một connection TCP tới A xử lý thành công cả ba lệnh mà không redirect.

### Bài học

- Pipelining thực sự được tổ chức trên **connection/node**.
- Một batch nhiều slot có thể bị chia nhỏ theo node; không có một thứ tự response toàn cục từ server.
- Lettuce/Jedis Cluster có thể duy trì mapping slot, nhưng cách queue/flush khác nhau theo API.
- Reshard/failover giữa batch có thể gây `MOVED`, `ASK`, timeout hoặc lỗi in-flight.
- Nhiều key trên cùng hash tag có thể được co-locate, nhưng tag quá rộng tạo hot slot.

## 28. CROSSSLOT và lệnh gộp nhiều key

Trong Redis Cluster, một lệnh:

~~~redis
MGET cart:{user42}:meta cart:{user99}:meta
~~~

có thể trả:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

nếu các key thuộc slot khác nhau. Muốn server xử lý một `MGET` nhiều key, thường cần cùng slot:

~~~redis
MGET cart:{user42}:meta cart:{user42}:prefs
~~~

**Đừng dùng cùng tag `{all}` cho toàn bộ dữ liệu chỉ để loại CROSSSLOT.** Điều đó dồn workload vào một slot/primary, phá mục tiêu scale ngang.

### Scatter/gather là một chiến lược client

Một cluster-aware client có thể có API hỗ trợ phân rã một số thao tác như MGET thành nhiều command theo slot rồi ghép kết quả. Đây là **nhiều network operations**, không phải lệnh server-side nguyên tử trên Cluster. Khi có race/failover, thời điểm đọc trên các primary có thể khác nhau.

## 29. MOVED, ASK và pipeline sau resharding

Khi slot owner thay đổi:

- `MOVED` báo client gửi đến owner phù hợp và cập nhật topology.
- `ASK` phục vụ redirect tạm khi key/slot đang migration; client phải tuân thủ semantics `ASKING`.

Với một pipeline dài, một số command có thể đã được gửi tới owner cũ. Client thư viện có thể hỗ trợ retry/redirect, nhưng không nên **giả định** mọi non-idempotent write đều được giao đúng một lần.

Checklist client:

1. Dùng cluster-aware connection/API.
2. Cập nhật topology theo sự kiện và/hoặc định kỳ.
3. Giới hạn batch, command timeouts và retry budget.
4. Không tự retry những `INCR`/`XADD` có unknown outcome nếu chưa có dedup.
5. Xem lỗi redirect trong metrics thay vì nuốt mọi exception.
6. Định tuyến đúng primary cho write và đúng consistency policy cho read.

## 30. Kết nối nhiều hay ít: RTT và connection pool

Pipelining cần một kết nối sẵn sàng nhận nhiều lệnh, không nhất thiết một connection cho mỗi request HTTP. Tạo kết nối TCP/TLS mới cho từng command thường làm tăng handshake/CPU và memory.

Tuy nhiên, **dồn mọi workload vào một connection duy nhất** có thể tạo queue dài, ảnh hưởng p99 hoặc gây head-of-line waiting khi command nặng. Cách đúng phụ thuộc client library và workload:

- Lettuce thường hỗ trợ chia sẻ một số stateful connections giữa threads nhờ mô hình async, với lưu ý về transaction hoặc manual flushing.
- Các trạng thái `MULTI`, `WATCH`, Pub/Sub, blocking commands và manual flush cần cách ly phù hợp.
- Jedis và các API pipeline đồng bộ có quy tắc thread-safety/pooling khác nhau.
- Cluster có connection đến nhiều nodes; giới hạn pool/connection count vẫn quan trọng.

**Không khẳng định nhiều connection luôn nhanh hơn**. Đo contention, server connected clients, p99, memory và số lệnh in-flight.

## 31. RESP và overhead encode/decode

Redis dùng RESP để truyền request/reply. Mỗi command và reply có framing gồm độ dài, loại dữ liệu và byte payload.

Ví dụ `GET key` vẫn cần biểu diễn trong protocol; pipeline nhiều GET chỉ giảm khoảng chờ, **không loại framing của từng command**.

Khi payload lớn, thời gian:

~~~text
Java serialize -> TLS encrypt -> TCP send -> Redis parse/process
      -> Redis serialize reply -> TCP -> TLS decrypt -> Java decode
~~~

có thể lớn hơn RTT. Một tối ưu mạng có thể chuyển bottleneck từ RTT sang:

- CPU mã hóa UTF-8/JSON.
- TLS overhead.
- Allocation/GC của JVM.
- Băng thông.
- Redis CPU hoặc output buffer.

Không chỉ so lệnh/giây mà bỏ qua CPU và memory của cả client.

## 32. Pipeline là kỹ thuật truyền lệnh, không phải Redis Pub/Sub hoặc Streams

Đừng nhầm thuật ngữ:

| Khái niệm | Chức năng |
|---|---|
| **Pipelining** | Gửi nhiều Redis commands không chờ từng response |
| **Redis Streams** | Data type cho chuỗi entry, hỗ trợ consumer group/ack |
| **Redis Pub/Sub** | Phát message realtime đến subscribers đang kết nối |
| **MULTI/EXEC** | Transaction Redis theo semantics server |
| **Lua/Functions** | Thực thi logic ở server với tính nguyên tử theo phạm vi phù hợp |
| **CLIENT TRACKING** | Hỗ trợ invalidation cho client-side caching |

Có thể pipeline nhiều `XADD`, `SADD` hoặc `GET`. Nhưng pipeline **không** tạo cơ chế durable queue, ack hoặc consumer group, cũng không bảo đảm phục hồi message như Streams.

## 33. Client-side caching: một cách khác để giảm network round trips

Nếu một Java service đọc nhiều lần cùng một key, local cache có thể tránh gửi GET tới Redis ở những lần sau. Redis có chức năng client-side caching/tracking ở những version phù hợp, có thể hỗ trợ thông báo invalidation.

Trade-off:

- Cache local giảm round trips ngay cả khi chỉ một GET mỗi request.
- Phải xử lý **stale data**, TTL local, tracking reconnect/invalidation loss và memory tại JVM.
- Pipeline tối ưu khi vẫn cần gửi nhiều command.
- Một cache local có thể gây sai logic nếu không có hợp đồng consistency phù hợp.

Đây là giải pháp bổ sung, không thay thế bài toán pipeline. Với dữ liệu cực nhạy về quyền truy cập, tiền hoặc trạng thái giao dịch, cần nguồn dữ liệu có thẩm quyền và quy tắc consistency cụ thể.

## 34. Thứ tự tối ưu: từ data model tới network pipeline

Một quy trình tối ưu nên đi theo thứ tự:

1. **Bỏ lệnh không cần thiết:** tránh GET lại những dữ liệu vừa có trong request hoặc response trước.
2. **Thiết kế data model:** gom field liên quan vào Hash hoặc object hợp lý, tránh N+1 queries.
3. **Chọn lệnh gộp:** MGET/HMGET/HSET multi-field/SADD/ZADD/DEL khi semantics phù hợp.
4. **Dùng lệnh server-side nguyên tử:** INCRBY, SET EX NX, Lua/Functions khi cần.
5. **Pipeline lệnh độc lập:** với giới hạn request/reply bytes và in-flight.
6. **Dùng cluster-aware routing** nếu Redis Cluster.
7. **Benchmark và giám sát** bottleneck mới sau tối ưu.

Ví dụ API cần `name`, `city`, `status` của một user:

~~~text
3 HGET tuần tự
    -> 1 HMGET
    -> 1 network round trip, ít framing, response vừa đủ.
~~~

Lúc này pipeline ba HGET có thể giúp, nhưng `HMGET` thường rõ ý nghĩa hơn và ít command hơn. Tuy nhiên, nếu cần ba Hash khác nhau trên cùng/different slot thì không thể gộp thành HMGET một key.

## 35. Benchmark: đo trước và sau trên workload giống nhau

Thiết kế tối thiểu:

| Trục | Cần giữ cố định |
|---|---|
| Dataset | Số key, kiểu dữ liệu, tỷ lệ cache hit, TTL |
| Payload | Size distribution, không chỉ mean |
| Mạng | RTT, jitter, bandwidth, TLS, vị trí client/Redis |
| Redis | Version, CPU, memory, persistence, topology |
| Client | Library/version, connection pool, concurrency, timeout |
| Tải | Requests/s, read/write mix, warm-up và thời gian đo |
| Output | p50/p95/p99, throughput, failures, bytes, CPU/RSS |

So ba phương án:

~~~text
A: 100 GET tuần tự
B: MGET 100 key (nếu cùng slot)
C: Pipeline 100 GET có bounded batching
~~~

Đừng so chạy tuần tự khi server lạnh với pipeline khi key đã warm cache. Hãy có **warm-up**, chạy nhiều lượt, đo độ biến động và giữ cùng input.

### redis-benchmark là công cụ hỗ trợ, không đại diện mọi API

`redis-benchmark` có các tùy chọn cho pipeline, concurrency, số request, data size và command. Nó giúp kiểm tra khả năng server trong điều kiện thử nghiệm, nhưng không thay thế benchmark Java end-to-end gồm JSON decoding, HTTP, GC và logic nghiệp vụ.

Ví dụ chỉ chạy trên Redis lab:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 100000 -c 50 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 100000 -c 50 -P 16
~~~

`-P 1` và `-P 16` chỉ khác về số command pipelined theo cấu hình benchmark, nhưng benchmark có thể tạo/ghi keys và tải đáng kể. Không chạy trên production hoặc Redis dùng chung vì nó có thể làm nhiễu latency và tiêu thụ tài nguyên.

## 36. Tại sao throughput cải thiện nhưng p99 có thể xấu hơn?

Ví dụ một service gộp mọi request trong 100 ms để flush một batch rất lớn:

~~~text
Request #1 đến lúc 0 ms
Request #2 đến lúc 30 ms
...
Batch được gửi lúc 100 ms
~~~

Request #1 đã **đợi 100 ms chỉ để được gửi tới Redis**, dù Redis/network có thể trả response sau vài mili giây. Ở tải cao, Redis hoặc JVM còn có thể bị burst:

- Buffer lớn làm memory/GC tăng.
- Redis phải xử lý các command liên tiếp, ảnh hưởng các request đến muộn.
- Một reply lớn có thể gây head-of-line waiting.
- Nếu timeout bao gồm thời gian chờ batch, một số request bị timeout trước khi thực sự gửi.

**Tối ưu throughput không đồng nghĩa tối ưu latency.** Chọn window/limits phù hợp SLA API và báo cáo cả **p99**, không chỉ số operations/s.

## 37. Java Lettuce: async commands có thể pipeline tự nhiên

Lettuce hỗ trợ API bất đồng bộ. Khi application **gửi nhiều command trước khi đợi bất kỳ future nào**, chúng có thể được ghi liên tiếp trên một connection, giảm các lượt chờ response. Đây là cách sử dụng phổ biến hơn việc gửi `GET` đồng bộ và gọi `get()` ngay sau từng command.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettuceNaturalPipelineDemo {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();
            List<RedisFuture<String>> futures = new ArrayList<>();

            // Dispatch tất cả GET trước khi chờ kết quả.
            for (int i = 0; i < 20; i++) {
                futures.add(async.get("lab:product:" + i));
            }

            // Bây giờ mới đọc các reply theo thứ tự tương ứng.
            for (int i = 0; i < futures.size(); i++) {
                String value = futures.get(i).get(2, TimeUnit.SECONDS);
                System.out.println(i + "=" + value);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Điều gì đang xảy ra?

`async.get(...)` trả ngay một `RedisFuture` mà không buộc code đợi Redis response trước khi gửi command kế tiếp. Lettuce quản lý mapping lệnh và response trên connection. Đoạn code trên không tạo một transaction; nếu một GET lỗi, những GET khác có thể thành công.

**Không dùng một list futures vô hạn.** Ví dụ chỉ có 20 command; production cần semaphore, batch limit và deadline. Nếu code gọi `futures.get(i).get(...)` ngay **trong vòng for tạo futures**, nó trở lại kiểu gửi tuần tự và mất nhiều lợi ích.

## 38. Java Lettuce: manual flush để kiểm soát thời điểm gửi batch

Lettuce cho phép điều khiển việc flush command trên connection. Chỉ sử dụng chế độ này khi connection được **sở hữu độc quyền trong khoảng batch**, không chia sẻ với request/threads khác đang chạy.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettuceManualFlushDemo {
    private static final int BATCH_COMMANDS = 50;

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();

            // Connection này không dùng chung với các tác vụ khác.
            connection.setAutoFlushCommands(false);
            try {
                List<RedisFuture<String>> pending = new ArrayList<>();

                for (int i = 0; i < BATCH_COMMANDS; i++) {
                    pending.add(async.get("lab:catalog:" + i));
                }

                // Flush tất cả commands đang chờ ở connection.
                connection.flushCommands();

                // Chỉ chờ futures sau khi đã flush.
                for (int i = 0; i < pending.size(); i++) {
                    String value =
                        pending.get(i).get(2, TimeUnit.SECONDS);
                    System.out.println(i + ": " + value);
                }
            } finally {
                // Không để connection ở trạng thái ngừng flush.
                connection.setAutoFlushCommands(true);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Các lỗi dễ mắc khi manual flush

1. Gọi `future.get()` trước khi `flushCommands()` → request chưa được gửi, có thể timeout/deadlock ở tầng ứng dụng.
2. Quên bật lại auto-flush khi exception → những request sau bị giữ lại.
3. Chia sẻ connection với HTTP requests khác → một luồng vô tình giữ lệnh của luồng khác hoặc flush sai boundary.
4. Cho phép pending futures tăng không giới hạn → JVM/Redis output buffers tăng.
5. Cho rằng `flushCommands` đồng nghĩa mọi command đã thực thi thành công → **sai**, phải đọc từng future.

**Lưu ý:** API và hành vi connection-flushing cần kiểm tra với Lettuce version cụ thể. Manual flush là một lựa chọn hiệu năng cần benchmark; gửi async liên tiếp với auto-flush mặc định có thể đã đủ tốt.

## 39. Java Jedis: dùng Pipeline cho nhóm GET

Jedis có API pipeline thường thấy trong các phiên bản tương thích:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

import java.util.ArrayList;
import java.util.List;

public final class JedisPipelineDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379);
             Pipeline pipeline = jedis.pipelined()) {

            List<Response<String>> replies = new ArrayList<>();

            for (int i = 0; i < 50; i++) {
                replies.add(pipeline.get("lab:catalog:" + i));
            }

            // Gửi batch và lấy responses theo cơ chế của Jedis.
            pipeline.sync();

            for (int i = 0; i < replies.size(); i++) {
                System.out.println(i + ": " + replies.get(i).get());
            }
        }
    }
}
~~~

Phân biệt:

- `Response<T>` đại diện kết quả tương ứng, không nhất thiết có value trước `sync()`.
- `pipeline.sync()` hoàn thành việc nhận batch theo client API, nhưng command có thể trả lỗi riêng; đừng mặc định mọi reply là thành công.
- Khi dùng Jedis pool/concurrency, không chia sẻ một `Jedis` instance/pipeline tùy ý giữa nhiều threads nếu API không hỗ trợ.
- Jedis Cluster và standalone có API/điều kiện pipeline khác nhau theo phiên bản; không copy nguyên mẫu standalone vào Cluster rồi giả định cross-slot batching được hỗ trợ.

## 40. Java: chia các GET thành batch hữu hạn

Một cách đơn giản hơn việc lưu tất cả futures của một triệu key là chia ra batch. Đoạn mã mô phỏng giữ một lượng nhỏ command in-flight tại một thời điểm:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class BoundedLettucePipelineDemo {
    private static final int MAX_COMMANDS = 64;

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();

            // Trong demo, mỗi vòng tối đa 64 command đang chờ.
            for (int base = 0; base < 256; base += MAX_COMMANDS) {
                List<RedisFuture<String>> batch =
                    new ArrayList<>(MAX_COMMANDS);

                int end = Math.min(base + MAX_COMMANDS, 256);
                for (int i = base; i < end; i++) {
                    batch.add(async.get("lab:catalog:" + i));
                }

                // Auto-flush mặc định. Đọc đủ từng future rồi mới mở batch sau.
                for (RedisFuture<String> future : batch) {
                    String result = future.get(2, TimeUnit.SECONDS);
                    // Consume/stream result, tránh giữ mọi value trong RAM.
                    if (result != null && result.length() > 100000) {
                        System.err.println("Unexpected large value");
                    }
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Đây mới là giới hạn theo số lệnh

Code giới hạn `MAX_COMMANDS`, **chưa tự giới hạn bytes reply**. Nếu mỗi key chứa vài MiB, 64 GET vẫn quá lớn. Trong production, cần giới hạn key/value schema, ước lượng reply bytes hoặc dùng kết quả đã biết kích thước để chia batch; hạn chế cả số batch song song. Có thể thêm `MAX_BATCH_AGE` khi gom lệnh từ nhiều request.

## 41. Java: một lỗi future không hủy toàn bộ batch

Với pipeline có lệnh ghi:

~~~java
// Pseudocode: phần kiểm tra kết quả
for (int i = 0; i < pending.size(); i++) {
    try {
        Object reply = pending.get(i).get(timeout, unit);
        recordSuccess(i, reply);
    } catch (Exception ex) {
        recordFailureOrUnknown(i, ex);
    }
}
~~~

Các hàm `recordSuccess` và `recordFailureOrUnknown` là hàm ứng dụng, không phải Lettuce API. Quan trọng là:

- **Error reply** của Redis đã được nhận khác với **client timeout** không rõ server đã thực thi hay chưa.
- Future thất bại không tự rollback các command khác.
- Một command không idempotent như `INCR`, `LPUSH`, `XADD *` không thể retry an toàn nếu outcome không rõ.
- Trong trường hợp kết quả nghiệp vụ quan trọng, dùng `operationId` và dedup/reconciliation từ nguồn có thẩm quyền.

Nếu batch có 100 write và connection đứt ở giữa, **không thể chỉ dựa vào số futures complete** để chứng minh trạng thái server đã thực hiện đúng 100/100. Một số command có thể đã chạy nhưng response chưa tới client.

## 42. Java Redis Cluster: kết nối đúng các primary

Với Redis Cluster, tạo client topology-aware và để thư viện phân phối command theo slot:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.async.RedisAdvancedClusterAsyncCommands;

import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettuceClusterAsyncDemo {
    public static void main(String[] args) throws Exception {
        RedisClusterClient client = RedisClusterClient.create(List.of(
            RedisURI.create("redis://127.0.0.1:7000"),
            RedisURI.create("redis://127.0.0.1:7001"),
            RedisURI.create("redis://127.0.0.1:7002")
        ));

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterAsyncCommands<String, String> async =
                connection.async();

            var a = async.get("lab:product:1");
            var b = async.get("lab:product:2");
            var c = async.get("lab:product:3");

            System.out.println(a.get(2, TimeUnit.SECONDS));
            System.out.println(b.get(2, TimeUnit.SECONDS));
            System.out.println(c.get(2, TimeUnit.SECONDS));
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Giới hạn ví dụ:** các seed ports chỉ đúng nếu lab Cluster đã được tạo, và chương trình cần cấu hình TLS/ACL, topology refresh, timeout và metrics khi triển khai thật. Ba GET có thể đi tới **ba primary khác nhau**; không hiểu chúng như một transaction hay một pipeline duy nhất trên một TCP connection. Redis Cluster client có thể nhận redirect trong lúc reshard/failover; cần xử lý timeout, retry và command semantics ở tầng nghiệp vụ.

## 43. Không dùng PING, INFO hoặc MONITOR để suy throughput ứng dụng

Một benchmark `PING` đo RTT tối thiểu của đường client/server cho reply nhỏ; nó không cho biết giá trị thực khi `MGET` trả 10 MiB hoặc Lua xử lý 100.000 elements.

Các lệnh quan sát hữu ích:

~~~redis
INFO stats
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 20
LATENCY LATEST
CLIENT LIST
~~~

Ý nghĩa:

| Công cụ | Cho biết |
|---|---|
| `INFO stats` | Ops/s và các counters server-level liên quan |
| `INFO commandstats` | CPU/statistics theo nhóm command, tùy version |
| `INFO clients` | Số client, buffers/blocked state tổng quan |
| `INFO memory` | Dataset/buffers/RSS và memory pressure |
| `SLOWLOG GET` | Thời gian thực thi command tại Redis theo điều kiện cấu hình |
| `LATENCY LATEST` | Những latency events được Redis ghi nhận |
| `CLIENT LIST` | Chi tiết client output/query buffer, idle và các thuộc tính khác |

**SLOWLOG không đo trọn RTT mạng hoặc latency Java**, vì nó tập trung thời gian thực thi command Redis và không bao gồm nhiều phần giao tiếp. `MONITOR` có thể tạo tải lớn/lộ dữ liệu khi ghi mọi command; không bật trên production chỉ để đo pipeline throughput.

## 44. Một tối ưu tốt phải giữ semantics kiểm thử được

Trước khi thay 100 lệnh bằng pipeline hoặc MGET, xác định:

- Kết quả có giữ nguyên thứ tự và đúng kiểu dữ liệu không?
- Key thiếu hoặc `WRONGTYPE` sẽ được ánh xạ thế nào?
- TTL/NX/XX/GT/LT có giữ semantics ban đầu không?
- Có cần atomicity hay isolation đối với client khác không?
- Nếu Redis Cluster, các key có cùng slot theo contract?
- Một command lỗi có ảnh hưởng trả API response như thế nào?
- Có thể replay an toàn sau unknown outcome không?
- Reply lớn có vượt `MAX_REPLY_BYTES` hoặc memory client không?

Viết regression tests cho **kết quả và tác dụng phụ**, không chỉ benchmark thời gian. Một tối ưu giảm 30% latency nhưng âm thầm mất TTL hoặc ghi lặp counter là một lỗi nghiệp vụ.

## 45. Case study: API danh sách 200 sản phẩm

Một endpoint lấy 200 product IDs từ database và cần thêm giá cache từ Redis.

**Thiết kế ban đầu:**

~~~text
for each product:
    redis.GET("cache:price:" + productId)
~~~

Nếu code dùng synchronous commands và chờ từng reply, có thể phát sinh **200 lần chờ RTT**.

**Phương án A – MGET:**

~~~text
redis.MGET(priceKey1, priceKey2, ..., priceKey200)
~~~

Phù hợp với Redis standalone hoặc nhóm key same-slot theo điều kiện Cluster. Nhưng response gồm **200 giá trị**, cần biết maximum value size.

**Phương án B – pipeline GET:**

~~~text
dispatch GET for up to 50 keys
await 50 replies
repeat 4 batches
~~~

Phù hợp khi client hỗ trợ pipelining theo node, cần phân nhóm key hoặc mỗi GET có kết quả/error độc lập. Trong Redis Cluster, cluster-aware client có thể phân phối GET theo slot.

**Phương án C – thiết kế lại dữ liệu:** nếu các giá cần đọc thường xuất hiện cùng nhau và business cho phép, giữ cache aggregate theo category hoặc một payload gọn hơn, song phải cân nhắc invalidation, kích thước value và hot key.

### Kết quả nên đo

- Số Redis commands/API.
- Tổng RTT waits/API.
- Response bytes/API.
- p95/p99 API latency.
- Cache hit ratio và load tăng khi misses.
- Bộ nhớ Redis/JVM trong lúc batch.

Không chọn chỉ bằng số command nhỏ nhất; nếu một MGET tạo reply 40 MiB trong khi endpoint chỉ cần 200 số nhỏ, có thể đang có vấn đề data model hoặc key/value encoding.

## 46. Case study: cập nhật Hash hồ sơ người dùng

Ứng dụng muốn cập nhật `name`, `city`, `locale` và `updatedAt` trong cùng Hash:

~~~redis
HSET profile:{42} name "An"
HSET profile:{42} city "Hue"
HSET profile:{42} locale "vi"
HSET profile:{42} updatedAt "2026-11-29T02:00:00Z"
~~~

Một cách hợp lý:

~~~redis
HSET profile:{42} name "An" city "Hue" locale "vi" updatedAt "2026-11-29T02:00:00Z"
~~~

Ở đây một lệnh gộp có lợi thế rõ:

- Giảm bốn command thành một.
- Giảm RTT và framing.
- Cập nhật các field theo semantics nguyên tử của **một HSET**.

Nhưng nếu cần **chỉ ghi khi version cũ khớp**, một `HSET` đơn lẻ chưa đủ cho optimistic concurrency control. Cần compare-and-set bằng Lua/Function hoặc transaction thích hợp thay vì chỉ gộp fields.

## 47. Case study: ingest 1.000 Redis Streams events

Một producer Java cần ghi 1.000 events vào Stream:

~~~redis
XADD lab:stream:events * kind created id 1
XADD lab:stream:events * kind created id 2
...
~~~

Nếu mỗi event phải giữ một Stream ID riêng, pipeline nhiều `XADD` có thể giảm RTT waits. Nhưng:

- Cần lưu **reply ID của từng event** cho producer.
- Không có transaction bao toàn bộ 1.000 events chỉ vì pipeline.
- Nếu connection lỗi giữa batch, một phần events có thể được ghi nhưng client không biết ID.
- Retry với `XADD *` có thể sinh event trùng; dùng event ID nghiệp vụ/idempotent producer hoặc durable outbox khi cần.
- Nếu queue quan trọng, cần xem AOF/replication/failover, consumer groups và retention riêng; pipeline không tăng durability.

**Chọn batch nhỏ và backpressure** nếu producer liên tục có tốc độ lớn hơn stream consumers có thể xử lý.

## 48. Case study: cleanup nhiều key cache lớn

Ứng dụng cần xóa 1.000 keys sau một đợt cập nhật catalog:

~~~text
for each key: DEL key
~~~

Có thể cân nhắc:

~~~redis
UNLINK cache:{tenant42}:a cache:{tenant42}:b cache:{tenant42}:c
~~~

khi keys cùng slot và Redis hỗ trợ. Với nhiều hash slots, chia theo slot và gửi các `UNLINK` qua cluster-aware client hoặc pipeline nhiều lệnh riêng. Lựa chọn `UNLINK` giúp giải phóng object memory qua cơ chế không đồng bộ ở tầng server, nhưng không miễn phí: Redis vẫn phải xử lý lookup/unlink và sau đó có CPU/memory reclaim.

### Cảnh báo

- Không giữ hàng trăm nghìn keys trong một request/response không giới hạn.
- Không dùng `KEYS cache:*` trên production lớn rồi nạp tất cả vào RAM để tạo batch.
- Nếu phải duyệt, cân nhắc `SCAN` với cursor và tiến độ hữu hạn.
- Với cache invalidation business, có thể dùng versioned key namespace hoặc TTL thay vì quét/xóa toàn bộ.

## 49. Phương pháp ra quyết định: gộp, pipeline hay không tối ưu?

Nếu command hiện tại có biến thể nhận nhiều field/member cùng semantics, ưu tiên **lệnh gộp**. Nếu nhiều command độc lập phải được gửi tới cùng Redis hoặc nhiều slot qua client-aware, cân nhắc **pipeline**. Nếu logic phải nguyên tử, ưu tiên **command server-side đã có**, rồi cân nhắc Lua/Function hoặc transaction. Nếu response quá lớn, ưu tiên **giảm dữ liệu trả về**. Nếu phần lớn request đọc lại cùng key, cân nhắc **cache local** với consistency policy rõ.

### Ví dụ chọn nhanh

| Bài toán | Lựa chọn thường hợp lý | Điều kiện phải kiểm chứng |
|---|---|---|
| Đọc 10 field cùng một Hash | `HMGET` | Field thiếu, kích thước reply |
| Ghi 6 field của một Hash | `HSET` nhiều field | Cần điều kiện version không? |
| Đọc 100 String keys độc lập | `MGET` hoặc pipeline GET | Cluster slots, reply bytes, nulls |
| Ghi nhiều String + TTL riêng | Pipeline `SET ... EX` | Không dùng MSET nếu mất TTL |
| Tăng 100 counters khác key | Pipeline `INCR` | Retry/idempotency |
| Tăng một counter rồi đặt TTL nếu mới | Lua hoặc giải pháp atomic phù hợp | Cluster slot, execution time |
| Xóa nhiều keys lớn | `UNLINK` gộp hoặc pipeline | Slots, memory reclaim, traffic |
| Duyệt một triệu Hash fields | `HSCAN`/phân trang | Cursor, duplicates, time budget |
| Đọc một hot key rất thường xuyên | Local cache/tracking | Invalidation, stale read |

## 50. Thực hành A — tìm nút thắt RTT trước khi tối ưu

Giả sử:

~~~text
N = 150 GET tuần tự
RTT = 5 ms
Redis processing = 0,04 ms/GET
~~~

**Câu hỏi:** phần chờ RTT tuần tự gần đúng là bao nhiêu? Nếu pipeline ideal một batch, còn bao nhiêu RTT?

**Đáp án:**

\[
150\times5=750\text{ ms RTT tuần tự}.
\]

Pipeline một batch lý tưởng giảm số lượt chờ từ 150 xuống xấp xỉ 1, nhưng server vẫn xử lý 150 GET và phải truyền đủ reply. Không tuyên bố latency thực tế chắc còn đúng 5 ms.

## 51. Thực hành B — MGET và null handling

Trên Redis lab:

~~~redis
SET lab:perf:mget:1 "alpha"
SET lab:perf:mget:2 "beta"
DEL lab:perf:mget:3
MGET lab:perf:mget:1 lab:perf:mget:3 lab:perf:mget:2
~~~

**Câu hỏi:** thứ tự kết quả tương ứng key nào?

**Đáp án:** kết quả theo thứ tự input: `"alpha"`, nil, `"beta"`. Java phải ghép index với key ban đầu; không loại nil trước rồi ghép theo vị trí vì sẽ gán nhầm dữ liệu.

## 52. Thực hành C — HMGET hay HGETALL?

Trên Redis lab:

~~~redis
HSET lab:perf:user42 name "An" city "Hue" role "viewer" locale "vi"
HMGET lab:perf:user42 name locale
HGETALL lab:perf:user42
~~~

**Câu hỏi:** nếu Hash có thêm 100.000 fields, API chỉ cần `name` và `locale` thì dùng gì?

**Đáp án:** `HMGET` cho đúng hai field. `HGETALL` là một RTT nhưng trả mọi field, có thể tạo response và bộ nhớ JVM rất lớn.

## 53. Thực hành D — MSET làm mất semantics TTL

~~~redis
SET lab:perf:ttl:a old EX 60
TTL lab:perf:ttl:a
MSET lab:perf:ttl:a new lab:perf:ttl:b value
TTL lab:perf:ttl:a
~~~

**Câu hỏi:** TTL của key `a` có còn 60 giây không?

**Đáp án:** không nên kỳ vọng nó được giữ: `MSET` ghi đè String theo semantics có thể gỡ TTL hiện tại. Nếu nghiệp vụ cần expiry, dùng `SET ... EX` riêng rồi pipeline hoặc chọn cấu trúc khác; nếu cần giữ TTL trên overwrite, xem tùy chọn `KEEPTTL` của `SET` theo phiên bản.

## 54. Thực hành E — so sánh pipeline và transaction

Trên lab:

~~~redis
SET lab:perf:count 0
INCR lab:perf:count
INCR lab:perf:count
GET lab:perf:count
~~~

Giả sử bốn lệnh được gửi pipeline. **Câu hỏi:** cả batch có nguyên tử theo nghĩa `MULTI/EXEC` không?

**Đáp án:** không. Pipeline chỉ giảm chờ network. Redis giữ nguyên tử ở cấp command; client khác có thể xen giữa các command. Muốn một nhóm lệnh không bị xen command khác theo semantics Redis thì dùng transaction hoặc script phù hợp. Redis transaction vẫn không có rollback runtime errors kiểu SQL.

## 55. Thực hành F — một lệnh lỗi giữa pipeline

~~~redis
SET lab:perf:wrongtype 42
LPUSH lab:perf:wrongtype x
INCR lab:perf:wrongtype
GET lab:perf:wrongtype
~~~

**Câu hỏi:** vì sao không được chỉ kiểm tra reply cuối?

**Đáp án:** `LPUSH` trên String có thể trả `WRONGTYPE`, nhưng những command khác có thể thành công. Pipeline không rollback; ứng dụng phải kiểm tra từng reply/future và có quy tắc quyết định trạng thái batch nếu có lỗi một phần.

## 56. Thực hành G — sizing reply bytes

Một batch có:

~~~text
300 GET
Giá trị tối đa theo schema: 24 KiB/value
Giới hạn reply payload đề xuất: 4 MiB
~~~

Ước lượng worst-case:

\[
300\times24\ \mathrm{KiB}=7200\ \mathrm{KiB}\approx7.03\ \mathrm{MiB}.
\]

**Câu hỏi:** batch 300 lệnh có thỏa budget reply 4 MiB không?

**Đáp án:** không. Nếu dùng upper bound 24 KiB, số GET tối đa theo payload budget gần:

\[
\left\lfloor\frac{4096}{24}\right\rfloor=170.
\]

Con số 170 **chưa trừ RESP framing, key metadata ở JVM và safety margin**, nên giới hạn vận hành nên nhỏ hơn. Nếu client không biết value size tối đa, cần biện pháp khác để kiểm soát response.

## 57. Thực hành H — dùng redis-benchmark trong lab

Chỉ trên Redis lab riêng:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 50000 -c 20 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 50000 -c 20 -P 8
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 50000 -c 20 -P 32
~~~

**Bài tập:** ghi lại throughput và các thống kê latency do benchmark trả, cùng CPU/RAM và phiên bản Redis. Có phải `-P 32` luôn nhanh nhất ở p99?

**Đáp án:** không có cam kết đó. Khi số in-flight lớn, buffer/queue, server/network contention có thể khiến tail latency xấu hơn. Phải kết luận từ kết quả đo trên workload và hạ tầng cụ thể, không từ một giá trị `-P`.

## 58. Thực hành I — Redis Cluster và CROSSSLOT

Trong Redis Cluster lab:

~~~redis
CLUSTER KEYSLOT cart:{42}:meta
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{99}:meta
~~~

Thử:

~~~redis
MGET cart:{42}:meta cart:{99}:meta
~~~

**Câu hỏi:** khi hai slot khác nhau, server trả gì? Sửa sao nếu cần thao tác atomic nhiều key?

**Đáp án:** server có thể trả `CROSSSLOT`. Cần thiết kế key cùng hash tag đúng thực thể, ví dụ `cart:{42}:meta` và `cart:{42}:items`, hoặc thay đổi kiến trúc nghiệp vụ. Không dùng tag `{all}` cho toàn bộ user chỉ vì muốn MGET.

## 59. Thực hành J — timeout và nguy cơ double increment

~~~text
Java gửi pipeline gồm INCR counter:payments.
Redis đã thực thi INCR.
Connection rớt trước khi nhận reply.
Java tự retry cả batch.
~~~

**Câu hỏi:** kết quả có thể bị tăng hai lần không?

**Đáp án:** có. Nếu command đầu đã thực thi và trạng thái đó còn, retry có thể tăng thêm lần nữa. Dùng idempotency key và một bước update có điều kiện được đảm bảo nguyên tử theo phạm vi cần thiết, hoặc đối soát nguồn dữ liệu có thẩm quyền trước khi retry.

## 60. Thực hành K — một lệnh gộp to hơn có chắc tốt hơn?

Hai phương án:

~~~text
A: HGETALL huge:hash -> trả 50 MiB
B: HMGET huge:hash fieldA fieldB -> trả 8 KiB
~~~

**Câu hỏi:** dù cả hai đều một RTT, tại sao B có thể tốt hơn?

**Đáp án:** lượng byte truyền và thao tác phía server/JVM nhỏ hơn rất nhiều. Bài toán tối ưu phải đo bytes, CPU, GC và p99 chứ không chỉ command count.

## 61. Thực hành L — chọn batch cho API có deadline

API có SLA p99 100 ms; chỉ phần Redis được ngân sách 25 ms. Một batcher đợi đủ 200 lệnh, và khi traffic thấp lệnh đầu tiên phải đợi 80 ms mới được flush.

**Câu hỏi:** tăng throughput có bù được vi phạm latency budget không?

**Đáp án:** không theo hợp đồng API đã cho. Cần `MAX_BATCH_AGE` nhỏ hơn ngân sách latency còn lại, đồng thời đặt giới hạn commands/request/reply bytes. Khi traffic thấp, flush batch nhỏ để không bắt một request đơn lẻ chờ tích lũy nhiều command.

## 62. Thực hành M — chọn giải pháp theo semantics

Chọn lựa chọn thích hợp:

| Nhiệm vụ | Cách làm |
|---|---|
| 4 field cùng Hash | `HMGET` |
| 10 key String đọc độc lập trong Redis standalone | `MGET` hoặc pipeline GET |
| 1.000 event phải giữ 1.000 Stream IDs | Bounded pipeline `XADD` với dedup/recovery |
| Ghi String có TTL riêng mỗi key | Pipeline nhiều `SET ... EX` |
| Kiểm tra rồi giảm balance nếu đủ | Lua/Function/transaction phù hợp, không GET+SET pipeline |
| Xóa nhiều key lớn cùng slot | `UNLINK` gộp hoặc pipeline có giới hạn |
| Đọc 2 field trong Hash rất lớn | `HMGET`, không `HGETALL` |

**Bài học:** tối ưu hiệu năng đúng phải **giữ nguyên logic dữ liệu, atomicity và TTL**.

## 63. Các lỗi tối ưu hóa thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| `future.get()` sau từng `async.get()` | Vẫn chờ RTT tuần tự | Dispatch nhiều lệnh trước khi await |
| Gửi pipeline không giới hạn | Server/client buffer OOM | Bounded commands/bytes/in-flight |
| Không đặt max batch age | Request traffic thấp bị chờ lâu | Time-based flush |
| Dùng `HGETALL` chỉ để đọc 2 fields | Reply quá lớn | `HMGET` |
| Dùng MSET thay SET EX | Thay đổi TTL semantics | Giữ `SET EX` và pipeline |
| Dùng MGET đa-slot trên Cluster | `CROSSSLOT` hoặc phải scatter/gather | Co-location đúng hoặc cluster-aware commands |
| Gắn tag `{all}` cho mọi key | Hot slot, mất sharding | Hash tag theo entity/nhóm thực cần atomic |
| Coi pipeline như transaction | Race và lỗi một phần | Command nguyên tử / MULTI/EXEC / Lua |
| Coi flush thành công là lệnh thành công | Bỏ qua error replies | Đọc từng future/Response |
| Retry batch sau timeout mà không kiểm tra | Double INCR/XADD/LPUSH | Idempotency/reconciliation |
| Chia sẻ manual-flush connection tùy ý | Giữ/chậm lệnh của request khác | Connection ownership rõ |
| Pipelining các command blocking | Cản trở throughput/ordering | Connection riêng cho blocking workloads |
| Benchmark `-P` nhưng không đo p99 | Tối ưu throughput, tăng latency | Đo SLA end-to-end |
| Chỉ xem Redis CPU | Bỏ qua JVM/TLS/network/GC | Quan sát cả client và server |
| Tăng connection pool vô hạn | Tăng memory và contention | Bounded pool, thử tải |
| Coi replicas tăng write throughput một slot | Sai mô hình replication | Shard/partition theo Cluster và constraints |

## 64. Checklist trước khi triển khai vào production

- [ ] Có baseline p50/p95/p99 latency và throughput của API chưa?
- [ ] Có đo RTT, network bytes, Redis CPU, JVM heap và GC không?
- [ ] Đã bỏ các lệnh trùng/không cần thiết và N+1 queries chưa?
- [ ] Đã ưu tiên command gộp phù hợp semantics như `MGET`/`HMGET`/`HSET`?
- [ ] Đã kiểm chứng TTL, NX/XX, ordering và atomicity sau tối ưu chưa?
- [ ] Pipeline chỉ dùng cho các lệnh có thể gửi trước khi cần reply?
- [ ] Có giới hạn commands/request bytes/reply bytes trên mỗi batch?
- [ ] Có giới hạn in-flight batches, pool size và max batch age?
- [ ] Có phương án khi value lớn vượt ngân sách của một command không?
- [ ] Có backpressure và timeout propagation khi Redis quá tải không?
- [ ] Đã phân loại lỗi command với connection timeout unknown outcome chưa?
- [ ] Mọi retry write không idempotent đều có dedup/reconciliation?
- [ ] Với manual flush, connection được sở hữu riêng và luôn bật lại auto-flush?
- [ ] Với Jedis, pipeline/connection có được dùng đúng thread-safety không?
- [ ] Với Redis Cluster, client có slot routing và topology refresh?
- [ ] Các lệnh multi-key có đáp ứng same-slot constraint?
- [ ] Có tránh một hash tag quá rộng gây hot slot?
- [ ] Đã kiểm tra p99 trong tình huống traffic thấp và traffic burst?
- [ ] Có theo dõi Redis output buffers, memory và client queues?
- [ ] Có kịch bản ngắt kết nối/failover để kiểm thử partial success?
- [ ] Có benchmark cùng dataset và payload distribution trước/sau?
- [ ] Có rollback/feature flag khi throughput tăng nhưng error/latency xấu?
- [ ] Các bài benchmark chỉ chạy trên Redis lab hoặc môi trường được phép?

## 65. Tổng kết

Khi Java thao tác với Redis qua mạng, độ trễ không chỉ nằm ở tốc độ xử lý từng command trong RAM. **Số lượt chờ RTT** có thể trở thành thành phần chủ đạo nếu ứng dụng gửi hàng trăm GET/HGET/SET tuần tự. Hai công cụ chính là **lệnh gộp** và **pipelining**. Lệnh gộp như `MGET`, `HMGET`, `HSET` nhiều field, `SADD`, `ZADD` hay `UNLINK` nhiều key có thể giảm cả số command lẫn số round trip. Pipeline cho phép nhiều command độc lập được gửi trước khi chờ reply, giảm chờ mạng nhưng **không** biến batch thành transaction hay giảm số command logic.

Để tối ưu an toàn, phải bảo toàn semantics `TTL/NX/XX`, atomicity, thứ tự reply, giới hạn Redis Cluster hash slot và đặc biệt là **xử lý lỗi một phần**. Một pipeline bị timeout có thể đã thực thi một số write dù client chưa nhận reply; không được retry `INCR`, `XADD *` hoặc các side effects khác khi chưa có idempotency/reconciliation. Java Lettuce async/manual flush và Jedis Pipeline hỗ trợ thực thi hiệu quả, nhưng cần giới hạn số lệnh, request/reply bytes, in-flight futures và thời gian chờ batch.

**Nguyên tắc thực hành:** sửa N+1, chọn đúng lệnh gộp, pipeline với batch hữu hạn, giảm dữ liệu trả về, dùng cluster-aware client nếu cần, sau đó benchmark **cả throughput lẫn p95/p99, RAM, network và lỗi**. Tối ưu thực sự không phải “ít command nhất”, mà là **lấy đúng dữ liệu, đúng tính nhất quán, với chi phí và độ trễ phù hợp SLA**.

## Tài liệu tham khảo

- [Redis — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — cơ chế giảm RTT, batch và giới hạn bộ nhớ.
- [Redis — MGET](https://redis.io/docs/latest/commands/mget/) và [MSET](https://redis.io/docs/latest/commands/mset/) — thao tác nhóm String keys.
- [Redis — HMGET](https://redis.io/docs/latest/commands/hmget/) và [HSET](https://redis.io/docs/latest/commands/hset/) — thao tác Hash nhiều fields.
- [Redis — MULTI](https://redis.io/docs/latest/commands/multi/) và [EXEC](https://redis.io/docs/latest/commands/exec/) — transaction Redis.
- [Redis — Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — logic server-side và atomicity.
- [Redis — Cluster scaling](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — hash slots, redirects và multi-key constraints.
- [Redis — redis-benchmark](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) — thực hành đo throughput/latency.
- [Lettuce — Pipelining and command flushing](https://redis.github.io/lettuce/advanced-usage/) — tham khảo việc sử dụng async/manual flush theo phiên bản.
