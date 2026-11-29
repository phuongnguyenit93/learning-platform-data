# Chia lô theo số lệnh, kích thước và bộ nhớ máy khách

## 1. Bài toán: pipeline giúp nhanh hơn nhưng batch quá lớn gây quá tải

Trong Redis, nhiều thao tác như `GET`, `SET`, `HGET`, `HSET`, `INCR` và `EXPIRE` có thời gian thực thi rất ngắn. Tuy nhiên, ứng dụng Java kết nối tới Redis qua TCP vẫn phải trả chi phí gửi yêu cầu, nhận phản hồi, lịch trình thread và độ trễ mạng. Nếu mỗi request HTTP phải lần lượt gửi hàng trăm lệnh Redis rồi đợi từng phản hồi, tổng thời gian có thể bị chi phối bởi **round-trip time (RTT)**, ngay cả khi Redis xử lý từng lệnh rất nhanh.

**Pipelining** cho phép ứng dụng phát nhiều lệnh liên tục trên một kết nối mà **không cần chờ phản hồi của từng lệnh trước khi gửi lệnh tiếp theo**. Redis đọc, thực thi và trả phản hồi theo giao thức, còn client ghép phản hồi với lời gọi tương ứng.

Tưởng tượng dịch vụ cần đọc trạng thái của 200 khóa cache:

~~~text
Không pipeline:
    GET k1 -> đợi -> GET k2 -> đợi -> ... -> GET k200 -> đợi

Có pipeline:
    gửi GET k1, GET k2, ..., GET k200
    nhận và xử lý 200 kết quả
~~~

Batch quá nhỏ không tận dụng được lợi ích giảm round trip. Batch quá lớn lại có thể làm:

- Tăng bộ nhớ request/response mà **client Java** đang giữ.
- Tăng bộ nhớ **output buffer** của kết nối phía Redis, đặc biệt khi client đọc phản hồi chậm.
- Tạo đỉnh lưu lượng mạng, độ trễ p95/p99 và áp lực garbage collector.
- Kéo dài thời gian từ lúc một lệnh được enqueue đến khi ứng dụng xử lý kết quả.
- Tạo hàng đợi không có giới hạn khi producer nhanh hơn Redis hoặc nhanh hơn bên đọc phản hồi.
- Khi gặp timeout, khiến trạng thái hoàn tất của nhiều lệnh khó xác định.

Vì vậy, bài học thuộc chương *Pipeline và cache máy khách* tập trung vào **cách chia batch bằng ngân sách số lệnh, tổng byte và bộ nhớ đang sử dụng**, thay vì áp dụng một con số kiểu “luôn pipeline 1.000 lệnh”.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích pipelining và phân biệt nó với `MULTI/EXEC`, `MGET` và Lua.
2. Ước tính kích thước request/response Redis, kể cả chi phí giao thức.
3. Đặt ba ngưỡng độc lập: **số lệnh**, **số byte dự kiến** và **số batch đang in-flight**.
4. Lập ngân sách heap/direct memory của Java và output buffer phía Redis.
5. Thiết kế producer–consumer có **backpressure** và bounded concurrency.
6. Sử dụng Lettuce để gửi batch an toàn, xử lý từng kết quả và lỗi.
7. Đo benchmark, xác định điểm tối ưu throughput–latency–memory và xử lý Redis Cluster.

## 2. Pipelining là phương thức gửi lệnh, không phải kiểu dữ liệu Redis

Không có một lệnh Redis đặc biệt tên `PIPELINE`. Client thực hiện pipelining bằng cách **không đợi response của lệnh trước mới gửi lệnh sau** trên kết nối hỗ trợ.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis
    J->>R: GET key:A
    J->>R: GET key:B
    J->>R: HGET user:7 name
    J->>R: INCR counter:reads
    Note over R: Xử lý lần lượt những lệnh nhận được
    R-->>J: reply của GET A
    R-->>J: reply của GET B
    R-->>J: reply của HGET
    R-->>J: reply của INCR
~~~

### Những điều được bảo đảm và không được bảo đảm

- Trên **một kết nối Redis đến cùng server**, phản hồi tuân theo thứ tự lệnh trên kết nối; client tương quan kết quả theo thứ tự hoặc future tương ứng.
- Redis vẫn thực thi các lệnh theo ngữ nghĩa bình thường của từng lệnh.
- Pipeline **không tự tạo transaction** và không bảo đảm một nhóm lệnh không bị lệnh từ client khác xen vào.
- Pipeline **không tự retry an toàn** nếu kết nối đứt giữa chừng.
- Pipeline không tự làm giảm số byte kết quả của `GET`, không tự nén JSON và không tự thêm TTL.
- Một số client đã hỗ trợ gửi bất đồng bộ và ghi chung vào socket, nên cần phân biệt **lập lịch async** với **cố ý điều khiển kích thước batch/flush**.

Pipelining thích hợp khi các lệnh **độc lập** hoặc khi ứng dụng đã xác định cách xử lý các phụ thuộc. Nếu lệnh thứ hai phải nhận giá trị trả từ lệnh thứ nhất để quyết định tham số, bạn không thể gửi đồng thời cả hai mà không thay đổi cách tổ chức logic.

## 3. Vì sao giảm RTT giúp throughput tăng?

Giả sử một kết nối tới Redis có RTT khoảng `2 ms`. Nếu ứng dụng làm tuần tự 100 lệnh và đợi mỗi lần:

\[
T_{\mathrm{sequential}} \gtrsim 100\times 2\text{ ms}=200\text{ ms}.
\]

Đây chỉ là **cận minh họa** bỏ qua thời gian xử lý, encoding, hàng đợi và truyền payload. Nếu gửi 100 lệnh vào một pipeline, nhiều vòng chờ phản hồi có thể được gộp, nên tổng thời gian thực tế **có thể thấp hơn đáng kể**.

Tuy nhiên, không đúng nếu khẳng định:

\[
T_{\mathrm{pipeline}}=RTT
\]

cho mọi workload. Redis vẫn phải thực thi các lệnh, serialize kết quả, gửi byte qua mạng và Java phải tiêu thụ chúng. Với 100 lệnh đọc mỗi lệnh trả vài MiB, băng thông và bộ nhớ có thể là nút thắt lớn hơn RTT.

### Ba giai đoạn trong một batch

~~~text
Tổng thời gian batch =
    thời gian xếp/gửi request
  + thời gian Redis nhận/xử lý/ghi response
  + thời gian client nhận/giải mã/tiêu thụ response
~~~

Các giai đoạn có thể chồng lấn nhau nhờ TCP và event loop; đừng cộng máy móc ba đại lượng rồi coi đó là công thức benchmark chính xác.

Mục tiêu tối ưu là **giảm overhead chờ không cần thiết** nhưng vẫn giữ đủ không gian cho Redis, network và JVM phục vụ những yêu cầu khác.

## 4. Ba chiều ngân sách của một batch

Một cách thiết kế đáng tin cậy là dùng đồng thời ba ràng buộc:

\[
B_{\mathrm{commands}}\le C_{\max},
\]

\[
B_{\mathrm{requestBytes}}+B_{\mathrm{replyBytes,estimated}}
\le S_{\max},
\]

\[
M_{\mathrm{inflight}}\le M_{\mathrm{budget}}.
\]

Trong đó:

- `Cmax`: số lệnh tối đa trong một batch.
- `Smax`: ngân sách byte của batch hoặc ngân sách riêng cho request/reply.
- `Mbudget`: phần RAM tối đa mà ứng dụng cho phép pipeline/response đang in-flight giữ.

**Không có một giá trị cố định đúng cho mọi ứng dụng.** 50 `GET` trả 1 byte, 50 `GET` trả 2 MiB, và 50 `SET` với payload 1 KiB là ba workload rất khác nhau, dù đều là “batch 50 lệnh”.

### So sánh ba kiểu workload

| Batch | Request phía client | Reply Redis | Rủi ro chính |
|---|---|---|---|
| 100 `INCR` key ngắn | Nhỏ | 100 integer reply nhỏ | RTT, tần suất và ordering |
| 100 `SET` mỗi value 8 KiB | Khoảng 800 KiB payload ghi | 100 status reply nhỏ | Request buffer, network uplink |
| 100 `GET` mỗi value 8 KiB | Khá nhỏ | Khoảng 800 KiB payload đọc | Server output buffer, heap/client inbound |
| 100 `GET` mỗi value 2 MiB | Khá nhỏ | Khoảng 200 MiB payload đọc | OOM, GC, network, client timeout |
| 100 `HGETALL` Hash không giới hạn field | Nhỏ | Có thể rất lớn và khó đo trước | Response phình lớn khó dự đoán |

Ngân sách số lệnh là **cần**, nhưng thường **không đủ** nếu giá trị có kích thước rất khác nhau.

## 5. Giới hạn theo số lệnh: dễ làm nhưng dễ hiểu nhầm

Một batch theo số lệnh đơn giản:

~~~text
for mỗi key:
    enqueue GET key
    nếu đã đủ 64 lệnh:
        flush
        nhận kết quả, giải phóng bộ nhớ
~~~

Ưu điểm:

- Dễ triển khai, dễ quan sát số lệnh mỗi batch.
- Phù hợp với nhiều thao tác có request/reply kích thước tương đối đồng đều.
- Dễ tạo mốc thử nghiệm như 1, 8, 32, 64, 128, 256.

Hạn chế:

- Một lệnh `GET` có thể trả String rất lớn.
- Một `MGET` có thể đọc nhiều key trong **một lệnh**.
- Một `HGETALL` hoặc `LRANGE 0 -1` có thể trả hàng nghìn field/member.
- Nếu người dùng được điều khiển payload, số lệnh cố định không kiểm soát byte phản hồi.
- Nhiều batch song song vẫn có thể vượt ngân sách RAM dù mỗi batch nhỏ.

Tài liệu Redis thường nêu mức batch hàng nghìn lệnh khi **phản hồi nhỏ và workload đã đo kiểm** là ví dụ hiệu quả; đó không phải một ngưỡng RAM an toàn phổ quát để dùng mặc định với mọi GET.

### Nguyên tắc thiết kế

Giới hạn theo **commands count** nên là một hàng rào cứng, nhưng cần ghép thêm **estimated bytes** và **in-flight batches**.

## 6. Giới hạn theo byte: cần tính cả request lẫn reply

Redis dùng giao thức RESP. Với RESP2, một lệnh ví dụ:

~~~redis
GET lab:cache:item:42
~~~

được biểu diễn về bản chất như một mảng các bulk string, với header độ dài và các ký tự CRLF:

~~~text
*2\r\n
$3\r\n
GET\r\n
$17\r\n
lab:cache:item:42\r\n
~~~

Số `17` ở đây chỉ là ví dụ theo byte UTF-8 của tên key được sử dụng; khi tự kiểm tra request phải **tính đúng độ dài thực**. Ký hiệu `\r\n` minh họa hai byte CR và LF, không phải bốn ký tự literal trong luồng TCP.

### Vì sao phải tính byte UTF-8?

~~~text
key="user:1"                  -> ký tự ASCII, một ký tự thường một byte
key="sản-phẩm:điện-thoại"     -> nhiều ký tự Unicode chiếm nhiều byte UTF-8
~~~

Độ dài String trong Java (`String.length()`) không nhất thiết là số byte truyền qua socket. Nếu dùng tên key và giá trị Unicode, phải tính byte bằng `getBytes(StandardCharsets.UTF_8).length` hoặc qua serializer/codec thực tế.

### Request và response có kích thước độc lập

`SET key <value-large>`: request lớn, reply thường nhỏ.

`GET key`: request nhỏ, reply có thể rất lớn.

`HGETALL key`: request rất nhỏ nhưng số lượng field/value trả có thể tăng mạnh.

Vì vậy cần hai ngân sách:

\[
S_{\mathrm{req}}\le S_{\mathrm{req,max}},
\qquad
S_{\mathrm{reply,est}}\le S_{\mathrm{reply,max}}.
\]

Không nên chỉ giới hạn số byte **yêu cầu outbound** rồi coi chiều inbound an toàn.

## 7. Tính gần đúng kích thước RESP để dự toán

Với một bulk string `v` có `L` byte trong RESP2, phần giao thức có dạng:

~~~text
$<L>\r\n
<L byte payload>\r\n
~~~

Tổng byte gần bằng:

\[
L+\operatorname{digits}(L)+5.
\]

Với array response, còn cần phần header array; với số nguyên, status hoặc error, kích thước khác bulk string.

Ví dụ:

~~~text
GET k -> value 4096 byte
Reply bulk string xấp xỉ:
  4096 byte payload
 +   4 chữ số của 4096
 +   5 byte gồm "$", CRLF và CRLF
 = 4105 byte
~~~

Nếu batch có 100 giá trị đều 4 KiB, payload reply và framing đã trên **400 KiB**; chưa tính Netty/Java object hoặc String được decode.

### RESP2 và RESP3

Redis có RESP2 và RESP3 với các loại phản hồi/phần framing khác nhau. Một số giá trị có thể dùng Null, Array, Map, Set hoặc dạng phù hợp, và client giải mã chúng thành Java objects. **Công thức trên chỉ để ước lượng một bulk string RESP2**, không phải chuẩn đo đủ mọi kết quả của RESP3.

Hệ thống có thể chọn RESP2/RESP3 theo client và yêu cầu như client-side caching/tracking. Cần đo **byte wire thực tế** hoặc response size trong benchmark để hiệu chỉnh ước lượng.

## 8. Response có thể lớn hơn dữ liệu trong Redis như thế nào?

Một value 1 KiB trên Redis không có nghĩa Java giữ đúng 1 KiB:

- RESP có header/framing.
- Network library có thể giữ ByteBuf hoặc vùng nhận tạm thời.
- Decoder có thể tạo `String` và Java object.
- Response future/promise giữ tham chiếu tới kết quả cho đến khi được tiêu thụ và giải phóng.
- Ứng dụng có thể tạo thêm bản sao khi parse JSON, log hoặc đưa vào DTO.
- GC không nhất thiết thu hồi ngay byte[]/String sau khi logic nghiệp vụ đã xong.

Ví dụ `GET` 100 giá trị 1 MiB có thể đồng thời tạo:

~~~text
100 MiB dữ liệu phản hồi trên wire
+ socket / Netty buffers
+ Java Strings hoặc byte arrays
+ JSON parse objects
+ references từ futures / collections
~~~

**Không dùng phép nhân payload với một hằng số “overhead 2x” như định luật.** Overhead phụ thuộc codec, JDK, thư viện, workload và cách giữ object. Hãy lấy con số từ profiling thực.

### Hạn chế giữ toàn bộ kết quả trong List

Nếu code Java:

~~~text
List<Future<String>> all = enqueue 1_000_000 GET
await all
process all result Strings
~~~

thì dù network có thể gửi lệnh nhanh, JVM phải giữ rất nhiều future, metadata, và có thể giữ kết quả cho tới khi xử lý. Đó là **unbounded fan-out**, không phải batching được kiểm soát.

## 9. Hai phía đều có bộ đệm: client Java và Redis server

Pipelining là dòng dữ liệu **hai chiều**:

~~~mermaid
flowchart LR
    A["Java producer"] --> B["Pending requests / futures"]
    B --> C["TCP send buffers"]
    C --> D["Redis input buffer"]
    D --> E["Redis execute commands"]
    E --> F["Redis output buffer"]
    F --> G["TCP receive buffers"]
    G --> H["Java decode/results"]
    H --> I["Business processing"]
~~~

Nếu producer nhanh hơn công việc thực thi của Redis, lệnh có thể chờ tại client hoặc input buffer. Nếu Redis trả dữ liệu nhanh hơn Java tiêu thụ, dữ liệu có thể bị giữ ở output buffer, socket và client.

### Những hàng đợi cần giới hạn

1. Số yêu cầu chưa được flush hoặc chưa hoàn thành.
2. Tổng byte request chưa gửi xong.
3. Tổng byte response dự kiến chưa được tiêu thụ.
4. Số batch song song, kể cả batch gửi trên các connection khác nhau.
5. Số object kết quả đang giữ để parse, log hoặc forward.

Chỉ đặt `MAX_COMMANDS_PER_BATCH = 100` nhưng cho phép 10.000 batch chạy đồng thời thì ứng dụng vẫn có thể có **một triệu lệnh đang in-flight**.

## 10. Redis output buffer: mối nguy của client đọc chậm

Khi Redis xử lý một batch GET và tạo phản hồi, server có thể phải **xếp các reply trong bộ nhớ** nếu client chưa đọc kịp. Redis có bộ đệm đầu ra theo từng kết nối và cơ chế quản lý giới hạn client output buffers.

Tình huống:

~~~text
Java gửi pipeline 1000 GET (mỗi value 100 KiB).
Redis xử lý và chuẩn bị tổng khoảng 100 MiB reply.
Java bận GC hoặc parse JSON, đọc chậm.
=> một phần reply có thể tích lại phía Redis/output và network.
~~~

Không phải cứ Redis có đủ `maxmemory` là mọi buffer đều an toàn; output buffers, fork/copy-on-write và các loại bộ nhớ hệ thống có thể gây áp lực ngoài phép cộng kích thước value cache đơn giản. Trên một số cấu hình Redis, dữ liệu buffer replication/AOF/client có chính sách hạch toán và giới hạn riêng.

### Quan sát trên môi trường được cấp quyền

~~~redis
CLIENT LIST
INFO clients
INFO memory
CONFIG GET client-output-buffer-limit
~~~

Trường trong `CLIENT LIST` có thể gồm:

- `omem`: lượng bộ nhớ output buffer của client.
- `obl` và `oll`: các chỉ số output buffer/list tương ứng.
- `qbuf`: bộ nhớ query/input buffer.
- `cmd`: lệnh gần nhất; `age` và `idle` cung cấp ngữ cảnh kết nối.

Các trường có thể khác theo Redis version. `INFO clients` và `INFO memory` giúp xem tổng quan tải client, buffer và RAM. `CONFIG GET` hoặc `CLIENT LIST` có thể bị ACL/managed service giới hạn; không tự đổi cấu hình production để thử nghiệm.

### Một client có thể bị đóng kết nối

Redis có thể cấu hình hard/soft output buffer limits theo nhóm client; khi vượt ngưỡng liên quan, server có thể **đóng kết nối chậm** để bảo vệ bộ nhớ. Không dựa vào việc server sẽ luôn giữ vô hạn phản hồi cho một client không đọc; cũng không dùng output buffer limit như công cụ thay thế backpressure ở Java.

## 11. Bộ nhớ Java: heap, direct memory và tác động GC

Ứng dụng Java thường chịu ít nhất ba lớp chi phí:

**Heap:** futures, Strings, Maps, DTOs và đối tượng ứng dụng giữ kết quả.

**Direct/off-heap buffers:** vùng được thư viện network như Netty sử dụng để gửi/nhận byte.

**Application queues:** hàng đợi các batch chờ gửi, chờ parse hoặc chờ ghi vào hệ thống tiếp theo.

Đo memory chỉ qua `Runtime.totalMemory() - freeMemory()` có thể không phản ánh đủ direct memory, TCP buffers hoặc RSS của tiến trình.

### Dấu hiệu batch vượt sức chịu đựng của client

- JVM old-gen tăng nhanh, GC pause tăng.
- Direct memory tăng hoặc có lỗi cấp phát buffer.
- Future pending tăng không giảm dù Redis CPU chưa cao.
- HTTP request timeout khi chờ kết quả của batch quá lớn.
- RSS vượt giới hạn container trước khi báo heap OOM.
- Một số result được giữ lâu trong List/Map sau khi đã xử lý xong.

Nếu lỗi xuất phát từ Java, tăng `maxmemory` của Redis chưa chắc có tác dụng. Cần giảm in-flight replies, dùng streaming/consumption theo batch và kiểm tra serializer/codec.

## 12. Công thức ngân sách bộ nhớ in-flight

Đặt:

- `B`: số command/batch.
- `R`: kích thước response **dự kiến trung bình hoặc bound** trên một command.
- `Q`: byte request dự kiến trên một command.
- `W`: số batch tối đa chạy đồng thời.
- `O`: overhead các future, decode, object, socket và buffer theo đo đạc.

Một xấp xỉ sơ bộ:

\[
M_{\mathrm{inflight}}\approx W\times B\times (Q+R)+O.
\]

Nếu `R` chỉ là **giá trị trung bình**, công thức không có tác dụng đảm bảo memory cap với các reply bất thường. Để đặt **hard budget**, nên dùng giới hạn value/response theo schema hoặc ước lượng biên trên đủ bảo thủ.

### Ví dụ định lượng

Giả sử workload:

~~~text
64 GET/batch
Mỗi GET trả tối đa 8 KiB value theo schema
4 batch in-flight
Metadata/overhead chưa tính
~~~

Payload reply cực đại theo giả định:

\[
64\times8\text{ KiB}\times4=2048\text{ KiB}=2\text{ MiB}.
\]

Đây mới là **payload ước tính phía phản hồi**, không phải tổng memory footprint của ứng dụng. Cần chừa RAM cho protocol framing, key, futures, decoder, trực tiếp/heap, response copy, retries và hoạt động khác.

Nếu giới hạn value tăng từ 8 KiB lên 2 MiB mà giữ nguyên batch/concurrency:

\[
64\times2\text{ MiB}\times4=512\text{ MiB}.
\]

Mức tăng gấp **256 lần** về payload reply dù số lệnh và số batch không thay đổi. Đây là lý do quan trọng nhất để thêm giới hạn byte.

## 13. Chọn batch động theo nhiều điều kiện

Thay vì chỉ:

~~~text
flush khi commandCount == 100
~~~

hãy quản lý:

~~~text
batchCommands
batchRequestBytes
batchExpectedReplyBytes
batchAge
inFlightBudget
~~~

Một chính sách:

~~~text
enqueue(command):
    if command quá lớn so với giới hạn một request:
        reject hoặc xử lý bằng đường riêng

    if thêm command sẽ vượt:
         MAX_COMMANDS
      or MAX_REQUEST_BYTES
      or MAX_ESTIMATED_REPLY_BYTES:
        flushBatch()

    add(command)

    if batch đầy hoặc đã tới thời hạn flush:
        flushBatch()
~~~

Sau khi flush, không vô hạn gửi tiếp: nếu đã đạt `MAX_INFLIGHT_BATCHES` hoặc `MAX_INFLIGHT_REPLY_BYTES`, producer phải **chờ, xếp hàng có giới hạn, trả lỗi, hoặc giảm tải**.

### Một bộ khởi đầu minh họa (không phải chuẩn Redis)

~~~text
MAX_COMMANDS_PER_BATCH         = 64
MAX_REQUEST_BYTES_PER_BATCH   = 256 KiB
MAX_EXPECTED_REPLY_BYTES      = 1 MiB
MAX_INFLIGHT_BATCHES          = 4
MAX_BATCH_AGE                 = 5 ms
~~~

Các giá trị này chỉ là **điểm bắt đầu để benchmark trên workload cụ thể**, không phải khuyến nghị áp trực tiếp lên mọi production. Với `SET` payload lớn, ngân sách request bytes có thể chạm trước count. Với `GET` lớn, ngân sách reply bytes có thể chạm trước count.

## 14. Flush theo thời gian: tránh batch nhỏ chờ vô hạn

Một workload 5.000 lệnh/giây có thể nhanh chóng đủ batch 64. Nhưng một workload chỉ 3 lệnh/giây sẽ phải chờ rất lâu nếu chỉ flush khi đủ 64 lệnh.

Do đó cần điều kiện:

~~~text
Flush khi:
    đạt MAX_COMMANDS
  hoặc đạt MAX_BYTES
  hoặc batch đã chờ quá MAX_AGE
  hoặc request cần phản hồi sớm
  hoặc đang shutdown (đã quyết định cách drain)
~~~

### Đánh đổi latency

- Flush quá thường xuyên: nhiều batch nhỏ, RTT overhead tăng.
- Flush quá muộn: lệnh đầu batch chờ lâu trước khi được gửi.
- Flush theo timer nhưng không giới hạn tổng pending: có thể tạo nhiều batch in-flight và tăng RAM.
- Flush với thread/event-loop bị block: timer và response processing có thể chậm chính vì hàng đợi quá tải.

Khi tối ưu API có SLA thấp, `MAX_BATCH_AGE` thường quan trọng không kém `MAX_COMMANDS`.

## 15. Chỉ số in-flight quan trọng hơn batch count riêng lẻ

Giả sử mỗi batch có 64 command. Nếu Java gửi 200 batch vào network mà không chờ phản hồi hoặc giải phóng future:

~~~text
64 × 200 = 12.800 command in-flight
~~~

Với mỗi reply 32 KiB, riêng payload phản hồi xấp xỉ:

\[
12\,800\times32\text{ KiB}=400\text{ MiB}.
\]

Chưa tính Java objects, Redis output buffer và việc nhiều batch khác đang dùng cùng process.

Đặt một semaphore hoặc limiter cho:

~~~text
maximum in-flight batch count
maximum in-flight commands
maximum estimated in-flight bytes
~~~

Có thể giới hạn bằng semaphore cấp **permit theo byte dự kiến**, hoặc bằng bộ đếm/queue có điều kiện; một số framework reactive có toán tử giới hạn concurrency phù hợp.

### Bảo đảm release permit

Permit phải được trả khi response được **xử lý/giải phóng theo hợp đồng**, kể cả kết quả lỗi hoặc timeout. Nhưng khi timeout không rõ server đã thực thi chưa, trả permit và retry **không đồng nghĩa** Redis đã hủy lệnh cũ. Cần một chính sách riêng cho request outcome không xác định.

## 16. Backpressure: hệ thống phải biết nói “đủ rồi”

Backpressure nghĩa là nguồn tạo công việc giảm tốc/đợi khi tầng dưới chưa xử lý kịp. Luồng pipeline không giới hạn thường nhìn nhanh trong vài giây đầu nhưng tích lũy nợ bộ nhớ:

~~~text
HTTP producer tốc độ 30k req/s
          |
       unbounded queue
          |
      Redis/Java xử lý 20k req/s

=> hàng đợi tăng khoảng 10k req/s
~~~

Sau một phút, hàng đợi có thể tích thêm hàng trăm nghìn command. Vì vậy:

1. Định nghĩa **năng lực tối đa** ở từng tầng: queue, in-flight, memory.
2. Khi đầy, có chính sách rõ: **chờ có timeout**, trả 429/503, loại việc best-effort hoặc ghi vào hệ thống hàng đợi bền vững.
3. Không đẩy tất cả xuống Redis với hy vọng server tự cân bằng.
4. Không block event loop Netty bằng `Future.get` trong callback của chính event loop.
5. Nếu cần xử lý chắc chắn mọi sự kiện, không dùng một queue trong RAM không giới hạn làm kho lưu bền.

### Backpressure không phải chỉ một hàng đợi lớn

Hàng đợi 1 triệu phần tử chỉ làm **dời thời điểm hết RAM**. Giải pháp đúng cần rate limit, bounded processing và chính sách khi vượt khả năng phục vụ.

## 17. Pipelining, MGET và MULTI/EXEC không tương đương

| Cơ chế | Mục tiêu | Nguyên tử cả nhóm? | Đặc điểm |
|---|---|---|---|
| 100 `GET` tuần tự | Đọc từng key | Không | 100 lần chờ round trip nếu sync |
| Pipeline 100 `GET` | Giảm số lần chờ phản hồi | **Không** | 100 lệnh, 100 response |
| `MGET key1 ... key100` | Đọc nhiều String key trong một lệnh | Một lệnh Redis | Một response chứa nhiều phần tử |
| `MULTI` + nhiều lệnh + `EXEC` | Nhóm thực thi transaction Redis | Không bị lệnh khác xen trong EXEC; không rollback lỗi runtime | Có ngữ nghĩa transaction |
| Lua/Redis Function | Logic kiểm tra rồi cập nhật gần dữ liệu | Một lần thực thi không bị lệnh khác xen | Có thể chạy if/else trên server |

Ví dụ:

~~~redis
MGET lab:cache:item:1 lab:cache:item:2 lab:cache:item:3
~~~

`MGET` có thể phù hợp khi tất cả key là String và server/client hỗ trợ thao tác multi-key trong topology đang dùng. Nhưng nó vẫn có thể trả payload tổng rất lớn. **Một MGET không phải “một đơn vị reply nhỏ” chỉ vì nó đếm là một command.**

### Pipelining không đảm bảo read-modify-write

~~~text
Pipeline:
   GET stock
   DECR stock
~~~

Không thể bảo đảm `DECR` chỉ được gọi khi `GET` trả dương nếu đã gửi cả hai trước khi nhận kết quả. Nếu bài toán là **check-then-act**, dùng lệnh nguyên tử phù hợp, `WATCH/MULTI` hoặc Lua/Functions thay vì nghĩ pipeline sẽ tự giải quyết race.

## 18. MGET một lần và nhiều GET trong pipeline: chọn thế nào?

**MGET**:

- Ít command, một phản hồi mảng với từng vị trí ứng với key.
- Phù hợp đọc nhiều String trong **cùng một lệnh**.
- Không phù hợp trực tiếp khi cần pha nhiều loại lệnh khác nhau.
- Trên Redis Cluster, multi-key command có ràng buộc cùng hash slot hoặc cần client hỗ trợ chiến lược phân tán cụ thể.
- Dù ít command vẫn phải giới hạn **số key và tổng byte reply**.

**Pipeline GET**:

- Trộn được `GET`, `HGET`, `TTL` và những loại lệnh độc lập.
- Có thể chia nhỏ/route lệnh theo key với client cluster-aware.
- Cho phép kiểm soát batch count, byte và in-flight chi tiết.
- Mỗi lệnh vẫn có reply riêng; phải correlate và xử lý từng lỗi.

**Lựa chọn:** dùng cơ chế đơn giản nhất đáp ứng đúng semantics và topology. Benchmark hai cách trên dữ liệu thật; không lấy nhận định “MGET luôn nhanh hơn pipeline” hoặc “pipeline luôn tiết kiệm RAM hơn MGET” làm quy luật.

## 19. Redis Cluster: chia theo node/slot và giữ đúng semantics

Redis Cluster phân bố khóa trên hash slot và các shard. Khi pipeline:

- Một client **cluster-aware** có thể định tuyến các lệnh một-key độc lập tới đúng node.
- Batch tới các node có thể được gửi qua **nhiều kết nối**, không còn là một dòng lệnh duy nhất được server trung tâm xử lý.
- Thứ tự thực thi toàn cục giữa các node **không được bảo đảm**.
- Các lệnh multi-key như `MGET`, `MSET` hoặc transaction còn có điều kiện cùng slot; dùng hash tag khi thiết kế cần.
- Trong reshard/failover, có thể xuất hiện `MOVED`, `ASK`, timeout và thay đổi topology; client cần cơ chế xử lý phù hợp.

### Ví dụ schema

~~~text
order:{tenant42}:101
order:{tenant42}:102
~~~

Các key có chung hash tag `{tenant42}` thường cùng slot; hữu ích nếu bắt buộc dùng thao tác multi-key. Nhưng gom tất cả dữ liệu tenant lớn vào cùng slot có thể tạo **hot shard**. Nếu chỉ cần `GET` độc lập, không nhất thiết phải ép mọi key cùng slot.

### Ngân sách phải theo node và theo toàn ứng dụng

Giả sử Java mở bốn connection tới bốn shard, mỗi connection gửi batch 64 lệnh. Tổng đang in-flight là **256 lệnh**, không phải 64. Cần giới hạn tổng bộ nhớ theo **JVM/process**, đồng thời quan sát output buffer trên từng node.

## 20. Ngữ nghĩa lỗi khi một batch có nhiều lệnh

Pipeline không phải transaction toàn nhóm. Ví dụ:

~~~text
SET key:A value
INCR key:B
HSET key:C f value
~~~

Nếu `key:B` đang chứa String không phải số, `INCR` có thể trả lỗi, trong khi `SET key:A` đã thành công và `HSET key:C` vẫn có thể được thực thi. Client phải xử lý **kết quả từng lệnh**, không coi một batch chỉ có trạng thái thành công/thất bại chung.

### Timeout còn khó hơn

~~~text
Client gửi 100 SET.
Redis xử lý 70 SET đầu.
Kết nối lỗi trước khi Java nhận đủ reply.
~~~

Từ phía Java, có thể **không biết chính xác** lệnh nào đã thực hiện. Nếu retry toàn bộ batch, những lệnh không idempotent như `INCR`, `LPUSH`, `ZINCRBY` có thể bị áp dụng hai lần.

**Thiết kế retry**:

- Với `SET key fixedValue`, retry thường idempotent theo value nhưng có thể vẫn làm thay đổi thời điểm ghi, TTL hoặc ordering.
- Với `INCR`/append, cần idempotency key hoặc cơ chế đối soát; không retry mù quáng.
- Với thao tác nhiều bước phụ thuộc nhau, dùng transaction/script hoặc nguồn có transaction có thẩm quyền.
- Log correlation ID theo batch và theo lệnh mà không làm lộ dữ liệu nhạy cảm.
- Khi xảy ra timeout, đánh dấu trạng thái **không xác định** nếu không đủ bằng chứng hoàn tất/thất bại.

## 21. Khi client cache bật, batch có thể làm áp lực invalidation tăng

Redis hỗ trợ **client-side caching** và cơ chế **client tracking** ở các phiên bản phù hợp. Khi ứng dụng giữ kết quả đọc trong cache cục bộ, Redis có thể gửi thông báo invalidation để client biết key thay đổi.

Mối liên hệ với pipelining:

- Batch đọc nhiều key khác nhau có thể tăng tập key mà client theo dõi, tùy chế độ tracking.
- Batch ghi thay đổi nhiều key có thể tạo nhiều invalidation cho các client đang cache.
- Nếu client nhận/trì hoãn xử lý invalidation do overload, dữ liệu cache local có nguy cơ không còn phù hợp với kỳ vọng nhất quán.
- Nếu Redis connection/protocol dùng cho tracking bị ngắt, client phải có chiến lược xử lý **cache invalidation bị mất**, thường là xóa/đánh dấu stale cache cục bộ theo chính sách.

Không nên gộp tất cả concern cache tracking, invalidation và pipeline vào một queue vô hạn. Cần đo riêng **reply bytes của pipeline**, **invalidation throughput** và **memory của local cache**.

### Không coi TTL local cache là thay thế tracking

TTL ngắn có thể giảm thời gian tồn tại của dữ liệu stale, nhưng không đảm bảo mọi lệnh ghi vừa thực hiện đã hiện ngay ở mọi client. Redis tracking cần cấu hình client và connection đúng loại, có test sau reconnect/failover. Đây là chủ đề có liên quan, nhưng trọng tâm bài này vẫn là **ngân sách batch và bộ nhớ client**.

## 22. Tư duy triển khai với Lettuce: async, flush và future

Lettuce là Redis client cho Java hỗ trợ API đồng bộ, bất đồng bộ và reactive. Khi dùng các lệnh bất đồng bộ trên cùng connection, client có thể gửi nhiều yêu cầu chưa đợi kết quả, từ đó tận dụng pipelining.

Các khái niệm:

- `StatefulRedisConnection`: connection có trạng thái, quản lý codec và đường kết nối tới Redis.
- `RedisAsyncCommands`: gọi lệnh bất đồng bộ, thường trả `RedisFuture<T>`.
- `setAutoFlushCommands(false)`: tắt cơ chế tự flush của **connection** để tự điều khiển thời điểm gửi batch.
- `flushCommands()`: yêu cầu flush những lệnh đã xếp vào connection.
- `RedisFuture.get(...)` hoặc callback: đọc kết quả đã trả; phải xử lý success, error và timeout.

### Auto-flush không phải giới hạn bộ nhớ

Tắt auto-flush **không** làm pending queue tự có giới hạn. Nếu code enqueue hàng triệu lệnh mà không flush, bộ nhớ client vẫn tăng. Ngược lại, để auto-flush bật và gọi 100.000 lệnh async liên tục cũng có thể tạo rất nhiều **future in-flight**.

Do đó phải có **batch boundary** và giới hạn tổng pending, bất kể chọn cơ chế flush tự động hay flush thủ công.

### Vì sao cần connection chuyên dụng khi tự điều khiển flush?

Thay đổi `setAutoFlushCommands(false)` trên một connection **đang chia sẻ** với request HTTP khác có thể khiến lệnh của request kia cũng bị giữ chờ, hoặc bị flush vào thời điểm không mong muốn. Vì vậy:

1. Sử dụng connection riêng cho pipeline batch do một worker quản lý.
2. Đừng dùng đồng thời cùng connection để phục vụ các lệnh đồng bộ nhạy latency.
3. Giữ lifecycle rõ ràng: enqueue → flush → consume responses → phục hồi auto-flush/đóng kết nối.
4. Không gọi `get()` trên future **trước khi batch được flush** nếu đang tắt auto-flush.
5. Không block Netty I/O/event-loop để đợi future.

## 23. Java Lettuce: pipeline GET có giới hạn số lệnh và byte

Ví dụ dùng Java 17+ và Lettuce, kết nối đến Redis lab cục bộ. Mỗi key giả định trả String tối đa **4 KiB** theo **hợp đồng dữ liệu của ứng dụng**. Code giới hạn:

- Tối đa 64 `GET`/batch.
- Ngân sách request dự kiến 64 KiB/batch.
- Ngân sách response dự kiến 512 KiB/batch.
- **Chỉ một batch active** tại một thời điểm trên connection riêng.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

public class BoundedLettucePipelineDemo {
    private static final int MAX_COMMANDS = 64;
    private static final long MAX_REQUEST_BYTES = 64L * 1024;
    private static final long MAX_REPLY_BYTES = 512L * 1024;
    private static final long MAX_VALUE_BYTES = 4L * 1024; // Hợp đồng schema

    // Chi phí RESP chỉ là ước tính bảo thủ cho bài lab.
    private static long requestEstimate(String key) {
        return 64L + key.getBytes(StandardCharsets.UTF_8).length;
    }

    private static long replyEstimate() {
        return MAX_VALUE_BYTES + 64L;
    }

    private static void flushAndConsume(
            StatefulRedisConnection<String, String> connection,
            List<RedisFuture<String>> futures) throws Exception {
        if (futures.isEmpty()) {
            return;
        }

        connection.flushCommands();
        int found = 0;
        for (RedisFuture<String> future : futures) {
            // Chỉ chờ ở worker thread, tuyệt đối không ở Netty event-loop.
            String value = future.get(10, TimeUnit.SECONDS);
            if (value != null) {
                found++;
                // Xử lý và không giữ value vào một List kết quả khổng lồ.
            }
        }
        System.out.println("batch completed; found=" + found);
        futures.clear();
    }

    public static void main(String[] args) throws Exception {
        List<String> keys = IntStream.range(0, 250)
            .mapToObj(i -> "lab:pipeline:lesson:item:" + i)
            .toList();

        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();
            List<RedisFuture<String>> pending = new ArrayList<>();
            long pendingRequestBytes = 0;
            long pendingReplyBytes = 0;

            // Chỉ bật chế độ flush thủ công trên connection chuyên dụng.
            connection.setAutoFlushCommands(false);
            try {
                for (String key : keys) {
                    long req = requestEstimate(key);
                    long reply = replyEstimate();

                    if (req > MAX_REQUEST_BYTES || reply > MAX_REPLY_BYTES) {
                        throw new IllegalArgumentException("One command exceeds budget");
                    }

                    boolean wouldExceed =
                        pending.size() + 1 > MAX_COMMANDS
                        || pendingRequestBytes + req > MAX_REQUEST_BYTES
                        || pendingReplyBytes + reply > MAX_REPLY_BYTES;

                    if (wouldExceed) {
                        flushAndConsume(connection, pending);
                        pendingRequestBytes = 0;
                        pendingReplyBytes = 0;
                    }

                    pending.add(async.get(key));
                    pendingRequestBytes += req;
                    pendingReplyBytes += reply;
                }

                flushAndConsume(connection, pending); // Batch cuối
            } finally {
                // Khôi phục trạng thái connection trước khi đóng/trả về pool.
                connection.setAutoFlushCommands(true);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Điều ví dụ thực sự chứng minh

Code có **ranh giới lô** rõ ràng và không tạo 250 future cùng lúc: khi một lô hoàn tất, phần tử trong list được giải phóng rồi mới enqueue lô tiếp. Với schema giả định value tối đa 4 KiB, một batch 64 GET có reply payload tối đa khoảng 256 KiB, nằm trong ngân sách 512 KiB.

Tuy nhiên, đây là **bài thực hành**:

- `MAX_VALUE_BYTES` phải do schema hoặc tầng ghi thực sự bảo đảm; nếu một key bất ngờ chứa 50 MiB, dự toán response sẽ sai.
- `64L` là overhead ước tính, không phải phép tính chính xác cho mọi RESP/codec.
- Chưa xử lý retry, reconnect, dynamic batch-age timer hoặc kết quả có dạng khác String.
- Một timeout có thể để lại kết quả thực thi chưa rõ; vì ví dụ chỉ có `GET`, nó không trực tiếp tạo vấn đề ghi trùng, nhưng vẫn phải đóng/reset connection một cách có kiểm soát.
- Với Redis Cluster cần client cluster-aware và chiến lược chia connection/node phù hợp; code này dành cho standalone.
- Cần kiểm tra chữ ký API Lettuce theo phiên bản dependency sử dụng.

**Không dùng code này làm giới hạn memory cứng** khi bạn chưa áp hạn mức value thực tế; nó là mô hình budget dựa trên giả định.

## 24. Với SET lớn, phải đặt ngân sách request khác với GET

Ví dụ ghi 10.000 giá trị, mỗi giá trị 16 KiB:

~~~text
10,000 SET × 16 KiB ≈ 156,25 MiB request payload
~~~

Một batch 10.000 lệnh rất dễ dồn bộ nhớ ở phía **producer**, socket và Redis input buffer. Nếu đặt:

~~~text
MAX_REQUEST_BYTES = 256 KiB
MAX_COMMANDS = 100
~~~

thì mỗi batch có thể chỉ chứa khoảng **15 lệnh SET 16 KiB** (trừ thêm overhead của key/giao thức). Giới hạn **byte sẽ kích hoạt trước** giới hạn command count.

### PUT lớn nên có đường xử lý riêng

Nếu một lệnh chứa payload 20 MiB nhưng ngân sách batch chỉ 1 MiB, không nên “chia value thành 20 mảnh rồi SET từng mảnh” nếu nghiệp vụ đang cần đúng **một value nguyên tử**. Có thể:

- Dùng một đường ghi riêng, có quota và concurrency thấp.
- Lưu blob lớn ngoài Redis khi phù hợp.
- Thay schema để tránh đọc/ghi toàn bộ object cho cập nhật nhỏ.
- Từ chối dữ liệu vượt hạn mức nghiệp vụ.

Một request đơn lẻ vượt budget cần **quy tắc rõ ràng**, không tự phá thành nhiều lệnh có semantics khác.

## 25. Với GET/HGETALL lớn, phải có giới hạn kết quả

Nguy cơ ngược lại:

~~~redis
GET lab:large:value
HGETALL lab:large:hash
LRANGE lab:large:list 0 -1
SMEMBERS lab:large:set
~~~

Tất cả đều có thể tạo kết quả lớn nếu key lớn. Khi pipeline các lệnh đọc:

1. Xác định kích thước dữ liệu tối đa theo schema hoặc thống kê thực.
2. Chọn phép đọc cụ thể thay cho đọc toàn bộ khi nghiệp vụ không cần tất cả.
3. Với List, cân nhắc `LRANGE start stop` theo trang; với Hash, có thể dùng `HSCAN` để duyệt theo đợt (không tạo snapshot).
4. Với Set/Sorted Set lớn, sử dụng API phân trang/scan thích hợp và chấp nhận caveat khi key đang thay đổi.
5. Không ghép 100 lần đọc toàn bộ key lớn vào một batch chỉ vì số lệnh còn dưới hạn mức.

### Một response lớn không thể được “giới hạn” bằng pipeline

Nếu `GET key` trả 10 MiB, client không thể khiến Redis tự trả 1 MiB chỉ bằng `COUNT=10` ở pipeline. Pipeline chỉ thay đổi cách **gửi nhiều lệnh**, không thay schema/phép truy vấn của lệnh đơn.

Nếu cần đọc từng đoạn của Redis String, có `GETRANGE` cho byte range trong phạm vi phù hợp; với object dữ liệu phức tạp, cân nhắc API đọc field/thành phần và giới hạn schema.

## 26. Backpressure trên Java: pseudo-code có permit theo số byte

Khi nhiều worker cùng xây batch, giới hạn mỗi batch vẫn chưa đủ. Cần **toàn cục theo một instance JVM**:

~~~text
globalInflightEstimatedBytes = 0
GLOBAL_BUDGET = 32 MiB

submit(batch):
    cost = estimatedRequestBytes(batch)
         + estimatedReplyBytes(batch)
         + overheadAllowance(batch)

    if cost > GLOBAL_BUDGET:
        reject / handleSeparately

    acquirePermits(cost, timeout)
    try:
        send(batch)
        await/process all responses
    finally:
        releasePermits(cost)
~~~

Đây là pseudocode. Một implementation có thể dùng weighted semaphore hoặc limiter tự xây, với số byte lượng tử hóa thành permit. Nếu chỉ dùng `Semaphore(4)` cho bốn batch cùng lúc, **chưa đủ** khi kích thước mỗi batch biến động từ 100 KiB đến 100 MiB.

### Ba cấp giới hạn

| Cấp | Ví dụ | Mục tiêu |
|---|---|---|
| Mỗi command | Reject nếu expected value lớn hơn 4 MiB | Không để một lệnh vượt ngân sách |
| Mỗi batch | Tối đa 64 command hoặc 1 MiB expected reply | Giới hạn đỉnh trong một lần flush |
| Toàn JVM | Tối đa 32 MiB estimated in-flight | Không tích lũy hàng trăm batch cùng lúc |

Trong môi trường multi-tenant, có thể thêm **quota theo tenant** để một tenant phát sinh nhiều request lớn không chiếm hết budget của những tenant khác.

## 27. Jedis Pipeline: cách đọc kết quả và giới hạn lô

Nếu ứng dụng dùng Jedis, có API `Pipeline`. Đoạn minh họa:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;
import java.util.ArrayList;
import java.util.List;

public class JedisSmallPipelineDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            List<Response<String>> pending = new ArrayList<>();
            Pipeline pipeline = jedis.pipelined();

            try {
                for (int i = 0; i < 32; i++) {
                    pending.add(
                        pipeline.get("lab:pipeline:lesson:item:" + i)
                    );
                }

                pipeline.sync(); // Flush và đọc kết quả của batch

                for (Response<String> response : pending) {
                    String value = response.get();
                    if (value != null) {
                        System.out.println("value length=" + value.length());
                    }
                }
            } finally {
                pipeline.close();
            }
        }
    }
}
~~~

API Jedis và vòng đời `Pipeline` có khác biệt giữa các phiên bản; xác minh với dependency cụ thể. Ví dụ chỉ dùng **32 GET** và không cho phép vô hạn future/Response trong bộ nhớ.

### Không gọi response.get trước sync khi client yêu cầu flush

Với pipeline đồng bộ kiểu Jedis, những `Response<T>` thường chưa có dữ liệu cho đến khi đã `sync()` hoặc client hoàn tất đọc batch. Tránh truy cập kết quả quá sớm. Nếu chỉ xử lý một lô nhỏ, `syncAndReturnAll()` có thể tiện, nhưng nó tạo collection chứa tất cả kết quả của batch; không dùng trên một pipeline khổng lồ.

## 28. Một quy trình benchmark có kiểm soát

Không chọn kích thước batch từ một lần thử đơn lẻ. Với lab riêng, dùng cùng workload và lần lượt thử:

~~~text
Batch count:   1, 4, 16, 32, 64, 128, 256
Value bytes:   64, 512, 4096, 16384
Connections:   1, 4, 16 (trong khả năng lab)
In-flight cap: 1, 2, 4, 8
~~~

Ví dụ `redis-benchmark` có tùy chọn `-P` để tạo mức pipelining. Các lệnh sau **chỉ dành cho instance lab**:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -t set,get -n 100000 -c 20 -P 1 -d 256
redis-benchmark -h 127.0.0.1 -p 6379 -t set,get -n 100000 -c 20 -P 16 -d 256
redis-benchmark -h 127.0.0.1 -p 6379 -t set,get -n 100000 -c 20 -P 64 -d 256
~~~

**Chú ý:** `redis-benchmark` có thể ghi key lên Redis; không chạy trên production. Số đo từ công cụ benchmark cũng không mô phỏng đầy đủ Java heap, future/DTO allocation hay cache hit rate của ứng dụng. Nó là bước đầu để thấy ảnh hưởng của RTT/pipelining, không phải câu trả lời cuối cho production.

### Quy trình đo đáng tin

1. Xác định keyspace riêng của lab và dữ liệu có kích thước phân phối giống thật.
2. Làm warm-up phù hợp và chạy lặp mỗi cấu hình nhiều lần.
3. Giữ các biến khác ổn định khi đổi batch size.
4. Đo **throughput**, p50/p95/p99 end-to-end latency, CPU Redis/Java, RSS/heap/direct memory.
5. Đo bytes network, client queue length và Redis output buffer.
6. Thử cả workload **đọc**, **ghi** và **hỗn hợp**; thử cả trường hợp reply lớn bất thường.
7. Thử Redis chậm hoặc network jitter để kiểm tra backpressure và timeout.
8. Chọn mức batch có headroom; không chỉ chọn cấu hình QPS cao nhất.

### Không nhầm latency của lệnh với latency của cả batch

Một benchmark có thể báo throughput tăng trong khi người dùng lại đợi lâu hơn, vì lệnh đầu batch phải chờ đủ ngưỡng flush. Cần đo từ thời điểm business request tạo công việc đến khi nó nhận kết quả, không chỉ đo thời gian network gửi batch.

## 29. Bảng chọn batch theo loại workload

| Workload | Giới hạn ưu tiên | Mối lo nổi bật |
|---|---|---|
| `INCR` nhiều key độc lập | Count + in-flight | Ordering, retry làm tăng trùng |
| `SET` value nhỏ | Count + request bytes | Payload outbound và consistency |
| `SET` JSON lớn | Request bytes + max item bytes | Java encode, network, Redis write amplification |
| `GET` value nhỏ | Count + estimated reply bytes | RTT và per-future overhead |
| `GET` value lớn | Reply bytes + in-flight memory | Java heap/direct memory, Redis omem |
| `HGETALL`/`SMEMBERS` | Max reply size + schema/API | Khó biết bound của một lệnh |
| `MGET` nhiều key | Total reply bytes + key count | Một lệnh có thể trả array lớn |
| Bất đồng bộ nhiều shard | Per-node + JVM global budget | Nhiều connection cùng tạo tải |
| Bật client-side caching | Reply bytes + local cache + invalidations | Bộ nhớ cache và xử lý stale data |

Với workload thay đổi theo thời điểm, một batch size tĩnh có thể vẫn cần **các ngưỡng bảo vệ động**. Nếu hệ thống chịu traffic spike, ưu tiên giữ độ ổn định và khả năng từ chối có kiểm soát hơn là đẩy queue vô hạn.

## 30. Phân tích capacity: batch size và số connection

Giả sử mỗi client connection giữ tối đa hai batch in-flight, mỗi batch có 64 GET và kết quả dự kiến tối đa 8 KiB/key:

~~~text
1 connection:
    2 × 64 × 8 KiB = 1 MiB payload reply

20 connections:
    20 × 1 MiB = 20 MiB payload reply

100 connections:
    100 × 1 MiB = 100 MiB payload reply
~~~

Đây chưa phải RAM tổng, vì mỗi connection còn có send/receive buffers, pending promises, Netty objects và dữ liệu ứng dụng. Server cũng có output buffers trên **nhiều client**, không chỉ một.

Nếu Redis có 100.000 giá trị cache nhưng ứng dụng chỉ mở một vài connection, việc tăng số **connection đồng thời** thường không làm Redis tăng nhanh vô hạn; tới một mức nào đó, CPU/network/serializer trở thành nút thắt. Nên benchmark cả số connection và batch depth, không chỉ riêng batch size.

### Capacity theo băng thông

Giả sử batch GET cần trả 10 MiB qua đường mạng thực tế đạt 100 MiB/s, thì **chỉ thời gian truyền payload lý tưởng** đã khoảng 100 ms, chưa gồm RTT, server execution và client decode. Không thể kỳ vọng batch đó hoàn tất trong 1 ms chỉ vì có pipelining.

Đối với workload nhiều reply lớn, có thể hiệu quả hơn khi **giảm byte cần đọc** bằng schema/API phù hợp thay vì tiếp tục tăng độ sâu pipeline.

## 31. Tình huống: một vài big key làm batch mất cân bằng

Giả sử các GET thông thường trả 1 KiB nhưng một key riêng trả 30 MiB. Nếu batch chỉ biết “100 GET”, một request bất thường có thể làm JVM tăng RAM đáng kể.

Giải pháp:

- Đặt giới hạn kích thước value ở **tầng ghi** và schema.
- Phân loại key theo nhóm kích thước hoặc loại dữ liệu.
- Chuyển big key sang đường xử lý riêng với concurrency thấp.
- Khi không thể biết kích thước từ trước, dùng upper bound bảo thủ hoặc API đọc từng phần.
- Theo dõi `MEMORY USAGE key` và các công cụ chẩn đoán big key trong lab/maintenance theo quyền được cấp.
- Không gọi `MEMORY USAGE` cho mọi GET chỉ để đo byte: việc thêm một lệnh đọc phụ và network round trip có thể làm mất lợi ích, đồng thời kích thước RAM của key **không giống chính xác** byte reply.

**Một batch tốt không chỉ tránh trung bình vượt mức; nó còn chịu được giá trị ngoại lệ có thể xảy ra theo hợp đồng dữ liệu.**

## 32. Các thước đo cần gắn với từng batch

Một worker pipeline nên xuất metrics ít nhất:

~~~text
pipeline_batches_total
pipeline_commands_per_batch
pipeline_request_bytes_estimated
pipeline_reply_bytes_estimated
pipeline_batch_age_ms
pipeline_flush_duration_ms
pipeline_end_to_end_latency_ms
pipeline_inflight_batches
pipeline_inflight_bytes_estimated
pipeline_timeouts_total
pipeline_failed_commands_total
pipeline_retries_total
~~~

Tên metric chỉ là gợi ý. Cần tránh label có cardinality vô hạn như raw key, user ID hoặc request ID cho mỗi giá trị time series.

### Quan sát server

~~~redis
INFO stats
INFO clients
INFO memory
INFO commandstats
CLIENT LIST
SLOWLOG GET 10
~~~

Redis `SLOWLOG` tập trung thời gian thực thi lệnh trên server, **không đo toàn bộ RTT hoặc thời gian chờ batch đủ lệnh trong Java**. Nếu p99 từ application tăng nhưng Redis SLOWLOG không có lệnh chậm, hãy kiểm tra queue, JVM GC, network, decoder và thời gian flush.

## 33. Bài thực hành A — số lệnh không đồng nghĩa kích thước

Cho ba batch:

~~~text
Batch A: 100 GET, mỗi reply 128 byte
Batch B: 100 GET, mỗi reply 16 KiB
Batch C: 100 SET, mỗi request 16 KiB, reply nhỏ
~~~

**Câu hỏi:** batch nào có nguy cơ cao nhất về memory inbound? Batch nào về memory outbound?

**Đáp án:** B có reply payload khoảng 1,5625 MiB, A chỉ khoảng 12,5 KiB. C có request payload khoảng 1,5625 MiB, lớn hơn nhiều so với response. Cùng 100 lệnh nhưng ngân sách bộ nhớ khác xa.

## 34. Bài thực hành B — tính batch bằng byte reply

Ứng dụng đặt:

~~~text
MAX_COMMANDS = 128
MAX_ESTIMATED_REPLY_BYTES = 512 KiB
Một GET trả tối đa 16 KiB theo schema
~~~

Hỏi batch có thể chứa tối đa bao nhiêu GET nếu chỉ tính **payload reply**?

\[
\left\lfloor\frac{512\text{ KiB}}{16\text{ KiB}}\right\rfloor=32.
\]

**Đáp án:** 32 lệnh trước khi tính RESP và overhead; trong ứng dụng thật cần chừa margin nên có thể chọn ít hơn 32.

Nếu mỗi GET trả tối đa 1 KiB, ngưỡng 128 lệnh có thể kích hoạt trước giới hạn 512 KiB.

## 35. Bài thực hành C — tổng in-flight của nhiều connection

Cho:

~~~text
8 connections
3 batches/connection
50 GET/batch
reply payload 4 KiB/GET
~~~

Tính tổng số lệnh:

\[
8\times3\times50=1200\text{ GET}.
\]

Payload reply tối đa:

\[
1200\times4\text{ KiB}=4800\text{ KiB}\approx4.69\text{ MiB}.
\]

**Câu hỏi:** 4,69 MiB đã là RAM thực tế của JVM chưa? **Chưa**: cần tính decoder, futures, heap objects, direct memory, buffers và phần ứng dụng giữ kết quả.

## 36. Bài thực hành D — thiết kế điều kiện flush

Hãy xây một batcher xử lý:

~~~text
MAX_COMMANDS=64
MAX_REQUEST_BYTES=256 KiB
MAX_REPLY_BYTES=1 MiB
MAX_BATCH_AGE=5 ms
~~~

Yêu cầu:

1. Kiểm tra một command có vượt budget riêng hay không.
2. Flush batch trước khi thêm command làm vượt một trong ba ngưỡng.
3. Flush khi thời gian chờ vượt 5 ms dù chưa đủ 64 command.
4. Sau flush, không nhận thêm in-flight nếu tổng budget toàn JVM đã hết.

**Đáp án gợi ý:** dùng bộ đếm count/requestBytes/replyBytes và timer; áp bounded permits cho tất cả batch chưa hoàn tất. Không sử dụng một List vô hạn chỉ vì mỗi batch mới đều có 64 phần tử.

## 37. Bài thực hành E — pipeline khác transaction

Giả sử:

~~~text
GET stock
DECR stock
~~~

Được gửi cùng pipeline khi stock ban đầu là 0.

**Câu hỏi:** việc dùng pipeline có đảm bảo stock không thành -1 không?

**Đáp án:** không. Hai lệnh là hai thao tác Redis bình thường; pipeline không kiểm tra điều kiện. Dùng Lua/Function check-and-decrement, `WATCH/MULTI` hoặc thiết kế nghiệp vụ khác.

## 38. Bài thực hành F — mô phỏng timeout sau một phần batch

Batch gồm:

~~~text
INCR order:count
SET order:last 42
INCR order:count
~~~

Client timeout sau khi đã gửi cả batch.

**Câu hỏi:** retry toàn bộ có an toàn không?

**Đáp án:** không; có thể hai lệnh `INCR` đã chạy, nên retry sẽ tăng lặp. `SET order:last 42` riêng lẻ có thể idempotent theo value nhưng cả batch chưa chắc. Cần biết outcome hoặc dùng idempotency/reconciliation.

## 39. Bài thực hành G — so sánh pipeline với MGET trên Cluster

Có bốn key:

~~~text
cache:product:1
cache:product:2
cache:product:3
cache:product:4
~~~

**Yêu cầu:** đọc chúng ở Redis Cluster.

**Câu hỏi:** `MGET` trực tiếp trên bốn key có luôn hoạt động không? Pipeline bốn `GET` có phải một transaction xuyên shard?

**Đáp án:** `MGET` có ràng buộc cùng hash slot (tùy cơ chế của client có thể có cách tách lệnh riêng); không mặc định chạy trên bất kỳ bốn slot. Pipeline các `GET` độc lập có thể được client cluster-aware định tuyến theo node, nhưng không tạo transaction hay ordering toàn cục.

## 40. Bài thực hành H — benchmark P1 và P64

Trên instance Redis thử nghiệm độc lập:

~~~bash
redis-benchmark -t set,get -n 50000 -c 20 -P 1 -d 256
redis-benchmark -t set,get -n 50000 -c 20 -P 64 -d 256
~~~

Ghi lại throughput, latency percentiles, RSS/heap/direct memory và Redis `CLIENT LIST`/`INFO memory` trong một lần chạy benchmark ứng dụng riêng nếu có.

**Câu hỏi:** nếu QPS tăng nhưng p99 HTTP request và GC pause cũng tăng, có nên tăng tiếp lên 256 không?

**Gợi ý:** chưa. Cần đo queue, in-flight, CPU và memory headroom. Một cấu hình có QPS trung bình cao nhất có thể gây SLA tail latency xấu hơn.

## 41. Bài thực hành I — GET lớn đi chung một batch

Cho 63 GET nhỏ trả tối đa 1 KiB và một GET lớn trả 32 MiB.

~~~text
Tổng commands: 64
Payload reply xấp xỉ: 63 KiB + 32 MiB
~~~

**Câu hỏi:** nếu chỉ đặt `MAX_COMMANDS=64`, batch này có được ngăn không?

**Đáp án:** không. Cần hạn mức value/response, phân tuyến big key hoặc giảm số lệnh khi tổng bytes dự kiến vượt budget. Không dùng `MEMORY USAGE` cho mỗi key như lời giải mặc định; hãy thiết kế hợp đồng dữ liệu.

## 42. Bài thực hành J — client-side caching và phản hồi invalidation

Một Java service bật local cache và Redis client tracking. Service chạy pipeline đọc 1.000 key, sau đó dịch vụ khác cập nhật nhiều key.

**Câu hỏi:**

1. Pipeline có tự khiến local cache nhất quán tuyệt đối không?
2. Nếu connection tracking ngắt trong lúc update, cần làm gì?
3. Một queue invalidation không giới hạn có nguy cơ gì?

**Đáp án gợi ý:** không; cần cơ chế tracking/invalidation và xử lý reconnect. Khi mất thông tin invalidation, có thể phải loại cache hoặc đánh dấu stale theo chính sách. Queue vô hạn khiến memory tăng và làm invalidation xử lý muộn.

## 43. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “PIPELINE là một lệnh Redis.” | Pipelining là cách client gửi nhiều lệnh chưa chờ từng response. |
| “Pipeline 100 lệnh sẽ xong đúng trong một RTT.” | Redis vẫn xử lý, truyền response và Java còn phải decode. |
| “Pipeline tương đương MULTI/EXEC.” | Pipeline không tạo transaction hoặc tính nguyên tử cả nhóm. |
| “Batch 100 lệnh luôn an toàn.” | Cần xem byte request/reply, memory và concurrency. |
| “100 GET và 100 SET cùng tốn RAM như nhau.” | GET có thể trả dữ liệu lớn, SET có payload gửi lớn. |
| “Chỉ cần đo số byte outbound.” | Cần đo cả inbound response. |
| “Một MGET chỉ tính một lệnh nên chắc chắn nhẹ.” | MGET có thể trả array tổng rất lớn. |
| “Redis maxmemory đủ thì output buffer không sao.” | Client buffers và memory overhead còn có chính sách/rủi ro riêng. |
| “64 commands/batch đồng nghĩa JVM giữ tối đa 64 commands.” | Nhiều batch in-flight nhân tổng lượng pending lên. |
| “Tắt auto-flush khiến Lettuce tự backpressure.” | Pending commands vẫn có thể tăng không giới hạn. |
| “Cứ đợi Future.get trước khi flush cũng được.” | Future có thể không hoàn thành vì lệnh chưa được gửi. |
| “Lettuce async không cần giới hạn futures.” | Async queue và kết quả cũng giữ bộ nhớ. |
| “Timeout nghĩa là Redis chưa thực thi.” | Một số hoặc toàn bộ lệnh có thể đã được xử lý. |
| “Retry INCR sau timeout luôn an toàn.” | Có thể tăng trùng nếu lần đầu đã chạy. |
| “MGET trên mọi key Cluster không có giới hạn slot.” | Multi-key phải tuân theo topology và ràng buộc slot. |
| “Pipeline nhiều shard có thứ tự tổng toàn cục.” | Không bảo đảm ordering giữa những server khác nhau. |
| “LIMIT của batch giải quyết GET một value cực lớn.” | Phải có giới hạn item/response hoặc schema khác. |
| “Tăng batch luôn giảm p99.” | Batch quá lớn có thể tăng thời gian chờ, GC và tail latency. |
| “Batch đủ 64 mới flush sẽ phù hợp traffic thấp.” | Cần flush theo thời gian hoặc nhu cầu latency. |
| “Tracking invalidation có thể nằm trong queue RAM vô hạn.” | Queue phải có backpressure và chiến lược khi mất connection. |

## 44. Checklist triển khai pipeline an toàn

- [ ] Đã chứng minh workload có lợi từ pipelining qua đo RTT/throughput?
- [ ] Các lệnh có độc lập, không có check-then-act cần nguyên tử?
- [ ] Đã so sánh built-in `MGET`/`MSET` với pipeline khi thích hợp?
- [ ] Có `MAX_COMMANDS_PER_BATCH` và giới hạn `MAX_REQUEST_BYTES`?
- [ ] Có `MAX_EXPECTED_REPLY_BYTES` và giới hạn size/value theo schema?
- [ ] Có xử lý **một command đơn lẻ** vượt budget?
- [ ] Có `MAX_BATCH_AGE` hoặc chính sách flush cho traffic thấp?
- [ ] Có **global in-flight budget** theo batch count/bytes ở JVM?
- [ ] Nếu nhiều connection/Cluster node, tổng budget đã cộng đúng chưa?
- [ ] Có backpressure, bounded queues, timeout và overload policy?
- [ ] Đã tính heap, direct memory, future count và GC khi đọc GET lớn?
- [ ] Có quan sát Redis output buffer với `CLIENT LIST`/`INFO clients`?
- [ ] Có connection Lettuce riêng nếu dùng `setAutoFlushCommands(false)`?
- [ ] Có đọc/xử lý từng kết quả, không giữ response list quá lâu?
- [ ] Có phân biệt timeout không rõ kết quả với lỗi trả về của một command?
- [ ] Có idempotency/reconciliation cho các phép tăng/append hoặc side effect?
- [ ] Redis Cluster có định tuyến và hash slot phù hợp?
- [ ] Có đo application p95/p99 chứ không chỉ QPS hoặc SLOWLOG?
- [ ] Có thử value size phân phối thực, big keys và network jitter?
- [ ] Nếu dùng client-side cache, tracking/invalidation/reconnect có được giám sát?
- [ ] Có kế hoạch shutdown, drain và release permit an toàn?
- [ ] Có tách rõ benchmark lab khỏi Redis phục vụ production?

## 45. Tổng kết

**Pipelining** cải thiện hiệu suất Redis khi nhiều lệnh phải đi qua mạng bằng cách giảm số lần ứng dụng chờ từng phản hồi. Tuy nhiên, chọn kích thước batch chỉ dựa vào **số command** có thể gây sai lầm nghiêm trọng: một batch 64 GET trả vài byte rất khác một batch 64 GET trả hàng chục MiB mỗi lệnh.

Một batcher vững chắc cần đồng thời giới hạn **số lệnh**, **byte request**, **byte reply dự kiến**, **thời gian chờ flush** và **số batch/byte đang in-flight**. Bộ đệm ở Java và Redis đều cần được quan sát; nếu producer nhanh hơn Redis hoặc chậm hơn khâu tiêu thụ phản hồi, backpressure và giới hạn queue là bắt buộc.

Trong ứng dụng Java, Lettuce và Jedis cung cấp các API bất đồng bộ/pipeline nhưng **không tự tạo atomicity hay exactly-once**. Redis Cluster còn có giới hạn hash slot và ordering giữa shard; timeout có thể để lại trạng thái không rõ khiến retry lệnh không idempotent nguy hiểm. Cách chọn batch đúng là **bắt đầu nhỏ, đo theo dữ liệu và lưu lượng thật, tăng có kiểm soát, đặt ngân sách memory có headroom và bảo vệ tail latency**, thay vì chạy theo một con số batch lớn nhất.

## Tài liệu tham khảo

- [Redis — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — cơ chế gửi nhiều lệnh, round-trip và bộ đệm phản hồi.
- [Redis — Client handling](https://redis.io/docs/latest/develop/reference/clients/) — hành vi client connections, buffer và giới hạn bộ nhớ.
- [Redis — CLIENT LIST](https://redis.io/docs/latest/commands/client-list/) — thông tin client, query/output buffers.
- [Redis — INFO](https://redis.io/docs/latest/commands/info/) — thống kê memory, clients, commandstats.
- [Redis — Redis benchmark](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) — cách đo Redis, giao thức và tùy chọn pipelining.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — phân biệt transaction với pipelining.
