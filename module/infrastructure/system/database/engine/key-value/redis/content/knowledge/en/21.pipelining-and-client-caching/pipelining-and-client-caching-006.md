# Lựa chọn pipeline, lệnh nhiều phần tử hoặc script trong Redis

Một ứng dụng Java có thể phải gọi Redis hàng chục đến hàng nghìn lần trong một request hoặc một tác vụ nền: lấy thông tin nhiều sản phẩm, ghi các field của một Hash, thêm hàng loạt phần tử vào Set, cập nhật cache, hay kiểm tra tồn kho trước khi trừ số lượng. Những công việc ấy đều liên quan đến **nhiều dữ liệu**, nhưng không phải cứ nhiều dữ liệu là phải dùng **pipeline**.

Redis có ba hướng tối ưu khác nhau:

1. **Lệnh nhiều phần tử (multi-element/multi-key command):** dùng một lệnh Redis vốn hỗ trợ nhiều key, field hoặc member, chẳng hạn `MGET`, `MSET`, `HMGET`, `HSET`, `SADD`, `ZADD` hoặc `LPUSH`.
2. **Pipelining:** gửi nhiều lệnh độc lập qua một hoặc một số kết nối mà không chờ từng phản hồi, giúp giảm round-trip mạng và tăng throughput, nhưng **không tự biến nhiều lệnh thành một giao dịch nguyên tử**.
3. **Lua script hoặc Redis Function:** đưa logic kiểm tra–quyết định–ghi vào Redis để thực thi trong một lần gọi, hữu ích khi các thao tác phụ thuộc kết quả trung gian và cần **không có client khác xen vào lúc script chạy**.

Ba kỹ thuật giải quyết những nút thắt khác nhau. Chọn nhầm có thể làm hệ thống phức tạp hơn mà vẫn chậm, hoặc gây lỗi đồng thời: pipeline hóa chuỗi `GET → kiểm tra → SET` vẫn không bảo vệ điều kiện; dùng `MGET` xuyên các hash slot trong Redis Cluster có thể lỗi; còn script quá dài có thể giữ Redis bận, khiến các client khác phải chờ.

Bài nằm trong chương **Pipeline và cache máy khách** của mô-đun Redis. Phần kiến thức sẽ kết nối các cấu trúc String, Hash, Set, Sorted Set, Streams, thiết kế khóa, TTL, cache, giao dịch, Redis Cluster, Java Lettuce và quan sát hiệu năng. Mục tiêu chính là xây được **quy tắc lựa chọn kỹ thuật theo tính độc lập, nguyên tử, độ trễ, kích thước batch và giới hạn tài nguyên**, không chỉ thuộc cú pháp lệnh.

> **Phạm vi:** Các ví dụ CLI sử dụng namespace `demo:choice:` trên Redis lab. Không chạy lệnh ghi/xóa hoặc benchmark trên instance dùng chung mà chưa đánh giá tải. Trong Redis Cluster, các lệnh nhiều key và script nhiều key có ràng buộc hash slot; khả năng fan-out hoặc pipelining của thư viện Java phụ thuộc bản driver.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **giảm round-trip**, **giảm số command**, **giảm lượng dữ liệu phản hồi** và **đảm bảo cập nhật nguyên tử**.
- Ưu tiên lệnh Redis nhiều phần tử khi chúng đã thể hiện đúng nghiệp vụ, ví dụ `MGET` thay nhiều `GET` hoặc `HSET` nhiều field thay nhiều `HSET` riêng.
- Giải thích pipeline tăng throughput nhưng không tự đảm bảo không có interleaving, không rollback và không loại bỏ lỗi từng command.
- Dùng một script Lua ngắn khi logic cần **đọc–kiểm tra–cập nhật nguyên tử**, và nhận biết những trường hợp `WATCH`/`MULTI` hoặc lệnh đơn tốt hơn.
- So sánh bảng chi phí mạng, CPU, RAM, kích thước phản hồi và rủi ro retry của ba kỹ thuật.
- Xử lý đúng response theo thứ tự, lỗi từng lệnh, timeout và các trường hợp kết quả thực thi chưa biết.
- Thiết kế pipeline có **batch size hữu hạn**, giới hạn in-flight và backpressure để tránh cạn bộ nhớ Redis/Java.
- Hiểu ràng buộc cùng hash slot của `MGET`/`MSET`, script nhiều key và cách client Cluster định tuyến pipeline.
- Phân biệt pipelining với **client-side caching** và cơ chế invalidation dựa trên `CLIENT TRACKING`.
- Thực hiện ví dụ Java Lettuce và lập kế hoạch benchmark có số đo p95/p99, throughput, memory và error rate.

## 2. Ba cách tổ chức công việc: nhìn từ Redis server

Giả sử một service cần đọc 100 khóa String độc lập:

```text
GET product:1
GET product:2
...
GET product:100
```

Có ba cách suy nghĩ:

- **Một lệnh nhiều key:** `MGET product:1 ... product:100`. Redis thực thi **một command** và trả array các giá trị theo thứ tự key. Phù hợp khi các key tương thích và cùng phạm vi thực thi của command.
- **Một pipeline 100 lệnh:** gửi 100 `GET` mà không chờ từng response. Redis vẫn thực thi **100 command**, nhưng client không phải trả chi phí chờ vòng mạng sau mỗi command.
- **Một script gọi 100 GET:** có thể thực hiện, nhưng chỉ là cách bao nhiều `GET` vào logic Redis. Nếu không có điều kiện nguyên tử cần thiết, script tăng độ phức tạp, có thể giữ server bận lâu và không nhất thiết tốt hơn `MGET`.

```mermaid
flowchart TD
    Start["Cần nhiều thao tác Redis"] --> Depends{"Một thao tác phụ thuộc<br/>kết quả của thao tác trước?"}
    Depends -->|"Có, cần kiểm tra rồi ghi nguyên tử"| Script["Script ngắn / Function<br/>hoặc WATCH + MULTI"]
    Depends -->|"Không"| Native{"Redis có một lệnh nhiều phần tử<br/>thể hiện đúng thao tác?"}
    Native -->|"Có"| Multi["Ưu tiên MGET, HMGET, MSET,<br/>HSET, SADD, ZADD..."]
    Native -->|"Không"| Pipe["Pipeline các lệnh độc lập<br/>theo batch hữu hạn"]
    Multi --> Measure["Đo latency, throughput,<br/>RAM và lỗi"]
    Pipe --> Measure
    Script --> Measure
```

Một câu hỏi quan trọng khác: **có yêu cầu nhìn thấy trạng thái đồng bộ giữa nhiều lệnh không?** Nếu có, pipeline thường chưa đủ; cần xem command nguyên tử, `MULTI/EXEC` hoặc script. Nếu không có yêu cầu đó, đừng trả giá phức tạp của transaction chỉ để giảm round-trip.

### 2.1. Bảng quyết định ngắn

| Tiêu chí | Lệnh nhiều phần tử | Pipeline | Lua script / Function |
| --- | --- | --- | --- |
| Số command Redis thực thi | Thường **1** | Vẫn là **N** | Một lời gọi script, bên trong có thể chạy nhiều command |
| Giảm round-trip ở client | **Có** | **Có** | **Có** |
| Gộp một thao tác thành đơn vị nguyên tử | **Có**, theo ngữ nghĩa command | **Không tự có** | **Có** về thứ tự thực thi của script |
| Dựa vào kết quả đọc để quyết định ghi trong cùng lượt | Chỉ nếu command hỗ trợ sẵn | **Không** | **Có** |
| Tự rollback khi lệnh phía sau lỗi | Không phải khái niệm của mọi command | **Không** | **Không** rollback side effect đã chạy |
| Có thể trả kết quả riêng cho từng tác vụ | Tùy lệnh, ví dụ `MGET` | **Có**, một reply mỗi command | Script tự định nghĩa response |
| Chi phí lập trình | Thường thấp | Vừa: quản lý batch, future và lỗi | Cao hơn: version, kiểm thử, runtime, timeout |
| Ràng buộc Cluster | Lệnh nhiều **key** cần phù hợp slot | Client có thể định tuyến theo node, không tự tạo transaction | Script khai báo KEYS và tuân thủ slot |
| Rủi ro batch quá lớn | Response/payload lớn | Queue, output buffer, in-flight memory | Server bị giữ bận khi script dài |

`MULTI/EXEC` không nằm trong ba lựa chọn chính nhưng có vị trí riêng: **nhiều lệnh được queue rồi EXEC không cho client khác xen vào**, song cũng không rollback mọi lỗi runtime. Có thể kết hợp `MULTI/EXEC` với pipelining khi client hỗ trợ.

## 3. Độ trễ mạng: tối ưu round-trip khác tối ưu CPU

Ký hiệu:

- `N`: số command mà ứng dụng phải thực hiện.
- `RTT`: round-trip time giữa client và Redis.
- `S`: tổng thời gian Redis xử lý các command.
- `T_ser`: thời gian serialize/deserialize, đóng gói và xử lý bytes.
- `T_wait`: thời gian queue hoặc chờ tài nguyên.

Trong một mô hình **đơn giản để hiểu trực giác**, nếu client gửi từng command và đợi kết quả mới gửi command tiếp theo:

\[
T_{\mathrm{sequential}} \approx N \times RTT + S + T_{\mathrm{ser}} + T_{\mathrm{wait}}
\]

Với pipeline gửi một batch mà không phải đợi từng reply:

\[
T_{\mathrm{pipeline}} \approx RTT_{\mathrm{batch}} + S + T_{\mathrm{ser}} + T_{\mathrm{wait}}
\]

Đây là phép gần đúng, **không phải bảo đảm latency**. Payload lớn, socket buffers, số lần flush, TCP congestion, server CPU, command blocking và kích thước batch ảnh hưởng kết quả thực.

Ví dụ mang tính minh họa:

- 50 `GET` độc lập, RTT trung bình 3 ms.
- Nếu client chờ từng GET, riêng chi phí vòng mạng đã có thể khoảng `50 × 3 = 150 ms`.
- Với một pipeline, client có thể giảm phần chờ vòng mạng lặp lại; **Redis vẫn thực thi 50 GET** và vẫn phải gửi 50 phản hồi.
- `MGET` có thể giảm thêm chi phí parser/dispatch của nhiều command và cho một array phản hồi, nhưng cần kiểm tra điều kiện cùng slot và kích thước payload.

### 3.1. Throughput, latency và tải server là ba phép đo khác nhau

- **Throughput:** số operation hoàn thành trên một giây, thường đo ops/s.
- **Latency:** thời gian từ lúc client gửi yêu cầu logic tới lúc nhận/hoàn tất kết quả, quan tâm p50, p95 và p99.
- **CPU/server work:** số command, loại thao tác, số phần tử duyệt/trả và chi phí serialization bên Redis.

Một pipeline rất sâu có thể làm **throughput tăng** trong khi **p99 latency tăng** do queuing. Một `MGET` với 1 triệu key cũng có thể gây response khổng lồ dù chỉ một command.

**Chọn theo SLA nghiệp vụ, không chỉ theo bảng ops/s đẹp nhất.**

## 4. Ưu tiên lệnh Redis nhiều phần tử khi ngữ nghĩa phù hợp

Redis có nhiều command hỗ trợ nhiều key, field hoặc member. Nhiều lần lựa chọn tối ưu nhất không phải pipeline hay Lua mà là **dùng đúng command đã có**.

### 4.1. String: `MGET` thay nhiều `GET`

```bash
redis-cli MSET demo:choice:product:a "A" \
               demo:choice:product:b "B" \
               demo:choice:product:c "C"

redis-cli MGET demo:choice:product:a \
               demo:choice:product:missing \
               demo:choice:product:c
```

Kết quả theo **đúng thứ tự key đầu vào**:

```text
1) "A"
2) (nil)
3) "C"
```

Những điều cần nhớ:

- `MGET` trả **một vị trí cho mỗi key**; key thiếu thường cho null.
- Key đang có kiểu dữ liệu không phải String cũng có thể được biểu diễn bằng null trong kết quả `MGET` thay vì lỗi toàn bộ command theo ngữ nghĩa Redis; ứng dụng cần phân biệt nếu schema quan trọng.
- `MGET` là một command trên node phù hợp nên không bị lệnh client khác xen vào **giữa quá trình thực thi command đó**.
- Với Redis Cluster, một `MGET` nguyên gốc nhiều key phải đáp ứng quy tắc **cùng hash slot**. Một số Cluster client có thể tự tách request thành nhiều lệnh theo node, nhưng khi đó không còn là snapshot nguyên tử toàn cục.

Một màn hình cần 20 key có thể dùng `MGET`; một job cần 1 triệu key cần **chia batch**, vì chính array kết quả cũng có thể trở thành nút thắt.

### 4.2. `MSET` và `MSETNX`: tính nguyên tử ở cấp command

```bash
redis-cli MSET demo:choice:stock:a 10 demo:choice:stock:b 20
redis-cli MGET demo:choice:stock:a demo:choice:stock:b
```

Trên standalone, `MSET` cập nhật nhiều String key trong **một command nguyên tử**. Đây là khác biệt nghiệp vụ so với pipeline gồm nhiều `SET`: pipeline cho phép những client khác nhìn thấy trạng thái giữa các lệnh độc lập.

Với `MSETNX`:

```bash
redis-cli MSETNX demo:choice:new:a first demo:choice:new:b second
redis-cli MSETNX demo:choice:new:a changed demo:choice:new:c third
```

Khi lần đầu chạy trên các key chưa tồn tại, lệnh có thể trả `1` và tạo cả hai key. Lần thứ hai gặp `demo:choice:new:a` đã có nên trả `0` và **không ghi bất kỳ key nào** của lệnh thứ hai. `MSETNX` có tính **all-or-none theo điều kiện key chưa tồn tại** trong phạm vi command, không tự hỗ trợ điều kiện tùy ý như “stock còn ít nhất 5”.

**TTL:** `MSET` ghi đè value String và có thể xóa TTL trước đó của key giống logic `SET` thông thường. Nếu TTL cần giữ, phải thiết kế đường ghi phù hợp; một pipeline chứa `SET` rồi `EXPIRE` **không** biến hai lệnh thành một command nguyên tử. Nếu mỗi String cần TTL, `SET key value EX seconds` là lựa chọn một lệnh tốt.

### 4.3. Hash: `HMGET` và `HSET` nhiều field

```bash
redis-cli HSET demo:choice:user:42 name "Linh" tier "gold" points 120
redis-cli HMGET demo:choice:user:42 name points unknown
redis-cli HGETALL demo:choice:user:42
```

- `HSET` hỗ trợ nhiều cặp field/value **trong cùng một Hash key**, trả số field **được thêm mới**, không mặc định đếm field vừa thay giá trị.
- `HMGET` lấy **field được yêu cầu**, giữ đúng thứ tự field và trả null cho field thiếu.
- `HGETALL` lấy mọi field, dễ tốn RAM/network nếu Hash rất lớn.
- Trong Redis Cluster, một Hash key vẫn nằm trên một slot; thao tác nhiều **field trong một key** không gặp vấn đề nhiều key khác slot như `MGET`.

Nếu cần đọc 5 field trong một Hash có 10.000 field, `HMGET` thường diễn đạt nhu cầu tốt hơn pipeline 5 `HGET` hoặc `HGETALL` rồi lọc ở Java.

### 4.4. Set, Sorted Set và List: thêm nhiều member trong một command

```bash
redis-cli SADD demo:choice:tags backend redis java
redis-cli ZADD demo:choice:rank 100 user:1 90 user:2 110 user:3
redis-cli RPUSH demo:choice:events first second third
redis-cli LPUSH demo:choice:events newest another
```

- `SADD` nhận nhiều member, **loại trùng** theo ngữ nghĩa Set.
- `ZADD` nhận nhiều cặp score/member, cùng member sẽ được cập nhật, không tạo bản ghi song song.
- `RPUSH` với nhiều value giữ thứ tự append trái–phải theo input.
- `LPUSH` đẩy các value lần lượt vào **đầu List**: khi có nhiều value, thứ tự nhìn từ đầu List có thể **đảo** so với thứ tự các argument.
- Các thao tác trong **một command** có tính nguyên tử cấp lệnh; không cần dùng script chỉ để thêm ba thành viên nếu lệnh gốc đã hỗ trợ.

Nếu nghiệp vụ cần “thêm member vào Set A, xóa member khỏi Set B và cập nhật Hash C” thì một lệnh `SADD` không đủ vì đó là **ba thao tác khác nhau**; cần xem transaction/script.

### 4.5. Xóa nhiều key: `DEL` và `UNLINK`

```bash
redis-cli DEL demo:choice:product:a demo:choice:product:b
redis-cli UNLINK demo:choice:product:c demo:choice:new:b
```

- `DEL` xóa key khỏi keyspace; với dữ liệu lớn, việc thu hồi bộ nhớ có thể làm lệnh tốn thời gian.
- `UNLINK` tách key khỏi keyspace ở đường thực thi chính và hỗ trợ **thu hồi bộ nhớ bất đồng bộ**, có thể giảm thời gian chặn so với giải phóng đồng bộ.
- `UNLINK` **không** có nghĩa `MEMORY USAGE`/RSS của toàn Redis giảm tức thì; bộ nhớ cần thời gian được xử lý.
- `DEL/UNLINK` nhiều key trong Cluster cũng chịu ràng buộc của một lệnh nhiều key; đừng giả định một command có thể xóa bất kỳ key ở các slot khác nhau.

**Tóm lại:** có một command thể hiện chính xác nghiệp vụ thì hãy đánh giá nó trước khi thiết kế pipeline hoặc Lua.

## 5. Pipelining thực chất là gì?

Không pipeline (tuần tự đợi phản hồi):

```text
Client                     Redis
  | ---- GET a -----------> |
  | <--- value(a) --------- |
  | ---- GET b -----------> |
  | <--- value(b) --------- |
  | ---- GET c -----------> |
  | <--- value(c) --------- |
```

Pipeline (gửi một nhóm mà không đợi từng reply):

```text
Client                     Redis
  | ---- GET a -----------> |
  | ---- GET b -----------> |
  | ---- GET c -----------> |
  | <--- value(a) --------- |
  | <--- value(b) --------- |
  | <--- value(c) --------- |
```

Redis **vẫn xử lý ba command** và gửi ba reply. Pipelining chủ yếu tận dụng **network batching**, không phải biến ba command thành một lệnh server.

### 5.1. Những đặc tính cần hiểu

1. Trong một connection, các command được gửi theo thứ tự và response tương ứng được nhận theo thứ tự lệnh trên connection đó.
2. Không cần đợi response của lệnh trước để phát lệnh sau.
3. Những command độc lập nên được lựa chọn; không thể dùng dữ liệu chưa nhận từ `GET` để quyết định một `SET` ở Java trong cùng lần pipeline.
4. Không có bảo đảm tự động rằng những client khác không gửi lệnh được thực thi **giữa các command** của pipeline.
5. Một command sai kiểu/argument có thể trả lỗi trong khi những command khác đã thành công.
6. Server/client có thể tích lũy dữ liệu command, pending futures và **output buffers**; cần giới hạn kích thước và số lệnh in flight.

### 5.2. Pipeline giúp gì khi có nhiều loại lệnh độc lập?

Một request có thể cần:

```text
GET demo:choice:profile:42
SCARD demo:choice:followers:42
ZREVRANK demo:choice:rank user:42
TTL demo:choice:session:42
```

Không có một command đa mục đích tương đương bốn truy vấn khác kiểu này. Nếu các kết quả **không phụ thuộc lẫn nhau** và cùng scope connection/node, pipeline là cách giảm số lần đợi round-trip mà vẫn giữ response riêng theo command.

Không cần viết script chỉ để gom bốn phép đọc độc lập trừ khi có yêu cầu snapshot nguyên tử hoặc hạn chế quan trọng khác.

### 5.3. Pipeline không có khóa hoặc transaction ngầm

Sai lầm thường gặp:

```text
Pipeline:
  GET balance
  DECRBY balance 10
```

Dù cùng pipeline, `DECRBY` không phụ thuộc giá trị GET trong Redis. Một client khác có thể làm balance thay đổi; pipeline không thực thi điều kiện “chỉ trừ khi balance đủ”.

Lệnh này còn có thể đưa balance âm khi không đủ tiền. Đó là vấn đề **ngữ nghĩa đồng thời**, không phải chi phí RTT.

## 6. Khi pipeline không phù hợp dù có nhiều command

Có ít nhất năm trường hợp phải cân nhắc kỹ:

### 6.1. Mỗi lệnh cần kết quả của lệnh trước

Ví dụ:

```text
GET stock:item:42
nếu stock >= 2: DECRBY stock:item:42 2
```

Client không biết có nên gửi `DECRBY` cho tới khi đã nhận GET. Nếu cố gửi đồng thời trong pipeline, logic kiểm tra bị bỏ qua.

Lựa chọn:

- `WATCH` + đọc giá trị + `MULTI/EXEC`, retry khi conflict.
- Lua/Redis Function ngắn kiểm tra–trừ trong Redis.
- Lệnh đơn có điều kiện nếu Redis đã cung cấp đúng hành vi cần dùng.

### 6.2. Nhóm ghi phải không có trạng thái trung gian

Ví dụ cần:

```text
LPUSH recent:42 event
LTRIM recent:42 0 99
```

Pipeline làm nhanh hơn đường mạng, nhưng một reader có thể thấy List vượt 100 phần tử giữa hai lệnh. Nếu phải đảm bảo reader không quan sát trạng thái trung gian, dùng `MULTI/EXEC` hoặc script ngắn.

### 6.3. Một command đã có thể làm trọn công việc

`MGET` thường tốt hơn pipeline hàng chục `GET` trong cùng phạm vi key hợp lệ vì giảm cả round-trip và số command mà server phải phân tích/dispatch.

Tuy nhiên, điều đó **không** có nghĩa MGET luôn tốt hơn trong mọi trường hợp: command có tập key quá lớn, key khác slot hoặc giá trị trả về rất nặng có thể làm cách chia batch hiệu quả hơn.

### 6.4. Batch quá lớn tạo áp lực RAM

Một pipeline 500.000 `GET` có thể khiến:

- Client tạo hàng trăm nghìn future/object để giữ request và response.
- Redis cần output buffer lớn vì client chưa nhận hết reply.
- Mạng truyền payload khổng lồ, phát sinh backpressure hoặc client timeout.
- Một số command nặng gây head-of-line blocking cho các command khác.

Chia pipeline theo batch hữu hạn, giới hạn số bytes và số request chưa hoàn thành.

### 6.5. Có rủi ro retry không idempotent

Các lệnh `INCR`, `LPUSH`, `ZINCRBY` là ví dụ **không idempotent** nếu lặp lại mù.

Sau khi client gửi một pipeline và mất kết nối, có thể có command đã chạy, một số chưa chạy và response không còn. Retry toàn bộ pipeline có thể tạo **tác động trùng**. Cần idempotency key/transaction ID, cơ chế đối soát hoặc thiết kế lệnh phù hợp.

## 7. Script Lua và Redis Functions: ưu tiên khi logic cần nguyên tử

Lua script chạy trong Redis và có thể gọi nhiều command, kiểm tra kết quả rồi quyết định nhánh tiếp theo. Đây là điểm pipeline không thể thay thế.

### 7.1. Ví dụ: trừ tồn kho chỉ khi còn đủ

Giả định một String key chứa tồn kho số nguyên không âm. Yêu cầu: chỉ trừ số lượng `qty` nếu stock hiện tại đủ, và không cho phép stock âm do hai client cùng đặt hàng.

```lua
local stockKey = KEYS[1]
local qty = tonumber(ARGV[1])

-- Kiểm tra đầu vào trước khi có side effect.
if not qty or qty < 1 or qty ~= math.floor(qty) then
    return redis.error_reply('INVALID_QUANTITY')
end

local raw = redis.call('GET', stockKey)
if raw == false then
    return -1  -- key tồn kho chưa được tạo
end

local current = tonumber(raw)
if not current or current < 0 or current ~= math.floor(current) then
    return redis.error_reply('INVALID_STOCK')
end

if current < qty then
    return 0  -- không đủ hàng; không trừ
end

redis.call('DECRBY', stockKey, qty)
return 1      -- đặt chỗ thành công
```

**Hợp đồng kết quả:**

| Giá trị | Nghĩa |
| --- | --- |
| `1` | Đã trừ tồn kho thành công |
| `0` | Không đủ tồn kho; không thay đổi |
| `-1` | Chưa có key tồn kho |
| Error reply | Input hoặc kiểu dữ liệu không hợp lệ |

Lệnh GET và DECRBY được chạy trong cùng script, **không có client khác chen vào giữa phần kiểm tra và cập nhật**. Nếu chỉ dùng pipeline `GET` rồi `DECRBY`, không đạt được điều kiện nguyên tử này.

### 7.2. Thử script trên Redis lab

Trước tiên:

```bash
redis-cli SET demo:choice:stock:item42 2
```

Có thể gửi một script ngắn trực tiếp qua `EVAL`:

```bash
redis-cli EVAL "local q=tonumber(ARGV[1]); if not q or q<1 or q~=math.floor(q) then return redis.error_reply('INVALID_QUANTITY') end; local raw=redis.call('GET',KEYS[1]); if raw==false then return -1 end; local n=tonumber(raw); if not n or n<0 or n~=math.floor(n) then return redis.error_reply('INVALID_STOCK') end; if n<q then return 0 end; redis.call('DECRBY',KEYS[1],q); return 1" 1 demo:choice:stock:item42 1

redis-cli GET demo:choice:stock:item42
```

Nếu không có writer khác, kết quả `EVAL` là `1` và stock còn `1`. Chạy `EVAL` lần thứ hai với `qty=2` sẽ trả `0` và stock vẫn bằng `1`.

**Đây chỉ là ví dụ kiểm tra stock.** Nó chưa có idempotency theo order ID, chưa giữ chỗ có thời hạn, chưa xử lý rollback đơn hàng hoặc side effect từ database bên ngoài.

### 7.3. Script không rollback mọi side effect khi lỗi runtime

Redis đảm bảo script **chạy không bị lệnh client khác xen vào** trên node thực thi, nhưng không cung cấp rollback tổng quát nếu script đã ghi rồi gặp lỗi.

Ví dụ sai:

```lua
redis.call('DECRBY', KEYS[1], 1)
redis.call('LPUSH', KEYS[2], ARGV[1])  -- Có thể WRONGTYPE
return 1
```

Nếu `DECRBY` thành công và `LPUSH` lỗi vì `KEYS[2]` là String, lượng stock đã bị trừ có thể vẫn giữ. Cần validate trước khi ghi, định nghĩa dữ liệu theo schema và xây idempotent recovery. Không suy ra “script atomic” đồng nghĩa SQL rollback.

### 7.4. Redis Functions thay đổi vòng đời mã, không thay ngữ nghĩa thực thi

Trên bản Redis hỗ trợ Functions (từ Redis 7.0), có thể dùng `FUNCTION LOAD` và `FCALL` để triển khai logic Lua được quản lý ở server. Lựa chọn này hữu ích khi nhiều service gọi cùng nghiệp vụ và cần quản lý code/version.

Nhưng một Function:

- Vẫn chịu quy tắc Redis execution, kiểu RESP, ACL và khả năng đồng thời.
- Không biến tác động ngoài Redis thành transaction phân tán.
- Không tự rollback những thay đổi trước khi có lỗi runtime.
- Vẫn cần test và kế hoạch nâng cấp/rollback function logic.

Một script `EVAL` đơn giản đủ cho lab; Functions phù hợp hơn khi muốn quản trị vòng đời nhiều đoạn logic ổn định và version hóa ở production.

## 8. Pipeline, MULTI/EXEC, WATCH và Lua: bốn ngữ nghĩa khác nhau

| Công cụ | Mục tiêu | Bảo đảm chính | Không tự đảm bảo |
| --- | --- | --- | --- |
| **Lệnh đơn nhiều phần tử** | Một thao tác trên nhiều phần tử/key | Atomicity ở cấp command | Điều kiện nghiệp vụ tùy ý, hỗ trợ mọi tổ hợp key |
| **Pipeline** | Giảm đợi RTT giữa nhiều command | Giữ reply riêng theo command đã gửi | Không interleaving, rollback, CAS |
| **MULTI/EXEC** | Gom các command thành nhóm thực thi không bị xen lệnh | Chạy các command đã queue theo thứ tự trong EXEC | Rollback lỗi runtime, đọc result trung gian để rẽ nhánh |
| **WATCH + MULTI/EXEC** | Optimistic concurrency cho read–modify–write | Hủy EXEC khi key được WATCH thay đổi theo luật Redis | Không conflict cao, retry thành công vô hạn |
| **Lua/Function** | Kiểm tra–tính toán–ghi bên Redis | Chạy logic ngắn mà client khác không xen vào | SQL-style rollback, exactly-once side effect ngoài Redis |

### 8.1. MULTI/EXEC có thể kết hợp với pipeline

`MULTI` và `EXEC` đặt **ranh giới nguyên tử về lịch thực thi**. Client có thể gửi `MULTI`, các command và `EXEC` theo dạng pipeline trên cùng connection để giảm round trip, nếu thư viện hỗ trợ quản lý response chính xác.

```text
MULTI
LPUSH recent:42 event
LTRIM recent:42 0 99
EXEC
```

Trong pipeline này, các lệnh giữa `MULTI` và `EXEC` sẽ nhận `QUEUED`, còn `EXEC` trả **mảng kết quả thực thi**. Không coi `QUEUED` là kết quả update thành công.

### 8.2. WATCH không phải một bước “pipeline toàn bộ rồi quên”

`WATCH` được dùng **trước MULTI**, và client cần đọc dữ liệu rồi quyết định lệnh tiếp theo. Vì phải chờ để kiểm tra kết quả đọc, không thể gom ngây thơ cả chuỗi `WATCH, GET, kiểm tra ở Java, MULTI, EXEC` vào một pipeline không có điểm xử lý trung gian.

Lua/Function có thể tránh nhiều vòng đọc–retry với các điều kiện ngắn, nhưng phải giới hạn thời gian script và đánh giá chi phí thay đổi code.

## 9. Tình huống lựa chọn 1: làm nóng cache cho nhiều sản phẩm

**Yêu cầu:** Một endpoint cần nội dung cache cho 20 product ID khác nhau.

### Nếu mỗi product là một String key, cùng phạm vi hợp lệ

```text
MGET product:{catalog}:1 product:{catalog}:2 ... product:{catalog}:20
```

Nếu các key cùng hash tag `{catalog}`, chúng thuộc cùng slot trong Redis Cluster. Nhưng **chọn cùng tag chỉ để làm MGET** có thể tập trung nhiều dữ liệu trên một shard; đừng ép cả catalog rất lớn về một slot nếu cần scale ngang.

### Nếu các key phân tán qua nhiều slot

- Cluster-aware client có thể tự phân chia nhiều `GET` theo node hoặc hỗ trợ fan-out cho một API multi-key ở tầng client, tùy thư viện.
- Có thể chạy **pipeline theo từng node** hoặc thực hiện asynchronous fan-out với bounded concurrency.
- Không gọi một `MGET` Redis nguyên gốc cho các key ở slot khác nhau rồi kỳ vọng Cluster tự thực hiện một transaction xuyên node.

### Nếu dữ liệu đã nằm trong Hash theo nhóm

```bash
redis-cli HSET demo:choice:catalog:small p1 "item-1" p2 "item-2" p3 "item-3"
redis-cli HMGET demo:choice:catalog:small p1 p3
```

`HMGET` là một command có nhiều field trong một key. Tuy nhiên, việc gom mọi product vào một Hash khổng lồ có thể tạo hot key và làm khó TTL riêng cho từng product. Nên chọn theo vòng đời/key access thực tế.

**Kết luận:** Ưu tiên command nhóm **trong phạm vi tự nhiên của dữ liệu**, không tái thiết kế toàn bộ keyspace chỉ để giảm vài RTT.

## 10. Tình huống lựa chọn 2: nhiều phép đọc độc lập khác kiểu

**Yêu cầu:** Hiển thị trang hồ sơ user:

- `GET` tên hiển thị đã cache.
- `SCARD` số người theo dõi.
- `ZSCORE` điểm hiện tại.
- `TTL` phiên đăng nhập.
- `HGET` cấp thành viên trong Hash.

Không có một lệnh Redis đơn hỗ trợ đúng năm truy vấn khác kiểu. Nếu chúng độc lập, dùng pipeline/futures:

```text
queue GET profile:user42
queue SCARD followers:user42
queue ZSCORE leaderboard user42
queue TTL session:user42
queue HGET metadata:user42 tier
flush / await responses
```

Nhưng cần hai cảnh báo:

1. Các kết quả **không phải snapshot toàn cục**. Client khác có thể cập nhật giữa các command, nên điểm và hạng hoặc số lượng followers có thể thuộc những thời điểm khác nhau.
2. Trên Cluster, key có thể nằm ở các shard khác nhau. Cần driver định tuyến theo node, chứ không tự gửi một connection standalone tới node bất kỳ.

Nếu nghiệp vụ yêu cầu số điểm và mức thành viên phải khớp một phiên bản, cần thiết kế consistency/version hoặc gom trạng thái phù hợp, không chỉ pipeline.

## 11. Tình huống lựa chọn 3: ghi nhiều field và giới hạn List

### Cập nhật các field của một Hash

```bash
redis-cli HSET demo:choice:order:1001 status packed updatedBy worker-a retryCount 0
```

Đây là một **command nhiều field**, thường là lựa chọn rõ ràng hơn pipeline ba `HSET` độc lập.

### Thêm event rồi giữ 100 event cuối

```text
MULTI
LPUSH demo:choice:recent:42 event-1001
LTRIM demo:choice:recent:42 0 99
EXEC
```

`LPUSH` và `LTRIM` là **hai command** cần ranh giới nguyên tử nếu reader không được thấy List lớn hơn 100 giữa hai thao tác. Dùng transaction (có thể pipelined) hoặc script ngắn.

Nếu chỉ cần thêm một loạt event vào một List, `LPUSH`/`RPUSH` nhận nhiều value **trong một lệnh**, không cần ba `LPUSH` riêng.

### Không nhầm giới hạn số phần tử với TTL

`LTRIM` giới hạn số phần tử trong List; `EXPIRE` xóa **cả key** khi đến hạn. Một pipeline `LPUSH + EXPIRE` không đảm bảo hai bước được thấy nguyên tử. Nếu nghiệp vụ bắt buộc cả ghi và TTL cùng đúng, cần transaction/script hoặc chọn một command đơn đã hỗ trợ expiry theo ngữ nghĩa tương đương.

## 12. Tình huống lựa chọn 4: kiểm tra điều kiện trước khi ghi

Ba ví dụ yêu cầu logic nguyên tử:

1. Trừ stock khi còn đủ.
2. Chỉ tăng quota nếu chưa vượt limit.
3. Đặt trạng thái `paid` chỉ khi order đang là `pending`.

Đây không chỉ là bài toán network. Nếu hai client cùng đọc giá trị cũ, việc gửi nhanh bằng pipeline **không sửa được race condition**.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    A->>R: GET stock -> 1
    B->>R: GET stock -> 1
    A->>R: DECR stock -> 0
    B->>R: DECR stock -> -1
    Note over R: Pipeline không tự kiểm tra điều kiện
```

Một script kiểm tra trước ghi như mục 7 là cách dễ hiểu để bảo vệ **một key**. Nếu có nhiều key phải thay cùng nhau, thiết kế script/transaction phải đáp ứng giới hạn slot và validation.

**Quan trọng:** Với yêu cầu “mỗi đơn hàng chỉ được trừ kho đúng một lần”, chỉ kiểm tra `stock >= qty` vẫn chưa đủ khi client retry sau timeout. Cần thêm order ID/idempotency key hoặc kiểm soát nghiệp vụ ở nguồn dữ liệu đích.

## 13. Redis Cluster: chọn kỹ thuật theo hash slot

Trong Redis Cluster, key được chia vào **16.384 hash slot**. Điều đó làm sự lựa chọn giữa multi-key command, pipeline và script thay đổi.

### 13.1. `MGET`/`MSET` và lệnh nhiều key

Một lệnh Redis nhiều key, như `MGET keyA keyB`, thông thường cần **mọi key nằm cùng hash slot**. Nếu khác slot, Redis Cluster trả lỗi `CROSSSLOT`.

```bash
# Chỉ chạy với Redis Cluster lab ở cổng minh họa 7000.
redis-cli -c -p 7000 CLUSTER KEYSLOT 'demo:choice:{user42}:profile'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'demo:choice:{user42}:settings'
```

Hai key cùng hash tag `{user42}` có cùng slot. Không tự cho rằng hai key chung tiền tố `demo:choice:` sẽ ở cùng slot nếu không có hash tag.

### 13.2. Pipeline có thể fan-out theo nhiều connection/node

Một cluster-aware Java client có thể phân phối các command độc lập tới đúng shard và pipeline/async theo node. Tuy vậy:

- Mỗi node xử lý command trên node của nó.
- Không có một thứ tự **toàn cục xuyên node** tương đương một transaction.
- Lỗi topology, `MOVED`/`ASK`, reconnect hoặc failover có thể ảnh hưởng những request đang in flight.
- Driver có thể tự retry một số command; cần đánh giá an toàn khi command có side effect.

Không tự tái triển khai định tuyến slot bằng cách gửi thủ công mọi lệnh tới một primary. Dùng client Cluster-aware và đo hoạt động thực tế.

### 13.3. Script nhiều key cần KEYS khai báo và cùng slot

```text
cart:{user42}:stock
cart:{user42}:reservations
cart:{user42}:dedup
```

Script cần các key này nên nhận chúng qua `KEYS` và thiết kế chúng ở cùng slot theo đúng phạm vi nghiệp vụ.

Không gom mọi user vào một hash tag `{global}` chỉ để tránh `CROSSSLOT`, vì điều đó có thể biến một slot thành điểm nghẽn về RAM/CPU.

### 13.4. Atomicity không truyền qua shard

Một pipeline nhiều node không tạo transaction phân tán. Script trong một shard cũng không tự cập nhật nguyên tử một key ở shard khác. Nếu một nghiệp vụ đòi thay nhiều shard hoặc Redis và database ngoài, cần quy trình nhất quán/idempotency ở tầng hệ thống, không chỉ tối ưu RTT.

## 14. Client-side caching: có liên quan nhưng không thay pipeline

**Client-side caching** giữ một số giá trị Redis ở bộ nhớ của ứng dụng, giúp một lần đọc cache hit có thể **không phải gửi command tới Redis**. Đây là đích tối ưu **khác** với pipelining:

- **Pipeline:** gửi **nhiều command** hiệu quả hơn.
- **MGET:** gửi **ít command hơn** cho cùng một loại thao tác.
- **Client-side caching:** trong trường hợp cache hit, **không gửi command đọc** đó.
- **Script:** giải quyết **logic phụ thuộc dữ liệu và atomicity**, không phải cache hit.

### 14.1. Cache hit, cache miss và invalidation

```mermaid
flowchart TD
    Request["Java cần profile:user42"] --> Local{"Cache cục bộ có giá trị hợp lệ?"}
    Local -->|"Có"| Hit["Trả từ RAM của Java"]
    Local -->|"Không"| Redis["GET / MGET Redis"]
    Redis --> Populate["Lưu cache cục bộ theo chính sách"]
    Populate --> Answer["Trả kết quả"]
    Writer["Client khác ghi key"] --> Invalidate["Redis CLIENT TRACKING<br/>gửi invalidation theo cấu hình"]
    Invalidate --> Local
```

Redis có **server-assisted client-side caching** thông qua `CLIENT TRACKING` (Redis 6.0 trở lên). Redis có thể theo dõi những key client đã đọc và gửi thông báo khi dữ liệu liên quan bị thay đổi, để client loại bỏ giá trị cũ. Cách nhận invalidation, connection nào nhận và phạm vi tracking phụ thuộc cấu hình RESP2/RESP3, `REDIRECT`, `BCAST`, `NOLOOP` và driver.

### 14.2. Ví dụ khái niệm với RESP3

Trên một connection Redis lab có RESP3:

```redis
CLIENT TRACKING ON
GET demo:choice:product:a
```

Một connection khác sửa key:

```bash
redis-cli SET demo:choice:product:a updated
```

Connection đang tracking có thể nhận **invalidation push** cho key đã đọc. Nhưng khả năng hiển thị, xếp hàng và xử lý thông báo phụ thuộc CLI/driver. Không coi hai lệnh ở trên là một test hoàn chỉnh về consistency nếu không kiểm tra receiver/client cache.

**Không tự viết RESP parser đơn giản rồi giả định response pipeline chỉ gồm kết quả GET/SET**: với RESP3 có thể có thông báo push/invalidation bất đồng bộ. Dùng driver hỗ trợ RESP3/tracking và định nghĩa thứ tự xử lý rõ ràng.

### 14.3. Cache cục bộ có thể stale dù dùng pipeline nhanh

Một pipeline nhiều GET nhanh không tránh trường hợp có writer thay đổi dữ liệu **ngay sau khi đọc**. Client-side caching cần cơ chế invalidation/TTL/version, không thể suy ra “đọc trong cùng pipeline” sẽ cho snapshot bền vững.

Nếu dùng `NOLOOP` khi tracking để không nhận invalidation do **chính client** tạo ra, ứng dụng phải tự cập nhật/xóa cache cục bộ sau các lệnh ghi của mình. Với lệnh ghi không idempotent hoặc timeout chưa rõ kết quả, cần đối soát trạng thái để tránh giữ dữ liệu cũ.

### 14.4. Batch khi cache miss

Khi nhiều key bị cache miss cùng lúc, một service có thể:

1. Xác định danh sách ID thực sự cần nạp lại.
2. Dùng `MGET` cho nhóm key tương thích cùng slot, hoặc pipeline các `GET` độc lập theo node/batch.
3. Đọc phản hồi đúng vị trí key và xử lý nil/missing key.
4. Nạp cache cục bộ với version/TTL và xử lý invalidation phát sinh trong quá trình fetch.
5. Không để một đợt miss lớn gây **cache stampede**; có thể dùng single-flight, TTL jitter hoặc giới hạn concurrency.

Đây là điểm kết hợp tự nhiên giữa client-side caching và kỹ thuật batching, nhưng **tính đúng đắn của cache** vẫn phải được thiết kế riêng.

## 15. Java Lettuce: ví dụ pipeline có giới hạn

Lettuce có API bất đồng bộ và cơ chế điều khiển flush trên connection. Ví dụ dưới đây minh họa **pipeline 5 phép tăng độc lập** trong một batch, không yêu cầu Lua. Giả định Java 17, `lettuce-core` tương thích, Redis standalone lab ở `127.0.0.1:6379`.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettucePipelineExample {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisAsyncCommands<String, String> redis = connection.async();
            String prefix = "demo:choice:java:counter:";
            List<RedisFuture<Long>> replies = new ArrayList<>();

            // Dùng một connection dành riêng cho batch này.
            connection.setAutoFlushCommands(false);
            try {
                for (int i = 1; i <= 5; i++) {
                    replies.add(redis.incr(prefix + i));
                }

                // Gửi các command đã được buffer mà không đợi từng reply.
                connection.flushCommands();
            } finally {
                // Khôi phục chế độ bình thường trước thao tác khác.
                connection.setAutoFlushCommands(true);
            }

            // Kết quả vẫn riêng từng command; kiểm tra từng future.
            for (int i = 0; i < replies.size(); i++) {
                Long value = replies.get(i).get(3, TimeUnit.SECONDS);
                System.out.println("counter " + (i + 1) + " = " + value);
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Điểm quan trọng:

- `setAutoFlushCommands(false)` giữ nhiều command trước khi phát đi; `flushCommands()` chuyển batch xuống network.
- Mỗi `redis.incr` vẫn là **một lệnh INCR** riêng, không được gộp thành một lệnh nguyên tử cho cả năm key.
- `RedisFuture` phải được kiểm tra lỗi/timeout **riêng**, không chỉ đợi một Future rồi suy các Future khác thành công.
- Không chia sẻ connection đã tắt auto-flush cho nhiều request/thread không được điều phối; trạng thái flush là của **connection**.
- Chương trình chỉ minh họa một batch nhỏ và **không có idempotency**: retry khi chưa biết INCR nào đã chạy có thể làm counter tăng trùng.
- Khi số lượng task lớn, không lưu danh sách Future không giới hạn và không gửi batch mới nếu backlog chưa được xử lý.

### 15.1. Dùng lệnh nhiều key/field trực tiếp khi thích hợp

Nếu chỉ cần các String key cùng slot, Java client có thể gọi `mget` theo API đồng bộ/bất đồng bộ. Nếu cần Hash field:

```java
// Giả định đã có RedisCommands<String, String> redisSync
// trên một connection hợp lệ và các field ở cùng một Hash key.
String tier = redisSync.hget("demo:choice:user:42", "tier");

// Khi cần nhiều field, dùng HMGET thay vì nhiều HGET độc lập.
// redisSync.hmget("demo:choice:user:42", "name", "tier", "points");
```

Đây là trích đoạn minh họa API, **không phải class Java độc lập** vì biến `redisSync` được giả định. Khi muốn đo hiệu năng, phải dùng đúng API/codec và version thư viện đang chạy trong dự án.

### 15.2. Gọi script qua Lettuce với output type đúng

Mẫu:

```java
import io.lettuce.core.ScriptOutputType;

// Giả định đã có RedisCommands<String, String> redisSync.
String stockKey = "demo:choice:stock:item42";

String lua = """
        local n = tonumber(ARGV[1])
        if not n or n < 1 or n ~= math.floor(n) then
            return redis.error_reply('INVALID_QUANTITY')
        end
        local raw = redis.call('GET', KEYS[1])
        if raw == false then return -1 end
        local current = tonumber(raw)
        if not current or current < 0 then
            return redis.error_reply('INVALID_STOCK')
        end
        if current < n then return 0 end
        redis.call('DECRBY', KEYS[1], n)
        return 1
        """;

Long result = redisSync.eval(
        lua, ScriptOutputType.INTEGER, new String[]{stockKey}, "1"
);
```

Chọn `ScriptOutputType.INTEGER` vì script trả mã nguyên `-1`, `0`, `1`. Những script trả Array/Map/JSON String cần decoder và contract khác. Với script có nhiều key trong Redis Cluster, đảm bảo cùng slot và driver dùng đúng API route.

**Lưu ý:** ví dụ không có lưu `orderId`/idempotency, nên **không được tự retry mù** sau timeout khi kết quả không xác định.

## 16. Thiết kế batch size và backpressure

Một câu hỏi thường gặp là: **pipeline bao nhiêu lệnh một lần?** Không có một số tối ưu chung cho mọi mạng, command và payload.

### 16.1. Chi phí tăng khi batch quá sâu

Giả sử mỗi command trả khoảng 10 KB. Batch 10.000 GET có thể tạo **khoảng 100 MB payload phản hồi**, chưa kể protocol, memory allocator, Java object và các reply khác.

Đây chỉ là ví dụ theo kích thước response giả định. Tương tự, batch `MGET` 10.000 key cũng có thể trả lượng data lớn; vấn đề này không chỉ riêng pipeline.

Các yếu tố quyết định batch size:

- RTT thực tế giữa service và Redis.
- Kích thước command và response trung bình/p99.
- Loại command: `GET` nhỏ khác `HGETALL` một Hash lớn.
- Số client đồng thời và socket throughput.
- CPU Redis và thời gian phục vụ các workload khác.
- Output buffer, Java heap/GC, timeout của request.
- Cấu hình Redis Cluster và phân bổ command theo shard.

### 16.2. Hướng tiếp cận thực nghiệm

Có thể thử tăng dần batch nhỏ → vừa → lớn, chẳng hạn **16, 64, 256** command (chỉ là mức thử nghiệm), đồng thời giữ concurrency trong ngưỡng có kiểm soát.

Đo sau mỗi mức:

- Throughput (ops/s và request/s của API).
- Client p50/p95/p99 latency.
- Redis CPU, used memory, output buffer và command time.
- Network traffic, Java heap/GC, số Future chưa hoàn tất.
- Timeout, reconnect, error per command.
- Mức độ ảnh hưởng tới workload khác cùng Redis instance.

Nếu tăng batch từ 64 lên 256 chỉ cải thiện 3% throughput nhưng p99 tăng gấp đôi, đây có thể không phải lựa chọn tốt.

### 16.3. Quy tắc backpressure

Một pipeline scheduler nên giới hạn:

```text
maxCommandsPerBatch
maxEstimatedBytesPerBatch
maxConcurrentBatches
maxOutstandingCommands
maxWaitForBatchReply
```

Khi đạt giới hạn, **ngừng enqueue vô hạn**. Chờ một batch hoàn thành, từ chối/đưa việc sang hàng đợi bền vững hoặc giảm tốc producer theo yêu cầu ứng dụng.

Không đóng connection chỉ vì một lệnh chậm rồi retry toàn bộ batch chứa write mà không biết tình trạng thực thi.

### 16.4. Tránh trộn các command cực nặng vào cùng batch latency-sensitive

Một batch có hàng trăm GET nhỏ và một `SMEMBERS` của Set hàng triệu member có thể bị ảnh hưởng bởi lệnh nặng. Dù server có khả năng phục vụ nhanh các GET, reply lớn/độ trễ xử lý có thể khiến batch hoàn thành muộn.

Đọc những key lớn với chiến lược phân trang/scan phù hợp và tách khỏi đường latency-critical khi cần.

## 17. Lỗi, timeout và retry: phải hiểu phạm vi thành công

### 17.1. Một pipeline có thể thành công từng phần

Ví dụ:

```text
Command 1: SET key:a "1"           -> OK
Command 2: LPUSH key:a "item"       -> WRONGTYPE
Command 3: SET key:b "2"           -> OK
```

`LPUSH` lỗi vì `key:a` đã là String, nhưng điều đó **không rollback** hai `SET` còn lại. Client phải đọc kết quả của từng command.

Với lệnh nhiều phần tử, ngữ nghĩa do **một command** quyết định. Chẳng hạn `MSET` là một phép ghi nguyên tử của những key được yêu cầu trên một node phù hợp; không giống pipeline N lệnh `SET`.

### 17.2. Kết nối mất khi batch đang gửi

Tình huống:

```text
Client enqueue 100 INCR
flush
Redis đã chạy một phần hoặc toàn bộ
Network timeout, client không nhận đủ reply
```

Không thể suy ra mọi INCR đều **chưa chạy**. Có thể retry gây tăng thêm lần nữa. Đối với nghiệp vụ có tác động tài chính/đơn hàng, cần:

1. ID nghiệp vụ duy nhất.
2. Ghi nhận đã xử lý trong cùng đơn vị cập nhật thích hợp.
3. Cơ chế đối soát trạng thái sau timeout.
4. Chính sách retry có giới hạn và đo số lượng duplicate bị ngăn.
5. Khi cần, nguồn dữ liệu bền vững để khôi phục sau failover.

### 17.3. Các lệnh idempotent và không idempotent

| Lệnh/hành vi | Retry mù có an toàn? | Ghi chú |
| --- | --- | --- |
| `GET`, `MGET`, `HMGET` | Không gây ghi trùng | Kết quả đọc có thể thay đổi theo thời gian |
| `SET key fixedValue` | Thường idempotent về value | TTL/side effect và version có thể khác theo lựa chọn |
| `HSET field fixedValue` | Thường idempotent về field value | Không thay thế kiểm soát ghi đè cập nhật mới |
| `INCR`/`INCRBY` | **Không** | Có thể cộng thêm lần nữa |
| `LPUSH`/`RPUSH` | **Không** theo mặc định | Có thể chèn phần tử trùng |
| `ZINCRBY` | **Không** | Score có thể cộng trùng |
| `SADD` cùng member | Idempotent về membership | TTL, metadata và kết quả trả có thể khác |
| `DEL` key đã xóa | Idempotent về trạng thái “không tồn tại” | Không thể lấy lại dữ liệu nếu xóa nhầm |
| Script có logic check+write | Tùy thiết kế | Atomicity **khác** idempotency |

“Idempotent về trạng thái cuối” không có nghĩa đáp ứng mọi quy tắc nghiệp vụ. Ví dụ retry `SET` sau khi một writer khác vừa cập nhật có thể ghi đè giá trị mới bằng dữ liệu cũ; cần version/conditional update trong những luồng như vậy.

## 18. Benchmark lựa chọn, không chỉ benchmark pipelining

### 18.1. Công cụ Redis benchmark cơ bản

Chạy trên Redis **lab tách biệt**:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 -n 100000 -c 50 -P 1 -t get,set -q
redis-benchmark -h 127.0.0.1 -p 6379 -n 100000 -c 50 -P 16 -t get,set -q
```

- `-P 1` là mức pipelining một request; `-P 16` cho phép gửi nhiều request trong pipeline.
- `-c 50` mô phỏng số connection đồng thời theo chế độ benchmark.
- `-n 100000` là số request mục tiêu, không phải phép đo mặc định cho API Java thật.
- `-q` in kết quả tóm tắt; tùy phiên bản benchmark có thể có các metric/định dạng khác nhau.

**Không dùng kết quả này để khẳng định MGET tốt hơn Lua hay ngược lại.** Benchmark chuẩn cần mô phỏng đúng payload, schema, tỷ lệ cache hit, topology, consistency và error path của ứng dụng.

### 18.2. Ma trận kiểm thử

| Thử nghiệm | Workload | Điều phải giữ tương đương |
| --- | --- | --- |
| GET tuần tự | 100 String key mỗi request | Cùng key/value, concurrency, network |
| MGET theo batch | 100 String key cùng slot/phạm vi | Cùng tổng bytes trả về, xử lý null |
| GET pipeline | 100 GET độc lập | Cùng dữ liệu, chia batch, xử lý mọi reply |
| Lua 100 GET | Script gom 100 GET | Đánh giá thêm server stall, script response |
| HGET tuần tự | 10 field một Hash | Cùng field tồn tại/thiếu |
| HMGET | 10 field một Hash | Cùng schema response |
| N phép tăng độc lập | `INCR` trong pipeline | Kết quả và retry semantics |
| Conditional stock | Lua/WATCH | Kiểm thử concurrency, tính đúng đắn trước tốc độ |
| Multi-shard GET | Cluster-aware async | Cùng phân phối key theo slot và tải mỗi shard |

### 18.3. Đo những gì?

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

Theo dõi thêm ở ứng dụng:

- Request throughput và command throughput.
- p50/p95/p99 latency end-to-end.
- Tổng bytes nhận/gửi trên một request.
- Cache hit/miss rate và số invalidation.
- Số in-flight requests, Future queue depth, Java GC.
- Conflict retry rate nếu dùng WATCH.
- Script latency và tỷ lệ error/timeout.
- Số command trên request và số batch.
- Cluster node skew/hot slot và replica lag.

`SLOWLOG` phản ánh thời gian server thực thi command/script, **không đo trọn network RTT**. `INFO commandstats` không tự đo đúng SLA của endpoint Java. Cần kết hợp quan sát Redis, client và nghiệp vụ.

## 19. Bảng tình huống: chọn công cụ nào?

| Yêu cầu | Lựa chọn ưu tiên | Vì sao |
| --- | --- | --- |
| Lấy 20 String key cùng slot | `MGET` | Một command, trả theo thứ tự |
| Lấy 5 field trong một Hash | `HMGET` | Không phải gọi 5 `HGET` |
| Ghi 10 field một Hash | `HSET` nhiều cặp | Cập nhật trong một command |
| Thêm 50 member vào Set | `SADD` nhiều member | Giảm số command, membership nguyên tử |
| Thêm 20 cặp score/member | `ZADD` nhiều cặp | Ghi trong một command |
| Ghi nhiều String key cùng slot | `MSET` | Nguyên tử ở cấp command |
| Nhiều phép GET/SCARD/TTL độc lập | Pipeline | Không có một command native chung |
| 1000 key khác slot trong Cluster | Cluster-aware fan-out/pipeline | Không có một MGET Redis cross-slot nguyên tử |
| Cập nhật List và cắt về N trong một đơn vị thực thi | `MULTI/EXEC` hoặc script | Tránh reader thấy trạng thái trung gian |
| Trừ tồn kho nếu đủ | Lua/Function hoặc WATCH | Cần kiểm tra–ghi có điều kiện |
| Chỉ tăng một counter | `INCR` | Một command đã nguyên tử |
| Ghi String cùng TTL | `SET key value EX n` | Một command đã gộp cả value và expiry |
| Client thường đọc cùng key ít đổi | Client-side caching có invalidation | Cache hit tránh gửi GET |
| Cache miss 100 key | MGET/pipeline theo batch và slot | Kết hợp cache và network optimization |
| Chạy hàng triệu lệnh nền | Pipeline **bounded** theo batch | Không tích lũy reply vô hạn |
| Nghiệp vụ xuyên nhiều shard hoặc DB | Thiết kế hệ thống có idempotency/outbox | Không có transaction phân tán từ pipeline/Lua |

## 20. Bài thực hành có đáp án

### Bài 1 — Vì sao MGET khác pipeline ba GET?

Giả sử ba String key cùng slot, mỗi key có giá trị riêng.

**Câu hỏi:** Chọn `MGET` hay pipeline ba `GET`? Nếu một key không tồn tại thì sao?

**Đáp án:** `MGET` thường hợp lý hơn vì một command đã diễn đạt đúng công việc. Nó trả ba vị trí theo thứ tự key; vị trí missing là null. Pipeline ba GET vẫn cần ba command và ba reply; có thể phù hợp nếu key khác slot và Cluster client phải fan-out.

### Bài 2 — HSET nhiều field có giống MSET nhiều key?

**Đáp án:** Không. `HSET key field value...` cập nhật nhiều **field của một Hash key**; `MSET key value...` cập nhật nhiều **String key**. Chúng khác schema, TTL và ràng buộc Cluster.

### Bài 3 — Pipeline có đảm bảo không có interleaving?

```text
LPUSH recent:42 event
LTRIM recent:42 0 99
```

**Đáp án:** Không. Pipeline giảm round-trip nhưng client khác vẫn có thể quan sát List giữa hai command. Dùng `MULTI/EXEC` hoặc script khi yêu cầu hai bước được thực thi liền nhau.

### Bài 4 — Script có rollback khi một lệnh sau lỗi?

**Đáp án:** Không. Nếu script đã `INCR` thành công rồi lệnh sau `LPUSH` gặp WRONGTYPE, counter có thể đã tăng. Phải validate trước side effect và thiết kế phục hồi/idempotency.

### Bài 5 — Vì sao pipeline GET rồi DECRBY không bảo vệ stock?

**Đáp án:** Vì DECRBY vẫn được gửi dù Java chưa biết kết quả GET và Redis không tự kiểm tra điều kiện. Dùng script/Function hoặc WATCH + MULTI/EXEC.

### Bài 6 — Redis Cluster có 8 primary: MGET 100 key ngẫu nhiên có chắc chạy không?

**Đáp án:** Không. Một lệnh Redis MGET nguyên gốc cần key cùng hash slot. Một số client hỗ trợ fan-out thành nhiều lệnh nhưng kết quả không tạo snapshot nguyên tử xuyên primary.

### Bài 7 — Batch size càng lớn thì p99 luôn giảm?

**Đáp án:** Không. Batch quá lớn tăng queue, memory, output buffer và thời gian xử lý reply. Đo throughput cùng p95/p99, lỗi và tác động tải khác rồi chọn ngưỡng.

### Bài 8 — Pipeline 100 INCR timeout: retry toàn bộ có đúng không?

**Đáp án:** Không. Redis có thể đã thực thi một phần/toàn bộ. Retry gây tăng trùng. Cần idempotency key và đối soát trạng thái.

### Bài 9 — CLIENT TRACKING ON có thay pipeline bằng cache hit không?

**Đáp án:** Client-side caching có thể tránh gửi GET khi cache cục bộ còn hợp lệ; pipeline chỉ tối ưu số lần đợi mạng cho lệnh vẫn phải gửi. Hai cơ chế bổ sung nhau, nhưng cache cần invalidation và handling stale data.

### Bài 10 — Một API cần 30 field từ 30 Hash key khác nhau. Có một HMGET là đủ không?

**Đáp án:** `HMGET` chỉ lấy nhiều field của **một Hash key**. Với 30 Hash key, cần nhiều lệnh `HMGET/HGET`, có thể pipeline/fan-out theo slot hoặc xem lại mô hình dữ liệu nếu nghiệp vụ có lý do chính đáng.

### Bài 11 — Khi nào dùng MSETNX thay script?

**Đáp án:** Khi yêu cầu chỉ là “ghi tất cả key nếu **mọi key đều chưa tồn tại**” và chúng thuộc phạm vi command hợp lệ, `MSETNX` đã có ngữ nghĩa nguyên tử. Nếu cần điều kiện phức tạp theo số dư/version/schema, cần kỹ thuật khác.

### Bài 12 — Mục tiêu là giảm CPU Redis, pipeline có đảm bảo tốt hơn lệnh đơn nhiều phần tử không?

**Đáp án:** Không. Pipeline vẫn khiến Redis parse và thực thi N command. Lệnh nhiều phần tử phù hợp thường giảm số command, nhưng vẫn phải xử lý dữ liệu và trả response; cần benchmark trên workload thật.

## 21. Checklist triển khai

Trước khi quyết định phương án batching cho một dịch vụ Java:

1. **Ngữ nghĩa:** đây là nhiều thao tác độc lập hay một quy tắc nghiệp vụ cần điều kiện/nguyên tử?
2. **Native command:** `MGET`/`HMGET`/`HSET`/`SADD`/`ZADD`/`MSET` có giải quyết trực tiếp chưa?
3. **RTT:** đường mạng có đủ độ trễ để pipeline mang lại lợi ích đáng kể không?
4. **Payload:** số byte/request và reply có giới hạn chưa? Có lệnh trả toàn bộ key rất lớn không?
5. **Đồng thời:** client khác có thể nhìn thấy trạng thái giữa các command không?
6. **Cluster:** mọi key nhiều-key command/script có cùng slot? Pipeline có client cluster-aware không?
7. **Retry:** command có side effect không idempotent? Timeout có cách đối soát không?
8. **Batch:** max commands, max bytes và max outstanding futures đã có giới hạn/backpressure chưa?
9. **Transaction:** khi cần không interleaving, có dùng `MULTI/EXEC` hoặc script, và hiểu không rollback runtime chưa?
10. **Script:** validation trước ghi, keys qua `KEYS`, timeout và version/Functions được quản lý chưa?
11. **Client cache:** có tracking/invalidation hoặc TTL/version? Cách xử lý stale/hit/miss có rõ không?
12. **Java:** kết quả từng Future và lỗi từng lệnh được kiểm tra, connection auto-flush được khôi phục đúng chưa?
13. **Monitoring:** p50/p95/p99, ops/s, Redis CPU, network, memory, output buffer, timeout và cache hit rate có được đo không?
14. **Benchmark:** đã so sánh trên cùng dữ liệu, response size, topology và tính đúng đắn chưa?
15. **Khôi phục:** có kế hoạch khi connection mất, primary failover hoặc batch chỉ thực thi một phần chưa?

## 22. Ghi nhớ

- **Lệnh nhiều phần tử** thường là lựa chọn đầu tiên nếu Redis đã có command thể hiện đúng công việc. Nó có thể giảm cả RTT lẫn số command.
- **Pipeline** chủ yếu giảm round-trip và tăng throughput; các command **vẫn độc lập**, có thể bị xen bởi client khác, trả lỗi riêng và không tự rollback.
- **Lua/Redis Functions** thích hợp khi logic **phải kiểm tra kết quả rồi quyết định ghi** trong Redis, hoặc cần một thao tác server-side ngắn và nguyên tử về lịch thực thi; không có rollback runtime kiểu SQL.
- **MULTI/EXEC** cung cấp ranh giới thực thi nhiều lệnh không bị xen, có thể kết hợp pipelining; **WATCH** hữu ích cho optimistic concurrency.
- **Redis Cluster** buộc xem xét hash slot của lệnh nhiều key và script; pipeline có thể fan-out theo node nhưng không tạo transaction toàn Cluster.
- **Client-side caching** giúp tránh đọc Redis khi cache hit; pipeline giúp gửi những command vẫn cần Redis hiệu quả hơn. Invalidation, TTL và version giải quyết vấn đề tính mới của dữ liệu.
- **Không retry mù** pipeline, script hay transaction có `INCR`/`LPUSH`/`DECRBY` sau timeout không rõ kết quả.
- **Batch hữu hạn + backpressure + đo p95/p99** giúp tối ưu có ích mà không làm Redis hoặc Java cạn RAM.

Kỹ thuật tốt nhất không phải kỹ thuật có tên “nâng cao” nhất. Hãy chọn **lệnh gốc đúng ngữ nghĩa trước**, dùng **pipeline cho các command độc lập**, dùng **script hoặc transaction khi cần đồng thời đúng**, và luôn xác minh **tính đúng đắn, độ trễ cùng chi phí tài nguyên** bằng workload gần thực tế.

### Tài liệu tham khảo

- [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis Lua API](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Redis client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/)
- [Redis cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)

