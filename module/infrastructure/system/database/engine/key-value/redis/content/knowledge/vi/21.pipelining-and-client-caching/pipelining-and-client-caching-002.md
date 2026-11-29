# Gom lệnh, thứ tự phản hồi và giới hạn tính nguyên tử trong Redis

Một ứng dụng Java thường cần đọc hàng chục key Redis để dựng trang khóa học, cập nhật một nhóm counter sau mỗi request hoặc ghi nhiều phần dữ liệu cache. Nếu gửi **một lệnh, chờ phản hồi, rồi mới gửi lệnh kế tiếp**, ứng dụng phải chịu chi phí **round-trip time (RTT)** lặp lại dù các lệnh Redis xử lý rất nhanh. **Redis pipelining** cho phép client gửi nhiều lệnh liên tục **mà chưa cần đợi phản hồi của từng lệnh**, rồi nhận và xử lý các phản hồi tương ứng.

Điều này có thể cải thiện throughput và thời gian tổng để xử lý một lô việc, nhưng **pipeline không phải transaction**: các lệnh trong pipeline vẫn là **những lệnh Redis riêng biệt**, có thể bị lệnh từ client khác xen vào, có thể trả lỗi độc lập và không được rollback cùng nhau.

Bài thuộc chương **Pipeline và cache máy khách** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung đi từ cơ chế RTT, thứ tự lệnh/phản hồi, giới hạn tính nguyên tử đến sizing batch, memory, Java Jedis, Redis Cluster và mối liên hệ với client-side caching. Những ví dụ sử dụng các key lab có tiền tố `lab:pipe:` và không yêu cầu dữ liệu sản xuất.

**Mục tiêu sau bài:** biết quyết định lúc nào nên pipeline, ánh xạ được phản hồi về đúng lệnh, phân biệt pipeline với `MULTI/EXEC`, biết xử lý lỗi từng lệnh và timeout không rõ kết quả, đồng thời triển khai batch vừa đủ an toàn với client Java.

## 1. Từ giao tiếp tuần tự đến pipelining

### 1.1. Gửi tuần tự: mỗi lệnh đợi một vòng mạng

Giả sử ứng dụng muốn thực hiện ba lệnh:

```redis
SET lab:pipe:views 0
INCR lab:pipe:views
GET lab:pipe:views
```

Nếu client gọi từng phương thức Redis theo kiểu đồng bộ, thao tác có thể diễn ra như sau:

```text
Java client                          Redis
    |---- SET key 0 ---------------->|
    |<--------------------------- OK-|
    |---- INCR key ----------------->|
    |<---------------------------- 1-|
    |---- GET key ------------------>|
    |<-------------------------- "1"-|

Ba lượt yêu cầu -> phản hồi, mỗi lượt đều trả chi phí RTT.
```

Với số lượng lệnh lớn, thời gian chờ mạng có thể chiếm phần đáng kể so với thời gian Redis xử lý lệnh.

### 1.2. Pipeline: gửi trước, nhận sau

Vẫn ba lệnh trên, nhưng client ghi cả ba vào luồng gửi mà **không đợi phản hồi giữa các lệnh**:

```text
Java client                          Redis
    |---- SET key 0 ---------------->|
    |---- INCR key ----------------->|  Xử lý từng lệnh theo thứ tự nhận
    |---- GET key ------------------>|
    |<--------------------------- OK-|
    |<---------------------------- 1-|
    |<-------------------------- "1"-|

Một lô yêu cầu được gửi trước khi chờ các phản hồi.
```

Redis vẫn nhận **ba lệnh riêng**; nó không tự biến ba lệnh thành một lệnh mới. Redis cũng không cam kết tất cả request phải nằm trong **một TCP packet**: TCP có thể chia/gộp dữ liệu tùy kích thước, buffer và hệ điều hành. Từ “pipeline” ở đây mô tả **mô hình client không chờ từng reply**, không phải kích thước gói mạng.

### 1.3. Tại sao pipeline giúp giảm độ trễ tổng?

Với `N` lệnh nhỏ:

\[
T_{\text{tuần tự}} \approx N \times RTT + \sum T_{\text{xử lý lệnh}}
\]

Khi gom nhiều lệnh trong một batch:

\[
T_{\text{pipeline}} \approx \text{số batch} \times RTT + \sum T_{\text{xử lý lệnh}} + T_{\text{truyền dữ liệu}}
\]

Hai biểu thức chỉ là **mô hình gần đúng** để hiểu overhead mạng. Hiệu năng thực tế còn phụ thuộc server CPU, kích thước payload, độ trễ và băng thông mạng, TLS, kernel, loại lệnh, tranh chấp dữ liệu và cách thư viện client flush/đọc reply.

Ví dụ, 100 lệnh nhỏ và RTT 3 ms sẽ chịu phần overhead chờ mạng tuần tự cỡ **300 ms** nếu mỗi lệnh thực sự chờ một vòng; gom thành vài batch có thể giảm đáng kể phần chờ này. Nhưng Redis vẫn phải thực thi đủ 100 lệnh và trả đủ phản hồi.

## 2. Pipeline được lợi khi nào và không được lợi khi nào?

| Tình huống | Pipeline có phù hợp? | Lý do |
| --- | --- | --- |
| Đọc 100 key độc lập | **Có**, nếu response không quá lớn | Giảm lượt chờ mạng |
| Cập nhật nhiều counter độc lập | **Có**, nếu đã xác định xử lý lỗi/retry | Mỗi lệnh vẫn có thể thành công/thất bại riêng |
| Ghi hàng trăm key cache sau khi dựng dữ liệu | **Thường có** | Batch write giảm round trip |
| Gửi một lệnh `MGET` cho nhiều key | Có thể **không cần** pipeline thêm | `MGET` đã là một lệnh trả nhiều giá trị |
| Cập nhật một counter theo điều kiện phụ thuộc kết quả `GET` vừa trả | **Không thể quyết định tất cả lệnh trước** nếu chưa biết kết quả | Dùng `WATCH`, Lua/Functions hoặc thiết kế khác |
| Đảm bảo nhiều thay đổi “cùng thành công hoặc rollback” | **Không** | Pipeline không có semantics transaction/rollback |
| Gọi một lệnh đắt tiền như `KEYS *` | Pipeline **không làm lệnh đó rẻ hơn** | Redis vẫn phải xử lý lệnh tốn tài nguyên |
| Gửi hàng triệu lệnh không đọc reply | **Không an toàn** | Buffer phía client/server có thể tăng rất lớn |
| Worker cần chờ `BLPOP` hoặc `XREADGROUP BLOCK` | Không nên trộn tùy tiện vào batch thường | Lệnh blocking có thể trì hoãn những lệnh trên cùng kết nối |

Một nguyên tắc thực tế: nếu các lệnh có thể được **xác định sẵn trước khi nhận phản hồi** và không cần một snapshot/transaction chung, pipeline thường là lựa chọn đáng thử bằng benchmark.

## 3. Thứ tự thực thi trên một kết nối

Redis xử lý các lệnh đến từ **cùng một connection** theo thứ tự chúng được gửi trên luồng kết nối đó. Nếu client pipeline các lệnh:

```redis
SET lab:pipe:order:counter 0
INCR lab:pipe:order:counter
GET lab:pipe:order:counter
INCRBY lab:pipe:order:counter 5
GET lab:pipe:order:counter
```

Khi không có client khác cùng ghi vào key, danh sách phản hồi theo thứ tự là:

| Chỉ số | Lệnh | Phản hồi dự kiến |
| ---: | --- | --- |
| 0 | `SET ... 0` | `OK` |
| 1 | `INCR ...` | `1` |
| 2 | `GET ...` | `"1"` |
| 3 | `INCRBY ... 5` | `6` |
| 4 | `GET ...` | `"6"` |

**Mỗi lệnh trong batch có một vị trí phản hồi tương ứng**. Trên một kết nối bình thường, Redis gửi phản hồi theo **thứ tự các command** đã nhận từ kết nối đó, kể cả khi một command trả lỗi. Ứng dụng không cần đoán reply nào ứng với lệnh nào dựa trên thời gian xử lý.

### Một kết nối khác có thể chen giữa các lệnh

Thứ tự *trong cùng connection* không có nghĩa năm lệnh này sẽ chạy **liền một khối không xen kẽ**. Nếu client B gửi lệnh trên một connection khác, Redis có thể thực thi lệnh của B giữa hai lệnh trong pipeline của A.

Ví dụ về **một lịch xử lý có thể xảy ra**:

```text
Connection A                         Redis                         Connection B
    SET seats 1 ------------------->|
                                      |<---------------------- INCR seats
    GET seats --------------------->|
    <----------------------------- "2"

Các lệnh trong A vẫn giữ thứ tự; B có thể xen giữa.
```

Lịch xen kẽ **không cố định**: phụ thuộc thời điểm command đến và event loop của Redis. Không thể tái hiện chính xác bằng việc chỉ đặt ba lệnh trong một pipeline ngắn rồi giả định B chắc chắn được chạy ở giữa. Mô hình đúng là **pipeline không có bảo đảm ngăn xen kẽ**.

## 4. Thứ tự phản hồi: giữ đúng kiểu, đúng vị trí, kể cả lỗi

Client nên giữ danh sách kết quả theo thứ tự đã tạo các lệnh:

```text
Commands: [SET, INCR, GET, LPUSH, GET]
Replies:  [OK,  1,    "1", ERROR,  "1"]
```

Lỗi trong một lệnh không làm biến mất “ô” phản hồi của lệnh đó. Trên dây mạng, Redis trả một error reply ở đúng vị trí command lỗi; client library có thể biến nó thành đối tượng lỗi, exception được trì hoãn tới lúc đọc kết quả, hoặc exception khi đồng bộ hóa batch — hành vi cụ thể tùy thư viện/phiên bản.

### Ví dụ một lệnh sai kiểu giữa các lệnh đúng

Giả sử từ đầu key `lab:pipe:order:example` chưa tồn tại:

```redis
SET lab:pipe:order:example "hello"
LPUSH lab:pipe:order:example "item"
GET lab:pipe:order:example
```

Nếu ba lệnh trên được pipeline từ **một connection**:

1. `SET` thành công, reply `OK`.
2. `LPUSH` gặp `WRONGTYPE` vì key đang là String, reply là **lỗi**.
3. `GET` vẫn được chạy, reply là `"hello"`.

**Pipeline không abort batch và không rollback các thay đổi đã chạy.** Server không từ chối toàn bộ ba lệnh chỉ vì command thứ hai có lỗi runtime.

### Phân biệt dữ liệu trả về với metadata về lệnh

Trong Java, `Response.get()` có thể trả giá trị, nhưng không nên giả định lệnh `INCR` và `GET` cùng kiểu: `INCR` trả số nguyên, `GET` trả String hoặc null. Ngoài thứ tự, client phải giữ **kiểu kết quả** và ánh xạ về đúng thao tác nghiệp vụ:

```text
Future<Response<Long>> for INCR
Future<Response<String>> for GET
Future<Response<Boolean/String>> for SET, tùy API client
```

Lời gọi thư viện có thể che chi tiết RESP; điều quan trọng là xử lý **từng reply** chứ không coi cả pipeline là một phép toán trả một giá trị duy nhất.

## 5. Giới hạn tính nguyên tử: pipeline KHÔNG phải transaction

**Một lệnh** Redis như `INCR` là nguyên tử ở cấp lệnh. **Một batch pipeline** có nhiều lệnh thì không tự trở thành một đơn vị nguyên tử. Redis có thể thực thi command của client khác giữa những command của A, và một command lỗi không khiến các command trước nó bị đảo ngược.

```mermaid
sequenceDiagram
    participant A as Client A - Pipeline
    participant R as Redis
    participant B as Client B
    A->>R: GET lab:pipe:seats
    R-->>A: 1
    B->>R: DECR lab:pipe:seats
    R-->>B: 0
    A->>R: DECR lab:pipe:seats
    R-->>A: -1
    Note over A,R: Không có khóa hay kiểm tra điều kiện xuyên suốt các lệnh
```

Ví dụ này minh họa **tranh chấp giữa bước đọc và bước cập nhật**. Việc dùng pipeline thay vì hai lệnh đồng bộ riêng biệt có thể thay đổi thời gian gửi, nhưng **không** bổ sung một điều kiện server-side kiểu “chỉ DECR nếu vẫn còn chỗ”.

### Tính chất so sánh

| Thuộc tính | Pipeline | `MULTI/EXEC` | Lua `EVAL`/`EVALSHA` |
| --- | --- | --- | --- |
| Giảm RTT khi gom nhiều request | **Có** | Có thể gửi `MULTI` + các lệnh + `EXEC` theo batch | Thường chỉ cần một lời gọi script |
| Mỗi lệnh có reply tương ứng | **Có** | Các lệnh queue nhận `QUEUED`, `EXEC` trả mảng kết quả | Script tự quyết định reply |
| Không bị client khác xen giữa **tất cả lệnh** | **Không** | **Có**, trong pha `EXEC` | **Có**, trong khi script chạy |
| Rẽ nhánh theo giá trị GET ở cùng một đợt thao tác | Không tự có | Không theo giá trị `QUEUED`; cần `WATCH`/logic khác | Có thể viết điều kiện trong Lua |
| Tự rollback thay đổi khi một thao tác runtime lỗi | **Không** | **Không** | **Không** |
| Bảo đảm transaction với PostgreSQL | **Không** | **Không** | **Không** |

**Lưu ý:** `MULTI/EXEC` không phải giao dịch SQL có rollback. Nếu một lệnh khi `EXEC` chạy bị `WRONGTYPE`, các lệnh khác vẫn có thể thành công. Khác biệt giữa pipeline và transaction của Redis nằm ở bảo đảm **không xen kẽ**, không phải cơ chế rollback.

## 6. Có thể kết hợp pipeline với MULTI/EXEC không?

**Có.** Một client có thể gửi `MULTI`, các lệnh trong transaction và `EXEC` mà không đợi reply từng bước, nhờ vậy vừa giảm RTT gửi lệnh vừa giữ semantics thực thi transaction:

```text
MULTI
SET lab:pipe:tx:a 10
INCR lab:pipe:tx:b
GET lab:pipe:tx:a
EXEC
```

Redis trả `OK` cho `MULTI`, `QUEUED` cho các lệnh hợp lệ trong transaction, rồi `EXEC` trả mảng kết quả của các lệnh đã chạy.

**Điều tạo tính không xen kẽ là `MULTI/EXEC`, không phải pipeline.** Pipelining chỉ cho phép gửi sẵn cả chuỗi command để giảm network round trip.

### Khi không nên gom tất cả vào một lần gửi?

Nếu ứng dụng dùng `WATCH` để thực hiện optimistic locking, nó thường phải:

1. `WATCH` key.
2. Đọc giá trị và **chờ kết quả**.
3. Quyết định các lệnh cần thực hiện từ giá trị đã đọc.
4. `MULTI`, queue lệnh rồi `EXEC`.
5. Nếu `EXEC` trả nil do xung đột, đọc lại và retry có giới hạn.

Không thể gửi toàn bộ bước 1–4 như một pipeline **cố định** nếu bước 3 còn cần kết quả của bước 2. Nếu logic có thể chuyển sang một lệnh Redis nguyên tử hoặc một Lua/Function ngắn gọn, đó là hướng khác.

### Batch atomicity không tự xuất hiện từ MSET hay MGET

`MGET` đọc nhiều key trong **một lệnh**; `MSET` đặt nhiều cặp key/value trong **một lệnh** (trên Redis đơn và với các ràng buộc slot nếu chạy Cluster). Chúng có semantics ở cấp **một command**, khác một pipeline gồm nhiều `GET`/`SET`. Nhưng cũng không phải mọi nhu cầu có thể thay bằng `MGET`/`MSET`: `INCR`, `EXPIRE` hay đọc kết hợp nhiều cấu trúc vẫn cần thiết kế riêng.

## 7. Thứ tự trên kết nối: điều được bảo đảm và điều không được bảo đảm

| Câu khẳng định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Command của cùng một Redis connection được xử lý theo thứ tự gửi.” | **Đúng** | Redis đọc luồng command theo thứ tự của connection |
| “Response cho cùng connection khớp thứ tự command.” | **Đúng** | Gồm reply thành công và lỗi |
| “Tất cả command trong pipeline được server xử lý như một lệnh.” | **Sai** | Vẫn là các command riêng |
| “Không client nào có thể xen lệnh vào giữa pipeline.” | **Sai** | Không có transaction chỉ nhờ pipeline |
| “Lệnh 3 không chạy nếu lệnh 2 lỗi.” | **Sai** | Lỗi từng command không tự dừng các command sau |
| “Hai pipeline trên hai connection có một thứ tự toàn cục.” | **Sai** | Không có bảo đảm thứ tự chung giữa các connection |
| “GET sau SET trên cùng connection sẽ thấy SET trước đó, nếu không có ghi đè xen giữa.” | **Đúng** | Thứ tự trong connection có hiệu lực; client khác có thể ghi xen giữa |
| “Java có thể đọc response trước khi đã flush/nhận đủ reply.” | **Không nên giả định** | Tùy cơ chế sync/await của client |

Trên một hệ thống có nhiều thread, **không để các thread cùng gửi pipeline không phối hợp trên một connection** rồi giả định response nào cũng thuộc thread mình. Một số client có bộ định tuyến/future riêng, nhưng quy tắc thread-safety phụ thuộc thư viện. Với Jedis blocking, nên coi một pipeline là **độc quyền sử dụng một connection** trong thời gian batch chưa hoàn tất.

## 8. Kích thước batch: cân bằng RTT, RAM và latency

Gom batch càng lớn càng giảm số lần chờ mạng, nhưng **không có chuyện batch vô hạn luôn nhanh nhất**. Redis phải giữ các reply chưa được đọc trong bộ đệm phía server; Java cũng cần giữ hàng đợi/future hoặc danh sách phản hồi.

```text
Batch nhỏ:   [cmd cmd] -> replies         Nhiều lượt mạng hơn
Batch vừa:   [cmd ... cmd] -> replies      Thường là điểm cân bằng
Batch rất lớn: [hàng triệu cmd ...]       Nguy cơ RAM / output buffer / GC
```

Các yếu tố định kích thước batch:

| Yếu tố | Tác động |
| --- | --- |
| RTT cao | Lợi ích pipeline thường tăng với nhiều lệnh nhỏ |
| Payload lớn | Băng thông và kích thước reply bắt đầu chi phối |
| Lệnh CPU nặng | Pipeline không làm lệnh đơn lẻ nhẹ đi |
| Batch quá lớn | Server reply buffer và client heap tăng, GC có thể xấu |
| Nhiều connection đang chạy pipeline | Tổng dữ liệu in-flight tăng nhanh |
| Giới hạn timeout | Một số batch quá lớn không hoàn tất trong deadline |
| Redis output buffer limit | Client có thể bị ngắt kết nối khi vượt ngưỡng cấu hình phù hợp |
| Yêu cầu p99 của API | Batch lớn có thể cải thiện throughput nhưng tăng độ trễ cho request riêng |

**Cách bắt đầu hợp lý:** thử các batch cỡ **vài chục đến vài trăm lệnh nhỏ**, đo thực tế rồi tăng/giảm theo mục tiêu. Không coi 100, 500 hay 1.000 là hằng số tối ưu cho mọi Redis, mọi payload và mọi mạng.

### Bounded batching và backpressure

Một producer Java có thể tạo command nhanh hơn Redis/client kịp gửi/nhận reply. Nên thiết kế:

1. Chia đầu vào thành **lô có giới hạn số lệnh và số byte ước lượng**.
2. Gửi một hoặc một vài lô in-flight theo mức song song đã đo.
3. Đọc và xử lý reply của từng lô trước khi tăng tải vô hạn.
4. Đặt timeout, giới hạn queue nội bộ và backpressure cho producer.
5. Đóng hoặc loại khỏi pool kết nối lỗi giao thức/disconnect chưa được đồng bộ reply.

Số lượng command không phản ánh toàn bộ kích thước batch: một `GET` 10 MiB làm response lớn hơn hàng nghìn `INCR` rất nhiều.

## 9. Độ trễ, throughput và fairness

Pipeline thường tăng **throughput** khi workload bị giới hạn bởi RTT, nhưng có thể gây ảnh hưởng lên **tail latency** của những client khác nếu batch dài hoặc chứa command đắt tiền.

Ví dụ:

- 100 lệnh `INCR` vào những key nhỏ thường xử lý nhanh, có thể tiết kiệm nhiều RTT.
- 100 lệnh `LRANGE key 0 -1` trên List lớn có thể tạo lượng dữ liệu rất lớn, khiến bộ đệm và băng thông quá tải.
- Một batch có `KEYS *` hoặc Lua script chạy lâu vẫn có thể gây block server; pipeline không sửa vấn đề CPU.
- Một client gửi không ngừng không đọc reply làm tăng áp lực bộ nhớ phía server.

Redis không nhất thiết chờ hoàn tất **cả batch application-level** mới phục vụ connection khác, nhưng hành vi đọc một chuỗi command dài và scheduler có thể ảnh hưởng fairness. Đo p95/p99 của **cả Redis và ứng dụng Java**, không chỉ tổng thời gian import.

### Không nhầm throughput với tốc độ commit bền vững

Gửi command nhanh hơn không có nghĩa AOF đã fsync theo yêu cầu hay replica đã nhận đủ dữ liệu. Redis persistence/replication có cấu hình và semantics riêng. Nếu một workflow cần durability cao, phải xác định cách chờ/đối soát cụ thể; pipeline không phải cơ chế bảo đảm bền vững.

## 10. Một command lỗi trong pipeline: nhận diện và tiếp tục xử lý

Giả sử Java pipeline:

```redis
SET lab:pipe:error:key hello
LPUSH lab:pipe:error:key item
GET lab:pipe:error:key
INCR lab:pipe:error:counter
```

Trên Redis standalone với dữ liệu lab sạch:

| Vị trí | Reply | Dữ liệu sau khi chạy |
| ---: | --- | --- |
| 0 | `OK` | `lab:pipe:error:key` là String `hello` |
| 1 | `WRONGTYPE` | `lab:pipe:error:key` vẫn là String `hello` |
| 2 | `"hello"` | Lệnh GET bình thường |
| 3 | `1` | Counter mới được tạo với giá trị 1 |

**Không có một “pipeline abort” mặc định** vì command ở index 1 lỗi. Một client library có thể ném exception trong `sync()` hoặc khi đọc một `Response`; cách expose lỗi khác nhau theo SDK. Thiết kế ứng dụng phải:

- giữ tương quan **command index → ý nghĩa nghiệp vụ → reply**;
- kiểm tra cả lỗi kiểu Redis lẫn lỗi giải mã response trong client;
- không giả định những command khác bị rollback;
- xác định có cần retry lệnh lỗi, bù trừ trạng thái hay đối soát không;
- không log payload bí mật khi báo lỗi theo từng lệnh.

Nếu một batch chứa 100 lệnh và lệnh thứ 37 lỗi, không thể suy từ đó 99 lệnh kia đều thất bại. Việc **làm rõ kết quả từng lệnh** là trách nhiệm của phần tích hợp.

## 11. Mất kết nối trong khi đang gửi hoặc nhận phản hồi

Một thất bại hạ tầng khó hơn `WRONGTYPE` là **mất kết nối hoặc timeout** khi pipeline đang có nhiều command in-flight.

```text
Java                     TCP/Redis
  |-- SET k1 --------------> đã tới Redis?
  |-- INCR k2 -------------> đã tới Redis?
  |-- LPUSH k3 ------------> đã tới Redis?
  |<--- kết nối ngắt -------- không nhận đủ replies

Java KHÔNG BIẾT CHẮC command nào đã chạy chỉ từ timeout.
```

Có thể Redis đã chạy một phần hoặc toàn bộ các command rồi client mất reply. Cũng có thể một số byte chưa tới server. Vì **pipeline không phải transaction**, không có dấu mốc “cả batch đã commit” chỉ nhờ phương thức `sync()`.

### Lệnh nào có thể retry?

| Command | Tác động của retry | Khuyến nghị |
| --- | --- | --- |
| `SET key value` cùng giá trị | Thường idempotent ở cấp giá trị, nhưng có thể ghi đè cập nhật mới | Cần xét version/TTL và writer khác |
| `SADD key member` | Không tạo phần tử trùng trong Set | Khá an toàn nếu không có side effect khác |
| `HSET key field value` cùng giá trị | Thường đặt lại field giống nhau | Xem cập nhật đồng thời và event timestamp |
| `INCR key` | Có thể tăng hai lần | **Không retry mù quáng** |
| `LPUSH key item` | Có thể thêm item trùng | Cần ID/dedup |
| `XADD stream * ...` | Có thể sinh entry mới thứ hai | Cần event ID/idempotency |
| `EXPIRE key 60` | Có thể gia hạn TTL thêm lần nữa | Cần xác định chính sách TTL theo deadline hay từ lúc gọi |

**Tình huống sai:** client Java gọi `pipeline.sync()`, timeout, rồi lập tức gửi lại **toàn batch** chứa `INCR`. Nếu Redis đã xử lý batch đầu, counter tăng gấp đôi. Cách xử lý đúng cần **idempotency**, kiểm tra trạng thái nghiệp vụ hoặc định danh request; không tự biến mọi lỗi kết nối thành “chưa thực thi”.

Với hệ thống ghi nhiều khóa cache, có thể rebuild lại từ nguồn có thẩm quyền thay vì retry mọi thay đổi kiểu cộng dồn. Với dữ liệu nghiệp vụ, cân nhắc transaction/command đặc thù hoặc cơ chế outbox.

## 12. Ví dụ Java Jedis: gom lệnh và đọc theo thứ tự

Jedis có API pipeline để queue nhiều command trên **một kết nối**. Ví dụ dùng Redis standalone chạy ở `127.0.0.1:6379` với dependency Jedis có `Pipeline`/`Response`:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public class RedisPipelineDemo {
    public static void main(String[] args) {
        String key = "lab:pipe:java:counter";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(key); // chỉ xóa key dành riêng cho lab

            Pipeline pipeline = jedis.pipelined();

            Response<String> setReply = pipeline.set(key, "0");
            Response<Long> firstIncrement = pipeline.incr(key);
            Response<String> afterFirst = pipeline.get(key);
            Response<Long> secondIncrement = pipeline.incrBy(key, 5);
            Response<String> afterSecond = pipeline.get(key);

            // Gửi/đọc đầy đủ các command và replies còn chờ.
            pipeline.sync();

            // Chỉ lấy Response sau khi sync hoàn tất thành công.
            System.out.println(setReply.get());        // OK
            System.out.println(firstIncrement.get());  // 1
            System.out.println(afterFirst.get());      // 1
            System.out.println(secondIncrement.get()); // 6
            System.out.println(afterSecond.get());     // 6

            jedis.del(key);
        }
    }
}
```

**Lưu ý:** cách đóng/mở `Pipeline`, kiểu `Response` và exception tại `sync()/get()` có thể thay đổi theo phiên bản Jedis. Hãy dùng API theo đúng dependency của dự án, thêm `try/finally` để dọn kết nối và xử lý lỗi. Đoạn code minh họa môi trường đơn giản, **không** phải mẫu production hoàn chỉnh với auth/TLS, timeout, pooling, concurrency, metrics và failover.

Một điểm dễ nhầm: `pipeline.set()`/`pipeline.incr()` trả **đối tượng phản hồi chưa hoàn tất**, không phải kết quả nghiệp vụ đã commit ngay tại lúc gọi phương thức. Đừng `get()` một response trước khi client đã sync/await theo hợp đồng API.

### Kết quả có thể đổi nếu writer khác thao tác cùng key

Ví dụ trên dùng key riêng và giả định không có writer khác. Trong môi trường có ghi đồng thời, các phản hồi `GET` ở giữa batch vẫn gắn đúng **vị trí command**, nhưng **giá trị GET có thể khác** do lệnh từ connection khác xen vào.

Nếu nghiệp vụ yêu cầu cập nhật có điều kiện và kiểm tra mọi bước như một khối, thay pipeline thuần bằng phương thức có semantics phù hợp: lệnh nguyên tử đơn, `MULTI/EXEC` hoặc Lua/Functions; pipeline không thể tự cấp sự bảo đảm ấy.

## 13. Redis Cluster: nhiều slot và thứ tự phản hồi

Redis Cluster phân phối key theo **hash slot** trên nhiều node. Điều này thay đổi cách thực hiện pipeline:

- Một **kết nối tới một node** vẫn có thứ tự command/reply trên kết nối đó.
- Pipeline truy cập **nhiều slot** có thể cần cluster-aware client chia command theo node, gửi batch riêng và ghép kết quả về thứ tự gọi ở tầng API.
- **Không có một thứ tự thực thi toàn cục** giữa các node/connection chỉ vì Java gọi các phương thức theo thứ tự.
- Redirect `MOVED`/`ASK`, rebalance/failover có thể làm pipeline lỗi hoặc phải retry; semantics và khả năng tự xử lý phụ thuộc phiên bản client.
- Một command **đa key** như `MSET` hoặc Lua script có ràng buộc **cùng hash slot** trong Cluster. Đừng suy rằng một pipeline gồm nhiều lệnh **đơn key** ở các slot khác nhau cũng bị ràng buộc y hệt; client có thể hỗ trợ phân luồng theo slot.

Ví dụ:

```text
edu:v1:tenant:acme:course:{42}:views
edu:v1:tenant:acme:course:{42}:students
edu:v1:tenant:acme:course:{43}:views
```

Hai key `{42}` có cùng slot; key `{43}` có thể nằm ở slot khác. Nếu gọi `INCR` trên 42 và 43 bằng cluster pipeline, **không được coi hai thao tác là một transaction**. Khi thiết kế cần giao dịch nhiều key liên quan, hash tag hữu ích; nhưng không gom mọi tenant vào một slot nóng chỉ để tiện batch.

### Đặt ra yêu cầu rõ ràng cho client

Khi chọn Jedis Cluster, Lettuce hay một wrapper Redis:

1. Client có pipeline với **Cluster** hay chỉ hỗ trợ single-node?
2. Client giữ mapping result về thứ tự caller thế nào khi phân chia theo node?
3. Một nhóm command bị redirect/timeout được retry ra sao?
4. Khi một shard lỗi nhưng shard khác thành công, API trả kết quả một phần thế nào?
5. Có giới hạn số lệnh per-node, số batch in-flight, timeout và cleanup không?

Không sao chép code `Jedis` đơn node rồi mặc định sẽ dùng nguyên xi cho `JedisCluster`.

## 14. Pipelining khác client-side caching

Chương có hai chủ đề gần nhau nhưng **không đồng nghĩa**:

| Khía cạnh | Redis pipelining | Redis client-side caching |
| --- | --- | --- |
| Mục tiêu | Giảm chờ mạng khi có **nhiều lệnh** | Giảm số lần phải **đọc lại từ Redis** |
| Dữ liệu nằm ở đâu? | Commands/replies tạm thời đang in-flight | Bản sao dữ liệu tại bộ nhớ máy khách |
| Có tự cache giá trị `GET`? | **Không** | Có, nếu ứng dụng/client cấu hình |
| Có tự invalidation dữ liệu? | **Không** | Cần cơ chế tracking/invalidation/TTL và quản lý reconnect |
| Tính nguyên tử giữa nhiều lệnh | **Không** | **Không** |
| Rủi ro chính | Bộ đệm lớn, lỗi từng lệnh, timeout không rõ kết quả | Dữ liệu stale, bỏ lỡ invalidation, memory client |

Redis có tính năng **server-assisted client-side caching** thông qua `CLIENT TRACKING` (tùy phiên bản, Redis 6+), trong đó server có thể gửi thông báo **invalidation** cho các key được theo dõi khi dữ liệu thay đổi. Nhưng việc nhận và xử lý những thông báo này cần một client có hỗ trợ protocol/connection thích hợp; **không có việc bật pipeline là tự động có cache nhất quán**.

### Ví dụ tình huống dùng cả hai

Một API trả thông tin 50 khóa học:

1. Java kiểm tra cache cục bộ; 30 khóa học đã có bản đủ mới.
2. Java gửi **pipeline GET cho 20 key còn thiếu**.
3. Java đọc đủ 20 replies, parse DTO và cập nhật local cache.
4. Khi Redis phát thông báo invalidation/tracking hoặc local TTL hết, Java đánh dấu bản sao không còn hợp lệ.

Pipeline ở bước 2 **giảm RTT**, client cache ở bước 1/4 **giảm số lượng GET**. Hai kỹ thuật bổ sung cho nhau nhưng vẫn cần chính sách độ mới dữ liệu. Nếu mất kết nối và bỏ lỡ invalidation, cache cục bộ phải được đánh dấu không tin cậy/rebuild theo contract của client; không tiếp tục coi nó luôn đúng.

**Bảo mật:** chỉ cache dữ liệu phù hợp phạm vi tenant/user; không dùng một khóa cache cục bộ thiếu tenant rồi vô tình trả dữ liệu của khách hàng khác. Không lấy thông báo invalidation làm cơ chế phân quyền.

## 15. Benchmark pipeline đúng cách

Để đánh giá một pipeline có thực sự hiệu quả trong hệ thống Java, nên đo trên một **môi trường có tải và cấu hình tương tự thực tế**:

| Hạng mục | Cần giữ ổn định khi so sánh |
| --- | --- |
| Tập key và payload | Cùng kích thước, cùng phân bố dữ liệu |
| Số lệnh | Cùng tổng số command trong mỗi thử nghiệm |
| RTT và network | Cùng host/region, TLS, pool và topology |
| Mix lệnh | Đọc/ghi, String/Hash/Set, reply lớn/nhỏ |
| Client concurrency | Số worker, số connection và độ lớn batch |
| Warm-up | JIT, kết nối TCP/TLS và cache đã làm nóng |
| Metrics | Throughput, p50/p95/p99, CPU, Redis memory, GC, timeout |

Đề xuất bốn kịch bản:

1. **Sequential sync:** `N` lệnh, chờ từng reply.
2. **Pipeline batch nhỏ:** cùng `N` lệnh, ví dụ batch 20.
3. **Pipeline batch trung bình:** ví dụ batch 100.
4. **Pipeline batch lớn hơn:** ví dụ batch 500, nếu memory và timeout cho phép.

Không mặc định batch 500 thắng batch 100: có thể đạt throughput cao hơn nhưng p99 xấu hoặc Java GC tăng. Nên đo nhiều vòng và theo dõi số reply chưa xử lý.

### Đọc đúng công cụ đo

`redis-benchmark -P <pipeline-depth>` có thể dùng để thử độ sâu pipeline trong một benchmark đơn giản, nhưng giá trị đo phụ thuộc lệnh, môi trường, số connection và cấu hình công cụ:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 10000 -c 20 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 10000 -c 20 -P 20
```

Các câu lệnh là hướng dẫn chạy trên **Redis lab riêng có publish port đến localhost**, không phải bắt buộc chạy trong bài này. Với container mẫu ở phần sau **không publish cổng ra host**, dùng `docker exec redis-pipeline-lab redis-benchmark ...` hoặc một môi trường Redis phù hợp; **không cần tự mở Redis ra Internet** để benchmark.

Giá trị benchmark chỉ là chỉ báo để chọn batch và cấu hình ban đầu, không thay thế việc đo hành vi `Jedis Pipeline` của API thực tế.

## 16. Lab: gửi RESP batch thật và quan sát kết quả

Các lệnh ở mục trước có thể được chạy tuần tự trong `redis-cli` tương tác để kiểm tra dữ liệu; nhưng **nhập nhiều dòng trong redis-cli không chứng minh rằng client đã pipeline**. Để thực hành gửi batch thật, ta dùng công cụ `redis-cli --pipe` nhận payload theo giao thức RESP.

### 16.1. Chuẩn bị Redis dành riêng cho lab

Ví dụ Docker:

```bash
docker pull redis:7.4
docker run --name redis-pipeline-lab --rm -d redis:7.4
docker exec redis-pipeline-lab redis-cli PING
```

Container không publish port ra host. Chỉ chạy các lệnh xóa/ghi phía dưới trên container lab **do chính bạn tạo**. Nếu container trùng tên đã tồn tại, xác minh đó đúng là lab trước khi thao tác.

### 16.2. Tạo dữ liệu trước khi pipeline

```bash
docker exec redis-pipeline-lab redis-cli DEL lab:pipe:batch:key
```

Bước này đưa key về trạng thái không tồn tại để dự đoán kết quả.

### 16.3. Gửi ba command dưới dạng RESP

Trong **Bash hoặc shell POSIX** trên máy có Docker, chạy:

```bash
printf '*3\r\n$3\r\nSET\r\n$18\r\nlab:pipe:batch:key\r\n$1\r\n0\r\n*2\r\n$4\r\nINCR\r\n$18\r\nlab:pipe:batch:key\r\n*2\r\n$3\r\nGET\r\n$18\r\nlab:pipe:batch:key\r\n' | docker exec -i redis-pipeline-lab redis-cli --pipe
```

Giải thích payload:

```text
*3  -> command 1 có 3 phần tử: SET, key, "0"
*2  -> command 2 có 2 phần tử: INCR, key
*2  -> command 3 có 2 phần tử: GET, key
$18 -> chuỗi key "lab:pipe:batch:key" dài 18 byte ASCII
\r\n -> dấu kết thúc thành phần theo RESP
```

`redis-cli --pipe` dùng giao thức RESP để gửi nhiều command và **đếm lỗi phản hồi**; nó không in từng giá trị reply giống `redis-cli` tương tác. Hãy xem báo cáo của công cụ, đặc biệt số lỗi. Nếu không có client khác ghi vào key, có thể dùng lệnh xác minh:

```bash
docker exec redis-pipeline-lab redis-cli GET lab:pipe:batch:key
```

Kết quả là **"1"** vì `SET 0` rồi `INCR` tăng lên 1, `GET` không làm thay đổi dữ liệu. Việc ba command được thực thi theo thứ tự **không chứng minh chúng được chạy không xen kẽ với client khác**.

**Lưu ý môi trường:** ví dụ `printf` dùng cú pháp shell POSIX; PowerShell có cách escape/ghi byte khác, nên không dán nguyên xi vào PowerShell rồi kỳ vọng cùng binary payload. Có thể dùng chương trình Java ở mục 12 nếu cần chạy trên Windows.

### 16.4. Tái hiện lỗi riêng từng command

Gửi ba lệnh được mã hóa RESP để chứng minh một command lỗi không dừng command sau. Trong **Bash**:

```bash
docker exec redis-pipeline-lab redis-cli DEL lab:pipe:batch:error
printf '*3\r\n$3\r\nSET\r\n$20\r\nlab:pipe:batch:error\r\n$5\r\nhello\r\n*3\r\n$5\r\nLPUSH\r\n$20\r\nlab:pipe:batch:error\r\n$4\r\nitem\r\n*2\r\n$3\r\nGET\r\n$20\r\nlab:pipe:batch:error\r\n' | docker exec -i redis-pipeline-lab redis-cli --pipe
docker exec redis-pipeline-lab redis-cli GET lab:pipe:batch:error
```

`lab:pipe:batch:error` dài **20 byte ASCII**. `redis-cli --pipe` sẽ báo **ít nhất một lỗi** do `LPUSH` trên String và trả exit status tùy phiên bản/cách gọi; lệnh kiểm tra cuối vẫn trả `"hello"`. **Không được suy ra toàn batch đã rollback** chỉ vì có lỗi.

### 16.5. Kiểm tra nhiều client và dọn dữ liệu

Mở hai terminal, dùng hai connection khác nhau và thử gửi các update xen kẽ vào cùng key. Kết quả phụ thuộc lịch xử lý nên **không cam kết** có một thứ tự lặp lại ở mọi lần chạy. Để chứng minh nhu cầu atomicity, hãy viết một test nhiều worker có barrier/đếm lỗi, so sánh kết quả với phương án `INCR` đơn lẻ hoặc Lua phù hợp thay vì nhìn một lần chạy.

Chỉ dọn key lab đã tạo:

```bash
docker exec redis-pipeline-lab redis-cli UNLINK lab:pipe:batch:key lab:pipe:batch:error lab:pipe:java:counter lab:pipe:views lab:pipe:order:counter lab:pipe:order:example lab:pipe:error:key lab:pipe:error:counter lab:pipe:tx:a lab:pipe:tx:b lab:pipe:seats
docker stop redis-pipeline-lab
```

`UNLINK` gỡ các key được chỉ định, có thể trả số nhỏ hơn số tên nếu chưa chạy mọi ví dụ. Không dùng `FLUSHDB`/`FLUSHALL` trên Redis chia sẻ và không dừng container nếu nó không phải lab của bạn.

## 17. Xử lý sự cố khi dùng pipeline

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Batch vẫn chậm dù ít round trip | Lệnh tốn CPU, payload lớn, server quá tải | Đo RTT, CPU, bandwidth và lệnh riêng |
| `Response.get()` chưa có kết quả | Chưa gọi `sync()`/await phù hợp | Hoàn tất flush/receive trước khi đọc |
| Một số reply lỗi `WRONGTYPE` | Key sai kiểu; pipeline không rollback | Kiểm tra từng reply và schema |
| Java báo thành công dù vài lệnh thất bại | Chỉ xét batch-level exception, bỏ lỗi từng command | Map từng command → reply, xử lý kết quả |
| Counter tăng hai lần sau retry | Timeout khi batch đầu có thể đã chạy | Idempotency, không retry `INCR` mù quáng |
| Server/client RAM tăng | Batch quá lớn, không đọc reply, quá nhiều in-flight | Chia lô và backpressure |
| P99 tăng khi bật pipeline | Batch lớn/CPU, connection contention hoặc GC | Giảm kích thước batch, đo độ trễ |
| Replies khớp sai request | Dùng chung connection không phối hợp, queue mapping sai | Mỗi pipeline quản lý riêng reply và connection |
| Cluster có lỗi redirect hoặc thiếu reply | Client không hỗ trợ đúng pipelining qua nhiều node | Dùng cluster-aware client và xử lý lỗi từng shard |
| GET trong pipeline thấy dữ liệu từ client khác | Không có atomicity xuyên các command | Transaction, Lua hoặc mô hình khác |
| `redis-cli --pipe` báo command lỗi | Payload RESP sai hoặc Redis command thật sự lỗi | Kiểm tra framing byte length, kiểm tra key/TYPE |
| Cache máy khách stale dù có pipeline | Pipeline không thực hiện invalidation | CLIENT TRACKING/client cache policy độc lập |

### Checklist trước khi bật trong production

- Xác định **có cần phụ thuộc kết quả của lệnh trước không**; nếu có, chưa chắc pipeline một lượt phù hợp.
- Sử dụng **một connection** có quản lý rõ vòng đời; tuân thủ thread-safety của Jedis/Lettuce.
- Đặt **batch size, in-flight limit, timeout và backpressure** rõ ràng.
- Xử lý **tất cả reply**, kể cả error reply và giá trị nil.
- Chuẩn bị tình huống **kết quả không xác định** khi mất mạng, không retry mọi lệnh.
- Kiểm tra tính **idempotent** của từng lệnh trong workflow.
- Khi cần một khối không bị lệnh khác xen vào, dùng **MULTI/EXEC hoặc Lua**, không dựa vào pipeline.
- Thử trên đúng Redis **Cluster/topology**, theo dõi redirect, failover và key slot.
- Đo throughput **lẫn** p95/p99, memory, số reply pending và độ trễ ở ứng dụng.
- Nếu cũng dùng client-side cache, kiểm tra **tracking/invalidation/TTL** độc lập.

## 18. Câu hỏi tự kiểm tra và bài tập

1. Tại sao pipeline có thể giảm RTT nhưng không làm giảm số Redis command phải xử lý?
2. Nếu Java pipeline `SET k 0`, `INCR k`, `GET k` trên một connection, replies theo thứ tự nào khi không có writer khác?
3. Tại sao một lệnh client B vẫn có thể chen giữa hai lệnh pipeline của A?
4. Pipeline có rollback nếu lệnh thứ hai trả `WRONGTYPE` không? Phản hồi của lệnh thứ ba có bị bỏ qua không?
5. `MGET key1 key2` khác hai lệnh `GET` được pipeline ở điểm nào về semantics lệnh và phản hồi?
6. Có thể gửi `MULTI` và `EXEC` trong một pipeline không? Nếu có, điều gì tạo bảo đảm không xen kẽ?
7. Vì sao `WATCH` thường cần chờ `GET` trước khi chuẩn bị transaction cập nhật?
8. Nếu pipeline có 10.000 lệnh `GET` trả dữ liệu 100 KiB mỗi lệnh, nguy cơ bộ nhớ nào xuất hiện?
9. Khi Java timeout ở giữa một pipeline chứa `INCR`, vì sao không thể retry nguyên batch ngay?
10. Tại sao thứ tự replies trên một connection không tạo thứ tự **toàn cục** giữa nhiều Redis Cluster shard?
11. `redis-cli --pipe` khác việc gõ liên tiếp nhiều command trong CLI tương tác thế nào?
12. Client-side caching và pipelining giải quyết hai chi phí khác nhau ra sao? `CLIENT TRACKING` có tự làm pipeline nguyên tử không?
13. Nếu throughput tăng nhưng p99 API xấu đi khi batch từ 100 lên 1.000, nên điều chỉnh gì?
14. Trong quy trình đặt chỗ khóa học “chỉ giảm seats nếu seats lớn hơn 0”, vì sao pipeline `GET` rồi `DECR` chưa đủ?
15. Nếu một batch có 100 command trong đó 2 command lỗi, bạn cần lưu những thông tin nào để đối soát chính xác các thay đổi?

**Ghi nhớ:** **Pipelining** là cách client gửi **nhiều lệnh trước khi đợi từng phản hồi**, giúp giảm round trip và tăng throughput khi bị giới hạn bởi mạng. **Lệnh và reply giữ thứ tự trên cùng connection**, nhưng các lệnh pipeline vẫn **riêng lẻ**: lệnh client khác có thể chen giữa, lỗi một command không tự rollback cả batch, và timeout có thể khiến kết quả thực thi không xác định. Cần ghép đúng mỗi response với command, chia batch vừa phải, có backpressure và idempotency. Khi nghiệp vụ yêu cầu **không xen kẽ**, chọn lệnh nguyên tử, `MULTI/EXEC` hoặc Lua/Functions. **Client-side caching** là kỹ thuật khác, nhằm giảm số lần đọc Redis và có bài toán invalidation riêng.

### Tài liệu tham khảo

- [Redis pipelining — cơ chế và hiệu năng](https://redis.io/docs/latest/develop/using-commands/pipelining/).
- [Redis transactions — MULTI/EXEC và WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/).
- [Redis client-side caching — cơ chế tracking](https://redis.io/docs/latest/develop/using-commands/client-side-caching/).
- [Redis Cluster specification — hash slots và định tuyến](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- [redis-cli — công cụ tương tác và pipe mode](https://redis.io/docs/latest/develop/tools/cli/).
