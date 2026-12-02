# Lỗi từng lệnh, ngắt kết nối và xử lý kết quả một phần trong Redis Pipeline và Client-Side Caching

Redis pipelining giúp ứng dụng gửi nhiều lệnh mà **không phải chờ phản hồi của từng lệnh trước khi gửi lệnh kế tiếp**. Cơ chế này giảm chi phí round-trip qua mạng, rất hữu ích với dịch vụ Java phải đọc hoặc ghi hàng trăm key. Tuy nhiên, một pipeline **không phải giao dịch**: lệnh thứ hai có thể lỗi trong khi lệnh thứ nhất và thứ ba vẫn chạy. Nếu mạng đứt giữa chừng, ứng dụng thậm chí có thể **không biết những lệnh nào đã thực thi**, dù Redis đã thay đổi dữ liệu.

Với **client-side caching**, vấn đề còn phức tạp hơn. Java có thể lưu bản sao giá trị Redis trong bộ nhớ JVM và nhận thông báo *invalidation* khi dữ liệu thay đổi. Nếu kết nối nhận invalidation bị ngắt, cache cục bộ có thể **bỏ lỡ thông báo**, dẫn tới trả dữ liệu cũ nếu ứng dụng chỉ reconnect mà không điều chỉnh trạng thái cache.

Bài học thuộc chương **Pipeline và cache máy khách** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nó kết nối trực tiếp với thiết kế khóa, TTL, giao dịch, Redis Cluster, Java client, replication và chẩn đoán hiệu năng của Redis.

**Sau bài này, bạn cần làm được:**

1. Phân biệt **pipelining**, `MULTI/EXEC`, lệnh đơn và client-side caching.
2. Đọc phản hồi **theo từng lệnh và đúng thứ tự**, phát hiện lỗi `WRONGTYPE`, lỗi số nguyên, ACL hay timeout.
3. Phân loại trạng thái **thành công đã xác nhận, thất bại đã xác nhận, chưa gửi, kết quả không xác định** khi mất kết nối.
4. Không retry mù các lệnh có tác dụng phụ như `INCR`, `LPUSH`, `XADD`.
5. Thiết kế batch bounded, backpressure, xử lý kết quả một phần và reconciliation.
6. Vận hành Redis client tracking, nhận invalidation, xử lý cache khi disconnect/failover và tích hợp đúng cách trong Java.

## 1. Pipelining giải quyết vấn đề gì?

Giả sử ứng dụng phải đọc 100 key qua một kết nối có độ trễ mạng đáng kể.

Nếu làm **tuần tự**:

```text
Client -> GET k1  -> Redis
Client <- value1  <- Redis
Client -> GET k2  -> Redis
Client <- value2  <- Redis
...
Client -> GET k100 -> Redis
Client <- value100 <- Redis
```

Client chờ phản hồi của lệnh trước rồi mới gửi lệnh sau. Thời gian tổng có thể bị chi phối bởi nhiều lần round-trip, chưa kể thời gian Redis thực thi.

Với **pipeline**:

```text
Client -> GET k1, GET k2, ..., GET k100 -> Redis
Client <- reply1, reply2, ..., reply100 <- Redis
```

Client không đợi từng phản hồi để gửi lệnh tiếp theo. Redis vẫn thực thi từng Redis command theo ngữ nghĩa của nó và trả phản hồi tương ứng, **không gộp 100 lệnh thành một lệnh nguyên tử**.

### 1.1. Cần phân biệt ba kỹ thuật

| Cơ chế | Mục tiêu | Tính nguyên tử của cả nhóm | Kết quả |
| --- | --- | --- | --- |
| Lệnh Redis đơn như `INCR`, `SET NX` | Thao tác cụ thể | Theo ngữ nghĩa một lệnh | Một phản hồi |
| **Pipeline** | Giảm số lần chờ round-trip và overhead mạng | **Không** | Một phản hồi cho từng lệnh |
| `MULTI/EXEC` | Xếp hàng rồi thực thi liên tiếp khi `EXEC` | Các lệnh transaction không bị client khác chen giữa, **không có rollback SQL** | Danh sách phản hồi từng lệnh |
| Lua/Redis Functions | Kiểm tra và thao tác trên server | Không bị lệnh client khác chen giữa; không rollback lỗi runtime | Phản hồi từ script/function |

Trong một số client, API “pipeline” có thể **tùy chọn** bật transaction hoặc tự gói `MULTI/EXEC`. Vì vậy cần xem **cấu hình thực tế**, không suy từ tên phương thức. Bài này nói về **pipeline không transaction**, trừ khi nêu rõ khác đi.

### 1.2. Pipeline không khóa các key

Khi hai client cùng hoạt động, các lệnh từ client khác **có thể chen vào giữa những lệnh riêng lẻ của pipeline**. Pipeline bảo toàn thứ tự các lệnh trên **một kết nối**, nhưng không tạo một “critical section” duy nhất bao quanh toàn bộ batch.

Ví dụ:

```text
Client A pipeline: GET balance; SET balance 100
Client B:          INCR balance

Thứ tự server có thể là:
  A.GET -> B.INCR -> A.SET
```

Do đó, không dùng pipeline để triển khai “đọc–kiểm tra–ghi” nguyên tử nếu có cạnh tranh cập nhật; hãy cân nhắc lệnh Redis nguyên tử, `WATCH`/`MULTI/EXEC` hoặc Lua phù hợp.

## 2. Phản hồi từng lệnh: lỗi thứ hai không tự hủy lệnh khác

Một lỗi trong pipeline bình thường **không tự dừng mọi lệnh theo sau**. Redis có thể trả lỗi cho đúng vị trí đó và tiếp tục xử lý những lệnh còn lại.

Xét ba lệnh gửi qua cùng một pipeline:

```redis
SET lab:pipe:004:value abc
INCR lab:pipe:004:value
GET lab:pipe:004:value
```

Phản hồi tương ứng về mặt ngữ nghĩa:

```text
1. SET  -> OK
2. INCR -> ERR value is not an integer or out of range
3. GET  -> "abc"
```

Giải thích:

1. `SET` thành công, key có giá trị chuỗi `"abc"`.
2. `INCR` chỉ tăng được chuỗi có biểu diễn số nguyên hợp lệ, nên thất bại.
3. `GET` vẫn có thể thành công và đọc `"abc"`.

Redis không tự rollback `SET` vì `INCR` lỗi. **Một phần kết quả thành công** là trạng thái bình thường của pipeline.

### 2.1. Dữ liệu để chạy thử lỗi không cần pipeline

Để quan sát riêng ngữ nghĩa Redis command, có thể gửi từng lệnh bằng `redis-cli`:

```bash
redis-cli DEL lab:pipe:004:value
redis-cli SET lab:pipe:004:value abc
redis-cli INCR lab:pipe:004:value
redis-cli GET lab:pipe:004:value
```

Chuỗi lệnh CLI này chạy **tuần tự qua các kết nối khác nhau**, **không** phải demo pipeline thực sự. Nó chỉ cho thấy vì sao một lệnh lỗi không ngăn lệnh sau chạy. Phần Java bên dưới sẽ tạo pipeline thực bằng một kết nối client.

### 2.2. Lỗi WRONGTYPE cũng có thể cục bộ

```text
Pipeline:
  SET key "hello"     -> OK
  LPUSH key "item"    -> WRONGTYPE
  GET key             -> "hello"
```

`LPUSH` cần key kiểu List; một String không phù hợp. Nếu có lỗi kiểu, ứng dụng nên chẩn đoán thiết kế key/namespace thay vì tự động retry lệnh y nguyên.

## 3. Ghép phản hồi với lệnh theo đúng vị trí

Trong Redis request–reply protocol, mỗi command trong pipeline có phản hồi của chính nó. **Thứ tự những phản hồi command thông thường tương ứng thứ tự những lệnh đã gửi trên cùng kết nối**.

Ví dụ:

| Vị trí | Lệnh | Phản hồi | Diễn giải |
| ---: | --- | --- | --- |
| 0 | `SET k1 a` | `OK` | Ghi k1 thành công |
| 1 | `INCR k2` | Integer `8` | Tăng k2 thành công |
| 2 | `LPUSH k1 x` | `WRONGTYPE` | Chỉ lệnh này lỗi |
| 3 | `GET k1` | `a` | Đọc k1 thành công |

Đừng bỏ phần tử lỗi khỏi danh sách rồi gán những kết quả còn lại theo index mới. Làm vậy có thể khiến phản hồi của `GET k1` bị hiểu nhầm là phản hồi của `LPUSH k1`.

### 3.1. Không nên coi mọi phản hồi là String

Redis có nhiều kiểu phản hồi:

- Simple String như `OK`.
- Integer như kết quả `INCR`, `DEL` hoặc `EXISTS`.
- Bulk String, null reply khi key không có.
- Array/Map/Set và cấu trúc khác theo RESP2/RESP3 và command.
- **Error reply** cho một lệnh lỗi.

Ở một số Java client, lỗi lệnh được biểu diễn như exception ở **future riêng**; ở client khác, API batch có thể ném exception làm mất khả năng đọc dễ dàng danh sách hoàn chỉnh. Do đó muốn xử lý **từng command** thì phải kiểm tra hợp đồng API client, không mặc định mọi thư viện trả `List<Object>` chứa cả thành công lẫn lỗi.

### 3.2. RESP3 push message không phải phản hồi cho command

Khi sử dụng **client-side caching qua RESP3**, Redis có thể gửi **invalidation dưới dạng push message**. Push message có thể đến xen với phản hồi của những command đang gửi qua cùng kết nối.

Một client RESP3 đúng phải phân biệt:

```text
GET key1      -> normal reply
<invalidate>  -> push notification, KHÔNG chiếm slot reply của GET key2
GET key2      -> normal reply
```

Không viết parser RESP tự chế theo giả định “nhận thông điệp thứ i thì đó là kết quả lệnh thứ i” khi trên kết nối có cả push. Hãy dùng client hỗ trợ RESP3/tracking và callback invalidation đúng chuẩn.

## 4. Các nhóm lỗi cần phân loại trước khi retry

Không phải lỗi nào cũng tương đương “Redis đã không làm gì”.

| Lớp lỗi | Ví dụ | Điều biết được | Cách xử lý thường hợp lý |
| --- | --- | --- | --- |
| **Lỗi Redis command được trả về** | `WRONGTYPE`, `ERR invalid integer` | Command đó báo lỗi; command khác có thể chạy | Sửa dữ liệu/cú pháp, kiểm tra từng lệnh |
| **Thiếu quyền/khả năng** | `NOPERM`, `unknown command` | Lệnh bị từ chối | Sửa ACL/phiên bản, không retry vô hạn |
| **Lỗi điều kiện nghiệp vụ** | `SET ... NX` trả null | Lệnh hợp lệ nhưng điều kiện không cho ghi | Xử lý nhánh “đã tồn tại” |
| **Redis bận/tài nguyên** | OOM, timeout trong xử lý | Có thể không rõ kết quả các lệnh khác | Giảm tải, kiểm tra memory, retry có kiểm soát |
| **Mất kết nối hoặc timeout** | Socket reset khi đang đợi 50 reply | Những lệnh chưa được xác nhận có kết quả **không chắc chắn** | Reconcile/idempotency |
| **Lỗi ứng dụng** | Deserialize sai, ép kiểu phản hồi sai | Redis có thể đã chạy lệnh | Sửa decoder, không suy command thất bại |

Một lệnh có phản hồi lỗi **không** có nghĩa toàn batch đã fail. Một exception mức batch từ driver cũng **không** chứng minh tất cả command đều chưa chạy.

### 4.1. Lỗi “đã từ chối” khác timeout “không biết”

Nếu nhận được một Redis Error Reply cho `INCR` không hợp lệ, ta biết **lệnh đó** đã bị Redis từ chối vì dữ liệu không đúng. Nếu client timeout và không nhận bất kỳ reply, ta **chưa biết** lệnh có được Redis nhận và xử lý hay không.

Hai trường hợp cần hai chính sách retry hoàn toàn khác:

```text
Redis reply: WRONGTYPE -> điều tra/sửa schema, không retry giống hệt
Network timeout: UNKNOWN -> kiểm tra đã áp dụng chưa hoặc retry idempotent
```

## 5. Ngắt kết nối giữa pipeline: điều gì còn chắc chắn?

Giả sử ứng dụng Java định gửi năm command:

```text
C1 = SET order:42:status pending
C2 = INCR stats:orders
C3 = XADD events:orders * ...
C4 = SET cache:order:42 ...
C5 = GET order:42:status
```

Mạng bị ngắt ngay sau khi client nhận phản hồi của C1 và C2. Có một số khả năng:

1. Redis mới chỉ nhận C1 và C2.
2. Redis đã nhận cả năm command, thực hiện C3–C5 nhưng reply thất lạc.
3. Redis đã nhận một phần buffer; một số command còn nằm trong bộ nhớ ứng dụng hoặc chưa gửi đủ.
4. Kết nối tới Redis đã đóng nhưng server **đã xử lý các command nhận đủ trước đó**.

Ứng dụng không thể chỉ dựa vào thông báo “socket closed” để phân biệt những tình huống này.

### 5.1. Trạng thái xử lý tối thiểu nên theo dõi

| Trạng thái | Căn cứ | Quy tắc xử lý |
| --- | --- | --- |
| `CONFIRMED_SUCCESS` | Có phản hồi thành công được ghép đúng command | Không retry chỉ vì batch sau đó lỗi |
| `CONFIRMED_ERROR` | Có phản hồi Redis lỗi/điều kiện không đạt | Xử lý lỗi riêng của command đó |
| `NOT_SENT` | Client **chứng minh** command chưa được gửi ra kết nối | Có thể gửi sau khi phục hồi |
| `UNKNOWN` | Đã gửi hoặc có thể đã gửi, nhưng không có phản hồi đáng tin cậy | **Không retry mù lệnh có tác dụng phụ** |

**Chỉ đánh dấu `NOT_SENT` khi có bằng chứng từ trạng thái queue/transport của client.** Một future chưa hoàn thành không chứng minh lệnh chưa tới Redis.

### 5.2. Có phản hồi rồi vẫn cần phân biệt độ bền dữ liệu

`CONFIRMED_SUCCESS` nghĩa là Redis đã báo command thành công trên kết nối tại thời điểm đó; nó **không** nhất thiết có nghĩa bản ghi đã được fsync lên đĩa hoặc nhận bởi mọi replica. Nếu primary failover ngay sau đó, hành vi phục hồi còn phụ thuộc replication và RDB/AOF.

Trạng thái thành công về **xử lý lệnh** và trạng thái **durability** nên được tách trong thiết kế nghiệp vụ quan trọng.

## 6. Không được coi thiếu một số reply là “những lệnh cuối chưa chạy”

Một API có thể trả kết quả của một phần đầu batch trước khi gặp lỗi mạng. Nếu có đủ bằng chứng ghép đúng command, ứng dụng biết những phản hồi đã nhận; nhưng:

- Redis có thể đã thực thi command ở cuối batch nhưng reply chưa về tới Java.
- Driver có thể ném exception tổng quát, không cung cấp đủ thông tin để ghép mọi reply.
- Auto-reconnect của driver có thể bắt đầu retry hoặc gửi lại một số request theo **chính sách thư viện**, không phải theo ý định nghiệp vụ.
- Timeout client có thể xảy ra khi Redis đang bận; timeout **không** làm rollback command đã gửi.

Vì vậy không thể viết:

```java
// Sai về mặt ngữ nghĩa:
try {
    sendPipeline(batch);
} catch (Exception e) {
    sendPipeline(batch); // retry toàn bộ, bất kể đã thực thi đến đâu
}
```

Với `INCR`, `LPUSH`, `ZINCRBY`, `XADD` hoặc chuyển tiền/tồn kho bằng nhiều command, retry mù có thể làm tăng giá trị hai lần, chèn thêm phần tử trùng hoặc phát sinh hai sự kiện.

## 7. Idempotency: điều kiện đầu tiên để retry an toàn

Một thao tác là **idempotent theo trạng thái mong muốn** nếu việc thực hiện lặp lại với cùng ý định không làm thay đổi kết quả nghiệp vụ sau lần đầu.

| Redis command | Retry sau outcome UNKNOWN | Lưu ý |
| --- | --- | --- |
| `GET key` | Thường có thể đọc lại | Giá trị có thể đổi trong lúc retry |
| `SET key value` | Có thể idempotent về giá trị, **nhưng phải xét concurrency và TTL** | Ghi lại có thể đè thay đổi mới hoặc gia hạn TTL |
| `DEL key` | Thường idempotent về trạng thái “key không còn” | Reply số key xóa có thể khác; rủi ro key mới cùng tên |
| `SADD key member` | Thường idempotent về membership | Reply 0/1 có thể khác; cân nhắc lifecycle key |
| `SET key value NX` | Có thể chống ghi lặp trong cửa sổ key còn tồn tại | Không thay thế toàn bộ nghiệp vụ exactly-once |
| `INCR`/`INCRBY` | **Không** | Có thể cộng hai lần |
| `LPUSH`/`RPUSH` | **Không** | Có thể chèn hai phần tử |
| `XADD key * ...` | **Không** | Có thể tạo hai Stream ID khác nhau |
| `ZINCRBY` | **Không** | Có thể tăng score hai lần |

Không chỉ nhìn tên lệnh. `SET key value EX 60` chạy lần hai có thể **đặt lại deadline TTL**, nên chưa chắc idempotent theo nghiệp vụ retention. `SET` chạy lại sau một phiên bản dữ liệu mới cũng có thể làm **lost update**.

### 7.1. Gắn operation ID với ghi dữ liệu

Giả sử mỗi yêu cầu thanh toán có `operationId` duy nhất. Một chiến lược đúng hướng là dùng marker idempotency gắn với tác động:

```text
idempotency:{tenant42:order42}:payment-abc
account:{tenant42:order42}:status
```

Một Lua/Function (trên cùng slot nếu dùng Cluster) có thể:

1. Kiểm tra operation ID đã hoàn tất chưa.
2. Nếu đã hoàn tất, trả lại **kết quả trước đó**, không ghi lần nữa.
3. Nếu chưa, xác nhận điều kiện và thực hiện cập nhật.
4. Ghi marker/kết quả cùng logic Redis để những retry tiếp theo biết việc đã làm.

**Cảnh báo:** thiết kế marker đơn giản cũng có các rủi ro. Marker hết TTL quá sớm, ghi marker trước khi tác động thành công, hay dựa trên nhiều hệ thống không cùng transaction đều có thể gây lỗi. Khi nghiệp vụ quan trọng, nên có sổ idempotency trong nguồn transaction chính và một quy trình reconciliation.

## 8. Batch pipeline theo đơn vị có thể khôi phục

Pipelining hàng trăm nghìn command trong một lần có thể giảm round-trip, nhưng cũng tăng:

- Bộ nhớ đệm command tại client và output buffer phía Redis.
- Số reply cần đọc/deserialize trước khi bộ nhớ được giải phóng.
- Số lượng thao tác có outcome UNKNOWN khi mất kết nối.
- Độ khó tìm command lỗi và retry đúng những command cần retry.
- Thời gian giữ tài nguyên một kết nối.

**Không có một batch size tối ưu cho mọi hệ thống.** Có thể bắt đầu kiểm thử với những batch cỡ vài chục/vài trăm command, rồi điều chỉnh bằng benchmark RTT, payload size, memory, throughput và p95/p99 latency.

### 8.1. Bounded batch và backpressure

```mermaid
flowchart TD
    I["Danh sách operation có ID"] --> B["Chia batch có giới hạn"]
    B --> S["Gửi pipeline trên connection phù hợp"]
    S --> R{"Nhận phản hồi?"}
    R -->|Đủ| M["Ghép result theo command ID"]
    R -->|Mất kết nối| U["Đánh dấu in-flight UNKNOWN"]
    M --> E{"Có lỗi từng lệnh?"}
    E -->|Có| C["Phân loại và xử lý từng command"]
    E -->|Không| K["Ghi nhận hoàn tất"]
    U --> Q["Reconcile hoặc retry idempotent"]
    C --> K
    Q --> K
```

Một hệ thống nên giới hạn cả:

1. **Số command trong mỗi batch**.
2. **Số byte tổng request/reply** dự kiến.
3. **Số batch đang chờ phản hồi** (in-flight).
4. **Thời gian tối đa** chờ trước khi phân loại UNKNOWN.
5. **Tỷ lệ retry** khi Redis hoặc dependency đang quá tải.

Đối với command dài hoặc reply lớn như `HGETALL` trên Hash rất lớn, số lượng command nhỏ vẫn có thể tạo lượng dữ liệu khổng lồ. Chỉ giới hạn theo đếm lệnh là chưa đủ.

## 9. Chiến lược xử lý kết quả một phần

Mục tiêu không phải “cố biến toàn bộ pipeline thành một Boolean thành công”, mà là giữ được **bảng kết quả theo từng thao tác nghiệp vụ**.

Ví dụ một batch:

```text
operationId    command            status
evt-001        SET cache:k1 v1    CONFIRMED_SUCCESS
evt-002        INCR metric:k2     CONFIRMED_SUCCESS
evt-003        LPUSH k1 x         CONFIRMED_ERROR (WRONGTYPE)
evt-004        XADD events * ...  UNKNOWN (mất phản hồi)
evt-005        GET k1             UNKNOWN
```

Quy trình:

1. **Định danh operation:** mỗi command ghi có business ID/trace ID tương ứng.
2. **Ghép reply chính xác:** theo vị trí/future, không dựa vào thứ tự complete callback nếu thư viện báo không tuần tự.
3. **Phân loại lỗi:** xử lý command lỗi riêng, không coi batch đã rollback.
4. **Tách UNKNOWN:** không gộp với FAILED, tránh kích hoạt retry nguy hiểm.
5. **Reconcile:** đọc trạng thái Redis hoặc nguồn sự thật và đối chiếu operation ID.
6. **Retry có giới hạn:** chỉ với thao tác chứng minh an toàn khi lặp, dùng exponential backoff, jitter và circuit breaker khi cần.
7. **Lưu quyết định:** log/metric kết quả từng loại mà không lộ payload/PII.

### 9.1. Không dùng thứ tự callback làm thứ tự kết quả

Ngay cả khi Redis trả reply theo thứ tự command trên một kết nối, các callback Java có thể được thực thi trên thread khác, hoàn tất sau các thao tác parsing hoặc logic bất đồng bộ. Hãy gắn `operationId` vào future hoặc record đã tạo **trước khi gửi**, thay vì kết luận future hoàn tất trước tương ứng command gửi trước.

### 9.2. Khi nào phải dừng toàn bộ công việc?

Nếu một command lỗi làm các lệnh còn lại mất ý nghĩa nghiệp vụ (ví dụ số dư không giảm được nhưng lại gửi thông báo xác nhận), pipeline độc lập là **thiết kế sai cho ràng buộc đó**. Cần gom logic trong một lệnh nguyên tử/Lua/transaction phù hợp, hoặc tách workflow có trạng thái và compensation.

Sau khi phát hiện lỗi trong reply, các command theo sau trong batch **có thể đã chạy rồi**; Java không thể “dừng phần còn lại” bằng việc ném exception sau khi nhận reply.

## 10. Java Lettuce: gửi pipeline và xử lý từng future

Lettuce là Redis client Java hỗ trợ API bất đồng bộ. Có thể queue nhiều command trên một kết nối và flush cùng lúc. Ví dụ minh họa dùng một **kết nối dành riêng** để không ảnh hưởng request khác.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.concurrent.TimeUnit;

public final class PipelineErrorsDemo {

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            // Chỉ làm trên kết nối riêng, KHÔNG chia sẻ với worker khác.
            connection.setAutoFlushCommands(false);

            RedisFuture<String> write;
            RedisFuture<Long> badIncrement;
            RedisFuture<String> read;
            try {
                RedisAsyncCommands<String, String> async = connection.async();
                write = async.set("lab:pipe:004:lettuce", "abc");
                badIncrement = async.incr("lab:pipe:004:lettuce");
                read = async.get("lab:pipe:004:lettuce");

                // Gửi các command đang chờ flush.
                connection.flushCommands();
            } finally {
                // Luôn khôi phục cấu hình trước khi tái sử dụng kết nối.
                connection.setAutoFlushCommands(true);
            }

            // Đọc kết quả từ FUTURE CỦA TỪNG COMMAND.
            inspect("SET", write);
            inspect("INCR", badIncrement); // Lỗi số nguyên.
            inspect("GET", read);
        } finally {
            client.shutdown();
        }
    }

    private static void inspect(String name, RedisFuture<?> result) {
        try {
            Object value = result.get(2, TimeUnit.SECONDS);
            System.out.println(name + ": SUCCESS " + value);
        } catch (Exception ex) {
            // Timeout ở đây KHÔNG chứng minh Redis chưa thực thi command.
            System.out.println(name + ": ERROR_OR_UNKNOWN " +
                               ex.getClass().getSimpleName());
        }
    }
}
```

Trên Redis lab ổn định, kết quả mong đợi là `SET` thành công, `INCR` lỗi vì giá trị `"abc"` không phải số nguyên và `GET` thành công với `"abc"`.

**Giới hạn của ví dụ:**

- `inspect` chỉ trình bày luồng future. Trong production, phải phân biệt **ExecutionException chứa lỗi Redis đã được trả** với **TimeoutException/connection failure có outcome UNKNOWN**, không gom chung thành một trạng thái.
- Timeout sau khi flush **không** bảo đảm command chưa chạy. Đừng retry `INCR` hoặc `XADD` mù.
- `setAutoFlushCommands(false)` ảnh hưởng **toàn kết nối**, không được bật trên kết nối đang chia sẻ giữa nhiều thread/request.
- Cần kiểm tra API theo phiên bản Lettuce; quản lý auto-reconnect, request queue, timeout và cancellation theo chính sách client đang dùng.
- Khi mất kết nối giữa batch, nên loại bỏ kết nối có trạng thái không xác định theo quy trình của client, không mặc định bật lại auto-flush là đã khắc phục mọi lỗi.

### 10.1. Phân loại future theo exception

```text
Future completed successfully -> CONFIRMED_SUCCESS
Future completed with Redis error reply -> CONFIRMED_ERROR
Future timed out / disconnected before trustworthy reply -> UNKNOWN
Command definitely never dispatched -> NOT_SENT (chỉ khi chứng minh được)
```

Trong Java, nhiều client gói lỗi Redis trong `RedisCommandExecutionException` hoặc dạng tương tự; `ExecutionException` có thể là wrapper. Đọc **cause** và thông điệp lỗi sau khi đã loại bỏ dữ liệu nhạy cảm. Không dựa chỉ vào một exception string để quyết định retry tất cả.

## 11. Spring Data Redis: executePipelined và kết quả

`StringRedisTemplate` có hỗ trợ gửi các command dạng pipeline bằng `executePipelined`. Đoạn sau minh họa nhóm các lệnh **không có lỗi**:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class SpringPipelineDemo {
    private final StringRedisTemplate redis;

    public SpringPipelineDemo(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> fetchTwoKeys() {
        return redis.executePipelined((RedisCallback<Object>) connection -> {
            byte[] k1 = "lab:pipe:004:k1"
                .getBytes(StandardCharsets.UTF_8);
            byte[] k2 = "lab:pipe:004:k2"
                .getBytes(StandardCharsets.UTF_8);
            connection.stringCommands().get(k1);
            connection.stringCommands().get(k2);
            return null; // Theo contract callback pipeline.
        });
    }
}
```

**Điểm cần kiểm tra theo phiên bản Spring Data Redis:**

- `executePipelined` thu thập phản hồi sau khi callback gửi các lệnh; return của callback thường cần `null`.
- Thư viện có thể deserialize kết quả qua serializer; kết quả khác nhau nếu dùng `RedisTemplate` với cấu hình serializer khác.
- Nếu một lệnh trong pipeline gây Redis Error Reply, **một số đường xử lý client/template có thể ném exception** thay vì trả đủ danh sách chứa phần tử lỗi. **Không viết business logic quan trọng dựa trên giả định nó luôn trả một List đủ N phần tử.**
- Nếu cần quản lý từng thao tác không thành công một cách tinh vi, có thể dùng client hỗ trợ **future riêng** hoặc API batch cho phép xác định chắc chắn mapping reply/error.
- `executePipelined` không tự biến các lệnh thành `MULTI/EXEC`.

### 11.1. Không dùng pipeline để ngụy trang kiểm tra–ghi nguyên tử

Ví dụ không an toàn:

```java
// Pseudocode sai:
// Pipeline: GET balance; SET balance (client chưa biết GET trả gì)
// Không thể quyết định SET dựa trên GET chưa nhận phản hồi.
```

Muốn “đọc giá trị rồi dùng nó để quyết định ghi”, cần trả lời câu hỏi về concurrency. Nếu có tranh chấp, dùng `WATCH`/`MULTI/EXEC` hoặc Lua; nếu chỉ cần tăng số, gọi `INCRBY` nguyên tử trực tiếp.

## 12. Quyết định retry theo loại command và kết quả đã biết

Một chiến lược retry an toàn cần xét đồng thời:

**(1) Command có idempotent không?**

**(2) Client biết command đã được xử lý chưa?**

**(3) Lệnh có phụ thuộc dữ liệu mới hơn, TTL hay tác động bên ngoài không?**

Ví dụ xử lý một batch cache update:

```text
1. SET cache:product:1 payload-v3 -> CONFIRMED_SUCCESS
2. SET cache:product:2 payload-v3 -> UNKNOWN
3. DEL cache:product:3        -> NOT_SENT
```

Với (2), không nên tự động ghi lại payload v3 nếu có khả năng sản phẩm đã chuyển sang v4 trong thời gian mất mạng. Có thể đọc một **version** hoặc sử dụng cơ chế update có điều kiện thay vì ghi đè mù. Với (3), nếu chắc chắn chưa gửi, thao tác xóa có thể được gửi sau khi nối lại, nhưng vẫn phải xét có key mới được tái sử dụng hay không.

### 12.1. Retry có giới hạn và ưu tiên tái thiết lập kết nối

Chiến lược tổng quát:

```text
attempts <= maxAttempts
delay = min(maxDelay, baseDelay * 2^(attempt - 1)) + jitter
if connectionFailure:
    reconnectAndRevalidateRole()
if operationUnknown:
    reconcileOrRetryOnlyWithIdempotencyGuarantee()
if RedisErrorIsPermanent:
    rejectAndAlert()
```

Đây là **pseudocode**, không phải API Redis tự thực hiện. Đừng đặt mọi lỗi vào cùng một backoff vô hạn. Một Redis `WRONGTYPE` sẽ không tự biến mất nếu chỉ gửi lại đúng lệnh và cùng dữ liệu.

## 13. Client-side caching: tại sao mất kết nối đặc biệt nguy hiểm?

**Client-side caching** giữ một số giá trị Redis trong bộ nhớ của ứng dụng, thường gọi là **L1 cache**, nhằm giảm số lệnh đọc gửi tới Redis. Khi có Redis server-assisted client-side caching, Redis có thể **theo dõi những key mà client đã đọc** rồi gửi thông báo **invalidation** khi key bị sửa/xóa/expire theo quy tắc tracking.

```mermaid
sequenceDiagram
    participant J as Java L1 cache
    participant R as Redis
    participant W as Writer khác
    J->>R: CLIENT TRACKING ON
    J->>R: GET product:42
    R-->>J: value v1
    Note over J: Lưu v1 vào L1
    W->>R: SET product:42 v2
    R-->>J: invalidate product:42
    Note over J: Xóa v1 khỏi L1
    J->>R: GET product:42
    R-->>J: value v2
```

Thông báo invalidation giúp giảm khả năng giữ dữ liệu cũ lâu dài **khi kênh tracking đang khỏe** và client xử lý notification đúng. Nó không tự biến L1 thành giao dịch phân tán có tính nhất quán mạnh tuyệt đối.

### 13.1. Phân biệt client cache và Redis cache

| Lớp | Nơi lưu | Nguy cơ khi Redis connection hỏng |
| --- | --- | --- |
| Redis key/value | Bộ nhớ Redis server | Key có thể vẫn tồn tại; cần xét failover/persistence |
| **Client L1 cache** | Bộ nhớ JVM/process | Có thể tiếp tục giữ **giá trị cũ** |
| Server-side tracking metadata | Redis theo dõi key/client/prefix | Gắn với connection/tracking mode, không phải sổ invalidation bền vững |
| Notification channel | RESP3 push hoặc phương án redirect | Có thể **mất thông báo** khi kết nối không liên tục |

Điểm then chốt: **reconnect thành công không chứng minh mọi invalidation đã được chuyển tới ứng dụng**.

## 14. CLIENT TRACKING: bật chế độ theo dõi và những tùy chọn

Redis hỗ trợ server-assisted client-side caching từ Redis 6.0; khả năng cụ thể tùy phiên bản server, giao thức RESP và client.

Cú pháp khái niệm:

```text
CLIENT TRACKING ON [REDIRECT client-id] [BCAST] [PREFIX prefix ...]
                   [OPTIN] [OPTOUT] [NOLOOP]
CLIENT TRACKING OFF
CLIENT TRACKINGINFO
```

Một số lựa chọn:

| Chế độ | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `CLIENT TRACKING ON` | Theo dõi đọc key của connection theo mặc định | Redis gửi invalidation khi key được tracking thay đổi |
| `OPTIN` | Chỉ tracking các lệnh đọc được chủ động bật cache | Dùng `CLIENT CACHING YES` theo protocol |
| `OPTOUT` | Tracking mặc định nhưng có thể tắt cho một số đọc | Dùng `CLIENT CACHING NO` theo quy tắc |
| `BCAST` + `PREFIX` | Broadcast invalidation cho key có prefix | Không phụ thuộc từng key đã đọc; có thể tạo nhiều thông báo |
| `REDIRECT` | Gửi invalidation sang client connection khác | Cần setup receiver thích hợp, đặc biệt RESP2 |
| `NOLOOP` | Không gửi invalidation do chính client thay đổi key | Nguy cơ L1 stale nếu ứng dụng không tự invalidate |

Không bật tracking đại trà trên mọi connection của pool mà không biết client quản lý notifications thế nào. Theo dõi tracking cũng tiêu thụ tài nguyên Redis và mạng.

### 14.1. OPTIN chỉ áp dụng cho đọc được chọn

Ví dụ khái niệm **trên cùng connection**:

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET product:42
```

`CLIENT CACHING YES` trong chế độ OPTIN cho phép tracking **lệnh đọc kế tiếp** theo quy tắc của Redis, không đồng nghĩa bật cache vĩnh viễn cho mọi lệnh sau. Khi ghép pipelining với OPTIN, phải đảm bảo `CLIENT CACHING YES` được đặt **đúng trước từng lệnh đọc cần tracking** trên đúng connection; không chèn command khác vào giữa một cách tùy tiện.

### 14.2. RESP3 và RESP2 REDIRECT

- Với **RESP3**, invalidation có thể đi đến connection qua **push message**. Client cần cơ chế callback/dispatcher phù hợp.
- Với **RESP2**, thông thường dùng `REDIRECT <client-id>` để hướng notifications sang một connection nhận (có thể qua kênh Pub/Sub invalidation theo cấu hình hỗ trợ), thay vì trộn push trong giao thức reply thông thường.
- Receiver connection cần hoạt động, được đăng ký đúng và xử lý reconnect riêng; lấy `CLIENT ID` cũ sau khi connection được tạo lại **không đủ**.

Chi tiết mapping protocol và hỗ trợ API thay đổi theo client/phiên bản. Hãy kiểm tra tài liệu của Lettuce/Jedis/Spring Data Redis đang dùng thay vì tự parse notifications bằng chuỗi văn bản.

## 15. Mất invalidation khi disconnect: phải làm gì?

Giả sử L1 cache có `user:42 = v1`:

```text
T0: Java đọc Redis -> lưu v1
T1: Connection nhận invalidation bị ngắt
T2: Client B SET user:42 v2
T3: Không có invalidation nào tới Java
T4: Java reconnect, nhưng L1 vẫn giữ v1
T5: Nếu đọc L1 không kiểm tra, trả v1 đã cũ
```

**Một lần reconnect không phát lại chắc chắn toàn bộ notification bị mất trong khoảng mất kết nối.** Tracking không phải Kafka/Stream có consumer offset và replay bền vững.

### 15.1. Chính sách fail-safe cho L1

Khi tracking connection mất, đổi generation hoặc không còn chắc chắn rằng notification đã được nhận đủ:

1. **Đánh dấu L1 cache không đáng tin**; không tiếp tục phục vụ từ L1 theo chính sách freshness yêu cầu.
2. **Invalidate toàn bộ L1 cache** hoặc phân vùng cache liên quan connection/prefix/tenant. Nếu không biết chính xác phạm vi, flush toàn bộ phân vùng chịu ảnh hưởng là phương án an toàn hơn.
3. Thiết lập connection mới và **bật lại tracking/redirect/callback** cần thiết.
4. Bảo đảm tracking đã sẵn sàng **trước khi nhận giá trị dùng để populate lại L1**.
5. Cho phép cache được làm nóng lại bằng các lần đọc Redis mới.
6. Ghi metric `tracking_disconnect`, `l1_flush`, `reconnect` và `invalidation_lag` nếu đo được.

**Không** chỉ gọi `CLIENT TRACKING ON` rồi giữ nguyên mọi giá trị cũ; khi disconnected, client đã mất khả năng biết key nào thay đổi.

### 15.2. Dùng cache generation để tránh race

Một thiết kế an toàn hơn chỉ lưu kết quả đọc khi **generation** của kết nối tracking không thay đổi:

```text
onRedisTrackingDisconnect:
    generation += 1
    l1Cache.clear()
    trackingHealthy = false

onReconnectAndTrackingReady:
    trackingHealthy = true

readForCache(key):
    g = generation
    value = redis.GET(key) // request có tracking đúng
    if trackingHealthy && g == generation:
        populateWithRaceProtection(key, value)
    return value
```

Pseudocode chỉ xử lý **race khi reconnect**. Vẫn cần bảo vệ thứ tự giữa invalidation và reply GET, ví dụ dùng version/tombstone theo key hoặc thuật toán cache library đã kiểm chứng. Không tự cho rằng `generation` một mình giải quyết mọi race trong thời gian connection vẫn khỏe.

### 15.3. Rủi ro invalidation đến sớm hơn việc lưu cache

```text
GET key -> Redis trả v1
Writer thay key thành v2 -> invalidation v1
Ứng dụng xử lý invalidate
Callback GET cũ mới đặt v1 vào L1
=> v1 stale được lưu sau khi đã invalidate
```

Khi callback bất đồng bộ và invalidation nằm ở luồng xử lý khác, cần đồng bộ theo key hoặc dùng generation/version nội bộ để **không cho reply cũ ghi đè một invalidation mới hơn**.

Ví dụ khả thi là tăng version mỗi lần invalidate key, lưu version tại thời điểm gửi GET và chỉ populate nếu version vẫn khớp khi nhận reply. Những update và read này cần synchronization phù hợp (lock/atomic map) chứ không chỉ dựa vào thứ tự log.

## 16. TTL của L1 có thay thế invalidation không?

**Không hoàn toàn.** TTL ngắn có thể giảm khoảng thời gian cache stale nếu miss invalidation, nhưng không đảm bảo dữ liệu luôn mới trong khoảng TTL.

| Chính sách | Ưu điểm | Giới hạn |
| --- | --- | --- |
| L1 chỉ có TTL | Dễ vận hành | Có thể stale tới lúc hết hạn |
| Tracking invalidation | Phản ứng nhanh với nhiều thay đổi Redis | Mất thông báo khi disconnect hoặc cấu hình sai |
| Tracking + TTL ngắn | Phòng vệ hai lớp | Vẫn cần flush khi mất tracking nếu yêu cầu freshness |
| Không dùng L1 cho dữ liệu quan trọng | Tránh nhiều lỗi coherence phía JVM | Tăng round-trip/Redis load |
| Cache theo version + invalidation | Hữu ích khi cần chặn race | Phức tạp hơn, cần nguồn version đáng tin |

**Đối với authorization, số dư, tồn kho và dữ liệu nhạy cảm về tính nhất quán**, phải quyết định ranh giới cache rõ ràng. Không dùng L1 stale làm nguồn quyết định cuối cùng về quyền hay giao dịch, trừ khi kiến trúc đã chứng minh tính an toàn tương ứng.

### 16.1. NOLOOP cần xử lý write-through

Với `NOLOOP`, thay đổi do chính connection của client thực hiện có thể **không tạo invalidation gửi lại cho connection đó**. Nếu ứng dụng tự ghi Redis nhưng không xóa/cập nhật L1, cache có thể stale dù connection không hề bị ngắt.

Giải pháp thường là **invalidate hoặc cập nhật L1 khi write thành công**, đồng thời xử lý outcome UNKNOWN đúng cách. Nếu write bị timeout, không nên giả định “chưa ghi” rồi giữ cache cũ; cần invalidate và đọc lại.

## 17. Pipelining và client caching trong Redis Cluster/replica

Redis Cluster định tuyến key theo hash slot. Một connection tới một primary không tự thực thi được mọi command nhắm tới những slot do các primary khác quản lý. Redis client cluster-aware có thể chia batch theo node, hoặc từ chối một số tổ hợp tùy API.

### 17.1. Thứ tự phản hồi trong cluster không là thứ tự toàn cục

Trong một node/connection, phản hồi command thông thường có thứ tự request. Nhưng nếu client gửi nhiều pipeline tới **nhiều connection/node**, không nên suy rằng một list kết quả được trả qua mọi node có cùng thứ tự completion hoặc một thời điểm snapshot duy nhất.

Để xử lý chính xác, gắn mỗi operation với **node/connection/future/operationId** tương ứng.

### 17.2. Failover có thể làm thay đổi trạng thái

Khi primary đổi:

- Một số write đã có reply có thể chưa được replica nhận ở thời điểm failover.
- Client connection cũ hoặc tracking receiver có thể bị đóng.
- Tracking metadata/notifications có thể không liên tục qua topology change.
- Client phải định tuyến lại và **khôi phục trạng thái L1 an toàn**, không chỉ lặp lại command cũ.

Nếu ứng dụng đọc từ replica, cần xét thêm **replication lag**: đọc lại sau reconnect không nhất thiết thấy write mới nhất trên primary nếu endpoint vẫn là replica đang trễ. Client cache không tự sửa được bất đồng bộ replication.

### 17.3. Đừng dùng cùng một connection cho mọi thứ

Một số client cho phép multiplex nhiều request trên một connection, nhưng những tính năng thay đổi trạng thái connection (ví dụ pipeline auto-flush, Pub/Sub, `CLIENT TRACKING`/`CLIENT CACHING`, `MULTI`) cần được điều phối đúng.

Sử dụng connection dành riêng hoặc abstractions của library có bảo đảm threading/routing phù hợp. Tránh để một request bật `CLIENT CACHING YES` rồi một request khác chen lệnh vào giữa và làm tracking nhầm key.

## 18. Timeout, reconnect và chính sách driver Java

Client library thường có cấu hình:

- Command timeout và connection timeout.
- Auto-reconnect, request queueing khi connection offline.
- Giới hạn pending commands.
- Retry/flush policy khi connection thất bại.
- Event listener nhận reconnect, reconnect failure hoặc topology change.
- Client-side caching/tracking notifications (nếu hỗ trợ).

**Không có một chính sách mặc định đúng cho mọi nghiệp vụ.** Cấu hình auto-reconnect có thể hữu ích với `GET` cache, nhưng phải kiểm soát khi gửi `INCR`, `XADD` và các ghi không idempotent.

Một số thư viện có thể giữ command trong queue và gửi sau reconnect; một số có thể đánh dấu failed; một số chỉ xử lý theo chính sách tại thời điểm lỗi. **Hãy kiểm tra tài liệu và test chaos của phiên bản client đang dùng** thay vì tin rằng “driver tự xử lý retry nên không thể duplicate”.

### 18.1. Không retry vô hạn khi Redis đang quá tải

```text
Redis chậm -> client timeout -> đồng loạt retry
  -> Redis nhận thêm tải -> chậm hơn -> retry nhiều hơn
```

Đây là một vòng khuếch đại lỗi. Cần backoff + jitter, giới hạn concurrency/in-flight batch và cân nhắc shed load hoặc chuyển tạm sang cache/local fallback nếu hợp đồng dữ liệu cho phép.

### 18.2. Khi nào phải fail closed?

Nếu Redis giữ trạng thái rate limit, phân quyền, hoặc dấu idempotency của giao dịch, việc Redis unavailable không đồng nghĩa được phép **bỏ qua điều kiện kiểm tra**. Hành vi fail-open hay fail-closed phải được chính sách an toàn và sản phẩm quyết định trước, kèm cơ chế xử lý trải nghiệm người dùng phù hợp.

## 19. Giám sát lỗi theo command, connection và L1 cache

Một dashboard vận hành nên phân tách:

| Nhóm metric | Ví dụ | Giúp phát hiện |
| --- | --- | --- |
| Pipeline batch | batch size, bytes, in-flight | Quá lớn/queue backlog |
| Command result | success, Redis error, unknown | Lỗi cục bộ vs mạng |
| Retry | retry attempt, dedup hit, reconciliation pending | Duplicate work và tác động retry |
| Connection | disconnect, reconnect, timeout, failover | Mạng hoặc topology không ổn định |
| Client caching | L1 hit/miss, invalidation count, L1 flush, tracking unavailable | Mất coherence |
| Redis server | CPU, memory, output buffer, commandstats, slowlog | Nghẽn server và reply lớn |
| Java client | event-loop delay, pool saturation, deserialization time | Bottleneck phía JVM |

Lệnh Redis tham khảo:

```bash
redis-cli INFO clients
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli SLOWLOG GET 10
redis-cli CLIENT LIST
```

**Chú ý:** một số lệnh `CLIENT`/`INFO` có thể bị hạn chế bởi ACL/managed service. `SLOWLOG` không tính đầy đủ network RTT và thời gian deserialize ở Java; pipeline chậm chưa chắc do CPU Redis.

### 19.1. Không log toàn bộ payload nhạy cảm

Ghi operation ID, command name, số lượng key/byte, loại lỗi, node và thời gian xử lý. Không ghi token, mật khẩu, session secret, dữ liệu khách hàng hoặc toàn bộ RESP request/response vào log khi không có lý do và quyền xử lý dữ liệu tương ứng.

## 20. Lab: lỗi từng lệnh và xử lý kết quả một phần

Các bài tập chỉ dùng Redis test và namespace `lab:pipe:004:`. Một số bước cần chương trình Java để tạo **pipeline thật**; đừng nhầm việc gõ nhiều lệnh CLI nối tiếp với một pipeline.

### Bài A — Quan sát lỗi lệnh đơn

```bash
redis-cli DEL lab:pipe:004:value
redis-cli SET lab:pipe:004:value abc
redis-cli INCR lab:pipe:004:value
redis-cli GET lab:pipe:004:value
```

Xác minh `INCR` lỗi và giá trị `abc` vẫn còn.

### Bài B — Gửi pipeline bằng Lettuce

Chạy mẫu `PipelineErrorsDemo` ở mục 10 với Redis lab. Ghi lại kết quả từng future:

```text
SET: SUCCESS OK
INCR: ERROR_OR_UNKNOWN <Redis command error>
GET: SUCCESS abc
```

Sửa `inspect` thành một hàm phân loại:

```text
Redis server error -> CONFIRMED_ERROR
Timeout / lost connection -> UNKNOWN
Normal reply -> CONFIRMED_SUCCESS
```

So sánh tại sao cả ba future vẫn cần được xử lý độc lập, không chỉ chờ future đầu tiên.

### Bài C — Mô phỏng lỗi mất kết nối khi ghi

Trong **Redis lab có thể chủ động ngắt kết nối**, gửi một batch gồm:

```text
SET lab:pipe:004:a x
INCR lab:pipe:004:count
XADD lab:pipe:004:events * eventId evt-1
GET lab:pipe:004:a
```

Thử ngắt kết nối sau khi flush nhưng trước khi nhận hết kết quả, theo cơ chế chaos test do nhóm vận hành cho phép. Không chạy `CLIENT KILL` đại trà trên production.

Hãy lập bảng:

| Command | Có reply? | Kết quả có chắc chắn? | Có an toàn retry không? |
| --- | --- | --- | --- |
| `SET` | Tùy lần thử | Tùy bằng chứng | Phải xét version/TTL |
| `INCR` | Tùy lần thử | Nếu mất reply thì UNKNOWN | Không retry mù |
| `XADD` | Tùy lần thử | Nếu mất reply thì UNKNOWN | Không retry mù |
| `GET` | Tùy lần thử | Có thể đọc lại | Dữ liệu có thể thay đổi |

### Bài D — Dùng operationId để chống trùng

Thiết kế pseudocode Lua/Function cho tình huống:

```text
KEYS[1] = count:{tenant42}
KEYS[2] = processed:{tenant42}:evt-1
ARGV[1] = 1
ARGV[2] = evt-1
```

Script cần kiểm tra marker trước khi tăng, lưu kết quả idempotency cùng thao tác và trả trạng thái tương ứng. Bảo đảm hai key **cùng hash slot**, marker không hết hạn trước cửa sổ retry và không cho request ID của tenant khác đi vào namespace.

### Bài E — Kiểm tra giới hạn batch

Thử các batch kích thước `10`, `50` và `200` với payload nhỏ, đo:

- Thời gian tổng và p95/p99.
- Số in-flight futures.
- Độ trễ từng lệnh và chi phí deserialize.
- Memory ứng dụng và Redis output buffer.
- Số command có outcome UNKNOWN khi cố tình ngắt kết nối lab.

Không chỉ chọn batch lớn nhất vì throughput trung bình; cân nhắc độ khó phục hồi và memory peak.

### Bài F — Client tracking và mất invalidation

Trên **môi trường hỗ trợ RESP3/client tracking**, dùng Redis client Java đã hỗ trợ callback invalidation:

1. Bật tracking cho một connection được quản lý.
2. Đọc `lab:pipe:004:tracked` và lưu vào L1.
3. Một client khác thay đổi key; xác minh L1 đã invalidate.
4. Ngắt **kênh invalidation** một cách có kiểm soát, thay đổi key lần nữa.
5. Reconnect; xác minh ứng dụng **flush L1, re-enable tracking trước khi dùng lại L1**.
6. Thử race: GET reply chậm, invalidation đến sớm; kiểm tra callback không lưu giá trị cũ.

Trên Redis CLI thuần không có event loop xử lý RESP3 push/L1 cache như ứng dụng, không nên coi việc gõ `CLIENT TRACKING ON` rồi `GET` là test đủ cho tình huống mất notification.

### Bài G — Đọc lại tính nhất quán sau reconnect

Giả sử key `lab:pipe:004:tracked` chứa `v1`, writer chuyển thành `v2` trong lúc tracking disconnected. Sau khi khôi phục, kiểm tra:

- L1 có tiếp tục trả `v1` hay không?
- `GET` mới từ primary trả gì?
- Nếu đọc replica, có replication lag?
- Cache được populate bằng dữ liệu mới và tiếp tục nhận invalidation không?
- Log/metric có ghi L1 flush và reconnect không?

### Bài H — Dọn đúng key lab

Chỉ khi chắc chắn những key này do lab tạo:

```bash
redis-cli DEL lab:pipe:004:value lab:pipe:004:lettuce lab:pipe:004:k1 lab:pipe:004:k2 lab:pipe:004:a lab:pipe:004:count lab:pipe:004:events lab:pipe:004:tracked
```

Không dùng `FLUSHALL`, `FLUSHDB` hoặc `CLIENT KILL` không giới hạn để làm sạch lab trên Redis dùng chung.

## 21. Những hiểu nhầm cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Pipeline tương đương một transaction.” | Pipeline chỉ giảm round-trip; không có tính nguyên tử cả nhóm |
| “Một command lỗi thì Redis dừng cả pipeline.” | Các command sau thường vẫn được xử lý |
| “Một exception batch nghĩa là mọi lệnh đều thất bại.” | Có thể nhiều lệnh đã thành công hoặc outcome UNKNOWN |
| “Phản hồi Redis luôn là String.” | Có integer, bulk, null, error và cấu trúc RESP |
| “Push invalidation là reply của lệnh GET tiếp theo.” | RESP3 push phải xử lý riêng |
| “Timeout chứng minh Redis chưa nhận command.” | Command có thể đã chạy nhưng reply mất |
| “Thiếu ba reply cuối nghĩa là ba lệnh cuối chưa thực thi.” | Server có thể đã thực thi nhưng chưa gửi đủ reply |
| “Retry cả batch là an toàn.” | `INCR`, `LPUSH`, `XADD` có thể chạy hai lần |
| “SET luôn idempotent trong mọi tình huống.” | TTL, version và ghi đồng thời có thể thay đổi ý nghĩa |
| “Có future chưa complete là NOT_SENT.” | Future đang chờ có thể đã được server xử lý |
| “Chỉ cần reconnect là cache đúng lại.” | Invalidation bị mất không tự replay |
| “Redis tracking là một hàng đợi notification bền vững.” | Tracking gắn với connection, không phải durable event log |
| “TTL ở L1 thay thế hoàn toàn invalidation.” | TTL chỉ giới hạn thời gian stale, không bảo đảm luôn mới |
| “OPTIN bật tracking cho mọi GET sau đó.” | `CLIENT CACHING YES` có phạm vi lệnh theo quy tắc |
| “NOLOOP không có rủi ro coherence.” | Tự ghi Redis có thể phải tự invalidate L1 |
| “RESP2 và RESP3 nhận invalidation giống hệt nhau.” | Cơ chế push/redirect và client support khác |
| “Cluster là một connection có thứ tự trả lời toàn cục.” | Nhiều node/connection cần mapping theo operation |
| “Một Redis reply thành công là fsync trên mọi replica.” | Durability/replication phải kiểm chứng riêng |
| “executePipelined chắc chắn trả đủ N reply dù có Redis error.” | API/driver có thể ném exception |
| “Pipeline có thể dùng để đọc rồi ra quyết định ghi trên cùng batch.” | Client chưa có dữ liệu GET trước khi gửi ghi |
| “Batch càng lớn luôn càng nhanh và an toàn.” | Memory, output buffer, p99 và unknown scope tăng |

## 22. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Pipelining giảm latency bằng cách nào? Vì sao nó không có tính nguyên tử của `MULTI/EXEC`?
2. Trong pipeline `SET k abc`, `INCR k`, `GET k`, kết quả từng lệnh là gì?
3. Tại sao cần giữ mapping command → future → reply? Điều gì xảy ra nếu bỏ một error reply rồi dồn index?
4. RESP3 push invalidation khác normal reply của pipeline ở đâu?
5. Liệt kê bốn trạng thái `CONFIRMED_SUCCESS`, `CONFIRMED_ERROR`, `NOT_SENT`, `UNKNOWN` và bằng chứng cần để phân loại.
6. Vì sao timeout sau flush không chứng minh `INCR` chưa chạy?
7. `XADD stream * ...` retry sau mất phản hồi có thể gây chuyện gì với số entry?
8. Vì sao `SET key value EX 60` chưa chắc idempotent theo nghiệp vụ giữ TTL cố định?
9. Nếu batch có 100 lệnh, Java chỉ nhận 50 reply đầu và mất mạng, có được coi 50 lệnh cuối chưa chạy không?
10. Một lệnh `WRONGTYPE` trong pipeline có làm rollback các lệnh trước không?
11. Redis Cluster có ba primary. Vì sao phải ghép kết quả theo node/connection và operation ID?
12. Giải thích backpressure và tại sao số byte reply quan trọng không kém số command.
13. Viết pseudocode xử lý batch trong Java, trong đó lệnh thành công được ghi nhận, lỗi Redis được phân loại, UNKNOWN được reconcile.
14. Một worker sau timeout gửi lại toàn bộ `INCR` của batch. Hãy đề xuất cơ chế idempotency theo event ID và nói rõ giới hạn TTL của marker.
15. Redis server đã trả `OK` cho ghi cache trước failover. Nó chứng minh điều gì và không chứng minh điều gì về AOF/replica?
16. Client-side caching dùng `CLIENT TRACKING` làm gì? Vì sao GET L1 có thể stale sau khi mất connection?
17. Sau khi reconnect, những bước nào phải làm **trước khi dùng lại giá trị L1**?
18. Với RESP3, nếu push invalidation đến giữa hai reply GET, client phải xử lý thứ tự ra sao?
19. Chế độ `OPTIN` và `NOLOOP` ảnh hưởng tính đúng của client cache thế nào?
20. Mô tả race “invalidation đến trước khi callback GET lưu giá trị” và một cách ngăn stale populate.
21. Nếu một ứng dụng đọc từ replica sau reconnect, lý do nào khiến kết quả vẫn có thể cũ dù L1 đã flush?
22. Cần đo những metric nào để chẩn đoán pipeline timeout, in-flight backlog và invalidation loss?
23. Khi nào chọn Lua/transaction thay vì pipeline cho một luồng nghiệp vụ nhiều bước?
24. Thiết kế một phép thử chaos trên Redis lab: pipeline `INCR`/`XADD`, cắt connection, theo dõi kết quả UNKNOWN và chứng minh cơ chế retry không tạo trùng.

**Ghi nhớ:** Pipeline gửi nhiều lệnh để giảm round-trip, **không** biến chúng thành một transaction. Mỗi command có thể trả thành công hoặc lỗi riêng; đứt kết nối khiến những lệnh chưa có reply rơi vào trạng thái **UNKNOWN**, không phải chắc chắn thất bại. Với `INCR`, `LPUSH` và `XADD`, retry phải dựa trên idempotency/reconciliation, không lặp mù toàn batch. Khi dùng Redis client-side caching, invalidation là tín hiệu gắn với kênh tracking, **không phải nhật ký bền vững có replay**: mất kết nối cần vô hiệu hóa L1, thiết lập tracking lại và ngăn reply cũ ghi đè một invalidation mới. Trong Java, hãy gắn mỗi command với future/operation ID, dùng batch có giới hạn, đo memory/latency và kiểm chứng hành vi disconnect/failover trên đúng client và Redis topology trước khi vận hành.
